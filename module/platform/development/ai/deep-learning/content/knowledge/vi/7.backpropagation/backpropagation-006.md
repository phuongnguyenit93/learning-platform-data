# Kiểm tra gradient giải tích bằng numerical gradient checking

Trong huấn luyện học sâu, thuật toán **lan truyền ngược** (*backpropagation*) dùng quy tắc dây chuyền để tính đạo hàm của hàm mất mát theo hàng triệu tham số mạng nơ-ron. Một lỗi rất nhỏ trong đạo hàm của tầng tự viết, phép chuẩn hóa hoặc hàm mất mát có thể khiến mô hình không hội tụ, hội tụ chậm hoặc học sai mục tiêu. **Numerical gradient checking** kiểm tra đạo hàm bằng cách so sánh gradient giải tích hoặc tự động vi phân (*automatic differentiation*) với độ thay đổi của loss khi nhiễu nhẹ từng biến.

Bài thuộc chương **Lan truyền ngược** của module **AI_DEEP_LEARNING**, hướng tới việc thiết kế, huấn luyện và đánh giá mạng nơ-ron trên ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị. Kiểm tra gradient đặc biệt hữu ích trước khi so sánh kiến trúc, cách học biểu diễn hoặc thuật toán tối ưu, vì kết quả thực nghiệm chỉ có ý nghĩa khi đường đạo hàm được cài đặt đúng.

Sau bài này, người học có thể:

- Phân biệt **gradient giải tích**, gradient do autograd trả về và gradient ước lượng bằng sai phân hữu hạn.
- Tính sai phân tiến, sai phân trung tâm và giải thích ảnh hưởng của bước nhiễu `h`.
- Kiểm tra gradient của hàm vô hướng và một mạng MLP nhỏ trong PyTorch.
- Sử dụng `torch.autograd.gradcheck`, `gradgradcheck` cho hàm tự định nghĩa.
- Nhận diện lỗi do ngẫu nhiên, làm tròn số, điểm không khả vi, thay đổi trạng thái và thao tác làm đứt đồ thị.
- Thiết kế báo cáo kiểm tra có đơn vị, sai số, ngưỡng và kết luận phù hợp.

## 1. Gradient nào cần được kiểm tra?

Giả sử mô hình có tham số `\theta\in\mathbb{R}^{d}` và hàm mất mát vô hướng `L(\theta)`. Gradient theo tham số là:

$$
\nabla_{\theta}L(\theta)
=
\begin{bmatrix}
\frac{\partial L}{\partial\theta_1}\\
\frac{\partial L}{\partial\theta_2}\\
\vdots\\
\frac{\partial L}{\partial\theta_d}
\end{bmatrix}.
$$

Với một tầng tuyến tính `z=Wx+b`, phép truyền ngược sử dụng các đạo hàm cục bộ và quy tắc dây chuyền để tính `\partial L/\partial W`, `\partial L/\partial b` và `\partial L/\partial x`. Nếu có hàng chục tầng, gradient ở tầng đầu là kết quả ghép nhiều phép đạo hàm cục bộ. Sai ở một phép toán có thể lan đến toàn bộ các tầng trước nó.

Có ba nguồn kết quả nên phân biệt:

| Tên | Cách thu được | Vai trò |
|---|---|---|
| **Gradient giải tích** | Suy ra công thức toán học, ví dụ `\partial(x^3)/\partial x=3x^2` | Chuẩn lý thuyết nếu phép biến đổi đúng |
| **Gradient autograd** | `loss.backward()` hoặc `torch.autograd.grad()` | Đạo hàm được PyTorch tính theo đồ thị phép toán |
| **Numerical gradient** | Tính lại loss khi tăng/giảm nhẹ đầu vào hay tham số | Ước lượng độc lập để phát hiện sai lệch |

Trong mạng dùng toàn các phép toán PyTorch chuẩn, gradient tự động thường khớp với đạo hàm giải tích của các phép toán đó. Tuy nhiên, kiểm tra numerical vẫn hữu ích khi tự cài `torch.autograd.Function`, viết toán tử tùy biến, sử dụng phép biến đổi tensor phức tạp hoặc muốn phát hiện lỗi nối các thành phần.

**Numerical gradient checking là một phương pháp kiểm chứng cục bộ.** Việc pass trên một vài tensor không chứng minh mọi nhánh của hàm đều đúng, càng không bảo đảm mô hình có chất lượng dự đoán cao hoặc tổng quát hóa tốt.

## 2. Sai phân hữu hạn: xấp xỉ đạo hàm bằng cách đo loss

Cho hàm một biến `f(x)` và bước nhiễu `h>0`. Từ định nghĩa đạo hàm:

$$
f'(x)=\lim_{h\to0}\frac{f(x+h)-f(x)}{h}.
$$

Máy tính không thể lấy giới hạn `h\to0` theo nghĩa toán học; ta chọn một `h` hữu hạn và dùng phép xấp xỉ.

### 2.1. Sai phân tiến và sai phân lùi

**Sai phân tiến**:

$$
g_{\mathrm{forward}}(x)
=\frac{f(x+h)-f(x)}{h}.
$$

**Sai phân lùi**:

$$
g_{\mathrm{backward}}(x)
=\frac{f(x)-f(x-h)}{h}.
$$

Với `f` đủ trơn, cả hai có sai số cắt cụt bậc `O(h)`. Chúng hữu ích ở vùng biên khi chỉ có thể nhiễu theo một hướng, nhưng thường kém chính xác hơn sai phân trung tâm với cùng kích thước `h`.

### 2.2. Sai phân trung tâm

Phương pháp ưu tiên để kiểm tra gradient trong nhiều trường hợp là:

$$
g_{\mathrm{num}}(x)
=\frac{f(x+h)-f(x-h)}{2h}.
$$

Khai triển Taylor quanh `x`:

$$
f(x+h)=f(x)+hf'(x)+\frac{h^2}{2}f''(x)
+\frac{h^3}{6}f'''(x)+\frac{h^4}{24}f^{(4)}(x)+O(h^5),
$$

$$
f(x-h)=f(x)-hf'(x)+\frac{h^2}{2}f''(x)
-\frac{h^3}{6}f'''(x)+\frac{h^4}{24}f^{(4)}(x)+O(h^5).
$$

Trừ hai biểu thức và chia `2h`:

$$
g_{\mathrm{num}}(x)=f'(x)+\frac{h^2}{6}f'''(x)+O(h^4).
$$

Với giả định hàm đủ trơn, sai số cắt cụt chính có bậc `O(h^2)`. Phương pháp dùng **hai lần đánh giá hàm** cho mỗi chiều đầu vào, chưa tính các đánh giá bổ sung phục vụ đối chiếu hoặc kiểm tra tính ổn định.

### 2.3. Mở rộng cho vector tham số

Gọi `e_i` là vector cơ sở có 1 tại vị trí `i` và 0 ở các vị trí khác:

$$
\left[\nabla_\theta L(\theta)\right]_i
\approx
\frac{L(\theta+h e_i)-L(\theta-h e_i)}{2h}.
$$

Khi kiểm tra tọa độ `i`, **chỉ nhiễu một phần tử `\theta_i`**; giữ nguyên các tham số khác, dữ liệu, nhãn và điều kiện đánh giá. Nếu thay cả minibatch, seed, dropout mask hoặc toàn bộ tham số cùng lúc thì chênh lệch loss không còn đo riêng đạo hàm tại tọa độ đó.

## 3. Ví dụ tính tay có cả loss và regularization

Xét mô hình dự đoán một giá trị:

$$
\hat y=w_1x_1+w_2x_2,\qquad
L(w)=\frac12(\hat y-t)^2+\frac{\lambda}{2}(w_1^2+w_2^2).
$$

Cho `x=(2,-1)`, `w=(0{,}4,-0{,}3)`, `t=1{,}2` và `\lambda=0{,}1`.

**Bước 1 — tính forward:**

$$
\hat y=0{,}4\cdot2+(-0{,}3)\cdot(-1)=1{,}1,
\quad e=\hat y-t=-0{,}1.
$$

$$
L(w)=\tfrac12(-0{,}1)^2+
\tfrac{0{,}1}{2}(0{,}4^2+(-0{,}3)^2)
=0{,}005+0{,}0125=0{,}0175.
$$

**Bước 2 — tính gradient giải tích** bằng quy tắc dây chuyền:

$$
\frac{\partial L}{\partial w_i}
=(\hat y-t)x_i+\lambda w_i.
$$

Do đó:

$$
\frac{\partial L}{\partial w_1}
=(-0{,}1)\cdot2+0{,}1\cdot0{,}4=-0{,}16,
$$

$$
\frac{\partial L}{\partial w_2}
=(-0{,}1)\cdot(-1)+0{,}1\cdot(-0{,}3)=0{,}07.
$$

**Bước 3 — kiểm tra bằng sai phân trung tâm.** Chọn `h=10^{-4}`; chỉ nhiễu lần lượt `w_1` và `w_2`:

$$
g_{\mathrm{num},1}
=\frac{L(0{,}4001,-0{,}3)-L(0{,}3999,-0{,}3)}
{2\cdot10^{-4}}
\approx-0{,}16,
$$

$$
g_{\mathrm{num},2}
=\frac{L(0{,}4,-0{,}2999)-L(0{,}4,-0{,}3001)}
{2\cdot10^{-4}}
\approx0{,}07.
$$

Vì loss trong ví dụ là **hàm bậc hai** theo `w`, sai phân trung tâm cho đúng đạo hàm trong số học chính xác; máy tính vẫn có sai số làm tròn hữu hạn.

**Bài học:** nếu chỉ kiểm tra gradient của phần `\frac12(\hat y-t)^2` nhưng trong forward tính cả regularization `\lambda\|w\|^2/2`, hai gradient sẽ chênh lệch `\lambda w`. Numerical check không chỉ phát hiện lỗi quy tắc dây chuyền; nó cũng giúp phát hiện **thiếu một thành phần của loss**.

## 4. Chọn bước nhiễu h: quá lớn hay quá nhỏ đều có thể sai

Sai số numerical gradient gồm ít nhất hai thành phần:

1. **Sai số cắt cụt:** chọn `h` lớn khiến giá trị sai phân khác đạo hàm tại đúng `x`.
2. **Sai số làm tròn:** khi `h` quá nhỏ, `f(x+h)` và `f(x-h)` gần bằng nhau; lấy hiệu hai số gần nhau gây mất chữ số có nghĩa, rồi chia cho `2h` khuếch đại lỗi.

Với hàm đủ trơn và sai phân trung tâm, một mô hình gần đúng cho độ lớn sai số là:

$$
E(h)\approx C_1h^2+C_2\frac{u}{h},
$$

trong đó `u` là độ chính xác máy tương ứng, còn `C_1,C_2` phụ thuộc hàm và thang giá trị. Công thức là **mô hình bậc lớn** để giải thích đánh đổi, không phải ràng buộc tuyệt đối cho mọi phép tính. Trong tình huống lý tưởng, nó gợi ý `h` cỡ `u^{1/3}` sau khi xét thang giá trị thích hợp.

| Kiểu tính toán | Lựa chọn ban đầu khi kiểm tra | Lưu ý |
|---|---|---|
| `float64` / double | Thường bắt đầu từ `10^{-5}` đến `10^{-6}` đối với đầu vào cỡ 1 | Dễ phân biệt lỗi đạo hàm và lỗi làm tròn hơn |
| `float32` | Có thể cần `h` lớn hơn và ngưỡng sai số rộng hơn | Nhiễu quá nhỏ dễ tạo chênh lệch loss bằng 0 hoặc thất thường |
| `float16` / bfloat16 | Không ưu tiên để gradient checking | Sai số làm tròn và mức lượng tử hóa có thể áp đảo hiệu ứng nhiễu |

Các giá trị trên chỉ là **điểm khởi đầu**, vì độ lớn đầu vào, số lớp, kiểu loss và phép toán có ảnh hưởng lớn. Trong PyTorch, khi cần kiểm tra tính đúng của đạo hàm, nên dùng tensor kiểu `torch.double`, batch nhỏ và tắt huấn luyện số học độ chính xác hỗn hợp (*mixed precision/autocast*) cho phép kiểm tra.

### 4.1. Nhiễu theo thang từng phần tử

Nếu một trọng số có độ lớn `10^4` và trọng số khác cỡ `10^{-6}`, bước nhiễu cố định giống nhau có thể không hợp lý. Có thể thử:

$$
h_i=\epsilon\max(1,|\theta_i|),
$$

với `\epsilon` nhỏ và phù hợp kiểu số. Tuy nhiên, không có công thức chọn `h_i` bảo đảm tốt trong mọi thang đo; thử vài bước khác nhau và quan sát tính ổn định là cách kiểm tra hữu ích.

### 4.2. Kiểm tra độ ổn định theo nhiều bước nhiễu

Đối với một tọa độ, có thể tính `g_{\mathrm{num}}` khi `h` lần lượt bằng `10^{-3},10^{-4},10^{-5},10^{-6}` trong double. Nếu kết quả tiến gần một giá trị rồi bắt đầu dao động do làm tròn, hãy ưu tiên vùng **ổn định**. Nếu sai khác với gradient autograd có cùng dấu và cùng mức trên nhiều bước hợp lý, nên kiểm tra lại backward hoặc định nghĩa loss.

## 5. Đánh giá sai số giữa gradient giải tích và numerical

Gọi `g_a` là gradient giải tích/autograd, `g_n` là numerical gradient.

**Sai số tuyệt đối của một phần tử:**

$$
E_{\mathrm{abs},i}=|g_{a,i}-g_{n,i}|.
$$

**Sai số tương đối chuẩn hóa của toàn vector** có thể lấy:

$$
E_{\mathrm{rel}}
=\frac{\|g_a-g_n\|_2}
{\max(\|g_a\|_2+\|g_n\|_2,\delta)},
$$

với `\delta>0` tránh chia cho 0. Sai số này hữu ích để phát hiện sai lệch tổng thể, nhưng có thể che một số tọa độ sai nghiêm trọng nếu gradient ở các tọa độ khác quá lớn.

Một điều kiện so sánh theo từng phần tử thường dùng là:

$$
|g_{a,i}-g_{n,i}|
\le
\mathrm{atol}+\mathrm{rtol}|g_{n,i}|,
$$

trong đó `\mathrm{atol}` là dung sai tuyệt đối và `\mathrm{rtol}` là dung sai tương đối. Đây là một quy tắc **do người kiểm tra chọn**; không có một ngưỡng `10^{-7}` hay `10^{-4}` đúng cho tất cả bài toán.

**Khi gradient gần 0**, sai số tương đối đơn thuần `|g_a-g_n|/|g_n|` có thể rất lớn hoặc không xác định dù sai lệch tuyệt đối rất nhỏ. Vì vậy nên kiểm tra **cả sai số tuyệt đối và tương đối**, cùng độ lớn của loss và gradient tham chiếu.

Trong báo cáo, hãy ghi `h`, dtype, metric sai số, phần tử có sai số lớn nhất, bao nhiêu phần tử đã kiểm tra và những trường hợp có gradient bằng 0 hoặc không xác định. Một giá trị “PASS” không kèm điều kiện kiểm tra sẽ khó tái lập.

