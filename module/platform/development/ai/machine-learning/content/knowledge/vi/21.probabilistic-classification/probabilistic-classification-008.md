# Quadratic discriminant analysis và ranh giới phi tuyến

Trong mô-đun **AI_MACHINE_LEARNING**, các mô hình học máy cổ điển giúp chuyển dữ liệu đã chuẩn bị và biểu diễn thành dự đoán có thể kiểm tra. Với bài toán phân loại, ta cần ước lượng lớp phù hợp từ các đặc trưng quan sát được. **Quadratic Discriminant Analysis (QDA)** là một bộ phân loại xác suất theo hướng sinh (*generative*): mô hình ước lượng phân phối đặc trưng trong từng lớp, kết hợp với xác suất tiên nghiệm của lớp, rồi dùng định lý Bayes để tính xác suất hậu nghiệm.

Điểm khác biệt quan trọng của QDA là mỗi lớp có ma trận hiệp phương sai riêng. Vì hình dạng và hướng phân tán của các lớp có thể khác nhau, ranh giới quyết định giữa chúng thường là một đường cong bậc hai thay vì một siêu phẳng. Sự linh hoạt này có thể mô tả dữ liệu tốt hơn Linear Discriminant Analysis (LDA), nhưng cần ước lượng nhiều tham số hơn và dễ gặp vấn đề khi số mẫu trong mỗi lớp ít so với số đặc trưng.

Bài thuộc chương **Phân loại xác suất**, tập trung vào Quadratic discriminant analysis và ranh giới phi tuyến. Nội dung đi từ giả định Gaussian theo lớp, hàm phân biệt bậc hai, prior và posterior đến regularization, đánh giá và thực hành bằng scikit-learn. Các số liệu trong ví dụ là giả định nhằm minh họa phương pháp.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Giải thích cách QDA mô hình hóa phân phối đặc trưng có điều kiện theo lớp.
2. Viết công thức Gaussian đa biến và hàm phân biệt của QDA.
3. Giải thích vì sao covariance riêng theo lớp tạo ra ranh giới quyết định bậc hai.
4. Phân biệt QDA với LDA, Logistic Regression, Naive Bayes và SVM.
5. Hiểu vai trò của xác suất tiên nghiệm và xác suất hậu nghiệm.
6. Nhận diện rủi ro khi ước lượng covariance với ít mẫu hoặc nhiều đặc trưng.
7. Giải thích tác dụng của regularization và tham số `reg_param` trong scikit-learn.
8. Xây dựng pipeline, chọn cấu hình bằng cross-validation và đánh giá trên test độc lập.
9. Phân tích calibration, mất cân bằng lớp, ngoại lệ và giới hạn của giả định Gaussian.

## 2. Từ phân loại xác suất đến mô hình sinh

Một bộ phân loại có thể học trực tiếp ranh giới giữa các lớp, hoặc mô hình hóa cách dữ liệu được tạo ra trong từng lớp rồi suy ra lớp của mẫu mới.

### 2.1. Mô hình phân biệt và mô hình sinh

**Mô hình phân biệt** (*discriminative*) học trực tiếp quan hệ giữa đặc trưng và nhãn, chẳng hạn:

\[
P(Y=k\mid\mathbf{x})
\]

hoặc một hàm điểm để phân tách các lớp. Logistic Regression và SVM là những ví dụ thường gặp.

**Mô hình sinh** (*generative*) mô hình hóa phân phối của đặc trưng khi biết lớp:

\[
P(\mathbf{x}\mid Y=k)
\]

và xác suất tiên nghiệm:

\[
P(Y=k).
\]

Sau đó dùng định lý Bayes để suy ra xác suất hậu nghiệm:

\[
P(Y=k\mid\mathbf{x})
=
\frac{P(\mathbf{x}\mid Y=k)P(Y=k)}
{\sum_jP(\mathbf{x}\mid Y=j)P(Y=j)}.
\]

QDA thuộc nhóm mô hình sinh. Nó không chỉ học một ranh giới mà còn mô tả hình dạng phân phối đặc trưng trong mỗi lớp.

### 2.2. Vì sao mô hình hóa phân phối theo lớp hữu ích?

Giả sử dữ liệu có hai nhóm khách hàng. Nhóm thứ nhất có mức chi tiêu và số lần giao dịch biến thiên theo một hướng; nhóm thứ hai có mức biến thiên theo hướng khác. Hai nhóm có thể có tâm gần nhau nhưng độ phân tán và tương quan giữa các biến khác nhau.

Nếu chỉ dùng một đường thẳng, ta có thể bỏ qua sự khác biệt về hình dạng phân phối. QDA cho phép từng lớp có covariance riêng, nhờ đó ranh giới có thể uốn cong để phản ánh cấu trúc dữ liệu.

Đổi lại, mô hình phải ước lượng nhiều tham số hơn. Nếu dữ liệu ít, covariance ước lượng có thể không ổn định và làm ranh giới dao động.

## 3. Giả định Gaussian đa biến theo lớp

QDA giả định rằng phân phối đặc trưng trong mỗi lớp gần với một Gaussian đa biến:

\[
\mathbf{X}\mid(Y=k)
\sim\mathcal{N}(\boldsymbol{\mu}_k,\boldsymbol{\Sigma}_k),
\]

trong đó:

- \(\boldsymbol{\mu}_k\) là vector trung bình của lớp \(k\);
- \(\boldsymbol{\Sigma}_k\) là ma trận hiệp phương sai của lớp \(k\);
- \(k\) là chỉ số lớp.

Với \(p\) đặc trưng, vector trung bình có \(p\) thành phần và covariance là ma trận \(p\times p\), đối xứng.

### 3.1. Hàm mật độ Gaussian đa biến

Mật độ của một vector \(\mathbf{x}\) trong lớp \(k\) là:

\[
p(\mathbf{x}\mid Y=k)
=
\frac{1}
{(2\pi)^{p/2}|\boldsymbol{\Sigma}_k|^{1/2}}
\exp\left[
-\frac12
(\mathbf{x}-\boldsymbol{\mu}_k)^\top
\boldsymbol{\Sigma}_k^{-1}
(\mathbf{x}-\boldsymbol{\mu}_k)
\right].
\]

