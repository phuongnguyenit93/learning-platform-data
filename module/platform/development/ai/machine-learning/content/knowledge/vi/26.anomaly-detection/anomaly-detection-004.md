# Local Outlier Factor và độ lệch mật độ cục bộ

## Mục tiêu bài học

Trong **AI_MACHINE_LEARNING**, ta chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển; sau đó phân tích sai số và khả năng khái quát hóa. Với phát hiện bất thường, một quan sát có thể bất thường vì nằm xa phần lớn dữ liệu, nhưng cũng có thể bất thường vì nằm trong một vùng có mật độ thấp hơn rõ rệt so với các láng giềng xung quanh.

**Local Outlier Factor (LOF)** là thuật toán phát hiện bất thường dựa trên mật độ cục bộ. Thay vì chỉ hỏi một điểm cách xa toàn bộ dữ liệu bao nhiêu, LOF so sánh mật độ của điểm với mật độ của các láng giềng gần nó. Cách tiếp cận này hữu ích khi dữ liệu có nhiều cụm với mật độ khác nhau.

Sau bài học, bạn có thể:

1. Phân biệt bất thường toàn cục và bất thường cục bộ.
2. Tính k-distance, reachability distance và local reachability density.
3. Giải thích công thức LOF và ý nghĩa của điểm số lớn hơn, xấp xỉ hoặc nhỏ hơn 1.
4. Chọn số láng giềng k, metric và bước chuẩn hóa phù hợp.
5. Dùng scikit-learn ở chế độ phát hiện ngoại lệ trong tập huấn luyện và chế độ novelty cho dữ liệu mới.
6. Đánh giá kết quả khi nhãn bất thường hiếm hoặc không có sẵn, đồng thời nhận biết giới hạn của LOF.

## 1. Bất thường toàn cục và bất thường cục bộ

### 1.1. Bất thường toàn cục

Một điểm được xem là bất thường toàn cục nếu nó khác biệt đáng kể so với phần lớn dữ liệu. Ví dụ, trong tập giao dịch có giá trị thường nằm trong khoảng vài chục đến vài trăm nghìn đồng, một giao dịch hàng trăm triệu có thể là ứng viên bất thường.

Các phương pháp dựa trên khoảng cách hoặc mật độ toàn cục thường hoạt động tốt khi dữ liệu có một cấu trúc tương đối đồng nhất. Nhưng nếu dữ liệu gồm nhiều nhóm tự nhiên có mật độ khác nhau, một nhóm hợp lệ nhưng thưa có thể bị gắn cờ sai.

### 1.2. Bất thường cục bộ

Một điểm bất thường cục bộ khi mật độ của nó thấp hơn đáng kể so với các điểm lân cận trong vùng xung quanh. Điểm đó có thể không xa toàn bộ dữ liệu, nhưng vẫn lạc lõng trong cụm gần nó.

Ví dụ, dữ liệu khách hàng có:

- Một cụm khách hàng mua hàng thường xuyên, các điểm nằm dày.
- Một cụm khách hàng mua hàng theo mùa, các điểm thưa hơn nhưng vẫn hợp lệ.
- Một khách hàng trong cụm mua hàng thường xuyên có hành vi khác xa những người tương tự.

Một ngưỡng khoảng cách toàn cục có thể đánh dấu cả cụm mua theo mùa là bất thường vì cụm này thưa. LOF so sánh điểm với láng giềng trong chính vùng của nó, nên có cơ hội phân biệt một điểm lạc lõng bên trong cụm dày với một cụm thưa nhưng nhất quán.

### 1.3. LOF không phải mô hình phân loại có giám sát

LOF thường được dùng khi chưa có nhãn bất thường đáng tin cậy. Thuật toán học cấu trúc lân cận từ dữ liệu và gán điểm bất thường; nó không biết một giao dịch có gian lận hay không nếu không có nhãn và kiểm tra nghiệp vụ.

Điểm LOF cao là tín hiệu cần điều tra, không phải kết luận một cá nhân hoặc giao dịch đã vi phạm. Trong ứng dụng, cần kết hợp điểm số với quy tắc nghiệp vụ, dữ liệu bổ sung và quy trình xác minh.

