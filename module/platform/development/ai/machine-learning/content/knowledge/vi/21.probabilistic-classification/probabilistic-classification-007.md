# Linear discriminant analysis và giả định hiệp phương sai chung

## Mục tiêu học tập

Trong chương **Phân loại xác suất** của module **AI_MACHINE_LEARNING**, Linear Discriminant Analysis (LDA) là phương pháp phân loại xác suất dựa trên một mô hình sinh: mô hình hóa phân phối đặc trưng trong từng lớp, sau đó dùng định lý Bayes để tính xác suất lớp. LDA giả định các lớp có trung bình khác nhau nhưng **dùng chung ma trận hiệp phương sai**.

Sau bài học, bạn có thể:

1. Mô tả giả định phân phối Gaussian có điều kiện theo lớp và ý nghĩa của ma trận hiệp phương sai chung.
2. Ước lượng trung bình từng lớp, prior và pooled covariance từ dữ liệu huấn luyện.
3. Dùng định lý Bayes để suy ra posterior probability và hàm phân biệt tuyến tính của LDA.
4. Giải thích vì sao giả định covariance chung dẫn tới ranh giới quyết định tuyến tính.
5. Phân biệt LDA với Quadratic Discriminant Analysis (QDA), logistic regression và Gaussian Naive Bayes.
6. Đánh giá ảnh hưởng của prior, mất cân bằng lớp, outlier, dữ liệu nhiều chiều và ma trận covariance suy biến.
7. Hiểu shrinkage LDA và mối liên hệ giữa LDA phân loại với Fisher discriminant projection.
8. Huấn luyện, đánh giá và hiệu chỉnh quy trình LDA bằng scikit-learn mà không rò rỉ dữ liệu.

**Ý tưởng cốt lõi:** LDA giả định mỗi lớp có phân phối Gaussian riêng với trung bình riêng, nhưng các lớp dùng chung cấu trúc phương sai và tương quan. Khi covariance chung, các thành phần bậc hai theo đặc trưng triệt tiêu khi so sánh lớp, tạo ra ranh giới tuyến tính.

## 1. LDA giải quyết bài toán nào?

### 1.1. Phân loại bằng xác suất

Giả sử mỗi quan sát có vector đặc trưng số:

\[
\mathbf x=(x_1,x_2,\ldots,x_p)\in\mathbb R^p
\]

và nhãn thuộc một trong $K$ lớp:

\[
Y\in\{1,2,\ldots,K\}.
\]

Mục tiêu là tính xác suất hậu nghiệm:

\[
P(Y=k\mid\mathbf x)
\]

cho từng lớp $k$, sau đó chọn lớp có xác suất phù hợp nhất với quy tắc quyết định.

Ví dụ, một hệ thống phân loại mẫu xét nghiệm thành ba nhóm hoặc một hệ thống phân loại yêu cầu hỗ trợ thành tài khoản, thanh toán và kỹ thuật có thể dùng LDA nếu biểu diễn đầu vào là đặc trưng số và giả định phân phối đủ hợp lý.

### 1.2. Mô hình sinh và mô hình phân biệt

Có hai cách nhìn phổ biến về phân loại xác suất:

- **Mô hình sinh (generative):** học phân phối đặc trưng theo lớp $P(\mathbf X\mid Y)$ và prior $P(Y)$, rồi dùng Bayes để suy ra $P(Y\mid\mathbf X)$.
- **Mô hình phân biệt (discriminative):** học trực tiếp xác suất lớp có điều kiện $P(Y\mid\mathbf X)$ hoặc một ranh giới phân loại.

LDA thuộc nhóm mô hình sinh. Logistic regression là ví dụ điển hình của mô hình phân biệt.

Mô hình sinh có thể tận dụng cấu trúc phân phối của đặc trưng. Nếu giả định sinh đúng hoặc gần đúng, LDA có thể ước lượng hiệu quả với ít tham số hơn QDA. Nếu giả định sai, mô hình có thể tạo ranh giới bị lệch.

### 1.3. Vì sao gọi là Linear Discriminant Analysis?

LDA tạo hàm phân biệt cho mỗi lớp. Khi so sánh hai lớp, các hạng bậc hai theo $\mathbf x$ triệt tiêu do covariance dùng chung, vì vậy ranh giới quyết định là tuyến tính.

Tên «linear» nói về hình dạng ranh giới phân loại trong không gian đặc trưng ban đầu. Xác suất hậu nghiệm vẫn là hàm phi tuyến của $\mathbf x$ do phép chuẩn hóa qua hàm mũ.

## 2. Giả định Gaussian có điều kiện theo lớp

### 2.1. Phân phối của từng lớp

LDA giả định:

\[
\mathbf X\mid(Y=k)
\sim\mathcal N(\boldsymbol\mu_k,\mathbf\Sigma),
\]

với mọi lớp $k=1,\ldots,K$.

Trong đó:

- $\boldsymbol\mu_k$ là vector trung bình của lớp $k$, kích thước $p\times1$.
- $\mathbf\Sigma$ là ma trận hiệp phương sai chung, kích thước $p\times p$.
- $p$ là số đặc trưng.
- $K$ là số lớp.

Mỗi lớp có thể có trung bình khác nhau:

\[
\boldsymbol\mu_1\ne\boldsymbol\mu_2\ne\cdots
\]

nhưng cùng ma trận covariance $\mathbf\Sigma$.

### 2.2. Hiệp phương sai chung có nghĩa gì?

Với hai đặc trưng $X_1$ và $X_2$, ma trận covariance có dạng:

\[
\mathbf\Sigma=
\begin{bmatrix}
\sigma_1^2 & \sigma_{12}\\
\sigma_{12} & \sigma_2^2
\end{bmatrix}.
\]

- $\sigma_1^2$ là phương sai của đặc trưng thứ nhất.
- $\sigma_2^2$ là phương sai của đặc trưng thứ hai.
- $\sigma_{12}$ là hiệp phương sai, mô tả cách hai đặc trưng biến thiên cùng nhau.

