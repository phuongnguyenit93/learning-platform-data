# Permutation importance và đánh giá trên dữ liệu ngoài mẫu

## 1. Vì sao cần đánh giá tầm quan trọng của feature ngoài mẫu?

Một mô hình dự đoán khách hàng có rời bỏ dịch vụ hay không đạt ROC-AUC rất cao trên tập huấn luyện. Khi xem các feature quan trọng, nhóm phát hiện mô hình phụ thuộc mạnh vào một cột trạng thái được cập nhật sau khi khách hàng đã rời bỏ. Điểm số cao và feature importance lớn không giúp mô hình dự đoán đúng trong tình huống thực tế, vì thông tin đó chưa tồn tại tại thời điểm ra quyết định.

Để hiểu mô hình dựa vào thông tin nào, ta cần đo mức độ hiệu năng thay đổi khi làm xáo trộn một feature. **Permutation importance (tầm quan trọng bằng hoán vị)** thực hiện việc này bằng cách giữ nguyên mô hình đã huấn luyện, xáo trộn giá trị của một feature trên tập đánh giá, rồi đo mức giảm của metric.

Nếu xáo trộn một feature khiến hiệu năng giảm đáng kể, mô hình đang phụ thuộc vào thông tin trong feature đó trên tập đánh giá. Nếu metric gần như không đổi, mô hình có thể ít dựa vào feature đó, hoặc thông tin của nó đã được feature khác tương quan cung cấp.

Điểm quan trọng của bài học là tính **ngoài mẫu (out-of-sample)**. Feature importance cần được đo trên những quan sát không được dùng để fit mô hình, nhằm phản ánh mức độ mô hình dựa vào feature khi gặp dữ liệu chưa thấy. Nếu dùng tập train, mô hình có thể đã ghi nhớ dữ liệu và tạo ra mức importance không phản ánh khả năng khái quát hóa.

Permutation importance là phương pháp model-agnostic, có thể áp dụng cho nhiều loại estimator và metric. Tuy nhiên, nó đo mức độ phụ thuộc dự đoán của mô hình vào feature trong một phân phối dữ liệu cụ thể; nó không chứng minh feature gây ra outcome, cũng không tự giải thích cơ chế bên trong mô hình.

Trong module **AI_MACHINE_LEARNING**, người học chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy, chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình, phân tích sai số và khả năng khái quát hóa. Bài học này kết nối việc diễn giải mô hình với đánh giá ngoài mẫu, lựa chọn metric, phát hiện feature không hữu ích và nhận diện các giới hạn do tương quan, leakage hoặc phân phối dữ liệu.

Sau bài học, người học có thể:

1. Giải thích permutation importance và nguyên lý hoán vị một feature.
2. Tính importance từ chênh lệch metric trước và sau khi hoán vị.
3. Phân biệt permutation importance với impurity-based importance và hệ số mô hình.
4. Giải thích vì sao importance cần được đo trên dữ liệu ngoài mẫu.
5. Chọn metric phù hợp với bài toán và mục tiêu đánh giá.
6. Diễn giải importance dương, gần 0 hoặc âm.
7. Nhận diện ảnh hưởng của feature tương quan và nhóm feature.
8. Đánh giá độ ổn định bằng nhiều lần hoán vị, nhiều fold hoặc nhiều seed.
9. Triển khai permutation importance bằng scikit-learn trên validation/test đúng cách.
10. Tránh kết luận nhân quả hoặc loại feature chỉ dựa trên một bảng importance.

## 2. Permutation importance là gì?

### 2.1. Ý tưởng

Giả sử mô hình đã được huấn luyện và có metric đánh giá trên tập holdout. Ta làm lần lượt:

1. Tính metric ban đầu trên tập holdout.
2. Chọn một feature.
3. Xáo trộn thứ tự giá trị của feature đó giữa các dòng.
4. Giữ nguyên các feature còn lại và nhãn.
5. Dùng mô hình đã fit để dự đoán lại.
6. Tính lại metric.
7. Lặp lại phép hoán vị nhiều lần.
8. Đo mức giảm metric trung bình.

Khi chỉ một feature bị hoán vị, mối liên hệ giữa feature đó và target bị phá vỡ trong lần đánh giá, trong khi các feature khác vẫn giữ nguyên.

### 2.2. Ví dụ trực quan

Một mô hình dự đoán nguy cơ rời bỏ dùng ba feature:
- Số ngày kể từ lần đăng nhập gần nhất.
- Số lần liên hệ hỗ trợ.
- Nhóm gói dịch vụ.

Nếu hoán vị số ngày kể từ lần đăng nhập gần nhất làm ROC-AUC giảm mạnh, mô hình đang dựa nhiều vào thông tin này. Nếu hoán vị nhóm gói dịch vụ gần như không đổi metric, feature này có thể đóng góp ít thông tin bổ sung cho mô hình trên tập đánh giá hiện tại.

Kết quả không có nghĩa rằng đăng nhập ít gây ra rời bỏ. Có thể cả hai cùng liên quan đến một nguyên nhân khác, hoặc feature chỉ là dấu hiệu dự báo trong phân phối đang xét.

### 2.3. Model-agnostic

Permutation importance chỉ cần:
- Một mô hình có thể dự đoán.
- Một tập dữ liệu đánh giá.
- Một metric có thể tính trên tập đó.
- Cách hoán vị feature.

Vì không phụ thuộc cấu trúc nội bộ, có thể dùng với:
- Logistic Regression.
- Decision Tree và Random Forest.
- Gradient Boosting.
- Support Vector Machine.
- k-Nearest Neighbors.
- Neural Network.
- Pipeline gồm preprocessing và estimator.

Phương pháp cũng có thể dùng cho regression, classification và các bài toán có hàm đánh giá tùy chỉnh.

## 3. Công thức tính permutation importance

### 3.1. Ký hiệu

