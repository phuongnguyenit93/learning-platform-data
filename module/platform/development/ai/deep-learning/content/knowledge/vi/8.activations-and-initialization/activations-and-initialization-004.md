# Khởi tạo Xavier, He và điều kiện sử dụng

> **Học phần:** **AI_DEEP_LEARNING** — chương **Kích hoạt và khởi tạo**. Khi thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, **trọng số ban đầu** ảnh hưởng tới độ lớn tín hiệu và gradient qua nhiều tầng. Bài này giải thích cơ sở của **Xavier/Glorot** và **He/Kaiming**, điều kiện sử dụng theo hàm kích hoạt, cách triển khai bằng PyTorch và cách kiểm chứng bằng thực nghiệm. Đây là nền tảng để so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu trên một giao thức đánh giá công bằng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò của khởi tạo trọng số và nguy cơ tín hiệu hoặc gradient bị suy giảm, bùng nổ khi đi qua mạng sâu.
2. Phân biệt **fan-in**, **fan-out**, cách tính chúng cho lớp tuyến tính và convolution, cùng quy ước hướng của ma trận trọng số.
3. Viết công thức phương sai, độ lệch chuẩn và giới hạn lấy mẫu của Xavier và He; tính được giá trị với số chiều cụ thể.
4. Chọn Xavier, He hoặc cách khởi tạo chuyên biệt theo hàm kích hoạt **linear, tanh, sigmoid, ReLU, Leaky ReLU**, và nhận diện các trường hợp cần kiểm tra riêng như GELU, SELU hoặc mạng residual.
5. Dùng các hàm **torch.nn.init** đúng với layout tensor, đặt bias hợp lý và kiểm tra độ lớn activation/gradient qua nhiều lớp.
6. Thiết kế thí nghiệm so sánh khởi tạo công bằng, báo cáo độ ổn định, metric, chi phí và giới hạn của kết luận.

## 2. Khởi tạo trọng số giải quyết vấn đề nào?

Xét một tầng mạng:

\[
z^{(\ell)}=W^{(\ell)}a^{(\ell-1)}+b^{(\ell)},\qquad
a^{(\ell)}=\phi\!\left(z^{(\ell)}\right).
\]

Trong đó \(a^{(\ell-1)}\) là đầu vào, \(W^{(\ell)}\) là trọng số, \(b^{(\ell)}\) là bias và \(\phi\) là hàm kích hoạt. Trong huấn luyện, **lan truyền thuận** tạo các activation, còn **lan truyền ngược** truyền gradient theo quy tắc dây chuyền để cập nhật trọng số.

Nếu mỗi tầng làm độ lớn tín hiệu giảm đi một hệ số nhất định, nhiều tầng liên tiếp có thể khiến biểu diễn rất nhỏ. Nếu mỗi tầng khuếch đại quá mạnh, activation và gradient có thể tăng nhanh. Trong cả hai trường hợp, quá trình tối ưu có thể chậm, không ổn định hoặc sinh các giá trị không hữu hạn.

### 2.1. Tại sao không khởi tạo mọi trọng số bằng 0?

Nếu các nơ-ron trong một tầng có cùng trọng số và bias ban đầu, chúng có thể nhận activation giống nhau và gradient giống nhau, nên khó học các đặc trưng khác nhau. Khởi tạo ngẫu nhiên giúp **phá đối xứng giữa các nơ-ron**.

Không nên hiểu rằng mọi tham số đều phải ngẫu nhiên: **bias bằng 0** thường hợp lý cho nhiều tầng tuyến tính/convolution; một số kiến trúc chủ động khởi tạo tham số chuẩn hóa hoặc nhánh residual bằng giá trị đặc biệt. Vấn đề phá đối xứng chủ yếu liên quan các ma trận trọng số của các nơ-ron cần học chức năng khác nhau.

### 2.2. Khởi tạo khác learning rate và normalization

- **Initialization** quy định điểm xuất phát của tham số và tín hiệu ở thời điểm đầu.
- **Learning rate/optimizer** quy định cách thay đổi tham số trong huấn luyện.
- **BatchNorm/LayerNorm** thay đổi cách chuẩn hóa biểu diễn và có thể làm mạng ít nhạy với một số lựa chọn khởi tạo.
- **Residual connections** tạo đường truyền tín hiệu và gradient trực tiếp qua các tầng.

Chúng có liên quan nhưng không thay thế hoàn toàn nhau. Khởi tạo tốt không cứu được nhãn sai, dữ liệu rò rỉ hoặc learning rate quá lớn; ngược lại, normalization không chứng minh một phép khởi tạo bất kỳ đều hoạt động tốt.

## 3. fan-in, fan-out và phương sai tín hiệu

### 3.1. Định nghĩa số kết nối

Với lớp tuyến tính có \(n_{\text{in}}\) đặc trưng đầu vào và \(n_{\text{out}}\) nơ-ron đầu ra:

\[
\operatorname{fan\_in}=n_{\text{in}},\qquad
\operatorname{fan\_out}=n_{\text{out}}.
\]

**fan-in** là số đầu vào góp vào một nơ-ron đầu ra; **fan-out** mô tả số đầu ra nhận đóng góp từ một đầu vào trong lớp tuyến tính dày đặc.

Trong PyTorch, một **nn.Linear(256, 128)** thường lưu trọng số có shape **[128, 256]** (out_features, in_features). Khi forward, nó thực hiện \(y=xW^\top+b\). Vì vậy:

\[
\operatorname{fan\_in}=256,\qquad
\operatorname{fan\_out}=128.
\]

