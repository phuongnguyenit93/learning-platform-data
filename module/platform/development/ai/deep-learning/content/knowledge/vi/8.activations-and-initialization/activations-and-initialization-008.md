# Thiết kế pre-activation, post-activation và vị trí normalization

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **giá trị trước/sau hàm kích hoạt** với cách gọi **pre-activation block** và **post-activation block** trong kiến trúc mạng.
2. Mô tả thứ tự của phép biến đổi tuyến tính/tích chập, normalization, activation và cộng nhánh tắt; giải thích tại sao đổi thứ tự làm thay đổi hàm mà mạng biểu diễn.
3. Phân tích sự khác nhau giữa **ResNet v1 (post-activation)** và **ResNet v2 (pre-activation)**, đặc biệt là dòng thông tin và gradient trên nhánh tắt.
4. So sánh **pre-norm** với **post-norm** trong Transformer và nhận diện đúng các tensor được chuẩn hóa.
5. Chọn BatchNorm, LayerNorm, GroupNorm, InstanceNorm hoặc RMSNorm theo loại dữ liệu, kích thước batch và yêu cầu suy luận.
6. Viết được hai kiểu residual block bằng PyTorch, kiểm tra shape, gradient, chế độ train/eval và thiết kế một thí nghiệm so sánh công bằng.

Bài thuộc chương **Kích hoạt và khởi tạo** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, đồng thời so sánh kiến trúc, cách học biểu diễn và tối ưu thông qua kết quả thực nghiệm. Vị trí của activation và normalization là một quyết định kiến trúc: nó ảnh hưởng không chỉ đầu ra forward mà cả điều kiện lan truyền gradient, bộ nhớ, tính ổn định và hành vi khi triển khai.

## 1. Hiểu đúng từ ngữ: pre-activation có hai ngữ cảnh

Trong một neuron hoặc lớp dense, ta thường viết:

\[
z=Wx+b,\qquad a=\phi(z).
\]

- **Pre-activation value**: \(z\), giá trị *trước khi* áp dụng hàm kích hoạt \(\phi\).
- **Post-activation value**: \(a=\phi(z)\), giá trị *sau khi* áp dụng hàm kích hoạt.

Khi thảo luận **cấu trúc residual block**, các thuật ngữ **pre-activation block** và **post-activation block** mô tả **thứ tự đặt các toán tử so với lớp convolution/linear và phép cộng nhánh tắt**. Hai nghĩa có liên quan nhưng không đồng nhất:

- **Post-activation kiểu ResNet v1**: nhiều phép tích chập có BatchNorm và ReLU sau tích chập; đầu ra của khối thường có ReLU **sau phép cộng residual**.
- **Pre-activation kiểu ResNet v2**: BatchNorm và ReLU được đặt **trước** tích chập trong nhánh residual; phiên bản *full pre-activation* không đặt ReLU sau phép cộng residual.
- **Pre-norm và post-norm trong Transformer**: phân biệt việc đặt LayerNorm **trước phép biến đổi attention/FFN** hay **sau khi cộng residual**, không phải tên khác của \(z\) và \(a\) trong một neuron.

**Cảnh báo thuật ngữ:** Không suy từ chữ "pre" rằng mọi pre-activation block đều phải chuẩn hóa giá trị \(z\) của một phép nhân ma trận vừa xảy ra. Cần **vẽ và kiểm tra đúng thứ tự từng toán tử**.

### 1.1. Vì sao thứ tự không thể đổi tùy ý?

Với phép chuẩn hóa \(\operatorname{Norm}\), kích hoạt phi tuyến \(\phi\), và biến đổi có tham số \(f_\theta\), nhìn chung:

\[
\phi(\operatorname{Norm}(f_\theta(x)))
\ne
\operatorname{Norm}(\phi(f_\theta(x)))
\ne
f_\theta(\phi(\operatorname{Norm}(x))).
\]

Ví dụ, ReLU biến mọi giá trị âm thành 0. Nếu đặt normalization **sau ReLU**, normalization có thể dịch và chia tỉ lệ các số 0 đó thành giá trị âm trở lại. Nếu đặt normalization **trước ReLU**, ngưỡng kích hoạt được áp vào phân phối đã chuẩn hóa. Do đó, thay đổi vị trí không chỉ thay tốc độ mà còn thay đổi **dạng biểu diễn và đạo hàm**.

## 2. Nhắc lại ba phép toán cốt lõi

Một khối phổ biến trong CNN/MLP là **biến đổi có trọng số → normalization → activation**:

\[
z=f_\theta(x),\qquad
\tilde z=\operatorname{Norm}(z),\qquad
h=\phi(\tilde z).
\]

Đây là một mẫu thiết kế hữu ích, không phải trật tự bắt buộc cho mọi kiến trúc.

| Phép toán | Tác dụng | Có tham số học được? |
|---|---|---|
| **Linear/Conv** | Biến đổi và phối hợp đặc trưng bằng ma trận hoặc kernel. | Trọng số, có thể có bias. |
| **Normalization** | Chuẩn hóa thống kê trên những trục được chọn; thường có scale \(\gamma\), shift \(\beta\). | Thường có tham số affine \(\gamma,\beta\); một số chế độ có thể tắt. |
| **Activation** | Áp dụng phi tuyến như ReLU, GELU, tanh, SiLU. | Phần lớn cố định; một số biến thể có tham số. |
| **Residual addition** | Cộng nhánh chính với đường tắt. | Bản thân phép cộng không có tham số; nhánh chiếu có thể có. |

### 2.1. ReLU trước và sau normalization

Xét ba giá trị trước normalization \((-2,0,2)\), giả sử dùng một phép chuẩn hóa có mean \(0\), standard deviation \(\sqrt{8/3}\), scale 1 và shift 0. **Norm → ReLU** cho đầu ra \((0,0,\sqrt{3/2})\).

Ngược lại, **ReLU → Norm** lấy ReLU trước thành \((0,0,2)\), rồi tính lại mean \(2/3\), variance \(8/9\). Bỏ qua \(\varepsilon\), đầu ra là:

\[
\left(-\frac{1}{\sqrt2},-\frac{1}{\sqrt2},\sqrt2\right).
\]

Hai đầu ra rõ ràng khác nhau, dù cùng dữ liệu và cùng những loại phép toán. Đây là ví dụ đại số để giải thích trật tự, **không phải số liệu benchmark**. Khi dùng BatchNorm thực, trục chuẩn hóa và thống kê train/eval còn phải xét riêng.

### 2.2. Normalization không đồng nghĩa với chuẩn hóa dữ liệu ban đầu

**Tiền xử lý dữ liệu** (ví dụ trừ mean và chia standard deviation của ảnh dựa trên tập train) và **normalization bên trong mạng** là hai bước khác nhau. BatchNorm/LayerNorm hoạt động trên activation trung gian, có thể có tham số học được và có quy tắc thống kê riêng. Không dùng việc "đã chuẩn hóa ảnh" làm lý do tự động loại bỏ mọi normalization bên trong mạng, cũng không dùng BatchNorm để hợp thức hóa một tập train/test bị chia sai.

