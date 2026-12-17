# Class weight, sample weight và cost-sensitive learning

Trong phân loại mất cân bằng, mô hình có thể học thiên về lớp đa số vì lớp này đóng góp nhiều quan sát vào hàm mất mát. Một cách điều chỉnh là tăng hoặc giảm mức đóng góp của từng lớp hay từng quan sát trong quá trình huấn luyện. Tuy nhiên, **class weight**, **sample weight** và **cost-sensitive learning** giải quyết những câu hỏi khác nhau.

**Class weight** gán trọng số theo nhãn lớp: mọi quan sát thuộc cùng một lớp nhận cùng một hệ số. **Sample weight** gán trọng số riêng cho từng quan sát: hai mẫu cùng nhãn vẫn có thể có trọng số khác nhau. **Cost-sensitive learning** là cách tiếp cận rộng hơn, đưa hậu quả của các loại quyết định sai vào quá trình học hoặc vào chính sách ra quyết định. Class weight và sample weight có thể là công cụ để xấp xỉ một mục tiêu cost-sensitive, nhưng không phải lúc nào cũng biểu diễn đầy đủ chi phí nghiệp vụ.

Điểm quan trọng là trọng số không tự tạo thêm thông tin, không sửa nhãn sai và không bảo đảm xác suất đầu ra đã hiệu chuẩn. Nếu một false negative có chi phí cao hơn false positive, cần xác định chi phí theo hành động, kiểm tra xác suất và lựa chọn threshold phù hợp. Nếu dữ liệu được lấy mẫu không đại diện, cần phân biệt trọng số sửa thiết kế lấy mẫu với trọng số ưu tiên lỗi nghiệp vụ.

Bài học này giải thích cách xây dựng và diễn giải từng loại trọng số, cách dùng **class_weight** và **sample_weight** trong scikit-learn, cách đưa chi phí vào quyết định, cách kết hợp trọng số mà không đếm hai lần, cùng quy trình validation để tránh leakage và đánh giá đúng mục tiêu.

Sau bài học, người học có thể:

1. Giải thích trọng số trong hàm mất mát và vì sao chúng ảnh hưởng quá trình fit.
2. Tính class weight theo tần suất lớp và theo chi phí nghiệp vụ.
3. Phân biệt class weight, sample weight, sampling weight và cost weight.
4. Dùng **class_weight** trong các estimator scikit-learn hỗ trợ.
5. Truyền **sample_weight** vào **fit** hoặc bước cuối của Pipeline.
6. Hiểu khi nào có thể kết hợp class weight và sample weight.
7. Phân biệt trọng số huấn luyện với trọng số đánh giá.
8. Mô tả cost matrix và expected cost của từng hành động.
9. Phân biệt cost-sensitive training với threshold selection.
10. Tránh leakage khi tính trọng số trong cross-validation.
11. Đánh giá precision, recall, PR AUC, calibration và chi phí theo nhóm.
12. Xây dựng workflow thực hành, ví dụ số và kiểm tra các lỗi thường gặp.

## 1. Vì sao cần trọng số trong học máy?

### 1.1. Hàm mất mát không trọng số

Với N quan sát, một mô hình thường tối thiểu hóa loss trung bình:

\[
\hat R(\theta)=\frac{1}{N}\sum_{i=1}^{N}\ell(f_\theta(x_i),y_i).
\]

Mỗi quan sát có đóng góp ngang nhau vào tổng loss. Nếu lớp âm chiếm 99% và lớp dương chiếm 1%, các mẫu âm có thể chi phối tổng loss chỉ vì số lượng lớn hơn. Một mô hình dự đoán âm cho hầu hết trường hợp có thể đạt accuracy cao nhưng bỏ sót lớp dương.

### 1.2. Hàm mất mát có trọng số

Gán trọng số không âm \(w_i\) cho mỗi quan sát:

\[
\hat R_w(\theta)=
\frac{\sum_{i=1}^{N}w_i\ell(f_\theta(x_i),y_i)}
{\sum_{i=1}^{N}w_i}.
\]

Quan sát có trọng số lớn ảnh hưởng mạnh hơn đến mục tiêu tối ưu. Trọng số có thể được tạo từ nhãn lớp, mức độ quan trọng của từng hồ sơ hoặc xác suất một mẫu được chọn vào tập dữ liệu.

Một số estimator dùng cách chuẩn hóa loss hoặc regularization khác nhau. Vì vậy, thay đổi thang trọng số có thể ảnh hưởng đến cân bằng giữa loss và regularization. Không nên giả định nhân mọi trọng số với cùng một hằng số luôn cho nghiệm giống hệt ở mọi thư viện và estimator.

### 1.3. Trọng số thay đổi điều gì?

Trọng số có thể:
- Làm mô hình chú ý nhiều hơn đến lớp hiếm.
- Ưu tiên các quan sát có mức thiệt hại hoặc tầm quan trọng cao.
- Điều chỉnh mẫu quan sát để gần hơn với population mục tiêu khi có sampling design phù hợp.
- Thay đổi ranh giới quyết định, ranking và calibration.

Trọng số không:
- Tạo ra các trường hợp mới chưa từng quan sát.
- Sửa nhãn sai hoặc khắc phục nhóm hoàn toàn vắng mặt.
- Bảo đảm recall tăng mà precision không giảm.
- Tự động biến xác suất dự đoán thành xác suất production.
- Thay thế validation, test hoặc lựa chọn decision threshold.

## 2. Class weight là gì?

### 2.1. Định nghĩa

Class weight gán một hệ số cho mỗi nhãn. Với phân loại nhị phân:

\[
w(y_i)=
\begin{cases}
w_0 & y_i=0,\\
w_1 & y_i=1.
\end{cases}
\]

Tất cả mẫu lớp 0 có cùng class weight \(w_0\), và tất cả mẫu lớp 1 có cùng class weight \(w_1\), trừ khi estimator còn nhận thêm sample weight riêng.

Class weight hữu ích khi mục tiêu là thay đổi mức đóng góp tổng thể của các lớp trong loss.

### 2.2. Balanced class weights

