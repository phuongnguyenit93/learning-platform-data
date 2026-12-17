# Momentum, Nesterov momentum và ảnh hưởng đến quỹ đạo tối ưu

Trong module **AI_DEEP_LEARNING**, việc thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị đòi hỏi nhiều hơn lựa chọn kiến trúc: ta còn phải quyết định **tham số di chuyển như thế nào trong quá trình tối ưu**. Hai phương pháp **momentum** và **Nesterov momentum** tận dụng thông tin từ các gradient trước để thay đổi hướng và độ lớn cập nhật so với gradient descent thông thường.

Ý tưởng thường được ví như một vật có quán tính lăn trên bề mặt hàm mất mát. Phép ví von này hữu ích để hình dung, nhưng muốn hiểu đúng ta cần phân biệt phương trình cập nhật, nơi đánh giá gradient, hiệu ứng dao động trong những hướng có độ cong lớn và các chi tiết triển khai thực tế trong PyTorch. Bài học thuộc chương **Tối ưu hóa** này xây dựng các công thức từ đầu, tính tay một quỹ đạo hai chiều và cung cấp thí nghiệm để so sánh công bằng ba bộ tối ưu.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Trình bày quy tắc cập nhật của gradient descent, mini-batch SGD và momentum (heavy-ball) với một quy ước ký hiệu nhất quán.
2. Giải thích cách momentum tích lũy các gradient lịch sử, tăng chuyển động theo hướng nhất quán và có thể gây vượt quá nghiệm khi đổi hướng.
3. Tính **Nesterov lookahead**: dự đoán điểm sắp tới, lấy gradient tại đó rồi cập nhật.
4. Phân biệt Nesterov theo công thức lookahead với tùy chọn `nesterov=True` trong `torch.optim.SGD`; tránh khẳng định hai đoạn mã bất kỳ đều tạo quỹ đạo y hệt.
5. Phân tích quỹ đạo trên hàm bậc hai có các hướng độ cong khác nhau, chỉ ra dao động, suy giảm tốc độ và ảnh hưởng của learning rate cùng hệ số momentum.
6. Xây dựng phép so sánh PyTorch có cùng dữ liệu, khởi tạo, số bước và metric; đánh giá ảnh hưởng của seed, batch size và cách điều chỉnh hyperparameter.
7. Chẩn đoán các trường hợp loss tăng, gradient lớn, momentum tích lũy ngoài ý muốn hoặc nghiệm validation kém, không suy luận sai rằng “Nesterov luôn tốt hơn”.
8. Vận dụng những nguyên tắc này khi tối ưu CNN, RNN, Transformer, GNN và các mạng học biểu diễn khác.

## 2. Bài toán tối ưu và điểm xuất phát: gradient descent

Giả sử tập dữ liệu `\mathcal D=\{(x_i,y_i)\}_{i=1}^N`, mô hình `f_\theta` và hàm mất mát từng mẫu `\ell`. Mục tiêu huấn luyện điển hình:

\[
\min_{\theta\in\mathbb R^p}F(\theta),
\qquad
F(\theta)=\frac1N\sum_{i=1}^N\ell(f_\theta(x_i),y_i)
+\lambda\Omega(\theta).
\]

`\theta` là vector gồm tất cả tham số học được, còn `\nabla F(\theta)` là gradient của **objective đang tối ưu**. Với gradient descent toàn tập:

\[
\boxed{\theta_{t+1}=\theta_t-\eta\nabla F(\theta_t)}
\]

với `\eta>0` là learning rate và `t` là chỉ số **bước cập nhật tham số**, không nhất thiết là epoch.

Trong deep learning, ta thường dùng gradient mini-batch `g_t=\nabla F_{\mathcal B_t}(\theta_t)` thay cho gradient toàn tập. Khi một batch được lấy mẫu phù hợp, `g_t` có thể là ước lượng không chệch của gradient phần loss dữ liệu; điều này phụ thuộc quy tắc lấy mẫu, reduction và cách xử lý regularization. Cập nhật **SGD không momentum** là:

\[
\boxed{\theta_{t+1}=\theta_t-\eta g_t}.
\]

Vì mỗi batch có thành phần và gradient khác nhau, đường đi của mini-batch SGD thường gồ ghề hơn đường đi của gradient descent toàn tập, nhất là khi batch size nhỏ.

### 2.1. Vì sao chỉ đi theo gradient hiện tại có thể chậm?

Trên một bề mặt loss có đường đồng mức hẹp và dài, gradient có thể:

- Rất lớn ở hướng **độ cong cao**, khiến tham số liên tục đổi dấu quanh đáy một thung lũng.
- Nhỏ ở hướng **độ cong thấp**, khiến tiến độ theo hướng kéo dài của thung lũng chậm.
- Nhiễu theo từng batch, khiến hướng cập nhật thay đổi giữa những bước liên tiếp.

Trong các tình huống đó, giảm `\eta` thường giảm dao động nhưng cũng làm chuyển động ở hướng có độ dốc nhỏ chậm hơn. Momentum thử giải quyết một phần vấn đề bằng cách mang theo **thông tin chuyển động từ những bước trước**.

## 3. Momentum cổ điển (heavy-ball)

### 3.1. Hai cách ký hiệu tương đương

Một dạng phổ biến dùng **vận tốc mang đơn vị bước cập nhật** `v_t`. Khởi tạo `v_0=0` và với `t=0,1,2,\ldots`:

\[
\boxed{
v_{t+1}=\mu v_t-\eta g_t,
\qquad
\theta_{t+1}=\theta_t+v_{t+1}
}
\]

với hệ số momentum `0\le\mu<1` thường được sử dụng; `\mu` có thể nhận giá trị khác trong các phân tích lý thuyết nhưng các thiết lập thông dụng dùng khoảng này.

Một dạng tương đương đặt `m_t` là **trung bình cộng dồn gradient chưa chuẩn hóa**:

\[
m_{t+1}=\mu m_t+g_t,
\qquad
\theta_{t+1}=\theta_t-\eta m_{t+1}.
\]

Hai dạng cho cùng quỹ đạo nếu `v_t=-\eta m_t`, learning rate cố định và giá trị khởi tạo tương ứng. Nếu learning rate **thay đổi theo bước**, việc đặt hệ số `\eta_t` bên trong hay bên ngoài bộ nhớ động lượng có thể làm hai quy tắc không còn tương đương. Vì thế khi đọc mã hoặc tài liệu, luôn xác nhận **biến lưu trữ là vận tốc cập nhật hay bộ nhớ gradient**.

Trong bài này, các ví dụ tính tay ở mục 4–6 sử dụng quy ước **vận tốc**:

\[
v_{t+1}=\mu v_t-\eta g_t,\quad
\theta_{t+1}=\theta_t+v_{t+1}.
\]

### 3.2. Momentum lưu giữ điều gì?

Khai triển từ `v_0=0` với `\eta` cố định:

\[
v_{t+1}
=-\eta\sum_{k=0}^{t}\mu^{\,t-k}g_k.
\]

Gradient mới nhất có trọng số 1, gradient của bước trước trọng số `\mu`, trước nữa `\mu^2`, v.v. Các gradient cũ giảm ảnh hưởng theo hàm mũ.

Với `\mu=0.9`:

| Gradient đến từ | Trọng số tương đối trong vận tốc mới |
|---|---:|
| Bước hiện tại | `1` |
| Cách 1 bước | `0.9` |
| Cách 2 bước | `0.81` |
| Cách 5 bước | `0.9^5\approx0.5905` |
| Cách 10 bước | `0.9^{10}\approx0.3487` |

Nếu gradient giữ nguyên là một vector `g` trong nhiều bước, bộ nhớ gradient theo quy ước `m` tiến tới:

\[
m_\infty=\frac{g}{1-\mu}.
\]