## 3. Chọn đúng loại normalization và trục được chuẩn hóa

Phần lớn các normalization phổ biến có dạng:

\[
\hat x=\frac{x-\mu}{\sqrt{\sigma^2+\varepsilon}},
\qquad y=\gamma\hat x+\beta,
\]

nhưng **cách tính \(\mu,\sigma^2\)** khác nhau. Một số biến thể như RMSNorm không trừ mean.

| Loại | Thống kê được lấy trên trục nào? | Hành vi suy luận và tình huống sử dụng |
|---|---|---|
| **BatchNorm1d/2d/3d** | Theo **kênh**, tổng hợp qua batch và các trục không gian/thời gian thích hợp. Ví dụ `[B,C,H,W]`: mỗi kênh tính trên `B,H,W`. | Thường dùng running mean/variance ở `eval()`, phù hợp CNN khi batch/thống kê đủ ổn định. |
| **LayerNorm** | Theo các chiều **cuối** chỉ định trong `normalized_shape`. Ví dụ `[B,T,D]` với `LayerNorm(D)`: mỗi token dùng \(D\) đặc trưng của chính token đó. | Dùng thống kê của chính đầu vào ở cả train và eval; phổ biến cho Transformer. |
| **GroupNorm** | Chia các kênh thành \(G\) nhóm; với `[B,C,H,W]`, mỗi mẫu chuẩn hóa theo kênh trong nhóm và các vị trí không gian. | Không cần running statistics; hữu ích khi batch trên mỗi thiết bị nhỏ. |
| **InstanceNorm** | Với ảnh, thường tính theo **từng mẫu và từng kênh** qua các vị trí không gian. | Hay gặp trong xử lý ảnh/phong cách; cấu hình có hoặc không theo dõi running stats tùy tham số lớp. |
| **RMSNorm** | Tính root-mean-square trên chiều được chỉ định, **không trừ mean**. | Hay gặp ở khối Transformer; thông thường có hệ số scale, không bắt buộc shift. |

### 3.1. BatchNorm

Với một kênh và tập phần tử được gom trong quá trình train, BatchNorm ước lượng:

\[
\mu_B=\frac1m\sum_{i=1}^{m} x_i,\qquad
\sigma_B^2=\frac1m\sum_{i=1}^{m}(x_i-\mu_B)^2,
\]
\[
y_i=\gamma\frac{x_i-\mu_B}{\sqrt{\sigma_B^2+\varepsilon}}+\beta.
\]

Ví dụ, hai giá trị đầu vào \([1,3]\) của cùng một đặc trưng cho mean 2 và variance (mẫu số \(m=2\)) bằng 1. Khi \(\gamma=1,\beta=0,\varepsilon\approx0\), chúng trở thành \([-1,1]\).

Trong PyTorch, BatchNorm train chuẩn hóa dựa trên thống kê batch; khi theo dõi running stats, bộ đệm running mean/variance được cập nhật để phục vụ `eval()`. **Running statistics là buffer, không phải trọng số được tối ưu bằng gradient.** Quy tắc ước lượng/cập nhật variance lưu trong bộ đệm có chi tiết triển khai riêng, nên không coi phép tính toy trên là công thức đầy đủ của mọi framework.

BatchNorm có hai khác biệt cần nhớ:

1. Khi **train**, đầu ra một mẫu có thể phụ thuộc những mẫu **khác cùng batch**, vì chúng cùng góp vào thống kê.
2. Khi **eval** và có running stats, mẫu được chuẩn hóa theo thống kê đã tích lũy, nên đổi batch của một mẫu thường không đổi mean/variance được dùng để chuẩn hóa nó.

Nếu batch quá nhỏ, không đại diện, hoặc dữ liệu thay đổi đáng kể qua domain, running stats có thể không phù hợp. Trên `[B,C,H,W]`, không nên suy đơn giản "B=1 thì BatchNorm luôn lỗi": một kênh vẫn có thể có nhiều giá trị không gian; tuy nhiên thống kê có thể nhiễu. Khi số phần tử cho một kênh trong tập huấn luyện thực sự chỉ còn **1**, nhiều triển khai BatchNorm train sẽ báo lỗi hoặc không thể ước lượng hợp lý variance.

### 3.2. LayerNorm

Với một token có vector \(x=(x_1,\ldots,x_D)\):

\[
\mu_{\text{LN}}=\frac1D\sum_{j=1}^{D}x_j,\qquad
\sigma_{\text{LN}}^2=\frac1D\sum_{j=1}^{D}(x_j-\mu_{\text{LN}})^2.
\]

\(\operatorname{LayerNorm}(D)\) chuẩn hóa \(D\) đặc trưng cho **từng token và từng mẫu**. Vì không cần gộp dữ liệu trên batch, nó thường ổn định khi batch size bằng 1. Dùng `nn.LayerNorm(D)` trực tiếp cho tensor channels-last `[B,T,D]` là tự nhiên; với CNN channels-first `[B,C,H,W]`, không thể coi `nn.LayerNorm(C)` là tương đương với BatchNorm2d(C) nếu không chuyển thứ tự trục hoặc thiết kế normalized_shape tương ứng.

### 3.3. GroupNorm và RMSNorm

GroupNorm thường dùng với CNN khi GPU chỉ đủ batch nhỏ hoặc khi muốn tránh thống kê xuyên batch. Ví dụ `nn.GroupNorm(num_groups=4,num_channels=32)` chia 32 kênh thành 4 nhóm, mỗi nhóm 8 kênh; **số nhóm phải chia hết số kênh**. Với `GroupNorm(1,C)`, phép tính thống kê bao trùm mọi kênh và vị trí không gian trong một mẫu, nhưng **không đồng nhất trong mọi thiết lập** với `LayerNorm(C)` trên dữ liệu channels-last do trục và tham số affine khác nhau.

RMSNorm cho vector \(x\in\mathbb R^D\):

\[
\operatorname{RMSNorm}(x)
=\gamma\odot\frac{x}{\sqrt{\frac1D\sum_{j=1}^{D}x_j^2+\varepsilon}}.
\]

RMSNorm không trừ mean, nên không thể thay LayerNorm mà mặc định giữ nguyên hành vi. Lựa chọn cần dựa trên kiến trúc, benchmark và mục tiêu của thí nghiệm.

## 4. Post-activation trong residual CNN: kiểu ResNet v1

Một **basic residual block kiểu ResNet v1** thường có cấu trúc nhánh chính:

\[
F(x)=\operatorname{BN}_2\Big(
\operatorname{Conv}_2(
\operatorname{ReLU}(\operatorname{BN}_1(\operatorname{Conv}_1(x)))
)\Big).
\]

Đầu ra khối (với shortcut là identity và các shape bằng nhau):

\[
\boxed{y_{\text{post}}=\operatorname{ReLU}\big(x+F(x)\big).}
\]

