# Phân tích residual theo giá trị dự đoán, nhóm và thời gian

Một mô hình hồi quy có thể đạt MAE hoặc RMSE khá tốt trên toàn bộ tập dữ liệu nhưng vẫn mắc sai số có hệ thống ở một vùng giá trị, một nhóm đối tượng hoặc một giai đoạn cụ thể. Chẳng hạn, mô hình dự đoán thấp ở các đơn hàng giá trị lớn, dự đoán cao ở một khu vực nhất định hoặc sai số tăng dần vào cuối quý. Các vấn đề này có thể bị che khuất khi chỉ nhìn một metric tổng hợp.

**Residual (phần dư)** là chênh lệch giữa giá trị thực tế và giá trị dự đoán. Phân tích residual theo giá trị dự đoán, nhóm và thời gian giúp tìm ra cấu trúc còn sót lại trong sai số. Nếu residual có xu hướng, độ phân tán thay đổi, khác biệt theo nhóm hoặc tự tương quan theo thời gian, mô hình có thể đang thiếu đặc trưng, dùng sai dạng hàm, bỏ qua mùa vụ hoặc không mô tả được sự khác biệt giữa các phân khúc.

Bài học này trình bày cách tạo residual đúng quy ước, đọc residual-versus-fitted plot, phân tích theo nhóm và thời gian, tính các thống kê có ý nghĩa, phân biệt ngoại lệ với điểm ảnh hưởng mạnh, và dùng scikit-learn cùng pandas để xây dựng quy trình chẩn đoán. Một nguyên tắc xuyên suốt là residual trên dữ liệu train thường lạc quan; khi chọn mô hình hoặc đánh giá khả năng khái quát hóa, cần ưu tiên residual ngoài mẫu từ validation, cross-validation hoặc test được giữ độc lập.

Sau bài học, người học có thể:

1. Định nghĩa residual và phân biệt residual với prediction error, absolute error.
2. Diễn giải dấu và độ lớn residual theo một quy ước nhất quán.
3. Phân tích residual theo giá trị dự đoán để phát hiện phi tuyến và phương sai thay đổi.
4. Tổng hợp residual theo nhóm để phát hiện sai số có hệ thống giữa các phân khúc.
5. Phân tích residual theo thời gian để nhận diện xu hướng, mùa vụ và phụ thuộc nối tiếp.
6. Phân biệt outlier, high-leverage point và influential observation.
7. Chọn metric và biểu đồ phù hợp cho từng lát cắt.
8. Tránh leakage khi tạo residual ngoài mẫu và so sánh mô hình.
9. Dùng Pipeline, pandas và matplotlib để tạo báo cáo residual.
10. Đề xuất hành động cải thiện mô hình dựa trên bằng chứng residual.

## 1. Residual là gì?

### 1.1. Định nghĩa và quy ước dấu

Với quan sát i, ký hiệu:
- \(y_i\): giá trị thực tế.
- \(\hat y_i\): giá trị dự đoán.
- \(e_i\): residual.

Trong bài học này, dùng quy ước:

\[
e_i=y_i-\hat y_i.
\]

Do đó:
- \(e_i>0\): mô hình dự đoán thấp hơn thực tế (underprediction).
- \(e_i<0\): mô hình dự đoán cao hơn thực tế (overprediction).
- \(e_i=0\): dự đoán đúng tại quan sát đó.

Một số tài liệu dùng \(\hat y_i-y_i\). Hai quy ước chỉ khác dấu; điều quan trọng là phải ghi rõ trước khi diễn giải biểu đồ hoặc so sánh báo cáo.

### 1.2. Residual và error không hoàn toàn đồng nghĩa

Trong mô hình hồi quy, residual thường chỉ chênh lệch quan sát được trên dữ liệu đã có nhãn. Prediction error có thể được dùng rộng hơn cho sai số dự đoán trên dữ liệu mới. Sai số thực sự của quá trình sinh dữ liệu không quan sát trực tiếp vì ta không biết giá trị kỳ vọng có điều kiện thật.

Residual train được tính trên chính dữ liệu đã dùng fit mô hình. Residual validation/test được tính trên dữ liệu chưa dùng để fit mô hình. Hai loại này trả lời câu hỏi khác nhau:
- Train residual: mô hình khớp dữ liệu đã học đến mức nào?
- Out-of-sample residual: mô hình dự đoán dữ liệu chưa thấy ra sao?

### 1.3. Residual, absolute error và squared error

Từ residual:
- Absolute error: \(|e_i|\).
- Squared error: \(e_i^2\).
- Relative error: \(e_i/y_i\), chỉ có ý nghĩa khi mẫu số phù hợp và khác 0.

Residual giữ dấu nên giúp phát hiện thiên lệch dự đoán. Absolute/squared error bỏ dấu để đo độ lớn sai số. Nếu chỉ nhìn MAE hoặc RMSE, sai lệch dương và âm có thể triệt tiêu khi lấy trung bình residual.

### 1.4. Residual không phải nhiễu thật

Trong mô hình:

\[
Y=f(X)+\varepsilon,
\]

ta không quan sát trực tiếp \(f(X)\) và \(\varepsilon\). Residual là đại lượng tính được sau khi ước lượng mô hình:

\[
e_i=y_i-\hat f(x_i).
\]

Residual có thể chứa cả nhiễu ngẫu nhiên lẫn cấu trúc mà mô hình chưa học được. Phân tích residual nhằm tìm cấu trúc có thể giải thích hoặc cải thiện, không nhằm làm mọi residual bằng 0.

## 2. Vì sao phân tích residual theo ba lát cắt?

