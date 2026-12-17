# Grid search và random search dưới ngân sách cố định

Trong chương **Tìm siêu tham số** của học phần **AI_MACHINE_LEARNING**, mô hình học máy thường có các siêu tham số cần được chọn trước hoặc trong quá trình huấn luyện. Ví dụ, logistic regression có tham số điều chuẩn $C$; decision tree có độ sâu tối đa; random forest có số cây và số feature được xét tại mỗi lần chia; mô hình nearest neighbors có số láng giềng $k$ và cách đo khoảng cách. Các giá trị này ảnh hưởng đến độ phù hợp, khả năng khái quát và chi phí huấn luyện.

**Grid search** định nghĩa một tập hữu hạn các giá trị cho từng siêu tham số rồi đánh giá mọi tổ hợp. **Random search** định nghĩa phân phối hoặc danh sách giá trị cho từng siêu tham số rồi lấy ngẫu nhiên một số cấu hình. Khi ngân sách tính toán có giới hạn, hai phương pháp cần được so sánh theo cùng số cấu hình hoặc cùng ngân sách tài nguyên, trên cùng giao thức validation.

Grid search dễ giải thích và hữu ích khi không gian tìm kiếm nhỏ, có cấu trúc rời rạc rõ ràng. Random search thường khám phá hiệu quả hơn khi không gian có nhiều chiều hoặc chỉ một vài siêu tham số ảnh hưởng mạnh. Tuy nhiên, random search không bảo đảm tìm được cấu hình tốt; grid search cũng có thể bỏ lỡ vùng tốt nếu lưới quá thưa hoặc khoảng giá trị không hợp lý. Chất lượng tìm kiếm phụ thuộc vào cách xác định search space và cách đánh giá, không chỉ tên thuật toán.

Bài học này tập trung vào cách xác định ngân sách, thiết kế miền tìm kiếm, so sánh hai phương pháp một cách công bằng, tránh leakage trong cross-validation và chọn cấu hình theo metric phù hợp. Ví dụ Python dùng scikit-learn để đánh giá GridSearchCV và RandomizedSearchCV trên cùng các fold.

Học phần **AI_MACHINE_LEARNING** hướng đến việc chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Tìm siêu tham số là một phần của quy trình thực nghiệm: cần xác định mục tiêu, giới hạn chi phí và giữ đánh giá cuối độc lập.

Sau bài học, bạn có thể:

1. Phân biệt tham số mô hình và siêu tham số.
2. Tính số cấu hình của một grid và quy đổi thành số lượt fit.
3. Xác định ngân sách theo số cấu hình, số lượt fit hoặc thời gian/tài nguyên.
4. Thiết kế search space cho giá trị liên tục, rời rạc, phân loại và có điều kiện.
5. Giải thích ưu/nhược điểm của grid search và random search.
6. So sánh hai phương pháp dưới cùng ngân sách và cùng các fold.
7. Đặt preprocessing trong pipeline và tránh dùng test để tuning.
8. Đánh giá, lưu và tái lập cấu hình tốt nhất bằng Python/scikit-learn.

## 1. Tham số và siêu tham số

### 1.1. Tham số mô hình (model parameters)

Tham số mô hình được học từ dữ liệu trong quá trình fit:

- Hệ số và intercept của logistic regression.
- Trọng số trong mạng neural.
- Ngưỡng chia và cấu trúc nhánh trong decision tree.
- Các prototype hoặc vector đại diện được lưu trong mô hình.

Ký hiệu chung là $\theta$. Thuật toán huấn luyện tìm $\theta$ để tối ưu loss hoặc objective.

### 1.2. Siêu tham số (hyperparameters)

Siêu tham số là các lựa chọn điều khiển cấu trúc hoặc quy trình học, thường được xác định trước mỗi lần fit:

- C hoặc alpha: mức điều chuẩn.
- max_depth: độ sâu tối đa của cây.
- n_estimators: số cây trong ensemble.
- min_samples_leaf: số mẫu tối thiểu tại lá.
- n_neighbors: số láng giềng trong KNN.
- learning_rate: bước cập nhật trong một số thuật toán.
- batch_size, dropout, số layer hoặc số hidden units.

Một số siêu tham số được cập nhật theo lịch trong quá trình huấn luyện, nhưng vẫn là lựa chọn của thuật toán chứ không phải trọng số được tối ưu trực tiếp bằng cùng objective.

### 1.3. Vì sao phải tìm siêu tham số?

Một mô hình có thể:

- Underfit khi regularization quá mạnh hoặc mô hình quá đơn giản.
- Overfit khi mô hình quá phức tạp so với lượng dữ liệu.
- Huấn luyện chậm hoặc không ổn định do learning rate không phù hợp.
- Nhạy với cách đo khoảng cách hoặc số láng giềng.
- Có hiệu năng khác nhau đáng kể khi thay ngưỡng/độ sâu/số cây.

Tìm siêu tham số giúp chọn cấu hình phù hợp với dữ liệu và mục tiêu, nhưng không sửa được dữ liệu sai, leakage, nhãn nhiễu hoặc feature không có tín hiệu.

### 1.4. Search objective

Ta định nghĩa một hàm đánh giá:

$$
f(\lambda)=\text{ValidationScore của cấu hình }\lambda,
$$

trong đó $\lambda$ là vector siêu tham số. Tùy metric, mục tiêu có thể là:

$$
\lambda^*=\arg\max_{\lambda\in\Lambda}f(\lambda)
$$

hoặc:

$$
\lambda^*=\arg\min_{\lambda\in\Lambda}f(\lambda).
$$

Ví dụ, tối đa hóa macro-F1 hoặc tối thiểu hóa RMSE. Cần xác định metric chính trước khi tìm kiếm; nếu chọn cấu hình theo nhiều metric sau khi xem kết quả, quy trình có thể bị selection bias.

## 2. Ngân sách tìm kiếm cố định

Ngân sách là lượng tài nguyên tối đa được phép sử dụng để đánh giá các cấu hình. "Cùng ngân sách" phải được định nghĩa rõ, vì cùng số cấu hình không luôn có cùng thời gian chạy.

### 2.1. Ngân sách theo số cấu hình

Gọi $B$ là số cấu hình siêu tham số được đánh giá. Ví dụ:

- Grid search đánh giá 24 tổ hợp.
- Random search lấy ngẫu nhiên 24 cấu hình.

Đây là cách so sánh đơn giản khi mỗi cấu hình có chi phí fit tương đương.

