# Random projection và đánh đổi giữa số chiều với khoảng cách

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích ý tưởng random projection và lý do có thể giảm số chiều mà vẫn giữ gần đúng khoảng cách giữa các điểm.
2. Phát biểu trực giác của Johnson–Lindenstrauss lemma và hiểu vai trò của số mẫu \(n\), số chiều sau chiếu \(m\) và sai số cho phép \(\varepsilon\).
3. Phân biệt Gaussian Random Projection và Sparse Random Projection.
4. Ước lượng chi phí lưu ma trận chiếu, biến đổi dữ liệu và bộ nhớ của biểu diễn sau giảm chiều.
5. Chọn số chiều dựa trên ngân sách bộ nhớ, distortion đo được và hiệu năng của tác vụ downstream.
6. So sánh random projection với PCA, đồng thời hiểu những thông tin mà phép chiếu ngẫu nhiên không bảo toàn.
7. Dùng scikit-learn để fit phép chiếu trên train, transform validation/test và đánh giá distortion mà không rò rỉ dữ liệu.

Bài thuộc chương **Giảm chiều** của module **AI_MACHINE_LEARNING**. Khi dữ liệu có hàng nghìn hoặc hàng trăm nghìn đặc trưng, việc tính khoảng cách, lưu vector và huấn luyện mô hình có thể tốn nhiều tài nguyên. Random projection tạo một biểu diễn có ít chiều hơn bằng một phép biến đổi tuyến tính ngẫu nhiên. Phương pháp này không cố tìm những trục có phương sai lớn nhất; mục tiêu của nó là giữ gần đúng hình học khoảng cách giữa các điểm trong tập dữ liệu.

## 1. Bài toán giảm chiều

Giả sử dữ liệu có \(n\) mẫu, mỗi mẫu là vector \(x_i\in\mathbb R^d\). Ta muốn biến đổi mỗi vector thành vector mới:

\[
z_i\in\mathbb R^m,\qquad m\ll d.
\]

Ví dụ:

- Dữ liệu văn bản TF-IDF có 50.000 đặc trưng từ vựng.
- Vector embedding có 1.536 chiều.
- Dữ liệu cảm biến hoặc đặc trưng hành vi có hàng nghìn cột.

Nếu giảm xuống 300 hoặc 500 chiều, mô hình downstream có thể ít tốn bộ nhớ và thời gian hơn. Nhưng phép giảm chiều có thể làm thay đổi khoảng cách giữa các điểm, khiến các láng giềng gần nhau bị đảo thứ tự hoặc cấu trúc cụm bị biến dạng.

Random projection đặt câu hỏi: **có thể giảm chiều bằng một phép biến đổi đơn giản, không cần học các trục từ dữ liệu, nhưng vẫn giữ gần đúng khoảng cách giữa các cặp điểm hay không?**

## 2. Ý tưởng random projection

Random projection nhân vector gốc với một ma trận chiếu ngẫu nhiên:

\[
\boxed{z=Rx}
\]

Trong đó:

- \(x\in\mathbb R^d\) là vector đầu vào.
- \(R\in\mathbb R^{m\times d}\) là ma trận chiếu ngẫu nhiên.
- \(z\in\mathbb R^m\) là vector sau giảm chiều.

Với dữ liệu dạng ma trận \(X\in\mathbb R^{n\times d}\), phép biến đổi được viết:

\[
Z=XR^\top\in\mathbb R^{n\times m}.
\]

Ma trận \(R\) được sinh theo một phân phối ngẫu nhiên phù hợp. Khi đã fit, ma trận này được giữ cố định để transform các mẫu mới. Hai mẫu giống nhau về đầu vào sẽ nhận cùng biểu diễn sau chiếu trong cùng một phiên bản transformer.

### Vì sao phép chiếu ngẫu nhiên có thể giữ khoảng cách?

Mỗi tọa độ mới là tổ hợp tuyến tính ngẫu nhiên của các tọa độ cũ. Một phép chiếu riêng lẻ có thể làm co hoặc giãn một hướng. Tuy nhiên, khi chiếu vào đủ nhiều chiều ngẫu nhiên, độ dài và khoảng cách của nhiều vector có xu hướng được bảo toàn gần đúng.

Kết quả lý thuyết quan trọng là **Johnson–Lindenstrauss lemma**: với một tập hữu hạn điểm, có thể ánh xạ chúng vào không gian có số chiều thấp hơn mà vẫn giữ gần đúng mọi khoảng cách cặp, nếu số chiều sau chiếu đủ lớn theo logarit của số điểm và nghịch đảo bình phương sai số cho phép.