Ba câu hỏi cốt lõi:

1. **Theo giá trị dự đoán:** mô hình sai theo mức đầu ra nào? Sai số có tăng ở vùng giá trị cao, hoặc có dạng cong?
2. **Theo nhóm:** mô hình có dự đoán thiên lệch cho một khu vực, loại sản phẩm, nhóm khách hàng hoặc loại thiết bị không?
3. **Theo thời gian:** mô hình có suy giảm, bỏ lỡ mùa vụ hoặc tạo chuỗi sai số có cấu trúc không?

Các lát cắt bổ sung cho nhau. Một residual trung bình gần 0 trên toàn bộ dữ liệu không bảo đảm mô hình tốt trong từng nhóm. Một xu hướng theo thời gian có thể bị che bởi việc các nhóm có xu hướng ngược chiều. Vì vậy, nên xem đồng thời biểu đồ tổng thể và thống kê phân tầng.

## 3. Phân tích residual theo giá trị dự đoán

### 3.1. Residual-versus-fitted plot

Trục x là giá trị dự đoán \(\hat y_i\), trục y là residual \(e_i\). Một mô hình phù hợp thường có:
- Residual phân bố quanh đường 0.
- Không có đường cong hoặc xu hướng rõ ràng.
- Độ phân tán tương đối ổn định nếu giả định phương sai không đổi phù hợp.
- Không có vùng fitted value mà residual chủ yếu cùng dấu.

Đây là chẩn đoán trực quan, không phải một kiểm định duy nhất quyết định mô hình đúng hay sai.

### 3.2. Mẫu hình cong

Nếu residual dương ở vùng fitted thấp, âm ở vùng giữa và dương ở vùng cao, có thể mô hình đang bỏ qua quan hệ phi tuyến. Ví dụ, mô hình tuyến tính cố gắng mô tả một quan hệ hình chữ U.

Hướng điều tra:
- Thử biến đổi đặc trưng.
- Thêm polynomial/spline terms nếu có cơ sở.
- Kiểm tra tương tác giữa các đặc trưng.
- So sánh mô hình tuyến tính với mô hình phi tuyến trên validation.

Không thêm bậc đa thức chỉ để làm biểu đồ train đẹp hơn; cần đánh giá trên dữ liệu ngoài mẫu.

### 3.3. Residual tăng theo mức dự đoán

Nếu residual có độ phân tán nhỏ ở fitted value thấp nhưng lớn dần ở fitted value cao, có thể có heteroscedasticity (phương sai sai số thay đổi). Ví dụ, dự đoán giá căn hộ càng cao thì sai số tuyệt đối càng lớn.

Hướng điều tra:
- Báo cáo MAE/RMSE theo bin giá trị dự đoán.
- Xem sai số tương đối hoặc log-scale nếu mục tiêu phù hợp.
- Cân nhắc biến đổi target.
- Cân nhắc mô hình hóa variance hoặc prediction interval.
- Kiểm tra xem một vài outlier có chi phối vùng giá trị cao không.

### 3.4. Residual theo bin dự đoán

Chia fitted values thành các bin, sau đó tính:
- Số mẫu trong bin.
- Mean residual để xem bias.
- Median residual để giảm ảnh hưởng outlier.
- MAE và RMSE để đo độ lớn sai số.
- Quantile của residual để hiểu bất đối xứng.

Có thể dùng quantile bins để mỗi bin có số mẫu tương đối cân bằng. Nếu nhiều fitted value trùng nhau, số bin thực tế có thể ít hơn yêu cầu; cần kiểm tra kết quả qcut.

### 3.5. Đường trung bình có điều kiện

Một đường smooth hoặc rolling mean residual có thể giúp nhận diện xu hướng mà scatter plot khó thấy. Nhưng smoothing phụ thuộc bandwidth/window. Không nên xem mọi dao động nhỏ là cấu trúc có ý nghĩa; đối chiếu số mẫu, khoảng bất định và kiến thức miền.

## 4. Phương sai thay đổi và hình dạng phân phối residual

### 4.1. Heteroscedasticity

Homoscedasticity là giả định phương sai residual có điều kiện tương đối ổn định:

\[
Var(\varepsilon\mid X)=\sigma^2.
\]

Heteroscedasticity xảy ra khi:

\[
Var(\varepsilon\mid X)=\sigma^2(X).
\]

Trong dự đoán, điều này có thể khiến sai số ở một số vùng lớn hơn vùng khác. Trong suy luận thống kê OLS, phương sai thay đổi còn ảnh hưởng đến sai số chuẩn và kiểm định nếu không xử lý phù hợp.

### 4.2. Dấu hiệu trên biểu đồ

- Hình phễu: độ phân tán tăng hoặc giảm theo fitted values.
- Hai cánh quạt: độ phân tán thay đổi ở hai đầu.
- Các dải riêng biệt: nhóm hoặc loại dữ liệu có variance khác nhau.
- Một vài điểm rất xa: có thể là outlier hoặc quan sát có ảnh hưởng.

Độ phân tán khác nhau giữa nhóm không nhất thiết là lỗi mô hình; có thể bản chất quá trình có mức bất định khác nhau. Cần xác định liệu điều đó ảnh hưởng đến mục tiêu dự đoán, khoảng dự đoán hay quyết định nghiệp vụ.

### 4.3. Histogram và Q–Q plot

Histogram cho thấy hình dạng phân phối residual: lệch, đuôi dài hoặc nhiều mode. Q–Q plot so sánh quantile residual với quantile của phân phối tham chiếu, thường là chuẩn.