### 2.2. Ngân sách theo số lượt fit

Nếu mỗi cấu hình được đánh giá bằng $k$-fold CV, một cấu hình cần khoảng $k$ lượt fit:

$$
N_{\mathrm{fits}}=B\cdot k.
$$

Nếu có $R$ lần lặp CV:

$$
N_{\mathrm{fits}}=B\cdot k\cdot R.
$$

Ví dụ 20 cấu hình với 5-fold CV cần khoảng 100 lượt fit cho mỗi search method. Cần tính thêm refit trên toàn bộ development data nếu refit được bật.

### 2.3. Ngân sách theo thời gian hoặc compute

Trong thực tế, mỗi cấu hình có thể có chi phí khác nhau. Một cây nông fit nhanh hơn một mạng neural lớn; số feature, kích thước batch và số epoch cũng ảnh hưởng thời gian.

Có thể định nghĩa ngân sách:

- Wall-clock time tối đa.
- Tổng CPU/GPU hours.
- Tổng số epoch hoặc gradient steps.
- Số lượt fit có trọng số theo chi phí.
- Giới hạn bộ nhớ hoặc số accelerator.

Nếu mục tiêu là so sánh hiệu quả sử dụng tài nguyên, nên báo cả số cấu hình, số lượt fit, thời gian và phần cứng. Hai phương pháp đánh giá cùng 30 cấu hình chưa chắc tiêu thụ cùng compute.

### 2.4. Ngân sách cần bao gồm chi phí validation

Một cấu hình đánh giá bằng 10-fold tốn hơn cấu hình chỉ fit một lần. Khi so sánh search method, giữ cùng CV splitter, metric, preprocessing và số fold để ngân sách có ý nghĩa.

Nếu một phương pháp dùng 5-fold còn phương pháp kia dùng 10-fold, điểm số không chỉ khác do cách tìm kiếm mà còn do độ chính xác/chi phí đánh giá.

### 2.5. Ngân sách cố định và dừng sớm

Một số estimator có thể dừng sớm trong quá trình fit. Khi đó số epoch thực tế khác nhau giữa cấu hình. Cần quyết định trước:

- Ngân sách là số candidate hay tổng compute?
- Có cho phép early stopping không?
- Validation nào được dùng để dừng?
- Chi phí refit có tính vào ngân sách không?

Không nên dùng validation fold bên ngoài để điều khiển early stopping nếu fold đó đang được dùng làm điểm đánh giá cuối cho candidate. Cần một cơ chế validation nội bộ hoặc thiết kế CV phù hợp.

## 3. Thiết kế không gian tìm kiếm (search space)

Chất lượng của grid/random search phụ thuộc mạnh vào miền giá trị được đưa vào tìm kiếm.

### 3.1. Giá trị rời rạc

Một siêu tham số có tập lựa chọn hữu hạn:

$$
\Lambda_j=\{v_1,v_2,\ldots,v_m\}.
$$

Ví dụ:

- criterion: gini, entropy.
- max_features: sqrt, log2.
- class_weight: None, balanced.
- n_neighbors: 3, 5, 7, 9.

Các giá trị phải hợp lệ với estimator và phiên bản thư viện đang dùng.

### 3.2. Giá trị liên tục

Siêu tham số có thể nằm trong một khoảng:

$$
\lambda_j\in[a,b].
$$

Ví dụ:

- Learning rate.
- Dropout rate.
- Regularization strength.
- Subsample ratio.

Grid search cần rời rạc hóa khoảng liên tục thành một số điểm. Random search có thể lấy mẫu từ phân phối liên tục.

### 3.3. Log-uniform distribution

Nhiều siêu tham số có ảnh hưởng theo bậc độ lớn, ví dụ regularization hoặc learning rate. Khi đó lấy mẫu đều trên thang tuyến tính có thể tập trung quá nhiều ở vùng giá trị lớn.

Với log-uniform trên $[a,b]$:

$$
\log \lambda\sim U(\log a,\log b).
$$

Tương đương:

$$
\lambda=\exp(U(\log a,\log b)).
$$

Ví dụ khoảng $[10^{-5},10^1]$ sẽ được khám phá theo nhiều bậc độ lớn. Chỉ dùng log scale khi tham số dương và tỷ lệ thay đổi có ý nghĩa hơn chênh lệch tuyệt đối.

### 3.4. Integer và count parameters

Các tham số như max_depth, n_estimators, min_samples_leaf là số nguyên. Chọn phạm vi dựa trên quy mô dữ liệu, chi phí và đặc tính mô hình.

Không phải lúc nào cũng cần thử mọi số nguyên. Có thể chọn một tập thưa hoặc dùng phân phối rời rạc.

### 3.5. Conditional hyperparameters

Một số siêu tham số chỉ hợp lệ khi tham số khác nhận giá trị nhất định:

- degree chỉ có ý nghĩa với polynomial kernel.
- gamma chỉ áp dụng cho một số kernel của SVM.
- l1_ratio chỉ có ý nghĩa với elastic-net penalty.
- Một số optimizer có tham số riêng.

Không nên tạo một Cartesian grid chứa các tổ hợp vô nghĩa. Có thể định nghĩa danh sách grid theo từng nhánh cấu hình hoặc dùng các phân phối/không gian có điều kiện.

### 3.6. Miền tìm kiếm phải có căn cứ

Nguồn để xác định search space:

- Kiến thức về thuật toán.
- Đơn vị và scale của dữ liệu.
- Kết quả baseline.
- Kết quả các lần chạy thăm dò.
- Giới hạn vận hành và tài nguyên.
- Tài liệu kỹ thuật của estimator.

Miền quá hẹp có thể bỏ lỡ vùng tốt; miền quá rộng lãng phí ngân sách vào cấu hình vô lý. Hãy ghi lại lý do chọn min/max và phân phối.

## 4. Grid search

Grid search đánh giá tất cả tổ hợp trong một lưới giá trị được xác định trước.

### 4.1. Số lượng cấu hình

Nếu có $p$ siêu tham số và tham số thứ $j$ có $n_j$ giá trị, tổng số cấu hình:

$$
N_{\mathrm{grid}}=\prod_{j=1}^{p}n_j.
$$

Ví dụ:

- C có 4 giá trị.
- penalty có 2 giá trị.
- class_weight có 2 giá trị.

Tổng cộng:

$$
N_{\mathrm{grid}}=4\cdot2\cdot2=16.
$$

