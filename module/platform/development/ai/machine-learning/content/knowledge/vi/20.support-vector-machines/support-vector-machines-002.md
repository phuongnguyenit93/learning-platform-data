# Hard margin, soft margin và vai trò tham số C

Trong mô-đun **AI_MACHINE_LEARNING**, các mô hình học máy cổ điển giúp chuyển dữ liệu thực tế thành đặc trưng, học quy tắc dự đoán và đánh giá khả năng khái quát. **Support Vector Machine (SVM)** là nhóm bộ phân loại quan trọng, xây dựng ranh giới quyết định dựa trên hình học của không gian đặc trưng. Ý tưởng cốt lõi là tìm một siêu phẳng phân tách hai lớp với khoảng cách biên (margin) lớn.

Nếu dữ liệu có thể phân tách tuyến tính hoàn hảo, ta có thể dùng **hard margin SVM**. Nhưng dữ liệu thực tế thường có nhiễu, ngoại lệ, nhãn chưa hoàn toàn nhất quán hoặc hai lớp chồng lấp. **Soft margin SVM** cho phép một số mẫu vi phạm biên hoặc bị phân loại sai, đổi lại mô hình có thể khái quát tốt hơn. Tham số **C** điều khiển mức phạt cho các vi phạm này và tạo ra đánh đổi giữa biên rộng với mức độ khớp dữ liệu huấn luyện.

Bài thuộc chương **Máy vector hỗ trợ**, tập trung vào hard margin, soft margin và vai trò tham số C. Người học sẽ đi từ hình học margin đến bài toán tối ưu, biến slack, hinge loss, vector hỗ trợ, lựa chọn C bằng validation và thực hành với scikit-learn. Các số liệu trong ví dụ là giả định nhằm minh họa phương pháp.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Giải thích siêu phẳng quyết định, margin hình học và vai trò của vector trọng số.
2. Viết bài toán tối ưu hard margin và nêu điều kiện áp dụng.
3. Giải thích vì sao hard margin nhạy với ngoại lệ và không phù hợp khi dữ liệu không phân tách tuyến tính.
4. Mô tả soft margin bằng slack variables và hinge loss.
5. Giải thích tác động của C nhỏ và C lớn lên mức phạt vi phạm, độ rộng margin và khả năng khái quát.
6. Diễn giải vai trò của support vectors trong việc xác định ranh giới.
7. Xây dựng pipeline chuẩn hóa, chọn C bằng cross-validation và đánh giá trên test độc lập.
8. Nhận diện ảnh hưởng của mất cân bằng lớp, nhãn nhiễu, thang đo và lựa chọn kernel.
9. Phân biệt mục tiêu phân loại, mục tiêu margin và yêu cầu xác suất khi triển khai SVM.

## 2. Siêu phẳng và margin

Với mỗi mẫu, ta có vector đặc trưng:

\[
\mathbf{x}_i\in\mathbb{R}^{p}
\]

và nhãn nhị phân:

\[
y_i\in\{-1,+1\}.
\]

Một bộ phân loại tuyến tính tạo hàm điểm:

\[
f(\mathbf{x})=\mathbf{w}^{\top}\mathbf{x}+b,
\]

trong đó \(\mathbf{w}\) là vector trọng số và \(b\) là bias. Ranh giới quyết định là siêu phẳng:

\[
\mathbf{w}^{\top}\mathbf{x}+b=0.
\]

Quy tắc dự đoán là:

\[
\hat y=\operatorname{sign}(f(\mathbf{x})).
\]

SVM không chỉ tìm bất kỳ siêu phẳng nào phân tách hai lớp. Nó tìm một ranh giới có margin lớn theo tiêu chí tối ưu đã định nghĩa.

### 2.1. Margin là gì?

Với một điểm \(\mathbf{x}_i\), khoảng cách có dấu từ điểm đó tới siêu phẳng là:

\[
d_i=\frac{\mathbf{w}^{\top}\mathbf{x}_i+b}{\|\mathbf{w}\|_2}.
\]

Nhân với nhãn \(y_i\), ta có khoảng cách có dấu theo phía đúng của lớp:

\[
\frac{y_i(\mathbf{w}^{\top}\mathbf{x}_i+b)}
{\|\mathbf{w}\|_2}.
\]

Giá trị dương nghĩa là điểm nằm đúng phía ranh giới; giá trị âm nghĩa là điểm nằm sai phía. Margin của một bộ phân loại được xác định bởi khoảng cách nhỏ nhất từ các mẫu tới ranh giới, xét theo phía nhãn.

### 2.2. Vì sao chuẩn hóa vế phải thành 1?

Nếu nhân đồng thời \(\mathbf{w}\) và \(b\) với một hằng số dương, siêu phẳng quyết định không đổi vì phương trình bằng 0 vẫn giữ nguyên. Do đó, ta có thể chọn một cách chuẩn hóa thuận tiện:

\[
y_i(\mathbf{w}^{\top}\mathbf{x}_i+b)\ge1
\]

cho mọi mẫu được phân loại đúng với margin ít nhất 1 trong thang đo hàm điểm.

Khi đó hai siêu phẳng biên là:

\[
\mathbf{w}^{\top}\mathbf{x}+b=+1
\]

