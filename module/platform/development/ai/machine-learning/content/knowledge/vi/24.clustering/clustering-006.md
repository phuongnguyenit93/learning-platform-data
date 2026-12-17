# Gaussian Mixture Model và gán cụm xác suất

Phân cụm thường được dùng khi dữ liệu chưa có nhãn: ta muốn tìm những nhóm mẫu có cấu trúc tương tự nhau. Nhiều thuật toán phân cụm gán mỗi mẫu vào đúng một cụm. Tuy nhiên, ranh giới giữa các nhóm trong dữ liệu thực có thể chồng lấn. Một học viên có hành vi học tập giống cả nhóm học đều đặn lẫn nhóm học theo đợt; một điểm dữ liệu có thể nằm gần hai cụm thay vì thuộc rõ ràng về một cụm duy nhất.

**Gaussian Mixture Model (GMM)** mô tả dữ liệu như hỗn hợp của nhiều phân phối Gaussian. Mỗi thành phần Gaussian đại diện cho một cụm xác suất. Với một mẫu mới, GMM có thể trả về xác suất hậu nghiệm mẫu đó thuộc từng thành phần, thay vì chỉ trả một nhãn cụm. Các xác suất này được gọi là **responsibilities** hay mức độ chịu trách nhiệm của từng thành phần đối với mẫu.

Trong module AI_MACHINE_LEARNING, GMM là một cách chuyển dữ liệu chưa gán nhãn thành bài toán học cấu trúc phân phối, xây dựng biểu diễn cụm và phân tích mức độ không chắc chắn. Người học cần hiểu giả định phân phối, cách ước lượng tham số bằng Expectation-Maximization (EM), cách chọn số thành phần và cách kiểm tra kết quả trên dữ liệu mới.

Sau bài học, người học có thể:

1. Giải thích GMM như một hỗn hợp các phân phối Gaussian có trọng số.
2. Phân biệt hard clustering với soft/probabilistic assignment.
3. Diễn giải trọng số thành phần, trung bình, ma trận hiệp phương sai và responsibilities.
4. Mô tả hai bước E-step và M-step trong thuật toán EM.
5. Phân biệt các cấu hình covariance full, tied, diag và spherical.
6. Chọn số thành phần bằng AIC, BIC và kiểm tra khả năng khái quát hóa.
7. Huấn luyện GMM bằng scikit-learn, đọc xác suất cụm và log-likelihood.
8. Nhận diện giới hạn của giả định Gaussian, vấn đề khởi tạo, ngoại lệ và độ ổn định.

## 1. Từ phân cụm cứng đến phân cụm xác suất

Giả sử có dữ liệu học tập với hai đặc trưng: số phút học mỗi ngày và tỷ lệ bài luyện tập đã hoàn thành. Ta muốn tìm các nhóm hành vi mà không có nhãn sẵn.

Một thuật toán hard clustering như K-Means thường gán mỗi học viên vào đúng một cụm. Kết quả có thể là học viên A thuộc cụm 0, học viên B thuộc cụm 1. Cách gán này thuận tiện khi cần một nhãn nhóm duy nhất, nhưng không thể hiện việc một mẫu nằm gần ranh giới giữa các nhóm.

GMM cung cấp phân phối xác suất trên các thành phần. Một mẫu có thể nhận:

| Thành phần | Xác suất hậu nghiệm |
| --- | ---: |
| Cụm 1 | 0,72 |
| Cụm 2 | 0,25 |
| Cụm 3 | 0,03 |

Mẫu này có xu hướng thuộc cụm 1, nhưng vẫn có mức tương thích đáng kể với cụm 2. Ta có thể dùng nhãn có xác suất lớn nhất khi cần một nhóm duy nhất, hoặc giữ toàn bộ vector xác suất nếu cần biểu diễn sự không chắc chắn.

### 1.1. Một cụm là một thành phần phân phối

GMM giả định dữ liệu được sinh ra từ một trong K thành phần Gaussian. Mỗi thành phần có:

- Trọng số hỗn hợp: tỷ lệ tương đối của thành phần trong mô hình.
- Vector trung bình: vị trí trung tâm của thành phần.
- Ma trận hiệp phương sai: độ phân tán và hướng tương quan của thành phần.

Các thành phần có thể chồng lấn. GMM không yêu cầu mỗi điểm chỉ có thể được giải thích bởi một thành phần với xác suất tuyệt đối bằng 1.

### 1.2. Cụm xác suất không nhất thiết là nhóm ngữ nghĩa

Một Gaussian component là thành phần của mô hình phân phối đã fit. Nó không tự động tương ứng với một loại người dùng, một nhóm hành vi có ý nghĩa nghiệp vụ hoặc một nguyên nhân. Cần xem đặc trưng, phân phối, độ ổn định và bối cảnh trước khi đặt tên hoặc đưa ra hành động dựa trên cụm.

## 2. Phân phối Gaussian nhiều chiều

Với một biến số \(x\), Gaussian (phân phối chuẩn) có dạng chuông, được xác định bởi trung bình \(\mu\) và phương sai \(\sigma^2\):

\[
p(x)=\frac{1}{\sqrt{2\pi\sigma^2}}
\exp\left(-\frac{(x-\mu)^2}{2\sigma^2}\right).
\]

Trung bình xác định vị trí tâm; phương sai xác định mức phân tán quanh tâm.

### 2.1. Gaussian nhiều chiều

Với vector \(x\in\mathbb{R}^d\), phân phối Gaussian nhiều chiều được xác định bởi vector trung bình \(\boldsymbol{\mu}\) và ma trận hiệp phương sai \(\boldsymbol{\Sigma}\):

