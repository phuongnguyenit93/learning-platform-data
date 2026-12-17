# Lưu lịch sử thử nghiệm và xác nhận lại cấu hình tốt nhất

## Mục tiêu bài học

Trong **AI_MACHINE_LEARNING**, ta chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển; sau đó phân tích sai số và khả năng khái quát hóa. Tìm siêu tham số không kết thúc khi một công cụ in ra cấu hình có điểm số cao nhất. Ta cần biết cấu hình đó được thử trong điều kiện nào, có thể tái lập kết quả hay không và liệu hiệu năng có giữ được trên dữ liệu độc lập hay không.

Nếu chỉ lưu bộ tham số tốt nhất, ta sẽ mất dấu các thử nghiệm đã chạy, cách chia dữ liệu, metric, seed, phiên bản thư viện và các kết quả không thành công. Khi chạy lại, cấu hình có thể không đạt điểm cũ vì dữ liệu, folds hoặc môi trường đã thay đổi. Nếu chọn cấu hình sau hàng trăm lần thử rồi báo điểm CV cao nhất như một ước lượng khách quan, ta còn có nguy cơ đánh giá quá lạc quan do đã tối ưu trên chính validation.

Bài học này xây dựng cách lưu lịch sử thử nghiệm (experiment history), phân biệt trial với run, ghi lại đầy đủ điều kiện đánh giá, chọn cấu hình dựa trên mục tiêu đã định và xác nhận lại cấu hình tốt nhất bằng quy trình độc lập. Ta thực hành với scikit-learn, lưu bảng kết quả, ghi metadata và tạo báo cáo có thể kiểm tra.

Sau bài học, bạn có thể:

1. Phân biệt experiment, run, trial, cấu hình và model artifact.
2. Xác định thông tin tối thiểu cần lưu cho mỗi lần thử siêu tham số.
3. Lưu cả trial thành công, thất bại và kết quả từng fold.
4. Tái lập một trial bằng dữ liệu, split, seed và môi trường đã ghi nhận.
5. Hiểu vì sao điểm tốt nhất sau nhiều lần thử có thể bị selection bias.
6. Phân biệt chạy lại để kiểm tra khả năng tái lập với xác nhận trên dữ liệu độc lập.
7. Dùng cross-validation lồng nhau hoặc holdout cuối để ước lượng hiệu năng ít thiên lệch hơn.
8. Lưu cấu hình đã chọn, mô hình, metadata và báo cáo để triển khai hoặc kiểm toán.

## 1. Vì sao phải lưu lịch sử tìm siêu tham số?

### 1.1. Điểm số tốt nhất không kể toàn bộ câu chuyện

Giả sử một nhóm thử 40 cấu hình Logistic Regression và nhận được macro-F1 cao nhất là 0,91. Chỉ lưu cấu hình C=10, penalty l2 và score=0,91 không đủ để người khác tái lập kết quả. Ta còn cần biết:

- 0,91 là điểm trên fold nào, trung bình của bao nhiêu fold hay điểm test?
- Các fold được chia như thế nào và có cố định không?
- Dữ liệu, nhãn và feature version nào đã được dùng?
- Preprocessing được fit trong từng fold hay trước khi chia?
- Metric có dùng đúng positive class và averaging không?
- Seed, phiên bản thư viện và mã nguồn nào tạo ra kết quả?
- Có bao nhiêu cấu hình đã được thử trước khi chọn cấu hình này?

Lịch sử thử nghiệm trả lời các câu hỏi đó và cho phép kiểm tra cả quá trình, không chỉ kết quả cuối.

### 1.2. Lợi ích của experiment tracking

Lưu lịch sử có ích trong nhiều tình huống:

- **Tái lập:** chạy lại đúng cấu hình và kiểm tra kết quả có gần với lần trước không.
- **So sánh:** xem thay đổi một siêu tham số ảnh hưởng thế nào đến metric và thời gian.
- **Chẩn đoán:** tìm trial lỗi, hội tụ kém hoặc có kết quả bất thường.
- **Kiểm toán:** biết cấu hình được chọn theo tiêu chí nào và ai đã chạy.
- **Bàn giao:** người khác có thể dùng lại mô hình và hiểu điều kiện tạo ra nó.
- **Quản lý chi phí:** biết số trial, thời gian, tài nguyên và ngân sách tìm kiếm đã tiêu thụ.

### 1.3. Lưu tất cả trial, không chỉ trial thắng

Trial điểm thấp vẫn cung cấp thông tin về vùng siêu tham số kém hiệu quả. Trial thất bại cũng quan trọng vì nó cho biết cấu hình nào gây lỗi, hết bộ nhớ hoặc không hội tụ.

Nếu chỉ lưu trial tốt nhất, ta không thể phân tích đường đi của search, không biết đã thử bao nhiêu cấu hình và khó phát hiện một trial được chọn nhầm do lỗi đo lường.

## 2. Phân biệt experiment, run, trial và artifact

### 2.1. Experiment

Experiment là một nhóm thử nghiệm có chung mục tiêu và giao thức, ví dụ: so sánh Ridge và ElasticNet trên bộ dữ liệu dự báo nhu cầu, dùng rolling-origin CV và tối ưu MAE.

