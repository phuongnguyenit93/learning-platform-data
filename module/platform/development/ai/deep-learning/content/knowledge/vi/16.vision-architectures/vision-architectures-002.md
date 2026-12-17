# Residual learning và kiến trúc ResNet

> **Học phần:** AI_DEEP_LEARNING  
> **Chương:** Kiến trúc thị giác  
> **Phạm vi:** Thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; bài học này tập trung vào mạng thị giác tích chập và cách đánh giá kiến trúc bằng thực nghiệm.

Khi tăng số tầng của một mạng tích chập, ta kỳ vọng mô hình biểu diễn được đặc trưng phức tạp hơn. Tuy nhiên, mạng sâu hơn không phải lúc nào cũng dễ tối ưu hơn. Trong một số thí nghiệm, mạng sâu hơn có **training error cao hơn** mạng nông hơn dù nó có nhiều tham số và năng lực biểu diễn lớn hơn. Hiện tượng này được gọi là *degradation problem* (vấn đề suy giảm khi tăng độ sâu), cần phân biệt với overfitting.

**Residual learning** giải quyết một phần khó khăn tối ưu bằng cách để các khối học phần dư so với đầu vào. Thay vì học trực tiếp ánh xạ \(H(x)\), khối residual học \(F(x)=H(x)-x\), rồi cộng đầu vào vào đầu ra:

\[
\boxed{y=F(x)+x.}
\]

Kết nối tắt (*shortcut/skip connection*) tạo đường truyền trực tiếp qua khối. Ý tưởng này là nền tảng của **Residual Network (ResNet)**, một họ kiến trúc CNN sâu được giới thiệu trong công trình *Deep Residual Learning for Image Recognition*.

Sau bài này, người học có thể:

1. Giải thích residual mapping và vai trò của identity shortcut.
2. Phân biệt residual block, projection shortcut, BasicBlock và Bottleneck.
3. Đọc cấu hình ResNet-18/34/50/101/152 và tính kích thước tensor qua từng stage.
4. Hiểu gradient đi qua đường residual, cũng như giới hạn của cách giải thích “skip connection giải quyết vanishing gradient”.
5. Cài đặt một residual block bằng PyTorch, sử dụng mô hình pretrained và thiết kế ablation công bằng.
6. Đánh giá trade-off giữa accuracy, độ sâu, tham số, FLOPs, bộ nhớ và độ trễ.

## 1. Từ CNN tuần tự đến vấn đề suy giảm khi tăng độ sâu

### 1.1. Mạng tích chập tuần tự

Một CNN cơ bản gồm các phép tích chập, chuẩn hóa, kích hoạt và pooling. Với đầu vào \(x\), một tầng hoặc nhóm tầng học ánh xạ:

\[
h_{l+1}=\sigma(W_l*h_l+b_l),
\]

trong đó \(W_l\) là kernel, dấu \(*\) biểu diễn convolution và \(\sigma\) là hàm kích hoạt như ReLU.

Khi xếp nhiều tầng, mạng tạo biểu diễn phân cấp: tầng đầu học cạnh/texture, tầng giữa học bộ phận, tầng sâu kết hợp đặc trưng thành biểu diễn ngữ nghĩa. Nhưng việc tối ưu một chuỗi rất dài các phép biến đổi có thể khó; tín hiệu gradient và phân phối activation phải đi qua nhiều tầng.

### 1.2. Vanishing/exploding gradient và degradation problem là hai khái niệm khác nhau

**Vanishing gradient** là hiện tượng gradient truyền ngược giảm rất nhỏ qua nhiều tầng; **exploding gradient** là gradient tăng quá lớn. Chúng liên quan đến tích các Jacobian và có thể làm quá trình học bất ổn hoặc rất chậm.

**Degradation problem** mô tả quan sát thực nghiệm khác: khi tăng độ sâu, training error của mạng sâu hơn có thể cao hơn mạng nông hơn. Điều này không đơn thuần là overfitting, bởi overfitting thường biểu hiện train error thấp nhưng validation error cao; còn degradation có thể đã xuất hiện ngay trên train.

Nếu một mạng sâu có thể biểu diễn lời giải của mạng nông bằng cách thêm các tầng đồng nhất, về lý thuyết ta mong đợi nó ít nhất có thể đạt nghiệm tương đương. Nhưng tối ưu hóa một ánh xạ đồng nhất qua nhiều tầng phi tuyến không nhất thiết dễ học. Residual formulation làm cho lời giải gần identity trở nên dễ biểu diễn hơn: nếu không cần biến đổi thêm, khối có thể học \(F(x)\approx0\).

### 1.3. Ví dụ trực giác

Giả sử một khối đã nhận được đặc trưng hữu ích \(x\). Một khối mới được thêm vào có hai lựa chọn:

- Học lại toàn bộ \(H(x)\) để bảo toàn đặc trưng.
- Học phần thay đổi cần thiết \(F(x)\), rồi cộng với \(x\).

Nếu khối mới không cần sửa đặc trưng, trường hợp lý tưởng là \(F(x)=0\), do đó \(y=x\). Nếu cần bổ sung thông tin, khối chỉ cần học phần hiệu chỉnh. Đây là một cách tham số hóa thuận lợi cho tối ưu; nó không có nghĩa mọi khối thực tế đều học gần zero hoặc mọi mạng residual đều tránh được mọi khó khăn huấn luyện.

## 2. Residual learning: học phần dư thay vì ánh xạ đầy đủ

### 2.1. Hai cách biểu diễn ánh xạ

Một khối truyền thống học trực tiếp:

\[
y=H(x).
\]

Residual block viết lại:

\[
F(x)=H(x)-x
\quad\Longrightarrow\quad
\boxed{y=F(x)+x.}
\]

Trong đó:

- \(x\): tensor đầu vào của khối.
- \(F(x)\): nhánh biến đổi residual gồm một hoặc nhiều convolution/normalization/activation.
- Shortcut: đường truyền mang đầu vào đến phép cộng.
- \(y\): đầu ra khối, được truyền sang khối tiếp theo.

