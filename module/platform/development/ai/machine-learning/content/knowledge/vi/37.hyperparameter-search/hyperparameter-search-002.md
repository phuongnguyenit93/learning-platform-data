# Xác định không gian tìm kiếm theo cơ chế của thuật toán

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt tham số mô hình được học từ dữ liệu với siêu tham số do người thiết kế lựa chọn.
2. Mô tả search space bằng miền giá trị, kiểu dữ liệu, phân phối và điều kiện phụ thuộc.
3. Chọn khoảng tìm kiếm dựa trên cơ chế hoạt động, thang đo và độ nhạy của từng thuật toán.
4. Phân biệt tham số liên tục, rời rạc, phân loại và tham số có điều kiện.
5. Tránh tạo các tổ hợp không hợp lệ hoặc không có ý nghĩa.
6. Thiết kế search space cho linear models, SVM, cây, ensemble, KNN, clustering và neural networks.
7. Chọn grid search, random search, Bayesian optimization hoặc successive halving theo cấu trúc không gian và ngân sách.
8. Đưa tiền xử lý và lựa chọn đặc trưng vào pipeline để tránh data leakage.
9. Phân tích kết quả tìm kiếm, nhận diện nghiệm ở biên và mở rộng miền tìm kiếm có căn cứ.
10. Ghi lại search space, splitter, metric, seed và ngân sách để kết quả có thể tái lập.

Bài thuộc chương **Tìm siêu tham số** trong module **AI_MACHINE_LEARNING**. Module hướng tới chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Trọng tâm là thiết kế không gian tìm kiếm theo cơ chế thuật toán. Search space tốt không phải tập hợp thật nhiều giá trị tùy ý; nó là mô tả có chủ đích về những cấu hình hợp lệ, có ý nghĩa và có khả năng thay đổi hành vi mô hình.

## 1. Vì sao phải thiết kế search space?

Giả sử một nhóm dùng GridSearchCV để tìm siêu tham số cho SVM. Họ thử C từ 1 đến 5, gamma từ 1 đến 5, kernel gồm linear/rbf/poly và degree từ 1 đến 5. Grid có thể chứa nhiều tổ hợp vô nghĩa: với kernel linear, gamma và degree không ảnh hưởng; với kernel rbf, degree không được sử dụng. C và gamma cũng có thể nằm sai thang đo, bỏ lỡ vùng quan trọng.

Một search space được thiết kế tốt giúp tập trung tài nguyên vào tham số thực sự chi phối hành vi mô hình, tránh cấu hình không hợp lệ, bao phủ mức độ phức tạp hợp lý, giải thích được lựa chọn và thu được thông tin hữu ích với ít lần đánh giá hơn.

## 2. Tham số mô hình và siêu tham số

**Tham số mô hình (model parameter)** được ước lượng từ dữ liệu trong quá trình fit, ví dụ hệ số và intercept của hồi quy, trọng số mạng nơ-ron, ngưỡng chia của cây hoặc vector hỗ trợ của SVM.

**Siêu tham số (hyperparameter)** điều khiển cấu trúc hoặc quá trình học và thường được chọn bằng validation, ví dụ:

- C của SVM/logistic regression.
- max_depth của cây.
- n_estimators của random forest.
- learning_rate của boosting.
- n_neighbors của KNN.
- Số tầng và kích thước tầng của mạng nơ-ron.

Siêu tham số không được fit trực tiếp như trọng số mô hình. Ta thử các cấu hình, huấn luyện mô hình tương ứng và đánh giá trên validation hoặc cross-validation.

## 3. Search space gồm những thành phần nào?

Một không gian tìm kiếm cần mô tả:

1. Tên tham số, ví dụ `model__C`.
2. Kiểu: liên tục, số nguyên, phân loại, boolean hoặc cấu trúc.
3. Miền giá trị: giới hạn dưới/trên hoặc tập lựa chọn.
4. Phân phối lấy mẫu: uniform, log-uniform, categorical hoặc quy tắc sinh giá trị.
5. Điều kiện phụ thuộc: tham số nào chỉ có ý nghĩa khi một lựa chọn khác được bật.
6. Ràng buộc: tổ hợp hợp lệ và điều kiện dữ liệu/thuật toán.

| Tham số | Kiểu | Search space minh họa | Cơ sở lựa chọn |
|---|---|---|---|
| C của SVM | Dương, log scale | 10^-4 đến 10^4 | Điều khiển mức phạt lỗi |
| max_depth | Số nguyên hoặc None | 2 đến 20, có thể thêm None | Giới hạn độ phức tạp cây |
| n_estimators | Số nguyên | 100, 300, 600, 1000 | Số cây/learner |
| kernel | Phân loại | linear, rbf, poly | Cơ chế ranh giới |
| n_neighbors | Số nguyên | 3 đến giới hạn theo train size | Kích thước lân cận |
| learning_rate | Dương, log scale | 10^-4 đến 10^-1 | Kích thước bước cập nhật |

