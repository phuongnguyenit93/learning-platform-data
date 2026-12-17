# Kết hợp lấy mẫu với mô hình tổ hợp

Trong bài toán phát hiện gian lận, lỗi thiết bị hoặc bệnh hiếm, số mẫu của lớp cần phát hiện thường nhỏ hơn rất nhiều so với lớp phổ biến. Nếu huấn luyện mô hình trực tiếp trên dữ liệu lệch lớp, mô hình có thể ưu tiên lớp đa số và đạt accuracy cao dù bỏ sót phần lớn trường hợp quan trọng.

Lấy mẫu (sampling) thay đổi thành phần dữ liệu dùng để huấn luyện. Mô hình tổ hợp (ensemble) kết hợp dự đoán của nhiều bộ học cơ sở để cải thiện độ ổn định, giảm phương sai hoặc tăng khả năng nhận diện các vùng dữ liệu khác nhau. Kết hợp hai kỹ thuật có thể giúp mỗi thành viên học từ một tập huấn luyện cân bằng hơn, đồng thời tạo ra nhiều góc nhìn khác nhau về lớp đa số.

Tuy nhiên, lấy mẫu không tự động làm mô hình tốt hơn. Nếu lấy mẫu trước khi chia train/test, dữ liệu có thể rò rỉ; nếu đánh giá trên tập đã cân bằng, metric không phản ánh tỷ lệ lớp khi triển khai; nếu vừa lấy mẫu vừa tăng class weight quá mức, mô hình có thể bù mất cân bằng hai lần. Bài học này trình bày cách phối hợp sampling và ensemble có kiểm soát, đánh giá trên phân phối tự nhiên và hiệu chỉnh quyết định theo chi phí thực tế.

Bài học thuộc chương **Dữ liệu mất cân bằng** của module **AI_MACHINE_LEARNING**. Module hướng dẫn chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao dữ liệu mất cân bằng ảnh hưởng đến bagging, boosting và metric đánh giá.
2. Phân biệt lấy mẫu toàn cục, lấy mẫu trong từng fold và lấy mẫu riêng cho từng thành viên ensemble.
3. Mô tả BalancedBagging, Balanced Random Forest, EasyEnsemble và BalanceCascade.
4. Phân biệt bagging giảm phương sai với boosting tập trung vào các mẫu khó.
5. Phối hợp sampling với class_weight hoặc sample_weight mà không bù mất cân bằng hai lần.
6. Chọn threshold theo validation có tỷ lệ lớp tự nhiên và chi phí false positive/false negative.
7. Hiểu vì sao lấy mẫu có thể làm thay đổi prior và ảnh hưởng đến xác suất dự đoán.
8. Hiệu chỉnh xác suất hoặc điều chỉnh prior khi giả định phù hợp.
9. Đánh giá bằng PR-AUC, ROC-AUC, recall, precision, balanced accuracy và expected cost.
10. Xây dựng pipeline imbalanced-learn tránh leakage trong cross-validation.

## 2. Dữ liệu mất cân bằng và tác động lên ensemble

Dữ liệu mất cân bằng xảy ra khi tỷ lệ các lớp chênh lệch đáng kể. Ví dụ, trong 100.000 giao dịch có 99.500 giao dịch hợp lệ và 500 giao dịch gian lận; tỷ lệ positive chỉ là 0,5%.

Accuracy không đủ để đánh giá tình huống này. Một mô hình luôn dự đoán hợp lệ đạt 99,5% accuracy nhưng recall gian lận bằng 0. Cần xem các metric theo lớp và chi phí của từng loại lỗi.

Ensemble có thể gặp những vấn đề sau:

- Thành viên học từ bootstrap sample có thể chứa rất ít positive hoặc không có positive.
- Majority voting có thể nghiêng về lớp đa số.
- Boosting có thể tập trung vào mẫu khó nhưng cũng có nguy cơ khuếch đại nhãn nhiễu hoặc outlier.
- Các thành viên được huấn luyện trên những mẫu gần giống nhau có thể mắc cùng một lỗi.
- Xác suất đầu ra có thể không phản ánh prevalence triển khai nếu quá trình huấn luyện đã thay đổi tỷ lệ lớp.

Sampling có thể tăng cơ hội quan sát lớp thiểu số trong từng thành viên. Ensemble sau đó kết hợp các thành viên có tập huấn luyện hoặc trọng số khác nhau.

## 3. Bagging và boosting trong bài toán mất cân bằng

### 3.1. Bagging

Bagging (bootstrap aggregating) tạo nhiều tập huấn luyện bằng cách lấy mẫu có hoàn lại từ dữ liệu train, huấn luyện một bộ học cơ sở trên mỗi tập rồi kết hợp dự đoán.

Với phân loại, ensemble thường kết hợp bằng voting hoặc trung bình xác suất. Bagging chủ yếu giúp giảm phương sai của mô hình không ổn định như cây quyết định.

Khi lớp positive hiếm, một bootstrap sample có thể chứa quá ít positive. Một số cây có thể không học được ranh giới của lớp hiếm, đặc biệt khi số mẫu positive ban đầu rất nhỏ.

### 3.2. Boosting

Boosting huấn luyện các thành viên theo trình tự. Mỗi vòng thường điều chỉnh trọng số mẫu hoặc residual để thành viên tiếp theo tập trung vào phần mô hình trước còn dự đoán kém.

AdaBoost tăng trọng số cho mẫu bị phân loại sai. Gradient boosting tối ưu hàm mục tiêu theo các bước nối tiếp. Với dữ liệu mất cân bằng, boosting có thể học các vùng khó của lớp thiểu số, nhưng cũng có thể tập trung quá nhiều vào nhãn sai, outlier hoặc các trường hợp bất khả phân.

### 3.3. So sánh trực quan

