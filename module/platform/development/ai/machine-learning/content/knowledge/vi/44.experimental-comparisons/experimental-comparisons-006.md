# Đánh giá tác động của scaling, lựa chọn đặc trưng và giảm chiều

## 1. Vì sao cần so sánh các bước biến đổi dữ liệu?

Trong một quy trình học máy, chất lượng dự đoán không chỉ phụ thuộc vào thuật toán. Cách chuẩn hóa thang đo, chọn tập đặc trưng và giảm số chiều có thể làm thay đổi đáng kể quá trình học, thời gian tính toán, khả năng khái quát hóa và mức độ giải thích được mô hình.

Ví dụ, một mô hình Logistic Regression có thể học kém nếu một đặc trưng có giá trị hàng triệu trong khi đặc trưng khác chỉ nằm trong khoảng 0 đến 1. Scaling có thể giúp quá trình tối ưu ổn định hơn. Feature selection có thể loại bỏ biến nhiễu hoặc dư thừa. PCA có thể nén nhiều đặc trưng tương quan thành ít thành phần hơn. Tuy nhiên, mỗi bước cũng có thể làm mất thông tin hữu ích hoặc tăng độ phức tạp của pipeline.

**Đánh giá tác động của scaling, lựa chọn đặc trưng và giảm chiều** là thiết kế thí nghiệm có kiểm soát để đo xem từng kỹ thuật và tổ hợp kỹ thuật ảnh hưởng thế nào tới chất lượng dự đoán, độ ổn định, chi phí tính toán và khả năng diễn giải.

Trong mô-đun **AI_MACHINE_LEARNING**, mục tiêu là lựa chọn tiền xử lý và biểu diễn dữ liệu dựa trên bằng chứng thực nghiệm, thay vì áp dụng một kỹ thuật theo thói quen. Người học cần biết so sánh trên cùng cách chia dữ liệu, đặt các bước học tham số bên trong cross-validation và kiểm tra tác động trên nhiều mô hình.

Sau bài học, bạn có thể:

- Giải thích scaling, feature selection và dimensionality reduction khác nhau như thế nào.
- Dự đoán loại mô hình nào nhạy với thang đo và vì sao.
- Thiết kế baseline và các thí nghiệm ablation để cô lập tác động của từng bước.
- So sánh các cấu hình trên cùng fold và metric.
- Tránh leakage khi fit scaler, selector hoặc PCA.
- Đánh giá cả hiệu năng, thời gian, độ ổn định, số đặc trưng và khả năng giải thích.
- Phân tích tương tác giữa kỹ thuật biến đổi và thuật toán học.
- Diễn giải kết quả khi điểm số tăng, giảm hoặc gần như không đổi.
- Đưa ra lựa chọn dựa trên mục tiêu triển khai và độ bất định của kết quả.

## 2. Ba nhóm kỹ thuật cần phân biệt

| Kỹ thuật | Thao tác | Đầu ra | Mục tiêu thường gặp |
| --- | --- | --- | --- |
| Scaling | Thay đổi thang đo của từng đặc trưng | Vẫn giữ các cột ban đầu, nhưng giá trị được biến đổi | Giúp thuật toán tối ưu và khoảng cách hoạt động phù hợp |
| Feature selection | Chọn một tập con đặc trưng gốc | Ít cột hơn, tên và ý nghĩa cột được giữ | Loại biến dư thừa, nhiễu hoặc ít hữu ích |
| Dimensionality reduction | Biến đổi đặc trưng thành không gian thấp chiều | Các thành phần mới là tổ hợp của đặc trưng gốc | Nén thông tin, giảm chi phí hoặc xử lý tương quan |

Ba nhóm này có thể kết hợp, nhưng không thay thế lẫn nhau. Scaling không giảm số chiều. Feature selection giữ lại các cột gốc. PCA tạo thành phần mới và thường làm mất diễn giải trực tiếp theo từng cột ban đầu.

### 2.1. Scaling

Scaling thay đổi đơn vị hoặc độ phân tán của đặc trưng. Một số phương pháp phổ biến:

- Standardization: trừ trung bình và chia độ lệch chuẩn.
- Min-max scaling: ánh xạ giá trị về một khoảng đã định, thường là `[0, 1]`.
- Robust scaling: dùng median và IQR để giảm ảnh hưởng của ngoại lệ.
- Normalization theo mẫu: chuẩn hóa vector của từng quan sát, thường dùng trong một số bài toán văn bản hoặc vector.

Scaling thường quan trọng với thuật toán dựa trên khoảng cách, tích vô hướng hoặc tối ưu gradient. Với mô hình cây, scaling đơn điệu thường ít ảnh hưởng hơn vì thứ tự giá trị được giữ nguyên, nhưng vẫn cần đo trên pipeline thực tế.

### 2.2. Feature selection

Feature selection chọn các đặc trưng gốc có ích cho nhiệm vụ. Một số nhóm phương pháp:

- Filter: đánh giá đặc trưng bằng thống kê hoặc tiêu chí độc lập với mô hình, ví dụ correlation, chi-square hoặc ANOVA F-test.
- Wrapper: đánh giá tập đặc trưng bằng cách huấn luyện mô hình, ví dụ recursive feature elimination.
- Embedded: lựa chọn xảy ra trong quá trình học, ví dụ L1 regularization hoặc feature selection trong một số mô hình cây.

Feature selection có thể làm mô hình đơn giản hơn, giảm chi phí thu thập và tăng khả năng giải thích. Tuy nhiên, selector có thể không ổn định khi các đặc trưng tương quan hoặc dữ liệu ít.

### 2.3. Dimensionality reduction

Dimensionality reduction biến đổi dữ liệu từ không gian nhiều chiều sang không gian ít chiều hơn. PCA là phương pháp tuyến tính phổ biến, tìm các hướng có phương sai lớn trong dữ liệu.

Giảm chiều có thể giảm nhiễu và chi phí, nhưng phương sai lớn không đồng nghĩa với thông tin dự đoán lớn. PCA không sử dụng nhãn trong bước fit; thành phần giữ nhiều phương sai nhất chưa chắc là thành phần hữu ích nhất cho mục tiêu phân loại hoặc hồi quy.

## 3. Scaling tác động đến thuật toán như thế nào?

### 3.1. Thuật toán dựa trên khoảng cách

K-Nearest Neighbors, K-Means và nhiều phương pháp phân cụm dùng khoảng cách. Nếu một đặc trưng có thang đo lớn, nó có thể chi phối khoảng cách.

Giả sử hai mẫu có hai đặc trưng:

\[
x=(\text{thu nhập},\text{tỷ lệ nợ}),\qquad
z=(\text{thu nhập},\text{tỷ lệ nợ}).
\]

Thu nhập có thể chênh hàng triệu đồng, trong khi tỷ lệ nợ chỉ chênh vài phần mười. Khoảng cách Euclid chưa chuẩn hóa có thể gần như chỉ phản ánh thu nhập. Scaling giúp mỗi chiều đóng góp theo một thang đo có thể so sánh hơn.

