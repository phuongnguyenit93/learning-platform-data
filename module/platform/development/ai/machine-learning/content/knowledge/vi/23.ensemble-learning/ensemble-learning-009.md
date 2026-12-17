# Voting, blending và stacking với dự đoán out-of-fold

Một mô hình đơn lẻ có thể mạnh ở một số vùng dữ liệu nhưng yếu ở những vùng khác. Logistic Regression có thể ổn định khi quan hệ gần tuyến tính; Random Forest nắm bắt tương tác và ranh giới phi tuyến; Gradient Boosting có thể tập trung vào các mẫu khó. Nếu các mô hình mắc lỗi trên những quan sát khác nhau, kết hợp dự đoán có thể cải thiện chất lượng tổng thể.

**Voting, blending và stacking** là ba cách kết hợp mô hình phổ biến. Voting tổng hợp trực tiếp dự đoán của các mô hình cơ sở. Blending học cách kết hợp từ một tập holdout dành riêng. Stacking học mô hình tầng hai từ các dự đoán **out-of-fold (OOF)**, tức dự đoán trên những hàng mà mô hình cơ sở không được dùng để huấn luyện. OOF giúp tránh cho mô hình tầng hai học từ dự đoán lạc quan do in-sample.

Trong module **AI_MACHINE_LEARNING**, ta cần chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình, sau đó phân tích sai số và khả năng khái quát hóa. Bài học này trình bày cách xây dựng ensemble có kiểm soát, tránh leakage, chọn mô hình tầng hai và đánh giá lợi ích so với chi phí vận hành.

Sau bài học, bạn có thể:

- Giải thích voting, blending, stacking và vai trò của mô hình cơ sở/mô hình tầng hai.
- Phân biệt hard voting với soft voting và cách chọn trọng số.
- Giải thích vì sao các mô hình cơ sở cần có sai số bổ sung cho nhau.
- Tạo dự đoán OOF bằng cross-validation để huấn luyện meta-model.
- Phân biệt OOF prediction với dự đoán in-sample, validation và test.
- Triển khai stacking bằng StackingClassifier hoặc quy trình thủ công.
- Tránh leakage trong preprocessing, feature selection, calibration và chia tập theo nhóm/thời gian.
- Đánh giá ensemble bằng metric phù hợp, calibration, phân tích sai số và chi phí triển khai.

## 1. Vì sao kết hợp nhiều mô hình?

Giả sử ta dự đoán một học viên có hoàn thành hoạt động trong tuần tới hay không. Một hàng dữ liệu chứa số phiên học, số ngày hoạt động, độ trễ kể từ lần nộp bài gần nhất và tỷ lệ hoàn thành trước đó.

Ba mô hình có thể nhìn dữ liệu theo cách khác nhau:

- Logistic Regression học một ranh giới toàn cục, tuyến tính trong log-odds nếu không mở rộng đặc trưng.
- Random Forest kết hợp nhiều cây quyết định, có thể nắm bắt tương tác và ranh giới phi tuyến.
- Gradient Boosting xây dựng tuần tự các cây để sửa lỗi của tổ hợp hiện tại.

Nếu cả ba mô hình đều dự đoán đúng và sai trên cùng các hàng, kết hợp có thể không mang lại nhiều lợi ích. Ensemble hữu ích nhất khi các mô hình có năng lực dự đoán tốt và **không mắc cùng một loại lỗi trên cùng quan sát**.

### 1.1. Diversity: sự đa dạng của mô hình

Độ đa dạng không chỉ có nghĩa là dùng thuật toán khác nhau. Nó thể hiện ở việc các mô hình đưa ra dự đoán hoặc mắc lỗi khác nhau trên dữ liệu chưa thấy.

Một số nguồn tạo diversity:

- Thuật toán khác nhau: tuyến tính, cây, láng giềng, kernel.
- Cấu hình hoặc regularization khác nhau.
- Các mẫu bootstrap hoặc seed khác nhau.
- Những tập feature khác nhau được xác định hợp lệ trong quy trình huấn luyện.
- Cách biểu diễn dữ liệu hoặc giả định mô hình khác nhau.

Có thể đo tương quan giữa xác suất dự đoán, tương quan giữa residual hoặc tỷ lệ bất đồng nhãn. Với phân loại, nên xem những hàng mà một mô hình đúng còn mô hình khác sai. Tương quan dự đoán thấp không tự động có nghĩa ensemble tốt: một mô hình gần như ngẫu nhiên cũng có thể tạo dự đoán khác biệt.

### 1.2. Khi nào ensemble không giúp ích?

Kết hợp có thể không cải thiện nếu các mô hình cơ sở gần như giống nhau và sai cùng chỗ; một mô hình tốt hơn rõ rệt còn các mô hình khác chỉ thêm nhiễu; xác suất đầu vào không cùng ý nghĩa; hoặc validation quá nhỏ khiến trọng số/meta-model bị overfit. Lợi ích metric cũng cần đủ lớn để bù latency, bộ nhớ, triển khai và giám sát.

Vì vậy cần giữ một baseline đơn lẻ. So sánh ensemble với từng base model trên cùng split, cùng metric và cùng quy trình lựa chọn.

## 2. Voting: tổng hợp trực tiếp dự đoán

Voting là cách kết hợp đơn giản: mỗi mô hình cơ sở đưa ra dự đoán, sau đó hệ thống tổng hợp chúng mà không huấn luyện một meta-model riêng.

### 2.1. Hard voting

Với phân loại, mỗi mô hình bỏ phiếu bằng nhãn dự đoán. Lớp có nhiều phiếu nhất được chọn:

\[
\hat y(\mathbf{x})
=\operatorname{mode}
\left(
\hat y_1(\mathbf{x}),\ldots,\hat y_M(\mathbf{x})
\right).
\]

Ví dụ ba mô hình dự đoán:

| Mô hình | Nhãn dự đoán |
| --- | ---: |
| Logistic Regression | 1 |
| Random Forest | 0 |
| Gradient Boosting | 1 |

