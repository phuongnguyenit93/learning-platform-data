# Random undersampling và giới hạn mất thông tin

Trong chương **Dữ liệu mất cân bằng** của học phần **AI_MACHINE_LEARNING**, một bài toán phân loại có thể chứa rất ít mẫu thuộc lớp cần phát hiện và rất nhiều mẫu thuộc lớp còn lại. Ví dụ, giao dịch gian lận chỉ chiếm một tỷ lệ nhỏ, lỗi thiết bị hiếm hơn trạng thái bình thường, hoặc một bệnh lý chỉ xuất hiện ở một phần nhỏ hồ sơ. Nếu mô hình tối ưu loss trên dữ liệu có tỷ lệ lớp như vậy, lớp đa số có thể chi phối quá trình học và mô hình dễ bỏ sót lớp thiểu số.

**Random undersampling** giảm số mẫu của lớp đa số bằng cách chọn ngẫu nhiên một tập con, trong khi giữ lại các mẫu lớp thiểu số. Cách này làm tập huấn luyện nhỏ hơn, giảm thời gian fit và có thể giúp mô hình chú ý hơn đến lớp hiếm. Tuy nhiên, các mẫu bị loại bỏ cũng chứa thông tin về phân phối, biến thiên và những trường hợp biên của lớp đa số. Nếu loại nhầm các ví dụ quan trọng, mô hình có thể tăng false positive hoặc mất khả năng phân biệt những vùng dữ liệu khó.

Vì vậy, random undersampling là một lựa chọn có đánh đổi: giảm số lượng mẫu đa số để cân bằng quá trình học, đồng thời chấp nhận mất một phần thông tin. Hiệu quả phụ thuộc vào kích thước dữ liệu, mức độ dư thừa của lớp đa số, sự đa dạng của các nhóm con, độ khó ở decision boundary và mục tiêu vận hành. Cần so sánh với baseline không sampling, thử nhiều tỷ lệ lấy mẫu và đánh giá trên validation/test giữ nguyên phân phối tự nhiên.

Học phần **AI_MACHINE_LEARNING** hướng đến việc chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài học này giúp người học hiểu cơ chế undersampling, định lượng mức dữ liệu bị loại, nhận diện rủi ro mất thông tin và triển khai lấy mẫu đúng vị trí trong pipeline.

Sau bài học, bạn có thể:

1. Giải thích vì sao dữ liệu mất cân bằng gây khó khăn cho phân loại.
2. Mô tả cách random undersampling chọn mẫu từ lớp đa số.
3. Tính số mẫu còn lại theo sampling ratio và ngân sách dữ liệu.
4. Phân tích lợi ích về tốc độ và giới hạn do mất thông tin.
5. Nhận diện nguy cơ bỏ mất nhóm con, outlier hợp lệ và mẫu gần decision boundary.
6. Phân biệt undersampling với class weighting, oversampling và threshold tuning.
7. Đặt sampler bên trong train fold để tránh leakage.
8. Đánh giá mô hình trên validation/test giữ nguyên phân phối tự nhiên.
9. Xây dựng baseline và thí nghiệm random undersampling bằng Python.

## 1. Bài toán phân loại mất cân bằng

### 1.1. Tỷ lệ lớp

Giả sử tập dữ liệu phân loại nhị phân có:

- $N_{\min}$ mẫu thuộc lớp thiểu số.
- $N_{\maj}$ mẫu thuộc lớp đa số.
- Tổng số mẫu $N=N_{\min}+N_{\maj}$.

Tỷ lệ lớp thiểu số:

$$
\pi_{\min}=\frac{N_{\min}}{N}.
$$

Tỷ lệ mất cân bằng có thể biểu diễn:

$$
IR=\frac{N_{\maj}}{N_{\min}}.
$$

Ví dụ có 900 mẫu bình thường và 100 mẫu lỗi thì $IR=9$, tỷ lệ lỗi là 10%.

### 1.2. Vì sao accuracy có thể gây hiểu nhầm?

Nếu 99% giao dịch là bình thường, mô hình luôn dự đoán "bình thường" đạt accuracy 99% nhưng recall của lớp gian lận bằng 0. Mô hình không thực hiện được mục tiêu phát hiện.

Vì vậy, cần xem:

- Recall lớp thiểu số: phát hiện được bao nhiêu trường hợp dương tính thật.
- Precision lớp thiểu số: trong các trường hợp báo dương tính, bao nhiêu trường hợp đúng.
- F1 hoặc F-beta theo mục tiêu.
- PR-AUC khi lớp dương hiếm và precision-recall quan trọng.
- Balanced accuracy và confusion matrix.
- Chi phí false negative và false positive trong nghiệp vụ.

Không có một metric tối ưu cho mọi bài toán. Chọn metric theo hậu quả của các loại lỗi.

### 1.3. Mất cân bằng không đồng nghĩa dữ liệu lỗi

Tỷ lệ lớp thấp có thể phản ánh đúng thế giới thực. Không nên tự động xem dữ liệu mất cân bằng là lỗi cần cân bằng về 50/50. Tỷ lệ hiếm có thể mang thông tin về xác suất nền và chi phí thực tế.

Sampling là một kỹ thuật huấn luyện, không phải quy tắc thay đổi phân phối đánh giá. Nếu production có 1% gian lận, test cần giữ tỷ lệ tự nhiên hoặc có thiết kế lấy mẫu và trọng số hiệu chỉnh rõ ràng.

### 1.4. Những nguyên nhân cần kiểm tra trước khi sampling

- Lỗi thu thập hoặc gán nhãn.
- Một lớp bị thiếu do quy trình lọc dữ liệu.
- Train/validation/test có tỷ lệ lớp khác nhau bất thường.
- Leakage từ feature hoặc thực thể trùng lặp.
- Label delay khiến lớp hiếm chưa được xác nhận đầy đủ.
- Sự khác biệt giữa tỷ lệ trong dữ liệu lịch sử và tỷ lệ production.

Sampling không sửa được các vấn đề này. Hãy hiểu nguyên nhân mất cân bằng trước khi chọn kỹ thuật.

## 2. Random undersampling là gì?

Random undersampling (RUS) giảm số mẫu lớp đa số bằng cách chọn ngẫu nhiên một tập con từ lớp đó. Các mẫu lớp thiểu số thường được giữ lại toàn bộ.

### 2.1. Cơ chế cơ bản

Với dữ liệu nhị phân:

1. Xác định lớp đa số và lớp thiểu số.
2. Chọn số mẫu đa số mục tiêu.
3. Lấy ngẫu nhiên số mẫu đó từ lớp đa số.
4. Ghép tập con đa số với các mẫu thiểu số.
5. Huấn luyện mô hình trên tập sau sampling.

Nếu lấy mẫu không hoàn lại, mỗi mẫu đa số có cơ hội được giữ như nhau và không có mẫu nào bị nhân bản.

### 2.2. Ví dụ trực quan

| Giai đoạn | Lớp đa số | Lớp thiểu số | Tổng |
| --- | ---: | ---: | ---: |
| Trước sampling | 900 | 100 | 1.000 |
| Sau sampling 1:1 | 100 | 100 | 200 |

Minh họa: giữ toàn bộ 100 mẫu thiểu số và chọn ngẫu nhiên 100 trong 900 mẫu đa số. 800 mẫu đa số không tham gia lần huấn luyện này.

### 2.3. Lấy mẫu không hoàn lại và có hoàn lại

