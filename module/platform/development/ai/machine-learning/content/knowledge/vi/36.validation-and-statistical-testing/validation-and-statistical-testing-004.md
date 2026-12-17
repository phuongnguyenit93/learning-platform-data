# Repeated cross-validation và độ biến thiên theo cách chia dữ liệu

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao một lần chia train/validation có thể cho kết quả phụ thuộc vào cách chọn mẫu.
2. Phân biệt K-fold cross-validation, repeated K-fold và repeated stratified K-fold.
3. Chọn chiến lược chia dữ liệu phù hợp với classification, regression, dữ liệu nhóm và dữ liệu thời gian.
4. Tính và diễn giải mean, standard deviation, median và quantile của metric qua nhiều lần chia.
5. Phân biệt độ biến thiên giữa fold với độ bất định của hiệu năng khi triển khai.
6. So sánh hai mô hình trên cùng các split bằng chênh lệch metric theo cặp.
7. Nhận diện vì sao các fold/repeat không độc lập và tránh dùng kiểm định thống kê ngây thơ.
8. Hiểu nested cross-validation, one-standard-error rule và nguy cơ overfit quá trình lựa chọn mô hình.
9. Thiết kế báo cáo thực nghiệm thể hiện cả hiệu năng trung bình lẫn độ ổn định.
10. Biết khi nào repeated CV không phù hợp và cần dùng time-based, group-based hoặc một test set độc lập.

Bài thuộc chương **Kiểm định và chia tập** trong module **AI_MACHINE_LEARNING**. Module hướng tới chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Trọng tâm của bài là đánh giá mức độ nhạy của kết quả với cách chia dữ liệu. Một mô hình có score tốt trên một split có thể chỉ may mắn gặp tập validation dễ; repeated cross-validation giúp quan sát kết quả qua nhiều cách phân hoạch, nhưng không tạo thêm dữ liệu độc lập và không tự khắc phục leakage hay distribution shift.

## 1. Vì sao một lần chia dữ liệu chưa đủ?

Giả sử có 1.000 hồ sơ khách hàng. Một lần random split tạo 800 mẫu train và 200 mẫu validation. Mô hình đạt F1 = 0,86. Nếu đổi random seed, một số khách hàng khó có thể chuyển từ train sang validation và F1 giảm còn 0,79. Với một split khác, F1 lại đạt 0,88.

Điểm số khác nhau vì:

- Thành phần mẫu trong validation thay đổi.
- Các nhóm hiếm hoặc trường hợp khó có thể tập trung ở một split.
- Tập train thay đổi làm mô hình học ra decision boundary khác.
- Thuật toán có yếu tố ngẫu nhiên như khởi tạo, sampling hoặc mini-batch order.
- Pipeline tiền xử lý hoặc feature selection được fit trên những mẫu train khác nhau.

Nếu chỉ báo cáo kết quả tốt nhất trong các lần thử, ta có thể đánh giá quá cao mô hình. Nếu chỉ báo cáo một split, ta không biết kết quả nhạy đến mức nào với cách chia.

Repeated cross-validation (repeated CV) lặp lại quy trình cross-validation với nhiều phân hoạch khác nhau để đo sự biến thiên của metric. Kết quả cần được đọc như bằng chứng về độ ổn định trên dataset và thiết kế split hiện tại, không phải bảo đảm hiệu năng tương lai.

## 2. Ôn lại K-fold cross-validation

K-fold CV chia dataset thành \(K\) fold gần bằng nhau. Ở mỗi lượt:

1. Dùng \(K-1\) fold để train.
2. Dùng fold còn lại để validation.
3. Lặp cho đến khi mỗi fold đã làm validation một lần.
4. Tổng hợp \(K\) kết quả metric.

Ví dụ K = 5:

<escape>
Fold 1: [VALID] [TRAIN] [TRAIN] [TRAIN] [TRAIN]
Fold 2: [TRAIN] [VALID] [TRAIN] [TRAIN] [TRAIN]
Fold 3: [TRAIN] [TRAIN] [VALID] [TRAIN] [TRAIN]
Fold 4: [TRAIN] [TRAIN] [TRAIN] [VALID] [TRAIN]
Fold 5: [TRAIN] [TRAIN] [TRAIN] [TRAIN] [VALID]
</escape>

Mỗi quan sát được dùng làm validation đúng một lần trong một vòng K-fold. Mỗi mô hình con được fit trên khoảng \((K-1)/K\) dữ liệu.

### 2.1. Ưu điểm

- Dùng dữ liệu hiệu quả hơn một holdout duy nhất.
- Mỗi quan sát lần lượt được đánh giá ngoài phần dữ liệu dùng để fit mô hình ở fold đó.
- Có thể so sánh nhiều mô hình trên cùng fold.
- Cho thấy metric thay đổi theo thành phần tập validation.

### 2.2. Hạn chế

- Chi phí huấn luyện tăng theo số fold.
- Các tập train chồng lấn lớn, nên điểm số giữa các fold không độc lập.
- K-fold ngẫu nhiên không phù hợp với mọi cấu trúc dữ liệu.
- Nếu tuning quá nhiều trên cùng CV, chính quá trình lựa chọn có thể overfit CV.

