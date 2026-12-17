# Learning curve để chẩn đoán thiếu dữ liệu hoặc thiếu năng lực mô hình

Khi một mô hình dự đoán chưa tốt, ta thường đặt hai câu hỏi: mô hình có cần thêm dữ liệu huấn luyện hay cần một mô hình đủ khả năng biểu diễn quan hệ phức tạp hơn? Chỉ nhìn một con số accuracy hoặc loss trên tập test thường không trả lời được câu hỏi này.

**Learning curve (đường cong học tập)** cho biết hiệu năng của mô hình thay đổi thế nào khi số lượng mẫu huấn luyện tăng lên. Bằng cách vẽ đồng thời lỗi trên tập huấn luyện và tập validation theo kích thước dữ liệu, ta có thể nhận biết dấu hiệu thiếu năng lực mô hình (high bias/underfitting), phương sai cao (high variance/overfitting) và khả năng cải thiện khi thu thập thêm dữ liệu.

Bài học thuộc chương **Khả năng khái quát** của module **AI_MACHINE_LEARNING**. Module tập trung chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Learning curve là công cụ chẩn đoán giúp quyết định nên cải thiện dữ liệu, đặc trưng, năng lực mô hình hay quy trình huấn luyện.

Sau bài học, bạn có thể:

- Giải thích learning curve và cách đọc trục dữ liệu, trục lỗi.
- Phân biệt đường cong lỗi train với lỗi validation.
- Nhận biết dấu hiệu high bias và high variance.
- Đánh giá liệu thêm dữ liệu có khả năng cải thiện mô hình hay không.
- Phân biệt learning curve với validation curve.
- Thiết kế phép thử tăng dần kích thước tập huấn luyện mà không làm rò rỉ dữ liệu.
- Vẽ learning curve bằng scikit-learn và Matplotlib.
- Đọc độ bất định giữa các fold và tránh kết luận từ một đường cong nhiễu.
- Kết hợp learning curve với kiểm tra chất lượng dữ liệu, đặc trưng và tối ưu.
- Đề xuất bước tiếp theo dựa trên bằng chứng thay vì chỉ tăng độ phức tạp mô hình.

## 1. Learning curve là gì?

Learning curve mô tả mối quan hệ giữa số lượng mẫu dùng để huấn luyện và hiệu năng của mô hình. Ta thường vẽ hai đường:

- **Training curve:** lỗi hoặc điểm số đo trên chính phần dữ liệu đã dùng để fit mô hình.
- **Validation score/error:** lỗi hoặc điểm số đo trên dữ liệu chưa tham gia fit trong lần huấn luyện đó.

Gọi m là số mẫu huấn luyện và \(E_{train}(m)\), \(E_{val}(m)\) lần lượt là lỗi train và validation:

$$
E_{train}(m),\qquad E_{val}(m).
$$

Khi dùng loss, giá trị thấp hơn là tốt hơn. Nếu dùng score như accuracy hoặc F1, giá trị cao hơn là tốt hơn; cần thống nhất chiều diễn giải trước khi đọc biểu đồ.

Một learning curve điển hình dùng nhiều kích thước tập train, chẳng hạn 10%, 20%, ..., 100% dữ liệu huấn luyện. Với mỗi kích thước, mô hình được fit lại và đánh giá trên một phần validation chưa được dùng để fit.

### 1.1. Vì sao cần cả hai đường?

Training error cho biết mô hình có khớp được dữ liệu đã thấy hay không. Validation error cho biết khả năng khái quát hóa sang mẫu chưa thấy.

Nếu chỉ nhìn training error, một mô hình ghi nhớ dữ liệu có thể trông rất tốt nhưng dự đoán kém trên dữ liệu mới. Nếu chỉ nhìn validation error, ta khó phân biệt mô hình chưa đủ năng lực với mô hình có phương sai cao.

Khoảng cách giữa hai đường (generalization gap) là một tín hiệu quan trọng:

$$
\operatorname{Gap}(m)=E_{val}(m)-E_{train}(m).
$$

