# So sánh kNN với mô hình tham số trên cùng đặc trưng

Hai mô hình có thể nhận cùng một bảng đặc trưng nhưng đưa ra dự đoán rất khác nhau vì chúng học theo những giả định khác nhau. **k-Nearest Neighbors (kNN)** dựa vào các điểm huấn luyện gần một quan sát mới để suy ra nhãn; **mô hình tham số** như Logistic Regression học một tập hệ số có kích thước cố định để mô tả quan hệ giữa đặc trưng và kết quả. So sánh chúng trên cùng đặc trưng giúp ta hiểu phần cải thiện đến từ cách biểu diễn dữ liệu hay từ cách mô hình học quan hệ.

Trong module **AI_MACHINE_LEARNING**, bài toán thực tế được chuyển thành bài toán dự đoán, dữ liệu được chuẩn bị và đặc trưng được xây dựng trước khi huấn luyện, so sánh mô hình và phân tích sai số. Bài học này tập trung vào việc so sánh kNN với Logistic Regression trên **cùng feature matrix, cùng nhãn, cùng chiến lược chia tập và cùng quy trình tiền xử lý**. Ta sẽ xem xét hình học khoảng cách, tác động của k và metric, giả định của mô hình tham số, chi phí tính toán và cách đánh giá công bằng.

Sau bài học, bạn có thể:

- Giải thích kNN là phương pháp phi tham số, dự đoán dựa trên các láng giềng trong dữ liệu huấn luyện.
- Mô tả Logistic Regression như một mô hình tham số với số hệ số cố định theo số đặc trưng.
- So sánh hai mô hình khi giữ nguyên feature matrix, nhãn, split và metric.
- Giải thích vì sao scaling, encoding, feature selection và khoảng cách ảnh hưởng mạnh đến kNN.
- Điều chỉnh số láng giềng, trọng số khoảng cách và regularization bằng cross-validation.
- Đọc các metric xếp hạng, xác suất và quyết định lớp mà không nhầm lẫn.
- Phân tích bias–variance, dữ liệu nhiều chiều, chi phí train/inference và trường hợp phù hợp của mỗi mô hình.

## 1. Câu hỏi của phép so sánh

Giả sử hệ thống học tập muốn dự đoán một học viên có hoàn thành hoạt động trong tuần tới hay không. Mỗi snapshot là một hàng, với các feature đã có tại thời điểm dự đoán: số phiên trong 7 ngày gần nhất, số ngày hoạt động trong 28 ngày, số ngày kể từ lần nộp bài gần nhất, tỷ lệ bài tập đã nộp, mức độ khó của nội dung và tỷ lệ hoàn thành trong lịch sử.

Ta muốn biết: với cùng các thông tin đầu vào ấy, mô hình dựa trên láng giềng có dự đoán tốt hơn mô hình tuyến tính hay không?

Để trả lời, cần cố định các yếu tố ngoài mô hình:

| Yếu tố | Quy tắc so sánh |
| --- | --- |
| Đối tượng | Cùng một đơn vị quan sát, ví dụ một snapshot học viên |
| Feature matrix | Cùng tập cột, cùng công thức và cùng thứ tự |
| Nhãn | Cùng định nghĩa mục tiêu và cùng thời hạn quan sát |
| Train/validation/test | Cùng các hàng trong từng tập |
| Preprocessing | Cùng quy tắc imputation, encoding và scaling; fit trong train/fold train |
| Cross-validation | Cùng các fold để chọn siêu tham số |
| Metric | Cùng metric chính và metric phụ |
| Ngân sách tìm kiếm | Quy mô tìm kiếm hợp lý và được ghi rõ cho từng mô hình |

Nếu kNN được dùng thêm 20 feature mà Logistic Regression không có, hoặc test được chọn lại riêng cho mỗi mô hình, kết luận không còn là so sánh cách học trên cùng đặc trưng.

### 1.1. “Cùng đặc trưng” có nghĩa gì?

Cùng đặc trưng nghĩa là hai mô hình nhận cùng thông tin nghiệp vụ và cùng các cột đầu vào. Một số phép biến đổi kỹ thuật như imputation và scaling cũng nên được thống nhất trong phép so sánh cơ bản.

Tuy nhiên, không nên nhầm “cùng cột gốc” với “mọi mô hình buộc phải dùng cùng cách biểu diễn trong mọi thí nghiệm”. kNN rất nhạy với thang đo vì khoảng cách phụ thuộc độ lớn số học; Logistic Regression cũng thường cần scale khi regularization. Nếu một thí nghiệm dùng metric khoảng cách đặc thù hoặc một biểu diễn khác, phải ghi rõ đó là biến thể thí nghiệm, không còn là so sánh kiểm soát hoàn toàn cùng representation.

### 1.2. Xác định mục tiêu triển khai trước khi chia tập

Nếu mục tiêu là dự đoán tương lai cho học viên hiện tại, nên chia theo thời gian. Nếu mục tiêu là dự đoán cho học viên hoàn toàn mới, cần chia theo `student_id` để một học viên không xuất hiện ở cả train và test. Nếu có nhiều snapshot của cùng người học, random row split có thể làm kNN tìm thấy một snapshot rất giống của chính người đó trong train, khiến kết quả test quá lạc quan.

Với dữ liệu độc lập và cùng phân phối, stratified random split có thể dùng làm ví dụ ban đầu. Với dữ liệu thực tế có thời gian hoặc nhóm, phải thay bằng split mô phỏng đúng môi trường triển khai.

## 2. kNN hoạt động như thế nào?

kNN là phương pháp **phi tham số (non-parametric)** và thường được gọi là **lazy learning**. Thay vì học một phương trình toàn cục ngay trong giai đoạn fit, kNN giữ lại dữ liệu huấn luyện. Khi có một điểm mới, nó tìm k điểm huấn luyện gần nhất rồi tổng hợp nhãn của các điểm đó.

Với dữ liệu huấn luyện:

\[
D=\{(\mathbf{x}_i,y_i)\}_{i=1}^{n},
\]

và một điểm cần dự đoán \(\mathbf{x}\), kNN thực hiện:

1. Tính khoảng cách từ \(\mathbf{x}\) đến các điểm huấn luyện.
2. Chọn tập chỉ số \(N_k(\mathbf{x})\) gồm k láng giềng gần nhất.
3. Tổng hợp nhãn hoặc giá trị mục tiêu của các láng giềng để tạo dự đoán.

### 2.1. Khoảng cách Euclid và Manhattan

Với vector có p đặc trưng số, khoảng cách Euclid là:

\[
d_2(\mathbf{x},\mathbf{x}_i)
=\sqrt{\sum_{j=1}^{p}(x_j-x_{ij})^2}.
\]

Khoảng cách Manhattan:

\[
d_1(\mathbf{x},\mathbf{x}_i)
=\sum_{j=1}^{p}|x_j-x_{ij}|.
\]

Khoảng cách Minkowski tổng quát:

\[
d_r(\mathbf{x},\mathbf{x}_i)
=\left(\sum_{j=1}^{p}|x_j-x_{ij}|^r\right)^{1/r}.
\]

- \(r=1\): Manhattan.
- \(r=2\): Euclid.
- Giá trị r lớn hơn làm khác đi cách các sai khác lớn đóng góp vào khoảng cách.

Khoảng cách chỉ có ý nghĩa khi các trục đặc trưng được đo theo thang phù hợp. Nếu một cột là số tiền có miền 0–100000 và một cột là tỷ lệ 0–1, cột tiền có thể chi phối gần như toàn bộ khoảng cách Euclid.

### 2.2. Phân loại bằng bỏ phiếu láng giềng

Với phân loại nhị phân, dự đoán đơn giản là lớp chiếm đa số trong k láng giềng:

\[
\hat y(\mathbf{x})
=\operatorname{mode}\{y_i:i\in N_k(\mathbf{x})\}.
\]

Một cách diễn giải xác suất là tỷ lệ láng giềng thuộc lớp 1:

\[
\hat P(y=1\mid\mathbf{x})
=\frac{1}{k}\sum_{i\in N_k(\mathbf{x})}y_i.
\]

Nếu 7 trong 9 láng giềng thuộc lớp 1, xác suất theo bỏ phiếu đều là \(7/9\approx0.778\). Đây là tỷ lệ lớp trong vùng lân cận được chọn, không tự động là xác suất đã được calibration tốt.

### 2.3. Trọng số theo khoảng cách

Không phải láng giềng nào cũng có mức liên quan như nhau. Ta có thể cho điểm gần đóng góp nhiều hơn:

\[
w_i=\frac{1}{d(\mathbf{x},\mathbf{x}_i)+\varepsilon},
\]

\[
\hat P(y=1\mid\mathbf{x})
=\frac{\sum_{i\in N_k(\mathbf{x})}w_i y_i}
{\sum_{i\in N_k(\mathbf{x})}w_i}.
\]

\(\varepsilon\) là số nhỏ để tránh chia cho 0 trong biểu diễn minh họa. Trong thư viện, quy tắc xử lý khi có nhiều điểm trùng đúng vị trí cần tuân theo triển khai của estimator.

- `weights="uniform"`: mọi láng giềng có trọng số bằng nhau.
- `weights="distance"`: láng giềng gần hơn có trọng số lớn hơn.

Distance weighting có thể giúp giảm ảnh hưởng của điểm ở rìa lân cận, nhưng không đảm bảo cải thiện trên mọi dữ liệu. Cần chọn bằng validation/CV.

### 2.4. k ảnh hưởng đến bias và variance

Số láng giềng k điều khiển độ rộng vùng lân cận:

- **k nhỏ:** mô hình phản ứng mạnh với điểm gần nhất, ranh giới linh hoạt, dễ nhạy với nhiễu và outlier; variance thường cao.
- **k lớn:** dự đoán được làm mượt trên vùng rộng, ít nhạy với một điểm đơn lẻ; bias có thể tăng vì cấu trúc cục bộ bị làm phẳng.
- **k quá lớn:** có thể khiến lớp phổ biến chi phối phần lớn vùng dữ liệu.
- **k quá nhỏ:** có thể ghi nhớ dữ liệu huấn luyện, nhất là khi có bản ghi trùng hoặc gần trùng.

Với phân loại nhị phân, k lẻ đôi khi giảm khả năng hòa phiếu khi bỏ phiếu đều, nhưng không giải quyết mọi trường hợp hòa nếu có trọng số hoặc nhiều lớp. Chọn k bằng cross-validation thay vì dựa vào một quy tắc cố định.

## 3. Mô hình tham số: Logistic Regression làm đối chứng

Một mô hình tham số giả định một dạng hàm cụ thể và học một số hữu hạn tham số từ dữ liệu. Logistic Regression cho phân loại nhị phân là ví dụ phù hợp để đối chiếu với kNN.

Với vector đặc trưng \(\mathbf{x}\):

\[
z=\beta_0+\boldsymbol{\beta}^{T}\mathbf{x},
\qquad
\hat P(y=1\mid\mathbf{x})=\sigma(z)
=\frac{1}{1+e^{-z}}.
\]

Mô hình giả định **log-odds** tuyến tính theo các đặc trưng đã cung cấp:

\[
\log\frac{P(y=1\mid\mathbf{x})}
{1-P(y=1\mid\mathbf{x})}
=\beta_0+\boldsymbol{\beta}^{T}\mathbf{x}.
\]

Số tham số tăng theo số đặc trưng, không tăng theo số điểm huấn luyện. Khi dữ liệu mới đến, mô hình không cần tìm láng giềng trong toàn bộ train; nó tính một tổ hợp tuyến tính rồi qua sigmoid.

### 3.1. Mô hình học điều gì?

Logistic Regression thường tối ưu binary log loss, có thể kèm regularization:

\[
J(\boldsymbol{\beta})
=-\frac{1}{n}\sum_{i=1}^{n}
\left[
y_i\log p_i+(1-y_i)\log(1-p_i)
\right]
+\lambda\Omega(\boldsymbol{\beta}).
\]

Regularization L2 co nhỏ hệ số, L1 có thể đưa một số hệ số về 0. Trong scikit-learn, tham số `C` là nghịch đảo cường độ regularization: C nhỏ phạt mạnh hơn, C lớn phạt yếu hơn.

Logistic Regression có thể biểu diễn quan hệ phi tuyến nếu ta chủ động tạo các đặc trưng như bình phương, tương tác hoặc spline. Nhưng nếu chỉ dùng các cột số gốc, mô hình có dạng tuyến tính trong log-odds. kNN có thể tạo ranh giới cục bộ phức tạp hơn mà không cần chỉ rõ trước dạng phương trình, đổi lại nó phụ thuộc mạnh vào hình học của feature space.

### 3.2. Vì sao gọi là mô hình tham số?

Sau khi fit, Logistic Regression lưu một intercept và một hệ số cho mỗi feature (hoặc mỗi lớp trong bài toán nhiều lớp). Dù train có thêm nhiều hàng, số hệ số vẫn giữ nguyên nếu số feature không đổi.

