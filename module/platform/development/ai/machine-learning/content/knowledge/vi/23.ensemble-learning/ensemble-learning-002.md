# Bagging, bootstrap và đánh giá out-of-bag

Giả sử bạn huấn luyện một cây quyết định để dự đoán khách hàng có rời dịch vụ hay không. Cây học rất nhanh nhưng có thể thay đổi đáng kể nếu tập huấn luyện thay đổi một ít: một số dòng dữ liệu được thêm hoặc bỏ có thể làm cây chọn nhánh khác, rồi tạo ra dự đoán khác. Nếu huấn luyện nhiều cây trên các mẫu bootstrap khác nhau và gộp dự đoán của chúng, kết quả thường ổn định hơn một cây đơn lẻ.

Đó là ý tưởng của **bagging (bootstrap aggregating)**. Phương pháp tạo nhiều tập huấn luyện bằng cách lấy mẫu có hoàn lại từ dữ liệu ban đầu, huấn luyện một mô hình trên mỗi mẫu, rồi tổng hợp dự đoán. Do mỗi mẫu bootstrap bỏ sót một phần quan sát gốc, những quan sát bị bỏ sót có thể được dùng để đánh giá mô hình tương ứng. Chúng được gọi là **out-of-bag (OOB)**.

Bài học thuộc chương **Mô hình tổ hợp** của module **AI_MACHINE_LEARNING**. Module tập trung chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bagging là một kỹ thuật tổ hợp quan trọng để giảm độ biến thiên của mô hình, còn OOB cung cấp một cách ước lượng hiệu năng nội bộ mà không cần dành riêng một tập validation cho từng cây.

Sau bài học, bạn có thể:

- Giải thích bootstrap sampling và sampling with replacement.
- Tính xác suất một quan sát xuất hiện trong mẫu bootstrap hoặc bị bỏ lại OOB.
- Giải thích vì sao một mẫu bootstrap kích thước n chỉ chứa khoảng 63,2% quan sát gốc khác nhau.
- Mô tả quy trình bagging và cách tổng hợp dự đoán.
- Hiểu vai trò của độ biến thiên và tương quan giữa các mô hình con.
- Tính dự đoán OOB cho phân loại và hồi quy.
- Phân biệt OOB estimate với validation, cross-validation và test.
- Dùng BaggingClassifier/BaggingRegressor trong scikit-learn.
- Nhận biết giới hạn của OOB với dữ liệu mất cân bằng, dữ liệu phụ thuộc và quá trình chọn mô hình.

## 1. Bagging giải quyết vấn đề gì?

Một mô hình có thể nhạy với mẫu huấn luyện. Với cây quyết định sâu, chỉ cần thay đổi một số quan sát, cấu trúc cây có thể thay đổi đáng kể. Đây là dấu hiệu của **variance (độ biến thiên)** cao.

Bagging giảm độ nhạy này bằng cách:

1. Tạo nhiều tập bootstrap từ cùng tập train.
2. Huấn luyện một mô hình cơ sở trên từng tập bootstrap.
3. Tổng hợp dự đoán của các mô hình cơ sở.

Nếu các mô hình cơ sở mắc lỗi không hoàn toàn giống nhau, việc lấy trung bình hoặc bỏ phiếu có thể làm giảm dao động của dự đoán.

### 1.1. Bootstrap aggregating

Tên bagging ghép từ:

- **Bootstrap:** tạo mẫu mới bằng cách lấy mẫu có hoàn lại từ tập quan sát.
- **Aggregating:** tổng hợp dự đoán từ nhiều mô hình được huấn luyện trên các mẫu đó.

Giả sử tập train có n quan sát. Một bootstrap sample chuẩn thường lấy n lần, mỗi lần chọn ngẫu nhiên một quan sát từ n quan sát ban đầu và cho phép một quan sát được chọn nhiều lần.

Vì lấy mẫu có hoàn lại:

- Một số quan sát xuất hiện nhiều lần.
- Một số quan sát xuất hiện đúng một lần.
- Một số quan sát không xuất hiện trong mẫu bootstrap.

Mỗi mô hình con vì thế được huấn luyện trên một phiên bản hơi khác của dữ liệu.

### 1.2. Cách tổng hợp

Với bài toán hồi quy, bagging thường lấy trung bình:

$$
\hat f_{\mathrm{bag}}(x)
=\frac{1}{B}\sum_{b=1}^{B}\hat f_b(x),
$$

trong đó B là số mô hình con.

Với phân loại, có thể:

- **Majority voting:** chọn lớp nhận nhiều phiếu nhất.
- **Probability averaging:** lấy trung bình xác suất từng lớp rồi chọn lớp có xác suất trung bình lớn nhất.

