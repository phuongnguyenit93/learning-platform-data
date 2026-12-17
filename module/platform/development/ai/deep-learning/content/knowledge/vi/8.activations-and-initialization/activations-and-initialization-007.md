# Residual connection, skip connection và duy trì dòng thông tin

Mạng nơ-ron càng sâu có thể biểu diễn những phép biến đổi càng phức tạp, nhưng việc huấn luyện không tự động dễ hơn khi thêm lớp. Trong một chuỗi phép biến đổi, thông tin ở các lớp đầu phải đi qua nhiều bước trước khi đến đầu ra; gradient từ hàm mất mát cũng phải truyền ngược qua những bước ấy. **Skip connection** tạo đường đi từ một tầng đến tầng nằm xa hơn, trong khi **residual connection** là dạng quan trọng của skip connection: cộng đầu vào của một khối với phần biến đổi mà khối đó học được.

Trong **AI_DEEP_LEARNING**, nguyên lý này xuất hiện ở mạng xử lý ảnh (ResNet, U-Net), âm thanh, văn bản (Transformer), chuỗi thời gian và đồ thị. Bài học thuộc chương **Kích hoạt và khởi tạo**, vì skip/residual connection có quan hệ trực tiếp với Jacobian, gradient, tính chất gần ánh xạ đồng nhất lúc khởi tạo và khả năng tối ưu các mạng sâu.

Sau bài này, người học có thể:

- Phân biệt skip connection, residual addition, projection shortcut và concatenation skip.
- Giải thích công thức forward/backward của khối residual và tại sao có một đường truyền gradient trực tiếp.
- Nhận diện những điều kiện mà residual không còn là đường đồng nhất thuần túy và các trường hợp vẫn xảy ra gradient biến mất/bùng nổ.
- Thiết kế khối residual cho vector đặc trưng và tensor ảnh, kiểm tra kích thước và khởi tạo.
- Giải thích pre-activation, pre-norm, post-norm và các biến thể cộng có hệ số hoặc cổng.
- Tạo thí nghiệm PyTorch nhỏ để quan sát thông tin và gradient, sau đó so sánh mô hình có/không có skip connection.

## 1. Tại sao độ sâu gây khó khăn cho luồng thông tin?

Một mạng truyền thẳng nhiều lớp có dạng:

\[
\boldsymbol{h}_{\ell+1}=f_{\ell}(\boldsymbol{h}_{\ell}),\qquad
\boldsymbol{h}_{0}=\boldsymbol{x},
\]

với \(\ell=0,\ldots,L-1\). Nếu mất mát cuối mạng là \(\mathcal{L}(\boldsymbol{h}_L)\), quy tắc dây chuyền cho:

\[
\nabla_{\boldsymbol{h}_{0}}\mathcal{L}
=J_{f_0}(\boldsymbol{h}_0)^{\top}
J_{f_1}(\boldsymbol{h}_1)^{\top}\cdots
J_{f_{L-1}}(\boldsymbol{h}_{L-1})^{\top}
\nabla_{\boldsymbol{h}_L}\mathcal{L},
\]

trong đó \(J_{f_\ell}\) là Jacobian của lớp thứ \(\ell\).

Nếu các Jacobian liên tục co nhỏ độ lớn vector, gradient đến các lớp đầu dễ **biến mất**; nếu nhiều Jacobian liên tục khuếch đại, gradient có thể **bùng nổ**. Tích Jacobian còn có thể trở nên không cân bằng giữa các hướng, gây khó tối ưu ngay cả khi chuẩn gradient tổng không quá nhỏ.

Ngoài vấn đề gradient, mạng sâu có thể gặp **degradation problem**: khi tăng độ sâu, ngay cả sai số trên tập huấn luyện cũng có thể xấu đi do tối ưu khó khăn. Điều này khác **overfitting**, khi train loss giảm nhưng validation loss tăng. Về lý thuyết, nếu những lớp bổ sung có thể dễ dàng học ánh xạ đồng nhất, mạng sâu có khả năng tái tạo lời giải của mạng nông; trong thực hành, các lớp phi tuyến liên tiếp không nhất thiết học được đồng nhất một cách thuận lợi.

Ví dụ, một lớp \(\operatorname{ReLU}(W\boldsymbol{x}+\boldsymbol{b})\) phải tìm trọng số, bias và cấu hình kích hoạt thích hợp để giữ nguyên \(\boldsymbol{x}\). Với nhiều lớp liên tiếp, việc bảo toàn mọi chiều thông tin có thể khó. Residual connection giải quyết một phần vấn đề bằng cách đưa đầu vào đi qua đường tắt rõ ràng.

## 2. Skip connection và residual connection: giống và khác

**Skip connection** là thuật ngữ rộng: bất kỳ cạnh nối nào đưa biểu diễn từ một vị trí đến vị trí nằm xa hơn trong đồ thị tính toán đều có thể được gọi là skip connection. Cạnh này có thể cộng, nối chiều (concatenate), dùng phép chiếu, điều khiển bằng cổng, hoặc chuyển đặc trưng encoder sang decoder.

**Residual connection** trong dạng chuẩn là:

\[
\boxed{\boldsymbol{y}=\boldsymbol{x}+F(\boldsymbol{x};\boldsymbol{\theta})}.
\]

Trong đó:

- \(\boldsymbol{x}\): đầu vào của khối, đồng thời đi qua shortcut.
- \(F(\boldsymbol{x};\boldsymbol{\theta})\): nhánh biến đổi có tham số, có thể gồm Linear/Conv, activation, normalization và Dropout.
- \(\boldsymbol{y}\): đầu ra sau phép cộng.

Khối không cần học toàn bộ phép biến đổi \(H(\boldsymbol{x})\) từ đầu; nó có thể học **phần chênh lệch** \(F(\boldsymbol{x})=H(\boldsymbol{x})-\boldsymbol{x}\). Nếu chưa cần điều chỉnh biểu diễn, nghiệm \(F\approx\boldsymbol{0}\) cho \(\boldsymbol{y}\approx\boldsymbol{x}\).

~~~mermaid
flowchart LR
    X["Đầu vào x"] --> S["Shortcut: identity"]
    X --> F["Nhánh F: Linear/Conv → activation → Linear/Conv"]
    S --> A((" + "))
    F --> A
    A --> Y["Đầu ra y = x + F(x)"]
~~~

