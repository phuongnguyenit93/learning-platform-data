# Tránh tối ưu quá mức vào tập validation

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao lặp lại việc chọn mô hình trên cùng validation set có thể làm đánh giá lạc quan.
2. Phân biệt overfitting tham số mô hình với overfitting trong quá trình model selection.
3. Mô tả winner's curse và ảnh hưởng của số lần thử hyperparameter.
4. Thiết kế vai trò train, validation và test để tách huấn luyện, lựa chọn và đánh giá cuối.
5. Sử dụng cross-validation và nested cross-validation để ước lượng hiệu suất của quy trình tìm kiếm.
6. Chọn splitter phù hợp với dữ liệu IID, dữ liệu theo thời gian hoặc dữ liệu có nhóm.
7. Hiểu vì sao grid search, random search và Bayesian optimization đều có thể overfit validation.
8. Kiểm soát việc chọn feature, threshold, checkpoint và metric trên cùng validation data.
9. Áp dụng nguyên tắc một độ lệch chuẩn (one-standard-error rule) như một heuristic chọn mô hình gọn hơn.
10. Xây dựng quy trình tìm siêu tham số có ngân sách, nhật ký và đánh giá cuối có thể tái lập.

Bài thuộc chương **Tìm siêu tham số** của module **AI_MACHINE_LEARNING**. Validation set được dùng để lựa chọn hyperparameter, feature, threshold và checkpoint. Mỗi lần xem kết quả rồi thay đổi quyết định, ta lại đưa thêm thông tin từ validation vào quá trình phát triển. Sau nhiều lần thử, mô hình được chọn có thể phù hợp với nhiễu riêng của validation set. Khi đó, validation score cao không còn là ước lượng khách quan về hiệu suất trên dữ liệu mới. Mục tiêu của bài là thiết kế quy trình tìm kiếm để giảm hiện tượng này.

## 1. Validation set dùng để làm gì?

Trong học có giám sát, dữ liệu thường được chia thành ba phần:

- **Training set:** dùng để fit tham số của mô hình và các bước preprocessing được học từ dữ liệu.
- **Validation set:** dùng để chọn mô hình, hyperparameter, feature, threshold hoặc checkpoint.
- **Test set:** dùng để đánh giá cuối sau khi đã khóa toàn bộ quyết định phát triển.

Ví dụ:

1. Huấn luyện Logistic Regression với nhiều giá trị regularization.
2. Đo F1 trên validation.
3. Chọn giá trị regularization có F1 cao nhất.
4. Đánh giá mô hình đã chọn trên test holdout.

Validation giúp so sánh các phương án trong quá trình phát triển. Vì kết quả validation ảnh hưởng đến lựa chọn tiếp theo, nó dần trở thành một phần của quá trình học ở cấp độ model selection.

## 2. Hai loại overfitting cần phân biệt

### Overfitting tham số mô hình

Mô hình học quá sát dữ liệu training:

- Training loss rất thấp.
- Validation loss cao hơn đáng kể.
- Mô hình có thể ghi nhớ nhiễu hoặc đặc điểm riêng của training set.

### Overfitting trong model selection

Mỗi mô hình riêng lẻ có thể được regularize tốt, nhưng ta thử quá nhiều cấu hình và chọn cấu hình có validation score cao nhất:

- Mỗi lần thử tạo một score chịu nhiễu lấy mẫu.
- Cấu hình có score cao nhất thường được lợi từ nhiễu dương.
- Validation score của cấu hình được chọn có xu hướng lạc quan.

Đây là hiện tượng overfitting vào validation hoặc adaptive overfitting. Tăng regularization cho mô hình không tự giải quyết được vấn đề nếu quá trình tìm kiếm vẫn liên tục khai thác cùng một validation set.

## 3. Vì sao chọn điểm cao nhất tạo ra thiên lệch?

Giả sử cấu hình thứ \(j\) có hiệu suất thật \(S_j\), nhưng score đo trên validation là:

\[
\hat S_j=S_j+\epsilon_j,
\]

trong đó \(\epsilon_j\) là nhiễu do cách lấy mẫu validation và các yếu tố ngẫu nhiên.

Nếu thử \(m\) cấu hình rồi chọn cấu hình có score lớn nhất:

\[
\hat S_{best}=\max_{1\le j\le m}\hat S_j,
\]

thì cấu hình được chọn có xu hướng mang nhiễu dương. Do đó:

\[
E[\hat S_{best}-S_{best}]
\]

có thể lớn hơn 0, đặc biệt khi các cấu hình có hiệu suất thật gần nhau và số lần thử lớn.

### Ví dụ

Thử 30 cấu hình trên cùng một validation set nhỏ. F1 quan sát được lần lượt dao động quanh 0,82. Một cấu hình đạt 0,87 và được chọn. Sau khi triển khai, F1 trên dữ liệu mới chỉ khoảng 0,82. Chênh lệch có thể đến từ việc cấu hình được chọn đã khớp với các mẫu validation thuận lợi.

Điểm 0,87 không nhất thiết sai về mặt tính toán; nó bị diễn giải quá mức như thể là hiệu suất tổng quát hóa.

## 4. Số lần thử càng nhiều, nguy cơ chọn may mắn càng lớn

Mỗi quyết định dựa trên validation đều có thể khai thác nhiễu:

- Thử thêm hyperparameter.
- Thêm một loại mô hình.
- Đổi preprocessing.
- Chọn feature sau khi xem score.
- Thay threshold.
- Chọn checkpoint tốt nhất.
- Chọn seed tốt nhất.
- Chọn metric hoặc subgroup thuận lợi để báo cáo.

Không chỉ số lần chạy thuật toán tìm kiếm mới được tính. Các thử nghiệm thủ công và quyết định sau khi quan sát kết quả cũng góp phần tạo selection bias.

### Số cấu hình hiệu dụng

Các cấu hình thường tương quan: hai giá trị hyperparameter gần nhau có thể tạo dự đoán gần giống nhau. Vì vậy, số lần thử thực tế không đồng nhất đơn giản với số cấu hình độc lập.

Tuy nhiên, không nên dùng tương quan giữa các cấu hình làm lý do bỏ qua rủi ro. Cách an toàn là ghi lại toàn bộ quá trình tìm kiếm và giữ một tầng đánh giá độc lập.

## 5. Validation set nhỏ làm lựa chọn kém ổn định

Metric trên validation là một ước lượng từ mẫu hữu hạn. Khi validation nhỏ:

- Metric có phương sai lớn.
- Một vài mẫu có thể làm thay đổi thứ hạng mô hình.
- Subgroup hiếm có thể không xuất hiện đủ.
- Threshold hoặc hyperparameter được chọn dễ thay đổi giữa các lần chia.

Tăng số cấu hình thử trên validation nhỏ có thể khiến winner's curse nghiêm trọng hơn.

### Cách xử lý

- Thu thập thêm dữ liệu validation đại diện nếu có thể.
- Dùng cross-validation khi dữ liệu hạn chế và cấu trúc dữ liệu cho phép.
- Báo khoảng bất định hoặc độ dao động qua các fold/split.
- Giảm số quyết định được tune trên cùng một tập.
- Ưu tiên metric phù hợp với kích thước lớp và mục tiêu nghiệp vụ.

Không có một kích thước validation tối thiểu đúng cho mọi bài toán. Cần xét độ hiếm của lớp, độ biến động metric và mức chênh lệch cần phát hiện.

## 6. Không dùng test set để thay validation

Test set phải được giữ ngoài quá trình lựa chọn. Nếu xem test score rồi thay đổi:

- Hyperparameter.
- Feature.
- Kiến trúc.
- Threshold.
- Quy tắc hậu xử lý.
- Checkpoint.

thì test đã trở thành một phần của quá trình phát triển. Khi đó, kết quả test không còn là đánh giá độc lập.

### Quy tắc thực hành

1. Dùng validation hoặc inner cross-validation để lựa chọn.
2. Khóa pipeline và cấu hình.
3. Fit mô hình cuối theo quy trình đã định.
4. Đánh giá trên test đúng một lần cho báo cáo xác nhận cuối.
5. Nếu đã dùng test để ra quyết định, cần một tập holdout mới hoặc một thiết kế đánh giá độc lập khác.

Việc chạy lại test để kiểm tra lỗi kỹ thuật có thể cần thiết, nhưng không được dùng kết quả đó để tiếp tục tối ưu mà vẫn gọi test là độc lập.

## 7. Quy trình train/validation/test

Một holdout protocol cơ bản:

1. Xác định đơn vị lấy mẫu và mục tiêu triển khai.
2. Chia dữ liệu thành train, validation và test.
3. Fit preprocessing và mô hình trên train.
4. Chọn hyperparameter bằng validation.
5. Chốt mọi lựa chọn dựa trên validation.
6. Có thể fit lại mô hình với cấu hình đã chọn trên train cộng validation.
7. Đánh giá mô hình cuối trên test holdout.

Khi fit lại trên train cộng validation, không tiếp tục dùng test để điều chỉnh. Test chỉ đánh giá quy trình cuối đã khóa.

### Lưu ý về preprocessing

Imputer, scaler, encoder, feature selector và các phép biến đổi có tham số phải được fit trong training partition của từng lần đánh giá. Đưa preprocessing vào Pipeline giúp tránh việc validation/test ảnh hưởng đến thống kê được học.

## 8. Cross-validation cho lựa chọn hyperparameter

K-fold cross-validation chia dữ liệu thành \(K\) folds:

1. Dùng \(K-1\) folds để fit.
2. Dùng fold còn lại để đánh giá.
3. Lặp đến khi mỗi fold được dùng làm validation một lần.
4. Tổng hợp score qua các folds.

Với cấu hình \(\lambda\), score trung bình:

\[
\bar S(\lambda)=
\frac{1}{K}\sum_{k=1}^{K}S_k(\lambda).
\]

Cross-validation giúp giảm phụ thuộc vào một lần chia holdout và tận dụng dữ liệu hiệu quả hơn. Tuy nhiên, nếu thử nhiều cấu hình rồi chọn score CV tốt nhất, score tốt nhất vẫn chịu selection bias.

Cross-validation là công cụ đánh giá và lựa chọn tốt hơn trong nhiều tình huống, nhưng tự nó không tạo ra một test độc lập cho kết quả đã chọn.

## 9. Nested cross-validation

Nested CV dùng hai vòng đánh giá:

- **Inner CV:** chọn hyperparameter.
- **Outer CV:** đánh giá hiệu suất của quy trình lựa chọn trên dữ liệu chưa tham gia inner search.

### Quy trình

1. Chia dữ liệu thành các outer folds.
2. Với mỗi outer fold, giữ một phần làm outer-test.
3. Chạy hyperparameter search bằng inner CV chỉ trên outer-train.
4. Chọn cấu hình tốt nhất theo inner score.
5. Fit cấu hình đó trên toàn bộ outer-train.
6. Đánh giá một lần trên outer-test.
7. Lặp qua các outer folds.
8. Tổng hợp outer scores.

Outer scores ước lượng khả năng tổng quát của **quy trình tìm kiếm và fit mô hình**, không phải score validation của cấu hình thắng trong inner search.

### Ưu điểm

- Tách model selection khỏi evaluation.
- Giảm thiên lệch do chọn cấu hình trên cùng dữ liệu dùng để báo cáo.
- Phù hợp khi dữ liệu không đủ lớn để dành riêng một validation set lớn.

### Hạn chế

- Tốn tài nguyên vì search được lặp lại ở mỗi outer fold.
- Cần splitter đúng với dữ liệu.
- Kết quả vẫn có độ bất định do số fold và mẫu.
- Không phải bảo đảm rằng mô hình cuối sẽ đạt đúng outer mean.

## 10. Chọn splitter đúng với cấu trúc dữ liệu

Random K-fold chỉ phù hợp khi giả định quan sát độc lập và cùng phân phối là hợp lý.

| Cấu trúc dữ liệu | Splitter nên xem xét |
|---|---|
| Phân loại IID | StratifiedKFold |
| Hồi quy IID | KFold |
| Nhiều hàng thuộc cùng entity | GroupKFold hoặc GroupShuffleSplit |
| Dự đoán tương lai | TimeSeriesSplit hoặc rolling-origin |
| Dữ liệu có cả thời gian và group | Split kết hợp theo thời điểm và entity |
| Dữ liệu địa lý | Spatial block hoặc leave-region-out |

Nếu inner CV dùng random split trong khi outer evaluation là temporal split, quy trình lựa chọn có thể tối ưu theo mục tiêu không khớp với triển khai.

Mọi bước chia trong nested CV phải phản ánh câu hỏi thực tế: dự đoán cho quan sát mới, entity mới, thời điểm tương lai hay domain mới.

## 11. Grid search, random search và Bayesian optimization