Đừng xác định fan-in bằng cách nhìn trục đầu tiên mà không biết layout. Đặc biệt, nếu tự tạo ma trận \(W\) shape **[in_features, out_features]** để tính \(xW\) trực tiếp, một số hàm khởi tạo PyTorch mặc định sẽ suy luận fan theo quy ước **[out, in]** và cho kết quả sai nếu không chuyển vị thích hợp.

### 3.2. Convolution

Với convolution 2D thông thường, không chia nhóm, kernel \(K_h\times K_w\), \(C_{\text{in}}\) kênh vào và \(C_{\text{out}}\) kênh ra:

\[
\operatorname{fan\_in}=C_{\text{in}}K_hK_w,\qquad
\operatorname{fan\_out}=C_{\text{out}}K_hK_w.
\]

Ví dụ **Conv2d(16, 32, kernel_size=3)** có:

\[
\operatorname{fan\_in}=16\cdot3\cdot3=144,\qquad
\operatorname{fan\_out}=32\cdot3\cdot3=288.
\]

Đối với **grouped/depthwise convolution, ConvTranspose** hoặc phép nhân có bố cục trọng số khác, phải kiểm tra cách tensor được lưu và cách hàm khởi tạo tính fan. Không áp dụng công thức convolution không chia nhóm một cách máy móc cho mọi loại layer.

### 3.3. Vì sao phương sai liên quan tới fan-in?

Xét một nơ-ron có \(n=\operatorname{fan\_in}\) đầu vào:

\[
z=\sum_{i=1}^{n}w_i a_i,
\]

với \(w_i\) độc lập, trung bình 0, phương sai \(\sigma_w^2\), độc lập với các \(a_i\). Nếu các \(a_i\) có cùng **moment bậc hai** \(q=\mathbb E[a_i^2]\), thì với các giả định độc lập/xấp xỉ phù hợp:

\[
\mathbb E[z]=0,\qquad
\mathbb E[z^2]\approx n\sigma_w^2q.
\]

Vì \(\mathbb E[z]=0\), moment bậc hai của \(z\) cũng là phương sai trong mô hình đơn giản này. Chọn \(\sigma_w^2\) tỷ lệ nghịch với fan-in sẽ giúp kiểm soát độ lớn \(z\) khi tăng chiều rộng tầng.

Đây là **phân tích xấp xỉ tại thời điểm khởi tạo**. Trong mạng thực, các phần tử có thể tương quan, có bias, normalization, residual, dropout hoặc weight sharing; giả định không nhất thiết chính xác qua mọi tầng và mọi bước huấn luyện.

## 4. Xavier (Glorot): cân bằng truyền thuận và truyền ngược

### 4.1. Công thức

Khởi tạo Xavier/Glorot sử dụng cả fan-in và fan-out, thường phù hợp làm điểm xuất phát cho các tầng **linear/tanh** hoặc các activation có hành vi gần tuyến tính quanh 0. Với **gain \(g=1\)**:

\[
\boxed{\operatorname{Var}(W)=\frac{2}{\operatorname{fan\_in}+\operatorname{fan\_out}}.}
\]

Hai dạng phân phối phổ biến:

**Xavier normal**

\[
W_{ij}\sim\mathcal N\!\left(0,\;
\frac{2g^2}{\operatorname{fan\_in}+\operatorname{fan\_out}}\right),
\qquad
\sigma_W=g\sqrt{\frac{2}{\operatorname{fan\_in}+\operatorname{fan\_out}}}.
\]

**Xavier uniform**

\[
W_{ij}\sim\mathcal U(-a,a),\qquad
a=g\sqrt{\frac{6}{\operatorname{fan\_in}+\operatorname{fan\_out}}}.
\]

Vì phân phối đều \(\mathcal U(-a,a)\) có phương sai \(a^2/3\), hai công thức khớp cùng phương sai. Normal và uniform có **phân phối khác nhau** dù cùng phương sai; không có cam kết chúng tạo cùng gradient hoặc kết quả cuối.

### 4.2. Vì sao có cả fan-in và fan-out?

Truyền thuận chủ yếu chịu ảnh hưởng của **số kết nối đi vào** (fan-in); truyền ngược qua \(W^\top\) chịu ảnh hưởng của **số kết nối đi ra** (fan-out). Với lớp tuyến tính có đầu vào/gradient gần độc lập, điều kiện duy trì phương sai ở hai hướng lần lượt gợi ý:

\[
\sigma_W^2\approx \frac{1}{\operatorname{fan\_in}}
\quad\text{và}\quad
\sigma_W^2\approx\frac{1}{\operatorname{fan\_out}}.
\]

Nếu hai fan khác nhau, thông thường không thể thỏa cả hai đúng tuyệt đối. Glorot dùng một giá trị trung gian:

\[
\sigma_W^2=\frac{2}{\operatorname{fan\_in}+\operatorname{fan\_out}}.
\]

Vì thế Xavier là **cách cân bằng thực dụng**, không phải định lý rằng tín hiệu và gradient sẽ ổn định ở mọi chiều sâu hay activation.

### 4.3. Khi nào dùng?

- **Linear/no activation:** Xavier với gain bằng 1 là lựa chọn khởi đầu hợp lý.
- **tanh:** Xavier thường là baseline tốt; trong PyTorch có thể dùng **calculate_gain("tanh") = 5/3** theo quy ước gain của thư viện. Gain này là khuyến nghị thực nghiệm, không bảo đảm tanh không bão hòa.
- **Sigmoid:** Xavier gain bằng 1 thường được nhắc tới cho mạng nông, nhưng sigmoid không đối xứng quanh 0 và đạo hàm tối đa chỉ là \(1/4\). Mạng sigmoid sâu vẫn dễ gặp gradient nhỏ; không nên xem Xavier là giải pháp hoàn chỉnh.
- **Tầng đầu ra tuyến tính:** có thể dùng Xavier gain 1, nhưng nhiều kiến trúc còn có quy ước riêng cho head và giá trị bias.