Tuy nhiên, chuẩn hóa không tự xác định mức độ quan trọng nghiệp vụ của từng đặc trưng. Nếu một biến thật sự cần trọng số lớn hơn, cần thiết kế metric hoặc trọng số có căn cứ.

### 3.2. Thuật toán dựa trên gradient và regularization

Với Logistic Regression, Linear Regression có regularization, SVM hoặc mạng nơ-ron, thang đo khác nhau có thể làm quá trình tối ưu khó điều chỉnh. Gradient theo từng hệ số có thể khác nhau đáng kể, khiến solver hội tụ chậm hoặc regularization phạt các hệ số không đồng đều theo ý nghĩa mong muốn.

Scaling thường giúp:

- Cải thiện điều kiện số của bài toán tối ưu.
- Làm tốc độ học và regularization dễ kiểm soát hơn.
- Giúp so sánh độ lớn hệ số có ý nghĩa hơn khi các cột được chuẩn hóa tương đương.

Không phải mọi mô hình tuyến tính đều bắt buộc phải scale, nhưng cần kiểm tra hội tụ, cảnh báo solver và độ nhạy theo đơn vị.

### 3.3. Mô hình cây và mô hình dựa trên ngưỡng

Decision Tree, Random Forest và Gradient Boosting dạng cây thường chia dữ liệu bằng ngưỡng trên từng đặc trưng. Một phép biến đổi đơn điệu như standardization hoặc min-max thường giữ thứ tự quan sát, vì vậy các điểm chia có thể tương đương về mặt lý tưởng.

Điều này giải thích vì sao scaling thường ít cải thiện các mô hình cây. Tuy nhiên, không nên kết luận mọi triển khai đều bất biến: độ chính xác số, giá trị trùng, xử lý missing, thuật toán histogram và cách triển khai cụ thể có thể tạo khác biệt.

### 3.4. Bảng tham khảo

| Thuật toán | Mức nhạy với scaling thường gặp | Lý do |
| --- | --- | --- |
| KNN | Cao | Khoảng cách trực tiếp phụ thuộc thang đo |
| K-Means | Cao | Hàm mục tiêu dựa trên khoảng cách tới centroid |
| SVM với RBF kernel | Cao | Kernel phụ thuộc khoảng cách giữa các mẫu |
| Logistic Regression | Thường cao khi có regularization | Điều kiện tối ưu và mức phạt hệ số phụ thuộc thang đo |
| Linear Regression có regularization | Thường cao | Regularization tác động tới hệ số theo đơn vị |
| Neural Network | Thường cao | Gradient và quá trình tối ưu nhạy với thang đo đầu vào |
| Naive Bayes | Tùy biến thể | Phân phối giả định và cách ước lượng tham số quyết định ảnh hưởng |
| Decision Tree | Thường thấp | Chia theo thứ tự và ngưỡng từng cột |
| Random Forest | Thường thấp | Tập hợp các cây chia theo ngưỡng |
| Gradient Boosting dạng cây | Thường thấp | Tương tự mô hình cây, nhưng phụ thuộc triển khai |

Đây là hướng dẫn ban đầu, không thay thế thí nghiệm trên dữ liệu và phiên bản thư viện thực tế.

## 4. So sánh các phương pháp scaling

### 4.1. StandardScaler

Với đặc trưng \(x_j\):

\[
z_j=\frac{x_j-\mu_j}{\sigma_j},
\]

trong đó \(\mu_j\) và \(\sigma_j\) được ước lượng từ tập train của fold. Sau biến đổi, đặc trưng thường có trung bình gần 0 và độ lệch chuẩn gần 1 trên tập dùng để fit.

StandardScaler phù hợp khi dữ liệu số không có quá nhiều ngoại lệ cực đoan và thuật toán hoạt động tốt với các chiều có thang đo tương đương.

### 4.2. MinMaxScaler

\[
x'_j=\frac{x_j-x_{j,min}}{x_{j,max}-x_{j,min}}.
\]

Có thể ánh xạ về `[0, 1]` hoặc khoảng khác. MinMaxScaler nhạy với ngoại lệ: một giá trị cực lớn có thể nén phần lớn dữ liệu vào khoảng rất hẹp. Giá trị inference ngoài min/max train có thể nằm ngoài khoảng đã chọn, trừ khi bật clipping; clipping lại có thể làm mất thông tin về mức độ vượt ngưỡng.

### 4.3. RobustScaler

\[
x'_j=\frac{x_j-\operatorname{median}(x_j)}{Q_{0.75}(x_j)-Q_{0.25}(x_j)}.
\]

RobustScaler dùng median và IQR, ít bị ảnh hưởng bởi một số ngoại lệ cực đoan hơn StandardScaler. Tuy vậy, nó không loại bỏ ngoại lệ và không sửa dữ liệu sai đơn vị.

### 4.4. Chọn scaler bằng thí nghiệm

Không nên mặc định StandardScaler luôn tốt nhất. Có thể so sánh:

- Không scaling.
- StandardScaler.
- MinMaxScaler.
- RobustScaler.

Giữ nguyên mô hình, split, metric và các bước khác trong từng phép so sánh để cô lập tác động của scaler. Nếu dữ liệu có nhiều loại đặc trưng, có thể dùng transformer riêng cho từng nhóm cột.

## 5. Feature selection: lợi ích và rủi ro

### 5.1. Vì sao chọn đặc trưng?

- Loại bỏ biến không liên quan hoặc chứa nhiễu.
- Giảm số phép đo cần thu thập khi triển khai.
- Giảm bộ nhớ, độ trễ và chi phí xử lý.
- Giảm nguy cơ overfitting khi dữ liệu ít so với số chiều.
- Làm mô hình dễ giải thích hơn nếu giữ lại các biến có ý nghĩa.

### 5.2. Khi nào selection có thể làm giảm hiệu năng?

- Một đặc trưng có tín hiệu yếu riêng lẻ nhưng hữu ích khi kết hợp với đặc trưng khác.
- Filter method bỏ qua tương tác phi tuyến.
- Các đặc trưng tương quan khiến selector chọn một biến thay vì nhóm biến có ý nghĩa.
- Tập train nhỏ khiến thứ hạng feature không ổn định.
- Selector được fit trên toàn bộ dữ liệu trước cross-validation, gây leakage.
- Số lượng đặc trưng được chọn bị tối ưu quá mức trên validation.

### 5.3. Filter, wrapper và embedded

| Nhóm | Ví dụ | Ưu điểm | Hạn chế |
| --- | --- | --- | --- |
| Filter | VarianceThreshold, chi-square, ANOVA F-test, mutual information | Nhanh, tách khỏi estimator | Có thể bỏ qua tương tác và phụ thuộc mô hình |
| Wrapper | RFE, sequential feature selection | Đánh giá tập biến qua estimator cụ thể | Tốn thời gian, dễ overfit nếu đánh giá không đúng |
| Embedded | L1 Logistic Regression, feature importance trong mô hình cây | Lựa chọn gắn với quá trình học | Kết quả phụ thuộc mô hình và regularization |