| Đặc điểm | Bagging | Boosting |
| --- | --- | --- |
| Cách huấn luyện | Các thành viên thường độc lập, có thể song song | Thành viên được xây dựng tuần tự |
| Mục tiêu điển hình | Giảm phương sai | Giảm bias và cải thiện fit theo từng vòng |
| Cách kết hợp | Voting/trung bình | Tổng hợp có trọng số hoặc cộng các learner |
| Rủi ro khi lớp hiếm | Bootstrap thiếu positive | Tập trung quá mức vào outlier/nhãn nhiễu |
| Kết hợp sampling | Mỗi thành viên có thể dùng mẫu cân bằng riêng | Có thể resample hoặc reweight trong từng vòng/learner |

Không phải mọi ensemble đều có cùng cơ chế. Cần đọc cách triển khai cụ thể trước khi giả định sampling xảy ra ở đâu.

## 4. Các chiến lược sampling

### 4.1. Random undersampling

Random undersampling giảm số mẫu lớp đa số bằng cách chọn ngẫu nhiên một phần dữ liệu. Cách này đơn giản, nhanh và có thể tạo tập train cân bằng hơn.

Hạn chế là bỏ đi thông tin của lớp đa số. Nếu lớp đa số có nhiều vùng hoặc nhiều nhóm con, một lần undersampling có thể bỏ mất vùng quan trọng.

### 4.2. Random oversampling

Random oversampling lặp lại mẫu lớp thiểu số để tăng số lượng của lớp này. Nó giữ lại toàn bộ dữ liệu đa số và không tạo điểm tổng hợp mới.

Hạn chế là các bản sao có thể khiến mô hình ghi nhớ một số mẫu positive. Với cây sâu hoặc learner có khả năng ghi nhớ cao, oversampling quá mạnh có thể làm tăng overfitting.

### 4.3. Synthetic oversampling

SMOTE tạo mẫu thiểu số tổng hợp bằng cách nội suy giữa các điểm lân cận của lớp thiểu số. Các biến thể có thể tập trung vào vùng biên hoặc xử lý nhiễu theo cách khác.

SMOTE cần feature space có ý nghĩa cho phép nội suy. Nó không phù hợp trực tiếp với mọi dữ liệu categorical, chuỗi thời gian, ảnh hoặc dữ liệu có cấu trúc. Cần chọn biến thể phù hợp và chỉ fit sampler trên phần train.

### 4.4. Sampling kết hợp

Có thể kết hợp oversampling và undersampling để tăng đại diện lớp thiểu số rồi làm gọn lớp đa số. Tuy nhiên, thêm nhiều bước không bảo đảm chất lượng tăng. Mỗi bước cần có lý do, kiểm tra phân phối và so sánh trên validation tự nhiên.

## 5. Ba vị trí có thể thực hiện sampling

Điểm quan trọng khi kết hợp sampling với ensemble là xác định sampling diễn ra ở cấp nào:

1. **Trước ensemble:** tạo một tập train đã resample rồi đưa cho toàn bộ ensemble. Các thành viên dùng chung tập đã lấy mẫu.
2. **Trong từng fold:** trong cross-validation, sampler chỉ được fit trên phần train của fold; validation giữ nguyên phân phối ban đầu.
3. **Trong từng thành viên:** mỗi estimator cơ sở lấy một mẫu cân bằng riêng từ dữ liệu train, thường trong bootstrap hoặc một quy trình lấy mẫu nội bộ.

Ba cách này không tương đương. Resample trước ensemble có thể làm mọi thành viên chia sẻ cùng một tập positive và cùng một phần dữ liệu majority. Sampling riêng cho từng thành viên tạo nhiều tập con khác nhau, giúp đa dạng hóa ensemble.

Không được resample toàn bộ dataset trước khi chia train/validation/test. Việc đó có thể làm mẫu gốc và bản sao hoặc mẫu tổng hợp liên quan xuất hiện ở nhiều partition, khiến đánh giá lạc quan.

## 6. Sampling trong từng bootstrap hoặc thành viên

Một chiến lược balanced bagging điển hình:

1. Chọn một tập mẫu majority từ dữ liệu train.
2. Giữ hoặc lấy mẫu lớp minority theo chính sách đã chọn.
3. Huấn luyện một base estimator trên tập con đó.
4. Lặp lại với một tập majority khác cho thành viên tiếp theo.
5. Kết hợp dự đoán của các thành viên.

Mỗi thành viên có thể nhìn thấy một phần khác nhau của lớp đa số nhưng được tiếp xúc với lớp thiểu số thường xuyên hơn. Đây là cách tạo đa dạng có mục tiêu.

Nếu số positive quá ít, các thành viên vẫn có thể lặp lại cùng một positive hoặc học từ một tập thiểu số rất nhỏ. Sampling không tạo thêm thông tin độc lập. Cần theo dõi số positive duy nhất, mức trùng lặp và độ ổn định giữa các seed.

## 7. BalancedBaggingClassifier

BalancedBaggingClassifier của imbalanced-learn kết hợp ý tưởng bagging với bộ lấy mẫu cân bằng cho từng estimator cơ sở. Về khái niệm, mỗi thành viên được huấn luyện sau một bước sampling nội bộ, rồi các thành viên được tổng hợp.

Các tham số thường cần quan tâm:

- estimator: base estimator, thường là cây quyết định hoặc learner khác.
- n_estimators: số thành viên.
- sampling_strategy: tỷ lệ hoặc chính sách lấy mẫu lớp.
- replacement: có cho phép lấy mẫu có hoàn lại hay không.
- bootstrap: cách lấy bootstrap sample nếu được bật trong cấu hình.
- random_state: khả năng tái lập.

API có thể thay đổi giữa các phiên bản imbalanced-learn; một số phiên bản cũ dùng tên tham số base_estimator thay cho estimator. Cần kiểm tra phiên bản đang cài.