Nếu fan-in lớn hơn fan-out nhiều hoặc ngược lại, phương sai Xavier không trùng với lựa chọn chỉ tối ưu truyền thuận. Khi mạng có nhiều tầng ReLU, điều này thường dẫn tới lý do chọn **He/Kaiming** ở các tầng ẩn.

## 5. He (Kaiming): phù hợp với ReLU và biến thể

### 5.1. Cơ sở của ReLU

ReLU được định nghĩa:

\[
\operatorname{ReLU}(z)=\max(0,z).
\]

Nếu \(z\) có phân phối đối xứng quanh 0, khoảng một nửa vùng giá trị âm bị đưa về 0. Với \(z\) phân phối đối xứng và moment bậc hai hữu hạn:

\[
\mathbb E[\operatorname{ReLU}(z)^2]
=\frac12\mathbb E[z^2].
\]

**Cần phân biệt:** đây là phát biểu về **moment bậc hai**, không phải khẳng định phương sai của ReLU bằng chính xác một nửa phương sai đầu vào. ReLU có trung bình dương, nên phương sai còn trừ bình phương trung bình.

Để bù hệ số \(1/2\) trong phân tích truyền thuận, nếu có \(n=\operatorname{fan\_in}\):

\[
\frac12 n\sigma_W^2\approx1
\quad\Longrightarrow\quad
\boxed{\operatorname{Var}(W)=\frac{2}{\operatorname{fan\_in}}.}
\]

**He normal, chế độ fan_in cho ReLU:**

\[
W_{ij}\sim\mathcal N\left(0,\frac{2}{\operatorname{fan\_in}}\right),
\qquad
\sigma_W=\sqrt{\frac{2}{\operatorname{fan\_in}}}.
\]

**He uniform, chế độ fan_in cho ReLU:**

\[
W_{ij}\sim\mathcal U(-a,a),\qquad
a=\sqrt{\frac{6}{\operatorname{fan\_in}}}.
\]

Khác biệt trọng tâm: **Xavier dùng trung bình thông tin fan-in và fan-out; He cho ReLU thường chọn fan-in và bù sự suy giảm moment qua ReLU**.

### 5.2. Leaky ReLU

Leaky ReLU với độ dốc phía âm \(\alpha\ge0\) được định nghĩa:

\[
\phi(z)=
\begin{cases}
z,&z\ge0,\\
\alpha z,&z<0.
\end{cases}
\]

Với phân phối đối xứng quanh 0:

\[
\mathbb E[\phi(z)^2]
=\frac{1+\alpha^2}{2}\mathbb E[z^2].
\]

Để xấp xỉ duy trì moment bậc hai, chọn:

\[
\boxed{
\operatorname{Var}(W)=
\frac{2}{(1+\alpha^2)\operatorname{fan\_in}},
\qquad
g=\sqrt{\frac{2}{1+\alpha^2}}.
}
\]

Khi \(\alpha=0\), công thức trở về ReLU với gain \(\sqrt2\). Với \(\alpha=0.1\), gain \(\sqrt{2/1.01}\approx1.4072\), hơi thấp hơn \(\sqrt2\approx1.4142\).

Nếu dùng **PReLU** với độ dốc âm là tham số được học, giá trị \(\alpha\) có thể thay đổi trong quá trình huấn luyện. Công thức dùng độ dốc tại thời điểm khởi tạo như một **xấp xỉ ban đầu**, sau đó cần kiểm tra activation/gradient thực nghiệm.

### 5.3. Chọn fan_in hay fan_out trong He?

PyTorch cung cấp hai chế độ:

- **mode="fan_in"**: tập trung kiểm soát độ lớn tín hiệu trong truyền **thuận**.
- **mode="fan_out"**: tập trung kiểm soát độ lớn gradient trong truyền **ngược** theo xấp xỉ tương tự.

Chẳng hạn với ReLU:

\[
\operatorname{Var}(W)=
\begin{cases}
2/\operatorname{fan\_in}, &\text{fan\_in},\\
2/\operatorname{fan\_out},&\text{fan\_out}.
\end{cases}
\]

Khi fan-in bằng fan-out, hai giá trị trùng nhau. Khi khác nhau, không thể kỳ vọng một phép khởi tạo đơn lẻ giữ hoàn toàn ổn định cả hai hướng. Phần lớn ví dụ MLP/CNN ReLU chọn **fan_in** làm điểm xuất phát; việc dùng **fan_out** cần mục tiêu và cấu trúc mạng phù hợp.

### 5.4. Những hàm kích hoạt không nên suy rộng máy móc

Cơ sở \(\frac12\mathbb E[z^2]\) của ReLU không tự động đúng với mọi activation:

- **GELU và SiLU/Swish:** thường có thể thử He như một baseline thực hành, nhưng hệ số truyền moment phụ thuộc phân phối đầu vào; không có lý do áp dụng chính xác công thức ReLU cho mọi trường hợp. Khi dùng các kiến trúc đã công bố, ưu tiên quy ước khởi tạo của kiến trúc và kiểm tra tín hiệu.
- **SELU:** trong mạng tự chuẩn hóa đáp ứng các điều kiện thiết kế riêng, thường cần **LeCun normal** với phương sai gần \(1/\operatorname{fan\_in}\), các điều kiện về kiến trúc và loại dropout phù hợp. Không mặc định He ReLU cho SELU.
- **Softmax:** thường là phép biến đổi ở đầu ra attention/classifier; cần khởi tạo **các phép chiếu tuyến tính dẫn tới softmax** theo thiết kế kiến trúc, không tính một fan riêng cho “lớp softmax”.
- **Gated activations** (ví dụ GLU) và recurrent networks có nhiều nhánh/gate: cần xem cơ chế nhân/chặn tín hiệu, shared weights, time depth và khởi tạo chuyên biệt.