và

\[
\mathbf{w}^{\top}\mathbf{x}+b=-1.
\]

Khoảng cách giữa hai siêu phẳng biên bằng:

\[
\frac{2}{\|\mathbf{w}\|_2}.
\]

Vì vậy, tối đa hóa margin tương đương với tối thiểu hóa chuẩn của vector trọng số, thường dùng mục tiêu:

\[
\frac12\|\mathbf{w}\|_2^2.
\]

Hệ số \(1/2\) giúp đạo hàm gọn hơn và không làm thay đổi nghiệm tối ưu.

### 2.3. Hình dung trong hai chiều

Trong mặt phẳng hai chiều, ranh giới quyết định là một đường thẳng. Hai đường song song ở hai phía tạo thành dải margin. Các điểm gần hai đường biên nhất có vai trò quyết định vị trí và hướng của dải này.

- Lớp âm nằm về một phía của ranh giới.
- Lớp dương nằm về phía còn lại.
- Hai đường biên cách ranh giới một khoảng \(1/\|\mathbf{w}\|\).
- Những điểm gần biên nhất là support vectors.

SVM tìm đường phân chia sao cho dải margin rộng nhất theo tiêu chí đã chọn.

## 3. Hard margin SVM

Hard margin giả định tồn tại một siêu phẳng phân tách đúng tất cả mẫu huấn luyện và có thể đặt mọi mẫu ngoài hoặc trên biên.

Bài toán tối ưu nguyên thủy (primal) là:

\[
\begin{aligned}
\min_{\mathbf{w},b}\quad&
\frac12\|\mathbf{w}\|_2^2\\
\text{subject to}\quad&
y_i(\mathbf{w}^{\top}\mathbf{x}_i+b)\ge1,
\quad i=1,\ldots,n.
\end{aligned}
\]

Mục tiêu tối thiểu hóa chuẩn trọng số nhằm tối đa hóa margin. Các ràng buộc yêu cầu mọi mẫu nằm đúng phía và cách ranh giới ít nhất một đơn vị theo thang đo hàm điểm.

### 3.1. Điều kiện để hard margin áp dụng

Hard margin chỉ khả thi nếu dữ liệu huấn luyện phân tách tuyến tính trong không gian đặc trưng đang dùng. Nếu có hai mẫu cùng vector đặc trưng nhưng nhãn trái ngược, không tồn tại siêu phẳng đáp ứng mọi ràng buộc.

Trong dữ liệu thực tế, các tình huống sau thường khiến hard margin không phù hợp:

- Nhãn bị gán sai hoặc không nhất quán;
- Có ngoại lệ đo lường;
- Hai lớp chồng lấp tự nhiên;
- Đặc trưng không chứa đủ thông tin phân biệt;
- Một vài mẫu hiếm nằm ở vùng khác biệt với phần còn lại.

### 3.2. Ưu điểm và giới hạn

Ưu điểm của hard margin là mô hình hóa rõ mục tiêu tìm biên lớn nhất khi dữ liệu phân tách hoàn hảo. Nó có ý nghĩa lý thuyết và hữu ích để hiểu hình học SVM.

Giới hạn là tính nhạy với ngoại lệ. Một điểm nhiễu nằm sâu phía lớp đối diện có thể làm bài toán không còn nghiệm khả thi. Ngay cả khi chỉ một vài điểm hợp lệ nhưng nằm xa quần thể chính, ranh giới có thể bị kéo theo chúng và làm margin nhỏ đi.

Hard margin cũng không tự bảo đảm khả năng khái quát. Việc phân loại đúng toàn bộ train có thể là kết quả của cấu trúc riêng trong mẫu huấn luyện.

## 4. Soft margin SVM

Soft margin mở rộng hard margin bằng cách cho phép một số mẫu vi phạm điều kiện margin. Mỗi mẫu có một biến slack không âm:

\[
\xi_i\ge0.
\]

Ràng buộc trở thành:

\[
y_i(\mathbf{w}^{\top}\mathbf{x}_i+b)\ge1-\xi_i.
\]

Bài toán tối ưu:

\[
\begin{aligned}
\min_{\mathbf{w},b,\boldsymbol{\xi}}\quad&
\frac12\|\mathbf{w}\|_2^2
+C\sum_{i=1}^{n}\xi_i\\
\text{subject to}\quad&
y_i(\mathbf{w}^{\top}\mathbf{x}_i+b)\ge1-\xi_i,\\
&\xi_i\ge0,\quad i=1,\ldots,n.
\end{aligned}
\]

Soft margin cân bằng hai mục tiêu:

- Giữ vector trọng số nhỏ để margin rộng;
- Giảm tổng vi phạm margin thông qua penalty C.

### 4.1. Slack variable biểu diễn điều gì?

Đặt functional margin của mẫu là:

\[
m_i=y_i(\mathbf{w}^{\top}\mathbf{x}_i+b).
\]

Một lựa chọn slack tối thiểu cho mẫu là:

\[
\xi_i=\max(0,1-m_i).
\]

Có ba tình huống quan trọng:

| Giá trị functional margin | Slack tối thiểu | Ý nghĩa |
|---|---:|---|
| \(m_i\ge1\) | 0 | Phân loại đúng và nằm ngoài hoặc trên biên |
| \(0<m_i<1\) | \(0<\xi_i<1\) | Phân loại đúng nhưng nằm trong dải margin |
| \(m_i\le0\) | \(\xi_i\ge1\) | Nằm trên ranh giới hoặc bị phân loại sai |

Ví dụ:

- Nếu \(m_i=1.4\), slack bằng 0;
- Nếu \(m_i=0.7\), slack bằng 0.3: mẫu vẫn ở đúng phía nhưng vi phạm margin;
- Nếu \(m_i=-0.2\), slack bằng 1.2: mẫu bị phân loại sai.

Do đó, soft margin không chỉ cho phép lỗi phân loại. Nó còn phạt những điểm nằm đúng phía nhưng quá gần ranh giới.

### 4.2. Hinge loss

Có thể viết bài toán soft margin dưới dạng hàm mất mát:

\[
\min_{\mathbf{w},b}
\frac12\|\mathbf{w}\|_2^2
+C\sum_{i=1}^{n}
\max(0,1-y_i f(\mathbf{x}_i)).
\]

Thành phần:

\[
\ell_{\mathrm{hinge}}(y_i,f(\mathbf{x}_i))
=\max(0,1-y_i f(\mathbf{x}_i))
\]

được gọi là **hinge loss**.

- Điểm có margin ít nhất 1 có loss bằng 0;
- Điểm đúng phía nhưng nằm trong margin có loss dương;
- Điểm sai phía có loss lớn hơn 1 và tăng theo mức vi phạm.

Hinge loss khác 0–1 loss. 0–1 loss chỉ ghi nhận đúng/sai, còn hinge loss tạo một mức phạt liên tục theo margin, thuận tiện hơn cho tối ưu hóa.

## 5. Vai trò của tham số C

Tham số **C** điều khiển mức phạt cho tổng slack/hinge loss so với độ lớn vector trọng số:

\[
J(\mathbf{w},b)
=\frac12\|\mathbf{w}\|_2^2
+C\sum_i\ell_{\mathrm{hinge},i}.
\]

Đây là tham số điều chuẩn quan trọng nhất của SVM soft margin trong cách viết này.

### 5.1. C lớn

Khi C lớn, vi phạm margin bị phạt mạnh. Mô hình có xu hướng ưu tiên giảm lỗi và vi phạm trên train, kể cả khi phải tăng độ lớn vector trọng số và thu hẹp margin hình học.

Hệ quả có thể gặp:

- Ít mẫu train vi phạm margin hơn;
- Mô hình cố gắng phân loại đúng các điểm khó hoặc ngoại lệ;
- Ranh giới nhạy hơn với nhãn nhiễu và outlier;
- Khoảng cách margin có thể nhỏ hơn;
- Nguy cơ overfitting tăng nếu dữ liệu nhiễu hoặc số mẫu ít.

C lớn không bảo đảm train error bằng 0 nếu bài toán không thể phân tách hoặc cấu trúc mô hình không đủ khả năng.

### 5.2. C nhỏ

Khi C nhỏ, mỗi đơn vị vi phạm margin ít bị phạt hơn so với khoản điều chuẩn chuẩn trọng số. Mô hình chấp nhận nhiều vi phạm hơn để giữ vector trọng số nhỏ và margin rộng hơn.

Hệ quả có thể gặp:

- Nhiều điểm nằm trong margin hoặc bị phân loại sai hơn;
- Ranh giới ít bị chi phối bởi từng điểm khó;
- Mô hình có thể ổn định hơn khi dữ liệu nhiễu;
- Nếu C quá nhỏ, mô hình có thể underfit và bỏ qua tín hiệu phân biệt.

C nhỏ không có nghĩa mô hình luôn tốt hơn. Cần chọn theo validation và mục tiêu nghiệp vụ.

### 5.3. Bảng so sánh trực quan

| Đặc điểm | C nhỏ | C lớn |
|---|---|---|
| Mức phạt vi phạm | Nhẹ hơn | Nặng hơn |
| Ưu tiên | Margin/điều chuẩn | Giảm lỗi và vi phạm train |
| Số mẫu vi phạm margin | Có thể nhiều hơn | Có xu hướng ít hơn |
| Độ nhạy với outlier | Thường thấp hơn | Có thể cao hơn |
| Nguy cơ | Underfitting | Overfitting |
| Cần kiểm tra | Recall/precision và sai số train | Khoảng cách train-validation, độ ổn định |

Đây là xu hướng, không phải quy luật tuyệt đối cho mọi bộ dữ liệu. Kết quả còn phụ thuộc kernel, scale, số mẫu, nhãn, đặc trưng và cách chia dữ liệu.

### 5.4. C và mức regularization

Trong một số tài liệu, SVM được viết theo dạng:

\[
\frac{\lambda}{2}\|\mathbf{w}\|^2
+\frac1n\sum_i\ell_i.
\]

So với cách viết dùng C ở trên, quan hệ giữa C và \(\lambda\) phụ thuộc việc dùng tổng hay trung bình loss và cách chuẩn hóa hàm mục tiêu. Không nên chuyển một giá trị C sang lambda bằng một công thức cố định nếu chưa đối chiếu chính xác quy ước.

