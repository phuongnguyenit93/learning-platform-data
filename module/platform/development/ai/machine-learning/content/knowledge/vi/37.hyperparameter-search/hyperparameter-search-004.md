# Bayesian optimization và lựa chọn thử nghiệm tiếp theo

## Mục tiêu học tập

Trong chương **Tìm siêu tham số** của module **AI_MACHINE_LEARNING**, việc huấn luyện và đánh giá một cấu hình mô hình có thể tốn nhiều thời gian. Một lần thử nghiệm có thể phải chạy nhiều fold cross-validation, huấn luyện trên tập dữ liệu lớn, thực hiện nhiều epoch hoặc sử dụng tài nguyên GPU. Khi ngân sách thử nghiệm hữu hạn, thử ngẫu nhiên thật nhiều cấu hình không phải lúc nào cũng hiệu quả.

**Bayesian optimization (tối ưu hóa Bayes)** là phương pháp tối ưu tuần tự cho hàm mục tiêu đắt đỏ, thường không có đạo hàm và có thể xem như một hộp đen. Sau một số lần thử nghiệm ban đầu, phương pháp xây dựng một mô hình thay thế (surrogate model) để ước lượng chất lượng và độ bất định tại các cấu hình chưa thử. Một hàm lựa chọn (acquisition function) dùng hai thông tin đó để quyết định cấu hình tiếp theo nên được đánh giá.

Sau bài học, bạn có thể:

1. Giải thích vì sao Bayesian optimization phù hợp với việc tìm siêu tham số có chi phí đánh giá cao.
2. Biểu diễn quá trình tuning thành bài toán tối ưu một hàm mục tiêu hộp đen.
3. Phân biệt surrogate model với acquisition function.
4. Giải thích exploration và exploitation.
5. So sánh Expected Improvement (EI), Probability of Improvement (PI) và Upper/Lower Confidence Bound (UCB/LCB).
6. Thiết kế không gian tìm kiếm gồm tham số liên tục, nguyên, phân loại và tham số có điều kiện.
7. Chọn phép biến đổi phù hợp như log-scale và chuẩn hóa miền tìm kiếm.
8. Xử lý nhiễu do cross-validation, tính ngẫu nhiên của mô hình và dữ liệu.
9. Lựa chọn thử nghiệm tiếp theo khi có ràng buộc thời gian, chi phí hoặc tài nguyên.
10. Dùng Gaussian Process để minh họa cách tính Expected Improvement.
11. Dùng Optuna với TPE sampler để tìm siêu tham số cho một pipeline phân loại.
12. Đánh giá kết quả tìm kiếm mà không rò rỉ dữ liệu kiểm tra.

**Ý tưởng cốt lõi:** Không chỉ hỏi “cấu hình nào có điểm tốt nhất trong các cấu hình đã thử?”, Bayesian optimization còn hỏi “với những gì đã quan sát và mức độ chưa chắc chắn hiện tại, cấu hình nào đáng thử tiếp theo nhất?”.

## 1. Vì sao cần Bayesian optimization?

### 1.1. Tìm siêu tham số là bài toán tối ưu hộp đen

Giả sử một mô hình có vector siêu tham số:

\[
\theta=(C,\gamma,\text{kernel},\text{max\_depth},\ldots).
\]

Với mỗi cấu hình \(\theta\), quy trình huấn luyện và đánh giá trả về một giá trị mục tiêu:

\[
f(\theta)=\text{điểm đánh giá của cấu hình }\theta.
\]

Hàm \(f\) thường không có công thức giải tích đơn giản. Muốn biết \(f(\theta)\), ta phải chạy một thí nghiệm thực tế:

1. Tạo pipeline với cấu hình \(\theta\).
2. Huấn luyện mô hình.
3. Đánh giá bằng validation hoặc cross-validation.
4. Tổng hợp metric thành một số hoặc một vector kết quả.

Một lần đánh giá có thể mất vài giây đến vài giờ. Hàm mục tiêu cũng có thể không trơn, có tham số phân loại, điều kiện và nhiễu. Ta thường không thể tính gradient chính xác để dùng gradient descent trực tiếp trên không gian siêu tham số.

### 1.2. Grid search và random search

**Grid search** liệt kê trước một tập giá trị cho mỗi tham số rồi thử mọi tổ hợp.

Ví dụ, nếu có 5 giá trị của \(C\), 4 giá trị của \(\gamma\) và 3 loại kernel, tổng số cấu hình là:

\[
5\times4\times3=60.
\]

Grid search dễ hiểu và có thể tái lập, nhưng số tổ hợp tăng rất nhanh theo số tham số. Nó còn có thể lãng phí lượt thử vào những tham số ít ảnh hưởng hoặc những vùng kém triển vọng.

**Random search** lấy cấu hình ngẫu nhiên từ các phân phối đã định nghĩa. Khi chỉ một số ít tham số thực sự ảnh hưởng đến metric, random search thường khám phá không gian hiệu quả hơn grid search với cùng ngân sách.

Tuy vậy, cả hai cách cơ bản đều không dùng kết quả các lượt thử trước để quyết định thông minh hơn lượt thử sau. Bayesian optimization bổ sung cơ chế học từ lịch sử thử nghiệm.

### 1.3. Khi nào Bayesian optimization hữu ích?

Phương pháp đặc biệt hữu ích khi:

- Mỗi lần đánh giá cấu hình rất tốn thời gian.
- Số chiều tìm kiếm thấp đến trung bình, hoặc có thể dùng surrogate phù hợp với không gian hỗn hợp.
- Có một số ít vùng tham số tốt nhưng chưa biết vị trí.
- Hàm mục tiêu không có đạo hàm hoặc không thể truy cập trực tiếp.
- Có thể chạy thí nghiệm tuần tự và cập nhật mô hình sau mỗi kết quả.

Bayesian optimization không phải lựa chọn mặc định cho mọi bài toán. Nếu mỗi lần huấn luyện chỉ mất vài mili giây, random search có thể đơn giản và hiệu quả hơn. Nếu không gian có hàng nghìn chiều liên tục, Gaussian Process chuẩn có thể không phù hợp; cần cân nhắc TPE, random forest surrogate, phương pháp tiến hóa hoặc chiến lược chuyên biệt.

## 2. Định nghĩa bài toán tối ưu

### 2.1. Hàm mục tiêu

Giả sử muốn tối đa hóa điểm validation:

\[
\theta^*=\arg\max_{\theta\in\mathcal{H}} f(\theta),
\]

trong đó:

- \(\mathcal{H}\) là không gian tìm kiếm.
- \(\theta\) là một cấu hình siêu tham số.
- \(f(\theta)\) là metric thu được từ quy trình đánh giá.

Nếu muốn tối thiểu hóa loss:

\[
\theta^*=\arg\min_{\theta\in\mathcal{H}} L(\theta).
\]

Có thể chuyển bài toán tối đa hóa thành tối thiểu hóa bằng cách lấy giá trị âm của metric. Tuy nhiên, khi dùng thư viện tối ưu, nên khai báo đúng hướng tối ưu để tránh nhầm dấu.

### 2.2. Objective phải phản ánh mục tiêu sử dụng

Ví dụ:

| Bài toán | Metric có thể chọn | Hướng tối ưu |
| --- | --- | --- |
| Phân loại cân bằng | Accuracy | Maximize |
| Phân loại mất cân bằng | PR-AUC, F1, recall tại precision mục tiêu | Thường maximize |
| Phân loại xác suất | Log loss, Brier score | Minimize |
| Hồi quy | MAE, RMSE | Minimize |
| Dự báo chuỗi thời gian | MAE/RMSE theo horizon hoặc weighted loss | Minimize |
| Hệ thống có giới hạn latency | Chất lượng với điều kiện latency | Tối ưu có ràng buộc |

Không nên mặc định accuracy là metric tốt nhất. Nếu bỏ sót một trường hợp dương tính gây thiệt hại lớn, recall hoặc một hàm chi phí nghiệp vụ có thể phù hợp hơn. Nếu xác suất dự đoán được dùng để ra quyết định, log loss hoặc Brier score có thể quan trọng hơn accuracy.

### 2.3. Objective thường là cross-validation score

Với \(K\) fold, một objective có thể là:

\[
f(\theta)=\frac{1}{K}\sum_{k=1}^{K}
M\left(y_k,\hat y_k(\theta)\right),
\]

trong đó \(M\) là metric cần tối ưu.

Với bài toán tối thiểu hóa loss:

\[
L(\theta)=\frac{1}{K}\sum_{k=1}^{K}
\ell_k(\theta).
\]

Có thể dùng mean score, median score, mean loss có trọng số hoặc một thống kê khác phù hợp. Cần xác định rõ cách tổng hợp trước khi bắt đầu tìm kiếm.

### 2.4. Một lượt thử nghiệm là gì?

Một trial không chỉ là một vector siêu tham số. Nó là toàn bộ bản ghi về một lần đánh giá, gồm:

- Các tham số được đề xuất.
- Dữ liệu và phiên bản feature được sử dụng.
- Cách chia train/validation.
- Model và pipeline version.
- Metric trả về.
- Thời gian chạy và tài nguyên sử dụng.
- Trạng thái hoàn tất, lỗi hoặc bị dừng sớm.
- Random seed và thông tin môi trường.

Nếu cùng một cấu hình được chạy với dữ liệu hoặc quy trình đánh giá khác nhau, hai kết quả không nhất thiết so sánh trực tiếp được.

## 3. Bayesian optimization hoạt động như thế nào?

### 3.1. Dữ liệu đã quan sát

Sau \(t\) lần thử, ta có tập dữ liệu:

\[
\mathcal{D}_t=
\{(\theta_1,y_1),(\theta_2,y_2),\ldots,(\theta_t,y_t)\},
\]

với \(y_i=f(\theta_i)\), hoặc một quan sát nhiễu của hàm mục tiêu.

Thay vì đánh giá mọi cấu hình, thuật toán dùng \(\mathcal{D}_t\) để xây dựng mô hình xác suất mô tả hàm mục tiêu.

### 3.2. Surrogate model

Surrogate model là mô hình thay thế dùng để dự đoán kết quả của một cấu hình chưa thử. Nó thường cung cấp hai đại lượng:

- \(\mu_t(\theta)\): ước lượng giá trị mục tiêu tại cấu hình \(\theta\).
- \(\sigma_t(\theta)\): mức độ bất định của dự đoán tại \(\theta\).

Với một số surrogate, bất định có thể được ước lượng từ phân phối hậu nghiệm hoặc độ phân tán giữa các cây. Nó không nhất thiết là độ lệch chuẩn của sai số thực tế đã được hiệu chuẩn.

Surrogate không thay thế mô hình học máy cuối cùng. Nó chỉ dự đoán kết quả của các lần thử siêu tham số.

### 3.3. Acquisition function

Acquisition function nhận thông tin từ surrogate và đánh giá mức độ đáng thử của từng cấu hình.

Nó cân bằng:

- **Exploitation:** thử vùng mà surrogate dự đoán có kết quả tốt.
- **Exploration:** thử vùng còn bất định để tìm cơ hội chưa được khám phá.

Cấu hình tiếp theo được chọn bằng cách tối ưu acquisition function:

\[
\theta_{t+1}
=
\arg\max_{\theta\in\mathcal{H}}
a_t(\theta).
\]

Với bài toán tối thiểu hóa, acquisition function có thể được định nghĩa theo quy ước tương ứng; điều quan trọng là nhất quán về hướng tối ưu.

### 3.4. Vòng lặp tuần tự

~~~text
Định nghĩa objective và search space
              |
              v
Tạo một số trial khởi tạo
              |
              v
Huấn luyện và đánh giá các cấu hình
              |
              v
Lưu lịch sử (tham số, kết quả, chi phí)
              |
              v
Huấn luyện/cập nhật surrogate model
              |
              v
Tối ưu acquisition function
              |
              v
Chọn cấu hình tiếp theo
              |
              v
Chạy objective thực tế và ghi kết quả
              |
              +------ còn ngân sách? ------+
              | Có                         |
              +---------- quay lại --------+
              |
              Không
              v
Phân tích các trial và chọn cấu hình tốt
              |
              v
Đánh giá cuối trên tập test chưa dùng
~~~

Quy trình thực tế:

1. Định nghĩa không gian siêu tham số và objective.
2. Chọn một số cấu hình ban đầu, thường bằng random sampling hoặc thiết kế không gian.
3. Đánh giá các cấu hình và lưu kết quả.
4. Fit hoặc cập nhật surrogate model từ lịch sử.
5. Tối ưu acquisition function để tìm ứng viên tiếp theo.
6. Chạy thí nghiệm thật với ứng viên đó.
7. Thêm kết quả mới vào lịch sử.
8. Lặp lại cho đến khi hết ngân sách hoặc đạt tiêu chí dừng.
9. Chọn cấu hình tốt từ các trial hợp lệ đã quan sát và thực hiện đánh giá cuối.

Điểm quan trọng: thuật toán không biết kết quả thật của cấu hình chưa chạy. Surrogate chỉ đưa ra ước lượng và bất định; objective thực tế vẫn phải được thực thi.

## 4. Surrogate model thường gặp

### 4.1. Gaussian Process

Gaussian Process (GP) là lựa chọn kinh điển trong Bayesian optimization.

GP mô hình hóa hàm mục tiêu như một phân phối trên các hàm có thể có. Sau khi quan sát dữ liệu, ta thu được phân phối hậu nghiệm tại các điểm chưa thử.

Ưu điểm:

- Cung cấp dự đoán trung bình và độ bất định một cách tự nhiên.
- Hoạt động tốt với không gian liên tục có số chiều thấp hoặc trung bình.
- Có thể mô hình hóa tính trơn thông qua kernel.
- Hữu ích khi số lần đánh giá ít nhưng mỗi lần rất đắt.

Hạn chế:

- Chi phí tính toán và bộ nhớ tăng nhanh khi số quan sát lớn; GP chính xác thường cần phép toán ma trận có chi phí xấp xỉ bậc ba theo số quan sát.
- Chọn kernel và scale phù hợp không đơn giản.
- Không tự nhiên với nhiều tham số phân loại hoặc điều kiện phức tạp nếu không có cách mã hóa thích hợp.
- Có thể khó hoạt động trong không gian rất nhiều chiều hoặc hàm mục tiêu có nhiều gián đoạn.