Residual không chuẩn không tự động làm dự đoán vô dụng. Giả định chuẩn thường quan trọng hơn với một số suy luận và khoảng tin cậy tham số trong mô hình cổ điển. Với mục tiêu dự đoán, cần tập trung vào hiệu năng ngoài mẫu, bias, variance và phân phối lỗi liên quan đến ứng dụng.

### 4.4. Residual có đuôi dày

Một số ít sai số cực lớn có thể làm RMSE tăng mạnh trong khi MAE thay đổi ít hơn. Hãy:
- Kiểm tra các quan sát cực trị và nguồn dữ liệu.
- Báo MAE, RMSE và quantile absolute error.
- Xem lỗi có tập trung trong một nhóm hoặc thời gian không.
- Không xóa outlier chỉ vì nó làm metric xấu; cần xác định đó là lỗi dữ liệu hay tình huống thật cần mô hình xử lý.

## 5. Phân tích residual theo nhóm

### 5.1. Nhóm là gì?

Nhóm có thể được xác định theo:
- Khu vực hoặc chi nhánh.
- Loại sản phẩm hoặc dịch vụ.
- Nhóm khách hàng.
- Loại thiết bị hoặc nhà cung cấp.
- Kênh bán hàng.
- Mức giá, quy mô hoặc loại tác vụ.

Một nhóm cần có ý nghĩa với quá trình sinh dữ liệu hoặc quyết định vận hành. Không nên phân nhóm quá nhiều sau khi nhìn kết quả vì sẽ làm tăng nguy cơ phát hiện ngẫu nhiên.

### 5.2. Mean residual theo nhóm

Với nhóm g:

\[
Bias_g=\frac{1}{n_g}\sum_{i\in g}e_i.
\]

Theo quy ước residual = actual - predicted:
- Bias dương: mô hình thường dự đoán thấp trong nhóm.
- Bias âm: mô hình thường dự đoán cao trong nhóm.
- Bias gần 0: không có bias trung bình rõ, nhưng sai số từng mẫu vẫn có thể lớn.

Mean residual có thể triệt tiêu giữa các quan sát dương và âm. Vì vậy nên xem thêm median residual và phân phối residual.

### 5.3. Độ lớn sai số theo nhóm

Các metric hữu ích:

\[
MAE_g=\frac{1}{n_g}\sum_{i\in g}|e_i|,
\]

\[
RMSE_g=\sqrt{\frac{1}{n_g}\sum_{i\in g}e_i^2}.
\]

MAE dễ diễn giải theo đơn vị target và ít nhạy hơn RMSE với lỗi cực lớn. RMSE phạt lỗi lớn mạnh hơn. Nên báo cả n_g vì metric của nhóm rất nhỏ có độ bất định cao.

### 5.4. Nhóm có quy mô khác nhau

Không so sánh chỉ dựa trên tổng absolute error của mỗi nhóm vì nhóm lớn tự nhiên có tổng lỗi lớn hơn. Dùng metric trung bình hoặc chuẩn hóa phù hợp, đồng thời báo support. Nếu chi phí nghiệp vụ tỷ lệ theo tổng số giao dịch, tổng cost vẫn có ý nghĩa nhưng cần trình bày cùng số lượng mẫu.

### 5.5. Nhóm và Simpson's paradox

Một metric tổng có thể tốt nhưng metric theo nhóm lại xấu, hoặc thứ tự giữa hai mô hình thay đổi khi phân tầng. Điều này có thể xảy ra vì tỷ trọng nhóm khác nhau giữa các tập.

Ví dụ, mô hình A tốt hơn trong từng nhóm nhưng được đánh giá trên tập có nhiều mẫu thuộc nhóm dễ; mô hình B được đánh giá trên tập có nhiều mẫu thuộc nhóm khó. So sánh aggregate có thể đảo chiều. Hãy chuẩn hóa thành phần nhóm hoặc báo cáo metric phân tầng khi cần so sánh công bằng.

### 5.6. Không suy diễn nguyên nhân từ chênh lệch nhóm

Residual trung bình khác nhau là dấu hiệu cần điều tra, không tự chứng minh nguyên nhân. Có thể do:
- Thiếu đặc trưng quan trọng.
- Khác biệt phân phối đầu vào.
- Chất lượng nhãn khác nhau.
- Cỡ mẫu nhỏ.
- Quy trình đo lường hoặc thời điểm ghi nhận khác nhau.
- Mô hình không mô tả được tương tác giữa nhóm và đặc trưng.

Kiểm tra chất lượng dữ liệu, support và khoảng bất định trước khi sửa mô hình.

## 6. Phân tích residual theo thời gian

### 6.1. Sắp xếp theo event time

Đặt residual theo thời điểm phát sinh sự kiện hoặc thời điểm target được đo, tùy câu hỏi dự đoán. Không mặc định timestamp ghi dữ liệu là thời điểm sự kiện. Nếu label được xác định sau một độ trễ, cần phân biệt:
- Event time.
- Prediction time.
- Label availability time.

Chỉ dùng thông tin có sẵn tại prediction time để tạo dự đoán; residual chỉ được tính sau khi nhãn thực tế có sẵn.

### 6.2. Residual time plot

Vẽ residual theo thời gian và đường 0. Quan sát:
- Xu hướng tăng/giảm kéo dài.
- Giai đoạn mô hình dự đoán thấp hoặc cao.
- Các cụm residual cùng dấu.
- Chu kỳ theo ngày, tuần, tháng hoặc mùa.
- Điểm đột biến trùng với thay đổi quy trình hoặc nguồn dữ liệu.

