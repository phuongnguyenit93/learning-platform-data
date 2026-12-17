# Lựa chọn threshold trên validation và đo tác động của thay đổi ngưỡng

> **Chương:** Đánh giá mô hình  
> **Mô-đun:** AI_DEEP_LEARNING

Một mô hình phân loại thường trả về **điểm số** hoặc **xác suất dự đoán**, còn hệ thống phải đưa ra quyết định cụ thể: chấp nhận hay từ chối, cảnh báo hay không cảnh báo, gán nhãn dương hay âm. **Threshold (ngưỡng quyết định)** là ranh giới biến điểm số liên tục thành nhãn dự đoán. Thay đổi ngưỡng có thể làm số cảnh báo, false positive, false negative, precision, recall và chi phí vận hành thay đổi đáng kể, ngay cả khi trọng số mô hình hoàn toàn không đổi.

Trong mô-đun **AI_DEEP_LEARNING**, việc thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị cần gắn với mục tiêu sử dụng. Không có một threshold mặc định tốt cho mọi tác vụ. Bài này trình bày cách chọn ngưỡng trên **validation**, đo tác động của các lựa chọn khác nhau, khóa ngưỡng trước khi đánh giá test và diễn giải kết quả theo chi phí sai lầm thực tế.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt score, xác suất dự đoán, threshold và nhãn quyết định.
2. Giải thích threshold tác động thế nào đến confusion matrix, precision, recall, specificity, F1 và số cảnh báo.
3. Chọn threshold theo mục tiêu tối ưu, chi phí lỗi hoặc ràng buộc vận hành.
4. Viết mã quét threshold trên validation và tạo bảng/đường cong đánh giá.
5. Phân biệt threshold selection với probability calibration và model selection.
6. Kiểm soát việc dùng validation/test, độ bất định, mất cân bằng lớp và thay đổi phân phối.
7. Mở rộng cách chọn threshold cho multi-class, multi-label, segmentation và hệ thống có human review.

## 1. Threshold nằm ở đâu trong quy trình dự đoán?

Với phân loại nhị phân, mô hình tạo một score $s(x)$ cho lớp dương. Nếu đầu ra là xác suất đã qua sigmoid:

$$
p(x)=\sigma(z(x))=\frac{1}{1+e^{-z(x)}},
$$

thì quy tắc quyết định thường là:

$$
\hat y(x)=
\begin{cases}
1,&p(x)\ge t,\\
0,&p(x)<t,
\end{cases}
$$

trong đó $t$ là threshold, thường nằm trong $[0,1]$ nếu $p$ là xác suất.

**Ví dụ:** hệ thống kiểm tra ảnh sản phẩm trả $p=0.72$ là xác suất sản phẩm có lỗi. Nếu $t=0.5$, hệ thống gắn nhãn lỗi; nếu $t=0.8$, hệ thống không gắn nhãn lỗi tự động. Mô hình không cần chạy lại forward và không đổi trọng số: chỉ thay đổi quy tắc diễn giải score.

### 1.1. Score không nhất thiết là xác suất

- **Logit:** điểm số chưa chuẩn hóa, có thể âm hoặc dương không giới hạn.
- **Probability:** giá trị sau sigmoid (nhị phân) hoặc softmax (categorical), nằm trong khoảng 0–1.
- **Ranking score:** điểm được dùng để xếp thứ tự, không nhất thiết có ý nghĩa xác suất.
- **Threshold:** một giá trị trên đúng thang score đang dùng.

Nếu score là logit $z$, threshold xác suất $t$ tương ứng với:

$$
z\ge \log\frac{t}{1-t}.
$$

Vì sigmoid đơn điệu tăng, threshold trên logit và threshold trên xác suất có thể biểu diễn cùng một quyết định nếu đổi thang đúng cách. Tuy nhiên, **không thể lấy threshold 0.5 của xác suất rồi áp thẳng vào logit** và mong có cùng kết quả.

Với bài toán xếp hạng, có thể chọn threshold trực tiếp trên score; khi đó không diễn giải $s=0.8$ là “80% khả năng xảy ra” nếu chưa kiểm tra calibration.

### 1.2. Quy ước dấu và biên threshold

Quy ước trong bài:

```python
predicted_positive = scores >= threshold
```

Một số thư viện hoặc hệ thống dùng $>$ thay vì $\ge$. Khi nhiều mẫu có score bằng threshold, hai quy tắc có thể cho số dự đoán khác nhau. Hãy ghi rõ quy ước trong cấu hình và triển khai để kết quả offline trùng với hệ thống thực tế.

## 2. Confusion matrix và các metric thay đổi theo ngưỡng

Với nhãn dương là lớp cần phát hiện:

| | Dự đoán dương | Dự đoán âm |
| --- | ---: | ---: |
| **Thực tế dương** | True Positive (TP) | False Negative (FN) |
| **Thực tế âm** | False Positive (FP) | True Negative (TN) |

Các chỉ số quan trọng:

$$
\mathrm{Precision}=\frac{TP}{TP+FP},
\qquad
\mathrm{Recall}=\frac{TP}{TP+FN}.
$$

$$
\mathrm{Specificity}=\frac{TN}{TN+FP},
\qquad
\mathrm{FPR}=\frac{FP}{FP+TN}=1-\mathrm{Specificity}.
$$

$$
\mathrm{Accuracy}=\frac{TP+TN}{TP+FP+FN+TN}.
$$

$$
F_1=2\cdot
\frac{\mathrm{Precision}\cdot\mathrm{Recall}}
{\mathrm{Precision}+\mathrm{Recall}}.
$$

Precision trả lời: trong số các cảnh báo/dự đoán dương, bao nhiêu là đúng? Recall trả lời: trong số các trường hợp dương thật, mô hình phát hiện được bao nhiêu? Specificity đo tỷ lệ âm thật được loại đúng. Accuracy đo tỷ lệ đúng tổng thể nhưng có thể gây hiểu lầm khi lớp dương hiếm.

Nếu không có dự đoán dương, precision có mẫu số bằng 0; nếu validation không có mẫu dương, recall không thể ước lượng. Khi tính metric cần quy định rõ xử lý trường hợp này, không tự động diễn giải giá trị mặc định 0 là hiệu năng thực.