### 5.4. Số đặc trưng được chọn

Không nên chọn `k` chỉ vì một giá trị cho điểm validation cao nhất. Hãy khảo sát một dải giá trị hợp lý, ví dụ `k` nhỏ, trung bình và lớn; so sánh hiệu năng, độ ổn định và chi phí. Nếu nhiều giá trị `k` có kết quả gần nhau, ưu tiên cấu hình đơn giản hơn khi có lý do vận hành phù hợp.

## 6. Dimensionality reduction với PCA

### 6.1. Ý tưởng PCA

PCA tìm các hướng trực giao trong không gian đặc trưng sao cho thành phần thứ nhất giải thích phương sai lớn nhất, thành phần tiếp theo giải thích phương sai lớn nhất còn lại dưới điều kiện trực giao.

Sau khi chuẩn hóa dữ liệu (khi các đặc trưng có đơn vị khác nhau), PCA có thể phân rã ma trận dữ liệu thành các thành phần chính. Nếu giữ \(k\) thành phần, dữ liệu được ánh xạ từ \(p\) chiều xuống \(k\) chiều, với \(k<p\).

### 6.2. Explained variance ratio

Với thành phần chính thứ \(j\), explained variance ratio cho biết tỷ lệ phương sai mà thành phần đó giải thích. Tổng của \(k\) thành phần đầu là:

\[
EVR_k=\sum_{j=1}^{k}r_j,
\]

trong đó \(r_j\) là explained variance ratio của thành phần thứ \(j\).

Giữ 95% phương sai không có nghĩa giữ 95% thông tin dự đoán. Một hướng có phương sai nhỏ vẫn có thể mang tín hiệu phân loại quan trọng. Do đó cần đánh giá metric downstream, không chỉ explained variance.

### 6.3. Vì sao scale trước PCA?

PCA dựa trên phương sai và hiệp phương sai. Nếu một cột đo bằng nghìn trong khi cột khác đo bằng phần trăm, cột có đơn vị lớn có thể chi phối các thành phần chính. Standardization thường được dùng trước PCA khi các đặc trưng có đơn vị và độ lớn khác nhau.

Không phải lúc nào cũng cần standardize: nếu độ lớn tuyệt đối là ý nghĩa của dữ liệu và các biến có cùng đơn vị, covariance PCA có thể phù hợp hơn. Quyết định phải dựa trên ý nghĩa đặc trưng và thí nghiệm.

### 6.4. Khả năng diễn giải

Mỗi principal component là tổ hợp tuyến tính của các đặc trưng gốc. Ví dụ:

\[
PC_1=0.52x_1-0.31x_2+0.74x_3+\cdots
\]

Điều này có thể làm giảm khả năng giải thích trực tiếp. Nếu yêu cầu nghiệp vụ cần nêu rõ biến nào dẫn đến dự đoán, feature selection có thể dễ giải thích hơn PCA, dù vẫn cần thận trọng với cách diễn giải hệ số.

## 7. Thiết kế thí nghiệm công bằng

So sánh chỉ có ý nghĩa khi các cấu hình được đánh giá trong điều kiện tương đương. Nếu thay scaler, model, feature set và threshold cùng lúc, không thể biết yếu tố nào tạo ra khác biệt.

### 7.1. Xác định câu hỏi trước khi chạy

Ví dụ các câu hỏi riêng:

- Scaling có cải thiện Logistic Regression trên cùng split không?
- Scaling có tác động khác nhau giữa Logistic Regression và Random Forest không?
- Chọn 10, 20 hay 40 đặc trưng ảnh hưởng thế nào?
- PCA giữ 90%, 95% hoặc 99% phương sai có cải thiện chi phí mà không giảm metric quá mức không?
- Scaling kết hợp feature selection có tương tác với estimator không?

Mỗi câu hỏi cần xác định metric chính, guardrail, số lần lặp và tiêu chí lựa chọn trước khi xem kết quả.

### 7.2. Baseline

Baseline là cấu hình tham chiếu để đo tác động của các thay đổi. Ví dụ:

- Toàn bộ đặc trưng gốc.
- Không scaling nếu estimator có thể xử lý dữ liệu gốc.
- Không feature selection.
- Không dimensionality reduction.
- Một estimator và bộ siêu tham số được xác định trước.

Với thuật toán nhạy scaling, baseline không scale vẫn có thể là cấu hình đối chứng hữu ích, nhưng cần kiểm tra hội tụ và không diễn giải một lỗi tối ưu hóa là bằng chứng kỹ thuật scaling làm mô hình kém hơn về bản chất.

### 7.3. Ablation study

Ablation là thay đổi hoặc loại bỏ từng thành phần để xem đóng góp của nó. Một ma trận cơ bản:

| Thí nghiệm | Scaling | Feature selection | PCA |
| --- | --- | --- | --- |
| A — Baseline | Không | Không | Không |
| B | Có | Không | Không |
| C | Có | Có | Không |
| D | Có | Không | Có |
| E | Không | Có | Không |

Ma trận trên giúp so sánh từng thay đổi nhưng chưa phải thiết kế factorial đầy đủ. Nếu muốn ước lượng tương tác, cần chạy các tổ hợp có cấu trúc và giữ cùng ngân sách đánh giá.

### 7.4. Giữ nguyên các yếu tố khác

Trong mỗi so sánh:

- Dùng cùng dữ liệu và cùng danh sách fold.
- Giữ nguyên metric và quy tắc threshold.
- Giữ nguyên estimator và siêu tham số nếu đang đo riêng tác động của preprocessing.
- Cố định seed hoặc dùng cùng lịch seed cho các cấu hình ghép cặp.
- Dùng cùng ngân sách tìm kiếm khi so sánh chiến lược tuning.
- Ghi lại thời gian fit và số đặc trưng đầu ra.

Nếu cấu hình A được tuning kỹ còn cấu hình B dùng default, kết quả không cô lập tác động của scaling hoặc giảm chiều.

## 8. Tránh data leakage trong preprocessing

Scaler, selector và PCA đều học tham số từ dữ liệu. Nếu fit chúng trên toàn bộ dataset trước khi cross-validation, thông tin từ validation fold đã ảnh hưởng quá trình biến đổi.

### 8.1. Ví dụ leakage

Quy trình sai:

1. Tính mean/std trên toàn bộ `X`.
2. Chuẩn hóa toàn bộ dữ liệu.
3. Chia train/validation.
4. Đánh giá mô hình.

Validation đã góp phần xác định mean/std. Tương tự, nếu chọn feature bằng toàn bộ `y` trước khi chia fold, thông tin nhãn validation đã ảnh hưởng tập biến được chọn.

### 8.2. Dùng Pipeline

Đặt mọi bước học tham số trong `Pipeline` hoặc `ColumnTransformer`. Khi cross-validation fit pipeline trên một fold, scaler, selector và PCA chỉ fit trên phần train của fold đó; validation chỉ được transform.

Ví dụ:

~~~python
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.feature_selection import SelectKBest, f_classif
from sklearn.decomposition import PCA
from sklearn.linear_model import LogisticRegression

scaled_selected_model = Pipeline([
    ("scale", StandardScaler()),
    ("select", SelectKBest(score_func=f_classif, k=20)),
    ("classifier", LogisticRegression(max_iter=2000)),
])

scaled_pca_model = Pipeline([
    ("scale", StandardScaler()),
    ("reduce", PCA(n_components=0.95)),
    ("classifier", LogisticRegression(max_iter=2000)),
])
~~~

Trong cả hai trường hợp, các bước tiền xử lý được fit bên trong từng fold khi dùng `cross_validate` hoặc `GridSearchCV`.

### 8.3. Nested cross-validation khi cần chọn cấu hình

Nếu dùng cross-validation để chọn scaler, số feature hoặc số thành phần PCA rồi báo cáo điểm tốt nhất trên chính các fold đó, ước lượng có thể lạc quan do selection bias. Khi cần đánh giá toàn bộ quy trình lựa chọn, dùng nested CV:

- Inner CV: chọn scaler, selector, số feature, PCA components và siêu tham số.
- Outer CV: ước lượng hiệu năng của quy trình lựa chọn trên fold chưa tham gia tuning.

Nếu có test độc lập được giữ kín, có thể dùng validation/CV để chọn cấu hình rồi đánh giá test một lần sau khi khóa toàn bộ quyết định.

## 9. Chọn metric để so sánh

Không nên chỉ xem một metric. Kỹ thuật giảm chiều có thể giảm thời gian nhưng giảm nhẹ hiệu năng; feature selection có thể giữ metric nhưng tăng độ ổn định hoặc giảm chi phí thu thập.

| Khía cạnh | Chỉ số có thể báo cáo | Câu hỏi |
| --- | --- | --- |
| Chất lượng dự đoán | Accuracy, macro-F1, ROC AUC, PR AUC, MAE, RMSE | Mô hình dự đoán tốt đến đâu? |
| Calibration | Brier score, log loss, calibration curve | Xác suất có đáng tin không? |
| Tính ổn định | Mean, SD, phân phối qua fold/seed | Kết quả có phụ thuộc cách chia hoặc khởi tạo không? |
| Chi phí huấn luyện | Fit time, CPU/GPU time | Tốn bao nhiêu tài nguyên để fit? |
| Chi phí suy luận | Latency, throughput | Có đáp ứng yêu cầu triển khai không? |
| Độ phức tạp dữ liệu | Số feature, số component, bộ nhớ | Pipeline có gọn hơn không? |
| Khả năng giải thích | Số feature gốc, hệ số, khả năng truy vết | Có thể giải thích quyết định đến mức nào? |
| Tính ổn định của lựa chọn | Tần suất feature được chọn qua fold | Tập feature có thay đổi mạnh không? |

Metric chính cần gắn với mục tiêu nghiệp vụ. Với dữ liệu mất cân bằng, macro-F1, recall, precision hoặc PR AUC có thể phù hợp hơn accuracy. Nếu dùng xác suất, cần đánh giá calibration riêng.

## 10. So sánh ghép cặp trên cùng fold

Giả sử hai cấu hình A và B được đánh giá trên cùng fold \(k\), với điểm số \(s_{A,k}\) và \(s_{B,k}\). Chênh lệch theo fold:

\[
d_k=s_{A,k}-s_{B,k}.
\]

So sánh ghép cặp giúp loại bớt ảnh hưởng do fold dễ hoặc khó khác nhau. Báo cáo nên có:

- Mean score của mỗi cấu hình.
- SD qua fold hoặc repeat.
- Mean paired delta và phân phối delta.
- Khoảng bất định phù hợp với thiết kế.
- Ghi chú rằng các fold trong K-fold không hoàn toàn độc lập vì tập train chồng lấp.

Không nên áp dụng paired t-test thông thường lên các fold như thể chúng độc lập mà không xét phụ thuộc. Khi cần kiểm định thống kê, dùng phương pháp và giả định phù hợp với thiết kế cross-validation hoặc nhiều bộ dữ liệu độc lập.

### 10.1. Ý nghĩa thực tế của chênh lệch

Một cải thiện 0,002 macro-F1 có thể có ý nghĩa thống kê trong tập lớn nhưng không đủ giá trị để biện minh cho pipeline phức tạp hơn. Ngược lại, một cải thiện nhỏ ở nhóm có chi phí lỗi cao có thể có ý nghĩa nghiệp vụ. Cần xác định mức cải thiện tối thiểu đáng quan tâm trước khi chạy.

## 11. Đánh giá độ ổn định của feature selection

Nếu selector chọn các feature rất khác nhau qua các fold hoặc seed, điều đó cho thấy lựa chọn có thể nhạy với mẫu dữ liệu.

### 11.1. Selection frequency

Với đặc trưng \(j\), selection frequency là tỷ lệ lần lặp mà đặc trưng được chọn:

\[
Freq_j=\frac{1}{R}\sum_{r=1}^{R}\mathbb{1}(j\in S_r),
\]

trong đó \(S_r\) là tập feature được chọn ở lần lặp \(r\).

Tần suất cao cho thấy feature được chọn ổn định theo thiết kế đã thử, nhưng không chứng minh quan hệ nhân quả hoặc tầm quan trọng phổ quát.

### 11.2. Jaccard similarity giữa các tập feature

Với hai tập feature \(S_a\) và \(S_b\):

\[
J(S_a,S_b)=\frac{|S_a\cap S_b|}{|S_a\cup S_b|}.
\]

Jaccard gần 1 nghĩa là hai lần chọn có tập biến giống nhau; gần 0 nghĩa là ít trùng nhau. Khi có nhiều feature tương quan, các selector có thể thay thế lẫn nhau giữa các biến mà hiệu năng gần như không đổi. Do đó, cần xem cả nhóm biến tương quan và metric downstream.

### 11.3. Stability không phải tiêu chí duy nhất

Một selector luôn chọn cùng một tập feature nhưng hiệu năng kém không phải lựa chọn tốt. Cần xem stability cùng hiệu năng, chi phí và ý nghĩa nghiệp vụ.

## 12. Đánh giá PCA và số chiều giữ lại

PCA có thể giảm số chiều đáng kể nhưng cần đánh giá nhiều khía cạnh.

### 12.1. Explained variance và metric downstream

Có thể khảo sát `n_components` theo:

- Số thành phần cố định, ví dụ 5, 10, 20.
- Tỷ lệ phương sai tích lũy, ví dụ 0,90; 0,95; 0,99.

Sau đó đánh giá metric downstream trên cùng CV. Không chọn PCA components chỉ bằng explained variance nếu mục tiêu cuối là dự đoán.

### 12.2. Số chiều và chi phí

Ghi số chiều đầu vào \(p\), số thành phần giữ lại \(k\), tỷ lệ giảm:

\[
ReductionRate=1-\frac{k}{p}.
\]