BalancedBagging khác với pipeline có một RandomUnderSampler đứng trước RandomForest: trong BalancedBagging, việc lấy mẫu được tổ chức riêng cho từng estimator; trong pipeline đơn giản, dữ liệu thường được resample một lần trước khi estimator ensemble được fit.

## 8. Balanced Random Forest

Balanced Random Forest (BRF) là biến thể random forest được thiết kế cho dữ liệu mất cân bằng. Mỗi cây được huấn luyện trên một mẫu có điều chỉnh tỷ lệ lớp, thường bằng cách lấy một phần lớp đa số để gần cân bằng với lớp thiểu số.

Ý tưởng:

- Mỗi cây nhận một tập con majority khác nhau.
- Lớp minority được đưa vào các tập con theo chính sách lấy mẫu.
- Cây vẫn sử dụng ngẫu nhiên đặc trưng và cơ chế kết hợp của random forest.
- Ensemble kết hợp dự đoán từ nhiều cây.

Ưu điểm:

- Tăng cơ hội để từng cây học được tín hiệu của lớp hiếm.
- Các cây có thể nhìn thấy các vùng khác nhau của lớp đa số.
- Ít phải tự xây dựng bootstrap sampler cho từng cây.

Giới hạn:

- Undersampling có thể loại bỏ vùng majority quan trọng.
- Xác suất đầu ra có thể bị ảnh hưởng bởi tỷ lệ lớp trong tập huấn luyện từng cây.
- Kết quả phụ thuộc số cây, sampling strategy, replacement và dữ liệu.
- Không thay thế việc chọn threshold hoặc calibration trên dữ liệu tự nhiên.

Không giả định mặc định của BRF giống nhau ở mọi phiên bản thư viện. Hãy khai báo các tham số quan trọng tường minh và đọc API của phiên bản dùng trong dự án.

## 9. EasyEnsemble

EasyEnsemble là một phương pháp ensemble dựa trên nhiều tập con majority được undersample độc lập. Mỗi tập con được kết hợp với lớp minority để tạo tập huấn luyện cân bằng hoặc gần cân bằng. Một learner dạng boosting được huấn luyện trên từng tập con, rồi kết quả từ các learner được tổng hợp.

Trực giác:

1. Lớp minority được giữ làm nguồn tín hiệu quan trọng.
2. Tạo nhiều tập con majority khác nhau.
3. Huấn luyện một AdaBoost hoặc learner tương tự trên mỗi tập con.
4. Kết hợp dự đoán từ nhiều ensemble con.

So với một lần undersampling, EasyEnsemble có thể tận dụng nhiều phần dữ liệu majority khác nhau qua các tập con. Nó giảm nguy cơ bỏ phí toàn bộ majority chỉ vì một lần lấy mẫu, dù mỗi learner riêng lẻ vẫn chỉ thấy một phần dữ liệu.

Trong imbalanced-learn, EasyEnsembleClassifier cung cấp một triển khai có sẵn. Cần kiểm tra estimator bên trong, số estimator con, số vòng boosting và API theo phiên bản.

## 10. BalanceCascade

BalanceCascade là một chiến lược ensemble tuần tự cho dữ liệu mất cân bằng. Ở mức ý tưởng:

1. Lấy một tập majority cân bằng với minority.
2. Huấn luyện một classifier trên tập đó.
3. Đánh giá các mẫu majority còn lại.
4. Những mẫu majority được phân loại đúng với độ tin cậy đủ cao có thể được loại khỏi pool cho vòng tiếp theo.
5. Vòng sau tập trung vào các mẫu majority khó hơn cùng với minority.
6. Kết hợp các classifier theo quy tắc của phương pháp.

Ý tưởng là tránh lặp đi lặp lại việc huấn luyện trên các majority quá dễ, đồng thời dành ngân sách cho vùng khó. Tuy nhiên, nếu classifier vòng đầu sai hoặc quá tự tin, việc loại majority có thể làm mất thông tin cần thiết.

BalanceCascade là tên của một họ phương pháp trong tài liệu nghiên cứu; không nên giả định mọi phiên bản imbalanced-learn đều cung cấp một estimator có tên này. Khi cần dùng, phải xác định rõ thuật toán hoặc thư viện triển khai, và so sánh với các baseline hiện có như EasyEnsemble hoặc BalancedRandomForest.

## 11. RUSBoost và boosting kết hợp undersampling

RUSBoost kết hợp random undersampling với AdaBoost. Trước hoặc trong mỗi vòng boosting, một tập con cân bằng được tạo ra để learner không bị áp đảo bởi lớp majority.

Khác biệt khái quát:

- EasyEnsemble huấn luyện nhiều ensemble boosting trên nhiều tập con majority.
- RUSBoost kết hợp resampling với chuỗi boosting trong một ensemble.
- Balanced Random Forest dùng cây và lấy mẫu cân bằng theo từng cây.

Boosting có thể nhạy với nhãn nhiễu. Nếu các mẫu minority bị gán nhãn sai, hoặc có outlier khó phân loại, trọng số boosting có thể tăng mạnh cho chúng. Cần xem xét chất lượng nhãn và phân tích lỗi trước khi tăng số vòng.

## 12. So sánh các phương pháp ensemble cân bằng

| Phương pháp | Cách sampling | Cách kết hợp | Điểm cần lưu ý |
| --- | --- | --- | --- |
| Random undersampling + bagging tự xây | Tập con majority riêng cho mỗi thành viên | Voting/trung bình | Cần tự quản lý bootstrap và sampling |
| BalancedBaggingClassifier | Sampling nội bộ theo estimator | Bagging | Dễ thử nhiều base estimator |
| Balanced Random Forest | Tập con cân bằng cho từng cây | Random forest | Theo dõi thông tin majority bị bỏ |
| EasyEnsemble | Nhiều tập con majority | Nhiều ensemble boosting con | Tận dụng các phần majority khác nhau |
| BalanceCascade | Tập majority thay đổi tuần tự theo độ khó | Cascade/ensemble | Phụ thuộc chất lượng classifier ở các vòng |
| RUSBoost | Undersampling kết hợp boosting | Boosting | Có thể nhạy với outlier và nhãn nhiễu |