Experiment nên có tên, mục tiêu, ngày bắt đầu, người phụ trách, phiên bản dữ liệu và định nghĩa metric chính.

### 2.2. Run

Run là một lần thực thi một quy trình tìm kiếm cụ thể. Một run có thể gồm nhiều trial:

- Grid search với một lưới tham số.
- Random search với một seed lấy mẫu.
- Bayesian optimization trong một ngân sách trial.
- Một lần chạy lại để kiểm tra tái lập.

Mỗi run nên có run_id duy nhất, trạng thái, thời điểm bắt đầu/kết thúc và tham chiếu đến experiment.

### 2.3. Trial

Trial là một cấu hình cụ thể được đánh giá:

- Bộ siêu tham số.
- Model family và phiên bản estimator.
- Metric mục tiêu.
- Các fold scores.
- Mean, standard deviation và rank.
- Thời gian fit/score.
- Trạng thái hoàn thành hoặc lỗi.

Với grid search, mỗi tổ hợp tham số thường là một trial. Với Bayesian optimization, mỗi đề xuất mới cũng là một trial.

### 2.4. Model artifact

Model artifact là sản phẩm được lưu để tái sử dụng, thường gồm:

- Pipeline đã fit, gồm preprocessing và estimator.
- Cấu hình siêu tham số cuối.
- Metadata về dữ liệu và giao thức đánh giá.
- Thông tin phiên bản code và thư viện.
- Metric xác nhận và ngày tạo artifact.

Bảng kết quả search không thay thế model artifact. Ngược lại, file model đã serialize cũng không thay thế lịch sử thử nghiệm.

## 3. Thiết kế experiment trước khi chạy

### 3.1. Chốt câu hỏi và metric chính

Trước khi tìm kiếm, hãy viết rõ câu hỏi:

- Mô hình nào cần tối ưu?
- Dự đoán biến mục tiêu nào?
- Metric nào là mục tiêu chính?
- Metric nào là guardrail?
- Cấu hình được chọn theo tiêu chí nào?

Ví dụ với hồi quy:

- Metric chính: MAE nhỏ nhất.
- Guardrail: RMSE không vượt ngưỡng nghiệp vụ.
- Quy tắc chọn: tối thiểu mean CV MAE; nếu gần tương đương, ưu tiên mô hình đơn giản và nhanh hơn.

Với scikit-learn, các scorer có tiền tố neg_ thường đổi dấu loss để mọi scorer đều theo quy tắc điểm lớn hơn là tốt hơn. Ví dụ neg_mean_absolute_error càng gần 0 càng tốt; cần đổi dấu khi trình bày MAE theo chiều thông thường.

### 3.2. Khóa giao thức đánh giá

Ghi lại:

- Train/validation/test split hoặc danh sách fold.
- Chiến lược cross-validation.
- Seed dùng cho splitter và thuật toán.
- Cách xử lý nhóm, thời gian và mất cân bằng.
- Preprocessing và thứ tự các bước.
- Quy tắc xử lý missing, outlier và nhãn.
- Quy tắc chọn threshold nếu là phân loại.

Mọi trial trong cùng run phải được đánh giá theo cùng giao thức, trừ khi mục tiêu experiment chủ ý so sánh các giao thức khác nhau.

### 3.3. Định nghĩa search space

Lưu đầy đủ:

- Tên từng siêu tham số.
- Miền giá trị hoặc phân phối lấy mẫu.
- Kiểu dữ liệu và đơn vị.
- Điều kiện phụ thuộc giữa các tham số.
- Ngân sách trial hoặc thời gian tối đa.
- Chiến lược tìm kiếm và seed của sampler.

Không chỉ ghi cấu hình thắng. Cần lưu định nghĩa search space để biết kết quả được tìm trong phạm vi nào.

### 3.4. Chốt quy tắc chọn trước khi xem kết quả

Ví dụ:

1. Chỉ xét trial hoàn thành và có đủ fold scores.
2. Xếp hạng theo mean validation MAE.
3. Nếu chênh lệch nhỏ hơn ngưỡng đã định, chọn cấu hình ít phức tạp hơn.
4. Không dùng test để phân xử giữa các trial.

Quy tắc định trước giúp hạn chế việc đổi tiêu chí sau khi đã nhìn thấy kết quả.

## 4. Những gì cần lưu cho mỗi trial

### 4.1. Định danh và trạng thái

| Trường | Ý nghĩa |
|---|---|
| experiment_id | Nhóm mục tiêu thử nghiệm |
| run_id | Lần chạy search |
| trial_id | Cấu hình cụ thể trong run |
| status | RUNNING, COMPLETE, FAILED, PRUNED hoặc trạng thái tương đương |
| start_time / end_time | Thời gian bắt đầu và kết thúc |
| duration | Thời gian thực thi |
| error_type / error_message | Lỗi nếu trial thất bại |

Không ghi trạng thái COMPLETE nếu trial mới fit xong nhưng chưa tính đủ metric cần thiết.

### 4.2. Cấu hình mô hình

Lưu:

- Model class và phiên bản thư viện.
- Tất cả siêu tham số, kể cả tham số mặc định có ảnh hưởng.
- Tham số preprocessing.
- Feature set hoặc feature schema version.
- Random seed của estimator.
- Ngưỡng quyết định nếu có.