Gọi:
- f: mô hình đã huấn luyện.
- X: ma trận feature của tập đánh giá.
- y: nhãn hoặc giá trị mục tiêu.
- S(f, X, y): metric đánh giá, quy ước metric càng lớn càng tốt.
- j: feature đang được hoán vị.
- πᵣ: phép hoán vị ngẫu nhiên ở lần lặp r.

Metric ban đầu:

**S₀ = S(f, X, y)**.

Sau khi hoán vị feature j:

**Sⱼ,ᵣ = S(f, Xⱼ,ᵣ, y)**.

Trong đó Xⱼ,ᵣ giống X, ngoại trừ cột j đã được xáo trộn theo πᵣ.

Importance ở lần lặp r:

**Iⱼ,ᵣ = S₀ − Sⱼ,ᵣ**.

Importance trung bình qua R lần hoán vị:

**Iⱼ = (1/R) Σᵣ₌₁ᴿ Iⱼ,ᵣ**.

Độ lệch chuẩn qua các lần hoán vị:

**SDⱼ = std(Iⱼ,₁, Iⱼ,₂, …, Iⱼ,ᴿ)**.

### 3.2. Diễn giải dấu của importance

- **Dương lớn:** hoán vị làm metric giảm; mô hình phụ thuộc đáng kể vào feature.
- **Gần 0:** hoán vị ít thay đổi metric; feature có thể ít hữu ích cho mô hình trong tập đánh giá.
- **Âm:** metric sau hoán vị tốt hơn metric ban đầu; feature có thể gây nhiễu, mô hình có thể overfit vào feature hoặc chênh lệch nằm trong biến động ngẫu nhiên.

Importance âm không tự động chứng minh feature có hại. Cần xem độ lớn, độ biến thiên, kích thước holdout và sự ổn định qua fold/seed.

### 3.3. Khi metric là loss càng nhỏ càng tốt

Một số loss như MAE, MSE hoặc log loss càng nhỏ càng tốt. Có thể định nghĩa importance theo mức tăng loss:

**Iⱼ = L_perm,j − L₀**.

Trong đó:
- L₀ là loss ban đầu.
- L_perm,j là loss sau khi hoán vị feature j.

Với cách định nghĩa này, importance dương vẫn có nghĩa hoán vị làm hiệu năng xấu đi.

Một số thư viện, trong đó có scikit-learn, dùng scorer theo quy ước điểm càng lớn càng tốt. Ví dụ negative mean squared error được trả về dưới dạng số âm để tuân theo quy ước đó. Khi đọc kết quả, cần hiểu chiều của scorer đang dùng.

## 4. Vì sao phải đánh giá ngoài mẫu?

### 4.1. Dữ liệu train không phản ánh đầy đủ khả năng tổng quát hóa

Mô hình đã được tối ưu trên train. Nếu mô hình overfit, nó có thể dựa vào những đặc điểm ngẫu nhiên hoặc nhiễu trong tập này. Hoán vị feature trên train có thể cho importance lớn dù feature không còn hữu ích trên dữ liệu mới.

Đánh giá ngoài mẫu giúp trả lời câu hỏi thực tế hơn: khi mô hình gặp quan sát chưa dùng để fit, việc phá vỡ một feature làm hiệu năng giảm bao nhiêu?

### 4.2. Train, validation và test có vai trò khác nhau

| Tập dữ liệu | Vai trò | Có thể dùng permutation importance? |
| --- | --- | --- |
| Train | Fit preprocessing và model | Có thể chẩn đoán, nhưng không đại diện tốt cho generalization |
| Validation | Chọn model, threshold, feature và phân tích lỗi | Có; phù hợp cho phân tích trong quá trình phát triển |
| Test | Đánh giá cuối cùng sau khi quyết định đã cố định | Có thể báo cáo importance cuối, nhưng không tiếp tục tuning dựa trên kết quả test |

Nếu dùng test để xem importance rồi loại feature, điều chỉnh model hoặc hyperparameter, test đã tham gia quá trình lựa chọn. Khi đó, test không còn là đánh giá cuối độc lập.

Một quy trình an toàn:
1. Chia train/validation/test trước khi huấn luyện.
2. Fit preprocessing và model trên train.
3. Dùng validation để phân tích permutation importance và điều chỉnh mô hình.
4. Cố định pipeline và các quyết định.
5. Fit lại trên train cộng validation nếu protocol cho phép.
6. Dùng test một lần cho đánh giá cuối.

### 4.3. Chọn cách chia dữ liệu phù hợp

- **i.i.d. classification:** stratified split nếu cần giữ tỷ lệ lớp.
- **Group data:** chia theo customer, patient, device hoặc document nếu mục tiêu là group mới.
- **Time series:** chia theo thời gian, dùng rolling-origin hoặc temporal holdout.
- **Spatial data:** giữ vùng địa lý độc lập nếu mục tiêu là dự đoán vùng mới.

Permutation importance chỉ đáng tin với câu hỏi đánh giá mà holdout đại diện. Một split sai có thể khiến cả metric lẫn importance sai lệch.

### 4.4. Out-of-bag không đồng nghĩa với mọi loại holdout

Một số ensemble như Random Forest có thể cung cấp out-of-bag (OOB) score dựa trên những quan sát không được chọn vào bootstrap sample của từng cây. OOB là một ước lượng nội bộ hữu ích, nhưng không luôn tương đương với một test set độc lập:
- Mỗi cây có tập OOB khác nhau.
- Quy trình feature engineering bên ngoài estimator có thể không được đánh giá theo cùng cách.
- OOB không mô phỏng được temporal hoặc group split nếu bootstrap bỏ qua cấu trúc đó.
- OOB có thể không đại diện cho distribution shift production.

Hãy chọn holdout theo mục tiêu tổng quát hóa, không chỉ vì estimator cung cấp OOB score.

## 5. Chọn metric trước khi tính importance

Permutation importance phụ thuộc trực tiếp vào metric. Cùng một feature có thể quan trọng với recall nhưng ít quan trọng với accuracy, hoặc quan trọng với MAE nhưng không quan trọng với một loss khác.

### 5.1. Classification

