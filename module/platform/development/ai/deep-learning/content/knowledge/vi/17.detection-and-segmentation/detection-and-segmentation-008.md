# Dilated convolution và giữ ngữ cảnh cho phân đoạn

> **Chương:** Phát hiện và phân đoạn  
> **Mô-đun:** AI_DEEP_LEARNING

Trong phân đoạn ảnh (image segmentation), mô hình phải dự đoán nhãn cho từng pixel. Một pixel thường chỉ có ý nghĩa khi được nhìn trong **ngữ cảnh rộng hơn**: một vùng tối có thể là bóng, lỗ hổng hoặc vật thể; một đường mảnh có thể là vết nứt hoặc biên của một đối tượng. Tuy nhiên, tăng receptive field bằng cách downsample liên tục có thể làm mất chi tiết không gian, đặc biệt với vật thể nhỏ và ranh giới mảnh.

**Dilated convolution (atrous convolution, tích chập giãn)** mở rộng khoảng cách giữa các vị trí kernel lấy mẫu, nhờ đó tăng vùng ngữ cảnh mà không cần tăng số trọng số của kernel hoặc giảm trực tiếp kích thước feature map. Đây là một công cụ quan trọng trong kiến trúc phân đoạn như họ DeepLab và trong các mạng cần giữ đặc trưng ở độ phân giải tương đối cao.

Trong mô-đun **AI_DEEP_LEARNING**, ta thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị. Bài học này tập trung vào cách dùng dilation để cân bằng **ngữ cảnh, độ phân giải đặc trưng, chi phí tính toán và chất lượng biên phân đoạn**.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích dilation, effective kernel size và receptive field.
2. Tính receptive field khi kết hợp kernel, stride và dilation.
3. Phân biệt tăng receptive field bằng dilation với downsampling hoặc tăng kernel.
4. Thiết kế atrous block và ASPP để kết hợp ngữ cảnh nhiều tỷ lệ.
5. Nhận diện gridding artifacts và cách giảm tác động.
6. Cân bằng output stride, ngữ cảnh và chi tiết không gian trong encoder-decoder.
7. Viết PyTorch module có dilation và xây dựng ablation để đánh giá tác dụng của nó.

## 1. Dilated convolution là gì?

Convolution thông thường lấy các phần tử kernel ở những vị trí kề nhau. Với kernel $3\times3$, mỗi đầu ra phụ thuộc vào một vùng $3\times3$ của input.

Dilated convolution thêm khoảng cách giữa các điểm lấy mẫu. Dilation rate $d$ quy định khoảng cách giữa hai vị trí kernel liên tiếp theo mỗi chiều:
- $d=1$: convolution thông thường.
- $d=2$: các điểm kernel cách nhau hai pixel/feature cell.
- $d=3$: khoảng cách là ba pixel/feature cell.

Minh họa vị trí lấy mẫu của kernel $3\times3$:

```text
d = 1                 d = 2
x x x                 x . x . x
x x x                 . . . . .
x x x                 x . x . x
                      . . . . .
                      x . x . x
```

Dấu `x` là vị trí được kernel lấy mẫu, dấu `. ` là vị trí nằm giữa các điểm lấy mẫu. Kernel vẫn có 9 trọng số; dilation làm thay đổi **khoảng cách không gian** giữa các trọng số được áp dụng.

### 1.1. Effective kernel size

Với kernel một chiều có kích thước $k$ và dilation $d$, kích thước vùng bao phủ hiệu dụng là:

$$
k_{\mathrm{eff}}=d(k-1)+1.
$$

Với kernel hai chiều $K_h\times K_w$ và dilation $(d_h,d_w)$:

$$
K_{h,\mathrm{eff}}=d_h(K_h-1)+1,
\qquad
K_{w,\mathrm{eff}}=d_w(K_w-1)+1.
$$

Ví dụ với kernel $3\times3$:

| Dilation $d$ | Effective kernel | Số trọng số |
| ---: | ---: | ---: |
| 1 | $3\times3$ | 9 |
| 2 | $5\times5$ | 9 |
| 3 | $7\times7$ | 9 |
| 4 | $9\times9$ | 9 |

Effective kernel size mô tả **vùng bao phủ**, không có nghĩa mọi vị trí trong vùng đó đều được lấy mẫu. Với $d=2$, kernel $3\times3$ vẫn chỉ đọc 9 vị trí trong một vùng bao $5\times5$.

### 1.2. Công thức convolution có dilation

Với input một chiều $x$, kernel $w$ kích thước $k$, dilation $d$ và stride $s=1$, đầu ra tại vị trí $i$ (bỏ qua padding và bias) có dạng:

$$
y[i]=\sum_{j=0}^{k-1}w[j]\,x[i+d\,j].
$$

