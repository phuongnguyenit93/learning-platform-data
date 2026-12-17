# Xử lý đa cộng tuyến và đặc trưng có quan hệ phụ thuộc

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **đa cộng tuyến (multicollinearity)** và phân biệt nó với tương quan cao, quan hệ phụ thuộc tất định, thông tin trùng lặp và quan hệ nhân quả.
2. Nhận diện các nguồn tạo phụ thuộc giữa đặc trưng: biến tổng hợp, tỷ lệ, biến giả, đặc trưng đa thức, cửa sổ thời gian chồng lấn và các phép đo cùng một khái niệm.
3. Dùng ma trận tương quan, biểu đồ, **Variance Inflation Factor (VIF)** và condition number để phát hiện dấu hiệu đa cộng tuyến; hiểu giới hạn của từng công cụ.
4. Giải thích tác động khác nhau của đa cộng tuyến lên hệ số và suy luận của mô hình tuyến tính so với khả năng dự báo, mô hình cây và độ quan trọng đặc trưng.
5. Chọn cách xử lý phù hợp với mục tiêu: giữ đặc trưng, loại biến dư thừa, kết hợp thành chỉ số, regularization, PCA hoặc thiết kế lại đặc trưng theo miền.
6. Đưa lựa chọn đặc trưng và bước biến đổi vào cross-validation đúng cách, tránh data leakage và đánh giá trên test đã bị sử dụng để chọn mô hình.

Bài thuộc chương **Chọn đặc trưng** của module **AI_MACHINE_LEARNING**. Trong quy trình chuyển bài toán thực tế thành tìm kiếm, suy luận hoặc học máy, chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh các mô hình cổ điển, nhiều đặc trưng có thể mô tả gần như cùng một thông tin. Xử lý quan hệ phụ thuộc giúp mô hình ổn định, dễ diễn giải và phù hợp hơn với mục tiêu; nhưng loại biến chỉ vì chúng tương quan cao có thể làm mất thông tin nghiệp vụ quan trọng.

## 1. Đa cộng tuyến là gì?

Giả sử ta dự đoán kết quả học tập từ ba đặc trưng:

- Số phút xem video.
- Số phút làm bài tập.
- Tổng số phút học, được tính bằng tổng hai giá trị trên.

Nếu luôn có:

\[
X_{\mathrm{total}}=X_{\mathrm{video}}+X_{\mathrm{exercise}},
\]

thì ba cột không cung cấp ba chiều thông tin độc lập. Một cột có thể được tính chính xác từ hai cột còn lại. Đây là **phụ thuộc tuyến tính hoàn hảo**.

Trong mô hình hồi quy tuyến tính:

\[
y=\beta_0+\beta_1X_1+\beta_2X_2+\cdots+\beta_pX_p+\epsilon,
\]

ma trận thiết kế \(X\) chứa các cột đặc trưng. Khi một cột có thể biểu diễn như tổ hợp tuyến tính của các cột khác, ma trận \(X\) không còn đủ hạng (*rank deficient*). Khi đó, nhiều bộ hệ số có thể tạo ra cùng một giá trị dự đoán; nghiệm OLS không xác định duy nhất nếu không áp dụng một quy ước hoặc regularization.

**Đa cộng tuyến** thường dùng để mô tả tình huống các đặc trưng có quan hệ tuyến tính mạnh với nhau, khiến việc tách riêng tác động của từng đặc trưng trở nên khó khăn. Có hai trường hợp:

- **Perfect multicollinearity:** phụ thuộc tuyến tính chính xác, ví dụ tổng bằng tổng của hai thành phần hoặc tổng các biến giả bằng 1 khi có intercept.
- **High/near multicollinearity:** phụ thuộc gần đúng, ví dụ hai phép đo gần như cùng phản ánh mức độ hoạt động; nghiệm vẫn có thể tính được nhưng hệ số trở nên nhạy với dữ liệu.

### Phụ thuộc tuyến tính không đồng nghĩa với quan hệ nhân quả

Nếu số phút học và số bài hoàn thành tương quan cao, điều đó không chứng minh tăng số phút học sẽ gây ra số bài hoàn thành tăng. Đa cộng tuyến là thuộc tính của **ma trận đặc trưng trong mô hình**, không phải bằng chứng về cơ chế nhân quả giữa các biến.

## 2. Tương quan cao, đa cộng tuyến và thông tin trùng lặp

Các khái niệm liên quan nhưng không giống nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Tương quan cặp cao | Hai biến có quan hệ tuyến tính mạnh | Số phút xem video và tổng phút học |
| Đa cộng tuyến | Một biến được giải thích mạnh bởi tổ hợp các biến khác | Tổng phút học phụ thuộc vào phút video và phút bài tập |
| Phụ thuộc phi tuyến | Biến liên hệ theo hàm không tuyến tính | Bình phương số giờ học được tạo từ số giờ học |
| Thông tin trùng lặp | Nhiều đặc trưng biểu diễn gần cùng một khái niệm | Số lần đăng nhập và số ngày có hoạt động |
| Quan hệ nhân quả | Thay đổi một biến gây ra thay đổi biến khác theo một cơ chế | Cần thiết kế và giả định nhân quả để kết luận |

Ma trận tương quan chỉ kiểm tra **từng cặp biến** theo một thước đo. Đa cộng tuyến có thể đến từ tổ hợp của nhiều biến mà không có một cặp nào có tương quan tuyệt đối cao. Ví dụ, một cột có thể là tổng của nhiều cột thành phần; khi đó cần kiểm tra cả ma trận và cấu trúc tạo đặc trưng.