## 6. So sánh bằng con số cụ thể

Xét **nn.Linear(256,128)** dùng trọng số shape [128,256]. Khi đó:

\[
f_{\text{in}}=256,\qquad f_{\text{out}}=128.
\]

**Xavier normal, gain 1:**

\[
\sigma_X=\sqrt{\frac{2}{256+128}}
=\sqrt{\frac1{192}}\approx 0.07217.
\]

**Xavier uniform, gain 1:**

\[
a_X=\sqrt{\frac{6}{384}}=0.125.
\]

**He normal cho ReLU, mode fan_in:**

\[
\sigma_H=\sqrt{\frac2{256}}\approx0.08839.
\]

**He uniform cho ReLU, mode fan_in:**

\[
a_H=\sqrt{\frac6{256}}\approx0.15309.
\]

Với tầng này, He ReLU có phương sai lớn hơn Xavier gain 1. Không thể kết luận cứ phương sai lớn hơn là tốt hơn: nếu tầng sau là tanh/sigmoid, preactivation quá lớn có thể làm activation bão hòa và gradient suy giảm.

### 6.1. Kiểm tra toán học cho mạng rộng đều

Với lớp **[128 → 128]** và đầu vào có moment bậc hai gần 1, giả sử các điều kiện phân tích được thỏa:

- **Xavier gain 1:** \(\sigma_w^2=1/128\). Preactivation có moment xấp xỉ 1; sau ReLU moment xấp xỉ **0,5**.
- **He fan_in cho ReLU:** \(\sigma_w^2=2/128\). Preactivation có moment xấp xỉ 2; sau ReLU moment xấp xỉ **1**.

Qua nhiều tầng ReLU không có normalization/residual, lựa chọn Xavier gain 1 có xu hướng giảm moment ở mỗi tầng. Đây là trực giác dẫn đến He. **Đó là một dự báo lý thuyết có giả định**, không phải bảo đảm RMS của mọi tầng bằng 1 trong một mạng hữu hạn.

Nếu dùng **Xavier với gain ReLU \(\sqrt2\)** trên tầng có fan-in = fan-out, phương sai thu được cũng bằng He fan_in ReLU. Khi fan-in và fan-out khác nhau, hai cách không nhất thiết trùng.

## 7. Bảng chọn khởi tạo theo tình huống

| Tầng hoặc hàm kích hoạt ngay sau tầng | Điểm xuất phát hợp lý | Điều kiện cần kiểm tra |
| --- | --- | --- |
| Linear không có activation hoặc head tuyến tính | Xavier gain 1 | Mục tiêu đầu ra, kích thước logits, quy ước kiến trúc |
| Tanh | Xavier, cân nhắc gain tanh theo thư viện | Độ bão hòa, độ sâu, phân phối đầu vào |
| Sigmoid | Xavier gain 1 cho baseline | Gradient nhỏ, activation không tâm 0, độ sâu |
| ReLU | He/Kaiming, fan_in, nonlinearity="relu" | Tỷ lệ kích hoạt bằng 0, residual và normalization |
| Leaky ReLU độ dốc \(\alpha\) | He/Kaiming với **negative_slope=\(\alpha\)** | Phải truyền đúng độ dốc đang dùng |
| PReLU | He dựa trên độ dốc ban đầu | Độ dốc sẽ được học; kiểm tra thay đổi trong train |
| GELU, SiLU | Theo khởi tạo của kiến trúc; có thể bắt đầu với He hoặc quy ước đã kiểm chứng | Không có gain chính xác chung cho mọi phân phối |
| SELU trong mạng tự chuẩn hóa | LeCun normal và thiết kế tương thích | Điều kiện self-normalizing, dropout và cấu trúc mạng |
| Conv2d + ReLU | He tính theo fan của kernel | Groups, cách lưu trọng số, số kênh |
| Mạng residual/Transformer | Theo quy ước của kiến trúc (có thể gồm scaling/zero-init đặc biệt) | Normalization, depth, thứ tự nhánh, các nhánh cộng |
| Mạng recurrent/gated | Kiểm tra khởi tạo từng gate và ma trận recurrent | Bước thời gian, trạng thái, vấn đề gradient dài hạn |

Quy tắc chọn không nên chỉ dựa trên **tên layer**. Phép khởi tạo phải tương thích với **phép tính tiếp theo**, chức năng của nhánh và hình học của trọng số. Một mạng hoàn chỉnh có thể dùng He cho tầng ẩn ReLU, Xavier cho head tuyến tính, đồng thời đặt bias hoặc tham số normalization theo quy ước riêng.

## 8. Triển khai đúng bằng PyTorch

PyTorch cung cấp các hàm trong **torch.nn.init**. Ví dụ dưới đây chỉ thao tác trên các tham số đã được khởi tạo, không cần dataset ngoài.

### 8.1. Xavier cho mạng dùng tanh

~~~python
import torch
from torch import nn

class TanhMLP(nn.Module):
    def __init__(self):
        super().__init__()
        self.network = nn.Sequential(
            nn.Linear(16, 64),
            nn.Tanh(),
            nn.Linear(64, 32),
            nn.Tanh(),
            nn.Linear(32, 2),
        )

        gain_tanh = nn.init.calculate_gain("tanh")
        for layer in self.network:
            if isinstance(layer, nn.Linear):
                # Hai tầng ẩn có tanh; head cuối là tuyến tính.
                gain = 1.0 if layer.out_features == 2 else gain_tanh
                nn.init.xavier_uniform_(layer.weight, gain=gain)
                nn.init.zeros_(layer.bias)

    def forward(self, x):
        return self.network(x)