Với 5-fold CV, số lượt fit là khoảng 80, chưa tính refit.

### 4.2. Ưu điểm

- Bao phủ đầy đủ mọi tổ hợp trong lưới.
- Dễ tái lập và giải thích.
- Hữu ích khi số siêu tham số ít và miền tìm kiếm rời rạc nhỏ.
- Dễ phân tích ảnh hưởng của từng giá trị và tương tác giữa các tham số nếu lưới đủ bao phủ.
- Không phụ thuộc vào random sampling để chọn candidate.

### 4.3. Nhược điểm

- Số cấu hình tăng theo tích số lượng giá trị từng chiều.
- Lãng phí ngân sách khi nhiều tham số ít ảnh hưởng.
- Phải rời rạc hóa tham số liên tục; vùng tối ưu có thể nằm giữa các điểm grid.
- Lưới thưa có thể bỏ lỡ tương tác hoặc vùng tốt.
- Thử đồng đều mọi chiều dù mức độ quan trọng khác nhau.

### 4.4. Grid search dưới ngân sách B

Nếu $N_{\mathrm{grid}}>B$, không thể đánh giá toàn bộ grid mà vẫn giữ ngân sách. Có thể:

1. Giảm số chiều bằng kiến thức miền.
2. Thu hẹp khoảng giá trị sau baseline.
3. Chọn ít mức đại diện hơn cho mỗi chiều.
4. Tạo grid thưa với tổng cấu hình không vượt B.

Không nên âm thầm đánh giá một phần grid theo thứ tự rồi gọi đó là exhaustive grid search. Nếu chỉ chạy một phần, cần mô tả rõ cách chọn phần đó.

### 4.5. Grid thưa và tìm kiếm nhiều giai đoạn

Một cách thực hành là dùng grid thưa để tìm vùng tốt, sau đó tạo grid tinh hơn quanh vùng đó. Mỗi giai đoạn có ngân sách riêng; tổng ngân sách phải được ghi nhận.

Ví dụ, thử C = 0,01; 1; 100 trước. Nếu vùng C=1 tốt hơn, giai đoạn sau thử C = 0,3; 0,5; 1; 2; 3. Cần tránh điều chỉnh search space quá nhiều dựa trên final test.

## 5. Random search

Random search lấy một số cấu hình từ phân phối đã định nghĩa cho từng siêu tham số. Mỗi candidate là một vector giá trị, được đánh giá bằng cùng giao thức validation.

### 5.1. Cách hoạt động

Với ngân sách $B$:

1. Xác định search space hoặc phân phối cho từng tham số.
2. Lấy ngẫu nhiên $B$ cấu hình.
3. Fit và đánh giá từng cấu hình.
4. Chọn cấu hình có validation score tốt nhất theo metric đã định.

Random search có thể lấy mẫu đều, log-uniform, phân phối rời rạc hoặc phân phối khác phù hợp với tham số.

### 5.2. Ưu điểm

- Ngân sách được kiểm soát trực tiếp bằng số lần lấy mẫu.
- Có thể khám phá liên tục mà không cần tạo lưới dày.
- Hiệu quả khi chỉ một vài chiều thực sự quan trọng.
- Dễ mở rộng cho không gian nhiều chiều.
- Dễ điều chỉnh phân phối theo kiến thức miền.

### 5.3. Nhược điểm

- Kết quả phụ thuộc random seed và candidate được lấy.
- Có thể lấy nhiều cấu hình kém hoặc gần trùng nhau.
- Không bảo đảm phủ đều mọi vùng hoặc tìm thấy optimum.
- Khó diễn giải đầy đủ tương tác nếu ngân sách nhỏ.
- Phân phối lấy mẫu không hợp lý sẽ làm lãng phí ngân sách.

### 5.4. Vì sao random search có thể hiệu quả hơn grid?

Giả sử có 10 siêu tham số nhưng chỉ 2 tham số ảnh hưởng mạnh. Grid với 5 giá trị mỗi chiều cần:

$$
5^{10}=9.765.625
$$

cấu hình nếu xét đầy đủ.

Với ngân sách 100 cấu hình, grid đầy đủ không khả thi. Random search lấy 100 vector từ phân phối đã định nghĩa có cơ hội khám phá nhiều giá trị khác nhau của hai chiều quan trọng, thay vì buộc mỗi chiều nhận một số mức grid cố định.

Điều này không có nghĩa random search luôn tốt hơn. Nếu chỉ có 1–2 tham số rời rạc với ít giá trị, grid có thể bao phủ toàn bộ không gian trong ngân sách và cho kết quả có thể kiểm tra đầy đủ.

### 5.5. Lấy mẫu không hoàn lại hay có hoàn lại?

Với danh sách rời rạc, cần chú ý cách lấy mẫu. Một số triển khai random search có thể lấy cấu hình từ không gian hữu hạn mà không lặp khi có thể; với phân phối liên tục, xác suất trùng chính xác rất nhỏ nhưng hai candidate có thể gần nhau.

Nếu search space nhỏ hơn ngân sách, số candidate thực tế có thể bị giới hạn bởi số cấu hình duy nhất. Cần kiểm tra số candidate được đánh giá thay vì chỉ nhìn tham số n_iter.

## 6. So sánh grid search và random search dưới cùng ngân sách

So sánh công bằng cần giữ cố định những yếu tố ảnh hưởng đến chi phí và độ khó đánh giá.

### 6.1. Cùng số candidate

Đặt:

$$
B_{\mathrm{grid}}=B_{\mathrm{random}}=B.
$$

Grid phải có đúng B tổ hợp; RandomizedSearchCV lấy n_iter=B candidate. Nếu grid có ít hơn B, không nên so sánh như hai phương pháp đã dùng cùng số lần thử.

### 6.2. Cùng folds và scoring

Dùng cùng:

- Train/development data.
- CV splitter và fold indices.
- Preprocessing pipeline.
- Scoring metric và hướng tối ưu.
- Quy tắc xử lý lỗi fit.
- Giới hạn tài nguyên song song.

Nếu dùng cùng folds, chênh lệch score ít bị nhiễu bởi cách chia khác nhau.

### 6.3. Cùng ngân sách fit

Nếu mỗi candidate dùng k-fold CV, hai phương pháp có số lượt fit tương đương khi cùng B và k. Nếu estimator có early stopping hoặc chi phí candidate khác nhau, hãy báo thêm tổng thời gian và compute.

