# Phân biệt forward-mode và reverse-mode autodiff

Một mạng nơ-ron là một chương trình gồm nhiều phép toán tensor nối tiếp hoặc phân nhánh. Khi huấn luyện, ta cần tính đạo hàm của loss theo hàng triệu tham số; khi phân tích độ nhạy, ta có thể cần biết đầu ra thay đổi ra sao theo một hướng biến thiên của đầu vào. **Automatic differentiation (autodiff, đạo hàm tự động)** cung cấp các phép tính đạo hàm này bằng cách áp dụng quy tắc đạo hàm cho từng phép toán trong chương trình.

Có hai cách tổ chức phép tính chính: **forward-mode autodiff** truyền đạo hàm xuôi cùng chiều với giá trị; **reverse-mode autodiff** truyền đạo hàm ngược từ đầu ra về đầu vào. Cả hai đều dựa trên quy tắc dây chuyền. Điểm khác nhau quyết định hiệu quả là ta đang cần đạo hàm theo bao nhiêu chiều đầu vào và bao nhiêu chiều đầu ra.

Bài học thuộc chương **Tensor và autograd** của mô-đun **AI_DEEP_LEARNING**. Những kỹ thuật này là nền tảng cho việc thiết kế, huấn luyện và đánh giá mạng nơ-ron trên ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; chúng cũng giúp phân tích độ nhạy của biểu diễn và phương pháp tối ưu.

## 1. Mục tiêu học tập và ký hiệu

Sau bài này, người học có thể:

1. Giải thích forward-mode và reverse-mode qua phép nhân Jacobian-vector và vector-Jacobian.
2. Tính JVP và VJP cho một hàm vector bằng tay, đồng thời kiểm tra kích thước và quy tắc dây chuyền.
3. Chọn chế độ phù hợp dựa trên số chiều đầu vào, đầu ra và đại lượng đạo hàm cần lấy.
4. Dùng `torch.func.jvp`, `torch.func.vjp`, `jacfwd` và `jacrev` để kiểm chứng một ví dụ.
5. Giải thích vì sao huấn luyện với loss vô hướng thường phù hợp với reverse-mode, cũng như các chi phí bộ nhớ và giới hạn thực tế.

Xét hàm khả vi:

$$
F:\mathbb R^n\to\mathbb R^m,\qquad y=F(x).
$$

Ta dùng vector cột và quy ước Jacobian có một hàng cho mỗi đầu ra, một cột cho mỗi đầu vào:

$$
J_F(x)=\frac{\partial F}{\partial x}
=\begin{bmatrix}
\partial F_1/\partial x_1&\cdots&\partial F_1/\partial x_n\\
\vdots&\ddots&\vdots\\
\partial F_m/\partial x_1&\cdots&\partial F_m/\partial x_n
\end{bmatrix}\in\mathbb R^{m\times n}.
$$

Ta thường không cần dựng toàn bộ ma trận $J_F$. Hai phép nhân sau cho phép tính tác động của Jacobian lên vector:

| Phép tính | Ký hiệu | Đầu vào | Kết quả |
| --- | --- | --- | --- |
| Jacobian-vector product | $J_F(x)v$ (JVP) | $v\in\mathbb R^n$ | Vector $m\times1$ |
| Vector-Jacobian product | $J_F(x)^\top u$ (VJP) | $u\in\mathbb R^m$ | Vector $n\times1$ |

JVP trả lời: “Nếu đầu vào dịch chuyển theo hướng $v$, đầu ra thay đổi tức thời bao nhiêu?” VJP trả lời: “Nếu gán trọng số nhạy cảm $u$ cho các đầu ra, độ nhạy tổng hợp theo từng đầu vào là bao nhiêu?”

## 2. Forward-mode: truyền tiếp tuyến theo chiều xuôi

Forward-mode tính đồng thời giá trị trung gian và đạo hàm của giá trị đó theo một hướng đầu vào đã chọn. Cho hướng $v\in\mathbb R^n$, đặt:

$$
\dot x=v,\qquad \dot y=J_F(x)v.
$$

Ký hiệu dấu chấm phía trên biểu diễn **tangent** (vector tiếp tuyến), tức đạo hàm theo một tham số vô hướng $t$ của đường đi $x(t)=x+tv$ tại $t=0$. Khi chương trình tính từng phép toán, forward-mode truyền cả giá trị chính và tangent qua phép toán đó.

Ví dụ với một phép toán trung gian $z=g(a)$:

$$
\dot z=J_g(a)\dot a.
$$

Nếu $z=a+b$, thì $\dot z=\dot a+\dot b$. Nếu $z=a\odot b$, thì $\dot z=\dot a\odot b+a\odot\dot b$. Nếu $z=\sin(a)$ theo từng phần tử, thì $\dot z=\cos(a)\odot\dot a$. Ta không phải viết biểu thức đạo hàm toàn cục của cả chương trình trước; mỗi toán tử chỉ cần quy tắc đạo hàm cục bộ.

### Minh họa qua một đồ thị tính toán

```mermaid
flowchart LR
    X[Đầu vào x và tangent v] --> F[Phép toán đầu tiên]
    F --> G[Phép toán tiếp theo]
    G --> Y[Đầu ra y và tangent Jv]
    F -. tangent trung gian .-> G
```

Ở mỗi nút, giá trị đi xuôi như trong lần chạy thông thường; tangent cũng đi xuôi bằng cách nhân với đạo hàm cục bộ. Một lượt forward-mode với tangent $v$ thu được **một JVP**.

Nếu cần toàn bộ Jacobian, ta có thể chạy với các vector cơ sở $e_1,\ldots,e_n$:

$$
J_F(x)e_j=\text{cột thứ }j\text{ của }J_F(x).
$$

Do đó, cần $n$ hướng độc lập để dựng đủ $n$ cột. Forward-mode đặc biệt phù hợp khi số chiều đầu vào $n$ nhỏ, hoặc khi chỉ cần JVP theo một vài hướng cụ thể.

## 3. Reverse-mode: truyền cotangent ngược về đầu vào

Reverse-mode trước hết chạy chương trình xuôi để tính đầu ra và lưu (hoặc có cách tái tạo) các giá trị trung gian cần thiết. Sau đó, ta chọn một **cotangent** ở đầu ra $u\in\mathbb R^m$ và truyền độ nhạy ngược về đầu vào:

$$
\bar y=u,\qquad \bar x=J_F(x)^\top u.
$$

Ký hiệu gạch trên thường được gọi là *adjoint* hoặc cotangent. Với một phép toán trung gian $z=g(a)$, nếu đã biết $\bar z$, ta tính:

$$
\bar a=J_g(a)^\top\bar z.
$$

Nếu một giá trị được dùng ở nhiều nhánh, các đóng góp gradient từ các nhánh được **cộng lại** tại giá trị chung. Vì vậy reverse-mode có thể tính gradient của loss qua đồ thị tính toán có nhánh và phép dùng lại tensor.

### Vì sao reverse-mode hiệu quả với loss vô hướng?

Khi hàm đầu ra chỉ là một loss vô hướng $L:\mathbb R^n\to\mathbb R$, ta có $m=1$. Jacobian khi đó chỉ có một hàng và:

$$
\nabla_xL(x)=J_L(x)^\top\cdot1.
$$

Chỉ cần một cotangent đầu ra bằng $1$ để truyền ngược và nhận gradient theo **tất cả** $n$ đầu vào trong một lượt reverse-mode. Đây là lý do `loss.backward()` trong vòng lặp huấn luyện mạng nơ-ron thường dùng reverse-mode: mô hình có rất nhiều tham số, nhưng loss sau khi gộp batch là một số vô hướng.

Với hàm vector có $m$ đầu ra, mỗi cotangent $u$ cho một VJP. Nếu muốn dựng đầy đủ Jacobian bằng reverse-mode, có thể chọn lần lượt $u=e_i$:

$$
J_F(x)^\top e_i=\text{chuyển vị của hàng thứ }i\text{ trong }J_F(x).
$$

Như vậy, dựng đủ Jacobian theo cách này cần $m$ hướng cotangent độc lập. Nếu chỉ cần đạo hàm của một tổ hợp đầu ra $u^\top F(x)$, một VJP là đủ vì:

$$
\nabla_x\big(u^\top F(x)\big)=J_F(x)^\top u.
$$

## 4. Ví dụ tính tay: JVP và VJP của cùng một hàm

Xét hàm có hai đầu vào và ba đầu ra:

$$
F(x_1,x_2)=\begin{bmatrix}
x_1^2+x_2\\
x_1x_2\\
\sin x_1
\end{bmatrix}.
$$

Jacobian là:

$$
J_F(x)=\begin{bmatrix}
2x_1&1\\
x_2&x_1\\
\cos x_1&0
\end{bmatrix}.
$$

Tại $x=(2,3)^\top$:

$$
F(x)=\begin{bmatrix}7\\6\\\sin2\end{bmatrix},\qquad
J_F(x)=\begin{bmatrix}
4&1\\
3&2\\
\cos2&0
\end{bmatrix}.
$$

### Tính forward-mode với hướng đầu vào $v$

Chọn $v=(1,-1)^\top$. JVP là:

$$
J_F(x)v=
\begin{bmatrix}4&1\\3&2\\\cos2&0\end{bmatrix}
\begin{bmatrix}1\\-1\end{bmatrix}
=\begin{bmatrix}3\\1\\\cos2\end{bmatrix}
\approx\begin{bmatrix}3\\1\\-0.4161\end{bmatrix}.
$$

Ta cũng có thể tính trực tiếp theo từng thành phần. Với $x(t)=(2+t,3-t)$:

$$
\left.\frac{d}{dt}[(2+t)^2+(3-t)]\right|_{t=0}=3,
$$

$$
\left.\frac{d}{dt}[(2+t)(3-t)]\right|_{t=0}=1,
\qquad
\left.\frac{d}{dt}\sin(2+t)\right|_{t=0}=\cos2.
$$

Kết quả khớp với phép nhân Jacobian-vector.

### Tính reverse-mode với cotangent đầu ra $u$

Chọn $u=(1,2,-1)^\top$. VJP là:

$$
J_F(x)^\top u=
\begin{bmatrix}4&3&\cos2\\1&2&0\end{bmatrix}
\begin{bmatrix}1\\2\\-1\end{bmatrix}
=\begin{bmatrix}10-\cos2\\5\end{bmatrix}
\approx\begin{bmatrix}10.4161\\5\end{bmatrix}.
$$

Đây chính là gradient của hàm vô hướng $g(x)=u^\top F(x)$. Thật vậy:

$$
g(x)=x_1^2+x_2+2x_1x_2-\sin x_1,
$$

$$
\nabla g(x)=\begin{bmatrix}2x_1+2x_2-\cos x_1\\1+2x_1\end{bmatrix},
$$

và tại $(2,3)$ nhận được $[10-\cos2,5]^\top$.

Hai kết quả JVP và VJP liên hệ qua đẳng thức:

$$
u^\top(J_Fv)=(J_F^\top u)^\top v.
$$

Trong ví dụ này, cả hai vế bằng $5-\cos2\approx5.4161$. Đây là một phép kiểm tra hữu ích khi cài đặt hoặc đối chiếu kết quả đạo hàm.

## 5. Quy tắc dây chuyền trong hai chế độ

Giả sử chương trình gồm hai hàm:

$$
z=F(x),\qquad y=G(z).
$$

Jacobian của hàm hợp là $J_{G\circ F}(x)=J_G(F(x))J_F(x)$. Forward-mode áp dụng tích này từ trái sang phải trên đường tính toán:

$$
\dot z=J_F(x)v,\qquad
\dot y=J_G(z)\dot z.
$$

Reverse-mode truyền cotangent từ phải sang trái:

$$
\bar z=J_G(z)^\top\bar y,\qquad
\bar x=J_F(x)^\top\bar z.
$$

| Forward-mode — truyền tangent xuôi | Reverse-mode — truyền cotangent ngược |
| --- | --- |
| $x\xrightarrow{J_F}z\xrightarrow{J_G}y$ | $x\xrightarrow{J_F}z\xrightarrow{J_G}y$ |
| $v\mapsto J_Fv\mapsto J_GJ_Fv$ | $u\mapsto J_G^\top u\mapsto J_F^\top J_G^\top u$ |

Điều này cũng giải thích tên gọi *forward* và *reverse*: chúng chỉ **chiều truyền đạo hàm** qua đồ thị tính toán. Cả hai vẫn thực hiện cùng quy tắc dây chuyền; kết quả toán học không thay đổi khi hàm khả vi và phép tính được thực hiện chính xác.

## 6. So sánh chi phí và cách chọn chế độ

Mỗi JVP thường có chi phí cùng bậc với một số hằng lần chạy hàm; mỗi VJP cũng thường có chi phí cùng bậc với một số hằng lần chạy hàm, cộng thêm chi phí lưu hoặc tái tạo các giá trị trung gian. Để dựng đầy đủ Jacobian, số hướng cần thiết tạo ra khác biệt quan trọng:

| Nhu cầu | Forward-mode | Reverse-mode |
| --- | --- | --- |
| Một hướng đầu vào $v$ | Một lượt JVP | VJP không trực tiếp cho đúng yêu cầu này nếu chưa chọn cotangent đầu ra |
| Gradient của hàm vô hướng $\phi(x)=u^\top F(x)$ | Cần JVP theo từng hướng nếu muốn toàn bộ gradient | Một lượt VJP cho toàn bộ gradient theo đầu vào |
| Toàn bộ Jacobian $m\times n$ | Khoảng $n$ hướng để lấy các cột | Khoảng $m$ hướng để lấy các hàng |
| Hàm vô hướng, nhiều đầu vào ($m=1$, $n$ lớn) | Cần nhiều hướng nếu muốn toàn bộ gradient | Một lượt reverse-mode thường hiệu quả |
| Ít đầu vào, nhiều đầu ra ($n$ nhỏ, $m$ lớn) | Thường phù hợp để dựng Jacobian | Cần nhiều lượt nếu dựng toàn bộ Jacobian |

Quy tắc chọn nhanh:

- **Reverse-mode** thường là lựa chọn tốt để tính gradient của một loss vô hướng theo nhiều tham số. Đây là trường hợp phổ biến trong huấn luyện Deep Learning.
- **Forward-mode** thường thuận lợi khi số chiều đầu vào nhỏ hơn nhiều so với số chiều đầu ra, hoặc khi chỉ cần độ nhạy theo một vài hướng đầu vào.
- Nếu cần một tích $Jv$ hoặc $J^\top u$, hãy tính trực tiếp JVP hoặc VJP thay vì tạo ma trận Jacobian rồi nhân. Cách làm này tiết kiệm bộ nhớ khi Jacobian lớn hoặc thưa.
- Nếu $m$ và $n$ cùng lớn, không có lựa chọn luôn tốt nhất. Cần xét số hướng thực sự cần, cấu trúc thưa, kích thước batch, chi phí lưu activation, khả năng vector hóa và hỗ trợ của framework.

Các nhận định về số lượt là quy tắc về quy mô tính toán, không phải thời gian chạy tuyệt đối. Kernel của thiết bị, phép toán cụ thể, cách framework ghép nhiều hướng và việc lưu hoặc tính lại activation đều ảnh hưởng đến hiệu năng thực tế.

## 7. Áp dụng trong mạng nơ-ron

Xét mạng có tham số $\theta$ và loss:

$$
x\xrightarrow{\text{các lớp}}\hat y\xrightarrow{\ell(\hat y,y)}L(\theta).
$$

Trong huấn luyện, ta thường gom loss của các phần tử trong batch thành một số vô hướng, chẳng hạn:

$$
L(\theta)=\frac1B\sum_{i=1}^{B}\ell(f_\theta(x_i),y_i).
$$

Đầu vào của hàm loss theo nghĩa đạo hàm là vector tham số $\theta$ có thể rất dài, còn đầu ra là một số ($n$ lớn, $m=1$). Reverse-mode khởi tạo cotangent của loss bằng $1$, đi ngược qua các phép toán, rồi cộng các đóng góp để tính gradient theo mọi tham số. Đó là ý tưởng toán học của *backpropagation*.

Forward-mode hữu ích trong những câu hỏi khác. Ví dụ, nếu chỉ muốn biết dự đoán thay đổi thế nào khi một tín hiệu đầu vào dịch theo hướng $v$, JVP cho đạo hàm hướng đó. Nếu mô hình có ít biến điều khiển nhưng trả về một vector đầu ra lớn, forward-mode có thể dựng các cột Jacobian với ít lượt hơn reverse-mode. Các phép JVP cũng xuất hiện trong phân tích độ nhạy, mô hình phương trình vi phân và một số thuật toán tối ưu hoặc tính toán ma trận mà không tạo ma trận tường minh.

### Chi phí bộ nhớ của reverse-mode

Reverse-mode cần thông tin từ lượt chạy xuôi để tính đạo hàm cục bộ khi đi ngược. Với mạng sâu, nhiều activation trung gian có thể phải được giữ lại cho đến khi backward sử dụng. Vì vậy, bộ nhớ huấn luyện không chỉ phụ thuộc số tham số mà còn phụ thuộc kích thước batch, kích thước activation và độ sâu mạng.

Một số kỹ thuật thường gặp:

- **Activation checkpointing:** chỉ lưu một số điểm trung gian, khi backward cần thì chạy lại một phần forward để tái tạo activation. Cách này giảm bộ nhớ nhưng tăng phép tính.
- **Tích Jacobian không tạo ma trận:** dùng JVP hoặc VJP trực tiếp để tránh cấp phát một ma trận lớn.
- **Gradient accumulation:** chia batch lớn thành các micro-batch và cộng dồn gradient, chú ý chuẩn hóa loss đúng để kết quả tương đương batch mong muốn.

Forward-mode thường không cần giữ toàn bộ đồ thị theo cách reverse-mode cần cho backward, nhưng nó phải mang tangent qua các phép toán và có chi phí riêng. Không nên kết luận forward-mode luôn dùng ít bộ nhớ hơn trong mọi mô hình; cần đo theo chương trình và framework cụ thể.

## 8. Thực hành với PyTorch

Ví dụ sau tính cùng một hàm ở mục 4 bằng hai chế độ. `torch.func.jvp` nhận hàm, giá trị đầu vào và tangent; `torch.func.vjp` nhận hàm và giá trị đầu vào, rồi trả về một hàm có thể áp dụng cotangent để lấy VJP.

```python
import torch
from torch.func import jvp, vjp, jacfwd, jacrev

def f(x):
    x1, x2 = x.unbind()
    return torch.stack((
        x1.square() + x2,
        x1 * x2,
        torch.sin(x1),
    ))

x = torch.tensor([2.0, 3.0], dtype=torch.float64)
v = torch.tensor([1.0, -1.0], dtype=torch.float64)
u = torch.tensor([1.0, 2.0, -1.0], dtype=torch.float64)

# Forward-mode: J(x) @ v
y, jvp_value = jvp(f, (x,), (v,))

# Reverse-mode: J(x).T @ u
y_again, vjp_fn = vjp(f, x)
vjp_value = vjp_fn(u)[0]

print("F(x):", y)
print("JVP:", jvp_value)
print("VJP:", vjp_value)

# Hai cách dựng Jacobian đầy đủ, phù hợp để kiểm tra ví dụ nhỏ
J_forward = jacfwd(f)(x)
J_reverse = jacrev(f)(x)
print("Jacobian via jacfwd:\n", J_forward)
print("Jacobian via jacrev:\n", J_reverse)
```

