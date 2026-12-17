# Phân biệt tham số học từ dữ liệu với siêu tham số do người thiết lập

## 1. Vì sao cần phân biệt tham số và siêu tham số?

Khi huấn luyện mô hình học máy, ta thường nghe hai khái niệm **tham số mô hình** (*model parameters*) và **siêu tham số** (*hyperparameters*). Chúng đều là những giá trị ảnh hưởng đến dự đoán, nhưng có vai trò khác nhau trong quy trình học.

- **Tham số mô hình** là những đại lượng mà thuật toán ước lượng từ dữ liệu huấn luyện, chẳng hạn hệ số của hồi quy tuyến tính, trọng số mạng neural, ngưỡng chia của cây quyết định hoặc tâm cụm của K-means.
- **Siêu tham số** là những lựa chọn điều khiển cấu trúc mô hình hoặc cách huấn luyện, chẳng hạn độ sâu tối đa của cây, hệ số regularization, learning rate, số láng giềng K hoặc số cụm cần tìm.

Ví dụ, trong hồi quy tuyến tính có regularization Ridge:

\[
\hat y=\beta_0+\beta_1x_1+\cdots+\beta_dx_d.
\]

Các hệ số \(\beta_0,\beta_1,\ldots,\beta_d\) được ước lượng từ dữ liệu. Hệ số phạt \(\lambda\) điều khiển mức regularization và thường được chọn bằng validation hoặc cross-validation.

Nếu nhầm hai khái niệm, ta có thể hiểu sai mô hình đang học gì, điều gì cần tìm kiếm, hoặc vô tình dùng dữ liệu test để chọn cấu hình. Phân biệt đúng giúp thiết kế quy trình huấn luyện, tìm siêu tham số và đánh giá khả năng khái quát hóa đáng tin cậy.

Trong mô-đun **AI_MACHINE_LEARNING**, nội dung này nằm ở bước xây dựng, huấn luyện và so sánh mô hình. Người học cần biết giá trị nào được mô hình học từ dữ liệu và giá trị nào do người thiết kế hoặc quy trình tìm kiếm lựa chọn.

Sau bài học, bạn có thể:

- Định nghĩa tham số mô hình và siêu tham số.
- Giải thích cách tham số được ước lượng trong quá trình fit.
- Nhận diện siêu tham số trong các mô hình tuyến tính, cây, SVM, KNN, K-means và mạng neural.
- Phân biệt tham số được fit trong preprocessing với lựa chọn preprocessing.
- Hiểu vai trò của train, validation, test và cross-validation.
- Giải thích vì sao siêu tham số cũng được lựa chọn dựa trên dữ liệu nhưng không phải tham số của mô hình cơ sở.
- Sử dụng Grid Search và Random Search để chọn cấu hình.
- Hiểu Bayesian optimization và các phương pháp tìm kiếm tuần tự.
- Tránh data leakage khi tìm siêu tham số.
- Xây dựng pipeline scikit-learn có tìm kiếm siêu tham số và đánh giá độc lập.

## 2. Tham số mô hình là gì?

### 2.1. Định nghĩa

Một mô hình có thể được biểu diễn tổng quát:

\[
\hat y=f(x;\theta),
\]

trong đó:

- \(x\): vector đặc trưng đầu vào.
- \(\hat y\): dự đoán của mô hình.
- \(\theta\): tập tham số mô hình được ước lượng từ dữ liệu.

Với tập huấn luyện:

\[
D_{train}=\{(x_i,y_i)\}_{i=1}^{n},
\]

thuật toán tìm tham số sao cho hàm mục tiêu được tối ưu:

\[
\boxed{
\hat\theta
=
\arg\min_{\theta}
\left[
\frac{1}{n}\sum_{i=1}^{n}
\ell(f(x_i;\theta),y_i)
\right]
}
\]

Đây là dạng empirical risk minimization đơn giản. Trong thực tế, hàm mục tiêu thường có thêm regularization hoặc các thành phần khác.

Sau khi fit, mô hình giữ lại \(\hat\theta\) để dự đoán trên dữ liệu mới.

### 2.2. Ví dụ hệ số hồi quy tuyến tính

Với mô hình:

\[
\hat y=\beta_0+\beta_1x_1+\beta_2x_2,
\]

các giá trị:

- \(\beta_0\): intercept.
- \(\beta_1,\beta_2\): hệ số của các đặc trưng.

được ước lượng từ cặp dữ liệu đầu vào và target. Khi thay đổi dữ liệu huấn luyện, các hệ số có thể thay đổi.

Người thiết kế không cần tự nhập từng hệ số. Thuật toán học chúng thông qua least squares, gradient descent hoặc phương pháp tối ưu khác.

### 2.3. Tham số có thể là một cấu trúc lớn

Không phải tham số nào cũng là một con số đơn lẻ.

Ví dụ:

- Mạng neural có hàng nghìn đến hàng tỷ trọng số và bias.
- Cây quyết định có cấu trúc nút, đặc trưng chia, ngưỡng chia và giá trị dự đoán ở lá.
- SVM có các support vectors (mẫu huấn luyện được chọn), hệ số đối ngẫu và intercept trong trạng thái mô hình đã fit.
- K-means có vector tâm của từng cụm.
- Gaussian Mixture Model có trọng số hỗn hợp, vector trung bình và ma trận hiệp phương sai của các thành phần.

