# Vector, ma trận, tensor và các phép biến đổi tuyến tính

Trong module **AI_DEEP_LEARNING**, việc thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị đều dựa vào một ngôn ngữ chung: đại số tuyến tính. Vector biểu diễn đặc trưng, ma trận biểu diễn trọng số hoặc quan hệ, tensor tổ chức dữ liệu có nhiều trục; phép nhân và phép biến đổi tuyến tính kết nối đầu vào với biểu diễn học được. Hiểu đúng những cấu trúc này giúp đọc kiến trúc mạng, kiểm tra kích thước dữ liệu, phân tích gradient và so sánh các phương pháp tối ưu qua kết quả thực nghiệm.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt số vô hướng, vector, ma trận và tensor theo **số trục** và **kích thước từng trục**.
2. Thực hiện và giải thích phép cộng, tích vô hướng, tích ma trận, chuyển vị, chuẩn và broadcasting.
3. Viết một phép biến đổi tuyến tính dưới dạng ma trận; phân biệt ánh xạ tuyến tính với ánh xạ affine có bias.
4. Theo dõi shape trong tầng Dense, attention, xử lý ảnh, âm thanh, chuỗi thời gian và đồ thị.
5. Giải thích vai trò của hạng ma trận, không gian nhân, trị riêng/giá trị kỳ dị và phép chuyển vị trong lan truyền gradient.
6. Tự kiểm tra một phép toán bằng số cụ thể hoặc mã NumPy, thay vì chỉ dựa vào việc chương trình chạy không báo lỗi.

## 2. Từ số vô hướng đến tensor

**Số vô hướng (scalar)** là một giá trị đơn, chẳng hạn learning rate `0.001` hoặc loss `0.25`. **Vector** là một dãy giá trị có thứ tự, thường mô tả một quan sát hoặc một embedding. **Ma trận** là bảng số có hai trục. Trong các thư viện deep learning, **tensor** là mảng có số trục tùy ý; scalar, vector và ma trận lần lượt là tensor bậc 0, 1 và 2 theo cách gọi này.

| Đối tượng | Ví dụ | Shape trong thư viện mảng | Cách dùng trong deep learning |
|---|---|---|---|
| Scalar | `3.5` | `()` | Loss, learning rate, một trọng số |
| Vector | `[2, -1, 4]` | `(3,)` | Embedding, một mẫu có 3 đặc trưng |
| Ma trận | `[[1, 2, 3], [4, 5, 6]]` | `(2, 3)` | Mini-batch, ma trận trọng số |
| Tensor bậc 3 | Một batch chuỗi | `(B, T, D)` | Batch, độ dài chuỗi, số đặc trưng |
| Tensor bậc 4 | Một batch ảnh | `(B, C, H, W)` | Batch, kênh, chiều cao, chiều rộng |

Ở đây, **shape** cho biết độ dài của từng trục; **số trục** (`ndim`) cho biết có bao nhiêu trục; **số phần tử** (`size`) bằng tích kích thước các trục. Ví dụ, tensor `(8, 10, 64)` có 3 trục và `8 × 10 × 64 = 5120` phần tử. Không nên nhầm **bậc tensor/số trục** với **hạng ma trận** (`rank`), là khái niệm khác được giải thích ở mục 6.

Trong toán học chặt chẽ, tensor còn được định nghĩa thông qua tính chất biến đổi khi đổi cơ sở. Trong lập trình học sâu, từ “tensor” thường chỉ cấu trúc mảng nhiều chiều; cách dùng này thực dụng nhưng không đồng nhất hoàn toàn với định nghĩa hình học.

### 2.1. Trục, chỉ số và quy ước

Cho `X` có shape `(B, T, D)`. Phần tử `X[b,t,d]` là đặc trưng thứ `d` của bước thời gian `t` trong mẫu thứ `b`. Lấy `X[b]` cho một mẫu thu được shape `(T, D)`; lấy `X[:, t, :]` cho một thời điểm trên tất cả mẫu thu được `(B, D)`.

Thứ tự trục là một **quy ước phải được nêu rõ**, không phải tính chất chung của mọi mô hình:

- Ảnh trong nhiều mô hình PyTorch: `(B, C, H, W)`; nhiều API khác dùng `(B, H, W, C)`.
- Văn bản hoặc chuỗi thời gian: `(B, T, D)`, với `T` là số token/bước thời gian.
- Âm thanh đã chuyển thành phổ đặc trưng: thường `(B, T, F)`, với `F` là số dải tần hoặc đặc trưng phổ.
- Đồ thị: ma trận đặc trưng nút `H` có shape `(N, D)`; ma trận kề `A` có shape `(N, N)`.