Tên tham số phải giữ nguyên cách đặt của thư viện để có thể tái tạo estimator.

### 4.3. Dữ liệu và split

Ghi:

- Dataset ID/version hoặc fingerprint.
- Khoảng thời gian và điều kiện lọc dữ liệu.
- Số mẫu, số feature, số lớp và phân bố nhãn.
- Danh sách index hoặc định danh fold.
- Thời điểm cắt train/validation/test.
- Quy tắc xử lý duplicate và missing.

Một đường dẫn file đơn lẻ chưa đủ nếu nội dung file có thể bị thay đổi. Nên lưu version bất biến hoặc hash của dữ liệu và schema.

### 4.4. Kết quả metric

Lưu cả:

- Metric trên từng fold.
- Mean và standard deviation.
- Metric phụ và guardrail.
- Rank theo metric chính.
- Train score nếu cần phân tích overfitting.
- Thời gian fit và scoring.
- Cảnh báo hội tụ hoặc số iteration.

Mean không cho biết độ ổn định. Hai cấu hình có mean gần nhau nhưng một cấu hình biến động mạnh giữa các fold có thể có rủi ro cao hơn.

### 4.5. Môi trường thực thi

Lưu các thông tin đủ để tái lập:

- Phiên bản Python.
- Phiên bản scikit-learn, NumPy, pandas và thư viện liên quan.
- Hệ điều hành và loại phần cứng nếu có ảnh hưởng.
- Phiên bản code, commit hash hoặc release tag.
- Container/image hoặc environment lockfile.
- Biến cấu hình và tham số dòng lệnh có ảnh hưởng.

Không lưu mật khẩu, token, thông tin định danh nhạy cảm hoặc dữ liệu cá nhân thô vào experiment log.

## 5. Lưu kết quả có cấu trúc

### 5.1. Một dòng cho mỗi trial

Một bảng trial có thể có cấu trúc:

| run_id | trial_id | alpha | mean_CV_MAE | std_CV_MAE | fit_time_s | status |
|---|---|---:|---:|---:|---:|---|
| run-01 | 0 | 0.01 | 4.82 | 0.31 | 0.42 | COMPLETE |
| run-01 | 1 | 0.10 | 4.51 | 0.24 | 0.39 | COMPLETE |
| run-01 | 2 | 1.00 | 4.37 | 0.18 | 0.37 | COMPLETE |
| run-01 | 3 | 10.0 | 5.02 | 0.20 | 0.35 | COMPLETE |

Đây là số liệu minh họa. Trong dữ liệu thật, phải giữ thêm metric theo từng fold và metadata.

### 5.2. Không dùng một file bảng làm nơi chứa mọi thứ

Có thể chia dữ liệu tracking thành các thành phần liên kết bằng ID:

- experiment: mục tiêu, metric và giao thức.
- runs: cấu hình tìm kiếm, seed, thời gian và môi trường.
- trials: tham số và kết quả từng cấu hình.
- fold_metrics: metric riêng của từng fold.
- artifacts: đường dẫn và checksum của mô hình, báo cáo, dữ liệu.

Với dự án nhỏ, CSV/JSONL có thể đủ. Với nhiều người và nhiều lần chạy, một tracking database hoặc công cụ experiment tracking chuyên dụng giúp tìm kiếm, so sánh và kiểm soát truy cập tốt hơn.

### 5.3. Append-only và lịch sử thay đổi

Nên ghi trial mới thành bản ghi mới, không âm thầm ghi đè kết quả cũ. Nếu sửa cấu hình hoặc sửa lỗi pipeline:

- Tạo run mới.
- Ghi quan hệ parent_run_id hoặc derived_from.
- Ghi lý do thay đổi.
- Giữ lại kết quả run cũ.

Lịch sử bất biến giúp giải thích vì sao một cấu hình được chọn và phát hiện thay đổi nào làm kết quả dịch chuyển.

## 6. Tái lập một trial

### 6.1. Tái lập cần nhiều hơn random_state

Đặt cùng random seed là cần thiết trong một số thuật toán nhưng không đủ để bảo đảm kết quả giống hệt. Kết quả còn phụ thuộc:

- Dataset và thứ tự dòng.
- Split/fold.
- Feature engineering.
- Phiên bản thư viện.
- Thuật toán và backend số học.
- Threading, GPU và phép toán không xác định.
- Cách xử lý missing hoặc tie.

Do đó, lưu cả seed lẫn dữ liệu, split và môi trường.

### 6.2. Hai mức tái lập

**Exact replay:** chạy lại cùng dữ liệu, cùng folds, cùng tham số, cùng seed và môi trường nhằm kiểm tra pipeline có tạo ra kết quả giống hoặc gần giống trước đó không.

**Independent confirmation:** giữ nguyên cấu hình đã chọn nhưng đánh giá trên dữ liệu, thời kỳ hoặc folds độc lập chưa dùng để chọn cấu hình. Mục tiêu là kiểm tra khả năng khái quát hóa, không phải tạo lại đúng một con số cũ.

