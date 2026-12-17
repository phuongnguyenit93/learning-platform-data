# Huấn luyện bằng nghiệm đóng, gradient descent và solver phù hợp

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Viết bài toán hồi quy tuyến tính dưới dạng vector và ma trận, xác định hàm mất mát cần tối thiểu hóa.
2. Tính nghiệm bình phương tối thiểu bằng công thức đóng trong trường hợp phù hợp và giải thích vì sao không nên tự tính ma trận nghịch đảo trong triển khai số.
3. Trình bày các phương pháp phân rã ma trận như QR, SVD và Cholesky, nhận diện vấn đề hạng thiếu và đa cộng tuyến.
4. Cài đặt **batch gradient descent**, phân biệt với stochastic và mini-batch gradient descent.
5. Chọn learning rate, chuẩn hóa đặc trưng, đặt tiêu chí dừng và chẩn đoán hội tụ.
6. Chọn solver theo kích thước dữ liệu, số đặc trưng, độ thưa, điều kiện số và yêu cầu vận hành.
7. So sánh các cách huấn luyện trên cùng quy trình đánh giá, tránh leakage và kiểm tra chất lượng trên dữ liệu chưa dùng để fit.

Bài thuộc chương **Hồi quy tuyến tính** trong module **AI_MACHINE_LEARNING**. Module hướng tới chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Với hồi quy tuyến tính, mô hình có dạng đơn giản nhưng cách tìm hệ số vẫn cần lựa chọn cẩn thận: nghiệm đóng có thể rất hiệu quả trên bài toán vừa phải, còn phương pháp lặp phù hợp với một số bài toán lớn, thưa hoặc cần cập nhật theo luồng.

## 1. Bài toán huấn luyện hồi quy tuyến tính

Giả sử cần dự đoán điểm bài kiểm tra từ số giờ tự học, số bài đã hoàn thành và số lần nộp bài muộn. Mỗi dòng dữ liệu có một vector đặc trưng \(x_i\) và một giá trị mục tiêu \(y_i\).

Mô hình hồi quy tuyến tính:

\[
\hat y_i=\beta_0+\beta_1x_{i1}+\cdots+\beta_px_{ip}.
\]

Trong đó:

- \(\beta_0\): hệ số chặn (intercept).
- \(\beta_j\): hệ số của đặc trưng thứ \(j\).
- \(p\): số đặc trưng.
- \(\hat y_i\): giá trị dự đoán.

**Huấn luyện** là tìm các hệ số sao cho dự đoán gần với giá trị quan sát theo một tiêu chí đã chọn. Với bình phương tối thiểu thông thường (**ordinary least squares, OLS**), tiêu chí là tổng bình phương sai số.

### 1.1. Viết dưới dạng ma trận

Với \(n\) mẫu và \(p\) đặc trưng, thêm một cột 1 để biểu diễn intercept:

\[
X=
\begin{bmatrix}
1 & x_{11} & \cdots & x_{1p}\\
1 & x_{21} & \cdots & x_{2p}\\
\vdots & \vdots & \ddots & \vdots\\
1 & x_{n1} & \cdots & x_{np}
\end{bmatrix},
\qquad
\beta=
\begin{bmatrix}
\beta_0\\\beta_1\\\vdots\\\beta_p
\end{bmatrix}.
\]

Vector mục tiêu:

\[
y=[y_1,y_2,\ldots,y_n]^T.
\]

Toàn bộ dự đoán:

\[
\hat y=X\beta.
\]

Kích thước cần nhớ:

- \(X\) có kích thước \(n\times(p+1)\).
- \(\beta\) có kích thước \((p+1)\times1\).
- \(y\) và \(\hat y\) có kích thước \(n\times1\).

Nếu quên thêm cột intercept, mô hình bị ép đi qua gốc tọa độ. Điều này chỉ hợp lý khi bài toán thực sự yêu cầu \(\hat y=0\) khi mọi đặc trưng bằng 0.

## 2. Hàm mất mát OLS

Residual của mẫu \(i\):

\[
r_i=y_i-\hat y_i.
\]

Tổng bình phương sai số (SSE):

\[
\operatorname{SSE}(\beta)=\sum_{i=1}^{n}(y_i-\hat y_i)^2.
\]

MSE:

\[
\operatorname{MSE}(\beta)
=\frac1n\sum_{i=1}^{n}(y_i-\hat y_i)^2.
\]

Trong khi tối ưu hệ số, nhân hàm mất mát với hằng số dương không làm thay đổi nghiệm. Để đạo hàm gọn, thường dùng:

\[
J(\beta)=\frac{1}{2n}\|X\beta-y\|_2^2.
\]

Hệ số \(1/2\) triệt tiêu số 2 khi lấy đạo hàm. Nghiệm tối ưu của \(J\), MSE và SSE là như nhau khi tất cả cùng dùng OLS không trọng số.

### 2.1. Đạo hàm theo vector hệ số

Khai triển:

\[
J(\beta)=\frac{1}{2n}(X\beta-y)^T(X\beta-y).
\]

Gradient:

\[
\boxed{\nabla_\beta J(\beta)
=\frac1nX^T(X\beta-y).}
\]

Tại nghiệm tối ưu trong bài toán bình phương tối thiểu không ràng buộc:

\[
X^T(X\beta-y)=0.
\]

Đây là **phương trình chuẩn (normal equations)**. Ta có thể dùng nó để suy ra công thức nghiệm đóng, hoặc dùng gradient để cập nhật hệ số lặp đi lặp lại.

## 3. Nghiệm đóng: giải trực tiếp bài toán OLS

Nếu các cột của \(X\) độc lập tuyến tính, ma trận \(X^TX\) khả nghịch. Khi đó phương trình chuẩn có nghiệm:

\[
\boxed{\hat\beta=(X^TX)^{-1}X^Ty.}
\]

Đây là **công thức nghiệm đóng (closed-form solution)**: hệ số được xác định bằng phép tính đại số hữu hạn, không cần chọn learning rate hoặc chạy nhiều vòng cập nhật.

### 3.1. Ví dụ hồi quy một đặc trưng