Với lỗi, gap dương lớn thường gợi ý mô hình đang khớp train tốt hơn nhiều so với validation. Tuy nhiên, phải xem thêm độ lớn tuyệt đối của từng lỗi và độ bất định của phép đo.

## 2. Cách tạo learning curve đúng

Giả sử dữ liệu được chia thành:

- Train: dùng để fit mô hình.
- Validation: dùng để đánh giá khi chọn mô hình và siêu tham số.
- Test: giữ riêng để đánh giá cuối cùng sau khi đã khóa quy trình.

Khi tạo learning curve, ta chỉ tăng số mẫu trong phần train. Tập validation được giữ độc lập trong mỗi lần fit hoặc được tạo bằng cross-validation theo một quy trình nhất quán.

### 2.1. Các kích thước mẫu

Ví dụ có 8.000 mẫu train. Ta có thể thử các kích thước:

| Tỷ lệ train | Số mẫu |
| ---: | ---: |
| 10% | 800 |
| 20% | 1.600 |
| 40% | 3.200 |
| 60% | 4.800 |
| 80% | 6.400 |
| 100% | 8.000 |

Ở mỗi kích thước, mô hình được huấn luyện lại từ đầu trên phần dữ liệu tương ứng. Không được lấy validation hoặc test để bù số mẫu train.

### 2.2. Giữ validation độc lập

Nếu dùng một holdout validation cố định, cùng một tập validation được dùng để đánh giá tất cả kích thước train. Điều này giúp so sánh các điểm trên đường cong dễ hơn.

Nếu dùng cross-validation, mỗi fold tạo một tập train và validation riêng. Kết quả ở một kích thước là trung bình trên các fold, kèm độ lệch chuẩn hoặc khoảng tin cậy.

### 2.3. Pipeline tiền xử lý

Mọi bước học từ dữ liệu như imputation, scaling, feature selection và dimensionality reduction phải được fit bên trong từng tập train/fold. Nếu chuẩn hóa hoặc chọn đặc trưng trước khi chia fold bằng toàn bộ dữ liệu, thông tin validation có thể lọt vào quá trình huấn luyện và làm learning curve lạc quan giả tạo.

## 3. Hình dạng learning curve thường gặp

Với loss, một xu hướng thường thấy là:

- Training error có thể thấp ở tập nhỏ vì mô hình dễ khớp một lượng mẫu hạn chế; khi thêm mẫu đa dạng và khó hơn, nó có thể tăng.
- Validation error thường bắt đầu cao và giảm khi mô hình được học từ nhiều dữ liệu hơn.
- Hai đường có thể dần tiến gần nhau khi lượng dữ liệu tăng.

Đây là xu hướng trực giác, không phải định luật bắt buộc. Lấy mẫu ngẫu nhiên, tối ưu ngẫu nhiên, regularization và độ khó khác nhau giữa các tập con có thể khiến đường cong dao động hoặc không đơn điệu.

### 3.1. Minh họa định tính

~~~text
Lỗi
 ^
 |  Validation  \________
 |               \       \__
 |  Training  ___/------------
 |
 +----------------------------> Số mẫu train
~~~

Hình trên chỉ minh họa ý tưởng hai đường có thể tiến gần nhau. Trong dữ liệu thật, vị trí, độ dốc và khoảng cách giữa chúng phụ thuộc bài toán, metric, mô hình và cách chia tập.

## 4. Chẩn đoán thiếu năng lực mô hình (high bias)

High bias thường biểu hiện khi cả training error và validation error đều cao, đồng thời hai đường khá gần nhau sau khi đã có đủ dữ liệu.

Mô hình không khớp tốt ngay cả trên dữ liệu huấn luyện. Thêm nhiều mẫu cùng phân phối thường không giải quyết được hạn chế biểu diễn chính.

Ví dụ:

| Số mẫu train | Train error | Validation error |
| ---: | ---: | ---: |
| 500 | 0,31 | 0,34 |
| 1.000 | 0,30 | 0,33 |
| 2.000 | 0,29 | 0,32 |
| 4.000 | 0,29 | 0,32 |