## 3. Repeated K-fold cross-validation

Repeated K-fold thực hiện K-fold nhiều lần với các phân hoạch khác nhau. Mỗi lần lặp thường dùng một cách xáo trộn mới.

Nếu có \(K\) fold và \(R\) lần lặp, tổng số lần fit mô hình là:

\[
N_{fit}=K\times R.
\]

Ví dụ 5-fold lặp 10 lần tạo 50 lượt validation. Trong một repeat, mỗi mẫu được dùng làm validation đúng một lần; qua nhiều repeat, mỗi mẫu có thể xuất hiện trong validation nhiều lần.

### 3.1. RepeatedKFold

RepeatedKFold phù hợp với dữ liệu quan sát có thể xem là độc lập và có thể xáo trộn. Nó không cố giữ tỷ lệ lớp giữa các fold.

Với regression, đây thường là lựa chọn cơ bản nếu dữ liệu không có cấu trúc nhóm/thời gian cần bảo toàn.

### 3.2. RepeatedStratifiedKFold

Với classification, RepeatedStratifiedKFold cố gắng giữ tỷ lệ lớp gần tương đương giữa các fold. Điều này hữu ích khi nhãn mất cân bằng, vì một fold không nên vô tình thiếu hẳn lớp hiếm nếu mục tiêu là đánh giá trên các mẫu cùng phân phối.

Stratification không giải quyết:

- Leakage giữa các bản ghi cùng người dùng.
- Phụ thuộc theo thời gian.
- Confounding hoặc selection bias.
- Nhóm dữ liệu có cấu trúc phức tạp.

Nếu số mẫu của lớp hiếm nhỏ hơn số fold, một số fold có thể thiếu lớp đó hoặc splitter phát cảnh báo. Cần chọn số fold phù hợp, thu thập thêm dữ liệu hoặc thiết kế đánh giá theo mục tiêu khác; không che giấu việc một metric theo lớp không tính được.

### 3.3. Không có repeated splitter phù hợp cho mọi dữ liệu

RepeatedKFold và RepeatedStratifiedKFold không nên dùng máy móc:

- Nhiều bản ghi cùng entity: dùng group-based split.
- Dự đoán tương lai: dùng time-based split.
- Dữ liệu không gian: cân nhắc spatial/block CV.
- Dữ liệu theo site hoặc tổ chức: giữ site/group nguyên vẹn khi đánh giá khả năng chuyển miền.

Không xáo trộn dữ liệu nếu điều đó phá vỡ điều kiện triển khai mà mô hình cần đáp ứng.

## 4. Độ biến thiên trong repeated CV đến từ đâu?

Cần phân biệt một số nguồn biến thiên:

### 4.1. Biến thiên do phân hoạch mẫu

Các mẫu được đưa vào train/validation khác nhau giữa các lần chia. Đây là nguồn biến thiên mà repeated CV trực tiếp quan sát.

### 4.2. Biến thiên do tập train

Thay đổi train set làm thay đổi preprocessing, feature selection, hệ số mô hình hoặc cấu trúc cây. Một số mô hình nhạy với thành phần train hơn mô hình khác.

### 4.3. Biến thiên do thuật toán

Random initialization, bootstrap sampling, random feature selection hoặc stochastic optimization có thể khiến cùng một split vẫn tạo ra kết quả khác nhau.

Để tách nguồn này, có thể cố định random seed của thuật toán khi chỉ muốn khảo sát split, sau đó chạy thêm nhiều seed mô hình trên một số split để khảo sát độ nhạy với thuật toán. Không nên trộn các nguồn biến thiên rồi quy toàn bộ cho cách chia dữ liệu.

### 4.4. Biến thiên do đo lường và nhãn

Nhãn có thể không nhất quán, dữ liệu đến trễ hoặc metric bị ảnh hưởng bởi mẫu rất nhỏ. Repeated CV không sửa được nhãn sai; nó chỉ cho thấy kết quả nhạy thế nào với các mẫu hiện có.

### 4.5. Biến thiên do phân phối triển khai

Repeated random CV giả định các mẫu có thể hoán đổi theo cách split đã chọn. Nếu dữ liệu tương lai khác dữ liệu lịch sử, độ biến thiên giữa random folds không phản ánh rủi ro temporal drift. Cần kiểm tra trên các giai đoạn tương lai hoặc domain holdout.

## 5. Chọn K và số lần lặp R

K và R là lựa chọn thiết kế, không có một cặp tối ưu cho mọi bài toán.

### 5.1. K nhỏ

K nhỏ tạo tập validation lớn hơn và train set nhỏ hơn ở mỗi fold. Chi phí thấp hơn, nhưng ước lượng có thể hơi bi quan so với mô hình được fit trên toàn bộ dữ liệu.

### 5.2. K lớn

K lớn làm train set mỗi fold gần với toàn bộ dataset hơn. Tuy nhiên:

- Chi phí tăng.
- Các train set chồng lấn nhiều hơn.
- Metric fold có thể biến thiên đáng kể khi validation fold nhỏ.
- Leave-one-out (K = n) có thể rất tốn kém và không nhất thiết cho ước lượng ổn định hơn.

### 5.3. R lớn

Tăng số lần lặp giúp quan sát nhiều phân hoạch hơn và giảm sự phụ thuộc vào một lần xáo trộn cụ thể. Nhưng R lớn:

- Tăng chi phí gần tuyến tính.
- Không tạo ra quan sát độc lập mới.
- Không loại bỏ bias do dữ liệu không đại diện.
- Không giải quyết leakage hoặc sai thiết kế split.

Thực tế thường bắt đầu với 5 hoặc 10 fold tùy kích thước dữ liệu và nguồn lực, sau đó chọn số repeat đủ để đánh giá độ nhạy của kết quả. Đây là điểm khởi đầu thực dụng, không phải quy tắc cứng.

## 6. Tổng hợp metric qua các fold và repeats

Giả sử \(m=K\times R\) metric fold là \(s_1,\ldots,s_m\).

Mean:

\[
\bar s=\frac{1}{m}\sum_{j=1}^{m}s_j.
\]

Standard deviation mô tả độ phân tán quan sát được:

\[
s=\sqrt{\frac{1}{m-1}\sum_{j=1}^{m}(s_j-\bar s)^2}.
\]

Ngoài mean và standard deviation, có thể báo:

- Median: ít nhạy hơn với một vài fold có score cực đoan.
- P10/P90 hoặc min/max: mô tả vùng kết quả quan sát.
- Mean theo từng repeat: trung bình K fold trong mỗi lần lặp.
- Metric theo lớp/segment: cho thấy nhóm nào tạo biến thiên.

### 6.1. Fold-level và repeat-level summary

Fold-level summary gộp toàn bộ \(K\times R\) kết quả. Nó mô tả độ phân tán của điểm ở các fold được quan sát.

Repeat-level summary trước tiên lấy trung bình K fold trong từng repeat, sau đó xem phân phối của R giá trị trung bình. Nó trả lời câu hỏi: kết quả trung bình của một vòng CV thay đổi thế nào khi đổi phân hoạch?

Hai summary có ý nghĩa khác nhau. Nên báo rõ đang dùng cách nào.

### 6.2. Không gọi standard deviation là confidence interval

Standard deviation giữa các fold/repeats mô tả độ biến thiên của các score quan sát được. Nó không tự động là confidence interval cho hiệu năng trên quần thể triển khai.

Đặc biệt, các fold có tập train chồng lấn và các repeats dùng lại cùng dataset. Vì vậy không thể mặc định có \(K\times R\) quan sát độc lập rồi lấy \(s/\sqrt{KR}\) làm standard error chính xác.

Nếu cần interval suy luận, phải chọn phương pháp phù hợp với cấu trúc phụ thuộc và mục tiêu tổng quát hóa. Một test set độc lập hoặc một thiết kế lấy mẫu độc lập có thể cung cấp bằng chứng khác với repeated CV.

## 7. So sánh hai mô hình trên cùng splits

Khi so sánh mô hình A và B, nên dùng chính các fold train/validation cho cả hai. Khi đó có thể tính chênh lệch theo cặp:

\[
d_j=s_{A,j}-s_{B,j}.
\]

Với metric càng cao càng tốt:

- \(d_j>0\): A tốt hơn B trên split đó.
- \(d_j<0\): B tốt hơn A.

Với loss càng thấp càng tốt như MAE/RMSE, cần đổi chiều hoặc định nghĩa \(d_j=Loss_{B,j}-Loss_{A,j}\) để dấu dương luôn có nghĩa A tốt hơn.

So sánh paired giảm nhiễu do hai mô hình gặp cùng validation fold. Nhưng các chênh lệch vẫn không độc lập vì các fold/repeats có dữ liệu train chồng lấn.

### 7.1. Báo cáo paired differences

Nên xem:

- Mean/median chênh lệch.
- Tỷ lệ split A tốt hơn B.
- Phân phối chênh lệch qua fold.
- Mean difference theo repeat.
- Mức cải thiện có ý nghĩa nghiệp vụ hay không.
- Chênh lệch có tập trung ở một segment hoặc một giai đoạn không.

Không chỉ so sánh hai mean score riêng rồi bỏ qua việc chúng được tính trên các split khác nhau.

## 8. Kiểm định thống kê khi so sánh mô hình

Một kiểm định thống kê cần giả định về cách lấy mẫu và tính phụ thuộc. Không phải cứ có nhiều fold score là có thể dùng paired t-test thông thường.

### 8.1. Vì sao t-test ngây thơ có thể sai?

Các fold trong K-fold CV dùng những tập train chồng lấn lớn. Các repeats cũng dùng lại cùng các quan sát. Do đó các score/chênh lệch không độc lập như những mẫu được lấy ngẫu nhiên độc lập từ quần thể.

Dùng \(s/\sqrt{KR}\) mà bỏ qua phụ thuộc có thể làm standard error quá nhỏ, p-value quá lạc quan và tăng false positive.