Hai cách có thể tạo ra kết quả khác nhau. Probability averaging cần mô hình con trả xác suất có ý nghĩa; majority voting chỉ cần nhãn dự đoán.

## 2. Bootstrap sampling bằng xác suất

Giả sử tập train có n quan sát và ta lấy n lần có hoàn lại để tạo một mẫu bootstrap.

Với một quan sát cụ thể i:

- Xác suất được chọn ở một lần rút là \(1/n\).
- Xác suất không được chọn ở một lần rút là \(1-1/n\).
- Các lần rút độc lập có điều kiện theo tập dữ liệu cố định.

Do đó, xác suất quan sát i không xuất hiện trong toàn bộ n lần rút:

$$
P(i\text{ không xuất hiện})
=\left(1-\frac{1}{n}\right)^n.
$$

Khi n đủ lớn:

$$
\lim_{n\to\infty}
\left(1-\frac{1}{n}\right)^n=e^{-1}
\approx0,3679.
$$

Vì vậy, xác suất quan sát i xuất hiện ít nhất một lần:

$$
P(i\text{ xuất hiện})
=1-\left(1-\frac{1}{n}\right)^n
\approx0,6321.
$$

Kết quả này giải thích quy tắc thường nhớ:

- Khoảng **63,2%** số quan sát gốc khác nhau xuất hiện trong một bootstrap sample.
- Khoảng **36,8%** quan sát gốc bị bỏ lại và trở thành OOB cho mô hình đó.

Đây là tỷ lệ kỳ vọng khi bootstrap n lần từ n quan sát. Tỷ lệ thực tế của từng mẫu bootstrap có thể cao hoặc thấp hơn.

### 2.1. Số quan sát khác nhau kỳ vọng

Đặt biến chỉ báo I_i bằng 1 nếu quan sát i xuất hiện ít nhất một lần, ngược lại bằng 0. Số quan sát khác nhau trong bootstrap sample là:

$$
U=\sum_{i=1}^{n}I_i.
$$

Theo tính tuyến tính của kỳ vọng:

$$
\mathbb E[U]
=\sum_{i=1}^{n}\mathbb E[I_i]
=n\left[1-\left(1-\frac{1}{n}\right)^n\right].
$$

Với n lớn:

$$
\mathbb E[U]\approx0,632n.
$$

Ví dụ, nếu train có 1.000 quan sát, một bootstrap sample gồm 1.000 lần rút nhưng kỳ vọng chỉ có khoảng 632 quan sát gốc khác nhau; khoảng 368 quan sát không được chọn.

### 2.2. Một quan sát có thể xuất hiện nhiều lần

Số lần một quan sát cụ thể xuất hiện trong bootstrap sample kích thước n tuân theo:

$$
K_i\sim\operatorname{Binomial}
\left(n,\frac{1}{n}\right).
$$

Khi n lớn, phân phối này xấp xỉ Poisson với tham số 1:

$$
P(K_i=k)\approx\frac{e^{-1}}{k!}.
$$

Điều này cho thấy bootstrap không đơn giản là chọn ngẫu nhiên 63,2% dòng rồi giữ nguyên. Nó tạo một tập có n vị trí, trong đó một số dòng bị lặp và một số dòng vắng mặt.

## 3. OOB khi kích thước bootstrap thay đổi

Không phải lúc nào mẫu bootstrap cũng lấy đúng n lần. Gọi m là số lần rút từ n quan sát gốc. Xác suất một quan sát không xuất hiện:

$$
P(i\text{ là OOB})
=\left(1-\frac{1}{n}\right)^m.
$$

Với n lớn và tỷ lệ m/n ổn định:

$$
P(i\text{ là OOB})\approx e^{-m/n}.
$$

Nếu `m=0,8n`:

$$
P(i\text{ là OOB})\approx e^{-0,8}
\approx0,4493.
$$

Khi mỗi mô hình chỉ lấy 80% số lượt rút của n, tỷ lệ OOB kỳ vọng tăng lên khoảng 44,9%. Tuy nhiên, mỗi mô hình cũng được huấn luyện trên ít lượt rút hơn.

Trong scikit-learn, tham số `max_samples` điều khiển số mẫu rút cho mỗi estimator. Khi `bootstrap=True`, lấy mẫu có hoàn lại; khi `bootstrap=False`, đây là lấy mẫu không hoàn lại (pasting), không còn là bootstrap theo nghĩa cổ điển và không dùng được cơ chế OOB của BaggingClassifier/BaggingRegressor.

## 4. Thuật toán bagging từng bước

Cho tập huấn luyện D có n quan sát và số mô hình con B:

1. Với mỗi b từ 1 đến B, lấy một bootstrap sample D_b từ D.
2. Huấn luyện mô hình cơ sở f_b trên D_b.
3. Lưu lại mô hình và thông tin quan sát nào đã được lấy.
4. Khi dự đoán một điểm x, chạy x qua tất cả mô hình con.
5. Tổng hợp các dự đoán thành dự đoán bagging.

Có thể biểu diễn:

$$
D_b\sim\operatorname{Bootstrap}(D),
\qquad
f_b=\operatorname{Train}(D_b).
$$

Với hồi quy:

$$
\hat f(x)=\frac{1}{B}\sum_{b=1}^{B}f_b(x).
$$

Với phân loại majority vote:

$$
\hat y(x)=
\operatorname{mode}\{f_1(x),\ldots,f_B(x)\}.
$$

### 4.1. Mô hình cơ sở nào phù hợp?

Bagging thường hữu ích với mô hình có variance cao và có thể huấn luyện độc lập:

- Cây quyết định là ví dụ kinh điển.
- Một số mô hình hồi quy hoặc phân loại không ổn định cũng có thể được bagging.
- Mô hình rất ổn định có thể không được cải thiện nhiều khi lấy trung bình.

Bagging không tự động làm mọi mô hình tốt hơn. Cần đo hiệu năng và chi phí tính toán.

## 5. Vì sao bagging có thể giảm variance?

Giả sử B mô hình con có dự đoán sai lệch ngẫu nhiên với phương sai bằng \(\sigma^2\) và tương quan cặp đôi trung bình là \(\rho\). Phương sai của trung bình B mô hình có dạng:

$$
\operatorname{Var}(\bar f)
=\sigma^2\left[
\rho+\frac{1-\rho}{B}
\right].
$$

Nếu các mô hình độc lập (\(\rho=0\)):

$$
\operatorname{Var}(\bar f)=\frac{\sigma^2}{B}.
$$

Khi B tăng, phương sai trung bình giảm nhanh.

Nếu các mô hình tương quan hoàn toàn (\(\rho=1\)):

$$
\operatorname{Var}(\bar f)=\sigma^2.
$$

Việc lấy trung bình không giảm variance vì mọi mô hình mắc lỗi giống nhau.

### 5.1. Ví dụ số

Giả sử mỗi mô hình có variance bằng 1, B=100 và tương quan cặp đôi trung bình ρ=0,2:

$$
\operatorname{Var}(\bar f)
=1\left[0,2+\frac{0,8}{100}\right]
=0,208.
$$

Variance giảm từ 1 xuống 0,208. Nếu ρ tăng lên 0,8:

$$
\operatorname{Var}(\bar f)
=0,8+\frac{0,2}{100}=0,802.
$$

Mức giảm nhỏ hơn nhiều. Vì thế bagging cần cả hai yếu tố: mô hình con đủ đa dạng và tương quan lỗi không quá cao.

### 5.2. Bagging giảm variance, không bảo đảm giảm bias

Lấy trung bình các mô hình có thể làm dự đoán ổn định hơn, nhưng nếu mọi mô hình cơ sở đều quá đơn giản và sai theo cùng một hướng, bagging không tự khắc phục được bias đó.

Ví dụ, bagging nhiều cây nông có thể vẫn bỏ lỡ cấu trúc phức tạp. Tăng số cây chỉ làm trung bình ổn định hơn quanh loại sai lệch mà mô hình cơ sở đang có.

## 6. Out-of-bag là gì?

Với mỗi bootstrap sample D_b, một số quan sát trong D không xuất hiện. Những quan sát này là **out-of-bag đối với mô hình f_b**.

Với quan sát i:

$$
\mathcal B_i=
\{b:i\notin D_b\}
$$

là tập các mô hình con không được huấn luyện bằng quan sát i.

Tập các mô hình này có thể dự đoán cho quan sát i mà không trực tiếp nhìn thấy nó trong bootstrap sample tương ứng. Gộp các dự đoán đó ta được OOB prediction.

### 6.1. OOB prediction cho hồi quy

Gọi B_i là số mô hình mà i nằm ngoài bootstrap sample:

$$
\hat y_i^{OOB}
=\frac{1}{B_i}
\sum_{b\in\mathcal B_i}f_b(x_i).
$$

Sau đó so sánh \(\hat y_i^{OOB}\) với \(y_i\) bằng metric hồi quy như MSE, RMSE hoặc R².

### 6.2. OOB prediction cho phân loại

Với xác suất lớp:

$$
\hat P^{OOB}(Y=c\mid x_i)
=\frac{1}{B_i}
\sum_{b\in\mathcal B_i}
\hat P_b(Y=c\mid x_i).
$$

