# Log loss, hinge loss và hàm mục tiêu cho phân loại

Trong bài toán phân loại, mô hình cần học cách ánh xạ đặc trưng đầu vào thành nhãn lớp. Nhưng “học đúng nhãn” có thể được diễn đạt bằng nhiều hàm mất mát khác nhau. **Log loss** (cross-entropy trong trường hợp phân loại) đánh giá xác suất mà mô hình gán cho nhãn thật. **Hinge loss** đánh giá điểm số phân loại thông qua khoảng cách tới biên quyết định và khuyến khích mô hình tạo một margin đủ lớn.

Hai hàm mất mát phản ánh hai mục tiêu khác nhau. Log loss phù hợp khi cần học phân phối xác suất và phạt mạnh dự đoán sai nhưng quá tự tin. Hinge loss thường gắn với Support Vector Machine (SVM), tập trung vào biên phân tách và không trực tiếp tạo xác suất. Trong cả hai trường hợp, hàm mục tiêu huấn luyện thường kết hợp loss với regularization để kiểm soát độ phức tạp của mô hình.

Trong module AI_MACHINE_LEARNING, bài học này đặt log loss và hinge loss trong quy trình xây dựng mô hình phân loại: biểu diễn nhãn, tính loss, hiểu margin, chọn regularization, tối ưu tham số, xử lý mất cân bằng lớp và đánh giá mô hình bằng dữ liệu ngoài mẫu. Ta cũng phân biệt loss dùng để huấn luyện với metric dùng để đánh giá và quyết định vận hành.

Sau bài học, người học có thể:

1. Phân biệt loss, objective, metric và decision rule.
2. Tính binary log loss và categorical cross-entropy.
3. Giải thích vì sao log loss phạt mạnh dự đoán sai với confidence cao.
4. Tính hinge loss và squared hinge loss từ margin.
5. So sánh mục tiêu xác suất của logistic regression với mục tiêu margin của SVM.
6. Mô tả regularization L1/L2 và vai trò của hệ số điều chuẩn.
7. Giải thích ảnh hưởng của class imbalance và class weights.
8. Mô tả gradient/subgradient của log loss và hinge loss.
9. Dùng scikit-learn để huấn luyện, đo loss và so sánh mô hình.
10. Chọn loss theo yêu cầu xác suất, biên phân tách và chi phí phân loại.

## 1. Loss, objective và metric trong phân loại

Ba khái niệm thường xuất hiện cùng nhau nhưng không đồng nghĩa.

- **Loss function:** đo mức độ không phù hợp của dự đoán với nhãn thật trên một mẫu hoặc một batch.
- **Objective function:** đại lượng toàn cục mà thuật toán tối ưu, thường là trung bình loss cộng regularization.
- **Evaluation metric:** chỉ số dùng để đánh giá chất lượng mô hình trên validation/test, chẳng hạn accuracy, precision, recall, F1, ROC AUC hoặc log loss.

Ví dụ, logistic regression có thể được huấn luyện bằng log loss cộng L2 regularization. Sau đó mô hình được đánh giá bằng F1 nếu mục tiêu là cân bằng precision và recall. Loss huấn luyện và metric đánh giá có thể khác nhau vì chúng trả lời hai câu hỏi khác nhau.

### 1.1. Ký hiệu

Với n mẫu và K lớp:

- \(x_i\): vector đặc trưng của mẫu i.
- \(y_i\): nhãn thật.
- \(z_{i,c}\): logit hoặc score của mẫu i cho lớp c.
- \(p_{i,c}\): xác suất dự đoán cho lớp c.
- \(\theta\): tập tham số mô hình.

Trong phân loại nhị phân, ta thường dùng \(y_i\in\{0,1\}\) cho logistic loss, hoặc \(y_i\in\{-1,+1\}\) cho hinge loss. Cần đổi cách mã hóa nhãn đúng với công thức và thư viện đang dùng.

### 1.2. Empirical risk

Empirical risk là loss trung bình trên tập huấn luyện:

\[
R_n(\theta)=\frac{1}{n}\sum_{i=1}^{n}
\ell(f_\theta(x_i),y_i).
\]

Nếu chỉ tối thiểu hóa empirical risk, mô hình có thể quá khớp dữ liệu huấn luyện. Vì vậy, objective thường thêm regularization:

\[
J(\theta)=R_n(\theta)+\lambda\Omega(\theta),
\]

trong đó \(\Omega(\theta)\) phạt độ phức tạp của mô hình và \(\lambda\) điều khiển cường độ regularization.

### 1.3. Decision rule không phải loss

Mô hình có thể tạo score hoặc xác suất, sau đó dùng decision rule để chuyển thành nhãn:

- Logistic nhị phân: dự đoán lớp 1 nếu \(p(y=1\mid x)\ge 0,5\) theo mặc định.
- Linear SVM: dự đoán theo dấu của decision score.
- Phân loại nhiều lớp: thường chọn lớp có score hoặc xác suất lớn nhất.

Ngưỡng 0,5 không phải một phần bắt buộc của log loss. Ngưỡng có thể được chọn lại theo chi phí false positive/false negative trên validation.