| Metric | Khi nào hữu ích | Ý nghĩa importance |
| --- | --- | --- |
| Accuracy | Lớp cân bằng và chi phí lỗi tương tự | Mức giảm tỷ lệ dự đoán đúng |
| Balanced accuracy | Lớp mất cân bằng | Mức giảm trung bình recall các lớp |
| F1 | Cần cân bằng precision và recall | Mức giảm F1 tại threshold cụ thể |
| ROC-AUC | Đánh giá ranking trên nhiều threshold | Mức giảm khả năng xếp hạng |
| Average Precision / PR-AUC | Positive class hiếm | Mức giảm chất lượng precision-recall |
| Log loss | Cần xác suất dự đoán tốt | Mức tăng lỗi xác suất theo scorer |
| Brier score | Đánh giá xác suất và calibration | Mức tăng sai số bình phương xác suất |

### 5.2. Regression

Có thể dùng:
- R².
- Negative MAE.
- Negative MSE hoặc negative RMSE.
- Negative median absolute error.
- Một business loss tùy chỉnh.

Với regression, cần chú ý các điểm ngoại lệ có thể chi phối MSE/RMSE. Nếu chi phí lỗi không đối xứng, hãy chọn metric phù hợp với mục tiêu.

### 5.3. Metric theo quyết định

Nếu hệ thống chỉ có thể xử lý 100 cảnh báo mỗi ngày, importance theo accuracy có thể không phản ánh quyết định thật. Có thể dùng scorer dựa trên:
- Recall tại một false positive rate cố định.
- Precision tại top-k cảnh báo.
- Expected cost.
- Tỷ lệ hoàn thành tác vụ.
- Service level hoặc business loss.

Metric phải được định nghĩa trước khi so sánh feature để tránh chọn metric chỉ vì tạo ra bảng importance đẹp.

## 6. Thực hiện phép hoán vị đúng cách

### 6.1. Hoán vị một feature

Với feature j:
- Giữ nguyên nhãn y.
- Giữ nguyên các cột khác.
- Xáo trộn các giá trị trong cột j.
- Dùng mô hình đã fit để dự đoán.
- Tính metric.

Không huấn luyện lại mô hình sau mỗi lần hoán vị. Nếu refit, ta đang đo một quy trình khác: khả năng học lại khi thiếu thông tin, thay vì mức độ mô hình hiện tại phụ thuộc vào feature.

### 6.2. Lặp nhiều lần

Một lần shuffle có thể tình cờ tạo ra mẫu dễ hoặc khó. Lặp R lần giúp giảm ảnh hưởng của một phép hoán vị đơn lẻ.

Các giá trị như 10, 30 hoặc 50 lần thường là điểm khởi đầu thực hành, không phải quy tắc cố định. Cần tăng số lần nếu importance nhỏ, độ biến thiên lớn hoặc quyết định có chi phí cao.

### 6.3. Không nhầm độ lệch chuẩn với confidence interval

Độ lệch chuẩn do thư viện trả về thường mô tả biến động qua các lần shuffle trên cùng holdout và cùng mô hình. Nó không bao gồm đầy đủ bất định do:
- Chọn mẫu holdout.
- Chọn train/validation split.
- Huấn luyện lại mô hình với seed khác.
- Thay đổi theo thời gian hoặc population.

Để đánh giá độ ổn định rộng hơn, có thể tính importance qua nhiều fold, repeated split hoặc bootstrap holdout phù hợp. Báo cáo trung bình và độ phân tán qua các lần đánh giá.

### 6.4. Số lần lặp và chi phí

Nếu có p feature và R lần lặp, phương pháp cần xấp xỉ p×R lần đánh giá lại mô hình trên holdout, ngoài lần tính baseline. Chi phí phụ thuộc kích thước dữ liệu, số feature, tốc độ predict và số scorer.

Có thể:
- Bắt đầu với số repeat vừa phải.
- Chỉ tăng repeat cho feature quan trọng hoặc gần ngưỡng quyết định.
- Dùng n_jobs nếu estimator/scorer hỗ trợ.
- Giảm holdout chỉ khi vẫn giữ được tính đại diện.
- Dùng scorer tính toán nhanh nhưng vẫn phù hợp mục tiêu.

## 7. Diễn giải importance và thứ hạng feature

### 7.1. Importance là mức giảm metric, không phải tỷ lệ đóng góp

Nếu importance của feature A là 0,08 và feature B là 0,04, điều đó không có nghĩa A tạo ra gấp đôi giá trị nhân quả so với B. Nó chỉ cho biết việc hoán vị A làm metric đã chọn giảm trung bình nhiều hơn B trên tập đánh giá cụ thể.

Importance không nhất thiết cộng lại thành 1 hoặc 100%. Không nên chuẩn hóa thành phần trăm đóng góp nếu không nêu rõ phép biến đổi và giới hạn diễn giải.

### 7.2. Importance phụ thuộc mô hình

Hai mô hình khác nhau có thể dựa vào các feature khác nhau:
- Logistic Regression có thể dùng một tổ hợp tuyến tính.
- Tree ensemble có thể khai thác interaction và split phi tuyến.
- k-NN dựa vào khoảng cách trong feature space.
- Neural network có thể học biểu diễn phi tuyến.

Permutation importance giải thích hành vi của mô hình đã fit, không phải tầm quan trọng phổ quát của feature đối với bài toán.

### 7.3. Importance phụ thuộc dữ liệu đánh giá

Một feature có thể quan trọng với nhóm người dùng mới nhưng không quan trọng với nhóm cũ. Importance cũng có thể thay đổi theo:
- Thời gian.
- Khu vực.
- Nguồn dữ liệu.
- Tỷ lệ lớp.
- Phân phối feature.
- Metric và threshold.

Có thể tính importance riêng theo segment nếu mỗi segment có đủ dữ liệu và cách phân tích được xác định trước.

### 7.4. Negative importance

Nếu hoán vị một feature làm metric tăng:
- Feature có thể chứa nhiễu.
- Mô hình có thể overfit vào feature.
- Feature có thể gây tác động bất lợi khi kết hợp với feature khác.
- Kết quả có thể do biến động lấy mẫu hoặc shuffle.