- **Without replacement:** một mẫu đa số chỉ có thể được chọn tối đa một lần trong tập con. Đây là lựa chọn thường dùng.
- **With replacement:** một mẫu có thể được chọn nhiều lần, tạo ra trọng số ngầm cho các mẫu được chọn. Cách này gần với bootstrap sampling hơn và không phải dạng undersampling mặc định phổ biến.

Nếu mục tiêu là giảm kích thước tập huấn luyện mà không nhân bản dữ liệu, dùng lấy mẫu không hoàn lại.

### 2.4. Sampling ratio

Với binary classification, định nghĩa tỷ lệ sau sampling:

$$
\alpha_{us}=
\frac{N_{\min}}{N_{\maj,\mathrm{after}}}.
$$

Số mẫu đa số cần giữ:

$$
N_{\maj,\mathrm{after}}=
\frac{N_{\min}}{\alpha_{us}}.
$$

Ví dụ có 1.000 mẫu thiểu số:

- $\alpha_{us}=1$: giữ 1.000 mẫu đa số.
- $\alpha_{us}=0,5$: giữ 2.000 mẫu đa số.
- $\alpha_{us}=0,25$: giữ 4.000 mẫu đa số.

Tỷ lệ nhỏ hơn 1 giữ lại nhiều mẫu đa số hơn; tỷ lệ bằng 1 tạo tập cân bằng theo số lượng.

### 2.5. Ví dụ tính số mẫu bị loại

Giả sử:

- Lớp thiểu số: 1.000 mẫu.
- Lớp đa số: 9.000 mẫu.
- Chọn $\alpha_{us}=0,5$.

Khi đó:

$$
N_{\maj,\mathrm{after}}=
\frac{1.000}{0,5}=2.000.
$$

Tập train sau sampling có 3.000 mẫu, gồm 1.000 thiểu số và 2.000 đa số. Số mẫu đa số bị loại:

$$
9.000-2.000=7.000.
$$

Ta giảm 7.000 hàng trong tập đa số, tương đương loại khoảng 77,8% số mẫu đa số. Con số này cần được cân nhắc với độ đa dạng và mức dư thừa của dữ liệu.

## 3. Lợi ích của random undersampling

### 3.1. Giảm chi phí huấn luyện

Khi lớp đa số có hàng triệu hoặc hàng tỷ mẫu, giảm số hàng có thể:

- Giảm thời gian đọc và xử lý dữ liệu.
- Giảm bộ nhớ cần thiết cho một số estimator.
- Giảm số phép tính trong mỗi epoch hoặc lần fit.
- Cho phép thử nhiều mô hình/siêu tham số hơn trong cùng ngân sách.

Lợi ích này phụ thuộc thuật toán. Với mô hình có chi phí gần tuyến tính theo số mẫu, giảm dữ liệu có thể giúp rõ rệt; với mô hình có chi phí chi phối bởi số feature hoặc cấu trúc khác, mức tiết kiệm có thể nhỏ hơn.

### 3.2. Giảm mức áp đảo của lớp đa số

Nếu loss cộng đóng góp của từng mẫu, lớp đa số có thể chiếm phần lớn gradient/objective chỉ vì có nhiều hàng. Giảm số mẫu đa số làm thay đổi trọng số tương đối mà mỗi lớp đóng góp trong tập train.

Điều này có thể giúp mô hình học ranh giới phân loại có ích hơn cho lớp thiểu số, nhất là khi dữ liệu đa số có nhiều mẫu gần trùng lặp.

### 3.3. Giảm dư thừa

Một số tập dữ liệu có nhiều bản ghi rất giống nhau:

- Log trạng thái bình thường được ghi liên tục.
- Nhiều ảnh gần giống từ cùng camera và bối cảnh.
- Nhiều giao dịch lặp theo mẫu mua sắm phổ biến.

Nếu các mẫu này cung cấp ít thông tin mới, lấy một tập con có thể giữ phần lớn cấu trúc cần thiết trong khi giảm chi phí.

Tuy nhiên, không thể giả định các mẫu đa số dư thừa chỉ vì chúng thuộc lớp đa số. Cần kiểm tra độ đa dạng và nhóm con trước khi loại bỏ.

### 3.4. Hỗ trợ khám phá mô hình

Tập train nhỏ hơn có thể giúp thử nhanh baseline, so sánh thuật toán hoặc chạy thí nghiệm sơ bộ. Kết quả sơ bộ cần được xác nhận trên quy trình đầy đủ và dữ liệu đánh giá tự nhiên trước khi quyết định triển khai.

## 4. Giới hạn mất thông tin

Điểm yếu cốt lõi của random undersampling là loại bỏ một phần dữ liệu lớp đa số mà không xét trực tiếp mức độ quan trọng của từng mẫu.

### 4.1. Mất độ đa dạng của lớp đa số

Lớp đa số thường chứa nhiều nhóm con:

- Khách hàng theo vùng địa lý hoặc mức chi tiêu.
- Giao dịch theo kênh, thời điểm và thiết bị.
- Trạng thái máy theo tải, nhiệt độ và tuổi thiết bị.
- Ảnh theo camera, ánh sáng, nền và góc chụp.

Lấy mẫu ngẫu nhiên đơn giản có thể giữ nhiều mẫu từ nhóm lớn và quá ít mẫu từ nhóm hiếm. Khi đó mô hình học kém những biến thể đa số quan trọng.

### 4.2. Mất các mẫu gần decision boundary

Các mẫu đa số gần ranh giới phân loại thường khó và có giá trị cho việc xác định decision boundary. Random undersampling có thể loại bỏ chúng như mọi mẫu khác.

Nếu chỉ còn các mẫu đa số rất điển hình, mô hình có thể học ranh giới quá đơn giản, tăng false positive trên những trường hợp đa số khó.

### 4.3. Mất outlier hợp lệ

Outlier trong lớp đa số không nhất thiết là lỗi. Một trường hợp hiếm nhưng hợp lệ có thể quan trọng để tránh cảnh báo nhầm. Nếu random sample bỏ qua nhóm này, mô hình không học được phạm vi hợp lệ của lớp đa số.

Trước khi loại outlier, cần phân biệt:

- Lỗi dữ liệu hoặc gán nhãn.
- Trường hợp hợp lệ nhưng hiếm.
- Nhóm con quan trọng về nghiệp vụ.
- Mẫu nhiễu không thể xác minh.

Không xóa outlier chỉ vì nó khác phần đông.

### 4.4. Tăng phương sai giữa các lần lấy mẫu

Hai lần random undersampling với seed khác nhau có thể giữ các mẫu đa số khác nhau. Nếu lớp đa số đa dạng, mô hình fit từ hai tập con có thể khác nhau đáng kể.

Do đó, một lần lấy mẫu không đủ để kết luận phương pháp ổn định. Nên lặp nhiều seed hoặc dùng ensemble để quan sát độ nhạy.

### 4.5. Thay đổi phân phối và prior

Undersampling thay đổi tỷ lệ lớp trong dữ liệu train. Mô hình có thể học xác suất hậu nghiệm theo prior nhân tạo sau sampling, khác với prior production.

Nếu cần xác suất có ý nghĩa vận hành, phải đánh giá calibration trên validation có phân phối tự nhiên và cân nhắc hiệu chỉnh prior khi các giả định phù hợp. Không nên xem xác suất do mô hình trả ra sau sampling là xác suất production đã được hiệu chuẩn.

### 4.6. Không bảo đảm tăng hiệu năng

