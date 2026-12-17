# Tính không ổn định khi dữ liệu huấn luyện thay đổi

## Mục tiêu bài học

Trong **AI_MACHINE_LEARNING**, ta chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển; sau đó phân tích sai số và khả năng khái quát hóa. Với cây quyết định, một đặc điểm cần hiểu rõ là **tính không ổn định (instability)**: thay đổi nhỏ trong dữ liệu huấn luyện có thể làm cây học ra cấu trúc khác đáng kể.

Một cây có thể chọn một đặc trưng và ngưỡng chia ở nút gốc. Nếu chỉ vài mẫu được thêm, bớt hoặc đổi nhãn, một phép chia cạnh tranh khác có thể trở thành tốt nhất. Khi nút gốc đổi, toàn bộ các nhánh phía dưới cũng có thể thay đổi. Hiện tượng này thường được gọi là độ nhạy cao với dữ liệu huấn luyện hoặc phương sai cao của mô hình.

Bài học này giải thích nguyên nhân, cách đo và cách giảm tính không ổn định. Sau bài học, bạn có thể:

1. Phân biệt tính không ổn định của cây với data drift và concept drift.
2. Giải thích vì sao một thay đổi nhỏ ở dữ liệu có thể làm thay đổi nhiều nút.
3. Đo độ ổn định của dự đoán và cấu trúc cây qua nhiều mẫu huấn luyện.
4. Dùng pruning, giới hạn độ sâu và kích thước lá để kiểm soát độ nhạy.
5. Hiểu vì sao bagging và Random Forest thường giảm phương sai của cây đơn.
6. Thiết kế đánh giá lặp lại để biết mô hình có đáng tin cậy khi dữ liệu biến động hay không.

## 1. Tính không ổn định của cây quyết định là gì?

### 1.1. Hai bộ dữ liệu gần nhau có thể tạo hai cây khác nhau

Giả sử một cây phân loại email dùng số lần xuất hiện của từ khóa, độ dài thư và số liên kết. Ở nút gốc, cây đang cân nhắc hai phép chia:

- Số liên kết <= 2, với Gini gain là 0,121.
- Số lần xuất hiện từ khóa <= 3, với Gini gain là 0,119.

Hai phép chia có chất lượng gần nhau. Nếu một vài mẫu được thêm vào hoặc nhãn của một mẫu thay đổi, gain của phép chia thứ hai có thể vượt phép chia thứ nhất. Cây sẽ chọn nút gốc khác, rồi các tập con ở những tầng sau cũng thay đổi. Một biến động nhỏ trong dữ liệu có thể tạo ra khác biệt lớn trong cấu trúc.

Đó là tính không ổn định của cây. Nó đặc biệt dễ xuất hiện khi:

- Có nhiều phép chia ứng viên với mức giảm impurity gần bằng nhau.
- Tập huấn luyện nhỏ hoặc có nhiều nhiễu.
- Một số mẫu có ảnh hưởng lớn, nằm gần ngưỡng chia.
- Cây được phép phát triển sâu và tạo các lá chứa rất ít mẫu.
- Đặc trưng tương quan hoặc có nhiều giá trị gần nhau, tạo nhiều cách phân hoạch cạnh tranh.

### 1.2. Phân biệt độ ổn định cấu trúc và độ ổn định dự đoán

Hai cây có thể có cấu trúc khác nhau nhưng vẫn dự đoán giống nhau trên hầu hết dữ liệu. Ngược lại, hai cây có cấu trúc gần giống nhau vẫn có thể đưa ra dự đoán khác nhau cho các điểm gần ranh giới.

Vì vậy, nên xem xét ít nhất hai khía cạnh:

- **Structural stability:** các cây học được có chọn cùng đặc trưng, ngưỡng, nhánh và cấu trúc tương tự hay không.
- **Prediction stability:** các cây có đưa ra cùng nhãn hoặc điểm dự đoán trên một tập tham chiếu cố định hay không.

Đối với mục tiêu triển khai, độ ổn định dự đoán thường quan trọng trực tiếp hơn. Độ ổn định cấu trúc hữu ích khi cần giải thích cây, kiểm tra quy tắc hoặc kiểm toán mô hình.

### 1.3. Tính không ổn định không đồng nghĩa mô hình luôn kém

Một cây có cấu trúc khác nhau giữa các mẫu bootstrap vẫn có thể đạt metric dự đoán tương tự. Nếu các cây đều dự đoán tốt trên dữ liệu mới, sự thay đổi cấu trúc chưa chắc là vấn đề nghiệp vụ.

Ngược lại, nếu các cây dự đoán khác nhau nhiều trên cùng một điểm, hoặc metric thay đổi mạnh giữa các lần huấn luyện, mô hình có thể nhạy với cách lấy mẫu và cần được kiểm soát thêm.

