# Micro, macro, weighted averaging và đánh giá đa lớp

## Mục tiêu học tập

Trong phân loại đa lớp, một mô hình có thể dự đoán rất tốt lớp phổ biến nhưng bỏ sót phần lớn mẫu của lớp hiếm. Một con số accuracy duy nhất thường không cho thấy sự mất cân bằng đó. Micro, macro và weighted averaging là ba cách tổng hợp precision, recall và F1 từ kết quả từng lớp; mỗi cách trả lời một câu hỏi đánh giá khác nhau.

Sau bài học, bạn có thể:

1. Đọc confusion matrix đa lớp và tính TP, FP, FN theo cách one-vs-rest.
2. Tính precision, recall và F1 cho từng lớp.
3. Phân biệt micro, macro và weighted averaging.
4. Giải thích vì sao micro precision/recall/F1 bằng accuracy trong phân loại đa lớp single-label.
5. Hiểu vì sao macro nhạy với lớp hiếm còn weighted bị chi phối bởi support.
6. Phân biệt đánh giá multiclass và multilabel, gồm cả sample averaging.
7. Chọn metric theo mục tiêu nghiệp vụ, phân phối lớp và chi phí sai lầm.
8. Dùng scikit-learn để báo cáo metric theo lớp và metric tổng hợp một cách nhất quán.
9. Tránh các lỗi do lớp không xuất hiện, chia fold thiếu phân tầng hoặc chọn nhầm kiểu averaging.

Bài thuộc chương **Đánh giá mô hình** trong module **AI_MACHINE_LEARNING**. Đánh giá mô hình cần cho biết mô hình hoạt động tốt đến đâu trên dữ liệu chưa dùng để huấn luyện và sai ở nhóm đối tượng nào. Với bài toán đa lớp, cách tổng hợp metric có thể làm thay đổi đáng kể cách ta nhìn nhận chất lượng mô hình.

## 1. Từ confusion matrix đến metric theo lớp

### 1.1. Confusion matrix đa lớp

Với K lớp, confusion matrix là ma trận K × K. Theo quy ước phổ biến của scikit-learn:

- Hàng là nhãn thực tế.
- Cột là nhãn dự đoán.
- Phần tử ở hàng i, cột j là số mẫu thực tế thuộc lớp i nhưng được dự đoán thành lớp j.
- Đường chéo chính là các dự đoán đúng.

Ví dụ có ba lớp A, B, C:

| Thực tế \ Dự đoán | A | B | C | Support |
| --- | ---: | ---: | ---: | ---: |
| A | 72 | 8 | 0 | 80 |
| B | 3 | 10 | 2 | 15 |
| C | 0 | 1 | 4 | 5 |
| Tổng dự đoán | 75 | 19 | 6 | 100 |

Support của một lớp là số mẫu thực tế thuộc lớp đó, tức tổng các phần tử trên hàng tương ứng. Trong ví dụ, A có 80 mẫu, B có 15 mẫu và C có 5 mẫu. Dữ liệu mất cân bằng rõ rệt: lớp A chiếm 80% số mẫu.

### 1.2. TP, FP và FN theo cách one-vs-rest

Để tính metric cho một lớp k, xem lớp k là positive và gộp tất cả lớp còn lại thành negative:

- TP (True Positive): mẫu thuộc lớp k và được dự đoán đúng là k.
- FP (False Positive): mẫu không thuộc lớp k nhưng bị dự đoán thành k.
- FN (False Negative): mẫu thuộc lớp k nhưng bị dự đoán thành lớp khác.
- TN (True Negative): mẫu không thuộc lớp k và cũng không bị dự đoán thành k.

Với lớp A trong bảng:

- TP_A = 72.
- FP_A = 3 + 0 = 3.
- FN_A = 8 + 0 = 8.

Với lớp B:

- TP_B = 10.
- FP_B = 8 + 1 = 9.
- FN_B = 3 + 2 = 5.

Với lớp C:

- TP_C = 4.
- FP_C = 0 + 2 = 2.
- FN_C = 0 + 1 = 1.

Không cộng TN của từng lớp để tính micro precision/recall/F1 trong bài toán đa lớp. TN rất lớn khi số lớp nhiều và không phải thành phần của ba metric này.

### 1.3. Precision, recall và F1 theo lớp

Với lớp k:

\[
\operatorname{Precision}_k=
\frac{TP_k}{TP_k+FP_k}
\]

\[
\operatorname{Recall}_k=
\frac{TP_k}{TP_k+FN_k}
\]