Undersampling có thể cải thiện recall lớp thiểu số nhưng làm giảm precision, accuracy hoặc khả năng nhận diện biến thể lớp đa số. Một số mô hình đã xử lý imbalance tốt qua class weighting hoặc objective riêng, nên undersampling có thể không đem lại lợi ích.

Luôn so sánh baseline không sampling và đánh giá trade-off theo mục tiêu nghiệp vụ.

## 5. Chọn sampling ratio

Không có một tỷ lệ chuẩn cho mọi bài toán. Cần chọn ratio bằng thí nghiệm trên development data, giữ validation/test ở phân phối mục tiêu.

### 5.1. Cân bằng hoàn toàn 1:1

Với $\alpha_{us}=1$, số mẫu đa số sau sampling bằng số mẫu thiểu số. Ưu điểm là cân bằng số lượng; nhược điểm là có thể loại bỏ quá nhiều dữ liệu đa số.

Không nên chọn 1:1 chỉ vì đây là tỷ lệ dễ nhớ. Nếu có 1 triệu mẫu đa số và 10.000 mẫu thiểu số, tỷ lệ 1:1 loại 99% lớp đa số và có thể mất nhiều thông tin.

### 5.2. Cân bằng một phần

Có thể giữ nhiều mẫu đa số hơn lớp thiểu số, ví dụ:

- $\alpha_{us}=0,25$: đa số còn gấp 4 lần thiểu số.
- $\alpha_{us}=0,5$: đa số còn gấp 2 lần thiểu số.
- $\alpha_{us}=0,8$: đa số còn nhiều hơn 25% so với thiểu số.

Tỷ lệ lớn hơn 1 không phải mục tiêu thông thường của undersampling khi giữ toàn bộ lớp thiểu số; cần kiểm tra định nghĩa sampling_strategy của thư viện và cách chỉ định lớp.

### 5.3. Tính theo ngân sách dữ liệu

Nếu muốn tập train sau sampling có tối đa $N_{\mathrm{target}}$ mẫu và giữ toàn bộ minority:

$$
N_{\maj,\mathrm{after}}=
N_{\mathrm{target}}-N_{\min}.
$$

Sau đó:

$$
\alpha_{us}=
\frac{N_{\min}}
{N_{\mathrm{target}}-N_{\min}}.
$$

Chỉ khả thi nếu $N_{\mathrm{target}}>N_{\min}$ và số mẫu đa số hiện có đủ lớn.

### 5.4. Thử nhiều ratio

Một thí nghiệm có thể so sánh:

- Không undersampling.
- $\alpha_{us}=0,25$.
- $\alpha_{us}=0,5$.
- $\alpha_{us}=1$.

Các tỷ lệ này là ví dụ để bắt đầu, không phải khuyến nghị cố định. Chọn ratio theo validation metric và ngân sách; test cuối chỉ dùng sau khi cấu hình được chốt.

### 5.5. Xem metric và số mẫu được giữ

Với mỗi ratio, lưu:

- Số mẫu từng lớp trước/sau.
- Tỷ lệ phần trăm mẫu đa số bị loại.
- Recall, precision, F1 hoặc PR-AUC.
- False positive/false negative và chi phí.
- Thời gian fit.
- Metric theo nhóm con quan trọng.

Một ratio có recall tốt hơn nhưng loại bỏ 95% đa số và làm false positive tăng mạnh có thể không phù hợp triển khai.

## 6. Random undersampling và các phương pháp khác

### 6.1. So sánh với class weighting

Class weighting điều chỉnh mức phạt loss theo lớp mà không loại bỏ mẫu:

$$
J(\theta)=
\sum_{i=1}^{N}w_{y_i}\ell(f_\theta(x_i),y_i).
$$

Ưu điểm:

- Giữ lại dữ liệu của lớp đa số.
- Có thể tăng mức quan tâm đến lớp thiểu số.
- Không cần tạo tập con nhỏ hơn.

Hạn chế:

- Một số estimator không hỗ trợ hoặc phản ứng khác nhau với sample/class weights.
- Giữ toàn bộ dữ liệu nên chi phí fit vẫn cao.
- Trọng số quá lớn có thể làm mô hình nhạy với nhãn nhiễu lớp hiếm.

### 6.2. So sánh với random oversampling

Random oversampling tăng số mẫu thiểu số bằng cách lấy lại mẫu có hoàn lại. Nó giữ dữ liệu đa số nhưng có thể lặp lại mẫu minority, làm mô hình overfit các ví dụ hiếm.

### 6.3. So sánh với SMOTE

SMOTE tạo mẫu thiểu số tổng hợp từ các láng giềng trong feature space. Nó không đơn giản chỉ sao chép mẫu nhưng có thể tạo điểm không thực tế khi feature có cấu trúc phức tạp, categorical hoặc ranh giới phi tuyến.

### 6.4. So sánh với threshold tuning

Threshold tuning giữ mô hình và xác suất/score, thay đổi ngưỡng quyết định để điều chỉnh precision-recall trade-off. Nó không thay đổi dữ liệu huấn luyện và có thể là lựa chọn đơn giản nếu score đã có khả năng xếp hạng tốt.

Threshold phải được chọn trên validation, không phải test. Nếu dùng threshold khác 0,5, cần đánh giá calibration và chi phí theo phân phối production.

### 6.5. Bảng so sánh

| Phương pháp | Thay đổi gì? | Lợi ích chính | Giới hạn |
| --- | --- | --- | --- |
| Random undersampling | Giảm mẫu đa số | Giảm chi phí, giảm áp đảo số lượng | Mất thông tin đa số |
| Class weighting | Tăng trọng số loss cho lớp | Giữ toàn bộ mẫu | Phụ thuộc estimator và trọng số |
| Random oversampling | Lặp mẫu thiểu số | Tăng đóng góp minority | Có thể overfit mẫu lặp |
| SMOTE | Tạo mẫu minority tổng hợp | Bổ sung vùng feature minority | Mẫu tổng hợp có thể không thực tế |
| Threshold tuning | Đổi ngưỡng dự đoán | Điều chỉnh trade-off theo chi phí | Không sửa ranking/model fit |

Không có phương pháp thắng trong mọi bài toán. Nên tạo baseline so sánh có kiểm soát thay vì mặc định dùng một kỹ thuật.

## 7. Repeated undersampling và ensemble

Một lần random undersampling chỉ giữ một tập con đa số. Để giảm phụ thuộc vào tập con cụ thể, có thể lặp việc lấy mẫu với các seed khác nhau hoặc kết hợp nhiều mô hình được huấn luyện trên các tập con khác nhau.

### 7.1. Repeated random undersampling

Quy trình:

1. Giữ nguyên tập minority.
2. Lấy một tập con majority theo ratio đã chọn.
3. Huấn luyện mô hình và lưu dự đoán/metric.
4. Lặp với seed khác để lấy tập con majority mới.
5. So sánh kết quả hoặc tổng hợp dự đoán.

Lặp lại giúp quan sát độ nhạy theo mẫu được giữ. Nếu các lần chạy cho kết quả rất khác, đó là dấu hiệu mô hình phụ thuộc mạnh vào phần dữ liệu majority bị loại.

### 7.2. Ensemble từ nhiều tập con

Có thể huấn luyện nhiều base learners, mỗi learner dùng một tập con majority khác nhau, rồi tổng hợp xác suất hoặc phiếu dự đoán:

$$
\hat p(y=1\mid x)=
\frac{1}{M}\sum_{m=1}^{M}
\hat p_m(y=1\mid x).
$$

