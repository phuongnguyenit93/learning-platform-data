# So sánh sigmoid, tanh, ReLU, Leaky ReLU, GELU và SiLU

**Hàm kích hoạt (activation function)** là một phần quan trọng của mạng nơ-ron: nó biến đổi đầu ra của một phép tuyến tính, cho phép mạng biểu diễn những quan hệ phi tuyến. Chọn hàm kích hoạt ảnh hưởng đến luồng gradient, phân bố giá trị giữa các lớp, tốc độ huấn luyện, khả năng biểu diễn và chi phí tính toán. Không có một hàm nào luôn tốt nhất trên mọi tập dữ liệu hay kiến trúc.

Bài thuộc chương **Kích hoạt và khởi tạo** của module **AI_DEEP_LEARNING**, hướng tới thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, cũng như so sánh kiến trúc và phương pháp tối ưu bằng thực nghiệm. Ta sẽ đi từ công thức, đồ thị hàm, đạo hàm và các cơ chế gây khó tối ưu đến lựa chọn khởi tạo trọng số, ví dụ PyTorch và cách thiết kế thí nghiệm công bằng.

Sau bài này, người học có thể:

1. Giải thích và tính giá trị/đạo hàm của **sigmoid, tanh, ReLU, Leaky ReLU, GELU và SiLU**.
2. Phân biệt **bão hòa**, **gradient nhỏ**, **ReLU chết** và hiện tượng đầu ra có hoặc không có trung bình gần 0.
3. Chọn hàm kích hoạt cho **lớp ẩn**, **đầu ra** và các **cổng điều khiển** dựa trên ý nghĩa bài toán.
4. Ghép lựa chọn hàm kích hoạt với **khởi tạo Xavier/Glorot hoặc He/Kaiming** ở mức phù hợp.
5. Thiết kế phép so sánh bằng số đo thay vì khẳng định “GELU tốt hơn ReLU” chỉ từ tên gọi.

## 1. Vì sao cần hàm kích hoạt?

Một lớp tuyến tính/affine nhận đầu vào \(x\) và cho:

\[
z=Wx+b,\qquad h=f(z).
\]

Nếu mọi lớp chỉ tính \(Wx+b\) và **không có hàm kích hoạt phi tuyến**, phép hợp thành của nhiều lớp affine vẫn là **một phép affine**:

\[
W_2(W_1x+b_1)+b_2
=\underbrace{W_2W_1}_{W'}x+\underbrace{(W_2b_1+b_2)}_{b'}.
\]

Vì vậy, thêm nhiều lớp tuyến tính liên tiếp không tự làm mạng học được ranh giới quyết định phi tuyến. Các hàm sigmoid, tanh, ReLU, Leaky ReLU, GELU và SiLU đều đưa vào **tính phi tuyến**, nhưng có những đặc điểm đạo hàm khác nhau.

Khi truyền ngược (backpropagation), theo quy tắc dây chuyền:

\[
\frac{\partial L}{\partial z}
=\frac{\partial L}{\partial h}\odot f'(z).
\]