Các khoảng chỉ là ví dụ khởi đầu. Miền thật phải dựa vào quy mô dữ liệu, scale feature, metric, chi phí và kiến thức bài toán.

## 4. Chọn thang đo cho miền tìm kiếm

### 4.1. Uniform trên thang tuyến tính

Phù hợp khi các khoảng cách tuyệt đối có ý nghĩa tương đương, ví dụ tỷ lệ subsampling trong khoảng hẹp hoặc tham số bị chặn từ 0 đến 1:

\[
x\sim Uniform(a,b).
\]

### 4.2. Log-uniform

Với tham số dương mà các bậc độ lớn có ý nghĩa, nên lấy mẫu theo log:

\[
\log_{10}(x)\sim Uniform(\log_{10}a,\log_{10}b).
\]

Ví dụ C từ 10^-4 đến 10^4. Lấy mẫu tuyến tính sẽ tập trung nhiều điểm ở vùng giá trị lớn; log-uniform phân bổ đều hơn theo bậc độ lớn.

Các tham số thường dùng log scale gồm regularization strength/inverse regularization C, learning rate, gamma của RBF kernel và weight decay. Không lấy log cho tham số có thể bằng 0 hoặc âm nếu chưa định nghĩa phép biến đổi phù hợp.

### 4.3. Integer và categorical

Số cây, số lá hoặc số hàng xóm thường là số nguyên. Kernel, solver, activation hoặc criterion là lựa chọn phân loại. Không coi nhãn categorical như số liên tục; mã hóa linear=0, rbf=1, poly=2 rồi nội suy giữa chúng là vô nghĩa.

## 5. Miền tìm kiếm phải phản ánh cơ chế thuật toán

Trước khi đặt khoảng, hãy hỏi:

- Tham số tác động vào bước nào của thuật toán?
- Tăng/giảm nó làm mô hình thay đổi theo hướng nào?
- Tham số tương tác với tham số nào khác?
- Có miền mà thay đổi tham số hầu như không ảnh hưởng?
- Có giá trị khiến thuật toán không hội tụ hoặc cấu hình không hợp lệ?
- Miền đó có hợp với số mẫu, số feature và ngân sách không?

Ví dụ, tăng max_depth cho cây cho phép nhiều phép chia hơn; tăng min_samples_leaf hạn chế lá nhỏ; tăng C trong SVM giảm mức regularization. Hiểu cơ chế giúp xác định hướng và thang tìm kiếm thay vì chọn số tùy ý.

## 6. Search space cho linear models và logistic regression

### 6.1. Regularization strength

Với Ridge/Lasso/Logistic Regression, độ mạnh regularization thường là tham số quan trọng. Trong một số API, alpha tăng nghĩa là penalty mạnh hơn. Trong scikit-learn LogisticRegression, C là nghịch đảo cường độ regularization: C nhỏ regularize mạnh hơn, C lớn regularize yếu hơn.

Vì tham số có thể ảnh hưởng qua nhiều bậc độ lớn, dùng dải log như 10^-4, 10^-3, ..., 10^3 hoặc log-uniform thường hợp lý hơn một đoạn tuyến tính hẹp.

### 6.2. L1, L2 và Elastic Net

Không gian tìm kiếm có thể gồm penalty (l1, l2 hoặc elasticnet nếu solver hỗ trợ), C, l1_ratio và solver. Các tham số phụ thuộc nhau. Không phải solver nào cũng hỗ trợ mọi penalty; ví dụ cấu hình solver và penalty không tương thích có thể lỗi. Hãy tạo các nhánh search space riêng cho từng solver/penalty hợp lệ thay vì tích Descartes mọi lựa chọn.

### 6.3. Scale feature

Regularization phụ thuộc scale feature. Pipeline thường cần StandardScaler hoặc phép biến đổi phù hợp trước linear model. Scaler phải được fit trong từng fold, không fit trên toàn bộ dữ liệu trước CV.

## 7. Search space cho Support Vector Machine

### 7.1. C

C điều khiển trade-off giữa biên rộng và việc phạt lỗi huấn luyện:

- C nhỏ: regularization mạnh hơn, cho phép nhiều lỗi train hơn.
- C lớn: phạt lỗi train mạnh hơn, ranh giới có thể bám sát dữ liệu hơn.

Nên khảo sát C trên log scale.

### 7.2. Kernel

- linear: ranh giới tuyến tính; gamma và degree không có ý nghĩa.
- rbf: ranh giới phi tuyến; cần tìm gamma.
- poly: cần tìm degree, có thể cả gamma và coef0.
- sigmoid: có thể dùng nếu có cơ sở; thường không phải lựa chọn mặc định.