Các thuật toán tìm kiếm khác nhau về cách đề xuất cấu hình, nhưng đều có thể overfit vào tín hiệu validation.

### Grid search

Thử mọi tổ hợp trong một lưới đã định:

- Dễ tái lập.
- Dễ giải thích.
- Có thể tốn kém khi số hyperparameter lớn.
- Có thể lãng phí lần thử ở vùng ít hứa hẹn.

### Random search

Lấy mẫu ngẫu nhiên từ không gian hyperparameter:

- Thường khám phá hiệu quả hơn grid khi chỉ một vài chiều quan trọng.
- Dễ giới hạn ngân sách.
- Kết quả phụ thuộc random seed và phân phối lấy mẫu.

### Bayesian optimization

Dùng mô hình surrogate để chọn cấu hình tiếp theo dựa trên các lần thử trước:

- Có thể giảm số lần đánh giá đắt đỏ.
- Khai thác lịch sử search.
- Có thể thích nghi mạnh với validation feedback.
- Vẫn tối ưu score validation và do đó không tự loại bỏ selection bias.

### Kết luận

Chọn thuật toán search giúp dùng ngân sách hiệu quả hơn, nhưng không thay thế validation protocol. Dù dùng grid, random hay Bayesian optimization, vẫn cần một tầng đánh giá độc lập như nested CV hoặc test holdout.

## 12. Giới hạn ngân sách tìm kiếm

Trước khi chạy search, xác định:

- Không gian hyperparameter.
- Số cấu hình tối đa hoặc thời gian tối đa.
- Primary metric.
- Splitter và random seeds.
- Điều kiện dừng.
- Tiêu chí chọn cấu hình khi score gần nhau.

Một search không giới hạn dễ tạo ra nhiều cơ hội khai thác nhiễu validation. Tăng số lần thử chỉ vì score chưa đạt mong muốn cũng có thể làm validation ngày càng bị overfit.

### Ghi lại toàn bộ thử nghiệm

Nên lưu:

- Mã cấu hình.
- Hyperparameter.
- Feature set và preprocessing.
- Split/fold.
- Seed.
- Training score và validation score.
- Thời gian chạy.
- Trạng thái hoàn thành/lỗi.

Không chỉ lưu cấu hình thắng. Nhật ký đầy đủ giúp biết kết quả đã được chọn từ bao nhiêu phương án.

## 13. Chọn mô hình đơn giản khi score gần nhau

Nếu hai cấu hình có score gần nhau, mô hình phức tạp hơn chưa chắc đáng chọn.

Có thể ưu tiên:

- Ít feature hơn.
- Ít tham số hơn.
- Ít phụ thuộc vào preprocessing phức tạp.
- Dễ giải thích và giám sát.
- Latency và memory thấp hơn.
- Ít nhạy với seed hoặc split.

### One-standard-error rule

Một heuristic thường dùng là chọn mô hình đơn giản nhất có score nằm trong một standard error so với score tốt nhất:

\[
\bar S_{candidate}
\ge
\bar S_{best}-SE(\bar S_{best})
\]

đối với metric cần tối đa hóa. Với metric cần tối thiểu hóa, đổi chiều bất đẳng thức tương ứng.

Quy tắc này tránh chọn cấu hình phức tạp chỉ vì một chênh lệch nhỏ có thể nằm trong nhiễu ước lượng.

Đây là heuristic, không phải định lý bảo đảm generalization. Standard error tính từ folds có thể không phản ánh đầy đủ sự phụ thuộc giữa các folds; cần diễn giải thận trọng.

## 14. Chọn threshold cũng có thể overfit validation

Với mô hình phân loại, threshold quyết định cách chuyển xác suất thành nhãn.

Nếu thử nhiều threshold trên validation rồi chọn threshold có F1 cao nhất, ta cũng đang thực hiện model selection.

Các quyết định cần được xem như một phần của search:

- Threshold phân loại.
- Threshold cảnh báo.
- Top-k cutoff.
- Decision cost hoặc class weight.
- Quy tắc xử lý vùng confidence thấp.

Nếu threshold là một phần của sản phẩm, nó phải được chọn trong validation/inner CV và được khóa trước test. Không được điều chỉnh threshold sau khi xem test score.

## 15. Feature selection và preprocessing phải nằm trong vòng trong

Feature selection có thể khai thác nhãn. Nếu chọn feature trên toàn bộ dữ liệu rồi mới chạy cross-validation, thông tin từ validation fold đã lọt vào bước chọn feature.