## 3. Johnson–Lindenstrauss lemma

Với \(0<\varepsilon<1\), một phép chiếu ngẫu nhiên được thiết kế phù hợp có thể bảo toàn khoảng cách bình phương giữa mọi cặp điểm trong tập hữu hạn:

\[
\boxed{
(1-\varepsilon)\lVert x_i-x_j\rVert_2^2
\le
\lVert Rx_i-Rx_j\rVert_2^2
\le
(1+\varepsilon)\lVert x_i-x_j\rVert_2^2
}
\]

với xác suất cao, nếu số chiều đích đủ lớn.

Ở đây:

- \(\varepsilon\) là mức distortion cho phép.
- \(n\) là số điểm trong tập cần bảo toàn khoảng cách.
- \(m\) là số chiều sau phép chiếu.

Một cận đủ thường dùng cho số chiều đích là:

\[
\boxed{
m\ge
\frac{4\ln(n)}
{\varepsilon^2/2-\varepsilon^3/3}
}
\]

Đây là một cận lý thuyết đủ để đạt bảo toàn khoảng cách với xác suất cao theo giả định của định lý, không phải số chiều tối thiểu chính xác cho mọi bộ dữ liệu. Hằng số và dạng cận có thể khác giữa các phát biểu của Johnson–Lindenstrauss.

### Hiểu ý nghĩa của epsilon

- \(\varepsilon\) nhỏ: yêu cầu bảo toàn khoảng cách chặt hơn, thường cần nhiều chiều hơn.
- \(\varepsilon\) lớn: chấp nhận distortion lớn hơn, có thể dùng ít chiều hơn.
- Tăng số điểm \(n\): cần bảo toàn nhiều cặp hơn, nên cận số chiều tăng theo \(\ln(n)\).

Lưu ý công thức trên đang giới hạn **khoảng cách bình phương** trong khoảng \(1\pm\varepsilon\). Tỷ lệ khoảng cách Euclidean tương ứng nằm trong khoảng:

\[
\sqrt{1-\varepsilon}
\le
\frac{\lVert Rx_i-Rx_j\rVert_2}
{\lVert x_i-x_j\rVert_2}
\le
\sqrt{1+\varepsilon}.
\]

Không nên nhầm \(\varepsilon\) với phần trăm sai số đo trực tiếp trên mọi khoảng cách Euclidean.

## 4. Đánh đổi giữa số chiều và distortion

Số chiều \(m\) là nút điều khiển quan trọng:

- \(m\) càng lớn, thường càng dễ giữ khoảng cách gần với dữ liệu gốc.
- \(m\) càng nhỏ, tiết kiệm bộ nhớ và chi phí downstream hơn, nhưng distortion có thể lớn hơn.
- Không có một \(m\) tốt cho mọi dữ liệu; cần xem cả cận lý thuyết, distortion thực nghiệm và chất lượng tác vụ.

Ví dụ với \(n=100.000\), áp dụng cận đủ ở trên:

| Epsilon \(\varepsilon\) | Số chiều theo cận xấp xỉ |
|---:|---:|
| 0,5 | 553 |
| 0,3 | 1.280 |
| 0,2 | 2.657 |

Khi yêu cầu sai số chặt hơn từ 0,5 xuống 0,2, số chiều tăng đáng kể. Đây là cận lý thuyết bảo toàn khoảng cách cho mọi cặp điểm trong tập hữu hạn; trong thực tế có thể chọn số chiều thấp hơn nếu chấp nhận distortion thực nghiệm hoặc mục tiêu downstream vẫn đạt yêu cầu.

### Ví dụ trực giác

Giả sử khoảng cách gốc giữa hai điểm là 10 và chọn \(\varepsilon=0,2\). Theo cận trên về bình phương khoảng cách:

\[
0,8\times 10^2
\le d_{projected}^2
\le 1,2\times 10^2.
\]

Suy ra:

\[
\sqrt{80}\le d_{projected}\le\sqrt{120},
\]

tức khoảng 8,94 đến 10,95. Đây là khoảng cho khoảng cách của một cặp nếu điều kiện JL được thỏa mãn; không phải bảo đảm mọi lần chiếu với mọi \(m\) nhỏ đều đạt được.

## 5. Gaussian Random Projection

Gaussian Random Projection tạo ma trận \(R\) với các phần tử lấy từ phân phối chuẩn:

\[
R_{ij}\sim\mathcal N\left(0,\frac{1}{m}\right).
\]

