# Thiết kế grid search, random search và Bayesian optimization

Một mô hình có thể có nhiều siêu tham số: learning rate, batch size, số lớp ẩn, số neuron, weight decay, dropout, kích thước embedding, độ sâu mạng hoặc lựa chọn optimizer. Chọn một cấu hình tốt bằng cách thử ngẫu nhiên vài giá trị rồi giữ kết quả cao nhất thường khó tái lập và dễ lãng phí ngân sách. **Hyperparameter optimization (HPO)** là quá trình xác định có hệ thống không gian tìm kiếm, ngân sách thử nghiệm, cách đánh giá và quy tắc chọn cấu hình.

Ba phương pháp phổ biến là **grid search**, **random search** và **Bayesian optimization**. Grid search thử các tổ hợp đã liệt kê; random search lấy mẫu các cấu hình từ phân phối xác định; Bayesian optimization dùng kết quả các lần thử trước để chọn cấu hình tiếp theo có triển vọng. Không phương pháp nào luôn tốt nhất: lựa chọn phụ thuộc số chiều, kiểu siêu tham số, chi phí mỗi lần huấn luyện, độ nhiễu của metric và khả năng chạy song song.

Trong module **AI_DEEP_LEARNING**, quy trình này áp dụng cho mạng nơ-ron xử lý ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị. HPO chỉ có ý nghĩa khi các trial được đánh giá theo một giao thức công bằng: cùng dữ liệu, cùng quy tắc chia tập, không rò rỉ validation/test và có ngân sách đủ rõ để so sánh.

Sau bài học, người học có thể:

- Phân biệt tham số mô hình, siêu tham số và mục tiêu tối ưu trong HPO.
- Tính kích thước grid và giải thích vì sao random search thường hiệu quả hơn trong không gian nhiều chiều.
- Mô tả surrogate model và acquisition function trong Bayesian optimization.
- Thiết kế search space liên tục, rời rạc, phân loại, log-scale và có điều kiện.
- Tổ chức validation/CV, nested cross-validation, early stopping và pruning để sử dụng ngân sách hợp lý.
- Thực hiện grid search, random search và Bayesian optimization bằng scikit-learn/Optuna.
- So sánh kết quả theo cùng ngân sách, kiểm soát randomness và báo cáo cấu hình tốt nhất có thể tái lập.

## 1. Bài toán hyperparameter optimization

### 1.1. Tham số mô hình và siêu tham số

**Tham số mô hình** được học trực tiếp từ dữ liệu trong quá trình huấn luyện, ví dụ trọng số \(W\), bias \(b\), embedding và các tham số normalization. **Siêu tham số** được người thiết kế hoặc quy trình HPO lựa chọn, ví dụ:

- Learning rate và lịch learning rate.
- Batch size, số epoch tối đa, gradient accumulation.
- Số lớp, chiều rộng lớp, kernel size, số attention heads.
- Dropout, weight decay, label smoothing.
- Optimizer, momentum, Adam betas.
- Kích thước cửa sổ, độ dài chuỗi, chiến lược pooling.

Một số giá trị nằm ở ranh giới giữa hai nhóm tùy cách mô hình hóa: chẳng hạn số epoch tối đa là cấu hình huấn luyện, còn epoch được chọn bằng early stopping là kết quả của quá trình đánh giá. Khi xây dựng HPO, cần xác định rõ giá trị nào được lấy mẫu, giá trị nào được học từ dữ liệu và giá trị nào được quyết định bởi quy trình dừng.

### 1.2. Hàm mục tiêu

Gọi \(\boldsymbol{\lambda}\) là vector siêu tham số, \(A(\boldsymbol{\lambda},D_{\mathrm{train}})\) là thuật toán huấn luyện và \(\theta^*(\boldsymbol{\lambda})\) là tham số mô hình thu được. Ta muốn chọn cấu hình tối ưu trên validation:

\[
\boxed{
\boldsymbol{\lambda}^{*}
=\arg\min_{\boldsymbol{\lambda}\in\Lambda}
\mathcal{J}_{\mathrm{val}}\!\left(
\theta^*(\boldsymbol{\lambda})\right)
}
\]

hoặc \(\arg\max\) nếu mục tiêu là metric càng cao càng tốt. \(\Lambda\) là **search space** đã xác định. Một trial là một lần đánh giá một cấu hình cụ thể; mỗi trial có thể bao gồm huấn luyện, validation, lưu metric và trạng thái.

Ví dụ, nếu chọn learning rate và weight decay:

\[
\boldsymbol{\lambda}=(\eta,\lambda_{\mathrm{wd}}),\qquad
\eta\in[10^{-5},10^{-2}],\quad
\lambda_{\mathrm{wd}}\in[10^{-6},10^{-1}].
\]

Hai tham số có thang đo theo cấp số nhân, nên lấy mẫu đều trên thang tuyến tính có thể dồn quá nhiều trial vào vùng lớn. Thường nên chọn log-uniform để phân bổ hợp lý theo bậc độ lớn.

### 1.3. Mục tiêu thực tế có nhiễu và chi phí

Metric validation không phải lúc nào cũng là một hàm xác định hoàn toàn. Nó có thể thay đổi theo seed, cách chia fold, thứ tự batch, augmentation và thuật toán tăng tốc. Có thể mô hình hóa kết quả trial:

\[
y(\boldsymbol{\lambda})
=f(\boldsymbol{\lambda})+\varepsilon,
\]

trong đó \(f\) là hiệu năng kỳ vọng và \(\varepsilon\) là nhiễu thực nghiệm. Một cấu hình có validation score cao nhất trong một lần chạy chưa chắc có hiệu năng kỳ vọng cao nhất.

Ngoài metric, cần quan tâm:

- Thời gian huấn luyện và thời gian suy luận.
- Bộ nhớ GPU/CPU và mức sử dụng tài nguyên.
- Số tham số, kích thước artifact và độ trễ.
- Độ ổn định giữa các seed hoặc fold.
- Ràng buộc vận hành như throughput, latency hoặc năng lượng.

HPO một mục tiêu thường tối ưu metric validation. Nếu cần cân bằng chất lượng và chi phí, có thể định nghĩa một mục tiêu tổng hợp hoặc dùng tối ưu đa mục tiêu để tìm tập nghiệm Pareto. Không nên chọn cấu hình chỉ vì một metric tăng rất nhỏ nhưng vi phạm giới hạn triển khai.

## 2. Thiết kế search space trước khi chọn thuật toán

Search space là quyết định có ảnh hưởng lớn đến kết quả. Một thuật toán tìm kiếm tốt cũng không thể tìm được cấu hình phù hợp nếu miền tìm kiếm loại trừ vùng có ích hoặc chứa quá nhiều lựa chọn không hợp lệ.

### 2.1. Các kiểu siêu tham số

| Kiểu | Ví dụ | Cách biểu diễn |
| --- | --- | --- |
| Liên tục | Learning rate, dropout, weight decay | Khoảng \([a,b]\), uniform hoặc log-uniform |
| Số nguyên | Số lớp, hidden units, batch size | Khoảng nguyên hoặc tập giá trị rời rạc |
| Phân loại | Optimizer, activation, scheduler | Danh sách lựa chọn |
| Có điều kiện | Momentum chỉ có ý nghĩa với SGD; số heads phụ thuộc embedding dimension | Nhánh search space theo lựa chọn cha |
| Cấu trúc | Danh sách độ rộng các lớp ẩn, số stage | Tuple/list hoặc tham số cấu hình có cấu trúc |

Ví dụ một search space nhỏ:

~~~python
search_space = {
    "learning_rate": (1e-5, 1e-2),  # log-uniform
    "weight_decay": (1e-6, 1e-1),   # log-uniform
    "dropout": (0.0, 0.5),          # uniform
    "hidden_dim": [64, 128, 256, 512],
    "optimizer": ["AdamW", "SGD"],
}
~~~