Có thể chọn lớp có xác suất OOB trung bình cao nhất hoặc dùng ngưỡng đã chọn trên quy trình validation phù hợp.

Nếu mô hình cơ sở chỉ trả nhãn, có thể dùng majority vote từ các mô hình OOB.

### 6.3. Một quan sát có bao nhiêu mô hình OOB?

Với bootstrap kích thước n, xác suất một quan sát OOB ở một estimator xấp xỉ 0,368. Nếu có B estimator độc lập:

$$
B_i\sim\operatorname{Binomial}(B,q),
\qquad q\approx0,368.
$$

Số mô hình OOB kỳ vọng cho mỗi quan sát:

$$
\mathbb E[B_i]=Bq\approx0,368B.
$$

Với B=300, mỗi quan sát có trung bình khoảng 110 mô hình OOB để tổng hợp dự đoán. Số thực tế thay đổi giữa các quan sát.

Xác suất một quan sát không được bất kỳ mô hình nào đánh giá OOB:

$$
P(B_i=0)=(1-q)^B.
$$

Khi B đủ lớn, xác suất này rất nhỏ. Với số estimator quá ít, một số quan sát có thể không có OOB prediction; thư viện có thể trả NaN ở các hàng tương ứng.

## 7. OOB estimate được tính như thế nào?

Sau khi có OOB prediction cho từng quan sát, ta so sánh với nhãn thật hoặc giá trị mục tiêu thật.

Gọi \(\mathcal I_{\mathrm{valid}}\) là tập chỉ số của các quan sát có OOB prediction hợp lệ và \(n_{\mathrm{valid}}=|\mathcal I_{\mathrm{valid}}|\). Với phân loại, OOB accuracy trên các hàng này:

$$
Accuracy_{OOB}
 =\frac{1}{n_{\mathrm{valid}}}
\sum_{i\in\mathcal I_{\mathrm{valid}}}
\mathbb 1(\hat y_i^{OOB}=y_i).
$$

Với hồi quy, có thể tính OOB mean squared error:

$$
MSE_{OOB}
 =\frac{1}{n_{\mathrm{valid}}}
\sum_{i\in\mathcal I_{\mathrm{valid}}}
(y_i-\hat y_i^{OOB})^2.
$$

Trong thực tế, nếu một số quan sát chưa có mô hình OOB nào dự đoán, chỉ tính metric trên các hàng có OOB prediction hợp lệ và báo rõ số hàng được dùng. Không tự điền nhãn giả cho hàng thiếu.

### 7.1. OOB score trong scikit-learn

Với `BaggingClassifier`:

- `oob_score=True` bật ước lượng OOB.
- `oob_decision_function_` chứa xác suất OOB trung bình theo từng lớp nếu estimator hỗ trợ xác suất.
- `oob_score_` mặc định là accuracy.

Với `BaggingRegressor`:

- `oob_prediction_` chứa dự đoán OOB trung bình.
- `oob_score_` mặc định là R².

Các thuộc tính này được tạo khi fit với bootstrap. Nếu `bootstrap=False`, không thể tính OOB theo cơ chế này.

### 7.2. OOB không phải một tập validation cố định

Trong cross-validation, mỗi fold giữ lại một tập quan sát và huấn luyện mô hình mới trên phần còn lại. Với OOB, mỗi quan sát có tập mô hình đánh giá riêng: chỉ các estimator mà quan sát đó vắng mặt trong bootstrap mới được dùng.

Vì vậy:

- Các quan sát khác nhau có thể được dự đoán bởi những tập con estimator khác nhau.
- Số estimator OOB cho từng quan sát không hoàn toàn giống nhau.
- OOB prediction của một dòng không phải dự đoán từ toàn bộ B estimator.
- Khi B nhỏ, số phiếu OOB ít và metric có thể dao động mạnh.

## 8. OOB, validation, cross-validation và test

| Phương pháp | Cách đánh giá | Mục đích thường dùng |
| --- | --- | --- |
| OOB | Mỗi quan sát được dự đoán bởi các estimator không lấy quan sát đó vào bootstrap | Ước lượng nội bộ cho mô hình bagging |
| Validation | Một tập riêng không dùng để fit mô hình | Chọn siêu tham số, ngưỡng hoặc cấu hình |
| Cross-validation | Chia thành nhiều fold và fit lại mô hình theo từng fold | So sánh/tune mô hình ổn định hơn |
| Test | Tập giữ riêng đến cuối quy trình | Ước lượng hiệu năng cuối trên dữ liệu chưa dùng để lựa chọn |

OOB có thể giảm nhu cầu dành riêng một tập validation chỉ để ước lượng hiệu năng của bagging. Tuy nhiên, **OOB không làm test độc lập trở nên thừa** nếu cần một đánh giá cuối không tham gia lựa chọn mô hình.