Mỗi tọa độ đầu ra là tổ hợp tuyến tính ngẫu nhiên của các đặc trưng gốc. Phân phối chuẩn có tính đối xứng và dễ phân tích về mặt lý thuyết.

### Ưu điểm

- Công thức đơn giản.
- Có cơ sở lý thuyết rõ ràng theo Johnson–Lindenstrauss.
- Phù hợp với dữ liệu dense và có thể dùng với dữ liệu sparse đầu vào.
- Dễ tích hợp vào pipeline.

### Hạn chế

- Ma trận chiếu thường dense, cần lưu khoảng \(md\) hệ số.
- Phép nhân ma trận có thể tốn thời gian khi \(d\), \(m\) và \(n\) đều lớn.
- Đầu ra thường dense, kể cả khi đầu vào sparse, nên có thể làm tăng bộ nhớ.
- Các đặc trưng sau chiếu khó diễn giải trực tiếp theo tên cột ban đầu.

## 6. Sparse Random Projection

Sparse Random Projection tạo ma trận chiếu thưa, phần lớn phần tử bằng 0. Một phân phối kiểu Achlioptas thường dùng:

\[
R_{ij}=
\begin{cases}
 +\sqrt{s},&\text{với xác suất }1/(2s),\\
0,&\text{với xác suất }1-1/s,\\
 -\sqrt{s},&\text{với xác suất }1/(2s).
\end{cases}
\]

Trong đó \(s\ge1\) điều khiển độ thưa. Ma trận thưa có ít hệ số khác 0 hơn, giúp giảm chi phí lưu trữ và phép nhân trong nhiều trường hợp.

Một cách triển khai khác biểu diễn độ thưa qua mật độ \(p\):

\[
R_{ij}=
\begin{cases}
+1/\sqrt p,&p/2,\\
0,&1-p,\\
-1/\sqrt p,&p/2.
\end{cases}
\]

Hai cách viết tương ứng khi \(p=1/s\).

### Ưu điểm

- Ma trận chiếu có thể lưu dưới dạng sparse.
- Phù hợp với dữ liệu sparse như bag-of-words hoặc TF-IDF.
- Có thể giảm số phép nhân thực tế so với ma trận dense.
- Hữu ích khi số chiều gốc rất lớn.

### Hạn chế

- Chất lượng phụ thuộc mật độ và số chiều đích.
- Đầu ra có thể vẫn trở nên dense tùy dữ liệu và phép chiếu.
- Ma trận thưa không đảm bảo pipeline downstream luôn sparse hoặc tiết kiệm RAM; cần đo thực tế.

## 7. So sánh Gaussian và Sparse Random Projection

| Tiêu chí | Gaussian | Sparse |
|---|---|---|
| Ma trận chiếu | Thường dense | Thưa, nhiều số 0 |
| Bộ nhớ ma trận | Khoảng \(O(md)\) hệ số | Phụ thuộc số hệ số khác 0 |
| Phép nhân | Dense matrix multiplication | Có thể tận dụng sparse multiplication |
| Dữ liệu phù hợp | Dense hoặc sparse đầu vào nếu đầu ra dense chấp nhận được | Đặc biệt hữu ích với dữ liệu sparse/chiều rất cao |
| Diễn giải | Các tổ hợp tuyến tính ngẫu nhiên | Các tổ hợp ngẫu nhiên với ít hệ số hơn |
| Tham số cần chú ý | Số chiều, epsilon, seed | Số chiều, density, seed |

Không có loại nào luôn tốt hơn. Hãy so sánh trên cùng tập dữ liệu và cùng tác vụ downstream, đo distortion, thời gian transform, RAM và metric cuối.

## 8. Ước lượng chi phí tính toán và bộ nhớ

Giả sử \(X\) có \(n\) dòng, \(d\) cột và ma trận chiếu có kích thước \(m\times d\).

### Bộ nhớ

Với ma trận chiếu dense float64:

\[
M_R\approx 8md\text{ byte}.
\]

Với biểu diễn sau chiếu dense float64:

\[
M_Z\approx 8nm\text{ byte}.
\]

Nếu dùng ma trận sparse, bộ nhớ ma trận chiếu phụ thuộc số phần tử khác 0 và overhead lưu chỉ số; không thể chỉ lấy \(md\) như dense.

Ví dụ \(n=1.000.000\), \(d=10.000\), \(m=500\):

- Ma trận đầu vào dense float32 có \(10^{10}\) phần tử, khoảng 40 GB thập phân.
- Biểu diễn sau chiếu dense float32 có \(5\times10^8\) phần tử, khoảng 2 GB.
- Ma trận chiếu dense float64 có \(5\times10^6\) phần tử, khoảng 40 MB.

