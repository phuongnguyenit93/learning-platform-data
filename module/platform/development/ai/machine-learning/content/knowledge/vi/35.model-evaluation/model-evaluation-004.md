# Đánh giá regression bằng MAE, RMSE và R-squared

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Xây dựng quy trình đánh giá hồi quy với train, validation và test tách biệt.
2. Tính MAE, RMSE và R-squared từ giá trị thực tế và giá trị dự đoán.
3. Giải thích ý nghĩa, đơn vị, ưu điểm và hạn chế của từng metric.
4. Chọn metric dựa trên chi phí sai số và mục tiêu nghiệp vụ.
5. Hiểu vì sao RMSE nhạy với sai số lớn hơn MAE.
6. Diễn giải R-squared, bao gồm trường hợp R-squared âm hoặc không xác định.
7. Phân tích residual để phát hiện bias, phi tuyến, phương sai thay đổi và ngoại lệ.
8. Tránh các lỗi đánh giá do leakage, chia tập sai hoặc biến đổi target.
9. So sánh baseline và mô hình bằng cross-validation, phân khúc và đơn vị đo phù hợp.
10. Báo cáo kết quả hồi quy một cách có thể tái lập và hữu ích cho quyết định triển khai.

Bài thuộc chương **Đánh giá mô hình** trong module **AI_MACHINE_LEARNING**. Module hướng tới chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Với regression, một con số metric không thể mô tả đầy đủ chất lượng dự đoán. MAE cho biết độ lớn sai số tuyệt đối trung bình, RMSE nhấn mạnh các sai số lớn, còn R-squared so sánh mức sai số với một baseline dự đoán trung bình. Cần đọc chúng cùng đơn vị, phân phối residual, cách chia dữ liệu và chi phí thực tế của từng loại sai số.

## 1. Bài toán hồi quy và nhu cầu đánh giá

Hồi quy dự đoán một đại lượng số, ví dụ:

- Giá bán hoặc giá thuê bất động sản.
- Nhu cầu tiêu thụ điện theo giờ.
- Thời gian giao hàng.
- Doanh thu hoặc số lượng đơn hàng.
- Điểm số, mức tiêu thụ hoặc thời lượng sử dụng.

Giả sử mô hình dự đoán giá một căn hộ là 3,2 tỷ đồng trong khi giá thực tế là 3,5 tỷ đồng. Sai số là 0,3 tỷ đồng. Nhưng nếu dự đoán một căn hộ khác sai 0,3 tỷ đồng, mức ảnh hưởng có thể khác tùy phân khúc và quyết định nghiệp vụ.

Do đó, đánh giá hồi quy cần trả lời ít nhất ba câu hỏi:

1. Dự đoán lệch trung bình bao nhiêu theo đơn vị của target?
2. Những sai số lớn có thường xuyên xảy ra không?
3. Mô hình cải thiện được bao nhiêu so với baseline đơn giản?

MAE, RMSE và R-squared cung cấp các góc nhìn khác nhau cho ba câu hỏi này.

## 2. Thiết kế đánh giá trước khi tính metric

Không tính metric trên dữ liệu huấn luyện rồi dùng nó làm bằng chứng về khả năng tổng quát hóa. Quy trình cơ bản:

- **Train:** fit mô hình và mọi bước tiền xử lý.
- **Validation:** chọn feature, hyperparameter, threshold hoặc mô hình.
- **Test:** đánh giá cuối cùng trên dữ liệu chưa tham gia lựa chọn.

Nếu dữ liệu ít, có thể dùng cross-validation để ước lượng hiệu năng trong quá trình lựa chọn. Sau khi khóa quy trình, giữ một test set độc lập nếu có thể.

### 2.1. Chọn cách chia tập theo cấu trúc dữ liệu

- Dữ liệu độc lập và cùng phân phối: random split có thể phù hợp.
- Nhiều bản ghi của cùng khách hàng, thiết bị hoặc cửa hàng: cân nhắc group split.
- Dữ liệu theo thời gian: train ở quá khứ, validation/test ở tương lai.
- Dự đoán cho nhóm chưa từng thấy: giữ riêng các nhóm đó trong test.

Nếu cùng một thực thể xuất hiện ở train và test trong khi các bản ghi có liên hệ mạnh, metric có thể lạc quan. Nếu mục tiêu là dự báo tương lai, random split có thể để thông tin tương lai lọt vào train.

### 2.2. Baseline phải có

Một mô hình cần được so sánh với baseline hợp lý:

- Dự đoán trung bình của target trên train.
- Dự đoán trung vị trên train.
- Giá trị gần nhất hoặc giá trị cùng kỳ trước đó cho chuỗi thời gian.
- Trung bình theo nhóm nghiệp vụ nếu có lý do và chỉ dùng thông tin có sẵn tại thời điểm dự đoán.