Nếu chọn optimizer là SGD, có thể cần thêm momentum; nếu chọn AdamW, cần beta1/beta2 thay vì momentum theo nghĩa SGD. Không nên lấy mẫu mọi tham số độc lập rồi tạo nhiều cấu hình vô nghĩa. Dùng **conditional search space** để chỉ lấy những siêu tham số có liên quan.

### 2.2. Chọn thang đo phù hợp

**Uniform tuyến tính** phù hợp khi các giá trị trong khoảng có ý nghĩa gần tương đương về khoảng cách, ví dụ dropout từ 0 đến 0.5:

\[
\lambda\sim\mathcal{U}(0,0.5).
\]

**Log-uniform** phù hợp khi các cấp độ lớn nhỏ quan trọng hơn chênh lệch tuyệt đối:

\[
\log_{10}\eta\sim\mathcal{U}(-5,-2)
\quad\Longleftrightarrow\quad
\eta\in[10^{-5},10^{-2}].
\]

Với số nguyên hoặc lựa chọn phân loại, lấy mẫu từ tập hợp hợp lệ. Khi số heads phải chia hết embedding dimension, tạo search space chỉ chứa các cặp hợp lệ thay vì xử lý lỗi sau khi trial đã chạy.

### 2.3. Giới hạn và loại bỏ cấu hình không hợp lệ

Một cấu hình có thể không khả thi vì:

- Mô hình vượt quá bộ nhớ thiết bị.
- Số attention heads không chia hết hidden dimension.
- Kernel/stride tạo kích thước tensor không hợp lệ.
- Batch size quá nhỏ đối với BatchNorm hoặc quá lớn đối với GPU.
- Một optimizer không hỗ trợ tham số được lấy mẫu.
- Độ dài chuỗi vượt giới hạn encoder hoặc memory.

Có thể đặt điều kiện hợp lệ trước khi chạy, trả về trạng thái trial bị prune/fail nếu không khả thi, hoặc xây search space tránh cấu hình đó. Ghi rõ lý do trial bị loại; không âm thầm bỏ những trial thất bại vì điều đó có thể làm sai lệch báo cáo.

### 2.4. Bắt đầu từ miền nhỏ có căn cứ

Không cần tìm mọi thứ cùng lúc. Có thể theo thứ tự:

1. Xác định baseline và giao thức đánh giá.
2. Tìm learning rate và weight decay trong khoảng hợp lý.
3. Điều chỉnh batch size, độ rộng/độ sâu và dropout.
4. Sau đó mới so sánh optimizer, scheduler hoặc các lựa chọn kiến trúc.

Đây không phải quy tắc cố định cho mọi bài toán. Nếu kiến trúc là câu hỏi nghiên cứu chính, có thể đặt kiến trúc làm biến tìm kiếm ngay từ đầu, nhưng cần có ngân sách đủ để so sánh.

## 3. Grid search: duyệt mọi tổ hợp đã định nghĩa

### 3.1. Nguyên lý và số lượng trial

Grid search xác định một tập giá trị cho mỗi siêu tham số rồi thử tất cả tổ hợp Cartesian product. Nếu tham số thứ \(j\) có \(k_j\) giá trị, tổng số cấu hình là:

\[
\boxed{N_{\mathrm{grid}}=\prod_{j=1}^{d}k_j.}
\]

Ví dụ:

| Siêu tham số | Giá trị |
| --- | --- |
| Learning rate | \(10^{-3}, 3\cdot10^{-4}, 10^{-4}\) |
| Weight decay | \(0,10^{-4},10^{-3},10^{-2}\) |
| Hidden dimension | \(64,128,256\) |

Số trial là \(3\cdot4\cdot3=\boxed{36}\). Nếu mỗi trial mất 20 phút và chạy tuần tự, thời gian lý tưởng là 12 giờ, chưa tính overhead, lỗi và thời gian lưu checkpoint.

### 3.2. Ưu điểm và hạn chế

**Ưu điểm**

- Dễ giải thích, triển khai và tái lập.
- Dễ kiểm tra toàn bộ tổ hợp trong một grid nhỏ.
- Thuận tiện khi muốn lập bảng so sánh có cấu trúc.
- Có thể chạy song song các cấu hình độc lập.

**Hạn chế**

- Số tổ hợp tăng theo tích số lựa chọn; thêm một tham số làm ngân sách tăng nhanh.
- Kết quả phụ thuộc các giá trị lưới đã chọn; nghiệm tốt có thể nằm giữa hai điểm grid.
- Nhiều chiều có thể không quan trọng nhưng vẫn tiêu tốn trial.
- Không tận dụng thông tin rằng một vùng search space đã cho kết quả tốt hoặc xấu.

Grid search phù hợp khi số tham số ít, mỗi tham số có rất ít giá trị có ý nghĩa, hoặc khi cần đánh giá có hệ thống một bảng cấu hình nhỏ. Với learning rate hoặc weight decay trên nhiều cấp độ, grid tuyến tính thường không phải lựa chọn tốt.

### 3.3. Grid search trong scikit-learn

Ví dụ dùng Logistic Regression trong một pipeline chuẩn hóa. `GridSearchCV` tự fit scaler bên trong từng fold, giúp tránh rò rỉ thống kê giữa train và validation fold:

~~~python
import numpy as np
from sklearn.datasets import make_classification
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

X, y = make_classification(
    n_samples=1200,
    n_features=20,
    n_informative=8,
    weights=[0.7, 0.3],
    random_state=42,
)

pipeline = Pipeline([
    ("scale", StandardScaler()),
    ("model", LogisticRegression(max_iter=2000)),
])
param_grid = {
    "model__C": [0.01, 0.1, 1.0, 10.0],
    "model__class_weight": [None, "balanced"],
}
cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)

search = GridSearchCV(
    estimator=pipeline,
    param_grid=param_grid,
    scoring="average_precision",
    cv=cv,
    n_jobs=-1,
    refit=True,
    return_train_score=True,
)
search.fit(X, y)

print("Số cấu hình:", len(search.cv_results_["params"]))
print("Best params:", search.best_params_)
print("Best CV average precision:", search.best_score_)
best_model = search.best_estimator_
~~~

Trong ví dụ này có \(4\times2=8\) cấu hình và mỗi cấu hình được đánh giá qua 5 folds. `best_score_` là điểm cross-validation tốt nhất dùng để chọn cấu hình, **không phải** kết quả test độc lập. Pipeline `refit=True` sẽ fit estimator tốt nhất trên toàn bộ dữ liệu truyền vào `search.fit`; trong một giao thức nghiêm ngặt, dữ liệu truyền vào đây là phần train của outer split, còn outer test giữ riêng.

## 4. Random search: lấy mẫu từ phân phối

### 4.1. Nguyên lý

Random search lấy ngẫu nhiên \(N\) cấu hình từ search space đã định nghĩa, thay vì duyệt toàn bộ tổ hợp. Với mỗi trial:

\[
\boldsymbol{\lambda}^{(t)}\sim p(\boldsymbol{\lambda}),
\qquad t=1,\ldots,N.
\]

Phân phối \(p\) quyết định vùng nào được lấy mẫu nhiều hơn. Có thể dùng uniform, log-uniform, categorical hoặc phân phối tùy biến. Khi search space có nhiều chiều nhưng chỉ một số ít siêu tham số ảnh hưởng mạnh, random search thường dành nhiều lần thử hơn cho các giá trị khác nhau của những chiều quan trọng, trong khi grid search tốn trial lặp lại trên các chiều ít ảnh hưởng.

### 4.2. Vì sao random search có thể hiệu quả hơn grid?

Giả sử có \(d\) siêu tham số, nhưng hiệu năng chủ yếu phụ thuộc \(k\) chiều, với \(k\ll d\). Grid search chia ngân sách đều theo từng chiều; mỗi giá trị của chiều ít quan trọng vẫn tạo thêm tổ hợp. Random search lấy mẫu độc lập, nên trong cùng ngân sách có thể khám phá nhiều giá trị khác nhau trên các chiều quan trọng.

Nếu một vùng tốt chiếm tỷ lệ \(q\) trong phân phối lấy mẫu, xác suất sau \(N\) trial có ít nhất một lần rơi vào vùng đó là:

\[
\boxed{P(\text{ít nhất một lần trúng})=1-(1-q)^N.}
\]

Ví dụ nếu vùng tốt chiếm 10% search space và chạy 20 trial:

\[
1-(1-0.1)^{20}\approx\boxed{0.8784}.
\]

Xác suất này phụ thuộc phân phối lấy mẫu và định nghĩa “vùng tốt”; nó không bảo đảm trial tìm được cấu hình tối ưu hoặc mô hình có kết quả tổng quát hóa tốt. Nếu phân phối đặt rất ít xác suất vào vùng hữu ích, random search vẫn có thể bỏ lỡ.

### 4.3. Random search trong scikit-learn

`RandomizedSearchCV` nhận phân phối cho tham số liên tục và danh sách cho tham số rời rạc:

~~~python
from scipy.stats import loguniform, uniform
from sklearn.datasets import make_classification
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import RandomizedSearchCV, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

X, y = make_classification(
    n_samples=1200,
    n_features=20,
    n_informative=8,
    weights=[0.7, 0.3],
    random_state=42,
)

pipeline = Pipeline([
    ("scale", StandardScaler()),
    ("model", LogisticRegression(max_iter=2000)),
])
param_distributions = {
    "model__C": loguniform(1e-3, 1e2),
    "model__class_weight": [None, "balanced"],
}
cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)

search = RandomizedSearchCV(
    estimator=pipeline,
    param_distributions=param_distributions,
    n_iter=30,
    scoring="average_precision",
    cv=cv,
    n_jobs=-1,
    random_state=42,
    refit=True,
)
search.fit(X, y)

print("Số trial:", len(search.cv_results_["params"]))
print("Best params:", search.best_params_)
print("Best CV average precision:", search.best_score_)
~~~

`loguniform(1e-3, 1e2)` lấy mẫu trên thang log từ \(10^{-3}\) đến \(10^2\), còn `n_iter=30` giới hạn số cấu hình. Mỗi cấu hình vẫn chạy 5 folds nên tổng số lần fit mô hình là \(30\times5=150\). Đặt `random_state` giúp tái lập chuỗi lấy mẫu; không có nghĩa toàn bộ quá trình huấn luyện đã xác định trên mọi phần cứng.

### 4.4. Khi nào random search phù hợp?

Random search là lựa chọn tốt khi:

- Cần baseline HPO đơn giản, dễ chạy song song.
- Search space có nhiều chiều hoặc chứa nhiều tham số ít quan trọng.
- Chưa có dữ liệu lịch sử để xây surrogate model.
- Mỗi trial tương đối rẻ và có thể cấp một ngân sách trial cố định.
- Muốn tạo các trial khởi động (*initial design*) cho Bayesian optimization.

Nhược điểm là các trial không học hỏi lẫn nhau: một vùng đã thử nhiều lần nhưng cho kết quả kém vẫn có thể tiếp tục được lấy mẫu. Trong không gian rất rộng, phân phối lấy mẫu không hợp lý cũng làm lãng phí ngân sách. Có thể kết hợp random search ban đầu với Bayesian optimization sau khi có đủ quan sát.

## 5. Bayesian optimization: dùng kết quả trước để chọn trial tiếp

### 5.1. Ý tưởng tuần tự

Bayesian optimization (BO) là phương pháp tối ưu hàm hộp đen khi mỗi lần đánh giá tốn kém và ta không có gradient đáng tin cậy của metric theo siêu tham số. Thay vì chọn mọi cấu hình trước, BO lặp lại:

1. Chọn một số cấu hình khởi đầu và đo hiệu năng.
2. Fit **surrogate model** mô tả hàm mục tiêu dựa trên các quan sát.
3. Dùng **acquisition function** để đánh giá cấu hình nào đáng thử tiếp.
4. Chạy trial mới, bổ sung kết quả vào dữ liệu quan sát.
5. Cập nhật surrogate và tiếp tục đến khi hết ngân sách.

~~~mermaid
flowchart TD
    A["Search space + dữ liệu trial ban đầu"] --> B["Fit surrogate model"]
    B --> C["Tính acquisition function"]
    C --> D["Chọn cấu hình tiếp theo"]
    D --> E["Huấn luyện và đánh giá trial"]
    E --> F["Bổ sung metric vào lịch sử"]
    F --> G{"Còn ngân sách?"}
    G -->|Có| B
    G -->|Không| H["Chọn cấu hình theo validation"]
~~~

Surrogate không cần dự đoán chính xác toàn bộ hàm mục tiêu. Nó cần cung cấp ước lượng về giá trị và/hoặc độ bất định đủ hữu ích để ưu tiên những lần thử tiếp theo.

### 5.2. Gaussian Process làm surrogate

Một surrogate kinh điển là Gaussian Process (GP). Với tập quan sát \(\mathcal{H}_t=\{(\boldsymbol{\lambda}_i,y_i)\}_{i=1}^{t}\), GP mô hình hóa:

\[
f(\boldsymbol{\lambda})\mid\mathcal{H}_t
\sim\mathcal{GP}\!\left(
m_t(\boldsymbol{\lambda}),
k_t(\boldsymbol{\lambda},\boldsymbol{\lambda}')
\right),
\]

trong đó \(m_t\) là trung bình hậu nghiệm, \(k_t\) là covariance/kernel hậu nghiệm. Ở một điểm chưa thử, GP cho:

- **Mean dự đoán** \(\mu_t(\boldsymbol{\lambda})\): hiệu năng dự đoán.
- **Độ lệch chuẩn** \(\sigma_t(\boldsymbol{\lambda})\): mức không chắc chắn.

Kernel xác định mức độ tương đồng giữa hai cấu hình. Kernel RBF thường giả định hàm mục tiêu thay đổi tương đối trơn; kernel Matérn cho phép độ gồ ghề khác. GP có ưu điểm mô hình hóa uncertainty rõ ràng khi số chiều và số trial vừa phải, nhưng có thể tốn chi phí tính toán khi số quan sát lớn, khó xử lý không gian categorical/conditional phức tạp và nhạy với cách scale biến.

Với siêu tham số liên tục có nhiều cấp độ lớn nhỏ, thường biến đổi log trước khi đưa vào surrogate. Các tham số phân loại cần cách mã hóa/kernel thích hợp; không nên gán số nguyên tùy ý cho optimizer name rồi giả định khoảng cách số có ý nghĩa.

### 5.3. Acquisition function: cân bằng khai thác và khám phá

Acquisition function chọn nơi đáng đánh giá tiếp theo dựa trên dự đoán và uncertainty. Với bài toán **minimize**, gọi \(f_{\min}\) là kết quả tốt nhất đã quan sát.

**Probability of Improvement (PI)** đo xác suất cải thiện hơn mức tốt nhất hiện tại một khoảng \(\xi\):

\[
\operatorname{PI}(\boldsymbol{\lambda})
=\Phi\!\left(
\frac{f_{\min}-\mu(\boldsymbol{\lambda})-\xi}
{\sigma(\boldsymbol{\lambda})}
\right),
\]

trong đó \(\Phi\) là CDF chuẩn tắc. PI có thể ưu tiên nơi có xác suất cải thiện cao nhưng đôi khi xem nhẹ quy mô cải thiện.

**Expected Improvement (EI)** tính kỳ vọng của phần cải thiện dương:

\[
\operatorname{EI}(\boldsymbol{\lambda})
=\mathbb{E}\left[
\max\{f_{\min}-f(\boldsymbol{\lambda})-\xi,0\}
\right].
\]

Với giả định dự đoán Gaussian và \(\sigma>0\), đặt \(z=(f_{\min}-\mu-\xi)/\sigma\), ta có:

\[
\operatorname{EI}
=(f_{\min}-\mu-\xi)\Phi(z)
+\sigma\phi(z),
\]

trong đó \(\phi\) là mật độ chuẩn tắc. EI cân bằng giữa mean tốt và uncertainty lớn.

**Upper Confidence Bound (UCB)** thường được viết cho bài toán maximize:

\[
\operatorname{UCB}(\boldsymbol{\lambda})
=\mu(\boldsymbol{\lambda})
+\kappa\sigma(\boldsymbol{\lambda}),
\]

với \(\kappa\) điều khiển mức khám phá. Với bài toán minimize có thể dùng Lower Confidence Bound:

\[
\operatorname{LCB}(\boldsymbol{\lambda})
=\mu(\boldsymbol{\lambda})
-\kappa\sigma(\boldsymbol{\lambda}),
\]

và chọn điểm có LCB nhỏ nhất. \(\kappa\) lớn khuyến khích khám phá vùng không chắc chắn; \(\kappa\) nhỏ thiên về khai thác vùng có mean dự đoán tốt.

### 5.4. Khám phá và khai thác

Hai mục tiêu cạnh tranh:

- **Khai thác (exploitation):** thử gần vùng surrogate dự đoán có metric tốt.
- **Khám phá (exploration):** thử vùng có uncertainty lớn để học thêm về hàm mục tiêu.

Nếu chỉ khai thác, BO có thể mắc kẹt quanh một vùng tốt cục bộ; nếu chỉ khám phá, nó gần như trở thành random search có mô hình. Acquisition function tạo cân bằng dựa trên lịch sử quan sát và tham số điều khiển.

Không nên diễn giải uncertainty của surrogate là độ bất định thống kê đầy đủ của metric thực nghiệm nếu các trial có noise, seed khác nhau, validation split khác nhau hoặc surrogate chưa được hiệu chỉnh. Cần giữ giao thức đo nhất quán và có thể lặp lại một số cấu hình để ước lượng noise.

### 5.5. Surrogate khác: TPE và các phương pháp dựa trên cây

Trong HPO thực tế, không phải lúc nào GP cũng là lựa chọn tốt. **Tree-structured Parzen Estimator (TPE)** mô hình hóa phân phối của siêu tham số ở nhóm trial tốt và nhóm trial còn lại, rồi ưu tiên cấu hình có tỷ số mật độ phù hợp. TPE thường thuận tiện với:

- Không gian categorical và conditional.
- Các tham số rời rạc hoặc cấu trúc.
- Search space nhiều nhánh, như optimizer khác nhau có tham số riêng.
- Số trial tăng dần và chi phí surrogate cần giữ vừa phải.

Các công cụ như Optuna cung cấp sampler TPE, random sampler và nhiều cơ chế pruning. Dùng TPE không có nghĩa acquisition function hoặc mô hình xác suất giống GP; đây là cách xây mô hình đề xuất trial khác.

### 5.6. So sánh ba chiến lược

| Tiêu chí | Grid search | Random search | Bayesian optimization |
| --- | --- | --- | --- |
| Cách chọn trial | Duyệt mọi tổ hợp trong grid | Lấy mẫu độc lập từ phân phối | Dùng lịch sử trial để đề xuất cấu hình mới |
| Sử dụng kết quả cũ | Không | Không | Có, qua surrogate và acquisition/sampler |
| Không gian nhiều chiều | Dễ bùng nổ số tổ hợp | Thường linh hoạt hơn grid | Có thể hiệu quả nếu surrogate phù hợp, nhưng khó khi chiều rất cao |
| Biến categorical/conditional | Dùng grid rời rạc, dễ tạo nhiều tổ hợp | Lấy mẫu từ danh sách/nhánh | TPE thường thuận tiện; GP cần mã hóa/kernel phù hợp |
| Chạy song song | Dễ | Rất dễ | Có thể chạy batch/parallel, nhưng trial tuần tự tận dụng lịch sử tốt hơn |
| Chi phí thiết lập | Thấp | Thấp | Cao hơn do cần sampler/surrogate và quản lý trial |
| Phù hợp | Không gian nhỏ, cần duyệt đầy đủ | Baseline HPO, ngân sách cố định, nhiều chiều | Trial đắt đỏ, cần tận dụng kết quả đã quan sát |
| Rủi ro chính | Tốn kém, phụ thuộc lưới | Lấy mẫu kém nếu phân phối sai | Surrogate học sai do noise/search space hoặc khám phá chưa đủ |

Một chiến lược thực tế thường là **random search làm baseline hoặc khởi tạo**, sau đó thử Bayesian optimization khi mỗi trial tốn kém và có đủ lịch sử để học. Grid search vẫn có giá trị cho một vùng nhỏ quanh cấu hình tốt hoặc khi cần lập bảng thí nghiệm có cấu trúc.

### 5.7. Ví dụ Bayesian optimization bằng Optuna

Ví dụ dùng TPE để tìm siêu tham số cho MLP scikit-learn. Pipeline đặt scaler **bên trong từng fold**, còn objective trả về average precision trung bình qua cross-validation:

~~~python
import optuna
from sklearn.datasets import make_classification
from sklearn.metrics import average_precision_score
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

X, y = make_classification(
    n_samples=1500,
    n_features=24,
    n_informative=10,
    weights=[0.75, 0.25],
    random_state=42,
)
cv = StratifiedKFold(n_splits=4, shuffle=True, random_state=42)


def objective(trial):
    hidden_width = trial.suggest_categorical(
        "hidden_width", [32, 64, 128]
    )
    hidden_layers = trial.suggest_int("hidden_layers", 1, 3)
    alpha = trial.suggest_float("alpha", 1e-6, 1e-1, log=True)
    learning_rate = trial.suggest_float(
        "learning_rate_init", 1e-4, 1e-2, log=True
    )
    activation = trial.suggest_categorical(
        "activation", ["relu", "tanh"]
    )

    hidden_sizes = tuple([hidden_width] * hidden_layers)
    pipeline = Pipeline([
        ("scale", StandardScaler()),
        ("mlp", MLPClassifier(
            hidden_layer_sizes=hidden_sizes,
            activation=activation,
            alpha=alpha,
            learning_rate_init=learning_rate,
            max_iter=300,
            early_stopping=True,
            n_iter_no_change=15,
            random_state=42,
        )),
    ])
    scores = cross_val_score(
        pipeline,
        X,
        y,
        scoring="average_precision",
        cv=cv,
        n_jobs=-1,
    )
    return float(scores.mean())


sampler = optuna.samplers.TPESampler(seed=42)
study = optuna.create_study(
    direction="maximize",
    sampler=sampler,
)
study.optimize(objective, n_trials=40)

print("Best score:", study.best_value)
print("Best params:", study.best_params)
~~~

Mỗi trial trên chạy 4 lần fit (một lần cho mỗi fold); 40 trial tương đương tối đa 160 lần fit MLP. `early_stopping=True` bên trong `MLPClassifier` sử dụng một phần dữ liệu huấn luyện của từng fold để dừng sớm, không thay thế outer validation/test. Mẫu code không gọi test và không tuyên bố điểm số cố định. Trong thực nghiệm thật, hãy lưu thêm thời gian trial, trạng thái lỗi, số vòng lặp và seed.

### 5.8. Bayesian optimization cho mạng PyTorch: khung objective

Với deep learning, một trial thường huấn luyện mạng qua nhiều epoch. Có thể dùng Optuna TPE để lấy mẫu learning rate, weight decay và độ rộng mạng; validation metric được báo theo epoch để pruner quyết định dừng trial kém triển vọng:

~~~python
import optuna
import torch


def objective(trial):
    width = trial.suggest_categorical("width", [64, 128, 256])
    learning_rate = trial.suggest_float(
        "learning_rate", 1e-5, 3e-3, log=True
    )
    weight_decay = trial.suggest_float(
        "weight_decay", 1e-7, 1e-2, log=True
    )

    # build_model, train_one_epoch và validate được định nghĩa
    # theo dataset/task của dự án; validation chỉ đo, không update.
    model = build_model(width=width).to(device)
    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=learning_rate,
        weight_decay=weight_decay,
    )
    best_val = float("-inf")

    for epoch in range(1, 51):
        train_one_epoch(model, train_loader, optimizer, device)
        val_metric = validate_metric(model, val_loader, device)
        best_val = max(best_val, val_metric)

        # TPE/pruner nhận tiến độ và metric ở cùng mốc epoch.
        trial.report(val_metric, step=epoch)
        if trial.should_prune():
            raise optuna.TrialPruned()

    return best_val


