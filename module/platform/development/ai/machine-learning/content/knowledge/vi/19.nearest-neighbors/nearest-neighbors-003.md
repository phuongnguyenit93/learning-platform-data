# Chuẩn hóa đặc trưng trước thuật toán dựa trên khoảng cách

Các thuật toán dựa trên khoảng cách quyết định hai mẫu giống nhau hay khác nhau bằng cách đo độ xa giữa các vector đặc trưng. Nếu một cột có đơn vị hoặc độ lớn lớn hơn nhiều cột khác, nó có thể chi phối khoảng cách dù không quan trọng hơn về mặt nghiệp vụ. **Chuẩn hóa đặc trưng (feature scaling)** đưa các cột số về thang đo phù hợp để khoảng cách phản ánh tương đối cân bằng những khác biệt mà ta muốn mô hình xem xét.

Ví dụ, một hệ thống gợi ý học viên tương tự có thể dùng tuổi, số phút học và thu nhập. Các cột này có đơn vị và phạm vi khác nhau; một cột có thể tạo ra chênh lệch số học lớn hơn nhiều cột khác dù không quan trọng hơn về nghiệp vụ. Nếu tính Euclidean distance trực tiếp, cột có con số lớn có thể lấn át các cột còn lại. Kết quả là thuật toán tìm láng giềng theo đơn vị đo, thay vì theo cấu trúc đặc trưng mà ta dự định sử dụng.

Trong module AI_MACHINE_LEARNING, chuẩn hóa là một phần của chuẩn bị dữ liệu và xây dựng đặc trưng trước khi huấn luyện, so sánh mô hình học máy cổ điển, phân tích sai số và đánh giá khả năng khái quát hóa. Bài học tập trung vào cách chọn phép scaling, cách đưa nó vào pipeline và cách tránh rò rỉ dữ liệu khi đánh giá.

Sau bài học, người học có thể:

1. Giải thích vì sao độ lớn và đơn vị của đặc trưng ảnh hưởng đến thuật toán dựa trên khoảng cách.
2. Tính Euclidean distance trước và sau khi chuẩn hóa.
3. Phân biệt StandardScaler, MinMaxScaler, RobustScaler, MaxAbsScaler và chuẩn hóa vector theo hàng.
4. Chọn cách scaling dựa trên phân phối dữ liệu, ngoại lệ, dữ liệu thưa và ý nghĩa nghiệp vụ.
5. Fit bộ chuẩn hóa trên train và áp dụng nhất quán lên validation/test.
6. Kết hợp imputation, scaling, mã hóa biến phân loại và mô hình bằng Pipeline/ColumnTransformer.
7. So sánh KNN trước và sau scaling bằng cross-validation và test độc lập.

## 1. Vì sao cần chuẩn hóa trước khi đo khoảng cách?

Giả sử mỗi mẫu được biểu diễn bởi vector:

\[
\mathbf{x}=(x_1,x_2,\ldots,x_p).
\]

Với Euclidean distance giữa hai mẫu \(\mathbf{x}\) và \(\mathbf{z}\):

\[
d(\mathbf{x},\mathbf{z})
=\sqrt{\sum_{j=1}^{p}(x_j-z_j)^2}.
\]

Mỗi đặc trưng đóng góp thông qua bình phương chênh lệch. Nếu một cột có phạm vi từ 0 đến 100.000 còn cột khác chỉ từ 0 đến 1, cột thứ nhất thường có thể tạo ra phần đóng góp lớn hơn nhiều.

### 1.1. Ví dụ về đơn vị đo

Một hệ thống tìm học viên có hồ sơ tương tự sử dụng hai đặc trưng:

- Chiều cao, đo bằng centimet.
- Thu nhập hàng tháng, đo bằng triệu đồng.

Xét học viên truy vấn \(P=(170,10)\), hai ứng viên:

- \(A=(171,20)\)
- \(B=(180,12)\)

Khoảng cách Euclidean trên dữ liệu gốc:

\[
d(P,A)=\sqrt{(170-171)^2+(10-20)^2}
=\sqrt{101}\approx10{,}05,
\]

\[
d(P,B)=\sqrt{(170-180)^2+(10-12)^2}
=\sqrt{104}\approx10{,}20.
\]

Theo khoảng cách gốc, A gần P hơn B một chút. Nhưng kết quả bị ảnh hưởng bởi đơn vị và phạm vi biến. Giả sử trên tập train, độ lệch chuẩn chiều cao là 5 cm và độ lệch chuẩn thu nhập là 2 triệu đồng. Sau z-score scaling, chênh lệch chuẩn hóa là:

| Cặp | Chênh lệch chiều cao theo độ lệch chuẩn | Chênh lệch thu nhập theo độ lệch chuẩn |
| --- | ---: | ---: |
| P và A | \(1/5=0,2\) | \(10/2=5\) |
| P và B | \(10/5=2\) | \(2/2=1\) |

Khoảng cách sau chuẩn hóa:

\[
d_z(P,A)=\sqrt{0{,}2^2+5^2}\approx5{,}004,
\]

\[
d_z(P,B)=\sqrt{2^2+1^2}\approx2{,}236.
\]

