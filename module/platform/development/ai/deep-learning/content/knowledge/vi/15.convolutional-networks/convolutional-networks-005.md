# Convolution 1D, 2D, 3D và lựa chọn theo cấu trúc dữ liệu

Trong **AI_DEEP_LEARNING**, chúng ta thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua thực nghiệm. **Convolution** (phép tích chập) là một phép toán nền tảng của mạng nơ-ron tích chập (*Convolutional Neural Network — CNN*). Nó khai thác cấu trúc lân cận của dữ liệu bằng cách áp dụng cùng một bộ lọc trên nhiều vị trí.

Tên **Conv1D, Conv2D và Conv3D** cho biết bộ lọc trượt trên bao nhiêu trục không gian hoặc trục có cấu trúc. Chúng không đơn giản tương ứng với “dữ liệu có 1, 2 hay 3 cột”. Conv1D thường phù hợp với chuỗi một chiều như waveform âm thanh hoặc chuỗi thời gian; Conv2D thường dùng cho ảnh và bản đồ thời gian–tần số; Conv3D thường dùng cho video hoặc dữ liệu thể tích. Tuy nhiên, lựa chọn đúng còn phụ thuộc vào **ý nghĩa của từng trục, quan hệ lân cận, độ phân giải, ngân sách tính toán và mục tiêu dự đoán**.

**Nguyên tắc:** Chọn số chiều convolution theo những trục mà mô hình cần học quan hệ cục bộ. Hãy xác định rõ trục batch, channel, thời gian và không gian trước khi thiết kế tensor hoặc viết lớp convolution.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích cách Conv1D, Conv2D và Conv3D trượt kernel trên dữ liệu.
2. Đọc và tạo đúng shape tensor theo quy ước PyTorch.
3. Tính kích thước đầu ra từ kernel, stride, padding và dilation.
4. Hiểu receptive field, số tham số và chi phí tính toán của convolution.
5. Chọn Conv1D, Conv2D, Conv3D hoặc cách kết hợp nhiều phép tích chập theo cấu trúc dữ liệu.
6. Nhận biết khi nào nên dùng causal convolution, depthwise convolution hoặc kernel bất đẳng hướng.
7. Viết ví dụ PyTorch có kiểm tra shape cho chuỗi, ảnh, video và dữ liệu thể tích.

## 1. Convolution học mẫu cục bộ như thế nào?

Trong CNN, kernel là một tập trọng số nhỏ được dùng lặp lại tại nhiều vị trí. Mỗi vị trí đầu ra kết hợp một vùng lân cận của đầu vào. Các trọng số được **chia sẻ** giữa những vị trí đó, nhờ vậy mô hình không cần học một bộ trọng số hoàn toàn mới cho từng vị trí.

Trong deep learning, phép toán thường được gọi là convolution nhưng cách triển khai phổ biến thực chất là **cross-correlation**: kernel không bị lật trước khi nhân với đầu vào. Cách gọi convolution vẫn được giữ theo quy ước ngành.

### 1.1. Minh họa một chiều

Giả sử chuỗi đầu vào:

\[
x=[2,\ 1,\ 3,\ 0,\ 4]
\]

và kernel:

\[
w=[1,\ 0,\ -1].
\]

Với stride bằng 1, padding bằng 0 và một channel, đầu ra cross-correlation là:

\[
\begin{aligned}
y_0&=2(1)+1(0)+3(-1)=-1,\\
y_1&=1(1)+3(0)+0(-1)=1,\\
y_2&=3(1)+0(0)+4(-1)=-1.
\end{aligned}
\]

Kernel trượt qua chuỗi, mỗi lần lấy một vùng dài 3 và tính tổng có trọng số. Trong mạng nhiều channel, mỗi filter kết hợp thông tin từ **tất cả input channels** để tạo một output channel.

### 1.2. Weight sharing và locality

- **Locality:** đầu ra tại một vị trí chỉ phụ thuộc một vùng lân cận đầu vào.
- **Weight sharing:** cùng một filter được dùng ở nhiều vị trí.
- **Translation equivariance:** khi dịch đầu vào, đầu ra convolution thường dịch tương ứng (bỏ qua ảnh hưởng biên và các thao tác tiếp theo).
- **Hierarchical features:** nhiều lớp convolution có thể kết hợp cạnh, texture hoặc mẫu cục bộ thành biểu diễn phức tạp hơn.

Convolution không tự bảo đảm bất biến với mọi biến đổi. Pooling, augmentation, normalization, cấu trúc dữ liệu và cách huấn luyện ảnh hưởng đến khả năng tổng quát hóa.

## 2. Quy ước tensor trong PyTorch

Các lớp `nn.Conv1d`, `nn.Conv2d` và `nn.Conv3d` mặc định dùng channel-first:

| Lớp | Shape đầu vào | Các trục convolution |
|---|---|---|
| `nn.Conv1d` | `(B, C_in, L)` | Chiều dài `L` |
| `nn.Conv2d` | `(B, C_in, H, W)` | Chiều cao `H`, chiều rộng `W` |
| `nn.Conv3d` | `(B, C_in, D, H, W)` | Chiều sâu `D`, chiều cao `H`, chiều rộng `W` |

