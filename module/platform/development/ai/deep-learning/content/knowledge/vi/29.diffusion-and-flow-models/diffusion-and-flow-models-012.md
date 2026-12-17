# Tính mật độ xác suất trong normalizing flow bằng phép biến đổi khả nghịch và công thức đổi biến

Normalizing flow là họ mô hình sinh học cách biểu diễn phân phối dữ liệu thông qua một chuỗi phép biến đổi khả nghịch. Mô hình bắt đầu từ một phân phối cơ sở có mật độ xác suất dễ tính, thường là Gaussian chuẩn, rồi biến đổi qua các hàm khả nghịch để tạo ra phân phối phức tạp hơn trong không gian dữ liệu.

Điểm đặc biệt của normalizing flow là có thể tính **mật độ xác suất chính xác** cho một điểm dữ liệu bằng công thức đổi biến (change of variables), miễn là phép biến đổi khả nghịch và log-determinant của Jacobian được tính hiệu quả. Vì vậy, kiến trúc flow phải cân bằng ba yêu cầu: đủ linh hoạt để mô hình hóa dữ liệu, có phép nghịch đảo rõ ràng và có Jacobian determinant dễ tính.

Bài học thuộc chương **Mô hình khuếch tán** của mô-đun **AI_DEEP_LEARNING**. Nội dung tập trung vào tính mật độ xác suất trong normalizing flow bằng phép biến đổi khả nghịch và công thức đổi biến, từ trường hợp một chiều đến chuỗi coupling layers và cách tối ưu log-likelihood bằng PyTorch.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích ý tưởng biến đổi một phân phối cơ sở đơn giản thành phân phối dữ liệu.
2. Phân biệt chiều biến đổi data-to-latent và latent-to-data.
3. Phát biểu công thức change of variables cho mật độ xác suất.
4. Diễn giải vai trò của Jacobian determinant và log absolute determinant.
5. Tính log-likelihood của một mẫu qua nhiều phép biến đổi khả nghịch.
6. Giải thích vì sao log-determinant của các tầng được cộng lại.
7. Phân biệt phép biến đổi khả nghịch với phép biến đổi có Jacobian dễ tính.
8. Tính mật độ cho affine transform và diagonal affine transform.
9. Giải thích cấu trúc triangular Jacobian trong affine coupling layer.
10. Triển khai một coupling flow đơn giản và tính log-probability bằng PyTorch.
11. Huấn luyện flow bằng maximum likelihood và negative log-likelihood.
12. Nhận diện lỗi về chiều biến đổi, dấu log-determinant, tính khả nghịch và ổn định số học.

## 2. Normalizing flow mô hình hóa phân phối như thế nào?

### 2.1. Phân phối cơ sở

Giả sử dữ liệu có \(D\) chiều:

\[
x\in\mathbb{R}^{D}.
\]

Chọn một biến tiềm ẩn \(z\) có phân phối cơ sở dễ tính mật độ, ví dụ Gaussian chuẩn:

\[
z\sim p_Z(z)=\mathcal{N}(0,I).
\]

Mật độ của Gaussian chuẩn là:

\[
p_Z(z)=
\frac{1}{(2\pi)^{D/2}}
\exp\left(-\frac{1}{2}z^\top z\right).
\]

Log-density:

\[
\log p_Z(z)
=
-\frac{D}{2}\log(2\pi)
-\frac{1}{2}\|z\|_2^2.
\]

Ta biết cách tính chính xác \(p_Z(z)\) hoặc \(\log p_Z(z)\). Mục tiêu của flow là xây dựng phép biến đổi để đưa phân phối đơn giản này thành phân phối phức tạp trong không gian dữ liệu.

### 2.2. Hai chiều biểu diễn

Có hai cách mô tả cùng một phép biến đổi:

**Data-to-latent:**

\[
z=f_\theta(x).
\]

Đưa điểm dữ liệu \(x\) về latent \(z\). Cách viết này thuận tiện để tính likelihood của dữ liệu.

**Latent-to-data:**

\[
x=g_\theta(z),\qquad g_\theta=f_\theta^{-1}.
\]

Lấy latent từ phân phối cơ sở rồi biến đổi thành mẫu dữ liệu. Cách viết này thuận tiện để sinh mẫu.

Hai ánh xạ phải là nghịch đảo của nhau:

\[
f_\theta(g_\theta(z))=z,\qquad
g_\theta(f_\theta(x))=x.
\]

Một kiến trúc flow có thể được triển khai theo một chiều thuận và cung cấp hàm inverse cho chiều còn lại. Cần ghi rõ chiều nào đang được gọi là forward trong code, vì các thư viện có thể dùng quy ước khác nhau.

### 2.3. Luồng sinh mẫu

~~~text
Base distribution
z ~ N(0, I)
      │
      ▼
Invertible transform g1
      │
      ▼
Invertible transform g2
      │
      ▼
       ...
      │
      ▼
Invertible transform gK
      │
      ▼
Data sample x = gK(...g2(g1(z)))
~~~

Để tính likelihood của dữ liệu, đi theo chiều ngược lại:

~~~text
Observed data x
      │
      ▼
Invertible transform fK
      │
      ▼
Invertible transform fK-1
      │
      ▼
       ...
      │
      ▼
Invertible transform f1
      │
      ▼