Do đó vận tốc tiến tới `v_\infty=-\eta g/(1-\mu)`. Ta có thể xem `\eta/(1-\mu)` là một **hệ số hiệu dụng trong tình huống gradient gần như không đổi**, **không** phải learning rate chính xác của momentum trên một hàm tùy ý. Gradient thực sẽ thay đổi theo vị trí tham số, nên không dùng công thức đó để thay thế phân tích động lực học.

### 3.3. Hiệu ứng theo hướng

Giả sử gradient dọc trục `x` liên tục có cùng dấu; thành phần vận tốc theo trục này có xu hướng cộng dồn, tăng mức dịch chuyển. Nếu gradient theo trục `y` liên tục đổi dấu, những đóng góp cũ và mới có thể triệt tiêu một phần. Điều này giải thích trực giác momentum có thể **giảm zigzag** trên bề mặt dạng thung lũng.

Tuy nhiên, nếu mô hình vừa đi qua một điểm tối ưu theo một trục mà vận tốc vẫn còn lớn, quán tính có thể đẩy tham số **vượt quá điểm tối ưu**. Đây là lý do momentum không có nghĩa loss luôn giảm tại mọi bước, và hệ số `\mu` cao không tự động tốt hơn.

## 4. Ví dụ tính tay momentum qua hai bước

Xét hàm hai biến:

\[
F(x,y)=\frac12(10x^2+y^2)=5x^2+\frac12y^2,
\quad
\nabla F(x,y)=(10x,y).
\]

Hessian `\nabla^2F=\operatorname{diag}(10,1)`: trục `x` có độ cong gấp 10 lần trục `y`. Điểm tối ưu là `(0,0)`.

Đặt:

\[
\theta_0=(1,1),\quad v_0=(0,0),\quad
\eta=0.1,\quad\mu=0.9.
\]

**Bước 1** (từ `t=0` đến `t=1`):

\[
g_0=\nabla F(1,1)=(10,1),
\]

\[
v_1=0.9(0,0)-0.1(10,1)=(-1,-0.1),
\]

\[
\boxed{\theta_1=(0,0.9)}.
\]

Loss giảm từ `F(1,1)=5.5` xuống `F(0,0.9)=0.405`.

**Bước 2** của momentum cổ điển:

\[
g_1=\nabla F(0,0.9)=(0,0.9),
\]

\[
v_2=0.9(-1,-0.1)-0.1(0,0.9)
=(-0.9,-0.18),
\]

\[
\boxed{\theta_2=(-0.9,0.72)}.
\]

Loss khi đó:

\[
F(-0.9,0.72)
=5(0.9^2)+\frac12(0.72^2)
=4.05+0.2592=4.3092.
\]

Dù `F(\theta_2)=4.3092` vẫn thấp hơn loss khởi đầu `5.5`, nó **cao hơn rất nhiều** so với loss tại `\theta_1` là `0.405`. Tại bước 1, tham số `x` đã bằng 0 nhưng vận tốc theo `x` vẫn là `-1`; bước thứ hai tiếp tục đẩy mạnh qua phía âm dù gradient riêng trục `x` ở `\theta_1` bằng 0.

Đây là biểu hiện trực tiếp của **overshoot** do momentum. Không thể kết luận thuật toán thất bại từ hai bước đầu; cần xem quỹ đạo dài hơn, learning rate, điều kiện ổn định và loss/metric trên toàn bộ thí nghiệm.

### 4.1. Đối chiếu với gradient descent

Gradient descent cùng `\eta=0.1`:

\[
\theta_1=(0,0.9),\qquad
\theta_2=(0,0.81).
\]

Trong ví dụ được chọn, gradient descent đứng ở `x=0` sau bước thứ nhất, còn heavy-ball bật sang `x=-0.9` ở bước thứ hai. Điều này cho thấy **momentum có thể gây dao động ngay khi SGD không momentum không dao động**, tùy độ cong và hyperparameter; không nên nói momentum luôn “ít dao động hơn” ở mọi trường hợp.

## 5. Nesterov momentum: lấy gradient ở điểm nhìn trước

### 5.1. Quy tắc Nesterov lookahead trực quan

Nesterov momentum (thường gọi là **Nesterov accelerated gradient**, NAG, trong các thiết lập phù hợp) khác heavy-ball ở **vị trí tính gradient**. Thay vì lấy gradient tại tham số hiện tại `\theta_t`, ta dự đoán vị trí sẽ tới nếu giữ quán tính cũ:

\[
\theta_t^{\mathrm{look}}=\theta_t+\mu v_t.
\]

Tiếp theo, gradient được tính tại điểm nhìn trước:

\[
\boxed{
g_t^{\mathrm{look}}=\nabla F(\theta_t+\mu v_t),
}
\]

\[
\boxed{
v_{t+1}=\mu v_t-\eta g_t^{\mathrm{look}},
\qquad
\theta_{t+1}=\theta_t+v_{t+1}.
}
\]

Ở đây ta dùng **gradient toàn tập** hoặc một gradient phù hợp với cách định nghĩa `F`. Với mini-batch, có thể lấy gradient của loss mini-batch tại vị trí lookahead; sự nhiễu và cách lấy mẫu sẽ ảnh hưởng quỹ đạo.

Điểm nhìn trước không có nghĩa “biết tương lai”. Thuật toán chỉ **tính vị trí dự đoán từ vận tốc đang lưu** rồi đánh giá độ dốc tại vị trí ấy.

```mermaid
flowchart TD
    A["θ hiện tại và vận tốc v"] --> B["Lookahead: θ + μv"]
    B --> C["Lấy gradient tại lookahead"]
    C --> D["Vận tốc mới: μv − ηg_look"]
    D --> E["θ mới = θ + vận tốc mới"]
    E --> A
```

### 5.2. Lý do lookahead có thể giúp

Khi vận tốc đang đưa tham số tới một vùng mà hướng gradient chuẩn bị đảo chiều, việc **đo gradient ở phía trước** có thể tạo lực điều chỉnh sớm hơn so với đợi tới vị trí hiện tại của bước sau. Trực giác này giải thích tại sao Nesterov thường được dùng để giảm một số kiểu overshoot và cải thiện tốc độ tối ưu khi tham số được điều chỉnh phù hợp.

Tuy nhiên, Nesterov **không** bảo đảm loss giảm đơn điệu ở mọi bước, không bảo đảm tốt hơn heavy-ball trong mọi bài toán không lồi, và không tự động tìm cực tiểu toàn cục của mạng nơ-ron sâu. Tính chất tăng tốc lý thuyết phụ thuộc các giả thiết như lồi, trơn, miền và lịch learning rate/động lượng được thiết kế thích hợp; không thể suy rộng chỉ từ tên thuật toán.

### 5.3. Tính bước 2 bằng Nesterov lookahead

Dùng lại hàm `F(x,y)=5x^2+\frac12y^2` và tham số ở mục 4.

Tại bước đầu, `v_0=0` nên điểm nhìn trước trùng `\theta_0`. Do đó:

\[
v_1=(-1,-0.1),\quad \theta_1=(0,0.9).
\]

Đầu bước thứ hai, dự đoán:

\[
\theta_1^{\mathrm{look}}
=\theta_1+0.9v_1
=(0,0.9)+(-0.9,-0.09)
=\boxed{(-0.9,0.81)}.
\]

Gradient tại lookahead:

\[
g_1^{\mathrm{look}}=(-9,0.81).
\]

Cập nhật vận tốc:

\[
v_2
=0.9(-1,-0.1)-0.1(-9,0.81)
=\boxed{(0,-0.171)}.
\]

Tham số mới:

\[
\boxed{\theta_2=(0,0.729)}.
\]

Loss:

\[
F(0,0.729)=\frac12(0.729)^2\approx0.26572.
\]

So sánh **ở bước 2**:

| Phương pháp | `\theta_2=(x,y)` | `F(\theta_2)` |
|---|---|---:|
| Gradient descent | `(0,0.81)` | `0.32805` |
| Heavy-ball momentum | `(-0.9,0.72)` | `4.3092` |
| Nesterov lookahead | `(0,0.729)` | `0.26572` |