Một vài điểm cực trị không đủ chứng minh xu hướng. Xem thêm rolling mean, rolling MAE và số lượng quan sát theo thời gian.

### 6.3. Rolling bias và rolling error

Với cửa sổ thời gian W:

\[
RollingBias_t=\frac{1}{|W_t|}\sum_{i\in W_t}e_i,
\]

\[
RollingMAE_t=\frac{1}{|W_t|}\sum_{i\in W_t}|e_i|.
\]

Rolling bias giúp nhận diện mô hình dần dự đoán thấp/cao. Rolling MAE cho biết độ lớn sai số thay đổi ra sao. Cửa sổ quá ngắn làm đường rất nhiễu; quá dài làm mờ thay đổi nhanh.

### 6.4. Mùa vụ và lịch

Residual có thể lặp theo:
- Ngày trong tuần.
- Giờ trong ngày.
- Ngày lễ hoặc kỳ nghỉ.
- Tháng hoặc quý.
- Chu kỳ vận hành, bảo trì hoặc chiến dịch.

Nếu residual có mẫu lặp, mô hình có thể thiếu biến lịch hoặc tương tác mùa vụ. Cần kiểm tra feature đó có sẵn tại thời điểm dự đoán và có thể sử dụng ổn định trong tương lai hay không.

### 6.5. Autocorrelation

Nếu residual gần nhau theo thời gian có tương quan, mô hình có thể chưa nắm bắt cấu trúc nối tiếp. Có thể xem autocorrelation function (ACF) hoặc tự tương quan ở một số lag.

Autocorrelation không tự động có nghĩa mô hình dự đoán kém ở mọi horizon. Nó cho biết residual không độc lập theo thời gian; cần xem mục tiêu, horizon, sampling frequency và cách chia dữ liệu.

### 6.6. Temporal validation

Nếu triển khai dự đoán tương lai, đánh giá bằng split theo thời gian:
- Train trên giai đoạn trước.
- Validation trên giai đoạn tiếp theo.
- Test trên giai đoạn muộn hơn.

Random split có thể làm dữ liệu tương lai lọt vào train và tạo đánh giá lạc quan. Với chuỗi có nhiều entity, có thể cần giữ thứ tự thời gian trong từng entity hoặc thiết kế split theo cả group và time.

## 7. Phân biệt outlier, leverage và influential observation

### 7.1. Outlier trong residual

Outlier là quan sát có residual lớn so với phần còn lại. Một residual lớn có thể do:
- Lỗi nhập liệu hoặc đơn vị.
- Sự kiện hiếm nhưng hợp lệ.
- Thiếu đặc trưng quan trọng.
- Mô hình không phù hợp với vùng dữ liệu.
- Nhãn có sai số đo.

Không tự động xóa outlier. Trước tiên xác minh nguồn và ý nghĩa nghiệp vụ.

### 7.2. Leverage

Leverage đo mức độ một quan sát có vị trí đặc biệt trong không gian đặc trưng. Một quan sát có leverage cao không nhất thiết có residual lớn; nó có thể kéo mô hình về phía mình.

### 7.3. Influence

Một quan sát influential có ảnh hưởng đáng kể đến kết quả fit nếu loại nó ra. Trong OLS, Cook's distance là một chỉ số chẩn đoán kết hợp residual và leverage. Chỉ số này không phải quy tắc tự động xóa dữ liệu và không áp dụng trực tiếp cho mọi estimator.

### 7.4. Quy trình điều tra điểm bất thường

1. Kiểm tra giá trị gốc, đơn vị và pipeline.
2. Kiểm tra residual trên dữ liệu ngoài mẫu.
3. Xem điểm có leverage/influence cao không nếu mô hình hỗ trợ chẩn đoán.
4. Kiểm tra nhóm và thời gian của điểm.
5. Xác định đó là lỗi dữ liệu hay trường hợp thật.
6. Ghi lại quyết định giữ, sửa hoặc loại và lý do.

Nếu điểm là một tình huống thật thuộc population triển khai, mô hình cần được đánh giá trên tình huống đó thay vì loại bỏ chỉ để cải thiện metric.

## 8. Ví dụ số: residual theo nhóm và thời gian

Giả sử dự đoán doanh thu theo ngày cho ba khu vực A, B và C. Quy ước residual là actual - predicted. Các số dưới đây là **dữ liệu giả lập để minh họa**, không phải quan sát thực tế.

| Khu vực | Tháng | Thực tế | Dự đoán | Residual |
| --- | --- | ---: | ---: | ---: |
| A | Tháng 1 | 100 | 95 | +5 |
| A | Tháng 2 | 110 | 102 | +8 |
| A | Tháng 3 | 120 | 110 | +10 |
| B | Tháng 1 | 80 | 85 | -5 |
| B | Tháng 2 | 90 | 98 | -8 |
| B | Tháng 3 | 100 | 110 | -10 |
| C | Tháng 1 | 60 | 58 | +2 |
| C | Tháng 2 | 70 | 69 | +1 |
| C | Tháng 3 | 80 | 78 | +2 |

### 8.1. Theo nhóm

Mean residual:
- Khu vực A: \((5+8+10)/3=7,67\).
- Khu vực B: \((-5-8-10)/3=-7,67\).
- Khu vực C: \((2+1+2)/3=1,67\).

Mô hình có xu hướng dự đoán thấp ở A và dự đoán cao ở B. C có bias nhỏ hơn. Đây có thể là dấu hiệu thiếu biến mô tả đặc thù khu vực hoặc tương tác giữa khu vực và các đặc trưng khác.

### 8.2. Theo thời gian