Một cách đặt trọng số phổ biến là nghịch đảo tần suất lớp:

\[
w_k=\frac{N}{K\,n_k},
\]

trong đó:
- N là tổng số quan sát trong training data.
- K là số lớp.
- \(n_k\) là số mẫu thuộc lớp k.

Cách này làm tổng trọng số của mỗi lớp bằng nhau:

\[
n_k w_k=\frac{N}{K}.
\]

Với hai lớp, lớp ít mẫu nhận trọng số lớn hơn. Đây là một điểm khởi đầu, không phải lựa chọn tối ưu mặc định cho mọi chi phí nghiệp vụ.

### 2.3. Ví dụ tính balanced weights

Giả sử training set có:
- 900 mẫu âm.
- 100 mẫu dương.
- Tổng N = 1.000 và K = 2.

Khi đó:

\[
w_0=\frac{1000}{2\times900}\approx0,556,
\]

\[
w_1=\frac{1000}{2\times100}=5.
\]

Mỗi mẫu dương có trọng số gấp 9 lần mỗi mẫu âm. Tổng trọng số của mỗi lớp đều bằng 500.

Điều này cân bằng đóng góp tổng thể của hai lớp trong loss theo cách tính trên. Nó không có nghĩa lớp dương và lớp âm quan trọng ngang nhau trong mọi quyết định thực tế.

### 2.4. Balanced không đồng nghĩa cost-optimal

Balanced weights dựa trên tần suất lớp, không dựa trên thiệt hại thực tế. Nếu bỏ sót một trường hợp có hậu quả rất lớn nhưng một số trường hợp dương khác ít nghiêm trọng, class weight đồng nhất cho toàn bộ lớp dương không biểu diễn được khác biệt đó.

Nếu chi phí nghiệp vụ không đối xứng hoặc khác nhau theo từng trường hợp, cần xác định cost matrix hoặc sample-level cost rõ ràng.

## 3. Dùng class_weight trong scikit-learn

### 3.1. Logistic Regression

**LogisticRegression** hỗ trợ:
- **class_weight=None**: không tự gán trọng số theo lớp.
- **class_weight="balanced"**: tính trọng số nghịch đảo tần suất lớp trên dữ liệu được fit.
- **class_weight={label: weight}**: chỉ định trọng số cho từng lớp.

Ví dụ:

```python
from sklearn.linear_model import LogisticRegression

model = LogisticRegression(
    max_iter=2000,
    class_weight="balanced",
    random_state=42,
)
model.fit(X_train, y_train)
```

Với nhãn không phải 0/1, dictionary phải dùng đúng giá trị nhãn trong dữ liệu. Hãy kiểm tra **model.classes_** và cách estimator diễn giải lớp trước khi lấy xác suất.

### 3.2. Tự đặt class weights

```python
custom_weights = {
    0: 1.0,
    1: 4.0,
}

cost_weighted_model = LogisticRegression(
    max_iter=2000,
    class_weight=custom_weights,
    random_state=42,
)
cost_weighted_model.fit(X_train, y_train)
```

Hệ số 4,0 ở đây chỉ là ví dụ minh họa. Trong dự án, cần có căn cứ từ chi phí, yêu cầu recall/precision hoặc thí nghiệm validation. Không chọn trọng số chỉ để làm metric trên test tăng.

### 3.3. Estimator khác

Một số estimator scikit-learn cũng hỗ trợ class weight, nhưng tên tham số và cách triển khai khác nhau theo estimator và phiên bản. Ví dụ, một số cây quyết định và mô hình SVM hỗ trợ **class_weight**; không phải mọi thuật toán đều có tham số này.

Trước khi dùng, kiểm tra API của estimator đang triển khai. Không truyền **class_weight** vào một estimator không hỗ trợ và không giả định mọi estimator xử lý trọng số giống nhau.

### 3.4. Tính lại balanced weights trong từng fold

Nếu dùng cross-validation, mỗi training fold có thể có class counts khác nhau. **class_weight="balanced"** được estimator tính từ dữ liệu nhận vào **fit** của fold đó. Nếu tự tính dictionary từ toàn bộ dataset rồi dùng cho mọi fold, bạn đã đưa thông tin phân phối của validation fold vào quá trình chuẩn bị trọng số.

## 4. Sample weight là gì?

### 4.1. Định nghĩa

Sample weight gán một hệ số riêng cho từng quan sát:

\[
w_1,w_2,\ldots,w_N.
\]

Hai quan sát cùng nhãn vẫn có thể nhận trọng số khác nhau. Điều này phù hợp khi mức độ quan trọng, độ tin cậy, xác suất được chọn hoặc hậu quả liên quan đến từng bản ghi khác nhau.

### 4.2. Ví dụ theo từng hồ sơ

Trong phát hiện lỗi thiết bị:
- Một lỗi nhỏ có thể gây gián đoạn ngắn.
- Một lỗi ở thiết bị trọng yếu có thể làm dừng cả dây chuyền.
- Hai hồ sơ cùng nhãn “lỗi” nhưng mức ảnh hưởng khác nhau.

Nếu mục tiêu huấn luyện thực sự ưu tiên dự đoán đúng các hồ sơ có mức ảnh hưởng cao, sample weights có thể biểu diễn mức ưu tiên đó. Cần xác định rõ trọng số phản ánh tầm quan trọng của hồ sơ hay chi phí của một loại quyết định sai.

### 4.3. Sample weight không đồng nghĩa cost matrix

Sample weight gắn với một quan sát và thường nhân loss của quan sát đó. Nhưng chi phí nghiệp vụ có thể phụ thuộc đồng thời vào:
- Nhãn thật.
- Hành động dự đoán.
- Mức độ thiệt hại của từng trường hợp.

Ví dụ, chi phí của false negative và false positive khác nhau. Một sample weight duy nhất cho một dòng thường nhân loss bất kể dự đoán sai theo hướng nào; nó không tự biểu diễn đầy đủ hai chi phí hành động khác nhau. Để xử lý bất đối xứng FP/FN, cần cost-sensitive loss phù hợp hoặc decision policy dựa trên xác suất và threshold.