kNN không nén dữ liệu huấn luyện thành một vector hệ số cố định tương tự. Nó cần lưu các điểm huấn luyện hoặc một cấu trúc chỉ mục có thể truy xuất chúng. Bởi vậy kNN là phi tham số theo cách phân loại phổ biến trong học máy.

“Phi tham số” không có nghĩa kNN không có siêu tham số. k, metric, weights và thuật toán tìm kiếm đều là các lựa chọn cần điều chỉnh; chỉ có điều mô hình không giả định một số hữu hạn hệ số toàn cục mô tả trực tiếp ranh giới.

### 3.3. Nếu mục tiêu là hồi quy

Với hồi quy, kNN dự đoán bằng trung bình giá trị mục tiêu của các láng giềng, hoặc trung bình có trọng số khoảng cách:

\[
\hat y(\mathbf{x})=\frac{1}{k}\sum_{i\in N_k(\mathbf{x})}y_i.
\]

Mô hình tham số đối chứng có thể là Linear Regression hoặc Ridge:

\[
\hat y(\mathbf{x})=\beta_0+\boldsymbol{\beta}^{T}\mathbf{x}.
\]

Nguyên tắc so sánh vẫn giống nhau: giữ cùng feature matrix, split, preprocessing và folds; tìm k/weights/metric cho kNN và regularization cho Ridge bằng CV; đánh giá trên cùng test bằng MAE, RMSE hoặc metric gắn với chi phí. Bài thực hành trong tài liệu dùng phân loại nhị phân để minh họa Logistic Regression và các metric xác suất.

## 4. So sánh trực tiếp: hai cách học từ cùng một feature matrix

```mermaid
flowchart TB
    A[Snapshot và nhãn đã xác định] --> B[Cùng feature matrix X và y]
    B --> C[Chia train / validation / test]
    C --> D[Pipeline preprocessing]
    D --> E[kNN: khoảng cách và láng giềng]
    D --> F[Logistic Regression: hệ số và log-odds]
    E --> G[Metric trên cùng validation/test]
    F --> G
    G --> H[Phân tích sai số và chi phí]
```

| Khía cạnh | kNN | Logistic Regression |
| --- | --- | --- |
| Loại mô hình | Phi tham số, dựa trên instance | Tham số, dạng hàm được giả định |
| Cách học | Giữ dữ liệu; dự đoán dựa trên láng giềng | Tối ưu hệ số từ dữ liệu |
| Cấu trúc quan hệ | Cục bộ, phụ thuộc khoảng cách | Toàn cục, tuyến tính trong log-odds nếu không mở rộng feature |
| Số tham số/memory | Lưu nhiều điểm huấn luyện, khoảng \(O(np)\) | Lưu hệ số, khoảng \(O(p)\) cho nhị phân |
| Scaling | Rất quan trọng với khoảng cách | Thường quan trọng khi có regularization |
| Dự đoán | Tìm láng giềng rồi tổng hợp | Tính tích vô hướng và sigmoid |
| Khả năng diễn giải | Giải thích bằng các ví dụ gần nhất | Có hệ số và odds ratio, với giới hạn |
| Dữ liệu nhiều chiều | Khoảng cách có thể mất ý nghĩa | Cũng có thể overfit, nhưng không phụ thuộc truy vấn láng giềng |
| Thêm dữ liệu train | Có thể làm dự đoán thay đổi trực tiếp do láng giềng mới | Thường cần fit lại để cập nhật hệ số |
| Chi phí inference | Có thể cao khi train lớn | Thường thấp và ổn định theo p |

Điểm cần giữ trong đầu: kNN học một quy tắc cục bộ từ mật độ và nhãn lân cận; Logistic Regression học một quy tắc toàn cục dưới giả định log-odds tuyến tính. Cả hai có thể hoạt động tốt hoặc kém tùy cấu trúc thật của dữ liệu.

## 5. Chuẩn bị cùng feature matrix cho hai mô hình

### 5.1. Scaling trước khi tính khoảng cách

Giả sử hai học viên có đặc trưng:

| Feature | Học viên A | Học viên B |
| --- | ---: | ---: |
| Số phiên trong 7 ngày | 4 | 5 |
| Tỷ lệ nộp bài | 0,60 | 0,70 |
| Số phút học | 120 | 180 |

Chênh lệch theo số phiên là 1, theo tỷ lệ là 0,1 và theo phút là 60. Nếu dùng Euclid trực tiếp, chênh lệch 60 phút áp đảo hai biến còn lại.

Chuẩn hóa z-score:

\[
z_{ij}=\frac{x_{ij}-\mu_j}{s_j},
\]

trong đó \(\mu_j\) và \(s_j\) được fit trên train. Sau chuẩn hóa, mỗi cột số có thang đo tương đối so sánh được. Tuy vậy, standardization không tự bảo đảm mỗi feature có tầm quan trọng nghiệp vụ ngang nhau; nó chỉ điều chỉnh thang đo theo thống kê train.

Các lựa chọn khác:

- **Min-Max scaling:** đưa feature về khoảng định trước, thường [0,1]; nhạy với outlier nếu min/max cực đoan.
- **Robust scaling:** dùng median và IQR; hữu ích khi có outlier.
- **Normalization theo vector:** đưa độ dài vector mỗi hàng về 1; thường phù hợp với một số bài toán hướng/cosine.
- **Biến đổi log hoặc clipping:** có thể cần cho feature đuôi dài, nhưng phải định nghĩa và fit đúng quy trình.

Trong phép so sánh cơ bản, dùng một preprocessing pipeline chung cho cả kNN và Logistic Regression để cô lập ảnh hưởng của thuật toán.

### 5.2. Missing và category

kNN chuẩn trong scikit-learn không tự xử lý NaN trong khoảng cách thông thường. Cần impute hoặc dùng phương pháp khoảng cách có xử lý missing được định nghĩa rõ. Logistic Regression cũng cần đầu vào số hữu hạn.

Với biến phân loại:

- One-hot encoding tạo các cột 0/1; kNN dùng khoảng cách giữa các vector dummy.
- Mã hóa nhãn bằng số nguyên không nên được dùng trực tiếp như một đại lượng khoảng cách nếu các số chỉ là mã category.
- Category hiếm hoặc cardinality cao có thể làm khoảng cách bị chi phối bởi các chiều dummy.
- Với dữ liệu hỗn hợp số và category, có thể cần metric chuyên biệt như Gower hoặc thiết kế trọng số theo nhóm feature.

Nếu dùng one-hot encoding, phải kiểm tra ý nghĩa khoảng cách: hai category khác nhau có thể cách nhau cùng một khoảng, dù khác biệt nghiệp vụ không ngang nhau. Đây là quyết định thiết kế representation, không phải điều mà kNN tự hiểu.