Điểm chung là trạng thái được ước lượng từ dữ liệu trong quá trình fit.

### 2.4. Mô hình không tham số vẫn có trạng thái được học

Tên gọi *non-parametric model* không có nghĩa mô hình không học hoặc không lưu thông tin từ dữ liệu.

Ví dụ K-Nearest Neighbors (KNN) thường lưu các mẫu huấn luyện để tìm láng giềng khi dự đoán. Nó không học một vector hệ số cố định giống hồi quy tuyến tính, nhưng dữ liệu lưu trữ vẫn là trạng thái được tạo từ quá trình fit.

Vì vậy, cần phân biệt:

- Model parameters theo nghĩa chặt: tập tham số có kích thước hữu hạn.
- Fitted model state: toàn bộ trạng thái mô hình có được sau khi fit, có thể gồm dữ liệu lưu trữ hoặc cấu trúc đã học.

## 3. Siêu tham số là gì?

### 3.1. Định nghĩa

Siêu tham số là giá trị điều khiển cách mô hình được cấu hình hoặc cách thuật toán học tham số.

Ví dụ:

- Hệ số regularization.
- Độ sâu tối đa của cây.
- Số láng giềng K trong KNN.
- Số cụm K trong K-means.
- Số lớp và số neuron trong mạng neural.
- Learning rate và batch size.
- Số lượng cây trong Random Forest.
- Loại kernel và gamma trong SVM.

Thông thường, các giá trị này được đặt trước một lần fit và giữ cố định trong suốt lần fit đó. Ta có thể thử nhiều cấu hình và chọn cấu hình tốt nhất dựa trên validation hoặc cross-validation.

### 3.2. Siêu tham số điều khiển điều gì?

Có thể chia thành một số nhóm:

**Cấu trúc mô hình**

- Số tầng hoặc số neuron.
- Độ sâu tối đa của cây.
- Số cụm.
- Số chiều embedding.
- Số thành phần PCA giữ lại.

**Mức độ regularization**

- Hệ số L1/L2.
- Dropout rate.
- Minimum samples per leaf.
- Giới hạn độ phức tạp hoặc pruning.

**Thuật toán tối ưu**

- Learning rate.
- Batch size.
- Optimizer.
- Momentum.
- Số epoch tối đa.
- Tolerance hoặc tiêu chí dừng.

**Quy tắc tiền xử lý và biểu diễn**

- Chiến lược imputation.
- Loại scaler.
- Số feature được chọn.
- Bậc đa thức.
- Phương pháp mã hóa category.

Không phải mọi lựa chọn trong các nhóm này đều được gọi là siêu tham số trong mọi tài liệu. Một số là lựa chọn thiết kế hoặc cấu hình thực nghiệm. Điểm quan trọng là chúng được quyết định ở lớp ngoài của quá trình fit, không phải hệ số mà mô hình cơ sở trực tiếp ước lượng trong lần fit đó.

### 3.3. Siêu tham số cũng có thể được lựa chọn từ dữ liệu

Tên gọi “do người thiết lập” không có nghĩa con người phải tự đoán giá trị bằng tay.

Ta có thể dùng:

- Grid Search.
- Random Search.
- Bayesian Optimization.
- Successive Halving hoặc Hyperband.
- Tối ưu tiến hóa.
- Quy trình tuning thủ công có kiểm soát.

Các phương pháp này dùng kết quả validation để đề xuất cấu hình tiếp theo. Siêu tham số được lựa chọn dựa trên dữ liệu, nhưng vẫn là lựa chọn điều khiển quá trình fit chứ không phải hệ số nội tại được fit đồng thời như \(\theta\).

## 4. Phân biệt qua vòng lặp huấn luyện

### 4.1. Vòng lặp trong

Với một cấu hình siêu tham số \(h\), thuật toán huấn luyện tìm tham số:

\[
\hat\theta(h)
=
\arg\min_\theta
\mathcal{L}_{train}(\theta;h).
\]

Ở đây \(h\) có thể bao gồm regularization, cấu trúc mô hình và các thiết lập tối ưu.

Ví dụ, khi chọn Ridge với \(\lambda=1\), thuật toán tìm các hệ số \(\hat\beta\) phù hợp nhất với dữ liệu train dưới mức phạt đã định.

### 4.2. Vòng lặp ngoài

Sau khi fit, ta đánh giá mô hình với cấu hình \(h\) trên validation:

\[
Score_{val}(h)
=
\mathcal{M}
\left(
f_{\hat\theta(h)},D_{val}
\right).
\]

Quy trình tìm siêu tham số chọn:

\[
\boxed{
\hat h
=
\arg\max_{h\in\mathcal{H}}
Score_{val}(h)
}
\]

nếu metric càng cao càng tốt. Nếu dùng loss càng thấp càng tốt, ta tối thiểu hóa validation loss.

Vì vậy, có hai tầng:

1. Tầng trong: fit tham số mô hình từ train.
2. Tầng ngoài: đánh giá các mô hình đã fit để chọn siêu tham số.

### 4.3. Sơ đồ quy trình