### 4.4. Nguồn tạo sample weights

Có nhiều loại trọng số, cần phân biệt ý nghĩa:

| Loại trọng số | Mục đích | Câu hỏi cần trả lời |
| --- | --- | --- |
| Frequency weight | Một dòng đại diện cho nhiều quan sát giống nhau | Dòng này đại diện cho bao nhiêu bản ghi? |
| Importance/cost weight | Ưu tiên hồ sơ theo mức quan trọng hoặc hậu quả | Hồ sơ nào cần được chú ý hơn và vì sao? |
| Sampling/inverse-probability weight | Điều chỉnh xác suất được chọn vào sample | Đối tượng này có cơ hội xuất hiện trong sample bao nhiêu? |
| Reliability weight | Giảm ảnh hưởng của quan sát kém tin cậy theo mô hình đo lường đã định | Bằng chứng của dòng này đáng tin đến mức nào? |

Không gộp các ý nghĩa trên thành một cột **weight** không có tài liệu. Một con số 5 có thể biểu thị năm bản ghi, ưu tiên chi phí gấp năm lần hoặc xác suất chọn mẫu 0,2; cách diễn giải và đánh giá của chúng khác nhau.

## 5. Dùng sample_weight trong scikit-learn

### 5.1. Truyền trọng số vào fit

Nhiều estimator hỗ trợ tham số **sample_weight** trong phương thức **fit**. Ví dụ Logistic Regression:

```python
import numpy as np
from sklearn.linear_model import LogisticRegression

# Synthetic per-row weights for this runnable example.
sample_weights = np.ones(len(y_train), dtype=float)
sample_weights[:min(100, len(sample_weights))] = 2.0
sample_weights = np.asarray(sample_weights, dtype=float)

if len(sample_weights) != len(y_train):
    raise ValueError("sample_weights and y_train must have equal length.")
if not np.isfinite(sample_weights).all():
    raise ValueError("sample weights must be finite.")
if np.any(sample_weights < 0):
    raise ValueError("sample weights must be non-negative.")

model = LogisticRegression(max_iter=2000)
model.fit(X_train, y_train, sample_weight=sample_weights)
```

Trọng số cần cùng thứ tự với các dòng của X_train và y_train. Nếu dữ liệu được lọc hoặc sắp xếp lại, hãy giữ ID và căn chỉnh trọng số theo đúng index trước khi fit.

### 5.2. Sample weight trong Pipeline

Với Pipeline có bước cuối tên **classifier**, có thể chuyển tham số bằng tiền tố **classifier__**:

```python
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression

weighted_pipeline = Pipeline([
    ("scale", StandardScaler()),
    ("classifier", LogisticRegression(max_iter=2000)),
])

weighted_pipeline.fit(
    X_train,
    y_train,
    classifier__sample_weight=sample_weights,
)
```

Tham số có tiền tố được chuyển tới bước classifier. Trọng số này tác động đến fit của estimator cuối. Không mặc định nó tự động biến mọi bước trước đó, như scaler, thành phép tiền xử lý có trọng số. Nếu mục tiêu yêu cầu weighted preprocessing, cần chọn transformer hỗ trợ hoặc thiết kế bước đó riêng.

### 5.3. Kiểm tra estimator có hỗ trợ sample_weight

Không phải mọi estimator và mọi phương thức fit đều hỗ trợ **sample_weight**. Kiểm tra tài liệu API của estimator cụ thể. Nếu Pipeline chứa nhiều bước, tên tham số phải trỏ đúng bước và đúng tham số.

Một lỗi phổ biến là truyền **sample_weight** trực tiếp cho Pipeline trong khi phiên bản hoặc metadata routing chưa cấu hình cách chuyển tham số. Cú pháp **step_name__sample_weight** là cách tường minh cho nhiều Pipeline thông dụng.

### 5.4. Trọng số không âm và hữu hạn

Thông thường trọng số cần không âm và hữu hạn. Trọng số bằng 0 khiến quan sát không đóng góp vào loss của estimator hỗ trợ cách hiểu này. Trọng số âm không có ý nghĩa như mức đóng góp thông thường và nhiều estimator sẽ từ chối.

Kiểm tra min, max, mean, quantiles và tổng trọng số trước khi fit. Một vài trọng số cực lớn có thể khiến kết quả bị chi phối bởi rất ít dòng.

## 6. Kết hợp class_weight và sample_weight

### 6.1. Khi estimator hỗ trợ cả hai

Một số estimator, trong đó có Logistic Regression của scikit-learn, cho phép dùng **class_weight** đồng thời với **sample_weight**. Trong trường hợp được tài liệu estimator quy định, trọng số theo lớp được nhân với trọng số từng mẫu.

Có thể biểu diễn trực giác:

\[
w_i^{effective}=w_{class(y_i)}\times w_{sample,i}.
\]

Điều này không phải quy tắc phổ quát cho mọi thư viện hoặc estimator; kiểm tra tài liệu và phiên bản cụ thể.

### 6.2. Ví dụ kết hợp

```python
combined_model = LogisticRegression(
    max_iter=2000,
    class_weight="balanced",
    random_state=42,
)

combined_model.fit(
    X_train,
    y_train,
    sample_weight=sample_weights,
)
```

Ở đây:
- **class_weight="balanced"** điều chỉnh theo tần suất lớp trong training data.
- **sample_weight** ưu tiên riêng từng quan sát.

Nếu sample weights đã chứa hệ số class imbalance, kết hợp thêm balanced class weights có thể đếm hai lần cùng một mục tiêu.

### 6.3. Kiểm tra trọng số hiệu dụng

Trước khi kết hợp, tính hoặc kiểm tra trọng số hiệu dụng theo đúng quy tắc estimator. Báo:
- Min/max.
- Tổng trọng số theo lớp.
- Trung bình và quantiles theo lớp.
- Số quan sát có trọng số 0.
- Tỷ lệ tổng loss dự kiến do từng lớp/nhóm đóng góp.

Nếu một lớp nhận tổng trọng số vượt trội ngoài chủ đích, mô hình có thể quá tập trung vào lớp đó.