\[
\operatorname{F1}_k=
\frac{2\operatorname{Precision}_k\operatorname{Recall}_k}
{\operatorname{Precision}_k+\operatorname{Recall}_k}.
\]

Precision trả lời: trong các mẫu mô hình dự đoán là lớp k, bao nhiêu phần trăm thực sự thuộc k?

Recall trả lời: trong các mẫu thực tế thuộc lớp k, mô hình tìm được bao nhiêu phần trăm?

F1 là trung bình điều hòa của precision và recall, nên thấp nếu một trong hai thành phần thấp.

### 1.4. Tính metric cho ví dụ

| Lớp | TP | FP | FN | Precision | Recall | F1 | Support |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 72 | 3 | 8 | 0,960 | 0,900 | 0,929 | 80 |
| B | 10 | 9 | 5 | 0,526 | 0,667 | 0,588 | 15 |
| C | 4 | 2 | 1 | 0,667 | 0,800 | 0,727 | 5 |

Mô hình làm tốt ở lớp A nhưng precision và F1 của lớp B thấp hơn đáng kể. Nếu chỉ nhìn accuracy, ta có thể bỏ qua vấn đề này.

## 2. Micro averaging

Micro averaging cộng TP, FP và FN của tất cả lớp trước, rồi mới tính metric:

\[
TP_{\text{micro}}=\sum_{k=1}^{K}TP_k,
\quad
FP_{\text{micro}}=\sum_{k=1}^{K}FP_k,
\quad
FN_{\text{micro}}=\sum_{k=1}^{K}FN_k.
\]

Sau đó:

\[
P_{\text{micro}}=
\frac{TP_{\text{micro}}}
{TP_{\text{micro}}+FP_{\text{micro}}}
\]

\[
R_{\text{micro}}=
\frac{TP_{\text{micro}}}
{TP_{\text{micro}}+FN_{\text{micro}}}
\]

\[
F1_{\text{micro}}=
\frac{2P_{\text{micro}}R_{\text{micro}}}
{P_{\text{micro}}+R_{\text{micro}}}.
\]

### 2.1. Tính micro trong ví dụ

Tổng TP:

\[
TP_{\text{micro}}=72+10+4=86.
\]

Tổng FP và FN:

\[
FP_{\text{micro}}=3+9+2=14,
\qquad
FN_{\text{micro}}=8+5+1=14.
\]

Vì vậy:

\[
P_{\text{micro}}=\frac{86}{86+14}=0,86
\]

\[
R_{\text{micro}}=\frac{86}{86+14}=0,86
\]

\[
F1_{\text{micro}}=0,86.
\]

### 2.2. Vì sao micro bằng accuracy trong multiclass single-label?

Trong phân loại đa lớp single-label, mỗi mẫu có đúng một nhãn thực tế và mô hình đưa ra đúng một nhãn dự đoán:

- Mỗi dự đoán sai tạo đúng một FP cho lớp được dự đoán và một FN cho lớp thực tế.
- Mỗi dự đoán đúng đóng góp một TP cho đúng một lớp.
- Tổng TP bằng số dự đoán đúng.
- Tổng số mẫu bằng tổng TP cộng số dự đoán sai.

Do đó:

\[
P_{\text{micro}}=R_{\text{micro}}=F1_{\text{micro}}
=\operatorname{Accuracy}.
\]

Đây là tính chất khi đánh giá đầy đủ tất cả lớp của bài toán single-label multiclass. Nếu chỉ truyền một tập con labels vào hàm metric, micro average chỉ tính các lớp được chọn và không còn nhất thiết bằng accuracy trên toàn bộ dữ liệu. Đây cũng không phải quy tắc đúng cho mọi bài toán phân loại.

### 2.3. Khi nào dùng micro?

Micro phù hợp khi:

- Mỗi quyết định dự đoán có trọng số như nhau.
- Muốn đo hiệu năng tổng thể trên tất cả quyết định lớp.
- Phân phối lớp phản ánh đúng tần suất vận hành và ta muốn metric tổng thể chịu ảnh hưởng theo số lượng mẫu.
- Trong multilabel, muốn cộng tất cả quyết định nhãn dương/âm trên toàn bộ mẫu trước khi tính metric.

Hạn chế: lớp phổ biến thường đóng góp nhiều quyết định hơn. Một mô hình có micro F1 cao vẫn có thể bỏ sót phần lớn lớp hiếm.

## 3. Macro averaging