Trong hai chiều:

$$
y[i,j]=
\sum_{u=0}^{K_h-1}
\sum_{v=0}^{K_w-1}
w[u,v]\,
x[i+d_hu,\ j+d_wv].
$$

Nếu có nhiều channel, phép tổng còn bao gồm channel đầu vào. Dilation thay đổi tọa độ đọc input; nó không tự tạo thêm tham số học được.

## 2. Receptive field và cách tính

**Receptive field (trường tiếp nhận)** là vùng trên input có thể ảnh hưởng đến một vị trí ở feature map. Đây là khái niệm quan trọng khi thiết kế segmentation vì dự đoán một pixel cần thông tin cục bộ lẫn ngữ cảnh.

Với các lớp convolution/pooling nối tiếp nhau, đặt:
- $r_l$: receptive field lý thuyết tại tầng $l$.
- $j_l$: khoảng cách giữa hai vị trí kề nhau của feature map tầng $l$, quy đổi về pixel input.
- $k_l$: kernel size.
- $s_l$: stride.
- $d_l$: dilation.

Khởi tạo:

$$
r_0=1,\qquad j_0=1.
$$

Cập nhật:

$$
r_l=r_{l-1}+(k_l-1)d_lj_{l-1},
$$

$$
j_l=j_{l-1}s_l.
$$

Với kernel và stride khác nhau theo hai chiều, tính riêng $r_h,r_w,j_h,j_w$.

### 2.1. Ví dụ: ba convolution $3\times3$

Giả sử ba lớp convolution có stride 1 và lần lượt dilation 1, 2, 4:

| Lớp | Kernel | Dilation | Effective kernel | Receptive field sau lớp |
| --- | ---: | ---: | ---: | ---: |
| Input | — | — | — | 1 |
| Conv 1 | 3 | 1 | 3 | 3 |
| Conv 2 | 3 | 2 | 5 | 7 |
| Conv 3 | 3 | 4 | 9 | 15 |

Ta có:

$$
r_3=1+2\cdot1+2\cdot2+2\cdot4=15.
$$

Nếu ba lớp đều dùng dilation 1, receptive field chỉ là:

$$
r_3=1+2+2+2=7.
$$

Như vậy, cùng ba lớp kernel $3\times3$, việc tăng dilation theo tầng mở rộng receptive field lý thuyết từ 7 lên 15 mà không tăng số tham số kernel. Tuy nhiên, receptive field **hiệu dụng** (effective receptive field) thường tập trung nhiều hơn ở một phần vùng lý thuyết; không nên giả định mọi pixel trong vùng $15\times15$ có ảnh hưởng đồng đều.

### 2.2. Dilation kết hợp với stride

Dilation và stride có vai trò khác nhau:
- **Stride** tăng khoảng cách giữa các vị trí đầu ra và thường làm giảm kích thước feature map.
- **Dilation** tăng khoảng cách lấy mẫu trong kernel, có thể mở rộng receptive field trong khi giữ nguyên kích thước feature map nếu stride và padding phù hợp.

Ví dụ, convolution $3\times3$, stride 2 vừa lấy mẫu thưa hơn trên đầu ra, vừa giảm độ phân giải không gian. Convolution $3\times3$, stride 1, dilation 2 mở rộng vùng lấy mẫu nhưng có thể giữ nguyên chiều cao/rộng nếu padding phù hợp.

Đối với segmentation, sự khác biệt này quan trọng: giảm feature map quá sớm có thể làm mất vị trí của biên và vật thể nhỏ; dilation có thể thêm ngữ cảnh ở độ phân giải hiện tại.

## 3. Padding và kích thước feature map

Kích thước đầu ra theo một chiều của convolution là:

$$
H_{\mathrm{out}}=
\left\lfloor
\frac{H_{\mathrm{in}}+2p-d(k-1)-1}{s}+1
\right\rfloor,
$$

trong đó $p$ là padding, $d$ là dilation, $s$ là stride.

Với kernel lẻ, stride 1, padding đối xứng để giữ nguyên kích thước có thể chọn:

$$
p=\frac{d(k-1)}{2}.
$$

Ví dụ kernel 3:
- $d=1 \Rightarrow p=1$.
- $d=2 \Rightarrow p=2$.
- $d=3 \Rightarrow p=3$.

Trong PyTorch, `padding=dilation` là cách thuận tiện cho kernel $3\times3$, stride 1, dilation đồng đều.

Cần lưu ý:
- Với kernel chẵn hoặc stride lớn, công thức padding để giữ kích thước phức tạp hơn.
- Padding lớn có thể khiến nhiều điểm lấy mẫu nằm ngoài feature map, đặc biệt khi dilation lớn so với kích thước feature map.
- Khi ghép nhánh trong ASPP hoặc decoder, phải bảo đảm output có cùng $H,W$ trước khi concatenate/add.
- Sai lệch một pixel do rounding/crop/resize có thể gây lỗi shape hoặc làm lệch biên mask.

