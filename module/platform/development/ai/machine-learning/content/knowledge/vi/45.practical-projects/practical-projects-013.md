
# Hoàn thiện nghiên cứu so sánh có ablation, nhiều lần chạy và model card

Một nghiên cứu so sánh mô hình chỉ thuyết phục khi người đọc biết mô hình nào được so sánh, giao thức đánh giá có công bằng hay không, phần nào của phương pháp tạo ra cải thiện và kết quả có ổn định qua nhiều lần chạy hay không. Một bảng xếp hạng gồm vài điểm số cao nhất chưa trả lời được các câu hỏi đó. Nếu không có ablation, ta không biết thành phần mới có thực sự cần thiết. Nếu chỉ chạy một seed, ta không biết kết quả có phụ thuộc vào một cách chia dữ liệu may mắn. Nếu không có model card, người dùng không biết mô hình được thiết kế cho mục đích nào, giới hạn ở đâu và nên tránh sử dụng trong trường hợp nào.

Bài học thuộc chương **Dự án thực hành** của module **AI_MACHINE_LEARNING**. Ta sẽ hoàn thiện một nghiên cứu so sánh bằng cách xác định câu hỏi và giả thuyết, khóa giao thức thực nghiệm, chạy nhiều seed, thiết kế ablation có đối chứng, phân tích metric và sai số, chọn mô hình theo tiêu chí đã định, rồi viết model card để bàn giao kết quả một cách minh bạch.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xây dựng câu hỏi nghiên cứu và giả thuyết có thể kiểm chứng.
2. Thiết kế so sánh công bằng giữa baseline và mô hình đề xuất.
3. Lập ma trận ablation để tách đóng góp của từng thành phần.
4. Chạy repeated evaluation với nhiều seed và lưu kết quả ở cấp run/fold.
5. Tổng hợp metric, đo biến động và diễn giải đúng giới hạn thống kê.
6. Phân tích lỗi tổng thể, theo lớp và theo nhóm dữ liệu.
7. Chọn mô hình dựa trên hiệu năng, độ ổn định, chi phí và rủi ro.
8. Viết model card mô tả intended use, dữ liệu, đánh giá, giới hạn và giám sát.
9. Đóng gói artifact, cấu hình, mã nguồn và báo cáo để người khác tái lập.

## 1. Đề bài dự án và sản phẩm bàn giao

### 1.1. Bối cảnh

Giả sử nhóm đang xây dựng mô hình phân loại để dự đoán một sự kiện hiếm, chẳng hạn khách hàng có rời bỏ dịch vụ trong một khoảng thời gian xác định hay không. Nhóm đã có một baseline và một mô hình ứng viên sử dụng thêm một hoặc nhiều thành phần như:

- Xử lý mất cân bằng lớp.
- Feature engineering hoặc feature selection.
- Calibration xác suất.
- Điều chỉnh threshold theo chi phí nghiệp vụ.
- Một thuật toán hoặc cấu hình mô hình khác.

Nhiệm vụ cuối cùng là hoàn thiện nghiên cứu so sánh, xác định thành phần nào đóng góp vào kết quả và chuẩn bị thông tin để người khác hiểu cũng như đánh giá mô hình.

Đây là một khung dự án. Khi áp dụng, thay ví dụ bằng bài toán, dataset, nhãn, thời điểm dự đoán và ràng buộc thực tế của nhóm. Không điền số liệu giả định vào báo cáo như kết quả đã đo.

### 1.2. Ba câu hỏi bắt buộc

Nghiên cứu cần trả lời ít nhất ba câu hỏi:

1. **So sánh:** Mô hình ứng viên có cải thiện so với baseline trên cùng giao thức đánh giá không?
2. **Ablation:** Thành phần nào tạo ra cải thiện, và có thành phần nào không cần thiết hoặc làm kết quả xấu đi?
3. **Độ ổn định và phạm vi sử dụng:** Kết quả có ổn định qua nhiều lần chia/chạy không, và mô hình phù hợp với mục đích nào?

### 1.3. Sản phẩm bàn giao

| Sản phẩm | Nội dung tối thiểu |
| --- | --- |
| Research protocol | Câu hỏi, giả thuyết, dữ liệu, split, metric, seed và quy tắc chọn mô hình. |
| Experiment matrix | Danh sách baseline, full model và các ablation. |
| Fold/run records | Metric từng fold, từng seed và metadata để truy vết. |
| Analysis report | Tổng hợp, biến động, ablation, error analysis và trade-off. |
| Final model artifact | Pipeline/model đã fit, feature schema và model version. |
| Model card | Intended use, dữ liệu, đánh giá, giới hạn, rủi ro và monitoring. |
| Reproduction bundle | Code commit, config, split manifest, environment và hướng dẫn chạy lại. |

### 1.4. Phạm vi nghiên cứu phải được khóa

Trước khi chạy, hãy ghi rõ:

- Đơn vị quan sát là gì: khách hàng, giao dịch, thiết bị hay phiên truy cập.
- Nhãn được định nghĩa như thế nào và dự báo trước bao lâu.
- Thời điểm dự đoán và dữ liệu nào được phép sử dụng tại thời điểm đó.
- Đối tượng triển khai: người dùng/nhóm nào và môi trường nào.
- Hành động nào có thể được thực hiện dựa trên dự đoán.
- Hạn chế về latency, chi phí, giải thích, công bằng hoặc quyền riêng tư.

Nếu các điểm này thay đổi giữa hai mô hình, so sánh không còn cùng một bài toán.

## 2. Câu hỏi nghiên cứu và giả thuyết

### 2.1. Viết câu hỏi có thể kiểm chứng

Một câu hỏi mơ hồ như “mô hình mới có tốt hơn không?” chưa xác định tốt hơn theo tiêu chí nào. Hãy chỉ rõ metric chính, tập đánh giá và đơn vị so sánh.

Ví dụ:

> Trên cùng dataset snapshot và cùng GroupKFold split, mô hình ứng viên có cải thiện Average Precision so với logistic regression baseline, đồng thời không làm giảm recall dưới mức nghiệp vụ yêu cầu hay không?

### 2.2. Xác định metric chính và metric bảo vệ

Trước khi xem kết quả, chọn:

- **Primary metric:** tiêu chí chính dùng để so sánh, ví dụ Average Precision khi lớp dương hiếm.
- **Guardrail metrics:** các tiêu chí không được vi phạm, ví dụ recall tối thiểu, false positive rate, latency hoặc memory.
- **Diagnostic metrics:** các metric dùng để hiểu hành vi, ví dụ ROC-AUC, precision, recall, F1, calibration error và confusion matrix.

Không chọn metric chính sau khi đã nhìn bảng kết quả chỉ vì nó làm mô hình ứng viên trông tốt hơn. Nếu mục tiêu thay đổi, ghi lại lý do và xem đó là thay đổi protocol.

### 2.3. Đặt giả thuyết

Ví dụ:

- H1: Mô hình ứng viên có Average Precision cao hơn baseline.
- H2: Xử lý mất cân bằng giúp tăng recall lớp hiếm mà không làm precision giảm quá mức.
- H3: Feature engineering mới cải thiện metric chính qua nhiều split seed.
- H4: Calibration làm xác suất đáng tin cậy hơn, dù ranking metric có thể gần như không đổi.