Hai đường gần nhau và lỗi vẫn cao. Đây là dấu hiệu có thể thiếu năng lực mô hình, đặc trưng chưa đủ thông tin hoặc quá trình tối ưu chưa đạt nghiệm tốt.

### 4.1. Hành động phù hợp

- Thử mô hình có khả năng biểu diễn cao hơn.
- Bổ sung đặc trưng có ý nghĩa hoặc biểu diễn dữ liệu tốt hơn.
- Giảm regularization nếu đang phạt quá mạnh.
- Kiểm tra under-training: tăng số vòng lặp, điều chỉnh learning rate hoặc solver.
- Kiểm tra nhãn, metric và mức nhiễu không thể tránh khỏi.

Không nên kết luận “cần mô hình phức tạp hơn” chỉ từ hai đường cao. Trước hết cần xác nhận pipeline và optimizer hoạt động đúng, và mô hình đã được huấn luyện đủ.

## 5. Chẩn đoán phương sai cao (high variance)

High variance thường biểu hiện khi training error thấp nhưng validation error cao, tạo khoảng cách lớn giữa hai đường.

Mô hình khớp rất tốt dữ liệu đã thấy nhưng không tổng quát hóa tốt sang dữ liệu mới. Đây là dấu hiệu thường gặp của overfitting.

Ví dụ:

| Số mẫu train | Train error | Validation error |
| ---: | ---: | ---: |
| 500 | 0,03 | 0,34 |
| 1.000 | 0,06 | 0,27 |
| 2.000 | 0,09 | 0,20 |
| 4.000 | 0,12 | 0,16 |

Training error tăng nhẹ khi thêm dữ liệu, nhưng validation error giảm và gap thu hẹp. Mô hình có thể hưởng lợi từ thêm dữ liệu.

### 5.1. Hành động phù hợp

- Thu thập thêm dữ liệu đại diện và đúng phân phối triển khai.
- Tăng regularization.
- Giảm độ phức tạp hoặc giới hạn độ sâu/số tham số.
- Dùng data augmentation hợp lệ với miền dữ liệu.
- Loại bỏ đặc trưng gây nhiễu hoặc kiểm tra feature leakage.
- Dùng cross-validation và kiểm tra độ ổn định qua nhiều lần chia.

Nếu validation error giảm rõ rệt khi tăng m, thêm dữ liệu là hướng có cơ sở. Nếu validation error đã phẳng và vẫn cao, cần xem lại biểu diễn, mô hình hoặc chất lượng nhãn thay vì tiếp tục thu thập dữ liệu vô hạn.

## 6. Đọc khoảng cách và mức lỗi tuyệt đối

Không thể chẩn đoán chỉ dựa vào khoảng cách giữa hai đường. Cần xem đồng thời:

1. Training error cao hay thấp?
2. Validation error cao hay thấp so với yêu cầu nghiệp vụ?
3. Gap lớn hay nhỏ?
4. Validation error còn giảm khi thêm dữ liệu hay đã bão hòa?
5. Độ lệch chuẩn giữa các fold có lớn không?

Bảng định hướng:

| Training error | Validation error | Gap | Diễn giải ban đầu |
| --- | --- | --- | --- |
| Cao | Cao, gần train | Nhỏ | Có thể high bias, thiếu đặc trưng hoặc tối ưu chưa đủ |
| Thấp | Cao | Lớn | Có thể high variance/overfitting hoặc leakage/shift |
| Thấp | Thấp | Nhỏ | Có thể mô hình đã phù hợp |
| Cao | Cao | Lớn | Cần xem độ khó mẫu, chia tập, nhiễu và tính ổn định; không đủ để kết luận một nguyên nhân |

“Cao” và “thấp” phải được xác định theo baseline, yêu cầu bài toán và metric phù hợp, không có ngưỡng chung cho mọi bài toán.

## 7. Khi nào nên thu thập thêm dữ liệu?