## 2. Ý tưởng của Local Outlier Factor

### 2.1. So sánh mật độ của một điểm với láng giềng

Giả sử p là điểm cần đánh giá và \(N_k(p)\) là tập láng giềng gần nhất của p theo metric đã chọn. LOF thực hiện hai bước chính:

1. Ước lượng mật độ cục bộ quanh p.
2. So sánh mật độ đó với mật độ cục bộ của các điểm trong \(N_k(p)\).

Nếu p có mật độ gần với láng giềng, LOF thường xấp xỉ 1. Nếu mật độ của p thấp hơn đáng kể, LOF lớn hơn 1. Nếu p nằm trong vùng dày hơn láng giềng, LOF có thể nhỏ hơn 1.

### 2.2. Tại sao cần nhiều hơn khoảng cách tới k láng giềng?

Chỉ lấy trung bình khoảng cách từ p đến k láng giềng chưa đủ để đo mật độ cục bộ. Cùng một khoảng cách có thể là bình thường ở một vùng thưa nhưng rất lớn ở vùng dày. LOF cần một thước đo mật độ tương đối để đặt điểm p vào bối cảnh của những điểm gần nó.

Thuật toán xây dựng thước đo này từ k-distance và reachability distance, sau đó so sánh local reachability density giữa p và các láng giềng.

## 3. Các đại lượng dùng để tính LOF

### 3.1. k-distance

Với một điểm o và số láng giềng k, **k-distance(o)** là khoảng cách từ o tới láng giềng thứ k gần nhất. Nếu có nhiều điểm đồng hạng ở đúng khoảng cách thứ k, tập k-distance neighborhood có thể chứa nhiều hơn k điểm:

\[
N_k(o)=\{p\ne o\mid d(o,p)\le k\text{-distance}(o)\}.
\]

Trong cách định nghĩa này, tất cả điểm ở khoảng cách không vượt quá k-distance đều được xem là láng giềng. Vì vậy, số phần tử thực tế của \(N_k(o)\) có thể lớn hơn k khi có ties.

### 3.2. Reachability distance

Khoảng cách tiếp cận (reachability distance) từ p tới o được định nghĩa:

\[
\operatorname{reach\text{-}dist}_k(p,o)
=\max\{k\text{-distance}(o),d(p,o)\}.
\]

Trong đó:

- \(d(p,o)\) là khoảng cách thông thường giữa p và o.
- k-distance(o) là khoảng cách tới láng giềng thứ k của o.

Đại lượng này dùng ngưỡng k-distance của điểm o để làm mượt các khoảng cách rất nhỏ trong vùng dày. Nếu p rất gần o nhưng k-distance(o) lớn hơn, reachability distance được lấy bằng k-distance(o). Cách làm này giúp mật độ không tăng vô hạn chỉ vì một vài điểm gần như trùng nhau.

Lưu ý thứ tự đối số: khi tính reachability distance từ p tới o, ta dùng k-distance của **o**. Đây là chi tiết dễ nhầm trong công thức.

### 3.3. Local reachability density (LRD)

Mật độ tiếp cận cục bộ của p là nghịch đảo khoảng cách tiếp cận trung bình tới các láng giềng:

\[
\operatorname{lrd}_k(p)=
\left(
\frac{1}{|N_k(p)|}
\sum_{o\in N_k(p)}
\operatorname{reach\text{-}dist}_k(p,o)
\right)^{-1}.
\]

Nếu các láng giềng của p nằm gần p theo thang mật độ cục bộ, reachability distance trung bình nhỏ và LRD lớn. Nếu p cách xa các láng giềng tương đối, reachability distance trung bình lớn và LRD nhỏ.

LRD là đại lượng mật độ tương đối theo metric và k đã chọn; không nên diễn giải nó như mật độ xác suất đã chuẩn hóa.

### 3.4. Công thức LOF

LOF của p là tỷ số giữa LRD trung bình của các láng giềng và LRD của chính p:

\[
\operatorname{LOF}_k(p)=
\frac{1}{|N_k(p)|}
\sum_{o\in N_k(p)}
\frac{\operatorname{lrd}_k(o)}
{\operatorname{lrd}_k(p)}.
\]

Có thể viết tương đương:

\[
\operatorname{LOF}_k(p)=
\frac{
\text{LRD trung bình của láng giềng}
}{
\text{LRD của p}
}.
\]

Nếu mật độ của p bằng mật độ trung bình của láng giềng, tỷ số xấp xỉ 1. Nếu mật độ p nhỏ hơn, mẫu số nhỏ và LOF lớn hơn 1. Nếu p dày hơn láng giềng, LOF có thể nhỏ hơn 1.

## 4. Ví dụ tính LOF bằng tay

Giả sử điểm p có ba láng giềng a, b, c. Để minh họa, ta đã tính được:

| Điểm | LRD |
|---|---:|
| p | 0,25 |
| a | 0,50 |
| b | 0,40 |
| c | 0,60 |

LOF của p:

\[
\operatorname{LOF}(p)
=\frac{1}{3}\left(
\frac{0{,}50}{0{,}25}
+\frac{0{,}40}{0{,}25}
+\frac{0{,}60}{0{,}25}
\right).
\]

\[
=\frac{1}{3}(2+1{,}6+2{,}4)=2.
\]

LOF(p) = 2 nghĩa là mật độ tiếp cận của p chỉ bằng khoảng một nửa mật độ LRD trung bình của các láng giềng. Điểm p là ứng viên bất thường cục bộ trong vùng này.

Đây không phải xác suất bất thường 100% hay “mức nguy hiểm gấp đôi”. LOF là tỷ số mật độ cục bộ; ngưỡng gắn cờ cần được chọn theo dữ liệu, chi phí sai lầm và khả năng điều tra.

## 5. Diễn giải điểm LOF

### 5.1. LOF xấp xỉ 1

Nếu:

\[
\operatorname{LOF}_k(p)\approx1,
\]

thì mật độ cục bộ của p tương tự mật độ các láng giềng. Điểm này không nổi bật như một ngoại lệ cục bộ theo k và metric đã chọn.

### 5.2. LOF lớn hơn 1

Nếu LOF(p) lớn hơn 1, mật độ cục bộ của p thấp hơn mật độ của các láng giềng ở mức nào đó. Giá trị càng lớn có thể cho thấy p càng lạc lõng trong vùng lân cận.

Ví dụ, LOF = 1,1 chỉ cho thấy chênh lệch nhỏ; LOF = 3 thể hiện chênh lệch lớn hơn. Tuy nhiên, không có một ngưỡng chung đúng cho mọi bộ dữ liệu. Mật độ, metric, k và chất lượng đặc trưng ảnh hưởng thang điểm.

### 5.3. LOF nhỏ hơn 1

LOF nhỏ hơn 1 có thể xuất hiện khi điểm nằm trong vùng dày hơn các láng giềng của nó. Đây thường không phải dấu hiệu bất thường theo tiêu chí LOF.

### 5.4. Điểm LOF không phải xác suất

LOF không được hiệu chuẩn thành xác suất. Không diễn giải LOF = 2 là xác suất bất thường 2 lần hoặc 200%. Nếu cần xác suất rủi ro, phải xây dựng và đánh giá một mô hình xác suất riêng với nhãn phù hợp, hoặc calibration trên dữ liệu có nhãn đại diện.

## 6. Chọn k và metric

### 6.1. Ảnh hưởng của k

k điều khiển phạm vi lân cận dùng để ước lượng mật độ:

- k nhỏ: LOF nhạy với cấu trúc rất gần, nhưng dễ bị ảnh hưởng bởi nhiễu, điểm trùng và dao động lấy mẫu.
- k lớn: vùng so sánh rộng hơn, có thể làm mờ bất thường nhỏ trong một cụm; đôi khi các cụm khác nhau bị gộp vào cùng vùng lân cận.