Hai hoạt động trả lời hai câu hỏi khác nhau. Exact replay kiểm tra tính tái lập; independent confirmation kiểm tra độ tin cậy của hiệu năng đã chọn.

### 6.3. Xử lý sai khác khi chạy lại

Nếu kết quả khác:

1. Kiểm tra dataset hash và số mẫu.
2. So sánh fold indices hoặc thời điểm split.
3. Kiểm tra phiên bản thư viện và code.
4. Kiểm tra seed, parallelism và backend.
5. Kiểm tra metric, averaging và threshold.
6. Xác định sai khác là do ngẫu nhiên, môi trường hay thay đổi pipeline.

Không thay kết quả cũ bằng kết quả mới mà không lưu cả hai và giải thích nguyên nhân.

## 7. Chọn cấu hình tốt nhất và selection bias

### 7.1. Điểm tốt nhất sau nhiều lần thử có thể lạc quan

Giả sử mọi cấu hình có hiệu năng thật tương đương, nhưng điểm validation có nhiễu. Nếu thử nhiều cấu hình rồi chọn điểm cao nhất, cấu hình thắng thường là cấu hình được hưởng lợi từ nhiễu dương.

Đây là selection bias hoặc winner's curse. Số lượng thử nghiệm càng lớn và độ nhiễu đánh giá càng cao, mức lạc quan tiềm ẩn càng đáng quan tâm.

Vì vậy, best_score_ của search là kết quả tốt nhất quan sát trong quá trình lựa chọn, không tự động là ước lượng không thiên lệch về hiệu năng tương lai.

### 7.2. Cross-validation không hoàn toàn độc lập với quá trình chọn

Cross-validation giúp giảm phụ thuộc vào một split, nhưng nếu cùng CV scores được dùng để thử nhiều cấu hình và chọn cấu hình thắng, chúng đã tham gia vào quá trình tối ưu.

Không nên lấy điểm CV tốt nhất sau hàng trăm lần thử rồi báo cáo như thể chỉ đánh giá một mô hình duy nhất.

### 7.3. Nested cross-validation

Nested CV dùng hai vòng:

- **Inner CV:** tìm siêu tham số trên phần train của outer fold.
- **Outer CV:** đánh giá quy trình chọn mô hình trên phần dữ liệu chưa tham gia inner search.

Ở mỗi outer fold:

1. Chia dữ liệu thành outer train và outer validation.
2. Chạy search chỉ trên outer train bằng inner CV.
3. Lấy cấu hình tốt nhất và refit trên outer train.
4. Đánh giá trên outer validation.
5. Tổng hợp outer scores.

Outer scores ước lượng hiệu năng của toàn bộ quy trình chọn siêu tham số. Chúng không nhất thiết đánh giá cùng một bộ tham số cố định, vì mỗi outer fold có thể chọn cấu hình khác nhau.

### 7.4. Holdout độc lập

Một cách khác là giữ một tập test cuối không tham gia search:

1. Dùng train/development và CV để chọn cấu hình.
2. Khóa cấu hình, preprocessing và threshold.
3. Fit lại trên toàn bộ development data.
4. Đánh giá một lần trên test cuối.

Nếu test được xem đi xem lại rồi thay đổi mô hình theo kết quả, test đã trở thành một phần của quá trình lựa chọn. Khi đó cần dữ liệu xác nhận mới để có đánh giá độc lập.

### 7.5. Chọn giữa các cấu hình gần tương đương

Không nhất thiết phải chọn cấu hình có mean score cao nhất nếu chênh lệch nhỏ hơn biến động giữa folds. Có thể cân nhắc:

- Độ lệch chuẩn và phân phối điểm theo fold.
- Độ phức tạp mô hình.
- Thời gian fit và inference.
- Mức sử dụng bộ nhớ.
- Độ ổn định theo seed hoặc thời kỳ.
- Khả năng diễn giải và bảo trì.

Quy tắc chọn cần được định nghĩa trước khi xem test. Nếu chọn cấu hình đơn giản hơn trong một vùng hiệu năng tương đương, hãy ghi lại tiêu chí đó.

## 8. Xác nhận lại cấu hình tốt nhất

### 8.1. Quy trình xác nhận

Sau search, thực hiện các bước:

1. Đọc lại trial thắng từ experiment log, không nhập lại tham số bằng trí nhớ.
2. Xác minh trạng thái trial và đủ fold metrics.
3. Tái tạo pipeline từ cấu hình đã lưu.
4. Kiểm tra dataset version, feature schema, split và metric.
5. Chạy exact replay nếu cần kiểm tra khả năng tái lập.
6. Đánh giá independent confirmation bằng outer CV hoặc holdout chưa dùng.
7. Ghi kết quả xác nhận thành một run hoặc evaluation record mới.

Không ghi đè score search bằng score xác nhận. Hai con số có vai trò khác nhau và phải giữ riêng.

### 8.2. Xác nhận bằng cùng folds có ý nghĩa gì?

Chạy lại đúng cùng folds và cùng seed giúp xác nhận tính tái lập. Nhưng vì folds đó đã được dùng để chọn cấu hình, lần chạy lại không tạo ra bằng chứng độc lập về generalization.

Đừng gọi exact replay là independent validation.

### 8.3. Xác nhận bằng holdout

Holdout xác nhận phải:

- Có thứ tự hoặc cách lấy mẫu phù hợp mục tiêu triển khai.
- Chưa được dùng để chọn siêu tham số, feature hoặc threshold.
- Có nhãn và quy tắc metric đã định trước.
- Được dùng sau khi pipeline và cấu hình đã khóa.

Với dữ liệu theo thời gian, holdout nên là giai đoạn tương lai so với development. Với dữ liệu theo nhóm, có thể cần giữ lại nhóm chưa thấy.

### 8.4. Xác nhận khi dữ liệu ít

Khi dữ liệu ít, nested CV có thể tận dụng dữ liệu tốt hơn một holdout lớn nhưng chi phí tính toán cao. Cần lưu ý các fold phụ thuộc nhau và outer score có độ bất định.

Có thể dùng repeated/nested CV phù hợp với cấu trúc dữ liệu, nhưng không được phá vỡ group/time boundaries. Chọn phương pháp đánh giá theo mục tiêu tổng quát hóa, không chỉ theo số fold.

## 9. Ví dụ với GridSearchCV

### 9.1. Tạo search có thể tái lập

Ví dụ hồi quy dùng StandardScaler và Ridge. Pipeline bảo đảm scaler được fit bên trong từng fold:

Trong ví dụ này, X và y được xem là development data dành cho tìm kiếm. Nếu có holdout cuối, không truyền holdout đó vào search.fit; chỉ dùng nó sau khi cấu hình và quy trình đã khóa.

```python
import numpy as np
import pandas as pd
import sklearn

from sklearn.datasets import make_regression
from sklearn.linear_model import Ridge
from sklearn.model_selection import GridSearchCV, KFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

X, y = make_regression(
    n_samples=1200,
    n_features=12,
    n_informative=9,
    noise=15.0,
    random_state=17,
)

cv = KFold(
    n_splits=5,
    shuffle=True,
    random_state=23,
)

pipeline = make_pipeline(
    StandardScaler(),
    Ridge(),
)

param_grid = {
    "ridge__alpha": [0.01, 0.1, 1.0, 10.0, 100.0],
}

search = GridSearchCV(
    estimator=pipeline,
    param_grid=param_grid,
    scoring="neg_mean_absolute_error",
    cv=cv,
    refit=True,
    return_train_score=True,
    n_jobs=-1,
    error_score=np.nan,
)

search.fit(X, y)
```

KFold ngẫu nhiên chỉ phù hợp với ví dụ dữ liệu giả lập độc lập này. Nếu dữ liệu có nhóm, thời gian hoặc phụ thuộc theo entity, phải thay splitter bằng GroupKFold, time-series split hoặc thiết kế phù hợp.

Với error_score=np.nan, trial có fold lỗi sẽ có score không hợp lệ và scikit-learn phát cảnh báo FitFailedWarning. Cần lưu cảnh báo hoặc exception text cùng trial ID để biết nguyên nhân; nếu toàn bộ cấu hình đều thất bại, search sẽ dừng bằng lỗi thay vì có best estimator.

### 9.2. Trích xuất toàn bộ lịch sử trial

cv_results_ chứa tham số, điểm từng split, mean, standard deviation, rank và thời gian:

```python
results = pd.DataFrame(search.cv_results_)

columns = [
    "params",
    "mean_test_score",
    "std_test_score",
    "rank_test_score",
    "mean_train_score",
    "mean_fit_time",
    "std_fit_time",
]
fold_columns = [
    name for name in results.columns
    if name.startswith("split") and name.endswith("_test_score")
]

trial_history = results[columns + fold_columns].copy()
trial_history["mean_CV_MAE"] = -trial_history["mean_test_score"]
trial_history["std_CV_MAE"] = trial_history["std_test_score"]
trial_history = trial_history.sort_values("rank_test_score")

trial_history.to_csv(
    "ridge_search_trials.csv",
    index=False,
)

print(trial_history)
```

Các cột split0_test_score, split1_test_score, ... giữ điểm của từng fold; mean và std không thay thế được chúng. Vì scorer là neg_mean_absolute_error, phải đổi dấu để hiển thị MAE theo chiều nhỏ hơn là tốt hơn. Giữ cả raw score lẫn metric đã đổi dấu nếu cần đối chiếu với scikit-learn.

### 9.3. Lưu metadata của run

Metadata có thể được lưu dưới dạng JSON cùng run:

```python
import json
import platform
from datetime import datetime, timezone

run_metadata = {
    "experiment_name": "ridge_alpha_search",
    "run_id": "ridge-run-001",
    "created_at_utc": datetime.now(timezone.utc).isoformat(),
    "estimator": "StandardScaler + Ridge",
    "scoring": "neg_mean_absolute_error",
    "cv": {
        "type": "KFold",
        "n_splits": 5,
        "shuffle": True,
        "random_state": 23,
    },
    "search_space": param_grid,
    "best_params": search.best_params_,
    "best_cv_mae": float(-search.best_score_),
    "python_version": platform.python_version(),
    "sklearn_version": sklearn.__version__,
    "numpy_version": np.__version__,
}

with open("ridge_search_metadata.json", "w", encoding="utf-8") as file:
    json.dump(run_metadata, file, ensure_ascii=False, indent=2)
```