### 5.3. Feature không liên quan làm nhiễu khoảng cách

Giả sử chỉ có hai feature mang tín hiệu, nhưng ta thêm 100 cột nhiễu. Tổng bình phương sai khác từ các cột không liên quan có thể làm các điểm có nhãn giống nhau trông xa nhau. kNN dễ bị ảnh hưởng bởi feature dư thừa và chiều cao.

Có thể thử feature selection hoặc dimensionality reduction, nhưng các bước đó phải được fit bên trong train/fold train. Để so sánh công bằng, nếu thay đổi feature set, hãy áp dụng cùng feature set đã chọn cho cả hai mô hình và báo đó là thí nghiệm riêng.

## 6. Chọn k và metric khoảng cách

### 6.1. Tìm k bằng cross-validation

Không có một k tốt cho mọi bài toán. Có thể thử một dải giá trị từ nhỏ đến lớn, chọn theo metric phù hợp trên CV. Dải k nên xét quy mô train: k không thể vượt số mẫu trong fold train.

Các câu hỏi khi chọn:

- k nhỏ có làm kết quả biến động mạnh giữa các fold không?
- k lớn có làm mô hình nghiêng về lớp phổ biến không?
- kNN uniform hay distance-weighted tốt hơn?
- Manhattan hay Euclid phù hợp hơn với dữ liệu?
- Metric chính là ROC-AUC, average precision hay log loss?
- Thời gian inference và bộ nhớ có đáp ứng yêu cầu không?

Nếu mục tiêu là xếp hạng rủi ro, ROC-AUC hoặc average precision có thể phù hợp. Nếu cần xác suất để ra quyết định theo chi phí, cần đánh giá log loss, Brier score và calibration.

### 6.2. Euclid hay Manhattan?

Euclid bình phương sai khác trước khi cộng, nên sai khác lớn có ảnh hưởng mạnh. Manhattan cộng trị tuyệt đối, có thể bền hơn trong một số cấu trúc dữ liệu nhiều chiều hoặc khi sai khác theo từng trục có ý nghĩa.

Không có metric tốt nhất tuyệt đối. Có thể thử p=1 và p=2 trong GridSearchCV. Với feature có tương quan mạnh, Euclid trên các trục gốc có thể đếm trùng một hướng thông tin; Mahalanobis dùng ma trận hiệp phương sai để điều chỉnh tương quan, nhưng cần ước lượng ổn định và có thể khó dùng khi p lớn so với n.

### 6.3. Weighted kNN có phải luôn tốt hơn?

Distance weighting giúp điểm rất gần đóng góp nhiều hơn, nhưng nếu dữ liệu có nhiễu cục bộ, một điểm gần nhưng sai nhãn có thể chi phối dự đoán. Uniform weighting làm mượt hơn trong một số trường hợp. Hãy xem kết quả trên nhiều fold và phân tích các vùng mà hai cách bỏ phiếu khác nhau.

## 7. Thí nghiệm scikit-learn: cùng feature, cùng split, cùng fold

Ví dụ dưới đây tạo dữ liệu phân loại giả lập để minh họa. Tên cột gợi nhớ một bài toán học tập, nhưng dữ liệu sinh ra không phải log học viên thật và không mang đơn vị nghiệp vụ. Trong dự án thực tế, thay bằng feature snapshot đã được kiểm tra point-in-time.

### 7.1. Tạo feature matrix và chia train/validation/test

```python
import numpy as np
import pandas as pd

from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split

X_array, y = make_classification(
    n_samples=1800,
    n_features=8,
    n_informative=4,
    n_redundant=2,
    n_repeated=0,
    n_classes=2,
    weights=[0.75, 0.25],
    class_sep=0.9,
    random_state=42,
)

feature_names = [
    "sessions_7d",
    "sessions_28d",
    "active_days_28d",
    "recency_days",
    "submission_ratio",
    "course_difficulty",
    "content_minutes",
    "prior_completion_rate",
]
X = pd.DataFrame(X_array, columns=feature_names)

# Giữ test độc lập; phần còn lại chia train/validation.
X_train_valid, X_test, y_train_valid, y_test = train_test_split(
    X, y,
    test_size=0.2,
    stratify=y,
    random_state=42,
)

X_train, X_valid, y_train, y_valid = train_test_split(
    X_train_valid, y_train_valid,
    test_size=0.25,
    stratify=y_train_valid,
    random_state=43,
)
```

Tỷ lệ xấp xỉ train/validation/test là 60/20/20. Cách chia ngẫu nhiên phân tầng phù hợp cho ví dụ dữ liệu độc lập. Với snapshot lặp của cùng học viên, dữ liệu theo thời gian hoặc nhóm, thay bằng group/time split; không để bản ghi cùng entity gây rò rỉ giữa các tập nếu mục tiêu là người học mới.

### 7.2. Xây dựng preprocessing chung

```python
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

preprocessor = Pipeline(steps=[
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
])
```

Trong ví dụ tất cả feature là số. Cả hai model sẽ nhận đầu ra từ cùng imputer và scaler. Vì preprocessing nằm trong Pipeline, GridSearchCV fit các bước này riêng trong từng fold train. Validation/test chỉ được transform bằng tham số học từ train.

### 7.3. Pipeline kNN và Logistic Regression

```python
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import KNeighborsClassifier

knn_pipeline = Pipeline(steps=[
    ("preprocess", preprocessor),
    ("classifier", KNeighborsClassifier(
        n_neighbors=9,
        weights="distance",
        metric="minkowski",
        p=2,
        n_jobs=-1,
    )),
])

logistic_pipeline = Pipeline(steps=[
    ("preprocess", preprocessor),
    ("classifier", LogisticRegression(
        penalty="l2",
        C=1.0,
        solver="lbfgs",
        max_iter=2000,
        random_state=42,
    )),
])
```

Hai pipeline có cùng tên cột đầu vào và cùng bước preprocessing. Sự khác nhau nằm ở estimator cuối: kNN truy vấn láng giềng; Logistic Regression học hệ số.

### 7.4. Dùng cùng fold để tìm siêu tham số