Giả sử số giờ tự học \(x\) và điểm kiểm tra \(y\) của bốn học viên:

| Học viên | Giờ tự học \(x\) | Điểm \(y\) |
|---|---:|---:|
| A | 1 | 2 |
| B | 2 | 3 |
| C | 3 | 5 |
| D | 4 | 4 |

Với một đặc trưng và intercept, nghiệm OLS có thể tính qua:

\[
\hat\beta_1=
\frac{\sum_i(x_i-\bar x)(y_i-\bar y)}
{\sum_i(x_i-\bar x)^2},
\qquad
\hat\beta_0=\bar y-\hat\beta_1\bar x.
\]

Ta có:

\[
\bar x=2{,}5,\qquad \bar y=3{,}5,
\]

\[
\sum_i(x_i-\bar x)(y_i-\bar y)=4,
\qquad
\sum_i(x_i-\bar x)^2=5.
\]

Do đó:

\[
\hat\beta_1=4/5=0{,}8,\qquad
\hat\beta_0=3{,}5-0{,}8(2{,}5)=1{,}5.
\]

Mô hình thu được:

\[
\boxed{\hat y=1{,}5+0{,}8x.}
\]

Dự đoán tại bốn điểm:

| \(x\) | \(y\) thực | \(\hat y\) | Residual \(y-\hat y\) |
|---:|---:|---:|---:|
| 1 | 2 | 2,3 | -0,3 |
| 2 | 3 | 3,1 | -0,1 |
| 3 | 5 | 3,9 | 1,1 |
| 4 | 4 | 4,7 | -0,7 |

SSE \(=0{,}09+0{,}01+1{,}21+0{,}49=1{,}8\). MSE \(=1{,}8/4=0{,}45\). Giá trị này mô tả sai số trên chính bốn mẫu đã fit; chưa cho biết khả năng dự đoán trên học viên mới.

### 3.2. Khi nào nghiệm đóng hữu ích?

- Số đặc trưng vừa phải, ma trận dữ liệu không quá lớn.
- Cần nghiệm OLS chính xác về mặt số học trong giới hạn sai số máy.
- Muốn có baseline đơn giản để đối chiếu với phương pháp tối ưu lặp.
- Cần huấn luyện nhanh một lần trên tập dữ liệu tĩnh.

Nghiệm đóng không có nghĩa tính toán luôn rẻ. Chi phí và độ ổn định phụ thuộc kích thước ma trận, độ thưa và cấu trúc dữ liệu.

## 4. Vì sao không nên tự tính ma trận nghịch đảo?

Công thức \((X^TX)^{-1}X^Ty\) hữu ích để hiểu lý thuyết. Trong mã triển khai, **không nên tính nghịch đảo tường minh** rồi nhân với \(X^Ty\).

Thay vào đó, hãy giải hệ tuyến tính hoặc dùng least-squares solver:

~~~python
import numpy as np

X = np.array([
    [1.0, 1.0],
    [1.0, 2.0],
    [1.0, 3.0],
    [1.0, 4.0],
])
y = np.array([2.0, 3.0, 5.0, 4.0])

# Giải bài toán min ||X beta - y||_2 bằng least squares.
beta, residuals, rank, singular_values = np.linalg.lstsq(
    X, y, rcond=None
)

print(beta)  # [1.5, 0.8]
print(rank)  # 2
print(X @ beta)
~~~

`numpy.linalg.lstsq` xử lý bài toán least-squares bằng thuật toán số phù hợp, đồng thời trả thông tin hạng và singular values. Cách này thường ổn định hơn việc tự tạo nghịch đảo.

### 4.1. Phương trình chuẩn có thể làm xấu điều kiện số

Số điều kiện (condition number) của \(X^TX\) có quan hệ:

\[
\kappa(X^TX)=\kappa(X)^2
\]

trong trường hợp full column rank với chuẩn 2. Vì vậy nếu \(X\) đã gần suy biến, nhân \(X^TX\) có thể làm vấn đề số nghiêm trọng hơn.

Các nguồn gây vấn đề:

- Hai đặc trưng gần như tuyến tính phụ thuộc nhau (đa cộng tuyến).
- Một đặc trưng có thang đo rất lớn, đặc trưng khác rất nhỏ.
- Số đặc trưng lớn so với số mẫu.
- Có cột hằng, cột trùng lặp hoặc cột toàn 0.

## 5. QR, SVD và Cholesky: các cách giải hệ OLS

Các phương pháp dưới đây đều có thể tìm nghiệm least-squares, nhưng có đặc tính khác nhau.

### 5.1. QR decomposition

Phân rã:

\[
X=QR,
\]

trong đó \(Q\) có các cột trực chuẩn và \(R\) là ma trận tam giác trên. Với bài toán full rank:

\[
\hat\beta=R^{-1}Q^Ty.
\]

Trong triển khai, tiếp tục giải hệ tam giác thay vì tính \(R^{-1}\). QR thường ổn định số tốt và tránh tạo trực tiếp \(X^TX\).

### 5.2. Singular Value Decomposition (SVD)

Phân rã:

\[
X=U\Sigma V^T.
\]

SVD cho biết các singular values của \(X\), giúp phát hiện hướng dữ liệu có phương sai rất nhỏ hoặc hạng thiếu. Nghiệm least-squares có thể được biểu diễn bằng pseudoinverse:

\[
\hat\beta=X^+y.
\]

SVD thường bền vững với ma trận gần suy biến và có thể trả nghiệm chuẩn nhỏ nhất khi nghiệm không duy nhất, nhưng chi phí có thể cao hơn các phương pháp nhanh hơn trên bài toán lớn.

### 5.3. Cholesky

Khi \(X^TX\) đối xứng xác định dương và điều kiện số phù hợp, có thể phân rã:

\[
X^TX=LL^T
\]

với \(L\) tam giác dưới. Sau đó giải hai hệ tam giác. Cholesky hiệu quả nhưng vẫn dựa vào \(X^TX\), vì vậy cần cẩn trọng với bài toán điều kiện số xấu.

### 5.4. So sánh