Ngược lại, hai biến tương quan cao không nhất thiết phải loại một biến. Nếu một biến đo hành vi học trực tiếp còn biến kia đo mức độ tiếp xúc nội dung, cả hai có thể có giá trị dự báo riêng trong nhóm hoặc tình huống khác nhau. Quyết định phụ thuộc vào **mục tiêu, độ ổn định, khả năng đo lường và chi phí vận hành**.

## 3. Nguồn tạo ra đặc trưng có quan hệ phụ thuộc

### Biến tổng hợp và biến thành phần

Ví dụ:

\[
\text{total\_minutes}
=\text{video\_minutes}+\text{exercise\_minutes}.
\]

Nếu đưa đồng thời tổng và tất cả thành phần vào hồi quy tuyến tính có intercept, tồn tại quan hệ tuyến tính hoàn hảo. Cần quyết định mô hình cần:

- **Tổng** để biểu diễn quy mô hoạt động chung; hoặc
- **Các thành phần** để phân biệt cách người học sử dụng thời gian; hoặc
- Một cấu trúc khác, ví dụ tổng cộng với tỷ trọng video/bài tập, nhưng phải tránh đưa cả tổng và toàn bộ thành phần theo cách tạo phụ thuộc chính xác.

### Biến tỷ lệ và mẫu số

Ví dụ:

\[
\text{completion\_rate}
=\frac{\text{completed\_lessons}}{\text{assigned\_lessons}}.
\]

Tỷ lệ có quan hệ toán học với tử số và mẫu số. Đưa cả ba vào một mô hình có thể tạo quan hệ phi tuyến hoặc gần tuyến tính phụ thuộc phạm vi giá trị. Ngoài ra, cùng một tỷ lệ 80% có ý nghĩa khác nhau khi hoàn thành 4/5 bài và 80/100 bài; mẫu số chứa thông tin về độ tin cậy và quy mô.

### Biến giả (one-hot/dummy variables)

Một biến phân loại có \(K\) nhóm được mã hóa thành \(K\) cột one-hot. Mỗi dòng có đúng một cột bằng 1:

\[
D_1+D_2+\cdots+D_K=1.
\]

Nếu mô hình cũng có intercept, tổng \(K\) cột bằng intercept tạo **dummy variable trap**. Cách phổ biến là bỏ một nhóm tham chiếu (reference category), hoặc dùng mã hóa/regularization phù hợp.

### Đặc trưng đa thức và tương tác

Nếu có \(X\), việc tạo \(X^2\) không tạo phụ thuộc tuyến tính hoàn hảo trong mọi dữ liệu, nhưng hai cột có thể tương quan mạnh, nhất là khi \(X\) chỉ dao động trong một vùng hẹp hoặc không được center. Tương tác \(X_1X_2\) cũng có thể tương quan với các thành phần khi chúng không được chuẩn hóa hoặc có trung bình khác 0.

Centering có thể giúp giảm tương quan không cần thiết giữa các thành phần trong mô hình đa thức/tương tác, nhưng **không xóa quan hệ toán học thực sự** và không phải giải pháp chung cho mọi loại đa cộng tuyến.

### Cửa sổ thời gian chồng lấn

Các đặc trưng như số phiên 7 ngày, số phiên 14 ngày và số phiên 30 ngày được tính từ các cửa sổ lồng nhau. Chúng thường tương quan mạnh vì cửa sổ ngắn là một phần của cửa sổ dài. Tương tự, số bài hoàn thành tích lũy và số bài hoàn thành trong tháng có thể phụ thuộc đáng kể.

### Các phép đo cùng một khái niệm

Ví dụ, số phút học, số sự kiện học và số phiên có thể cùng phản ánh mức độ hoạt động. Chúng không nhất thiết phụ thuộc chính xác nhưng có thể mang thông tin chồng lấn. Cần xem liệu mỗi phép đo có đóng góp thêm thông tin hữu ích và ổn định hay không.

## 4. Vì sao đa cộng tuyến gây khó khăn?

### Hệ số OLS trở nên không ổn định

Trong hồi quy tuyến tính, phương sai của ước lượng hệ số có liên quan đến:

\[
\operatorname{Var}(\hat\beta\mid X)
=\sigma^2(X^\top X)^{-1}
\]

trong điều kiện ma trận khả nghịch và các giả định OLS thích hợp. Khi các cột gần phụ thuộc tuyến tính, \(X^\top X\) gần suy biến; một số hướng trong không gian đặc trưng có thông tin rất ít. Phương sai hệ số theo những hướng đó có thể lớn.

Hệ quả thường thấy:

- Hệ số thay đổi nhiều khi thêm/bớt một vài mẫu.
- Sai số chuẩn tăng, khoảng tin cậy rộng.
- Dấu của hệ số có thể đảo khi thay đổi tập huấn luyện hoặc biến được đưa vào.
- Một biến có hệ số không có ý nghĩa thống kê dù cả nhóm biến liên quan dự báo tốt.

### Dự đoán vẫn có thể tốt

Đa cộng tuyến không nhất thiết làm mô hình dự đoán kém trên dữ liệu cùng phân phối. Nếu hai đặc trưng gần như thay thế nhau, mô hình vẫn có thể dự đoán chính xác nhờ tổ hợp của chúng, dù không thể tách ổn định hệ số riêng.

Tuy nhiên, khi phân phối thay đổi, một biến thay thế có thể không còn sẵn có hoặc quan hệ giữa các biến thay đổi. Mô hình dựa vào các đặc trưng phụ thuộc có thể nhạy khi phải ngoại suy ngoài vùng dữ liệu quan sát.

### Khó diễn giải tác động riêng