Hard voting chọn lớp 1 vì nhận được hai trong ba phiếu.

Ưu điểm là dễ triển khai, không đòi hỏi xác suất đã calibration và có thể kết hợp estimator chỉ cung cấp nhãn. Hạn chế là bỏ qua mức độ tự tin: dự đoán lớp 1 ở mức 0,51 có cùng một phiếu với dự đoán ở mức 0,99. Kết quả cũng có thể hòa phiếu; cách xử lý tie phụ thuộc thư viện và cấu hình.

### 2.2. Soft voting

Soft voting lấy trung bình xác suất của các mô hình rồi chọn lớp có xác suất tổng hợp cao nhất. Với phân loại nhị phân:

\[
\hat p(y=1\mid\mathbf{x})
=\frac{1}{M}\sum_{m=1}^{M}\hat p_m(y=1\mid\mathbf{x}).
\]

Ví dụ:

| Mô hình | Xác suất lớp 1 |
| --- | ---: |
| Logistic Regression | 0,80 |
| Random Forest | 0,60 |
| Gradient Boosting | 0,70 |
| **Trung bình** | **0,70** |

Soft voting chọn lớp 1 ở ngưỡng 0,5. Với nhiều lớp, lấy trung bình xác suất theo từng lớp rồi chọn lớp có xác suất trung bình lớn nhất.

Soft voting sử dụng nhiều thông tin hơn hard voting, nhưng yêu cầu các mô hình cung cấp xác suất và xác suất phải có ý nghĩa so sánh được. Nếu một mô hình quá tự tin, nó có thể kéo trung bình theo hướng không mong muốn.

### 2.3. Weighted voting

Không nhất thiết mọi mô hình có đóng góp ngang nhau. Với trọng số không âm \(w_m\):

\[
\hat p(y=1\mid\mathbf{x})
=
\frac{\sum_{m=1}^{M}w_m\hat p_m(y=1\mid\mathbf{x})}
{\sum_{m=1}^{M}w_m}.
\]

Nếu trọng số lần lượt là 2, 1, 1 cho Logistic Regression, Random Forest và Gradient Boosting, mô hình đầu tiên đóng góp một nửa tổng trọng số.

Trọng số phải được chọn trên validation hoặc trong cross-validation, không chọn bằng test cuối. Có thể bắt đầu với trọng số bằng nhau rồi chỉ tăng độ phức tạp khi kết quả ổn định qua nhiều fold. Trọng số lớn hơn không nhất thiết dành cho mô hình có accuracy cao nhất; một mô hình yếu hơn nhưng có lỗi bổ sung có thể giúp ensemble.

### 2.4. Calibration trước soft voting

Giả sử mô hình A thường dự đoán xác suất gần 0 hoặc 1, trong khi mô hình B đưa ra xác suất thận trọng hơn. Trung bình trực tiếp có thể bị mô hình A chi phối dù ranking của nó không tốt hơn.

Trước khi dùng soft voting, hãy đánh giá log loss, Brier score và reliability diagram của từng base model; kiểm tra calibration trên dữ liệu đại diện; nếu cần, fit calibrator bằng dữ liệu calibration riêng hoặc CV bên trong tập train; sau đó đánh giá lại ensemble trên validation/test độc lập.

Calibration không bảo đảm ensemble được calibration tự động. Trung bình các xác suất đã calibration vẫn cần được đánh giá như một mô hình mới.

## 3. Blending: học cách kết hợp trên một tập holdout

Blending dùng một phần dữ liệu huấn luyện làm **blend/holdout set** để tạo dự đoán cho mô hình tầng hai.

Quy trình cơ bản:

1. Chia dữ liệu phát triển thành base_train và blend_train.
2. Huấn luyện từng base model chỉ trên base_train.
3. Dự đoán xác suất trên blend_train.
4. Ghép các dự đoán thành ma trận đặc trưng tầng hai.
5. Huấn luyện meta-model trên ma trận này và nhãn của blend_train.
6. Khi suy luận, base models tạo dự đoán rồi meta-model tổng hợp.

### 3.1. Vì sao blending cần giữ base model đã fit trên base_train?

Meta-model được huấn luyện trên dự đoán từ các base model chỉ thấy base_train. Khi suy luận, cần tạo meta-feature theo cùng quy trình. Nếu sau đó fit lại base models trên toàn bộ dữ liệu (bao gồm cả blend holdout) mà vẫn giữ nguyên meta-model, phân phối dự đoán đầu vào của meta-model có thể thay đổi. Mức tự tin và sai số của base models đã khác.

Do đó, blending cơ bản giữ base models đã fit trên base_train cùng meta-model. Nếu muốn tận dụng toàn bộ dữ liệu để fit base models mà vẫn tạo meta-feature out-of-sample cho meta-model, stacking với OOF thường là lựa chọn phù hợp hơn.

### 3.2. Đánh đổi của blending

- Dễ hiểu và triển khai vì chỉ cần một holdout.
- Meta-model học từ dự đoán thực sự ngoài mẫu của base models.
- Một phần dữ liệu không được dùng để fit base models ban đầu.
- Kết quả có thể phụ thuộc mạnh vào cách chia holdout.
- Nếu holdout nhỏ, meta-model dễ overfit hoặc không học đủ các vùng xác suất.

Blending phù hợp khi dữ liệu đủ lớn để dành riêng một tập holdout có đại diện tốt. Với dữ liệu hạn chế, OOF stacking thường tận dụng dữ liệu hiệu quả hơn.

## 4. Stacking: dùng dự đoán out-of-fold để huấn luyện tầng hai

Stacking (stacked generalization) huấn luyện một mô hình tầng hai, gọi là **meta-model**, từ dự đoán ngoài mẫu của các base models. Thay vì chỉ dùng một holdout, stacking tạo dự đoán OOF cho các fold của tập train.

### 4.1. OOF prediction là gì?

Giả sử tập train có \(n\) hàng và chia thành \(K\) fold. Với mỗi fold:

- Huấn luyện base model trên \(K-1\) fold còn lại.
- Dự đoán trên fold bị giữ lại.
- Lưu dự đoán vào đúng vị trí của các hàng thuộc fold đó.

Sau K lượt, mỗi hàng train có một dự đoán được tạo bởi mô hình **không huấn luyện trên chính hàng ấy**.

Với base model \(m\), ta có vector dự đoán OOF:

\[
\mathbf{z}_m^{\mathrm{OOF}}
=
\left[
\hat p_m^{(-fold(i))}(y=1\mid\mathbf{x}_i)
\right]_{i=1}^{n}.
\]

Ký hiệu \((-fold(i))\) chỉ mô hình được fit mà không dùng fold chứa hàng \(i\).

Ghép các vector từ M base models thành ma trận meta-feature:

\[
Z_{\mathrm{OOF}}
=
\begin{bmatrix}
z_{11} & z_{12} & \cdots & z_{1M}\\
z_{21} & z_{22} & \cdots & z_{2M}\\
\vdots & \vdots & \ddots & \vdots\\
z_{n1} & z_{n2} & \cdots & z_{nM}
\end{bmatrix}.
\]

Mỗi hàng của Z_OOF tương ứng với một hàng train ban đầu; mỗi cột là dự đoán của một base model.

### 4.2. Vì sao không dùng dự đoán in-sample?

Nếu fit base model trên toàn bộ train rồi dự đoán lại chính train, các dự đoán thường lạc quan vì mô hình đã nhìn thấy nhãn của những hàng đó. Meta-model có thể học rằng một xác suất rất cao luôn đáng tin, trong khi đó chỉ là dấu hiệu base model ghi nhớ dữ liệu.

OOF giải quyết vấn đề này bằng cách tạo meta-feature từ quan sát chưa tham gia fit base model tương ứng. Đây là điểm cốt lõi của stacking.

OOF không có nghĩa dữ liệu hoàn toàn chưa từng xuất hiện ở bất kỳ bước nào: nhãn của một hàng vẫn được dùng để huấn luyện meta-model. Điều cần bảo đảm là **dự đoán đầu vào của meta-model cho hàng đó không đến từ base model đã fit trên hàng đó**.

### 4.3. Sau khi tạo OOF, fit lại base models trên toàn bộ train

Quy trình stacking tiêu chuẩn có hai trạng thái:

- Để huấn luyện meta-model: dùng dự đoán OOF từ các base model được fit trên từng fold train.
- Để suy luận dữ liệu mới: fit lại mỗi base model trên toàn bộ train, sau đó lấy dự đoán từ các model đầy đủ này làm đầu vào meta-model.

Meta-model được fit trên Z_OOF và nhãn train. Khi dự đoán, nó nhận vector dự đoán từ các base models đã fit trên toàn bộ train.

Có một khác biệt nhỏ về quy mô huấn luyện: mỗi mô hình tạo OOF được fit trên khoảng \((K-1)/K\) số hàng, còn base model dùng khi suy luận được fit trên toàn bộ train. Đây là quy trình chuẩn của stacking; cần đánh giá trên validation/test độc lập để kiểm tra mức chênh lệch này có ảnh hưởng đáng kể hay không.

### 4.4. Stacking không phải trung bình xác suất

Trong voting, cách kết hợp được định nghĩa sẵn bằng đa số phiếu hoặc trung bình có trọng số. Trong stacking, meta-model học cách kết hợp dự đoán:

\[
\hat p_{\mathrm{stack}}
=
g\left(
\hat p_1,\hat p_2,\ldots,\hat p_M
\right),
\]

trong đó g là meta-model, ví dụ Logistic Regression.

Meta-model có thể học rằng base model A đáng tin hơn trong một vùng xác suất; base model B bổ sung thông tin khi A không chắc chắn; hoặc hai base models thường mắc lỗi giống nhau nên không nên cộng hai tín hiệu như hai nguồn độc lập.

Meta-model đơn giản thường là lựa chọn tốt để bắt đầu. Nếu dùng cây sâu hoặc một mô hình tầng hai quá linh hoạt, nó có thể overfit ma trận OOF vốn chỉ có M cột.

## 5. So sánh voting, blending và stacking

| Tiêu chí | Voting | Blending | Stacking |
| --- | --- | --- | --- |
| Cách kết hợp | Trung bình/đa số phiếu, có thể gán trọng số | Meta-model học từ holdout predictions | Meta-model học từ OOF predictions |
| Tập huấn luyện meta | Không có | Holdout riêng | Các hàng train có OOF |
| Dữ liệu fit base ban đầu | Có thể dùng toàn bộ train | Chỉ base_train | Mỗi fold dùng phần train tương ứng |
| Hiệu quả dùng dữ liệu | Cao, không cần holdout meta | Thấp hơn do giữ holdout | Thường cao hơn blending |
| Độ phức tạp | Thấp | Trung bình | Cao hơn |
| Rủi ro chính | Xác suất không tương thích, thiếu diversity | Holdout nhỏ hoặc không đại diện | Leakage khi tạo OOF/split sai, meta-model overfit |
| Khi phù hợp | Muốn baseline ensemble đơn giản | Dữ liệu lớn, holdout đủ đại diện | Muốn học cách kết hợp và có thể tạo OOF đúng |

Cả blending và stacking đều cần dữ liệu meta-feature ngoài mẫu. Điểm khác biệt là blending dùng một holdout cố định, còn stacking dùng nhiều fold để mỗi hàng train nhận dự đoán OOF.

## 6. Quy trình OOF đúng và các nguồn leakage

### 6.1. Đặt preprocessing bên trong base pipeline

Mỗi fold phải fit imputer, scaler, encoder, feature selector và estimator chỉ trên phần train của fold. Không chuẩn hóa toàn bộ train trước khi tạo OOF rồi mới cross-validation, vì thống kê của fold validation đã ảnh hưởng tới feature của fold đó.

Tương tự, các bước sau cũng phải được đặt đúng bên trong fold:

- Target encoding hoặc feature selection dựa trên nhãn.
- Calibration của xác suất.
- Resampling/oversampling và class weighting được ước lượng từ dữ liệu.
- Chọn siêu tham số của base model.
- Feature construction có học tham số từ dữ liệu.

Pipeline của scikit-learn giúp đóng gói các bước này và cho phép cross-validation fit lại chúng trong từng fold.

### 6.2. Không tạo OOF từ cả train và test

Test cuối phải được giữ nguyên đến khi đã chọn xong base models, cách kết hợp, meta-model và threshold. OOF chỉ được tạo từ tập train/development.

Nếu đưa test vào quá trình chọn mô hình tầng hai, test không còn là đánh giá độc lập. Dù không trực tiếp fit base model trên nhãn test, việc xem điểm test nhiều lần rồi thay cấu hình vẫn gây leakage ở cấp độ quy trình lựa chọn.

### 6.3. Chọn fold theo đơn vị quan sát

Với các hàng độc lập và cùng phân phối, StratifiedKFold phù hợp cho phân loại. Nhưng dữ liệu thực tế có thể chứa nhiều snapshot của cùng entity hoặc có thứ tự thời gian.

- **Group split:** mọi hàng của cùng student_id phải nằm trong cùng một fold nếu mục tiêu là dự đoán cho entity mới.
- **Time split:** dự đoán fold validation bằng dữ liệu xảy ra trước fold đó; không để dữ liệu tương lai huấn luyện mô hình dự đoán quá khứ.
- **Group + time:** khi vừa cần tổng quát hóa cho nhóm mới vừa cần dự đoán tương lai, thiết kế split phải thỏa cả hai điều kiện.

cross_val_predict yêu cầu mỗi mẫu được dự đoán đúng một lần trong các test fold. TimeSeriesSplit thông thường không tạo test prediction cho các hàng ở giai đoạn đầu, nên không thể dùng trực tiếp như một CV partition đầy đủ cho cross_val_predict. Với dữ liệu thời gian, cần tạo OOF thủ công theo rolling/expanding window và chấp nhận một giai đoạn warm-up không có OOF, hoặc thiết kế một quy trình meta-training riêng. Không được dùng fold tương lai để dự đoán fold quá khứ chỉ nhằm có đủ OOF.

### 6.4. Meta-model cần được giữ đơn giản

Ma trận OOF thường chỉ có một vài cột dự đoán. Dùng Logistic Regression có regularization là baseline tốt. Meta-model quá linh hoạt có thể học nhiễu từ một số lượng feature nhỏ và số hàng hạn chế.

Nếu muốn thử nhiều cấu hình meta-model, hãy dùng validation hoặc nested CV trên tập train. Không chọn kiến trúc tầng hai dựa trên test cuối.

## 7. Thực hành scikit-learn: voting và stacking

Ví dụ dưới đây dùng dữ liệu phân loại giả lập. Các cột có tên gợi nhớ bài toán học tập, nhưng giá trị được sinh ngẫu nhiên và không phải dữ liệu học viên thật. Mục tiêu là minh họa đúng quy trình tạo ensemble.

### 7.1. Tạo dữ liệu và giữ test độc lập

```python
import numpy as np
import pandas as pd

from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split

X_array, y = make_classification(
    n_samples=2400,
    n_features=10,
    n_informative=5,
    n_redundant=2,
    n_repeated=0,
    n_classes=2,
    weights=[0.72, 0.28],
    class_sep=0.9,
    random_state=42,
)

feature_names = [
    "sessions_7d",
    "active_days_28d",
    "recency_days",
    "submission_ratio",
    "content_minutes",
    "course_difficulty",
    "prior_completion",
    "quiz_attempts",
    "forum_activity",
    "learning_streak",
]
X = pd.DataFrame(X_array, columns=feature_names)

X_train_valid, X_test, y_train_valid, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    stratify=y,
    random_state=42,
)

X_train, X_valid, y_train, y_valid = train_test_split(
    X_train_valid,
    y_train_valid,
    test_size=0.25,
    stratify=y_train_valid,
    random_state=43,
)
```

Tỷ lệ cuối cùng xấp xỉ 60% train, 20% validation và 20% test. Với dữ liệu lặp entity hoặc dữ liệu theo thời gian, thay random split bằng group/time split phù hợp với mục tiêu triển khai.

### 7.2. Khai báo base models

```python
from sklearn.base import clone
from sklearn.ensemble import (
    HistGradientBoostingClassifier,
    RandomForestClassifier,
)
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

base_estimators = [
    (
        "logistic",
        Pipeline(steps=[
            ("scaler", StandardScaler()),
            ("model", LogisticRegression(
                C=1.0,
                max_iter=2000,
                random_state=42,
            )),
        ]),
    ),
    (
        "random_forest",
        RandomForestClassifier(
            n_estimators=300,
            min_samples_leaf=3,
            n_jobs=1,
            random_state=42,
        ),
    ),
    (
        "hist_gradient_boosting",
        HistGradientBoostingClassifier(
            max_iter=150,
            learning_rate=0.08,
            l2_regularization=1.0,
            random_state=42,
        ),
    ),
]
```

Mỗi base model đều có predict_proba, cần thiết cho soft voting và ví dụ stacking bên dưới. Logistic Regression cần scaling; hai mô hình cây không cần scaling, vì vậy pipeline tiền xử lý được đặt riêng theo estimator. Trong bài toán thực tế, có thể dùng cùng schema đầu vào nhưng mỗi pipeline có bước biến đổi phù hợp với thuật toán, miễn mọi bước được fit bên trong CV.

### 7.3. Hard voting và soft voting

```python
from sklearn.ensemble import VotingClassifier

hard_voter = VotingClassifier(
    estimators=base_estimators,
    voting="hard",
    n_jobs=-1,
)

soft_voter = VotingClassifier(
    estimators=base_estimators,
    voting="soft",
    weights=[2, 1, 1],
    n_jobs=-1,
)

hard_voter.fit(X_train, y_train)
soft_voter.fit(X_train, y_train)

hard_valid_prediction = hard_voter.predict(X_valid)
soft_valid_probability = soft_voter.predict_proba(X_valid)[:, 1]
```