Không có k tối ưu cố định. Có thể thử một dải giá trị phù hợp với kích thước dữ liệu, ví dụ 10, 20, 35, 50, rồi kiểm tra top bất thường có ổn định không và có hợp lý theo nghiệp vụ không.

### 6.2. Chọn metric

LOF dựa trên khoảng cách, nên metric quyết định khái niệm “gần”:

- Euclidean (L2): phù hợp với vector số đã được scale hợp lý.
- Manhattan (L1): tổng độ lệch tuyệt đối, đôi khi hữu ích với dữ liệu nhiều chiều hoặc đặc trưng có ý nghĩa cộng.
- Minkowski: họ metric tổng quát, điều chỉnh qua tham số p.
- Cosine distance: có thể phù hợp với vector hướng như văn bản, nhưng cần kiểm tra metric được estimator hỗ trợ và ý nghĩa của độ lớn vector.

Metric sai có thể tạo láng giềng không phản ánh sự tương đồng nghiệp vụ, khiến LOF mất ý nghĩa.

### 6.3. Chuẩn hóa đặc trưng

Giả sử một đặc trưng là thu nhập tính bằng đồng, giá trị hàng triệu; đặc trưng khác là số lần đăng nhập, giá trị từ 0 đến 20. Euclidean distance trên dữ liệu thô sẽ bị thu nhập chi phối.

Có thể dùng StandardScaler, RobustScaler hoặc MinMaxScaler tùy phân phối và ý nghĩa dữ liệu. Các phép scale phải được fit trên tập tham chiếu rồi áp dụng nhất quán cho dữ liệu mới. Nếu có ngoại lệ rất lớn, RobustScaler có thể ít nhạy với ngoại lệ hơn StandardScaler.

Với biến phân loại, cần mã hóa phù hợp; không coi mã số 0, 1, 2 là khoảng cách có ý nghĩa nếu các mức không có thứ tự. Với dữ liệu hỗn hợp, cân nhắc metric hỗn hợp hoặc thiết kế đặc trưng phù hợp trước khi dùng LOF.

### 6.4. Số chiều cao

Trong không gian nhiều chiều, khoảng cách giữa các điểm có thể trở nên kém phân biệt; láng giềng gần nhất không còn “gần” theo nghĩa hữu ích. LOF khi đó có thể khó ước lượng mật độ cục bộ.

Có thể cân nhắc:

- Loại bỏ đặc trưng nhiễu hoặc dư thừa.
- Chọn đặc trưng dựa trên kiến thức miền.
- Giảm chiều bằng PCA hoặc phương pháp phù hợp trước khi tính lân cận.
- Kiểm tra lại xem biến đổi có giữ tín hiệu bất thường cần phát hiện không.

PCA có thể tạo giá trị âm; LOF không yêu cầu dữ liệu không âm nên vẫn có thể áp dụng trên tọa độ PCA, nhưng cần chọn metric và số chiều hợp lý. Giảm chiều cũng có thể loại bỏ tín hiệu bất thường nằm trong các hướng phương sai nhỏ.

## 7. Dùng LOF trong scikit-learn: phát hiện ngoại lệ trong tập huấn luyện

### 7.1. Chế độ outlier detection

Mặc định, `LocalOutlierFactor` dùng để phát hiện ngoại lệ trong chính tập dữ liệu đã fit:

- `fit_predict(X)` trả nhãn +1 cho inlier và -1 cho outlier.
- `negative_outlier_factor_` lưu điểm số âm của LOF trên các mẫu huấn luyện.
- Giá trị `negative_outlier_factor_` càng thấp (âm hơn) thì mẫu càng bất thường theo LOF.

Ví dụ:

```python
import numpy as np
from sklearn.datasets import make_blobs
from sklearn.neighbors import LocalOutlierFactor
from sklearn.preprocessing import RobustScaler

X_normal, _ = make_blobs(
    n_samples=1000,
    centers=[[-2, 0], [2, 0]],
    cluster_std=[0.5, 0.8],
    random_state=42,
)

rng = np.random.default_rng(42)
X_outliers = rng.uniform(
    low=[-6, -5],
    high=[6, 5],
    size=(40, 2),
)
X_all = np.vstack([X_normal, X_outliers])

scaler = RobustScaler()
X_scaled = scaler.fit_transform(X_all)

lof = LocalOutlierFactor(
    n_neighbors=20,
    contamination=40 / len(X_all),
    metric="minkowski",
    p=2,
)
labels = lof.fit_predict(X_scaled)
lof_scores = -lof.negative_outlier_factor_

print("Outliers flagged:", np.sum(labels == -1))
print("Highest LOF scores:", np.sort(lof_scores)[-10:])
```

Trong ví dụ mô phỏng, ta biết có 40 điểm được sinh thêm để minh họa. Với dữ liệu thật, thường không biết chính xác tỷ lệ ngoại lệ; không đặt contamination bằng tỷ lệ mục tiêu nếu không có cơ sở. `contamination` chủ yếu xác định ngưỡng phân loại inlier/outlier (`offset_`) từ điểm số trên tập fit; nó không phải xác suất một điểm là bất thường.

### 7.2. Đọc top điểm bất thường

```python
outlier_order = np.argsort(lof_scores)[::-1]
top_indices = outlier_order[:10]

for index in top_indices:
    print(
        "index =", int(index),
        "| LOF =", round(float(lof_scores[index]), 3),
        "| label =", int(labels[index]),
        "| features =", X_all[index],
    )
```

Điểm có LOF lớn nhất là ứng viên cần xem xét trước. Hãy kiểm tra giá trị gốc và ngữ cảnh nghiệp vụ, vì điểm bất thường có thể là lỗi dữ liệu, hành vi hiếm nhưng hợp lệ hoặc sự kiện đáng quan tâm.

## 8. Dùng LOF để chấm điểm dữ liệu mới với novelty=True

### 8.1. Khác biệt giữa outlier detection và novelty detection

Hai chế độ có cách dùng khác nhau:

- `novelty=False` (mặc định): tìm outlier trong tập dùng để fit; dùng `fit_predict` và `negative_outlier_factor_`.
- `novelty=True`: fit trên một tập tham chiếu được xem là bình thường, sau đó chấm điểm các quan sát mới bằng `predict`, `decision_function` hoặc `score_samples`.

Khi `novelty=True`, các phương thức chấm điểm được thiết kế cho dữ liệu mới chưa tham gia fit. Không dùng `predict`/`score_samples` để đánh giá lại chính các mẫu train như thể chúng là dữ liệu mới; kết quả có thể khác với điểm LOF nội bộ trong quá trình fit.

### 8.2. Ví dụ novelty detection

```python
from sklearn.neighbors import LocalOutlierFactor
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import classification_report

# Tập tham chiếu chỉ gồm các quan sát bình thường đã biết.
X_reference = X_normal[:700]
X_new = np.vstack([X_normal[700:], X_outliers])
y_new = np.r_[
    np.ones(len(X_normal) - 700),
    -np.ones(len(X_outliers)),
]

scaler_new = StandardScaler()
X_reference_scaled = scaler_new.fit_transform(X_reference)
X_new_scaled = scaler_new.transform(X_new)

lof_novelty = LocalOutlierFactor(
    n_neighbors=20,
    contamination="auto",
    novelty=True,
)
lof_novelty.fit(X_reference_scaled)

new_labels = lof_novelty.predict(X_new_scaled)
new_scores = -lof_novelty.score_samples(X_new_scaled)

print("Predicted outliers:", np.sum(new_labels == -1))
print("Top new anomaly scores:", np.sort(new_scores)[-10:])
print(classification_report(
    y_new, new_labels, labels=[1, -1], zero_division=0
))
```

Trong ví dụ novelty, tập tham chiếu chỉ gồm dữ liệu bình thường; các điểm ngoại lệ và phần dữ liệu bình thường còn lại được dùng làm quan sát mới. Trong ứng dụng thật, tập tham chiếu cần được kiểm tra để hạn chế bất thường lọt vào nền. Nếu tập fit chứa nhiều bất thường, LOF có thể xem chúng là một phần cấu trúc bình thường.