Nếu hai đặc trưng gần như luôn tăng cùng nhau, dữ liệu ít cung cấp tình huống một biến tăng trong khi biến kia giữ nguyên. Do đó, câu hỏi “giữ các biến khác cố định, tăng X một đơn vị sẽ ảnh hưởng thế nào?” có thể không được dữ liệu hỗ trợ tốt.

**Phân biệt hai mục tiêu:**

- **Dự báo:** quan tâm dự đoán có chính xác và ổn định trên dữ liệu mới hay không.
- **Suy luận/diễn giải hệ số:** quan tâm ước lượng tác động có ý nghĩa, ổn định và phù hợp giả định hay không.

Một cách xử lý tốt cho mục tiêu dự báo chưa chắc phù hợp cho mục tiêu suy luận. Không nên loại biến chỉ để VIF đẹp nếu biến đó là biến gây nhiễu quan trọng trong mô hình giải thích/nhân quả.

## 5. Kiểm tra ban đầu bằng thống kê và biểu đồ

### Ma trận tương quan

Với các đặc trưng số, có thể so sánh:

- **Pearson:** đo quan hệ tuyến tính.
- **Spearman:** đo quan hệ đơn điệu dựa trên thứ hạng, ít phụ thuộc thang đo hơn.
- **Kendall:** một lựa chọn dựa trên thứ tự cặp, hữu ích trong một số dữ liệu nhỏ hoặc nhiều ties.

Ma trận tương quan giúp tìm cặp cần xem xét, nhưng không thay thế kiểm tra phụ thuộc đa biến.

### Scatter plot và heatmap

Scatter plot giúp xác định quan hệ gần đường thẳng, quan hệ cong, cụm con riêng biệt, một số điểm ảnh hưởng mạnh hoặc dữ liệu bị giới hạn phạm vi. Heatmap giúp quét nhanh nhiều cặp, nhưng có thể che cấu trúc nếu số biến lớn. Nên nhóm theo chủ đề, sắp xếp theo clustering hoặc chỉ xem những đặc trưng quan trọng đã chọn trước.

### Ví dụ minh họa

| Đặc trưng A | Đặc trưng B | Tương quan Pearson giả định | Câu hỏi cần hỏi |
|---|---|---:|---|
| Phút xem video | Tổng phút học | 0,93 | Tổng có bao gồm video không? |
| Số phiên 7 ngày | Số phiên 30 ngày | 0,78 | Hai cửa sổ có chồng lấn không? |
| Điểm quiz | Số bài đã làm | 0,42 | Có quan hệ phi tuyến hoặc theo nhóm không? |
| Video phút | Bài tập phút | 0,15 | Có thể vẫn tồn tại phụ thuộc với tổ hợp khác không? |

Các con số trên chỉ là ví dụ giả định. Tương quan cao là **tín hiệu điều tra**, không phải ngưỡng tự động loại biến.

## 6. Variance Inflation Factor (VIF)

VIF đo mức độ phương sai của hệ số hồi quy tăng lên do một đặc trưng có thể được giải thích bởi các đặc trưng còn lại.

Với đặc trưng \(X_j\), hồi quy \(X_j\) theo tất cả đặc trưng khác và lấy \(R_j^2\):

\[
\boxed{VIF_j=\frac{1}{1-R_j^2}.}
\]

Trong đó:

- \(R_j^2\) gần 0: các biến còn lại giải thích ít biến thiên của \(X_j\), VIF gần 1.
- \(R_j^2\) gần 1: \(X_j\) gần được xác định bởi các biến còn lại, VIF rất lớn.
- \(R_j^2=1\): phụ thuộc tuyến tính hoàn hảo, VIF tiến tới vô hạn/không xác định tùy cách tính.

**Tolerance** là nghịch đảo của VIF:

\[
\operatorname{Tolerance}_j=1/VIF_j=1-R_j^2.
\]

### Cách diễn giải

Các mốc 5 hoặc 10 thường được dùng làm **quy tắc kinh nghiệm** để gợi ý cần điều tra. Không có một ngưỡng đúng cho mọi bài toán. VIF cao có thể chấp nhận được nếu mục tiêu dự báo, hệ số không cần diễn giải riêng và kết quả ổn định; ngược lại VIF vừa phải vẫn có thể gây khó khăn khi mẫu nhỏ hoặc cần suy luận chính xác.

### VIF không cho biết biến nào phải bị xóa

Nếu VIF của cả ba biến đều cao, không có nghĩa phải xóa biến có VIF lớn nhất ngay lập tức. Hãy xem biến nào có ý nghĩa nghiệp vụ, chất lượng đo lường tốt hơn, có sẵn khi triển khai, được tạo tất định từ biến khác hay không, và mục tiêu là dự báo hay diễn giải hệ số.

VIF chủ yếu được dùng cho mô hình hồi quy có thiết kế phù hợp và các đặc trưng số/biến giả đã mã hóa. Với quan hệ phi tuyến, dữ liệu phân cụm hoặc cấu trúc phức tạp, cần thêm công cụ và hiểu biết miền.

## 7. Condition number và cấu trúc ma trận

Đa cộng tuyến có thể được xem qua các trị riêng của ma trận thiết kế hoặc ma trận tương quan đã chuẩn hóa. Nếu một số hướng có phương sai rất nhỏ so với hướng khác, ma trận có thể gần suy biến.

Condition number của ma trận \(X\) (theo chuẩn 2) là:

\[
\kappa(X)=\frac{\sigma_{\max}(X)}{\sigma_{\min}(X)},
\]

với \(\sigma_{\max}\) và \(\sigma_{\min}\) là singular values lớn nhất và nhỏ nhất khác 0. Condition number lớn cho thấy một số hướng trong dữ liệu khó phân biệt về mặt số học.

### Cần chuẩn hóa trước khi diễn giải

