# Đạo hàm, đạo hàm riêng, gradient, Jacobian và Hessian

Trong **Deep Learning**, một mô hình biến dữ liệu đầu vào thành dự đoán bằng nhiều phép biến đổi liên tiếp. Để huấn luyện, ta cần biết: nếu thay đổi một trọng số một lượng nhỏ, hàm mất mát (*loss*) sẽ thay đổi theo hướng nào và bao nhiêu? Đạo hàm, gradient và quy tắc dây chuyền trả lời câu hỏi đó; Jacobian mô tả độ nhạy của một phép biến đổi nhiều đầu ra; Hessian cho biết độ cong của hàm mất mát quanh một điểm.

Bài học thuộc chương **Toán học nền tảng** của mô-đun **AI_DEEP_LEARNING**. Các công cụ dưới đây xuất hiện khi thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**. Chúng cũng giúp lý giải vì sao các kiến trúc học biểu diễn và phương pháp tối ưu có hành vi khác nhau trong thực nghiệm.

## 1. Mục tiêu học tập và quy ước

Sau bài này, người học có thể:

1. Phân biệt đạo hàm một biến, đạo hàm riêng, gradient, Jacobian và Hessian theo **đầu vào, đầu ra và kích thước**.
2. Tính các đại lượng trên cho hàm đơn giản; dùng quy tắc dây chuyền để lan truyền đạo hàm qua nhiều lớp.
3. Giải thích gradient descent, *backpropagation*, độ cong và các trường hợp hàm không khả vi.
4. Đối chiếu phép tính tay với cơ chế *automatic differentiation* của PyTorch và kiểm tra gradient bằng sai phân hữu hạn.

Trong bài, các vector được viết theo **dạng cột**; với $x\in\mathbb{R}^n$, ký hiệu $x^\top$ là chuyển vị. Nếu $f:\mathbb{R}^n\to\mathbb{R}$ thì $\nabla f(x)$ là vector cột kích thước $n\times1$. Nếu $F:\mathbb{R}^n\to\mathbb{R}^m$ thì Jacobian $J_F(x)$ có kích thước $m\times n$. Quy ước này quyết định vị trí dấu chuyển vị trong các công thức lan truyền ngược.

| Khái niệm | Kiểu hàm thường xét | Kết quả | Câu hỏi trả lời |
| --- | --- | --- | --- |
| Đạo hàm $f'(x)$ | $\mathbb{R}\to\mathbb{R}$ | Một số | Đầu ra thay đổi nhanh đến đâu khi $x$ đổi? |
| Đạo hàm riêng $\partial f/\partial x_i$ | $\mathbb{R}^n\to\mathbb{R}$ | Một số cho mỗi biến | Đổi riêng $x_i$ thì $f$ phản ứng thế nào? |
| Gradient $\nabla f$ | $\mathbb{R}^n\to\mathbb{R}$ | Vector $n\times1$ | Hướng tăng nhanh nhất tại điểm đang xét là gì? |
| Jacobian $J_F$ | $\mathbb{R}^n\to\mathbb{R}^m$ | Ma trận $m\times n$ | Mọi đầu ra phản ứng với mọi đầu vào thế nào? |
| Hessian $H_f$ | $\mathbb{R}^n\to\mathbb{R}$ | Ma trận $n\times n$ | Độ dốc thay đổi và bề mặt cong thế nào? |

## 2. Đạo hàm của hàm một biến

Với $f:\mathbb{R}\to\mathbb{R}$, đạo hàm tại $x$ được định nghĩa bởi giới hạn:

$$
f'(x)=\lim_{h\to0}\frac{f(x+h)-f(x)}{h},
$$

nếu giới hạn tồn tại và hữu hạn. Về hình học, đó là độ dốc tiếp tuyến của đồ thị $y=f(x)$; về tính toán, đó là hệ số của xấp xỉ tuyến tính khi $h$ đủ nhỏ:

$$
f(x+h)\approx f(x)+f'(x)h.
$$

Ví dụ, $f(x)=x^2$ có $f'(x)=2x$. Tại $x=3$, $f'(3)=6$: khi tăng $x$ từ $3$ lên $3.01$, đầu ra tăng xấp xỉ $6\cdot0.01=0.06$ (giá trị thực là $9.0601-9=0.0601$).

Một số quy tắc thường dùng:

| Phép tính | Đạo hàm | Điều kiện hoặc ghi chú |
| --- | --- | --- |
| $x^p$ | $px^{p-1}$ | Tại những điểm biểu thức xác định và khả vi |
| $e^x$ | $e^x$ | Mọi $x\in\mathbb R$ |
| $\ln x$ | $1/x$ | $x>0$ |
| $\sin x$, $\cos x$ | $\cos x$, $-\sin x$ | Mọi $x\in\mathbb R$ |
| $u(x)+v(x)$ | $u'(x)+v'(x)$ | Quy tắc tổng |
| $u(x)v(x)$ | $u'v+uv'$ | Quy tắc tích |
| $g(u(x))$ | $g'(u(x))u'(x)$ | **Quy tắc dây chuyền** |

Quy tắc dây chuyền đặc biệt quan trọng: với $z=wx+b$, $a=\sigma(z)$, $\sigma(z)=1/(1+e^{-z})$, ta có

$$
\frac{da}{dw}=\underbrace{\frac{da}{dz}}_{a(1-a)}\underbrace{\frac{dz}{dw}}_{x}=a(1-a)x.
$$

Nghĩa là để tìm tác động của $w$ lên đầu ra, ta nhân độ nhạy của từng phép biến đổi trên đường từ $w$ tới đầu ra. Mạng nơ-ron sâu thực hiện đúng nguyên lý này trên một đồ thị tính toán lớn.

## 3. Đạo hàm riêng và gradient

Với $f(x_1,\ldots,x_n)$, **đạo hàm riêng** theo $x_i$ xem các biến khác là hằng số:

$$
\frac{\partial f}{\partial x_i}(x)=\lim_{h\to0}\frac{f(x_1,\ldots,x_i+h,\ldots,x_n)-f(x)}{h}.
$$

Gom tất cả đạo hàm riêng cấp một thành **gradient**:

$$
\nabla f(x)=\begin{bmatrix}\partial f/\partial x_1\\\vdots\\\partial f/\partial x_n\end{bmatrix}\in\mathbb{R}^n.
$$

**Ví dụ tính tay.** Xét $f(x,y)=x^2y+\sin y$. Khi đó:

$$
\frac{\partial f}{\partial x}=2xy,\qquad
\frac{\partial f}{\partial y}=x^2+\cos y,
$$

$$
\nabla f(x,y)=\begin{bmatrix}2xy\\x^2+\cos y\end{bmatrix}.
$$

Tại $(x,y)=(1,2)$, $\nabla f(1,2)=[4,\,1+\cos 2]^\top\approx[4,\,0.5839]^\top$. Thành phần thứ nhất cho biết mức thay đổi của $f$ khi chỉ tăng $x$; thành phần thứ hai khi chỉ tăng $y$.

Nếu thay đổi đồng thời theo vector $\Delta x$ nhỏ, vi phân toàn phần cho:

$$
f(x+\Delta x)-f(x)\approx\nabla f(x)^\top\Delta x.
$$

Với hướng đơn vị $v$ ($\|v\|_2=1$), đạo hàm theo hướng là $D_vf(x)=\nabla f(x)^\top v$. Theo bất đẳng thức Cauchy–Schwarz, nó lớn nhất khi $v$ cùng hướng gradient, với điều kiện gradient khác $0$. Do đó:

- **$+\nabla f$**: hướng tăng nhanh nhất theo khoảng cách Euclid ở gần điểm đang xét.
- **$-\nabla f$**: hướng giảm nhanh nhất ở gần điểm đang xét.
- **$\nabla f=0$**: điểm dừng, có thể là cực tiểu, cực đại hoặc điểm yên ngựa; chưa đủ để kết luận tối ưu.

Kết quả về “hướng nhanh nhất” phụ thuộc vào việc đo độ dài bằng chuẩn Euclid và cách tham số hóa các biến. Khi các tham số có thang đo khác nhau, độ lớn thành phần gradient cũng có thể rất khác nhau.

### Gradient descent trong một bài toán dự đoán

Giả sử một mô hình hồi quy tuyến tính dự đoán $\hat y=w_1x_1+w_2x_2+b$, với loss cho **một mẫu**:

$$
L(w_1,w_2,b)=\frac12(\hat y-y)^2.
$$

Áp dụng quy tắc dây chuyền, đặt $e=\hat y-y$:

$$
\frac{\partial L}{\partial w_1}=ex_1,\quad
\frac{\partial L}{\partial w_2}=ex_2,\quad
\frac{\partial L}{\partial b}=e.
$$

Cho $x=(2,-1)$, $y=1$, $w=(0.5,1)$, $b=0$. Ta có $\hat y=0$, $e=-1$, $L=0.5$ và:

$$
\nabla_{(w_1,w_2,b)}L=\begin{bmatrix}-2\\1\\-1\end{bmatrix}.
$$

Cập nhật một bước **gradient descent** với tốc độ học $\eta=0.1$:

$$
\theta_{\mathrm{mới}}=\theta-\eta\nabla_\theta L
\quad\Rightarrow\quad
(w_1,w_2,b)=(0.7,0.9,0.1).
$$

Dự đoán mới là $\hat y=0.7\cdot2+0.9\cdot(-1)+0.1=0.6$; loss mới $=\tfrac12(0.6-1)^2=0.08$. Loss giảm ở **bước cập nhật cụ thể này**; điều đó không bảo đảm mọi tốc độ học hay mọi bước đều làm loss giảm. Khi huấn luyện trên nhiều mẫu, loss thường được lấy trung bình hoặc tổng, và gradient phải tương ứng với đúng cách gộp đó.

## 4. Jacobian: đạo hàm của hàm vector

Nếu $F(x)=[F_1(x),\ldots,F_m(x)]^\top$ ánh xạ từ $\mathbb R^n$ sang $\mathbb R^m$, thì **Jacobian** là:

$$
J_F(x)=\begin{bmatrix}
\dfrac{\partial F_1}{\partial x_1}&\cdots&\dfrac{\partial F_1}{\partial x_n}\\
\vdots&\ddots&\vdots\\
\dfrac{\partial F_m}{\partial x_1}&\cdots&\dfrac{\partial F_m}{\partial x_n}
\end{bmatrix}\in\mathbb R^{m\times n}.
$$

Mỗi **hàng** mô tả độ nhạy của một đầu ra đối với mọi đầu vào. Với perturbation $\Delta x$ nhỏ:

$$
F(x+\Delta x)-F(x)\approx J_F(x)\Delta x.
$$

**Ví dụ hai đầu vào, hai đầu ra.** Cho

$$
F(x_1,x_2)=\begin{bmatrix}x_1^2+x_2\\x_1x_2\end{bmatrix},\qquad
J_F(x_1,x_2)=\begin{bmatrix}2x_1&1\\x_2&x_1\end{bmatrix}.
$$

Tại $x=(2,3)^\top$, $J_F(x)=\begin{bmatrix}4&1\\3&2\end{bmatrix}$. Nếu đầu vào dịch một lượng $\Delta x=(0.01,-0.02)^\top$, độ thay đổi đầu ra xấp xỉ:

$$
\Delta F\approx J_F\Delta x
=\begin{bmatrix}4&1\\3&2\end{bmatrix}
\begin{bmatrix}0.01\\-0.02\end{bmatrix}
=\begin{bmatrix}0.02\\-0.01\end{bmatrix}.
$$

### Quy tắc dây chuyền dạng ma trận

Với $F:\mathbb R^n\to\mathbb R^m$ và $G:\mathbb R^m\to\mathbb R^k$, ta có:

$$
J_{G\circ F}(x)=J_G(F(x))J_F(x),
\qquad (k\times n)=(k\times m)(m\times n).
$$

Nếu đầu ra cuối là **một loss vô hướng** $L:\mathbb R^m\to\mathbb R$, phiên bản thường dùng trong lan truyền ngược là:

$$
\boxed{\nabla_x\big[L(F(x))\big]=J_F(x)^\top\nabla_zL(z)\big|_{z=F(x)}}.
$$

**Kiểm tra bằng tay.** Với $F$ ở trên, đặt $L(z_1,z_2)=z_1+2z_2$, nên $\nabla_zL=[1,2]^\top$. Tại $x=(2,3)$:

$$
\nabla_x(L\circ F)=\begin{bmatrix}4&3\\1&2\end{bmatrix}
\begin{bmatrix}1\\2\end{bmatrix}
=\begin{bmatrix}10\\5\end{bmatrix}.
$$