Khi đầu vào và đầu ra cùng kích thước, shortcut có thể là **identity mapping**:

\[
y=F(x)+x.
\]

Phép cộng yêu cầu hai tensor có cùng shape, gồm batch, channel, height và width. Nếu số kênh hoặc kích thước không gian thay đổi, cần thiết kế shortcut phù hợp, thường dùng projection.

### 2.2. Residual block không phải chỉ là thêm một phép cộng

Một residual block đầy đủ cần xác định:

1. Số convolution ở nhánh residual.
2. Kernel, stride, padding và số kênh của mỗi convolution.
3. Vị trí BatchNorm và ReLU.
4. Cách điều chỉnh shortcut khi shape thay đổi.
5. Vị trí kích hoạt sau phép cộng.

Thay đổi thứ tự các thành phần tạo ra biến thể kiến trúc khác nhau. Ví dụ ResNet v1 và ResNet v2 (pre-activation) có cách đặt BatchNorm/ReLU khác nhau; không nên gọi mọi khối có shortcut là cùng một cấu hình ResNet.

### 2.3. Sơ đồ residual block cơ bản

~~~mermaid
flowchart TD
    X["Đầu vào x"] --> SPLIT{"Tách nhánh"}
    SPLIT --> F1["Conv 3x3"]
    F1 --> BN1["BatchNorm + ReLU"]
    BN1 --> F2["Conv 3x3"]
    F2 --> BN2["BatchNorm"]
    SPLIT --> ID["Identity shortcut"]
    BN2 --> ADD["Cộng hai nhánh"]
    ID --> ADD
    ADD --> RELU["ReLU"]
    RELU --> Y["Đầu ra y"]
~~~

Trong khối này, hai convolution tạo \(F(x)\); shortcut mang nguyên \(x\). Đầu ra sau cộng được kích hoạt ReLU theo cấu hình post-activation phổ biến của ResNet v1.

## 3. Vì sao shortcut hỗ trợ lan truyền gradient?

### 3.1. Đạo hàm qua residual mapping

Với:

\[
y=F(x)+x,
\]

đạo hàm theo \(x\) là:

\[
\frac{\partial y}{\partial x}
=\frac{\partial F(x)}{\partial x}+I.
\]

Thành phần \(I\) biểu diễn đường truyền identity. Trong backpropagation, gradient từ phía sau có thể truyền qua thành phần này mà không phải chỉ đi qua Jacobian của nhánh residual:

\[
\frac{\partial\mathcal L}{\partial x}
=\frac{\partial\mathcal L}{\partial y}
\left(
\frac{\partial F}{\partial x}+I
\right).
\]

Đây là trực giác quan trọng: gradient có thêm đường truyền trực tiếp qua shortcut, giúp việc tối ưu mạng sâu thuận lợi hơn.

### 3.2. Không nên diễn giải quá mức

Không thể kết luận gradient qua cả mạng luôn bằng hoặc gần identity. Gradient qua nhiều residual block là tích các Jacobian dạng \(I+J_F\), vẫn có thể tăng/giảm tùy các nhánh residual, kích hoạt, chuẩn hóa và trọng số. Shortcut cải thiện đường truyền tín hiệu và cấu trúc tối ưu, nhưng không loại bỏ mọi nguyên nhân gây gradient bất thường.

Trong thực tế vẫn cần:

- Khởi tạo trọng số hợp lý.
- Learning rate và scheduler phù hợp.
- BatchNorm hoặc normalization theo cấu hình.
- Theo dõi loss, activation, gradient và metric validation.
- Kiểm tra dữ liệu, nhãn và số học mixed precision.

### 3.3. Residual learning và identity mapping

Nếu \(F(x)\approx0\), đầu ra khối gần \(x\). Điều này có thể giúp một khối mới không phá hủy biểu diễn đã học ở các khối trước. Tuy nhiên, identity mapping chỉ trực tiếp áp dụng khi shape hai nhánh khớp. Khi đổi số kênh hoặc giảm độ phân giải, shortcut phải biến đổi đầu vào, và đường truyền không còn là identity thuần túy.

## 4. Identity shortcut và projection shortcut

### 4.1. Identity shortcut

Khi đầu vào và đầu ra có cùng shape:

\[
y=F(x)+x.
\]

Shortcut không cần tham số học thêm. Ưu điểm:

- Không tăng số tham số của khối.
- Ít phép tính bổ sung.
- Giữ đường truyền trực tiếp qua khối.

### 4.2. Projection shortcut

Nếu số kênh hoặc kích thước không gian khác nhau, phép cộng không hợp lệ. Có thể dùng convolution \(1\times1\) để chiếu đầu vào:

\[
\boxed{y=F(x)+W_sx,}
\]

trong đó \(W_s\) thường là convolution \(1\times1\), có thể dùng stride lớn hơn 1 để giảm kích thước không gian.

Ví dụ:

- Nhánh residual: từ \(64\times56\times56\) sang \(128\times28\times28\).
- Shortcut: convolution \(1\times1\), stride 2, 64 kênh vào và 128 kênh ra.
- Hai nhánh sau biến đổi cùng có shape \(128\times28\times28\), vì vậy có thể cộng.

Projection shortcut có tham số và FLOPs; nó giúp căn chỉnh shape nhưng không phải identity. Một số thiết kế dùng zero-padding kênh thay projection trong các trường hợp cụ thể, song projection convolution là lựa chọn phổ biến trong ResNet tiêu chuẩn khi giảm resolution/tăng channel.

### 4.3. Sơ đồ hai loại shortcut

~~~mermaid
flowchart LR
    X["x: C,H,W"] --> F["Residual branch"]
    X --> I["Identity"]
    F --> A["Add"]
    I --> A
    A --> Y["y: C,H,W"]
~~~

~~~mermaid
flowchart LR
    X["x: C,H,W"] --> F["Residual branch<br/>stride 2, C' channels"]
    X --> P["1x1 projection<br/>stride 2"]
    F --> A["Add"]
    P --> A
    A --> Y["y: C',H/2,W/2"]