Trong đó:

- `B`: batch size.
- `C_in`: số input channels.
- `L`: độ dài chuỗi.
- `H`, `W`: chiều cao và chiều rộng.
- `D`: chiều sâu thể tích; với video, trục đầu tiên của tensor 3D thường được dùng cho **thời gian `T`**.

Với video, tensor thường được biểu diễn `(B, C, T, H, W)` và đưa trực tiếp vào `Conv3d`; về mặt API, PyTorch gọi trục thứ ba sau channel là `D`, nhưng người thiết kế có thể diễn giải nó là thời gian. Cần ghi rõ ý nghĩa trục để tránh nhầm `T` với độ sâu không gian.

Một lỗi phổ biến là dữ liệu ảnh được lưu theo channel-last `(B, H, W, C)` nhưng đưa thẳng vào `Conv2d`. Khi đó model có thể coi chiều cao là số channel hoặc báo lỗi số channel. Có thể dùng `permute` để chuyển layout:

\[
(B,H,W,C)\longrightarrow(B,C,H,W).
\]

## 3. Conv1D — tích chập trên một trục

Conv1D trượt kernel dọc theo một chiều. Một filter có chiều dài \(K\), nhận tất cả input channels và tạo một output channel.

Với đầu vào \(x\in\mathbb{R}^{B\times C_{\mathrm{in}}\times L}\), trọng số \(W\), bias \(b\), stride \(s\), padding \(p\), dilation \(d\), đầu ra có dạng:

\[
y_{b,o,n}=b_o+
\sum_{c=0}^{C_{\mathrm{in}}-1}
\sum_{j=0}^{K-1}
W_{o,c,j}\,
x_{b,c,ns-p+jd}.
\]

Chỉ số ngoài phạm vi đầu vào được xem là giá trị padding (thường bằng 0 với zero padding).

### 3.1. Dữ liệu phù hợp với Conv1D

| Dữ liệu | Shape gợi ý | Cấu trúc mà Conv1D khai thác |
|---|---|---|
| Waveform âm thanh | `(B, channels, samples)` | Mẫu tín hiệu gần nhau theo thời gian |
| Chuỗi cảm biến đa biến | `(B, features, time)` | Mẫu cục bộ theo thời gian giữa nhiều cảm biến |
| Token embedding | `(B, embedding_dim, tokens)` | Mẫu n-gram hoặc quan hệ cục bộ theo thứ tự token |
| Chuỗi sinh học | `(B, channels, positions)` | Motif cục bộ trên chuỗi |
| Dữ liệu sự kiện đã mã hóa | `(B, channels, steps)` | Mẫu thay đổi qua các bước |

Đối với văn bản, embedding thường được tạo ở shape `(B, L, E)`; `Conv1d` mong đợi `(B, E, L)`, nên thường cần `transpose(1, 2)`. Conv1D học mẫu cục bộ theo thứ tự token, nhưng không tự mô hình hóa quan hệ xa tốt như attention hoặc các cấu trúc recurrent nếu receptive field không đủ lớn.

### 3.2. Ví dụ Conv1D với chuỗi cảm biến

```python
import torch
from torch import nn

# 8 chuỗi, mỗi chuỗi có 16 kênh cảm biến, dài 100 bước.
x = torch.randn(8, 16, 100)

conv = nn.Conv1d(
    in_channels=16,
    out_channels=32,
    kernel_size=5,
    stride=2,
    padding=2,
)
y = conv(x)

print(x.shape)  # torch.Size([8, 16, 100])
print(y.shape)  # torch.Size([8, 32, 50])
```

Output có 32 channels và 50 vị trí thời gian. Stride 2 làm giảm độ phân giải thời gian xấp xỉ một nửa. Nếu nhiệm vụ cần dự báo tại mọi timestamp, cần kiểm tra cách căn chỉnh đầu ra với nhãn.

### 3.3. Causal convolution cho dự báo tương lai

Trong dự báo chuỗi thời gian hoặc mô hình autoregressive, dự đoán tại thời điểm \(t\) không được sử dụng giá trị tương lai \(t+1,t+2,\ldots\). **Causal convolution** chỉ nhìn hiện tại và quá khứ.

Với kernel size \(K\) và dilation \(d\), số bước padding bên trái cần thiết cho stride 1 là:

\[
p_{\mathrm{left}}=d(K-1).
\]

Ví dụ kernel size 3, dilation 2 có receptive field gồm các vị trí \(t,t-2,t-4\); cần padding trái 4 để đầu ra giữ cùng chiều dài với đầu vào khi stride bằng 1.

```python
import torch
from torch import nn
from torch.nn import functional as F

class CausalConv1d(nn.Module):
    def __init__(self, in_channels, out_channels, kernel_size, dilation=1):
        super().__init__()
        self.left_padding = dilation * (kernel_size - 1)
        self.conv = nn.Conv1d(
            in_channels,
            out_channels,
            kernel_size=kernel_size,
            padding=0,
            dilation=dilation,
        )

    def forward(self, x):
        # Chỉ pad bên trái: không đưa giá trị tương lai vào receptive field.
        x = F.pad(x, (self.left_padding, 0))
        return self.conv(x)

x = torch.randn(4, 8, 50)
layer = CausalConv1d(8, 16, kernel_size=3, dilation=2)
y = layer(x)
assert y.shape == (4, 16, 50)
```