Mean residual theo tháng:
- Tháng 1: \((5-5+2)/3=0,67\).
- Tháng 2: \((8-8+1)/3=0,33\).
- Tháng 3: \((10-10+2)/3=0,67\).

Aggregate theo tháng gần 0, nhưng từng khu vực có bias trái dấu và tăng độ lớn. Đây là ví dụ cho thấy tổng hợp theo thời gian có thể che khuất sai lệch theo nhóm.

### 8.3. Theo giá trị dự đoán

Nếu chia fitted values thành các vùng:
- Nhóm dự đoán thấp gồm 58 và 69, residual trung bình là \(1,5\).
- Nhóm giữa gồm 78, 85, 95 và 98, residual trung bình là \(-1,5\).
- Nhóm cao gồm 102, 110 và 110, residual trung bình là \(2,67\).

Với chỉ vài quan sát, không nên kết luận có dạng phi tuyến. Tuy nhiên, đây là tín hiệu để vẽ residual-versus-fitted plot trên tập validation lớn hơn và kiểm tra các nhóm liên quan.

### 8.4. Residual trung bình toàn bộ

Tổng residual là:

\[
5+8+10-5-8-10+2+1+2=5.
\]

Mean residual toàn bộ là:

\[
\bar e=5/9\approx0,56.
\]

Mean residual gần 0 không có nghĩa mô hình không bias; hai nhóm A và B có bias lớn trái dấu nên triệt tiêu nhau khi gộp.

## 9. Các thống kê residual nên báo cáo

Một báo cáo cơ bản nên có:

| Thống kê | Ý nghĩa |
| --- | --- |
| N / support | Số quan sát được đánh giá |
| Mean residual | Bias có dấu |
| Median residual | Trung tâm bền hơn với outlier |
| MAE | Độ lớn sai số tuyệt đối trung bình |
| RMSE | Phạt lỗi lớn mạnh hơn |
| Median absolute error | Sai số tuyệt đối điển hình |
| P90/P95 absolute error | Đuôi phân phối sai số |
| Tỷ lệ residual dương | Tần suất mô hình dự đoán thấp |
| Tỷ lệ residual âm | Tần suất mô hình dự đoán cao |

Có thể tính theo toàn bộ tập, theo fitted-value bins, theo nhóm và theo time windows. Không nên báo một bảng có quá nhiều nhóm nhỏ mà không nêu support.

### 9.1. Bias và error magnitude trả lời hai câu hỏi khác nhau

Mean residual có thể gần 0 trong khi MAE lớn. Ví dụ residual \((-100,+100)\) có mean 0 nhưng MAE là 100. Vì vậy cần báo cả bias và độ lớn sai số.

### 9.2. Metric phải cùng đơn vị và mục tiêu

MAE/RMSE có cùng đơn vị với target. Nếu target là doanh thu triệu đồng, residual và MAE cũng tính bằng triệu đồng. MAPE có thể không ổn định khi actual gần 0; cân nhắc WAPE, sMAPE hoặc metric theo nghiệp vụ, nhưng phải định nghĩa rõ mẫu số và cách xử lý giá trị 0.

## 10. Quy trình tạo residual ngoài mẫu

### 10.1. Chọn đúng tập dữ liệu

- Dùng train residual để kiểm tra khả năng fit và phát hiện lỗi triển khai trong quá trình học.
- Dùng validation residual để so sánh mô hình và chẩn đoán lựa chọn.
- Dùng test residual để báo cáo cuối cùng sau khi đã khóa mô hình và quyết định.

Không liên tục chỉnh mô hình dựa trên test residual rồi vẫn xem test là độc lập.

### 10.2. Cross-validated residual

Khi dữ liệu hạn chế, có thể dùng out-of-fold predictions: mỗi mẫu được dự đoán bởi một mô hình không được fit trên mẫu đó. Residual từ các dự đoán này hữu ích để chẩn đoán tổng quát hóa trong development data.

Với dữ liệu thời gian, dùng time-aware folds; không dùng KFold ngẫu nhiên nếu mục tiêu là dự đoán tương lai. Với dữ liệu nhóm, dùng group-aware folds để tránh cùng entity xuất hiện trong cả train và validation khi điều đó gây leakage.

### 10.3. Không chọn mô hình bằng test residual

Test chỉ dùng để ước lượng cuối. Nếu residual test cho thấy một vấn đề, ghi nhận phát hiện và đưa vào chu kỳ phát triển tiếp theo với validation mới hoặc test mới. Không thay mô hình rồi báo cáo lại trên cùng test như đánh giá độc lập.

## 11. Thực hành scikit-learn: fit Pipeline và tạo residual

Ví dụ dưới giả định:
- X là DataFrame gồm các đặc trưng số.
- y là target liên tục.
- Dữ liệu đã được chia thành train và validation theo mục tiêu triển khai.
- Các đặc trưng đã được kiểm tra đơn vị; missing được xử lý trong pipeline.

### 11.1. Huấn luyện pipeline

```python
import numpy as np
import pandas as pd

from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

model = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
    ("regressor", Ridge(alpha=1.0)),
])

model.fit(X_train, y_train)
```

Pipeline bảo đảm median và scaler được fit chỉ trên training partition. Không fit imputer/scaler trước khi chia dữ liệu.

### 11.2. Tạo bảng residual validation

```python
y_valid_array = np.asarray(y_valid)
pred_valid = model.predict(X_valid)

diagnostics = pd.DataFrame({
    "actual": y_valid_array,
    "predicted": pred_valid,
    "residual": y_valid_array - pred_valid,
    "group": np.asarray(group_valid),
    "time": pd.to_datetime(time_valid),
})

diagnostics["absolute_error"] = diagnostics["residual"].abs()
diagnostics["squared_error"] = diagnostics["residual"] ** 2

print(diagnostics.head())
```

