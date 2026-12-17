# Lựa chọn threshold theo chi phí false positive và false negative

Giả sử một ngân hàng xây dựng mô hình phát hiện giao dịch gian lận. Mô hình trả về xác suất một giao dịch là gian lận. Nếu đặt ngưỡng 0,5, mọi giao dịch có xác suất từ 50% trở lên sẽ bị đánh dấu. Nhưng một giao dịch hợp lệ bị chặn có thể khiến khách hàng mất thời gian và ngân hàng mất doanh thu; một giao dịch gian lận bị bỏ sót có thể gây thiệt hại lớn hơn nhiều. **Ngưỡng 0,5 có thực sự là lựa chọn tốt nhất?**

Trong phân loại nhị phân, mô hình thường tạo ra xác suất hoặc điểm số. **Threshold (ngưỡng quyết định)** biến điểm số đó thành nhãn dự đoán. Khi false positive (FP) và false negative (FN) có chi phí khác nhau, ngưỡng nên được chọn dựa trên **tổn thất kỳ vọng**, chất lượng xác suất, dữ liệu validation và giới hạn vận hành.

Bài học thuộc chương **Phân loại tuyến tính** của module **AI_MACHINE_LEARNING**. Module tập trung chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Chọn threshold là bước chuyển từ đầu ra mô hình sang quyết định nghiệp vụ; nó cần kết hợp đánh giá thống kê với chi phí thực tế.

Sau bài học, bạn có thể:

- Phân biệt false positive, false negative và hai loại chi phí tương ứng.
- Tính expected cost từ confusion matrix và xác suất của lớp dương.
- Suy ra ngưỡng tối ưu trong trường hợp chi phí FP/FN đã biết.
- Hiểu vì sao threshold 0,5 không mặc nhiên tối ưu.
- Chọn threshold bằng validation, ROC/PR và kiểm tra chi phí theo nhóm.
- Phân biệt xác suất đã hiệu chỉnh với decision score chưa phải xác suất.
- Đặt threshold tuning đúng trong quy trình train/validation/cross-validation.
- Theo dõi và cập nhật ngưỡng khi chi phí, prevalence hoặc hoạt động thực tế thay đổi.

## 1. Từ điểm số phân loại đến quyết định

Một bộ phân loại nhị phân dự đoán hai lớp:

- **Lớp dương (positive, Y=1):** sự kiện cần phát hiện, ví dụ giao dịch gian lận.
- **Lớp âm (negative, Y=0):** trường hợp bình thường, ví dụ giao dịch hợp lệ.

Mô hình có thể trả về xác suất:

$$
p(x)=P(Y=1\mid X=x).
$$

Threshold t chuyển xác suất thành nhãn:

$$
\hat y=
\begin{cases}
1,&p(x)\ge t,\\
0,&p(x)<t.
\end{cases}
$$

Quy ước trong bài là **dự đoán lớp dương khi xác suất lớn hơn hoặc bằng threshold**. Một số thư viện hoặc hệ thống có thể dùng quy ước khác ở đúng điểm bằng ngưỡng; cần thống nhất khi triển khai.

Threshold không tự làm mô hình học tốt hơn hay xấu đi về khả năng xếp hạng. Nó thay đổi **quyết định cuối cùng** và do đó thay đổi precision, recall, số FP, số FN và chi phí.

### 1.1. Threshold 0,5 có ý nghĩa gì?

Ngưỡng 0,5 thường được dùng mặc định cho mô hình xác suất nhị phân. Nó có cơ sở trong trường hợp:

- Xác suất đầu ra được hiệu chỉnh tốt.
- Chi phí của FP và FN bằng nhau.
- Chi phí của dự đoán đúng được xem là bằng 0 (hoặc hai hành động đúng có lợi ích như nhau).
- Không có giới hạn năng lực xử lý hay ràng buộc vận hành khác.

Khi những điều kiện này không đúng, threshold 0,5 có thể không tối thiểu hóa tổn thất.

Ví dụ, nếu bỏ sót gian lận gây thiệt hại lớn gấp nhiều lần việc kiểm tra nhầm giao dịch hợp lệ, ngân hàng có thể chấp nhận nhiều cảnh báo sai hơn để giảm FN. Ngược lại, nếu mỗi cảnh báo yêu cầu điều tra thủ công rất tốn kém, ngưỡng có thể cần cao hơn.

### 1.2. Threshold khác với decision score

Không phải mọi mô hình phân loại đều trả xác suất. Logistic Regression có `predict_proba`; Linear SVM thường cung cấp `decision_function`, là điểm số có dấu và độ lớn phản ánh vị trí tương đối so với biên phân lớp.

Điểm `decision_function` **không mặc nhiên là xác suất**. Có thể chọn một ngưỡng score bằng validation để tối ưu chi phí thực nghiệm, nhưng không được đưa score đó vào công thức Bayes như thể nó là P(Y=1|X). Muốn dùng công thức quyết định theo xác suất, cần hiệu chỉnh xác suất và kiểm tra calibration.

## 2. Confusion matrix và hai loại sai lầm

Confusion matrix cho biết số trường hợp dự đoán đúng và sai:

| Thực tế | Dự đoán âm (0) | Dự đoán dương (1) |
| --- | ---: | ---: |
| Âm (0) | True Negative (TN) | False Positive (FP) |
| Dương (1) | False Negative (FN) | True Positive (TP) |

- **FP:** hệ thống báo dương nhưng thực tế âm. Trong ví dụ gian lận, đây là giao dịch hợp lệ bị gắn cờ.
- **FN:** hệ thống báo âm nhưng thực tế dương. Đây là giao dịch gian lận bị bỏ sót.
- **TN:** giao dịch hợp lệ được cho qua.
- **TP:** giao dịch gian lận được phát hiện.

### 2.1. Precision, recall và specificity

Các metric thường dùng:

$$
Precision=\frac{TP}{TP+FP}
$$

Precision trả lời: trong các trường hợp hệ thống đã gắn cờ dương, có bao nhiêu phần trăm thật sự dương?

$$
Recall=\frac{TP}{TP+FN}
$$

Recall (sensitivity) trả lời: trong tất cả trường hợp dương thật, hệ thống phát hiện được bao nhiêu?

$$
Specificity=\frac{TN}{TN+FP}
$$

Specificity trả lời: trong các trường hợp âm thật, hệ thống nhận diện đúng bao nhiêu?

Và:

$$
FPR=\frac{FP}{FP+TN}=1-Specificity,
\qquad
FNR=\frac{FN}{FN+TP}=1-Recall.
$$

Khi giảm threshold:

- Nhiều trường hợp được dự đoán dương hơn.
- Recall thường tăng hoặc giữ nguyên, vì ít trường hợp dương thật bị bỏ sót hơn.
- FP thường tăng; precision có thể giảm.
- Số lượt điều tra, chặn hoặc can thiệp có thể tăng.

Đây là xu hướng chung khi thay đổi threshold trên cùng tập điểm số; số liệu thực tế có thể có các bước nhảy do nhiều quan sát có cùng score.

### 2.2. Accuracy có thể che giấu vấn đề

Giả sử 10.000 giao dịch chỉ có 100 giao dịch gian lận. Một mô hình luôn dự đoán tất cả giao dịch là hợp lệ sẽ đạt accuracy 99%, nhưng recall gian lận bằng 0. Nếu chi phí bỏ sót gian lận cao, mô hình này không có giá trị vận hành.

Với dữ liệu mất cân bằng, cần xem confusion matrix, precision, recall, FPR, PR curve và **chi phí thực tế**. Không chọn threshold chỉ vì accuracy cao.

## 3. Biến chi phí thành cost matrix

Trước khi tối ưu threshold, cần thống nhất chi phí của từng quyết định với người phụ trách nghiệp vụ.

Một cost matrix đơn giản:

| Thực tế | Dự đoán âm | Dự đoán dương |
| --- | ---: | ---: |
| Âm | 0 (TN) | C_FP (FP) |
| Dương | C_FN (FN) | 0 (TP) |

Trong đó:

- `C_FP`: chi phí một false positive.
- `C_FN`: chi phí một false negative.

Giả định chi phí của TN và TP bằng 0 chỉ là cách đơn giản hóa. Trong thực tế, có thể có chi phí kiểm tra cho mọi cảnh báo, chi phí giao dịch bị trì hoãn ngay cả khi gian lận được phát hiện, hoặc lợi ích khi ngăn chặn một vụ gian lận. Khi đó nên dùng cost matrix đầy đủ.

### 3.1. Không chỉ tính tiền trực tiếp

Chi phí FP có thể gồm:

- Thời gian nhân viên điều tra một cảnh báo sai.
- Trải nghiệm xấu, cuộc gọi hỗ trợ hoặc khách hàng rời bỏ.
- Giao dịch hợp lệ bị trì hoãn hoặc từ chối.
- Chi phí vận hành và xử lý khiếu nại.

Chi phí FN có thể gồm:

- Giá trị tổn thất do sự kiện bị bỏ sót.
- Chi phí bồi hoàn, xử lý sự cố và điều tra sau đó.
- Thiệt hại uy tín hoặc nghĩa vụ pháp lý.
- Tổn thất gián tiếp trong dài hạn.

Không phải mọi FP hay FN đều có chi phí giống nhau. Một giao dịch có giá trị lớn có thể khiến FN đắt hơn giao dịch nhỏ; một khách hàng quan trọng bị chặn nhầm có thể làm FP đắt hơn trường hợp khác. Nếu chi phí thay đổi theo từng quan sát, nên tính chi phí theo từng trường hợp hoặc dùng quyết định dựa trên chi phí riêng.

### 3.2. Cần phân biệt chi phí và lợi ích

Nếu một quyết định dương tạo ra lợi ích khi phát hiện đúng, có thể ghi lợi ích đó thành chi phí âm hoặc chuyển thành utility. Điều quan trọng là các con số phải cùng đơn vị (ví dụ đồng/ca, phút/ca hoặc điểm utility/ca) và cùng góc nhìn thời gian.

Tránh gán chi phí theo cảm tính rồi báo threshold như một con số khách quan. Nên ghi nguồn ước lượng, khoảng bất định và phân tích độ nhạy khi chi phí chưa chắc chắn.