## 2. Vì sao cây quyết định nhạy với dữ liệu?

### 2.1. Chọn split theo phép tối ưu rời rạc

Ở mỗi nút, thuật toán tìm phép chia tốt nhất trong tập ứng viên dựa trên mức giảm impurity. Với phân loại, có thể là Gini gain hoặc information gain; với hồi quy, có thể là giảm MSE hoặc MAE.

Giả sử hai split A và B có gain:

\[
\Delta I_A=0{,}120,\qquad
\Delta I_B=0{,}119.
\]

Chênh lệch chỉ là 0,001. Một thay đổi nhỏ trong tần suất lớp hoặc giá trị mục tiêu có thể đảo thứ tự hai ứng viên. Vì thuật toán chọn ứng viên tốt nhất theo thứ tự, thay đổi nhỏ của dữ liệu có thể gây thay đổi rời rạc ở cấu trúc cây.

### 2.2. Thay đổi ở nút gốc lan xuống các tầng dưới

Nút gốc quyết định cách chia toàn bộ tập huấn luyện. Khi nút gốc thay đổi:

1. Tập mẫu đi vào mỗi nhánh thay đổi.
2. Phân phối nhãn hoặc giá trị mục tiêu ở từng nhánh thay đổi.
3. Các phép chia tốt nhất tại tầng kế tiếp cũng thay đổi.
4. Cấu trúc cây có thể khác ở nhiều nhánh, không chỉ tại nút gốc.

Đây là hiệu ứng dây chuyền khiến một thay đổi nhỏ trong dữ liệu có thể tạo cây khác nhiều.

### 2.3. Cây sâu và lá nhỏ dễ học nhiễu

Nếu cây được phép phát triển sâu, nó có thể tạo các nút dựa trên một số rất ít mẫu. Chỉ cần thay đổi một mẫu, một nhánh nhỏ có thể biến mất hoặc chuyển sang nhãn khác.

Ví dụ, một lá có 3 mẫu, cả 3 đều thuộc lớp A. Nếu một mẫu được thay nhãn thành B, tỷ lệ lớp đổi từ 100% A sang 67% A và 33% B. Nếu lá tiếp tục được chia sâu, thay đổi đó có thể ảnh hưởng mạnh tới quy tắc dự đoán.

Giới hạn độ sâu, tăng số mẫu tối thiểu ở lá và pruning có thể giảm độ nhạy này.

### 2.4. Nhiễu nhãn và ngoại lệ

Một nhãn sai có thể khiến cây tạo ra nhánh riêng để giải thích một mẫu bất thường. Với hồi quy, một giá trị mục tiêu cực lớn có thể làm MSE tăng mạnh và kéo phép chia về phía ngoại lệ đó.

Trước khi tăng regularization, cần kiểm tra:

- Nhãn có được gán nhất quán không?
- Ngoại lệ là lỗi đo lường hay trường hợp hiếm nhưng có thật?
- Một thực thể có xuất hiện nhiều lần và làm mẫu bị lặp trọng số không?
- Dữ liệu train có đại diện cho môi trường triển khai không?

Regularization giúp hạn chế cây ghi nhớ nhiễu, nhưng không thay thế kiểm soát chất lượng dữ liệu.

## 3. Phân biệt instability, sampling variation và data drift

### 3.1. Sampling variation

Sampling variation là khác biệt tự nhiên giữa các mẫu huấn luyện được lấy từ cùng một phân phối. Nếu thu thập một mẫu khác từ cùng quần thể, các tỷ lệ lớp, giá trị đặc trưng và ví dụ cụ thể sẽ hơi khác.

Đánh giá qua bootstrap hoặc repeated subsampling giúp ước lượng cây nhạy đến đâu với biến động lấy mẫu này.

### 3.2. Data drift

Data drift là thay đổi trong phân phối dữ liệu đầu vào theo thời gian, chẳng hạn khách hàng dùng từ ngữ mới, kênh giao dịch mới xuất hiện hoặc thiết bị đo thay đổi. Có thể biểu diễn:

\[
P_{\text{train}}(X)\ne P_{\text{deploy}}(X).
\]

Data drift có thể khiến cây không còn phù hợp, ngay cả khi thuật toán vốn ổn định trên các mẫu lấy từ phân phối train.

### 3.3. Concept drift

Concept drift là thay đổi quan hệ giữa đặc trưng và mục tiêu:

\[
P_{\text{train}}(Y\mid X)\ne P_{\text{deploy}}(Y\mid X).
\]

Ví dụ, cùng một mẫu hành vi giao dịch trước đây thường là hợp lệ nhưng sau khi phương thức gian lận thay đổi, mẫu đó có thể mang ý nghĩa khác.