Giả định covariance chung nghĩa là các lớp có cùng phương sai của từng chiều và cùng cấu trúc tương quan giữa các chiều. **Nó không có nghĩa các đặc trưng độc lập với nhau.**

Ví dụ, trong từng lớp, chiều cao và cân nặng vẫn có thể tương quan dương. LDA chỉ giả định cấu trúc tương quan đó giống nhau giữa các lớp.

### 2.3. Minh họa bằng các đám mây điểm

Giả sử lớp A và B có hai vector trung bình khác nhau. Nếu hai lớp có cùng covariance, các đám mây điểm có cùng hình dạng, hướng và độ phân tán; chúng chỉ dịch chuyển tới vị trí trung tâm khác nhau.

~~~text
Covariance chung: hai lớp có cùng hình dạng và hướng

       A A A                         B B B
     A A A A                       B B B B
       A A                         B B
       tâm mu_A                    tâm mu_B

  Hình dạng/phương sai trong lớp A và B tương tự nhau.
~~~

Nếu một lớp có đám mây tròn còn lớp kia kéo dài theo hướng khác, giả định covariance chung có thể không phù hợp. QDA cho phép mỗi lớp có covariance riêng.

### 2.4. Các giả định quan trọng

Mô hình LDA cổ điển thường dựa trên các điều kiện:

1. **Gaussian đa biến theo lớp:** trong mỗi lớp, vector đặc trưng có phân phối chuẩn đa biến hoặc gần đủ phù hợp.
2. **Covariance chung:** mọi lớp dùng cùng ma trận $\mathbf\Sigma$.
3. **Độc lập giữa các quan sát:** các hàng huấn luyện được xem là những quan sát độc lập theo thiết kế lấy mẫu.
4. **Covariance khả nghịch:** để dùng công thức nghịch đảo trong suy diễn cổ điển, $\mathbf\Sigma$ cần xác định dương và không suy biến.
5. **Nhãn và đặc trưng được đo nhất quán:** các lớp có cùng định nghĩa biến và đơn vị đo.

LDA **không giả định các đặc trưng độc lập có điều kiện theo lớp**. Điều đó là giả định mạnh hơn thường gắn với Gaussian Naive Bayes có covariance đường chéo.

### 2.5. Giả định không phải điều kiện bắt buộc để chạy thuật toán

Thư viện vẫn có thể fit LDA khi dữ liệu không hoàn toàn Gaussian hoặc covariance giữa lớp không giống hệt nhau. Mô hình vẫn tạo ra ranh giới và xác suất dự đoán.

Điều cần phân biệt là:

- Thuật toán có thể tính được kết quả.
- Các giả định có thể hoặc không thể mô tả dữ liệu.
- Hiệu năng và độ tin cậy xác suất cần được đánh giá trên dữ liệu chưa dùng để huấn luyện.

Một mô hình chạy thành công không chứng minh giả định thống kê đúng.

## 3. Ước lượng tham số từ dữ liệu huấn luyện

### 3.1. Ước lượng prior của lớp

Prior $\pi_k=P(Y=k)$ là xác suất một quan sát thuộc lớp $k$ trước khi biết đặc trưng.

Ước lượng theo tần suất:

\[
\hat\pi_k=\frac{n_k}{n},
\]

trong đó $n_k$ là số quan sát thuộc lớp $k$ và $n$ là tổng số quan sát train.

Nếu có kiến thức nghiệp vụ đáng tin cậy về tỷ lệ lớp trong môi trường triển khai, có thể đặt prior khác với tỷ lệ mẫu train. Tuy nhiên, prior cần phản ánh đúng quần thể dự đoán và phải được xác định trước khi đánh giá test.

### 3.2. Ước lượng trung bình từng lớp

Với tập quan sát lớp $k$:

\[
\hat{\boldsymbol\mu}_k
=\frac1{n_k}\sum_{i:y_i=k}\mathbf x_i.
\]

Mỗi thành phần của vector là trung bình một đặc trưng trong lớp đó.

Ví dụ với hai đặc trưng và lớp A có ba điểm:

\[
(1,2),\quad(2,3),\quad(3,4),
\]

trung bình lớp A là:

\[
\hat{\boldsymbol\mu}_A
=\left(\frac{1+2+3}{3},\frac{2+3+4}{3}\right)
=(2,3).
\]

### 3.3. Ước lượng covariance chung (pooled covariance)

LDA tổng hợp thông tin phương sai trong từng lớp để ước lượng covariance chung:

\[
\hat{\mathbf\Sigma}_{\mathrm{pooled}}
=
\frac{1}{n-K}
\sum_{k=1}^{K}
\sum_{i:y_i=k}
(\mathbf x_i-\hat{\boldsymbol\mu}_k)
(\mathbf x_i-\hat{\boldsymbol\mu}_k)^\top.
\]

Đây là ước lượng pooled covariance không chệch trong mô hình cổ điển dưới các giả định phù hợp. Một số công thức maximum likelihood dùng mẫu số $n$ thay vì $n-K$. Khác biệt này là quy ước ước lượng, cần hiểu khi so sánh công thức và thư viện.

Điểm quan trọng: mỗi quan sát được trừ đi trung bình **của lớp nó**, sau đó các ma trận tích ngoài được cộng lại. Ta không trừ một trung bình chung cho toàn bộ dữ liệu.

### 3.4. Vì sao gộp covariance?

Nếu covariance thực sự giống nhau giữa các lớp, việc gộp thông tin trong lớp giúp tăng số quan sát dùng để ước lượng cùng một ma trận. So với việc ước lượng riêng covariance cho từng lớp như QDA, LDA cần ít tham số hơn.

Với $p$ đặc trưng, một covariance đối xứng có:

\[
\frac{p(p+1)}2
\]

tham số độc lập. LDA ước lượng một ma trận chung; QDA cần một ma trận cho mỗi lớp, tức số tham số covariance tăng theo $K$.

## 4. Từ Bayes đến hàm phân biệt tuyến tính

### 4.1. Định lý Bayes

Theo Bayes:

\[
P(Y=k\mid\mathbf x)
=
\frac{p(\mathbf x\mid Y=k)P(Y=k)}
{\sum_{j=1}^{K}p(\mathbf x\mid Y=j)P(Y=j)}.
\]

Với LDA:

- $p(\mathbf x\mid Y=k)$ là mật độ Gaussian có trung bình $\boldsymbol\mu_k$ và covariance chung $\mathbf\Sigma$.
- $P(Y=k)=\pi_k$ là prior của lớp.

Mật độ Gaussian đa biến:

\[
p(\mathbf x\mid Y=k)
=
\frac{1}{(2\pi)^{p/2}|\mathbf\Sigma|^{1/2}}
\exp\left[
-\frac12(\mathbf x-\boldsymbol\mu_k)^\top
\mathbf\Sigma^{-1}
(\mathbf x-\boldsymbol\mu_k)
\right].
\]

### 4.2. Lấy log để đơn giản hóa

Để chọn lớp có posterior lớn nhất, có thể lấy log của tử số Bayes:

\[
\delta_k(\mathbf x)
=\log p(\mathbf x\mid Y=k)+\log\pi_k.
\]

Thay mật độ Gaussian vào:

\[
\begin{aligned}
\delta_k(\mathbf x)
=&-\frac p2\log(2\pi)
-\frac12\log|\mathbf\Sigma|\\
&-\frac12(\mathbf x-\boldsymbol\mu_k)^\top
\mathbf\Sigma^{-1}
(\mathbf x-\boldsymbol\mu_k)
+\log\pi_k.
\end{aligned}
\]

Khai triển hạng bậc hai:

\[
\begin{aligned}
\delta_k(\mathbf x)
=&-\frac12\mathbf x^\top\mathbf\Sigma^{-1}\mathbf x
+\mathbf x^\top\mathbf\Sigma^{-1}\boldsymbol\mu_k\\
&-\frac12\boldsymbol\mu_k^\top
\mathbf\Sigma^{-1}\boldsymbol\mu_k
+\log\pi_k+\text{hằng số chung}.
\end{aligned}
\]

Do covariance dùng chung, hạng:

\[
-\frac12\mathbf x^\top\mathbf\Sigma^{-1}\mathbf x
\]

và các hằng số không phụ thuộc lớp đều giống nhau cho mọi $k$. Khi so sánh lớp, chúng triệt tiêu.

Hàm phân biệt còn lại:

\[
\boxed{
\delta_k(\mathbf x)
=
\mathbf x^\top\mathbf\Sigma^{-1}\boldsymbol\mu_k
-\frac12\boldsymbol\mu_k^\top\mathbf\Sigma^{-1}\boldsymbol\mu_k
+\log\pi_k
}
\]

Đây là hàm tuyến tính theo $\mathbf x$ cộng một hằng số theo lớp.

### 4.3. Quy tắc dự đoán

LDA chọn lớp có hàm phân biệt lớn nhất:

\[
\hat y=\arg\max_{k=1,\ldots,K}\delta_k(\mathbf x).
\]

Hàm phân biệt không phải xác suất. Để có posterior, chuẩn hóa các log score:

\[
P(Y=k\mid\mathbf x)
=
\frac{\exp(\delta_k(\mathbf x))}
{\sum_{j=1}^{K}\exp(\delta_j(\mathbf x))}.
\]

Đây là một dạng softmax trên các hàm phân biệt của LDA.

### 4.4. Vì sao ranh giới là tuyến tính?

Xét hai lớp $a$ và $b$. Ranh giới là nơi hai hàm phân biệt bằng nhau:

\[
\delta_a(\mathbf x)=\delta_b(\mathbf x).
\]

Thay công thức:

\[
\begin{aligned}
0=&\mathbf x^\top\mathbf\Sigma^{-1}
(\boldsymbol\mu_a-\boldsymbol\mu_b)\\
&-\frac12\left(
\boldsymbol\mu_a^\top\mathbf\Sigma^{-1}\boldsymbol\mu_a
-\boldsymbol\mu_b^\top\mathbf\Sigma^{-1}\boldsymbol\mu_b
\right)
+\log\frac{\pi_a}{\pi_b}.
\end{aligned}
\]

Biểu thức này tuyến tính theo $\mathbf x$. Vì vậy, ranh giới giữa hai lớp là siêu phẳng.

Nếu mỗi lớp có covariance riêng, các hạng $\mathbf x^\top\mathbf\Sigma_k^{-1}\mathbf x$ không còn triệt tiêu; ranh giới thường trở thành bậc hai. Đó là QDA.

## 5. Vai trò của prior và mất cân bằng lớp

### 5.1. Prior ảnh hưởng quyết định

Hàm phân biệt có thành phần:

\[
\log\pi_k.
\]

Nếu prior lớp A cao hơn lớp B, phần log prior làm tăng score tương đối của A. Khi các likelihood gần nhau, prior có thể quyết định lớp được chọn.

Điều này phù hợp với Bayes nếu prior phản ánh tỷ lệ lớp trong quần thể cần dự đoán.

### 5.2. Prior thực nghiệm và prior nghiệp vụ

Có hai cách phổ biến:

- **Empirical prior:** dùng tỷ lệ lớp trong train.
- **Specified prior:** đặt prior theo hiểu biết về môi trường triển khai hoặc yêu cầu nghiệp vụ.

Không nên đặt prior cân bằng chỉ để làm đẹp recall nếu tỷ lệ lớp thực tế không cân bằng và xác suất đầu ra được dùng như xác suất vận hành. Nếu dùng prior điều chỉnh để thay đổi chi phí quyết định, cần ghi rõ đây là lựa chọn mô hình/quy tắc và đánh giá trên phân phối triển khai.

### 5.3. Prior khác class weight như thế nào?

Prior là thành phần xác suất của mô hình sinh. Class weighting thường thay đổi mức phạt lỗi trong hàm mục tiêu của một mô hình discriminative hoặc estimator cụ thể.

Hai cách có thể ảnh hưởng quyết định theo hướng tương tự trong một số trường hợp nhưng không đồng nhất về ý nghĩa. Nếu mục tiêu là tối thiểu hóa chi phí sai khác nhau, có thể xây dựng quy tắc quyết định theo ma trận chi phí thay vì diễn giải prior như chi phí.

