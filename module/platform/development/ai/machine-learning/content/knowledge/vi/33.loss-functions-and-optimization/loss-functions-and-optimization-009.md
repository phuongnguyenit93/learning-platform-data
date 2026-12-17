# Tác động của scaling và conditioning đến quá trình tối ưu

## Mục tiêu bài học

Trong **AI_MACHINE_LEARNING**, ta chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển; sau đó phân tích sai số và khả năng khái quát hóa. Khi huấn luyện mô hình bằng tối ưu số, thang đo của đặc trưng ảnh hưởng trực tiếp đến hình dạng hàm mất mát, gradient và tốc độ hội tụ.

Ví dụ, một mô hình hồi quy có hai đặc trưng: tuổi tính theo năm và thu nhập tính theo đồng. Chỉ riêng khác biệt đơn vị có thể khiến độ cong của hàm mất mát theo hai hướng tham số rất khác nhau. Gradient descent khi đó phải chọn learning rate đủ nhỏ để không dao động theo hướng có độ cong lớn, khiến tiến triển theo hướng còn lại rất chậm.

Bài học này giải thích feature scaling, conditioning và condition number; liên hệ chúng với gradient descent, learning rate và regularization; sau đó hướng dẫn chọn scaler và xây dựng pipeline tránh data leakage.

Sau bài học, bạn có thể:

1. Phân biệt scaling, normalization và các phép biến đổi phân phối.
2. Giải thích vì sao thang đo đặc trưng làm thay đổi hình học của hàm mất mát.
3. Định nghĩa condition number qua trị riêng hoặc singular value.
4. Mô tả ảnh hưởng của conditioning đến gradient descent và learning rate.
5. Chọn StandardScaler, MinMaxScaler, RobustScaler hoặc MaxAbsScaler theo dữ liệu.
6. Hiểu mối liên hệ giữa scaling, regularization và khả năng diễn giải hệ số.
7. Nhận biết trường hợp scaling không giải quyết được đa cộng tuyến.
8. Dùng Pipeline để fit preprocessing chỉ trên tập train và so sánh hội tụ.

## 1. Scaling là gì?

### 1.1. Đặc trưng có đơn vị khác nhau

Một bảng dữ liệu có thể chứa:

- Tuổi: khoảng 18 đến 90 năm.
- Thu nhập: vài triệu đến hàng trăm triệu đồng.
- Số lần truy cập: từ 0 đến hàng nghìn.
- Tỷ lệ chuyển đổi: từ 0 đến 1.
- Khoảng cách: mét hoặc kilomet.

Nếu đưa trực tiếp các cột vào một mô hình nhạy với thang đo, độ lớn số học của từng đặc trưng có thể chi phối khoảng cách, gradient hoặc mức phạt. Mô hình có thể cần nhiều bước tối ưu hơn và hệ số trở nên khó so sánh.

### 1.2. Feature scaling

Feature scaling biến đổi từng cột đặc trưng để chúng có thang đo thuận tiện hơn cho thuật toán. Hai cách phổ biến:

**Standardization**:

\[
z_{ij}=\frac{x_{ij}-\mu_j}{\sigma_j},
\]

trong đó \(\mu_j\) và \(\sigma_j\) là trung bình và độ lệch chuẩn của đặc trưng j được ước lượng trên tập huấn luyện.

Sau phép biến đổi, mỗi đặc trưng thường có trung bình gần 0 và độ lệch chuẩn gần 1 trên dữ liệu đã fit scaler.

**Min-max scaling**:

\[
x'_{ij}=\frac{x_{ij}-x_j^{min}}
{x_j^{max}-x_j^{min}}.
\]

Với min và max được lấy từ train, các giá trị train nằm trong khoảng [0,1]. Giá trị mới ngoài khoảng min/max của train có thể nằm ngoài [0,1]; scaler không tự động cắt chúng về biên.

### 1.3. Scaling không đồng nghĩa với làm dữ liệu chuẩn

StandardScaler không biến phân phối thành phân phối chuẩn. Nó chỉ dịch chuyển và chia theo độ lệch chuẩn. Một đặc trưng lệch mạnh hoặc có nhiều ngoại lệ vẫn có thể lệch sau standardization.

Các phép log, Box-Cox hoặc Yeo-Johnson thay đổi hình dạng phân phối và quan hệ giữa các giá trị; chúng là biến đổi đặc trưng, không chỉ là đổi đơn vị. Cần chọn dựa trên ý nghĩa dữ liệu và kiểm tra trên train.

### 1.4. Scaling khác normalization theo mẫu