## 6. Ví dụ PyTorch 1: so sánh gradient giải tích với finite differences

Đoạn mã dưới đây **chạy độc lập**, tính gradient của hàm ở mục 3 theo hai cách, rồi so sánh bằng dung sai. Dùng kiểu double để tránh sai số làm tròn chi phối ví dụ.

```python
import torch

torch.set_default_dtype(torch.float64)

x = torch.tensor([2.0, -1.0])
target = torch.tensor(1.2)
lam = 0.1

def loss_fn(w):
    prediction = (w * x).sum()
    data_loss = 0.5 * (prediction - target).square()
    regularization = 0.5 * lam * w.square().sum()
    return data_loss + regularization

w = torch.tensor([0.4, -0.3], requires_grad=True)

# 1. Gradient do autograd tính theo quy tắc dây chuyền.
analytical = torch.autograd.grad(loss_fn(w), w)[0]

# 2. Gradient sai phân trung tâm: mỗi lần nhiễu một tọa độ.
eps = 1e-5
numerical = torch.zeros_like(w)

with torch.no_grad():
    base = w.detach().clone()
    for i in range(w.numel()):
        w_plus = base.clone()
        w_minus = base.clone()
        w_plus[i] += eps
        w_minus[i] -= eps
        numerical[i] = (
            loss_fn(w_plus) - loss_fn(w_minus)
        ) / (2 * eps)

print("Loss:", loss_fn(w).item())         # 0.0175
print("Autograd:", analytical)           # tensor([-0.1600, 0.0700])
print("Numerical:", numerical)          # gần như [-0.1600, 0.0700]
print("Max abs error:",
      (analytical - numerical).abs().max().item())

torch.testing.assert_close(
    analytical, numerical, rtol=1e-5, atol=1e-8
)
```

Ở đây:

- `w` là **leaf tensor** có `requires_grad=True`, còn `w_plus` và `w_minus` chỉ dùng để đánh giá loss không cần autograd.
- `torch.autograd.grad` trả về gradient mà không cộng dồn vào `w.grad` như `backward()`.
- `torch.no_grad()` được dùng **chỉ cho việc tính numerical gradient**. Không được đặt cả lượt tính `analytical` vào khối này vì autograd cần theo dõi đồ thị.
- Loss chứa cùng regularization ở cả hai đường tính, nên kết quả là phép so sánh cùng một đại lượng.

## 7. Ví dụ PyTorch 2: kiểm tra gradient của MLP nhỏ

Với mạng nhiều tầng, ta không biết công thức đóng dạng đơn giản của mọi gradient, nhưng vẫn có thể tính sai phân theo các tham số đầu vào. Ví dụ sau kiểm tra **một phần tử đầu tiên của mỗi tensor tham số** trong MLP `3 → 5 → 2`, đầu ra là logit hai lớp.

```python
import torch
import torch.nn.functional as F
from torch import nn

torch.manual_seed(123)

model = nn.Sequential(
    nn.Linear(3, 5),
    nn.Tanh(),                 # Trơn, phù hợp kiểm tra vi phân
    nn.Linear(5, 2),
).double()

inputs = torch.tensor([
    [0.2, -0.4, 1.1],
    [-0.7, 0.5, 0.3],
    [0.6, 0.8, -0.2],
    [1.0, -0.1, 0.4],
], dtype=torch.double)
labels = torch.tensor([0, 1, 1, 0], dtype=torch.long)

def evaluate_loss():
    logits = model(inputs)
    return F.cross_entropy(logits, labels, reduction="mean")

# Tất cả tham số trong model nhận gradient.
named_params = list(model.named_parameters())
parameters = [p for _, p in named_params]
analytical = torch.autograd.grad(evaluate_loss(), parameters)

eps = 1e-5
for (name, param), gradient in zip(named_params, analytical):
    # Chọn một tọa độ trong mỗi tensor, ví dụ (0, 0) hoặc (0,).
    index = (0,) * param.ndim
    autograd_value = gradient[index].item()

    # Chỉ thay đúng một tọa độ, đồng thời trả lại giá trị ban đầu.
    with torch.no_grad():
        original = param[index].item()
        param[index] = original + eps
        loss_plus = evaluate_loss().item()
        param[index] = original - eps
        loss_minus = evaluate_loss().item()
        param[index] = original

    numerical_value = (loss_plus - loss_minus) / (2 * eps)
    abs_error = abs(autograd_value - numerical_value)
    print(
        f"{name}, index={index}: "
        f"auto={autograd_value:.8f}, "
        f"numeric={numerical_value:.8f}, "
        f"abs_error={abs_error:.3e}"
    )
    torch.testing.assert_close(
        torch.tensor(autograd_value),
        torch.tensor(numerical_value),
        rtol=1e-4, atol=1e-6,
    )
```

**Tại sao chỉ kiểm tra một tọa độ ở mỗi tensor?** Trong mạng thực tế có hàng triệu trọng số, tính sai phân mỗi tọa độ cần gần **hai lượt forward cho một tham số**, nên chi phí rất lớn. Mẫu trên là *smoke test* kỹ thuật để kiểm tra các đường đạo hàm chính. Với một tầng hoặc hàm tự cài, nên kiểm tra nhiều tọa độ đại diện, bao gồm giá trị nhỏ/lớn, dương/âm, các nhánh điều kiện và ngưỡng khác nhau.