Đồng thời đo thời gian fit PCA, thời gian huấn luyện estimator và latency inference. PCA có chi phí fit và transform; với số feature nhỏ, tổng chi phí có thể tăng thay vì giảm.

### 12.3. Khả năng giải thích và khả năng tái sử dụng

PCA tạo thành phần phụ thuộc dữ liệu train. Nếu dữ liệu thay đổi, loadings có thể thay đổi. Cần lưu PCA artifact cùng mô hình và version hóa. Không fit PCA lại riêng trên từng request hoặc từng batch inference.

Nếu cần giải thích theo feature gốc, phải xem loadings và cách đóng góp được truyền qua phép biến đổi; điều này phức tạp hơn giải thích mô hình trên các cột gốc.

## 13. Kiểm tra tương tác giữa kỹ thuật và estimator

Tác động của scaling, selection hoặc PCA phụ thuộc thuật toán. Không nên kết luận một kỹ thuật “tốt hơn” dựa trên duy nhất một estimator.

Ví dụ:

- Scaling có thể cải thiện Logistic Regression nhưng ít thay đổi Random Forest.
- PCA có thể giúp mô hình tuyến tính khi dữ liệu có tương quan và nhiễu, nhưng làm mất ranh giới phi tuyến hữu ích cho mô hình cây.
- Feature selection filter có thể loại bỏ biến tương tác mà một mô hình phi tuyến cần.
- L1 regularization vừa thay đổi quá trình học vừa tạo sparsity, nên không thể so sánh trực tiếp với selector filter như thể chỉ khác số feature.

### 13.1. Factorial design

Nếu muốn đo tương tác, có thể thiết kế các yếu tố:

- Scaling: có/không.
- Selection: có/không.
- Dimensionality reduction: có/không.
- Estimator: Logistic Regression/Random Forest.

Không phải mọi tổ hợp đều có ý nghĩa hoặc cần chạy. Ví dụ, PCA thường cần scaling với dữ liệu khác đơn vị; selection và PCA có thể được khảo sát riêng trước khi thử kết hợp. Hãy chọn ma trận thí nghiệm dựa trên câu hỏi và ngân sách.

### 13.2. Diễn giải tương tác

Nếu scaling cải thiện Logistic Regression nhưng không cải thiện Random Forest, tác động của scaling phụ thuộc estimator. Đây là tương tác kỹ thuật × mô hình. Nếu PCA chỉ cải thiện khi dùng Logistic Regression, không thể kết luận PCA luôn tốt cho dữ liệu.

## 14. Ví dụ Python: so sánh các pipeline trên cùng fold

Ví dụ dưới đây dành cho bài toán phân loại nhị phân hoặc đa lớp với các đặc trưng số. `X` là pandas DataFrame chỉ chứa feature số đã được kiểm tra schema; `y` là nhãn. Tập test độc lập, nếu có, phải được giữ ngoài quá trình lựa chọn.

Mỗi cấu hình được đánh giá trên cùng danh sách fold. Scaler, selector và PCA nằm trong pipeline nên được fit riêng trên training fold, tránh leakage.

~~~python
import time

import numpy as np
import pandas as pd

from sklearn.decomposition import PCA
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_selection import SelectKBest, f_classif
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_validate
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


SEED = 42
N_SPLITS = 5

cv = StratifiedKFold(
    n_splits=N_SPLITS,
    shuffle=True,
    random_state=SEED,
)
folds = list(cv.split(X, y))

# Mọi candidate dùng cùng estimator settings nếu đang so sánh preprocessing.
candidates = {
    "lr_raw": Pipeline([
        ("model", LogisticRegression(max_iter=3000, random_state=SEED)),
    ]),
    "lr_scaled": Pipeline([
        ("scale", StandardScaler()),
        ("model", LogisticRegression(max_iter=3000, random_state=SEED)),
    ]),
    "lr_scaled_select": Pipeline([
        ("scale", StandardScaler()),
        ("select", SelectKBest(score_func=f_classif, k=20)),
        ("model", LogisticRegression(max_iter=3000, random_state=SEED)),
    ]),
    "lr_scaled_pca95": Pipeline([
        ("scale", StandardScaler()),
        ("reduce", PCA(n_components=0.95)),
        ("model", LogisticRegression(max_iter=3000, random_state=SEED)),
    ]),
    "rf_raw": Pipeline([
        ("model", RandomForestClassifier(
            n_estimators=300,
            min_samples_leaf=2,
            random_state=SEED,
            n_jobs=1,
        )),
    ]),
    "rf_scaled": Pipeline([
        ("scale", StandardScaler()),
        ("model", RandomForestClassifier(
            n_estimators=300,
            min_samples_leaf=2,
            random_state=SEED,
            n_jobs=1,
        )),
    ]),
}

scoring = {
    "f1_macro": "f1_macro",
    "balanced_accuracy": "balanced_accuracy",
}

rows = []
for name, estimator in candidates.items():
    result = cross_validate(
        estimator,
        X,
        y,
        cv=folds,
        scoring=scoring,
        return_train_score=True,
        n_jobs=-1,
        error_score="raise",
    )

    rows.append({
        "candidate": name,
        "f1_macro_mean": result["test_f1_macro"].mean(),
        "f1_macro_sd": result["test_f1_macro"].std(ddof=1),
        "balanced_acc_mean": result["test_balanced_accuracy"].mean(),
        "train_f1_mean": result["train_f1_macro"].mean(),
        "fit_time_mean_sec": result["fit_time"].mean(),
        "score_time_mean_sec": result["score_time"].mean(),
    })

report = pd.DataFrame(rows).sort_values("f1_macro_mean", ascending=False)
print(report.to_string(index=False, float_format=lambda value: f"{value:.4f}"))
~~~

### 14.1. Điều kiện cần kiểm tra trước khi chạy

- `X` chỉ chứa các cột số; nếu có categorical hoặc text, dùng `ColumnTransformer` và pipeline tương ứng.
- `k=20` phải không lớn hơn số feature đầu vào trong mỗi training fold. Nếu số chiều nhỏ hơn, giảm `k` hoặc dùng giá trị được chọn trong inner CV.
- Mỗi lớp cần có đủ mẫu để StratifiedKFold tạo các fold hợp lệ.
- Nếu có nhóm hoặc thứ tự thời gian, dùng GroupKFold, StratifiedGroupKFold hoặc time-series split phù hợp thay vì random split.
- Các bước feature engineering học từ dữ liệu phải nằm trong pipeline hoặc được tạo point-in-time correct trước đó.

### 14.2. Diễn giải kết quả

- `lr_raw` so với `lr_scaled` đo tác động của scaling lên Logistic Regression trong điều kiện còn lại giữ nguyên.
- `lr_scaled` so với `lr_scaled_select` đo tác động của selector trong pipeline đã scale.
- `lr_scaled` so với `lr_scaled_pca95` đo tác động của PCA giữ 95% phương sai.
- `rf_raw` so với `rf_scaled` kiểm tra giả thuyết scaling ít ảnh hưởng với Random Forest trên dữ liệu này.
- `train_f1_mean` so với `f1_macro_mean` giúp nhận biết khoảng cách train-validation, nhưng không tự nó chứng minh overfitting.
- `fit_time_mean_sec` và `score_time_mean_sec` cho biết chi phí tương đối; cần đo thêm latency trong môi trường serving nếu đó là mục tiêu.