Ở điểm này, gradient lookahead có thành phần `x=-9` đã **triệt tiêu quán tính `x` cũ**, tránh cú bật mạnh của heavy-ball. Đây là minh họa có chủ đích, **không phải bảng xếp hạng phổ quát** của ba thuật toán. Khi đổi hàm, khởi tạo, `\eta` hoặc `\mu`, kết quả có thể khác.

## 6. Nesterov trong PyTorch: phân biệt công thức và triển khai

Trong `torch.optim.SGD`, có thể bật `momentum` và `nesterov=True`:

```python
import torch

model = torch.nn.Linear(4, 2)

optimizer_heavy_ball = torch.optim.SGD(
    model.parameters(), lr=0.05, momentum=0.9
)

# Khi đổi sang Nesterov cho một thí nghiệm khác, phải tạo
# model và optimizer mới; không dùng hai optimizer đồng thời
# cập nhật cùng một model trong một vòng huấn luyện.
optimizer_nesterov = torch.optim.SGD(
    model.parameters(),
    lr=0.05,
    momentum=0.9,
    nesterov=True,
)
```

Đoạn trên chỉ **minh họa cấu hình**; hai optimizer tham chiếu cùng một mô hình nên không nên dùng chúng xen kẽ để so sánh. Khi thí nghiệm, hãy khởi tạo hai mô hình có tham số ban đầu giống nhau, mỗi mô hình có **optimizer riêng**.

### 6.1. Quy ước cập nhật thường dùng của `torch.optim.SGD`

Bỏ qua weight decay và đặt `dampening=0`, gọi `g_t=\nabla F(\theta_t)`, bộ nhớ gradient `b_t` được hình thành bởi:

\[
b_t=
\begin{cases}
g_t,&\text{bước đầu, khi chưa có momentum buffer},\\
\mu b_{t-1}+g_t,&\text{các bước tiếp theo}.
\end{cases}
\]

Với **momentum thường**, hướng đi là `d_t=b_t`. Với **Nesterov của `torch.optim.SGD`**, hướng được dùng là:

\[
\boxed{d_t=g_t+\mu b_t}.
\]

Cả hai cập nhật tham số theo:

\[
\boxed{\theta_{t+1}=\theta_t-\eta d_t}.
\]

Do đó cài đặt Nesterov trong PyTorch thường dùng **gradient tại tham số hiện tại**, sau đó kết hợp nó với momentum buffer để tạo một hướng cập nhật kiểu Nesterov. Nó **không phải đoạn mã trực tiếp di chuyển tham số tạm tới `\theta+\mu v`, gọi forward/backward tại đó, rồi hoàn tác việc di chuyển**.

Hai cách biểu diễn Nesterov có liên hệ qua cách chọn **tọa độ/trạng thái vận tốc và thứ tự cập nhật**, nhưng **không được giả định hai cách viết với cùng `\theta_0,\eta,\mu` luôn tạo ra cùng chuỗi tham số ở mọi bước**. Khi muốn so sánh chính xác với PyTorch, phải dùng quy tắc và trạng thái momentum buffer tương ứng của PyTorch.

Nếu sử dụng `weight_decay`, `dampening` hay một lịch learning rate, công thức triển khai có thêm yếu tố. `torch.optim.SGD` áp dụng weight decay theo cách cộng phần phạt vào gradient trước khi xử lý momentum; `dampening` làm thay đổi tích lũy buffer. Với Nesterov của PyTorch, cần momentum dương và dampening bằng 0 theo ràng buộc API. Đừng suy ra chính xác quỹ đạo bằng công thức lý tưởng đã bỏ các chi tiết đó.

### 6.2. Tại sao bước đầu của hai cách Nesterov có thể khác?

Với `v_0=0`, Nesterov **lookahead** lấy gradient tại `\theta_0` nên bước đầu là `-\eta g_0`.

Trong quy ước của `torch.optim.SGD` với `nesterov=True`, bước đầu bộ nhớ `b_0=g_0`; hướng cập nhật là `d_0=g_0+\mu b_0=(1+\mu)g_0`. Vì vậy bước đầu của tùy chọn Nesterov PyTorch có thể là:

\[
\theta_1=\theta_0-\eta(1+\mu)g_0,
\]

khác bước đầu của công thức lookahead ở mục 5 dù dùng cùng số `\eta,\mu`. Điều này là **khác biệt quy ước cài đặt**, không phải mâu thuẫn toán học; muốn so sánh hai thuật toán cụ thể phải ghi rõ biến thể.

### 6.3. Kiểm tra một bước PyTorch bằng số học

Đoạn sau dựng hàm bậc hai một chiều `F(w)=2w^2` nên `g(w)=4w` và đối chiếu trực tiếp công thức buffer của PyTorch. Nó cũng giúp người học tránh nhầm `nesterov=True` với công thức lookahead literal.

```python
import torch

def check_pytorch_sgd(nesterov):
    w = torch.nn.Parameter(torch.tensor([1.0], dtype=torch.float64))
    optimizer = torch.optim.SGD(
        [w], lr=0.05, momentum=0.9, nesterov=nesterov,
        dampening=0.0, weight_decay=0.0
    )

    # Bản mô phỏng chính xác quy ước buffer trong ví dụ này.
    manual_w = torch.tensor([1.0], dtype=torch.float64)
    buffer = None

    for _ in range(3):
        optimizer.zero_grad(set_to_none=True)
        loss = 2.0 * w.square().sum()
        loss.backward()
        optimizer.step()

        gradient = 4.0 * manual_w
        if buffer is None:
            buffer = gradient.clone()
        else:
            buffer = 0.9 * buffer + gradient

        direction = gradient + 0.9 * buffer if nesterov else buffer
        manual_w = manual_w - 0.05 * direction

        assert torch.allclose(w.detach(), manual_w, atol=1e-12)

    print("nesterov =", nesterov, "w =", w.detach().item())

check_pytorch_sgd(False)
check_pytorch_sgd(True)
```

Nếu bật weight decay hoặc thay đổi `dampening`, phải sửa công thức mô phỏng tương ứng. Trong học sâu thực tế, nên dùng trực tiếp optimizer framework, không tự mô phỏng công thức cập nhật ngoài ý muốn.

## 7. Hình dạng quỹ đạo tối ưu: đường đồng mức và độ cong

Với hàm bậc hai tổng quát:

\[
F(\theta)=\frac12\theta^\mathsf T H\theta,
\qquad H=H^\mathsf T\succ0,
\]

gradient là `\nabla F(\theta)=H\theta`. Nếu `H` có nhiều trị riêng rất khác nhau, những hướng riêng tương ứng có độ cong khác nhau, dẫn đến quỹ đạo “zigzag” hoặc chậm tiến dọc thung lũng.

Với bài toán hai chiều:

\[
H=\begin{bmatrix}10&0\\0&1\end{bmatrix},
\]

các đường đồng mức `F(x,y)=c` là ellipse:

\[
10x^2+y^2=2c.
\]

Trục `x` có độ cong cao và trục `y` có độ cong thấp; nếu `\eta` được chọn quá lớn so với độ cong `x`, gradient descent đã có thể dao động. Momentum tích lũy quán tính nên có thể giúp hoặc làm nặng thêm hiện tượng này tùy `\mu,\eta`.

### 7.1. Mã tạo quỹ đạo và vẽ biểu đồ

Đoạn Python sau sử dụng **NumPy và Matplotlib** chỉ để minh họa toán học; không cần huấn luyện một mạng nơ-ron. Ba phương pháp dùng cùng hàm, cùng vị trí đầu, cùng learning rate và cùng số bước. Ở đây “Nesterov” là **lookahead literal ở mục 5**, **không phải** `torch.optim.SGD(nesterov=True)`.