**Lưu ý về trạng thái:** ví dụ không có dropout hay BatchNorm và chỉ đánh giá loss trên một batch cố định. Nếu forward làm thay đổi bộ đệm (*buffers*), trạng thái ngẫu nhiên hoặc có tác dụng phụ, phép so sánh `L(\theta+h e_i)` với `L(\theta-h e_i)` có thể bị nhiễu. Nên thiết kế hàm forward quyết định và kiểm soát trạng thái trước khi kiểm tra.

Mã dùng `param[index] = ...` bên trong `torch.no_grad()` chỉ phục vụ **kiểm tra tại chỗ**; luôn khôi phục giá trị cũ trước khi bước sang tham số kế tiếp và không gọi optimizer trong quá trình kiểm tra. Trong công cụ kiểm tra chính thức, nên bổ sung cơ chế khôi phục tham số an toàn nếu có ngoại lệ giữa hai lần forward.

## 8. Dùng gradcheck và gradgradcheck cho toán tử tùy biến

PyTorch cung cấp `torch.autograd.gradcheck` để so sánh đạo hàm mà autograd trả về với ước lượng sai phân hữu hạn. Công cụ này đặc biệt có giá trị khi viết **`torch.autograd.Function`** với phần `backward` tùy chỉnh.

Ví dụ tự định nghĩa một phép lập phương:

```python
import torch

class Cube(torch.autograd.Function):
    @staticmethod
    def forward(ctx, x):
        ctx.save_for_backward(x)
        return x.pow(3)

    @staticmethod
    def backward(ctx, grad_output):
        (x,) = ctx.saved_tensors
        return grad_output * 3 * x.square()

x = torch.tensor(
    [-1.5, 0.3, 2.0],
    dtype=torch.double,
    requires_grad=True,
)

ok_first = torch.autograd.gradcheck(
    Cube.apply, (x,),
    eps=1e-6, atol=1e-5, rtol=1e-3,
)

ok_second = torch.autograd.gradgradcheck(
    Cube.apply, (x,),
    eps=1e-6, atol=1e-5, rtol=1e-3,
)

print("First-order gradient check:", ok_first)   # True
print("Second-order gradient check:", ok_second) # True
```

Với `f(x)=x^3`, gradient bậc một là `3x^2`, đạo hàm bậc hai là `6x`. Phần `backward` ở đây dùng phép toán PyTorch có thể vi phân tiếp, nên phù hợp để kiểm tra thêm bằng `gradgradcheck`.

Nếu viết nhầm `backward` thành `2x^2`, phép kiểm tra bậc một dự kiến sẽ báo sai khác. Nếu vô tình `detach()` một biểu thức cần vi phân tiếp trong `backward`, phép kiểm tra bậc một có thể vẫn pass ở một số điểm nhưng phép kiểm tra bậc hai sẽ phát hiện thiếu đồ thị.

### 8.1. Điều kiện để gradcheck đáng tin

- Đầu vào cần lấy gradient thường là tensor **floating-point hoặc complex** có `requires_grad=True`, tốt nhất dùng `torch.double` hoặc `torch.cdouble` cho các kiểm tra thông thường.
- Hàm được kiểm tra cần **quyết định** khi gọi lặp với cùng đầu vào; cố định hoặc vô hiệu hóa ngẫu nhiên và những thay đổi trạng thái không chủ đích.
- Không chọn điểm **không khả vi** (ví dụ ReLU ở chính 0, `abs(x)` ở 0). Sai phân trung tâm có thể cho số trung bình của hai phía, trong khi autograd sử dụng một quy ước đạo hàm tại điểm gãy.
- Tránh tensor có các phần tử **chia sẻ vùng nhớ chồng lấn**, chẳng hạn vài cách tạo `expand`: việc nhiễu một “tọa độ logic” có thể làm nhiều phần tử cùng thay đổi.
- Gradient thực thi có thể là sparse, complex hoặc phụ thuộc vào phép toán đặc biệt; cần kiểm tra tùy chọn và giả định của phiên bản PyTorch đang dùng. Một lần pass không thay thế kiểm tra các trường hợp biên.

Đối với hàm có **nhiều đầu ra**, công cụ kiểm tra dùng các phép chiếu đạo hàm thích hợp để so sánh các thành phần cần thiết. Khi tự làm numerical check, hãy chọn rõ đối tượng đang đạo hàm, chẳng hạn một loss vô hướng hay một thành phần đầu ra.

## 9. Kiểm tra gradient theo hướng để giảm chi phí

Ngoài việc nhiễu từng tọa độ, có thể dùng một hướng `v\in\mathbb{R}^{d}` với `\|v\|_2=1`:

$$
D_v L(\theta)
=\nabla_\theta L(\theta)^\top v
\approx
\frac{L(\theta+h v)-L(\theta-h v)}{2h}.
$$

Đây là **kiểm tra đạo hàm theo hướng** (*directional derivative check*). Mỗi hướng dùng hai lượt forward bất kể số tham số; có thể thử nhiều hướng được lấy ngẫu nhiên từ một seed cố định.