study = optuna.create_study(
    direction="maximize",
    sampler=optuna.samplers.TPESampler(seed=42),
    pruner=optuna.pruners.MedianPruner(
        n_startup_trials=8,
        n_warmup_steps=5,
        interval_steps=1,
    ),
)
study.optimize(objective, n_trials=60)
~~~

Đây là **khung tích hợp**: các hàm `build_model`, `train_one_epoch`, `validate_metric` và biến dữ liệu/device cần được định nghĩa theo bài toán. Hàm validation phải ở chế độ đánh giá và không cập nhật mô hình. Nếu metric càng thấp càng tốt, đổi `direction="minimize"` và cập nhật quy tắc best tương ứng. Không báo metric ở epoch khác nhau giữa các trial, vì pruner sẽ so sánh tiến độ không tương đương.

Pruning giảm chi phí bằng cách dừng sớm những trial có kết quả trung gian kém. Nhưng nó có thể loại nhầm mô hình học chậm lúc đầu, đặc biệt với warm-up, scheduler dài, fine-tuning encoder hoặc kiến trúc có learning curve khác nhau. Hãy chọn warm-up steps đủ dài và kiểm tra một số trial không pruning để xác nhận.

## 6. Thiết kế giao thức validation và cross-validation cho HPO

### 6.1. Giữ cách chia cố định giữa các trial

Khi so sánh nhiều cấu hình, nên giữ cùng train/validation split hoặc cùng danh sách folds để giảm nhiễu do chia dữ liệu. Nếu mỗi trial nhận một split ngẫu nhiên khác nhau, chênh lệch metric có thể do cấu hình hoặc do độ khó của split; ta khó tách hai nguồn biến thiên.

Với dữ liệu i.i.d. phân loại, có thể dùng StratifiedKFold để giữ tỷ lệ lớp trong từng fold. Với dữ liệu theo nhóm, dùng GroupKFold/StratifiedGroupKFold khi phù hợp; với chuỗi thời gian, dùng time-based split hoặc TimeSeriesSplit để bảo đảm train không chứa tương lai so với validation. Không dùng split ngẫu nhiên mặc định nếu nó vi phạm cách mô hình sẽ được triển khai.

### 6.2. Cross-validation và chi phí

Nếu có \(K\) folds, mỗi trial thường cần \(K\) lần fit:

\[
\text{Số lần fit tối đa}
=N_{\mathrm{trials}}\times K.
\]

Ví dụ 40 trial và 5 folds tương đương 200 lần huấn luyện. Với mạng sâu lớn, chi phí này có thể không khả thi; có thể dùng một validation split cố định để tìm vùng siêu tham số, sau đó kiểm chứng một số cấu hình tốt bằng nhiều seed/fold. Cần mô tả rõ chiến lược hai giai đoạn trong báo cáo.

### 6.3. Nested cross-validation để ước lượng hiệu năng ít thiên lệch hơn

Khi dùng cùng CV để chọn cấu hình rồi báo luôn điểm tốt nhất trên CV đó, kết quả thường **lạc quan** vì HPO đã tối ưu trực tiếp trên các fold ấy. Nested CV tách hai vòng:

~~~mermaid
flowchart TD
    A["Toàn bộ dữ liệu"] --> B["Outer split: train / test fold"]
    B --> C["Inner CV chỉ trên outer train"]
    C --> D["HPO chọn siêu tham số"]
    D --> E["Refit cấu hình tốt nhất trên outer train"]
    E --> F["Đánh giá trên outer test fold"]
    F --> G["Lặp các outer folds"]
    G --> H["Tổng hợp outer scores"]
~~~

Outer test fold không được tham gia chọn siêu tham số. Mỗi outer fold tạo một ước lượng hiệu năng sau quá trình HPO bên trong; tổng hợp các outer scores để đánh giá toàn bộ quy trình chọn mô hình. Sau đó, nếu cần một mô hình triển khai cuối cùng, có thể chạy HPO trên toàn bộ tập phát triển và fit lại theo cấu hình đã chọn. Một test set bên ngoài hoàn toàn độc lập vẫn hữu ích nếu có.

Nested CV tốn kém vì HPO được lặp lại ở mỗi outer fold. Không phải dự án nào cũng cần, nhưng khi nghiên cứu cần ước lượng độ lạc quan do lựa chọn siêu tham số, đây là thiết kế phù hợp hơn so với dùng điểm CV tốt nhất làm ước lượng cuối.

### 6.4. Tránh rò rỉ trong pipeline

Mọi phép biến đổi học thống kê từ dữ liệu phải nằm bên trong fold/trial:

- Imputation, scaling, one-hot encoder và vocabulary học từ tập hiện tại.
- Feature selection, PCA, target encoding và resampling.
- Chuẩn hóa nhãn hồi quy và chọn ngưỡng phân loại.
- Fine-tuning encoder, chọn epoch và early stopping.

Trong scikit-learn, dùng `Pipeline` để các transformer fit riêng trên phần train của từng fold. Với deep learning, tạo preprocessing/feature cache theo đúng giao thức chia dữ liệu; không fit một encoder supervised trên toàn bộ dữ liệu rồi mới tách fold. Với chuỗi thời gian, các đặc trưng rolling/lag phải chỉ dùng thông tin đã có tại thời điểm dự báo.

### 6.5. Chọn metric phù hợp

Không nên tối ưu accuracy một cách máy móc:

| Mục tiêu | Metric có thể phù hợp | Lưu ý |
| --- | --- | --- |
| Phân loại mất cân bằng | Average precision/PR-AUC, macro-F1, balanced accuracy | Nêu rõ lớp dương và quy tắc chọn threshold. |
| Phân loại xác suất | Log loss, Brier score, calibration error | Xác suất tốt cần được hiệu chuẩn, không chỉ xếp hạng tốt. |
| Phân loại nhiều lớp | Macro-F1, weighted-F1, accuracy | Macro và weighted phản ánh cách cân trọng số lớp khác nhau. |
| Hồi quy | MAE, RMSE, Huber loss | Đơn vị đo và outlier có ảnh hưởng lớn. |
| Phân đoạn ảnh | Mean IoU, Dice, per-class recall | Nêu rõ cách tính theo pixel, ảnh và lớp. |
| Dự báo chuỗi | MAE/RMSE theo horizon, MASE hoặc metric nghiệp vụ | Báo cáo từng horizon khi sai số thay đổi theo thời gian. |
| Đồ thị | Metric cấp node/edge/graph | Ghi rõ transductive/inductive split và đơn vị đánh giá. |

Nếu ngưỡng quyết định được chọn theo validation, việc tối ưu F1 trên validation là một phần của HPO. Khi đó test chỉ đánh giá ngưỡng đã chốt. Nếu cần nhiều metric, có thể chọn một metric chính và báo các metric phụ, hoặc dùng tối ưu đa mục tiêu; tránh chọn hậu nghiệm metric nào cho kết quả đẹp nhất.

## 7. Ngân sách thử nghiệm, pruning và multi-fidelity

### 7.1. So sánh công bằng theo ngân sách

Grid, random và Bayesian optimization có thể tiêu thụ tài nguyên rất khác nhau. Để so sánh có ý nghĩa, cần quy định trước một hoặc nhiều giới hạn:

- **Số trial:** số cấu hình được đề xuất và đánh giá.
- **Wall-clock time:** tổng thời gian thực tế được phép chạy.
- **GPU-hours/CPU-hours:** ngân sách tài nguyên tính theo thời gian thiết bị.
- **Số optimizer steps hoặc epoch:** lượng huấn luyện cho mỗi trial.
- **FLOPs hoặc số mẫu xử lý:** phù hợp khi chi phí phần cứng khác nhau.

Không thể chỉ nói “cả hai chạy 50 trial” nếu một phương pháp dùng 5 folds, phương pháp kia dùng một validation split, hoặc một bên dừng sớm sau 3 epoch còn bên kia chạy 100 epoch. Hãy so sánh trên cùng giao thức đánh giá và ghi cả số trial lẫn chi phí thực.