Độ lệch chuẩn ở đây là SD qua fold, không phải khoảng tin cậy độc lập vì tập train giữa các fold chồng lấp. Nếu chênh lệch nhỏ, cần lặp lại hoặc dùng thiết kế đánh giá phù hợp trước khi kết luận.

## 15. Ví dụ Python: độ ổn định của tập feature được chọn

Để xem selector có chọn cùng feature qua các fold hay không, có thể fit selector riêng trên mỗi training fold rồi tính selection frequency và Jaccard similarity. Ví dụ dưới đây chỉ minh họa với `SelectKBest` trên dữ liệu số.

~~~python
from itertools import combinations

import numpy as np
import pandas as pd
from sklearn.feature_selection import SelectKBest, f_classif
from sklearn.model_selection import StratifiedKFold


cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
selected_sets = []

for train_idx, _ in cv.split(X, y):
    X_train_fold = X.iloc[train_idx] if hasattr(X, "iloc") else X[train_idx]
    y_train_fold = y.iloc[train_idx] if hasattr(y, "iloc") else y[train_idx]

    selector = SelectKBest(score_func=f_classif, k=20)
    selector.fit(X_train_fold, y_train_fold)

    names = np.asarray(X.columns)
    selected_sets.append(set(names[selector.get_support()]))

all_features = list(X.columns)
frequency = {
    feature: np.mean([feature in chosen for chosen in selected_sets])
    for feature in all_features
}

frequency_report = (
    pd.Series(frequency, name="selection_frequency")
    .sort_values(ascending=False)
)
print(frequency_report.head(30))

jaccard_scores = []
for set_a, set_b in combinations(selected_sets, 2):
    union = set_a | set_b
    score = len(set_a & set_b) / len(union) if union else 1.0
    jaccard_scores.append(score)

print("Mean pairwise Jaccard:", np.mean(jaccard_scores))
~~~

### 15.1. Cách đọc selection frequency

- Frequency gần 1: feature thường được chọn trong các fold.
- Frequency gần 0: feature hiếm khi được chọn.
- Nhiều feature có frequency trung bình: selector có thể thay thế các biến tương quan.
- Jaccard thấp: tập feature thay đổi nhiều giữa các fold.

Đây là mô tả độ ổn định của selector trên các training fold đã dùng. Không dùng kết quả này để chọn feature cuối cùng rồi báo cáo lại metric trên cùng các fold như một đánh giá độc lập. Nếu selection frequency được dùng để tạo tập feature cuối, cần lồng bước đó vào inner CV hoặc xác nhận trên test độc lập.

## 16. Ví dụ Python: so sánh số thành phần PCA

PCA là bước học từ dữ liệu nên cần nằm trong pipeline. Có thể khảo sát một số tỷ lệ phương sai tích lũy:

~~~python
from sklearn.decomposition import PCA
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import cross_validate
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


pca_variants = [0.80, 0.90, 0.95, 0.99]
pca_results = []

for variance_target in pca_variants:
    estimator = Pipeline([
        ("scale", StandardScaler()),
        ("pca", PCA(n_components=variance_target)),
        ("model", LogisticRegression(max_iter=3000)),
    ])

    scores = cross_validate(
        estimator,
        X,
        y,
        cv=folds,  # Danh sách fold đã cố định từ thí nghiệm chung.
        scoring="f1_macro",
        return_train_score=True,
        n_jobs=-1,
        error_score="raise",
    )

    pca_results.append({
        "variance_target": variance_target,
        "test_mean": scores["test_score"].mean(),
        "test_sd": scores["test_score"].std(ddof=1),
        "train_mean": scores["train_score"].mean(),
        "fit_time_mean": scores["fit_time"].mean(),
    })

print(pd.DataFrame(pca_results).to_string(index=False))
~~~

Sau khi chọn cấu hình, có thể fit lại PCA trên toàn bộ training data để lưu artifact. Không fit PCA riêng trên validation hoặc inference batch. Cũng cần ghi số component thực tế được chọn trong từng fold vì tỷ lệ phương sai cố định có thể dẫn đến số chiều khác nhau giữa các fold.

## 17. Tìm siêu tham số cùng preprocessing

Trong thực tế, số feature `k`, số component PCA và một số lựa chọn scaler có thể là siêu tham số. Khi tuning, cần đặt chúng trong search space và dùng inner CV.

Ví dụ:

~~~python
from sklearn.decomposition import PCA
from sklearn.feature_selection import SelectKBest, f_classif
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler, MinMaxScaler, RobustScaler


pipeline = Pipeline([
    ("scale", StandardScaler()),
    ("reduce", "passthrough"),
    ("model", LogisticRegression(max_iter=3000)),
])

param_grid = [
    {
        "scale": [StandardScaler(), MinMaxScaler(), RobustScaler()],
        "reduce": ["passthrough"],
        "model__C": [0.1, 1.0, 10.0],
    },
    {
        "scale": [StandardScaler()],
        "reduce": [SelectKBest(score_func=f_classif)],
        "reduce__k": [10, 20, 40],
        "model__C": [0.1, 1.0, 10.0],
    },
    {
        "scale": [StandardScaler()],
        "reduce": [PCA()],
        "reduce__n_components": [0.80, 0.90, 0.95],
        "model__C": [0.1, 1.0, 10.0],
    },
]

inner_cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
search = GridSearchCV(
    pipeline,
    param_grid=param_grid,
    scoring="f1_macro",
    cv=inner_cv,
    n_jobs=-1,
    refit=True,
)
search.fit(X_train, y_train)

print("Best params:", search.best_params_)
print("Best inner-CV score:", search.best_score_)
~~~

`best_score_` được dùng để lựa chọn cấu hình trong inner CV, không phải ước lượng cuối không thiên lệch cho toàn bộ quy trình lựa chọn. Để đánh giá quy trình tuning, dùng outer CV hoặc một test độc lập chưa được xem.

Trong ví dụ, grid được chia thành các nhánh để tránh thử mọi scaler với mọi selector/PCA khi tổ hợp không có ý nghĩa hoặc không cần thiết. Không gian tìm kiếm nên phản ánh giả thuyết thực nghiệm, không phải số lượng cấu hình lớn nhất có thể.

## 18. Diễn giải các kết quả thường gặp

### 18.1. Scaling cải thiện Logistic Regression nhưng không đổi Random Forest

Đây là kết quả hợp lý nếu Logistic Regression có regularization và solver nhạy với thang đo, trong khi Random Forest chủ yếu dựa trên ngưỡng chia. Kết luận chỉ áp dụng cho dữ liệu, cấu hình và phiên bản đã thử.

### 18.2. Feature selection giảm số biến nhưng metric giảm