```python
from sklearn.model_selection import GridSearchCV, StratifiedKFold

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)
# Tạo trước danh sách fold để hai cuộc tìm kiếm dùng đúng cùng split.
same_folds = list(cv.split(X_train, y_train))

knn_search = GridSearchCV(
    estimator=knn_pipeline,
    param_grid={
        "classifier__n_neighbors": [3, 5, 9, 15, 25, 41],
        "classifier__weights": ["uniform", "distance"],
        "classifier__p": [1, 2],
    },
    scoring="roc_auc",
    cv=same_folds,
    n_jobs=-1,
    refit=True,
)

logistic_search = GridSearchCV(
    estimator=logistic_pipeline,
    param_grid={
        "classifier__C": [0.01, 0.1, 1.0, 10.0, 100.0],
    },
    scoring="roc_auc",
    cv=same_folds,
    n_jobs=-1,
    refit=True,
)

knn_search.fit(X_train, y_train)
logistic_search.fit(X_train, y_train)

best_knn = knn_search.best_estimator_
best_logistic = logistic_search.best_estimator_

print("kNN best params:", knn_search.best_params_)
print("kNN CV ROC-AUC:", knn_search.best_score_)
print("Logistic best params:", logistic_search.best_params_)
print("Logistic best CV ROC-AUC:", logistic_search.best_score_)
```

Cùng fold giúp giảm một nguồn biến động khi so sánh. Tuy nhiên, hai không gian tìm kiếm có số cấu hình khác nhau; cần ghi rõ ngân sách tìm kiếm và không xem điểm CV đã tối ưu như một ước lượng cuối hoàn toàn không thiên lệch. Test độc lập hoặc nested CV cần thiết khi muốn báo cáo hiệu năng cuối của toàn bộ quy trình lựa chọn.

### 7.5. Đánh giá xác suất và quyết định trên validation

Ta dùng validation để quan sát chất lượng xác suất và chọn ngưỡng nếu có yêu cầu nghiệp vụ. Đoạn code dưới đây chọn threshold có F1 cao nhất trên validation cho từng mô hình; đây chỉ là một quy tắc minh họa, thực tế có thể chọn theo recall tối thiểu, precision tối thiểu hoặc chi phí sai lầm.

```python
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    log_loss,
    precision_score,
    recall_score,
    roc_auc_score,
)

knn_valid_probability = best_knn.predict_proba(X_valid)[:, 1]
logistic_valid_probability = best_logistic.predict_proba(X_valid)[:, 1]

def choose_f1_threshold(y_true, probability):
    thresholds = np.linspace(0.05, 0.95, 91)
    scores = [
        f1_score(
            y_true,
            (probability >= threshold).astype(int),
            zero_division=0,
        )
        for threshold in thresholds
    ]
    return float(thresholds[int(np.argmax(scores))])

knn_threshold = choose_f1_threshold(y_valid, knn_valid_probability)
logistic_threshold = choose_f1_threshold(
    y_valid, logistic_valid_probability
)

def evaluate_predictions(y_true, probability, threshold):
    prediction = (probability >= threshold).astype(int)
    return {
        "log_loss": log_loss(y_true, probability),
        "brier_score": brier_score_loss(y_true, probability),
        "roc_auc": roc_auc_score(y_true, probability),
        "average_precision": average_precision_score(y_true, probability),
        "threshold": threshold,
        "accuracy": accuracy_score(y_true, prediction),
        "precision": precision_score(y_true, prediction, zero_division=0),
        "recall": recall_score(y_true, prediction, zero_division=0),
        "f1": f1_score(y_true, prediction, zero_division=0),
        "confusion_matrix": confusion_matrix(y_true, prediction).tolist(),
    }

validation_results = pd.DataFrame([
    evaluate_predictions(y_valid, knn_valid_probability, knn_threshold),
    evaluate_predictions(
        y_valid, logistic_valid_probability, logistic_threshold
    ),
], index=["kNN", "Logistic Regression"])

print(validation_results)
```

Metric xếp hạng và log loss dùng trực tiếp xác suất; precision, recall, accuracy và F1 dùng threshold. Không nên gộp chúng thành một khái niệm “độ chính xác” duy nhất. kNN trả `predict_proba` dựa trên tỷ lệ hoặc trọng số nhãn láng giềng; xác suất đó không được bảo đảm calibration. Logistic Regression cũng có thể chưa calibrated nếu dữ liệu, regularization hoặc phân phối triển khai không phù hợp.

### 7.6. Đánh giá cuối trên test

Sau khi đã chốt mô hình và ngưỡng bằng train/CV/validation, đánh giá test đúng một lần:

```python
knn_test_probability = best_knn.predict_proba(X_test)[:, 1]
logistic_test_probability = best_logistic.predict_proba(X_test)[:, 1]

test_results = pd.DataFrame([
    evaluate_predictions(y_test, knn_test_probability, knn_threshold),
    evaluate_predictions(
        y_test, logistic_test_probability, logistic_threshold
    ),
], index=["kNN", "Logistic Regression"])

print(test_results)
```

Hai mô hình dùng cùng hàng test và cùng feature columns. Ngưỡng của từng mô hình được chọn riêng trên validation theo cùng quy tắc F1. Không dùng kết quả test để đổi k, C, weights, feature hoặc threshold. Nếu cần refit trên train+validation sau khi chọn tham số, phải có một tập calibration/validation phù hợp khác hoặc xác định lại quy trình đánh giá trước khi mở test.

## 8. Đọc kết quả và phân tích sai số

### 8.1. Không chỉ nhìn accuracy

| Metric | Câu hỏi | Lưu ý khi so sánh |
| --- | --- | --- |
| ROC-AUC | Mô hình xếp hạng lớp dương cao hơn lớp âm tốt đến đâu? | Không đánh giá trực tiếp calibration |
| Average precision | Precision–recall được duy trì ra sao khi thay đổi threshold? | Cần đọc cùng tỷ lệ lớp dương |
| Log loss | Xác suất có phù hợp với nhãn thật không? | Phạt mạnh xác suất tự tin nhưng sai |
| Brier score | Sai số bình phương của xác suất là bao nhiêu? | Kết hợp calibration và discrimination |
| Precision | Trong dự đoán dương, bao nhiêu là đúng? | Phụ thuộc threshold |
| Recall | Mô hình tìm được bao nhiêu mẫu dương? | Phụ thuộc threshold |
| F1 | Cân bằng precision và recall theo trung bình điều hòa | Không phản ánh chi phí mọi loại lỗi |
| Latency | Một dự đoán mất bao lâu? | Đo ở tải và môi trường triển khai phù hợp |

Nếu lớp dương hiếm, accuracy có thể cao ngay cả khi mô hình bỏ sót hầu hết lớp dương. Nên báo average precision, recall/precision theo ngưỡng và confusion matrix. Nếu dùng xác suất để xếp hạng can thiệp, log loss và calibration cũng quan trọng.

### 8.2. Phân tích trường hợp kNN và Logistic Regression bất đồng

Với từng quan sát, so sánh:

- Xác suất kNN và Logistic Regression.
- Nhãn thật.
- Khoảng cách tới láng giềng thứ nhất/k.
- Tỷ lệ nhãn dương trong vùng láng giềng.
- Đóng góp của feature hoặc hệ số Logistic Regression.
- Nhóm entity, cohort hoặc thời gian.

Một số tình huống thường gặp:

1. **Vùng cục bộ có cấu trúc phi tuyến:** kNN dự đoán tốt hơn vì nhóm lân cận có ranh giới cong mà Logistic Regression tuyến tính không mô tả được.
2. **Dữ liệu thưa hoặc nhiều chiều:** láng giềng gần nhất cũng có thể rất xa; kNN dự đoán thiếu tin cậy, còn mô hình tham số có thể ổn định hơn nhờ giả định toàn cục.
3. **Outlier hoặc nhiễu nhãn:** kNN với k nhỏ và uniform weighting có thể bị một vài điểm gần chi phối.
4. **Nhóm mới hoặc vùng chưa có ví dụ:** kNN không có láng giềng đại diện; Logistic Regression vẫn tạo được điểm số từ hệ số đã học, dù có thể ngoại suy sai.
5. **Feature dư thừa:** khoảng cách bị nhiễu bởi các chiều không hữu ích; Logistic Regression có regularization có thể giảm hệ số của một số chiều.
6. **Mối quan hệ gần tuyến tính:** Logistic Regression có thể đạt hiệu năng tốt với inference nhanh và ít bộ nhớ hơn.

### 8.3. Kiểm tra hiệu năng theo nhóm

Một metric tổng thể có thể che giấu việc mô hình hoạt động kém ở một số nhóm:

- Học viên mới và học viên lâu năm.
- Nhóm có lịch sử hoạt động dài và ngắn.
- Các loại khóa học hoặc cấp độ nội dung.
- Nhóm gói học.
- Thời gian trong năm hoặc cohort.

kNN đặc biệt dễ gặp vấn đề cold-start vì người học mới chưa có các điểm lân cận đại diện. Có thể dùng baseline khác cho nhóm thiếu lịch sử hoặc bổ sung feature bối cảnh hợp lệ; khi làm vậy, hãy đánh giá riêng và ghi rõ đó là hệ thống kết hợp.

## 9. Chi phí huấn luyện, lưu trữ và phục vụ

### 9.1. Độ phức tạp trực quan

Gọi n là số hàng train, p là số feature và q là số truy vấn cần dự đoán.

| Thành phần | kNN brute-force | Logistic Regression |
| --- | --- | --- |
| Giai đoạn fit | Thấp: chủ yếu lưu dữ liệu, ngoài chi phí preprocessing/index | Tối ưu hệ số; phụ thuộc n, p, solver và số vòng lặp |
| Bộ nhớ mô hình | Xấp xỉ \(O(np)\) để lưu dữ liệu train | Xấp xỉ \(O(p)\) cho phân loại nhị phân |
| Một truy vấn | Tính khoảng cách tới n điểm, khoảng \(O(np)\), rồi chọn k | Tích vô hướng, khoảng \(O(p)\) |
| q truy vấn | Có thể xấp xỉ \(O(qnp)\) với brute-force | Xấp xỉ \(O(qp)\) |
| Cập nhật dữ liệu | Thêm/bỏ điểm có thể không cần fit lại theo nghĩa tối ưu hệ số | Thường cần fit lại để cập nhật hệ số |
| Điểm nghẽn | Latency, memory, tìm láng giềng và truyền dữ liệu | Huấn luyện/tối ưu, nhưng inference thường gọn |

Đây là độ phức tạp trực quan cho brute-force và mô hình tuyến tính; cấu trúc tìm kiếm như KD-tree/Ball-tree có thể giảm chi phí trên dữ liệu phù hợp, nhưng hiệu quả suy giảm khi số chiều tăng hoặc dữ liệu có hình học khó phân tách. Triển khai thực tế còn phụ thuộc batching, phần cứng, chỉ mục, cache và kích thước artifact.

### 9.2. Lazy learning không có nghĩa là miễn phí

kNN fit nhanh vì ít tối ưu tham số, nhưng chi phí chuyển sang lúc dự đoán. Nếu có hàng triệu điểm train và mỗi request cần tính khoảng cách tới tất cả, inference có thể quá chậm. Hơn nữa, hệ thống cần lưu dữ liệu train hoặc index, kiểm soát truy cập và xử lý xóa dữ liệu khi một entity yêu cầu xóa.

Logistic Regression tốn công tối ưu trong train, nhưng sau đó model nhỏ, dễ phân phối và dự đoán nhanh. Đây là một lý do mô hình tham số thường hấp dẫn với API có throughput cao hoặc latency nghiêm ngặt.

### 9.3. Khi nào dùng chỉ mục tìm kiếm?

Nếu dữ liệu lớn, có thể cân nhắc:

- KD-tree hoặc Ball-tree trong các không gian có cấu trúc phù hợp.
- Approximate nearest neighbor (ANN) để giảm thời gian tìm kiếm bằng đánh đổi recall của láng giềng.
- Vector index chuyên dụng khi feature là embedding nhiều chiều.
- Batch query để tận dụng tính toán vector hóa.

Khi dùng ANN, kết quả không còn là k láng giềng chính xác tuyệt đối. Cần đánh giá cả recall@k của truy vấn láng giềng lẫn metric dự đoán cuối; tốc độ nhanh hơn không tự động đồng nghĩa mô hình tốt hơn.

## 10. Giới hạn của kNN trong không gian nhiều chiều

### 10.1. Curse of dimensionality

Khi số chiều tăng, không gian trở nên thưa. Khoảng cách tới điểm gần nhất và điểm xa nhất có thể trở nên tương đối giống nhau; khái niệm “gần” mất sức phân biệt. Để có đủ điểm trong vùng lân cận, cần số mẫu tăng rất nhanh theo chiều.

Hệ quả:

- kNN cần nhiều dữ liệu hơn khi p tăng.
- Khoảng cách bị chi phối bởi feature nhiễu hoặc feature có phân phối rộng.
- Lựa chọn metric và scaling trở nên quan trọng.
- Tìm láng giềng chính xác khó hơn.
- Mô hình dễ suy giảm trên các vùng dữ liệu thưa hoặc chưa được quan sát.

### 10.2. Feature selection và dimensionality reduction

Có thể giảm chiều bằng:

- Chọn feature theo kiến thức nghiệp vụ và validation.
- L1/embedded selection trong pipeline.
- PCA hoặc một phép chiếu phù hợp.
- Gộp các feature tương quan hoặc giảm bớt biến thể gần trùng.
- Học embedding nếu dữ liệu và mục tiêu cho phép.

