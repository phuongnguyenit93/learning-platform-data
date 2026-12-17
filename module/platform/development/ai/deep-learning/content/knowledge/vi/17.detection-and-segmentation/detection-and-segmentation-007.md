# Kiến trúc encoder-decoder, U-Net và kết nối bỏ qua

Trong bài toán phân đoạn ảnh, mô hình cần dự đoán nhãn cho từng pixel. Để nhận biết ngữ nghĩa, mạng cần tổng hợp thông tin từ vùng rộng; để đặt biên chính xác, mạng cũng phải giữ chi tiết không gian như cạnh, góc và cấu trúc nhỏ. Kiến trúc **encoder-decoder** giải quyết hai yêu cầu này bằng cách nén đặc trưng ở encoder rồi khôi phục độ phân giải ở decoder. **Skip connection** truyền đặc trưng từ encoder sang decoder ở các mức tương ứng. U-Net là một kiến trúc tiêu biểu sử dụng cách kết hợp đó.

Bài thuộc chương **Phát hiện và phân đoạn** của module **AI_DEEP_LEARNING**: thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

Sau bài học, người học có thể:

- Giải thích vai trò của encoder, bottleneck, decoder và skip connection.
- Mô tả cấu trúc chữ U của U-Net và các mức đặc trưng nhiều độ phân giải.
- Phân biệt phép nối kênh (concatenation) với phép cộng (addition) trong skip connection.
- Tính và kiểm tra shape của feature map khi downsampling, upsampling và ghép nhánh.
- Xây dựng một U-Net phân đoạn đơn giản bằng PyTorch.
- Chọn loss, metric và chiến lược huấn luyện phù hợp với phân đoạn ảnh.
- Nhận diện giới hạn của U-Net và các biến thể mở rộng.

## 1. Vì sao cần encoder-decoder?

Một mạng phân loại ảnh thường giảm dần chiều cao và chiều rộng của feature map, đồng thời tăng số kênh. Điều này giúp tầng sâu có receptive field lớn và biểu diễn ngữ nghĩa trừu tượng hơn. Nhưng nếu giữ nguyên cách giảm độ phân giải đến cuối mạng, mô hình khó tạo dự đoán ở cấp pixel.

Phân đoạn ảnh có hai yêu cầu bổ sung:

1. **Ngữ cảnh (context):** cần hiểu pixel thuộc đối tượng nào, dựa trên hình dạng và các vùng lân cận rộng.
2. **Định vị (localization):** cần xác định vị trí và biên của đối tượng chính xác trên lưới pixel.

Encoder-decoder kết hợp hai mục tiêu:

- **Encoder:** trích xuất đặc trưng và giảm kích thước không gian để tăng vùng quan sát hiệu dụng.
- **Bottleneck:** xử lý đặc trưng ở mức sâu nhất, nơi thông tin ngữ nghĩa thường mạnh.
- **Decoder:** tăng dần kích thước không gian, chuyển đặc trưng sâu thành bản đồ dự đoán có độ phân giải cao.
- **Skip connections:** đưa đặc trưng từ các tầng encoder sang tầng decoder tương ứng để bổ sung thông tin định vị đã bị mất hoặc suy giảm qua downsampling.

Một sơ đồ tổng quát:

~~~text
Ảnh đầu vào
    |
    v
Encoder mức 1 ---- skip ----------------------+
    |                                         |
  downsample                                  |
    v                                         |
Encoder mức 2 ---- skip ------------------+   |
    |                                     |   |
  downsample                              |   |
    v                                     |   |
Encoder mức 3 ---- skip --------------+   |   |
    |                                 |   |   |
  downsample                          |   |   |
    v                                 |   |   |
Bottleneck                            |   |   |
    |                                 |   |   |
  upsample                             |   |   |
    +--------------------------------- concat
                                      |
                                    Decoder
                                      |
                               upsample + skip
                                      |
                                  Decoder
                                      |
                               upsample + skip
                                      |
                                  Decoder
                                      |
                                Segmentation
                                  logits
~~~

Sơ đồ thể hiện ý tưởng đối xứng. Một triển khai thực tế có thể dùng số stage, số kênh, phép downsample và kiểu upsample khác nhau.

## 2. Encoder: giảm độ phân giải, tăng ngữ nghĩa

Encoder thường gồm nhiều stage. Mỗi stage có thể chứa hai hoặc nhiều convolution, chuẩn hóa, activation và một phép giảm kích thước.

Một block phổ biến:

~~~text
Input feature
    |
Conv 3x3
    |
Normalization
    |
ReLU
    |
Conv 3x3
    |
Normalization
    |
ReLU
    |
Feature của stage
    |
MaxPool 2x2 hoặc strided convolution
    |
Feature nhỏ hơn, nhiều kênh hơn
~~~

Ví dụ với ảnh đầu vào kích thước 256 × 256:

| Mức | Height × Width | Số kênh ví dụ | Ý nghĩa thường gặp |
|---|---:|---:|---|
| Input | 256 × 256 | 3 | Ảnh RGB |
| Encoder 1 | 256 × 256 | 64 | Cạnh, texture, chi tiết cục bộ |
| Encoder 2 | 128 × 128 | 128 | Mẫu và bộ phận nhỏ |
| Encoder 3 | 64 × 64 | 256 | Cấu trúc có ngữ nghĩa hơn |
| Encoder 4 | 32 × 32 | 512 | Ngữ cảnh rộng |
| Bottleneck | 16 × 16 | 1024 | Biểu diễn sâu |

Đây là ví dụ minh họa, không phải quy tắc bắt buộc. Một số U-Net dùng 4 lần downsample, một số dùng 5 lần; số kênh có thể tăng gấp đôi ở mỗi stage hoặc theo lịch khác.

### 2.1. Receptive field tăng như thế nào?

Mỗi convolution mở rộng vùng đầu vào có thể ảnh hưởng tới một vị trí feature. Downsampling khiến một đơn vị ở tầng sâu tương ứng với vùng rộng hơn trong ảnh gốc. Vì vậy, tầng sâu có thể biểu diễn ngữ cảnh và quan hệ giữa các vùng lớn hơn.

Tuy nhiên, giảm kích thước nhiều quá có thể làm mất thông tin về đối tượng nhỏ hoặc biên mảnh. Skip connection giúp decoder tiếp cận các feature map có độ phân giải cao hơn đã được tính ở encoder.

### 2.2. Chọn cách downsample

Các lựa chọn thường gặp:

- **Max pooling:** lấy giá trị lớn nhất trong cửa sổ; đơn giản và tạo tính bất biến cục bộ ở một mức độ nhất định.
- **Average pooling:** lấy trung bình; có thể giữ tín hiệu tổng quát nhưng làm yếu các kích hoạt nhỏ.
- **Strided convolution:** học bộ lọc và bước lấy mẫu; linh hoạt nhưng thêm tham số và có thể học cách bỏ qua chi tiết.
- **Patch merging:** gộp vùng lân cận trong một số kiến trúc phân cấp dựa trên Transformer.

Không có cách downsample luôn tốt nhất. Với phân đoạn các đối tượng nhỏ, cần kiểm tra số lần giảm kích thước và độ phân giải feature map cuối encoder.

## 3. Bottleneck: vùng biểu diễn sâu nhất

Bottleneck nằm giữa encoder và decoder. Tại đây, feature map thường có kích thước không gian nhỏ nhất và số kênh lớn nhất trong U-Net cơ bản.

Vai trò của bottleneck:

- Tích hợp ngữ cảnh từ vùng lớn của ảnh.
- Mã hóa thông tin ngữ nghĩa trước khi decoder khôi phục lưới không gian.
- Tạo điểm kết nối giữa quá trình nén và quá trình tái tạo.

Bottleneck có thể chỉ là hai convolution như các stage khác, hoặc được mở rộng bằng residual blocks, dilated convolution, attention, ASPP hay Transformer blocks. Những thành phần bổ sung này thay đổi cách thu nhận ngữ cảnh nhưng không làm mất cấu trúc encoder-decoder cốt lõi.

## 4. Decoder: khôi phục độ phân giải

Decoder tăng kích thước không gian qua từng stage. Ở mỗi mức, decoder nhận đặc trưng sâu từ mức trước, upsample lên độ phân giải lớn hơn rồi kết hợp với skip feature từ encoder.

Một block decoder điển hình:

~~~text
Feature decoder ở mức sâu
    |
Upsample x2
    |
Ghép với skip feature encoder
    |
Conv 3x3 + activation
    |
Conv 3x3 + activation
    |
Feature decoder ở mức cao hơn
~~~

### 4.1. Các cách upsample

**Interpolation rồi convolution**

1. Dùng nearest hoặc bilinear interpolation để tăng chiều cao và chiều rộng.
2. Dùng convolution để học cách kết hợp các giá trị sau nội suy.

Ưu điểm là dễ điều khiển kích thước đầu ra và thường tránh được một số artifact do overlap không đều của transposed convolution.

**Transposed convolution**

ConvTranspose2d học trực tiếp phép biến đổi tăng kích thước. Với một chiều, kích thước đầu ra được tính:

$$
L_{\mathrm{out}}=(L_{\mathrm{in}}-1)s-2p+d(k-1)+o+1,
$$

trong đó \(s\) là stride, \(p\) là padding, \(d\) là dilation, \(k\) là kernel size và \(o\) là output padding.

Phương pháp này học được bộ lọc upsample nhưng có thể tạo checkerboard artifacts nếu overlap không đều. Cần chọn kernel/stride phù hợp và quan sát đầu ra.

### 4.2. Tại sao decoder cần nhiều stage?