Learning curve hữu ích nhất khi ta cần dự đoán lợi ích biên của dữ liệu mới.

### 7.1. Validation error còn giảm rõ rệt

Nếu validation error tiếp tục giảm khi m tăng và gap thu hẹp, thêm dữ liệu cùng phân phối có khả năng cải thiện. Nên ước lượng chi phí gán nhãn và mức cải thiện kỳ vọng để quyết định quy mô thu thập.

### 7.2. Validation error đã phẳng

Nếu validation error gần như không giảm ở các kích thước lớn hơn, dữ liệu mới tương tự có thể đem lại lợi ích nhỏ. Hãy xem lại:

- Mô hình có đủ năng lực biểu diễn không?
- Đặc trưng có giữ thông tin cần thiết không?
- Nhãn có sai hoặc không nhất quán không?
- Có giới hạn hiệu năng do nhiễu hoặc tính bất định vốn có?
- Phân phối train và validation có khác nhau?

### 7.3. Training error cũng cao

Nếu train và validation cùng cao, việc chỉ tăng dữ liệu thường không phải thử nghiệm đầu tiên. Cần xác minh mô hình đã hội tụ, sau đó thử năng lực mô hình, đặc trưng và regularization.

### 7.4. Dữ liệu mới không đại diện

Thêm nhiều mẫu nhưng tập trung vào một nhóm dễ hoặc một miền con không đại diện có thể làm learning curve đẹp hơn mà không cải thiện hiệu năng thực tế. Dữ liệu bổ sung cần phản ánh nhóm người dùng, điều kiện vận hành và các trường hợp khó trong môi trường triển khai.

## 8. Learning curve và validation curve khác nhau

Hai biểu đồ này trả lời hai câu hỏi khác nhau:

| Công cụ | Trục ngang | Câu hỏi |
| --- | --- | --- |
| Learning curve | Số lượng mẫu train | Thêm dữ liệu có cải thiện hiệu năng không? |
| Validation curve | Giá trị một siêu tham số | Thay đổi độ phức tạp/regularization ảnh hưởng thế nào? |

Ví dụ:

- Learning curve: thay đổi số mẫu train từ 500 đến 8.000, giữ cấu hình mô hình cố định.
- Validation curve: giữ quy trình chia dữ liệu, thay đổi C của Logistic Regression hoặc max_depth của Decision Tree.

Nếu learning curve cho thấy high bias, validation curve theo độ phức tạp có thể giúp tìm cấu hình đủ mạnh hơn. Nếu learning curve cho thấy high variance, validation curve theo regularization có thể giúp tìm mức phạt phù hợp.

Không nên thay đồng thời cả số mẫu, kiến trúc và regularization rồi gọi kết quả là một learning curve, vì sẽ khó xác định yếu tố nào gây ra thay đổi.

## 9. Tạo learning curve bằng scikit-learn

Hàm `learning_curve` trong scikit-learn tự động huấn luyện trên nhiều kích thước tập train và đánh giá trên các fold. Ví dụ sau dùng phân loại nhị phân, pipeline chuẩn hóa và Logistic Regression. Ta dùng negative log-loss để chuyển thành lỗi dương sau khi lấy kết quả.

### 9.1. Chuẩn bị estimator và cross-validation

~~~python
import numpy as np
import matplotlib.pyplot as plt

from sklearn.datasets import make_classification
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import (
    StratifiedKFold,
    learning_curve,
)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

X, y = make_classification(
    n_samples=3000,
    n_features=20,
    n_informative=8,
    n_redundant=4,
    class_sep=1.0,
    random_state=42,
)

estimator = make_pipeline(
    StandardScaler(),
    LogisticRegression(max_iter=2000, C=1.0),
)

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)
~~~

Pipeline bảo đảm StandardScaler được fit riêng trên phần train của từng fold. Nếu scale X trước khi cross-validation, thống kê từ validation fold có thể lọt vào quá trình fit scaler.

### 9.2. Tính learning curve