## 2. Binary log loss

### 2.1. Công thức

Với nhãn \(y\in\{0,1\}\) và xác suất dự đoán lớp dương \(p=P(y=1\mid x)\), binary log loss là:

\[
\ell_{\log}(y,p)=
-\left[y\log(p)+(1-y)\log(1-p)\right].
\]

Nếu \(y=1\), loss rút gọn thành \(-\log(p)\). Nếu \(y=0\), loss là \(-\log(1-p)\).

Vì logarit của xác suất gần 1 gần 0, dự đoán đúng với confidence cao có loss nhỏ. Khi mô hình gán xác suất rất thấp cho nhãn thật, loss tăng nhanh.

### 2.2. Ví dụ tính tay

Giả sử nhãn thật là lớp 1:

| Xác suất dự đoán lớp 1 | Log loss |
| ---: | ---: |
| 0,90 | \(-\ln(0,90)\approx0,105\) |
| 0,70 | \(-\ln(0,70)\approx0,357\) |
| 0,50 | \(-\ln(0,50)\approx0,693\) |
| 0,10 | \(-\ln(0,10)\approx2,303\) |
| 0,01 | \(-\ln(0,01)\approx4,605\) |

Dự đoán xác suất 0,01 cho lớp thật tạo loss lớn hơn nhiều so với dự đoán 0,50. Log loss vì thế nhạy với những dự đoán sai nhưng quá tự tin.

### 2.3. Tính loss cho một tập mẫu

Với n mẫu:

\[
LogLoss=-\frac{1}{n}\sum_{i=1}^{n}
\left[
y_i\log(p_i)+(1-y_i)\log(1-p_i)
\right].
\]

Ví dụ có ba mẫu với nhãn thật \((1,0,1)\), xác suất lớp 1 lần lượt là \((0,8;0,7;0,4)\):

\[
\begin{aligned}
L_1&=-\ln(0,8)\approx0,223,\\
L_2&=-\ln(1-0,7)=-\ln(0,3)\approx1,204,\\
L_3&=-\ln(0,4)\approx0,916.
\end{aligned}
\]

Loss trung bình:

\[
LogLoss\approx\frac{0,223+1,204+0,916}{3}
\approx0,781.
\]

Mẫu thứ hai bị phạt mạnh vì nhãn thật là 0 nhưng mô hình gán xác suất 0,7 cho lớp 1.

### 2.4. Vì sao dùng logarit?

Logarithm biến tích xác suất thành tổng log-probability. Tối đa hóa likelihood của dữ liệu tương đương tối thiểu hóa negative log-likelihood. Cách viết này thuận tiện cho tối ưu hóa và có diễn giải xác suất rõ ràng.

Log loss là một **proper scoring rule**: trong kỳ vọng, dự đoán phân phối xác suất đúng với niềm tin thực sự sẽ tối ưu score. Tính chất này khuyến khích mô hình không chỉ chọn đúng lớp mà còn đưa ra xác suất có ý nghĩa.

### 2.5. Giới hạn số học

Về lý thuyết, \(\log(0)\) không xác định. Trong tính toán, xác suất có thể bị làm tròn thành đúng 0 hoặc 1. Vì vậy cần clipping:

\[
p_{clip}=\min(1-\epsilon,\max(\epsilon,p)).
\]

Chọn epsilon đủ nhỏ theo độ chính xác số học. Không nên clipping quá mạnh vì nó thay đổi loss, đặc biệt với những dự đoán cực đoan.

## 3. Logistic loss từ logit

### 3.1. Sigmoid

Logistic regression tạo score tuyến tính:

\[
z=w^\top x+b.
\]

Chuyển score thành xác suất bằng sigmoid:

\[
p=\sigma(z)=\frac{1}{1+e^{-z}}.
\]

Binary log loss có thể viết trực tiếp theo logit:

\[
\ell(z,y)=\log(1+e^z)-yz.
\]

Dạng logit ổn định số học hơn khi triển khai bằng các hàm như logaddexp hoặc thư viện loss chuyên dụng.

### 3.2. Gradient

Với sigmoid kết hợp binary cross-entropy:

\[
\frac{\partial \ell}{\partial z}=p-y.
\]

Nếu \(z=w^\top x+b\), gradient theo trọng số của một mẫu là:

\[
\nabla_w\ell=(p-y)x,
\qquad
\frac{\partial\ell}{\partial b}=p-y.
\]

Gradient đơn giản này là một lý do logistic regression dễ tối ưu bằng gradient-based methods.

### 3.3. Xác suất và phân loại

Logistic regression cung cấp xác suất dự đoán. Tuy nhiên, xác suất không tự quyết định ngưỡng phân loại. Nếu chi phí bỏ sót lớp dương lớn, có thể chọn threshold thấp hơn 0,5 để tăng recall. Nếu false positive rất tốn kém, có thể tăng threshold để ưu tiên precision.

Chọn threshold trên validation theo chi phí hoặc metric đã định trước; không chọn bằng test cuối.