Không nên tự động xóa feature chỉ từ một importance âm. Kiểm tra nhiều fold, nhiều seed, ablation và hiệu năng tổng thể sau khi huấn luyện lại.

## 8. Feature tương quan làm thay đổi importance

### 8.1. Vì sao feature tương quan có thể cùng thay thế nhau?

Giả sử:
- monthly_spend.
- average_order_value.
- total_spend_30d.

Ba feature có thể chứa thông tin gần nhau. Nếu mô hình sử dụng cả ba, hoán vị một feature có thể không làm metric giảm nhiều vì hai feature còn lại vẫn cung cấp tín hiệu tương tự.

Kết quả: mỗi feature riêng lẻ có importance thấp, dù cả nhóm feature rất hữu ích.

### 8.2. Correlation masking

Khi có các feature tương quan mạnh, permutation importance riêng lẻ có thể đánh giá thấp tầm quan trọng của từng feature. Đây là hiện tượng masking: các feature thay thế nhau che lấp mức độ phụ thuộc mà mô hình có vào nhóm thông tin.

### 8.3. Grouped permutation importance

Có thể hoán vị đồng thời một nhóm feature liên quan bằng cùng một hoán vị hàng:
1. Xác định nhóm feature có quan hệ hoặc cùng đại diện một khái niệm.
2. Lấy một permutation index.
3. Hoán vị đồng thời tất cả cột trong nhóm theo cùng index.
4. Đo mức giảm metric.
5. Lặp lại nhiều lần.

Cách này giữ quan hệ nội bộ giữa các cột trong nhóm, nhưng phá mối liên hệ của cả nhóm với target và các feature ngoài nhóm.

Grouped importance trả lời câu hỏi “nhóm thông tin này có ích đến đâu?”; nó không cho biết đóng góp riêng của từng cột trong nhóm.

### 8.4. Conditional permutation

Conditional permutation cố gắng hoán vị một feature trong khi giữ cấu trúc phụ thuộc với các feature khác. Cách này khó triển khai hơn vì cần mô hình hóa phân phối có điều kiện và có thể tạo thêm giả định.

Với dữ liệu tương quan phức tạp, hãy nêu rõ phương pháp sử dụng và không xem kết quả như một phép đo tuyệt đối.

### 8.5. Tương quan không chỉ là hệ số Pearson

Feature có thể phụ thuộc phi tuyến hoặc theo nhóm dù Pearson correlation thấp. Nên kết hợp:
- Domain knowledge.
- Correlation matrix.
- Mutual information hoặc association measures.
- Phân tích feature lineage.
- Grouped permutation.

## 9. Permutation importance có thể tạo dữ liệu không thực tế

### 9.1. Phá vỡ cấu trúc joint distribution

Khi hoán vị một feature độc lập, có thể tạo ra dòng dữ liệu không xuất hiện trong thực tế. Ví dụ:
- Tuổi 12 nhưng số năm làm việc 20.
- Ngày thanh toán trước ngày tạo tài khoản.
- Nhiệt độ ngoài trời không phù hợp với mùa và địa điểm.
- Một mã sản phẩm đi cùng category không hợp lệ.

Mô hình có thể phản ứng mạnh với những tổ hợp bất khả thi. Importance khi đó phản ánh cả việc phá vỡ cấu trúc dữ liệu, không chỉ thông tin riêng của feature.

### 9.2. Cách giảm vấn đề

- Hoán vị trong các nhóm có điều kiện phù hợp.
- Hoán vị các feature liên quan theo nhóm.
- Dùng conditional permutation khi có cơ sở.
- Giới hạn phân tích ở các feature có cách diễn giải hợp lệ.
- Kiểm tra các dòng sau hoán vị có còn hợp lệ về nghiệp vụ không.

### 9.3. Feature categorical

Với feature categorical, hoán vị toàn bộ giá trị category giữa các dòng vẫn giữ các giá trị hợp lệ và tần suất biên, nhưng có thể phá quan hệ với group/time hoặc các cột phụ thuộc.

Nếu feature đã one-hot encode:
- Tốt nhất permute cột categorical gốc qua Pipeline nếu pipeline nhận dữ liệu gốc.
- Nếu chỉ có ma trận one-hot, hoán vị đồng thời toàn bộ dummy columns thuộc cùng biến.
- Không hoán vị từng dummy độc lập vì có thể tạo hàng có nhiều category cùng bật hoặc tất cả đều tắt ngoài quy tắc mã hóa.

## 10. Dữ liệu nhóm và chuỗi thời gian

### 10.1. Group data

Nếu feature là thuộc tính cấp khách hàng và mỗi khách hàng có nhiều dòng, hoán vị từng dòng có thể gán thuộc tính của khách hàng A cho một số giao dịch của khách hàng B, tạo dữ liệu không hợp lệ.

Có thể:
- Hoán vị giá trị ở cấp group.
- Dùng cùng permutation cho mọi dòng thuộc một group.
- Đánh giá trên group holdout nếu mục tiêu là nhóm mới.
- Báo rõ importance là theo row hay group.

### 10.2. Time series

Hoán vị ngẫu nhiên toàn bộ chuỗi có thể phá:
- Autocorrelation.
- Seasonality.
- Trend.
- Quan hệ giữa lag features.
- Cấu trúc theo forecast origin.

Các lựa chọn thay thế:
- Block permutation.
- Hoán vị trong cùng mùa hoặc cùng khung thời gian.
- Dịch chuyển chuỗi theo block nếu phù hợp.
- Nhóm các lag features và hoán vị đồng thời.
- Đánh giá riêng trên các temporal holdout.

Không có một cách hoán vị thời gian phù hợp cho mọi bài toán. Cần giữ các ràng buộc của quá trình sinh dữ liệu và câu hỏi triển khai.

### 10.3. Spatial và graph data

Với dữ liệu không gian, hoán vị tọa độ ngẫu nhiên có thể tạo điểm không hợp lệ hoặc phá cấu trúc vùng. Với graph, hoán vị node feature có thể làm mất quan hệ giữa node và topology.