Trong scikit-learn, `C` là tham số nghịch đảo cường độ regularization theo quy ước của estimator: C càng lớn thì regularization càng yếu tương đối và penalty cho vi phạm càng mạnh.

## 6. Hình học support vectors và điều kiện tối ưu

Support vectors là các mẫu có ảnh hưởng trực tiếp tới ranh giới tối ưu. Trong nghiệm SVM, chúng tương ứng với các hệ số nhân Lagrange khác 0.

### 6.1. Ý nghĩa của support vectors

Trong hard margin, support vectors thường nằm đúng trên hai biên:

\[
y_i(\mathbf{w}^{\top}\mathbf{x}_i+b)=1.
\]

Những điểm nằm xa margin hơn thường không trực tiếp quyết định vị trí ranh giới. Nếu bỏ một điểm không phải support vector, nghiệm có thể không đổi; nếu thay đổi support vector, ranh giới có thể thay đổi.

Trong soft margin, support vectors có thể nằm trên biên, bên trong margin hoặc bị phân loại sai.

### 6.2. Nhìn qua điều kiện KKT

Bài toán SVM có thể viết dưới dạng đối ngẫu với hệ số Lagrange \(\alpha_i\). Với soft margin tuyến tính:

\[
0\le\alpha_i\le C,
\qquad
\sum_i\alpha_i y_i=0,
\]

và:

\[
\mathbf{w}=\sum_i\alpha_i y_i\mathbf{x}_i.
\]

Các điều kiện KKT cho thấy:

- \(\alpha_i=0\): điểm thường nằm ngoài margin, không đóng góp vào vector trọng số;
- \(0<\alpha_i<C\): điểm nằm đúng trên margin trong điều kiện không suy biến;
- \(\alpha_i=C\): điểm có thể nằm trong margin hoặc bị phân loại sai.

Đây là cách hiểu tổng quát; các trường hợp trùng điểm, nghiệm không duy nhất hoặc sai số số học có thể khiến diễn giải thực nghiệm cần thận trọng.

### 6.3. Vì sao tên gọi Support Vector Machine?

Vector trọng số được tạo từ tổng có trọng số của các mẫu support vector. Những mẫu này “hỗ trợ” xác định siêu phẳng. Các điểm còn lại có thể không ảnh hưởng trực tiếp tới nghiệm tối ưu nếu chúng nằm đủ xa margin.

Số lượng support vectors không phải thước đo chất lượng duy nhất. Tỷ lệ support vectors cao có thể phản ánh lớp chồng lấp hoặc cấu hình C, kernel, dữ liệu; cần xem cùng metric và độ ổn định.

## 7. Hard margin và soft margin trong ví dụ thực tế

Giả sử cần phân loại giao dịch bình thường và giao dịch cần kiểm tra. Hai đặc trưng là số lần giao dịch trong một khoảng thời gian và tỷ lệ giá trị giao dịch so với lịch sử tài khoản.

Trong dữ liệu huấn luyện, phần lớn giao dịch bình thường tập trung ở một vùng và giao dịch cần kiểm tra tập trung ở vùng khác. Tuy nhiên:

- Một khách hàng bình thường có hành vi bất thường trong dịp lễ;
- Một giao dịch rủi ro có đặc trưng giống giao dịch bình thường;
- Một số nhãn được xác nhận muộn hoặc sai;
- Các vùng đặc trưng của hai lớp chồng lấp.

Hard margin cố gắng phân tách tất cả điểm, nên một số điểm hiếm có thể chi phối ranh giới. Soft margin cho phép các điểm đó vi phạm biên với chi phí được kiểm soát bằng C.

Nếu chi phí bỏ sót giao dịch rủi ro rất lớn, ta có thể muốn tăng trọng số cho lớp rủi ro hoặc điều chỉnh ngưỡng quyết định. Chỉ tăng C toàn cục không nhất thiết giải quyết đúng mục tiêu này; cần xem class weight, metric theo lớp và chi phí false negative.

## 8. Kernel và soft margin

SVM có thể dùng kernel để tạo ranh giới phi tuyến trong không gian đầu vào. Thay vì tính trực tiếp ánh xạ \(\phi(\mathbf{x})\), kernel sử dụng tích vô hướng trong không gian đặc trưng:

\[
K(\mathbf{x}_i,\mathbf{x}_j)
=\phi(\mathbf{x}_i)^\top\phi(\mathbf{x}_j).
\]

Một số kernel thường gặp:

- Linear: \(K(\mathbf{x},\mathbf{z})=\mathbf{x}^{\top}\mathbf{z}\);
- Polynomial: \(K(\mathbf{x},\mathbf{z})=(\gamma\mathbf{x}^{\top}\mathbf{z}+r)^d\);
- RBF: \(K(\mathbf{x},\mathbf{z})=\exp(-\gamma\|\mathbf{x}-\mathbf{z}\|^2)\).

Hard margin và soft margin là cách xử lý vi phạm ràng buộc; kernel là cách biểu diễn quan hệ giữa các mẫu. Đây là hai khía cạnh khác nhau và có thể kết hợp: một SVM dùng kernel vẫn có thể là hard-margin về mặt lý thuyết hoặc soft-margin với C hữu hạn.