Mỗi learner nhìn thấy một phần khác nhau của lớp đa số. Ensemble có thể khôi phục một phần độ đa dạng bị mất trong từng learner và giảm phương sai do một lần lấy mẫu.

### 7.3. Balanced bagging và balanced random forest

Một số thuật toán ensemble tích hợp sampling trong từng base estimator:

- Balanced bagging: mỗi base learner được huấn luyện trên tập con có cân bằng hoặc tỷ lệ được điều chỉnh.
- Balanced random forest: các cây sử dụng mẫu majority được undersample trong quá trình tạo cây.
- EasyEnsemble: kết hợp nhiều tập con majority với quy trình boosting.

Các phương pháp này có thể tận dụng nhiều phần dữ liệu majority hơn qua toàn bộ ensemble, nhưng tăng chi phí và độ phức tạp. Cần kiểm tra cách thư viện thực hiện sampling, bootstrap và xác suất đầu ra.

### 7.4. Ensemble không khôi phục hoàn toàn thông tin đã mất

Nếu mọi tập con đều được lấy từ cùng dữ liệu, một mẫu majority có thể không xuất hiện ở bất kỳ learner nào hoặc xuất hiện nhiều lần. Ensemble giảm phụ thuộc vào một tập con nhưng không tạo thêm thông tin mới và không bảo đảm bao phủ mọi nhóm con quan trọng.

### 7.5. Khi nào nên lặp/ensemble?

Cân nhắc khi:

- Lớp đa số rất lớn và có nhiều vùng feature khác nhau.
- Một lần undersampling cho kết quả biến động theo seed.
- Có đủ ngân sách để fit nhiều learner.
- Cần cân bằng giữa tốc độ từng learner và mức bao phủ dữ liệu.

Nếu chỉ cần baseline đơn giản, bắt đầu bằng một lần undersampling với vài ratio và so sánh class weighting trước khi tăng độ phức tạp.

## 8. Bảo toàn nhóm con và tính đại diện

Random undersampling đồng đều trên toàn bộ lớp đa số giữ xác suất chọn như nhau cho từng hàng, nhưng không bảo đảm các nhóm con được giữ theo tỷ lệ hoặc mức tối thiểu mong muốn.

### 8.1. Rủi ro mất nhóm hiếm

Giả sử lớp đa số có:

- 80.000 mẫu từ kênh web.
- 15.000 mẫu từ kênh cửa hàng.
- 5.000 mẫu từ kênh đối tác.

Nếu chỉ giữ 10% lớp đa số, số mẫu kỳ vọng lần lượt là 8.000, 1.500 và 500. Tuy nhiên, một nhóm con nhỏ hơn nữa bên trong kênh đối tác có thể còn rất ít hoặc không còn mẫu.

### 8.2. Phân tầng trước khi lấy mẫu

Nếu có các nhóm nghiệp vụ quan trọng, có thể lấy mẫu riêng trong từng strata như:

- Nguồn dữ liệu.
- Khu vực.
- Thiết bị.
- Giai đoạn thời gian.
- Nhóm tuổi hoặc phân khúc đã được phép sử dụng.

Phân bổ quota theo strata giúp giữ độ phủ nhóm con. Quota cần dựa trên yêu cầu triển khai và không dùng thông tin test để quyết định.

### 8.3. Không nên phân tầng quá mức

Nếu tạo quá nhiều strata, một số ô có thể rất nhỏ và tỷ lệ lấy mẫu không ổn định. Hãy xác định nhóm có ý nghĩa nghiệp vụ, gộp nhóm hợp lý và kiểm tra số mẫu trước/sau.

### 8.4. Giữ các trường hợp biên quan trọng

Nếu phân tích miền cho thấy một số mẫu majority gần decision boundary có ý nghĩa, có thể thiết kế quota hoặc kết hợp chiến lược lấy mẫu có chủ đích. Tuy nhiên, đó không còn là random undersampling đồng đều đơn thuần; cần ghi rõ quy tắc và đánh giá thiên lệch do sampling.

### 8.5. Sampling theo group và thời gian

Nếu có nhiều bản ghi cùng khách hàng/thiết bị, lấy mẫu từng hàng có thể làm một số group bị đại diện quá mức. Có thể:

- Giới hạn số hàng mỗi group.
- Lấy group trước, sau đó lấy hàng trong group.
- Giữ phân phối thời gian theo các giai đoạn.
- Đặt quota theo tổ hợp group/condition.

Đảm bảo cách lấy mẫu phù hợp với estimand. Nếu deployment cần dự đoán cho group mới, việc chia train/test vẫn phải tách group trước sampling.

## 9. Ảnh hưởng đến xác suất và calibration

Undersampling thay đổi prior lớp trong train. Điều này có thể ảnh hưởng đến xác suất dự đoán, đặc biệt khi mô hình được huấn luyện bằng loss xác suất.

### 9.1. Prior trong train và production

Gọi:

- $\pi_s=P_s(Y=1)$ là tỷ lệ dương tính trong dữ liệu sau sampling.
- $\pi_d=P_d(Y=1)$ là tỷ lệ dương tính trong production.

Thông thường, khi undersampling majority, $\pi_s>\pi_d$. Mô hình học trên dữ liệu đã sampling có thể đánh giá xác suất dương tính cao hơn mức thực tế nếu không hiệu chỉnh.

### 9.2. Hiệu chỉnh odds khi thỏa giả định

Trong trường hợp lấy mẫu phụ thuộc vào nhãn nhưng độc lập với feature bên trong từng lớp, tức $P_s(X\mid Y)=P_d(X\mid Y)$, và mô hình ước lượng xác suất đã calibrated theo phân phối sampled, có thể điều chỉnh log-odds:

$$
\operatorname{logit}(p_d)=
\operatorname{logit}(p_s)
+\log\frac{\pi_d}{1-\pi_d}
-\log\frac{\pi_s}{1-\pi_s}.
$$

Đây là hiệu chỉnh prior theo giả định label-dependent sampling. Không áp dụng máy móc nếu cách lấy mẫu còn phụ thuộc feature, nhóm hoặc thời gian; nếu concept drift làm $P(X\mid Y)$ thay đổi; hoặc mô hình chưa calibrated ngay cả trên phân phối sampled.

### 9.3. Calibration trên validation tự nhiên

Một quy trình thực tế:

1. Chia train/validation/test theo thiết kế phù hợp.
2. Chỉ undersample trong train.
3. Dùng validation giữ nguyên tỷ lệ production để đánh giá calibration.
4. Nếu cần, fit calibrator trên một tập calibration riêng hoặc bằng CV phù hợp.
5. Chốt threshold theo chi phí và mục tiêu nghiệp vụ.
6. Đánh giá test độc lập một lần.

Không dùng validation đã sampling để kết luận xác suất production đã calibrated.

### 9.4. Threshold không nhất thiết là 0,5

Ngưỡng tối ưu phụ thuộc chi phí:

$$
Cost(t)=C_{FP}\cdot FP(t)+C_{FN}\cdot FN(t).
$$

Có thể chọn threshold trên validation theo chi phí, recall tối thiểu hoặc precision tối thiểu. Cần lưu threshold cùng phiên bản mô hình và kiểm tra lại khi prior/chi phí production thay đổi.

## 10. Random undersampling trong multiclass

Với nhiều hơn hai lớp, có thể giảm số mẫu ở một hoặc nhiều lớp đông mẫu để kiểm soát phân phối train.

### 10.1. Xác định lớp cần giảm