Padding trái chỉ bảo đảm causal ở lớp convolution này. Toàn bộ pipeline cũng phải tránh leakage từ chuẩn hóa toàn chuỗi, pooling không phù hợp hoặc feature được tính từ tương lai.

### 3.4. Dilation mở rộng receptive field

Dilated convolution chèn khoảng cách giữa các phần tử kernel. Với kernel size \(K\), dilation \(d\), receptive field của một lớp là:

\[
R=1+(K-1)d.
\]

Ví dụ \(K=3\), \(d=1\) nhìn 3 vị trí; \(d=4\) nhìn phạm vi 9 vị trí (các vị trí được lấy cách nhau 4 bước). Dilation hữu ích khi muốn nhìn xa hơn mà không tăng số trọng số kernel, nhưng lịch dilation không hợp lý có thể bỏ qua các vị trí hoặc tạo gridding artifacts.

## 4. Conv2D — tích chập trên hai trục

Conv2D trượt kernel theo hai trục, thường là chiều cao và chiều rộng. Với ảnh RGB, input có ba channels; một filter có shape `(C_in, K_h, K_w)` và tạo một output feature map.

\[
\begin{aligned}
y_{b,o,i,j}=b_o+
\sum_{c=0}^{C_{\mathrm{in}}-1}
\sum_{u=0}^{K_h-1}
\sum_{v=0}^{K_w-1}
W_{o,c,u,v}\,
x_{b,c,is_h-p_h+ud_h,\ js_w-p_w+vd_w}.
\end{aligned}
\]

Conv2D thường được dùng cho:

- Ảnh tự nhiên, ảnh y tế, ảnh vệ tinh và ảnh công nghiệp.
- Bản đồ đặc trưng không gian (feature maps) trong các tầng CNN.
- Spectrogram hoặc log-mel spectrogram của âm thanh, nơi hai trục có thể là tần số và thời gian.
- Bản đồ occupancy hoặc heatmap hai chiều.

### 4.1. Ví dụ Conv2D cho ảnh

```python
import torch
from torch import nn

# 4 ảnh RGB, độ phân giải 224 x 224.
x = torch.randn(4, 3, 224, 224)

conv1 = nn.Conv2d(3, 64, kernel_size=7, stride=2, padding=3)
conv2 = nn.Conv2d(64, 128, kernel_size=3, stride=2, padding=1)

h = conv1(x)
y = conv2(h)

print(h.shape)  # torch.Size([4, 64, 112, 112])
print(y.shape)  # torch.Size([4, 128, 56, 56])
```

Lớp đầu tiên vừa tăng channels từ 3 lên 64 vừa giảm độ phân giải còn 112×112. Lớp tiếp theo tăng lên 128 channels và giảm còn 56×56. Đây là cách CNN dần chuyển từ đặc trưng cục bộ độ phân giải cao sang biểu diễn giàu channels ở độ phân giải thấp hơn.

### 4.2. Kernel vuông hay kernel bất đẳng hướng?

Kernel \(3\times3\) là lựa chọn phổ biến cho ảnh, nhưng không bắt buộc. Kernel \(1\times k\), \(k\times1\) hoặc \(5\times3\) có thể phù hợp khi cấu trúc dữ liệu khác nhau theo hai trục. Ví dụ spectrogram có thể có độ phân giải thời gian và tần số khác nhau; kernel kéo dài theo thời gian có thể học motif âm thanh có độ dài nhất định.

Không nên coi hai trục của spectrogram giống hệt hai trục ảnh tự nhiên: dịch chuyển theo tần số có thể mang ý nghĩa khác dịch chuyển theo thời gian. Cần kiểm tra tính bất biến mà convolution giả định có hợp lý với tác vụ hay không.

### 4.3. Stride và pooling

Stride lớn làm giảm kích thước feature map và chi phí các tầng sau, nhưng cũng loại bỏ thông tin vị trí. Pooling (max/average) cũng giảm độ phân giải, nhưng cách tổng hợp khác convolution stride lớn.

Với phát hiện vật thể nhỏ, segmentation hoặc landmark localization, giảm resolution quá sớm có thể làm mất chi tiết. Với phân loại ảnh, downsampling dần có thể giúp tăng receptive field và giảm chi phí.

## 5. Conv3D — tích chập trên ba trục

Conv3D trượt kernel trên ba trục. Đầu vào PyTorch có shape:

\[
x\in\mathbb{R}^{B\times C_{\mathrm{in}}\times D\times H\times W}.
\]

Với video, có thể diễn giải \(D=T\), tức:

\[
(B,C,T,H,W).
\]

Với dữ liệu thể tích, \(D\) là chiều sâu vật lý hoặc lát cắt. Một filter Conv3D học đồng thời mẫu cục bộ qua cả ba trục.