### 7.3. Gamma

Với RBF, gamma điều khiển phạm vi ảnh hưởng của một điểm:

- Gamma nhỏ: ảnh hưởng rộng, ranh giới mượt hơn.
- Gamma lớn: ảnh hưởng hẹp, ranh giới có thể phức tạp hơn và dễ overfit.

Gamma phụ thuộc scale feature và số chiều. Vì vậy scale feature trước SVM và tìm gamma trên log scale.

### 7.4. Conditional search space

Không gian nên chia nhánh: kernel linear chỉ tìm C; kernel rbf tìm C và gamma; kernel poly tìm C, gamma, degree và coef0. Đây là ví dụ điển hình cho search space có điều kiện.

## 8. Search space cho Decision Tree

Các tham số điều khiển kích thước và khả năng phân nhánh:

- max_depth: độ sâu tối đa.
- min_samples_split: số mẫu tối thiểu để tách nút.
- min_samples_leaf: số mẫu tối thiểu ở lá.
- max_leaf_nodes: số lá tối đa.
- max_features: số feature được xét khi tìm split.
- ccp_alpha: độ mạnh cost-complexity pruning.

min_samples_leaf có thể dùng số nguyên hoặc tỷ lệ của tập train. Tỷ lệ thường hữu ích khi kích thước dữ liệu thay đổi giữa các fold. max_depth=None là lựa chọn categorical riêng, không thể xem là số vô cực trong một phân phối liên tục.

ccp_alpha là tham số không âm. Có thể khảo sát từ 0 đến các giá trị nhỏ theo log scale sau khi xác định scale phù hợp; nếu có giá trị 0, cần tách riêng vì log(0) không xác định.

Không cần tìm mọi tham số cây cùng lúc ngay từ đầu. Có thể cố định một số tham số, khảo sát độ sâu/leaf size trước, sau đó tinh chỉnh pruning.

## 9. Search space cho Random Forest và Extra Trees

Các tham số thường gồm n_estimators, max_features, max_depth, min_samples_leaf, min_samples_split, bootstrap, max_samples và class_weight (với classification mất cân bằng).

Tăng số cây thường làm dự đoán ổn định hơn nhưng tăng chi phí. Tăng độ sâu có thể giảm bias nhưng tăng variance; tăng min_samples_leaf regularize cây. max_features ảnh hưởng tương quan giữa các cây và sức mạnh từng cây.

max_samples chỉ có ý nghĩa khi bootstrap bật. Vì vậy nên chia search space theo hai nhánh bootstrap thay vì để mọi tổ hợp có thể xuất hiện. Thường nên chọn n_estimators đủ lớn để metric ổn định, rồi tập trung tìm các tham số điều khiển cấu trúc cây.

## 10. Search space cho Gradient Boosting

Boosting cộng dồn các learner yếu theo từng vòng. Các tham số quan trọng thường tương tác:

- learning_rate: kích thước đóng góp của mỗi learner.
- n_estimators: số vòng boosting.
- max_depth hoặc max_leaf_nodes: độ phức tạp learner.
- min_samples_leaf: regularization của cây cơ sở.
- subsample: tỷ lệ mẫu dùng ở mỗi vòng nếu thuật toán hỗ trợ.
- colsample/max_features: tỷ lệ feature nếu implementation hỗ trợ.
- reg_alpha, reg_lambda: penalty L1/L2 ở một số thư viện.

Learning rate nhỏ thường cần nhiều estimator hơn; learning rate lớn có thể học nhanh nhưng dễ vượt quá cấu hình phù hợp. Không nên tìm hai tham số độc lập hoàn toàn. Có thể dùng learning rate theo log scale, cho phép n_estimators lớn hơn khi learning rate nhỏ và dùng early stopping để tìm số vòng phù hợp.

XGBoost, LightGBM, CatBoost và HistGradientBoosting có cơ chế/API khác nhau. Không sao chép search space nguyên xi giữa các thư viện. Hãy kiểm tra ý nghĩa của num_leaves, max_leaves, max_bin, min_child_weight, grow_policy hoặc tham số tương ứng trong đúng implementation.

## 11. Search space cho K-Nearest Neighbors

Các tham số thường gồm n_neighbors, weights, metric, p và leaf_size.

- K nhỏ: nhạy với nhiễu và cấu trúc cục bộ.
- K lớn: mượt hơn nhưng có thể làm mất chi tiết cục bộ.
- weights có thể uniform hoặc distance.
- Với metric Minkowski, p=1 tương ứng Manhattan, p=2 tương ứng Euclidean.

