# Giả thuyết không, giả thuyết đối và thống kê kiểm định

Trong khoa học máy tính, ta thường cần đánh giá một thay đổi có tạo ra khác biệt đáng tin cậy hay không: phiên bản thuật toán mới có giảm thời gian chạy, cấu hình máy chủ mới có giảm độ trễ, hoặc tỷ lệ lỗi sau khi triển khai có thực sự thấp hơn trước? Dữ liệu quan sát luôn có biến động ngẫu nhiên, nên một chênh lệch trong mẫu chưa đủ để kết luận có thay đổi trong toàn bộ hệ thống.

**Kiểm định giả thuyết** cung cấp một quy trình có nguyên tắc để đánh giá dữ liệu trước một giả định về tổng thể. Quy trình bắt đầu bằng giả thuyết không và giả thuyết đối, chọn thống kê kiểm định, xác định phân phối của thống kê khi giả thuyết không đúng, rồi so sánh kết quả quan sát với mức độ bất thường đã định trước.

Bài học thuộc chương **Thống kê và suy luận** của module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**. Module xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; người học rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học.

Sau bài học, người học có thể:

- Phát biểu giả thuyết không \(H_0\) và giả thuyết đối \(H_1\) dưới dạng mệnh đề về tham số tổng thể.
- Phân biệt kiểm định một phía trái, một phía phải và hai phía.
- Chọn thống kê kiểm định phù hợp với tham số và giả định dữ liệu.
- Xác định phân phối của thống kê kiểm định khi \(H_0\) đúng.
- Giải thích mức ý nghĩa, miền bác bỏ, giá trị tới hạn và giá trị \(p\).
- Phân biệt sai lầm loại I, sai lầm loại II và lực kiểm định.
- Thực hiện một kiểm định cơ bản cho trung bình hoặc tỷ lệ.
- Diễn giải kết quả mà không đồng nhất ý nghĩa thống kê với ý nghĩa thực tiễn hay quan hệ nhân quả.

## 1. Vì sao cần kiểm định giả thuyết?

Giả sử một nhóm phát triển tuyên bố rằng phiên bản mới của dịch vụ làm giảm độ trễ trung bình. Sau khi triển khai thử nghiệm, nhóm đo được độ trễ trung bình của phiên bản mới thấp hơn phiên bản cũ 4 mili giây.

Có ít nhất hai cách giải thích:

1. Phiên bản mới thực sự làm giảm độ trễ trung bình.
2. Khác biệt 4 mili giây xuất hiện do biến động ngẫu nhiên của các yêu cầu được lấy mẫu.

Kiểm định giả thuyết đánh giá mức độ phù hợp của dữ liệu với một giả định nền. Nó không biến dữ liệu mẫu thành bằng chứng chắc chắn tuyệt đối, mà cung cấp quy tắc ra quyết định có kiểm soát xác suất sai lầm.

### 1.1. Tổng thể, mẫu và tham số

- **Tổng thể** là toàn bộ đối tượng hoặc quá trình mà ta muốn kết luận, chẳng hạn mọi yêu cầu gửi đến dịch vụ trong điều kiện vận hành đã xác định.
- **Mẫu** là phần dữ liệu được thu thập, chẳng hạn độ trễ của 200 yêu cầu được chọn theo một kế hoạch lấy mẫu.
- **Tham số tổng thể** là đại lượng cố định nhưng thường chưa biết, ví dụ trung bình \(\mu\), tỷ lệ \(p\), phương sai \(\sigma^2\) hoặc chênh lệch giữa hai trung bình.
- **Thống kê mẫu** là đại lượng được tính từ mẫu, ví dụ trung bình mẫu \(\bar X\), tỷ lệ mẫu \(\hat p\) hoặc phương sai mẫu \(S^2\).

Giả thuyết kiểm định thường nói về tham số tổng thể. Dữ liệu mẫu được dùng để đánh giá giả thuyết đó.

### 1.2. Ví dụ về câu hỏi có thể kiểm định

- Thời gian chạy trung bình của thuật toán có bằng 100 mili giây không?
- Tỷ lệ yêu cầu thất bại có vượt 2% không?
- Hai phiên bản phần mềm có độ trễ trung bình khác nhau không?
- Phân phối số lỗi theo loại có phù hợp với mô hình đã giả định không?

Câu hỏi cần xác định rõ tổng thể, tham số, điều kiện thu thập dữ liệu và hướng khác biệt cần phát hiện.

## 2. Giả thuyết không và giả thuyết đối

Một kiểm định thống kê thường bắt đầu bằng hai giả thuyết loại trừ nhau trong phạm vi câu hỏi đang xét.

- **Giả thuyết không** (null hypothesis), ký hiệu \(H_0\), mô tả trạng thái nền hoặc giá trị tham số được dùng làm mốc kiểm định.
- **Giả thuyết đối** (alternative hypothesis), ký hiệu \(H_1\) hoặc \(H_a\), mô tả khác biệt hoặc hiệu ứng mà ta muốn tìm bằng chứng ủng hộ.

Ví dụ, nếu \(\mu\) là độ trễ trung bình của dịch vụ:

\[
H_0:\mu=100,
\qquad
H_1:\mu\ne100.
\]