~~~python
train_sizes, train_scores, valid_scores = learning_curve(
    estimator=estimator,
    X=X,
    y=y,
    train_sizes=np.linspace(0.1, 1.0, 8),
    cv=cv,
    scoring="neg_log_loss",
    n_jobs=-1,
)

# scoring="neg_log_loss" trả về số âm vì sklearn tối đa hóa score.
# Đổi dấu để biểu diễn loss dương, thấp hơn là tốt hơn.
train_errors = -train_scores
valid_errors = -valid_scores

train_mean = train_errors.mean(axis=1)
train_std = train_errors.std(axis=1)
valid_mean = valid_errors.mean(axis=1)
valid_std = valid_errors.std(axis=1)
~~~

Mỗi hàng của train_scores/valid_scores tương ứng một kích thước tập train; mỗi cột tương ứng một fold. Trung bình mô tả xu hướng trung tâm, độ lệch chuẩn cho biết mức dao động giữa các fold.

### 9.3. Vẽ hai đường và vùng dao động

~~~python
plt.figure(figsize=(8, 5))

plt.plot(
    train_sizes,
    train_mean,
    marker="o",
    label="Training loss",
)
plt.fill_between(
    train_sizes,
    train_mean - train_std,
    train_mean + train_std,
    alpha=0.15,
)

plt.plot(
    train_sizes,
    valid_mean,
    marker="o",
    label="Validation loss",
)
plt.fill_between(
    train_sizes,
    valid_mean - valid_std,
    valid_mean + valid_std,
    alpha=0.15,
)

plt.xlabel("Number of training samples")
plt.ylabel("Log loss")
plt.title("Learning curve")
plt.legend()
plt.grid(True)
plt.tight_layout()
plt.show()
~~~

Đọc biểu đồ bằng cách quan sát mức lỗi cuối, khoảng cách hai đường, độ dốc của validation loss và vùng dao động. Một vùng rộng cho thấy kết quả nhạy với cách chia fold hoặc dữ liệu có biến thiên lớn.

## 10. Cách thiết kế phép thử đáng tin cậy

### 10.1. Giữ metric nhất quán

Không so sánh training accuracy với validation log-loss. Cả hai đường phải dùng cùng metric và cùng chiều tốt/xấu. Với bài toán mất cân bằng, có thể chọn macro-F1, balanced accuracy, PR-AUC hoặc log-loss tùy mục tiêu.

### 10.2. Stratified, grouped và time-aware split

- Classification mất cân bằng: dùng StratifiedKFold để giữ tỷ lệ lớp tương đối ổn định.
- Dữ liệu theo người dùng, bệnh nhân, thiết bị hoặc tài liệu: dùng GroupKFold/StratifiedGroupKFold để nhóm không rơi vào cả train và validation.
- Dữ liệu thời gian: dùng split theo thời gian; không xáo trộn tương lai vào train khi mục tiêu là dự báo tương lai.

Chia sai đơn vị có thể làm learning curve quá lạc quan vì các mẫu gần trùng hoặc cùng nguồn xuất hiện ở hai phía.

### 10.3. Nhiều lần chia và độ bất định

Một đường cong từ một lần chia có thể phụ thuộc mạnh vào mẫu được chọn. Cross-validation giúp giảm sự phụ thuộc vào một split; với dữ liệu nhỏ hoặc không ổn định, có thể lặp nhiều seed hoặc dùng repeated cross-validation.

Không chỉ báo trung bình. Hãy quan sát độ lệch chuẩn, khoảng tin cậy hoặc vùng phân vị để biết một xu hướng có ổn định không.

### 10.4. Tăng dữ liệu theo cách có kiểm soát

Các tập con train ở kích thước nhỏ nên được lấy lồng nhau (nested subsets) khi có thể: tập 500 mẫu nằm trong tập 1.000 mẫu, và tập 1.000 nằm trong tập 2.000. Cách này làm giảm nhiễu do các tập con hoàn toàn khác nhau, dù cross-validation và xáo trộn vẫn cần để kiểm tra tính ổn định.