Đây là ước lượng kích thước mảng, chưa tính bản sao, chỉ số sparse, bộ nhớ tạm và overhead của thư viện. Nếu đầu vào rất sparse, kích thước thực tế có thể thấp hơn đáng kể so với ma trận dense giả định.

### Thời gian biến đổi

Với ma trận chiếu dense, nhân \(X\) với \(R^\top\) có chi phí bậc lớn gần:

\[
O(ndm).
\]

Với ma trận chiếu sparse, chi phí phụ thuộc số phần tử khác 0 của ma trận chiếu và cấu trúc sparse của \(X\). Trong trường hợp ma trận chiếu có mật độ \(p\), số hệ số khác 0 kỳ vọng khoảng \(pmd\); phép nhân có thể rẻ hơn dense đáng kể khi \(p\) nhỏ.

### Chi phí downstream

Sau khi giảm từ \(d\) xuống \(m\), các thuật toán downstream có thể giảm:

- Số phép tính theo chiều đặc trưng.
- Bộ nhớ lưu dữ liệu hoặc mô hình.
- Chi phí tính khoảng cách và tìm láng giềng trong không gian thấp hơn.

Tuy nhiên, bản thân bước random projection vẫn cần chi phí tạo và áp dụng ma trận chiếu. Nếu dữ liệu chỉ có vài trăm chiều, thêm bước chiếu có thể không đem lại lợi ích tổng thể.

## 9. Chọn số chiều bằng scikit-learn

Scikit-learn cung cấp hàm `johnson_lindenstrauss_min_dim` để ước lượng số chiều tối thiểu theo cận Johnson–Lindenstrauss:

~~~python
from sklearn.random_projection import johnson_lindenstrauss_min_dim

n_samples = 100_000

for eps in [0.5, 0.3, 0.2]:
    required = johnson_lindenstrauss_min_dim(
        n_samples=n_samples,
        eps=eps,
    )
    print(eps, required)
~~~

Kết quả là cận số chiều theo định lý, không phải tham số tối ưu downstream. Nếu số chiều yêu cầu lớn hơn hoặc gần bằng số chiều gốc, phép chiếu có thể không giảm chiều hữu ích.

### n_components="auto"

`GaussianRandomProjection` và `SparseRandomProjection` hỗ trợ `n_components="auto"` trong các phiên bản scikit-learn có API tương ứng. Khi fit, estimator dùng số mẫu và epsilon để tính số chiều theo cận JL.

~~~python
from sklearn.random_projection import GaussianRandomProjection

projection = GaussianRandomProjection(
    n_components="auto",
    eps=0.3,
    random_state=42,
)
X_reduced = projection.fit_transform(X_train)
print("Original shape:", X_train.shape)
print("Projected shape:", X_reduced.shape)
~~~

Nếu muốn kiểm soát ngân sách bộ nhớ hoặc chất lượng tác vụ, có thể đặt `n_components` tường minh và khảo sát nhiều giá trị. `eps` là distortion lý thuyết được dùng để ước lượng chiều khi `n_components="auto"`; nếu đặt số chiều cụ thể, hãy đánh giá distortion thực nghiệm thay vì giả định eps vẫn là bảo đảm cho cấu hình đó.

## 10. Đo distortion thực nghiệm

Một phép chiếu có thể được đánh giá bằng tỷ lệ thay đổi khoảng cách:

\[
\operatorname{distortion}(i,j)=
\frac{\left|\lVert z_i-z_j\rVert_2-\lVert x_i-x_j\rVert_2\right|}
{\lVert x_i-x_j\rVert_2}.
\]

Với cặp điểm trùng nhau, mẫu số bằng 0; cần bỏ qua cặp đó hoặc xử lý riêng.

Không cần tính mọi cặp trên tập rất lớn. Có thể lấy một mẫu điểm và một tập cặp ngẫu nhiên để ước lượng:

- Trung vị distortion.
- Phân vị 90%, 95% hoặc 99%.
- Distortion lớn nhất trong các cặp được lấy mẫu.

Đây là kiểm tra thực nghiệm trên những cặp đã lấy mẫu; nó không chứng minh cận JL đúng cho mọi cặp của toàn bộ tập. Nếu muốn kiểm tra theo lý thuyết, cần xem cả điều kiện, phân phối phép chiếu và cận số chiều.

~~~python
import numpy as np
from sklearn.random_projection import GaussianRandomProjection
from sklearn.preprocessing import StandardScaler