| Phương pháp | Điểm mạnh | Lưu ý |
|---|---|---|
| Normal equations + solve | Dễ hiểu, có thể nhanh khi số cột vừa phải | \(X^TX\) làm bình phương condition number |
| QR | Ổn định số tốt, phù hợp least-squares dense | Cần lưu/xử lý ma trận phân rã |
| SVD | Phát hiện hạng thiếu, gần suy biến; có thể lấy nghiệm chuẩn nhỏ nhất | Có thể tốn thời gian và bộ nhớ |
| Cholesky | Nhanh khi ma trận phù hợp, đối xứng xác định dương | Nhạy với điều kiện số xấu; thường dùng trên Gram matrix |

Không cần tự cài các phép phân rã cho mọi dự án. Thư viện số như NumPy, SciPy và scikit-learn đã cung cấp solver được tối ưu và kiểm thử.

## 6. Hạng thiếu, đa cộng tuyến và nghiệm không duy nhất

Nếu các cột của \(X\) phụ thuộc tuyến tính, \(X^TX\) không khả nghịch. Ví dụ có hai cột:

\[
x_2=2x_1
\]

trên mọi dòng. Khi đó mô hình không thể tách riêng ảnh hưởng của \(\beta_1\) và \(\beta_2\).

### 6.1. Nghiệm có thể không duy nhất

Có nhiều vector hệ số khác nhau tạo ra cùng dự đoán trên tập train. Trong trường hợp đó:

- Một solver có thể trả một nghiệm least-squares.
- SVD/pseudoinverse thường trả nghiệm có chuẩn Euclid nhỏ nhất trong tập nghiệm.
- Hệ số riêng lẻ có thể không ổn định, dù dự đoán trên không gian dữ liệu quan sát gần nhau.

### 6.2. Cách xử lý

- Loại cột trùng hoặc cột suy ra chính xác từ cột khác.
- Xem xét gộp hoặc tái định nghĩa đặc trưng.
- Dùng regularization như Ridge nếu mục tiêu là dự đoán ổn định.
- Dùng SVD/least-squares solver để xử lý hạng thiếu.
- Báo cáo giới hạn khi diễn giải hệ số nhân quả hoặc tầm quan trọng từng biến.

Không nên chỉ dựa vào việc solver trả về hệ số để kết luận từng đặc trưng có ảnh hưởng riêng biệt được xác định tốt.

## 7. Gradient descent: tìm nghiệm bằng cập nhật lặp

Khi số mẫu hoặc số đặc trưng lớn, hoặc khi muốn dùng quy trình tối ưu có thể mở rộng, ta có thể bắt đầu từ một vector hệ số rồi cập nhật dần theo hướng làm giảm loss.

Với:

\[
J(\beta)=\frac{1}{2n}\|X\beta-y\|_2^2,
\]

gradient:

\[
\nabla J(\beta)=\frac1nX^T(X\beta-y).
\]

Quy tắc **gradient descent**:

\[
\boxed{
\beta^{(t+1)}
=\beta^{(t)}-\eta\nabla J(\beta^{(t)})
}
\]

Trong đó \(\eta>0\) là **learning rate** (tốc độ học).

Mỗi bước:

1. Dùng hệ số hiện tại để tính dự đoán.
2. Tính residual và gradient.
3. Di chuyển hệ số theo hướng âm của gradient.
4. Lặp lại cho tới khi đạt tiêu chí dừng.

### 7.1. Ý nghĩa hình học

Với một đặc trưng và intercept, hàm mất mát OLS là một mặt paraboloid trên không gian hai hệ số nếu ma trận có đủ hạng. Gradient chỉ hướng tăng nhanh nhất cục bộ; đi ngược gradient làm loss giảm khi bước đi đủ phù hợp.

Với dữ liệu có các thang đo rất khác nhau, đường đồng mức của loss có thể kéo dài và hẹp. Gradient descent khi đó zig-zag và tiến chậm về đáy. Đây là một lý do quan trọng để chuẩn hóa đặc trưng.

## 8. Batch, stochastic và mini-batch gradient descent

Khác biệt chính là số mẫu dùng để tính gradient ở mỗi bước.

### 8.1. Batch gradient descent

Tính gradient trên **toàn bộ train**:

\[
\nabla J(\beta)=\frac1n\sum_{i=1}^{n}
(\hat y_i-y_i)x_i.
\]

Ưu điểm:

- Gradient chính xác với hàm loss trên train tại hệ số hiện tại.
- Đường loss thường ít nhiễu.
- Dễ theo dõi hội tụ và so sánh với nghiệm đóng.

Hạn chế:

- Mỗi bước cần duyệt toàn bộ dữ liệu.
- Với dữ liệu rất lớn, một bước cập nhật có thể tốn thời gian và bộ nhớ.

### 8.2. Stochastic gradient descent (SGD)

Chọn một mẫu \(i\) và cập nhật theo gradient của riêng mẫu đó:

\[
\beta\leftarrow\beta-\eta(\hat y_i-y_i)x_i.
\]

Ưu điểm:

- Mỗi cập nhật rẻ.
- Có thể học trên luồng dữ liệu hoặc dữ liệu rất lớn.
- Nhiễu gradient đôi khi giúp thoát các vùng phẳng trong bài toán tổng quát hơn.

Hạn chế:

- Loss có thể dao động mạnh giữa các bước.
- Cần xáo trộn dữ liệu hoặc thiết kế thứ tự hợp lý.
- Learning rate và lịch giảm learning rate ảnh hưởng nhiều đến kết quả.

Với hồi quy tuyến tính OLS lồi, nhiễu không biến nghiệm tối ưu thành một nghiệm tốt hơn; nó chủ yếu ảnh hưởng tốc độ và độ ổn định hội tụ.

### 8.3. Mini-batch gradient descent

Chọn một batch gồm \(b\) mẫu:

\[
\nabla J_B(\beta)
=\frac1bX_B^T(X_B\beta-y_B).
\]

Đây là cách cân bằng giữa batch và SGD:

- Ít tốn chi phí hơn full batch ở mỗi cập nhật.
- Gradient ít nhiễu hơn SGD một mẫu.
- Có thể tận dụng vectorization và phần cứng tăng tốc.

Batch size cần được chọn theo số mẫu, bộ nhớ và cách triển khai. Không có giá trị tối ưu chung cho mọi bài toán.

## 9. Learning rate và hội tụ

Learning rate \(\eta\) quyết định độ dài bước cập nhật.

### 9.1. Learning rate quá nhỏ

- Loss giảm rất chậm.
- Cần nhiều vòng lặp.
- Có thể dừng trước khi đạt độ chính xác mong muốn do ngân sách thời gian.

### 9.2. Learning rate quá lớn

- Loss dao động mạnh hoặc tăng.
- Hệ số có thể vượt qua vùng tối ưu liên tục.
- Thuật toán có thể phân kỳ, tạo giá trị không hữu hạn hoặc NaN.

### 9.3. Learning rate phù hợp

- Loss giảm ổn định.
- Gradient norm nhỏ dần.
- Thay đổi tham số và loss giữa các vòng nhỏ lại.
- Nghiệm đạt gần nghiệm tham chiếu trên dữ liệu nhỏ có thể tính trực tiếp.

Với hàm bình phương lồi, learning rate ổn định có liên quan tới eigenvalue lớn nhất của ma trận Hessian:

\[
\nabla^2J(\beta)=\frac1nX^TX.
\]

Đối với gradient descent cố định trên bài toán lồi bậc hai, một điều kiện đủ thường dùng là:

\[
0<\eta<\frac{2}{\lambda_{\max}(X^TX/n)}
\]

khi ma trận có gradient Lipschitz tương ứng. Điều kiện này là giới hạn lý thuyết trong thiết lập cụ thể, không phải giá trị learning rate nên mặc định dùng cho mọi dữ liệu. Chuẩn hóa đặc trưng và thử nghiệm trên validation thường giúp chọn bước thực tế tốt hơn.

### 9.4. Learning rate schedule

Một số cách điều chỉnh:

- **Constant:** giữ nguyên learning rate.
- **Step decay:** giảm theo các mốc vòng lặp.
- **Inverse scaling:** giảm dần theo số lần cập nhật.
- **Adaptive:** giảm khi loss/validation không cải thiện theo quy tắc đã chọn.

Với OLS nhỏ, batch gradient descent và learning rate phù hợp có thể đủ. Với SGD trên dữ liệu lớn, lịch học thường quan trọng hơn.

## 10. Chuẩn hóa đặc trưng để tối ưu ổn định

Giả sử:

- `study_minutes` nằm trong khoảng 0–600.
- `quiz_attempts` nằm trong khoảng 0–5.

Nếu không chuẩn hóa, gradient theo `study_minutes` có thể lớn hơn đáng kể do thang đo. Hàm loss có thể có đường đồng mức hẹp, khiến gradient descent phải dùng bước nhỏ để không phân kỳ.

### 10.1. Standardization

Với đặc trưng \(x_j\):

\[
z_{ij}=\frac{x_{ij}-\mu_j}{\sigma_j},
\]

trong đó \(\mu_j,\sigma_j\) được tính trên **train**.

### 10.2. Min-max scaling

\[
z_{ij}=\frac{x_{ij}-x_{j,\min}}
{x_{j,\max}-x_{j,\min}}.
\]

Kết quả thường nằm trong [0,1] trên train, nhưng có thể vượt khoảng này ở dữ liệu mới nếu giá trị nằm ngoài min/max đã học.

### 10.3. Những lưu ý

- Fit scaler chỉ trên train; dùng cùng scaler cho validation/test/production.
- Không chuẩn hóa cột intercept bằng cách trừ trung bình.
- Nếu dùng regularization, việc scale ảnh hưởng mức phạt tương đối giữa các hệ số; cần cân nhắc.
- Cột hằng có độ lệch chuẩn bằng 0 cần được loại hoặc xử lý riêng.
- Với one-hot, thường không cần standardize như biến liên tục trong mọi mô hình; hãy chọn theo thuật toán và mục tiêu.

Chuẩn hóa không làm thay đổi khả năng biểu diễn tuyến tính nếu biến đổi được áp dụng nhất quán và hệ số được quy đổi đúng, nhưng nó có thể thay đổi điều kiện số và hiệu quả tối ưu.

## 11. Tiêu chí dừng và chẩn đoán hội tụ

Không nên chỉ đặt số vòng lặp rất lớn rồi mặc định thuật toán đã hội tụ.

Một số tiêu chí:

1. **Gradient norm:** \(\|\nabla J(\beta)\|_2 < \epsilon_g\).
2. **Thay đổi loss:** \(|J_t-J_{t-1}|<\epsilon_J\).
3. **Thay đổi tham số:** \(\|\beta_t-\beta_{t-1}\|_2<\epsilon_\beta\).
4. **Số vòng tối đa:** dừng để tuân thủ ngân sách tính toán.
5. **Early stopping:** theo dõi validation loss và dừng khi không còn cải thiện theo patience đã định.

Không tiêu chí đơn lẻ nào luôn đủ:

- Gradient nhỏ có thể do learning rate hoặc scale không phù hợp.
- Loss thay đổi nhỏ có thể vì learning rate quá bé, dù chưa tới nghiệm.
- Tham số thay đổi nhỏ không bảo đảm dự đoán tốt trên dữ liệu mới.
- Train loss tiếp tục giảm nhưng validation loss tăng có thể là dấu hiệu overfitting trong mô hình có nhiều đặc trưng hoặc quy trình tinh chỉnh.

Với OLS lồi, nếu \(X\) đủ hạng và không regularize, bài toán có nghiệm toàn cục; gradient descent hội tụ đến nghiệm đó khi learning rate thỏa điều kiện. Nếu \(X\) hạng thiếu, nghiệm hệ số có thể không duy nhất.

## 12. Regularization và mối liên hệ với nghiệm đóng/gradient

Khi đặc trưng tương quan mạnh hoặc số chiều lớn, OLS có thể có hệ số biến động mạnh. **Ridge regression** thêm phạt L2:

\[
J_{\text{ridge}}(w,b)
=\frac{1}{2n}\|Xw+b\mathbf 1-y\|_2^2
+\frac{\lambda}{2}\|w\|_2^2.
\]

Intercept \(b\) không bị phạt trong công thức này.

Gradient theo \(w\):

\[
\nabla_w J_{\text{ridge}}
=\frac1nX^T(Xw+b\mathbf1-y)+\lambda w.
\]

Gradient theo \(b\):

\[
\nabla_b J_{\text{ridge}}
=\frac1n\mathbf1^T(Xw+b\mathbf1-y).
\]

Ridge có thể được giải bằng nghiệm đóng hoặc phương pháp lặp. Với quy ước trên và dữ liệu đã center để tách intercept:

\[
\hat w=(X^TX+n\lambda I)^{-1}X^Ty.
\]

Đây vẫn là biểu thức lý thuyết; triển khai nên dùng solver thay vì nghịch đảo tường minh. Ridge làm bài toán ổn định hơn khi có đa cộng tuyến, nhưng hệ số bị co về 0 và có thể tạo bias.

**Lưu ý về tham số:** một số thư viện định nghĩa hàm mục tiêu với tổng bình phương sai số thay vì trung bình bình phương sai số. Khi đó hệ số nhân trước \(\lambda\) khác nhau. Đừng so sánh trực tiếp giá trị `alpha`/`lambda` giữa thư viện nếu chưa kiểm tra quy ước loss.

## 13. Chọn solver theo cấu trúc bài toán

Solver là thuật toán cụ thể dùng để giải bài toán tối ưu. Không phải bài toán nào cũng nên dùng cùng một solver.

| Tình huống | Hướng lựa chọn | Lý do |
|---|---|---|
| Dữ liệu dense, số mẫu và số cột vừa phải | Least-squares trực tiếp qua QR/SVD | Có nghiệm ổn định, không phải tinh chỉnh learning rate |
| Dữ liệu dense, số cột vừa phải và điều kiện số tốt | Cholesky/normal-equation solver phù hợp | Có thể nhanh khi Gram matrix nhỏ và ổn định |
| Ma trận gần suy biến hoặc hạng thiếu | SVD/pseudoinverse hoặc least-squares solver bền vững | Phát hiện hướng suy biến, tránh ép nghịch đảo |
| Ma trận sparse, nhiều cột | LSQR/iterative solver hoặc mô hình hỗ trợ sparse | Tránh tạo ma trận dense lớn |
| Dữ liệu rất lớn, cập nhật theo batch/luồng | SGD hoặc mini-batch | Có thể cập nhật từng phần, chi phí mỗi bước thấp |
| Đặc trưng tương quan mạnh, cần co hệ số | Ridge với solver phù hợp | Regularization cải thiện ổn định |
| Cần tối ưu L1/Lasso | Coordinate descent hoặc solver chuyên dụng | Hàm phạt không có nghiệm đóng đơn giản như OLS |

### 13.1. Dense và sparse

One-hot encoding có thể tạo ma trận rất thưa. Chuyển nó thành dense chỉ để dùng một solver không hỗ trợ sparse có thể làm bộ nhớ tăng nhiều lần.

Hãy giữ dạng sparse khi thư viện và thuật toán hỗ trợ. Kiểm tra cả kiểu dữ liệu, định dạng CSR/CSC và kích thước sau biến đổi.

### 13.2. Kích thước \(n\) và \(p\)

- \(n\): số dòng/mẫu.
- \(p\): số đặc trưng (không tính intercept).

Nếu \(p\) nhỏ nhưng \(n\) rất lớn, tích lũy \(X^TX\) có thể giảm bộ nhớ trung gian nhưng cần đánh giá độ ổn định số.

Nếu \(p\) rất lớn hoặc \(p>n\), \(X^TX\) có thể hạng thiếu; SVD, regularization hoặc solver lặp có thể phù hợp hơn.

Nếu dữ liệu đến liên tục, tính nghiệm đóng lại từ đầu mỗi lần có thể không hiệu quả; SGD hoặc cập nhật theo lô có thể hữu ích.

### 13.3. Khi nghiệm đóng không còn đơn giản

OLS có nghiệm đóng trong điều kiện phù hợp. Nhưng nếu đổi mục tiêu:

- L1/Lasso có hàm phạt không khả vi tại 0.
- Huber loss dùng vùng tuyến tính để giảm ảnh hưởng outlier.
- Quantile regression tối ưu sai số phân vị.
- Một số ràng buộc hệ số không âm hoặc ràng buộc miền giá trị làm thay đổi bài toán.

Khi đó cần solver tối ưu thích hợp; không thể áp dụng nguyên xi công thức OLS.

## 14. Thực hành Python: nghiệm đóng và gradient descent

Ta dùng dữ liệu bốn học viên ở mục 3. Mục tiêu là đối chiếu nghiệm đóng với batch gradient descent.

### 14.1. Nghiệm OLS bằng NumPy

~~~python
import numpy as np

x = np.array([1.0, 2.0, 3.0, 4.0])
y = np.array([2.0, 3.0, 5.0, 4.0])

# Cột đầu tiên là intercept.
X = np.column_stack([np.ones_like(x), x])

beta_closed, residuals, rank, singular_values = np.linalg.lstsq(
    X, y, rcond=None
)

pred_closed = X @ beta_closed
mse_closed = np.mean((y - pred_closed) ** 2)

print("beta:", beta_closed)       # [1.5, 0.8]
print("prediction:", pred_closed) # [2.3, 3.1, 3.9, 4.7]
print("MSE:", mse_closed)         # 0.45
print("rank:", rank)              # 2
~~~

### 14.2. Batch gradient descent từ đầu

~~~python
import numpy as np