Không nhất thiết chỉ có một lớp đa số. Có thể có nhiều lớp với số lượng khác nhau; cần quyết định lớp nào cần giữ bao nhiêu mẫu dựa trên mục tiêu.

### 10.2. Sampling strategy dạng dictionary

Một số thư viện cho phép chỉ định số lượng mong muốn theo từng lớp. Với imbalanced-learn, tham số sampling_strategy dạng float thường dành cho binary classification; bài toán multiclass nên dùng chiến lược phù hợp như dictionary hoặc tên chiến lược được hỗ trợ.

Luôn kiểm tra tài liệu phiên bản thư viện và số lượng lớp sau sampling.

### 10.3. Không xóa lớp hiếm

Sampling strategy phải giữ đủ mẫu cho từng lớp cần dự đoán. Nếu một lớp rất hiếm, undersampling các lớp còn lại quá mạnh có thể làm mô hình học thiếu bối cảnh và tăng nhầm lẫn giữa các lớp.

### 10.4. Đánh giá per-class

Báo cáo precision, recall, F1 và support cho từng lớp; xem confusion matrix. Macro-F1 cho trọng số lớp ngang nhau, trong khi weighted-F1 phản ánh số lượng mẫu. Hai metric trả lời hai câu hỏi khác nhau.

## 11. Đánh giá đúng sau undersampling

Nguyên tắc quan trọng nhất: chỉ sampling dữ liệu dùng để fit mô hình. Validation và test phải giữ nguyên phân phối tự nhiên nếu mục tiêu là hiệu năng trên production.

### 11.1. Chia tập trước, sampling sau

Quy trình:

1. Xác định đơn vị độc lập và chia train/validation/test.
2. Giữ validation/test nguyên trạng.
3. Trong mỗi lần fit, undersample chỉ phần train.
4. Dự đoán trên validation/test chưa sampling.
5. So sánh với baseline không sampling trên cùng split.

Không undersample toàn bộ dataset rồi mới chia train/test. Khi đó tập test không còn phản ánh tỷ lệ tự nhiên và các mẫu liên quan có thể rò rỉ giữa các phần.

### 11.2. Đặt sampler trong pipeline

Khi dùng cross-validation, mỗi fold phải tự lấy mẫu trên train fold. Dùng Pipeline của imbalanced-learn để sampler chỉ được fit trong giai đoạn fit của từng fold.

Với dữ liệu số, có thể đặt imputer và scaler trước sampler để thống kê preprocessing được fit trên toàn bộ train fold trước khi giảm số mẫu majority. Thứ tự cụ thể tùy biến đổi; mọi bước học tham số vẫn phải nằm trong pipeline để chỉ fit trên train fold.

### 11.3. Validation và test giữ phân phối tự nhiên

Không áp dụng RandomUnderSampler cho validation/test. Nếu validation/test bị cân bằng nhân tạo, precision, PR-AUC, calibration và chi phí ước lượng có thể không còn phản ánh production.

Nếu test được lấy mẫu theo thiết kế case-control hoặc oversample lớp hiếm để đủ số ca, phải lưu xác suất lấy mẫu và dùng trọng số/hiệu chỉnh phù hợp khi ước lượng metric population.

### 11.4. Splitter phải phù hợp cấu trúc

StratifiedKFold có thể phù hợp với mẫu độc lập. Nếu dữ liệu có nhiều giao dịch của cùng khách hàng, nhiều ảnh của cùng bệnh nhân hoặc chuỗi thời gian, cần GroupKFold/StratifiedGroupKFold hoặc time-aware split. Sampling chỉ diễn ra sau khi fold train đã được xác định.

### 11.5. Không để sampler tiếp cận validation qua preprocessing

Đặt sampler trong pipeline cùng imputer/scaler/encoder giúp mỗi fold fit các bước trên train fold. Nếu fit preprocessing trước khi chia CV, validation vẫn có thể ảnh hưởng thống kê biến đổi dù sampler đã nằm trong pipeline.

## 12. Chọn metric và đánh giá trade-off

### 12.1. Confusion matrix

Với lớp dương là lớp thiểu số:

| | Dự đoán dương | Dự đoán âm |
| --- | ---: | ---: |
| Thực tế dương | TP | FN |
| Thực tế âm | FP | TN |

- TP: phát hiện đúng trường hợp hiếm.
- FN: bỏ sót trường hợp hiếm.
- FP: báo động nhầm.
- TN: nhận diện đúng lớp đa số.

### 12.2. Precision và recall

$$
Precision=\frac{TP}{TP+FP},
\qquad
Recall=\frac{TP}{TP+FN}.
$$

Undersampling có thể làm recall tăng nhưng cũng làm FP tăng, khiến precision giảm. Cần xem cả hai theo chi phí thực tế.

### 12.3. F1 và F-beta

$$
F_1=2\cdot
\frac{Precision\cdot Recall}
{Precision+Recall}.
$$

F-beta:

$$
F_\beta=(1+\beta^2)
\frac{Precision\cdot Recall}
{\beta^2 Precision+Recall}.
$$

Nếu bỏ sót lớp dương tốn kém hơn, có thể chọn $\beta>1$ để nhấn mạnh recall; nếu false positive đắt hơn, có thể chọn $\beta<1$. Cần chọn beta trước khi tuning.

### 12.4. PR-AUC và ROC-AUC

PR-AUC (Average Precision trong một số API) thường hữu ích khi lớp dương rất hiếm vì thể hiện trade-off precision-recall. ROC-AUC đo khả năng xếp hạng giữa hai lớp nhưng có thể trông tốt ngay cả khi false positive rate nhỏ vẫn tạo ra số lượng cảnh báo nhầm lớn trong quần thể rất đông.

Nên báo PR-AUC cùng precision/recall tại threshold vận hành. ROC-AUC có thể là metric bổ sung, không phải lựa chọn duy nhất.

### 12.5. Balanced accuracy

Với phân loại nhị phân:

$$
BalancedAccuracy=
\frac{TPR+TNR}{2}.
$$

Metric này cho trọng số ngang nhau giữa recall lớp dương và recall lớp âm, phù hợp hơn accuracy khi tỷ lệ lớp mất cân bằng. Nhưng nó không thể hiện trực tiếp số false positive trong một hệ thống có số mẫu âm rất lớn.

### 12.6. Đánh giá theo chi phí

Nếu có chi phí nghiệp vụ:

$$
ExpectedCost=
C_{FN}\cdot FN+
C_{FP}\cdot FP.
$$

Có thể tính chi phí trên validation giữ phân phối tự nhiên và chọn ratio/threshold tối thiểu hóa chi phí, kèm constraint như recall tối thiểu hoặc số cảnh báo tối đa.

## 13. Quy trình lựa chọn random undersampling

Một quy trình thực nghiệm có thể áp dụng:

1. **Kiểm tra dữ liệu:** tỷ lệ lớp, nhãn, duplicate, nhóm con và label delay.
2. **Xác định mục tiêu:** lớp cần phát hiện, chi phí FN/FP và metric chính.
3. **Tạo split:** tách train/development validation/test theo đơn vị độc lập.
4. **Baseline:** huấn luyện không sampling và ghi metric tự nhiên.
5. **Chọn ratio:** thử một số mức phù hợp với ngân sách.
6. **Đặt sampler trong pipeline:** chỉ lấy mẫu train fold.
7. **Lặp seed:** kiểm tra độ nhạy khi lớp majority đa dạng.
8. **Phân tích:** metric tổng, per-class, per-group, thời gian và số mẫu bị loại.
9. **Calibration/threshold:** dùng validation có phân phối phù hợp.
10. **Chốt mô hình:** fit lại trên toàn bộ development data với quy trình đã chọn.
11. **Test cuối:** đánh giá trên test chưa sampling một lần.
12. **Ghi nhận:** ratio, seed, counts, metric, phiên bản dữ liệu và lý do chọn.