Cần xác định mô hình được phép biết thông tin nào ở inference, rồi thiết kế permutation theo đơn vị và cấu trúc tương ứng.

## 11. So sánh với các phương pháp feature importance khác

| Phương pháp | Cách đo | Điểm mạnh | Giới hạn |
| --- | --- | --- | --- |
| Permutation importance | Mức giảm metric khi hoán vị feature | Model-agnostic, gắn với metric | Nhạy với tương quan và holdout |
| Impurity-based importance | Tổng mức giảm impurity trong cây | Nhanh, có sẵn ở tree models | Có thể thiên lệch về feature nhiều giá trị hoặc liên tục |
| Linear coefficients | Hệ số trong mô hình tuyến tính | Dễ đọc với mô hình đơn giản | Phụ thuộc scale, encoding và collinearity |
| SHAP | Phân bổ prediction theo feature | Có giải thích local/global theo framework | Tốn chi phí, phụ thuộc background và giả định |
| PDP/ICE | Thay đổi prediction theo feature | Thể hiện quan hệ mô hình học được | Có thể tạo tổ hợp không thực tế khi feature tương quan |

Các phương pháp trả lời câu hỏi khác nhau. Không nên kỳ vọng mọi phương pháp cho cùng thứ hạng.

### 11.1. Permutation và impurity-based importance

Tree impurity importance cộng mức giảm impurity tại các split có dùng feature. Nó nhanh nhưng có thể ưu tiên feature liên tục hoặc nhiều category vì có nhiều cơ hội tạo split.

Permutation importance đánh giá mức giảm metric trên dữ liệu đánh giá. Nó ít phụ thuộc vào cơ chế split nội bộ, nhưng vẫn chịu ảnh hưởng của feature correlation, distribution và metric.

### 11.2. Permutation và hệ số tuyến tính

Hệ số lớn không tự động đồng nghĩa importance lớn:
- Feature có scale khác nhau.
- Hệ số có thể đổi khi chuẩn hóa.
- Collinearity làm hệ số không ổn định.
- Tác động của feature phụ thuộc các feature khác.

Permutation importance đo ảnh hưởng lên metric của mô hình đã fit; hệ số mô tả tham số của một dạng mô hình cụ thể.

### 11.3. Kết hợp nhiều phương pháp

Một quy trình diễn giải có thể:
1. Dùng domain knowledge để kiểm tra feature hợp lệ.
2. Xem hệ số hoặc tree importance để hiểu cấu trúc mô hình.
3. Dùng permutation importance trên holdout để đo phụ thuộc theo metric.
4. Dùng SHAP hoặc PDP/ICE để nghiên cứu prediction patterns.
5. Kiểm tra ổn định theo fold và segment.

Sự đồng thuận giữa nhiều phương pháp là bằng chứng hỗ trợ, nhưng không biến importance thành quan hệ nhân quả.

## 12. Python: permutation importance trên validation với scikit-learn

Ví dụ sử dụng dữ liệu phân loại mất cân bằng được tạo bằng scikit-learn. Pipeline gồm StandardScaler và LogisticRegression. Mô hình được fit trên train; permutation importance được tính trên validation chưa dùng để fit. Test được giữ riêng cho đánh giá cuối.

~~~python
import numpy as np
import pandas as pd

from sklearn.base import clone
from sklearn.datasets import make_classification
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


# 1. Tạo dữ liệu minh họa có feature informative, redundant và noise.
X_array, y = make_classification(
    n_samples=5000,
    n_features=12,
    n_informative=5,
    n_redundant=3,
    n_repeated=0,
    n_clusters_per_class=2,
    weights=[0.9, 0.1],
    class_sep=1.0,
    shuffle=False,
    random_state=42,
)

feature_names = [f"feature_{i}" for i in range(X_array.shape[1])]
X = pd.DataFrame(X_array, columns=feature_names)

# 2. Chia test trước, rồi chia validation từ phần development.
X_train_valid, X_test, y_train_valid, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    stratify=y,
    random_state=42,
)

X_train, X_valid, y_train, y_valid = train_test_split(
    X_train_valid,
    y_train_valid,
    test_size=0.25,
    stratify=y_train_valid,
    random_state=43,
)

# 3. Fit pipeline chỉ trên training data.
model = Pipeline([
    ("scaler", StandardScaler()),
    ("classifier", LogisticRegression(max_iter=2000)),
])

model.fit(X_train, y_train)

valid_auc = roc_auc_score(
    y_valid,
    model.predict_proba(X_valid)[:, 1],
)
print("Validation ROC-AUC:", valid_auc)

# 4. Hoán vị feature trên validation.
result = permutation_importance(
    estimator=model,
    X=X_valid,
    y=y_valid,
    scoring="roc_auc",
    n_repeats=30,
    random_state=42,
    n_jobs=-1,
)

importance_table = pd.DataFrame({
    "feature": X_valid.columns,
    "importance_mean": result.importances_mean,
    "importance_std": result.importances_std,
}).sort_values(
    "importance_mean",
    ascending=False,
)

print(importance_table.to_string(index=False))

# 5. Sau khi mọi quyết định đã cố định, fit lại trên train + validation.
final_model = clone(model)
final_model.fit(X_train_valid, y_train_valid)

# 6. Đánh giá test cuối một lần.
test_probability = final_model.predict_proba(X_test)[:, 1]
print("Final test ROC-AUC:", roc_auc_score(y_test, test_probability))
~~~

### 12.1. Đọc kết quả

- importance_mean là mức giảm ROC-AUC trung bình qua các lần hoán vị.
- importance_std là độ lệch chuẩn giữa các lần shuffle trên cùng validation set.
- Feature có mean lớn thường quan trọng hơn đối với ROC-AUC của mô hình trên validation.
- Feature có mean gần 0 có thể ít đóng góp hoặc được feature tương quan thay thế.
- Feature có mean âm cần được kiểm tra thêm; không tự động loại.
- Vì shuffle=False, ví dụ tạo feature informative ở đầu, redundant tiếp theo và noise ở cuối. Đây là cấu trúc của dữ liệu tổng hợp, không phải quy luật chung cho dataset thực.