# X_train, X_valid đã được chia trước.
scaler = StandardScaler()
X_train_scaled = scaler.fit_transform(X_train)
X_valid_scaled = scaler.transform(X_valid)

projection = GaussianRandomProjection(
    n_components=100,
    random_state=42,
)
Z_train = projection.fit_transform(X_train_scaled)
Z_valid = projection.transform(X_valid_scaled)

# Lấy ngẫu nhiên các cặp điểm trong validation.
rng = np.random.default_rng(42)
n_pairs = 5000
i = rng.integers(0, len(X_valid_scaled), size=n_pairs)
j = rng.integers(0, len(X_valid_scaled), size=n_pairs)
non_identical = i != j
i, j = i[non_identical], j[non_identical]

original_distance = np.linalg.norm(
    X_valid_scaled[i] - X_valid_scaled[j],
    axis=1,
)
projected_distance = np.linalg.norm(
    Z_valid[i] - Z_valid[j],
    axis=1,
)

valid_pair = original_distance > 1e-12
relative_error = np.abs(
    projected_distance[valid_pair]
    - original_distance[valid_pair]
) / original_distance[valid_pair]

print("Median distortion:", np.median(relative_error))
print("P95 distortion:", np.quantile(relative_error, 0.95))
print("P99 distortion:", np.quantile(relative_error, 0.99))
~~~

### Cách đọc kết quả

- Median thấp cho thấy phần lớn cặp được lấy mẫu giữ khoảng cách tương đối tốt.
- P95/P99 cao cho thấy vẫn có một nhóm cặp bị biến dạng mạnh.
- Tăng `n_components` thường giảm distortion nhưng làm biểu diễn lớn hơn.
- So sánh nhiều seed để xem kết quả có ổn định không.

Không nên chỉ báo distortion trung bình; các cặp bị biến dạng mạnh có thể quan trọng với nearest-neighbor search hoặc ranh giới cụm.

## 11. Ví dụ Python: đánh giá tác vụ downstream

Mục tiêu của giảm chiều thường là cải thiện hiệu quả tính toán mà vẫn giữ chất lượng tác vụ. Ví dụ sau so sánh Logistic Regression trên dữ liệu gốc đã scale với Logistic Regression sau Gaussian random projection.

~~~python
import time
from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.random_projection import GaussianRandomProjection
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score

X, y = make_classification(
    n_samples=20_000,
    n_features=300,
    n_informative=40,
    n_redundant=60,
    random_state=42,
)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    stratify=y,
    random_state=42,
)

scaler = StandardScaler()
X_train_scaled = scaler.fit_transform(X_train)
X_test_scaled = scaler.transform(X_test)

# Baseline trên không gian gốc.
baseline = LogisticRegression(max_iter=2000)
start = time.perf_counter()
baseline.fit(X_train_scaled, y_train)
baseline_fit_time = time.perf_counter() - start
baseline_prediction = baseline.predict(X_test_scaled)

# Random projection rồi fit cùng loại classifier.
projection = GaussianRandomProjection(
    n_components=100,
    random_state=42,
)
X_train_projected = projection.fit_transform(X_train_scaled)
X_test_projected = projection.transform(X_test_scaled)

projected_model = LogisticRegression(max_iter=2000)
start = time.perf_counter()
projected_model.fit(X_train_projected, y_train)
projected_fit_time = time.perf_counter() - start
projected_prediction = projected_model.predict(X_test_projected)

print({
    "model": "Original features",
    "fit_seconds": baseline_fit_time,
    "accuracy": accuracy_score(y_test, baseline_prediction),
    "f1": f1_score(y_test, baseline_prediction),
})
print({
    "model": "Random projection",
    "fit_seconds": projected_fit_time,
    "accuracy": accuracy_score(y_test, projected_prediction),
    "f1": f1_score(y_test, projected_prediction),
})
print("Original dimensions:", X_train_scaled.shape[1])
print("Projected dimensions:", X_train_projected.shape[1])
~~~

Thời gian trong ví dụ chỉ đo phần fit classifier, chưa bao gồm thời gian tạo phép chiếu. Khi benchmark thực tế, cần đo cả fit transformer, transform train/test, fit downstream model, predict latency và tổng peak RAM.

## 12. Random projection và PCA

Random projection và PCA đều giảm chiều nhưng tối ưu những mục tiêu khác nhau.