Giả thuyết không nói rằng trung bình tổng thể bằng 100 mili giây; giả thuyết đối nói rằng trung bình khác 100 mili giây.

### 2.1. Giả thuyết nói về tham số, không phải số liệu mẫu

Một phát biểu như:

\[
\bar x=100
\]

là mô tả thống kê của mẫu đã thu thập, không phải giả thuyết về tham số tổng thể. Giả thuyết thường được viết bằng tham số như \(\mu,p,\sigma^2\), hoặc hiệu giữa các tham số.

Ví dụ:

\[
H_0:\mu_{\text{mới}}-\mu_{\text{cũ}}=0.
\]

Đây là giả thuyết về chênh lệch trung bình tổng thể giữa hai phiên bản.

### 2.2. Giả thuyết đơn và giả thuyết hợp

Một giả thuyết được gọi là **đơn** nếu xác định đầy đủ phân phối hoặc giá trị tham số liên quan. Ví dụ:

\[
H_0:\mu=100
\]

là giả thuyết đơn trong mô hình có phân phối và các tham số còn lại đã được xác định.

Một giả thuyết **hợp** bao gồm nhiều giá trị tham số. Ví dụ:

\[
H_1:\mu>100
\]

cho phép mọi giá trị trung bình lớn hơn 100.

Trong thực tế, giả thuyết không cũng có thể là giả thuyết hợp, chẳng hạn \(H_0:\mu\leq100\). Khi xây dựng kiểm định một phía, ta thường hiệu chỉnh tại giá trị biên \(\mu=100\) để kiểm soát xác suất bác bỏ sai trong toàn bộ miền \(H_0\).

### 2.3. Ví dụ chọn cặp giả thuyết

Giả sử cần kiểm tra thuật toán mới có làm giảm thời gian chạy trung bình so với mốc 100 mili giây hay không. Gọi \(\mu\) là thời gian chạy trung bình của tổng thể:

\[
H_0:\mu\geq100,
\qquad
H_1:\mu<100.
\]

Giả thuyết đối phản ánh đúng mục tiêu “giảm”. Nếu câu hỏi chỉ là có khác biệt hay không, ta dùng \(H_1:\mu\ne100\) thay vì chọn một hướng sau khi đã nhìn thấy dữ liệu.

## 3. Kiểm định một phía và hai phía

Hình dạng của giả thuyết đối quyết định vùng kết quả được xem là bằng chứng chống lại \(H_0\).

### 3.1. Kiểm định phía phải

Dùng khi câu hỏi quan tâm tham số có lớn hơn một mốc hay không:

\[
H_0:\theta\leq\theta_0,
\qquad
H_1:\theta>\theta_0.
\]

Bằng chứng chống lại \(H_0\) nằm ở phía phải của phân phối thống kê kiểm định.

Ví dụ: kiểm tra tỷ lệ lỗi có vượt 2% hay không.

### 3.2. Kiểm định phía trái

Dùng khi câu hỏi quan tâm tham số có nhỏ hơn một mốc hay không:

\[
H_0:\theta\geq\theta_0,
\qquad
H_1:\theta<\theta_0.
\]

Bằng chứng chống lại \(H_0\) nằm ở phía trái.

Ví dụ: kiểm tra thời gian xử lý trung bình có thấp hơn 100 mili giây hay không.

### 3.3. Kiểm định hai phía

Dùng khi mọi khác biệt theo cả hai hướng đều quan trọng:

\[
H_0:\theta=\theta_0,
\qquad
H_1:\theta\ne\theta_0.
\]

Bằng chứng chống lại \(H_0\) nằm ở cả hai đuôi của phân phối thống kê.

Ví dụ: kiểm tra phiên bản mới có làm thay đổi độ trễ trung bình hay không, dù độ trễ tăng hay giảm.

### 3.4. Minh họa miền bác bỏ

Với thống kê chuẩn hóa có phân phối chuẩn tắc \(Z\) dưới \(H_0\), mức ý nghĩa \(\alpha=0.05\):

| Loại kiểm định | Miền bác bỏ |
|---|---|
| Phía phải | \(Z>1.645\) |
| Phía trái | \(Z<-1.645\) |
| Hai phía | \(|Z|>1.96\) |

Các giá trị tới hạn trên là xấp xỉ cho phân phối chuẩn tắc. Với phân phối \(t\), \(\chi^2\), \(F\) hoặc kiểm định chính xác, giá trị tới hạn sẽ phụ thuộc phân phối và bậc tự do.

Không nên chọn một phía hay hai phía chỉ để làm cho kết quả dễ bác bỏ hơn. Hướng kiểm định phải xuất phát từ câu hỏi nghiên cứu và được xác định trước khi xem kết quả.

## 4. Thống kê kiểm định

**Thống kê kiểm định** (test statistic) là một hàm của dữ liệu mẫu được chọn sao cho phân phối của nó khi \(H_0\) đúng đã biết hoặc có thể xấp xỉ.

Ký hiệu tổng quát:

\[
T=T(X_1,\ldots,X_n).
\]

Sau khi thu thập dữ liệu, ta tính giá trị quan sát \(t_{\text{obs}}\). Giá trị này cho biết dữ liệu nằm ở đâu so với những gì \(H_0\) dự đoán.

