# Trị riêng, trị kỳ dị và trực giác về giảm chiều dữ liệu

Trong học sâu, một ảnh có thể được biểu diễn bằng hàng nghìn giá trị pixel, một câu bằng các vector embedding nhiều chiều, còn dữ liệu cảm biến bằng hàng trăm đặc trưng theo thời gian. Nhiều chiều trong số đó có thể mang thông tin trùng lặp, nhiễu hoặc ít hữu ích cho bài toán. **Giảm chiều** tìm một biểu diễn gọn hơn nhưng vẫn giữ lại cấu trúc quan trọng của dữ liệu.

Hai công cụ toán học giúp hiểu quá trình này là **trị riêng (eigenvalue)** và **trị kỳ dị (singular value)**. Chúng cũng giúp phân tích lớp tuyến tính, cách một mạng nơ-ron khuếch đại tín hiệu và mức độ dư thừa của các biểu diễn học được. Đây là phần nền tảng cho việc **thiết kế, huấn luyện và đánh giá mạng nơ-ron trên ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, đặc biệt khi cần so sánh các kiến trúc hoặc kiểm chứng tác dụng của bước giảm chiều bằng thực nghiệm.

## 1. Hình dung bài toán trước khi viết công thức

Giả sử mỗi điểm dữ liệu có hai đặc trưng: chiều cao và chiều dài cánh tay. Hai đặc trưng thường tăng cùng nhau, nên các điểm trên mặt phẳng có xu hướng nằm dọc một dải chéo. Nếu phải giữ lại một con số để mô tả mỗi người, hướng dọc theo dải chéo sẽ hữu ích hơn hướng vuông góc với dải đó.


```text
Đặc trưng 2
    ^
    |              ·  ·
    |           ·  ·
    |        ·  ·         Hướng biến thiên lớn
    |      ·  ·                 /
    |   ·  ·                  /
    | ·                     /
    +--------------------------------> Đặc trưng 1
```


Phép giảm chiều tuyến tính tìm một số hướng mới, rồi **chiếu dữ liệu** lên các hướng đó. Thay vì lưu hai tọa độ ban đầu, ta lưu vị trí dọc theo một trục mới. Cái giá phải trả là mất thông tin theo những hướng bị bỏ.

Để quyết định giữ hướng nào, cần trả lời hai câu hỏi:

1. Một phép biến đổi tuyến tính kéo giãn hoặc đảo chiều những hướng nào? Đây là trực giác của **vector riêng và trị riêng**.
2. Một ma trận bất kỳ kéo giãn mạnh nhất những hướng đầu vào nào? Đây là trực giác của **vector kỳ dị và trị kỳ dị**, dẫn đến phân rã SVD và PCA.

## 2. Vector riêng và trị riêng

Với ma trận vuông \(A\in\mathbb{R}^{d\times d}\), một vector khác không \(v\) là **vector riêng** nếu

\[
Av=\lambda v,\qquad v\ne 0.
\]

Số \(\lambda\) là **trị riêng** tương ứng. Sau khi áp dụng \(A\), vector \(v\) vẫn nằm trên đường thẳng ban đầu; chỉ độ lớn và có thể cả chiều của nó thay đổi:

- \(\lambda>1\): giãn theo hướng \(v\).
- \(0<\lambda<1\): co theo hướng \(v\).
- \(\lambda<0\): đảo chiều; độ lớn thay đổi theo \(|\lambda|\).
- \(\lambda=0\): đưa hướng \(v\) về vector không.

Ví dụ,

\[
A=\begin{bmatrix}3&0\\0&0.5\end{bmatrix},
\quad
A\begin{bmatrix}1\\0\end{bmatrix}
=3\begin{bmatrix}1\\0\end{bmatrix},
\quad
A\begin{bmatrix}0\\1\end{bmatrix}
=0.5\begin{bmatrix}0\\1\end{bmatrix}.
\]

Trục ngang được kéo dài ba lần, còn trục dọc bị co còn một nửa. Vì vậy \(3\) và \(0.5\) là hai trị riêng của \(A\); hai trục tọa độ là các hướng riêng.