### 8.1. Dùng OOB để chọn siêu tham số

Có thể thử các giá trị:

- Số estimator B.
- Số mẫu bootstrap `max_samples`.
- Số đặc trưng cho mỗi estimator `max_features`.
- Cấu hình mô hình cơ sở.

Nếu thử rất nhiều cấu hình rồi chọn cấu hình có OOB score cao nhất, OOB đã tham gia lựa chọn và score tốt nhất có thể lạc quan. Dùng cross-validation hoặc một test độc lập để xác nhận quy trình đã chốt.

### 8.2. OOB thường có độ nhiễu riêng

Mỗi quan sát chỉ nhận phiếu từ khoảng 36,8% số estimator khi bootstrap kích thước n. Mô hình cuối cùng khi dự đoán dữ liệu mới lại tổng hợp cả B estimator. Do số estimator dùng cho mỗi OOB prediction ít hơn B, OOB score có thể biến động hơn score của ensemble đầy đủ. Tăng B thường giúp OOB prediction ổn định hơn.

Không nên diễn giải OOB score như một hằng số chính xác tuyệt đối. Có thể xem đường OOB score theo B để đánh giá khi nào kết quả bắt đầu ổn định.

## 9. Thực hành scikit-learn: BaggingClassifier và OOB

Ví dụ dùng bộ dữ liệu ung thư vú có sẵn trong scikit-learn. Ta chia một tập test riêng trước, rồi chỉ dùng tập train để huấn luyện bagging và tính OOB.

### 9.1. Huấn luyện bagging

```python
import numpy as np
from sklearn.datasets import load_breast_cancer
from sklearn.ensemble import BaggingClassifier
from sklearn.metrics import accuracy_score, classification_report, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier

data = load_breast_cancer()
X_train, X_test, y_train, y_test = train_test_split(
    data.data,
    data.target,
    test_size=0.25,
    stratify=data.target,
    random_state=42,
)

bagging = BaggingClassifier(
    estimator=DecisionTreeClassifier(random_state=42),
    n_estimators=300,
    max_samples=1.0,
    max_features=1.0,
    bootstrap=True,
    oob_score=True,
    n_jobs=-1,
    random_state=42,
)

bagging.fit(X_train, y_train)
print("Built-in OOB accuracy:", bagging.oob_score_)
```

Với `max_samples=1.0` và `bootstrap=True`, mỗi cây rút số lượt bằng kích thước tập train, có hoàn lại. Mỗi cây có kỳ vọng khoảng 63,2% dòng train khác nhau trong bootstrap và khoảng 36,8% dòng train là OOB đối với cây đó.

### 9.2. Tự tính metric từ OOB probability

```python
from sklearn.metrics import confusion_matrix

y_train_array = np.asarray(y_train)
oob_probability = bagging.oob_decision_function_
valid_oob = np.isfinite(oob_probability).all(axis=1)

positive_index = np.flatnonzero(bagging.classes_ == 1)[0]
oob_prediction = bagging.classes_[
    np.argmax(oob_probability[valid_oob], axis=1)
]

print("OOB rows:", valid_oob.sum(), "/", len(y_train_array))
print(
    "Manual OOB accuracy:",
    accuracy_score(y_train_array[valid_oob], oob_prediction),
)
print(
    "OOB ROC AUC:",
    roc_auc_score(
        y_train_array[valid_oob],
        oob_probability[valid_oob, positive_index],
    ),
)
print(
    confusion_matrix(y_train_array[valid_oob], oob_prediction)
)
```

Mã kiểm tra hàng có xác suất OOB hữu hạn trước khi tính metric. Với số estimator đủ lớn, thường hầu hết hoặc toàn bộ dòng train đều có OOB prediction. Nếu còn hàng thiếu, hãy tăng B và báo số dòng thực sự được đánh giá.

### 9.3. Đánh giá test độc lập

```python
test_probability = bagging.predict_proba(X_test)[:, positive_index]
test_prediction = bagging.predict(X_test)

print("Test accuracy:", accuracy_score(y_test, test_prediction))
print("Test ROC AUC:", roc_auc_score(y_test, test_probability))
print(classification_report(y_test, test_prediction))
```

Test prediction dùng toàn bộ estimator của bagging. Không dùng test để chọn B hoặc cấu hình rồi báo kết quả test đó như đánh giá độc lập.

## 10. OOB cho hồi quy

Với hồi quy, mỗi estimator tạo một giá trị dự đoán. OOB prediction của quan sát i là trung bình các giá trị từ estimator mà i không xuất hiện trong bootstrap sample:

$$
\hat y_i^{OOB}
=\frac{1}{B_i}\sum_{b\in\mathcal B_i}\hat f_b(x_i).
$$

Ví dụ:

```python
import numpy as np
from sklearn.datasets import load_diabetes
from sklearn.ensemble import BaggingRegressor
from sklearn.metrics import mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeRegressor

data = load_diabetes()
X_train, X_test, y_train, y_test = train_test_split(
    data.data,
    data.target,
    test_size=0.25,
    random_state=42,
)

bagging_reg = BaggingRegressor(
    estimator=DecisionTreeRegressor(min_samples_leaf=3),
    n_estimators=300,
    max_samples=1.0,
    bootstrap=True,
    oob_score=True,
    n_jobs=-1,
    random_state=42,
)

bagging_reg.fit(X_train, y_train)
oob_pred = bagging_reg.oob_prediction_
valid_oob = np.isfinite(oob_pred)

print("OOB R2:", bagging_reg.oob_score_)
print(
    "OOB RMSE:",
    mean_squared_error(
        y_train[valid_oob],
        oob_pred[valid_oob],
    ) ** 0.5,
)
print("Test R2:", r2_score(y_test, bagging_reg.predict(X_test)))
```

`oob_score_` của BaggingRegressor là R² mặc định. Có thể tính thêm RMSE hoặc MAE từ `oob_prediction_` để phù hợp mục tiêu nghiệp vụ.

## 11. Những tham số quan trọng của bagging

| Tham số | Ý nghĩa | Tác động cần theo dõi |
| --- | --- | --- |
| `n_estimators` | Số mô hình con B | Nhiều hơn thường làm dự đoán/OOB ổn định hơn, nhưng tốn tài nguyên |
| `max_samples` | Số lượt lấy mẫu cho mỗi estimator | Thay đổi kích thước bootstrap và tỷ lệ OOB |
| `bootstrap` | Có lấy mẫu có hoàn lại hay không | OOB cần bootstrap=True |
| `max_features` | Số/tỷ lệ đặc trưng lấy cho mỗi estimator | Có thể tạo thêm đa dạng giữa mô hình con |
| `bootstrap_features` | Lấy đặc trưng có hoàn lại hay không | Điều khiển cách lấy cột khi dùng feature sampling |
| `oob_score` | Có tính OOB estimate hay không | Cần bootstrap=True |
| `n_jobs` | Số tiến trình song song | Ảnh hưởng tốc độ và tài nguyên |
| `random_state` | Hạt giống ngẫu nhiên | Giúp tái lập kết quả |

Trong BaggingClassifier, `max_features` lấy một tập cột cho từng estimator. Random Forest còn chọn ngẫu nhiên tập đặc trưng tại mỗi lần tìm split của cây; hai cơ chế có liên quan nhưng không giống nhau.

## 12. Bagging và Random Forest

Random Forest là một phương pháp tổ hợp cây quyết định có bootstrap và thêm ngẫu nhiên hóa đặc trưng trong quá trình xây dựng cây:

- Bootstrap tạo các tập quan sát khác nhau cho từng cây.
- Ở mỗi nút, cây chỉ xem xét một tập con đặc trưng để tìm split.
- Các cây được tổng hợp bằng voting hoặc averaging.

Bagging cây quyết định cơ bản có thể tạo nhiều cây sâu trên bootstrap samples; Random Forest bổ sung random feature selection tại từng split để giảm tương quan giữa các cây.

Nếu các cây bagging quá giống nhau, variance reduction bị giới hạn bởi tương quan ρ. Ngẫu nhiên hóa đặc trưng của Random Forest thường giúp các cây khác nhau hơn, từ đó có thể cải thiện hiệu quả tổ hợp.

Không phải mọi Random Forest đều tốt hơn mọi BaggingClassifier. Cần so sánh trên cùng cách chia dữ liệu, cùng metric và cùng ngân sách tính toán.

## 13. Giới hạn và tình huống cần thận trọng với OOB

### 13.1. Dữ liệu mất cân bằng

`oob_score_` mặc định của BaggingClassifier là accuracy. Nếu lớp dương hiếm, accuracy có thể cao dù mô hình bỏ sót phần lớn lớp dương.

Nên xem thêm:

- Confusion matrix OOB.
- Precision, recall, F1 hoặc balanced accuracy.
- ROC AUC và PR AUC khi xác suất OOB phù hợp.
- Metric theo từng lớp và theo nhóm quan trọng.

Khi số quan sát của lớp hiếm rất ít, một số bootstrap sample có thể chứa quá ít ví dụ lớp đó, thậm chí bỏ sót lớp trong mẫu của một estimator. OOB metric theo lớp vì vậy có thể dao động mạnh; cần đủ dữ liệu và báo số lượng quan sát của từng lớp.