Không có phương pháp thắng trong mọi bộ dữ liệu. Nên so sánh với mô hình không sampling, class weighting và một baseline đơn giản.

## 13. Sampling và class_weight

Class weight thay đổi mức phạt của lỗi theo lớp trong hàm mục tiêu. Sampling thay đổi số lượng hoặc phân phối mẫu được đưa vào quá trình huấn luyện.

Hai kỹ thuật có thể bổ sung nhau, nhưng cũng có thể bù mất cân bằng hai lần:

- Undersampling đã làm giảm tỷ lệ majority.
- Class_weight tiếp tục tăng trọng số minority.
- Nếu kết hợp cả hai mà không kiểm tra, mô hình có thể quá thiên về minority, tăng false positive.

Một cách tiếp cận có kiểm soát:

1. Thiết lập baseline không sampling, không class weighting.
2. Thử class_weight riêng.
3. Thử sampling riêng.
4. Chỉ thử kết hợp khi validation cho thấy cần thiết.
5. So sánh precision, recall, PR-AUC, calibration và expected cost.

Lưu ý: class_weight='balanced' thường được tính từ nhãn mà estimator nhận lúc fit. Nếu estimator nhận dữ liệu đã resample gần cân bằng, trọng số tự động có thể gần bằng nhau. Hãy hiểu dữ liệu đầu vào của estimator trước khi diễn giải trọng số.

## 14. Sampling và sample_weight

Sample weight gán mức ảnh hưởng riêng cho từng quan sát. Nó hữu ích khi:

- Một mẫu đại diện cho khối lượng giao dịch khác nhau.
- Một số nhãn có độ tin cậy khác nhau.
- Muốn giảm ảnh hưởng của mẫu nhiễu.
- Cần biểu diễn chi phí hoặc mức độ quan trọng theo từng mẫu.

Sampling và sample_weight không giống nhau. Sampling có thể bỏ hoặc nhân bản quan sát; sample_weight giữ dòng dữ liệu nhưng thay đổi đóng góp của nó vào objective.

Khi resample, phải bảo đảm sample weights được xử lý đồng bộ với X và y. Một sampler có thể trả về các chỉ số mẫu được giữ, tạo mẫu mới hoặc nhân bản mẫu; không được truyền mảng weight cũ theo thứ tự cũ nếu dữ liệu đã thay đổi. Hành vi truyền metadata và sample_weight qua pipeline phụ thuộc estimator, sampler và phiên bản thư viện.

Không đồng thời dùng undersampling mạnh, sample_weight lớn và class_weight lớn chỉ vì muốn tăng recall. Hãy đánh giá tác động tổng hợp trên validation.

## 15. Threshold và quyết định sau ensemble

Ensemble phân loại thường trả xác suất hoặc score. Quyết định positive/negative được tạo bằng threshold:

\[
\hat y=\mathbb{1}[p(y=1\mid x)\geq t].
\]

Threshold thấp thường tăng recall và cũng có thể tăng false positive. Threshold cao thường giảm số cảnh báo, có thể tăng precision nhưng bỏ sót thêm positive.

Sampling không quyết định threshold tối ưu. Threshold phải phản ánh:

- Chi phí false positive và false negative.
- Năng lực xử lý cảnh báo.
- Mức rủi ro chấp nhận được.
- Tỷ lệ positive trong môi trường triển khai.

Chọn threshold trên validation có prevalence tự nhiên. Không dùng test để thử nhiều threshold rồi báo cáo giá trị tốt nhất.

## 16. Calibration và thay đổi class prior do sampling

Khi undersampling majority hoặc oversampling minority, tỷ lệ lớp trong dữ liệu huấn luyện thay đổi. Mô hình có thể học ranh giới phân loại hữu ích nhưng xác suất dự đoán không còn phản ánh trực tiếp prevalence triển khai.

Giả sử:

- \(\pi_s\): tỷ lệ positive trong tập sau sampling.
- \(\pi_t\): tỷ lệ positive trong quần thể triển khai.
- \(q\): xác suất positive do mô hình ước lượng theo phân phối sau sampling.

Nếu sampling chỉ phụ thuộc lớp và phân phối feature có điều kiện theo lớp không đổi, có thể điều chỉnh odds:

\[
\text{odds}_t
=\text{odds}_s
\frac{\pi_t/(1-\pi_t)}{\pi_s/(1-\pi_s)}.
\]

Đổi về xác suất:

\[
p_t=\frac{r q}{1-q+r q},\qquad
r=\frac{\pi_t/(1-\pi_t)}{\pi_s/(1-\pi_s)}.
\]

Đây là prior correction dưới giả định label shift phù hợp. Nó không bảo đảm đúng nếu sampling làm thay đổi phân phối trong từng lớp, dữ liệu có concept drift, mô hình chưa calibration hoặc prevalence triển khai được ước lượng sai.

Ví dụ, prevalence triển khai là 2% nhưng sau undersampling prevalence huấn luyện là 50%. Nếu mô hình trả q = 0,8 trên phân phối đã lấy mẫu, ta có:

\[
r=\frac{0.02/0.98}{0.50/0.50}\approx 0.0204,
\qquad
p_t=\frac{0.0204\times0.8}{0.2+0.0204\times0.8}
\approx 0.075.
\]

Theo các giả định trên, xác suất triển khai đã điều chỉnh xấp xỉ 7,5%, thấp hơn đáng kể so với 80%. Ví dụ này cho thấy xác suất từ dữ liệu cân bằng không thể được diễn giải trực tiếp như xác suất trong quần thể có prevalence rất thấp.