Lúc này B gần P hơn. Thứ tự láng giềng đã thay đổi vì mỗi chênh lệch được đo theo mức biến thiên của chính đặc trưng đó.

Ví dụ này không nói rằng chuẩn hóa luôn làm B đúng về mặt nghiệp vụ. Nó cho thấy **quy tắc scale quyết định hình học của không gian đặc trưng**. Nếu chiều cao quan trọng gấp đôi thu nhập, ta có thể cần trọng số theo nghiệp vụ sau khi scale, thay vì mặc định hai chiều quan trọng ngang nhau.

### 1.2. Thuật toán nào nhạy với thang đo?

| Thuật toán | Vì sao cần quan tâm đến scale? |
| --- | --- |
| K-Nearest Neighbors (KNN) | Tìm láng giềng bằng khoảng cách; cột lớn có thể chi phối thứ tự gần xa |
| K-Means | Gán cụm dựa trên khoảng cách đến tâm cụm |
| DBSCAN | Dùng vùng lân cận theo bán kính epsilon |
| Hierarchical clustering | Khoảng cách ảnh hưởng cách ghép các cụm |
| SVM với RBF kernel | Kernel phụ thuộc khoảng cách giữa các vector |
| PCA | Phương sai lớn ở một cột có thể chi phối các thành phần chính |

Các mô hình dựa trên cây như Decision Tree, Random Forest và Gradient Boosting dạng cây thường ít nhạy với việc đổi đơn vị đơn điệu của một cột, vì phép chia nhánh dựa trên thứ tự/ngưỡng. Tuy vậy, vẫn cần kiểm tra preprocessing phù hợp cho các bước khác trong pipeline.

Linear Regression không regularization có thể cho dự đoán tương đương khi chỉ đổi đơn vị tuyến tính của cột và hệ số được điều chỉnh tương ứng. Nhưng scaling thường quan trọng với Ridge/Lasso, các thuật toán tối ưu dựa trên gradient và khi so sánh độ lớn hệ số.

## 2. Khoảng cách và hình học của dữ liệu

### 2.1. Euclidean distance

Euclidean distance là khoảng cách đường thẳng trong không gian:

\[
d_2(\mathbf{x},\mathbf{z})
=\sqrt{\sum_{j=1}^{p}(x_j-z_j)^2}.
\]

Đây là lựa chọn phổ biến cho KNN và K-Means. Bình phương chênh lệch khiến các khác biệt lớn có trọng số cao hơn.

### 2.2. Manhattan distance

Manhattan distance cộng trị tuyệt đối của chênh lệch từng chiều:

\[
d_1(\mathbf{x},\mathbf{z})
=\sum_{j=1}^{p}|x_j-z_j|.
\]

Nó có thể phù hợp trong một số không gian đặc trưng hoặc khi muốn giảm ảnh hưởng bình phương của chênh lệch lớn. Tuy nhiên, Manhattan vẫn nhạy với đơn vị và scale; đổi metric không thay thế bước xem xét thang đo.

### 2.3. Minkowski distance

Minkowski là họ khoảng cách tổng quát:

\[
d_q(\mathbf{x},\mathbf{z})
=\left(\sum_{j=1}^{p}|x_j-z_j|^q\right)^{1/q}.
\]

Với \(q=1\) ta có Manhattan; \(q=2\) là Euclidean. Tham số metric và bậc \(q\) có thể ảnh hưởng kết quả KNN, nên nên được lựa chọn bằng validation trong phạm vi hợp lý.

### 2.4. Khoảng cách có trọng số

Nếu đặc trưng có tầm quan trọng khác nhau, có thể dùng weighted Euclidean:

\[
d_w(\mathbf{x},\mathbf{z})
=\sqrt{\sum_{j=1}^{p}w_j(x_j-z_j)^2},
\quad w_j\ge0.
\]

Scaling và weighting là hai quyết định khác nhau:

- Scaling điều chỉnh đơn vị/phạm vi của từng cột.
- Weighting thể hiện mức quan trọng tương đối mà bài toán muốn gán cho từng cột.

Không nên dùng scale như cách ngầm định để mã hóa mức quan trọng nghiệp vụ. Nếu cần trọng số, hãy ghi rõ căn cứ và đánh giá trên dữ liệu validation.

### 2.5. Mahalanobis distance

Mahalanobis distance xét cả phương sai và tương quan giữa các đặc trưng:

\[
d_M(\mathbf{x},\mathbf{z})
=\sqrt{(\mathbf{x}-\mathbf{z})^T
\Sigma^{-1}(\mathbf{x}-\mathbf{z})},
\]

trong đó \(\Sigma\) là ma trận hiệp phương sai. Nó có thể hữu ích khi các chiều tương quan mạnh, nhưng cần ước lượng ma trận ổn định; trong số chiều lớn hoặc dữ liệu ít, nghịch đảo hiệp phương sai có thể không ổn định. Việc ước lượng \(\Sigma\) cũng phải fit từ train trong quy trình đánh giá.

## 3. Các phương pháp chuẩn hóa phổ biến

Không có một phép scaling tốt nhất cho mọi dữ liệu. Hãy chọn dựa trên phân phối, ngoại lệ, miền giá trị và thuật toán.