### 5.1. Dữ liệu phù hợp với Conv3D

| Dữ liệu | Tensor gợi ý | Mục tiêu |
|---|---|---|
| Video | `(B, C, T, H, W)` | Học chuyển động và đặc trưng không gian–thời gian |
| CT/MRI thể tích | `(B, C, D, H, W)` | Học cấu trúc 3D của mô/cơ quan |
| Ảnh siêu âm thể tích | `(B, C, D, H, W)` | Phân đoạn hoặc phát hiện cấu trúc không gian |
| Trường vật lý 3D | `(B, C, X, Y, Z)` | Dự đoán trạng thái trường trên lưới 3D |

### 5.2. Ví dụ Conv3D cho video

```python
import torch
from torch import nn

# 2 video, 1 kênh, 16 frame, mỗi frame 64 x 64.
x = torch.randn(2, 1, 16, 64, 64)

conv = nn.Conv3d(
    in_channels=1,
    out_channels=32,
    kernel_size=3,
    stride=(1, 2, 2),
    padding=1,
)
y = conv(x)

print(x.shape)  # torch.Size([2, 1, 16, 64, 64])
print(y.shape)  # torch.Size([2, 32, 16, 32, 32])
```

Stride `(1,2,2)` giữ nguyên số frame ở tầng này nhưng giảm một nửa chiều cao và chiều rộng. Đây là lựa chọn có chủ đích khi muốn giữ thông tin thời gian dày hơn trong các tầng đầu.

### 5.3. Vì sao Conv3D tốn tài nguyên?

Với kernel \(3\times3\), mỗi cặp input/output channel có 9 trọng số không kể bias. Với kernel \(3\times3\times3\), có 27 trọng số. Nếu số channel giữ nguyên, kernel 3D có số trọng số gấp 3 lần kernel 2D tương ứng.

Ví dụ:

\[
\begin{aligned}
\text{Conv2D weights}&=64\times128\times3\times3=73\,728,\\
\text{Conv3D weights}&=64\times128\times3\times3\times3=221\,184.
\end{aligned}
\]

Đó mới là chi phí tham số. Activation 3D còn lưu cả chiều thời gian/độ sâu, nên bộ nhớ và FLOPs có thể tăng mạnh. Video 32 frame kích thước 224×224 có lượng phần tử không gian–thời gian lớn hơn một ảnh 224×224 rất nhiều.

### 5.4. Kernel bất đẳng hướng cho video và volume

Không phải mọi trục 3D đều có cùng độ phân giải hoặc ý nghĩa vật lý. Ví dụ:

- Video có 16 frame nhưng mỗi frame 224×224; chuyển động theo thời gian có thể chậm hơn biến đổi không gian.
- MRI có spacing theo trục lát cắt lớn hơn spacing trong mặt phẳng; kernel 3×3×3 có thể không phù hợp ở lớp đầu.
- CT có thể cần kernel `(1,3,3)` để học đặc trưng trong lát cắt trước, rồi mới kết hợp thông tin giữa các lát.

Một lựa chọn khác là dùng kernel `(3,1,1)` cho tương tác thời gian hoặc chiều sâu, kết hợp với `(1,3,3)` cho không gian. Thiết kế này có thể giảm chi phí so với kernel 3D đầy đủ và cho phép tách học không gian/thời gian.

## 6. Công thức kích thước đầu ra

Với một trục đầu vào có kích thước \(L_{\mathrm{in}}\), kernel \(K\), stride \(S\), padding \(P\) mỗi bên và dilation \(d\), kích thước đầu ra của convolution thông thường là:

\[
\boxed{
L_{\mathrm{out}}=
\left\lfloor
\frac{L_{\mathrm{in}}+2P-d(K-1)-1}{S}+1
\right\rfloor.
}
\]

Đối với Conv2D/Conv3D, áp dụng công thức riêng cho từng trục với các giá trị kernel/stride/padding/dilation tương ứng.

### 6.1. Ví dụ Conv1D

Đầu vào dài 100, kernel 5, stride 2, padding 2, dilation 1:

\[
L_{\mathrm{out}}
=\left\lfloor\frac{100+4-(5-1)-1}{2}+1\right\rfloor
=50.
\]

### 6.2. Ví dụ Conv2D

Ảnh 224×224, kernel 7×7, stride 2×2, padding 3×3, dilation 1:

\[
H_{\mathrm{out}}=W_{\mathrm{out}}
=\left\lfloor\frac{224+6-6-1}{2}+1\right\rfloor
=112.
\]

Đầu ra không gian là 112×112.

### 6.3. Ví dụ Conv3D

Video có `(T,H,W)=(16,64,64)`, kernel `(3,3,3)`, stride `(1,2,2)`, padding `(1,1,1)`, dilation `(1,1,1)`:

\[
(T_{\mathrm{out}},H_{\mathrm{out}},W_{\mathrm{out}})
=(16,32,32).
\]

### 6.4. Padding và quy ước same/valid