| Cấu trúc | Công thức | Điều kiện hình dạng | Đặc điểm |
| --- | --- | --- | --- |
| Identity residual | \(\boldsymbol{y}=\boldsymbol{x}+F(\boldsymbol{x})\) | Hai nhánh cùng shape | Shortcut không có tham số; giữ đường đi trực tiếp. |
| Projection residual | \(\boldsymbol{y}=P(\boldsymbol{x})+F(\boldsymbol{x})\) | Hai nhánh đầu ra cùng shape | Dùng phép chiếu khi số kênh, chiều vector hoặc stride thay đổi. |
| Scaled residual | \(\boldsymbol{y}=\boldsymbol{x}+\alpha F(\boldsymbol{x})\) | Hai nhánh cùng shape | Kiểm soát độ lớn cập nhật bằng \(\alpha\). |
| Gated residual | \(\boldsymbol{y}=\boldsymbol{x}+g(\boldsymbol{x})\odot F(\boldsymbol{x})\) | Gate được broadcast hợp lệ | Học mức đóng góp của nhánh residual. |
| Concatenation skip | \(\boldsymbol{y}=[\boldsymbol{x};F(\boldsymbol{x})]\) | Khớp các chiều không nối | Giữ cả hai biểu diễn nhưng làm tăng chiều/kênh. |

Không nên đồng nhất mọi skip connection với phép cộng residual. Ví dụ, U-Net thường **nối theo chiều kênh** đặc trưng encoder và decoder; DenseNet nối nhiều đặc trưng tầng trước; cả hai đều có đường đi tắt nhưng không phải công thức \(\boldsymbol{x}+F(\boldsymbol{x})\) nguyên dạng.

## 3. Vì sao residual giúp truyền gradient?

### 3.1. Jacobian của một khối residual

Với \(\boldsymbol{y}=\boldsymbol{x}+F(\boldsymbol{x})\) và một loss vô hướng \(\mathcal{L}\), vi phân là:

\[
d\boldsymbol{y}=(I+J_F(\boldsymbol{x}))\,d\boldsymbol{x}.
\]

Do đó quy tắc dây chuyền cho:

\[
\boxed{
\nabla_{\boldsymbol{x}}\mathcal{L}
=\nabla_{\boldsymbol{y}}\mathcal{L}
+J_F(\boldsymbol{x})^{\top}\nabla_{\boldsymbol{y}}\mathcal{L}
}.
\]

Hạng thứ nhất truyền gradient **trực tiếp** theo shortcut identity. Hạng thứ hai mang ảnh hưởng của nhánh biến đổi \(F\). Nếu Jacobian của nhánh residual nhỏ gần thời điểm khởi tạo, phép biến đổi cục bộ gần \(I\), nên nhiều hướng thông tin và gradient có thể được bảo toàn tốt hơn.

**Ví dụ một chiều.** Cho \(F(x)=0.1x^2\) và \(y=x+F(x)\). Khi \(x=1\):

\[
y=1.1,\qquad
\frac{dy}{dx}=1+0.2x=1.2.
\]

Với hàm không skip \(y=F(x)\), đạo hàm tại \(x=1\) chỉ là \(0.2\). Đường đồng nhất giúp tránh việc toàn bộ tín hiệu đạo hàm phải đi qua riêng nhánh phi tuyến.

### 3.2. Nhiều khối residual và tổng các phép cập nhật

Xét dãy khối cùng kích thước:

\[
\boldsymbol{x}_{\ell+1}
=\boldsymbol{x}_{\ell}+F_{\ell}(\boldsymbol{x}_{\ell}).
\]

Cộng dồn theo các lớp thu được:

\[
\boldsymbol{x}_{L}
=\boldsymbol{x}_{0}
+\sum_{\ell=0}^{L-1}F_{\ell}(\boldsymbol{x}_{\ell}).
\]

Công thức nhấn mạnh ý tưởng **giữ lại biểu diễn ban đầu và cộng dần các điều chỉnh**. Đạo hàm tổng quát vẫn là tích các Jacobian dạng \(I+J_{F_{\ell}}\):

\[
\frac{\partial\boldsymbol{x}_{L}}{\partial\boldsymbol{x}_{0}}
=\prod_{\ell=L-1}^{0}\left(I+J_{F_{\ell}}(\boldsymbol{x}_{\ell})\right),
\]

với thứ tự ma trận theo quy tắc dây chuyền (lớp sau nhân bên trái). Từ góc nhìn đường đi qua đồ thị, phép khai triển tích chứa cả đường identity qua mọi khối lẫn những đường qua một hoặc nhiều nhánh \(F\).

**Không có bảo đảm gradient luôn ổn định.** Nếu \(J_F=-I\), Jacobian của khối residual bằng \(0\), gradient vẫn biến mất. Nếu \(J_F\) rất lớn hoặc nhiều cập nhật cộng dồn không kiểm soát, biểu diễn/gradient vẫn có thể bùng nổ. Các phép normalization, activation và phép chiếu đặt **sau** phép cộng cũng làm thay đổi đường dẫn đạo hàm. Residual connection là một hỗ trợ tối ưu mạnh, không thay thế việc chọn learning rate, khởi tạo, activation và theo dõi gradient.

### 3.3. Khi shortcut không phải identity

Nếu cần đổi kích thước, một khối có thể dùng:

\[
\boldsymbol{y}=P(\boldsymbol{x})+F(\boldsymbol{x}),
\]

với \(P\) là phép chiếu tuyến tính hoặc convolution \(1\times1\). Gradient trở thành:

\[
\nabla_{\boldsymbol{x}}\mathcal{L}
=J_P(\boldsymbol{x})^\top\nabla_{\boldsymbol{y}}\mathcal{L}
+J_F(\boldsymbol{x})^\top\nabla_{\boldsymbol{y}}\mathcal{L}.
\]

Với \(P(\boldsymbol{x})=W_s\boldsymbol{x}\), đường tắt truyền \(W_s^\top\nabla_{\boldsymbol{y}}\mathcal{L}\), **không còn đúng hạng identity \(I\)**. Đây là lý do nên dùng identity shortcut khi shape không đổi, còn projection shortcut ở những đoạn thực sự cần thay kênh hoặc lấy mẫu xuống.

### 3.4. Residual và luồng thông tin ở forward pass

