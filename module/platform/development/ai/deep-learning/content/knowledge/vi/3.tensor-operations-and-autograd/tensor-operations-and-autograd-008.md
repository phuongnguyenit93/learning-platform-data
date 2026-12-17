# Viết phép tính có gradient và kiểm tra bằng sai phân hữu hạn

Một mạng nơ-ron học bằng cách thay đổi tham số theo hướng làm giảm hàm mất mát. Để làm được điều đó, hệ thống phải tính được **gradient** của loss theo từng tham số. Các thư viện học sâu như PyTorch tự động xây dựng đồ thị phép tính và áp dụng quy tắc đạo hàm để tìm gradient (*automatic differentiation*, thường gọi là **autograd**). Tuy nhiên, code chạy mà không báo lỗi chưa bảo đảm gradient đúng, đặc biệt khi ta tự cài đặt một phép toán, hàm loss hoặc quy trình biến đổi tensor.

Bài học thuộc chương **Tensor và autograd** trong mô-đun **AI_DEEP_LEARNING**. Kỹ năng viết phép tính có thể lấy đạo hàm và kiểm tra gradient là nền tảng để **thiết kế, huấn luyện, đánh giá mạng nơ-ron** cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; nó cũng giúp so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu bằng kết quả thực nghiệm có thể tin cậy.

## 1. Mục tiêu học tập

Hoàn thành bài học, người học có thể:

1. Phân biệt **giá trị loss**, **đạo hàm riêng**, **gradient**, **Jacobian** và cách dùng chúng để cập nhật tham số.
2. Tạo tensor có `requires_grad=True`, thực hiện phép tính và thu gradient bằng `backward()` hoặc `torch.autograd.grad()`.
3. Tự suy ra gradient của một hàm mất mát có nhân ma trận, cộng có broadcasting và điều chuẩn L2.
4. Viết **sai phân hữu hạn trung tâm** để kiểm tra từng thành phần gradient, đánh giá sai lệch tuyệt đối và sai lệch đã chuẩn hóa.
5. Sử dụng `torch.autograd.gradcheck` và nhận biết các trường hợp sai phân hữu hạn có thể gây kết luận nhầm.
6. Phát hiện những lỗi phổ biến như ngắt đồ thị, sửa tensor tại chỗ, tích lũy gradient hoặc kiểm tra hàm có tính ngẫu nhiên.

## 2. Từ đạo hàm đến gradient của mạng nơ-ron

### 2.1. Đạo hàm riêng và gradient

Xét một loss vô hướng \(\mathcal L(\boldsymbol\theta)\), trong đó \(\boldsymbol\theta=(\theta_1,\ldots,\theta_P)\) chứa \(P\) tham số. **Gradient** là véc-tơ các đạo hàm riêng:

\[
\nabla_{\boldsymbol\theta}\mathcal L
=
\begin{bmatrix}
\frac{\partial\mathcal L}{\partial\theta_1}\\
\vdots\\
\frac{\partial\mathcal L}{\partial\theta_P}
\end{bmatrix}.
\]

Mỗi thành phần cho biết khi **chỉ thay đổi một tham số** một lượng nhỏ, loss thay đổi nhanh như thế nào tại điểm đang xét. Bước cập nhật *gradient descent* có dạng:

\[
\boldsymbol\theta_{\mathrm{new}}
=
\boldsymbol\theta_{\mathrm{old}}
-\eta\nabla_{\boldsymbol\theta}\mathcal L,
\]

với \(\eta>0\) là tốc độ học (*learning rate*). Đây là hướng giảm **cục bộ** khi gradient xác định và bước đủ nhỏ; không bảo đảm loss giảm ở mọi bước hoặc tìm được cực tiểu toàn cục.

Nếu đầu ra là véc-tơ \(\mathbf f:\mathbb R^P\to\mathbb R^M\) thay vì một loss vô hướng, tập các đạo hàm riêng tạo thành **Jacobian**:

\[
J_{ij}
=
\frac{\partial f_i}{\partial\theta_j},
\quad J\in\mathbb R^{M\times P}.
\]

Trong huấn luyện, ta thường giảm véc-tơ đầu ra về một loss vô hướng, vì thuật toán lan truyền ngược khi ấy tính hiệu quả gradient theo nhiều tham số cùng lúc.

### 2.2. Quy tắc dây chuyền trên đồ thị phép tính

Xét một mẫu hồi quy:

\[
\hat y=wx+b,\qquad
r=\hat y-y,\qquad
\mathcal L=\frac12r^2.
\]

Dòng dữ liệu tạo nên đồ thị:

```text
x ─────┐
       × (w·x) ── + b ── ŷ ── trừ y ── r ── ½·r² ── loss
w ─────┘
```

Áp dụng quy tắc dây chuyền:

\[
\frac{\partial\mathcal L}{\partial r}=r,\qquad
\frac{\partial r}{\partial\hat y}=1,\qquad
\frac{\partial\hat y}{\partial w}=x,
\]