Giới hạn K không vượt quá số mẫu train nhỏ nhất trong các fold. Nếu dùng group/time split có train size thay đổi, cần tính giới hạn theo fold hoặc chọn miền an toàn. KNN nhạy với scale feature; đưa scaler vào pipeline. Không tìm p khi metric không sử dụng p.

## 12. Search space cho K-means và clustering

Clustering thường không có nhãn ground truth. Search space và metric cần phản ánh mục tiêu phân cụm, không chỉ tối đa hóa một chỉ số nội tại.

Các tham số K-means gồm n_clusters, init, n_init, max_iter và tol. Miền K nên dựa trên số nhóm có ý nghĩa, quy mô mẫu và mục đích sử dụng. Có thể khảo sát dải K vừa phải, sau đó xem inertia/elbow, silhouette, độ ổn định và khả năng diễn giải.

Không chọn K chỉ vì silhouette cao nhất nếu kết quả không hữu ích hoặc cụm không ổn định. n_init đủ lớn giúp giảm phụ thuộc vào một khởi tạo kém; khi so sánh K hoặc tham số khác, cần kiểm soát số lần khởi tạo và random seed.

## 13. Search space cho neural networks

Neural network có nhiều nhóm siêu tham số, nên search space dễ bùng nổ.

### 13.1. Kiến trúc

- Số tầng ẩn và số units mỗi tầng.
- Activation.
- Skip/residual connections nếu kiến trúc hỗ trợ.

Không nhất thiết tìm mọi kiến trúc. Bắt đầu từ vài cấu hình hợp với lượng dữ liệu và độ phức tạp bài toán.

### 13.2. Tối ưu hóa

- learning_rate: thường tìm theo log scale.
- batch_size: số nguyên theo tập lựa chọn như 32, 64, 128, 256.
- optimizer: Adam, SGD hoặc biến thể.
- momentum/beta nếu optimizer sử dụng.
- weight_decay: penalty trọng số, thường tìm theo log scale.
- dropout_rate: tỷ lệ trong miền [0,1), chọn các mức vừa phải.

Dropout, weight decay, augmentation và early stopping tương tác với kiến trúc và lượng dữ liệu. Không tăng tất cả cùng lúc mà không có giả thuyết. Có thể cố định kiến trúc baseline, tìm learning rate/weight decay trước, rồi khảo sát dropout hoặc kiến trúc.

Mỗi cấu hình có thể tốn nhiều epoch và GPU memory. Cần đặt ngân sách theo thời gian, dùng pruning/early stopping hoặc successive halving khi phù hợp. Không so sánh cấu hình nếu một cấu hình bị dừng sớm vì lỗi tài nguyên mà không ghi nhận.

## 14. Tham số có điều kiện và search space phân nhánh

| Điều kiện | Tham số liên quan | Ví dụ |
|---|---|---|
| kernel=rbf | gamma | SVM RBF |
| kernel=poly | degree, gamma, coef0 | SVM polynomial |
| bootstrap=True | max_samples | Random Forest |
| penalty=elasticnet | l1_ratio | Logistic Regression solver phù hợp |
| metric=minkowski | p | KNN |

Trong scikit-learn, một list các dictionary trong GridSearchCV/RandomizedSearchCV có thể mô tả các nhánh hợp lệ. Trong thư viện tối ưu khác, dùng conditional space hoặc nhánh if/then tương đương.

Không đưa tham số không được sử dụng vào mọi cấu hình rồi chấp nhận warning. Nó làm kết quả khó diễn giải và có thể khiến số lần thử bị lãng phí.

## 15. Ràng buộc và tính hợp lệ của cấu hình

Trước khi chạy search, xác định:

- Giới hạn theo số mẫu train trong fold.
- Solver có hỗ trợ penalty hay không.
- Bootstrap có bật khi dùng max_samples không.
- Số feature sau preprocessing có đáp ứng max_features không.
- Kích thước batch có hợp với dữ liệu và phần cứng không.
- Tổ hợp kiến trúc có vượt giới hạn memory/time không.
- Giá trị có đúng kiểu và miền mà API chấp nhận không.

Một cấu hình hợp lệ về cú pháp chưa chắc có ý nghĩa thống kê. Ví dụ KNN với K gần bằng toàn bộ train set có thể làm mượt quá mạnh; cây với max_depth rất lớn và min_samples_leaf=1 có thể ghi nhớ dữ liệu.

## 16. Chọn chiến lược tìm kiếm theo hình dạng search space

### 16.1. Grid Search

Grid Search thử mọi tổ hợp trong tập giá trị định trước. Phù hợp khi số chiều ít, tham số rời rạc, miền nhỏ và có ý nghĩa rõ. Số tổ hợp:

\[
N_{grid}=\prod_{j=1}^{p}|V_j|.
\]