- **Valid:** không padding; đầu ra thường nhỏ hơn đầu vào.
- **Same:** chọn padding để giữ kích thước gần bằng đầu vào khi stride bằng 1.
- **Zero padding:** phần tử ngoài biên được xem là 0.
- **Reflect/replicate padding:** mở rộng bằng cách phản chiếu hoặc lặp biên; có thể phù hợp một số bài toán tín hiệu/ảnh.
- **Causal padding:** chỉ thêm padding phía trước theo chiều thời gian để không nhìn tương lai.

Với stride lớn hơn 1, “same” có thể tạo kích thước đầu ra theo quy ước làm tròn và padding bất đối xứng. Nên tính shape rõ ràng thay vì giả định đầu ra luôn bằng đầu vào.

## 7. Receptive field — vùng đầu vào ảnh hưởng đến một đầu ra

**Receptive field** là vùng đầu vào có thể ảnh hưởng đến một vị trí đầu ra. Một convolution kernel 3 có receptive field 3 trên một trục. Khi xếp nhiều lớp, receptive field mở rộng.

Với các lớp convolution có kernel \(k_l\), stride \(s_l\), dilation \(d_l\), có thể tính đệ quy:

\[
\begin{aligned}
J_0&=1,\qquad R_0=1,\\
J_l&=J_{l-1}s_l,\\
R_l&=R_{l-1}+(k_l-1)d_lJ_{l-1}.
\end{aligned}
\]

Trong đó \(J_l\) là khoảng cách trên đầu vào giữa hai vị trí kề nhau ở layer \(l\), còn \(R_l\) là kích thước receptive field lý thuyết.

Ví dụ hai lớp Conv1D, mỗi lớp kernel 3, stride 1, dilation 1:

- Sau lớp 1: \(R_1=1+(3-1)=3\).
- Sau lớp 2: \(R_2=3+(3-1)=5\).

Một đầu ra cuối phụ thuộc tối đa 5 vị trí liên tiếp của đầu vào. Nếu stride hoặc dilation tăng, receptive field có thể mở rộng nhanh hơn.

**Receptive field lý thuyết không đồng nghĩa mọi vị trí đầu vào đóng góp mạnh như nhau.** Receptive field hiệu dụng thường tập trung vào một vùng nhỏ hơn và phụ thuộc trọng số đã học.

## 8. Số tham số và chi phí tính toán

Với convolution thông thường có `groups=1`, số tham số (gọi \(q\) là số trục convolution):

\[
\boxed{
N_{\mathrm{params}}=C_{\mathrm{out}}
\left(C_{\mathrm{in}}\prod_{a=1}^{q}K_a+1\right)
}
\]

nếu dùng bias; nếu `bias=False`, bỏ số 1. Với `groups=G` (G phải chia hết cả \(C_{\mathrm{in}}\) và \(C_{\mathrm{out}}\)), số input channels mỗi group là \(C_{\mathrm{in}}/G\), nên:

\[
N_{\mathrm{params}}=C_{\mathrm{out}}
\left(\frac{C_{\mathrm{in}}}{G}\prod_{a=1}^{q}K_a+\mathbb{1}_{\mathrm{bias}}\right).
\]

Số phép nhân gần đúng cho một lớp convolution:

\[
\mathrm{MACs}\approx
B\left(\prod_{a=1}^{q}L_{\mathrm{out},a}\right)
C_{\mathrm{out}}
\frac{C_{\mathrm{in}}}{G}
\left(\prod_{a=1}^{q}K_a\right).
\]

Một MAC là một phép nhân–cộng. Nếu quy ước một MAC tương đương hai FLOPs, có thể nhân gần đúng với 2; một số công cụ báo FLOPs theo quy ước khác, vì vậy cần ghi rõ.

### 8.1. Vì sao kernel 3D đắt hơn?

Nếu giữ nguyên channels và kernel size theo mỗi trục:

- Conv1D kernel 3 có 3 trọng số trên mỗi cặp channel.
- Conv2D kernel 3×3 có 9 trọng số.
- Conv3D kernel 3×3×3 có 27 trọng số.

Đồng thời, feature map 3D có thêm một trục kích thước. Vì vậy chi phí tăng không chỉ từ số tham số mà còn từ số vị trí đầu ra.

## 9. Depthwise và separable convolution

Convolution thông thường kết hợp không gian và channels trong cùng một phép toán. **Depthwise separable convolution** tách thành:

1. **Depthwise convolution:** mỗi input channel có filter riêng, không trộn channel.
2. **Pointwise convolution (1×1 hoặc 1×1×1):** trộn thông tin giữa channels.

Với Conv2D, depthwise convolution dùng `groups=C_in`; pointwise convolution sau đó tạo số output channels mong muốn.

```python
import torch
from torch import nn

class DepthwiseSeparableConv2d(nn.Module):
    def __init__(self, in_channels, out_channels, kernel_size=3, padding=1):
        super().__init__()
        self.depthwise = nn.Conv2d(
            in_channels,
            in_channels,
            kernel_size=kernel_size,
            padding=padding,
            groups=in_channels,
            bias=False,
        )
        self.pointwise = nn.Conv2d(
            in_channels, out_channels, kernel_size=1
        )

    def forward(self, x):
        return self.pointwise(self.depthwise(x))

x = torch.randn(4, 32, 64, 64)
layer = DepthwiseSeparableConv2d(32, 64)
y = layer(x)
assert y.shape == (4, 64, 64, 64)
```