~~~

### 4.4. Quy tắc shape

Với tensor ảnh theo định dạng NCHW:

\[
x\in\mathbb R^{N\times C\times H\times W}.
\]

Phép cộng yêu cầu:

\[
\operatorname{shape}(F(x))
=\operatorname{shape}(S(x)),
\]

trong đó \(S(x)=x\) với identity hoặc \(S(x)=W_sx\) với projection. Đây là invariant phải được kiểm tra khi cài đặt residual block.

## 5. BasicBlock: residual block hai convolution

### 5.1. Cấu trúc

BasicBlock thường gồm:

1. Convolution \(3\times3\), có thể stride 1 hoặc 2.
2. BatchNorm + ReLU.
3. Convolution \(3\times3\), stride 1.
4. BatchNorm.
5. Cộng shortcut.
6. ReLU sau phép cộng.

Viết gọn:

\[
F(x)=\mathrm{BN}_2\left(
\mathrm{Conv}_{3\times3}^{(2)}
\left[
\mathrm{ReLU}\left(
\mathrm{BN}_1(\mathrm{Conv}_{3\times3}^{(1)}(x))
\right)
\right]
\right).
\]

Sau đó:

\[
y=\mathrm{ReLU}(F(x)+S(x)).
\]

Chỉ số stride ở convolution thứ nhất cho phép giảm kích thước không gian khi chuyển stage.

### 5.2. Khi nào dùng BasicBlock?

BasicBlock là khối cơ bản của ResNet-18 và ResNet-34 trong cấu hình ImageNet phổ biến. Nó tương đối dễ hiểu, dễ triển khai và thường phù hợp cho mạng nông/vừa hoặc bài toán có ngân sách tính toán hạn chế.

Ở các mạng sâu hơn, số convolution tăng nhanh. Bottleneck được thiết kế để giảm chi phí tương đối khi xây mạng sâu.

## 6. Bottleneck block: giảm chiều rồi mở rộng kênh

### 6.1. Cấu trúc ba convolution

Bottleneck block thường gồm:

1. Convolution \(1\times1\) giảm số kênh.
2. Convolution \(3\times3\) xử lý đặc trưng ở không gian kênh hẹp.
3. Convolution \(1\times1\) mở rộng số kênh đầu ra.

Nếu số kênh trung gian là \(C\), số kênh đầu ra thường là \(4C\) trong cấu hình ResNet tiêu chuẩn:

\[
C\xrightarrow{1\times1}C
\xrightarrow{3\times3}C
\xrightarrow{1\times1}4C.
\]

Hệ số mở rộng (*expansion*) bằng 4. Shortcut phải tạo đúng số kênh đầu ra \(4C\) nếu đầu vào không có cùng shape.

### 6.2. Tại sao bottleneck tiết kiệm tính toán?

Một convolution \(3\times3\) trực tiếp từ \(C_{\mathrm{in}}\) đến \(C_{\mathrm{out}}\) có số tham số xấp xỉ:

\[
9C_{\mathrm{in}}C_{\mathrm{out}}.
\]

Nếu thực hiện ở số kênh trung gian nhỏ hơn, phần \(3\times3\) chỉ cần:

\[
9C_{\mathrm{mid}}^2,
\]

và hai phép \(1\times1\) có chi phí:

\[
C_{\mathrm{in}}C_{\mathrm{mid}}
+C_{\mathrm{mid}}C_{\mathrm{out}}.
\]

Tổng chi phí phụ thuộc kích thước feature map; bottleneck thường giảm đáng kể số phép nhân so với việc thực hiện convolution rộng ở mọi tầng. Nó thêm hai lớp \(1\times1\), nhưng cho phép tăng độ sâu mà vẫn kiểm soát chi phí.

### 6.3. ResNet-50 trở lên dùng Bottleneck

ResNet-50, ResNet-101 và ResNet-152 dùng Bottleneck trong cấu hình ImageNet tiêu chuẩn. BasicBlock vẫn có thể dùng để xây mạng sâu, nhưng số phép convolution và tham số sẽ khác, không còn là cấu hình ResNet-50 tiêu chuẩn.

**Chi tiết stride:** Trong kiến trúc ResNet gốc, stride để giảm resolution trong bottleneck được đặt ở convolution \(1\times1\) đầu tiên. Triển khai torchvision phổ biến đặt stride ở convolution \(3\times3\) giữa block (thường được gọi là ResNet v1.5). Cả hai đều là biến thể có chủ đích; khi so sánh phải ghi rõ implementation.

## 7. Các cấu hình ResNet phổ biến

### 7.1. Số block theo stage

Một ResNet ImageNet tiêu chuẩn có stem convolution/pooling, sau đó bốn stage residual:

| Kiến trúc | Loại block | Số block theo stage | Tổng block |
|---|---|---|---:|
| ResNet-18 | BasicBlock | [2, 2, 2, 2] | 8 |
| ResNet-34 | BasicBlock | [3, 4, 6, 3] | 16 |
| ResNet-50 | Bottleneck | [3, 4, 6, 3] | 16 |
| ResNet-101 | Bottleneck | [3, 4, 23, 3] | 33 |
| ResNet-152 | Bottleneck | [3, 8, 36, 3] | 50 |

Tên ResNet-18 hay ResNet-50 tính cả các lớp convolution/fully connected theo quy ước của kiến trúc, không phải chỉ đếm số residual block. Ví dụ ResNet-18 có stem convolution, 8 BasicBlock × 2 convolution và một fully connected layer; tổng số layer có trọng số theo cách đếm phổ biến là 18.

### 7.2. Kích thước feature map với ảnh 224 × 224

Với stem ImageNet:

- Conv \(7\times7\), stride 2, 64 kênh.
- MaxPool \(3\times3\), stride 2.
- Stage 1 giữ resolution.
- Stage 2, 3, 4 lần lượt giảm resolution bằng stride 2 ở block đầu.