~~~mermaid
flowchart LR
    X["x"] --> C1["Conv 1"]
    C1 --> B1["BN 1"]
    B1 --> R1["ReLU"]
    R1 --> C2["Conv 2"]
    C2 --> B2["BN 2"]
    B2 --> ADD["Cộng +"]
    X --> ADD
    ADD --> R2["ReLU sau cộng"]
    R2 --> Y["y"]
~~~

Đây là thứ tự của **basic block được mô tả trong bài**, không phải khẳng định mọi residual CNN đều sử dụng đúng hai convolution và hai BatchNorm. Một số biến thể bottleneck hoặc thiết kế hiện đại thay đổi số lớp, activation và vị trí normalization.

### 4.1. Đặc điểm của phép kích hoạt sau cộng

Phép cộng residual cung cấp một đường tắt cho thông tin:

\[
u=x+F(x),\qquad y=\operatorname{ReLU}(u).
\]

Với \(u>0\), đạo hàm của ReLU là 1; với \(u<0\), đạo hàm là 0. Vì thế, dù có nhánh tắt \(x\), **ReLU sau phép cộng vẫn có thể chặn gradient** trên những phần tử rơi vào miền âm:

\[
\frac{\partial y}{\partial x}
=D_{\mathrm{ReLU}}(u)\,[I+J_F(x)],
\]

trong đó \(J_F\) là Jacobian của nhánh residual và \(D_{\mathrm{ReLU}}\) biểu diễn đạo hàm từng phần tử (bỏ qua điểm gãy tại 0). Đường tắt giúp học, nhưng **không phải một ánh xạ identity hoàn toàn không bị biến đổi ở đầu ra khối**.

Nếu shortcut cần đổi số kênh hoặc giảm kích thước, nó có thể dùng projection \(\operatorname{Proj}(x)\). Lúc ấy công thức đúng là \(y=\operatorname{ReLU}(\operatorname{Proj}(x)+F(x))\); không được gọi projection đó là identity.

## 5. Pre-activation trong residual CNN: kiểu ResNet v2

Một basic block theo phong cách **full pre-activation** đặt BatchNorm và ReLU **trước convolution** trên nhánh residual:

\[
F_{\text{pre}}(x)=
\operatorname{Conv}_2\left(
\operatorname{ReLU}\left(
\operatorname{BN}_2\left(
\operatorname{Conv}_1\left(
\operatorname{ReLU}(\operatorname{BN}_1(x))
\right)\right)\right)\right).
\]

Khi shortcut là identity và shape bằng nhau:

\[
\boxed{y_{\text{pre}}=x+F_{\text{pre}}(x).}
\]

~~~mermaid
flowchart LR
    X["x"] --> B1["BN 1"]
    B1 --> R1["ReLU"]
    R1 --> C1["Conv 1"]
    C1 --> B2["BN 2"]
    B2 --> R2["ReLU"]
    R2 --> C2["Conv 2"]
    C2 --> ADD["Cộng +"]
    X --> ADD
    ADD --> Y["y: không ReLU sau cộng"]
~~~

Điểm đáng chú ý là **shortcut \(x\) đi thẳng vào phép cộng**, không bị ReLU sau phép cộng. Với \(F_{\text{pre}}\) trơn theo từng miền hoạt động:

\[
\frac{\partial y_{\text{pre}}}{\partial x}
=I+J_{F_{\text{pre}}}(x).
\]

Số hạng \(I\) thể hiện đường đi trực tiếp qua nhánh tắt cho gradient. Qua nhiều residual block giữ nguyên shape:

\[
x_L=x_l+\sum_{i=l}^{L-1}F_i(x_i),
\]

nên có một đường đóng góp trực tiếp từ \(x_l\) đến \(x_L\). Điều này góp phần giải thích tại sao pre-activation thường được cân nhắc để huấn luyện mạng residual rất sâu. Tuy vậy, **không phải bảo đảm gradient luôn ổn định**: Jacobian của các nhánh residual vẫn có thể gây ảnh hưởng lớn, và kết quả còn tùy initialization, normalization, optimizer và dữ liệu.

### 5.1. Ví dụ số đơn giản

Giả sử tại một phần tử, shortcut mang \(x=-2\) và nhánh residual cho \(F(x)=1\):

| Khối | Công thức đầu ra | Kết quả |
|---|---|---:|
| Post-activation có ReLU sau cộng | \(\operatorname{ReLU}(-2+1)\) | \(0\) |
| Pre-activation không ReLU sau cộng | \(-2+1\) | \(-1\) |

Ví dụ cho thấy phép ReLU sau cộng cắt giá trị âm, còn khối pre-activation cho phép thông tin có dấu tiếp tục đi qua. Trong mạng thật, \(F\) của hai loại khối được tạo bởi **hai chuỗi phép toán khác nhau**, nên ví dụ này chỉ tách riêng tác dụng của activation sau phép cộng.

### 5.2. Điều kiện để shortcut thực sự là identity

Shortcut \(x\rightarrow x+F(x)\) chỉ là identity **khi input và output có cùng shape**. Nếu cần đổi chiều kênh hoặc giảm độ phân giải, có thể dùng convolution chiếu `1×1` hoặc phép chiếu khác. Khi đó:

\[
y=\operatorname{Proj}(x)+F(x).
\]

Tính chất dòng gradient trực tiếp qua shortcut vẫn có thể hữu ích, nhưng \(\partial\operatorname{Proj}(x)/\partial x\) không nhất thiết là \(I\). Nếu triển khai mô hình có downsampling, còn phải thiết kế stride, normalization và vị trí projection tương ứng.

### 5.3. Số chiều và cách gắn BatchNorm

Với tensor ảnh channels-first `[B,C,H,W]`:

- Post-activation: `Conv2d(C_in,C_out) → BatchNorm2d(C_out) → ReLU`. Norm nhận **số kênh đầu ra** của convolution.
- Pre-activation: `BatchNorm2d(C_in) → ReLU → Conv2d(C_in,C_out)`. Norm nhận **số kênh đầu vào** của convolution.

Đây là lỗi code khá phổ biến khi đổi block: giữ `BatchNorm2d(C_out)` ở phía trước convolution dù input thực có \(C_{\text{in}}\) kênh.

## 6. Transformer: pre-norm và post-norm đặt ở đâu?

Trong Transformer, khối attention và feedforward thường được nối với **residual connections** và **LayerNorm hoặc RMSNorm**. Hai thiết kế quan trọng:

### 6.1. Pre-norm Transformer

Cho đầu vào \(x\in\mathbb R^{B\times T\times D}\), một dạng pre-LayerNorm:

\[
\begin{aligned}
u&=x+\operatorname{Attention}(\operatorname{LN}_1(x)),\\
y&=u+\operatorname{FFN}(\operatorname{LN}_2(u)).
\end{aligned}
\]

