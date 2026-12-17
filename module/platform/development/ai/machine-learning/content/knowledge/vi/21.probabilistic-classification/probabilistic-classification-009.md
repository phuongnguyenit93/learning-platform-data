# Đánh giá khi giả định phân phối hoặc độc lập không phù hợp

Mô hình phân loại xác suất thường dựa trên những giả định về cách dữ liệu được sinh ra. Chẳng hạn, Gaussian Naive Bayes giả định mỗi đặc trưng có phân phối Gaussian trong từng lớp và các đặc trưng độc lập có điều kiện khi đã biết nhãn. Trong dữ liệu thực tế, hai giả định này thường chỉ đúng gần đúng: số phiên học có thể lệch phải, số ngày hoạt động bị chặn trong một khoảng, còn số phiên và số ngày hoạt động thường tương quan với nhau.

Khi giả định không phù hợp, mô hình vẫn có thể phân loại đúng nhiều trường hợp. Tuy nhiên, xác suất dự đoán có thể quá tự tin, thứ hạng rủi ro có thể sai ở một số vùng dữ liệu, hoặc hiệu năng có thể giảm trên nhóm và giai đoạn mới. Vì vậy, ta cần đánh giá riêng **khả năng dự đoán**, **chất lượng xác suất**, **mức độ phù hợp của giả định** và **độ bền khi dữ liệu thay đổi**.

Trong module **AI_MACHINE_LEARNING**, bài học này giúp chuyển dữ liệu thành mô hình xác suất có thể kiểm chứng. Ta sẽ phân biệt sai giả định phân phối với vi phạm độc lập, kiểm tra cách dữ liệu thực tế lệch khỏi giả định, thiết kế đánh giá ngoài mẫu và lựa chọn mô hình thay thế khi cần.

Sau bài học, bạn có thể:

- Nhận diện giả định phân phối và độc lập trong Naive Bayes, GaussianNB, LDA và QDA.
- Phân biệt độc lập có điều kiện giữa đặc trưng với giả định các quan sát độc lập và cùng phân phối.
- Giải thích vì sao tương quan giữa các đặc trưng có thể khiến Naive Bayes đếm trùng bằng chứng.
- Dùng biểu đồ phân phối, tương quan theo lớp, residual và kiểm tra theo nhóm để tìm dấu hiệu misspecification.
- Đánh giá bằng log loss, Brier score, calibration, ROC-AUC và average precision.
- Chọn cách chia tập theo thời gian hoặc nhóm để phản ánh đúng môi trường triển khai.
- So sánh mô hình xác suất với baseline phân biệt, mô hình có cấu trúc phụ thuộc và các phương án hiệu chỉnh xác suất.

## 1. Các giả định có thể không phù hợp

Một mô hình xác suất không chỉ học từ bảng feature và nhãn; nó còn mã hóa một cách nhìn về cơ chế tạo dữ liệu. Khi cơ chế thật khác với giả định, mô hình bị **misspecified** (đặc tả sai). Có nhiều loại giả định khác nhau và không nên gộp chúng thành một khái niệm chung.

### 1.1. Giả định về phân phối có điều kiện theo lớp

Định lý Bayes cho phân loại:

\[
P(y\mid\mathbf{x})
=\frac{P(\mathbf{x}\mid y)P(y)}{P(\mathbf{x})}.
\]

Một bộ phân loại sinh (generative classifier) mô hình hóa prior \(P(y)\) và likelihood \(P(\mathbf{x}\mid y)\), rồi suy ra posterior \(P(y\mid\mathbf{x})\).

Tùy thuật toán, likelihood có thể được giả định theo những dạng khác nhau:

| Mô hình | Giả định chính | Dấu hiệu có thể không phù hợp |
| --- | --- | --- |
| Gaussian Naive Bayes | Mỗi feature số có phân phối Gaussian trong từng lớp; các feature độc lập có điều kiện theo lớp | Phân phối lệch, nhiều đỉnh, nhiều giá trị 0 hoặc feature tương quan |
| Multinomial Naive Bayes | Feature là số đếm không âm, likelihood theo phân phối đa thức | Đầu vào là giá trị liên tục hoặc số âm; cơ chế đếm không phù hợp |
| Bernoulli Naive Bayes | Feature là biến nhị phân và độc lập có điều kiện theo lớp | Feature liên tục hoặc các sự kiện nhị phân phụ thuộc nhau |
| LDA | Vector feature trong từng lớp có phân phối Gaussian đa biến và các lớp dùng chung ma trận hiệp phương sai | Quan hệ không Gaussian hoặc covariance khác nhau giữa các lớp |
| QDA | Vector feature trong từng lớp có phân phối Gaussian đa biến, mỗi lớp có covariance riêng | Phân phối nhiều đỉnh, đuôi nặng hoặc quá ít mẫu để ước lượng covariance ổn định |

Không phải mọi bộ phân loại xác suất đều cần feature Gaussian. Ví dụ MultinomialNB phù hợp với số đếm từ trong văn bản theo giả định của nó; không nên kiểm tra Gaussianity cho mô hình này rồi kết luận mô hình sai.

### 1.2. Độc lập có điều kiện trong Naive Bayes

Naive Bayes giả định các feature độc lập khi đã biết lớp:

\[
P(\mathbf{x}\mid y)
=\prod_{j=1}^{p}P(x_j\mid y).
\]

Từ đó:

\[
P(y\mid\mathbf{x})
\propto P(y)\prod_{j=1}^{p}P(x_j\mid y).
\]

Giả định này làm việc ước lượng đơn giản hơn vì không phải mô hình hóa toàn bộ tương tác giữa các feature. Nhưng dữ liệu thật thường có phụ thuộc có điều kiện.

Ví dụ trong hệ thống học tập:

- **sessions_7d:** số phiên học trong 7 ngày.
- **active_days_28d:** số ngày có hoạt động trong 28 ngày.
- **content_minutes_7d:** tổng thời gian xem nội dung trong 7 ngày.