Các thành phần có ý nghĩa:

- \(\boldsymbol{\mu}_k\) xác định tâm phân phối;
- \(\boldsymbol{\Sigma}_k\) xác định phương sai từng biến và tương quan giữa các biến;
- \(|\boldsymbol{\Sigma}_k|\) là định thức covariance, liên quan đến thể tích phân tán;
- \(\boldsymbol{\Sigma}_k^{-1}\) dùng để đo khoảng cách Mahalanobis.

Nếu covariance có phần tử ngoài đường chéo khác 0, các đặc trưng có tương quan. Đường đồng mật độ khi đó có thể là ellipse nghiêng thay vì ellipse song song với các trục tọa độ.

### 3.2. Khoảng cách Mahalanobis

Khoảng cách bình phương Mahalanobis của \(\mathbf{x}\) tới tâm lớp \(k\) là:

\[
D_k^2(\mathbf{x})
=
(\mathbf{x}-\boldsymbol{\mu}_k)^\top
\boldsymbol{\Sigma}_k^{-1}
(\mathbf{x}-\boldsymbol{\mu}_k).
\]

Khác với khoảng cách Euclid, khoảng cách Mahalanobis xét đến scale và tương quan giữa các biến. Một độ lệch lớn theo hướng có phương sai cao có thể ít bất thường hơn cùng độ lệch theo hướng có phương sai thấp.

QDA dùng khoảng cách này cùng định thức covariance và prior để so sánh mức phù hợp của mẫu với từng lớp.

### 3.3. Giả định cần hiểu đúng

QDA không yêu cầu mọi đặc trưng độc lập với nhau. Ma trận covariance đầy đủ cho phép các đặc trưng tương quan.

Giả định chính là phân phối có điều kiện theo lớp có thể được xấp xỉ bằng Gaussian đa biến với covariance riêng. Dữ liệu thực không cần hoàn toàn tuân theo Gaussian, nhưng sai lệch quá mạnh, đuôi dày, nhiều cụm hoặc ngoại lệ có thể làm ước lượng và xác suất dự đoán kém tin cậy.

## 4. Ước lượng trung bình, covariance và prior

Với tập huấn luyện có \(n_k\) mẫu thuộc lớp \(k\), trung bình mẫu được ước lượng:

\[
\hat{\boldsymbol{\mu}}_k
=
\frac{1}{n_k}
\sum_{i:y_i=k}\mathbf{x}_i.
\]

Một ước lượng covariance theo hợp lý cực đại Gaussian là:

\[
\hat{\boldsymbol{\Sigma}}_k
=
\frac{1}{n_k}
\sum_{i:y_i=k}
(\mathbf{x}_i-\hat{\boldsymbol{\mu}}_k)
(\mathbf{x}_i-\hat{\boldsymbol{\mu}}_k)^\top.
\]

Một số thư viện hoặc tài liệu có thể dùng mẫu số \(n_k-1\) cho ước lượng covariance không chệch. Khác biệt quy ước này cần được tính đến khi so sánh kết quả hoặc tái triển khai thủ công.

### 4.1. Xác suất tiên nghiệm của lớp

Prior là xác suất một mẫu thuộc lớp \(k\) trước khi quan sát đặc trưng:

\[
\pi_k=P(Y=k).
\]

Có thể ước lượng từ tỷ lệ lớp trong train:

\[
\hat{\pi}_k=\frac{n_k}{n}.
\]

Hoặc cung cấp prior theo hiểu biết về quần thể triển khai nếu tỷ lệ lấy mẫu train không đại diện cho tỷ lệ thực tế.

Ví dụ, nếu dữ liệu huấn luyện được lấy cân bằng để thuận tiện gán nhãn, tỷ lệ 50/50 trong train có thể không phản ánh tỷ lệ 2/98 trong vận hành. Dùng prior không phù hợp có thể làm xác suất hậu nghiệm và quyết định phân loại lệch đi.

### 4.2. Covariance riêng cho từng lớp

QDA ước lượng \(\boldsymbol{\Sigma}_k\) độc lập cho từng lớp. Điều này cho phép:

- Mỗi lớp có mức phân tán khác nhau;
- Mỗi lớp có cấu trúc tương quan riêng;
- Hướng phân tán của từng lớp khác nhau;
- Ranh giới quyết định phản ánh sự khác nhau về hình dạng phân phối.

Đây là nguồn gốc của độ linh hoạt của QDA, đồng thời cũng là nguyên nhân số tham số tăng nhanh theo số đặc trưng.

## 5. Hàm phân biệt bậc hai của QDA

Theo định lý Bayes, dự đoán lớp có posterior lớn nhất:

\[
\hat y
=
\arg\max_k P(Y=k\mid\mathbf{x}).
\]

Vì mẫu số trong định lý Bayes giống nhau với mọi lớp, ta có thể so sánh log của tử số:

\[
\delta_k(\mathbf{x})
=
\log p(\mathbf{x}\mid Y=k)+\log\pi_k.
\]

Thay mật độ Gaussian vào và bỏ hằng số chung \(-\frac p2\log(2\pi)\), ta được hàm phân biệt:

\[
\delta_k(\mathbf{x})
=
-\frac12\log|\boldsymbol{\Sigma}_k|
-\frac12(\mathbf{x}-\boldsymbol{\mu}_k)^\top
\boldsymbol{\Sigma}_k^{-1}
(\mathbf{x}-\boldsymbol{\mu}_k)
+\log\pi_k.
\]

QDA chọn lớp có \(\delta_k(\mathbf{x})\) lớn nhất.

### 5.1. Tách các thành phần trong hàm phân biệt

Hàm điểm gồm ba phần chính:

1. **Khoảng cách Mahalanobis:** mẫu gần tâm lớp hơn theo hình dạng covariance thường có điểm tốt hơn.
2. **Định thức covariance:** điều chỉnh theo thể tích phân tán của phân phối.
3. **Log prior:** lớp có xác suất tiên nghiệm cao hơn được ưu tiên khi các bằng chứng từ likelihood tương đương.