Baseline cho biết mô hình phức tạp có thực sự tạo thêm giá trị hay không. Không dùng trung bình của test làm mô hình baseline có thể triển khai; đó chỉ là baseline tham chiếu khi định nghĩa R-squared trên tập test.

## 3. Ký hiệu và residual

Với \(n\) quan sát:

- \(y_i\): giá trị thực tế.
- \(\hat y_i\): giá trị dự đoán.
- \(e_i=y_i-\hat y_i\): residual hoặc sai số dự đoán.

Trong bài này, residual dương nghĩa là mô hình dự đoán thấp hơn thực tế (under-prediction); residual âm nghĩa là mô hình dự đoán cao hơn thực tế (over-prediction).

Tổng bình phương sai số:

\[
SSE=\sum_{i=1}^{n}(y_i-\hat y_i)^2.
\]

Tổng bình phương độ lệch của target quanh trung bình:

\[
SST=\sum_{i=1}^{n}(y_i-\bar y)^2,
\qquad
\bar y=\frac{1}{n}\sum_{i=1}^{n}y_i.
\]

MAE và RMSE đo sai số theo đơn vị target. R-squared so sánh SSE với SST.

## 4. MAE — Mean Absolute Error

MAE là trung bình trị tuyệt đối của residual:

\[
MAE=\frac{1}{n}\sum_{i=1}^{n}|y_i-\hat y_i|.
\]

### 4.1. Cách diễn giải

Nếu MAE của mô hình dự đoán thời gian giao hàng là 18 phút, có thể diễn giải rằng trên tập đánh giá, độ lớn sai số tuyệt đối trung bình là 18 phút.

MAE có cùng đơn vị với target:

- Target là đồng: MAE tính bằng đồng.
- Target là kWh: MAE tính bằng kWh.
- Target là ngày: MAE tính bằng ngày.

MAE không cho biết mô hình dự đoán cao hay thấp vì lấy trị tuyệt đối. Muốn biết bias, cần xem mean residual hoặc residual theo nhóm.

### 4.2. Ưu điểm

- Dễ giải thích cho người dùng nghiệp vụ.
- Cùng đơn vị với đại lượng cần dự đoán.
- Ít bị chi phối bởi một vài sai số rất lớn hơn RMSE.
- Phù hợp khi chi phí sai số tăng gần tuyến tính theo độ lớn sai lệch.

### 4.3. Hạn chế

- Không phân biệt dự đoán cao và dự đoán thấp.
- Không cho thấy hình dạng phân phối lỗi.
- Vẫn bị ảnh hưởng bởi ngoại lệ, dù ít hơn RMSE.
- Hai mô hình có MAE giống nhau vẫn có thể có rủi ro vận hành rất khác nếu một mô hình có đuôi sai số dài.

Về tối ưu hóa, loss tuyệt đối thường gắn với dự đoán trung vị có điều kiện của target, trong khi squared loss gắn với kỳ vọng có điều kiện trong các điều kiện lý thuyết phù hợp.

## 5. RMSE — Root Mean Squared Error

RMSE là căn bậc hai của trung bình bình phương residual:

\[
RMSE=
\sqrt{
\frac{1}{n}\sum_{i=1}^{n}(y_i-\hat y_i)^2
}.
\]

### 5.1. Cách diễn giải

RMSE cũng có cùng đơn vị với target. Nếu RMSE dự đoán nhu cầu điện là 120 kWh, sai số bình phương trung bình sau khi lấy căn tương ứng với 120 kWh.

RMSE không phải là độ lệch chuẩn của residual trong mọi trường hợp. Đặc biệt, công thức trên không trừ mean residual trước khi tính bình phương.

### 5.2. Vì sao RMSE nhạy với sai số lớn?

Vì residual được bình phương, sai số lớn đóng góp nhiều hơn:

- Sai số 2 có bình phương là 4.
- Sai số 10 có bình phương là 100.

Một lỗi lớn có thể làm RMSE tăng mạnh, ngay cả khi phần lớn dự đoán khá chính xác.

### 5.3. Khi nào nên dùng RMSE?

- Sai số lớn có chi phí cao hơn theo mức tăng bình phương.
- Muốn phạt mạnh những dự đoán lệch xa.
- Bài toán có squared loss phù hợp với mục tiêu tối ưu.
- Muốn so sánh với mô hình hoặc nghiên cứu đang dùng RMSE.

### 5.4. Hạn chế

- Nhạy với ngoại lệ và lỗi dữ liệu.
- Khó diễn giải hơn MAE đối với người dùng không chuyên.
- Không thể hiện hướng sai lệch.
- Có thể bị chi phối bởi một số ít quan sát cực đoan.