Kích thước điển hình:

| Vị trí | Kênh đầu ra ResNet-18/34 | Feature map |
|---|---:|---:|
| Input | 3 | \(224\times224\) |
| Stem conv | 64 | \(112\times112\) |
| MaxPool | 64 | \(56\times56\) |
| Stage 1 | 64 | \(56\times56\) |
| Stage 2 | 128 | \(28\times28\) |
| Stage 3 | 256 | \(14\times14\) |
| Stage 4 | 512 | \(7\times7\) |

Với ResNet-50/101/152, số kênh đầu ra stage lần lượt là 256, 512, 1024, 2048 do expansion = 4; kích thước không gian vẫn thường là 56, 28, 14, 7 với đầu vào 224 × 224.

### 7.3. Global average pooling và classifier

Sau stage cuối, ResNet thường dùng global average pooling trên chiều cao/rộng:

\[
z_c=\frac{1}{HW}\sum_{h=1}^{H}\sum_{w=1}^{W}X_{c,h,w}.
\]

Tensor \(N\times C\times H\times W\) trở thành vector \(N\times C\), rồi đi qua fully connected layer để dự đoán logits.

Global average pooling giảm số tham số so với flatten toàn bộ feature map thành một vector lớn. Trong mô hình phân loại, lớp cuối thường được thay đổi theo số lớp của dataset mới.

### 7.4. Sơ đồ tổng thể

~~~mermaid
flowchart TD
    I["Ảnh đầu vào"] --> S["Stem: Conv 7x7, BN, ReLU, MaxPool"]
    S --> L1["Layer 1: residual blocks"]
    L1 --> L2["Layer 2: downsample"]
    L2 --> L3["Layer 3: downsample"]
    L3 --> L4["Layer 4: downsample"]
    L4 --> GAP["Global Average Pooling"]
    GAP --> FC["Fully Connected"]
    FC --> O["Logits / lớp dự đoán"]
~~~

## 8. Cài đặt BasicBlock bằng PyTorch

### 8.1. Một BasicBlock tối giản

~~~python
import torch
from torch import nn

class BasicBlock(nn.Module):
    expansion = 1

    def __init__(self, in_channels, channels, stride=1):
        super().__init__()
        self.conv1 = nn.Conv2d(
            in_channels, channels,
            kernel_size=3, stride=stride, padding=1, bias=False
        )
        self.bn1 = nn.BatchNorm2d(channels)
        self.relu = nn.ReLU(inplace=True)
        self.conv2 = nn.Conv2d(
            channels, channels,
            kernel_size=3, stride=1, padding=1, bias=False
        )
        self.bn2 = nn.BatchNorm2d(channels)

        if stride != 1 or in_channels != channels:
            self.shortcut = nn.Sequential(
                nn.Conv2d(
                    in_channels, channels,
                    kernel_size=1, stride=stride, bias=False
                ),
                nn.BatchNorm2d(channels),
            )
        else:
            self.shortcut = nn.Identity()

    def forward(self, x):
        identity = self.shortcut(x)
        out = self.relu(self.bn1(self.conv1(x)))
        out = self.bn2(self.conv2(out))
        out = out + identity
        return self.relu(out)

block = BasicBlock(in_channels=64, channels=128, stride=2)
x = torch.randn(4, 64, 56, 56)
y = block(x)
print(y.shape)  # torch.Size([4, 128, 28, 28])
~~~

Ở ví dụ này, đầu vào có 64 kênh, đầu ra có 128 kênh và độ phân giải giảm một nửa. Vì vậy shortcut dùng convolution \(1\times1\), stride 2, rồi BatchNorm để có shape khớp nhánh residual.

### 8.2. Kiểm tra shape và gradient

~~~python
block = BasicBlock(64, 64, stride=1)
x = torch.randn(2, 64, 32, 32, requires_grad=True)
y = block(x)

assert y.shape == x.shape
loss = y.square().mean()
loss.backward()

assert x.grad is not None
assert torch.isfinite(x.grad).all()
print("output:", tuple(y.shape))
print("input gradient norm:", x.grad.norm().item())
~~~

Kiểm tra này chỉ xác minh forward/backward cơ bản và tính hữu hạn trên tensor thử. Nó chưa chứng minh mô hình học tốt hay gradient ổn định ở mạng rất sâu; cần đánh giá qua huấn luyện thực nghiệm.

## 9. Cài đặt Bottleneck và một ResNet nhỏ

### 9.1. Bottleneck block

~~~python
class Bottleneck(nn.Module):
    expansion = 4

    def __init__(self, in_channels, channels, stride=1):
        super().__init__()
        out_channels = channels * self.expansion

        self.conv1 = nn.Conv2d(
            in_channels, channels, kernel_size=1, bias=False
        )
        self.bn1 = nn.BatchNorm2d(channels)
        self.conv2 = nn.Conv2d(
            channels, channels, kernel_size=3,
            stride=stride, padding=1, bias=False
        )
        self.bn2 = nn.BatchNorm2d(channels)
        self.conv3 = nn.Conv2d(
            channels, out_channels, kernel_size=1, bias=False
        )
        self.bn3 = nn.BatchNorm2d(out_channels)
        self.relu = nn.ReLU(inplace=True)

        if stride != 1 or in_channels != out_channels:
            self.shortcut = nn.Sequential(
                nn.Conv2d(
                    in_channels, out_channels,
                    kernel_size=1, stride=stride, bias=False
                ),
                nn.BatchNorm2d(out_channels),
            )
        else:
            self.shortcut = nn.Identity()

    def forward(self, x):
        identity = self.shortcut(x)
        out = self.relu(self.bn1(self.conv1(x)))
        out = self.relu(self.bn2(self.conv2(out)))
        out = self.bn3(self.conv3(out))
        out = out + identity
        return self.relu(out)

block = Bottleneck(64, 64, stride=2)
x = torch.randn(2, 64, 56, 56)
y = block(x)
print(y.shape)  # torch.Size([2, 256, 28, 28])
~~~