\[
\mathcal{N}(x\mid\boldsymbol{\mu},\boldsymbol{\Sigma})
=\frac{1}{(2\pi)^{d/2}|\boldsymbol{\Sigma}|^{1/2}}
\exp\left(
-\frac12(x-\boldsymbol{\mu})^T
\boldsymbol{\Sigma}^{-1}(x-\boldsymbol{\mu})
\right).
\]

Ma trận hiệp phương sai mô tả:

- Phương sai của từng đặc trưng trên đường chéo.
- Hiệp phương sai giữa từng cặp đặc trưng ở các phần tử ngoài đường chéo.
- Hướng và độ kéo dài của các đường đồng mật độ trong không gian.

Trong hai chiều, đường đồng mật độ có thể là đường tròn hoặc ellipse tùy cấu trúc covariance. Trong nhiều chiều, ta không thể vẽ trực tiếp toàn bộ hình dạng, nhưng vẫn có thể xem các lát cắt hoặc phép chiếu.

### 2.2. Vì sao covariance quan trọng?

Hai cụm có thể có cùng tâm nhưng độ phân tán khác nhau. Một cụm có thể trải rộng theo chiều số phút học, trong khi cụm khác hẹp theo chiều đó. Hai đặc trưng cũng có thể tương quan dương hoặc âm, làm ellipse nghiêng theo các hướng khác nhau.

Nếu mô hình buộc mọi cụm có covariance hình cầu, nó không thể mô tả đầy đủ các cụm kéo dài hoặc có hướng khác nhau. GMM cho phép chọn cấu trúc covariance linh hoạt hơn, đổi lại cần ước lượng nhiều tham số hơn.

## 3. Gaussian Mixture Model

GMM biểu diễn mật độ xác suất của một mẫu \(x\) bằng tổng có trọng số của K Gaussian:

\[
p(x)=\sum_{k=1}^{K}\pi_k
\mathcal{N}(x\mid\boldsymbol{\mu}_k,\boldsymbol{\Sigma}_k).
\]

Trong đó:

- \(K\): số thành phần Gaussian.
- \(\pi_k\): trọng số của thành phần k.
- \(\boldsymbol{\mu}_k\): vector trung bình của thành phần k.
- \(\boldsymbol{\Sigma}_k\): ma trận hiệp phương sai của thành phần k.

Các trọng số thỏa:

\[
\pi_k\ge0,\qquad \sum_{k=1}^{K}\pi_k=1.
\]

Tổng mật độ là hỗn hợp của các mật độ thành phần. Một mẫu có thể có mật độ cao ở nhiều thành phần cùng lúc.

### 3.1. Biến ẩn chỉ thành phần sinh mẫu

Ta có thể hình dung một biến ẩn \(z\) chọn thành phần Gaussian đã sinh ra mẫu:

\[
z\in\{1,2,\ldots,K\}.
\]

Trước khi quan sát x, xác suất chọn thành phần k là \(\pi_k\). Sau khi quan sát x, ta dùng Bayes để tính xác suất thành phần k đã sinh ra mẫu đó.

### 3.2. Responsibilities

Xác suất hậu nghiệm thành phần k đối với mẫu \(x_i\) là:

\[
\gamma_{ik}
=P(z_i=k\mid x_i)
=\frac{
\pi_k\mathcal{N}(x_i\mid\boldsymbol{\mu}_k,\boldsymbol{\Sigma}_k)
}{
\sum_{j=1}^{K}\pi_j
\mathcal{N}(x_i\mid\boldsymbol{\mu}_j,\boldsymbol{\Sigma}_j)
}.
\]

\(\gamma_{ik}\) được gọi là responsibility. Với mỗi mẫu:

\[
0\le\gamma_{ik}\le1,\qquad
\sum_{k=1}^{K}\gamma_{ik}=1.
\]

Responsibility lớn nghĩa là thành phần đó giải thích mẫu tốt hơn so với các thành phần còn lại sau khi tính cả trọng số hỗn hợp.

### 3.3. Hard assignment từ xác suất

Nếu cần nhãn cụm duy nhất, ta chọn thành phần có responsibility lớn nhất:

\[
\hat z_i=\arg\max_k\gamma_{ik}.
\]

Đây là bước chuyển từ soft assignment sang hard assignment. Thông tin về các thành phần còn lại bị mất; vì vậy nên giữ xác suất khi mức độ không chắc chắn có ý nghĩa.

## 4. Ví dụ tính responsibility

Giả sử tại một điểm x, hai thành phần có:

- Trọng số \(\pi_1=0{,}6\), mật độ Gaussian tại x là 0,2.
- Trọng số \(\pi_2=0{,}4\), mật độ Gaussian tại x là 0,5.

Hai đóng góp chưa chuẩn hóa:

\[
a_1=0{,}6\times0{,}2=0{,}12,
\qquad
a_2=0{,}4\times0{,}5=0{,}20.
\]

Mẫu số:

\[
a_1+a_2=0{,}32.
\]

Do đó:

\[
\gamma_1=\frac{0{,}12}{0{,}32}=0{,}375,
\qquad
\gamma_2=\frac{0{,}20}{0{,}32}=0{,}625.
\]

Mặc dù thành phần 1 có trọng số hỗn hợp lớn hơn, thành phần 2 giải thích điểm x tốt hơn tại vị trí này vì mật độ Gaussian của nó cao hơn. Kết quả hard assignment sẽ là thành phần 2, nhưng xác suất vẫn cho thấy mẫu có 37,5% responsibility thuộc thành phần 1.

## 5. Ước lượng tham số bằng Expectation-Maximization

Nếu biết thành phần nào đã sinh ra mỗi mẫu, ta có thể ước lượng trung bình và covariance của từng nhóm tương tự thống kê có trọng số. Nhưng nhãn thành phần là biến ẩn. **Expectation-Maximization (EM)** giải quyết bằng cách lặp giữa việc ước lượng xác suất thành phần và cập nhật tham số.