Phép `reshape` thay đổi cách tổ chức các phần tử thành trục mới, miễn tổng số phần tử được giữ nguyên. Phép `transpose`/`permute` hoán đổi thứ tự các trục. Hai thao tác này khác về ý nghĩa: đổi shape tùy tiện có thể phá vỡ cách hiểu “trục nào là thời gian, trục nào là đặc trưng”.

## 3. Các phép toán cơ bản

### 3.1. Cộng, nhân theo phần tử và nhân vô hướng

Với hai vector cùng chiều, cộng thực hiện theo tọa độ:

\[
\mathbf{x}=(1,2,3),\quad \mathbf{y}=(2,0,1)
\quad\Longrightarrow\quad
\mathbf{x}+\mathbf{y}=(3,2,4).
\]

Nhân scalar `c` với vector là `c\mathbf{x}`; ví dụ `2\mathbf{x}=(2,4,6)`. Nhân **theo phần tử** (Hadamard) là:

\[
\mathbf{x}\odot\mathbf{y}=(x_1y_1,\ldots,x_dy_d)=(2,0,3).
\]

Phép nhân theo phần tử yêu cầu shape tương thích với broadcasting; nó **khác** tích ma trận.

### 3.2. Tích vô hướng, độ dài và góc

Tích vô hướng của hai vector thực cùng chiều là:

\[
\mathbf{x}^{\mathsf T}\mathbf{y}=\sum_{i=1}^{d}x_i y_i.
\]

Với ví dụ trên, `\mathbf{x}^{\mathsf T}\mathbf{y}=1\cdot 2+2\cdot0+3\cdot1=5`. Chuẩn Euclid (L2) và độ tương đồng cosine:

\[
\|\mathbf{x}\|_2=\sqrt{\sum_i x_i^2}=\sqrt{14},
\qquad
\cos\theta=\frac{\mathbf{x}^{\mathsf T}\mathbf{y}}
{\|\mathbf{x}\|_2\|\mathbf{y}\|_2}
=\frac{5}{\sqrt{70}}\approx0.598.
\]

Khi tích vô hướng bằng 0, hai vector khác không **vuông góc**. Khi dùng cosine similarity cho embedding văn bản hoặc âm thanh, cần lưu ý vector có chuẩn 0 không xác định được cosine. Tích vô hướng giữ thông tin về cả hướng lẫn độ lớn; cosine tách ảnh hưởng độ lớn bằng cách chuẩn hóa.

### 3.3. Nhân ma trận và quy tắc shape

Nếu `A\in\mathbb{R}^{m\times n}` và `B\in\mathbb{R}^{n\times p}` thì `AB\in\mathbb{R}^{m\times p}`, với:

\[
(AB)_{ij}=\sum_{k=1}^{n}A_{ik}B_{kj}.
\]

Kích thước **bên trong** (`n`) phải bằng nhau; kích thước **bên ngoài** (`m,p`) tạo shape kết quả.

Ví dụ:

\[
A=
\begin{bmatrix}
1&2&0\\
-1&3&1
\end{bmatrix}_{2\times3},
\qquad
B=
\begin{bmatrix}
2&1\\
0&-1\\
1&2
\end{bmatrix}_{3\times2}.
\]

Ta tính được:

\[
AB=
\begin{bmatrix}
1\cdot2+2\cdot0+0\cdot1 & 1\cdot1+2(-1)+0\cdot2\\
(-1)2+3\cdot0+1\cdot1 & (-1)1+3(-1)+1\cdot2
\end{bmatrix}
=
\begin{bmatrix}2&-1\\-1&-2\end{bmatrix}_{2\times2}.
\]

Các tính chất cần nhớ:

- `A(B\mathbf{x})=(AB)\mathbf{x}` khi các shape tương thích: nhân ma trận có tính kết hợp.
- Nói chung `AB\ne BA`; thậm chí một trong hai tích có thể không được định nghĩa.
- `A^{\mathsf T}` là ma trận chuyển vị, đổi shape `(m,n)` thành `(n,m)`; `(AB)^{\mathsf T}=B^{\mathsf T}A^{\mathsf T}`.
- `A\odot B` nhân từng ô; `AB` tính tổng các tích theo chiều được ghép.
- Tích ngoài `\mathbf{u}\mathbf{v}^{\mathsf T}` của `\mathbf{u}\in\mathbb{R}^{m}` và `\mathbf{v}\in\mathbb{R}^{n}` tạo ma trận `m\times n`. Tích này xuất hiện trực tiếp trong công thức gradient trọng số.