## 4. Vì sao dilation hữu ích cho segmentation?

Segmentation yêu cầu dự đoán dày đặc ở mức pixel. Một encoder phân loại ảnh thông thường thường giảm spatial resolution nhiều lần để tiết kiệm compute và tăng receptive field. Điều đó có thể hữu ích cho ngữ nghĩa cấp cao nhưng làm mất chi tiết nhỏ.

Dilated convolution cho phép:
1. Mở rộng receptive field ở feature map có độ phân giải cao hơn.
2. Giữ stride của các tầng ở mức thấp hơn so với backbone phân loại thông thường.
3. Tạo đặc trưng ngữ nghĩa có nhiều ngữ cảnh mà không phải giảm spatial resolution thêm.
4. Kết hợp thông tin cục bộ và toàn cục trong các nhánh dilation khác nhau.

Ví dụ, một vết nứt mảnh trong ảnh công nghiệp cần đặc trưng cục bộ để xác định biên, nhưng cũng cần ngữ cảnh để phân biệt vết nứt với đường nối vật liệu hoặc bóng. Một vùng mô trong ảnh y tế cần nhìn cấu trúc xung quanh để phân biệt mô có hình dạng gần giống nhau.

Dilation không tự khôi phục chi tiết đã mất. Nếu encoder đã downsample ảnh quá mạnh, một lớp dilated convolution ở feature map nhỏ không thể tái tạo chính xác vị trí pixel ban đầu. Thực tế thường kết hợp dilation với skip connection, decoder hoặc feature fusion đa tỷ lệ.

## 5. Output stride: độ phân giải đặc trưng của encoder

**Output stride (OS)** là tỷ lệ giữa kích thước ảnh đầu vào và kích thước feature map của encoder theo mỗi chiều. Với ảnh đầu vào $H\times W$:
- OS 32: feature map xấp xỉ $H/32\times W/32$.
- OS 16: feature map xấp xỉ $H/16\times W/16$.
- OS 8: feature map xấp xỉ $H/8\times W/8$.

OS nhỏ hơn giữ feature map lớn hơn, có lợi cho chi tiết không gian nhưng tăng bộ nhớ và compute. OS lớn hơn tiết kiệm tài nguyên nhưng khiến dự đoán phải phục hồi từ feature map thưa hơn.

| Output stride | Đặc điểm | Đánh đổi |
| ---: | --- | --- |
| 32 | Feature map nhỏ, ngữ nghĩa sâu | Rẻ hơn, nhưng khó giữ chi tiết nhỏ |
| 16 | Cân bằng phổ biến | Chi phí và chi tiết ở mức trung gian |
| 8 | Feature map lớn, vị trí chi tiết hơn | Compute/memory cao hơn rõ rệt |

Một cách thiết kế là thay stride của một số stage sâu bằng stride 1, sau đó tăng dilation ở các convolution tương ứng để giữ receptive field. Cách cụ thể phụ thuộc backbone; phải kiểm tra output shape và receptive field thực tế sau khi sửa.

### 5.1. Minh họa thay stride bằng dilation

Giả sử backbone có hai stage sâu liên tiếp, mỗi stage vốn bắt đầu bằng downsampling stride 2. Để chuyển từ OS 32 sang OS 8, có thể giữ stride 1 ở các stage sâu hơn và dùng dilation tăng dần ở các block phía sau. Đây là nguyên tắc thiết kế; vị trí block đổi stride và lịch dilation cần theo đúng cấu trúc backbone.

Không nên chỉ thay mọi convolution thành dilation lớn. Phải xác định:
- Stage nào giảm spatial size.
- Output stride cuối cùng mong muốn.
- Dilation từng block và receptive field.
- Feature map có đủ lớn so với effective kernel không.
- Các nhánh skip/decoder có cùng spatial shape.

## 6. Atrous block trong PyTorch

### 6.1. Một dilated convolution block

Đoạn mã dưới đây định nghĩa block convolution, normalization và activation. Với kernel lẻ, stride 1, padding được chọn để giữ kích thước:

```python
import torch
from torch import nn


class DilatedConvBlock(nn.Module):
    def __init__(
        self,
        in_channels,
        out_channels,
        dilation=1,
        kernel_size=3,
        norm_layer=nn.BatchNorm2d,
    ):
        super().__init__()

        if kernel_size % 2 == 0:
            raise ValueError("Ví dụ này yêu cầu kernel_size lẻ")
        if dilation < 1:
            raise ValueError("dilation phải >= 1")

        padding = dilation * (kernel_size - 1) // 2

        self.block = nn.Sequential(
            nn.Conv2d(
                in_channels,
                out_channels,
                kernel_size=kernel_size,
                stride=1,
                padding=padding,
                dilation=dilation,
                bias=False,
            ),
            norm_layer(out_channels),
            nn.ReLU(inplace=True),
        )

    def forward(self, x):
        return self.block(x)


x = torch.randn(2, 64, 64, 64)
block = DilatedConvBlock(64, 128, dilation=2)
y = block(x)

print(x.shape)  # [2, 64, 64, 64]
print(y.shape)  # [2, 128, 64, 64]
```

BatchNorm có thể không ổn định khi batch size nhỏ hoặc phân phối batch khác biệt. Với segmentation độ phân giải cao, batch size thường bị giới hạn bởi GPU; có thể cân nhắc GroupNorm hoặc SyncBatchNorm trong thiết lập phù hợp. Không nên đổi normalization giữa các cấu hình benchmark mà không ghi nhận.

### 6.2. So sánh số tham số và MACs

Với cùng $C_{in}$, $C_{out}$, kernel, groups và output shape, convolution dilation 1 và dilation 2 có:
- Số tham số giống nhau.
- Số MACs theo công thức lý thuyết giống nhau.
- Vùng receptive field khác nhau.
- Địa chỉ bộ nhớ và hiệu quả kernel thực thi có thể khác nhau.

Ví dụ, convolution $3\times3$ từ 64 lên 128 channel có số tham số (không bias):

$$
P=3\cdot3\cdot64\cdot128=73{,}728.
$$

Dù dilation là 1, 2 hay 4, số tham số vẫn là 73.728. Nếu output là $64\times64$, MACs:

$$
MACs=64\cdot64\cdot128\cdot3\cdot3\cdot64.
$$

Giá trị MACs theo công thức không phụ thuộc dilation; tuy vậy latency đo được có thể khác do backend, layout, cache và phần cứng.

## 7. Multi-scale context và ASPP

Một dilation rate duy nhất có thể phù hợp với một kích thước đối tượng nhưng bỏ lỡ đối tượng ở tỷ lệ khác. **Atrous Spatial Pyramid Pooling (ASPP)** giải quyết vấn đề bằng cách áp dụng nhiều nhánh song song:
- Nhánh $1\times1$ convolution để giữ đặc trưng tại từng vị trí.
- Các nhánh $3\times3$ convolution với dilation rates khác nhau.
- Có thể thêm image-level pooling để đưa thông tin toàn cục.
- Ghép (concatenate) các nhánh rồi chiếu về số channel mong muốn.

```mermaid
flowchart TD
    A[Encoder feature map] --> B[1x1 convolution]
    A --> C[3x3 atrous conv rate r1]
    A --> D[3x3 atrous conv rate r2]
    A --> E[3x3 atrous conv rate r3]
    A --> F[Global average pooling]
    F --> G[1x1 conv + upsample]
    B --> H[Concatenate]
    C --> H
    D --> H
    E --> H
    G --> H
    H --> I[1x1 projection + normalization + activation]
    I --> J[Segmentation decoder/head]
```

ASPP không phải phép cộng các receptive field tuần tự; các nhánh nhìn cùng một input feature map với phạm vi lấy mẫu khác nhau, sau đó kết hợp thông tin. Nhờ đó head có thể sử dụng đặc trưng cục bộ và ngữ cảnh rộng trong cùng một vị trí đầu ra.

### 7.1. Chọn dilation rates

Các rate phải được chọn theo:
- Output stride của encoder.
- Kích thước feature map.
- Kích thước đối tượng cần phân đoạn.
- Độ phân giải ảnh khi triển khai.
- Kiểu dataset và mức độ đa dạng scale.

Trong một số cấu hình DeepLab, các rate thường được điều chỉnh theo output stride; khi OS giảm, rate có thể tăng để duy trì phạm vi ngữ cảnh tương đương trên ảnh gốc. Không sao chép rate của một cấu hình OS khác mà không tính lại.

Nếu effective kernel quá lớn so với feature map, phần lớn vị trí lấy mẫu có thể rơi vào padding. Nhánh đó có thể đóng góp ít thông tin thực. Hãy kiểm tra kích thước feature map và vị trí lấy mẫu, không chỉ dựa vào tên rate.

### 7.2. Ví dụ ASPP PyTorch

Ví dụ dưới đây minh họa các nhánh song song với một số dilation rates. Nó bỏ qua image pooling branch để tập trung vào cách ghép atrous convolution; có thể bổ sung global context tùy bài toán.