```python
import numpy as np
import matplotlib.pyplot as plt

def objective(point):
    x, y = point
    return 5.0 * x * x + 0.5 * y * y

def gradient(point):
    x, y = point
    return np.array([10.0 * x, y], dtype=np.float64)

def trajectory(method, steps=25, lr=0.1, momentum=0.9):
    point = np.array([1.0, 1.0], dtype=np.float64)
    velocity = np.zeros(2, dtype=np.float64)
    positions = [point.copy()]
    losses = [objective(point)]

    for _ in range(steps):
        if method == "gd":
            point = point - lr * gradient(point)

        elif method == "momentum":
            velocity = momentum * velocity - lr * gradient(point)
            point = point + velocity

        elif method == "nesterov_lookahead":
            lookahead = point + momentum * velocity
            velocity = momentum * velocity - lr * gradient(lookahead)
            point = point + velocity

        else:
            raise ValueError("Unknown method")

        positions.append(point.copy())
        losses.append(objective(point))

    return np.array(positions), np.array(losses)


methods = ("gd", "momentum", "nesterov_lookahead")
results = {name: trajectory(name) for name in methods}

# Kiểm tra bước 2 bằng phép tính tay ở mục 4–5.
assert np.allclose(results["gd"][0][2], [0.0, 0.81])
assert np.allclose(results["momentum"][0][2], [-0.9, 0.72])
assert np.allclose(results["nesterov_lookahead"][0][2], [0.0, 0.729])

plt.figure(figsize=(7, 5))
for name, (positions, losses) in results.items():
    plt.plot(positions[:, 0], positions[:, 1], marker="o", label=name)
plt.scatter([0], [0], marker="x", s=80, label="optimum")
plt.xlabel("x")
plt.ylabel("y")
plt.title("Optimization trajectories on an anisotropic quadratic")
plt.legend()
plt.grid(True)
plt.show()

plt.figure(figsize=(7, 4))
for name, (positions, losses) in results.items():
    plt.plot(losses, label=name)
plt.xlabel("Update step")
plt.ylabel("Objective F")
plt.yscale("log")
plt.title("Loss over update steps")
plt.legend()
plt.grid(True)
plt.show()
```

**Diễn giải biểu đồ:** hình quỹ đạo cho biết tham số đã di chuyển theo hướng nào và có vượt qua đáy hay không; đường loss cho biết giá trị mục tiêu tại mỗi bước. Có thể có trường hợp **loss tăng tạm thời rồi giảm**, và điều này không tự động đồng nghĩa huấn luyện thất bại.

**Thí nghiệm tiếp:** thử `\eta\in\{0.01,0.05,0.1,0.2\}` và `\mu\in\{0,0.5,0.9,0.99\}`. Ghi loss cuối, loss tốt nhất và số bước cần đạt một ngưỡng loss. Đừng chỉ chọn đường nhìn “đẹp” bằng mắt: định nghĩa metric trước rồi so sánh.

## 8. Động lực học trên hàm bậc hai: khi nào dao động?

### 8.1. Phân tích một hướng riêng

Với một chiều `F(q)=\frac12\lambda q^2`, `\lambda>0`, gradient là `\lambda q`. Heavy-ball có:

\[
v_{t+1}=\mu v_t-\eta\lambda q_t,
\qquad q_{t+1}=q_t+v_{t+1}.
\]

Vì `v_t=q_t-q_{t-1}` sau những bước đầu, ta thu được truy hồi:

\[
\boxed{
q_{t+1}=(1+\mu-\eta\lambda)q_t-\mu q_{t-1}.
}
\]

Phương trình đặc trưng:

\[
r^2-(1+\mu-\eta\lambda)r+\mu=0.
\]

Khi `0\le\mu<1` và `\lambda>0`, điều kiện cần và đủ cho **ổn định tiệm cận của truy hồi tuyến tính một chiều này** là:

\[
\boxed{0<\eta\lambda<2(1+\mu)}.
\]

Đây là kết luận trong trường hợp **hàm bậc hai một chiều, full-batch và hệ số không đổi**. Nó không phải bảo đảm hội tụ trên mọi mạng nơ-ron không lồi hoặc khi dữ liệu/gradient có nhiễu.

Để so sánh, gradient descent (`\mu=0`) yêu cầu `0<\eta\lambda<2` trong trường hợp này. Momentum có thể chịu được một khoảng `\eta\lambda` ổn định rộng hơn theo điều kiện tuyến tính trên, nhưng đồng thời có thể dao động và overshoot rõ rệt ngay trong vùng ổn định.

### 8.2. Điều kiện xuất hiện dao động suy giảm

Hai nghiệm của đa thức đặc trưng là:

\[
r_{\pm}=
\frac{1+\mu-\eta\lambda
\pm\sqrt{(1+\mu-\eta\lambda)^2-4\mu}}{2}.
\]

Nếu `(1+\mu-\eta\lambda)^2<4\mu` với `0<\mu<1`, hai nghiệm là cặp phức liên hợp có độ lớn `\sqrt\mu<1`. Khi đó có thành phần **dao động với biên độ giảm dần** trên hướng riêng đang xét.

Nếu nghiệm thực âm, quỹ đạo cũng có thể đổi dấu qua lại. Việc quan sát “răng cưa” không nhất thiết cho biết thuật toán đã mất ổn định; cần phân biệt dao động **giảm**, dao động **không giảm** và **phân kỳ**.

### 8.3. Tỷ số điều kiện của thung lũng

Với Hessian xác định dương có trị riêng nhỏ nhất `m>0` và lớn nhất `L`, tỷ số `\kappa=L/m` mô tả độ chênh lệch độ cong. `\kappa` lớn khiến một learning rate phù hợp với hướng cong lớn có thể tạo chuyển động chậm theo hướng cong nhỏ.

Các kết quả tăng tốc toán học của heavy-ball hoặc Nesterov trên một số lớp bài toán lồi sử dụng tham số thiết kế theo `m,L`. Không thể lấy bất kỳ giá trị `\mu=0.9` rồi tuyên bố đạt tốc độ tăng tốc lý thuyết. Trong mạng sâu, Hessian thường thay đổi theo vị trí, có thể có trị riêng âm và mini-batch gradient bị nhiễu; các điều kiện của chứng minh lồi có thể không còn đúng.

## 9. Momentum và Nesterov với mini-batch nhiễu

Trong SGD, `g_t` là gradient theo một batch `\mathcal B_t`, nên thường có thể viết khái niệm:

\[
g_t=\nabla F(\theta_t)+\varepsilon_t,
\]

với `\varepsilon_t` là nhiễu do lấy mẫu theo những điều kiện phù hợp. Momentum hoạt động như bộ lọc lịch sử gradient; nếu nhiễu giữa các bước ít tương quan và có trung bình gần 0, tích lũy có thể làm hướng vận tốc **ít nhảy thất thường** hơn gradient của riêng một batch.

Tuy nhiên:

- Nếu batch liên tiếp **có tương quan**, nhiễu cũng có thể tích lũy theo hướng sai.
- Với learning rate lớn, quán tính làm bước cập nhật quá mạnh, dễ tăng loss hoặc tạo NaN.
- Nếu phân phối dữ liệu hoặc objective thay đổi theo thời gian, vận tốc cũ có thể trở thành thông tin lạc hậu.
- Momentum lưu một buffer cho mỗi tham số; khi optimizer được tái tạo mà không khôi phục trạng thái, quỹ đạo tiếp tục có thể thay đổi dù trọng số mô hình giống nhau.

Không nên gọi momentum là “trung bình gradient không chệch” theo nghĩa mặc định: bộ nhớ `m_t=\sum\mu^{t-k}g_k` **không được chuẩn hóa thành tổng trọng số bằng 1**, và gradient được lấy tại **các giá trị tham số khác nhau**.

### 9.1. Batch size ảnh hưởng thế nào?

Batch nhỏ tạo nhiều cập nhật hơn mỗi epoch và thường có độ biến thiên gradient lớn hơn; batch lớn có thể tạo gradient mượt hơn nhưng tiêu thụ bộ nhớ lớn hơn. Do đó so sánh hai optimizer chỉ bằng “số epoch” có thể thiếu công bằng nếu batch size hoặc số lượt cập nhật khác nhau.