Trong dự án thật, cần bổ sung dataset fingerprint, feature schema, code commit, split definition, environment lockfile và người thực hiện. Ví dụ trên chỉ minh họa một phần metadata, không phải schema đầy đủ cho production.

### 9.4. Tái tạo cấu hình thắng từ log

Không cần đoán tham số. Có thể lấy cấu hình tốt nhất từ search object và tạo lại estimator:

```python
best_params = dict(search.best_params_)
best_pipeline = make_pipeline(
    StandardScaler(),
    Ridge(
        alpha=best_params["ridge__alpha"],
    ),
)

print("Selected parameters:", best_params)
print("Best CV MAE:", -search.best_score_)
```

search.best_estimator_ đã được refit trên toàn bộ dữ liệu truyền vào search.fit khi refit=True. Nếu cần lưu model artifact, có thể serialize estimator này cùng metadata và checksum; phải bảo đảm dữ liệu fit là development data, không phải test cuối.

## 10. Nested cross-validation để xác nhận quy trình chọn

### 10.1. Inner search và outer evaluation

Đoạn code sau minh họa nested CV. Mỗi outer fold chạy một GridSearchCV riêng trên outer train rồi đánh giá cấu hình được chọn trên outer validation:

```python
from sklearn.model_selection import KFold
from sklearn.metrics import mean_absolute_error

outer_cv = KFold(
    n_splits=5,
    shuffle=True,
    random_state=101,
)
inner_cv = KFold(
    n_splits=4,
    shuffle=True,
    random_state=202,
)

outer_scores = []
outer_best_params = []

for fold, (train_idx, valid_idx) in enumerate(
    outer_cv.split(X),
    start=1,
):
    X_outer_train = X[train_idx]
    y_outer_train = y[train_idx]
    X_outer_valid = X[valid_idx]
    y_outer_valid = y[valid_idx]

    inner_search = GridSearchCV(
        estimator=pipeline,
        param_grid=param_grid,
        scoring="neg_mean_absolute_error",
        cv=inner_cv,
        refit=True,
        n_jobs=-1,
    )
    inner_search.fit(X_outer_train, y_outer_train)

    prediction = inner_search.predict(X_outer_valid)
    outer_mae = mean_absolute_error(
        y_outer_valid,
        prediction,
    )

    outer_scores.append(outer_mae)
    outer_best_params.append(inner_search.best_params_)
    print(
        f"Outer fold {fold}: "
        f"MAE={outer_mae:.3f}, "
        f"params={inner_search.best_params_}"
    )

print("Nested CV mean MAE:", np.mean(outer_scores))
print("Nested CV std MAE:", np.std(outer_scores, ddof=1))
```

Outer score đánh giá toàn bộ quy trình tìm siêu tham số, không phải score của một cấu hình cố định được chọn từ toàn bộ dữ liệu. Việc các outer folds chọn tham số khác nhau là bình thường.

Ví dụ này dùng KFold vì dữ liệu giả lập độc lập. Với dữ liệu thời gian hoặc nhóm, cả outer và inner split đều phải tôn trọng cấu trúc đó.

### 10.2. Chọn cấu hình cuối sau nested CV

Nested CV cho ước lượng tổng quát hóa của quy trình search. Sau khi báo cáo outer score, có thể chạy một search mới trên toàn bộ development data để chọn cấu hình triển khai cuối.

Không lấy một bộ tham số thắng trong một outer fold rồi tự coi đó là cấu hình tốt nhất toàn cục. Cấu hình cuối cần được chọn theo giao thức đã định trước trên toàn bộ development data.

## 11. Lưu model artifact và báo cáo xác nhận

### 11.1. Artifact nên đi cùng metadata

Một gói bàn giao có thể gồm:

| Artifact | Nội dung |
|---|---|
| model file | Pipeline đã fit |
| trial history | Tất cả cấu hình và kết quả |
| run metadata | Dữ liệu, split, seed, môi trường |
| confirmation report | Kết quả exact replay hoặc independent confirmation |
| model card | Mục đích, giới hạn, metric và điều kiện sử dụng |

Đặt version cho artifact. Không ghi đè một model đã phát hành mà không tạo version mới.

### 11.2. Serialize mô hình

Ví dụ dùng joblib:

```python
import joblib
import hashlib
from pathlib import Path

artifact_path = Path("ridge_best_pipeline.joblib")
joblib.dump(search.best_estimator_, artifact_path)

digest = hashlib.sha256(artifact_path.read_bytes()).hexdigest()
print("Artifact:", artifact_path)
print("SHA256:", digest)
```

Chỉ nạp artifact từ nguồn tin cậy vì cơ chế pickle/joblib có thể thực thi mã khi deserialize. Cần khóa phiên bản thư viện tương thích và lưu checksum để phát hiện file bị thay đổi.

### 11.3. Confirmation report

Báo cáo xác nhận nên ghi:

- Cấu hình được xác nhận và nguồn trial ID.
- Dataset/split dùng để xác nhận.
- Metric chính và metric phụ.
- Điểm theo từng fold hoặc nhóm.
- So sánh với baseline.
- Sai khác so với score search ban đầu.
- Giới hạn dữ liệu và điều kiện triển khai.