Condition number của ma trận đặc trưng chưa chuẩn hóa có thể rất lớn chỉ vì các cột khác đơn vị: phút học hàng trăm, tỷ lệ nằm trong [0,1], điểm quiz trong [0,100]. Vì vậy cần phân biệt điều kiện số do **thang đo khác nhau** với điều kiện số do **phụ thuộc tuyến tính thực sự**.

Có thể xem condition number của ma trận đã center/scale hoặc ma trận tương quan, đồng thời xem singular values và cấu trúc biến. Scale giúp đánh giá phụ thuộc theo đơn vị tương đối; nó không làm mất phụ thuộc tuyến tính.

## 8. Dummy variable trap và mã hóa biến phân loại

Giả sử biến thiết bị có ba nhóm: web, mobile, tablet. One-hot encoding đầy đủ tạo:

| Thiết bị | device_web | device_mobile | device_tablet |
|---|---:|---:|---:|
| Web | 1 | 0 | 0 |
| Mobile | 0 | 1 | 0 |
| Tablet | 0 | 0 | 1 |

Mỗi dòng thỏa:

\[
device\_web+device\_mobile+device\_tablet=1.
\]

Nếu hồi quy có intercept, một cột là tổ hợp tuyến tính của hai cột còn lại và intercept. Đây là phụ thuộc hoàn hảo.

### Cách xử lý phổ biến

1. **Bỏ một category làm mốc:** dùng hai cột, nhóm bị bỏ trở thành reference. Hệ số còn lại biểu diễn chênh lệch so với nhóm tham chiếu trong mô hình tuyến tính phù hợp.
2. **Không dùng intercept:** có thể giữ đủ các cột nếu thiết kế và mục tiêu phù hợp, nhưng diễn giải hệ số khác đi.
3. **Dùng encoder/regularization có chủ đích:** một số phương pháp xử lý dummy đầy đủ bằng penalty, nhưng cần hiểu cách xác định nghiệm và ý nghĩa hệ số.

Khi dùng one-hot cho mô hình dự báo, nên cấu hình encoder trong pipeline để học category từ train và xử lý category mới nhất quán. Không tự mã hóa train và test riêng rồi ghép cột theo vị trí.

## 9. Các cách xử lý đa cộng tuyến

Không có một phương pháp duy nhất. Hãy chọn theo mục tiêu và bằng chứng.

| Phương pháp | Ý tưởng | Phù hợp khi | Đánh đổi |
|---|---|---|---|
| Loại một biến dư thừa | Giữ một đại diện trong nhóm phụ thuộc | Một biến được suy ra hoặc gần trùng biến khác | Có thể mất thông tin riêng |
| Kết hợp thành chỉ số | Tạo feature tổng hợp có ý nghĩa | Nhiều phép đo cùng biểu diễn một khái niệm | Có thể che khác biệt thành phần |
| Center/scale | Thay đổi vị trí/thang đo để ổn định tính toán | Đặc trưng đa thức/tương tác, scale rất khác | Không xóa phụ thuộc thực |
| Ridge | Co hệ số bằng penalty L2 | Muốn ổn định dự báo với các biến tương quan | Hệ số không còn là OLS không chệch; khó chọn biến |
| Lasso | Penalty L1 có thể đưa một số hệ số về 0 | Muốn mô hình thưa | Với biến tương quan, lựa chọn có thể không ổn định |
| Elastic Net | Kết hợp L1 và L2 | Có nhóm biến tương quan, muốn cân bằng chọn biến và co hệ số | Cần tuning |
| PCA | Chuyển sang thành phần trực giao | Giảm chiều và dự báo khi diễn giải biến gốc không phải ưu tiên | Thành phần khó diễn giải |
| PLS | Tạo thành phần dùng cả X và y | Dự báo khi nhiều đặc trưng phụ thuộc | Cần chọn số thành phần trong CV |
| Thu thập thêm dữ liệu | Tăng biến thiên độc lập/đa dạng quan sát | Dữ liệu hiện tại không phân biệt được tác động | Tốn thời gian, không bảo đảm giải quyết nếu thiết kế vẫn lệch |

### A. Loại biến dư thừa có căn cứ

Nếu tổng phút học bằng chính xác tổng phút video và phút bài tập, hãy chọn cách biểu diễn phù hợp:

- Muốn tổng hoạt động: giữ tổng.
- Muốn phân biệt hành vi: giữ hai thành phần.
- Muốn cả quy mô lẫn cơ cấu: giữ tổng và một tỷ lệ thành phần (ví dụ tỷ lệ video), thay vì tổng và cả hai thành phần.

Đừng quyết định chỉ dựa trên VIF; hãy dựa vào câu hỏi nghiệp vụ và khả năng thu thập khi triển khai.

### B. Ridge, Lasso và Elastic Net

Ridge tối ưu:

\[
\min_\beta\left\{
\sum_i(y_i-\beta_0-x_i^\top\beta)^2
+\lambda\sum_j\beta_j^2
\right\}.
\]

Penalty L2 làm giảm độ lớn hệ số và thường giúp ổn định nghiệm khi đặc trưng tương quan. Ridge thường giữ tất cả hệ số khác 0.

Lasso thay penalty L2 bằng L1:

\[
\min_\beta\left\{
\sum_i(y_i-\beta_0-x_i^\top\beta)^2
+\lambda\sum_j|\beta_j|
\right\}.
\]

Lasso có thể đưa một số hệ số về 0. Tuy nhiên, khi nhiều đặc trưng tương quan cao, nó có thể chọn một biến đại diện tùy vào mẫu và regularization; lựa chọn có thể thay đổi qua các lần chia dữ liệu.

Elastic Net kết hợp:

\[
\min_\beta\left\{
\sum_i(y_i-\beta_0-x_i^\top\beta)^2
+\lambda\left[
\alpha\sum_j|\beta_j|
+\frac{1-\alpha}{2}\sum_j\beta_j^2
\right]\right\}.
\]

Tham số \(\alpha\) điều chỉnh mức pha trộn L1/L2 theo quy ước của công thức. Trong scikit-learn, tham số **l1_ratio** đóng vai trò tương ứng. Cần chuẩn hóa đặc trưng trong pipeline vì penalty phụ thuộc thang đo; intercept thường không bị penalty.

### C. PCA và PLS

PCA tạo các thành phần tuyến tính trực giao, sắp theo phương sai được giải thích của X. Có thể giảm số chiều và giảm tương quan tuyến tính giữa các thành phần chính.

Nhược điểm: thành phần là tổ hợp của nhiều biến gốc, nên khó giải thích trực tiếp. Nếu mục tiêu là hiểu tác động của từng biến gốc, PCA có thể làm câu trả lời kém rõ ràng.

PLS dùng cả X và y để tìm các thành phần có ích cho dự báo. Số thành phần phải được chọn trong cross-validation; không chọn bằng test.

## 10. Chọn cách xử lý theo loại mô hình

### Hồi quy tuyến tính và logistic regression

Đây là nhóm thường nhạy với đa cộng tuyến khi cần diễn giải hệ số. Cần xem VIF, condition number, sai số chuẩn, độ ổn định hệ số và khả năng ngoại suy. Regularization có thể cải thiện dự báo nhưng thay đổi cách diễn giải hệ số.

### Mô hình cây và ensemble cây

Decision tree, random forest và gradient boosting không cần nghịch đảo ma trận \(X^\top X\) như OLS, nên đa cộng tuyến thường không gây đúng kiểu bất ổn hệ số như hồi quy tuyến tính.

Tuy nhiên:

- Các biến tương quan có thể thay thế nhau ở các lần split.
- Feature importance có thể bị phân tán hoặc tập trung tùy cách chọn split.
- Permutation importance từng biến có thể đánh giá thấp giá trị của biến nếu biến tương quan còn lại vẫn mang thông tin tương tự.
- Khi phân phối thay đổi, cây có thể dựa vào biến thay thế không còn đáng tin.

Vì vậy, “mô hình cây không cần xử lý đa cộng tuyến” là phát biểu quá rộng. Có thể không cần loại biến chỉ vì tương quan cao, nhưng vẫn nên kiểm tra tính ổn định, khả năng diễn giải và drift.

### KNN, SVM và mô hình dựa trên khoảng cách

Đặc trưng dư thừa hoặc có scale lớn có thể làm thay đổi khoảng cách giữa các điểm. Chuẩn hóa và chọn feature có ý nghĩa thường quan trọng. Nếu hai biến gần như đo cùng một tín hiệu, chúng có thể vô tình làm tín hiệu đó được tính trọng số nhiều lần trong khoảng cách.

### Mô hình xác suất và suy luận nhân quả

Nếu cần ước lượng hệ số có ý nghĩa suy luận, không nên xóa biến gây nhiễu chỉ vì nó tương quan với biến giải thích chính. Cần dựa trên sơ đồ nhân quả, giả định nhận diện và mục tiêu ước lượng. Đa cộng tuyến có thể làm khoảng tin cậy rộng nhưng loại nhầm biến quan trọng có thể tạo bias nghiêm trọng hơn.

## 11. Quy trình thực hành phát hiện và xử lý

~~~mermaid
flowchart TD
    A["Xác định mục tiêu: dự báo hay suy luận"] --> B["Kiểm kê feature và nguồn tạo"]
    B --> C["Kiểm tra quan hệ toán học / dummy / cửa sổ"]
    C --> D["EDA: correlation, scatter, VIF, condition number"]
    D --> E{"Có phụ thuộc gây vấn đề?"}
    E -->|"Không rõ hoặc không ảnh hưởng mục tiêu"| F["Giữ, ghi nhận và theo dõi"]
    E -->|"Có"| G["Chọn xử lý theo miền và mô hình"]
    G --> H["Loại/kết hợp/regularize/PCA hoặc thiết kế lại"]
    H --> I["Fit trong cross-validation trên train"]
    I --> J["So sánh metric, độ ổn định, diễn giải"]
    J --> K["Khóa pipeline và đánh giá test cuối"]
~~~

Một quy trình chi tiết:

1. **Định nghĩa mục tiêu:** dự báo, giải thích hệ số, hay suy luận tác động?
2. **Kiểm kê feature:** đơn vị, nguồn, công thức, thời điểm có sẵn, nhóm biến.
3. **Kiểm tra tất định:** cột trùng, tổng-thành phần, one-hot đầy đủ, tỷ lệ và cửa sổ lồng nhau.
4. **Khám phá:** correlation, scatter, VIF và condition number trên train.
5. **Chọn chiến lược:** giữ, loại một biến, kết hợp, regularization hoặc giảm chiều.
6. **Đánh giá trong CV:** fit mọi bước học được bên trong từng fold.
7. **So sánh:** chất lượng dự báo, độ ổn định hệ số, độ ổn định feature selection và chi phí triển khai.
8. **Kiểm tra test cuối:** chỉ sau khi đã khóa thiết kế.
9. **Ghi lại quyết định:** biến nào giữ/bỏ, lý do, phiên bản và giả định.

## 12. Python: kiểm tra tương quan và VIF trên tập train

Ví dụ sau dùng pandas, statsmodels và scikit-learn. Dữ liệu giả lập gồm phút video, phút làm bài và tổng phút. Tổng được tạo chính xác từ hai thành phần nên sẽ cho thấy phụ thuộc tuyến tính hoàn hảo.