Một thống kê kiểm định tốt thường:

- Phản ánh mức khác biệt giữa dữ liệu và giá trị được giả thuyết.
- Được chuẩn hóa theo độ biến động và cỡ mẫu.
- Có phân phối tham chiếu xác định dưới \(H_0\).
- Phù hợp với kiểu dữ liệu và giả định lấy mẫu.

### 4.1. Vì sao cần chuẩn hóa?

Một chênh lệch 5 mili giây có thể rất lớn nếu sai số chuẩn chỉ là 1 mili giây, nhưng có thể không đáng kể nếu sai số chuẩn là 20 mili giây.

Vì vậy, nhiều thống kê kiểm định có dạng:

\[
\text{thống kê}
=
\frac{\text{ước lượng}-\text{giá trị theo }H_0}
{\text{sai số chuẩn}}.
\]

Tử số đo mức lệch quan sát, mẫu số đo độ bất định của ước lượng. Giá trị tuyệt đối càng lớn thường cho thấy dữ liệu càng xa điều mà \(H_0\) dự đoán.

### 4.2. Thống kê kiểm định khác tham số và ước lượng

- Tham số \(\mu\) là đại lượng của tổng thể.
- Ước lượng \(\bar X\) là đại lượng ngẫu nhiên được tính từ mẫu.
- Thống kê kiểm định \(Z=(\bar X-\mu_0)/(\sigma/\sqrt n)\) là phiên bản chuẩn hóa dùng để so sánh với phân phối tham chiếu.

Ba khái niệm có liên hệ nhưng không thể dùng thay thế cho nhau.

## 5. Phân phối của thống kê dưới giả thuyết không

Để biết một giá trị thống kê có bất thường hay không, ta cần phân phối của thống kê khi \(H_0\) đúng. Phân phối đó gọi là **phân phối không** (null distribution).

Ví dụ, nếu các quan sát độc lập, có phân phối chuẩn với phương sai đã biết \(\sigma^2\), thì dưới \(H_0:\mu=\mu_0\):

\[
Z=\frac{\bar X-\mu_0}{\sigma/\sqrt n}
\sim N(0,1).
\]

Nếu phương sai tổng thể chưa biết và dữ liệu đáp ứng giả định chuẩn, ta thường dùng thống kê:

\[
T=\frac{\bar X-\mu_0}{S/\sqrt n}
\sim t_{n-1}
\]

dưới \(H_0\), với \(S\) là độ lệch chuẩn mẫu.

Phân phối không phụ thuộc vào giả thuyết, mô hình lấy mẫu và các giả định. Nếu các giả định không phù hợp, giá trị \(p\) và quyết định kiểm định có thể không đáng tin cậy.

### 5.1. Các phân phối kiểm định thường gặp

| Thống kê | Phân phối tham chiếu thường dùng | Bài toán điển hình |
|---|---|---|
| \(Z\) | Chuẩn tắc \(N(0,1)\) | Trung bình khi biết \(\sigma\), tỷ lệ với xấp xỉ phù hợp |
| \(T\) | Student \(t\) | Trung bình khi chưa biết \(\sigma\), đặc biệt với mẫu nhỏ và dữ liệu chuẩn |
| \(\chi^2\) | Chi bình phương | Phương sai chuẩn, độ phù hợp, độc lập trong bảng chéo |
| \(F\) | Fisher \(F\) | So sánh phương sai trong mô hình phù hợp, ANOVA |

Tên phân phối không tự bảo đảm kiểm định đúng. Cần kiểm tra điều kiện sử dụng, chẳng hạn tính độc lập, dạng phân phối, cỡ mẫu và cách lấy mẫu.

## 6. Mức ý nghĩa và miền bác bỏ

**Mức ý nghĩa** (significance level), ký hiệu \(\alpha\), là xác suất tối đa được kiểm soát của việc bác bỏ \(H_0\) khi \(H_0\) đúng, theo mô hình và quy tắc kiểm định đã chọn.

Các mức thường gặp:

\[
\alpha=0.10,\quad0.05,\quad0.01.
\]

Chọn \(\alpha=0.05\) nghĩa là quy tắc kiểm định được thiết kế để xác suất sai lầm loại I không vượt quá 5% khi giả thuyết không đúng và các giả định của kiểm định được thỏa.

Mức ý nghĩa cần được chọn trước khi xem dữ liệu. Chọn \(\alpha\) sau khi biết kết quả có thể làm mất ý nghĩa của kiểm soát sai lầm đã định.

### 6.1. Miền bác bỏ

**Miền bác bỏ** là tập các giá trị của thống kê kiểm định đủ cực đoan để ta bác bỏ \(H_0\).

Với kiểm định phía phải dùng \(Z\) chuẩn tắc:

\[
R=\{z:z>z_{1-\alpha}\}.
\]

Với kiểm định phía trái:

\[
R=\{z:z<z_{\alpha}\}.
\]

Với kiểm định hai phía:

\[
R=\{z:|z|>z_{1-\alpha/2}\}.
\]

Các ký hiệu \(z_q\) là phân vị bậc \(q\) của phân phối chuẩn tắc.

### 6.2. Giá trị tới hạn

