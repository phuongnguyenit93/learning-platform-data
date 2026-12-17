# Grouped convolution và depthwise separable convolution

Trong convolution thông thường, mỗi bộ lọc kết hợp **toàn bộ kênh đầu vào** để tạo một kênh đầu ra. Cách kết nối dày đặc này linh hoạt nhưng có thể tốn nhiều tham số và phép tính, đặc biệt khi số kênh lớn. Hai kỹ thuật thường dùng để giảm chi phí là **grouped convolution** và **depthwise separable convolution**.

Grouped convolution chia các kênh thành nhiều nhóm độc lập; mỗi nhóm chỉ kết nối với một phần kênh đầu vào. Depthwise separable convolution đi xa hơn: trước tiên lọc không gian riêng trên từng kênh đầu vào, sau đó dùng convolution 1×1 để trộn thông tin giữa các kênh. Hai kỹ thuật đều giảm số kết nối, nhưng tạo ra cấu trúc biểu diễn khác nhau và không thể thay thế cho nhau một cách tùy tiện.

Bài học thuộc chương **Mạng tích chập** của mô-đun **AI_DEEP_LEARNING**. Nội dung giúp phân tích kiến trúc và chi phí của mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và các biểu diễn có cấu trúc, đồng thời đánh giá sự đánh đổi giữa số phép tính, bộ nhớ, khả năng biểu diễn và tốc độ thực tế.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả cách kết nối của convolution thông thường, grouped convolution và depthwise convolution.
2. Tính số tham số và số phép nhân-cộng (MACs) của từng phép tích chập.
3. Giải thích vai trò của convolution 1×1 trong việc trộn kênh sau depthwise convolution.
4. Xác định điều kiện chia nhóm hợp lệ trong PyTorch.
5. Cài đặt grouped convolution và depthwise separable convolution bằng nn.Conv2d.
6. So sánh lợi ích lý thuyết với tốc độ, bộ nhớ và chất lượng đo được trên phần cứng thật.
7. Nhận biết các giới hạn về kết nối giữa nhóm, biểu diễn đặc trưng và cách bố trí kênh.

## 2. Ôn lại convolution thông thường

Một convolution 2D nhận tensor đầu vào:

\[
X\in\mathbb R^{N\times C_{\mathrm{in}}\times H_{\mathrm{in}}\times W_{\mathrm{in}}},
\]

trong đó \(N\) là batch size, \(C_{\mathrm{in}}\) là số kênh, còn \(H,W\) là chiều cao và chiều rộng.

Bộ lọc có dạng:

\[
W\in
\mathbb R^{C_{\mathrm{out}}\times C_{\mathrm{in}}\times K_H\times K_W}.
\]

Mỗi kênh đầu ra kết hợp tất cả kênh đầu vào:

\[
Y_{n,o,h,w}
=
b_o+
\sum_{c=0}^{C_{\mathrm{in}}-1}
\sum_{i=0}^{K_H-1}
\sum_{j=0}^{K_W-1}
W_{o,c,i,j}\,
X_{n,c,h',w'},
\]

trong đó \(h',w'\) là tọa độ đầu vào tương ứng với stride, padding và dilation của phép convolution.

Với stride \(S_H,S_W\), padding \(P_H,P_W\) và dilation \(D_H,D_W\), kích thước đầu ra là:

\[
H_{\mathrm{out}}
=
\left\lfloor
\frac{H_{\mathrm{in}}+2P_H-D_H(K_H-1)-1}{S_H}+1
\right\rfloor,
\]

\[
W_{\mathrm{out}}
=
\left\lfloor
\frac{W_{\mathrm{in}}+2P_W-D_W(K_W-1)-1}{S_W}+1
\right\rfloor.
\]

### 2.1. Số tham số và MACs

Nếu có bias, số tham số là:

\[
\boxed{
P_{\mathrm{standard}}
=
C_{\mathrm{out}}C_{\mathrm{in}}K_HK_W
+C_{\mathrm{out}}
}
\]

Nếu không dùng bias, bỏ hạng \(C_{\mathrm{out}}\).

Số MACs (một phép nhân và một phép cộng được tính là một MAC) là:

\[
\boxed{
\mathrm{MACs}_{\mathrm{standard}}
=
N H_{\mathrm{out}}W_{\mathrm{out}}
C_{\mathrm{out}}C_{\mathrm{in}}K_HK_W
}
\]

Nhiều tài liệu báo FLOPs với quy ước một phép nhân và một phép cộng tương ứng khoảng 2 FLOPs; một số bộ đếm lại gọi một MAC là một FLOP. Khi so số liệu, cần ghi rõ quy ước.

## 3. Grouped convolution là gì?

Grouped convolution (tích chập theo nhóm) chia các kênh đầu vào và đầu ra thành \(G\) nhóm. Mỗi nhóm xử lý một phần kênh đầu vào và tạo ra một phần kênh đầu ra riêng.

Điều kiện cơ bản:

\[
C_{\mathrm{in}}\bmod G=0,
\qquad
C_{\mathrm{out}}\bmod G=0.
\]

Mỗi nhóm có:

\[
C_{\mathrm{in/group}}=\frac{C_{\mathrm{in}}}{G},
\qquad
C_{\mathrm{out/group}}=\frac{C_{\mathrm{out}}}{G}.
\]