Bayesian optimization thường đề xuất trial tuần tự vì trial sau phụ thuộc kết quả trial trước. Có thể dùng batch/parallel BO để chạy nhiều trial cùng lúc, nhưng các trial trong một batch được chọn dựa trên cùng lịch sử cũ nên ít tận dụng thông tin mới hơn. Random search dễ song song hóa vì mỗi trial độc lập. Grid search cũng dễ song song nhưng số lượng tổ hợp có thể rất lớn.

### 7.2. Early stopping và pruning

**Early stopping trong một trial** dừng huấn luyện mô hình khi validation metric không cải thiện theo một tiêu chí, thường dùng patience và min_delta. **Pruning trong HPO** dừng cả trial nếu kết quả trung gian cho thấy cấu hình khó có khả năng cạnh tranh với các trial khác.

Hai cơ chế khác nhau:

| Cơ chế | Phạm vi | Mục tiêu |
| --- | --- | --- |
| Early stopping | Các epoch của một cấu hình | Tránh huấn luyện mô hình đó quá lâu khi validation không cải thiện. |
| Pruning | So sánh một trial với tiến độ/các trial khác | Dành ngân sách cho các cấu hình triển vọng hơn. |
| Giới hạn epoch cố định | Mọi trial | Bảo đảm cùng một ngân sách huấn luyện, nhưng có thể lãng phí cho trial kém. |

Khi pruning, các trial phải báo metric ở **cùng mốc tài nguyên**. Ví dụ báo validation score ở epoch 1, 2, 3...; hoặc theo số optimizer steps. Nếu một mô hình cần warm-up dài hơn, pruner quá sớm có thể loại nhầm cấu hình cuối cùng sẽ tốt.

### 7.3. Successive Halving và Hyperband

**Successive Halving** bắt đầu với nhiều cấu hình, cấp ngân sách nhỏ cho tất cả, loại các cấu hình kém rồi tăng ngân sách cho nhóm còn lại:

~~~mermaid
flowchart TD
    A["N cấu hình: ngân sách nhỏ"] --> B["Đánh giá và xếp hạng"]
    B --> C["Giữ nhóm tốt nhất, loại phần còn lại"]
    C --> D["Tăng ngân sách cho nhóm được giữ"]
    D --> E["Đánh giá lại và tiếp tục loại"]
    E --> F["Một số cấu hình được huấn luyện đầy đủ"]
~~~

**Hyperband** phân bổ ngân sách qua nhiều bracket với mức tài nguyên ban đầu và số cấu hình khác nhau, nhằm cân bằng giữa khám phá nhiều cấu hình ở ngân sách thấp và thử ít cấu hình với ngân sách lớn. **ASHA (Asynchronous Successive Halving Algorithm)** là biến thể bất đồng bộ, phù hợp môi trường nhiều worker vì không cần chờ mọi trial cùng hoàn tất một vòng trước khi ra quyết định.

Các phương pháp multi-fidelity thường dùng epoch, số mẫu, độ phân giải ảnh hoặc kích thước subset làm mức tài nguyên. Chúng hoạt động tốt khi kết quả ở mức tài nguyên thấp có tương quan đủ với thứ hạng ở mức tài nguyên cao. Nếu learning curve của các cấu hình giao nhau mạnh, trial bị loại sớm có thể trở thành trial tốt nhất khi huấn luyện đủ lâu.

### 7.4. Dùng số mẫu hoặc độ phân giải làm fidelity

Với bài toán ảnh, có thể thử nhiều cấu hình ở độ phân giải thấp trước, rồi cấp độ phân giải đầy đủ cho cấu hình tốt. Với dữ liệu lớn, có thể thử trên subset rồi mở rộng. Với Transformer hoặc mô hình chuỗi, có thể tăng số token hoặc số bước huấn luyện theo bracket.

Tuy nhiên, fidelity thấp phải **giữ tương quan với mục tiêu cuối**. Ví dụ, một mô hình chỉ học tốt khi có chuỗi dài có thể bị đánh giá thấp trên sequence length ngắn; mô hình nhạy với độ phân giải có thể thay đổi thứ hạng khi tăng ảnh. Cần chạy một số trial kiểm chứng trên đầy đủ fidelity để đánh giá độ đáng tin của việc sàng lọc.

## 8. Kiểm soát randomness và tái lập kết quả

### 8.1. Seed không chỉ là một con số

Kết quả trial có thể chịu tác động của:

- Seed chia dữ liệu và thứ tự folds.
- Seed khởi tạo trọng số và Dropout.
- Seed lấy mẫu batch, augmentation và negative sampling.
- Nondeterministic kernels, thiết bị và phiên bản thư viện.
- Thứ tự hoàn thành trial khi chạy song song.

Để so sánh cấu hình, có thể dùng **common random numbers**: cùng seed hoặc cùng folds cho những trial trong một giai đoạn. Cách này giúp giảm một phần nhiễu khi so sánh tương đối, nhưng không loại bỏ mọi biến thiên. Sau khi chọn một số cấu hình tốt, nên chạy lại chúng trên nhiều seed để ước lượng độ ổn định.

### 8.2. Tách giai đoạn khám phá và xác nhận

Một quy trình có thể gồm:

1. Dùng một split hoặc CV cố định để khám phá search space.
2. Lấy một nhóm nhỏ cấu hình tốt theo validation.
3. Chạy lại nhóm này với nhiều seed/fold độc lập hơn.
4. Chọn cấu hình cuối theo tiêu chí đã định.
5. Refit trên toàn bộ tập phát triển nếu phù hợp, sau đó đánh giá test một lần.

Không được dùng outer test hoặc test cuối để chọn cấu hình, thay đổi search space, quyết định số trial hay chọn seed. Nếu đã xem test và tiếp tục tối ưu theo test, tập đó không còn là test độc lập.

### 8.3. Ghi lại mỗi trial

Một trial nên lưu tối thiểu:

| Nhóm | Thông tin |
| --- | --- |
| Định danh | Study ID, trial ID, tên run, thời gian bắt đầu/kết thúc |
| Cấu hình | Toàn bộ siêu tham số, search space version và sampler |
| Dữ liệu | Dataset version/fingerprint, split/fold IDs, preprocessing |
| Huấn luyện | Seed, optimizer, scheduler, epoch/steps, batch size, early stopping |
| Đánh giá | Metric chính/phụ, validation protocol, threshold, best epoch |
| Tài nguyên | GPU/CPU, VRAM, wall-clock, số mẫu/steps, lỗi/pruned reason |
| Artifact | Checkpoint, model version, mã nguồn/Git commit, checksum |

Nếu một trial bị lỗi, cần lưu trạng thái và nguyên nhân (OOM, NaN, cấu hình không hợp lệ, mất kết nối...) để phân biệt lỗi kỹ thuật với kết quả metric kém. Không xóa trial thất bại khỏi báo cáo nếu chúng ảnh hưởng đến cách phân bổ ngân sách.

### 8.4. Lưu study để tiếp tục

Optuna có thể lưu study vào storage để tiếp tục tìm kiếm qua nhiều phiên:

~~~python
import optuna

study = optuna.create_study(
    study_name="mlp-hpo-experiment",
    storage="sqlite:///mlp_hpo.db",
    load_if_exists=True,
    direction="maximize",
    sampler=optuna.samplers.TPESampler(seed=42),
)
~~~

Đây là ví dụ storage cục bộ đơn giản. Với nhiều worker hoặc môi trường production, cần chọn storage backend hỗ trợ concurrency phù hợp, quản lý quyền truy cập, backup và phiên bản schema. Khi resume study, giữ nguyên định nghĩa objective, search space, metric direction và cách đánh giá; nếu thay đổi có chủ đích, hãy tạo study mới hoặc ghi rõ version.

## 9. Chọn cấu hình cuối và diễn giải kết quả

### 9.1. Không chọn chỉ theo một con số lớn nhất