Các mảng group_valid và time_valid phải cùng thứ tự với X_valid và y_valid. Nếu dữ liệu được lọc hoặc sắp xếp lại, hãy giữ index/ID để ghép đúng bản ghi; ghép sai index có thể tạo ra kết luận residual sai.

### 11.3. Residual summary theo fitted-value bins

```python
diagnostics["predicted_bin"] = pd.qcut(
    diagnostics["predicted"],
    q=5,
    duplicates="drop",
)

by_prediction = diagnostics.groupby(
    "predicted_bin",
    observed=True,
).agg(
    n=("residual", "size"),
    mean_residual=("residual", "mean"),
    median_residual=("residual", "median"),
    mae=("absolute_error", "mean"),
    rmse=("squared_error", lambda s: np.sqrt(s.mean())),
)

print(by_prediction)
```

Quantile bin giúp mỗi nhóm có số mẫu gần nhau khi fitted values phân bố không đều. Nếu số giá trị dự đoán trùng lặp nhiều, qcut có thể tạo ít bin hơn q; luôn xem số bin và support thực tế.

### 11.4. Summary theo nhóm

```python
by_group = diagnostics.groupby(
    "group",
    dropna=False,
).agg(
    n=("residual", "size"),
    mean_residual=("residual", "mean"),
    median_residual=("residual", "median"),
    mae=("absolute_error", "mean"),
    rmse=("squared_error", lambda s: np.sqrt(s.mean())),
)

print(by_group.sort_values("mae", ascending=False))
```

Bảng này cho biết nhóm nào có bias và sai số lớn. Trước khi kết luận, kiểm tra n, phân phối target, thời gian và các đặc trưng trong mỗi nhóm.

### 11.5. Summary theo thời gian

```python
diagnostics = diagnostics.sort_values("time").copy()
diagnostics["week"] = diagnostics["time"].dt.to_period("W").dt.start_time

by_week = diagnostics.groupby("week").agg(
    n=("residual", "size"),
    mean_residual=("residual", "mean"),
    mae=("absolute_error", "mean"),
    rmse=("squared_error", lambda s: np.sqrt(s.mean())),
)

by_week["rolling_bias_4w"] = by_week["mean_residual"].rolling(
    window=4,
    min_periods=2,
).mean()

by_week["rolling_mae_4w"] = by_week["mae"].rolling(
    window=4,
    min_periods=2,
).mean()

print(by_week)
```

Độ dài cửa sổ phải phù hợp tần suất dữ liệu. Nếu mỗi tuần có rất ít mẫu, rolling 4 tuần có thể vẫn không ổn định; báo support và cân nhắc cửa sổ khác.

## 12. Vẽ residual diagnostics

### 12.1. Residual versus predicted

```python
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(8, 5))
ax.scatter(
    diagnostics["predicted"],
    diagnostics["residual"],
    alpha=0.5,
)
ax.axhline(0, linestyle="--")
ax.set_xlabel("Predicted value")
ax.set_ylabel("Residual (actual - predicted)")
ax.set_title("Residual versus predicted")
plt.tight_layout()
plt.show()
```

Tìm xu hướng, hình phễu, dải nhóm hoặc outlier. Khi có nhiều điểm, có thể dùng alpha thấp hoặc binned summary để tránh overplotting.

### 12.2. Residual theo thời gian

```python
fig, ax = plt.subplots(figsize=(10, 4))
ax.scatter(
    diagnostics["time"],
    diagnostics["residual"],
    alpha=0.45,
)
ax.axhline(0, linestyle="--")
ax.set_xlabel("Event time")
ax.set_ylabel("Residual")
ax.set_title("Residual over time")
plt.tight_layout()
plt.show()
```

Kiểm tra các giai đoạn residual cùng dấu, xu hướng và mùa vụ. Nếu dữ liệu có nhiều entity, có thể vẽ riêng từng nhóm hoặc dùng rolling summaries để tránh biểu đồ quá dày.

### 12.3. Histogram và Q–Q plot

```python
from scipy import stats

fig, axes = plt.subplots(1, 2, figsize=(11, 4))
axes[0].hist(diagnostics["residual"], bins=30)
axes[0].set_title("Residual histogram")
axes[0].set_xlabel("Residual")

stats.probplot(
    diagnostics["residual"],
    dist="norm",
    plot=axes[1],
)
axes[1].set_title("Residual Q-Q plot")

plt.tight_layout()
plt.show()
```

Q–Q plot giúp nhận diện lệch và đuôi dày so với phân phối chuẩn. Không dùng nó như một tiêu chí duy nhất để quyết định mô hình dự đoán có tốt hay không.

### 12.4. Kiểm tra tự tương quan lag 1

```python
ordered = diagnostics.sort_values("time")
lag1_autocorrelation = ordered["residual"].autocorr(lag=1)

print("Residual lag-1 autocorrelation:", lag1_autocorrelation)
```

Chỉ diễn giải autocorrelation này khi thứ tự và khoảng cách thời gian có ý nghĩa. Nếu thời điểm không đều, có nhiều entity xen kẽ hoặc dữ liệu có khoảng trống dài, cần xây dựng phân tích chuỗi phù hợp hơn thay vì xem lag 1 như một khoảng thời gian cố định.

## 13. Diễn giải phát hiện và chọn hành động

Một biểu đồ chỉ có giá trị khi dẫn đến câu hỏi điều tra cụ thể.