Một lựa chọn thực tế là calibration bằng dữ liệu validation/calibration giữ nguyên prevalence tự nhiên. Nếu đã calibration trên phân phối triển khai, không áp dụng prior correction lần nữa một cách máy móc vì có thể hiệu chỉnh hai lần.

## 17. Đánh giá trên prevalence tự nhiên

Validation và test nên giữ tỷ lệ lớp gần với môi trường triển khai, trừ khi có thiết kế đánh giá đặc biệt kèm trọng số hiệu chỉnh rõ ràng.

Quy tắc quan trọng:

- Chia train/validation/test trước.
- Chỉ sampling trong train của từng fold.
- Validation/test không bị resample.
- Chọn threshold và calibration bằng validation tự nhiên.
- Test chỉ dùng để đánh giá cuối sau khi cấu hình được khóa.

Nếu test được cân bằng nhân tạo, precision và expected cost có thể không phản ánh thực tế. PR-AUC cũng phụ thuộc prevalence; cần ghi rõ tỷ lệ positive của tập đánh giá.

## 18. Metric cho ensemble trên dữ liệu mất cân bằng

Không nên chỉ báo accuracy. Các metric hữu ích:

- **Recall:** tỷ lệ positive thật được phát hiện.
- **Precision:** tỷ lệ dự đoán positive là đúng.
- **F1/F-beta:** cân bằng hoặc ưu tiên precision/recall.
- **Balanced accuracy:** trung bình recall theo lớp.
- **ROC-AUC:** khả năng xếp hạng positive cao hơn negative qua các threshold.
- **PR-AUC / Average Precision:** chất lượng precision-recall, thường hữu ích khi positive hiếm.
- **MCC:** tóm tắt chất lượng phân loại dựa trên cả bốn ô confusion matrix.
- **Expected cost:** chi phí ước lượng từ false positive, false negative và chi phí xử lý.

Với hệ thống xếp hạng hoặc điều tra theo ngân sách, có thể báo precision@k, recall@k hoặc số positive tìm thấy trong top-k. Nếu xác suất được dùng để ra quyết định, cần thêm log loss, Brier score và calibration curve.

## 19. Expected cost và điểm vận hành

Giả sử:

- \(C_{FP}\): chi phí một false positive.
- \(C_{FN}\): chi phí một false negative.
- \(C_A\): chi phí xử lý một cảnh báo.

Một hàm chi phí đơn giản:

\[
Cost=C_{FP}\cdot FP+C_{FN}\cdot FN+C_A\cdot Alerts.
\]

Trong thực tế, chi phí có thể thay đổi theo giá trị giao dịch, mức độ nghiêm trọng hoặc thời gian xử lý. Khi đó nên tính chi phí theo từng mẫu thay vì dùng một hằng số chung.

Threshold được chọn trên validation để tối ưu mục tiêu đã xác định hoặc thỏa constraint, ví dụ recall tối thiểu trong khi precision đạt mức chấp nhận được. Cần khóa threshold trước khi đánh giá test.

## 20. Leakage-safe pipeline với imbalanced-learn

Sampling phải nằm trong pipeline được fit bên trong mỗi fold. Imbalanced-learn cung cấp Pipeline để sampler chỉ chạy khi fit; khi predict hoặc score trên validation/test, sampler không resample các mẫu đánh giá.

Ví dụ cấu trúc:

~~~python
from imblearn.pipeline import Pipeline
from imblearn.under_sampling import RandomUnderSampler
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression

pipeline = Pipeline(steps=[
    ("scale", StandardScaler()),
    ("sampler", RandomUnderSampler(random_state=42)),
    ("classifier", LogisticRegression(max_iter=2000)),
])
~~~

Với dữ liệu mà scaling có ý nghĩa, thứ tự preprocessing và sampler cần được cân nhắc. Scaler ở trên được fit trên train fold trước khi sampler thay đổi thành phần dữ liệu; nếu dùng sampler tạo mẫu tổng hợp trong feature space, việc scale trước SMOTE thường cần thiết. Với mô hình cây, scaling có thể không cần.

Pipeline giúp sampler chỉ fit trên training partition. Tuy nhiên, nó không tự giải quyết mọi leakage trong feature engineering, group split hoặc temporal split. Các bước tạo feature theo thời gian phải vẫn tuân thủ prediction time.

## 21. Phân biệt pipeline sampler với ensemble lấy mẫu nội bộ

Pipeline gồm RandomUnderSampler rồi RandomForestClassifier thực hiện một lần undersampling trên phần train của fold, sau đó huấn luyện forest trên tập đã lấy mẫu. Các cây trong forest vẫn có bootstrap/feature randomness riêng, nhưng chúng không nhất thiết có một undersampling độc lập cho từng cây.

BalancedBaggingClassifier và BalancedRandomForestClassifier tổ chức sampling bên trong quá trình xây dựng các estimator cơ sở. Mỗi thành viên có thể nhận tập con được lấy mẫu riêng.

Hai cấu trúc có thể cho kết quả khác nhau:

| Thiết kế | Sampling xảy ra ở đâu? | Đa dạng tập train giữa thành viên |
| --- | --- | --- |
| ImbPipeline: sampler → RandomForest | Một lần trước khi fit forest | Chủ yếu do bootstrap và feature randomness |
| BalancedBagging | Bên trong từng estimator | Có sampling riêng theo thành viên |
| BalancedRandomForest | Theo từng cây | Mỗi cây dùng tập con cân bằng riêng |
| EasyEnsemble | Theo từng tập con/ensemble con | Nhiều tập majority khác nhau |

Chọn theo mục tiêu và kiểm tra cấu hình thực tế của thư viện.

## 22. Thực hành Python: so sánh ensemble cân bằng

Ví dụ dưới đây tạo dữ liệu giả lập mất cân bằng, giữ test theo prevalence tự nhiên và so sánh Random Forest có class weighting, BalancedBagging, Balanced Random Forest và EasyEnsemble. Các estimator được fit trên train; test không bị resample.