### 8.2. Corrected resampled t-test

Một cách hiệu chỉnh thường được thảo luận là corrected resampled t-test, có tính đến tỷ lệ giữa kích thước validation và train. Với \(m\) lần đánh giá, độ lệch chuẩn mẫu của paired differences là \(s_d\), tỷ lệ test/train là \(n_{test}/n_{train}\), một dạng ước lượng phương sai hiệu chỉnh:

\[
\widehat{Var}(\bar d)
\approx
\left(\frac{1}{m}+\frac{n_{test}}{n_{train}}\right)s_d^2.
\]

Sau đó thống kê t được tính từ mean difference chia căn phương sai hiệu chỉnh, với bậc tự do xấp xỉ \(m-1\).

Đây là xấp xỉ dựa trên giả định của phương pháp, không phải cách sửa hoàn hảo cho mọi thiết kế repeated CV. Cần nêu rõ phương pháp và giả định khi báo cáo.

### 8.3. 5x2 cross-validation

5x2 CV tạo 5 lần chia ngẫu nhiên thành hai nửa, mỗi lần chạy hai hướng train/test hoán đổi. Một số kiểm định được thiết kế dựa trên chênh lệch của 5 lần lặp này nhằm xử lý phụ thuộc theo cách riêng.

Phương pháp này hữu ích trong một số bài toán so sánh hai thuật toán nhưng tốn kém và không thay thế split theo nhóm/thời gian khi dữ liệu có cấu trúc.

### 8.4. Nhiều mô hình và multiple comparisons

Nếu thử hàng chục mô hình, feature set và hyperparameter rồi chỉ báo cặp tốt nhất, xác suất thấy một khác biệt có vẻ đáng kể do ngẫu nhiên tăng lên.

Cần:

- Xác định trước so sánh chính nếu có thể.
- Dùng nested CV hoặc test độc lập để đánh giá toàn bộ quy trình lựa chọn.
- Điều chỉnh multiple comparisons khi thực hiện nhiều kiểm định.
- Báo effect size và uncertainty, không chỉ p-value.
- Tránh chọn phương pháp kiểm định sau khi nhìn kết quả để tạo kết luận mong muốn.

## 9. Repeated CV không thay thế nested CV

Repeated CV có thể được dùng để ước lượng hiệu năng cho một cấu hình cố định hoặc để khảo sát độ ổn định. Nhưng nếu dùng cùng repeated CV để thử nhiều hyperparameter rồi báo score tốt nhất, kết quả có thể bị lạc quan do selection bias.

Nested CV chia thành hai vòng:

- Inner CV: chọn hyperparameter, feature hoặc mô hình.
- Outer CV: đánh giá quy trình lựa chọn trên fold chưa tham gia inner loop.

Có thể lặp lại outer CV để đánh giá độ biến thiên của toàn bộ quy trình. Chi phí sẽ cao, nhưng câu hỏi được trả lời khác với việc lặp CV cho một cấu hình đã cố định.

Nếu có một test set độc lập đủ đại diện, có thể dùng validation/CV để lựa chọn và chỉ dùng test sau khi khóa cấu hình cuối cùng.

## 10. Chọn splitter đúng với cấu trúc dữ liệu

### 10.1. Classification độc lập

Dùng RepeatedStratifiedKFold khi mỗi mẫu có thể xem là độc lập và muốn giữ tỷ lệ lớp tương đối ổn định giữa fold.

### 10.2. Regression độc lập

Dùng RepeatedKFold khi mẫu có thể hoán đổi. Với target liên tục và phân phối lệch, cần kiểm tra target distribution trong từng fold. Có thể chia bin theo quantile để cân bằng phân phối target nếu điều đó phù hợp với mục tiêu, nhưng phải nêu rõ cách tạo bin và không dùng thông tin tương lai.

### 10.3. Dữ liệu theo nhóm

Nếu một khách hàng có nhiều giao dịch, một bệnh nhân có nhiều lần khám hoặc một thiết bị có nhiều bản ghi, các bản ghi cùng nhóm thường phụ thuộc.

Dùng GroupKFold/GroupShuffleSplit hoặc thiết kế group-based phù hợp. Không chia các dòng cùng group sang train và validation nếu mục tiêu là tổng quát hóa sang group mới.

Scikit-learn không cung cấp một RepeatedGroupKFold phổ quát như RepeatedKFold. Có thể lặp các group holdout với seed/nhóm khác nhau, hoặc tự xây splitter bảo đảm mỗi repeat giữ group nguyên vẹn và có coverage phù hợp. Phải kiểm tra group overlap ở mọi split.

### 10.4. Dữ liệu thời gian

Không dùng repeated random K-fold cho dự báo tương lai. Dùng expanding-window hoặc rolling-window validation:

<escape>
Split 1: [TRAIN PAST] [VALID FUTURE]
Split 2: [TRAIN MORE PAST] [VALID LATER]
Split 3: [TRAIN EVEN MORE] [VALID LATEST]
</escape>