Latent z = f(x)
      │
      ├── Base log-density: log pZ(z)
      │
      └── Sum of log absolute Jacobian determinants
                       │
                       ▼
              Data log-likelihood
~~~

## 3. Công thức đổi biến (change of variables)

### 3.1. Trường hợp một chiều

Với biến ngẫu nhiên liên tục \(X\) có mật độ \(p_X(x)\), xét phép biến đổi khả nghịch:

\[
Z=f(X).
\]

Khi đó mật độ của \(Z\) liên hệ với mật độ của \(X\) qua:

\[
p_Z(z)
=
p_X(x)
\left|\frac{dx}{dz}\right|.
\]

Do \(x=f^{-1}(z)\), ta có:

\[
p_X(x)
=
p_Z(f(x))
\left|\frac{df(x)}{dx}\right|.
\]

Giá trị tuyệt đối xuất hiện vì mật độ luôn không âm, trong khi đạo hàm có thể âm nếu phép biến đổi đảo chiều trục.

### 3.2. Trường hợp nhiều chiều

Với phép biến đổi khả nghịch:

\[
z=f_\theta(x),\qquad
f_\theta:\mathbb{R}^{D}\rightarrow\mathbb{R}^{D},
\]

Jacobian của phép biến đổi là ma trận:

\[
J_f(x)
=
\frac{\partial f_\theta(x)}{\partial x}
=
\begin{bmatrix}
\frac{\partial z_1}{\partial x_1} & \cdots & \frac{\partial z_1}{\partial x_D}\\
\vdots & \ddots & \vdots\\
\frac{\partial z_D}{\partial x_1} & \cdots & \frac{\partial z_D}{\partial x_D}
\end{bmatrix}.
\]

Công thức change of variables:

\[
\boxed{
p_X(x)
=
p_Z(f_\theta(x))
\left|\det J_f(x)\right|
}
\]

Và log-density:

\[
\boxed{
\log p_X(x)
=
\log p_Z(f_\theta(x))
+
\log\left|\det J_f(x)\right|
}
\]

Trong đó:

- \(\log p_Z(f_\theta(x))\) đo độ phù hợp của latent code với phân phối cơ sở.
- \(\log|\det J_f(x)|\) hiệu chỉnh thay đổi thể tích do phép biến đổi.
- Tổng hai thành phần cho log-likelihood chính xác của \(x\) theo mô hình flow.

### 3.3. Tại sao phải có Jacobian determinant?

Một phép biến đổi có thể kéo giãn hoặc nén thể tích trong không gian. Nếu một vùng nhỏ trong không gian \(x\) được ánh xạ thành vùng lớn hơn trong không gian \(z\), mật độ xác suất phải thay đổi tương ứng để bảo toàn xác suất.

Trong nhiều chiều, hệ số thay đổi thể tích cục bộ là:

\[
|\det J_f(x)|.
\]

- Nếu \(|\det J_f(x)|>1\), phép biến đổi data-to-latent làm giãn thể tích cục bộ.
- Nếu \(0<|\det J_f(x)|<1\), phép biến đổi làm co thể tích cục bộ.
- Nếu \(\det J_f(x)=0\), Jacobian suy biến tại điểm đó và phép biến đổi không khả nghịch cục bộ theo định lý hàm ngược.

Log absolute determinant được cộng vào base log-density vì nó điều chỉnh mật độ theo mức thay đổi thể tích.

### 3.4. Kiểm tra dấu công thức

Nếu viết theo chiều latent-to-data:

\[
x=g_\theta(z),
\]

thì:

\[
p_X(x)
=
p_Z(g_\theta^{-1}(x))
\left|\det J_{g_\theta^{-1}}(x)\right|.
\]

Vì Jacobian của hàm nghịch đảo có determinant là nghịch đảo determinant của hàm gốc tại các điểm tương ứng:

\[
\left|\det J_{g}(z)\right|
=
\frac{1}{|\det J_f(x)|},
\]

nên:

\[
\log p_X(x)
=
\log p_Z(z)
-
\log|\det J_g(z)|.
\]

Hai công thức tương đương. Điểm dễ nhầm nhất là dấu cộng/trừ khi đổi chiều:

- Data-to-latent \(z=f(x)\): cộng \(\log|\det J_f(x)|\).
- Latent-to-data \(x=g(z)\): trừ \(\log|\det J_g(z)|\) khi tính log-density của \(x\).

## 4. Log-likelihood qua nhiều phép biến đổi

### 4.1. Composition của flow layers

Một normalizing flow thường gồm \(K\) phép biến đổi khả nghịch:

\[
f=f_K\circ f_{K-1}\circ\cdots\circ f_1.
\]

Đặt:

\[
h_0=x,\qquad h_k=f_k(h_{k-1}),
\]

và:

\[
z=h_K=f(x).
\]

Theo chain rule của Jacobian:

\[
J_f(x)
=
J_{f_K}(h_{K-1})
\cdots
J_{f_2}(h_1)
J_{f_1}(x).
\]

Dùng tính chất determinant của tích ma trận:

\[
\det(AB)=\det(A)\det(B),
\]

ta được:

\[
\log|\det J_f(x)|
=
\sum_{k=1}^{K}
\log|\det J_{f_k}(h_{k-1})|.
\]

Vì vậy:

\[
\boxed{
\log p_X(x)
=
\log p_Z(h_K)
+
\sum_{k=1}^{K}
\log|\det J_{f_k}(h_{k-1})|
}
\]

Mỗi layer chỉ cần trả về output và log absolute determinant của Jacobian tại input layer đó. Tổng log-determinant được cộng dồn trong suốt chuỗi.

### 4.2. Vì sao cộng log-determinant?

Determinant của toàn phép biến đổi là tích determinant của từng layer. Lấy logarithm biến tích thành tổng:

\[
\log\left|\prod_{k=1}^{K}\det J_{f_k}\right|
=
\sum_{k=1}^{K}\log|\det J_{f_k}|.
\]

Điều này giúp tính toán ổn định và cho phép mỗi layer được thiết kế với một công thức log-determinant riêng, không cần dựng Jacobian toàn mạng.

### 4.3. Tính log-likelihood theo batch

Với batch gồm \(B\) mẫu:

\[
X=\{x_1,\ldots,x_B\},
\]

mỗi mẫu có log-density riêng:

\[
\log p_X(x_i)
=
\log p_Z(f(x_i))
+
\sum_k \log|\det J_{f_k}(h_{k-1}^{(i)})|.
\]

Negative log-likelihood trung bình:

\[
\mathcal{L}_{\mathrm{NLL}}
=
-\frac{1}{B}
\sum_{i=1}^{B}\log p_X(x_i).
\]

Huấn luyện maximum likelihood tương đương tối thiểu hóa NLL.

### 4.4. Exact likelihood có nghĩa gì?

Khi base density được tính chính xác, mỗi layer khả nghịch và log-determinant được tính chính xác, mô hình cho log-likelihood chính xác theo phân phối liên tục đã định nghĩa.

"Exact" ở đây nói về việc không cần ước lượng likelihood bằng variational lower bound hoặc sampling approximation cho phép đổi biến. Nó không có nghĩa:

- Mô hình biểu diễn hoàn hảo phân phối dữ liệu thật.
- Log-likelihood trên dữ liệu hữu hạn không có sai số thống kê.
- Mọi phép tính dấu phẩy động đều không có sai số số học.
- Dữ liệu rời rạc có thể dùng trực tiếp continuous density mà không cần xử lý.

## 5. Ví dụ affine transform một chiều

### 5.1. Định nghĩa phép biến đổi

Xét:

\[
z=f(x)=ax+b,\qquad a\ne0.
\]

Đạo hàm:

\[
\frac{dz}{dx}=a.
\]

Nếu \(z\) có mật độ cơ sở \(p_Z(z)\), thì:

\[
p_X(x)=p_Z(ax+b)|a|.
\]

Log-density:

\[
\log p_X(x)
=
\log p_Z(ax+b)+\log|a|.
\]

### 5.2. Ví dụ số

Giả sử:

\[
z=2x+1,\qquad z\sim\mathcal{N}(0,1).
\]

Với quan sát \(x=0.5\):

\[
z=2(0.5)+1=2.
\]

Log-density:

\[
\log p_X(0.5)
=
\log p_Z(2)+\log 2.
\]

Gaussian chuẩn có:

\[
\log p_Z(2)
=
-\frac{1}{2}\log(2\pi)-\frac{1}{2}(2)^2.
\]

Do đó:

\[
\log p_X(0.5)
=
-\frac{1}{2}\log(2\pi)-2+\log2.
\]

Hệ số \(\log2\) là hiệu chỉnh thể tích do phép biến đổi data-to-latent có độ dốc 2.

### 5.3. Diễn giải

Phép biến đổi \(z=2x+1\) kéo giãn trục x theo hệ số 2. Một khoảng nhỏ trong không gian x tương ứng khoảng lớn gấp đôi trong không gian z. Để bảo toàn xác suất, mật độ trên x tăng gấp đôi so với mật độ base tại điểm z tương ứng.

Nếu quên Jacobian term \(\log|a|\), mô hình sẽ tính sai likelihood dù phép biến đổi và base density đều đúng.

## 6. Diagonal affine flow

### 6.1. Phép biến đổi

Với vector \(x\in\mathbb{R}^{D}\), xét:

\[
z=s\odot x+b,
\]

trong đó \(s,b\in\mathbb{R}^{D}\), \(\odot\) là phép nhân từng phần tử và mọi \(s_i\ne0\).

Jacobian là ma trận diagonal:

\[
J_f(x)=
\begin{bmatrix}
s_1&0&\cdots&0\\
0&s_2&\cdots&0\\
\vdots&\vdots&\ddots&\vdots\\
0&0&\cdots&s_D
\end{bmatrix}.
\]

Do đó:

\[
\det J_f(x)=\prod_{i=1}^{D}s_i,
\]

và:

\[
\boxed{
\log|\det J_f(x)|
=
\sum_{i=1}^{D}\log|s_i|
}
\]

### 6.2. Vì sao diagonal flow còn hạn chế?

Diagonal affine transform chỉ co giãn và dịch chuyển từng chiều độc lập. Nó không thể trực tiếp xoay hoặc mô hình hóa tương quan phức tạp giữa các chiều nếu không có các phép biến đổi khác.

Có thể xếp nhiều layer với permutation hoặc mixing transforms để tăng khả năng biểu diễn. Tuy nhiên, một phép trộn tổng quát có thể làm determinant tốn kém; kiến trúc flow cần chọn cấu trúc sao cho log-determinant vẫn hiệu quả.