### 2.1. Threshold cao và thấp tạo ra đánh đổi

Với quy tắc $score\ge threshold$:

- **Giảm threshold:** nhiều mẫu được dự đoán dương hơn. Thường recall tăng hoặc giữ nguyên; false positive có thể tăng, precision có thể giảm.
- **Tăng threshold:** ít mẫu được dự đoán dương hơn. Thường precision có thể tăng, false positive giảm; recall có thể giảm do bỏ sót thêm mẫu dương.

Đây là xu hướng của cùng một tập score và nhãn, không phải bảo đảm precision luôn tăng đơn điệu trong mọi mẫu hữu hạn. Precision/recall có thể giữ nguyên hoặc thay đổi theo các bước khi threshold đi qua từng score.

### 2.2. Ví dụ số: cùng mô hình, ba threshold

Giả sử validation có 10 mẫu, trong đó 4 mẫu dương và 6 mẫu âm. Score dự đoán cho lớp dương:

| Mẫu | Nhãn thật | Score |
| --- | ---: | ---: |
| A | 1 | 0,95 |
| B | 1 | 0,80 |
| C | 1 | 0,65 |
| D | 1 | 0,40 |
| E | 0 | 0,90 |
| F | 0 | 0,55 |
| G | 0 | 0,35 |
| H | 0 | 0,20 |
| I | 0 | 0,10 |
| J | 0 | 0,05 |

Dùng quy tắc $score\ge threshold$:

| Threshold | TP | FP | FN | TN | Precision | Recall | Số cảnh báo |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0,40 | 4 | 2 | 0 | 4 | 0,667 | 1,000 | 6 |
| 0,50 | 3 | 2 | 1 | 4 | 0,600 | 0,750 | 5 |
| 0,70 | 2 | 1 | 2 | 5 | 0,667 | 0,500 | 3 |

Ở threshold 0,40, cả bốn trường hợp dương được phát hiện nhưng có hai cảnh báo sai. Ở threshold 0,70, số cảnh báo giảm còn ba nhưng chỉ phát hiện được hai trong bốn trường hợp dương. **Không có threshold tốt nhất nếu chưa xác định chi phí của bỏ sót và cảnh báo sai.**

## 3. Chọn threshold theo mục tiêu nào?

Threshold là một **quyết định chính sách**, không chỉ là một con số tối ưu toán học. Cần xác định mục tiêu trước khi quét threshold.

### 3.1. Tối đa F1

Nếu precision và recall quan trọng tương đối cân bằng, có thể chọn threshold có F1 cao nhất trên validation:

$$
t^*=\arg\max_{t\in\mathcal T}F_1(t).
$$

F1 là trung bình điều hòa của precision và recall. Nó không sử dụng TN trực tiếp và không phản ánh chi phí nghiệp vụ của FP/FN. Khi số dương rất hiếm, F1 có thể hữu ích hơn accuracy, nhưng vẫn cần xem PR curve, số cảnh báo và metric theo nhóm.

### 3.2. Ưu tiên recall với mức precision tối thiểu

Ví dụ hệ thống sàng lọc cần bỏ sót càng ít trường hợp nguy hiểm càng tốt, nhưng đội vận hành chỉ có thể xử lý cảnh báo nếu precision không thấp hơn một mức:

$$
\max_t \mathrm{Recall}(t)
\quad\text{với điều kiện}\quad
\mathrm{Precision}(t)\ge P_{\min}.
$$

Ngược lại, nếu mỗi cảnh báo đều cần một quy trình xác minh tốn kém, có thể tối đa precision trong điều kiện recall đạt tối thiểu:

$$
\max_t \mathrm{Precision}(t)
\quad\text{với điều kiện}\quad
\mathrm{Recall}(t)\ge R_{\min}.
$$

Nếu không có threshold nào thỏa điều kiện, cần báo **không khả thi trên validation** thay vì âm thầm hạ ràng buộc sau khi xem kết quả.

### 3.3. Tối thiểu hóa chi phí sai lầm

Nếu có chi phí tương đối của false positive và false negative:

$$
C(t)=C_{FP}\cdot FP(t)+C_{FN}\cdot FN(t).
$$

Chọn:

$$
t^*=\arg\min_{t\in\mathcal T}C(t).
$$

Ví dụ trong kiểm tra sản phẩm, false negative có thể làm lỗi lọt qua khách hàng, còn false positive làm tăng số sản phẩm phải kiểm tra thủ công. Chi phí có thể bao gồm tiền, thời gian, rủi ro an toàn hoặc tải công việc. Hãy quy đổi về cùng đơn vị hoặc dùng một hàm utility đã được chủ nghiệp vụ chấp thuận.

Nếu score là **xác suất hậu nghiệm đã calibration** và chỉ có hai hành động với chi phí FP/FN cố định, không có ràng buộc năng lực, quy tắc Bayes lý tưởng là dự đoán dương khi:

$$
p(y=1\mid x)\ge
\frac{C_{FP}}{C_{FP}+C_{FN}}.
$$

Công thức này dựa trên giả định xác suất đúng với phân phối triển khai và chi phí được mô hình hóa đầy đủ. Trong thực tế, threshold trên validation vẫn cần được kiểm chứng; nếu probability chưa calibration hoặc prevalence/cost thay đổi, threshold suy ra từ công thức có thể không còn phù hợp.

### 3.4. Tối đa Youden's J hoặc cân bằng sensitivity/specificity

Trong một số bài toán y sinh hoặc sàng lọc, người ta xem xét:

$$
J(t)=\mathrm{Recall}(t)+\mathrm{Specificity}(t)-1.
$$

Chọn threshold tối đa $J$ tương đương tối đa khoảng cách theo chiều dọc giữa ROC curve và đường chéo. Nó cân bằng sensitivity/specificity theo cách riêng, nhưng **không tự tính chi phí nghiệp vụ** và không trực tiếp bảo đảm số cảnh báo phù hợp.

### 3.5. Ràng buộc số cảnh báo hoặc năng lực xử lý

Nếu đội vận hành chỉ có thể kiểm tra $M$ trường hợp mỗi ngày, có thể:

- Chọn threshold sao cho số dự đoán dương trung bình không vượt ngân sách trên validation đại diện.
- Xếp hạng score và chuyển **top-M** mẫu để review, nếu quy trình thật sự hoạt động theo quota.
- Theo dõi tỷ lệ vượt ngưỡng theo ngày/ca/thiết bị, không chỉ số trung bình toàn tập.

Quy tắc top-M là **quyết định theo batch/vận hành**, không tương đương threshold cố định nếu phân phối score thay đổi. Khi triển khai, phải mô phỏng đúng đơn vị thời gian và quy mô batch.

## 4. ROC, Precision–Recall và threshold

ROC curve biểu diễn:

$$
TPR(t)=\mathrm{Recall}(t),
\qquad
FPR(t)=\frac{FP(t)}{FP(t)+TN(t)}.
$$

PR curve biểu diễn precision theo recall khi threshold thay đổi. Hai đường cong mô tả **toàn bộ họ quyết định có thể có**, không chỉ một threshold.

| Công cụ | Trả lời câu hỏi | Hạn chế |
| --- | --- | --- |
| ROC-AUC | Mô hình xếp hạng dương cao hơn âm tốt đến đâu qua các threshold? | Có thể trông tốt khi lớp dương rất hiếm dù precision ở vùng vận hành thấp |
| PR-AUC / Average Precision | Precision–recall thay đổi ra sao, tập trung lớp dương | Phụ thuộc prevalence; cần báo cáo cách tính |
| ROC curve | Đánh đổi TPR và FPR | Không trực tiếp cho biết số cảnh báo tuyệt đối |
| PR curve | Đánh đổi precision và recall | Precision thay đổi theo prevalence |
| Threshold table | Metric và số lượng quyết định tại các ngưỡng cụ thể | Chỉ mô tả các ngưỡng đã chọn |

**ROC-AUC không chọn threshold.** AUC đo khả năng xếp hạng tổng thể; để ra quyết định, vẫn cần threshold hoặc chính sách vận hành cụ thể. Với dữ liệu mất cân bằng, PR curve thường giúp quan sát rõ hơn chất lượng dự đoán dương.

### 4.1. Threshold và prevalence

Precision phụ thuộc tỷ lệ lớp dương trong quần thể:

$$
\mathrm{Precision}
=\frac{\mathrm{Recall}\cdot\pi}
{\mathrm{Recall}\cdot\pi+
(1-\mathrm{Specificity})(1-\pi)},
$$

trong đó $\pi=P(y=1)$ là prevalence. Nếu prevalence ngoài thực tế thấp hơn validation, precision có thể giảm ngay cả khi recall và specificity có điều kiện giữ nguyên.

Vì vậy, một threshold chọn trên validation có tỷ lệ lớp nhân tạo do oversampling/undersampling có thể không cho precision phù hợp triển khai. Hãy đánh giá trên validation có phân phối đại diện hoặc hiệu chỉnh lại ước lượng theo prevalence/cost có cơ sở; không áp sampler cân bằng lên test rồi công bố precision như ngoài thực tế.

## 5. Quy trình chọn threshold đúng trên validation

Một quy trình rõ ràng:

1. **Khóa model candidate:** huấn luyện và chọn checkpoint bằng train/validation theo giao thức đã xác định.
2. **Sinh score validation:** chạy model ở chế độ evaluation, không cập nhật trọng số; mỗi mẫu có một score và nhãn thật tương ứng.
3. **Xác định positive class:** quy định chính xác lớp nào được coi là dương, thứ tự nhãn và ý nghĩa score.
4. **Chọn mục tiêu:** F1, recall tối thiểu, precision tối thiểu, chi phí FP/FN, Youden's J hoặc năng lực review.
5. **Quét threshold:** tính confusion matrix và metric cho từng ngưỡng ứng viên trên validation.
6. **Chọn theo quy tắc đã định:** xử lý tie, threshold không khả thi và metric không xác định một cách nhất quán.
7. **Khóa threshold:** lưu threshold, score scale, positive label, comparator ($\ge$ hay $>$), model/checkpoint và validation protocol.
8. **Đánh giá test một lần:** áp dụng nguyên threshold và quy trình đã khóa; không chỉnh threshold sau khi nhìn test.
9. **Đánh giá độ ổn định:** xem khoảng tin cậy, phân tích theo nhóm và kiểm tra thay đổi prevalence/chi phí trước triển khai.

### 5.1. Validation phải đại diện cho cách sử dụng

Nếu mục tiêu là dự đoán trên sản phẩm mới, validation cần tách theo sản phẩm; nếu dự báo tương lai, validation phải nằm sau train theo thời gian; nếu nhận dạng người nói mới, phải tách theo speaker. Threshold tối ưu trên validation bị leakage hoặc không đại diện có thể không dùng được ngoài thực tế.

Nếu thử nhiều model và nhiều threshold rồi báo cáo metric cao nhất ngay trên cùng validation, metric đó đã tham gia lựa chọn và có thể lạc quan. Test độc lập vẫn cần thiết để đánh giá cuối; với dữ liệu nhỏ, dùng nested cross-validation hoặc một tập threshold-selection riêng trong quy trình đánh giá.

### 5.2. Không dùng threshold mặc định 0.5 một cách máy móc

Threshold 0.5 là quy tắc thường gặp khi:

- Output là xác suất nhị phân.
- Chi phí hai loại lỗi được xem như nhau trong quyết định đơn giản.
- Xác suất có ý nghĩa và được calibration phù hợp.
- Không có ràng buộc vận hành khác.

Những giả định này thường không đồng thời đúng. Với dữ liệu mất cân bằng, chi phí FP/FN khác nhau, calibration kém hoặc giới hạn xử lý, threshold 0.5 có thể không phù hợp.

## 6. Ví dụ Python: quét threshold và chọn theo F1

Ví dụ dưới đây sử dụng score xác suất cho lớp dương, nhãn nhị phân 0/1 và scikit-learn. Hàm tính metric trực tiếp từ confusion matrix để thấy rõ số lượng TP/FP/FN/TN.

### 6.1. Hàm tính metric tại một threshold

