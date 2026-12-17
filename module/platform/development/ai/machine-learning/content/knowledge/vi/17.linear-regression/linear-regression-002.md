# Ordinary least squares và nghiệm tối ưu bình phương sai số

Khi dự đoán thời gian giao hàng, giá nhà hoặc doanh thu, ta thường muốn tìm một công thức biến các đặc trưng đầu vào thành một giá trị số. **Hồi quy tuyến tính** mô tả quan hệ đó bằng một tổ hợp tuyến tính của các hệ số. Một cách phổ biến để học hệ số là **Ordinary Least Squares (OLS)**: chọn các hệ số sao cho tổng bình phương sai số giữa giá trị thật và giá trị mô hình dự đoán nhỏ nhất.

OLS là nền tảng quan trọng của **hồi quy tuyến tính** trong mô-đun **AI_MACHINE_LEARNING**. Nó giúp chuyển bài toán thực tế thành mô hình dự đoán có thể giải thích, ước lượng tham số bằng tối ưu hóa, so sánh sai số và đánh giá khả năng khái quát hóa. Để dùng đúng OLS, cần hiểu hàm mục tiêu, nghiệm tối ưu, điều kiện tồn tại/nghiệm duy nhất, các giả định thống kê và cách kiểm tra phần dư.

Bài học đi từ một biến đến dạng ma trận nhiều biến, giải một ví dụ bằng tay, rồi dùng NumPy và scikit-learn. Dữ liệu số trong ví dụ là dữ liệu giả định dành cho học tập.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Biểu diễn một bài toán hồi quy bằng biến mục tiêu, đặc trưng, hệ số và sai số.
2. Viết hàm mục tiêu OLS dưới dạng tổng bình phương phần dư và dạng vector/ma trận.
3. Suy ra nghiệm đóng của hồi quy tuyến tính đơn và phương trình chuẩn (*normal equations*) trong trường hợp nhiều biến.
4. Tính nghiệm OLS cho một bộ dữ liệu nhỏ và kiểm tra phần dư.
5. Giải thích điều kiện để nghiệm là duy nhất, vai trò của giả nghịch đảo, QR và SVD.
6. Phân biệt việc tối thiểu hóa SSE với các giả định dùng để suy luận thống kê.
7. Đánh giá mô hình bằng phần dư, RMSE, MAE, \(R^2\) và dữ liệu chưa dùng để fit.

## 1. Từ bài toán thực tế đến mô hình hồi quy tuyến tính

### 1.1. Ví dụ dự đoán giá trị số

Giả sử một đơn vị vận hành muốn ước lượng **thời gian giao hàng** dựa trên quãng đường và giá trị đơn. Mỗi quan sát có:

| Ký hiệu | Ý nghĩa | Ví dụ |
| --- | --- | ---: |
| \(x_1\) | Quãng đường dự kiến (km) | 12,5 |
| \(x_2\) | Giá trị đơn (nghìn đồng) | 450 |
| \(y\) | Thời gian giao thực tế (phút) | 42 |

Ta muốn tìm một hàm từ các đặc trưng \(x\) tới giá trị dự đoán \(\hat y\). Với hai đặc trưng, mô hình tuyến tính có dạng:

\[
\hat y=\beta_0+\beta_1x_1+\beta_2x_2.
\]

- \(\beta_0\): hệ số chặn (*intercept*).
- \(\beta_1,\beta_2\): hệ số của các đặc trưng.
- \(\hat y\): giá trị mô hình dự đoán.

Nếu \(\beta_1=2\), trong mô hình đang xét, tăng 1 km quãng đường gắn với mức tăng dự đoán 2 phút **khi giữ các đặc trưng khác không đổi**. Đây là diễn giải quan hệ trong mô hình; tự nó không chứng minh quãng đường gây ra mức tăng thời gian đó.

### 1.2. Tuyến tính theo tham số

“Tuyến tính” trong hồi quy tuyến tính chủ yếu nói mô hình **tuyến tính theo các hệ số \(\beta\)**. Ta vẫn có thể dùng đặc trưng biến đổi:

\[
\hat y=\beta_0+\beta_1x+\beta_2x^2.
\]

Mô hình này có đường cong theo \(x\), nhưng vẫn tuyến tính theo các tham số \(\beta_0,\beta_1,\beta_2\). Tương tự, có thể thêm tương tác \(x_1x_2\), log của một đặc trưng (nếu miền xác định phù hợp) hoặc các biến giả. Cần phân biệt **tuyến tính theo hệ số** với **đường thẳng theo từng biến đầu vào**.

### 1.3. Mô hình thống kê và phần dư

Ta mô tả quan sát thứ \(i\) bằng:

\[
y_i=\beta_0+\beta_1x_{i1}+\cdots+\beta_px_{ip}+\varepsilon_i,
\]

trong đó:

- \(y_i\) là giá trị thật đã quan sát.
- \(x_{ij}\) là giá trị đặc trưng thứ \(j\) của mẫu \(i\).
- \(\beta_j\) là hệ số cần ước lượng.
- \(\varepsilon_i\) là sai số ngẫu nhiên không quan sát được trong mô hình.