## 6. LDA so với QDA, logistic regression và Gaussian Naive Bayes

### 6.1. LDA và QDA

| Tiêu chí | LDA | QDA |
| --- | --- | --- |
| Phân phối theo lớp | Gaussian | Gaussian |
| Trung bình | Riêng cho từng lớp | Riêng cho từng lớp |
| Covariance | Một ma trận chung | Một ma trận riêng mỗi lớp |
| Ranh giới | Tuyến tính | Bậc hai nói chung |
| Số tham số covariance | $p(p+1)/2$ | $Kp(p+1)/2$ |
| Nhu cầu dữ liệu | Thấp hơn QDA khi K lớn | Cần đủ mẫu trong từng lớp để ước lượng covariance riêng |
| Linh hoạt | Ít hơn | Nhiều hơn |
| Nguy cơ | Bias nếu covariance thực sự khác nhau | Variance cao khi ít mẫu hoặc nhiều chiều |

Nếu covariance các lớp gần giống nhau, LDA thường có lợi nhờ ước lượng chung. Nếu covariance khác nhau đáng kể và có đủ dữ liệu, QDA có thể mô tả ranh giới tốt hơn.

### 6.2. LDA và logistic regression

Cả LDA và logistic regression có thể tạo ranh giới tuyến tính. Nhưng cách học khác nhau:

- LDA mô hình hóa $P(\mathbf X\mid Y)$ và $P(Y)$, rồi suy ra $P(Y\mid\mathbf X)$.
- Logistic regression mô hình hóa trực tiếp $P(Y\mid\mathbf X)$ bằng sigmoid/softmax.

Nếu giả định Gaussian theo lớp với covariance chung đúng, posterior của LDA có dạng logistic tuyến tính. Tuy nhiên, cách ước lượng tham số khác nhau.

LDA có thể hiệu quả về mẫu khi mô hình sinh gần đúng. Logistic regression ít phụ thuộc giả định phân phối đặc trưng hơn, nhưng vẫn cần đặc tả log-odds tuyến tính hoặc feature engineering phù hợp.

### 6.3. LDA và Gaussian Naive Bayes

Gaussian Naive Bayes thường giả định các đặc trưng độc lập có điều kiện theo lớp. Điều đó tương ứng với covariance đường chéo trong mỗi lớp:

\[
\mathbf\Sigma_k=
\operatorname{diag}(\sigma_{k1}^2,\ldots,\sigma_{kp}^2).
\]

LDA cho phép các đặc trưng tương quan, nhưng dùng chung covariance giữa các lớp.

| Tiêu chí | LDA | Gaussian Naive Bayes |
| --- | --- | --- |
| Covariance | Chung, có thể có phần tử ngoài đường chéo | Đường chéo theo từng lớp |
| Tương quan đặc trưng | Có mô hình hóa | Giả định độc lập có điều kiện |
| Số tham số | Nhiều hơn khi p lớn | Ít hơn |
| Ranh giới | Tuyến tính | Có thể bậc hai nếu phương sai từng lớp khác nhau |
| Ưu điểm | Dùng được cấu trúc tương quan | Có thể hoạt động với ít mẫu và nhiều đặc trưng |

### 6.4. Bảng tổng hợp

| Phương pháp | Mô hình hóa | Ranh giới | Giả định nổi bật |
| --- | --- | --- | --- |
| LDA | Gaussian theo lớp | Tuyến tính | Covariance chung |
| QDA | Gaussian theo lớp | Bậc hai | Covariance riêng mỗi lớp |
| Logistic regression | Posterior trực tiếp | Tuyến tính theo feature cơ bản | Log-odds tuyến tính |
| Gaussian Naive Bayes | Gaussian theo lớp | Tuyến tính hoặc bậc hai tùy phương sai | Độc lập có điều kiện |

## 7. Ước lượng covariance và vấn đề số chiều cao

### 7.1. Khi covariance gần suy biến

Để tính hàm phân biệt cổ điển, LDA cần $\mathbf\Sigma^{-1}$. Ma trận covariance có thể suy biến hoặc gần suy biến khi:

- Số đặc trưng lớn so với số quan sát.
- Có đặc trưng trùng lặp hoặc phụ thuộc tuyến tính.
- Một số cột gần như hằng.
- Dữ liệu trong lớp quá ít để ước lượng ổn định.
- Các feature có tương quan rất mạnh.

Nếu ma trận không khả nghịch, phép nghịch đảo không tồn tại. Nếu gần suy biến, nghịch đảo có thể khuếch đại nhiễu số và khiến ranh giới không ổn định.

### 7.2. So sánh số tham số với dữ liệu

Với $p$ đặc trưng, covariance chung có $p(p+1)/2$ tham số độc lập. Khi $p$ tăng, số tham số tăng theo bình phương.

Nếu số quan sát train không đủ lớn so với số chiều, covariance ước lượng có thể rất nhiễu. Đặc biệt, khi $p$ lớn hơn hoặc gần số bậc tự do trong lớp, pooled covariance có thể thiếu hạng.

### 7.3. Shrinkage covariance

Shrinkage kéo covariance ước lượng về một ma trận mục tiêu ổn định hơn:

\[
\hat{\mathbf\Sigma}_{\lambda}
=(1-\lambda)\mathbf S+\lambda\mathbf T,
\qquad 0\le\lambda\le1.
\]

Trong đó:

- $\mathbf S$ là covariance ước lượng ban đầu.
- $\mathbf T$ là ma trận mục tiêu, thường có cấu trúc đơn giản như ma trận tỷ lệ với identity.
- $\lambda$ là mức shrinkage.

Khi $\lambda$ tăng, covariance được làm trơn mạnh hơn; điều này có thể giảm variance và cải thiện điều kiện số, nhưng shrinkage quá mạnh có thể làm mất cấu trúc tương quan thật.

Một số thư viện có cách ước lượng shrinkage tự động. Cần dùng validation để kiểm tra thay vì giả định shrinkage luôn cải thiện kết quả.