### 4.2. Tree-structured Parzen Estimator (TPE)

TPE là surrogate được dùng phổ biến trong các công cụ như Optuna.

Thay vì trực tiếp fit một GP cho hàm mục tiêu, TPE mô hình hóa phân phối tham số ở hai nhóm kết quả:

- Nhóm cấu hình có kết quả tốt.
- Nhóm cấu hình còn lại.

TPE ước lượng các mật độ xác suất \(l(\theta)\) và \(g(\theta)\), sau đó ưu tiên những cấu hình có tỷ lệ mật độ thuận lợi theo tiêu chí của thuật toán.

Ưu điểm:

- Hỗ trợ tốt tham số liên tục, nguyên và phân loại.
- Phù hợp với không gian tham số có điều kiện hoặc cấu trúc dạng cây.
- Dễ dùng trong nhiều bài toán tuning thực tế.
- Không đòi hỏi objective trơn.

Hạn chế:

- Chất lượng phụ thuộc cách mô hình hóa mật độ và số trial.
- Không phải lúc nào cũng thể hiện uncertainty giống GP.
- Cấu hình tốt nhất có thể nhạy với ngân sách, startup trials và phân phối đề xuất.

### 4.3. Random Forest và surrogate dựa trên cây

Random forest hoặc các mô hình cây có thể làm surrogate cho objective không trơn, có tham số phân loại và tương tác phức tạp.

Chúng thường phù hợp khi:
- Không gian hỗn hợp gồm số liên tục, số nguyên và category.
- Hàm mục tiêu có vùng gián đoạn.
- Cần mô hình có khả năng xử lý nhiều kiểu feature.
- GP không phù hợp do số chiều hoặc cấu trúc search space.

### 4.4. So sánh nhanh

| Surrogate | Phù hợp khi | Điểm cần lưu ý |
| --- | --- | --- |
| Gaussian Process | Không gian thấp chiều, đánh giá đắt, objective tương đối trơn | Chi phí tăng theo số quan sát, nhạy kernel |
| TPE | Không gian hỗn hợp, tham số có điều kiện | Phụ thuộc phân phối và lịch sử trial |
| Random Forest | Objective không trơn, tham số hỗn hợp | Uncertainty và acquisition cần cách xây dựng riêng |
| Neural surrogate | Dữ liệu trial rất lớn hoặc bài toán chuyên biệt | Cần nhiều dữ liệu, phức tạp hơn |

Không có surrogate tốt nhất cho mọi bài toán. Hãy chọn theo cấu trúc không gian, ngân sách đánh giá, số chiều và mức độ nhiễu.

## 5. Acquisition function và exploration–exploitation

### 5.1. Expected Improvement (EI)

Giả sử đang tối thiểu hóa hàm mục tiêu. Giá trị tốt nhất đã quan sát là:

\[
f_{\min}=\min_{i=1,\ldots,t} y_i.
\]

Tại một cấu hình chưa thử \(\theta\), surrogate dự đoán:

\[
F(\theta)\sim\mathcal{N}(\mu(\theta),\sigma^2(\theta)).
\]

Expected Improvement đo kỳ vọng mức cải thiện so với kết quả tốt nhất hiện tại:

\[
EI(\theta)=
\mathbb{E}\left[
\max(f_{\min}-F(\theta)-\xi,0)
\right].
\]

Trong đó \(\xi\geq0\) là tham số điều khiển mức cải thiện tối thiểu mong muốn trước khi xem một thử nghiệm là đáng giá.

Đặt:

\[
z=
\frac{f_{\min}-\mu(\theta)-\xi}{\sigma(\theta)}.
\]

Khi \(\sigma(\theta)>0\), công thức EI của Gaussian posterior là:

\[
EI(\theta)=
(f_{\min}-\mu(\theta)-\xi)\Phi(z)
+\sigma(\theta)\phi(z),
\]

với \(\Phi\) là hàm phân phối tích lũy chuẩn tắc và \(\phi\) là hàm mật độ chuẩn tắc.

EI có hai thành phần:

- Thành phần liên quan đến dự đoán cải thiện: ưu tiên nơi mean tốt.
- Thành phần liên quan đến uncertainty: vẫn có thể ưu tiên vùng chưa chắc chắn.

**Trực giác:** Một điểm có mean tốt nhưng uncertainty thấp có thể không đáng thử hơn một điểm có mean hơi kém nhưng uncertainty cao và tiềm năng cải thiện lớn.

Với bài toán tối đa hóa, đổi quy ước theo giá trị tốt nhất lớn nhất và định nghĩa improvement theo chiều tăng.

### 5.2. Probability of Improvement (PI)

PI đo xác suất một cấu hình mới tốt hơn kết quả hiện tại ít nhất một lượng \(\xi\):

\[
PI(\theta)=
P(F(\theta)<f_{\min}-\xi).
\]

Với Gaussian posterior:

\[
PI(\theta)=\Phi\left(
\frac{f_{\min}-\mu(\theta)-\xi}
{\sigma(\theta)}
\right).
\]

PI chỉ quan tâm xác suất có cải thiện, không trực tiếp quan tâm cải thiện lớn bao nhiêu. Vì vậy, PI có thể ưu tiên một điểm có xác suất cải thiện cao nhưng mức cải thiện kỳ vọng rất nhỏ.

### 5.3. Lower Confidence Bound (LCB)

Với bài toán tối thiểu hóa, LCB có thể viết:

\[
LCB(\theta)=\mu(\theta)-\kappa\sigma(\theta).
\]

Chọn điểm có LCB nhỏ nhất:

\[
\theta_{t+1}=\arg\min_\theta LCB(\theta).
\]

Trong đó \(\kappa\) điều khiển mức độ ưu tiên uncertainty. \(\kappa\) lớn làm thuật toán thận trọng hơn với những vùng chưa biết; \(\kappa\) nhỏ tập trung nhiều hơn vào mean dự đoán.

Với bài toán tối đa hóa, thường dùng Upper Confidence Bound:

\[
UCB(\theta)=\mu(\theta)+\kappa\sigma(\theta)
\]

và chọn điểm có UCB lớn nhất.

### 5.4. So sánh các acquisition function

| Acquisition | Câu hỏi chính | Điểm mạnh | Rủi ro |
| --- | --- | --- | --- |
| EI | Mức cải thiện kỳ vọng là bao nhiêu? | Cân bằng mean và uncertainty | Phụ thuộc best-so-far và quy ước noise |
| PI | Xác suất cải thiện là bao nhiêu? | Trực quan, dễ diễn giải | Không đo độ lớn cải thiện |
| LCB/UCB | Cận lạc quan hoặc bi quan có hấp dẫn không? | Kiểm soát exploration qua hệ số | Nhạy với hệ số và calibration uncertainty |

Không có acquisition function luôn thắng. Cần lựa chọn theo mục tiêu, mức độ nhiễu, chi phí đánh giá và cách surrogate ước lượng bất định.

### 5.5. Minh họa exploration và exploitation

Giả sử có hai ứng viên:

| Ứng viên | Mean dự đoán của loss | Độ bất định | Diễn giải |
| --- | ---: | ---: | --- |
| A | 0,18 | 0,01 | Dự đoán tốt và khá chắc chắn |
| B | 0,20 | 0,08 | Mean kém hơn nhưng còn nhiều điều chưa biết |