~~~text
Dữ liệu
  |
  +--> Training data
  |       |
  |       +--> Chọn cấu hình siêu tham số h
  |       |
  |       +--> Fit mô hình --> Tham số theta_hat(h)
  |
  +--> Validation data
          |
          +--> Đánh giá mô hình theo h
                  |
                  +--> Chọn cấu hình tốt nhất h_hat
                          |
                          +--> Fit lại trên dữ liệu phát triển
                                  |
                                  +--> Đánh giá cuối trên test độc lập
~~~

Sơ đồ này là cách nhìn đơn giản. Trong cross-validation, tầng trong và ngoài có thể được lặp qua nhiều fold để ước lượng hiệu năng ổn định hơn.

## 5. Ví dụ theo từng họ mô hình

### 5.1. Hồi quy tuyến tính và Logistic Regression

Với Linear Regression:

| Tham số mô hình được học | Siêu tham số/cấu hình |
| --- | --- |
| Intercept và hệ số hồi quy | Có fit intercept hay không |
| Hệ số sau khi fit Ridge | Alpha hoặc lambda của regularization |
| Hệ số sau khi fit Elastic Net | Alpha và tỷ lệ L1/L2 |

Với Logistic Regression:

- Tham số: hệ số và intercept.
- Siêu tham số: C, penalty, solver, class_weight, tolerance và max_iter.

Trong scikit-learn, C là nghịch đảo cường độ regularization theo quy ước của estimator: C nhỏ thường tương ứng regularization mạnh hơn; C lớn thường tương ứng regularization yếu hơn.

Solver là lựa chọn thuật toán tối ưu, không phải hệ số được học. max_iter là giới hạn số vòng lặp; nếu mô hình chưa hội tụ, tăng max_iter có thể giúp solver hoàn tất nhưng không tự động làm mô hình khái quát tốt hơn.

### 5.2. Decision Tree

| Tham số/cấu trúc được học | Siêu tham số |
| --- | --- |
| Đặc trưng dùng tại mỗi nút | max_depth |
| Ngưỡng chia tại từng nút | min_samples_split |
| Cấu trúc cây và giá trị dự đoán ở lá | min_samples_leaf |
| Giá trị class distribution ở lá | criterion |
|  | ccp_alpha cho pruning |

Cây quyết định tìm đặc trưng và ngưỡng chia từ dữ liệu. max_depth giới hạn độ sâu cây; nó không chỉ định sẵn các ngưỡng chia.

Nếu max_depth quá lớn, cây có thể học các quy tắc rất cụ thể của train. Nếu quá nhỏ, cây có thể không đủ khả năng biểu diễn cấu trúc của dữ liệu.

### 5.3. Random Forest

- Tham số được học: cấu trúc và ngưỡng chia của từng cây, giá trị dự đoán tại lá.
- Siêu tham số: n_estimators, max_features, max_depth, min_samples_leaf, bootstrap và random_state.

n_estimators quy định số cây trong rừng. Tăng số cây thường làm dự đoán ổn định hơn đến một mức nào đó, nhưng làm tăng chi phí tính toán. Nó không phải số hệ số mà mỗi cây học.

### 5.4. Support Vector Machine

Với SVM:

- Trạng thái được học: các support vectors được chọn từ dữ liệu train, hệ số đối ngẫu và intercept. Các support vectors là mẫu dữ liệu được lưu/tham chiếu, không phải hệ số số học.
- Siêu tham số: C, kernel, gamma, degree và coef0 tùy loại kernel.

C điều khiển sự đánh đổi giữa biên rộng và mức phạt lỗi huấn luyện. Với RBF kernel, gamma điều khiển phạm vi ảnh hưởng của một mẫu.

Gamma lớn tạo vùng ảnh hưởng hẹp và biên quyết định linh hoạt hơn; gamma nhỏ tạo vùng ảnh hưởng rộng hơn. C và gamma thường cần được tìm kiếm cùng nhau vì tác động tương tác.

### 5.5. K-Nearest Neighbors

KNN là mô hình dựa trên láng giềng:

- Trạng thái sau fit: lưu các mẫu huấn luyện và nhãn tương ứng.
- Siêu tham số: n_neighbors, metric, weights, p và thuật toán tìm láng giềng.

K là số láng giềng dùng khi dự đoán. K nhỏ nhạy với nhiễu cục bộ; K lớn làm quyết định mượt hơn nhưng có thể xóa mất cấu trúc cục bộ.

### 5.6. K-means và Gaussian Mixture Model

Với K-means:

- Tham số được học: tọa độ tâm cụm.
- Siêu tham số: số cụm K, cách khởi tạo, n_init và max_iter.

Với Gaussian Mixture Model:

- Tham số được học: trọng số hỗn hợp, mean và covariance của từng thành phần.
- Siêu tham số: số thành phần, loại covariance, cách khởi tạo và tiêu chí dừng.

Số cụm K không phải tọa độ tâm cụm. K xác định số tâm mà thuật toán cần ước lượng.

### 5.7. Mạng neural

Với mạng neural:

**Tham số được học:**

- Weight matrices.
- Bias vectors.
- Embedding matrices.
- Các tham số của normalization layer có thể được học như scale và shift.

**Siêu tham số:**

