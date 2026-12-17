# Tác động của phương sai trọng số đến activation và gradient

Khi khởi tạo mạng nơ-ron, các trọng số thường chưa mang thông tin về dữ liệu. Tuy nhiên, **độ lớn và phương sai** của chúng quyết định tín hiệu thay đổi ra sao khi đi qua nhiều tầng. Nếu trọng số quá nhỏ, các biểu diễn (*activations*) có thể co dần và gradient suy yếu; nếu quá lớn, activation hoặc gradient có thể phình lên, làm huấn luyện bất ổn. Khởi tạo phù hợp giúp tín hiệu đi qua mạng ở mức độ có thể học được ngay từ những bước đầu.

Bài học thuộc chương **Kích hoạt và khởi tạo** của mô-đun **AI_DEEP_LEARNING**. Nền tảng này hỗ trợ thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu bằng số liệu thực nghiệm.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò của **trung bình, phương sai và moment bậc hai** của activation, trọng số và gradient.
2. Suy ra một mô hình gần đúng cho sự thay đổi độ lớn activation và gradient qua tầng tuyến tính cùng hàm kích hoạt.
3. Phân biệt hệ quả của khởi tạo quá nhỏ, quá lớn và phù hợp với **ReLU**, **tanh**, **sigmoid**.
4. Giải thích công thức và điều kiện áp dụng của **Xavier/Glorot** và **He/Kaiming**, bao gồm `fan_in`, `fan_out`.
5. Sử dụng PyTorch để ghi **RMS activation**, **tỷ lệ ReLU hoạt động**, **RMS gradient** theo tầng ngay sau khởi tạo.
6. Thiết kế một thí nghiệm so sánh có kiểm soát thay vì kết luận từ một con số loss hoặc một lần chạy.
7. Nhận diện khi nào quy tắc khởi tạo đơn giản không đủ vì residual connection, normalization, độ rộng thay đổi hoặc cấu trúc dữ liệu đặc biệt.

## 2. Ba đại lượng cần theo dõi

Xét một tầng mạng truyền thẳng:

\[
\mathbf z^{(\ell)}
=W^{(\ell)}\mathbf a^{(\ell-1)}
+\mathbf b^{(\ell)},
\qquad
\mathbf a^{(\ell)}=\phi(\mathbf z^{(\ell)}).
\]

Trong đó:

- \(\mathbf a^{(\ell-1)}\): activation đi **vào** tầng \(\ell\).
- \(\mathbf z^{(\ell)}\): *pre-activation*, tức tín hiệu **trước** phi tuyến.
- \(\mathbf a^{(\ell)}\): activation **sau** phi tuyến.
- \(W^{(\ell)}\in\mathbb R^{n_{\mathrm{out}}\times n_{\mathrm{in}}}\): trọng số của tầng.
- \(\phi\): hàm kích hoạt, chẳng hạn ReLU, tanh hoặc sigmoid.

### 2.1. Trung bình và phương sai

Với biến ngẫu nhiên \(X\):

\[
\mu_X=\mathbb E[X],
\qquad
\operatorname{Var}(X)
=\mathbb E[(X-\mu_X)^2].
\]

Phương sai mô tả độ phân tán quanh trung bình. Nếu \(X\) có trung bình 0, ta có:

\[
\operatorname{Var}(X)=\mathbb E[X^2].
\]

Nhưng sau ReLU, activation thường có **trung bình dương**. Vì vậy, **moment bậc hai** \(q_X=\mathbb E[X^2]\) và **phương sai** không còn bằng nhau:

\[
q_X=\operatorname{Var}(X)+(\mathbb E[X])^2.
\]

Đây là phân biệt quan trọng khi giải thích hệ số khởi tạo He. Nhiều phép suy ra He dùng **moment bậc hai**, không khẳng định ReLU giữ nguyên phương sai toán học chính xác của activation sau mỗi tầng.

### 2.2. RMS giúp quan sát trên tensor

Với các phần tử \(x_1,\ldots,x_M\), đặt:

\[
\operatorname{RMS}(x)
=\sqrt{\frac1M\sum_{i=1}^M x_i^2}.
\]

RMS là căn bậc hai của moment bậc hai thực nghiệm, có cùng đơn vị với tensor. Ta sẽ đo đồng thời:

| Đại lượng | Ý nghĩa | Vì sao cần? |
|---|---|---|
| `z.mean()` | Trung bình pre-activation | Kiểm tra trôi trung bình giữa tầng |
| `z.std()` | Độ lệch chuẩn pre-activation | Cho biết sự phân tán trước phi tuyến |
| `rms(z)` | Độ lớn pre-activation | Phát hiện phình/co tín hiệu |
| `rms(a)` | Độ lớn activation sau kích hoạt | Theo dõi tín hiệu thật truyền sang tầng kế |
| `(z > 0).float().mean()` | Tỷ lệ ReLU đang hoạt động | Phát hiện nhiều phần tử bị ReLU chặn |
| `rms(z.grad)` | Độ lớn gradient đến pre-activation | Theo dõi lan truyền ngược qua các tầng |
| `rms(W.grad)` | Độ lớn gradient theo trọng số | Quan sát tín hiệu cập nhật tham số |

**Cẩn trọng:** RMS gradient trên các tầng **không đồng nghĩa** độ lớn cập nhật thực tế. Optimizer, learning rate, weight decay, gradient clipping, normalization và kích thước tensor còn ảnh hưởng đến bước cập nhật.

## 3. Tại sao phương sai trọng số ảnh hưởng đến forward?

### 3.1. Một tầng tuyến tính

Với một neuron chưa có bias:

\[
z=\sum_{j=1}^{n_{\mathrm{in}}}w_ja_j.
\]

Để phân tích đơn giản, giả sử tại lúc khởi tạo:

1. Các \(w_j\) độc lập, có kỳ vọng 0 và phương sai \(\sigma_w^2\).
2. Trọng số độc lập với \(a_j\); các tích \(w_ja_j\) có hiệp phương sai chéo bằng 0.
3. Các đầu vào có cùng moment bậc hai \(q_a=\mathbb E[a_j^2]\).
4. Bias ban đầu bằng 0.

Khi đó \(\mathbb E[z]=0\) và:

\[
\begin{aligned}
\operatorname{Var}(z)
&=\sum_{j=1}^{n_{\mathrm{in}}}
  \operatorname{Var}(w_ja_j)\\
&=n_{\mathrm{in}}\sigma_w^2q_a.
\end{aligned}
\]

Đặt \(q_z=\mathbb E[z^2]\). Vì \(\mathbb E[z]=0\):

\[
\boxed{
q_z=n_{\mathrm{in}}\sigma_w^2q_a
}.
\]

Công thức mô tả trực tiếp vai trò của **số đầu vào** và **phương sai trọng số**. Nếu một tầng nhận nhiều đầu vào hơn nhưng giữ cùng \(\sigma_w^2\), độ lớn tín hiệu có thể tăng lên ngay cả khi mỗi đầu vào không thay đổi.

### 3.2. Nhiều tầng tuyến tính

Với các tầng có cùng độ rộng \(n\), không có phi tuyến và những giả định gần đúng vẫn còn phù hợp:

\[
q_{\ell}\approx(n\sigma_w^2)q_{\ell-1}.
\]

Sau \(L\) tầng:

\[
q_L\approx(n\sigma_w^2)^Lq_0.
\]

- Nếu \(n\sigma_w^2<1\), moment bậc hai **giảm theo lũy thừa** khi đi sâu.
- Nếu \(n\sigma_w^2>1\), moment bậc hai **tăng theo lũy thừa**.
- Nếu \(n\sigma_w^2\approx1\), độ lớn tín hiệu được giữ gần mức ban đầu **theo mô hình lý tưởng hóa**.

Ví dụ: \(n=100\). Chọn trọng số có độ lệch chuẩn \(0.05\) tức \(\sigma_w^2=0.0025\) cho hệ số \(n\sigma_w^2=0.25\). Sau 4 tầng tuyến tính, moment bậc hai xấp xỉ \(0.25^4=0.00390625\) lần mức ban đầu. Chọn \(\sigma_w=0.2\) cho hệ số \(4\), sau 4 tầng xấp xỉ \(4^4=256\) lần.

Đây là ví dụ **dự đoán bằng công thức**, không phải số đo từ một mạng đã huấn luyện. Khi có phi tuyến, tương quan, bias hoặc normalization, quy luật này sẽ thay đổi.

## 4. Trường hợp ReLU: giữ moment bậc hai

### 4.1. ReLU thay đổi phân phối như thế nào?

ReLU được định nghĩa:

\[
\operatorname{ReLU}(z)=\max(0,z).
\]

Nếu \(z\) có phân phối **đối xứng quanh 0**, không có khối xác suất đáng kể ngay tại 0, ta có:

\[
\mathbb E[\operatorname{ReLU}(z)^2]
=\frac12\mathbb E[z^2].
\]

Vì vậy, nếu pre-activation \(z\) có moment bậc hai \(q_z\), activation sau ReLU có:

\[
q_{\operatorname{ReLU}(z)}=\frac12q_z.
\]

Kết hợp công thức của tầng tuyến tính:

\[
\boxed{
q_\ell
\approx\frac12
n_{\mathrm{in}}\sigma_w^2q_{\ell-1}
}.
\]

Muốn hệ số nhân ở forward gần 1:

\[
\frac12n_{\mathrm{in}}\sigma_w^2\approx1
\quad\Longrightarrow\quad
\boxed{\sigma_w^2\approx\frac2{n_{\mathrm{in}}}}.
\]

Đó là cơ sở của **khởi tạo He/Kaiming theo fan-in** cho ReLU.

### 4.2. Vì sao không gọi đây là bảo toàn phương sai chính xác?

Nếu \(Z\sim\mathcal N(0,s^2)\), kết quả chính xác là:

\[
\mathbb E[\operatorname{ReLU}(Z)]
=\frac{s}{\sqrt{2\pi}},
\qquad
\mathbb E[\operatorname{ReLU}(Z)^2]
=\frac{s^2}{2}.
\]

Do đó:

\[
\boxed{
\operatorname{Var}(\operatorname{ReLU}(Z))
=s^2\left(\frac12-\frac1{2\pi}\right)
}.
\]

Hệ số phương sai khoảng \(0.341\), khác hệ số **moment bậc hai** \(0.5\). Nếu mục tiêu giải thích hoặc đo lường là độ lớn tín hiệu qua ReLU, cần xác định mình đang theo dõi **`std`**, **variance** hay **RMS**. Gộp cả ba thành “phương sai được bảo toàn” sẽ dễ dẫn đến kết luận sai.

### 4.3. Bảng ảnh hưởng của độ lớn trọng số

Giả sử mọi tầng có \(n_{\mathrm{in}}=n_{\mathrm{out}}=n\), ReLU, bias 0, và các giả định gần đúng phù hợp. Gọi \(c\) là hệ số nhân trên **độ lệch chuẩn He**:

\[
\sigma_w=c\sqrt{\frac2n}.
\]

Khi đó:

\[
\frac{q_\ell}{q_{\ell-1}}\approx c^2.
\]

| Mức khởi tạo | \(\sigma_w\) | Hệ số \(q_\ell/q_{\ell-1}\) dự đoán | Xu hướng forward |
|---|---|---:|---|
| Nhỏ | \(0.35\sqrt{2/n}\) | \(0.1225\) | Activation co nhanh |
| Xavier cho tầng vuông ReLU | \(\sqrt{1/n}\) | \(0.5\) | Moment bậc hai giảm dần |
| He fan-in | \(\sqrt{2/n}\) | \(1.0\) | Moment bậc hai gần ổn định |
| Lớn | \(1.8\sqrt{2/n}\) | \(3.24\) | Activation có xu hướng phình nhanh |