Một học viên hoạt động thường xuyên có thể có cả số phiên, số ngày hoạt động và thời gian xem nội dung cao. Khi biết nhãn hoàn thành hay không, những biến này vẫn có thể liên hệ với nhau. Nếu Naive Bayes coi chúng là ba bằng chứng độc lập, nó có thể cộng dồn cùng một tín hiệu nhiều lần.

### 1.3. Độc lập giữa các quan sát là giả định khác

Độc lập giữa feature có điều kiện theo lớp không giống với độc lập giữa các hàng dữ liệu.

Ví dụ, một học viên có thể xuất hiện trong dữ liệu dưới dạng nhiều snapshot theo tuần. Các snapshot của cùng người học thường tương quan với nhau. Nếu chia ngẫu nhiên theo hàng, snapshot của một học viên có thể xuất hiện cả trong train lẫn test. Kết quả đánh giá khi đó không phản ánh khả năng dự đoán cho một học viên mới hoặc một giai đoạn tương lai.

Cần phân biệt:

- **Conditional feature independence:** \(X_j\) độc lập với \(X_k\) khi đã biết \(Y\).
- **Independent observations:** các đơn vị quan sát độc lập với nhau theo thiết kế lấy mẫu.
- **Identically distributed observations:** các quan sát được lấy từ cùng một phân phối mục tiêu.

Một bộ dữ liệu có thể vi phạm một giả định nhưng không vi phạm hai giả định còn lại.

### 1.4. Phân phối train và serving có thể thay đổi

Ngay cả khi likelihood được mô hình hóa hợp lý trên train, môi trường mới có thể khác:

- **Covariate shift:** \(P_{\mathrm{train}}(\mathbf{x})\ne P_{\mathrm{serve}}(\mathbf{x})\), trong khi \(P(y\mid\mathbf{x})\) được giả định ổn định.
- **Prior/label shift:** \(P_{\mathrm{train}}(y)\ne P_{\mathrm{serve}}(y)\), còn \(P(\mathbf{x}\mid y)\) được giả định ổn định.
- **Concept drift:** \(P(y\mid\mathbf{x})\) thay đổi theo thời gian.

Đây là vấn đề khác với việc phân phối Gaussian hay giả định độc lập có phù hợp hay không. Cần kiểm tra cả chất lượng dữ liệu và quan hệ giữa feature với nhãn.

## 2. Điều gì xảy ra khi giả định sai?

### 2.1. Xác suất có thể quá tự tin

Với Naive Bayes, posterior odds cho hai lớp có thể viết thành tích của các likelihood ratio:

\[
\frac{P(y=1\mid\mathbf{x})}{P(y=0\mid\mathbf{x})}
=
\frac{P(y=1)}{P(y=0)}
\prod_{j=1}^{p}
\frac{P(x_j\mid y=1)}{P(x_j\mid y=0)}.
\]

Lấy log:

\[
\log\frac{P(y=1\mid\mathbf{x})}{P(y=0\mid\mathbf{x})}
=
\log\frac{P(y=1)}{P(y=0)}
+
\sum_{j=1}^{p}
\log\frac{P(x_j\mid y=1)}{P(x_j\mid y=0)}.
\]

Mỗi feature đóng góp một phần bằng chứng. Nếu nhiều feature tương quan mạnh nhưng bị coi là độc lập, mô hình có thể cộng lặp lại cùng thông tin và đẩy posterior quá xa về 0 hoặc 1.

Hậu quả có thể là:

- Nhãn dự đoán vẫn đúng nhưng xác suất sai lệch.
- Log loss tăng vì dự đoán tự tin nhưng sai bị phạt mạnh.
- Ngưỡng quyết định tạo quá nhiều cảnh báo hoặc bỏ sót.
- Một mô hình có ROC-AUC khá nhưng calibration kém.

### 2.2. Ranh giới quyết định cũng có thể sai

Sai giả định không chỉ ảnh hưởng xác suất. Nếu likelihood được mô hình hóa sai, hình dạng ranh giới suy ra từ Bayes rule có thể không phù hợp với dữ liệu.

Ví dụ, GaussianNB giả định từng feature Gaussian độc lập theo lớp. Nếu hai feature tương quan, mô hình ước lượng likelihood bằng tích hai phân phối biên và bỏ qua covariance. Ranh giới có thể khác đáng kể so với bộ phân loại dùng covariance chung hoặc mô hình trực tiếp \(P(y\mid\mathbf{x})\).

### 2.3. Nhưng giả định sai không đồng nghĩa mô hình vô dụng

Naive Bayes đôi khi vẫn phân loại tốt dù conditional independence không đúng. Nếu thứ hạng posterior đủ tốt hoặc các sai lệch bù trừ nhau, accuracy/ROC-AUC có thể cạnh tranh với mô hình phức tạp hơn.

Điều ngược lại cũng đúng: phân phối feature trông gần Gaussian không bảo đảm xác suất dự đoán tốt. Ta không nên quyết định chỉ bằng việc kiểm tra một giả định thống kê hoặc một metric duy nhất.

Hãy đánh giá hai câu hỏi riêng:

1. Mô hình dự đoán nhãn và xếp hạng rủi ro có tốt trên dữ liệu ngoài mẫu không?
2. Xác suất mà mô hình đưa ra có đáng tin cho quyết định và tính toán chi phí không?

## 3. Kiểm tra giả định phân phối

Kiểm tra phân phối cần làm **theo từng lớp**, vì mô hình giả định về \(P(\mathbf{x}\mid y)\), không chỉ về phân phối feature tổng thể.

### 3.1. Xem hình dạng phân phối theo lớp

Với feature số, dùng histogram, density plot, ECDF hoặc boxplot để tìm:

- Độ lệch (skewness).
- Đuôi nặng và outlier.
- Nhiều đỉnh (multimodality).
- Giá trị bị chặn hoặc bị kiểm duyệt.
- Nhiều giá trị 0 hoặc một điểm khối lượng lớn.
- Phương sai khác nhau giữa các lớp.

