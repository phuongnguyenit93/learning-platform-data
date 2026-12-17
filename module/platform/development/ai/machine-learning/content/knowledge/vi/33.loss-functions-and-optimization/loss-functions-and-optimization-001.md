# Phân biệt hàm mất mát, regularization và metric đánh giá

Khi huấn luyện một mô hình học máy, ta thường nhìn thấy nhiều con số cùng mô tả chất lượng: loss giảm qua từng epoch, accuracy tăng trên validation, hệ số regularization được điều chỉnh, hoặc RMSE được báo cáo sau khi dự đoán. Những đại lượng này có liên hệ nhưng không thay thế cho nhau.

**Hàm mất mát (loss function)** lượng hóa mức sai lệch giữa dự đoán và mục tiêu trên từng mẫu hoặc một batch. Thuật toán tối ưu dùng loss để tính gradient và cập nhật tham số. **Regularization** thêm một cơ chế phạt hoặc ràng buộc để kiểm soát độ phức tạp của mô hình, giảm nguy cơ khớp quá mức. **Metric đánh giá (evaluation metric)** đo chất lượng theo tiêu chí mà người dùng hoặc sản phẩm quan tâm, thường được tính trên validation/test và có thể không phải đại lượng được tối ưu trực tiếp.

Bài học thuộc chương **Hàm mục tiêu và tối ưu** của module **AI_MACHINE_LEARNING**. Module hướng dẫn chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Vì vậy, hiểu đúng loss, regularization và metric là nền tảng để thiết kế objective, chọn mô hình và diễn giải kết quả thực nghiệm.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt loss function, objective function, regularization và evaluation metric.
2. Giải thích vì sao mô hình cần một loss có thể tối ưu bằng thuật toán học.
3. Viết empirical risk và objective có regularization.
4. Chọn loss phù hợp cho hồi quy, phân loại nhị phân và phân loại nhiều lớp.
5. Giải thích tác động của L1, L2, Elastic Net và hệ số điều chuẩn.
6. Phân biệt xác suất dự đoán, quyết định theo threshold và metric.
7. Chọn metric phù hợp với chi phí lỗi, mất cân bằng lớp và mục tiêu sản phẩm.
8. Thiết kế train/validation/test và cross-validation để hạn chế leakage.
9. Dùng scikit-learn để huấn luyện, điều chỉnh hyperparameter và báo cáo nhiều metric.
10. Phân tích tình huống loss giảm nhưng metric không cải thiện hoặc tổng quát hóa suy giảm.

## 2. Vì sao phải phân biệt ba khái niệm?

Hãy xét bài toán phát hiện giao dịch gian lận. Mô hình trả về xác suất giao dịch là gian lận. Nhóm kỹ thuật có thể huấn luyện bằng binary cross-entropy, dùng L2 regularization để hạn chế hệ số quá lớn, rồi đánh giá bằng PR-AUC, recall ở một mức precision mục tiêu và chi phí gian lận bị bỏ sót.

Ba lựa chọn trả lời ba câu hỏi khác nhau:

| Khái niệm | Câu hỏi | Vai trò |
| --- | --- | --- |
| Loss function | Dự đoán sai bao nhiêu theo cách nào? | Cung cấp tín hiệu tối ưu cho từng mẫu/batch |
| Regularization | Mô hình phức tạp đến mức nào và cần kiểm soát ra sao? | Thêm penalty hoặc constraint để hạn chế overfitting |
| Evaluation metric | Mô hình có đáp ứng mục tiêu đánh giá không? | So sánh mô hình, chọn cấu hình và báo cáo kết quả |

Một mô hình có thể giảm loss nhưng không tăng metric mong muốn. Ví dụ, cross-entropy cải thiện vì xác suất dự đoán được hiệu chỉnh tốt hơn, trong khi accuracy giữ nguyên do không có mẫu nào đổi phía threshold 0,5. Điều này không nhất thiết là lỗi; nó cho thấy hai phép đo đang phản ánh hai khía cạnh khác nhau.

## 3. Ký hiệu và bối cảnh tối ưu

Giả sử tập huấn luyện có \(N\) mẫu:

\[
\mathcal{D}=\{(x_i,y_i)\}_{i=1}^{N}.
\]

Mô hình có tham số \(\theta\), dự đoán:

\[
\hat y_i=f_\theta(x_i).
\]

Loss trên một mẫu được ký hiệu:

\[
\ell(y_i,\hat y_i).
\]

Loss trung bình trên tập dữ liệu là:

\[
\mathcal{L}_{data}(\theta)
=\frac{1}{N}\sum_{i=1}^{N}
\ell(y_i,f_\theta(x_i)).
\]

Tùy bài toán, \(y_i\) có thể là giá trị liên tục, nhãn lớp, vector nhiều nhãn hoặc phân phối mục tiêu. Loss phải tương thích với cách biểu diễn đầu ra và mục tiêu học.

## 4. Loss function là gì?

Loss function ánh xạ nhãn thật và dự đoán thành một số thể hiện mức sai lệch. Trong huấn luyện, loss thường cần khả vi hoặc có subgradient để thuật toán tối ưu có thể cập nhật tham số.