## 4. Categorical cross-entropy cho nhiều lớp

### 4.1. Softmax

Với K lớp, mô hình tạo logits \(z_1,\ldots,z_K\). Softmax chuyển chúng thành phân phối xác suất:

\[
p_c=\frac{e^{z_c}}{\sum_{j=1}^{K}e^{z_j}}.
\]

Các xác suất không âm và tổng bằng 1.

### 4.2. Cross-entropy với one-hot label

Nếu nhãn thật thuộc lớp k, one-hot target có \(y_k=1\) và các phần tử khác bằng 0. Categorical cross-entropy:

\[
\ell(y,p)=-\sum_{c=1}^{K}y_c\log p_c
=-\log p_k.
\]

Loss tập trung vào xác suất được gán cho lớp đúng. Nếu xác suất lớp thật thấp, loss cao.

### 4.3. Ví dụ

Một bài toán có ba lớp A, B, C. Nhãn thật là B và mô hình dự đoán:

\[
p=(0,1;\ 0,7;\ 0,2).
\]

Cross-entropy:

\[
L=-\log(0,7)\approx0,357.
\]

Nếu mô hình dự đoán \((0,7;0,2;0,1)\), lớp A nhận xác suất lớn nhất nhưng nhãn thật là B:

\[
L=-\log(0,2)\approx1,609.
\]

### 4.4. Label smoothing

Label smoothing thay one-hot target bằng phân phối mềm, ví dụ giảm mục tiêu lớp đúng từ 1 xuống \(1-\alpha\) và phân bổ phần \(\alpha\) cho các lớp khác. Điều này có thể giảm overconfidence trong một số mô hình, nhưng cũng thay đổi mục tiêu học và không thay thế calibration hoặc kiểm tra nhãn nhiễu.

## 5. Hinge loss cho phân loại nhị phân

### 5.1. Nhãn và margin

Hinge loss thường dùng nhãn \(y\in\{-1,+1\}\) và score:

\[
f(x)=w^\top x+b.
\]

Margin có dấu là:

\[
m=yf(x).
\]

- \(m>0\): dự đoán đúng phía của biên.
- \(m<0\): dự đoán sai phía.
- \(m\ge1\): dự đoán đúng và đạt margin tối thiểu theo hinge objective.

### 5.2. Công thức hinge loss

\[
\ell_{hinge}(y,f(x))=\max(0,1-yf(x)).
\]

Nếu margin ít nhất 1, loss bằng 0. Nếu margin nhỏ hơn 1, loss dương; dự đoán sai có margin âm sẽ chịu loss lớn.

### 5.3. Ví dụ tính tay

Giả sử nhãn thật \(y=+1\):

| Score \(f(x)\) | Margin \(yf(x)\) | Hinge loss |
| ---: | ---: | ---: |
| 2,0 | 2,0 | 0 |
| 1,0 | 1,0 | 0 |
| 0,5 | 0,5 | 0,5 |
| 0,0 | 0,0 | 1,0 |
| -0,5 | -0,5 | 1,5 |
| -2,0 | -2,0 | 3,0 |

Điểm nằm đúng phía nhưng chưa đủ xa biên vẫn có loss. Đây là khác biệt quan trọng so với việc chỉ phạt nhãn phân loại sai.

### 5.4. Margin và support vectors

Trong SVM, các điểm nằm trên hoặc trong margin ảnh hưởng trực tiếp tới nghiệm tối ưu. Các điểm ở ngoài margin và được phân loại đúng thường có hinge loss bằng 0, nên không đóng góp gradient của phần hinge tại nghiệm đó. Những điểm gần biên hoặc bị phân loại sai thường được gọi là support vectors trong nghiệm SVM.

Hinge loss khuyến khích biên có khoảng cách lớn, đồng thời regularization kiểm soát độ lớn của trọng số.

## 6. Squared hinge loss

Một biến thể thường dùng là bình phương hinge loss:

\[
\ell_{sqhinge}(y,f(x))=
\left[\max(0,1-yf(x))\right]^2.
\]

Ví dụ với margin 0,5:
- Hinge loss = 0,5.
- Squared hinge loss = 0,25.

Với margin -0,5:
- Hinge loss = 1,5.
- Squared hinge loss = 2,25.

Squared hinge làm lỗi margin lớn tăng nhanh hơn. Nó có đạo hàm liên tục tại margin bằng 1, dù hàm vẫn có điểm chuyển vùng. LinearSVC của scikit-learn mặc định dùng squared hinge loss; nếu muốn hinge loss thuần, có thể chọn cấu hình loss phù hợp với penalty và solver được hỗ trợ trong phiên bản đang dùng.

Không nên nhầm hinge và squared hinge: chúng có cùng vùng bằng 0 nhưng phạt các margin vi phạm theo tốc độ khác nhau.

## 7. Hinge loss nhiều lớp

Một cách mở rộng hinge loss cho K lớp là multiclass margin loss dạng Crammer–Singer:

\[
\ell(x,y)=
\max\left(0,\ 1+\max_{j\ne y}s_j(x)-s_y(x)\right),
\]