Có thể selector đã loại bỏ tín hiệu yếu nhưng có ích khi kết hợp, hoặc `k` quá nhỏ. Hãy xem selection frequency, nhóm biến tương quan và đường cong hiệu năng theo `k`. Nếu metric giảm ít nhưng chi phí thu thập giảm đáng kể, cấu hình vẫn có thể đáng cân nhắc theo mục tiêu triển khai.

### 18.3. PCA giữ 95% phương sai nhưng metric giảm

Điều này không mâu thuẫn. PCA giữ phương sai tổng thể chứ không tối ưu trực tiếp cho nhãn. Tín hiệu dự đoán có thể nằm ở hướng phương sai nhỏ. Có thể thử số component khác, selector có giám sát hoặc mô hình khác, nhưng cần đánh giá trên cùng thiết kế.

### 18.4. PCA tăng metric nhưng giảm khả năng giải thích

Nếu nhiệm vụ ưu tiên hiệu năng dự đoán và không yêu cầu giải thích theo feature gốc, PCA có thể phù hợp. Nếu cần giải thích, kiểm toán hoặc hành động theo từng biến, cần cân nhắc chi phí diễn giải và khả năng truy vết loadings.

### 18.5. Kết quả thay đổi mạnh giữa fold

Đây có thể là dấu hiệu cỡ mẫu nhỏ, phân phối khác nhau giữa fold, nhóm hiếm hoặc quy trình lựa chọn không ổn định. Hãy xem metric từng fold, kích thước lớp, nhóm và lịch sử feature selection. Không chỉ báo cáo mean nếu SD lớn.

## 19. Ra quyết định theo nhiều tiêu chí

Chọn cấu hình tốt nhất không nhất thiết là cấu hình có metric cao nhất. Một quyết định thực tế cần cân nhắc:

- Hiệu năng có vượt baseline và mức cải thiện tối thiểu không?
- Chênh lệch có ổn định qua fold/seed không?
- Chi phí fit và inference có giảm không?
- Số feature hoặc component có phù hợp với giới hạn triển khai không?
- Khả năng giải thích có đáp ứng yêu cầu không?
- Pipeline có dễ tái lập, version hóa và giám sát không?
- Có nhóm nào suy giảm đáng kể không?

### 19.1. Pareto trade-off

Giả sử mỗi cấu hình được đánh giá theo macro-F1 cần tối đa hóa, latency cần tối thiểu hóa và số feature cần tối thiểu hóa. Một cấu hình bị trội nếu có cấu hình khác không kém ở mọi tiêu chí và tốt hơn ở ít nhất một tiêu chí.

Tập Pareto giúp loại các cấu hình rõ ràng kém hơn, sau đó chọn theo ràng buộc nghiệp vụ. Không cần gộp mọi tiêu chí thành một điểm số duy nhất nếu trọng số khó xác định.

### 19.2. Quy tắc lựa chọn đơn giản

Một quy tắc có thể định trước:

1. Loại cấu hình vi phạm guardrail về hiệu năng hoặc fairness.
2. Trong các cấu hình còn lại, chọn cấu hình có hiệu năng đạt mức mục tiêu.
3. Nếu nhiều cấu hình có hiệu năng gần nhau trong biên không đáng kể, ưu tiên cấu hình ít feature, latency thấp hoặc dễ giải thích hơn.
4. Xác nhận lựa chọn trên test độc lập hoặc outer CV.

Biên “gần nhau” phải được xác định trước theo mức cải thiện có ý nghĩa thực tế và độ bất định, không chọn sau khi xem kết quả để hợp thức hóa cấu hình mong muốn.

## 20. Báo cáo thí nghiệm

Một báo cáo so sánh nên lưu:

- Câu hỏi và giả thuyết.
- Dataset version, target definition và cách chia dữ liệu.
- Estimator, preprocessing pipeline và toàn bộ tham số.
- Seed, splitter, số fold/repeat và metric.
- Kết quả từng fold, mean, SD và paired delta.
- Thời gian fit, score, latency và số feature/component.
- Tập feature được chọn và selection frequency nếu có.
- Explained variance và số component của PCA.
- Cảnh báo hội tụ, lỗi fit và trường hợp thất bại.
- Phiên bản thư viện, môi trường và mã nguồn.
- Quy tắc lựa chọn cuối và kết quả xác nhận độc lập.

Không chỉ lưu cấu hình chiến thắng. Lịch sử các cấu hình đã thử giúp đánh giá selection bias và tái lập kết quả.

## 21. Những lỗi thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Scale toàn bộ dữ liệu trước CV | Validation leakage | Đặt scaler trong Pipeline |
| Chọn feature bằng toàn bộ nhãn trước split | Selector đã nhìn thấy validation/test | Fit selector trong từng training fold |
| Fit PCA trước CV | Thành phần chính đã dùng thông tin validation | Đặt PCA trong Pipeline |
| Chỉ so sánh một estimator | Kết luận sai về tính hữu ích chung của scaling hoặc PCA | Kiểm tra tương tác với các họ mô hình phù hợp |
| Thay scaler, model và threshold cùng lúc | Không cô lập được nguyên nhân | Dùng ablation hoặc factorial design |
| Dùng explained variance làm metric cuối | Giữ phương sai nhưng có thể mất tín hiệu dự đoán | Đánh giá metric downstream |
| Chọn k theo điểm CV cao nhất rồi báo cáo cùng điểm đó | Selection bias | Nested CV hoặc test độc lập |
| Bỏ qua độ ổn định feature selection | Tập biến có thể thay đổi mạnh giữa mẫu | Báo selection frequency và Jaccard |
| Chỉ nhìn mean score | Bỏ qua biến thiên giữa fold/seed | Báo SD, từng fold và độ bất định phù hợp |
| So sánh fit time nhưng bỏ inference latency | Chọn pipeline không phù hợp serving | Đo cả fit, transform và predict trong môi trường mục tiêu |
| Dùng PCA khi cần giải thích từng feature mà không đánh giá trade-off | Khó truy vết và truyền đạt quyết định | Cân nhắc feature selection hoặc giải thích loadings |
| Không kiểm tra số feature trong từng fold | Selector/PCA có thể lỗi khi fold quá nhỏ | Kiểm tra cấu hình và số mẫu/chiều trước khi chạy |

## 22. Bài tập tự luyện

### Bài 1 — Chọn scaling phù hợp

Một bộ dữ liệu có hai đặc trưng: `annual_income` tính bằng đồng, giá trị từ hàng triệu đến hàng tỷ; `debt_ratio` nằm trong `[0, 1]`. Nhóm dùng KNN và Logistic Regression có L2 regularization.

1. Vì sao không nên dùng khoảng cách Euclid trực tiếp trên dữ liệu gốc?
2. Đề xuất hai scaler để thử và nêu giả định của mỗi scaler.
3. Vì sao scaler phải được fit riêng trên training fold?
4. Nếu dùng Random Forest, bạn dự đoán tác động của scaling thế nào và cần kiểm tra gì?

### Bài 2 — Feature selection