Quy trình đúng:

1. Chia fold.
2. Fit imputer/scaler/selector trên phần train của fold.
3. Transform phần validation bằng các bước đã fit.
4. Fit estimator.
5. Đánh giá fold.

Trong scikit-learn, đặt selector và preprocessing trong Pipeline hoặc ColumnTransformer để chúng được fit lại trong mỗi fold.

Tương tự, không được chọn số lượng feature bằng cách xem outer-test hoặc test holdout.

## 16. Early stopping và việc xem validation nhiều lần

Early stopping theo dõi validation loss qua các epoch và giữ checkpoint tốt nhất. Đây là một dạng lựa chọn checkpoint dựa trên validation.

Nếu validation được kiểm tra hàng trăm epoch, checkpoint được chọn có thể tận dụng nhiễu của validation.

### Cách kiểm soát

- Đặt max epochs và patience trước.
- Dùng metric chính đã xác định.
- Không xem test trong quá trình early stopping.
- Nếu còn tune kiến trúc hoặc learning rate, đặt early stopping bên trong inner validation.
- Đánh giá checkpoint cuối bằng outer fold hoặc test holdout độc lập.

Early stopping có thể giảm overfitting tham số, nhưng bản thân việc chọn checkpoint vẫn là một quá trình model selection.

## 17. Repeated cross-validation và độ bất định

Repeated CV lặp lại K-fold với nhiều cách chia khác nhau. Nó giúp xem score nhạy thế nào với cách chia dữ liệu.

Tuy nhiên:

- Các lần lặp dùng lại nhiều quan sát.
- Training sets giữa các folds chồng lấp.
- Fold scores không phải các mẫu độc lập hoàn toàn.

Do đó, không nên lấy tất cả fold scores rồi áp dụng công thức standard error IID một cách máy móc. Hãy báo rõ splitter, số lần lặp và cách tổng hợp; nếu cần suy luận thống kê, dùng phương pháp phù hợp với cấu trúc phụ thuộc.

Repeated CV có thể hỗ trợ model selection, nhưng nếu chọn winner từ repeated CV rồi báo score đó như đánh giá cuối, selection bias vẫn tồn tại.

## 18. So sánh mô hình trên cùng dữ liệu

Khi hai mô hình được đánh giá trên cùng test units, score của chúng có cấu trúc paired. Chênh lệch:

\[
\Delta=S_A-S_B.
\]

Có thể dùng paired bootstrap để ước lượng khoảng bất định của \(\Delta\), lấy cùng indices cho hai mô hình.

Nếu dữ liệu có group, bootstrap theo group. Nếu dữ liệu chuỗi thời gian phụ thuộc, cân nhắc block bootstrap. Không được resample từng hàng như IID khi các hàng phụ thuộc.

Ngay cả khi CI của chênh lệch không chứa 0, cần xét:

- Độ lớn cải thiện.
- Chi phí inference.
- Latency và memory.
- Metric theo subgroup.
- Mức cải thiện tối thiểu có ý nghĩa thực tiễn.

## 19. Khi nào cần thêm một validation layer?

Với dự án nhỏ, train/validation/test holdout có thể đủ nếu validation chỉ được dùng cho một số quyết định có kiểm soát và test được giữ kín.

Khi có:

- Search space lớn.
- Nhiều model families.
- Nhiều feature selection decisions.
- Nhiều metric và subgroup.
- Nhiều lần xem validation và chỉnh thủ công.

thì nested CV hoặc một tập validation độc lập bổ sung có thể cần thiết.

Có thể phân chia:

- Inner validation: chọn hyperparameter/checkpoint.
- Model-selection validation: so sánh một số quy trình đã được tune.
- Test holdout: xác nhận cuối.

Không phải dự án nào cũng cần ba validation layers. Thêm nhiều tầng chia dữ liệu làm giảm số mẫu mỗi tầng và tăng chi phí. Thiết kế cần cân bằng độ tin cậy với lượng dữ liệu sẵn có.

## 20. Sau khi chọn xong, fit mô hình cuối như thế nào?

Sau khi đã chọn cấu hình bằng validation hoặc nested CV:

1. Khóa model family, hyperparameter, preprocessing, feature và threshold.
2. Fit lại pipeline với cấu hình đã chọn trên toàn bộ development data được phép dùng (thường train cộng validation).
3. Không dùng test để thay đổi pipeline.
4. Đánh giá mô hình cuối trên test holdout.
5. Lưu model artifact, cấu hình, data version và kết quả test.

Outer CV trong nested CV ước lượng hiệu suất của quy trình lựa chọn. Nó không tự chỉ ra một mô hình duy nhất để triển khai. Sau nested CV, có thể chạy search cuối trên toàn bộ development data rồi fit lại cấu hình được chọn; test holdout độc lập vẫn hữu ích để xác nhận nếu có.

## 21. Ví dụ Python: nested cross-validation

Ví dụ dùng Logistic Regression và StandardScaler. Scaling nằm trong Pipeline để mỗi fold chỉ học thống kê từ phần train của fold. GridSearchCV chạy bên trong từng outer fold.

~~~python
from sklearn.datasets import load_breast_cancer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import (
    GridSearchCV,
    StratifiedKFold,
    cross_validate,
)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

X, y = load_breast_cancer(return_X_y=True)

pipeline = make_pipeline(
    StandardScaler(),
    LogisticRegression(max_iter=3000),
)

param_grid = {
    "logisticregression__C": [0.01, 0.1, 1.0, 10.0],
    "logisticregression__class_weight": [None, "balanced"],
}

inner_cv = StratifiedKFold(
    n_splits=4,
    shuffle=True,
    random_state=11,
)
outer_cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=29,
)

search = GridSearchCV(
    estimator=pipeline,
    param_grid=param_grid,
    scoring="roc_auc",
    cv=inner_cv,
    refit=True,
)

outer_results = cross_validate(
    search,
    X,
    y,
    cv=outer_cv,
    scoring={
        "auc": "roc_auc",
        "accuracy": "accuracy",
    },
    return_estimator=True,
)

print("Outer AUC:", outer_results["test_auc"])
print("Mean outer AUC:", outer_results["test_auc"].mean())
print("Outer accuracy:", outer_results["test_accuracy"])

for fold, fitted_search in enumerate(outer_results["estimator"]):
    print(
        "Fold", fold,
        "selected parameters:", fitted_search.best_params_,
    )
~~~

Mỗi outer-test fold không tham gia GridSearchCV tương ứng. Mean outer AUC ước lượng hiệu suất của quy trình lựa chọn cấu hình trên dữ liệu tương tự. Ví dụ này giả định dữ liệu IID; nếu dữ liệu có thời gian hoặc group, thay cả inner và outer splitter bằng cách chia phù hợp.

## 22. Ví dụ Python: holdout protocol và test chỉ dùng cuối

Ví dụ sau tách test trước, dùng validation để chọn cấu hình trong một danh sách đã định, sau đó fit lại trên train cộng validation và đánh giá test. Danh sách cấu hình được giới hạn để minh họa một search budget nhỏ.

~~~python
import numpy as np

from sklearn.datasets import load_breast_cancer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

X, y = load_breast_cancer(return_X_y=True)

X_dev, X_test, y_dev, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    stratify=y,
    random_state=42,
)

X_train, X_valid, y_train, y_valid = train_test_split(
    X_dev,
    y_dev,
    test_size=0.25,
    stratify=y_dev,
    random_state=7,
)

candidate_C = [0.01, 0.1, 1.0, 10.0]
validation_scores = []

for C in candidate_C:
    model = make_pipeline(
        StandardScaler(),
        LogisticRegression(C=C, max_iter=3000),
    )
    model.fit(X_train, y_train)
    valid_probability = model.predict_proba(X_valid)[:, 1]
    score = roc_auc_score(y_valid, valid_probability)
    validation_scores.append(score)
    print("C:", C, "validation AUC:", score)

best_index = max(
    range(len(candidate_C)),
    key=lambda index: validation_scores[index],
)
best_C = candidate_C[best_index]
print("Selected C:", best_C)

# Refit after the configuration is locked.
X_final = np.concatenate([X_train, X_valid], axis=0)
y_final = np.concatenate([y_train, y_valid], axis=0)

final_model = make_pipeline(
    StandardScaler(),
    LogisticRegression(C=best_C, max_iter=3000),
)
final_model.fit(X_final, y_final)

# Test is evaluated only after all choices are fixed.
test_probability = final_model.predict_proba(X_test)[:, 1]
print("Final test AUC:", roc_auc_score(y_test, test_probability))
~~~