EM cho GMM thường bắt đầu từ một bộ tham số ban đầu rồi lặp E-step và M-step đến khi hội tụ hoặc đạt số vòng lặp tối đa.

### 5.1. E-step: tính trách nhiệm

Với tham số hiện tại \(\pi_k,\boldsymbol{\mu}_k,\boldsymbol{\Sigma}_k\), tính responsibility cho từng mẫu:

\[
\gamma_{ik}
=\frac{
\pi_k\mathcal{N}(x_i\mid\boldsymbol{\mu}_k,\boldsymbol{\Sigma}_k)
}{
\sum_{j=1}^{K}
\pi_j\mathcal{N}(x_i\mid\boldsymbol{\mu}_j,\boldsymbol{\Sigma}_j)
}.
\]

E-step chưa đổi tham số; nó tính kỳ vọng về thành phần ẩn dựa trên mô hình hiện tại.

### 5.2. M-step: cập nhật tham số

Tổng responsibility của thành phần k:

\[
N_k=\sum_{i=1}^{n}\gamma_{ik}.
\]

Trọng số hỗn hợp mới:

\[
\pi_k^{\mathrm{new}}=\frac{N_k}{n}.
\]

Trung bình mới:

\[
\boldsymbol{\mu}_k^{\mathrm{new}}
=\frac{1}{N_k}\sum_{i=1}^{n}\gamma_{ik}x_i.
\]

Covariance mới cho thành phần k:

\[
\boldsymbol{\Sigma}_k^{\mathrm{new}}
=\frac{1}{N_k}\sum_{i=1}^{n}
\gamma_{ik}
(x_i-\boldsymbol{\mu}_k^{\mathrm{new}})
(x_i-\boldsymbol{\mu}_k^{\mathrm{new}})^T.
\]

Các công thức trên là cập nhật cho full covariance không có ràng buộc chia sẻ giữa các thành phần. Với covariance_type khác, cấu trúc covariance được ràng buộc theo cấu hình.

### 5.3. Lặp đến hội tụ

Quy trình:

1. Khởi tạo trọng số, trung bình và covariance.
2. E-step: tính responsibilities.
3. M-step: cập nhật trọng số, trung bình và covariance.
4. Tính log-likelihood của dữ liệu dưới mô hình mới.
5. Dừng khi cải thiện log-likelihood đủ nhỏ hoặc đạt max_iter; nếu chưa thì quay lại E-step.

Với cập nhật EM chính xác, log-likelihood trên dữ liệu huấn luyện không giảm qua các vòng lặp trong điều kiện lý thuyết thích hợp. Tuy nhiên, hàm likelihood của GMM không lồi và có thể có nhiều cực đại cục bộ; kết quả phụ thuộc khởi tạo. EM không bảo đảm tìm nghiệm toàn cục tốt nhất.

### 5.4. Log-likelihood

Với các mẫu độc lập, log-likelihood của toàn bộ dữ liệu là:

\[
\mathcal{L}(\theta)
=\sum_{i=1}^{n}\log
\left[
\sum_{k=1}^{K}\pi_k
\mathcal{N}(x_i\mid\boldsymbol{\mu}_k,\boldsymbol{\Sigma}_k)
\right].
\]

Log-likelihood đo mức mô hình giải thích dữ liệu theo mật độ xác suất. Giá trị lớn hơn trên cùng dữ liệu và cùng cách biểu diễn thường cho biết mô hình khớp dữ liệu huấn luyện tốt hơn, nhưng tăng K thường làm likelihood tăng. Vì vậy, không nên chọn số thành phần chỉ bằng cách lấy likelihood huấn luyện lớn nhất.

## 6. Khởi tạo và ổn định EM

EM có thể hội tụ đến nghiệm khác nhau tùy tham số ban đầu. Khởi tạo kém có thể khiến hai thành phần đặt gần nhau, một thành phần nhận quá ít responsibility hoặc nghiệm cuối không tốt.

### 6.1. Khởi tạo bằng K-Means

Một cách phổ biến là dùng K-Means để khởi tạo tâm các thành phần. Sau đó GMM tiếp tục ước lượng covariance và trọng số bằng EM. K-Means chỉ cung cấp điểm bắt đầu; kết quả cuối vẫn là mô hình xác suất GMM.

### 6.2. Chạy nhiều lần khởi tạo

Có thể chạy EM nhiều lần với các khởi tạo khác nhau và giữ nghiệm có lower bound/log-likelihood tốt nhất. Trong scikit-learn:

- n_init: số lần khởi tạo.
- init_params: cách khởi tạo tham số.
- random_state: giúp tái lập lựa chọn ngẫu nhiên.
- max_iter: số vòng lặp tối đa.
- tol: ngưỡng hội tụ.

Tăng n_init thường làm tăng thời gian huấn luyện nhưng giảm rủi ro phụ thuộc vào một khởi tạo bất lợi.

### 6.3. Covariance suy biến

Nếu một thành phần tập trung vào quá ít điểm hoặc các điểm gần như nằm trên một không gian con, covariance có thể gần suy biến. Khi đó nghịch đảo covariance hoặc mật độ Gaussian trở nên không ổn định về số học.

Tham số reg_covar của scikit-learn thêm một lượng nhỏ vào đường chéo covariance để tăng ổn định số học. Giá trị quá lớn cũng làm thay đổi mô hình; nên chọn theo thang đo dữ liệu và kiểm tra kết quả.

### 6.4. Dấu hiệu cần kiểm tra

- Mô hình không hội tụ trong max_iter.
- Một thành phần có trọng số rất nhỏ.
- Covariance gần suy biến hoặc rất lớn bất thường.
- Kết quả thay đổi mạnh giữa các random_state.
- Log-likelihood hoặc BIC thay đổi nhiều giữa các lần fit.