def fit_batch_gradient_descent(
    X, y, learning_rate=0.05, max_iter=100_000,
    gradient_tolerance=1e-9,
):
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float).reshape(-1)

    n, p = X.shape
    beta = np.zeros(p, dtype=float)
    history = []

    for iteration in range(max_iter):
        residual = X @ beta - y
        loss = 0.5 * np.mean(residual ** 2)
        gradient = (X.T @ residual) / n

        history.append(loss)
        if np.linalg.norm(gradient) < gradient_tolerance:
            break

        beta -= learning_rate * gradient

    final_residual = X @ beta - y
    history.append(0.5 * np.mean(final_residual ** 2))
    return beta, np.asarray(history), iteration + 1


beta_gd, losses, n_iter = fit_batch_gradient_descent(
    X, y,
    learning_rate=0.05,
)

print("beta GD:", beta_gd)
print("iterations:", n_iter)
print("last loss:", losses[-1])
~~~

Với ví dụ nhỏ, learning rate 0,05 là giá trị minh họa để thấy thuật toán tiến dần tới nghiệm. Nó không phải cấu hình mặc định cho dữ liệu khác. Hãy đối chiếu `beta_gd` với `beta_closed` và thử learning rate lớn/nhỏ để quan sát tốc độ giảm loss.

### 14.3. Kiểm tra gradient bằng finite differences

Khi tự cài gradient, có thể so với xấp xỉ sai phân hữu hạn:

~~~python
def loss_fn(beta, X, y):
    residual = X @ beta - y
    return 0.5 * np.mean(residual ** 2)


def numerical_gradient(beta, X, y, eps=1e-6):
    grad = np.zeros_like(beta, dtype=float)
    for j in range(len(beta)):
        plus = beta.copy()
        minus = beta.copy()
        plus[j] += eps
        minus[j] -= eps
        grad[j] = (
            loss_fn(plus, X, y) - loss_fn(minus, X, y)
        ) / (2 * eps)
    return grad


beta_test = np.array([0.3, 0.4])
residual = X @ beta_test - y
analytic = (X.T @ residual) / len(y)
numeric = numerical_gradient(beta_test, X, y)

print("analytic:", analytic)
print("numeric:", numeric)
assert np.allclose(analytic, numeric, atol=1e-6)
~~~

Kiểm tra này giúp phát hiện lỗi dấu, thiếu hệ số \(1/n\), sai chiều ma trận hoặc tính gradient nhầm intercept.

### 14.4. Chuẩn hóa trước khi dùng gradient descent

~~~python
from sklearn.preprocessing import StandardScaler
import numpy as np

# Chỉ minh họa với một cột đặc trưng.
scaler = StandardScaler()
x_train_scaled = scaler.fit_transform(x.reshape(-1, 1)).ravel()
X_scaled = np.column_stack([np.ones_like(x_train_scaled), x_train_scaled])

beta_scaled, scaled_losses, scaled_iterations = (
    fit_batch_gradient_descent(
        X_scaled, y,
        learning_rate=0.1,
    )
)

print(beta_scaled)
~~~

Trong dự án, scaler phải được fit trên **train** và dùng lại để transform validation/test. Nếu dùng nhiều đặc trưng, không được fit scaler trên toàn bộ dữ liệu trước khi chia tập.

## 15. Thực hành với scikit-learn

Thư viện scikit-learn cung cấp các estimator giúp xây dựng baseline và so sánh solver.

### 15.1. LinearRegression — OLS

~~~python
from sklearn.linear_model import LinearRegression
import numpy as np

X_feature = np.array([[1.0], [2.0], [3.0], [4.0]])
y_target = np.array([2.0, 3.0, 5.0, 4.0])

ols = LinearRegression()
ols.fit(X_feature, y_target)

print(ols.intercept_)  # gần 1.5
print(ols.coef_)       # gần [0.8]
print(ols.predict(X_feature))
~~~

`LinearRegression` tìm nghiệm least-squares, xử lý intercept riêng theo cấu hình estimator. Đây là baseline tốt để đối chiếu với cài đặt gradient descent.

### 15.2. Ridge — OLS có regularization L2

~~~python
from sklearn.linear_model import Ridge

ridge = Ridge(alpha=1.0)
ridge.fit(X_feature, y_target)

print(ridge.intercept_)
print(ridge.coef_)
~~~

`alpha` điều khiển mức phạt theo quy ước loss của scikit-learn. Không so trực tiếp giá trị `alpha` với \(\lambda\) trong công thức tự cài nếu chưa quy đổi cách chuẩn hóa loss.

### 15.3. SGDRegressor — tối ưu lặp

~~~python
from sklearn.linear_model import SGDRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

sgd_model = make_pipeline(
    StandardScaler(),
    SGDRegressor(
        loss="squared_error",
        penalty=None,
        learning_rate="invscaling",
        eta0=0.01,
        max_iter=5000,
        tol=1e-6,
        random_state=42,
    ),
)

sgd_model.fit(X_feature, y_target)
print(sgd_model.predict(X_feature))
~~~

Với dữ liệu chỉ có bốn mẫu, SGD không có lợi thế về tốc độ so với OLS. Đoạn mã nhằm minh họa cách cấu hình một estimator tối ưu lặp. Kết quả phụ thuộc learning rate, thứ tự mẫu, số vòng và phiên bản thư viện.

Nếu dùng pipeline với nhiều đặc trưng số và phân loại, hãy đặt scaler/encoder trong `ColumnTransformer` và estimator ở cuối `Pipeline` để mỗi lần cross-validation, các bước tiền xử lý được fit đúng trên fold train.

## 16. So sánh nghiệm đóng và gradient descent công bằng

Để so sánh hai cách huấn luyện:

1. Dùng cùng tập train và cùng đặc trưng.
2. Dùng cùng quy ước intercept.
3. Dùng cùng hàm loss và cùng quy ước regularization.
4. Với GD, báo learning rate, batch size, số vòng, tiêu chí dừng và trạng thái hội tụ.
5. Đánh giá trên cùng validation/test, không chọn phương pháp dựa trên train loss.
6. Ghi thời gian fit, bộ nhớ và độ ổn định khi thay đổi seed.