trong đó \(s_y(x)\) là score lớp thật và \(s_j(x)\) là score của lớp khác.

Loss bằng 0 khi score lớp thật lớn hơn score lớp cạnh tranh cao nhất ít nhất 1. Nếu lớp khác có score quá gần hoặc vượt lớp thật, loss dương.

Có nhiều biến thể multiclass hinge và cách triển khai khác nhau. Khi dùng thư viện, cần đọc đúng định nghĩa metric/loss và định dạng decision scores; không mặc định mọi implementation đều dùng cùng một công thức.

## 8. Log loss và hinge loss khác nhau thế nào?

| Khía cạnh | Log loss | Hinge loss |
| --- | --- | --- |
| Đầu ra tự nhiên | Xác suất | Score/margin |
| Mục tiêu | Tăng xác suất cho nhãn đúng | Đặt nhãn đúng cách biên ít nhất một margin |
| Phạt dự đoán đúng nhưng chưa chắc | Có | Có nếu margin < 1 |
| Phạt dự đoán sai tự tin | Tăng mạnh theo log-probability | Tăng theo margin vi phạm |
| Loss bằng 0 | Xác suất nhãn đúng bằng 1 trong giới hạn lý tưởng | Margin đạt ít nhất 1 |
| Dùng phổ biến | Logistic regression, neural classifier | Linear SVM, kernel SVM |
| Xác suất đầu ra | Có thể lấy trực tiếp qua sigmoid/softmax | Không trực tiếp; cần calibration nếu cần xác suất |

### 8.1. Khi cần xác suất

Nếu ứng dụng cần xác suất để xếp hạng rủi ro, tính expected cost hoặc ra quyết định theo nhiều ngưỡng, log loss là mục tiêu tự nhiên. Tuy nhiên, tối ưu log loss không bảo đảm calibration hoàn hảo trên dữ liệu triển khai; vẫn cần kiểm tra reliability và calibration ngoài mẫu.

### 8.2. Khi cần biên phân tách

Nếu mục tiêu chính là phân loại với margin lớn, SVM hinge objective có thể phù hợp. SVM tập trung vào các điểm gần biên, điều này có thể tạo bộ phân loại hiệu quả trong không gian đặc trưng phù hợp.

### 8.3. Không có loss tốt nhất trong mọi bài toán

Lựa chọn phụ thuộc:
- Có cần xác suất dự đoán hay chỉ cần nhãn/score?
- Chi phí false positive và false negative ra sao?
- Dữ liệu có nhiễu nhãn hoặc outlier không?
- Số lớp và mức độ mất cân bằng?
- Quy mô dữ liệu, số chiều và cấu trúc đặc trưng?
- Yêu cầu latency, khả năng giải thích và cập nhật mô hình?

Cần so sánh trên cùng split, cùng preprocessing và cùng quy tắc lựa chọn threshold.

## 9. Regularization và hàm mục tiêu hoàn chỉnh

Loss đo độ phù hợp trên dữ liệu; regularization kiểm soát độ phức tạp. Một objective tuyến tính tổng quát:

\[
J(w,b)=\frac{1}{n}\sum_{i=1}^{n}
\ell(y_i,f_{w,b}(x_i))+\lambda\Omega(w).
\]

Intercept b thường không bị regularize trong các mô hình tuyến tính thông dụng, nhưng cần kiểm tra implementation cụ thể.

### 9.1. L2 regularization

\[
\Omega(w)=\frac{1}{2}\|w\|_2^2
=\frac{1}{2}\sum_jw_j^2.
\]

L2 phạt trọng số lớn và thường làm hệ số co lại một cách liên tục. Nó phù hợp khi nhiều đặc trưng cùng đóng góp và muốn kiểm soát độ lớn tổng thể.

### 9.2. L1 regularization

\[
\Omega(w)=\|w\|_1=\sum_j|w_j|.
\]

L1 có thể đẩy một số trọng số về 0, tạo mô hình thưa. Nó có thể hỗ trợ chọn đặc trưng, nhưng khi các đặc trưng tương quan mạnh, việc chọn biến có thể không ổn định.

### 9.3. Elastic Net

Elastic Net kết hợp L1 và L2:

\[
\Omega(w)=
\rho\|w\|_1+
\frac{1-\rho}{2}\|w\|_2^2,
\]

với \(\rho\in[0,1]\). Nó cân bằng tính thưa của L1 và sự ổn định của L2.

### 9.4. Logistic regression objective

Một dạng objective:

\[
J_{logistic}(w,b)=
\frac{1}{n}\sum_i
\left[
-y_i\log p_i-(1-y_i)\log(1-p_i)
\right]
+\lambda\Omega(w).
\]

Tối ưu hóa tìm tham số để giảm negative log-likelihood và regularization.

### 9.5. SVM objective

Một dạng soft-margin SVM primal:

\[
\min_{w,b,\xi}
\frac{1}{2}\|w\|_2^2+C\sum_i\xi_i
\]

với ràng buộc:

\[
y_i(w^\top x_i+b)\ge1-\xi_i,\qquad \xi_i\ge0.
\]