### 3.1. Standardization (Z-score)

Standardization trừ trung bình và chia cho độ lệch chuẩn của từng đặc trưng:

\[
z=\frac{x-\mu_{\mathrm{train}}}{\sigma_{\mathrm{train}}}.
\]

Sau khi fit trên train, mỗi cột thường có trung bình gần 0 và độ lệch chuẩn gần 1 trên chính tập train (tùy định nghĩa độ lệch chuẩn và sai số số học).

**Ưu điểm:**

- Đưa các cột về cùng đơn vị độ lệch chuẩn.
- Phù hợp làm điểm bắt đầu cho KNN, SVM RBF, PCA và mô hình tuyến tính có regularization.
- Không ép dữ liệu vào một khoảng cố định; giá trị test có thể nhỏ hơn 0 hoặc lớn hơn 1.

**Hạn chế:**

- Mean và standard deviation nhạy với ngoại lệ.
- Không làm phân phối trở thành phân phối chuẩn.
- Nếu dữ liệu lệch mạnh hoặc có đuôi dài, z-score có thể chưa phải lựa chọn tốt nhất.

### 3.2. Min-Max scaling

Min-Max đưa giá trị về một khoảng, thường là [0, 1]:

\[
x'=\frac{x-x_{\min,\mathrm{train}}}
{x_{\max,\mathrm{train}}-x_{\min,\mathrm{train}}}.
\]

**Ưu điểm:**

- Dễ diễn giải vì có khoảng giá trị xác định trên train.
- Hữu ích khi cần đầu vào trong một phạm vi cụ thể.
- Giữ thứ tự và quan hệ tuyến tính giữa các giá trị.

**Hạn chế:**

- Rất nhạy với min/max ngoại lệ.
- Giá trị mới ngoài phạm vi train có thể nhỏ hơn 0 hoặc lớn hơn 1 nếu không bật clipping.
- Không làm cho các phân phối có cùng hình dạng.

### 3.3. Robust scaling

RobustScaler dùng median và interquartile range (IQR):

\[
x'=\frac{x-\operatorname{median}_{\mathrm{train}}}
{Q_{3,\mathrm{train}}-Q_{1,\mathrm{train}}}.
\]

Trong đó \(Q_1\) là tứ phân vị thứ nhất và \(Q_3\) là tứ phân vị thứ ba.

**Ưu điểm:**

- Median và IQR ít bị ảnh hưởng bởi một số ngoại lệ cực đoan hơn mean/std.
- Có ích khi dữ liệu có đuôi dài hoặc vài giá trị rất lớn.

**Hạn chế:**

- Không loại bỏ ngoại lệ; chỉ thay đổi cách đặt tâm và thang đo.
- Nếu IQR bằng 0 hoặc rất nhỏ, cần xử lý cột gần như hằng số.
- Không đảm bảo khoảng giá trị cố định.

### 3.4. MaxAbs scaling

MaxAbsScaler chia mỗi cột cho trị tuyệt đối lớn nhất của cột trên train:

\[
x'=\frac{x}{\max_{\mathrm{train}}|x|}.
\]

Giá trị thường nằm trong [-1, 1] trên train. Phép biến đổi không trừ trung bình, nên giữ các giá trị 0. Đây là lựa chọn hữu ích với ma trận sparse, chẳng hạn dữ liệu đếm hoặc vector văn bản.

### 3.5. Chuẩn hóa vector theo hàng (Normalizer)

Normalizer chuẩn hóa **từng mẫu**, không chuẩn hóa từng cột:

\[
\mathbf{x}'=\frac{\mathbf{x}}{\|\mathbf{x}\|_2}.
\]

Sau L2 normalization, mỗi vector khác 0 có norm bằng 1. Cách này thường dùng với vector văn bản hoặc khi hướng vector quan trọng hơn độ lớn. Nó không thay thế StandardScaler: một phép scale theo cột, phép kia scale theo từng hàng.

Ví dụ hai vector (3,4) và (6,8) sau L2 normalization đều thành (0,6; 0,8). Hướng giống nhau nên cosine similarity bằng 1; độ lớn ban đầu đã bị loại bỏ.

### 3.6. Log transform và biến đổi phân phối

Với biến dương lệch phải như thu nhập hoặc số lượt truy cập, log transform có thể nén đuôi dài:

\[
x'=\log(1+x).
\]

Log transform thay đổi hình dạng phân phối, không chỉ đổi đơn vị. Nó có thể hữu ích trước khi scaling, nhưng cần kiểm tra ý nghĩa của 0, giá trị âm và khả năng diễn giải. Không áp dụng log trực tiếp cho dữ liệu âm nếu chưa định nghĩa phép biến đổi phù hợp.

QuantileTransformer hoặc PowerTransformer cũng có thể thay đổi phân phối; chúng cần được fit trên train và có thể làm thay đổi quan hệ khoảng cách đáng kể. Chỉ dùng khi có lý do và được đánh giá bằng validation.

### 3.7. Bảng so sánh