### 6.4. Khi nào không nên kết hợp?

Không nên kết hợp máy móc khi:
- Sample weights đã được tạo để cân bằng lớp.
- Sampling weights được dùng để khôi phục population nhưng class weights lại thay đổi mục tiêu.
- Cost weights đã phản ánh chi phí theo lớp và class weights lại tăng cùng lớp lần nữa.
- Chưa xác định rõ mục tiêu thống kê cần ước lượng.

Trước tiên viết rõ mục tiêu: tối ưu population risk, ưu tiên lớp hiếm, ưu tiên trường hợp thiệt hại cao hay giảm một loại quyết định sai.

## 7. Cost-sensitive learning là gì?

### 7.1. Định nghĩa rộng

Cost-sensitive learning đưa chi phí hoặc hậu quả của lỗi vào việc học và ra quyết định. Các cách thực hiện gồm:
- Class weights khi chi phí khác nhau theo lớp.
- Sample weights khi mức quan trọng khác nhau theo từng hồ sơ.
- Cost-sensitive loss hoặc custom objective.
- Sampling/resampling có kiểm soát.
- Calibration và decision threshold theo expected cost.
- Quy trình nhiều tầng, như tự động chấp nhận, chuyển review hoặc từ chối.

Không phải mọi cách đều tương đương. Cần phân biệt mục tiêu huấn luyện với mục tiêu ra quyết định cuối cùng.

### 7.2. Cost matrix

Với phân loại nhị phân, có thể định nghĩa:

| Nhãn thật | Dự đoán âm | Dự đoán dương |
| --- | ---: | ---: |
| Thực tế âm | \(C_{TN}\) | \(C_{FP}\) |
| Thực tế dương | \(C_{FN}\) | \(C_{TP}\) |

- **C_FP**: chi phí cảnh báo nhầm.
- **C_FN**: chi phí bỏ sót.
- **C_TP**: chi phí hoặc lợi ích của phát hiện đúng.
- **C_TN**: chi phí hoặc lợi ích của loại đúng.

Các giá trị phải cùng đơn vị, chẳng hạn tiền, phút xử lý hoặc điểm tổn thất. Nếu TP/TN là lợi ích, có thể biểu diễn bằng chi phí âm hoặc tách lợi ích khỏi chi phí, nhưng phải thống nhất quy ước.

### 7.3. Tổng chi phí trên tập đánh giá

Với confusion matrix:

\[
TotalCost=
C_{TN}TN+C_{FP}FP+C_{FN}FN+C_{TP}TP.
\]

Nếu chi phí của quyết định đúng bằng 0:

\[
TotalCost=C_{FP}FP+C_{FN}FN.
\]

Chi phí trung bình mỗi mẫu bằng tổng chi phí chia cho số mẫu, hoặc dùng tổng trọng số population nếu evaluation set được lấy mẫu theo thiết kế cần hiệu chỉnh.

### 7.4. Expected cost theo xác suất

Giả sử mô hình đưa ra xác suất lớp dương \(p=P(Y=1\mid X=x)\). Nếu chi phí quyết định đúng bằng 0:
- Chọn dự đoán dương có expected cost \(C_{FP}(1-p)\).
- Chọn dự đoán âm có expected cost \(C_{FN}p\).

Chọn dương khi:

\[
C_{FP}(1-p)\le C_{FN}p.
\]

Suy ra threshold:

\[
t^*=\frac{C_{FP}}{C_{FP}+C_{FN}}.
\]

Nếu chi phí bỏ sót lớn hơn chi phí cảnh báo nhầm, threshold này thấp hơn 0,5. Công thức giả định xác suất có ý nghĩa, chi phí đã xác định và không có ràng buộc capacity hoặc quyết định phụ thuộc nhiều mẫu.

### 7.5. Ví dụ threshold theo chi phí

Giả sử:
- Chi phí FP = 2 đơn vị.
- Chi phí FN = 18 đơn vị.

Khi đó:

\[
t^*=\frac{2}{2+18}=0,10.
\]

Nếu xác suất đã hiệu chuẩn là 0,12, quyết định dương có expected cost thấp hơn theo giả định. Đây là quy tắc quyết định từ cost matrix, không phải hệ số class weight trong quá trình fit.

## 8. Cost-sensitive training và threshold selection

### 8.1. Hai điểm can thiệp khác nhau

**Training-time weighting** thay đổi mục tiêu tối ưu khi fit model. Nó có thể làm thay đổi tham số, ranking và calibration.

**Decision-time threshold** giữ score của model và thay đổi hành động được chọn từ score đó. Nó không làm thay đổi mô hình đã fit, nhưng làm thay đổi TP, FP, FN và TN.

### 8.2. Khi nào ưu tiên threshold?

Nếu ranking đủ tốt và xác suất được hiệu chuẩn, điều chỉnh threshold trên validation theo expected cost thường dễ giải thích. Có thể giữ một mô hình và so sánh nhiều chính sách quyết định.

### 8.3. Khi nào cần cost-sensitive training?

Có thể cân nhắc khi:
- Mô hình bỏ qua tín hiệu lớp hiếm trong quá trình học.
- Ranking ở vùng quan trọng kém.
- Mục tiêu huấn luyện cần nhấn mạnh một số trường hợp.
- Có cost-sensitive loss phù hợp với thuật toán.

Sau khi thay đổi training objective, vẫn phải đánh giá calibration và chọn threshold trên validation. Không giả định class weighting tự động tối ưu tổng chi phí production.

### 8.4. Không dùng class weight để thay threshold một cách máy móc

Class weight có thể thay đổi xác suất dự đoán. Nếu chỉ cần tăng recall theo một chính sách, threshold có thể là điểm điều chỉnh trực tiếp hơn. Nếu thay class weight, mô hình cần được fit lại và đánh giá lại trên validation; threshold cũ có thể không còn phù hợp.

## 9. Trọng số huấn luyện, trọng số lấy mẫu và trọng số đánh giá

### 9.1. Training weights