## 7. Điều kiện thiết kế một flow layer

Một layer dùng trong normalizing flow cần đáp ứng:

1. **Khả nghịch:** với output hợp lệ, có thể khôi phục duy nhất input.
2. **Cùng số chiều:** phép biến đổi cơ bản ánh xạ từ \(\mathbb{R}^{D}\) sang \(\mathbb{R}^{D}\) để Jacobian là ma trận vuông.
3. **Khả vi:** cần Jacobian tồn tại tại các điểm được xét, ít nhất gần như khắp nơi theo mục tiêu mô hình.
4. **Jacobian determinant tính được:** không chỉ khả nghịch mà log absolute determinant phải có chi phí chấp nhận được.
5. **Ổn định số:** scale và determinant không nên quá lớn hoặc quá gần 0.
6. **Inverse có thể tính:** sinh mẫu cần ánh xạ từ latent về data.

Một mạng neural thông thường không tự động là flow. Ví dụ, Linear/ReLU có thể làm mất thông tin vì ReLU ánh xạ mọi giá trị âm thành 0; max pooling cũng làm mất vị trí/giá trị. Các phép biến đổi đó không khả nghịch nếu không có cấu trúc bổ sung.

### 7.1. Trade-off giữa biểu diễn và chi phí

Một phép biến đổi tổng quát có thể rất linh hoạt nhưng Jacobian determinant có chi phí cao. Một phép biến đổi có Jacobian triangular hoặc diagonal cho determinant đơn giản hơn, nhưng cấu trúc cần được xếp lớp để đủ expressive.

Thiết kế flow thường tìm cách:

- Tạo mixing giữa các chiều qua permutation hoặc invertible linear transforms.
- Dùng coupling layers để có inverse trực tiếp.
- Dùng triangular Jacobian để tính determinant bằng tích đường chéo.
- Giới hạn scale để tránh số mũ quá lớn hoặc quá nhỏ.

## 8. Affine coupling layer và RealNVP

### 8.1. Chia vector thành hai phần

Chia input thành:

\[
x=(x_a,x_b).
\]

Affine coupling layer giữ nguyên phần thứ nhất và biến đổi phần thứ hai bằng scale và shift phụ thuộc vào \(x_a\):

\[
y_a=x_a,
\]

\[
y_b=x_b\odot\exp(s(x_a))+t(x_a).
\]

Trong đó \(s(\cdot)\) và \(t(\cdot)\) có thể là neural networks. Chúng không cần khả nghịch vì chỉ tạo tham số cho phép biến đổi; tính khả nghịch được bảo đảm bởi cấu trúc coupling.

### 8.2. Công thức nghịch đảo

Vì \(y_a=x_a\), ta có thể tính lại scale và shift từ \(y_a\):

\[
x_a=y_a,
\]

\[
x_b=
(y_b-t(y_a))\odot\exp(-s(y_a)).
\]

Vì vậy layer có inverse rõ ràng, miễn là scale hữu hạn và phép exponential không bị underflow/overflow.

### 8.3. Jacobian triangular

Jacobian của phép biến đổi theo thứ tự \((x_a,x_b)\) sang \((y_a,y_b)\) có dạng block triangular:

\[
J=
\begin{bmatrix}
I&0\\
\frac{\partial y_b}{\partial x_a}&
\operatorname{diag}(\exp(s(x_a)))
\end{bmatrix}.
\]

Determinant của ma trận block triangular bằng tích determinant của các block trên đường chéo:

\[
\det J
=
\det(I)
\prod_i\exp(s_i(x_a)).
\]

Suy ra:

\[
\boxed{
\log|\det J|
=
\sum_i s_i(x_a)
}
\]

Đây là ưu điểm chính: dù \(s\) và \(t\) là neural networks phức tạp, log-determinant không cần tính Jacobian đầy đủ.

### 8.4. Tại sao cần đổi mask hoặc permutation?

Trong một coupling layer, một phần vector được giữ nguyên, phần còn lại được biến đổi. Nếu luôn giữ nguyên cùng một nhóm chiều, các chiều đó không bao giờ được biến đổi trực tiếp.

Có thể xếp nhiều layer và luân phiên mask:

~~~text
Layer 1: giữ nhóm A, biến đổi nhóm B
                  │
                  ▼
           Permutation / mask swap
                  │
                  ▼
Layer 2: giữ nhóm B, biến đổi nhóm A
                  │
                  ▼
           Permutation / mask swap
                  │
                  ▼
                ...
~~~

Sau nhiều layer, tất cả chiều có thể lần lượt được biến đổi và thông tin giữa các chiều được trộn. RealNVP là một họ kiến trúc dùng affine coupling layers cùng các phép permutation/scale phù hợp.

### 8.5. Scale stabilization

Nếu \(s\) có giá trị quá lớn, \(\exp(s)\) có thể overflow; nếu quá âm, scale có thể gần 0 và inverse trở nên không ổn định. Một cách đơn giản là giới hạn scale:

\[
s_{\mathrm{bounded}}=c\tanh(s_{\mathrm{raw}}),
\]

với \(c>0\) được chọn trong cấu hình. Cách giới hạn cụ thể phụ thuộc kiến trúc; cần theo dõi scale, log-determinant và gradient trong huấn luyện.