### 7.4. Shrinkage trong scikit-learn

Trong scikit-learn, LinearDiscriminantAnalysis hỗ trợ shrinkage với solver phù hợp như lsqr hoặc eigen. Tùy chọn shrinkage="auto" ước lượng mức shrinkage tự động theo phương pháp Ledoit-Wolf.

Solver svd không hỗ trợ tham số shrinkage. Cần đọc đúng tài liệu phiên bản đang dùng và không kết hợp các tham số không tương thích.

## 8. Outlier, dữ liệu thiếu và scaling

### 8.1. Outlier ảnh hưởng đến mean và covariance

LDA dùng trung bình lớp và covariance pooled. Cả hai đều nhạy với các điểm cực đoan. Một quan sát sai đơn vị hoặc nhãn sai có thể làm dịch chuyển trung bình hoặc kéo giãn covariance, từ đó ảnh hưởng ranh giới.

Khi phát hiện điểm bất thường, cần kiểm tra nguồn, đơn vị, nhãn và tính hợp lệ nghiệp vụ. Không tự động xóa mọi điểm xa trung tâm vì một nhóm hiếm có thể là lớp cần nhận diện.

### 8.2. Dữ liệu thiếu

Công thức Gaussian và covariance cần vector đặc trưng có giá trị hợp lệ. Nhiều triển khai LDA không nhận NaN trực tiếp. Có thể dùng imputation:

- Median cho feature số có outlier hoặc lệch.
- Mean khi phân phối và mục tiêu phù hợp.
- Cờ missing nếu bản thân việc thiếu mang tín hiệu.
- Imputer riêng cho nhóm feature nếu cần.

Imputer phải fit trên train trong pipeline. Không tính median/mean trên toàn bộ dữ liệu trước khi chia.

### 8.3. Có cần chuẩn hóa LDA không?

Với LDA cổ điển dùng covariance đầy đủ và không regularize, phép biến đổi tuyến tính khả nghịch của đặc trưng về lý thuyết không làm thay đổi quyết định Bayes tối ưu nếu mô hình được ước lượng chính xác. Vì covariance đã mô tả thang đo và tương quan, LDA không nhạy với scale theo cách Euclidean kNN hay regularized linear model thường gặp.

Tuy nhiên, scaling vẫn có thể hữu ích về số học khi đơn vị rất khác nhau hoặc covariance gần suy biến. Với shrinkage về ma trận identity, scaling cũng ảnh hưởng kết quả vì mục tiêu shrinkage phụ thuộc thang đo. Vì vậy:

- Không cần chuẩn hóa máy móc mọi LDA cổ điển.
- Cân nhắc scaling để cải thiện điều kiện số.
- Khi dùng shrinkage, chọn quy trình scaling trong validation.
- Fit mọi phép biến đổi trên train trong pipeline.

### 8.4. Biến phân loại

LDA cổ điển giả định vector đầu vào liên tục có phân phối Gaussian đa biến. One-hot encoding biến phân loại có thể dùng trong thực hành, nhưng phân phối của các cột nhị phân không phải Gaussian; các giả định có thể không phù hợp.

Nếu có nhiều biến danh mục, cần cân nhắc cách biểu diễn và so sánh với logistic regression, cây hoặc mô hình xác suất phù hợp dữ liệu hỗn hợp. Không coi việc estimator nhận ma trận số là bằng chứng giả định Gaussian hợp lệ.

## 9. LDA như phương pháp giảm chiều: Fisher discriminant

### 9.1. Mục tiêu phân biệt giữa lớp

Ngoài phân loại, LDA còn được dùng để tìm các trục chiếu giúp các lớp tách biệt tốt. Ý tưởng là:

- Giảm độ phân tán bên trong từng lớp.
- Tăng khoảng cách giữa trung bình các lớp sau chiếu.

Định nghĩa within-class scatter:

\[
\mathbf S_W=
\sum_{k=1}^{K}\sum_{i:y_i=k}
(\mathbf x_i-\boldsymbol\mu_k)
(\mathbf x_i-\boldsymbol\mu_k)^\top.
\]

Between-class scatter:

\[
\mathbf S_B=
\sum_{k=1}^{K}n_k
(\boldsymbol\mu_k-\boldsymbol\mu)
(\boldsymbol\mu_k-\boldsymbol\mu)^\top,
\]

trong đó $\boldsymbol\mu$ là trung bình toàn bộ dữ liệu train.

### 9.2. Fisher criterion

Với một hướng chiếu $\mathbf v$, tiêu chí Fisher:

\[
J(\mathbf v)
=
\frac{\mathbf v^\top\mathbf S_B\mathbf v}
{\mathbf v^\top\mathbf S_W\mathbf v}.
\]

Ta muốn hướng có phương sai giữa lớp lớn so với phương sai trong lớp. Trong trường hợp hai lớp, hướng Fisher tối ưu tỷ lệ với:

\[
\mathbf v\propto\mathbf S_W^{-1}
(\boldsymbol\mu_1-\boldsymbol\mu_2),
\]

khi nghịch đảo tồn tại.

Trong trường hợp nhiều lớp, có thể tìm các hướng riêng tổng quát của ma trận scatter. Số hướng phân biệt hữu ích tối đa là:

\[
\min(p,K-1).
\]

Do đó, LDA không thể tạo hơn $K-1$ trục phân biệt lớp, bất kể số đặc trưng ban đầu là bao nhiêu.

### 9.3. Phân biệt hai cách dùng tên LDA

Trong thực hành, thuật ngữ LDA thường chỉ cả:

1. **LDA classifier:** mô hình xác suất Gaussian theo lớp với covariance chung để phân loại.
2. **Fisher LDA / Linear Discriminant Projection:** tìm các hướng chiếu tối đa hóa tách biệt giữa lớp.

Hai góc nhìn có quan hệ toán học và thường được triển khai trong cùng thư viện. Tuy nhiên, mục tiêu sử dụng khác nhau: một bên dự đoán posterior/class; bên kia tìm biểu diễn chiều thấp có tính phân biệt.