| Phương pháp | Công thức/cơ sở | Phù hợp khi | Điểm cần thận trọng |
| --- | --- | --- | --- |
| StandardScaler | Trừ mean, chia std | Phân phối không có ngoại lệ quá mạnh; cần z-score | Nhạy với outlier; không tạo phân phối chuẩn |
| MinMaxScaler | Đưa min/max train về [0,1] | Cần phạm vi cố định | Outlier kéo giãn thang đo; test có thể ngoài [0,1] |
| RobustScaler | Trừ median, chia IQR | Có ngoại lệ hoặc đuôi dài | Không xóa outlier; IQR có thể bằng 0 |
| MaxAbsScaler | Chia max absolute | Ma trận sparse, cần giữ zero | Nhạy với giá trị cực đại |
| Normalizer | Chuẩn hóa norm từng hàng | Hướng vector quan trọng, ví dụ văn bản | Loại bỏ thông tin về độ lớn mẫu |
| Log/Power/Quantile | Biến đổi phân phối | Dữ liệu lệch, quan hệ phi tuyến theo đơn vị | Thay đổi cấu trúc khoảng cách và cần kiểm định |

## 4. Tính tay các phép scaling

Giả sử một cột thời gian học của tập train có các giá trị:

\[
[2,\ 4,\ 6,\ 8,\ 10].
\]

Mean là 6. Độ lệch chuẩn tổng thể của năm giá trị này là:

\[
\sigma=\sqrt{\frac{(2-6)^2+(4-6)^2+(6-6)^2
+(8-6)^2+(10-6)^2}{5}}
=\sqrt{8}\approx2{,}828.
\]

Z-score của giá trị 8:

\[
z=\frac{8-6}{2{,}828}\approx0{,}707.
\]

Min-Max của 8:

\[
x'=\frac{8-2}{10-2}=0{,}75.
\]

Với Robust scaling, median là 6, \(Q_1=4\), \(Q_3=8\), nên IQR bằng 4:

\[
x'_{\mathrm{robust}}=\frac{8-6}{8-4}=0{,}5.
\]

Ba kết quả khác nhau vì mỗi phép biến đổi dùng một tâm và thang đo khác nhau. Khi dùng thư viện, kết quả độ lệch chuẩn hoặc cách nội suy quantile có thể phụ thuộc quy ước triển khai; cần dùng cùng thư viện/cấu hình khi tái lập.

## 5. Fit scaler ở đâu để tránh data leakage?

Quy tắc quan trọng nhất: **chỉ fit scaler trên dữ liệu train của từng lần đánh giá**. Mean, standard deviation, min, max, median và IQR đều là thống kê học từ dữ liệu. Nếu tính chúng trên cả train và test, phân phối test đã ảnh hưởng quá trình biến đổi.

Quy trình đúng:

1. Chia dữ liệu thành train và test theo mục tiêu đánh giá.
2. Fit scaler trên X_train.
3. Dùng scaler đã fit để transform X_train.
4. Dùng chính scaler đó để transform X_test.
5. Huấn luyện mô hình trên X_train đã transform và đánh giá trên X_test đã transform.

Không fit một scaler mới trên test. Nếu test có giá trị ngoài phạm vi train, đó là thông tin về dữ liệu mới cần được xử lý theo quy tắc đã định, không phải lý do để thay đổi scaler sau khi xem test.

### 5.1. Ví dụ lỗi leakage

Đoạn làm sai:

```python
from sklearn.preprocessing import StandardScaler

# Sai: thống kê được học từ cả train và test.
X_all_scaled = StandardScaler().fit_transform(X)
X_train_scaled = X_all_scaled[train_indices]
X_test_scaled = X_all_scaled[test_indices]
```

Đoạn đúng:

```python
from sklearn.preprocessing import StandardScaler

scaler = StandardScaler()
X_train_scaled = scaler.fit_transform(X_train)
X_test_scaled = scaler.transform(X_test)
```

Trong cross-validation, nếu scale toàn bộ X trước khi chia fold, thông tin từ fold validation cũng lọt vào scaler. Vì vậy, hãy đặt scaler trong Pipeline để mỗi fold tự fit scaler chỉ trên phần train của fold.

### 5.2. Pipeline gắn preprocessing với mô hình

Pipeline giúp tránh việc vô tình fit scaler trên toàn bộ dữ liệu và đảm bảo thứ tự biến đổi nhất quán khi dự đoán:

```python
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.neighbors import KNeighborsClassifier

knn_pipeline = make_pipeline(
    StandardScaler(),
    KNeighborsClassifier(n_neighbors=5),
)

knn_pipeline.fit(X_train, y_train)
predictions = knn_pipeline.predict(X_test)
```

Khi đưa Pipeline vào cross-validation hoặc GridSearchCV, scaler được fit riêng trong mỗi training fold. Khi gọi predict trên dữ liệu mới, Pipeline tự áp dụng scaler đã học từ train trước khi chạy KNN.

## 6. Ngoại lệ, dữ liệu thiếu và đặc trưng gần như hằng số

### 6.1. Ngoại lệ

StandardScaler và MinMaxScaler có thể bị một số giá trị cực đoan ảnh hưởng:

- Mean bị kéo về phía ngoại lệ.
- Standard deviation tăng khiến phần lớn giá trị còn lại co lại gần 0.
- Min/max bị kéo rộng, làm các giá trị phổ biến chiếm một khoảng rất nhỏ.

RobustScaler giảm ảnh hưởng của một số ngoại lệ khi ước lượng tâm và thang đo, nhưng không sửa lỗi dữ liệu. Trước khi scaling, hãy phân biệt giá trị cực đoan hợp lệ với lỗi nhập liệu. Không xóa hoặc winsorize ngoại lệ chỉ để mô hình đẹp hơn mà không có lý do nghiệp vụ.

### 6.2. Giá trị thiếu

Scaler thường không phải bước thay thế cho imputation. Với dữ liệu số, có thể điền median hoặc một giá trị phù hợp trước khi scale:

```python
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.neighbors import KNeighborsClassifier

numeric_knn = make_pipeline(
    SimpleImputer(strategy="median"),
    StandardScaler(),
    KNeighborsClassifier(n_neighbors=5),
)
```

Imputer cũng phải được fit trong Pipeline để median của validation/test không tham gia vào việc điền thiếu.

### 6.3. Cột hằng số hoặc gần hằng số

Nếu một cột có độ lệch chuẩn bằng 0, phép chia cho độ lệch chuẩn không có nghĩa. Scikit-learn xử lý cột hằng số trong StandardScaler bằng scale an toàn, nhưng cột đó không cung cấp thông tin phân biệt mẫu. Có thể loại cột không biến thiên bằng VarianceThreshold bên trong Pipeline.

Với cột gần hằng số, một khác biệt rất nhỏ có thể bị phóng đại sau chia cho std rất nhỏ. Hãy kiểm tra ý nghĩa đo lường và độ tin cậy của cột trước khi scale.

## 7. Biến phân loại và ma trận sparse

Không phải mọi đặc trưng đều là số liên tục. Một bảng có thể có tuổi, thu nhập, loại khóa và khu vực. Cần mã hóa biến phân loại trước khi dùng khoảng cách số.

### 7.1. One-hot encoding

Ví dụ course_type có ba giá trị: online, classroom và hybrid. One-hot encoding tạo ba cột nhị phân. Với hai mẫu thuộc hai category khác nhau, khoảng cách Euclidean giữa hai vector one-hot thường là \(\sqrt{2}\).

Không nên mặc định StandardScaler cho các cột one-hot. Việc scale một category hiếm có thể làm giá trị 1 của nó rất lớn vì độ lệch chuẩn nhỏ, khiến category hiếm có trọng số khoảng cách rất cao. Cách mã hóa và weighting biến phân loại cần phù hợp với ý nghĩa nghiệp vụ.

### 7.2. ColumnTransformer cho dữ liệu hỗn hợp

Ví dụ, scale các cột số, điền giá trị thiếu và one-hot encode các cột phân loại:

```python
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.neighbors import KNeighborsClassifier

numeric_features = ["age", "monthly_income", "study_minutes"]
categorical_features = ["course_type", "region"]

numeric_pipeline = make_pipeline(
    SimpleImputer(strategy="median"),
    StandardScaler(),
)

categorical_pipeline = make_pipeline(
    SimpleImputer(strategy="most_frequent"),
    OneHotEncoder(handle_unknown="ignore"),
)

preprocessor = ColumnTransformer(
    transformers=[
        ("numeric", numeric_pipeline, numeric_features),
        ("categorical", categorical_pipeline, categorical_features),
    ]
)

mixed_knn = make_pipeline(
    preprocessor,
    KNeighborsClassifier(n_neighbors=5),
)

mixed_knn.fit(X_train, y_train)
predictions = mixed_knn.predict(X_test)
```

Trong ví dụ, các cột số được impute và standardize; các cột phân loại được impute và one-hot encode. Pipeline bảo đảm các thống kê và encoder chỉ học từ phần train.

### 7.3. Sparse data

One-hot encoding hoặc TF-IDF có thể tạo ma trận sparse với phần lớn giá trị bằng 0. StandardScaler mặc định trừ mean, việc này làm các số 0 thành giá trị khác 0 và có thể phá cấu trúc sparse. Nếu cần giữ sparse, có thể dùng StandardScaler(with_mean=False) hoặc MaxAbsScaler.

Với TF-IDF, L2 normalization theo từng văn bản thường phù hợp khi so sánh cosine similarity. Cần phân biệt thao tác đó với scale từng cột từ vựng.

## 8. Chọn cách scaling theo thuật toán

| Thuật toán/tình huống | Cách bắt đầu có thể thử | Lưu ý |
| --- | --- | --- |
| KNN với đặc trưng số liên tục | StandardScaler | Thử RobustScaler nếu có ngoại lệ mạnh |
| KNN với feature có miền [0,1] tự nhiên | MinMaxScaler | Kiểm tra outlier và giá trị ngoài miền |
| KNN trên dữ liệu có outlier hợp lệ | RobustScaler | Vẫn cần phân tích outlier và metric |
| K-Means, DBSCAN | StandardScaler hoặc RobustScaler | Scale làm thay đổi cụm và ý nghĩa epsilon |
| SVM RBF | StandardScaler | Tìm gamma/C sau khi pipeline đã scale |
| PCA | StandardScaler thường là điểm bắt đầu | Nếu phương sai tuyệt đối có ý nghĩa, không scale máy móc |
| TF-IDF và cosine similarity | L2 Normalizer | Hướng vector thường quan trọng hơn độ dài văn bản |
| Random Forest/Decision Tree | Thường không cần scaling cho bản thân mô hình | Vẫn có thể cần preprocessing cho các bước khác |