**Điều kiện quan trọng:** Trị riêng theo nghĩa trên chỉ áp dụng trực tiếp cho **ma trận vuông**. Với ma trận thực bất kỳ, trị riêng có thể là số phức và không nhất thiết tạo thành một hệ hướng vuông góc. Riêng **ma trận đối xứng thực** \(A=A^\top\) luôn có trị riêng thực và có thể chọn các vector riêng trực chuẩn. Tính chất này đặc biệt hữu ích vì ma trận hiệp phương sai trong PCA là ma trận đối xứng, nửa xác định dương.

### Trị riêng của ma trận hiệp phương sai nói lên điều gì?

Đối với dữ liệu đã trừ trung bình, ma trận hiệp phương sai \(C\) mô tả độ biến thiên và mức biến thiên cùng nhau giữa các đặc trưng. Nếu

\[
Cv_j=\lambda_jv_j,\qquad \|v_j\|_2=1,
\]

thì \(v_j\) là một hướng chính và \(\lambda_j\) là **phương sai của dữ liệu khi chiếu lên hướng đó**. Do \(C\) nửa xác định dương, các \(\lambda_j\ge 0\). Hướng có trị riêng lớn giữ được nhiều biến thiên hơn; hướng có trị riêng gần \(0\) chứa rất ít biến thiên trong tập dữ liệu đang xét.

Chẳng hạn,

\[
C=\begin{bmatrix}5&3\\3&5\end{bmatrix}
\]

có các trị riêng \(8\) và \(2\), với vector riêng tương ứng

\[
v_1=\frac{1}{\sqrt2}\begin{bmatrix}1\\1\end{bmatrix},
\qquad
v_2=\frac{1}{\sqrt2}\begin{bmatrix}1\\-1\end{bmatrix}.
\]

Hai đặc trưng cùng tăng hoặc cùng giảm tạo nên hướng biến thiên lớn nhất \(v_1\). Nếu chỉ giữ hướng này, phần phương sai giữ lại là \(8/(8+2)=80\%\).

> **Không nên hiểu nhầm:** Trị riêng lớn biểu thị **phương sai lớn**, không tự động có nghĩa là đặc trưng **quan trọng nhất cho dự đoán**. Một tín hiệu phân loại yếu nhưng ổn định có thể nằm ở hướng phương sai nhỏ.

## 3. Trị kỳ dị và phân rã SVD

Trong mạng nơ-ron, ma trận trọng số thường không vuông: ví dụ lớp tuyến tính ánh xạ \(128\) đặc trưng sang \(64\) đặc trưng. Với ma trận \(A\in\mathbb{R}^{m\times d}\) bất kỳ, ta dùng **phân rã trị kỳ dị (Singular Value Decomposition — SVD)**:

\[
A=U\Sigma V^\top.
\]

Trong phân rã đầy đủ, \(U\in\mathbb{R}^{m\times m}\) và \(V\in\mathbb{R}^{d\times d}\) là các ma trận trực giao; \(\Sigma\in\mathbb{R}^{m\times d}\) có các **trị kỳ dị** không âm trên đường chéo, thường được sắp

\[
\sigma_1\ge\sigma_2\ge\cdots\ge\sigma_r>0,
\]

với \(r=\operatorname{rank}(A)\). Dạng rút gọn sử dụng \(U_r\in\mathbb{R}^{m\times r}\), \(\Sigma_r\in\mathbb{R}^{r\times r}\) và \(V_r\in\mathbb{R}^{d\times r}\):

\[
A=U_r\Sigma_rV_r^\top
=\sum_{j=1}^{r}\sigma_j u_jv_j^\top.
\]

Mỗi hạng \(\sigma_j u_jv_j^\top\) là một ma trận hạng một. SVD diễn giải tác động của \(A\) thành ba bước hình học:

1. \(V^\top\) đổi hệ trục đầu vào sang các **hướng kỳ dị phải** \(v_j\).
2. \(\Sigma\) kéo giãn hoặc co các trục tương ứng theo \(\sigma_j\).
3. \(U\) đưa kết quả sang các **hướng kỳ dị trái** \(u_j\) ở đầu ra.