Kết quả gần đúng (sai khác nhỏ do biểu diễn số thực):

```text
F(x): tensor([7.0000, 6.0000, 0.9093], dtype=torch.float64)
JVP:  tensor([ 3.0000,  1.0000, -0.4161], dtype=torch.float64)
VJP:  tensor([10.4161,  5.0000], dtype=torch.float64)
Jacobian:
tensor([[ 4.0000,  1.0000],
        [ 3.0000,  2.0000],
        [-0.4161,  0.0000]], dtype=torch.float64)
```

`jacfwd` dựng Jacobian bằng forward-mode; `jacrev` dựng Jacobian bằng reverse-mode. Trong ví dụ nhỏ, hai kết quả phải trùng nhau trong sai số số học. Với mô hình lớn, hãy ưu tiên phép tích cần thiết thay vì dựng cả Jacobian chỉ để lấy một JVP hoặc VJP.

### Liên hệ với `backward()` trong vòng lặp huấn luyện

Ví dụ tối giản dưới đây minh họa reverse-mode cho loss vô hướng:

```python
import torch

model = torch.nn.Linear(4, 1)
optimizer = torch.optim.SGD(model.parameters(), lr=0.01)
x = torch.randn(8, 4)
target = torch.randn(8, 1)

optimizer.zero_grad()
prediction = model(x)
loss = torch.nn.functional.mse_loss(prediction, target)
loss.backward()       # reverse-mode: gradient của loss theo mọi tham số
optimizer.step()
```

`loss.backward()` tính gradient theo các tensor lá có `requires_grad=True` và tích lũy vào `.grad`. Vì gradient được cộng dồn qua các lần gọi backward, vòng lặp thường xóa gradient cũ bằng `optimizer.zero_grad()` trước lần tính mới. Với loss vô hướng, không cần truyền thêm cotangent; framework mặc định dùng seed bằng $1$. Với đầu ra không vô hướng, cần chỉ rõ vector cotangent hoặc chọn một cách giảm đầu ra thành scalar trước khi gọi backward.

Lưu ý: API và mức hỗ trợ forward-mode có thể khác theo phiên bản PyTorch và toán tử. Nếu một toán tử chưa hỗ trợ forward-mode, phép JVP có thể báo lỗi; khi đó hãy kiểm tra tài liệu phiên bản đang dùng và cân nhắc cách triển khai tương đương. Autodiff cũng chỉ vi phân theo các phép toán mà framework theo dõi được; chuyển tensor sang NumPy hoặc dùng thao tác ngoài đồ thị có thể làm đứt đường gradient.

## 9. Autodiff khác gì đạo hàm ký hiệu và sai phân hữu hạn?

| Phương pháp | Cơ chế | Đặc điểm |
| --- | --- | --- |
| Đạo hàm ký hiệu (*symbolic differentiation*) | Biến đổi biểu thức toán học để tạo công thức đạo hàm | Có thể cho biểu thức tường minh; biểu thức trung gian có thể phình lớn. |
| Sai phân hữu hạn (*finite differences*) | Ước lượng từ giá trị hàm tại các điểm lân cận | Có sai số cắt cụt và sai số làm tròn; hữu ích để kiểm tra độc lập. |
| Đạo hàm tự động (*automatic differentiation*) | Áp dụng quy tắc đạo hàm cục bộ trong đồ thị tính toán | Tính đạo hàm của chương trình đến độ chính xác số học; có thể chọn forward hoặc reverse. |