Ví dụ bằng PyTorch với một vector:

```python
import torch

torch.manual_seed(99)
theta = torch.tensor(
    [0.2, -0.6, 1.1, 0.4],
    dtype=torch.double,
    requires_grad=True,
)

def loss_fn(z):
    return (z.sin().square() + 0.25 * z.pow(4)).sum()

gradient = torch.autograd.grad(loss_fn(theta), theta)[0]
v = torch.randn(theta.shape, dtype=theta.dtype)
v = v / v.norm()
analytic_direction = (gradient * v).sum()

eps = 1e-5
with torch.no_grad():
    numeric_direction = (
        loss_fn(theta + eps * v) - loss_fn(theta - eps * v)
    ) / (2 * eps)

print(analytic_direction.item(), numeric_direction.item())
torch.testing.assert_close(
    analytic_direction, numeric_direction,
    rtol=1e-5, atol=1e-7,
)
```

**Giới hạn:** đạo hàm theo hướng chỉ kiểm tra một phép chiếu của vector gradient. Một sai lệch có thể vuông góc với hướng đang thử và không bị phát hiện. Nhiều hướng độc lập giúp tăng khả năng phát hiện lỗi, nhưng vẫn không chứng minh đúng mọi tọa độ. Phối hợp kiểm tra theo hướng, kiểm tra tọa độ nhạy cảm và kiểm tra các nhánh của hàm là phù hợp hơn cho toán tử lớn.

## 10. Các bẫy thường khiến gradient check báo sai

### 10.1. Dropout, augmentation và phép lấy mẫu ngẫu nhiên

Nếu forward của mạng sử dụng dropout, lần tính `L(\theta+h)` có thể bỏ những activation khác lần tính `L(\theta-h)`. Lúc đó hiệu hai loss chứa cả **nhiễu ngẫu nhiên**, không chỉ hiệu ứng của `h`.

**Cách xử lý:** dùng một batch và dữ liệu cố định; khi chỉ muốn kiểm tra biểu thức đạo hàm cho chế độ inference, có thể gọi `model.eval()` để tắt dropout. Nếu cần kiểm tra đúng hàm loss có dropout trong chế độ train, phải kiểm soát **cùng mask ngẫu nhiên** và trạng thái giữa các lần đánh giá; việc đổi sang `eval()` lúc đó sẽ kiểm tra **hàm khác** với hàm train.

Tương tự, không làm mới crop ảnh, biến đổi phổ âm thanh, token masking hay negative sampling cho mỗi lượt finite difference nếu muốn đo đạo hàm của một loss cố định.

### 10.2. BatchNorm và các bộ đệm thay đổi trong forward

BatchNorm ở chế độ train dùng thống kê batch và có thể cập nhật `running_mean`, `running_var`. Các bản cập nhật trạng thái làm cho các lượt forward không còn hoàn toàn tương đương.

**Cách xử lý:** kiểm soát cùng batch, trạng thái bộ đệm và chế độ train/eval phù hợp với đối tượng muốn kiểm tra. `model.eval()` có thể làm phép kiểm tra ổn định hơn nhưng thay đổi cách BatchNorm tính giá trị; không được coi gradient ở eval là phép xác nhận tự động cho gradient ở train. Nếu kiểm tra trên chế độ train, cần bảo đảm những lần perturb dùng cùng trạng thái khởi đầu và không để cập nhật bộ đệm tác động đến phép đo.

### 10.3. Hàm không trơn, clipping và điểm gần ranh giới

ReLU không khả vi tại 0. Với `f(x)=\max(0,x)` và `x=0`:

$$
\frac{f(h)-f(-h)}{2h}=\frac12
\quad(h>0),
$$

trong khi autograd của PyTorch chọn gradient 0 tại điểm đó. Đây là **khác biệt do điểm không khả vi**, không đủ cơ sở kết luận backward sai.

Tương tự, các phép `round`, `argmax`, điều kiện rẽ nhánh hoặc clipping có thể tạo gián đoạn hoặc điểm gãy. Nên chọn điểm trơn cách xa ranh giới, kiểm tra nhiều vị trí hoặc dùng công cụ/ước lượng thích hợp với toán tử không trơn.

**Gradient clipping** thường được áp dụng **sau** `backward` để giới hạn gradient dùng cho optimizer. Numerical check của `L(\theta)` phải so với **gradient chưa bị clip**. Nếu so với gradient đã clip, sai lệch có thể là chủ đích của thuật toán tối ưu, không phải lỗi lan truyền ngược.

### 10.4. Sai dạng loss, reduction hoặc số hạng regularization

Một số lỗi phổ biến:

- Gradient autograd được tính trên `loss.mean()`, còn numerical check lại đo `loss.sum()`: chênh lệch theo kích thước batch.
- Phần giải tích bỏ qua `weight_decay` hoặc regularization **có trong loss**, hoặc ngược lại đưa một phép cập nhật optimizer vào gradient kiểm tra.
- Cross-entropy được tính từ **logit** trong một nhánh nhưng từ xác suất đã `softmax` trong nhánh kia, tạo hai hàm khác nhau.
- Phép lấy trung bình chỉ qua token hợp lệ khác phép lấy trung bình cả token padding; không khớp mask hoặc trọng số lớp.