Không loại bỏ ngoại lệ chỉ để giảm RMSE. Trước tiên cần xác minh đó là lỗi đo lường, lỗi nhập liệu, trường hợp hợp lệ hiếm gặp hay một nhóm mà mô hình đang dự đoán kém.

## 6. So sánh MAE và RMSE

| Tiêu chí | MAE | RMSE |
|---|---|---|
| Công thức | Trung bình trị tuyệt đối | Căn trung bình bình phương |
| Đơn vị | Đơn vị target | Đơn vị target |
| Nhạy với lỗi lớn | Ít hơn | Nhiều hơn |
| Diễn giải | Độ lớn sai số tuyệt đối trung bình | Căn của sai số bình phương trung bình |
| Loss liên quan | Absolute loss | Squared loss |
| Phù hợp khi | Chi phí sai số gần tuyến tính | Muốn phạt mạnh sai số lớn |

Với cùng một tập quan sát và cùng trọng số không âm:

\[
RMSE\ge MAE.
\]

Nếu RMSE lớn hơn MAE đáng kể, điều đó có thể cho thấy một số sai số lớn đang kéo RMSE lên. Tuy nhiên, không có một ngưỡng tỷ lệ phổ quát để kết luận ngoại lệ; hãy xem residual distribution và các trường hợp cụ thể.

### 6.1. Ví dụ tính tay

Giả sử giá trị thực tế và dự đoán:

| Quan sát | Thực tế | Dự đoán | Residual |
|---:|---:|---:|---:|
| 1 | 10 | 12 | -2 |
| 2 | 12 | 11 | 1 |
| 3 | 14 | 13 | 1 |
| 4 | 20 | 16 | 4 |

MAE:

\[
MAE=\frac{2+1+1+4}{4}=2.
\]

RMSE:

\[
RMSE=\sqrt{\frac{(-2)^2+1^2+1^2+4^2}{4}}
=\sqrt{5.5}\approx2.345.
\]

RMSE lớn hơn MAE vì residual 4 đóng góp 16 vào tổng bình phương sai số.

## 7. R-squared — Hệ số xác định

R-squared, ký hiệu \(R^2\), so sánh sai số bình phương của mô hình với sai số khi luôn dự đoán bằng trung bình của target trên tập đang đánh giá:

\[
R^2=1-\frac{SSE}{SST}
=1-\frac{\sum_i(y_i-\hat y_i)^2}
{\sum_i(y_i-\bar y)^2}.
\]

### 7.1. Diễn giải

- \(R^2=1\): dự đoán khớp hoàn hảo trên tập được đánh giá.
- \(R^2=0\): SSE bằng sai số của baseline dự đoán trung bình trên tập đó.
- \(R^2<0\): mô hình có SSE lớn hơn baseline dự đoán trung bình.

Ví dụ \(R^2=0,72\) nghĩa là mô hình giảm 72% tổng bình phương sai số so với baseline trung bình trên tập đánh giá theo công thức này. Có thể nói mô hình giải thích 72% biến thiên trong một số bối cảnh thống kê tuyến tính, nhưng cách diễn giải đó không chứng minh quan hệ nhân quả và không có nghĩa dự đoán đúng 72%.

### 7.2. R-squared có thể âm

R-squared trên test có thể âm nếu mô hình dự đoán tệ hơn việc luôn dùng trung bình của target trong test. Điều này có thể xảy ra khi:

- Mô hình tổng quát hóa kém.
- Phân phối test khác train.
- Mô hình bị bias hoặc sai dạng.
- Feature ở thời điểm triển khai không đủ thông tin.

R-squared âm không phải lỗi tính toán mặc định. Nó là cảnh báo rằng mô hình còn tệ hơn baseline tham chiếu trên tập đó.

### 7.3. R-squared không có đơn vị

R-squared không phụ thuộc đơn vị đo target. Nếu đổi từ đồng sang nghìn đồng bằng phép nhân hằng số, R-squared không đổi; MAE và RMSE thay đổi theo cùng hệ số.

### 7.4. Khi target không biến thiên

Nếu mọi \(y_i\) giống nhau, \(SST=0\) và R-squared theo công thức không xác định. Một số thư viện, trong đó có scikit-learn, có tùy chọn force_finite để thay giá trị không hữu hạn bằng số hữu hạn trong một số trường hợp nhằm hỗ trợ cross-validation. Khi gặp target hằng, cần kiểm tra dữ liệu và ghi rõ quy ước tính thay vì diễn giải R-squared như bình thường.

## 8. Những điều R-squared không nói cho ta biết

R-squared cao không bảo đảm:

- MAE nhỏ theo ngưỡng nghiệp vụ.
- Không có bias dự đoán cao/thấp.
- Sai số đồng đều giữa các nhóm.
- Mô hình ổn định theo thời gian.
- Xác suất hoặc khoảng dự đoán được calibration.
- Quan hệ giữa feature và target là nhân quả.
- Mô hình sẽ tốt trên miền dữ liệu khác.

R-squared có thể cao khi target biến thiên rất rộng dù sai số tuyệt đối vẫn lớn. Ngược lại, R-squared có thể thấp trong bài toán target ít biến thiên dù MAE nhỏ.

Không so sánh R-squared giữa hai tập dữ liệu có độ biến thiên target khác nhau như thể chúng là cùng một thang chất lượng. Cũng không dùng R-squared một mình để lựa chọn mô hình.

## 9. R-squared và squared correlation không phải lúc nào cũng giống nhau

Trong một số thiết lập hồi quy tuyến tính OLS trên chính dữ liệu train, có intercept và các điều kiện thông thường, R-squared có liên hệ với bình phương tương quan giữa \(y\) và \(\hat y\).

Nhưng với dự đoán trên test, mô hình không có intercept, dự đoán bị lệch, hoặc các mô hình phi tuyến bất kỳ, không được mặc định:

\[
R^2=Corr(y,\hat y)^2.
\]

Tương quan cao chỉ cho biết hai đại lượng biến thiên cùng chiều theo mức độ nào; nó không đảm bảo độ lớn dự đoán đúng. Ví dụ \(\hat y=2y+100\) có thể tương quan gần 1 nhưng sai số tuyệt đối rất lớn.

## 10. Adjusted R-squared

Trong hồi quy tuyến tính với \(n\) quan sát và \(p\) biến giải thích (không tính intercept), adjusted R-squared thường được viết:

\[
R^2_{adj}
=1-(1-R^2)\frac{n-1}{n-p-1}.
\]

Adjusted R-squared điều chỉnh theo số biến giải thích, giúp phạt việc thêm feature không cải thiện đủ mức fit trong một số bối cảnh hồi quy tuyến tính.

Giới hạn:

- Công thức gắn với thiết lập hồi quy tuyến tính và bậc tự do cụ thể.
- Không thay thế test set hoặc cross-validation.
- Không phải metric chung để so sánh mọi mô hình machine learning.
- Có thể không phù hợp khi feature selection, regularization hoặc cấu trúc dữ liệu phức tạp làm thay đổi giả định.

Với mô hình ML tổng quát, hãy ưu tiên metric trên validation/test phù hợp mục tiêu thay vì cố dùng adjusted R-squared.

## 11. Chọn metric theo chi phí nghiệp vụ

Hãy xác định một sai số lớn có tốn kém hơn theo cách tuyến tính hay bình phương.

Ví dụ:

- Dự đoán thời gian giao hàng: sai 10 phút có thể tốn khoảng gấp đôi sai 5 phút, MAE dễ diễn giải.
- Dự báo tải điện: sai số rất lớn có thể gây rủi ro vận hành cao, RMSE có thể phù hợp hơn.
- Định giá tài sản: cần xem cả sai số tuyệt đối, sai số tương đối và mức lệch theo phân khúc giá.
- Dự báo tồn kho: under-forecast và over-forecast có chi phí khác nhau; MAE/RMSE đối xứng có thể chưa đủ.

Nếu chi phí sai số bất đối xứng, cân nhắc thêm quantile loss/pinball loss hoặc metric được xây dựng theo cost function. MAE và RMSE đều phạt dự đoán cao và thấp như nhau với cùng độ lớn residual.

## 12. Phân tích residual

Metric tổng hợp cho biết độ lớn sai số, nhưng không chỉ ra mô hình sai ở đâu. Residual analysis giúp tìm pattern còn sót lại.

### 12.1. Mean residual

\[
\bar e=\frac{1}{n}\sum_{i=1}^{n}(y_i-\hat y_i).
\]

- Mean residual dương: mô hình có xu hướng dự đoán thấp.
- Mean residual âm: mô hình có xu hướng dự đoán cao.

Mean residual gần 0 không có nghĩa mô hình không bias ở từng nhóm; sai lệch dương và âm có thể triệt tiêu nhau.

### 12.2. Residual plot theo predicted value

Vẽ \(e_i\) theo \(\hat y_i\). Một mô hình phù hợp thường không để lại cấu trúc rõ rệt trong residual:

- Đường cong: có thể thiếu quan hệ phi tuyến.
- Hình phễu: phương sai sai số thay đổi theo mức dự đoán.
- Dải lệch trên/dưới 0: bias theo vùng dự đoán.
- Cụm riêng biệt: có thể tồn tại nhóm dữ liệu hoặc feature chưa được mô hình hóa.

