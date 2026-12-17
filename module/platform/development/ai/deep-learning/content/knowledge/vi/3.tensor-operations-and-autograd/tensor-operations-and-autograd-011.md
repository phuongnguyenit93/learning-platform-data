# Tính đạo hàm bậc cao và lựa chọn khi cần giữ đồ thị

Khi huấn luyện mạng nơ-ron, ta thường tính đạo hàm bậc một của hàm mất mát rồi cập nhật trọng số. Nhưng các phương pháp như **gradient penalty**, **meta-learning**, **tối ưu siêu tham số có thể vi phân**, **phân tích độ cong của loss** và **mạng nơ-ron giải phương trình vi phân** đòi hỏi lấy đạo hàm **của một đạo hàm đã tính**. Trong PyTorch, điều này liên quan trực tiếp đến cách autograd tạo và giải phóng đồ thị tính toán.

Bài học thuộc chương **Tensor và autograd** của module **AI_DEEP_LEARNING**, nơi người học thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị. Các ví dụ tập trung vào PyTorch và có thể chuyển sang nhiều loại mạng vì chúng thao tác trên cơ chế vi phân của tensor.

Sau bài học, người học sẽ có thể:

- Giải thích đồ thị tính toán và cách autograd dùng quy tắc dây chuyền để tính gradient.
- Tính đạo hàm bậc hai, Jacobian, Hessian và tích Hessian–vector ở ví dụ nhỏ.
- Chọn đúng giữa `create_graph=True`, `retain_graph=True`, `retain_grad()` và `detach()`.
- Nhận diện các lỗi phổ biến khi backward nhiều lần, làm đứt đồ thị hoặc tiêu tốn bộ nhớ.
- Quyết định có thật sự cần đạo hàm bậc cao trong một bài toán học sâu thực tế hay không.

## 1. Từ đạo hàm bậc một đến đạo hàm bậc cao

Với hàm vô hướng `f:\mathbb{R}^d\rightarrow\mathbb{R}`, **gradient** bậc một là vector các đạo hàm riêng:

$$
\nabla_x f(x)=
\begin{bmatrix}
\frac{\partial f}{\partial x_1}\\
\vdots\\
\frac{\partial f}{\partial x_d}
\end{bmatrix}.
$$

**Hessian** là ma trận đạo hàm bậc hai:

$$
H_f(x)=\nabla_x^2 f(x),\qquad
[H_f(x)]_{ij}=\frac{\partial^2 f}{\partial x_i\partial x_j}.
$$

Nếu `f:\mathbb{R}\rightarrow\mathbb{R}` thì Hessian chỉ có một phần tử và bằng `f''(x)`. Nếu đầu ra là vector `g:\mathbb{R}^d\rightarrow\mathbb{R}^m` thì **Jacobian** có kích thước `m\times d`:

$$
J_g(x)_{ij}=\frac{\partial g_i}{\partial x_j}.
$$

Các đại lượng không thay thế cho nhau:

| Đại lượng | Ánh xạ | Kết quả | Ứng dụng |
|---|---|---|---|
| Gradient `\nabla_x f` | Vector `x` → số `f` | Vector chiều `d` | Cập nhật tham số bằng SGD/Adam |
| Jacobian `J_g` | Vector `x` → vector `g` | Ma trận `m\times d` | Độ nhạy của nhiều đầu ra theo nhiều đầu vào |
| Hessian `H_f` | Vector `x` → số `f` | Ma trận `d\times d` | Độ cong, xấp xỉ bậc hai, điều kiện hóa |
| Hessian–vector product `H_f v` | Vector `v` cho sẵn | Vector chiều `d` | Phương pháp tối ưu bậc hai không lưu toàn Hessian |

Ví dụ với `f(x)=x^3`:

$$
f'(x)=3x^2,\qquad f''(x)=6x.
$$

Tại `x=2`, giá trị lần lượt là `f(2)=8`, `f'(2)=12` và `f''(2)=12`. Cùng một số 12 xuất hiện trong ví dụ này chỉ là trùng hợp; gradient và đạo hàm bậc hai có ý nghĩa khác nhau.

## 2. Autograd xây dựng và sử dụng đồ thị như thế nào?