Sau khi ước lượng hệ số \(\hat\beta\), giá trị dự đoán là \(\hat y_i\). **Phần dư** (*residual*) được tính:

\[
e_i=y_i-\hat y_i.
\]

Phần dư là sai số quan sát được sau khi fit trên dữ liệu; nó khác với sai số ngẫu nhiên \(\varepsilon_i\) trong mô hình lý thuyết.

## 2. OLS tối ưu điều gì?

### 2.1. Tổng bình phương phần dư

Với \(n\) quan sát, OLS chọn hệ số để tối thiểu hóa:

\[
\boxed{
SSE(\beta)=\sum_{i=1}^{n}(y_i-\hat y_i)^2
}
\]

SSE là *Sum of Squared Errors* hoặc tổng bình phương phần dư. Bình phương khiến sai số dương và âm không triệt tiêu nhau, đồng thời phạt sai số lớn mạnh hơn sai số nhỏ.

Trong nhiều tài liệu, người học còn gặp:

\[
MSE(\beta)=\frac{1}{n}\sum_{i=1}^{n}(y_i-\hat y_i)^2,
\]

và:

\[
RMSE(\beta)=\sqrt{MSE(\beta)}.
\]

Với một tập dữ liệu cố định, chia SSE cho \(n\) hoặc lấy căn bậc hai đều là phép biến đổi đơn điệu của SSE, nên **nghiệm tối thiểu không thay đổi**. Tuy nhiên, giá trị và đơn vị của các hàm mục tiêu khác nhau:

- SSE có đơn vị bình phương của \(y\).
- MSE có đơn vị bình phương của \(y\).
- RMSE có cùng đơn vị với \(y\).

### 2.2. Vì sao bình phương sai số?

Giả sử hai quan sát có phần dư \(+4\) và \(-4\). Tổng phần dư bằng 0, dù mô hình sai 4 đơn vị ở cả hai mẫu. Tổng bình phương là:

\[
4^2+(-4)^2=32,
\]

nên không xảy ra hiện tượng triệt tiêu.

Bình phương cũng tạo ra hàm mục tiêu khả vi và lồi theo hệ số trong mô hình tuyến tính, thuận lợi cho việc suy ra nghiệm. Đổi lại, sai số lớn và ngoại lệ có ảnh hưởng mạnh; OLS không bền vững với ngoại lệ như một số phương pháp hồi quy robust.

### 2.3. OLS không tối thiểu hóa mọi loại sai số

OLS tối thiểu hóa **tổng bình phương**, không phải tổng trị tuyệt đối:

\[
MAE(\beta)=\frac{1}{n}\sum_i|y_i-\hat y_i|.
\]

MAE ít nhạy với phần dư rất lớn hơn MSE, nhưng hàm trị tuyệt đối không có đạo hàm tại 0 và có cách tối ưu khác. Nếu yêu cầu nghiệp vụ là giảm sai số tuyệt đối trung bình hoặc phạt sai số theo chi phí bất đối xứng, không được mặc định OLS là mục tiêu phù hợp nhất.

## 3. Nghiệm OLS cho hồi quy tuyến tính đơn

Xét mô hình có một đặc trưng:

\[
\hat y_i=\beta_0+\beta_1x_i.
\]

Ta cần tìm \(\beta_0,\beta_1\) sao cho:

\[
SSE(\beta_0,\beta_1)
=\sum_{i=1}^{n}(y_i-\beta_0-\beta_1x_i)^2
\]

nhỏ nhất.

### 3.1. Suy ra từ đạo hàm

Đạo hàm theo hệ số chặn:

\[
\frac{\partial SSE}{\partial\beta_0}
=-2\sum_i(y_i-\beta_0-\beta_1x_i).
\]

Tại điểm tối ưu, đạo hàm bằng 0:

\[
\sum_i(y_i-\hat y_i)=0
\quad\Longrightarrow\quad
\sum_i e_i=0.
\]

Đạo hàm theo hệ số góc:

\[
\frac{\partial SSE}{\partial\beta_1}
=-2\sum_i x_i(y_i-\beta_0-\beta_1x_i)=0.
\]

Kết hợp hai điều kiện, ta nhận được công thức quen thuộc:

\[
\boxed{
\hat\beta_1=
\frac{\sum_i(x_i-\bar x)(y_i-\bar y)}
{\sum_i(x_i-\bar x)^2}
}
\]

\[
\boxed{\hat\beta_0=\bar y-\hat\beta_1\bar x.}
\]

Trong đó \(\bar x\) và \(\bar y\) là trung bình mẫu của \(x\) và \(y\). Công thức hệ số góc có thể hiểu là **hiệp phương sai mẫu chưa chuẩn hóa chia cho tổng bình phương độ lệch của \(x\)**. Nếu mọi giá trị \(x_i\) giống nhau, mẫu số bằng 0; ta không thể ước lượng hệ số góc riêng biệt từ dữ liệu đó.

### 3.2. Ví dụ tính tay

Cho ba quan sát giả định:

| Mẫu \(i\) | \(x_i\) | \(y_i\) |
| ---: | ---: | ---: |
| 1 | 1 | 2 |
| 2 | 2 | 3 |
| 3 | 3 | 5 |