Nhóm thứ \(g\) chỉ nhận các kênh đầu vào của chính nhóm đó và tạo các kênh đầu ra thuộc nhóm đó. Không có kết nối trực tiếp giữa kênh đầu vào của nhóm này với kênh đầu ra của nhóm khác trong lớp convolution ấy.

~~~text
Convolution chuẩn:
Mọi kênh đầu vào ──► mọi kênh đầu ra

Grouped convolution, G = 2:
Nhóm đầu vào 0 ──► nhóm đầu ra 0
Nhóm đầu vào 1 ──► nhóm đầu ra 1
(không có kết nối chéo giữa hai nhóm trong lớp này)
~~~

### 3.1. Công thức tham số

Mỗi kênh đầu ra chỉ kết hợp \(C_{\mathrm{in}}/G\) kênh đầu vào. Vì tổng số kênh đầu ra vẫn là \(C_{\mathrm{out}}\):

\[
\boxed{
P_{\mathrm{group}}
=
C_{\mathrm{out}}
\frac{C_{\mathrm{in}}}{G}
K_HK_W
+C_{\mathrm{out}}
}
\]

Khi so với convolution thông thường có cùng \(C_{\mathrm{in}},C_{\mathrm{out}},K_H,K_W\), và bỏ qua bias:

\[
\boxed{
\frac{P_{\mathrm{group}}}{P_{\mathrm{standard}}}
=\frac1G
}
\]

Số MACs cũng giảm xấp xỉ \(G\) lần nếu kích thước đầu ra giữ nguyên:

\[
\mathrm{MACs}_{\mathrm{group}}
=
N H_{\mathrm{out}}W_{\mathrm{out}}
C_{\mathrm{out}}\frac{C_{\mathrm{in}}}{G}K_HK_W.
\]

Đây là giảm chi phí **lý thuyết**. Thời gian thực tế không nhất thiết giảm đúng \(G\) lần vì còn phụ thuộc kernel, kích thước tensor, mức sử dụng GPU, bộ nhớ và cách thư viện triển khai grouped convolution.

### 3.2. Ví dụ tính toán

Giả sử:

- \(C_{\mathrm{in}}=64\).
- \(C_{\mathrm{out}}=128\).
- Kernel \(3\times3\).
- \(G=4\).
- Không dùng bias.

Convolution thông thường có:

\[
P_{\mathrm{standard}}
=128\times64\times3\times3
=73\,728.
\]

Grouped convolution có:

\[
P_{\mathrm{group}}
=128\times\frac{64}{4}\times3\times3
=18\,432.
\]

Số tham số giảm đúng 4 lần trong trường hợp này. Mỗi nhóm nhận 16 kênh và tạo 32 kênh đầu ra.

### 3.3. Ví dụ PyTorch

nn.Conv2d hỗ trợ grouped convolution thông qua đối số groups:

~~~python
import torch
import torch.nn as nn

conv_grouped = nn.Conv2d(
    in_channels=64,
    out_channels=128,
    kernel_size=3,
    stride=1,
    padding=1,
    groups=4,
    bias=False,
)

x = torch.randn(8, 64, 32, 32)
y = conv_grouped(x)

print("input:", x.shape)
print("output:", y.shape)
print("weight:", conv_grouped.weight.shape)
print("parameters:", sum(p.numel() for p in conv_grouped.parameters()))
~~~

Kết quả shape dự kiến:

~~~text
input:  torch.Size([8, 64, 32, 32])
output: torch.Size([8, 128, 32, 32])
weight: torch.Size([128, 16, 3, 3])
parameters: 18432
~~~

Tensor trọng số có shape:

\[
(C_{\mathrm{out}}, C_{\mathrm{in}}/G, K_H,K_W).
\]

Nếu in_channels hoặc out_channels không chia hết cho groups, PyTorch sẽ báo lỗi vì không thể phân chia đều các nhóm.

## 4. Depthwise convolution

Depthwise convolution là trường hợp đặc biệt của grouped convolution, trong đó:

\[
\boxed{G=C_{\mathrm{in}}}
\]

Mỗi nhóm chỉ nhận **một kênh đầu vào**. Nếu mỗi kênh tạo đúng một kênh đầu ra, ta có:

\[
C_{\mathrm{out}}=C_{\mathrm{in}}.
\]

Mỗi kênh được lọc không gian độc lập. Lớp này không trực tiếp trộn thông tin giữa các kênh khác nhau.

### 4.1. Depth multiplier

Một số kiến trúc cho phép mỗi kênh đầu vào sinh ra nhiều kênh đầu ra. Gọi \(m\) là depth multiplier:

\[
C_{\mathrm{out}}=mC_{\mathrm{in}},
\qquad G=C_{\mathrm{in}}.
\]

Mỗi nhóm có một kênh đầu vào và \(m\) bộ lọc không gian. Trong PyTorch, có thể biểu diễn bằng out_channels=Cin*m và groups=Cin.

Số tham số của depthwise convolution (không bias):

\[
\boxed{
P_{\mathrm{depthwise}}
=
C_{\mathrm{in}}mK_HK_W
}
\]

Số MACs:

\[
\boxed{
\mathrm{MACs}_{\mathrm{depthwise}}
=
N H_{\mathrm{out}}W_{\mathrm{out}}
C_{\mathrm{in}}mK_HK_W
}
\]