### 3.4. Bảng phân biệt

| Hiện tượng | Điều thay đổi | Câu hỏi chẩn đoán |
|---|---|---|
| Sampling variation | Các mẫu được rút từ cùng phân phối | Nếu lấy một mẫu train khác, cây có đổi nhiều không? |
| Model instability | Cấu trúc/dự đoán nhạy với thay đổi dữ liệu hoặc thuật toán | Các lần fit gần nhau có tạo quy tắc và dự đoán khác nhau không? |
| Data drift | Phân phối X thay đổi | Dữ liệu đầu vào hiện tại có khác train không? |
| Concept drift | Quan hệ X–Y thay đổi | Cùng đặc trưng có còn liên hệ với nhãn như trước không? |

Các hiện tượng có thể đồng thời xuất hiện. Ví dụ, dữ liệu mới vừa có phân phối khác, vừa làm cây đơn thay đổi mạnh. Cần đo riêng độ ổn định qua resampling và thay đổi phân phối theo thời gian để tìm đúng nguyên nhân.

## 4. Đo độ ổn định qua nhiều lần huấn luyện

### 4.1. Giữ một tập tham chiếu cố định

Để so sánh các mô hình được huấn luyện trên các mẫu khác nhau, hãy đánh giá chúng trên cùng một tập tham chiếu cố định. Tập này có thể là validation được giữ riêng, hoặc một tập quan sát không dùng trong các lần fit.

Với M cây \(T_1,\ldots,T_M\), prediction agreement trên tập tham chiếu có thể tính:

\[
A=\frac{1}{M}\sum_{i=1}^{M}
\frac{1}{n}\sum_{j=1}^{n}
\mathbb{1}\left[\hat y_{ij}=\operatorname{mode}_{r}(\hat y_{rj})\right].
\]

Đại lượng này đo tỷ lệ dự đoán của từng cây trùng với nhãn dự đoán phổ biến nhất của các cây tại mỗi mẫu. Nó dễ diễn giải nhưng không thay thế metric so với nhãn thật.

Một cách khác là tính **pairwise agreement**: với mỗi cặp cây, đếm tỷ lệ mẫu mà hai cây dự đoán giống nhau rồi lấy trung bình trên các cặp. Giá trị gần 1 nghĩa là dự đoán giữa các lần fit đồng thuận cao.

### 4.2. Đo độ phân tán của điểm dự đoán

Với hồi quy, có thể tính phương sai dự đoán trên mỗi mẫu tham chiếu:

\[
V_j=\operatorname{Var}\left(
\hat y_{1j},\hat y_{2j},\ldots,\hat y_{Mj}
\right).
\]

Sau đó xem trung bình, trung vị hoặc phân vị cao của \(V_j\). Mẫu có phương sai lớn là những điểm mà dự đoán nhạy với tập huấn luyện.

Với phân loại có xác suất, nếu estimator hỗ trợ `predict_proba`, có thể đo độ lệch chuẩn xác suất lớp dương giữa các lần fit. Cần nhớ xác suất của cây đơn có thể chưa được calibration; độ ổn định xác suất không đồng nghĩa xác suất chính xác.

### 4.3. Đo độ ổn định cấu trúc

Có thể ghi nhận:

- Tần suất mỗi đặc trưng được chọn ở nút gốc hoặc các tầng nông.
- Phân phối ngưỡng chia của một đặc trưng qua các lần fit.
- Độ sâu, số lá và số nút của cây.
- Tỷ lệ mẫu tham chiếu đi vào cùng một lá giữa các cây.
- Mức tương đồng giữa tập đặc trưng được sử dụng.

Một thước đo đơn giản cho hai tập đặc trưng A và B là Jaccard:

\[
J(A,B)=\frac{|A\cap B|}{|A\cup B|}.
\]

Jaccard gần 1 nghĩa là hai cây dùng các đặc trưng giống nhau. Tuy nhiên, nếu có các đặc trưng tương quan mạnh, cây có thể thay một đặc trưng bằng một đặc trưng tương đương mà dự đoán vẫn ổn định. Vì vậy, không nên chỉ dựa vào tần suất feature importance hoặc một chỉ số cấu trúc.

### 4.4. Đo hiệu năng và độ biến thiên giữa các lần fit

Ngoài prediction agreement, hãy tính metric trên từng lần fit:

- Classification: accuracy, macro F1, recall từng lớp, balanced accuracy, PR-AUC.
- Regression: MAE, RMSE, R² và sai số theo phân khúc.

Báo cáo trung bình cùng độ lệch chuẩn hoặc khoảng phân vị. Một mô hình có metric trung bình cao nhưng biến thiên rất lớn có thể rủi ro hơn mô hình có metric tương đương nhưng ổn định hơn.