Có thể lặp đánh giá trên nhiều forecast origins hoặc nhiều cửa sổ lịch sử. Các cửa sổ vẫn phụ thuộc theo thời gian, nên không xem chúng là mẫu độc lập.

### 10.5. Spatial và domain split

Nếu dữ liệu có tương quan không gian hoặc được thu từ nhiều site/domain, random CV có thể đặt các điểm lân cận hoặc cùng nguồn ở cả train và validation. Dùng block CV hoặc leave-one-domain/site-out khi mục tiêu là chuyển sang vùng/nguồn mới.

## 11. Độ biến thiên của metric phụ thuộc metric

Một mô hình có thể ổn định theo accuracy nhưng biến thiên mạnh theo recall lớp hiếm. Metric khác nhau phản ứng khác nhau với thành phần fold.

Nên xem:

- Classification: accuracy, macro-F1, per-class precision/recall, PR-AUC, ROC-AUC khi phù hợp.
- Regression: MAE, RMSE, R-squared và quantile absolute error.
- Ranking: NDCG@K, Recall@K hoặc metric phù hợp mục tiêu.
- Probability: log loss, Brier score và calibration.

Với metric không xác định nếu fold thiếu lớp hoặc target không biến thiên, cần xử lý rõ ràng. Không âm thầm thay giá trị lỗi bằng 0 rồi tính mean.

Nếu các fold có kích thước khác nhau, mean không trọng số của fold score có thể khác metric tính trên toàn bộ out-of-fold predictions. Cần xác định mục tiêu:

- Mean fold score: mỗi fold có trọng số như nhau.
- Pooled out-of-fold metric: gộp dự đoán out-of-fold rồi tính metric một lần, mỗi quan sát đóng góp theo metric đó.

Hai cách có thể khác nhau, nhất là với metric phi tuyến hoặc fold không cùng kích thước. Báo rõ cách tổng hợp.

## 12. Đọc độ biến thiên để chẩn đoán

### 12.1. Mean tốt, độ biến thiên nhỏ

Mô hình có hiệu năng tương đối ổn định qua các split đã thử. Vẫn cần kiểm tra tính đại diện của dataset và split với triển khai.

### 12.2. Mean tốt, độ biến thiên lớn

Mô hình có thể phụ thuộc vào nhóm mẫu cụ thể, lớp hiếm, kích thước dữ liệu hoặc random seed. Cần kiểm tra fold/repeat có score thấp và xác định thành phần mẫu gây khác biệt.

### 12.3. Mean thấp, độ biến thiên nhỏ

Mô hình có thể underfit, feature chưa đủ thông tin hoặc metric/mục tiêu chưa phù hợp. Thêm repeat không giải quyết nguyên nhân này.

### 12.4. Một vài fold rất thấp

Kiểm tra:

- Fold có tỷ lệ lớp hoặc target khác thường không?
- Có group/source/time period nào chỉ xuất hiện trong fold đó?
- Nhãn hoặc feature có vấn đề không?
- Mô hình có thất bại ở một phân khúc cụ thể?
- Preprocessing có fit đúng trong fold?

Không tự động loại fold thấp như outlier. Nó có thể đại diện cho nhóm triển khai quan trọng.

## 13. Ví dụ Python: repeated K-fold cho regression

Ví dụ dùng RepeatedKFold và Pipeline để mọi bước tiền xử lý được fit riêng trong từng fold. Giả sử dữ liệu là quan sát độc lập, không có group/time dependency.

~~~python
import numpy as np
import pandas as pd

from sklearn.linear_model import Ridge
from sklearn.model_selection import RepeatedKFold, cross_validate
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

pipeline = Pipeline([
    ("scale", StandardScaler()),
    ("model", Ridge(alpha=1.0)),
])

cv = RepeatedKFold(
    n_splits=5,
    n_repeats=10,
    random_state=42,
)

scores = cross_validate(
    pipeline,
    X,
    y,
    cv=cv,
    scoring={
        "mae": "neg_mean_absolute_error",
        "rmse": "neg_root_mean_squared_error",
        "r2": "r2",
    },
    return_train_score=True,
    n_jobs=-1,
)

results = pd.DataFrame({
    "mae": -scores["test_mae"],
    "rmse": -scores["test_rmse"],
    "r2": scores["test_r2"],
})

print(results.agg(["mean", "std", "median", "min", "max"]).T)

# Mỗi repeat gồm n_splits kết quả theo thứ tự splitter sinh ra.
results["repeat"] = np.arange(len(results)) // 5
repeat_summary = results.groupby("repeat")[["mae", "rmse", "r2"]].mean()
print("Repeat-level means:")
print(repeat_summary.agg(["mean", "std", "min", "max"]).T)
~~~

Độ lệch chuẩn ở bảng đầu là độ phân tán giữa fold scores. Độ lệch chuẩn của repeat-level means mô tả sự thay đổi của mean K fold giữa các lần phân hoạch. Cả hai đều là mô tả trên dataset hiện có, không tự động là confidence interval cho hiệu năng triển khai.

## 14. Ví dụ Python: repeated stratified CV cho classification