### 4.2. Depthwise không trộn kênh

Điểm quan trọng của depthwise convolution là mỗi kênh được xử lý độc lập. Ví dụ, một feature map có 64 kênh sẽ có 64 nhóm, mỗi nhóm lọc không gian trên một kênh. Thông tin giữa kênh 1 và kênh 2 không được cộng/trộn trực tiếp ở lớp depthwise này.

Điều đó giảm đáng kể số tham số, nhưng cũng giới hạn tương tác liên kênh. Vì vậy, kiến trúc depthwise separable thường thêm một lớp pointwise để thực hiện việc trộn kênh.

## 5. Pointwise convolution: trộn thông tin giữa các kênh

Pointwise convolution là convolution có kernel \(1\times1\):

\[
K_H=K_W=1.
\]

Với đầu vào có \(C_{\mathrm{in}}\) kênh và đầu ra \(C_{\mathrm{out}}\) kênh, mỗi vị trí không gian được biến đổi bằng một phép chiếu tuyến tính giữa các kênh:

\[
Y_{n,o,h,w}
=
b_o+\sum_{c=0}^{C_{\mathrm{in}}-1}
W_{o,c}X_{n,c,h,w}.
\]

Pointwise convolution không tổng hợp vùng lân cận không gian, nhưng **kết hợp các kênh tại từng vị trí**.

Số tham số không bias:

\[
\boxed{P_{\mathrm{pointwise}}=C_{\mathrm{in}}C_{\mathrm{out}}}
\]

Số MACs:

\[
\boxed{
\mathrm{MACs}_{\mathrm{pointwise}}
=
NHW C_{\mathrm{in}}C_{\mathrm{out}}
}
\]

## 6. Depthwise separable convolution

Depthwise separable convolution (tích chập phân tách theo chiều sâu) tách convolution thành hai bước:

1. **Depthwise convolution:** lọc không gian độc lập trên từng kênh đầu vào.
2. **Pointwise convolution:** dùng kernel \(1\times1\) để kết hợp các kênh depthwise thành số kênh đầu ra mong muốn.

Nếu depth multiplier là \(m\), số kênh trung gian là \(mC_{\mathrm{in}}\).

~~~text
Input: N × Cin × H × W
          │
          ▼
Depthwise convolution
groups = Cin
kernel = Kh × Kw
output channels = m × Cin
          │
          ▼
Pointwise convolution
kernel = 1 × 1
mix channels: m × Cin → Cout
          │
          ▼
Output: N × Cout × H' × W'
~~~

Hai bước có thể có BatchNorm và activation giữa hoặc sau mỗi lớp tùy kiến trúc. Cần ghi rõ vị trí activation vì nó làm thay đổi hàm biến đổi mà mạng thực hiện.

### 6.1. Số tham số

Bỏ qua bias:

\[
P_{\mathrm{DW}}
=C_{\mathrm{in}}mK_HK_W,
\]

\[
P_{\mathrm{PW}}
=mC_{\mathrm{in}}C_{\mathrm{out}}.
\]

Tổng:

\[
\boxed{
P_{\mathrm{DS}}
=
C_{\mathrm{in}}mK_HK_W
+
mC_{\mathrm{in}}C_{\mathrm{out}}
}
\]

Convolution thông thường cùng số kênh vào/ra có:

\[
P_{\mathrm{standard}}
=C_{\mathrm{in}}C_{\mathrm{out}}K_HK_W.
\]

Tỷ lệ tham số:

\[
\boxed{
\frac{P_{\mathrm{DS}}}{P_{\mathrm{standard}}}
=
\frac{m}{C_{\mathrm{out}}}
+
\frac{m}{K_HK_W}
}
\]

Với depth multiplier \(m=1\):

\[
\boxed{
\frac{P_{\mathrm{DS}}}{P_{\mathrm{standard}}}
=
\frac{1}{C_{\mathrm{out}}}
+
\frac{1}{K_HK_W}
}
\]

Tỷ lệ này bỏ qua bias và các lớp BatchNorm/activation. Nếu \(C_{\mathrm{out}}\) lớn và kernel có kích thước lớn hơn \(1\times1\), số tham số có thể giảm đáng kể.

### 6.2. Số MACs

Giả sử depthwise và pointwise có cùng kích thước đầu ra không gian \(H_{\mathrm{out}}\times W_{\mathrm{out}}\). Khi đó:

\[
\mathrm{MACs}_{\mathrm{DS}}
=
NH_{\mathrm{out}}W_{\mathrm{out}}
\left(
C_{\mathrm{in}}mK_HK_W
+
mC_{\mathrm{in}}C_{\mathrm{out}}
\right).
\]

So với convolution chuẩn, tỷ lệ MACs cũng bằng tỷ lệ tham số trong các điều kiện trên.

**Cần chú ý:** nếu stride được đặt ở depthwise convolution, kích thước không gian đầu ra sẽ giảm trước pointwise. Nếu có padding/dilation khác nhau, cần tính lại kích thước tensor từng bước thay vì dùng cùng \(H,W\) một cách máy móc.

### 6.3. Ví dụ số cụ thể

Giả sử:

- \(C_{\mathrm{in}}=64\).
- \(C_{\mathrm{out}}=128\).
- Kernel depthwise \(3\times3\).
- Depth multiplier \(m=1\).
- Không bias.

Convolution chuẩn:

\[
P_{\mathrm{standard}}
=64\times128\times9
=73\,728.
\]

Depthwise:

\[
P_{\mathrm{DW}}=64\times9=576.
\]

Pointwise:

\[
P_{\mathrm{PW}}=64\times128=8\,192.
\]

Tổng depthwise separable:

\[
P_{\mathrm{DS}}=576+8\,192=8\,768.
\]

Tỷ lệ:

\[
\frac{8\,768}{73\,728}\approx0.1189.
\]

Như vậy, cấu hình ví dụ dùng khoảng 11,9% số tham số của convolution chuẩn, tức giảm khoảng 8,4 lần. Đây là phép tính cho riêng hai phép convolution, chưa tính normalization, activation và chi phí thực thi.

### 6.4. Ví dụ PyTorch

~~~python
import torch
import torch.nn as nn

class DepthwiseSeparableConv2d(nn.Module):
    def __init__(
        self,
        in_channels,
        out_channels,
        kernel_size=3,
        stride=1,
        padding=1,
        depth_multiplier=1,
        bias=False,
    ):
        super().__init__()
        if depth_multiplier < 1:
            raise ValueError("depth_multiplier phải >= 1")

        middle_channels = in_channels * depth_multiplier

        self.depthwise = nn.Conv2d(
            in_channels=in_channels,
            out_channels=middle_channels,
            kernel_size=kernel_size,
            stride=stride,
            padding=padding,
            groups=in_channels,
            bias=bias,
        )
        self.pointwise = nn.Conv2d(
            in_channels=middle_channels,
            out_channels=out_channels,
            kernel_size=1,
            bias=bias,
        )

    def forward(self, x):
        x = self.depthwise(x)
        x = self.pointwise(x)
        return x


layer = DepthwiseSeparableConv2d(
    in_channels=64,
    out_channels=128,
    kernel_size=3,
    padding=1,
)

x = torch.randn(8, 64, 32, 32)
y = layer(x)

print("output:", y.shape)
print(
    "parameters:",
    sum(p.numel() for p in layer.parameters())
)
~~~

Với bias=False, kernel_size=3, padding=1, stride=1, depth_multiplier=1, số tham số của hai lớp convolution là 8.768 và output có shape (8, 128, 32, 32).

## 7. Grouped convolution và depthwise separable convolution khác nhau ra sao?

Cả hai đều giảm số kết nối so với convolution chuẩn, nhưng cách tổ chức thông tin khác nhau:

| Tiêu chí | Grouped convolution | Depthwise separable convolution |
|---|---|---|
| Phân nhóm | Chia kênh thành \(G\) nhóm | Depthwise có \(G=C_{\mathrm{in}}\) |
| Kết nối trong depthwise | Mỗi nhóm có \(C_{\mathrm{in}}/G\) kênh vào | Mỗi nhóm có một kênh vào |
| Trộn kênh | Chỉ trong từng nhóm ở lớp grouped | Pointwise convolution trộn các kênh |
| Kernel không gian | Có thể là \(3\times3\), \(5\times5\), ... | Depthwise dùng kernel không gian; pointwise dùng \(1\times1\) |
| Chi phí | Xấp xỉ giảm \(G\) lần so với conv chuẩn | Có depthwise + pointwise, thường giảm mạnh khi nhiều kênh |
| Hạn chế | Thiếu kết nối trực tiếp giữa các nhóm | Depthwise riêng lẻ không trộn kênh; phụ thuộc pointwise |
| Ứng dụng | ResNeXt, các kiến trúc chia nhóm, một số khối CNN | MobileNet, Xception và các mạng gọn nhẹ |

### 7.1. Grouped convolution không tự động trộn mọi nhóm

Giả sử \(G=4\), các nhóm đầu vào là:

- Nhóm 0: kênh 0–15.
- Nhóm 1: kênh 16–31.
- Nhóm 2: kênh 32–47.
- Nhóm 3: kênh 48–63.

Các kênh đầu ra thuộc nhóm 0 chỉ phụ thuộc kênh đầu vào 0–15. Nếu lớp tiếp theo tiếp tục dùng cùng cách chia nhóm và không có phép trộn, các nhóm có thể giữ sự tách biệt qua nhiều lớp.

Có thể chèn một convolution \(1\times1\) không chia nhóm hoặc một phép hoán vị kênh để tăng tương tác giữa các nhóm.

### 7.2. Channel shuffle

Channel shuffle hoán vị thứ tự kênh để các kênh vốn thuộc các nhóm khác nhau được phân phối lại trước grouped convolution tiếp theo. Ý tưởng này được sử dụng trong họ kiến trúc ShuffleNet.

Ví dụ, với 8 kênh và 2 nhóm, sau khi reshape thành (N, groups, channels_per_group, H, W), ta hoán đổi hai trục nhóm và kênh trong nhóm rồi flatten lại.

~~~python
import torch

def channel_shuffle(x, groups):
    # x: (N, C, H, W), C phải chia hết cho groups.
    n, c, h, w = x.shape
    if c % groups != 0:
        raise ValueError("Số kênh phải chia hết cho groups")

    channels_per_group = c // groups
    x = x.reshape(n, groups, channels_per_group, h, w)
    x = x.transpose(1, 2).contiguous()
    return x.reshape(n, c, h, w)