Một ưu điểm khác là giữ lại tín hiệu có ích khi \(F\) mới học rất ít: nếu \(F(\boldsymbol{x})\) gần \(0\), \(\boldsymbol{y}\) gần \(\boldsymbol{x}\). Điều này có thể giúp khối sâu học phép điều chỉnh dần thay vì tái tạo toàn bộ biểu diễn. Tuy nhiên, identity shortcut **không có nghĩa mọi chiều thông tin luôn được bảo toàn về cuối mạng**: các nhánh residual, bước lấy mẫu xuống, chuẩn hóa và phép gộp có thể làm thay đổi hoặc mất thông tin. Cần đánh giá kết quả thực tế trên dữ liệu.

## 4. Activation, normalization và vị trí shortcut

### 4.1. Post-activation và pre-activation trong mạng tích chập

Một residual block kiểu **post-activation** thường có dạng:

\[
\boldsymbol{y}
=\operatorname{ReLU}\bigl(\boldsymbol{x}+F(\boldsymbol{x})\bigr).
\]

Vì ReLU được đặt *sau phép cộng*, đạo hàm dọc đường tắt cũng phải đi qua đạo hàm ReLU tại tổng đầu ra. Thành phần có giá trị âm sẽ bị chặn, nên Jacobian toàn khối không đơn thuần là \(I+J_F\).

Một dạng **pre-activation** đặt BatchNorm và ReLU bên trong nhánh biến đổi trước các phép convolution, còn phép cộng ở đầu ra không có ReLU ngay sau đó:

\[
\boldsymbol{y}=\boldsymbol{x}
+F_{\mathrm{BN\text{-}ReLU\text{-}Conv}}(\boldsymbol{x}).
\]

Khi shortcut là identity, cách bố trí này giữ công thức đạo hàm có hạng trực tiếp \(\nabla_{\boldsymbol{y}}\mathcal{L}\). Điều đó giúp giải thích vì sao các biến thể pre-activation có thể dễ tối ưu hơn khi mạng rất sâu. Không phải mọi mô hình ResNet đều dùng cùng một sơ đồ: cần xem vị trí activation và normalization thực tế của kiến trúc.