## 4. Tính expected cost từ confusion matrix

Với N quan sát, tổng chi phí của một threshold:

$$
TotalCost(t)=FP(t)\cdot C_{FP}
+FN(t)\cdot C_{FN}.
$$

Chi phí trung bình trên mỗi quan sát:

$$
EC(t)=\frac{FP(t)C_{FP}+FN(t)C_{FN}}{N}.
$$

Nếu muốn tính chi phí trên một nghìn giao dịch, có thể nhân EC(t) với 1.000. Cần ghi rõ đơn vị để không nhầm tổng chi phí với chi phí trung bình.

### 4.1. Ví dụ tính bằng tay

Một tập validation có 1.000 giao dịch. Với threshold đang xét, confusion matrix là:

| Kết quả | Số lượng |
| --- | ---: |
| TN | 850 |
| FP | 70 |
| FN | 20 |
| TP | 60 |
| Tổng | 1.000 |

Giả sử:

- Một FP có chi phí 200.000 đồng.
- Một FN có chi phí 1.800.000 đồng.

Tổng chi phí:

$$
TotalCost=70(200.000)+20(1.800.000)
=14.000.000+36.000.000
=50.000.000\text{ đồng}.
$$

Chi phí trung bình:

$$
EC=\frac{50.000.000}{1.000}
=50.000\text{ đồng/giao dịch}.
$$

Mô hình có thể có accuracy cao nhưng vẫn tốn kém nếu số FN ít nhưng mỗi FN rất đắt. Vì vậy cần so sánh nhiều threshold trên cùng dữ liệu validation và cùng cost matrix.

### 4.2. Chi phí kỳ vọng theo tỷ lệ lớp

Gọi:

- \(\pi_0=P(Y=0)\) là tỷ lệ lớp âm.
- \(\pi_1=P(Y=1)\) là tỷ lệ lớp dương.
- `FPR(t)` là tỷ lệ âm bị dự đoán dương.
- `FNR(t)` là tỷ lệ dương bị dự đoán âm.

Nếu chi phí của TN và TP bằng 0:

$$
EC(t)=\pi_0\,FPR(t)\,C_{FP}
+\pi_1\,FNR(t)\,C_{FN}.
$$

Đây là chi phí kỳ vọng trên một quan sát trong quần thể có prevalence tương ứng. Công thức cho thấy cùng một FPR/FNR nhưng chi phí có thể khác nếu tỷ lệ lớp dương hoặc chi phí mỗi lỗi thay đổi.

## 5. Suy ra threshold theo chi phí FP và FN

Nếu mô hình trả xác suất đã hiệu chỉnh:

$$
p=P(Y=1\mid X=x),
$$

ta có thể tính chi phí kỳ vọng của hai hành động cho một quan sát.

### 5.1. Trường hợp chi phí đúng bằng 0

Nếu dự đoán dương:

- Khi thực tế âm (xác suất 1−p), ta chịu chi phí FP.
- Khi thực tế dương (xác suất p), ta phát hiện đúng và chi phí bằng 0.

Do đó:

$$
Cost(\text{predict positive}\mid x)
=(1-p)C_{FP}.
$$

Nếu dự đoán âm:

$$
Cost(\text{predict negative}\mid x)
=pC_{FN}.
$$

Chọn dự đoán dương khi chi phí hành động dương nhỏ hơn hoặc bằng chi phí hành động âm:

$$
(1-p)C_{FP}\le pC_{FN}.
$$

Giải bất đẳng thức:

$$
C_{FP}\le p(C_{FP}+C_{FN}).
$$

Vì vậy threshold tối ưu theo chi phí là:

$$
\boxed{t^*=\frac{C_{FP}}{C_{FP}+C_{FN}}}.
$$

Quy tắc quyết định:

$$
\hat y=
\begin{cases}
1,&p\ge t^*,\\
0,&p<t^*.
\end{cases}
$$

Ngưỡng này là kết quả của **quyết định Bayes theo chi phí** dưới các giả định:

- p là xác suất hậu nghiệm được hiệu chỉnh phù hợp với quần thể triển khai.
- Chi phí FP và FN là cố định cho mọi quan sát.
- Chi phí của TN và TP bằng 0.
- Chỉ có hai hành động: dự đoán dương hoặc âm.
- Không có giới hạn công suất xử lý, quy định hoặc ràng buộc khác.

Nếu các giả định không đúng, cần dùng cost matrix đầy đủ hoặc tối ưu thực nghiệm trên validation với ràng buộc vận hành.

### 5.2. Ví dụ ngưỡng theo chi phí

Giả sử:

- `C_FP=200.000` đồng.
- `C_FN=1.800.000` đồng.

Khi đó:

$$
t^*=\frac{200.000}{200.000+1.800.000}=0,1.
$$

Ngưỡng 0,1 có nghĩa: nếu xác suất gian lận đã hiệu chỉnh từ 10% trở lên, chi phí kỳ vọng của việc gắn cờ không cao hơn chi phí kỳ vọng của việc cho qua, theo cost matrix đã giả định.

Xét giao dịch có `p=0,14`:

$$
Cost(+)=0,86(200.000)=172.000,
$$

$$
Cost(-)=0,14(1.800.000)=252.000.
$$

Chọn gắn cờ dương vì 172.000 nhỏ hơn 252.000 đồng.

Với giao dịch có `p=0,05`:

$$
Cost(+)=0,95(200.000)=190.000,
$$

$$
Cost(-)=0,05(1.800.000)=90.000.
$$

Chọn cho qua vì 90.000 nhỏ hơn 190.000 đồng.

### 5.3. Chi phí tổng quát cho cả quyết định đúng

Trong một số bài toán, quyết định đúng cũng có chi phí hoặc lợi ích khác nhau. Gọi:

- `C_{TN}`: chi phí khi dự đoán âm và thực tế âm.
- `C_{FP}`: chi phí khi dự đoán dương nhưng thực tế âm.
- `C_{FN}`: chi phí khi dự đoán âm nhưng thực tế dương.
- `C_{TP}`: chi phí khi dự đoán dương và thực tế dương.

Chi phí kỳ vọng của hai hành động:

$$
Cost(+\mid x)=(1-p)C_{FP}+pC_{TP},
$$

$$
Cost(-\mid x)=(1-p)C_{TN}+pC_{FN}.
$$

Chọn hành động có chi phí kỳ vọng nhỏ hơn. Trong trường hợp ngưỡng nằm trong [0,1] và quyết định dương có lợi hơn khi xác suất lớp dương cao, ngưỡng là:

$$
\boxed{
t^*=
\frac{C_{FP}-C_{TN}}
(C_{FP}-C_{TN})+(C_{FN}-C_{TP})
}
$$

Biểu thức này chỉ áp dụng khi mẫu số khác 0 và các chi phí tạo ra một điểm giao hợp lệ; nếu một hành động luôn rẻ hơn thì quyết định có thể luôn chọn hành động đó. Khi không chắc, dùng trực tiếp hai biểu thức expected cost để so sánh thay vì ép một threshold.

## 6. Chọn threshold bằng validation

Công thức Bayes hữu ích khi xác suất và chi phí đáng tin cậy. Trong thực tế, có thể chọn threshold bằng cách thử nhiều giá trị trên validation rồi tính chi phí thực nghiệm.

Quy trình:

1. Chia dữ liệu thành train, validation và test theo cách phù hợp với bài toán.
2. Fit mô hình trên train.
3. Nếu cần, hiệu chỉnh xác suất bằng dữ liệu train/validation phù hợp.
4. Tạo xác suất dự đoán cho validation.
5. Với mỗi threshold, tạo nhãn dự đoán và tính FP, FN, total cost, precision, recall.
6. Chọn threshold có chi phí thấp nhất trong các phương án đáp ứng yêu cầu nghiệp vụ.
7. Đánh giá quy trình đã chốt trên test độc lập đúng một lần.

**Không chọn threshold trên test rồi báo chi phí trên chính test đó như kết quả đánh giá độc lập.** Việc thử nhiều ngưỡng là một bước tối ưu siêu tham số và có thể overfit validation.

### 6.1. Mã Python tìm threshold có chi phí thấp nhất

Ví dụ dưới đây giả định:

- `y_valid` chứa nhãn thật, với 1 là gian lận và 0 là hợp lệ.
- `p_valid` là xác suất lớp 1 đã được tạo từ mô hình fit trên train.
- Chi phí FP và FN là cố định.

```python
import numpy as np
import pandas as pd
from sklearn.metrics import confusion_matrix

# model đã được fit chỉ trên tập train.
# Xác định đúng cột xác suất của lớp dương theo classes_.
positive_index = np.flatnonzero(model.classes_ == 1)[0]
p_valid = model.predict_proba(X_valid)[:, positive_index]

cost_fp = 200_000
cost_fn = 1_800_000

thresholds = np.r_[
    0.0,
    np.linspace(0.01, 0.99, 99),
    np.nextafter(1.0, np.inf),
]
records = []

for threshold in thresholds:
    y_pred = (p_valid >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(
        y_valid,
        y_pred,
        labels=[0, 1],
    ).ravel()

    total_cost = fp * cost_fp + fn * cost_fn
    records.append({
        "threshold": threshold,
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "tp": tp,
        "total_cost": total_cost,
        "cost_per_case": total_cost / len(y_valid),
        "precision": tp / (tp + fp) if tp + fp else np.nan,
        "recall": tp / (tp + fn) if tp + fn else np.nan,
    })

results = pd.DataFrame(records)
best = results.loc[results["total_cost"].idxmin()]

print(best)
```

Đoạn mã trả về threshold có tổng chi phí nhỏ nhất trên validation trong lưới đã thử. Nếu muốn xét cả ngưỡng dự đoán tất cả âm hoặc tất cả dương, hãy thêm các ngưỡng biên phù hợp; cách dùng `>=` cũng cần nhất quán khi đánh giá và triển khai.

Đoạn mã dùng số đếm FP/FN thực tế nên giả định validation có prevalence gần với quần thể triển khai. Nếu validation được lấy mẫu cân bằng, undersample lớp âm hoặc oversample lớp dương, chi phí đếm thô sẽ không đại diện cho production. Khi đó hãy dùng công thức expected cost với prevalence triển khai ở mục 6.2 hoặc trọng số mẫu phù hợp.