Trong một số thư viện, Normalizer chuẩn hóa từng hàng vector về độ dài 1, thường dùng L1 hoặc L2. Feature scaling thường biến đổi từng cột dựa trên thống kê của cột đó.

Hai phép này có mục đích khác nhau:

- Scaling theo cột giữ ý nghĩa tương đối của từng đặc trưng nhưng đổi đơn vị.
- Normalization theo hàng thay đổi độ lớn tổng thể của từng mẫu, hữu ích trong một số bài toán văn bản hoặc cosine similarity.

Không nên dùng hai khái niệm thay thế cho nhau.

## 2. Vì sao thang đo ảnh hưởng đến tối ưu?

### 2.1. Hình học của hồi quy tuyến tính

Với ma trận đặc trưng \(X\), vector tham số \(w\) và target \(y\), hàm mất mát bình phương tối thiểu:

\[
J(w)=\frac{1}{2n}\|Xw-y\|_2^2.
\]

Gradient:

\[
\nabla J(w)=\frac{1}{n}X^\mathsf{T}(Xw-y).
\]

Hessian:

\[
H=\nabla^2J(w)=\frac{1}{n}X^\mathsf{T}X.
\]

Hessian mô tả độ cong của hàm mất mát theo các hướng trong không gian tham số.

Nếu một cột X có giá trị lớn hơn cột khác nhiều bậc độ lớn, các phần tử của \(X^\mathsf{T}X\) có thể chênh lệch mạnh. Độ cong theo các hướng tham số vì thế không đồng đều.

### 2.2. Đường đồng mức bị kéo dài

Khi các trị riêng của Hessian khác nhau nhiều, đường đồng mức của hàm mất mát có dạng elip dài và hẹp. Gradient luôn vuông góc với đường đồng mức tại vị trí hiện tại, nên gradient descent có thể đi ziczac qua thung lũng hẹp.

Scaling thích hợp có thể làm đường đồng mức bớt kéo dài do chênh lệch đơn vị, giúp bước tối ưu tiến thẳng hơn. Đây là minh họa khái niệm; hình dạng thực tế còn phụ thuộc tương quan giữa các cột.

### 2.3. Learning rate bị ràng buộc bởi độ cong lớn nhất

Với hàm lồi trơn có Hessian trị riêng lớn nhất là \(L\), gradient descent cần learning rate đủ nhỏ để ổn định. Nếu bước quá lớn theo hướng độ cong cao, loss có thể dao động hoặc phân kỳ.

Nhưng nếu learning rate nhỏ để an toàn theo hướng có độ cong lớn nhất, các hướng có độ cong rất nhỏ lại tiến triển chậm. Đây là một lý do conditioning kém làm tối ưu mất nhiều vòng lặp.

## 3. Condition number

### 3.1. Định nghĩa qua trị riêng

Với Hessian đối xứng xác định dương, gọi trị riêng lớn nhất là \(\lambda_{max}\) và nhỏ nhất là \(\lambda_{min}>0\). Condition number theo chuẩn 2:

\[
\kappa(H)=\frac{\lambda_{max}(H)}
{\lambda_{min}(H)}.
\]

Condition number càng lớn, bài toán càng nhạy với sai số số học và các hướng độ cong càng chênh lệch. Nếu Hessian suy biến, \(\lambda_{min}=0\) và condition number là vô hạn.

### 3.2. Liên hệ với ma trận đặc trưng

Với least squares:

\[
H=\frac{X^\mathsf{T}X}{n}.
\]

Nếu X có hạng cột đầy đủ, singular values của X là \(\sigma_{max}\) và \(\sigma_{min}\), thì:

\[
\kappa(H)=
\frac{\sigma_{max}^2}{\sigma_{min}^2}
=\kappa_2(X)^2.
\]

Do đó, ma trận đặc trưng có condition number lớn có thể làm Hessian của least squares có condition number lớn hơn nữa theo bình phương.

Nếu số cột lớn hơn số hàng hoặc các cột phụ thuộc tuyến tính chính xác, X không có hạng cột đầy đủ và Hessian có thể suy biến.

### 3.3. Condition number không chỉ do đơn vị đo

Chênh lệch đơn vị là một nguyên nhân thường gặp, nhưng không phải nguyên nhân duy nhất. Hai đặc trưng có tương quan gần hoàn hảo có thể khiến một hướng trong không gian tham số rất yếu, dù cả hai cột đã được standardize về độ lệch chuẩn 1.

Vì vậy:

- Scaling xử lý chênh lệch thang đo biên.
- Centering có thể giảm tương quan với intercept.
- Scaling không tự loại bỏ đa cộng tuyến.
- Whitening hoặc biến đổi cơ sở có thể thay đổi tương quan, nhưng cũng thay đổi cách diễn giải và có thể khuếch đại nhiễu ở hướng phương sai nhỏ.