### 12.3. Residual theo feature

Vẽ residual theo từng feature quan trọng, ví dụ tuổi tài sản, khoảng cách, thời gian trong ngày hoặc nhóm khách hàng. Nếu residual tăng có hệ thống theo một feature, mô hình có thể thiếu tương tác hoặc biến đổi phù hợp.

### 12.4. Residual theo thời gian

Với dự báo chuỗi thời gian, residual có thể có autocorrelation hoặc pattern theo mùa. Điều này cho thấy mô hình chưa nắm hết cấu trúc thời gian. Random split có thể che giấu vấn đề này.

## 13. Ngoại lệ và đuôi sai số

MAE và RMSE có thể cho góc nhìn khác nhau khi có một số residual rất lớn. Hãy kiểm tra:

- Sai số lớn có phải lỗi nhập liệu/đo lường?
- Có sự kiện hiếm nhưng hợp lệ không?
- Có phân khúc mà mô hình không được train đủ không?
- Feature tại thời điểm dự đoán có bị thiếu hoặc sai không?
- Có giới hạn vật lý/nghiệp vụ mà dự đoán vi phạm không?

Không xóa ngoại lệ chỉ vì nó làm metric xấu. Nếu ngoại lệ là dữ liệu lỗi, cần có quy tắc xử lý có thể tái lập. Nếu là trường hợp hợp lệ, đó có thể là rủi ro thật mà mô hình phải xử lý.

Có thể báo thêm median absolute error, quantile của absolute error hoặc tỷ lệ dự đoán nằm trong tolerance:

\[
P(|y-\hat y|\le \delta).
\]

Những metric bổ sung này không thay thế MAE/RMSE mà giúp mô tả đuôi phân phối.

## 14. Phương sai thay đổi và giả định phân phối

Heteroscedasticity xảy ra khi độ phân tán residual thay đổi theo mức dự đoán hoặc feature. Ví dụ sai số giá nhà ở phân khúc cao có thể lớn hơn phân khúc thấp.

Điều này không tự động làm MAE/RMSE vô nghĩa, nhưng metric tổng có thể che giấu độ bất định khác nhau giữa các vùng.

Nên:

- Báo metric theo phân khúc.
- Kiểm tra residual plot.
- Cân nhắc biến đổi target hoặc mô hình hóa phương sai.
- Dùng prediction interval nếu cần định lượng bất định.
- Kiểm tra các giả định của mô hình suy luận thống kê nếu đang dùng khoảng tin cậy/hệ số.

Residual không cần phân phối chuẩn để tính MAE hoặc RMSE. Giả định chuẩn có vai trò trong một số phương pháp suy luận và khoảng dự đoán, không phải điều kiện bắt buộc để hai metric này được tính.

## 15. Biến đổi target và đơn vị metric

Một số bài toán có target lệch phải mạnh, ví dụ doanh thu hoặc giá trị giao dịch. Có thể huấn luyện trên log target:

\[
z=\log(1+y).
\]

Khi đó loss trong lúc train được tối ưu trên thang log. Nhưng nếu mục tiêu nghiệp vụ là sai số theo đồng, cần inverse transform dự đoán và tính MAE/RMSE trên thang gốc.

Lưu ý:

- \(\exp(\widehat{\log Y})\) không nói chung bằng kỳ vọng có điều kiện \(E[Y\mid X]\).
- Biến đổi ngược có thể gây bias do Jensen's inequality.
- Nếu cần ước lượng mean trên thang gốc, có thể cần hiệu chỉnh retransformation như smearing estimator, tùy giả định.
- Không so sánh RMSE trên thang log với RMSE trên thang gốc như cùng một đại lượng.

Luôn ghi rõ metric được tính trên target gốc hay target đã biến đổi.

## 16. Sample weights và đánh giá theo nhóm

Nếu mỗi quan sát có trọng số \(w_i\), weighted MAE:

\[
MAE_w=
\frac{\sum_i w_i|y_i-\hat y_i|}
{\sum_i w_i}.
\]

Weighted RMSE:

\[
RMSE_w=
\sqrt{
\frac{\sum_i w_i(y_i-\hat y_i)^2}
{\sum_i w_i}
}.
\]

Trọng số có thể phản ánh tầm quan trọng, sampling design hoặc quy mô nghiệp vụ. Cần nêu nguồn gốc trọng số; không chọn trọng số sau khi nhìn kết quả để làm metric đẹp hơn.

Đồng thời báo metric theo segment như vùng, sản phẩm, mức giá, nhóm khách hàng hoặc giai đoạn thời gian. Một mô hình có metric trung bình tốt vẫn có thể dự đoán kém cho một nhóm quan trọng.