Giá trị tới hạn là ranh giới của miền bác bỏ. Ví dụ, với kiểm định hai phía chuẩn tắc ở mức 5%, hai giá trị tới hạn xấp xỉ \(-1.96\) và \(1.96\).

Nếu thống kê quan sát nằm ngoài khoảng \([-1.96,1.96]\), ta bác bỏ \(H_0\) ở mức ý nghĩa 5%. Nếu nằm trong khoảng, ta chưa có đủ bằng chứng để bác bỏ \(H_0\) theo quy tắc này.

## 7. Giá trị p

**Giá trị \(p\)** (p-value) là xác suất, giả sử \(H_0\) đúng, thu được thống kê kiểm định có mức độ cực đoan ít nhất bằng kết quả đã quan sát theo hướng của giả thuyết đối.

Giá trị \(p\) được tính dưới giả định \(H_0\), không phải xác suất \(H_0\) đúng.

### 7.1. Công thức theo loại kiểm định

Nếu \(Z\sim N(0,1)\) dưới \(H_0\) và quan sát được \(z_{\text{obs}}\):

- Kiểm định phía phải:

\[
p\text{-value}=P(Z\geq z_{\text{obs}}\mid H_0).
\]

- Kiểm định phía trái:

\[
p\text{-value}=P(Z\leq z_{\text{obs}}\mid H_0).
\]

- Kiểm định hai phía đối xứng:

\[
p\text{-value}
=2P(Z\geq|z_{\text{obs}}|\mid H_0).
\]

Với phân phối không đối xứng, cách xác định “ít nhất cực đoan” phải dựa trên thống kê và quy tắc hai phía cụ thể; không thể luôn tự động nhân đuôi nhỏ hơn với 2.

### 7.2. Quy tắc quyết định bằng giá trị p

So sánh giá trị \(p\) với mức ý nghĩa \(\alpha\):

- Nếu \(p\leq\alpha\), bác bỏ \(H_0\).
- Nếu \(p>\alpha\), không bác bỏ \(H_0\).

Hai cách quyết định bằng giá trị \(p\) và miền bác bỏ tương đương nếu cùng dùng một thống kê, phân phối tham chiếu và mức ý nghĩa.

### 7.3. Diễn giải đúng giá trị p

Giá trị \(p=0.03\) có nghĩa: nếu \(H_0\) đúng và các giả định của kiểm định đúng, xác suất quan sát được kết quả cực đoan ít nhất như kết quả hiện tại theo quy tắc đã chọn là 3%.

Nó **không** có nghĩa:

- Xác suất \(H_0\) đúng là 3%.
- Xác suất kết luận của ta sai là 3%.
- Có 97% khả năng \(H_1\) đúng.
- Hiệu ứng quan sát được có độ lớn hoặc ý nghĩa thực tiễn lớn.

Giá trị \(p\) đo mức độ không tương thích giữa dữ liệu và \(H_0\) trong mô hình kiểm định, chứ không trực tiếp đo xác suất các giả thuyết.

## 8. Sai lầm loại I, loại II và lực kiểm định

Kiểm định giả thuyết có thể đưa ra quyết định sai. Có hai loại sai lầm cơ bản.

| Thực tế | Không bác bỏ \(H_0\) | Bác bỏ \(H_0\) |
|---|---|---|
| \(H_0\) đúng | Quyết định đúng | Sai lầm loại I |
| \(H_0\) sai | Sai lầm loại II | Quyết định đúng |

### 8.1. Sai lầm loại I

Sai lầm loại I xảy ra khi \(H_0\) đúng nhưng ta bác bỏ nó.

Xác suất của sai lầm loại I được kiểm soát bởi mức ý nghĩa \(\alpha\):

\[
P(\text{bác bỏ }H_0\mid H_0\text{ đúng})\leq\alpha.
\]

Trong kiểm định liên tục được hiệu chỉnh đúng, xác suất này thường bằng \(\alpha\) tại giá trị biên của \(H_0\).

### 8.2. Sai lầm loại II

Sai lầm loại II xảy ra khi \(H_0\) sai nhưng ta không bác bỏ nó. Xác suất này thường ký hiệu \(\beta\), phụ thuộc vào giá trị thật của tham số dưới giả thuyết đối, cỡ mẫu và thiết kế kiểm định.

Không bác bỏ \(H_0\) không chứng minh \(H_0\) đúng. Có thể dữ liệu chưa đủ mạnh để phát hiện khác biệt.

### 8.3. Lực kiểm định

**Lực kiểm định** (power) là xác suất bác bỏ \(H_0\) khi một giá trị cụ thể thuộc \(H_1\) là đúng:

\[
\boxed{\text{Power}=1-\beta.}
\]

Lực kiểm định cao nghĩa là kiểm định có khả năng phát hiện hiệu ứng đang xét tốt hơn.

### 8.4. Những yếu tố ảnh hưởng lực kiểm định

Lực kiểm định thường tăng khi:

- Cỡ mẫu lớn hơn.
- Hiệu ứng thực lớn hơn.
- Dữ liệu ít biến động hơn.
- Thiết kế đo lường chính xác hơn.
- Mức ý nghĩa \(\alpha\) được nới lỏng hơn, nếu các yếu tố khác giữ nguyên.