Depthwise separable convolution thường giảm tham số và phép tính so với convolution đầy đủ, đặc biệt trong kiến trúc nhẹ cho thiết bị biên. Tuy nhiên, nó cũng thay đổi cách tương tác không gian–channel; ít FLOPs hơn không bảo đảm accuracy, latency hoặc throughput tốt hơn trên mọi phần cứng.

## 10. Lựa chọn Conv1D, Conv2D hay Conv3D

### 10.1. Bảng lựa chọn theo cấu trúc dữ liệu

| Câu hỏi | Lựa chọn thường gặp | Lý do |
|---|---|---|
| Dữ liệu có một trục thứ tự và motif cục bộ theo trục đó? | **Conv1D** | Kernel trượt trên thời gian, vị trí hoặc token |
| Dữ liệu có hai trục lân cận như ảnh hoặc spectrogram? | **Conv2D** | Học tương tác cục bộ trên hai trục |
| Quan hệ giữa ba trục cùng quan trọng và cần học trong một receptive field chung? | **Conv3D** | Kernel kết hợp cả ba trục |
| Video độ phân giải cao, giới hạn GPU? | 2D CNN theo frame + temporal Conv1D/attention, hoặc 3D CNN nhẹ | Tách xử lý không gian và thời gian có thể tiết kiệm bộ nhớ |
| Volume có spacing không đồng nhất? | Conv3D với kernel/stride bất đẳng hướng | Tôn trọng độ phân giải vật lý theo từng trục |
| Chuỗi cần dự báo causal? | Causal Conv1D hoặc TCN | Tránh dùng thông tin tương lai |

### 10.2. Âm thanh: waveform 1D hay spectrogram 2D?

**Waveform** là chuỗi biên độ theo thời gian, nên Conv1D là lựa chọn tự nhiên. Mô hình có thể học filter gần với các bộ lọc tín hiệu, nhưng waveform thường có sampling rate cao; receptive field cần đủ dài để bao quát ngữ cảnh âm thanh có ý nghĩa.

**Spectrogram/log-mel spectrogram** có hai trục thời gian và tần số, nên Conv2D có thể học motif cục bộ theo cả hai trục. Cần lưu ý tần số và thời gian không có cùng ngữ nghĩa; một phép dịch theo tần số không nhất thiết tương đương dịch theo thời gian.

### 10.3. Video: Conv3D hay CNN từng frame?

Conv3D học đặc trưng không gian–thời gian trực tiếp, hữu ích khi chuyển động cục bộ là tín hiệu quan trọng. Đổi lại, nó cần nhiều bộ nhớ và compute hơn.

Một kiến trúc thay thế:

1. Dùng Conv2D trích đặc trưng cho từng frame.
2. Gom feature vector/map theo thời gian.
3. Dùng Conv1D, temporal pooling, recurrent layer hoặc Transformer để học quan hệ giữa frame.

Cách tách này có thể tái sử dụng backbone ảnh pretrained và giảm chi phí, nhưng nếu pooling theo frame quá sớm thì có thể mất tương tác không gian–thời gian chi tiết.

### 10.4. CT/MRI: 2D hay 3D?

2D CNN xử lý từng lát cắt độc lập hoặc một số lát lân cận; dễ huấn luyện và ít tốn bộ nhớ, nhưng có thể bỏ qua cấu trúc liên tục giữa các lát. 3D CNN khai thác cấu trúc thể tích và tương quan giữa lát cắt, nhưng yêu cầu GPU memory lớn hơn và nhạy với spacing/anisotropy.

Một giải pháp trung gian là **2.5D**: ghép một số lát liền kề làm channels của ảnh 2D, hoặc dùng 3D kernel bất đẳng hướng. Lựa chọn phụ thuộc mục tiêu phân đoạn, độ dày lát cắt, kích thước volume và số ca độc lập.

### 10.5. Văn bản: Conv1D có thay Transformer được không?

Conv1D trên embedding có thể phát hiện motif n-gram, cụm từ ngắn hoặc pattern cục bộ. Với kernel nhỏ và nhiều tầng/dilation, receptive field mở rộng. Tuy nhiên, convolution không tự tạo cơ chế attention linh hoạt giữa mọi cặp token; quan hệ phụ thuộc xa hoặc thứ tự phức tạp có thể cần kiến trúc khác hoặc kết hợp.

## 11. Ví dụ tổng hợp PyTorch: kiểm tra shape cả ba loại

Đoạn mã dưới đây cho thấy quy ước input/output của ba lớp. Các tensor đều giả lập; số channel và kích thước được chọn để minh họa shape.