Một loss hữu ích thường có các đặc điểm:

- Phản ánh loại sai số mà bài toán quan tâm.
- Phù hợp với đầu ra của mô hình.
- Có hành vi số ổn định trong miền giá trị dự đoán.
- Có thể tối ưu hiệu quả với thuật toán được chọn.
- Có giả định thống kê phù hợp với dữ liệu và mục tiêu.

Không có loss tốt nhất cho mọi bài toán. MSE phù hợp với nhiều bài toán hồi quy nhưng nhạy với outlier. Cross-entropy phù hợp với dự đoán xác suất phân lớp nhưng có thể phạt rất mạnh một dự đoán sai mà quá tự tin.

## 5. Empirical risk và objective function

**Empirical risk** là trung bình loss trên dữ liệu quan sát:

\[
\hat R(\theta)=
\frac{1}{N}\sum_{i=1}^{N}
\ell(y_i,f_\theta(x_i)).
\]

Nếu chỉ tối thiểu hóa empirical risk, một mô hình đủ linh hoạt có thể ghi nhớ dữ liệu huấn luyện. Điều đó làm training loss thấp nhưng validation/test error cao.

Objective function là đại lượng mà thuật toán thực sự tối ưu. Nó có thể gồm empirical risk, regularization và các thành phần khác:

\[
J(\theta)=\hat R(\theta)+\lambda\Omega(\theta).
\]

Trong đó:

- \(\hat R(\theta)\): loss trung bình trên dữ liệu huấn luyện.
- \(\Omega(\theta)\): penalty thể hiện độ phức tạp hoặc cấu trúc mong muốn.
- \(\lambda\): hệ số điều chỉnh mức độ regularization.

Một số tài liệu gọi toàn bộ \(J(\theta)\) là training loss. Khi đọc code hoặc báo cáo, cần xác định con số hiển thị là data loss riêng hay objective đã cộng penalty.

## 6. Loss cho bài toán hồi quy

### 6.1. Mean Squared Error

MSE tính trung bình bình phương sai số:

\[
MSE=\frac{1}{N}\sum_{i=1}^{N}(y_i-\hat y_i)^2.
\]

Ưu điểm:

- Phạt sai số lớn mạnh hơn sai số nhỏ.
- Khả vi và thuận tiện cho tối ưu.
- Có quan hệ với giả định nhiễu Gaussian đồng phương sai khi tối đa hóa likelihood.

Hạn chế:

- Nhạy với outlier.
- Đơn vị là bình phương đơn vị của target.
- Một vài sai số rất lớn có thể chi phối giá trị trung bình.

### 6.2. Mean Absolute Error

MAE tính trung bình trị tuyệt đối sai số:

\[
MAE=\frac{1}{N}\sum_{i=1}^{N}|y_i-\hat y_i|.
\]

MAE ít nhạy với outlier hơn MSE và có cùng đơn vị với target. Tuy nhiên, hàm trị tuyệt đối không khả vi tại sai số bằng 0; có thể dùng subgradient hoặc các thuật toán hỗ trợ.

### 6.3. Huber loss

Huber loss kết hợp hành vi bình phương ở vùng sai số nhỏ với hành vi tuyến tính ở vùng sai số lớn:

\[
\ell_\delta(r)=
\begin{cases}
\frac{1}{2}r^2,& |r|\leq\delta,\\
\delta(|r|-\frac{1}{2}\delta),& |r|>\delta.
\end{cases}
\]

Trong đó \(r=y-\hat y\), còn \(\delta\) điều khiển điểm chuyển vùng. Huber thường là lựa chọn cân bằng khi muốn tối ưu trơn ở vùng gần đúng nhưng giảm ảnh hưởng của outlier.

### 6.4. Log-cosh và quantile loss

Log-cosh dùng \(\log(\cosh(r))\), gần giống bình phương ở sai số nhỏ và gần tuyến tính khi sai số lớn. Quantile loss phù hợp khi cần dự đoán một phân vị có điều kiện thay vì giá trị trung bình; ví dụ dự đoán mức nhu cầu ở phân vị 90 để lập kế hoạch tồn kho.

Việc chọn loss hồi quy nên xét phân phối residual, outlier, ý nghĩa của sai số dương/âm và quyết định downstream.

## 7. Loss cho phân loại

### 7.1. Binary cross-entropy

Với nhãn nhị phân \(y\in\{0,1\}\) và xác suất dự đoán \(p\):

\[
\ell_{BCE}(y,p)=
-[y\log(p)+(1-y)\log(1-p)].
\]

Binary cross-entropy (BCE) phạt dự đoán xác suất sai. Khi nhãn là 1, dự đoán \(p\) gần 1 có loss nhỏ; nếu \(p\) gần 0 thì loss lớn.

Trong thực tế cần xử lý xác suất biên để tránh log của 0. Nhiều thư viện nhận logits và tính BCE ổn định số học hơn so với việc tự sigmoid rồi log.

### 7.2. Categorical cross-entropy

Với bài toán \(K\) lớp loại trừ nhau, nhãn one-hot \(y_k\) và xác suất \(p_k\):

\[
\ell_{CE}=-\sum_{k=1}^{K}y_k\log(p_k).
\]