Khi tensor có `requires_grad=True` tham gia các phép toán được PyTorch theo dõi, các phép toán tạo ra một **đồ thị tính toán động**. Mỗi nút trung gian biết cách truyền thông tin đạo hàm ngược về các đầu vào liên quan. Khi gọi `backward()` hoặc `torch.autograd.grad()`, autograd đi ngược từ đầu ra đến đầu vào theo **quy tắc dây chuyền**:

$$
y=f(g(x))
\quad\Rightarrow\quad
\frac{dy}{dx}=\frac{df}{dg}\frac{dg}{dx}.
$$

Ví dụ:

```python
import torch

x = torch.tensor(2.0, requires_grad=True)
u = x * x           # u = x²
y = u * x           # y = x³

print(x.is_leaf)    # True: tensor đầu vào do ta tạo
print(u.is_leaf)    # False: kết quả của một phép toán
print(y.grad_fn)    # Có grad_fn: autograd biết phép toán đã tạo ra y

y.backward()
print(x.grad)       # tensor(12.): dy/dx = 3x² tại x = 2
```

**Điểm cần nắm:**

- `requires_grad=True` yêu cầu theo dõi gradient liên quan đến tensor; thường dùng cho tham số huấn luyện hoặc đầu vào cần lấy đạo hàm.
- **Leaf tensor** có `requires_grad=True` thường nhận gradient vào thuộc tính `.grad` sau `backward()`. Các tensor trung gian không mặc định lưu `.grad`.
- `grad_fn` cho biết đầu ra có một phép toán được theo dõi để truyền gradient. Gradient bậc một **đã tính ra** chưa chắc có `grad_fn` để lấy tiếp đạo hàm.
- Theo mặc định, các phần đồ thị đã dùng để backward có thể được giải phóng khi không còn cần thiết. Điều này tiết kiệm bộ nhớ, đặc biệt quan trọng với tensor ảnh, phổ âm thanh, chuỗi token dài và minibatch đồ thị.
- Một lượt forward mới thường tạo một đồ thị mới. Đồ thị không phải cấu trúc cố định được định nghĩa một lần cho toàn bộ quá trình huấn luyện.

Nếu `y` không phải vô hướng, `y.backward()` thường cần một vector trọng số `gradient` thích hợp; `torch.autograd.grad` cho phép đặt `grad_outputs`. Phép đạo hàm ngược được tính theo dạng **vector–Jacobian product** (*VJP*), không tự động hiện ra toàn bộ Jacobian của đầu ra vector.

## 3. Phân biệt create_graph, retain_graph, retain_grad và detach

Đây là bốn cơ chế dễ bị nhầm nhất:

| Cơ chế | Tác động | Khi nào dùng? | Không có tác dụng gì? |
|---|---|---|---|
| `create_graph=True` trong `autograd.grad` hoặc `backward` | Tạo **đồ thị cho phép vi phân tiếp kết quả gradient** | Cần đạo hàm bậc hai hoặc gradient đi xuyên qua một bước tính gradient | Không phải cờ chuyên dành cho “backward thêm một lần trên loss cũ” |
| `retain_graph=True` | Giữ lại đồ thị forward đang được dùng thay vì giải phóng phần cần cho backward | Thật sự phải backward/truy vấn gradient nhiều lần trên **cùng kết quả forward** | **Không** tự biến gradient bậc một thành tensor có thể lấy đạo hàm tiếp |
| `tensor.retain_grad()` | Yêu cầu lưu `.grad` của một tensor trung gian không phải leaf | Muốn quan sát gradient của activation để phân tích/debug | Không giữ nguyên đồ thị và không bật đạo hàm bậc cao |
| `tensor.detach()` | Tạo tensor chia sẻ dữ liệu nhưng được tách khỏi lịch sử autograd hiện tại | Cố ý chặn đường truyền gradient hoặc tạo mục tiêu không cần vi phân | Không giúp tính đạo hàm cao hơn; còn có thể làm mất đường gradient cần thiết |

**Quy tắc quyết định:** “Tôi cần **đạo hàm của gradient**?” → dùng `create_graph=True`. “Tôi cần **truyền ngược nhiều lần qua cùng forward**?” → cân nhắc `retain_graph=True`. Hai nhu cầu này độc lập về mặt khái niệm, dù có thể cùng xuất hiện trong một thiết kế phức tạp.

Trong API `torch.autograd.grad`, tham số `retain_graph` mặc định nhận giá trị của `create_graph`. Nghĩa là một lệnh `autograd.grad(..., create_graph=True)` thường đồng thời giữ đồ thị cần thiết cho bước vi phân tiếp theo; **không cần thêm `retain_graph=True` một cách máy móc**. Nên để mặc định, chỉ điều chỉnh khi đã xác định rõ vòng đời đồ thị.