### 12.2. Vai trò của test

Ví dụ không dùng test để tính importance trong giai đoạn phát triển. Nếu dùng validation importance để loại feature hoặc điều chỉnh model, hãy hoàn tất các quyết định đó trước khi đánh giá test.

Nếu muốn báo permutation importance cuối cùng trên test:
1. Cố định mô hình và toàn bộ lựa chọn.
2. Tính final test metric.
3. Tính permutation importance trên test như một phân tích báo cáo.
4. Không tiếp tục sửa mô hình dựa trên kết quả test đó nếu vẫn muốn giữ test làm ước lượng độc lập.

## 13. Python: permutation importance qua nhiều fold

Importance trên một holdout có thể phụ thuộc cách chia dữ liệu. Với dữ liệu i.i.d., có thể tính importance trên từng validation fold để xem thứ hạng có ổn định không.

~~~python
import numpy as np
import pandas as pd

from sklearn.base import clone
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

base_model = Pipeline([
    ("scaler", StandardScaler()),
    ("classifier", LogisticRegression(max_iter=2000)),
])

fold_importances = []

for fold_id, (train_idx, valid_idx) in enumerate(
    cv.split(X_train_valid, y_train_valid),
    start=1,
):
    X_fold_train = X_train_valid.iloc[train_idx]
    X_fold_valid = X_train_valid.iloc[valid_idx]
    y_fold_train = y_train_valid.iloc[train_idx]
    y_fold_valid = y_train_valid.iloc[valid_idx]

    fold_model = clone(base_model)
    fold_model.fit(X_fold_train, y_fold_train)

    fold_result = permutation_importance(
        fold_model,
        X_fold_valid,
        y_fold_valid,
        scoring="roc_auc",
        n_repeats=20,
        random_state=fold_id,
        n_jobs=-1,
    )

    fold_importances.append(fold_result.importances_mean)

importance_matrix = np.vstack(fold_importances)

summary = pd.DataFrame({
    "feature": X_train_valid.columns,
    "mean_across_folds": importance_matrix.mean(axis=0),
    "std_across_folds": importance_matrix.std(axis=0, ddof=1),
}).sort_values(
    "mean_across_folds",
    ascending=False,
)

print(summary.to_string(index=False))
~~~

### 13.1. Diễn giải

- Mỗi fold có một mô hình được fit riêng trên phần train của fold.
- Importance được đo trên phần validation chưa dùng để fit mô hình fold đó.
- mean_across_folds cho biết mức giảm metric trung bình qua các fold.
- std_across_folds phản ánh độ biến thiên giữa các fold, bao gồm khác biệt về mẫu và mô hình được fit.
- Đây là ví dụ cho i.i.d. classification. Với group/time data, thay StratifiedKFold bằng splitter phù hợp.
- Nếu dùng kết quả CV để chọn feature, cần đánh giá hiệu năng cuối trên test độc lập hoặc dùng nested CV.

## 14. Đánh giá độ ổn định và bất định

### 14.1. Ba nguồn biến động

Permutation importance có thể thay đổi do:
1. **Shuffle variability:** mỗi lần hoán vị tạo một thứ tự khác nhau.
2. **Sample variability:** holdout khác có thể chứa nhóm và trường hợp khác.
3. **Model variability:** seed hoặc fold khác tạo mô hình khác.

Chỉ tăng n_repeats xử lý chủ yếu nguồn biến động thứ nhất. Muốn đánh giá hai nguồn còn lại, cần repeated holdout, cross-validation hoặc bootstrap phù hợp.

### 14.2. Báo cáo thứ hạng và độ phân tán

Nên báo:
- Mean importance.
- Standard deviation.
- Số lần hoán vị.
- Metric/scorer.
- Kích thước và cách tạo holdout.
- Split strategy.
- Mức ổn định thứ hạng qua fold/seed.

Tránh chỉ đưa một bảng xếp hạng mà không có thông tin về độ biến thiên.

### 14.3. Feature gần ngưỡng 0

Nếu importance của hai feature rất gần nhau và độ lệch chuẩn lớn, không nên kết luận feature A quan trọng hơn feature B. Có thể báo chúng có mức importance không phân biệt rõ trong protocol hiện tại.

### 14.4. Sample size nhỏ

Với holdout nhỏ:
- Metric có thể thay đổi mạnh khi hoán vị.
- Lớp hiếm có ít mẫu.
- Một vài quan sát có ảnh hưởng lớn.
- Importance có thể âm/dương không ổn định.

Có thể dùng repeated stratified CV, tăng dữ liệu đánh giá hoặc báo rõ bất định. Không dùng test nhiều lần để thử đi thử lại đến khi có bảng mong muốn.

## 15. Dùng permutation importance để chọn feature

### 15.1. Không loại feature theo một ngưỡng tùy ý

Importance thấp có thể do:
- Feature thực sự ít hữu ích.
- Feature tương quan được feature khác thay thế.
- Metric không phản ánh giá trị của feature.
- Holdout không chứa tình huống feature phát huy tác dụng.
- Mô hình chưa học cách dùng feature.
- Importance ước lượng có nhiễu.

Không nên loại mọi feature có importance dưới 0,01 mà không xét ngữ cảnh.

### 15.2. Quy trình chọn feature

1. Fit baseline với pipeline đầy đủ trên train.
2. Tính permutation importance trên validation.
3. Xem nhóm feature tương quan và feature lineage.
4. Đề xuất một nhóm feature để loại hoặc giữ.
5. Huấn luyện lại mô hình với pipeline mới.
6. So sánh metric trên cùng protocol validation/CV.
7. Chỉ chốt quyết định sau khi xem performance, stability và complexity.
8. Đánh giá test cuối sau khi lựa chọn đã cố định.

### 15.3. Importance không thay thế ablation