### 6.4. Cùng ngân sách thời gian

Nếu mục tiêu là "tìm được cấu hình tốt nhất trong 30 phút", nên đo wall-clock time trên cùng phần cứng và cùng mức song song. Candidate count có thể khác nhau nếu thời gian fit mỗi candidate khác nhau.

Không nên so sánh wall-clock time khi một phương pháp chạy song song nhiều worker hơn phương pháp kia mà không nêu rõ.

### 6.5. Metric so sánh

Có thể so sánh:

- Best CV score tìm được trong ngân sách.
- Mean/std của CV score cho candidate tốt nhất.
- Thời gian đến candidate tốt nhất.
- Độ ổn định qua nhiều random seeds.
- Khoảng cách giữa best score và baseline.

Best CV score có selection bias vì là giá trị lớn nhất trong nhiều lần thử. Nó phù hợp để chọn candidate trong development, nhưng không phải ước lượng độc lập cuối cùng. Dùng outer CV hoặc test holdout độc lập để đánh giá quy trình.

### 6.6. Lặp nhiều seed cho random search

Một lần random search có thể may mắn hoặc không. Khi nghiên cứu phương pháp tìm kiếm, lặp random search với nhiều seed và báo:

- Best score mỗi seed.
- Mean/std của best score.
- Số candidate.
- Thời gian/compute.
- Tỷ lệ tìm được cấu hình đạt ngưỡng.

Nếu ngân sách tổng cố định, cần phân bổ giữa số seed và số candidate mỗi seed; không nhân số lần lặp mà quên tính lại chi phí.

## 7. Chọn phương pháp theo cấu trúc search space

| Đặc điểm search space | Phương pháp nên cân nhắc | Lý do |
| --- | --- | --- |
| Ít tham số, tập giá trị nhỏ | Grid search | Có thể duyệt hết trong ngân sách. |
| Nhiều chiều, chỉ vài chiều quan trọng | Random search | Khám phá nhiều giá trị ở chiều quan trọng. |
| Tham số liên tục theo nhiều bậc độ lớn | Random search với log distribution | Không cần lưới dày trên thang tuyến tính. |
| Tham số phân loại ít lựa chọn | Grid search hoặc random discrete | Dễ bao phủ đầy đủ. |
| Tham số có điều kiện | Nhiều grid theo nhánh hoặc random có điều kiện | Tránh tổ hợp không hợp lệ. |
| Ngân sách candidate rất nhỏ | Search space gọn và có căn cứ | Giảm candidate lãng phí. |
| Cần tái lập chính xác một tập candidate | Grid hoặc lưu candidate list/seed | Dễ tái chạy và kiểm toán. |

Grid và random không loại trừ nhau. Có thể dùng random search để tìm vùng có triển vọng rồi dùng grid cục bộ để tinh chỉnh; phải ghi nhận tổng ngân sách của cả hai giai đoạn.

## 8. Validation trong quá trình tìm kiếm

Mỗi candidate cần được đánh giá trên dữ liệu không dùng để fit candidate đó. Nếu score dùng để chọn siêu tham số, nó là validation score và có thể lạc quan sau nhiều lần thử.

### 8.1. Holdout validation

Một cách đơn giản:

1. Tách development data thành train và validation.
2. Mỗi candidate fit trên train.
3. Đánh giá trên validation.
4. Chọn candidate tốt nhất.
5. Fit lại candidate đã chọn trên toàn bộ development data.
6. Đánh giá một lần trên test độc lập.

Holdout phù hợp khi dữ liệu đủ lớn và một validation split đại diện. Kết quả có thể nhạy với một lần chia.

### 8.2. Cross-validation

Với dữ liệu vừa/nhỏ, mỗi candidate có thể được đánh giá bằng k-fold CV:

$$
Score(\lambda)=\frac{1}{k}\sum_{i=1}^{k}
Score_i(\lambda).
$$

Mỗi candidate dùng cùng folds để giảm nhiễu khi so sánh. Nếu dữ liệu mất cân bằng, có thể dùng StratifiedKFold; nếu có nhóm hoặc thời gian, dùng splitter tương ứng.

### 8.3. Selection bias

Khi thử càng nhiều candidate, càng có khả năng một candidate đạt score cao do may mắn. Vì vậy:

- Best CV score là tiêu chí chọn trong development, không phải kết quả cuối không thiên lệch.
- Nếu cần ước lượng toàn bộ quy trình tuning, dùng nested CV.
- Nếu có đủ dữ liệu, giữ final test độc lập và chỉ mở sau khi chốt search space, metric và cấu hình.

### 8.4. Không dùng test để mở rộng search space

Nếu xem test score rồi quyết định thử C lớn hơn, thay metric hoặc đổi preprocessing, test đã tham gia vào model selection. Cần dùng validation để điều chỉnh search space. Nếu test đã bị sử dụng lặp lại, cần một test mới độc lập cho báo cáo cuối.

## 9. Tránh leakage và giữ pipeline đúng trong từng fold

Tìm kiếm siêu tham số thường lặp lại hàng chục hoặc hàng trăm lần. Một lỗi leakage nhỏ có thể ảnh hưởng toàn bộ kết luận.

### 9.1. Fit preprocessing bên trong pipeline

Imputer, scaler, encoder, feature selector và dimensionality reduction phải được fit trên train fold của từng lần đánh giá. Đặt chúng trong Pipeline giúp GridSearchCV/RandomizedSearchCV fit lại đúng trong từng fold.

### 9.2. Resampling chỉ trên train fold

SMOTE, oversampling hoặc undersampling phải nằm trong pipeline hỗ trợ resampling và chỉ fit trên train fold. Không resample toàn bộ development data trước CV.

### 9.3. Feature selection và target encoding

Feature selection dựa trên target phải được fit trong mỗi train fold. Target encoding cần out-of-fold encoding hoặc cơ chế chống leakage phù hợp; không tính target mean trên toàn bộ dữ liệu rồi đưa vào CV.

### 9.4. Group và time leakage

Splitter cần phản ánh đơn vị triển khai:

- GroupKFold/StratifiedGroupKFold cho thực thể có nhiều bản ghi.
- TimeSeriesSplit hoặc rolling-origin cho dự báo tương lai.
- Split theo domain nếu mục tiêu là chuyển sang nguồn mới.

Pipeline không sửa được một splitter sai. Phải kiểm tra cả ranh giới mẫu và ranh giới thông tin.