### 3.4. Broadcasting

Broadcasting cho phép các trục có kích thước `1` hoặc bị thiếu được mở rộng *về mặt phép toán* để ghép với trục tương ứng, thường so sánh shape từ phải sang trái. Hai kích thước tương thích khi chúng bằng nhau hoặc một trong hai bằng `1`.

Ví dụ, ma trận kích hoạt `Y` có shape `(32,128)` cộng bias `b` có shape `(128,)` sẽ cho shape `(32,128)`: cùng vector bias được cộng vào 32 hàng. Nếu bias có shape `(32,)`, phép cộng này thường lỗi vì trục cuối `32` không khớp `128`. Broadcasting đôi khi chạy được nhưng tạo **sai ngữ nghĩa**; vì vậy phải kiểm tra từng trục, không chỉ kiểm tra có lỗi runtime hay không.

## 4. Phép biến đổi tuyến tính và tầng mạng nơ-ron

Một ánh xạ `T:\mathbb{R}^{d_{\mathrm{in}}}\to\mathbb{R}^{d_{\mathrm{out}}}` được gọi là **tuyến tính** nếu với mọi `\mathbf{u},\mathbf{v},a,b`:

\[
T(a\mathbf{u}+b\mathbf{v})=aT(\mathbf{u})+bT(\mathbf{v}).
\]

Trong cơ sở đã chọn, ánh xạ này được biểu diễn bằng ma trận `W\in\mathbb{R}^{d_{\mathrm{out}}\times d_{\mathrm{in}}}`:

\[
T(\mathbf{x})=W\mathbf{x},
\qquad
\mathbf{x}\in\mathbb{R}^{d_{\mathrm{in}}},
\quad
T(\mathbf{x})\in\mathbb{R}^{d_{\mathrm{out}}}.
\]

Mọi ánh xạ tuyến tính đều thỏa `T(\mathbf{0})=\mathbf{0}`. Thêm bias khác 0 tạo **ánh xạ affine**:

\[
f(\mathbf{x})=W\mathbf{x}+\mathbf{b},
\quad \mathbf{b}\in\mathbb{R}^{d_{\mathrm{out}}}.
\]

Nhiều thư viện gọi `f` là “linear layer” dù theo định nghĩa toán học, lớp có bias khác 0 là affine.

### 4.1. Ví dụ tính bằng tay

Giả sử ba đặc trưng đầu vào được chuyển thành hai đặc trưng:

\[
W=
\begin{bmatrix}1&0&-1\\0.5&2&0\end{bmatrix},
\quad
\mathbf{x}=\begin{bmatrix}2\\1\\3\end{bmatrix},
\quad
\mathbf{b}=\begin{bmatrix}1\\-1\end{bmatrix}.
\]

Ta có `W\mathbf{x}=(-1,3)^{\mathsf T}` và:

\[
f(\mathbf{x})=W\mathbf{x}+\mathbf{b}
=\begin{bmatrix}0\\2\end{bmatrix}.
\]

Ma trận `W` có `2\times3=6` tham số; bias có 2 tham số; tổng tầng affine là **8 tham số học được**.

Trong cài đặt mini-batch, thường đặt mỗi mẫu trên **một hàng** của `X\in\mathbb{R}^{B\times d_{\mathrm{in}}}`. Khi đó công thức phù hợp là:

\[
Y=XW^{\mathsf T}+\mathbf{1}_B\mathbf{b}^{\mathsf T},
\qquad
Y\in\mathbb{R}^{B\times d_{\mathrm{out}}}.
\]

Ký hiệu `\mathbf{1}_B\mathbf{b}^{\mathsf T}` mô tả phép lặp bias trên từng hàng; trong code, broadcasting thường thực hiện điều này mà không cần tạo ma trận bias tường minh.

```mermaid
flowchart LR
    X["X: (B, d_in)"] --> M["Nhân Wᵀ: (d_in, d_out)"]
    M --> B["Cộng bias b: (d_out,)"]
    B --> A["Áp dụng hàm kích hoạt σ"]
    A --> Y["Y: (B, d_out)"]
```