Một phép so sánh có kiểm soát nên ghi ít nhất:

- Số bước `optimizer.step()`.
- Số mẫu/token/pixel hợp lệ đã xử lý.
- Batch size hoặc effective batch size khi accumulation.
- Thời gian huấn luyện và bộ nhớ.
- Validation metric trên cùng tập dữ liệu và cùng lịch đánh giá.

## 10. Thực hành mạng nơ-ron: SGD thường, momentum và Nesterov

Ví dụ tiếp theo huấn luyện một MLP phân loại **XOR hai chiều** có nhiễu đầu vào: nhãn bằng 1 nếu tích hai tọa độ dương, ngược lại bằng 0. Bài toán không phân tách được hoàn hảo bằng một đường thẳng duy nhất; MLP có tầng ẩn phi tuyến phù hợp hơn mô hình tuyến tính.

Thí nghiệm so sánh:

1. `SGD` với `momentum=0`.
2. `SGD` với `momentum=0.9`.
3. `SGD` với `momentum=0.9, nesterov=True` theo **công thức triển khai của PyTorch**.

Ba nhánh có **cùng bộ dữ liệu**, **cùng khởi tạo tham số**, **cùng thứ tự batch và số bước** và bước đầu dùng **cùng learning rate để cô lập ảnh hưởng của momentum**. Sau đó có thể làm một vòng điều chỉnh learning rate riêng trên validation nếu muốn đánh giá hiệu năng tốt nhất có thể đạt của từng phương pháp.

### 10.1. Mã PyTorch tự chứa

Chương trình dùng `torch`, chạy CPU hoặc CUDA nếu có, không cần tải dữ liệu bên ngoài. Nó ghi train loss, validation loss và validation accuracy theo epoch, không dùng test trong lựa chọn cấu hình.

```python
import copy
import torch
from torch import nn
from torch.utils.data import TensorDataset, DataLoader


def make_xor(n_samples, seed):
    generator = torch.Generator().manual_seed(seed)
    features = 4.0 * torch.rand(
        (n_samples, 2), generator=generator
    ) - 2.0
    labels = (
        features[:, 0] * features[:, 1] > 0
    ).long()
    return TensorDataset(features.float(), labels)


class XORClassifier(nn.Module):
    def __init__(self):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(2, 32),
            nn.Tanh(),
            nn.Linear(32, 32),
            nn.Tanh(),
            nn.Linear(32, 2),
        )

    def forward(self, x):
        return self.net(x)  # logits (B, 2)


def evaluate(model, loader, device):
    model.eval()
    sum_loss, sum_correct, total = 0.0, 0, 0
    criterion = nn.CrossEntropyLoss(reduction="mean")

    with torch.inference_mode():
        for x, y in loader:
            x, y = x.to(device), y.to(device)
            logits = model(x)
            loss = criterion(logits, y)
            size = y.size(0)
            sum_loss += loss.item() * size
            sum_correct += (
                logits.argmax(dim=1) == y
            ).sum().item()
            total += size

    return sum_loss / total, sum_correct / total


def train_run(name, initial_state, train_dataset, valid_dataset,
              device, lr=0.03, epochs=40):
    model = XORClassifier().to(device)
    model.load_state_dict(copy.deepcopy(initial_state))

    if name == "sgd":
        optimizer = torch.optim.SGD(model.parameters(), lr=lr)
    elif name == "momentum":
        optimizer = torch.optim.SGD(
            model.parameters(), lr=lr, momentum=0.9
        )
    elif name == "nesterov":
        optimizer = torch.optim.SGD(
            model.parameters(), lr=lr, momentum=0.9,
            nesterov=True, dampening=0
        )
    else:
        raise ValueError("Unknown optimizer")

    train_loader = DataLoader(
        train_dataset, batch_size=64, shuffle=True,
        generator=torch.Generator().manual_seed(123),
        num_workers=0,
    )
    valid_loader = DataLoader(
        valid_dataset, batch_size=128, shuffle=False,
        num_workers=0,
    )
    criterion = nn.CrossEntropyLoss()
    history = []

    for epoch in range(1, epochs + 1):
        model.train()
        sum_train_loss, n_train = 0.0, 0

        for x, y in train_loader:
            x, y = x.to(device), y.to(device)

            optimizer.zero_grad(set_to_none=True)
            logits = model(x)
            loss = criterion(logits, y)
            loss.backward()
            optimizer.step()

            size = y.size(0)
            sum_train_loss += loss.item() * size
            n_train += size

        train_loss = sum_train_loss / n_train
        valid_loss, valid_acc = evaluate(
            model, valid_loader, device
        )
        history.append(
            (epoch, train_loss, valid_loss, valid_acc)
        )

    return history, model


def main():
    torch.manual_seed(2026)
    device = torch.device(
        "cuda" if torch.cuda.is_available() else "cpu"
    )

    train_dataset = make_xor(1024, seed=11)
    valid_dataset = make_xor(256, seed=12)

    # Tạo đúng một trạng thái khởi tạo để dùng chung.
    base_model = XORClassifier()
    initial_state = copy.deepcopy(base_model.state_dict())

    results = {}
    for name in ("sgd", "momentum", "nesterov"):
        history, model = train_run(
            name, initial_state,
            train_dataset, valid_dataset, device
        )
        results[name] = history
        best_epoch, train_loss, val_loss, val_acc = min(
            history, key=lambda row: row[2]
        )
        print(
            f"{name:8s}: best_epoch={best_epoch:2d}, "
            f"train_loss={train_loss:.4f}, "
            f"val_loss={val_loss:.4f}, val_acc={val_acc:.3f}"
        )

    # In những mốc giống nhau để đối chiếu quỹ đạo.
    for epoch_to_show in (1, 5, 10, 20, 40):
        print(f"\nEpoch {epoch_to_show}:")
        for name, history in results.items():
            _, tr_loss, vl_loss, acc = history[epoch_to_show - 1]
            print(
                f"  {name:8s} | train={tr_loss:.4f} "
                f"valid={vl_loss:.4f} accuracy={acc:.3f}"
            )


if __name__ == "__main__":
    main()
```

Trong mã trên, `valid_dataset` được tạo từ một seed dữ liệu khác với `train_dataset`, tránh dùng chính các điểm huấn luyện để đánh giá. Bởi mỗi lần `train_run` tạo một DataLoader mới với cùng generator seed, thứ tự batch được kiểm soát. Mô hình không có dropout nên không có nguồn ngẫu nhiên dropout giữa các nhánh; vẫn có thể có khác biệt kết quả giữa nền tảng tính toán.

**Lưu ý về cách đọc `train_loss`:** loss train được tích lũy khi trọng số **thay đổi qua từng batch**; validation loss được tính sau epoch trên một trạng thái cố định. Vì vậy hai loss không hoàn toàn là hai phép đo tại cùng bộ tham số. Khi so sánh ba optimizer, hãy tập trung vào **validation loss ở cùng số bước**, metric đầu ra, độ ổn định và tài nguyên.

### 10.2. Vẽ đường loss và đếm số bước

Có thể bổ sung mã biểu đồ **sau khi đã tạo `results`**:

```python
import matplotlib.pyplot as plt

for name, history in results.items():
    epochs = [row[0] for row in history]
    val_losses = [row[2] for row in history]
    plt.plot(epochs, val_losses, label=name)

plt.xlabel("Epoch")
plt.ylabel("Validation cross-entropy")
plt.legend()
plt.grid(True)
plt.show()
```

Với tập train có 1.024 mẫu và `batch_size=64`, mỗi epoch có `1024/64=16` cập nhật; 40 epoch tạo `640` lần gọi `optimizer.step()` cho mỗi nhánh. Con số này giúp so sánh cùng ngân sách bước cập nhật, thay vì chỉ dựa trên thời gian đồng hồ vốn phụ thuộc phần cứng.