Tính trực tiếp $L(F(x))=x_1^2+x_2+2x_1x_2$ cũng cho gradient $[2x_1+2x_2,\,1+2x_1]^\top=[10,5]^\top$. Đây là cách kiểm tra chiều ma trận và dấu chuyển vị.

Trong thực tế, số phần tử Jacobian của một lớp có thể rất lớn. **Backpropagation** thường tính trực tiếp tích $J_F^\top v$ (*vector–Jacobian product*, VJP), nên không cần lưu toàn bộ Jacobian dưới dạng ma trận đặc.

## 5. Hessian: đạo hàm cấp hai và độ cong

Với hàm vô hướng $f:\mathbb R^n\to\mathbb R$ có đạo hàm riêng cấp hai, **Hessian** là Jacobian của gradient:

$$
H_f(x)=\nabla_x^2 f(x)=
\begin{bmatrix}
\dfrac{\partial^2f}{\partial x_1^2}&\cdots&\dfrac{\partial^2f}{\partial x_1\partial x_n}\\
\vdots&\ddots&\vdots\\
\dfrac{\partial^2f}{\partial x_n\partial x_1}&\cdots&\dfrac{\partial^2f}{\partial x_n^2}
\end{bmatrix}\in\mathbb R^{n\times n}.
$$

Khi các đạo hàm riêng cấp hai **liên tục** trên một vùng lân cận, đạo hàm hỗn hợp có thể đổi thứ tự, vì vậy $H_f=H_f^\top$. Hessian giúp xấp xỉ hàm đến bậc hai:

$$
f(x+\Delta x)\approx f(x)+\nabla f(x)^\top\Delta x+
\frac12\Delta x^\top H_f(x)\Delta x.
$$

Trở lại $f(x,y)=x^2y+\sin y$:

$$
H_f(x,y)=\begin{bmatrix}2y&2x\\2x&-\sin y\end{bmatrix}.
$$

Tại $(1,2)$:

$$
H_f(1,2)=\begin{bmatrix}4&2\\2&-\sin 2\end{bmatrix}
\approx\begin{bmatrix}4&2\\2&-0.9093\end{bmatrix}.
$$

Hessian này có định thức $4(-\sin2)-4<0$, nên có một trị riêng dương và một trị riêng âm: độ cong thay đổi dấu theo các hướng khác nhau. Vì gradient tại $(1,2)$ khác $0$, đây **không** phải điểm dừng; Hessian chỉ mô tả độ cong cục bộ.

### Hessian và phân loại điểm dừng

Ở một điểm có $\nabla f(x^*)=0$ và Hessian đối xứng:

| Tính chất Hessian tại $x^*$ | Kết luận địa phương khi là ma trận xác định |
| --- | --- |
| Mọi trị riêng **dương** (xác định dương) | $x^*$ là cực tiểu địa phương nghiêm ngặt. |
| Mọi trị riêng **âm** (xác định âm) | $x^*$ là cực đại địa phương nghiêm ngặt. |
| Có cả trị riêng dương và âm (không xác định) | $x^*$ là điểm yên ngựa. |
| Có trị riêng bằng $0$, các trị riêng còn lại cùng dấu hoặc cũng bằng $0$ | Phép thử bậc hai có thể chưa đủ kết luận. |

Ví dụ $f(x,y)=x^2+y^2$ có $H=2I$ và cực tiểu tại $(0,0)$; $g(x,y)=x^2-y^2$ có $H=\mathrm{diag}(2,-2)$ và điểm yên ngựa tại $(0,0)$. Cần tránh kết luận “gradient bằng $0$ tức là đã học được cực tiểu”.

### Tối ưu bậc hai có giúp được gì?

Gradient descent dùng hướng $-\nabla L$. Trong khi đó, bước **Newton** lý tưởng giải hệ:

$$
H_L(\theta)\,\Delta\theta=-\nabla_\theta L(\theta),
\qquad\theta_{\mathrm{mới}}=\theta+\Delta\theta.
$$

Hessian xét đến độ cong để điều chỉnh độ lớn và hướng bước đi. Tuy nhiên, với mạng có hàng triệu tham số, Hessian đầy đủ có kích thước hàng triệu nhân hàng triệu phần tử; việc lưu hoặc giải hệ rất tốn kém. Hessian còn có thể suy biến hoặc không xác định, khiến bước Newton chưa chắc giảm loss. Vì vậy, huấn luyện Deep Learning thường ưu tiên các bộ tối ưu bậc một như SGD/Adam, hoặc dùng xấp xỉ bậc hai và **tích Hessian–vector** khi cần phân tích độ cong.