## 10. Chọn metric và xử lý nhiều mục tiêu

### 10.1. Metric phải gắn với mục tiêu

Classification:

- Accuracy khi các lớp cân bằng và chi phí lỗi tương đương.
- Balanced accuracy hoặc macro-F1 khi cần cân bằng đóng góp các lớp.
- Precision/recall khi false positive và false negative có chi phí khác nhau.
- ROC-AUC/PR-AUC khi đánh giá khả năng xếp hạng xác suất/điểm.

Regression:

- MAE nếu muốn sai số tuyệt đối dễ diễn giải.
- RMSE nếu sai số lớn cần bị phạt mạnh hơn.
- R-squared để so sánh với baseline trung bình, nhưng có thể âm trên validation/test.

### 10.2. Một metric chính

Định nghĩa metric chính trước khi search. Có thể báo thêm metric phụ để hiểu trade-off, nhưng không chọn metric chính sau khi xem candidate nào thắng.

### 10.3. Multi-metric search

Khi có nhiều metric, có thể:

- Chọn một metric chính và dùng metric khác làm ràng buộc.
- Chọn theo ngưỡng nghiệp vụ, ví dụ recall tối thiểu rồi tối ưu precision.
- Dùng refit callable để chọn candidate theo quy tắc đã định trước.

Không nên đơn giản lấy trung bình các metric có thang đo khác nhau nếu chưa có lý do.

### 10.4. Tie-break và candidate tương đương

Nếu nhiều candidate có score gần nhau, có thể ưu tiên:

- Mô hình đơn giản hơn.
- Ít feature hoặc ít tham số hơn.
- Thời gian inference thấp hơn.
- Ít nhạy với seed hoặc split.
- Dễ giải thích và vận hành hơn.

Quy tắc tie-break cần được định nghĩa trước khi xem test. Một score tốt hơn rất nhỏ có thể không đáng đánh đổi chi phí và độ phức tạp.

## 11. Reproducibility và quản lý kết quả tìm kiếm

Một lần search cần đủ thông tin để chạy lại và giải thích vì sao candidate được chọn.

### 11.1. Ghi lại cấu hình

Lưu:

- Model/estimator và phiên bản thư viện.
- Search space đầy đủ.
- Search method và số candidate.
- Random seed.
- CV splitter và fold indices.
- Scoring metric và hướng tối ưu.
- Pipeline/preprocessing.
- Best params, best CV score và các kết quả candidate.
- Thời gian, số lượt fit, phần cứng nếu liên quan.

### 11.2. Candidate list

Với random search, seed giúp tái tạo candidate trong cùng môi trường thư viện, nhưng để kiểm toán chắc chắn hơn, hãy lưu danh sách candidate đã thực sự đánh giá. Phiên bản thư viện hoặc cách sinh mẫu có thể thay đổi.

### 11.3. Failed fits

Một số candidate có thể không hợp lệ hoặc không hội tụ. Quy định rõ:

- Lỗi cấu hình không hợp lệ được loại khỏi search space trước khi chạy.
- Lỗi fit do dữ liệu/thuật toán cần được ghi nhận và điều tra.
- Không thay tất cả lỗi bằng score mặc định mà không cảnh báo.
- Dùng error_score phù hợp và kiểm tra warning/failed fits.

Nếu nhiều candidate thất bại, kết quả search không phản ánh toàn bộ không gian đã định nghĩa.

### 11.4. Parallelism

GridSearchCV và RandomizedSearchCV có thể chạy song song qua n_jobs. Nhưng cần tránh oversubscription khi estimator cũng chạy đa luồng. Chạy song song làm giảm thời gian thực tế nhưng không giảm số lượt fit hoặc tổng compute.

Khi so sánh wall-clock time, dùng cùng số worker, phần cứng và giới hạn thread.

## 12. Quy trình tìm kiếm dưới ngân sách cố định

Một quy trình có thể tái sử dụng:

1. **Xác định mục tiêu:** metric chính, đơn vị split và câu hỏi triển khai.
2. **Lập baseline:** đo hiệu năng mặc định và xác định vùng tham số hợp lý.
3. **Thiết kế search space:** kiểu giá trị, khoảng, phân phối và điều kiện hợp lệ.
4. **Đặt ngân sách:** số candidate, số lượt fit hoặc compute time.
5. **Khóa giao thức đánh giá:** cùng folds, pipeline, metric và seed.
6. **Chạy grid/random:** lưu candidate và kết quả đầy đủ.
7. **Chẩn đoán:** kiểm tra failed fits, score theo fold, thời gian và candidate gần nhau.
8. **Chọn candidate:** theo metric chính và quy tắc tie-break đã định.
9. **Fit lại:** dùng toàn bộ development data.
10. **Đánh giá cuối:** mở test độc lập sau khi khóa quy trình.
11. **Báo cáo:** nêu search space, ngân sách, best params, score, độ biến động và giới hạn.

### 12.1. Ví dụ tính ngân sách

Giả sử:

- Ngân sách $B=24$ candidate.
- CV có $k=5$ folds.
- Một lần refit candidate cuối trên toàn bộ development data.

Số lượt fit trong search:

$$
N_{\mathrm{search}}=24\cdot5=120.
$$

Nếu refit best estimator:

$$
N_{\mathrm{total}}=120+1=121.
$$

Nếu mỗi fit trung bình mất 20 giây, thời gian tuần tự ước tính khoảng 2.420 giây, chưa tính overhead, scoring và song song. Ước tính này giúp lập ngân sách, không thay thế đo thời gian thực.

### 12.2. Khi nào nên dừng tìm kiếm?

Dừng khi:

- Đã hết ngân sách được định trước.
- Candidate mới không cải thiện đủ mức có ý nghĩa.
- Search space đã được khám phá đủ cho câu hỏi hiện tại.
- Đạt ngưỡng hiệu năng và constraint nghiệp vụ.
- Chi phí tiếp tục tìm kiếm lớn hơn lợi ích dự kiến.

Không dừng chỉ vì một candidate có score cao bất thường; kiểm tra độ ổn định và xác nhận trên đánh giá độc lập.

## 13. Thực hành Python: so sánh GridSearchCV và RandomizedSearchCV

Ví dụ dưới đây dùng logistic regression trên dữ liệu phân loại mất cân bằng. Ta:

1. Tách test trước khi tuning.
2. Định nghĩa grid gồm đúng 10 candidate.
3. Đặt random search có n_iter bằng 10.
4. Dùng cùng development data, cùng danh sách fold và cùng scoring.
5. Chọn phương pháp/candidate bằng validation score.
6. Đánh giá mô hình được chọn trên test sau khi đã khóa quy trình.

~~~python
import numpy as np
from scipy.stats import loguniform
from sklearn.datasets import make_classification
from sklearn.model_selection import (
    train_test_split,
    StratifiedKFold,
    GridSearchCV,
    RandomizedSearchCV,
    ParameterGrid,
)
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    balanced_accuracy_score,
    f1_score,
    classification_report,
)

# Du lieu phan loai gia lap, co mat can bang lop.
X, y = make_classification(
    n_samples=3000,
    n_features=16,
    n_informative=8,
    n_redundant=4,
    weights=[0.90, 0.10],
    class_sep=1.0,
    random_state=42,
)

# Tach test truoc; khong dung test de chon search space.
X_dev, X_test, y_dev, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    stratify=y,
    random_state=7,
)

pipeline = make_pipeline(
    SimpleImputer(strategy="median"),
    StandardScaler(),
    LogisticRegression(
        max_iter=2000,
        solver="lbfgs",
    ),
)

# 5 gia tri C x 2 class_weight = 10 candidate.
grid = {
    "logisticregression__C": [
        0.01, 0.1, 1.0, 10.0, 100.0
    ],
    "logisticregression__class_weight": [
        None, "balanced"
    ],
}
budget = len(list(ParameterGrid(grid)))

# Precompute folds de hai phuong phap dung cung split indices.
cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=11,
)
cv_splits = list(cv.split(X_dev, y_dev))

grid_search = GridSearchCV(
    estimator=pipeline,
    param_grid=grid,
    scoring="f1_macro",
    cv=cv_splits,
    refit=True,
    n_jobs=1,
    error_score="raise",
    return_train_score=True,
)
grid_search.fit(X_dev, y_dev)

# C duoc lay theo log scale; class_weight la tham so phan loai.
random_distributions = {
    "logisticregression__C": loguniform(1e-2, 1e2),
    "logisticregression__class_weight": [
        None, "balanced"
    ],
}
random_search = RandomizedSearchCV(
    estimator=pipeline,
    param_distributions=random_distributions,
    n_iter=budget,
    scoring="f1_macro",
    cv=cv_splits,
    refit=True,
    random_state=12,
    n_jobs=1,
    error_score="raise",
    return_train_score=True,
)
random_search.fit(X_dev, y_dev)

print("Candidate budget per method:", budget)
print("CV folds:", len(cv_splits))
print("Approx. CV fits per method:", budget * len(cv_splits))
print("Grid best params:", grid_search.best_params_)
print("Grid best CV macro-F1:", grid_search.best_score_)
print("Random best params:", random_search.best_params_)
print("Random best CV macro-F1:", random_search.best_score_)

# Chon phuong phap tren development CV, khong tren test.
searches = {
    "grid": grid_search,
    "random": random_search,
}
selected_name = max(
    searches,
    key=lambda name: searches[name].best_score_,
)
selected_search = searches[selected_name]
final_model = selected_search.best_estimator_

# Test chi duoc danh gia sau khi da chot quy trinh.
test_pred = final_model.predict(X_test)
print("Selected search:", selected_name)
print("Test balanced accuracy:",
      balanced_accuracy_score(y_test, test_pred))
print("Test macro-F1:",
      f1_score(y_test, test_pred, average="macro"))
print(classification_report(y_test, test_pred))
~~~

### 13.1. Vì sao phép so sánh này công bằng hơn?

- Grid có 5 × 2 = 10 cấu hình.
- Random search có n_iter = 10.
- Cả hai dùng cùng 5 fold đã được tạo trước.
- Cùng pipeline, metric, dữ liệu và estimator.
- Cùng n_jobs để tránh khác biệt do mức song song trong ví dụ.
- Test không tham gia chọn search method hoặc candidate.

Với 10 candidate và 5 folds, mỗi phương pháp thực hiện khoảng 50 lượt CV fit và một lần refit best estimator. Nếu so sánh compute thực tế, cần đo thời gian và tài nguyên vì candidate khác nhau có thể có chi phí fit khác.

### 13.2. Cách diễn giải kết quả

Best CV macro-F1 của mỗi search method là kết quả dùng để chọn trong development. Nó có thể lạc quan vì đã lấy giá trị tốt nhất trong 10 candidate. Test score của phương pháp được chọn mới là đánh giá cuối trên dữ liệu độc lập của ví dụ.

Một lần chạy không đủ kết luận random search luôn tốt hơn grid search. Muốn so sánh độ ổn định của hai thuật toán tìm kiếm, hãy lặp random search qua nhiều seed, phân bổ tổng ngân sách công bằng và dùng nested CV hoặc test độc lập cho đánh giá quy trình.

### 13.3. Thay search space theo mô hình

Với decision tree, có thể thay grid thành:

~~~python
tree_grid = {
    "decisiontreeclassifier__max_depth": [
        2, 4, 8, None
    ],
    "decisiontreeclassifier__min_samples_leaf": [
        1, 5, 10
    ],
    "decisiontreeclassifier__criterion": [
        "gini", "entropy"
    ],
}
~~~

Grid trên có $4\cdot3\cdot2=24$ candidate. Nếu ngân sách chỉ cho phép 12 candidate, cần giảm số giá trị hoặc chuyển sang random search với n_iter=12. Các tên tham số phải khớp estimator nằm trong pipeline.

## 14. Phân tích kết quả và cải thiện search space

Sau khi tìm kiếm, không chỉ lưu best_params. Cần hiểu candidate nào tốt, vùng nào chưa được khám phá và kết quả có ổn định không.

### 14.1. Xem bảng kết quả

GridSearchCV và RandomizedSearchCV lưu candidate results trong cv_results_. Các trường hữu ích:

- params: cấu hình đã thử.
- mean_test_score: điểm validation trung bình.
- std_test_score: độ lệch giữa fold.
- rank_test_score: thứ hạng theo metric.
- mean_fit_time: thời gian fit trung bình.
- mean_score_time: thời gian scoring trung bình.
- mean_train_score: điểm train nếu bật return_train_score.

Xem nhiều candidate gần đầu bảng giúp phát hiện vùng tham số có hiệu năng tương tự và trade-off về chi phí.

### 14.2. Không chỉ nhìn best score