Tuy nhiên, PCA tối đa hóa phương sai chứ không trực tiếp tối đa hóa khả năng phân biệt nhãn. Một thành phần có phương sai thấp vẫn có thể chứa tín hiệu dự đoán. Mọi bước selection/reduction cần fit trong train/fold train và đánh giá trên validation.

### 10.3. Mật độ dữ liệu không đồng đều

kNN dùng cùng k nhưng vùng lân cận có thể có bán kính rất khác nhau. Ở vùng dày, k láng giềng rất gần; ở vùng thưa, k láng giềng có thể cách rất xa. Có thể xem xét distance weighting, radius-based methods hoặc đánh giá độ tin cậy theo khoảng cách đến láng giềng thứ k.

Nếu một điểm mới có láng giềng thứ k ở khoảng cách rất lớn, xác suất từ kNN có thể không đáng tin dù tỷ lệ phiếu là 0,9. Nên theo dõi cả khoảng cách và chất lượng dự đoán, thay vì chỉ đọc tỷ lệ lớp.

## 11. Xác suất và calibration: hai mô hình không giống nhau

Logistic Regression trả xác suất qua sigmoid của điểm tuyến tính. kNN trả tỷ lệ nhãn hoặc tỷ lệ có trọng số trong vùng láng giềng. Cả hai đều có thể gọi `predict_proba`, nhưng điều đó không có nghĩa xác suất được calibration ngang nhau.

Một mô hình calibrated có tính chất gần đúng: trong các dự đoán ở mức 0,8, khoảng 80% quan sát thực sự thuộc lớp dương. Có thể kiểm tra bằng reliability diagram, Brier score, log loss và calibration theo từng nhóm/thời gian.

Nếu cần calibration, dùng dữ liệu calibration tách biệt hoặc phương pháp cross-validation phù hợp. Không fit bộ hiệu chỉnh trên test cuối. Nếu kNN dùng `weights="distance"`, các tỷ lệ có trọng số cũng cần được đánh giá calibration thực nghiệm.

## 12. Lựa chọn mô hình theo bối cảnh

| Bối cảnh | Mô hình đáng thử trước | Lý do |
| --- | --- | --- |
| Quan hệ gần tuyến tính, feature có ý nghĩa rõ | Logistic Regression | Gọn, nhanh, có hệ số để phân tích |
| Ranh giới cục bộ phức tạp, dữ liệu có mật độ đủ cao | kNN | Có thể khai thác cấu trúc láng giềng mà không chỉ định dạng hàm toàn cục |
| Train nhỏ, inference ít, cần baseline nhanh | kNN | Ít bước tối ưu mô hình |
| Train rất lớn, inference có SLA thấp | Logistic Regression | Model nhỏ và chi phí dự đoán thường thấp |
| Nhiều chiều, feature nhiễu | Logistic Regression regularized là baseline tốt | Không phụ thuộc trực tiếp vào tìm láng giềng trong toàn bộ không gian |
| Có nhiều ví dụ tương tự và giải thích bằng case gần nhất hữu ích | kNN | Có thể đưa ra các ví dụ tham chiếu gần |
| Cần hệ số/odds ratio để trao đổi | Logistic Regression | Có hệ số toàn cục, dù phải diễn giải đúng giới hạn |
| Dữ liệu hỗn hợp category/số với metric chưa rõ | Thử cả hai sau khi định nghĩa distance hợp lý | kNN nhạy với cách mã hóa category |

Đây là gợi ý để thiết kế thí nghiệm, không phải quy tắc tuyệt đối. Một Logistic Regression tuyến tính yếu có thể thua kNN nếu dữ liệu có cấu trúc phi tuyến; một kNN có thể thua mạnh nếu không gian nhiều chiều và thưa.

### 12.1. Kết hợp mô hình khi có lý do

Nếu kNN tốt ở nhóm học viên có nhiều lịch sử còn Logistic Regression ổn định hơn ở nhóm mới, có thể nghiên cứu một hệ thống kết hợp hoặc routing theo điều kiện đủ dữ liệu. Nhưng quy tắc kết hợp cần được huấn luyện/đánh giá như một mô hình riêng, tránh chọn mô hình cho từng hàng dựa trên kết quả test.

Một lựa chọn khác là dùng Logistic Regression làm baseline toàn cục và kNN như một nguồn dự đoán cục bộ hoặc công cụ truy xuất ví dụ tương tự cho phân tích. Khi đó cần phân biệt rõ vai trò dự đoán và vai trò giải thích/truy xuất.

## 13. Những lỗi thường gặp khi so sánh

| Lỗi | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Không scale trước kNN | Feature thang lớn chi phối khoảng cách | Fit scaler trên train trong pipeline |
| Hai mô hình dùng split khác nhau | Khác biệt metric có thể do tập đánh giá | Dùng cùng hàng và cùng fold |
| Feature selection trước khi chia tập | Validation/test ảnh hưởng danh sách feature | Đặt selector trong pipeline/CV |
| Chọn k bằng test | Overfit tập test | Tìm k bằng CV/validation |
| Dùng accuracy duy nhất | Che giấu lớp hiếm và xác suất kém | Báo thêm AP, ROC-AUC, log loss và metric theo threshold |
| Cho rằng predict_proba đồng nghĩa calibrated | Tỷ lệ láng giềng không đảm bảo xác suất đúng | Kiểm tra reliability và Brier/log loss |
| Để snapshot cùng entity ở cả train/test | kNN có thể tìm thấy bản ghi gần như trùng | Split theo group hoặc thời gian đúng mục tiêu |
| Chỉ so sánh thời gian fit | kNN fit nhanh nhưng inference/memory có thể lớn | Đo cả fit, latency, throughput và memory |
| Dùng one-hot category mà không xét metric | Khoảng cách category có thể thiếu ý nghĩa | Định nghĩa distance/weight theo nghiệp vụ |
| Chọn model theo một seed duy nhất | Kết quả có thể biến động do split | Lặp CV hoặc đánh giá nhiều giai đoạn |
| Dùng ANN nhưng không đo recall@k | Láng giềng xấp xỉ có thể làm đổi dự đoán | Đo chất lượng truy xuất và chất lượng phân loại |

## 14. Bài tập thực hành

### Bài 1 — Dự đoán bằng kNN

Một điểm mới có ba láng giềng gần nhất với khoảng cách và nhãn:

| Láng giềng | Khoảng cách | Nhãn |
| --- | ---: | ---: |
| A | 0,2 | 1 |
| B | 0,4 | 0 |
| C | 0,8 | 1 |