Mỗi giả thuyết phải gắn với một phép so sánh có đối chứng. Không thể kết luận một thành phần có ích nếu đồng thời thay cả thuật toán, dữ liệu, feature set và threshold.

### 2.4. Xác định trước tiêu chí thành công

Có thể đặt tiêu chí như:

- Mức cải thiện tối thiểu của primary metric.
- Recall hoặc precision không thấp hơn ngưỡng nghiệp vụ.
- Chênh lệch metric giữa các seed không vượt mức chấp nhận.
- Latency p95 và tài nguyên nằm trong giới hạn.
- Không có nhóm quan trọng nào suy giảm vượt ngưỡng đã thống nhất.

Các ngưỡng cụ thể phải đến từ bài toán và chủ sở hữu nghiệp vụ. Nếu chưa có cơ sở, ghi là tiêu chí cần được phê duyệt thay vì tự tạo một con số có vẻ chính xác.

## 3. Khóa dữ liệu và giao thức đánh giá

### 3.1. Dataset snapshot

Mọi mô hình trong nghiên cứu phải dùng cùng dataset version hoặc các phiên bản được giải thích rõ. Ghi:

- Nguồn dữ liệu và thời điểm snapshot.
- Số mẫu, số đặc trưng và định nghĩa nhãn.
- Tỷ lệ lớp và số mẫu mỗi lớp.
- Quy tắc loại trùng, missing và lọc dữ liệu.
- Feature schema và cách tính đặc trưng.
- Hash hoặc ID tham chiếu snapshot.

Không dùng nhãn, feature hoặc quy tắc tiền xử lý khác nhau giữa baseline và ứng viên mà không đưa thay đổi đó vào experiment matrix.

### 3.2. Chọn split theo cấu trúc dữ liệu

| Cấu trúc dữ liệu | Cách chia thường phù hợp |
| --- | --- |
| Mẫu độc lập, phân loại | Stratified train/validation/test hoặc StratifiedKFold. |
| Nhiều bản ghi trên một khách hàng/thiết bị | Group split để tránh cùng group xuất hiện ở train và validation khi mục tiêu là generalize sang group mới. |
| Dữ liệu theo thời gian | Time-based split, rolling/forward validation. |
| Dữ liệu có không gian/địa điểm | Spatial hoặc group split theo vùng nếu cần đánh giá khả năng chuyển vùng. |

Split phải mô phỏng cách mô hình được dùng sau triển khai. Chia ngẫu nhiên không phù hợp nếu mục tiêu là dự báo tương lai hoặc dự đoán trên nhóm chưa từng xuất hiện.

### 3.3. Ngăn rò rỉ dữ liệu

Các bước học tham số từ dữ liệu phải được fit trong từng training fold:

- Imputation.
- Scaling.
- Encoding.
- Feature selection.
- Resampling.
- Calibration.
- Threshold selection nếu threshold được tối ưu từ dữ liệu.

Không fit các bước trên toàn bộ dataset trước khi cross-validation. Nếu dùng oversampling, chỉ thực hiện trên fold train; không tạo mẫu tổng hợp trước khi chia fold vì các mẫu gần nhau có thể lọt sang validation.

### 3.4. Giữ test set cuối cùng độc lập

Nếu có một test set được giữ lại, không dùng nó để chọn feature, tuning hyperparameter, threshold hoặc chọn giữa các ablation. Chỉ đánh giá mô hình đã được chọn theo protocol trên test set ở giai đoạn cuối.

Nếu dự án dùng nested cross-validation, outer folds ước lượng hiệu năng của toàn bộ quy trình lựa chọn mô hình; inner folds phục vụ tuning. Phải giải thích rõ tầng nào dùng để chọn và tầng nào dùng để báo cáo.

## 4. Xây dựng experiment matrix

### 4.1. Baseline, full model và ablation

Một experiment matrix nên có:

| ID | Cấu hình | Mục đích |
| --- | --- | --- |
| E0 | Baseline đơn giản | Mốc so sánh dễ hiểu và dễ tái lập. |
| E1 | Full model | Mô hình đầy đủ với tất cả thành phần đề xuất. |
| E2 | Full model bỏ xử lý mất cân bằng | Đo đóng góp của imbalance handling. |
| E3 | Full model bỏ feature engineering mới | Đo đóng góp của feature engineering. |
| E4 | Full model bỏ calibration | Đo đóng góp của calibration lên xác suất. |
| E5 | Full model với feature set tối giản | Đo trade-off giữa độ phức tạp và hiệu năng. |

Không phải dự án nào cũng cần mọi hàng. Chọn ablation theo thành phần thực sự là một phần của phương pháp được đề xuất.

### 4.2. Một ablation chỉ thay đổi yếu tố đang nghiên cứu

Để đo tác động của imbalance handling, giữ nguyên:

- Dataset snapshot.
- Split indices.
- Feature set.
- Estimator và hyperparameters.
- Seed policy.
- Metric và threshold policy.

Chỉ thay đổi việc có/không dùng phương pháp xử lý mất cân bằng. Nếu đồng thời đổi estimator và threshold, không thể quy chênh lệch cho imbalance handling.

### 4.3. Full model phải là cấu hình có thể dựng lại

Ghi đầy đủ:

- Các bước preprocessing.
- Feature list và thứ tự.
- Estimator và hyperparameters.
- Sampler và tham số.
- Calibration method.
- Threshold selection policy.
- Random seeds.
- Phiên bản thư viện.

Tên như “model-final” hoặc “best-v2” không đủ để nhận diện cấu hình. Dùng config file hoặc run metadata có version.

### 4.4. Ablation không phải lúc nào cũng cộng tính

Nếu bỏ một thành phần làm metric giảm, điều đó cho thấy thành phần có ích trong cấu hình đã thử. Nhưng các thành phần có thể tương tác: feature engineering chỉ hữu ích khi dùng với một estimator cụ thể, hoặc calibration chỉ thay đổi chất lượng xác suất chứ không thay đổi ranking.

Nếu cần đánh giá tương tác, thiết kế factorial experiment hoặc kiểm tra từng cặp thành phần. Không cộng các chênh lệch ablation riêng lẻ để suy ra hiệu quả của tổ hợp nếu chưa kiểm tra tương tác.

## 5. Thiết kế ablation có kiểm soát

### 5.1. Xác định câu hỏi cho từng hàng

Mỗi ablation nên có câu hỏi rõ:

- Bỏ thành phần nào?
- Thành phần đó tác động đến metric nào?
- Những yếu tố nào phải giữ cố định?
- Kết quả nào sẽ ủng hộ hoặc bác bỏ giả thuyết?

Ví dụ bảng kế hoạch:

| Thành phần | Full model | Ablation | Metric dự kiến nhạy |
| --- | --- | --- | --- |
| Resampling | Có | Không resampling | Recall, AP, precision |
| Feature engineering | Có | Dùng feature gốc | AP, subgroup metrics |
| Calibration | Có | Xác suất chưa calibration | Brier score, log loss, calibration curve |
| Feature selection | Có | Giữ toàn bộ feature đã định nghĩa | AP, latency, stability |

### 5.2. Phân biệt ablation và tuning

Ablation hỏi “thành phần có đóng góp không?”. Tuning hỏi “giá trị tham số nào tốt hơn?”. Không nên gọi việc thử nhiều threshold hoặc learning rate là ablation nếu không loại bỏ/thay đổi một thành phần có ý nghĩa.