Nếu chỉ một lớp đúng, công thức rút gọn thành negative log probability của lớp đúng. Softmax thường chuyển logits thành phân phối xác suất trước khi tính cross-entropy; nhiều API nhận trực tiếp logits để tính ổn định hơn.

### 7.3. Hinge loss

Với nhãn \(y\in\{-1,+1\}\) và score \(s\):

\[
\ell_{hinge}(y,s)=\max(0,1-ys).
\]

Hinge loss là nền tảng của linear SVM. Nó khuyến khích score nằm đúng phía và vượt qua margin. Score của hinge model không mặc nhiên là xác suất đã calibration.

### 7.4. Focal loss

Focal loss điều chỉnh cross-entropy để giảm trọng số tương đối của các ví dụ dễ, tập trung hơn vào ví dụ khó:

\[
\ell_{focal}=-\alpha_t(1-p_t)^\gamma\log(p_t).
\]

Trong đó \(p_t\) là xác suất dành cho lớp đúng, \(\alpha_t\) điều chỉnh trọng số lớp và \(\gamma\) điều chỉnh mức tập trung vào mẫu khó. Focal loss thường được cân nhắc khi positive rất hiếm, nhưng không thay thế việc chọn metric và threshold phù hợp.

## 8. Loss theo bài toán và giả định

| Bài toán | Loss thường gặp | Giả định/điểm cần lưu ý |
| --- | --- | --- |
| Hồi quy với nhiễu Gaussian | MSE | Sai số lớn bị phạt mạnh |
| Hồi quy bền vững hơn với outlier | MAE, Huber | Hành vi phạt sai số khác MSE |
| Phân loại nhị phân | BCE | Mô hình hóa xác suất Bernoulli |
| Phân loại nhiều lớp loại trừ nhau | Categorical cross-entropy | Một lớp đúng trong mỗi ví dụ |
| Phân loại đa nhãn | Binary cross-entropy theo từng nhãn | Mỗi nhãn có thể đúng độc lập tương đối |
| Margin classification | Hinge | Tối ưu margin, score không tự là xác suất |
| Phát hiện lớp hiếm | Weighted BCE, focal loss | Trọng số cần được chọn và kiểm định |
| Dự đoán phân vị | Quantile loss | Tối ưu một conditional quantile |

Loss cần phản ánh target được định nghĩa chính xác. Ví dụ, nếu một giao dịch có thể vừa thuộc nhóm gian lận thẻ vừa thuộc nhóm chiếm đoạt tài khoản, bài toán có thể là multi-label; dùng categorical cross-entropy một nhãn duy nhất sẽ không khớp cấu trúc mục tiêu.

## 9. Regularization là gì?

Regularization là cách thêm prior, penalty hoặc constraint để giới hạn độ phức tạp của mô hình. Mục đích thường là giảm phương sai, tránh hệ số quá lớn, khuyến khích nghiệm thưa hoặc cải thiện khả năng tổng quát hóa.

Regularization không sửa được nhãn sai, dữ liệu đại diện kém hoặc leakage. Nó cũng không bảo đảm test metric tăng. Mức điều chuẩn quá mạnh có thể làm mô hình underfit.

Các dạng regularization:

- Penalty trên tham số như L1 và L2.
- Constraint như giới hạn norm của trọng số.
- Early stopping dựa trên validation.
- Dropout hoặc noise injection trong một số mô hình neural.
- Data augmentation khi phép biến đổi bảo toàn nhãn.
- Giảm độ sâu cây hoặc giới hạn số lá trong cây quyết định.

Không phải mọi biện pháp trên đều được viết dưới dạng cùng một công thức penalty, nhưng chúng cùng hướng tới kiểm soát độ phức tạp hoặc khả năng ghi nhớ dữ liệu.

## 10. L1 regularization

L1 penalty là tổng trị tuyệt đối của tham số:

\[
\Omega_{L1}(\theta)=\sum_{j=1}^{d}|\theta_j|.
\]

Objective:

\[
J(\theta)=\hat R(\theta)+\lambda\sum_j|\theta_j|.
\]

L1 có thể đẩy một số hệ số về đúng 0, tạo nghiệm thưa. Điều này hữu ích khi muốn chọn đặc trưng hoặc giảm số biến có ảnh hưởng.

Hạn chế:

- Khi nhiều đặc trưng tương quan mạnh, L1 có thể chọn một đặc trưng bất kỳ trong nhóm.
- Kết quả chọn đặc trưng có thể không ổn định giữa các mẫu dữ liệu.
- Hệ số quá lớn có thể làm mất tín hiệu hữu ích.

L1 không thay thế quy trình feature selection có kiểm định và không có nghĩa các đặc trưng có hệ số 0 là vô nghĩa trong mọi mô hình.

## 11. L2 regularization

L2 penalty là tổng bình phương tham số:

\[
\Omega_{L2}(\theta)=\sum_{j=1}^{d}\theta_j^2.
\]

Objective:

\[
J(\theta)=\hat R(\theta)+\lambda\sum_j\theta_j^2.
\]

L2 thường làm hệ số co nhỏ về gần 0 thay vì đưa nhiều hệ số về đúng 0. Với linear regression, L2 regularization tương ứng ridge regression.