~~~mermaid
flowchart LR
    X["x"] --> LN1["LN 1"]
    LN1 --> A["Attention"]
    A --> S1["Cộng +"]
    X --> S1
    S1 --> LN2["LN 2"]
    LN2 --> F["FFN"]
    F --> S2["Cộng +"]
    S1 --> S2
    S2 --> Y["y"]
~~~

Pre-norm đưa normalization vào **nhánh biến đổi**, còn shortcut của mỗi sublayer đi qua phép cộng trực tiếp. Điều này thường giúp gradient đi qua các khối sâu thuận lợi và được dùng trong nhiều Transformer hiện đại, song độ ổn định cuối cùng vẫn cần được đo.

### 6.2. Post-norm Transformer

Một dạng post-LayerNorm:

\[
\begin{aligned}
u&=\operatorname{LN}_1\big(x+\operatorname{Attention}(x)\big),\\
y&=\operatorname{LN}_2\big(u+\operatorname{FFN}(u)\big).
\end{aligned}
\]

~~~mermaid
flowchart LR
    X["x"] --> A["Attention"]
    A --> S1["Cộng +"]
    X --> S1
    S1 --> LN1["LN 1"]
    LN1 --> F["FFN"]
    F --> S2["Cộng +"]
    LN1 --> S2
    S2 --> LN2["LN 2"]
    LN2 --> Y["y"]
~~~

Ở post-norm, **đầu ra phép cộng được đưa qua normalization**, nên đường tắt không còn có Jacobian đúng bằng identity xuyên qua **toàn bộ sublayer**. Ví dụ, với \(u=\operatorname{LN}(x+F(x))\), đạo hàm có dạng:

\[
\frac{\partial u}{\partial x}
=J_{\operatorname{LN}}(x+F(x))\,[I+J_F(x)].
\]

Các phiên bản post-norm có thể hoạt động tốt với lựa chọn khởi tạo, lịch learning rate và cấu hình phù hợp; không nên khẳng định pre-norm luôn có chất lượng test tốt hơn.

### 6.3. Không nhầm LayerNorm theo token với normalization theo batch

Với tensor `[B,T,D]`, `nn.LayerNorm(D)` chuẩn hóa **D đặc trưng cuối** cho từng token trong từng mẫu. Vì thế:

- Batch size thay đổi không trực tiếp làm thống kê LN của một token thay đổi.
- `LayerNorm(D)` không tự che các token padding trong attention hoặc loss. Khi có padding, **attention mask và loss mask** vẫn phải được thiết kế đúng.
- Pre-norm và post-norm trong Transformer nói về **thứ tự tương đối với attention/FFN và residual**. Lựa chọn GELU/ReLU/SiLU trong FFN là một quyết định liên quan nhưng riêng biệt.

## 7. Vị trí normalization theo loại dữ liệu và quy mô batch

Một quyết định thiết kế hợp lý bắt đầu từ **shape, kích thước batch trên mỗi thiết bị, mức phụ thuộc giữa các mẫu và tính chất lúc suy luận**.

| Miền dữ liệu | Shape ví dụ | Gợi ý cần thử | Ràng buộc và nguy cơ |
|---|---|---|---|
| **Ảnh — CNN** | `[B,C,H,W]` | Conv–BN–ReLU, residual pre-activation, hoặc Conv–GN–ReLU. | BN có thống kê theo batch/kênh; GN thường thuận tiện cho batch nhỏ. |
| **Âm thanh — spectrogram CNN** | `[B,C,F,T]` | BatchNorm2d/GroupNorm trong CNN; LayerNorm ở encoder chuỗi. | Độ dài/miền nhiễu khác nhau; padding và thời lượng ảnh hưởng thống kê. |
| **Văn bản — Transformer** | `[B,T,D]` | Pre-LayerNorm hoặc RMSNorm; thử post-norm có điều kiện kiểm soát. | Cần mask padding/causal; không norm chung cả batch theo nhầm trục. |
| **Chuỗi thời gian** | `[B,T,D]` hoặc `[B,C,T]` | LN với dữ liệu dạng token; GN/BN1d trong temporal CNN khi phù hợp. | Thống kê theo thời gian có thể làm lộ thông tin tương lai nếu norm nhìn cả cửa sổ chứa các điểm chưa được biết lúc dự báo. |
| **Đồ thị — GNN** | `[N,D]` nút hoặc batch nhiều đồ thị | LN/GN/graph-specific normalization tùy mô hình. | Số nút và phân bố theo đồ thị rất khác; phụ thuộc nút/cạnh làm việc tính thống kê trở nên nhạy cảm. |

### 7.1. Khi batch nhỏ và khi chạy phân tán

**BatchNorm** lấy thống kê dựa vào những phần tử được gom. Với batch nhỏ trên từng GPU, đặc biệt khi feature map cũng nhỏ, mean/variance có thể nhiễu. **GroupNorm hoặc LayerNorm** là các lựa chọn thử nghiệm thường dùng vì không cần gộp thống kê qua batch. **SyncBatchNorm** có thể tổng hợp thống kê giữa các tiến trình/GPU được hỗ trợ, nhưng tăng chi phí giao tiếp và không tự khắc phục dữ liệu không đại diện.

Nếu dùng gradient accumulation, việc tích lũy nhiều micro-batch **không tự khiến BatchNorm nhìn thấy thống kê của toàn bộ batch hiệu dụng**: mỗi forward vẫn tính theo micro-batch thực chạy. Đây là điểm quan trọng khi đổi cấu hình VRAM và đánh giá hiệu năng.

### 7.2. Không vô tình dùng thông tin tương lai

Trong dự báo chuỗi thời gian, nếu input của mô hình chứa cửa sổ từ thời điểm \(t-L+1\) đến \(t\), việc normalization trên **toàn bộ cửa sổ lịch sử đã biết** có thể hợp lệ. Nhưng chuẩn hóa dự đoán tại thời điểm \(t\) bằng thống kê tính từ \(t+1,\ldots,t+h\) trong tương lai có thể tạo **data leakage**. Thứ tự lớp pre/post norm không tự bảo đảm chống rò rỉ: giao thức tạo input và mask mới quyết định thông tin nào hợp lệ.

### 7.3. Suy luận từng mẫu và kiểm tra domain shift

Một mạng dùng BatchNorm có thể cho kết quả khác khi chạy `train()` và `eval()` trên cùng đầu vào, vì thống kê được dùng khác nhau. Nếu running mean/variance được học từ ảnh trong điều kiện ánh sáng A nhưng triển khai ở điều kiện B, việc đánh giá độ dịch chuyển phân phối là cần thiết. Các kiểu norm theo từng mẫu cũng không tự động xử lý domain shift; chúng đơn giản có cơ chế thống kê khác.

## 8. Tương tác giữa activation, normalization và khởi tạo trọng số

**Khởi tạo tham số** quyết định phân phối activation và độ lớn gradient lúc bắt đầu. Vị trí normalization có thể làm thay đổi mức độ nhạy của mạng đối với khởi tạo, nhưng không xóa bỏ yêu cầu thiết kế phù hợp.