Không nên chỉ tăng max_iter khi kết quả không ổn định; hãy kiểm tra scaling, ngoại lệ, số thành phần, khởi tạo và cấu trúc covariance.

## 7. Các cấu trúc covariance

Trong scikit-learn, GaussianMixture hỗ trợ bốn kiểu covariance:

| covariance_type | Cấu trúc | Khả năng biểu diễn | Số tham số covariance |
| --- | --- | --- | --- |
| full | Mỗi thành phần có ma trận covariance đầy đủ | Ellipse riêng, có thể nghiêng và có tương quan | \(K\,d(d+1)/2\) |
| tied | Mọi thành phần dùng chung một ma trận covariance đầy đủ | Các ellipse có cùng hình dạng/hướng, khác tâm | \(d(d+1)/2\) |
| diag | Mỗi thành phần có covariance đường chéo | Độ phân tán riêng theo từng chiều, không mô hình hóa tương quan trong thành phần | \(K\,d\) |
| spherical | Mỗi thành phần có một phương sai vô hướng | Cụm hình cầu, mỗi cụm có bán kính riêng | \(K\) |

Trong bảng, K là số thành phần và d là số chiều đặc trưng.

### 7.1. Full covariance

Full covariance linh hoạt nhất trong bốn lựa chọn: mỗi cụm có thể có độ rộng và hướng riêng. Nhưng số tham số tăng nhanh theo số chiều, cần nhiều dữ liệu hơn để ước lượng ổn định.

### 7.2. Tied covariance

Tied covariance giả định mọi thành phần có chung ma trận covariance. Các cụm có thể có tâm và trọng số khác nhau, nhưng cùng cấu trúc độ phân tán và tương quan. Đây là ràng buộc giúp giảm số tham số so với full.

### 7.3. Diagonal covariance

Diagonal covariance chỉ giữ phương sai theo từng chiều và đặt hiệp phương sai ngoài đường chéo bằng 0. Nó giảm số tham số, hữu ích khi số chiều lớn hoặc muốn giả định các chiều độc lập có điều kiện trong mỗi thành phần. Nếu đặc trưng tương quan mạnh, giả định này có thể quá hạn chế.

### 7.4. Spherical covariance

Spherical covariance giả định mỗi thành phần có cùng độ phân tán theo mọi hướng, nhưng các thành phần có thể có phương sai khác nhau. Cấu trúc này ít tham số nhất và phù hợp khi các cụm gần hình cầu.

### 7.5. Chọn covariance_type

Không mặc định full luôn tốt nhất. Full có thể tăng likelihood trên train nhưng cũng tăng nguy cơ overfit khi số mẫu ít so với số chiều. Hãy so sánh các cấu hình bằng BIC/AIC, log-likelihood trên dữ liệu giữ lại và độ ổn định của cụm.

## 8. Chọn số thành phần K bằng AIC và BIC

Số thành phần K thường không biết trước. Nếu K quá nhỏ, mô hình có thể gộp nhiều cấu trúc khác nhau vào một Gaussian. Nếu K quá lớn, mô hình có thể tách một nhóm thành nhiều thành phần hoặc học nhiễu.

### 8.1. Akaike Information Criterion

AIC cân bằng độ phù hợp likelihood với số tham số:

\[
AIC=-2\mathcal{L}(\hat\theta)+2q,
\]

trong đó q là số tham số được ước lượng. AIC thấp hơn thường được ưu tiên khi so sánh các mô hình trên cùng dữ liệu.

### 8.2. Bayesian Information Criterion

BIC phạt độ phức tạp mạnh hơn khi số mẫu tăng:

\[
BIC=-2\mathcal{L}(\hat\theta)+q\log n,
\]

với n là số mẫu. BIC thấp hơn thường được ưu tiên trong tập ứng viên khi các giả định so sánh phù hợp.

### 8.3. Đếm tham số của GMM

Với K thành phần, d đặc trưng và covariance full, số tham số thường là:

\[
q=(K-1)+Kd+K\frac{d(d+1)}{2}.
\]

Trong đó:

- K-1 tham số trọng số vì tổng trọng số bằng 1.
- Kd tham số trung bình.
- \(K d(d+1)/2\) tham số covariance đối xứng cho K thành phần.

Với tied, diag và spherical, số tham số covariance thay đổi theo bảng ở mục trước.

### 8.4. Cách diễn giải AIC/BIC

- Chỉ so sánh AIC/BIC giữa các mô hình fit trên cùng tập dữ liệu, cùng tập đặc trưng và cùng cách tiền xử lý.
- Giá trị thấp hơn được ưu tiên trong tập ứng viên đã thử; chênh lệch nhỏ không nhất thiết là bằng chứng mạnh.
- AIC/BIC không chứng minh dữ liệu thật sự được sinh từ đúng GMM.
- BIC có thể hữu ích để chọn K, nhưng kết quả vẫn phụ thuộc giả định Gaussian và cấu trúc covariance.

Không chọn K bằng cách nhìn duy nhất một biểu đồ hoặc một chỉ số. Hãy kết hợp BIC/AIC với log-likelihood trên dữ liệu mới, kích thước thành phần, độ ổn định và ý nghĩa của phân nhóm.

## 9. Chuẩn bị dữ liệu trước khi fit GMM

GMM dựa trên mật độ Gaussian và covariance, nên chất lượng biểu diễn đầu vào ảnh hưởng lớn đến kết quả.

### 9.1. Scale đặc trưng

Nếu một đặc trưng đo bằng hàng nghìn còn đặc trưng khác đo trong khoảng 0–1, covariance và khoảng cách trong không gian có thể bị chi phối bởi đơn vị lớn. StandardScaler thường là điểm bắt đầu:

\[
z_j=\frac{x_j-\mu_{j,\mathrm{train}}}{\sigma_{j,\mathrm{train}}}.
\]

Fit scaler trên train, sau đó dùng cùng scaler transform validation/test. Không fit scaler trên toàn bộ dữ liệu trước khi đánh giá.

### 9.2. Phân phối lệch và ngoại lệ

Gaussian thành phần có dạng ellipse và có đuôi xác định theo covariance. Dữ liệu lệch mạnh, đuôi nặng hoặc có nhiều ngoại lệ có thể không phù hợp với một hỗn hợp Gaussian nhỏ. Có thể xem xét biến đổi log cho biến dương lệch phải, kiểm tra outlier hoặc thử mô hình phân phối khác; mọi biến đổi cần có căn cứ và được đánh giá.

GMM có thể dùng một thành phần để bao phủ ngoại lệ và làm sai lệch các thành phần còn lại. Hãy kiểm tra trọng số, covariance và mật độ theo từng thành phần.

### 9.3. Dữ liệu thiếu và biến phân loại

GaussianMixture trong scikit-learn yêu cầu đầu vào số hữu hạn; cần xử lý missing values trước. Có thể dùng SimpleImputer trong Pipeline. Biến phân loại phải được mã hóa trước, nhưng one-hot có thể tạo phân phối không Gaussian và chiều thưa; cần xem việc mã hóa có hợp lý với mục tiêu phân cụm không.

Không nên coi mã số category như một đại lượng liên tục nếu không có thứ tự thực. GMM giả định hình học Euclidean/covariance trong không gian số; mã hóa tùy tiện có thể làm thay đổi cấu trúc cụm.

### 9.4. Số chiều cao

Khi số chiều lớn, số tham số covariance full tăng nhanh và việc ước lượng có thể không ổn định. Cân nhắc diag/tied covariance, giảm chiều bằng PCA hoặc chọn đặc trưng có căn cứ. Nếu dùng PCA, hãy fit PCA trên train trong pipeline; việc giảm chiều cũng thay đổi hình học và cách diễn giải cụm.

## 10. Huấn luyện GMM bằng scikit-learn

Ví dụ sử dụng dữ liệu tổng hợp hai chiều có ba nhóm chồng lấn. Nhãn gốc chỉ được giữ để đánh giá sau khi fit; không đưa nhãn vào mô hình GMM.

Cài thư viện nếu môi trường chưa có:

```bash
python -m pip install numpy pandas scikit-learn matplotlib
```

### 10.1. Tạo dữ liệu và chia train/test

```python
import numpy as np

from sklearn.datasets import make_blobs
from sklearn.model_selection import train_test_split

X, y_reference = make_blobs(
    n_samples=900,
    centers=3,
    cluster_std=[1.0, 1.5, 0.9],
    random_state=42,
)

# Thay đổi tỷ lệ một chiều để mô phỏng khác biệt đơn vị.
X[:, 1] = X[:, 1] * 25

X_train, X_test, y_train_reference, y_test_reference = (
    train_test_split(
        X,
        y_reference,
        test_size=0.25,
        random_state=42,
    )
)

print("Train:", X_train.shape)
print("Test:", X_test.shape)
```

Trong bài toán phân cụm thật, thường không có y_reference. Biến nhãn trong ví dụ này chỉ giúp kiểm tra xem cấu trúc cụm tìm được có tương đồng với nhãn sinh dữ liệu hay không; nhãn không được dùng để chia tập, fit GMM hoặc chọn cấu hình.

### 10.2. Fit scaler và GMM

```python
from sklearn.preprocessing import StandardScaler
from sklearn.mixture import GaussianMixture

scaler = StandardScaler()
X_train_scaled = scaler.fit_transform(X_train)
X_test_scaled = scaler.transform(X_test)

gmm = GaussianMixture(
    n_components=3,
    covariance_type="full",
    n_init=10,
    max_iter=300,
    reg_covar=1e-6,
    random_state=42,
)

gmm.fit(X_train_scaled)

print("Converged:", gmm.converged_)
print("Iterations:", gmm.n_iter_)
print("Training average log-likelihood:", gmm.score(X_train_scaled))
```

StandardScaler chỉ học mean/std từ train. Test được biến đổi bằng scaler đã fit, không tính lại thống kê. n_init=10 cho phép thử nhiều khởi tạo; reg_covar giúp covariance ổn định hơn về số học.

### 10.3. Gán cụm và lấy xác suất

```python
cluster_ids = gmm.predict(X_test_scaled)
responsibilities = gmm.predict_proba(X_test_scaled)

confidence = responsibilities.max(axis=1)

print("First 5 cluster IDs:", cluster_ids[:5])
print("First 5 responsibility vectors:")
print(responsibilities[:5])
print("First 5 max responsibilities:", confidence[:5])
```

predict trả về thành phần có xác suất hậu nghiệm lớn nhất. predict_proba trả ma trận xác suất với mỗi hàng có tổng gần 1. Một mẫu có max responsibility thấp thường nằm ở vùng chồng lấn giữa các thành phần hoặc không được thành phần nào giải thích rõ.

## 11. Chọn K và covariance_type bằng BIC

Ví dụ dưới so sánh số thành phần từ 1 đến 6 và một số cấu trúc covariance. Tất cả mô hình được fit trên cùng dữ liệu train đã scale.

