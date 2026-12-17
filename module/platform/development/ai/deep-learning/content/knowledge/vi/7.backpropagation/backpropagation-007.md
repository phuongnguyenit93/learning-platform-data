# Phân tích gradient biến mất, bùng nổ và dòng gradient qua mạng sâu

> **Học phần:** AI_DEEP_LEARNING  
> **Chương:** Lan truyền ngược  
> **Bối cảnh:** Thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, biểu diễn và tối ưu bằng kết quả thực nghiệm.

Trong một mạng nơ-ron sâu, dự đoán đi từ đầu vào qua nhiều tầng đến hàm mất mát (*forward*), còn tín hiệu dùng để cập nhật tham số đi theo chiều ngược lại (*backpropagation*). Gradient có thể **giảm dần tới mức rất nhỏ**, **khuếch đại tới mức bất ổn**, hoặc bị ngắt hoàn toàn do một thao tác trong chương trình. Ba vấn đề này đều có thể làm mô hình học chậm, khó hội tụ hoặc không học, nhưng cơ chế và cách khắc phục khác nhau.

Ví dụ, bộ phân loại ảnh có loss gần như không giảm có thể gặp gradient biến mất ở các tầng đầu; mạng dự báo chuỗi dài có thể gặp gradient bùng nổ khi lan qua nhiều bước thời gian; còn mô hình Transformer nhiều tầng có thể huấn luyện ổn định hơn nhờ đường nối tắt (*residual connection*) và cách đặt normalization. Hiểu **dòng gradient qua mạng** giúp đánh giá kiến trúc và tối ưu bằng phép đo thay vì chỉ thay learning rate theo cảm tính.

**Mục tiêu sau bài học:** người học có thể suy ra tích các Jacobian khi backpropagate; phân biệt gradient nhỏ, gradient lớn và gradient bị ngắt; chẩn đoán vấn đề qua từng tầng; áp dụng khởi tạo, kích hoạt, residual, normalization, clipping và điều chỉnh phép tối ưu; thiết kế thí nghiệm so sánh các giải pháp cho mạng sâu.

## 1. Dòng gradient bắt đầu từ quy tắc dây chuyền

### 1.1. Một mạng truyền thẳng nhiều tầng

Với \(L\) tầng, đặt \(\mathbf h_0=\mathbf x\) và:

\[
\mathbf z_{\ell}=W_{\ell}\mathbf h_{\ell-1}+\mathbf b_{\ell},
\qquad
\mathbf h_{\ell}=\phi_{\ell}(\mathbf z_{\ell}),
\quad \ell=1,\ldots,L.
\]

Đầu ra \(\mathbf h_L\) được so với nhãn \(\mathbf y\) bằng loss \(\mathcal L(\mathbf h_L,\mathbf y)\). Backpropagation dùng quy tắc dây chuyền để tính \(\partial\mathcal L/\partial W_\ell\) và \(\partial\mathcal L/\partial \mathbf b_\ell\) từ tầng cuối về tầng đầu.

Đặt \(\boldsymbol\delta_\ell=\partial\mathcal L/\partial\mathbf z_\ell\), ta có:

\[
\boldsymbol\delta_\ell
=
\left(W_{\ell+1}^{\top}\boldsymbol\delta_{\ell+1}\right)
\odot\phi'_{\ell}(\mathbf z_\ell),
\]

\[
\frac{\partial\mathcal L}{\partial W_\ell}
=\boldsymbol\delta_\ell\mathbf h_{\ell-1}^{\top},
\qquad
\frac{\partial\mathcal L}{\partial\mathbf b_\ell}
=\boldsymbol\delta_\ell.
\]

Trong các công thức trên, \(\odot\) là phép nhân theo phần tử. Với minibatch, gradient được tổng hợp theo quy tắc giảm loss đã chọn (ví dụ trung bình trên batch). **Tín hiệu ở tầng đầu phải đi qua nhiều lần nhân với ma trận trọng số và đạo hàm kích hoạt.**

~~~mermaid
flowchart LR
    X["x = h0"] --> H1["Tầng 1<br/>W1, φ1"]
    H1 --> H2["Tầng 2<br/>W2, φ2"]
    H2 --> HL["Tầng L<br/>WL, φL"]
    HL --> LOSS["Loss"]
    LOSS -. "Gradient" .-> HL
    HL -. "Gradient qua Jacobian" .-> H2
    H2 -. "Gradient qua Jacobian" .-> H1
~~~

Để hiểu rõ hơn, xét \(J_\ell=\partial\mathbf h_\ell/\partial\mathbf h_{\ell-1}\), **Jacobian** của tầng \(\ell\). Với cột gradient và quy ước đang dùng:

\[
\frac{\partial\mathcal L}{\partial\mathbf h_k}
=J_{k+1}^{\top}J_{k+2}^{\top}\cdots J_L^{\top}
\frac{\partial\mathcal L}{\partial\mathbf h_L}.
\]

Đây là biểu thức trung tâm của bài. Dù từng tầng có đạo hàm hữu hạn, **tích của rất nhiều Jacobian** vẫn có thể có độ lớn quá nhỏ hoặc quá lớn theo một số hướng trong không gian.

### 1.2. Ví dụ một chiều: hiệu ứng nhân lặp

Giả sử một chuỗi đơn giản:

\[
h_{\ell}=a\,h_{\ell-1},
\qquad
h_L=a^Lh_0.
\]

Nếu lấy \(\mathcal L=h_L\) cho ví dụ toán học, thì:

\[
\frac{\partial\mathcal L}{\partial h_0}=a^L.
\]

| Hệ số mỗi tầng | Sau 5 tầng | Sau 20 tầng | Diễn giải |
|---:|---:|---:|---|
| \(a=0{,}5\) | \(0{,}03125\) | \(\approx9{,}54\times10^{-7}\) | Tín hiệu gần như mất đi |
| \(a=1\) | \(1\) | \(1\) | Không đổi trong ví dụ vô hướng |
| \(a=1{,}5\) | \(\approx7{,}59\) | \(\approx3\,325{,}26\) | Tín hiệu phóng đại nhanh |

Đây là **mô hình minh họa**, không phải công thức kết luận mọi mạng có gradient bằng \(a^L\). Trong mạng thật, Jacobian là ma trận; hướng của gradient, các phép cộng trên nhiều nhánh, normalization, phép loss và phân phối dữ liệu đều ảnh hưởng.

### 1.3. Jacobian và điều kiện ổn định

Nếu dùng chuẩn toán tử (spectral norm) \(\lVert J\rVert_2\), có chặn trên:

\[
\left\lVert\frac{\partial\mathcal L}{\partial\mathbf h_k}\right\rVert_2
\le
\left(\prod_{\ell=k+1}^{L}\lVert J_\ell\rVert_2\right)
\left\lVert\frac{\partial\mathcal L}{\partial\mathbf h_L}\right\rVert_2.
\]

Khi nhiều Jacobian co mạnh những hướng liên quan, gradient theo các hướng đó có thể biến mất. Khi nhiều Jacobian khuếch đại mạnh và các hướng khuếch đại được duy trì qua các tầng, gradient có thể bùng nổ. **Chỉ một chặn trên lớn không chứng minh gradient thực tế sẽ bùng nổ**, vì các hướng của ma trận có thể triệt tiêu hoặc quay khác nhau. Phân tích giá trị kỳ dị (*singular values*) và đo gradient thực tế giúp đánh giá chính xác hơn.

Mục tiêu thường là giữ các tín hiệu và gradient ở thang đo **đủ ổn định** khi đi qua nhiều tầng, chứ không bắt buộc gradient mọi tầng có đúng cùng độ lớn.

## 2. Gradient biến mất (vanishing gradient)

### 2.1. Định nghĩa và biểu hiện

**Gradient biến mất** xảy ra khi độ lớn gradient truyền tới các tham số hoặc biểu diễn phía đầu mạng trở nên rất nhỏ so với mức cần thiết để tối ưu. Những dấu hiệu thường gặp:

- Loss trên train giảm chậm hoặc chững lại dù mô hình có đủ khả năng biểu diễn.
- Các tầng gần đầu vào có gradient rất nhỏ, trong khi tầng cuối vẫn có gradient.
- Tham số ở tầng đầu thay đổi rất ít sau nhiều bước.
- Với RNN xử lý chuỗi dài, mô hình học tốt quan hệ ngắn hạn nhưng khó học phụ thuộc xa.

Một tensor gradient nhỏ **không tự chứng minh có lỗi**: gần điểm tối ưu, gradient nhỏ là bình thường; tham số bị đóng băng không có gradient cũng là hành vi có chủ đích. Cần xem đồng thời loss, metric, phân phối activation và mức cập nhật tham số theo thời gian.

### 2.2. Sigmoid/tanh và hiện tượng bão hòa

Hàm sigmoid:

\[
\sigma(z)=\frac{1}{1+e^{-z}},
\qquad
\sigma'(z)=\sigma(z)(1-\sigma(z))\le\frac14.
\]

Nếu nhiều tầng sigmoid liên tiếp, các đạo hàm này có thể co gradient mạnh, nhất là khi \(|z|\) lớn khiến sigmoid gần 0 hoặc 1. Trong một chuỗi lý tưởng với trọng số tuyến tính có đạo hàm bằng 1 và mỗi tầng đúng tại \(z=0\), phần đạo hàm kích hoạt sau \(12\) tầng là:

\[
(0{,}25)^{12}\approx5{,}96\times10^{-8}.
\]

**Lưu ý:** trọng số, các nhánh và loss vẫn tham gia tích Jacobian; không thể lấy \(0{,}25^{12}\) làm độ lớn gradient chính xác của một mạng sigmoid tùy ý.

Tanh có miền giá trị \((-1,1)\) và đạo hàm:

\[
\tanh'(z)=1-\tanh^2(z).
\]

Đạo hàm tanh gần 1 tại \(z=0\) nhưng cũng tiến gần 0 khi \(|z|\) lớn. Tanh thường có ưu điểm đầu ra quanh 0, song vẫn gặp bão hòa trong mạng đủ sâu hoặc phân phối tiền kích hoạt không phù hợp.

### 2.3. ReLU giúp ở đâu và có giới hạn gì?

\[
\operatorname{ReLU}(z)=\max(0,z),\qquad
\operatorname{ReLU}'(z)=
\begin{cases}
0,&z<0,\\
1,&z>0.
\end{cases}
\]

Với \(z>0\), ReLU không nhân thêm hệ số kích hoạt nhỏ hơn 1, giúp giảm một nguồn co gradient so với sigmoid bão hòa. Nhưng ReLU **không đảm bảo toàn bộ dòng gradient ổn định**: trọng số vẫn có thể làm tích Jacobian co/phóng đại, còn những nơ-ron liên tục nhận \(z<0\) không nhận gradient qua nhánh ReLU tại các mẫu đó (*dying ReLU*).

Các biến thể như Leaky ReLU hoặc GELU thay đổi cách đạo hàm ứng xử nhưng không phải giải pháp bảo đảm mọi mạng sâu đều học tốt. Lựa chọn activation cần đi cùng cách khởi tạo, normalization, kiến trúc và thực nghiệm.

## 3. Gradient bùng nổ (exploding gradient)

### 3.1. Định nghĩa và dấu hiệu

**Gradient bùng nổ** xảy ra khi gradient khuếch đại lớn qua nhiều phép biến đổi, dẫn đến cập nhật quá mạnh hoặc bất ổn. Các dấu hiệu:

- Loss tăng vọt sau vài bước, dao động thất thường hoặc thành `NaN`/`Inf`.
- Global gradient norm đột nhiên tăng nhiều bậc độ lớn.
- Weight norm hoặc update norm tăng bất thường.
- Một số batch hoặc chuỗi dài làm mô hình mất ổn định, dù batch ngắn vẫn học được.

Gradient lớn có thể là tín hiệu hợp lệ của dữ liệu khó, loss được nhân hệ số lớn hoặc quy tắc `sum` thay vì `mean`. Cần phân biệt **gradient thật sự không ổn định do kiến trúc** với **gradient có thang đo lớn do định nghĩa loss**.

### 3.2. Cơ chế trong mạng hồi quy và chuỗi thời gian

Với RNN tối giản:

\[
\mathbf h_t=\phi(W_h\mathbf h_{t-1}+W_x\mathbf x_t+\mathbf b),
\]

gradient từ thời điểm \(T\) về thời điểm \(t\) chứa một tích Jacobian:

\[
\frac{\partial\mathbf h_T}{\partial\mathbf h_t}
=
J_TJ_{T-1}\cdots J_{t+1}.
\]

Khi số bước thời gian dài, tích này có thể co hoặc khuếch đại theo những hướng khác nhau. Nếu trong ví dụ tuyến tính \(\mathbf h_t=W_h\mathbf h_{t-1}\), ta được \(W_h^{T-t}\). Độ lớn phụ thuộc lũy thừa ma trận, giá trị riêng, giá trị kỳ dị và tính chất ma trận, không thể suy từ một hệ số đơn giản trong mọi trường hợp.