| Tiêu chí | Random projection | PCA |
|---|---|---|
| Cách tạo trục | Ngẫu nhiên theo phân phối | Học từ dữ liệu bằng eigenvectors/SVD |
| Mục tiêu | Giữ gần đúng khoảng cách cặp | Giữ phương sai lớn nhất |
| Phụ thuộc dữ liệu khi fit | Không cần học hướng từ dữ liệu; vẫn tạo ma trận chiếu | Có, phải ước lượng hướng thành phần chính |
| Chi phí fit | Thường thấp | Có thể tốn hơn, nhất là dữ liệu lớn/chiều cao |
| Tính diễn giải | Tổ hợp ngẫu nhiên, khó gắn với feature gốc | Thành phần chính là tổ hợp tuyến tính có thể phân tích tải trọng |
| Bảo toàn khoảng cách | Có bảo đảm xác suất theo JL khi đủ chiều | Không có bảo đảm JL chung cho mọi cặp |
| Dữ liệu mới | Dùng lại ma trận chiếu đã sinh | Dùng lại các thành phần đã fit |

### Khi nào chọn phương pháp nào?

- Chọn random projection khi cần biến đổi nhanh, số chiều rất lớn, muốn giữ gần đúng khoảng cách và không cần trục mới có ý nghĩa diễn giải.
- Chọn PCA khi muốn giữ phương sai lớn, khảo sát cấu trúc tuyến tính hoặc cần hiểu các thành phần chính.
- Thử cả hai nếu tài nguyên cho phép và quyết định theo metric downstream, distortion, thời gian và bộ nhớ.

PCA giữ phương sai lớn không đồng nghĩa giữ mọi khoảng cách. Một hướng có phương sai nhỏ vẫn có thể quan trọng với phân loại hoặc phát hiện nhóm hiếm; random projection cũng không bảo đảm giữ thông tin dự đoán nhãn.

## 13. Khoảng cách, góc và cấu trúc láng giềng

Random projection được thiết kế để bảo toàn gần đúng khoảng cách Euclidean giữa các điểm trong tập hữu hạn. Điều này có thể giúp giữ:

- Quan hệ gần/xa tương đối của nhiều cặp điểm.
- Cấu trúc láng giềng ở mức tổng thể.
- Khoảng cách giữa các tâm hoặc các điểm đại diện.
- Một phần hình học hữu ích cho clustering hoặc nearest-neighbor search.

Từ bảo toàn norm và khoảng cách, tích vô hướng có thể được kiểm soát gần đúng thông qua đẳng thức:

\[
\langle x,y\rangle
=\frac{\lVert x\rVert^2+\lVert y\rVert^2-\lVert x-y\rVert^2}{2}.
\]

Vì vậy, khi norm và khoảng cách được bảo toàn tốt, góc/cosine similarity giữa vector đã chuẩn hóa cũng có thể được xấp xỉ tốt. Tuy nhiên, mức sai lệch cosine phụ thuộc norm, độ gần nhau của vector và distortion thực tế; không nên coi bảo toàn Euclidean distance là bảo đảm chính xác cho mọi thứ hạng cosine.

### Những gì random projection không bảo toàn

- Tên và ý nghĩa riêng của từng feature.
- Phương sai tối đa theo từng trục như PCA.
- Mọi quan hệ phi tuyến hoặc cấu trúc manifold.
- Nhãn lớp và ranh giới phân loại.
- Mọi thứ hạng nearest-neighbor trong mọi vùng dữ liệu.

Một phép chiếu giữ khoảng cách tốt vẫn có thể làm giảm accuracy nếu thông tin dự đoán tập trung vào một số hướng bị trộn hoặc tác vụ nhạy với distortion ở vùng ranh giới.

## 14. Xử lý dữ liệu sparse và văn bản

Với TF-IDF hoặc bag-of-words, số chiều có thể rất lớn và phần lớn phần tử bằng 0. Sparse Random Projection thường là lựa chọn đáng thử vì ma trận chiếu cũng thưa.

~~~python
from sklearn.pipeline import make_pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.random_projection import SparseRandomProjection
from sklearn.linear_model import LogisticRegression

# texts_train và y_train là dữ liệu văn bản đã chia theo train.
text_model = make_pipeline(
    TfidfVectorizer(
        max_features=50_000,
        min_df=2,
    ),
    SparseRandomProjection(
        n_components=2000,
        dense_output=False,
        random_state=42,
    ),
    LogisticRegression(max_iter=1000),
)

text_model.fit(texts_train, y_train)
text_prediction = text_model.predict(texts_test)
~~~

Trong pipeline này:

- Vocabulary và IDF được fit chỉ trên văn bản train.
- Sparse projection được fit trên ma trận TF-IDF train.
- Validation/test chỉ được transform bằng vocabulary, IDF và ma trận chiếu đã fit.
- Logistic Regression nhận biểu diễn sau chiếu; cần kiểm tra định dạng sparse/dense và tài nguyên của classifier.