Slack \(\xi_i\) cho phép một số mẫu nằm trong margin hoặc bị phân loại sai. Hinge loss là dạng không ràng buộc tương ứng. Một số tài liệu dùng trung bình loss thay cho tổng loss; khi đó quan hệ giữa hệ số regularization và C thay đổi theo n. Vì vậy không so sánh trực tiếp trị số C giữa các thư viện hoặc cách scale objective khác nhau.

### 9.6. C trong scikit-learn

Trong LogisticRegression, SVC và LinearSVC, C thường điều khiển nghịch đảo cường độ regularization:
- C nhỏ: regularization mạnh hơn, mô hình bị phạt trọng số lớn nhiều hơn.
- C lớn: regularization yếu hơn, mô hình ưu tiên fit dữ liệu huấn luyện hơn.

C không phải ngưỡng confidence. Cũng không phải learning rate.

## 10. Ảnh hưởng của mất cân bằng lớp và sample weights

### 10.1. Vì sao mất cân bằng ảnh hưởng loss?

Nếu 95% mẫu thuộc lớp 0 và 5% thuộc lớp 1, loss trung bình theo mẫu có thể bị lớp 0 chi phối. Mô hình có thể giảm loss tổng bằng cách dự đoán tốt lớp đa số nhưng bỏ qua lớp hiếm.

### 10.2. Weighted loss

Có thể gán trọng số \(a_i\) cho từng mẫu:

\[
J(\theta)=
\frac{\sum_i a_i\ell_i(\theta)}{\sum_i a_i}
+\lambda\Omega(\theta).
\]

Nếu muốn chú ý hơn đến lớp thiểu số, có thể tăng trọng số cho mẫu lớp đó. Trong scikit-learn, nhiều estimator hỗ trợ class_weight="balanced" hoặc sample_weight, nhưng cách hỗ trợ phụ thuộc estimator.

### 10.3. Đánh đổi

Tăng trọng số lớp hiếm có thể cải thiện recall lớp đó nhưng cũng tăng false positive. Không nên chọn class weights chỉ dựa trên tỷ lệ lớp; cần đánh giá precision, recall, F1, PR AUC và chi phí thực tế trên validation.

### 10.4. Không nhầm class weighting với thay đổi prior

Weighted loss làm thay đổi mục tiêu tối ưu tương đối giữa các lớp. Xác suất đầu ra sau huấn luyện có thể không còn phản ánh trực tiếp prior thực tế của quần thể triển khai. Nếu cần xác suất rủi ro đáng tin, hãy đánh giá calibration trên dữ liệu đại diện cho môi trường triển khai.

## 11. Tối ưu hóa log loss và hinge loss

### 11.1. Gradient descent

Gradient descent cập nhật tham số theo hướng giảm objective:

\[
\theta_{t+1}=\theta_t-\eta\nabla_\theta J(\theta_t),
\]

trong đó \(\eta\) là learning rate.

- Learning rate quá lớn có thể làm objective dao động hoặc phân kỳ.
- Learning rate quá nhỏ khiến hội tụ chậm.
- Feature scaling giúp các chiều có thang đo tương đương hơn và thường cải thiện điều kiện tối ưu.

### 11.2. Gradient log loss

Với logistic regression nhị phân, \(p_i=\sigma(w^\top x_i+b)\):

\[
\nabla_wJ=
\frac{1}{n}\sum_i(p_i-y_i)x_i+\lambda w
\]

cho L2 penalty với quy ước hệ số tương ứng. Gradient bias là trung bình \(p_i-y_i\) nếu không regularize intercept.

### 11.3. Subgradient hinge loss

Với một mẫu có margin \(m_i=y_i(w^\top x_i+b)\):

- Nếu \(m_i>1\), hinge loss bằng 0 và subgradient của phần loss bằng 0.
- Nếu \(m_i<1\), gradient theo w của loss là \(-y_ix_i\).
- Tại \(m_i=1\), hàm không khả vi; có thể dùng một subgradient hợp lệ.

Điểm nằm ngoài margin không đóng góp gradient hinge, còn điểm vi phạm margin tiếp tục tác động tới ranh giới.

### 11.4. Batch, mini-batch và stochastic optimization

- Batch gradient dùng toàn bộ dữ liệu cho mỗi bước.
- Stochastic gradient dùng một mẫu.
- Mini-batch gradient dùng một nhóm nhỏ mẫu.

Mini-batch thường cân bằng giữa hiệu suất tính toán và độ nhiễu gradient. Với dữ liệu lớn, SGD hoặc solver chuyên dụng có thể phù hợp. Với logistic regression tuyến tính, các solver như lbfgs, liblinear, saga có điều kiện hỗ trợ penalty và dữ liệu khác nhau.

### 11.5. Convexity

Logistic loss và hinge loss kết hợp L2 regularization trong mô hình tuyến tính tạo objective lồi theo tham số. Điều này giúp tối ưu hóa có cấu trúc tốt hơn. Với mạng neural nhiều tầng, dù loss cuối có thể là cross-entropy, objective theo toàn bộ trọng số thường không lồi.