| Cách đặt activation | Forward | Ảnh hưởng đến nhánh tắt |
| --- | --- | --- |
| Sau phép cộng | \(\phi(\boldsymbol{x}+F(\boldsymbol{x}))\) | Shortcut cũng đi qua \(\phi'\); có thể bị chặn ở điểm ReLU tắt. |
| Trong nhánh residual | \(\boldsymbol{x}+F_{\phi}(\boldsymbol{x})\) | Shortcut là phép đồng nhất khi shape giữ nguyên. |
| Có phép chiếu shortcut | \(P(\boldsymbol{x})+F(\boldsymbol{x})\) | Gradient qua \(J_P\), không phải tự động là identity. |

### 4.2. Pre-norm và post-norm trong Transformer

Với biểu diễn chuỗi \(\boldsymbol{X}\in\mathbb{R}^{B\times T\times d}\), các sublayer attention và feed-forward giữ chiều biểu diễn \(d\) để có thể cộng shortcut. Hai cách bố trí thường gặp:

**Pre-LN (pre-norm):**

\[
\begin{aligned}
\boldsymbol{U}&=\boldsymbol{X}
+\operatorname{Attention}\!\left(\operatorname{LN}(\boldsymbol{X})\right),\\
\boldsymbol{Y}&=\boldsymbol{U}
+\operatorname{FFN}\!\left(\operatorname{LN}(\boldsymbol{U})\right).
\end{aligned}
\]

**Post-LN (post-norm):**

\[
\begin{aligned}
\boldsymbol{U}&=\operatorname{LN}\bigl(
\boldsymbol{X}+\operatorname{Attention}(\boldsymbol{X})\bigr),\\
\boldsymbol{Y}&=\operatorname{LN}\bigl(
\boldsymbol{U}+\operatorname{FFN}(\boldsymbol{U})\bigr).
\end{aligned}
\]

Trong dạng pre-LN, LayerNorm nằm **bên trong nhánh biến đổi**, nên residual addition cho một đường đi mà không bắt buộc đi qua LayerNorm. Trong post-LN, lớp chuẩn hóa đặt sau tổng, nên đạo hàm truyền ngược qua LayerNorm cho cả hai nhánh. Pre-LN thường thuận lợi cho tối ưu mạng sâu, nhưng post-LN vẫn có thể được huấn luyện hiệu quả khi kết hợp khởi tạo, lịch learning rate và kỹ thuật ổn định thích hợp.

Lưu ý rằng attention có thể trộn thông tin giữa các token, còn shortcut giữ tensor đầu vào theo từng vị trí. Shortcut tự nó không thay thế attention và không bảo đảm mô hình hiểu được quan hệ dài hạn.

### 4.3. Residual scaling, gating và stochastic depth

Ở mạng rất sâu, tổng nhiều cập nhật residual có thể làm độ lớn biểu diễn tăng. Các biến thể giúp kiểm soát:

\[
\boldsymbol{y}
=\boldsymbol{x}+\alpha F(\boldsymbol{x}),\qquad
\frac{\partial\boldsymbol{y}}{\partial\boldsymbol{x}}
=I+\alpha J_F(\boldsymbol{x}),
\]

với \(\alpha\) cố định hoặc được học. Khởi tạo \(\alpha\) nhỏ có thể giúp toàn khối gần identity; khi học, mô hình điều chỉnh mức đóng góp nhánh residual. Nếu \(\alpha\) là tham số vô hướng, gradient theo \(\alpha\) là tích vô hướng giữa \(F(\boldsymbol{x})\) và gradient ở đầu ra (tổng theo các vị trí tương ứng).

**Gated residual** thay \(\alpha\) bằng gate theo phần tử hoặc theo kênh, có thể phụ thuộc đầu vào. Khi đó Jacobian của \(g(\boldsymbol{x})\odot F(\boldsymbol{x})\) gồm cả đạo hàm của gate; không được coi gate là hằng nếu nó phụ thuộc \(\boldsymbol{x}\).

**Stochastic depth / DropPath** bỏ ngẫu nhiên nhánh residual ở một số bước huấn luyện, còn shortcut vẫn giữ đường đi. Một dạng minh họa là:

\[
\boldsymbol{y}
=\boldsymbol{x}+\frac{m}{q}F(\boldsymbol{x}),
\quad m\sim\operatorname{Bernoulli}(q),
\]

với \(q>0\) là xác suất giữ nhánh; cách chia \(q\) giúp kỳ vọng nhánh residual bằng \(F\) dưới các điều kiện phù hợp. Khi đánh giá, dùng quy ước tương ứng của triển khai, thường giữ toàn bộ nhánh. Cần phân biệt DropPath (bỏ cả nhánh cho một mẫu) với Dropout (bỏ các phần tử của activation).

Không nên tăng nhiều kỹ thuật ổn định cùng lúc ngay trong baseline đầu tiên. Hãy bắt đầu bằng identity shortcut, nhánh \(F\) hợp lý, khởi tạo và normalization phù hợp rồi so sánh theo metric và độ ổn định gradient.

## 5. Kiểm soát kích thước tensor và phép cộng

Phép cộng residual theo phần tử chỉ có ý nghĩa khi hai nhánh mô tả các trục tương ứng. Trong framework hỗ trợ broadcasting, một phép cộng vẫn có thể chạy khi shape khác nhau, nhưng broadcasting **ngoài ý muốn** có thể biến residual thành một phép tính sai. Nên kiểm tra shape bằng assertion.

### 5.1. Vector đặc trưng

Với \(\boldsymbol{x}\in\mathbb{R}^{B\times d}\), nhánh residual phải trả tensor \(B\times d\). Có thể mở rộng ẩn lên \(h\) chiều trong nhánh rồi thu về \(d\):

\[
\mathbb{R}^{d}
\xrightarrow{W_1}\mathbb{R}^{h}
\xrightarrow{\operatorname{GELU}}\mathbb{R}^{h}
\xrightarrow{W_2}\mathbb{R}^{d},\qquad
\boldsymbol{y}=\boldsymbol{x}+F(\boldsymbol{x}).
\]

Khi đầu vào và đầu ra có chiều khác nhau, dùng phép chiếu \(P:\mathbb{R}^{d_\mathrm{in}}\to\mathbb{R}^{d_\mathrm{out}}\) cùng với nhánh \(F\) có đầu ra \(d_\mathrm{out}\). Không thể cộng trực tiếp tensor có 64 chiều với tensor có 128 chiều mà vẫn coi đó là residual identity.

### 5.2. Tensor ảnh và lấy mẫu xuống

Một feature map ảnh thường có shape \([B,C,H,W]\). Ví dụ một residual block đổi 16 kênh thành 32 kênh và lấy mẫu xuống hệ số 2:

| Nhánh | Input | Phép toán | Output khi \(H=W=32\) |
| --- | --- | --- | --- |
| Nhánh chính \(F\) | \([B,16,32,32]\) | Conv \(3\times3\), stride 2, padding 1; tiếp Conv stride 1 | \([B,32,16,16]\) |
| Shortcut \(P\) | \([B,16,32,32]\) | Conv \(1\times1\), stride 2 | \([B,32,16,16]\) |
| Cộng | Hai tensor cùng shape | Cộng theo phần tử | \([B,32,16,16]\) |

Nếu không đổi kênh hoặc kích thước không gian, có thể dùng `nn.Identity()` làm shortcut. Khi đổi kênh hay stride, cần projection hoặc một cơ chế điều chỉnh shape được thiết kế rõ.

Với skip bằng **concatenation**, hai tensor cần khớp chiều batch và không gian \([B,H,W]\) (hoặc \([B,T]\) đối với chuỗi), nhưng số kênh có thể khác; sau nối, số kênh là tổng số kênh của hai nhánh. Vì thế U-Net thường cần upsample/crop/pad để khớp kích thước không gian trước khi nối đặc trưng encoder với decoder.

## 6. Thực hành PyTorch: một residual block cho vector

### 6.1. Xây dựng block và khởi tạo gần identity

Khối sau nhận đầu vào shape `[B, width]`, tính nhánh \(F\) gồm LayerNorm → Linear → GELU → Linear và cộng với shortcut. Biến `use_skip` cho phép quan sát phiên bản bỏ phép cộng trong thí nghiệm đối chứng. Biến `init_identity` tạo khởi tạo chính xác \(F(\boldsymbol{x})=\boldsymbol{0}\) bằng cách đặt trọng số và bias của phép Linear cuối bằng 0.

~~~python
import copy
import torch
from torch import nn


class ResidualVectorBlock(nn.Module):
    def __init__(self, width=32, hidden=64,
                 use_skip=True, init_identity=False):
        super().__init__()
        self.use_skip = use_skip
        self.norm = nn.LayerNorm(width)
        self.fc1 = nn.Linear(width, hidden)
        self.act = nn.GELU()
        self.fc2 = nn.Linear(hidden, width)

        if init_identity and use_skip:
            nn.init.zeros_(self.fc2.weight)
            nn.init.zeros_(self.fc2.bias)

    def forward(self, x):
        residual = self.fc2(self.act(self.fc1(self.norm(x))))
        if residual.shape != x.shape:
            raise ValueError(
                f"Shortcut và residual không cùng shape: "
                f"{tuple(x.shape)} vs {tuple(residual.shape)}"
            )
        return x + residual if self.use_skip else residual


torch.manual_seed(7)
block = ResidualVectorBlock(
    width=32, hidden=64, use_skip=True, init_identity=True
)
x = torch.randn(5, 32, requires_grad=True)
y = block(x)

# Ở lúc khởi tạo, nhánh residual bằng 0 nên output chính là input.
torch.testing.assert_close(y, x, rtol=0, atol=0)

# Kiểm tra gradient đi trực tiếp qua shortcut.
loss = y.square().mean()
loss.backward()
expected_input_grad = 2 * x.detach() / x.numel()
torch.testing.assert_close(
    x.grad, expected_input_grad, rtol=1e-5, atol=1e-7
)
print("Kiểm tra forward/gradient identity: PASS")
print("Gradient của Linear cuối:", block.fc2.weight.grad.norm().item())
~~~

Khi `fc2` được khởi tạo bằng 0, nhánh \(F\) đúng bằng 0 ở lượt forward đầu. Đạo hàm đối với đầu vào qua nhánh \(F\) ban đầu bằng 0, nên gradient nhận qua shortcut đúng là gradient của loss theo đầu ra. **Đây không phải là khóa vĩnh viễn nhánh residual:** `fc2` có thể nhận gradient ở bước tối ưu đầu và thay đổi trọng số; sau đó gradient có thể đi tiếp về `fc1`. Đừng khởi tạo tất cả lớp trong nhánh bằng 0 vì dễ làm mất khả năng phá đối xứng hoặc làm gradient một số tham số bị chặn.

Khởi tạo gần identity là lựa chọn có ích cho một số kiến trúc sâu nhưng không phải yêu cầu bắt buộc. Trong ResNet tích chập có BatchNorm, đôi khi người ta đặt hệ số scale của lớp chuẩn hóa cuối nhánh residual bằng 0; trong Transformer sâu có thể dùng residual scaling hoặc LayerScale nhỏ. Chọn kỹ thuật phù hợp với activation, normalization và depth thực tế.

### 6.2. So sánh gradient có và không có shortcut

Đoạn mã dưới đây dùng **cùng trọng số nhánh biến đổi** cho hai mạng 12 block, chỉ khác việc cộng shortcut. Mục đích là quan sát gradient với một đầu vào ngẫu nhiên và loss đơn giản, **không phải kết quả kiểm chứng mô hình nào tổng quát hóa tốt hơn**.

~~~python
torch.manual_seed(17)
plain = nn.Sequential(*[
    ResidualVectorBlock(width=32, hidden=64, use_skip=False)
    for _ in range(12)
])

# Bản sao dùng chính các trọng số trên; chỉ mở đường skip.
with_skip = copy.deepcopy(plain)
for layer in with_skip:
    layer.use_skip = True

input_batch = torch.randn(10, 32)

def input_grad_norm(model, inputs):
    batch = inputs.detach().clone().requires_grad_(True)
    output = model(batch)
    loss = output.square().mean()
    loss.backward()
    return float(batch.grad.norm()), float(output.detach().norm())


plain_grad, plain_output = input_grad_norm(plain, input_batch)
skip_grad, skip_output = input_grad_norm(with_skip, input_batch)

print(f"Không skip: ||dL/dx||={plain_grad:.6e}, "
      f"||output||={plain_output:.4f}")
print(f"Có skip:    ||dL/dx||={skip_grad:.6e}, "
      f"||output||={skip_output:.4f}")
~~~

Kết quả in ra phụ thuộc seed, kiến trúc và loss. Trong nhiều cấu hình, gradient qua 12 nhánh biến đổi nối tiếp có thể nhỏ hơn gradient của mạng residual, nhưng **không có định lý rằng gradient residual luôn lớn hơn**. Do output của hai mạng khác nhau, chuẩn gradient cũng chịu tác động của loss; nên ghi thêm chuẩn activation theo lớp và thực hiện nhiều seed nếu muốn kết luận thực nghiệm.

### 6.3. Khối residual tích chập khi đổi số kênh/stride

Ví dụ sau minh họa **pre-activation block** với shortcut identity nếu shape không đổi và projection \(1\times1\) khi cần đổi kênh hoặc kích thước:

~~~python
class PreActResidualConvBlock(nn.Module):
    def __init__(self, in_channels, out_channels, stride=1):
        super().__init__()
        self.branch = nn.Sequential(
            nn.BatchNorm2d(in_channels),
            nn.ReLU(inplace=False),
            nn.Conv2d(
                in_channels, out_channels, kernel_size=3,
                stride=stride, padding=1, bias=False
            ),
            nn.BatchNorm2d(out_channels),
            nn.ReLU(inplace=False),
            nn.Conv2d(
                out_channels, out_channels, kernel_size=3,
                stride=1, padding=1, bias=False
            ),
        )
        self.shortcut = (
            nn.Identity()
            if stride == 1 and in_channels == out_channels
            else nn.Conv2d(
                in_channels, out_channels, kernel_size=1,
                stride=stride, bias=False
            )
        )

    def forward(self, x):
        main = self.branch(x)
        shortcut = self.shortcut(x)
        if main.shape != shortcut.shape:
            raise ValueError("Hai nhánh cần cùng shape trước phép cộng.")
        return main + shortcut


block_same = PreActResidualConvBlock(16, 16, stride=1)
image_features = torch.randn(2, 16, 32, 32)
assert block_same(image_features).shape == (2, 16, 32, 32)

block_down = PreActResidualConvBlock(16, 32, stride=2)
assert block_down(image_features).shape == (2, 32, 16, 16)
print("Kiểm tra shape của hai khối Conv: PASS")
~~~

Với batch rất nhỏ, thống kê của BatchNorm có thể không phù hợp; có thể nghiên cứu GroupNorm hoặc LayerNorm theo cấu trúc tensor. Khi lấy mẫu xuống, projection làm mất identity shortcut đúng nghĩa, nhưng vẫn cung cấp đường truyền bổ sung so với nhánh tích chập sâu. Ví dụ sử dụng kernel \(3\times3\), stride và padding tiêu chuẩn cho đầu vào kích thước chẵn; nếu thay kernel/stride/dilation hoặc kích thước lẻ, hãy tính và kiểm tra shape thực tế.

## 7. Thí nghiệm có đối chứng trên một bài toán dự đoán

Để xem residual có hữu ích trong một tác vụ cụ thể hay không, cần so sánh **mạng có skip** và **mạng không skip** với cùng tập dữ liệu, độ sâu, số tham số, hàm mất mát, optimizer và ngân sách huấn luyện. Không nên so sánh mạng rất sâu có skip với mạng nông không skip rồi kết luận chỉ skip connection tạo ra toàn bộ khác biệt.

Ta sử dụng dữ liệu nhị phân **tổng hợp**, tạo nhãn từ quan hệ phi tuyến giữa các cột. Không có kết quả nào được giả định trước; mã in metric thu được sau khi chạy.

### 7.1. Tạo dữ liệu và hai mô hình có cùng số tham số

~~~python
torch.manual_seed(2026)
features = torch.randn(2400, 12)
score = (
    features[:, 0] * features[:, 1]
    + torch.sin(features[:, 2])
    - 0.5 * features[:, 3]
)
labels = (score > 0).float()

# Chia 1600 train / 400 validation / 400 test.
order = torch.randperm(2400)
train_ids = order[:1600]
val_ids = order[1600:2000]
test_ids = order[2000:]


class DeepVectorClassifier(nn.Module):
    def __init__(self, use_skip, depth=6, width=32):
        super().__init__()
        self.stem = nn.Linear(12, width)
        self.blocks = nn.Sequential(*[
            ResidualVectorBlock(
                width=width, hidden=64, use_skip=use_skip,
                init_identity=False
            )
            for _ in range(depth)
        ])
        self.head = nn.Linear(width, 1)

    def forward(self, x):
        return self.head(self.blocks(self.stem(x))).squeeze(-1)


torch.manual_seed(99)
residual_model = DeepVectorClassifier(use_skip=True)
plain_model = copy.deepcopy(residual_model)
for layer in plain_model.blocks:
    layer.use_skip = False

param_count = lambda net: sum(
    p.numel() for p in net.parameters() if p.requires_grad
)
assert param_count(plain_model) == param_count(residual_model)
print("Số tham số mỗi mô hình:", param_count(residual_model))
~~~

Các mô hình được khởi tạo từ cùng trọng số nhưng có đường forward khác nhau. Cả hai dùng logits, loss nhị phân, cùng chỉ số chia tập. Vì label là hàm của các cột đầu vào nên không có bước trích đặc trưng phức tạp trong ví dụ này. Trong bài toán thực tế, chuẩn hóa phải chỉ fit trên train và các mẫu theo người/phiên/chuỗi cần chia theo group hoặc thời gian khi phù hợp.

### 7.2. Huấn luyện, chọn epoch bằng validation và đánh giá test

~~~python
def fit_classifier(model, seed=123, epochs=50):
    criterion = nn.BCEWithLogitsLoss()
    optimizer = torch.optim.AdamW(
        model.parameters(), lr=1e-3, weight_decay=1e-4
    )
    x_train, y_train = features[train_ids], labels[train_ids]
    x_val, y_val = features[val_ids], labels[val_ids]
    best_loss = float("inf")
    best_weights = copy.deepcopy(model.state_dict())
    best_epoch = 0
    history = []

    for epoch in range(1, epochs + 1):
        model.train()
        generator = torch.Generator().manual_seed(seed + epoch)
        epoch_order = torch.randperm(len(x_train), generator=generator)

        loss_sum = 0.0
        for batch_ids in epoch_order.split(64):
            optimizer.zero_grad(set_to_none=True)
            logits = model(x_train[batch_ids])
            loss = criterion(logits, y_train[batch_ids])
            loss.backward()
            optimizer.step()
            loss_sum += loss.item() * len(batch_ids)

        model.eval()
        with torch.inference_mode():
            validation_loss = criterion(
                model(x_val), y_val
            ).item()
        train_loss = loss_sum / len(x_train)
        history.append((epoch, train_loss, validation_loss))

        if validation_loss < best_loss:
            best_loss = validation_loss
            best_epoch = epoch
            best_weights = copy.deepcopy(model.state_dict())

    model.load_state_dict(best_weights)
    model.eval()
    return model, best_epoch, best_loss, history


plain_trained, plain_epoch, plain_val, plain_history = fit_classifier(
    plain_model
)
residual_trained, residual_epoch, residual_val, residual_history = (
    fit_classifier(residual_model)
)

def test_accuracy(model):
    with torch.inference_mode():
        logits = model(features[test_ids])
        predicted = (logits >= 0).float()
        return (predicted == labels[test_ids]).float().mean().item()


print("Không skip:",
      "best epoch =", plain_epoch,
      "validation loss =", round(plain_val, 4),
      "test accuracy =", round(test_accuracy(plain_trained), 4))
print("Có skip:",
      "best epoch =", residual_epoch,
      "validation loss =", round(residual_val, 4),
      "test accuracy =", round(test_accuracy(residual_trained), 4))
~~~

Đây là **thí nghiệm minh họa**, không phải kết quả được bảo đảm. Cùng 50 epoch và cùng tham số không đồng nghĩa chi phí forward/backward hoàn toàn bằng nhau, nhưng tạo một điểm xuất phát tương đối công bằng. Để báo cáo có ý nghĩa thống kê hơn, lặp lại với nhiều seed, ghi thời gian chạy, tính trung bình và độ phân tán metric; so sánh cả train loss, validation loss, gradient norm và độ ổn định khi thay độ sâu.

Sau khi nhìn kết quả:

- Nếu residual cải thiện train loss lẫn validation loss ở nhiều lần chạy, có bằng chứng nó giúp tối ưu trên tác vụ này.
- Nếu cả hai huấn luyện tốt như nhau, residual vẫn có thể hữu ích ở độ sâu khác nhưng chưa có lý do khẳng định cần dùng ở cấu hình hiện tại.
- Nếu residual kém hơn, kiểm tra độ lớn nhánh cập nhật, normalization, learning rate, độ sâu và khởi tạo trước khi suy luận về toàn bộ họ kiến trúc.

Việc chọn độ sâu, learning rate hoặc phiên bản block phải dựa trên validation. Tập test chỉ nên dùng cho kết quả cuối sau khi đã chốt cấu hình.

## 8. Ứng dụng trong các họ mạng nơ-ron

### 8.1. Ảnh: ResNet và U-Net

Trong mạng tích chập sâu, residual block thường cộng kết quả của một chuỗi convolution với đầu vào hoặc một phép chiếu của đầu vào. Những khối giữ nguyên kích thước thường dùng identity shortcut; những khối thay đổi số kênh hoặc stride dùng projection shortcut. Nhiều khối có thể xếp thành từng stage theo độ phân giải.

Trong tác vụ phân đoạn ảnh, U-Net chuyển đặc trưng từ encoder sang decoder qua skip connection, thường **concatenate** theo chiều kênh sau khi đưa về cùng độ phân giải. Cơ chế này bổ sung chi tiết không gian từ tầng sớm cho quá trình tái tạo độ phân giải. Mục đích giữ chi tiết không gian của U-Net khác với mục đích tăng độ sâu dễ tối ưu của residual addition, dù cả hai cùng dùng đường đi tắt.

### 8.2. Văn bản và chuỗi: Transformer

Transformer sử dụng residual addition quanh các sublayer attention và feed-forward. Mỗi token có biểu diễn \(d\) chiều; kết quả sublayer phải có cùng chiều để cộng. Nếu attention kết hợp thông tin giữa các token thì shortcut giúp truyền biểu diễn hiện có của từng token sang khối tiếp theo.

Trong Transformer encoder/decoder, cần chú ý cả **mask** cho các token padding và mask nhân quả ở tác vụ dự đoán token kế tiếp. Residual không thể sửa lỗi nếu attention nhìn thông tin tương lai bị cấm. Với mạng rất sâu, pre-norm, residual scaling hoặc khởi tạo thích hợp có thể hỗ trợ độ ổn định, nhưng cần xem cấu trúc cụ thể.

### 8.3. Âm thanh và chuỗi thời gian

Với CNN xử lý spectrogram hoặc waveform, residual block giúp xếp nhiều tầng trích đặc trưng theo thời gian/tần số. Với dự báo chuỗi thời gian, shortcut có thể mang giá trị nền (ví dụ xu hướng hoặc dự đoán tuyến tính) để một nhánh học phần điều chỉnh. Có thể viết:

\[
\widehat{\boldsymbol{y}}
=\widehat{\boldsymbol{y}}_{\mathrm{baseline}}
+F(\boldsymbol{x}),
\]

trong đó hai thành phần phải cùng chiều và cùng ý nghĩa đơn vị. Đây là **residual prediction** ở đầu ra, có liên hệ về ý tưởng học phần sai khác nhưng khác với việc bắt buộc cộng \(F(\boldsymbol{x})\) vào biểu diễn ẩn \(\boldsymbol{x}\).

Điều kiện quan trọng của chuỗi thời gian là không đưa dữ liệu tương lai vào đặc trưng hoặc chuẩn hóa của dự đoán hiện tại. Shortcut duy trì thông tin nhưng không tự xử lý được vấn đề rò rỉ thời gian.

### 8.4. Đồ thị: message passing có đường tắt

Trong mạng nơ-ron đồ thị, mỗi lớp thường tổng hợp thông tin từ các nút lân cận. Có thể dùng:

\[
\boldsymbol{H}^{(\ell+1)}
=\boldsymbol{H}^{(\ell)}
+F_{\ell}\!\left(
\boldsymbol{H}^{(\ell)},A\right),
\]

trong đó \(A\) là biểu diễn cấu trúc cạnh, còn \(\boldsymbol{H}^{(\ell)}\) là ma trận đặc trưng nút. Residual giúp giảm rủi ro biểu diễn qua nhiều lớp trở nên quá khó phân biệt, nhưng **không bảo đảm loại bỏ oversmoothing hoặc oversquashing**. Oversmoothing là xu hướng biểu diễn nhiều nút trở nên giống nhau; oversquashing liên quan đến việc nén thông tin từ quá nhiều nút xa qua các vùng thông tin hạn hẹp. Để xử lý có thể cần các thiết kế khác như thay cách tổng hợp, kết nối đồ thị, kích thước biểu diễn hoặc cơ chế attention.

### 8.5. Lúc nào nên chọn addition, lúc nào chọn concatenation?

| Yêu cầu | Lựa chọn thường hợp lý | Giới hạn |
| --- | --- | --- |
| Giữ đường gradient trực tiếp khi stacking nhiều block cùng chiều | Residual addition với identity shortcut | Nhánh \(F\) quá mạnh vẫn có thể làm bất ổn. |
| Cần giảm độ phân giải hoặc đổi kênh | Projection residual hoặc downsampling rõ ràng | Đường tắt không còn identity thuần túy. |
| Cần giữ hai nhóm đặc trưng riêng biệt, ví dụ encoder/decoder | Concatenation skip | Tốn bộ nhớ và làm tăng chiều/kênh. |
| Cần kiểm soát mức hiệu chỉnh của nhánh residual | Scaled hoặc gated residual | Tăng siêu tham số hoặc tham số gate; gate có thể bão hòa. |
| Cần thí nghiệm đơn giản để xác định hiệu quả của chiều sâu | So sánh plain và residual cùng depth/width | Kiểm soát initialization, optimizer và ngân sách chạy. |

Không có một kiểu skip connection tốt nhất cho mọi dữ liệu. Lựa chọn phải gắn với **cấu trúc biểu diễn, mục tiêu dự đoán và kết quả thực nghiệm**.

## 9. Lỗi phổ biến và cách chẩn đoán

| Triệu chứng hoặc lỗi | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không cộng được hai tensor | Sai số kênh, spatial size hoặc chiều đặc trưng | In shape và dùng projection/upsample/crop theo thiết kế. |
| Phép cộng chạy nhưng kết quả sai | Broadcasting ngoài ý muốn | Assertion hai shape bằng nhau trước addition. |
| Mô hình rất sâu cho loss hoặc gradient bùng nổ | Nhánh residual quá lớn, init/normalization/lr chưa phù hợp | Quan sát chuẩn activation/gradient theo block; thử giảm lr, residual scaling hoặc init phù hợp. |
| Gradient vẫn rất nhỏ dù có skip | Activation/norm sau phép cộng, nhánh triệt tiêu shortcut, projection kém điều kiện | Vẽ đồ thị toán tử, xem Jacobian và đo gradient theo độ sâu. |
| Đặt mọi trọng số của nhánh bằng 0 | Khó phá đối xứng; một số lớp không nhận gradient | Chỉ đặt zero-init ở phép biến đổi cuối khi chiến lược yêu cầu. |
| Quên normalization thích hợp | Phân phối activation khó kiểm soát khi mạng sâu | Đánh giá BatchNorm/LayerNorm/GroupNorm theo kiến trúc và batch size. |
| Dùng `relu_` hoặc toán tử in-place làm hỏng biến cần backward | Autograd cần bản gốc của tensor | Dùng phép toán không in-place khi đang xây dựng/kiểm thử; xem lỗi autograd. |
| Dùng shortcut để nối đặc trưng khác độ phân giải mà không căn chỉnh | Thông tin theo vị trí không còn tương ứng | Định nghĩa rõ upsampling/downsampling và alignment trước nối hoặc cộng. |
| Thay skip lẫn width, depth và optimizer trong một so sánh | Không biết yếu tố nào gây khác biệt | Thay từng biến, giữ cùng dữ liệu, seed và ngân sách. |
| Metric test tăng sau nhiều lần thử trên test | Test đã tham gia chọn cấu hình | Chọn bằng validation và giữ test cuối cùng độc lập. |

Ngoài loss, hãy theo dõi **gradient norm** và **activation norm** của từng block. Một đồ thị hữu ích có trục ngang là vị trí block, trục dọc là \(\|\nabla_{\boldsymbol{h}_{\ell}}\mathcal{L}\|_2\) và \(\|\boldsymbol{h}_{\ell}\|_2\); vẽ cho nhiều seed và ghi lại thời điểm đo. Gradient norm khác nhau chưa đủ chứng minh chất lượng tổng quát hóa, nhưng giúp xác định đường truyền tín hiệu bất thường.

## 10. Bài tập thực hành và tự đối chiếu

Hãy giải từng bài độc lập trước khi mở đáp án. Các bài sử dụng dữ kiện riêng, không cộng kết quả của bài trước sang bài sau.

### Bài 1 — Công thức forward/backward

Cho \(F(x)=2x\), một khối residual một chiều \(y=x+F(x)\), và loss \(\mathcal{L}=\tfrac12(y-t)^2\). Với \(x=1\), \(t=0\), tính \(y\), loss và \(d\mathcal{L}/dx\). So sánh với mạng không shortcut \(y=F(x)\) tại cùng \(x,t\).

### Bài 2 — Khối có nhánh triệt tiêu

Cho \(F(x)=-x\) nên \(y=x+F(x)\). Tính \(dy/dx\). Kết quả này cho thấy giới hạn gì của câu phát biểu “có residual là gradient không thể biến mất”?

### Bài 3 — Shape của projection shortcut

Một tensor ảnh có shape `[8, 24, 64, 64]`. Nhánh chính dùng convolution stride 2 để xuất `[8, 48, 32, 32]`. Hãy chọn một phép toán tối thiểu cho shortcut để có thể cộng với nhánh chính. Nếu stride của shortcut là 1, chuyện gì xảy ra?

### Bài 4 — Pre-LN và Post-LN

Viết công thức một sublayer của Transformer theo dạng pre-LN và post-LN. Cho biết dạng nào có đường shortcut không bắt buộc đi qua đạo hàm LayerNorm sau phép cộng, và giải thích vì sao điều này có thể hữu ích khi tăng độ sâu.

### Bài 5 — Thiết kế so sánh thực nghiệm

Bạn muốn biết residual connection có cải thiện mạng dự báo chuỗi thời gian hay không. Hãy đề xuất cách chia dữ liệu, hai mô hình đối chứng, các yếu tố phải giữ cố định và ít nhất ba đại lượng cần báo cáo ngoài test error.

### Bài 6 — Residual addition hay concatenation?

Trong một mô hình phân đoạn ảnh, decoder có feature map `[B, 64, 128, 128]`; encoder cung cấp tensor `[B, 32, 128, 128]`. Nếu chọn U-Net style concatenation theo kênh, shape sau nối là bao nhiêu? Nếu muốn cộng residual theo phần tử, cần xử lý gì?

<details>
<summary><strong>Đáp án và gợi ý tự đối chiếu</strong></summary>

**Bài 1.** Có skip: \(y=1+2=3\), \(\mathcal{L}=\tfrac12(3)^2=4.5\); \(dy/dx=1+2=3\), nên \(d\mathcal{L}/dx=(y-t)\,dy/dx=3\cdot3=9\). Không skip: \(y=2\), loss bằng \(2\), đạo hàm \(d\mathcal{L}/dx=2\cdot2=4\). Đây là ví dụ số học: gradient có skip lớn hơn **không tự chứng minh loss hay khả năng học sẽ tốt hơn**.

**Bài 2.** \(y=x-x=0\) cho mọi \(x\), do đó \(dy/dx=0\). Đạo hàm nhánh \(F\) bằng \(-1\) triệt tiêu hạng shortcut \(+1\), nên residual không thể bảo đảm gradient khác 0 trong mọi trường hợp.

**Bài 3.** Có thể dùng convolution \(1\times1\) với 24 input channels, 48 output channels, stride 2, cho output `[8, 48, 32, 32]` để cộng. Nếu shortcut stride 1, spatial size vẫn 64×64 và phép cộng không hợp lệ (ngoài ra còn khác số kênh nếu không projection).

**Bài 4.** Pre-LN: \(y=x+F(\operatorname{LN}(x))\). Post-LN: \(y=\operatorname{LN}(x+F(x))\). Pre-LN giữ hạng \(I\) trong Jacobian qua phép cộng; post-LN nhân thêm Jacobian của LayerNorm ở bên ngoài tổng. Điều này làm pre-LN thường thuận lợi hơn cho gradient khi mô hình rất sâu, nhưng không phải bảo đảm mọi thiết lập đều tốt hơn.

**Bài 5.** Chia train trước, validation tiếp theo và test ở đoạn tương lai; bảo đảm cửa sổ không rò rỉ. So sánh plain và residual cùng số block, chiều rộng và nhánh \(F\), loss/optimizer/learning rate, batch size, tiền xử lý và ngân sách huấn luyện; chạy nhiều seed. Ngoài test MAE/RMSE, báo train/validation loss, gradient norm theo block, thời gian chạy, số tham số và độ biến thiên metric giữa các seed.

**Bài 6.** Concatenation theo kênh cho shape `[B, 96, 128, 128]`. Addition cần hai tensor cùng số kênh và không gian: có thể dùng convolution \(1\times1\) để đưa 32 kênh encoder thành 64 kênh, hoặc chọn một phép chiếu tương thích ở nhánh kia. Phép nối không tự mang ý nghĩa residual identity.

</details>

## 11. Tổng hợp các quy tắc thiết kế

1. **Bắt đầu từ shape.** Chỉ cộng các tensor có cùng shape và ý nghĩa trục tương ứng; đổi chiều bằng projection khi cần.
2. **Nhận biết đường identity thật.** Công thức \(x+F(x)\) giữ đường trực tiếp; activation/normalization sau tổng hoặc projection sẽ thay đổi Jacobian shortcut.
3. **Khởi tạo có chủ đích.** Để khối gần identity khi phù hợp, có thể khởi tạo phép biến đổi cuối của nhánh residual bằng 0 hoặc dùng hệ số residual nhỏ.
4. **Không bỏ qua kỹ thuật ổn định khác.** Residual giúp tối ưu nhưng không bảo đảm loại bỏ vanishing/exploding gradients, overfitting hay sai sót về dữ liệu.
5. **So sánh bằng thực nghiệm.** Giữ dữ liệu, độ sâu, tham số, optimizer và tiêu chí đánh giá tương ứng; báo số liệu từ lần chạy thật, không đoán kết quả.

Trọng tâm của residual connection là **đưa một đường chuyển tiếp trực tiếp qua nhiều khối để mô hình chủ yếu học phép điều chỉnh biểu diễn**. Nhờ đó mạng sâu thường dễ tối ưu hơn, đặc biệt khi phối hợp với activation, normalization và initialization phù hợp. Skip connection có nhiều biến thể — cộng, chiếu, nối chiều, cổng — và lựa chọn nào hữu ích phải được chứng minh bằng kết quả huấn luyện, đánh giá và khả năng tái lập trên loại dữ liệu đang xử lý.