## 9. Tính log-density trong PyTorch

### 9.1. Base Gaussian log-density

Với latent \(z\) có shape [B,D], log-density theo từng mẫu là tổng log-density từng chiều:

~~~python
import math
import torch


def standard_normal_logprob(z):
    log_two_pi = math.log(2.0 * math.pi)
    return -0.5 * (z.square() + log_two_pi).sum(dim=1)


z = torch.randn(5, 4)
log_pz = standard_normal_logprob(z)
print(log_pz.shape)  # [5]
~~~

Không nên lấy trung bình theo chiều feature khi tính log-density của một vector độc lập. Các chiều độc lập có log-density cộng lại để cho joint log-density.

### 9.2. Diagonal affine transform

Ví dụ sau dùng tham số scale và shift học được. Scale được biểu diễn qua log-scale để luôn dương:

~~~python
import torch
import torch.nn as nn


class DiagonalAffineFlow(nn.Module):
    def __init__(self, dim):
        super().__init__()
        self.log_scale = nn.Parameter(torch.zeros(dim))
        self.shift = nn.Parameter(torch.zeros(dim))

    def forward(self, x):
        z = x * torch.exp(self.log_scale) + self.shift
        logdet = self.log_scale.sum().expand(x.shape[0])
        return z, logdet

    def inverse(self, z):
        x = (z - self.shift) * torch.exp(-self.log_scale)
        return x


layer = DiagonalAffineFlow(dim=4)
x = torch.randn(8, 4)
z, logdet = layer(x)
x_recovered = layer.inverse(z)

print(z.shape, logdet.shape)
print(torch.max(torch.abs(x - x_recovered)).item())
~~~

Vì phép biến đổi data-to-latent là \(z=x\odot\exp(a)+b\), log-determinant bằng tổng các log-scale \(a_i\), giống công thức trong lớp.

### 9.3. Affine coupling layer

Ví dụ dưới đây dùng mask để giữ một phần chiều và biến đổi phần còn lại. Mạng điều kiện chỉ nhận phần được giữ, nên inverse có thể tính lại cùng scale/shift từ output.

~~~python
import torch
import torch.nn as nn


class AffineCoupling(nn.Module):
    def __init__(self, dim, mask, hidden_dim=128, scale_limit=2.0):
        super().__init__()

        if mask.numel() != dim:
            raise ValueError("mask phải có đúng dim phần tử")

        self.register_buffer("mask", mask.float().view(1, dim))
        self.scale_limit = scale_limit

        self.conditioner = nn.Sequential(
            nn.Linear(dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, 2 * dim),
        )

    def _scale_shift(self, x):
        masked_x = x * self.mask
        raw_scale, shift = self.conditioner(masked_x).chunk(2, dim=1)

        transform_mask = 1.0 - self.mask
        scale = self.scale_limit * torch.tanh(raw_scale)
        scale = scale * transform_mask
        shift = shift * transform_mask

        return scale, shift, masked_x, transform_mask

    def forward(self, x):
        scale, shift, masked_x, transform_mask = self._scale_shift(x)

        y = masked_x + transform_mask * (
            x * torch.exp(scale) + shift
        )
        logdet = scale.sum(dim=1)

        return y, logdet

    def inverse(self, y):
        scale, shift, masked_y, transform_mask = self._scale_shift(y)

        x = masked_y + transform_mask * (
            (y - shift) * torch.exp(-scale)
        )
        return x


dim = 4
mask_a = torch.tensor([1, 1, 0, 0], dtype=torch.float32)
mask_b = 1.0 - mask_a

flow_layer_a = AffineCoupling(dim, mask_a)
flow_layer_b = AffineCoupling(dim, mask_b)

x = torch.randn(8, dim)
y, logdet_a = flow_layer_a(x)
z, logdet_b = flow_layer_b(y)
x_recovered = flow_layer_a.inverse(flow_layer_b.inverse(z))
total_logdet = logdet_a + logdet_b

print(z.shape, total_logdet.shape)
print(torch.max(torch.abs(x - x_recovered)).item())
~~~

Đây là một coupling layer cho vector. Trong mô hình thực tế, cần xếp nhiều layer với mask/permutation luân phiên để tất cả chiều được biến đổi. Scale được giới hạn bằng tanh nhằm giảm nguy cơ exponential quá lớn; giới hạn này cũng ảnh hưởng độ linh hoạt của phép biến đổi và cần được chọn bằng thực nghiệm.

### 9.4. Ghép nhiều coupling layers thành flow