Các hệ số là **lý thuyết tại khởi tạo**, không phải lời bảo đảm cho mạng hữu hạn, mọi dữ liệu hoặc toàn bộ quá trình huấn luyện.

## 5. Phương sai trọng số ảnh hưởng tới backward ra sao?

### 5.1. Quy tắc dây chuyền dưới dạng ma trận

Với tầng:

\[
z_\ell=W_\ell a_{\ell-1}+b_\ell,
\qquad
a_\ell=\phi(z_\ell),
\]

đặt \(\delta_\ell=\partial\mathcal L/\partial z_\ell\). Lan truyền ngược về tầng trước:

\[
\frac{\partial\mathcal L}{\partial a_{\ell-1}}
=W_\ell^\top\delta_\ell,
\]

\[
\boxed{
\delta_{\ell-1}
=\left(W_\ell^\top\delta_\ell\right)
\odot\phi'(z_{\ell-1})
}.
\]

Ký hiệu \(\odot\) là nhân từng phần tử. Gradient theo tham số của tầng \(\ell\) chứa tích giữa tín hiệu từ backward và activation từ forward:

\[
\frac{\partial\mathcal L}{\partial W_\ell}
=\delta_\ell a_{\ell-1}^\top
\]

cho một mẫu; với batch, các đóng góp được cộng hoặc chuẩn hóa theo định nghĩa loss.

Do đó, nếu **activation rất nhỏ**, gradient theo trọng số có thể nhỏ; nếu **gradient đi ngược rất nhỏ**, tầng đầu khó nhận đủ tín hiệu cập nhật dù activation vẫn lớn.

### 5.2. Mô hình gần đúng của độ lớn gradient

Với một tầng có \(n_{\mathrm{out}}\) đầu ra, trọng số độc lập, zero-mean, và những giả định gần đúng để bỏ qua tương quan giữa trọng số và gradient:

\[
q_{\delta,\ell-1}
\approx
n_{\mathrm{out}}\sigma_w^2
\mathbb E[\phi'(Z)^2]\,
q_{\delta,\ell}.
\]

Với ReLU, \(\phi'(z)=1\) khi \(z>0\) và bằng \(0\) khi \(z<0\). Nếu phân phối pre-activation đối xứng, liên tục:

\[
\mathbb E[\phi'(Z)^2]\approx\frac12.
\]

Suy ra:

\[
\boxed{
q_{\delta,\ell-1}
\approx\frac12n_{\mathrm{out}}\sigma_w^2
q_{\delta,\ell}
}.
\]

Đây là mô tả **giản lược của dòng gradient**, bỏ qua nhiều phụ thuộc thực tế: gradient và trọng số có thể tương quan; skip connection, normalization, chia sẻ tham số và loss ảnh hưởng đến phân phối gradient. Không dùng phương trình này để tính gradient chính xác của một batch cụ thể.

### 5.3. Tại sao fan-in và fan-out có thể đưa ra hai mục tiêu khác nhau?

- **Ổn định forward qua ReLU** gợi ý \(\sigma_w^2\approx2/n_{\mathrm{in}}\).
- **Ổn định backward qua ReLU** theo mô hình gần đúng gợi ý \(\sigma_w^2\approx2/n_{\mathrm{out}}\).

Với \(n_{\mathrm{in}}=n_{\mathrm{out}}\), hai yêu cầu trùng nhau. Nếu tầng mở rộng từ 64 lên 256 neuron, hai giá trị khác nhau:

\[
\sigma_{\mathrm{forward}}^2=\frac2{64},
\qquad
\sigma_{\mathrm{backward}}^2=\frac2{256}.
\]

Không có một giá trị duy nhất đồng thời thỏa cả hai điều kiện **trong mô hình đơn giản này** khi hai độ rộng khác nhau. Việc chọn `mode="fan_in"` hay `mode="fan_out"` cần theo kiến trúc và mục đích ổn định tín hiệu, thay vì luôn coi hai mode tương đương.

## 6. Xavier/Glorot và He/Kaiming: chọn khi nào?

### 6.1. Khởi tạo Xavier/Glorot

Với các hàm kích hoạt gần tuyến tính ở vùng hoạt động, ví dụ tanh quanh 0, một lựa chọn cân bằng forward và backward là:

\[
\boxed{
\operatorname{Var}(W)=
\frac2{n_{\mathrm{in}}+n_{\mathrm{out}}}
}
\quad\text{(Xavier normal)}.
\]

Tương ứng, Xavier uniform lấy mẫu:

\[
W_{ij}\sim U(-a,a),
\qquad
a=\sqrt{\frac6{n_{\mathrm{in}}+n_{\mathrm{out}}}},
\]

vì Uniform \((-a,a)\) có phương sai \(a^2/3\).

Xavier không phải phương thuốc chung cho mọi phi tuyến: với nhiều tầng **ReLU** vuông, hệ số moment bậc hai gần \(0.5\) mỗi tầng như bảng trước; dùng He thường phù hợp hơn để cân bằng sự “tắt” khoảng một nửa giá trị qua ReLU.

### 6.2. Khởi tạo He/Kaiming

Đối với ReLU:

\[
\boxed{
\operatorname{Var}(W)\approx\frac2{n_{\mathrm{in}}}
}
\quad\text{(He normal, fan-in)}.
\]

Với phân phối Uniform đối xứng:

\[
W_{ij}\sim U(-a,a),
\qquad
a=\sqrt{\frac6{n_{\mathrm{in}}}}.
\]

Điều này tương đương phương sai \(2/n_{\mathrm{in}}\).

Đối với **Leaky ReLU** có hệ số dốc âm \(\alpha\):

\[
\phi(z)=
\begin{cases}
z,&z>0,\\
\alpha z,&z\leq0,
\end{cases}
\]

nếu pre-activation đối xứng:

\[
\mathbb E[\phi(Z)^2]
=\frac{1+\alpha^2}{2}\mathbb E[Z^2].
\]

Để moment bậc hai forward gần ổn định:

\[
\boxed{
\operatorname{Var}(W)\approx
\frac{2}{(1+\alpha^2)n_{\mathrm{in}}}
}.
\]

Trong PyTorch, tham số \(\alpha\) cần khớp **negative slope thực tế** của hàm kích hoạt. Không lấy hệ số dành cho ReLU thường áp dụng tùy tiện cho mọi activation.

### 6.3. `fan_in` và `fan_out` trong các tầng

| Tầng | `fan_in` | `fan_out` | Lưu ý |
|---|---:|---:|---|
| Tuyến tính, trọng số shape `(out_features, in_features)` | `in_features` | `out_features` | PyTorch `Linear` dùng dạng \(y=xW^\top+b\) |
| Conv2d, trọng số `(out_channels, in_channels/groups, kH, kW)` | \((\text{in_channels}/\text{groups})k_Hk_W\) | \(\text{out_channels}k_Hk_W\) theo quy ước initializer | Nhóm, kernel và phép dùng/tái sử dụng trọng số ảnh hưởng phân tích |
| Ma trận tự định nghĩa shape `(in_features, out_features)` dùng trong `x @ W` | Phải xác nhận quy ước layout | Phải xác nhận quy ước layout | Các helper init có thể mặc định hiểu trọng số bị chuyển vị |

**Cảnh báo thực hành:** hàm `torch.nn.init.kaiming_normal_` với tensor hai chiều giả định layout giống `Linear.weight` (shape `[fan_out, fan_in]`). Nếu tự dùng trọng số shape `[fan_in, fan_out]` trong `x @ W`, cần cân nhắc **truyền `W.T` vào hàm khởi tạo** để tính fan đúng theo nghĩa thực tế; khởi tạo sai hướng có thể tạo độ lớn không mong muốn.

### 6.4. Code PyTorch cơ bản

```python
import torch
from torch import nn

relu_layer = nn.Linear(128, 64)
nn.init.kaiming_normal_(
    relu_layer.weight,
    mode="fan_in",
    nonlinearity="relu",
)
nn.init.zeros_(relu_layer.bias)

tanh_layer = nn.Linear(128, 64)
nn.init.xavier_normal_(tanh_layer.weight)
nn.init.zeros_(tanh_layer.bias)

leaky_layer = nn.Linear(128, 64)
negative_slope = 0.1
nn.init.kaiming_normal_(
    leaky_layer.weight,
    a=negative_slope,
    mode="fan_in",
    nonlinearity="leaky_relu",
)
nn.init.zeros_(leaky_layer.bias)
```

Các helper tự tính fan từ kích thước trọng số; người dùng vẫn phải chọn đúng **activation tiếp theo** và hiểu convention shape. Bias khởi tạo bằng 0 là lựa chọn thường gặp trong phân tích đơn giản, nhưng không phải định luật cho mọi kiến trúc (ví dụ cổng trong mạng tuần tự đôi khi có cách khởi tạo riêng).

## 7. Vì sao tanh và sigmoid có thể làm gradient biến mất?

### 7.1. Tanh: bão hòa ở hai phía

\[
\tanh(z)=\frac{e^z-e^{-z}}{e^z+e^{-z}},
\qquad
\tanh'(z)=1-\tanh^2(z).
\]

Khi \(|z|\) lớn, \(\tanh(z)\to\pm1\) và \(\tanh'(z)\to0\). Trọng số ban đầu **quá lớn** có thể làm pre-activation rơi nhiều vào vùng bão hòa, khiến gradient đi ngược bị nhân liên tục với các đạo hàm gần 0.

Với `tanh`, Xavier là điểm khởi đầu thông dụng. Nhưng dù dùng Xavier, mạng rất sâu vẫn có thể chịu các vấn đề gradient do tương quan và thay đổi phân phối tín hiệu. Cần đo thực tế thay vì dựa hoàn toàn vào công thức.

### 7.2. Sigmoid: đầu ra không zero-mean và đạo hàm bị chặn

\[
\sigma(z)=\frac1{1+e^{-z}},
\qquad
\sigma'(z)=\sigma(z)(1-\sigma(z)).
\]

Với mọi \(z\):

\[
0<\sigma'(z)\leq\frac14.
\]

Khi \(|z|\) lớn, đạo hàm gần 0; ngoài ra, đầu ra sigmoid nằm trong \((0,1)\) nên có **trung bình dương**, có thể gây trôi tâm tín hiệu khi xếp nhiều tầng.

Nhân nhiều đạo hàm nhỏ có thể khiến gradient trong mạng sâu rất yếu. Do đó sigmoid ít được ưu tiên làm phi tuyến cho **mọi tầng ẩn** của MLP sâu kiểu cổ điển, nhưng vẫn rất hữu ích ở **đầu ra xác suất nhị phân** hoặc **các cổng** trong kiến trúc như LSTM/GRU.

### 7.3. ReLU cũng có vùng mất gradient

ReLU không bão hòa ở phía dương, nhưng có gradient 0 khi \(z<0\). Nếu một neuron hiếm khi được kích hoạt trên dữ liệu, nó có thể nhận gradient rất yếu; tình trạng *dying ReLU* có thể xảy ra khi trọng số, bias và bước tối ưu khiến nhiều input rơi về phía âm.

Leaky ReLU cho gradient khác 0 ở phía âm, nhưng **không bảo đảm giải quyết mọi vấn đề gradient**. Phải kiểm tra tỷ lệ neuron hoạt động, gradient và hành vi sau nhiều bước huấn luyện.

| Activation | Khoảng đầu ra | Đạo hàm đặc trưng | Điểm cần lưu ý |
|---|---|---|---|
| ReLU | \([0,\infty)\) | \(0\) hoặc \(1\) ngoài điểm gãy | Bị chặn ở miền âm; He fan-in thường phù hợp |
| Leaky ReLU | \(\mathbb R\) | \(\alpha\) phía âm, \(1\) phía dương | Chỉnh gain theo \(\alpha\) |
| Tanh | \((-1,1)\) | \(1-\tanh^2(z)\) | Bão hòa khi \(|z|\) lớn; Xavier là baseline thường dùng |
| Sigmoid | \((0,1)\) | \(\sigma(z)(1-\sigma(z))\leq1/4\) | Bão hòa, đầu ra không zero-mean |
| GELU/SiLU | Không bị chặn phía dương | Đạo hàm trơn phụ thuộc \(z\) | Không tự động áp dụng hệ số ReLU đúng tuyệt đối |

## 8. Thí nghiệm PyTorch: đo activation và gradient theo tầng

Thí nghiệm này dùng MLP sâu với **tám tầng ẩn ReLU**, cùng dữ liệu tổng hợp, nhãn cố định, một tầng phân loại và cùng hàm loss. Ta thay **duy nhất cách khởi tạo các tầng ẩn**. Đo độ lớn activation và gradient **ngay sau khởi tạo, trước khi optimizer cập nhật**.

Không cần tải dữ liệu từ Internet. Cài PyTorch phù hợp với máy, chạy trên CPU để minh họa; nếu muốn đánh giá tốc độ GPU cần phép đo riêng. Mã sau không giả định kết quả đo cụ thể trước khi thực sự thực thi.

### 8.1. Mã thực nghiệm đầy đủ

```python
import math
import torch
from torch import nn
from torch.nn import functional as F

WIDTH = 128
DEPTH = 8
NUM_CLASSES = 10
BATCH_SIZE = 256


def rms(tensor):
    """RMS của tensor, dưới dạng float Python."""
    return tensor.detach().square().mean().sqrt().item()


class DeepReLUNet(nn.Module):
    def __init__(self, width=WIDTH, depth=DEPTH, classes=NUM_CLASSES):
        super().__init__()
        self.hidden = nn.ModuleList(
            [nn.Linear(width, width) for _ in range(depth)]
        )
        self.output = nn.Linear(width, classes)

    def forward_with_traces(self, x):
        pre_activations = []
        activations = []
        h = x
        for layer in self.hidden:
            z = layer(h)
            # z là tensor trung gian có grad_fn, cần retain_grad
            # để quan sát gradient của loss theo pre-activation.
            z.retain_grad()
            h = F.relu(z)
            pre_activations.append(z)
            activations.append(h)
        logits = self.output(h)
        return logits, pre_activations, activations


def initialize_hidden(model, scheme):
    """Chỉ thay init của tầng ẩn; output head giữ mặc định."""
    with torch.no_grad():
        for layer in model.hidden:
            fan_in = layer.in_features
            he_std = math.sqrt(2.0 / fan_in)

            if scheme == "small":
                nn.init.normal_(
                    layer.weight, mean=0.0, std=0.35 * he_std
                )
            elif scheme == "xavier":
                nn.init.xavier_normal_(layer.weight)
            elif scheme == "he":
                nn.init.kaiming_normal_(
                    layer.weight,
                    mode="fan_in",
                    nonlinearity="relu",
                )
            elif scheme == "large":
                nn.init.normal_(
                    layer.weight, mean=0.0, std=1.8 * he_std
                )
            else:
                raise ValueError(f"Unknown scheme: {scheme}")

            nn.init.zeros_(layer.bias)


def measure(scheme, x, labels, model_seed=2027):
    # Mỗi điều kiện khởi đầu cùng seed và cùng cấu trúc.
    torch.manual_seed(model_seed)
    model = DeepReLUNet()
    initialize_hidden(model, scheme)

    logits, preacts, acts = model.forward_with_traces(x)
    loss = F.cross_entropy(logits, labels)
    model.zero_grad(set_to_none=True)
    loss.backward()

    records = []
    for depth, (layer, z, a) in enumerate(
        zip(model.hidden, preacts, acts), start=1
    ):
        assert z.grad is not None
        assert layer.weight.grad is not None
        records.append({
            "layer": depth,
            "pre_rms": rms(z),
            "pre_std": z.detach().std(unbiased=False).item(),
            "activation_rms": rms(a),
            "active_fraction": (z.detach() > 0).float().mean().item(),
            "grad_pre_rms": rms(z.grad),
            "grad_weight_rms": rms(layer.weight.grad),
        })
    return loss.item(), records


def main():
    # Không thay đổi bộ dữ liệu khi thay init.
    generator = torch.Generator().manual_seed(2026)
    x = torch.randn(BATCH_SIZE, WIDTH, generator=generator)
    labels = torch.randint(
        NUM_CLASSES, (BATCH_SIZE,), generator=generator
    )

    print("Dữ liệu:", tuple(x.shape))
    print("Số tầng ẩn:", DEPTH)
    for scheme in ("small", "xavier", "he", "large"):
        loss, rows = measure(scheme, x, labels)
        print(f"\nINIT: {scheme:7s} | loss ban đầu = {loss:.6f}")
        print("layer | pre_RMS | act_RMS | active | grad_z_RMS")
        for row in rows:
            print(
                f"{row['layer']:5d} | "
                f"{row['pre_rms']:7.4g} | "
                f"{row['activation_rms']:7.4g} | "
                f"{row['active_fraction']:6.2%} | "
                f"{row['grad_pre_rms']:10.4g}"
            )

        early = rows[0]
        late = rows[-1]
        print(
            "Độ lớn activation tầng cuối so với tầng đầu:",
            late["activation_rms"]
            / max(early["activation_rms"], 1e-30),
        )
        print(
            "Grad pre-activation tầng đầu / tầng cuối:",
            early["grad_pre_rms"]
            / max(late["grad_pre_rms"], 1e-30),
        )


if __name__ == "__main__":
    main()
```

**Những điều cần đọc từ kết quả:**

- Với `small`, RMS activation thường **giảm mạnh theo độ sâu**, phù hợp dự báo hệ số moment bậc hai nhỏ hơn 1.
- Với `xavier` trên mạng ReLU vuông, mức co có thể nhỏ hơn `small` nhưng vẫn thấy xu hướng giảm qua nhiều tầng.
- Với `he`, RMS activation thường **ổn định hơn theo tầng** ở đầu huấn luyện; điều này không bảo đảm mọi layer có số liệu giống hệt hoặc loss thấp hơn ngay tức thì.
- Với `large`, tín hiệu thường **tăng theo tầng** và có thể làm gradient lớn hoặc huấn luyện mất ổn định. Bản thân softmax cross-entropy được cài đặt ổn định số không ngăn mọi loại bất ổn do trọng số quá lớn.
- `active_fraction` có thể dao động quanh 50% đối với pre-activation gần đối xứng. Nếu lệch nhiều, cần xem bias, dữ liệu, mức trôi trung bình và cấu trúc mạng.

**Quan trọng:** log ở đây phản ánh **một seed và một batch cố định**. Kết luận tổng quát hơn cần lặp nhiều seed, kiểm tra thêm các batch và đo cả tiến trình huấn luyện. Mã sử dụng nhãn ngẫu nhiên để kiểm tra **dòng gradient**, không dùng nó để đánh giá độ chính xác phân loại.

### 8.2. Vì sao giữ chung nhiều yếu tố?

Để so sánh tác động của phương sai trọng số, cần giữ cố định:

1. **Kiến trúc:** số tầng, độ rộng, ReLU, lớp ra.
2. **Dữ liệu:** batch, phân phối đầu vào, nhãn và cách chuẩn hóa.
3. **Loss:** cùng cross-entropy và reduction.
4. **Khởi tạo các phần không được thử:** trong mã, output head dùng cùng seed và cùng trình tự xây dựng; chỉ các trọng số tầng ẩn được khởi tạo lại theo scheme.
5. **Điều kiện đo:** cùng CPU, dtype mặc định, môi trường PyTorch và thời điểm **trước optimizer.step()**.

Các điều kiện `small`, `xavier`, `he`, `large` là lựa chọn để phân tích xu hướng, không có nghĩa bốn lựa chọn ấy phù hợp cho mọi mạng thực tế.

### 8.3. Vì sao theo dõi gradient theo pre-activation?

Nếu đo trực tiếp \(\|\nabla_{W_\ell}\mathcal L\|\), giá trị này phụ thuộc cả gradient tới tầng \(\ell\) **và** activation đi vào tầng; khi activation co mạnh, gradient trọng số có thể co dù gradient ngược qua các tầng có quy luật khác.

Đo `z.grad`, tức \(\partial\mathcal L/\partial z_\ell\), giúp quan sát trực tiếp hơn phần tín hiệu đạo hàm đi ngược trước ReLU ở mỗi tầng. Dẫu vậy, việc so độ lớn giữa các tầng có độ rộng khác nhau cần chú ý cách chuẩn hóa và shape tensor.

## 9. Mở rộng thí nghiệm: activation và learning dynamics

Chỉ đo ngay lúc khởi tạo chưa đủ để biết mô hình nào học tốt sau 10 hoặc 100 epoch. Một thí nghiệm đầy đủ có thể thực hiện hai giai đoạn.

### Giai đoạn A — Chẩn đoán tại khởi tạo

Đo:

- RMS và trung bình của pre-activation từng tầng.
- RMS activation từng tầng; phần trăm ReLU hoạt động.
- RMS gradient theo pre-activation và trọng số.
- Tỷ lệ gradient có `NaN` hoặc `Inf`.
- Nếu dùng tanh, tỷ lệ giá trị \(|z|\) lớn như \(>3\), nơi tanh thường bão hòa mạnh.

Có thể tổng hợp dữ liệu trên nhiều seed và biểu diễn activation/gradient theo chỉ số tầng.

### Giai đoạn B — Huấn luyện có kiểm soát

Thay dữ liệu tổng hợp bằng một bộ dữ liệu có **nhãn thực**, quy định trước train/validation/test và giữ cố định cách chia. Sau đó:

1. Chạy nhiều seed cho từng cách khởi tạo.
2. Dùng cùng optimizer, learning rate, batch size, scheduler và điều kiện dừng ban đầu.
3. Ghi train loss, validation loss, metric phù hợp (accuracy/F1/MAE...) theo epoch.
4. Theo dõi gradient theo tầng ở một số bước đầu, giữa và cuối huấn luyện.
5. Ghi tốc độ hội tụ, tỷ lệ run gặp NaN/Inf và độ phân tán kết quả.
6. Chọn mô hình dựa trên validation; test dành cho đánh giá cuối cùng.

| Dấu hiệu thực nghiệm | Cách diễn giải thận trọng |
|---|---|
| Activation giảm qua nhiều tầng ngay sau init | Trọng số và phi tuyến đang làm tín hiệu co theo chiều sâu trong điều kiện đo |
| Activation tăng rất nhanh qua tầng | Cần xem nguy cơ bùng nổ, bão hòa hoặc ảnh hưởng tới loss/gradient |
| Gradient tầng đầu rất nhỏ | Tầng đầu có thể học chậm; cần xem toàn bộ đồ thị và optimizer |
| Loss ban đầu cao ở một cấu hình | Chưa đủ chứng minh cấu hình đó huấn luyện cuối cùng kém hơn |
| Một cấu hình ổn định nhiều seed | Có bằng chứng tốt hơn về độ tin cậy so với một lần chạy may mắn |
| He tốt hơn Xavier trên ReLU | Phù hợp dự báo lý thuyết nhưng phải kiểm tra theo dữ liệu và kiến trúc cụ thể |

Không đánh đồng việc kiểm soát **độ lớn activation/gradient** với việc đảm bảo chất lượng mô hình. Một mô hình có tín hiệu ổn định vẫn có thể underfit, overfit hoặc gặp vấn đề do dữ liệu và loss.

## 10. Những trường hợp đặc biệt trong mạng hiện đại

### 10.1. Residual connection

Với:

\[
y=x+F(x),
\]

backward cho:

\[
\nabla_x\mathcal L
=\nabla_y\mathcal L
+J_F(x)^\top\nabla_y\mathcal L.
\]

Nhánh skip cung cấp thêm đường truyền gradient trực tiếp; vì vậy phân tích nhân các hệ số của **một chuỗi thuần túy** không mô tả đầy đủ mạng residual. Tuy nhiên, nếu nhánh \(F\) có độ lớn quá lớn so với \(x\), activation vẫn có thể tăng. Các kiến trúc residual có thể dùng **scaling**, normalization hoặc cách khởi tạo nhánh cuối nhỏ để kiểm soát phần cộng, nhưng cần chọn theo thiết kế cụ thể.

### 10.2. BatchNorm và LayerNorm

- **BatchNorm** chuẩn hóa tín hiệu dựa trên thống kê batch trong lúc huấn luyện và cơ chế thống kê lưu cho suy luận.
- **LayerNorm** chuẩn hóa theo một tập chiều đặc trưng của từng mẫu/tensor theo kiến trúc.

Chúng giúp kiểm soát phân phối activation trong một số bối cảnh, nhưng **không loại bỏ nhu cầu khởi tạo hợp lý**. Tham số scale/bias của normalization, vị trí đặt normalization và residual path có thể thay đổi gradient. Đặc biệt, không nên dùng công thức He cho mọi thành phần trong Transformer rồi giả định đã tối ưu.

### 10.3. Attention và Transformer

Transformer kết hợp phép chiếu tuyến tính, dot product có scale, softmax, residual và normalization; dòng tín hiệu không giống một chuỗi ReLU thuần. Khởi tạo Q/K/V, output projection, embedding và MLP có thể cần những quy tắc riêng tùy kiến trúc và số tầng. Một tín hiệu có RMS ổn định chưa chắc gradient attention ổn định nếu logits softmax bão hòa.

### 10.4. CNN và GNN

- **CNN:** `fan_in` của tích chập tính đến số kênh đầu vào và diện tích kernel; kernel được **chia sẻ trên nhiều vị trí**, làm việc giả định các tín hiệu độc lập trở nên không chính xác hoàn toàn.
- **GNN:** phép tổng hợp láng giềng theo **sum**, **mean** hay chuẩn hóa bậc nút tạo ra các thang đo khác nhau. Dùng cùng một công thức khởi tạo cho mọi phép tổng hợp có thể cho activation khác hẳn giữa những nút bậc thấp và bậc cao.

### 10.5. Các hàm kích hoạt khác

GELU, SiLU/Swish và các biến thể không có đúng một hệ số chặn \(1/2\) như ReLU cho mọi phân phối đầu vào. He là một **baseline thực dụng** trong một số mạng dùng chúng, nhưng việc tối ưu gain có thể cần tính đến \(\mathbb E[\phi(Z)^2]\), \(\mathbb E[\phi'(Z)^2]\) và cấu trúc normalization/residual.

### 10.6. Âm thanh, văn bản và chuỗi thời gian

Ở dữ liệu âm thanh, biên độ đầu vào có thể rất khác khi thay chuẩn hóa hoặc tốc độ lấy mẫu; ở văn bản, embedding và độ dài chuỗi ảnh hưởng đến phân phối đầu vào; ở chuỗi thời gian, những phép biến đổi trên cửa sổ có thể mang giá trị rất lớn hoặc gần hằng số. **Khởi tạo không thay thế chuẩn hóa dữ liệu đúng cách**. Muốn so sánh kiến trúc công bằng, phải cố định preprocessing và theo dõi thống kê của chính dữ liệu đi vào mạng.

## 11. Lỗi thường gặp và cách chẩn đoán

**“He giữ nguyên phương sai của ReLU sau mọi tầng.”** Diễn giải thiếu chính xác. Công thức He cổ điển thường giữ **moment bậc hai** gần ổn định dưới các giả định đối xứng/độc lập. ReLU có trung bình dương, nên variance và second moment không bằng nhau.

**“Trọng số càng nhỏ càng an toàn.”** Quá nhỏ khiến tín hiệu và gradient co dần trong mạng sâu; mô hình có thể học rất chậm.

**“Trọng số càng lớn càng dễ phá tính đối xứng.”** Khởi tạo lớn có thể làm activation/gradient bùng nổ hoặc đưa tanh/sigmoid vào vùng bão hòa, gây bất lợi. Phá đối xứng cần trọng số khác nhau giữa neuron, không cần tăng vô hạn độ lớn.

**“Xavier và He chỉ khác tên gọi.”** Sai. Chúng dùng mục tiêu bảo toàn tín hiệu khác nhau; với tầng vuông ReLU, phương sai He thường gấp đôi Xavier.

**“Nếu dùng fan-in, gradient tự động ổn định ở mọi tầng.”** Không nhất thiết. Tầng thay đổi độ rộng, nhánh residual, normalization, dữ liệu tương quan và loss đều ảnh hưởng đến gradient.

**“Tính độ lệch chuẩn rồi gọi đó là RMS.”** Sai nếu trung bình không bằng 0. Phải tính đúng thống kê mình cần để so sánh với lý thuyết.

**“Khởi tạo tốt thì không cần theo dõi gradient.”** Không. Trong quá trình huấn luyện, trọng số và phân phối activation thay đổi; gradient có thể trở nên rất nhỏ/lớn sau các bước tối ưu.

**“Chỉ cần đo `W.grad` để chẩn đoán vanishing gradient.”** Gradient trọng số còn phụ thuộc activation đầu vào; nên xem thêm gradient theo pre-activation và các chỉ số ổn định số.

**“Cùng khởi tạo thì mọi seed sẽ cho cùng kết quả.”** Không. Seed chỉ kiểm soát một phần ngẫu nhiên; dữ liệu, tính bất định của kernel và quy trình huấn luyện cũng quan trọng.

## 12. Bài tập thực hành

### Bài 1. Tính hệ số moment bậc hai

Giả sử mạng ReLU có các tầng vuông, độ rộng \(n=200\), trọng số có phương sai \(\sigma_w^2=0.002\), bias bằng 0. Dùng công thức gần đúng:

\[
r=\frac12n\sigma_w^2
\]

để tính \(r\) và \(q_4/q_0\) sau bốn tầng. Suy ra khuynh hướng độ lớn activation.

### Bài 2. So sánh Xavier và He

Với tầng tuyến tính có \(n_{\mathrm{in}}=128\), \(n_{\mathrm{out}}=128\), tính phương sai và độ lệch chuẩn của khởi tạo Xavier normal và He normal fan-in. Nếu dùng ReLU, dự đoán hệ số biến thiên moment bậc hai cho mỗi cách.

### Bài 3. Tầng thay đổi độ rộng

Một tầng ReLU có \(n_{\mathrm{in}}=64\), \(n_{\mathrm{out}}=256\). Tính phương sai He theo `fan_in` và theo `fan_out`. Tại sao chúng không bằng nhau? Công thức gần đúng nào ứng với forward và backward?

### Bài 4. Quan sát tanh

Thay ReLU trong mã PyTorch ở mục 8 bằng tanh và so sánh ba khởi tạo `small`, `xavier`, `large`. Ghi `rms(a)`, `rms(z.grad)` và tỷ lệ \(|z|>3\). Dự đoán điều gì xảy ra với đạo hàm tanh khi có nhiều tầng bão hòa.

**Lưu ý:** khi thay activation, phải điều chỉnh code theo tên phương pháp hoặc cách khởi tạo đang kiểm tra, không gọi mọi cấu hình trong code là “He phù hợp” cho tanh.

### Bài 5. Đánh giá kết quả thực nghiệm

Hai mạng cùng kiến trúc có activation RMS ổn định sau khởi tạo. Sau huấn luyện, một mạng đạt F1 validation cao hơn mạng kia trong một seed. Có thể kết luận khởi tạo của mạng đó tốt hơn không? Nêu ít nhất bốn điều kiện hoặc phép đo cần bổ sung.

### Gợi ý tự đối chiếu

1. \(r=\tfrac12\cdot200\cdot0.002=0.2\); sau 4 tầng \(q_4/q_0\approx0.2^4=0.0016\). Moment bậc hai co mạnh dưới giả định lý thuyết.
2. Xavier: \(\sigma_w^2=2/(128+128)=1/128\), \(\sigma_w\approx0.0884\). He: \(\sigma_w^2=2/128=1/64\), \(\sigma_w=0.125\). Với ReLU, hệ số moment bậc hai lần lượt gần \(0.5\) và \(1\).
3. He fan-in: \(2/64=0.03125\); He fan-out: \(2/256=0.0078125\). Một cách nhắm ổn định forward, một cách nhắm ổn định backward, trong điều kiện giả định tương ứng.
4. Khi \(|z|\) lớn, \(\tanh(z)\) gần \(\pm1\) nên \(\tanh'(z)=1-\tanh^2(z)\) nhỏ; gradient có thể suy giảm theo chiều sâu. Kết quả cụ thể phải đo.
5. Chưa đủ. Cần nhiều seed, cùng split dữ liệu và preprocessing, cùng optimizer/lr/batch/epoch, độ phân tán F1, diễn biến loss, gradient theo tầng và kiểm soát lựa chọn siêu tham số trên validation.

## 13. Ghi nhớ

- Độ lớn và phương sai trọng số ảnh hưởng đến **moment bậc hai của activation** và **dòng gradient** theo chiều sâu.
- Với tầng tuyến tính và giả định đơn giản, \(q_z\approx n_{\mathrm{in}}\sigma_w^2q_a\).
- Với ReLU và đầu vào đối xứng quanh 0, \(q_{\mathrm{ReLU}}\approx q_z/2\), dẫn đến He fan-in có phương sai khoảng \(2/n_{\mathrm{in}}\).
- Xavier cân bằng forward/backward cho một số trường hợp gần tuyến tính; **không đồng nhất** với He cho ReLU.
- Khi độ rộng tầng thay đổi, mục tiêu ổn định forward và backward có thể mâu thuẫn.
- Tanh/sigmoid dễ có gradient nhỏ trong vùng bão hòa; ReLU có nguy cơ neuron ít hoạt động phía âm.
- **Đo** RMS activation, gradient, tỷ lệ neuron hoạt động và kết quả nhiều seed là cách kiểm tra giả định khởi tạo.

Khi xây dựng một mạng mới, hãy hỏi: **đầu vào và trọng số có độ lớn bao nhiêu, activation biến đổi moment bậc hai và đạo hàm ra sao, `fan_in`/`fan_out` của từng tầng là gì, và số đo thực tế có cho thấy tín hiệu suy yếu hoặc bùng nổ không?** Những câu hỏi này giúp đưa quyết định khởi tạo dựa trên toán học và bằng chứng thực nghiệm, thay vì chỉ chọn một hàm khởi tạo theo thói quen.