Trong chế độ novelty, `score_samples` của scikit-learn trả về giá trị càng thấp càng bất thường. Ví dụ đổi dấu `-score_samples` để tạo một thang điểm mà giá trị lớn hơn biểu thị bất thường hơn. `decision_function` đã trừ ngưỡng offset; giá trị âm được xem là outlier và dương là inlier theo ngưỡng đã fit.

## 9. Đánh giá LOF khi thiếu nhãn

### 9.1. Khi có nhãn kiểm chứng

Nếu có nhãn bất thường đáng tin cậy, có thể đánh giá:

- Precision: trong số điểm bị gắn cờ, bao nhiêu điểm thực sự bất thường.
- Recall: trong số bất thường đã biết, mô hình phát hiện được bao nhiêu.
- F1: cân bằng precision và recall.
- PR-AUC/Average Precision: hữu ích khi lớp bất thường rất hiếm.
- ROC-AUC: đo khả năng xếp hạng trên nhiều ngưỡng, nhưng có thể tạo cảm giác lạc quan khi lớp dương cực hiếm.

Không chỉ báo accuracy. Nếu 99,5% dữ liệu bình thường, một mô hình luôn dự đoán bình thường cũng đạt accuracy 99,5% nhưng không phát hiện được bất thường nào.

### 9.2. Khi không có nhãn

Không có nhãn thì không thể tính precision/recall thực sự. Có thể đánh giá gián tiếp:

- Kiểm tra thủ công top điểm LOF cao nhất với chuyên gia nghiệp vụ.
- Xem điểm số có ổn định khi thay k hoặc seed hay không.
- Theo dõi tỷ lệ cảnh báo và tải xử lý của đội vận hành.
- Kiểm tra các nhóm đặc trưng nào tạo ra điểm cao.
- Dùng nhãn phát sinh sau điều tra để xây tập đánh giá theo thời gian.

Đừng coi việc mô hình tìm ra các điểm “khác thường” là bằng chứng chúng có hại. Bất thường thống kê và bất thường có ý nghĩa nghiệp vụ là hai khái niệm liên quan nhưng không đồng nhất.

### 9.3. Chọn ngưỡng

LOF tự thân tạo điểm số liên tục. Muốn chuyển thành nhãn outlier/inlier cần ngưỡng:

- Dùng `contamination` để chọn ngưỡng theo tỷ lệ ngoại lệ giả định trên tập fit.
- Chọn ngưỡng theo ngân sách điều tra hoặc chi phí false positive/false negative.
- Nếu có nhãn validation, chọn ngưỡng trên validation rồi đánh giá cuối trên test độc lập.

Tỷ lệ `contamination` không nên bị hiểu là tỷ lệ bất thường thật đã được xác nhận. Nếu tỷ lệ giả định sai, ngưỡng có thể tạo quá nhiều hoặc quá ít cảnh báo.

## 10. Giới hạn và lưu ý triển khai

### 10.1. Phụ thuộc k và metric

Một điểm có thể có LOF cao với k=10 nhưng thấp hơn với k=50. Cần kiểm tra tính ổn định qua một dải k, không tối ưu k chỉ để bắt được các trường hợp đã biết mà bỏ qua dữ liệu còn lại.

### 10.2. Tốn chi phí tìm láng giềng

LOF cần tìm láng giềng cho các điểm và tính các đại lượng mật độ. Với N lớn, việc xây dựng cấu trúc tìm kiếm và truy vấn có thể tốn thời gian/bộ nhớ. Hiệu quả phụ thuộc metric, số chiều, cấu trúc dữ liệu và thuật toán tìm láng giềng.

Trong scikit-learn, có thể xem tham số `algorithm` (`auto`, `ball_tree`, `kd_tree`, `brute`) và `leaf_size`. Không có lựa chọn nhanh nhất cho mọi dữ liệu; hãy benchmark trên kích thước và metric thật.

### 10.3. Số chiều cao