Với classification mất cân bằng, RepeatedStratifiedKFold giữ tỷ lệ lớp gần nhau giữa các fold nếu số mẫu cho phép.

~~~python
import numpy as np
import pandas as pd

from sklearn.linear_model import LogisticRegression
from sklearn.metrics import make_scorer, f1_score
from sklearn.model_selection import RepeatedStratifiedKFold, cross_validate
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

pipeline = Pipeline([
    ("scale", StandardScaler()),
    ("model", LogisticRegression(
        max_iter=2000,
        class_weight="balanced",
        random_state=42,
    )),
])

cv = RepeatedStratifiedKFold(
    n_splits=5,
    n_repeats=8,
    random_state=42,
)

scores = cross_validate(
    pipeline,
    X,
    y,
    cv=cv,
    scoring={
        "macro_f1": make_scorer(f1_score, average="macro"),
        "balanced_accuracy": "balanced_accuracy",
    },
    n_jobs=-1,
)

summary = pd.DataFrame({
    "macro_f1": scores["test_macro_f1"],
    "balanced_accuracy": scores["test_balanced_accuracy"],
})
print(summary.agg(["mean", "std", "median", "min", "max"]).T)
~~~

Trước khi chạy, kiểm tra số mẫu của từng lớp có đủ cho số fold hay không. Với các nhóm/khách hàng lặp lại hoặc dữ liệu theo thời gian, không dùng splitter này nếu nó làm các bản ghi phụ thuộc rơi vào cả train và validation.

## 15. Ví dụ Python: so sánh hai mô hình trên cùng splits

Ví dụ dưới đây dùng cùng một danh sách split cho hai mô hình, sau đó tính paired difference theo từng fold. Metric là negative MAE theo quy ước scikit-learn, nên đổi dấu để báo MAE và tính \(MAE_B-MAE_A\); giá trị dương nghĩa mô hình A có MAE thấp hơn.

~~~python
import numpy as np
import pandas as pd

from sklearn.linear_model import Ridge
from sklearn.model_selection import RepeatedKFold, cross_validate
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

cv = RepeatedKFold(
    n_splits=5,
    n_repeats=10,
    random_state=17,
)
splits = list(cv.split(X, y))

models = {
    "ridge_weak": make_pipeline(StandardScaler(), Ridge(alpha=0.1)),
    "ridge_strong": make_pipeline(StandardScaler(), Ridge(alpha=10.0)),
}

mae_by_model = {}
for name, estimator in models.items():
    result = cross_validate(
        estimator,
        X,
        y,
        cv=splits,
        scoring="neg_mean_absolute_error",
        n_jobs=-1,
    )
    mae_by_model[name] = -result["test_score"]

comparison = pd.DataFrame(mae_by_model)
comparison["mae_b_minus_a"] = (
    comparison["ridge_strong"] - comparison["ridge_weak"]
)
comparison["repeat"] = np.arange(len(comparison)) // 5

print("Fold-level paired differences:")
print(comparison["mae_b_minus_a"].agg(["mean", "std", "median", "min", "max"]))
print("Repeat-level mean differences:")
print(comparison.groupby("repeat")["mae_b_minus_a"].mean().agg(
    ["mean", "std", "min", "max"]
))
~~~

Ví dụ này mô tả chênh lệch trên cùng các split. Không dùng standard deviation chia căn số fold để tuyên bố paired t-test độc lập; các fold và repeats phụ thuộc do dùng lại cùng dataset và train sets chồng lấn. Nếu cần kiểm định, chọn phương pháp hiệu chỉnh phù hợp và báo giả định.

## 16. Cách báo cáo repeated CV

Một báo cáo nên có:

1. Dataset size, số lớp/nhóm và thời gian thu thập.
2. Splitter chính xác: K, R, shuffle, seed, stratification/group/time rule.
3. Pipeline và metric.
4. Mean và standard deviation fold-level.
5. Mean và độ phân tán repeat-level nếu hữu ích.
6. Median, quantile hoặc range khi phân phối lệch.
7. Kết quả theo lớp/segment hoặc thời gian.
8. Paired difference nếu so sánh mô hình.
9. Giới hạn về phụ thuộc giữa folds và khả năng đại diện.
10. Kết quả trên test độc lập nếu có.

Ví dụ cách viết:

> Với 5-fold CV lặp 10 lần trên dữ liệu quan sát độc lập, mô hình đạt macro-F1 trung bình 0,842; độ lệch chuẩn giữa 50 fold scores là 0,018. Trung bình theo 10 repeats có độ lệch chuẩn 0,006. Kết quả mô tả độ biến thiên theo phân hoạch trên dataset này; các fold không độc lập và không được diễn giải như 50 lần thử độc lập.

Không chỉ báo cáo mean ± SD mà bỏ mất thiết kế split. Cùng một con số có thể mang ý nghĩa rất khác nếu dùng random, group hoặc time split.