Kết quả có thể có nhiều threshold cùng một chi phí vì các xác suất dự đoán có thể lặp hoặc không có quan sát trong một khoảng score. Nên xem toàn bộ bảng kết quả và chọn phương án ổn định, dễ vận hành, thay vì chỉ lấy một số có nhiều chữ số thập phân.

### 6.2. Tính chi phí từ ROC points

Với cost matrix chỉ phạt FP và FN, chi phí kỳ vọng trên mỗi quan sát là:

$$
EC(t)=
\pi_0\,FPR(t)\,C_{FP}
+\pi_1\,[1-TPR(t)]\,C_{FN}.
$$

Trong đó `TPR=Recall` và `1-TPR=FNR`. Khi dùng ROC curve, có thể tính chi phí cho từng điểm threshold và chọn điểm thấp nhất. Cần dùng prevalence \(\pi_0,\pi_1\) phù hợp với quần thể triển khai, không mặc định prevalence của một tập validation đã được lấy mẫu cân bằng.

ROC AUC đo khả năng xếp hạng trên nhiều ngưỡng; nó không tự cho biết threshold nào có chi phí thấp nhất. Hai mô hình có AUC gần nhau vẫn có thể có chi phí rất khác ở vùng threshold mà nghiệp vụ quan tâm.

## 7. ROC curve, PR curve và dữ liệu mất cân bằng

### 7.1. ROC curve

ROC curve biểu diễn:

- Trục x: False Positive Rate.
- Trục y: True Positive Rate (Recall).

Mỗi điểm tương ứng một threshold. ROC giúp xem sự đánh đổi giữa phát hiện lớp dương và tỷ lệ cảnh báo sai trên lớp âm.

Với chi phí cố định và prevalence đã biết, các đường đẳng chi phí trên ROC có độ dốc:

$$
slope=\frac{C_{FP}\pi_0}{C_{FN}\pi_1}.
$$

Điều này giải thích vì sao prevalence và chi phí đều ảnh hưởng điểm vận hành tối ưu. Khi lớp dương hiếm hoặc FN rất đắt, vùng ROC phù hợp có thể khác vùng được chọn bằng tiêu chí Youden (TPR−FPR).

### 7.2. Precision-Recall curve

PR curve biểu diễn precision theo recall. Khi lớp dương hiếm, PR curve thường giúp đánh giá rõ hơn chất lượng các cảnh báo dương vì precision phản ánh trực tiếp tỷ lệ cảnh báo đúng.

Baseline precision của bộ phân loại ngẫu nhiên thường bằng prevalence lớp dương. Nếu prevalence thay đổi, PR curve và average precision cũng có thể thay đổi đáng kể.

### 7.3. Chọn metric theo mục tiêu

| Mục tiêu | Chỉ số nên xem |
| --- | --- |
| Giảm chi phí tiền tệ | Expected cost / cost per case |
| Không bỏ sót nhiều ca dương | Recall, FNR |
| Hạn chế cảnh báo sai | Precision, FPR |
| Cân bằng precision và recall | F1 hoặc F-beta |
| Đánh giá xếp hạng tổng quát | ROC AUC, average precision |
| Kiểm tra chất lượng xác suất | Calibration curve, Brier score, log loss |

F1 không chứa chi phí tiền tệ trực tiếp và ngầm cân bằng precision/recall theo một cách cụ thể. F-beta cho phép nhấn mạnh recall hoặc precision hơn, nhưng cũng không thay thế cost matrix nếu chi phí đã có đơn vị nghiệp vụ rõ ràng.

## 8. Calibration: xác suất phải đáng tin trước khi áp dụng ngưỡng Bayes

Ngưỡng công thức `C_FP/(C_FP+C_FN)` giả định p là xác suất hậu nghiệm phù hợp. Một mô hình có thể xếp hạng tốt nhưng dự đoán xác suất quá cao hoặc quá thấp.

### 8.1. Calibration nghĩa là gì?

Một mô hình được hiệu chỉnh tốt nếu trong nhóm trường hợp được dự đoán xác suất khoảng 0,2, tỷ lệ dương thực tế cũng xấp xỉ 20% qua đủ nhiều quan sát tương tự.

Calibration khác discrimination:

- **Discrimination:** mô hình xếp trường hợp dương cao hơn trường hợp âm.
- **Calibration:** con số xác suất dự đoán gần với tần suất thực tế.

ROC AUC có thể cao trong khi calibration kém. Nếu dùng xác suất để tính expected cost từng trường hợp, calibration rất quan trọng.

### 8.2. Cách kiểm tra calibration

- **Reliability diagram:** chia xác suất dự đoán thành các nhóm, so sánh xác suất trung bình với tỷ lệ dương quan sát.
- **Brier score:** trung bình bình phương sai khác giữa xác suất dự đoán và nhãn 0/1.
- **Log loss:** phạt mạnh dự đoán xác suất rất tự tin nhưng sai.