### 3.4. Ví dụ hai đặc trưng tương quan

Giả sử \(x_2\approx 2x_1\). Sau standardization, cả hai có trung bình gần 0 và độ lệch chuẩn gần 1, nhưng chúng vẫn gần như mang cùng thông tin. Một tổ hợp tham số có thể tăng \(w_1\) và giảm \(w_2\) mà dự đoán thay đổi rất ít.

Hướng tham số gần như không ảnh hưởng dự đoán tạo ra trị riêng nhỏ của Hessian, khiến condition number vẫn cao. Đây là vấn đề cấu trúc thông tin, không thể giải quyết chỉ bằng đổi đơn vị.

## 4. Conditioning ảnh hưởng đến gradient descent

### 4.1. Tốc độ hội tụ của hàm bậc hai

Với hàm bậc hai lồi mạnh có Hessian trị riêng trong khoảng \([\mu,L]\), condition number là:

\[
\kappa=\frac{L}{\mu}.
\]

Với gradient descent và learning rate cố định phù hợp, tốc độ hội tụ phụ thuộc vào tỷ lệ giữa trị riêng lớn nhất và nhỏ nhất. Một hệ số co thường gặp với bước tối ưu cho hàm bậc hai là:

\[
\rho=\frac{\kappa-1}{\kappa+1}.
\]

Khi \(\kappa\) gần 1, \(\rho\) nhỏ và hội tụ nhanh. Khi \(\kappa\) rất lớn, \(\rho\) gần 1, nghĩa là sai số giảm chậm qua từng vòng lặp.

Với lựa chọn learning rate \(1/L\), chặn hội tụ theo hướng mạnh lồi thường có dạng phụ thuộc \(1-\mu/L=1-1/\kappa\). Các công thức này mô tả hàm bậc hai lồi mạnh; mạng neural phi lồi có động lực phức tạp hơn, nhưng conditioning vẫn là khái niệm hữu ích để hiểu độ nhạy tối ưu.

### 4.2. Ví dụ trực giác về learning rate

Giả sử hướng thứ nhất có độ cong 1000, hướng thứ hai có độ cong 0,01. Để ổn định theo hướng thứ nhất, bước đi phải nhỏ. Nhưng cùng bước đó làm hướng thứ hai tiến rất ít.

Nếu scaling làm độ cong các hướng cân bằng hơn, ta có thể dùng learning rate hữu ích hơn mà không làm loss dao động quá mạnh.

### 4.3. Gradient descent, SGD và mini-batch

Scaling có thể giúp:

- Giảm chênh lệch độ lớn gradient giữa các tọa độ.
- Làm learning rate ít bị chi phối bởi một đặc trưng có đơn vị lớn.
- Cải thiện điều kiện cho các thuật toán tối ưu dựa trên gradient.
- Giúp các tiêu chí dừng dựa trên loss/gradient dễ hoạt động hơn.

SGD và mini-batch SGD còn chịu nhiễu do lấy mẫu. Scaling không loại bỏ nhiễu gradient, nhưng có thể giảm vấn đề do hình học xấu của hàm mục tiêu.

Các optimizer thích nghi như Adam điều chỉnh bước theo từng tọa độ, nhưng không làm cho scaling trở nên vô ích. Đặc trưng có thang đo hợp lý vẫn hỗ trợ khởi tạo, ổn định số học và điều chỉnh learning rate.

## 5. Các phương pháp scaling thường dùng

### 5.1. StandardScaler

Biến đổi:

\[
x'=\frac{x-\mu_{train}}{\sigma_{train}}.
\]

Phù hợp làm lựa chọn khởi đầu cho:

- Logistic Regression và Linear Regression có regularization.
- SVM, đặc biệt RBF kernel.
- k-nearest neighbors.
- PCA và các thuật toán dựa trên khoảng cách.
- Neural network dùng gradient-based optimization.

StandardScaler nhạy với outlier vì mean và standard deviation bị ảnh hưởng bởi giá trị cực trị. Nếu phân phối có đuôi dài, cần xem xét RobustScaler hoặc biến đổi khác.

### 5.2. MinMaxScaler

Biến đổi một cột về khoảng định trước, thường [0,1]:

\[
x'=\frac{x-x_{min,train}}
{x_{max,train}-x_{min,train}}.
\]

Hữu ích khi cần phạm vi đầu vào cố định hoặc một số mô hình nhạy với biên độ. Tuy nhiên, outlier trong train có thể kéo giãn khoảng, làm phần lớn giá trị dồn sát nhau. Giá trị test vượt min/max train có thể ra ngoài [0,1].