Macro averaging tính metric riêng cho từng lớp, sau đó lấy trung bình cộng không trọng số:

\[
P_{\text{macro}}=
\frac{1}{K}\sum_{k=1}^{K}P_k
\]

\[
R_{\text{macro}}=
\frac{1}{K}\sum_{k=1}^{K}R_k
\]

\[
F1_{\text{macro}}=
\frac{1}{K}\sum_{k=1}^{K}F1_k.
\]

Mỗi lớp có trọng số bằng nhau, bất kể support lớn hay nhỏ.

### 3.1. Tính macro trong ví dụ

Macro precision:

\[
P_{\text{macro}}=
\frac{0,960+0,526+0,667}{3}
\approx0,718.
\]

Macro recall:

\[
R_{\text{macro}}=
\frac{0,900+0,667+0,800}{3}
\approx0,789.
\]

Macro F1:

\[
F1_{\text{macro}}=
\frac{0,929+0,588+0,727}{3}
\approx0,748.
\]

Lớp C chỉ có 5 mẫu nhưng vẫn đóng góp một phần ba vào macro average, giống như lớp A có 80 mẫu. Vì vậy macro phản ánh rõ hơn chất lượng trên các lớp ít dữ liệu.

### 3.2. Macro F1 không phải F1 của macro precision và macro recall

Phải tính F1 theo từng lớp rồi mới lấy trung bình:

\[
F1_{\text{macro}}=\frac{1}{K}\sum_k F1_k.
\]

Không được thay bằng:

\[
\frac{2P_{\text{macro}}R_{\text{macro}}}
{P_{\text{macro}}+R_{\text{macro}}}.
\]

Hai kết quả nói chung khác nhau vì phép lấy trung bình và phép tính trung bình điều hòa không giao hoán.

### 3.3. Khi nào dùng macro?

Macro phù hợp khi:

- Muốn mỗi lớp có tiếng nói ngang nhau trong đánh giá.
- Các lớp hiếm vẫn quan trọng về nghiệp vụ.
- Muốn phát hiện mô hình chỉ hoạt động tốt trên lớp phổ biến.
- Muốn so sánh chất lượng giữa các lớp mà không để support chi phối hoàn toàn.

Hạn chế: metric có thể biến động mạnh nếu một lớp có rất ít mẫu. Một vài dự đoán thay đổi ở lớp hiếm có thể làm macro F1 thay đổi đáng kể.

## 4. Weighted averaging

Weighted averaging cũng tính metric riêng theo lớp, nhưng lấy trung bình có trọng số theo support:

\[
P_{\text{weighted}}=
\frac{\sum_{k=1}^{K}n_kP_k}
{\sum_{k=1}^{K}n_k}
\]

\[
R_{\text{weighted}}=
\frac{\sum_{k=1}^{K}n_kR_k}
{\sum_{k=1}^{K}n_k}
\]

\[
F1_{\text{weighted}}=
\frac{\sum_{k=1}^{K}n_kF1_k}
{\sum_{k=1}^{K}n_k},
\]

trong đó \(n_k\) là support của lớp k trong nhãn thực tế.

### 4.1. Tính weighted trong ví dụ

Support lần lượt là 80, 15 và 5; tổng bằng 100.

Weighted precision:

\[
P_{\text{weighted}}=
0,8(0,960)+0,15(0,526)+0,05(0,667)
\approx0,880.
\]

Weighted recall:

\[
R_{\text{weighted}}=
0,8(0,900)+0,15(0,667)+0,05(0,800)
=0,860.
\]

Weighted F1:

\[
F1_{\text{weighted}}=
0,8(0,929)+0,15(0,588)+0,05(0,727)
\approx0,868.
\]

Weighted F1 cao hơn macro F1 đáng kể vì lớp A chiếm 80% dữ liệu và có F1 cao.

### 4.2. Một tính chất quan trọng của weighted recall

Trong phân loại single-label multiclass, nếu đưa đầy đủ tất cả lớp vào phép tính và support là số mẫu thực tế:

\[
R_{\text{weighted}}=
\frac{1}{N}\sum_k n_k\frac{TP_k}{n_k}
=\frac{\sum_kTP_k}{N}
=\operatorname{Accuracy}.
\]

Vì vậy weighted recall bằng accuracy trong trường hợp này. Điều đó không có nghĩa weighted precision hoặc weighted F1 cũng bằng accuracy; hai metric đó nói chung khác.

### 4.3. Khi nào dùng weighted?

Weighted phù hợp khi:

- Muốn trung bình theo cơ cấu dữ liệu thực tế.
- Tần suất lớp là một phần quan trọng của mục tiêu đánh giá.
- Muốn một con số tổng hợp nhưng vẫn tính metric từ từng lớp.

Hạn chế: weighted có thể che giấu hiệu năng rất thấp ở lớp hiếm. Nó không tự động thể hiện mức độ quan trọng nghiệp vụ của lớp. Nếu một lớp hiếm nhưng gây thiệt hại lớn khi bỏ sót, support thấp không phải lý do hợp lý để cho lớp đó trọng số thấp.

## 5. So sánh ba cách averaging

<escape>
Micro:    cộng TP/FP/FN của mọi lớp -> tính metric một lần
Macro:    tính metric từng lớp      -> trung bình đều giữa các lớp
Weighted: tính metric từng lớp      -> trung bình theo support từng lớp
</escape>

Kết quả của ví dụ:

| Averaging | Precision | Recall | F1 |
| --- | ---: | ---: | ---: |
| Micro | 0,860 | 0,860 | 0,860 |
| Macro | 0,718 | 0,789 | 0,748 |
| Weighted | 0,880 | 0,860 | 0,868 |

Các con số khác nhau vì cách tổng hợp khác nhau, không phải vì mô hình thay đổi.

| Câu hỏi đánh giá | Cách tổng hợp thường hữu ích |
| --- | --- |
| Tổng thể mô hình đúng bao nhiêu quyết định? | Micro hoặc accuracy trong single-label multiclass |
| Mỗi lớp hoạt động tốt đến đâu nếu coi trọng ngang nhau? | Macro |
| Hiệu năng trung bình theo cơ cấu mẫu thực tế? | Weighted |
| Lớp nào đang bị bỏ sót? | Per-class recall và confusion matrix |
| Dương tính giả tập trung ở lớp nào? | Per-class precision và confusion matrix |

Không có một kiểu averaging tốt nhất cho mọi bài toán. Hãy chọn theo mục tiêu, sau đó luôn xem metric theo từng lớp để hiểu nguồn gốc con số tổng hợp.

## 6. Multiclass và multilabel không giống nhau

### 6.1. Multiclass single-label

Mỗi mẫu thuộc đúng một lớp trong K lớp. Ví dụ, một email được phân loại thành spam, quảng cáo hoặc bình thường. Mỗi mẫu chỉ có một nhãn đúng.

Trong trường hợp này, micro precision, micro recall và micro F1 đều bằng accuracy.

### 6.2. Multilabel

Một mẫu có thể đồng thời có nhiều nhãn. Ví dụ, một bài viết có thể mang các nhãn công nghệ, kinh doanh và giáo dục cùng lúc.

Mỗi cặp mẫu-nhãn được xem như một quyết định dương/âm. Micro averaging cộng các TP/FP/FN qua mọi nhãn; nó không còn bằng exact-match accuracy (tỷ lệ mẫu có toàn bộ tập nhãn dự đoán khớp hoàn toàn).

### 6.3. Sample averaging trong multilabel

Trong scikit-learn, average="samples" tính metric cho từng mẫu dựa trên các nhãn của mẫu đó, rồi lấy trung bình qua mẫu. Nó trả lời câu hỏi về chất lượng trung bình ở cấp đối tượng.

Phân biệt:

- micro: mỗi quyết định mẫu-nhãn đóng góp vào tổng.
- macro: mỗi nhãn đóng góp ngang nhau.
- weighted: mỗi nhãn được cân theo support của nhãn đó.
- samples: mỗi mẫu đóng góp ngang nhau sau khi tính metric riêng trên mẫu.

samples thường có ý nghĩa trong multilabel; không phải lựa chọn thay thế cho micro/macro/weighted trong bài toán multiclass single-label thông thường.

## 7. Accuracy, balanced accuracy và các metric liên quan

### 7.1. Accuracy

\[
\operatorname{Accuracy}=
\frac{\text{số dự đoán đúng}}{\text{tổng số mẫu}}.
\]

Accuracy dễ hiểu nhưng có thể gây hiểu lầm khi lớp mất cân bằng. Trong ví dụ, mô hình đạt 86% accuracy, nhưng recall lớp B chỉ khoảng 66,7% và recall lớp C là 80%.

### 7.2. Balanced accuracy

Trong phân loại đa lớp, balanced accuracy thường là trung bình recall theo lớp:

\[
\operatorname{BalancedAccuracy}
=\frac{1}{K}\sum_{k=1}^{K}R_k.
\]