```python
import torch
from torch import nn

# Conv1D: chuỗi cảm biến (B, C, L)
x1 = torch.randn(8, 16, 100)
conv1 = nn.Conv1d(16, 32, kernel_size=5, stride=2, padding=2)
y1 = conv1(x1)
assert y1.shape == (8, 32, 50)

# Conv2D: ảnh RGB (B, C, H, W)
x2 = torch.randn(4, 3, 224, 224)
conv2 = nn.Conv2d(3, 64, kernel_size=3, stride=2, padding=1)
y2 = conv2(x2)
assert y2.shape == (4, 64, 112, 112)

# Conv3D: video (B, C, T, H, W)
x3 = torch.randn(2, 1, 16, 64, 64)
conv3 = nn.Conv3d(
    1, 32, kernel_size=3,
    stride=(1, 2, 2), padding=1
)
y3 = conv3(x3)
assert y3.shape == (2, 32, 16, 32, 32)

print("Conv1D:", tuple(y1.shape))
print("Conv2D:", tuple(y2.shape))
print("Conv3D:", tuple(y3.shape))
```

Nếu shape không đúng kỳ vọng, hãy kiểm tra lần lượt: layout channel-first, `in_channels`, kernel/stride/padding/dilation, và có vô tình transpose hai trục không.

## 12. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách kiểm tra/sửa |
|---|---|---|
| Đưa `(B,L,C)` vào Conv1D | Conv1D hiểu `L` là channels | Chuyển thành `(B,C,L)` bằng `transpose` |
| Đưa `(B,H,W,C)` vào Conv2D | Sai trục channel | `permute(0,3,1,2)` |
| Dùng Conv3D cho tensor video `(B,T,C,H,W)` | Sai layout; model hiểu nhầm channels và thời gian | Chuyển về `(B,C,T,H,W)` |
| Nhầm `D` của Conv3D luôn là độ sâu vật lý | Diễn giải sai video | Ghi rõ trục `D` được dùng cho thời gian hay không gian |
| Stride quá lớn | Mất chi tiết nhỏ, giảm định vị | Theo dõi feature map và metric localization |
| Padding không phù hợp | Output lệch vị trí hoặc kích thước | Tính output shape theo từng trục |
| Causal task nhưng dùng symmetric padding | Có thể nhìn thấy tương lai | Pad bên trái hoặc dùng cấu trúc causal |
| Dùng kernel 3D đầy đủ khi GPU thiếu bộ nhớ | OOM hoặc batch quá nhỏ | Giảm resolution/channels, dùng anisotropic/factorized/2D+temporal |
| Chọn Conv2D cho spectrogram mà không xét ngữ nghĩa trục | Augmentation/invariance không hợp lý | Xem xét riêng trục thời gian và tần số |
| Dùng `groups` sai | Số channel không chia hết hoặc mất tương tác channel mong muốn | Kiểm tra `in_channels`, `out_channels`, `groups` |
| Dữ liệu volume có spacing không đều nhưng kernel đẳng hướng | Receptive field vật lý bị méo | Resample hoặc dùng kernel/stride bất đẳng hướng |
| Chỉ nhìn số FLOPs | Latency thực tế có thể không giảm | Benchmark trên phần cứng và batch mục tiêu |

## 13. Quy trình thiết kế convolution cho bài toán mới

1. **Xác định cấu trúc dữ liệu:** trục nào là channel, thời gian, không gian, tần số, độ sâu hoặc token?
2. **Xác định lân cận có ý nghĩa:** phần tử kề nhau theo từng trục có thực sự liên quan?
3. **Chọn rank convolution:** một, hai hay ba trục cần được xử lý đồng thời?
4. **Chọn kernel và stride:** kích thước motif cần học, mức downsampling cho phép, có cần giữ resolution?
5. **Tính output shape và receptive field:** bảo đảm khớp nhãn và bao phủ đủ ngữ cảnh.
6. **Ước lượng tham số, FLOPs và activation memory:** đặc biệt với video/volume.
7. **Chạy baseline đơn giản:** Conv1D, Conv2D hoặc 2D+temporal trước khi tăng độ phức tạp lên Conv3D.
8. **Đánh giá theo mục tiêu triển khai:** metric, latency, peak memory, throughput và độ ổn định trên nhóm dữ liệu độc lập.

Không chọn Conv3D chỉ vì dữ liệu có ba trục; nếu một trục chỉ là channel thì không nên đưa nó vào kernel convolution như một trục không gian. Tương tự, không chọn Conv2D cho mọi tensor có hai chiều nếu hai trục không có quan hệ lân cận phù hợp.

## 14. Bài tập tự luyện

**Câu 1 — Nhận diện rank.** Chọn Conv1D, Conv2D hoặc Conv3D cho từng trường hợp: (a) waveform một kênh dài 16.000 mẫu; (b) ảnh RGB 256×256; (c) video 32 frame, mỗi frame 112×112; (d) log-mel spectrogram có trục thời gian và mel-bin.

**Câu 2 — Shape Conv1D.** Đầu vào dài 128; kernel 7, stride 2, padding 3, dilation 1. Tính chiều dài đầu ra.

**Câu 3 — Shape Conv2D.** Đầu vào 128×96; kernel 3×5, stride 2×1, padding 1×2, dilation 1×1. Tính \(H_{\mathrm{out}}\) và \(W_{\mathrm{out}}\).