## 10. Ví dụ Python với scikit-learn

### 10.1. Fit LDA và đánh giá phân loại

Ví dụ dùng bộ dữ liệu Iris gồm ba lớp và bốn đặc trưng số. Dữ liệu thuận tiện để minh họa API, nhưng kết quả trên Iris không đại diện cho bài toán khác.

~~~python
from sklearn.datasets import load_iris
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.impute import SimpleImputer
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    log_loss,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline

X, y = load_iris(return_X_y=True)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.25,
    random_state=42,
    stratify=y,
)

lda_model = make_pipeline(
    SimpleImputer(strategy="median"),
    LinearDiscriminantAnalysis(store_covariance=True),
)

lda_model.fit(X_train, y_train)

prediction = lda_model.predict(X_test)
probability = lda_model.predict_proba(X_test)
lda = lda_model.named_steps["lineardiscriminantanalysis"]

print("Classes:", lda.classes_)
print("Accuracy:", accuracy_score(y_test, prediction))
print("Log loss:", log_loss(
    y_test,
    probability,
    labels=lda.classes_,
))
print(confusion_matrix(
    y_test,
    prediction,
    labels=lda.classes_,
))
print(classification_report(y_test, prediction))
~~~

Imputer nằm trong pipeline và chỉ fit trên train. LDA mặc định dùng prior theo tần suất lớp trong train. predict_proba trả posterior ước lượng của mô hình; xác suất vẫn cần kiểm tra calibration trước khi dùng cho quyết định nhạy với rủi ro.

### 10.2. Xem prior, trung bình lớp và covariance

~~~python
print("Class priors:")
print(lda.priors_)

print("Class means:")
print(lda.means_)

print("Pooled covariance:")
print(lda.covariance_)
~~~

Trong ví dụ đầu tiên, store_covariance=True được bật để lưu ma trận covariance trong thuộc tính covariance_. Nếu không cần xem ma trận này, có thể giữ mặc định để tránh lưu thêm một ma trận trong mô hình.

### 10.3. Thử shrinkage

Khi số chiều lớn hoặc covariance không ổn định, có thể thử LDA với shrinkage. Ví dụ dưới đây dùng solver lsqr, cho phép shrinkage tự động:

~~~python
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

shrinkage_lda = make_pipeline(
    SimpleImputer(strategy="median"),
    StandardScaler(),
    LinearDiscriminantAnalysis(
        solver="lsqr",
        shrinkage="auto",
    ),
)

shrinkage_lda.fit(X_train, y_train)
shrinkage_prediction = shrinkage_lda.predict(X_test)

print(
    "Shrinkage LDA accuracy:",
    accuracy_score(y_test, shrinkage_prediction),
)
print(classification_report(y_test, shrinkage_prediction))
~~~

Ở ví dụ shrinkage, StandardScaler được đặt trong pipeline. Scaling không phải yêu cầu phổ quát của LDA full-covariance không regularize, nhưng có thể ảnh hưởng kết quả khi shrinkage dùng ma trận mục tiêu phụ thuộc scale. Cần chọn pipeline và shrinkage trên validation.

### 10.4. Chọn shrinkage bằng cross-validation

~~~python
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.impute import SimpleImputer
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scale", StandardScaler()),
    ("lda", LinearDiscriminantAnalysis(solver="lsqr")),
])

parameter_grid = {
    "lda__shrinkage": [None, "auto", 0.1, 0.3, 0.6, 0.9],
}

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

search = GridSearchCV(
    pipeline,
    parameter_grid,
    scoring="f1_macro",
    cv=cv,
    n_jobs=-1,
)

search.fit(X_train, y_train)

print("Best parameters:", search.best_params_)
print("Best CV macro F1:", search.best_score_)

selected_model = search.best_estimator_
final_prediction = selected_model.predict(X_test)
print(classification_report(y_test, final_prediction))
~~~

GridSearchCV fit imputer, scaler và LDA trong từng fold train. Test chỉ được dùng sau khi chọn shrinkage. Nếu dữ liệu có nhóm hoặc thời gian, thay StratifiedKFold bằng splitter phản ánh kịch bản triển khai.

### 10.5. Fisher projection để giảm chiều

LinearDiscriminantAnalysis có thể dùng transform để chiếu dữ liệu lên các trục phân biệt lớp. Với ba lớp, số thành phần tối đa là hai.

~~~python
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline

projection_model = make_pipeline(
    SimpleImputer(strategy="median"),
    LinearDiscriminantAnalysis(n_components=2),
)

X_train_lda = projection_model.fit_transform(X_train, y_train)
X_test_lda = projection_model.transform(X_test)

print("Projected train shape:", X_train_lda.shape)
print("Projected test shape:", X_test_lda.shape)
~~~

Ở ví dụ này, LDA được fit chỉ trên train rồi dùng cùng phép chiếu cho test. Nếu dùng biểu diễn đã chiếu làm đầu vào một mô hình khác, việc chọn số thành phần và đánh giá mô hình phía sau vẫn phải được thực hiện trong cross-validation để tránh leakage.

## 11. Đánh giá giả định và chất lượng LDA

### 11.1. Kiểm tra hình dạng phân phối

Có thể kiểm tra histogram, Q-Q plot và scatter plot theo lớp để xem dữ liệu có gần Gaussian hay không. Với nhiều chiều, không thể chỉ nhìn histogram từng cột rồi kết luận phân phối đa biến Gaussian.

Các phép kiểm định chuẩn đa biến có thể nhạy với kích thước mẫu và không nên là tiêu chí duy nhất. Mục tiêu cuối cùng vẫn là hiệu năng ngoài mẫu và độ tin cậy của xác suất theo mục tiêu sử dụng.

### 11.2. Kiểm tra covariance giữa lớp

Có thể so sánh ma trận covariance ước lượng riêng từng lớp để xem khác biệt có lớn hay không. Tuy nhiên, ước lượng covariance riêng có thể nhiễu khi lớp ít mẫu.

Một số dấu hiệu cần chú ý:

- Phương sai một đặc trưng khác biệt mạnh giữa các lớp.
- Tương quan giữa hai đặc trưng đổi dấu hoặc thay đổi đáng kể theo lớp.
- Scatter plot cho thấy hướng phân tán khác nhau.
- QDA cải thiện rõ rệt trên validation so với LDA.

Không nên kết luận covariance chung sai chỉ từ một chênh lệch nhỏ trong mẫu. Cần kết hợp kiến thức miền, độ ổn định và đánh giá ngoài mẫu.

### 11.3. Confusion matrix và metric theo lớp

Đánh giá bằng:

- Accuracy tổng thể.
- Precision, recall và F1 từng lớp.
- Macro F1 hoặc balanced accuracy nếu lớp mất cân bằng.
- Confusion matrix để xem cặp lớp bị nhầm.
- Log loss và calibration nếu xác suất được sử dụng.

Nếu một lớp hiếm có recall thấp, xem lại prior, số mẫu train, chất lượng nhãn và mức chồng lấn phân phối. Không chỉ tăng prior theo cảm tính mà không đo tác động tới precision và chi phí lỗi.

### 11.4. Calibration

LDA tạo posterior dựa trên mô hình Gaussian và prior. Nếu giả định phân phối sai, xác suất có thể quá tự tin hoặc thiếu tự tin dù nhãn dự đoán vẫn đúng nhiều.

Có thể dùng reliability diagram hoặc calibration curve trên tập hiệu chỉnh độc lập. Nếu cần hiệu chỉnh, fit calibrator trên dữ liệu dành riêng hoặc trong quy trình cross-validation phù hợp; không fit calibrator trên test cuối.

## 12. Khi nào nên dùng LDA?

LDA đáng thử khi:

- Biến đầu vào chủ yếu là số liên tục.
- Phân phối theo lớp gần Gaussian.
- Covariance giữa các lớp có cấu trúc tương tự.
- Cần baseline phân loại xác suất gọn, ranh giới tuyến tính.
- Số chiều vừa phải so với số mẫu, hoặc có thể dùng shrinkage hợp lý.
- Muốn một phép chiếu Fisher để giảm chiều có giám sát.

Cân nhắc phương pháp khác khi:

- Covariance khác nhau đáng kể và có đủ dữ liệu: thử QDA.
- Quan hệ posterior tuyến tính phù hợp nhưng giả định Gaussian không hợp lý: thử logistic regression.
- Feature có quan hệ phi tuyến hoặc tương tác phức tạp: thử SVM kernel hoặc mô hình cây.
- Đặc trưng chủ yếu là văn bản thưa hoặc danh mục: logistic regression, linear SVM hoặc phương pháp phù hợp hơn có thể là baseline tự nhiên.
- Số chiều lớn hơn nhiều số mẫu: dùng shrinkage/giảm chiều hoặc mô hình khác, đánh giá cẩn thận.

## 13. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ covariance chung nghĩa là feature độc lập | Bỏ qua tương quan giữa các đặc trưng | Nhớ LDA cho phép covariance ngoài đường chéo. |
| Nhầm LDA với logistic regression | Hiểu sai cách mô hình được học | LDA mô hình hóa phân phối theo lớp; logistic học posterior trực tiếp. |
| Nghĩ LDA luôn tạo ranh giới tuyến tính bất kể covariance | Bỏ qua điều kiện quan trọng của kết quả | Ranh giới tuyến tính xuất phát từ covariance chung. |
| Ước lượng covariance riêng mỗi lớp rồi vẫn gọi là LDA | Thay đổi mô hình thành QDA | Ghi rõ covariance chung hay riêng. |
| Dùng covariance nghịch đảo khi ma trận suy biến | Lỗi số hoặc hệ số không ổn định | Kiểm tra rank, giảm chiều hoặc shrinkage. |
| Bỏ qua outlier | Mean/covariance bị kéo lệch | Kiểm tra dữ liệu, nhãn và độ nhạy. |
| Chọn prior tùy ý | Posterior không phản ánh quần thể dự đoán | Dùng prior train hoặc prior triển khai có căn cứ. |
| Fit imputer/scaler trước khi split | Leakage | Đặt preprocessing trong pipeline. |
| Dùng scaling máy móc | Shrinkage có thể bị ảnh hưởng bởi thang đo | Chọn scaling và shrinkage trên validation. |
| Tin posterior là xác suất calibrated | Quyết định rủi ro sai | Đánh giá calibration độc lập. |
| Chỉ xem accuracy | Bỏ sót lớp hiếm | Xem recall từng lớp, macro F1 và confusion matrix. |
| Dùng random split cho dữ liệu nhóm/thời gian | Đánh giá lạc quan | Dùng group/time split đúng mục tiêu. |

## 14. Bài tập tự kiểm tra

### Bài 1. Giả định covariance chung

Hai lớp có trung bình khác nhau. Trong cả hai lớp, phương sai của đặc trưng A là 4, phương sai của B là 9 và covariance giữa A, B là 2.

**Câu hỏi:** Hai lớp có thỏa giả định covariance chung trong ví dụ này không?

**Tự đối chiếu:** Có, nếu ma trận covariance của cả hai lớp đều là:

\[
\begin{bmatrix}4&2\\2&9\end{bmatrix}.
\]

Trung bình có thể khác nhau; covariance phải giống nhau.

### Bài 2. Covariance chung có nghĩa là độc lập?

Một lớp có covariance giữa hai đặc trưng bằng 0,7 và lớp còn lại cũng bằng 0,7.

**Câu hỏi:** LDA có giả định hai đặc trưng độc lập không?

**Tự đối chiếu:** Không. Covariance khác 0 cho thấy có quan hệ tuyến tính; LDA cho phép đặc trưng tương quan, miễn cấu trúc covariance chung phù hợp giữa lớp.

### Bài 3. Prior

Train có 80 mẫu A và 20 mẫu B.

**Câu hỏi:** Empirical prior của A và B là bao nhiêu?

**Tự đối chiếu:**

\[
\hat\pi_A=80/100=0{,}8,\qquad
\hat\pi_B=20/100=0{,}2.
\]

### Bài 4. Ước lượng trung bình lớp