Đối với các trị kỳ dị dương,

\[
Av_j=\sigma_ju_j,\qquad
A^\top u_j=\sigma_jv_j.
\]

Đặc biệt, \(\sigma_1=\max_{\|x\|_2=1}\|Ax\|_2\) là hệ số khuếch đại lớn nhất của phép biến đổi \(A\). Một trị kỳ dị bằng \(0\) biểu thị hướng đầu vào bị xóa hoàn toàn.

### Trị riêng liên hệ với trị kỳ dị thế nào?

\[
A^\top A v_j=\sigma_j^2v_j,
\qquad
AA^\top u_j=\sigma_j^2u_j.
\]

Vì vậy **bình phương trị kỳ dị của \(A\)** là các **trị riêng không âm của \(A^\top A\)** (tính cả số \(0\) phù hợp với kích thước). Đây là mối nối giữa hai khái niệm, nhưng chúng **không đồng nhất**:

| Khía cạnh | Trị riêng | Trị kỳ dị |
|---|---|---|
| Ma trận áp dụng | Ma trận vuông \(A\) | Ma trận bất kỳ \(A\in\mathbb{R}^{m\times d}\) |
| Giá trị | Có thể âm hoặc phức | Luôn không âm |
| Phương trình | \(Av=\lambda v\) | \(Av_j=\sigma_ju_j\) |
| Vai trò trực giác | Hướng giữ nguyên phương dưới biến đổi | Hướng kéo giãn và độ kéo giãn |
| Trường hợp đặc biệt | Nếu \(A\) đối xứng nửa xác định dương, trị riêng bằng trị kỳ dị | Nếu \(A\) đối xứng, trị kỳ dị bằng độ lớn của trị riêng |

Ví dụ, \(A=\operatorname{diag}(3,-2)\) có trị riêng \(3,-2\), nhưng trị kỳ dị \(3,2\). Dấu âm cho biết phép biến đổi đảo chiều trục thứ hai; trị kỳ dị chỉ đo **độ lớn** của sự kéo giãn.

## 4. PCA: dùng SVD để giảm chiều

**Phân tích thành phần chính (Principal Component Analysis — PCA)** tìm các hướng trực chuẩn sao cho phép chiếu lên \(k\) hướng đầu giữ được **nhiều phương sai nhất** trong số mọi không gian con tuyến tính \(k\) chiều. Đồng thời, phép chiếu này cho **sai số tái tạo bình phương nhỏ nhất** trong các phép chiếu trực giao hạng \(k\).

Quy ước dữ liệu gồm \(n\) mẫu và \(d\) đặc trưng:

\[
X=\begin{bmatrix}x_1^\top\\\vdots\\x_n^\top\end{bmatrix}
\in\mathbb{R}^{n\times d}.
\]

### Bước 1 — Trừ trung bình

Tính vector trung bình theo **từng đặc trưng**, \(\mu=\frac1n\sum_{i=1}^nx_i\), rồi tạo ma trận đã căn giữa

\[
X_c=X-\mathbf1\mu^\top.
\]

Đây là bước bắt buộc đối với PCA dựa trên hiệp phương sai: nếu không căn giữa, hướng có giá trị trung bình lớn có thể lấn át hướng có biến thiên lớn. **Không nhất thiết phải chia độ lệch chuẩn**; chuẩn hóa độ lệch chuẩn là một lựa chọn phụ thuộc ý nghĩa và đơn vị các đặc trưng.

### Bước 2 — Tìm các trục chính

Ma trận hiệp phương sai mẫu là

\[
C=\frac{1}{n-1}X_c^\top X_c,\qquad n\ge 2.
\]

Ta có thể tìm trị riêng và vector riêng của \(C\). Trong thực hành, thường thuận tiện và ổn định số hơn khi phân rã SVD trực tiếp:

\[
X_c=U\Sigma V^\top.
\]