Autodiff **không phải** là lấy hiệu hai lần chạy hàm với một bước rất nhỏ. Nó cũng không cần biến đổi toàn bộ chương trình thành một biểu thức đạo hàm khổng lồ. Nó ghi nhận các phép toán và kết hợp đạo hàm cục bộ theo quy tắc dây chuyền. Kết quả vẫn chịu sai số dấu phẩy động và các quy ước của framework tại điểm không khả vi.

Ví dụ ReLU $\operatorname{ReLU}(x)=\max(0,x)$ không có đạo hàm cổ điển tại $x=0$. Framework phải chọn một quy tắc đạo hàm tại điểm gãy để thực hiện autodiff; với PyTorch, đạo hàm ReLU tại $0$ được chọn là $0$. Điều này không có nghĩa hàm đã trở nên khả vi tại điểm đó, mà là quy ước tính toán của toán tử.

## 10. Đạo hàm cấp cao và các phép tích không tạo ma trận

Forward-mode và reverse-mode có thể kết hợp để tính đạo hàm cấp cao. Ví dụ, với loss $L(\theta)$, Hessian là:

$$
H_L(\theta)=\nabla_\theta^2L(\theta).
$$

Nếu số tham số rất lớn, lưu toàn bộ Hessian có thể quá tốn kém. Nhiều thuật toán chỉ cần **Hessian-vector product**:

$$
H_L(\theta)v.
$$

Ta có thể xem gradient $\nabla L(\theta)$ là một hàm vector rồi áp dụng forward-mode để lấy JVP của gradient theo hướng $v$. Cách kết hợp này thường được gọi là *forward-over-reverse*: reverse-mode tạo gradient, forward-mode lấy đạo hàm hướng của gradient. Các tổ hợp chế độ khác cũng có thể dùng tùy đại lượng cần tính và hỗ trợ của framework.

Nguyên tắc tổng quát là xác định kết quả cần dùng trước: một gradient, một hướng nhạy cảm, một tích Jacobian-vector, một tích vector-Jacobian hay một tích Hessian-vector. Chỉ dựng toàn bộ ma trận đạo hàm khi thật sự cần mọi phần tử và có đủ tài nguyên.

## 11. Lỗi thường gặp khi đọc hoặc cài đặt autodiff

1. **Nhầm JVP với VJP.** JVP nhận vector cùng chiều đầu vào và trả vector cùng chiều đầu ra; VJP nhận cotangent cùng chiều đầu ra và trả vector cùng chiều đầu vào.
2. **Cho rằng forward-mode luôn chạy nhanh hơn vì truyền xuôi.** Tốc độ phụ thuộc $n$, $m$, số hướng cần tính, toán tử và framework. Với một loss vô hướng có rất nhiều tham số, reverse-mode thường có lợi thế rõ rệt.
3. **Cho rằng một lần reverse-mode luôn tạo toàn bộ Jacobian.** Một lượt chỉ tạo VJP ứng với cotangent đã chọn. Với đầu ra vector, muốn có mọi hàng Jacobian thì phải lấy đủ các hướng cotangent hoặc dùng phép biến đổi Jacobian phù hợp.
4. **Tạo Jacobian đặc khi chỉ cần một phép nhân.** Dùng JVP/VJP trực tiếp để tránh bộ nhớ $O(mn)$ của ma trận đầy đủ.
5. **Quên cộng gradient ở nhánh dùng chung.** Nếu một tensor tham gia nhiều nhánh tính toán, reverse-mode cộng đóng góp từ các nhánh khi truyền về tensor đó.
6. **Nhầm autodiff với sai phân hữu hạn.** Autodiff áp dụng quy tắc đạo hàm của từng toán tử; sai phân hữu hạn ước lượng từ các giá trị hàm lân cận.
7. **Làm đứt đồ thị tính toán.** Các thao tác chuyển sang NumPy, lấy giá trị Python bằng `.item()` ở giữa biểu thức hoặc tạo tensor mới không nối với đồ thị có thể khiến gradient không truyền qua phần đó.
8. **Bỏ qua cách giảm loss.** `sum` và `mean` trên batch tạo gradient có độ lớn khác nhau; cần thống nhất quy ước khi so sánh thí nghiệm.