Nếu bottleneck có kích thước 16 × 16 còn ảnh đầu vào là 256 × 256, decoder cần tăng kích thước qua nhiều mức, ví dụ:

16 → 32 → 64 → 128 → 256.

Mỗi stage kết hợp ngữ nghĩa từ feature sâu với chi tiết ở mức không gian tương ứng. Cách khôi phục dần này giúp mạng xử lý cả ngữ cảnh rộng lẫn cấu trúc nhỏ.

## 5. Skip connection: truyền thông tin định vị

Downsampling giảm số vị trí không gian. Dù tầng sâu có ngữ nghĩa tốt, các chi tiết nhỏ về tọa độ và biên có thể không còn rõ. Skip connection chuyển feature map từ encoder sang decoder ở cùng mức độ phân giải hoặc mức tương ứng.

Trong U-Net gốc, skip connection thường dùng **concatenation theo chiều kênh**:

$$
F_{\mathrm{merge}}=
\operatorname{Concat}_{C}(F_{\mathrm{decoder}},F_{\mathrm{encoder}}).
$$

Sau khi nối, số kênh là tổng số kênh của hai nhánh. Các convolution kế tiếp học cách kết hợp thông tin ngữ nghĩa và định vị.

### 5.1. Concatenation và addition khác nhau thế nào?

| Cách kết hợp | Phép toán | Shape yêu cầu | Đặc điểm |
|---|---|---|---|
| Concatenation | Nối tensor theo chiều channel | Cùng batch, height, width; số kênh có thể khác | Giữ riêng các kênh của hai nhánh; convolution sau đó học cách kết hợp |
| Addition | Cộng từng phần tử | Hai tensor phải có cùng shape | Không tăng số kênh; hai nhánh phải cùng không gian biểu diễn |

**Concatenation** linh hoạt hơn khi encoder và decoder có số kênh khác nhau. Nó làm số kênh đầu vào của convolution kế tiếp tăng lên, nên có thể tăng tham số và compute.

**Addition** tiết kiệm kênh hơn nhưng cần hai nhánh có cùng số kênh. Có thể thêm convolution 1 × 1 để chiếu một nhánh về số kênh phù hợp trước khi cộng. Phép cộng thường xuất hiện trong residual network và một số biến thể U-Net.

Không nên gọi mọi phép nối giữa encoder và decoder là residual connection. Residual addition và U-Net concatenation là hai cơ chế liên quan nhưng không đồng nhất.

### 5.2. Skip connection không phải copy nguyên ảnh

Skip feature là biểu diễn đã qua một hoặc nhiều convolution, normalization và activation, không nhất thiết là ảnh thô. Nó chứa mẫu cạnh, texture và thông tin không gian được học ở stage encoder.

Decoder dùng các feature này như nguồn thông tin bổ sung. Nó vẫn phải học cách chọn và kết hợp feature phù hợp với mục tiêu phân đoạn.

### 5.3. Shape phải khớp trước khi ghép

Để nối hai tensor theo chiều kênh, batch size và hai chiều không gian phải giống nhau:

$$
F_e\in\mathbb{R}^{B\times C_e\times H\times W},
\quad
F_d\in\mathbb{R}^{B\times C_d\times H\times W}.
$$

Sau concatenation:

$$
F_{\mathrm{merge}}\in
\mathbb{R}^{B\times(C_e+C_d)\times H\times W}.
$$

Nếu encoder dùng pooling hoặc convolution với padding làm tròn kích thước, ảnh có height/width lẻ có thể khiến các nhánh lệch một pixel. Khi đó có thể:

- Resize decoder feature tới chính xác shape của skip feature.
- Thiết kế padding và stride để kích thước khớp từ đầu.
- Crop feature theo một quy ước căn chỉnh rõ ràng, như một số triển khai U-Net gốc.

Không nên crop tùy tiện hoặc resize nhãn mask theo cách làm thay đổi class index. Phải giữ căn chỉnh pixel giữa ảnh, mask và các nhánh feature.

## 6. U-Net: cấu trúc chữ U

U-Net được giới thiệu cho phân đoạn ảnh y sinh. Kiến trúc có nhánh contracting path (encoder) và expansive path (decoder), nối với nhau qua các skip connections cùng mức.

Các đặc điểm tiêu biểu của U-Net cơ bản:

- Encoder dùng các block convolution để trích xuất feature.
- Max pooling giảm kích thước không gian.
- Số kênh thường tăng khi đi sâu.
- Decoder dùng upsampling hoặc transposed convolution.
- Feature encoder được nối vào decoder qua concatenation.
- Tầng cuối dùng convolution 1 × 1 để ánh xạ số kênh thành số lớp cần dự đoán.

### 6.1. Sơ đồ shape minh họa

Với ảnh 256 × 256 và 4 lần downsample:

~~~text
Encoder                                  Decoder