Grid thưa trong không gian nhiều chiều có thể bỏ lỡ vùng tốt. Với tham số liên tục, random search thường hiệu quả hơn grid đều.

### 16.2. Random Search

Random Search lấy mẫu cấu hình từ phân phối được định nghĩa. Nó phù hợp với miền liên tục/log-continuous, search space nhiều chiều nhưng chỉ một số tham số thực sự quan trọng, và ngân sách đánh giá cố định.

Chất lượng random search phụ thuộc trực tiếp vào phân phối và khoảng đã chọn. Phân phối sai vẫn tạo ra tìm kiếm kém.

### 16.3. Bayesian Optimization

Bayesian optimization dùng kết quả các lần thử trước để chọn điểm tiếp theo dựa trên surrogate model và acquisition function. Nó hữu ích khi mỗi lần đánh giá tốn kém, số chiều vừa phải và objective tương đối ổn định.

Nó không tự biết miền nào có ý nghĩa; người thiết kế vẫn phải chọn bounds, categorical/conditional dimensions và cách xử lý noise.

### 16.4. Successive Halving và Hyperband

Các phương pháp này cấp ít tài nguyên cho nhiều cấu hình ban đầu, loại dần cấu hình kém và cấp thêm tài nguyên cho cấu hình còn lại. Resource có thể là số mẫu, số epoch hoặc số estimator tùy thuật toán và implementation.

Phương pháp phù hợp khi đánh giá sớm có khả năng dự báo tương đối thứ hạng cuối. Nếu cấu hình học chậm nhưng cuối cùng tốt, loại quá sớm có thể bất lợi.

## 17. Chọn search budget và thứ tự tìm kiếm

Một quy trình thực dụng:

1. Cố định preprocessing và baseline.
2. Tìm tham số chi phối mạnh nhất theo cơ chế thuật toán.
3. Dùng random search rộng để xác định vùng tiềm năng.
4. Thu hẹp hoặc mở rộng bounds dựa trên kết quả và nghiệm ở biên.
5. Tinh chỉnh các tham số tương tác trong vùng đó.
6. Tăng ngân sách cho các cấu hình còn triển vọng.
7. Xác nhận lại bằng CV hoặc test độc lập theo quy trình đã khóa.

Search budget nên tính theo số lần fit, thời gian, memory/GPU và chi phí đánh giá. Với pipeline nhiều bước, một lần fit có thể tốn rất khác nhau giữa các cấu hình.

## 18. Đặt mục tiêu tối ưu (scoring) phù hợp

Search chỉ tối ưu điều được khai báo. Nếu scoring không phù hợp mục tiêu, kết quả tốt nhất vẫn có thể là mô hình sai nhu cầu.

- Classification cân bằng: accuracy hoặc macro-F1 tùy chi phí lỗi.
- Lớp hiếm: recall/precision, PR-AUC hoặc metric theo ngưỡng nghiệp vụ.
- Regression: MAE/RMSE theo chi phí sai số.
- Ranking: NDCG@K hoặc Recall@K.
- Clustering: silhouette kết hợp ổn định và đánh giá nghiệp vụ.

Nếu metric cần threshold, chọn threshold bên trong validation, không trên test. Với nhiều metric, xác định metric chính và metric guardrail trước khi chạy search.

## 19. Pipeline, preprocessing và tên tham số lồng nhau

Search phải fit toàn bộ pipeline trong từng fold: imputer, encoder, scaler, feature selector và estimator. Trong scikit-learn Pipeline, tên tham số bước con có dạng step_name__parameter. Ví dụ model__C là tham số C của bước model; preprocess__num__imputer__strategy là tham số lồng trong các bước tiền xử lý.

Nếu fit scaler, encoder hoặc feature selector trước CV, thông tin từ validation có thể rò rỉ vào train. Search space có đúng miền nhưng pipeline sai vẫn cho kết quả đánh giá không đáng tin.

## 20. Ví dụ Python: conditional search space cho SVM

Ví dụ dùng Pipeline để scale feature và RandomizedSearchCV. Mỗi dictionary mô tả một nhánh kernel hợp lệ; C và gamma được lấy mẫu trên log scale.

~~~python
from scipy.stats import loguniform

from sklearn.model_selection import RandomizedSearchCV, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

pipeline = Pipeline([
    ("scale", StandardScaler()),
    ("model", SVC()),
])

search_space = [
    {
        "model__kernel": ["linear"],
        "model__C": loguniform(1e-4, 1e4),
    },
    {
        "model__kernel": ["rbf"],
        "model__C": loguniform(1e-4, 1e4),
        "model__gamma": loguniform(1e-6, 1e2),
    },
    {
        "model__kernel": ["poly"],
        "model__C": loguniform(1e-4, 1e4),
        "model__gamma": loguniform(1e-6, 1e2),
        "model__degree": [2, 3, 4],
        "model__coef0": [0.0, 0.1, 1.0],
    },
]

cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
svm_search = RandomizedSearchCV(
    estimator=pipeline,
    param_distributions=search_space,
    n_iter=60,
    scoring="f1_macro",
    cv=cv,
    random_state=42,
    n_jobs=-1,
    refit=True,
)
svm_search.fit(X_train, y_train)

print("Best score:", svm_search.best_score_)
print("Best parameters:", svm_search.best_params_)
~~~

Các bounds là điểm bắt đầu cần kiểm tra theo scale dữ liệu và kết quả pilot. Nếu nghiệm tốt nhất nằm sát biên C hoặc gamma, có thể mở rộng bounds; nếu nhiều cấu hình đạt score tương tự, ưu tiên mô hình đơn giản/ổn định hơn. Nếu dữ liệu có group hoặc thời gian, thay StratifiedKFold bằng splitter đúng cấu trúc.

## 21. Ví dụ Python: conditional space cho Random Forest

max_samples chỉ có ý nghĩa khi bootstrap=True, nên tách thành hai nhánh.

~~~python
from scipy.stats import randint

from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import RandomizedSearchCV, StratifiedKFold

forest = RandomForestClassifier(
    random_state=42,
    n_jobs=-1,
)

search_space = [
    {
        "bootstrap": [True],
        "max_samples": [0.6, 0.8, 1.0],
        "n_estimators": [200, 400, 800],
        "max_depth": [None, 6, 12, 20],
        "min_samples_leaf": randint(1, 12),
        "max_features": ["sqrt", "log2", 0.5, 0.8],
    },
    {
        "bootstrap": [False],
        "n_estimators": [200, 400, 800],
        "max_depth": [None, 6, 12, 20],
        "min_samples_leaf": randint(1, 12),
        "max_features": ["sqrt", "log2", 0.5, 0.8],
    },
]

cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
forest_search = RandomizedSearchCV(
    forest,
    param_distributions=search_space,
    n_iter=50,
    scoring="f1_macro",
    cv=cv,
    random_state=42,
    n_jobs=-1,
    refit=True,
)
forest_search.fit(X_train, y_train)

print("Best score:", forest_search.best_score_)
print("Best parameters:", forest_search.best_params_)
~~~

Search space cần điều chỉnh theo số mẫu, số feature và thời gian fit. Nếu dữ liệu mất cân bằng, có thể khảo sát class_weight; nếu dữ liệu có nhóm/thời gian, thay splitter phù hợp và kiểm tra phân phối lớp trong từng fold.

## 22. Ví dụ Python: kiểm tra nghiệm nằm ở biên search space

Nếu cấu hình tốt nhất liên tục nằm ở biên, miền tìm kiếm có thể quá hẹp. Đoạn mã minh họa kiểm tra các tham số có miền dạng danh sách đã khai báo.

~~~python
def report_boundary_hits(best_params, discrete_bounds):
    for name, values in discrete_bounds.items():
        if name not in best_params:
            continue
        selected = best_params[name]
        if not values:
            continue
        at_boundary = selected == values[0] or selected == values[-1]
        if at_boundary:
            print(
                f"{name}={selected!r} is at a search boundary; "
                "review whether the range should be expanded."
            )


discrete_bounds = {
    "model__degree": [2, 3, 4],
    "model__coef0": [0.0, 0.1, 1.0],
}
report_boundary_hits(svm_search.best_params_, discrete_bounds)
~~~

Đây chỉ là cảnh báo để xem xét, không phải quy tắc tự động mở rộng miền. Với phân phối liên tục như loguniform, cần xem phân phối các lần thử và giá trị tốt nhất có nằm sát giới hạn hay không; đồng thời kiểm tra score có thực sự cải thiện về phía biên.

## 23. Phân tích kết quả tìm kiếm

Sau khi search hoàn tất, không chỉ đọc best_params_ và best_score_. Hãy kiểm tra:

- Các cấu hình tốt nhất có score gần nhau hay không.
- Tham số nào làm score thay đổi rõ.
- Nghiệm tốt nhất có nằm ở biên.
- Cấu hình có ổn định giữa các fold không.
- Thời gian fit và độ phức tạp của cấu hình.
- Train score và validation score có gap lớn không.
- Metric theo lớp/segment có suy giảm không.
- Có warning, failed fit hoặc cấu hình không hợp lệ không.

Nếu nhiều cấu hình gần tương đương, có thể ưu tiên cấu hình đơn giản hơn, nhanh hơn hoặc ít nhạy với split hơn. Không nên chọn cấu hình có score cao hơn rất nhỏ nhưng chi phí vận hành tăng mạnh nếu khác biệt không có ý nghĩa thực tế.