Scale không phải thao tác trung lập: nó thay đổi hình học và do đó có thể thay đổi láng giềng, cụm hoặc margin của SVM. Hãy coi scaler là một thành phần mô hình cần được chọn và đánh giá bằng dữ liệu train/validation.

## 9. Thực hành Python: KNN trước và sau chuẩn hóa

Ví dụ dùng bộ dữ liệu Wine có sẵn trong scikit-learn. Các đặc trưng hóa học có thang đo khác nhau; KNN được đánh giá trước và sau StandardScaler trên cùng một cách chia và cùng folds.

Cài thư viện nếu môi trường chưa có:

```bash
python -m pip install scikit-learn pandas numpy
```

### 9.1. Tải dữ liệu và chia tập

```python
import pandas as pd

from sklearn.datasets import load_wine
from sklearn.model_selection import train_test_split, StratifiedKFold, cross_validate
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import accuracy_score, balanced_accuracy_score

dataset = load_wine(as_frame=True)
X = dataset.data
y = dataset.target

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.25,
    stratify=y,
    random_state=42,
)

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)
```

Tập test được giữ riêng. Không dùng test để chọn scaler hoặc số láng giềng.

### 9.2. Tạo mô hình chưa scale và có scale

```python
raw_knn = KNeighborsClassifier(
    n_neighbors=5,
    metric="minkowski",
    p=2,
)

scaled_knn = make_pipeline(
    StandardScaler(),
    KNeighborsClassifier(
        n_neighbors=5,
        metric="minkowski",
        p=2,
    ),
)

models = {
    "raw": raw_knn,
    "standard_scaled": scaled_knn,
}
```

### 9.3. So sánh bằng cùng cross-validation folds

```python
scoring = {
    "accuracy": "accuracy",
    "balanced_accuracy": "balanced_accuracy",
}

rows = []
for name, model in models.items():
    scores = cross_validate(
        model,
        X_train,
        y_train,
        cv=cv,
        scoring=scoring,
        n_jobs=-1,
    )

    rows.append({
        "model": name,
        "cv_accuracy_mean": scores["test_accuracy"].mean(),
        "cv_accuracy_std": scores["test_accuracy"].std(),
        "cv_balanced_accuracy_mean":
            scores["test_balanced_accuracy"].mean(),
    })

cv_results = pd.DataFrame(rows).sort_values(
    "cv_balanced_accuracy_mean",
    ascending=False,
)
print(cv_results.to_string(index=False))
```

Kết quả số cụ thể phụ thuộc phiên bản thư viện và cách chia fold. Điều cần quan sát là liệu scaling có cải thiện điểm trung bình và độ ổn định hay không. Không nên khẳng định mô hình có scale luôn thắng trên mọi bộ dữ liệu.

### 9.4. Fit mô hình được chọn và đánh giá test

Giả sử quy tắc lựa chọn trước là chọn cấu hình có balanced accuracy CV trung bình cao nhất:

```python
best_name = cv_results.iloc[0]["model"]
best_model = models[best_name]
best_model.fit(X_train, y_train)

test_predictions = best_model.predict(X_test)

print("Selected model:", best_name)
print("Test accuracy:",
      accuracy_score(y_test, test_predictions))
print("Test balanced accuracy:",
      balanced_accuracy_score(y_test, test_predictions))
```

Test chỉ được dùng sau khi đã chọn cấu hình bằng CV. Nếu sau khi xem test lại thay đổi scaler, metric hoặc số láng giềng, test đã tham gia lựa chọn; khi đó cần một tập đánh giá độc lập mới hoặc nested cross-validation.

### 9.5. Tìm số láng giềng trong Pipeline

Có thể dùng GridSearchCV để chọn k sau khi đã đặt scaler trong Pipeline:

```python
from sklearn.model_selection import GridSearchCV

search_pipeline = make_pipeline(
    StandardScaler(),
    KNeighborsClassifier(),
)

param_grid = {
    "kneighborsclassifier__n_neighbors": [3, 5, 7, 9, 11],
    "kneighborsclassifier__weights": ["uniform", "distance"],
    "kneighborsclassifier__p": [1, 2],
}

search = GridSearchCV(
    estimator=search_pipeline,
    param_grid=param_grid,
    scoring="balanced_accuracy",
    cv=cv,
    n_jobs=-1,
)

search.fit(X_train, y_train)
print("Best parameters:", search.best_params_)
print("Best CV score:", search.best_score_)

best_knn = search.best_estimator_
test_predictions = best_knn.predict(X_test)
print("Test balanced accuracy:",
      balanced_accuracy_score(y_test, test_predictions))
```