Khi số chiều tăng, khoảng cách có thể tập trung và mật độ cục bộ khó phân biệt. LOF có thể xếp hạng nhiễu thay vì bất thường có ý nghĩa. Chọn đặc trưng, giảm chiều hoặc dùng phương pháp phù hợp khác nếu không gian quá cao chiều.

### 10.4. Cụm có kích thước nhỏ hoặc cấu trúc phức tạp

Nếu một cụm hợp lệ có ít mẫu hơn k, láng giềng của điểm trong cụm có thể bị kéo sang cụm khác. Khi đó, LOF không còn so sánh trong vùng mong muốn. Chọn k cần tính đến kích thước cụm nhỏ nhất mà ta muốn nhận diện.

### 10.5. Điểm trùng lặp và khoảng cách bằng 0

Các quan sát trùng nhau có thể tạo reachability distance bằng 0 trong một số cấu hình và gây vấn đề số học khi nghịch đảo để tính LRD. scikit-learn có xử lý nội bộ cho các tình huống khoảng cách 0, nhưng dữ liệu trùng lặp vẫn cần được hiểu rõ: đó có thể là bản ghi lặp, nhiều sự kiện giống nhau hoặc nhiều thực thể có hành vi giống nhau.

Không xóa bản ghi trùng một cách tự động nếu mỗi bản ghi đại diện cho một sự kiện riêng có ý nghĩa.

### 10.6. Dữ liệu cập nhật theo thời gian

LOF dựa trên tập tham chiếu và cấu trúc lân cận đã học. Khi phân phối thay đổi, cần cập nhật tập tham chiếu và đánh giá lại ngưỡng. Với novelty detection, không đưa mọi điểm mới vào tập tham chiếu ngay lập tức mà không kiểm tra; nếu thêm điểm bất thường vào nền, nó có thể làm thay đổi mật độ cục bộ và giảm khả năng phát hiện những điểm tương tự về sau.

## 11. Quy trình áp dụng LOF

1. Xác định đơn vị quan sát và ý nghĩa nghiệp vụ của “bất thường”.
2. Làm sạch dữ liệu, phân biệt missing, zero và bản ghi trùng.
3. Chọn đặc trưng trước khi đo khoảng cách; mã hóa biến phân loại có ý nghĩa.
4. Scale đặc trưng số và chọn metric phù hợp.
5. Chọn chế độ: outlier detection trong tập fit hay novelty detection cho dữ liệu mới.
6. Thử nhiều giá trị k và kiểm tra độ ổn định của top điểm.
7. Chọn ngưỡng theo nhãn validation, chi phí hoặc năng lực điều tra; ghi rõ giả định contamination.
8. Kiểm tra các cảnh báo với dữ liệu gốc và chuyên gia nghiệp vụ.
9. Theo dõi phân phối điểm, tỷ lệ cảnh báo và drift theo thời gian.
10. Đánh giá lại khi tập tham chiếu, metric hoặc quy trình dữ liệu thay đổi.

## 12. Bài tập tự luyện

**Bài 1 — Bất thường cục bộ.** Vì sao một điểm nằm trong cụm thưa nhưng có cấu trúc nhất quán có thể không bị LOF gắn cờ, trong khi một điểm ở giữa cụm dày nhưng lệch khỏi láng giềng có thể có LOF cao?

**Bài 2 — Reachability distance.** Với k-distance(o)=3 và d(p,o)=1, reachability distance từ p tới o bằng bao nhiêu? Giải thích vì sao không lấy 1.

**Bài 3 — Local reachability density.** Một điểm p có reachability distances tới các láng giềng là 2, 4 và 3. Tính LRD(p).

**Bài 4 — LOF.** LRD(p)=0,25; LRD của ba láng giềng là 0,5; 0,4; 0,6. Tính LOF(p) và diễn giải.

**Bài 5 — Diễn giải điểm.** LOF bằng 0,8 có nhất thiết là lỗi thuật toán không? Giải thích.

**Bài 6 — Chọn k.** Nêu một rủi ro khi k quá nhỏ và một rủi ro khi k quá lớn.