Trung bình:

\[
\bar x=\frac{1+2+3}{3}=2,\qquad
\bar y=\frac{2+3+5}{3}=\frac{10}{3}.
\]

Hệ số góc:

\[
\begin{aligned}
\hat\beta_1
&=\frac{(-1)(-4/3)+0(-1/3)+1(5/3)}
{(-1)^2+0^2+1^2}\\
&=\frac{4/3+5/3}{2}
=\frac{3}{2}=1{,}5.
\end{aligned}
\]

Hệ số chặn:

\[
\hat\beta_0=\frac{10}{3}-\frac32(2)
=\frac{10}{3}-3=\frac13.
\]

Vậy đường hồi quy OLS là:

\[
\boxed{\hat y=\frac13+\frac32x.}
\]

### 3.3. Tính dự đoán và phần dư

| \(x_i\) | \(y_i\) | \(\hat y_i=\frac13+\frac32x_i\) | \(e_i=y_i-\hat y_i\) |
| ---: | ---: | ---: | ---: |
| 1 | 2 | \(11/6\approx1{,}8333\) | \(1/6\) |
| 2 | 3 | \(10/3\approx3{,}3333\) | \(-1/3\) |
| 3 | 5 | \(29/6\approx4{,}8333\) | \(1/6\) |

Tổng bình phương phần dư:

\[
SSE=\left(\frac16\right)^2+
\left(-\frac13\right)^2+
\left(\frac16\right)^2
=\frac16.
\]

Do đó:

\[
MSE=\frac{SSE}{3}=\frac1{18},
\qquad RMSE=\sqrt{\frac1{18}}\approx0{,}2357.
\]

Ví dụ này minh họa cách tìm nghiệm và tính sai số trên **chính ba điểm đã fit**. RMSE train nhỏ không tự chứng minh mô hình dự đoán tốt cho các quan sát mới.

## 4. Dạng ma trận: từ một đặc trưng tới nhiều đặc trưng

### 4.1. Viết mô hình bằng vector và ma trận

Với \(n\) quan sát và \(p\) đặc trưng chưa tính intercept, ta thêm một cột 1 vào ma trận thiết kế \(X\):

\[
X=
\begin{bmatrix}
1 & x_{11} & \cdots & x_{1p}\\
1 & x_{21} & \cdots & x_{2p}\\
\vdots & \vdots & \ddots & \vdots\\
1 & x_{n1} & \cdots & x_{np}
\end{bmatrix}_{n\times(p+1)}.
\]

Vector hệ số và vector mục tiêu:

\[
\beta=
\begin{bmatrix}
\beta_0\\\beta_1\\\vdots\\\beta_p
\end{bmatrix},
\qquad
y=
\begin{bmatrix}
y_1\\y_2\\\vdots\\y_n
\end{bmatrix}.
\]

Mô hình viết gọn:

\[
\hat y=X\beta,\qquad e=y-X\beta.
\]

### 4.2. Hàm mục tiêu dạng vector

Tổng bình phương phần dư là:

\[
\boxed{
SSE(\beta)=(y-X\beta)^\mathsf T(y-X\beta)
=\|y-X\beta\|_2^2.
}
\]

Ta cần giải:

\[
\hat\beta=\arg\min_\beta\|y-X\beta\|_2^2.
\]

Khai triển:

\[
SSE(\beta)
=y^\mathsf Ty-2\beta^\mathsf TX^\mathsf Ty
+\beta^\mathsf TX^\mathsf TX\beta.
\]

Lấy gradient theo \(\beta\):

\[
\nabla_\beta SSE
=-2X^\mathsf Ty+2X^\mathsf TX\beta.
\]

Cho gradient bằng vector 0:

\[
\boxed{X^\mathsf TX\hat\beta=X^\mathsf Ty.}
\]

Đây là **phương trình chuẩn** (*normal equations*) của OLS.

Ma trận Hessian của hàm mục tiêu:

\[
\nabla_\beta^2 SSE=2X^\mathsf TX.
\]

Với mọi vector \(v\), ta có \(v^\mathsf TX^\mathsf TXv=\|Xv\|_2^2\ge0\), nên Hessian **nửa xác định dương**. Vì vậy SSE là hàm lồi theo hệ số; một nghiệm thỏa phương trình chuẩn là nghiệm tối ưu toàn cục. Nếu \(X\) full column rank, Hessian xác định dương và nghiệm tối ưu là duy nhất. Nếu thiếu hạng, tồn tại các hướng hệ số khác nhau nhưng không làm thay đổi dự đoán tối ưu.

### 4.3. Nghiệm đóng và điều kiện duy nhất

Nếu các cột của \(X\) độc lập tuyến tính, tức \(X\) có **full column rank** \(p+1\), ma trận \(X^\mathsf TX\) khả nghịch và nghiệm duy nhất:

\[
\boxed{
\hat\beta=(X^\mathsf TX)^{-1}X^\mathsf Ty.
}
\]

Điều kiện này đòi hỏi số quan sát ít nhất bằng số cột của \(X\) và không có cột nào là tổ hợp tuyến tính chính xác của các cột khác.