## 12. Thực hành scikit-learn: logistic regression và log loss

Ví dụ dưới giả định dữ liệu đã được chia thành train, validation và test. Không dùng test để chọn C, threshold hoặc preprocessing.

### 12.1. Pipeline và huấn luyện

```python
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

logistic_model = make_pipeline(
    StandardScaler(),
    LogisticRegression(
        C=1.0,
        max_iter=2000,
        class_weight=None,
        random_state=42,
    ),
)

logistic_model.fit(X_train, y_train)
probabilities = logistic_model.predict_proba(X_test)
predictions = logistic_model.predict(X_test)
```

Scaling được fit bên trong pipeline trên train, tránh dùng thông tin validation/test khi tính mean và standard deviation.

### 12.2. Tính log loss và metric phân loại

```python
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    log_loss,
)

test_log_loss = log_loss(
    y_test,
    probabilities,
    labels=logistic_model.named_steps["logisticregression"].classes_,
)

print("Log loss:", test_log_loss)
print("Accuracy:", accuracy_score(y_test, predictions))
print(classification_report(y_test, predictions))
```

Log loss đánh giá xác suất, trong khi accuracy đánh giá nhãn sau decision rule. Hai mô hình có thể cùng accuracy nhưng log loss khác nhau vì confidence của chúng khác nhau.

### 12.3. Chọn threshold trên validation

```python
import numpy as np
from sklearn.metrics import precision_score, recall_score

validation_prob = logistic_model.predict_proba(X_valid)
classes = logistic_model.named_steps["logisticregression"].classes_
if len(classes) != 2:
    raise ValueError("This threshold example expects binary classification.")

negative_label, positive_label = classes[0], classes[1]
positive_index = list(classes).index(positive_label)
p_valid = validation_prob[:, positive_index]

thresholds = np.arange(0.10, 0.91, 0.05)
threshold_results = []

for threshold in thresholds:
    pred_valid = np.where(
        p_valid >= threshold,
        positive_label,
        negative_label,
    )
    threshold_results.append({
        "threshold": float(threshold),
        "precision": precision_score(
            y_valid, pred_valid, pos_label=positive_label,
            zero_division=0,
        ),
        "recall": recall_score(
            y_valid, pred_valid, pos_label=positive_label,
            zero_division=0,
        ),
    })

print(threshold_results)
```

Trong ví dụ này, mô hình đã fit trên train; validation chỉ dùng để chọn threshold. Trong một workflow hoàn chỉnh, siêu tham số C cũng cần được chọn bằng validation hoặc cross-validation bên trong train, rồi refit theo quy trình đã khóa trước khi đánh giá test.

## 13. Thực hành scikit-learn: SVM và hinge loss

### 13.1. LinearSVC

```python
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import LinearSVC

svm_model = make_pipeline(
    StandardScaler(),
    LinearSVC(
        C=1.0,
        loss="squared_hinge",
        class_weight=None,
        max_iter=5000,
        random_state=42,
    ),
)

svm_model.fit(X_train, y_train)
svm_predictions = svm_model.predict(X_test)
decision_scores = svm_model.decision_function(X_test)
```

LinearSVC mặc định dùng squared hinge. Nếu đổi sang hinge loss thuần, cần chọn tổ hợp penalty/dual hợp lệ theo phiên bản scikit-learn. decision_function trả score hoặc margin, không phải xác suất.

### 13.2. Đo hinge loss

```python
from sklearn.metrics import hinge_loss

svm_classes = svm_model.named_steps["linearsvc"].classes_
if len(svm_classes) != 2:
    raise ValueError("This hinge-loss example expects binary classification.")

positive_label = svm_classes[1]
y_test_signed = np.where(np.asarray(y_test) == positive_label, 1, -1)

test_hinge = hinge_loss(
    y_test_signed,
    decision_scores,
)

print("Hinge loss:", test_hinge)
```

hinge_loss đo loss từ decision scores. Nếu estimator được huấn luyện bằng squared hinge, metric hinge_loss ở đây vẫn tính hinge loss chuẩn, không phải squared hinge objective của estimator. Cần phân biệt loss huấn luyện với loss được báo cáo.

Đoạn code trên dành cho phân loại nhị phân: decision score dương của LinearSVC tương ứng lớp thứ hai trong classes_, vì vậy nhãn thật được đổi sang -1/+1 trước khi gọi hinge_loss. Với bài toán nhiều lớp, dùng decision score dạng ma trận và API multiclass cùng danh sách labels phù hợp.

### 13.3. So sánh logistic và SVM công bằng

Để so sánh:
- Dùng cùng train/validation/test split.
- Dùng preprocessing được fit riêng trong pipeline.
- Chọn hyperparameter trên cùng validation protocol.
- Báo cáo metric phù hợp với mục tiêu.
- Nếu so xác suất, SVM cần calibration riêng bằng dữ liệu validation/calibration.
- Không so sánh log loss của logistic với hinge loss của SVM như thể hai con số cùng thang đo.