```python
class ASPP(nn.Module):
    def __init__(
        self,
        in_channels,
        out_channels,
        rates=(1, 6, 12, 18),
        norm_layer=nn.BatchNorm2d,
    ):
        super().__init__()

        branches = []
        for rate in rates:
            if rate == 1:
                branch = nn.Sequential(
                    nn.Conv2d(
                        in_channels, out_channels,
                        kernel_size=1, bias=False
                    ),
                    norm_layer(out_channels),
                    nn.ReLU(inplace=True),
                )
            else:
                branch = DilatedConvBlock(
                    in_channels,
                    out_channels,
                    dilation=rate,
                    kernel_size=3,
                    norm_layer=norm_layer,
                )
            branches.append(branch)

        self.branches = nn.ModuleList(branches)
        self.project = nn.Sequential(
            nn.Conv2d(
                out_channels * len(rates),
                out_channels,
                kernel_size=1,
                bias=False,
            ),
            norm_layer(out_channels),
            nn.ReLU(inplace=True),
        )

    def forward(self, x):
        features = [branch(x) for branch in self.branches]
        x = torch.cat(features, dim=1)
        return self.project(x)


features = torch.randn(2, 256, 32, 32)
aspp = ASPP(256, 128, rates=(1, 3, 6, 9))
context = aspp(features)
print(context.shape)  # [2, 128, 32, 32]
```

Các rate trong ví dụ là để minh họa, không phải cấu hình tối ưu phổ quát. Trong triển khai, hãy chọn rates theo output stride và feature map; kiểm tra memory do các nhánh song song và số channel sau concatenate.

### 7.3. Global context branch

Một nhánh image-level pooling thường thực hiện:
1. Global average pooling trên feature map thành $1\times1$.
2. $1\times1$ convolution, normalization và activation.
3. Upsample về kích thước feature map ban đầu.
4. Concatenate với các nhánh atrous.

Nhánh này đưa thông tin toàn ảnh vào mỗi vị trí, nhưng có thể làm mất thông tin vị trí chi tiết trong chính nhánh pooling. Vì thế nó bổ sung cho các nhánh spatial, không thay thế chúng.

## 8. Gridding artifacts: khi lấy mẫu quá thưa

Dilation lớn mở rộng vùng nhìn, nhưng nếu nhiều tầng liên tiếp đều lấy mẫu ở các vị trí cách xa nhau theo một pattern cố định, một số vị trí trong input có thể ít hoặc không được kết nối trực tiếp với output. Hiện tượng này thường được gọi là **gridding artifacts**.

Tác động có thể thấy:
- Bỏ sót cấu trúc mảnh hoặc chi tiết nhỏ nằm giữa các điểm lấy mẫu.
- Đặc trưng có phản ứng không đều theo vị trí.
- Kết quả phân đoạn xuất hiện pattern lưới hoặc lỗ nhỏ.
- Biên đối tượng không ổn định, đặc biệt với cấu trúc mảnh.

### 8.1. Cách giảm gridding

Một số chiến lược:
- **Dilation rates đa dạng:** thay đổi rate giữa các block, tránh lặp cùng một khoảng lấy mẫu.
- **Hybrid dilated convolution:** thiết kế chuỗi rate để tăng độ phủ không gian liên tục hơn.
- **Nhánh local convolution:** giữ một nhánh dilation 1 hoặc kernel nhỏ để bổ sung chi tiết gần.
- **ASPP:** kết hợp nhiều receptive field song song.
- **Residual connection:** giữ đường truyền đặc trưng gốc và hỗ trợ tối ưu.
- **Decoder/skip features:** đưa lại thông tin độ phân giải cao từ encoder.
- **Kiểm tra trực quan:** xem mask dự đoán trên vật thể nhỏ, đường mảnh và ranh giới khó.

Không có một lịch dilation luôn tránh mọi artifact. Hãy kiểm tra coverage của receptive field và đánh giá trên các nhóm đối tượng phù hợp.

## 9. Kết hợp dilation với encoder-decoder

Một kiến trúc segmentation thường gồm:
- **Encoder:** trích xuất đặc trưng từ ảnh, thường giảm độ phân giải qua các stage.
- **Context module:** mở rộng receptive field, có thể dùng atrous block hoặc ASPP.
- **Decoder/head:** kết hợp đặc trưng sâu với skip feature và upsample về độ phân giải cần dự đoán.
- **Output:** logits cho từng lớp tại mỗi pixel.

Ví dụ sơ đồ:

```mermaid
flowchart TD
    A[Input image] --> B[Early encoder stages]
    B --> C[High-resolution skip feature]
    B --> D[Deep encoder stages with dilation]
    D --> E[ASPP / context aggregation]
    E --> F[Decoder fusion]
    C --> F
    F --> G[Upsampling + classifier]
    G --> H[Pixel-wise logits]
```