Training weights thay đổi đóng góp của quan sát vào loss. Mục tiêu có thể là:
- Ưu tiên lớp.
- Ưu tiên hồ sơ có mức ảnh hưởng cao.
- Điều chỉnh selection mechanism.
- Giảm ảnh hưởng quan sát có độ tin cậy thấp theo một mô hình đo lường.

### 9.2. Sampling weights

Nếu xác suất một đối tượng được chọn vào sample là \(s_i\), inverse probability weight thường có dạng:

\[
w_i=\frac{1}{s_i}.
\]

Trọng số này nhằm điều chỉnh sample về population mục tiêu dưới các giả định về selection và overlap. Nó không đồng nghĩa với cost weight. Một mẫu hiếm được chọn có thể đại diện cho nhiều thành viên population, không nhất thiết vì nó gây thiệt hại cao.

### 9.3. Evaluation weights

Một số metric scikit-learn nhận **sample_weight**. Khi đó metric có trọng số có thể ước lượng hiệu năng theo population hoặc theo một mục tiêu đã định.

Không dùng cost weights để báo cáo metric population nếu chúng không phải trọng số đại diện population. Hãy báo riêng:
- Metric không trọng số trên test đại diện.
- Metric có sampling weights nếu cần suy rộng population.
- Expected business cost theo cost matrix.

### 9.4. Không dùng cùng một cột weight cho mọi mục đích

Một cột có thể không phù hợp đồng thời cho training, population correction và business cost. Đặt tên rõ như **sampling_weight**, **training_importance_weight** hoặc **case_cost_weight**, lưu nguồn và công thức tạo.

## 10. Chọn trọng số và kiểm soát độ lớn

### 10.1. Bắt đầu từ mục tiêu

Trước khi đặt trọng số, hãy trả lời:
1. Lớp nào hoặc quan sát nào cần được ưu tiên?
2. Trọng số phản ánh tần suất, sampling probability, độ tin cậy hay chi phí?
3. Mục tiêu là population risk hay một mục tiêu nghiệp vụ khác?
4. Trọng số được tính từ dữ liệu nào và có sẵn tại thời điểm fit không?
5. Cách đánh giá cuối có dùng cùng định nghĩa population không?

### 10.2. Tránh trọng số cực đoan

Trọng số quá lớn có thể khiến vài quan sát chi phối loss, làm variance tăng và mô hình kém ổn định. Kiểm tra histogram/quantiles và tổng trọng số theo lớp, nhóm và thời gian.

### 10.3. Clipping và normalization

Có thể cân nhắc clipping hoặc normalization nếu trọng số cực đoan, nhưng đây là thay đổi mục tiêu ước lượng. Ghi rõ:
- Ngưỡng clipping.
- Lý do.
- Tỷ lệ trọng số bị thay đổi.
- Ảnh hưởng tới metric và subgroup.
- Phân tích độ nhạy với các cách giới hạn trọng số.

Không cắt trọng số chỉ vì kết quả validation chưa đẹp. Với inverse probability weights, clipping giảm variance nhưng có thể tăng bias.

### 10.4. Trọng số bằng 0

Trọng số bằng 0 thường loại đóng góp loss của một quan sát trong estimator hỗ trợ. Trước khi dùng, kiểm tra liệu dòng đó có thực sự không thuộc mục tiêu học hay chỉ thiếu nhãn. Không dùng zero weight để che giấu dữ liệu không hợp lệ mà không ghi lý do.

## 11. Class weights, sample weights và resampling

### 11.1. Class weights

Không tạo thêm dòng dữ liệu; thay đổi mức đóng góp của từng lớp trong loss. Cách này gọn, giữ nguyên dữ liệu và có thể tính lại theo từng training fold.

### 11.2. Random over-sampling

Lặp lại các quan sát lớp thiểu số. Về trực giác, lặp mẫu có thể gần giống tăng trọng số cho những quan sát đó, nhưng khác biệt có thể xuất hiện theo estimator, regularization, batch sampling và thuật toán.

### 11.3. Random under-sampling

Loại bớt mẫu lớp đa số. Có thể giảm chi phí fit nhưng làm mất thông tin và tăng biến thiên do mẫu bị bỏ.

### 11.4. SMOTE

SMOTE tạo điểm tổng hợp giữa các mẫu lớp thiểu số gần nhau. Nó thay đổi dữ liệu huấn luyện thay vì chỉ gán hệ số cho quan sát gốc. Điểm tổng hợp có thể không hợp lệ về nghiệp vụ hoặc nằm trong vùng class overlap.

### 11.5. Đánh giá trên phân phối mục tiêu

Dù dùng class weights, sample weights hay resampling, validation/test cần phản ánh population triển khai hoặc dùng sampling weights có cơ sở. Không đánh giá trên test đã cân bằng nhân tạo rồi diễn giải precision như production precision.

## 12. Thực hành scikit-learn: so sánh class weight

Ví dụ dưới tạo dữ liệu nhị phân mất cân bằng, chia train/test có stratification và so sánh Logistic Regression không trọng số với balanced class weights. Đây là ví dụ minh họa có thể chạy độc lập.

### 12.1. Tạo dữ liệu và chia tập

```python
from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split

X, y = make_classification(
    n_samples=5000,
    n_features=12,
    n_informative=6,
    n_redundant=2,
    weights=[0.95, 0.05],
    class_sep=1.0,
    random_state=42,
)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.25,
    stratify=y,
    random_state=42,
)
```

Stratification giữ tỷ lệ lớp gần nhau giữa train và test. Nó không thay thế group split hoặc temporal split nếu dữ liệu có cấu trúc phụ thuộc.

### 12.2. Fit hai mô hình

```python
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

def make_model(class_weight=None):
    return Pipeline([
        ("scale", StandardScaler()),
        ("classifier", LogisticRegression(
            max_iter=2000,
            class_weight=class_weight,
            random_state=42,
        )),
    ])

plain_model = make_model(class_weight=None)
balanced_model = make_model(class_weight="balanced")

plain_model.fit(X_train, y_train)
balanced_model.fit(X_train, y_train)
```

Scaler nằm trong Pipeline nên chỉ fit trên training data. Balanced được tính từ class counts của dữ liệu được đưa vào fit.