Hai candidate có điểm gần nhau có thể khác:

- Độ lệch giữa fold.
- Khoảng cách train-validation.
- Độ ổn định theo seed.
- Thời gian fit và inference.
- Mức độ phức tạp.

Nếu chênh lệch nhỏ so với độ biến động, ưu tiên cấu hình đơn giản hoặc rẻ hơn có thể hợp lý hơn.

### 14.3. Cập nhật search space

Sau vòng đầu:

1. Xem phân phối candidate và score.
2. Xác định vùng có triển vọng.
3. Kiểm tra tham số nào dường như ít ảnh hưởng.
4. Thu hẹp hoặc mở rộng khoảng giá trị có lý do.
5. Chạy vòng tiếp theo với ngân sách riêng.

Không chỉ thu hẹp quanh đúng một candidate tốt nhất; nên xem vùng lân cận và độ ổn định. Nếu score tốt nằm sát biên search space, cân nhắc mở rộng biên ở vòng sau.

### 14.4. Kiểm tra train-validation gap

Nếu train score cao nhưng validation score thấp, candidate có thể overfit. Tăng regularization, giảm độ phức tạp hoặc bổ sung dữ liệu có thể hữu ích.

Nếu cả train và validation score đều thấp, có thể mô hình underfit, feature chưa đủ tín hiệu hoặc search space chưa bao gồm cấu hình phù hợp.

### 14.5. Chọn cấu hình ổn định

Best mean score không phải lúc nào cũng là lựa chọn vận hành tốt nhất. Có thể ưu tiên candidate:

- Có score gần best nhưng std thấp hơn.
- Có hiệu năng ổn định qua các nhóm quan trọng.
- Ít nhạy với seed hoặc thay đổi nhỏ của dữ liệu.
- Có chi phí inference thấp.
- Dễ giải thích và bảo trì.

Quy tắc lựa chọn cần được xác định bằng mục tiêu và constraint trước khi xem final test.

## 15. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Grid có quá nhiều chiều | Số tổ hợp tăng theo tích và vượt ngân sách. | Giảm chiều, chọn miền có căn cứ hoặc random search. |
| Grid tuyến tính cho tham số theo bậc độ lớn | Bỏ phí điểm ở vùng ít ý nghĩa. | Dùng log scale hoặc phân phối log-uniform. |
| Search space quá hẹp | Bỏ lỡ vùng tốt nằm ngoài khoảng. | Dựa trên baseline và kiểm tra candidate tốt sát biên. |
| Random search không cố định seed | Khó tái lập candidate. | Ghi seed và lưu candidate list. |
| So sánh hai method với số candidate khác nhau | Ngân sách không tương đương. | Dùng cùng B hoặc công bố khác biệt rõ ràng. |
| Dùng CV folds khác nhau | Chênh lệch score lẫn với độ khó split. | Precompute và dùng cùng split indices. |
| Chọn candidate theo test score | Test bị biến thành validation. | Chọn trên CV/validation, test sau khi khóa. |
| Báo best CV score như hiệu năng không thiên lệch | Bỏ qua selection bias. | Nested CV hoặc test độc lập. |
| Fit scaler/selector trước CV | Leakage làm score lạc quan. | Đặt preprocessing trong Pipeline. |
| Oversampling trước CV | Mẫu gốc/tổng hợp có thể rò rỉ giữa fold. | Resample trong train fold. |
| Dùng splitter không đúng cấu trúc | Leakage theo group/time hoặc đánh giá sai deployment. | Group-aware/time-aware CV. |
| Bỏ qua candidate fit lỗi | Kết quả search bị hiểu sai. | Ghi failed fits và điều tra nguyên nhân. |
| So sánh thời gian với mức song song khác nhau | Kết luận sai về hiệu quả compute. | Cố định worker, phần cứng và thread limits. |
| Chọn cấu hình chỉ vì score nhỉnh hơn rất nhỏ | Tăng độ phức tạp mà lợi ích không chắc chắn. | Xem std, metric phụ, chi phí và tie-break. |

## 16. Bài tập tự luyện

### Bài 1 — Tính số cấu hình grid

Một grid có:

- max_depth: 4 giá trị.
- min_samples_leaf: 3 giá trị.
- criterion: 2 giá trị.

a. Có bao nhiêu candidate?

b. Nếu dùng 5-fold CV thì cần khoảng bao nhiêu lượt fit?

c. Nếu ngân sách chỉ có 60 lượt fit thì cần thay đổi gì?

### Bài 2 — Ngân sách cố định

Một nhóm muốn so sánh grid search và random search với ngân sách 30 candidate, dùng 4-fold CV.

a. Mỗi phương pháp có bao nhiêu lượt CV fit?

b. Nếu refit best estimator thì tổng số lượt fit xấp xỉ bao nhiêu?

c. Cần giữ những yếu tố nào giống nhau để so sánh công bằng?

### Bài 3 — Chọn phân phối

Siêu tham số C của logistic regression được cho là có ảnh hưởng theo nhiều bậc độ lớn trong khoảng $10^{-4}$ đến $10^2$.

a. Nên lấy mẫu tuyến tính hay log-uniform?

b. Viết biểu thức log-uniform.

c. Vì sao grid tuyến tính có thể lãng phí điểm?

### Bài 4 — Grid hay random?

Một mô hình có 2 siêu tham số, mỗi tham số chỉ có 3 giá trị hợp lệ.

a. Tổng grid có bao nhiêu cấu hình?

b. Nếu ngân sách là 9 candidate, nên dùng phương pháp nào?

c. Nếu mô hình có 15 tham số liên tục, nhận định có thay đổi không?

### Bài 5 — Conditional search space

SVM có kernel linear, RBF và polynomial. Tham số degree chỉ áp dụng với polynomial; gamma không áp dụng với linear.

a. Vì sao một grid Cartesian đơn giản có thể tạo tổ hợp vô nghĩa?

b. Đề xuất cách biểu diễn search space theo nhánh.

c. Cần kiểm tra điều gì trước khi chạy?

### Bài 6 — Selection bias

Một nhóm thử 200 candidate bằng 5-fold CV và báo best CV score là kết quả cuối.

a. Vì sao score có thể lạc quan?

b. Nêu hai cách đánh giá quy trình tuning độc lập hơn.

c. Vì sao không được dùng test để chọn candidate?

### Bài 7 — Fair comparison

Grid search đánh giá 20 candidate với 5 folds; random search đánh giá 40 candidate với 5 folds.