torch.manual_seed(21)
tanh_model = TanhMLP()
out = tanh_model(torch.randn(8, 16))
assert out.shape == (8, 2)
~~~

Để sử dụng trong mạng thực, nên lựa chọn gain dựa trên **vị trí tầng và activation đi sau**, không chỉ dựa trên con số out_features như cách nhận diện head đơn giản trong ví dụ.

### 8.2. He cho mạng ReLU và Leaky ReLU

~~~python
import torch
from torch import nn

class ReLUNet(nn.Module):
    def __init__(self):
        super().__init__()
        self.features = nn.Sequential(
            nn.Linear(16, 64),
            nn.ReLU(),
            nn.Linear(64, 64),
            nn.ReLU(),
        )
        self.head = nn.Linear(64, 3)

        for layer in self.features:
            if isinstance(layer, nn.Linear):
                nn.init.kaiming_normal_(
                    layer.weight, mode="fan_in", nonlinearity="relu"
                )
                nn.init.zeros_(layer.bias)

        nn.init.xavier_uniform_(self.head.weight, gain=1.0)
        nn.init.zeros_(self.head.bias)

    def forward(self, x):
        return self.head(self.features(x))


class LeakyBlock(nn.Module):
    def __init__(self, negative_slope=0.1):
        super().__init__()
        self.linear = nn.Linear(64, 64)
        self.activation = nn.LeakyReLU(negative_slope=negative_slope)

        nn.init.kaiming_uniform_(
            self.linear.weight,
            a=negative_slope,
            mode="fan_in",
            nonlinearity="leaky_relu",
        )
        nn.init.zeros_(self.linear.bias)

    def forward(self, x):
        return self.activation(self.linear(x))


torch.manual_seed(7)
relu_model = ReLUNet()
assert relu_model(torch.randn(4, 16)).shape == (4, 3)

leaky_block = LeakyBlock(negative_slope=0.1)
assert leaky_block(torch.randn(4, 64)).shape == (4, 64)
~~~

Ở **kaiming_uniform_**, tham số **a** đại diện cho độ dốc phía âm khi **nonlinearity="leaky_relu"**. Đừng nhầm nó với biên phân phối uniform. Với **kaiming_normal_**, cũng có tham số **a** nếu muốn sử dụng Leaky ReLU.

### 8.3. Quy ước hướng ma trận là lỗi dễ bỏ qua

Các hàm Xavier/He của PyTorch giả định weight của Linear ở dạng **[fan_out, fan_in]**, dùng theo quy ước \(xW^\top\). Nếu người viết tự dùng một tensor có dạng **[fan_in, fan_out]** và forward là \(xW\), cần chuyển vị tensor khi áp dụng phép khởi tạo để suy luận fan cho đúng:

~~~python
import torch
from torch import nn

# Custom layer dùng x @ weight, weight có shape [in_features, out_features].
in_features, out_features = 256, 128
weight = nn.Parameter(torch.empty(in_features, out_features))

# Khởi tạo dựa trên bản nhìn chuyển vị [out_features, in_features].
# View transpose cùng chia sẻ storage nên vẫn cập nhật weight gốc.
nn.init.kaiming_normal_(
    weight.T, mode="fan_in", nonlinearity="relu"
)

x = torch.randn(8, in_features)
y = torch.relu(x @ weight)
assert y.shape == (8, out_features)
~~~

Nếu không chuyển vị ở trường hợp này, PyTorch có thể suy luận fan_in=128 và fan_out=256, dẫn đến hệ số khởi tạo khác dự định. Cách tốt nhất là thống nhất layout từ đầu và kiểm tra rõ ma trận nào đang được **nhân trực tiếp** hoặc **nhân chuyển vị**.

### 8.4. Đừng giả định khởi tạo mặc định là He ReLU chuẩn

Các layer PyTorch có cơ chế khởi tạo mặc định riêng, được thiết kế để hỗ trợ nhiều trường hợp. Không nên suy luận rằng việc gọi **nn.Linear** mặc định đồng nghĩa với việc đã chạy đúng **He normal ReLU**. Nếu thí nghiệm so sánh Xavier và He, hãy **ghi đè khởi tạo một cách tường minh** ở đúng các tầng và ghi lại mã thực hiện.

Tương tự, không có quy tắc “phải đặt mọi bias bằng 0” cho mọi kiến trúc: ví dụ một số mô hình recurrent sử dụng bias gate có chủ đích. Cần theo tài liệu kiến trúc khi sao chép thí nghiệm.

## 9. Đo activation và gradient thay vì chỉ tin vào công thức

### 9.1. Thí nghiệm thăm dò cùng một mạng ReLU sâu

Dưới đây là thí nghiệm **chạy được trên CPU** nhằm so sánh xu hướng độ lớn tín hiệu qua 10 lớp ReLU rộng 128, không có normalization hay residual. Mỗi mạng được khởi tạo theo cùng hạt giống, dùng **cùng đầu vào**; thay đổi duy nhất **phương pháp khởi tạo** của các tầng tuyến tính. Tập dữ liệu chỉ là tensor Gaussian tổng hợp để quan sát cơ chế, **không phải benchmark độ chính xác**.

~~~python
import torch
from torch import nn
from torch.nn import functional as F