Brier score và log loss phản ánh cả calibration lẫn độ phân giải/discrimination; không nên coi một metric duy nhất là chẩn đoán đầy đủ. Reliability diagram cần đủ mẫu mỗi bin, nhất là khi lớp dương hiếm.

### 8.3. Hiệu chỉnh xác suất

Một số cách thường gặp:

- **Platt scaling / sigmoid calibration:** học một hàm sigmoid trên score của mô hình.
- **Isotonic regression:** học hàm đơn điệu linh hoạt hơn; thường cần nhiều dữ liệu hiệu chỉnh hơn để tránh overfit.

Calibration phải được fit trên dữ liệu không dùng để fit trực tiếp mô hình cơ sở, hoặc qua cross-validation phù hợp. Không fit calibrator trên test. Sau khi hiệu chỉnh, cần đánh giá lại calibration và chi phí trên validation độc lập hoặc trong quy trình nested CV.

Nếu dùng mô hình đã huấn luyện trên dữ liệu resampling hoặc class weighting, xác suất có thể không phản ánh prevalence tự nhiên. Hãy kiểm tra calibration trên validation có phân phối gần với triển khai.

## 9. Threshold tuning và data leakage

Threshold được chọn từ kết quả validation. Nếu dùng test để thử nhiều threshold, chọn threshold thấp nhất chi phí rồi báo chi phí trên test, test đã trở thành dữ liệu tối ưu hóa.

### 9.1. Phân chia dữ liệu

Một cách tổ chức:

| Tập | Mục đích |
| --- | --- |
| Train | Fit preprocessing và mô hình |
| Calibration/validation | Hiệu chỉnh xác suất và/hoặc chọn threshold |
| Test | Đánh giá cuối cùng sau khi chốt pipeline và threshold |

Nếu dữ liệu ít, có thể dùng cross-validation hoặc nested cross-validation:

- Vòng trong chọn mô hình, tham số, calibration và threshold.
- Vòng ngoài ước lượng hiệu năng của toàn bộ quy trình lựa chọn.

Nếu chỉ dùng out-of-fold predictions để chọn threshold trên train, cần một test độc lập hoặc vòng đánh giá ngoài để báo hiệu năng không thiên lệch.

### 9.2. Dữ liệu theo nhóm hoặc thời gian

Với nhiều giao dịch từ cùng khách hàng, chia ngẫu nhiên từng dòng có thể làm thông tin của một khách xuất hiện ở cả train và validation. Dùng group-aware split nếu mục tiêu là khái quát hóa sang khách mới.

Nếu triển khai dự báo tương lai, dùng time-based split để train chỉ nhìn quá khứ và validation/test ở giai đoạn sau. Threshold cũng phải được chọn theo cách phản ánh giai đoạn triển khai.

### 9.3. Không để preprocessing nhìn thấy validation/test

Imputation, scaling, feature selection, resampling và calibration đều phải nằm trong quy trình fit đúng phạm vi. Khi threshold tuning được đánh giá bằng CV, mọi bước học từ dữ liệu phải được lặp lại trong từng fold phù hợp.

## 10. Threshold, class_weight và resampling không phải một việc

Ba thao tác này có liên quan nhưng tác động khác nhau:

- **Threshold tuning:** thay đổi quy tắc chuyển score/probability thành nhãn, không fit lại mô hình.
- **Class weighting:** thay đổi trọng số lỗi trong hàm mất mát khi huấn luyện, do đó có thể làm thay đổi mô hình và score.
- **Resampling:** thay đổi phân bố quan sát trong tập train bằng oversampling, undersampling hoặc phương pháp tổng hợp.

Class weighting và resampling có thể cải thiện khả năng học tín hiệu lớp hiếm, nhưng cũng có thể làm xác suất đầu ra lệch khỏi prevalence triển khai. Cần kiểm tra calibration trước khi dùng ngưỡng xác suất theo cost matrix.

Không nên vừa dùng trọng số lớp rất mạnh vừa hạ threshold mà không đo chi phí validation; hai lựa chọn có thể cộng dồn làm số cảnh báo vượt năng lực xử lý.

## 11. Chi phí thay đổi theo từng trường hợp và giới hạn vận hành

Ngưỡng cố định phù hợp khi chi phí tương đối giống nhau giữa các trường hợp. Nếu chi phí thay đổi theo số tiền giao dịch, phân khúc khách hàng hoặc mức độ nghiêm trọng, một threshold chung có thể không tối ưu.

### 11.1. Chi phí riêng cho từng quan sát

Gọi `C_FP(x)` và `C_FN(x)` là chi phí theo đặc trưng quan sát. Với chi phí đúng bằng 0, quyết định dương khi:

$$
p(x)\ge
\frac{C_{FP}(x)}
{C_{FP}(x)+C_{FN}(x)}.
$$

Ví dụ, giao dịch có giá trị lớn có thể có chi phí FN cao hơn nên ngưỡng gắn cờ thấp hơn. Nhưng mọi quy tắc phải được kiểm tra tính hợp pháp, công bằng, khả năng giải thích và rủi ro phân biệt đối xử.

### 11.2. Giới hạn số cảnh báo