### 8.1. Vì sao phương sai trọng số quan trọng?

Với neuron có \(d\) đầu vào độc lập, có mean 0 và variance xấp xỉ \(v_x\), nếu các trọng số độc lập, mean 0 và variance \(v_w\), thì một phép xấp xỉ cho pre-activation là:

\[
\operatorname{Var}(z)\approx d\,v_w v_x.
\]

Khi tăng chiều sâu, nếu variance của activation tăng hoặc giảm quá nhanh, các lớp sau dễ nhận tín hiệu có thang đo không phù hợp. Tương tự, gradient có thể nổ hoặc biến mất.

Một số quy tắc khởi tạo thường dùng:

- **Xavier/Glorot:** Phù hợp làm baseline cho các tầng với kích hoạt có tính chất gần tuyến tính quanh gốc như tanh, tùy dạng phân phối và cách tính fan-in/fan-out.
- **He/Kaiming:** Thường dùng cho ReLU và các biến thể phù hợp, cân nhắc hệ số gain và fan.
- **Transformer/residual:** Có thể cần chiến lược scale riêng cho các nhánh residual hoặc attention/FFN, phụ thuộc công thức block và độ sâu.

Các quy tắc này dựa trên giả định gần đúng về phân phối độc lập; chúng **không bảo đảm** mọi mạng rất sâu hội tụ. Khi normalization đã có scale \(\gamma\), shift \(\beta\), đôi khi có thể bỏ bias không cần thiết của convolution/linear ngay trước norm; tuy nhiên quyết định này phụ thuộc thứ tự lớp và khả năng hấp thụ bias của norm.

### 8.2. Gamma, beta và khởi tạo gần identity

Với norm có affine:

\[
y=\gamma\hat x+\beta,
\]

khởi tạo thường gặp là \(\gamma=1\), \(\beta=0\). Chúng là **tham số có thể được học** (khi bật affine), khác với running mean/variance của BatchNorm.

Trong một số thiết kế residual, người ta muốn nhánh \(F(x)\) **bắt đầu nhỏ** để khối gần \(y=x\). Có thể thiết kế hệ số scale nhánh residual hoặc khởi tạo đặc biệt cho **lớp cuối nhánh**. Ví dụ, với kiểu post-activation có BatchNorm cuối nhánh, đặt gamma của norm cuối gần 0 có thể khiến \(F(x)\approx0\) ban đầu, nhưng phép \(\operatorname{ReLU}(x+F(x))\) sau cộng vẫn ngăn toàn khối trở thành identity trên đầu vào âm. Trong pre-activation không có ReLU sau cộng, nhánh gần 0 khiến toàn khối gần \(x\) thực sự hơn khi shortcut là identity.

**Không sao chép máy móc cách zero-initialize gamma của BN cuối vào mọi pre-activation block.** Ở full pre-activation hai-conv, BN thường nằm **trước** convolution nên không có BN cuối sau convolution để đặt gamma như trong post-activation. Nếu cần nhánh gần 0, phải chọn giải pháp phù hợp cấu trúc cụ thể.

### 8.3. Đặt normalization trước hay sau dropout?

Dropout làm biến đổi ngẫu nhiên activation khi train, còn phần lớn cấu hình inference sẽ tắt dropout. Nếu đặt dropout ngay trước BatchNorm, thống kê train của BN có thể chịu tác động từ nhiễu dropout và khác với phân phối inference. Vì vậy cần cân nhắc kỹ và kiểm chứng; nhiều kiến trúc dùng dropout **sau activation hoặc trong các nhánh residual**, không phải một quy tắc áp dụng cho mọi mạng.

LayerNorm cũng có thể nhận đầu vào đã qua dropout, nhưng do tính thống kê theo từng mẫu, hiệu ứng khác BatchNorm. Trong Transformer, vị trí dropout quanh attention/FFN và residual là phần của **định nghĩa kiến trúc**; muốn so sánh pre/post norm phải giữ các quy ước dropout tương đương hoặc ghi rõ khác biệt.

## 9. PyTorch: so sánh residual block kiểu post-activation và pre-activation

Đoạn mã dưới đây tạo hai block hoạt động trên cùng shape `[B,C,H,W]`; mỗi block có **hai Conv2d \(3\times3\)** và **hai BatchNorm2d**, cùng số tham số học được. Các convolution đặt `bias=False` để tập trung vào thứ tự các toán tử. **Không có downsampling hoặc projection** nhằm bảo đảm shortcut đúng là identity.

~~~python
import torch
from torch import nn


class PostActivationBlock(nn.Module):
    """Kiểu ResNet-v1: Conv -> BN -> ReLU -> Conv -> BN -> Add -> ReLU."""

    def __init__(self, channels: int):
        super().__init__()
        self.conv1 = nn.Conv2d(
            channels, channels, kernel_size=3, padding=1, bias=False
        )
        self.bn1 = nn.BatchNorm2d(channels)
        self.relu = nn.ReLU(inplace=False)
        self.conv2 = nn.Conv2d(
            channels, channels, kernel_size=3, padding=1, bias=False
        )
        self.bn2 = nn.BatchNorm2d(channels)

    def forward(self, x):
        branch = self.relu(self.bn1(self.conv1(x)))
        branch = self.bn2(self.conv2(branch))
        return self.relu(x + branch)


class PreActivationBlock(nn.Module):
    """Kiểu full pre-activation: BN -> ReLU -> Conv -> BN -> ReLU
    -> Conv -> Add; không có ReLU sau phép cộng.
    """

    def __init__(self, channels: int):
        super().__init__()
        self.bn1 = nn.BatchNorm2d(channels)
        self.relu = nn.ReLU(inplace=False)
        self.conv1 = nn.Conv2d(
            channels, channels, kernel_size=3, padding=1, bias=False
        )
        self.bn2 = nn.BatchNorm2d(channels)
        self.conv2 = nn.Conv2d(
            channels, channels, kernel_size=3, padding=1, bias=False
        )

    def forward(self, x):
        branch = self.conv1(self.relu(self.bn1(x)))
        branch = self.conv2(self.relu(self.bn2(branch)))
        return x + branch


def count_trainable_parameters(module):
    return sum(p.numel() for p in module.parameters() if p.requires_grad)


torch.manual_seed(17)
base_input = torch.randn(4, 8, 12, 12)

for name, block in [
    ("post", PostActivationBlock(channels=8)),
    ("pre", PreActivationBlock(channels=8)),
]:
    block.train()
    x = base_input.clone().requires_grad_(True)
    output_train = block(x)
    assert output_train.shape == x.shape

    # Loss giả lập để kiểm tra luồng gradient; không phải bài toán phân loại.
    loss = output_train.square().mean()
    loss.backward()

    print(
        name,
        "parameters=", count_trainable_parameters(block),
        "output_shape=", tuple(output_train.shape),
        "input_gradient_norm=", float(x.grad.norm()),
    )

    block.eval()
    with torch.no_grad():
        output_eval = block(base_input)
    print(name, "eval_shape=", tuple(output_eval.shape))