Ví dụ, số phiên học là biến đếm không âm, thường có nhiều giá trị nhỏ và một số học viên có giá trị rất lớn. Giả định Gaussian có thể tạo mật độ ở vùng âm dù feature thực tế không âm. Điều này là một dấu hiệu để xem xét Poisson/count model hoặc biến đổi feature, nhưng không đủ để kết luận GaussianNB chắc chắn dự đoán kém.

### 3.2. Q–Q plot và kiểm định thống kê

Q–Q plot so sánh quantile quan sát với quantile lý thuyết. Nếu điểm lệch có hệ thống khỏi đường tham chiếu, phân phối có thể không phù hợp với giả định.

Có thể dùng kiểm định Shapiro–Wilk, Anderson–Darling hoặc các kiểm định phù hợp khác, nhưng cần thận trọng:

- Với mẫu rất lớn, sai lệch nhỏ và không quan trọng về dự đoán cũng có thể cho p-value rất nhỏ.
- Với mẫu nhỏ, kiểm định có thể thiếu sức mạnh để phát hiện sai lệch.
- Kiểm định từng feature riêng không kiểm tra toàn bộ phân phối đa biến.
- Việc bác bỏ Gaussianity không tự động cho biết mô hình phân loại nào sẽ tốt hơn.

Hãy kết hợp đồ thị, mức độ sai lệch, kiến thức miền và hiệu năng ngoài mẫu.

### 3.3. Kiểm tra phương sai và covariance

GaussianNB ước lượng phương sai riêng cho từng feature và lớp, nhưng bỏ qua covariance giữa các feature. LDA giả định covariance chung giữa các lớp; QDA cho phép covariance khác nhau theo lớp.

Có thể so sánh ma trận tương quan/covariance theo lớp, kiểm tra eigenvalue hoặc điều kiện số của ma trận covariance. Nếu số feature lớn so với số quan sát trong lớp, covariance ước lượng có thể không ổn định. Regularization hoặc shrinkage có thể cần thiết khi dùng LDA/QDA.

### 3.4. Ví dụ code để khám phá phân phối theo lớp

```python
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

# X_train là DataFrame feature; y_train là nhãn 0/1.
diagnostic_data = X_train.copy()
diagnostic_data["target"] = y_train

feature = "sessions_7d"

sns.histplot(
    data=diagnostic_data,
    x=feature,
    hue="target",
    stat="density",
    common_norm=False,
    element="step",
    fill=False,
)
plt.title(f"Phân phối {feature} theo lớp")
plt.tight_layout()
plt.show()

print(
    diagnostic_data.groupby("target")[feature]
    .agg(["count", "mean", "std", "median", "min", "max", "skew"])
)
```

Biểu đồ cần được đọc cùng thang đo và số lượng mẫu của từng lớp. Nếu dùng seaborn trong môi trường không có thư viện này, có thể thay bằng matplotlib histogram riêng cho từng lớp.

## 4. Kiểm tra giả định độc lập có điều kiện

### 4.1. Tương quan theo lớp là bước khám phá đầu tiên

Tương quan giữa hai feature trên toàn bộ dữ liệu có thể xuất phát từ việc cả hai cùng liên hệ với nhãn. Vì thế, nên xem tương quan **trong từng lớp**:

```python
for class_value in sorted(y_train.unique()):
    class_features = X_train.loc[y_train == class_value]
    print(f"Conditional correlations for class={class_value}")
    print(class_features.corr().round(2))
```

Nếu sessions_7d và active_days_28d vẫn tương quan mạnh trong từng lớp, đó là dấu hiệu conditional independence có thể không hợp lý.

Tuy nhiên, tương quan Pearson bằng 0 không chứng minh độc lập. Quan hệ phi tuyến có thể tồn tại dù Pearson correlation thấp; ngược lại, tương quan khác 0 cho thấy không độc lập trong trường hợp phân phối có moment hữu hạn, nhưng chưa cho biết vi phạm đó ảnh hưởng dự đoán đến mức nào.

### 4.2. Các cách kiểm tra phụ thuộc sâu hơn

Tùy dữ liệu, có thể xem xét:

- Scatter plot hoặc joint plot theo từng lớp để tìm cấu trúc phi tuyến.
- Spearman correlation cho quan hệ đơn điệu.
- Mutual information để phát hiện một số dạng phụ thuộc phi tuyến.
- Conditional mutual information khi cần kiểm tra phụ thuộc sau khi xét thêm biến khác.
- Residual analysis: tìm cấu trúc còn lại trong sai số sau khi mô hình đã dự đoán.
- Ablation: bỏ một feature trong nhóm tương quan rồi đo thay đổi hiệu năng và calibration.
- Kiểm tra theo nhóm feature hoặc feature family thay vì chỉ từng cột riêng lẻ.

Không có một phép kiểm định đơn giản duy nhất chứng minh mọi feature độc lập có điều kiện. Mục tiêu thực tế là tìm cấu trúc phụ thuộc có ý nghĩa và xác định nó có làm hại dự đoán hoặc xác suất hay không.

### 4.3. Ví dụ đếm trùng bằng chứng

Giả sử một học viên có nhiều phiên học trong tuần. sessions_7d tăng thường đi cùng active_days_28d. Nếu cả hai đều có likelihood ratio lớn cho lớp hoàn thành, Naive Bayes cộng hai log-likelihood ratio như hai bằng chứng độc lập.

Nếu hai feature gần như đo cùng một hành vi, mô hình có thể phóng đại độ tin cậy. Một cách kiểm tra là so sánh:

1. GaussianNB với cả hai feature.
2. GaussianNB bỏ một feature trong cặp.
3. Logistic Regression hoặc mô hình có covariance.
4. Hiệu năng và calibration trên cùng validation/test.

Nếu bỏ một feature làm calibration tốt hơn nhưng ROC-AUC gần như không đổi, có thể mô hình đang đếm lặp bằng chứng và tạo xác suất quá cực đoan. Đây là một chẩn đoán thực nghiệm, không phải bằng chứng nhân quả.