Các cột \(v_j\) của \(V\) là hướng thành phần chính; giá trị riêng của \(C\) là

\[
\lambda_j=\frac{\sigma_j^2}{n-1}.
\]

Từ đó, tỷ lệ phương sai do thành phần thứ \(j\) giải thích là

\[
\text{EVR}_j=\frac{\lambda_j}{\sum_{\ell}\lambda_\ell}
=\frac{\sigma_j^2}{\sum_{\ell}\sigma_\ell^2},
\]

khi tổng phương sai khác \(0\). **Tỷ lệ phương sai giữ lại** khi lấy \(k\) thành phần là \(\sum_{j=1}^k\text{EVR}_j\).

### Bước 3 — Chiếu xuống \(k\) chiều

Lấy \(V_k=[v_1,\ldots,v_k]\in\mathbb{R}^{d\times k}\):

\[
\underbrace{Z}_{n\times k}=\underbrace{X_c}_{n\times d}
\underbrace{V_k}_{d\times k}.
\]

\(Z\) là dữ liệu sau giảm chiều. Nếu cần khôi phục dạng gần đúng trong không gian đặc trưng ban đầu:

\[
\widehat X=ZV_k^\top+\mathbf1\mu^\top.
\]

Luồng xử lý:

```mermaid
flowchart LR
    A["X: n mẫu × d đặc trưng"] --> B["Trừ trung bình từng đặc trưng"]
    B --> C["SVD: Xc = UΣVᵀ"]
    C --> D["Giữ k vector kỳ dị phải đầu tiên"]
    D --> E["Chiếu: Z = Xc Vk"]
    E --> F["Z: n mẫu × k đặc trưng"]
```

### Giảm chiều làm mất bao nhiêu thông tin?

Theo định lý Eckart–Young–Mirsky, \(X_{c,k}=U_k\Sigma_kV_k^\top\) là xấp xỉ hạng không quá \(k\) có sai số Frobenius nhỏ nhất:

\[
\left\|X_c-X_{c,k}\right\|_F^2
=\sum_{j>k}\sigma_j^2.
\]

Nói đơn giản, bình phương các trị kỳ dị bị bỏ chính là tổng sai số tái tạo bình phương **trên dữ liệu đã căn giữa**. Giữ thêm thành phần không làm tăng lỗi tái tạo trên chính tập dùng để tính PCA, nhưng có thể làm tăng độ phức tạp và giữ thêm nhiễu.

Nếu \(X_c\) có hạng \(r\), chỉ cần \(r\) thành phần để khôi phục chính xác dữ liệu huấn luyện đến sai số làm tròn. Vì đã trừ trung bình, \(r\le\min(n-1,d)\); dữ liệu có \(d\) đặc trưng không có nghĩa là có \(d\) hướng biến thiên độc lập.

## 5. Ví dụ tính tay: từ bốn điểm xuống một trục

Xét bốn mẫu với hai đặc trưng, được bố trí trong ma trận

\[
X=\begin{bmatrix}
2&2\\
-2&-2\\
1&-1\\
-1&1
\end{bmatrix}.
\]

Trung bình của mỗi cột đều bằng \(0\), nên \(X_c=X\). Ta tính:

\[
X_c^\top X_c=\begin{bmatrix}10&6\\6&10\end{bmatrix}.
\]

Ma trận này có hai trị riêng \(16\) và \(4\); các vector riêng trực chuẩn là

\[
v_1=\frac1{\sqrt2}\begin{bmatrix}1\\1\end{bmatrix},
\qquad
v_2=\frac1{\sqrt2}\begin{bmatrix}1\\-1\end{bmatrix}.
\]

Do đó **trị kỳ dị của \(X_c\)** là \(\sigma_1=4\), \(\sigma_2=2\), còn **trị riêng của hiệp phương sai mẫu** \(C=(X_c^\top X_c)/3\) lần lượt là \(16/3\) và \(4/3\).

Nếu chỉ giữ \(v_1\), tọa độ một chiều của bốn mẫu là