Với cùng tập lớp, nó tương ứng với macro recall. Balanced accuracy giúp nhìn rõ khả năng tìm được từng lớp mà không để lớp phổ biến chi phối theo support.

### 7.3. Specificity và các chỉ số one-vs-rest

Với mỗi lớp:

\[
\operatorname{Specificity}_k=
\frac{TN_k}{TN_k+FP_k}.
\]

Specificity đo khả năng loại đúng các mẫu không thuộc lớp k. Có thể tính macro specificity nếu muốn mỗi lớp có trọng số ngang nhau. Tuy nhiên, trong bài toán nhiều lớp, cần xem cả precision/recall và confusion matrix để hiểu loại lỗi thực tế.

### 7.4. Top-k accuracy

Trong một số ứng dụng, mô hình trả về danh sách k lớp có xác suất cao nhất. Top-k accuracy tính mẫu là đúng nếu nhãn thực tế nằm trong k dự đoán đứng đầu. Chỉ số này hữu ích khi người dùng có thể xem một danh sách gợi ý, nhưng không thay thế precision/recall/F1 nếu hệ thống chỉ phát hành một lớp dự đoán.

## 8. Chọn metric theo mục tiêu nghiệp vụ

### 8.1. Khi bỏ sót lớp hiếm gây hậu quả lớn

Ưu tiên theo dõi recall của lớp đó, macro recall hoặc macro F1. Ví dụ phát hiện lỗi thiết bị nguy hiểm, một lớp lỗi hiếm có thể quan trọng hơn nhiều so với tỷ lệ xuất hiện của nó.

### 8.2. Khi cảnh báo sai gây tốn kém

Theo dõi precision của lớp cảnh báo, cùng số lượng false positive. Một hệ thống cảnh báo quá nhiều có thể khiến người vận hành mất niềm tin.

### 8.3. Khi mọi quyết định có chi phí tương tự

Micro F1 hoặc accuracy có thể là chỉ số tổng thể phù hợp trong single-label multiclass. Tuy nhiên vẫn cần kiểm tra per-class metrics để tránh bỏ sót một nhóm quan trọng.

### 8.4. Khi lớp có tầm quan trọng nghiệp vụ khác nhau

Weighted averaging mặc định dùng support, không dùng mức độ quan trọng nghiệp vụ. Nếu cần trọng số nghiệp vụ, hãy định nghĩa rõ utility/cost hoặc trọng số lớp riêng, nêu cách xây dựng và không gọi đó là weighted-by-support.

Một ma trận chi phí có thể mô tả mức thiệt hại của từng kiểu nhầm lẫn. Khi chi phí khác nhau mạnh, tối ưu expected cost hoặc một metric theo mục tiêu nghiệp vụ có thể phù hợp hơn một F1 trung bình.

### 8.5. Đừng chọn metric sau khi xem test nhiều lần

Metric chính và quy tắc chọn mô hình nên được xác định trên validation. Nếu thử nhiều metric và cấu hình trên test rồi chọn kết quả tốt nhất, test đã trở thành một phần của quá trình tuning.

## 9. Đánh giá đa lớp bằng scikit-learn

### 9.1. Tạo ví dụ từ confusion matrix

Đoạn code tạo dữ liệu nhãn thực tế và nhãn dự đoán sao cho khớp bảng ở phần 1:

```python
import numpy as np
from sklearn.metrics import (
    confusion_matrix,
    classification_report,
    precision_recall_fscore_support,
    accuracy_score,
    balanced_accuracy_score,
)

labels = ["A", "B", "C"]

y_true = np.repeat(labels, [80, 15, 5])
y_pred = np.array(
    ["A"] * 72 + ["B"] * 8
    + ["A"] * 3 + ["B"] * 10 + ["C"] * 2
    + ["B"] * 1 + ["C"] * 4
)

print("Confusion matrix:")
print(confusion_matrix(y_true, y_pred, labels=labels))

print("\nPer-class metrics:")
per_class = precision_recall_fscore_support(
    y_true,
    y_pred,
    labels=labels,
    average=None,
    zero_division=0,
)

for label, precision, recall, f1, support in zip(
    labels, *per_class
):
    print(
        label,
        f"precision={precision:.3f}",
        f"recall={recall:.3f}",
        f"f1={f1:.3f}",
        f"support={support}",
    )

print("\nAggregated metrics:")
for average in ["micro", "macro", "weighted"]:
    precision, recall, f1, _ = precision_recall_fscore_support(
        y_true,
        y_pred,
        labels=labels,
        average=average,
        zero_division=0,
    )
    print(
        average,
        f"precision={precision:.3f}",
        f"recall={recall:.3f}",
        f"f1={f1:.3f}",
    )

print("Accuracy:", accuracy_score(y_true, y_pred))
print("Balanced accuracy:", balanced_accuracy_score(y_true, y_pred))
print(
    classification_report(
        y_true,
        y_pred,
        labels=labels,
        target_names=labels,
        zero_division=0,
    )
)
```