Nếu mục tiêu là clustering hoặc tìm kiếm láng giềng văn bản, cần đánh giá thêm chất lượng cụm hoặc recall@k/neighbor overlap, không chỉ accuracy phân loại.

## 15. Chọn số chiều trong thực tế

Một quy trình thực dụng:

1. Ghi số mẫu \(n\), số chiều gốc \(d\), định dạng dense/sparse và ngân sách RAM.
2. Dùng JL bound làm điểm tham khảo cho các mức \(\varepsilon\).
3. Chọn một vài số chiều ứng viên thấp hơn, bằng và cao hơn điểm tham khảo nếu ngân sách cho phép.
4. Tạo phép chiếu với nhiều random seed.
5. Đo distortion trên các cặp điểm validation được lấy mẫu.
6. Đánh giá metric downstream trên cùng split.
7. Đo thời gian transform, fit, predict và bộ nhớ đầu ra.
8. Chọn số chiều nhỏ nhất vẫn đáp ứng chất lượng và ngân sách đã định.

### Bảng thí nghiệm mẫu

| Số chiều \(m\) | Median distortion | P95 distortion | Metric downstream | Transform time | RAM |
|---:|---:|---:|---:|---:|---:|
| 64 | Đo | Đo | Đo | Đo | Đo |
| 128 | Đo | Đo | Đo | Đo | Đo |
| 256 | Đo | Đo | Đo | Đo | Đo |
| 512 | Đo | Đo | Đo | Đo | Đo |
| 1.024 | Đo | Đo | Đo | Đo | Đo |

Đây là mẫu bảng để ghi kết quả, không phải số liệu benchmark. Mức \(m\) hợp lý phụ thuộc cả distortion và tác vụ; không nhất thiết chọn chiều có distortion nhỏ nhất nếu chi phí tăng mà metric downstream không cải thiện.

## 16. Những lỗi thường gặp

| Nhầm lẫn/lỗi | Cách hiểu đúng |
|---|---|
| “Random projection luôn giữ nguyên khoảng cách.” | Nó giữ gần đúng với xác suất cao khi số chiều đủ lớn theo điều kiện JL. |
| “Epsilon càng nhỏ thì càng ít chiều.” | Epsilon nhỏ chặt hơn nên thường cần nhiều chiều hơn. |
| “Cận JL là số chiều tối ưu.” | Đây là cận đủ lý thuyết; số chiều thực tế cần kiểm chứng theo distortion và downstream task. |
| “Tăng số chiều không có chi phí.” | Biểu diễn và chi phí transform thường tăng theo số chiều đích. |
| “Gaussian luôn tốt hơn sparse.” | Sparse có thể tiết kiệm hơn với dữ liệu sparse/chiều cao; cần benchmark. |
| “Random projection tương đương PCA.” | Một bên giữ gần đúng khoảng cách; bên kia giữ phương sai lớn. |
| “Khoảng cách giữ tốt nghĩa là accuracy không đổi.” | Nhãn và ranh giới dự đoán không được JL bảo đảm trực tiếp. |
| “Có thể fit vocabulary/scaler trên toàn bộ dữ liệu.” | Mọi bước học từ dữ liệu phải fit trên train/fold để tránh leakage. |
| “Đánh giá distortion trên vài cặp là chứng minh lý thuyết.” | Đó chỉ là ước lượng thực nghiệm trên mẫu cặp được chọn. |
| “Đầu vào sparse thì đầu ra luôn sparse.” | Gaussian projection thường tạo đầu ra dense; sparse projection mới có thể tận dụng biểu diễn thưa. |
| “Một random seed là đủ.” | Cần xem độ ổn định theo seed khi quyết định quan trọng. |

## 17. Bài tập tự kiểm tra

Hãy tự giải trước khi xem gợi ý.

### Bài 1 — Hiểu epsilon

Một nhóm tăng epsilon từ 0,1 lên 0,3 khi dùng n_components="auto".

1. Số chiều theo cận JL thường thay đổi theo hướng nào?
2. Điều gì được đánh đổi?
3. Vì sao cần đo distortion thực tế?

### Bài 2 — Tính số chiều tham khảo

Với \(n=10.000\) và \(\varepsilon=0,5\), dùng công thức:

\[
m\ge\frac{4\ln(n)}{\varepsilon^2/2-\varepsilon^3/3}.
\]

Ước lượng \(m\) và giải thích đây là cận gì.

### Bài 3 — Tính bộ nhớ