Vì scaler nằm trong Pipeline, mỗi fold của GridSearchCV fit scaler trên phần train tương ứng. Các tham số k, weights và p được chọn trong CV; test vẫn chỉ dùng để đánh giá cuối.

## 10. Đánh giá đúng với nhóm và thời gian

Nếu dữ liệu có nhiều dòng cho cùng một học viên, người nói, thiết bị hoặc bản ghi gốc, random split theo dòng có thể đưa các mẫu rất giống nhau vào cả train và test. KNN đặc biệt dễ tận dụng các mẫu gần trùng này để đạt điểm cao giả tạo.

### 10.1. Group split

Nếu mục tiêu là dự đoán cho học viên mới, dùng student_id làm group key để giữ mọi dòng của một học viên trong cùng partition. Nếu mục tiêu là dự đoán cho cohort mới, dùng cohort_id. Nếu âm thanh được cắt thành nhiều đoạn từ cùng một recording, recording_id có thể là đơn vị cần giữ cùng nhau.

Pipeline vẫn phải chứa scaler:

```python
from sklearn.model_selection import GroupKFold, cross_validate

group_cv = GroupKFold(n_splits=5)
group_scores = cross_validate(
    scaled_knn,
    X,
    y,
    groups=group_ids,
    cv=group_cv,
    scoring="balanced_accuracy",
)
print(group_scores["test_score"].mean())
```

Biến group_ids trong ví dụ phải là một vector metadata có cùng số dòng và đúng thứ tự với X/y. GroupKFold không tự bảo đảm phân phối nhãn cân bằng giữa các fold; hãy kiểm tra số lượng nhóm và lớp trong từng fold.

### 10.2. Time split

Nếu mục tiêu là dự đoán tương lai, train trên thời gian trước và test trên thời gian sau. Không để dữ liệu của một thời điểm tương lai tham gia vào thống kê scaler hoặc imputer của quá khứ. Với dữ liệu có cả nhóm và thời gian, cần thiết kế split phản ánh đúng kịch bản triển khai, chẳng hạn dự đoán cohort mới trong kỳ tiếp theo.

### 10.3. Nested cross-validation

Nếu vừa chọn scaler, vừa chọn k, metric, weights hoặc p, điểm CV tốt nhất trong quá trình tìm kiếm có thể lạc quan. Nested CV dùng inner folds để lựa chọn cấu hình và outer folds để đánh giá toàn bộ quy trình lựa chọn. Nếu có test độc lập đủ lớn, có thể giữ test đó cho lần đánh giá cuối cùng.

## 11. Những hiểu lầm thường gặp

| Hiểu lầm | Thực tế |
| --- | --- |
| Chuẩn hóa làm dữ liệu trở thành phân phối chuẩn | StandardScaler chỉ đổi tâm và độ lệch chuẩn; không tự thay đổi hình dạng thành Gaussian |
| MinMaxScaler bảo đảm mọi dữ liệu tương lai nằm trong [0,1] | Giá trị test ngoài min/max train có thể ra ngoài khoảng này nếu không clipping |
| RobustScaler xóa ngoại lệ | Nó dùng median/IQR để scale; các điểm cực đoan vẫn tồn tại |
| Normalizer giống StandardScaler | Normalizer scale từng hàng; StandardScaler scale từng cột |
| Mọi cột đều phải được scale như nhau | Cột số, one-hot, sparse và biến có ý nghĩa nghiệp vụ cần xử lý khác nhau |
| Scale trên toàn bộ dữ liệu rồi mới chia là vô hại | Thống kê test đã ảnh hưởng preprocessing, gây leakage |
| Cứ scale là KNN sẽ tốt hơn | Scale thay đổi hình học; cần so sánh bằng validation |
| Decision Tree cũng luôn cần StandardScaler | Bản thân phép chia nhánh của cây thường ít nhạy với đơn vị |
| Chênh lệch đơn vị là khác biệt về tầm quan trọng | Scale sửa thang đo; weighting mới thể hiện trọng số chủ đích |

## 12. Bài tập thực hành và tự đối chiếu

### Bài tập 1 — Khoảng cách trước và sau scale

Cho điểm truy vấn \(P=(170,10)\), hai ứng viên \(A=(171,20)\), \(B=(180,12)\). Hai chiều lần lượt là chiều cao (cm) và thu nhập (triệu đồng). Giả sử độ lệch chuẩn trên train là 5 cm và 2 triệu đồng.

1. Tính Euclidean distance từ P đến A và từ P đến B trên dữ liệu gốc.
2. Tính khoảng cách sau z-score scaling.
3. Ứng viên nào gần P hơn trước và sau scaling?
4. Giải thích vì sao thay đổi thứ tự láng giềng không có nghĩa một scaler luôn đúng về mặt nghiệp vụ.

### Bài tập 2 — Chọn scaler

Một bộ dữ liệu có các đặc trưng:

- Số phút học, phân phối lệch phải và có một số giá trị rất lớn nhưng hợp lệ.
- Tuổi, nằm trong phạm vi tương đối hẹp.
- Vector TF-IDF sparse của nội dung văn bản.

Hãy đề xuất cách xử lý cho từng nhóm đặc trưng và giải thích vì sao không nên áp dụng một phép scale duy nhất cho toàn bộ ma trận.