Đường learning curve của các nhánh **không cần tuân theo một thứ tự cố định**. Nếu cùng learning rate, momentum có thể chạy quá nhanh hoặc gây dao động; để đánh giá thuật toán tốt nhất, nên thử lưới `lr` phù hợp trên validation cho từng cấu hình.

## 11. Cách thiết kế thí nghiệm công bằng

Hai câu hỏi khoa học khác nhau yêu cầu hai kiểu so sánh:

**Câu hỏi A — Chỉ thêm momentum thì đường đi đổi ra sao?** Giữ `\eta` giống nhau, khởi tạo giống nhau, cùng batch order, số bước, kiến trúc và loss. Tác động quan sát bao gồm cả **sự tăng độ lớn cập nhật hiệu dụng** do momentum; điều này là một phần của thay đổi thuật toán.

**Câu hỏi B — Khi được tuning công bằng, optimizer nào tốt hơn cho tác vụ này?** Cho mỗi optimizer một ngân sách tìm learning rate/hệ số momentum phù hợp, áp dụng cùng cách chọn checkpoint, cùng tập validation, số seed và giới hạn chi phí. Không ép tất cả dùng một `\eta` nếu giá trị tốt nhất của mỗi phương pháp khác nhau.

| Yếu tố | Cần giữ hoặc ghi rõ | Lý do |
|---|---|---|
| Train/validation/test | Cùng split và quy tắc tiền xử lý | Không tạo lợi thế dữ liệu |
| Khởi tạo | Cùng `state_dict()` ban đầu cho các nhánh | Cô lập tác động optimizer |
| Thứ tự batch | Cùng seed của DataLoader hoặc kế hoạch sampler | Giảm nhiễu do dữ liệu |
| Loss và reduction | Cùng công thức loss, trọng số, mask | So sánh cùng objective |
| Learning rate và momentum | Cố định cho ablation; tuning công bằng cho benchmark | Không nhầm thuật toán với hyperparameter |
| Batch size và budget | Cùng số bước, số mẫu đã xử lý | Tránh ưu tiên nhánh cập nhật nhiều hơn |
| Gradient clipping | Cùng quy tắc nếu sử dụng | Clipping thay đổi hướng hoặc độ lớn cập nhật |
| Validation metric | Cùng cách đo và thời điểm đánh giá | Có cơ sở chọn checkpoint |
| Seed và tài nguyên | Nhiều seed; ghi thời gian, phần cứng, precision | Đo độ ổn định và chi phí |
| Test | Chỉ đánh giá cấu hình cuối đã chọn | Tránh thiên lệch do chọn theo test |

### 11.1. Không suy luận từ một đồ thị duy nhất

Nếu Nesterov đạt validation loss thấp hơn tại epoch 5 nhưng heavy-ball tốt hơn tại epoch 40, kết luận “Nesterov nhanh hơn” phụ thuộc **mốc so sánh** và ngân sách. Có thể báo:

- Số bước để đạt một validation loss mục tiêu đã định trước.
- Validation loss tốt nhất trong cùng số bước.
- Trung bình, độ lệch chuẩn qua nhiều seed.
- Accuracy/F1/MAE hoặc metric tác vụ và chi phí huấn luyện.
- Số lần loss tăng mạnh, gradient quá lớn hoặc train bị NaN.

Nên ưu tiên các khoảng tin cậy hoặc ít nhất báo độ phân tán, nhất là khi các mạng có khởi tạo nhạy cảm hoặc tập validation nhỏ.

## 12. Tương tác với các kỹ thuật huấn luyện khác

### 12.1. Learning-rate scheduler

Với momentum, learning rate không chỉ quyết định kích thước cập nhật của gradient mới mà còn tương tác với **động lượng được tích lũy**. Khi giảm learning rate đột ngột, vận tốc theo một số quy ước có thể vẫn giữ ảnh hưởng từ những bước trước. Trong PyTorch `torch.optim.SGD`, buffer lưu gradient trước khi nhân learning rate ở bước cập nhật; khi learning rate thay đổi, cách phản ứng có thể khác quy ước `v_{t+1}=\mu v_t-\eta_tg_t` với vận tốc lưu trực tiếp bước đã nhân `\eta_t`.

Có thể thử scheduler cosine, step decay hoặc warmup theo validation và ngân sách tính toán. Nếu so sánh optimizer, phải ghi lịch learning rate chứ không chỉ giá trị `lr` ban đầu.

### 12.2. Weight decay

Weight decay thường được dùng để điều chuẩn tham số. Với SGD PyTorch theo cách thông dụng, `weight_decay` đóng góp phần `\lambda\theta` vào gradient được xử lý bởi momentum. Điều đó **không giống hệt** mọi cách cập nhật weight decay tách rời `\theta\leftarrow(1-\eta\lambda)\theta`, nhất là khi dùng momentum hoặc các optimizer khác.

Bởi vậy phải ghi chính xác `weight_decay` và kiểu optimizer khi tái lập hoặc so sánh thí nghiệm. Không gán chất lượng validation tốt hơn cho momentum nếu một nhánh dùng weight decay khác.

### 12.3. Gradient clipping

Với gradient lớn, có thể giới hạn chuẩn gradient **trước** `optimizer.step()`:

```python
optimizer.zero_grad(set_to_none=True)
logits = model(inputs)
loss = criterion(logits, targets)
loss.backward()

gradient_norm = torch.nn.utils.clip_grad_norm_(
    model.parameters(), max_norm=1.0
)
optimizer.step()
```

Clipping giới hạn norm gradient được đưa vào quá trình cập nhật. Momentum buffer cũ vẫn có thể chứa giá trị đáng kể; clipping **không bảo đảm bước tham số** nhỏ tuyệt đối và không sửa công thức loss/gradient sai. Khi dùng mixed precision và gradient scaling, phải unscale gradient đúng cách trước khi clipping.

### 12.4. Gradient accumulation

Nếu tích lũy `K` micro-batch trước một lần `optimizer.step()`, momentum buffer thường được cập nhật **một lần cho mỗi optimizer step**, không phải tự động `K` lần. Thay batch size hoặc số bước tích lũy làm thay đổi nhịp cập nhật buffer.

Với các micro-batch có kích thước bằng nhau và loss mean nhất quán, có thể backward `loss/K` cho mỗi micro-batch, rồi `step()` một lần. Nếu số mẫu/token hợp lệ khác nhau, cần chuẩn hóa theo tổng mẫu/token hợp lệ thay vì chia đều cho `K` một cách máy móc.

### 12.5. BatchNorm, dropout và augmentation

BatchNorm phụ thuộc thống kê batch trong chế độ train; dropout và augmentation tạo ngẫu nhiên trong dữ liệu/phép tính. Vì thế ngay cả khi cùng batch order, hai lần chạy có thể đi qua các gradient khác nhau nếu nguồn ngẫu nhiên không được kiểm soát. Điều này không phải lỗi momentum.

Đối với dữ liệu có cấu trúc như chuỗi thời gian hoặc đồ thị, cách lấy batch còn ảnh hưởng mạnh tới gradient vì có phụ thuộc thời gian hoặc cạnh. Thiết kế split, masking và reduction phù hợp vẫn là ưu tiên trước khi tuning optimizer.

## 13. Momentum không đồng nghĩa tìm được nghiệm toàn cục

Phần lớn objective của mạng nơ-ron sâu là **không lồi theo toàn bộ tham số**. Gradient có thể bằng 0 tại cực tiểu địa phương, điểm yên ngựa hoặc vùng phẳng. Momentum và Nesterov thay đổi **quỹ đạo tối ưu**, không làm cho bài toán bất kỳ trở thành lồi và không tự bảo đảm đạt nghiệm toàn cục.