Trong ví dụ, average=None trả metric riêng cho từng lớp. average="micro", "macro" và "weighted" lần lượt thực hiện ba cách tổng hợp đã học. Thứ tự trong labels phải nhất quán với thứ tự target_names nếu dùng báo cáo dạng văn bản.

### 9.2. Vì sao cần chỉ định labels?

Trong một tập test nhỏ, có thể một lớp không xuất hiện trong y_true. Nếu muốn báo cáo cố định cùng danh sách lớp giữa các lần chạy, hãy truyền labels theo danh sách lớp của bài toán.

Nếu lớp không có mẫu thực tế, recall của lớp đó không có mẫu số dương. Nếu mô hình cũng không dự đoán lớp đó, precision cũng không xác định. Tham số zero_division quy định giá trị trả về trong các trường hợp chia cho 0; đặt bằng 0 giúp tránh warning nhưng cần hiểu rằng số 0 là quy ước báo cáo, không phải bằng chứng rằng metric thực sự đo được bằng 0.

Nếu truyền một danh sách labels có chứa lớp zero-support, macro average vẫn tính lớp đó theo giá trị metric đã quy định bởi zero_division. Weighted average dùng support làm trọng số nên lớp có support bằng 0 không đóng góp vào trung bình. Vì vậy, cần nêu rõ danh sách lớp và chính sách zero_division khi so sánh báo cáo.

Không nên loại một lớp khỏi báo cáo chỉ vì lớp đó không xuất hiện trong test nếu lớp đó là một phần của bài toán. Hãy xem lại cách chia dữ liệu, kích thước test và tính đại diện của mẫu.

### 9.3. Classification report

classification_report thường hiển thị:

- Precision, recall, F1 và support theo từng lớp.
- Macro average.
- Weighted average.
- Accuracy cho bài toán multiclass đầy đủ.

Với phân loại multiclass single-label khi báo cáo đủ tất cả lớp, micro average trùng accuracy nên thư viện thường hiển thị dòng accuracy thay vì thêm dòng micro average. Khi chỉ báo cáo một tập con lớp hoặc trong multilabel, micro average có thể được hiển thị riêng.

### 9.4. Lưu ý về average mặc định

precision_recall_fscore_support mặc định dùng average="binary". Với bài toán multiclass, cần chỉ định một kiểu average hoặc average=None; nếu không, scikit-learn sẽ báo lỗi hoặc yêu cầu cấu hình rõ ràng.

Với binary classification, cần xác định positive label (pos_label) trước khi diễn giải precision/recall. Với multiclass, các metric theo lớp được tính theo one-vs-rest.

## 10. Cross-validation và tổng hợp metric

### 10.1. Stratified K-Fold

Với phân loại đa lớp độc lập, StratifiedKFold cố gắng giữ tỷ lệ lớp gần tương đương giữa các fold. Điều này giúp tránh fold thiếu hẳn lớp hiếm khi số mẫu cho phép.

Nếu lớp hiếm chỉ có một vài mẫu, không có cách chia nào bảo đảm mọi fold đều có đại diện đầy đủ. Khi đó cần giảm số fold, thu thập thêm dữ liệu hoặc dùng thiết kế đánh giá phù hợp hơn.

### 10.2. Trung bình metric theo fold và metric trên pooled predictions

Có hai cách tổng hợp kết quả cross-validation:

- Tính metric trên từng fold rồi lấy trung bình các fold.
- Ghép toàn bộ out-of-fold predictions rồi tính metric một lần trên tất cả mẫu.

Hai cách có thể cho kết quả khác nhau. Mean fold macro F1 cho mỗi fold trọng số ngang nhau; pooled macro F1 tính metric từng lớp trên toàn bộ dự đoán out-of-fold. Nếu fold có kích thước hoặc phân phối lớp khác nhau, kết quả không nhất thiết trùng nhau.

Nên nêu rõ cách tổng hợp và giữ cách tính nhất quán khi so sánh mô hình.