### 10.5. Không dùng test để chọn hướng cải thiện

Learning curve là công cụ chẩn đoán và chọn mô hình, nên thực hiện trên train/validation. Tập test chỉ dùng cho đánh giá cuối cùng sau khi đã quyết định quy trình. Nếu xem test nhiều lần để chọn kiến trúc hoặc số lượng dữ liệu, test dần trở thành validation và không còn là ước lượng độc lập.

## 11. Những yếu tố có thể làm learning curve gây hiểu nhầm

### 11.1. Dữ liệu có nhãn nhiễu

Nếu nhãn không nhất quán, lỗi validation có thể chạm một mức sàn dù mô hình tốt. Cần kiểm tra chất lượng gán nhãn, quy tắc phân lớp và những trường hợp mơ hồ.

### 11.2. Phân phối train/validation khác nhau

Validation error cao có thể do distribution shift thay vì chỉ high variance. Kiểm tra phân phối đặc trưng, lớp, thời gian, nguồn dữ liệu và nhóm người dùng giữa train/validation.

### 11.3. Metric không phản ánh mục tiêu

Accuracy có thể che giấu lỗi ở lớp hiếm. Một mô hình có accuracy cao chưa chắc đạt recall cần thiết cho lớp quan trọng. Chọn metric theo chi phí sai lầm của bài toán.

### 11.4. Mô hình chưa được tối ưu đủ

Nếu solver chưa hội tụ, max_iter quá thấp hoặc learning rate không phù hợp, training error có thể cao giả tạo. Trước khi tăng năng lực mô hình, hãy kiểm tra cảnh báo hội tụ và cấu hình tối ưu.

### 11.5. Thay đổi nhiều yếu tố cùng lúc

Nếu ở mỗi kích thước dữ liệu lại thay kiến trúc, regularization, feature set hoặc cách tiền xử lý, đường cong không còn đo riêng tác động của số mẫu. Cố định pipeline khi tạo một learning curve; dùng các đường riêng để so sánh cấu hình.

### 11.6. Chi phí và thời gian

Learning curve huấn luyện nhiều mô hình trên nhiều fold nên có thể tốn kém. Có thể bắt đầu với ít kích thước, ít fold hơn để khảo sát, sau đó tăng độ chính xác cho vùng có dấu hiệu chuyển tiếp. Không nên giảm số fold đến mức mất ổn định mà không ghi rõ giới hạn.

## 12. Kết hợp learning curve với năng lực mô hình

Để phân biệt thiếu dữ liệu và thiếu năng lực mô hình rõ hơn, có thể vẽ nhiều learning curve cho các cấu hình khác nhau nhưng giữ nguyên split và metric:

- Mô hình đơn giản và mô hình phức tạp hơn.
- Regularization mạnh và yếu.
- Bộ đặc trưng cơ bản và bộ đặc trưng mở rộng.

Ví dụ:

| Quan sát | Diễn giải | Thử nghiệm tiếp theo |
| --- | --- | --- |
| Cả hai mô hình đều có train/validation loss cao và gần nhau | Có thể bias cao hoặc dữ liệu/nhãn giới hạn | Kiểm tra optimizer, đặc trưng, nhãn; thử năng lực cao hơn |
| Mô hình phức tạp có train loss thấp nhưng validation loss cao | Có thể variance cao | Thêm dữ liệu, regularization, giới hạn độ phức tạp |
| Validation loss của cả hai tiếp tục giảm khi thêm dữ liệu | Có thể còn lợi ích từ dữ liệu | Ước lượng chi phí thu thập và lợi ích biên |
| Mọi đường cong đều phẳng ở mức lỗi cao | Thêm mẫu tương tự có thể ít ích lợi | Kiểm tra shift, noise, feature ceiling và định nghĩa mục tiêu |

Một phép thử tốt chỉ thay một nhóm yếu tố mỗi lần để kết quả dễ diễn giải.

## 13. Ví dụ ra quyết định