Vấn đề lan truyền qua thời gian tương tự lan truyền qua **chiều sâu** của mạng feedforward. Với LSTM/GRU, các cổng có thể duy trì đường truyền thông tin và gradient hữu ích hơn qua các khoảng dài, nhưng chúng không tự động loại bỏ mọi trường hợp gradient biến mất/bùng nổ.

### 3.3. Tại sao một loss trở thành NaN?

`NaN` có thể xuất hiện vì gradient bùng nổ, nhưng cũng có thể do dữ liệu không hữu hạn, chia cho 0, `log(0)`, `exp` quá lớn, phép toán không ổn định hoặc cấu hình mixed precision sai. Do đó:

1. Kiểm tra `torch.isfinite` trên dữ liệu, logit, loss và gradient.
2. Kiểm tra learning rate và cách reduce loss.
3. Theo dõi gradient norm trước khi clipping, kể cả các batch gây lỗi.
4. Xem phép toán gây số không hữu hạn, dùng hàm loss ổn định về số học.
5. Với AMP, xác định gradient đã được unscale đúng trước khi clip hoặc kiểm tra.

Không nên cho rằng chỉ cần clipping là đủ nếu bản thân forward đã sinh `Inf`.

## 4. Dòng gradient qua residual connections

### 4.1. Đường đi tắt và tổng Jacobian

Một residual block điển hình có dạng:

\[
\boxed{\mathbf h_{\ell}=\mathbf h_{\ell-1}+F_\ell(\mathbf h_{\ell-1})}.
\]

Gradient của output theo input block là:

\[
\boxed{
\frac{\partial\mathbf h_\ell}{\partial\mathbf h_{\ell-1}}
=I+J_{F_\ell}(\mathbf h_{\ell-1}).
}
\]

Thành phần \(I\) tạo **đường đi trực tiếp** cho gradient bên cạnh nhánh biến đổi \(F_\ell\).

~~~mermaid
flowchart LR
    X["h trước block"] --> F["F(h): các tầng học"]
    X --> ADD["Cộng"]
    F --> ADD
    ADD --> Y["h sau block"]
~~~

Giả sử \(F_\ell\) ban đầu tạo biến đổi nhỏ, Jacobian có thể gần \(I\), giúp gradient qua nhiều block ít bị co mạnh hơn so với khi phải liên tục nhân riêng các Jacobian của những tầng phi tuyến. Nhờ đó, residual connection thường giúp tối ưu mạng sâu.

**Không phải bảo đảm toán học rằng gradient không biến mất/bùng nổ:** nếu \(J_{F_\ell}\) có trị riêng/hướng bất lợi, \(I+J_{F_\ell}\) vẫn có thể co hoặc khuếch đại. Trong kiến trúc thực, scaling residual, vị trí normalization và cách khởi tạo đều ảnh hưởng.

### 4.2. So sánh plain block và residual block