Nếu hai cấu hình có validation score gần nhau, cân nhắc:

- Độ biến thiên qua seed/fold.
- Số tham số và thời gian suy luận.
- Bộ nhớ, throughput và latency.
- Độ nhạy với dữ liệu mới hoặc thay đổi phân phối.
- Độ phức tạp vận hành và khả năng tái lập.

Một cấu hình đơn giản hơn với metric tương đương và độ ổn định cao có thể phù hợp hơn cấu hình lớn chỉ hơn một lượng rất nhỏ trong một lần chạy. Tiêu chí này cần được xác định trước khi xem kết quả để tránh hợp thức hóa lựa chọn hậu nghiệm.

### 9.2. Pareto front khi có nhiều mục tiêu

Giả sử cần tối đa hóa validation score \(s\) và tối thiểu hóa latency \(t\). Một cấu hình \(A\) **trội hơn** \(B\) nếu \(A\) không kém ở mọi mục tiêu và tốt hơn ít nhất một mục tiêu. Tập cấu hình không bị cấu hình nào trội hơn gọi là **Pareto front**.

Không có một nghiệm duy nhất tốt nhất nếu các mục tiêu xung đột. Nhóm triển khai cần chọn một điểm trên Pareto front theo ràng buộc thực tế, chẳng hạn latency dưới 20 ms hoặc VRAM dưới 8 GB. Không nên gộp metric và latency thành một điểm duy nhất nếu trọng số của hai mục tiêu chưa được giải thích.

### 9.3. Refit và test cuối

Sau khi chọn siêu tham số bằng validation/CV:

1. Chốt cấu hình, preprocessing và tiêu chí chọn checkpoint.
2. Fit lại mô hình trên phần dữ liệu phát triển được phép sử dụng (thường train + validation), theo quy trình đã định.
3. Chọn số epoch hoặc checkpoint bằng quy tắc đã được xác định trước, không dựa vào test.
4. Đánh giá test độc lập một lần, báo metric và khoảng biến thiên nếu có.
5. Lưu model, preprocessing, config, version dữ liệu và mã nguồn.

Nếu số epoch tốt nhất được chọn từ CV, cần quyết định trước cách chuyển sang refit (ví dụ trung vị best epoch qua folds hoặc giữ một validation split). Không dùng test để quyết định khi nào dừng.

### 9.4. Cách báo cáo một thí nghiệm HPO

Một báo cáo ngắn nhưng có thể tái lập nên nêu:

- Câu hỏi nghiên cứu và metric mục tiêu.
- Search space, thang đo, điều kiện và khoảng giá trị.
- Phương pháp tìm kiếm, sampler/acquisition, số trial và seed.
- Validation protocol: split, folds, group/time handling, preprocessing.
- Ngân sách: epoch/steps, GPU-hours hoặc wall-clock, pruning/fidelity.
- Best parameters, best validation score, độ biến thiên và trial thất bại.
- Kết quả test cuối, latency/tài nguyên và giới hạn.

Không chỉ báo “đã dùng Bayesian optimization” hoặc “đã thử 100 cấu hình”. Cần nêu surrogate/sampler, cách tạo trial, ngân sách, cách dừng và metric được tối ưu.

## 10. Lỗi thường gặp khi thiết kế HPO

| Lỗi | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Search space quá rộng hoặc không có căn cứ | Lãng phí phần lớn trial ở vùng không khả thi | Dựa vào baseline, kiến trúc và tài liệu; bắt đầu từ miền có lý do. |
| Grid tuyến tính cho learning rate/weight decay | Bỏ qua nhiều cấp độ nhỏ, lấy mẫu không đều theo bậc độ lớn | Dùng log-uniform hoặc các điểm cách đều trên log scale. |
| Grid có quá nhiều chiều | Số tổ hợp tăng theo tích, vượt ngân sách | Giảm số chiều, random search hoặc Bayesian optimization. |
| Lấy mẫu mọi tham số bất kể optimizer | Sinh cấu hình vô nghĩa hoặc không tương thích | Thiết kế conditional search space. |
| Thay split/folds giữa các trial | Chênh lệch metric lẫn nhiễu do dữ liệu | Giữ folds cố định trong giai đoạn so sánh. |
| Fit scaler/encoder trước khi chia CV | Rò rỉ thông tin validation vào train fold | Dùng pipeline và fit transformer bên trong từng fold. |
| Dùng test để chọn learning rate, threshold hoặc số trial | Test bị biến thành validation | Giữ test độc lập đến khi chốt quy trình. |
| Tối ưu accuracy trên dữ liệu mất cân bằng | Mô hình đoán lớp phổ biến có thể thắng giả tạo | Chọn metric phù hợp như average precision, macro-F1 hoặc balanced accuracy. |
| So sánh số trial nhưng bỏ qua số folds/epoch | Ngân sách huấn luyện không công bằng | Báo số fit, steps, wall-clock và tài nguyên. |
| Prune quá sớm | Loại nhầm cấu hình có warm-up/learning curve chậm | Đặt warm-up, kiểm tra trial đầy đủ và dùng cùng mốc báo metric. |
| Bayesian optimization trên metric quá nhiễu | Surrogate học nhầm noise và đề xuất kém | Cố định folds, lặp trial tốt, mô hình hóa noise và xác nhận nhiều seed. |
| Không ghi trial thất bại | Báo cáo thiếu và ngân sách bị che khuất | Ghi trạng thái, lỗi, cấu hình và lý do prune/fail. |
| Chọn best score từ hàng trăm trial rồi báo như hiệu năng khách quan | Selection bias làm kết quả lạc quan | Dùng nested CV hoặc test độc lập. |
| Chỉ lưu best parameters, không lưu seed/config/dữ liệu | Không thể tái lập hoặc triển khai đúng | Lưu metadata, preprocessing, artifact và mã nguồn. |
| Đổi search space giữa study đang chạy mà không version | Các trial không còn cùng định nghĩa | Tạo study mới hoặc version hóa objective/search space. |
| Dùng một seed duy nhất cho kết luận | Kết quả có thể phụ thuộc may rủi khởi tạo | Chạy nhiều seed cho nhóm cấu hình cuối. |

Một lỗi đặc biệt là **tối ưu quá mức trên validation**. Dù không trực tiếp dùng nhãn test, việc thử hàng trăm hoặc hàng nghìn cấu hình rồi chọn điểm cao nhất có thể làm validation score trở nên lạc quan. Cách giảm rủi ro là giữ outer test hoặc dùng nested CV, giới hạn ngân sách theo kế hoạch và xác nhận cấu hình tốt trên các seed/fold mới.

## 11. Bài tập thực hành và tự đối chiếu

Hãy giải từng bài độc lập trước khi mở đáp án. Mỗi bài cung cấp đủ dữ kiện để tính hoặc thiết kế.

### Bài 1 — Tính số trial của grid

Một grid gồm:

- Learning rate có 4 giá trị.
- Weight decay có 3 giá trị.
- Hidden dimension có 3 giá trị.
- Dropout có 2 giá trị.

Mỗi cấu hình được đánh giá bằng 5-fold CV. Tính số cấu hình, số lần fit mô hình và thời gian lý tưởng nếu mỗi lần fit mất 6 phút, chạy tuần tự. Nếu tăng hidden dimension từ 3 lên 5 giá trị, số lần fit tăng bao nhiêu?

### Bài 2 — Xác suất random search tìm được vùng tốt

Một vùng search space có hiệu năng chấp nhận được chiếm 8% xác suất dưới phân phối random search. Nếu chạy 30 trial độc lập, xác suất có ít nhất một trial rơi vào vùng đó là bao nhiêu? Giải thích tại sao xác suất này không bảo đảm tìm được nghiệm tối ưu.

### Bài 3 — Chọn thang phân phối

Bạn cần tìm learning rate trong khoảng \(10^{-5}\) đến \(10^{-2}\), và dropout trong khoảng 0 đến 0.5. Đề xuất phân phối lấy mẫu cho mỗi tham số. Nếu lấy learning rate uniform tuyến tính, các giá trị gần 0.01 sẽ được phân bổ như thế nào so với các giá trị cỡ \(10^{-5}\)?