Đối với loss hồi quy tuyến tính một mẫu ở mục 3, đặt $q=[x_1,x_2,1]^\top$, $\theta=[w_1,w_2,b]^\top$:

$$
L(\theta)=\frac12(q^\top\theta-y)^2,\quad
\nabla_\theta L=(q^\top\theta-y)q,\quad
H_L=qq^\top.
$$

Vì $v^\top H_L v=(q^\top v)^2\ge0$, Hessian **bán xác định dương**. Với một mẫu và ba tham số, ma trận này có hạng $1$ vì $q\ne0$, nên không khả nghịch: đây là ví dụ cụ thể cho việc không thể luôn áp dụng trực tiếp $H^{-1}$.

## 6. Backpropagation: áp dụng quy tắc dây chuyền cho mạng nhiều lớp

Xét mạng hai lớp (không tính lớp đầu vào):

$$
z_1=W_1x+b_1,\quad h=\phi(z_1),\quad
s=W_2h+b_2,\quad L=\ell(s,t),
$$

với $x\in\mathbb R^n$, $W_1\in\mathbb R^{k\times n}$, $b_1,z_1,h\in\mathbb R^k$, $W_2\in\mathbb R^{c\times k}$, $b_2,s\in\mathbb R^c$ và $L$ là số vô hướng. Hàm $\phi$ tác động lên từng phần tử.

```mermaid
flowchart LR
    X[Đầu vào x] --> A[Phép affine W1 x + b1]
    A --> H[Kích hoạt phi]
    H --> B[Phép affine W2 h + b2]
    B --> L[Loss L]
```

Đặt $\delta_2=\nabla_sL\in\mathbb R^c$. Lan truyền ngược theo thứ tự từ phải sang trái:

$$
\begin{aligned}
\nabla_{W_2}L&=\delta_2h^\top &&(c\times k),\\
\nabla_{b_2}L&=\delta_2 &&(c\times1),\\
\delta_1&=(W_2^\top\delta_2)\odot\phi'(z_1) &&(k\times1),\\
\nabla_{W_1}L&=\delta_1x^\top &&(k\times n),\\
\nabla_{b_1}L&=\delta_1 &&(k\times1).
\end{aligned}
$$

Trong đó $\odot$ là nhân từng phần tử. Ví dụ khi dùng **softmax kèm cross-entropy cho một nhãn one-hot** $t$ và loss không thêm hệ số chuẩn hóa, ta có $\delta_2=\operatorname{softmax}(s)-t$. Công thức này là kết quả kết hợp đạo hàm softmax với cross-entropy; không cần xây Jacobian softmax đầy đủ chỉ để tính gradient của loss.

Điều cần nhớ: mỗi lớp sử dụng **gradient từ phía đầu ra**, tính gradient theo tham số của chính lớp đó, rồi chuyển gradient về đầu vào của lớp. Mạng CNN trên ảnh, Transformer trên văn bản, mô hình chuỗi thời gian và GNN trên đồ thị đều sử dụng ý tưởng này, dù các phép toán bên trong lớp khác nhau.

## 7. Kiểm tra bằng PyTorch và automatic differentiation

PyTorch có thể tự tạo đồ thị các phép tính và áp dụng quy tắc dây chuyền để lấy gradient. Đoạn mã sau kiểm tra chính xác ví dụ ở mục 3:

```python
import torch

x = torch.tensor([2.0, -1.0])
y = torch.tensor(1.0)
w = torch.tensor([0.5, 1.0], requires_grad=True)
b = torch.tensor(0.0, requires_grad=True)

y_hat = (w * x).sum() + b
loss = 0.5 * (y_hat - y).square()
loss.backward()

print('prediction:', y_hat.item())      # 0.0
print('loss:', loss.item())            # 0.5
print('grad w:', w.grad.tolist())      # [-2.0, 1.0]
print('grad b:', b.grad.item())        # -1.0

with torch.no_grad():
    w -= 0.1 * w.grad
    b -= 0.1 * b.grad

new_y_hat = (w * x).sum() + b
new_loss = 0.5 * (new_y_hat - y).square()
print('new loss:', new_loss.item())    # xấp xỉ 0.08
```