### 5.3. RobustScaler

RobustScaler dùng median và khoảng tứ phân vị:

\[
x'=\frac{x-\operatorname{median}_{train}(x)}
{Q_{0.75,train}(x)-Q_{0.25,train}(x)}.
\]

Phù hợp khi đặc trưng có outlier hoặc phân phối lệch. Nó giảm ảnh hưởng của một số giá trị cực trị đến tham số scale, nhưng không loại bỏ outlier và cũng không làm phân phối trở thành chuẩn.

Nếu IQR bằng 0, cần xem cột gần như hằng hoặc dữ liệu rời rạc; phép scale cần xử lý an toàn theo thư viện.

### 5.4. MaxAbsScaler

MaxAbsScaler chia mỗi cột cho giá trị tuyệt đối lớn nhất trong train:

\[
x'=\frac{x}{\max_{train}|x|}.
\]

Phương pháp này giữ số 0 và không center dữ liệu, nên phù hợp với ma trận sparse như bag-of-words hoặc one-hot ở một số pipeline. Nó vẫn nhạy với outlier lớn vì max bị chi phối bởi cực trị.

### 5.5. Chọn scaler theo dữ liệu

| Tình huống | Lựa chọn khởi đầu | Lưu ý |
|---|---|---|
| Đặc trưng liên tục, không có outlier lớn | StandardScaler | Dễ diễn giải theo độ lệch chuẩn |
| Cần miền [0,1] | MinMaxScaler | Kiểm tra outlier và giá trị mới ngoài biên |
| Có outlier hoặc đuôi dài | RobustScaler | Không tự sửa lỗi dữ liệu |
| Ma trận sparse, cần giữ số 0 | MaxAbsScaler hoặc StandardScaler không center | Tránh làm mất sparsity |
| Dữ liệu văn bản theo vector đếm | MaxAbsScaler hoặc chuẩn hóa vector | Chọn theo mô hình và biểu diễn |

Không có scaler tốt nhất cho mọi bài toán. Hãy so sánh trên validation bằng cùng giao thức và kiểm tra cả chất lượng dự báo lẫn độ ổn định tối ưu.

## 6. Scaling và các loại mô hình

### 6.1. Mô hình nhạy với thang đo

Scaling thường quan trọng với:

- Linear/Logistic Regression khi dùng gradient descent hoặc regularization.
- SVM vì margin và kernel phụ thuộc khoảng cách.
- k-NN vì khoảng cách giữa các đặc trưng được cộng lại.
- K-means và các thuật toán clustering dựa trên khoảng cách.
- PCA vì phương sai lớn có thể chi phối thành phần chính.
- Neural network vì gradient và khởi tạo phụ thuộc độ lớn đầu vào.

Nếu một cột có đơn vị lớn, khoảng cách Euclidean có thể bị cột đó chi phối dù nó không quan trọng hơn về mặt nghiệp vụ.

### 6.2. Mô hình cây thường ít nhạy với scaling

Decision Tree, Random Forest và Gradient Boosted Trees thường chia theo ngưỡng của từng đặc trưng. Phép biến đổi đơn điệu theo từng cột thường giữ thứ tự mẫu và có thể giữ các phép chia tương đương.

Vì vậy, scaling thường không cần thiết cho cây. Dù vậy, xử lý missing, outlier và leakage vẫn quan trọng; scaling không phải thay thế cho các bước đó.

### 6.3. Đặc trưng nhị phân và one-hot

Các cột one-hot 0/1 có thể được giữ nguyên trong nhiều pipeline. Nếu scale chúng cùng đặc trưng liên tục, độ lớn và mức phạt của hệ số thay đổi. Quyết định phụ thuộc mục tiêu và cách regularization.

Không scale mã định danh số như customer_id hoặc product_id như thể khoảng cách giữa các ID có ý nghĩa. Nếu ID là danh mục, hãy dùng cách mã hóa phù hợp.

### 6.4. Dữ liệu sparse

Centering ma trận sparse thường biến các số 0 thành giá trị khác 0 và làm ma trận mất tính thưa, tốn bộ nhớ. Với StandardScaler, có thể dùng `with_mean=False`; hoặc cân nhắc MaxAbsScaler.

## 7. Scaling, regularization và hệ số mô hình

### 7.1. Vì sao scaling ảnh hưởng đến regularization?

Ridge Regression tối thiểu hóa:

\[
J(w)=\frac{1}{2n}\|Xw-y\|_2^2
+\frac{\lambda}{2}\|w\|_2^2.
\]

Lasso dùng penalty L1:

\[
J(w)=\frac{1}{2n}\|Xw-y\|_2^2
+\lambda\|w\|_1.
\]