Nếu chỉ chọn mean nhỏ nhất, ta chọn A. Một acquisition có tính exploration có thể chọn B vì vùng này có khả năng chứa một cấu hình tốt hơn dự đoán hiện tại.

Độ bất định cao không có nghĩa cấu hình B chắc chắn tốt. Nó chỉ nói rằng surrogate chưa biết rõ về vùng đó.

## 6. Thiết kế không gian tìm kiếm

Chất lượng Bayesian optimization phụ thuộc nhiều vào search space. Không gian quá rộng làm lãng phí trial; không gian quá hẹp có thể loại bỏ cấu hình tốt.

### 6.1. Tham số liên tục

Ví dụ:
- Learning rate.
- Regularization strength.
- Dropout rate.
- Gamma của RBF kernel.
- Tỷ lệ subsampling.

Khai báo cận dưới và cận trên có ý nghĩa thực tế. Tránh dùng miền rộng chỉ vì không biết bắt đầu từ đâu.

### 6.2. Tham số phân bố log-scale

Một số siêu tham số có ý nghĩa theo bậc độ lớn hơn là khoảng cách tuyệt đối, ví dụ:

- \(C\) của SVM.
- Learning rate.
- Weight decay.
- Regularization strength.
- Gamma của kernel.

Nếu miền giá trị từ \(10^{-5}\) đến \(10^2\), lấy mẫu đều trên thang tuyến tính sẽ tập trung quá nhiều điểm ở vùng lớn. Nên tìm kiếm trên log-scale:

\[
u\sim Uniform(\log a,\log b),\qquad \theta=e^u.
\]

Trong Optuna, có thể dùng suggest_float với log=True.

### 6.3. Tham số nguyên

Ví dụ:
- Số cây.
- Độ sâu tối đa.
- Số lá.
- Số neuron.
- Batch size.

Cần khai báo miền nguyên hợp lệ. Nếu có cấu trúc theo lũy thừa hai, có thể cân nhắc tập category như 32, 64, 128, 256 thay vì giả định mọi số nguyên đều có ý nghĩa tương đương.

### 6.4. Tham số phân loại

Ví dụ:
- Kernel: linear, rbf, poly.
- Solver: lbfgs, saga, liblinear.
- Criterion: gini, entropy.
- Kiểu regularization.

Không nên mã hóa category thành số liên tục rồi giả định khoảng cách giữa các mã có ý nghĩa toán học. Surrogate phải hỗ trợ category hoặc dùng cách mã hóa phù hợp.

### 6.5. Tham số có điều kiện

Một số tham số chỉ có ý nghĩa khi một tham số khác chọn một nhánh cụ thể.

Ví dụ:
- Nếu kernel là rbf thì tìm gamma.
- Nếu kernel là poly thì tìm degree và coef0.
- Nếu solver là saga thì có thể hỗ trợ một số penalty mà solver khác không hỗ trợ.

Không nên đưa mọi tham số vào mọi trial rồi truyền các giá trị vô nghĩa vào mô hình. Hãy biểu diễn search space dạng cây hoặc điều kiện.

### 6.6. Không gian tìm kiếm minh họa cho SVC

| Tham số | Kiểu | Miền ví dụ | Ghi chú |
| --- | --- | --- | --- |
| kernel | Category | linear, rbf | Lựa chọn cấu trúc |
| C | Continuous, log | \(10^{-3}\) đến \(10^3\) | Mức regularization |
| gamma | Continuous, log | \(10^{-5}\) đến \(10^1\) | Chỉ dùng khi kernel là rbf |
| class_weight | Category | None, balanced | Cân bằng lớp nếu cần |

Các miền trên chỉ là ví dụ khởi đầu. Nên điều chỉnh theo quy mô dữ liệu, số feature và đặc tính bài toán.

### 6.7. Chuẩn hóa search space

Với GP, thường hữu ích khi biến đổi các tham số về miền có scale tương đương, chẳng hạn \([0,1]\). Với tham số log-scale, hãy lấy log trước rồi mới chuẩn hóa.

Nếu một tham số có miền từ 0 đến 1 còn tham số khác từ 1 đến 100.000, scale không phù hợp có thể làm kernel khó học chiều dài đặc trưng hợp lý.

### 6.8. Loại bỏ cấu hình không hợp lệ

Có thể xảy ra:
- Tham số không tương thích với solver.
- Batch size lớn hơn số mẫu trong một số thiết lập.
- Số feature hoặc số component không hợp lệ.
- Bộ nhớ vượt giới hạn.
- Latency vượt ngân sách.

Nên mã hóa constraint vào search space khi có thể, hoặc đánh dấu trial không hợp lệ với trạng thái rõ ràng. Không nên biến mọi lỗi cấu hình thành một metric rất tệ mà không lưu lý do, vì điều đó làm sai lệch dữ liệu surrogate.

## 7. Chọn các thử nghiệm khởi tạo

### 7.1. Vì sao cần startup trials?

Surrogate không thể học từ dữ liệu chưa tồn tại. Ban đầu, thuật toán cần một số quan sát để ước lượng quan hệ giữa tham số và objective.

Các trial đầu tiên thường được tạo bằng:
- Random sampling.
- Latin Hypercube Sampling.
- Sobol sequence.
- Thiết kế thí nghiệm có chủ đích.

### 7.2. Random initialization

Random sampling dễ triển khai, tạo baseline tốt và ít giả định về cấu trúc hàm mục tiêu. Tuy nhiên, với không gian nhiều chiều, một số vùng có thể không được lấy mẫu đủ.

### 7.3. Space-filling design

Các thiết kế như Latin Hypercube hoặc Sobol cố gắng phân bố điểm phủ đều không gian hơn so với một số cách lấy mẫu ngẫu nhiên thuần túy.

Chúng hữu ích khi:
- Muốn khảo sát ban đầu rộng.
- Search space liên tục.
- Số trial khởi tạo hạn chế.
- Cần giảm nguy cơ nhiều điểm rơi gần nhau.

### 7.4. Dùng kiến thức chuyên môn

Có thể thêm một số cấu hình baseline:
- Cấu hình hiện đang dùng trong production.
- Cấu hình mặc định của thư viện.
- Cấu hình từ nghiên cứu hoặc thử nghiệm trước.
- Một cấu hình đơn giản làm mốc.

Nhưng phải ghi lại cách chọn để không nhầm baseline có chủ đích với một trial ngẫu nhiên.

## 8. Lựa chọn thử nghiệm tiếp theo trong thực tế

### 8.1. Tối ưu acquisition function

Sau khi fit surrogate, cần tìm điểm làm acquisition function tốt nhất. Việc này cũng là một bài toán tối ưu, nhưng thường rẻ hơn nhiều so với huấn luyện mô hình thật.

Cách thực hiện:
- Với miền liên tục thấp chiều: tối ưu acquisition bằng nhiều điểm khởi tạo.
- Với không gian category/nguyên: lấy mẫu ứng viên rồi đánh giá acquisition.
- Với không gian hỗn hợp: dùng thuật toán hỗ trợ kiểu dữ liệu tương ứng.
- Loại các cấu hình đã thử hoặc đang chạy nếu không muốn duplicate.