Hard voting tổng hợp nhãn. Soft voting lấy trung bình xác suất có trọng số, trong đó Logistic Regression có trọng số 2. Trọng số ở đây chỉ là cấu hình minh họa; phải chọn trên validation/CV và so sánh với trọng số bằng nhau.

### 7.4. Tạo OOF prediction cho stacking thủ công

Dùng cùng các fold cho tất cả base models. cross_val_predict sẽ clone estimator, fit trên các fold train và tạo dự đoán cho fold giữ lại.

```python
from sklearn.model_selection import StratifiedKFold, cross_val_predict

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

oof_columns = []

for name, estimator in base_estimators:
    oof_probability = cross_val_predict(
        estimator,
        X_train,
        y_train,
        cv=cv,
        method="predict_proba",
        n_jobs=-1,
    )
    oof_columns.append(oof_probability[:, 1])

Z_train_oof = np.column_stack(oof_columns)

print("OOF matrix shape:", Z_train_oof.shape)
```

Nếu train có n hàng và có M base models, ma trận có shape (n, M) trong bài toán nhị phân. Cột thứ m là xác suất lớp dương OOF của base model thứ m. Các hàng phải giữ đúng thứ tự với y_train.

### 7.5. Fit meta-model và base models cuối

```python
meta_model = LogisticRegression(
    C=1.0,
    max_iter=2000,
    random_state=42,
)
meta_model.fit(Z_train_oof, y_train)

# Fit lại mỗi base estimator trên toàn bộ X_train.
fitted_base_models = [
    (name, clone(estimator).fit(X_train, y_train))
    for name, estimator in base_estimators
]

# Tạo meta-features cho validation bằng các base models đã fit đầy đủ.
Z_valid = np.column_stack([
    estimator.predict_proba(X_valid)[:, 1]
    for _, estimator in fitted_base_models
])

stack_valid_probability = meta_model.predict_proba(Z_valid)[:, 1]
```

Meta-model chỉ nhìn thấy dự đoán OOF khi fit. Base models dùng cho validation/test được fit trên toàn bộ X_train. Không lấy dự đoán in-sample của các base models trên X_train để thay cho Z_train_oof.

### 7.6. Dùng StackingClassifier

Scikit-learn có StackingClassifier để thực hiện quy trình này. Estimator tầng hai được fit trên cross-validated predictions của các base estimators; các base estimators sau đó được fit trên toàn bộ dữ liệu huấn luyện để phục vụ suy luận.

```python
from sklearn.ensemble import StackingClassifier

stacking_model = StackingClassifier(
    estimators=base_estimators,
    final_estimator=LogisticRegression(
        C=1.0,
        max_iter=2000,
        random_state=42,
    ),
    stack_method="predict_proba",
    cv=StratifiedKFold(
        n_splits=5,
        shuffle=True,
        random_state=42,
    ),
    passthrough=False,
    n_jobs=-1,
)

stacking_model.fit(X_train, y_train)
stacking_valid_probability = stacking_model.predict_proba(X_valid)[:, 1]
```

passthrough=False nghĩa là meta-model chỉ nhận dự đoán từ base models. Nếu bật passthrough=True, đặc trưng gốc cũng được nối vào meta-feature matrix; khi đó meta-model có thêm thông tin nhưng nguy cơ overfit và độ phức tạp tăng. Cần đánh giá lựa chọn này trên validation.

Trong phân loại nhị phân, StackingClassifier với stack_method="predict_proba" loại một cột xác suất dư thừa của mỗi base estimator khi tạo meta-features, vì hai xác suất lớp cộng lại bằng 1. Với phân loại nhiều lớp, cấu trúc meta-feature sẽ có các cột xác suất tương ứng từng lớp.

### 7.7. So sánh metric trên validation và đánh giá test cuối

Xác suất và nhãn dự đoán trả lời những câu hỏi khác nhau. Ví dụ dưới đây dùng threshold 0,5 để minh họa; trong dự án, chọn threshold trên validation theo chi phí hoặc yêu cầu precision/recall đã xác định.

```python
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    f1_score,
    log_loss,
    precision_score,
    recall_score,
    roc_auc_score,
)

def probability_metrics(y_true, probability, threshold=0.5):
    prediction = (probability >= threshold).astype(int)
    return {
        "log_loss": log_loss(y_true, probability),
        "brier_score": brier_score_loss(y_true, probability),
        "roc_auc": roc_auc_score(y_true, probability),
        "average_precision": average_precision_score(y_true, probability),
        "accuracy": accuracy_score(y_true, prediction),
        "precision": precision_score(y_true, prediction, zero_division=0),
        "recall": recall_score(y_true, prediction, zero_division=0),
        "f1": f1_score(y_true, prediction, zero_division=0),
    }

validation_results = pd.DataFrame([
    probability_metrics(y_valid, soft_valid_probability),
    probability_metrics(y_valid, stack_valid_probability),
    probability_metrics(y_valid, stacking_valid_probability),
], index=["Soft voting", "Manual stacking", "StackingClassifier"])

print(validation_results)
```

Hard voting không cung cấp xác suất tổng hợp theo cùng cách soft voting; có thể đánh giá riêng bằng các metric nhãn như accuracy, precision, recall và F1:

```python
hard_metrics = {
    "accuracy": accuracy_score(y_valid, hard_valid_prediction),
    "precision": precision_score(
        y_valid, hard_valid_prediction, zero_division=0
    ),
    "recall": recall_score(
        y_valid, hard_valid_prediction, zero_division=0
    ),
    "f1": f1_score(y_valid, hard_valid_prediction, zero_division=0),
}
print(hard_metrics)
```

Sau khi chọn cách kết hợp và threshold bằng train/CV/validation, đánh giá trên test độc lập. Ví dụ dưới đây minh họa soft voting và StackingClassifier; các mô hình đã được fit trên X_train, không được fit lại bằng test:

```python
soft_test_probability = soft_voter.predict_proba(X_test)[:, 1]
stacking_test_probability = stacking_model.predict_proba(X_test)[:, 1]

test_results = pd.DataFrame([
    probability_metrics(y_test, soft_test_probability),
    probability_metrics(y_test, stacking_test_probability),
], index=["Soft voting", "StackingClassifier"])

print(test_results)
```

Không chọn trọng số, base models, meta-model hoặc threshold dựa trên kết quả test. Nếu cần huấn luyện lại trên train+validation để triển khai sau đánh giá, hãy xác định lại quy trình tạo OOF và threshold/calibration trước khi mở một test mới hoặc dùng một thiết kế đánh giá ngoài mẫu khác.

## 8. Blending bằng code: giữ đúng holdout

Ví dụ này minh họa blending như một phương án thay thế stacking. Ta chia X_train thành hai phần; base models chỉ fit trên X_base, meta-model chỉ học trên dự đoán của các base models tại X_blend.

```python
from sklearn.model_selection import train_test_split

X_base, X_blend, y_base, y_blend = train_test_split(
    X_train,
    y_train,
    test_size=0.25,
    stratify=y_train,
    random_state=44,
)

blend_base_models = [
    (name, clone(estimator).fit(X_base, y_base))
    for name, estimator in base_estimators
]

Z_blend = np.column_stack([
    estimator.predict_proba(X_blend)[:, 1]
    for _, estimator in blend_base_models
])

blend_meta_model = LogisticRegression(
    C=1.0,
    max_iter=2000,
    random_state=42,
)
blend_meta_model.fit(Z_blend, y_blend)

Z_valid_blend = np.column_stack([
    estimator.predict_proba(X_valid)[:, 1]
    for _, estimator in blend_base_models
])
blend_valid_probability = blend_meta_model.predict_proba(Z_valid_blend)[:, 1]
```

Khi dùng blending, giữ blend_base_models đã fit trên X_base cho cả validation và test. Không fit lại chúng trên X_train hoặc X_train + X_blend mà vẫn giữ meta-model cũ, vì phân phối meta-feature có thể đổi. Đánh giá blending trên cùng validation/test với voting và stacking để quyết định có đáng dùng hay không.

## 9. Chọn base models và meta-model

### 9.1. Bắt đầu từ các base models có chất lượng độc lập

Một base model quá yếu thường không giúp ích, trừ khi nó bổ sung tín hiệu có ích cho các mô hình khác. Hãy đo hiệu năng từng model trước khi kết hợp:

- ROC-AUC và average precision cho khả năng xếp hạng.
- Log loss và Brier score cho chất lượng xác suất.
- Precision, recall, F1 tại threshold phù hợp.
- Calibration theo nhóm và theo thời gian.
- Latency, memory và chi phí huấn luyện.

Không nên thêm mô hình chỉ để tăng số lượng thành viên. Mỗi thành viên cần có lý do: chất lượng độc lập, diversity hoặc yêu cầu vận hành.

### 9.2. Đo diversity của lỗi

Có thể tạo bảng đúng/sai cho từng mô hình trên cùng validation:

| Quan sát | Logistic | Random Forest | Boosting |
| --- | --- | --- | --- |
| A | Đúng | Đúng | Sai |
| B | Sai | Đúng | Đúng |
| C | Sai | Sai | Sai |
| D | Đúng | Sai | Đúng |

Hàng C cho thấy cả ba mô hình cùng mắc lỗi; thêm mô hình tương tự có thể không giải quyết được vấn đề. Hàng A và B cho thấy các mô hình có phần lỗi bổ sung, có thể tạo cơ hội cho ensemble.

Ngoài tỷ lệ lỗi, xem tương quan xác suất và các nhóm mà mô hình bất đồng. Diversity chỉ hữu ích khi các dự đoán bổ sung nhau và từng mô hình có chất lượng đủ tốt.

### 9.3. Meta-model nên đơn giản trước

Các lựa chọn thường gặp:

- Logistic Regression: gọn, regularized và dễ kiểm tra.
- Ridge/Linear model: phù hợp khi kết hợp điểm số liên tục trong bài toán hồi quy.
- Random Forest hoặc Gradient Boosting: linh hoạt hơn nhưng cần nhiều dữ liệu meta và regularization.

Với chỉ 3–5 base models, Logistic Regression thường là baseline hợp lý. Meta-model không nhất thiết cần feature selection phức tạp; số cột đầu vào nhỏ nên tránh dùng mô hình quá linh hoạt.

### 9.4. Có nên đưa feature gốc vào meta-model?

Stacking có thể dùng passthrough=True hoặc nối feature gốc vào ma trận OOF. Điều này cho phép tầng hai học tương tác giữa feature gốc và dự đoán base models.

Đánh đổi:

- Meta-model có thêm thông tin để sửa sai ở một số vùng.
- Số chiều tăng mạnh và nguy cơ overfit cao hơn.
- Preprocessing của feature gốc phải được fit đúng bên trong quy trình.
- Cần đủ dữ liệu và đánh giá bằng CV/validation độc lập.

Hãy thử passthrough=False trước, sau đó chỉ bật khi có bằng chứng cải thiện ổn định.

## 10. Stacking với hồi quy và phân loại nhiều lớp

### 10.1. Hồi quy

Trong hồi quy, base models trả về giá trị dự đoán liên tục. Ma trận OOF có một cột cho mỗi base regressor:

\[
Z_{\mathrm{OOF}}=
\begin{bmatrix}
\hat y_{11}^{\mathrm{OOF}} & \cdots & \hat y_{1M}^{\mathrm{OOF}}\\
\vdots & \ddots & \vdots\\
\hat y_{n1}^{\mathrm{OOF}} & \cdots & \hat y_{nM}^{\mathrm{OOF}}
\end{bmatrix}.
\]