### Bài tập 3 — Phát hiện leakage

Một nhóm thực hiện StandardScaler.fit_transform trên toàn bộ X rồi mới gọi train_test_split.

1. Sai ở đâu?
2. Thống kê nào của test đã ảnh hưởng scaler?
3. Viết lại thứ tự đúng.
4. Vì sao Pipeline đặc biệt hữu ích khi dùng cross-validation?

### Bài tập 4 — Dữ liệu hỗn hợp

Một bảng có age, income, course_type và region. Hãy mô tả cách dùng ColumnTransformer để:

1. Điền thiếu và StandardScaler cho cột số.
2. Điền thiếu và OneHotEncoder cho cột phân loại.
3. Đặt toàn bộ preprocessing trước KNN trong Pipeline.
4. Giải thích vì sao không nên tự động StandardScaler từng cột one-hot hiếm.

### Bài tập 5 — Chọn cách chia dữ liệu

Một học viên có nhiều bản ghi theo tuần; mục tiêu là tìm láng giềng để dự đoán cho học viên mới ở cohort tiếp theo. Hãy xác định group key và cách chia thời gian. Nêu một kiểm tra để chắc chắn không có học viên hoặc cohort bị rò rỉ qua train/test.

### Gợi ý tự đối chiếu

**Bài 1:** Trên dữ liệu gốc, \(d(P,A)=\sqrt{101}\approx10{,}05\), \(d(P,B)=\sqrt{104}\approx10{,}20\), nên A gần hơn. Sau scale, A có chênh lệch z là (0,2; 5), khoảng cách \(\sqrt{25{,}04}\approx5{,}004\); B có chênh lệch (2; 1), khoảng cách \(\sqrt{5}\approx2{,}236\), nên B gần hơn. Scale đã thay đổi cách mỗi chiều đóng góp; lựa chọn cuối phải dựa trên ý nghĩa đặc trưng và hiệu quả validation.

**Bài 2:** Có thể dùng RobustScaler cho số phút học nếu ngoại lệ hợp lệ và cần giảm ảnh hưởng của chúng lên thang đo; cũng nên xem log1p nếu phân phối lệch phải và biến không âm. Tuổi có thể dùng StandardScaler hoặc MinMaxScaler tùy mô hình. TF-IDF sparse thường dùng L2 normalization hoặc giữ cách scale sparse phù hợp; không trừ mean vì có thể phá sparsity. Sau đó cân nhắc trọng số tương đối giữa nhóm số và văn bản.

**Bài 3:** Fit trên toàn X làm mean và standard deviation của test lọt vào preprocessing. Chia train/test trước, fit scaler trên X_train, transform cả X_train và X_test bằng scaler đó. Trong CV, Pipeline đảm bảo scaler được fit riêng bên trong từng training fold.

**Bài 4:** Dùng ColumnTransformer với numeric pipeline gồm SimpleImputer(median) và StandardScaler; categorical pipeline gồm SimpleImputer(most_frequent) và OneHotEncoder(handle_unknown="ignore"); đặt preprocessor cùng KNeighborsClassifier trong Pipeline. Scale one-hot hiếm có thể phóng đại category hiếm và làm nó chi phối khoảng cách.

**Bài 5:** Nếu dự đoán học viên mới, group theo student_id; nếu đánh giá cohort tương lai, train ở cohort/kỳ trước và test ở kỳ sau. Sau chia, kiểm tra giao student_id và cohort_id theo yêu cầu phải rỗng; đồng thời kiểm tra thời điểm của mọi đặc trưng không vượt quá thời điểm dự đoán.

## 13. Ghi nhớ

Trước khi dùng thuật toán dựa trên khoảng cách, hãy kiểm tra:

1. **Đơn vị và phạm vi:** các cột có thang đo rất khác nhau không?
2. **Metric:** Euclidean, Manhattan, Minkowski, cosine hay Mahalanobis có phù hợp với khái niệm giống nhau của bài toán không?
3. **Scaler:** Standard, MinMax, Robust, MaxAbs hay row normalization phù hợp với phân phối và cấu trúc dữ liệu?
4. **Đặc trưng đặc biệt:** ngoại lệ, missing values, cột hằng số, one-hot và sparse cần được xử lý thế nào?
5. **Pipeline:** imputer, scaler, encoder và estimator có được fit cùng nhau trên train không?
6. **Đánh giá:** cùng folds, group/time split và test độc lập có phản ánh tình huống triển khai không?
7. **Trọng số nghiệp vụ:** sau khi scale, có cần điều chỉnh mức quan trọng tương đối của các nhóm đặc trưng không?

Chuẩn hóa không phải thủ tục trang trí dữ liệu. Nó định nghĩa cách thuật toán nhìn thấy độ gần nhau giữa các mẫu. Chọn phép biến đổi có căn cứ, fit đúng trong pipeline và kiểm tra trên dữ liệu chưa thấy sẽ giúp KNN cùng các thuật toán dựa trên khoảng cách đưa ra láng giềng có ý nghĩa hơn và khái quát hóa đáng tin cậy hơn.
