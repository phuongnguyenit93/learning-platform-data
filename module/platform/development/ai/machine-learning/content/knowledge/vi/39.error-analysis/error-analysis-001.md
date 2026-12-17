# Xây dựng error taxonomy theo loại lỗi và điều kiện xảy ra

Khi mô hình học máy mắc lỗi, chỉ ghi nhận một con số như accuracy, MAE hoặc F1 thường chưa đủ để biết cần cải thiện điều gì. Hai mô hình có cùng error rate có thể thất bại theo những cách rất khác nhau: một mô hình bỏ sót lớp hiếm, mô hình kia cảnh báo nhầm quá nhiều; một mô hình sai chủ yếu ở dữ liệu thiếu, mô hình khác chỉ sai khi triển khai ở khu vực mới.

**Error taxonomy** là hệ thống phân loại lỗi có cấu trúc. Taxonomy giúp nhóm các trường hợp sai theo biểu hiện, điều kiện xuất hiện và nguyên nhân gốc có bằng chứng. Nhờ đó, nhóm phát triển có thể ưu tiên lỗi quan trọng, tìm ra mẫu lỗi lặp lại và chọn biện pháp cải thiện phù hợp.

Một taxonomy hữu ích cần phân biệt ba câu hỏi:

1. **Mô hình đã sai như thế nào?** Đây là biểu hiện quan sát được, chẳng hạn false negative, dự đoán lệch cao hoặc xếp hạng tài liệu liên quan quá thấp.
2. **Lỗi xảy ra trong điều kiện nào?** Đây là bối cảnh như nhóm người dùng, khoảng giá trị, thời điểm, nguồn dữ liệu, mức thiếu dữ liệu hoặc mức độ tự tin.
3. **Vì sao lỗi xảy ra?** Đây là giả thuyết nguyên nhân như nhãn sai, thiếu đặc trưng, dữ liệu ngoài phân phối, mô hình underfit hoặc lỗi tiền xử lý khi serving.

Không nên kết luận nguyên nhân chỉ từ biểu hiện. Một false negative có thể do threshold, nhãn sai, thiếu dữ liệu, concept drift hoặc giới hạn của mô hình. Taxonomy tốt ghi nhận biểu hiện trước, sau đó kiểm tra giả thuyết nguyên nhân bằng dữ liệu và thí nghiệm.

Trong mô-đun **AI_MACHINE_LEARNING**, bài này trình bày cách xây dựng taxonomy dùng được cho phân loại, hồi quy và các bài toán dự đoán khác; cách phân tích lỗi theo điều kiện; cách ghi nhận bằng chứng; và cách chuyển kết quả phân tích thành kế hoạch cải thiện có thể kiểm chứng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích mục đích và cấu trúc của error taxonomy.
2. Phân biệt error symptom, error condition và root cause.
3. Xây dựng nhóm lỗi theo dữ liệu, nhãn, đặc trưng, mô hình, quyết định và triển khai.
4. Phân tích lỗi phân loại bằng confusion matrix và metric theo từng nhóm.
5. Phân tích lỗi hồi quy bằng residual, độ lớn sai số và điều kiện dữ liệu.
6. Tạo error log có thể truy vết và gắn nhiều nhãn chẩn đoán cho một trường hợp.
7. Ưu tiên lỗi theo mức độ nghiêm trọng, tần suất, khả năng khắc phục và độ tin cậy của bằng chứng.
8. Thiết kế thí nghiệm để xác nhận nguyên nhân và đánh giá hiệu quả của biện pháp sửa lỗi.

## 1. Error taxonomy là gì?

### 1.1. Từ một con số tổng hợp đến các nhóm lỗi

Giả sử một mô hình phân loại có accuracy 88%. Con số này không cho biết:

- Mô hình bỏ sót bao nhiêu trường hợp dương tính.
- Lỗi tập trung ở lớp nào hoặc nhóm dữ liệu nào.
- Lỗi xuất hiện ở mẫu thiếu dữ liệu hay ở mẫu có giá trị cực đoan.
- Mô hình có dự đoán sai với confidence cao hay chỉ ở vùng ranh giới.
- Lỗi có tăng theo thời gian hoặc khác nhau giữa các nguồn dữ liệu hay không.

Error taxonomy bổ sung cấu trúc cho các trường hợp sai để trả lời các câu hỏi đó.

### 1.2. Ba lớp thông tin cần tách biệt

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Biểu hiện lỗi (symptom) | Mô hình sai theo cách nào? | False negative, residual dương lớn, relevant item ở rank thấp |
| Điều kiện (condition) | Lỗi xuất hiện ở đâu hoặc khi nào? | Nhóm khách hàng mới, missing rate cao, tháng cao điểm |
| Nguyên nhân gốc (root cause) | Cơ chế nào tạo ra lỗi? | Nhãn sai, thiếu feature, concept drift, threshold không phù hợp |

Biểu hiện và điều kiện thường có thể xác định trực tiếp từ prediction log. Nguyên nhân gốc thường cần thêm điều tra, đối chiếu dữ liệu, kiểm tra pipeline hoặc thí nghiệm.

### 1.3. Taxonomy không nhất thiết là cây loại trừ lẫn nhau

Một mẫu có thể đồng thời:

- Là false negative.
- Thuộc nhóm khách hàng mới.
- Có missing rate cao.
- Có OOD score lớn.
- Có xác suất dự đoán sát threshold.

Vì vậy, nên dùng taxonomy nhiều nhãn (multi-label) cho điều kiện và giả thuyết nguyên nhân. Có thể chọn một nhóm biểu hiện chính để thống kê, nhưng không nên ép mọi trường hợp chỉ có một nguyên nhân duy nhất.

### 1.4. Mục tiêu của taxonomy

Taxonomy được xây dựng để:

- Tìm lỗi lặp lại thay vì xử lý từng mẫu riêng lẻ.
- Xác định nhóm dữ liệu có hiệu quả thấp.
- Phân biệt lỗi do dữ liệu, biểu diễn, mô hình, ngưỡng và hệ thống.
- Ước lượng tác động nếu sửa một nhóm lỗi.
- Tạo bộ regression tests để lỗi cũ không tái xuất hiện.
- Theo dõi xem thay đổi mô hình có chuyển lỗi từ nhóm này sang nhóm khác hay không.

Taxonomy không phải danh sách tên lỗi để điền cho đủ. Mỗi nhóm cần có định nghĩa, điều kiện gán nhãn, bằng chứng cần thu thập và hành động tiếp theo.

## 2. Cấu trúc taxonomy tổng quát

Một cấu trúc thực tế có thể chia thành sáu nhóm nguyên nhân gốc tiềm năng:

| Mã | Nhóm | Phạm vi |
| --- | --- | --- |
| DATA | Chất lượng và phạm vi dữ liệu | Thiếu, sai định dạng, outlier, duplicate, coverage, sampling |
| LABEL | Chất lượng nhãn | Nhãn sai, mơ hồ, không nhất quán, trễ hoặc thiếu nhãn |
| FEATURE | Biểu diễn và đặc trưng | Thiếu feature, encoding sai, leakage, tương tác chưa được biểu diễn |
| MODEL | Khả năng học và mô hình hóa | Underfitting, overfitting, giả định mô hình, tối ưu chưa hội tụ |
| DECISION | Quy tắc ra quyết định | Threshold, calibration, chi phí FP/FN, chính sách hậu xử lý |
| SYSTEM | Phân phối và hệ thống triển khai | Distribution shift, train-serving skew, lỗi schema, độ trễ hoặc fallback |

Các mã này là nhóm điều tra nguyên nhân, không phải nhãn tự động cho mọi lỗi. Một lỗi có thể liên quan đến nhiều nhóm, ví dụ dữ liệu thiếu làm feature mất thông tin, khiến mô hình underfit ở một phân khúc.

### 2.1. DATA — lỗi chất lượng và phạm vi dữ liệu

Các dạng thường gặp:

- **DATA-MISSING:** giá trị thiếu, thiếu theo nhóm hoặc thiếu có hệ thống.
- **DATA-INVALID:** giá trị sai kiểu, sai đơn vị, ngoài miền hợp lệ hoặc vi phạm ràng buộc.
- **DATA-DUPLICATE:** bản ghi trùng hoặc gần trùng làm sai cách chia và đánh giá.
- **DATA-OUTLIER:** giá trị cực đoan là lỗi đo lường hoặc trường hợp thật nhưng hiếm.
- **DATA-COVERAGE:** train thiếu một nhóm, điều kiện, khoảng giá trị hoặc tổ hợp đặc trưng quan trọng.
- **DATA-SAMPLING:** mẫu train không đại diện cho quần thể cần dự đoán.

Không phải mọi outlier đều là lỗi dữ liệu. Một giao dịch có giá trị rất lớn có thể là sự kiện thật và quan trọng. Cần phân biệt lỗi nhập liệu với trường hợp hiếm nhưng hợp lệ.

### 2.2. LABEL — lỗi nhãn

Các dạng thường gặp:

- **LABEL-INCORRECT:** nhãn gán sai so với bằng chứng.
- **LABEL-AMBIGUOUS:** định nghĩa lớp không rõ hoặc hai người gán nhãn có thể hiểu khác nhau.
- **LABEL-INCONSISTENT:** cùng trường hợp nhưng được gán nhãn khác nhau giữa người hoặc thời điểm.
- **LABEL-DELAYED:** nhãn chỉ xuất hiện sau khi sự kiện xảy ra một thời gian.
- **LABEL-INCOMPLETE:** một số mẫu chưa được xác minh nhưng bị xem nhầm là negative.
- **LABEL-LEAKAGE:** nhãn hoặc thông tin phát sinh sau thời điểm dự đoán lọt vào feature.

Nhãn tham chiếu cũng có thể sai. Trước khi sửa mô hình, cần kiểm tra liệu mô hình có đang bị đánh giá theo nhãn không nhất quán hay không.

### 2.3. FEATURE — lỗi biểu diễn

Các dạng thường gặp:

- **FEATURE-MISSING-SIGNAL:** thiếu biến có ý nghĩa dự đoán.
- **FEATURE-ENCODING:** mã hóa category, đơn vị hoặc giá trị thứ tự sai.
- **FEATURE-TRANSFORM:** scaling, imputation, log transform hoặc tạo tương tác không phù hợp.
- **FEATURE-LEAKAGE:** feature chứa thông tin tương lai hoặc thông tin của target.
- **FEATURE-STALE:** feature cũ, cập nhật chậm hoặc không có tại thời điểm serving.
- **FEATURE-INTERACTION:** mô hình không biểu diễn được tương tác cần thiết giữa các biến.

Feature có tương quan với target trong train không có nghĩa nó hợp lệ. Cần kiểm tra thời điểm feature có sẵn và cách nó được tạo trong production.

### 2.4. MODEL — lỗi học và mô hình hóa

Các dạng thường gặp:

- **MODEL-UNDERFIT:** mô hình quá đơn giản hoặc regularization quá mạnh.
- **MODEL-OVERFIT:** mô hình khớp nhiễu hoặc chi tiết riêng của train.
- **MODEL-ASSUMPTION:** giả định dạng hàm, khoảng cách hoặc phân phối không phù hợp.
- **MODEL-OPTIMIZATION:** chưa hội tụ, learning rate hoặc số vòng lặp không phù hợp.
- **MODEL-IMBALANCE:** mô hình học kém lớp hiếm do dữ liệu hoặc hàm loss.
- **MODEL-CALIBRATION:** score hoặc xác suất không phản ánh tần suất thực tế.