### 13.1. Ma trận thí nghiệm gợi ý

| Experiment | Sampling | Mục đích |
| --- | --- | --- |
| Baseline | Không | Mốc so sánh |
| RUS-25 | $\alpha_{us}=0,25$ | Giảm majority vừa phải |
| RUS-50 | $\alpha_{us}=0,5$ | Giảm mạnh hơn |
| RUS-100 | $\alpha_{us}=1$ | Cân bằng lớp |
| RUS-repeat | Một ratio, nhiều seed | Đo độ nhạy theo tập con |
| Class-weight | Không sampling, có weight | Đối chứng giữ toàn bộ dữ liệu |

Các tỷ lệ chỉ là ví dụ. Nếu lớp thiểu số quá nhỏ, hãy cân nhắc số mẫu còn lại mỗi fold và độ bất định của metric.

### 13.2. Tiêu chí quyết định

Chọn undersampling khi:

- Có lợi ích rõ về thời gian/bộ nhớ.
- Metric mục tiêu cải thiện hoặc giữ được trong ngưỡng chấp nhận.
- Không làm suy giảm nghiêm trọng nhóm đa số quan trọng.
- Kết quả ổn định qua seed/split.
- Calibration và threshold đáp ứng yêu cầu vận hành.

Nếu chỉ cải thiện một metric nhưng làm chi phí tổng tăng, hãy xem lại mục tiêu và trade-off thay vì kết luận thành công.

## 14. Thực hành Python: baseline và random undersampling

Ví dụ dùng logistic regression trên dữ liệu phân loại nhị phân mất cân bằng. Ta so sánh:

- Baseline huấn luyện trên toàn bộ train fold.
- Random undersampling với sampling ratio 0,5.

Hai pipeline dùng cùng train/validation folds. Test được tách trước và giữ nguyên tỷ lệ lớp tự nhiên.

~~~python
import numpy as np
from collections import Counter
from sklearn.datasets import make_classification
from sklearn.model_selection import (
    train_test_split,
    StratifiedKFold,
    cross_validate,
)
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    balanced_accuracy_score,
    classification_report,
    confusion_matrix,
)
from sklearn.pipeline import make_pipeline as make_sklearn_pipeline
from imblearn.pipeline import make_pipeline as make_imb_pipeline
from imblearn.under_sampling import RandomUnderSampler

# Tao du lieu gia lap voi lop duong hiem.
X, y = make_classification(
    n_samples=6000,
    n_features=16,
    n_informative=8,
    n_redundant=4,
    weights=[0.98, 0.02],
    class_sep=1.0,
    random_state=42,
)

# Tach test truoc; giu nguyen phan phoi tu nhien.
X_dev, X_test, y_dev, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    stratify=y,
    random_state=7,
)
print("Development class counts:", Counter(y_dev))
print("Test class counts:", Counter(y_test))

# Cung preprocessing va estimator cho ca hai pipeline.
baseline = make_sklearn_pipeline(
    SimpleImputer(strategy="median"),
    StandardScaler(),
    LogisticRegression(max_iter=2000),
)

# Sampler chi duoc fit trong train fold.
# 0.5 nghia la minority / majority sau sampling = 0.5.
rus_model = make_imb_pipeline(
    SimpleImputer(strategy="median"),
    StandardScaler(),
    RandomUnderSampler(
        sampling_strategy=0.5,
        replacement=False,
        random_state=42,
    ),
    LogisticRegression(max_iter=2000),
)

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=11,
)
cv_splits = list(cv.split(X_dev, y_dev))
scoring = {
    "average_precision": "average_precision",
    "recall": "recall",
    "precision": "precision",
    "f1": "f1",
    "balanced_accuracy": "balanced_accuracy",
}

baseline_cv = cross_validate(
    baseline,
    X_dev,
    y_dev,
    cv=cv_splits,
    scoring=scoring,
    return_train_score=True,
)
rus_cv = cross_validate(
    rus_model,
    X_dev,
    y_dev,
    cv=cv_splits,
    scoring=scoring,
    return_train_score=True,
)

for name, result in [
    ("baseline", baseline_cv),
    ("random undersampling", rus_cv),
]:
    print("\n", name)
    for metric in scoring:
        values = result[f"test_{metric}"]
        print(
            metric,
            "mean=", values.mean(),
            "std=", values.std(ddof=1),
        )

# Fit lai tren toan bo development data.
baseline.fit(X_dev, y_dev)
rus_model.fit(X_dev, y_dev)

# Danh gia tren test nguyen trang, khong sampling.
for name, model in [
    ("baseline", baseline),
    ("random undersampling", rus_model),
]:
    prediction = model.predict(X_test)
    probability = model.predict_proba(X_test)[:, 1]
    print("\n", name)
    print("Average precision:",
          average_precision_score(y_test, probability))
    print("Balanced accuracy:",
          balanced_accuracy_score(y_test, prediction))
    print("Confusion matrix:\n",
          confusion_matrix(y_test, prediction))
    print(classification_report(y_test, prediction))
~~~

### 14.1. Đọc kết quả

- Development/test được tách trước khi sampler được fit.
- StratifiedKFold giữ tỷ lệ lớp gần nhau giữa các validation folds.
- Imputer và scaler nằm trong pipeline, được fit lại trên từng train fold.
- RandomUnderSampler chỉ thay đổi phần train của mỗi fold.
- Validation và test không bị undersample, do đó metric phản ánh phân phối tự nhiên trong ví dụ.
- Average precision đo chất lượng xếp hạng lớp dương; recall/precision và confusion matrix cho thấy trade-off tại threshold mặc định.

Không kết luận chỉ từ một metric. Nếu recall tăng nhưng false positive tăng mạnh, cần tính chi phí và chọn threshold trên validation theo mục tiêu.

### 14.2. Thử nhiều sampling ratio

Có thể tạo một pipeline cho từng ratio, giữ nguyên CV folds và so sánh:

~~~python
ratios = [0.25, 0.5, 1.0]
ratio_results = {}

for ratio in ratios:
    candidate = make_imb_pipeline(
        SimpleImputer(strategy="median"),
        StandardScaler(),
        RandomUnderSampler(
            sampling_strategy=ratio,
            random_state=42,
        ),
        LogisticRegression(max_iter=2000),
    )
    result = cross_validate(
        candidate,
        X_dev,
        y_dev,
        cv=cv_splits,
        scoring={
            "average_precision": "average_precision",
            "recall": "recall",
            "precision": "precision",
        },
    )
    ratio_results[ratio] = {
        metric: result[f"test_{metric}"].mean()
        for metric in [
            "average_precision",
            "recall",
            "precision",
        ]
    }

for ratio, scores in ratio_results.items():
    print("ratio:", ratio, "scores:", scores)
~~~

Tỷ lệ tốt nhất phải được chọn theo metric và constraint đã định trước. Sau khi chọn ratio, fit lại trên toàn bộ development data rồi đánh giá test độc lập.

### 14.3. Lưu ý với ví dụ