```python
import pandas as pd

results = []
candidate_models = {}

for covariance_type in ["full", "tied", "diag", "spherical"]:
    for n_components in range(1, 7):
        candidate = GaussianMixture(
            n_components=n_components,
            covariance_type=covariance_type,
            n_init=5,
            max_iter=300,
            reg_covar=1e-6,
            random_state=42,
        )
        candidate.fit(X_train_scaled)

        key = (covariance_type, n_components)
        candidate_models[key] = candidate
        results.append({
            "covariance_type": covariance_type,
            "n_components": n_components,
            "aic": candidate.aic(X_train_scaled),
            "bic": candidate.bic(X_train_scaled),
            "train_log_likelihood":
                candidate.score(X_train_scaled),
            "converged": candidate.converged_,
        })

model_table = pd.DataFrame(results).sort_values("bic")
print(model_table.to_string(index=False))
```

Chọn mô hình có BIC nhỏ nhất trong tập ứng viên:

```python
best_row = model_table.iloc[0]
best_key = (
    best_row["covariance_type"],
    int(best_row["n_components"]),
)
best_gmm = candidate_models[best_key]

print("Selected covariance:", best_key[0])
print("Selected components:", best_key[1])
print("Selected BIC:", best_row["bic"])
```

Đây là lựa chọn theo BIC trên train, không phải kết luận số cụm thật tuyệt đối. Có thể đánh giá thêm log-likelihood trung bình trên test:

```python
test_average_log_likelihood = best_gmm.score(X_test_scaled)
print("Test average log-likelihood:", test_average_log_likelihood)
```

score trả log-likelihood trung bình trên mỗi mẫu. Điểm test cao hơn cho thấy mô hình gán mật độ tốt hơn trên dữ liệu giữ lại khi so sánh cùng cách biểu diễn, nhưng không đảm bảo các thành phần tạo thành nhóm có ý nghĩa nghiệp vụ.

## 12. Đọc xác suất, mức không chắc chắn và mật độ

GMM trả nhiều thông tin hơn nhãn cụm.

### 12.1. Xác suất thành phần lớn nhất

Với mỗi mẫu, ta có thể lấy:

\[
c_i=\max_k P(z_i=k\mid x_i).
\]

Giá trị gần 1 cho thấy một thành phần chiếm ưu thế rõ rệt. Giá trị thấp cho thấy xác suất được chia cho nhiều thành phần. Đây là mức rõ ràng của assignment theo mô hình, không phải xác suất dự đoán đúng một nhãn nghiệp vụ.

### 12.2. Entropy của assignment

Độ không chắc chắn của vector responsibility có thể đo bằng entropy:

\[
H_i=-\sum_{k=1}^{K}\gamma_{ik}\log\gamma_{ik}.
\]

Entropy thấp khi một thành phần chiếm ưu thế; entropy cao khi xác suất được chia đều hơn. Khi tính bằng code, thêm epsilon để tránh log(0). Entropy tối đa là \(\log K\) khi mọi thành phần có xác suất bằng \(1/K\).

### 12.3. Log density của mẫu

score_samples trả log mật độ của từng mẫu theo hỗn hợp:

\[
\log p(x_i).
\]

Giá trị thấp nghĩa là mẫu nằm ở vùng có mật độ thấp theo mô hình đã fit. Đây có thể là tín hiệu để kiểm tra mẫu bất thường, nhưng không tự động là nhãn anomaly: ngưỡng phụ thuộc dữ liệu, mục tiêu và chi phí sai.

```python
test_responsibilities = best_gmm.predict_proba(X_test_scaled)
max_responsibility = test_responsibilities.max(axis=1)

posterior_entropy = -np.sum(
    test_responsibilities
    * np.log(test_responsibilities + 1e-12),
    axis=1,
)

sample_log_density = best_gmm.score_samples(X_test_scaled)

uncertainty_table = pd.DataFrame({
    "cluster": best_gmm.predict(X_test_scaled),
    "max_responsibility": max_responsibility,
    "posterior_entropy": posterior_entropy,
    "log_density": sample_log_density,
})

print(uncertainty_table.head())
```

## 13. Đánh giá chất lượng phân cụm

Phân cụm thường không có nhãn chuẩn. Không có một metric đơn lẻ nào đủ để khẳng định cấu trúc cụm là đúng.

### 13.1. Khi có nhãn tham chiếu

Nếu dữ liệu có nhãn tham chiếu chỉ dùng cho đánh giá, có thể tính:

- Adjusted Rand Index (ARI): đo mức tương đồng của cặp mẫu được gom cùng/khác cụm, đã hiệu chỉnh theo ngẫu nhiên.
- Normalized Mutual Information (NMI): đo lượng thông tin chung giữa nhãn tham chiếu và nhãn cụm.

Hai metric này không yêu cầu số ID cụm khớp trực tiếp với ID nhãn. Nhãn tham chiếu không được đưa vào quá trình fit hoặc chọn cấu hình nếu mục tiêu là phân cụm không giám sát thuần túy.

```python
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score

test_cluster_ids = best_gmm.predict(X_test_scaled)

print(
    "Test ARI:",
    adjusted_rand_score(y_test_reference, test_cluster_ids),
)
print(
    "Test NMI:",
    normalized_mutual_info_score(y_test_reference, test_cluster_ids),
)
```

### 13.2. Khi không có nhãn

Có thể xem:

- BIC/AIC trên cùng dữ liệu và cùng cách preprocessing.
- Log-likelihood trên dữ liệu giữ lại.
- Phân phối trọng số và số mẫu hiệu dụng mỗi thành phần.
- Covariance có ổn định và hợp lý không.
- Assignment có quá nhiều mẫu uncertainty cao không.
- Kết quả có ổn định qua nhiều lần khởi tạo hoặc mẫu bootstrap không.
- Cụm có thể diễn giải bằng các đặc trưng và mục tiêu nghiệp vụ không.

### 13.3. Silhouette và giới hạn với GMM