\[
Z=X_cv_1=
\begin{bmatrix}2\sqrt2\\-2\sqrt2\\0\\0\end{bmatrix}.
\]

Ta giữ được \(16/(16+4)=80\%\) tổng phương sai. Hai mẫu đầu nằm trên trục \(v_1\) nên được khôi phục chính xác; hai mẫu cuối nằm theo trục \(v_2\) nên cùng được chiếu về gốc. Tổng sai số tái tạo bình phương là

\[
\|X-\widehat X\|_F^2=\sigma_2^2=4,
\]

tương đương \(4/4=1\) đơn vị sai số bình phương **trên mỗi mẫu** (cộng qua cả hai đặc trưng). Nếu giữ cả hai trục, sai số bằng \(0\).

| Số chiều giữ lại | Phương sai giữ lại | Tổng lỗi tái tạo bình phương | Đổi lại |
|---|---:|---:|---|
| \(k=1\) | \(80\%\) | \(4\) | Mỗi mẫu chỉ cần một tọa độ |
| \(k=2\) | \(100\%\) | \(0\) | Giữ nguyên hai chiều |

Ví dụ này minh họa sự đánh đổi: giảm chiều làm biểu diễn ngắn hơn, nhưng không có bảo đảm rằng phần phương sai bị mất là vô dụng đối với một bài toán học có giám sát.

## 6. Thực hành với NumPy

Đoạn mã sau triển khai trực tiếp các công thức trên, không cần thư viện PCA chuyên dụng:

```python
import numpy as np

# Mỗi hàng là một mẫu; mỗi cột là một đặc trưng.
X = np.array([
    [ 2.0,  2.0],
    [-2.0, -2.0],
    [ 1.0, -1.0],
    [-1.0,  1.0],
])

n, d = X.shape
mu = X.mean(axis=0)
X_centered = X - mu

# SVD trả các trị kỳ dị giảm dần.
U, singular_values, Vt = np.linalg.svd(
    X_centered, full_matrices=False
)

k = 1
Vk = Vt[:k, :].T  # d × k; các trục chính nằm theo cột.
Z = X_centered @ Vk
X_reconstructed = Z @ Vk.T + mu

total_variance = np.sum(singular_values ** 2)
explained_ratio = singular_values ** 2 / total_variance
retained_ratio = explained_ratio[:k].sum()
sum_squared_error = np.sum((X - X_reconstructed) ** 2)
error_per_sample = sum_squared_error / n

print("Trị kỳ dị:", singular_values)                # [4., 2.]
print("Tỷ lệ phương sai giữ lại:", retained_ratio)   # 0.8
print("Tổng lỗi tái tạo:", sum_squared_error)        # 4.0
print("Lỗi bình phương mỗi mẫu:", error_per_sample)  # 1.0
print("Dữ liệu sau giảm chiều có dạng:", Z.shape)   # (4, 1)
```

**Cần chú ý khi đối chiếu kết quả:** SVD có thể trả \(v_j\) với dấu ngược lại. Khi đó các tọa độ trong \(Z\) cũng đổi dấu, nhưng tỷ lệ phương sai và kết quả tái tạo không đổi. Nếu toàn bộ dữ liệu không biến thiên (\(\sum\sigma_j^2=0\)), tỷ lệ giải thích phương sai không được xác định; cần xử lý riêng thay vì chia cho \(0\).

Đối với một thí nghiệm thật, phải **ước lượng trung bình và các trục PCA trên tập huấn luyện**, rồi dùng đúng những giá trị đó để biến đổi tập validation/test. Tính PCA trên toàn bộ dữ liệu trước khi chia tập có thể gây rò rỉ thông tin, khiến đánh giá lạc quan.

## 7. Chọn số chiều \(k\) như thế nào?

Không có một mức \(k\) tối ưu cho mọi bài toán. Có thể bắt đầu bằng các tiêu chí sau:

| Tiêu chí | Cách sử dụng | Giới hạn |
|---|---|---|
| Tổng phương sai giữ lại | Chọn \(k\) nhỏ nhất đạt một ngưỡng thử nghiệm, ví dụ \(90\%\), \(95\%\) | Phương sai không đồng nghĩa với thông tin dự đoán |
| Phổ trị kỳ dị | Quan sát đường biểu diễn \(\sigma_j\) hoặc \(\sigma_j^2\), tìm nơi phổ bắt đầu giảm chậm | Điểm gãy có thể không rõ hoặc thay đổi theo nhiễu |
| Sai số tái tạo | So sánh \(\|X-\widehat X\|_F^2\) hoặc lỗi trên mẫu giữ lại | Không đo trực tiếp hiệu quả của mô hình dự đoán |
| Chất lượng tác vụ | Huấn luyện/đánh giá cùng một mô hình downstream với nhiều giá trị \(k\) | Tốn chi phí thí nghiệm nhưng sát mục tiêu nhất |
| Tài nguyên | Đo kích thước đặc trưng, bộ nhớ, thời gian huấn luyện và suy luận | Giảm số chiều không luôn làm thời gian thực thi giảm tương ứng |

Nếu các đặc trưng có đơn vị rất khác nhau, chẳng hạn một cột đo bằng milimét và một cột đo bằng kilômét, PCA trực tiếp thường thiên về cột có phương sai số học lớn. Có thể chuẩn hóa từng cột bằng trung bình và độ lệch chuẩn **học trên tập train**, nhưng chuẩn hóa cũng làm thay đổi câu hỏi nghiên cứu: sau chuẩn hóa, mỗi đặc trưng được đặt ở thang đo có phương sai gần bằng nhau. Với ảnh đã chuẩn hóa, embedding hoặc dữ liệu có đơn vị mang ý nghĩa riêng, cần kiểm chứng lựa chọn này thay vì áp dụng máy móc.

Các trị kỳ dị rất nhỏ đôi khi phản ánh nhiễu hoặc nhiều đặc trưng gần phụ thuộc tuyến tính. Việc chia cho chúng trong phép **whitening** có thể khuếch đại nhiễu; nếu whitening là mục tiêu, cần thêm ngưỡng cắt hoặc hằng số ổn định số và đánh giá tác động.

## 8. Liên hệ trực tiếp với học sâu

### 8.1. Nén biểu diễn embedding

Giả sử \(n\) câu văn được mã hóa thành ma trận embedding \(X\in\mathbb{R}^{n\times768}\). PCA có thể ánh xạ chúng thành \(Z\in\mathbb{R}^{n\times128}\) để giảm chi phí lưu trữ hoặc đầu vào cho bộ phân loại. Phương án này giữ các hướng biến thiên lớn nhất trên dữ liệu dùng để fit PCA, nhưng có thể làm mất những khác biệt ngữ nghĩa nhỏ mà mô hình downstream cần. Cần đánh giá độ chính xác, F1 hoặc chỉ số truy hồi trên validation/test, bên cạnh tỷ lệ phương sai giữ lại.

### 8.2. Nén ma trận trọng số

Một lớp tuyến tính dùng \(W\in\mathbb{R}^{m\times d}\) có thể được xấp xỉ hạng \(k\):

\[
W\approx U_k\Sigma_kV_k^\top.
\]

Thay vì lưu \(md\) trọng số, ta lưu hai ma trận có tổng khoảng \(k(m+d)\) tham số (chưa tính bias), bằng cách tách lớp tuyến tính thành hai phép biến đổi liên tiếp. Cách này chỉ giảm số tham số khi \(k(m+d)<md\); tốc độ thực thi còn phụ thuộc phần cứng, kích thước batch và chi phí trung gian. Xấp xỉ SVD có thể ảnh hưởng chất lượng dự đoán, nên cần đo lại và có thể tinh chỉnh mô hình sau nén.

### 8.3. Hiểu độ khuếch đại qua một lớp tuyến tính

Với \(y=Wx\) và hai đầu vào chênh nhau \(\delta x\),

\[
\|W\delta x\|_2\le\sigma_{\max}(W)\,\|\delta x\|_2.
\]