`requires_grad=True` cho biết tensor là biến cần theo dõi gradient; `loss.backward()` lan truyền đạo hàm từ loss về các tensor lá. PyTorch **cộng dồn gradient** vào `.grad` qua các lần gọi `backward()`, vì vậy trong vòng lặp huấn luyện phải xóa gradient cũ bằng `optimizer.zero_grad()` (hoặc thao tác tương đương) trước khi tính gradient mới. Khối `torch.no_grad()` ngăn phép cập nhật tham số bị ghi vào đồ thị đạo hàm.

Để lấy đạo hàm cấp hai, ta có thể yêu cầu PyTorch giữ đồ thị của lần lấy gradient đầu tiên:

```python
import torch

x = torch.tensor([1.0, 2.0], requires_grad=True)
f = x[0] ** 2 * x[1] + torch.sin(x[1])

grad = torch.autograd.grad(f, x, create_graph=True)[0]
hessian = torch.stack([
    torch.autograd.grad(grad[i], x, retain_graph=True)[0]
    for i in range(x.numel())
])

print(grad)      # [4, 1 + cos(2)]
print(hessian)   # [[4, 2], [2, -sin(2)]]
```

Đoạn mã Hessian chỉ minh họa với **hai biến**; tính toàn bộ Hessian theo từng hàng không phù hợp để chạy trực tiếp trên một mạng rất lớn. Khi cần tối ưu, thư viện thường hỗ trợ các phép nhân Jacobian–vector, vector–Jacobian hoặc Hessian–vector mà không tạo toàn bộ ma trận.

### Phân biệt ba cách tính đạo hàm

| Phương pháp | Cách làm | Vai trò trong thực tế |
| --- | --- | --- |
| Đạo hàm ký hiệu (*symbolic differentiation*) | Biến đổi biểu thức để ra công thức mới | Giải thích và chứng minh công thức; có thể làm biểu thức phình to |
| Sai phân hữu hạn (*finite differences*) | Ước lượng từ giá trị hàm tại các điểm gần nhau | Kiểm tra độc lập gradient, có sai số xấp xỉ và làm tròn |
| Đạo hàm tự động (*automatic differentiation*) | Áp dụng quy tắc đạo hàm lên từng phép tính trong chương trình | Phương pháp phổ biến để huấn luyện mạng nơ-ron, không phải sai phân hữu hạn |

Để kiểm tra đạo hàm theo tọa độ $\theta_i$, dùng **sai phân trung tâm**:

$$
\frac{\partial L}{\partial\theta_i}\approx
\frac{L(\theta+h e_i)-L(\theta-h e_i)}{2h},
$$

với $e_i$ là vector đơn vị theo trục $i$ và $h>0$ đủ nhỏ. Công thức có sai số cắt cụt bậc $O(h^2)$ nếu hàm đủ trơn. Trong số học dấu phẩy động, chọn $h$ quá nhỏ lại làm sai số làm tròn tăng; có thể bắt đầu bằng $h\approx10^{-4}$ khi kiểm tra trên số thực độ chính xác kép và điều chỉnh tùy thang đo. Không nên kỳ vọng sai phân hữu hạn ổn định ở đúng điểm không khả vi.

## 8. Những điểm dễ nhầm trong Deep Learning