### Sơ đồ chọn nhanh

```mermaid
flowchart TD
    A["Cần tính gradient"] --> B{"Có cần lấy đạo hàm của gradient?"}
    B -->|Có| C["autograd.grad(..., create_graph=True)"]
    B -->|Không| D["autograd.grad(...) hoặc loss.backward()"]
    C --> E{"Cần tái sử dụng cùng forward nhiều lần?"}
    D --> E
    E -->|Có| F["Cân nhắc retain_graph=True và chi phí bộ nhớ"]
    E -->|Không| G["Giữ mặc định, giải phóng đồ thị khi xong"]
```

Đây là sơ đồ hướng dẫn ý tưởng. Trong một số tình huống dùng `create_graph=True`, PyTorch tự chọn mặc định giữ đồ thị, và cần xem xét vòng đời các tensor tham chiếu đến đồ thị đó để không chiếm bộ nhớ không cần thiết.

## 4. Tính đạo hàm bậc hai bằng torch.autograd.grad

Với bài toán đạo hàm bậc hai, nên bắt đầu từ `torch.autograd.grad` vì hàm này **trả về gradient dưới dạng tensor** để ghép vào biểu thức khác mà không mặc định cộng dồn vào `.grad` của leaf tensor.

```python
import torch

x = torch.tensor(2.0, requires_grad=True)
y = x ** 3

# Lần thứ nhất: yêu cầu lưu một đồ thị có thể tiếp tục vi phân.
dy_dx = torch.autograd.grad(y, x, create_graph=True)[0]

# Lần thứ hai: lấy đạo hàm của dy_dx theo chính x.
d2y_dx2 = torch.autograd.grad(dy_dx, x)[0]

print(y.item())              # 8.0
print(dy_dx.item())          # 12.0
print(d2y_dx2.item())        # 12.0
print(dy_dx.requires_grad)   # True
```

Vì `dy_dx=3x^2` là một phép toán có phụ thuộc vào `x`, đồ thị tạo thêm ở lần lấy gradient đầu giúp tính `d^2y/dx^2=6x`.

**Nếu bỏ `create_graph=True` thì sao?**

```python
import torch

x = torch.tensor(2.0, requires_grad=True)
y = x ** 3
dy_dx = torch.autograd.grad(y, x)[0]

print(dy_dx)                # tensor(12.)
print(dy_dx.requires_grad)  # False trong ví dụ này

# torch.autograd.grad(dy_dx, x) sẽ lỗi: dy_dx không có
# lịch sử autograd để vi phân tiếp.
```

Thêm `retain_graph=True` vào lần tính `dy_dx` mà **không** đặt `create_graph=True` vẫn không giải quyết việc `dy_dx` thiếu đồ thị vi phân. Cần phân biệt rõ “đã giữ forward graph” với “đã ghi lại phép tính gradient thành một graph mới”.

## 5. Khi nào thực sự cần retain_graph=True?

### 5.1. Lấy gradient hai lần từ cùng một kết quả forward

Ví dụ sau dùng `y=x^3` đã được tính một lần, nhưng muốn hỏi gradient `dy/dx` hai lần. Lần đầu cần giữ đồ thị để còn dùng ở lần thứ hai:

```python
import torch

x = torch.tensor(2.0, requires_grad=True)
y = x ** 3

grad_first = torch.autograd.grad(y, x, retain_graph=True)[0]
grad_second = torch.autograd.grad(y, x)[0]

print(grad_first.item(), grad_second.item())  # 12.0 12.0
```

Nếu không dùng `retain_graph=True` ở lần đầu, việc hỏi gradient lại từ **chính `y` cũ** thông thường dẫn tới lỗi tương tự “Trying to backward through the graph a second time...”. Lỗi cho biết các tensor trung gian phục vụ backward đã bị giải phóng; không phải mô hình không hỗ trợ đạo hàm.

Một phương án thường tiết kiệm hơn là tính các gradient cần thiết **trong một lần gọi** hoặc forward lại khi thật sự cần. Nếu các loss đến từ cùng forward và sẽ cộng lại thành một mục tiêu, đa số trường hợp chỉ cần:

```python
loss_total = loss_classification + 0.1 * loss_regularization
loss_total.backward()  # chỉ một lần backward
```