Trị kỳ dị lớn nhất cho biết giới hạn khuếch đại nhiễu theo chuẩn Euclid qua lớp **tuyến tính đó**. Nếu nhiều lớp liên tiếp có tích hệ số khuếch đại lớn hoặc nhỏ, điều này góp phần giải thích hiện tượng độ lớn tín hiệu/gradient thay đổi qua các lớp. Tuy nhiên, để kết luận về toàn mạng còn phải xét hàm kích hoạt, chuẩn hóa, kết nối tắt và các Jacobian theo từng mẫu; không thể đánh giá toàn bộ quá trình huấn luyện chỉ bằng phổ trị kỳ dị của một ma trận.

### 8.4. Phân tích biểu diễn học được

Có thể lấy activation hoặc embedding trên một tập mẫu cố định, căn giữa rồi vẽ phổ trị kỳ dị. Nếu phần lớn năng lượng tập trung ở vài trị kỳ dị, biểu diễn có thể có **chiều hiệu dụng thấp**. Nếu gần như mọi trị kỳ dị đều rất nhỏ, cần kiểm tra xem các biểu diễn có đang sụp về cùng một giá trị hay không. Phổ cung cấp dấu hiệu chẩn đoán, chưa đủ để kết luận mô hình tốt hoặc xấu; nên đối chiếu với khả năng phân biệt lớp, độ chính xác, loss và tính ổn định trên dữ liệu mới.

### 8.5. Khi dữ liệu có cấu trúc phi tuyến

PCA chỉ tìm một **không gian con tuyến tính**. Nếu điểm dữ liệu nằm dọc một đường cong uốn lượn, một trục thẳng có thể bỏ đi nhiều cấu trúc dù dữ liệu thực chất có một bậc tự do. Khi đó, **autoencoder** với encoder và decoder phi tuyến có thể tạo biểu diễn gọn phù hợp hơn. Đổi lại, autoencoder cần dữ liệu huấn luyện, thiết kế kiến trúc và kiểm soát overfitting; giảm lỗi tái tạo không nhất thiết làm tăng chất lượng tác vụ.

Trong từng miền dữ liệu cần chú ý cách lập ma trận: SVD của **một bức ảnh** xem ma trận pixel như đối tượng cần xấp xỉ hạng thấp, còn PCA của **một bộ ảnh** thường xem mỗi ảnh đã biến đổi thành vector đặc trưng là **một hàng của \(X\)**. Với âm thanh và chuỗi thời gian, cần quyết định mỗi mẫu là tín hiệu hoàn chỉnh, cửa sổ thời gian hay đặc trưng phổ; cách sắp xếp hàng/cột quyết định ý nghĩa của các hướng chính. Với đồ thị, có thể phân tích phổ của ma trận liên quan đến cấu trúc đồ thị, nhưng đó là một bài toán phổ khác và không nên đồng nhất trực tiếp với PCA trên bảng đặc trưng.

## 9. Các sai lầm thường gặp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Trị riêng và trị kỳ dị chỉ là hai tên cho cùng một đại lượng.” | Trị riêng giải \(Av=\lambda v\) cho ma trận vuông; trị kỳ dị là độ kéo giãn không âm và áp dụng cho ma trận bất kỳ. |
| “Cứ lấy vector kỳ dị trái \(U_k\) để chiếu các đặc trưng mới.” | Nếu mỗi **hàng** của \(X\) là một mẫu, các trục trong không gian **đặc trưng** là các cột của \(V_k\); tọa độ được tính bằng \(X_cV_k\). |
| “Giữ \(95\%\) phương sai tức là giữ \(95\%\) độ chính xác mô hình.” | Phương sai là thước đo không giám sát; độ chính xác phải được đo trên tác vụ thật. |
| “Trị kỳ dị bé luôn là nhiễu nên có thể xóa.” | Hướng phương sai bé có thể chứa tín hiệu dự đoán hiếm nhưng quan trọng. |
| “PCA không cần tiền xử lý.” | PCA thường phải căn giữa, có thể cần chuẩn hóa thang đo, xử lý giá trị thiếu và ngoại lệ. |
| “PCA trên tập test giúp kết quả chính xác hơn.” | Fit PCA trên test làm sai quy trình đánh giá; chỉ được transform bằng PCA học từ train. |
| “Giảm chiều luôn giúp mô hình học sâu chạy nhanh và tốt hơn.” | Cần đo hiệu quả trên tác vụ, tài nguyên, độ ổn định và chi phí thực thi. |