## 24. Các lỗi thường gặp khi thiết kế search space

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chọn bounds tùy ý | Bỏ lỡ vùng hữu ích hoặc lãng phí lượt thử | Dựa vào cơ chế, scale và pilot |
| Dùng linear scale cho tham số nhiều bậc độ lớn | Dồn mẫu vào vùng lớn | Dùng log scale |
| Grid quá dày ở nhiều chiều | Bùng nổ tổ hợp | Random/Bayesian/halving |
| Tích mọi tham số thành mọi tổ hợp | Sinh cấu hình không hợp lệ | Conditional search space |
| Tìm tham số không ảnh hưởng nhánh hiện tại | Lãng phí compute | Chia nhánh theo kernel/solver/option |
| Bỏ qua scale feature | Bounds không còn phù hợp | Đặt scaler trong pipeline |
| Không kiểm tra giới hạn theo dữ liệu | KNN K quá lớn hoặc fold lỗi | Ràng buộc theo train size |
| Tối ưu metric không đúng mục tiêu | Chọn mô hình sai nhu cầu | Chọn scoring và guardrail trước |
| Fit preprocessing trước CV | Leakage | Dùng Pipeline |
| Tuning quá nhiều trên một CV | Selection bias | Nested CV hoặc test độc lập |
| Không xem nghiệm ở biên | Search space có thể quá hẹp | Phân tích kết quả và mở rộng có căn cứ |
| Không ghi ngân sách/seed | Khó tái lập | Lưu config, seed, số lần fit và version |

## 25. Quy trình thiết kế search space

1. Xác định mục tiêu dự đoán, metric chính và guardrails.
2. Chọn họ thuật toán dựa trên bài toán và dữ liệu.
3. Liệt kê hyperparameter có tác động thực sự đến cơ chế học.
4. Phân loại kiểu tham số: continuous, integer, categorical, boolean, conditional.
5. Chọn bounds và scale theo ý nghĩa tham số.
6. Ghi các điều kiện phụ thuộc và loại tổ hợp không hợp lệ.
7. Ước lượng số cấu hình/lượt fit và chi phí.
8. Chọn grid, random, Bayesian hoặc successive halving.
9. Đưa preprocessing vào Pipeline và chọn splitter đúng cấu trúc dữ liệu.
10. Chạy pilot, phân tích score và nghiệm ở biên.
11. Thu hẹp/mở rộng search space dựa trên bằng chứng.
12. Chạy search cuối, lưu kết quả và xác nhận trên test độc lập.

## 26. Bài tập thực hành

### Bài tập 1 — Chọn scale cho C và gamma

Bạn dùng SVM RBF cho bài toán phân loại. C và gamma đều dương, có thể thay đổi qua nhiều bậc độ lớn.

1. Vì sao grid tuyến tính từ 1 đến 1000 có thể phân bổ điểm thử kém?
2. Đề xuất miền và phân phối cho C, gamma.
3. Nêu hai yếu tố dữ liệu ảnh hưởng đến bounds.

### Bài tập 2 — Search space có điều kiện

Một nhóm tìm SVM với kernel linear, rbf và poly. Họ đưa C, gamma, degree vào mọi tổ hợp.

1. Tham số nào không cần tìm ở kernel linear?
2. Tham số nào chỉ liên quan đến poly?
3. Thiết kế ba nhánh search space hợp lệ.

### Bài tập 3 — Random Forest

Bạn muốn tìm bootstrap, max_samples, max_depth và min_samples_leaf.

1. Vì sao max_samples cần điều kiện?
2. max_depth và min_samples_leaf kiểm soát độ phức tạp theo cách nào?
3. Vì sao có thể cố định n_estimators đủ lớn trong vòng tìm cấu trúc cây đầu tiên?

### Bài tập 4 — KNN

Train fold nhỏ nhất có 180 mẫu. Search space hiện tại cho n_neighbors từ 5 đến 300.

1. Vấn đề gì có thể xảy ra?
2. Đề xuất miền K an toàn hơn.
3. Cần đặt preprocessing nào trước KNN?

### Bài tập 5 — Learning rate và số vòng boosting

Một nhóm tìm learning_rate từ 0,01 đến 0,5 và n_estimators từ 50 đến 200 độc lập.

1. Vì sao hai tham số này có tương tác?
2. Đề xuất cách thiết kế search space hoặc early stopping.
3. Nếu nghiệm tốt nhất có learning rate nhỏ nhất và n_estimators lớn nhất, cần làm gì?

### Bài tập 6 — Chọn search strategy

Một neural network có 8 siêu tham số, mỗi lần train tốn 30 phút GPU. Nhóm có ngân sách 12 giờ.

1. Vì sao grid search không phù hợp?
2. Đề xuất cách phân bổ ngân sách ban đầu.
3. Successive halving có thể giúp gì và có rủi ro gì?