Với channels=64, expansion 4 tạo 256 kênh đầu ra. Shortcut projection căn chỉnh cả số kênh lẫn độ phân giải.

### 9.2. Dựng ResNet-18 đơn giản

~~~python
class SmallResNet(nn.Module):
    def __init__(self, num_classes=10):
        super().__init__()
        self.in_channels = 64
        self.stem = nn.Sequential(
            nn.Conv2d(
                3, 64, kernel_size=7, stride=2, padding=3, bias=False
            ),
            nn.BatchNorm2d(64),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(kernel_size=3, stride=2, padding=1),
        )
        self.layer1 = self._make_layer(64, blocks=2, stride=1)
        self.layer2 = self._make_layer(128, blocks=2, stride=2)
        self.layer3 = self._make_layer(256, blocks=2, stride=2)
        self.layer4 = self._make_layer(512, blocks=2, stride=2)
        self.pool = nn.AdaptiveAvgPool2d((1, 1))
        self.fc = nn.Linear(512, num_classes)

        for module in self.modules():
            if isinstance(module, nn.Conv2d):
                nn.init.kaiming_normal_(
                    module.weight, mode="fan_out", nonlinearity="relu"
                )
            elif isinstance(module, nn.BatchNorm2d):
                nn.init.ones_(module.weight)
                nn.init.zeros_(module.bias)

    def _make_layer(self, channels, blocks, stride):
        layers = [
            BasicBlock(self.in_channels, channels, stride=stride)
        ]
        self.in_channels = channels
        for _ in range(1, blocks):
            layers.append(BasicBlock(self.in_channels, channels))
        return nn.Sequential(*layers)

    def forward(self, x):
        x = self.stem(x)
        x = self.layer1(x)
        x = self.layer2(x)
        x = self.layer3(x)
        x = self.layer4(x)
        x = self.pool(x)
        x = torch.flatten(x, 1)
        return self.fc(x)

model = SmallResNet(num_classes=10)
logits = model(torch.randn(8, 3, 224, 224))
print(logits.shape)  # torch.Size([8, 10])
~~~

Đây là một implementation học tập theo bố cục ResNet-18 cơ bản, không nhằm thay thế mọi chi tiết của implementation torchvision. Nó sử dụng stem ImageNet 7×7 + max pool, phù hợp để minh họa với ảnh 224×224. Với CIFAR-10 ảnh 32×32, stem 7×7 stride 2 và max pool có thể làm giảm resolution quá sớm; thường thay bằng conv 3×3 stride 1 và bỏ max pool.

## 10. ResNet v1, pre-activation và các biến thể

### 10.1. Post-activation (ResNet v1)

Trong khối post-activation phổ biến:

\[
y=\mathrm{ReLU}(F(x)+S(x)).
\]

Nhánh residual thường có BatchNorm sau convolution; ReLU được đặt giữa các convolution và sau phép cộng. Đây là cách bố trí trong ResNet gốc ở dạng phổ biến.

### 10.2. Pre-activation (ResNet v2)

Pre-activation đặt normalization và activation **trước** convolution. Dạng khái quát của nhánh residual là:

\[
F(x)=W_2\,\sigma(\mathrm{BN}(W_1\,\sigma(\mathrm{BN}(x)))).
\]

Shortcut identity đi qua khối mà không bị ReLU sau phép cộng trong cấu hình pre-activation. Ý tưởng là tạo đường identity sạch hơn và cải thiện dòng gradient khi xếp nhiều block.

Thứ tự chính xác của BN/ReLU/convolution phụ thuộc block và biến thể. Khi triển khai, không nên chỉ di chuyển ReLU theo cảm tính; cần dùng kiến trúc được mô tả rõ hoặc implementation đã kiểm chứng.

### 10.3. Zero-initialize gamma ở BatchNorm cuối block

Một lựa chọn thực hành là khởi tạo scale \(\gamma\) của BatchNorm cuối nhánh residual bằng 0. Khi đó nhánh residual ban đầu có xu hướng cho đầu ra gần 0 trước khi phép cộng, khiến block khởi đầu gần identity (nếu shortcut identity). Điều này có thể giúp tối ưu trong một số cấu hình.

Ví dụ:

~~~python
for module in model.modules():
    if isinstance(module, Bottleneck):
        nn.init.zeros_(module.bn3.weight)
    elif isinstance(module, BasicBlock):
        nn.init.zeros_(module.bn2.weight)
~~~

Đây là một lựa chọn khởi tạo, không phải bắt buộc cho mọi ResNet. Cần ghi rõ khi so sánh vì nó thay đổi điều kiện khởi đầu.

### 10.4. Các biến thể kiến trúc

ResNet là nền tảng cho nhiều biến thể:

- **Wide ResNet:** tăng chiều rộng block để đổi trade-off độ sâu/chiều rộng.
- **ResNeXt:** dùng nhóm convolution (*cardinality*) để tăng khả năng biểu diễn theo một trục thiết kế khác.
- **SE-ResNet:** thêm squeeze-and-excitation để điều chỉnh trọng số kênh.
- **ResNet v2:** dùng pre-activation.
- **ResNet-D và các stem/downsampling cải tiến:** điều chỉnh downsampling để cải thiện đặc trưng hoặc hiệu quả trong một số tác vụ.

Các biến thể này giữ tinh thần residual nhưng thêm thay đổi khác. Nếu so sánh, phải tách tác động của shortcut với tác động của width, grouped convolution, attention theo kênh hoặc stem.

## 11. Sử dụng ResNet pretrained với torchvision

### 11.1. Tải trọng số pretrained

Trong thực tế, ResNet thường được pretrain trên ImageNet rồi fine-tune cho dataset mới. Ví dụ với API torchvision hiện đại:

~~~python
import torch
from torch import nn
from torchvision.models import resnet50, ResNet50_Weights

weights = ResNet50_Weights.DEFAULT
model = resnet50(weights=weights)

num_classes = 5
model.fc = nn.Linear(model.fc.in_features, num_classes)