| Tiêu chí | Nghiệm đóng | Gradient descent |
|---|---|---|
| Cách tìm nghiệm | Giải least-squares bằng phân rã/solver | Cập nhật tham số lặp |
| Learning rate | Không cần | Cần chọn |
| Số vòng lặp | Không đặt epoch theo nghĩa GD | Có iteration/epoch |
| Độ chính xác | Tới sai số số học của solver | Phụ thuộc hội tụ và tiêu chí dừng |
| Dữ liệu lớn | Có thể tốn chi phí phân rã | Mini-batch/SGD có thể phù hợp |
| Ma trận sparse | Tùy solver hỗ trợ sparse | Có thể xử lý sparse với estimator phù hợp |
| Dễ chẩn đoán | Hạng, singular values, residual | Loss curve, gradient norm, learning rate |
| Rủi ro chính | Điều kiện số, hạng thiếu, bộ nhớ | Phân kỳ, hội tụ chậm, nhiễu cập nhật |

Nghiệm đóng không phải lúc nào cũng nhanh hơn, và GD không phải lúc nào cũng mở rộng tốt hơn. Hãy đo trên kích thước dữ liệu gần với triển khai.

## 17. Đánh giá sau huấn luyện

Solver chỉ tìm hệ số tối ưu theo objective đã chọn. Nó không bảo đảm mô hình phù hợp với dữ liệu thực tế.

### 17.1. Metric hồi quy

**MAE:**

\[
\operatorname{MAE}=\frac1n\sum_i|y_i-\hat y_i|.
\]

**MSE:**

\[
\operatorname{MSE}=\frac1n\sum_i(y_i-\hat y_i)^2.
\]

**RMSE:**

\[
\operatorname{RMSE}=\sqrt{\operatorname{MSE}}.
\]

**\(R^2\):**

\[
R^2=1-\frac{\sum_i(y_i-\hat y_i)^2}
{\sum_i(y_i-\bar y)^2}.
\]

MSE/RMSE nhấn mạnh lỗi lớn; MAE dễ diễn giải hơn theo đơn vị mục tiêu. \(R^2\) có thể âm trên test nếu mô hình kém hơn baseline dự đoán trung bình train.

### 17.2. Residual diagnostics

Kiểm tra:

- Residual có xu hướng thay đổi theo fitted value không?
- Có dạng cong gợi ý quan hệ phi tuyến bị bỏ sót không?
- Phương sai residual có tăng theo mức dự đoán không?
- Có outlier hoặc điểm ảnh hưởng mạnh không?
- Residual theo thời gian có tự tương quan không?

Nếu giả định tuyến tính hoặc sai số không phù hợp, đổi solver không sửa được lỗi đặc tả mô hình. Có thể cần biến đổi đặc trưng, thêm tương tác, spline, mô hình phi tuyến hoặc mô hình sai số khác.

### 17.3. Generalization

- Dùng train để fit hệ số và scaler.
- Dùng validation để chọn cấu hình, regularization và solver.
- Dùng test giữ lại để đánh giá cuối.
- Với dữ liệu thời gian, chia theo thời gian; với nhiều bản ghi mỗi học viên, cân nhắc group split.

Không được chọn learning rate, số vòng hoặc solver dựa trên test lặp đi lặp lại rồi báo metric test như một đánh giá độc lập.

## 18. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
Tính nghịch đảo \(X^TX\) trực tiếp | Kém ổn định số, tốn tài nguyên | Dùng least-squares solver hoặc solve hệ |
Quên cột intercept | Ép mô hình qua gốc | Dùng intercept hoặc thêm cột 1 nhất quán |
Dùng normal equations khi ma trận gần suy biến | Sai số số học lớn | QR/SVD, kiểm tra condition number |
Không kiểm tra hạng ma trận | Hệ số không duy nhất hoặc không ổn định | Kiểm tra rank/singular values |
Learning rate quá lớn | Loss tăng hoặc phân kỳ | Giảm learning rate, chuẩn hóa đặc trưng |
Learning rate quá nhỏ | Hội tụ rất chậm | Scale dữ liệu, thử learning rate phù hợp |
Không xáo trộn dữ liệu cho SGD | Cập nhật phụ thuộc thứ tự bất lợi | Shuffle theo epoch khi phù hợp |
Dừng chỉ theo số vòng | Có thể dừng quá sớm hoặc chạy lãng phí | Theo dõi gradient/loss và max_iter |
Fit scaler trên toàn bộ dữ liệu | Leakage từ validation/test | Fit scaler trên train trong pipeline |
So sánh objective khác nhau | Kết luận sai về solver | Chuẩn hóa định nghĩa loss và regularization |
Chỉ xem train MSE | Không biết khả năng khái quát hóa | Đánh giá validation/test và residual |
Đổi solver để sửa quan hệ phi tuyến | Không giải quyết sai đặc tả | Kiểm tra residual và thiết kế đặc trưng |

## 19. Bài tập thực hành

### Bài tập 1 — Tính nghiệm đóng

Sử dụng dữ liệu:

| \(x\) | \(y\) |
|---:|---:|
| 1 | 2 |
| 2 | 3 |
| 3 | 5 |
| 4 | 4 |

1. Tính \(\bar x\) và \(\bar y\).
2. Tính hệ số góc và intercept theo công thức một biến.
3. Tính dự đoán, residual, SSE và MSE.
4. Nêu vì sao MSE trên bốn mẫu không phải bằng chứng mô hình tổng quát hóa tốt.

### Bài tập 2 — Chọn cách giải least-squares

Một bài toán có 100.000 mẫu, 20 đặc trưng dense và một bài toán khác có 5.000 mẫu, 200.000 đặc trưng sparse do one-hot.

1. Đề xuất solver ban đầu cho mỗi bài toán.
2. Giải thích vì sao không nên mặc định tạo \(X^TX\) cho bài toán thứ hai.
3. Khi ma trận gần hạng thiếu, cần kiểm tra hoặc dùng phương pháp nào?

### Bài tập 3 — Gradient descent

Với:

\[
J(\beta)=\frac1{2n}\|X\beta-y\|^2,
\]

1. Viết gradient.
2. Viết quy tắc cập nhật với learning rate \(\eta\).
3. Giải thích dấu hiệu learning rate quá lớn và quá nhỏ.
4. Nêu hai tiêu chí dừng ngoài số vòng lặp tối đa.