## 17. Multi-output regression

Nếu mô hình dự đoán nhiều target, ví dụ nhiệt độ, độ ẩm và mức tiêu thụ, mỗi target có đơn vị và scale khác nhau.

Một MAE trung bình trực tiếp qua các target có thể bị target có scale lớn chi phối. Nên:

- Báo MAE/RMSE riêng cho từng target.
- Nếu cần tổng hợp, định nghĩa rõ cách chuẩn hóa và trọng số.
- Không cộng trực tiếp sai số độ C với sai số kWh nếu không có quy tắc quy đổi ý nghĩa.

Trong scikit-learn, một số metric hỗ trợ multioutput với các lựa chọn như raw_values hoặc uniform_average. Cần kiểm tra quy tắc aggregate đang dùng.

## 18. Cross-validation và độ bất định của metric

Một lần chia train/test có thể cho kết quả phụ thuộc vào mẫu được chọn. Cross-validation cung cấp nhiều ước lượng trên các fold.

Nên báo:

- Mean metric qua fold.
- Độ lệch chuẩn hoặc khoảng biến thiên.
- Cách chia fold.
- Số lượng quan sát/nhóm trong mỗi fold.
- Có dùng group/time split hay không.

Các fold không phải lúc nào cũng độc lập hoàn toàn, nên không diễn giải standard deviation giữa fold như confidence interval chính xác trong mọi thiết lập.

Với dữ liệu có nhóm hoặc chuỗi thời gian, phải giữ cấu trúc trong split. Không random K-fold theo từng dòng nếu điều đó làm cùng thực thể hoặc tương lai xuất hiện ở train và validation.

## 19. Ví dụ Python: tính MAE, RMSE và R-squared

Ví dụ dùng scikit-learn. Giả sử mô hình đã được fit chỉ trên train và dự đoán trên test chưa dùng để lựa chọn.

~~~python
import numpy as np
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score,
)

y_pred = model.predict(X_test)

mae = mean_absolute_error(y_test, y_pred)
rmse = np.sqrt(mean_squared_error(y_test, y_pred))
r2 = r2_score(y_test, y_pred)

print(f"MAE: {mae:.3f}")
print(f"RMSE: {rmse:.3f}")
print(f"R-squared: {r2:.3f}")
~~~

Diễn giải kết quả phải ghi đơn vị target cho MAE/RMSE. R-squared không có đơn vị. Nếu target được log-transform trong quá trình train, hãy inverse transform dự đoán trước khi tính metric trên thang nghiệp vụ.

## 20. Ví dụ Python: so sánh với baseline trung bình

Baseline trung bình dùng mean của train để dự đoán mọi quan sát trong test. Không tính mean từ test để tạo dự đoán baseline có thể triển khai.

~~~python
import numpy as np
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

baseline_value = np.mean(y_train)
baseline_pred = np.full(shape=len(y_test), fill_value=baseline_value)
model_pred = model.predict(X_test)

def regression_report(y_true, y_pred):
    return {
        "MAE": mean_absolute_error(y_true, y_pred),
        "RMSE": np.sqrt(mean_squared_error(y_true, y_pred)),
        "R2": r2_score(y_true, y_pred),
    }

print("Baseline:", regression_report(y_test, baseline_pred))
print("Model:", regression_report(y_test, model_pred))
~~~

R-squared của mô hình và baseline trên cùng test có thể so sánh trực tiếp. Baseline dự đoán mean train có thể không đạt R-squared bằng 0 trên test vì mean train khác mean test. R-squared định nghĩa trong metric dùng mean của y_true trên chính tập đánh giá làm mốc tham chiếu.

## 21. Ví dụ Python: phân tích residual

Đoạn mã sau tính residual, bias trung bình và các phân vị của absolute error. Có thể dùng thêm biểu đồ residual theo predicted value hoặc feature.

~~~python
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

y_true = np.asarray(y_test)
y_pred = np.asarray(model_pred)
residual = y_true - y_pred
absolute_error = np.abs(residual)

print("Mean residual:", residual.mean())
print("Median residual:", np.median(residual))
print("P90 absolute error:", np.quantile(absolute_error, 0.90))
print("P99 absolute error:", np.quantile(absolute_error, 0.99))

residual_report = pd.DataFrame({
    "actual": y_true,
    "predicted": y_pred,
    "residual": residual,
    "absolute_error": absolute_error,
})

plt.scatter(residual_report["predicted"], residual_report["residual"], alpha=0.5)
plt.axhline(0, linestyle="--")
plt.xlabel("Predicted value")
plt.ylabel("Residual (actual - predicted)")
plt.title("Residual vs predicted")
plt.show()
~~~