~~~python
import numpy as np
from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.tree import DecisionTreeClassifier
from sklearn.metrics import (
    average_precision_score,
    roc_auc_score,
    balanced_accuracy_score,
    classification_report,
)
from imblearn.ensemble import (
    BalancedBaggingClassifier,
    BalancedRandomForestClassifier,
    EasyEnsembleClassifier,
)

X, y = make_classification(
    n_samples=12000,
    n_features=24,
    n_informative=8,
    n_redundant=6,
    weights=[0.985, 0.015],
    class_sep=1.0,
    random_state=42,
)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.25,
    stratify=y,
    random_state=42,
)

models = {
    "weighted_rf": RandomForestClassifier(
        n_estimators=300,
        class_weight="balanced_subsample",
        min_samples_leaf=2,
        n_jobs=-1,
        random_state=42,
    ),
    "balanced_bagging": BalancedBaggingClassifier(
        estimator=DecisionTreeClassifier(max_depth=6, random_state=42),
        n_estimators=100,
        sampling_strategy="auto",
        replacement=False,
        n_jobs=-1,
        random_state=42,
    ),
    "balanced_rf": BalancedRandomForestClassifier(
        n_estimators=300,
        sampling_strategy="all",
        replacement=True,
        bootstrap=False,
        n_jobs=-1,
        random_state=42,
    ),
    "easy_ensemble": EasyEnsembleClassifier(
        n_estimators=10,
        random_state=42,
        n_jobs=-1,
    ),
}

for name, model in models.items():
    model.fit(X_train, y_train)
    probabilities = model.predict_proba(X_test)[:, 1]
    predictions = model.predict(X_test)

    print("\n", name)
    print("Average precision:", average_precision_score(y_test, probabilities))
    print("ROC-AUC:", roc_auc_score(y_test, probabilities))
    print("Balanced accuracy:", balanced_accuracy_score(y_test, predictions))
    print(classification_report(y_test, predictions, zero_division=0))
~~~

Các tham số của BalancedRandomForestClassifier có thể có default khác giữa các phiên bản imbalanced-learn. Ví dụ khai báo tường minh các lựa chọn sampling quan trọng; nếu phiên bản cài đặt không hỗ trợ đúng chữ ký này, hãy đối chiếu API của phiên bản và điều chỉnh có chủ đích.

## 23. Thực hành Python: pipeline lấy mẫu và chọn threshold

Ví dụ tiếp theo dùng RandomUnderSampler bên trong imbalanced-learn Pipeline. RandomizedSearchCV nhận pipeline và cross-validation; sampler chỉ được fit trong training fold. Sau khi chọn mô hình, threshold được chọn trên validation giữ nguyên prevalence tự nhiên.

~~~python
import numpy as np
from imblearn.pipeline import Pipeline
from imblearn.under_sampling import RandomUnderSampler
from sklearn.datasets import make_classification
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import (
    train_test_split,
    StratifiedKFold,
    RandomizedSearchCV,
)
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import confusion_matrix, average_precision_score
from scipy.stats import loguniform

X, y = make_classification(
    n_samples=10000,
    n_features=20,
    n_informative=7,
    n_redundant=5,
    weights=[0.98, 0.02],
    random_state=7,
)

X_train_all, X_test, y_train_all, y_test = train_test_split(
    X, y, test_size=0.2, stratify=y, random_state=7
)
X_train, X_valid, y_train, y_valid = train_test_split(
    X_train_all,
    y_train_all,
    test_size=0.25,
    stratify=y_train_all,
    random_state=17,
)

pipeline = Pipeline(steps=[
    ("scale", StandardScaler()),
    ("sampler", RandomUnderSampler(random_state=7)),
    ("classifier", LogisticRegression(max_iter=2000)),
])

search = RandomizedSearchCV(
    estimator=pipeline,
    param_distributions={
        "sampler__sampling_strategy": [0.25, 0.5, 1.0],
        "classifier__C": loguniform(1e-3, 1e2),
    },
    n_iter=15,
    scoring="average_precision",
    cv=StratifiedKFold(n_splits=5, shuffle=True, random_state=7),
    random_state=7,
    n_jobs=-1,
    refit=True,
)
search.fit(X_train, y_train)

valid_probability = search.predict_proba(X_valid)[:, 1]
print("Validation AP:", average_precision_score(y_valid, valid_probability))