Penalty tác động trực tiếp lên độ lớn hệ số. Nếu hai đặc trưng đo cùng một khái niệm nhưng khác đơn vị, hệ số của chúng có thang số khác nhau. Không scale có thể khiến penalty áp đặt mức co rút không tương đương giữa các đặc trưng.

### 7.2. Chuẩn hóa trước mô hình có penalty

Standardize các đặc trưng liên tục trước Ridge, Lasso hoặc Logistic Regression có regularization giúp penalty so sánh hệ số theo cùng thang biến thiên. Intercept thường không bị phạt.

Sau khi fit trên dữ liệu đã scale, hệ số trong không gian chuẩn hóa biểu thị thay đổi dự đoán theo một độ lệch chuẩn của đặc trưng. Muốn diễn giải theo đơn vị gốc, cần quy đổi hệ số và intercept ngược lại.

### 7.3. Scaling không thay thế chọn lambda

Dù đã scale, cần chọn \(\lambda\) bằng validation hoặc cross-validation. Scaling làm thay đổi ý nghĩa của penalty theo đơn vị, nên giá trị lambda tối ưu trước và sau scaling có thể khác.

Nếu so sánh pipeline, hãy đặt scaler và mô hình regularized trong cùng Pipeline để mỗi fold chỉ fit scaler trên phần train của fold đó.

## 8. Giới hạn: đa cộng tuyến và whitening

### 8.1. Scaling không loại bỏ tương quan

StandardScaler làm các cột có scale tương đương nhưng không buộc chúng độc lập. Nếu hai cột tương quan gần 1 hoặc -1, ma trận \(X^\mathsf{T}X\) vẫn có thể có trị riêng rất nhỏ.

Các cách xử lý bổ sung:

- Loại hoặc gộp đặc trưng trùng thông tin dựa trên hiểu biết miền.
- Dùng Ridge để ổn định nghiệm.
- Dùng PCA hoặc phương pháp giảm chiều nếu phù hợp mục tiêu.
- Thu thập thêm dữ liệu hoặc thiết kế đặc trưng ít phụ thuộc hơn.

### 8.2. Whitening

Whitening biến đổi vector đặc trưng để covariance gần ma trận đơn vị:

\[
X_{white}=X_c\Sigma^{-1/2},
\]

trong đó \(X_c\) là dữ liệu đã center và \(\Sigma\) là covariance. Whitening có thể làm các hướng phương sai cân bằng hơn, nhưng cần ước lượng covariance ổn định.

Nếu có trị riêng rất nhỏ, phép nhân với nghịch đảo căn bậc hai có thể khuếch đại nhiễu. Thực tế thường cần regularization hoặc cắt bớt thành phần có phương sai rất nhỏ.

Whitening cũng trộn các đặc trưng gốc, làm giảm khả năng diễn giải theo từng cột. Nó không phải bước mặc định cho mọi mô hình.

### 8.3. Ridge cải thiện conditioning

Với Ridge, Hessian của phần quadratic có dạng:

\[
H_{ridge}=\frac{X^\mathsf{T}X}{n}+\lambda I.
\]

Nếu các trị riêng của \(X^\mathsf{T}X/n\) là \(\lambda_i\), trị riêng mới là \(\lambda_i+\lambda\). Khi \(\lambda>0\), trị riêng nhỏ được nâng lên, giúp giảm condition number và ổn định nghiệm.

Đổi lại, regularization tạo bias và thay đổi bài toán tối ưu. Cần chọn lambda phù hợp trên validation.

## 9. Quy trình scaling không gây data leakage

### 9.1. Fit scaler trên train

Các thống kê như mean, standard deviation, min, max, median và quantile phải được học từ tập train. Sau đó dùng đúng thống kê đó để transform validation/test.

Sai lầm thường gặp là scale toàn bộ X trước khi chia train/test. Khi đó thông tin phân phối của test đã ảnh hưởng đến phép biến đổi train.

### 9.2. Dùng Pipeline

Pipeline đảm bảo scaler được fit trong mỗi lần fit mô hình. Khi dùng cross-validation, mỗi fold sẽ học thống kê scaler từ phần train của fold đó.

### 9.3. Chia dữ liệu theo bài toán

- Dữ liệu độc lập và cùng phân phối: có thể dùng train/validation/test ngẫu nhiên có phân tầng.
- Dữ liệu theo nhóm: dùng group split để tránh cùng một entity xuất hiện ở cả train và test khi mục tiêu là tổng quát hóa sang nhóm mới.
- Dữ liệu thời gian: dùng chronological split hoặc rolling-origin; scaler chỉ fit trên quá khứ tại mỗi forecast origin.