Không nên giả định việc tối ưu acquisition luôn tìm được cực trị toàn cục. Đây là bước tìm ứng viên trong một hàm thay thế, không phải chứng minh tối ưu toàn cục của objective thật.

### 8.2. Khi có nhiều worker chạy song song

Trong batch Bayesian optimization, có thể đề xuất nhiều cấu hình trước khi biết kết quả của các cấu hình còn lại.

Các chiến lược thường gặp:
- Chọn nhiều điểm có acquisition cao nhưng có cơ chế tránh trùng lặp.
- Dùng q-EI để tối ưu kỳ vọng cải thiện của cả batch.
- Dùng pending points hoặc fantasized outcomes để tính đến các trial đang chạy.
- Dùng constant liar hoặc heuristic tương tự trong một số optimizer.

Nếu không tính đến các trial đang chạy, thuật toán có thể đề xuất nhiều cấu hình gần như giống nhau vì chưa nhận được kết quả mới. Batch size càng lớn, quyết định càng ít thích nghi với feedback tuần tự.

### 8.3. Cost-aware acquisition

Không phải cấu hình nào cũng có chi phí đánh giá giống nhau. Một mô hình sâu có thể tốn nhiều giờ, còn mô hình tuyến tính chỉ mất vài giây.

Nếu có ước lượng chi phí \(c(\theta)\), có thể dùng acquisition có điều chỉnh chi phí, ví dụ:

\[
a_{\text{cost}}(\theta)=\frac{EI(\theta)}{c(\theta)}.
\]

Đây là một heuristic minh họa, không phải công thức bắt buộc cho mọi hệ thống. Có thể dùng các biến thể cost-aware khác hoặc đưa chi phí thành một objective riêng.

Cần cẩn thận: cấu hình rẻ nhất chưa chắc tốt nhất; mục tiêu là dùng ngân sách hiệu quả chứ không đơn thuần tối thiểu thời gian.

### 8.4. Multi-fidelity optimization

Có thể đánh giá cấu hình ở nhiều mức tài nguyên:

- Một phần dữ liệu.
- Ít epoch hơn.
- Ít fold hơn trong vòng sàng lọc.
- Ít cây hơn.
- Độ phân giải thấp hơn.

Sau đó tăng tài nguyên cho những cấu hình hứa hẹn. Các phương pháp như Successive Halving và Hyperband khai thác ý tưởng này.

Tuy nhiên, cấu hình tốt trên fidelity thấp không phải lúc nào cũng tốt trên fidelity cao. Cần kiểm tra xem thứ hạng có ổn định khi tăng tài nguyên không.

### 8.5. Ràng buộc chất lượng và vận hành

Ví dụ muốn tối đa hóa AUC nhưng latency phải dưới 50 ms:

\[
\max_\theta AUC(\theta)
\]

với:

\[
Latency(\theta)\leq 50\text{ ms}.
\]

Có thể:
- Loại trial vi phạm constraint.
- Dùng acquisition có tính đến xác suất khả thi.
- Tối ưu chất lượng và chi phí thành nhiều objective.
- Chọn một điểm Pareto đáp ứng yêu cầu triển khai.

Nếu constraint quan trọng, phải đo nó trong cùng điều kiện triển khai. Latency đo trên máy khác, batch size khác hoặc warm-up khác có thể không phản ánh production.

## 9. Nhiễu và tính ngẫu nhiên của objective

### 9.1. Vì sao một cấu hình có nhiều kết quả?

Một cấu hình siêu tham số có thể tạo ra các kết quả khác nhau do:
- Random initialization.
- Mini-batch order.
- Dropout.
- Data augmentation.
- Random train/validation split.
- GPU nondeterminism.
- Sự khác biệt trong hệ thống tài nguyên.

Do đó, objective thực tế có thể là biến ngẫu nhiên:

\[
Y(\theta)=f(\theta)+\epsilon,
\]

với \(\epsilon\) là nhiễu.

### 9.2. Giữ cố định fold khi so sánh

Dùng cùng các fold cho nhiều cấu hình giúp giảm biến động do mỗi cấu hình được đánh giá trên một tập validation khác nhau.

Với dữ liệu phân loại, có thể dùng StratifiedKFold. Với dữ liệu theo nhóm, dùng GroupKFold hoặc StratifiedGroupKFold. Với dữ liệu thời gian, dùng TimeSeriesSplit hoặc một chiến lược chia theo thời gian phù hợp.

### 9.3. Lặp lại trial khi cần

Nếu chênh lệch giữa hai cấu hình rất nhỏ so với độ biến động giữa các seed, một trial đơn lẻ không đủ để kết luận.

Có thể:
- Chạy lại cấu hình tốt với nhiều seed.
- Dùng repeated cross-validation.
- Báo cáo mean và standard deviation.
- So sánh theo cặp trên cùng fold/seed khi phù hợp.
- Dành một ngân sách xác nhận cho các cấu hình tốt nhất.

Không nhất thiết lặp lại mọi trial ngay từ đầu. Có thể dùng một vòng xác nhận tập trung sau khi tìm được một shortlist.

### 9.4. Noise-aware modeling

Surrogate cần phân biệt sự thay đổi thực sự của objective với nhiễu đo lường. Với GP, có thể mô hình hóa noise hoặc dùng tham số alpha phù hợp. Với TPE, cần đủ trial và cách đánh giá nhất quán để mật độ không bị chi phối bởi vài kết quả may mắn.

Không nên dùng kết quả tốt nhất đơn lẻ làm bằng chứng rằng một cấu hình chắc chắn tốt hơn mọi cấu hình khác.

## 10. Early stopping và pruning

### 10.1. Ý tưởng

Một số mô hình có thể được đánh giá qua quá trình huấn luyện:
- Điểm validation theo epoch.
- Loss theo số cây.
- Metric theo số vòng boosting.
- Chất lượng theo số lượng dữ liệu.

Nếu một trial thể hiện kết quả rất kém so với các trial khác ở cùng mức tài nguyên, có thể dừng sớm để tiết kiệm ngân sách.

### 10.2. Pruning khác với acquisition

Hai cơ chế này giải quyết hai câu hỏi khác nhau:

- Acquisition function: nên bắt đầu thử cấu hình nào tiếp theo?
- Pruner: trial đang chạy có nên tiếp tục nhận thêm tài nguyên không?

Một hệ thống có thể dùng cả Bayesian sampler và pruner.

### 10.3. So sánh ở cùng fidelity

Không nên so sánh trial A mới chạy 2 epoch với trial B đã chạy 50 epoch rồi kết luận A kém hơn chỉ từ một điểm metric nếu quy trình không được thiết kế cho việc đó.

Cần:
- So sánh tại các mốc tài nguyên tương đương.
- Đảm bảo metric intermediate có ý nghĩa.
- Dùng warm-up để tránh prune quá sớm.
- Kiểm tra tính ổn định của thứ hạng.
- Ghi nhận trial bị prune và resource budget đã dùng.

Pruning có thể loại nhầm một cấu hình khởi đầu chậm nhưng hội tụ tốt về sau.

## 11. Tránh data leakage trong Bayesian optimization

### 11.1. Không dùng test set để chọn siêu tham số