256 x 256 x 64  ----------------------> 256 x 256 x 64
      |                                      ^
      v                                      |
128 x 128 x 128 ----------------------> 128 x 128 x 128
      |                                      ^
      v                                      |
64 x 64 x 256 ------------------------> 64 x 64 x 256
      |                                      ^
      v                                      |
32 x 32 x 512 ------------------------> 32 x 32 x 512
      |                                      ^
      v                                      |
16 x 16 x 1024  <--- bottleneck -------------+
~~~

Các mũi tên skip biểu thị feature encoder được đưa sang decoder tương ứng. Số kênh sau concatenation có thể lớn hơn số kênh decoder trước khi ghép; convolution kế tiếp thường giảm hoặc biến đổi số kênh theo thiết kế.

### 6.2. U-Net gốc và các triển khai hiện đại

U-Net gốc dùng convolution không padding trong một số cấu hình, làm kích thước feature giảm sau mỗi convolution. Khi nối skip, feature encoder có thể cần crop để khớp với decoder. Nhiều triển khai hiện đại dùng padding để giữ kích thước trong mỗi block và nội suy decoder tới đúng shape skip feature.

Hai cách đều có thể đúng nếu căn chỉnh nhất quán. Khi đọc một implementation, không nên mặc định mọi U-Net đều giữ nguyên height/width sau từng convolution.

## 7. Ví dụ PyTorch: xây dựng U-Net đơn giản

Ví dụ sau tạo U-Net cho phân đoạn đa lớp 2D. Mạng dùng hai convolution trong mỗi block, max pooling để downsample và bilinear interpolation để upsample. Decoder được resize tới shape skip feature nên xử lý được ảnh có kích thước lẻ trong các stage.

### 7.1. Convolution block

~~~python
import torch
from torch import nn
import torch.nn.functional as F

class DoubleConv(nn.Module):
    def __init__(self, in_channels, out_channels):
        super().__init__()
        self.block = nn.Sequential(
            nn.Conv2d(
                in_channels, out_channels,
                kernel_size=3, padding=1, bias=False,
            ),
            nn.BatchNorm2d(out_channels),
            nn.ReLU(inplace=True),
            nn.Conv2d(
                out_channels, out_channels,
                kernel_size=3, padding=1, bias=False,
            ),
            nn.BatchNorm2d(out_channels),
            nn.ReLU(inplace=True),
        )

    def forward(self, x):
        return self.block(x)
~~~

Mỗi block giữ nguyên height/width nhờ kernel 3 và padding 1. Số kênh đầu ra do cấu hình quyết định. BatchNorm là lựa chọn phổ biến, nhưng với batch rất nhỏ có thể cân nhắc GroupNorm hoặc InstanceNorm tùy dữ liệu.

### 7.2. Up block có concatenation

~~~python
class UpBlock(nn.Module):
    def __init__(self, decoder_channels, skip_channels, out_channels):
        super().__init__()
        self.conv = DoubleConv(
            decoder_channels + skip_channels,
            out_channels,
        )

    def forward(self, decoder_x, skip_x):
        decoder_x = F.interpolate(
            decoder_x,
            size=skip_x.shape[-2:],
            mode="bilinear",
            align_corners=False,
        )
        x = torch.cat([skip_x, decoder_x], dim=1)
        return self.conv(x)
~~~

Điểm then chốt là dùng size bằng shape không gian của skip feature để bảo đảm hai nhánh có cùng chiều cao và chiều rộng. Nếu dùng scale factor bằng 2, kích thước có thể lệch khi đầu vào có số pixel lẻ hoặc do quy tắc làm tròn ở encoder.

### 7.3. Toàn bộ U-Net

~~~python
class UNet(nn.Module):
    def __init__(self, in_channels=3, num_classes=2, base_channels=32):
        super().__init__()
        c1 = base_channels
        c2 = base_channels * 2
        c3 = base_channels * 4
        c4 = base_channels * 8
        c5 = base_channels * 16

        self.enc1 = DoubleConv(in_channels, c1)
        self.enc2 = DoubleConv(c1, c2)
        self.enc3 = DoubleConv(c2, c3)
        self.enc4 = DoubleConv(c3, c4)
        self.pool = nn.MaxPool2d(kernel_size=2, stride=2)

        self.bottleneck = DoubleConv(c4, c5)

        self.up4 = UpBlock(c5, c4, c4)
        self.up3 = UpBlock(c4, c3, c3)
        self.up2 = UpBlock(c3, c2, c2)
        self.up1 = UpBlock(c2, c1, c1)

        self.head = nn.Conv2d(c1, num_classes, kernel_size=1)

    def forward(self, x):
        e1 = self.enc1(x)
        e2 = self.enc2(self.pool(e1))
        e3 = self.enc3(self.pool(e2))
        e4 = self.enc4(self.pool(e3))

        b = self.bottleneck(self.pool(e4))

        d4 = self.up4(b, e4)
        d3 = self.up3(d4, e3)
        d2 = self.up2(d3, e2)
        d1 = self.up1(d2, e1)

        return self.head(d1)