Nếu \(X\) thiếu hạng (*rank deficient*), \(X^\mathsf TX\) không khả nghịch. Có thể tồn tại nhiều bộ hệ số cho cùng một vector dự đoán tối ưu. Khi đó, giả nghịch đảo Moore–Penrose cho một nghiệm có chuẩn Euclid nhỏ nhất:

\[
\hat\beta=X^+y,
\]

trong đó \(X^+\) là giả nghịch đảo của \(X\). Nghiệm này không có nghĩa mọi hệ số đều được xác định riêng về mặt ý nghĩa; cần xem lại đặc trưng trùng lặp hoặc thiết kế dữ liệu.

### 4.4. Ví dụ ma trận cho ba điểm ở mục 3

Với dữ liệu \(x=(1,2,3)\), \(y=(2,3,5)\):

\[
X=
\begin{bmatrix}
1&1\\
1&2\\
1&3
\end{bmatrix},
\quad
y=
\begin{bmatrix}
2\\3\\5
\end{bmatrix}.
\]

Ta tính:

\[
X^\mathsf TX=
\begin{bmatrix}
3&6\\
6&14
\end{bmatrix},
\qquad
X^\mathsf Ty=
\begin{bmatrix}
10\\23
\end{bmatrix}.
\]

Phương trình chuẩn:

\[
\begin{cases}
3\beta_0+6\beta_1=10,\\
6\beta_0+14\beta_1=23.
\end{cases}
\]

Giải hệ thu được:

\[
\hat\beta_0=\frac13,\qquad
\hat\beta_1=\frac32,
\]

đúng với nghiệm đã tính bằng công thức hồi quy đơn.

## 5. Hiểu nghiệm OLS qua hình học

Mỗi cột của \(X\) là một vector trong không gian \(\mathbb R^n\). Mọi vector dự đoán \(X\beta\) nằm trong **không gian cột** của \(X\), ký hiệu \(\operatorname{Col}(X)\). OLS tìm điểm trong không gian đó gần vector quan sát \(y\) nhất theo khoảng cách Euclid.

~~~mermaid
flowchart TD
    A["Vector mục tiêu y trong Rⁿ"] --> B["Chiếu vuông góc lên Col(X)"]
    B --> C["Vector dự đoán ŷ = Xβ̂"]
    A --> D["Phần dư e = y - ŷ"]
    C --> D
    D --> E["e vuông góc với mọi cột của X"]
~~~

Vì phần dư vuông góc với không gian cột tại nghiệm OLS:

\[
\boxed{X^\mathsf Te=0}
\quad\Longleftrightarrow\quad
X^\mathsf T(y-X\hat\beta)=0.
\]

Nếu mô hình có intercept (cột toàn 1), điều kiện này bao gồm:

\[
\sum_i e_i=0.
\]

Nếu có một đặc trưng \(x_j\), ta còn có:

\[
\sum_i x_{ij}e_i=0.
\]

Đây là các tính chất đại số của nghiệm OLS trên tập fit, không phải bằng chứng rằng phần dư độc lập với mọi biến trong quần thể hay mô hình đã nắm bắt đúng cơ chế sinh dữ liệu.

Khi \(X\) full column rank, ma trận chiếu:

\[
P_X=X(X^\mathsf TX)^{-1}X^\mathsf T,
\qquad \hat y=P_Xy.
\]

Ma trận này chiếu \(y\) lên không gian cột của \(X\). Nếu \(X\) thiếu hạng, có thể định nghĩa phép chiếu bằng giả nghịch đảo; không nên dùng công thức nghịch đảo thông thường.

## 6. Tính nghiệm trong thực hành: không nên tự nghịch đảo ma trận

### 6.1. Vì sao không nên luôn tính \((X^\mathsf TX)^{-1}X^\mathsf Ty\)?

Công thức nghiệm đóng hữu ích để hiểu toán học, nhưng trong tính toán số, **không nên mặc định tính nghịch đảo trực tiếp**:

- Nếu các cột của \(X\) gần phụ thuộc tuyến tính, \(X^\mathsf TX\) có thể rất kém điều kiện.
- Việc lập \(X^\mathsf TX\) làm số điều kiện của ma trận xấu đi; trong chuẩn 2, \(\kappa(X^\mathsf TX)\) xấp xỉ \(\kappa(X)^2\) khi các ma trận có hạng đầy đủ.
- Phép nghịch đảo tốn công và dễ khuếch đại sai số làm tròn.

Chuẩn hóa hoặc đổi đơn vị đặc trưng có thể cải thiện điều kiện số và giúp so sánh thang đo hệ số, nhưng không tự tạo thêm thông tin độc lập nếu các cột đã phụ thuộc tuyến tính. Nếu biến đổi đặc trưng, cần lưu phép biến đổi và diễn giải hệ số theo thang đo tương ứng.

Các phương pháp số thường dùng:

| Phương pháp | Ý tưởng | Khi hữu ích |
| --- | --- | --- |
| QR decomposition | Viết \(X=QR\), giải hệ tam giác liên quan | Phương pháp ổn định, thường dùng cho least squares |
| SVD | Phân rã \(X=U\Sigma V^\mathsf T\) | Phát hiện thiếu hạng, đa cộng tuyến mạnh và tạo giả nghịch đảo |
| Cholesky | Phân rã \(X^\mathsf TX\) nếu ma trận xác định dương | Có thể nhanh, nhưng normal equations vẫn nhạy với điều kiện số |
| Iterative solvers | Tối ưu lặp, ví dụ LSQR | Ma trận lớn, thưa, không muốn tạo \(X^\mathsf TX\) |

Trong NumPy, `numpy.linalg.lstsq` giải bài toán least squares trực tiếp và xử lý tốt hơn việc tự viết nghịch đảo ma trận trong nhiều tình huống.

### 6.2. NumPy: tính OLS cho ví dụ ba điểm

~~~python
import numpy as np

x = np.array([1.0, 2.0, 3.0])
y = np.array([2.0, 3.0, 5.0])

# Cột đầu tiên là intercept.
X = np.column_stack([np.ones_like(x), x])

beta, residuals, rank, singular_values = np.linalg.lstsq(
    X,
    y,
    rcond=None,
)

y_pred = X @ beta
errors = y - y_pred
sse = np.sum(errors ** 2)
mse = np.mean(errors ** 2)
rmse = np.sqrt(mse)
r_squared = 1 - sse / np.sum((y - y.mean()) ** 2)

print("beta:", beta)
print("rank:", rank)
print("predictions:", y_pred)
print("residuals:", errors)
print("SSE:", sse)
print("MSE:", mse)
print("RMSE:", rmse)
print("R-squared:", r_squared)
print("X.T @ residuals:", X.T @ errors)
~~~

Kết quả gần đúng:

~~~text
beta: [0.33333333 1.5]
rank: 2
predictions: [1.83333333 3.33333333 4.83333333]
residuals: [ 0.16666667 -0.33333333  0.16666667]
SSE: 0.1666666667
MSE: 0.0555555556
RMSE: 0.2357022604
R-squared: 0.9642857143
X.T @ residuals: [0. 0.]
~~~

`rank` cho biết hạng số mà thuật toán xác định; `singular_values` giúp xem mức độ phụ thuộc tuyến tính và điều kiện số. `residuals` trả về từ `lstsq` có thể là mảng rỗng trong một số trường hợp; vì vậy, đoạn mã tính SSE trực tiếp từ vector phần dư để có kết quả nhất quán.

### 6.3. scikit-learn: huấn luyện mô hình hồi quy

Với dữ liệu dạng bảng, `LinearRegression` thực hiện hồi quy tuyến tính theo least squares:

~~~python
import numpy as np
from sklearn.linear_model import LinearRegression
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score,
)
from sklearn.model_selection import train_test_split

# df có các cột distance_km, basket_value và delivery_minutes.
feature_columns = ["distance_km", "basket_value"]
X = df[feature_columns]
y = df["delivery_minutes"]

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    random_state=42,
)

model = LinearRegression(fit_intercept=True)
model.fit(X_train, y_train)

prediction = model.predict(X_test)
print("Intercept:", model.intercept_)
print("Coefficients:", dict(zip(feature_columns, model.coef_)))
print("MAE:", mean_absolute_error(y_test, prediction))
print("RMSE:", np.sqrt(mean_squared_error(y_test, prediction)))
print("R2:", r2_score(y_test, prediction))
~~~

Đoạn mã giả định `df` đã có dữ liệu số hợp lệ, không thiếu ở các cột đang dùng. Nếu cần impute, scale hoặc tạo đặc trưng, hãy đặt các phép biến đổi trong `Pipeline` và fit chỉ trên train để tránh leakage. Đặc biệt, cột mục tiêu không được đưa vào `feature_columns`.

`LinearRegression` mặc định ước lượng intercept; không tự thêm cột toàn 1 vào `X` khi vẫn để `fit_intercept=True`. Nếu tự thêm intercept trong ma trận, cần dùng cấu hình tương ứng để không tạo hai cột intercept trùng nhau.

## 7. Giả định của OLS và ý nghĩa thống kê

Cần phân biệt hai việc:

1. **Bài toán tối ưu:** tìm hệ số làm SSE trên dữ liệu quan sát nhỏ nhất.
2. **Suy luận thống kê:** dùng hệ số, sai số chuẩn và kiểm định để nói về tham số trong quần thể.

Ta luôn có thể định nghĩa nghiệm least squares cho một ma trận dữ liệu thích hợp, nhưng diễn giải thống kê đáng tin cần các giả định rõ ràng.

### 7.1. Tuyến tính theo tham số và ma trận đủ hạng

- Mô hình có dạng \(y=X\beta+\varepsilon\), tuyến tính theo hệ số.
- Các cột đặc trưng không phụ thuộc tuyến tính hoàn hảo để hệ số có nghiệm duy nhất.
- Dạng hàm và tập đặc trưng được xác định phù hợp với mục tiêu.

Nếu một cột bằng tổng của hai cột khác, hệ số riêng lẻ không thể xác định duy nhất. Đây là **đa cộng tuyến hoàn hảo**.

### 7.2. Trung bình sai số có điều kiện bằng 0