Biểu đồ không tự kết luận mô hình tốt/xấu. Hãy tìm cấu trúc có ý nghĩa, kiểm tra các điểm cực đoan và so sánh theo segment. Nếu dữ liệu lớn, có thể lấy mẫu để vẽ nhưng cần giữ cách lấy mẫu minh bạch.

## 22. Các lỗi thường gặp khi đánh giá regression

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ báo cáo R-squared | Bỏ qua độ lớn sai số thực tế | Báo MAE và RMSE cùng R-squared |
| Chỉ báo cáo MAE | Che giấu đuôi sai số lớn | Xem thêm RMSE và quantile absolute error |
| Xem RMSE là độ lệch chuẩn residual | Diễn giải sai công thức | Ghi rõ RMSE là căn MSE |
| Cho rằng R-squared luôn từ 0 đến 1 | Bỏ qua trường hợp mô hình kém baseline | Chấp nhận và điều tra R-squared âm |
| Tính metric trên train | Đánh giá quá lạc quan | Dùng validation/test độc lập |
| Chia ngẫu nhiên dữ liệu thời gian | Leakage tương lai | Temporal split |
| Fit preprocessing trước khi chia fold | Leakage phân phối | Dùng Pipeline |
| Xóa ngoại lệ vì metric xấu | Che giấu rủi ro thực tế | Xác minh nguyên nhân và báo rõ quy tắc |
| So metric khác đơn vị/thang target | So sánh sai | Đưa về cùng thang nghiệp vụ |
| Chỉ xem metric trung bình | Che giấu nhóm dự đoán kém | Báo theo segment |
| So R-squared trên tập target có variance khác nhau | Kết luận sai về mô hình | So trên cùng tập/định nghĩa mục tiêu |
| Dùng test để chọn metric/hyperparameter | Test mất độc lập | Chọn trên validation, test cuối một lần |

## 23. Quy trình đánh giá regression

1. Xác định target, đơn vị và thời điểm cần dự đoán.
2. Xác định chi phí under-prediction và over-prediction.
3. Chọn train/validation/test phù hợp cấu trúc dữ liệu.
4. Tạo baseline trung bình/trung vị hoặc baseline nghiệp vụ.
5. Fit preprocessing và mô hình chỉ trên train.
6. Chọn hyperparameter bằng validation hoặc cross-validation.
7. Tính MAE, RMSE và R-squared trên cùng tập đánh giá.
8. Kiểm tra mean residual và residual plot.
9. Xem quantile absolute error, ngoại lệ và metric theo segment.
10. Kiểm tra hiệu năng theo thời gian và các nhóm quan trọng.
11. Khóa cấu hình và chỉ sau đó đánh giá test cuối.
12. Ghi lại version dữ liệu, split, seed, metric và đơn vị.

## 24. Bài tập thực hành

### Bài tập 1 — Tính MAE và RMSE

Một mô hình dự đoán nhu cầu sản phẩm có kết quả:

| Ngày | Thực tế | Dự đoán |
|---:|---:|---:|
| 1 | 100 | 110 |
| 2 | 120 | 115 |
| 3 | 80 | 70 |
| 4 | 200 | 170 |

1. Tính residual của từng ngày theo quy ước \(e=y-\hat y\).
2. Tính MAE.
3. Tính RMSE.
4. Giải thích vì sao RMSE lớn hơn MAE.

### Bài tập 2 — Diễn giải R-squared âm

Trên tập test, baseline dự đoán trung bình có SSE là 500. Mô hình có SSE là 650.

1. Tính R-squared.
2. Diễn giải kết quả.
3. Nêu hai nguyên nhân có thể khiến mô hình tệ hơn baseline.

### Bài tập 3 — Chọn MAE hay RMSE

Một hệ thống dự báo lượng điện tiêu thụ. Sai số nhỏ thường có thể bù bằng vận hành dự phòng, nhưng sai số cực lớn có thể gây quá tải.

1. Metric nào cần được chú ý hơn và vì sao?
2. Vì sao vẫn nên báo cả MAE?
3. Nêu một metric bổ sung có thể mô tả đuôi sai số.

### Bài tập 4 — Residual có cấu trúc

Residual dương tăng dần khi predicted value tăng. Mean residual toàn tập gần 0.

1. Vì sao mean residual gần 0 chưa chứng minh không có bias?
2. Pattern này có thể gợi ý vấn đề gì?
3. Cần phân tích thêm theo feature hoặc segment nào?

### Bài tập 5 — R-squared và correlation

Một mô hình dự đoán \(\hat y=2y+100\) trên một tập dữ liệu.

1. Vì sao correlation giữa y và dự đoán có thể rất cao?
2. Vì sao MAE/RMSE vẫn có thể lớn?
3. Điều này cho thấy giới hạn gì khi chỉ dùng correlation để đánh giá?