Ở sơ đồ, phần `XW^{\mathsf T}+\mathbf{b}` là affine. Hàm `\sigma` như ReLU, tanh hoặc sigmoid tạo **phi tuyến**; nếu chỉ ghép các lớp `W_i\mathbf{x}` mà không có phi tuyến, toàn bộ chuỗi vẫn rút gọn được thành một phép nhân ma trận `W_k\cdots W_1\mathbf{x}`. Các bias (không có kích hoạt phi tuyến) cũng chỉ tạo một ánh xạ affine tổng hợp.

### 4.2. Biến đổi hình học

Phép nhân ma trận có thể biểu diễn các chuyển động hoặc phép đo hình học:

**Quay 90° ngược chiều kim đồng hồ trong mặt phẳng:**

\[
R=\begin{bmatrix}0&-1\\1&0\end{bmatrix},
\qquad
R\begin{bmatrix}1\\2\end{bmatrix}
=\begin{bmatrix}-2\\1\end{bmatrix}.
\]

Do `R^{\mathsf T}R=I`, phép quay này bảo toàn độ dài và góc. Ma trận thỏa `Q^{\mathsf T}Q=I` được gọi là **trực giao** (đối với ma trận vuông thực).

**Chiếu lên trục hoành:**

\[
P=\begin{bmatrix}1&0\\0&0\end{bmatrix},
\qquad
P\begin{bmatrix}2\\3\end{bmatrix}
=\begin{bmatrix}2\\0\end{bmatrix}.
\]

Phép chiếu làm mất thành phần theo trục tung; do đó không thể khôi phục duy nhất đầu vào từ kết quả. Điều này minh họa một phép biến đổi **giảm thông tin**.

**Đổi cơ sở** mô tả cùng một vector bằng hệ tọa độ khác. Nếu các cột của ma trận khả nghịch `S` là các vector cơ sở mới biểu diễn trong cơ sở cũ, thì `\mathbf{x}_{\mathrm{cũ}}=S\mathbf{x}_{\mathrm{mới}}` và `\mathbf{x}_{\mathrm{mới}}=S^{-1}\mathbf{x}_{\mathrm{cũ}}`. Đổi cơ sở không đồng nghĩa với việc thay dữ liệu vật lý; đó là thay tọa độ biểu diễn.

## 5. Các phép toán tensor trong kiến trúc deep learning

Tensor nhiều trục giúp áp dụng cùng một phép toán cho hàng nghìn mẫu, vị trí ảnh hoặc token mà không cần vòng lặp Python ở từng phần tử.

| Bài toán | Dữ liệu đầu vào | Phép biến đổi điển hình | Kết quả |
|---|---|---|---|
| Dense cho một batch | `X: (B,D_in)` | `X @ W.T + b` với `W: (D_out,D_in)` | `(B,D_out)` |
| Dense cho từng bước chuỗi | `X: (B,T,D_in)` | Nhân trên trục đặc trưng cuối | `(B,T,D_out)` |
| Ảnh, quy ước channels-first | `X: (B,C,H,W)` | Convolution với kernel `(C_out,C,k_h,k_w)` | `(B,C_out,H_out,W_out)` |
| Âm thanh phổ | `X: (B,T,F)` | Chiếu `F` đặc trưng sang `D` | `(B,T,D)` |
| Đồ thị | `H: (N,D_in)`, `A: (N,N)` | `\sigma(\hat A H W)` với `W: (D_in,D_out)` | `(N,D_out)` |

Ở phép convolution, `H_{\mathrm{out}}` và `W_{\mathrm{out}}` còn phụ thuộc kích thước kernel, padding, stride và dilation. Bảng trên giả định các phép toán được cấu hình hợp lệ. Trong mạng đồ thị, `\hat A` thường là ma trận kề đã thêm self-loop và chuẩn hóa; công thức minh họa một cách tổng hợp thông tin từ các nút lân cận.

### 5.1. Hợp đồng shape cho attention

Trong cơ chế scaled dot-product attention, giả sử:

\[
Q,K\in\mathbb{R}^{B\times T\times d_k},
\qquad
V\in\mathbb{R}^{B\times T\times d_v}.
\]

Ta chuyển vị **hai trục cuối** của `K` và tính:

\[
S=\frac{QK^{\mathsf T_{\mathrm{cuối}}}}{\sqrt{d_k}}
\in\mathbb{R}^{B\times T\times T},
\]