Meta-regressor học cách kết hợp các dự đoán này. Metric có thể là MAE, RMSE hoặc một loss phù hợp với nghiệp vụ. Cần bảo đảm các dự đoán được tạo theo đúng split và không dùng giá trị target của chính hàng để fit base model tạo dự đoán.

### 10.2. Phân loại nhiều lớp

Với C lớp, mỗi base classifier có thể cung cấp C xác suất. Meta-feature matrix có thể chứa các xác suất theo lớp của từng base model. Phải bảo đảm thứ tự lớp thống nhất giữa các model; không ghép cột chỉ dựa trên vị trí nếu classes_ khác thứ tự.

Trong scikit-learn, StackingClassifier xử lý cách ghép xác suất theo lớp. Nếu tự tạo OOF, hãy ánh xạ từng cột theo estimator.classes_ và một danh sách lớp chuẩn. Với bài toán nhị phân, có thể dùng xác suất lớp dương làm một cột cho mỗi base model.

### 10.3. Base model không có predict_proba

Có thể dùng decision_function hoặc predict làm meta-feature nếu thích hợp. Tuy nhiên, các điểm số này có thang đo khác nhau giữa mô hình; meta-model có thể cần scaling và phải được đánh giá kỹ. Nếu cần soft voting, base models phải cung cấp xác suất tương thích hoặc được calibration trước khi tổng hợp.

## 11. Đánh giá và triển khai ensemble

### 11.1. So sánh với baseline trên cùng test

Báo cáo tối thiểu:

- Từng base model.
- Hard voting.
- Soft voting (uniform và weighted nếu có).
- Blending nếu đã thử.
- Stacking.

Giữ nguyên test set và metric. Nếu thử nhiều cấu hình trên validation, hãy ghi rõ quy trình chọn cấu hình. Khi chênh lệch nhỏ, dùng paired bootstrap hoặc repeated CV để đánh giá độ bất định của mức cải thiện.

### 11.2. Đánh giá calibration và threshold

Ensemble là một mô hình mới. Không thừa kế calibration của base models. Cần kiểm tra reliability diagram, log loss, Brier score, calibration theo nhóm/cohort, precision/recall tại threshold phục vụ quyết định và tác động của class prevalence/drift.

Threshold và calibrator cần được fit trên dữ liệu validation/calibration riêng, không dùng test cuối. Nếu triển khai theo xác suất, lưu cả phiên bản base models, meta-model, calibrator và quy tắc threshold.

### 11.3. Chi phí và độ trễ

Một ensemble phải gọi nhiều base models. Latency có thể gần với thời gian của base model chậm nhất nếu chạy song song, hoặc gần tổng thời gian nếu chạy tuần tự, cộng chi phí tổng hợp/meta-model.

Cần đo p50/p95/p99 latency dưới tải thực tế, throughput, memory của toàn bộ base models và index, thời gian huấn luyện/tái huấn luyện, kích thước artifact và khả năng rollback đồng bộ tất cả thành viên.

Nếu stacking chỉ cải thiện metric rất nhỏ nhưng làm tăng đáng kể độ trễ và độ phức tạp, voting hoặc một base model tốt có thể là lựa chọn hợp lý hơn.

### 11.4. Giám sát sau triển khai

Theo dõi từng base model và ensemble:

- Feature freshness, schema và missing rate.
- Phân phối xác suất của từng base model.
- Mức độ bất đồng giữa base models.
- Calibration và metric khi nhãn trưởng thành.
- Tỷ lệ request lỗi hoặc thiếu dự đoán từ một thành viên.
- Latency và tài nguyên theo từng phiên bản.

Một base model bị lỗi hoặc thay đổi phiên bản có thể làm meta-feature distribution khác với lúc meta-model được huấn luyện. Khi cập nhật một base model, cần đánh giá lại toàn bộ ensemble; không thay một thành viên độc lập rồi giả định meta-model cũ vẫn tương thích.

## 12. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Huấn luyện meta-model trên dự đoán in-sample | Base predictions quá lạc quan, meta-model học sai | Dùng OOF hoặc blend holdout |
| Tạo OOF trước khi tách test | Dữ liệu test tham gia lựa chọn/huấn luyện | Chỉ tạo OOF từ train |
| Fit scaler/selector trên toàn bộ train trước CV | Fold validation ảnh hưởng preprocessing | Đặt bước đó trong pipeline |
| Dùng random K-fold cho snapshot cùng entity | Entity leakage giữa các fold | Group split theo entity |
| Dùng fold tương lai dự đoán quá khứ | Leakage thời gian | Rolling/expanding time folds |
| Fit lại base models full data sau blending nhưng giữ meta cũ | Meta-feature distribution thay đổi | Giữ base models trên base_train hoặc chuyển sang stacking OOF |
| Soft vote xác suất chưa tương thích | Một model quá tự tin có thể chi phối | Kiểm tra/calibrate từng model và ensemble |
| Meta-model quá phức tạp | Overfit OOF matrix | Bắt đầu bằng Logistic/Ridge regularized |
| Chọn trọng số bằng test | Overfit tập test | Chọn trên validation/CV |
| Chỉ báo metric tổng thể | Che giấu nhóm yếu hoặc xác suất kém | Phân tích theo nhóm, calibration và chi phí |
| Cập nhật một base model mà không đánh giá lại meta-model | Meta-feature distribution không còn giống lúc train | Version hóa và kiểm thử lại toàn ensemble |

## 13. Bài tập thực hành

### Bài 1 — Hard và soft voting

Ba mô hình dự đoán xác suất lớp 1 lần lượt là 0,51; 0,49; 0,95. Với threshold 0,5:

**Yêu cầu:**

1. Hard voting chọn lớp nào?
2. Soft voting đều cho xác suất lớp 1 bao nhiêu và chọn lớp nào?
3. Nếu mô hình thứ ba thường quá tự tin và calibration kém, soft voting có thể gặp vấn đề gì?

### Bài 2 — Tạo OOF

Tập train có 1.000 hàng, chia 5 fold. Có ba base models, mỗi model trả một xác suất lớp dương.