def probe_initialization(method, x):
    torch.manual_seed(2026)
    layers = nn.ModuleList(
        [nn.Linear(128, 128, bias=False) for _ in range(10)]
    )

    with torch.no_grad():
        for layer in layers:
            if method == "xavier":
                nn.init.xavier_normal_(layer.weight, gain=1.0)
            elif method == "he":
                nn.init.kaiming_normal_(
                    layer.weight, mode="fan_in", nonlinearity="relu"
                )
            elif method == "tiny":
                nn.init.normal_(layer.weight, mean=0.0, std=0.01)
            else:
                raise ValueError("Unknown initialization method")

    a = x
    rms_by_layer = []
    for layer in layers:
        a = F.relu(layer(a))
        # RMS = sqrt(E[a**2]); không nhầm với std sau ReLU.
        rms_by_layer.append(a.square().mean().sqrt().item())

    loss = a.square().mean()  # Chỉ dùng để thăm dò backward.
    loss.backward()

    grad_first = layers[0].weight.grad.norm().item()
    grad_last = layers[-1].weight.grad.norm().item()
    return rms_by_layer, grad_first, grad_last


data_generator = torch.Generator().manual_seed(77)
x = torch.randn((512, 128), generator=data_generator)

for name in ("tiny", "xavier", "he"):
    rms, grad_first, grad_last = probe_initialization(name, x)
    print(
        name,
        "RMS first/last:", round(rms[0], 4), round(rms[-1], 4),
        "grad norm first/last:",
        round(grad_first, 6), round(grad_last, 6),
    )
~~~

**Cách đọc kết quả:**

- Khởi tạo rất nhỏ như **std=0,01** thường khiến hoạt động qua nhiều tầng suy giảm mạnh.
- **Xavier gain 1** trên chuỗi ReLU rộng đều thường cho xu hướng RMS giảm qua tầng.
- **He** thường giữ moment bậc hai ổn định hơn trong thiết lập lý tưởng, nhưng một lần chạy hữu hạn có thể dao động vì trọng số ngẫu nhiên, độ sâu và tương quan tín hiệu.
- Giá trị norm gradient phụ thuộc cả định nghĩa loss thăm dò. So sánh độ lớn phải hiểu **cùng loss, cùng đầu vào, cùng kiến trúc**; không kết luận gradient của He “tối ưu” chỉ từ một lần thăm dò.

Để kiểm tra xu hướng chung, hãy lặp các seed và lấy phân bố kết quả. Một mạng thực có residual, dropout, LayerNorm hoặc BatchNorm có thể cho xu hướng khác.

### 9.2. Diagnostic nên ghi trong huấn luyện thật

| Đại lượng | Cách quan sát | Tín hiệu cần điều tra |
| --- | --- | --- |
| Mean / RMS / std activation mỗi tầng | Forward hooks hoặc log có chọn lọc | Tầng sâu gần 0 hoặc tăng mạnh |
| Tỷ lệ ReLU bằng 0 | Tỷ lệ phần tử không dương sau activation | Nơ-ron có thể ít được kích hoạt; không tự kết luận đã chết |
| Norm gradient mỗi tầng | Gradient của trọng số sau backward | Gradient quá nhỏ/khác biệt nhiều bậc độ lớn hoặc không hữu hạn |
| Loss và validation metric | Đường cong theo bước/epoch | Phân kỳ, học rất chậm hoặc overfit |
| Parameter update / weight norm | Tỷ lệ thay đổi tham số theo tầng | Learning rate hoặc scaling không phù hợp |
| Nhiều seed | Mean, SD và các run thất bại | Khởi tạo hoạt động không ổn định |

**Gradient rất nhỏ chưa chắc do khởi tạo**: loss không đúng, lớp bị đóng băng, detach, saturation, lựa chọn optimizer, dữ liệu không chuẩn hóa hay vấn đề precision đều có thể gây ra. Hãy kiểm tra tensor theo thứ tự từ đầu vào đến loss và qua backward.

### 9.3. Khởi tạo và huấn luyện không cùng một thời điểm

Xavier/He quy định **phân phối ban đầu**; sau hàng nghìn bước cập nhật, trọng số không còn tuân theo phân phối đó. Vì vậy kết luận về khả năng học cần dựa vào **loss và metric khi huấn luyện**, không chỉ thống kê activation tại bước 0.

## 10. Chú ý khi áp dụng sang các kiến trúc và miền dữ liệu khác

| Ngữ cảnh | Tác dụng của khởi tạo | Điều cần lưu ý |
| --- | --- | --- |
| **Ảnh, CNN ReLU** | He thường là baseline phù hợp cho Conv2d + ReLU | fan kernel, stride không trực tiếp nằm trong công thức fan, groups và residual |
| **Âm thanh, CNN trên spectrogram** | Tương tự convolution trên ảnh với các trục thời gian/tần số | Nhiều kernel không vuông, đầu vào phổ cần chuẩn hóa hợp lý |
| **Văn bản, Transformer** | Các phép chiếu Q/K/V và MLP có nhiều nhánh cộng | Thứ tự LayerNorm, residual scaling, pretraining và quy ước riêng của kiến trúc |
| **Chuỗi thời gian, recurrent/gated** | Gradient đi qua cả chiều sâu và thời gian | Ma trận recurrent, gate, truncation, normalization và độ dài chuỗi |
| **Đồ thị, GNN** | Phép chiếu/MLP có thể dùng Xavier hoặc He theo activation | Tổng hợp láng giềng làm thay đổi độ lớn theo bậc nút; normalization/aggregation quan trọng |
| **Mạng rất sâu với skip connection** | Các nhánh residual có thể được scale hoặc zero-init một phần | Tổng nhiều nhánh thay đổi moment, cần quan sát đầu ra toàn block |