\[
P=\operatorname{softmax}(S,\text{axis}=-1),
\qquad
O=PV\in\mathbb{R}^{B\times T\times d_v}.
\]

Ma trận điểm `S` lưu độ liên quan giữa từng cặp vị trí trong chuỗi. `softmax` được áp dụng trên trục khóa (trục cuối), làm các trọng số theo từng truy vấn cộng thành 1; nếu dùng causal mask hoặc padding mask, mask phải được áp dụng lên logits trước softmax. Bộ nhớ để lưu trực tiếp `S` tỷ lệ với `B T^2` trong ví dụ một head; đây là lý do attention chuỗi dài thường cần chiến lược tối ưu bộ nhớ.

**Điểm dễ nhầm:** `K^{\mathsf T_{\mathrm{cuối}}}` không hoán đổi trục batch với trục thời gian. Với `K` shape `(B,T,d_k)`, kết quả phải là `(B,d_k,T)`.

### 5.2. Các phép giảm trục, đổi trục và co chỉ số

- **Reduction:** `X.mean(axis=1)` trên `X: (B,T,D)` cho `(B,D)`; việc gộp trục thời gian có thể làm mất thông tin vị trí.
- **Transpose/permute:** `(B,T,D)\to(B,D,T)` chỉ đổi trật tự trục, không cộng hay trộn các giá trị.
- **Matmul theo batch:** `(B,M,K) @ (B,K,N) \to (B,M,N)`. Các thư viện cũng có thể broadcast những chiều batch tương thích.
- **Co chỉ số (tensor contraction):** lấy tổng trên một hoặc nhiều chỉ số dùng chung; tích ma trận là ví dụ `C_{ij}=\sum_k A_{ik}B_{kj}`.
- **Einstein summation:** biểu thức `einsum('bti,oi->bto', X, W)` tương ứng với chiếu từng token khi `X: (B,T,D_in)` và `W: (D_out,D_in)`. Chỉ số `i` xuất hiện ở cả hai toán hạng nhưng không có ở đầu ra nên được cộng lại.

Cần phân biệt shape với **dtype** và **device**: tensor `(32,128)` ở `float16` và `float32` có cùng shape nhưng sai số, phạm vi biểu diễn và mức dùng bộ nhớ khác nhau; CPU/GPU quyết định nơi tính toán. Sai số số học có thể ảnh hưởng gradient hoặc độ ổn định softmax ngay cả khi mọi phép nhân đều đúng shape.

## 6. Hạng ma trận, không gian nhân và phân rã

### 6.1. Độc lập tuyến tính và hạng

Các vector `\mathbf{v}_1,\ldots,\mathbf{v}_k` **độc lập tuyến tính** nếu `a_1\mathbf{v}_1+\cdots+a_k\mathbf{v}_k=\mathbf{0}` chỉ xảy ra khi mọi `a_i=0`. **Hạng** `\operatorname{rank}(W)` là số chiều của không gian do các cột (hay các hàng) của `W` sinh ra; luôn có:

\[
\operatorname{rank}(W)\leq\min(d_{\mathrm{out}},d_{\mathrm{in}}).
\]

**Không gian nhân** (kernel/null space) là tập `\ker(W)=\{\mathbf{x}:W\mathbf{x}=0\}`. Nếu `W\mathbf{u}=W\mathbf{v}` với `\mathbf{u}\ne\mathbf{v}`, thì `\mathbf{u}-\mathbf{v}\in\ker(W)`: hai đầu vào khác nhau đã trở thành cùng một biểu diễn. Định lý hạng–không gian nhân cho `W` có `d_{\mathrm{in}}` cột:

\[
\operatorname{rank}(W)+\dim\ker(W)=d_{\mathrm{in}}.
\]

Ma trận vuông `n\times n` khả nghịch khi và chỉ khi hạng bằng `n`. Ma trận chữ nhật thường không có nghịch đảo hai phía; khi cần giải bài toán bình phương tối thiểu, có thể dùng **giả nghịch đảo Moore–Penrose** (pseudoinverse) với các lưu ý về sai số và điều kiện bài toán.

### 6.2. Trị riêng, giá trị kỳ dị và trực giác học biểu diễn

Với ma trận vuông `A`, một vector khác 0 thỏa `A\mathbf{v}=\lambda\mathbf{v}` được gọi là **vector riêng**, `\lambda` là **trị riêng**. Vector riêng là hướng giữ nguyên dưới phép biến đổi, ngoại trừ thay đổi tỷ lệ và có thể đảo chiều (trong trường hợp trị riêng thực).