Một nhóm xây dựng mô hình phân loại yêu cầu hỗ trợ thành 4 nhóm. Họ vẽ learning curve theo macro-F1 (điểm cao hơn là tốt hơn) và thấy:

| Số mẫu train | Train macro-F1 | Validation macro-F1 |
| ---: | ---: | ---: |
| 400 | 0,98 | 0,61 |
| 800 | 0,95 | 0,68 |
| 1.600 | 0,91 | 0,75 |
| 3.200 | 0,88 | 0,79 |

Training score giảm nhẹ khi tập train có thêm nhiều trường hợp khó; validation score tăng và khoảng cách thu hẹp. Dấu hiệu này phù hợp với variance cao, và dữ liệu bổ sung có khả năng giúp mô hình.

Nhóm nên kiểm tra thêm độ lệch chuẩn qua fold, tính đại diện của dữ liệu mới và chi phí gán nhãn. Nếu validation macro-F1 tiếp tục tăng ở kích thước lớn, thu thập thêm mẫu là hướng hợp lý.

Nếu thay vào đó train macro-F1 và validation macro-F1 đều quanh 0,62 và gần như không đổi khi tăng số mẫu, nhóm nên kiểm tra đặc trưng, chất lượng nhãn, giới hạn biểu diễn và khả năng tối ưu trước khi đầu tư lớn vào gán nhãn.

## 14. Quy trình dùng learning curve trong dự án

1. **Chốt bài toán và metric:** xác định loại lỗi quan trọng và chiều tốt/xấu của metric.
2. **Tách dữ liệu:** giữ test riêng; chọn chiến lược split theo lớp, nhóm hoặc thời gian.
3. **Tạo pipeline:** đặt mọi bước tiền xử lý học được bên trong pipeline.
4. **Chọn baseline:** huấn luyện một cấu hình mô hình cố định làm mốc.
5. **Chọn các kích thước train:** từ tập nhỏ đến toàn bộ train; dùng tập con lồng nhau nếu phù hợp.
6. **Tính đường cong:** dùng holdout hoặc cross-validation, ghi trung bình và độ dao động.
7. **Chẩn đoán:** đọc mức lỗi tuyệt đối, gap, độ dốc và độ bất định.
8. **Đề xuất giả thuyết:** high bias, high variance, thiếu dữ liệu, shift, noise hoặc optimizer chưa hội tụ.
9. **Thử có kiểm soát:** thay dữ liệu, năng lực mô hình, regularization hoặc đặc trưng theo từng thí nghiệm.
10. **Đánh giá cuối:** khóa pipeline và chỉ dùng test cho đánh giá cuối cùng.

### 14.1. Checklist trước khi kết luận

- Train và validation có dùng cùng metric?
- Validation có độc lập với bước fit và tiền xử lý?
- Test có được giữ kín?
- Cách chia có phù hợp nhóm, lớp và thời gian?
- Đường cong có nhiều fold hoặc lần lặp để đánh giá độ ổn định?
- Training error và validation error có được đọc cùng nhau?
- Validation error còn cải thiện khi tăng số mẫu?
- Mô hình đã hội tụ đủ trước khi kết luận high bias?
- Có kiểm tra distribution shift và chất lượng nhãn?
- Thử nghiệm tiếp theo chỉ thay đổi yếu tố cần kiểm tra?

## 15. Bài tập tự luyện

Các bài tập độc lập. Hãy tự giải trước khi xem phần tự đối chiếu.

**Bài 1 — Khái niệm.** Learning curve thường biểu diễn quan hệ giữa hai đại lượng nào? Vì sao nên có cả training curve và validation curve?

**Bài 2 — High bias.** Một mô hình có train loss = 0,32 và validation loss = 0,35 ở 1.000 mẫu; khi tăng lên 5.000 mẫu, hai giá trị lần lượt là 0,30 và 0,33. Đây là dấu hiệu gì? Nêu hai việc nên kiểm tra.

**Bài 3 — High variance.** Một mô hình có train loss = 0,04 và validation loss = 0,31. Khi tăng dữ liệu, train loss tăng lên 0,12 còn validation loss giảm còn 0,17. Diễn giải xu hướng.