### 13.2. Dữ liệu theo nhóm

Nếu nhiều dòng thuộc cùng một khách hàng, bệnh nhân hoặc thiết bị, bootstrap từng dòng có thể khiến một dòng OOB vẫn có bản ghi rất giống của cùng thực thể trong bootstrap sample. Khi mục tiêu là khái quát hóa sang khách hàng mới, đánh giá OOB theo dòng có thể quá lạc quan.

Nên resample ở cấp nhóm hoặc dùng group-aware validation/test theo đúng đơn vị cần khái quát hóa. BaggingClassifier mặc định lấy mẫu theo dòng; muốn bootstrap theo nhóm cần thiết kế quy trình resampling phù hợp.

### 13.3. Chuỗi thời gian

Bootstrap ngẫu nhiên từng dòng phá vỡ thứ tự và phụ thuộc thời gian. Nếu dự đoán tương lai, OOB ngẫu nhiên có thể dùng dữ liệu ở tương lai để huấn luyện estimator đánh giá một quan sát quá khứ.

Với chuỗi thời gian, dùng time-based split hoặc phương pháp block bootstrap phù hợp. Không diễn giải OOB row-wise như đánh giá dự báo tương lai.

### 13.4. Tiền xử lý có thể gây leakage

Nếu fit imputer, scaler hoặc feature selector trên toàn bộ tập train trước khi bagging, một quan sát sau này được xem là OOB vẫn đã góp phần vào thống kê tiền xử lý. Khi đó OOB không còn hoàn toàn độc lập với quy trình fit của estimator.

Nếu cần tiền xử lý học từ dữ liệu, đặt nó bên trong estimator dạng Pipeline để từng bản sao estimator fit preprocessing chỉ trên bootstrap sample của chính nó. Ví dụ:

```python
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

base_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
    ("tree", DecisionTreeClassifier(random_state=42)),
])

bagging_with_preprocessing = BaggingClassifier(
    estimator=base_pipeline,
    n_estimators=300,
    bootstrap=True,
    oob_score=True,
    n_jobs=-1,
    random_state=42,
)
```

StandardScaler không cần thiết cho cây quyết định; nó chỉ minh họa vị trí đặt một bước preprocessing có fit tham số. Với base estimator không cần scale, hãy bỏ bước đó. Điểm chính là mọi phép biến đổi học từ dữ liệu cần nằm trong phạm vi bootstrap tương ứng.

### 13.5. OOB không sửa được nhãn sai hoặc leakage từ thiết kế dữ liệu

OOB chỉ kiểm soát việc một dòng có tham gia bootstrap sample của estimator đang đánh giá nó hay không. Nó không tự phát hiện:

- Nhãn sai hoặc thiếu nhất quán.
- Đặc trưng hậu nghiệm đã chứa thông tin mục tiêu.
- ID hoặc bản ghi trùng lặp giữa các thực thể.
- Cách chia dữ liệu sai với mục tiêu triển khai.
- Rò rỉ thông tin từ bước chuẩn bị dữ liệu bên ngoài estimator.

Phải kiểm tra quy trình dữ liệu trước khi tin vào OOB score.

## 14. Quy trình thực tế để dùng bagging và OOB

1. **Xác định đơn vị quan sát:** dòng, khách hàng, thiết bị hay khoảng thời gian; bootstrap phải phù hợp với đơn vị độc lập.
2. **Tách test nếu cần đánh giá cuối:** giữ test khỏi quá trình chọn cấu hình.
3. **Chọn estimator cơ sở:** ưu tiên mô hình đủ linh hoạt và có variance phù hợp để bagging phát huy tác dụng.
4. **Thiết lập bootstrap:** chọn B, max_samples, max_features và random_state.
5. **Bật OOB:** dùng oob_score=True khi bootstrap=True.
6. **Kiểm tra coverage:** xác nhận mỗi dòng có đủ estimator OOB và xử lý hàng thiếu.
7. **Đánh giá theo mục tiêu:** accuracy không đủ cho dữ liệu mất cân bằng; chọn metric phù hợp.
8. **Xem độ ổn định theo B:** tăng số estimator cho đến khi OOB score và dự đoán ổn định tương đối.
9. **Tránh leakage:** đặt preprocessing có fit tham số bên trong estimator.
10. **Xác nhận cuối:** đánh giá mô hình đã chốt trên test độc lập hoặc thiết kế validation phản ánh đúng triển khai.

### 14.1. Checklist đọc OOB score