Một giả định quan trọng cho tính không chệch:

\[
E[\varepsilon\mid X]=0.
\]

Diễn giải: sau khi đã điều kiện theo các đặc trưng trong mô hình, sai số không còn xu hướng có hệ thống phụ thuộc vào chúng. Nếu bỏ sót một biến quan trọng có liên hệ với đặc trưng đã đưa vào, hoặc dùng đặc trưng bị đo sai theo cách có hệ thống, giả định này có thể bị vi phạm.

### 7.3. Phương sai không đổi và không tương quan

Để có định lý Gauss–Markov trong dạng chuẩn, thường giả định:

\[
\operatorname{Var}(\varepsilon\mid X)=\sigma^2 I.
\]

Điều này kết hợp:

- **Homoscedasticity:** phương sai sai số có điều kiện không đổi.
- **Không tương quan giữa sai số các quan sát** theo cấu trúc mô hình đang xét.

Khi các điều kiện Gauss–Markov cùng các giả định tuyến tính và đủ hạng được thỏa, OLS là **BLUE** (*Best Linear Unbiased Estimator*): ước lượng tuyến tính không chệch có phương sai nhỏ nhất trong lớp ước lượng tuyến tính không chệch.

Nếu phương sai thay đổi hoặc sai số tương quan, hệ số OLS vẫn là nghiệm tối thiểu SSE; nhưng công thức sai số chuẩn cổ điển có thể không còn đúng và OLS có thể không hiệu quả nhất. Có thể cân nhắc sai số chuẩn robust, mô hình hóa cấu trúc phương sai hoặc Weighted Least Squares khi có căn cứ.

### 7.4. Phân phối chuẩn có cần để fit OLS không?

**Không cần giả định sai số chuẩn để tính nghiệm OLS.** Nghiệm tối ưu bình phương vẫn được xác định bằng đại số tuyến tính. Giả định sai số chuẩn, kết hợp với các điều kiện khác, thường được dùng để có phân phối t/F chính xác trong mẫu hữu hạn cho kiểm định và khoảng tin cậy cổ điển.

Với mẫu đủ lớn, một số suy luận có thể dựa vào xấp xỉ tiệm cận dưới các điều kiện thích hợp. Không nên kết luận “OLS không dùng được” chỉ vì dữ liệu không chuẩn; cần phân biệt mục tiêu dự đoán, ước lượng hệ số và suy luận.

## 8. Kiểm tra mô hình qua phần dư và đa cộng tuyến

### 8.1. Biểu đồ phần dư theo giá trị dự đoán

Sau khi fit, vẽ \(e_i\) theo \(\hat y_i\):

- Phần dư phân tán ngẫu nhiên quanh 0: phù hợp hơn với giả định dạng hàm đã chọn.
- Hình cong: có thể thiếu thành phần phi tuyến hoặc tương tác.
- Hình phễu: có thể có phương sai sai số thay đổi theo mức dự đoán.
- Các cụm hoặc chuỗi: có thể có nhóm hoặc cấu trúc thời gian chưa được mô hình hóa.

~~~python
import matplotlib.pyplot as plt

residuals = y_train - model.predict(X_train)
fitted = model.predict(X_train)

plt.scatter(fitted, residuals, alpha=0.7)
plt.axhline(0, linestyle="--")
plt.xlabel("Giá trị dự đoán")
plt.ylabel("Phần dư")
plt.title("Phần dư theo giá trị dự đoán")
plt.show()
~~~

Đây là biểu đồ chẩn đoán, không phải một kiểm định duy nhất chứng minh mô hình đúng/sai. Hãy đọc cùng kiến thức miền và cách thu thập dữ liệu.

### 8.2. Ngoại lệ và điểm có ảnh hưởng lớn

Vì OLS bình phương phần dư, một số quan sát có sai số rất lớn có thể ảnh hưởng mạnh đến hệ số. Cần phân biệt:

- **Outlier theo \(y\):** giá trị mục tiêu khác xa phần còn lại.
- **High leverage:** tổ hợp đặc trưng nằm xa trung tâm dữ liệu.
- **Influential point:** bỏ quan sát đó có thể làm hệ số hoặc dự đoán thay đổi đáng kể.

Không tự động xóa ngoại lệ. Trước tiên kiểm tra lỗi nhập liệu, đơn vị, trường hợp nghiệp vụ hiếm nhưng hợp lệ và ảnh hưởng đến mục tiêu. Nếu cần, so sánh OLS với robust regression hoặc mô hình phù hợp hơn, đồng thời báo cáo tiêu chí lựa chọn.

### 8.3. Đa cộng tuyến

Nếu hai đặc trưng gần như mang cùng thông tin, hệ số có thể dao động mạnh khi dữ liệu thay đổi một chút. Dự đoán đôi khi vẫn ổn định trong vùng dữ liệu quan sát, nhưng việc diễn giải từng hệ số riêng trở nên khó tin cậy.

Ví dụ, nếu dữ liệu có cả `distance_km` và `distance_meters = 1000 * distance_km`, hai cột phụ thuộc tuyến tính chính xác. Không thể ước lượng duy nhất hai hệ số riêng khi cả hai cùng được đưa vào với intercept.