Phân rã giá trị kỳ dị (SVD) dùng được cả cho ma trận chữ nhật:

\[
W=U\Sigma V^{\mathsf T}.
\]

Các **giá trị kỳ dị** trên đường chéo `\Sigma` không âm. Chúng cho biết phép biến đổi khuếch đại hay thu nhỏ những hướng trực giao tương ứng với mức nào. Số giá trị kỳ dị khác 0 bằng hạng ma trận (theo toán học chính xác). Trong tính toán số, giá trị rất nhỏ có thể được xem là 0 theo ngưỡng sai số đã chọn.

SVD hữu ích để hiểu nén hạng thấp, suy giảm thông tin, tính điều kiện của một phép biến đổi và các hướng có thể khiến gradient bị khuếch đại hoặc thu nhỏ qua nhiều tầng. Tuy nhiên, hạng thấp không tự động đồng nghĩa với hiệu năng mô hình thấp: còn phụ thuộc dữ liệu, phi tuyến và mục tiêu.

## 7. Vì sao phép chuyển vị xuất hiện trong backpropagation?

Cho một mẫu, tầng affine:

\[
\mathbf{y}=W\mathbf{x}+\mathbf{b},
\qquad
L=\frac12\|\mathbf{y}-\mathbf{t}\|_2^2.
\]

Đặt `\mathbf{e}=\mathbf{y}-\mathbf{t}`. Áp dụng quy tắc dây chuyền, gradient là:

\[
\frac{\partial L}{\partial W}=\mathbf{e}\mathbf{x}^{\mathsf T}
\quad(d_{\mathrm{out}}\times d_{\mathrm{in}}),
\]

\[
\frac{\partial L}{\partial\mathbf{b}}=\mathbf{e}
\quad(d_{\mathrm{out}}),
\qquad
\frac{\partial L}{\partial\mathbf{x}}=W^{\mathsf T}\mathbf{e}
\quad(d_{\mathrm{in}}).
\]

Đây là lý do tích ngoài và phép chuyển vị không chỉ là thao tác hình thức: chúng đảm bảo gradient có đúng shape của tham số hoặc đầu vào.

Nếu `X` gồm `B` mẫu theo hàng, `Y=XW^{\mathsf T}+\mathbf{b}` và loss là `L=\frac{1}{2B}\sum_{b=1}^B\|\mathbf{y}_b-\mathbf{t}_b\|_2^2`, đặt `E=Y-T`:

\[
\nabla_W L=\frac{1}{B}E^{\mathsf T}X,
\qquad
\nabla_{\mathbf{b}}L=\frac{1}{B}\sum_{b=1}^B E_{b,:},
\qquad
\nabla_X L=\frac{1}{B}EW.
\]

Công thức khác hệ số khi dùng **tổng** loss thay vì **trung bình** loss; đây là lựa chọn của hàm mất mát, không phải lỗi của đại số tuyến tính. Trong thực tế, autodiff sẽ tính gradient, nhưng hiểu công thức giúp phát hiện bug do nhầm thứ tự chiều, trục cộng hoặc chuẩn hóa loss.

Ví dụ một đầu ra: `\mathbf{x}=(1,2)^{\mathsf T}`, `W=[1,-1]`, `b=0`, `t=0`. Khi đó `y=-1`, `e=-1`, nên `\nabla_WL=[-1,-2]`, `\nabla_bL=-1` và `\nabla_{\mathbf{x}}L=(-1,1)^{\mathsf T}`.

## 8. Thực hành kiểm tra phép toán bằng NumPy

Đoạn mã sau mô phỏng tầng affine ở mục 4.1, có kiểm tra shape, giá trị số và attention ở mục 5.1. Ví dụ dùng NumPy để tập trung vào quy tắc đại số; với PyTorch, phép `@` và kiểm tra shape vẫn tương tự.