### 5.3. Chọn baseline phù hợp

Baseline nên:

- Đơn giản và có thể giải thích.
- Dùng cùng dữ liệu và split.
- Có pipeline tiền xử lý hợp lệ.
- Được tuning ở mức công bằng nếu ứng viên cũng được tuning.
- Được ghi rõ giới hạn.

Không so sánh một baseline chưa được fit đúng hoặc dùng mặc định bất lợi với một mô hình ứng viên đã tuning sâu rồi kết luận ứng viên vượt trội.

### 5.4. Lập ma trận trước khi chạy

Ghi experiment ID, cấu hình, yếu tố thay đổi, seed list, split policy và metric. Sau khi chạy, không xóa các cấu hình có kết quả xấu. Kết quả âm tính là một phần của bằng chứng và giúp người khác hiểu lựa chọn cuối cùng.

## 6. Chạy nhiều lần và quản lý seed

### 6.1. Vì sao một lần chạy chưa đủ?

Kết quả có thể thay đổi do cách chia train/validation, khởi tạo và tính ngẫu nhiên trong estimator, resampling/augmentation, hyperparameter search hoặc thứ tự xử lý song song. Một seed duy nhất có thể tạo ra kết quả thuận lợi hoặc bất lợi. Repeated evaluation giúp quan sát độ nhạy của kết quả trước các nguồn biến động được kiểm soát.

### 6.2. Tách split seed và estimator seed

| Seed | Điều khiển | Khi thay đổi |
| --- | --- | --- |
| **split_seed** | Cách chia dữ liệu/fold | Train và validation samples có thể thay đổi. |
| **estimator_seed** | Thành phần ngẫu nhiên của mô hình | Split giữ nguyên nhưng fit có thể khác. |
| **sampler_seed** | Resampling/augmentation | Mẫu huấn luyện được tạo hoặc chọn có thể khác. |
| **search_seed** | Hyperparameter search | Các trial được chọn/thử có thể khác. |

Nếu chỉ thay split seed, ta đang đo biến động do cách chia. Nếu chỉ thay estimator seed, ta đang đo biến động do thuật toán. Muốn đánh giá cả hai, thiết kế nhiều run có ghi rõ từng seed.

### 6.3. Giữ split giống nhau giữa các mô hình

Trong mỗi repeat/fold, baseline, full model và tất cả ablation phải dùng đúng cùng train/validation indices. Đây là so sánh ghép cặp: các mô hình được đánh giá trên cùng những quan sát.

Không tạo một bộ cross-validation riêng cho từng mô hình rồi so sánh các mean như thể điều kiện đánh giá giống nhau. Lưu split manifest hoặc fingerprint để có thể xác minh.

### 6.4. Số lần lặp

Có thể bắt đầu với 5-fold và 3–5 split seeds nếu chi phí cho phép. Số lần lặp cần phụ thuộc kích thước dataset, số mẫu lớp hiếm, chi phí fit/inference, mức biến động quan sát được và độ chính xác cần thiết cho quyết định.

Không có số seed cố định đúng cho mọi dự án. Nếu metric vẫn dao động lớn, cần xem lại dữ liệu, split và thiết kế mô hình; chỉ tăng số lần chạy không sửa được một protocol sai.

### 6.5. Ghi một record cho mỗi fold và mỗi variant

Một record nên chứa:

- experiment_id, run_id, repeat_id, fold_id.
- variant_id hoặc ablation ID.
- split_seed, estimator_seed và các seed liên quan.
- split_id hoặc fingerprint.
- Dataset/model/code version.
- Metric, threshold, support và thời gian chạy.

Không ghi đè kết quả của seed cũ. Kết quả từng fold là bằng chứng gốc; summary chỉ là sản phẩm tổng hợp.

## 7. Metric và cách tổng hợp kết quả

### 7.1. Chọn metric theo mục tiêu

Với bài toán phân loại mất cân bằng:

- Average Precision (AP) thường hữu ích để đánh giá ranking của lớp dương hiếm.
- ROC-AUC đo khả năng xếp hạng hai lớp trên các threshold.
- Precision cho biết trong số dự đoán dương, tỷ lệ nào đúng.
- Recall cho biết mô hình tìm được bao nhiêu phần của lớp dương.
- F1 cân bằng precision và recall tại một threshold cụ thể.
- Brier score hoặc log loss đánh giá chất lượng xác suất.

Không dùng một metric thay cho tất cả. AP và ROC-AUC là ranking metrics; F1, precision và recall phụ thuộc threshold; Brier score và log loss quan tâm xác suất.

### 7.2. Threshold phải được xác định theo protocol

Nếu threshold được cố định theo nghiệp vụ, ghi giá trị và lý do. Nếu threshold được tối ưu, chỉ chọn trên training/inner-validation data của mỗi fold hoặc trên một validation set riêng đã định trước. Không chọn threshold tối ưu trên chính outer test fold rồi báo cáo metric đó như hiệu năng chưa nhìn thấy.

Khi so sánh ablation, dùng cùng threshold policy. Nếu mỗi variant có threshold riêng, ghi rõ vì đây là so sánh toàn bộ quy trình ra quyết định chứ không chỉ so sánh ranking của estimator.

### 7.3. Mean, standard deviation và khoảng biến động

Với metric \(M_{r,k}\) của repeat \(r\), fold \(k\), có thể báo cáo mean và standard deviation mô tả:

\[
\bar M=\frac{1}{N}\sum_{r,k}M_{r,k},
\qquad
s=\sqrt{\frac{1}{N-1}\sum_{r,k}(M_{r,k}-\bar M)^2}.
\]

Có thể bổ sung min/max hoặc percentile để cho thấy khoảng kết quả đã quan sát. Ghi rõ \(N\) là số fold records, số repeat summaries hay số lần chạy độc lập.

### 7.4. Không nhầm độ lệch chuẩn với khoảng tin cậy

Các fold trong cross-validation không độc lập vì tập train chồng lấn. Repeated CV còn dùng lại cùng dataset. Do đó, standard deviation giữa fold là mô tả biến động của quy trình đánh giá, không tự động là standard error của \(N\) quan sát độc lập.

Không lấy số fold làm cỡ mẫu độc lập để dựng confidence interval hoặc kiểm định t thông thường mà bỏ qua phụ thuộc. Nếu cần suy luận thống kê, chọn phương pháp phù hợp với thiết kế, hoặc dùng một test set độc lập với đơn vị lấy mẫu đúng (ví dụ group-level nếu quan sát phụ thuộc theo khách hàng).

### 7.5. So sánh ghép cặp

Với cùng split, tính chênh lệch:

\[
\Delta_{r,k}=M^{\text{candidate}}_{r,k}
-M^{\text{baseline}}_{r,k}.
\]

Báo cáo phân phối chênh lệch theo split và repeat giúp thấy mô hình ứng viên cải thiện nhất quán hay chỉ thắng ở một vài fold. Với metric mà thấp hơn là tốt hơn như log loss, RMSE hoặc latency, cần đổi dấu hoặc diễn giải chiều chênh lệch rõ ràng.

### 7.6. OOF metric và mean fold metric

Mean của các fold metric và metric tính trên toàn bộ out-of-fold predictions là hai đại lượng khác nhau. Với F1 hoặc AP, tính metric trên OOF predictions thường không bằng trung bình metric từng fold vì các metric này phi tuyến.