Có thể kiểm tra ma trận tương quan, singular values, condition number và VIF (Variance Inflation Factor). Cách xử lý gồm bỏ/ghép đặc trưng dư thừa, thu thập dữ liệu giàu thông tin hơn hoặc dùng regularization nếu mục tiêu phù hợp.

### 8.4. R-squared không thay thế phân tích phần dư

Với mô hình có intercept fit trên train:

\[
R^2=1-\frac{\sum_i(y_i-\hat y_i)^2}
{\sum_i(y_i-\bar y)^2}.
\]

\(R^2\) mô tả tỷ lệ biến thiên quanh trung bình được giải thích bởi mô hình trên tập đang đánh giá. \(R^2\) cao không chứng minh quan hệ nhân quả, không đảm bảo sai số nhỏ ở mọi vùng và không đảm bảo dự đoán tốt ngoài mẫu.

Trên test, \(R^2\) có thể âm nếu mô hình dự đoán kém hơn baseline dùng trung bình của tập train (theo định nghĩa đánh giá tương ứng). Đây không phải lỗi tính toán; nó báo hiệu hiệu năng ngoài mẫu kém.

## 9. Các biến thể khi OLS chưa phù hợp

| Phương pháp | Hàm mục tiêu/ý tưởng | Khi cân nhắc |
| --- | --- | --- |
| OLS | \(\sum_i e_i^2\) | Sai số bình phương phù hợp với mục tiêu và giả định tính toán ổn |
| Weighted Least Squares | \(\sum_i w_i e_i^2\) | Phương sai sai số khác nhau và trọng số có cơ sở |
| Ridge | \(\sum_i e_i^2+\lambda\sum_{j\ge1}\beta_j^2\) | Hệ số không ổn định, đa cộng tuyến; giảm độ lớn hệ số |
| Lasso | \(\sum_i e_i^2+\lambda\sum_{j\ge1}|\beta_j|\) | Muốn regularization có thể đưa một số hệ số về 0 |
| Robust regression | Hàm mất mát ít nhạy hơn với phần dư lớn | Ngoại lệ hợp lệ ảnh hưởng quá mạnh đến OLS |

Với Ridge/Lasso, intercept thường không bị phạt; biểu thức trên đã thể hiện điều đó bằng tổng từ \(j=1\). Các biến thể regularization **không còn là OLS thuần** vì có thêm hạng phạt và thường tạo bias để đổi lấy độ ổn định/khả năng dự đoán.

Weighted Least Squares cần trọng số \(w_i\) có cơ sở từ mô hình phương sai hoặc thiết kế dữ liệu. Không nên tự gán trọng số tùy ý chỉ để một nhóm “quan trọng hơn” mà không định nghĩa rõ mục tiêu.

## 10. Quy trình thực hành OLS có thể tái sử dụng

~~~mermaid
flowchart TD
    A["Xác định y, đơn vị quan sát và thời điểm dự đoán"] --> B["Chọn đặc trưng X, kiểm tra chất lượng và leakage"]
    B --> C["Chia train / validation / test"]
    C --> D["Fit OLS trên train"]
    D --> E["Kiểm tra phần dư, hạng ma trận và đa cộng tuyến"]
    E --> F["So sánh MAE, RMSE, R² và baseline"]
    F --> G["Đánh giá trên test chưa dùng để chọn mô hình"]
    G --> H["Báo cáo hệ số, giới hạn và phạm vi áp dụng"]
~~~

Checklist:

1. Xác định rõ đơn vị của \(y\) và thời điểm các đặc trưng có sẵn.
2. Không đưa nhãn hoặc thông tin tương lai vào \(X\).
3. Kiểm tra thiếu, đơn vị, ngoại lệ và cột trùng/phụ thuộc tuyến tính.
4. Chia dữ liệu theo thời gian/nhóm nếu các quan sát không độc lập.
5. Fit mô hình và mọi phép biến đổi trên train.
6. Đọc phần dư, singular values và condition number.
7. So sánh với baseline và mô hình khác bằng chỉ số phù hợp.
8. Báo cáo cả kết quả ngoài mẫu lẫn các giới hạn của giả định.

## 11. Bài tập tự luyện

Hãy dùng dữ liệu ba điểm ở mục 3 và các công thức đã học. Phần gợi ý nằm bên dưới để người học tự kiểm tra sau khi giải.

### Bài 1 — Tính nghiệm hồi quy đơn

Cho:

| \(x\) | \(y\) |
| ---: | ---: |
| 1 | 2 |
| 2 | 3 |
| 3 | 5 |

a. Tính \(\bar x,\bar y\).

b. Tính \(\hat\beta_1\) và \(\hat\beta_0\).

c. Viết phương trình hồi quy và tính dự đoán tại \(x=4\).

### Bài 2 — Tính SSE và kiểm tra phần dư

Với nghiệm của Bài 1:

a. Tính ba phần dư.

b. Tính SSE và RMSE.

c. Kiểm tra \(\sum_i e_i=0\) và \(\sum_i x_ie_i=0\). Hai điều kiện này có ý nghĩa gì?

