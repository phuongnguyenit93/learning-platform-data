# Independent component analysis và tách thành phần độc lập

Independent Component Analysis (ICA, phân tích thành phần độc lập) là kỹ thuật học không giám sát dùng để tìm các tín hiệu tiềm ẩn độc lập đã trộn tuyến tính trong dữ liệu quan sát. Hãy hình dung ba người nói đồng thời trong một căn phòng và nhiều micro thu được các hỗn hợp giọng nói khác nhau. Mỗi micro không nghe riêng một người; nó ghi lại tổng có trọng số của tất cả giọng nói. ICA tìm phép biến đổi ngược để tách hỗn hợp thành các thành phần nguồn.

ICA thường được dùng trong tách nguồn âm thanh, phân tích tín hiệu EEG/MEG, xử lý ảnh và khám phá cấu trúc tiềm ẩn. Kỹ thuật này cũng có thể tạo đặc trưng mới cho mô hình học máy, nhưng chỉ có ý nghĩa khi giả định trộn và tính độc lập phù hợp với dữ liệu.

Trong module **AI_MACHINE_LEARNING**, ICA là một kỹ thuật giảm chiều và biểu diễn dữ liệu. Khác với PCA, ICA tìm các hướng làm cho các thành phần độc lập về mặt thống kê, thay vì chỉ không tương quan và giải thích phương sai lớn. Bài học này đi từ mô hình trộn tuyến tính, giả định nhận dạng, whitening và thuật toán FastICA đến cách đánh giá, triển khai và tránh rò rỉ dữ liệu.

Sau bài học, bạn có thể:

- Mô tả mô hình trộn tuyến tính và bài toán khôi phục các nguồn tiềm ẩn.
- Phân biệt độc lập thống kê với không tương quan.
- Giải thích vì sao ICA cần nguồn phi Gaussian và thường giả định tối đa một nguồn Gaussian.
- Hiểu vai trò của centering, whitening và tối ưu tính phi Gaussian trong FastICA.
- Phân biệt ICA với PCA về mục tiêu, kết quả và cách diễn giải.
- Dùng scikit-learn để tách các nguồn tổng hợp và đánh giá kết quả có xét đến hoán vị/dấu.
- Nhận diện giới hạn của ICA khi dữ liệu có trộn phi tuyến, nhiễu, nguồn phụ thuộc hoặc số cảm biến không đủ.

## 1. Bài toán tách nguồn độc lập

### 1.1. Từ nguồn ẩn đến tín hiệu quan sát

Giả sử có \(q\) nguồn tín hiệu tiềm ẩn:

\[
\mathbf{s}(t)=
\begin{bmatrix}
s_1(t)\\
s_2(t)\\
\vdots\\
s_q(t)
\end{bmatrix}
\]

và \(p\) cảm biến thu được các hỗn hợp:

\[
\mathbf{x}(t)=A\mathbf{s}(t),
\]

trong đó:

- \(\mathbf{x}(t)\in\mathbb{R}^{p}\) là vector tín hiệu quan sát.
- \(\mathbf{s}(t)\in\mathbb{R}^{q}\) là vector nguồn chưa quan sát.
- \(A\in\mathbb{R}^{p\times q}\) là ma trận trộn (mixing matrix), mô tả mức đóng góp của từng nguồn lên từng cảm biến.

Với ba nguồn và ba micro, một ví dụ là:

\[
\begin{bmatrix}
x_1\\x_2\\x_3
\end{bmatrix}
=
\begin{bmatrix}
a_{11}&a_{12}&a_{13}\\
a_{21}&a_{22}&a_{23}\\
a_{31}&a_{32}&a_{33}
\end{bmatrix}
\begin{bmatrix}
s_1\\s_2\\s_3
\end{bmatrix}.
\]

Micro thứ nhất thu một hỗn hợp của cả ba nguồn; các micro còn lại thu hỗn hợp với hệ số khác. Mục tiêu là tìm ma trận giải trộn \(W\) sao cho:

\[
\hat{\mathbf{s}}(t)=W\mathbf{x}(t)
\]

có các thành phần gần với những nguồn độc lập ban đầu.

Trong dữ liệu dạng bảng, mỗi hàng thường là một thời điểm hoặc một quan sát, mỗi cột là một cảm biến/biến quan sát. Khi đó:

\[
X=SA^\mathsf{T},
\]

với \(X\) có kích thước \(n\times p\), \(S\) có kích thước \(n\times q\). Scikit-learn nhận ma trận theo quy ước hàng là mẫu, cột là feature.

### 1.2. Ví dụ đời thực

**Tách âm thanh (cocktail party):** nhiều micro ghi lại hỗn hợp giọng nói. Nếu các giọng nói đủ độc lập và cách trộn gần tuyến tính, ICA có thể ước lượng các thành phần tương ứng với từng nguồn.

**Tín hiệu EEG/MEG:** nhiều điện cực ghi hoạt động điện từ nhiều nguồn trong não, đồng thời có thể có chớp mắt, chuyển động mắt, cơ mặt hoặc nhiễu thiết bị. ICA có thể tách các thành phần để chuyên gia kiểm tra và loại bỏ một số artifact. Không nên tự động kết luận thành phần nào là artifact chỉ từ một chỉ số thống kê.