## 17. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ chạy một split | Không thấy độ nhạy với phân hoạch | Dùng repeated CV khi giả định dữ liệu cho phép |
| Chọn kết quả tốt nhất trong nhiều repeats | Optimistic selection bias | Báo phân phối và quy trình lựa chọn rõ |
| Gọi SD fold là confidence interval | Diễn giải sai độ bất định | Phân biệt variability và inferential uncertainty |
| Dùng t-test thường trên mọi fold score | P-value quá lạc quan do phụ thuộc | Dùng phương pháp hiệu chỉnh hoặc báo mô tả |
| Dùng random CV cho time series | Leakage tương lai | Rolling/expanding time split |
| Dùng stratification thay cho group split | Cùng entity xuất hiện ở cả hai phía | Group-aware split |
| Tăng repeats để xử lý leakage | Lặp lại sai thiết kế nhiều lần | Sửa split và pipeline trước |
| Fit preprocessing trước CV | Validation leakage | Đặt preprocessing trong Pipeline |
| Chỉ báo metric trung bình | Che giấu fold/segment thất bại | Xem phân phối và per-group metrics |
| Tuning trên CV rồi báo cùng CV score | Overfit quá trình lựa chọn | Nested CV hoặc test độc lập |
| So hai mô hình trên split khác nhau | Nhiễu do partition lẫn vào chênh lệch | Dùng cùng split và paired differences |
| Bỏ fold thiếu lớp hoặc metric undefined mà không ghi | Báo cáo bị thiên lệch | Xác định quy tắc trước và báo số fold hợp lệ |

## 18. Quy trình thực hành

1. Xác định mục tiêu tổng quát hóa: mẫu mới, entity mới, thời gian mới hay domain mới.
2. Kiểm tra cấu trúc phụ thuộc giữa các quan sát.
3. Chọn splitter phù hợp: KFold, stratified, group, time hoặc spatial.
4. Xác định K và R theo kích thước dữ liệu, metric và ngân sách tính toán.
5. Đưa preprocessing và feature selection vào pipeline.
6. Chạy repeated CV với seed và cấu hình được ghi lại.
7. Tổng hợp fold-level và repeat-level metrics.
8. Xem phân phối score, fold thấp và metric theo segment.
9. So sánh mô hình trên cùng splits bằng paired differences.
10. Dùng nested CV nếu cần đánh giá cả quá trình tuning.
11. Nếu cần kiểm định, chọn phương pháp xử lý phụ thuộc và multiple comparisons.
12. Khóa mô hình, đánh giá test độc lập và báo rõ giới hạn.

## 19. Bài tập thực hành

### Bài tập 1 — Đọc độ biến thiên

Một mô hình classification được đánh giá bằng 5-fold CV lặp 8 lần. Mean macro-F1 là 0,84; standard deviation giữa 40 fold scores là 0,05. Một mô hình khác có mean 0,83 và SD 0,015.

1. Mô hình nào có mean score cao hơn?
2. Mô hình nào ổn định hơn theo fold scores?
3. Vì sao chưa đủ cơ sở để kết luận mô hình thứ nhất tốt hơn?
4. Cần xem thêm thông tin gì trước khi chọn?

### Bài tập 2 — Tính số lần fit

Một nhóm dùng 10-fold CV lặp 6 lần cho 4 cấu hình mô hình.

1. Mỗi cấu hình cần bao nhiêu lượt fit?
2. Tổng cộng có bao nhiêu lượt fit nếu chưa tính tuning lồng nhau?
3. Nếu tăng lên 10 repeats, chi phí fit thay đổi thế nào?

### Bài tập 3 — Chọn splitter

Một dataset có 5.000 giao dịch từ 400 khách hàng. Mục tiêu là dự đoán giao dịch của khách hàng mới chưa xuất hiện trong train.

1. Vì sao RepeatedStratifiedKFold theo dòng không phù hợp?
2. Nên dùng chiến lược split nào?
3. Cần kiểm tra điều kiện nào ở mỗi fold?

### Bài tập 4 — Dữ liệu thời gian

Một mô hình dự báo doanh thu tháng tiếp theo có dữ liệu từ tháng 1/2022 đến tháng 12/2025.

1. Vì sao repeated random K-fold có thể tạo leakage?
2. Đề xuất expanding-window validation.
3. Có thể lặp đánh giá theo cách nào mà vẫn giữ thứ tự thời gian?

### Bài tập 5 — So sánh paired

Trên cùng 10 split, mô hình A có MAE thấp hơn mô hình B ở 7 split, nhưng MAE trung bình chỉ thấp hơn 0,2 đơn vị.

1. Vì sao paired differences hữu ích hơn so sánh hai mean riêng?
2. Cần xác định 0,2 có ý nghĩa thực tế bằng cách nào?
3. Vì sao không thể mặc định dùng paired t-test trên 10 split như 10 quan sát độc lập?

### Bài tập 6 — Lựa chọn mô hình sau tuning

Một nhóm thử 100 cấu hình trên cùng repeated CV và chọn cấu hình có mean score cao nhất để báo cáo như hiệu năng tổng quát hóa.

1. Rủi ro thống kê nào có thể xuất hiện?
2. Nested CV giải quyết vấn đề gì?
3. Vai trò của test set độc lập là gì?