- Số tầng và số neuron mỗi tầng.
- Learning rate.
- Batch size.
- Số epoch tối đa.
- Dropout rate.
- Weight decay.
- Optimizer và các thiết lập của optimizer.

Trọng số được cập nhật qua backpropagation và optimizer. Learning rate điều khiển độ lớn bước cập nhật, còn batch size điều khiển số mẫu dùng để ước lượng gradient mỗi bước.

## 6. Tham số được fit trong preprocessing

Một nguồn nhầm lẫn phổ biến là cho rằng mọi thứ trước mô hình đều là siêu tham số.

Trên thực tế, preprocessing cũng có thể học tham số từ dữ liệu train.

| Bước preprocessing | Trạng thái được fit từ train | Lựa chọn cấu hình |
| --- | --- | --- |
| StandardScaler | Mean và standard deviation | Chọn StandardScaler hay RobustScaler |
| SimpleImputer | Mean, median hoặc most frequent value | Chọn strategy |
| OneHotEncoder | Danh sách category được thấy | Cách xử lý category chưa thấy |
| PCA | Principal components và mean | n_components |
| Feature selection | Điểm số hoặc tập feature được chọn | k, scoring function |
| PolynomialFeatures | Không có hệ số dự đoán được fit theo target | degree và include_bias |

Ví dụ, StandardScaler tính:

\[
\mu_j=\frac{1}{n}\sum_{i=1}^{n}x_{ij}
\]

và:

\[
\sigma_j=
\sqrt{
\frac{1}{n}\sum_{i=1}^{n}(x_{ij}-\mu_j)^2
}.
\]

Mean và standard deviation được học từ train. Lựa chọn dùng StandardScaler là cấu hình preprocessing.

Các thống kê này không được tính lại từ validation/test trong quá trình dự đoán. Nếu fit scaler trên toàn bộ dữ liệu trước khi chia tập, thông tin phân phối của validation/test đã lọt vào quá trình huấn luyện.

## 7. Tham số và siêu tham số trong thực tế có thể nằm ở nhiều tầng

### 7.1. Hệ số regularization là siêu tham số, hệ số mô hình là tham số

Với Ridge:

\[
\boxed{
\hat\beta_\lambda
=
\arg\min_\beta
\left[
\sum_{i=1}^{n}(y_i-x_i^\top\beta)^2
+\lambda\|\beta\|_2^2
\right]
}
\]

- \(\lambda\): siêu tham số điều khiển cường độ regularization.
- \(\hat\beta_\lambda\): tham số được ước lượng khi đã cố định \(\lambda\).

Khi thay \(\lambda\), nghiệm \(\hat\beta_\lambda\) thay đổi. Mỗi cấu hình siêu tham số tạo ra một bài toán fit khác nhau.

### 7.2. Early stopping

Early stopping dừng huấn luyện khi metric validation không còn cải thiện.

Cần phân biệt:

- max_epochs hoặc max_iter: giới hạn được đặt trước.
- patience: số vòng chờ trước khi dừng.
- best_epoch: thời điểm được chọn dựa trên validation.
- Weights tại best_epoch: tham số mô hình được lưu để dự đoán.

best_epoch là kết quả của quy trình chọn dựa trên validation, không phải một trọng số nội tại của mô hình. Tuy nhiên, nó là một phần của fitted training procedure và cần được đánh giá bên trong quy trình validation, không được lựa chọn bằng test.

### 7.3. Threshold phân loại

Ngưỡng chuyển xác suất thành nhãn, ví dụ 0,5, là một quyết định của policy:

\[
\hat y=
\mathbb{1}(\hat p\geq t).
\]

Ngưỡng \(t\) không phải hệ số của classifier. Nó có thể được chọn trên validation theo chi phí false positive/false negative hoặc ràng buộc nghiệp vụ. Một số quy trình tuning gọi threshold là decision hyperparameter; cần nêu rõ nó thuộc tầng quyết định sau dự đoán.

### 7.4. Optimizer state không đồng nhất với model parameters

Một số optimizer lưu thêm trạng thái như moving average của gradient hoặc bình phương gradient. Đây là trạng thái phục vụ quá trình tối ưu, không nhất thiết là tham số dự đoán của mô hình.

Ví dụ Adam lưu các moment ước lượng để cập nhật weights. Learning rate và beta coefficients là thiết lập của optimizer; weights và bias là tham số mô hình.

## 8. Vì sao cần tìm siêu tham số?

### 8.1. Siêu tham số ảnh hưởng đến bias và variance

Cấu hình khác nhau có thể làm mô hình:

- Quá đơn giản và underfit.
- Quá linh hoạt và overfit.
- Tốn nhiều thời gian nhưng không cải thiện đáng kể.
- Nhạy với nhiễu hoặc mất cân bằng lớp.
- Không hội tụ trong giới hạn tính toán.

Ví dụ, cây quá nông có thể bỏ sót tương tác quan trọng; cây quá sâu có thể ghi nhớ các mẫu train. Tìm max_depth giúp chọn điểm cân bằng theo validation.

### 8.2. Không phải mọi siêu tham số đều cần tìm kiếm rộng

Một số tham số có thể lấy mặc định hợp lý. Tìm kiếm quá rộng có thể:

- Tốn thời gian.
- Tăng số lần nhìn vào validation.
- Dẫn đến overfit vào validation.
- Tạo ra cấu hình phức tạp nhưng lợi ích rất nhỏ.

Nên xác định phạm vi có căn cứ từ kiến thức thuật toán, scale dữ liệu và ngân sách tính toán.

### 8.3. Search space

Search space mô tả các giá trị hoặc phân phối mà thuật toán tìm kiếm được phép thử.

Ví dụ:

- C: log-uniform từ 0,001 đến 1000.
- max_depth: số nguyên từ 2 đến 20 hoặc None.
- min_samples_leaf: số nguyên hoặc tỷ lệ.
- learning_rate: log-uniform từ \(10^{-4}\) đến \(10^{-1}\).
- n_estimators: các số nguyên theo ngân sách tính toán.

Với siêu tham số có nhiều bậc độ lớn, tìm kiếm trên log scale thường hợp lý hơn bước tuyến tính.

## 9. Các phương pháp tìm siêu tham số

### 9.1. Manual Search

Người thực hiện dựa trên kiến thức và kết quả thử để điều chỉnh.

Ưu điểm:

- Dễ bắt đầu.
- Phù hợp khi ít siêu tham số.
- Giúp hiểu hành vi mô hình.

Hạn chế:

- Khó tái lập nếu không ghi cấu hình.
- Có thể bỏ sót vùng tốt.
- Dễ bị thiên kiến khi chọn theo một vài lần chạy.

### 9.2. Grid Search

Grid Search thử mọi tổ hợp trong lưới giá trị đã định.

Ví dụ:

\[
C\in\{0.1,1,10\},
\qquad
\gamma\in\{0.01,0.1,1\}.
\]

Có \(3\times3=9\) cấu hình.

Ưu điểm:

- Dễ hiểu và tái lập.
- Có thể kiểm tra toàn bộ lưới nhỏ.
- Thuận tiện khi số siêu tham số ít.

Hạn chế:

- Số tổ hợp tăng theo tích số giá trị mỗi chiều.
- Có thể lãng phí thử nghiệm ở vùng không hữu ích.
- Kết quả phụ thuộc lưới đã chọn.

### 9.3. Random Search

Random Search lấy ngẫu nhiên các cấu hình từ phân phối hoặc tập giá trị đã định.

Ưu điểm:

- Ngân sách thử nghiệm cố định.
- Có thể khám phá nhiều giá trị của các siêu tham số quan trọng.
- Thường hiệu quả hơn Grid Search khi chỉ một vài chiều thực sự quan trọng.

Hạn chế:

- Không bảo đảm thử vùng tốt.
- Cần thiết kế phân phối lấy mẫu hợp lý.
- Kết quả phụ thuộc seed và ngân sách.

### 9.4. Bayesian Optimization

Bayesian Optimization xây dựng surrogate model để ước lượng quan hệ giữa cấu hình siêu tham số và hiệu năng validation.

Một vòng lặp thường gồm:

1. Thử một số cấu hình ban đầu.
2. Fit surrogate model từ kết quả đã quan sát.
3. Dùng acquisition function chọn cấu hình tiếp theo.
4. Huấn luyện và đánh giá cấu hình mới.
5. Cập nhật surrogate model.
6. Lặp đến khi hết ngân sách.

Phương pháp này hữu ích khi mỗi lần huấn luyện đắt đỏ. Nó cần thiết kế search space, surrogate và acquisition function phù hợp.

### 9.5. Successive Halving và Hyperband

Các phương pháp này cấp ngân sách nhỏ cho nhiều cấu hình ban đầu, loại dần cấu hình yếu và cấp thêm tài nguyên cho cấu hình tốt hơn.

Tài nguyên có thể là:

- Số epoch.
- Số mẫu huấn luyện.
- Số cây hoặc vòng lặp.
- Thời gian chạy.

Chúng có thể tiết kiệm chi phí khi nhiều cấu hình có thể được đánh giá sơ bộ rẻ hơn đánh giá đầy đủ. Cần bảo đảm ngân sách nhỏ ban đầu vẫn đủ để phân biệt cấu hình.

## 10. Train, validation và test trong tìm siêu tham số

### 10.1. Vai trò từng tập

| Tập dữ liệu | Vai trò |
| --- | --- |
| Train | Ước lượng tham số mô hình |
| Validation | Chọn siêu tham số, mô hình và quyết định huấn luyện |
| Test | Đánh giá cuối cùng sau khi khóa quy trình |

Không dùng test để chọn C, max_depth, learning rate, số feature, threshold hoặc phương pháp preprocessing.

### 10.2. Vì sao không chọn siêu tham số bằng train score?

Một mô hình càng linh hoạt thường càng dễ giảm training loss. Nếu chỉ chọn cấu hình có train score tốt nhất, ta có thể chọn mô hình ghi nhớ dữ liệu.

Validation mô phỏng dữ liệu mới tốt hơn train, miễn là cách chia phù hợp với mục tiêu triển khai.

### 10.3. Cross-validation

K-fold cross-validation chia dữ liệu train thành K fold. Mỗi lần:

- Dùng K-1 fold để fit.
- Dùng fold còn lại để đánh giá.
- Lặp cho từng fold.
- Tổng hợp metric qua các fold.