Không thể chỉ so sánh khoảng cách tới trung bình mà bỏ qua định thức covariance và prior. Một lớp có covariance lớn có thể bao phủ vùng rộng hơn, nhưng mật độ đỉnh cũng thấp hơn do chuẩn hóa mật độ.

### 5.2. Ranh giới quyết định là bậc hai

Ranh giới giữa hai lớp \(a\) và \(b\) là tập điểm thỏa:

\[
\delta_a(\mathbf{x})=\delta_b(\mathbf{x}).
\]

Khai triển biểu thức sẽ xuất hiện các thành phần:

\[
\mathbf{x}^\top A\mathbf{x}
+\mathbf{q}^\top\mathbf{x}
+c=0,
\]

trong đó \(A\), \(\mathbf{q}\) và \(c\) phụ thuộc vào trung bình, covariance và prior của hai lớp.

Đây là phương trình bậc hai theo đặc trưng. Trong hai chiều, ranh giới có thể là ellipse, hyperbola, parabol hoặc một trường hợp suy biến; hình dạng cụ thể phụ thuộc các ma trận và hằng số. Không phải QDA nào cũng tạo một đường cong kín.

### 5.3. Tại sao covariance khác nhau tạo ra độ cong?

Trong hàm phân biệt, thành phần bậc hai là:

\[
-\frac12\mathbf{x}^\top
\boldsymbol{\Sigma}_k^{-1}\mathbf{x}.
\]

Khi so sánh hai lớp, nếu covariance khác nhau thì hai ma trận nghịch đảo khác nhau. Thành phần bậc hai không triệt tiêu, nên ranh giới còn phụ thuộc vào tích bậc hai của các đặc trưng.

Đây là cơ chế tạo ra ranh giới phi tuyến của QDA, dù từng phân phối lớp vẫn là Gaussian.

## 6. Liên hệ với LDA: khi nào ranh giới trở thành tuyến tính?

Linear Discriminant Analysis (LDA) dùng cùng giả định Gaussian có điều kiện theo lớp, nhưng giả định mọi lớp có chung ma trận covariance:

\[
\boldsymbol{\Sigma}_1
=\boldsymbol{\Sigma}_2
=\cdots
=\boldsymbol{\Sigma}_K
=\boldsymbol{\Sigma}.
\]

Khi thay covariance chung vào hàm phân biệt, thành phần bậc hai:

\[
-\frac12\mathbf{x}^\top
\boldsymbol{\Sigma}^{-1}\mathbf{x}
\]

giống nhau ở mọi lớp và bị triệt tiêu khi so sánh. Phần còn lại là hàm tuyến tính theo \(\mathbf{x}\). Do đó, ranh giới của LDA là tuyến tính.

### 6.1. So sánh QDA và LDA

| Tiêu chí | LDA | QDA |
|---|---|---|
| Giả định Gaussian theo lớp | Có | Có |
| Covariance | Chung giữa các lớp | Riêng cho từng lớp |
| Ranh giới | Tuyến tính | Bậc hai |
| Số tham số covariance | Một ma trận chung | Một ma trận cho mỗi lớp |
| Nhu cầu dữ liệu | Thường thấp hơn | Thường cao hơn |
| Độ linh hoạt | Thấp hơn | Cao hơn |
| Rủi ro | Underfit khi covariance khác biệt rõ | Overfit/ước lượng covariance không ổn định khi ít mẫu |

Nếu covariance thực tế gần giống nhau, LDA có thể tổng quát tốt hơn do cần ước lượng ít tham số. Nếu hình dạng phân phối khác nhau đáng kể và có đủ dữ liệu, QDA có thể nắm bắt ranh giới tốt hơn.

### 6.2. QDA không phải LDA cộng thêm một đường cong tùy ý

QDA có cấu trúc xác suất rõ ràng: Gaussian theo lớp với covariance riêng. Ranh giới bậc hai phát sinh từ giả định đó. Điều này khác với việc thêm một đa thức tùy ý vào Logistic Regression hoặc dùng mô hình cây.

Lựa chọn QDA nên dựa trên việc giả định phân phối có ý nghĩa và được dữ liệu hỗ trợ hay không.

## 7. Số lượng tham số và vấn đề covariance

Với \(p\) đặc trưng, một ma trận covariance đối xứng có:

\[
\frac{p(p+1)}{2}
\]

phần tử độc lập.

Mỗi lớp cần ước lượng:

- \(p\) tham số trung bình;
- \(\frac{p(p+1)}{2}\) tham số covariance.

Với \(K\) lớp, tổng số tham số của QDA tăng xấp xỉ theo:

\[
K\left(p+\frac{p(p+1)}{2}\right)+(K-1),
\]

nếu tính thêm \(K-1\) tham số prior độc lập. Số lượng này tăng theo bình phương số đặc trưng.

### 7.1. Vì sao ít mẫu gây vấn đề?

Covariance mẫu được tính từ các vector sai lệch quanh trung bình. Với \(n_k\) mẫu trong lớp \(k\), hạng của covariance mẫu tối đa là \(n_k-1\). Nếu \(n_k\le p\), ma trận covariance thường không có hạng đầy đủ và không khả nghịch.

Ngay cả khi \(n_k>p\), nếu \(n_k\) chỉ nhỉnh hơn \(p\), ước lượng có thể rất nhiễu, trị riêng nhỏ và điều kiện số kém. Khi đó, nghịch đảo covariance làm khuếch đại sai số ước lượng.

### 7.2. Dấu hiệu covariance không ổn định

- Cảnh báo covariance không có hạng đầy đủ;
- Giá trị riêng rất nhỏ hoặc không dương do sai số số học;
- Condition number lớn;
- Kết quả thay đổi mạnh khi đổi seed hoặc bỏ một số mẫu;
- Xác suất dự đoán cực đoan trên vùng dữ liệu ít quan sát;
- Chênh lệch train-validation lớn.

### 7.3. Số mẫu theo lớp quan trọng hơn tổng số mẫu