**Bài 4 — Thêm dữ liệu.** Validation loss giảm đều từ 0,40 xuống 0,22 khi kích thước train tăng từ 500 lên 4.000 và chưa có dấu hiệu phẳng. Hướng tiếp theo có cơ sở là gì?

**Bài 5 — Learning vs validation curve.** Nêu trục ngang của mỗi loại đường cong và câu hỏi mà nó trả lời.

**Bài 6 — Leakage.** Vì sao không được fit StandardScaler trên toàn bộ dữ liệu trước cross-validation?

**Bài 7 — Chia tập.** Nếu dữ liệu gồm nhiều bản ghi của cùng một khách hàng, nên cân nhắc cách chia nào để đánh giá tổng quát hóa cho khách hàng mới?

**Bài 8 — Metric.** Bài toán có lớp hiếm quan trọng. Vì sao accuracy có thể chưa đủ? Nêu hai metric có thể phù hợp.

**Bài 9 — Chẩn đoán thận trọng.** Train loss và validation loss đều cao nhưng cách xa nhau. Có thể kết luận ngay high bias không? Nêu ít nhất hai khả năng khác cần kiểm tra.

### Tự đối chiếu đáp án

1. Trục ngang là số lượng mẫu huấn luyện; trục dọc là lỗi hoặc score. Training curve cho biết mức khớp trên dữ liệu đã học, validation curve cho biết khả năng khái quát hóa.
2. Có dấu hiệu high bias vì cả hai loss cao và gần nhau, thêm dữ liệu chỉ cải thiện ít. Kiểm tra optimizer/hội tụ và thử mô hình/đặc trưng có năng lực biểu diễn cao hơn; đồng thời xem regularization.
3. Gap ban đầu lớn, sau đó thu hẹp khi validation loss giảm. Đây là dấu hiệu high variance và mô hình có thể hưởng lợi từ thêm dữ liệu.
4. Tiếp tục thử thêm dữ liệu đại diện, theo dõi lợi ích biên và chi phí gán nhãn; vẫn cần validation độc lập và kiểm tra độ ổn định.
5. Learning curve dùng số mẫu train; validation curve dùng giá trị siêu tham số. Một đường đo lợi ích của dữ liệu, đường kia đo ảnh hưởng của cấu hình mô hình.
6. Scaler sẽ dùng mean/scale từ cả validation fold, khiến thông tin của phần đánh giá tham gia tiền xử lý. Đặt scaler trong Pipeline để fit riêng trên train fold.
7. Dùng `GroupKFold` hoặc `StratifiedGroupKFold` với customer ID làm group, tùy yêu cầu phân tầng lớp, để bản ghi cùng khách hàng không nằm ở cả train và validation.
8. Accuracy có thể bị chi phối bởi lớp đa số. Macro-F1, recall của lớp hiếm, precision hoặc PR-AUC có thể phù hợp tùy chi phí false positive/false negative.
9. Chưa thể kết luận high bias. Có thể optimizer chưa hội tụ, validation khác phân phối, metric/nhãn nhiễu hoặc mẫu train/validation không ổn định. Cần kiểm tra các yếu tố này và mức lỗi tuyệt đối.

## Ghi nhớ

Learning curve biểu diễn lỗi hoặc score train và validation theo số mẫu huấn luyện. Hai đường đều cao và gần nhau thường gợi ý high bias, thiếu đặc trưng hoặc tối ưu chưa đủ; train loss thấp nhưng validation loss cao thường gợi ý high variance. Nếu validation error tiếp tục giảm khi thêm dữ liệu và gap thu hẹp, dữ liệu bổ sung có thể hữu ích. Nếu đường cong đã phẳng, cần xem lại năng lực mô hình, đặc trưng, nhãn, noise và distribution shift. Hãy tạo đường cong bằng pipeline và cách chia phù hợp, theo dõi dao động qua fold, phân biệt learning curve với validation curve và giữ test kín cho đánh giá cuối.