model = UNet(in_channels=3, num_classes=4, base_channels=32)
images = torch.randn(2, 3, 255, 257)
logits = model(images)
print(logits.shape)  # [2, 4, 255, 257]
~~~

Với bốn lần max pooling, kích thước không gian giảm qua các quy tắc pooling của PyTorch. Decoder nội suy trực tiếp tới shape của skip feature ở mỗi stage, do đó đầu ra cuối cùng khớp kích thước feature encoder đầu tiên và ảnh đầu vào trong ví dụ này.

### 7.4. Kiểm tra shape từng stage

Trong quá trình phát triển, có thể in shape hoặc dùng hook để xác nhận:

~~~python
def print_shape(name):
    def hook(module, inputs, output):
        print(name, tuple(output.shape))
    return hook

model = UNet(in_channels=3, num_classes=4, base_channels=16)
handles = [
    model.enc1.register_forward_hook(print_shape("enc1")),
    model.enc2.register_forward_hook(print_shape("enc2")),
    model.enc3.register_forward_hook(print_shape("enc3")),
    model.enc4.register_forward_hook(print_shape("enc4")),
    model.bottleneck.register_forward_hook(print_shape("bottleneck")),
]

with torch.no_grad():
    output = model(torch.randn(1, 3, 255, 257))

for handle in handles:
    handle.remove()
~~~

Hook giúp tìm stage đầu tiên tạo ra shape không như mong đợi. Sau khi kiểm tra, nên gỡ hook để tránh giữ tham chiếu không cần thiết trong các lần chạy tiếp theo.

## 8. Đầu ra và loss cho phân đoạn ảnh

U-Net thường tạo tensor logits có shape:

$$
[B,C,H,W],
$$

trong đó \(B\) là batch size, \(C\) là số lớp và \(H,W\) là kích thước ảnh.

Tầng cuối của ví dụ dùng convolution 1 × 1 để ánh xạ feature channel thành logits theo lớp tại từng pixel. Không áp dụng softmax trong forward khi dùng CrossEntropyLoss, vì loss này nhận logits và thực hiện phép tính log-softmax nội bộ.

### 8.1. Phân đoạn đa lớp

Với \(C\) lớp loại trừ lẫn nhau, target thường là tensor số nguyên có shape \([B,H,W]\), mỗi pixel chứa class index từ 0 đến \(C-1\).

~~~python
model = UNet(in_channels=3, num_classes=4)
images = torch.randn(2, 3, 256, 256)
mask = torch.randint(0, 4, (2, 256, 256))

logits = model(images)
loss = nn.CrossEntropyLoss()(logits, mask)
loss.backward()
~~~

Nếu có pixel không được gán nhãn, có thể dùng ignore index phù hợp với mã nhãn trong dataset. Cần bảo đảm nhãn target không chứa giá trị ngoài miền lớp hợp lệ, ngoại trừ ignore index.

### 8.2. Phân đoạn nhị phân

Với một lớp foreground và background, có thể dùng một logit mỗi pixel:

~~~python
model = UNet(in_channels=3, num_classes=1)
images = torch.randn(2, 3, 256, 256)
mask = torch.randint(0, 2, (2, 1, 256, 256)).float()

logits = model(images)
loss = nn.BCEWithLogitsLoss()(logits, mask)
loss.backward()
~~~

BCEWithLogitsLoss kết hợp sigmoid và binary cross-entropy theo cách ổn định số. Khi suy luận, áp dụng sigmoid rồi chọn threshold để tạo mask nhị phân. Threshold 0.5 là lựa chọn mặc định thường gặp, nhưng có thể cần hiệu chỉnh trên validation set theo mục tiêu ứng dụng.

### 8.3. Dice loss và mất cân bằng lớp

Trong ảnh y tế hoặc ảnh công nghiệp, foreground có thể chiếm diện tích rất nhỏ so với background. Cross entropy hoặc BCE có thể bị chi phối bởi số lượng pixel background. Dice loss tập trung hơn vào độ chồng lấp giữa dự đoán và nhãn:

$$
\operatorname{Dice}(P,G)=
\frac{2\sum_i P_iG_i+\epsilon}
{\sum_i P_i+\sum_i G_i+\epsilon}.
$$

$$
L_{\mathrm{Dice}}=1-\operatorname{Dice}(P,G).
$$

Với phân đoạn đa lớp, có thể tính Dice riêng cho từng lớp rồi macro-average hoặc dùng trọng số theo lớp. Cần xác định cách xử lý lớp vắng mặt trong một ảnh, smoothing term và cách gộp theo batch.

Một loss kết hợp có thể là:

$$
L=L_{\mathrm{CE}}+\lambda L_{\mathrm{Dice}},
$$

trong đó \(\lambda\) là hệ số được chọn bằng validation. Không có một giá trị \(\lambda\) tốt cho mọi dataset.

## 9. Đánh giá chất lượng phân đoạn

Accuracy theo pixel có thể gây hiểu nhầm khi background chiếm phần lớn ảnh. Nên dùng metric phản ánh vùng foreground và biên theo mục tiêu:

### 9.1. Intersection over Union (IoU)

Với một lớp:

$$
\operatorname{IoU}=
\frac{|P\cap G|}{|P\cup G|},
$$

trong đó \(P\) là tập pixel dự đoán thuộc lớp và \(G\) là tập pixel ground truth.

### 9.2. Dice coefficient

$$
\operatorname{Dice}=
\frac{2|P\cap G|}{|P|+|G|}.
$$

IoU và Dice đều đo mức chồng lấp; Dice thường có giá trị số cao hơn IoU trên cùng một cặp mask. Không nên so sánh hai con số như thể chúng là cùng metric.

### 9.3. Pixel accuracy và boundary metrics

- **Pixel accuracy:** tỷ lệ pixel được phân loại đúng; hữu ích nhưng dễ bị background chi phối.
- **Mean IoU:** tính IoU từng lớp rồi lấy trung bình; cho mỗi lớp trọng số như nhau nếu dùng macro mean.
- **Dice theo lớp:** hữu ích khi cần quan sát riêng từng lớp, đặc biệt foreground hiếm.
- **Boundary F-score/Boundary IoU:** đánh giá chất lượng biên khi sai lệch vài pixel có ý nghĩa lớn.

Nên báo metric theo lớp, macro average và cách xử lý lớp không xuất hiện trong ground truth. Với dữ liệu có nhiều ảnh cùng một bệnh nhân hoặc cùng một đối tượng, split phải tránh rò rỉ giữa train và test.

## 10. Biến thể của U-Net và kết nối bỏ qua

U-Net cơ bản là một điểm khởi đầu, không phải thiết kế duy nhất.

### 10.1. U-Net với residual blocks

Thay block hai convolution bằng residual block:

$$
y=F(x)+x,
$$

hoặc chiếu shortcut bằng convolution 1 × 1 nếu số kênh/shape khác. Residual path giúp gradient truyền qua mạng sâu và cho phép block học phần hiệu chỉnh so với shortcut.

### 10.2. Attention U-Net

Attention gate có thể dùng tín hiệu decoder để điều chỉnh feature encoder trước khi đưa vào skip connection. Mục tiêu là giảm ảnh hưởng của vùng không liên quan và nhấn mạnh vùng có ích cho dự đoán. Attention gate làm tăng độ phức tạp và không bảo đảm cải thiện trên mọi dữ liệu.

### 10.3. U-Net++

U-Net++ dùng các đường kết nối lồng nhau giữa encoder và decoder ở nhiều mức, tạo các đường dẫn đặc trưng có độ sâu khác nhau. Các node trung gian kết hợp feature map cùng độ phân giải để giảm khoảng cách ngữ nghĩa giữa hai nhánh.

### 10.4. 3D U-Net

Với volume y khoa hoặc dữ liệu không gian ba chiều, có thể thay Conv2d/MaxPool2d bằng Conv3d/MaxPool3d và dùng tensor dạng \([B,C,D,H,W]\). Skip connection lúc này phải khớp cả depth, height và width. Chi phí bộ nhớ tăng đáng kể, nên patch-based training thường được dùng.

### 10.5. Encoder pretrained

Encoder của U-Net có thể được thay bằng ResNet, EfficientNet hoặc một backbone thị giác pretrained. Decoder nhận feature ở nhiều stage của backbone. Cần kiểm tra stride, số kênh và vị trí feature tap; không phải backbone nào cũng có đúng bốn mức như U-Net cơ bản.

## 11. Những vấn đề thực tế khi huấn luyện U-Net

### 11.1. Batch size nhỏ

Ảnh lớn hoặc volume 3D khiến batch size nhỏ. BatchNorm có thể ước lượng thống kê kém ổn định khi batch quá nhỏ hoặc phân phối mỗi batch thay đổi mạnh. Có thể cân nhắc GroupNorm hoặc InstanceNorm, nhưng cần kiểm chứng trên validation.

### 11.2. Augmentation

Các phép biến đổi thường dùng:

- Lật ngang/dọc nếu hợp lý với miền dữ liệu.
- Xoay, scale, crop và elastic deformation trong một số bài toán.
- Thay đổi brightness, contrast, noise hoặc màu ảnh.

**Ảnh và mask phải được biến đổi đồng bộ về hình học.** Với ảnh liên tục có thể dùng bilinear/bicubic; với mask class-index phải dùng nearest-neighbor để không tạo nhãn mới ngoài các class index hợp lệ.