Lớp A có ba điểm một chiều 2, 4, 6.

**Câu hỏi:** Trung bình lớp A là bao nhiêu?

**Tự đối chiếu:**

\[
\hat\mu_A=(2+4+6)/3=4.
\]

### Bài 5. Tại sao ranh giới LDA tuyến tính?

**Câu hỏi:** Thành phần nào triệt tiêu khi so sánh hai lớp trong log Gaussian density?

**Tự đối chiếu:** Vì covariance chung, hạng bậc hai theo x là $-\frac12x^\top\Sigma^{-1}x$ giống nhau ở mọi lớp; log determinant và các hằng số Gaussian cũng giống nhau. Phần còn lại tuyến tính theo x.

### Bài 6. LDA hay QDA?

Hai lớp có cùng trung bình ước lượng nhưng covariance khác nhau rõ rệt và mỗi lớp có nhiều mẫu.

**Câu hỏi:** Phương pháp nào có thể mô tả khác biệt covariance tốt hơn?

**Tự đối chiếu:** QDA vì ước lượng covariance riêng cho từng lớp và tạo ranh giới bậc hai nói chung. Cần so sánh ngoài mẫu vì QDA dùng nhiều tham số hơn.

### Bài 7. LDA hay logistic regression?

Dữ liệu có phân phối theo lớp lệch mạnh và covariance khác nhau, nhưng ranh giới posterior vẫn gần tuyến tính.

**Câu hỏi:** Logistic regression có lợi thế giả định nào?

**Tự đối chiếu:** Logistic regression mô hình hóa trực tiếp posterior, không cần giả định Gaussian theo lớp hoặc covariance chung. Vẫn cần kiểm tra log-odds tuyến tính và đánh giá validation.

### Bài 8. Covariance suy biến

Có 50 đặc trưng nhưng chỉ 30 mẫu train, một số feature còn là tổ hợp tuyến tính của các feature khác.

**Câu hỏi:** Vì sao covariance pooled có thể không khả nghịch? Nêu hai hướng xử lý.

**Tự đối chiếu:** Ma trận thiếu hạng vì số chiều lớn và có phụ thuộc tuyến tính. Có thể giảm/chọn chiều trong pipeline, hoặc dùng shrinkage để ổn định covariance; phải chọn trên validation.

### Bài 9. Scaling và shrinkage

Một nhóm chuẩn hóa feature trước LDA cổ điển và một nhóm dùng shrinkage về ma trận identity.

**Câu hỏi:** Vì sao scaling có thể ảnh hưởng rõ hơn trong trường hợp shrinkage?

**Tự đối chiếu:** Với full covariance không regularize, biến đổi tuyến tính khả nghịch về lý thuyết được covariance hấp thụ. Shrinkage về identity phụ thuộc scale nên chuẩn hóa có thể thay đổi ma trận mục tiêu tương đối với dữ liệu.

### Bài 10. Calibration

Một nhóm dự đoán posterior 0,9 cho 100 quan sát nhưng chỉ 65 quan sát đúng.

**Câu hỏi:** Có thể coi xác suất đã calibrated không?

**Tự đối chiếu:** Không. Tần suất đúng quan sát là 65%, thấp hơn mức dự đoán 90%. Cần đánh giá và nếu cần hiệu chỉnh trên tập riêng.

### Bài 11. Fisher projection

Bài toán có 5 lớp và 20 đặc trưng.

**Câu hỏi:** Số trục phân biệt tối đa theo Fisher LDA là bao nhiêu?

**Tự đối chiếu:**

\[
\min(p,K-1)=\min(20,4)=4.
\]

Tối đa bốn thành phần phân biệt lớp.

## 15. Checklist trước khi sử dụng LDA

- [ ] Xác định nhãn và số lớp; kiểm tra support từng lớp.
- [ ] Kiểm tra đặc trưng số, đơn vị, missing và outlier.
- [ ] Đánh giá mức hợp lý của giả định Gaussian theo lớp.
- [ ] So sánh covariance ước lượng giữa lớp và kiểm tra tương quan đặc trưng.
- [ ] Xác định prior thực nghiệm hay prior nghiệp vụ và ghi rõ lý do.
- [ ] Kiểm tra số chiều, rank và điều kiện số của pooled covariance.
- [ ] Thử shrinkage hoặc giảm chiều khi covariance không ổn định.
- [ ] Phân biệt LDA với QDA, logistic regression và Gaussian Naive Bayes.
- [ ] Đặt imputer và mọi biến đổi trong pipeline fit trên train.
- [ ] Chọn split theo nhóm/thời gian nếu dữ liệu có phụ thuộc.
- [ ] Đánh giá confusion matrix, recall từng lớp, macro F1 và log loss khi cần.
- [ ] Kiểm tra calibration trước khi dùng posterior trong quyết định rủi ro.
- [ ] Nếu dùng Fisher projection, fit phép chiếu chỉ trên train trong từng fold.
- [ ] Ghi lại prior, solver, shrinkage, feature schema và phiên bản mô hình.

## Ghi nhớ

LDA mô hình hóa phân phối đặc trưng theo từng lớp bằng Gaussian đa biến:

\[
\mathbf X\mid(Y=k)\sim
\mathcal N(\boldsymbol\mu_k,\mathbf\Sigma).
\]

Các lớp có trung bình và prior riêng, nhưng dùng chung covariance. Khi lấy log posterior, các hạng bậc hai giống nhau triệt tiêu, tạo hàm phân biệt tuyến tính và ranh giới siêu phẳng.

Giả định covariance chung không đồng nghĩa các feature độc lập. Nó giúp LDA dùng ít tham số covariance hơn QDA, nhưng có thể gây bias nếu cấu trúc phương sai giữa lớp khác nhau đáng kể. Khi số chiều lớn hoặc covariance không ổn định, shrinkage và giảm chiều là những lựa chọn cần đánh giá. LDA nên được so sánh với logistic regression, QDA và các baseline khác trên cùng giao thức, đồng thời kiểm tra metric theo lớp và calibration trước khi dùng posterior cho quyết định thực tế.