# Chọn threshold theo expected cost trên validation tự nhiên.
cost_fp = 1.0
cost_fn = 20.0
thresholds = np.linspace(0.01, 0.99, 99)
costs = []
for threshold in thresholds:
    valid_prediction = (valid_probability >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(
        y_valid, valid_prediction, labels=[0, 1]
    ).ravel()
    costs.append(cost_fp * fp + cost_fn * fn)

best_threshold = float(thresholds[int(np.argmin(costs))])
print("Selected threshold:", best_threshold)

# Test chỉ được dùng sau khi model và threshold đã khóa.
test_probability = search.predict_proba(X_test)[:, 1]
test_prediction = (test_probability >= best_threshold).astype(int)
tn, fp, fn, tp = confusion_matrix(
    y_test, test_prediction, labels=[0, 1]
).ravel()
print("Test AP:", average_precision_score(y_test, test_probability))
print("Test confusion matrix:", [[tn, fp], [fn, tp]])
~~~

Trong ví dụ này, validation và test giữ tỷ lệ lớp tự nhiên. Sampler chỉ được áp dụng khi Pipeline fit trên từng training fold. Scoring average precision dùng xác suất xếp hạng; threshold được chọn riêng theo chi phí giả định và chỉ từ validation.

## 24. Calibration, giới hạn và lỗi thường gặp

### 24.1. Calibration sau resampling

Nếu mô hình được huấn luyện trên dữ liệu đã resample, xác suất có thể lệch khỏi prevalence triển khai. Có thể:

- Giữ một calibration set riêng với prevalence tự nhiên.
- Dùng CalibratedClassifierCV hoặc phương pháp calibration phù hợp, với dữ liệu calibration không bị resample.
- Kiểm tra reliability diagram, Brier score và log loss.
- Chỉ dùng prior correction khi giả định label shift hợp lý và biết được prevalence mục tiêu.
- Không vừa calibration trên dữ liệu tự nhiên vừa prior-correct lần nữa nếu không có lý do rõ.

Calibration ước lượng ánh xạ từ score sang xác suất bằng dữ liệu có nhãn đại diện cho phân phối mục tiêu. Platt/sigmoid phù hợp khi muốn một ánh xạ đơn giản; isotonic linh hoạt hơn nhưng cần đủ dữ liệu calibration để tránh overfit. Tách riêng calibration set hoặc dùng quy trình cross-validation phù hợp; không fit calibration trên test. Nếu calibration set có prevalence tự nhiên và đại diện cho môi trường triển khai, xác suất sau calibration thường dễ diễn giải hơn xác suất thô từ tập resample.

### 24.2. Giới hạn của ensemble + sampling

- Undersampling có thể bỏ mất vùng majority hiếm nhưng quan trọng.
- Oversampling có thể làm mô hình ghi nhớ minority.
- SMOTE có thể tạo điểm không hợp lệ nếu feature có cấu trúc hoặc ràng buộc.
- Nhiều thành viên không đồng nghĩa nhiều thông tin độc lập nếu chúng dùng cùng minority nhỏ.
- Boosting có thể khuếch đại nhãn nhiễu hoặc outlier.
- Xác suất có thể cần calibration lại.
- Tăng recall có thể làm số cảnh báo và chi phí vận hành tăng.
- Ensemble phức tạp hơn có thể tốn thời gian dự đoán, bộ nhớ và công sức giám sát.

### 24.3. Lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Resample trước train/test split | Leakage và metric lạc quan | Split trước, sampling trong train |
| Resample validation/test | Prevalence đánh giá không còn tự nhiên | Giữ partition đánh giá nguyên trạng |
| Dùng cùng một tập undersample cho mọi thành viên | Giảm đa dạng giữa thành viên | Cân nhắc sampling riêng theo estimator |
| Kết hợp sampling và class_weight quá mạnh | Quá thiên về minority, tăng false positive | Ablation từng kỹ thuật và kiểm tra expected cost |
| Chỉ báo accuracy | Che giấu bỏ sót lớp hiếm | Báo PR-AUC, recall, precision và confusion matrix |
| Chọn threshold trên test | Overfit vào tập đánh giá | Chọn bằng validation tự nhiên |
| Coi score là xác suất đã calibration | Quyết định rủi ro sai | Đánh giá calibration |
| Prior-correct sai giả định | Xác suất bị điều chỉnh sai | Kiểm tra label shift và prevalence |
| Dùng BalanceCascade mà không kiểm tra triển khai | Gọi nhầm phương pháp hoặc sai API | Xác định thuật toán/thư viện cụ thể |
| Bỏ qua group/time leakage | Metric không phản ánh triển khai | Dùng group-aware hoặc temporal split phù hợp |

## 25. Bài tập, đáp án và checklist

Các số liệu dưới đây là **giả định để luyện tập**, không phải kết quả của một hệ thống thực tế.

### Bài A — Chọn kiến trúc

Một tập dữ liệu có 200.000 giao dịch, trong đó 1.000 giao dịch gian lận. Nhóm muốn huấn luyện nhiều cây quyết định nhưng mỗi cây cần nhìn thấy đủ positive.

1. Vì sao bagging thông thường có thể tạo cây thiếu positive?
2. BalancedBagging hoặc Balanced Random Forest giải quyết vấn đề ở cấp nào?
3. Vì sao vẫn cần kiểm tra diversity và số positive duy nhất?

### Bài B — Chọn EasyEnsemble hay BalanceCascade

Một tập majority rất lớn, có nhiều vùng dễ và một số vùng khó. Nhóm muốn nhiều learner con nhìn thấy các phần majority khác nhau.

1. EasyEnsemble tạo các tập con như thế nào?
2. BalanceCascade thay đổi pool majority theo nguyên tắc nào?
3. Rủi ro nếu classifier vòng đầu quá tự tin nhưng sai là gì?

### Bài C — Sampling và class weights

Nhóm undersample majority từ tỷ lệ 99:1 xuống 1:1 rồi vẫn dùng class_weight='balanced'.

1. Vì sao đây có thể là bù mất cân bằng hai lần?
2. Vì sao class_weight tự động có thể gần bằng nhau sau resampling?
3. Thiết kế thí nghiệm ablation nào giúp xác định cấu hình phù hợp?

### Bài D — Chọn threshold theo chi phí

Validation tự nhiên có 10.000 mẫu, trong đó 100 positive. Chi phí giả định của false negative là 20 đơn vị; false positive là 1 đơn vị.

1. Vì sao không mặc định dùng threshold 0,5?
2. Cần chọn threshold trên tập nào?
3. Nên báo cáo những metric nào cùng expected cost?

### Bài E — Prior correction

Tỷ lệ positive trước sampling là 2%, sau undersampling là 50%. Mô hình trả xác suất q=0,8 theo phân phối đã sampling.

1. Vì sao q không thể mặc nhiên coi là xác suất triển khai?
2. Nêu giả định cần có để dùng prior correction.
3. Vì sao calibration trên validation tự nhiên có thể là lựa chọn thực tế hơn?

### Bài F — Leakage trong cross-validation

Một nhóm resample toàn bộ dữ liệu rồi gọi StratifiedKFold trên dữ liệu đã cân bằng.

1. Leakage có thể xuất hiện như thế nào?
2. Pipeline imbalanced-learn giải quyết phần nào?
3. Validation/test cần giữ phân phối nào?

### Gợi ý đáp án

**Bài A.**

1. Bootstrap sample có thể lấy rất ít hoặc không có positive do lớp hiếm.
2. BalancedBagging lấy mẫu riêng cho estimator cơ sở; Balanced Random Forest điều chỉnh mẫu huấn luyện theo từng cây.
3. Positive ít có thể bị lặp lại ở nhiều thành viên; số lượng cây lớn không tạo thêm thông tin độc lập. Cần kiểm tra overlap và biến động theo seed.

**Bài B.**

1. EasyEnsemble tạo nhiều tập con majority được undersample khác nhau, kết hợp minority và huấn luyện ensemble boosting con.
2. BalanceCascade tuần tự loại hoặc giảm ưu tiên các majority đã được classifier trước xử lý đúng, để vòng sau tập trung vào mẫu khó.
3. Có thể loại nhầm majority có ích, làm mất vùng dữ liệu quan trọng và truyền sai lệch sang các vòng sau.

**Bài C.**

1. Undersampling đã tăng tỷ lệ minority; class_weight tiếp tục tăng ảnh hưởng minority có thể làm mô hình quá thiên về lớp này.
2. class_weight='balanced' thường dựa trên y mà estimator nhận; nếu y sau resampling cân bằng, trọng số tự động gần bằng nhau.
3. So sánh baseline, weight-only, sampling-only và sampling+weight trên cùng CV, validation prevalence tự nhiên và metric/expected cost đã chọn.

**Bài D.**

1. Threshold 0,5 không phản ánh chi phí false negative cao và prevalence thấp.
2. Chọn bằng validation giữ prevalence tự nhiên, không dùng test.
3. Báo precision, recall, PR-AUC, confusion matrix, số cảnh báo và expected cost.

**Bài E.**

1. Sampling làm thay đổi class prior; q phản ánh phân phối huấn luyện đã lấy mẫu.
2. Sampling phụ thuộc lớp, class-conditional feature distribution giữ nguyên, mô hình xác suất đủ calibration trên phân phối sample và biết prevalence triển khai.
3. Validation tự nhiên phản ánh prevalence mục tiêu và cho phép kiểm tra calibration trực tiếp; cần tránh dùng test để fit calibration.

**Bài F.**

1. Bản sao hoặc mẫu liên quan có thể xuất hiện ở train và validation; validation cũng đã bị thay đổi prevalence.
2. ImbPipeline chạy sampler chỉ trên training fold khi fit, không resample validation khi score.
3. Giữ validation/test theo phân phối tự nhiên của môi trường triển khai hoặc dùng thiết kế lấy mẫu có trọng số hiệu chỉnh rõ ràng.

### Checklist

**Thiết kế sampling và ensemble**

- [ ] Đã xác định lớp thiểu số, prevalence và mục tiêu vận hành.
- [ ] Đã có baseline không sampling.
- [ ] Đã phân biệt sampling trước ensemble, trong fold và theo từng thành viên.
- [ ] Đã chọn bagging/boosting phù hợp với loại lỗi và dữ liệu.
- [ ] Đã xem xét BalancedBagging, Balanced Random Forest, EasyEnsemble hoặc phương án cascade phù hợp.

**Weights và quyết định**

- [ ] Đã thử sampling và class_weight/sample_weight riêng trước khi kết hợp.
- [ ] Weights được căn chỉnh đúng sau resampling.
- [ ] Threshold được chọn trên validation tự nhiên theo mục tiêu/chi phí.
- [ ] Calibration hoặc prior correction dựa trên giả định được kiểm tra.
- [ ] Không hiệu chỉnh xác suất hai lần ngoài ý muốn.

**Đánh giá và vận hành**

- [ ] Sampling chỉ fit trên training fold.
- [ ] Validation/test giữ prevalence tự nhiên.
- [ ] Báo PR-AUC/AP, ROC-AUC, precision, recall, balanced accuracy và expected cost phù hợp.
- [ ] Có kiểm tra group/time leakage và duplicate.
- [ ] Ghi phiên bản thư viện, sampler, estimator, seed và cấu hình.
- [ ] Theo dõi false positive, false negative, calibration và chi phí sau triển khai.

Ghi nhớ:

- Sampling thay đổi dữ liệu huấn luyện; ensemble kết hợp nhiều learner. Kết hợp hai kỹ thuật có thể cải thiện khả năng học lớp hiếm nhưng không tự bảo đảm kết quả tốt hơn.
- Balanced bagging và Balanced Random Forest lấy mẫu ở cấp estimator/cây; EasyEnsemble dùng nhiều tập con majority; BalanceCascade tập trung dần vào majority khó.
- Sampling trong từng fold hoặc từng thành viên khác với resampling một lần trước ensemble.
- Không resample validation/test; giữ prevalence tự nhiên để chọn threshold, calibration và đánh giá cuối.
- Sampling và class/sample weights có thể bù mất cân bằng hai lần; cần ablation và đánh giá chi phí.
- Resampling có thể làm thay đổi class prior, do đó xác suất cần được calibration hoặc prior-correct khi giả định phù hợp.
- PR-AUC, recall, precision, balanced accuracy, ranking metrics và expected cost cung cấp góc nhìn khác nhau; chọn theo quyết định sản phẩm.
- Pipeline imbalanced-learn giúp đặt sampler đúng bên trong cross-validation, nhưng không tự xử lý mọi leakage về thời gian, nhóm hoặc feature engineering.

Trong module **AI_MACHINE_LEARNING**, kết hợp lấy mẫu với mô hình tổ hợp là một cách xây dựng learner có khả năng quan sát lớp hiếm thường xuyên hơn mà vẫn khai thác nhiều vùng của lớp đa số. Chất lượng chỉ được xác nhận khi sampling nằm đúng trong quy trình huấn luyện, đánh giá giữ phân phối triển khai và quyết định cuối được chọn theo chi phí lỗi thực tế.