Đôi khi đội điều tra chỉ có thể xử lý 500 cảnh báo mỗi ngày. Khi đó bài toán có thể là chọn top-K trường hợp theo lợi ích ròng hoặc expected cost, thay vì dùng một threshold cố định không xét năng lực.

Nếu số cảnh báo tối ưu theo chi phí vượt quá năng lực, cần:

- Xác định ưu tiên theo chi phí/lợi ích kỳ vọng.
- Xem xét hàng đợi kiểm tra thủ công hoặc hành động trung gian.
- Đo chi phí của việc trì hoãn.
- Báo rõ threshold và tỷ lệ trường hợp không được xử lý.

### 11.3. Hành động thứ ba: chuyển chuyên gia xem xét

Không phải lúc nào cũng chỉ có hai hành động. Có thể có:

- Cho qua tự động.
- Chặn tự động.
- Chuyển người kiểm tra.

Khi có hành động review, cần thêm chi phí kiểm tra, thời gian chờ và hậu quả nếu review sai. Chọn hành động có expected cost nhỏ nhất cho từng trường hợp; không cố ép mọi tình huống vào một ngưỡng nhị phân duy nhất.

## 12. Mở rộng sang phân loại nhiều lớp

Với K lớp, mô hình trả xác suất \(p_k=P(Y=k\mid x)\). Nếu chi phí của hành động a khi lớp thật là k được ký hiệu `C(a,k)`, expected cost của hành động a:

$$
EC(a\mid x)=\sum_{k=1}^{K}p_k C(a,k).
$$

Chọn:

$$
a^*=\arg\min_a EC(a\mid x).
$$

Trong phân loại nhiều lớp, chọn lớp có xác suất lớn nhất chỉ tối ưu lỗi 0–1 (mọi dự đoán sai có cùng chi phí). Nếu nhầm lớp A thành B đắt hơn nhầm A thành C, cần dùng cost matrix thay cho argmax xác suất đơn giản.

## 13. Theo dõi threshold sau khi triển khai

Threshold được chọn từ dữ liệu quá khứ không nhất thiết giữ tối ưu mãi mãi. Cần theo dõi:

- **Prevalence:** tỷ lệ lớp dương có thay đổi?
- **Calibration:** xác suất dự đoán có còn khớp tần suất thực tế?
- **Confusion matrix:** FP, FN, TP, TN theo thời gian và nhóm.
- **Expected cost:** chi phí thực tế theo cost matrix mới nhất.
- **Volume:** số cảnh báo mỗi ngày có phù hợp năng lực?
- **Data drift:** phân phối đặc trưng và score có thay đổi?
- **Outcome delay:** nhãn thật có đến muộn hoặc thiếu không?

Nếu prevalence thay đổi, ngay cả khi ROC/độ xếp hạng ổn định, precision và expected cost có thể thay đổi. Không tự động thay threshold theo một tuần dữ liệu nhiễu; cần quy trình đánh giá, phê duyệt và lưu phiên bản để có thể truy vết.

## 14. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách làm tốt hơn |
| --- | --- | --- |
| Luôn dùng threshold 0,5 | Ngầm giả định chi phí FP/FN cân bằng và xác suất đáng tin | Dùng cost matrix và validation |
| Chỉ tối ưu accuracy | Có thể bỏ sót lớp hiếm có chi phí cao | Tính expected cost, recall, precision và FPR |
| Coi score SVM là xác suất | Score chưa chắc có ý nghĩa xác suất | Calibration trước khi dùng ngưỡng Bayes |
| Chọn threshold trên test | Test bị dùng để tối ưu | Chọn trên validation/CV, test đánh giá cuối |
| Chỉ nhìn ROC AUC | AUC không chọn threshold vận hành | Tính chi phí theo từng threshold |
| Bỏ qua prevalence | Cùng FPR/FNR nhưng số lỗi và chi phí thay đổi | Dùng prevalence triển khai hoặc hiệu chỉnh ước lượng |
| Coi mọi FP/FN có cùng chi phí | Chi phí có thể phụ thuộc từng trường hợp | Dùng cost matrix theo nhóm hoặc từng quan sát |
| Dùng class_weight rồi vẫn giữ ngưỡng cũ | Phân phối score/xác suất có thể đổi | Đánh giá calibration và chọn lại threshold |
| Chỉ tối ưu số liệu, quên năng lực vận hành | Cảnh báo có thể vượt khả năng xử lý | Thêm ràng buộc volume, review hoặc top-K |
| Cập nhật threshold mà không lưu phiên bản | Khó truy vết và so sánh | Ghi model, calibrator, threshold, chi phí và ngày hiệu lực |

## 15. Bài tập tự luyện

Các bài tập độc lập. Hãy tự giải trước khi xem phần tự đối chiếu.

**Bài 1 — Confusion matrix và chi phí.** Một tập validation có 2.000 trường hợp, gồm TN=1.700, FP=180, FN=20, TP=100. Nếu chi phí FP là 50.000 đồng và FN là 900.000 đồng, hãy tính tổng chi phí và chi phí trung bình mỗi trường hợp.