## 5. Đánh giá giả định về dữ liệu lấy mẫu

### 5.1. Chọn đơn vị quan sát đúng

Nếu một người học có nhiều hàng theo tuần, các hàng không độc lập. Ta cần quyết định mục tiêu là:

- Dự đoán tuần tiếp theo cho người học đã từng xuất hiện.
- Dự đoán cho người học hoàn toàn mới.
- Dự đoán cho một cohort hoặc giai đoạn tương lai.

Ba mục tiêu này cần cách chia dữ liệu khác nhau. Ví dụ:

| Mục tiêu | Chiến lược chia phù hợp |
| --- | --- |
| Dự đoán cho người học mới | Group split theo student_id |
| Dự đoán thời gian tương lai | Time-based split |
| Dự đoán cho nhóm mới ở giai đoạn sau | Có thể cần kết hợp group và time split |
| Mẫu độc lập từ cùng quy trình | Stratified random split có thể phù hợp |

Không dùng random row split chỉ vì nó dễ triển khai. Nếu cùng entity xuất hiện ở train và test, metric có thể phản ánh khả năng nhận ra entity quen thuộc hơn là khả năng khái quát hóa.

### 5.2. Kiểm tra phân phối giữa train và serving

Có thể so sánh phân phối feature giữa các giai đoạn bằng histogram/ECDF, standardized mean difference, PSI hoặc các kiểm định hai mẫu. Với nhãn đến trễ, đánh giá cả prior lớp và \(P(\mathbf{x}\mid y)\) khi đã có nhãn trưởng thành.

Một số lưu ý:

- PSI hoặc p-value chỉ là tín hiệu cảnh báo, không tự xác định mô hình đã hỏng.
- Chênh lệch phân phối có thể do mùa vụ hoặc thay đổi thành phần người dùng.
- Covariate shift không nhất thiết làm \(P(y\mid x)\) sai, nhưng có thể làm đánh giá train không đại diện.
- Nếu \(P(y\mid x)\) đổi, chỉ hiệu chỉnh prior có thể không đủ.

## 6. Đánh giá mô hình khi giả định không phù hợp

### 6.1. Chia dữ liệu để mô phỏng môi trường sử dụng

Một quy trình cơ bản:

1. Xác định đơn vị dự đoán, thời điểm tạo feature và thời hạn nhãn.
2. Chọn split theo thời gian/nhóm phù hợp với triển khai.
3. Fit imputer, scaler, encoder và feature selection bên trong pipeline/fold train.
4. Dùng cùng các split để so sánh các mô hình.
5. Chọn siêu tham số trên train/CV hoặc validation.
6. Giữ test cuối độc lập để đánh giá một lần sau khi đã chốt quy trình.

Nếu dữ liệu có snapshot theo học viên, cần tránh để cùng học viên xuất hiện ở hai tập khi mục tiêu là người học mới. Nếu dự báo tương lai, validation/test phải nằm sau giai đoạn train theo thời gian.

### 6.2. Dùng metric đúng với câu hỏi

| Metric | Đánh giá điều gì? | Cách đọc |
| --- | --- | --- |
| Log loss | Chất lượng xác suất theo proper scoring rule | Thấp hơn tốt hơn; phạt mạnh xác suất tự tin nhưng sai |
| Brier score | Sai số bình phương giữa xác suất và nhãn | Thấp hơn tốt hơn; kết hợp calibration/reliability, resolution và uncertainty |
| Calibration curve | Mức khớp giữa xác suất dự đoán và tần suất thực tế | Điểm gần đường chéo hơn là tốt hơn |
| ROC-AUC | Khả năng xếp hạng dương cao hơn âm | Không đánh giá trực tiếp calibration |
| Average precision | Chất lượng precision–recall khi thay đổi ngưỡng | Hữu ích khi lớp dương hiếm; đọc cùng prevalence |
| Precision/Recall/F1 | Chất lượng quyết định tại ngưỡng cụ thể | Phụ thuộc threshold và chi phí nghiệp vụ |
| Accuracy | Tỷ lệ dự đoán đúng tại ngưỡng hiện hành | Có thể gây hiểu lầm khi lớp mất cân bằng |

Log loss và Brier score là proper scoring rules: về kỳ vọng, chúng khuyến khích dự đoán phân phối xác suất trung thực với xác suất thật. ROC-AUC đo xếp hạng; một mô hình có ROC-AUC cao vẫn có thể đưa ra xác suất rất kém calibration.

Expected Calibration Error (ECE) có thể dùng như chỉ số mô tả, nhưng phụ thuộc cách chia bin và số mẫu trong từng bin. Không nên dùng ECE đơn độc làm bằng chứng kết luận.

### 6.3. Reliability diagram và calibration slope

Reliability diagram chia dự đoán thành các nhóm xác suất rồi so sánh xác suất trung bình với tỷ lệ lớp dương thực tế. Một mô hình calibrated tốt có các điểm gần đường \(y=x\).

Có thể đánh giá calibration intercept và slope bằng hồi quy logistic, dùng nhãn thật làm biến phụ thuộc và logit xác suất dự đoán làm biến giải thích:

\[
\operatorname{logit}P(Y=1\mid\hat p)
=a+b\,\operatorname{logit}(\hat p).
\]

Lý tưởng \(a=0\), \(b=1\). Intercept khác 0 có thể gợi ý lệch mức nền; slope nhỏ hơn 1 thường gợi ý xác suất quá cực đoan, slope lớn hơn 1 thường gợi ý xác suất chưa đủ cực đoan. Cần ước lượng trên dữ liệu đánh giá đại diện, với xử lý xác suất 0/1 và bất định phù hợp.

### 6.4. Chọn ngưỡng sau khi đánh giá xác suất

Ngưỡng 0,5 không phải lựa chọn bắt buộc. Nếu bỏ sót lớp dương có chi phí cao, có thể chọn threshold thấp hơn; nếu can thiệp tốn kém, có thể cần precision cao hơn.

