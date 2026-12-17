# Tính kích thước feature map, tham số và chi phí tính toán

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Tính chiều cao và chiều rộng đầu ra của convolution/pooling từ kích thước đầu vào, kernel, stride, padding và dilation.
2. Theo dõi shape của tensor qua nhiều lớp, nhận biết ảnh hưởng của padding không đối xứng, nhóm kênh và convolution chuyển vị.
3. Tính số tham số của convolution thường, grouped convolution, depthwise convolution, pointwise convolution và fully connected layer.
4. Ước lượng **MACs/FLOPs** của một lớp và toàn mạng, phân biệt phép nhân-tích lũy với số phép toán theo quy ước báo cáo.
5. Ước lượng bộ nhớ activation và tham số, hiểu vì sao số FLOPs không dự đoán đầy đủ latency hoặc peak VRAM.
6. Dùng PyTorch để kiểm tra shape, parameter count và chi phí convolution; phát hiện sai lệch giữa phép tính tay và mô hình thực.

Bài thuộc chương **Mạng tích chập** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu qua kết quả thực nghiệm. Với CNN, tính đúng kích thước feature map, số tham số và chi phí tính toán giúp dự đoán khả năng triển khai, chọn kiến trúc và giải thích đánh đổi giữa độ chính xác, bộ nhớ và tốc độ.

> **Quy ước trong bài:** Tensor ảnh dùng layout PyTorch \([B,C,H,W]\). Một MAC là một phép nhân và tích lũy vào tổng; nhiều báo cáo quy đổi **1 MAC ≈ 2 FLOPs** (một phép nhân + một phép cộng). Một số công cụ đếm 1 MAC thành 1 operation, nên khi so số liệu phải ghi rõ quy ước.

## 1. Đọc shape của tensor trước khi tính

Một feature map CNN thường có shape:

\[
\boxed{X\in\mathbb{R}^{B\times C\times H\times W}}
\]

Trong đó:

- \(B\): batch size, số mẫu trong một lần forward.
- \(C\): số kênh/feature channels.
- \(H\): chiều cao.
- \(W\): chiều rộng.

Với ảnh RGB, tensor đầu vào thường có \(C=3\). Sau convolution, số kênh đầu ra bằng số kênh được cấu hình cho lớp, không nhất thiết bằng số kênh đầu vào. Chiều cao và chiều rộng được quyết định bởi kernel, stride, padding và dilation.

Đối với dữ liệu khác, cùng nguyên tắc được áp dụng theo số chiều không gian:

| Dữ liệu/lớp | Shape thường gặp | Chiều cần theo dõi |
|---|---|---|
| Conv1d trên audio/chuỗi | \([B,C,L]\) | Chiều dài \(L\). |
| Conv2d trên ảnh/spectrogram | \([B,C,H,W]\) | \(H,W\). |
| Conv3d trên video/khối thể tích | \([B,C,D,H,W]\) | \(D,H,W\). |
| Transformer token | \([B,T,D]\) | \(T\) token và \(D\) embedding; không áp công thức Conv2d nếu chưa xác định phép chiếu/convolution. |
| Node features của GNN | \([N_{\mathrm{node}},F]\) | Số nút và số đặc trưng; chi phí còn phụ thuộc số cạnh và sampler. |

Trong bài này, ta tập trung vào Conv2d; Conv1d và Conv3d tính tương tự trên từng chiều.

## 2. Công thức kích thước đầu ra của convolution

Với một chiều không gian (chiều cao hoặc chiều rộng), đặt:

- \(I\): kích thước đầu vào.
- \(K\): kích thước kernel.
- \(S\): stride.
- \(P_{\mathrm{before}},P_{\mathrm{after}}\): padding ở hai phía.
- \(D\): dilation.

Kích thước kernel hiệu dụng:

\[
\boxed{K_{\mathrm{eff}}=D(K-1)+1.}
\]

Công thức đầu ra tổng quát:

\[
\boxed{
O=\left\lfloor
\frac{I+P_{\mathrm{before}}+P_{\mathrm{after}}-K_{\mathrm{eff}}}{S}
\right\rfloor+1.
}
\]

Nếu padding đối xứng \(P\) ở cả hai phía:

\[
\boxed{
O=\left\lfloor
\frac{I+2P-D(K-1)-1}{S}+1
\right\rfloor.
}
\]

Với Conv2d, tính riêng hai chiều:

\[
H_{\mathrm{out}}=
\left\lfloor
\frac{H_{\mathrm{in}}+2P_h-D_h(K_h-1)-1}{S_h}+1
\right\rfloor,
\]

\[
W_{\mathrm{out}}=
\left\lfloor
\frac{W_{\mathrm{in}}+2P_w-D_w(K_w-1)-1}{S_w}+1
\right\rfloor.
\]

Shape đầu ra:

\[
\boxed{[B,C_{\mathrm{out}},H_{\mathrm{out}},W_{\mathrm{out}}].}
\]

### 2.1. Ý nghĩa của bốn tham số