**Câu 4 — Shape Conv3D.** Video có `(T,H,W)=(20,80,80)`, kernel `(3,3,3)`, stride `(2,2,2)`, padding `(1,1,1)`, dilation 1. Tính shape không gian–thời gian đầu ra.

**Câu 5 — Số tham số.** Conv2D có \(C_{\mathrm{in}}=32\), \(C_{\mathrm{out}}=64\), kernel 3×3 và bias. Tính số tham số.

**Câu 6 — So sánh chi phí.** Cùng `Cin=64`, `Cout=128`, kernel 3×3 so với 3×3×3. Số trọng số của Conv3D gấp mấy lần Conv2D nếu chưa tính bias?

**Câu 7 — Causal padding.** Conv1D có kernel 5 và dilation 3, stride 1. Cần pad bao nhiêu bước bên trái để đầu ra giữ cùng chiều dài và không nhìn tương lai?

**Câu 8 — Receptive field.** Hai lớp Conv1D liên tiếp đều kernel 3, stride 1, dilation 1. Tính receptive field lý thuyết của lớp thứ hai.

**Câu 9 — Chọn kiến trúc video.** GPU có bộ nhớ hạn chế, video độ phân giải cao, tác vụ phân loại hành động. Nêu hai thiết kế có thể thử thay vì lập tức dùng Conv3D đầy đủ.

**Câu 10 — Volume y tế.** Dữ liệu CT có khoảng cách giữa các lát cắt lớn hơn nhiều so với spacing trong mặt phẳng. Vì sao kernel 3×3×3 đẳng hướng có thể không phải lựa chọn tốt ở tầng đầu? Đề xuất một kernel thay thế.

### Đáp án tự đối chiếu

1. (a) Conv1D trên trục sample; (b) Conv2D trên H/W; (c) Conv3D trên T/H/W hoặc 2D từng frame + temporal module; (d) Conv2D trên time/mel-bin.
2. \(L_{\mathrm{out}}=\lfloor(128+6-6-1)/2+1\rfloor=64\).
3. \(H_{\mathrm{out}}=\lfloor(128+2-2-1)/2+1\rfloor=64\). \(W_{\mathrm{out}}=\lfloor(96+4-4-1)/1+1\rfloor=96\). Output 64×96.
4. Mỗi trục: \(T_{\mathrm{out}}=\lfloor(20+2-2-1)/2+1\rfloor=10\); H và W đều \(\lfloor(80+2-2-1)/2+1\rfloor=40\). Output `(10,40,40)`.
5. \(64(32\times3\times3+1)=64(289)=18\,496\) tham số.
6. Conv3D có \(3^3=27\) trọng số trên mỗi cặp channel; Conv2D có \(3^2=9\). Tỷ lệ là **3 lần**.
7. \(p_{\mathrm{left}}=d(K-1)=3(5-1)=12\) bước.
8. \(R_1=3\), \(R_2=3+(3-1)=5\). Receptive field là 5 vị trí.
9. Có thể dùng (i) Conv2D trích feature từng frame rồi temporal Conv1D/Transformer; (ii) Conv3D nhẹ với kernel `(1,3,3)` hoặc downsample không gian sớm và giới hạn channels.
10. Kernel 3×3×3 giả định phạm vi lân cận giống nhau theo cả ba trục, trong khi spacing vật lý khác nhau. Có thể thử `(1,3,3)` ở tầng đầu, resample volume hoặc thiết kế kernel/stride bất đẳng hướng phù hợp spacing.

## Ghi nhớ

- **Conv1D** trượt trên một trục: waveform, chuỗi thời gian, token hoặc chuỗi motif.
- **Conv2D** trượt trên hai trục: ảnh, feature map, spectrogram và heatmap.
- **Conv3D** trượt trên ba trục: video, volume và trường dữ liệu 3D; chi phí bộ nhớ/tính toán thường cao hơn.
- Trong PyTorch, input lần lượt là `(B,C,L)`, `(B,C,H,W)` và `(B,C,D,H,W)`; với video thường diễn giải `D` là `T`.
- **Kernel, stride, padding và dilation** quyết định output shape và receptive field; hãy tính trước khi ghép với nhãn.
- Causal convolution cần padding theo hướng quá khứ; kernel bất đẳng hướng hữu ích khi các trục có ý nghĩa hoặc độ phân giải khác nhau.
- Depthwise separable convolution có thể giảm chi phí, nhưng cần benchmark chất lượng và tốc độ trên phần cứng thật.
- Chọn rank convolution theo **cấu trúc lân cận có ý nghĩa**, không chỉ theo số chiều tensor.

Convolution 1D, 2D và 3D là ba cách khai thác cấu trúc cục bộ trên số trục khác nhau. Khi hiểu đúng ý nghĩa từng trục, shape tensor, receptive field và chi phí, người thiết kế có thể chọn kiến trúc phù hợp cho ảnh, âm thanh, văn bản, chuỗi thời gian, video và dữ liệu thể tích trong **AI_DEEP_LEARNING**.