**Bài 7 — Chuẩn hóa.** Dữ liệu gồm thu nhập theo đồng và số lần truy cập. Vì sao cần scale trước khi dùng Euclidean distance?

**Bài 8 — Hai chế độ scikit-learn.** Khi nào dùng `fit_predict` với `novelty=False`? Khi nào đặt `novelty=True`? Vì sao không dùng các hàm novelty để đánh giá lại chính tập fit?

**Bài 9 — Contamination.** `contamination=0.02` có nghĩa là mô hình đã xác định chính xác 2% dữ liệu là bất thường không? Giải thích vai trò thực tế của tham số.

**Bài 10 — Không có nhãn.** Nêu ba cách đánh giá hữu ích khi chưa có nhãn bất thường.

<details>
<summary>Gợi ý đáp án — mở sau khi tự giải</summary>

1. LOF so sánh mật độ điểm với mật độ láng giềng. Một cụm thưa nhưng nhất quán có mật độ tương tự giữa các điểm nên LOF gần 1; điểm lạc lõng trong cụm dày có mật độ thấp hơn láng giềng nên LOF cao.
2. Reachability distance = max(3, 1) = 3. Dùng k-distance(o) để làm mượt khoảng cách rất nhỏ trong vùng dày.
3. Khoảng cách trung bình = (2+4+3)/3 = 3; LRD = 1/3 ≈ 0,333.
4. LOF = ((0,5/0,25)+(0,4/0,25)+(0,6/0,25))/3 = 2. Mật độ cục bộ của p thấp khoảng một nửa mật độ trung bình của các láng giềng.
5. Không. LOF nhỏ hơn 1 có thể xuất hiện khi điểm nằm trong vùng dày hơn các láng giềng; nó không phải xác suất hay lỗi.
6. k nhỏ dễ nhạy với nhiễu/điểm trùng và cấu trúc rất gần; k lớn có thể gộp các cụm khác nhau, làm mờ bất thường cục bộ.
7. Thu nhập có thang đo lớn sẽ chi phối khoảng cách, khiến số lần truy cập gần như không ảnh hưởng. Scale giúp các đặc trưng đóng góp theo thang đo đã chọn.
8. `novelty=False` dùng để tìm outlier trong chính tập fit bằng `fit_predict`. `novelty=True` dùng khi fit tập tham chiếu rồi chấm điểm quan sát mới. Các hàm novelty dùng cách định nghĩa lân cận cho điểm mới, không phải điểm nội bộ của tập fit.
9. Không. Đây là tỷ lệ ngoại lệ giả định dùng để chọn ngưỡng phân loại trên tập fit; nó không chứng minh tỷ lệ bất thường thật.
10. Kiểm tra top điểm với chuyên gia, đo độ ổn định khi thay k/seed, theo dõi tải cảnh báo, kiểm tra phân khúc và thu thập nhãn sau điều tra.

</details>

## 13. Tổng kết

Local Outlier Factor phát hiện bất thường bằng cách so sánh mật độ tiếp cận cục bộ của một điểm với mật độ của các láng giềng. Thuật toán xây dựng k-distance, reachability distance và local reachability density, rồi lấy tỷ số mật độ để tạo LOF. Điểm gần 1 có mật độ tương tự láng giềng; điểm lớn hơn 1 có mật độ thấp hơn tương đối và là ứng viên bất thường cục bộ.

Kết quả phụ thuộc k, metric, scale đặc trưng, số chiều và cấu trúc cụm. Cần phân biệt chế độ outlier detection trong tập fit với novelty detection trên dữ liệu mới của scikit-learn; hiểu rằng `contamination` đặt ngưỡng chứ không tạo xác suất bất thường.

LOF là công cụ xếp hạng và sàng lọc quan sát đáng chú ý, không phải phán quyết nghiệp vụ. Hãy kiểm tra top điểm trong ngữ cảnh gốc, đánh giá bằng nhãn nếu có, theo dõi độ ổn định và cập nhật tập tham chiếu khi phân phối dữ liệu thay đổi.