Nếu có 10.000 mẫu nhưng một lớp chỉ có 30 mẫu và 50 đặc trưng, QDA vẫn gặp khó khăn ở lớp ít mẫu. Cần xem \(n_k\) của từng lớp so với số chiều \(p\), không chỉ xem tổng kích thước dữ liệu.

Có thể giảm số chiều bằng chọn đặc trưng hoặc PCA, nhưng các bước này phải được fit bên trong từng fold của quy trình đánh giá.

## 8. Regularization cho QDA

Regularization giúp covariance ước lượng ổn định hơn bằng cách co covariance về một ma trận mục tiêu. Một cách khái quát:

\[
\hat{\boldsymbol{\Sigma}}_{k,\lambda}
=(1-\lambda)\hat{\boldsymbol{\Sigma}}_k
+\lambda T,
\]

trong đó \(T\) là ma trận mục tiêu và \(\lambda\) điều khiển mức co.

Một lựa chọn đơn giản là \(T=I\), ma trận đơn vị. Khi đó, covariance được làm ổn định hơn và các trị riêng nhỏ được nâng lên theo cách co về identity.

### 8.1. Tham số reg_param trong scikit-learn

Trong `sklearn.discriminant_analysis.QuadraticDiscriminantAnalysis`, tham số `reg_param` điều chỉnh covariance theo dạng co về ma trận đơn vị:

\[
\boldsymbol{\Sigma}_{k,\mathrm{reg}}
=(1-r)\boldsymbol{\Sigma}_k+rI,
\]

với \(r=\texttt{reg\_param}\) trong khoảng từ 0 đến 1.

- \(r=0\): không regularize theo cơ chế này;
- \(r\) nhỏ: điều chỉnh nhẹ covariance;
- \(r\) lớn: covariance bị co mạnh hơn về identity;
- \(r=1\): covariance theo công thức điều chỉnh trở thành identity.

Đây là regularization đơn giản. Nó không giống mọi phương pháp shrinkage covariance hiện đại và không tự động bảo đảm lựa chọn tối ưu. Cần chọn \(r\) bằng validation/CV.

### 8.2. Tại sao scaling ảnh hưởng tới regularization?

Nếu không regularize, QDA với covariance được ước lượng đầy đủ có tính bất biến đối với một phép biến đổi tuyến tính khả nghịch của đặc trưng (trong điều kiện tính toán lý tưởng). Đổi đơn vị đo không làm thay đổi quyết định sau khi các tham số được biến đổi tương ứng.

Tuy nhiên, khi co covariance về identity, ma trận mục tiêu phụ thuộc thang đo. Vì vậy, `reg_param` có thể cho kết quả khác đáng kể khi một biến đo bằng đơn vị lớn và biến khác đo bằng đơn vị nhỏ.

Nếu dùng regularization, nên cân nhắc chuẩn hóa biến số trong pipeline và chọn scaler cùng `reg_param` bằng validation. Với dữ liệu hỗn hợp, cần xem xét cách mã hóa để tránh tạo ra cấu trúc covariance thiếu ý nghĩa.

### 8.3. Regularization không thay thế dữ liệu

Nếu lớp quá ít mẫu hoặc đặc trưng không phù hợp, tăng regularization có thể giúp tính toán ổn định nhưng không tạo ra thông tin mới. Có thể cần:

- Thu thập thêm mẫu cho lớp hiếm;
- Giảm số chiều;
- Loại đặc trưng dư thừa hoặc không ổn định;
- Dùng LDA nếu covariance chung là giả định hợp lý;
- So sánh Logistic Regression, Naive Bayes hoặc mô hình khác.

## 9. Xác suất hậu nghiệm và vai trò prior

Sau khi tính hàm phân biệt \(\delta_k(\mathbf{x})\), posterior có thể viết dưới dạng chuẩn hóa:

\[
P(Y=k\mid\mathbf{x})
=
\frac{\exp(\delta_k(\mathbf{x}))}
{\sum_{j=1}^{K}\exp(\delta_j(\mathbf{x}))}.
\]

Công thức này cho thấy QDA không chỉ trả về lớp dự đoán mà còn có thể trả xác suất hậu nghiệm theo mô hình.

### 9.1. Prior ảnh hưởng đến ranh giới

Vì hàm phân biệt có thành phần \(\log\pi_k\), thay đổi prior có thể làm ranh giới dịch chuyển dù các phân phối Gaussian theo lớp không đổi.

Nếu lớp A phổ biến hơn lớp B, prior của A cao hơn có thể khiến mô hình nghiêng về A trong vùng mà likelihood hai lớp gần nhau.

### 9.2. Prior không thay thế chi phí sai lầm

Prior biểu diễn tỷ lệ lớp trước khi quan sát đặc trưng. Nó không trực tiếp mã hóa chi phí false positive và false negative.

Nếu chi phí sai lầm khác nhau, có thể cần quy tắc quyết định dựa trên expected cost:

\[
\hat a
=
\arg\min_a
\sum_k C(a,k)P(Y=k\mid\mathbf{x}),
\]

trong đó \(C(a,k)\) là chi phí chọn hành động \(a\) khi lớp thật là \(k\).

Do đó, không nên tùy tiện tăng prior của lớp quan trọng để thay thế toàn bộ phân tích chi phí. Cần tách việc ước lượng posterior khỏi quyết định hành động.

### 9.3. Posterior có thể không được calibration tốt

QDA đưa ra xác suất dựa trên giả định Gaussian và ước lượng covariance. Nếu giả định sai, prior lệch hoặc covariance không ổn định, xác suất có thể quá tự tin hoặc thiếu tự tin.

Nên đánh giá bằng log loss, Brier score và reliability diagram. Nếu cần, hiệu chỉnh xác suất bằng một quy trình calibration độc lập và tránh dùng test cuối để fit bộ hiệu chỉnh.

## 10. Tiền xử lý và thiết kế đặc trưng

QDA làm việc với vector số và covariance đầy đủ. Chất lượng đặc trưng có ảnh hưởng lớn tới ước lượng phân phối.

### 10.1. Missing values

QDA trong scikit-learn không tự xử lý missing values. Có thể dùng imputation bên trong Pipeline:

- Numeric: median hoặc một chiến lược phù hợp;
- Missing indicator: thêm cờ thiếu nếu bản thân việc thiếu mang thông tin;
- Fit imputer trên train/fold;
- Áp dụng cùng phép biến đổi cho validation/test và dữ liệu mới.

Không tính trung bình imputation trên toàn bộ dữ liệu trước khi chia.

### 10.2. Biến danh mục

One-hot encoding biến danh mục thành nhiều cột nhị phân. QDA có thể tính covariance trên các cột này, nhưng phân phối Gaussian liên tục và covariance đầy đủ không phải mô hình tự nhiên cho dữ liệu danh mục. One-hot còn tạo quan hệ phụ thuộc tuyến tính giữa các cột của cùng một trường, có thể làm covariance suy biến.

Nếu dữ liệu có nhiều biến danh mục, hãy cân nhắc mô hình khác hoặc thiết kế biểu diễn phù hợp. Không nên dùng QDA chỉ vì pipeline có thể chuyển mọi thứ thành số.

### 10.3. Chuẩn hóa và biến đổi

Scaling có thể cải thiện điều kiện số. Các biến lệch mạnh có thể được log-transform hoặc biến đổi phù hợp nếu có lý do nghiệp vụ và dữ liệu dương. Tuy nhiên, biến đổi làm thay đổi giả định Gaussian; cần đánh giá phân phối sau biến đổi và hiệu quả ngoài mẫu.

### 10.4. Ngoại lệ

Mean và covariance nhạy với outlier. Một vài quan sát cực đoan có thể kéo trung bình và làm covariance phình ra theo một hướng. Cần kiểm tra nguồn, đơn vị, lỗi nhập liệu và tính hợp lệ của điểm cực trị.

Không tự động loại bỏ ngoại lệ chỉ vì QDA hoạt động kém. Nếu ngoại lệ là trường hợp hợp lệ trong vận hành, mô hình phải được đánh giá trên các trường hợp đó.

## 11. Đánh giá QDA và chọn cấu hình

QDA có thể phân loại nhiều lớp trực tiếp. Cách đánh giá cần phản ánh mục tiêu và cấu trúc dữ liệu.

### 11.1. Metric phân loại

- Accuracy: phù hợp khi các lớp và chi phí sai lầm tương đối cân bằng;
- Balanced accuracy: hữu ích khi tỷ lệ lớp khác nhau;
- Macro F1: coi trọng hiệu quả trên từng lớp;
- Precision/recall theo lớp: cho biết kiểu lỗi cụ thể;
- Confusion matrix: thể hiện lớp nào thường bị nhầm với lớp nào.

Với lớp hiếm, không nên chỉ dựa vào accuracy. Hãy chọn metric theo chi phí nghiệp vụ.

### 11.2. Metric xác suất

QDA tạo posterior nên có thể đánh giá:

**Log loss:**

\[
-\frac1n\sum_{i=1}^{n}\log P(Y=y_i\mid\mathbf{x}_i).
\]

Log loss phạt mạnh các dự đoán xác suất cao nhưng sai.

**Brier score** cho phân loại nhị phân:

\[
\frac1n\sum_{i=1}^{n}(p_i-y_i)^2.
\]

Brier score đo sai số bình phương của xác suất. Với nhiều lớp có thể dùng dạng tổng bình phương theo vector one-hot và xác suất.

Cần phân biệt chất lượng phân loại sau threshold với chất lượng xác suất. Một mô hình có accuracy tốt chưa chắc có xác suất được calibration tốt.

### 11.3. Chia dữ liệu và cross-validation

- Dùng stratified split để giữ tỷ lệ lớp nếu các mẫu độc lập;
- Dùng group-aware split nếu nhiều dòng thuộc cùng khách hàng, thiết bị hoặc bệnh nhân;
- Dùng time-aware split nếu dự đoán tương lai;
- Giữ test độc lập để đánh giá cuối;
- Đặt imputer, scaler, giảm chiều và QDA trong pipeline để tránh leakage.

Nếu chọn `reg_param`, số chiều hoặc prior bằng CV, tất cả lựa chọn phải thực hiện trên phần train. Không thử nhiều cấu hình rồi chọn theo test.

### 11.4. Kiểm tra độ ổn định

Chạy nhiều fold hoặc seed để xem:

- Mean và độ lệch metric;
- Sự thay đổi của confusion matrix;
- Sự thay đổi xác suất hậu nghiệm;
- Covariance ước lượng và condition number;
- Metric theo từng lớp hoặc miền.

Nếu kết quả thay đổi mạnh giữa các fold, có thể mô hình đang dựa vào ước lượng covariance không ổn định hoặc dữ liệu chưa đủ.

## 12. Ví dụ Python: huấn luyện QDA và chọn reg_param

Ví dụ sau tạo hai lớp Gaussian giả định với covariance khác nhau. Mục tiêu là minh họa vì sao QDA có thể học ranh giới cong và cách chọn mức regularization bằng cross-validation.

```python
import numpy as np

from sklearn.model_selection import train_test_split, GridSearchCV, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.discriminant_analysis import QuadraticDiscriminantAnalysis
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    balanced_accuracy_score,
    roc_auc_score,
    log_loss,
)

rng = np.random.default_rng(42)

n0, n1 = 900, 600
mean0 = np.array([-1.0, 0.0])
mean1 = np.array([1.0, 0.5])

cov0 = np.array([
    [1.8, 0.85],
    [0.85, 1.0],
])
cov1 = np.array([
    [0.8, -0.35],
    [-0.35, 1.5],
])

X0 = rng.multivariate_normal(mean0, cov0, size=n0)
X1 = rng.multivariate_normal(mean1, cov1, size=n1)

X = np.vstack([X0, X1])
y = np.concatenate([
    np.zeros(n0, dtype=int),
    np.ones(n1, dtype=int),
])

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.25,
    stratify=y,
    random_state=7,
)

pipeline = Pipeline([
    ("scale", StandardScaler()),
    ("qda", QuadraticDiscriminantAnalysis(store_covariance=True)),
])

parameter_grid = {
    "qda__reg_param": [0.0, 0.01, 0.05, 0.1, 0.25, 0.5, 0.75],
}

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=11,
)

search = GridSearchCV(
    estimator=pipeline,
    param_grid=parameter_grid,
    scoring="roc_auc",
    cv=cv,
    n_jobs=-1,
    refit=True,
)

search.fit(X_train, y_train)

best_model = search.best_estimator_
prediction = best_model.predict(X_test)
probability = best_model.predict_proba(X_test)

print("Best parameters:", search.best_params_)
print("Best CV ROC-AUC:", search.best_score_)
print("Test ROC-AUC:", roc_auc_score(y_test, probability[:, 1]))
print("Test balanced accuracy:", balanced_accuracy_score(y_test, prediction))
print("Test log loss:", log_loss(y_test, probability))
print(confusion_matrix(y_test, prediction))
print(classification_report(y_test, prediction))
```