## 10. Gợi ý thiết kế thí nghiệm

Để so sánh các cách học biểu diễn trong một bài toán ảnh, âm thanh, văn bản hoặc chuỗi thời gian, có thể tiến hành như sau:

1. **Xác định tác vụ và phép đo:** chẳng hạn macro-F1 cho phân loại mất cân bằng, MAE cho hồi quy hoặc Recall@K cho truy hồi; thống nhất một phép chia train/validation/test.
2. **Tạo baseline:** dùng toàn bộ \(d\) đặc trưng và đo hiệu quả, bộ nhớ, thời gian; ghi lại seed và quy trình tiền xử lý.
3. **Fit PCA trên train:** thử một số \(k\) có chủ đích (ví dụ các mốc phương sai giữ lại hoặc các mức \(d/2,d/4\)); dùng cùng phép biến đổi cho validation/test.
4. **So sánh công bằng:** giữ nguyên mô hình downstream, ngân sách huấn luyện và tiêu chí chọn checkpoint trong phạm vi có thể; chỉ thay đổi phương pháp hoặc số chiều biểu diễn.
5. **Phân tích đánh đổi:** báo cáo tỷ lệ phương sai, lỗi tái tạo, chất lượng tác vụ và chi phí; nếu có cơ sở, bổ sung autoencoder hoặc phương pháp giảm chiều khác làm đối chứng.

Một bảng kết quả có thể gồm các cột: *phương pháp*, *chiều biểu diễn*, *phương sai giữ lại*, *lỗi tái tạo*, *chỉ số tác vụ validation/test*, *bộ nhớ* và *thời gian suy luận*. Chỉ số chưa đo phải ghi là chưa đo, không suy ra từ phổ SVD. Với chuỗi thời gian, mọi bước chia dữ liệu và fit phép biến đổi cần tuân thủ thứ tự thời gian để tránh nhìn trước tương lai.

## 11. Ghi nhớ các mối liên hệ cốt lõi

- **Trị riêng:** \(Av=\lambda v\) mô tả hướng riêng của ma trận vuông; với hiệp phương sai, \(\lambda\) là phương sai theo hướng riêng.
- **Trị kỳ dị:** \(\sigma_j\ge0\) đo độ kéo giãn theo các hướng kỳ dị; \(\sigma_j^2\) là trị riêng tương ứng của \(A^\top A\).
- **SVD:** \(X_c=U\Sigma V^\top\) giúp tìm các hướng chính mà không cần tự lập \(X_c^\top X_c\).
- **PCA:** chiếu \(X_c\) lên \(V_k\), tạo \(Z=X_cV_k\), giữ phần phương sai \(\sum_{j\le k}\sigma_j^2/\sum_j\sigma_j^2\).
- **Mất mát tái tạo tuyến tính:** giữ \(k\) thành phần đầu thì tổng lỗi bình phương tối ưu là \(\sum_{j>k}\sigma_j^2\).
- **Trong học sâu:** phổ trị kỳ dị giúp nghiên cứu biểu diễn và nén lớp tuyến tính; tác dụng thực tế phải được kiểm chứng bằng các chỉ số của tác vụ và thí nghiệm tách biệt dữ liệu.

Điểm mấu chốt về trực giác: **trị riêng mô tả các hướng đặc biệt của một phép biến đổi vuông; trị kỳ dị mô tả độ kéo giãn của một phép biến đổi bất kỳ; PCA giữ những hướng biến thiên mạnh nhất của dữ liệu đã căn giữa.** Ba ý tưởng nối tiếp nhau nhưng trả lời các câu hỏi toán học khác nhau.