| Kiến trúc | Forward | Đường backprop qua block | Hệ quả |
|---|---|---|---|
| Plain | \(\mathbf h'=F(\mathbf h)\) | \(J_F^\top\) | Gradient phải đi qua toàn bộ phép biến đổi |
| Residual | \(\mathbf h'=\mathbf h+F(\mathbf h)\) | \((I+J_F)^\top\) | Có thêm đường identity |
| Scaled residual | \(\mathbf h'=\mathbf h+\alpha F(\mathbf h)\) | \((I+\alpha J_F)^\top\) | Có thể điều tiết độ lớn nhánh biến đổi |

Khi số chiều không khớp, đường skip có thể cần phép chiếu \(P\mathbf h\), khi đó Jacobian nhánh skip là \(P\), **không còn là identity**. Không thể dùng công thức \(I+J_F\) nếu đầu vào và đầu ra khác shape mà không có ánh xạ tương ứng.

Residual không phải phép chia nhỏ loss hoặc tự động làm gradient clipping. Nó là **quyết định kiến trúc về đường truyền thông tin**; clipping xử lý độ lớn gradient sau backward.

## 5. Khởi tạo trọng số và hàm kích hoạt

Nếu trọng số quá nhỏ, tín hiệu forward và backward có thể co dần; nếu quá lớn, activation và gradient có thể khuếch đại hoặc bão hòa. Khởi tạo phù hợp nhằm giữ phương sai tín hiệu ở mức hợp lý qua các tầng vào giai đoạn đầu huấn luyện.

### 5.1. Xavier/Glorot cho tầng tuyến tính với kích hoạt phù hợp

Với `fan_in` đầu vào và `fan_out` đầu ra, một cách khởi tạo Xavier/Glorot thường dùng có phương sai:

\[
\operatorname{Var}(W_{ij})\approx
\frac{2}{\mathrm{fan\_in}+\mathrm{fan\_out}}.
\]

Đây là lựa chọn thường gặp với tanh hoặc các trường hợp cần cân bằng phương sai hai phía. Công thức là **heuristic từ giả định thống kê**, không phải điều kiện đủ để mọi mạng hội tụ.

### 5.2. He/Kaiming cho ReLU

Với ReLU, một cách khởi tạo He thông dụng (dạng forward) có:

\[
\operatorname{Var}(W_{ij})\approx\frac{2}{\mathrm{fan\_in}}.
\]

Trực giác: ReLU đưa các giá trị âm về 0, vì thế phương sai cần được điều chỉnh theo sự mất một phần tín hiệu. PyTorch có hàm `torch.nn.init.kaiming_normal_`; khi dùng các biến thể activation, cần lựa chọn tham số `nonlinearity` và `mode` phù hợp.

~~~python
import torch
from torch import nn

def initialize_mlp(model):
    for layer in model.modules():
        if isinstance(layer, nn.Linear):
            nn.init.kaiming_normal_(layer.weight, mode="fan_in",
                                    nonlinearity="relu")
            nn.init.zeros_(layer.bias)

model = nn.Sequential(
    nn.Linear(16, 64),
    nn.ReLU(),
    nn.Linear(64, 64),
    nn.ReLU(),
)
initialize_mlp(model)
~~~

Trong mạng thực, không phải mọi tầng đều là ReLU. Tầng cuối sigmoid/logit, attention projection hoặc kiến trúc đặc biệt có thể phù hợp với các lựa chọn khởi tạo khác. Cần xem từng phép biến đổi và vị trí activation, không áp dụng một công thức máy móc cho mọi tham số.

### 5.3. Khởi tạo trực giao và kiến trúc rất sâu

Khởi tạo trực giao có thể hỗ trợ duy trì một số chuẩn theo hướng khi dùng ma trận phù hợp, đặc biệt được cân nhắc cho trọng số hồi quy trong RNN. Tuy nhiên, nonlinearity, kích thước ma trận và việc lặp qua thời gian vẫn ảnh hưởng. Một số residual network còn dùng cách làm nhỏ hoặc khởi tạo gần 0 ở cuối nhánh residual để ban đầu block gần identity.

**Kết luận thực hành:** khởi tạo tốt giúp đặt điều kiện ban đầu thuận lợi; nó không thay thế learning rate hợp lý, chuẩn hóa, cơ chế skip, chất lượng dữ liệu hoặc kiểm chứng bằng gradient norm.

## 6. Normalization, activation và vị trí của chúng

### 6.1. BatchNorm và LayerNorm

**Batch normalization (BatchNorm)** chuẩn hóa theo thống kê của các trục quy định và sử dụng các tham số scale/shift có thể học được. Nó có thể giúp tối ưu ổn định, nhưng phụ thuộc cách gom batch, kích thước batch và sự khác biệt train/eval.

**Layer normalization (LayerNorm)** thường chuẩn hóa trên các chiều đặc trưng của **từng mẫu hoặc token**, không dựa vào thống kê giữa các mẫu theo cùng cách như BatchNorm; vì thế phổ biến ở mô hình chuỗi và Transformer. Cả hai làm thay đổi Jacobian của khối, có thể cải thiện điều kiện tối ưu, nhưng không đảm bảo chặn gradient ở mọi tình huống.

| Yếu tố | BatchNorm | LayerNorm |
|---|---|---|
| Thống kê chuẩn hóa | Theo batch và các trục liên quan với loại layer | Theo các trục đặc trưng chỉ định trên từng phần tử nhóm |
| Trường hợp phổ biến | CNN, batch đủ ổn định | Transformer, xử lý chuỗi, batch thay đổi |
| Cần lưu ý | Batch nhỏ, khác phân phối train/eval, running statistics | Chọn đúng `normalized_shape`, vị trí trong residual block |
| Gradient | Ảnh hưởng qua chuẩn hóa và scale có thể học | Tương tự, nhưng cấu trúc phụ thuộc khác |

Ở RNN, GNN và batch ít mẫu, các lựa chọn khác như GroupNorm, RMSNorm hoặc cơ chế normalization chuyên biệt có thể phù hợp hơn tùy kiến trúc.

### 6.2. Pre-norm và post-norm trong residual stack

Hai cách đặt normalization thường được thảo luận trong Transformer:

\[
\text{Pre-norm:}\quad
\mathbf h'=\mathbf h+F(\operatorname{Norm}(\mathbf h)),
\]

\[
\text{Post-norm:}\quad
\mathbf h'=\operatorname{Norm}(\mathbf h+F(\mathbf h)).
\]

Với pre-norm, đường identity từ \(\mathbf h\) sang \(\mathbf h'\) trực tiếp hơn trong biểu thức Jacobian; điều này thường hữu ích cho mạng rất sâu. Post-norm đưa phép chuẩn hóa **sau phép cộng**, nên gradient qua toàn khối còn chịu Jacobian của Norm. Tính hiệu quả còn phụ thuộc cấu trúc attention/MLP, residual scaling, khởi tạo và huấn luyện thực tế.

Không nên kết luận từ tên “pre-norm” rằng mọi biến thể đều có metric test tốt hơn. Cần so sánh khả năng hội tụ, gradient theo tầng, memory/latency và chất lượng cuối cùng trên cùng dữ liệu.

## 7. Gradient clipping: kiểm soát bước cập nhật lớn

Gradient clipping thường hữu ích khi một số minibatch hoặc đoạn chuỗi làm gradient quá lớn. Với vector gradient gộp của các tham số \(\mathbf g\), clipping theo chuẩn \(L_2\) toàn cục với ngưỡng \(c>0\) là:

\[
\boxed{
\tilde{\mathbf g}
=\mathbf g\min\left(1,\frac{c}{\lVert\mathbf g\rVert_2}\right).
}
\]

Nếu norm không vượt ngưỡng, gradient giữ nguyên; nếu vượt, nó được nhân cùng một tỷ lệ để norm sau clip gần \(c\). Trường hợp norm bằng 0 có thể xử lý giữ nguyên gradient, tránh phép chia cho 0 trong cài đặt thực tế.

Ví dụ: \(\mathbf g=(3,4)\) có norm 5; chọn \(c=1\) cho \(\tilde{\mathbf g}=(0{,}6,0{,}8)\), norm bằng 1.

~~~python
import torch
from torch import nn

model = nn.Sequential(nn.Linear(4, 8), nn.ReLU(), nn.Linear(8, 1))
optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)
loss_fn = nn.MSELoss()

x = torch.randn(16, 4)
target = torch.randn(16, 1)

optimizer.zero_grad(set_to_none=True)
prediction = model(x)
loss = loss_fn(prediction, target)
loss.backward()

# Trả về tổng norm của gradient trước khi clip (theo API thông dụng).
norm_before_clip = nn.utils.clip_grad_norm_(
    model.parameters(), max_norm=1.0
)
optimizer.step()

print("gradient norm trước clipping:", norm_before_clip.item())
~~~

Điểm cần hiểu:

- **Clipping không khắc phục gradient biến mất.** Nếu gradient đã gần 0, nó thường vẫn gần 0.
- Clipping hạn chế độ lớn của gradient được dùng cho bước cập nhật; nó không bảo đảm loss giảm hoặc sửa được một loss forward đã là `NaN`.
- Ngưỡng quá nhỏ có thể làm mô hình học rất chậm; ngưỡng quá lớn có thể không ngăn các bước bất ổn. Chọn ngưỡng dựa vào phân phối norm quan sát được.
- Dùng `clip_grad_norm_` sau `loss.backward()` và trước `optimizer.step()`. Nếu có gradient accumulation, clip **sau khi đã tích lũy đủ các microbatch** theo quy tắc loss dự kiến.
- Với automatic mixed precision và `GradScaler`, cần `scaler.unscale_(optimizer)` **trước clipping** để ngưỡng áp vào gradient đúng thang đo.

Ví dụ quy trình AMP khi dùng GradScaler trên thiết bị được hỗ trợ:

~~~python
# Pseudocode: scaler đã được tạo phù hợp với API và thiết bị.
optimizer.zero_grad(set_to_none=True)
with autocast_context():
    loss = loss_fn(model(x), target)
scaler.scale(loss).backward()
scaler.unscale_(optimizer)
nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
scaler.step(optimizer)
scaler.update()
~~~

Ở đây `autocast_context()` là chỗ trống biểu thị context manager tương ứng, **không phải một hàm sẵn có của PyTorch**; để chạy cần thay bằng API AMP phù hợp. Ý chính là **unscale rồi clip**. GradScaler có thể bỏ qua bước cập nhật khi phát hiện gradient không hữu hạn.

## 8. Phân biệt nguyên nhân, quan sát và cách can thiệp

| Triệu chứng đo được | Nguyên nhân cần kiểm tra | Can thiệp có căn cứ |
|---|---|---|
| Gradient tầng đầu nhỏ dần theo độ sâu | Tích Jacobian co; activation bão hòa; khởi tạo | Residual, chọn activation, Xavier/He, normalization |
| Gradient tầng đầu và cuối đều gần 0, loss gần tối ưu | Mô hình đã hội tụ hoặc loss có thang đo nhỏ | Đối chiếu metric và điều kiện dừng; không tự ý khuếch đại gradient |
| Gradient `None` ở một tham số | Không tham gia graph, `requires_grad=False`, `detach/no_grad` hoặc chưa backprop | Kiểm tra đường tính loss và thời điểm đo |
| Gradient đúng bằng 0 ở nhiều neuron ReLU | Nhiều tiền kích hoạt âm, nơ-ron không hoạt động trên batch | Kiểm tra activation, initialization, Leaky ReLU hoặc learning rate |
| Gradient lớn đột biến ở batch đặc biệt | Chuỗi dài, outlier, loss scale, Jacobian khuếch đại | Phân tích batch, clipping, giảm LR, loss ổn định |
| `NaN/Inf` ở loss hoặc gradient | Tràn số, phép không hợp lệ, AMP, gradient bùng nổ | Kiểm tra `isfinite` từ đầu pipeline, số học ổn định, AMP đúng |
| Gradient norm vừa phải nhưng loss dao động | Learning rate, optimizer, dữ liệu nhiễu, batch variance | Điều chỉnh LR, scheduler, batch, kiểm tra nhãn |
| Gradient nhỏ nhưng cập nhật tham số lớn | Tỷ lệ gradient/trọng số, optimizer state, LR | Theo dõi update norm và effective step, không chỉ raw grad |
| Gradient lớn nhưng tham số gần như không đổi | LR thấp, clipping quá mạnh hoặc cơ chế optimizer | Quan sát sau clip và sau optimizer |

**Không đánh đồng độ lớn gradient với chất lượng mô hình.** Mạng có gradient ổn định vẫn có thể tổng quát hóa kém vì nhãn sai, lệch miền dữ liệu, kiến trúc không phù hợp hoặc overfitting.

## 9. Đo gradient thực tế bằng PyTorch

### 9.1. Theo dõi gradient của từng tầng

PyTorch lưu gradient trong thuộc tính `parameter.grad` sau `loss.backward()` đối với tham số là leaf tensor, có `requires_grad=True` và thực sự tham gia đồ thị tính loss.

Để so sánh các layer có số tham số khác nhau, có thể ghi **norm \(L_2\)** và **RMS gradient trên mỗi phần tử**:

\[
\mathrm{RMS}(\mathbf g)
=\sqrt{\frac{1}{n}\sum_{i=1}^{n}g_i^2}
=\frac{\lVert\mathbf g\rVert_2}{\sqrt{n}}.
\]

Norm và RMS đều có ích, nhưng chỉ số RMS thường dễ so sánh giữa các tensor kích thước khác nhau hơn. Ngoài ra, theo dõi `grad_norm / weight_norm` và **norm bước cập nhật thực tế** để hiểu tốc độ thay đổi tham số.

~~~python
import math
import torch
from torch import nn

def gradient_report(model):
    rows = []
    for name, p in model.named_parameters():
        if not p.requires_grad:
            continue
        if p.grad is None:
            rows.append((name, "None", "None", "None"))
            continue
        g = p.grad.detach()
        norm = g.norm().item()
        rms = norm / math.sqrt(g.numel())
        finite = bool(torch.isfinite(g).all().item())
        rows.append((name, f"{norm:.3e}",
                     f"{rms:.3e}", str(finite)))
    return rows

model = nn.Sequential(
    nn.Linear(16, 32),
    nn.ReLU(),
    nn.Linear(32, 32),
    nn.ReLU(),
    nn.Linear(32, 1),
)
x = torch.randn(64, 16)
y = torch.randn(64, 1)

model.zero_grad(set_to_none=True)
loss = nn.MSELoss()(model(x), y)
loss.backward()

for row in gradient_report(model):
    print(row)  # (tên, norm, RMS, mọi phần tử hữu hạn?)
~~~

**Đo đúng thời điểm:** `optimizer.zero_grad(set_to_none=True)` đặt gradient thành `None` trước backward. Muốn quan sát, hãy đo **sau backward, trước clipping và optimizer.step**. Nếu muốn so sánh norm trước/sau clipping, ghi hai lần ở đúng vị trí. Nếu dùng accumulation, cần ghi số microbatch và cách normalize loss.

### 9.2. Theo dõi gradient của activation trung gian

`parameter.grad` chỉ cho thấy gradient tham số; để xem tín hiệu thật sự đi qua một tensor activation, có thể giữ gradient của tensor trung gian bằng `retain_grad()`:

~~~python
import torch

x = torch.tensor([[1., -1.]], requires_grad=True)
w = torch.tensor([[2., 0.5]], requires_grad=True)

h = torch.tanh(x * w)  # activation không phải leaf tensor
h.retain_grad()
loss = h.square().sum()
loss.backward()

print("gradient ở activation:", h.grad)
print("gradient ở input:", x.grad)
print("gradient ở weight:", w.grad)
~~~

Trong bài toán lớn, giữ nhiều gradient activation làm tăng tiêu thụ bộ nhớ, nên chỉ dùng trong đợt chẩn đoán. Có thể dùng hook phù hợp để ghi tóm tắt; khi có gradient checkpointing hoặc graph compilation, cần kiểm tra lại hành vi hook theo phiên bản và cách thực thi.

### 9.3. Không dùng `detach` để “sửa” gradient

~~~python
logits = model(x)
loss = nn.MSELoss()(logits, y)   # Đúng: có đường gradient đến model
# loss = nn.MSELoss()(logits.detach(), y)  # Sai nếu muốn train model
~~~

`detach()` tạo tensor không nối với nhánh autograd trước đó; `.item()` biến scalar thành giá trị Python; `torch.no_grad()` vô hiệu hóa ghi nhận phép toán cho autograd trong vùng bao quanh. Chúng hữu ích khi logging/suy luận nhưng dễ làm mất đường gradient nếu đặt sai chỗ. **Gradient bằng `None` thường là dấu hiệu đường tính toán chưa được nối**, khác về nguyên nhân với gradient rất nhỏ do tích Jacobian.

## 10. Thí nghiệm so sánh mạng sâu có và không có residual

Mục tiêu thí nghiệm là quan sát **dòng gradient** khi thay đổi kiến trúc. Ta dùng cùng dữ liệu, số tầng tuyến tính, số hidden units, bộ trọng số khởi tạo và loss; chỉ thay công thức cập nhật trạng thái từng block.

**Dữ liệu minh họa:** 512 vector ngẫu nhiên có 16 đặc trưng; nhãn hồi quy được tạo theo công thức \(y=\sin(x_1)+0{,}3x_2\). Đây là dữ liệu tổng hợp để kiểm tra cơ chế tối ưu, không có ý nghĩa như benchmark về khả năng tổng quát hóa.

~~~python
import math
import torch
from torch import nn
import torch.nn.functional as F

torch.manual_seed(7)
x = torch.randn(512, 16)
y = (x[:, :1].sin() + 0.3 * x[:, 1:2])  # [512, 1]

class PlainNet(nn.Module):
    def __init__(self, depth=12, width=32):
        super().__init__()
        self.input = nn.Linear(16, width)
        self.blocks = nn.ModuleList([
            nn.Linear(width, width) for _ in range(depth)
        ])
        self.output = nn.Linear(width, 1)

    def forward(self, x):
        h = F.relu(self.input(x))
        for block in self.blocks:
            h = F.relu(block(h))
        return self.output(h)

class ResidualNet(nn.Module):
    def __init__(self, depth=12, width=32):
        super().__init__()
        self.input = nn.Linear(16, width)
        self.blocks = nn.ModuleList([
            nn.Linear(width, width) for _ in range(depth)
        ])
        self.output = nn.Linear(width, 1)

    def forward(self, x):
        h = F.relu(self.input(x))
        for block in self.blocks:
            h = h + 0.1 * F.relu(block(h))
        return self.output(h)

plain = PlainNet()
residual = ResidualNet()

# Hai mô hình có cùng tên tham số và shape; sao chép cùng khởi tạo.
residual.load_state_dict(plain.state_dict())

def inspect_one_backward(model):
    model.zero_grad(set_to_none=True)
    prediction = model(x)
    loss = F.mse_loss(prediction, y)
    loss.backward()

    def grad_rms(param):
        g = param.grad
        if g is None:
            return float("nan")
        return g.detach().norm().item() / math.sqrt(g.numel())

    return {
        "loss": loss.item(),
        "input_rms": grad_rms(model.input.weight),
        "first_block_rms": grad_rms(model.blocks[0].weight),
        "last_block_rms": grad_rms(model.blocks[-1].weight),
        "output_rms": grad_rms(model.output.weight),
    }

print("plain:", inspect_one_backward(plain))
print("residual:", inspect_one_backward(residual))
~~~

**Cách đọc:** nếu `input_rms` và `first_block_rms` của plain nhỏ hơn nhiều so với các tầng cuối, đây là bằng chứng cần xem xét về gradient co dần trong cấu hình cụ thể đó. Residual có thể cho gradient đầu mạng rõ hơn vì có đường identity, nhưng **không được giả định thứ tự số đo hoặc kết luận mô hình nào tốt hơn trước khi chạy**. Hệ số \(0{,}1\) ở nhánh residual là lựa chọn minh họa, không phải hằng số tối ưu chung.

Có thể chạy tiếp một thí nghiệm học ngắn, dùng optimizer riêng cho từng mô hình:

~~~python
opt_plain = torch.optim.AdamW(plain.parameters(), lr=1e-3)
opt_residual = torch.optim.AdamW(residual.parameters(), lr=1e-3)

def train_steps(model, optimizer, steps=100):
    losses = []
    for _ in range(steps):
        optimizer.zero_grad(set_to_none=True)
        loss = F.mse_loss(model(x), y)
        loss.backward()
        optimizer.step()
        losses.append(loss.detach().item())
    return losses

loss_plain = train_steps(plain, opt_plain)
loss_residual = train_steps(residual, opt_residual)

print("plain first/last:", loss_plain[0], loss_plain[-1])
print("residual first/last:", loss_residual[0], loss_residual[-1])
~~~

Một lần chạy trên cùng 512 mẫu chỉ cho thấy **hành vi tối ưu trên train**; nó không đủ chứng minh chất lượng test, hiệu năng tính toán hay khả năng tổng quát hóa. Nếu nghiên cứu nghiêm túc, nên:

1. Lặp với nhiều seed và nhiều độ sâu (ví dụ 4, 8, 16, 32 block).
2. Ghi đường cong train/validation loss, gradient RMS từng tầng và mức cập nhật tham số.
3. So sánh lượng tham số, FLOPs/thời gian và bộ nhớ, tránh để kiến trúc mạnh hơn vì nhiều tài nguyên hơn mà không báo cáo.
4. Bổ sung tập validation/test độc lập nếu muốn kết luận về chất lượng dự báo.
5. Thử riêng khởi tạo, activation, normalization và clipping, thay từng yếu tố chính khi kiểm chứng giả thuyết.

## 11. Thiết kế phép đánh giá thực nghiệm có thể kết luận

Một thí nghiệm tốt cần trả lời **giả thuyết cụ thể**, ví dụ: “Trong MLP 16 tầng, residual connection làm tăng RMS gradient ở ba tầng đầu và cải thiện tốc độ giảm validation loss so với plain MLP, với cùng cấu hình dữ liệu và ngân sách huấn luyện”.

### 11.1. Giữ các điều kiện đối chứng

| Nhóm kiểm soát | Cần ghi / giữ cố định |
|---|---|
| Dữ liệu | Bộ dữ liệu, cách chia train/validation/test, chuẩn hóa chỉ dựa trên train, seed tách dữ liệu |
| Kiến trúc | Depth, width, activation, số tham số, vị trí normalization, nhánh skip |
| Tối ưu | Optimizer, learning rate, scheduler, batch size, loss reduction, clipping |
| Hệ thống | GPU/CPU, dtype, precision/AMP, phiên bản thư viện, khả năng biên dịch |
| Chỉ số dòng gradient | Norm/RMS theo layer, tỷ lệ update/weight, phần trăm gradient hữu hạn, activation statistics |
| Chất lượng | Train/validation loss, metric test phù hợp, sai số theo nhóm, thời gian hội tụ |
| Tái lập | Seed, commit, cấu hình run, checkpoint, số lần lặp, phương sai kết quả |

Không nên chỉ so sánh **gradient lớn hơn** rồi kết luận mô hình tốt hơn. Gradient lớn có thể làm optimization mất ổn định; mục tiêu là **tín hiệu đủ dùng và cập nhật ổn định**, dẫn đến cải thiện loss/metric trên dữ liệu phù hợp.

### 11.2. Các chỉ số nên đi cùng nhau

- **Gradient norm theo tầng:** xem chênh lệch giữa đầu và cuối, các bước đột biến.
- **Gradient RMS và activation statistics:** phát hiện co/bão hòa hay lỗi dtype.
- **Tỷ lệ update/weight:** tham số có thực sự được cập nhật ở mức đáng kể?
- **Độ ổn định số học:** `NaN`, `Inf`, overflow hoặc cảnh báo AMP.
- **Loss/metric theo thời gian:** kiểm tra quá trình học có tiến triển không.
- **Hiệu quả cuối:** validation/test metric, latency, tài nguyên và độ ổn định theo seed.

Nếu loss tốt nhưng gradient đầu nhỏ, có thể mô hình đã học được biểu diễn cần thiết; không nhất thiết phải “sửa” cho gradient lớn. Nếu gradient norm tốt mà metric kém, cần điều tra nhãn, kiến trúc, tính đại diện dữ liệu và khả năng biểu diễn.

## 12. Liên hệ gradient với từng họ mạng trong AI_DEEP_LEARNING

| Dữ liệu / kiến trúc | Đường gradient dài ở đâu? | Kỹ thuật và phép đo hữu ích |
|---|---|---|
| **Ảnh / CNN sâu** | Nhiều block convolution và activation | He init, residual, normalization, gradient RMS theo block; kiểm tra activation chết |
| **Văn bản / Transformer** | Nhiều attention và feedforward block | Residual, pre-norm/RMSNorm, scaling, clipping; theo dõi gradient từng tầng và embedding |
| **Âm thanh / RNN, Conformer** | Nhiều bước thời gian và nhiều tầng | Gating LSTM/GRU, clipping, normalization; xem hiệu ứng theo độ dài chuỗi |
| **Chuỗi thời gian / RNN, TCN** | Tích Jacobian qua thời gian hoặc chiều sâu convolution | Truncated BPTT có đánh đổi, skip/dilated conv, clipping; đánh giá phụ thuộc xa |
| **Đồ thị / GNN sâu** | Nhiều lượt message passing giữa lân cận | Residual, normalization, jumping connections; kiểm tra gradient **và** oversmoothing/oversquashing |
| **Mạng đa nhánh / đa nhiệm** | Các nhánh có loss và thang gradient khác nhau | Chuẩn hóa trọng số loss, gradient theo nhiệm vụ, kiểm tra xung đột gradient |

Ở GNN, cần phân biệt ba hiện tượng: **vanishing gradient** là vấn đề tín hiệu học đi ngược; **oversmoothing** là biểu diễn nút trở nên quá giống nhau qua nhiều lớp; **oversquashing** là quá nhiều thông tin từ vùng rộng bị nén qua một đường truyền hẹp. Chúng có thể cùng xuất hiện nhưng không phải cùng nguyên nhân và không được gọi thay thế nhau.

Ở RNN, **truncated backpropagation through time (TBPTT)** giảm chiều dài đồ thị cần lan truyền ngược và chi phí bộ nhớ; đồng thời có thể hạn chế khả năng cập nhật dựa trên phụ thuộc dài hơn cửa sổ. Dùng TBPTT cần so sánh kết quả theo độ dài phụ thuộc thực tế, không coi đó là cách tự động giải quyết mọi vấn đề dài hạn.

## 13. Tình huống phân tích: loss không giảm trong mạng sâu

Giả sử một nhóm huấn luyện mô hình phân loại ảnh gồm 20 tầng MLP trên các đặc trưng trích xuất cố định. Họ quan sát sau 10 epoch:

| Quan sát giả định | Giá trị minh họa |
|---|---|
| Train loss | Từ 0,69 giảm đến khoảng 0,67 |
| Validation loss | Dao động quanh 0,68 |
| Gradient RMS ở tầng đầu | Khoảng \(10^{-9}\) |
| Gradient RMS ở tầng gần cuối | Khoảng \(10^{-3}\) |
| Activation sigmoid ở tầng giữa | Phần lớn gần 0 hoặc 1 |
| Gradient hữu hạn? | Có, không phát hiện `NaN/Inf` |

Những tín hiệu này **gợi ý** gradient biến mất do activation bão hòa và tích Jacobian co, nhưng vẫn cần xác minh loss, nhãn và pipeline. Cách điều tra:

1. **Kiểm tra correctness:** loss và nhãn có khớp nhau? Tham số có `requires_grad=True`? Có `detach()` hoặc `no_grad()` ngoài ý muốn? Dữ liệu và kết quả forward hữu hạn không?
2. **Đo đường gradient:** RMS/norm ở các tầng theo nhiều batch/epoch, phân phối tiền kích hoạt, tỷ lệ activation bão hòa.
3. **Đặt baseline:** một logistic regression hoặc MLP nông trên cùng đặc trưng có học tốt hơn không? Nếu không, vấn đề có thể nằm ở dữ liệu hơn là độ sâu.
4. **Thử can thiệp riêng:** chuyển sigmoid ẩn sang ReLU hoặc GELU có khởi tạo phù hợp; thử residual; cân nhắc normalization; giữ quy trình validation nhất quán.
5. **Đối chiếu:** mô hình có giảm train/validation loss nhanh và ổn định hơn không? Gradient đầu thay đổi ra sao? Có tăng số tham số, thời gian và bộ nhớ không?

Nếu ngược lại global gradient norm thường nhảy từ \(10^0\) lên \(10^5\), loss dao động mạnh rồi trở thành `NaN`, cần chuyển hướng sang **gradient bùng nổ**: kiểm tra batch gây lỗi, LR, loss scale, các phép toán không ổn định và thử clipping khi phù hợp.

**Quy tắc ra quyết định:** chỉ kết luận cơ chế từ **đo lường + đối chứng**. Một biểu đồ gradient riêng lẻ không đủ phân biệt lỗi kiến trúc, dữ liệu, optimizer hoặc bug autograd.

## 14. Bài tập thực hành và tự đối chiếu

Các bài sau độc lập với nhau; số liệu giả định, có thể tính tay trước khi chạy PyTorch.

### Bài 1 — Gradient qua một chuỗi tuyến tính vô hướng

Cho \(h_0=2\), \(h_1=0{,}2h_0\), \(h_2=0{,}2h_1\), \(h_3=0{,}2h_2\) và \(\mathcal L=h_3\). Tính \(\partial\mathcal L/\partial h_0\). Nếu thay \(0{,}2\) bằng \(2\) ở cả ba tầng, gradient bằng bao nhiêu?

### Bài 2 — Sigmoid bão hòa

Giả sử hai nơ-ron sigmoid độc lập có logit \(z_A=0\) và \(z_B=6\). Tính xấp xỉ đạo hàm \(\sigma'(z_A)\), \(\sigma'(z_B)\). Nơ-ron nào có đạo hàm kích hoạt nhỏ hơn và vì sao?

### Bài 3 — Gradient clipping theo global norm

Một mô hình có gradient gộp \(\mathbf g=(6,8)\). Với ngưỡng global norm \(c=2\), tính gradient sau clipping và độ dài của nó. Clipping có làm thay đổi hướng vector gradient không?

### Bài 4 — Residual block tuyến tính

Cho \(h'=h+0{,}1Wh\), với \(W\) là ma trận vuông, \(\mathcal L=\mathbf v^{\top}h'\). Viết \(\partial h'/\partial h\) và \(\nabla_h\mathcal L\). Nếu \(W=0\), gradient đầu vào bằng gì?

### Bài 5 — Chẩn đoán gradient `None`

Trong PyTorch, lập trình viên đặt:

~~~python
hidden = encoder(x)
logits = classifier(hidden.detach())
loss = criterion(logits, target)
loss.backward()
~~~

Giải thích vì sao gradient của các tham số `encoder` có thể là `None`, dù `classifier` vẫn có gradient. Nên thay đổi dòng nào nếu mục đích là tinh chỉnh cả encoder lẫn classifier?

### Bài 6 — Thiết kế thí nghiệm

Bạn có ba mô hình cho dự báo chuỗi thời gian: RNN đơn giản, GRU và RNN có gradient clipping. Hãy nêu các đại lượng cần giữ cố định và các chỉ số cần đo để so sánh khả năng học phụ thuộc dài. Có được kết luận rằng GRU “không biến mất gradient” chỉ vì một lần chạy có loss thấp nhất không?

### Lời giải và hướng đối chiếu

**Bài 1.** Gradient là tích đạo hàm ba tầng: \(0{,}2^3=0{,}008\). Với hệ số 2, gradient là \(2^3=8\). Ví dụ minh họa co và khuếch đại khi nhân nhiều Jacobian.

**Bài 2.** \(\sigma'(0)=0{,}5(1-0{,}5)=0{,}25\). Với \(z=6\), \(\sigma(6)\approx0{,}9975\), nên \(\sigma'(6)\approx0{,}00247\). Nơ-ron B bão hòa hơn, khiến gradient theo logit bị co mạnh qua activation.

**Bài 3.** \(\lVert\mathbf g\rVert_2=\sqrt{6^2+8^2}=10\). Hệ số clip là \(2/10=0{,}2\); gradient sau clip \((1{,}2,1{,}6)\), norm bằng 2. Với norm khác 0, clipping theo global norm **giữ hướng** gradient, chỉ đổi độ lớn.

**Bài 4.** Jacobian là \(I+0{,}1W\). Vì \(\mathcal L=\mathbf v^{\top}h'\), ta có \(\nabla_h\mathcal L=(I+0{,}1W)^{\top}\mathbf v\). Nếu \(W=0\), \(\nabla_h\mathcal L=\mathbf v\): dòng gradient đi trực tiếp qua identity.

**Bài 5.** `detach()` cắt nhánh gradient từ classifier về encoder; tham số encoder không nhận gradient từ loss này. Nếu muốn học cả hai, dùng `logits = classifier(hidden)`, đảm bảo `encoder` yêu cầu gradient và tham số của encoder nằm trong optimizer. Nếu chủ đích chỉ train classifier, detach là hợp lệ.

**Bài 6.** Cố định dữ liệu, cách chia theo thời gian, chiều dài cửa sổ, phương pháp chuẩn hóa, ngân sách tuning, batch, optimizer hoặc quy trình tuning tương đương và cách tính loss. Đo gradient norm/RMS theo bước thời gian hoặc tầng, tỷ lệ `NaN/Inf`, train/validation loss, metric dự báo theo độ dài phụ thuộc, runtime/memory và độ ổn định qua nhiều seed. Không thể khẳng định GRU “không bị vanishing” từ một lần chạy; gating chỉ thay đổi cơ chế truyền tín hiệu, hiệu quả cần được chứng minh trên bài toán cụ thể.

## 15. Checklist xử lý vấn đề dòng gradient

| Câu hỏi | Kiểm tra/hành động |
|---|---|
| Gradient có tồn tại không? | Quan sát `.grad is None`, `requires_grad`, `detach` và thời điểm backward |
| Gradient hữu hạn? | Dùng `torch.isfinite` trên input, activation, loss và gradient |
| Gradient biến thiên theo tầng? | Log RMS/norm của tham số và khi cần của activation |
| Activation có bão hòa/chết? | Histogram tiền kích hoạt và tỷ lệ ReLU bằng 0, sigmoid/tanh bão hòa |
| Loss được giảm thế nào? | `sum` hay `mean`, trọng số lớp, microbatch, gradient accumulation |
| Khởi tạo có phù hợp? | Xavier/tanh, He/ReLU hoặc phương án riêng của kiến trúc |
| Đường gradient có đi tắt? | Xem residual/skip, scaling, vị trí normalization |
| Gradient có bùng nổ? | Theo dõi norm trước clip, LR, loss không hữu hạn, batch gây lỗi |
| Có cần clipping? | Chọn ngưỡng từ phân phối quan sát; unscale trước clip khi dùng AMP |
| Thử nghiệm có công bằng? | Giữ dữ liệu, ngân sách, backend, seed và metric; so sánh validation/test |
| Mô hình có thực sự tốt hơn? | Không chỉ dựa gradient: xem hội tụ, chất lượng dữ liệu mới và chi phí |

**Ghi nhớ:** gradient biến mất và bùng nổ xuất phát chủ yếu từ **tích nhiều Jacobian** trên đường backpropagation; các đường gradient bị cắt bởi `detach` hoặc `no_grad` là một lỗi khác cần nhận diện. Khởi tạo, activation, normalization, residual connections và clipping xử lý những phần khác nhau của vấn đề, không có kỹ thuật đơn lẻ bảo đảm thành công. Trong học sâu, lựa chọn kiến trúc và phương pháp tối ưu phải được xác nhận bằng **độ lớn gradient theo tầng, diễn tiến loss, khả năng tổng quát hóa và chi phí thực nghiệm**.