- **Kernel \(K\):** vùng cục bộ được quét. Kernel lớn thường giảm độ phân giải nếu không padding đủ.
- **Stride \(S\):** khoảng dịch chuyển giữa hai vị trí kernel. Stride lớn thường giảm kích thước feature map.
- **Padding \(P\):** số vị trí thêm ở biên. Padding giúp kiểm soát kích thước đầu ra và giữ thông tin biên.
- **Dilation \(D\):** khoảng cách giữa các phần tử kernel. Dilation lớn tăng vùng nhìn hiệu dụng mà không tăng số trọng số.

Dilation làm tăng **kernel hiệu dụng**, nhưng số tham số và MACs vẫn dựa trên số phần tử kernel thực \(K_hK_w\), không nhân với \(K_{\mathrm{eff},h}K_{\mathrm{eff},w}\).

## 3. Ví dụ tính feature map qua nhiều lớp

Cho ảnh đầu vào \([B,3,224,224]\). Ta lần lượt áp dụng:

1. Conv2d: \(C_{\mathrm{out}}=64\), kernel \(7\times7\), stride 2, padding 3.
2. MaxPool2d: kernel \(3\times3\), stride 2, padding 1.
3. Conv2d: \(64\rightarrow128\), kernel \(3\times3\), stride 1, padding 1.
4. Conv2d: \(128\rightarrow128\), kernel \(3\times3\), stride 2, padding 1.

**Lớp 1 — Conv \(7\times7\), stride 2, padding 3**

\[
H_1=W_1=
\left\lfloor\frac{224+2(3)-7}{2}+1\right\rfloor
=112.
\]

Output: \([B,64,112,112]\).

**Lớp 2 — MaxPool \(3\times3\), stride 2, padding 1**

\[
H_2=W_2=
\left\lfloor\frac{112+2(1)-3}{2}+1\right\rfloor
=56.
\]

Output: \([B,64,56,56]\).

**Lớp 3 — Conv \(3\times3\), stride 1, padding 1**

\[
H_3=W_3=
\left\lfloor\frac{56+2(1)-3}{1}+1\right\rfloor
=56.
\]

Output: \([B,128,56,56]\).

**Lớp 4 — Conv \(3\times3\), stride 2, padding 1**

\[
H_4=W_4=
\left\lfloor\frac{56+2(1)-3}{2}+1\right\rfloor
=28.
\]

Output: \([B,128,28,28]\).

| Giai đoạn | Cấu hình | Output shape |
|---|---|---|
| Input | RGB 224 × 224 | \([B,3,224,224]\) |
| Conv1 | 3 → 64, \(7\times7\), \(S=2,P=3\) | \([B,64,112,112]\) |
| MaxPool | \(3\times3\), \(S=2,P=1\) | \([B,64,56,56]\) |
| Conv2 | 64 → 128, \(3\times3\), \(S=1,P=1\) | \([B,128,56,56]\) |
| Conv3 | 128 → 128, \(3\times3\), \(S=2,P=1\) | \([B,128,28,28]\) |

Không được chỉ nhìn stride để kết luận kích thước đầu ra bằng \(I/S\). Khi \(I\) không chia hết cho \(S\), phép lấy floor và padding quyết định kết quả.

## 4. Padding, dilation và các trường hợp đặc biệt

### 4.1. Padding không đối xứng

Nếu chiều cao có 1 pixel trên và 2 pixel dưới, dùng:

\[
H_{\mathrm{out}}=
\left\lfloor
\frac{H_{\mathrm{in}}+1+2-K_{\mathrm{eff}}}{S}
\right\rfloor+1.
\]

Padding không đối xứng xuất hiện trong một số kiến trúc giữ căn chỉnh hoặc khi xử lý dữ liệu có chiều lẻ. API Conv2d với padding theo cặp \((p_h,p_w)\) biểu diễn padding đối xứng cho mỗi chiều; muốn padding không đối xứng tường minh, thường dùng torch.nn.functional.pad trước convolution.

### 4.2. Dilation

Ví dụ kernel 3, dilation 2:

\[
K_{\mathrm{eff}}=2(3-1)+1=5.
\]

Kernel vẫn có 9 phần tử trong 2D, nhưng vùng bao phủ hiệu dụng là \(5\times5\). Với input 32, stride 1, padding 2:

\[
O=\left\lfloor\frac{32+4-5}{1}+1\right\rfloor=32.
\]

Kích thước không đổi; receptive field lớn hơn. Số tham số vẫn bằng số phần tử kernel thực nhân với số kênh.

### 4.3. Padding kiểu same và valid

- **Valid:** không thêm padding; kernel chỉ trượt ở những vị trí nằm hoàn toàn trong vùng đầu vào.
- **Same:** chọn padding để giữ kích thước đầu ra theo quy ước của framework/stride. Với stride 1, thường giữ \(H,W\); với stride lớn hơn, kích thước có thể được định nghĩa theo ceiling và padding có thể phải chia không đều hai phía.

Không suy rằng mọi framework có cùng semantics cho same, đặc biệt khi stride lớn hơn 1. Khi cần tái lập, ghi padding cụ thể hoặc xác minh output shape trực tiếp.

## 5. Pooling và convolution chuyển vị

### 5.1. MaxPool và AveragePool

Với pooling có kernel \(K\), stride \(S\), padding \(P\) và dilation \(D\), công thức kích thước thường tương tự convolution:

\[
O=\left\lfloor
\frac{I+2P-D(K-1)-1}{S}+1
\right\rfloor
\]