**Bài 2 — Threshold theo chi phí.** Chi phí FP là 100.000 đồng, chi phí FN là 900.000 đồng, chi phí dự đoán đúng bằng 0. Tính threshold Bayes tối ưu.

**Bài 3 — Chọn hành động cho một xác suất.** Với cost matrix ở bài 2, một trường hợp có xác suất lớp dương đã hiệu chỉnh là 0,08. Tính expected cost nếu dự đoán dương và nếu dự đoán âm. Chọn hành động.

**Bài 4 — Threshold 0,5.** Nêu các giả định để threshold 0,5 là lựa chọn Bayes hợp lý. Nếu FN đắt hơn FP chín lần, ngưỡng thay đổi thế nào?

**Bài 5 — Prevalence.** Hai mô hình có cùng FPR=2% và FNR=10%, chi phí FP=10 đơn vị, FN=100 đơn vị. Tính expected cost trên một quan sát khi prevalence dương lần lượt là 1% và 10%.

**Bài 6 — Calibration.** Một mô hình có ROC AUC tốt nhưng thường dự đoán xác suất 0,8 cho các trường hợp mà chỉ 0,5 trong số đó thực sự dương. Có thể dùng trực tiếp threshold Bayes từ cost matrix không? Cần làm gì?

**Bài 7 — Data leakage.** Một nhóm thử 100 threshold trên test, chọn threshold có chi phí nhỏ nhất và báo chi phí đó. Vấn đề là gì? Sửa quy trình thế nào?

**Bài 8 — Capacity constraint.** Ngưỡng có chi phí thấp nhất tạo ra 2.000 cảnh báo/ngày, nhưng đội điều tra chỉ xử lý được 500. Nêu hai cách điều chỉnh quyết định và một metric vận hành cần báo.

**Bài 9 — Chi phí thay đổi theo giao dịch.** Vì sao một giao dịch 10 triệu đồng và một giao dịch 1 tỷ đồng có thể cần threshold khác nhau? Viết công thức ngưỡng khi chi phí FP/FN phụ thuộc x.

### Tự đối chiếu đáp án

1. Tổng chi phí = 180 × 50.000 + 20 × 900.000 = 9.000.000 + 18.000.000 = **27.000.000 đồng**. Chi phí trung bình = 27.000.000/2.000 = **13.500 đồng/trường hợp**.
2. \(t^*=100.000/(100.000+900.000)=0,1\), tức **10%**.
3. Dự đoán dương: (1−0,08)×100.000 = **92.000 đồng**. Dự đoán âm: 0,08×900.000 = **72.000 đồng**. Chọn dự đoán âm vì expected cost thấp hơn.
4. Cần xác suất được hiệu chỉnh, chi phí FP và FN bằng nhau, chi phí dự đoán đúng bằng 0 và không có ràng buộc khác. Nếu FN đắt gấp 9 lần FP, threshold = 1/(1+9) = **0,1** (với C_FP=1, C_FN=9 theo cùng đơn vị).
5. Với prevalence 1%: EC = 0,99×0,02×10 + 0,01×0,10×100 = 0,198 + 0,1 = **0,298 đơn vị/trường hợp**. Với prevalence 10%: EC = 0,9×0,02×10 + 0,1×0,10×100 = 0,18 + 1 = **1,18 đơn vị/trường hợp**.
6. Không nên dùng trực tiếp ngưỡng Bayes như thể xác suất đã hiệu chỉnh. Cần fit calibrator trên dữ liệu riêng/OOF phù hợp, kiểm tra reliability diagram/Brier score, rồi chọn và đánh giá threshold trên validation.
7. Test đã bị dùng để tối ưu threshold nên kết quả báo cáo lạc quan và không còn là đánh giá độc lập. Chuyển bước chọn threshold sang validation hoặc vòng CV trong; giữ test chỉ cho đánh giá cuối.
8. Có thể đặt giới hạn top-500 theo expected benefit/cost hoặc thêm hành động review/ưu tiên theo mức rủi ro. Báo **số cảnh báo/ngày** hoặc tỷ lệ hàng đợi vượt công suất, cùng chi phí của các trường hợp bị trì hoãn.
9. Thiệt hại khi bỏ sót giao dịch lớn có thể cao hơn nên C_FN(x) khác nhau. Với chi phí đúng bằng 0, ngưỡng theo từng trường hợp là \(t(x)=C_{FP}(x)/(C_{FP}(x)+C_{FN}(x))\).

## Ghi nhớ

Threshold biến xác suất hoặc score thành quyết định. Khi chỉ có chi phí FP và FN, chi phí quyết định đúng bằng 0 và xác suất đã hiệu chỉnh, ngưỡng Bayes là **\(C_{FP}/(C_{FP}+C_{FN})\)**. Trong thực tế, hãy xác định cost matrix cùng nghiệp vụ, tính expected cost trên validation, xem prevalence, calibration, ROC/PR và giới hạn vận hành. Chọn threshold trong train/validation hoặc cross-validation phù hợp, giữ test độc lập để đánh giá cuối, và theo dõi chi phí sau triển khai. Mục tiêu là chọn hành động có tổn thất kỳ vọng phù hợp với bối cảnh, không mặc định mọi bài toán phải dùng 0,5.