Giải thích:

- Hai lớp được tạo từ Gaussian với trung bình và covariance khác nhau;
- StandardScaler được fit bên trong pipeline, chỉ dùng thống kê của train/fold;
- `reg_param` được thử trên validation qua StratifiedKFold;
- ROC-AUC đánh giá khả năng xếp hạng lớp dương; log loss đánh giá chất lượng xác suất;
- Test chỉ được dùng sau khi đã chọn cấu hình.

Dữ liệu mô phỏng là các mẫu độc lập, nên split ngẫu nhiên có phân tầng phù hợp để minh họa. Với dữ liệu theo khách hàng, thời gian hoặc nhóm, cần thay bằng cách chia tương ứng.

### 12.1. Kiểm tra covariance đã học

Có thể truy cập estimator QDA bên trong pipeline:

```python
fitted_qda = best_model.named_steps["qda"]

print("Classes:", fitted_qda.classes_)
print("Class priors:", fitted_qda.priors_)
print("Number of features:", fitted_qda.n_features_in_)

if fitted_qda.store_covariance:
    for class_label, covariance in zip(
        fitted_qda.classes_,
        fitted_qda.covariance_,
    ):
        print("Class:", class_label)
        print(covariance)
```

Trong ví dụ GridSearchCV phía trên, `store_covariance=True` được bật để lưu các ma trận covariance ước lượng theo lớp. Việc kiểm tra covariance giúp phát hiện scale khác biệt, tương quan mạnh hoặc ước lượng không ổn định.

### 12.2. Minh họa vùng quyết định

Với hai đặc trưng, có thể tạo lưới điểm trên mặt phẳng rồi dự đoán lớp để quan sát ranh giới:

```python
import matplotlib.pyplot as plt

x_min, x_max = X[:, 0].min() - 1, X[:, 0].max() + 1
y_min, y_max = X[:, 1].min() - 1, X[:, 1].max() + 1

xx, yy = np.meshgrid(
    np.linspace(x_min, x_max, 250),
    np.linspace(y_min, y_max, 250),
)

grid = np.c_[xx.ravel(), yy.ravel()]
region = best_model.predict(grid).reshape(xx.shape)

plt.figure()
plt.contourf(xx, yy, region, alpha=0.25)
plt.scatter(X_train[:, 0], X_train[:, 1], c=y_train, s=12)
plt.xlabel("Feature 1")
plt.ylabel("Feature 2")
plt.title("QDA decision regions")
plt.show()
```

Biểu đồ giúp quan sát hình dạng vùng quyết định trong ví dụ hai chiều. Với nhiều chiều, không thể trực tiếp vẽ toàn bộ ranh giới; cần dùng lát cắt, projection hoặc công cụ giải thích phù hợp.

## 13. Chẩn đoán mô hình QDA

### 13.1. Kiểm tra phân phối theo lớp

Có thể xem histogram, scatter plot, pair plot hoặc Q-Q plot theo từng lớp. Mục tiêu là tìm:

- Phân phối lệch mạnh;
- Đuôi dày;
- Nhiều cụm trong cùng một lớp;
- Ngoại lệ;
- Tương quan và hình dạng phân tán khác nhau.

Các biểu đồ hai chiều chỉ cho thấy lát cắt của phân phối nhiều chiều. Không thể kết luận Gaussian đa biến chỉ từ từng histogram riêng lẻ.

### 13.2. Kiểm tra covariance

Xem trị riêng, condition number và độ ổn định giữa các fold. Trị riêng rất nhỏ có thể khiến nghịch đảo covariance nhạy với nhiễu.

Nếu covariance gần suy biến, hãy thử giảm chiều, bỏ đặc trưng dư thừa, regularization hoặc LDA. Không nên chỉ tăng `reg_param` đến mức cao mà không kiểm tra hiệu quả dự đoán.

### 13.3. Phân tích posterior

Với mỗi mẫu, xem xác suất lớn nhất, khoảng cách giữa hai posterior cao nhất và độ tin cậy của các trường hợp sai.

Nếu mô hình đưa ra xác suất 0,999 cho nhiều dự đoán sai, giả định Gaussian hoặc ước lượng covariance có thể quá tự tin. Cần xem log loss, Brier score và calibration.

### 13.4. Phân tích theo nhóm

Đánh giá riêng theo lớp, chi nhánh, nguồn dữ liệu, thời kỳ hoặc miền triển khai. Covariance của một lớp có thể khác nhau giữa các nhóm con; một Gaussian duy nhất cho cả lớp có thể không mô tả được cấu trúc đa cụm.

## 14. So sánh QDA với các mô hình xác suất và phân loại khác