Siêu tham số được chọn theo metric trung bình hoặc tiêu chí đã định. Stratified K-fold giữ tỷ lệ lớp gần nhau trong từng fold đối với phân loại.

Với dữ liệu có cấu trúc:

- GroupKFold hoặc StratifiedGroupKFold khi cần tách cá thể/nhóm.
- TimeSeriesSplit hoặc split theo thời gian cho chuỗi thời gian.
- Không dùng random K-fold nếu nó tạo leakage qua thời gian, người dùng hoặc phiên.

### 10.4. Nested cross-validation

Nếu muốn ước lượng hiệu năng của cả quy trình tìm siêu tham số, có thể dùng nested CV:

- Outer CV chia fold để đánh giá.
- Inner CV chỉ dùng outer-training fold để tìm siêu tham số.
- Fit cấu hình được chọn trên outer-training fold.
- Đánh giá trên outer-test fold.

Cách này giảm thiên lệch do dùng cùng một validation score vừa chọn cấu hình vừa báo cáo hiệu năng. Nested CV tốn tính toán hơn, nhưng hữu ích khi dữ liệu không đủ lớn để giữ một test set độc lập riêng.

## 11. Tránh data leakage khi tìm siêu tham số

### 11.1. Fit preprocessing trong từng fold

Sai lầm thường gặp:

1. Chuẩn hóa toàn bộ dữ liệu.
2. Chọn feature trên toàn bộ dữ liệu.
3. Sau đó mới chia train và validation.

Cách làm này để thông tin validation tham gia vào quá trình fit preprocessing và chọn feature.

Cách đúng là đặt preprocessing và estimator trong một Pipeline. Khi cross-validation chạy, từng fold tự fit scaler, imputer, encoder và feature selector trên phần training của fold.

### 11.2. Tách test trước khi tuning

Test chỉ nên được dùng sau khi:

- Search space đã xác định.
- Siêu tham số đã chọn.
- Quy trình preprocessing đã khóa.
- Phương pháp calibration/threshold nếu có đã chọn.
- Mô hình cuối đã được fit.

Nếu liên tục xem test score và điều chỉnh cấu hình, ta đã biến test thành validation.

### 11.3. Leakage theo thời gian và nhóm

Nếu nhiều mẫu của cùng một người xuất hiện ở cả train và validation, mô hình có thể tận dụng thông tin cá thể. Nếu dữ liệu chuỗi thời gian bị chia ngẫu nhiên, mô hình có thể học từ tương lai để dự đoán quá khứ.

Phải chọn splitter theo câu hỏi triển khai:

- Mẫu mới của cùng người dùng.
- Người dùng hoàn toàn mới.
- Thời điểm tương lai.
- Thiết bị hoặc nhóm chưa từng xuất hiện.

### 11.4. Tuning nhiều lần cũng có thể overfit validation

Dù không dùng test, việc thử hàng nghìn cấu hình và liên tục điều chỉnh search space theo cùng validation có thể khiến lựa chọn cuối cùng khớp với nhiễu của validation.

Biện pháp:

- Dùng cross-validation.
- Giới hạn số lần thử theo ngân sách.
- Giữ một test set cuối cùng.
- Dùng nested CV khi cần ước lượng không thiên lệch hơn cho toàn bộ quy trình lựa chọn.
- Ghi lại mọi lần thử, seed, metric và cấu hình.

## 12. Ví dụ Python với scikit-learn

Ví dụ sau dùng Logistic Regression và GridSearchCV. Pipeline gồm StandardScaler và classifier. Scaler được fit bên trong từng fold, còn C và class_weight được tìm bằng cross-validation trên train. Test được giữ riêng cho đánh giá cuối.

~~~python
from sklearn.datasets import make_classification
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, log_loss
from sklearn.model_selection import GridSearchCV, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

X, y = make_classification(
    n_samples=3000,
    n_features=20,
    n_informative=8,
    n_redundant=4,
    weights=[0.75, 0.25],
    random_state=17,
)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.25,
    stratify=y,
    random_state=23,
)

pipeline = Pipeline([
    ("scaler", StandardScaler()),
    ("classifier", LogisticRegression(max_iter=3000)),
])

param_grid = {
    "classifier__C": [0.01, 0.1, 1.0, 10.0, 100.0],
    "classifier__class_weight": [None, "balanced"],
}

search = GridSearchCV(
    estimator=pipeline,
    param_grid=param_grid,
    scoring="neg_log_loss",
    cv=5,
    refit=True,
    n_jobs=-1,
)

search.fit(X_train, y_train)

best_model = search.best_estimator_
probabilities = best_model.predict_proba(X_test)[:, 1]
predictions = best_model.predict(X_test)

print("Best hyperparameters:", search.best_params_)
print("Best CV log loss:", -search.best_score_)
print("Test log loss:", log_loss(y_test, probabilities))
print("Test accuracy:", accuracy_score(y_test, predictions))

# Các hệ số Logistic Regression là tham số được học từ dữ liệu.
fitted_classifier = best_model.named_steps["classifier"]
print("Learned coefficients:", fitted_classifier.coef_)
print("Learned intercept:", fitted_classifier.intercept_)