### Bài tập 4 — Scaling và regularization

Một mô hình có `study_minutes` trong khoảng 0–600 và `quiz_attempts` trong khoảng 0–5.

1. Vì sao gradient descent có thể zig-zag hoặc hội tụ chậm nếu không scale?
2. Mô tả standardization và cách fit scaler tránh leakage.
3. Vì sao hệ số Ridge phụ thuộc vào thang đo đặc trưng?
4. Intercept có nên bị phạt L2 trong công thức đã học không?

### Bài tập 5 — So sánh solver trong dự án

Bạn xây dựng mô hình dự đoán điểm cuối khóa từ 300 đặc trưng, trong đó có one-hot của hàng nghìn danh mục. Hệ thống cần cập nhật mô hình hằng ngày.

1. Đề xuất ít nhất hai solver/cách huấn luyện để benchmark.
2. Nêu cách lưu và tái sử dụng pipeline tiền xử lý.
3. Đề xuất metric hồi quy và residual diagnostics.
4. Nêu điều kiện khiến bạn ưu tiên solver lặp hoặc solver least-squares trực tiếp.

## 20. Gợi ý tự đối chiếu

### Đáp án Bài tập 1

\[
\bar x=2{,}5,\qquad \bar y=3{,}5.
\]

\[
\hat\beta_1=\frac45=0{,}8,\qquad
\hat\beta_0=3{,}5-0{,}8(2{,}5)=1{,}5.
\]

Dự đoán lần lượt là \(2{,}3;3{,}1;3{,}9;4{,}7\). Residual \(y-\hat y\) lần lượt là \(-0{,}3;-0{,}1;1{,}1;-0{,}7\). SSE \(=1{,}8\), MSE \(=0{,}45\). Đây là sai số trên dữ liệu fit; cần test độc lập để đánh giá khả năng dự đoán.

### Đáp án Bài tập 2

- Với 100.000 × 20 dense, OLS trực tiếp bằng least-squares QR/SVD là baseline hợp lý; có thể benchmark solver phù hợp khác.
- Với 5.000 × 200.000 sparse, tránh chuyển sang dense và tránh tạo Gram matrix cực lớn. Cân nhắc sparse iterative solver/LSQR, SGD hoặc Ridge với solver hỗ trợ sparse.
- Khi gần hạng thiếu, kiểm tra rank/singular values/condition number và cân nhắc SVD hoặc regularization.

### Đáp án Bài tập 3

\[
\nabla J(\beta)=\frac1nX^T(X\beta-y).
\]

\[
\beta^{(t+1)}
=\beta^{(t)}-\eta\frac1nX^T(X\beta^{(t)}-y).
\]

Learning rate quá lớn làm loss dao động/tăng hoặc phân kỳ; quá nhỏ làm loss giảm rất chậm. Có thể dừng khi gradient norm nhỏ, loss thay đổi dưới ngưỡng hoặc validation loss không cải thiện theo patience.

### Đáp án Bài tập 4

- Chênh lệch thang đo khiến độ cong loss khác nhau theo từng hướng, tạo đường đồng mức kéo dài và bước gradient zig-zag.
- Standardization dùng mean/std fit trên train, sau đó transform validation/test bằng cùng tham số.
- L2 phạt độ lớn hệ số; thay đổi thang đo làm thay đổi hệ số cần thiết để biểu diễn cùng quan hệ, vì vậy mức phạt tương đối thay đổi.
- Trong công thức đã học, intercept **không bị phạt**; chỉ các hệ số đặc trưng \(w\) chịu L2.

### Đáp án Bài tập 5

- Benchmark OLS least-squares trực tiếp (QR/SVD hoặc solver sparse phù hợp) với SGD/mini-batch hoặc Ridge sparse.
- Fit encoder/scaler trên train của từng lần huấn luyện, lưu cùng model và schema; không fit lại riêng trên request production.
- Báo MAE, RMSE, \(R^2\), sai số theo nhóm/khóa học và kiểm tra residual theo fitted value, thời gian, outlier.
- Ưu tiên solver lặp khi dữ liệu lớn, sparse, cần cập nhật theo batch/luồng hoặc bộ nhớ không phù hợp phân rã trực tiếp; ưu tiên least-squares trực tiếp khi dữ liệu vừa phải và cần nghiệm tham chiếu ổn định.

## 21. Checklist trước khi chọn solver

1. **Xác định objective:** OLS, Ridge hay loss khác; quy ước hệ số phạt đã rõ chưa?
2. **Kiểm tra ma trận:** số mẫu, số đặc trưng, dense/sparse, rank và condition number.
3. **Intercept:** đã được xử lý đúng và không bị regularize ngoài ý muốn chưa?
4. **Nghiệm đóng:** dùng least-squares solver; tránh nghịch đảo tường minh.
5. **Gradient descent:** đã scale đặc trưng, chọn learning rate và batch size phù hợp chưa?
6. **Hội tụ:** theo dõi loss, gradient norm, tiêu chí dừng và validation.
7. **Tái lập:** cố định random seed khi phù hợp, lưu cấu hình solver và phiên bản pipeline.
8. **So sánh công bằng:** cùng dữ liệu, cùng loss, cùng split và cùng metric.
9. **Tổng quát hóa:** kiểm tra residual, metric trên test và drift theo thời gian.
10. **Vận hành:** cân nhắc thời gian fit, bộ nhớ, cập nhật dữ liệu và khả năng giám sát.

**Nghiệm đóng và gradient descent là hai cách giải cùng một bài toán OLS khi dùng cùng objective và giả định.** Nghiệm đóng dựa vào solver least-squares và phù hợp làm mốc tham chiếu; gradient descent cập nhật tham số theo gradient, cần kiểm soát learning rate, scale và hội tụ. Chọn đúng solver đòi hỏi xem xét kích thước, độ thưa, điều kiện số và cách mô hình được vận hành. Sau cùng, solver chỉ tối ưu objective đã đặt ra; chất lượng mô hình vẫn phải được xác nhận bằng đánh giá ngoài tập huấn luyện và phân tích residual.