~~~python
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.impute import SimpleImputer
from statsmodels.stats.outliers_influence import variance_inflation_factor
from statsmodels.tools.tools import add_constant

rng = np.random.default_rng(42)
n = 1000

video_minutes = rng.normal(80, 20, n).clip(0, None)
exercise_minutes = rng.normal(50, 15, n).clip(0, None)

data = pd.DataFrame({
    "video_minutes": video_minutes,
    "exercise_minutes": exercise_minutes,
})
data["total_minutes"] = (
    data["video_minutes"] + data["exercise_minutes"]
)
data["quiz_score"] = (
    50 + 0.08 * data["video_minutes"]
    + 0.12 * data["exercise_minutes"]
    + rng.normal(0, 8, n)
)

train, test = train_test_split(
    data, test_size=0.2, random_state=42
)

features = [
    "video_minutes",
    "exercise_minutes",
    "total_minutes",
]

# Kiểm tra tương quan trên train.
print(train[features].corr(method="pearson").round(3))

# VIF trên train. Impute được fit trên train nếu có missing.
imputer = SimpleImputer(strategy="median")
X_vif = pd.DataFrame(
    imputer.fit_transform(train[features]),
    columns=features,
    index=train.index,
)
X_vif = add_constant(X_vif, has_constant="add")

vif_table = pd.DataFrame({
    "feature": X_vif.columns,
    "VIF": [
        variance_inflation_factor(X_vif.to_numpy(), i)
        for i in range(X_vif.shape[1])
    ],
})
print(vif_table[vif_table["feature"] != "const"])

# Một biểu diễn khác: tổng hoạt động và tỷ trọng video.
alternative = pd.DataFrame({
    "total_minutes": train["total_minutes"],
    "video_share": (
        train["video_minutes"]
        / train["total_minutes"].replace(0, np.nan)
    ),
})
print(alternative.describe())
~~~

Diễn giải:

- Ba cột video, exercise và total có quan hệ tất định, vì vậy không nên đưa cả ba vào OLS có intercept như ba biến độc lập.
- Một cách biểu diễn thay thế là tổng hoạt động và tỷ trọng video. Khi tổng bằng 0, tỷ trọng không xác định; cần có cờ hoặc quy tắc riêng thay vì tự chia cho 0.
- VIF có thể rất lớn hoặc vô hạn với phụ thuộc hoàn hảo; hành vi hiển thị cụ thể phụ thuộc thư viện và độ chính xác số.
- Chỉ tính VIF trên **train** để phân tích thiết kế đặc trưng; không dùng test để quyết định loại biến.
- Trong ví dụ không có missing, bước imputer chỉ minh họa cách đặt tiền xử lý; với dữ liệu thật phải fit imputer riêng trong từng fold nếu dùng CV.

## 13. Python: so sánh OLS, Ridge và Elastic Net trong pipeline

Ví dụ dưới minh họa cách đưa preprocessing và lựa chọn regularization vào GridSearchCV, để scaler/encoder được fit lại trong từng fold. Dữ liệu tổng hợp có hai đặc trưng gần trùng nhau.

~~~python
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression, Ridge, ElasticNet
from sklearn.model_selection import KFold, GridSearchCV
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

rng = np.random.default_rng(7)
n = 1200

activity = rng.normal(10, 3, n)
activity_proxy = activity + rng.normal(0, 0.15, n)
quiz_count = rng.poisson(5, n)
device = rng.choice(["web", "mobile", "tablet"], n, p=[0.5, 0.4, 0.1])

y = (
    2.5 * activity
    + 0.8 * quiz_count
    + (device == "mobile") * 1.2
    + rng.normal(0, 4, n)
)

X = pd.DataFrame({
    "activity": activity,
    "activity_proxy": activity_proxy,
    "quiz_count": quiz_count,
    "device": device,
})

numeric_features = ["activity", "activity_proxy", "quiz_count"]
categorical_features = ["device"]

numeric_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
])
categorical_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("onehot", OneHotEncoder(
        drop="first",
        handle_unknown="ignore",
    )),
])

preprocessor = ColumnTransformer([
    ("num", numeric_pipeline, numeric_features),
    ("cat", categorical_pipeline, categorical_features),
])

cv = KFold(n_splits=5, shuffle=True, random_state=7)

models = {
    "OLS": LinearRegression(),
    "Ridge": Ridge(),
    "ElasticNet": ElasticNet(max_iter=20000),
}

search_spaces = {
    "OLS": {},
    "Ridge": {"model__alpha": [0.01, 0.1, 1.0, 10.0, 100.0]},
    "ElasticNet": {
        "model__alpha": [0.001, 0.01, 0.1, 1.0],
        "model__l1_ratio": [0.1, 0.5, 0.9],
    },
}

for name, estimator in models.items():
    pipeline = Pipeline([
        ("preprocess", preprocessor),
        ("model", estimator),
    ])
    search = GridSearchCV(
        pipeline,
        param_grid=search_spaces[name],
        scoring="neg_root_mean_squared_error",
        cv=cv,
        refit=True,
    )
    search.fit(X, y)
    print(
        name,
        "best CV RMSE:",
        -search.best_score_,
        "params:",
        search.best_params_,
    )
~~~

Mục tiêu của thí nghiệm là so **RMSE trên cùng các fold**, không phải khẳng định Ridge hoặc Elastic Net luôn tốt hơn OLS. Với đặc trưng tương quan, Ridge thường làm hệ số ổn định hơn; Elastic Net có thể tạo mô hình thưa hơn, nhưng lựa chọn giữa các biến gần trùng có thể thay đổi theo mẫu.