### 12.3. Đánh giá trên test không trọng số

```python
from sklearn.metrics import (
    average_precision_score,
    balanced_accuracy_score,
    classification_report,
    confusion_matrix,
)

for name, fitted_model in [
    ("plain", plain_model),
    ("balanced", balanced_model),
]:
    prediction = fitted_model.predict(X_test)
    probability = fitted_model.predict_proba(X_test)[:, 1]

    print(name)
    print(confusion_matrix(y_test, prediction, labels=[0, 1]))
    print(classification_report(y_test, prediction, zero_division=0))
    print("Balanced accuracy:", balanced_accuracy_score(y_test, prediction))
    print("Average precision:", average_precision_score(y_test, probability))
```

Test giữ prevalence tự nhiên của sample đã chia. So sánh precision, recall, confusion matrix và AP thay vì chỉ xem accuracy. Kết quả thực tế phụ thuộc dữ liệu và estimator; không mặc định balanced model luôn tốt hơn.

## 13. Thực hành scikit-learn: sample weights theo từng quan sát

### 13.1. Tạo trọng số minh họa

Giả sử hệ thống nghiệp vụ cung cấp **case_importance_train**, một hệ số đã được xác định trước cho từng hồ sơ. Trong ví dụ này, ta minh họa bằng một vector dương cùng chiều với training rows:

```python
import numpy as np

# In a real project, load these values from a documented source.
# The vector must align row-for-row with X_train and y_train.
case_importance_train = np.ones(len(y_train), dtype=float)

# Illustrative variation for a subset of training records.
case_importance_train[:100] = 2.0
```

Đoạn trên chỉ tạo trọng số giả lập để minh họa API. Trong dự án thật, không gán trọng số theo vị trí dòng tùy tiện; dùng ID để ghép với nguồn có định nghĩa và lưu công thức tạo trọng số.

### 13.2. Fit Pipeline với sample_weight

```python
sample_weight_model = make_model(class_weight=None)

sample_weight_model.fit(
    X_train,
    y_train,
    classifier__sample_weight=case_importance_train,
)
```

**classifier__sample_weight** chuyển trọng số tới bước cuối của Pipeline. Scaler trong ví dụ không dùng sample weights. Nếu muốn weighted scaling, cần transformer có hỗ trợ hoặc xử lý riêng theo thiết kế.

### 13.3. Sample weights theo mức chi phí hồ sơ

Nếu một bản ghi có mức ảnh hưởng cao hơn, có thể tạo **case_importance** từ dữ liệu nghiệp vụ đã biết trước quyết định. Tuy nhiên, nếu chi phí phụ thuộc vào việc dự đoán FP hay FN, sample weight đơn giản không biểu diễn đủ hai loại chi phí. Hãy dùng cost matrix và decision policy hoặc custom objective phù hợp.

## 14. Thực hành: đánh giá bằng sampling weights và business cost

### 14.1. Weighted metrics

Một tập test có thể cần trọng số để đại diện cho population nếu được lấy theo thiết kế xác suất không đồng đều. Với metric hỗ trợ **sample_weight**, có thể tính metric có trọng số:

```python
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    confusion_matrix,
)

# This example assumes an equal-probability test sample.
# For unequal-probability sampling, load documented design weights instead.
test_prediction = balanced_model.predict(X_test)
population_test_weights = np.ones(len(y_test), dtype=float)
population_test_weights = np.asarray(population_test_weights, dtype=float)

weighted_accuracy = accuracy_score(
    y_test,
    test_prediction,
    sample_weight=population_test_weights,
)

weighted_precision = precision_score(
    y_test,
    test_prediction,
    pos_label=1,
    sample_weight=population_test_weights,
    zero_division=0,
)

weighted_recall = recall_score(
    y_test,
    test_prediction,
    pos_label=1,
    sample_weight=population_test_weights,
    zero_division=0,
)

weighted_cm = confusion_matrix(
    y_test,
    test_prediction,
    labels=[0, 1],
    sample_weight=population_test_weights,
)

print(weighted_accuracy, weighted_precision, weighted_recall)
print(weighted_cm)
```

Đây là sampling weights đại diện population, không phải cost weights. Nếu không có sampling design hoặc ước lượng inclusion probability đáng tin, không tự tạo trọng số rồi gọi metric là population metric.

### 14.2. Tính business cost từ confusion matrix

```python
cost_fp = 2.0
cost_fn = 18.0

tn, fp, fn, tp = confusion_matrix(
    y_test,
    test_prediction,
    labels=[0, 1],
).ravel()

total_cost = cost_fp * fp + cost_fn * fn
cost_per_record = total_cost / len(y_test)

print("FP:", fp, "FN:", fn)
print("Total business cost:", total_cost)
print("Cost per record:", cost_per_record)
```

Nếu chi phí khác nhau theo từng hồ sơ, cần tính cost từ bảng quyết định và mức thiệt hại của từng dòng thay vì chỉ dùng một cặp hệ số toàn cục.

## 15. Validation, calibration và threshold khi có trọng số

### 15.1. Trọng số phải được tính trong đúng partition

Nếu weights được tính từ class counts, sampling probabilities hoặc thống kê dữ liệu, hãy tính từ training partition của từng fold khi phù hợp. Không dùng nhãn validation/test để thiết kế trọng số huấn luyện.

Trọng số lấy từ nguồn nghiệp vụ độc lập có thể được ghép vào từng partition bằng ID, nhưng vẫn phải bảo đảm chỉ dùng thông tin có sẵn và hợp lệ tại thời điểm fit.

### 15.2. Calibration sau weighted training

Class weights và sample weights có thể làm thay đổi quan hệ giữa score và prevalence population. **predict_proba** vẫn là đầu ra xác suất của estimator, nhưng không nên mặc định đã calibrated cho population triển khai.

Nếu xác suất tuyệt đối quan trọng:
- Dùng calibration set hoặc out-of-fold predictions phù hợp.
- Giữ prevalence mục tiêu hoặc dùng sampling weights hợp lệ.
- Đánh giá reliability diagram, Brier score và log loss.
- Kiểm tra calibration theo nhóm khi đủ support.