```python
import numpy as np
from sklearn.metrics import confusion_matrix


def metrics_at_threshold(y_true, scores, threshold):
    y_true = np.asarray(y_true, dtype=int)
    scores = np.asarray(scores, dtype=float)

    if y_true.ndim != 1 or scores.ndim != 1:
        raise ValueError("y_true và scores phải là vector 1 chiều")
    if len(y_true) == 0 or len(y_true) != len(scores):
        raise ValueError("Số mẫu không hợp lệ")
    if not np.isin(y_true, [0, 1]).all():
        raise ValueError("Nhãn phải được mã hóa 0/1")
    if not np.isfinite(scores).all():
        raise ValueError("Scores chứa NaN hoặc infinity")

    y_pred = (scores >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(
        y_true, y_pred, labels=[0, 1]
    ).ravel()

    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else float("nan")
    specificity = tn / (tn + fp) if tn + fp else float("nan")
    accuracy = (tp + tn) / len(y_true)
    f1 = (
        2 * precision * recall / (precision + recall)
        if np.isfinite(recall) and precision + recall > 0
        else 0.0
    )

    return {
        "threshold": float(threshold),
        "tp": int(tp),
        "fp": int(fp),
        "fn": int(fn),
        "tn": int(tn),
        "precision": float(precision),
        "recall": float(recall),
        "specificity": float(specificity),
        "accuracy": float(accuracy),
        "f1": float(f1),
        "predicted_positive": int(tp + fp),
    }
```

Hàm trên chủ động trả NaN cho recall hoặc specificity khi mẫu số tương ứng bằng 0, thay vì giả vờ metric đó bằng 0. Precision được đặt 0 khi không có dự đoán dương để thuận tiện cho việc sàng lọc threshold; khi báo cáo cần nêu quy ước này.

### 6.2. Tạo các ngưỡng ứng viên

Với score hữu hạn, dự đoán chỉ thay đổi khi threshold đi qua một giá trị score. Có thể quét các score duy nhất cùng hai ngưỡng biên:

```python
def threshold_candidates(scores):
    scores = np.asarray(scores, dtype=float)
    if scores.ndim != 1 or len(scores) == 0:
        raise ValueError("Cần vector score không rỗng")
    if not np.isfinite(scores).all():
        raise ValueError("Scores chứa NaN hoặc infinity")

    unique_scores = np.unique(scores)
    below_min = np.nextafter(unique_scores[0], -np.inf)
    above_max = np.nextafter(unique_scores[-1], np.inf)
    return np.concatenate(([below_min], unique_scores, [above_max]))


def evaluate_thresholds(y_true, scores):
    candidates = threshold_candidates(scores)
    return [
        metrics_at_threshold(y_true, scores, t)
        for t in candidates
    ]
```

Hai ngưỡng biên biểu diễn trường hợp gần như dự đoán tất cả dương và tất cả âm theo quy ước $\ge$. Quét mọi score duy nhất đủ để liệt kê mọi phân hoạch dự đoán có thể có trên tập validation; không cần quét hàng nghìn giá trị cách đều nếu chỉ muốn tìm metric cực trị của các quyết định rời rạc.

### 6.3. Chọn threshold tối đa F1

```python
def choose_threshold_by_f1(y_val, val_scores):
    rows = evaluate_thresholds(y_val, val_scores)

    # Tie-break: precision cao hơn, sau đó threshold cao hơn.
    best = max(
        rows,
        key=lambda row: (
            row["f1"],
            row["precision"],
            row["threshold"],
        ),
    )
    return best, rows


y_val = np.array([1, 1, 1, 1, 0, 0, 0, 0, 0, 0])
val_scores = np.array([
    0.95, 0.80, 0.65, 0.40,
    0.90, 0.55, 0.35, 0.20, 0.10, 0.05,
])

best, threshold_table = choose_threshold_by_f1(y_val, val_scores)
print("Threshold được chọn:", best["threshold"])
print("Metric:", best)
```

Ví dụ có dữ liệu cố định để kiểm tra code. Khi dùng dự án thật, thay nhãn và score bằng kết quả từ validation độc lập. Nếu validation không có cả hai lớp, nhiều mục tiêu chọn threshold không thể ước lượng có ý nghĩa; cần xử lý ở bước thiết kế split.

### 6.4. Chọn threshold theo ràng buộc recall

```python
def choose_threshold_min_recall(y_val, val_scores, min_recall=0.90):
    rows = evaluate_thresholds(y_val, val_scores)
    feasible = [
        row for row in rows
        if np.isfinite(row["recall"])
        and row["recall"] >= min_recall
    ]
    if not feasible:
        return None, rows

    # Trong các ngưỡng đạt recall tối thiểu, tối đa precision.
    best = max(
        feasible,
        key=lambda row: (
            row["precision"],
            row["recall"],
            row["threshold"],
        ),
    )
    return best, rows
```

Nếu hàm trả None, không có threshold nào đạt recall mục tiêu trên validation. Đây là một kết quả cần báo cáo: mô hình hiện tại chưa đáp ứng ràng buộc; có thể cần cải thiện dữ liệu, mô hình hoặc quy trình, thay vì hạ recall mục tiêu mà không có phê duyệt.

### 6.5. Chọn threshold theo chi phí

```python
def choose_threshold_by_cost(
    y_val, val_scores, cost_fp, cost_fn
):
    if cost_fp < 0 or cost_fn < 0:
        raise ValueError("Chi phí không được âm")

    rows = evaluate_thresholds(y_val, val_scores)
    for row in rows:
        row["total_cost"] = (
            cost_fp * row["fp"] + cost_fn * row["fn"]
        )

    best = min(
        rows,
        key=lambda row: (
            row["total_cost"],
            -row["recall"],
            -row["threshold"],
        ),
    )
    return best, rows
```

Chi phí ở đây là tổng chi phí trên validation, chưa chia theo số mẫu. Nếu muốn so giữa các tập khác kích thước, có thể báo cáo cost/sample; threshold tối ưu không đổi nếu chỉ chia toàn bộ cost cho cùng một hằng số dương. Nếu chi phí phụ thuộc nhóm, thời gian hoặc mức độ nghiêm trọng, cần xây dựng hàm cost chi tiết hơn và xác nhận với chủ nghiệp vụ.