Trên các hàm **lồi trơn**, có những phiên bản Nesterov với lịch hệ số cụ thể đạt bảo đảm hội tụ tăng tốc. Trên các hàm **không lồi**, ta có thể có kết quả lý thuyết về giảm norm gradient hoặc tính ổn định trong những điều kiện nhất định, nhưng không thể suy rộng thành “Nesterov luôn tốt hơn SGD” cho mọi CNN, Transformer hay GNN.

Một lưu ý thực nghiệm: **train loss thấp không đồng nghĩa validation/test tốt**. Quỹ đạo do momentum tạo ra có thể đi tới một vùng tham số có loss train thấp nhưng khả năng tổng quát hóa kém hơn vùng được phương pháp khác tìm thấy. Đánh giá cần tách biệt **tốc độ tối ưu hóa**, **chất lượng biểu diễn**, **metric ngoài mẫu** và **chi phí tính toán**.

## 14. Ứng dụng theo từng loại mạng và dữ liệu

| Bối cảnh | Vấn đề liên quan đến momentum | Cách quan sát thích hợp |
|---|---|---|
| CNN phân loại ảnh | Gradient các tầng tích chập và tầng phân loại có scale khác nhau; augmentation làm gradient biến thiên | Train/validation loss, accuracy, gradient norm theo tầng |
| Mô hình âm thanh | Độ dài clip và số frame hợp lệ thay đổi; batch có mask | Chuẩn hóa loss theo đơn vị hợp lệ, kiểm tra norm/độ nhiễu gradient |
| Transformer cho văn bản | Tập tham số lớn, learning-rate schedule và batch size có tác động mạnh | Loss/token, perplexity hoặc task metric; ghi lịch LR và số token |
| RNN và chuỗi thời gian | Gradient có thể nổ/biến mất theo độ dài chuỗi; dữ liệu có tự tương quan | Norm gradient, clipping, metric theo horizon, split theo thời gian |
| GNN cho đồ thị | Batch/subgraph sampling tạo gradient phụ thuộc cấu trúc và nhiễu lấy mẫu | Loss theo nút/cạnh hợp lệ, metric trên split đồ thị phù hợp |
| Học biểu diễn đa phương thức | Contrastive loss phụ thuộc số candidate/negative và batch composition | Retrieval metric, loss, số cặp hợp lệ, độ ổn định qua seed |

Các nguyên tắc chung vẫn giữ: cùng objective, cùng cách tính gradient, cùng số bước và cách đánh giá; chỉ thay thuật toán tối ưu nếu muốn cô lập hiệu ứng của thuật toán.

## 15. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Loss dao động mạnh sau khi bật momentum | `\eta` và `\mu` kết hợp tạo quán tính quá lớn | Giảm `\eta`, thử `\mu` thấp hơn, xem gradient và bước cập nhật |
| Nesterov PyTorch không khớp code lookahead tự viết | Khác quy ước cập nhật/trạng thái buffer | Đối chiếu mục 5 và 6, nhất là bước đầu |
| Mô hình “vọt qua” vùng loss thấp | Overshoot do vận tốc cũ | Theo dõi quỹ đạo, norm bước cập nhật và LR |
| So sánh hai optimizer nhưng kết luận không ổn định | Khởi tạo, batch order, augmentation hoặc budget không giống | Cố định seed/split, lặp nhiều lần, báo độ phân tán |
| Tiếp tục checkpoint nhưng đường train đổi hẳn | Chỉ tải trọng số, không tải trạng thái optimizer/scheduler | Lưu và khôi phục `optimizer.state_dict()`, scheduler state |
| NaN/Inf sau một số bước | Gradient lớn, learning rate cao, loss không ổn định | Kiểm tra `torch.isfinite`, norm gradient, công thức loss |
| Cập nhật mô hình không xảy ra | Quên `backward`, `step`, gradient bị detach hoặc không học được | Xem `parameter.grad` và chênh trọng số sau step |
| Gradient tích lũy ngoài ý muốn | Không gọi `zero_grad()` đúng thời điểm | Xóa gradient trước mỗi bước, trừ khi chủ đích accumulation |
| Momentum buffer “lạ” khi chuyển mô hình sang optimizer khác | Giữ hoặc tải nhầm trạng thái optimizer | Tạo optimizer mới hoặc kiểm tra state trước khi khôi phục |
| Validation tệ dù train loss giảm | Overfitting, dữ liệu khác phân phối, metric không phù hợp | Báo validation loss/metric, kiểm tra split và tiền xử lý |

Trong debug, nên bắt đầu bằng một mô hình nhỏ và một batch: xác nhận logits đúng shape, loss hữu hạn, gradient khác `None`, optimizer nhận đúng `model.parameters()` và bước cập nhật thực sự thay đổi tham số. Sau đó tăng số bước và kiểm tra quỹ đạo.

## 16. Bài tập tự luyện

### Bài 1 — Tính hai bước heavy-ball

Cho `F(w)=\frac12w^2`, `w_0=2`, `v_0=0`, `\eta=0.2` và `\mu=0.5`. Dùng:

\[
v_{t+1}=\mu v_t-\eta F'(w_t),\qquad
w_{t+1}=w_t+v_{t+1}.
\]

Tính `v_1,w_1,v_2,w_2`.

<details>
<summary>Đáp án đối chiếu bài 1</summary>

`F'(w)=w`. Bước đầu: `v_1=0.5\cdot0-0.2\cdot2=-0.4`, `w_1=2-0.4=1.6`. Bước hai: `v_2=0.5(-0.4)-0.2(1.6)=-0.2-0.32=-0.52`, `w_2=1.6-0.52=1.08`.

</details>

### Bài 2 — Tính Nesterov lookahead

Giữ dữ kiện bài 1 nhưng dùng:

\[
g_t^{\mathrm{look}}=F'(w_t+\mu v_t),\quad
v_{t+1}=\mu v_t-\eta g_t^{\mathrm{look}}.
\]

Tính `w_1,w_2` và so sánh bước 2 với heavy-ball.

<details>
<summary>Đáp án đối chiếu bài 2</summary>

Bước đầu giống heavy-ball: `v_1=-0.4,w_1=1.6`. Lookahead ở bước 2: `w_1+\mu v_1=1.6-0.2=1.4`, nên `v_2=0.5(-0.4)-0.2(1.4)=-0.48` và `w_2=1.12`. Heavy-ball cho `w_2=1.08`. Trong ví dụ này heavy-ball gần 0 hơn tại bước 2; Nesterov không phải lúc nào cũng vượt trội trên mọi mốc.

</details>

### Bài 3 — Tại sao momentum có thể làm loss tăng?

Dùng hàm `F(x,y)=5x^2+\frac12y^2` với `\theta_0=(1,1)`, `\eta=0.1` và `\mu=0.9`. Giải thích tại sao heavy-ball cho loss tăng từ `0.405` ở bước 1 lên `4.3092` ở bước 2 dù gradient theo `x` tại bước 1 bằng 0.

<details>
<summary>Đáp án đối chiếu bài 3</summary>

Vận tốc còn lưu `v_{1,x}=-1` từ bước đầu. Vì `g_{1,x}=0`, vận tốc trục `x` ở bước sau vẫn là `v_{2,x}=0.9(-1)=-0.9` và `x_2=-0.9`. Phần loss do `x` là `5(0.9^2)=4.05`, gây overshoot. Gradient bằng 0 ở một trục tại một thời điểm không làm vận tốc của momentum tự mất ngay.

</details>

### Bài 4 — Bộ nhớ gradient và hệ số hiệu dụng

Với `m_{t+1}=0.8m_t+g`, `m_0=0`, giả sử `g` là hằng số. Viết `m_1,m_2,m_3` theo `g`, tìm giới hạn `m_\infty` và giải thích vì sao không thể coi `\eta/(1-\mu)` là learning rate đúng cho mọi quỹ đạo.

<details>
<summary>Đáp án đối chiếu bài 4</summary>