- Bootstrap có được bật không?
- Mỗi dòng có đủ OOB votes/predictions không?
- Số estimator có đủ lớn?
- Metric có phù hợp với tỷ lệ lớp và chi phí lỗi?
- Các quan sát có độc lập theo đơn vị bootstrap không?
- Có bản ghi trùng, nhóm hoặc thời gian gây phụ thuộc?
- Preprocessing có fit riêng bên trong estimator không?
- OOB đã được dùng để tune quá nhiều cấu hình chưa?
- Có test độc lập để xác nhận kết quả cuối?

## 15. Bài tập tự luyện

Các bài tập độc lập. Hãy tự giải trước khi xem phần tự đối chiếu.

**Bài 1 — Tỷ lệ OOB.** Một tập train có n=1.000 quan sát. Mỗi bootstrap sample rút 1.000 lần có hoàn lại. Xác suất một quan sát cụ thể bị bỏ lại xấp xỉ bao nhiêu?

**Bài 2 — Số quan sát khác nhau.** Với n=1.000 và bootstrap sample kích thước n, số quan sát gốc khác nhau kỳ vọng xấp xỉ bao nhiêu?

**Bài 3 — Kích thước bootstrap khác n.** Một bootstrap sample rút m=800 lần từ n=1.000 quan sát. Xác suất một quan sát cụ thể là OOB xấp xỉ bao nhiêu?

**Bài 4 — Số estimator OOB.** Có B=200 estimator và xác suất OOB mỗi estimator là 0,368. Một quan sát có trung bình bao nhiêu estimator OOB?

**Bài 5 — Variance của bagging.** Mỗi mô hình có variance 1, B=50 và tương quan cặp đôi trung bình ρ=0,1. Tính variance của trung bình mô hình.

**Bài 6 — Bias và variance.** Vì sao bagging nhiều cây nông không nhất thiết khắc phục được underfitting?

**Bài 7 — OOB và test.** Một nhóm dùng OOB score để thử 200 cấu hình rồi báo cấu hình tốt nhất. Vì sao vẫn nên giữ test độc lập?

**Bài 8 — Dữ liệu theo nhóm.** Mỗi khách hàng có 20 giao dịch. Vì sao bootstrap từng giao dịch và OOB theo dòng có thể đánh giá quá lạc quan khi mục tiêu là dự đoán khách hàng mới?

**Bài 9 — Tiền xử lý.** Vì sao fit StandardScaler trên toàn bộ train trước khi bagging có thể làm rò rỉ thông tin vào OOB? Nên đặt scaler ở đâu?

### Tự đối chiếu đáp án

1. \(P(OOB)=(1-1/1000)^{1000}\approx e^{-1}\approx0,3677\), tức khoảng **36,8%**.
2. \(1000[1-(1-1/1000)^{1000}]\approx632\) quan sát khác nhau.
3. \(P(OOB)=(1-1/1000)^{800}\approx e^{-0,8}\approx0,4493\), tức khoảng **44,9%**.
4. \(\mathbb E[B_i]=200\times0,368=73,6\), tức khoảng **74 estimator**.
5. \(\operatorname{Var}(\bar f)=0,1+(0,9/50)=0,118\).
6. Bagging chủ yếu giảm variance. Nếu cây nông đều thiếu khả năng biểu diễn cấu trúc, trung bình nhiều cây vẫn giữ bias cao.
7. Việc thử 200 cấu hình đã dùng OOB để lựa chọn và có thể overfit OOB score. Test độc lập giúp ước lượng cuối sau khi chốt cấu hình.
8. Giao dịch khác của cùng khách hàng có thể xuất hiện trong bootstrap sample của estimator đang dự đoán một giao dịch OOB. Mô hình gián tiếp nhìn thấy đặc điểm của khách hàng đó, trong khi mục tiêu là tổng quát hóa sang khách mới. Cần bootstrap/chia tập theo khách hàng.
9. Thống kê mean/scale đã dùng cả dòng sẽ được coi là OOB. Đặt scaler bên trong Pipeline của base estimator để nó chỉ fit trên bootstrap sample của estimator đó.

## Ghi nhớ

Bagging tạo nhiều mô hình trên các bootstrap sample rồi tổng hợp dự đoán để giảm variance, đặc biệt khi mô hình cơ sở không ổn định và lỗi giữa các mô hình không tương quan quá cao. Với n lần rút từ n quan sát, mỗi dòng có xác suất OOB xấp xỉ 36,8% cho một estimator; OOB prediction tổng hợp các estimator không huấn luyện trên dòng đó. OOB là ước lượng nội bộ hữu ích cho bagging, nhưng không thay thế test độc lập khi đã dùng OOB để lựa chọn nhiều cấu hình. Cần kiểm tra số phiếu OOB, metric theo lớp, cấu trúc nhóm/thời gian và leakage từ preprocessing trước khi tin vào kết quả.