## 7. Vẽ đường cong và lập bảng tác động của threshold

Một threshold duy nhất không cho biết hệ thống nhạy thế nào với thay đổi ngưỡng. Nên lưu bảng nhiều threshold và biểu diễn ít nhất precision, recall, F1 cùng số cảnh báo.

### 7.1. Vẽ Precision–Recall và đánh dấu threshold

```python
import matplotlib.pyplot as plt
from sklearn.metrics import precision_recall_curve, average_precision_score

# y_val và val_scores là kết quả validation như mục 6.
precision, recall, pr_thresholds = precision_recall_curve(
    y_val, val_scores
)
ap = average_precision_score(y_val, val_scores)

plt.figure()
plt.plot(recall, precision, label=f"AP={ap:.3f}")
plt.xlabel("Recall")
plt.ylabel("Precision")
plt.title("Precision–Recall curve trên validation")
plt.grid(True)
plt.legend()
plt.show()
```

Trong scikit-learn, precision và recall thường có **nhiều hơn một phần tử** so với pr_thresholds; phần tử cuối cùng biểu diễn điểm cuối của đường cong và không có threshold tương ứng. Nếu đánh dấu threshold trên đường cong, cần ghép đúng chỉ số theo tài liệu API, không dùng zip một cách máy móc.

### 7.2. Bảng metric theo threshold

```python
import pandas as pd

best, rows = choose_threshold_by_f1(y_val, val_scores)
table = pd.DataFrame(rows)
columns = [
    "threshold", "tp", "fp", "fn", "tn",
    "precision", "recall", "specificity",
    "f1", "predicted_positive",
]
print(table[columns].round(3).to_string(index=False))
```

Không nhất thiết báo cáo tất cả hàng threshold trong tài liệu chính. Có thể chọn các điểm có ý nghĩa vận hành (ví dụ threshold hiện tại, threshold mới, điểm đạt recall tối thiểu và điểm tối thiểu cost), nhưng cần lưu đầy đủ kết quả trong artifact để có thể kiểm tra.

### 7.3. Đo mức thay đổi khi chuyển threshold

Giả sử production hiện dùng $t_{old}$ và validation đề xuất $t_{new}$. Báo cáo thay đổi:

$$
\Delta M=M(t_{new})-M(t_{old})
$$

cho từng metric $M$, cùng thay đổi số lượng:

$$
\Delta FP,\quad \Delta FN,\quad
\Delta Alerts.
$$

Ví dụ bảng báo cáo:

| Metric | Threshold cũ | Threshold mới | Thay đổi |
| --- | ---: | ---: | ---: |
| Precision | Đo trên cùng validation | Đo trên cùng validation | $M_{new}-M_{old}$ |
| Recall | Đo trên cùng validation | Đo trên cùng validation | $M_{new}-M_{old}$ |
| F1 | Đo trên cùng validation | Đo trên cùng validation | $M_{new}-M_{old}$ |
| False positives | Số đếm | Số đếm | $FP_{new}-FP_{old}$ |
| False negatives | Số đếm | Số đếm | $FN_{new}-FN_{old}$ |
| Số cảnh báo | Số đếm | Số đếm | $Alerts_{new}-Alerts_{old}$ |

Hai threshold phải được đo trên **cùng tập mẫu, cùng model, cùng score và cùng quy tắc nhãn**. Nếu thay cả model lẫn threshold, không thể quy toàn bộ chênh lệch cho thay đổi threshold.

## 8. Probability calibration và threshold là hai việc khác nhau

**Calibration** hỏi: khi mô hình dự đoán xác suất $p=0.8$ cho nhiều mẫu, tỷ lệ đúng trong nhóm đó có xấp xỉ 80% không? **Threshold selection** hỏi: từ score hiện có, tại ngưỡng nào ta muốn chuyển sang hành động dương?

Một mô hình có thể:

- Xếp hạng mẫu tốt (AUC cao) nhưng xác suất không calibration.
- Calibration tương đối tốt nhưng threshold 0.5 không phù hợp chi phí.
- Có threshold cho F1 tốt nhưng số cảnh báo vượt năng lực vận hành.

### 8.1. Calibration có thể làm thay đổi giá trị threshold

Temperature scaling, Platt scaling hoặc isotonic regression có thể biến đổi score/probability. Sau calibration, thứ tự score có thể được giữ (temperature/Platt scaling đơn điệu trong điều kiện phù hợp; isotonic không giảm nhưng có thể tạo tie), nhưng **giá trị threshold trên thang mới không nhất thiết bằng threshold cũ**.

Nếu fit calibrator và chọn threshold trên cùng một validation nhỏ, kết quả có thể bị overfit. Có thể:

- Dùng một calibration set riêng và một threshold-selection set riêng.
- Dùng cross-validation/out-of-fold predictions để tạo score ngoài fold cho calibration và lựa chọn.
- Nếu validation đủ lớn, tách vai trò một cách có chủ đích.

Dù dùng cách nào, test cuối không được dùng để fit calibrator hoặc chọn threshold.

### 8.2. Threshold xác suất có diễn giải nghiệp vụ khi nào?

Chỉ khi score là xác suất đủ đáng tin trong bối cảnh triển khai, câu “threshold 0.8 nghĩa là chỉ hành động khi xác suất vượt 80%” mới có cơ sở. Nếu chưa calibration, threshold 0.8 chỉ là **mốc score**. Ngay cả khi calibration tốt trên validation, phân phối mới có thể làm xác suất sai lệch.

## 9. Những tình huống cần xử lý riêng

### 9.1. Dữ liệu mất cân bằng

Khi lớp dương rất hiếm, threshold 0.5 có thể tạo rất ít dự đoán dương; accuracy vẫn cao do phần lớn mẫu là âm. Cần xem:

- Precision, recall, PR-AUC/Average Precision.
- Số FP/FN tuyệt đối, không chỉ tỷ lệ.
- Precision theo prevalence triển khai.
- Recall của nhóm quan trọng và số cảnh báo mỗi ca/ngày.
- Độ bất định do số mẫu dương nhỏ.