Silhouette score dựa trên khoảng cách trong không gian đặc trưng và nhãn cụm hard. Nó có thể hữu ích như một góc nhìn bổ sung, nhưng thiên về cụm tách biệt theo khoảng cách và không đánh giá trực tiếp chất lượng mật độ Gaussian hoặc xác suất hậu nghiệm. Với cụm kéo dài, chồng lấn hoặc khác mật độ, silhouette có thể không phản ánh đầy đủ cấu trúc mà GMM mô hình hóa.

Không chọn K chỉ vì silhouette cao nhất nếu mục tiêu là mô hình hóa phân phối hoặc giữ assignment xác suất.

## 14. GMM và K-Means khác nhau thế nào?

| Tiêu chí | K-Means | Gaussian Mixture Model |
| --- | --- | --- |
| Gán cụm | Hard assignment | Soft assignment qua posterior |
| Đại diện cụm | Tâm cụm | Trọng số, mean và covariance |
| Hình dạng | Ưu tiên vùng gần tâm theo khoảng cách Euclidean | Có thể mô tả ellipse và hướng tương quan tùy covariance |
| Mục tiêu học | Giảm tổng bình phương khoảng cách đến tâm | Tối đa hóa likelihood hỗn hợp Gaussian |
| Mức không chắc chắn | Không trực tiếp trả xác suất thành phần | Trả responsibilities cho từng thành phần |
| Số tham số | Tương đối ít | Có thể nhiều, nhất là full covariance |
| Nhạy cảm | Scale, khởi tạo, outlier | Scale, khởi tạo, outlier và giả định Gaussian/covariance |

K-Means có thể được xem như trường hợp giới hạn liên quan đến Gaussian mixture với các giả định đặc biệt về covariance và trọng số. Trong thực tế, không nên coi hai thuật toán là tương đương ở mọi cấu hình.

## 15. Hạn chế và tình huống GMM không phù hợp

### 15.1. Cụm không có dạng Gaussian

GMM mô tả dữ liệu bằng tổng các ellipse Gaussian. Nếu cụm có hình vòng tròn rỗng, hình lưỡi liềm hoặc cấu trúc manifold phức tạp, một số lượng lớn Gaussian có thể cần thiết để xấp xỉ hình dạng đó. DBSCAN hoặc phương pháp phân cụm khác có thể phù hợp hơn tùy mục tiêu.

### 15.2. Nhạy với ngoại lệ và covariance

Một số điểm cực đoan có thể kéo mean hoặc làm covariance phình lớn. Thành phần có rất ít mẫu cũng có thể tạo covariance không ổn định. Cần kiểm tra phân phối, scale, reg_covar và trọng số thành phần.

### 15.3. Số chiều lớn so với số mẫu

Full covariance cần nhiều tham số. Nếu n nhỏ so với d, ước lượng covariance có thể không ổn định. Cân nhắc giảm chiều, chọn covariance đơn giản hơn hoặc thu thập thêm dữ liệu.

### 15.4. Thành phần không đồng nghĩa nhóm thật

Một nhóm ngữ nghĩa có thể được biểu diễn bởi nhiều Gaussian nếu hình dạng phức tạp; ngược lại, một Gaussian có thể gộp nhiều nhóm thực. Số thành phần K là quyết định mô hình hóa, không phải lúc nào cũng bằng số nhóm nghiệp vụ.

### 15.5. Xác suất không phải độ tin cậy đã hiệu chuẩn

Responsibilities là xác suất hậu nghiệm theo GMM đã fit và giả định của nó. Nếu mô hình sai dạng, dữ liệu dịch chuyển hoặc thành phần thiếu, xác suất vẫn có thể rất tự tin nhưng không phản ánh đúng bất định thực tế.

## 16. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Gọi GMM là K-Means có xác suất | Bỏ qua mô hình mật độ và covariance | Hiểu GMM là hỗn hợp Gaussian được fit bằng likelihood |
| Chọn K chỉ theo likelihood train | Likelihood thường tăng khi thêm thành phần | Dùng BIC/AIC, log-likelihood test và độ ổn định |
| Chỉ chạy một khởi tạo EM | Dễ mắc cực đại cục bộ | Tăng n_init và kiểm tra nhiều random_state |
| Không scale các cột khác đơn vị | Covariance bị chi phối bởi thang đo lớn | Fit scaler trên train và transform dữ liệu còn lại |
| Dùng full covariance với ít dữ liệu, nhiều chiều | Ước lượng không ổn định hoặc suy biến | Thử diag/tied, giảm chiều hoặc tăng dữ liệu |
| Không kiểm tra hội tụ | Có thể dùng nghiệm chưa ổn định | Xem converged_, n_iter_ và lower_bound_ |
| Bỏ qua thành phần có trọng số rất nhỏ | Một component có thể chỉ khớp vài điểm bất thường | Kiểm tra weights_, covariance và số mẫu hiệu dụng |
| Coi predict_proba là xác suất đúng nhãn nghiệp vụ | Diễn giải quá mức posterior | Gọi đúng là xác suất thành phần theo mô hình |
| Dùng nhãn tham chiếu trong lúc fit phân cụm | Biến bài toán thành lựa chọn có giám sát | Chỉ dùng nhãn sau fit để đánh giá độc lập |
| Dùng silhouette như tiêu chí duy nhất | Không đo trực tiếp chất lượng density model | Kết hợp BIC, likelihood, posterior và ổn định |
| Fit scaler/PCA trên toàn bộ dữ liệu trước holdout | Leakage từ test vào preprocessing | Fit preprocessing trên train |
| Diễn giải component như nguyên nhân | Kết luận vượt quá bằng chứng | Xem component là cấu trúc thống kê cần kiểm chứng |

## 17. Bài tập thực hành và tự đối chiếu

### Bài tập 1 — Đọc một GMM

Một mô hình có ba thành phần với trọng số:

\[
\pi_1=0{,}5,\qquad \pi_2=0{,}3,\qquad \pi_3=0{,}2.
\]