### 10.3. Ví dụ cross-validation

```python
import numpy as np
from sklearn.datasets import make_classification
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix

X, y = make_classification(
    n_samples=900,
    n_features=25,
    n_informative=10,
    n_redundant=5,
    n_classes=3,
    n_clusters_per_class=1,
    weights=[0.75, 0.18, 0.07],
    random_state=42,
)

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

model = make_pipeline(
    StandardScaler(),
    LogisticRegression(max_iter=3000),
)

oof_predictions = cross_val_predict(
    model,
    X,
    y,
    cv=cv,
    method="predict",
)

print(confusion_matrix(y, oof_predictions))
print(
    classification_report(
        y,
        oof_predictions,
        labels=[0, 1, 2],
        zero_division=0,
    )
)
```

cross_val_predict tạo dự đoán out-of-fold cho từng mẫu; mỗi dự đoán được tạo bởi mô hình không huấn luyện trên chính mẫu đó. Ví dụ dùng dữ liệu độc lập và StratifiedKFold; với dữ liệu theo nhóm, thời gian hoặc nhiều lần đo của cùng đối tượng, phải dùng chiến lược chia phù hợp để tránh leakage.

## 11. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ báo accuracy | Che giấu lỗi ở lớp hiếm | Báo per-class và macro/weighted |
| Nhầm macro với weighted | Diễn giải sai vai trò của support | Nêu rõ trọng số của từng lớp |
| Nhầm micro F1 với macro F1 | Đánh giá sai hiệu năng lớp hiếm | Tính và báo cả ba khi phù hợp |
| Lấy F1 từ macro precision và macro recall | Không đúng định nghĩa macro F1 | Tính F1 từng lớp rồi mới trung bình |
| Cho rằng weighted F1 luôn bằng accuracy | Bỏ qua khác biệt precision và F1 | Chỉ weighted recall bằng accuracy trong single-label multiclass |
| Dùng micro = accuracy cho multilabel | Nhầm metric tổng hợp với exact-match accuracy | Phân biệt quyết định nhãn và tập nhãn theo mẫu |
| Bỏ lớp không xuất hiện khỏi báo cáo mà không giải thích | Báo cáo không còn cùng phạm vi | Cố định labels và giải thích zero support |
| Không chỉ định average cho multiclass | Lỗi API hoặc metric không đúng mục tiêu | Chọn micro/macro/weighted/None rõ ràng |
| Dùng weighted như trọng số nghiệp vụ | Lớp hiếm nhưng quan trọng bị giảm trọng số | Định nghĩa cost/utility hoặc trọng số nghiệp vụ riêng |
| Dùng KFold không phân tầng với lớp hiếm | Fold có thể thiếu lớp | Cân nhắc StratifiedKFold và đủ số mẫu |
| Chọn metric sau khi xem test nhiều lần | Overfit vào test | Chọn metric trên validation, giữ test cuối |
| Chỉ báo macro F1 | Không thấy loại lỗi nào làm F1 thấp | Kèm precision, recall và confusion matrix |

## 12. Bài tập thực hành và tự đối chiếu

### Bài 1 — Tính metric theo lớp

Cho confusion matrix:

| Thực tế \ Dự đoán | Cat | Dog | Bird |
| --- | ---: | ---: | ---: |
| Cat | 40 | 5 | 5 |
| Dog | 4 | 25 | 1 |
| Bird | 2 | 3 | 15 |

Tính TP, FP, FN, precision, recall và F1 cho từng lớp.

### Bài 2 — Chọn kiểu averaging

Một hệ thống phát hiện ba loại lỗi thiết bị. Loại lỗi nghiêm trọng chỉ chiếm 2% dữ liệu nhưng nếu bỏ sót sẽ gây dừng dây chuyền.

1. Vì sao micro F1 có thể chưa đủ?
2. Nên theo dõi metric nào cho lớp lỗi nghiêm trọng?
3. Macro F1 có ích gì và có hạn chế nào?

### Bài 3 — Kiểm tra tính chất micro

Trong một tập single-label multiclass có 500 mẫu, mô hình dự đoán đúng 425 mẫu.

Tính accuracy, micro precision, micro recall và micro F1. Giải thích vì sao các giá trị bằng nhau.

### Bài 4 — Weighted recall

Một bài toán có hai lớp:

- Lớp A: support 90, recall 0,9.
- Lớp B: support 10, recall 0,5.

Tính weighted recall và macro recall. Nêu metric nào phản ánh tốt hơn chất lượng trung bình của hai lớp khi coi trọng ngang nhau.