**Dữ liệu cảm biến:** nhiều cảm biến đo các quá trình vật lý chồng lấp. ICA có thể tìm những biến tiềm ẩn độc lập nếu cơ chế quan sát phù hợp với mô hình trộn.

ICA không biết trước ý nghĩa ngữ nghĩa của thành phần. Một component được tìm thấy có thể là nguồn thật, tổ hợp nguồn hoặc nhiễu; cần diễn giải bằng kiến thức miền.

## 2. Các giả định để ICA có thể nhận dạng nguồn

ICA không phải phép biến đổi có thể tách mọi bộ dữ liệu. Khả năng khôi phục phụ thuộc vào các giả định của mô hình.

### 2.1. Trộn tuyến tính và tức thời

Mô hình cơ bản giả định mỗi quan sát là tổ hợp tuyến tính của các nguồn tại cùng thời điểm:

\[
\mathbf{x}(t)=A\mathbf{s}(t).
\]

Mô hình này phù hợp với một số tình huống thu tín hiệu khi độ trễ truyền dẫn có thể bỏ qua. Nếu một nguồn bị lọc theo thời gian, trễ hoặc trộn theo một hàm phi tuyến, mô hình ICA tức thời tiêu chuẩn có thể không đủ. Khi đó cần mô hình convolutive ICA, nonlinear ICA hoặc phương pháp chuyên biệt khác.

### 2.2. Các nguồn độc lập thống kê

Giả định trung tâm là các nguồn độc lập lẫn nhau:

\[
P(s_1,\ldots,s_q)=\prod_{j=1}^{q}P(s_j).
\]

Độc lập mạnh hơn không tương quan. Nếu hai biến độc lập thì chúng không tương quan khi moment bậc hai tồn tại; nhưng hai biến không tương quan vẫn có thể phụ thuộc phi tuyến.

Ví dụ, nếu \(U\) đối xứng quanh 0 và \(V=U^2\), có thể có \(\operatorname{Cov}(U,V)=0\) nhưng \(V\) phụ thuộc hoàn toàn vào \(U\). Chỉ kiểm tra ma trận tương quan bằng ma trận đơn vị không đủ để chứng minh các thành phần ICA độc lập.

### 2.3. Nguồn phi Gaussian

ICA khai thác tính phi Gaussian của nguồn để xác định hướng trộn. Trong mô hình tuyến tính cổ điển, cần các nguồn độc lập và **nhiều nhất một nguồn Gaussian** để nhận dạng các thành phần một cách tổng quát.

Nếu tất cả nguồn đều Gaussian, sau whitening ta có thể xoay các thành phần bằng nhiều ma trận trực giao mà vẫn giữ phân phối Gaussian độc lập. Vì vậy hướng nguồn không thể xác định duy nhất. Nếu có từ hai nguồn Gaussian trở lên, hướng trong không gian con Gaussian cũng không thể nhận dạng riêng bằng ICA cổ điển.

Nguồn phi Gaussian có thể có phân phối đuôi nặng, đỉnh nhọn (super-Gaussian), phân phối bẹt hơn Gaussian (sub-Gaussian), độ lệch hoặc cấu trúc phân phối khác Gaussian. Không phải mọi nguồn đều phải có cùng dạng phân phối. ICA cố tìm các hướng mà các thành phần có phân phối biên phi Gaussian và độc lập với nhau.

### 2.4. Số cảm biến và số nguồn

Trường hợp đơn giản nhất là \(p=q\), ma trận trộn vuông và khả nghịch. Nếu \(p>q\), có nhiều cảm biến hơn nguồn; có thể giảm về không gian \(q\) chiều trước khi ước lượng. Ma trận trộn phải có đủ hạng cột để phân biệt các nguồn.

Nếu \(p<q\), số cảm biến ít hơn số nguồn, bài toán underdetermined và ICA cơ bản không thể khôi phục tất cả nguồn nếu không có thêm giả định như tính thưa, cấu trúc thời gian hoặc thông tin phụ.

### 2.5. Các quan sát phải đại diện cho cùng cơ chế

ICA ước lượng phân phối từ nhiều quan sát. Nếu cơ chế trộn thay đổi nhanh theo thời gian, dữ liệu chứa nhiều chế độ khác nhau hoặc phân phối nguồn thay đổi mạnh, một ma trận giải trộn cố định có thể không phù hợp.

Với chuỗi thời gian, các mẫu liên tiếp có thể tự tương quan. Điều này không đồng nghĩa các nguồn phải là nhiễu trắng, nhưng phụ thuộc theo thời gian làm giảm số mẫu hiệu dụng và có thể ảnh hưởng đến độ ổn định của ước lượng. Cần chọn đoạn dữ liệu tương đối ổn định hoặc dùng mô hình ICA tận dụng cấu trúc thời gian khi thích hợp.

### 2.6. Nhiễu trong cảm biến