preprocess = weights.transforms()
print(preprocess)
~~~

weights.transforms() cung cấp tiền xử lý tương ứng với trọng số pretrained, gồm resize/crop và chuẩn hóa theo cấu hình của weights. Khi huấn luyện, augmentation có thể khác transform đánh giá; phải đảm bảo normalization và quy ước màu tương thích.

Không dùng transform ngẫu nhiên ở validation/test. Với dataset ảnh có aspect ratio, kích thước vật thể hoặc màu sắc mang ý nghĩa nghiệp vụ, cần kiểm tra resize/crop có làm mất nhãn hoặc thay đổi phân phối không.

### 11.2. Linear probing

Đóng băng backbone, chỉ huấn luyện classifier cuối:

~~~python
for parameter in model.parameters():
    parameter.requires_grad = False

for parameter in model.fc.parameters():
    parameter.requires_grad = True

optimizer = torch.optim.AdamW(
    model.fc.parameters(), lr=1e-3, weight_decay=1e-4
)
~~~

Linear probing đánh giá chất lượng biểu diễn pretrained trong điều kiện classifier mới học trên feature cố định. Cần gọi model.train()/model.eval() đúng cách; nếu backbone có BatchNorm và đang đóng băng tham số, việc để BatchNorm cập nhật running statistics ở train có thể làm feature thay đổi. Có thể giữ backbone ở eval mode theo chính sách thí nghiệm.

### 11.3. Fine-tuning toàn bộ mạng

Mở khóa các tầng và dùng learning rate phù hợp; có thể dùng learning rate nhỏ hơn cho backbone và lớn hơn cho classifier:

~~~python
for parameter in model.parameters():
    parameter.requires_grad = True

optimizer = torch.optim.AdamW(
    [
        {"params": model.layer1.parameters(), "lr": 1e-5},
        {"params": model.layer2.parameters(), "lr": 1e-5},
        {"params": model.layer3.parameters(), "lr": 3e-5},
        {"params": model.layer4.parameters(), "lr": 3e-5},
        {"params": model.fc.parameters(), "lr": 3e-4},
    ],
    weight_decay=1e-4,
)
~~~

Các learning rate trên chỉ minh họa phân biệt nhóm tham số, không phải giá trị mặc định tối ưu. Dataset nhỏ có thể overfit nhanh; nên theo dõi validation, regularization, augmentation và early stopping.

### 11.4. Một training step tối giản

~~~python
import torch.nn.functional as F

model = model.to(device)
model.train()

images = images.to(device)
labels = labels.to(device)
optimizer.zero_grad(set_to_none=True)
logits = model(images)
loss = F.cross_entropy(logits, labels)
loss.backward()
optimizer.step()
~~~

Đoạn này giả định device, images, labels, model và optimizer đã được tạo đúng; labels là class index kiểu số nguyên và logits có shape [batch_size, num_classes]. Với AMP, cần thêm autocast/GradScaler theo đúng thứ tự; với phân loại đa nhãn, loss thường khác cross entropy đa lớp.

## 12. Điều chỉnh ResNet theo kích thước dữ liệu và nhiệm vụ

### 12.1. Ảnh nhỏ

ResNet ImageNet dùng stem 7×7 stride 2 và max pool 3×3 stride 2. Với ảnh 32×32, giảm resolution sớm có thể làm mất chi tiết. Một stem cho CIFAR thường dùng:

- Conv \(3\times3\), stride 1.
- BatchNorm + ReLU.
- Không dùng max pool ngay sau stem.

Số block/stage và số kênh cũng có thể điều chỉnh. Khi so sánh với baseline, cần giữ cùng quy tắc tiền xử lý và không so trực tiếp kết quả trên input size khác mà không giải thích.

### 12.2. Phân loại, detection và segmentation

ResNet có thể đóng vai trò backbone:

- **Classification:** lấy feature cuối, global average pooling và classifier.
- **Object detection:** dùng feature maps từ nhiều stage; có thể kết hợp Feature Pyramid Network (FPN).
- **Segmentation:** dùng feature maps đa mức, decoder/upsampling và skip connections theo thiết kế segmentation.

Trong detection/segmentation, không thể chỉ thay lớp fc rồi xem như đã có mô hình hoàn chỉnh. Cần head, anchor/query/mask target, loss và metric phù hợp tác vụ.

### 12.3. Đầu vào không phải RGB 3 kênh

Với ảnh grayscale, có thể lặp kênh thành 3 kênh hoặc thay convolution đầu tiên để nhận 1 kênh. Với ảnh đa phổ, số kênh có thể lớn hơn 3 và normalization cần theo từng kênh. Cách chuyển đổi đầu vào ảnh hưởng trọng số pretrained ở stem; phải ghi lại và đánh giá.

### 12.4. Residual idea ngoài ảnh

Residual connection không chỉ có trong CNN. Transformer có residual connection quanh attention và feed-forward block; nhiều mạng cho chuỗi thời gian hoặc graph cũng dùng skip/residual path. Tuy nhiên, hình dạng tensor, phép chuẩn hóa và cách kết hợp nhánh khác nhau. ResNet là một ví dụ nổi bật của residual learning trong thị giác, không phải toàn bộ khái niệm residual learning.

## 13. Đánh giá ResNet: độ sâu, tham số và chi phí

### 13.1. Độ sâu không phải metric chất lượng duy nhất

ResNet-152 sâu hơn ResNet-50, nhưng không có nghĩa luôn tốt hơn trên mọi dataset. Độ sâu lớn có thể:

- Tăng năng lực biểu diễn.
- Tăng thời gian huấn luyện và inference.
- Tăng bộ nhớ activation trong train.
- Cần dữ liệu và điều chỉnh tối ưu phù hợp.
- Tăng nguy cơ overfit trên dataset nhỏ nếu không dùng transfer learning/regularization thích hợp.

Khi đánh giá, nên báo:

| Nhóm metric | Ví dụ |
|---|---|
| Chất lượng | Top-1 accuracy, top-5 accuracy, macro F1, per-class recall, mAP/IoU theo tác vụ |
| Quy mô | Số tham số trainable và tổng số tham số |
| Tính toán | FLOPs/MACs tại input size đã nêu |
| Bộ nhớ | Peak GPU memory khi train và inference |
| Tốc độ | Latency/batch size/throughput trên phần cứng xác định |
| Ổn định | Mean/std qua seed, loss curves, lỗi số học |

FLOPs không đồng nghĩa latency. Kernel, memory access, batch size, precision và phần cứng ảnh hưởng thời gian thực tế.

### 13.2. Thiết kế so sánh ResNet-18, 34 và 50

Một thí nghiệm hợp lý:

1. Dùng cùng train/validation/test split.
2. Dùng cùng preprocessing, augmentation và input resolution.
3. So sánh cả scratch training và pretrained fine-tuning như **hai nhóm thí nghiệm riêng**.
4. Giữ optimizer, scheduler, batch size/effective batch size và ngân sách tuning nhất quán.
5. Dùng nhiều seed và cùng seed theo cặp nếu khả thi.
6. Báo metric tổng, per-class và slice quan trọng.
7. Đo latency/VRAM trên cùng phần cứng, batch size và precision.

Nếu mỗi kiến trúc có hyperparameter tuning, cần cấp ngân sách tuning tương đương và báo số trial. Nếu dùng weights pretrained, ghi dataset/weights version và transform.

### 13.3. Ablation để kiểm tra tác dụng shortcut

Muốn nghiên cứu residual connection, có thể thiết kế:

- Mạng plain CNN có số stage và số kênh tương đương.
- Mạng residual dùng identity shortcut ở nơi shape khớp.
- Mạng residual dùng projection shortcut ở nơi downsample.
- Biến thể post-activation so với pre-activation.

Khó có thể làm hai mạng hoàn toàn giống số tham số/FLOPs khi thay shortcut; vì vậy cần báo chênh lệch quy mô và có thể thêm baseline điều chỉnh width để gần tương đương chi phí. Không kết luận mọi chênh lệch chỉ do skip connection nếu kiến trúc còn khác số lớp, normalization hoặc initialization.

## 14. Ví dụ phân tích kết quả giả định

Giả sử cùng một tập validation có 5 lớp, nhóm nghiên cứu đo được:

| Mô hình | Top-1 accuracy | Macro F1 | Tham số | Latency / ảnh |
|---|---:|---:|---:|---:|
| ResNet-18 | 91,2% | 0,842 | 11,7 M | 3,2 ms |
| ResNet-34 | 92,0% | 0,858 | 21,8 M | 4,8 ms |
| ResNet-50 | 92,4% | 0,861 | 25,6 M | 5,6 ms |

**Các con số chỉ là ví dụ minh họa**, không phải benchmark có thể áp dụng cho mọi phần cứng/dataset. Từ bảng có thể đặt câu hỏi:

- ResNet-50 tăng 0,4 điểm phần trăm accuracy so với ResNet-34; mức cải thiện có ổn định qua nhiều seed không?
- Macro F1 tăng ít hơn/khác accuracy ra sao; lớp hiếm có được cải thiện không?
- Latency tăng có vượt ngân sách ứng dụng không?
- Có thể dùng ResNet-18 với fine-tuning hoặc augmentation tốt hơn để đạt chất lượng đủ dùng với chi phí thấp hơn không?
- Nếu latency đo bằng batch 1 trên GPU cụ thể, kết quả có đại diện cho deployment thực tế không?

Chọn kiến trúc phải dựa vào **mục tiêu và ràng buộc ứng dụng**, không dựa duy nhất vào độ sâu hoặc accuracy.

## 15. Lỗi thường gặp khi triển khai ResNet

| Lỗi | Hậu quả | Cách kiểm tra |
|---|---|---|
| Hai nhánh residual khác shape | Phép cộng báo lỗi hoặc broadcast ngoài ý muốn | In shape cả hai nhánh trước phép cộng |
| Quên projection khi đổi kênh/stride | Shortcut không khớp residual branch | Kiểm tra stride khác 1 hoặc channel mismatch |
| Đặt stride sai trong Bottleneck | Feature map khác implementation tham chiếu | Ghi rõ ResNet gốc hay variant v1.5 |
| Nhầm BasicBlock với Bottleneck | Sai expansion và số kênh stage | Kiểm tra expansion và output channels |
| Dùng stem ImageNet cho ảnh 32×32 mà không xem xét | Mất resolution sớm | In feature map sau stem; thử stem nhỏ |
| Dùng sai normalization/preprocess pretrained | Feature distribution lệch | Dùng đúng transform weights hoặc cấu hình đã định |
| Đóng băng backbone nhưng BatchNorm vẫn update | Running stats thay đổi ngoài dự kiến | Quản lý train/eval cho backbone |
| Thay classifier nhưng quên số lớp | Shape logits/labels không khớp | Kiểm tra logits và label range |
| Dùng cross entropy cho multilabel | Loss không đúng bài toán | Phân biệt multiclass và multilabel |
| So sánh kiến trúc khác input size/augmentation | Kết luận bị nhiễu bởi điều kiện | Cố định preprocessing và ngân sách |
| Chỉ báo accuracy | Bỏ qua lớp hiếm và domain khó | Báo per-class metrics và slice |
| Cho rằng residual luôn ngăn vanishing gradient | Diễn giải sai cơ chế | Theo dõi gradient và xem tích Jacobian qua nhiều block |

## 16. Bài tập thực hành và lời giải tự đối chiếu

Các bài tập dưới đây dùng dữ kiện giả định độc lập. Hãy giải trước khi xem phần tự đối chiếu.

### Bài 1 — Residual mapping

Cho \(F(x)=0\) tại một đầu vào \(x\). Với identity shortcut, đầu ra \(y\) bằng gì? Điều này giải thích thuận lợi nào của residual formulation?

### Bài 2 — Shape và projection