**Quy tắc:** finite difference và autograd phải tính **đúng cùng một hàm vô hướng**, cùng tensor và cùng phép `reduction`.

### 10.5. Làm đứt đồ thị và thay đổi tensor sai cách

Các thao tác như `detach()`, `.item()`, chuyển sang NumPy, đưa toàn bộ biểu thức vào `torch.no_grad()` hoặc dùng phép toán ngoài hệ thống autograd có thể cắt đường gradient. Khi đó autograd trả về 0, `None` hoặc báo lỗi, còn numerical gradient có thể khác 0 vì loss thật sự đổi theo tham số.

Để kiểm tra gradient tại một tensor, cần hỏi tensor đó còn `requires_grad=True` hay không và giá trị đích có `grad_fn` phù hợp hay không. Không dùng `.data` để âm thầm sửa tham số và bỏ qua các cơ chế an toàn của autograd. Nếu cần perturb tham số cho finite difference, nên chỉnh trong `no_grad()` hoặc trên một bản sao và **khôi phục chính xác** sau mỗi lượt kiểm tra.

### 10.6. Khởi tạo và độ chính xác số

Không nên bắt đầu với mạng quá sâu, logits cực lớn, loss gần vô cực hoặc đầu vào tạo gradient cực nhỏ. Các phép như `exp`, `log`, `softmax` tính không ổn định có thể làm giá trị loss thay đổi không đáng tin khi nhiễu nhẹ. Nên dùng các API loss ổn định, ví dụ `torch.nn.functional.cross_entropy` từ logits.

Kiểm tra với `float64` trước; nếu pass rồi mới thất bại ở `float32`, có thể xem lại độ lớn `h` và ảnh hưởng số học. Tuy nhiên, không mặc nhiên bỏ qua lỗi chỉ vì “do precision”: cần quan sát sự ổn định theo `h` và thử trường hợp nhỏ độc lập.

### 10.7. Nhầm gradient của loss và gradient của bước cập nhật

Numerical gradient check kiểm tra `\nabla_\theta L`, còn thuật toán Adam/SGD với momentum, learning-rate schedule, weight decay tách rời hoặc clipping sẽ biến gradient đó thành **bước cập nhật khác**. So chênh lệch `\theta_{\text{after}}-\theta_{\text{before}}` với sai phân của loss thường không phải kiểm tra gradient hợp lệ.

Muốn kiểm tra một optimizer tùy chỉnh, cần thiết kế riêng phép thử cho quy tắc cập nhật của optimizer. Không trộn bài kiểm tra gradient của mô hình với bài kiểm tra thuật toán tối ưu.

## 11. Quy trình kiểm tra trong một dự án học sâu

Khi tự viết tầng mới cho mạng CNN, Transformer, RNN, bộ xử lý đồ thị hoặc hàm loss, có thể thực hiện theo chuỗi sau:

1. **Xác định hàm cần đạo hàm.** Viết rõ đầu vào và đầu ra của tầng, phương trình toán, loss vô hướng và tham số cần kiểm tra.
2. **Tạo test nhỏ và quyết định.** Batch nhỏ, tensor `float64`, giá trị không quá lớn, tránh điểm không trơn; cố định dữ liệu và seed nếu có.
3. **Tính gradient tham chiếu.** Suy ra tay nếu khả thi, sau đó tính bằng autograd. Với `torch.autograd.Function` tùy biến, tập trung vào phần `backward` vừa cài.
4. **Tính numerical gradient.** Ưu tiên sai phân trung tâm, thử nhiều `h` và nhiều tọa độ hoặc nhiều hướng.
5. **So sánh sai số.** Ghi cả sai số tuyệt đối và tương đối; kiểm tra phần tử có sai số lớn nhất, gần 0 và các trường hợp biên.
6. **Khoanh vùng lỗi.** Nếu fail, kiểm tra reduction, mask, batch size, thứ tự phép toán, phép cộng loss, cờ `requires_grad`, stochasticity và thay đổi trạng thái.
7. **Chạy lại sau sửa đổi.** Kiểm tra những đầu vào từng thất bại và một số đầu vào khác; sau đó mới huấn luyện mô hình lớn và theo dõi gradient/loss thật.

### Một mẫu bảng ghi kết quả kiểm tra

| Trường báo cáo | Ví dụ cách ghi |
|---|---|
| Phép toán | Tầng tuyến tính tùy biến `y=Wx+b` |
| Tensor kiểm tra | `W`, `b`, `x`; shape và dtype |
| Hàm vô hướng | `L=\mathrm{MSE}(\mathrm{layer}(x),y_{\mathrm{target}})`, `reduction='mean'` |
| Điều kiện | Batch cố định, không dropout, không AMP, `float64` |
| Bước nhiễu | `h=10^{-5}`, khảo sát thêm `10^{-4}` và `10^{-6}` |
| Phạm vi | Nhiều tọa độ ở mỗi tensor; các nhánh điều kiện |
| Chênh lệch | Max absolute error, relative error, tọa độ có sai số lớn nhất |
| Kết luận | PASS/FAIL trong phạm vi kiểm tra; lưu kết quả thô để tái lập |