Đây là ví dụ **minh họa**, giả sử `loss_classification` và `loss_regularization` đã được tính trong cùng lượt forward. Tránh gọi `backward(retain_graph=True)` theo thói quen trên từng loss vì có thể giữ lại activation rất lớn.

### 5.2. retain_grad() có phải retain_graph không?

Không. Lệnh `retain_grad()` dùng cho một tensor trung gian:

```python
import torch

x = torch.tensor(2.0, requires_grad=True)
hidden = x * x
hidden.retain_grad()  # chỉ muốn xem gradient trên hidden
loss = hidden * 3

loss.backward()
print(x.grad.item())       # 12.0
print(hidden.grad.item())  # 3.0
```

`hidden.retain_grad()` giúp đọc gradient tại activation trung gian sau backward, không cho phép tự động backward thêm một lần qua `loss` và không phải công cụ thay thế `create_graph=True`.

## 6. Jacobian, Hessian và tích Hessian–vector

Với `d` tham số đầu vào, ma trận Hessian đầy đủ có `d^2` phần tử. Khi `d` là hàng triệu trọng số mạng nơ-ron, **tính và lưu Hessian đầy đủ thường không thực tế**. Có thể dùng tích Hessian–vector (*HVP*) mà không tạo toàn ma trận.

### 6.1. Hessian của một hàm nhỏ

Giả sử `f(x_1,x_2)=x_1^3+2x_2^2`. Khi đó:

$$
\nabla f=\begin{bmatrix}3x_1^2\\4x_2\end{bmatrix},
\qquad
H_f=\begin{bmatrix}6x_1&0\\0&4\end{bmatrix}.
$$

Tại `x=(1,2)`, Hessian là `\begin{bmatrix}6&0\\0&4\end{bmatrix}`.

```python
import torch
from torch.func import hessian, jacrev

def f(x):
    return x[0] ** 3 + 2 * x[1] ** 2

x = torch.tensor([1.0, 2.0])
grad = jacrev(f)(x)
H = hessian(f)(x)

print(grad)  # tensor([3., 8.])
print(H)     # tensor([[6., 0.], [0., 4.]])
```

`torch.func.jacrev` và `torch.func.hessian` thuận tiện cho đạo hàm có cấu trúc. Về mặt nguyên lý, `torch.func.hessian` thường sử dụng kết hợp **forward-mode** và **reverse-mode** automatic differentiation. Những toán tử không hỗ trợ đầy đủ các biến đổi này có thể đòi hỏi chiến lược khác, chẳng hạn ghép `jacrev` với `jacrev` tùy mục tiêu và khả năng hỗ trợ của phiên bản PyTorch.

### 6.2. Hessian–vector product không dựng Hessian đầy đủ

Với một vector `v` cố định:

$$
H_f(x)v = \nabla_x\left(\nabla_x f(x)\cdot v\right)
$$

cho hàm `f` có đạo hàm bậc hai liên tục ở điểm đang xét. Ta chỉ cần lấy gradient hai lần:

```python
import torch

x = torch.tensor([1.0, 2.0], requires_grad=True)
v = torch.tensor([2.0, 3.0])

loss = (x ** 3).sum()                # f = x1^3 + x2^3
grad_x = torch.autograd.grad(
    loss, x, create_graph=True
)[0]                                  # [3x1², 3x2²]

hvp = torch.autograd.grad(
    (grad_x * v).sum(), x
)[0]                                  # H @ v

print(grad_x)  # tensor([3., 12.], grad_fn=...)
print(hvp)     # tensor([12., 36.])
```

Trong ví dụ, `H_f(x)=\operatorname{diag}(6,12)`, nên nhân với `v=(2,3)` được `(12,36)`. Tích Hessian–vector được dùng trong một số phương pháp Newton xấp xỉ, phân tích phổ Hessian, ước lượng độ cong và nghiên cứu độ nhạy tham số.

**Ghi chú về vector–Jacobian product:** Khi `g=\nabla f`, lệnh `autograd.grad(g, x, grad_outputs=v)` tính `J_g^\top v=H_f^\top v`. Với `f` trơn đủ mức, Hessian đối xứng và kết quả trùng `H_f v`; cách viết tích vô hướng `(g*v).sum()` trong ví dụ giúp thể hiện ý tưởng trực quan.