Dilation ở encoder/context module giữ thêm ngữ cảnh; skip feature cung cấp chi tiết không gian; decoder hợp nhất hai loại thông tin. Đây là lý do dilation thường hiệu quả hơn khi được xem như một phần của toàn bộ kiến trúc thay vì một thủ thuật đơn lẻ.

### 9.1. Dilation không thay thế decoder

Nếu feature map chỉ có OS 16, một output segmentation trực tiếp từ feature map đó vẫn có độ phân giải thấp. Upsample lên kích thước ảnh không tự tạo lại biên đã mất. Decoder có thể:
- Kết hợp feature map sâu với feature map nông.
- Dùng convolution thường để phục hồi chi tiết cục bộ.
- Upsample từng bước, giảm channel và làm mịn logits.
- Dùng boundary-aware loss hoặc auxiliary head khi phù hợp.

Cần xác định mục tiêu output: mask ở kích thước ảnh gốc, mask downsample hay polygon/instance mask; cách đánh giá phải khớp kích thước và quy tắc resize.

## 10. Loss và metric khi đánh giá dilation cho segmentation

Dilation là thay đổi kiến trúc, nên phải đánh giá xem ngữ cảnh rộng hơn có cải thiện phân đoạn thật hay chỉ làm thay đổi một metric tổng thể.

Các metric thường dùng:
- **Pixel accuracy:** tỷ lệ pixel dự đoán đúng; có thể bị chi phối bởi background.
- **Intersection over Union (IoU):** diện tích giao chia diện tích hợp giữa mask dự đoán và ground truth.
- **Dice coefficient:** hai lần diện tích giao chia tổng diện tích hai mask.
- **Boundary F-score / boundary IoU:** tập trung chất lượng biên khi biên là yếu tố quan trọng.
- **Metric theo lớp và theo kích thước đối tượng:** phát hiện lợi ích/thiệt hại với lớp hiếm, vật thể nhỏ và cấu trúc mảnh.

Với một lớp:

$$
IoU=\frac{TP}{TP+FP+FN},
$$

$$
Dice=\frac{2TP}{2TP+FP+FN}.
$$

Dice và IoU có quan hệ:

$$
Dice=\frac{2IoU}{1+IoU}.
$$

Quan hệ này áp dụng khi hai metric tính trên cùng một mask và cùng định nghĩa TP/FP/FN. Với macro/micro averaging trên nhiều lớp, quan hệ giữa giá trị trung bình có thể không còn giữ nguyên.

### 10.1. Loss không quyết định thay metric

Cross-entropy pixel-wise tối ưu xác suất phân lớp từng pixel; Dice loss có thể giúp xử lý mất cân bằng foreground/background; focal loss tập trung mẫu khó. Dilation không đòi hỏi một loss riêng, nhưng so sánh các dilation rates phải giữ loss và các điều kiện train nhất quán để cô lập tác động kiến trúc.

Nếu thay dilation đồng thời thay loss, augmentation và output stride, không thể kết luận riêng dilation tạo ra cải thiện.

## 11. Thiết kế ablation cho dilation

Một thí nghiệm tốt cần trả lời câu hỏi cụ thể, ví dụ: “Ở cùng output stride và ngân sách train, dilation đa tỷ lệ có cải thiện IoU của vật thể nhỏ mà không làm giảm boundary score không?”

Thiết kế tối thiểu:

| Run | Context module | Dilation rates | Mục đích |
| --- | --- | --- | --- |
| A | Conv thường | (1) | Baseline |
| B | Dilated stack | (1, 2, 4) | Đo tăng receptive field theo tầng |
| C | ASPP | (1, 3, 6, 9) | Đo kết hợp nhiều scale |
| D | ASPP + global pooling | (1, 3, 6, 9) + image-level | Đo thêm global context |

Giữ cố định hoặc ghi rõ:
- Dataset version, train/validation/test split và quy tắc tránh leakage.
- Backbone, output stride, decoder, loss và class mapping.
- Input resolution, augmentation, batch size, optimizer, scheduler và số step.
- Seed, precision, phần cứng, checkpoint selection.
- Metric chính, metric theo lớp, boundary metric và nhóm đối tượng nhỏ.
- Parameters, MACs, peak memory, latency và throughput.

Nếu ASPP có nhiều channel sau concatenate hơn baseline, chênh lệch có thể do tăng capacity chứ không chỉ dilation. Có thể thiết kế thêm đối chứng giữ số channel/parameter gần tương đương, hoặc báo rõ đây là so sánh module tổng thể.

### 11.1. Phân tích lỗi theo kích thước và hình dạng