## 5. Ví dụ bootstrap với scikit-learn

Ví dụ dưới đây tạo nhiều cây từ các mẫu bootstrap của cùng tập train. Tất cả cây được so sánh trên một tập validation cố định. Bootstrap lấy mẫu có hoàn lại nên mỗi tập bootstrap có thể chứa bản sao của một số mẫu và bỏ qua một số mẫu khác.

### 5.1. Tạo dữ liệu và chia tập

```python
import numpy as np
from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split

X, y = make_classification(
    n_samples=2500,
    n_features=10,
    n_informative=6,
    n_redundant=2,
    class_sep=0.9,
    flip_y=0.03,
    random_state=42,
)

X_train, X_val, y_train, y_val = train_test_split(
    X,
    y,
    test_size=0.30,
    stratify=y,
    random_state=42,
)
```

### 5.2. Huấn luyện nhiều cây trên bootstrap

```python
from sklearn.tree import DecisionTreeClassifier
from sklearn.utils import resample
from sklearn.metrics import f1_score, accuracy_score

n_models = 30
predictions = []
scores = []
trees = []

for seed in range(n_models):
    X_boot, y_boot = resample(
        X_train,
        y_train,
        replace=True,
        n_samples=len(y_train),
        stratify=y_train,
        random_state=seed,
    )

    tree = DecisionTreeClassifier(
        criterion="gini",
        max_depth=None,
        min_samples_leaf=1,
        random_state=seed,
    )
    tree.fit(X_boot, y_boot)

    pred = tree.predict(X_val)
    predictions.append(pred)
    trees.append(tree)
    scores.append({
        "accuracy": accuracy_score(y_val, pred),
        "macro_f1": f1_score(
            y_val, pred, average="macro", zero_division=0
        ),
        "depth": tree.get_depth(),
        "leaves": tree.get_n_leaves(),
    })

predictions = np.asarray(predictions)
```

### 5.3. Tính prediction agreement và độ biến thiên

```python
import pandas as pd

# Pairwise agreement trên cùng tập validation.
pairwise = []
for i in range(n_models):
    for j in range(i + 1, n_models):
        pairwise.append(np.mean(predictions[i] == predictions[j]))

# Tỷ lệ mẫu validation mà các cây không đồng thuận hoàn toàn.
disagreement_per_sample = 1.0 - np.mean(
    predictions == predictions[0:1, :],
    axis=0,
)

score_table = pd.DataFrame(scores)
print(score_table.describe().round(3))
print("Mean pairwise agreement:", np.mean(pairwise).round(3))
print(
    "Validation samples with any disagreement:",
    np.mean(np.any(predictions != predictions[0], axis=0)).round(3),
)
print(
    "Mean disagreement vs first tree:",
    disagreement_per_sample.mean().round(3),
)
```

Trong đoạn mã, `disagreement_per_sample` so sánh các cây với cây đầu tiên; nó không phải phương sai dự đoán chuẩn hóa và phụ thuộc vào cây tham chiếu. Pairwise agreement là phép đo đối xứng hơn. Cả hai chỉ đo sự đồng thuận giữa mô hình, không nói mô hình đúng hay sai so với nhãn thật.

Có thể chạy lại quy trình với cây được giới hạn `max_depth`, `min_samples_leaf` hoặc `ccp_alpha`, rồi so sánh phân phối metric và pairwise agreement. Không chọn cấu hình chỉ vì agreement cao: một cây luôn dự đoán lớp đa số có thể đồng thuận cao nhưng recall lớp thiểu số bằng 0.

## 6. Giảm tính không ổn định của cây đơn

### 6.1. Giới hạn độ sâu

Tham số `max_depth` giới hạn số tầng của cây. Cây nông hơn có ít cơ hội tạo các quy tắc quá cụ thể cho một vài mẫu. Tuy nhiên, giới hạn quá mạnh có thể gây underfitting.

Nên thử một dải giá trị và chọn bằng validation/cross-validation, không mặc định độ sâu nhỏ nhất là tốt nhất.

### 6.2. Tăng số mẫu tối thiểu ở lá

`min_samples_leaf` yêu cầu mỗi lá có ít nhất một số mẫu nhất định. Lá lớn hơn thường giảm biến động do một vài quan sát đơn lẻ và tạo dự đoán ít cực đoan hơn.

`min_samples_split` giới hạn nút cần có bao nhiêu mẫu trước khi được xét chia. Hai tham số có liên hệ nhưng không giống nhau:

- `min_samples_split` kiểm soát điều kiện được phép thử chia nút.
- `min_samples_leaf` kiểm soát số mẫu phải còn lại ở mỗi lá sau khi chia.