Trong một bài toán thực tế, nên có tập test cuối chưa tham gia GridSearchCV. Ví dụ trên dùng toàn bộ dữ liệu tổng hợp cho CV để minh họa pipeline; nếu cần báo cáo hiệu năng cuối, hãy tách test trước, tuning chỉ trên train, rồi đánh giá test một lần.

## 14. Cách đọc hệ số khi đặc trưng tương quan

Giả sử mô hình hồi quy có:

\[
\hat y=10+2{,}1X_{\mathrm{video}}-1{,}3X_{\mathrm{total}}.
\]

Không nên diễn giải ngay rằng video tăng làm kết quả tăng 2,1 đơn vị còn tổng phút tăng làm kết quả giảm 1,3 đơn vị. Vì total chứa video, việc “tăng video trong khi giữ total cố định” đồng nghĩa thay đổi thành phần khác theo một cách cụ thể. Hệ số là quan hệ có điều kiện theo các biến trong mô hình, không phải hiệu ứng độc lập tự nhiên.

Khi đặc trưng tương quan cao:

- Báo cáo hệ số kèm sai số chuẩn/khoảng tin cậy và độ nhạy qua các split.
- Xem hệ số của **nhóm biến** hoặc một contrast có ý nghĩa nghiệp vụ, thay vì chỉ từng biến riêng.
- Kiểm tra các biến có thay đổi dấu khi thêm/bớt biến liên quan không.
- Nếu mục tiêu là dự báo, xem hiệu năng ngoài mẫu và độ ổn định thay vì diễn giải quá mức hệ số.
- Nếu mục tiêu là nhân quả, xây dựng mô hình dựa trên giả định nhân quả và thiết kế nhận diện; VIF không thay thế bước này.

## 15. Đánh giá lựa chọn đặc trưng và độ ổn định

Một phương án xử lý đa cộng tuyến cần được so sánh trên nhiều chiều:

| Tiêu chí | Câu hỏi |
|---|---|
| Chất lượng dự báo | RMSE, MAE, log-loss, AUC hoặc metric phù hợp có cải thiện không? |
| Độ ổn định hệ số | Hệ số có đổi dấu/độ lớn đáng kể giữa các fold không? |
| Độ ổn định chọn biến | Lasso/selection có chọn cùng feature qua các fold không? |
| Khả năng diễn giải | Biến hoặc thành phần mới có ý nghĩa với người dùng nghiệp vụ không? |
| Chi phí vận hành | Feature có sẵn, tính đúng hạn và nhất quán trong production không? |
| Khái quát hóa | Kết quả có ổn định theo thời gian/cohort/nhóm không? |

### Kiểm tra ổn định bằng nhiều fold

Nếu một trong hai biến gần trùng được chọn ở fold này nhưng biến kia được chọn ở fold khác, đó có thể là dấu hiệu mô hình có **khó khăn phân biệt đóng góp riêng**. Dự đoán tổng thể vẫn có thể ổn định. Hãy báo cáo tần suất chọn biến và metric theo fold, không chỉ một danh sách feature cuối.

### Feature selection phải nằm trong cross-validation

Nếu tính correlation/VIF hoặc chọn feature một lần trên toàn bộ dữ liệu trước khi cross-validation, thông tin từ validation fold đã ảnh hưởng quyết định chọn biến. Kết quả CV có thể lạc quan.

Thiết kế đúng:

1. Chia outer train/validation hoặc dùng CV.
2. Trong mỗi fold, tính imputer, scaler, VIF/feature selector chỉ từ phần train của fold.
3. Transform phần validation fold bằng đối tượng đã fit.
4. Chọn cấu hình bằng kết quả các fold.
5. Refit trên toàn bộ train sau khi khóa lựa chọn.
6. Đánh giá test cuối chưa tham gia chọn feature/ngưỡng.

Một số phép kiểm tra cấu trúc tất định dựa trên schema có thể được xác định trước khi chia dữ liệu; nhưng bất kỳ ngưỡng hoặc lựa chọn nào học từ phân phối quan sát cần nằm trong quy trình fit thích hợp.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Hai biến tương quan cao thì phải xóa một.” | Cần xem mục tiêu, ý nghĩa riêng, độ ổn định và khả năng đo lường. |
| “VIF trên 5 luôn là lỗi.” | 5/10 chỉ là mốc kinh nghiệm; VIF phải được diễn giải theo mục tiêu và mẫu. |
| “Đa cộng tuyến làm mọi dự đoán sai.” | Hệ số có thể không ổn định trong khi dự báo nội suy vẫn tốt. |
| “Tương quan thấp từng cặp nghĩa là không có đa cộng tuyến.” | Tổ hợp nhiều biến vẫn có thể phụ thuộc tuyến tính. |
| “StandardScaler giải quyết đa cộng tuyến.” | Scale giúp đơn vị/cải thiện tính toán; không xóa phụ thuộc tuyến tính. |
| “PCA giữ nguyên khả năng diễn giải của biến gốc.” | Thành phần chính là tổ hợp tuyến tính, thường khó diễn giải theo từng feature ban đầu. |
| “Lasso luôn chọn đúng biến quan trọng nhất.” | Với biến tương quan, biến được chọn có thể không ổn định và phụ thuộc mẫu/penalty. |
| “Mô hình cây không bị ảnh hưởng bởi feature tương quan.” | Dự báo có thể ít nhạy kiểu OLS nhưng feature importance và split có thể không ổn định. |
| “Bỏ biến gây đa cộng tuyến luôn tốt cho suy luận.” | Có thể loại nhầm biến gây nhiễu hoặc biến quan trọng theo mô hình nhân quả. |
| “Tính VIF trên toàn bộ dữ liệu rồi CV là được.” | Feature selection phải nằm trong CV để tránh thông tin validation ảnh hưởng lựa chọn. |
| “Dummy variable trap chỉ xảy ra với mô hình tuyến tính.” | Phụ thuộc trong ma trận vẫn tồn tại; hậu quả và cách dùng của từng estimator khác nhau. |
| “Tổng và các thành phần luôn nên cùng xuất hiện.” | Có thể tạo phụ thuộc hoàn hảo; chọn biểu diễn phù hợp với câu hỏi. |