Nếu báo cáo OOF metric, bảo đảm mỗi mẫu chỉ có một dự đoán ngoài fold trong một repeat. Khi có nhiều repeat, không ghép mọi dự đoán lặp lại thành một tập độc lập; ghi cách tổng hợp theo repeat hoặc dùng quy trình được định nghĩa trước.

## 8. Thực hành: repeated CV và ablation bằng scikit-learn

### 8.1. Giả định dữ liệu

Ví dụ minh họa dưới đây giả định:

- X là DataFrame chỉ chứa numeric features đã được định nghĩa trong feature schema.
- y là pandas Series chứa nhãn nhị phân 0/1.
- Dữ liệu đủ số mẫu dương để mỗi validation fold có cả hai lớp.
- Split ngẫu nhiên phù hợp với cấu trúc dữ liệu; nếu có group hoặc thời gian, thay splitter bằng GroupKFold/StratifiedGroupKFold hoặc time-based split.
- Threshold 0.5 được cố định trước để minh họa precision/recall/F1; AP và ROC-AUC dùng score liên tục.

### 8.2. Định nghĩa các variant

Ta dùng logistic regression làm baseline và mô hình đầy đủ. Full model có class_weight="balanced" cùng feature selection; hai ablation lần lượt bỏ từng thành phần.

~~~python
from sklearn.feature_selection import SelectKBest, f_classif
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