Trong nhiều bài toán, tăng `min_samples_leaf` là cách trực tiếp để tránh các lá quá nhỏ.

### 6.3. Giảm impurity tối thiểu

`min_impurity_decrease` yêu cầu một split tạo mức giảm impurity có trọng số đủ lớn. Nó hạn chế những phép chia chỉ cải thiện rất ít trên tập huấn luyện.

Ngưỡng quá cao có thể bỏ qua tín hiệu yếu nhưng thật; ngưỡng quá thấp có thể cho phép cây tiếp tục chia theo nhiễu. Hãy điều chỉnh cùng các tham số khác bằng validation.

### 6.4. Cost-complexity pruning

Cost-complexity pruning cân bằng độ phù hợp của cây với số lượng lá. Một dạng mục tiêu:

\[
R_\alpha(T)=R(T)+\alpha|T|,
\]

trong đó \(R(T)\) là tổng impurity/chi phí của cây T theo định nghĩa của estimator, \(|T|\) là số lá và \(\alpha\) điều khiển mức phạt độ phức tạp.

Alpha lớn hơn thường tạo cây nhỏ hơn. Trong scikit-learn, có thể dùng `cost_complexity_pruning_path` để lấy các giá trị `ccp_alpha` ứng viên, sau đó đánh giá trên validation hoặc cross-validation.

### 6.5. Kiểm soát dữ liệu và đặc trưng

Regularization không giải quyết mọi nguồn biến động. Cần chuẩn hóa quy trình làm sạch và quy tắc gán nhãn; xử lý trùng lặp theo khóa thực thể/sự kiện đúng; xem xét đặc trưng có nhiều mức hiếm hoặc nhiều giá trị gần nhau; kiểm tra các biến tương quan mạnh và ý nghĩa nghiệp vụ; và bảo đảm các lần lấy mẫu đại diện cho cùng đối tượng mục tiêu.

Nếu nhãn thay đổi do người gán nhãn không nhất quán, tăng độ sâu hay giảm độ sâu đều không sửa được nguyên nhân gốc.

## 7. Bagging và Random Forest giảm phương sai như thế nào?

### 7.1. Bagging

**Bagging (Bootstrap Aggregating)** huấn luyện nhiều mô hình trên các mẫu bootstrap khác nhau rồi tổng hợp dự đoán:

- Phân loại: bỏ phiếu đa số hoặc trung bình xác suất.
- Hồi quy: trung bình dự đoán của các mô hình.

Một cây đơn có thể thay đổi mạnh khi dữ liệu thay đổi. Trung bình nhiều cây giúp triệt tiêu một phần biến động riêng lẻ, nhờ đó giảm phương sai dự đoán.

Nếu các cây có phương sai \(\sigma^2\) và tương quan cặp là \(\rho\), phương sai trung bình của M cây (trong mô hình đơn giản với phương sai và tương quan đồng nhất) là:

\[
\operatorname{Var}(\bar f)
=\sigma^2\left(\rho+\frac{1-\rho}{M}\right).
\]

Khi M tăng, thành phần \((1-\rho)/M\) giảm, nhưng phần \(\rho\) còn lại không biến mất. Nếu mọi cây giống hệt nhau (\(\rho\approx1\)), lấy trung bình không giảm được bao nhiêu phương sai.

### 7.2. Random Forest

Random Forest kết hợp bootstrap với việc chọn ngẫu nhiên một tập con đặc trưng tại mỗi lần tìm split. Điều này làm các cây bớt tương quan với nhau, giúp phép tổng hợp có hiệu quả giảm phương sai hơn bagging các cây rất giống nhau.

Các tham số quan trọng:

- `n_estimators`: số cây trong rừng.
- `max_features`: số đặc trưng được xét khi tìm split.
- `max_depth`, `min_samples_leaf`: độ phức tạp của từng cây.
- `bootstrap`: có lấy mẫu bootstrap hay không.

Tăng số cây thường làm dự đoán ổn định hơn đến một mức bão hòa, nhưng tăng chi phí bộ nhớ và suy luận. Random Forest không bảo đảm luôn ổn định hoặc chính xác hơn; cần đánh giá trên dữ liệu phù hợp.

### 7.3. Đổi lại giữa khả năng giải thích và ổn định

Một cây đơn có thể được trực quan hóa thành quy tắc if/else và dễ giải thích hơn một rừng nhiều cây. Random Forest thường ổn định dự đoán hơn, nhưng khó giải thích bằng một chuỗi quy tắc duy nhất.

Nếu nghiệp vụ cần một cây đơn để kiểm toán, hãy ưu tiên pruning, giới hạn độ sâu và đánh giá stability. Nếu mục tiêu chính là dự đoán ổn định, ensemble có thể là lựa chọn tốt hơn, kèm công cụ giải thích phù hợp.