nên:

\[
\boxed{\frac{\partial\mathcal L}{\partial w}=rx},
\qquad
\boxed{\frac{\partial\mathcal L}{\partial b}=r}.
\]

Nếu cần gradient theo đầu vào, ta cũng có \(\partial\mathcal L/\partial x=rw\). Trong mạng nhiều tầng, **lan truyền ngược** (*backpropagation*) áp dụng nguyên tắc trên theo thứ tự ngược của đồ thị, cộng các đóng góp gradient tại những nút có nhiều nhánh.

**Tính tay một ví dụ:** lấy \(x=2\), \(w=1.5\), \(b=0.5\), \(y=4\). Khi đó \(\hat y=3.5\), \(r=-0.5\) và \(\mathcal L=0.125\). Gradient cần nhận được là:

\[
\frac{\partial\mathcal L}{\partial w}=-1,
\qquad
\frac{\partial\mathcal L}{\partial b}=-0.5.
\]

Các giá trị này sẽ được kiểm tra lại bằng autograd và sai phân hữu hạn.

## 3. Dùng PyTorch để xây dựng đồ thị có gradient

### 3.1. Tensor lá, `requires_grad` và `grad_fn`

Một tensor **lá** (*leaf tensor*) được tạo trực tiếp và đặt `requires_grad=True` có thể là tham số cần học. Khi dùng nó trong các phép toán được autograd hỗ trợ, PyTorch xây dựng đồ thị tính toán để truy vết cách tạo kết quả.

```python
import torch

dtype = torch.float64  # Double precision giúp kiểm tra sai phân ổn định hơn.

x = torch.tensor(2.0, dtype=dtype)
w = torch.tensor(1.5, dtype=dtype, requires_grad=True)
b = torch.tensor(0.5, dtype=dtype, requires_grad=True)
y = torch.tensor(4.0, dtype=dtype)

y_hat = w * x + b
residual = y_hat - y
loss = 0.5 * residual.square()

print("loss:", loss.item())          # 0.125
print("loss.grad_fn:", loss.grad_fn) # Được tạo bởi phép toán có đồ thị.
print("w.is_leaf:", w.is_leaf)       # True

loss.backward()  # loss là scalar nên gọi trực tiếp được.
print("dL/dw:", w.grad.item())       # -1.0
print("dL/db:", b.grad.item())       # -0.5
```

**Điểm cần nhớ:**

- `requires_grad=True` yêu cầu autograd theo dõi các phép toán liên quan đến tensor phù hợp; thường áp dụng cho tensor số thực hoặc số phức.
- `loss.grad_fn` cho biết loss được tính qua phép toán nào; một tham số lá có `grad_fn=None` nhưng vẫn nhận gradient trong `.grad` sau `backward()`.
- `.backward()` trên loss vô hướng lan truyền gradient về những **tensor lá** có `requires_grad=True`.
- Tensor trung gian không tự lưu `.grad` theo mặc định; dùng `retain_grad()` nếu thực sự cần quan sát gradient của nó.
- Nếu `x.requires_grad=False` như ví dụ, autograd không tích lũy gradient vào `x.grad`, dù vẫn dùng giá trị `x` để tính gradient theo `w`.

### 3.2. Hai cách lấy gradient

| Cách | Cơ chế | Khi nên dùng |
|---|---|---|
| `loss.backward()` | Tích lũy gradient trong `.grad` của các tensor lá liên quan | Quy trình huấn luyện thông thường với optimizer |
| `torch.autograd.grad(loss, (w, b))` | Trả về gradient dưới dạng tensor, không tích lũy vào `w.grad`/`b.grad` | Kiểm tra, xây loss phụ, lấy gradient cục bộ |

Ví dụ dùng cách thứ hai:

```python
w = torch.tensor(1.5, requires_grad=True)
b = torch.tensor(0.5, requires_grad=True)
x = torch.tensor(2.0)
y = torch.tensor(4.0)

loss = 0.5 * (w * x + b - y).square()
dw, db = torch.autograd.grad(loss, (w, b))
print(dw.item(), db.item())  # -1.0 -0.5
print(w.grad, b.grad)        # None None
```

Với đầu ra **không vô hướng**, cần chọn phép gộp (ví dụ `scores.sum()`) hoặc cung cấp `grad_outputs` để chỉ rõ véc-tơ nhân bên trái Jacobian (*vector–Jacobian product*, VJP). Không được xem `backward()` trên véc-tơ như phép tính tự động trả toàn bộ Jacobian.

### 3.3. Gradient của broadcasting và reduction

Một trong những nguồn lỗi thường gặp là nhầm kích thước. Với ma trận \(X\in\mathbb R^{N\times D}\), véc-tơ \(w\in\mathbb R^D\) và bias vô hướng \(b\):

\[
\hat{\mathbf y}=Xw+b\in\mathbb R^N.
\]