**Ví dụ GNN:** Nếu một tầng lấy **tổng** đặc trưng láng giềng, số lượng láng giềng lớn có thể làm độ lớn activation tăng. Lúc này chọn đúng fan-in của Linear không tự sửa vấn đề liên quan **bậc nút**; phải xem normalization hoặc cách tổng hợp **mean/sum/attention**.

**Ví dụ Transformer:** Nhiều mô hình dùng LayerNorm, nhánh residual, GELU và embedding. Không nên thay toàn bộ chiến lược khởi tạo pretrained bằng He cho ReLU chỉ vì bên trong có Linear. Với mô hình đã pretrained, thay khởi tạo của trọng số đã học sẽ **xóa tri thức**; chỉ khởi tạo các tầng mới khi cần, theo thiết kế fine-tuning.

## 11. Các lỗi phổ biến khi triển khai

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng Xavier gain 1 cho chuỗi ReLU rất sâu mà không đo tín hiệu | Có thể suy giảm moment qua nhiều tầng | Thử He fan_in, theo dõi RMS và gradient |
| Dùng He ReLU cho tanh/sigmoid mà không kiểm tra saturation | Preactivation có thể lớn, giảm gradient | Thử Xavier phù hợp, kiểm tra phân phối z |
| Nhầm fan_in/fan_out của ma trận [in,out] | Phương sai khởi tạo sai | Biết rõ forward dùng x @ W hay x @ W.T; chuyển vị khi cần |
| Truyền sai negative_slope của Leaky ReLU | Gain không khớp activation | Đồng bộ slope trong activation và initializer |
| Khởi tạo mọi weight cùng một hằng số | Nơ-ron đối xứng, học đặc trưng trùng nhau | Phá đối xứng bằng khởi tạo ngẫu nhiên phù hợp |
| Ghi đè trọng số pretrained khi thêm head mới | Mất biểu diễn đã học | Chỉ khởi tạo tầng mới hoặc làm theo chiến lược đã định |
| Dùng một seed rồi kết luận phương pháp tốt nhất | Kết quả có thể do một lần chạy may mắn | So nhiều seed, báo độ biến thiên |
| So MLP với learning rate khác nhau mà không kiểm soát ngân sách tuning | Không phân biệt hiệu ứng khởi tạo và tối ưu | Cố định các yếu tố khi làm ablation, ghi cấu hình |
| Chỉ xem training loss mà bỏ validation | Có thể đạt loss thấp nhưng tổng quát kém | Đánh giá validation và test theo giao thức tách biệt |

## 12. Thiết kế một ablation công bằng về khởi tạo

Để đánh giá khởi tạo nào phù hợp hơn cho một MLP ReLU phân loại, cần thiết kế thí nghiệm có kiểm soát:

1. **Cố định** dữ liệu, split train/validation/test, kiến trúc, normalization, batch size, optimizer, learning rate, lịch giảm, augmentation và số bước.
2. Thay **duy nhất chiến lược khởi tạo trọng số tầng ẩn**: Xavier gain 1, Xavier gain ReLU, He fan_in. Giữ quy tắc bias và tầng đầu ra giống nhau hoặc ghi rõ ngoại lệ.
3. Chạy **nhiều seed** cho từng cấu hình; lý tưởng là ghép cặp seed giữa các cấu hình và lưu cả seed tạo dữ liệu, khởi tạo và thứ tự minibatch.
4. Ghi **RMS activation/gradient ở bước đầu**, learning curve, tỷ lệ run phân kỳ, validation accuracy/F1 và thời gian tới ngưỡng hiệu quả.
5. Chọn chiến lược/hyperparameter bằng **validation**, sau đó đánh giá **test** theo giao thức chốt trước. Không xem test sau mỗi lần thử để quyết định tiếp.
6. Khi có thể, báo cáo **mean ± độ lệch chuẩn (SD)** và khoảng tin cậy hoặc phân tích bất định thích hợp; ghi điều kiện máy/hệ thống và giới hạn.

Ví dụ bảng dưới đây chỉ để tập **diễn giải**, không phải số đo thực tế:

| Khởi tạo tầng ẩn ReLU | Validation accuracy ↑ (%) | Run không hội tụ / 5 | Ghi chú |
| --- | ---: | ---: | --- |
| Normal std=0,01 | 72,0 ± 3,1 | 2 | Tín hiệu ban đầu có thể rất nhỏ |
| Xavier gain 1 | 84,2 ± 1,4 | 0 | Chưa bù rõ suy giảm moment của ReLU |
| Xavier gain ReLU \(\sqrt2\) | 86,0 ± 0,8 | 0 | Với tầng rộng bằng nhau, phương sai trùng He |
| He fan_in ReLU | **86,1 ± 0,7** | 0 | Trong thiết lập minh họa tương đối ổn định |

**Phân tích:** He hơn Xavier gain 1 là \(86,1-84,2=1,9\) **điểm phần trăm** trong bảng giả định. Mức chênh **0,1 điểm** giữa He và Xavier gain ReLU không chứng minh He tốt hơn có ý nghĩa thống kê. Mean ± SD trên 5 seed cũng **không tự động là CI 95%**. Hơn nữa, ablation này chỉ minh họa mạng ReLU và giao thức cụ thể; không suy rộng sang SELU, Transformer, LSTM hay CNN có normalization khác.

## 13. Bài tập có lời giải tự đối chiếu

Hãy làm phần câu hỏi trước, sau đó so với đáp án. Mọi con số dùng quy ước chuẩn của Linear/Conv2d không chia nhóm, bias không ảnh hưởng công thức fan.

### Câu hỏi