## 17. Bài tập tự kiểm tra

Hãy giải trước khi xem gợi ý.

### Bài 1 — Nhận diện phụ thuộc hoàn hảo

Một mô hình có intercept và ba đặc trưng:

\[
X_1=\text{video minutes},\quad
X_2=\text{exercise minutes},\quad
X_3=X_1+X_2.
\]

1. Ba cột có thể cùng xuất hiện trong OLS không?
2. Nêu hai cách biểu diễn thay thế nếu mục tiêu là dự đoán.

### Bài 2 — Tính VIF

Một đặc trưng \(X_j\) được hồi quy theo các đặc trưng còn lại và có \(R_j^2=0{,}8\).

1. Tính VIF.
2. Tolerance bằng bao nhiêu?
3. VIF đó có tự động chứng minh cần loại biến không?

### Bài 3 — Dummy variable trap

Biến thiết bị có ba nhóm web, mobile, tablet. Mô hình có intercept và ba cột one-hot.

1. Viết quan hệ tuyến tính gây phụ thuộc.
2. Cách mã hóa tham chiếu phổ biến là gì?
3. Nhóm bị bỏ có biến mất khỏi dữ liệu không?

### Bài 4 — Chọn phương pháp

Bạn có 40 đặc trưng số tương quan cao và mục tiêu là dự báo điểm hoàn thành. Hãy nêu:

- Một baseline không regularization.
- Một phương pháp regularization.
- Một phương pháp giảm chiều.
- Ba tiêu chí để chọn cấu hình cuối.

### Bài 5 — Phân biệt dự báo và suy luận

Một nhóm muốn ước lượng tác động riêng của số phút luyện tập lên điểm thi. Số phút xem video, số phút làm bài và tổng phút học có quan hệ gần tuyến tính. Vì sao chỉ xóa biến có VIF cao nhất có thể không phù hợp? Cần xem xét điều gì trước khi chọn mô hình?

### Gợi ý tự đối chiếu

1. Không thể ước lượng duy nhất ba hệ số cùng intercept vì \(X_3=X_1+X_2\). Có thể dùng tổng và tỷ trọng video, hoặc chỉ giữ hai thành phần tùy mục tiêu.
2. \(VIF=1/(1-0{,}8)=5\); tolerance \(=1/5=0{,}2\). Đây là dấu hiệu cần điều tra, không tự quyết định loại biến.
3. \(D_{\mathrm{web}}+D_{\mathrm{mobile}}+D_{\mathrm{tablet}}=1\). Bỏ một nhóm làm reference, ví dụ web; người dùng web vẫn được biểu diễn bằng giá trị 0 ở các dummy còn lại và intercept/reference.
4. Baseline OLS; Ridge hoặc Elastic Net; PCA; chọn bằng CV theo RMSE/MAE, độ ổn định và chi phí/khả năng diễn giải. Test cuối giữ độc lập.
5. Mục tiêu là suy luận tác động riêng, không chỉ dự báo. Cần xác định estimand, sơ đồ nhân quả, vai trò của từng biến, biến gây nhiễu, khả năng có đủ biến thiên độc lập và giả định nhận diện. Loại biến chỉ theo VIF có thể tạo omitted-variable bias hoặc thay đổi câu hỏi nghiên cứu.

## 18. Checklist trước khi xử lý đa cộng tuyến

| Hạng mục | Câu hỏi |
|---|---|
| Mục tiêu | Dự báo, diễn giải hệ số hay suy luận nhân quả? |
| Định nghĩa | Đặc trưng có đơn vị, công thức và nguồn dữ liệu rõ ràng không? |
| Phụ thuộc tất định | Có cột tổng-thành phần, dummy đầy đủ, tỷ lệ hoặc biến trùng không? |
| Tương quan | Đã xem Pearson/Spearman, scatter và quan hệ theo nhóm chưa? |
| VIF | Tính trên tập train/fold phù hợp và diễn giải như chỉ báo chưa? |
| Condition number | Đã xét ảnh hưởng của scale và singular values chưa? |
| Xử lý | Loại, kết hợp, Ridge/Lasso/Elastic Net, PCA hay giữ nguyên có lý do? |
| Cross-validation | Feature selection và tuning có nằm trong CV không? |
| Đánh giá | Metric dự báo, độ ổn định hệ số/chọn biến và nhóm dữ liệu có được so sánh không? |
| Triển khai | Đặc trưng có sẵn, ổn định và không phụ thuộc pipeline khó tái tạo không? |
| Truy vết | Có lưu feature list, công thức, ngưỡng, phiên bản và lý do thay đổi không? |

**Ghi nhớ:** Đa cộng tuyến khiến dữ liệu khó tách riêng thông tin của các đặc trưng có quan hệ tuyến tính; hậu quả rõ nhất thường là **hệ số và diễn giải thiếu ổn định**, không nhất thiết là dự đoán luôn kém. Hãy kết hợp kiểm tra cấu trúc đặc trưng, correlation, VIF và condition number, sau đó chọn cách xử lý theo mục tiêu. Mọi bước lựa chọn dựa trên dữ liệu phải được fit trong train/fold, đánh giá trên dữ liệu chưa dùng để lựa chọn và ghi rõ phần thông tin đã được giữ, loại hoặc biến đổi.