a. Phương pháp nào có nhiều lượt fit hơn?

b. So sánh best score trực tiếp có công bằng không?

c. Sửa thiết kế thế nào nếu ngân sách là 100 lượt fit mỗi phương pháp?

### Bài 8 — Phân tích cv_results

Hai candidate có kết quả:

- A: mean validation F1 = 0,84; std = 0,02; fit time = 4 giây.
- B: mean validation F1 = 0,845; std = 0,08; fit time = 12 giây.

a. Candidate nào có mean cao hơn?

b. Vì sao chưa chắc B là lựa chọn vận hành tốt hơn?

c. Nêu các kiểm tra cần làm trước khi chọn.

### Bài 9 — Thiết kế search thực tế

Một bài toán phát hiện gian lận có 100.000 mẫu, tỷ lệ gian lận 1%, cần tìm siêu tham số trong ngân sách 50 candidate và 5-fold CV.

a. Chọn metric chính và giải thích.

b. Đề xuất search space cho C và class_weight của logistic regression.

c. Cần giữ test và preprocessing như thế nào?

d. Tổng số lượt CV fit là bao nhiêu?

### Gợi ý tự đối chiếu

1. (a) $4\cdot3\cdot2=24$. (b) 120 lượt fit. (c) Với 60 lượt fit và 5 folds chỉ có 12 candidate; giảm grid còn tối đa 12 tổ hợp hoặc chuyển random search n_iter=12.
2. (a) 30 × 4 = 120 lượt CV fit mỗi phương pháp. (b) Khoảng 121 gồm một refit. (c) Cùng dữ liệu, folds, scoring, pipeline, estimator, số candidate, n_jobs và điều kiện phần cứng.
3. (a) Log-uniform. (b) $\log C\sim U(\log 10^{-4},\log 10^2)$. (c) Grid tuyến tính phân bố khoảng cách tuyệt đối đều, không đều theo bậc độ lớn.
4. (a) 9. (b) Grid vì có thể duyệt hết trong ngân sách. (c) Random search thường phù hợp hơn vì grid đầy đủ tăng bùng nổ theo số chiều.
5. (a) degree/gamma có thể được gán cho kernel không dùng chúng. (b) Dùng danh sách các dict grid riêng cho từng kernel hoặc phân phối có điều kiện. (c) Kiểm tra tên tham số, giá trị hợp lệ và số candidate thực tế.
6. (a) Chọn max trong nhiều kết quả tận dụng nhiễu CV. (b) Nested CV hoặc holdout validation + final test độc lập. (c) Lựa chọn theo test làm test trở thành validation và gây selection bias.
7. (a) Random search: 40 × 5 = 200; grid: 100. (b) Không, random dùng gấp đôi ngân sách candidate. (c) Mỗi phương pháp 20 candidate × 5 folds = 100 lượt fit, chưa tính refit.
8. (a) B. (b) Std và fit time của B cao hơn, có thể không ổn định và tốn tài nguyên. (c) Xem từng fold, seed, nhóm, train-validation gap và metric nghiệp vụ.
9. (a) PR-AUC, recall hoặc F-beta theo chi phí bỏ sót; chọn một metric chính. (b) C theo log-uniform, class_weight trong {None, balanced}, có thể định nghĩa candidate phù hợp ngân sách. (c) Tách test trước, fit imputer/scaler trong Pipeline từng fold, chỉ mở test sau khi khóa. (d) 50 × 5 = 250 lượt CV fit.

## 17. Checklist grid search và random search dưới ngân sách cố định

- [ ] Đã phân biệt model parameters và hyperparameters?
- [ ] Đã xác định metric chính và hướng tối ưu?
- [ ] Search space có căn cứ và giá trị hợp lệ?
- [ ] Tham số theo bậc độ lớn đã dùng log scale phù hợp?
- [ ] Conditional parameters không tạo tổ hợp vô nghĩa?
- [ ] Đã tính số candidate của grid?
- [ ] Đã định nghĩa ngân sách theo candidate, fit hay compute time?
- [ ] Đã quy đổi số candidate thành số lượt fit theo CV folds?
- [ ] Grid và random dùng cùng B khi so sánh candidate budget?
- [ ] Hai phương pháp dùng cùng folds, scoring và pipeline?
- [ ] Đã cố định seed và lưu candidate list?
- [ ] Preprocessing, feature selection và resampling nằm trong fold?
- [ ] Splitter có phản ánh group/time/domain của bài toán?
- [ ] Đã kiểm tra failed fits, warning và thời gian?
- [ ] Best CV score được diễn giải là selection score, không phải test score?
- [ ] Test cuối chưa tham gia tuning hoặc lựa chọn search method?
- [ ] Đã lưu best params, cv_results, seed, phiên bản thư viện và ngân sách?
- [ ] Đã xem độ ổn định, độ phức tạp và chi phí trước khi chốt?

## 18. Tổng kết

Grid search đánh giá mọi tổ hợp trong một lưới hữu hạn; random search lấy mẫu một số cấu hình từ các danh sách hoặc phân phối đã định nghĩa. Grid phù hợp với không gian nhỏ, rời rạc và có thể duyệt hết trong ngân sách. Random search hữu ích khi không gian nhiều chiều, có tham số liên tục hoặc chỉ một số chiều ảnh hưởng mạnh.

Ngân sách cần được định nghĩa rõ theo số candidate, số lượt fit hoặc thời gian/compute. Với k-fold CV, B candidate cần khoảng B × k lượt fit, chưa tính refit. So sánh hai phương pháp phải giữ cùng dữ liệu, folds, scoring, pipeline và điều kiện tài nguyên; nếu ngân sách khác nhau, kết quả không thể diễn giải như một phép so sánh ngang bằng.

Search space cần phản ánh scale, loại và điều kiện hợp lệ của siêu tham số. Log-uniform thường phù hợp với tham số dương có ảnh hưởng theo bậc độ lớn; tham số có điều kiện cần được chia nhánh để tránh candidate vô nghĩa. Pipeline và splitter đúng giúp tránh leakage, còn nested CV hoặc test độc lập giúp đánh giá selection bias.

**Tìm kiếm tốt không phải là thử càng nhiều cấu hình càng tốt; đó là phân bổ ngân sách có chủ đích vào một không gian hợp lý, đánh giá công bằng và chọn cấu hình có hiệu năng đủ tốt, ổn định và phù hợp chi phí triển khai.**