Tuy nhiên, tăng \(\alpha\) cũng làm tăng nguy cơ sai lầm loại I. Thiết kế kiểm định cần cân nhắc cả hai loại sai lầm.

## 9. Ví dụ đầy đủ: kiểm định trung bình với độ lệch chuẩn đã biết

Một hệ thống có mốc độ trễ trung bình 100 mili giây. Ta lấy mẫu ngẫu nhiên độc lập gồm 36 yêu cầu, thu được:

\[
\bar x=104,\qquad \sigma=12.
\]

Giả sử độ lệch chuẩn tổng thể \(\sigma=12\) đã biết và mô hình chuẩn hoặc điều kiện xấp xỉ phù hợp được thỏa. Ta muốn kiểm tra trung bình có khác 100 hay không.

### 9.1. Bước 1: Phát biểu giả thuyết

\[
H_0:\mu=100,
\qquad
H_1:\mu\ne100.
\]

Đây là kiểm định hai phía.

### 9.2. Bước 2: Chọn mức ý nghĩa

Chọn trước:

\[
\alpha=0.05.
\]

### 9.3. Bước 3: Tính thống kê kiểm định

Vì biết \(\sigma\), dùng thống kê \(Z\):

\[
Z=\frac{\bar X-\mu_0}{\sigma/\sqrt n}.
\]

Thay số:

\[
\begin{aligned}
z_{\text{obs}}
&=\frac{104-100}{12/\sqrt{36}}\\
&=\frac4{2}\\
&=2.
\end{aligned}
\]

### 9.4. Bước 4: Tính giá trị p

Với kiểm định hai phía:

\[
p=2P(Z\geq2)\approx0.0455.
\]

### 9.5. Bước 5: Ra quyết định

Vì:

\[
0.0455<0.05,
\]

ta bác bỏ \(H_0\) ở mức ý nghĩa 5%.

### 9.6. Diễn giải

Dữ liệu cung cấp bằng chứng thống kê ở mức 5% rằng độ trễ trung bình khác 100 mili giây. Trung bình mẫu đang cao hơn mốc, nhưng kết luận kiểm định hai phía chỉ nói có khác biệt theo một trong hai hướng.

Kết quả này không chứng minh hiệu ứng có ý nghĩa vận hành lớn. Chênh lệch 4 mili giây có quan trọng hay không còn tùy yêu cầu dịch vụ, chi phí và độ biến động thực tế.

## 10. Ví dụ kiểm định một phía

Một nhóm muốn kiểm tra phiên bản mới có giảm thời gian chạy trung bình xuống dưới 100 mili giây không. Lấy mẫu gồm 25 lần chạy độc lập, biết độ lệch chuẩn tổng thể là 10 mili giây và trung bình mẫu là 96 mili giây.

Phát biểu:

\[
H_0:\mu\geq100,
\qquad
H_1:\mu<100.
\]

Chọn \(\alpha=0.05\). Thống kê tại giá trị biên \(\mu_0=100\):

\[
\begin{aligned}
z_{\text{obs}}
&=\frac{96-100}{10/\sqrt{25}}\\
&=\frac{-4}{2}\\
&=-2.
\end{aligned}
\]

Vì đây là kiểm định phía trái:

\[
p=P(Z\leq-2)\approx0.0228.
\]

Ta có \(0.0228<0.05\), nên bác bỏ \(H_0\). Dữ liệu cung cấp bằng chứng rằng thời gian chạy trung bình nhỏ hơn 100 mili giây, dưới các giả định của mô hình.

Nếu mục tiêu ban đầu là kiểm tra giảm thời gian, kiểm định phía trái phù hợp. Không nên đổi sang kiểm định một phía sau khi quan sát trung bình mẫu thấp hơn mốc.

## 11. Một số thống kê kiểm định phổ biến

### 11.1. Kiểm định z cho trung bình

Khi biết độ lệch chuẩn tổng thể \(\sigma\), với mẫu độc lập và điều kiện phân phối phù hợp:

\[
Z=\frac{\bar X-\mu_0}{\sigma/\sqrt n}.
\]

Dưới \(H_0:\mu=\mu_0\), thống kê có phân phối chuẩn tắc nếu tổng thể chuẩn; trong một số trường hợp mẫu lớn, có thể dùng xấp xỉ theo định lý giới hạn trung tâm.

### 11.2. Kiểm định t một mẫu

Khi chưa biết \(\sigma\), ta thay bằng độ lệch chuẩn mẫu \(S\):

\[
T=\frac{\bar X-\mu_0}{S/\sqrt n}.
\]

Nếu mẫu độc lập từ tổng thể chuẩn, dưới \(H_0\):

\[
T\sim t_{n-1}.
\]

Phân phối \(t\) có đuôi dày hơn chuẩn tắc để phản ánh bất định do phải ước lượng độ lệch chuẩn từ mẫu.

### 11.3. Kiểm định tỷ lệ

Với dữ liệu Bernoulli, tỷ lệ mẫu là:

\[
\hat p=\frac Xn.
\]

Để kiểm định \(H_0:p=p_0\), thống kê chuẩn hóa xấp xỉ là:

\[
Z=
\frac{\hat p-p_0}
{\sqrt{p_0(1-p_0)/n}}.
\]

Xấp xỉ chuẩn cần số quan sát kỳ vọng ở cả hai nhóm thành công và thất bại đủ lớn theo quy tắc áp dụng. Với mẫu nhỏ hoặc tỷ lệ rất gần 0 hay 1, kiểm định nhị thức chính xác có thể phù hợp hơn.

### 11.4. Kiểm định chi bình phương

Thống kê \(\chi^2\) thường dùng cho:

- Kiểm định độ phù hợp giữa tần số quan sát và tần số kỳ vọng.
- Kiểm định tính độc lập giữa hai biến phân loại trong bảng chéo.
- Kiểm định phương sai của tổng thể chuẩn trong một số thiết lập.

Trong các kiểm định bảng tần số, cần chú ý tần số kỳ vọng và điều kiện xấp xỉ. Nếu ô có tần số kỳ vọng quá nhỏ, có thể cần phương pháp chính xác hoặc cách gộp nhóm có cơ sở.

## 12. Mối liên hệ giữa kiểm định và khoảng tin cậy

Với kiểm định hai phía mức ý nghĩa \(\alpha\), có một mối liên hệ quan trọng: nếu giá trị giả thuyết \(\theta_0\) nằm ngoài khoảng tin cậy \(100(1-\alpha)\%\) tương ứng, ta thường bác bỏ \(H_0:\theta=\theta_0\) ở mức \(\alpha\), khi hai thủ tục dùng cùng mô hình và phương pháp.

Ví dụ, kiểm định hai phía ở mức 5% tương ứng với khoảng tin cậy 95% trong thiết lập chuẩn.

Khoảng tin cậy cung cấp một tập giá trị tham số còn phù hợp với dữ liệu theo thủ tục đã chọn. Kiểm định giả thuyết đánh giá một giá trị hoặc một miền cụ thể. Hai cách trình bày bổ sung cho nhau.

## 13. Ý nghĩa thống kê và ý nghĩa thực tiễn

Một kết quả có \(p<0.05\) thường được gọi là có ý nghĩa thống kê ở mức 5%. Điều đó không tự động có nghĩa hiệu ứng lớn hoặc đáng để triển khai.

Ví dụ, với cỡ mẫu rất lớn, chênh lệch độ trễ 0.1 mili giây có thể cho giá trị \(p\) nhỏ, dù mức cải thiện không đáng kể trong vận hành.

Khi báo cáo, nên nêu:

- Ước lượng hiệu ứng, chẳng hạn chênh lệch trung bình.
- Khoảng tin cậy.
- Giá trị \(p\) và mức ý nghĩa đã chọn.
- Cỡ mẫu và mô tả thiết kế lấy mẫu.
- Mức độ quan trọng thực tế của hiệu ứng.
- Các giả định và giới hạn của kiểm định.

Không nên chỉ báo cáo “có ý nghĩa” hoặc “không có ý nghĩa” mà bỏ qua độ lớn hiệu ứng.

## 14. Giả định và giới hạn của kiểm định

Một kiểm định chỉ đáng tin khi các giả định phù hợp với cách dữ liệu được tạo ra.

### 14.1. Tính độc lập

Nhiều kiểm định giả định các quan sát độc lập. Nếu đo độ trễ của cùng một máy chủ liên tục theo thời gian, các quan sát gần nhau có thể tương quan do tải, bộ nhớ đệm hoặc trạng thái hệ thống.

Bỏ qua sự phụ thuộc có thể làm sai số chuẩn quá nhỏ và giá trị \(p\) không còn được hiệu chỉnh đúng.

### 14.2. Cách lấy mẫu

Mẫu thuận tiện hoặc chỉ thu thập khi hệ thống hoạt động tốt có thể không đại diện cho tổng thể cần kết luận. Kiểm định không thể tự sửa thiên lệch do thiết kế lấy mẫu.

### 14.3. Dạng phân phối và ngoại lệ

Kiểm định t một mẫu chính xác dựa trên giả định tổng thể chuẩn. Với mẫu nhỏ, ngoại lệ mạnh hoặc phân phối lệch có thể ảnh hưởng đáng kể. Với mẫu lớn, xấp xỉ có thể bền vững hơn trong một số điều kiện, nhưng vẫn cần xem xét cấu trúc dữ liệu.

### 14.4. Nhiều kiểm định

Nếu thực hiện rất nhiều kiểm định ở cùng mức \(\alpha\), xác suất có ít nhất một kết quả dương tính giả có thể tăng. Khi kiểm tra nhiều chỉ số hoặc nhiều nhóm, cần cân nhắc điều chỉnh đa kiểm định, chẳng hạn Bonferroni hoặc kiểm soát tỷ lệ phát hiện sai, tùy mục tiêu phân tích.

### 14.5. Chọn giả thuyết sau khi xem dữ liệu

Nếu thử nhiều cách phân nhóm, nhiều hướng kiểm định hoặc nhiều chỉ số rồi chỉ báo cáo kết quả thuận lợi, mức ý nghĩa danh nghĩa không còn phản ánh đúng xác suất sai lầm của toàn bộ quá trình. Giả thuyết, tiêu chí loại dữ liệu và kế hoạch phân tích nên được xác định trước khi xem kết quả nếu có thể.