Một bài toán có 200 feature. `SelectKBest` với ANOVA F-test được thử ở `k=10`, `k=30` và `k=100`. Kết quả macro-F1 lần lượt là 0,78; 0,83; 0,82.

1. Cấu hình nào có điểm trung bình cao nhất?
2. Vì sao chưa thể kết luận `k=30` là lựa chọn cuối chỉ từ các điểm này?
3. Cần kiểm tra thêm độ ổn định nào của tập feature?
4. Nêu một hạn chế của ANOVA F-test khi có tương tác giữa đặc trưng.

### Bài 3 — PCA và explained variance

PCA giữ 95% phương sai nhưng macro-F1 giảm từ 0,86 xuống 0,80. Thời gian inference giảm 25%.

1. Vì sao explained variance cao không bảo đảm metric dự đoán cao?
2. Khi nào cấu hình PCA vẫn có thể được cân nhắc?
3. Nêu hai thí nghiệm tiếp theo có thể thực hiện.
4. Nếu cần giải thích theo tên feature gốc, PCA tạo ra khó khăn gì?

### Bài 4 — Nhận diện leakage

Nhóm thực hiện:

1. Fit StandardScaler trên toàn bộ `X`.
2. Chọn 20 feature bằng `SelectKBest` trên toàn bộ `X, y`.
3. Chia dữ liệu thành 5 fold và đánh giá Logistic Regression.

1. Có những nguồn leakage nào?
2. Viết lại cấu trúc pipeline đúng.
3. Nếu dùng kết quả 5-fold hiện tại để chọn `k=20`, cần đánh giá cuối thế nào?

### Bài 5 — Chọn cấu hình theo nhiều tiêu chí

Ba cấu hình có kết quả sau:

| Cấu hình | Macro-F1 | Latency (ms) | Số chiều đầu vào estimator |
| --- | ---: | ---: | ---: |
| A — Raw | 0,84 | 12 | 100 |
| B — Selected | 0,835 | 7 | 20 |
| C — PCA | 0,842 | 5 | 18 |

1. Cấu hình nào có macro-F1 cao nhất?
2. Cấu hình nào có latency thấp nhất?
3. Có thể kết luận C tốt nhất ngay không? Nêu ít nhất ba thông tin cần bổ sung.
4. Nếu yêu cầu giải thích theo feature gốc, cấu hình nào có lợi thế và vì sao?

### Đáp án tự đối chiếu

**Bài 1:** Thu nhập có thang đo lớn hơn nhiều nên có thể chi phối khoảng cách. Có thể thử StandardScaler nếu dữ liệu không quá nhạy với ngoại lệ và RobustScaler nếu phân phối có ngoại lệ đáng kể. Scaler chỉ được fit trên train fold để validation không ảnh hưởng thống kê biến đổi. Random Forest thường ít nhạy hơn với scaling vì chia theo ngưỡng; vẫn nên đo trên cùng fold và kiểm tra khác biệt thực tế.

**Bài 2:** `k=30` có macro-F1 cao nhất trong ba kết quả. Chưa thể chốt vì cần độ lệch chuẩn, cùng fold, độ bất định, metric guardrail, chi phí và xác nhận độc lập sau lựa chọn. Có thể đo selection frequency và Jaccard similarity qua fold/seed. ANOVA F-test đánh giá liên hệ đơn biến, có thể bỏ qua feature chỉ hữu ích thông qua tương tác.

**Bài 3:** PCA tối đa hóa phương sai đầu vào chứ không tối ưu trực tiếp cho nhãn; hướng có phương sai thấp vẫn có thể chứa tín hiệu dự đoán. PCA vẫn có thể phù hợp nếu giảm latency/memory là yêu cầu quan trọng và mức giảm F1 nằm trong biên chấp nhận. Có thể thử các mức component khác hoặc so sánh với feature selection; cũng có thể đánh giá trên estimator khác. Thành phần PCA là tổ hợp nhiều feature nên khó giải thích trực tiếp theo cột gốc.

**Bài 4:** Scaler fit trên toàn bộ X làm validation góp phần vào mean/std; selector fit trên toàn bộ X,y dùng nhãn validation để chọn feature. Đặt `StandardScaler`, `SelectKBest` và Logistic Regression trong cùng Pipeline rồi đưa pipeline vào CV. Nếu dùng CV để chọn k, cần nested CV hoặc giữ test độc lập để đánh giá quy trình lựa chọn sau khi khóa cấu hình.

**Bài 5:** A có macro-F1 cao nhất là 0,84; C có latency thấp nhất là 5 ms. Chưa thể kết luận C tốt nhất vì cần SD/độ bất định, paired differences trên cùng fold, fairness/subgroup performance, calibration nếu dùng xác suất, chi phí fit và khả năng giải thích. Nếu cần giải thích theo feature gốc, B có lợi thế vì giữ các cột gốc đã chọn; A cũng giữ toàn bộ cột nhưng phức tạp hơn. C dùng component PCA nên khó truy vết trực tiếp theo từng feature.

## 23. Bảng ghi nhớ

| Khái niệm | Ý chính |
| --- | --- |
| Scaling | Đưa các đặc trưng về thang đo phù hợp |
| Standardization | Trừ mean và chia standard deviation |
| Min-max scaling | Ánh xạ giá trị theo min/max |
| Robust scaling | Dùng median và IQR để giảm ảnh hưởng ngoại lệ |
| Feature selection | Chọn tập con các đặc trưng gốc |
| Filter method | Chọn feature bằng tiêu chí thống kê |
| Wrapper method | Đánh giá tập feature qua estimator |
| Embedded method | Lựa chọn feature trong quá trình học |
| Dimensionality reduction | Biến đổi sang không gian ít chiều hơn |
| PCA | Tìm các thành phần trực giao giải thích phương sai |
| Explained variance ratio | Tỷ lệ phương sai được giải thích bởi thành phần |
| Ablation study | Thay đổi từng thành phần để đo đóng góp |
| Nested CV | Tách lựa chọn cấu hình và ước lượng hiệu năng |
| Selection frequency | Tần suất một feature được chọn qua lần lặp |
| Jaccard similarity | Mức trùng nhau giữa các tập feature |
| Pareto front | Các cấu hình không bị trội trên nhiều tiêu chí |

**Kết luận:** Scaling, feature selection và dimensionality reduction tác động khác nhau tùy dữ liệu và thuật toán. Scaling đặc biệt quan trọng với mô hình dựa trên khoảng cách hoặc tối ưu gradient; feature selection giữ lại các cột gốc nhưng có thể bỏ mất tín hiệu tương tác; PCA nén phương sai nhưng không bảo đảm giữ nguyên thông tin dự đoán và làm giảm khả năng diễn giải trực tiếp. Hãy thiết kế baseline và ablation, dùng cùng fold, đặt mọi bước học tham số trong pipeline, đo cả hiệu năng lẫn chi phí và độ ổn định, rồi xác nhận cấu hình được chọn bằng outer CV hoặc test độc lập. Chỉ nên chọn kỹ thuật khi lợi ích đo được phù hợp với mục tiêu và ràng buộc triển khai.