Một ma trận chiếu Gaussian có \(d=20.000\), \(m=400\), float64. Ước lượng bộ nhớ để lưu ma trận chiếu, chưa tính dữ liệu và bản sao.

### Bài 4 — Chọn loại projection

Bạn có ma trận TF-IDF với 200.000 chiều, rất sparse. Hãy đề xuất loại random projection ban đầu và giải thích vai trò của density.

### Bài 5 — So sánh PCA

PCA giữ được 95% phương sai ở 100 chiều, còn random projection cần 500 chiều để đạt distortion thực nghiệm tương đương mục tiêu. Có thể kết luận PCA luôn tốt hơn không? Hãy nêu các metric cần so sánh.

### Bài 6 — Đánh giá đúng

Một nhóm fit random projection trên toàn bộ dữ liệu trước khi chia train/test rồi đánh giá classifier. Hãy giải thích vấn đề và nêu quy trình thay thế.

### Gợi ý tự đối chiếu

1. Epsilon lớn hơn cho phép distortion lớn hơn nên cận số chiều thường thấp hơn. Đánh đổi là khoảng cách có thể bị biến dạng nhiều hơn; đo thực nghiệm vì cận lý thuyết không mô tả đầy đủ metric downstream và dữ liệu cụ thể.
2. \(\ln(10.000)\approx9,2103\); mẫu số \(0,5^2/2-0,5^3/3=0,125-0,04167\approx0,08333\). Do đó \(m\gtrsim4(9,2103)/0,08333\approx442,1\), làm tròn lên khoảng 443 chiều theo cận.
3. \(400\times20.000=8.000.000\) phần tử; float64 cần 64 triệu byte, khoảng 64 MB thập phân (xấp xỉ 61 MiB).
4. Thử SparseRandomProjection vì ma trận chiếu thưa có thể giảm lưu trữ và phép nhân; density điều khiển tỷ lệ hệ số khác 0. Cần đo đầu ra có còn sparse và classifier downstream có hỗ trợ hiệu quả không.
5. Không. PCA tối ưu phương sai, random projection kiểm soát khoảng cách; so sánh metric downstream, distortion theo cặp, thời gian fit/transform, RAM, độ ổn định và khả năng diễn giải.
6. Phép chiếu ngẫu nhiên không học nhãn nhưng ma trận được tạo/fit trước split có thể làm quy trình đánh giá khó kiểm soát và không tái hiện pipeline triển khai. Đặt transformer trong Pipeline, fit trên train/fold rồi transform validation/test bằng cùng ma trận đã fit.

## 18. Checklist trước khi triển khai random projection

| Hạng mục | Câu hỏi kiểm tra |
|---|---|
| Mục tiêu | Cần giảm RAM, tăng tốc downstream hay giữ hình học láng giềng? |
| Kích thước | \(n\), \(d\), định dạng dense/sparse và ngân sách tài nguyên đã rõ chưa? |
| Epsilon | Mức distortion lý thuyết chấp nhận được là bao nhiêu? |
| Số chiều | Đã so cận JL với số chiều ứng viên và chiều gốc chưa? |
| Loại projection | Gaussian hay Sparse phù hợp với dữ liệu và phần cứng? |
| Density | Ma trận chiếu sparse có thực sự giảm bộ nhớ/chi phí trong pipeline không? |
| Distortion | Đã đo median, P95/P99 trên các cặp validation chưa? |
| Downstream | Metric phân loại, phân cụm hoặc retrieval có được giữ ở mức chấp nhận không? |
| Seed | Kết quả có ổn định qua nhiều random seed không? |
| Leakage | Transformer và preprocessing có fit trong train/fold không? |
| Chi phí | Đã đo cả fit, transform, predict, RAM và model size chưa? |
| Tái lập | Có lưu seed, epsilon, số chiều, loại projection và phiên bản thư viện không? |

**Ghi nhớ:** Random projection ánh xạ \(d\) chiều xuống \(m\) chiều bằng ma trận ngẫu nhiên và có thể giữ gần đúng khoảng cách cặp theo Johnson–Lindenstrauss lemma. Số chiều cần thiết tăng theo \(\ln(n)\) và giảm khi chấp nhận epsilon lớn hơn. Gaussian phù hợp với phép chiếu dense; Sparse Random Projection có thể tiết kiệm hơn cho dữ liệu thưa. Hãy dùng cận JL làm điểm tham khảo, đo distortion và hiệu năng downstream trên dữ liệu độc lập, rồi chọn số chiều nhỏ nhất đáp ứng yêu cầu chất lượng và tài nguyên.