~~~

### 9.1. Kỳ vọng về shape và số tham số

Với `channels=8`, mỗi convolution \(3\times3\) có \(8\times8\times3\times3=576\) trọng số, hai lớp convolution có 1.152 trọng số. Mỗi `BatchNorm2d(8)` có 8 gamma và 8 beta, tức 16 tham số có thể học; hai BatchNorm có 32 tham số. Tổng cho mỗi block là:

\[
\boxed{1152+32=1184\text{ tham số học được}.}
\]

BatchNorm còn có **running mean, running variance và bộ đệm đếm batch** khi bật theo dõi thống kê, nhưng chúng **không được tính là tham số học bằng gradient**. Cả hai block giữ shape `[4,8,12,12]`, có cùng số Conv, BatchNorm và tham số, nhưng **đặt toán tử ở vị trí khác**.

### 9.2. Không suy diễn quá mức từ phép kiểm thử

Ví dụ chỉ xác minh rằng forward/backward chạy và tensor có shape đúng. Giá trị gradient norm và output train/eval **không được cung cấp trước** vì phụ thuộc khởi tạo và môi trường. Một scalar loss giả lập như `output.square().mean()` không đủ kết luận block nào tốt hơn trên ảnh thật. Khi muốn so sánh công bằng, cần gắn block vào cùng hệ thống dữ liệu, mục tiêu và giao thức đánh giá.

**Chú ý về `train()` và `eval()`:** BatchNorm dùng thống kê batch trong chế độ train và running stats trong chế độ eval (với thiết lập mặc định). Vì vậy, một đầu vào có thể cho tensor đầu ra khác nhau giữa hai chế độ, ngay cả khi không cập nhật trọng số. Khi đánh giá mô hình, phải dùng `model.eval()` và chế độ không tính gradient phù hợp.

## 10. PyTorch: đặt LayerNorm trong Transformer

Ví dụ dưới đây dùng `nn.MultiheadAttention`, `nn.LayerNorm` và FFN để mô tả chính xác hai thứ tự. Với đầu vào `[B,T,D]`, attention và FFN đều trả tensor cùng `D` để có thể cộng residual. Ví dụ cố tình **không thêm dropout** để làm rõ vị trí normalization.

~~~python
import torch
from torch import nn


class PreNormTransformerBlock(nn.Module):
    def __init__(self, dim=16, num_heads=4):
        super().__init__()
        self.norm1 = nn.LayerNorm(dim)
        self.attn = nn.MultiheadAttention(
            embed_dim=dim, num_heads=num_heads, batch_first=True
        )
        self.norm2 = nn.LayerNorm(dim)
        self.ffn = nn.Sequential(
            nn.Linear(dim, 4 * dim),
            nn.GELU(),
            nn.Linear(4 * dim, dim),
        )

    def forward(self, x, key_padding_mask=None):
        normalized = self.norm1(x)
        attn_out, _ = self.attn(
            normalized, normalized, normalized,
            key_padding_mask=key_padding_mask,
            need_weights=False,
        )
        x = x + attn_out
        return x + self.ffn(self.norm2(x))


class PostNormTransformerBlock(nn.Module):
    def __init__(self, dim=16, num_heads=4):
        super().__init__()
        self.norm1 = nn.LayerNorm(dim)
        self.attn = nn.MultiheadAttention(
            embed_dim=dim, num_heads=num_heads, batch_first=True
        )
        self.norm2 = nn.LayerNorm(dim)
        self.ffn = nn.Sequential(
            nn.Linear(dim, 4 * dim),
            nn.GELU(),
            nn.Linear(4 * dim, dim),
        )

    def forward(self, x, key_padding_mask=None):
        attn_out, _ = self.attn(
            x, x, x,
            key_padding_mask=key_padding_mask,
            need_weights=False,
        )
        x = self.norm1(x + attn_out)
        return self.norm2(x + self.ffn(x))


torch.manual_seed(7)
tokens = torch.randn(2, 5, 16)
mask = torch.tensor([
    [False, False, False, False, True],
    [False, False, False, True, True],
])  # True = vị trí padding: không làm key/value trong attention.

for cls in (PreNormTransformerBlock, PostNormTransformerBlock):
    model = cls(dim=16, num_heads=4)
    outputs = model(tokens, key_padding_mask=mask)
    assert outputs.shape == (2, 5, 16)
    # Chỉ kiểm tra shape ở đây; chưa có mục tiêu hay nhãn huấn luyện.
    print(cls.__name__, tuple(outputs.shape))
~~~

**Lưu ý về padding:** `key_padding_mask` trong self-attention ngăn dùng vị trí padding như **key/value** khi tổng hợp attention. Các vị trí **query padding** có thể vẫn tạo output; khi tính loss trên token, phải loại các vị trí padding bằng mask phù hợp. Mã minh họa **không huấn luyện mô hình ngôn ngữ** và không tự thực hiện causal masking; nếu làm dự đoán token tiếp theo phải thêm cơ chế che tương lai.

### 10.1. Nên chọn phiên bản nào?

Pre-norm thường là điểm khởi đầu hợp lý khi xây Transformer sâu vì các nhánh tắt trực tiếp giúp luồng gradient. Post-norm vẫn có thể phù hợp với những cấu hình đã được kiểm chứng, nhất là khi cần tái tạo một kiến trúc tham chiếu. Kết quả cuối phải dựa trên thí nghiệm kiểm soát, không chỉ dựa vào một phát biểu tổng quát rằng phiên bản nào "mạnh hơn".

## 11. Thiết kế thí nghiệm so sánh thứ tự lớp

Để biết thay đổi vị trí normalization và activation **có thật sự ảnh hưởng** hay không, cần giữ các điều kiện phù hợp và báo cả hiệu năng lẫn khả năng huấn luyện.

### 11.1. Thí nghiệm CNN

**Bài toán minh họa:** phân loại ảnh \(32\times32\) thành nhiều lớp. Chọn cùng dataset và split train/validation/test (không nêu trước kết quả). Dùng cùng số stage, số kênh, kiểu optimizer, learning-rate schedule, batch, augmentation, tổng epoch và cách đo metric; thay đổi cách bố trí residual block:

| Thí nghiệm | Nhánh residual | Sau phép cộng | Mục tiêu kiểm chứng |
|---|---|---|---|
| **C1 — post** | Conv–BN–ReLU–Conv–BN | ReLU | Baseline kiểu post-activation. |
| **C2 — pre** | BN–ReLU–Conv–BN–ReLU–Conv | Identity | Đánh giá ảnh hưởng full pre-activation. |
| **C3 — small batch** | Giữ cấu trúc C2 nhưng thay norm phù hợp (ví dụ GN). | Identity | Xem lựa chọn norm có ích khi batch mỗi GPU nhỏ không. |