### 9.4. Scaling target

Trong hồi quy, đôi khi target có thang rất lớn hoặc nhiều đầu ra có đơn vị khác nhau. Có thể scale y để ổn định tối ưu, nhưng phải:

- Fit phép biến đổi target chỉ trên y_train.
- Dùng phép inverse transform trước khi báo cáo metric theo đơn vị gốc.
- Không nhầm scaling target với scaling feature.

`TransformedTargetRegressor` trong scikit-learn có thể gói phép biến đổi target cùng estimator. Khi đánh giá, metric nên được tính trên thang đo mà người dùng nghiệp vụ cần diễn giải.

## 10. Thực hành Python: đo conditioning và hội tụ

### 10.1. Tạo dữ liệu có thang đo khác biệt

Ta tạo bài toán hồi quy với các cột có đơn vị chênh lệch nhiều bậc. Sau khi chia dữ liệu, scaler chỉ được fit trên train:

```python
import numpy as np
from sklearn.datasets import make_regression
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

X_base, y = make_regression(
    n_samples=3000,
    n_features=8,
    n_informative=8,
    noise=10.0,
    random_state=17,
)

unit_scales = np.array([1, 10, 100, 1000, 0.1, 5, 50, 500])
X = X_base * unit_scales

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    random_state=23,
)

scaler = StandardScaler()
X_train_scaled = scaler.fit_transform(X_train)
X_test_scaled = scaler.transform(X_test)
```

Không fit scaler trên X trước khi chia. Trong ví dụ, X_test chỉ được transform bằng thống kê đã học từ X_train.

### 10.2. Tính condition number của Hessian

Với objective bình phương tối thiểu không có intercept:

\[
J(w)=\frac{1}{2n}\|Xw-y\|^2,
\qquad H=\frac{X^\mathsf{T}X}{n}.
\]

Ta tính condition number của Hessian trước và sau scaling:

```python
def hessian_condition_number(X_matrix):
    hessian = X_matrix.T @ X_matrix / len(X_matrix)
    eigenvalues = np.linalg.eigvalsh(hessian)
    smallest = eigenvalues.min()
    largest = eigenvalues.max()
    if smallest <= 0:
        return np.inf
    return largest / smallest

condition_raw = hessian_condition_number(X_train)
condition_scaled = hessian_condition_number(X_train_scaled)

print("Condition number before scaling:", condition_raw)
print("Condition number after scaling:", condition_scaled)
```

Kết quả cụ thể phụ thuộc dữ liệu ngẫu nhiên. Nếu các cột độc lập và khác biệt chủ yếu do đơn vị, condition number thường giảm đáng kể sau standardization. Nếu các cột tương quan mạnh, condition number vẫn có thể cao.

### 10.3. So sánh gradient descent với learning rate theo L

Với Hessian H, trị riêng lớn nhất L là Lipschitz constant của gradient cho hàm quadratic này. Ta dùng learning rate \(1/L\) cho từng biểu diễn dữ liệu:

```python
def gradient_descent_least_squares(X_matrix, target, steps=2000):
    n_samples, n_features = X_matrix.shape
    hessian = X_matrix.T @ X_matrix / n_samples
    rhs = X_matrix.T @ target / n_samples
    largest_eigenvalue = np.linalg.eigvalsh(hessian).max()
    learning_rate = 1.0 / largest_eigenvalue

    weights = np.zeros(n_features)
    losses = []

    for _ in range(steps):
        gradient = hessian @ weights - rhs
        weights -= learning_rate * gradient
        residual = X_matrix @ weights - target
        losses.append(0.5 * np.mean(residual ** 2))

    return weights, np.asarray(losses), learning_rate

raw_weights, raw_losses, raw_lr = gradient_descent_least_squares(
    X_train, y_train
)
scaled_weights, scaled_losses, scaled_lr = gradient_descent_least_squares(
    X_train_scaled, y_train
)

print("Raw learning rate:", raw_lr)
print("Scaled learning rate:", scaled_lr)
print("Raw final train loss:", raw_losses[-1])
print("Scaled final train loss:", scaled_losses[-1])
```

Hai learning rate khác nhau vì L của hai cách biểu diễn khác nhau. Với conditioning tốt hơn, các hướng tham số thường tiến triển cân bằng hơn và loss có thể giảm nhanh hơn trong cùng số bước.

### 10.4. So sánh mô hình với Pipeline

Ta so sánh Ridge có và không scaling. Pipeline đảm bảo scaler chỉ fit trên phần dữ liệu huấn luyện:

```python
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.metrics import mean_squared_error

ridge_raw = Ridge(alpha=1.0)
ridge_scaled = make_pipeline(
    StandardScaler(),
    Ridge(alpha=1.0),
)

ridge_raw.fit(X_train, y_train)
ridge_scaled.fit(X_train, y_train)

pred_raw = ridge_raw.predict(X_test)
pred_scaled = ridge_scaled.predict(X_test)

rmse_raw = mean_squared_error(y_test, pred_raw) ** 0.5
rmse_scaled = mean_squared_error(y_test, pred_scaled) ** 0.5

print("Ridge without scaling RMSE:", rmse_raw)
print("Ridge with scaling RMSE:", rmse_scaled)
```

Vì alpha cố định nhưng thang hệ số bị thay đổi, hai Ridge ở đây là hai bài toán regularization khác nhau. So sánh này minh họa ảnh hưởng tổng hợp của scaling và penalty. Muốn so sánh mô hình công bằng hơn, cần chọn alpha riêng bằng cross-validation cho từng pipeline, với cùng folds và cùng ngân sách tuning.

## 11. Phân tích kết quả và chẩn đoán

### 11.1. Dấu hiệu conditioning kém

- Loss giảm chậm dù gradient descent đã chạy nhiều vòng.
- Learning rate lớn gây dao động hoặc phân kỳ.
- Learning rate nhỏ ổn định nhưng tiến triển rất chậm.
- Tham số thay đổi mạnh theo nhiễu nhỏ hoặc thay đổi dữ liệu.
- Ma trận Hessian có trị riêng rất chênh lệch hoặc gần suy biến.

Các dấu hiệu này không chỉ ra scaling là nguyên nhân duy nhất. Cần kiểm tra đa cộng tuyến, feature engineering, regularization và chất lượng dữ liệu.

### 11.2. Theo dõi loss theo iteration

Vẽ loss train theo số bước để quan sát tốc độ hội tụ. Khi so sánh:

- Dùng cùng hàm loss và cùng tập train.
- Ghi learning rate và optimizer.
- Ghi số epoch/iteration và batch size.
- Nếu learning rate khác nhau, giải thích quy tắc chọn.
- Theo dõi validation loss để phát hiện overfitting.

Không so sánh chỉ bằng số vòng lặp nếu mỗi bước có chi phí tính toán khác nhau đáng kể.

### 11.3. Condition number và khả năng khái quát hóa

Condition number mô tả tính chất số học và độ nhạy của bài toán tối ưu, không phải metric tổng quát hóa. Condition number thấp không bảo đảm test score cao; mô hình vẫn có thể thiếu đặc trưng, sai giả định hoặc overfit.

Scaling có thể giúp tối ưu tìm nghiệm nhanh và ổn định hơn, nhưng không tự tạo thêm thông tin dự báo. Cần đánh giá riêng:

- Tốc độ hội tụ.
- Chất lượng train/validation/test.
- Độ ổn định hệ số.
- Độ nhạy với seed và dữ liệu.

## 12. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Scale trước khi chia train/test | Leakage từ test vào thống kê scaler | Fit scaler trên train |
| Cho rằng StandardScaler tạo phân phối chuẩn | Hiểu sai phép biến đổi | Phân biệt scaling và distribution transform |
| Dùng MinMax khi có outlier rất lớn mà không kiểm tra | Phần lớn dữ liệu bị dồn vào khoảng hẹp | Thử RobustScaler hoặc xử lý nguyên nhân outlier |
| Nghĩ scaling loại bỏ đa cộng tuyến | Condition number vẫn cao | Kiểm tra tương quan, singular values, Ridge hoặc giảm chiều |
| Scale mã định danh số | Tạo quan hệ khoảng cách giả | Mã hóa biến danh mục phù hợp |
| Center ma trận sparse | Tốn bộ nhớ, mất sparsity | Dùng with_mean=False hoặc MaxAbsScaler |
| So sánh Ridge cùng alpha trước/sau scaling | Penalty không còn tương đương | Tuning alpha riêng trong cùng CV |
| Bỏ qua target scaling | Metric sai đơn vị hoặc inverse transform thiếu | Tính metric trên thang gốc |
| Cho rằng cây quyết định cần scaling | Thêm bước không cần thiết | Chọn preprocessing theo thuật toán |
| Dùng condition number làm metric chất lượng mô hình | Nhầm conditioning với generalization | Đánh giá test score riêng |

## 13. Bài tập tự luyện

**Bài 1 — Scaling.** Một mô hình k-NN dùng hai đặc trưng: tuổi từ 18 đến 80 và thu nhập từ 5.000.000 đến 200.000.000. Vì sao khoảng cách Euclidean có thể bị thu nhập chi phối?