# Mean và scale của StandardScaler cũng được fit từ train.
fitted_scaler = best_model.named_steps["scaler"]
print("Scaler mean:", fitted_scaler.mean_)
print("Scaler scale:", fitted_scaler.scale_)
~~~

### 12.1. Đọc kết quả

- best_params_ là cấu hình siêu tham số được chọn theo cross-validation.
- best_score_ là điểm CV theo quy ước scoring; với neg_log_loss, cần đổi dấu để diễn giải thành log loss.
- coef_ và intercept_ là tham số Logistic Regression được fit.
- mean_ và scale_ là tham số preprocessing được fit trên dữ liệu train của estimator cuối.
- Test log loss và accuracy chỉ được tính sau khi search đã hoàn tất.

GridSearchCV với refit=True tự fit pipeline tốt nhất trên toàn bộ X_train sau khi chọn cấu hình. Vì vậy, best_model đã sẵn sàng để đánh giá trên test.

### 12.2. Thử RandomizedSearchCV

Khi search space rộng, có thể dùng RandomizedSearchCV:

~~~python
from scipy.stats import loguniform
from sklearn.model_selection import RandomizedSearchCV

random_search = RandomizedSearchCV(
    estimator=pipeline,
    param_distributions={
        "classifier__C": loguniform(1e-3, 1e3),
        "classifier__class_weight": [None, "balanced"],
    },
    n_iter=30,
    scoring="neg_log_loss",
    cv=5,
    refit=True,
    random_state=41,
    n_jobs=-1,
)

random_search.fit(X_train, y_train)
print(random_search.best_params_)
~~~

Random Search thử 30 cấu hình lấy từ phân phối đã khai báo. Nó không bảo đảm tìm được cấu hình tối ưu toàn cục; kết quả phụ thuộc phân phối và ngân sách.

## 13. Những lỗi thường gặp

| Sai lầm | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Gọi hệ số hồi quy là siêu tham số | Hệ số được ước lượng trong fit | Phân biệt beta với alpha/lambda |
| Gọi max_depth là tham số cây được học | Nó giới hạn cấu trúc cây trước khi fit | Xem ngưỡng chia và cấu trúc cây là trạng thái được học |
| Cho rằng siêu tham số luôn do người chọn thủ công | Search algorithm có thể tự đề xuất | Ghi rõ quy trình lựa chọn và metric |
| Chọn cấu hình theo train score | Khuyến khích overfit | Dùng validation hoặc CV |
| Dùng test để tuning | Test không còn độc lập | Giữ test cho đánh giá cuối |
| Fit scaler trước cross-validation | Leakage giữa các fold | Dùng Pipeline |
| Feature selection trên toàn bộ dữ liệu | Validation/test ảnh hưởng lựa chọn | Fit selector bên trong Pipeline |
| Dùng random split cho chuỗi thời gian | Có thể để tương lai lọt vào train | Dùng split theo thời gian |
| Tìm kiếm quá rộng không có căn cứ | Tốn ngân sách và dễ overfit validation | Thiết kế search space theo kiến thức và scale dữ liệu |
| So sánh cấu hình bằng các split khác nhau | Chênh lệch có thể do split | Dùng cùng folds hoặc seed phù hợp |
| Không lưu cấu hình và seed | Khó tái lập | Lưu kết quả search và môi trường |
| Nhầm threshold với classifier coefficient | Threshold thuộc tầng quyết định sau xác suất | Tách mô hình dự đoán khỏi policy |

## 14. Quy trình thực hành đề xuất

1. **Xác định mô hình:** chọn họ thuật toán phù hợp với mục tiêu.
2. **Liệt kê tham số được học:** xác định trạng thái mô hình sau fit gồm những gì.
3. **Liệt kê siêu tham số:** cấu trúc, regularization, optimizer và preprocessing.
4. **Chọn metric:** metric phải phản ánh mục tiêu và chi phí nghiệp vụ.
5. **Tách test:** giữ test độc lập trước khi tuning.
6. **Thiết kế validation:** chọn K-fold, stratified, group hoặc time split phù hợp.
7. **Tạo Pipeline:** đặt preprocessing và feature selection bên trong.
8. **Xây dựng search space:** giới hạn giá trị hợp lý và ghi rõ phân phối.
9. **Chọn phương pháp search:** Grid, Random, Bayesian hoặc successive halving theo ngân sách.
10. **Chạy tìm kiếm:** lưu cấu hình, seed, metric và thời gian.
11. **Kiểm tra ổn định:** xem chênh lệch giữa các fold và các lần chạy.
12. **Refit cấu hình tốt nhất:** huấn luyện trên toàn bộ dữ liệu phát triển.
13. **Đánh giá test:** chỉ thực hiện sau khi khóa cấu hình.
14. **Lưu artifact:** model, preprocessing, siêu tham số và phiên bản thư viện.
15. **Theo dõi:** giám sát drift và hiệu năng sau triển khai.

## 15. Bài tập tự luyện

### Bài 1 — Nhận diện tham số và siêu tham số

Một mô hình Ridge có các giá trị:

- Hệ số hồi quy: \(\beta_0,\beta_1,\ldots,\beta_d\).
- Alpha = 0,1.
- Solver = auto.
- Fit intercept = True.