x = torch.arange(1 * 8 * 1 * 1).reshape(1, 8, 1, 1)
print(channel_shuffle(x, groups=2).flatten())
~~~

Channel shuffle không tự học tham số và không thực hiện phép cộng có trọng số. Nó chỉ thay đổi cách gán kênh vào các nhóm ở lớp tiếp theo. Nếu kiến trúc đã có một lớp pointwise convolution đầy đủ, lớp đó có thể thực hiện trộn kênh theo cách học được.

## 8. Vai trò trong các kiến trúc CNN

### 8.1. ResNeXt và cardinality

ResNeXt sử dụng các nhánh hoặc phép biến đổi theo nhóm, trong đó **cardinality** là số nhóm/nhánh song song trong một khối. Ý tưởng là tăng số đường biến đổi song song thay vì chỉ tăng chiều sâu hoặc chiều rộng.

Grouped convolution trong các khối ResNeXt giúp giảm số kết nối của từng phép biến đổi so với convolution dày đặc cùng số kênh. Sau đó, kiến trúc tổng hợp đầu ra của các nhánh và kết hợp với đường residual.

Cardinality không đơn giản đồng nghĩa với depth multiplier. Cardinality nói về số nhóm/nhánh độc lập; depth multiplier nói về số kênh đầu ra mà mỗi kênh đầu vào tạo ra trong depthwise convolution.

### 8.2. MobileNet

MobileNet v1 sử dụng depthwise separable convolution để giảm chi phí so với convolution chuẩn. Một khối cơ bản thường có:

1. Depthwise convolution.
2. BatchNorm.
3. ReLU.
4. Pointwise convolution.
5. BatchNorm.
6. ReLU.

MobileNet còn có các hệ số width multiplier và resolution multiplier để điều chỉnh số kênh và kích thước đầu vào, tạo các biến thể có chi phí khác nhau.

### 8.3. Xception

Xception phát triển ý tưởng depthwise separable convolution, xem việc tách xử lý không gian và xử lý kênh như một cấu trúc quan trọng của mạng. Cách sắp xếp activation, residual connection và các block cụ thể có thể khác MobileNet.

Không nên đồng nhất mọi kiến trúc dùng depthwise separable convolution: **thứ tự depthwise/pointwise, activation, normalization, residual và cách scale kênh** đều ảnh hưởng kết quả.

### 8.4. ShuffleNet

ShuffleNet kết hợp grouped pointwise convolution với channel shuffle để giảm chi phí trộn kênh nhưng vẫn cho thông tin đi qua các nhóm ở những lớp kế tiếp. Nếu chỉ xếp các grouped convolution mà không có cơ chế trộn nhóm, biểu diễn có thể bị chia thành các nhánh độc lập quá lâu.

## 9. Cài đặt một block CNN gọn nhẹ

Ví dụ sau kết hợp depthwise separable convolution, BatchNorm và ReLU6. stride=2 ở depthwise làm giảm kích thước không gian; pointwise giữ nguyên kích thước đã giảm và thay đổi số kênh.

~~~python
import torch
import torch.nn as nn


class ConvBNReLU(nn.Sequential):
    def __init__(self, in_channels, out_channels, kernel_size,
                 stride=1, groups=1):
        padding = kernel_size // 2
        super().__init__(
            nn.Conv2d(
                in_channels,
                out_channels,
                kernel_size=kernel_size,
                stride=stride,
                padding=padding,
                groups=groups,
                bias=False,
            ),
            nn.BatchNorm2d(out_channels),
            nn.ReLU6(inplace=True),
        )


class DSConvBlock(nn.Module):
    def __init__(self, in_channels, out_channels, stride=1):
        super().__init__()
        self.depthwise = ConvBNReLU(
            in_channels,
            in_channels,
            kernel_size=3,
            stride=stride,
            groups=in_channels,
        )
        self.pointwise = ConvBNReLU(
            in_channels,
            out_channels,
            kernel_size=1,
            stride=1,
            groups=1,
        )

    def forward(self, x):
        return self.pointwise(self.depthwise(x))


block = DSConvBlock(32, 64, stride=2)
x = torch.randn(4, 32, 64, 64)
y = block(x)

print(y.shape)  # (4, 64, 32, 32)
~~~

Trong block này:

- Depthwise giữ số kênh ở 32, mỗi kênh được lọc không gian riêng.
- Stride 2 giảm chiều cao và chiều rộng từ 64 xuống 32.
- Pointwise chuyển 32 kênh thành 64 kênh.
- BatchNorm và ReLU6 được áp dụng sau từng convolution.

Nếu cần một biến thể linear ở cuối block, có thể bỏ activation sau pointwise tùy kiến trúc. Không nên tự thêm hoặc bỏ activation giữa các lớp khi so sánh vì việc đó làm thay đổi hàm biểu diễn.

## 10. Tính chi phí bằng một hàm nhỏ

Có thể dùng hàm sau để ước lượng số tham số convolution không bias và MACs cho trường hợp stride/padding đã cho kích thước đầu ra:

~~~python
def conv_cost(cin, cout, kh, kw, hout, wout, batch=1, groups=1):
    if cin % groups != 0 or cout % groups != 0:
        raise ValueError("cin và cout phải chia hết cho groups")

    params = cout * (cin // groups) * kh * kw
    macs = batch * hout * wout * params
    return params, macs


def depthwise_separable_cost(
    cin, cout, kh, kw, hout, wout, batch=1, multiplier=1
):
    middle = cin * multiplier
    dw_params = middle * kh * kw
    pw_params = middle * cout

    dw_macs = batch * hout * wout * dw_params
    pw_macs = batch * hout * wout * pw_params

    return {
        "depthwise_params": dw_params,
        "pointwise_params": pw_params,
        "total_params": dw_params + pw_params,
        "depthwise_macs": dw_macs,
        "pointwise_macs": pw_macs,
        "total_macs": dw_macs + pw_macs,
    }


cin, cout = 64, 128
kh = kw = 3
hout = wout = 32

standard_params, standard_macs = conv_cost(
    cin, cout, kh, kw, hout, wout, batch=8
)
ds = depthwise_separable_cost(
    cin, cout, kh, kw, hout, wout, batch=8
)

print("standard params:", standard_params)
print("depthwise separable:", ds)
print("parameter ratio:", ds["total_params"] / standard_params)
print("MAC ratio:", ds["total_macs"] / standard_macs)
~~~

Với giả định không bias và cùng kích thước đầu ra không gian, tỷ lệ MACs sẽ trùng tỷ lệ tham số. Hàm này **không** tính BatchNorm, activation, memory movement, padding overhead, kernel launch hoặc các phép toán phụ.

## 11. Vì sao ít MACs hơn chưa chắc chạy nhanh hơn?

Giảm phép tính lý thuyết không đảm bảo latency giảm tương ứng. Depthwise convolution có thể bị giới hạn bởi băng thông bộ nhớ và chi phí đọc/ghi tensor thay vì số phép nhân. Trên một số GPU, kernel depthwise nhỏ hoặc nhóm quá nhiều có thể không tận dụng tốt các đơn vị tính toán.

Những yếu tố ảnh hưởng tốc độ thực tế:

- Kích thước batch và feature map.
- Số kênh, kernel size và số nhóm.
- Layout tensor (NCHW hay NHWC/channels-last).
- Precision (FP32, FP16, BF16).
- Kernel tối ưu của framework và backend.
- Chi phí launch kernel và số lần ghi/đọc tensor trung gian.
- Bộ nhớ cache, băng thông và mức sử dụng GPU.
- Hợp nhất operator (operator fusion) trong compiler/runtime.

Vì vậy, khi lựa chọn kiến trúc, cần đo **latency, throughput, peak memory và chất lượng mô hình** trên phần cứng mục tiêu. Không dùng tỷ lệ MACs làm đại diện duy nhất cho tốc độ.

### 11.1. Benchmark tối thiểu trong PyTorch

Ví dụ sau đo thời gian trung bình của hai lớp convolution với cùng input. Trên CUDA cần đồng bộ trước khi đọc thời gian vì GPU thực thi bất đồng bộ.

~~~python
import time
import torch
import torch.nn as nn


def benchmark(module, x, warmup=30, iterations=100):
    module.eval()
    with torch.no_grad():
        for _ in range(warmup):
            module(x)

        if x.is_cuda:
            torch.cuda.synchronize(x.device)

        started = time.perf_counter()
        for _ in range(iterations):
            module(x)

        if x.is_cuda:
            torch.cuda.synchronize(x.device)

    return (time.perf_counter() - started) / iterations


device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
x = torch.randn(32, 64, 56, 56, device=device)

standard = nn.Conv2d(64, 128, 3, padding=1, bias=False).to(device)

separable = nn.Sequential(
    nn.Conv2d(64, 64, 3, padding=1, groups=64, bias=False),
    nn.Conv2d(64, 128, 1, bias=False),
).to(device)

print("device:", device)
print("standard seconds:", benchmark(standard, x))
print("separable seconds:", benchmark(separable, x))
~~~

Đây là benchmark minh họa cho inference forward, chưa đo backward hoặc huấn luyện. Để so sánh đáng tin cậy, nên:

1. Chạy nhiều lần và báo median/mean cùng độ phân tán.
2. Giữ cùng thiết bị, precision, batch và input shape.
3. Warm-up trước khi đo.
4. Đo cả forward và forward+backward nếu mục tiêu là training.
5. Kiểm tra output shape và chất lượng tương ứng.
6. Ghi phiên bản PyTorch, CUDA, driver và cấu hình thiết bị.

Không dùng kết quả một lần chạy trên một máy để kết luận kiến trúc nào luôn nhanh hơn.

## 12. Lợi ích và giới hạn về biểu diễn

### 12.1. Lợi ích

- **Giảm tham số:** đặc biệt khi \(C_{\mathrm{in}},C_{\mathrm{out}}\) lớn.
- **Giảm MACs:** giúp xây dựng mạng gọn nhẹ về mặt tính toán lý thuyết.
- **Tăng khả năng scale:** dễ thiết kế các biến thể theo số kênh hoặc độ phân giải.
- **Tách vai trò:** depthwise học bộ lọc không gian theo kênh; pointwise học cách kết hợp kênh.
- **Phù hợp thiết bị hạn chế:** có thể giảm kích thước mô hình và chi phí lưu trữ.

### 12.2. Giới hạn

- **Giảm tương tác kênh trong một lớp:** depthwise riêng lẻ không trộn kênh.
- **Grouped conv hạn chế kết nối:** các nhóm độc lập cho đến khi có phép trộn phù hợp.
- **Có thể giảm năng lực biểu diễn:** với cùng số tầng/kênh, mô hình tách nhóm có thể không biểu diễn mọi phép biến đổi như convolution dày đặc.
- **Tốc độ phụ thuộc phần cứng:** số MACs thấp không bảo đảm latency thấp.
- **Cần thiết kế block hợp lý:** normalization, activation, residual và channel shuffle ảnh hưởng hiệu quả.

### 12.3. Không phải phép tách luôn tương đương convolution chuẩn

Depthwise separable convolution là một cấu trúc có ràng buộc. Một convolution chuẩn có thể kết hợp không gian và kênh trong cùng phép tuyến tính. Depthwise + pointwise giới hạn cách các bộ lọc không gian tương tác với các kênh đầu vào trước bước trộn kênh.

Vì vậy, depthwise separable convolution **không nói chung tương đương chính xác** một convolution dày đặc với cùng kernel và số kênh. Mạng có thể bù đắp bằng nhiều block, nonlinearities, residual và số kênh thích hợp, nhưng phải đánh giá thực nghiệm.

## 13. Ứng dụng ngoài ảnh

Mặc dù thường được giới thiệu trong CNN cho ảnh, các ý tưởng nhóm kênh và depthwise separable có thể xuất hiện trong các dữ liệu có trục kênh/đặc trưng và trục không gian hoặc thời gian.

| Miền | Trục được lọc | Cách áp dụng |
|---|---|---|
| Ảnh | Hai chiều không gian \(H,W\) | Depthwise \(K\times K\), pointwise \(1\times1\) |
| Âm thanh dạng spectrogram | Thời gian và tần số | Depthwise 2D trên các kênh spectrogram, pointwise trộn feature |
| Âm thanh dạng waveform | Trục thời gian | Depthwise 1D theo kênh, pointwise 1D trộn kênh |
| Văn bản | Trục token | Convolution 1D trên embedding/channel, tùy kiến trúc |
| Chuỗi thời gian đa biến | Trục thời gian | Lọc độc lập từng biến rồi trộn biến bằng pointwise |
| Đồ thị | Không có lưới không gian đều nói chung | Không thể áp dụng Conv2d depthwise trực tiếp nếu không có cách biểu diễn lưới; cần xem xét graph convolution/message passing |

Đối với chuỗi thời gian đa biến, depthwise Conv1d có thể lọc từng biến độc lập theo thời gian; pointwise Conv1d có thể trộn các biến tại từng thời điểm. Nhưng nếu các biến có quan hệ phụ thuộc mạnh, việc chỉ trộn ở một số điểm có thể chưa đủ. Cần so với convolution chuẩn, attention hoặc kiến trúc phù hợp khác.

Với đồ thị, cạnh và lân cận không tạo thành lưới đều. Không nên gọi một phép xử lý từng node/feature là depthwise convolution nếu không định nghĩa rõ phép tích chập và cấu trúc nhóm.

## 14. Những sai lầm thường gặp

**“Grouped convolution chỉ là convolution có ít kênh hơn.”** Không hẳn. Nó vẫn có tổng số kênh vào/ra như đã định, nhưng giới hạn kết nối giữa các nhóm.

**“groups lớn hơn luôn tốt hơn.”** Tăng số nhóm giảm tham số nhưng cũng giảm giao tiếp giữa kênh. Cần kiểm tra chất lượng và tốc độ.

**“Depthwise convolution tự trộn tất cả feature channels.”** Không. Mỗi nhóm xử lý riêng một kênh đầu vào; việc trộn thường đến từ pointwise convolution.

**“Depthwise separable chỉ là thay kernel 3×3 bằng kernel 1×1.”** Không. Nó gồm một phép depthwise có kernel không gian và một phép pointwise 1×1.

**“Depthwise separable luôn nhanh hơn convolution chuẩn.”** Không bảo đảm. Kernel depthwise có thể không hiệu quả trên một số thiết bị/backend; phải benchmark.

**“Số tham số giảm 8 lần nghĩa là mô hình sẽ nhanh hơn 8 lần.”** Không. Thời gian còn phụ thuộc bộ nhớ, kernel launch, batch, layout và phần cứng.

**“Grouped convolution không cần trộn nhóm.”** Nếu các lớp tiếp tục giữ cùng partition, các nhóm có thể ít tương tác. Có thể cần pointwise dense hoặc channel shuffle.

**“Depth multiplier là số nhóm.”** Không. Số nhóm depthwise thường bằng \(C_{\mathrm{in}}\); depth multiplier là số kênh đầu ra trên mỗi nhóm.

**“Có thể đặt groups tùy ý.”** in_channels và out_channels đều phải chia hết cho groups trong nn.Conv2d.

**“Depthwise separable tương đương toán học với convolution chuẩn.”** Không nói chung. Nó áp đặt cấu trúc phân tách và có thể giảm năng lực biểu diễn trong cùng cấu hình.

## 15. Bài tập tự kiểm tra

### Bài 1. Tính grouped convolution

Một lớp convolution có:

- \(C_{\mathrm{in}}=96\).
- \(C_{\mathrm{out}}=192\).
- Kernel \(3\times3\).
- groups=6.
- Không bias.

Hãy tính số kênh vào/ra mỗi nhóm, số tham số và tỷ lệ so với convolution chuẩn cùng kích thước.

### Bài 2. Depthwise convolution

Một tensor có 48 kênh đầu vào. Dùng depthwise convolution với kernel \(5\times5\), depth multiplier \(m=2\), không bias.

1. groups bằng bao nhiêu?
2. Số kênh đầu ra là bao nhiêu?
3. Số tham số là bao nhiêu?

### Bài 3. Depthwise separable so với convolution chuẩn

Cho \(C_{\mathrm{in}}=32\), \(C_{\mathrm{out}}=64\), kernel \(3\times3\), \(m=1\), không bias.

1. Tính số tham số convolution chuẩn.
2. Tính số tham số depthwise và pointwise.
3. Tính tỷ lệ tham số và hệ số giảm gần đúng.

### Bài 4. Lý do cần pointwise convolution

Một mô hình chỉ dùng depthwise convolution cho tensor 64 kênh, sau đó đưa thẳng vào classifier. Giải thích vì sao khả năng tương tác giữa các kênh bị hạn chế. Pointwise convolution giải quyết vấn đề gì?

### Bài 5. Channel shuffle

Có 8 kênh chia thành 2 nhóm. Giải thích channel shuffle làm thay đổi việc phân phối kênh giữa các nhóm kế tiếp như thế nào. Vì sao phép hoán vị này không tạo thêm tham số học được?

### Bài 6. Chọn kiến trúc cho thiết bị di động

Một mạng ảnh cần giảm kích thước mô hình và năng lượng nhưng vẫn giữ accuracy. Đề xuất cách thử grouped convolution hoặc depthwise separable convolution, các metric cần đo và những yếu tố phải giữ cố định khi so sánh.

### Gợi ý tự đối chiếu

**Bài 1.**

Mỗi nhóm có \(96/6=16\) kênh vào và \(192/6=32\) kênh ra.

\[
P=192\times16\times3\times3=27\,648.
\]

Convolution chuẩn có \(192\times96\times9=165\,888\) tham số. Tỷ lệ bằng \(1/6\).

**Bài 2.**

- groups = 48.
- out_channels = 48 × 2 = 96.
- Số tham số \(=48\times2\times5\times5=2\,400\).

**Bài 3.**

Convolution chuẩn:

\[
32\times64\times9=18\,432.
\]

Depthwise:

\[
32\times9=288.
\]

Pointwise:

\[
32\times64=2\,048.
\]

Tổng là \(2\,336\), tỷ lệ:

\[
\frac{2\,336}{18\,432}\approx0.1267.
\]

Depthwise separable dùng khoảng 12,7% tham số, giảm xấp xỉ 7,9 lần.

**Bài 4.**

Depthwise lọc từng kênh độc lập nên không học phép kết hợp tuyến tính giữa các kênh. Pointwise 1×1 tạo phép chiếu có trọng số từ các kênh đầu vào sang kênh đầu ra tại mỗi vị trí không gian, giúp mô hình trộn thông tin liên kênh.

**Bài 5.**

Channel shuffle reshape kênh thành trục nhóm và kênh trong nhóm, hoán đổi hai trục rồi flatten. Vì chỉ đổi thứ tự phần tử tensor theo một quy tắc cố định, nó không có trọng số cần học.

**Bài 6.**

Xây baseline convolution chuẩn và biến thể dùng depthwise separable/grouped convolution. Giữ cùng dữ liệu, split, input resolution, preprocessing, seed, ngân sách tuning và tiêu chí chọn checkpoint. Đo accuracy/F1, latency trên thiết bị mục tiêu, throughput, peak RAM/VRAM, số tham số, MACs và năng lượng nếu có công cụ đo. Lặp nhiều seed và kiểm tra trade-off thay vì chỉ so số tham số.

## 16. Checklist khi thiết kế lớp convolution gọn nhẹ

- **Xác định đúng trục:** đâu là channel, đâu là trục không gian/thời gian?
- **Kiểm tra divisibility:** Cin % groups == 0 và Cout % groups == 0.
- **Tính chi phí:** tham số, MACs và kích thước feature map trung gian.
- **Hiểu đường trộn kênh:** grouped conv có cần pointwise dense hoặc channel shuffle không?
- **Chọn depth multiplier có chủ đích:** tăng multiplier làm tăng kênh trung gian, tham số và MACs.
- **Thiết kế activation/normalization:** ghi rõ vị trí BatchNorm, ReLU/ReLU6 và residual.
- **Kiểm tra shape:** stride, padding, dilation và kích thước đầu ra của từng lớp.
- **Benchmark trên phần cứng mục tiêu:** cùng batch, precision, layout và warm-up.
- **Đánh giá chất lượng:** accuracy, F1, IoU hoặc metric đúng với nhiệm vụ.
- **Báo cáo trade-off:** tham số, MACs, latency, memory và chất lượng.

**Ghi nhớ:** grouped convolution giảm kết nối bằng cách chia kênh thành các nhóm; depthwise separable convolution lọc không gian từng kênh rồi dùng pointwise convolution để trộn kênh. Cả hai có thể giảm chi phí lý thuyết, nhưng tạo ra ràng buộc biểu diễn và hiệu năng phụ thuộc phần cứng. Hãy tính toán trước, cài đặt đúng cấu trúc và đo chất lượng lẫn tốc độ trên môi trường mục tiêu trước khi lựa chọn.