Chọn threshold trên validation theo một tiêu chí đã xác định trước, chẳng hạn:

- Recall tối thiểu.
- Precision tối thiểu.
- F1 hoặc F-beta.
- Tổng chi phí kỳ vọng của false positive và false negative.
- Số lượng trường hợp mà đội vận hành có thể xử lý.

Không chọn threshold bằng test cuối. Nếu xác suất chưa calibrated, điều chỉnh threshold có thể cải thiện một metric quyết định cụ thể nhưng không sửa được chất lượng xác suất nói chung.

## 7. Hiệu chỉnh xác suất và mô hình thay thế

### 7.1. Calibration không thay thế việc sửa mô hình

Có thể dùng:

- **Platt/sigmoid calibration:** học một phép biến đổi sigmoid trên điểm số dự đoán.
- **Isotonic regression:** học ánh xạ đơn điệu linh hoạt hơn, cần đủ dữ liệu calibration.
- **Temperature scaling:** thường dùng để điều chỉnh độ tự tin của mô hình có logits, đặc biệt trong phân loại nhiều lớp.

Calibration có thể cải thiện xác suất nếu thứ hạng tương đối đã đủ tốt. Nó không tự sửa feature leakage, data drift, split sai hoặc ranh giới quyết định kém. Nếu cấu trúc dữ liệu thay đổi theo thời gian, bộ hiệu chỉnh cũng cần được kiểm tra lại trên dữ liệu mới có nhãn.

### 7.2. Chọn likelihood phù hợp với loại feature

Nếu vấn đề nằm ở phân phối feature, có thể chọn mô hình phù hợp hơn:

| Dữ liệu | Mô hình/biến đổi có thể thử | Điều cần kiểm tra |
| --- | --- | --- |
| Số đếm không âm | Poisson/negative binomial feature model; MultinomialNB nếu là vector đếm phù hợp | Overdispersion, nhiều số 0, tổng số đếm |
| Feature nhị phân | BernoulliNB | Cách tạo cờ và phụ thuộc giữa cờ |
| Feature liên tục lệch phải | Log transform hoặc likelihood khác | Zero values, đơn vị, ảnh hưởng outlier |
| Feature nhiều đỉnh | Mixture model hoặc mô hình phi tham số phù hợp | Đủ mẫu và độ ổn định |
| Feature liên tục tương quan | LDA/QDA hoặc mô hình có covariance | Ước lượng covariance và số mẫu |
| Quan hệ phức tạp | Logistic Regression với tương tác/spline, tree-based model | Validation, calibration, overfit |

Không áp dụng biến đổi chỉ để làm histogram “đẹp”. Biến đổi phải hợp lý với ý nghĩa feature, được fit đúng trong train và cải thiện hiệu năng ngoài mẫu.

### 7.3. Mô hình hóa phụ thuộc giữa feature

Nếu conditional independence là vấn đề chính, có thể cân nhắc:

- Gaussian discriminant model dùng covariance chung (LDA) hoặc riêng theo lớp (QDA).
- Tree-Augmented Naive Bayes (TAN), cho phép một số phụ thuộc có cấu trúc giữa feature.
- Bayesian network với cấu trúc phụ thuộc được xác định hoặc học từ dữ liệu.
- Logistic Regression với tương tác hoặc spline để mô hình hóa trực tiếp \(P(y\mid x)\).
- Mô hình cây/ensemble nếu quan hệ phi tuyến và tương tác phức tạp.

Mô hình nhiều tham số hơn cần nhiều dữ liệu hơn và có nguy cơ overfit. Hãy so sánh trên cùng folds, theo dõi hiệu năng theo nhóm và kiểm tra calibration.

### 7.4. Khi nào vẫn nên giữ Naive Bayes?

Naive Bayes có thể là lựa chọn tốt khi:

- Dữ liệu ít nhưng feature có tín hiệu rõ.
- Bài toán có số chiều lớn và sparse, ví dụ bag-of-words với MultinomialNB.
- Cần baseline nhanh, fit đơn giản.
- Ranking hoặc quyết định phân loại hoạt động tốt dù xác suất chưa hoàn hảo.
- Mô hình phức tạp hơn không cải thiện đáng kể trên dữ liệu ngoài mẫu.

Nếu xác suất được dùng để định giá rủi ro hoặc phân bổ nguồn lực, calibration cần được kiểm tra riêng. Không nên loại bỏ một baseline đơn giản chỉ vì giả định lý thuyết không hoàn hảo; cũng không nên tin vào xác suất của nó mà chưa đo.

## 8. Thực hành: so sánh GaussianNB với Logistic Regression khi feature tương quan

Ta tạo dữ liệu giả lập có phân phối Gaussian đa biến trong từng lớp, cùng covariance giữa hai lớp nhưng các feature tương quan mạnh. Đây là tình huống GaussianNB có thể mô hình hóa phân phối biên nhưng vi phạm giả định độc lập có điều kiện. Với covariance chung, posterior Bayes có log-odds tuyến tính, nên Logistic Regression là đối chứng hợp lý.

Dữ liệu dưới đây được tạo để minh họa cơ chế thống kê; tên feature chỉ là tín hiệu số đã chuẩn hóa, không phải số phiên hay tỷ lệ nghiệp vụ thực.

### 8.1. Tạo dữ liệu và chia tập

```python
import numpy as np
import pandas as pd

from sklearn.model_selection import train_test_split

rng = np.random.default_rng(42)
n_samples = 4000

y = rng.binomial(1, 0.30, size=n_samples)

correlation = np.array([
    [1.00, 0.85, 0.20, 0.10],
    [0.85, 1.00, 0.15, 0.05],
    [0.20, 0.15, 1.00, 0.30],
    [0.10, 0.05, 0.30, 1.00],
])

class_means = {
    0: np.array([0.0, 0.0, 0.0, 0.0]),
    1: np.array([0.8, 0.9, -0.7, 0.6]),
}

X_array = np.empty((n_samples, 4))

for class_value in (0, 1):
    mask = y == class_value
    X_array[mask] = rng.multivariate_normal(
        mean=class_means[class_value],
        cov=correlation,
        size=int(mask.sum()),
    )

feature_names = [
    "activity_signal",
    "engagement_signal",
    "recency_signal",
    "completion_signal",
]
X = pd.DataFrame(X_array, columns=feature_names)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.25,
    stratify=y,
    random_state=42,
)
```