khi ceil_mode=False và dùng padding đối xứng theo công thức thông thường.

Pooling thường **không có trọng số học được**, nên số tham số trainable bằng 0. Nhưng pooling vẫn tốn phép so sánh/cộng và truy cập bộ nhớ. Average pooling tính trung bình; max pooling chọn giá trị lớn nhất trong cửa sổ.

PyTorch MaxPool2d có ceil_mode=True để dùng ceiling trong cách xác định cửa sổ cuối; quy tắc xử lý cửa sổ bắt đầu ở vùng padding khiến kết quả không nên tính bằng cách thay floor thành ceil một cách máy móc. Hãy kiểm tra shape thực tế nếu bật tùy chọn này.

### 5.2. Global Average Pooling

Với input \([B,C,H,W]\), global average pooling lấy trung bình trên toàn bộ không gian:

\[
y_{b,c,1,1}=\frac1{HW}\sum_{h=1}^{H}\sum_{w=1}^{W}x_{b,c,h,w}.
\]

Output là \([B,C,1,1]\), hoặc \([B,C]\) sau khi flatten. Phép này thường không có tham số trainable, giảm mạnh kích thước trước classifier và tránh một fully connected layer rất lớn trên tensor ảnh.

### 5.3. ConvTranspose2d

Convolution chuyển vị thường dùng để tăng kích thước không gian. Với một chiều:

\[
\boxed{
O=(I-1)S-2P+D(K-1)+\text{output\_padding}+1.
}
\]

output_padding giúp chọn một trong các kích thước đầu ra có thể có do stride tạo ra; nó **không phải** thao tác thêm các giá trị zero vào tensor đầu ra. Tham số này thường nhỏ hơn stride theo ràng buộc của framework. Số tham số của ConvTranspose2d phụ thuộc in_channels, out_channels, groups và kernel; không dùng công thức output shape để suy ra số trọng số.

## 6. Tính số tham số của convolution

Với Conv2d:

- Input channels: \(C_{\mathrm{in}}\).
- Output channels: \(C_{\mathrm{out}}\).
- Kernel: \(K_h\times K_w\).
- Số nhóm: \(G\).

Mỗi output channel kết nối với \(C_{\mathrm{in}}/G\) input channels. Shape trọng số:

\[
W\in\mathbb R^{C_{\mathrm{out}}\times(C_{\mathrm{in}}/G)\times K_h\times K_w}.
\]

Số tham số trọng số:

\[
P_W=C_{\mathrm{out}}\frac{C_{\mathrm{in}}}{G}K_hK_w.
\]

Nếu có bias, mỗi output channel có một bias:

\[
P_b=
\begin{cases}
C_{\mathrm{out}},&\text{nếu bias=True},\\
0,&\text{nếu bias=False}.
\end{cases}
\]

Tổng số tham số:

\[
\boxed{
P_{\mathrm{Conv2d}}
=C_{\mathrm{out}}\frac{C_{\mathrm{in}}}{G}K_hK_w
+P_b.
}
\]

**Stride, padding và dilation không làm thay đổi số tham số** của một lớp convolution có cùng số kênh và kernel thực. Chúng ảnh hưởng kích thước đầu ra và chi phí tính toán.

### 6.1. Ví dụ convolution thường

Conv2d có \(C_{\mathrm{in}}=3\), \(C_{\mathrm{out}}=64\), kernel \(7\times7\), có bias:

\[
P=64\times3\times7\times7+64
=9.408+64
=\boxed{9.472}.
\]

Nếu bias=False, số tham số là 9.408.

### 6.2. Grouped convolution

Với \(G=4\), \(C_{\mathrm{in}}=32\), \(C_{\mathrm{out}}=64\), kernel \(3\times3\):

\[
P=64\times\frac{32}{4}\times3\times3+64
=64\times8\times9+64
=\boxed{4.672}.
\]

So với convolution thường:

\[
P_{\mathrm{standard}}=64\times32\times9+64=18.496.
\]

Grouped convolution giảm kết nối và tham số theo số nhóm, nhưng cũng thay đổi cách thông tin giữa các kênh được trộn.

## 7. Depthwise và pointwise convolution

### 7.1. Depthwise convolution

Depthwise convolution là trường hợp đặc biệt của grouped convolution với:

\[
G=C_{\mathrm{in}},\qquad
C_{\mathrm{out}}=mC_{\mathrm{in}},
\]

trong đó \(m\) là depth multiplier. Mỗi nhóm xử lý một input channel; với multiplier 1, mỗi kênh tạo một output channel.

Số tham số:

\[
P_{\mathrm{DW}}=
C_{\mathrm{out}}\times1\times K_hK_w+P_b.
\]

Với \(C_{\mathrm{in}}=32\), multiplier 1, kernel \(3\times3\), có bias:

\[
P_{\mathrm{DW}}=32\times9+32=\boxed{320}.
\]

### 7.2. Pointwise convolution

Pointwise convolution có kernel \(1\times1\), dùng để trộn kênh:

\[
P_{\mathrm{PW}}=C_{\mathrm{out}}C_{\mathrm{in}}+P_b.
\]

Ví dụ 32 → 64 channels, có bias:

\[
P_{\mathrm{PW}}=64\times32+64=\boxed{2.112}.
\]