Khi dùng RBF hoặc polynomial kernel, C không phải siêu tham số duy nhất. Cần chọn thêm gamma, degree hoặc coef0 theo kernel. Thử quá nhiều tổ hợp mà không có validation đúng cách dễ dẫn đến lựa chọn quá khớp.

## 9. Chuẩn hóa đặc trưng trước khi huấn luyện

SVM điều chuẩn theo chuẩn của vector trọng số. Vì vậy, scale của đặc trưng ảnh hưởng trực tiếp tới hình học và mức phạt.

Giả sử:

- `income` có giá trị hàng triệu;
- `age` nằm trong khoảng vài chục;
- `number_of_events` nằm trong khoảng 0 đến 10.

Nếu không chuẩn hóa, một thay đổi nhỏ theo đơn vị income có thể tạo ảnh hưởng rất khác so với một đơn vị age. Khoảng cách và margin bị chi phối bởi đơn vị đo.

### 9.1. StandardScaler

Chuẩn hóa z-score:

\[
z_j=\frac{x_j-\mu_j}{s_j},
\]

trong đó \(\mu_j\) và \(s_j\) được ước lượng trên train.

Sau chuẩn hóa, các đặc trưng số có thang đo gần nhau hơn. Điều này thường giúp SVM học ổn định và khiến C có ý nghĩa dễ so sánh hơn trong cùng pipeline.

### 9.2. MinMaxScaler và RobustScaler

- MinMaxScaler đưa dữ liệu về khoảng xác định, thường là [0,1]. Nó nhạy với min/max và outlier.
- RobustScaler dùng median và quantile range, có thể phù hợp hơn khi phân phối có ngoại lệ.

Không có scaler tốt nhất cho mọi trường hợp. Chọn bằng hiểu biết dữ liệu và validation. Với biến nhị phân/one-hot, không nhất thiết chuẩn hóa giống biến số liên tục.

### 9.3. Tránh leakage

Không fit scaler trên toàn bộ dữ liệu trước khi chia train/test. Thống kê của validation/test khi đó đã ảnh hưởng tới biểu diễn đầu vào.

Đặt scaler và SVM trong một `Pipeline` để mỗi fold chỉ fit scaler trên phần train của fold. Cách này cũng giúp áp dụng đúng cùng phép biến đổi khi dự đoán dữ liệu mới.

## 10. Chọn C bằng validation hoặc cross-validation

C là siêu tham số. Không nên chọn theo train error hoặc một vài mẫu minh họa.

### 10.1. Tìm kiếm theo thang log

C thường được thử trên thang log, ví dụ:

\[
C\in\{10^{-3},10^{-2},10^{-1},1,10,100,1000\}.
\]

Lý do là C có thể thay đổi hiệu quả đáng kể qua nhiều bậc độ lớn. Sau khi xác định vùng tốt, có thể tìm kiếm chi tiết hơn quanh vùng đó.

Danh sách trên chỉ là điểm bắt đầu. Phạm vi hợp lý phụ thuộc quy mô dữ liệu, scale, loại kernel và metric.

### 10.2. Quy trình lựa chọn

1. Xác định mục tiêu và metric chính, ví dụ macro F1 hoặc average precision.
2. Chia train/validation/test theo thời gian hoặc nhóm nếu dữ liệu có cấu trúc.
3. Đặt scaler và SVM trong pipeline.
4. Thử lưới C trên train bằng cross-validation.
5. So sánh mean và độ lệch metric qua các fold.
6. Kiểm tra số support vectors, train-validation gap và metric theo nhóm.
7. Chốt C và toàn bộ cấu hình trên validation/CV.
8. Đánh giá test độc lập sau khi khóa quy trình.

### 10.3. Chọn C theo mục tiêu nghiệp vụ

Nếu false negative gây hậu quả cao, metric như recall của lớp dương hoặc chi phí kỳ vọng có thể quan trọng hơn accuracy. Nếu đội vận hành chỉ xử lý được một số lượng cảnh báo nhất định, precision@k hoặc recall tại một ngân sách có thể phù hợp.

Không nên tăng C chỉ vì muốn recall cao. C thay đổi hình dạng và mức phạt của mô hình; class weight và threshold cũng có thể ảnh hưởng tới trade-off. Cần thử các phương án trên validation và ghi rõ tiêu chí lựa chọn.

## 11. Mất cân bằng lớp và class weight

Trong dữ liệu mất cân bằng, lớp đa số có thể chiếm phần lớn tổng loss. SVM có thể được cấu hình trọng số theo lớp để điều chỉnh penalty của các mẫu.

Với class weight \(w_{y_i}\), mục tiêu soft margin có thể viết:

\[
\frac12\|\mathbf{w}\|^2+
C\sum_i w_{y_i}\xi_i.
\]

Nếu lớp dương hiếm và quan trọng, tăng trọng số lớp dương làm các vi phạm của lớp này bị phạt mạnh hơn. Trong scikit-learn, `class_weight="balanced"` tự tính trọng số nghịch đảo theo tần suất lớp trong tập fit.

Tuy nhiên:

- Class weight không tạo thêm thông tin cho lớp hiếm;
- Có thể làm tăng false positive;
- Cần kiểm tra precision/recall và chi phí;
- Trọng số phải được ước lượng trong từng fold, không dựa trên test;
- Nếu tỷ lệ lớp thay đổi theo thời gian, cần đánh giá lại.

Class weight và C cùng tác động tới penalty. Khi điều chỉnh cả hai, nên xem chúng như một phần của cấu hình cần chọn bằng validation.

## 12. Ví dụ Python: chọn C với SVC tuyến tính

Ví dụ dưới đây tạo dữ liệu nhị phân giả định có một ít nhãn nhiễu và lớp mất cân bằng. Ta chia test riêng, sau đó tìm C bằng GridSearchCV trên train. StandardScaler nằm trong Pipeline nên tránh rò rỉ thống kê giữa các fold.

```python
from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split, GridSearchCV, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    average_precision_score,
    balanced_accuracy_score,
)

X, y = make_classification(
    n_samples=1800,
    n_features=16,
    n_informative=7,
    n_redundant=3,
    n_clusters_per_class=2,
    weights=[0.78, 0.22],
    class_sep=0.9,
    flip_y=0.03,
    random_state=42,
)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.25,
    stratify=y,
    random_state=7,
)

pipeline = Pipeline([
    ("scale", StandardScaler()),
    ("svc", SVC(kernel="linear")),
])

parameter_grid = {
    "svc__C": [0.001, 0.01, 0.1, 1, 10, 100, 1000],
    "svc__class_weight": [None, "balanced"],
}

cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=11)

search = GridSearchCV(
    estimator=pipeline,
    param_grid=parameter_grid,
    scoring="average_precision",
    cv=cv,
    n_jobs=-1,
    refit=True,
)

search.fit(X_train, y_train)

best_model = search.best_estimator_
prediction = best_model.predict(X_test)
decision_score = best_model.decision_function(X_test)

print("Best parameters:", search.best_params_)
print("Best CV average precision:", search.best_score_)
print("Test average precision:", average_precision_score(y_test, decision_score))
print("Test balanced accuracy:", balanced_accuracy_score(y_test, prediction))
print(confusion_matrix(y_test, prediction))
print(classification_report(y_test, prediction))
print("Support vectors per class:", best_model.named_steps["svc"].n_support_)
```

Giải thích:

- `kernel="linear"` dùng ranh giới tuyến tính;
- C được thử trên thang log;
- class_weight được thử đồng thời để xem ảnh hưởng tới lớp thiểu số;
- average_precision phù hợp làm metric lựa chọn khi lớp dương hiếm trong ví dụ;
- decision_function trả điểm số để xếp hạng, không phải xác suất;
- n_support_ cho biết số support vectors theo từng lớp.

Bộ dữ liệu được tạo độc lập nên StratifiedKFold ngẫu nhiên phù hợp để minh họa. Nếu dữ liệu thực có khách hàng, thiết bị hoặc thời gian, cần dùng GroupKFold, StratifiedGroupKFold hoặc time-aware split tương ứng.

## 13. So sánh các cấu hình C

Khi phân tích kết quả, không chỉ xem C nào có metric cao nhất. Nên tổng hợp:

| Cấu hình | CV metric | Train metric | Số support vectors | Nhận xét |
|---|---|---|---|---|
| C rất nhỏ | Có thể thấp | Có thể thấp | Có thể nhiều | Ranh giới bị điều chuẩn mạnh, dễ underfit |
| C vừa | Có thể cao và ổn định | Tốt | Phụ thuộc dữ liệu | Thường là vùng cần xem xét kỹ |
| C rất lớn | Train thường cải thiện | Có thể rất tốt | Có thể thay đổi | Nhạy hơn với điểm vi phạm và nhãn nhiễu |

Số support vectors không có một chiều diễn giải duy nhất. C lớn có thể làm ít mẫu vi phạm hơn nhưng cũng có thể thay đổi tập support vectors; kết quả phụ thuộc dữ liệu và kernel.

### 13.1. Đọc train-validation gap

- Train tốt, validation kém: có thể cấu hình quá khớp hoặc split không phản ánh triển khai;
- Cả train và validation đều kém: có thể C quá nhỏ, đặc trưng yếu, kernel chưa phù hợp hoặc dữ liệu thiếu thông tin;
- Cả hai tốt và gần nhau: cấu hình có dấu hiệu khái quát tốt hơn trong thiết kế đánh giá hiện tại.

Không kết luận chỉ từ một lần chia. Xem độ lệch giữa các fold, metric theo nhóm và độ ổn định khi thay seed.

### 13.2. Khi metric gần như ngang nhau

Nếu nhiều giá trị C có kết quả gần nhau trong phạm vi bất định, có thể ưu tiên cấu hình đơn giản hơn, ít nhạy với thay đổi dữ liệu hoặc có chi phí phù hợp hơn. Ghi rõ quy tắc chọn thay vì chọn C lớn nhất theo thói quen.

## 14. Xác suất, ngưỡng quyết định và triển khai

SVC mặc định tạo decision score chứ không trực tiếp tạo xác suất đã calibration.

Nếu cần xác suất:

- Có thể dùng `SVC(probability=True)` để bật bước ước lượng xác suất nội bộ, nhưng việc này làm huấn luyện tốn thời gian hơn;
- Hoặc dùng `CalibratedClassifierCV` với một thiết kế calibration phù hợp;
- Tập calibration phải độc lập với test cuối;
- Đánh giá reliability, Brier score hoặc log loss trước khi sử dụng xác suất.

Ngưỡng mặc định của decision function không nhất thiết tối ưu cho mọi chi phí. Có thể chọn threshold trên validation để đạt recall, precision hoặc chi phí mục tiêu. Khi triển khai, lưu cả ngưỡng và phiên bản mô hình.

Nếu dùng kernel phi tuyến, dự đoán có thể tốn chi phí theo số support vectors. Với dữ liệu lớn và thưa, `LinearSVC` hoặc SGD-based linear classifier có thể phù hợp hơn `SVC(kernel="linear")` về thời gian và bộ nhớ. Cần so sánh thực nghiệm trên quy mô dữ liệu thực tế.

## 15. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng hard margin khi dữ liệu có nhãn nhiễu | Bài toán có thể không khả thi hoặc ranh giới bị chi phối bởi ngoại lệ | Dùng soft margin và chọn C |
| Nghĩ C lớn luôn tốt | Dễ khớp nhiễu và giảm khả năng khái quát | Chọn C bằng CV và xem train-validation gap |
| Nghĩ C nhỏ luôn tạo margin tốt hơn về mọi mặt | Có thể chấp nhận quá nhiều vi phạm và underfit | Đánh giá metric theo mục tiêu |
| Không scale đặc trưng | Margin và penalty bị chi phối bởi đơn vị đo | Đặt scaler trong Pipeline |
| Fit scaler trước khi chia dữ liệu | Leakage | Fit scaler trong từng fold |
| Chọn C theo test | Test không còn độc lập | Chọn bằng train/CV/validation |
| Dùng accuracy cho lớp hiếm | Che giấu recall thấp | Dùng PR-AUC, macro F1, recall và chi phí |
| Xem decision score là xác suất | Diễn giải rủi ro sai | Calibration hoặc mô hình xác suất |
| Cộng class weight tùy tiện | Có thể tăng false positive mạnh | Chọn theo validation và chi phí |
| Chỉ nhìn số support vectors | Kết luận sai về chất lượng | Xem cùng margin, metric và độ ổn định |
| So sánh C giữa các pipeline khác scale | C không còn cùng ý nghĩa thực nghiệm | Giữ preprocessing nhất quán hoặc tune lại C |

## 16. Bài tập tự luyện

### Bài 1 – Hiểu hard margin

Một tập dữ liệu có hai lớp được phân tách hoàn hảo bởi một đường thẳng. Có nhiều đường thẳng khác nhau đều phân loại đúng toàn bộ mẫu.

1. Hard margin SVM chọn đường nào trong số các đường đó?
2. Vì sao tối thiểu hóa \(\frac12\|\mathbf{w}\|^2\) tương đương tối đa hóa margin?
3. Nếu thêm một điểm ngoại lệ nằm sâu phía lớp đối diện, điều gì có thể xảy ra?
4. Việc train accuracy bằng 100% có đủ chứng minh mô hình khái quát tốt không?

### Bài 2 – Tính slack và hinge loss

Một mô hình có ba mẫu với functional margin lần lượt là:

\[
m_1=1.4,\qquad m_2=0.7,\qquad m_3=-0.2.
\]

1. Tính slack tối thiểu của từng mẫu.
2. Tính hinge loss của từng mẫu.
3. Mẫu nào được phân loại đúng nhưng vi phạm margin?
4. Mẫu nào bị phân loại sai?
5. Tổng slack của ba mẫu là bao nhiêu?

### Bài 3 – Chọn C

Một nhóm thử nghiệm thu được kết quả CV macro F1:

| C | CV macro F1 | Train macro F1 |
|---:|---:|---:|
| 0,001 | 0,70 | 0,72 |
| 0,01 | 0,76 | 0,79 |
| 0,1 | 0,81 | 0,85 |
| 1 | 0,83 | 0,91 |
| 10 | 0,82 | 0,98 |
| 100 | 0,77 | 1,00 |

1. C nào có CV macro F1 cao nhất?
2. Dấu hiệu nào cho thấy C quá lớn có thể overfit?
3. Nếu C=1 và C=10 có chênh lệch nhỏ trong sai số chuẩn CV, cần cân nhắc gì?
4. Vì sao không chọn C=100 chỉ vì train macro F1 bằng 1?

### Bài 4 – Mất cân bằng lớp

Một mô hình phát hiện lỗi máy có 98% mẫu bình thường và 2% mẫu lỗi. SVM dự đoán gần như tất cả mẫu là bình thường.

1. Vì sao accuracy có thể vẫn rất cao?
2. Đề xuất metric phù hợp để đánh giá khả năng phát hiện lỗi.
3. class_weight="balanced" thay đổi mục tiêu phạt như thế nào?
4. Vì sao cần kiểm tra precision sau khi tăng trọng số lớp lỗi?

### Bài 5 – Thiết kế thí nghiệm SVM