Ưu điểm:

- Giảm hệ số quá lớn.
- Thường ổn định hơn khi các đặc trưng tương quan.
- Có gradient trơn, dễ tối ưu.

Hạn chế:

- Không tạo sparsity mạnh như L1.
- Hệ số lớn nhỏ hơn không tự động có nghĩa mô hình giải thích tốt.
- Cần scale đặc trưng phù hợp vì penalty tác động lên độ lớn hệ số.

## 12. Elastic Net

Elastic Net kết hợp L1 và L2:

\[
\Omega(\theta)=
\alpha\sum_j|\theta_j|
+\frac{1-\alpha}{2}\sum_j\theta_j^2.
\]

Ở đây \(\alpha\) điều khiển tỷ lệ L1/L2; hệ số tổng thể của penalty có thể được ký hiệu riêng là \(\lambda\) hoặc được mã hóa theo quy ước của thư viện.

Elastic Net có thể tạo sparsity và xử lý nhóm đặc trưng tương quan tốt hơn L1 thuần trong một số tình huống. Cần điều chỉnh cả cường độ regularization và tỷ lệ L1/L2 bằng validation hoặc cross-validation.

## 13. Hệ số regularization và bias-variance trade-off

Trong công thức:

\[
J(\theta)=\hat R(\theta)+\lambda\Omega(\theta),
\]

\(\lambda\) điều chỉnh sự đánh đổi giữa fit dữ liệu train và penalty.

- \(\lambda=0\): không có penalty được xét trong objective.
- \(\lambda\) nhỏ: mô hình ưu tiên fit dữ liệu hơn.
- \(\lambda\) lớn: penalty có ảnh hưởng mạnh hơn, tham số thường bị co lại.

Nếu \(\lambda\) quá nhỏ, mô hình có thể overfit. Nếu \(\lambda\) quá lớn, mô hình có thể không học đủ cấu trúc dữ liệu và underfit.

Một cách quan sát:

| Dấu hiệu | Training loss | Validation loss | Diễn giải có thể |
| --- | --- | --- | --- |
| Underfit | Cao | Cao | Mô hình quá đơn giản hoặc regularization quá mạnh |
| Fit hợp lý | Thấp vừa phải | Thấp và gần train | Mức phức tạp phù hợp với dữ liệu |
| Overfit | Rất thấp | Cao hơn rõ | Mô hình ghi nhớ chi tiết train |

Đây là dấu hiệu chẩn đoán, không phải kết luận tự động. Cần kiểm tra chất lượng split, độ nhiễu nhãn, drift và tính đại diện của validation.

## 14. Regularization và feature scaling

Penalty L1/L2 phụ thuộc độ lớn hệ số. Nếu một feature đo bằng đồng còn feature khác đo bằng triệu đồng, cùng một thay đổi ý nghĩa có thể tạo ra hệ số rất khác nhau do đơn vị đo.

Với các mô hình tuyến tính có regularization, thường cần chuẩn hóa hoặc scale feature trong pipeline. Bộ scaler phải được fit trên train của mỗi fold, sau đó áp dụng lên validation/test. Fit scaler trên toàn bộ dữ liệu trước khi chia tập có thể gây leakage.

Không scale tùy tiện các biến one-hot nhị phân hoặc biến có ý nghĩa đặc biệt nếu phép biến đổi làm thay đổi cách diễn giải. Hãy dựa trên mô hình và pipeline cụ thể.

## 15. Metric đánh giá là gì?

Metric đánh giá tóm tắt một khía cạnh chất lượng dự đoán. Metric có thể được tính trên validation/test và được dùng để:

- So sánh các mô hình hoặc cấu hình.
- Chọn threshold hoặc hyperparameter bằng validation.
- Theo dõi chất lượng sau triển khai.
- Truyền đạt kết quả với nhóm sản phẩm và người dùng.

Metric không nhất thiết khả vi, không nhất thiết có thể tính cho từng mẫu độc lập và không nhất thiết phù hợp làm loss huấn luyện. Ví dụ, F1 phụ thuộc các dự đoán sau threshold; thay đổi nhỏ của xác suất không đổi nhãn dự đoán thì F1 giữ nguyên.

Một metric có thể trùng dạng với loss nhưng được dùng ở vai trò khác. MSE có thể là loss khi huấn luyện hồi quy và RMSE có thể là metric báo cáo; khác biệt nằm ở phép biến đổi, đơn vị, dữ liệu tính toán và vai trò trong quy trình.

## 16. Metric cho phân loại

### 16.1. Confusion matrix

Với phân loại nhị phân:

| | Dự đoán positive | Dự đoán negative |
| --- | ---: | ---: |
| Thực tế positive | True Positive (TP) | False Negative (FN) |
| Thực tế negative | False Positive (FP) | True Negative (TN) |

Confusion matrix giúp hiểu loại lỗi. Chỉ nhìn accuracy có thể che giấu việc mô hình bỏ sót gần như toàn bộ lớp hiếm.

### 16.2. Accuracy

\[
Accuracy=\frac{TP+TN}{TP+TN+FP+FN}.
\]