### 7.3. Depthwise separable convolution

Một khối depthwise separable thường gồm:

1. Depthwise \(K\times K\): lọc không gian riêng theo từng kênh.
2. Pointwise \(1\times1\): trộn thông tin giữa các kênh.

Với \(C_{\mathrm{in}}=32\), \(C_{\mathrm{out}}=64\), \(K=3\), multiplier 1, có bias cho cả hai lớp:

\[
P_{\mathrm{DW+PW}}=320+2.112=\boxed{2.432}.
\]

Convolution thường 32 → 64, \(3\times3\), có bias:

\[
P_{\mathrm{standard}}=64\times32\times9+64=18.496.
\]

Depthwise separable giảm số tham số trong ví dụ này khoảng \(18.496/2.432\approx7,61\) lần. Tuy nhiên, số tham số ít hơn không tự động đồng nghĩa chất lượng tốt hơn hoặc latency thấp hơn trên mọi thiết bị.

## 8. Tham số của các lớp khác

### 8.1. Fully connected / Linear

Với input dimension \(D_{\mathrm{in}}\), output dimension \(D_{\mathrm{out}}\):

\[
\boxed{
P_{\mathrm{Linear}}=D_{\mathrm{in}}D_{\mathrm{out}}
+\begin{cases}
D_{\mathrm{out}},&\text{nếu có bias},\\
0,&\text{nếu không}.
\end{cases}
}
\]

Ví dụ Linear 128 → 10, có bias:

\[
P=128\times10+10=\boxed{1.290}.
\]

### 8.2. BatchNorm và LayerNorm

Với BatchNorm2d(C) hoặc GroupNorm(C) có affine, thường có:

- \(\gamma\): C tham số học được.
- \(\beta\): C tham số học được.

Tổng trainable parameters là \(2C\). Running mean/variance của BatchNorm là **buffer**, không phải tham số được tối ưu bằng gradient. Nếu affine=False, không có hai vector affine này.

LayerNorm với normalized shape có \(D\) phần tử và affine bật thường có \(2D\) tham số; nếu normalized shape là \([C,H,W]\), số tham số affine có thể là \(2CHW\), khác với LayerNorm chỉ trên chiều cuối \(D\).

### 8.3. Pooling, activation và reshape

MaxPool, AveragePool, ReLU, Sigmoid, flatten, reshape và global average pooling thường không có tham số trainable. Chúng vẫn có chi phí tính toán hoặc ảnh hưởng shape. Không được cộng chúng vào parameter count chỉ vì chúng là một lớp trong model summary.

## 9. Ước lượng MACs và FLOPs của convolution

Mỗi output element của convolution được tính từ:

\[
\frac{C_{\mathrm{in}}}{G}K_hK_w
\]

phép nhân-tích lũy. Số output elements là:

\[
B C_{\mathrm{out}}H_{\mathrm{out}}W_{\mathrm{out}}.
\]

Vì vậy, số MACs xấp xỉ:

\[
\boxed{
\operatorname{MACs}
=B H_{\mathrm{out}}W_{\mathrm{out}}C_{\mathrm{out}}
\frac{C_{\mathrm{in}}}{G}K_hK_w.
}
\]

Nếu tính cho một ảnh, đặt \(B=1\). Nếu tính cho một batch, nhân với batch size.

Theo quy ước một MAC bằng một phép nhân và một phép cộng:

\[
\boxed{\operatorname{FLOPs}\approx2\times\operatorname{MACs}.}
\]

Quy đổi này thường bỏ qua bias add, activation, pooling, normalization, indexing và một số chi phí khác. Một công cụ profiler có thể dùng quy ước khác; phải ghi cách đếm.

### 9.1. Ví dụ: convolution đầu tiên của ảnh 224 × 224

Input \([B,3,224,224]\), Conv2d 3 → 64, kernel \(7\times7\), stride 2, padding 3. Output là \([B,64,112,112]\).

Số MACs trên một ảnh:

\[
\begin{aligned}
\operatorname{MACs}
&=112\times112\times64\times3\times7\times7\\
&=\boxed{118.013.952\ \text{MACs}}.
\end{aligned}
\]

Theo quy ước 2 FLOPs/MAC:

\[
\operatorname{FLOPs}\approx236.027.904.
\]

Với batch size 8:

\[
\operatorname{MACs}_{B=8}
=8\times118.013.952
=944.111.616.
\]

Parameter count của lớp vẫn là 9.472, không nhân với batch size hoặc số vị trí không gian.

## 10. Ví dụ tính MACs cho depthwise separable

Input \([B,32,56,56]\). So sánh:

- Conv thường 32 → 64, kernel \(3\times3\), stride 1, padding 1.
- Depthwise 32 → 32, kernel \(3\times3\), groups=32.
- Pointwise 32 → 64, kernel \(1\times1\).

Vì stride 1 và padding 1, cả ba phép convolution tạo output không gian \(56\times56\).

**Convolution thường:**

\[
\operatorname{MACs}_{\mathrm{standard}}
=56\times56\times64\times32\times9
=57.802.752.
\]

**Depthwise:**

\[
\operatorname{MACs}_{\mathrm{DW}}
=56\times56\times32\times9
=903.168.
\]