Một bảng báo cáo có thể gồm accuracy, macro F1, PR AUC, log loss (nếu có xác suất) và hinge loss (nếu có decision scores). Metric chính cần được xác định trước.

## 14. Calibration và xác suất từ SVM

Hinge objective chỉ yêu cầu score có margin tốt. Một score bằng 2 không có nghĩa xác suất đúng là 0,88 hay 0,98. Không nên diễn giải trực tiếp decision score như xác suất.

Nếu cần xác suất từ SVM, có thể hiệu chuẩn score bằng:
- Sigmoid/Platt scaling.
- Isotonic regression khi có đủ dữ liệu calibration.
- CalibratedClassifierCV với protocol phù hợp.

Tập calibration phải độc lập với dữ liệu dùng để fit mô hình nền. Nếu dùng cross-validation, cần tránh để cùng một quan sát tham gia fit mô hình tạo score calibration theo cách gây leakage.

Sau calibration, kiểm tra reliability diagram, Brier score và log loss trên tập đánh giá độc lập. Calibration có thể suy giảm khi phân phối dữ liệu thay đổi.

## 15. Chọn loss theo yêu cầu bài toán

| Nhu cầu | Lựa chọn nên cân nhắc | Lưu ý |
| --- | --- | --- |
| Cần xác suất có ý nghĩa | Logistic regression với log loss | Kiểm tra calibration |
| Phân loại tuyến tính, ưu tiên margin | Linear SVM với hinge/squared hinge | Score không phải xác suất |
| Nhiều lớp với xác suất | Softmax cross-entropy | Kiểm tra class-wise calibration |
| Lớp hiếm quan trọng | Weighted log loss hoặc weighted hinge | Đánh giá precision/recall từng lớp |
| Nhiều đặc trưng và cần sparse model | L1 hoặc Elastic Net | Chọn regularization bằng validation |
| Lỗi lớn ở một nhóm lớp rất tốn kém | Class/sample weights hoặc cost-sensitive objective | Xác định chi phí từ nghiệp vụ |
| Cần thứ hạng xác suất | Log loss và calibration | Đánh giá thêm ranking/calibration metrics |

### 15.1. Quy trình lựa chọn

1. Xác định đầu ra cần là xác suất, score hay nhãn.
2. Xác định chi phí các loại lỗi.
3. Chọn baseline đơn giản.
4. Chọn loss và regularization phù hợp.
5. Chuẩn hóa đặc trưng trong pipeline nếu cần.
6. Chọn hyperparameter bằng validation/cross-validation.
7. Đánh giá trên test bằng metric đã định trước.
8. Kiểm tra calibration, bias và hiệu quả theo từng lớp.

## 16. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Nhầm loss với accuracy | Hiểu sai điều mô hình tối ưu | Phân biệt loss, objective và metric |
| Dùng nhãn 0/1 trực tiếp trong công thức hinge | Margin tính sai | Mã hóa nhãn thành -1/+1 hoặc dùng API xử lý nhãn đúng |
| Coi hinge loss bằng 0 nghĩa là xác suất đúng 100% | Diễn giải sai margin thành xác suất | Nhớ hinge chỉ đo margin |
| Coi decision score của SVM là probability | Xác suất không có ý nghĩa | Calibration nếu cần xác suất |
| Chọn threshold bằng test | Leakage trong đánh giá | Chọn trên validation |
| So sánh log loss và hinge loss trực tiếp | So sánh hai thang đo khác nhau | Dùng metric chung phù hợp cho cả mô hình |
| Bỏ qua scaling cho mô hình tuyến tính có regularization | Đặc trưng thang lớn chi phối penalty | Dùng StandardScaler trong pipeline |
| Dùng class_weight mà không kiểm tra precision | Tăng false positive ngoài dự kiến | Báo cáo metric theo lớp và chọn theo chi phí |
| Dùng C lớn vì nghĩ luôn tốt hơn | Overfit có thể tăng | Tune C bằng validation |
| Đánh giá log loss trên nhãn không khớp thứ tự cột xác suất | Tính sai loss | Dùng classes_ và tham số labels rõ ràng |
| Nhầm hinge với squared hinge | Diễn giải sai mức phạt | Ghi đúng loss estimator dùng và metric báo cáo |
| Fit scaler trước khi chia dữ liệu | Validation/test leakage | Đặt scaler trong pipeline |
| Chỉ báo cáo accuracy với dữ liệu mất cân bằng | Che khuất lớp thiểu số | Dùng macro F1, recall, PR AUC và confusion matrix |
| Bỏ qua calibration drift | Xác suất triển khai kém tin cậy | Theo dõi và hiệu chuẩn lại trên dữ liệu mới có nhãn |

## 17. Bài tập thực hành

### Bài tập 1 — Tính binary log loss

Một mẫu có nhãn thật \(y=1\). Tính log loss khi mô hình dự đoán p lần lượt là 0,8; 0,5; 0,1. Giải thích vì sao trường hợp cuối bị phạt mạnh.

### Bài tập 2 — Tính hinge loss

Với nhãn \(y=+1\), mô hình cho score lần lượt là 1,5; 0,4; -0,6.