Nếu thử hàng chục hoặc hàng trăm cấu hình trên test set rồi chọn cấu hình tốt nhất, test set đã trở thành một phần của quá trình tuning. Kết quả test không còn là ước lượng độc lập về khả năng khái quát hóa.

Quy trình phù hợp:

1. Chia dữ liệu thành train và test trước khi tuning.
2. Chỉ dùng train để thực hiện cross-validation và chọn siêu tham số.
3. Fit cấu hình đã chọn trên toàn bộ train.
4. Đánh giá test một lần sau khi đã chốt quy trình.
5. Nếu tiếp tục thay đổi mô hình dựa trên test, cần một tập đánh giá độc lập khác.

### 11.2. Đặt preprocessing bên trong pipeline

Imputation, scaling, feature selection và các bước học từ dữ liệu phải được fit bên trong từng fold.

Ví dụ, nếu chuẩn hóa toàn bộ dữ liệu trước khi chia fold, thống kê mean và standard deviation từ validation fold đã ảnh hưởng vào preprocessing. Đây là leakage.

Dùng Pipeline giúp mỗi fold fit preprocessing chỉ trên phần training của fold đó.

### 11.3. Dữ liệu theo nhóm và dữ liệu thời gian

Nếu một người dùng có nhiều bản ghi, các bản ghi của cùng người dùng có thể bị chia vào cả train và validation. Điều này tạo leakage theo entity.

Nếu dự báo tương lai, không được chia ngẫu nhiên làm dữ liệu tương lai lọt vào quá trình huấn luyện. Cần dùng time-aware split và chỉ sử dụng feature có sẵn tại prediction time.

### 11.4. Nested cross-validation

Nếu cần ước lượng ít thiên lệch hơn cho toàn bộ quy trình lựa chọn siêu tham số, có thể dùng nested cross-validation:

- Outer folds dùng để đánh giá quy trình.
- Inner folds thực hiện Bayesian optimization và chọn siêu tham số.

Nested CV tốn kém hơn đáng kể vì mỗi outer fold lại chạy một vòng tuning. Nó hữu ích khi dữ liệu hạn chế và cần ước lượng tổng quát hóa của cả quy trình search, không phải bắt buộc cho mọi dự án.

## 12. Ví dụ một chiều: chọn điểm tiếp theo bằng Expected Improvement

Ví dụ dưới đây dùng một hàm tổng hợp để minh họa. Trong bài toán thực, optimizer không biết công thức objective; nó chỉ nhận các quan sát tại những điểm đã thử.

Ta giả sử cần tối thiểu hóa:

\[
f(x)=(x-0.23)^2+0.08\sin(10\pi x),
\qquad 0\leq x\leq1.
\]

### 12.1. Fit Gaussian Process và tính EI

~~~python
import numpy as np
from scipy.stats import norm
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import ConstantKernel, Matern

def objective(x):
    return (x - 0.23) ** 2 + 0.08 * np.sin(10 * np.pi * x)

rng = np.random.default_rng(42)

# Initial observations, not a dense scan of the domain.
x_observed = np.array([0.05, 0.25, 0.55, 0.85])
y_observed = (
    objective(x_observed)
    + rng.normal(0.0, 0.01, size=x_observed.shape)
)

kernel = (
    ConstantKernel(1.0, (1e-3, 1e3))
    * Matern(
        length_scale=0.2,
        length_scale_bounds=(1e-2, 1e2),
        nu=2.5,
    )
)

gp = GaussianProcessRegressor(
    kernel=kernel,
    alpha=1e-4,
    normalize_y=True,
    n_restarts_optimizer=5,
    random_state=42,
)
gp.fit(x_observed.reshape(-1, 1), y_observed)

# Candidate points where the acquisition function will be evaluated.
x_candidates = np.linspace(0.0, 1.0, 1000)
mu, sigma = gp.predict(
    x_candidates.reshape(-1, 1),
    return_std=True,
)

# Expected Improvement for minimization.
xi = 0.01
best_observed = np.min(y_observed)
improvement = best_observed - mu - xi

safe_sigma = np.maximum(sigma, 1e-12)
z = improvement / safe_sigma

ei = (
    improvement * norm.cdf(z)
    + safe_sigma * norm.pdf(z)
)
ei[sigma < 1e-12] = 0.0

next_index = int(np.argmax(ei))
next_x = float(x_candidates[next_index])

print("Best observed objective:", best_observed)
print("Next candidate:", next_x)
print("Predicted mean:", float(mu[next_index]))
print("Predicted uncertainty:", float(sigma[next_index]))
print("Expected improvement:", float(ei[next_index]))
~~~

Các bước trong ví dụ:

1. Bắt đầu với một số điểm quan sát.
2. Fit GP trên các cặp input-output.
3. Dự đoán mean và uncertainty trên các ứng viên.
4. Tính EI cho từng ứng viên.
5. Chọn ứng viên có EI lớn nhất.
6. Trong vòng lặp thực, đánh giá objective tại ứng viên đó rồi thêm kết quả vào dữ liệu quan sát.

Ở đây alpha mô hình hóa nhiễu quan sát trong ma trận covariance huấn luyện. Đây là ví dụ minh họa một bước lựa chọn; chưa phải một framework production đầy đủ.

### 12.2. Vì sao không chỉ chọn mean nhỏ nhất?

Nếu chọn điểm có mean nhỏ nhất, thuật toán chủ yếu exploitation. Một điểm có uncertainty cao có thể bị bỏ qua dù nó có khả năng chứa vùng tốt hơn.

EI tính cả xác suất cải thiện và mức cải thiện kỳ vọng. Tuy vậy, EI cũng không đảm bảo luôn chọn đúng điểm tối ưu thật vì surrogate chỉ là mô hình gần đúng.

## 13. Tìm siêu tham số bằng Optuna và TPE

Optuna cung cấp giao diện khai báo search space, objective và sampler. Ví dụ dưới đây dùng TPE để tìm siêu tham số của SVC trên bộ dữ liệu phân loại ung thư vú có sẵn trong scikit-learn.

Mục tiêu là tối đa hóa ROC-AUC trên cross-validation của tập train. Tập test được tách riêng và không được dùng trong objective.

### 13.1. Chuẩn bị dữ liệu và cross-validation

~~~python
import optuna

from sklearn.datasets import load_breast_cancer
from sklearn.model_selection import (
    train_test_split,
    StratifiedKFold,
    cross_val_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.metrics import roc_auc_score

X, y = load_breast_cancer(return_X_y=True)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    stratify=y,
    random_state=42,
)

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)
~~~

Preprocessing được đặt trong Pipeline để StandardScaler chỉ fit trên training fold. Cross-validation chỉ chạy trên X_train và y_train.

### 13.2. Khai báo objective có điều kiện

~~~python
def objective(trial):
    kernel = trial.suggest_categorical(
        "kernel",
        ["linear", "rbf"],
    )

    params = {
        "C": trial.suggest_float(
            "C",
            1e-3,
            1e3,
            log=True,
        ),
        "kernel": kernel,
        "random_state": 42,
    }

    # gamma is meaningful for the RBF kernel in this search.
    if kernel == "rbf":
        params["gamma"] = trial.suggest_float(
            "gamma",
            1e-5,
            1e1,
            log=True,
        )

    estimator = Pipeline([
        ("scale", StandardScaler()),
        ("svc", SVC(**params)),
    ])

    scores = cross_val_score(
        estimator,
        X_train,
        y_train,
        cv=cv,
        scoring="roc_auc",
        n_jobs=-1,
    )

    return float(scores.mean())