| Dấu hiệu | Khả năng cần kiểm tra | Hành động tiếp theo |
| --- | --- | --- |
| Residual cong theo fitted value | Thiếu phi tuyến hoặc tương tác | Thử spline/polynomial hoặc mô hình khác trên validation |
| Độ phân tán tăng theo fitted value | Heteroscedasticity | Báo metric theo bin, kiểm tra target transform/interval |
| Mean residual khác nhau theo nhóm | Bias theo phân khúc | Kiểm tra feature, quy trình đo và group interaction |
| MAE cao ở một nhóm | Nhóm khó hoặc dữ liệu chất lượng thấp | Phân tích đặc trưng và support nhóm |
| Residual có xu hướng theo thời gian | Thiếu yếu tố lịch hoặc mô hình không phù hợp giai đoạn | Temporal validation và thêm biến có sẵn tại prediction time |
| Residual có mùa vụ | Thiếu lịch hoặc seasonality | Thử feature lịch và đánh giá theo chu kỳ |
| Autocorrelation cao | Cấu trúc nối tiếp chưa được mô hình hóa | Thử lag features/time-series model nếu hợp lệ |
| Một số residual rất lớn | Outlier, lỗi đo hoặc trường hợp hiếm | Kiểm tra từng quan sát và ảnh hưởng |
| Bias nhóm trái dấu nhưng tổng gần 0 | Sai số triệt tiêu khi aggregate | Báo cáo metric phân tầng |

Không thêm feature chỉ vì một tương quan quan sát được. Đặc trưng phải có sẵn tại thời điểm dự đoán, không rò rỉ target và có thể duy trì trong production.

## 14. Những giới hạn khi đọc residual

### 14.1. Residual phụ thuộc mô hình đã fit

Cùng một tập dữ liệu có thể tạo residual khác nhau với các mô hình khác nhau. Residual nhỏ không chứng minh mô hình đúng về mặt nhân quả hoặc phản ánh cơ chế sinh dữ liệu.

### 14.2. Residual train thường nhỏ hơn ngoài mẫu

Mô hình đã tối ưu trên train nên residual train thường lạc quan, đặc biệt với mô hình linh hoạt. Dùng residual ngoài mẫu để đánh giá khả năng tổng quát hóa.

### 14.3. Nhiều phép cắt có thể tạo phát hiện ngẫu nhiên

Nếu thử hàng trăm nhóm, nhiều bin và nhiều khoảng thời gian, sẽ có vài nhóm trông bất thường chỉ do ngẫu nhiên. Định nghĩa phân khúc quan trọng trước, báo support, kiểm tra trên giai đoạn khác và cân nhắc điều chỉnh cho multiple comparisons.

### 14.4. Residual không đo toàn bộ chất lượng

Residual diagnostics cần đi cùng metric tổng thể, prediction interval nếu có, kiểm tra dữ liệu và mục tiêu nghiệp vụ. Một mô hình có residual trung bình bằng 0 vẫn có thể có MAE lớn hoặc sai số rất không đồng đều.

## 15. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Không ghi quy ước dấu residual | Diễn giải under/overprediction ngược | Dùng actual - predicted và ghi rõ |
| Chỉ nhìn mean residual tổng | Sai lệch giữa nhóm triệt tiêu nhau | Báo theo nhóm, fitted bins và thời gian |
| Dùng residual train làm kết quả cuối | Đánh giá lạc quan | Dùng validation/OOF/test residual |
| Chỉ xem MAE hoặc RMSE | Bỏ qua cấu trúc sai số | Vẽ residual-versus-fitted và residual-time |
| Kết luận phi tuyến từ vài điểm | Overfit chẩn đoán | Xem support, smooth trend và validation |
| Xóa mọi outlier | Bỏ mất trường hợp thật quan trọng | Xác minh nguồn và ý nghĩa từng điểm |
| So sánh nhóm mà không báo n | Tin quá mức vào nhóm nhỏ | Báo support và khoảng bất định |
| Gộp thời gian sai thứ tự | Mất cấu trúc nối tiếp | Sắp xếp theo event time phù hợp |
| Dùng random split cho dự đoán tương lai | Leakage thời gian | Temporal split |
| Ghép group/time sai index | Gán residual cho sai đối tượng | Giữ ID/index và kiểm tra alignment |
| Xem residual không chuẩn là mô hình vô dụng | Nhầm giả định suy luận với dự đoán | Đánh giá mục tiêu và hiệu năng ngoài mẫu |
| Thử quá nhiều nhóm sau khi xem kết quả | Phát hiện ngẫu nhiên | Định nghĩa nhóm trước và xác minh lại |
| Thêm đặc trưng có sẵn sau prediction time | Leakage | Kiểm tra availability tại thời điểm dự đoán |
| Bỏ qua seasonality | Sai số lặp theo lịch | Kiểm tra feature lịch và temporal folds |

## 16. Bài tập thực hành

### Bài tập 1 — Dấu residual

Một quan sát có giá trị thực tế 125 và dự đoán 140. Dùng quy ước residual = actual - predicted.

1. Residual bằng bao nhiêu?
2. Mô hình dự đoán thấp hay cao?
3. Absolute error bằng bao nhiêu?

### Bài tập 2 — Bias và MAE

Một nhóm có residual: \(+4,-2,+6,-8\).

1. Tính mean residual.
2. Tính MAE.
3. Vì sao mean residual nhỏ không đồng nghĩa sai số nhỏ?

### Bài tập 3 — Phân tích theo nhóm

Ba nhóm có mean residual lần lượt:
- Nhóm A: +12.
- Nhóm B: -11.
- Nhóm C: +1.