Mô hình cơ bản viết (X=SA^\mathsf{T}) và chưa đưa nhiễu đo vào. Dữ liệu thực thường gần với:

\[
X=SA^\mathsf{T}+N,
\]

trong đó (N) là nhiễu cảm biến hoặc nhiễu môi trường. Nhiễu có thể làm sai covariance, thay đổi tính phi Gaussian và khiến các thành phần ước lượng kém ổn định. FastICA tiêu chuẩn không phải mô hình xác suất tường minh cho mọi cấu trúc nhiễu; khi nhiễu đáng kể, cần xem xét lọc/khử nhiễu có kiểm soát, mô hình ICA có nhiễu hoặc phương pháp tách nguồn khác. Không nên tăng số component để cố giải thích mọi nhiễu thành một nguồn có ý nghĩa.

## 3. ICA khác PCA như thế nào?

PCA và ICA đều là kỹ thuật không giám sát, có thể biến đổi dữ liệu sang một hệ tọa độ mới. Tuy nhiên, mục tiêu của chúng khác nhau.

| Tiêu chí | PCA | ICA |
| --- | --- | --- |
| Mục tiêu | Tìm các hướng trực giao có phương sai lớn nhất | Tìm các thành phần độc lập thống kê |
| Điều kiện giữa thành phần | Không tương quan | Độc lập thống kê (mục tiêu) |
| Thông tin được khai thác | Chủ yếu cấu trúc bậc hai/covariance | Cả cấu trúc bậc cao và phi Gaussian |
| Thứ tự thành phần | Sắp theo phương sai giảm dần | Không có thứ tự tự nhiên theo phương sai |
| Hướng thành phần | Trực giao trong không gian đã chuẩn hóa phù hợp | Không nhất thiết trực giao trong tọa độ gốc |
| Vai trò thường gặp | Giảm chiều, nén và khử nhiễu tuyến tính | Tách nguồn, tìm tín hiệu tiềm ẩn độc lập |

### 3.1. Không tương quan chưa đủ để tách nguồn

PCA biến đổi covariance thành ma trận đường chéo. Điều này bảo đảm các thành phần không tương quan tuyến tính, nhưng không loại bỏ mọi phụ thuộc phi tuyến.

ICA đi xa hơn: nó tìm các hướng làm giảm phụ thuộc thống kê giữa các thành phần, thường thông qua việc tối đa hóa tính phi Gaussian hoặc giảm mutual information.

### 3.2. PCA thường là bước tiền xử lý cho ICA

Một quy trình phổ biến:

1. Trừ trung bình từng feature (centering).
2. Tính covariance.
3. Dùng PCA để giữ các hướng có phương sai khác 0 và whitening dữ liệu.
4. Chạy ICA trong không gian đã whitening.

Whitening làm covariance của dữ liệu biến đổi gần ma trận đơn vị:

\[
\operatorname{Cov}(Z)\approx I.
\]

Sau whitening, các thành phần không tương quan và có phương sai đơn vị. ICA chỉ cần tìm phép quay/biến đổi thích hợp trong không gian này để đạt độc lập thống kê.

Whitening không đồng nghĩa với ICA: nó loại bỏ tương quan bậc hai, còn ICA tiếp tục dùng thông tin phi Gaussian để tách thành phần.

## 4. Whitening: chuẩn hóa cấu trúc covariance

### 4.1. Vì sao cần whitening?

Nếu các feature quan sát có covariance khác ma trận đơn vị, bài toán tìm nguồn có thể bao gồm cả việc xử lý scale và tương quan bậc hai. Whitening đơn giản hóa bài toán: mọi hướng trong không gian giữ lại có phương sai bằng nhau và không tương quan.

Cho dữ liệu đã centering \(X_c\), phân rã eigen của covariance:

\[
\Sigma=\frac{1}{n}X_c^\mathsf{T}X_c
=EDE^\mathsf{T},
\]

trong đó \(E\) chứa eigenvector và \(D\) là ma trận đường chéo eigenvalue.

Một phép whitening theo PCA là:

\[
Z=X_cE D^{-1/2}.
\]

Nếu giữ \(q\) eigenvector có eigenvalue dương đủ lớn, ta dùng \(E_q,D_q\):

\[
Z=X_cE_qD_q^{-1/2},
\qquad
\operatorname{Cov}(Z)\approx I_q.
\]

Trong thực tế cần xử lý eigenvalue rất nhỏ để tránh chia cho số gần 0. Có thể bỏ các hướng gần suy biến hoặc dùng ngưỡng regularization.

### 4.2. Whitening không tìm ra nguồn

Whitening có nhiều nghiệm tương đương. Nếu \(Z\) đã có covariance đơn vị, mọi phép quay trực giao \(QZ\) cũng có covariance đơn vị. Cần một tiêu chí bậc cao hơn để chọn hướng có các thành phần độc lập. ICA thực hiện bước này.

### 4.3. FastICA tìm hướng phi Gaussian