Nên chia validation thành các nhóm:
- Vật thể nhỏ/vừa/lớn.
- Vùng có biên mảnh hoặc biên phức tạp.
- Vùng gần nhau hoặc chồng lấn.
- Lớp hiếm.
- Vùng có texture lặp lại hoặc nhiễu nền.

Nếu dilation tăng IoU chung nhưng giảm chất lượng biên của vật thể nhỏ, có thể cần decoder/skip mạnh hơn hoặc nhánh local feature. Nếu chỉ cải thiện vật thể lớn, receptive field rộng có thể đang giúp ngữ cảnh toàn cục nhưng chưa giải quyết chi tiết cục bộ.

## 12. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Output shape không khớp khi concatenate | Padding/dilation/stride khác nhau | In shape từng nhánh, tính output size |
| Dilation lớn nhưng metric không tăng | Feature map quá nhỏ, rate không phù hợp, dữ liệu không cần ngữ cảnh rộng | Kiểm tra effective kernel và phân tích lỗi |
| Mask có pattern lưới | Gridding artifacts hoặc sampling thưa | Xem mask và feature map, thử rate đa dạng/local branch |
| Biên bị nhòe dù receptive field lớn | Thiếu high-resolution skip/decoder hoặc upsample không phù hợp | Đánh giá boundary metric, kiểm tra skip features |
| Latency tăng bất ngờ | Backend xử lý dilation kém hiệu quả, memory access không thuận lợi | Benchmark đúng thiết bị và shape |
| ASPP quá tốn bộ nhớ | Nhiều nhánh channel lớn cùng tồn tại | Giảm branch width, dùng projection hợp lý |
| Nhánh rate lớn đóng góp ít | Effective kernel lớn hơn feature map | Kiểm tra padding và vị trí lấy mẫu thực |
| Kết quả giữa run không ổn định | Batch nhỏ, normalization, seed hoặc split | Lặp seed, kiểm tra normalization và manifest |
| IoU tăng nhưng pixel accuracy giảm | Metric phản ánh trade-off khác nhau | Báo metric theo lớp và confusion matrix |
| So sánh không công bằng | Thay nhiều thành phần cùng lúc | Ablation và khóa cấu hình còn lại |

## 13. Checklist trước khi dùng dilated convolution

### Thiết kế kiến trúc
- [ ] Đã xác định output stride và kích thước feature map.
- [ ] Đã tính effective kernel size cho mỗi dilation rate.
- [ ] Đã tính receptive field theo cả stride và dilation của các tầng trước.
- [ ] Feature map đủ lớn so với effective kernel.
- [ ] Padding bảo đảm kích thước mong muốn và các nhánh ghép được.
- [ ] Có đường truyền local/high-resolution nếu biên và vật thể nhỏ quan trọng.
- [ ] Đã xem xét gridding artifacts và lịch dilation đa dạng.

### Huấn luyện và đánh giá
- [ ] Cùng split, preprocessing, loss, optimizer và ngân sách train giữa các run.
- [ ] Đánh giá IoU/Dice theo lớp, không chỉ pixel accuracy.
- [ ] Có metric biên hoặc nhóm vật thể nhỏ nếu phù hợp.
- [ ] Xem trực quan mask trên các trường hợp khó.
- [ ] Đo parameters, MACs, memory và latency trên workload mục tiêu.
- [ ] Chọn checkpoint bằng validation; test giữ độc lập.

## 14. Bài tập tự kiểm tra

### Bài 1 — Effective kernel

Một convolution có kernel $3\times3$, dilation 3. Tính effective kernel size theo mỗi chiều và giải thích vì sao số trọng số vẫn là 9 trên mỗi cặp channel.

### Bài 2 — Receptive field

Một mạng có ba convolution kernel 3, stride 1, dilation lần lượt 1, 2, 4. Bắt đầu với $r_0=1$, tính receptive field sau mỗi lớp. Nếu cả ba lớp dùng dilation 1 thì kết quả là bao nhiêu?

### Bài 3 — Padding giữ kích thước

Với kernel 3, dilation 4 và stride 1, cần padding đối xứng bao nhiêu để giữ H/W? Nêu giả định về kernel và stride.

### Bài 4 — Dilation hay downsampling?

Bạn cần phân đoạn vết nứt mảnh trên bề mặt vật liệu. Hãy giải thích một lợi ích của dilation so với giảm feature map bằng stride 2, và một giới hạn của dilation nếu encoder đã downsample quá mạnh ở các stage trước.

### Bài 5 — Chọn rate cho ASPP

Một encoder có output stride 16 và feature map 32×32. Một nhánh dùng kernel 3, dilation 18. Tính effective kernel size. Vì sao rate lớn như vậy cần được kiểm tra cẩn thận trên feature map này?

### Bài 6 — Gridding artifact