## 27. Gợi ý tự đối chiếu

### Đáp án Bài tập 1

Grid tuyến tính đặt nhiều điểm ở vùng giá trị lớn và có thể bỏ qua khác biệt theo bậc độ lớn. Có thể dùng loguniform, ví dụ C từ 10^-4 đến 10^4, gamma từ 10^-6 đến 10^2 làm miền pilot; sau đó điều chỉnh theo scale feature, số chiều, số mẫu và score. Bounds phải được xác nhận từ kết quả, không xem đây là mặc định cho mọi dataset.

### Đáp án Bài tập 2

Kernel linear không dùng gamma hoặc degree. Kernel RBF dùng C và gamma. Kernel poly dùng C, gamma, degree và có thể coef0. Tách thành ba dictionary để mỗi nhánh chỉ chứa tham số có ý nghĩa.

### Đáp án Bài tập 3

max_samples chỉ được sử dụng khi bootstrap=True trong RandomForest. max_depth giới hạn số tầng, min_samples_leaf yêu cầu mỗi lá có đủ mẫu và giúp tránh các vùng quá nhỏ. Có thể cố định n_estimators đủ lớn để giảm nhiễu do số cây trong khi tìm cấu trúc; sau đó kiểm tra độ ổn định và chi phí theo số cây.

### Đáp án Bài tập 4

K=300 vượt số mẫu train của một fold và không hợp lệ. Chọn miền không vượt 180, tốt hơn là dùng giới hạn thấp hơn có chủ đích để giữ KNN còn tính cục bộ; ví dụ thử dải số lẻ từ 3 đến 75 tùy bài toán. Dùng StandardScaler hoặc phép scale phù hợp trong Pipeline vì khoảng cách nhạy với đơn vị feature.

### Đáp án Bài tập 5

Learning rate quyết định mức đóng góp của mỗi learner; learning rate nhỏ thường cần nhiều vòng hơn để đạt cùng mức fit. Có thể tìm learning rate theo log scale, cho phép n_estimators lớn và dùng early stopping/validation. Nghiệm ở biên gợi ý bounds có thể chưa đủ rộng; kiểm tra score theo vùng, tăng ngân sách hoặc mở rộng có kiểm soát trước khi kết luận.

### Đáp án Bài tập 6

8 chiều với miền nhiều giá trị tạo tích tổ hợp rất lớn, không phù hợp grid. Có thể dành một phần ngân sách cho random search thăm dò các tham số theo log/categorical, sau đó dùng Bayesian optimization hoặc successive halving cho vùng tiềm năng. Successive halving cấp ít epoch cho nhiều cấu hình rồi tăng tài nguyên cho cấu hình tốt; rủi ro là loại nhầm cấu hình học chậm nhưng cuối cùng tốt, nên cần chọn resource và rung phù hợp.

## 28. Checklist trước khi chạy hyperparameter search

- [ ] Đã xác định metric chính và guardrails.
- [ ] Đã phân biệt model parameters với hyperparameters.
- [ ] Đã liệt kê tham số có ảnh hưởng thực sự đến thuật toán.
- [ ] Đã chọn kiểu và bounds theo cơ chế/scale.
- [ ] Đã dùng log scale cho tham số dương nhiều bậc độ lớn khi phù hợp.
- [ ] Đã mô tả conditional parameters và loại tổ hợp không hợp lệ.
- [ ] Đã kiểm tra giới hạn theo số mẫu, số feature và phần cứng.
- [ ] Đã đặt preprocessing và feature selection trong Pipeline.
- [ ] Đã chọn splitter đúng cho group/time/class imbalance.
- [ ] Đã ước lượng số lượt fit và ngân sách.
- [ ] Đã chọn search strategy phù hợp số chiều và chi phí.
- [ ] Đã ghi random seed và version thư viện.
- [ ] Đã kiểm tra warning, failed fit và nghiệm ở biên.
- [ ] Đã xem phân phối score, độ ổn định và độ phức tạp mô hình.
- [ ] Đã dùng nested CV hoặc test độc lập để đánh giá quá trình tuning.
- [ ] Đã lưu search space và kết quả để tái lập.

**Không gian tìm kiếm là giả thuyết có cấu trúc về cách thuật toán phản ứng với siêu tham số.** Hãy bắt đầu từ cơ chế mô hình, chọn đúng kiểu và thang giá trị, biểu diễn các điều kiện phụ thuộc, rồi dùng chiến lược tìm kiếm phù hợp ngân sách. Kết quả search chỉ đáng tin khi pipeline và cách chia dữ liệu không rò rỉ, metric phản ánh mục tiêu thực tế và cấu hình được xác nhận trên dữ liệu chưa tham gia lựa chọn.