### Bài tập 6 — Chia tập đúng

Một bộ dữ liệu giá thuê có nhiều căn hộ trong cùng tòa nhà và nhiều tháng quan sát cho mỗi căn. Mục tiêu là dự đoán giá tháng tiếp theo cho các tòa nhà đang hoạt động.

1. Vì sao random split theo dòng có thể gây leakage?
2. Nên thiết kế temporal split như thế nào?
3. Nếu muốn dự đoán cho tòa nhà hoàn toàn mới, cần thêm kiểu đánh giá nào?

## 25. Gợi ý tự đối chiếu

### Đáp án Bài tập 1

Residual lần lượt là -10, 5, 10 và 30. MAE bằng \((10+5+10+30)/4=13,75\). RMSE bằng \(\sqrt{(100+25+100+900)/4}=\sqrt{281,25}\approx16,77\). Residual 30 được bình phương thành 900 nên ảnh hưởng lớn tới RMSE.

### Đáp án Bài tập 2

\[
R^2=1-\frac{650}{500}=-0,3.
\]

Mô hình có SSE lớn hơn baseline dự đoán trung bình trên test, nên R-squared âm. Nguyên nhân có thể là overfitting, distribution shift, feature không đủ thông tin hoặc pipeline triển khai khác train.

### Đáp án Bài tập 3

RMSE cần được chú ý vì phạt mạnh sai số lớn, phù hợp với rủi ro quá tải. MAE vẫn hữu ích để diễn giải độ lệch điển hình theo đơn vị kWh và tránh để một vài sự cố che khuất phần lớn dự đoán. Có thể báo P95/P99 absolute error hoặc tỷ lệ sai số vượt ngưỡng vận hành.

### Đáp án Bài tập 4

Mean residual gần 0 có thể do residual dương ở vùng giá trị cao triệt tiêu residual âm ở vùng thấp. Residual tăng theo predicted value có thể cho thấy bias theo quy mô, quan hệ phi tuyến hoặc phương sai thay đổi. Cần vẽ residual theo predicted value và các feature như quy mô, phân khúc, thời gian, khu vực.

### Đáp án Bài tập 5

Phép biến đổi tuyến tính dương giữ correlation ở mức 1 nếu không có nhiễu, nhưng dự đoán bị scale và offset. Vì vậy residual có thể lớn và MAE/RMSE phản ánh sai lệch đơn vị. Correlation chỉ đo xu hướng biến thiên cùng nhau, không đo agreement hay độ chính xác tuyệt đối.

### Đáp án Bài tập 6

Random split có thể để dữ liệu cùng tòa nhà và tháng gần nhau ở cả train/test, khiến mô hình học thông tin đặc thù và tương lai. Với mục tiêu tháng tiếp theo, dùng temporal split: train trên các tháng trước cutoff, validation/test trên các tháng sau; feature chỉ dùng dữ liệu có trước thời điểm dự đoán. Để đánh giá tòa nhà mới, giữ toàn bộ một số building ID khỏi train và dùng group-based holdout.

## 26. Checklist trước khi báo cáo metric hồi quy

- [ ] Đã xác định target, đơn vị và thời điểm dự đoán.
- [ ] Đã chọn cách chia tập phù hợp thời gian/nhóm.
- [ ] Đã giữ test độc lập khỏi tuning và lựa chọn mô hình.
- [ ] Đã có baseline phù hợp.
- [ ] Đã tính MAE và RMSE trên cùng tập và cùng thang target.
- [ ] Đã tính và diễn giải R-squared, kể cả trường hợp âm/không xác định.
- [ ] Đã ghi rõ target có được biến đổi hay không.
- [ ] Đã kiểm tra residual mean và residual plots.
- [ ] Đã kiểm tra ngoại lệ và đuôi absolute error.
- [ ] Đã xem metric theo segment và theo thời gian.
- [ ] Đã xác định sample weights và quy tắc aggregate nếu có.
- [ ] Đã báo độ biến thiên metric qua cross-validation khi phù hợp.
- [ ] Đã so sánh mô hình với baseline theo mục tiêu nghiệp vụ.
- [ ] Đã ghi version dữ liệu, split, seed, pipeline và model.

**MAE, RMSE và R-squared bổ sung cho nhau.** MAE diễn tả độ lớn sai số tuyệt đối trung bình; RMSE nhấn mạnh những lần dự đoán lệch lớn; R-squared so sánh mô hình với baseline trung bình trên tập đánh giá. Hãy kết hợp chúng với residual analysis, baseline, metric theo phân khúc và một quy trình chia tập không rò rỉ để biết mô hình thực sự có ích ở đâu và còn rủi ro gì.