## 8. Thiết kế thí nghiệm đánh giá độ ổn định

### 8.1. Repeated holdout hoặc bootstrap

Một quy trình đơn giản:

1. Giữ riêng test cuối cùng.
2. Tạo nhiều tập train bằng bootstrap hoặc repeated subsampling từ phần train.
3. Fit cùng cấu hình cây trên từng tập.
4. Dự đoán trên cùng một validation cố định.
5. Tính metric từng lần, pairwise agreement và biến động cấu trúc.
6. Lặp lại cho cấu hình cây đã regularize hoặc ensemble.

Nếu dữ liệu có nhóm, không bootstrap từng dòng một cách tùy tiện. Cần lấy mẫu theo đơn vị độc lập (ví dụ khách hàng, bệnh nhân, thiết bị) để giữ đúng cấu trúc phụ thuộc. Với dữ liệu thời gian, bootstrap ngẫu nhiên có thể phá vỡ thứ tự thời gian; cân nhắc rolling-origin hoặc block bootstrap phù hợp.

### 8.2. Đọc kết quả

| Quan sát | Diễn giải có thể có | Việc nên kiểm tra |
|---|---|---|
| Metric trung bình tốt, độ lệch chuẩn thấp | Hiệu năng tương đối ổn định trong các lần lấy mẫu | Xem thêm nhóm hiếm và giai đoạn mới |
| Metric trung bình tốt, biến động cao | Kết quả phụ thuộc mẫu huấn luyện | Tăng regularization, kiểm tra nhãn và nhóm mẫu |
| Cấu trúc cây thay đổi, dự đoán gần như giống nhau | Có nhiều quy tắc tương đương | Kiểm tra giải thích và độ ổn định feature importance |
| Cấu trúc và dự đoán đều thay đổi mạnh | Mô hình nhạy với dữ liệu | Pruning, bagging, cải thiện dữ liệu hoặc đổi mô hình |
| Agreement cao nhưng metric thấp | Các mô hình đồng thuận nhưng cùng sai | Kiểm tra bias, nhãn và độ đại diện |

### 8.3. Không dùng test để chọn regularization

Nếu thử nhiều độ sâu, số mẫu lá và ccp_alpha rồi chọn cấu hình có kết quả tốt nhất trên test, test đã trở thành validation. Metric cuối sẽ lạc quan.

Chọn cấu hình bằng cross-validation hoặc validation; giữ test chỉ cho đánh giá cuối. Nếu số dữ liệu ít, nested cross-validation có thể giúp ước lượng hiệu năng sau quá trình chọn siêu tham số.

## 9. Thực hành so sánh cây đơn, cây regularized và Random Forest

Đoạn mã sau so sánh ba cấu hình trên cùng một validation. Mục tiêu là xem metric và độ ổn định giữa các lần lấy mẫu, không chỉ so sánh một lần fit.

```python
import numpy as np
import pandas as pd
from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.utils import resample
from sklearn.metrics import f1_score, balanced_accuracy_score

X, y = make_classification(
    n_samples=3000,
    n_features=15,
    n_informative=7,
    n_redundant=4,
    weights=[0.8, 0.2],
    flip_y=0.02,
    random_state=13,
)

X_train, X_val, y_train, y_val = train_test_split(
    X, y,
    test_size=0.25,
    stratify=y,
    random_state=13,
)

def make_estimators(seed):
    return {
        "deep_tree": DecisionTreeClassifier(
            max_depth=None,
            min_samples_leaf=1,
            random_state=seed,
        ),
        "regularized_tree": DecisionTreeClassifier(
            max_depth=5,
            min_samples_leaf=15,
            ccp_alpha=0.001,
            random_state=seed,
        ),
        "random_forest": RandomForestClassifier(
            n_estimators=200,
            max_features="sqrt",
            min_samples_leaf=3,
            bootstrap=False,
            random_state=seed,
            n_jobs=-1,
        ),
    }

n_repeats = 20
predictions = {name: [] for name in make_estimators(0)}
records = []

for seed in range(n_repeats):
    X_boot, y_boot = resample(
        X_train,
        y_train,
        replace=True,
        n_samples=len(y_train),
        stratify=y_train,
        random_state=seed,
    )

    # Giữ random_state cố định để tập trung đo ảnh hưởng của mẫu bootstrap.
    for name, estimator in make_estimators(0).items():
        estimator.fit(X_boot, y_boot)
        pred = estimator.predict(X_val)
        predictions[name].append(pred)
        records.append({
            "model": name,
            "macro_f1": f1_score(
                y_val, pred, average="macro", zero_division=0
            ),
            "balanced_accuracy": balanced_accuracy_score(y_val, pred),
            "depth": (
                estimator.get_depth()
                if hasattr(estimator, "get_depth")
                else np.nan
            ),
            "leaves": (
                estimator.get_n_leaves()
                if hasattr(estimator, "get_n_leaves")
                else np.nan
            ),
        })

predictions = {
    name: np.asarray(runs)
    for name, runs in predictions.items()
}

summary = pd.DataFrame(records).groupby("model").agg(
    macro_f1_mean=("macro_f1", "mean"),
    macro_f1_std=("macro_f1", "std"),
    balanced_accuracy_mean=("balanced_accuracy", "mean"),
    balanced_accuracy_std=("balanced_accuracy", "std"),
    depth_mean=("depth", "mean"),
    leaves_mean=("leaves", "mean"),
)
print(summary.round(3))

for name, runs in predictions.items():
    agreements = []
    for i in range(len(runs)):
        for j in range(i + 1, len(runs)):
            agreements.append(np.mean(runs[i] == runs[j]))
    print(name, "pairwise agreement:", round(float(np.mean(agreements)), 3))
```