### 15.3. Chọn threshold trên validation

Nếu mục tiêu là giảm expected cost, dùng xác suất/score trên validation để tính confusion matrix và cost ở các threshold. Chọn threshold trước khi mở test cuối.

Không dùng test để vừa chọn class weights, sample weights, calibrator và threshold. Nếu thử nhiều lựa chọn, cân nhắc nested CV hoặc giữ một holdout cuối độc lập.

### 15.4. Tách ba báo cáo

Một báo cáo rõ ràng nên có:
1. **Training objective:** class/sample weights đã dùng và cách tạo.
2. **Predictive quality:** metric không trọng số hoặc sampling-weighted trên evaluation population.
3. **Decision cost:** expected business cost theo cost matrix và threshold đã khóa.

Tách báo cáo giúp người đọc biết trọng số đã tác động vào bước nào.

## 16. Ví dụ số: từ class weights đến expected cost

Giả sử training set có 1.000 hồ sơ:
- 900 hồ sơ âm.
- 100 hồ sơ dương.

Balanced class weights:
- Lớp âm: \(1000/(2\times900)\approx0,556\).
- Lớp dương: \(1000/(2\times100)=5\).

Tổng trọng số mỗi lớp bằng 500. Điều này cân bằng tổng đóng góp theo lớp trong loss theo công thức balanced.

Sau khi fit, giả sử một validation set tự nhiên có 200 hồ sơ và tại một threshold thu được:

| Thành phần | Số lượng |
| --- | ---: |
| TP | 16 |
| FN | 4 |
| FP | 18 |
| TN | 162 |

Với chi phí FP = 2 và FN = 18:

\[
TotalCost=2\times18+18\times4=108.
\]

\[
CostPerRecord=108/200=0,54.
\]

Nếu hạ threshold làm FN giảm từ 4 xuống 2 nhưng FP tăng từ 18 lên 30:

\[
NewCost=2\times30+18\times2=96.
\]

Chi phí giảm 12 đơn vị dù số cảnh báo nhầm tăng. Đây là trade-off theo cost matrix. Không thể suy ra threshold tối ưu chỉ từ balanced class weights; cần quét threshold trên validation theo cost và capacity thực tế.

Tất cả số liệu trong ví dụ này là **số giả lập để minh họa phép tính**, không phải kết quả thực nghiệm.

## 17. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng balanced như lựa chọn luôn tối ưu | Có thể không khớp chi phí thực tế | So sánh trên validation theo mục tiêu |
| Nhầm class weight với sample weight | Bỏ qua khác biệt giữa các hồ sơ cùng lớp | Ghi rõ đơn vị áp trọng số |
| Dùng cost weight như sampling weight | Metric population bị diễn giải sai | Tách mục tiêu huấn luyện và đánh giá |
| Kết hợp weights hai lần | Một lớp/nhóm bị ưu tiên quá mức | Tính trọng số hiệu dụng |
| Tính class weights từ toàn bộ dữ liệu trước CV | Leakage từ validation folds | Tính trong từng training fold |
| Trọng số không căn chỉnh theo dòng | Gán nhầm trọng số cho quan sát | Ghép bằng ID/index và kiểm tra chiều |
| Trọng số cực lớn | Vài mẫu chi phối fit | Phân tích phân phối và độ nhạy |
| Dùng sample weight để biểu diễn FP/FN costs | Không mã hóa đúng chi phí theo hành động | Cost matrix hoặc decision policy |
| Tin rằng weighted model tự calibrated | Xác suất có thể lệch prevalence | Calibration trên dữ liệu đại diện |
| Đánh giá trên test đã resample | Metric không phản ánh population | Giữ test tự nhiên hoặc dùng design weights |
| Chỉ xem accuracy | Che giấu lỗi lớp hiếm | Báo confusion matrix, recall, precision, AP |
| Truyền sample_weight vào bước sai | Trọng số không được áp dụng | Dùng đúng estimator API hoặc step__sample_weight |
| Dùng weight âm/NaN | Fit lỗi hoặc mục tiêu vô nghĩa | Kiểm tra hữu hạn và không âm |
| Chọn weight bằng test | Test mất độc lập | Chọn trên development/validation |
| Không lưu nguồn trọng số | Không tái lập và khó audit | Version hóa công thức và nguồn dữ liệu |

## 18. Bài tập thực hành

### Bài tập 1 — Tính balanced class weights

Training set có 800 mẫu lớp 0 và 200 mẫu lớp 1.

1. Tính balanced weight cho mỗi lớp.
2. Tổng trọng số của mỗi lớp là bao nhiêu?
3. Balanced weights có biểu diễn trực tiếp chi phí FP/FN không?

### Bài tập 2 — Phân biệt các loại weight

Một hồ sơ có:
- Xác suất được chọn vào nghiên cứu là 0,25.
- Mức ưu tiên nghiệp vụ là 3.
- Nhãn lớp dương.

1. Inverse probability weight là bao nhiêu?
2. Mức ưu tiên nghiệp vụ có cùng ý nghĩa với sampling weight không?
3. Vì sao không nên nhân hai trọng số nếu chưa xác định mục tiêu?

### Bài tập 3 — Class weight và sample weight

Có hai hồ sơ cùng thuộc lớp dương. Hồ sơ A có sample weight 1, hồ sơ B có sample weight 4. Class weight của lớp dương là 3.

1. Trọng số hiệu dụng của A và B là bao nhiêu nếu estimator nhân hai loại trọng số?
2. Vì sao B đóng góp loss nhiều hơn A?
3. Điều kiện nào cần kiểm tra trước khi giả định cách nhân này?

### Bài tập 4 — Expected cost

Một validation set có FP=12 và FN=5. Chi phí FP là 4, chi phí FN là 20.

1. Tính total cost.
2. Nếu threshold mới làm FP tăng lên 18 nhưng FN giảm còn 2, total cost mới là bao nhiêu?
3. Threshold mới có chi phí thấp hơn không?

### Bài tập 5 — Threshold theo cost matrix

Chi phí FP=3 và FN=27, chi phí quyết định đúng bằng 0.