`m_1=g`, `m_2=1.8g`, `m_3=2.44g`. Giới hạn là `g/(1-0.8)=5g`. Công thức này giả định gradient không thay đổi; trong tối ưu thực, gradient phụ thuộc tham số, batch và độ cong nên không thể coi hiệu ứng momentum luôn tương đương thay SGD bằng learning rate `5\eta`.

</details>

### Bài 5 — Điều kiện ổn định trên hàm bậc hai

Cho `F(q)=\frac12\lambda q^2`, `\lambda=10`, `\mu=0.9`. Theo điều kiện tuyến tính của heavy-ball, khoảng learning rate `\eta>0` nào cho ổn định tiệm cận? Với SGD không momentum, khoảng tương ứng là gì?

<details>
<summary>Đáp án đối chiếu bài 5</summary>

Heavy-ball: `0<10\eta<2(1+0.9)=3.8`, nên `0<\eta<0.38`. SGD không momentum: `0<10\eta<2`, nên `0<\eta<0.2`. Các khoảng này đúng cho truy hồi một chiều của hàm bậc hai, không phải lời khuyên dùng `\eta=0.38` cho mạng sâu.

</details>

### Bài 6 — Phân biệt hai kiểu Nesterov

Một người học triển khai `g=\nabla F(\theta+\mu v)`, `v\leftarrow\mu v-\eta g`; người khác dùng `torch.optim.SGD(momentum=0.9,nesterov=True)` và quan sát tham số khác nhau sau bước đầu dù cùng `\theta_0` và `\eta`. Điều đó có chứng minh PyTorch sai không?

<details>
<summary>Đáp án đối chiếu bài 6</summary>

Không. Cách đầu là lookahead literal với `v_0=0` nên bước đầu `-\eta g_0`. Trong quy ước PyTorch khi chưa có momentum buffer, buffer khởi tạo bằng `g_0` và hướng Nesterov `g_0+\mu g_0=(1+\mu)g_0`; bước đầu khác nhau. Muốn khẳng định hai cách tương đương cần định nghĩa phép đổi biến/trạng thái, khởi tạo và chi tiết cập nhật, không so sánh máy móc từng `\theta_t` theo cùng tên thuật toán.

</details>

### Bài 7 — Thiết kế một phép so sánh công bằng

Một thí nghiệm CNN so sánh SGD thường batch size 128 trong 20 epoch với momentum batch size 32 trong 50 epoch, rồi kết luận momentum tốt hơn vì đạt test accuracy cao hơn. Hãy chỉ ra ít nhất ba biến gây nhiễu và đề xuất giao thức khác.

<details>
<summary>Gợi ý đối chiếu bài 7</summary>

Batch size, số lần cập nhật và số mẫu đã xử lý khác nhau; độ nhiễu gradient và chi phí tính toán cũng khác. Ngoài ra dùng test để chọn phương án có thể gây lệch đánh giá. Cần cố định split, kiến trúc, khởi tạo, augmentation, batch size và số bước cho ablation; nếu benchmark năng lực tối ưu, cho mỗi thuật toán tuning learning rate/momentum bằng validation với cùng budget. Lặp seed, báo validation metric và chi phí; chỉ đánh giá cấu hình đã chốt trên test.

</details>

### Bài 8 — Checkpoint và momentum buffer

Sau 30 epoch, một mô hình được lưu lại rồi tiếp tục huấn luyện bằng SGD với momentum. Lần tiếp tục chỉ tải `model.state_dict()` mà không tải `optimizer.state_dict()`. Tại sao quỹ đạo có thể không khớp lần huấn luyện liền mạch?

<details>
<summary>Đáp án đối chiếu bài 8</summary>

Momentum buffer, trạng thái scheduler và có thể cả trạng thái bộ sinh ngẫu nhiên không được khôi phục. Mô hình có cùng trọng số nhưng bước cập nhật kế tiếp phụ thuộc quán tính lịch sử đã mất; batch order cũng có thể thay đổi. Muốn tái lập phép tiếp tục cần lưu/khôi phục model, optimizer, scheduler, trạng thái RNG và tiến độ dữ liệu theo thiết kế chạy.

</details>

### Bài 9 — Momentum và khả năng tổng quát hóa

Hai mô hình Transformer cùng kiến trúc có train loss gần bằng nhau; mô hình dùng Nesterov đạt validation loss thấp hơn nhưng mất nhiều thời gian huấn luyện hơn. Có đủ căn cứ tuyên bố Nesterov là tối ưu nhất không? Cần báo thêm gì?

<details>
<summary>Gợi ý đối chiếu bài 9</summary>

Chưa đủ để tuyên bố tối ưu nhất. Cần chỉ rõ số bước, lượng token, lịch learning rate, batch size, tuning budget, seed, thời gian và bộ nhớ; báo trung bình/độ phân tán validation metric, metric ứng dụng (ví dụ perplexity hoặc điểm tác vụ) và test theo giao thức phù hợp. Kết luận có thể là Nesterov đạt validation loss tốt hơn **trong cấu hình đã thử**, đánh đổi thời gian cao hơn, thay vì tốt hơn mọi phương pháp.

</details>

## 17. Checklist khi triển khai và báo cáo

- [ ] Ghi rõ đang dùng SGD, heavy-ball hay Nesterov; nếu dùng PyTorch, nêu `nesterov=True/False` và các tham số tương ứng.
- [ ] Xác định `\eta`, `\mu`, weight decay, dampening, scheduler, batch size và số bước thực tế.
- [ ] Xác nhận gradient được tính cho **đúng loss** và reduction, không vô tình thay đổi objective giữa các nhánh.
- [ ] Xóa gradient đúng lúc, gọi `backward()` và `optimizer.step()` theo thứ tự.
- [ ] Đối với Nesterov tự cài, làm rõ gradient tại `\theta+\mu v` hay tổ hợp `g+\mu b`, cũng như cách khởi tạo buffer.
- [ ] Đối chiếu quỹ đạo trên một hàm bậc hai nhỏ trước khi thử mạng lớn.
- [ ] Theo dõi loss, norm gradient, norm bước cập nhật, số lần overshoot/NaN và validation metric.
- [ ] Giữ split, khởi tạo, batch order, số bước và tiền xử lý đồng nhất khi làm ablation.
- [ ] Nếu benchmark optimizer tốt nhất, tuning riêng từng phương pháp bằng validation với ngân sách công bằng.
- [ ] Khi khôi phục checkpoint, lưu và nạp cả trạng thái optimizer, scheduler và ngẫu nhiên khi cần.
- [ ] Không dùng test để liên tục chọn optimizer, learning rate hoặc checkpoint.
- [ ] Phân biệt tốc độ tối ưu loss huấn luyện, khả năng tổng quát hóa và chi phí tài nguyên.

## 18. Tổng kết

**Momentum cổ điển** cộng dồn gradient qua nhiều bước để duy trì chuyển động theo hướng nhất quán, nhờ đó có thể tăng tiến độ trên những hướng gradient ổn định nhưng cũng có thể **overshoot** hoặc gây dao động. **Nesterov lookahead** tính gradient tại vị trí dự đoán `\theta+\mu v` để điều chỉnh sớm hơn một phần quán tính; trong **PyTorch SGD**, tùy chọn Nesterov được triển khai bằng cách kết hợp gradient hiện tại với momentum buffer, nên phải phân biệt quy ước cập nhật khi đối chiếu từng bước.

Khi xây dựng hệ thống **AI_DEEP_LEARNING**, không có một giá trị momentum hay một biến thể Nesterov luôn tối ưu cho mọi ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị. Cách tiếp cận đáng tin cậy là **kiểm tra toán học trên bài toán đơn giản, so sánh thực nghiệm có kiểm soát và đánh giá ngoài mẫu**, đồng thời báo đầy đủ learning rate, lịch cập nhật, batch size, seed và tài nguyên. Hiểu quỹ đạo tối ưu giúp người học chẩn đoán việc mạng học chậm, dao động hoặc mất ổn định trước khi thay đổi kiến trúc hay phương pháp học biểu diễn.