Đây là khung thí nghiệm. Kết quả cụ thể phụ thuộc phiên bản thư viện và môi trường chạy. Random Forest tắt bootstrap nội bộ trong ví dụ để tránh lấy mẫu lồng; phần biến động giữa các lần fit đến từ bootstrap bên ngoài, còn random_state của estimator được giữ cố định. Với Random Forest, `get_depth()` và `get_n_leaves()` thuộc từng cây con chứ không phải toàn bộ rừng, nên ví dụ để NaN cho hai cột cấu trúc của rừng. Pairwise agreement so sánh dự đoán của các lần huấn luyện trên cùng validation.

Trong ứng dụng thật, nên thêm test cuối độc lập, đo thời gian fit/predict, bộ nhớ và metric theo phân khúc. Không chọn mô hình chỉ vì pairwise agreement cao; phải xét đồng thời chất lượng dự đoán.

## 10. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Kết luận cây ổn định từ một lần fit | Không thấy biến động do lấy mẫu | Lặp lại bằng bootstrap/repeated split |
| Chỉ so sánh cấu trúc cây | Có thể bỏ qua dự đoán vẫn ổn định | Đo cả prediction agreement và metric |
| Chỉ so sánh dự đoán | Có thể bỏ qua quy tắc thay đổi khi cần giải thích | Theo dõi split, độ sâu, số lá và feature |
| Dùng cây quá sâu | Dễ tạo lá ít mẫu và học nhiễu | Giới hạn depth, tăng min_samples_leaf, pruning |
| Bootstrap từng dòng khi dữ liệu có nhóm | Phá vỡ phụ thuộc giữa các mẫu | Lấy mẫu theo nhóm độc lập |
| Random split cho dữ liệu thời gian | Đánh giá không phản ánh triển khai | Dùng time split/rolling-origin |
| Chọn ccp_alpha bằng test | Leakage từ quá trình chọn mô hình | Chọn trên validation/CV |
| Tăng regularization quá mạnh | Cây underfit và bỏ tín hiệu | Đánh giá trade-off bias–variance |
| Cho rằng Random Forest luôn ổn định | Ensemble vẫn có thể lệch hoặc drift | Đo lại trên dữ liệu mới và theo nhóm |

## 11. Bài tập tự luyện

**Bài 1 — Split gần hòa.** Một nút có hai phép chia với impurity gain lần lượt 0,121 và 0,119. Vì sao một thay đổi nhỏ trong dữ liệu có thể làm cây chọn phép chia khác? Điều gì có thể xảy ra với các tầng sau?

**Bài 2 — Lá nhỏ.** Một lá có 4 mẫu cùng nhãn A. Nếu một mẫu đổi nhãn thành B, tỷ lệ lớp mới là bao nhiêu? Vì sao lá nhỏ làm dự đoán nhạy hơn?

**Bài 3 — Agreement.** Ba cây dự đoán trên một mẫu lần lượt là A, A, B. Pairwise agreement trên ba cặp cây là bao nhiêu?

**Bài 4 — Cấu trúc và dự đoán.** Hai cây có nút gốc khác nhau nhưng dự đoán giống nhau trên 98% validation. Bạn kết luận gì về structural stability và prediction stability?

**Bài 5 — Bootstrap.** Vì sao các tập bootstrap có thể tạo cây khác nhau dù cùng được lấy từ một tập train gốc? Vì sao phải dùng chung validation khi so sánh dự đoán?

**Bài 6 — Drift.** Phân biệt sampling variation, data drift và concept drift bằng một ví dụ hệ thống phát hiện gian lận.