1. Tính margin cho mỗi mẫu.
2. Tính hinge loss.
3. Tính squared hinge loss.
4. Mẫu nào nằm ngoài margin và có loss bằng 0?

### Bài tập 3 — Categorical cross-entropy

Nhãn thật thuộc lớp C. Mô hình dự đoán:
- Mô hình A: (0,1; 0,2; 0,7).
- Mô hình B: (0,6; 0,3; 0,1).

Tính cross-entropy của mỗi mô hình và so sánh.

### Bài tập 4 — Loss và metric

Hai mô hình có accuracy cùng bằng 90%. Mô hình A có log loss 0,25; mô hình B có log loss 0,80.

1. Vì sao accuracy giống nhau nhưng log loss khác?
2. Mô hình nào đưa ra xác suất tốt hơn theo log loss?
3. Cần kiểm tra thêm gì trước khi triển khai?

### Bài tập 5 — Regularization

Một logistic regression có train loss rất thấp nhưng validation loss cao.

1. Hiện tượng nào có thể xảy ra?
2. Thử thay đổi C theo hướng nào để tăng regularization?
3. Vì sao cần chọn C bằng validation?

### Bài tập 6 — Mất cân bằng lớp

Tập huấn luyện có 980 mẫu lớp 0 và 20 mẫu lớp 1. Mô hình đạt accuracy 98% bằng cách dự đoán tất cả mẫu là lớp 0.

1. Vì sao accuracy gây hiểu lầm?
2. Cần xem những metric nào?
3. Class weights có thể giúp gì và có đánh đổi nào?

## 18. Đáp án tự đối chiếu

**Bài 1:** Với y=1, loss là \(-\ln(p)\). p=0,8 cho khoảng 0,223; p=0,5 cho khoảng 0,693; p=0,1 cho khoảng 2,303. Mô hình càng gán xác suất thấp cho nhãn thật thì loss càng lớn.

**Bài 2:** Margin lần lượt là 1,5; 0,4; -0,6. Hinge loss là 0; 0,6; 1,6. Squared hinge là 0; 0,36; 2,56. Mẫu có margin 1,5 nằm ngoài margin và có loss bằng 0.

**Bài 3:** Cross-entropy chỉ lấy âm log xác suất của lớp thật C. Mô hình A có \(-\ln(0,7)\approx0,357\); mô hình B có \(-\ln(0,1)\approx2,303\). A gán xác suất cao hơn cho lớp đúng nên có loss thấp hơn.

**Bài 4:** Accuracy chỉ xét nhãn sau threshold, còn log loss xét cả xác suất và mức độ tự tin. A có log loss thấp hơn trong ví dụ. Trước triển khai cần kiểm tra calibration, hiệu quả theo lớp, threshold, dữ liệu ngoài mẫu và chi phí lỗi.

**Bài 5:** Có thể mô hình overfit. Trong scikit-learn, giảm C thường tăng regularization. Chọn C bằng validation hoặc cross-validation để ước lượng khả năng khái quát hóa, không dùng test để tune.

**Bài 6:** Dự đoán tất cả là lớp 0 cho accuracy 980/1000 = 98% nhưng recall lớp 1 bằng 0. Cần xem confusion matrix, precision/recall/F1 theo lớp, macro F1, balanced accuracy và PR AUC. Class weights có thể tăng ảnh hưởng lớp 1 nhưng có thể làm false positive tăng; cần chọn trên validation theo chi phí.

## 19. Ghi nhớ

Log loss và hinge loss biểu diễn hai cách học khác nhau cho bài toán phân loại:

1. **Log loss:** đo negative log-probability của nhãn thật; phạt mạnh dự đoán sai nhưng quá tự tin.
2. **Cross-entropy:** mở rộng log loss cho phân loại nhiều lớp bằng softmax.
3. **Hinge loss:** phạt mẫu có margin nhỏ hơn 1; tập trung học biên phân tách.
4. **Squared hinge:** bình phương phần margin vi phạm, làm lỗi lớn tăng nhanh hơn.
5. **Regularization:** thêm L1/L2/Elastic Net vào objective để kiểm soát độ phức tạp.
6. **Class/sample weights:** thay đổi ảnh hưởng tương đối của từng lớp hoặc từng mẫu; cần đo cả precision và recall.
7. **Optimization:** log loss có gradient đơn giản; hinge dùng subgradient ở vùng vi phạm margin.
8. **Xác suất:** logistic tạo xác suất; SVM score cần calibration nếu muốn diễn giải xác suất.
9. **Đánh giá:** dùng cùng split và metric phù hợp; không so sánh trực tiếp trị số log loss với hinge loss.
10. **Quy trình:** chọn loss, regularization, threshold và calibration bằng validation; giữ test độc lập.

Không có hàm mất mát tốt nhất cho mọi bài toán phân loại. Hãy chọn theo loại đầu ra cần thiết, chi phí lỗi, phân phối lớp và yêu cầu vận hành; sau đó kiểm chứng bằng dữ liệu ngoài mẫu và các metric phản ánh đúng mục tiêu.