- sampling_strategy dạng float ở imbalanced-learn dùng cho binary classification và biểu diễn tỷ lệ minority/majority sau sampling.
- Với multiclass, dùng strategy được thư viện hỗ trợ như dictionary và kiểm tra số lượng từng lớp.
- Dữ liệu giả lập chỉ minh họa cú pháp, không đại diện mọi kiểu imbalance trong thực tế.
- Nếu dữ liệu có group/time dependency, thay StratifiedKFold bằng splitter phù hợp; sampler vẫn phải nằm trong pipeline.
- Ví dụ không hiệu chỉnh calibration hoặc threshold; hai bước này cần validation tự nhiên riêng khi xác suất/chi phí là yêu cầu triển khai.

## 15. Định lượng nguy cơ mất nhóm con hiếm

Random undersampling giữ mỗi mẫu majority với cùng xác suất nếu lấy mẫu đồng đều không hoàn lại. Ta có thể ước lượng số mẫu kỳ vọng của một nhóm con và nguy cơ nhóm đó biến mất.

### 15.1. Số mẫu kỳ vọng được giữ

Gọi:

- $N$ là tổng số mẫu majority.
- $m$ là số mẫu majority được giữ.
- $n_g$ là số mẫu thuộc nhóm con $g$ trong majority.

Số mẫu kỳ vọng được giữ từ nhóm $g$:

$$
E[n_{g,\mathrm{kept}}]=m\frac{n_g}{N}.
$$

Nếu giữ tỷ lệ $q=m/N$, kỳ vọng bằng $qn_g$.

### 15.2. Xác suất không giữ được mẫu nào của nhóm

Với lấy mẫu không hoàn lại, xác suất nhóm con không có mẫu nào được chọn:

$$
P(n_{g,\mathrm{kept}}=0)=
\frac{\binom{N-n_g}{m}}{\binom{N}{m}},
$$

miễn là $m\le N-n_g$. Khi N lớn và tỷ lệ giữ $q$ không quá lớn, có thể xấp xỉ:

$$
P(n_{g,\mathrm{kept}}=0)\approx(1-q)^{n_g}.
$$

Ví dụ giữ 10% lớp majority:

- Nhóm có 20 mẫu: xác suất không giữ mẫu nào xấp xỉ $0,9^{20}\approx12,2\%$.
- Nhóm có 5 mẫu: xác suất không giữ mẫu nào xấp xỉ $0,9^5\approx59,0\%$.

Nhóm rất hiếm có thể biến mất hoàn toàn dù lấy mẫu đồng đều. Đây là lý do cần kiểm tra số lượng theo strata, không chỉ tỷ lệ lớp tổng.

### 15.3. Dùng xác suất để đặt quota

Nếu một nhóm con quan trọng cần tối thiểu $r$ mẫu sau sampling, có thể đặt quota theo nhóm thay vì chỉ lấy ngẫu nhiên toàn cục. Khi đó phải ghi rõ sampling không còn đồng đều trên toàn bộ majority và kiểm tra xem việc lấy mẫu có tạo thay đổi phân phối cần hiệu chỉnh hay không.

### 15.4. Theo dõi độ bao phủ

Sau sampling, tính:

- Số mẫu mỗi nhóm.
- Tỷ lệ nhóm còn ít hơn ngưỡng tối thiểu.
- Số nhóm bị mất hoàn toàn.
- Phân phối feature quan trọng trước/sau.
- Metric theo nhóm trên validation tự nhiên.

Không chỉ kiểm tra tổng số hàng còn lại; cần xác minh dữ liệu còn đại diện cho các điều kiện mô hình sẽ gặp.

## 16. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Cân bằng 1:1 theo mặc định | Loại bỏ quá nhiều thông tin majority. | Thử nhiều ratio và so sánh baseline. |
| Undersample trước khi chia train/test | Test không còn phân phối tự nhiên, có nguy cơ leakage. | Chia trước, sampling chỉ trong train. |
| Undersample validation/test | Precision, PR-AUC và calibration không phản ánh production. | Giữ validation/test nguyên trạng hoặc hiệu chỉnh thiết kế lấy mẫu. |
| Lấy mẫu một lần rồi kết luận | Kết quả phụ thuộc seed và tập con được giữ. | Lặp seed hoặc dùng ensemble khi cần. |
| Chỉ xem tỷ lệ lớp tổng | Nhóm con majority hiếm có thể biến mất. | Kiểm tra strata và quota quan trọng. |
| Xem mọi mẫu majority là dư thừa | Mất outlier hợp lệ và trường hợp gần decision boundary. | Phân tích đa dạng và lỗi theo nhóm. |
| Dùng random row split khi có group | Cùng thực thể có thể xuất hiện ở train và validation. | Tách group trước khi sampling. |
| Dùng sampler ngoài CV pipeline | Validation fold có thể ảnh hưởng tập train đã sampling. | Dùng imbalanced-learn Pipeline. |
| Đánh giá chỉ bằng accuracy | Bỏ sót lớp hiếm có thể không bị phát hiện. | Báo recall, precision, F1, PR-AUC và confusion matrix. |
| Chọn ratio theo test | Test bị dùng để tuning. | Chọn trên validation, test sau khi khóa. |
| Tin xác suất sau sampling là xác suất production | Prior lớp đã thay đổi, calibration có thể lệch. | Calibrate trên validation tự nhiên hoặc hiệu chỉnh prior khi đủ giả định. |
| Bỏ qua chi phí false positive | Recall cao có thể tạo quá nhiều cảnh báo nhầm. | Tính expected cost và constraint nghiệp vụ. |
| Undersample mọi lớp trong multiclass theo cùng tỷ lệ mà không kiểm tra | Một lớp quan trọng có thể còn quá ít mẫu. | Chọn số lượng từng lớp có chủ đích và báo per-class metrics. |
| Dùng repeated undersampling nhưng không ghi seed | Khó tái lập và giải thích kết quả. | Lưu seed, số mẫu và danh sách mẫu nếu cần audit. |
| So sánh RUS và baseline bằng split khác nhau | Chênh lệch do cách chia lẫn với phương pháp. | Dùng cùng folds và test holdout. |

## 17. Bài tập tự luyện

### Bài 1 — Tính sampling ratio

Một tập train có 800 mẫu thiểu số và 7.200 mẫu đa số. Chọn $\alpha_{us}=0,5$.

a. Cần giữ bao nhiêu mẫu đa số?

b. Tập train sau sampling có tổng cộng bao nhiêu mẫu?

c. Bao nhiêu mẫu đa số bị loại và tỷ lệ phần trăm là bao nhiêu?

### Bài 2 — Chọn ratio theo ngân sách

Một mô hình cần tối đa 5.000 mẫu cho một lần fit. Tập train có 1.000 mẫu minority và 20.000 mẫu majority. Muốn giữ toàn bộ minority.

a. Tối đa có thể giữ bao nhiêu majority?

b. Tính $\alpha_{us}$ tương ứng.

c. Vì sao cần kiểm tra số lượng từng nhóm con trước khi chấp nhận ratio?

### Bài 3 — Xác suất mất nhóm hiếm

Một nhóm con có 10 mẫu trong lớp majority. Tỷ lệ giữ majority là 20%.

a. Số mẫu kỳ vọng được giữ là bao nhiêu?

b. Xấp xỉ xác suất không giữ mẫu nào.

c. Nêu một cách giảm nguy cơ mất nhóm này.

### Bài 4 — Đánh đổi thông tin

Một tập dữ liệu có 100.000 mẫu majority gồm nhiều loại hành vi hợp lệ. Sau undersampling 1:1, mô hình tăng recall lớp hiếm nhưng false positive trên một loại hành vi hợp lệ tăng mạnh.