def make_variants(n_features, estimator_seed):
    k = min(10, n_features)

    def build(class_weight, use_selection):
        steps = [
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
        if use_selection:
            steps.append(
                ("selection", SelectKBest(score_func=f_classif, k=k))
            )
        steps.append((
            "classifier",
            LogisticRegression(
                max_iter=2000,
                class_weight=class_weight,
                solver="liblinear",
                random_state=estimator_seed,
            ),
        ))
        return Pipeline(steps)

    return {
        "baseline": build(class_weight=None, use_selection=False),
        "full": build(class_weight="balanced", use_selection=True),
        "ablate_no_balance": build(
            class_weight=None,
            use_selection=True,
        ),
        "ablate_no_selection": build(
            class_weight="balanced",
            use_selection=False,
        ),
    }
~~~

Nếu có categorical features, thêm ColumnTransformer và encoder vào pipeline; không chuyển category thành số tùy tiện. Feature selection phải được fit trong pipeline của từng fold để tránh rò rỉ.

### 8.3. Chạy nhiều split seed trên cùng folds

~~~python
import pandas as pd
from sklearn.base import clone
from sklearn.metrics import (
    average_precision_score,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold

SPLIT_SEEDS = [17, 29, 41, 53, 67]
N_SPLITS = 5
THRESHOLD = 0.5
ESTIMATOR_SEED = 2025
records = []

for split_seed in SPLIT_SEEDS:
    splitter = StratifiedKFold(
        n_splits=N_SPLITS,
        shuffle=True,
        random_state=split_seed,
    )

    for fold_id, (train_idx, valid_idx) in enumerate(
        splitter.split(X, y),
        start=1,
    ):
        X_train, X_valid = X.iloc[train_idx], X.iloc[valid_idx]
        y_train, y_valid = y.iloc[train_idx], y.iloc[valid_idx]

        for variant_id, template in make_variants(
            X.shape[1],
            estimator_seed=ESTIMATOR_SEED,
        ).items():
            estimator = clone(template)
            estimator.fit(X_train, y_train)

            positive_index = list(estimator.classes_).index(1)
            score = estimator.predict_proba(X_valid)[:, positive_index]
            prediction = (score >= THRESHOLD).astype(int)

            records.append({
                "split_seed": split_seed,
                "estimator_seed": ESTIMATOR_SEED,
                "fold_id": fold_id,
                "variant_id": variant_id,
                "n_valid": len(y_valid),
                "positive_support": int((y_valid == 1).sum()),
                "average_precision": average_precision_score(
                    y_valid, score
                ),
                "roc_auc": roc_auc_score(y_valid, score),
                "precision": precision_score(
                    y_valid, prediction, zero_division=0
                ),
                "recall": recall_score(
                    y_valid, prediction, zero_division=0
                ),
                "f1": f1_score(y_valid, prediction, zero_division=0),
            })

results = pd.DataFrame(records)
~~~

Mỗi split seed tạo một bộ fold mới; estimator seed được giữ cố định để ví dụ này cô lập biến động do split. Trong từng fold, mọi variant dùng cùng train_idx và valid_idx, cùng estimator seed. Pipeline được clone để không mang trạng thái fit từ fold trước. Nếu muốn đo riêng biến động do estimator, giữ split indices cố định rồi lặp estimator seed trong một thí nghiệm khác.

### 8.4. Lưu kết quả gốc

~~~python
results.to_json(
    "fold_metrics.jsonl",
    orient="records",
    lines=True,
)
~~~

Trong project thực tế, bổ sung experiment_id, run_id, dataset version, feature schema version, model config hash, code commit, environment và split fingerprint trước khi ghi. Không chỉ giữ file summary.

### 8.5. Tổng hợp metric

~~~python
summary = (
    results
    .groupby("variant_id")
    .agg(
        ap_mean=("average_precision", "mean"),
        ap_std=("average_precision", "std"),
        roc_auc_mean=("roc_auc", "mean"),
        recall_mean=("recall", "mean"),
        f1_mean=("f1", "mean"),
        fold_records=("f1", "count"),
    )
    .reset_index()
)

print(summary.sort_values("ap_mean", ascending=False))
~~~

Bảng này mô tả mean/std qua fold records; không được gọi ap_std là standard error hoặc confidence interval. Cần giữ thêm bảng metric theo seed/fold để xem sự biến động.

## 9. Phân tích kết quả ablation

### 9.1. So sánh chênh lệch trên cùng split

Sau khi có fold records, so sánh full model với baseline theo từng cặp split:

~~~python
paired = results.pivot_table(
    index=["split_seed", "fold_id"],
    columns="variant_id",
    values="average_precision",
)

paired["delta_full_vs_baseline"] = (
    paired["full"] - paired["baseline"]
)

print(paired["delta_full_vs_baseline"].describe())
print(
    "Fraction of splits improved:",
    (paired["delta_full_vs_baseline"] > 0).mean(),
)
~~~

Chênh lệch dương nghĩa là full model có AP cao hơn baseline trên split đó. Tỷ lệ split cải thiện cho thấy tính nhất quán mô tả, không phải kiểm định ý nghĩa thống kê.

### 9.2. Đọc ablation theo thành phần

| So sánh | Câu hỏi | Diễn giải nếu full tốt hơn |
| --- | --- | --- |
| Full vs no balance | Xử lý mất cân bằng có đóng góp không? | Thành phần có thể cải thiện ranking/recall trong protocol này. |
| Full vs no selection | Feature selection có ích không? | Lọc feature có thể giảm nhiễu hoặc tăng tính gọn. |
| Full vs baseline | Toàn bộ phương pháp có cải thiện không? | Gói thay đổi có hiệu quả tổng thể; chưa chứng minh riêng từng thành phần. |

Đừng suy luận rằng một thành phần luôn có ích chỉ vì một lần ablation cho metric cao hơn. Kiểm tra mức chênh lệch, độ nhất quán qua seed, guardrail metrics và độ phức tạp bổ sung.

### 9.3. Ablation có thể làm metric khác nhau theo mục tiêu

Ví dụ, class weighting có thể tăng recall nhưng giảm precision tại threshold cố định. Calibration có thể cải thiện Brier score nhưng gần như không đổi AP. Feature selection có thể làm latency thấp hơn mà AP thay đổi rất ít.

Vì vậy, kết luận phải gắn với mục tiêu:

- Nếu ưu tiên ranking, đọc AP/ROC-AUC.
- Nếu ưu tiên tìm lớp dương, đọc recall cùng precision/false positives.
- Nếu cần xác suất để tính rủi ro, đọc calibration và proper scoring rules.
- Nếu bị giới hạn tài nguyên, đọc latency, memory và kích thước artifact.

### 9.4. Ghi cả kết quả âm tính

Nếu bỏ calibration không làm AP đổi, điều đó không có nghĩa calibration vô ích; có thể nó cải thiện độ tin cậy của xác suất. Nếu bỏ feature selection không làm AP giảm, thành phần này có thể không cần thiết cho mục tiêu ranking nhưng vẫn ảnh hưởng latency hoặc khả năng giải thích.

Không xóa ablation không cải thiện. Ghi kết quả và giới hạn của phép thử để tránh lặp lại các thí nghiệm không cần thiết.

## 10. Error analysis và phân tích theo nhóm

### 10.1. Xem confusion matrix và lỗi điển hình

Sau khi chọn threshold theo protocol, phân tích:

- False positives: mô hình cảnh báo nhưng sự kiện không xảy ra.
- False negatives: mô hình bỏ sót sự kiện.
- True positives và true negatives.
- Các vùng score gần threshold.
- Các trường hợp có score rất cao nhưng dự đoán sai.

Đừng chỉ xem vài ví dụ nổi bật. Tóm tắt số lượng, tỷ lệ và đặc trưng của nhóm lỗi để tránh chọn mẫu thuận theo giả thuyết.

### 10.2. Lưu prediction-level records

Để phân tích lỗi, cần lưu prediction cùng sample key giả danh, fold/run, nhãn thật, score, prediction, threshold và model version. Nếu dữ liệu nhạy cảm, chỉ lưu ID đã giả danh trong kho có phân quyền; không ghi raw PII vào báo cáo.

~~~python
prediction_records = pd.DataFrame({
    "sample_key": valid_sample_keys,
    "y_true": y_valid.to_numpy(),
    "score": score,
    "y_pred": prediction,
    "fold_id": fold_id,
    "split_seed": split_seed,
    "variant_id": variant_id,
})

prediction_records["error_type"] = "correct"
prediction_records.loc[
    (prediction_records.y_true == 0)
    & (prediction_records.y_pred == 1),
    "error_type",
] = "false_positive"
prediction_records.loc[
    (prediction_records.y_true == 1)
    & (prediction_records.y_pred == 0),
    "error_type",
] = "false_negative"
~~~

Đoạn mã giả định các biến validation đang thuộc cùng fold và variant. Trong vòng lặp thực nghiệm, hãy append records vào một collection có metadata đầy đủ thay vì ghi đè kết quả fold trước.

### 10.3. Phân tích theo nhóm

Nếu nghiệp vụ có các nhóm như khu vực, kênh đăng ký, loại khách hàng hoặc khoảng thời gian, báo cáo metric theo nhóm khi có đủ support và có cơ sở sử dụng hợp pháp.

| Nhóm phân tích | Metric nên xem | Lưu ý |
| --- | --- | --- |
| Lớp mục tiêu | Precision, recall, AP, support | Nhóm lớp hiếm có thể có biến động lớn. |
| Khu vực/kênh | Recall, false positive rate, support | Không so sánh nhóm có support quá nhỏ như kết luận chắc chắn. |
| Thời gian | Metric theo tháng/quý | Kiểm tra seasonality và thay đổi quy trình. |
| Nhóm nghiệp vụ | Metric và calibration | Xác định trước mục đích và quyền sử dụng thuộc tính. |

Không dùng thuộc tính nhạy cảm để tạo quyết định bất lợi hoặc để kết luận công bằng chỉ từ một metric. Nếu cần đánh giá fairness, định nghĩa tiêu chí, nhóm liên quan, pháp lý và quy trình review riêng.

### 10.4. Tìm nguyên nhân có thể hành động

Với từng nhóm lỗi lớn, kiểm tra:

- Lỗi nhãn hoặc định nghĩa outcome.
- Missing hoặc sai đơn vị ở một nguồn.
- Feature leakage hoặc feature không có sẵn tại thời điểm dự đoán.
- Nhóm dữ liệu ít xuất hiện trong train.
- Threshold không phù hợp với chi phí nghiệp vụ.
- Drift theo thời gian hoặc thay đổi quy trình.

Chỉ đề xuất thay đổi mô hình khi bằng chứng chỉ ra vấn đề có thể giải quyết bằng mô hình. Một số lỗi cần sửa data pipeline hoặc quy trình nghiệp vụ.

## 11. Calibration, threshold và chi phí quyết định

### 11.1. Ranking tốt không đồng nghĩa xác suất tốt

Một mô hình có AP cao có thể xếp hạng tốt nhưng xác suất dự đoán quá tự tin hoặc quá dè dặt. Nếu score được dùng như xác suất để tính expected cost hoặc phân bổ nguồn lực, cần đánh giá calibration.

Các công cụ thường dùng:

- Reliability diagram/calibration curve.
- Brier score.
- Log loss.
- Expected Calibration Error (ECE) với cách chia bin được công bố.

Calibration phải được fit trên dữ liệu validation riêng hoặc trong inner CV. Không fit calibrator trên outer test predictions rồi báo cáo hiệu năng như thể chưa dùng test.

### 11.2. Threshold gắn với chi phí

Threshold không phải thuộc tính cố định của thuật toán. Nếu false negative và false positive có chi phí khác nhau, threshold nên được chọn theo mục tiêu ra quyết định và nguồn lực xử lý.

Ví dụ:

\[
\text{Expected cost}(t)
=C_{FP}\cdot FP(t)+C_{FN}\cdot FN(t).
\]

Trong đó \(C_{FP}\) là chi phí false positive và \(C_{FN}\) là chi phí false negative. Các chi phí phải do nghiệp vụ xác định, không tự suy đoán từ metric.

### 11.3. Báo cáo threshold policy

Ghi:

- Threshold cố định hay được tối ưu.
- Tập dữ liệu dùng để chọn threshold.
- Mục tiêu tối ưu: F1, expected cost, recall constraint hoặc capacity.
- Số lượng cảnh báo dự kiến tại threshold.
- Precision/recall và confusion matrix.
- Quy tắc thay đổi threshold sau triển khai.

Nếu capacity chỉ cho phép xử lý 100 trường hợp mỗi ngày, top-k policy có thể phù hợp hơn threshold cố định; khi đó phải mô tả rõ ranking, số lượng và tie handling.

## 12. Chọn mô hình cuối cùng

### 12.1. Không chọn chỉ theo metric cao nhất

Quyết định cuối cùng nên cân nhắc:

| Tiêu chí | Câu hỏi |
| --- | --- |
| Primary metric | Mô hình có đáp ứng mục tiêu chính không? |
| Guardrail | Recall/precision/fairness/latency có vi phạm ngưỡng không? |
| Stability | Kết quả có dao động mạnh giữa seed/fold không? |
| Error profile | Lỗi tập trung ở nhóm hoặc tình huống nào? |
| Calibration | Xác suất có đủ đáng tin cho quyết định không? |
| Complexity | Có cần thêm thành phần và chi phí vận hành không? |
| Maintainability | Pipeline, feature contract và artifact có thể duy trì không? |

Nếu hai mô hình có metric gần nhau, mô hình đơn giản hơn, ổn định hơn hoặc ít tốn tài nguyên hơn có thể là lựa chọn hợp lý. Cần ghi rõ trade-off thay vì gọi một mô hình là tốt nhất trên mọi khía cạnh.

### 12.2. Quy trình chọn và refit

1. Dùng cross-validation/repeated runs để chọn cấu hình theo protocol.
2. Xác định hyperparameters, feature set, preprocessing, calibration và threshold policy.
3. Khóa lựa chọn trước khi đánh giá final test.
4. Refit pipeline trên toàn bộ training data được phép sử dụng.
5. Đánh giá đúng một lần trên final test set nếu có.
6. Lưu model artifact, feature schema, config và model version.

Final refit model không phải một fold model. Ghi rõ dữ liệu đã dùng để fit và giữ lại các fold artifacts nếu cần audit nghiên cứu.

### 12.3. Khi nào không nên phát hành?

Không phát hành chỉ vì một metric đạt mức cao nếu:

- Guardrail nghiệp vụ bị vi phạm.
- Kết quả không ổn định hoặc phụ thuộc vào một seed.
- Có lỗi nghiêm trọng ở một nhóm quan trọng.
- Dữ liệu huấn luyện không đại diện cho intended population.
- Feature leakage hoặc split leakage chưa được loại trừ.
- Không có cách tái lập hoặc giám sát sau triển khai.

Kết quả “chưa đủ bằng chứng để chọn” là kết luận hợp lệ. Có thể cần thêm dữ liệu, sửa protocol hoặc thu hẹp intended use.

## 13. Model card: mục đích và cấu trúc

### 13.1. Model card là gì?

Model card là tài liệu đi kèm một model version để mô tả mô hình được thiết kế cho mục đích nào, được đánh giá trên dữ liệu gì, hoạt động ra sao và có giới hạn/rủi ro nào. Nó giúp người sử dụng không suy rộng kết quả vượt quá bằng chứng.

Model card không thay thế research report. Research report giải thích phương pháp và bằng chứng so sánh; model card tóm tắt thông tin cần thiết để đánh giá và sử dụng một model version cụ thể.

### 13.2. Intended use và out-of-scope use

Phần intended use cần trả lời:

- Mô hình dự đoán điều gì?
- Dự đoán cho ai, ở đâu và tại thời điểm nào?
- Ai là người dùng dự kiến?
- Output được dùng để hỗ trợ quyết định nào?
- Có cần người có thẩm quyền xem xét trước hành động không?

Phần out-of-scope cần nêu các trường hợp không được suy rộng, ví dụ:

- Dùng cho nhóm dân số hoặc khu vực chưa được đánh giá.
- Dùng cho quyết định tự động có tác động lớn khi chưa có quy trình human review.
- Dùng dữ liệu ngoài miền hoặc sau thời điểm dự báo.
- Dùng score như xác suất đã calibration khi chưa kiểm chứng calibration.

### 13.3. Dataset và quy trình đánh giá

Model card cần mô tả:

- Nguồn, thời gian và phạm vi dữ liệu.
- Định nghĩa nhãn, đơn vị quan sát và thời điểm dự đoán.
- Số mẫu, tỷ lệ lớp và giới hạn dữ liệu.
- Split strategy và lý do chọn.
- Cách xử lý missing, feature engineering và resampling.
- Metric, threshold và phương pháp tổng hợp.
- Số seed/repeat/fold.

Không đưa dữ liệu cá nhân hoặc thông tin bí mật vào model card. Chỉ công bố số liệu tổng hợp và reference được phép chia sẻ.

### 13.4. Performance và subgroup performance

Trình bày primary metric, guardrail metrics và các kết quả quan trọng theo nhóm. Mỗi metric cần có support hoặc thông tin quy mô mẫu để người đọc biết độ tin cậy thực tế của phép đánh giá.

Nếu không đánh giá một nhóm, ghi rõ “chưa đánh giá” thay vì để người đọc hiểu rằng mô hình đã được kiểm tra trên mọi nhóm. Nếu metric không xác định do thiếu lớp hoặc thiếu support, ghi nguyên nhân.

### 13.5. Limitations, risks và monitoring

Model card phải nêu:

- Các giới hạn của dữ liệu và nhãn.
- Nhóm/tình huống mô hình hoạt động kém.
- Các loại lỗi có thể gây hậu quả.
- Giả định về feature availability và data quality.
- Rủi ro drift hoặc thay đổi quy trình nghiệp vụ.
- Biện pháp giám sát, escalation và rollback.
- Phiên bản mô hình, dữ liệu, feature schema và mã nguồn.

Không dùng các tuyên bố chung như “mô hình công bằng” hoặc “an toàn” nếu chưa có định nghĩa và đánh giá cụ thể.

## 14. Mẫu model card có thể bàn giao

Dưới đây là mẫu điền cho model version cuối. Những trường chưa có bằng chứng được ghi “Chưa ghi” hoặc “Chưa đánh giá”; không điền số giả định.

~~~markdown
# Model Card: [Tên mô hình]

## 1. Model details
- Model name: Chưa ghi
- Model version: Chưa ghi
- Owner/team: Chưa ghi
- Release date: Chưa ghi
- Code commit: Chưa ghi
- Dataset version: Chưa ghi
- Feature schema version: Chưa ghi
- Artifact reference/hash: Chưa ghi

## 2. Intended use
- Intended task: Chưa ghi
- Intended users: Chưa ghi
- Intended population/context: Chưa ghi
- Decision supported: Chưa ghi
- Human review requirement: Chưa ghi

## 3. Out-of-scope use
- Chưa đánh giá hoặc không được dùng cho: Chưa ghi

## 4. Data
- Data sources and time range: Chưa ghi
- Unit of observation: Chưa ghi
- Label definition and prediction horizon: Chưa ghi
- Sample count and class support: Chưa ghi
- Known data limitations: Chưa ghi
- Privacy and access constraints: Chưa ghi

## 5. Evaluation
- Split strategy: Chưa ghi
- Number of folds/repeats/seeds: Chưa ghi
- Primary metric: Chưa ghi
- Guardrail metrics: Chưa ghi
- Threshold/calibration policy: Chưa ghi
- Aggregation method: Chưa ghi

## 6. Results
- Overall results: Chưa đánh giá
- Results by relevant groups: Chưa đánh giá
- Error analysis: Chưa đánh giá
- Ablation findings: Chưa đánh giá
- Runtime/resource profile: Chưa đánh giá

## 7. Limitations and risks
- Known failure modes: Chưa ghi
- Groups or conditions with limited evidence: Chưa ghi
- Distribution shift risks: Chưa ghi
- Potential misuse: Chưa ghi

## 8. Monitoring and maintenance
- Input/schema monitoring: Chưa ghi
- Performance monitoring: Chưa ghi
- Review cadence/owner: Chưa ghi
- Escalation and rollback: Chưa ghi

## 9. Reproducibility
- Training/evaluation code: Chưa ghi
- Environment/lockfile: Chưa ghi
- Config and seeds: Chưa ghi
- Split manifest and result records: Chưa ghi
- Artifact location: Chưa ghi
~~~

### 14.1. Viết model card từ kết quả đã kiểm chứng

Mỗi con số trong model card phải truy được về result record hoặc report. Nếu model card ghi AP trung bình, phải nêu mean qua fold hay OOF AP; nếu ghi recall, phải ghi threshold. Nếu nói mô hình ổn định, nêu cách đo và số lần lặp.

### 14.2. Model card phải gắn với một version

Khi model, feature schema hoặc intended use thay đổi, xem xét phát hành model card version mới. Không dùng một model card chung cho nhiều model versions có khác biệt đáng kể về dữ liệu, feature hoặc hành vi.

## 15. Reproducibility bundle và cấu trúc thư mục

### 15.1. Những gì cần lưu

Một reproduction bundle tối thiểu gồm:

- Research protocol và experiment matrix.
- Config cho từng variant.
- Dataset snapshot reference và data dictionary.
- Split manifest/fingerprint.
- Fold/run metric records.
- Prediction artifacts đã giả danh nếu cần error analysis.
- Model artifact và feature schema.
- Code commit và dependency lock.
- Analysis report và model card.

### 15.2. Ví dụ cấu trúc artifact

~~~text
research/
  protocol.md
  experiment-matrix.csv
  configs/
    baseline.yaml
    full-model.yaml
    ablations.yaml
  splits/
    split-manifest.json
  results/
    fold-metrics.jsonl
    prediction-records.parquet
    summary-by-variant.csv
  models/
    model-version/
      pipeline.joblib
      feature-schema.json
      model-manifest.json
  reports/
    comparison-report.md
    model-card.md
  environment/
    requirements.lock
~~~

Đây là cấu trúc minh họa. Trong hệ thống thật, dataset và artifact có thể nằm trong kho riêng; báo cáo chỉ giữ URI hoặc ID có phân quyền. Không đưa dữ liệu nhạy cảm vào repository chỉ để tiện tái lập.

### 15.3. Manifest cho mỗi run

Manifest nên ghi:

- experiment_id, run_id, variant_id.
- dataset version và feature schema version.
- split strategy, repeat/fold và split fingerprint.
- split seed, estimator seed, sampler/search seed.
- hyperparameters và metric configuration.
- code commit và dependency/environment.
- model artifact reference/hash.
- thời điểm bắt đầu/kết thúc và trạng thái run.

Nếu run lỗi hoặc bị hủy, lưu trạng thái và nguyên nhân. Không bỏ record lỗi vì nó giúp giải thích tại sao số run thực tế khác số run dự kiến.

### 15.4. Hướng dẫn chạy lại

Hướng dẫn reproduction cần nêu:

1. Cách lấy đúng dataset snapshot và quyền truy cập.
2. Cách dựng environment theo lockfile/container.
3. Cách chạy một seed/fold để kiểm tra nhanh.
4. Cách chạy toàn bộ experiment matrix.
5. Cách tổng hợp metric và sinh report.
6. Cách so sánh với kết quả đã lưu và dung sai cho phép.

Không giả định người đọc biết các biến môi trường, đường dẫn hoặc secret nội bộ. Không commit secret vào bundle.

## 16. Báo cáo kết quả nghiên cứu

### 16.1. Bảng kết quả tổng hợp

| Variant | AP mean | AP std | ROC-AUC mean | Recall mean | F1 mean | Latency p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline | Chưa đo | Chưa đo | Chưa đo | Chưa đo | Chưa đo | Chưa đo |
| Full model | Chưa đo | Chưa đo | Chưa đo | Chưa đo | Chưa đo | Chưa đo |
| No imbalance handling | Chưa đo | Chưa đo | Chưa đo | Chưa đo | Chưa đo | Chưa đo |
| No feature selection | Chưa đo | Chưa đo | Chưa đo | Chưa đo | Chưa đo | Chưa đo |

Các ô “Chưa đo” chỉ là trường cần điền sau khi chạy. Khi có số liệu, ghi đơn vị, số fold/run và cách tổng hợp ngay dưới bảng.

### 16.2. Cấu trúc báo cáo

Một report ngắn gọn nhưng đủ bằng chứng có thể theo trình tự:

1. Tóm tắt mục tiêu và kết luận chính.
2. Câu hỏi nghiên cứu, giả thuyết và tiêu chí thành công.
3. Dataset, label definition và split protocol.
4. Baseline, full model và ablation design.
5. Metric, threshold và repeated-run protocol.
6. Kết quả theo fold/seed và summary.
7. Ablation findings và paired differences.
8. Error analysis và subgroup analysis.
9. Trade-off về latency, memory, complexity và calibration.
10. Model selection decision và giới hạn.
11. Model card và reproduction bundle references.

### 16.3. Viết kết luận có điều kiện

Kết luận tốt cần phân biệt:

- Điều dữ liệu chứng minh được.
- Điều chỉ là xu hướng quan sát.
- Điều chưa được kiểm tra.
- Điều cần thêm dữ liệu hoặc thử nghiệm.

Ví dụ cách diễn đạt:

> Trong các split đã đánh giá, full model có AP trung bình cao hơn baseline và cải thiện trên phần lớn split. Tuy nhiên, recall tại threshold đã định biến động giữa các nhóm; do đó kết quả hiện tại hỗ trợ thử nghiệm có giám sát trong phạm vi đã mô tả, chưa đủ cơ sở để triển khai tự động trên toàn bộ quần thể.

Đây là mẫu diễn đạt, không phải kết luận của một lần chạy thực tế. Hãy thay bằng kết quả và phạm vi đã được kiểm chứng.

## 17. Lỗi thường gặp khi hoàn thiện nghiên cứu

| Lỗi | Vì sao gây sai lệch? | Cách xử lý |
| --- | --- | --- |
| Chỉ báo cáo điểm cao nhất | Không thể hiện độ biến động hoặc tính lặp lại. | Lưu fold/run records và báo cáo mean, std, khoảng quan sát. |
| So sánh mô hình trên split khác nhau | Chênh lệch có thể do dữ liệu đánh giá. | Dùng cùng split indices cho mọi variant. |
| Thay nhiều thành phần trong một ablation | Không xác định được thành phần tạo ra thay đổi. | Mỗi ablation chỉ thay một yếu tố hoặc dùng thiết kế factorial. |
| Fit preprocessing trước khi chia fold | Rò rỉ thông tin từ validation/test. | Đặt preprocessing trong pipeline fit bên trong từng fold. |
| Chọn threshold trên outer test | Đánh giá bị optimistic bias. | Chọn threshold trong inner validation hoặc tập riêng. |
| Dùng một seed duy nhất | Kết quả có thể phụ thuộc cách chia may mắn. | Lặp nhiều split seed và ghi từng run. |
| Coi fold là quan sát độc lập | Bỏ qua sự chồng lấn của training sets. | Diễn giải độ lệch chuẩn như biến động mô tả; dùng suy luận phù hợp nếu cần. |
| Chỉ dùng một metric | Có thể bỏ qua precision, recall, calibration hoặc chi phí. | Chọn primary, guardrail và diagnostic metrics. |
| Gộp mean fold với OOF metric | Hai phép tổng hợp có thể khác nhau. | Ghi rõ định nghĩa và báo cáo riêng. |
| Bỏ qua kết quả ablation âm tính | Tạo thiên lệch công bố và mất thông tin. | Giữ tất cả cấu hình đã chạy, kể cả không cải thiện. |
| Chỉ phân tích lỗi tổng thể | Có thể bỏ sót nhóm có hiệu năng thấp. | Phân tích theo lớp, nhóm và thời gian với support. |
| Viết model card từ trí nhớ | Có thể mâu thuẫn với metric và protocol thực tế. | Mỗi tuyên bố phải truy về report hoặc result record. |
| Model card không ghi out-of-scope | Người dùng dễ áp dụng vượt bằng chứng. | Ghi rõ intended use, excluded use và human review. |
| Không lưu artifact/config/version | Người khác không thể tái lập kết quả. | Lưu model, schema, config, code commit, environment và split manifest. |

## 18. Bài tập tự luyện

### Đề bài

**Bài 1 — Research question.** Viết một câu hỏi nghiên cứu so sánh mô hình có primary metric và một guardrail metric.

**Bài 2 — Ablation.** Full model gồm class weighting và feature selection. Thiết kế hai ablation để đánh giá riêng từng thành phần và nêu yếu tố cần giữ cố định.

**Bài 3 — Leakage.** Vì sao feature selection phải được fit bên trong từng training fold?

**Bài 4 — Repeated runs.** Một nghiên cứu dùng 5-fold CV với 4 split seeds. Cần lưu những định danh nào để phân biệt các kết quả?

**Bài 5 — Fair comparison.** Vì sao các variant phải dùng cùng train/validation indices trong từng repeat/fold?

**Bài 6 — Metric.** Với lớp dương hiếm, giải thích vì sao AP, recall, precision và calibration trả lời các câu hỏi khác nhau.

**Bài 7 — Statistical interpretation.** Vì sao không nên lấy 20 fold records từ repeated CV làm 20 quan sát độc lập để kiểm định t thông thường?

**Bài 8 — Ablation result.** Full model có AP cao hơn baseline nhưng recall thấp hơn tại threshold cố định. Bạn sẽ báo cáo và phân tích điều này thế nào?

**Bài 9 — Error analysis.** Nêu các trường cần lưu trong prediction-level record để phân tích false positive và false negative.

**Bài 10 — Model card.** Nêu ít nhất sáu mục cần có trong model card và giải thích vì sao phải ghi out-of-scope use.

**Bài 11 — Reproduction.** Liệt kê artifact và metadata cần bàn giao để người khác tái lập một kết quả ablation.

**Bài 12 — Release decision.** Full model có metric chính tốt hơn nhưng hiệu năng một nhóm quan trọng thấp và biến động lớn. Có nên phát hành không? Nêu thông tin cần có trước khi quyết định.

### Gợi ý đối chiếu

1. Nêu bài toán, tập dữ liệu/split, primary metric và guardrail. Ví dụ: so sánh AP trên cùng GroupKFold splits, với recall không thấp hơn ngưỡng nghiệp vụ.
2. Ablation thứ nhất bỏ class weighting nhưng giữ feature selection; ablation thứ hai giữ class weighting nhưng bỏ feature selection. Giữ nguyên data, splits, estimator, hyperparameters còn lại, seeds và metric policy.
3. Nếu feature selection nhìn thấy validation fold trước khi đánh giá, thông tin từ validation ảnh hưởng danh sách feature; kết quả không còn là đánh giá ngoài mẫu.
4. experiment_id, run_id hoặc repeat_id, split_seed, fold_id, split_id, variant_id và dataset/model version.
5. So sánh ghép cặp loại bớt khác biệt do độ khó của split; chênh lệch phản ánh tốt hơn tác động của variant trên cùng quan sát.
6. AP đánh giá ranking của lớp dương; recall đo tỷ lệ lớp dương tìm được; precision đo độ chính xác trong các dự đoán dương; calibration đo độ khớp giữa xác suất dự đoán và tần suất thực tế.
7. Các fold dùng training sets chồng lấn và repeated CV dùng lại cùng dataset; giả định độc lập bị vi phạm.
8. Báo cáo cả hai metric, threshold, support và chênh lệch qua split. Phân tích trade-off và chi phí false positive/false negative; không kết luận tốt hơn chỉ từ AP.
9. Sample key giả danh, y_true, score, prediction, threshold, error type, fold/run/seed, variant/model version và nhóm/time metadata được phép dùng.
10. Model details/version, intended use, out-of-scope use, data, evaluation protocol/results, subgroup results, limitations/risks, monitoring, reproducibility. Out-of-scope ngăn người dùng suy rộng ngoài bằng chứng.
11. Protocol, experiment matrix, configs, dataset/split references, seeds, fold records, model artifact, feature schema, code commit, environment lockfile, model card và reproduction instructions.
12. Chưa nên phát hành tự động. Cần xem support và nguyên nhân nhóm suy giảm, độ ổn định qua seed, mức rủi ro, khả năng giảm thiểu, intended use hẹp hơn và human review. Ghi quyết định cùng người phê duyệt.

## 19. Checklist hoàn thiện dự án

Trước khi bàn giao, kiểm tra:

- [ ] Câu hỏi nghiên cứu, giả thuyết và tiêu chí thành công đã được ghi trước khi chạy.
- [ ] Dataset snapshot, label definition và feature schema được version hóa.
- [ ] Split strategy phản ánh cách dùng thật và tránh leakage.
- [ ] Baseline, full model và ablation dùng cùng split indices.
- [ ] Mỗi ablation chỉ thay đổi yếu tố đang nghiên cứu.
- [ ] Nhiều split seeds/repeats được chạy và ghi đầy đủ.
- [ ] Metric chính, guardrail, threshold và cách tổng hợp được định nghĩa.
- [ ] Fold/run records và prediction artifacts được lưu có thể truy vết.
- [ ] Error analysis theo lớp/nhóm/thời gian được thực hiện khi phù hợp.
- [ ] Kết quả âm tính và giới hạn đều được báo cáo.
- [ ] Mô hình cuối được chọn theo hiệu năng, stability, chi phí và rủi ro.
- [ ] Model card ghi intended use, out-of-scope, dữ liệu, đánh giá và monitoring.
- [ ] Model artifact, config, code commit, environment và split manifest được đóng gói.
- [ ] Một người khác có thể chạy lại protocol theo reproduction instructions.

## Ghi nhớ

- Một nghiên cứu so sánh cần protocol cố định, baseline công bằng, ablation có đối chứng và repeated runs.
- Mọi variant phải dùng cùng split trong mỗi fold để chênh lệch có thể so sánh ghép cặp.
- Ablation chỉ thay đổi thành phần đang nghiên cứu; các thành phần có thể tương tác nên không mặc định cộng tính.
- Lưu metric theo từng fold/seed trước khi tổng hợp; fold scores có phụ thuộc và không tự động là quan sát độc lập.
- Chọn primary metric, guardrail metrics và threshold policy trước khi xem kết quả.
- Error analysis cần nhìn false positives, false negatives, support và nhóm dữ liệu phù hợp.
- Chọn mô hình theo hiệu năng, stability, calibration, chi phí, maintainability và rủi ro.
- Model card mô tả một model version cụ thể, intended use, out-of-scope use, bằng chứng, giới hạn và monitoring.
- Reproduction bundle phải giữ config, data/split reference, code, environment, result records và model artifacts.