1. Tính threshold Bayes đơn giản.
2. Nếu xác suất đã hiệu chuẩn là 0,15, chọn hành động nào theo công thức?
3. Nêu hai giả định quan trọng của công thức.

### Bài tập 6 — Leakage khi cross-validation

Một nhóm tính balanced weights từ toàn bộ y rồi dùng cùng dictionary cho mọi fold.

1. Vì sao đây là cách làm không chặt chẽ?
2. Cách nào giúp trọng số được tính trong training fold?
3. Vì sao test cuối vẫn phải giữ độc lập?

### Bài tập 7 — Sample weights trong Pipeline

Một Pipeline có các bước scale và classifier.

1. Cú pháp truyền sample weights tới LogisticRegression là gì?
2. Trọng số có tự động tác động tới StandardScaler không?
3. Cần làm gì nếu muốn weighted preprocessing?

### Bài tập 8 — Chọn cách xử lý

Một mô hình xếp hạng tốt nhưng xác suất quá tự tin sau khi dùng class_weight="balanced".

1. Có nên chỉ tăng class weight thêm không?
2. Cần đánh giá những gì?
3. Khi nào nên hiệu chỉnh xác suất và chọn lại threshold?

## 19. Đáp án tự đối chiếu

**Bài 1:** Tổng N=1.000, K=2. Weight lớp 0 = 1000/(2×800)=0,625. Weight lớp 1 = 1000/(2×200)=2,5. Tổng trọng số mỗi lớp bằng 500. Balanced weights dựa trên tần suất lớp, không trực tiếp biểu diễn chi phí FP/FN.

**Bài 2:** Inverse probability weight = 1/0,25 = 4. Mức ưu tiên nghiệp vụ 3 là importance/cost weight, không phải sampling weight. Nhân hai trọng số chỉ hợp lý khi mục tiêu cần đồng thời hiệu chỉnh thiết kế lấy mẫu và ưu tiên nghiệp vụ, đồng thời công thức đã được xác định rõ.

**Bài 3:** Nếu estimator nhân class weight với sample weight, A có effective weight 3×1=3; B có 3×4=12. B đóng góp loss gấp bốn lần A. Cần kiểm tra estimator và phiên bản có hỗ trợ kết hợp hai trọng số theo cách đó hay không.

**Bài 4:** Cost cũ = 12×4 + 5×20 = 148. Cost mới = 18×4 + 2×20 = 112. Cost giảm 36 đơn vị dù FP tăng; cần kiểm tra thêm capacity và các guardrail khác.

**Bài 5:** Threshold = 3/(3+27)=0,10. Xác suất 0,15 lớn hơn 0,10 nên chọn hành động dương theo công thức. Giả định gồm xác suất có ý nghĩa/calibrated, chi phí FP/FN đúng và ổn định, chi phí quyết định đúng bằng 0 và không có capacity constraint.

**Bài 6:** Balanced weights phụ thuộc class counts của training data. Tính từ toàn bộ y đưa thông tin của validation folds vào bước chuẩn bị. Dùng class_weight="balanced" trong estimator fit từng fold hoặc tự tính weights chỉ từ y_train của từng fold. Test cuối phải được giữ kín để đánh giá toàn bộ quy trình đã khóa.

**Bài 7:** Dùng classifier__sample_weight=sample_weights trong Pipeline.fit. Trọng số được chuyển tới classifier, không tự động weighted StandardScaler. Nếu cần weighted preprocessing, chọn transformer hỗ trợ sample weights hoặc xây dựng bước tiền xử lý phù hợp.

**Bài 8:** Không tăng class weight một cách máy móc. Kiểm tra reliability diagram, Brier score, log loss, prevalence, precision/recall, PR AUC và metric theo nhóm. Nếu xác suất quan trọng, dùng calibration set hoặc out-of-fold predictions phù hợp; sau đó chọn threshold trên validation theo chi phí và giữ test độc lập.

## 20. Ghi nhớ

Class weight, sample weight và cost-sensitive learning là các công cụ liên quan nhưng có mục tiêu khác nhau:

1. **Class weight:** một trọng số cho mỗi lớp, thường dùng để điều chỉnh đóng góp giữa lớp đa số và thiểu số.
2. **Sample weight:** trọng số riêng cho từng quan sát, có thể phản ánh tầm quan trọng, sampling probability hoặc độ tin cậy theo định nghĩa.
3. **Cost-sensitive learning:** đưa hậu quả của lỗi vào loss hoặc quyết định; cần phân biệt chi phí theo lớp, theo dòng và theo hành động.
4. **Balanced weights:** là điểm khởi đầu dựa trên tần suất, không mặc định tối ưu chi phí nghiệp vụ.
5. **Kết hợp weights:** chỉ thực hiện khi estimator hỗ trợ và mục tiêu không bị đếm hai lần.
6. **Sampling weights:** dùng để điều chỉnh thiết kế lấy mẫu dưới các giả định phù hợp, không đồng nghĩa cost weights.
7. **Evaluation weights:** phải phản ánh population mục tiêu nếu muốn suy rộng metric.
8. **Pipeline:** truyền sample weights tới đúng bước bằng API tương ứng; không mặc định mọi transformer đều nhận weights.
9. **Calibration:** weighted training có thể làm xác suất lệch prevalence; kiểm tra lại nếu xác suất có ý nghĩa.
10. **Threshold:** lựa chọn hành động theo expected cost là bước riêng với huấn luyện có trọng số.
11. **Validation:** tính weights trong đúng partition, chọn cấu hình trên validation và giữ test độc lập.
12. **Governance:** lưu nguồn, công thức, version và tác động theo nhóm của mọi trọng số.

Trước khi gán trọng số, hãy xác định chính xác con số đó đại diện cho điều gì. Một class weight cân bằng tần suất, một sample weight ưu tiên từng hồ sơ và một sampling weight hiệu chỉnh population không thể thay thế lẫn nhau. Chọn công cụ theo mục tiêu, kiểm tra ảnh hưởng tới calibration và metric theo nhóm, rồi đánh giá expected cost trên dữ liệu phù hợp trước khi triển khai.