Accuracy phù hợp hơn khi các lớp và chi phí lỗi tương đối cân bằng. Nếu 99% giao dịch là bình thường, mô hình luôn dự đoán bình thường đạt 99% accuracy nhưng không phát hiện gian lận.

### 16.3. Precision và Recall

\[
Precision=\frac{TP}{TP+FP},\qquad
Recall=\frac{TP}{TP+FN}.
\]

Precision trả lời: trong các dự đoán positive, bao nhiêu là đúng? Recall trả lời: trong các positive thật, mô hình tìm được bao nhiêu?

Precision quan trọng khi false positive gây tốn kém, ví dụ chặn nhầm giao dịch hợp lệ. Recall quan trọng khi false negative nguy hiểm, ví dụ bỏ sót cảnh báo an toàn.

### 16.4. F1 và F-beta

\[
F1=2\cdot\frac{Precision\cdot Recall}{Precision+Recall}.
\]

F1 là trung bình điều hòa giữa precision và recall. F-beta cho phép nhấn mạnh recall khi \(\beta>1\) hoặc precision khi \(\beta<1\). F1 không tính true negative và có thể không phù hợp nếu chi phí hai loại lỗi rất khác nhau.

### 16.5. ROC-AUC và PR-AUC

ROC curve biểu diễn true positive rate theo false positive rate qua các threshold; ROC-AUC đo khả năng xếp hạng positive cao hơn negative. PR curve biểu diễn precision theo recall; PR-AUC thường cung cấp góc nhìn hữu ích hơn khi positive rất hiếm.

ROC-AUC cao không đảm bảo precision tốt ở vùng threshold vận hành. Khi tỷ lệ lớp thay đổi, precision cũng có thể thay đổi mạnh. Cần xem curve và điểm vận hành cụ thể.

### 16.6. Log loss và Brier score

Log loss đánh giá chất lượng xác suất, phạt dự đoán tự tin nhưng sai. Brier score đo sai số bình phương giữa xác suất dự đoán và outcome nhị phân:

\[
Brier=\frac{1}{N}\sum_{i=1}^{N}(p_i-y_i)^2.
\]

Các metric này hữu ích khi downstream cần xác suất đáng tin, chẳng hạn xếp hạng rủi ro hoặc ra quyết định theo chi phí.

## 17. Metric cho hồi quy

### 17.1. MAE và RMSE

MAE là trung bình độ lớn sai số. RMSE là căn bậc hai của MSE:

\[
RMSE=\sqrt{\frac{1}{N}\sum_i(y_i-\hat y_i)^2}.
\]

RMSE phạt sai số lớn mạnh hơn MAE và có cùng đơn vị với target. Cả hai phụ thuộc thang đo của target, nên không thể so trực tiếp giữa các bài toán có đơn vị khác nhau.

### 17.2. R-squared

\[
R^2=1-\frac{\sum_i(y_i-\hat y_i)^2}
{\sum_i(y_i-\bar y)^2}.
\]

\(R^2\) so sánh residual sum of squares với baseline dự đoán trung bình. Giá trị có thể âm trên test nếu mô hình tệ hơn baseline này. \(R^2\) cao không đảm bảo sai số tuyệt đối đủ nhỏ cho quyết định sản phẩm.

### 17.3. MAPE và phần trăm sai số

MAPE trung bình tỷ lệ sai số tuyệt đối so với giá trị thật. Nó khó dùng khi target bằng 0 hoặc gần 0, và có thể phóng đại ảnh hưởng của các giá trị nhỏ. Với dữ liệu có số 0, giá trị âm hoặc phân phối lệch, hãy cân nhắc MAE, RMSE, sMAPE hoặc metric theo nghiệp vụ thay vì mặc định dùng MAPE.

### 17.4. Metric theo phân vị và theo nhóm

Nếu sai số ở phần đuôi phân phối có ý nghĩa lớn, có thể báo quantile error, percentile absolute error hoặc metric riêng cho nhóm giá trị cao/thấp. Metric tổng thể cần được bổ sung bằng phân tích theo nhóm để phát hiện nơi mô hình hoạt động kém.

## 18. Metric không phải lúc nào cũng là loss

Một số metric không thuận tiện để tối ưu trực tiếp:

- Accuracy thay đổi rời rạc theo threshold.
- F1 phụ thuộc toàn bộ tập dự đoán và threshold.
- ROC-AUC/PR-AUC dựa trên thứ tự hoặc đường cong qua nhiều threshold.
- Metric nghiệp vụ có thể gồm quy tắc rời rạc, chi phí và giới hạn vận hành.

Do đó, mô hình có thể được huấn luyện bằng surrogate loss như cross-entropy nhưng được lựa chọn bằng F1, PR-AUC hoặc utility. Surrogate loss cung cấp tín hiệu gradient thuận tiện; metric cho biết kết quả theo tiêu chí đánh giá.

Nếu loss và metric có vẻ mâu thuẫn, cần hỏi:

1. Metric có được tính trên đúng tập dữ liệu và đúng threshold không?
2. Loss đang hiển thị có bao gồm regularization không?
3. Metric có phụ thuộc threshold hoặc class prevalence không?
4. Có thay đổi phân phối, nhãn hoặc preprocessing giữa train và validation không?
5. Mục tiêu sản phẩm có thật sự được phản ánh bằng metric đã chọn không?