1. **Gradient không phải Jacobian tổng quát.** Gradient dành cho một đầu ra vô hướng; Jacobian dành cho vector đầu ra. Với $F:\mathbb R^n\to\mathbb R$, Jacobian là ma trận hàng $1\times n$ và bằng $(\nabla F)^\top$ theo quy ước bài này.
2. **Kích thước và dấu chuyển vị quyết định công thức.** Nếu $z=F(x)$ và $L=L(z)$, gradient lan về $x$ là $J_F^\top\nabla_zL$; khi cài đặt cần biết mỗi thư viện biểu diễn tensor và trục theo cách nào.
3. **ReLU không khả vi tại $0$.** Với $\operatorname{ReLU}(x)=\max(0,x)$, đạo hàm là $0$ khi $x<0$ và $1$ khi $x>0$; tại $0$ đạo hàm cổ điển không tồn tại. Công cụ tự động lấy đạo hàm dùng một lựa chọn quy ước tại đó (PyTorch thường chọn $0$).
4. **Đạo hàm lớp có thể nhân liên tiếp thành quá nhỏ hoặc quá lớn.** Đây là một trong các nguyên nhân của *vanishing/exploding gradients* khi mạng rất sâu hoặc xử lý chuỗi dài. Khởi tạo trọng số, chuẩn hóa, kiến trúc residual và gradient clipping được dùng tùy bài toán để cải thiện quá trình tối ưu.
5. **Hessian không luôn xác định dương.** Loss của mạng nơ-ron nói chung phi lồi; ngay cả Hessian có thể chứa hướng cong âm hoặc gần suy biến. Gradient bằng $0$ chưa đủ khẳng định nghiệm tốt.
6. **Gradient phụ thuộc loss và cách giảm chiều.** Sử dụng `mean` hay `sum` trên batch, cộng regularization, hoặc thay cách chuẩn hóa loss sẽ làm gradient thay đổi; phải đối chiếu đúng biểu thức loss khi kiểm tra tính toán.
7. **Độ chính xác số có giới hạn.** Gradient gần $0$, hàm không trơn và phép tính ở FP16/BF16 có thể làm kiểm tra sai phân khác kết quả autograd. Cần cân nhắc độ lớn sai số tuyệt đối lẫn tương đối.

## 9. Tự luyện và đối chiếu

**Bài A — Đạo hàm riêng và gradient.** Cho $f(x,y)=3x^2+2xy+y^2$. Tìm $\nabla f$ và tính tại $(x,y)=(1,-2)$.

**Bài B — Jacobian và quy tắc dây chuyền.** Cho $F(x,y)=(x+y,xy)$ và $L(u,v)=u^2+v$. Tính $J_F$, rồi dùng $J_F^\top\nabla L$ để tìm $\nabla_{(x,y)}(L\circ F)$ tại $(1,2)$.

**Bài C — Hessian và điểm dừng.** Cho $f(x,y)=x^2-4xy+5y^2$. Tìm điểm dừng, Hessian và phân loại điểm dừng đó.

**Bài D — Ứng dụng huấn luyện.** Với mô hình $\hat y=wx+b$, loss $L=\tfrac12(\hat y-y)^2$, $x=3$, $y=2$, $w=0$, $b=0$, hãy tính gradient theo $(w,b)$ và cập nhật một bước với $\eta=0.05$.

<details>
<summary>Đáp án để tự đối chiếu</summary>

- **A:** $\nabla f=[6x+2y,\,2x+2y]^\top$; tại $(1,-2)$ bằng $[2,-2]^\top$.
- **B:** $J_F=\begin{bmatrix}1&1\\y&x\end{bmatrix}$, $\nabla_{(u,v)}L=[2u,1]^\top$. Tại $(1,2)$, $u=3$, nên $\nabla(L\circ F)=\begin{bmatrix}1&2\\1&1\end{bmatrix}[6,1]^\top=[8,7]^\top$.
- **C:** $\nabla f=[2x-4y,-4x+10y]^\top=0$ chỉ tại $(0,0)$; $H=\begin{bmatrix}2&-4\\-4&10\end{bmatrix}$ có định thức $20-16=4>0$ và phần tử đầu $2>0$, nên xác định dương; $(0,0)$ là cực tiểu nghiêm ngặt.
- **D:** $\hat y=0$, sai số $e=-2$, $\nabla_{(w,b)}L=[-6,-2]^\top$; sau cập nhật $w=0.3$, $b=0.1$.

</details>

## 10. Ghi nhớ khi đi vào các mô hình thực tế

Trong quá trình huấn luyện mạng nơ-ron, **loss là một hàm vô hướng của nhiều tham số**, nên mục tiêu chính là tính gradient của loss theo các tham số. Các lớp ở giữa thường biến vector hoặc tensor thành vector/tensor khác; Jacobian diễn tả đạo hàm của các biến đổi đó, còn lan truyền ngược dùng các tích Jacobian với vector để tính gradient hiệu quả. Hessian và các tích Hessian–vector giúp phân tích độ cong, điều kiện tối ưu và độ nhạy, nhưng đắt hơn đạo hàm cấp một.

Khi so sánh các kiến trúc học biểu diễn hoặc bộ tối ưu cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, hãy luôn kiểm tra **biểu thức loss, chiều tensor, quy tắc dây chuyền, độ lớn gradient và cách loss thay đổi sau cập nhật**. Đây là cầu nối từ công thức toán đến kết quả thực nghiệm.