~~~

Mỗi trial:
- Chọn kernel.
- Chọn C trên log-scale.
- Chỉ đề xuất gamma khi kernel là rbf.
- Đánh giá bằng cùng một bộ fold.
- Trả về mean ROC-AUC.

Đây là search space có điều kiện: gamma không được tạo ra cho nhánh linear.

### 13.3. Tạo study và tối ưu tuần tự

~~~python
sampler = optuna.samplers.TPESampler(seed=42)

study = optuna.create_study(
    direction="maximize",
    sampler=sampler,
)

study.optimize(
    objective,
    n_trials=60,
)

print("Best CV ROC-AUC:", study.best_value)
print("Best parameters:", study.best_params)
~~~

TPE dùng kết quả các trial trước để cập nhật phân phối đề xuất cho các trial sau. Thư viện quản lý lịch sử và việc chọn tham số tiếp theo; người dùng vẫn phải định nghĩa objective đúng.

### 13.4. Fit cấu hình được chọn và đánh giá test

~~~python
best_params = study.best_params.copy()

best_estimator = Pipeline([
    ("scale", StandardScaler()),
    ("svc", SVC(**best_params, random_state=42)),
])

best_estimator.fit(X_train, y_train)

test_scores = best_estimator.decision_function(X_test)
test_auc = roc_auc_score(y_test, test_scores)

print("Final test ROC-AUC:", test_auc)
~~~

Test set chỉ được sử dụng sau khi đã chọn cấu hình bằng cross-validation trên train. Không đưa test AUC trở lại objective để tiếp tục tuning.

Nếu muốn so sánh nhiều lần thay đổi thuật toán dựa trên test result, test set sẽ dần trở thành một phần của quá trình lựa chọn. Khi đó cần một tập đánh giá độc lập hoặc một thiết kế đánh giá khác.

## 14. Đọc và diễn giải lịch sử trial

### 14.1. Best trial không kể toàn bộ câu chuyện

Kết quả tối ưu thường cung cấp:
- Best value.
- Best parameters.
- Trial number.
- Trạng thái trial.
- Thời gian và metadata.

Nhưng chỉ xem best trial không cho biết:
- Các trial khác phân bố ra sao.
- Kết quả có ổn định hay không.
- Tham số nào có ảnh hưởng.
- Search space đã được khám phá đến đâu.
- Có nhiều cấu hình gần tương đương hay không.

### 14.2. Phân tích parameter importance

Có thể phân tích mức độ liên hệ giữa giá trị tham số và kết quả trial. Tuy nhiên, parameter importance trong lịch sử tìm kiếm không phải bằng chứng nhân quả.

Ví dụ, nếu sampler chủ yếu thử gamma ở một vùng nhất định khi kernel là rbf, tầm quan trọng ước lượng có thể chịu ảnh hưởng bởi chiến lược lấy mẫu và tương tác giữa các tham số.

### 14.3. Xem phân phối trial

Nên quan sát:
- Objective theo trial number.
- Objective theo từng tham số.
- Tham số nào được chọn thường xuyên.
- Vùng search space chưa được khám phá.
- Tỷ lệ trial lỗi, prune và hoàn tất.
- Thời gian chạy theo cấu hình.

Nếu best value không cải thiện trong nhiều trial, có thể search đã hội tụ tương đối, nhưng cũng có thể acquisition đang khai thác quá nhiều hoặc search space chưa được thiết kế tốt.

### 14.4. So sánh với baseline

Chạy random search với cùng ngân sách đánh giá là cách kiểm tra thực dụng xem Bayesian optimization có tạo giá trị hay không.

So sánh:
- Best validation score sau cùng số trial.
- Score theo số phút hoặc GPU-hour.
- Độ ổn định qua nhiều random seeds.
- Số trial lỗi.
- Chi phí tài nguyên.
- Chất lượng cấu hình sau khi xác nhận.

Không nên kết luận Bayesian optimization tốt hơn chỉ vì một lần chạy duy nhất có kết quả cao hơn.

## 15. Tiêu chí dừng

Một study có thể dừng khi:

1. Hết số trial hoặc ngân sách thời gian.
2. Không có cải thiện đáng kể sau một số trial.
3. Đạt mục tiêu chất lượng tối thiểu.
4. Đạt giới hạn chi phí hoặc tài nguyên.
5. Search space đã được khám phá đủ theo yêu cầu.
6. Các cấu hình tốt nhất đã được đưa sang vòng xác nhận.

Dừng vì không cải thiện trong một khoảng trial không chứng minh đã tìm được tối ưu toàn cục. Có thể cần:
- Thay đổi search space.
- Tăng startup trials.
- Điều chỉnh acquisition hoặc sampler.
- Kiểm tra noise.
- Mở rộng ngân sách.
- So sánh thêm random search.

## 16. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Search space quá rộng | Lãng phí trial vào vùng vô nghĩa | Dùng kiến thức miền và baseline để đặt cận |
| Dùng linear scale cho tham số nhiều bậc độ lớn | Phân bố trial không hợp lý | Dùng log-scale |
| Dùng GP cho không gian rất nhiều chiều mà không kiểm tra | Surrogate khó fit và chi phí lớn | Cân nhắc TPE, RF hoặc phương pháp khác |
| Nhầm surrogate với objective thật | Tin quá mức vào dự đoán | Đánh giá cấu hình bằng objective thực |
| Chỉ exploitation | Dễ mắc kẹt ở vùng đã biết | Dùng acquisition có exploration |
| Chỉ exploration | Lãng phí ngân sách vào vùng ít triển vọng | Điều chỉnh acquisition và ngân sách |
| Không dùng fold nhất quán | Nhiễu giữa cấu hình tăng | Dùng cùng split khi so sánh |
| Chọn theo một seed may mắn | Overfit vào tính ngẫu nhiên | Xác nhận với nhiều seed |
| Dùng test set trong objective | Test leakage | Chỉ tune bằng train/CV |
| Preprocessing trước khi chia fold | Rò rỉ thống kê validation | Đặt preprocessing trong Pipeline |
| Chia ngẫu nhiên dữ liệu thời gian | Học từ tương lai | Dùng time-aware validation |
| Đề xuất tham số không tương thích | Trial lỗi hoặc kết quả vô nghĩa | Search space có điều kiện |
| So sánh trial ở fidelity khác nhau | Kết luận sai về chất lượng | So sánh cùng resource level |
| Prune quá sớm | Bỏ cấu hình hội tụ chậm | Warm-up và kiểm tra intermediate metric |
| Không lưu trạng thái trial | Khó tái lập và audit | Lưu params, metric, seed, data/model version |
| Chỉ xem best trial | Không hiểu độ ổn định của search | Phân tích toàn bộ trial history |
| Không so với random search | Không biết BO có đáng chi phí không | Dùng baseline cùng ngân sách |

## 17. Bài tập tự kiểm tra

### Bài 1. Nhận diện objective