a. Nguyên nhân nào có thể giải thích?

b. Cần phân tích slice nào?

c. Đề xuất cách điều chỉnh sampling.

### Bài 5 — Leakage

Một nhóm dùng RandomUnderSampler trên toàn bộ dữ liệu rồi mới chia 80/20 train/test.

a. Vì sao cách này sai?

b. Test bị ảnh hưởng thế nào?

c. Sửa quy trình ra sao?

### Bài 6 — Pipeline và cross-validation

Một nhóm đặt StandardScaler ngoài pipeline, sau đó dùng imbalanced-learn Pipeline cho sampler và classifier.

a. Có thể có leakage qua scaler không?

b. Nên sắp xếp pipeline thế nào?

c. Sampler được fit ở fold nào?

### Bài 7 — Đọc metric

Hai mô hình được đánh giá trên cùng test tự nhiên:

- A: recall = 0,70; precision = 0,80.
- B: recall = 0,90; precision = 0,45.

a. Mô hình nào phát hiện được nhiều ca dương tính hơn?

b. Mô hình nào tạo tỷ lệ cảnh báo đúng cao hơn?

c. Cần biết thêm gì để chọn?

### Bài 8 — Calibration và prior

Tỷ lệ dương tính production là 2%, trong khi sau undersampling tỷ lệ dương tính train là 50%.

a. Vì sao xác suất mô hình có thể cao hơn prior production?

b. Nêu giả định cần có để hiệu chỉnh prior bằng log-odds.

c. Validation nên giữ phân phối nào?

### Bài 9 — Thiết kế thí nghiệm

Một hệ thống phát hiện lỗi máy có 0,5% lỗi và hàng triệu bản ghi bình thường. Mục tiêu là giảm thời gian huấn luyện nhưng không bỏ sót nhóm lỗi quan trọng.

a. Đề xuất baseline và ít nhất ba ratio.

b. Đề xuất cách giữ đại diện theo thiết bị/nhiệt độ.

c. Chọn metric chính và metric phụ.

d. Mô tả cách split, sampling, validation và test.

### Gợi ý tự đối chiếu

1. (a) $800/0,5=1.600$. (b) 2.400 mẫu. (c) Loại $7.200-1.600=5.600$ mẫu, tương đương 77,8%.
2. (a) $5.000-1.000=4.000$. (b) $\alpha_{us}=1.000/4.000=0,25$. (c) Một nhóm con hiếm có thể biến mất hoặc còn quá ít mẫu.
3. (a) $10\cdot0,2=2$. (b) $0,8^{10}\approx10,7\%$. (c) Phân tầng/đặt quota tối thiểu theo nhóm hoặc dùng ensemble nhiều tập con.
4. (a) Mẫu majority thuộc loại hành vi đó có thể bị loại, khiến mô hình không học đủ phạm vi hợp lệ. (b) Slice theo hành vi, thiết bị, thời gian và feature gần decision boundary. (c) Tăng ratio, quota theo strata hoặc dùng class weighting/ensemble.
5. (a) Sampling đã thay đổi toàn bộ phân phối trước split. (b) Test không còn đại diện tỷ lệ production và có thể làm sai metric/threshold. (c) Chia trước; sampler chỉ trong train fold bằng pipeline.
6. (a) Có, scaler fit ngoài CV có thể dùng thống kê validation. (b) Đặt imputer/scaler/sampler/classifier trong một imbalanced-learn Pipeline. (c) Sampler chỉ fit trên train fold của mỗi lần CV.
7. (a) B có recall cao hơn. (b) A có precision cao hơn. (c) Chi phí FN/FP, số ca, ngưỡng, expected cost và năng lực xử lý cảnh báo.
8. (a) Prior trong train đã thay đổi từ 2% lên 50%. (b) Sampling phụ thuộc nhãn nhưng không phụ thuộc feature trong từng lớp, class-conditional distributions ổn định và xác suất sampled được calibrated. (c) Validation giữ tỷ lệ tự nhiên/production.
9. (a) Baseline không sampling, RUS ratio 0,1; 0,25; 0,5 hoặc các mức phù hợp ngân sách. (b) Phân tầng/quotas theo thiết bị và dải nhiệt độ. (c) Recall lỗi hoặc PR-AUC chính; precision, false alarm rate và expected cost phụ. (d) Tách theo thiết bị/thời gian nếu cần, sampling chỉ train fold, validation/test tự nhiên và test mở sau khi chốt.

## 18. Checklist random undersampling

- [ ] Đã xác định nguyên nhân và mức độ mất cân bằng?
- [ ] Đã xác định lớp dương và chi phí false negative/false positive?
- [ ] Đã có baseline không sampling?
- [ ] Sampling ratio được chọn theo thí nghiệm, không theo quy tắc 1:1 mặc định?
- [ ] Đã tính số mẫu majority bị loại và số mẫu còn lại?
- [ ] Đã kiểm tra nhóm con, outlier hợp lệ và mẫu gần decision boundary?
- [ ] Đã xem xác suất nhóm hiếm bị mất sau sampling?
- [ ] Đã so sánh với class weighting hoặc threshold tuning?
- [ ] Sampler nằm trong pipeline và chỉ fit trên train fold?
- [ ] Train/test được chia trước khi sampling?
- [ ] Validation/test giữ phân phối tự nhiên hoặc có trọng số hiệu chỉnh?
- [ ] Splitter phản ánh group/time/domain của bài toán?
- [ ] Đã thử nhiều seed nếu kết quả nhạy với tập con?
- [ ] Đã báo precision, recall, F1/PR-AUC và confusion matrix?
- [ ] Đã xem metric theo nhóm con và chi phí nghiệp vụ?
- [ ] Đã kiểm tra calibration và threshold trên validation phù hợp?
- [ ] Đã lưu ratio, seed, class counts, phiên bản dữ liệu và pipeline?
- [ ] Test cuối chỉ được dùng sau khi khóa quy trình?

## 19. Tổng kết

Random undersampling giảm số mẫu lớp đa số bằng cách chọn ngẫu nhiên một tập con, thường giữ toàn bộ lớp thiểu số. Phương pháp có thể giảm chi phí huấn luyện và giảm mức áp đảo về số lượng, đặc biệt khi majority rất lớn và có nhiều mẫu dư thừa. Sampling ratio xác định số mẫu majority còn lại; tỷ lệ càng thấp thì tập train càng nhỏ nhưng nguy cơ mất thông tin càng cao.

Giới hạn quan trọng là mất độ đa dạng của lớp đa số, nhóm con hiếm, outlier hợp lệ và các mẫu gần decision boundary. Lấy mẫu một lần còn tạo phương sai theo seed. Repeated undersampling hoặc ensemble có thể giảm phụ thuộc vào một tập con nhưng không tạo thông tin mới. Cần kiểm tra độ bao phủ theo strata và định lượng nguy cơ nhóm con biến mất.

Undersampling làm thay đổi prior lớp trong train, vì vậy xác suất dự đoán có thể lệch so với production. Calibration và threshold cần được đánh giá trên validation giữ phân phối tự nhiên. Sampler phải nằm trong pipeline và chỉ được fit trên train fold; validation/test không bị sampling.

**Random undersampling hữu ích khi giảm dữ liệu đa số đem lại lợi ích rõ ràng, nhưng quyết định đúng phải cân bằng tốc độ với lượng thông tin bị loại, độ đại diện của dữ liệu và chi phí lỗi trong môi trường triển khai.**