Một block nhận tensor NCHW có shape \(N\times64\times56\times56\), nhánh residual tạo \(N\times128\times28\times28\). Hãy nêu kernel, stride và số kênh của projection shortcut tối thiểu để phép cộng hợp lệ.

### Bài 3 — Đạo hàm residual

Với \(y=F(x)+x\), viết \(\partial y/\partial x\). Giải thích thành phần nào tạo đường truyền identity và vì sao không thể kết luận gradient toàn mạng luôn bằng 1.

### Bài 4 — ResNet-18

ResNet-18 có số BasicBlock theo stage là [2,2,2,2]. Mỗi BasicBlock có hai convolution. Hỏi có bao nhiêu convolution nằm trong các residual block? Vì sao tổng số layer của mô hình không chỉ là con số đó?

### Bài 5 — Bottleneck

Một Bottleneck có channels=128, expansion = 4. Số kênh đầu ra là bao nhiêu? Nếu đầu vào có 256 kênh và stride = 1, shortcut có thể dùng identity không?

### Bài 6 — Chọn kiến trúc

Một thiết bị biên có giới hạn latency nghiêm ngặt và dataset nhỏ. Nhóm đang chọn ResNet-18, ResNet-50 hoặc ResNet-101. Nêu các phép đo và thí nghiệm cần có trước khi quyết định; không chỉ dựa vào số tầng.

### Bài 7 — Transfer learning

Bạn dùng ResNet-50 pretrained cho dataset 4 lớp. Nêu các bước thay classifier, linear probing và fine-tuning. Khi đóng băng backbone, vì sao phải chú ý trạng thái BatchNorm?

### Lời giải tự đối chiếu

**Bài 1.** \(y=F(x)+x=x\). Nếu khối không cần biến đổi đặc trưng, nó có thể học residual gần 0 để giữ lại đầu vào; điều này làm lời giải gần identity dễ biểu diễn hơn.

**Bài 2.** Projection thường dùng Conv2d kernel \(1\times1\), stride 2, in_channels=64, out_channels=128; thường theo sau bằng BatchNorm2d(128). Kết quả có shape \(N\times128\times28\times28\).

**Bài 3.** \(\partial y/\partial x=\partial F(x)/\partial x+I\). Thành phần \(I\) là đường identity. Qua nhiều block, Jacobian là tích các ma trận \(I+J_F\), có thể thay đổi độ lớn; do đó shortcut hỗ trợ gradient flow nhưng không bảo đảm gradient luôn bằng 1 hoặc loại bỏ mọi vấn đề số học.

**Bài 4.** Có \(8\times2=16\) convolution trong residual blocks. Cách đếm 18 layer còn tính stem convolution và fully connected classifier; quy ước đếm layer của ResNet không chỉ đếm residual block.

**Bài 5.** Output channels \(=128\times4=512\). Đầu vào 256 kênh nên identity không khớp shape; cần projection \(1\times1\) từ 256 lên 512 kênh (stride 1).

**Bài 6.** Đo accuracy/macro F1/per-class recall trên cùng split, latency trên đúng phần cứng ở batch size và precision triển khai, peak memory, throughput và kích thước model. So sánh pretrained và scratch riêng, nhiều seed, cùng augmentation/optimizer/tuning budget; kiểm tra slice dữ liệu quan trọng. ResNet-18 có thể phù hợp hơn nếu chất lượng đáp ứng yêu cầu và chi phí thấp, nhưng phải dựa vào số đo.

**Bài 7.** Tải ResNet-50 với weights pretrained; thay fc bằng Linear có 4 output; trước tiên đóng băng backbone và chỉ train head (linear probing), sau đó có thể mở khóa một phần/toàn bộ backbone và fine-tune với learning rate phù hợp. BatchNorm có running mean/variance và affine parameters; nếu backbone đóng băng nhưng model ở train mode, running statistics vẫn có thể cập nhật. Cần đặt mode theo chính sách thí nghiệm.

## 17. Checklist khi thiết kế và đánh giá ResNet

- [ ] Đã xác định bài toán classification, detection hay segmentation.
- [ ] Đã chọn BasicBlock hay Bottleneck và ghi cấu hình stage.
- [ ] Shortcut identity chỉ dùng khi hai nhánh có cùng shape.
- [ ] Projection shortcut căn chỉnh đúng channel và spatial resolution.
- [ ] Đã xác minh stride, padding, expansion và output shape.
- [ ] Đã ghi ResNet v1, pre-activation v2 hay implementation variant.
- [ ] Đã chọn stem phù hợp với input resolution.
- [ ] Với pretrained weights, đã dùng đúng preprocessing/normalization.
- [ ] Linear probing/fine-tuning có chính sách BatchNorm rõ ràng.
- [ ] Đã so sánh bằng cùng split, augmentation, optimizer, seed và ngân sách.
- [ ] Đã báo per-class metrics, slice và nhóm hiếm nếu phù hợp.
- [ ] Đã đo parameters, FLOPs, latency, throughput và peak memory.
- [ ] Đã kiểm tra độ ổn định qua nhiều seed và loss/gradient curves.
- [ ] Không suy ra hiệu quả chỉ từ độ sâu hoặc số tham số.

**Ghi nhớ:** ResNet thay việc học trực tiếp \(H(x)\) bằng học phần dư \(F(x)=H(x)-x\), rồi cộng shortcut để tạo \(y=F(x)+x\). Identity shortcut giữ nguyên tensor khi shape khớp; projection shortcut dùng phép chiếu như convolution \(1\times1\) khi cần đổi kênh hoặc độ phân giải. BasicBlock hai convolution là nền tảng ResNet-18/34; Bottleneck ba convolution với expansion 4 được dùng trong ResNet-50 trở lên. Residual path hỗ trợ tối ưu mạng sâu nhưng không tự bảo đảm gradient luôn ổn định. Khi chọn kiến trúc, cần kiểm tra shape, implementation, preprocessing và so sánh thực nghiệm công bằng theo **chất lượng, lớp hiếm, chi phí tính toán và điều kiện triển khai**.