## 19. Chọn metric theo chi phí sai lầm

Không chọn metric chỉ vì nó phổ biến. Hãy mô tả hậu quả của từng loại lỗi:

| Bối cảnh | Loại lỗi có thể đắt | Metric/đánh giá cần cân nhắc |
| --- | --- | --- |
| Sàng lọc bệnh | False negative có thể nguy hiểm | Recall, sensitivity, PR curve và recall tại specificity mục tiêu |
| Chặn giao dịch gian lận | False positive làm phiền khách hàng; false negative gây thất thoát | Precision, recall, PR-AUC và expected cost |
| Dự báo nhu cầu | Sai số lớn gây thiếu hàng hoặc dư hàng | MAE/RMSE, quantile loss và chi phí tồn kho |
| Xếp hạng kết quả tìm kiếm | Thứ tự các kết quả liên quan | NDCG, MAP, MRR hoặc metric ranking theo mục tiêu |
| Phân loại nội dung cần kiểm duyệt | Bỏ sót nội dung rủi ro và chặn nhầm nội dung hợp lệ | Recall/precision theo lớp và tỷ lệ chuyển người duyệt |

Khi chi phí có thể định lượng, có thể xây dựng expected cost:

\[
ExpectedCost=
C_{FP}\cdot FP+C_{FN}\cdot FN,
\]

trong đó \(C_{FP}\) và \(C_{FN}\) là chi phí tương ứng. Nếu chi phí phụ thuộc giá trị giao dịch hoặc mức độ nghiêm trọng, nên tính theo từng mẫu thay vì gán một chi phí đồng nhất.

## 20. Threshold, calibration và metric

Mô hình phân loại xác suất thường trả về \(p(y=1\mid x)\). Để tạo nhãn quyết định, ta chọn threshold \(t\):

\[
\hat y=\mathbb{1}[p(y=1\mid x)\geq t].
\]

Threshold thay đổi precision, recall, F1 và confusion matrix. Threshold 0,5 không phải mặc định tối ưu; nó chỉ là một lựa chọn quyết định khi các điều kiện phù hợp.

Calibration hỏi liệu các dự đoán xác suất có tương ứng với tần suất thực tế hay không. Nếu trong nhóm dự đoán xác suất khoảng 0,8 chỉ có 50% positive, mô hình đang over-confident ở vùng đó.

Quy trình:

1. Huấn luyện mô hình trên train.
2. Dùng validation để chọn threshold theo mục tiêu đã định.
3. Nếu cần, calibration bằng một tập phù hợp và không trộn lẫn với test.
4. Đánh giá một lần trên test độc lập.
5. Khi prevalence hoặc chi phí thay đổi, xem lại threshold bằng dữ liệu cập nhật.

Không dùng test để thử nhiều threshold rồi báo cáo giá trị tốt nhất như kết quả độc lập.

## 21. Train, validation, test và cross-validation

Ba tập có vai trò khác nhau:

- **Train:** dùng để fit tham số mô hình.
- **Validation/dev:** dùng chọn hyperparameter, regularization strength, threshold và cấu hình.
- **Test:** dùng ước lượng hiệu năng cuối sau khi các lựa chọn đã cố định.

Với dữ liệu ít, cross-validation giúp sử dụng dữ liệu hiệu quả hơn khi chọn cấu hình. Mỗi fold cần fit preprocessing và mô hình riêng. Nếu dữ liệu có thời gian, người dùng hoặc nhóm liên quan, cách chia phải giữ nguyên cấu trúc đó.

Không nên chọn cấu hình dựa trên test rồi tiếp tục gọi test là dữ liệu chưa nhìn thấy. Nếu test đã được dùng để ra quyết định, cần một tập đánh giá mới để ước lượng khách quan.

## 22. Data leakage và lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ nhìn training loss | Bỏ qua overfitting | Theo dõi validation và test |
| Coi regularization là metric | Nhầm penalty với chất lượng sản phẩm | Báo riêng data loss, penalty và metric |
| Dùng accuracy với lớp rất mất cân bằng | Che giấu lớp hiếm bị bỏ sót | Báo precision, recall, PR-AUC và confusion matrix |
| Chọn loss không khớp target | Tối ưu sai mục tiêu thống kê | Xác định cấu trúc nhãn và đầu ra trước |
| Dùng threshold 0,5 theo thói quen | Quyết định không phù hợp chi phí lỗi | Chọn threshold bằng validation |
| Fit scaler trên toàn bộ dữ liệu | Rò rỉ thông tin validation/test | Fit preprocessing bên trong pipeline/fold |
| Chọn regularization bằng test | Lạc quan do data snooping | Chọn bằng validation hoặc CV |
| Không chuẩn hóa feature khi cần | Penalty tác động không đồng đều | Dùng scaling phù hợp trong pipeline |
| Dùng MAPE với target gần 0 | Metric bất ổn | Chọn metric phù hợp phân phối target |
| Chỉ báo metric tổng | Che khuất nhóm hoạt động kém | Phân tích theo lớp và cohort |
| Tối ưu loss nhưng bỏ qua calibration | Xác suất khó dùng cho quyết định | Đánh giá calibration và Brier/log loss |