**Bài 7 — Regularization.** Nêu tác động khác nhau của max_depth, min_samples_leaf và min_impurity_decrease. Vì sao không thể chỉ tăng tất cả lên mức lớn nhất?

**Bài 8 — Ensemble.** Với phương sai mỗi cây là \(\sigma^2\), tương quan cặp là \(\rho=0,2\), và M=10 cây, dùng công thức đơn giản để tính phương sai của trung bình dự đoán theo tỷ lệ \(\sigma^2\).

**Bài 9 — Chọn đánh giá.** Dữ liệu có nhiều giao dịch của cùng khách hàng. Vì sao bootstrap từng dòng có thể đánh giá sai độ ổn định? Đơn vị lấy mẫu nên là gì?

**Bài 10 — Diễn giải kết quả.** Một Random Forest có pairwise agreement cao nhưng macro F1 thấp. Nêu hai nguyên nhân có thể và cách điều tra.

<details>
<summary>Gợi ý đáp án — mở sau khi tự giải</summary>

1. Hai gain gần nhau; vài mẫu thay đổi tỷ lệ lớp hoặc giá trị mục tiêu có thể đảo thứ tự. Khi nút gốc đổi, tập mẫu ở mỗi nhánh đổi và các split phía dưới cũng đổi.
2. Tỷ lệ mới là 3/4 = 75% A và 1/4 = 25% B. Một mẫu chiếm 25% dữ liệu lá nên ảnh hưởng lớn tới phân phối và có thể làm nhãn đa số/ước lượng thay đổi.
3. Có ba cặp: A-A giống nhau, A-B khác, A-B khác; agreement = 1/3 ≈ 33,3%.
4. Structural stability thấp ở nút gốc; prediction stability cao trên validation. Nếu cần giải thích quy tắc, vẫn cần điều tra; nếu mục tiêu là dự đoán, sự đồng thuận 98% là tín hiệu tích cực nhưng vẫn cần metric so với nhãn thật.
5. Bootstrap lấy mẫu có hoàn lại nên thành phần và tần suất mẫu thay đổi. Dùng cùng validation để mọi mô hình được so sánh trên cùng các quan sát, tránh khác biệt do tập đánh giá.
6. Sampling variation: lấy mẫu train khác từ cùng phân phối giao dịch. Data drift: loại thiết bị hoặc kênh giao dịch mới làm phân phối đặc trưng thay đổi. Concept drift: thủ đoạn mới khiến cùng một kiểu hành vi có quan hệ khác với nhãn gian lận.
7. max_depth giới hạn số tầng; min_samples_leaf yêu cầu số mẫu tối thiểu ở mỗi lá; min_impurity_decrease yêu cầu split phải cải thiện đủ nhiều. Đặt quá mạnh có thể làm cây quá đơn giản và underfit.
8. \(\operatorname{Var}(\bar f)/\sigma^2=0,2+(1-0,2)/10=0,28\).
9. Các dòng của cùng khách hàng phụ thuộc nhau; bootstrap từng dòng coi chúng độc lập và có thể làm cùng khách xuất hiện lặp lại. Nên bootstrap theo khách hàng hoặc thực thể độc lập.
10. Các cây có thể đồng thuận về một dự đoán sai do bias, dữ liệu/nhãn sai hoặc phân phối lệch; kiểm tra confusion matrix, recall từng lớp, prevalence, calibration và các phân khúc.

</details>

## 12. Tổng kết

Cây quyết định có thể không ổn định vì thuật toán chọn split tối ưu trong một tập ứng viên rời rạc. Khi nhiều split có gain gần nhau, thay đổi nhỏ của mẫu, nhãn hoặc giá trị đặc trưng có thể làm nút gốc đổi; các nhánh phía dưới sau đó cũng thay đổi. Cây sâu và lá nhỏ thường nhạy hơn với nhiễu và biến động lấy mẫu.

Đánh giá tính không ổn định cần xem cả cấu trúc và dự đoán trên một tập tham chiếu cố định, đồng thời báo cáo độ biến thiên metric qua nhiều lần huấn luyện. Bootstrap, repeated subsampling và đánh giá theo nhóm/thời gian giúp phản ánh đúng đơn vị độc lập của dữ liệu.

Giới hạn độ sâu, tăng kích thước lá, yêu cầu mức giảm impurity tối thiểu và cost-complexity pruning có thể giảm độ nhạy của cây đơn. Bagging và Random Forest giảm phương sai bằng cách tổng hợp nhiều cây ít tương quan hơn. Dù dùng cách nào, cần phân biệt instability do lấy mẫu với data drift/concept drift, chọn cấu hình bằng validation và đánh giá cuối trên test độc lập.