Một mẫu có responsibilities:

\[
\gamma_1=0{,}2,\qquad \gamma_2=0{,}7,\qquad \gamma_3=0{,}1.
\]

1. Thành phần nào có hard assignment?
2. Vì sao thành phần có trọng số lớn nhất không nhất thiết nhận responsibility lớn nhất?
3. Vector responsibilities có tổng bằng bao nhiêu?

### Bài tập 2 — E-step tính tay

Một mẫu có hai thành phần:

- \(\pi_1=0{,}6\), mật độ tại mẫu là 0,2.
- \(\pi_2=0{,}4\), mật độ tại mẫu là 0,5.

Tính hai responsibility và xác định thành phần được chọn nếu dùng hard assignment.

### Bài tập 3 — Cập nhật M-step

Ba mẫu một chiều có giá trị 1, 3, 5. Một thành phần có responsibilities tương ứng 0,8; 0,5; 0,2.

1. Tính \(N_k\).
2. Tính trung bình có trọng số mới của thành phần.
3. Vì sao responsibility là trọng số mềm thay vì phải gán mỗi mẫu vào một nhóm trước khi cập nhật?

### Bài tập 4 — Chọn covariance

Một tập dữ liệu hai chiều có các cụm kéo dài theo những hướng khác nhau.

1. Vì sao spherical covariance có thể quá hạn chế?
2. Full covariance biểu diễn được điều gì?
3. Nếu số mẫu ít, full covariance có rủi ro gì?
4. Tied và diag khác nhau thế nào?

### Bài tập 5 — Chọn số thành phần

Ba mô hình được fit trên cùng train data:

| K | Số tham số tương đối | BIC |
| ---: | --- | ---: |
| 2 | Thấp | 4.820 |
| 3 | Trung bình | 4.610 |
| 5 | Cao | 4.670 |

1. Mô hình nào được ưu tiên theo BIC?
2. Vì sao không chọn K=5 chỉ vì có nhiều thành phần hơn?
3. Cần kiểm tra gì trên dữ liệu giữ lại?

### Bài tập 6 — Đọc mức không chắc chắn

Hai mẫu có responsibilities:

- Mẫu A: (0,95; 0,03; 0,02).
- Mẫu B: (0,36; 0,34; 0,30).

1. Mẫu nào có assignment rõ ràng hơn?
2. Mẫu nào có entropy cao hơn?
3. Vì sao max responsibility không phải xác suất dự đoán đúng nhãn nghiệp vụ?

### Gợi ý tự đối chiếu

**Bài 1:** Hard assignment là thành phần 2 vì responsibility 0,7 lớn nhất. Trọng số hỗn hợp là tỷ lệ tiên nghiệm; responsibility còn phụ thuộc mật độ của từng Gaussian tại vị trí mẫu. Tổng responsibility là \(0,2+0,7+0,1=1\).

**Bài 2:** Đóng góp chưa chuẩn hóa là 0,12 và 0,20; tổng 0,32. Do đó \(\gamma_1=0,375\), \(\gamma_2=0,625\). Hard assignment là thành phần 2.

**Bài 3:** \(N_k=0,8+0,5+0,2=1,5\). Tổng có trọng số là \(0,8\times1+0,5\times3+0,2\times5=3,3\), nên mean mới là \(3,3/1,5=2,2\). Responsibility cho phép mỗi mẫu đóng góp theo mức độ tương thích với thành phần, không cần gán cứng trước.

**Bài 4:** Spherical chỉ có một phương sai cho mọi hướng nên không mô tả ellipse nghiêng. Full có thể mô tả phương sai và tương quan theo mọi chiều cho từng thành phần, nhưng cần nhiều tham số và dễ bất ổn khi ít mẫu. Tied chia sẻ một covariance đầy đủ giữa các thành phần; diag có covariance riêng theo thành phần nhưng bỏ hiệp phương sai ngoài đường chéo.

**Bài 5:** K=3 có BIC thấp nhất 4.610. BIC đã phạt độ phức tạp nên thêm thành phần không mặc nhiên tốt hơn. Kiểm tra log-likelihood test, trọng số thành phần, covariance, posterior uncertainty và độ ổn định qua khởi tạo.

**Bài 6:** Mẫu A có assignment rõ hơn; mẫu B có xác suất phân bố gần đều nên entropy cao hơn. Max responsibility là posterior theo mô hình GMM, không phải xác suất đúng của một nhãn nghiệp vụ hoặc nhãn thật chưa quan sát.

## 18. Ghi nhớ

GMM mô hình hóa dữ liệu bằng hỗn hợp các Gaussian:

1. **Trọng số \(\pi_k\):** mức đóng góp tiên nghiệm của từng thành phần.
2. **Mean \(\mu_k\):** vị trí trung tâm của thành phần.
3. **Covariance \(\Sigma_k\):** độ phân tán và tương quan giữa các chiều.
4. **Responsibilities:** xác suất hậu nghiệm một mẫu thuộc từng thành phần.
5. **EM:** E-step tính trách nhiệm, M-step cập nhật tham số có trọng số.
6. **Covariance type:** full, tied, diag và spherical tạo các mức linh hoạt khác nhau.
7. **AIC/BIC:** cân bằng độ phù hợp với độ phức tạp khi chọn số thành phần.
8. **Đánh giá:** kiểm tra likelihood trên dữ liệu giữ lại, độ ổn định, trọng số, covariance và mức không chắc chắn.

GMM hữu ích khi muốn mô tả cụm có dạng gần Gaussian và cần biết một mẫu phù hợp với từng cụm ở mức nào. Kết quả xác suất luôn gắn với giả định và tham số của mô hình; hãy kiểm tra chất lượng phân phối và ý nghĩa của các thành phần trước khi dùng chúng cho quyết định thực tế.