### Bài 5 — Lớp không xuất hiện trong test

Một lớp có trong danh sách nhãn của sản phẩm nhưng không xuất hiện trong test fold. Báo cáo precision/recall của lớp này thế nào? Vì sao không nên âm thầm loại lớp khỏi macro average?

### Bài 6 — Multiclass hay multilabel?

Một ảnh có thể đồng thời mang các nhãn “xe”, “người” và “đường”. Hệ thống dự đoán một tập nhãn cho mỗi ảnh.

1. Đây là multiclass single-label hay multilabel?
2. Micro, macro, weighted và samples average khác nhau thế nào?
3. Vì sao micro F1 không bằng exact-match accuracy?

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** Support lần lượt là 50, 30 và 20. Cat: TP=40, FP=6, FN=10; precision=40/46≈0,870, recall=40/50=0,800, F1≈0,833. Dog: TP=25, FP=8, FN=5; precision=25/33≈0,758, recall=25/30≈0,833, F1≈0,794. Bird: TP=15, FP=6, FN=5; precision=15/21≈0,714, recall=15/20=0,750, F1≈0,732.

**Bài 2.** Micro F1 bị chi phối bởi số lượng quyết định của các lớp phổ biến. Cần theo dõi recall, precision và F1 riêng của lớp lỗi nghiêm trọng, cùng false negative tuyệt đối. Macro F1 cho lớp nghiêm trọng trọng số ngang lớp khác nhưng có thể biến động nếu số mẫu ít.

**Bài 3.** Accuracy=425/500=0,85. Trong single-label multiclass, micro precision=recall=F1=0,85 vì mỗi lỗi tạo một FP và một FN, còn mỗi dự đoán đúng tạo một TP.

**Bài 4.** Weighted recall=(90×0,9+10×0,5)/100=0,86. Macro recall=(0,9+0,5)/2=0,70. Macro recall coi hai lớp ngang nhau; weighted recall phản ánh cơ cấu support và bằng accuracy trong single-label multiclass.

**Bài 5.** Nếu lớp không có mẫu thực tế, recall không xác định; nếu cũng không có dự đoán dương thì precision cũng không xác định. Có thể dùng zero_division theo quy ước báo cáo nhưng phải nêu rõ zero support. Giữ danh sách lớp cố định giúp các fold/mô hình có phạm vi so sánh nhất quán; cần xem lại thiết kế chia dữ liệu nếu lớp đó quan trọng.

**Bài 6.** Đây là multilabel vì một ảnh có thể có nhiều nhãn cùng lúc. Micro cộng TP/FP/FN qua mọi cặp ảnh-nhãn; macro trung bình metric từng nhãn; weighted cân theo support của nhãn; samples tính metric từng ảnh rồi lấy trung bình. Micro F1 không bằng exact-match accuracy vì một ảnh có thể dự đoán đúng một phần nhãn nhưng sai phần còn lại.

</details>

## Tổng kết

- Trong phân loại đa lớp, hãy bắt đầu từ confusion matrix và tính precision, recall, F1 theo từng lớp.
- Micro cộng TP/FP/FN trên mọi lớp rồi tính metric; với single-label multiclass, micro precision/recall/F1 bằng accuracy.
- Macro lấy trung bình đều metric theo lớp, giúp nhìn rõ lớp hiếm nhưng có thể biến động khi support nhỏ.
- Weighted lấy trung bình theo support; weighted recall bằng accuracy trong single-label multiclass, còn weighted precision/F1 nói chung không bằng accuracy.
- Macro F1 là trung bình F1 từng lớp, không phải F1 tính từ macro precision và macro recall.
- Multilabel có thể dùng micro, macro, weighted và samples; micro F1 không đồng nghĩa exact-match accuracy.
- Luôn xem per-class metrics, confusion matrix và mục tiêu nghiệp vụ trước khi chọn một metric tổng hợp.
- Cố định danh sách lớp, xử lý zero division minh bạch và dùng validation phù hợp khi chọn mô hình.

Micro, macro và weighted averaging không phải ba cách tính thay thế có thể hoán đổi tùy ý. Chúng phản ánh ba cách nhìn khác nhau về hiệu năng: tổng số quyết định, mức trung bình giữa các lớp và mức trung bình theo cơ cấu mẫu. Một báo cáo đa lớp tốt cần chọn cách tổng hợp phù hợp, đồng thời giữ metric theo từng lớp để không che khuất những lỗi quan trọng.