Nếu train dùng oversampling hoặc class weighting, score có thể không còn phản ánh trực tiếp prevalence thực tế. Validation/test nên giữ phân phối mục tiêu của deployment, hoặc điều chỉnh ước lượng theo một phương pháp có giả định rõ.

### 9.2. Multi-class

Với softmax $p_1,\ldots,p_K$, quy tắc phổ biến là $argmax_k p_k$. Thay một scalar threshold duy nhất không đổi lớp argmax nếu không có chính sách bổ sung. Tuy nhiên, có thể dùng threshold trên **max probability** để từ chối dự đoán:

$$
\hat y=
\begin{cases}
\arg\max_k p_k,&\max_k p_k\ge t,\\
\text{review/unknown},&\text{ngược lại}.
\end{cases}
$$

Đây là selective classification hoặc reject option; cần báo coverage (tỷ lệ được tự động phân loại), risk/error trên phần được chấp nhận và tải review. Threshold max probability không thay thế phân tích confusion matrix theo từng lớp.

### 9.3. Multi-label

Với $K$ nhãn độc lập, mô hình thường tạo $K$ sigmoid scores. Có thể dùng:

- Một threshold chung nếu các nhãn có semantics và chi phí tương tự.
- Threshold riêng từng lớp $t_k$ nếu validation đủ dữ liệu và chính sách cho phép.
- Ràng buộc chung về tổng số nhãn hoặc chi phí review.

Chọn threshold riêng trên validation nhỏ dễ overfit, đặc biệt với nhãn hiếm. Cần báo số mẫu dương của từng nhãn, khoảng tin cậy và có thể dùng regularization/shrinkage hoặc threshold chung làm baseline.

### 9.4. Segmentation và phát hiện đối tượng

Trong segmentation nhị phân, threshold có thể áp lên xác suất từng pixel; metric như Dice, IoU, sensitivity và specificity thay đổi theo ngưỡng. Nhưng pixel trong cùng ảnh phụ thuộc mạnh, nên không coi hàng triệu pixel là các quan sát độc lập khi tính khoảng tin cậy; bootstrap theo ảnh, bệnh nhân hoặc đơn vị độc lập phù hợp hơn.

Trong object detection, threshold confidence quyết định box nào được giữ; kết quả còn phụ thuộc NMS, IoU threshold, class score và quy trình ghép dự đoán–ground truth. Cần phân biệt **confidence threshold** với **IoU threshold**; chúng điều khiển các phần khác nhau của pipeline.

### 9.5. Chuỗi thời gian và dữ liệu theo nhóm

Threshold có thể được chọn trên validation theo thời gian, nhưng cần kiểm tra sự ổn định theo giai đoạn, ca làm, mùa vụ, thiết bị hoặc nhóm khách hàng. Không xáo trộn thời gian khi mục tiêu là dự đoán tương lai. Nếu hành động được đưa ra theo từng ngày/ca, mô phỏng threshold trên đúng chu kỳ vận hành để đo số cảnh báo dồn cụm và tải xử lý.

### 9.6. Human-in-the-loop

Nhiều hệ thống không chỉ có hai hành động. Có thể thiết kế ba vùng:

| Score | Hành động |
| --- | --- |
| $s < t_{low}$ | Tự động chấp nhận/không cảnh báo |
| $t_{low}\le s < t_{high}$ | Chuyển người kiểm tra |
| $s\ge t_{high}$ | Tự động cảnh báo/từ chối |

Hai ngưỡng phải được chọn theo năng lực review, rủi ro và metric của từng vùng. Cần báo coverage tự động, tỷ lệ chuyển review, precision/recall của các quyết định tự động và sai số của người kiểm tra nếu có.

## 10. Độ ổn định và bất định của threshold

Threshold tối ưu trên validation là ước lượng từ một mẫu hữu hạn. Nếu có ít positive cases, chỉ cần một vài mẫu đổi dự đoán có thể làm F1/precision/recall thay đổi đáng kể.

### 10.1. Bootstrap trên đơn vị độc lập

Có thể bootstrap các mẫu validation để xem threshold tối ưu dao động ra sao. Nếu dữ liệu có nhóm (người, sản phẩm, phiên thu) hoặc phụ thuộc thời gian, **lấy mẫu bootstrap theo group/block phù hợp**, không bootstrap từng dòng độc lập một cách máy móc.

Một cách báo cáo:

- Threshold được chọn trên toàn validation.
- Phân phối threshold tối ưu qua bootstrap.
- Khoảng percentile của precision/recall/F1 tại threshold đã khóa.
- Tỷ lệ bootstrap không có threshold thỏa constraint.

Không nên chỉ báo threshold tối ưu duy nhất mà không xem nó có ổn định hay không. Nếu nhiều threshold cho F1 gần bằng nhau, có thể chọn một ngưỡng ổn định hơn hoặc phù hợp vận hành hơn thay vì chạy theo chênh lệch rất nhỏ.

### 10.2. So sánh hai threshold trên cùng mẫu

Khi so threshold cũ và mới, dự đoán trên cùng validation là dữ liệu **ghép cặp**. Với báo cáo chính thức, có thể dùng bootstrap theo đơn vị độc lập để ước lượng khoảng tin cậy của $\Delta Precision$, $\Delta Recall$, $\Delta Cost$ hoặc số cảnh báo. Không coi hai tập dự đoán trên cùng mẫu là hai nhóm độc lập.

### 10.3. Threshold và distribution shift

Prevalence, nguồn dữ liệu, camera, microphone, ngôn ngữ, mùa vụ hoặc chính sách gán nhãn có thể thay đổi. Một threshold phù hợp trên validation không tự bảo đảm phù hợp sau triển khai.

Nên giám sát:

- Phân phối score và tỷ lệ vượt threshold.
- Tỷ lệ nhãn dương khi nhãn thật được xác nhận.
- Precision/recall theo thời gian và nhóm khi có ground truth.
- Số cảnh báo, thời gian xử lý và chi phí FP/FN.
- Thay đổi calibration và prevalence.