Một dự án phân loại mất cân bằng cần hạn chế false negative.

**Câu hỏi:** Có nên mặc định tối đa hóa accuracy không?

**Tự đối chiếu:** Không nhất thiết. Cần xem xét recall, PR-AUC hoặc một metric có ràng buộc precision/recall phù hợp chi phí nghiệp vụ.

### Bài 2. Surrogate và objective

Một GP dự đoán cấu hình A có mean loss thấp nhất.

**Câu hỏi:** Có thể tuyên bố A là cấu hình tốt nhất mà không chạy thử không?

**Tự đối chiếu:** Không. GP chỉ là surrogate; cần chạy objective thực để có kết quả quan sát.

### Bài 3. Exploration và exploitation

Cấu hình A có mean tốt và uncertainty thấp. Cấu hình B có mean hơi kém hơn nhưng uncertainty cao.

**Câu hỏi:** Vì sao EI có thể chọn B?

**Tự đối chiếu:** B có thể có tiềm năng cải thiện lớn nếu vùng chưa chắc chắn chứa giá trị tốt hơn. EI xét cả mức cải thiện kỳ vọng và uncertainty.

### Bài 4. Expected Improvement

**Câu hỏi:** EI đo xác suất cải thiện hay mức cải thiện kỳ vọng?

**Tự đối chiếu:** EI đo mức cải thiện kỳ vọng. PI mới đo xác suất cải thiện.

### Bài 5. Log-scale

Learning rate nằm trong miền \(10^{-5}\) đến \(10^{-1}\).

**Câu hỏi:** Nên lấy mẫu đều trên linear scale hay log-scale?

**Tự đối chiếu:** Thường nên dùng log-scale vì các bậc độ lớn có ý nghĩa hơn khoảng cách tuyệt đối.

### Bài 6. Conditional search space

SVC dùng kernel linear hoặc rbf.

**Câu hỏi:** Có cần tìm gamma khi kernel là linear trong ví dụ này không?

**Tự đối chiếu:** Không. Chỉ đề xuất gamma trong nhánh rbf để tránh tham số không có ý nghĩa.

### Bài 7. Nhiễu

Hai cấu hình có mean score chênh nhau 0,001 nhưng độ lệch chuẩn qua các seed là 0,02.

**Câu hỏi:** Có thể kết luận cấu hình có mean cao hơn chắc chắn tốt hơn không?

**Tự đối chiếu:** Không. Chênh lệch nhỏ hơn biến động quan sát; cần thêm xác nhận hoặc đánh giá theo cặp.

### Bài 8. Test leakage

Một nhóm thử 100 cấu hình và chọn cấu hình có test score cao nhất.

**Câu hỏi:** Test score đó còn là đánh giá độc lập không?

**Tự đối chiếu:** Không. Test set đã tham gia lựa chọn. Cần tập đánh giá độc lập hoặc thiết kế đánh giá lại.

### Bài 9. Batch optimization

Có 8 trial đang chạy nhưng chưa có kết quả. Optimizer tiếp tục đề xuất các điểm rất gần nhau.

**Câu hỏi:** Vì sao điều này có thể xảy ra?

**Tự đối chiếu:** Optimizer chưa nhận feedback của các trial pending. Batch strategy cần tính đến pending points hoặc dùng cơ chế đa dạng hóa.

### Bài 10. Multi-fidelity

Một cấu hình kém ở 2 epoch nhưng tốt sau 40 epoch.

**Câu hỏi:** Điều gì xảy ra nếu pruner dừng nó quá sớm?

**Tự đối chiếu:** Có thể loại nhầm cấu hình tốt nhưng hội tụ chậm. Cần warm-up và kiểm tra tính dự báo của metric ở fidelity thấp.

### Bài 11. So sánh với random search

Bayesian optimization tìm được score tốt hơn random search trong một lần chạy.

**Câu hỏi:** Đã đủ chứng minh Bayesian optimization luôn tốt hơn chưa?

**Tự đối chiếu:** Chưa. Cần so sánh cùng ngân sách qua nhiều seed và cả chi phí thời gian/tài nguyên.

## 18. Checklist triển khai Bayesian optimization

- [ ] Xác định rõ bài toán maximize hay minimize.
- [ ] Chọn objective phù hợp mục tiêu nghiệp vụ.
- [ ] Tách test set trước khi tuning.
- [ ] Chọn chiến lược validation đúng với dữ liệu phân loại, nhóm hoặc thời gian.
- [ ] Đặt preprocessing bên trong pipeline.
- [ ] Xây dựng search space có cận và kiểu dữ liệu rõ ràng.
- [ ] Dùng log-scale cho tham số trải trên nhiều bậc độ lớn.
- [ ] Mô tả tham số category và điều kiện giữa các tham số.
- [ ] Loại hoặc ghi nhận rõ cấu hình không hợp lệ.
- [ ] Chọn surrogate phù hợp với chiều và cấu trúc search space.
- [ ] Chọn startup design và số trial khởi tạo.
- [ ] Chọn acquisition function và thiết lập exploration.
- [ ] Quyết định có dùng batch, cost-aware hoặc multi-fidelity không.
- [ ] Giữ fold và quy trình đánh giá nhất quán giữa trial.
- [ ] Theo dõi noise và xác nhận cấu hình tốt bằng nhiều seed khi cần.
- [ ] Dùng pruning đúng fidelity, không dừng quá sớm.
- [ ] Lưu params, metric, seed, thời gian và trạng thái từng trial.
- [ ] So sánh với random search cùng ngân sách.
- [ ] Chọn cấu hình từ trial hợp lệ đã quan sát.
- [ ] Fit lại trên toàn bộ train sau khi chốt cấu hình.
- [ ] Đánh giá test sau cùng, không đưa test score trở lại vòng tuning.
- [ ] Lưu cấu hình và môi trường để tái lập.

## Ghi nhớ

Bayesian optimization là chiến lược tối ưu tuần tự: đánh giá một số cấu hình ban đầu, học surrogate từ lịch sử, dùng acquisition function để chọn cấu hình tiếp theo, chạy objective thực và cập nhật lại surrogate. Surrogate dự đoán mean và uncertainty; acquisition cân bằng exploitation với exploration.

Expected Improvement đánh giá mức cải thiện kỳ vọng, Probability of Improvement đánh giá xác suất cải thiện, còn UCB/LCB dùng cận dự đoán để điều chỉnh mức khám phá. Gaussian Process phù hợp với nhiều bài toán liên tục có số chiều thấp đến trung bình; TPE và surrogate dựa trên cây hữu ích cho search space hỗn hợp hoặc có điều kiện.

Thiết kế search space, objective và validation quan trọng không kém thuật toán tối ưu. Dùng log-scale khi thích hợp, xử lý tham số có điều kiện, giữ fold nhất quán và xem xét nhiễu giữa các seed. Nếu có chi phí đánh giá khác nhau, trial song song hoặc fidelity khác nhau, cần tính đến chúng khi lựa chọn thử nghiệm.

Cuối cùng, Bayesian optimization không đảm bảo tìm được tối ưu toàn cục. Hãy so sánh với random search trên cùng ngân sách, phân tích toàn bộ lịch sử trial, xác nhận các cấu hình tốt và giữ test set độc lập cho đánh giá cuối.