### 11.3. Patch-based training và suy luận ảnh lớn

Khi ảnh lớn hơn khả năng bộ nhớ, có thể cắt ảnh thành patch để huấn luyện. Khi suy luận, chia ảnh thành các tile có overlap, chạy mô hình từng tile rồi ghép logits hoặc xác suất về ảnh gốc.

Vùng biên patch có thể thiếu ngữ cảnh; dùng overlap và cửa sổ blending giúp giảm đường nối giữa các tile. Cần định nghĩa rõ cách xử lý padding và loại bỏ vùng biên kém tin cậy.

### 11.4. Kiểm soát overfitting và chọn checkpoint

U-Net có thể overfit nếu dataset nhỏ, nhãn nhiễu hoặc augmentation chưa phù hợp. Theo dõi loss train/validation và metric theo lớp; dùng weight decay, augmentation, early stopping hoặc pretrained encoder khi phù hợp.

Chọn checkpoint theo validation metric đã xác định trước. Không chọn cấu hình dựa trên test set nhiều lần, vì điều đó làm rò rỉ thông tin đánh giá cuối.

## 12. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ dùng bottleneck, bỏ skip connection | Biên và chi tiết nhỏ có thể bị mất | Kết hợp feature encoder ở các mức tương ứng |
| Ghép tensor khác height/width | Runtime shape error hoặc căn chỉnh sai | Resize tới shape skip hoặc thiết kế padding nhất quán |
| Cộng hai nhánh có số kênh khác nhau | Không thực hiện được phép cộng | Chiếu kênh bằng convolution 1 × 1 hoặc dùng concatenation |
| Quên tính số kênh sau concatenation | Sai in_channels của convolution tiếp theo | Dùng tổng số kênh encoder và decoder |
| Dùng bilinear cho mask class-index | Sinh giá trị nhãn phân số | Dùng nearest cho target mask rời rạc |
| Áp dụng softmax trước CrossEntropyLoss | Tính loss sai cách hoặc giảm ổn định số | Đưa logits thẳng vào CrossEntropyLoss |
| Dùng accuracy pixel làm metric duy nhất | Background lớn che lỗi foreground | Báo Dice, IoU và metric theo lớp |
| Không đồng bộ augmentation ảnh/mask | Pixel ảnh không còn khớp nhãn | Dùng cùng phép biến đổi hình học |
| Downsample quá nhiều | Đối tượng nhỏ biến mất trong feature map | Giảm số lần pooling, tăng độ phân giải hoặc dùng đa tỉ lệ |
| Cắt feature tùy tiện để khớp shape | Dịch tọa độ và làm sai biên | Xác định quy tắc padding/crop và căn chỉnh rõ ràng |
| Dùng BatchNorm với batch rất nhỏ mà không kiểm tra | Thống kê chuẩn hóa không ổn định | Thử GroupNorm/InstanceNorm và so sánh |
| Chia train/test theo patch ngẫu nhiên từ cùng ảnh | Rò rỉ dữ liệu, metric quá lạc quan | Chia theo ảnh, bệnh nhân, mẫu hoặc đối tượng độc lập |

## 13. Quy trình thực nghiệm cho một bài toán phân đoạn

Một quy trình có thể áp dụng:

1. **Xác định đơn vị dữ liệu:** ảnh, volume, bệnh nhân, đối tượng hoặc cảnh; thiết kế split ở đúng cấp độ độc lập.
2. **Kiểm tra mask:** class index, vùng ignore, pixel chưa gán nhãn, mất cân bằng và chất lượng biên.
3. **Tạo baseline:** U-Net nhỏ với số stage và base channels phù hợp bộ nhớ.
4. **Kiểm tra shape:** dùng ảnh có cả kích thước chẵn và lẻ, xác nhận logits khớp mask.
5. **Chọn loss:** CE cho đa lớp, BCEWithLogits cho nhị phân, cân nhắc Dice/Focal hoặc class weighting khi mất cân bằng.
6. **Chọn metric:** Dice/IoU theo lớp, macro average và boundary metric nếu biên quan trọng.
7. **Huấn luyện:** theo dõi train/validation, learning rate, thời gian, memory và checkpoint.
8. **Phân tích lỗi:** xem false positive, false negative, đối tượng nhỏ, biên mảnh và nhóm dữ liệu khó.
9. **Ablation:** so sánh có/không skip, concat/add, số stage, upsampling, normalization hoặc encoder pretrained.
10. **Đánh giá cuối:** khóa cấu hình bằng validation rồi chạy test theo giao thức đã định.

Ví dụ ma trận ablation:

| Thí nghiệm | Skip connection | Upsampling | Mục tiêu |
|---|---|---|---|
| A | Không | Bilinear + conv | Đo tác động của skip |
| B | Concatenation | Bilinear + conv | U-Net baseline |
| C | Addition sau projection | Bilinear + conv | So sánh kiểu kết hợp |
| D | Concatenation | Transposed convolution | So sánh bộ upsample |
| E | Concatenation | Bilinear + conv, encoder pretrained | Đo tác động pretraining |

Giữ dữ liệu, split, loss, optimizer và ngân sách huấn luyện tương đương. Nếu một cấu hình cần số tham số hoặc compute khác, hãy báo rõ để tránh quy kết mọi thay đổi metric cho skip connection.

## 14. Bài tập tự kiểm tra

1. Nêu vai trò của encoder, bottleneck và decoder trong phân đoạn ảnh.
2. Vì sao một mô hình chỉ dùng bottleneck có thể dự đoán ngữ nghĩa hợp lý nhưng biên mask chưa chính xác?
3. Một skip feature có shape \([B,64,128,128]\), decoder feature có shape \([B,128,128,128]\). Sau concatenation theo chiều channel, shape là gì?
4. Hai feature map có cùng batch và spatial dimensions nhưng số kênh khác nhau. Có thể cộng trực tiếp không? Nêu một cách để thực hiện phép cộng.
5. Vì sao U-Net thường nối feature encoder ở nhiều độ phân giải thay vì chỉ nối feature ở tầng đầu?
6. Một ảnh đầu vào có shape 255 × 257. Vì sao upsample theo scale factor cố định có thể gây lệch shape khi ghép skip? Cách xử lý trong ví dụ PyTorch là gì?
7. Với phân đoạn đa lớp gồm 4 lớp, logits và target thường có shape nào khi dùng CrossEntropyLoss?
8. Khi phân đoạn nhị phân với một logit mỗi pixel, vì sao BCEWithLogitsLoss phù hợp?
9. Dataset có 98% pixel background. Vì sao pixel accuracy cao chưa chắc mô hình phân đoạn foreground tốt?
10. Khi augmentation ảnh có phép xoay và crop, cần xử lý mask thế nào để giữ đúng nhãn?
11. Nêu một ưu điểm và một hạn chế của concat so với addition trong skip connection.
12. Thiết kế một ablation để kiểm tra xem skip connection có cải thiện phân đoạn đối tượng nhỏ hay không.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Encoder trích xuất đặc trưng và giảm kích thước; bottleneck tích hợp biểu diễn sâu/ngữ cảnh; decoder tăng độ phân giải để tạo logits theo pixel.
2. Downsampling làm giảm chi tiết vị trí; tầng sâu ưu tiên ngữ nghĩa và vùng rộng, nên biên mảnh có thể không còn được biểu diễn rõ.
3. \([B,192,128,128]\), vì số kênh sau concat là \(64+128=192\).
4. Không. Có thể chiếu một nhánh về cùng số kênh bằng convolution 1 × 1 rồi cộng.
5. Mỗi mức encoder chứa thông tin ở độ phân giải khác nhau; kết hợp nhiều mức giúp decoder nhận cả chi tiết nông và cấu trúc trung gian.
6. Pooling trên kích thước lẻ có thể làm tròn theo quy tắc riêng, khiến scale factor không khớp. Resize decoder feature tới shape không gian của skip feature giúp shape khớp chính xác.
7. Logits \([B,4,H,W]\); target class index \([B,H,W]\), thường có dtype số nguyên.
8. BCEWithLogitsLoss kết hợp sigmoid và binary cross-entropy ổn định số, nhận logits và target float cùng shape.
9. Mô hình có thể dự đoán background cho gần mọi pixel mà vẫn đạt accuracy cao nhưng bỏ sót foreground; cần Dice/IoU và metric theo lớp.
10. Dùng cùng phép biến đổi hình học cho ảnh và mask; nội suy ảnh bằng phương pháp liên tục, mask class-index bằng nearest.
11. Concat giữ riêng feature hai nhánh và linh hoạt với số kênh khác nhau nhưng làm tăng số kênh/compute. Addition tiết kiệm kênh nhưng cần shape giống nhau và có thể cần projection.
12. So sánh cùng U-Net và recipe, chỉ thay đổi có/không skip; giữ split, seed, loss và compute; báo Dice/IoU riêng cho nhóm ảnh hoặc đối tượng nhỏ, đồng thời xem mask trực quan.

</details>

**Ghi nhớ:** Encoder-decoder kết hợp ngữ cảnh sâu với bản đồ dự đoán có độ phân giải cao. U-Net dùng skip connection để đưa feature ở các mức encoder sang decoder, hỗ trợ khôi phục chi tiết không gian và biên. Concatenation giữ riêng feature hai nhánh, còn addition yêu cầu shape tương thích. Khi triển khai, hãy kiểm tra shape từng stage, căn chỉnh ảnh-mask, chọn loss/metric đúng bài toán và xác nhận lợi ích bằng ablation có kiểm soát.