~~~python
class VectorFlow(nn.Module):
    def __init__(self, dim, hidden_dim=128, num_layers=6):
        super().__init__()

        if dim < 2:
            raise ValueError("dim phải >= 2")
        if num_layers < 1:
            raise ValueError("num_layers phải >= 1")

        self.dim = dim
        masks = []
        first = torch.tensor(
            [1.0] * (dim // 2) + [0.0] * (dim - dim // 2)
        )

        for index in range(num_layers):
            masks.append(first if index % 2 == 0 else 1.0 - first)

        self.layers = nn.ModuleList([
            AffineCoupling(
                dim=dim,
                mask=mask,
                hidden_dim=hidden_dim,
            )
            for mask in masks
        ])

    def forward(self, x):
        z = x
        total_logdet = x.new_zeros(x.shape[0])

        for layer in self.layers:
            z, logdet = layer(z)
            total_logdet = total_logdet + logdet

        return z, total_logdet

    def inverse(self, z):
        x = z

        for layer in reversed(self.layers):
            x = layer.inverse(x)

        return x

    def log_prob(self, x):
        z, logdet = self.forward(x)
        base_logprob = standard_normal_logprob(z)
        return base_logprob + logdet

    @torch.no_grad()
    def sample(self, num_samples):
        parameter = next(self.parameters())
        z = torch.randn(
            num_samples,
            self.dim,
            device=parameter.device,
            dtype=parameter.dtype,
        )
        return self.inverse(z)


flow = VectorFlow(dim=4, hidden_dim=64, num_layers=6)
x = torch.randn(32, 4)

log_prob = flow.log_prob(x)
z, total_logdet = flow(x)
x_recovered = flow.inverse(z)
print(log_prob.shape)  # [32]
print(torch.max(torch.abs(x - x_recovered)).item())
print(flow.sample(16).shape)
~~~

Trong flow tổng quát, sampling lấy z từ base distribution rồi gọi inverse theo thứ tự layer ngược lại. Log-determinant khi tính likelihood đi theo chiều data-to-latent và được cộng dồn tại từng layer.

### 9.5. Huấn luyện maximum likelihood

Với batch dữ liệu liên tục:

~~~python
flow = VectorFlow(dim=4, hidden_dim=64, num_layers=6)
optimizer = torch.optim.Adam(flow.parameters(), lr=1e-3)

for batch in train_loader:
    inputs = batch[0] if isinstance(batch, (tuple, list)) else batch
    inputs = inputs.float()

    optimizer.zero_grad(set_to_none=True)

    log_prob = flow.log_prob(inputs)
    loss = -log_prob.mean()

    loss.backward()
    optimizer.step()
~~~

Trong dự án thực tế, cần đưa model và batch lên cùng device, theo dõi validation NLL, kiểm tra gradient và lưu preprocessing cùng checkpoint. Dữ liệu đầu vào phải có dimension khớp với flow. Không fit preprocessing trên validation/test.

## 10. Đánh giá mô hình bằng log-likelihood

### 10.1. Negative log-likelihood

Một metric phổ biến là average negative log-likelihood:

\[
\operatorname{NLL}
=
-\frac{1}{N}\sum_{i=1}^{N}\log p_\theta(x_i).
\]

NLL thấp hơn nghĩa là mô hình gán mật độ cao hơn cho dữ liệu đánh giá theo cùng quy ước và cùng preprocessing.

Cần nêu đơn vị: log-density của dữ liệu liên tục phụ thuộc đơn vị đo và phép scale. Nếu đổi đơn vị hoặc normalization, log-likelihood thay đổi theo Jacobian của preprocessing.

### 10.2. Bits per dimension

Với dữ liệu ảnh có D chiều, có thể báo cáo bits per dimension:

\[
\operatorname{bpd}
=
-\frac{1}{D\log 2}\log p_\theta(x)
\]

theo quy ước log-density và preprocessing được công bố. Với dữ liệu ảnh rời rạc, cần mô tả dequantization hoặc cách chuyển từ discrete observations sang continuous density.

### 10.3. Dữ liệu rời rạc và dequantization

Công thức flow ở trên giả định biến liên tục có density theo Lebesgue measure. Pixel ảnh nguyên từ 0 đến 255 là dữ liệu rời rạc; không thể xem trực tiếp continuous density như xác suất khối của từng giá trị pixel mà không có quy trình thích hợp.

Một cách thường dùng là dequantization: thêm nhiễu nhỏ vào giá trị rời rạc để tạo biến liên tục, sau đó mô hình hóa mật độ liên tục. Cách dequantization và correction term phải được nêu rõ khi báo cáo likelihood.

Với pixel nguyên \(x\in\{0,\ldots,255\}^{D}\), uniform dequantization có thể lấy:

\[
u\sim\operatorname{Uniform}([0,1)^D),\qquad
y=\frac{x+u}{256}.
\]

Xét một ô lượng tử hóa có thể tích \(256^{-D}\), xác suất khối rời rạc liên hệ với continuous density bởi:

\[
p_{\mathrm{disc}}(x)
=
256^{-D}\mathbb{E}_{u}[p_{\mathrm{cont}}((x+u)/256)].
\]

Do logarithm là hàm lõm, Jensen cho một cận dưới thường dùng khi huấn luyện:

\[
\log p_{\mathrm{disc}}(x)
\geq
\mathbb{E}_{u}[\log p_{\mathrm{cont}}((x+u)/256)]
-D\log256.
\]

Vì vậy, likelihood của continuous flow trên dữ liệu đã dequantize không được đồng nhất trực tiếp với xác suất khối rời rạc; cần nêu rõ correction term và cách lấy mẫu nhiễu dequantization.

### 10.4. So sánh công bằng

Khi so sánh flow models, giữ nhất quán:

- Dataset split và preprocessing.
- Quy ước log base và reduction.
- Dequantization protocol nếu dữ liệu rời rạc.
- Kích thước input và số chiều.
- Kiến trúc base distribution.
- Số flow layers và parameter budget nếu phù hợp.
- Cách tính validation/test NLL.

Likelihood cao hơn không phải lúc nào cũng tương đương sample perceptual quality tốt hơn. Cần đánh giá cả mẫu sinh và mục tiêu ứng dụng.

## 11. Những giới hạn và lựa chọn kiến trúc

### 11.1. Jacobian đầy đủ quá tốn kém

Với input D chiều, Jacobian là ma trận \(D\times D\). Tính determinant tổng quát có chi phí cao, thường tăng theo bậc ba của D với thuật toán phân rã ma trận thông thường.

Với ảnh có hàng nghìn hoặc hàng triệu chiều, không thể dựng và tính determinant đầy đủ cho mỗi mẫu trong mỗi batch một cách thực dụng.

Các kiến trúc flow giải quyết bằng cấu trúc đặc biệt:

- Diagonal Jacobian: determinant là tích các diagonal entries.
- Triangular Jacobian: determinant là tích phần tử đường chéo.
- Coupling layers: tạo Jacobian block-triangular.
- Invertible 1×1 convolution: có thể dùng log-determinant của ma trận channel nhỏ thay cho toàn bộ Jacobian ảnh.

### 11.2. Khả nghịch làm giới hạn kiến trúc

Các phép biến đổi làm mất thông tin như pooling hoặc ReLU thông thường không thể dùng trực tiếp như một layer flow khả nghịch. Một số kiến trúc dùng squeeze, permutation, invertible convolution hoặc augmentation để thay đổi cách tổ chức chiều mà vẫn giữ điều kiện cần.

### 11.3. Chi phí inverse

Một flow tốt cho likelihood cũng cần inverse khả thi để sampling. Nếu inverse đòi giải một hệ phi tuyến không có nghiệm đóng hoặc phải tối ưu lặp tốn kém, sampling có thể chậm và khó ổn định.

### 11.4. Numerical stability

Những vấn đề thường gặp:

- Scale quá lớn khiến exponential overflow.
- Scale quá nhỏ khiến inverse nhạy với sai số.
- Determinant rất nhỏ làm log-density cực âm.
- Cộng nhiều log-determinant có thể tạo giá trị lớn.
- Dtype thấp có thể làm sai số tích lũy đáng kể.

Có thể dùng bounded scale, float32 hoặc độ chính xác cao hơn khi cần, gradient clipping nếu phù hợp và theo dõi phân bố log-determinant theo layer.

## 12. Các lỗi thường gặp

**Dùng sai dấu Jacobian.** Nếu flow code ánh xạ x→z, cộng log absolute determinant. Nếu code ánh xạ z→x, trừ log absolute determinant khi tính log-density.

**Dùng determinant thay cho absolute determinant.** Density cần hệ số không âm; công thức sử dụng \(|\det J|\), và log sử dụng \(\log|\det J|\).

**Quên log-determinant của một layer.** Log-density cuối phải gồm base log-density và tổng log-determinant của mọi layer.

**Tính determinant toàn ma trận không cần thiết.** Chọn kiến trúc có Jacobian diagonal/triangular hoặc công thức logdet hiệu quả.

**Cho rằng mọi neural network đều khả nghịch.** ReLU, pooling và nhiều phép biến đổi thông thường làm mất thông tin.

**Không kiểm tra inverse.** Với một input, tính z=f(x), sau đó x_reconstructed=f_inverse(z); sai số phải gần mức sai số số học cho cấu hình ổn định.

**Sai thứ tự inverse.** Nếu forward áp dụng f1 rồi f2 rồi f3, inverse phải áp dụng f3 inverse, f2 inverse rồi f1 inverse.

**Coupling mask không đổi.** Nếu luôn giữ nguyên cùng một nhóm chiều, một số chiều có thể không được biến đổi trực tiếp. Luân phiên mask hoặc permutation.

**Scale không ổn định.** exp(scale) có thể overflow/underflow. Theo dõi scale và logdet, cân nhắc bounded parameterization.

**Cộng log-density sai chiều.** Với tensor [B,D], thường cộng theo D để thu log-density [B]. Không lấy trung bình chiều feature nếu mục tiêu là joint log-density.

**Không xử lý dữ liệu rời rạc.** Continuous likelihood cần dequantization hoặc một mô hình xác suất rời rạc phù hợp.

**So sánh NLL sau preprocessing khác nhau.** Đổi scale/đơn vị làm thay đổi log-density; cần công bố preprocessing và correction tương ứng.

## 13. Bài tập thực hành

### Bài 1. Change of variables một chiều

Cho phép biến đổi:

\[
z=3x-2,\qquad z\sim\mathcal{N}(0,1).
\]

1. Tính đạo hàm \(dz/dx\).
2. Viết công thức \(p_X(x)\).
3. Viết \(\log p_X(x)\).
4. Tính latent z khi \(x=1\).

### Bài 2. Diagonal affine flow

Với:

\[
z=
\begin{bmatrix}
2&0\\
0&0.5
\end{bmatrix}x+b,
\]

1. Viết Jacobian.
2. Tính determinant và log absolute determinant.
3. Giải thích vì sao phép biến đổi khả nghịch.
4. Điều gì xảy ra nếu scale thứ hai bằng 0?

### Bài 3. Composition của hai flow layers

Giả sử layer 1 có log-determinant bằng 0.7 và layer 2 có log-determinant bằng -0.2 tại các điểm trung gian tương ứng. Base log-density của latent cuối là -3.5.

Tính log-density của dữ liệu sau hai layer. Giải thích tại sao hai log-determinant được cộng.

### Bài 4. Affine coupling layer

Cho:

\[
y_a=x_a,\qquad
y_b=x_b\exp(s(x_a))+t(x_a).
\]

1. Viết công thức inverse.
2. Viết cấu trúc block Jacobian.
3. Tính log absolute determinant.
4. Giải thích vì sao conditioner không cần khả nghịch.

### Bài 5. Phân tích lỗi code

Một flow ánh xạ x→z nhưng code tính:

\[
\log p_X(x)=\log p_Z(z)-\log|\det J_f(x)|.
\]

1. Dấu nào sai?
2. Viết công thức đúng.
3. Khi nào dấu trừ xuất hiện?

### Bài 6. Thiết kế thí nghiệm

Thiết kế một thí nghiệm huấn luyện vector flow bằng maximum likelihood. Nêu base distribution, coupling layers, cách tính NLL, kiểm tra inverse, split dữ liệu và các giá trị cần log để phát hiện numerical instability.

### Gợi ý tự đối chiếu

**Bài 1.**

\[
\frac{dz}{dx}=3.
\]

\[
p_X(x)=p_Z(3x-2)\cdot3,
\]

\[
\log p_X(x)=\log p_Z(3x-2)+\log3.
\]

Với x=1, z=1. Hệ số Jacobian là 3 vì phép biến đổi data-to-latent kéo giãn trục theo hệ số 3.

**Bài 2.**

Jacobian là ma trận diagonal có phần tử 2 và 0.5. Determinant bằng \(2(0.5)=1\), log absolute determinant bằng 0. Phép biến đổi khả nghịch vì cả hai scale đều khác 0. Nếu scale thứ hai bằng 0, một chiều bị sụp và không thể khôi phục duy nhất input.

**Bài 3.**

\[
\log p_X(x)=-3.5+0.7-0.2=-3.0.
\]

Log-determinant của composition là tổng log-determinant từng layer vì determinant của tích Jacobian bằng tích determinant, còn logarithm biến tích thành tổng.

**Bài 4.**

\[
x_a=y_a,\qquad
x_b=(y_b-t(y_a))\odot\exp(-s(y_a)).
\]

Jacobian là block triangular với block đường chéo I và diag(exp(s)). Vì vậy log absolute determinant là tổng các phần tử s. Conditioner chỉ tạo scale/shift từ phần được giữ nguyên; inverse tính lại cùng tham số từ phần đó nên conditioner không cần tự khả nghịch.

**Bài 5.**

Dấu trừ sai nếu f ánh xạ x→z. Công thức đúng là:

\[
\log p_X(x)=\log p_Z(f(x))+\log|\det J_f(x)|.
\]

Dấu trừ xuất hiện khi viết theo chiều z→x bằng Jacobian của hàm sinh g, tức \(\log p_X(x)=\log p_Z(z)-\log|\det J_g(z)|\).

**Bài 6.**

Chọn Gaussian chuẩn làm base, xếp nhiều affine coupling layers với mask luân phiên, tính log-probability bằng base log-density cộng tổng logdet, tối ưu mean NLL. Chia train/validation/test độc lập; kiểm tra round-trip reconstruction và logdet; log NLL, gradient norm, scale range, logdet từng layer, seed và cấu hình. Đánh giá test sau khi khóa cấu hình.

## 14. Checklist tính mật độ xác suất trong normalizing flow

- **Xác định base distribution:** dạng phân phối, số chiều và công thức log-density.
- **Chốt chiều biến đổi:** data-to-latent hay latent-to-data.
- **Đảm bảo khả nghịch:** có inverse duy nhất và triển khai được.
- **Tính Jacobian:** xác định dạng diagonal, triangular hoặc cấu trúc đặc biệt.
- **Tính log absolute determinant:** đúng chiều và đúng dấu.
- **Ghép nhiều layer:** cộng logdet theo từng layer tại đúng trạng thái trung gian.
- **Kiểm tra round-trip:** inverse(forward(x)) gần bằng x.
- **Huấn luyện maximum likelihood:** tối thiểu hóa negative log-likelihood trung bình.
- **Theo dõi numerical stability:** scale, logdet, gradient và NaN/Inf.
- **Xử lý dữ liệu rời rạc:** dequantization hoặc likelihood rời rạc phù hợp.
- **Đánh giá công bằng:** cùng preprocessing, đơn vị, split và protocol.
- **Tái lập:** lưu kiến trúc, base distribution, flow parameters, preprocessing, seed và checkpoint.

**Ghi nhớ:** Normalizing flow biến dữ liệu qua một chuỗi phép biến đổi khả nghịch để đưa về một phân phối cơ sở có mật độ dễ tính. Với chiều data-to-latent \(z=f(x)\), log-density của dữ liệu bằng base log-density cộng log absolute determinant của Jacobian. Khi ghép nhiều layer, log-determinant của composition là tổng log-determinant từng layer. Affine coupling layers tạo Jacobian block-triangular, nhờ đó tính logdet hiệu quả mà vẫn dùng conditioner phi tuyến. Huấn luyện flow bằng maximum likelihood đòi hỏi kiểm tra đúng chiều, dấu Jacobian, inverse, numerical stability và cách xử lý dữ liệu liên tục/rời rạc.