Vì dữ liệu được sinh độc lập theo từng hàng trong ví dụ này, stratified random split phù hợp. Với dữ liệu thực có nhiều snapshot của cùng người học hoặc có thời gian, hãy thay bằng group/time split.

### 8.2. Xem tương quan có điều kiện theo lớp

```python
for class_value in (0, 1):
    print(f"Correlation matrix for class={class_value}")
    print(
        X_train.loc[y_train == class_value]
        .corr()
        .round(2)
    )
```

Ta kỳ vọng hai feature đầu vẫn có tương quan mạnh trong từng lớp, bởi covariance được đặt có tương quan 0,85. Đây là dấu hiệu giả định độc lập có điều kiện của GaussianNB không phù hợp với dữ liệu sinh ra.

### 8.3. Tạo pipeline và tìm siêu tham số bằng cùng folds

```python
from sklearn.naive_bayes import GaussianNB
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import GridSearchCV, StratifiedKFold

gaussian_nb_pipeline = Pipeline(steps=[
    ("scaler", StandardScaler()),
    ("classifier", GaussianNB()),
])

logistic_pipeline = Pipeline(steps=[
    ("scaler", StandardScaler()),
    ("classifier", LogisticRegression(
        penalty="l2",
        solver="lbfgs",
        max_iter=2000,
        random_state=42,
    )),
])

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)
same_folds = list(cv.split(X_train, y_train))

nb_search = GridSearchCV(
    estimator=gaussian_nb_pipeline,
    param_grid={
        "classifier__var_smoothing": [1e-11, 1e-9, 1e-7, 1e-5],
    },
    scoring="neg_log_loss",
    cv=same_folds,
    n_jobs=-1,
    refit=True,
)

logistic_search = GridSearchCV(
    estimator=logistic_pipeline,
    param_grid={
        "classifier__C": [0.01, 0.1, 1.0, 10.0, 100.0],
    },
    scoring="neg_log_loss",
    cv=same_folds,
    n_jobs=-1,
    refit=True,
)

nb_search.fit(X_train, y_train)
logistic_search.fit(X_train, y_train)

best_nb = nb_search.best_estimator_
best_logistic = logistic_search.best_estimator_

print("GaussianNB best params:", nb_search.best_params_)
print("GaussianNB CV log loss:", -nb_search.best_score_)
print("Logistic best params:", logistic_search.best_params_)
print("Logistic best CV log loss:", -logistic_search.best_score_)
```

Hai mô hình dùng cùng feature columns, cùng scaling và cùng danh sách folds. Tham số var_smoothing của GaussianNB và C của Logistic Regression được tìm riêng trong train. Điểm CV sau khi tìm siêu tham số có thể hơi lạc quan do lựa chọn mô hình; test độc lập sẽ dùng để đánh giá cuối.

### 8.4. Đánh giá xác suất trên test

```python
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    log_loss,
    roc_auc_score,
)

nb_probability = best_nb.predict_proba(X_test)[:, 1]
logistic_probability = best_logistic.predict_proba(X_test)[:, 1]

test_metrics = pd.DataFrame([
    {
        "log_loss": log_loss(y_test, nb_probability),
        "brier_score": brier_score_loss(y_test, nb_probability),
        "roc_auc": roc_auc_score(y_test, nb_probability),
        "average_precision": average_precision_score(y_test, nb_probability),
    },
    {
        "log_loss": log_loss(y_test, logistic_probability),
        "brier_score": brier_score_loss(y_test, logistic_probability),
        "roc_auc": roc_auc_score(y_test, logistic_probability),
        "average_precision": average_precision_score(y_test, logistic_probability),
    },
], index=["GaussianNB", "Logistic Regression"])

print(test_metrics)
```

Không cần giả định trước mô hình nào sẽ thắng. Dữ liệu được sinh theo Gaussian đa biến với covariance chung nên Logistic Regression có dạng posterior phù hợp về lý thuyết; GaussianNB bỏ qua covariance. Tuy vậy, kết quả thực tế vẫn phụ thuộc cỡ mẫu, prior, mức tương quan và độ ổn định ước lượng. Hãy đọc đồng thời log loss, Brier, ROC-AUC và average precision.

### 8.5. Kiểm tra calibration

```python
import matplotlib.pyplot as plt
from sklearn.calibration import CalibrationDisplay

fig, ax = plt.subplots()
CalibrationDisplay.from_predictions(
    y_test,
    nb_probability,
    n_bins=10,
    strategy="quantile",
    name="GaussianNB",
    ax=ax,
)
CalibrationDisplay.from_predictions(
    y_test,
    logistic_probability,
    n_bins=10,
    strategy="quantile",
    name="Logistic Regression",
    ax=ax,
)
ax.plot([0, 1], [0, 1], linestyle="--", label="Perfect calibration")
ax.set_title("Calibration trên test")
ax.legend()
plt.tight_layout()
plt.show()
```

Biểu đồ test dùng để báo cáo chẩn đoán sau khi đã chốt quy trình, không dùng để chọn mô hình hoặc hiệu chỉnh lại. Nếu cần hiệu chỉnh xác suất, tạo tập calibration riêng hoặc dùng CalibratedClassifierCV với cross-validation phù hợp trên train. Sau đó đánh giá bộ hiệu chỉnh trên test độc lập.

## 9. Phân tích sai số và độ bền

### 9.1. Phân tích theo nhóm và theo vùng xác suất

Ngoài metric tổng thể, hãy chia kết quả theo:

- Nhóm có ít và nhiều hoạt động.
- Học viên mới và học viên có lịch sử dài.
- Nhóm khóa học hoặc độ khó.
- Giai đoạn thời gian.
- Các dải xác suất dự đoán.

Nếu GaussianNB chỉ kém calibration ở nhóm có nhiều feature tương quan, có thể cần kiểm tra cách mô hình đếm bằng chứng. Nếu cả hai mô hình cùng giảm hiệu năng ở giai đoạn mới, nguyên nhân có thể là drift hoặc thay đổi nghiệp vụ.

### 9.2. Kiểm tra sensitivity khi bỏ feature tương quan

Một thí nghiệm hữu ích là bỏ lần lượt một feature trong nhóm tương quan, fit lại pipeline và so sánh:

- Log loss và Brier score.
- ROC-AUC và average precision.
- Calibration curve.
- Hiệu năng theo từng nhóm.

Nếu bỏ một feature làm xác suất bớt cực đoan và log loss giảm, nhưng ranking gần như không đổi, đó là dấu hiệu feature có thể đang lặp thông tin. Việc chọn feature cuối cùng phải dựa trên validation/CV, không dựa trên test.

### 9.3. Robustness test

Có thể tạo các tình huống thử nghiệm có kiểm soát:

- Thêm một tỷ lệ missing vào feature.
- Thêm nhiễu nhỏ vào feature liên tục.
- Làm thay đổi tỷ lệ lớp.
- Dịch chuyển mean/variance của một feature.
- Tăng tương quan giữa một cặp feature.
- Kiểm tra giá trị ngoài miền và category chưa thấy.
- Đánh giá trên một giai đoạn thời gian hoặc cohort khác.

Các stress test giúp hiểu giới hạn mô hình, nhưng không thay thế đánh giá trên dữ liệu đại diện cho production. Mỗi thay đổi cần có giả định rõ và không được dùng để điều chỉnh mô hình sau khi xem test cuối.

### 9.4. Bất định của metric

Chênh lệch nhỏ giữa hai mô hình có thể chỉ là biến động lấy mẫu. Có thể dùng bootstrap theo đơn vị độc lập phù hợp hoặc repeated/group cross-validation để ước lượng khoảng tin cậy. Nếu dữ liệu có nhiều hàng trên một người học, bootstrap theo hàng sẽ đánh giá thấp bất định; cần resample theo người học hoặc cụm phù hợp.

Khi so sánh hai mô hình trên cùng test, nên dùng paired bootstrap: mỗi lần lấy lại cùng các quan sát cho cả hai mô hình rồi tính chênh lệch metric. Điều này giữ được tính ghép cặp của phép so sánh.

## 10. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ kiểm tra Gaussianity trên toàn bộ X | Bỏ qua giả định là phân phối có điều kiện theo lớp | Kiểm tra từng feature trong từng lớp |
| Dùng Pearson correlation bằng 0 để kết luận độc lập | Bỏ qua phụ thuộc phi tuyến | Dùng đồ thị, MI và phân tích có điều kiện |
| Coi mọi tương quan là vấn đề nghiêm trọng | Có thể loại feature hữu ích dù mô hình vẫn dự đoán tốt | Đo tác động trên validation và calibration |
| Chỉ báo accuracy | Bỏ qua chất lượng xác suất và lớp hiếm | Báo log loss, Brier, calibration và AP |
| Chỉ báo ROC-AUC | Không phát hiện mô hình quá tự tin | Kiểm tra proper scoring rule và calibration |
| Dùng random split cho snapshot lặp | Rò rỉ entity, metric quá lạc quan | Group/time split theo mục tiêu |
| Fit preprocessing trước khi chia tập | Rò rỉ thống kê từ validation/test | Đặt preprocessing trong pipeline |
| Hiệu chỉnh xác suất bằng test | Test bị dùng để lựa chọn mô hình | Dùng calibration set hoặc CV trên train |
| Chọn mô hình chỉ theo giả định lý thuyết | Bỏ qua hiệu năng ngoài mẫu và mục tiêu thực tế | So sánh baseline trên cùng folds/test |
| Retrain ngay khi drift metric tăng | Có thể che lỗi nguồn hoặc thay đổi nhãn | Điều tra dữ liệu, parity và concept trước |

## 11. Bài tập thực hành

### Bài 1 — Phân biệt các loại giả định

Một bảng dữ liệu có 5 snapshot mỗi học viên. GaussianNB được huấn luyện với các feature sessions_7d và active_days_28d, hai feature vẫn tương quan trong từng lớp. Dữ liệu cũng được chia train/test ngẫu nhiên theo hàng.

**Yêu cầu:**

1. Có những giả định nào đang bị nghi ngờ?
2. Vì sao hai vi phạm này khác nhau?
3. Chọn cách chia tập nào nếu mục tiêu là dự đoán cho học viên mới?

### Bài 2 — Đếm trùng bằng chứng

Posterior log-odds của Naive Bayes là prior log-odds cộng tổng log-likelihood ratio theo feature.

**Yêu cầu:**

1. Giải thích vì sao hai feature tương quan mạnh có thể làm posterior quá tự tin.
2. Nêu một thí nghiệm ablation để kiểm tra tác động.
3. Nếu ROC-AUC gần như không đổi nhưng log loss cải thiện khi bỏ một feature, điều đó gợi ý gì?

### Bài 3 — Chọn metric

Một mô hình có ROC-AUC = 0,86 nhưng Brier score và log loss kém hơn baseline đơn giản.

**Yêu cầu:** Diễn giải kết quả. Mô hình có thể xếp hạng tốt nhưng xác suất kém không? Cần kiểm tra biểu đồ nào và cân nhắc bước nào?

### Bài 4 — Chọn mô hình theo phân phối

Một feature là số lần nộp bài, không âm, nhiều giá trị 0 và đuôi phải dài. Nhãn có hai lớp.

**Yêu cầu:**