MODEL-CALIBRATION có thể dẫn đến quyết định sai dù thứ tự score vẫn tốt. Cần phân biệt khả năng xếp hạng với độ tin cậy của xác suất.

### 2.5. DECISION — lỗi ngưỡng và chính sách

Các dạng thường gặp:

- **DECISION-THRESHOLD:** threshold không phù hợp với mục tiêu hoặc chi phí.
- **DECISION-COST:** hàm tối ưu không phản ánh mức độ nghiêm trọng khác nhau của lỗi.
- **DECISION-POSTPROCESS:** quy tắc lọc, làm tròn, giới hạn hoặc ghép kết quả làm thay đổi dự đoán.
- **DECISION-ABSTAIN:** cơ chế từ chối hoặc chuyển cho người xử lý chưa phù hợp.

Một mô hình có thể tạo score tốt nhưng hệ thống vẫn ra quyết định kém do threshold hoặc chính sách hậu xử lý.

### 2.6. SYSTEM — lỗi phân phối và triển khai

Các dạng thường gặp:

- **SYSTEM-COVARIATE-SHIFT:** phân phối đầu vào thay đổi.
- **SYSTEM-LABEL-SHIFT:** tỷ lệ lớp thay đổi.
- **SYSTEM-CONCEPT-DRIFT:** quan hệ giữa feature và target thay đổi.
- **SYSTEM-TRAIN-SERVE-SKEW:** feature được tạo khác nhau lúc train và serving.
- **SYSTEM-SCHEMA:** tên cột, kiểu dữ liệu, thứ tự hoặc schema thay đổi.
- **SYSTEM-LATENCY:** dữ liệu hoặc feature đến quá muộn.
- **SYSTEM-FALLBACK:** lỗi dự phòng, default hoặc nhánh xử lý khi model không khả dụng.

Một lỗi chỉ xuất hiện sau triển khai có thể nằm ở hệ thống tạo feature, chứ không nhất thiết ở thuật toán học.

## 3. Phân biệt symptom, condition và root cause

### 3.1. Symptom: ghi nhận điều quan sát được

Với classification, symptom có thể là:

- False positive: dự đoán positive trong khi nhãn là negative.
- False negative: dự đoán negative trong khi nhãn là positive.
- Sai lớp cụ thể trong bài toán nhiều lớp.
- Dự đoán sai với confidence cao.
- Dự đoán sát decision threshold.

Với regression:

- Residual dương lớn: mô hình dự đoán thấp hơn thực tế.
- Residual âm lớn: mô hình dự đoán cao hơn thực tế.
- Sai số tuyệt đối lớn.
- Sai số tăng theo quy mô target.
- Sai số tập trung ở một khoảng feature hoặc một giai đoạn.

Với ranking:

- Kết quả liên quan nằm quá sâu.
- Kết quả không liên quan đứng trên kết quả liên quan.
- Không có kết quả liên quan trong top K.
- Ranking tốt với query phổ biến nhưng kém với query hiếm.

### 3.2. Condition: mô tả bối cảnh

Điều kiện nên được xác định từ thông tin có sẵn và có ý nghĩa nghiệp vụ:

- Nhóm khách hàng, khu vực, thiết bị hoặc nguồn dữ liệu.
- Khoảng giá trị của một feature hoặc target.
- Mức missingness, số feature ngoài miền hoặc số category mới.
- Thời gian, mùa vụ, ngày trong tuần hoặc giai đoạn chính sách.
- Mức độ tự tin, anomaly score hoặc khoảng cách đến threshold.
- Kích thước mẫu, độ hiếm của lớp hoặc số candidate.

Condition mô tả nơi lỗi xuất hiện, nhưng chưa chứng minh nguyên nhân.

### 3.3. Root cause: giả thuyết cần bằng chứng

Ví dụ một nhóm khách hàng mới có false negative cao. Có nhiều giả thuyết:

1. Train thiếu khách hàng thuộc nhóm đó.
2. Feature hành vi của nhóm mới có phân phối khác.
3. Nhãn của nhóm đó được thu thập trễ.
4. Threshold hiện tại không phù hợp với chi phí bỏ sót.
5. Feature được tính khác nhau giữa train và production.

Không nên gán ngay lỗi này cho distribution shift chỉ vì đó là nhóm mới. Cần kiểm tra phân phối, nhãn, pipeline và kết quả khi điều chỉnh threshold.

### 3.4. Bảng chẩn đoán symptom–condition–hypothesis

| Symptom | Condition | Giả thuyết có thể kiểm tra | Bằng chứng cần xem |
| --- | --- | --- | --- |
| False negative cao | Lớp hiếm | Threshold quá cao hoặc train thiếu positive | Recall theo threshold, prevalence, số mẫu positive |
| Residual dương lớn | Target rất cao | Mô hình underpredict phần đuôi | Residual theo quantile target, coverage vùng giá trị cao |
| False positive tăng | Khu vực mới | Covariate hoặc concept shift | Feature distribution, label rate, performance theo khu vực |
| Sai với missing rate cao | Bản ghi thiếu nhiều trường | Imputation làm mất tín hiệu | Error theo missingness, pattern thiếu, ablation |
| Sai với category mới | Nguồn dữ liệu mới | Encoding hoặc train-serving skew | Tần suất unknown category, schema và encoder |
| Ranking kém | Query hiếm | Candidate generation thiếu kết quả liên quan | Candidate recall, relevance labels, NDCG theo query frequency |

Một hàng trong bảng là giả thuyết điều tra, không phải kết luận. Chỉ nâng thành root cause đã xác nhận khi có bằng chứng tái hiện hoặc thí nghiệm hỗ trợ.

## 4. Xây dựng error log

### 4.1. Những trường nên lưu

Một error record nên chứa đủ thông tin để tái hiện và phân tích:

| Trường | Ý nghĩa |
| --- | --- |
| sample_id | Mã mẫu hoặc mã tham chiếu đã được bảo vệ |
| prediction_time | Thời điểm mô hình đưa ra dự đoán |
| model_version | Phiên bản model và pipeline |
| data_version | Phiên bản dữ liệu hoặc nguồn dữ liệu |
| y_true | Nhãn tham chiếu sau khi được xác minh |
| y_pred | Dự đoán hoặc hành động đã chọn |
| score/probability | Score hoặc xác suất trước threshold |
| error_symptom | Loại biểu hiện, ví dụ FP, FN hoặc residual lớn |
| conditions | Các điều kiện liên quan đến mẫu |
| root_cause_hypotheses | Các giả thuyết đang điều tra |
| evidence | Liên kết đến kiểm tra, truy vấn hoặc kết quả thí nghiệm |
| severity | Mức độ tác động nếu lỗi xảy ra |
| review_status | Chưa xem, đang điều tra, đã xác nhận, chưa rõ |

Không lưu dữ liệu nhạy cảm không cần thiết trong error log. Dùng ID đã được kiểm soát và tuân thủ chính sách truy cập dữ liệu của hệ thống.

### 4.2. Ghi nhận cả mẫu đúng

Chỉ lưu các mẫu sai sẽ khiến ta khó biết một điều kiện có thực sự làm tăng error rate hay không. Ví dụ, có 20 false negative ở nhóm A không đủ kết luận nhóm A có vấn đề nếu nhóm đó có 10.000 mẫu và nhóm B chỉ có 100 mẫu.

Hãy lưu hoặc có thể truy xuất cả dự đoán đúng và sai để tính:

\[
ErrorRate_g=
\frac{\text{số lỗi trong nhóm }g}
{\text{tổng số mẫu trong nhóm }g}.
\]

Đồng thời báo số mẫu và số lỗi tuyệt đối. Một tỷ lệ cao trên nhóm chỉ có vài mẫu có thể rất bất ổn.

### 4.3. Một mẫu có thể có nhiều condition tags

Ví dụ một false negative có thể được gắn:

- symptom = FN.
- condition = missing_rate_high.
- condition = new_region.
- condition = score_near_threshold.
- hypothesis = feature_coverage_issue (chưa xác nhận).

Giữ hypothesis riêng với condition để tránh biến tương quan thành kết luận nhân quả.

### 4.4. Ví dụ tạo error log cho classification

Đoạn mã sau giả định nhãn positive được mã hóa là 1, threshold là 0,5 và dữ liệu đã có cột missing_rate cùng cờ ood_flag. Các cờ condition được tạo độc lập; một mẫu có thể đồng thời thỏa nhiều điều kiện.

~~~python
import numpy as np
import pandas as pd

audit = pd.DataFrame({
    "sample_id": sample_ids,
    "y_true": y_true,
    "probability": probability,
    "missing_rate": missing_rate,
    "ood_flag": ood_flag,
})

threshold = 0.5
audit["y_pred"] = (
    audit["probability"] >= threshold
).astype(int)

audit["is_error"] = audit["y_pred"] != audit["y_true"]
audit["error_symptom"] = np.select(
    [
        audit["is_error"] & (audit["y_true"] == 1),
        audit["is_error"] & (audit["y_true"] == 0),
    ],
    [
        "false_negative",
        "false_positive",
    ],
    default="correct",
)

audit["condition_high_missing"] = (
    audit["missing_rate"] >= 0.30
)
audit["condition_ood"] = audit["ood_flag"].astype(bool)
audit["condition_near_threshold"] = (
    (audit["probability"] - threshold).abs() <= 0.05
)

error_summary = (
    audit.groupby("error_symptom", dropna=False)
    .size()
    .rename("count")
    .reset_index()
)

print(error_summary)
~~~

Các cờ trên giúp tìm nhóm cần xem xét. Chúng không tự chứng minh missingness hoặc OOD là nguyên nhân gây lỗi. Cần so sánh error rate với nhóm đối chứng và điều tra các mẫu cụ thể.

## 5. Phân tích lỗi phân loại

### 5.1. Bắt đầu từ confusion matrix

Với bài toán nhị phân:

| | Thực tế positive | Thực tế negative |
| --- | ---: | ---: |
| Dự đoán positive | TP | FP |
| Dự đoán negative | FN | TN |

- False positive là cảnh báo nhầm.
- False negative là bỏ sót trường hợp positive.

Hai loại lỗi có thể có chi phí rất khác nhau. Trong phát hiện gian lận, false negative có thể bỏ lọt tổn thất; false positive có thể làm phiền khách hàng hợp lệ. Trong sàng lọc y tế, chi phí bỏ sót có thể nghiêm trọng hơn cảnh báo nhầm, nhưng quy trình xác nhận tiếp theo cũng quan trọng.

### 5.2. Ví dụ số liệu

Giả sử tập đánh giá có 1.000 mẫu:

- TP = 72.
- FN = 28.
- FP = 90.
- TN = 810.

Ta có:

\[
Accuracy=\frac{TP+TN}{1000}
=\frac{882}{1000}=0{,}882.
\]

\[
Precision=\frac{72}{72+90}\approx0{,}444.
\]

\[
Recall=\frac{72}{72+28}=0{,}72.
\]

Mô hình tìm được 72% positive, nhưng chỉ khoảng 44,4% cảnh báo là đúng. Nếu chỉ nhìn accuracy 88,2%, vấn đề về false positives có thể bị che khuất.

### 5.3. Phân tích theo lớp và theo nhóm

Với classification nhiều lớp, tạo confusion matrix theo từng lớp và xem các cặp nhãn thường nhầm lẫn. Ví dụ, một mô hình phân loại loại sản phẩm có thể nhầm hai loại có hình dạng gần giống, trong khi các loại khác được phân biệt tốt.