Mô tả vì sao nhiều lớp dilation giống nhau có thể tạo sampling pattern thưa. Nêu ba cách giảm artifact mà không nhất thiết bỏ hoàn toàn dilation.

### Bài 7 — Thiết kế ablation

Hãy thiết kế ba run để so convolution thường, dilated stack và ASPP. Nêu những yếu tố phải giữ cố định và các metric nên báo cáo cho segmentation.

### Bài 8 — Diễn giải kết quả

Một mô hình ASPP tăng mean IoU nhưng giảm boundary F-score ở vật thể nhỏ. Hãy đưa ra hai giả thuyết kiến trúc có thể giải thích và một thí nghiệm tiếp theo để kiểm tra.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** $k_{eff}=3(3-1)+1=7$, nên effective kernel là $7\times7$. Kernel vẫn có 3×3=9 trọng số cho mỗi cặp channel; dilation chỉ làm giãn vị trí áp dụng.

**Bài 2:** Sau các lớp, receptive field lần lượt là 3, 7 và 15. Nếu cả ba dilation bằng 1, receptive field là 7.

**Bài 3:** $p=d(k-1)/2=4(2)/2=4$ pixel mỗi phía. Công thức giả định kernel lẻ, stride 1 và padding đối xứng.

**Bài 4:** Dilation có thể mở rộng ngữ cảnh mà giữ H/W feature map hiện tại, tránh giảm thêm độ phân giải. Nhưng nó không khôi phục pixel/biên đã mất do downsampling ở các tầng trước; cần giữ skip/high-resolution features hoặc decoder.

**Bài 5:** Effective kernel $=2(18)+1=37$. Feature map chỉ rộng 32 nên nhiều vị trí kernel rơi ra ngoài vùng hợp lệ và nhận padding; nhánh có thể lấy ít thông tin thực. Cần điều chỉnh rates theo OS và kích thước feature map.

**Bài 6:** Các tầng cùng rate lấy mẫu theo pattern thưa lặp lại, khiến một số vị trí ít được kết nối. Có thể dùng rates đa dạng/hybrid, thêm nhánh dilation 1 hoặc local conv, ASPP song song, residual và skip feature.

**Bài 7:** Baseline conv thường; dilated stack với rates tăng dần; ASPP đa rate. Giữ backbone, output stride, decoder, dataset/split, preprocessing, loss, optimizer, số step, seed và metric. Báo mIoU, IoU theo lớp, Dice, boundary metric, nhóm vật thể nhỏ, params/MACs/memory/latency.

**Bài 8:** ASPP có thể làm đặc trưng ngữ cảnh lớn chi phối, làm mờ chi tiết; hoặc output stride/decoder không giữ đủ high-resolution boundary. Thử thêm nhánh local/high-resolution skip hoặc decoder boundary-aware trong một ablation, giữ các yếu tố khác cố định.

</details>

## 15. Tài liệu tham khảo

- [Multi-Scale Context Aggregation by Dilated Convolutions](https://arxiv.org/abs/1511.07122): dilated convolution và ngữ cảnh đa tỷ lệ.
- [Rethinking Atrous Convolution for Semantic Image Segmentation (DeepLabv3)](https://arxiv.org/abs/1706.05587): atrous convolution và ASPP.
- [Encoder-Decoder with Atrous Separable Convolution for Semantic Image Segmentation (DeepLabv3+)](https://arxiv.org/abs/1802.02611): kết hợp context module với decoder.
- [PyTorch Conv2d documentation](https://docs.pytorch.org/docs/stable/generated/torch.nn.Conv2d.html): tham số dilation, stride và padding.

Các công thức receptive field và ví dụ mã trong bài minh họa những cấu hình phổ biến. Khi triển khai backbone cụ thể, hãy kiểm tra graph, shape, padding, output stride và hành vi normalization theo đúng phiên bản framework.

## Tổng kết

**Dilated convolution mở rộng receptive field bằng cách giãn khoảng cách lấy mẫu của kernel**, nhờ đó tăng ngữ cảnh mà không cần tăng số trọng số kernel và có thể giữ nguyên độ phân giải feature map. Dilation đặc biệt hữu ích khi segmentation cần kết hợp thông tin ngữ nghĩa rộng với vị trí không gian tương đối chi tiết.

Hiệu quả phụ thuộc vào output stride, kích thước feature map, lịch dilation và decoder. Rate quá lớn có thể lấy mẫu chủ yếu vào padding; các pattern lặp lại có thể tạo gridding artifacts; và dilation không phục hồi chi tiết đã mất do downsampling trước đó. Hãy kết hợp context đa tỷ lệ với local/high-resolution features, kiểm tra mask và boundary metrics, rồi xác nhận lợi ích bằng ablation cùng benchmark công bằng.