Phép cộng \(+b\) **broadcast** bias lên \(N\) giá trị dự đoán. Khi lan truyền ngược, gradient theo \(b\) phải **cộng đóng góp qua các mẫu**, hoặc lấy trung bình nếu loss được trung bình hóa. Đây là lý do gradient theo tham số được dùng chung có thể có hình dạng khác hẳn tensor trung gian.

| Tensor | Shape trong PyTorch | Vai trò |
|---|---|---|
| `X` | `(N, D)` | Đặc trưng của \(N\) mẫu |
| `w` | `(D,)` | Trọng số cho \(D\) đặc trưng |
| `b` | `()` | Một bias vô hướng |
| `X @ w` | `(N,)` | Giá trị tuyến tính từng mẫu |
| `X @ w + b` | `(N,)` | Broadcasting bias |
| `loss` | `()` | Loss vô hướng sau khi reduction |

Nếu thay `mean()` bằng `sum()`, độ lớn gradient thường thay đổi theo số mẫu. Vì vậy khi đối chiếu gradient bằng tay phải xác định đúng quy tắc reduction và các hệ số như \(1/N\) hay \(1/2\).

## 4. Bài toán xuyên suốt: hồi quy tuyến tính có L2

Giả sử có \(N\) mẫu, mỗi mẫu \(D\) đặc trưng, dữ liệu \(X\in\mathbb R^{N\times D}\), nhãn \(\mathbf y\in\mathbb R^N\). Mô hình và hàm mất mát:

\[
\hat{\mathbf y}=Xw+b\mathbf 1,\qquad
\mathbf r=Xw+b\mathbf1-\mathbf y,
\]

\[
\boxed{
\mathcal L(w,b)
=
\frac{1}{2N}\sum_{i=1}^{N}r_i^2
+\frac{\lambda}{2}\sum_{j=1}^{D}w_j^2
}.
\]

Trong đó \(\lambda\geq0\) là hệ số điều chuẩn. Bias **không bị điều chuẩn** trong ví dụ này. Gradient giải tích là:

\[
\boxed{
\nabla_w\mathcal L
=
\frac1N X^\top\mathbf r+\lambda w
},
\qquad
\boxed{
\frac{\partial\mathcal L}{\partial b}
=
\frac1N\sum_{i=1}^{N}r_i
}.
\]

Để nhận ra các thành phần, xét riêng mẫu \(i\): \(\partial r_i/\partial w_j=X_{ij}\), \(\partial r_i/\partial b=1\); đạo hàm \(\tfrac{1}{2N}r_i^2\) theo \(r_i\) bằng \(r_i/N\). Phần L2 đóng góp \(\lambda w_j\) vào gradient theo trọng số và không đóng góp vào bias.

Ở đây ta sẽ đối chiếu **ba kết quả độc lập**: đạo hàm từ công thức, gradient từ autograd và xấp xỉ từ sai phân hữu hạn. Việc cả ba thống nhất là bằng chứng tốt rằng phép tính gradient của ví dụ được viết đúng tại điểm kiểm tra.

## 5. Sai phân hữu hạn là gì?

### 5.1. Sai phân tiến và sai phân trung tâm

Với hàm một biến \(f(t)\), đạo hàm tại \(t\) có thể được xấp xỉ bằng phép tính **chỉ dùng giá trị hàm**:

\[
f'(t)\approx
\frac{f(t+h)-f(t)}{h}
\quad\text{(sai phân tiến)},
\]

hoặc:

\[
\boxed{
f'(t)\approx
\frac{f(t+h)-f(t-h)}{2h}
}
\quad\text{(sai phân trung tâm)}.
\]

Khi \(f\) đủ trơn gần điểm đang xét, sai số cắt cụt của sai phân trung tâm có bậc \(O(h^2)\), so với \(O(h)\) của sai phân tiến. Nhưng \(h\) **không thể tiến về 0 tùy ý trên máy tính**: khi \(h\) quá nhỏ, hai giá trị hàm gần bằng nhau khiến việc trừ chúng mất chữ số chính xác.

Đối với một tham số \(\theta_j\) trong véc-tơ \(\boldsymbol\theta\), giữ nguyên các thành phần còn lại và tính:

\[
g_j^{\mathrm{FD}}
=
\frac{
\mathcal L(\boldsymbol\theta+h\mathbf e_j)
-\mathcal L(\boldsymbol\theta-h\mathbf e_j)
}{2h},
\]

với \(\mathbf e_j\) là véc-tơ đơn vị ở vị trí \(j\). Công thức tạo ra một gradient số để so sánh với \(g_j^{\mathrm{AD}}\) từ autograd.

### 5.2. Tính tay sai phân từ ví dụ ban đầu

Với \(x=2\), \(w=1.5\), \(b=0.5\), \(y=4\), chọn \(h=0.001\). Khi tăng/giảm **chỉ \(w\)**:

\[
\begin{aligned}
\mathcal L(w+h,b)
&=\tfrac12\big[(1.501)(2)+0.5-4\big]^2
=0.124002,\\
\mathcal L(w-h,b)
&=\tfrac12\big[(1.499)(2)+0.5-4\big]^2
=0.126002.
\end{aligned}
\]

Do vậy:

\[
g_w^{\mathrm{FD}}
=\frac{0.124002-0.126002}{0.002}
=-1,
\]

trùng với gradient giải tích và autograd. Khi kiểm tra gradient của \(b\), giữ \(w\) cố định và chỉ thay \(b\pm h\). **Không đồng thời dịch cả \(w\) và \(b\)** nếu đang kiểm tra một đạo hàm riêng.

## 6. Thí nghiệm có thể chạy: autograd, giải tích và sai phân hữu hạn

Đoạn mã sau chỉ cần **PyTorch**. Ta dùng tensor `float64` và dữ liệu cố định để tránh sai lệch do lấy mẫu ngẫu nhiên. Hàm `loss_fn` nhận tham số dưới dạng đối số và luôn tính lại loss từ đầu, giúp việc đánh giá tại \(\theta+h\) và \(\theta-h\) nhất quán.

```python
import torch
from torch.autograd import gradcheck

DTYPE = torch.float64

# X: 4 mẫu, mỗi mẫu 3 đặc trưng; y: 4 nhãn hồi quy.
X = torch.tensor(
    [
        [1.0, 2.0, -1.0],
        [0.5, -1.0, 2.0],
        [2.0, 0.0, 1.0],
        [-1.0, 1.0, 0.5],
    ],
    dtype=DTYPE,
)
y = torch.tensor([1.0, -0.5, 2.0, 0.3], dtype=DTYPE)
lam = 0.05

# Hai tham số lá cần kiểm tra gradient.
w = torch.tensor([0.2, -0.3, 0.4], dtype=DTYPE, requires_grad=True)
b = torch.tensor(0.1, dtype=DTYPE, requires_grad=True)


def loss_fn(weight, bias):
    """Scalar loss: 0.5 * mean(residual**2) + 0.5 * lam * ||w||^2."""
    residual = X @ weight + bias - y
    return 0.5 * residual.square().mean() + 0.5 * lam * weight.square().sum()


# (A) Gradient từ autograd.
loss = loss_fn(w, b)
loss.backward()
grad_w_ad = w.grad.detach().clone()
grad_b_ad = b.grad.detach().clone()

# (B) Gradient giải tích, suy ra bằng quy tắc dây chuyền.
with torch.no_grad():
    r = X @ w + b - y
    grad_w_exact = X.T @ r / X.shape[0] + lam * w
    grad_b_exact = r.mean()


def finite_difference(weight, bias, h=1e-5):
    """Sai phân trung tâm, mỗi lần chỉ thay đúng một phần tử tham số."""
    weight = weight.detach()
    bias = bias.detach()
    grad_weight = torch.empty_like(weight)

    with torch.no_grad():
        for j in range(weight.numel()):
            plus = weight.clone()
            minus = weight.clone()
            plus[j] += h
            minus[j] -= h

            f_plus = loss_fn(plus, bias)
            f_minus = loss_fn(minus, bias)
            grad_weight[j] = (f_plus - f_minus) / (2.0 * h)

        # Bias là tensor 0 chiều: kiểm tra riêng và giữ weight cố định.
        f_plus = loss_fn(weight, bias + h)
        f_minus = loss_fn(weight, bias - h)
        grad_bias = (f_plus - f_minus) / (2.0 * h)

    return grad_weight, grad_bias


# (C) Gradient số chỉ từ các giá trị loss.
grad_w_fd, grad_b_fd = finite_difference(w, b)

# Sai lệch đã chuẩn hóa: với gradient nhỏ, dùng thang đo tối thiểu là 1.
def max_scaled_error(a, other):
    scale = torch.maximum(
        torch.ones_like(a),
        torch.maximum(a.abs(), other.abs()),
    )
    return ((a - other).abs() / scale).max().item()


print("Loss:", loss.item())
print("Autograd w:", grad_w_ad.tolist())
print("Giải tích w:", grad_w_exact.tolist())
print("Sai phân w:", grad_w_fd.tolist())
print("Autograd b:", grad_b_ad.item())
print("Giải tích b:", grad_b_exact.item())
print("Sai phân b:", grad_b_fd.item())

err_w = max_scaled_error(grad_w_ad, grad_w_fd)
err_b = max_scaled_error(grad_b_ad, grad_b_fd)
print("Sai lệch chuẩn hóa lớn nhất:", max(err_w, err_b))

# Ngưỡng minh họa cho hàm trơn và dữ liệu float64 của ví dụ.
assert torch.allclose(grad_w_ad, grad_w_exact, atol=1e-12, rtol=1e-10)
assert torch.allclose(grad_b_ad, grad_b_exact, atol=1e-12, rtol=1e-10)
assert max(err_w, err_b) < 1e-6

# (D) Kiểm tra tự động bằng tiện ích của PyTorch.
w_check = w.detach().clone().requires_grad_(True)
b_check = b.detach().clone().requires_grad_(True)
ok = gradcheck(
    loss_fn,
    (w_check, b_check),
    eps=1e-6,
    atol=1e-5,
    rtol=1e-3,
)
print("torch.autograd.gradcheck:", ok)
```