Hãy phân loại từng giá trị thành tham số được học hay siêu tham số/cấu hình.

### Bài 2 — Decision Tree

Một cây quyết định có:

- Độ sâu thực tế sau fit là 7.
- max_depth được đặt là 10.
- Ngưỡng chia tại nút gốc là 2,35.
- min_samples_leaf = 5.

Giá trị nào được học từ dữ liệu, giá trị nào được đặt trước? Vì sao độ sâu thực tế có thể nhỏ hơn max_depth?

### Bài 3 — Vòng lặp trong và ngoài

Một nhóm thử 20 cấu hình C cho Logistic Regression. Với mỗi C, nhóm fit trên train và đánh giá trên validation.

1. Tham số mô hình được học ở bước nào?
2. Siêu tham số được chọn ở bước nào?
3. Vì sao không được dùng test để chọn C?

### Bài 4 — Preprocessing

Một Pipeline dùng StandardScaler, PCA và Logistic Regression.

1. Mean và standard deviation của scaler là gì?
2. Principal components là tham số được fit hay siêu tham số?
3. n_components và C thuộc nhóm nào?
4. Vì sao phải fit toàn bộ pipeline bên trong từng fold?

### Bài 5 — Thiết kế search

Một Random Forest có các lựa chọn:

- n_estimators: 100, 300, 500.
- max_depth: 5, 10, 20, None.
- min_samples_leaf: 1, 2, 5.

1. Grid Search có bao nhiêu cấu hình?
2. Nếu chỉ có ngân sách 15 lần thử, phương pháp nào có thể phù hợp hơn?
3. Metric và cách chia fold nên được chọn dựa trên điều gì?

### Đáp án tự đối chiếu

**Bài 1:** Các beta là tham số được học. Alpha là siêu tham số regularization. Solver và fit_intercept là cấu hình thuật toán/mô hình được đặt trước, thường được xử lý như siêu tham số khi so sánh cấu hình.

**Bài 2:** Độ sâu thực tế 7 và ngưỡng chia 2,35 được xác định từ dữ liệu. max_depth=10 và min_samples_leaf=5 được đặt trước. Cây có thể dừng sớm nếu không còn split cải thiện criterion hoặc không thỏa điều kiện chia.

**Bài 3:** Với mỗi C, tham số hệ số được fit trên train. Validation score được dùng để chọn C. Test không được dùng vì việc chọn C sẽ làm test tham gia vào lựa chọn mô hình và gây đánh giá lạc quan.

**Bài 4:** Mean và standard deviation là thống kê được fit từ train. Principal components là thành phần được fit từ ma trận dữ liệu train. n_components và C là siêu tham số. Fit pipeline trong từng fold để validation không ảnh hưởng scaler, PCA hoặc hệ số mô hình.

**Bài 5:** Có \(3\times4\times3=36\) cấu hình. Random Search hoặc successive halving có thể phù hợp với ngân sách 15 lần thử. Metric phải gắn với mục tiêu, còn splitter phải phản ánh dữ liệu IID, nhóm hay thời gian.

## 16. Bảng ghi nhớ

| Khái niệm | Ý chính |
| --- | --- |
| **Model parameter** | Giá trị hoặc trạng thái mô hình được ước lượng từ dữ liệu trong quá trình fit. |
| **Hyperparameter** | Cấu hình điều khiển cấu trúc mô hình hoặc quy trình học. |
| **Fitted model state** | Toàn bộ trạng thái mô hình có được sau fit, kể cả dữ liệu lưu trong mô hình non-parametric. |
| **Regularization strength** | Siêu tham số điều khiển mức phạt độ phức tạp. |
| **Training objective** | Hàm mục tiêu mà thuật toán tối ưu để tìm tham số. |
| **Validation** | Dữ liệu dùng chọn siêu tham số và quy trình. |
| **Cross-validation** | Lặp đánh giá trên nhiều fold để chọn cấu hình ổn định hơn. |
| **Nested CV** | Tách vòng tìm siêu tham số và vòng đánh giá hiệu năng. |
| **Grid Search** | Thử mọi tổ hợp trong lưới cấu hình. |
| **Random Search** | Lấy mẫu ngẫu nhiên cấu hình từ search space. |
| **Bayesian Optimization** | Dùng surrogate và acquisition function để chọn lần thử tiếp theo. |
| **Pipeline** | Gói preprocessing và estimator để fit đúng bên trong từng fold. |
| **Data leakage** | Thông tin ngoài phạm vi train lọt vào quá trình fit hoặc chọn cấu hình. |
| **Decision threshold** | Ngưỡng chuyển xác suất thành hành động/nhãn, thuộc tầng quyết định. |

**Kết luận:** Tham số mô hình là những giá trị hoặc trạng thái được thuật toán ước lượng từ dữ liệu khi fit; siêu tham số điều khiển cấu trúc và quy trình học, được chọn bằng thiết kế hoặc tìm kiếm trên validation. Một cấu hình siêu tham số khác có thể tạo ra bộ tham số mô hình khác. Để chọn cấu hình đáng tin, cần dùng validation hoặc cross-validation phù hợp, đặt preprocessing trong Pipeline, giữ test độc lập và ghi lại đầy đủ quy trình tìm kiếm.