1. Một tầng **nn.Linear(256,128)** có trọng số shape nào? fan-in và fan-out lần lượt là bao nhiêu?
2. Với tầng ở câu 1, tính độ lệch chuẩn của **Xavier normal (gain 1)** và **He normal fan_in cho ReLU**; tính biên uniform của Xavier.
3. Một chuỗi nhiều tầng ReLU, mỗi tầng có fan-in = fan-out = 64. Với đầu vào moment bậc hai gần 1, so sánh moment đầu ra sau **một** tầng khi dùng Xavier gain 1 và He fan_in (giả định phân phối preactivation đối xứng).
4. Leaky ReLU có độ dốc âm \(\alpha=0.1\), fan-in=100. Tính gain và độ lệch chuẩn He normal fan_in.
5. **Conv2d(16,32,kernel_size=3)** không chia nhóm có fan-in, fan-out bằng bao nhiêu? Độ lệch chuẩn He normal là bao nhiêu?
6. Một mô hình có **nn.Linear(32,64)** rồi ReLU, nhưng người viết dùng **weight** tùy chỉnh shape [32,64] và thực hiện **x @ weight**. Nên lưu ý gì khi gọi hàm khởi tạo Kaiming của PyTorch?
7. Vì sao **khởi tạo tất cả trọng số bằng 0** và **đặt bias bằng 0** không phải hai quyết định tương đương?
8. Trong một mạng rất sâu với GELU, LayerNorm và residual, vì sao không nên chọn phương sai He ReLU cho tất cả Linear chỉ dựa trên tên GELU?
9. Nếu thí nghiệm cho validation accuracy He cao hơn Xavier 0,2 điểm phần trăm trên một seed, ta có thể kết luận He tốt hơn không? Cần bổ sung gì?
10. Mạng GNN dùng phép tổng láng giềng khiến activation của nút bậc lớn tăng mạnh. Chọn Xavier thay He có đủ để giải quyết nguyên nhân không?

### Tự đối chiếu

1. Trọng số có shape **[128,256]** theo [out_features,in_features]. **fan-in=256**, **fan-out=128**.
2. Xavier normal: \(\sqrt{2/(256+128)}\approx0.07217\). He normal: \(\sqrt{2/256}\approx0.08839\). Xavier uniform có biên \(a=\sqrt{6/384}=0.125\).
3. Xavier gain 1 có phương sai trọng số \(1/64\); preactivation có moment gần 1, sau ReLU còn khoảng **0,5**. He có phương sai \(2/64\); preactivation moment gần 2, sau ReLU còn khoảng **1**. Đây là moment bậc hai, **không phải chính xác phương sai của activation ReLU**.
4. Gain \(g=\sqrt{2/(1+0.1^2)}\approx1.4072\). He normal \(\sigma=\sqrt{2/(1.01\cdot100)}\approx0.1407\).
5. fan-in \(=16\cdot3\cdot3=144\), fan-out \(=32\cdot3\cdot3=288\). He normal ReLU fan_in có \(\sigma=\sqrt{2/144}\approx0.1179\).
6. PyTorch thường suy luận fan từ trọng số có dạng **[out,in]**. Với trọng số custom dạng **[in,out]** dùng nhân trực tiếp, nên áp dụng initializer cho **weight.T** hoặc tổ chức lại layout để tính đúng fan.
7. Weight bằng 0 có thể giữ các nơ-ron đồng nhất về hành vi/gradient; bias bằng 0 cùng trọng số ngẫu nhiên vẫn cho phép các nơ-ron học đặc trưng khác nhau.
8. GELU không có cùng công thức moment đơn giản như ReLU; residual/norm thay đổi dòng tín hiệu. Cần theo khởi tạo của kiến trúc hoặc so sánh có kiểm soát, đo activation và gradient.
9. **Chưa thể kết luận.** Cần nhiều seed, ngân sách tuning và split công bằng, báo chênh lệch cùng độ bất định, đánh giá test sau khi chọn phương pháp bằng validation.
10. **Không đủ.** Nguyên nhân có thể đến từ **phép cộng nhiều láng giềng** và phân bố bậc nút; phải xem chuẩn hóa/lấy trung bình/attention, cơ chế message passing và metric theo nhóm bậc.

## 14. Checklist thực hành trước khi huấn luyện

- [ ] Đã xác định activation ngay sau từng tầng cần khởi tạo.
- [ ] Đã ghi **fan-in/fan-out** theo cách tensor thực sự được lưu và nhân.
- [ ] Xavier/He được chọn có lý do từ activation và hướng truyền tín hiệu; gain/mode/slope được ghi tường minh.
- [ ] Tầng đầu ra, bias, LayerNorm/BatchNorm, residual, pretrained weights và các gate được xử lý theo đúng kiến trúc.
- [ ] Không khởi tạo đồng nhất tất cả các ma trận trọng số dẫn đến đối xứng giữa nơ-ron.
- [ ] Đã thăm dò shape, RMS activation, gradient và giá trị không hữu hạn trước khi huấn luyện dài.
- [ ] Có seed, cấu hình, phiên bản thư viện và split cố định cho so sánh.
- [ ] Kết luận về cải thiện được hỗ trợ bằng metric validation/test đúng vai trò, độ biến thiên và chi phí tính toán.

**Kết luận học tập:** Xavier dùng cả fan-in và fan-out để dung hòa độ lớn tín hiệu qua hai hướng, phù hợp làm điểm xuất phát cho các tầng gần tuyến tính hoặc tanh. He bù đặc điểm của ReLU và Leaky ReLU, thường chọn fan_in để kiểm soát truyền thuận. Cả hai đều dựa trên giả định xấp xỉ tại thời điểm khởi tạo; lựa chọn tốt cần đúng layout tensor, đúng activation, đúng kiến trúc và được kiểm chứng bằng activation, gradient cùng kết quả huấn luyện thực nghiệm.