FastICA là thuật toán phổ biến để ước lượng các thành phần độc lập. Sau whitening, thuật toán tìm vector hướng \(w\) sao cho phép chiếu \(w^\mathsf{T}z\) có tính phi Gaussian cao. Trực giác là tổng của nhiều biến độc lập thường gần Gaussian hơn từng nguồn riêng lẻ; do đó hướng chiếu có phân phối phi Gaussian mạnh có thể gần với một nguồn.

Một dạng cập nhật fixed-point cho một hướng là:

\[
w_{\mathrm{new}}
=
\mathbb{E}[z\,g(w^\mathsf{T}z)]
-
\mathbb{E}[g'(w^\mathsf{T}z)]w,
\]

sau đó chuẩn hóa \(w_{\mathrm{new}}\). Hàm phi tuyến \(g\) có thể là:

- \(g(u)=\tanh(u)\) (logcosh), thường bền hơn với outlier.
- \(g(u)=u^3\) (cubic), nhạy với moment bậc cao và outlier.
- Một hàm phi tuyến khác phù hợp với phân phối nguồn.

Nếu tìm nhiều thành phần, các hướng cần được trực giao hóa trong không gian đã whitening để tránh hội tụ về cùng một thành phần. FastICA có thể thực hiện theo kiểu deflation (từng hướng) hoặc parallel/symmetric (cập nhật đồng thời).

### 4.4. Negentropy và kurtosis

Một thước đo tính phi Gaussian là negentropy:

\[
J(y)=H(y_{\mathrm{Gaussian}})-H(y),
\]

trong đó \(H\) là entropy vi phân và \(y_{\mathrm{Gaussian}}\) là biến Gaussian có cùng phương sai với \(y\). Negentropy không âm và bằng 0 khi phân phối là Gaussian.

Kurtosis dư (excess kurtosis) là:

\[
\operatorname{Kurt}(y)=
\mathbb{E}\left[\left(\frac{y-\mu}{\sigma}\right)^4\right]-3.
\]

Gaussian có excess kurtosis bằng 0. Phân phối đuôi nặng thường có kurtosis dương; phân phối bẹt như uniform có thể có kurtosis âm. Kurtosis là một chỉ báo phi Gaussian đơn giản, nhưng nhạy với outlier và không mô tả mọi dạng phi Gaussian. FastICA thường dùng xấp xỉ negentropy để có ước lượng ổn định hơn.

## 5. Các bất định không thể tránh của ICA

ICA cổ điển không khôi phục chính xác tên, thứ tự, dấu và đơn vị gốc của nguồn nếu không có thông tin bổ sung.

### 5.1. Hoán vị thành phần

Nếu thuật toán tìm được các nguồn nhưng đổi thứ tự, kết quả vẫn là một nghiệm ICA hợp lệ. Không có quy tắc tự nhiên rằng component 1 luôn tương ứng với source 1.

### 5.2. Dấu và scale

Nếu một thành phần được nhân với \(-1\) và cột tương ứng của ma trận trộn đổi dấu, dữ liệu quan sát không thay đổi. Tương tự, có thể nhân một nguồn với hằng số và chia hệ số trộn tương ứng cho hằng số đó.

Do vậy, ICA chỉ xác định nguồn đến hoán vị, dấu và scale. Trong scikit-learn, tùy chọn whitening có thể chuẩn hóa phương sai đầu ra, nhưng không khôi phục đơn vị vật lý ban đầu.

### 5.3. Không có thứ tự theo mức phương sai

PCA sắp thành phần theo explained variance. ICA không có thứ tự này. Component đầu tiên không nhất thiết là component quan trọng nhất, có năng lượng lớn nhất hoặc hữu ích nhất cho bài toán downstream.

Khi so sánh hai lần fit ICA, không so component theo chỉ số cột. Cần ghép cặp thành phần theo tương quan tuyệt đối hoặc tiêu chí phù hợp, đồng thời căn chỉnh dấu trước khi so sánh.

## 6. Quy trình áp dụng ICA

Một quy trình thực tế có thể gồm:

1. Xác định các cột là cảm biến/quan sát của cùng một hệ trộn, không trộn tùy tiện feature có ý nghĩa và đơn vị khác nhau.
2. Kiểm tra missing, outlier, số mẫu, covariance và hạng ma trận.
3. Xác định số nguồn cần ước lượng dựa trên kiến thức miền, số cảm biến và phân tích PCA.
4. Center dữ liệu; cân nhắc scaling khi các cảm biến có đơn vị khác nhau.
5. Whitening và ước lượng ICA trên tập train.
6. Kiểm tra hội tụ, độ ổn định qua seed và tính độc lập của các component.
7. Diễn giải component bằng tín hiệu thời gian, phổ, topography hoặc kiến thức miền.
8. Nếu dùng component làm feature cho supervised model, fit ICA bên trong pipeline/CV của train để tránh leakage.
9. Đánh giá hiệu quả downstream hoặc chất lượng tách nguồn trên dữ liệu độc lập.

### 6.1. Chọn số thành phần

Nếu số nguồn bằng số cảm biến và ma trận trộn khả nghịch, có thể bắt đầu với số thành phần bằng số feature. Nếu có nhiều cảm biến hơn nguồn, có thể giảm số chiều bằng PCA trước hoặc đặt n_components nhỏ hơn số feature.

Giữ quá nhiều thành phần gần như chỉ chứa nhiễu hoặc hướng có eigenvalue rất nhỏ có thể làm whitening không ổn định. Giữ quá ít thành phần sẽ gộp hoặc loại bỏ nguồn cần thiết. Explained variance của PCA là thông tin hữu ích để khảo sát nhưng không trực tiếp cho biết số nguồn độc lập thật.

### 6.2. Tiền xử lý và missing values

FastICA trong scikit-learn không tự xử lý NaN. Cần xử lý missing bằng chiến lược phù hợp trước khi fit. Nếu dùng imputation, scaling hoặc chọn feature, các bước đó phải fit chỉ trên train và được đóng gói trong pipeline khi đánh giá bằng cross-validation.

Outlier có thể ảnh hưởng mạnh đến các thống kê bậc cao. Hãy kiểm tra outlier trước khi fit, nhưng không loại bỏ tự động những điểm cực trị có thể là tín hiệu nguồn thực.

### 6.3. Hội tụ và độ ổn định

Các dấu hiệu cần kiểm tra:

- Thuật toán đạt max_iter mà chưa hội tụ.
- Thành phần thay đổi nhiều theo random seed.
- Hai component có tương quan/phụ thuộc còn lại cao.
- Một component chỉ mô tả outlier hoặc nhiễu.
- Kết quả tách thay đổi mạnh khi bỏ một đoạn dữ liệu.

Có thể thử tăng max_iter, điều chỉnh tol, thay hàm phi tuyến fun, thay số thành phần hoặc tăng chất lượng dữ liệu. Không nên chọn cấu hình chỉ vì nó cho biểu đồ đẹp; cần tiêu chí đánh giá rõ ràng.

## 7. Thực hành: tách ba nguồn tổng hợp bằng FastICA

Ví dụ sau tạo ba nguồn độc lập từ ba phân phối phi Gaussian, trộn tuyến tính thành ba tín hiệu quan sát rồi dùng FastICA khôi phục. Dữ liệu được sinh độc lập theo từng mẫu để phù hợp với giả định nguồn độc lập trong ví dụ.

### 7.1. Tạo nguồn và trộn tín hiệu

```python
import numpy as np
import matplotlib.pyplot as plt

from scipy.optimize import linear_sum_assignment
from sklearn.decomposition import FastICA

rng = np.random.default_rng(42)
n_samples = 3000

# Ba nguồn độc lập, có phân phối phi Gaussian khác nhau.
S = np.column_stack([
    rng.uniform(-1.0, 1.0, size=n_samples),
    rng.laplace(loc=0.0, scale=1.0, size=n_samples),
    rng.standard_t(df=5, size=n_samples),
])

# Center và đưa từng nguồn về phương sai đơn vị.
S = S - S.mean(axis=0, keepdims=True)
S = S / S.std(axis=0, keepdims=True)

# Mỗi hàng là một mẫu; mỗi cột là một nguồn.
A = np.array([
    [1.0, 1.0, 0.5],
    [0.5, 2.0, 1.0],
    [1.5, 1.0, 2.0],
])

# X = S @ A.T: ba cảm biến thu ba hỗn hợp.
X = S @ A.T
```

Ma trận trộn \(A\) có hạng đầy đủ trong ví dụ. Dữ liệu chưa thêm nhiễu để ta tập trung vào cơ chế nhận dạng; hệ thống thực tế thường khó hơn.

### 7.2. Fit FastICA

```python
ica = FastICA(
    n_components=3,
    algorithm="parallel",
    whiten="unit-variance",
    fun="logcosh",
    max_iter=1000,
    tol=1e-4,
    random_state=42,
)

S_est = ica.fit_transform(X)
X_reconstructed = ica.inverse_transform(S_est)

print("Converged iterations:", ica.n_iter_)
print("Reconstruction MSE:", np.mean((X - X_reconstructed) ** 2))
```

fit_transform ước lượng phép giải trộn và trả về các component. inverse_transform dùng phép trộn ước lượng để tái tạo dữ liệu quan sát. MSE tái tạo nhỏ cho thấy phép biến đổi tái tạo được \(X\), nhưng **không đủ chứng minh các nguồn đã được tách đúng**: một phép quay sai trong không gian nguồn cũng có thể tái tạo chính xác hỗn hợp.

### 7.3. Đánh giá khi biết nguồn thật

Do ICA không bảo đảm thứ tự và dấu, không thể so sánh trực tiếp cột thứ nhất của S với cột thứ nhất của S_est. Ta tính tương quan giữa mọi cặp nguồn thật và component ước lượng, sau đó tìm ghép cặp có tổng tương quan tuyệt đối lớn nhất.

```python
# Ma trận tương quan: hàng là nguồn thật, cột là component ước lượng.
corr = np.corrcoef(
    np.column_stack([S, S_est]),
    rowvar=False,
)[:3, 3:]

source_indices, component_indices = linear_sum_assignment(
    -np.abs(corr)
)

S_est_aligned = np.empty_like(S)

for source_idx, component_idx in zip(source_indices, component_indices):
    sign = 1.0 if corr[source_idx, component_idx] >= 0 else -1.0
    S_est_aligned[:, source_idx] = sign * S_est[:, component_idx]

matched_correlations = np.array([
    np.corrcoef(S[:, i], S_est_aligned[:, i])[0, 1]
    for i in range(S.shape[1])
])

print("Matched source correlations:", matched_correlations)
```

Với dữ liệu tổng hợp đã biết nguồn, tương quan tuyệt đối sau ghép cặp là một thước đo trực quan về khả năng khôi phục. Trong dữ liệu thực, thường không có nguồn thật để tính tương quan này; khi đó cần dùng nhiều bằng chứng như phụ thuộc còn lại, tính ổn định, kiến thức miền và hiệu quả của tác vụ downstream.

### 7.4. Xem tín hiệu trước và sau khi tách

```python
fig, axes = plt.subplots(3, 2, figsize=(12, 7), sharex=True)

for i in range(3):
    axes[i, 0].plot(S[:500, i])
    axes[i, 0].set_title("Nguồn thật " + str(i + 1))
    axes[i, 1].plot(S_est_aligned[:500, i])
    axes[i, 1].set_title("Nguồn ICA đã ghép " + str(i + 1))

axes[-1, 0].set_xlabel("Mẫu")
axes[-1, 1].set_xlabel("Mẫu")
plt.tight_layout()
plt.show()
```

Sau khi ghép cặp và căn dấu, các đường tín hiệu nên có hình dạng tương tự. Chúng có thể còn khác về scale hoặc sai số lấy mẫu. Khi làm việc với dữ liệu thật, không có biểu đồ nguồn thật để đối chiếu; hãy tránh diễn giải component chỉ dựa vào hình dạng.

## 8. Kiểm tra chất lượng tách nguồn trong dữ liệu thực

Khi không biết nguồn gốc thật, không có một metric đơn lẻ xác nhận ICA thành công. Có thể kết hợp các cách kiểm tra:

### 8.1. Độc lập còn lại giữa các component

- Tính tương quan để phát hiện phụ thuộc tuyến tính còn lại.
- Dùng scatter plot, mutual information hoặc kiểm định phụ thuộc phi tuyến để tìm cấu trúc còn lại.
- Kiểm tra phân phối biên, kurtosis hoặc negentropy.
- So sánh với các lần fit khác nhau.

Covariance gần ma trận đơn vị là điều mong đợi sau whitening, nhưng không chứng minh các component độc lập. Cần xem cả phụ thuộc bậc cao.

### 8.2. Độ ổn định

Fit ICA nhiều lần với seed hoặc đoạn dữ liệu khác nhau, sau đó ghép component theo tương quan tuyệt đối và căn dấu. Nếu các component thay đổi mạnh, có thể dữ liệu chưa đủ, giả định không phù hợp hoặc thuật toán chưa hội tụ ổn định.

### 8.3. Tính hợp lý theo miền

Với EEG, xem thời gian xuất hiện, phổ tần, bản đồ điện cực và dấu hiệu chớp mắt/cơ. Với audio, nghe tín hiệu đã tách và xem mức rò rỉ giữa nguồn. Với cảm biến, đối chiếu component với cơ chế vật lý và trạng thái vận hành.

### 8.4. Chất lượng tái tạo và tác vụ downstream

Sai số tái tạo nhỏ là cần thiết trong một số thiết kế nhưng không đủ để chứng minh độc lập. Nếu ICA dùng để tạo feature, đánh giá xem component có cải thiện dự đoán trên validation/test độc lập so với baseline hay không. Tất cả bước fit ICA phải nằm trong quy trình train của từng fold.

## 9. PCA, ICA và các phương pháp liên quan

| Phương pháp | Tìm cấu trúc gì? | Khi nên cân nhắc |
| --- | --- | --- |
| PCA | Hướng phương sai lớn, các thành phần không tương quan | Giảm chiều tổng quát, nén, khử nhiễu tuyến tính |
| ICA | Các thành phần độc lập trong mô hình trộn tuyến tính | Tách nguồn và tìm tín hiệu tiềm ẩn độc lập |
| NMF | Biểu diễn cộng không âm thành tích hai ma trận không âm | Dữ liệu không âm như cường độ, số đếm hoặc phổ |
| Factor Analysis | Biến tiềm ẩn giải thích covariance với nhiễu riêng | Mô hình hóa nhân tố và sai số đo |
| Sparse coding | Biểu diễn mẫu bằng ít nguyên tử trong từ điển | Tín hiệu có biểu diễn thưa |
| Autoencoder | Biểu diễn phi tuyến học bằng mạng nơ-ron | Dữ liệu lớn và cấu trúc phi tuyến phức tạp |

ICA không phải lựa chọn mặc định cho mọi bài toán giảm chiều. Nếu mục tiêu chỉ là nén dữ liệu hoặc giữ phương sai lớn, PCA thường đơn giản hơn. Nếu nguồn không độc lập hoặc cách trộn phi tuyến, cần cân nhắc mô hình khác.

## 10. Ứng dụng ICA trong pipeline học máy

ICA có thể được dùng để tạo các component làm feature cho một mô hình phân loại/hồi quy:

1. Chia train/validation/test theo đúng đơn vị quan sát.
2. Trong mỗi fold, fit ICA trên phần train của fold.
3. Transform fold validation bằng ICA đã fit.
4. Huấn luyện supervised estimator trên component.
5. Chọn số component và siêu tham số bằng cross-validation.
6. Đánh giá quy trình cuối trên test độc lập.

Không fit ICA một lần trên toàn bộ dữ liệu rồi mới cross-validation. Dù ICA không dùng nhãn, nó vẫn học cấu trúc phân phối từ cả validation/test; đó là leakage trong đánh giá.

Ví dụ khung pipeline:

```python
from sklearn.decomposition import FastICA
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

ica_classifier = Pipeline(steps=[
    ("scale", StandardScaler()),
    ("ica", FastICA(
        n_components=5,
        whiten="unit-variance",
        max_iter=1000,
        random_state=42,
    )),
    ("classifier", LogisticRegression(
        max_iter=2000,
        random_state=42,
    )),
])

# Cross-validation sẽ fit scaler và ICA lại bên trong từng fold.
```

Ví dụ này chỉ phù hợp khi số feature đủ lớn hơn hoặc bằng số component yêu cầu và dữ liệu không có NaN. Trong thực tế cần chọn n_components hợp lệ, xử lý missing trong pipeline và so sánh với baseline không có ICA. StandardScaler là bước tùy chọn khi các cảm biến có đơn vị/thang đo rất khác nhau; whitening bên trong FastICA vẫn được thực hiện.

## 11. Giới hạn và lỗi thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Coi không tương quan là độc lập | Bỏ qua phụ thuộc phi tuyến | Kiểm tra phụ thuộc bậc cao và kiến thức miền |
| Dùng ICA khi mọi nguồn đều Gaussian | Hướng nguồn không nhận dạng duy nhất | Kiểm tra giả định phi Gaussian; cân nhắc mô hình khác |
| Cho rằng ICA luôn tách được nhiều nguồn hơn cảm biến | Bài toán underdetermined thiếu thông tin | Giảm số nguồn hoặc bổ sung giả định/thuật toán chuyên biệt |
| So sánh component theo thứ tự cột | ICA có bất định hoán vị | Ghép component theo tương quan tuyệt đối hoặc tiêu chí miền |
| Coi dấu component là cố định | Dấu có thể đảo mà nghiệm vẫn tương đương | Căn dấu trước khi so sánh |
| Coi MSE tái tạo nhỏ là tách nguồn tốt | Nhiều phép quay sai vẫn tái tạo hỗn hợp | Đánh giá độc lập, ổn định và downstream |
| Bỏ qua outlier | Moment bậc cao nhạy với điểm cực trị | Kiểm tra nguồn gốc outlier và thử độ nhạy |
| Fit ICA trước khi chia tập | Thông tin validation/test đi vào phép biến đổi | Đặt ICA trong pipeline/CV |
| Giữ quá nhiều thành phần nhiễu | Whitening có thể không ổn định | Xem eigenvalue, số nguồn và kiểm tra độ bền |
| Diễn giải component chỉ từ một đồ thị | Có thể gán nhầm nguồn hoặc artifact | Kết hợp thời gian, phổ, kiến thức miền và kiểm chứng |

## 12. Bài tập thực hành

### Bài 1 — Phân biệt PCA và ICA

Một bộ dữ liệu có các thành phần PCA không tương quan, nhưng scatter plot giữa hai component cho thấy quan hệ phi tuyến.

**Yêu cầu:**

1. Vì sao không tương quan không chứng minh độc lập?
2. ICA có mục tiêu gì khác PCA?
3. Điều kiện nào của dữ liệu khiến ICA có cơ hội tìm ra các nguồn độc lập?

### Bài 2 — Kiểm tra khả năng nhận dạng

Có ba cảm biến và ba nguồn độc lập. Cả ba nguồn đều có phân phối Gaussian.

**Yêu cầu:**

1. Vì sao ICA cổ điển không thể xác định duy nhất ba nguồn?
2. Điều gì thay đổi nếu chỉ có một nguồn Gaussian còn hai nguồn phi Gaussian?
3. Vai trò của whitening trong tình huống này là gì?

### Bài 3 — Bất định hoán vị và dấu

Sau khi fit ICA, tương quan giữa nguồn thật và component ước lượng có ma trận:

\[
C=
\begin{bmatrix}
-0.95&0.10&0.02\\
0.03&0.91&0.12\\
0.08&-0.05&0.89
\end{bmatrix}.
\]

**Yêu cầu:**

1. Ghép từng nguồn thật với component nào?
2. Component đầu tiên cần xử lý dấu như thế nào?
3. Vì sao không nên so sánh source 1 với component 1 một cách mặc định?

### Bài 4 — Chẩn đoán kết quả

Một lần fit ICA có reconstruction MSE rất nhỏ, nhưng hai component có mutual information cao và kết quả thay đổi nhiều theo random seed.

**Yêu cầu:** Kết luận nào hợp lý? Đề xuất các bước kiểm tra tiếp theo.

### Bài 5 — Tránh leakage

Một nhóm fit FastICA trên toàn bộ dữ liệu trước khi chia train/test, sau đó dùng các component làm feature cho Logistic Regression.

**Yêu cầu:**

1. Vì sao đây là leakage dù ICA không sử dụng nhãn?
2. Tổ chức lại pipeline như thế nào?
3. Những chỉ số nào cần dùng để so sánh với baseline PCA hoặc không giảm chiều?

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1:**

1. Không tương quan chỉ cho biết covariance bằng 0. Phụ thuộc phi tuyến vẫn có thể tồn tại.
2. PCA tối đa hóa phương sai theo các hướng trực giao; ICA tìm các thành phần độc lập bằng cách khai thác cấu trúc phi Gaussian/bậc cao.
3. Dữ liệu cần phù hợp với mô hình trộn tuyến tính, có đủ cảm biến và các nguồn độc lập, nhiều nhất một nguồn Gaussian.

**Bài 2:**

1. Sau whitening, mọi phép quay trực giao của vector Gaussian vẫn có covariance đơn vị và các thành phần Gaussian không tương quan vẫn độc lập. Vì vậy không có hướng duy nhất để xác định nguồn.
2. Hai nguồn phi Gaussian cung cấp thông tin bậc cao giúp xác định các hướng độc lập; nghiệm vẫn có bất định thứ tự, dấu và scale.
3. Whitening loại bỏ tương quan bậc hai và chuẩn hóa covariance, giúp ICA tập trung tìm phép quay dựa trên tính phi Gaussian.

**Bài 3:**

1. Ghép source 1 với component 1, source 2 với component 2, source 3 với component 3 vì các trị tuyệt đối lớn nhất nằm trên đường chéo.
2. Tương quan \(-0,95\) cho thấy component 1 có dấu ngược; nhân component đó với \(-1\) khi so sánh.
3. ICA có thể hoán vị component tùy lần chạy; chỉ số cột không mang ý nghĩa cố định.

**Bài 4:** MSE nhỏ chỉ cho thấy dữ liệu quan sát được tái tạo, không chứng minh nguồn độc lập. Mutual information còn cao và kết quả thiếu ổn định là dấu hiệu cần điều tra. Kiểm tra giả định nguồn, số component, outlier, hội tụ, nhiều seed, độ ổn định theo đoạn dữ liệu và kiến thức miền; cân nhắc mô hình khác nếu giả định trộn không phù hợp.

**Bài 5:**

1. ICA đã học covariance/phân phối từ cả test; test không còn độc lập với quy trình biến đổi.
2. Đặt StandardScaler (nếu cần), FastICA và Logistic Regression trong một Pipeline rồi đánh giá bằng cross-validation trên train; cuối cùng fit quy trình đã chọn trên train và đánh giá test một lần.
3. So sánh metric gắn với mục tiêu như ROC-AUC/AP, log loss/Brier, MAE/RMSE; kiểm tra calibration, độ ổn định, chi phí và hiệu năng theo nhóm. Với bài toán tách nguồn, cần metric riêng hoặc nguồn chuẩn nếu có.

</details>

## 13. Bảng kiểm khi sử dụng ICA

- [ ] Đã xác định rõ các cột quan sát là cảm biến của cùng một hệ trộn.
- [ ] Mô hình trộn tuyến tính/tức thời là giả định hợp lý.
- [ ] Số cảm biến và hạng ma trận đủ để nhận dạng số nguồn dự kiến.
- [ ] Các nguồn có cơ sở để được xem là độc lập và nhiều nhất một nguồn Gaussian.
- [ ] Đã kiểm tra missing, outlier, covariance và eigenvalue.
- [ ] Đã centering và chọn số component có cơ sở.
- [ ] Đã whitening ổn định và hiểu rằng whitening chưa phải tách nguồn.
- [ ] Đã kiểm tra hội tụ và thử nhiều seed.
- [ ] Đã căn chỉnh hoán vị/dấu khi so sánh các lần fit.
- [ ] Không dùng reconstruction error đơn độc làm bằng chứng ICA thành công.
- [ ] Đã đánh giá độc lập còn lại và tính hợp lý theo miền.
- [ ] Nếu dùng làm feature, ICA được fit trong pipeline/CV của train.
- [ ] Test được giữ độc lập đến bước đánh giá cuối.
- [ ] Đã so sánh với PCA hoặc baseline phù hợp và ghi rõ giới hạn.

**Ghi nhớ:** ICA tìm các thành phần độc lập trong mô hình trộn tuyến tính bằng cách khai thác tính phi Gaussian sau khi centering và whitening. Nghiệm có bất định về thứ tự, dấu và scale; các nguồn cần đủ độc lập, nhiều nhất một nguồn Gaussian và số cảm biến phải đủ để nhận dạng. Hãy đánh giá bằng tính độc lập, độ ổn định, kiến thức miền và hiệu quả ngoài mẫu, không chỉ bằng sai số tái tạo.