Tiếp theo, chia metric theo:

- Khu vực hoặc nguồn dữ liệu.
- Nhóm tuổi hoặc phân khúc nghiệp vụ khi được phép và phù hợp.
- Khoảng giá trị feature.
- Missingness.
- Thời gian.
- Nhóm confidence.

Không nên tạo quá nhiều slice rồi chỉ báo những slice có error cao nhất. Việc tìm slice cần có quy tắc, số mẫu tối thiểu và kiểm tra trên dữ liệu độc lập để tránh phát hiện giả do thử quá nhiều nhóm.

### 5.4. Phân tích confidence và calibration

Chia dự đoán thành các khoảng xác suất, chẳng hạn [0,0.1), [0.1,0.2), …, [0.9,1.0]. Trong mỗi bin, so sánh confidence trung bình với tỷ lệ positive thực tế.

Nếu nhóm dự đoán xác suất 0,9 chỉ đúng 70% thì mô hình overconfident ở vùng đó. Calibration kém có thể làm threshold hoặc quyết định theo chi phí hoạt động không như mong đợi.

Phân biệt:

- **Ranking error:** thứ tự score không tốt.
- **Calibration error:** xác suất không phản ánh tần suất.
- **Threshold error:** ngưỡng chuyển score thành hành động không phù hợp.

Một mô hình có thể xếp hạng tốt nhưng calibration kém; hoặc calibration hợp lý nhưng threshold không phản ánh chi phí nghiệp vụ.

## 6. Phân tích lỗi hồi quy

### 6.1. Residual

Với mẫu i, residual được định nghĩa:

\[
e_i=y_i-\hat y_i.
\]

- Residual dương: dự đoán thấp hơn giá trị thực.
- Residual âm: dự đoán cao hơn giá trị thực.
- Residual gần 0: dự đoán gần giá trị thực.

MAE hoặc RMSE tóm tắt độ lớn sai số nhưng không cho biết sai số có cấu trúc hay không. Phân tích residual giúp tìm ra những điều kiện mà mô hình dự đoán lệch có hệ thống.

### 6.2. Residual theo giá trị dự đoán

Vẽ residual theo predicted value:

- Dải điểm ngẫu nhiên quanh 0: không thấy cấu trúc rõ ràng.
- Hình phễu: phương sai sai số thay đổi theo mức dự đoán (heteroscedasticity).
- Đường cong: mô hình có thể bỏ sót quan hệ phi tuyến.
- Cụm điểm lệch một phía: có thể có nhóm dữ liệu hoặc regime riêng.

Nếu residual thay đổi theo quy mô target, một metric trung bình có thể che giấu việc mô hình dự đoán kém ở phần đuôi phân phối.

### 6.3. Residual theo feature và điều kiện

Phân tích residual theo:

- Từng feature quan trọng.
- Quantile của target.
- Nhóm địa lý hoặc nguồn dữ liệu.
- Thời điểm, mùa vụ hoặc giai đoạn chính sách.
- Missingness và outlier flags.

Ví dụ mô hình dự đoán thời gian giao hàng có residual dương lớn ở giờ cao điểm. Đây là biểu hiện underprediction trong điều kiện giao thông cao; nguyên nhân có thể là thiếu feature traffic theo thời điểm hoặc quan hệ đã thay đổi.

### 6.4. Phân biệt lỗi ngẫu nhiên và lỗi có hệ thống

Lỗi ngẫu nhiên thường không tập trung rõ theo điều kiện và khó dự đoán từ một nhóm feature cụ thể. Lỗi có hệ thống thường có pattern lặp lại:

- Mô hình luôn dự đoán thấp ở giá trị target lớn.
- Sai số tăng ở một khu vực.
- Sai số có tính chu kỳ theo thời gian.
- Một nhóm feature thiếu làm dự đoán lệch theo cùng hướng.

Pattern có hệ thống thường gợi ý cơ hội cải thiện bằng dữ liệu, feature, mô hình hoặc quy trình triển khai.

### 6.5. Ví dụ residual

Một mô hình dự báo nhu cầu có MAE tổng thể là 8 đơn vị. Khi chia theo mức nhu cầu:

| Nhóm nhu cầu thực | MAE | Mean residual |
| --- | ---: | ---: |
| Thấp | 3 | -0,5 |
| Trung bình | 6 | 1,0 |
| Cao | 18 | 12,0 |

Nhóm nhu cầu cao có MAE và mean residual lớn, cho thấy mô hình thường dự đoán thấp trong nhóm này. Cần kiểm tra số mẫu, khoảng thời gian, feature sẵn có và các sự kiện đặc biệt trước khi kết luận mô hình thiếu khả năng ngoại suy.

## 7. Điều kiện dữ liệu và phân tích theo slice

### 7.1. Slice analysis

Slice analysis chia tập đánh giá thành các nhóm có ý nghĩa để so sánh hiệu quả:

- Theo nhóm nghiệp vụ.
- Theo khoảng feature.
- Theo thời gian.
- Theo nguồn hoặc thiết bị.
- Theo độ đầy đủ dữ liệu.
- Theo confidence hoặc độ khó.

Với mỗi slice, báo ít nhất:

- Số mẫu.
- Số lỗi.
- Error rate hoặc metric phù hợp.
- Khoảng bất định khi có thể.
- So sánh với baseline hoặc nhóm tham chiếu.

### 7.2. Không chỉ nhìn tỷ lệ lỗi

Giả sử nhóm A có error rate 20% trên 10 mẫu và nhóm B có error rate 12% trên 10.000 mẫu. Nhóm A có tỷ lệ cao hơn nhưng chỉ có hai lỗi; ước lượng có thể rất không ổn định. Nhóm B có thể đóng góp số lỗi tuyệt đối lớn hơn nhiều.

Ưu tiên điều tra nên cân nhắc cả:

- Error rate.
- Số lượng lỗi.
- Mức độ nghiêm trọng.
- Số mẫu và độ bất định.
- Khả năng tác động nếu sửa được nguyên nhân.

### 7.3. Phát hiện slice bằng cây quyết định hoặc rule

Có thể dùng cây nông hoặc thuật toán subgroup discovery để tìm tổ hợp điều kiện có error rate cao. Ví dụ:

- missing_rate > 0,3.
- region = new_region.
- transaction_count < 2.

Các slice được tìm tự động chỉ là giả thuyết. Nếu thử hàng nghìn điều kiện, một số nhóm sẽ có error rate cao do ngẫu nhiên. Cần xác nhận trên tập holdout, điều chỉnh cho multiple comparisons khi phù hợp và ưu tiên nhóm có ý nghĩa nghiệp vụ.

### 7.4. Error rate có điều kiện

Với condition C, có thể so sánh:

\[
P(Error\mid C)
\quad\text{và}\quad
P(Error\mid \neg C).
\]

Chênh lệch:

\[
\Delta_C=P(Error\mid C)-P(Error\mid\neg C).
\]

Nếu \(\Delta_C\) dương lớn và ổn định qua các tập đánh giá, condition C đáng được điều tra. Nhưng đây vẫn là quan hệ quan sát; không chứng minh C là nguyên nhân. Ví dụ missingness có thể đồng thời xuất hiện ở nhóm khách hàng mới và chính nhóm mới mới là yếu tố liên quan.

## 8. Từ giả thuyết đến nguyên nhân đã xác nhận

### 8.1. Quy trình điều tra

Với mỗi nhóm lỗi:

1. Xác định symptom và condition.
2. Kiểm tra định nghĩa nhãn và chất lượng ground truth.
3. So sánh phân phối feature giữa nhóm lỗi và nhóm đúng.
4. Kiểm tra dữ liệu có sẵn tại thời điểm dự đoán.
5. Tái hiện lỗi bằng mẫu hoặc slice tương ứng.
6. Đề xuất một thay đổi có thể kiểm chứng.
7. So sánh trước/sau trên cùng bộ test và các slice liên quan.
8. Kiểm tra lỗi mới phát sinh ở nhóm khác.

### 8.2. Ablation analysis

Ablation loại bỏ hoặc thay đổi một thành phần để xem đóng góp của nó:

- Bỏ một nhóm feature.
- Tắt polynomial features.
- Thay imputation.
- Bỏ một nguồn dữ liệu.
- So sánh mô hình có và không có class weighting.

Nếu thay đổi một thành phần làm lỗi ở slice mục tiêu giảm và không làm metric tổng thể hoặc nhóm quan trọng khác xấu đi quá mức, giả thuyết được hỗ trợ.

### 8.3. Counterfactual hoặc controlled comparison

Khi có thể, so sánh hai trường hợp chỉ khác một yếu tố. Ví dụ cùng một mẫu được chạy qua hai phiên bản preprocessing để xem khác biệt dự đoán. Cần bảo đảm phép thay đổi hợp lý và không tạo dữ liệu phi thực tế.

Không diễn giải một lần thay đổi score như bằng chứng nhân quả nếu đồng thời thay nhiều thành phần.

### 8.4. Nhãn cần được xác minh

Với các mẫu nghi ngờ label error:

- Gửi mẫu cho người có chuyên môn xem xét.
- Dùng rubric gán nhãn nhất quán.
- Ghi nhận mức đồng thuận giữa người gán nhãn.
- Phân biệt nhãn chưa xác minh với negative đã xác minh.
- Lưu lịch sử sửa nhãn và lý do.

Không tự động đổi nhãn chỉ vì mô hình dự đoán khác ground truth. Mô hình cũng có thể sai.

## 9. Ưu tiên lỗi cần xử lý

### 9.1. Severity, frequency và actionability

Một lỗi đáng ưu tiên khi nó nghiêm trọng, xuất hiện thường xuyên hoặc có thể sửa với chi phí hợp lý.

Có thể dùng ma trận định tính:

| Mức ưu tiên | Severity | Frequency | Actionability | Ví dụ |
| --- | --- | --- | --- | --- |
| P0 | Rất cao | Bất kỳ | Có biện pháp giảm rủi ro ngay | Lỗi gây quyết định nguy hiểm hoặc vi phạm ràng buộc |
| P1 | Cao | Cao hoặc tăng nhanh | Có giả thuyết mạnh | False negative tăng trên nhóm quan trọng |
| P2 | Trung bình | Trung bình | Có thể thử cải thiện | Residual lệch ở một khoảng feature |
| P3 | Thấp | Thấp | Khó tái hiện hoặc tác động nhỏ | Một số lỗi rời rạc chưa có pattern |

Đây là quy tắc phân loại nội bộ minh họa; tổ chức cần định nghĩa severity theo tác động thực tế và yêu cầu nghiệp vụ.

### 9.2. Điểm ưu tiên tham khảo

Có thể tạo điểm để sắp xếp backlog:

\[
PriorityScore=
Severity\times Frequency\times Actionability.
\]

Các thành phần có thể được chấm theo thang 1–5. Điểm này chỉ là công cụ hỗ trợ thảo luận, không phải xác suất hoặc thước đo khách quan. Một lỗi có severity rất cao vẫn cần ưu tiên dù frequency thấp.

### 9.3. Ước lượng tác động

Với một slice có \(N_g\) mẫu và error rate \(e_g\), số lỗi quan sát xấp xỉ:

\[
Errors_g=N_g\cdot e_g.
\]