**Giới hạn thực nghiệm:** gradient checking dùng nhiều lần forward nên có chi phí cao. Nó thích hợp với tensor nhỏ và các toán tử quan trọng trước khi chạy huấn luyện quy mô lớn; không phải thao tác cần thực hiện trên mọi minibatch của vòng đào tạo chính thức.

## 12. Bài tập tự kiểm tra

Trước khi đọc gợi ý, hãy nêu phép tính và giải thích tại sao kết quả hợp lý.

1. Với `f(x)=x^3+2x`, hãy tính `f'(2)` bằng giải tích và ước lượng bằng sai phân trung tâm với `h=0{,}01`. Hai kết quả chênh nhau bao nhiêu?
2. Với `f(w)=\frac12(w-3)^2` tại `w=1`, tìm gradient giải tích. Viết biểu thức numerical gradient theo `h` và nêu kết quả nếu tính trong số học chính xác.
3. Hai lượt tính loss `L(\theta+h)` và `L(\theta-h)` sử dụng **hai dropout mask khác nhau**. Kết quả kiểm tra có thể sai theo hướng nào và nên sửa như thế nào?
4. Một phép kiểm tra có `g_a=10^{-8}`, `g_n=2\cdot10^{-8}`. Sai số tuyệt đối và sai số tương đối theo mẫu số `|g_n|` là bao nhiêu? Tại sao nên xét thêm dung sai tuyệt đối?
5. Mô hình dùng `loss.mean()` để backward nhưng đoạn mã numerical gradient tính `loss.sum()` trên batch 32 mẫu. Điều gì xảy ra khi so sánh?
6. Tại `x=0`, hàm ReLU có sai phân trung tâm bằng bao nhiêu khi `h>0`? PyTorch thường chọn gradient nào tại điểm đó? Có đủ căn cứ để kết luận cài đặt sai không?
7. Một `torch.autograd.Function` tùy chỉnh pass `gradcheck` nhưng fail `gradgradcheck`. Điều này gợi ý lỗi ở đâu và cần kiểm tra những thao tác nào?
8. Vì sao hướng kiểm tra `v` chỉ cần hai lượt forward dù mô hình có một triệu tham số? Điều đó có chứng minh toàn bộ gradient đúng không?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. `f'(x)=3x^2+2` nên `f'(2)=14`. Với `h=0{,}01`, sai phân trung tâm của `x^3` là `3x^2+h^2`; cộng đạo hàm `2x` được `14{,}0001`. Chênh lệch tuyệt đối là `0{,}0001`.
2. `f'(w)=w-3` nên `f'(1)=-2`. Vì `f` bậc hai, `[f(1+h)-f(1-h)]/(2h)=-2` đúng trong số học chính xác với mọi `h\ne0`.
3. Sai lệch có thể rất lớn, thay đổi dấu hoặc không ổn định theo `h`; hai loss không còn là giá trị của cùng một hàm quyết định. Cần tắt ngẫu nhiên nếu kiểm tra chế độ eval, hoặc cố định mask/trạng thái giống nhau khi kiểm tra đúng chế độ train.
4. Sai số tuyệt đối `|10^{-8}-2\cdot10^{-8}|=10^{-8}`. Sai số tương đối theo `|g_n|` là `0{,}5`, dù chênh lệch tuyệt đối rất nhỏ; cần xét dung sai tuyệt đối và ý nghĩa thang đo.
5. Nếu mọi mẫu được tính cùng trọng số và `mean` lấy trung bình trên đúng 32 phần tử loss, gradient của `sum` sẽ lớn hơn gradient của `mean` **32 lần**. Cần dùng cùng reduction cho cả hai nhánh kiểm tra.
6. Sai phân trung tâm `[\max(0,h)-\max(0,-h)]/(2h)=1/2`. PyTorch dùng đạo hàm 0 tại `x=0` theo quy ước, trong khi hàm không khả vi tại điểm gãy. Cần kiểm tra ở điểm trơn, không kết luận sai chỉ từ phép thử này.
7. Có thể phần backward bậc một cho giá trị đúng nhưng không tạo đường autograd để vi phân tiếp: kiểm tra `detach()`, `no_grad()`, phép toán ngoài đồ thị, cách lưu tensor và việc backward có phụ thuộc đúng input.
8. Sai phân theo hướng đo `[L(\theta+hv)-L(\theta-hv)]/(2h)`, chỉ cần hai lượt tính loss bất kể chiều của `\theta`. Nó chỉ kiểm tra phép chiếu `\nabla L\cdot v`; cần nhiều hướng/tọa độ để tăng khả năng phát hiện lỗi.

</details>

**Ghi nhớ:** Muốn kiểm tra một gradient, hãy giữ **cùng một hàm loss, cùng dữ liệu và cùng trạng thái** rồi so autograd với **sai phân trung tâm** ở nhiều mức nhiễu hợp lý. Chọn dtype, `h` và dung sai phù hợp; kiểm tra các điểm trơn và báo rõ phạm vi. Một phép gradient check tốt giúp tăng độ tin cậy vào đường lan truyền ngược trước khi đánh giá năng lực của các kiến trúc mạng nơ-ron.