## 20. Gợi ý tự đối chiếu

### Đáp án Bài tập 1

Mô hình thứ nhất có mean cao hơn (0,84 so với 0,83), nhưng SD 0,05 lớn hơn nhiều so với 0,015 nên kết quả biến thiên mạnh hơn giữa fold. Chưa thể kết luận vì cần paired differences trên cùng splits, phân phối score, metric theo lớp, mức cải thiện có ý nghĩa nghiệp vụ và độ bất định phù hợp. Cũng cần xác minh splitter phản ánh đúng cách triển khai.

### Đáp án Bài tập 2

Mỗi cấu hình cần \(10\times6=60\) lượt fit. Bốn cấu hình cần \(4\times60=240\) lượt fit, chưa tính các bước tuning hoặc mô hình khác. Tăng lên 10 repeats làm mỗi cấu hình cần 100 lượt fit, tăng 40 lượt, tức chi phí phần CV tăng theo tỷ lệ 10/6 nếu thời gian mỗi fit tương đương.

### Đáp án Bài tập 3

RepeatedStratifiedKFold có thể đưa giao dịch của cùng khách hàng vào cả train và validation, làm mô hình nhận diện đặc trưng riêng của khách hàng thay vì tổng quát hóa sang khách hàng mới. Dùng GroupKFold hoặc group holdout theo customer ID. Kiểm tra không có customer ID giao nhau, mỗi fold có đủ nhóm/lớp cần thiết và phân phối nhóm không quá lệch.

### Đáp án Bài tập 4

Random K-fold có thể dùng tháng tương lai để train trong khi tháng quá khứ ở validation, tạo đánh giá không đúng hướng dự báo. Expanding window: train 2022–2023, validate một phần 2024; sau đó train 2022–2024, validate đầu 2025; tiếp tục mở rộng train và validate các tháng sau. Lặp trên nhiều forecast origins hoặc nhiều cửa sổ test tương lai, không xáo trộn thời gian.

### Đáp án Bài tập 5

Paired differences loại bớt ảnh hưởng của độ khó khác nhau giữa các split vì A và B được đo trên cùng validation fold. Cần so 0,2 với tolerance nghiệp vụ, chi phí lỗi và độ biến thiên của chênh lệch. Các split dùng chung dữ liệu và train sets chồng lấn nên 10 difference không mặc định độc lập; kiểm định cần điều chỉnh hoặc chỉ báo mô tả.

### Đáp án Bài tập 6

Thử nhiều cấu hình rồi chọn max score trên cùng CV gây multiple-comparison/selection bias: cấu hình tốt nhất có thể được chọn vì may mắn trên các fold đó. Nested CV đặt tuning trong inner loop và đánh giá quy trình lựa chọn ở outer loop. Test độc lập cung cấp đánh giá cuối cùng sau khi khóa mọi lựa chọn, miễn là không tiếp tục dùng test để chỉnh mô hình.

## 21. Checklist trước khi báo cáo repeated CV

- [ ] Đã xác định mục tiêu tổng quát hóa: mẫu mới, nhóm mới, thời gian mới hay domain mới.
- [ ] Đã kiểm tra phụ thuộc giữa các quan sát.
- [ ] Đã chọn splitter phù hợp với classification/regression/group/time/spatial.
- [ ] Đã ghi K, R, shuffle, random seed và quy tắc stratification.
- [ ] Đã kiểm tra số mẫu/lớp/nhóm trong từng fold.
- [ ] Đã đưa preprocessing và feature selection vào pipeline.
- [ ] Đã dùng cùng splits khi so sánh mô hình.
- [ ] Đã báo mean và SD fold-level.
- [ ] Đã xem repeat-level means, median và quantiles khi cần.
- [ ] Đã phân tích fold thấp và metric theo lớp/segment.
- [ ] Đã phân biệt variability với confidence interval.
- [ ] Đã tránh t-test ngây thơ trên các fold phụ thuộc.
- [ ] Đã xử lý multiple comparisons khi thử nhiều cấu hình.
- [ ] Đã dùng nested CV hoặc test độc lập để đánh giá quá trình lựa chọn.
- [ ] Đã khóa cấu hình trước khi đánh giá test cuối.
- [ ] Đã ghi version dữ liệu, pipeline, seed và metric.

**Repeated cross-validation giúp nhìn thấy mô hình nhạy đến đâu với cách chia dữ liệu.** Hãy báo cả hiệu năng trung bình và độ phân tán, so sánh các mô hình trên cùng split, đồng thời tôn trọng sự phụ thuộc giữa folds và repeats. Quan trọng nhất là chọn splitter theo mục tiêu triển khai: random repeated CV chỉ phù hợp khi các quan sát có thể hoán đổi; dữ liệu nhóm, thời gian hoặc không gian cần thiết kế riêng. Repeated CV là công cụ đánh giá độ ổn định trên dữ liệu hiện có, không thay thế test độc lập và không bảo đảm mô hình sẽ tổng quát hóa sang một phân phối khác.