**Yêu cầu:**

1. Mỗi hàng nhận bao nhiêu dự đoán OOF từ mỗi base model?
2. Kích thước ma trận OOF nhị phân là bao nhiêu?
3. Vì sao không thể dùng dự đoán in-sample của ba base models để huấn luyện meta-model?

### Bài 3 — Phân biệt blending và stacking

Một nhóm dành 20% train làm blend holdout, fit base models trên 80% còn lại và fit meta-model trên dự đoán holdout. Sau đó nhóm fit lại base models trên toàn bộ train nhưng giữ meta-model cũ.

**Yêu cầu:** Chỉ ra rủi ro. Nêu hai cách tổ chức quy trình đúng.

### Bài 4 — Chọn split cho OOF

Một học viên có 12 snapshot theo tháng. Mục tiêu là dự đoán tháng tiếp theo cho học viên hiện tại. Một nhóm dùng StratifiedKFold ngẫu nhiên để tạo OOF.

**Yêu cầu:**

1. Vì sao cách chia này có thể gây leakage?
2. Thiết kế nguyên tắc rolling/expanding OOF phù hợp.
3. Điều gì xảy ra với các tháng đầu chưa có lịch sử đủ để dự đoán OOF?

### Bài 5 — Ensemble có thực sự tốt hơn?

Soft voting tăng ROC-AUC từ 0,84 lên 0,845 nhưng log loss xấu hơn, p95 latency tăng gấp đôi và calibration kém hơn ở nhóm học viên mới.

**Yêu cầu:** Có nên triển khai ngay không? Đề xuất các kiểm tra và phương án tiếp theo.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1:**

1. Nhãn hard vote lần lượt là 1, 0, 1 nên chọn lớp 1.
2. Xác suất soft vote là \((0,51+0,49+0,95)/3=0,65\), chọn lớp 1.
3. Mô hình thứ ba kéo trung bình lên mạnh dù xác suất không đáng tin; cần kiểm tra calibration và thử hiệu chỉnh hoặc trọng số được chọn trên validation.

**Bài 2:**

1. Mỗi hàng nhận đúng một dự đoán OOF từ mỗi base model.
2. Ma trận có kích thước \(1000\times3\).
3. Dự đoán in-sample được tạo từ model đã thấy hàng và nhãn đó, thường lạc quan hơn dự đoán ngoài mẫu; meta-model sẽ học quan hệ không phản ánh serving.

**Bài 3:** Khi refit base models trên toàn bộ train, chúng đã nhìn thấy cả blend holdout nên phân phối dự đoán có thể khác với dữ liệu mà meta-model từng học. Hai cách đúng: giữ nguyên base models fit trên 80% base_train cùng meta-model; hoặc dùng stacking với OOF từ các fold của toàn bộ train rồi fit base models cuối trên toàn bộ train.

**Bài 4:** Random folds có thể để snapshot tương lai của cùng học viên nằm trong fold train khi dự đoán snapshot quá khứ, làm lộ thông tin thời gian và entity. Dùng expanding window: huấn luyện trên các tháng trước, dự đoán tháng kế tiếp hoặc một block tương lai; lặp dần theo thời gian. Các tháng đầu chưa có đủ lịch sử làm warm-up và không có OOF; không tạo dự đoán giả bằng cách dùng dữ liệu tương lai.

**Bài 5:** Chưa đủ bằng chứng để triển khai. Cần kiểm tra paired uncertainty của chênh lệch AUC, log loss/Brier, calibration theo nhóm, threshold và chi phí can thiệp; đo latency/throughput dưới tải. Có thể thử hiệu chỉnh xác suất, điều chỉnh trọng số, bỏ thành viên gây lỗi, dùng blending/stacking hoặc giữ base model nếu lợi ích không bù chi phí. Mọi thay đổi cần đánh giá trên validation và test độc lập.

</details>

## 14. Bảng kiểm trước khi phát hành ensemble

- [ ] Đã đánh giá từng base model trên cùng split và metric.
- [ ] Các base models có chất lượng và diversity lỗi đủ hữu ích.
- [ ] Hard/soft voting được chọn theo loại đầu ra và calibration.
- [ ] Trọng số voting được chọn trên train/CV/validation, không dùng test.
- [ ] Blending dùng holdout riêng và giữ đúng base models tương thích với meta-model.
- [ ] Stacking dùng OOF predictions; mỗi hàng train được dự đoán bởi base model không fit trên hàng đó.
- [ ] OOF chỉ được tạo từ train, test được giữ độc lập.
- [ ] Preprocessing, feature selection, target encoding và calibration nằm trong đúng fold.
- [ ] Split theo group/time phản ánh đúng đơn vị và thời điểm triển khai.
- [ ] Với time split, OOF không dùng dữ liệu tương lai để dự đoán quá khứ.
- [ ] Meta-model có độ phức tạp phù hợp với kích thước OOF matrix.
- [ ] Đã đánh giá log loss, Brier, ROC-AUC/AP và metric theo threshold.
- [ ] Đã kiểm tra calibration và hiệu năng theo nhóm.
- [ ] Đã đo latency, throughput, memory và chi phí tái huấn luyện.
- [ ] Version của base models, meta-model, calibrator và threshold được liên kết.
- [ ] Có kế hoạch đánh giá lại toàn ensemble khi thay đổi một base model.

**Ghi nhớ:** Voting kết hợp trực tiếp nhãn hoặc xác suất; blending học cách kết hợp từ một holdout; stacking học từ dự đoán OOF để mỗi hàng train nhận meta-feature ngoài mẫu. Dự đoán in-sample không phù hợp để huấn luyện meta-model vì base models đã thấy chính các hàng đó. Hãy tạo OOF chỉ trong train, chọn split đúng nhóm/thời gian, giữ test độc lập và đánh giá cả chất lượng xác suất lẫn chi phí vận hành. Ensemble chỉ đáng dùng khi các mô hình bổ sung cho nhau và lợi ích được xác nhận ngoài mẫu.