## 23. Thực hành Python: loss, regularization và metric phân loại

Ví dụ dưới đây tạo dữ liệu giả lập, huấn luyện logistic regression có L2 regularization và so sánh nhiều metric. Đây là minh họa quy trình; kết quả cụ thể có thể thay đổi theo phiên bản thư viện và random seed.

~~~python
from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split, StratifiedKFold, cross_validate
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    average_precision_score,
    log_loss,
    confusion_matrix,
    classification_report,
)

X, y = make_classification(
    n_samples=3000,
    n_features=20,
    n_informative=8,
    n_redundant=4,
    weights=[0.90, 0.10],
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

model = make_pipeline(
    StandardScaler(),
    LogisticRegression(
        penalty="l2",
        C=0.5,
        max_iter=2000,
        random_state=42,
    ),
)

cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
scoring = {
    "accuracy": "accuracy",
    "precision": "precision",
    "recall": "recall",
    "f1": "f1",
    "roc_auc": "roc_auc",
    "average_precision": "average_precision",
}

cv_results = cross_validate(
    model,
    X_train,
    y_train,
    cv=cv,
    scoring=scoring,
    return_train_score=True,
)

for metric_name in scoring:
    values = cv_results[f"test_{metric_name}"]
    print(metric_name, values.mean(), values.std())

model.fit(X_train, y_train)
probabilities = model.predict_proba(X_test)[:, 1]
predictions = (probabilities >= 0.5).astype(int)

print("Accuracy:", accuracy_score(y_test, predictions))
print("Precision:", precision_score(y_test, predictions, zero_division=0))
print("Recall:", recall_score(y_test, predictions, zero_division=0))
print("F1:", f1_score(y_test, predictions, zero_division=0))
print("ROC-AUC:", roc_auc_score(y_test, probabilities))
print("PR-AUC:", average_precision_score(y_test, probabilities))
print("Log loss:", log_loss(y_test, probabilities))
print("Confusion matrix:\n", confusion_matrix(y_test, predictions))
print(classification_report(y_test, predictions, zero_division=0))
~~~

Điểm cần quan sát:

- StandardScaler nằm trong pipeline để mỗi fold chỉ fit scaler trên phần train của fold.
- C là nghịch đảo cường độ regularization trong LogisticRegression của scikit-learn; C nhỏ hơn thường tương ứng regularization mạnh hơn.
- Cross-validation chỉ dùng train split để chọn cấu hình; test được giữ riêng.
- Accuracy có thể cao do lớp negative chiếm 90%, nên cần đọc precision, recall, F1 và average precision.
- ROC-AUC và average precision dùng xác suất, không dùng nhãn sau threshold.
- Log loss đánh giá chất lượng xác suất, trong khi confusion matrix phản ánh quyết định tại threshold 0,5.

## 24. Thực hành Python: so sánh loss và metric hồi quy

~~~python
import numpy as np
from sklearn.datasets import make_regression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

X, y = make_regression(
    n_samples=2000,
    n_features=12,
    n_informative=8,
    noise=25.0,
    random_state=7,
)

# Thêm một số outlier vào target để quan sát ảnh hưởng của bình phương sai số.
rng = np.random.default_rng(7)
outlier_indices = rng.choice(len(y), size=20, replace=False)
y[outlier_indices] += rng.normal(0, 250, size=len(outlier_indices))

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.25, random_state=7
)

model = make_pipeline(StandardScaler(), Ridge(alpha=2.0))
model.fit(X_train, y_train)
predictions = model.predict(X_test)

mae = mean_absolute_error(y_test, predictions)
mse = mean_squared_error(y_test, predictions)
rmse = np.sqrt(mse)
r2 = r2_score(y_test, predictions)

print("MAE:", mae)
print("MSE:", mse)
print("RMSE:", rmse)
print("R2:", r2)
~~~

MSE là trung bình bình phương sai số; RMSE là căn bậc hai của MSE và có cùng đơn vị với target; MAE ít nhạy hơn với outlier. Ridge dùng L2 regularization trong objective. Thay đổi alpha ảnh hưởng tham số và dự đoán; không nên chọn alpha bằng cách nhìn test nhiều lần.

## 25. Bài tập, đáp án và checklist

Các số liệu trong bài tập là **giả định để luyện tập**, không phải kết quả đo từ một hệ thống thực tế.

### Bài A — Phân biệt ba vai trò

Một mô hình phân loại được huấn luyện bằng cross-entropy, dùng L2 penalty và báo cáo F1 trên test.

1. Đại lượng nào cung cấp tín hiệu tối ưu xác suất?
2. Thành phần nào kiểm soát độ lớn của hệ số?
3. Đại lượng nào phản ánh chất lượng phân loại trên test?

### Bài B — Tính loss hồi quy

Target có giá trị \([2,4,6]\), dự đoán là \([3,4,8]\).

1. Tính MAE.
2. Tính MSE.
3. Tính RMSE.
4. Vì sao RMSE lớn hơn MAE trong ví dụ này?