Hệ số \(f'(z)\) quyết định mức gradient đi qua lớp kích hoạt. Nếu nhiều lớp liên tiếp có đạo hàm gần 0 trên đường truyền, gradient có thể suy giảm rất mạnh. Tuy nhiên, độ lớn gradient của mạng còn phụ thuộc trọng số, chuẩn hóa, kết nối tắt, loss và dữ liệu; **không thể suy ra toàn bộ hiện tượng vanishing/exploding gradient chỉ từ một hàm kích hoạt**.

~~~mermaid
flowchart LR
    X["Đầu vào x"] --> Z["Biến đổi affine: z = Wx + b"]
    Z --> A["Kích hoạt: h = f(z)"]
    A --> N["Lớp tiếp theo"]
    N --> L["Loss"]
    L -. "Gradient đi ngược" .-> A
    A -. "Nhân với f'(z)" .-> Z
~~~

Hai câu hỏi chính khi so sánh là **hàm biến đổi giá trị đầu vào ra sao** và **gradient truyền qua nó ra sao**.

## 2. Sigmoid: nén giá trị về khoảng (0, 1)

Hàm sigmoid (logistic sigmoid) được định nghĩa:

\[
\sigma(x)=\frac{1}{1+e^{-x}}.
\]

Đạo hàm:

\[
\sigma'(x)=\sigma(x)\bigl(1-\sigma(x)\bigr).
\]

**Đặc điểm:**

- Giá trị nằm trong **(0, 1)**, có \(\sigma(0)=0.5\), \(\sigma(-x)=1-\sigma(x)\).
- Đạo hàm lớn nhất bằng **0.25** tại \(x=0\); khi \(|x|\) rất lớn, đạo hàm tiến về **0**.
- Đầu ra luôn dương và **không được căn giữa 0**, nên có thể không thuận lợi cho một số cơ chế tối ưu của lớp ẩn.
- Phù hợp khi cần một đại lượng có ý nghĩa như **xác suất nhị phân** hoặc **hệ số cổng** nằm trong (0, 1).

**Bão hòa (saturation)** là vùng mà đầu ra gần một biên và đạo hàm rất nhỏ. Ví dụ, \(\sigma(6)\) gần 1 và \(\sigma(-6)\) gần 0; điều chỉnh đầu vào thêm một chút hầu như không đổi đầu ra. Với mạng sâu chỉ dùng sigmoid, việc nhân nhiều đạo hàm nhỏ làm gradient dễ suy giảm.

Không vì thế mà sigmoid “lỗi thời” hay vô dụng: nó vẫn rất quan trọng trong **gating** của LSTM/GRU và trong diễn giải xác suất nhị phân ở lúc suy luận.

**Lưu ý khi huấn luyện phân loại nhị phân trong PyTorch:** thường nên cho head trả **logit chưa qua sigmoid**, rồi dùng **BCEWithLogitsLoss**; hàm loss tích hợp phép biến đổi sigmoid theo cách ổn định số. Chỉ áp sigmoid khi cần xác suất để hiển thị hoặc ra quyết định. Nếu dùng **BCELoss** với xác suất, giao diện và độ ổn định số khác.

## 3. Tanh: đối xứng quanh 0 nhưng vẫn bão hòa

Hàm hyperbolic tangent:

\[
\tanh(x)=\frac{e^x-e^{-x}}{e^x+e^{-x}}
=2\sigma(2x)-1.
\]

Đạo hàm:

\[
\frac{d\,\tanh(x)}{dx}=1-\tanh^2(x).
\]

**Đặc điểm:**

- Giá trị nằm trong **(-1, 1)**, \(\tanh(0)=0\), hàm **lẻ**: \(\tanh(-x)=-\tanh(x)\).
- Đạo hàm tại 0 là **1**, lớn hơn đạo hàm cực đại của sigmoid.
- Đầu ra có tính **đối xứng theo dấu**, thuận lợi hơn sigmoid khi các giá trị lớp ẩn được phân bố quanh 0.
- Vẫn bão hòa khi \(x\) lớn về độ lớn: đầu ra gần -1 hoặc 1, đạo hàm gần 0.

Trong các mạng truyền thẳng trước đây, tanh thường được dùng thay sigmoid để biểu diễn lớp ẩn quanh 0. Trong kiến trúc RNN/LSTM, tanh tiếp tục là lựa chọn hữu ích cho **trạng thái ứng viên** hoặc **nén trạng thái** có biên, song **không bảo đảm** loại bỏ vanishing gradient. Những kết nối cổng, chuẩn hóa, khởi tạo và kiến trúc bộ nhớ cũng đóng vai trò quyết định.

Nếu nhãn hồi quy bị giới hạn trong **[-1, 1]**, tanh có thể hợp lý tại đầu ra, nhưng phải hiểu rằng **giá trị \(\pm1\)** chỉ đạt tiệm cận khi đầu vào hữu hạn và đạo hàm sẽ rất nhỏ gần biên. Với hồi quy không giới hạn, đầu ra tuyến tính thường hợp lý hơn.

## 4. ReLU: đơn giản, hiệu quả và có nguy cơ “chết”

Rectified Linear Unit:

\[
\operatorname{ReLU}(x)=\max(0,x)
=\begin{cases}0,&x<0,\\x,&x\ge0.\end{cases}
\]

Đạo hàm theo từng miền:

\[
f'(x)=\begin{cases}
0,&x<0,\\
1,&x>0.
\end{cases}
\]

Tại **\(x=0\)**, đạo hàm toán học không xác định; framework chọn một giá trị subgradient theo quy ước, chẳng hạn **PyTorch dùng 0**.

**Ưu điểm:**

- Tính toán rất đơn giản, dễ thực thi hiệu quả và hỗ trợ tốt trên nhiều phần cứng.
- Khi \(x>0\), đạo hàm bằng **1** nên không tạo thêm suy giảm gradient từ chính ReLU trên nhánh hoạt động.
- Đầu ra đúng **0** ở miền âm, tạo một dạng **thưa (sparsity)** trong activation.
- Là một **baseline mạnh** cho MLP, CNN và nhiều mô hình truyền thẳng.

**Hạn chế:**

- Với \(x<0\), gradient qua ReLU bằng 0. Nếu neuron luôn nhận đầu vào âm trên những mẫu nó gặp, nó có thể không cập nhật được trọng số qua nhánh này.
- Đầu ra không âm và không bị chặn trên, nên phải theo dõi thang activation và khởi tạo.
- Hàm liên tục nhưng có **điểm gãy** tại 0.

Hiện tượng **“dead ReLU”** xảy ra khi một neuron cho đầu ra 0 trên hầu hết hoặc toàn bộ dữ liệu phù hợp trong quá trình học, khiến gradient qua nhánh kích hoạt này gần như hoặc đúng bằng 0. Ví dụ, trọng số/bias đẩy \(z=Wx+b\) luôn âm; cập nhật qua neuron đó sẽ khó phục hồi. Nó không đồng nghĩa với việc **mọi giá trị 0** của ReLU đều là lỗi: số 0 trên một phần mẫu là đặc điểm thiết kế bình thường.

Các yếu tố có thể làm rủi ro tăng: learning rate quá lớn, bias/khởi tạo không phù hợp, phân bố đầu vào lệch hoặc activation liên tục rơi vào miền âm. Kiểm tra tỷ lệ activation bằng 0 và gradient theo lớp sẽ hữu ích hơn việc dựa vào một loss tổng.

## 5. Leaky ReLU: cho gradient đi qua miền âm

Leaky ReLU thay nhánh âm hằng 0 của ReLU bằng đường thẳng có độ dốc nhỏ:

\[
\operatorname{LeakyReLU}_\alpha(x)
=\begin{cases}
\alpha x,&x<0,\\
x,&x\ge0,
\end{cases}
\qquad 0<\alpha<1.
\]

Đạo hàm theo miền là \(\alpha\) khi \(x<0\) và 1 khi \(x>0\); tại 0 cũng có điểm gãy và framework quy định cách xử lý đạo hàm. Hệ số \(\alpha=0.01\) thường được dùng làm **giá trị minh họa/khởi đầu**, nhưng không phải tối ưu cho mọi bài toán.

**So với ReLU:**

- Đầu vào âm vẫn tạo đầu ra **âm nhỏ**, nên có thể truyền gradient theo hệ số \(\alpha\), làm giảm nguy cơ neuron hoàn toàn mất gradient vì nằm ở miền âm.
- Vẫn rẻ về mặt tính toán, vẫn tuyến tính từng đoạn và không bị chặn ở hướng dương.
- Nếu \(\alpha\) quá nhỏ, gradient ở miền âm vẫn có thể rất nhỏ; nếu \(\alpha\) quá lớn, tính chất “rò nhẹ” thay đổi đáng kể. **Leaky ReLU không bảo đảm mạng không thể mất gradient** vì những nguyên nhân khác.

Leaky ReLU có thể là lựa chọn thay thế khi một mạng ReLU có nhiều neuron hoạt động rất ít hoặc gặp vấn đề gradient ở miền âm. Cũng cần xem xét cách khởi tạo phù hợp với \(\alpha\).

## 6. GELU: điều tiết trơn theo giá trị đầu vào

Gaussian Error Linear Unit định nghĩa qua hàm phân phối tích lũy chuẩn tắc \(\Phi(x)\):

\[
\operatorname{GELU}(x)=x\Phi(x),\qquad
\Phi(x)=\frac12\left[1+\operatorname{erf}\!\left(\frac{x}{\sqrt2}\right)\right].
\]

Với \(\phi(x)\) là mật độ chuẩn tắc, đạo hàm:

\[
\operatorname{GELU}'(x)=\Phi(x)+x\phi(x).
\]

**Trực giác:** ReLU cho đầu ra 0 ở toàn bộ phía âm và giữ nguyên phía dương, còn GELU **điều tiết liên tục** mức đi qua của tín hiệu. Gần 0, quá trình chuyển từ miền âm sang dương diễn ra trơn hơn; đầu vào âm vừa phải có thể cho **đầu ra âm nhỏ**, không bị ép về đúng 0 như ReLU.

**Đặc điểm:**

- Hàm **trơn và khả vi**, không có điểm gãy như ReLU.
- Với \(x\to+\infty\), GELU gần \(x\); với \(x\to-\infty\), GELU tiến về 0 từ phía âm.
- GELU **không đơn điệu toàn cục**; có miền âm mà đạo hàm có thể âm. Vì vậy không thể nói đạo hàm của nó luôn nằm trong [0, 1].
- Thường gặp trong các **khối feedforward của Transformer** và các mô hình học biểu diễn hiện đại.

Một xấp xỉ được dùng trong một số triển khai:

\[
\operatorname{GELU}(x)\approx
\frac{x}{2}\left[
1+\tanh\left(\sqrt{\frac2\pi}
\left(x+0.044715x^3\right)\right)\right].
\]

Trong PyTorch có thể dùng **nn.GELU()** (dạng chuẩn) hoặc **nn.GELU(approximate="tanh")** (xấp xỉ). Hai lựa chọn có thể khác nhau một lượng nhỏ về giá trị, gradient, tốc độ hoặc đặc tính số; cần nêu rõ cấu hình khi tái lập kết quả.

GELU thường cần phép toán phức tạp hơn ReLU theo từng phần tử, nhưng thời gian thực tế phụ thuộc kernel, tối ưu trình biên dịch, loại thiết bị, định dạng số và việc hợp nhất toán tử. Không nên suy diễn chênh lệch tốc độ phần cứng chỉ từ độ phức tạp công thức.

## 7. SiLU (Swish với tham số bằng 1): đầu vào nhân với một cổng sigmoid

Sigmoid Linear Unit:

\[
\operatorname{SiLU}(x)=x\sigma(x).
\]

Đạo hàm:

\[
\operatorname{SiLU}'(x)
=\sigma(x)+x\sigma(x)\bigl(1-\sigma(x)\bigr).
\]

SiLU cũng được gọi là **Swish với \(\beta=1\)**; một dạng Swish tổng quát thường viết \(x\sigma(\beta x)\), trong đó \(\beta\) có thể cố định hoặc được học tùy thiết kế.

**Đặc điểm:**

- Trơn và khả vi, không cắt cứng toàn bộ đầu vào âm.
- Khi \(x\to+\infty\), gần \(x\); khi \(x\to-\infty\), tiến về 0 từ phía âm.
- **Không đơn điệu toàn cục**; ở một phần miền âm, đạo hàm có thể âm.
- Thường được dùng trong một số mô hình CNN hiện đại và các khối feedforward có cổng.

So với GELU, cả hai đều có nhánh âm trơn và tiến gần phép đồng nhất ở miền dương lớn, nhưng **hình dạng hàm và đạo hàm không giống nhau**. GELU dùng phân phối tích lũy chuẩn; SiLU dùng sigmoid làm cổng. Không nên xem chúng là hoán đổi tương đương về mặt số học.

## 8. Bảng so sánh sáu hàm trên cùng tiêu chí

| Hàm | Miền đầu ra | Đạo hàm ở 0 (quy ước nếu cần) | Nhánh âm | Trơn tại 0? | Đặc trưng / vấn đề chính |
|---|---|---|---|---|---|
| **Sigmoid** | (0, 1) | 0.25 | Dương, tiến gần 0 | Có | Có biên, dễ bão hòa, không căn giữa 0 |
| **Tanh** | (-1, 1) | 1 | Âm, tiến gần -1 | Có | Đối xứng quanh 0, vẫn bão hòa ở hai đuôi |
| **ReLU** | [0, +∞) | PyTorch: 0 | Đúng 0 | Không | Rẻ, thưa, có nguy cơ dead ReLU |
| **Leaky ReLU** (\(0<\alpha<1\)) | Toàn bộ \(\mathbb R\) | Tùy quy ước tại điểm gãy | \(\alpha x\), âm nhỏ | Không | Có gradient ở miền âm, thêm siêu tham số \(\alpha\) |
| **GELU** | Có phần âm nhỏ; không bị chặn phía dương | 0.5 | Âm nhỏ, tiến về 0 | Có | Trơn, không đơn điệu, thường dùng trong Transformer |
| **SiLU** | Có phần âm nhỏ; không bị chặn phía dương | 0.5 | Âm nhỏ, tiến về 0 | Có | Trơn, không đơn điệu, dạng \(x\sigma(x)\) |

**Cách đọc bảng:** “trơn” nói về đạo hàm của **hàm kích hoạt**, không có nghĩa loss toàn mạng sẽ trơn hoặc tối ưu luôn dễ. Một hàm có đạo hàm khác 0 tại vài điểm không bảo đảm gradient truyền tốt qua mọi lớp, mọi tham số và mọi mẫu.

### Các giá trị tham khảo

Để hình dung khác biệt, xét ba điểm \(x=-2,0,2\) (giá trị làm tròn):

| Hàm | \(f(-2)\) | \(f(0)\) | \(f(2)\) |
|---|---:|---:|---:|
| Sigmoid | ≈ 0.1192 | 0.5 | ≈ 0.8808 |
| Tanh | ≈ -0.9640 | 0 | ≈ 0.9640 |
| ReLU | 0 | 0 | 2 |
| Leaky ReLU (\(\alpha=0.01\)) | -0.02 | 0 | 2 |
| GELU chuẩn | ≈ -0.0455 | 0 | ≈ 1.9545 |
| SiLU | ≈ -0.2384 | 0 | ≈ 1.7616 |

Các con số cho thấy **GELU và SiLU không phải ReLU được làm trơn theo cùng một công thức**: với đầu vào âm như -2, phần tín hiệu âm giữ lại có độ lớn khác nhau. Hãy xem thêm đạo hàm và dữ liệu thực tế trước khi đưa ra lựa chọn.

## 9. Từ hình dạng hàm đến tín hiệu gradient khi huấn luyện

Để hiểu việc chọn activation, hãy quan sát các loại hiện tượng có thể gặp:

| Hiện tượng | Thường liên quan đến | Biểu hiện có thể quan sát |
|---|---|---|
| **Bão hòa hai đuôi** | Sigmoid, tanh | Phần lớn pre-activation có \(|z|\) lớn, đạo hàm gần 0 |
| **Gradient bằng 0 ở miền âm** | ReLU | Tỷ lệ phần tử \(z<0\) cao, activation 0; một neuron có thể không còn hoạt động trên tập quan sát |
| **Gradient nhỏ ở miền âm** | Leaky ReLU khi \(\alpha\) nhỏ | Có gradient qua miền âm nhưng yếu hơn phía dương |
| **Chuyển tiếp trơn và đạo hàm đổi dấu cục bộ** | GELU, SiLU | Đạo hàm có thể âm tại một khoảng đầu vào âm; không diễn giải như “lỗi gradient” |
| **Activation hoặc gradient tăng quá mạnh** | Cả sáu, tùy mạng và trọng số | Norm activation/gradient tăng qua nhiều lớp hoặc loss trở nên không ổn định |

### Tại sao đạo hàm tại 0 không quyết định mọi thứ?

Nếu đầu vào một neuron có phân bố quanh 0, giá trị đạo hàm ở vùng đó rất đáng quan tâm. Nhưng sau vài cập nhật, phân bố pre-activation có thể chuyển dịch do dữ liệu, trọng số và chuẩn hóa. Chẳng hạn, sigmoid có \(\sigma'(0)=0.25\) nhưng điều này **không có nghĩa** gradient của mọi mạng dùng sigmoid luôn nhỏ chính xác \(4^L\) lần: trong quy tắc dây chuyền còn có ma trận trọng số, các đường truyền khác, normalization và kiến trúc.

Tương tự, GELU và SiLU có đạo hàm 0.5 tại 0, nhưng tính khả vi tại 0 **không bảo đảm** mô hình dùng chúng luôn hội tụ tốt hơn ReLU. Cần xem phân bố các giá trị mà mạng thật sự đi qua và kết quả học trên bài toán cụ thể.

### Thực hành nhỏ: xem giá trị và đạo hàm bằng autograd

Đoạn mã PyTorch độc lập dưới đây lấy cùng các đầu vào rồi tính đạo hàm của từng hàm bằng **autograd**:

~~~python
import torch
from torch import nn

torch.set_printoptions(precision=4, sci_mode=False)

activations = {
    "sigmoid": nn.Sigmoid(),
    "tanh": nn.Tanh(),
    "relu": nn.ReLU(),
    "leaky_relu": nn.LeakyReLU(negative_slope=0.01),
    "gelu": nn.GELU(),
    "silu": nn.SiLU(),
}

points = torch.tensor([-6.0, -2.0, 0.0, 2.0, 6.0])

for name, act in activations.items():
    x = points.clone().requires_grad_()
    y = act(x)
    y.sum().backward()  # Mỗi phần tử góp hệ số 1 vào đạo hàm.
    print(name)
    print("  output:", y.detach())
    print("  grad:  ", x.grad)
~~~

Hãy so sánh đạo hàm ở \(-6\), \(0\) và \(6\). ReLU có gradient bằng 0 trên miền âm; sigmoid/tanh có gradient nhỏ ở vùng bão hòa; Leaky ReLU giữ độ dốc nhỏ phía âm; GELU/SiLU có dạng đạo hàm trơn và không nhất thiết luôn dương. Tại điểm gãy 0 của ReLU/Leaky ReLU, kết quả là **quy ước autograd** của framework.

Để xem đường cong trực quan, có thể dùng Matplotlib (thư viện tùy chọn):

~~~python
import matplotlib.pyplot as plt
import torch
from torch import nn

x = torch.linspace(-5.0, 5.0, 501)
funcs = {
    "Sigmoid": nn.Sigmoid(),
    "Tanh": nn.Tanh(),
    "ReLU": nn.ReLU(),
    "Leaky ReLU": nn.LeakyReLU(0.01),
    "GELU": nn.GELU(),
    "SiLU": nn.SiLU(),
}

plt.figure(figsize=(9, 5))
for label, fn in funcs.items():
    plt.plot(x.numpy(), fn(x).detach().numpy(), label=label)
plt.axhline(0, color="gray", linewidth=0.5)
plt.axvline(0, color="gray", linewidth=0.5)
plt.ylim(-1.5, 5.1)
plt.xlabel("Đầu vào x")
plt.ylabel("Đầu ra f(x)")
plt.title("So sánh sáu hàm kích hoạt")
plt.grid(alpha=0.2)
plt.legend()
plt.show()
~~~

Đồ thị minh họa **hình dạng hàm**, không thể tự kết luận hàm nào cho độ chính xác cao nhất. Để kết luận về chất lượng, cần đưa activation vào **một hệ thống mô hình và dữ liệu cụ thể**.

## 10. Ghép hàm kích hoạt với khởi tạo trọng số

Độ lớn tín hiệu sau nhiều lớp phụ thuộc cả **hàm kích hoạt** lẫn **phân bố trọng số ban đầu**. Nếu trọng số quá nhỏ, tín hiệu/gradient có thể suy giảm; nếu quá lớn, chúng có thể bùng nổ hoặc đẩy sigmoid/tanh vào vùng bão hòa.

### 10.1. Xavier/Glorot: một điểm khởi đầu cho tanh và sigmoid

Với một ma trận trọng số có **fan-in** (số kết nối đầu vào) và **fan-out** (số kết nối đầu ra), khởi tạo Xavier normal thường lấy:

\[
\operatorname{Var}(W_{ij})
=\frac{2}{\mathrm{fan\_in}+\mathrm{fan\_out}},
\]

trước khi xét hệ số điều chỉnh **gain**. Trong PyTorch, các hàm **nn.init.xavier_uniform_** và **nn.init.xavier_normal_** cho phép cung cấp **gain**.

- **Sigmoid:** Xavier với gain 1 là điểm khởi đầu thông dụng; nếu đầu vào hay pre-activation lệch nhiều, sigmoid vẫn có thể bão hòa.
- **Tanh:** Xavier thường được dùng; trong PyTorch **nn.init.calculate_gain("tanh")** trả về một gain quy ước (thường là \(5/3\)). Gain này là một **heuristic khởi tạo**, không phải chứng minh mọi mạng tanh đều có phương sai tối ưu.

Mục tiêu của Xavier là giúp phương sai tín hiệu/gradient không thay đổi quá cực đoan khi đi qua các lớp trong những giả định nhất định. Dữ liệu thực, dropout, normalization và cấu trúc residual có thể làm giả định đó không đúng hoàn toàn.

### 10.2. He/Kaiming: thích hợp cho ReLU và Leaky ReLU

Đối với ReLU, dưới các giả định về phân phối đầu vào và độc lập gần đúng, một lựa chọn phổ biến là:

\[
\operatorname{Var}(W_{ij})
\approx\frac{2}{\mathrm{fan\_in}}.
\]

Với Leaky ReLU có độ dốc âm \(\alpha\), công thức khởi đầu tương ứng:

\[
\operatorname{Var}(W_{ij})
\approx\frac{2}{(1+\alpha^2)\,\mathrm{fan\_in}}.
\]

Đây là tinh thần của **He/Kaiming initialization**. PyTorch có **nn.init.kaiming_normal_** và **nn.init.kaiming_uniform_**, có thể truyền hệ số \(\alpha\) cùng **nonlinearity="leaky_relu"**. Với ReLU, dùng **nonlinearity="relu"**.

| Activation lớp ẩn | Khởi tạo thường thử trước | Ghi chú |
|---|---|---|
| Sigmoid | Xavier (gain theo cấu hình) | Theo dõi hiện tượng bão hòa và gradient nhỏ |
| Tanh | Xavier, có thể cân nhắc gain tanh | Theo dõi phân bố activation quanh 0 |
| ReLU | He/Kaiming, fan-in | Phù hợp việc bỏ một phần miền âm |
| Leaky ReLU | He/Kaiming có \(\alpha\) phù hợp | Hệ số âm ảnh hưởng phương sai kỳ vọng |
| GELU | Kaiming kiểu ReLU hoặc chiến lược khởi tạo của kiến trúc | Không có một quy tắc He “chuẩn tuyệt đối” cho mọi cấu trúc GELU |
| SiLU | Kaiming kiểu ReLU hoặc khởi tạo theo kiến trúc | Cần kiểm tra thống kê activation/gradient trong mạng thật |

Đặc biệt, **GELU và SiLU không phải ReLU**, nên sử dụng Kaiming ReLU cho chúng chỉ là **một điểm khởi đầu thực nghiệm**, không phải khẳng định công thức bảo toàn phương sai chính xác. Với các mô hình có LayerNorm, BatchNorm, residual connection hoặc quy tắc scaling riêng, hãy ưu tiên cấu hình đã được kiểm chứng cho kiến trúc cụ thể và đo lại nếu thay activation.

### 10.3. Ví dụ khởi tạo trong PyTorch

~~~python
import torch
from torch import nn

def initialize_mlp(model: nn.Module, activation_name: str) -> None:
    linear_layers = [m for m in model.modules() if isinstance(m, nn.Linear)]

    for i, layer in enumerate(linear_layers):
        is_output = i == len(linear_layers) - 1

        if is_output:
            nn.init.xavier_uniform_(layer.weight)
        elif activation_name == "sigmoid":
            nn.init.xavier_uniform_(layer.weight, gain=1.0)
        elif activation_name == "tanh":
            gain = nn.init.calculate_gain("tanh")
            nn.init.xavier_uniform_(layer.weight, gain=gain)
        elif activation_name == "leaky_relu":
            nn.init.kaiming_normal_(
                layer.weight, a=0.01, mode="fan_in",
                nonlinearity="leaky_relu"
            )
        else:
            # ReLU: phù hợp; GELU/SiLU: heuristic để thử và đo.
            nn.init.kaiming_normal_(
                layer.weight, mode="fan_in", nonlinearity="relu"
            )

        nn.init.zeros_(layer.bias)
~~~

Hàm trên giả định các lớp Linear của MLP đều thuộc các lớp ẩn theo activation đã chọn, **trừ Linear cuối là đầu ra**. Nếu mô hình có head khác nhau, normalization, attention, nhánh residual hoặc các biến thể initialization riêng, cần điều chỉnh quy tắc. Không áp dụng máy móc cho toàn bộ mạng có nhiều loại module.

## 11. Chọn activation cho đúng vị trí trong mạng

**Lớp ẩn** và **lớp đầu ra** phục vụ những mục đích khác nhau.

| Vị trí / mục tiêu | Lựa chọn thường dùng | Vì sao |
|---|---|---|
| Lớp ẩn MLP/CNN làm baseline | **ReLU** | Dễ dùng, hiệu quả tính toán, khởi tạo He quen thuộc |
| Lớp ẩn gặp nhiều dead ReLU | **Leaky ReLU** | Có gradient ở miền âm |
| Khối feedforward Transformer | **GELU** (hoặc biến thể theo kiến trúc) | Activation trơn, thường được kiểm chứng trong kiến trúc này |
| Lớp ẩn CNN/MLP hiện đại | **SiLU** cũng đáng thử | Trơn, có miền âm nhỏ, cần đo chất lượng và chi phí |
| Cổng có ý nghĩa hệ số từ 0 đến 1 | **Sigmoid** | Dễ diễn giải như mức đóng/mở |
| Trạng thái cần giới hạn -1 đến 1 | **Tanh** | Có biên và đối xứng |
| Head hồi quy số thực | **Linear** | Không ràng buộc giá trị đầu ra |
| Head phân loại nhị phân khi huấn luyện bằng BCEWithLogitsLoss | **Linear trả logits** | Loss xử lý sigmoid ổn định số |
| Head phân loại nhiều lớp bằng CrossEntropyLoss | **Linear trả logits** | Loss kết hợp log-softmax, không đưa softmax trước loss |

Đây là **các điểm khởi đầu**, không phải quy định tuyệt đối. Ví dụ, sigmoid có ý nghĩa trong cổng nhưng thường không phải lựa chọn đầu tiên cho hàng chục lớp ẩn liên tiếp; tanh thích hợp khi cần đầu ra bị chặn nhưng vẫn có thể làm gradient suy giảm ở các biên.

~~~mermaid
flowchart TD
    A["Vị trí hàm kích hoạt?"] --> B{"Lớp đầu ra?"}
    B -->|Có| C["Chọn theo miền giá trị và loss"]
    C --> D["Hồi quy: linear / xác suất nhị phân: logits + BCEWithLogitsLoss"]
    B -->|Không| E{"Có yêu cầu cổng hay trạng thái có biên?"}
    E -->|Có| F["Cân nhắc sigmoid hoặc tanh"]
    E -->|Không| G["ReLU làm baseline"]
    G --> H{"Cần khảo sát hiệu quả hoặc gradient?"}
    H -->|Có| I["Thử Leaky ReLU, GELU, SiLU và đo thực nghiệm"]
~~~

**Không thay activation mà bỏ qua phần còn lại của thiết kế.** Ví dụ, một khối Transformer đang dùng GELU có thể đi kèm LayerNorm, residual và cách khởi tạo đã được cân chỉnh. Thay GELU thành ReLU rồi giữ nguyên mọi siêu tham số có thể phản ánh **sự không tương thích của cấu hình**, chưa chắc là bằng chứng chung rằng ReLU kém hơn.

## 12. So sánh bằng thí nghiệm PyTorch có kiểm soát

Mục tiêu của thí nghiệm dưới đây là so sánh **sáu cấu hình activation + khởi tạo thường dùng** trên **cùng một bài toán hồi quy tổng hợp**, cùng train/validation/test, kiến trúc và ngân sách tối ưu. Chỉ lấy metric validation để chọn phương án; test giữ lại để đánh giá cấu hình được chọn.

### 12.1. Chuẩn bị tập dữ liệu

Ta tạo 1.800 mẫu tổng hợp, mỗi mẫu có 5 đặc trưng. Nhãn là một quan hệ phi tuyến của các đặc trưng cộng nhiễu. Đây là ví dụ thực hành **không đại diện cho ảnh, âm thanh, văn bản, chuỗi thời gian hay đồ thị thực tế**.

~~~python
import torch
from torch import nn

torch.manual_seed(2026)
X = torch.randn(1800, 5)
noise = 0.15 * torch.randn(1800)
y = (
    X[:, 0] * X[:, 1]
    + torch.sin(X[:, 2])
    + 0.4 * X[:, 3].square()
    - 0.5 * X[:, 4]
    + noise
).unsqueeze(1)  # [1800, 1]

X_train, X_val, X_test = X[:1200], X[1200:1500], X[1500:]
y_train, y_val, y_test = y[:1200], y[1200:1500], y[1500:]

x_mu = X_train.mean(dim=0, keepdim=True)
x_std = X_train.std(dim=0, correction=0, keepdim=True).clamp_min(1e-6)
y_mu = y_train.mean(dim=0, keepdim=True)
y_std = y_train.std(dim=0, correction=0, keepdim=True).clamp_min(1e-6)

def scale_x(a):
    return (a - x_mu) / x_std

def scale_y(a):
    return (a - y_mu) / y_std

def restore_y(a):
    return a * y_std + y_mu

Xt, Xv, Xh = map(scale_x, (X_train, X_val, X_test))
yt, yv = scale_y(y_train), scale_y(y_val)
~~~

Các thống kê chuẩn hóa được tính **chỉ trên train**. Mẫu được sinh độc lập từ một phân phối cố định nên phép chia tuần tự trong ví dụ không đặt ra bài toán thời gian. Với dữ liệu thực, phải chọn phép chia theo đối tượng, thời gian và tình huống triển khai để tránh trùng lặp/rò rỉ.

### 12.2. Xây cùng một MLP, đổi activation và quy tắc khởi tạo

~~~python
ACTS = {
    "sigmoid": nn.Sigmoid,
    "tanh": nn.Tanh,
    "relu": nn.ReLU,
    "leaky_relu": lambda: nn.LeakyReLU(0.01),
    "gelu": nn.GELU,
    "silu": nn.SiLU,
}

def make_model(name):
    activation = ACTS[name]
    model = nn.Sequential(
        nn.Linear(5, 64),
        activation(),
        nn.Linear(64, 64),
        activation(),
        nn.Linear(64, 1),
    )
    initialize_mlp(model, name)  # Hàm ở mục 10.3.
    return model
~~~

**Lưu ý về câu hỏi thí nghiệm:** ở đây mỗi activation được ghép với một khởi tạo tương ứng nên ta đánh giá **hệ cấu hình**, không cô lập tuyệt đối tác động của activation. Nếu muốn nghiên cứu tác động riêng của hàm kích hoạt, hãy bổ sung một thí nghiệm giữ **cùng chiến lược khởi tạo** cho mọi activation (và đối chiếu thí nghiệm khởi tạo riêng). Trong cả hai, cần báo cáo rõ điều kiện.

### 12.3. Huấn luyện cùng ngân sách, chọn theo validation

~~~python
import copy

def fit_one(name, seed=77):
    torch.manual_seed(seed)
    model = make_model(name)
    opt = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)
    loss_fn = nn.MSELoss()
    best_val = float("inf")
    best_state = None

    for epoch in range(90):
        model.train()
        for ids in torch.randperm(len(Xt)).split(64):
            pred = model(Xt[ids])
            loss = loss_fn(pred, yt[ids])
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()

        model.eval()
        with torch.no_grad():
            # RMSE ở đơn vị gốc của dữ liệu tổng hợp.
            val_pred = restore_y(model(Xv))
            val_rmse = (val_pred - y_val).square().mean().sqrt().item()

        if val_rmse < best_val:
            best_val = val_rmse
            best_state = copy.deepcopy(model.state_dict())

    model.load_state_dict(best_state)
    return model, best_val

results = {}
for name in ACTS:
    model, val_rmse = fit_one(name)
    results[name] = (model, val_rmse)
    print(f"{name:12s} validation RMSE = {val_rmse:.4f}")

best_name = min(results, key=lambda k: results[k][1])
best_model, best_val_rmse = results[best_name]

# Chỉ đánh giá test cho phương án đã chọn bằng validation.
best_model.eval()
with torch.no_grad():
    test_pred = restore_y(best_model(Xh))
    test_rmse = (test_pred - y_test).square().mean().sqrt().item()
print("Được chọn bằng validation:", best_name)
print("Test RMSE của phương án đã chọn:", round(test_rmse, 4))
~~~

Đoạn mã **không đưa ra số liệu đã đo sẵn**; kết quả sẽ xuất hiện khi chạy trong môi trường PyTorch phù hợp. Đây là một minh họa với **một seed** và **một tập dữ liệu**. Không dùng kết quả đó để tuyên bố activation tốt nhất cho mọi bài toán. Để kết luận đáng tin cậy, nên chạy nhiều seed, công bố độ dao động và thực hiện trên bài toán thật.

### 12.4. Cần kiểm soát gì để so sánh công bằng?

| Yếu tố | Cách kiểm soát / công bố |
|---|---|
| Dữ liệu | Giữ cùng train/validation/test và quy tắc tiền xử lý |
| Kiến trúc | Cùng chiều đầu vào/đầu ra, số lớp ẩn, số neuron; head có cùng mục tiêu |
| Khởi tạo | Ghi rõ đang so activation đơn lẻ hay cặp activation + initialization |
| Optimizer | Cùng loại, lịch learning rate và ngân sách bước cập nhật; có thể tune trong ngân sách tương đương |
| Loss và metric | Cùng mục tiêu; báo metric theo ý nghĩa nghiệp vụ |
| Seed | Dùng nhiều seed khi so sánh nghiêm túc và báo độ lệch |
| Hiệu năng | Đo thời gian/VRAM cùng thiết bị, batch size, dtype, chế độ eager/compile, warm-up và đồng bộ khi cần |
| Kết quả | Chọn cấu hình theo validation; báo test sau khi đã chốt cấu hình |

**Thời gian chạy có thể bị chi phối bởi rất nhiều phần khác ngoài activation** như phép nhân ma trận, tải dữ liệu, GPU kernel launch hay truyền dữ liệu. Không kết luận GELU/SiLU “chậm hơn đúng x lần” từ số lượng phép toán trong công thức.

## 13. Liên hệ với các kiến trúc và loại dữ liệu

| Ngữ cảnh | Vị trí activation cần xét | Cách lựa chọn thực tế |
|---|---|---|
| **MLP trên dữ liệu bảng** | Giữa các lớp Linear | Bắt đầu bằng ReLU, thử Leaky ReLU/GELU/SiLU khi có lý do và đánh giá |
| **CNN cho ảnh** | Giữa các convolution hoặc khối mạng | ReLU/SiLU hoặc activation của kiến trúc; đo cả accuracy và tốc độ |
| **Transformer cho văn bản, âm thanh** | Khối feedforward hoặc cơ chế cổng | GELU hoặc activation đã được thiết kế cho biến thể; xét tương thích pretrained weights |
| **RNN/LSTM/GRU cho chuỗi** | Trạng thái ẩn và các cổng | Tanh và sigmoid vẫn là thành phần có chức năng rõ ràng |
| **Mạng đồ thị (GNN)** | Sau phép tổng hợp/biến đổi nút/cạnh | ReLU, Leaky ReLU, GELU tùy mô hình; xét oversmoothing, độ sâu và chuẩn hóa |
| **Head hồi quy** | Lớp đầu ra | Thường Linear; ràng buộc/biến đổi theo miền nhãn |
| **Head nhị phân** | Logit, trước xác suất | Khi train với BCEWithLogitsLoss, giữ logit; sigmoid lúc suy luận |

Trong các kiến trúc có sẵn, **activation là một phần của thiết kế đã được phối hợp** với normalization, residual connections, initialization, optimizer và đôi khi trọng số tiền huấn luyện. Thay đổi một thành phần có thể đòi hỏi huấn luyện lại hoặc điều chỉnh các siêu tham số khác; không nên suy diễn sự khác biệt từ một phép thay tên module duy nhất.

Để phân tích thực nghiệm, hãy theo dõi đồng thời **metric cuối**, **diễn tiến loss**, **norm gradient**, **tỷ lệ activation bằng 0**, **phân bố pre-activation**, **thời gian và bộ nhớ**. Một mô hình có nhiều giá trị ReLU bằng 0 vẫn có thể tổng quát tốt; số đo chẩn đoán chỉ trở thành vấn đề khi đi kèm bằng chứng học kém hoặc không ổn định.

## 14. Những ngộ nhận cần tránh

| Nhận định sai hoặc thiếu | Cách hiểu phù hợp |
|---|---|
| “Sigmoid/tanh luôn không được dùng trong mạng hiện đại.” | Chúng vẫn hữu ích cho cổng, trạng thái bị chặn và các đầu ra có ý nghĩa phù hợp. |
| “ReLU có gradient bằng 1 nên không bao giờ vanishing gradient.” | Gradient chỉ bằng 1 khi pre-activation dương; còn phụ thuộc trọng số, các lớp và đường truyền. |
| “Một ReLU cho 0 nghĩa là neuron đã chết.” | ReLU thường cho 0 tại mẫu có pre-activation âm; dead ReLU là tình trạng kéo dài trên phần lớn/toàn bộ dữ liệu liên quan. |
| “Leaky ReLU giải quyết mọi vấn đề gradient.” | Nó giữ độ dốc miền âm nhưng không ngăn suy giảm do các phần khác của mạng. |
| “GELU và SiLU chỉ khác tên gọi.” | Công thức, giá trị, đạo hàm và chi phí triển khai có khác biệt. |
| “GELU/SiLU luôn nhanh và chính xác hơn ReLU.” | Phụ thuộc dữ liệu, kiến trúc, kernel, khởi tạo và điều kiện thí nghiệm. |
| “Cứ dùng softmax/sigmoid cho mọi đầu ra.” | Chọn đầu ra theo miền nhãn và loss; nhiều loss hiện đại cần logits trực tiếp. |
| “Dùng Kaiming cho mọi activation là tối ưu.” | Kaiming được thiết kế với giả định cụ thể; GELU/SiLU và kiến trúc đặc biệt cần kiểm chứng. |
| “Đổi activation mà giữ nguyên mọi thứ chứng minh hàm nào tốt hơn.” | Thí nghiệm cần làm rõ thứ đang thay đổi và ngân sách tune công bằng. |

## 15. Bài tập tự kiểm tra

### Bài A — Đạo hàm và lựa chọn hàm

Một neuron nhận pre-activation \(z=-3\). Hãy cho biết:

1. Với **ReLU**, đầu ra và đạo hàm tại điểm này là bao nhiêu?
2. Với **Leaky ReLU** có \(\alpha=0.02\), đầu ra và đạo hàm là bao nhiêu?
3. Với **sigmoid**, đầu ra gần 0 hay gần 1? Vì sao gradient có thể nhỏ khi \(z\to-\infty\)?
4. Với **GELU/SiLU**, tín hiệu ở \(z<0\) có bị chặn về đúng 0 như ReLU không?

### Bài B — Chọn activation theo nhiệm vụ

Một hệ thống có hai mạng:

- Mạng thứ nhất dùng MLP sâu để dự đoán **lượng điện tiêu thụ (kWh)**, đầu ra có thể nhận số thực không âm.
- Mạng thứ hai cần một **cổng** điều khiển mức độ truyền thông tin từ 0 đến 1.

Hãy đề xuất activation cho các **lớp ẩn**, **head hồi quy** và **cổng**. Giải thích vì sao không đưa sigmoid lên head hồi quy khi dự đoán trực tiếp kWh chưa chuẩn hóa vào (0, 1).

### Bài C — So sánh thí nghiệm

Một nhóm báo cáo trên validation: ReLU đạt RMSE 0.20, GELU đạt 0.18, SiLU đạt 0.19, nhưng mỗi mô hình được huấn luyện với một learning rate khác nhau, số bước cập nhật khác nhau và mỗi phương án chỉ chạy một lần.

Hãy xác định những yếu tố cần chuẩn hóa/công bố trước khi kết luận GELU tốt hơn; nêu ít nhất ba loại thống kê cần bổ sung nếu mô hình sâu gặp khó khi tối ưu.

### Bài D — Tính gain khởi tạo theo Leaky ReLU

Với một lớp Linear có **fan-in = 100** và Leaky ReLU có \(\alpha=0.1\), tính phương sai trọng số theo gợi ý He/Kaiming:

\[
\operatorname{Var}(W)\approx
\frac{2}{(1+\alpha^2)\,\mathrm{fan\_in}}.
\]

So sánh với giá trị khi dùng ReLU.

### Gợi ý tự đối chiếu

**Bài A:** ReLU cho \(f(-3)=0\), \(f'(-3)=0\). Leaky ReLU với \(\alpha=0.02\) cho \(f(-3)=-0.06\), \(f'(-3)=0.02\). Sigmoid tại -3 gần 0, đạo hàm giảm khi tiến sâu vào miền âm. GELU/SiLU có thể cho tín hiệu âm nhỏ, **không cắt cứng** mọi giá trị âm về 0.

**Bài B:** có thể bắt đầu các lớp ẩn MLP với ReLU, thử Leaky ReLU/GELU/SiLU bằng validation. Head hồi quy kWh có thể dùng đầu ra tuyến tính và kiểm soát giá trị không âm theo yêu cầu, hoặc lựa chọn biến đổi đầu ra thích hợp nếu huấn luyện trong đơn vị gốc. Cổng 0–1 phù hợp sigmoid. Dùng sigmoid trực tiếp cho kWh không giới hạn sẽ sai miền giá trị.

**Bài C:** so cùng dữ liệu, kiến trúc, ngân sách cập nhật, quy tắc khởi tạo và cách tune; chạy nhiều seed để biết độ dao động. Bổ sung theo dõi phân bố pre-activation, norm gradient theo lớp, tỷ lệ ReLU bằng 0, learning curves và tốc độ/bộ nhớ. Khác biệt 0.02 trong một lượt chạy chưa đủ để kết luận.

**Bài D:** phương sai Leaky ReLU gần \(2/(1.01\times100)\approx0.019802\); ReLU cho \(2/100=0.02\). Leaky ReLU với \(\alpha=0.1\) có phương sai khởi tạo đề xuất nhỏ hơn một chút. Đây là phương sai kỳ vọng theo giả định khởi tạo, không phải giá trị đo trên một ma trận cụ thể.

## 16. Ghi nhớ những nguyên tắc cốt lõi

- **Sigmoid:** đầu ra (0, 1), bão hòa hai đuôi, hữu ích cho **cổng** và xác suất nhị phân khi suy luận.
- **Tanh:** đầu ra (-1, 1), đối xứng quanh 0, vẫn bão hòa; hữu ích khi trạng thái/đầu ra cần có biên.
- **ReLU:** đơn giản, truyền gradient tốt trên miền dương, nhưng có miền âm gradient bằng 0 và nguy cơ **dead ReLU**.
- **Leaky ReLU:** giữ một độ dốc nhỏ ở miền âm, cần chọn \(\alpha\) và khởi tạo phù hợp.
- **GELU và SiLU:** activation trơn, không cắt cứng miền âm; có tính **không đơn điệu cục bộ** và cần đo hiệu quả ở kiến trúc cụ thể.
- **Khởi tạo:** Xavier là điểm khởi đầu quen thuộc cho sigmoid/tanh; He/Kaiming phù hợp ReLU/Leaky ReLU; GELU/SiLU cần xét thiết kế và đo thực tế.
- **Đánh giá:** chất lượng dự đoán, độ ổn định gradient, tốc độ, bộ nhớ và kết quả sau nhiều seed quyết định giá trị của một lựa chọn.

Điểm quan trọng trong thiết kế mạng nơ-ron là **ghép hàm kích hoạt, khởi tạo, kiến trúc và mục tiêu học một cách có chủ đích**, rồi kiểm chứng trên dữ liệu và chỉ số phù hợp. Bảng công thức giúp giải thích cơ chế; thí nghiệm mới giúp chọn cấu hình thực sự hữu ích.