**Kết quả đối chiếu mong đợi** đối với gradient của ví dụ là:

\[
\nabla_w\mathcal L=(-0.615,\,-1.44,\,1.0075),
\qquad
\frac{\partial\mathcal L}{\partial b}=-0.375.
\]

Các số in ra từ sai phân hữu hạn có thể chênh rất nhỏ ở chữ số cuối do tính toán dấu phẩy động. Mục tiêu là **mức sai lệch rất nhỏ trên đúng dữ liệu và cấu hình này**, không phải đạt sự bằng nhau tuyệt đối với mọi hàm.

### 6.1. Vì sao chọn cách tính trong đoạn mã?

- `weight.detach()` và `bias.detach()` khi tính sai phân tạo ra các bản tham số tách khỏi đồ thị; ta không cần autograd để đo lại giá trị loss.
- `clone()` tạo bản sao độc lập trước khi thay một thành phần, tránh làm đổi tham số gốc và các phép tính khác.
- Khối `torch.no_grad()` ngăn tạo đồ thị mới cho hàng loạt lần đánh giá loss bằng sai phân.
- `torch.float64` có độ chính xác số cao hơn `float32`, đặc biệt hữu ích khi lấy hiệu của hai loss gần nhau.
- Kiểm tra cả gradient theo **véc-tơ \(w\)** và **bias vô hướng \(b\)** giúp phát hiện lỗi broadcast hoặc thiếu hệ số \(1/N\).
- `torch.autograd.gradcheck` kiểm tra Jacobian bằng sai phân số; nó có thể báo lỗi/đưa ra ngoại lệ nếu không đạt ngưỡng đã đặt.

**Giới hạn:** Đây là một kiểm tra **cục bộ** tại một bộ tham số. Một lần khớp gradient không chứng minh hàm loss hay mô hình có ý nghĩa đúng về mặt nghiệp vụ, và cũng không bảo đảm gradient đúng tại mọi điểm.

### 6.2. Tính gradient mất bao nhiêu công?

Với \(P\) tham số vô hướng, sai phân trung tâm cần **hai lần tính loss cho mỗi tham số**: khoảng \(2P\) lần tính forward (chưa kể lần tính gốc). Backpropagation thường hiệu quả hơn rất nhiều khi loss là vô hướng và số tham số lớn. Vì thế:

- Dùng sai phân hữu hạn để **kiểm tra** một phép toán nhỏ, một lớp tự viết hoặc một tập con tham số.
- Dùng autograd để **huấn luyện** mô hình có hàng nghìn đến hàng tỷ tham số.
- Nếu \(P\) lớn, có thể kiểm tra **đạo hàm theo hướng**:

  \[
  \nabla\mathcal L(\boldsymbol\theta)^\top\mathbf v
  \approx
  \frac{\mathcal L(\boldsymbol\theta+h\mathbf v)
    -\mathcal L(\boldsymbol\theta-h\mathbf v)}{2h}.
  \]

  Cách này cần hai phép tính loss cho mỗi hướng \(\mathbf v\), nhưng **chỉ kiểm tra hình chiếu của gradient**, không xác định vị trí từng thành phần bị sai.

## 7. Đọc sai lệch gradient một cách có cơ sở

Một thước đo thường dùng là sai lệch tuyệt đối:

\[
E_{\mathrm{abs},j}=\left|g_j^{\mathrm{AD}}-g_j^{\mathrm{FD}}\right|.
\]

Để các tham số có thang đo khác nhau vẫn dễ so sánh, dùng ví dụ:

\[
E_{\mathrm{scaled},j}
=
\frac{|g_j^{\mathrm{AD}}-g_j^{\mathrm{FD}}|}
{\max\left(1,|g_j^{\mathrm{AD}}|,|g_j^{\mathrm{FD}}|\right)}.
\]

Đây là một **quy ước chẩn đoán**, không phải thước đo duy nhất. Khi gradient gần 0, sai số tương đối thông thường \(|\Delta g|/|g|\) có thể tăng vô hạn hoặc không xác định; khi gradient rất lớn, chỉ nhìn sai số tuyệt đối cũng dễ gây hiểu nhầm.

### 7.1. Chọn bước \(h\)

Không có một \(h\) tốt nhất cho mọi bài toán. Với hàm đủ trơn và giá trị tham số gần thang 1:

- Có thể thử `1e-3`, `1e-4`, `1e-5` hoặc `1e-6` trong `float64` và xem sai lệch có ổn định không.
- Nếu \(h\) **quá lớn**, xấp xỉ phản ánh độ cong trên đoạn rộng, không còn sát đạo hàm tại điểm xét.
- Nếu \(h\) **quá nhỏ**, phép trừ \(\mathcal L(\theta+h)-\mathcal L(\theta-h)\) có thể bị mất độ chính xác.
- Nếu tham số lớn/nhỏ nhiều bậc, cân nhắc \(h_j=\epsilon\max(1,|\theta_j|)\), đồng thời bảo đảm các lần dịch không vượt miền hợp lệ của tham số.
- Với `float32`, sai phân rất nhỏ dễ thiếu chính xác; nên ưu tiên đổi phép kiểm tra sang `float64` nếu phép toán hỗ trợ.

Nếu sai lệch thay đổi mạnh khi thay \(h\), hãy kiểm tra tính trơn, tính xác định và độ chính xác số của hàm loss trước khi kết luận backward sai.

### 7.2. Điểm không khả vi: ví dụ ReLU

Xét \(f(t)=\max(0,t)\). Tại \(t=0\), đạo hàm cổ điển **không tồn tại**. PyTorch thường chọn một **subgradient** bằng 0 tại điểm này, trong khi sai phân trung tâm cho:

\[
\frac{f(h)-f(-h)}{2h}=\frac12
\quad(h>0).
\]

Hai giá trị khác nhau **không chứng minh autograd bị lỗi**: điểm đang kiểm tra nằm đúng tại chỗ gãy. Những phép toán như ReLU, absolute value, max, clamp, chọn top-k hoặc phép so sánh có thể có chỗ không trơn hoặc không lấy đạo hàm được. Nên kiểm tra các điểm nằm ngoài ranh giới hoặc giải thích quy ước subgradient mà thư viện sử dụng.

### 7.3. Những nguyên nhân khác khiến kiểm tra thất bại

| Biểu hiện | Nguyên nhân đáng kiểm tra | Cách xử lý |
|---|---|---|
| Sai phân thay đổi mỗi lần gọi | Dropout, lấy mẫu ngẫu nhiên, batch khác nhau | Cố định dữ liệu, tắt nguồn ngẫu nhiên hoặc dùng cùng mẫu nhiễu |
| Autograd và sai phân lệch hệ số \(N\) | `sum()` so với `mean()` | So lại reduction và hệ số trong công thức |
| Sai khi có bias dùng chung | Không cộng gradient theo trục broadcast | Kiểm tra shape và phép cộng qua mẫu |
| Sai lệch rất lớn chỉ tại vài điểm | ReLU tại 0, clamp, max có giá trị bằng nhau | Dịch điểm kiểm tra khỏi chỗ không trơn |
| Chỉ sai ở tham số rất nhỏ/lớn | Bước \(h\) không tương thích thang đo | Điều chỉnh bước theo từng thành phần |
| `.grad is None` | Tensor không liên quan loss hoặc đã detach; tensor trung gian không giữ grad | Kiểm tra đường đi đồ thị, leaf tensor và `requires_grad` |
| Kiểm tra được lần đầu nhưng sai lần sau | Dữ liệu/trạng thái bị sửa giữa hai lần forward | Giữ phép tính và trạng thái cố định, tránh in-place |
| `gradcheck` không ổn định ở hàm số kém điều kiện | Làm tròn, chia số rất nhỏ, exp/log quá lớn | Cải thiện ổn định số rồi kiểm tra lại |
| Giá trị đúng khi dùng `eval()` nhưng lệch ở `train()` | Dropout/BatchNorm phụ thuộc trạng thái | Kiểm tra ở chế độ xác định; phân biệt mục tiêu từng chế độ |

**Lưu ý với BatchNorm:** chế độ `eval()` dùng thống kê đã lưu và vô hiệu hóa cập nhật thống kê chạy, nhưng **không vô hiệu hóa gradient**. Chế độ `train()` có thể làm trạng thái thay đổi giữa các lần gọi. Cần biết chính xác trạng thái nào được giữ cố định khi kiểm tra.

## 8. Các thao tác PyTorch hay làm mất hoặc sai gradient

### 8.1. Gradient cộng dồn giữa các lần `backward()`

PyTorch **tích lũy** vào `.grad` thay vì mặc định ghi đè. Nếu gọi hai lần backward trên **hai đồ thị mới** của cùng loss mà không xóa grad, giá trị sẽ bằng hai lần gradient ban đầu.

```python
import torch

w = torch.tensor(2.0, requires_grad=True)

(w.square()).backward()
print(w.grad.item())  # 4.0

(w.square()).backward()
print(w.grad.item())  # 8.0: gradient cộng dồn

w.grad = None         # Tương đương xóa gradient cho bước mới.
(w.square()).backward()
print(w.grad.item())  # 4.0
```