Mean residual tổng thể gần 0.

1. Vì sao metric tổng có thể che giấu vấn đề?
2. Mô hình đang dự đoán thấp ở nhóm nào?
3. Mô hình đang dự đoán cao ở nhóm nào?
4. Cần xem thêm thống kê gì trước khi sửa mô hình?

### Bài tập 4 — Phân tích theo fitted values

Residual trung bình theo ba bin dự đoán thấp, trung bình và cao lần lượt là +5, -1 và +8.

1. Có thể có dấu hiệu nào?
2. Vì sao chưa đủ kết luận mô hình phi tuyến?
3. Hãy đề xuất hai bước kiểm tra tiếp theo.

### Bài tập 5 — Phân tích theo thời gian

Rolling mean residual trong 4 tuần lần lượt là -1, -2, -5, -9.

1. Mô hình có xu hướng dự đoán thấp hay cao theo quy ước đã chọn?
2. Xu hướng này có thể gợi ý điều gì?
3. Cần kiểm tra dữ liệu nào trước khi cập nhật mô hình?

### Bài tập 6 — Train residual và validation residual

Mô hình A có train RMSE 4 và validation RMSE 12. Mô hình B có train RMSE 6 và validation RMSE 8.

1. Mô hình nào có validation error thấp hơn?
2. Vì sao A có thể đang overfit?
3. Có nên chọn mô hình chỉ dựa trên train RMSE không?

### Bài tập 7 — Outlier

Một residual bằng +80 trong khi phần lớn residual nằm từ -10 đến +10.

1. Có nên xóa quan sát ngay không?
2. Cần kiểm tra những yếu tố nào?
3. Nếu đó là trường hợp thật có thể xuất hiện trong production, nên xử lý ra sao?

## 17. Đáp án tự đối chiếu

**Bài 1:** Residual = 125 - 140 = -15. Residual âm nghĩa là mô hình dự đoán cao hơn thực tế. Absolute error = 15.

**Bài 2:** Mean residual = (4 - 2 + 6 - 8)/4 = 0. MAE = (4+2+6+8)/4 = 5. Mean residual bằng 0 vì sai số dương và âm triệt tiêu, trong khi độ lớn sai số trung bình vẫn là 5.

**Bài 3:** Bias trái dấu giữa nhóm A và B có thể triệt tiêu trong aggregate. Mô hình dự đoán thấp ở A, dự đoán cao ở B. Cần xem support, median residual, MAE/RMSE, phân phối target, thời gian, chất lượng nhãn và khoảng bất định.

**Bài 4:** Có thể có xu hướng cong hoặc bias thay đổi theo mức dự đoán. Chưa đủ kết luận vì cần biết số mẫu, độ bất định và ảnh hưởng của nhóm. Vẽ residual-versus-fitted trên validation, thêm binned summaries và kiểm tra trên fold/giai đoạn khác.

**Bài 5:** Residual âm nghĩa là dự đoán cao; rolling mean ngày càng âm cho thấy mô hình có thể ngày càng overpredict. Kiểm tra event time, thay đổi đơn vị/định nghĩa target, nguồn dữ liệu, thành phần nhóm và nhãn đã đủ chín chưa.

**Bài 6:** B có validation RMSE 8 thấp hơn A là 12. A có thể học quá sát train nên tổng quát hóa kém hơn. Không chọn mô hình chỉ dựa trên train RMSE; dùng validation protocol phù hợp và giữ test độc lập cho đánh giá cuối.

**Bài 7:** Không xóa ngay. Kiểm tra lỗi nhập liệu/đơn vị, target, feature, thời điểm, nhóm, residual ngoài mẫu và leverage/influence nếu phù hợp. Nếu là trường hợp thật, giữ trong đánh giá và cân nhắc mô hình/interval hoặc quy trình xử lý riêng để phục vụ population.

## 18. Ghi nhớ

Phân tích residual giúp nhìn sâu hơn metric tổng hợp bằng cách tìm cấu trúc sai số:

1. **Quy ước dấu:** dùng \(e=y-\hat y\); residual dương là underprediction, âm là overprediction.
2. **Theo fitted value:** tìm phi tuyến, vùng bias và heteroscedasticity.
3. **Theo nhóm:** xem mean/median residual, MAE/RMSE và support của từng phân khúc.
4. **Theo thời gian:** tìm trend, seasonality, rolling bias và autocorrelation.
5. **Outlier và influence:** điều tra nguồn gốc trước khi loại bỏ.
6. **Ngoài mẫu:** ưu tiên validation/OOF residual khi chọn mô hình; giữ test độc lập.
7. **Metric bổ sung:** mean residual đo bias, MAE/RMSE đo magnitude, quantile error mô tả đuôi.
8. **Diễn giải thận trọng:** chênh lệch residual là tín hiệu điều tra, không tự chứng minh nguyên nhân.
9. **Hành động:** sửa feature, dạng hàm, nhóm, lịch hoặc quy trình dữ liệu dựa trên bằng chứng và kiểm tra lại bằng validation.
10. **Tái lập:** giữ ID, event time, model version và quy ước residual để có thể truy vết.

Một mô hình tốt không chỉ có metric trung bình thấp. Residual cần được kiểm tra theo mức dự đoán, nhóm và thời gian để biết mô hình đang sai ở đâu, sai theo hướng nào và sai trong điều kiện nào. Hãy biến mỗi mẫu hình residual thành giả thuyết có thể kiểm chứng, rồi đánh giá thay đổi trên dữ liệu ngoài mẫu trước khi triển khai.