```python
import numpy as np

# Hai mẫu, mỗi mẫu có ba đặc trưng.
X = np.array([[2, 1, 3],
              [1, 0, 2]], dtype=np.float32)       # (B=2, D_in=3)
W = np.array([[1, 0, -1],
              [0.5, 2, 0]], dtype=np.float32)      # (D_out=2, D_in=3)
b = np.array([1, -1], dtype=np.float32)           # (D_out=2,)

Y = X @ W.T + b                                  # (B=2, D_out=2)
assert Y.shape == (2, 2)
assert np.allclose(Y, [[0, 2], [0, -0.5]])
print("Đầu ra tầng affine:", Y)

# Ví dụ scaled dot-product attention với một head.
B, T, d_k, d_v = 2, 5, 8, 6
Q = np.ones((B, T, d_k), dtype=np.float32)
K = np.ones((B, T, d_k), dtype=np.float32)
V = np.ones((B, T, d_v), dtype=np.float32)

scores = (Q @ K.swapaxes(-1, -2)) / np.sqrt(d_k)  # (B, T, T)
scores = scores - scores.max(axis=-1, keepdims=True)
weights = np.exp(scores)
weights = weights / weights.sum(axis=-1, keepdims=True)
context = weights @ V                            # (B, T, d_v)

assert scores.shape == (2, 5, 5)
assert context.shape == (2, 5, 6)
assert np.allclose(weights.sum(axis=-1), 1.0)
print("Shape của attention:", context.shape)

# Viết lại phép chiếu trên tensor chuỗi bằng einsum.
tokens = np.ones((2, 5, 3), dtype=np.float32)     # (B, T, D_in)
projected = np.einsum("bti,oi->bto", tokens, W)   # (B, T, D_out)
assert projected.shape == (2, 5, 2)
```

Thử sửa `W` từ shape `(2,3)` thành `(2,4)` và quan sát phép `X @ W.T` không còn hợp lệ. Tiếp theo, thử sửa `b` thành `(3,)`: lỗi broadcasting cho biết trục cuối đã không khớp `D_out=2`. Việc thay đổi có chủ đích rồi đọc thông báo lỗi là kỹ năng quan trọng khi xây dựng mô hình mới.

## 9. Sai lầm thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra hoặc sửa |
|---|---|---|
| `matmul` báo kích thước không khớp | Hai trục trong của phép nhân khác nhau | Viết rõ `(m,n)@(n,p)` trước khi chạy; với batch theo hàng thường cần `W.T` |
| Mô hình chạy nhưng dự đoán sai | `reshape` làm xáo trộn nghĩa trục thời gian/kênh | Truy vết ý nghĩa từng trục và dùng `transpose/permute` khi muốn đổi thứ tự |
| Cộng bias gây lỗi hoặc lan sai | Bias không đặt ở trục đặc trưng cuối | Với `(B,T,D)`, bias thường có shape `(D,)` |
| Chuyển vị vector 1 chiều không đổi shape | Vector `(D,)` không phải ma trận cột `(D,1)` | Dùng `reshape(D,1)` hoặc thêm trục nếu cần tích ma trận |
| Loss/gradient không ổn định | Trị số lớn, tích lũy nhiều tầng, dtype thấp | Xem phân bố kích hoạt, chuẩn hóa đầu vào, scaling, cấu hình precision và gradient |
| Ma trận không khả nghịch | Hạng thiếu hoặc ma trận không vuông | Kiểm tra rank/giá trị kỳ dị; xét pseudoinverse theo mục tiêu |
| Tích theo phần tử bị dùng thay cho matmul | Nhầm `*` với `@` | Đọc định nghĩa phép toán trong framework và kiểm tra giá trị của ví dụ nhỏ |

Một quy trình kiểm lỗi có thể áp dụng cho mọi tầng: **ghi shape đầu vào → ghi shape tham số → xác định trục được nhân/gộp → dự đoán shape đầu ra → kiểm tra bằng một mẫu số nhỏ**. Với mạng thực tế, bổ sung việc kiểm tra dtype, device, độ lớn kích hoạt và gradient.

## 10. Tự luyện và đáp án đối chiếu

### Bài 1 — Nhân ma trận và shape

Cho `A\in\mathbb{R}^{2\times3}` và `B\in\mathbb{R}^{3\times2}` đúng như mục 3.3.

a. Tính `AB` và shape của tích.  
b. Có thể tính `BA` không? Nếu có, shape là gì?  
c. Giải thích tại sao không thể suy ra `AB=BA`.

<details>
<summary>Đối chiếu bài 1</summary>

a. `AB=\begin{bmatrix}2&-1\\-1&-2\end{bmatrix}`, shape `(2,2)`.  
b. Có; `BA` có shape `(3,3)`.  
c. Hai kết quả khác shape nên không thể bằng nhau; nói chung phép nhân ma trận không giao hoán.