## 15. Quy trình thực hiện một kiểm định

Có thể dùng quy trình sau để giải bài tập hoặc thiết kế phân tích:

1. **Xác định câu hỏi và tổng thể.** Nêu rõ đại lượng muốn kết luận.
2. **Chọn tham số.** Ví dụ \(\mu\), \(p\), \(\mu_1-\mu_2\) hoặc \(\sigma^2\).
3. **Viết \(H_0\) và \(H_1\).** Bảo đảm giả thuyết đối phản ánh đúng câu hỏi một phía hay hai phía.
4. **Chọn mức ý nghĩa \(\alpha\).** Định trước khi xem dữ liệu.
5. **Kiểm tra giả định.** Xem cách lấy mẫu, độc lập, phân phối, phương sai và cỡ mẫu.
6. **Chọn thống kê kiểm định.** Xác định công thức và phân phối không.
7. **Tính thống kê quan sát.** Thay số từ dữ liệu mẫu.
8. **Tính giá trị p hoặc xác định miền bác bỏ.** Dùng đúng đuôi theo \(H_1\).
9. **Ra quyết định.** Bác bỏ hoặc không bác bỏ \(H_0\) theo quy tắc.
10. **Diễn giải trong bối cảnh.** Báo cáo độ lớn hiệu ứng, bất định, ý nghĩa thực tiễn và giới hạn.

### 15.1. Mẫu trình bày kết quả

Một báo cáo ngắn có thể viết:

> Kiểm định hai phía \(H_0:\mu=100\) so với \(H_1:\mu\ne100\), dùng mức ý nghĩa \(\alpha=0.05\). Từ mẫu \(n=36\), thống kê kiểm định \(z=2.00\), giá trị \(p\approx0.0455\). Vì \(p<0.05\), bác bỏ \(H_0\). Dữ liệu cung cấp bằng chứng rằng trung bình tổng thể khác 100 trong điều kiện các giả định của kiểm định được thỏa.

Báo cáo cần tránh câu “xác suất \(H_0\) đúng là 4.55%”.

## 16. Những lỗi thường gặp

**Đặt giả thuyết về trung bình mẫu thay vì trung bình tổng thể.** Giả thuyết phải nói về tham số tổng thể; mẫu cung cấp bằng chứng để đánh giá giả thuyết.

**Đặt giả thuyết đối sau khi xem dữ liệu.** Việc chọn hướng kiểm định dựa trên kết quả đã thấy làm tăng nguy cơ kết luận thuận lợi giả tạo.

**Nhầm \(H_0\) là điều chắc chắn đúng.** \(H_0\) là giả định được dùng để xây dựng phân phối tham chiếu; kiểm định đánh giá dữ liệu có đủ bằng chứng chống lại giả định đó hay không.

**Diễn giải giá trị p là xác suất \(H_0\) đúng.** Giá trị \(p\) là xác suất dữ liệu cực đoan như quan sát hoặc hơn, với điều kiện \(H_0\) đúng.

**Cho rằng \(p>\alpha\) chứng minh \(H_0\) đúng.** Kết luận phù hợp là chưa đủ bằng chứng để bác bỏ \(H_0\). Kiểm định có thể thiếu lực để phát hiện hiệu ứng.

**Nhầm mức ý nghĩa với xác suất sai lầm của kết luận cụ thể.** \(\alpha\) kiểm soát xác suất sai lầm loại I theo quy tắc và giả định, không phải xác suất kết luận hiện tại sai sau khi đã quan sát dữ liệu.

**Chọn sai phía kiểm định.** Nếu câu hỏi là “có khác hay không”, dùng kiểm định hai phía. Nếu câu hỏi định trước là “lớn hơn” hoặc “nhỏ hơn”, chọn hướng tương ứng.

**Dùng thống kê kiểm định không phù hợp.** Ví dụ, dùng kiểm định z với độ lệch chuẩn tổng thể chưa biết mà không có cơ sở xấp xỉ thích hợp, hoặc dùng kiểm định t khi dữ liệu phụ thuộc nhưng vẫn giả định độc lập.

**Bỏ qua giả định lấy mẫu.** Một công thức đúng về đại số không bảo đảm phân phối tham chiếu đúng nếu dữ liệu không đáp ứng điều kiện.

**Đồng nhất ý nghĩa thống kê với ý nghĩa thực tiễn.** Giá trị \(p\) nhỏ không cho biết hiệu ứng đủ lớn để đáng triển khai.

**Nói “chấp nhận \(H_0\)” khi không bác bỏ.** Cách nói này dễ tạo ấn tượng rằng đã chứng minh \(H_0\). Hãy nói “không bác bỏ \(H_0\)” hoặc “chưa đủ bằng chứng chống lại \(H_0\)”.

**Bỏ qua nhiều kiểm định.** Thực hiện nhiều phép thử rồi chỉ chọn kết quả có \(p\) nhỏ làm tăng nguy cơ dương tính giả nếu không điều chỉnh hoặc xác nhận độc lập.

## 17. Bài tập tự kiểm tra