**Bài 2 — Standardization.** Viết công thức StandardScaler và giải thích vì sao mean, standard deviation phải được fit trên train.

**Bài 3 — Condition number.** Hessian có trị riêng lớn nhất 100 và nhỏ nhất 0,1. Tính condition number và giải thích ý nghĩa.

**Bài 4 — Gradient descent.** Vì sao một learning rate đủ nhỏ để ổn định theo hướng có độ cong lớn có thể khiến tối ưu rất chậm theo hướng có độ cong nhỏ?

**Bài 5 — Scaling và đa cộng tuyến.** Hai đặc trưng có tương quan gần 1. Sau khi standardize, vì sao condition number vẫn có thể lớn?

**Bài 6 — Chọn scaler.** Một cột có nhiều ngoại lệ thật và phân phối lệch. So sánh lý do thử StandardScaler và RobustScaler.

**Bài 7 — Sparse data.** Vì sao center một ma trận bag-of-words có thể làm tăng mạnh bộ nhớ? Nêu một lựa chọn thay thế.

**Bài 8 — Regularization.** Vì sao cần scale đặc trưng trước Ridge hoặc Lasso khi các cột có đơn vị khác nhau?

**Bài 9 — Pipeline.** Một nhóm dùng StandardScaler.fit_transform trên toàn bộ X rồi mới cross-validation. Lỗi ở đâu và sửa thế nào?

**Bài 10 — Chẩn đoán.** Sau scaling, condition number giảm mạnh nhưng test RMSE không cải thiện. Có mâu thuẫn không? Nêu hai nguyên nhân có thể.

<details>
<summary>Gợi ý đáp án — mở sau khi tự giải</summary>

1. Chênh lệch số học của thu nhập lớn hơn nhiều nên bình phương khoảng cách theo cột thu nhập có thể lấn át đóng góp của tuổi.
2. \(z=(x-\mu_{train})/\sigma_{train}\). Chỉ fit trên train để không dùng thông tin phân phối của validation/test trong preprocessing.
3. \(\kappa=100/0,1=1000\). Độ cong theo các hướng chênh lệch mạnh, bài toán có thể nhạy và gradient descent hội tụ chậm.
4. Bước phải nhỏ để không vượt quá vùng ổn định của hướng cong lớn; cùng bước đó tạo thay đổi rất nhỏ ở hướng cong thấp.
5. Scaling chỉ đổi mean và độ lệch chuẩn từng cột, không loại bỏ tương quan. Một tổ hợp tuyến tính vẫn có phương sai rất nhỏ.
6. StandardScaler dùng mean/std nên nhạy với outlier; RobustScaler dùng median/IQR nên ít bị cực trị chi phối hơn. Cần giữ và hiểu các outlier thật.
7. Centering biến nhiều số 0 thành số khác 0, làm ma trận mất sparsity. Dùng StandardScaler(with_mean=False) hoặc MaxAbsScaler.
8. Penalty tác động lên hệ số; đơn vị khác nhau khiến mức phạt không tương đương giữa các đặc trưng. Scaling giúp so sánh hệ số trên thang hợp lý hơn.
9. Thống kê scaler đã dùng cả validation fold. Đưa scaler vào Pipeline để mỗi fold chỉ fit preprocessing trên phần train của fold đó.
10. Không mâu thuẫn. Conditioning phản ánh độ dễ tối ưu, không bảo đảm đặc trưng có tín hiệu dự báo; hoặc mô hình đã hội tụ tốt trước đó nên test error không thay đổi dù tối ưu nhanh hơn.

</details>

## 14. Tổng kết

Scaling thay đổi thang đo của đặc trưng và vì vậy thay đổi hình học của hàm mất mát theo không gian tham số. Với least squares, Hessian là \(X^\mathsf{T}X/n\); chênh lệch lớn giữa các trị riêng tạo condition number cao, khiến gradient descent phải dùng bước thận trọng và thường hội tụ chậm.

StandardScaler, MinMaxScaler, RobustScaler và MaxAbsScaler giải quyết các nhu cầu khác nhau. Chọn scaler theo phân phối, outlier, sparsity và thuật toán. Scaling đặc biệt quan trọng với mô hình dựa trên khoảng cách, margin hoặc gradient; mô hình cây thường ít nhạy hơn.

Scaling không tự loại bỏ đa cộng tuyến, không bảo đảm generalization tốt hơn và không thay thế regularization. Hãy fit preprocessing chỉ trên train, dùng Pipeline trong cross-validation, chọn lambda và learning rate bằng validation, rồi đánh giá trên test. Condition number giúp chẩn đoán khả năng tối ưu; metric ngoài mẫu mới cho biết mô hình có dự báo tốt hay không.