### Bài 4 — Đọc Bayesian optimization

Một GP surrogate dự đoán hai cấu hình cho bài toán minimize validation loss:

| Cấu hình | Mean dự đoán \(\mu\) | Độ lệch chuẩn \(\sigma\) |
| --- | ---: | ---: |
| A | 0.20 | 0.01 |
| B | 0.24 | 0.10 |

Giải thích cấu hình nào có mean tốt hơn, cấu hình nào uncertainty lớn hơn. Nếu dùng LCB \(=\mu-\kappa\sigma\) với \(\kappa=1\), cấu hình nào được ưu tiên? Vì sao acquisition function có thể chọn B dù mean của B kém hơn?

### Bài 5 — Nested CV và leakage

Một nhóm dùng 5-fold CV để chọn siêu tham số, sau đó báo trực tiếp best CV score là kết quả tổng quát hóa cuối cùng. Scaler được fit trước khi tạo folds. Chỉ ra hai vấn đề và thiết kế lại quy trình bằng nested CV.

### Bài 6 — Ngân sách và pruning

Có 64 cấu hình, mỗi trial tối đa 100 epoch. Nhóm muốn dùng Successive Halving với mức tài nguyên tăng gấp 3 và loại khoảng hai phần ba cấu hình ở mỗi vòng. Hãy mô tả số cấu hình và ngân sách epoch ở ba vòng đầu nếu khởi đầu mỗi cấu hình với 3 epoch. Nêu một rủi ro nếu learning curve các cấu hình giao nhau mạnh.

### Bài 7 — Thiết kế HPO cho dự báo chuỗi thời gian

Bạn muốn tối ưu hidden dimension, learning rate, dropout và window length cho mô hình dự báo. Hãy nêu:

1. Cách chia dữ liệu và tạo validation.
2. Cách chọn search space cho từng tham số.
3. Metric chính và ít nhất hai metric phụ.
4. Cách giữ công bằng giữa grid/random/BO.
5. Cách dùng test và kiểm soát seed.

<details>
<summary><strong>Đáp án và gợi ý tự đối chiếu</strong></summary>

**Bài 1.** Số cấu hình \(4\cdot3\cdot3\cdot2=\boxed{72}\). Với 5 folds có \(72\cdot5=\boxed{360}\) lần fit. Thời gian lý tưởng \(360\cdot6=2160\) phút \(=\boxed{36\text{ giờ}}\). Khi hidden dimension có 5 giá trị, số cấu hình là \(4\cdot3\cdot5\cdot2=120\), số lần fit là 600; tăng \(600-360=\boxed{240}\) lần fit.

**Bài 2.** \(P=1-(1-0.08)^{30}=1-0.92^{30}\approx\boxed{0.9185}\) (khoảng 91.85%). Kết quả chỉ cho biết có khả năng rơi vào vùng đã định nghĩa theo phân phối; vùng có thể chứa nhiều cấu hình chưa tối ưu, phân phối có thể sai hoặc metric có noise.

**Bài 3.** Dùng log-uniform cho learning rate, uniform tuyến tính cho dropout (hoặc một phân phối có căn cứ khác nếu ưu tiên vùng dropout cụ thể). Uniform trên \([10^{-5},10^{-2}]\) phân bổ xác suất đều theo độ dài tuyệt đối, nên phần lớn khối xác suất nằm ở các giá trị lớn gần \(10^{-2}\), còn vùng rất nhỏ quanh \(10^{-5}\) có xác suất rất thấp. Log-uniform phân bổ đều theo bậc độ lớn.

**Bài 4.** A có mean loss thấp hơn (0.20), B có uncertainty lớn hơn (0.10). Với \(\kappa=1\): LCB(A) \(=0.20-0.01=0.19\); LCB(B) \(=0.24-0.10=0.14\). Vì minimize LCB, chọn **B**. B được ưu tiên để khám phá vùng chưa chắc chắn, có thể ẩn chứa kết quả tốt hơn dự đoán mean.

**Bài 5.** (1) Best CV score bị thiên lệch lạc quan do cùng folds đã được dùng nhiều lần để chọn siêu tham số. (2) Scaler fit trước CV đã nhìn thống kê của các validation folds. Dùng outer CV để đánh giá và inner CV trên outer train để chọn tham số; đặt scaler trong Pipeline để fit riêng từng inner training fold; refit trên outer train rồi đo outer test fold. Tổng hợp outer scores làm ước lượng.

**Bài 6.** Vòng 1: 64 cấu hình × 3 epoch. Giữ khoảng \(64/3\approx21\) cấu hình (tùy quy tắc làm tròn), cấp 9 epoch mỗi cấu hình. Vòng 3: giữ khoảng 7 cấu hình, cấp 27 epoch. Các cấu hình bị loại nếu learning curve thấp ở 3 epoch đầu nhưng tăng mạnh sau warm-up, nên có thể mất cấu hình tốt cuối cùng. Cần chọn warm-up/fidelity phù hợp và xác nhận trên một số trial chạy đầy đủ.

**Bài 7.** Chia train trước và validation theo thời gian sau train; tạo cửa sổ chỉ từ dữ liệu đã có ở thời điểm dự đoán và tránh cửa sổ chồng lấp rò rỉ qua ranh giới. Hidden dimension lấy mẫu từ các số nguyên/categorical hợp lý; learning rate log-uniform; dropout uniform; window length lấy từ tập độ dài hợp lệ theo tần suất và horizon. Chọn MAE hoặc RMSE theo mục tiêu, báo thêm metric theo horizon và MASE/baseline naïve. Giữ cùng split, preprocessing, seed/folds và ngân sách optimizer steps/epoch hoặc wall-clock cho các phương pháp. Chọn bằng validation, xác nhận cấu hình tốt qua nhiều seed, chỉ dùng test cuối sau khi chốt.

</details>

## 12. Checklist thiết kế một thí nghiệm HPO

- [ ] Xác định metric chính, chiều tối ưu và các ràng buộc chi phí/triển khai.
- [ ] Có baseline và search space dựa trên hiểu biết về dữ liệu/kiến trúc.
- [ ] Chọn đúng kiểu phân phối: uniform, log-uniform, categorical, integer hoặc conditional.
- [ ] Loại cấu hình không hợp lệ trước khi tiêu tốn tài nguyên.
- [ ] Chọn grid, random hoặc Bayesian theo số chiều, chi phí trial và khả năng song song.
- [ ] Xác định ngân sách theo trial, folds, epoch/steps, wall-clock hoặc GPU-hours.
- [ ] Dùng cùng split/folds và pipeline chống leakage cho mọi trial.
- [ ] Chọn metric phù hợp với mất cân bằng, đơn vị dự đoán và mục tiêu nghiệp vụ.
- [ ] Nếu dùng pruning/multi-fidelity, kiểm tra tương quan giữa kết quả sớm và kết quả cuối.
- [ ] Ghi seed, trial ID, cấu hình, metric, thời gian, lỗi và artifact.
- [ ] Xác nhận các cấu hình tốt trên nhiều seed/fold hoặc outer CV khi cần.
- [ ] Chỉ dùng test độc lập sau khi đã chốt quy trình lựa chọn.
- [ ] Lưu model, preprocessing, config, version dữ liệu và mã nguồn để tái lập.

**Kết luận:** Grid search có tính hệ thống và dễ kiểm tra nhưng nhanh chóng tốn kém khi số chiều tăng. Random search đơn giản, dễ song song và thường khai thác tốt hơn các chiều quan trọng khi ngân sách hạn chế. Bayesian optimization tận dụng kết quả trial trước qua surrogate và acquisition function, đặc biệt hữu ích khi mỗi lần đánh giá đắt đỏ; đổi lại, nó cần thiết kế search space và xử lý noise cẩn thận. Dù chọn phương pháp nào, chất lượng HPO vẫn phụ thuộc trước hết vào **giao thức validation công bằng, search space có căn cứ, ngân sách minh bạch và đánh giá test độc lập**.