### Bài 3 — Phương trình chuẩn

Với ma trận thiết kế và vector mục tiêu:

\[
X=\begin{bmatrix}1&1\\1&2\\1&3\end{bmatrix},
\qquad
y=\begin{bmatrix}2\\3\\5\end{bmatrix},
\]

a. Tính \(X^\mathsf TX\) và \(X^\mathsf Ty\).

b. Viết hệ phương trình chuẩn.

c. Giải hệ và đối chiếu với Bài 1.

### Bài 4 — Nghiệm duy nhất và đa cộng tuyến

Một tập dữ liệu có hai đặc trưng `distance_km` và `distance_meters`, trong đó `distance_meters = 1000 * distance_km` ở mọi dòng.

a. Hai cột này có độc lập tuyến tính không?

b. Ma trận thiết kế có full column rank nếu cùng có intercept không?

c. Vì sao không thể diễn giải riêng hai hệ số theo cách thông thường? Nêu hai hướng xử lý.

### Bài 5 — Giả định và suy luận

Một mô hình OLS có phần dư hình phễu khi vẽ theo giá trị dự đoán.

a. Điều này gợi ý vi phạm giả định nào?

b. Nó có làm cho nghiệm tối thiểu SSE biến mất không?

c. Vì sao sai số chuẩn cổ điển có thể không đáng tin? Nêu một hướng xử lý.

### Bài 6 — Đánh giá ngoài mẫu

Một mô hình có \(R^2_{\text{train}}=0{,}92\), nhưng \(R^2_{\text{test}}=-0{,}10\).

a. Có thể kết luận gì về khả năng khái quát hóa?

b. Vì sao không nên chỉ báo cáo \(R^2\) train?

c. Nêu ba việc cần kiểm tra tiếp theo.

### Gợi ý tự đối chiếu

**Bài 1.** a. \(\bar x=2\), \(\bar y=10/3\). b. \(\hat\beta_1=3/2\), \(\hat\beta_0=1/3\). c. \(\hat y=1/3+(3/2)x\); tại \(x=4\), \(\hat y=19/3\approx6{,}3333\).

**Bài 2.** a. \(e=(1/6,-1/3,1/6)\). b. \(SSE=1/6\); \(RMSE=\sqrt{1/18}\approx0{,}2357\). c. Cả hai tổng bằng 0; phần dư vuông góc với cột intercept và cột \(x\) của ma trận thiết kế, là tính chất đại số của nghiệm OLS có intercept.

**Bài 3.** a. \(X^\mathsf TX=\begin{bmatrix}3&6\\6&14\end{bmatrix}\), \(X^\mathsf Ty=\begin{bmatrix}10\\23\end{bmatrix}\). b. \(3\beta_0+6\beta_1=10\), \(6\beta_0+14\beta_1=23\). c. \(\beta_0=1/3\), \(\beta_1=3/2\).

**Bài 4.** a. Không; cột thứ hai là 1.000 lần cột thứ nhất. b. Không, ma trận có phụ thuộc tuyến tính giữa các cột đặc trưng. c. Có nhiều bộ hệ số cho cùng dự đoán; có thể bỏ một cột dư thừa hoặc dùng giả nghịch đảo/regularization tùy mục tiêu, đồng thời nêu rõ giới hạn diễn giải.

**Bài 5.** a. Gợi ý phương sai sai số thay đổi (*heteroscedasticity*). b. Không; nghiệm least squares vẫn có thể tính, nhưng hiệu quả và suy luận có thể bị ảnh hưởng. c. Sai số chuẩn cổ điển dựa vào giả định phương sai không đổi; cân nhắc sai số chuẩn robust hoặc mô hình hóa phương sai/Weighted Least Squares khi có cơ sở.

**Bài 6.** a. Mô hình có dấu hiệu khái quát hóa kém; trên test dự đoán còn kém hơn baseline trung bình theo định nghĩa \(R^2\). b. \(R^2\) train đo độ khớp trên dữ liệu đã fit, dễ lạc quan và không cho biết hiệu năng dữ liệu mới. c. Kiểm tra leakage, quá khớp/độ phức tạp, khác biệt phân phối train-test, chất lượng nhãn/đặc trưng và cách chia dữ liệu.

## Tổng kết

**Ordinary Least Squares** tìm các hệ số làm tổng bình phương phần dư nhỏ nhất. Với một đặc trưng, nghiệm có công thức theo trung bình và độ lệch; với nhiều đặc trưng, ta viết \(SSE=\|y-X\beta\|_2^2\), suy ra phương trình chuẩn \(X^\mathsf TX\hat\beta=X^\mathsf Ty\). Nghiệm nghịch đảo thông thường chỉ duy nhất khi ma trận thiết kế đủ hạng; trong tính toán thực tế, QR/SVD hoặc `numpy.linalg.lstsq` thường phù hợp hơn tự nghịch đảo. OLS luôn là một bài toán tối ưu trên dữ liệu đã cho, nhưng diễn giải thống kê và khả năng khái quát hóa còn phụ thuộc giả định, chất lượng dữ liệu, chẩn đoán phần dư và đánh giá trên mẫu chưa dùng để fit.