**Yêu cầu:**

1. Với k=3 và uniform weighting, xác suất lớp 1 theo tỷ lệ láng giềng là bao nhiêu?
2. Nếu dùng trọng số nghịch đảo khoảng cách \(w_i=1/d_i\), xác suất lớp 1 xấp xỉ bao nhiêu?
3. Vì sao kết quả có thể thay đổi khi chọn k=5?

### Bài 2 — k và bias–variance

Một nhóm thử k=1, k=5 và k=50. Kết quả train score giảm khi k tăng, còn validation score tăng từ k=1 lên k=5 rồi giảm ở k=50.

**Yêu cầu:** Giải thích hiện tượng và chọn k nào trong ba giá trị nếu metric validation là tiêu chí chính. Cần kiểm tra thêm gì trước khi kết luận?

### Bài 3 — So sánh mô hình công bằng

Một nhóm dùng kNN với 20 feature đã scale, còn Logistic Regression dùng 8 feature chưa scale. kNN có ROC-AUC cao hơn.

**Yêu cầu:** Nêu vì sao chưa thể kết luận kNN tốt hơn. Thiết kế lại phép so sánh để cô lập ảnh hưởng của thuật toán.

### Bài 4 — Dữ liệu nhiều chiều

Một bài toán có 500 feature số, chỉ khoảng 15 feature mang tín hiệu. kNN có hiệu năng thấp dù tăng số mẫu train.

**Yêu cầu:** Giải thích curse of dimensionality và đề xuất hai cách cải thiện. Các bước đó cần đặt ở đâu trong cross-validation?

### Bài 5 — Chọn mô hình theo vận hành

Một hệ thống có 5 triệu snapshot lịch sử, dự kiến nhận 2.000 request dự đoán mỗi giây, yêu cầu p95 dưới 20 ms. Logistic Regression có ROC-AUC thấp hơn kNN 0,01 trên test.

**Yêu cầu:** Cần đo thêm những gì trước khi quyết định? Nêu một số phương án để giảm chi phí kNN và các đánh đổi.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1:**

1. Hai trong ba nhãn là 1, nên xác suất uniform là \(2/3\approx0.667\).
2. Trọng số lần lượt là 5, 2,5 và 1,25. Tổng trọng số lớp 1 là \(5+1,25=6,25\); tổng là 8,75. Xác suất có trọng số là \(6,25/8,75\approx0,714\).
3. Thêm hai láng giềng có thể đổi tỷ lệ lớp hoặc tổng trọng số; kết quả phụ thuộc vị trí và nhãn của các điểm mới.

**Bài 2:** k=1 có thể quá nhạy với nhiễu và overfit; k=50 làm vùng lân cận quá rộng, tăng bias và làm phẳng cấu trúc cục bộ. k=5 có validation score tốt nhất trong ba giá trị nên là ứng viên theo tiêu chí đã nêu. Cần kiểm tra biến động qua fold/seed, metric khác, class imbalance và chi phí inference.

**Bài 3:** Hai mô hình không nhận cùng thông tin và preprocessing; chênh lệch có thể đến từ số feature, scaling hoặc split. Hãy cố định cùng hàng, cùng feature columns, cùng nhãn và split; đặt imputation/scaling/encoding trong pipeline fit trên train; dùng cùng CV folds và metric; chọn siêu tham số bằng CV rồi đánh giá trên cùng test độc lập.

**Bài 4:** Khi p lớn, khoảng cách giữa các điểm trở nên ít phân biệt và feature nhiễu tích lũy trong metric. Có thể chọn feature theo kiến thức/validation, dùng regularization hoặc dimensionality reduction như PCA; có thể cân nhắc metric learning nếu có dữ liệu. Mọi bước học từ dữ liệu phải nằm trong pipeline/CV để fit riêng trên fold train.

**Bài 5:** Cần đo p50/p95/p99 latency dưới tải, throughput, memory/index size, cập nhật dữ liệu, recall@k nếu dùng ANN, metric và calibration theo nhóm, chi phí vận hành và yêu cầu quyền riêng tư/lưu trữ. Có thể dùng KD-tree/Ball-tree nếu hình học phù hợp, ANN, giảm chiều, feature selection, caching hoặc giới hạn candidate theo nghiệp vụ. ANN giảm latency nhưng có thể bỏ sót láng giềng thật; giảm chiều có thể mất tín hiệu; caching có thể trả feature/neighbor stale; mọi phương án cần đo lại chất lượng và parity.

</details>

## 15. Bảng kiểm trước khi kết luận mô hình nào tốt hơn

- [ ] Cùng một đơn vị quan sát và định nghĩa nhãn.
- [ ] Cùng feature columns, công thức, đơn vị và thời điểm khả dụng.
- [ ] Cùng train/validation/test; split phản ánh đúng entity/time của triển khai.
- [ ] Imputation, encoding và scaling nằm trong pipeline, fit trên train/fold train.
- [ ] kNN đã được thử nhiều k, weights và metric khoảng cách hợp lý.
- [ ] Logistic Regression đã được regularize và chọn C bằng CV.
- [ ] Hai mô hình dùng cùng fold và metric chính khi tìm siêu tham số.
- [ ] Test không được dùng để chọn feature, k, C hoặc threshold.
- [ ] Đã báo ROC-AUC, average precision, log loss và metric theo threshold phù hợp.
- [ ] Đã kiểm tra calibration nếu xác suất được dùng cho quyết định.
- [ ] Đã phân tích sai số theo nhóm, thời gian và vùng dữ liệu thưa.
- [ ] Đã đo fit time, inference latency, throughput và memory.
- [ ] Với ANN, đã đo recall@k và ảnh hưởng đến metric dự đoán.
- [ ] Đã xem xét feature dư thừa, chiều cao và độ ổn định qua nhiều fold.
- [ ] Kết luận nêu rõ trade-off giữa chất lượng dự đoán, chi phí và khả năng giải thích.

**Ghi nhớ:** kNN dự đoán bằng cấu trúc láng giềng trong dữ liệu đã quan sát; Logistic Regression học một quy tắc toàn cục qua hệ số. So sánh đúng phải giữ cùng feature matrix, split, preprocessing và metric, đồng thời chọn siêu tham số chỉ trên train/validation. kNN có thể nắm bắt cấu trúc cục bộ nhưng cần khoảng cách có ý nghĩa và chi phí phục vụ tăng theo dữ liệu; mô hình tham số thường gọn và nhanh hơn khi inference nhưng phụ thuộc dạng hàm đã giả định. Hãy chọn theo bằng chứng ngoài mẫu và yêu cầu vận hành thực tế.