**Bài 1 — Viết giả thuyết.** Một nhóm muốn kiểm tra thời gian chạy trung bình có khác 50 mili giây không. Viết \(H_0,H_1\).

**Bài 2 — Chọn phía.** Một nhóm muốn kiểm tra tỷ lệ lỗi có vượt 1% không. Viết cặp giả thuyết phù hợp.

**Bài 3 — Kiểm định giảm.** Một thuật toán mới được kỳ vọng làm giảm thời gian chạy trung bình dưới 200 mili giây. Viết \(H_0,H_1\).

**Bài 4 — Thống kê z.** Biết \(\mu_0=100,\sigma=15,n=25,\bar x=106\). Tính thống kê z.

**Bài 5 — Quyết định theo giá trị p.** Với \(\alpha=0.05\), nếu \(p=0.012\), quyết định kiểm định là gì?

**Bài 6 — Không bác bỏ.** Với \(\alpha=0.01\), nếu \(p=0.08\), có thể kết luận \(H_0\) đúng không? Giải thích.

**Bài 7 — Giá trị p.** Phát biểu chính xác ý nghĩa của \(p=0.04\) trong một kiểm định đã xác định.

**Bài 8 — Sai lầm loại I.** Mô tả sai lầm loại I trong bối cảnh kiểm tra một phiên bản phần mềm có làm thay đổi độ trễ hay không.

**Bài 9 — Sai lầm loại II và lực kiểm định.** Nếu xác suất sai lầm loại II tại một hiệu ứng cụ thể là \(\beta=0.20\), lực kiểm định bằng bao nhiêu?

**Bài 10 — Kiểm định hai phía.** Với thống kê chuẩn tắc quan sát \(z=2.2\), tính gần đúng giá trị p hai phía. Biết \(P(Z\geq2.2)\approx0.0139\).

**Bài 11 — Ý nghĩa thực tiễn.** Một thử nghiệm với hàng triệu quan sát cho \(p<0.001\), nhưng mức cải thiện thời gian chạy chỉ 0.01%. Nêu lý do cần đánh giá thêm trước khi triển khai.

**Bài 12 — Kiểm tra giả định.** Dữ liệu độ trễ được đo liên tục trên cùng một máy chủ, các phép đo liên tiếp có tương quan mạnh. Vì sao kiểm định giả định quan sát độc lập có thể không phù hợp?

**Đáp án gợi ý:**

1. \(H_0:\mu=50\), \(H_1:\mu\ne50\).
2. \(H_0:p\leq0.01\), \(H_1:p>0.01\).
3. \(H_0:\mu\geq200\), \(H_1:\mu<200\).
4. \(z=(106-100)/(15/\sqrt{25})=6/3=2\).
5. Vì \(0.012<0.05\), bác bỏ \(H_0\) ở mức ý nghĩa 5%.
6. Không. Chỉ kết luận chưa đủ bằng chứng để bác bỏ \(H_0\) ở mức 1%; điều đó không chứng minh \(H_0\) đúng.
7. Nếu \(H_0\) và các giả định đúng, xác suất thu được thống kê ít nhất cực đoan như kết quả quan sát theo quy tắc đã chọn là 4%.
8. Kết luận phiên bản làm thay đổi độ trễ trong khi trên thực tế tham số độ trễ không thay đổi theo định nghĩa của \(H_0\).
9. Power \(=1-\beta=1-0.20=0.80\), tức 80%.
10. \(p=2(0.0139)=0.0278\).
11. Giá trị \(p\) nhỏ không cho biết hiệu ứng đủ lớn để có lợi về vận hành; cần xem kích thước hiệu ứng, chi phí, khoảng tin cậy và rủi ro triển khai.
12. Các quan sát phụ thuộc làm thay đổi sai số chuẩn và phân phối của thống kê kiểm định. Cần mô hình hóa phụ thuộc, lấy mẫu theo khối hoặc dùng phương pháp phù hợp với dữ liệu chuỗi thời gian.

## 18. Kết luận học tập

Kiểm định giả thuyết dùng dữ liệu mẫu để đánh giá một giả định về tham số tổng thể. \(H_0\) là giả thuyết không, \(H_1\) là giả thuyết đối. Hình dạng của \(H_1\) quyết định kiểm định một phía hay hai phía và vùng kết quả được xem là bằng chứng chống lại \(H_0\).

Thống kê kiểm định chuẩn hóa mức lệch của dữ liệu so với giả thuyết theo độ bất định của ước lượng. Phân phối của thống kê khi \(H_0\) đúng cho phép xác định giá trị tới hạn hoặc giá trị \(p\). So sánh giá trị \(p\) với mức ý nghĩa \(\alpha\) tạo ra quy tắc bác bỏ hoặc không bác bỏ \(H_0\).

Kết luận thống kê luôn phụ thuộc vào thiết kế lấy mẫu và các giả định. Cần phân biệt sai lầm loại I với sai lầm loại II, xem xét lực kiểm định, báo cáo độ lớn hiệu ứng và khoảng tin cậy, đồng thời tránh diễn giải giá trị \(p\) như xác suất giả thuyết đúng. Trong khoa học máy tính, cách tiếp cận này giúp đánh giá có hệ thống các thay đổi về hiệu năng, độ tin cậy và hành vi của hệ thống.