Nếu cần cập nhật threshold, dùng dữ liệu mới có nhãn được kiểm chứng theo quy trình governance; lưu version, ngày hiệu lực, model checkpoint và lý do thay đổi. Không tự động điều chỉnh threshold dựa trên score chưa có nhãn nếu chưa có chính sách được phê duyệt.

## 11. Ví dụ quy trình hoàn chỉnh: chọn và khóa threshold

Đoạn sau minh họa trình tự ở mức ứng dụng. Giả định đã có model tốt nhất được chọn bằng validation, DataLoader validation trả input và nhãn 0/1, model trả **một logit cho lớp dương** hoặc xác suất theo cách đã khai báo.

### 11.1. Thu thập score validation

```python
import torch
import numpy as np


@torch.inference_mode()
def collect_binary_scores(model, loader, device, output_is_logit=True):
    model.eval()
    all_scores = []
    all_labels = []

    for inputs, labels in loader:
        inputs = inputs.to(device)
        logits = model(inputs)

        # Giả định model trả một logit cho mỗi mẫu, shape [B] hoặc [B, 1].
        scores = logits.reshape(-1)
        if output_is_logit:
            scores = torch.sigmoid(scores)

        all_scores.append(scores.float().cpu().numpy())
        all_labels.append(labels.reshape(-1).cpu().numpy())

    if not all_scores:
        raise ValueError("Validation loader không có batch")

    return np.concatenate(all_labels), np.concatenate(all_scores)


y_val, scores_val = collect_binary_scores(
    model, val_loader, device, output_is_logit=True
)
```

Nếu model trả hai logits cho hai lớp, phải lấy đúng cột của positive class theo thứ tự mapping nhãn; không dùng `reshape(-1)` cho output `[B,2]`. Nếu model đã trả xác suất, đặt `output_is_logit=False` và xác minh score hữu hạn trong `[0,1]`.

### 11.2. Chọn threshold và lưu metadata

```python
best, rows = choose_threshold_by_f1(y_val, scores_val)
chosen_threshold = best["threshold"]

threshold_config = {
    "model_checkpoint": "best_model.pt",
    "positive_label": 1,
    "score_type": "sigmoid_probability",
    "threshold": float(chosen_threshold),
    "comparison": ">=",
    "selection_metric": "f1",
    "selection_split": "validation",
}

print(threshold_config)
```

Metadata trên là ví dụ. Trong dự án thực, cần lưu thêm validation manifest/version, code commit, model version, thời điểm chọn, metric tại threshold, số positive/negative và quy tắc xử lý tie. Nếu threshold được chọn theo cost/constraint, ghi đầy đủ tham số cost hoặc giới hạn đó.

### 11.3. Đánh giá test sau khi đã khóa

```python
# Chỉ chạy sau khi model, preprocessing và threshold đã được khóa.
y_test, scores_test = collect_binary_scores(
    model, test_loader, device, output_is_logit=True
)

test_metrics = metrics_at_threshold(
    y_test, scores_test, chosen_threshold
)
print("Final test metrics:", test_metrics)
```

Không chạy lại lựa chọn threshold trên nhãn hoặc score test. Nếu test cho kết quả không đạt, hãy báo cáo kết quả đó; việc điều chỉnh model/threshold sau khi xem test cần một tập đánh giá độc lập mới để có ước lượng cuối không bị dùng trong lựa chọn.

## 12. Lỗi thường gặp khi chọn threshold

| Triệu chứng/kết luận | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Mặc định dùng 0.5 cho mọi bài toán | Không xét cost, prevalence, calibration hoặc năng lực xử lý | Định nghĩa mục tiêu trước khi chọn |
| Chọn threshold tối ưu trên test | Test bị dùng trong model selection | Chọn trên validation, test chỉ đánh giá cuối |
| Threshold đổi giữa hai lần chạy | Validation nhỏ, seed/model/score khác hoặc nhiều ngưỡng đồng hạng | Khóa model, manifest, tie-break; đánh giá bootstrap |
| Precision thấp dù recall cao | Threshold thấp, prevalence triển khai thấp hoặc score không calibration | Kiểm tra PR curve, prevalence, chi phí |
| Accuracy cao nhưng không phát hiện lớp hiếm | Negative class chiếm đa số | Báo precision/recall/PR-AUC và confusion matrix |
| Áp threshold probability lên logit | Nhầm thang score | Chuyển threshold đúng thang hoặc sigmoid trước |
| Không khớp offline và production | Khác comparator `>`/`>=`, preprocessing, class mapping hoặc rounding | Khóa comparator và kiểm tra end-to-end |
| Chọn threshold theo F1 nhưng tải cảnh báo quá lớn | F1 không chứa giới hạn capacity | Thêm constraint số cảnh báo hoặc cost |
| Dùng threshold riêng từng nhóm từ ít dữ liệu | Overfit và có thể tạo chính sách không công bằng | Đánh giá đủ mẫu, kiểm soát governance, cân nhắc threshold chung |
| Calibration rồi giữ threshold cũ | Score scale đã thay đổi | Chọn lại threshold trên validation phù hợp |
| Threshold theo prevalence cân bằng nhân tạo | Validation không đại diện deployment | Dùng split đại diện hoặc điều chỉnh prevalence có giả định |
| Chọn threshold theo một metric rồi báo metric khác như mục tiêu | Objective và báo cáo không nhất quán | Ghi rõ metric chọn và các metric giám sát |

## 13. Bài tập tự kiểm tra

### Bài 1 — Diễn giải threshold

Một bộ phân loại ảnh lỗi có score xác suất lớp lỗi. Trên cùng validation, threshold 0,30 cho recall 0,96 và precision 0,42; threshold 0,65 cho recall 0,72 và precision 0,81. Hãy giải thích sự đánh đổi. Nếu bỏ sót lỗi nguy hiểm hơn kiểm tra nhầm, cần thêm thông tin nào trước khi chọn ngưỡng?

### Bài 2 — Tính confusion matrix

Validation có nhãn $y=[1,1,1,1,0,0,0,0,0,0]$ và score $s=[0.95,0.80,0.65,0.40,0.90,0.55,0.35,0.20,0.10,0.05]$. Dùng $s\ge0.5$ để tính TP, FP, FN, TN, precision và recall. Sau đó tính lại với $s\ge0.7$.