</details>

### Bài 2 — Thiết kế tầng Dense

Một batch có `32` mẫu, mỗi mẫu gồm `16` đặc trưng. Cần tầng affine sinh `4` đặc trưng đầu ra.

a. Xác định shape `X`, `W`, `b`, `Y` theo quy ước mẫu nằm trên hàng.  
b. Có bao nhiêu tham số học được?  
c. Viết công thức tính `Y`.

<details>
<summary>Đối chiếu bài 2</summary>

a. `X:(32,16)`, `W:(4,16)`, `b:(4,)`, `Y:(32,4)`.  
b. `4\times16+4=68` tham số.  
c. `Y=XW^{\mathsf T}+b` (broadcast bias cho 32 hàng).

</details>

### Bài 3 — Projection trên chuỗi âm thanh

Tensor phổ âm thanh có shape `(8,100,64)`: 8 đoạn âm thanh, 100 khung thời gian mỗi đoạn, 64 đặc trưng mỗi khung. Cần chiếu từng khung sang 32 đặc trưng.

a. Chọn shape `W` theo quy ước của mục 4.  
b. Xác định shape đầu ra và số tham số nếu có bias.  
c. Trục nào được nhân/gộp?

<details>
<summary>Đối chiếu bài 3</summary>

a. `W:(32,64)`.  
b. Đầu ra `(8,100,32)`, số tham số `32\times64+32=2080`.  
c. Chỉ trục đặc trưng `64` được nhân/gộp. Hai trục batch và thời gian được giữ nguyên.

</details>

### Bài 4 — Shape và ý nghĩa của attention

Với `Q,K:(2,5,8)` và `V:(2,5,6)`, hãy xác định shape của `QK^{\mathsf T_{\mathrm{cuối}}}` và `\operatorname{softmax}(QK^{\mathsf T_{\mathrm{cuối}}}/\sqrt8)V`. Softmax nên áp dụng trên trục nào?

<details>
<summary>Đối chiếu bài 4</summary>

Score có shape `(2,5,5)`. Softmax theo trục cuối (trục khóa). Đầu ra có shape `(2,5,6)`. Nếu các vị trí được mask, cần áp dụng mask trước softmax.

</details>

### Bài 5 — Tuyến tính, affine và gradient

Cho `f(\mathbf{x})=W\mathbf{x}+\mathbf{b}`.

a. Vì sao `f` không tuyến tính nếu `\mathbf{b}\ne0`?  
b. Nếu loss `L=\frac12\|f(\mathbf{x})-\mathbf{t}\|_2^2`, hãy viết shape của `\nabla_WL`.  
c. Với `W:[1,-1]`, `\mathbf{x}=(1,2)^{\mathsf T}`, `b=t=0`, tính `\nabla_WL`.

<details>
<summary>Đối chiếu bài 5</summary>

a. `f(\mathbf{0})=\mathbf{b}\ne\mathbf{0}` nên vi phạm tính chất bắt buộc của ánh xạ tuyến tính.  
b. `\nabla_WL=(f(\mathbf{x})-\mathbf{t})\mathbf{x}^{\mathsf T}` có cùng shape `(D_out,D_in)` với `W`.  
c. `y=-1`, `e=-1`, nên `\nabla_WL=[-1,-2]`.

</details>

## 11. Kết nối sang thiết kế và tối ưu mạng nơ-ron

Khi đọc hoặc xây dựng một kiến trúc deep learning, có thể xem mỗi tầng là một phép toán có **hợp đồng shape** và ý nghĩa biểu diễn. Ma trận trọng số chọn cách kết hợp đặc trưng; bias dịch đầu ra; hàm kích hoạt tạo khả năng mô hình hóa phi tuyến; tensor giữ các trục batch, vị trí, thời gian hoặc nút đồ thị; gradient lan truyền ngược qua các phép nhân và chuyển vị.

Để so sánh các kiến trúc hoặc phương pháp tối ưu bằng thực nghiệm, người học cần ghi nhận ít nhất shape đầu vào/đầu ra, số tham số, định nghĩa loss, cách chuẩn hóa loss, precision và cùng bộ dữ liệu đánh giá. Những thông tin này cho phép phân biệt thay đổi do **cấu trúc biểu diễn** với thay đổi do **cách huấn luyện**, đồng thời giúp truy tìm những sai lệch số học hoặc shape trước khi kết luận về hiệu năng mô hình.