## 7. Tình huống ứng dụng trong huấn luyện mạng nơ-ron

### 7.1. Gradient penalty: loss phụ thuộc vào gradient theo đầu vào

Trong một số thiết kế bộ phân biệt (*critic*) cho mô hình sinh ảnh hoặc âm thanh, ta phạt độ lớn gradient của điểm critic theo đầu vào `x`:

$$
\mathcal{L}_{\mathrm{gp}}
=\lambda\,\mathbb{E}_{\tilde x}
\left(\left\|\nabla_{\tilde x}D_{\theta}(\tilde x)\right\|_2-1\right)^2.
$$

Để cập nhật tham số `\theta` của critic bằng penalty này, cần cho phép gradient của loss **đi xuyên qua** phép tính `\nabla_{\tilde x}D_{\theta}`. Vì thế `create_graph=True` là cần thiết:

```python
import torch

# critic: mạng nơ-ron đã khởi tạo; x_mix: mẫu nội suy có
# dạng [batch_size, channels, height, width] cho bài toán ảnh.
x_mix = x_mix.detach().requires_grad_(True)
score = critic(x_mix)                       # ví dụ [B, 1]

grad_input = torch.autograd.grad(
    outputs=score.sum(),
    inputs=x_mix,
    create_graph=True,
)[0]

grad_norm = grad_input.flatten(start_dim=1).norm(p=2, dim=1)
gradient_penalty = ((grad_norm - 1.0) ** 2).mean()

# Ví dụ: loss_critic_main được tạo từ cùng critic và batch tương ứng.
critic_loss = loss_critic_main + penalty_weight * gradient_penalty
critic_loss.backward()
```

Đoạn mã là **khung tích hợp**, không chạy độc lập vì `critic`, `x_mix`, `loss_critic_main` và `penalty_weight` phải được định nghĩa trong vòng huấn luyện. Mục tiêu ở đây là làm rõ vì sao gradient penalty cần `create_graph=True`: nếu gradient đầu vào bị tách khỏi đồ thị, thành phần penalty không còn cung cấp đạo hàm bậc cao cần thiết cho tham số critic.

Mẫu `x_mix` phải được chuẩn bị đúng theo phương pháp huấn luyện; việc `detach()` tại đây là cố ý ngắt liên kết với quá trình xây mẫu ở phía trước, rồi tạo đầu vào mới cần gradient. Không nên dùng `detach()` tùy tiện cho `grad_input` hoặc `gradient_penalty`.

### 7.2. Meta-learning: vi phân xuyên qua bước cập nhật bên trong

Trong *model-agnostic meta-learning* (MAML) dạng đơn giản, một bước cập nhật bên trong là:

$$
\theta'=\theta-\alpha\nabla_\theta \mathcal{L}_{\mathrm{train}}(\theta).
$$

Mục tiêu bên ngoài dùng `\mathcal{L}_{\mathrm{val}}(\theta')`. Đạo hàm của mục tiêu ngoài theo `\theta` phải xét việc `\theta'` phụ thuộc **vào gradient của loss trong**, vì vậy xuất hiện Hessian:

$$
\frac{\partial \theta'}{\partial\theta}
=I-\alpha\nabla_\theta^2\mathcal{L}_{\mathrm{train}}(\theta).
$$

Ví dụ một tham số:

```python
import torch

theta = torch.tensor(1.0, requires_grad=True)
alpha = 0.1

train_loss = (theta - 3.0) ** 2
inner_grad = torch.autograd.grad(
    train_loss, theta, create_graph=True
)[0]

theta_updated = theta - alpha * inner_grad
validation_loss = (theta_updated - 1.0) ** 2
meta_grad = torch.autograd.grad(validation_loss, theta)[0]

print(theta_updated.item())  # 1.4
print(meta_grad.item())      # xấp xỉ 0.64
```

Ở đây `\theta'=1-0{,}1\cdot(-4)=1{,}4` và `\frac{d\theta'}{d\theta}=1-2\alpha=0{,}8`. Do `\frac{d\mathcal{L}_{\mathrm{val}}}{d\theta'}=2(1{,}4-1)=0{,}8`, gradient ngoài là `0{,}8\cdot0{,}8=0{,}64`.

Nếu chỉ cần **xấp xỉ bậc một**, một số phương pháp cố ý bỏ qua đạo hàm xuyên qua gradient trong. Quyết định này thay đổi thuật toán; không nên âm thầm bỏ `create_graph=True` rồi coi kết quả vẫn là gradient bậc hai chính xác.

### 7.3. Đạo hàm đầu vào trong mô hình vật lý hoặc phân tích độ nhạy

Một mạng `u_\theta(x,t)` có thể xấp xỉ nghiệm phương trình vi phân. Chẳng hạn muốn huấn luyện bằng sai số của phương trình nhiệt:

$$
r(x,t)=\frac{\partial u_\theta}{\partial t}
-\kappa\frac{\partial^2 u_\theta}{\partial x^2},
\qquad
\mathcal{L}_{\mathrm{physics}}=\frac{1}{N}\sum_i r(x_i,t_i)^2.
$$

Để tính đạo hàm không gian bậc hai và vẫn truyền gradient từ `\mathcal{L}_{\mathrm{physics}}` về `\theta`, cần duy trì những liên kết autograd thích hợp giữa đầu vào, đạo hàm và tham số. Với mạng sử dụng kích hoạt có đạo hàm bậc hai bằng 0 ở hầu hết mọi nơi (ví dụ ReLU), mô hình hóa đại lượng vi phân bậc hai có thể gặp hạn chế; nên xem xét hàm kích hoạt trơn và yêu cầu vật lý của phương trình.

Các ứng dụng tương tự có thể xuất hiện trong phân tích độ nhạy của bộ phân loại ảnh, hệ thống âm thanh, chuỗi thời gian và mô hình đồ thị; tuy nhiên, **saliency gradient bậc một** để giải thích một dự đoán thường không đòi hỏi đạo hàm bậc hai.

## 8. Chi phí và lựa chọn triển khai

Đạo hàm bậc cao có thể đắt đáng kể vì phải giữ thêm các tensor và ghi lại các phép toán trong quá trình tính gradient. Không có một hệ số chi phí cố định cho mọi mạng: chi phí phụ thuộc kiến trúc, kích thước batch, kích thước tham số, số bậc đạo hàm và cách triển khai toán tử.

| Nhu cầu thật sự | Lựa chọn khởi đầu | Lưu ý |
|---|---|---|
| Huấn luyện thông thường với loss vô hướng | `loss.backward()` | Không bật giữ đồ thị nếu chỉ backward một lần |
| Lấy gradient như một tensor để tính tiếp một loss | `torch.autograd.grad(..., create_graph=True)` | Đảm bảo các phép toán sau đó vẫn nằm trong đồ thị |
| Tính gradient nhiều lần trên cùng một forward | `retain_graph=True` ở các lần cần giữ | Cân nhắc gộp loss hoặc tính lại forward để giảm bộ nhớ |
| Quan sát gradient tại activation | `activation.retain_grad()` | Chỉ dùng nếu cần debug/giải thích |
| Tính Hessian nhỏ | `torch.func.hessian(f)(x)` | Hessian đầy đủ có `O(d^2)` phần tử |
| Chỉ cần `Hv` | Hai lần `autograd.grad` với `create_graph=True` ở lần đầu | Không dựng ma trận Hessian |
| Cố ý dừng gradient qua một nhánh | `detach()` hoặc `torch.no_grad()` tùy thiết kế | Cần xác định gradient nào phải bị chặn |
| Suy luận không cần gradient | `torch.no_grad()` hoặc `torch.inference_mode()` | Không dùng bao quanh phép tính cần autograd |

**Lưu ý về `torch.no_grad()`:** khối này ngừng ghi nhận nhiều phép toán cho backward, dù input trước đó có `requires_grad=True`. `torch.inference_mode()` thường còn tối ưu hơn cho suy luận, nhưng các tensor được tạo trong chế độ đó có những hạn chế khi dùng lại trong phép toán được autograd theo dõi. Vì vậy, phải tính đạo hàm bậc cao trong chế độ cho phép ghi đồ thị.

**Lưu ý về `backward(create_graph=True)`:** PyTorch cảnh báo có thể hình thành vòng tham chiếu giữa tham số và `.grad`, gây tăng bộ nhớ nếu giữ lâu. Đối với đạo hàm bậc cao, thường nên dùng `torch.autograd.grad`. Nếu đã dùng `backward(create_graph=True)`, cần quản lý việc đưa `.grad` về `None` sau khi dùng theo tài liệu và thiết kế của vòng huấn luyện.

Không áp dụng một công thức “luôn thêm `retain_graph=True` khi gặp RuntimeError” vì nó có thể che khuất lỗi cấu trúc vòng lặp và làm bộ nhớ tăng. Cần tìm đúng nơi đã dùng đồ thị lần thứ nhất và quyết định có cần giữ hay tính mới.

## 9. Các lỗi điển hình và cách khắc phục

### 9.1. “Trying to backward through the graph a second time”

**Nguyên nhân thường gặp:** dùng lại một đồ thị forward mà autograd đã giải phóng các tensor trung gian cần cho backward.

**Cách xử lý:** nếu hai loss có thể cộng trước backward, hãy cộng rồi backward một lần. Nếu thực sự cần hai lần lan truyền ngược từ cùng forward, đặt `retain_graph=True` ở lần trước cuối cùng. Nếu mô hình đang huấn luyện theo batch mới, forward lại để có đồ thị mới.

### 9.2. “does not require grad and does not have a grad_fn”

**Nguyên nhân thường gặp:** quên `requires_grad=True` ở đầu vào, quên `create_graph=True` khi cần đạo hàm của gradient, hoặc đã làm đứt đồ thị bằng `detach()`, `no_grad()`, `.item()` hay chuyển qua NumPy.

**Cách xử lý:** in `requires_grad`, `is_leaf`, `grad_fn` tại từng bước; đảm bảo đối tượng định vi phân thật sự còn phụ thuộc vào input cần lấy đạo hàm.

### 9.3. Dùng `.backward()` nhiều lần nhưng gradient lớn dần không mong muốn

Với leaf tensor, `.backward()` **cộng dồn** gradient vào `.grad`. Nếu không xóa gradient trước lượt tối ưu tiếp theo, gradient mới được cộng với gradient cũ:

```python
optimizer.zero_grad(set_to_none=True)
loss = model(inputs).sum()  # chỉ là ví dụ: inputs/model đã có
loss.backward()
optimizer.step()
```

Khối trên minh họa một bước cập nhật giả định, không phải toàn bộ vòng huấn luyện. `optimizer.zero_grad(set_to_none=True)` xóa gradient cũ mà **không cần giữ lại đồ thị tính toán**. Tích lũy gradient có chủ đích qua nhiều minibatch là một kỹ thuật khác, cần điều chỉnh cách chia loss và lịch optimizer tương ứng.

### 9.4. Lỗi do phép toán tại chỗ (in-place)

Một số phép sửa tensor tại chỗ, ví dụ `x.add_(...)` hoặc chỉnh phần tử của activation, có thể làm thay đổi dữ liệu autograd cần cho backward. PyTorch sẽ báo lỗi version counter trong nhiều trường hợp. Khi học đạo hàm bậc cao, nên bắt đầu bằng các phép toán ngoài chỗ (out-of-place); chỉ tối ưu in-place sau khi hiểu rõ các ràng buộc.

### 9.5. Đạo hàm bậc hai bằng 0 hoặc không xác định

Không phải mọi hàm đều có đạo hàm bậc hai tại mọi điểm. Ví dụ `f(x)=|x|` không khả vi tại `x=0`; ReLU có đạo hàm bậc hai bằng 0 gần như mọi nơi theo nghĩa thông thường. Autograd có thể cung cấp quy ước gradient tại điểm gãy, nhưng quy ước đó không biến hàm thành trơn.

Nếu hàm **không phụ thuộc** vào một input, `autograd.grad` có thể báo rằng input không được sử dụng trong đồ thị. Có thể xem xét `allow_unused=True` hoặc `materialize_grads=True` theo mục tiêu, nhưng cần hiểu sự khác biệt giữa **đạo hàm bằng 0 thực sự** và **không có đường phụ thuộc trong đồ thị**, tránh dùng giá trị 0 để che lỗi.

## 10. Kiểm tra đạo hàm bằng phép sai phân hữu hạn

Khi tự cài một biểu thức phức tạp, có thể kiểm tra gradient bậc một bằng **sai phân trung tâm**:

$$
f'(x)\approx\frac{f(x+\varepsilon)-f(x-\varepsilon)}{2\varepsilon}.
$$

Đối với đạo hàm bậc hai của hàm một biến:

$$
f''(x)\approx\frac{f(x+\varepsilon)-2f(x)+f(x-\varepsilon)}{\varepsilon^2}.
$$

`\varepsilon` quá lớn gây sai số cắt cụt; quá nhỏ gây lỗi làm tròn, đặc biệt với `float32`. PyTorch có công cụ kiểm tra số `torch.autograd.gradcheck` và `torch.autograd.gradgradcheck` để đối chiếu đạo hàm tự động với gần đúng số trong các điều kiện phù hợp.

```python
import torch

def f(x):
    return (x ** 3).sum()

x = torch.tensor([1.1, 2.0], dtype=torch.double, requires_grad=True)

print(torch.autograd.gradcheck(f, (x,)))      # True khi kiểm tra đạt
print(torch.autograd.gradgradcheck(f, (x,)))  # True khi kiểm tra đạt
```

Để phép kiểm tra có ý nghĩa, hàm nên có hành vi xác định khi lặp lại, sử dụng kiểu số đủ chính xác (thường là `float64`), không dựa vào các điểm không khả vi và tránh các tensor có vùng nhớ chồng lấn gây sai kết quả kiểm tra. Các kiểm tra này hỗ trợ phát hiện sai đạo hàm trong ví dụ, nhưng không thay thế đánh giá hội tụ huấn luyện hay kiểm tra đúng mục tiêu toán học của mô hình.

## 11. Tự luyện tập

Hãy dự đoán **kết quả và cờ autograd cần dùng** trước khi xem lời giải.

1. Với `f(x)=x^4+2x^2` tại `x=2`, tính `f'(2)` và `f''(2)`. Viết các lệnh `autograd.grad` cần thiết.
2. Một mạng có hai loss `L_1` và `L_2` từ cùng một forward. Mục tiêu tối ưu là `L_1+0{,}2L_2`. Nên backward hai lần với `retain_graph=True` hay cộng loss rồi backward một lần?
3. Tại sao `torch.autograd.grad(y, x, retain_graph=True)[0]` **không đủ** để lấy đạo hàm bậc hai của `y=x^3`?
4. Cho `f(x_1,x_2)=x_1^2+3x_2^2`, `x=(2,1)`, `v=(1,4)`. Tính `H_fv` và giải thích vì sao không cần dựng Hessian.
5. Trong gradient penalty, lập trình viên viết `grad_input = autograd.grad(score.sum(), x)[0]`, sau đó `penalty = grad_input.square().mean()` và `penalty.backward()` để cập nhật critic. Điều gì thiếu?
6. Một batch ảnh có kích thước lớn khiến GPU hết bộ nhớ sau khi thêm `retain_graph=True` vào mọi `backward()`. Nêu hai thay đổi kỹ thuật ưu tiên kiểm tra trước.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. `f'(x)=4x^3+4x` nên `f'(2)=32+8=40`; `f''(x)=12x^2+4` nên `f''(2)=48+4=52`. Lấy gradient lần đầu với `create_graph=True` rồi lấy gradient lần hai trên tensor kết quả.
2. **Cộng loss rồi backward một lần** vì mục tiêu là tổng có trọng số, không có lý do giữ đồ thị để backward riêng từng thành phần.
3. `retain_graph=True` chỉ giữ đồ thị forward để có thể truy vấn lại; muốn đạo hàm của **gradient**, lần tính gradient đầu phải dùng `create_graph=True`.
4. `H_f=\operatorname{diag}(2,6)` nên `H_fv=(2,24)`. Tính `g=\nabla f` với `create_graph=True` rồi lấy `\nabla_x(g\cdot v)`.
5. Thiếu `create_graph=True` ở lần tính gradient theo đầu vào. Nếu không có nó, trong tình huống thông thường gradient vừa tính không mang đồ thị cho việc vi phân tiếp về tham số critic.
6. Kiểm tra **(i)** gộp các loss để chỉ backward một lần và bỏ `retain_graph=True` không cần thiết, **(ii)** forward lại hoặc tính gradient theo từng phần có kiểm soát bộ nhớ. Có thể xem lại batch size và các tham chiếu giữ activation nếu vẫn thiếu bộ nhớ.

</details>

**Ghi nhớ:** `create_graph=True` trả lời câu hỏi **“gradient này có cần được vi phân tiếp không?”**, còn `retain_graph=True` trả lời **“đồ thị forward hiện tại có cần dùng lại cho một lượt backward khác không?”**. Chọn đúng cơ chế giúp tính đạo hàm bậc cao chính xác mà vẫn kiểm soát được thời gian tính toán và bộ nhớ khi huấn luyện mạng nơ-ron.