Permutation importance phá mối liên hệ của feature với target nhưng không huấn luyện lại mô hình. Ablation loại feature khỏi đầu vào rồi fit lại mô hình, cho biết mô hình có thể học lại khi không còn feature đó hay không.

Hai phương pháp trả lời câu hỏi khác nhau:
- Permutation: mô hình hiện tại đang phụ thuộc vào feature đến mức nào?
- Ablation: nếu không có feature, một mô hình được huấn luyện lại có thể đạt hiệu năng ra sao?

Khi feature tương quan, ablation có thể cho thấy mô hình thay thế được feature bị loại bằng feature khác.

## 16. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Tính importance trên train rồi coi là generalization | Importance phản ánh mức fit/ghi nhớ train | Dùng validation hoặc holdout ngoài mẫu |
| Dùng test để chọn feature | Test bị biến thành validation | Dùng validation/CV cho lựa chọn, giữ test cuối |
| Không cố định metric | Importance khó so sánh và diễn giải | Chọn scorer gắn với mục tiêu trước |
| Chỉ hoán vị một lần | Kết quả phụ thuộc một shuffle | Lặp nhiều lần và báo độ phân tán |
| Xem SD qua shuffle là CI tổng thể | Đánh giá thấp sample/model uncertainty | Đánh giá thêm qua folds/seeds |
| Kết luận importance là nhân quả | Nhầm dự báo với tác động | Nêu rõ đây là mức phụ thuộc của model |
| Bỏ qua feature tương quan | Importance từng feature có thể thấp giả tạo | Grouped/conditional permutation |
| Hoán vị tạo tổ hợp bất khả thi | Đánh giá ngoài phân phối dữ liệu thực | Hoán vị có điều kiện hoặc theo nhóm |
| Hoán vị từng dummy độc lập | Tạo mã one-hot không hợp lệ | Hoán vị nhóm dummy hoặc cột gốc |
| Shuffle ngẫu nhiên time series | Phá cấu trúc chuỗi | Block/time-aware permutation |
| Chỉ xem thứ hạng | Bỏ qua độ lớn và độ ổn định | Báo mean, std và protocol |
| Loại feature ngay khi importance âm | Có thể loại nhầm do noise/correlation | Kiểm tra nhiều fold, ablation và metric |
| So sánh importance giữa các model như đại lượng tuyệt đối | Model/metric khác nhau có cách dùng feature khác nhau | So sánh trong cùng protocol và nêu điều kiện |
| Bỏ qua segment | Importance trung bình che giấu nhóm quan trọng | Phân tích theo segment đủ dữ liệu |

## 17. Checklist trước khi báo cáo permutation importance

- [ ] Xác định rõ mô hình, phiên bản và tập dữ liệu đánh giá.
- [ ] Holdout không được dùng để fit mô hình hoặc preprocessing.
- [ ] Split strategy phù hợp với i.i.d., group, time hoặc spatial data.
- [ ] Feature có sẵn tại prediction time và đã qua leakage audit.
- [ ] Metric được chọn trước và phù hợp với quyết định.
- [ ] Có baseline score trước khi hoán vị.
- [ ] Có nhiều lần hoán vị và ghi n_repeats/random seed.
- [ ] Báo mean và độ biến thiên, không chỉ thứ hạng.
- [ ] Đã xem feature tương quan và khả năng grouped permutation.
- [ ] Đã kiểm tra các giá trị sau hoán vị có hợp lệ về nghiệp vụ.
- [ ] Đã phân biệt importance âm với bằng chứng feature gây hại.
- [ ] Không diễn giải importance như quan hệ nhân quả.
- [ ] Nếu chọn feature, dùng validation/CV và giữ test độc lập.
- [ ] Đã kiểm tra độ ổn định qua fold, seed hoặc segment.
- [ ] Ghi rõ scorer, sample size, split và giới hạn diễn giải.

## 18. Bài tập tự luyện

### Bài 1 — Tính permutation importance

Một mô hình có ROC-AUC ban đầu là 0,91. Sau khi hoán vị feature A trong ba lần, ROC-AUC lần lượt là 0,84; 0,86; 0,85.

1. Tính importance từng lần.
2. Tính importance trung bình.
3. Diễn giải ý nghĩa của kết quả.
4. Kết quả có chứng minh feature A gây ra target không?

### Bài 2 — Metric càng nhỏ càng tốt

Một mô hình regression có MAE ban đầu 12,5. Sau khi hoán vị feature B, MAE tăng lên 15,0.

1. Tính loss-based permutation importance.
2. Vì sao kết quả dương cho thấy feature B hữu ích?
3. Nếu MAE giảm sau hoán vị, cần xem xét điều gì?

### Bài 3 — Out-of-sample

Nhóm nghiên cứu tính permutation importance trên training set và thấy feature C đứng đầu. Trên validation, importance của C gần 0.

1. Nêu hai lý do có thể.
2. Vì sao train importance có thể lạc quan?
3. Cần kiểm tra điều gì trước khi loại feature C?
4. Test nên được dùng ở bước nào?

### Bài 4 — Feature tương quan

Ba feature thu nhập tháng, tổng chi tiêu 30 ngày và giá trị đơn hàng trung bình có tương quan cao. Permutation importance từng feature đều thấp.

1. Vì sao điều này có thể xảy ra?
2. Grouped permutation thực hiện thế nào?
3. Kết quả grouped permutation trả lời câu hỏi gì?
4. Vì sao không thể phân bổ importance nhóm thành đóng góp nhân quả cho từng feature?

### Bài 5 — Dữ liệu thời gian

Một mô hình dự báo nhu cầu theo ngày dùng lag-1, lag-7 và rolling mean 7 ngày. Nhóm hoán vị ngẫu nhiên từng cột trên toàn bộ test period.

1. Phép hoán vị có thể phá vỡ cấu trúc nào?
2. Vì sao importance có thể phản ánh tổ hợp không thực tế?
3. Nêu hai cách hoán vị thay thế.
4. Cách chia train/test nên được thiết kế thế nào?

### Bài 6 — Importance âm