Một hệ thống phân loại hồ sơ dùng 40 đặc trưng số, 15 đặc trưng danh mục và dữ liệu được thu thập từ nhiều chi nhánh. Mục tiêu triển khai là dự đoán cho một chi nhánh mới.

1. Thiết kế cách chia train/validation/test phù hợp.
2. Nêu cách xử lý biến số và biến danh mục trong pipeline.
3. Đề xuất lưới C và metric lựa chọn.
4. Cần theo dõi chỉ số nào theo từng chi nhánh?
5. Vì sao random split từng dòng có thể tạo kết quả quá lạc quan?

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** Hard margin chọn siêu phẳng có margin hình học lớn nhất trong các siêu phẳng thỏa mọi ràng buộc. Vì khoảng cách giữa hai biên là \(2/\|\mathbf{w}\|\), tối đa hóa khoảng cách tương đương tối thiểu hóa chuẩn vector trọng số. Điểm ngoại lệ có thể làm bài toán không còn khả thi nếu không có siêu phẳng phân tách tất cả mẫu. Train accuracy 100% không chứng minh khái quát tốt; cần đánh giá độc lập và kiểm tra độ ổn định.

**Bài 2.** Slack tối thiểu lần lượt là 0, 0,3 và 1,2. Hinge loss cũng lần lượt là 0, 0,3 và 1,2. Mẫu thứ hai đúng phía nhưng nằm trong margin; mẫu thứ ba sai phía. Tổng slack bằng 1,5.

**Bài 3.** C=1 có CV macro F1 cao nhất là 0,83. C từ 10 trở lên có train score tăng mạnh trong khi CV giảm, cho thấy khoảng cách train-validation lớn và nguy cơ overfit. Nếu chênh lệch nhỏ trong bất định, có thể chọn cấu hình ổn định, ít nhạy và chi phí phù hợp hơn. C=100 tối ưu train nhưng không khái quát tốt theo CV.

**Bài 4.** Mô hình luôn dự đoán bình thường có accuracy gần 98% nhưng không phát hiện lỗi. Dùng recall lớp lỗi, precision, F1, PR-AUC và confusion matrix. Class weight tăng penalty cho vi phạm của lớp lỗi theo trọng số lớp. Precision cần kiểm tra vì tăng recall có thể làm số cảnh báo nhầm tăng.

**Bài 5.** Nếu mục tiêu là chi nhánh mới, giữ riêng một hoặc nhiều chi nhánh làm test; dùng group-aware split trên phần phát triển nếu có nhiều chi nhánh. Numeric có thể impute và scale; categorical impute và one-hot encode, tất cả đặt trong ColumnTransformer/Pipeline. Thử C theo thang log và dùng macro F1, average precision hoặc metric chi phí phù hợp. Theo dõi metric, missing rate, drift và tỷ lệ cảnh báo theo chi nhánh. Random split có thể để dữ liệu cùng chi nhánh xuất hiện ở cả train và test, khiến mô hình tận dụng dấu hiệu riêng của chi nhánh.

</details>

## 17. Mẫu đặc tả thí nghiệm Hard/Soft Margin SVM

| Thành phần | Nội dung cần ghi |
|---|---|
| Mục tiêu | Nhãn, đơn vị dự đoán, thời điểm và chi phí sai lầm |
| Đặc trưng | Ý nghĩa, nguồn, đơn vị, missing và thời điểm khả dụng |
| Giả định phân tách | Bằng chứng về overlap, ngoại lệ và nhãn nhiễu |
| Loại SVM | Hard margin lý thuyết hoặc soft margin thực nghiệm |
| Kernel | Linear, RBF, polynomial hoặc cấu hình khác |
| Tham số | C, gamma, degree, class_weight và penalty liên quan |
| Tiền xử lý | Imputation, encoding, scaling và phạm vi fit |
| Validation | Stratified, group-aware hoặc time-aware CV |
| Metric | Macro F1, recall, precision, PR-AUC, balanced accuracy hoặc chi phí |
| Support vectors | Số lượng theo lớp và tỷ lệ trên tập train |
| Đánh giá lỗi | Confusion matrix, margin violation và phân tích nhóm |
| Calibration | Có cần xác suất hay chỉ cần decision score |
| Vận hành | Độ trễ, bộ nhớ, số support vectors, fallback và drift |
| Quyết định | C được chọn, lý do và đánh đổi được chấp nhận |
| Phiên bản | Dataset, preprocessing, model, thư viện và cấu hình |

**Nguyên tắc cốt lõi:** Hard margin tìm biên lớn nhất khi mọi mẫu có thể được phân tách tuyến tính, nhưng rất nhạy với ngoại lệ và nhãn nhiễu. Soft margin thêm slack để chấp nhận vi phạm có kiểm soát. C điều chỉnh mức phạt cho các vi phạm so với độ rộng margin: C lớn ưu tiên khớp train hơn, C nhỏ chấp nhận nhiều vi phạm hơn để điều chuẩn mạnh hơn. Hãy chuẩn hóa đặc trưng trong pipeline, chọn C bằng validation/CV phù hợp, xem metric theo lớp và miền, rồi đánh giá test sau khi đã khóa cấu hình.