Không chỉ báo một dòng “đã xác nhận thành công”. Cần có bằng chứng định lượng và mô tả giao thức.

## 12. Chẩn đoán lịch sử search

### 12.1. Search space quá rộng

Nếu nhiều trial có kết quả gần như ngẫu nhiên hoặc lỗi, search space có thể chứa vùng không hợp lý. Dùng lịch sử để xem:

- Tham số nào thường tạo kết quả tốt.
- Tham số nào ít ảnh hưởng.
- Vùng nào gây lỗi hoặc quá thời gian.
- Metric thay đổi theo tham số có xu hướng gì.

Sau khi thay search space, tạo run mới và giữ liên kết với run cũ.

### 12.2. Overfitting vào validation

Nếu train score tốt nhưng CV score thấp, mô hình có thể overfit hoặc có chênh lệch phân phối. Nếu best CV score tăng liên tục khi thêm nhiều trial nhưng confirmation score không tăng, có thể đã tối ưu quá mức trên validation noise.

Hãy xem phân phối điểm từng fold và kết quả xác nhận độc lập thay vì chỉ nhìn best score.

### 12.3. Độ biến động giữa folds

Mean tốt nhưng standard deviation lớn có thể báo hiệu:

- Một số giai đoạn khó hơn rõ rệt.
- Dữ liệu ít hoặc lớp hiếm.
- Mô hình nhạy với split.
- Có drift hoặc khác biệt nhóm.

Đừng xem std thấp là bảo đảm; hãy kiểm tra số fold, độ dài từng fold và tính phụ thuộc giữa chúng.

### 12.4. Trial thất bại

Ghi rõ lỗi và cấu hình gây lỗi. Phân biệt:

- Lỗi dữ liệu hoặc schema.
- Hết bộ nhớ hoặc timeout.
- Không hội tụ.
- Metric không xác định do thiếu lớp.
- Cấu hình không hợp lệ.

Không âm thầm bỏ trial lỗi khỏi lịch sử. Khi tính rank, chỉ xếp hạng trial có kết quả hợp lệ và nêu rõ số trial thất bại.

## 13. Quy trình end-to-end đề xuất

### 13.1. Trước khi search

1. Chốt mục tiêu, metric chính và guardrails.
2. Khóa cách chia dữ liệu và folds.
3. Xác định preprocessing trong Pipeline.
4. Định nghĩa search space và ngân sách.
5. Tạo experiment ID và run ID.
6. Ghi dataset fingerprint, code version và môi trường.

### 13.2. Trong khi search

1. Cấp trial ID cho từng cấu hình.
2. Ghi tham số trước khi fit.
3. Lưu trạng thái và thời gian.
4. Ghi metric từng fold, mean và std.
5. Ghi exception hoặc cảnh báo.
6. Lưu artifact trung gian nếu cần tiếp tục sau gián đoạn.

### 13.3. Sau search

1. Kiểm tra tính đầy đủ của lịch sử.
2. Xếp hạng theo metric đã định.
3. Kiểm tra độ ổn định và độ phức tạp của cấu hình thắng.
4. Lưu best configuration và model artifact.
5. Chạy exact replay nếu cần kiểm tra tái lập.
6. Xác nhận bằng nested CV hoặc holdout độc lập.
7. Viết confirmation report và khóa model version.

### 13.4. Khi có thay đổi

Nếu dữ liệu, feature, metric, split, search space hoặc code thay đổi, hãy tạo run mới. Không ghép kết quả của các giao thức khác nhau vào cùng một bảng rồi xếp hạng như thể chúng tương đương.

## 14. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ lưu best_params_ | Mất lịch sử và không tái lập được | Lưu toàn bộ cv_results_ và metadata |
| Không lưu fold scores | Không biết độ ổn định | Lưu từng split score |
| Không ghi dataset version | Không biết dữ liệu đã thay đổi chưa | Lưu ID/hash và schema |
| Chỉ lưu random_state | Không tái tạo được split hoặc môi trường | Lưu folds, code và environment |
| Bỏ trial thất bại | Lịch sử thiếu và khó chẩn đoán | Ghi trạng thái cùng error |
| Dùng best CV score làm kết quả cuối | Selection bias do thử nhiều cấu hình | Nested CV hoặc holdout độc lập |
| Gọi exact replay là independent confirmation | Nhầm tái lập với generalization | Báo hai loại kết quả riêng |
| Xem test nhiều lần để chọn mô hình | Test bị biến thành validation | Giữ test cuối và chỉ mở sau khi khóa |
| Không lưu search space | Không biết phạm vi đã thử | Lưu phân phối và ngân sách |
| Ghi đè run cũ sau khi sửa code | Mất lịch sử thay đổi | Tạo run mới có liên kết nguồn |
| Chỉ báo mean score | Che giấu biến động | Báo std và fold-level metrics |
| Lưu model mà thiếu preprocessing | Tái sử dụng sai pipeline | Lưu toàn bộ fitted Pipeline |
| Không lưu phiên bản thư viện | Khó tái lập và deserialize | Khóa môi trường và ghi version |
| Chọn metric sau khi xem kết quả | Tăng nguy cơ lựa chọn thiên lệch | Chốt metric trước search |