Trong vòng lặp huấn luyện, thường gọi `optimizer.zero_grad(set_to_none=True)` trước khi tính loss/backward của bước mới. Nếu cố ý tích lũy gradient qua nhiều mini-batch, phải tính đúng hệ số chuẩn hóa.

### 8.2. `detach()`, `item()` và `no_grad()`

- `tensor.detach()` tạo một góc nhìn tensor không còn kết nối với lịch sử autograd của tensor đó. Dùng khi cần ngừng lan truyền gradient có chủ đích, ví dụ xử lý target cố định; không dùng nhầm ở đường dự đoán đang muốn huấn luyện.
- `tensor.item()` chuyển tensor một phần tử thành số Python để ghi log. Sau khi chuyển thành số Python rồi dựng tensor mới từ số đó, lịch sử gradient **không được nối lại**.
- `with torch.no_grad():` tạm ngăn việc ghi đồ thị cho các phép toán bên trong; hữu ích cho đánh giá sai phân, suy luận hoặc cập nhật tham số có kiểm soát.
- `model.eval()` chỉ chuyển hành vi của các lớp như Dropout/BatchNorm sang chế độ đánh giá, **không** đồng nghĩa tắt autograd.

Ví dụ **ngắt đồ thị** ngoài ý muốn:

```python
import torch

w = torch.tensor(2.0, requires_grad=True)
prediction = w.square()
broken = torch.tensor(prediction.item(), requires_grad=True)
broken.backward()

print("gradient của w:", w.grad)  # None: đường đạo hàm đã bị ngắt.
```

Nếu mục đích là huấn luyện `w`, phải tính loss trực tiếp từ `prediction` còn gắn với đồ thị.

### 8.3. Phép toán tại chỗ (*in-place*) và `.data`

Thay đổi tensor khi đồ thị cần dùng lại giá trị cũ có thể gây lỗi phiên bản hoặc làm sai phép tính. Hạn chế các phép như `add_()`, `mul_()` hoặc gán chỉ số lên tensor có gradient trong forward phức tạp. Không dùng `tensor.data` để sửa tham số, vì cách đó bỏ qua các cơ chế bảo vệ của autograd.

Một bước tối ưu thủ công có thể được viết rõ ràng:

```python
with torch.no_grad():
    w -= learning_rate * w.grad
```

Ở đây phép thay đổi tham số được thực hiện **sau backward**, bên ngoài đồ thị đang lấy đạo hàm. Trong huấn luyện thực tế, optimizer của PyTorch thường đảm nhiệm bước này.

### 8.4. Phép toán không khả vi và phép đổi kiểu

Các phép ép kiểu sang số nguyên, chọn chỉ số rời rạc, `argmax` hoặc phép so sánh thường không cung cấp đường gradient theo lựa chọn rời rạc. Ví dụ, phân loại bằng `argmax` trong tính metric là bình thường; nhưng nếu tạo loss từ **chỉ số argmax** rồi mong gradient chảy ngược về logits, quá trình học sẽ không diễn ra như mong muốn. Hãy tính loss trực tiếp trên **logit/xác suất phù hợp**, rồi dùng argmax cho báo cáo.

## 9. Kiểm tra gradient trong mô hình học sâu thực tế

Kỹ thuật sai phân hữu hạn áp dụng cho nhiều loại dữ liệu, vì nó kiểm tra **đồ thị hàm loss theo tham số**:

| Miền | Ví dụ cần kiểm tra | Điểm dễ sai |
|---|---|---|
| Ảnh | Loss của khối lọc tích chập hoặc phép biến đổi ảnh tùy chỉnh | Shape kênh, padding, cộng gradient trên nhiều vị trí |
| Âm thanh | Lớp biến đổi phổ hoặc loss trên dạng sóng | Số phức, chuẩn hóa biên độ, phép biến đổi không trơn |
| Văn bản | Embedding, attention hoặc loss token tùy chỉnh | Mask, chiều batch/token, reduction, đường gradient qua logits |
| Chuỗi thời gian | Mạng dự báo nhiều bước hoặc loss theo từng mốc | Broadcasting theo thời gian, mask độ dài, tính đúng trung bình |
| Đồ thị | Gom góp thông tin từ nút láng giềng | Cộng/mean theo nút, cạnh trùng, quy tắc lấy chỉ số |

Ví dụ, nếu mạng xử lý một batch ảnh với loss trung bình trên tất cả điểm ảnh, gradient theo một tham số được dùng chung ở nhiều vị trí sẽ tổng hợp đóng góp từ tất cả vị trí, sau đó chịu hệ số reduction. Với attention, cần cố định mask và dữ liệu đầu vào khi kiểm tra. Với mô hình đồ thị dùng hàng xóm lấy mẫu ngẫu nhiên, phải **đóng băng cùng tập cạnh/hàng xóm** qua các lần tính \(\theta+h\) và \(\theta-h\).