**Pointwise:**

\[
\operatorname{MACs}_{\mathrm{PW}}
=56\times56\times64\times32
=6.422.528.
\]

Tổng depthwise separable:

\[
\operatorname{MACs}_{\mathrm{DW+PW}}
=903.168+6.422.528
=7.325.696.
\]

| Cấu hình | Parameters (bias=True) | MACs/ảnh |
|---|---:|---:|
| Conv thường 32 → 64, \(3\times3\) | 18.496 | 57.802.752 |
| Depthwise 32, \(3\times3\) | 320 | 903.168 |
| Pointwise 32 → 64, \(1\times1\) | 2.112 | 6.422.528 |
| Depthwise + pointwise | **2.432** | **7.325.696** |

Trong ví dụ, separable convolution dùng ít hơn khoảng 7,6 lần tham số và 7,9 lần MACs. Chất lượng phụ thuộc khả năng biểu diễn của kiến trúc; tốc độ thật phụ thuộc kernel implementation và phần cứng.

## 11. Tính tổng tham số và MACs cho một mạng CNN nhỏ

Xét mạng ở mục 3, bổ sung global average pooling và Linear 128 → 10:

| Lớp | Output mỗi ảnh | Parameters | MACs/ảnh |
|---|---|---:|---:|
| Conv1: 3 → 64, \(7\times7\), \(S=2,P=3\) | \(64\times112\times112\) | 9.472 | 118.013.952 |
| MaxPool \(3\times3\), \(S=2,P=1\) | \(64\times56\times56\) | 0 | Không tính MAC convolution; có phép so sánh. |
| Conv2: 64 → 128, \(3\times3\) | \(128\times56\times56\) | 73.856 | 231.211.008 |
| Conv3: 128 → 128, \(3\times3\), \(S=2\) | \(128\times28\times28\) | 147.584 | 115.605.504 |
| Global Average Pool | \(128\) | 0 | Khoảng \(128(28\times28-1)\) phép cộng và 128 phép chia, theo cách đếm trực tiếp. |
| Linear: 128 → 10 | \(10\) | 1.290 | 1.280 |
| **Tổng trainable parameters** | — | **232.202** | — |

Tổng MACs của các convolution và Linear:

\[
\begin{aligned}
M&=118.013.952+231.211.008\\
&\quad+115.605.504+1.280\\
&=\boxed{464.831.744\ \text{MACs/ảnh}}.
\end{aligned}
\]

Theo quy ước 2 FLOPs/MAC, phần convolution và Linear xấp xỉ 929.663.488 FLOPs/ảnh, chưa cộng đầy đủ pooling, activation, normalization và global average pooling.

Với batch 8, phần MACs đã tính là \(8\times464.831.744=3.718.653.952\). Parameter count vẫn 232.202.

### 11.1. Vì sao Flatten có thể làm classifier rất lớn?

Nếu bỏ global average pooling và flatten feature map \([B,128,28,28]\), vector đầu vào Linear có:

\[
D_{\mathrm{in}}=128\times28\times28=100.352.
\]

Linear 100.352 → 10 có:

\[
P=100.352\times10+10=1.003.530
\]

tham số, lớn hơn nhiều so với Linear 128 → 10 chỉ có 1.290 tham số. Đây là lý do global average pooling thường giúp giảm số tham số classifier.

## 12. Ước lượng bộ nhớ

### 12.1. Bộ nhớ activation

Một tensor float32 có \(BCHW\) phần tử dùng xấp xỉ:

\[
\boxed{\text{Bytes}=BCHW\times4.}
\]

Với feature map \([8,64,112,112]\):

\[
8\times64\times112\times112
=6.422.528\ \text{phần tử}.
\]

Ở float32, dung lượng xấp xỉ:

\[
6.422.528\times4=25.690.112\ \text{bytes}
\approx24,5\ \text{MiB}.
\]

Đây chỉ là **một activation tensor**. Trong huấn luyện, autograd có thể giữ nhiều activation để backward; còn có gradient, weights, optimizer state, workspace của convolution, dữ liệu tạm và overhead framework.

### 12.2. Bộ nhớ tham số và optimizer

Với \(P\) tham số float32:

\[
\text{Weights}\approx4P\ \text{bytes}.
\]

Nếu lưu gradient float32, cần thêm khoảng \(4P\) bytes. Adam/AdamW thường giữ hai moment float32, thêm khoảng \(8P\) bytes. Như vậy, một ước lượng đơn giản cho weights + gradients + hai moment là khoảng \(16P\) bytes, **chưa tính** master weights trong một số thiết lập mixed precision, buffers, activation và workspace.

Không thể suy peak VRAM chỉ từ số tham số. Với CNN độ phân giải cao, activation có thể chiếm phần đáng kể; giảm batch size hoặc độ phân giải có thể tiết kiệm bộ nhớ nhiều hơn việc giảm nhẹ số tham số.

### 12.3. Kích thước feature map và chi phí lưu trữ

Feature map giảm từ \(112\times112\) xuống \(56\times56\) làm số vị trí không gian giảm 4 lần nếu số kênh giữ nguyên. Tuy nhiên, nếu số kênh tăng gấp đôi, tổng số phần tử giảm còn một nửa:

\[
\frac{2C\times(H/2)\times(W/2)}{C H W}=\frac12.
\]

Vì vậy, cần xem đồng thời \(C,H,W,B\), không chỉ nhìn độ phân giải.

## 13. Code PyTorch: kiểm tra output shape, parameters và MACs

Đoạn mã dưới đây tính kích thước đầu ra, số tham số và MACs lý thuyết cho Conv2d, sau đó so với một lớp PyTorch thực:

~~~python
import math
import torch
from torch import nn


def pair(value):
    return (value, value) if isinstance(value, int) else tuple(value)


def conv2d_cost(
    batch_size,
    in_channels,
    out_channels,
    input_hw,
    kernel_size,
    stride=1,
    padding=0,
    dilation=1,
    groups=1,
    bias=True,
):
    h, w = pair(input_hw)
    kh, kw = pair(kernel_size)
    sh, sw = pair(stride)
    ph, pw = pair(padding)   # padding đối xứng theo từng chiều
    dh, dw = pair(dilation)

    if in_channels % groups != 0 or out_channels % groups != 0:
        raise ValueError("in_channels và out_channels phải chia hết cho groups")

    h_out = math.floor(
        (h + 2 * ph - dh * (kh - 1) - 1) / sh + 1
    )
    w_out = math.floor(
        (w + 2 * pw - dw * (kw - 1) - 1) / sw + 1
    )
    if h_out <= 0 or w_out <= 0:
        raise ValueError("Kernel/padding/stride tạo output không hợp lệ")

    params = (
        out_channels * (in_channels // groups) * kh * kw
        + (out_channels if bias else 0)
    )
    macs = (
        batch_size * h_out * w_out * out_channels
        * (in_channels // groups) * kh * kw
    )
    return {
        "output_shape": (batch_size, out_channels, h_out, w_out),
        "parameters": params,
        "macs": macs,
        "flops_approx_2_per_mac": 2 * macs,
    }


result = conv2d_cost(
    batch_size=8,
    in_channels=3,
    out_channels=64,
    input_hw=(224, 224),
    kernel_size=7,
    stride=2,
    padding=3,
    bias=True,
)
print(result)

layer = nn.Conv2d(
    3, 64, kernel_size=7, stride=2, padding=3, bias=True
)
x = torch.randn(8, 3, 224, 224)
with torch.no_grad():
    y = layer(x)

actual_params = sum(p.numel() for p in layer.parameters())
assert tuple(y.shape) == result["output_shape"]
assert actual_params == result["parameters"]
print("PyTorch output:", tuple(y.shape))
print("PyTorch parameters:", actual_params)
~~~

Hàm trên giả định padding đối xứng và một lớp Conv2d thông thường. Với padding không đối xứng, cần đưa tổng padding từng phía vào công thức. MACs không cộng bias, activation hay các phép toán ngoài convolution.

### 13.1. Đếm tham số toàn mô hình

~~~python
total_params = sum(p.numel() for p in model.parameters())
trainable_params = sum(
    p.numel() for p in model.parameters() if p.requires_grad
)
non_trainable_params = total_params - trainable_params

print("Total parameters:", total_params)
print("Trainable parameters:", trainable_params)
print("Non-trainable parameters:", non_trainable_params)
~~~

Đếm tham số không đồng nghĩa đếm FLOPs. Hai mạng có cùng parameter count có thể có MACs rất khác vì feature map, số lần gọi lớp và độ rộng batch khác nhau.

## 14. MACs, FLOPs, latency và throughput không phải một đại lượng

| Đại lượng | Đo điều gì? | Cần lưu ý |
|---|---|---|
| Parameters | Số hệ số được lưu trong mô hình. | Không trực tiếp cho biết chi phí một lần forward. |
| MACs | Số phép nhân-tích lũy ước tính. | Cần ghi batch, shape, nhóm và quy ước đếm. |
| FLOPs | Số phép toán dấu phẩy động theo quy ước profiler. | Một MAC thường được tính là 2 FLOPs nhưng không phải công cụ nào cũng dùng cùng quy ước. |
| Latency | Thời gian xử lý một lần suy luận hoặc một batch. | Phụ thuộc thiết bị, batch, precision, kernel và đồng bộ. |
| Throughput | Số mẫu/giây hoặc token/giây. | Có thể tăng khi batch lớn dù latency một mẫu tăng. |
| Peak memory | Đỉnh bộ nhớ sử dụng. | Phụ thuộc activation, workspace, batch, precision và cách framework cấp phát. |

Một convolution có ít MACs hơn chưa chắc chạy nhanh hơn: depthwise convolution có thể không tận dụng GPU hiệu quả bằng convolution chuẩn trên một số phần cứng; truy cập bộ nhớ và kernel launch cũng quan trọng.

### 14.1. Benchmark đúng cách

Khi đo latency trên GPU:

1. Chọn đúng thiết bị, dtype, batch size và shape đại diện cho triển khai.
2. Chạy warm-up trước khi đo để tránh tính cả chi phí khởi tạo hoặc biên dịch kernel.
3. Đồng bộ GPU trước/sau vùng đo nếu dùng bộ đếm thời gian CPU vì phép toán CUDA có thể bất đồng bộ.
4. Lặp đủ nhiều lần và báo median/percentile, không chỉ một lần đo.
5. Đo riêng batch 1 nếu cần latency tương tác và batch mục tiêu nếu cần throughput.
6. Ghi precision (FP32/FP16/BF16), layout và chế độ inference/eval.

Không so latency từ hai máy hoặc hai batch size khác nhau rồi quy toàn bộ chênh lệch cho kiến trúc.

## 15. Những lỗi tính toán thường gặp

| Lỗi | Vì sao sai | Cách kiểm tra |
|---|---|---|
| Quên floor trong output formula | Kích thước phải là số nguyên và cửa sổ cuối không hợp lệ có thể bị loại. | Tính từng chiều bằng công thức và so với output tensor. |
| Dùng \(K\) thay cho \(D(K-1)+1\) | Dilation làm vùng kernel hiệu dụng lớn hơn. | Tính kernel hiệu dụng trước. |
| Nhân tham số với \(H\times W\) | Trọng số convolution được chia sẻ trên các vị trí. | Phân biệt parameter count với MACs. |
| Quên chia input channels cho groups | Grouped/depthwise convolution có ít kết nối hơn. | Dùng \(C_{\mathrm{in}}/G\) trong weight shape. |
| Coi depthwise là kernel \(1\times1\) | Depthwise vẫn lọc không gian bằng kernel \(K\times K\). | Tách depthwise và pointwise thành hai lớp. |
| Nhầm MAC với FLOPs | Có thể sai hệ số 2 hoặc khác quy ước profiler. | Ghi rõ 1 MAC = 1 hay 2 FLOPs trong báo cáo. |
| Quên batch size khi tính MACs | MACs cho cả batch lớn hơn MACs trên một mẫu. | Ghi rõ per-image hay per-batch. |
| Cộng pooling/activation vào parameter count | Các lớp này thường không có trainable weights. | Đếm bằng model.parameters(). |
| Dùng parameter count để suy latency | Bỏ qua spatial size, memory access và phần cứng. | Benchmark đúng thiết bị và shape. |
| Chỉ tính feature map mà quên flatten | Fully connected sau flatten có thể rất lớn. | Tính dimension sau flatten trước Linear. |

### 15.1. Sanity checks

Trước khi chấp nhận kết quả tính:

- \(H_{\mathrm{out}},W_{\mathrm{out}}>0\).
- Số kênh đầu vào/đầu ra chia hết cho groups.
- Parameter count không âm và không phụ thuộc \(H,W\) đối với Conv2d có cùng cấu hình kênh/kernel.
- Tăng batch size \(B\) lên \(k\) lần làm MACs tăng \(k\) lần, nhưng không làm parameter count tăng.
- Tăng stride thường giảm output positions và MACs, nhưng không làm số trọng số convolution thay đổi.
- Tăng dilation giữ số phần tử kernel và parameters, nhưng có thể đổi output shape nếu padding không đổi.
- Tổng MACs toàn mạng phải tính trên đúng shape đầu ra của từng lớp, không dùng shape đầu vào chung cho mọi lớp.

## 16. Bài tập tự kiểm tra

### Bài 1 — Tính kích thước output

Input \([B,3,64,64]\), Conv2d có \(C_{\mathrm{out}}=32\), kernel \(3\times3\), stride 2, padding 1, dilation 1.

1. Tính \(H_{\mathrm{out}}\) và \(W_{\mathrm{out}}\).
2. Viết output shape đầy đủ.
3. Nếu input đổi thành \(65\times65\), output thay đổi thế nào?

### Bài 2 — Ảnh hưởng của dilation

Input một chiều dài 32, kernel 3, stride 1, dilation 2, padding 2.

1. Tính kernel hiệu dụng.
2. Tính chiều dài output.
3. Dilation có làm số trọng số của kernel tăng từ 3 lên 5 không? Giải thích.

### Bài 3 — Số tham số Conv2d

Conv2d có \(C_{\mathrm{in}}=16\), \(C_{\mathrm{out}}=32\), kernel \(3\times3\), có bias.

1. Tính số weight parameters.
2. Tính số bias parameters.
3. Tính tổng.
4. Nếu dùng groups=4, tổng thay đổi thế nào?

### Bài 4 — Depthwise separable

Input có 32 kênh, output có 64 kênh, kernel không gian \(3\times3\), depth multiplier 1, có bias ở cả hai lớp.

1. Tính tham số depthwise.
2. Tính tham số pointwise.
3. So sánh với convolution thường 32 → 64, \(3\times3\).
4. Nêu một lý do số MACs thấp hơn chưa chắc latency thấp hơn tương ứng.

### Bài 5 — MACs của convolution

Conv2d nhận \([B,16,28,28]\), xuất 32 kênh, kernel \(3\times3\), stride 1, padding 1, groups=1.

1. Tính output shape.
2. Tính MACs cho một ảnh.
3. Tính MACs cho batch 8.
4. Quy đổi FLOPs theo quy ước 2 FLOPs/MAC.

### Bài 6 — Global Average Pooling hay Flatten

Feature map là \([B,128,14,14]\), classifier có 10 lớp.

1. Tính input dimension nếu flatten.
2. Tính parameters của Linear sau flatten (có bias).
3. Tính parameters nếu dùng global average pooling trước Linear 128 → 10.
4. Giải thích lợi ích và đánh đổi của global average pooling.

### Bài 7 — Bộ nhớ activation

Một activation có shape \([4,128,56,56]\).

1. Tính số phần tử.
2. Tính bộ nhớ xấp xỉ ở float32 và float16 (bỏ qua overhead).
3. Vì sao peak VRAM khi train lớn hơn kích thước của tensor này?

### Bài 8 — Tính toàn mạng và kiểm tra bằng PyTorch

Dùng kiến trúc ở mục 11:

1. Tính tổng trainable parameters.
2. Tính tổng MACs của Conv1, Conv2, Conv3 và Linear.
3. Viết một đoạn PyTorch tạo các lớp với đúng channels/kernel/stride/padding và kiểm tra output shape.
4. Nêu những phép toán chưa được tính trong tổng MACs đã cho.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** \(O=\lfloor(64+2-3)/2+1\rfloor=32\); output \([B,32,32,32]\). Với 65: \(\lfloor(65+2-3)/2+1\rfloor=33\), output không gian \(33\times33\).

**Bài 2.** \(K_{\mathrm{eff}}=2(3-1)+1=5\). \(O=\lfloor(32+4-5)/1+1\rfloor=32\). Số trọng số vẫn 3 trên mỗi cặp kênh; dilation tạo khoảng cách giữa các vị trí kernel, không thêm phần tử học được.

**Bài 3.** Weight \(=32\times16\times9=4.608\); bias \(=32\); tổng \(=4.640\). Với groups=4: weight \(=32\times(16/4)\times9=1.152\); bias 32; tổng \(=1.184\).

**Bài 4.** Depthwise \(=32\times9+32=320\); pointwise \(=64\times32+64=2.112\); tổng 2.432. Conv thường \(=64\times32\times9+64=18.496\). Latency còn phụ thuộc kernel GPU, memory access, launch overhead và mức tối ưu của backend.

**Bài 5.** Output \([B,32,28,28]\). MAC/ảnh \(=28\times28\times32\times16\times9=3.612.672\). Batch 8: 28.901.376 MACs. FLOPs xấp xỉ 7.225.344/ảnh hoặc 57.802.752/batch 8.

**Bài 6.** Flatten dimension \(=128\times14\times14=25.088\). Linear flatten: \(25.088\times10+10=250.890\) tham số. GAP + Linear: \(128\times10+10=1.290\). GAP giảm mạnh tham số và tăng tính gọn, nhưng nén thông tin không gian; vị trí chi tiết có thể quan trọng với một số tác vụ.

**Bài 7.** Số phần tử \(=4\times128\times56\times56=1.605.632\). FP32: 6.422.528 bytes \(\approx6,125\) MiB; FP16: 3.211.264 bytes \(\approx3,063\) MiB. Train còn lưu nhiều activation, gradient, weights, optimizer states, workspace và allocator overhead.

**Bài 8.** Tổng trainable parameters \(=232.202\). MACs Conv1 \(=118.013.952\), Conv2 \(=231.211.008\), Conv3 \(=115.605.504\), Linear \(=1.280\), tổng \(=464.831.744\) MAC/ảnh. Cần kiểm tra output lần lượt \([B,64,112,112]\), \([B,64,56,56]\), \([B,128,56,56]\), \([B,128,28,28]\), sau GAP \([B,128]\), Linear \([B,10]\). Tổng MACs chưa cộng đầy đủ pooling, activation, normalization và global average pooling.

</details>

## 17. Checklist khi thiết kế CNN

- [ ] Đã ghi rõ input shape và layout \([B,C,H,W]\).
- [ ] Tính riêng \(H_{\mathrm{out}}\) và \(W_{\mathrm{out}}\) bằng công thức có floor.
- [ ] Đã xét padding, stride và dilation; không dùng kernel hiệu dụng để đếm số weight.
- [ ] Đã kiểm tra groups chia hết cả input và output channels.
- [ ] Parameter count đã tính bias đúng theo cấu hình.
- [ ] Đã tách Conv thường, grouped, depthwise và pointwise.
- [ ] Đã cộng tham số của Linear/normalization nếu có, và không cộng tham số cho pooling/activation không học được.
- [ ] MACs đã ghi rõ theo một ảnh hay cả batch, cùng quy ước FLOPs.
- [ ] Đã xem kích thước activation và bộ nhớ train, không chỉ trọng số mô hình.
- [ ] Đã benchmark latency/throughput trên phần cứng, batch và precision triển khai.
- [ ] Đã đối chiếu phép tính tay với output shape và parameter count của PyTorch.

**Kết luận:** Kích thước feature map được quyết định bởi input, kernel, stride, padding và dilation; số tham số chủ yếu phụ thuộc số kênh, kernel, groups và bias; MACs phụ thuộc thêm số vị trí đầu ra và batch. Ba đại lượng này trả lời ba câu hỏi khác nhau: **tensor có hình dạng gì, mô hình lưu bao nhiêu trọng số và forward cần bao nhiêu phép tính**. Khi đánh giá CNN, cần kết hợp chúng với bộ nhớ activation và benchmark thực tế để chọn kiến trúc phù hợp cho ảnh, spectrogram âm thanh, chuỗi và các dạng dữ liệu có cấu trúc.