C1 và C2 có thể cùng số tham số với block giữ nguyên shape, nhưng **không có cùng phương trình forward**; sự khác biệt chính là điều cần thử. Với bài toán có downsampling, phải quy định rõ projection và stem cho mỗi loại kiến trúc, tránh vô tình đổi cả số stage hoặc quy mô mô hình.

### 11.2. Thí nghiệm Transformer

| Thí nghiệm | Sublayer attention | Sublayer FFN | Điều giữ cố định |
|---|---|---|---|
| **T1 — pre-norm** | \(x+\operatorname{Attn}(\operatorname{LN}(x))\) | \(u+\operatorname{FFN}(\operatorname{LN}(u))\) | Cùng số lớp/head, dim, vocab, tokenizer, dữ liệu, mask và ngân sách token. |
| **T2 — post-norm** | \(\operatorname{LN}(x+\operatorname{Attn}(x))\) | \(\operatorname{LN}(u+\operatorname{FFN}(u))\) | Như T1; ghi rõ khác biệt kỹ thuật huấn luyện nếu cần ổn định. |

Theo dõi **train loss, validation loss, gradient norm, thời gian/epoch hoặc token/s, VRAM, NaN/Inf, số bước hội tụ và metric theo tác vụ**. Với văn bản có thể là perplexity hoặc accuracy trên tác vụ mục tiêu; với phân loại ảnh là accuracy/macro-F1; với hồi quy chuỗi thời gian là MAE/RMSE.

### 11.3. Những điều kiện dễ làm thí nghiệm thiếu công bằng

1. **Batch effective vs batch của BatchNorm:** Gradient accumulation giữ batch hiệu dụng nhưng không thay thế thống kê BN của mỗi micro-batch.
2. **Khởi tạo khác giữa mô hình:** Ghi seed và phương pháp khởi tạo; chạy nhiều seed nếu kết quả sát nhau. Cùng seed không có nghĩa hai kiến trúc khác nhau sẽ nhận đúng cùng tensor trọng số.
3. **Normalization train/eval:** Phải gọi `eval()` khi đánh giá, nếu không running stats và hành vi dropout làm phép so sánh sai.
4. **Chế độ precision:** Mixed precision/bfloat16/float16 có thể đổi ổn định số và tốc độ; ghi rõ.
5. **Thay quá nhiều biến cùng lúc:** Đổi loại norm, vị trí norm, activation và learning rate trong một thí nghiệm khiến khó xác định nguyên nhân cải thiện.
6. **Độ sâu khác nhau:** Với mạng rất nông, sự khác biệt gradient giữa pre/post có thể nhỏ; không suy rộng sang mạng rất sâu nếu chưa kiểm chứng.

### 11.4. Cách ghi bảng kết quả

| Cấu hình | Seed | Batch | Thời gian/epoch | Đỉnh VRAM | Train loss cuối | Validation metric | Ghi chú |
|---|---:|---:|---|---|---|---|---|
| C1 post | *điền* | *điền* | *đo thực tế* | *đo thực tế* | *đo* | *đo* | BN chạy eval đúng. |
| C2 pre | *điền* | *điền* | *đo thực tế* | *đo thực tế* | *đo* | *đo* | Identity sau phép cộng. |
| C3 pre + GN | *điền* | *điền* | *đo thực tế* | *đo thực tế* | *đo* | *đo* | Batch nhỏ. |

Không điền số liệu phỏng đoán thành "kết quả". Muốn kết luận cải thiện có ý nghĩa thực tế, cần xem biến động giữa run, tài nguyên sử dụng và mục tiêu triển khai.

## 12. Chẩn đoán lỗi khi đổi vị trí activation và normalization

| Triệu chứng | Giả thuyết cần kiểm tra | Cách xử lý |
|---|---|---|
| Lỗi BatchNorm về số kênh | Norm đặt trước Conv nhưng vẫn dùng số kênh đầu ra. | Với pre-activation dùng `BatchNorm2d(C_in)`; in shape tại từng phép toán. |
| Lỗi cộng shortcut vì shape khác | Main branch đổi kích thước hoặc số kênh. | Thiết kế projection shortcut và stride đúng; test shape trước khi train. |
| Model train nhưng eval giảm mạnh | BN running stats chưa ổn định, quên `eval()`, hoặc domain shift. | Kiểm tra chế độ, thống kê, batch và phân phối dữ liệu. |
| Batch nhỏ làm BN dao động | Thống kê trên mỗi mini-batch quá nhiễu. | Thử GN/LN hoặc cấu hình batch phù hợp; đo chất lượng trên validation. |
| Gradient mất dần qua nhiều block | Activation sau cộng, nhánh residual hoặc scale khởi tạo khiến gradient yếu. | Ghi norm gradient theo stage, thử pre-activation, điều chỉnh khởi tạo/học suất. |
| LayerNorm báo sai normalized_shape | Tensor channels-first nhưng norm đang kỳ vọng đặc trưng ở chiều cuối. | Chuyển trục hoặc chọn normalized_shape/norm đúng với layout. |
| Token padding làm attention hoặc loss sai | Chỉ thêm LN mà không mask đúng padding/tương lai. | Thiết kế `key_padding_mask`, causal mask và loss mask phù hợp. |
| Kết quả thay đổi khi bật/tắt dropout | Nhiễu dropout ảnh hưởng dòng activation và thống kê norm. | Ghi thứ tự dropout, kiểm tra train/eval, so với baseline có kiểm soát. |
| Hai cấu hình cùng tham số nhưng độ chính xác khác nhau | Hàm forward và gradient đã khác vì thứ tự toán tử. | Kiểm tra phương trình block, không kết luận lỗi chỉ vì parameter count giống. |

## 13. Bài tập tự kiểm tra

### Bài 1 — Nhận diện vị trí lớp

Với mỗi chuỗi dưới đây, hãy nêu liệu nó tương ứng với một **block residual kiểu post-activation**, **full pre-activation**, hay **không đủ thông tin**:

1. `Conv → BN → ReLU → Conv → BN → (+ shortcut) → ReLU`.
2. `BN → ReLU → Conv → BN → ReLU → Conv → (+ shortcut)`.
3. `Linear → LayerNorm → GELU`, không có shortcut.
4. `x + Attention(LayerNorm(x))`.

### Bài 2 — Tính normalization đơn giản

Với batch gồm hai giá trị của cùng một kênh \([1,3]\), dùng mean theo hai giá trị, variance với mẫu số 2, \(\gamma=1\), \(\beta=0\), \(\varepsilon=0\).

1. Tính mean và variance.
2. Tính hai giá trị sau chuẩn hóa.
3. Vì sao không thể dùng hai kết quả trên như một khẳng định về output BatchNorm khi `eval()` nếu chưa biết running stats?

### Bài 3 — Đếm tham số và kiểm tra shortcut

Một residual block nhận tensor `[4,8,12,12]`, gồm hai convolution `8→8, 3×3, padding=1, bias=False` và hai BatchNorm2d(8) có affine. Shortcut là identity.