1. Vì sao giả định Gaussian có thể không phù hợp?
2. Nêu hai cách xử lý hoặc mô hình có thể thử.
3. Vì sao không nên chọn biến đổi chỉ dựa trên việc histogram trông giống Gaussian hơn?

### Bài 5 — Đánh giá khi có drift

Một mô hình có calibration tốt trên dữ liệu quý trước, nhưng quý này tỷ lệ lớp dương giảm mạnh. Chưa có bằng chứng rằng quan hệ \(P(y\mid x)\) đã đổi.

**Yêu cầu:**

1. Đây có thể là dạng shift nào?
2. Những chỉ số và dữ liệu nào cần kiểm tra?
3. Khi nào có thể cân nhắc điều chỉnh prior hoặc hiệu chỉnh xác suất?

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1:**

1. Conditional independence giữa feature bị nghi ngờ; độc lập giữa các quan sát cũng bị nghi ngờ vì nhiều snapshot thuộc cùng học viên.
2. Vi phạm thứ nhất liên quan đến quan hệ giữa các cột khi đã biết nhãn. Vi phạm thứ hai liên quan đến các hàng và cách lấy mẫu/đánh giá.
3. Dùng group split theo student_id để học viên không xuất hiện ở cả train và test. Nếu mục tiêu là dự đoán tương lai cho học viên hiện tại, dùng time split phù hợp thay vì group split đơn thuần.

**Bài 2:**

1. Hai feature có thể đo gần cùng một tín hiệu. Naive Bayes nhân hai likelihood ratio như hai bằng chứng riêng, làm log-odds có độ lớn quá cao.
2. So sánh mô hình với cả hai feature và mô hình bỏ một feature, dùng cùng folds, cùng metric và cùng test độc lập; kiểm tra log loss, Brier và calibration.
3. Ranking có thể giữ nguyên nhưng xác suất trở nên bớt cực đoan và gần tần suất thực tế hơn. Đây là dấu hiệu có thể tồn tại đếm lặp bằng chứng, cần xác nhận trên validation.

**Bài 3:** ROC-AUC cao cho thấy khả năng xếp hạng tốt, nhưng log loss/Brier kém cho thấy xác suất không phù hợp. Có thể xem reliability diagram, calibration intercept/slope và phân bố dự đoán tự tin nhưng sai. Nếu thứ hạng đã tốt, có thể thử calibration trên tập riêng hoặc CV; nếu feature/model misspecified nặng, cần xem xét mô hình khác.

**Bài 4:**

1. Biến đếm không âm, nhiều số 0 và đuôi phải dài thường không có dạng Gaussian đối xứng.
2. Có thể thử log1p nếu hợp lý với miền dữ liệu; dùng likelihood đếm như Poisson/negative binomial trong mô hình phù hợp; hoặc so sánh với tree-based/discriminative classifier. Nếu feature thực sự là số đếm văn bản, MultinomialNB có thể phù hợp hơn.
3. Mục tiêu là dự đoán ngoài mẫu và xác suất đáng tin, không phải chỉ làm đồ thị trông đẹp. Biến đổi có thể làm mất ý nghĩa, không giải quyết phụ thuộc và cần được đánh giá trong CV.

**Bài 5:**

1. Có thể là prior/label shift nếu tỷ lệ lớp thay đổi trong khi \(P(x\mid y)\) ổn định; cũng cần xem xét covariate shift và concept drift.
2. Kiểm tra prevalence nhãn khi đã trưởng thành, phân phối feature theo lớp, log loss, Brier, calibration curve, calibration intercept/slope và metric theo nhóm/thời gian.
3. Chỉ cân nhắc điều chỉnh prior hoặc recalibration khi có đủ dữ liệu đại diện, giả định shift phù hợp được hỗ trợ và quy trình được fit trên tập calibration/validation riêng. Đánh giá lại trên test độc lập hoặc giai đoạn tương lai.

</details>

## 12. Bảng kiểm khi giả định mô hình có thể không phù hợp

- [ ] Đã liệt kê rõ giả định về likelihood, phân phối feature và độc lập có điều kiện.
- [ ] Đã phân biệt conditional independence với độc lập giữa các quan sát.
- [ ] Đã xác định đơn vị quan sát, thời điểm dự đoán và thời hạn nhãn.
- [ ] Đã xem phân phối từng feature theo từng lớp, không chỉ phân phối tổng thể.
- [ ] Đã kiểm tra skew, outlier, multimodality, zero inflation và covariance.
- [ ] Đã xem phụ thuộc feature theo lớp và không dùng tương quan thấp để kết luận độc lập.
- [ ] Đã kiểm tra split theo nhóm/thời gian có mô phỏng môi trường triển khai.
- [ ] Preprocessing và feature selection được fit trong train/fold train.
- [ ] Đã so sánh với baseline và mô hình thay thế trên cùng folds.
- [ ] Đã báo log loss, Brier, calibration, ROC-AUC/AP và metric quyết định phù hợp.
- [ ] Đã kiểm tra reliability diagram và calibration theo nhóm khi xác suất quan trọng.
- [ ] Đã chọn threshold trên validation, không dùng test để tinh chỉnh.
- [ ] Đã thực hiện ablation/stress test có kiểm soát và đánh giá bất định.
- [ ] Đã kiểm tra drift và chất lượng nhãn trước khi kết luận mô hình hỏng.
- [ ] Đã ghi rõ giới hạn của giả định và điều kiện mà mô hình có thể không tổng quát hóa.

**Ghi nhớ:** Khi giả định phân phối hoặc độc lập không phù hợp, đừng chỉ hỏi mô hình có “đúng lý thuyết” hay không. Hãy xác định giả định nào bị vi phạm, kiểm tra mức độ ảnh hưởng đến ranking và calibration trên dữ liệu ngoài mẫu, so sánh với baseline phù hợp và mô phỏng đúng cách dữ liệu sẽ xuất hiện khi triển khai. Mô hình xác suất hữu ích khi xác suất của nó được kiểm chứng, hiểu được giới hạn và được theo dõi theo thời gian.