### Bài 3 — Chọn theo constraint

Đội vận hành yêu cầu recall tối thiểu 0,90 và muốn precision cao nhất có thể. Hãy mô tả thuật toán chọn threshold từ validation. Nếu không có threshold nào đạt recall, báo cáo gì và cần quyết định tiếp theo ra sao?

### Bài 4 — Chi phí sai lầm

Một hệ thống có chi phí mỗi false positive là 2 đơn vị, mỗi false negative là 20 đơn vị. Hai threshold có kết quả:

| Threshold | FP | FN |
| ---: | ---: | ---: |
| 0,35 | 30 | 2 |
| 0,70 | 8 | 7 |

Tính tổng cost của từng ngưỡng theo công thức $C=2FP+20FN$. Ngưỡng nào có cost thấp hơn trên mẫu đánh giá này? Vì sao vẫn cần xem validation có đại diện cho triển khai không?

### Bài 5 — Phân biệt AUC và threshold

Một model có ROC-AUC cao hơn baseline nhưng tại threshold 0,5 có precision thấp. Vì sao hai kết quả này không mâu thuẫn? Cần xem thêm đường cong/chỉ số nào để chọn threshold?

### Bài 6 — Leakage trong threshold selection

Một nhóm thử nhiều threshold trên test, chọn threshold có F1 cao nhất rồi báo cáo F1 đó là kết quả test cuối. Giải thích vì sao metric bị lạc quan và đề xuất cách làm đúng.

### Bài 7 — Score và probability

Model trả logit $z$. Muốn dùng quy tắc xác suất $p\ge0.8$, hãy chuyển sang threshold logit tương đương. Vì sao không được áp dụng trực tiếp threshold 0,8 lên logit?

### Bài 8 — Tác động khi prevalence đổi

Một mô hình có recall và specificity giữ nguyên, nhưng prevalence lớp dương trong triển khai giảm so với validation. Precision sẽ thay đổi theo hướng nào? Hãy giải thích bằng công thức precision theo prevalence.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Threshold 0,30 bắt được nhiều ca lỗi hơn nhưng tạo nhiều cảnh báo sai; 0,65 giảm cảnh báo sai nhưng bỏ sót nhiều hơn. Cần định lượng cost FN/FP, số cảnh báo đội có thể xử lý, mức nghiêm trọng từng loại lỗi và độ tin cậy của validation.

**Bài 2:** Với threshold 0,5: TP=3, FP=2, FN=1, TN=4; precision=3/5=0,60; recall=3/4=0,75. Với threshold 0,7: TP=2, FP=1, FN=2, TN=5; precision=2/3≈0,667; recall=2/4=0,50.

**Bài 3:** Tính metric cho các threshold ứng viên, giữ các threshold có recall ≥0,90, rồi chọn precision cao nhất với tie-break đã khai báo. Nếu không có ngưỡng khả thi, báo không đạt constraint trên validation; xem lại mô hình, dữ liệu hoặc năng lực/ràng buộc qua quy trình được phê duyệt.

**Bài 4:** Threshold 0,35: cost=2×30+20×2=100. Threshold 0,70: cost=2×8+20×7=156. Ngưỡng 0,35 thấp hơn trên tập này. Cần kiểm tra validation đại diện, độ bất định và chi phí có đúng thực tế.

**Bài 5:** ROC-AUC đo khả năng xếp hạng trên nhiều threshold; precision tại 0,5 là một điểm vận hành cụ thể và phụ thuộc prevalence. Xem PR curve/Average Precision, threshold table, số FP/FN và constraint nghiệp vụ.

**Bài 6:** Test đã tham gia lựa chọn threshold nên không còn độc lập; việc tối đa hóa F1 trên test khai thác nhiễu mẫu. Chọn threshold trên validation (hoặc nested CV/threshold-selection set), khóa rồi đánh giá test một lần.

**Bài 7:** $z\ge\log(0.8/0.2)=\log(4)\approx1.3863$. Logit không nằm trong [0,1]; 0,8 trên thang logit không tương ứng xác suất 0,8.

**Bài 8:** Precision giảm khi prevalence giảm nếu recall và specificity giữ nguyên: tử số Recall×prevalence giảm, trong khi thành phần false positive từ lớp âm chiếm tỷ trọng lớn hơn.

</details>

## 14. Tài liệu tham khảo

- [scikit-learn — Classification threshold](https://scikit-learn.org/stable/modules/classification_threshold.html): hướng dẫn điều chỉnh threshold quyết định và tách lựa chọn khỏi đánh giá.
- [scikit-learn — Precision, recall and F-measures](https://scikit-learn.org/stable/modules/model_evaluation.html#precision-recall-f-measure-metrics): định nghĩa và cách tính các metric phân loại.
- [scikit-learn — precision_recall_curve](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.precision_recall_curve.html): các điểm precision/recall theo threshold.
- [scikit-learn — confusion_matrix](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.confusion_matrix.html): ma trận nhầm lẫn.
- [scikit-learn — Probability calibration](https://scikit-learn.org/stable/modules/calibration.html): calibration và reliability diagram.

Các ví dụ dùng quy ước score lớp dương và comparator `>=`; cần đối chiếu phiên bản thư viện, mapping lớp và cách triển khai thực tế trước khi áp dụng.

## Tổng kết

**Threshold biến score thành quyết định**, và thay đổi threshold làm thay đổi cách mô hình cân bằng false positive, false negative, precision, recall, số cảnh báo và chi phí. Chọn threshold tốt phải bắt đầu từ mục tiêu: tối đa F1, đạt recall/precision tối thiểu, giảm chi phí hay giới hạn số trường hợp cần review.

Hãy dùng **validation đại diện** để chọn threshold, ghi rõ score scale, positive label, comparator, mục tiêu và tie-break; sau đó khóa model cùng threshold trước khi đánh giá test. Đo tác động bằng confusion matrix, các metric liên quan, số quyết định và độ ổn định theo nhóm/thời gian. Một ngưỡng có điểm validation tốt chỉ đáng tin khi quy trình lựa chọn không rò rỉ và phản ánh đúng chi phí, phân phối cùng điều kiện triển khai.