1. Đếm số tham số học được của block.
2. Khi đổi từ post-activation sang pre-activation mà vẫn dùng đúng hai convolution và hai BN trên cùng 8 kênh, số tham số có thay đổi không?
3. Nếu conv thứ hai đổi đầu ra thành 16 kênh mà shortcut giữ nguyên, phép cộng có còn đúng shape không? Cần làm gì?

### Bài 4 — Phân tích dòng gradient

Cho một biến vô hướng \(x=-2\), nhánh residual \(F(x)=1\).

1. Tính \(\operatorname{ReLU}(x+F(x))\) và \(x+F(x)\).
2. Tại \(x+F(x)<0\), ReLU sau cộng ảnh hưởng đến đạo hàm của đầu ra theo \(x\) thế nào?
3. Vì sao không thể khẳng định pre-activation luôn tránh mọi vanishing gradient?

### Bài 5 — Chọn norm theo batch

Một nhóm học viên chỉ đủ GPU để huấn luyện CNN ảnh độ phân giải cao với micro-batch 1 trên mỗi máy. Họ đang dùng BatchNorm2d và gradient accumulation 16 bước.

1. BatchNorm nhìn thấy bao nhiêu mẫu độc lập trong một lần forward?
2. Gradient accumulation có tự làm mean/variance BN được ước lượng từ 16 mẫu cùng lúc không?
3. Hãy đề xuất một loại normalization khác để thử và giải thích cách kiểm chứng nó có tốt hơn không.

### Bài 6 — Thiết kế Transformer

Input token có shape `[4,32,64]`. Một encoder block dùng 8 attention head và FFN mở rộng từ 64 lên 256 rồi trở lại 64.

1. Viết hai công thức attention sublayer của pre-norm và post-norm.
2. Với `LayerNorm(64)`, các chiều nào được chuẩn hóa?
3. Nếu chuỗi có token padding và dùng huấn luyện next-token prediction, cần kiểm tra thêm những loại mask nào?

### Bài 7 — Thí nghiệm có kiểm soát

Bạn muốn xác định việc đổi **post-activation ResNet block** thành **pre-activation ResNet block** có cải thiện bài toán phân loại ảnh 10 lớp hay không. Hãy thiết kế baseline, các biến cần giữ cố định, số liệu cần ghi và một nguy cơ khiến kết luận không công bằng.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** (1) Post-activation kiểu ResNet v1; (2) full pre-activation kiểu ResNet v2; (3) chỉ là chuỗi biến đổi affine–norm–activation, **không đủ** để gọi là một residual block; (4) pre-norm **attention sublayer** của Transformer (cần thêm thông tin để biết cả block hoàn chỉnh).

**Bài 2.** Mean \(2\); variance \(\big[(1-2)^2+(3-2)^2\big]/2=1\); đầu ra \([-1,1]\). Trong `eval()`, BatchNorm mặc định dùng running mean/variance tích lũy trong quá trình train; chúng có thể không bằng 2 và 1.

**Bài 3.** Mỗi conv có \(8\cdot8\cdot3\cdot3=576\) trọng số, hai conv là 1152. Mỗi BN có \(8+8=16\) tham số affine, hai BN là 32; tổng **1184 tham số học được**. Đổi thứ tự không đổi tổng khi số lớp và kênh giữ nguyên. Nếu main output có 16 kênh nhưng shortcut còn 8, cần **projection shortcut** phù hợp (và đảm bảo kích thước không gian) trước khi cộng.

**Bài 4.** Post-activation trả 0, pre-activation (không ReLU sau cộng) trả \(-1\). Ở miền âm, đạo hàm ReLU bằng 0, chặn gradient đi qua khối trên phần tử đó. Pre-activation còn có ảnh hưởng từ Jacobian của nhánh residual, các khối trước/sau, normalization và tối ưu, nên không bảo đảm mọi gradient đều khỏe.

**Bài 5.** Mỗi forward vẫn nhận micro-batch **1 mẫu** (với BN2d có thể có nhiều vị trí không gian cho thống kê). Accumulation 16 bước không tạo một phép BN trên batch gồm 16 mẫu. Thử **GroupNorm**, giữ nguyên split, kiến trúc, batch hiệu dụng, loss và ngân sách, đo validation metric, gradient/độ ổn định qua vài seed.

**Bài 6.** Pre-norm: \(x+\operatorname{Attn}(\operatorname{LN}(x))\). Post-norm: \(\operatorname{LN}(x+\operatorname{Attn}(x))\). `LayerNorm(64)` chuẩn hóa **64 đặc trưng cuối của từng token**. Cần key padding mask và cơ chế causal mask nếu dự đoán token tiếp theo, đồng thời che token padding trong loss.

**Bài 7.** Giữ cùng dữ liệu/split, stem, số tầng/kênh, optimizer, lịch learning rate, augmentation, batch, số epoch và cách chọn checkpoint. Báo train/validation loss, accuracy/macro-F1, gradient norm theo stage, tốc độ, peak VRAM và biến động nhiều seed. Một lỗi dễ gặp là quên `eval()` khi dùng BN hoặc đổi đồng thời optimizer/batch, khiến khó quy nguyên nhân.

</details>

## 14. Checklist thiết kế trước khi huấn luyện

- [ ] Xác định rõ **pre-activation value \(z\)** hay **pre-activation residual block** đang được đề cập.
- [ ] Vẽ đầy đủ thứ tự `Conv/Linear`, `BN/LN/GN/RMSNorm`, activation, cộng shortcut và các phép dropout.
- [ ] Ghi shape đầu vào/đầu ra của mọi phép toán; normalization dùng đúng kênh hoặc chiều đặc trưng.
- [ ] Kiểm tra shortcut có thật sự identity hay cần projection; nếu không dùng ReLU sau cộng, xác nhận đúng dụng ý kiến trúc.
- [ ] Với BN, quy định batch/micro-batch, `train()`/`eval()` và hành vi running stats.
- [ ] Với Transformer, xác định pre/post LayerNorm cho attention và FFN, xử lý padding/causal mask.
- [ ] Chọn khởi tạo trọng số, scale của nhánh residual, gamma/beta và learning rate nhất quán với thứ tự lớp.
- [ ] Chạy thử forward/backward với tensor giả lập, kiểm tra output, norm gradient và không có NaN/Inf.
- [ ] So sánh trên dữ liệu có chia tập hợp lệ, giữ các biến quan trọng cố định và lưu đầy đủ metric/chi phí.

**Điểm cốt lõi:** "Pre" hay "post" không phải một nhãn trang trí. Nó chỉ vị trí toán tử trong đồ thị tính toán và quyết định đường đi của dữ liệu lẫn gradient. Trong CNN, full pre-activation thường đưa BN/ReLU vào nhánh residual trước Conv và không dùng ReLU sau cộng; trong Transformer, pre-norm đưa normalization vào đầu mỗi nhánh attention/FFN. Chọn cấu hình nào cần căn cứ **kiến trúc, thống kê dữ liệu, batch, mục tiêu huấn luyện và thực nghiệm có kiểm soát**.