| Mô hình | Cách tiếp cận | Ranh giới | Điểm mạnh | Giới hạn |
|---|---|---|---|---|
| QDA | Gaussian theo lớp, covariance riêng | Bậc hai | Linh hoạt khi hình dạng lớp khác nhau | Nhiều tham số covariance |
| LDA | Gaussian theo lớp, covariance chung | Tuyến tính | Ít tham số hơn, ổn định hơn khi dữ liệu ít | Có thể underfit nếu covariance khác nhau |
| Logistic Regression | Học trực tiếp posterior/log-odds | Tuyến tính theo đặc trưng | Xác suất trực tiếp, regularization rõ | Cần feature engineering để tạo phi tuyến |
| Gaussian Naive Bayes | Gaussian riêng theo lớp nhưng giả định độc lập có điều kiện | Thường tuyến tính hoặc dạng đơn giản theo log variance | Ước lượng ít tham số | Bỏ qua tương quan giữa đặc trưng |
| Linear SVM | Tối ưu margin | Tuyến tính | Hiệu quả với dữ liệu nhiều chiều | Không trực tiếp tạo xác suất |
| Kernel SVM | Tối ưu margin trong không gian kernel | Phi tuyến | Ranh giới linh hoạt | Tốn tài nguyên và cần tune kernel |

QDA phù hợp khi cấu trúc Gaussian theo lớp là xấp xỉ hợp lý, covariance khác nhau có ý nghĩa và có đủ dữ liệu để ước lượng. Nếu số chiều cao hoặc số mẫu ít, LDA hoặc Logistic Regression regularized có thể ổn định hơn.

## 15. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Cho rằng QDA không cần giả định phân phối | Bỏ qua sai lệch Gaussian và covariance | Kiểm tra phân phối theo lớp và phân tích lỗi |
| Nhầm QDA với LDA | Hiểu sai số tham số và hình dạng ranh giới | So sánh covariance riêng với covariance chung |
| Dùng QDA khi số mẫu mỗi lớp quá ít | Covariance suy biến hoặc nhiễu | Giảm chiều, regularization hoặc dùng mô hình ít tham số |
| Chỉ nhìn khoảng cách tới mean | Bỏ qua định thức covariance và prior | Dùng đầy đủ hàm phân biệt |
| Bỏ qua prior | Posterior và ranh giới có thể lệch với tỷ lệ lớp | Chọn prior phản ánh quần thể triển khai |
| Dùng one-hot nhiều chiều không kiểm tra | Covariance có thể suy biến | Xem lại biểu diễn hoặc chọn mô hình khác |
| Fit scaler/imputer trước khi chia | Leakage | Đặt preprocessing trong Pipeline |
| Chọn reg_param theo test | Test mất tính độc lập | Chọn bằng CV trên train |
| Chỉ báo cáo accuracy | Không thấy chất lượng xác suất và lỗi lớp hiếm | Báo cáo macro F1, log loss, Brier và metric theo lớp |
| Xem posterior là xác suất chắc chắn | Có thể quá tự tin khi giả định sai | Kiểm tra calibration và độ bất định |

## 16. Quy trình thực hành từ dữ liệu đến đánh giá

Một quy trình áp dụng QDA có thể gồm:

### Bước 1 – Xác định mục tiêu và quần thể

Ghi rõ lớp, đơn vị dự đoán, thời điểm dự đoán, prior dự kiến và chi phí sai lầm. Xác định có cần xác suất hậu nghiệm hay chỉ cần nhãn.

### Bước 2 – Kiểm tra số mẫu theo lớp

Tính \(n_k\) cho từng lớp và so với số chiều \(p\). Nếu một lớp có ít mẫu, covariance đầy đủ có thể không ổn định.

### Bước 3 – Kiểm tra đặc trưng

Xem kiểu dữ liệu, missing, outlier, scale, tương quan và các biến có quan hệ tuyến tính phụ thuộc. Đánh giá xem giả định Gaussian theo lớp có hợp lý ở mức xấp xỉ không.

### Bước 4 – Thiết kế pipeline

Đặt imputer, scaler, feature selection/PCA nếu cần và QDA trong pipeline. Mọi phép biến đổi được fit chỉ trên train/fold.

### Bước 5 – Chọn regularization

Thử các giá trị `reg_param` bằng stratified hoặc group/time-aware cross-validation. Nếu prior là siêu tham số, lựa chọn trong cùng quy trình đánh giá.

### Bước 6 – So sánh baseline

So sánh QDA với LDA, Logistic Regression và mô hình phù hợp khác trên cùng split, metric và điều kiện preprocessing.

### Bước 7 – Đánh giá cuối

Khóa pipeline và cấu hình, sau đó đánh giá test độc lập. Báo cáo metric phân loại, metric xác suất và kết quả theo nhóm.

### Bước 8 – Theo dõi sau triển khai

Theo dõi tỷ lệ lớp, missing, drift đặc trưng, posterior, calibration, metric khi nhãn về và độ ổn định covariance qua các lần retrain.

## 17. Bài tập tự luyện

### Bài 1 – Phân biệt QDA và LDA

Một bài toán có ba lớp. Biểu đồ theo cặp đặc trưng cho thấy mỗi lớp có hướng phân tán khác nhau; một lớp kéo dài theo trục thứ nhất, lớp khác kéo dài theo trục thứ hai.

1. Giả định covariance nào của QDA cho phép mô hình hóa tình huống này?
2. Vì sao LDA có thể không mô tả tốt cấu trúc trên?
3. Khi nào LDA vẫn có thể được ưu tiên dù covariance khác nhau?
4. Đề xuất một cách so sánh hai mô hình bằng validation.

### Bài 2 – Tính hàm phân biệt

Hai lớp có cùng prior và covariance đơn vị:

\[
\boldsymbol{\Sigma}_1=\boldsymbol{\Sigma}_2=I,
\]

với trung bình:

\[
\boldsymbol{\mu}_1=[0,0]^\top,\qquad
\boldsymbol{\mu}_2=[2,0]^\top.
\]

1. Viết hàm phân biệt \(\delta_1(\mathbf{x})\) và \(\delta_2(\mathbf{x})\), bỏ hằng số chung.
2. Giải phương trình \(\delta_1(\mathbf{x})=\delta_2(\mathbf{x})\).
3. Ranh giới là tuyến tính hay bậc hai?
4. Điều này cho thấy mối liên hệ nào giữa QDA và LDA?

### Bài 3 – Số chiều và covariance

Một bài toán có 80 đặc trưng và lớp nhỏ nhất chỉ có 45 mẫu.