### Bài C — Lớp mất cân bằng

Một tập test có 1.000 mẫu, trong đó 50 mẫu positive. Mô hình luôn dự đoán negative.

1. Accuracy là bao nhiêu?
2. Recall của lớp positive là bao nhiêu?
3. Vì sao chỉ báo accuracy là gây hiểu nhầm?

### Bài D — Chọn regularization

Một mô hình tuyến tính có nhiều feature tương quan. Training error thấp nhưng validation error cao. Nhóm muốn giảm độ lớn hệ số và giữ mô hình ổn định.

1. Vì sao L2 có thể là lựa chọn hợp lý?
2. L1 có thể tạo ra đặc điểm gì?
3. Chọn cường độ regularization bằng tập nào?

### Bài E — Metric và threshold

Một mô hình cho xác suất positive. Khi threshold tăng từ 0,3 lên 0,8:

1. Điều gì thường xảy ra với số dự đoán positive?
2. Precision và recall có thể thay đổi theo hướng nào?
3. Vì sao cần chọn threshold theo validation và chi phí lỗi?

### Gợi ý đáp án

**Bài A.**

1. Cross-entropy là loss cung cấp tín hiệu tối ưu.
2. L2 penalty là regularization.
3. F1 là metric đánh giá.

**Bài B.**

Residual là \([-1,0,-2]\), trị tuyệt đối là \([1,0,2]\), bình phương là \([1,0,4]\).

1. \(MAE=(1+0+2)/3=1\).
2. \(MSE=(1+0+4)/3=5/3\).
3. \(RMSE=\sqrt{5/3}\approx1,291\).
4. Một sai số lớn bị bình phương trước khi lấy trung bình nên RMSE nhấn mạnh sai số lớn hơn MAE.

**Bài C.**

1. Accuracy là \(950/1000=95\%\).
2. Recall positive là \(0/50=0\%\).
3. Mô hình không phát hiện positive nào nhưng accuracy vẫn cao do negative chiếm đa số. Cần xem recall, precision, PR-AUC và confusion matrix.

**Bài D.**

1. L2 co nhỏ các hệ số và thường ổn định hơn khi feature tương quan.
2. L1 có thể đưa một số hệ số về đúng 0, tạo nghiệm thưa; nhưng việc chọn feature trong nhóm tương quan có thể không ổn định.
3. Chọn bằng validation hoặc cross-validation trên train; test giữ độc lập để báo cáo cuối.

**Bài E.**

1. Số dự đoán positive thường giảm khi threshold tăng.
2. Precision thường có xu hướng tăng và recall có xu hướng giảm, nhưng đây không phải bảo đảm cho mọi tập dữ liệu.
3. Threshold là quyết định vận hành; validation cho phép chọn điểm phù hợp mục tiêu mà không dùng test để tinh chỉnh.

### Checklist

**Loss và objective**

- [ ] Đã xác định target và kiểu đầu ra.
- [ ] Loss phù hợp với bài toán và giả định dữ liệu.
- [ ] Biết loss đang báo là data loss hay objective đã cộng penalty.
- [ ] Có baseline và theo dõi train/validation loss.

**Regularization**

- [ ] Đã chọn penalty phù hợp với mô hình.
- [ ] Đã xem xét scaling của feature.
- [ ] Cường độ regularization được chọn bằng validation/CV.
- [ ] Đã kiểm tra cả underfitting và overfitting.

**Metric và đánh giá**

- [ ] Metric phản ánh mục tiêu và chi phí lỗi.
- [ ] Có metric theo lớp khi dữ liệu mất cân bằng.
- [ ] Đã xem confusion matrix và threshold.
- [ ] Đánh giá xác suất/calibration nếu downstream cần xác suất.
- [ ] Test được giữ độc lập khỏi việc chọn mô hình và threshold.

Ghi nhớ:

- Loss đo sai lệch mà thuật toán học để giảm; regularization kiểm soát độ phức tạp; metric đánh giá mức đáp ứng mục tiêu.
- Objective thường kết hợp empirical risk với penalty, nhưng cách triển khai và cách báo cáo có thể khác nhau.
- MSE, MAE, cross-entropy, hinge và focal loss phản ánh những kiểu sai số hoặc giả định khác nhau.
- L1 có thể tạo sparsity; L2 thường co nhỏ hệ số; Elastic Net kết hợp hai dạng.
- Regularization quá yếu có thể dẫn tới overfit; quá mạnh có thể gây underfit.
- Accuracy, precision, recall, F1, AUC, log loss, MAE, RMSE và R-squared không thể thay thế lẫn nhau.
- Metric phải được chọn từ mục tiêu và chi phí lỗi, không chỉ từ thói quen.
- Validation/CV dùng để chọn cấu hình; test dùng để ước lượng kết quả cuối trên dữ liệu chưa dùng để ra quyết định.

Trong module **AI_MACHINE_LEARNING**, phân biệt đúng loss, regularization và metric giúp xây dựng objective hợp lý, lựa chọn mô hình có căn cứ, phân tích sai số và đánh giá khả năng khái quát hóa thay vì chỉ tối ưu một con số trên tập huấn luyện.