Điểm test chỉ có ý nghĩa xác nhận nếu không dùng nó để đổi cấu hình sau khi xem kết quả. Ví dụ này giữ test tách biệt khỏi quá trình chọn và chỉ dùng sau khi cấu hình đã được khóa.

## 23. Nhật ký và khả năng tái lập

Một experiment log tối thiểu nên lưu:

| Trường | Nội dung |
|---|---|
| experiment_id | Mã duy nhất của lần thử |
| model_family | Loại mô hình |
| hyperparameters | Toàn bộ cấu hình |
| preprocessing | Imputer, scaler, encoder, selector |
| feature_version | Phiên bản feature |
| split_id | Cách chia và fold |
| random_seed | Seed dùng cho lần thử |
| train_score | Metric trên train |
| validation_score | Metric dùng để lựa chọn |
| runtime | Thời gian và tài nguyên |
| status | Thành công, lỗi hoặc dừng sớm |

Lưu cả các lần thử thất bại và các cấu hình không được chọn. Điều này ngăn việc chỉ ghi lại winner và giúp kiểm toán số lần so sánh thực tế.

## 24. Những lỗi thường gặp

| Lỗi | Vì sao không tốt | Cách khắc phục |
|---|---|---|
| Thử cấu hình không giới hạn | Tăng cơ hội khai thác nhiễu validation | Đặt search budget trước |
| Chọn winner rồi báo validation score như test | Score bị selection bias | Dùng nested CV hoặc test holdout |
| Dùng test để sửa hyperparameter | Test trở thành validation | Giữ test kín đến cuối |
| Tối ưu nhiều metric rồi chỉ báo metric tốt nhất | Che giấu lựa chọn sau khi xem kết quả | Định trước primary metric |
| Chọn feature trước cross-validation | Validation fold ảnh hưởng feature selection | Đưa selector vào Pipeline/inner CV |
| Scale dữ liệu trước khi chia fold | Leakage thống kê | Fit preprocessing bên trong từng fold |
| Chọn threshold trên test | Test không còn độc lập | Chọn threshold trong validation |
| Chọn seed tốt nhất | Báo cáo hiệu suất của lần chạy may mắn | Báo nhiều seed theo protocol |
| Xem folds như các quan sát độc lập | Đánh giá sai độ bất định | Nêu rõ phụ thuộc giữa folds |
| Dùng random split cho chuỗi thời gian | Rò rỉ thông tin tương lai | Temporal split |
| Dùng inner/outer splitter không phù hợp | Search tối ưu sai mục tiêu triển khai | Chọn splitter theo time/group/domain |
| Early stopping rồi tiếp tục tune trên cùng validation | Nhiều quyết định khai thác cùng dữ liệu | Đặt early stopping trong inner loop |
| Chỉ lưu cấu hình thắng | Không biết số lần thử và selection path | Lưu toàn bộ experiment log |
| Chọn mô hình phức tạp vì chênh lệch rất nhỏ | Có thể đổi độ phức tạp lấy nhiễu | Cân nhắc one-standard-error rule |

## 25. Bài tập tự kiểm tra

Hãy tự giải trước khi xem gợi ý.

### Bài 1 — Winner's curse

Một nhóm thử 40 cấu hình trên cùng validation set. Cấu hình tốt nhất có AUC 0,93, còn phần lớn cấu hình nằm quanh 0,89.

1. Vì sao AUC 0,93 có thể lạc quan?
2. Cần làm gì để ước lượng hiệu suất tổng quát hóa?

### Bài 2 — Vai trò của test

Sau khi xem test AUC, nhóm quyết định đổi C từ 1 sang 10 và chạy test lại.

1. Test còn là đánh giá độc lập không?
2. Cần thay đổi quy trình ra sao?

### Bài 3 — Nested CV

Một nhóm chạy GridSearchCV trên toàn bộ dữ liệu rồi dùng cùng các CV scores để báo hiệu suất cuối.

Sai sót là gì? Mô tả vai trò của inner và outer CV.

### Bài 4 — Early stopping

Một neural network được đánh giá validation loss mỗi epoch trong 500 epoch và chọn checkpoint tốt nhất.

Vì sao đây cũng là model selection? Nêu cách giảm nguy cơ overfit validation.

### Bài 5 — Splitter

Dữ liệu gồm nhiều giao dịch từ cùng khách hàng và mục tiêu là dự đoán cho khách hàng mới.