Nếu một biện pháp được kỳ vọng giảm error rate từ \(e_g\) xuống \(e'_g\), số lỗi có thể giảm trên cùng quy mô mẫu là:

\[
ExpectedReduction=N_g(e_g-e'_g).
\]

Đây là ước lượng giả định phân phối và quy mô ổn định; cần kiểm chứng bằng thí nghiệm trước/sau hoặc rollout có kiểm soát.

## 10. Tạo error taxonomy vận hành được

### 10.1. Mẫu định nghĩa cho từng mã lỗi

Mỗi mã taxonomy nên có:

| Trường | Nội dung |
| --- | --- |
| Code | Mã duy nhất, ví dụ DATA-MISSING |
| Name | Tên ngắn, nhất quán |
| Definition | Định nghĩa phạm vi |
| Inclusion rule | Điều kiện để gán mã |
| Exclusion rule | Trường hợp không thuộc mã |
| Evidence | Bằng chứng cần thu thập |
| Owner | Vai trò chịu trách nhiệm điều tra |
| Candidate actions | Biện pháp có thể thử |
| Status | Giả thuyết, đang kiểm tra, xác nhận, bác bỏ |

### 10.2. Ví dụ taxonomy rút gọn

| Code | Định nghĩa | Điều kiện gợi ý | Bằng chứng |
| --- | --- | --- | --- |
| DATA-MISSING | Thiếu dữ liệu đầu vào ảnh hưởng dự đoán | Missing rate vượt ngưỡng đã định | Error rate theo missingness, pattern thiếu |
| LABEL-AMBIGUOUS | Ground truth không có định nghĩa rõ | Người gán nhãn bất đồng | Review độc lập, rubric |
| FEATURE-STALE | Feature không phản ánh trạng thái tại prediction time | Timestamp feature cũ hơn SLA | Feature timestamp, freshness log |
| MODEL-UNDERFIT | Mô hình không học đủ cấu trúc | Train và validation error đều cao | Learning curve, residual pattern |
| MODEL-OVERFIT | Mô hình khớp train nhưng kém trên dữ liệu mới | Generalization gap lớn | Train/validation scores, split audit |
| DECISION-THRESHOLD | Ngưỡng không phù hợp mục tiêu | FP/FN trade-off lệch yêu cầu | PR curve, cost curve, validation |
| SYSTEM-DRIFT | Phân phối hoặc quan hệ thay đổi | Metric giảm theo thời gian/miền | Drift statistics, label feedback |

### 10.3. Quản lý trạng thái giả thuyết

Một nguyên nhân nên có trạng thái:

- **Suspected:** có dấu hiệu nhưng chưa kiểm tra.
- **Investigating:** đang thu thập bằng chứng.
- **Confirmed:** có bằng chứng tái hiện hoặc thí nghiệm hỗ trợ.
- **Rejected:** dữ liệu không ủng hộ giả thuyết.
- **Mitigated:** đã có biện pháp giảm tác động.
- **Monitoring:** tiếp tục theo dõi sau thay đổi.

Ghi lại người xác nhận, ngày, dữ liệu và phiên bản model để taxonomy có thể kiểm toán.

## 11. Theo dõi taxonomy qua các phiên bản mô hình

### 11.1. Error trend

Theo dõi từng mã lỗi qua thời gian:

- Số lượng và tỷ lệ.
- Mức nghiêm trọng.
- Nhóm dữ liệu bị ảnh hưởng.
- Phiên bản model.
- Trạng thái điều tra.

Một model mới có thể giảm false positive nhưng tăng false negative. Chỉ báo tổng error rate có thể che giấu sự dịch chuyển này.

### 11.2. Regression test theo lỗi đã biết

Khi một lỗi được xác nhận và có ví dụ tái hiện:

1. Tạo test case với input và điều kiện cần thiết.
2. Lưu expected behavior hoặc giới hạn metric phù hợp.
3. Chạy test với mỗi phiên bản pipeline mới.
4. Kiểm tra cả slice lỗi cũ và các nhóm không liên quan.

Không nên hard-code dự đoán cho mọi mẫu đơn lẻ nếu mục tiêu là khả năng khái quát hóa. Regression tests nên kiểm tra invariants, ràng buộc, hành vi biên hoặc metric trên một nhóm mẫu đại diện.

### 11.3. Monitoring sau triển khai

Theo dõi:

- Error rate khi nhãn thực tế đã có.
- Tỷ lệ thiếu và category mới.
- Phân phối feature và score.
- FP/FN theo nhóm.
- Residual theo thời gian.
- Calibration và threshold behavior.
- Tỷ lệ fallback hoặc abstention.

Với nhãn đến muộn, phải tính metric theo cohort đã đủ thời gian trưởng thành. Không xem các mẫu chưa có nhãn là negative.

## 12. Quy trình phân tích lỗi đầu-cuối

~~~mermaid
flowchart TD
    A["Thu thập prediction, label và metadata"] --> B["Tính metric tổng thể và theo slice"]
    B --> C["Gán symptom quan sát được"]
    C --> D["Ghi conditions và mức độ nghiêm trọng"]
    D --> E["Đề xuất root-cause hypotheses"]
    E --> F["Kiểm tra dữ liệu, feature, model và serving"]
    F --> G{"Có bằng chứng xác nhận?"}
    G -->|Không| H["Thu thập thêm dữ liệu hoặc thiết kế thí nghiệm"]
    H --> F
    G -->|Có| I["Ưu tiên biện pháp cải thiện"]
    I --> J["Thử nghiệm và đánh giá lại"]
    J --> K["Cập nhật taxonomy và regression tests"]
    K --> L["Theo dõi phiên bản sau triển khai"]
~~~

Checklist:

1. Có prediction log và nhãn tham chiếu đã xác minh không?
2. Đã xác định đúng đơn vị đánh giá và thời điểm prediction chưa?
3. Symptom có định nghĩa rõ và có thể tái tạo không?
4. Condition tags có được tạo độc lập với kết quả cần phân tích không?
5. Có so sánh cả mẫu đúng và sai trong từng slice không?
6. Mỗi slice có đủ mẫu và được báo uncertainty không?
7. Root cause có bằng chứng hay mới chỉ là giả thuyết?
8. Đã kiểm tra label quality, feature availability và serving pipeline chưa?
9. Biện pháp sửa có dự đoán được tác động và side effects không?
10. Có test độc lập hoặc rollout có kiểm soát để xác nhận cải thiện không?
11. Có kiểm tra lỗi chuyển sang nhóm khác không?
12. Taxonomy và regression tests đã được cập nhật chưa?

## 13. Bài tập tự luyện

Hãy tự giải trước khi xem phần tự đối chiếu.

### Bài 1 — Phân biệt ba lớp

Một mô hình dự đoán sai nhiều trường hợp ở khu vực mới. Các mẫu này thường thiếu lịch sử giao dịch.

a. Nêu một symptom có thể ghi nhận.

b. Nêu hai condition tags.

c. Nêu ba root-cause hypotheses cần kiểm tra.

### Bài 2 — Đọc confusion matrix

Một mô hình có TP=72, FN=28, FP=90, TN=810 trên 1.000 mẫu.

a. Tính accuracy.

b. Tính precision.

c. Tính recall.

d. Nếu chi phí FP cao, metric nào cần xem thêm ngoài accuracy?

### Bài 3 — Phân tích residual

Một mô hình dự báo nhu cầu có residual dương lớn chủ yếu ở nhóm nhu cầu cao.

a. Mô hình đang overpredict hay underpredict?

b. Nêu hai điều kiện cần kiểm tra.

c. Nêu hai giả thuyết nguyên nhân có thể có.

### Bài 4 — Tỷ lệ lỗi theo slice

Slice A có 20 lỗi trên 100 mẫu. Slice B có 900 lỗi trên 10.000 mẫu.

a. Tính error rate của mỗi slice.

b. Slice nào có tỷ lệ lỗi cao hơn?

c. Vì sao cần xem cả số lỗi tuyệt đối và độ bất định?

### Bài 5 — Gán root cause

Một mẫu là false negative, có OOD score cao và missing rate 40%. Nhóm phát triển ghi nguyên nhân là DATA-MISSING.

a. Kết luận đó đã đủ bằng chứng chưa?

b. Nêu hai giả thuyết khác.

c. Đề xuất một thí nghiệm để phân biệt các giả thuyết.

### Bài 6 — Ưu tiên backlog

Hai nhóm lỗi:

- Nhóm A: severity 5, frequency 1, actionability 2.
- Nhóm B: severity 3, frequency 4, actionability 4.

Dùng PriorityScore = Severity × Frequency × Actionability.

a. Tính điểm của mỗi nhóm.

b. Nhóm nào có điểm cao hơn?

c. Vì sao không nên dùng điểm này thay thế đánh giá rủi ro?

### Gợi ý tự đối chiếu

**Bài 1.** a. False negative hoặc false positive tùy loại dự đoán sai. b. new_region, missing_history_high. c. Train thiếu coverage ở khu vực mới; missingness làm mất tín hiệu; feature pipeline tại khu vực mới không đầy đủ; cũng cần kiểm tra label delay hoặc concept drift.

**Bài 2.** a. \((72+810)/1000=88{,}2\%\). b. \(72/(72+90)\approx44{,}4\%\). c. \(72/(72+28)=72\%\). d. Precision, số false positives tuyệt đối, cost theo FP và precision tại năng lực xử lý thực tế.

**Bài 3.** a. Residual \(y-\hat y\) dương lớn nghĩa là mô hình underpredict. b. Kiểm tra quantile target cao, thời gian/mùa vụ, khu vực hoặc nhóm có dữ liệu thiếu. c. Mô hình thiếu feature cho nhu cầu cao; train thiếu coverage ở phần đuôi; quy luật nhu cầu thay đổi; hoặc giới hạn của estimator.

**Bài 4.** a. A: \(20/100=20\%\); B: \(900/10000=9\%\). b. A có error rate cao hơn. c. A có ít mẫu nên tỷ lệ bất ổn hơn; B tạo nhiều lỗi tuyệt đối hơn và có thể gây tác động tổng thể lớn hơn.

**Bài 5.** a. Chưa. Missingness và OOD mới là điều kiện liên quan, chưa chứng minh nguyên nhân. b. Train không bao phủ nhóm mới; concept shift; label delay; train-serving skew. c. So sánh dự đoán trên mẫu đầy đủ và mẫu bị thiếu bằng một quy trình imputation được kiểm soát, đồng thời đối chiếu với mẫu cùng nhóm không OOD; xác minh nhãn độc lập.

**Bài 6.** a. A: \(5\times1\times2=10\); B: \(3\times4\times4=48\). b. B có điểm cao hơn. c. Điểm là công cụ sắp xếp định tính, có thể che giấu sự kiện hiếm nhưng hậu quả rất nghiêm trọng; cần quy tắc ưu tiên riêng cho severity cao.

## Tổng kết

Error taxonomy biến phân tích lỗi từ việc nhìn một metric tổng thể thành quy trình có cấu trúc. Hãy tách symptom quan sát được, condition mô tả bối cảnh và root cause cần bằng chứng. Các nhóm nguyên nhân thường bao gồm dữ liệu, nhãn, đặc trưng, mô hình, quyết định và hệ thống triển khai. Phân tích classification bằng confusion matrix và metric theo slice; phân tích regression bằng residual theo dự đoán, target, feature và thời gian. Error log cần lưu cả mẫu đúng lẫn sai, điều kiện, phiên bản và trạng thái điều tra. Ưu tiên lỗi theo mức độ nghiêm trọng, tần suất và khả năng khắc phục, sau đó xác nhận biện pháp bằng thí nghiệm và regression tests. Taxonomy cần được cập nhật qua các phiên bản để theo dõi lỗi giảm, lỗi mới và thay đổi phân phối sau triển khai.