1. Vì sao covariance mẫu của lớp nhỏ có thể suy biến?
2. Hạng tối đa của covariance mẫu lớp đó là bao nhiêu?
3. Đề xuất ba cách giảm rủi ro ước lượng.
4. Vì sao chỉ tăng tổng số mẫu mà không tăng mẫu lớp hiếm có thể chưa giải quyết vấn đề?

### Bài 4 – Prior và chi phí sai lầm

Trong vận hành, lớp lỗi chỉ chiếm 1%, nhưng tập train được lấy cân bằng 50/50 để gán nhãn. Bỏ sót lớp lỗi có chi phí cao hơn cảnh báo nhầm.

1. Prior học từ tỷ lệ train có thể gây vấn đề gì?
2. Nên cân nhắc prior nào khi triển khai?
3. Vì sao prior không thay thế ma trận chi phí?
4. Đề xuất metric và cách chọn quy tắc quyết định trên validation.

### Bài 5 – Thiết kế thí nghiệm QDA

Một bộ dữ liệu có 12 đặc trưng số, 3 lớp và một lớp chỉ chiếm 4%. Các đặc trưng có scale rất khác nhau và có một số ngoại lệ.

1. Thiết kế cách chia train/validation/test phù hợp.
2. Đề xuất pipeline tiền xử lý và các giá trị reg_param cần thử.
3. Chọn metric phân loại và metric xác suất.
4. Nêu các kiểm tra cần làm với covariance và posterior.
5. Chọn những baseline nào để so sánh và giải thích lý do.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** QDA ước lượng covariance riêng cho từng lớp nên mô tả được hướng và mức phân tán khác nhau. LDA dùng covariance chung nên có thể không theo kịp khác biệt đó. LDA vẫn đáng ưu tiên nếu số mẫu ít, covariance thực tế gần nhau hoặc QDA có variance cao. So sánh bằng cùng group/time-aware split nếu cần, chọn metric theo lớp và xem độ ổn định qua fold.

**Bài 2.** Với covariance identity và prior bằng nhau, \(\delta_k(x)=-\frac12\|x-\mu_k\|^2\) sau khi bỏ hằng số chung. Ranh giới thỏa \(\|x-\mu_1\|^2=\|x-\mu_2\|^2\), suy ra \(x_1=1\). Ranh giới là đường thẳng. Khi covariance bằng nhau, QDA rút về dạng LDA.

**Bài 3.** Hạng covariance mẫu tối đa là \(n_k-1=44\), nhỏ hơn số chiều 80 nên không thể có hạng đầy đủ. Có thể giảm chiều, chọn đặc trưng, regularize covariance hoặc dùng LDA/Logistic Regression. Tăng mẫu lớp đa số không tăng hạng covariance của lớp hiếm; cần thêm mẫu thuộc lớp đó hoặc thay đổi mô hình.

**Bài 4.** Prior 50/50 có thể làm posterior nghiêng quá nhiều về lớp lỗi so với tỷ lệ triển khai, dẫn đến nhiều cảnh báo hơn. Nên dùng prior phản ánh quần thể vận hành hoặc hiệu chỉnh prior theo tỷ lệ thực tế đã xác minh. Prior mô tả tần suất lớp, còn ma trận chi phí mô tả hậu quả của hành động; hai khái niệm khác nhau. Dùng recall/precision lớp lỗi, PR-AUC, log loss và expected cost; chọn quy tắc quyết định trên validation.

**Bài 5.** Dùng stratified split để giữ lớp hiếm nếu mẫu độc lập; group/time split nếu có cấu trúc khách hàng hoặc thời gian. Đặt imputer, scaler và QDA trong Pipeline; thử reg_param từ 0 đến các mức co vừa và mạnh, ví dụ 0, 0.05, 0.1, 0.25, 0.5, 0.75. Báo cáo macro F1, balanced accuracy, recall lớp hiếm, log loss và Brier score. Kiểm tra condition number, trị riêng, covariance theo lớp, posterior quá tự tin và calibration. So sánh LDA, Logistic Regression và Gaussian Naive Bayes để xem lợi ích của covariance riêng có đủ bù cho độ phức tạp hay không.

</details>

## 18. Mẫu đặc tả thí nghiệm QDA

| Thành phần | Nội dung cần ghi |
|---|---|
| Mục tiêu | Nhãn, đơn vị dự đoán, thời điểm và quần thể áp dụng |
| Đặc trưng | Tên, ý nghĩa, nguồn, đơn vị và thời điểm khả dụng |
| Phân phối theo lớp | Mức độ phù hợp Gaussian, cụm con và ngoại lệ |
| Prior | Tỷ lệ lớp train và prior dự kiến khi triển khai |
| Covariance | Ước lượng theo lớp, condition number và trị riêng |
| Regularization | reg_param, phạm vi tìm kiếm và lý do |
| Tiền xử lý | Imputation, scaling, biến đổi và giảm chiều |
| Validation | Stratified, group-aware hoặc time-aware CV |
| Metric | Macro F1, balanced accuracy, recall, log loss, Brier |
| Baseline | LDA, Logistic Regression, Gaussian Naive Bayes hoặc mô hình khác |
| Calibration | Reliability, Brier, log loss và phương pháp hiệu chỉnh |
| Phân tích lỗi | Confusion matrix, lỗi theo lớp/nhóm và posterior sai |
| Vận hành | Drift, tỷ lệ lớp, missing, chi phí và điều kiện retrain |
| Quyết định | Cấu hình QDA được chọn và đánh đổi |
| Phiên bản | Dataset, preprocessing, thư viện, model và cấu hình |

**Nguyên tắc cốt lõi:** QDA mô hình hóa Gaussian riêng cho từng lớp và dùng Bayes để tính posterior. Covariance khác nhau tạo ra ranh giới bậc hai, linh hoạt hơn LDA nhưng cần nhiều dữ liệu để ước lượng ổn định. Hãy kiểm tra số mẫu theo từng lớp, covariance và giả định Gaussian; đặt preprocessing trong pipeline, chọn regularization bằng validation/CV, đánh giá cả nhãn lẫn xác suất, rồi mới dùng test độc lập để xác nhận mô hình.