Vì sao random K-fold có thể quá lạc quan? Nên dùng cách chia nào?

### Bài 6 — One-standard-error rule

Mô hình A có mean CV score 0,901; mô hình B đơn giản hơn có score 0,895. Standard error ước lượng của mô hình tốt nhất là 0,010.

Theo heuristic one-standard-error, có thể chọn B không? Vì sao?

### Bài 7 — Search budget

Một nhóm tăng search từ 50 lên 5.000 cấu hình sau khi validation score không tăng như kỳ vọng.

Nêu ba rủi ro và hai cách cải thiện quy trình.

### Gợi ý tự đối chiếu

1. Winner được chọn từ 40 score có nhiễu nên có thể được lợi từ noise dương. Dùng nested CV hoặc test holdout độc lập sau khi khóa quy trình.
2. Không. Test đã ảnh hưởng đến quyết định đổi C nên đã trở thành validation. Cần một holdout mới chưa được xem hoặc một đánh giá nested độc lập được thiết kế trước.
3. GridSearchCV đã chọn cấu hình dựa trên các CV scores đó, nên dùng chính chúng để báo hiệu suất cuối là lạc quan. Inner CV chọn cấu hình; outer CV đánh giá quy trình lựa chọn trên dữ liệu không tham gia inner search.
4. Chọn checkpoint tốt nhất trong 500 lần quan sát là một quá trình chọn. Đặt patience/max epochs trước, thực hiện early stopping bên trong inner loop và dùng outer/test độc lập để đánh giá.
5. Giao dịch của cùng khách hàng có thể chia sẻ thông tin và phụ thuộc. Dùng GroupKFold hoặc GroupShuffleSplit theo customer ID.
6. Ngưỡng một standard error là \(0,901-0,010=0,891\). B có 0,895 nên nằm trong vùng cho phép; nếu B đơn giản hơn, heuristic có thể ưu tiên B. Đây không phải bảo đảm thống kê tuyệt đối.
7. Rủi ro: winner's curse tăng, thời gian/tài nguyên tăng, dễ thử thủ công nhiều lựa chọn không ghi lại. Cải thiện: đặt search budget và primary metric trước; dùng nested CV hoặc holdout độc lập và lưu experiment log.

## 26. Checklist tránh overfit validation

| Hạng mục | Câu hỏi kiểm tra |
|---|---|
| Objective | Primary metric và tiêu chí lựa chọn đã được xác định chưa? |
| Search budget | Số lần thử hoặc thời gian tìm kiếm có giới hạn không? |
| Experiment log | Có lưu mọi cấu hình và kết quả, kể cả lần thất bại không? |
| Data split | Split có phản ánh time, group hoặc domain triển khai không? |
| Pipeline | Preprocessing và feature selection có nằm trong fold không? |
| Validation | Validation có bị dùng lặp lại cho quá nhiều quyết định không? |
| Nested CV | Có cần outer evaluation để đánh giá quy trình search không? |
| Test holdout | Test có được giữ kín đến khi mọi lựa chọn đã khóa không? |
| Threshold | Threshold có được chọn trong validation/inner CV không? |
| Early stopping | Checkpoint selection có nằm trong inner loop không? |
| Seeds | Có báo độ biến động qua nhiều seed thay vì chọn seed tốt nhất không? |
| Simplicity | Khi score gần nhau, có cân nhắc mô hình đơn giản hơn không? |
| Uncertainty | Có báo độ dao động và giới hạn của CV estimate không? |
| Final fit | Mô hình cuối có được fit lại theo cấu hình đã khóa không? |
| Reporting | Có phân biệt validation score, outer CV score và final test score không? |

**Ghi nhớ:** Validation là công cụ lựa chọn, nên mỗi lần thử và mỗi quyết định dựa trên nó đều có thể khai thác nhiễu. Càng tìm kiếm nhiều, score của winner càng có nguy cơ lạc quan. Giới hạn search budget, ghi lại toàn bộ thử nghiệm, đặt preprocessing và lựa chọn bên trong cross-validation, dùng nested CV khi cần đánh giá quy trình search, và giữ test holdout cho đến khi mọi quyết định đã khóa. Khi các mô hình có score gần nhau, cân nhắc độ đơn giản, độ ổn định và chi phí thay vì chạy theo chênh lệch nhỏ trên validation.