Khi tự viết `torch.autograd.Function`, nên kiểm tra `backward()` bằng `gradcheck` trên **input liên tục có gradient** và, nếu hỗ trợ đạo hàm cấp hai, kiểm tra thêm `gradgradcheck`. Không nên dùng sai phân hữu hạn trên chỉ số token hoặc danh sách cạnh vốn là đại lượng rời rạc.

## 10. Bài tập thực hành

### Bài 1. Kiểm tra một hàm phi tuyến trơn

Cho \(f(w)=\log(1+e^{2w})+0.1w^2\). Viết bằng PyTorch, dùng autograd tính \(f'(0.3)\), rồi dùng sai phân trung tâm với \(h=10^{-5}\). So sánh với công thức:

\[
f'(w)=2\sigma(2w)+0.2w,
\qquad
\sigma(t)=\frac{1}{1+e^{-t}}.
\]

**Yêu cầu:** lưu giá trị autograd, giá trị số và sai lệch tuyệt đối. Có thể dùng `torch.nn.functional.softplus(2*w)` để tính hạng tử log-exp ổn định số hơn.

### Bài 2. Tìm lỗi reduction

Cho tensor dự đoán `pred` và nhãn `target` có shape `(16, 5)`. Hai người lập trình loss khác nhau:

```python
loss_a = (pred - target).square().sum()
loss_b = (pred - target).square().mean()
```

Giả sử cả hai dùng cùng tham số và dữ liệu. Gradient theo các tham số khác nhau theo hệ số nào? Hãy kiểm tra bằng autograd tại một điểm có gradient khác 0 và giải thích vì sao.

### Bài 3. Gradient theo tham số bias broadcast

Cho \(X\in\mathbb R^{3\times2}\), \(w\in\mathbb R^2\), \(b\in\mathbb R\), và:

\[
\mathcal L=\frac12\sum_{i=1}^{3}(X_iw+b-y_i)^2.
\]

Viết biểu thức gradient theo \(b\), kiểm tra bằng sai phân trung tâm và giải thích tại sao không có hệ số \(1/3\).

### Bài 4. Tìm giới hạn của phép kiểm tra

Chạy kiểm tra autograd và sai phân trung tâm cho \(f(t)=\operatorname{ReLU}(t)\) tại \(t=-1\), \(t=0\) và \(t=1\). Tại điểm nào hai phép tính có thể khác nhau? Khác nhau có chứng minh autograd sai không?

### Gợi ý tự đối chiếu

1. Gradient đúng là \(2\sigma(0.6)+0.06\), xấp xỉ \(1.3513\). Trong `float64` với hàm trơn và \(h=10^{-5}\), sai số số học thường nhỏ.
2. `sum()` cộng \(16\times5=80\) phần tử, `mean()` chia tổng cho 80. Tại cùng điểm và cùng đồ thị tham số, gradient của `loss_a` bằng **80 lần** gradient của `loss_b`.
3. \(\partial\mathcal L/\partial b=\sum_{i=1}^{3}(X_iw+b-y_i)\). Loss dùng **sum**, không dùng **mean**, nên không có hệ số \(1/3\).
4. Tại \(-1\) và \(1\), ReLU trơn cục bộ, các giá trị khớp khi \(h\) đủ nhỏ; tại \(0\) có chỗ gãy, sai phân trung tâm cho \(0.5\) còn subgradient thư viện có thể là \(0\). Không thể coi sự khác nhau đó là lỗi.

## 11. Danh sách kiểm tra trước khi tin một gradient mới

1. **Đúng bài toán:** loss là vô hướng hay véc-tơ? Nếu véc-tơ, đang kiểm tra gradient của phép gộp nào?
2. **Đúng đường đạo hàm:** tham số cần học có `requires_grad=True`, còn nối với loss và không bị `detach()/item()` ngoài ý muốn?
3. **Đúng công thức:** shape, broadcasting, reduction, hệ số \(1/N\), dấu và điều chuẩn đã được suy ra rõ ràng?
4. **Đúng điểm kiểm tra:** tránh ranh giới không trơn, mẫu ngẫu nhiên thay đổi và trạng thái mô hình thay đổi giữa hai lần forward?
5. **Đúng độ chính xác:** ưu tiên `float64`, thử nhiều giá trị \(h\), so cả sai lệch tuyệt đối lẫn sai lệch theo thang đo?
6. **Đúng phạm vi kết luận:** kiểm tra số giúp xác minh đạo hàm cục bộ; nó không thay thế đánh giá mô hình trên tập validation/test.

**Ghi nhớ:** Autograd cho biết đạo hàm của **những phép toán thực sự được viết trong code**. Sai phân hữu hạn kiểm chứng lại đạo hàm ấy bằng các giá trị hàm được tính độc lập. Khi phối hợp thêm phép suy ra giải tích, cả ba cách trở thành công cụ hiệu quả để tìm lỗi trước khi huấn luyện những mạng sâu lớn và tốn tài nguyên.