## 15. Bài tập tự luyện

**Bài 1 — Experiment và trial.** Một nhóm chạy RandomizedSearchCV 50 cấu hình với 5 folds. Hãy phân biệt experiment, run và trial trong ví dụ.

**Bài 2 — Lịch sử.** Vì sao chỉ lưu bộ tham số thắng không đủ để tái lập và kiểm toán quá trình tìm kiếm?

**Bài 3 — Metadata.** Nêu ít nhất sáu trường cần lưu ngoài bộ siêu tham số.

**Bài 4 — Exact replay.** Một trial được chạy lại với cùng tham số và seed, cùng folds nhưng trên dữ liệu đã cập nhật thêm 10% mẫu. Đây có phải exact replay không? Vì sao?

**Bài 5 — Selection bias.** Một nhóm thử 300 cấu hình và chọn cấu hình có CV score cao nhất. Vì sao score đó có thể lạc quan?

**Bài 6 — Nested CV.** Vai trò của inner CV và outer CV khác nhau như thế nào?

**Bài 7 — Holdout.** Sau khi xem test score, nhóm thay đổi threshold và báo lại score trên cùng test. Vì sao kết quả mới không còn là đánh giá độc lập?

**Bài 8 — Độ ổn định.** Hai cấu hình có mean CV MAE lần lượt là 4,1 và 4,2; std tương ứng là 1,4 và 0,2. Vì sao không nên chỉ chọn cấu hình đầu tiên theo mean?

**Bài 9 — Artifact.** Vì sao nên lưu toàn bộ Pipeline thay vì chỉ lưu estimator cuối?

**Bài 10 — Confirmation.** Hãy đề xuất quy trình xác nhận một cấu hình đã thắng search trước khi đưa vào triển khai.

<details>
<summary>Gợi ý đáp án — mở sau khi tự giải</summary>

1. Experiment là mục tiêu tìm cấu hình; run là một lần thực thi RandomizedSearchCV; mỗi tổ hợp được đánh giá là một trial. Năm folds là các lần đánh giá bên trong mỗi trial.
2. Không có các cấu hình đã thử, fold scores, split, metric, seed, dữ liệu và môi trường thì không thể biết điểm thắng có được tạo trong cùng điều kiện hay không.
3. Ví dụ: dataset version/hash, feature schema, split/fold IDs, metric, seed, code commit, Python/library versions, thời gian, phần cứng và trạng thái trial.
4. Không. Dataset đã thay đổi nên điều kiện đầu vào khác. Cần ghi thành run mới hoặc một lần replay trên dataset version mới.
5. Mỗi score có nhiễu; thử càng nhiều cấu hình càng dễ chọn một cấu hình có nhiễu dương tình cờ. CV đã tham gia lựa chọn nên best score bị selection bias.
6. Inner CV chọn siêu tham số trong outer train; outer CV đánh giá quy trình lựa chọn trên dữ liệu chưa tham gia inner search.
7. Test đã được dùng để ra quyết định, nên threshold mới đã thích nghi với test. Cần tập xác nhận mới để đánh giá độc lập.
8. Cấu hình đầu có điểm trung bình tốt hơn một chút nhưng biến động lớn; cấu hình thứ hai ổn định hơn. Cần xem fold scores, mục tiêu nghiệp vụ và quy tắc lựa chọn đã định trước.
9. Pipeline chứa cả preprocessing đã fit và estimator; nếu chỉ lưu estimator, cách biến đổi feature khi inference có thể khác lúc training.
10. Kiểm tra trial và metadata; tái tạo Pipeline; xác minh dữ liệu, split và metric; chạy exact replay nếu cần; khóa cấu hình; đánh giá trên outer CV hoặc holdout chưa dùng; lưu confirmation report và model artifact có version/checksum.

</details>

## 16. Tổng kết

Lịch sử thử nghiệm là bằng chứng về cách một cấu hình được tìm ra. Mỗi experiment cần mục tiêu, metric và giao thức rõ ràng; mỗi run cần ID, seed, dữ liệu, split, môi trường và search space; mỗi trial cần tham số, fold scores, trạng thái, thời gian và lỗi nếu có. Lưu cả trial thắng, trial kém và trial thất bại giúp tái lập, so sánh và chẩn đoán.

Chạy lại cùng cấu hình, cùng dữ liệu và cùng folds là exact replay, dùng để kiểm tra tính tái lập. Nó không tạo ra đánh giá generalization độc lập nếu các folds đó đã được dùng để chọn cấu hình. Muốn ước lượng ít thiên lệch hơn, cần nested cross-validation hoặc một holdout chưa tham gia lựa chọn.

Sau khi search, hãy đọc cấu hình thắng từ log, kiểm tra độ ổn định, lưu toàn bộ Pipeline và metadata, rồi xác nhận bằng giao thức độc lập đã định trước. Giữ riêng search score, replay score và confirmation score; tạo run mới khi dữ liệu, code hoặc giao thức thay đổi. Một cấu hình chỉ thực sự sẵn sàng để bàn giao khi ta có thể giải thích nó được chọn như thế nào, tái tạo được pipeline và nêu rõ bằng chứng xác nhận cùng giới hạn của kết quả.