Feature D có permutation importance trung bình -0,003 với độ lệch chuẩn 0,006.

1. Có thể kết luận feature D gây hại không?
2. Vì sao độ biến thiên quan trọng?
3. Nêu ba bước kiểm tra tiếp theo.
4. Khi nào nên cân nhắc ablation?

### Bài 7 — Chọn feature và test leakage

Nhóm tính importance trên test, loại 10 feature có importance thấp, huấn luyện lại và tiếp tục tính importance trên cùng test nhiều lần.

1. Vấn đề trong quy trình là gì?
2. Test còn độc lập không?
3. Sửa quy trình thế nào?
4. Nếu dữ liệu ít, nested cross-validation giúp gì?

---

## 19. Đáp án tự đối chiếu

**Bài 1.**

- Lần 1: 0,91−0,84 = **0,07**.
- Lần 2: 0,91−0,86 = **0,05**.
- Lần 3: 0,91−0,85 = **0,06**.
- Mean importance = (0,07+0,05+0,06)/3 = **0,06**.
- Khi phá mối liên hệ của feature A, ROC-AUC giảm trung bình 0,06 trên tập đánh giá. Mô hình phụ thuộc đáng kể vào A theo ROC-AUC.
- Không. Đây là quan hệ dự báo/phụ thuộc của mô hình, không phải bằng chứng nhân quả.

**Bài 2.**

- Loss-based importance = 15,0−12,5 = **2,5**.
- MAE tăng khi hoán vị, nghĩa là dự đoán xấu hơn; mô hình dùng thông tin của B để giảm lỗi.
- Nếu MAE giảm, feature có thể là nhiễu, mô hình overfit vào nó hoặc kết quả nằm trong biến động mẫu/shuffle. Cần lặp lại và kiểm tra trên nhiều fold.

**Bài 3.**

- Mô hình có thể overfit vào C trên train; hoặc C có quan hệ giả/chỉ xuất hiện trong train.
- Mô hình được fit trực tiếp trên train nên có thể ghi nhớ nhiễu và đặc điểm riêng của các mẫu.
- Kiểm tra correlation, feature lineage, leakage, phân phối giữa train và validation, kích thước validation và độ ổn định qua folds.
- Test chỉ dùng sau khi feature selection và mọi quyết định đã cố định.

**Bài 4.**

- Các feature cung cấp thông tin thay thế nhau; khi hoán vị một feature, hai feature còn lại vẫn giữ tín hiệu.
- Dùng cùng một permutation index để hoán vị đồng thời cả ba cột, lặp nhiều lần và đo mức giảm metric.
- Nó đo mức phụ thuộc của mô hình vào nhóm thông tin tài chính đó trên holdout.
- Phép đo là mức suy giảm metric của mô hình, không tách được tác động riêng hoặc quan hệ nhân quả của từng feature.

**Bài 5.**

- Shuffle ngẫu nhiên có thể phá autocorrelation, seasonality, quan hệ lag và sự phụ thuộc giữa các cửa sổ.
- Các dòng sau hoán vị có thể kết hợp lag/rolling values không thể cùng xảy ra trong chuỗi thật.
- Có thể dùng block permutation, hoán vị trong cùng mùa/khung thời gian hoặc hoán vị nhóm lag features theo cùng index.
- Dùng temporal holdout/rolling-origin; train chỉ ở quá khứ và test ở tương lai, có gap/purge nếu cửa sổ hoặc label horizon chồng lấn.

**Bài 6.**

- Chưa thể kết luận D gây hại; mean âm nhỏ hơn độ lệch chuẩn và có thể do biến động.
- SD 0,006 cho thấy kết quả shuffle biến thiên lớn so với mean -0,003.
- Lặp thêm permutation, kiểm tra qua nhiều fold/seed, xem correlation và kiểm tra lỗi/feature lineage.
- Ablation phù hợp khi muốn biết mô hình được huấn luyện lại có thể hoạt động thế nào nếu bỏ D, đặc biệt khi D tương quan với feature khác.

**Bài 7.**

- Nhóm đang dùng test để chọn feature lặp đi lặp lại; kết quả đánh giá bị thích nghi với test.
- Test không còn là holdout độc lập cho ước lượng cuối.
- Dùng validation hoặc inner CV để tính importance và chọn feature; khóa pipeline; đánh giá test một lần cuối.
- Nested CV đặt feature selection/search trong inner folds và đánh giá toàn bộ quy trình trên outer folds, giảm bias do lựa chọn trên cùng dữ liệu.

## 20. Ghi nhớ

- **Permutation importance** đo mức giảm metric khi hoán vị một feature trên tập đánh giá.
- Importance dương lớn cho thấy mô hình phụ thuộc vào feature theo metric và phân phối đang xét.
- Đánh giá ngoài mẫu giúp đo khả năng mô hình sử dụng feature trên dữ liệu chưa dùng để fit.
- Metric, split, population và threshold ảnh hưởng trực tiếp đến kết quả importance.
- Mean/std qua nhiều lần shuffle mô tả biến động do phép hoán vị; cần nhiều fold/seed để đánh giá bất định rộng hơn.
- Feature tương quan có thể che lấp importance riêng; cân nhắc grouped hoặc conditional permutation.
- Shuffle có thể tạo tổ hợp phi thực tế; dữ liệu group/time/spatial cần phép hoán vị tôn trọng cấu trúc.
- Importance không phải quan hệ nhân quả, không phải tỷ lệ đóng góp và không nhất thiết cộng thành 100%.
- Dùng validation/CV để phân tích và chọn feature; giữ test độc lập cho đánh giá cuối.
- Kết hợp permutation importance với domain knowledge, error analysis, ablation và các phương pháp giải thích khác.

Permutation importance trả lời một câu hỏi thực dụng: **nếu mô hình mất thông tin của feature này trên dữ liệu chưa thấy, metric sẽ thay đổi bao nhiêu?** Câu trả lời chỉ đáng tin khi holdout đại diện, metric phù hợp, phép hoán vị hợp lệ và giới hạn do feature tương quan được xem xét rõ ràng.