## 12. Bài tập tự luyện và đáp án đối chiếu

**Bài A — JVP.** Cho $F(x_1,x_2)=(x_1x_2,\ x_1+x_2^2)^\top$. Tính $J_F(x)$ và $J_F(x)v$ tại $x=(2,1)^\top$, $v=(1,-2)^\top$.

**Bài B — VJP.** Dùng cùng hàm $F$ và điểm $x=(2,1)^\top$. Tính $J_F(x)^\top u$ với $u=(3,-1)^\top$. Viết hàm vô hướng $g(x)=u^\top F(x)$ và kiểm tra gradient trực tiếp.

**Bài C — Chọn chế độ.** Một mô hình có 5 đầu vào và 2.000 đầu ra. Bạn cần dựng toàn bộ Jacobian. Chế độ nào thường cần ít hướng hơn? Nếu thay vào đó mô hình có 2.000 tham số đầu vào và chỉ trả về một loss vô hướng, nên ưu tiên chế độ nào để lấy gradient?

**Bài D — Diễn giải huấn luyện.** Vì sao một lần gọi `loss.backward()` có thể tính gradient của loss theo tất cả trọng số của mạng, dù mạng có rất nhiều tham số?

<details>
<summary>Đáp án để tự đối chiếu</summary>

- **A:** $J_F=\begin{bmatrix}x_2&x_1\\1&2x_2\end{bmatrix}$. Tại $(2,1)$, $J_F=\begin{bmatrix}1&2\\1&2\end{bmatrix}$, do đó $J_Fv=[-3,-3]^\top$.
- **B:** $J_F^\top u=\begin{bmatrix}1&1\\2&2\end{bmatrix}[3,-1]^\top=[2,4]^\top$. Hàm $g(x)=3x_1x_2-x_1-x_2^2$ có gradient $[3x_2-1,\,3x_1-2x_2]^\top=[2,4]^\top$ tại $(2,1)$, trùng với VJP.
- **C:** Forward-mode thường thuận lợi để dựng Jacobian vì chỉ cần 5 hướng đầu vào; reverse-mode cần 2.000 hướng cotangent đầu ra nếu dựng toàn bộ theo từng hàng. Với loss vô hướng trên 2.000 tham số, reverse-mode thường phù hợp vì chỉ cần một cotangent đầu ra bằng $1$.
- **D:** Loss là vô hướng nên reverse-mode khởi tạo cotangent bằng $1$ tại loss và truyền ngược qua đồ thị. Mỗi phép toán dùng đạo hàm cục bộ để đóng góp gradient cho đầu vào và tham số; các đóng góp ở nhánh chung được cộng lại. Vì thế một lượt reverse-mode thu được gradient theo mọi tham số.

</details>

## 13. Ghi nhớ khi làm thực nghiệm

Forward-mode và reverse-mode là hai cách tổ chức cùng một phép vi phân. Forward-mode truyền tangent để tính $Jv$; reverse-mode truyền cotangent để tính $J^\top u$. Khi chọn cách tính, hãy nhìn vào kích thước đầu vào và đầu ra, số hướng đạo hàm cần lấy, lượng activation phải giữ, và việc có cần toàn bộ Jacobian hay chỉ một tích với vector.

Trong huấn luyện mô hình ảnh, âm thanh, văn bản, chuỗi thời gian hoặc đồ thị, loss thường là một số vô hướng phụ thuộc rất nhiều tham số, nên reverse-mode là lựa chọn mặc định hiệu quả cho backpropagation. Trong các bài toán phân tích độ nhạy theo ít biến đầu vào hoặc khi cần JVP, forward-mode có thể phù hợp hơn. Để kết luận bằng thực nghiệm, hãy đo thời gian và bộ nhớ trên đúng kiến trúc, batch, thiết bị và phép toán mà mô hình đang sử dụng.
