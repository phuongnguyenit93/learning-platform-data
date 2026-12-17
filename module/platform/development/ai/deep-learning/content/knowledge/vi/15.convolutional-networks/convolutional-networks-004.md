# Thiết kế CNN cho ảnh một kênh, nhiều kênh và dữ liệu nhiều chiều

> **Chương:** Mạng tích chập  
> **Module:** `AI_DEEP_LEARNING` — thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **số kênh (channels)** với **số chiều không gian/thời gian** của dữ liệu.
2. Xác định đúng shape đầu vào cho `Conv1d`, `Conv2d` và `Conv3d` trong PyTorch.
3. Thiết kế CNN cho ảnh một kênh, ảnh RGB, ảnh đa phổ và dữ liệu có nhiều cảm biến.
4. Chọn giữa convolution 2D, 3D, cách xếp lát cắt thành kênh (2.5D) và convolution phân rã theo chiều.
5. Tính kích thước đầu ra, số tham số và vùng tiếp nhận (receptive field) để dự đoán chi phí kiến trúc.
6. Xử lý đúng chuẩn hóa, thứ tự kênh, padding, mask, augmentation và giới hạn bộ nhớ.
7. Kiểm tra shape, forward, loss và backward bằng ví dụ PyTorch trước khi huấn luyện toàn bộ.

## 1. Phân biệt kênh với chiều dữ liệu

Khi thiết kế CNN, lỗi khái niệm phổ biến nhất là nhầm **channel** với **spatial/temporal dimension**. Chúng có vai trò khác nhau trong phép tích chập.

- **Kênh** biểu diễn các mặt phẳng đặc trưng hoặc phép đo đồng vị trí: R, G, B của ảnh màu; các dải phổ của ảnh vệ tinh; các cảm biến của một trạm đo.
- **Chiều dữ liệu** mô tả trục mà kernel di chuyển: chiều dài thời gian \(L\), chiều cao/rộng \(H,W\), hoặc chiều sâu \(D\) của thể tích.

Ví dụ:

| Dữ liệu | Số kênh | Các chiều mà kernel di chuyển |
|---|---:|---|
| Ảnh xám | 1 | \(H,W\) |
| Ảnh RGB | 3 | \(H,W\) |
| Ảnh đa phổ 13 band | 13 | \(H,W\) |
| Âm thanh mono dạng waveform | 1 | Thời gian \(L\) |
| 8 cảm biến theo thời gian | 8 | Thời gian \(L\) |
| Video RGB | 3 | Thời gian \(T\), chiều cao \(H\), chiều rộng \(W\) |
| Thể tích CT một modality | 1 | \(D,H,W\) |
| Thể tích nhiều modality | \(C\) | \(D,H,W\) |

Một ảnh RGB vẫn là dữ liệu không gian 2D, dù tensor có ba kênh. Ngược lại, một chuỗi thời gian từ 8 cảm biến có 8 kênh nhưng chỉ có một trục thời gian.

### 1.1. Quy ước tensor trong PyTorch

Các lớp convolution chuẩn của PyTorch mặc định dùng định dạng **channels-first**:

| Lớp | Shape đầu vào | Shape đầu ra |
|---|---|---|
| `nn.Conv1d` | \((N,C_{\mathrm{in}},L)\) | \((N,C_{\mathrm{out}},L_{\mathrm{out}})\) |
| `nn.Conv2d` | \((N,C_{\mathrm{in}},H,W)\) | \((N,C_{\mathrm{out}},H_{\mathrm{out}},W_{\mathrm{out}})\) |
| `nn.Conv3d` | \((N,C_{\mathrm{in}},D,H,W)\) | \((N,C_{\mathrm{out}},D_{\mathrm{out}},H_{\mathrm{out}},W_{\mathrm{out}})\) |

Trong đó:

- \(N\): batch size.
- \(C_{\mathrm{in}}\): số kênh đầu vào.
- \(C_{\mathrm{out}}\): số feature maps do lớp tạo ra.
- \(L,H,W,D\): độ dài hoặc kích thước các trục dữ liệu.

Với video, có thể quy ước tensor là \((N,C,T,H,W)\): chiều thời gian \(T\) được đặt ở vị trí trục sâu của `Conv3d`. Với volume CT/MRI, shape thường là \((N,C,D,H,W)\). Lớp convolution chỉ nhìn vị trí các trục, không tự hiểu một trục mang ý nghĩa “thời gian” hay “chiều sâu”.

### 1.2. Kênh đầu vào không phải số kênh đầu ra

Một ảnh xám có \(C_{\mathrm{in}}=1\), nhưng CNN có thể tạo 32 feature maps ở lớp đầu tiên:

\[
1\ \text{kênh đầu vào}
\longrightarrow
32\ \text{feature maps}.
\]

Ảnh RGB có \(C_{\mathrm{in}}=3\), cũng có thể tạo 32 feature maps:

\[
3\ \text{kênh đầu vào}
\longrightarrow
32\ \text{feature maps}.
\]

Số kênh đầu ra là lựa chọn kiến trúc, không phải thuộc tính cố định của ảnh gốc. Các tầng sau thường tăng số feature maps trong khi giảm độ phân giải không gian để cân bằng khả năng biểu diễn và chi phí tính toán.

## 2. Phép tích chập nhiều kênh hoạt động như thế nào?

Với một kernel 2D, một filter đầu ra không chỉ có một ma trận \(k_h\times k_w\) khi ảnh có nhiều kênh. Nó có trọng số trên **mọi kênh đầu vào**.

Với convolution không nhóm, đầu ra tại vị trí \((u,v)\) và kênh \(o\) có dạng:

\[
y_{o,u,v}
=b_o+
\sum_{c=1}^{C_{\mathrm{in}}}
\sum_{i=1}^{k_h}\sum_{j=1}^{k_w}
W_{o,c,i,j}\,x_{c,u+i,v+j}.
\]

Một filter đầu ra tổng hợp thông tin cục bộ từ tất cả kênh đầu vào. Với ảnh RGB, filter có các trọng số riêng cho R, G và B rồi cộng kết quả. Với ảnh đa phổ, filter cũng học cách kết hợp các band phổ.

Điều này không có nghĩa kernel di chuyển dọc theo trục channel như di chuyển qua chiều rộng ảnh. Channel là chiều được **tổng hợp** trong phép tính; các trục không gian là nơi kernel trượt.

### 2.1. Ảnh một kênh

Với ảnh xám \(x\in\mathbb R^{1\times H\times W}\), mỗi filter có shape trọng số \((1,k_h,k_w)\). CNN có thể học cạnh, góc, vùng sáng/tối hoặc cấu trúc texture từ một mặt phẳng cường độ.

Ứng dụng thường gặp:

- Ảnh xám công nghiệp.
- Ảnh X-quang đơn modality.
- Bản đồ độ sâu đơn kênh.
- Ảnh mask hoặc heatmap một kênh (nếu tác vụ và cách biểu diễn phù hợp).

Một kênh không có nghĩa dữ liệu đơn giản; ảnh xám có thể chứa cấu trúc rất phức tạp.

### 2.2. Ảnh nhiều kênh

Với RGB, filter có trọng số trên ba kênh. Với dữ liệu đa phổ, mỗi band có thể biểu diễn một dải bước sóng hoặc phép đo vật lý riêng. CNN học cả pattern không gian lẫn tổ hợp kênh.

Ví dụ ảnh vệ tinh 13 band:

\[
x\in\mathbb R^{13\times H\times W}.
\]

Lớp đầu tiên có thể là `nn.Conv2d(in_channels=13, out_channels=32, ...)`. Không được khai báo `in_channels=3` chỉ vì đã quen với ảnh RGB.

Nếu mỗi kênh có đơn vị hoặc miền giá trị khác nhau, cần thiết kế chuẩn hóa phù hợp từng band. Chuẩn hóa toàn tensor bằng một mean/std chung có thể làm mất ý nghĩa vật lý hoặc khiến một số band chi phối.

### 2.3. Nhiều nguồn modality không phải lúc nào cũng nên ghép kênh ngay

Có thể ghép ảnh RGB và bản đồ độ sâu thành 4 kênh nếu chúng đã được căn chỉnh không gian và việc trộn sớm là hợp lý. Nhưng nếu hai modality có đặc tính khác nhau (ảnh, nhiệt, radar, mask tin cậy), một kiến trúc hai nhánh có thể tốt hơn:

~~~mermaid
flowchart LR
    A["Ảnh RGB"] --> B["CNN nhánh ảnh"]
    C["Bản đồ độ sâu"] --> D["CNN nhánh độ sâu"]
    B --> E["Fusion / concat / attention"]
    D --> E
    E --> F["Head dự đoán"]
~~~

Ghép kênh sớm (early fusion) tiết kiệm một số thành phần nhưng yêu cầu dữ liệu căn chỉnh tốt và cho phép filter đầu tiên trộn các modality ngay từ đầu. Fusion muộn (late fusion) giữ biểu diễn riêng lâu hơn, đổi lại tăng tham số và chi phí. Có thể thử cả hai như các giả thuyết kiến trúc riêng.

## 3. Chọn Conv1d, Conv2d hay Conv3d?

Lựa chọn phụ thuộc vào cấu trúc lân cận có ý nghĩa trong dữ liệu, không phụ thuộc tên tệp hoặc số lượng trường đầu vào.

### 3.1. Conv1d cho tín hiệu và chuỗi

Input của `Conv1d` có shape \((N,C,L)\). Ví dụ:

- Âm thanh mono: \((N,1,L)\).
- Âm thanh stereo: \((N,2,L)\).
- 8 cảm biến theo thời gian: \((N,8,L)\).
- Chuỗi đặc trưng văn bản ở cấp frame/token: \((N,C,L)\), nếu kiến trúc và biểu diễn phù hợp.

Một kernel kích thước \(k\) trượt dọc trục \(L\) và tổng hợp các kênh đầu vào. Nếu dữ liệu cảm biến có 8 đại lượng đo, chúng là 8 channels, không phải chiều dài chuỗi 8.

Với dự báo tương lai, cần chú ý **causal convolution**: dự đoán tại thời điểm \(t\) chỉ được phụ thuộc vào \(x_{\leq t}\). Padding đối xứng mặc định có thể nhìn thấy phần tử tương lai nếu dùng sai trong forecasting. Có thể dùng left padding hoặc cấu trúc causal được kiểm chứng.

### 3.2. Conv2d cho ảnh và lưới 2D

Input có shape \((N,C,H,W)\). Kernel di chuyển đồng thời trên hai trục không gian. Đây là lựa chọn chuẩn cho:

- Ảnh xám, RGB, đa phổ.
- Bản đồ nhiệt hoặc bản đồ độ sâu.
- Spectrogram/mel-spectrogram được biểu diễn như lưới 2D.
- Bản đồ không gian có cấu trúc lân cận đều.

Khi dùng Conv2d trên spectrogram, trục thời gian và tần số có ý nghĩa khác nhau. Kernel vuông \(3\times3\) giả định cùng một vùng lân cận theo hai trục; có thể cần kernel bất đối xứng hoặc stride khác nhau nếu đặc tính thời gian/tần số không giống nhau.

### 3.3. Conv3d cho thể tích hoặc video

Input có shape \((N,C,D,H,W)\). Kernel trượt theo ba trục. Ứng dụng:

- Thể tích CT/MRI: \(D,H,W\) là các chiều không gian.
- Video: thường dùng \(T,H,W\) làm ba trục convolution.
- Dữ liệu khoa học có lưới ba chiều.

Với video RGB, ví dụ tensor \((N,3,T,H,W)\): 3 là channel màu; \(T,H,W\) là các chiều tích chập. Với volume CT một modality, tensor \((N,1,D,H,W)\).

Conv3d có thể học đặc trưng không gian-thời gian cùng lúc nhưng thường tốn bộ nhớ và tính toán hơn Conv2d. Nếu số frame hoặc voxel lớn, cần cân nhắc clip ngắn, patch, kernel factorized hoặc kiến trúc 2D + temporal module.

### 3.4. Dữ liệu có hơn ba trục

Các lớp tích chập chuẩn trong PyTorch cung cấp Conv1d, Conv2d và Conv3d. Dữ liệu có nhiều trục hơn không tự động có nghĩa phải tạo một Conv4d/Conv5d. Hãy xem mỗi trục mang cấu trúc gì:

- Có thể gộp một số trục thành channel nếu quan hệ của chúng phù hợp với cách biểu diễn đó.
- Có thể xử lý từng lát/khung bằng CNN 2D rồi dùng RNN/Transformer theo trục còn lại.
- Có thể phân rã kernel thành các phép tích chập tuần tự.
- Có thể dùng phép toán tensor tùy chỉnh hoặc kiến trúc chuyên biệt nếu cần tích chập N chiều thực sự.

Gộp trục thành channel làm mất tính chất trượt/tương đương tịnh tiến theo trục đó; chỉ làm khi đó là giả định hợp lý.

## 4. Công thức kích thước đầu ra và số tham số

### 4.1. Kích thước đầu ra của convolution

Với một trục đầu vào có kích thước \(L_{\mathrm{in}}\), kernel \(K\), padding \(P\), stride \(S\), dilation \(D\):

\[
\boxed{
L_{\mathrm{out}}=
\left\lfloor
\frac{L_{\mathrm{in}}+2P-D(K-1)-1}{S}+1
\right\rfloor
}
\]

Công thức áp dụng riêng cho từng trục. Với Conv2d, tính cho \(H\) và \(W\); với Conv3d, tính cho \(D,H,W\).

- **Kernel:** kích thước vùng cục bộ được kết hợp.
- **Stride:** bước dịch kernel; stride lớn thường giảm độ phân giải.
- **Padding:** phần đệm ở biên; `padding=0` là valid convolution.
- **Dilation:** khoảng cách giữa các phần tử kernel; dilation lớn mở rộng receptive field mà không tăng số trọng số.

Với stride 1 và padding phù hợp, kích thước có thể được giữ gần như không đổi. Không nên giả định `padding="same"` luôn có cùng hành vi cho mọi kernel, stride và phiên bản backend; hãy kiểm tra shape thực tế.

### 4.2. Số tham số

Với convolution không nhóm, kernel có \(d\) chiều và kích thước \((k_1,\ldots,k_d)\):

\[
P_{\mathrm{conv}}
=C_{\mathrm{out}}C_{\mathrm{in}}
\prod_{j=1}^{d}k_j
+\begin{cases}
C_{\mathrm{out}},&\text{nếu có bias}\\
0,&\text{nếu không có bias.}
\end{cases}
\]

Với grouped convolution có \(G\) nhóm:

\[
P_{\mathrm{group}}
=C_{\mathrm{out}}\frac{C_{\mathrm{in}}}{G}
\prod_j k_j
+\text{bias terms}.
\]

Điều kiện chia nhóm: \(C_{\mathrm{in}}\) và \(C_{\mathrm{out}}\) phải chia hết cho \(G\).

### 4.3. Ví dụ tính tham số

Một Conv2d nhận ảnh RGB, tạo 32 feature maps, kernel \(3\times3\), có bias:

\[
P=32\times3\times3\times3+32=896.
\]

Nếu ảnh xám một kênh:

\[
P=32\times1\times3\times3+32=320.
\]

Nếu ảnh 13 band:

\[
P=32\times13\times3\times3+32=3.776.
\]

Số kênh đầu vào tăng làm số tham số tầng đầu tăng tuyến tính theo \(C_{\mathrm{in}}\). Các tầng sau phụ thuộc số feature maps mà kiến trúc tạo ra, không phụ thuộc trực tiếp số band gốc nếu số kênh trung gian đã cố định.

### 4.4. Receptive field

Receptive field là vùng input có thể ảnh hưởng đến một phần tử feature ở tầng hiện tại. Với một trục, ký hiệu \(r_l\) là receptive field và \(j_l\) là khoảng cách giữa hai vị trí feature liền kề quy đổi về input:

\[
j_l=j_{l-1}s_l,
\qquad
r_l=r_{l-1}+(k_l-1)d_lj_{l-1}.
\]

Khởi đầu \(r_0=1,j_0=1\). Stride và dilation làm vùng quan sát mở rộng nhanh hơn. Trong 2D/3D, tính riêng cho từng trục nếu kernel/stride khác nhau.

Receptive field lớn có thể giúp mô hình nhận biết cấu trúc toàn cục, nhưng giảm độ phân giải quá sớm có thể làm mất chi tiết nhỏ. Cần chọn theo kích thước đối tượng và mức độ phụ thuộc không gian/thời gian của tác vụ.

## 5. Thiết kế CNN cho ảnh một kênh

### 5.1. Shape dữ liệu grayscale

Một ảnh xám thường được đọc thành \((H,W)\). Sau khi gom thành batch, tensor có thể là \((N,H,W)\). PyTorch `Conv2d` cần trục channel, nên phải đưa về:

\[
(N,1,H,W).
\]

Ví dụ:

~~~python
import torch
from torch import nn

images = torch.randn(16, 128, 128)  # (N, H, W)
images = images.unsqueeze(1)        # (N, 1, H, W)

conv = nn.Conv2d(
    in_channels=1,
    out_channels=16,
    kernel_size=3,
    padding=1,
)

features = conv(images)
print(features.shape)  # torch.Size([16, 16, 128, 128])
~~~

Nếu ảnh đã có shape \((N,1,H,W)\), không thêm một channel dimension nữa. Nếu dữ liệu là \((N,H,W,1)\), cần hoán vị về channels-first:

~~~python
# NHWC -> NCHW
images_nchw = images_nhwc.permute(0, 3, 1, 2).contiguous()
~~~

### 5.2. Ví dụ CNN phân loại ảnh xám

~~~python
import torch
from torch import nn

class GrayCNN(nn.Module):
    def __init__(self, num_classes=10):
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv2d(1, 16, kernel_size=3, padding=1),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(2),
            nn.Conv2d(16, 32, kernel_size=3, padding=1),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(2),
            nn.AdaptiveAvgPool2d((1, 1)),
        )
        self.classifier = nn.Linear(32, num_classes)

    def forward(self, x):
        x = self.features(x)
        x = torch.flatten(x, 1)
        return self.classifier(x)

model = GrayCNN(num_classes=10)
x = torch.randn(8, 1, 64, 64)
logits = model(x)
assert logits.shape == (8, 10)
~~~

Mạng này dùng hai lần pooling, mỗi lần giảm một nửa chiều cao và rộng. Adaptive average pooling giúp head không phụ thuộc cố định vào kích thước không gian cuối, trong phạm vi kích thước đầu vào mà các tầng trước xử lý được.

### 5.3. Chuẩn hóa ảnh một kênh

Có thể chuẩn hóa:

\[
x'=\frac{x-\mu}{\sigma+\epsilon}
\]

với \(\mu,\sigma\) tính từ **train split**. Với ảnh y tế, dữ liệu cảm biến hoặc ảnh công nghiệp, miền giá trị có thể mang ý nghĩa vật lý; cần xác định windowing, clipping và normalization theo quy trình chuyên môn. Không fit mean/std trên toàn bộ train + validation + test nếu điều đó làm rò rỉ thông tin từ test.

## 6. Thiết kế CNN cho ảnh RGB và nhiều kênh

### 6.1. RGB

Ảnh RGB có shape channels-first \((N,3,H,W)\). Lớp đầu tiên cần `in_channels=3`:

~~~python
rgb_stem = nn.Conv2d(
    in_channels=3,
    out_channels=32,
    kernel_size=3,
    stride=1,
    padding=1,
)
rgb = torch.randn(8, 3, 224, 224)
rgb_features = rgb_stem(rgb)
assert rgb_features.shape == (8, 32, 224, 224)
~~~

Cần xác minh thứ tự màu. Một số thư viện giải mã ảnh thành BGR, trong khi pretrained model thường mong đợi RGB. Đảo nhầm kênh có thể làm giảm chất lượng dù shape hoàn toàn đúng.

### 6.2. Ảnh đa phổ và số kênh tùy biến

Ví dụ 13 band:

~~~python
multispectral_stem = nn.Conv2d(
    in_channels=13,
    out_channels=32,
    kernel_size=3,
    padding=1,
)
satellite_batch = torch.randn(4, 13, 256, 256)
features = multispectral_stem(satellite_batch)
assert features.shape == (4, 32, 256, 256)
~~~

Không nên giả định 13 band có cùng phân phối hoặc cùng đơn vị. Có thể cần:

- Chuẩn hóa riêng theo band, dùng thống kê train.
- Kiểm tra band bị thiếu, thứ tự band và metadata cảm biến.
- Giữ nhất quán phép resampling/căn chỉnh giữa các band.
- Dùng mask khi một band không có dữ liệu hợp lệ.
- Kiểm tra sự thay đổi cảm biến hoặc mùa vụ giữa train và inference.

Nếu các band có độ phân giải gốc khác nhau, cần định nghĩa cách đưa chúng về lưới chung trước khi ghép kênh; nội suy có thể làm thay đổi thông tin vật lý.

### 6.3. Dùng pretrained RGB backbone cho ảnh một kênh

Một backbone pretrained trên RGB thường có lớp đầu nhận 3 kênh. Có một số cách thích nghi:

1. **Nhân bản ảnh xám thành 3 kênh:** giữ nguyên trọng số đầu vào, nhưng ba kênh chứa thông tin giống nhau. Cách này tiện nhưng tốn bộ nhớ đầu vào hơn và normalization phải được xử lý nhất quán.
2. **Thay convolution đầu bằng một kênh:** có thể khởi tạo trọng số xám bằng tổng hoặc trung bình trọng số RGB, tùy cách chuyển đổi và scale mong muốn.
3. **Giữ stem mới và fine-tune:** khởi tạo lớp đầu mới, còn các tầng sau lấy pretrained weights.
4. **Học projection từ số band mới về 3 kênh:** hữu ích khi muốn tận dụng backbone RGB nhưng cần học phép chiếu phổ.

Nếu tạo một ảnh xám rồi lặp y hệt ở cả R/G/B, phép tương đương tuyến tính ở convolution đầu là dùng tổng trọng số RGB trên channel để tạo kernel một kênh. Dùng trung bình thay tổng làm thay đổi scale activation; có thể cần điều chỉnh normalization hoặc fine-tuning. Đây là khởi tạo, không phải bảo đảm hai mô hình tương đương sau mọi lớp chuẩn hóa/phi tuyến.

### 6.4. Chuyển pretrained RGB sang số kênh khác

Với multispectral input, không có phép ánh xạ duy nhất từ 13 band sang 3 kênh RGB. Một số chiến lược:

- Khởi tạo các trọng số cho band có tương ứng phổ gần với RGB, khởi tạo các band còn lại bằng thống kê/giá trị nhỏ có kiểm soát.
- Dùng một projection \(1\times1\) từ \(C_{\mathrm{in}}\) band về 3 kênh rồi đưa vào backbone pretrained.
- Thay stem đầu bằng convolution nhận \(C_{\mathrm{in}}\) kênh, khởi tạo một phần từ pretrained weights rồi fine-tune.
- Huấn luyện stem mới trên dữ liệu miền đích.

Cần so sánh với baseline khởi tạo ngẫu nhiên hoặc backbone được fine-tune theo cách khác; không coi một mẹo chuyển trọng số là phương pháp tối ưu phổ quát.

## 7. Grouped convolution và depthwise convolution

### 7.1. Grouped convolution

Với `groups=G`, input channels và output channels được chia thành G nhóm. Mỗi nhóm chỉ kết nối với một phần input channels. Điều này giảm số tham số và FLOPs so với convolution dense cùng kích thước.

Ví dụ:

~~~python
grouped = nn.Conv2d(
    in_channels=32,
    out_channels=64,
    kernel_size=3,
    padding=1,
    groups=4,
)
x = torch.randn(2, 32, 64, 64)
y = grouped(x)
assert y.shape == (2, 64, 64, 64)
~~~

Mỗi nhóm nhận 8 input channels và tạo 16 output channels. Các nhóm không trộn thông tin trực tiếp với nhau trong lớp này; nếu cần tương tác toàn bộ kênh, có thể thêm pointwise convolution.

### 7.2. Depthwise separable convolution

Depthwise convolution dùng `groups=C_in`, tức mỗi input channel được tích chập riêng. Pointwise convolution \(1\times1\) sau đó trộn channels.

~~~python
depthwise = nn.Conv2d(
    32, 32, kernel_size=3, padding=1, groups=32
)
pointwise = nn.Conv2d(32, 64, kernel_size=1)

x = torch.randn(2, 32, 64, 64)
y = pointwise(depthwise(x))
assert y.shape == (2, 64, 64, 64)
~~~

Với kernel \(3\times3\), \(C_{\mathrm{in}}=32\), \(C_{\mathrm{out}}=64\):

- Dense conv có \(3\times3\times32\times64=18.432\) trọng số.
- Depthwise + pointwise có \(3\times3\times32+32\times64=2.336\) trọng số (chưa tính bias).

Cấu trúc này thường giảm chi phí nhưng có thể thay đổi năng lực biểu diễn. Số FLOPs thấp hơn không bảo đảm latency thấp hơn trên mọi phần cứng; cần benchmark kernel thực tế.

## 8. CNN cho dữ liệu 2.5D và 3D

### 8.1. Xếp lát cắt thành channels (2.5D)

Với volume có nhiều lát cắt, một cách là lấy \(K\) lát cắt lân cận làm \(K\) channels rồi dùng Conv2d:

\[
x\in\mathbb R^{K\times H\times W}.
\]

Ưu điểm:

- Dùng backbone 2D có sẵn.
- Thường ít tốn bộ nhớ hơn Conv3d.
- Có thể tận dụng pretrained 2D weights ở các tầng sau.

Hạn chế:

- Trục lát cắt được xử lý như channel đầu vào, không có tính chất trượt tương đương tịnh tiến theo chiều đó.
- Mô hình phụ thuộc vào vị trí tương đối của lát cắt trong stack.
- Nếu thay số lát cắt \(K\), stem đầu vào cũng phải thay đổi.
- Quan hệ không gian giữa các lát cắt không được mô hình hóa theo cách giống Conv3d.

2.5D phù hợp khi cần ngữ cảnh lân cận nhưng tài nguyên hạn chế; phải so với 2D và 3D trên cùng split theo bệnh nhân/volume.

### 8.2. Conv3d cho volume

Ví dụ một batch CT một kênh:

~~~python
volume = torch.randn(2, 1, 32, 128, 128)  # (N, C, D, H, W)

conv3d = nn.Conv3d(
    in_channels=1,
    out_channels=8,
    kernel_size=3,
    padding=1,
)
volume_features = conv3d(volume)
assert volume_features.shape == (2, 8, 32, 128, 128)
~~~

Kernel \(3\times3\times3\) kết hợp lân cận trên cả ba chiều. Nếu voxel spacing không đồng nhất, chẳng hạn khoảng cách giữa lát cắt lớn hơn khoảng cách pixel trong mặt phẳng, kernel đẳng hướng có thể không phản ánh đúng cấu trúc vật lý.

### 8.3. Kernel anisotropic

Trong volume y tế, kích thước voxel có thể là \(0{,}7\times0{,}7\times5\) mm. Một kernel \(3\times3\times3\) theo chỉ số voxel không tương ứng vùng vật lý lập phương. Có thể thử kernel \((1,3,3)\) ở tầng đầu để học trong mặt phẳng trước, sau đó tăng phạm vi theo chiều sâu khi biểu diễn đã giảm độ phân giải.

~~~python
anisotropic = nn.Conv3d(
    in_channels=1,
    out_channels=16,
    kernel_size=(1, 3, 3),
    padding=(0, 1, 1),
)
~~~

Lựa chọn phụ thuộc spacing, hướng volume, cách resample và mục tiêu lâm sàng. Nếu resample volume về voxel gần đẳng hướng, vẫn cần kiểm tra interpolation và sự thay đổi chi tiết.

### 8.4. Conv3d cho video

Video RGB thường có shape \((N,3,T,H,W)\):

~~~python
video = torch.randn(2, 3, 16, 112, 112)

video_conv = nn.Conv3d(
    in_channels=3,
    out_channels=32,
    kernel_size=(3, 3, 3),
    stride=(1, 2, 2),
    padding=(1, 1, 1),
)
video_features = video_conv(video)
print(video_features.shape)  # (2, 32, 16, 56, 56)
~~~

Stride không gian 2 giảm H/W còn một nửa, trong khi stride thời gian 1 giữ T. Có thể dùng stride thời gian lớn hơn để giảm số frame ở các tầng sâu. Nếu nhiệm vụ dự đoán tương lai, kiến trúc và cách tạo clip phải ngăn mô hình nhìn frame sau thời điểm dự báo.

### 8.5. Phân rã convolution 3D

Một Conv3d \(3\times3\times3\) có thể được thay bằng các phép tích chập phân rã, ví dụ:

- Conv2d không gian \(1\times3\times3\).
- Conv1d theo thời gian hoặc Conv3d \(3\times1\times1\).

Sơ đồ:

~~~mermaid
flowchart LR
    A["Feature volume / video"] --> B["Spatial convolution 1×3×3"]
    B --> C["Activation / normalization"]
    C --> D["Temporal/depth convolution 3×1×1"]
    D --> E["Feature mới"]
~~~

Phân rã có thể giảm chi phí hoặc tạo inductive bias rõ ràng về không gian và thời gian. Nhưng nó thêm điểm phi tuyến/chuẩn hóa tùy thiết kế và không tương đương toán học với một Conv3d duy nhất trong mọi trường hợp.

### 8.6. Bộ nhớ của Conv3d

Activation có kích thước tỷ lệ với \(N\times C\times D\times H\times W\). Tăng gấp đôi mỗi trục D/H/W làm số phần tử tăng \(2^3=8\) lần nếu các yếu tố khác giữ nguyên. Vì vậy, Conv3d có thể nhanh chóng vượt bộ nhớ GPU.

Biện pháp thực tế:

- Dùng patch/crop thể tích hoặc clip ngắn.
- Giảm batch vật lý và dùng gradient accumulation nếu phù hợp.
- Dùng mixed precision đã kiểm tra độ ổn định.
- Dùng activation checkpointing.
- Giảm số feature maps hoặc stride hợp lý.
- Bucketing theo kích thước volume/clip để giảm padding.
- Đo peak memory trên batch lớn nhất, không chỉ batch trung bình.

## 9. Thiết kế các tầng CNN và head theo mục tiêu

### 9.1. Bộ trích xuất đặc trưng

Một block CNN thường có dạng:

\[
\mathrm{Conv}\rightarrow\mathrm{Norm}\rightarrow
\mathrm{Activation}\rightarrow\mathrm{Downsample}.
\]

Không bắt buộc mọi block phải chứa tất cả thành phần. Ví dụ ResNet dùng skip connections; MobileNet dùng depthwise separable convolution; U-Net giữ skip features giữa encoder và decoder để phục hồi chi tiết không gian.

### 9.2. Classification head

Với phân loại ảnh, sau các tầng convolution có thể dùng:

- Flatten + fully connected: giữ mọi vị trí nhưng có nhiều tham số.
- Global average pooling: tổng hợp mỗi feature map thành một số.
- Adaptive pooling: đưa feature map về kích thước mục tiêu.

Global average pooling giúp head gọn hơn, nhưng có thể mất thông tin vị trí nếu nhiệm vụ cần định vị chính xác.

### 9.3. Segmentation và dense prediction

Với segmentation, output cần giữ/khôi phục kích thước không gian:

~~~mermaid
flowchart TD
    A["Ảnh đầu vào"] --> B["Encoder CNN"]
    B --> C["Feature maps độ phân giải thấp"]
    C --> D["Decoder / upsampling"]
    B --> E["Skip features"]
    E --> D
    D --> F["Logits theo pixel"]
~~~

Cần bảo đảm logits có shape \((N,C,H,W)\) hoặc kích thước mask mục tiêu sau resize/crop. Mask class-index thường là \((N,H,W)\). Resize ảnh có thể dùng bilinear/bicubic; mask nhãn rời rạc thường dùng nearest-neighbor để không tạo class ID trung gian.

### 9.4. Dữ liệu nhiều chiều và head

Với video hoặc volume, head có thể:

- Global average pooling trên \(T,H,W\) hoặc \(D,H,W\).
- Pooling theo không gian rồi dùng temporal model.
- Dự đoán theo từng frame/lát cắt.
- Decoder 3D cho segmentation thể tích.

Cách pooling phải phù hợp đơn vị dự đoán. Nếu cần phát hiện thời điểm sự kiện, pooling toàn video có thể làm mất timestamp; cần head theo frame hoặc sequence model.

## 10. Chuẩn hóa, augmentation và dữ liệu nhiều kênh

### 10.1. Chuẩn hóa theo kênh

Với mỗi channel \(c\):

\[
x'_c=\frac{x_c-\mu_c}{\sigma_c+\epsilon}.
\]

\(\mu_c,\sigma_c\) nên được tính trên train theo chính sách phù hợp. Đối với multispectral, mỗi band có phân phối và đơn vị riêng. Đối với waveform/sensor, chuẩn hóa theo kênh hoặc theo thiết bị có thể hợp lý nhưng phải tránh dùng thống kê từ tương lai hoặc test.

### 10.2. Augmentation phải nhất quán giữa các kênh

Nếu RGB image được flip/crop, phép biến đổi hình học áp dụng đồng bộ lên tất cả channel. Với segmentation, mask phải nhận cùng transform hình học. Với ảnh đa phổ, không nên áp dụng color jitter RGB tùy tiện lên các band vật lý; augmentation phải giữ ý nghĩa của phép đo.

Với video, transform không gian nên nhất quán qua các frame của clip; nếu mỗi frame bị crop ngẫu nhiên khác nhau, mô hình có thể nhìn chuyển động giả. Với volume, transform 3D phải nhất quán qua các lát cắt.

### 10.3. Thiếu kênh và dữ liệu không hợp lệ

Nếu một số mẫu thiếu một band/cảm biến:

- Xác định rõ missing-value representation.
- Dùng mask hoặc cờ thiếu nếu mô hình cần biết.
- Không thay bằng 0 mà không chuẩn hóa/định nghĩa rõ, vì 0 có thể là giá trị hợp lệ.
- Huấn luyện với cơ chế channel dropout/missing modality nếu triển khai cần chịu thiếu kênh.
- Kiểm tra test/inference có cùng chính sách.

### 10.4. BatchNorm và batch nhỏ

BatchNorm ước lượng thống kê từ batch; với batch vật lý nhỏ, đặc biệt trong Conv3d, thống kê có thể nhiễu. Có thể cân nhắc GroupNorm hoặc InstanceNorm, nhưng mỗi loại có giả định và ảnh hưởng riêng. Không đổi normalization giữa các biến thể mà không ghi nhận, vì đó là một thành phần kiến trúc.

## 11. Ví dụ shape cho cả Conv1d, Conv2d và Conv3d

Đoạn code dưới đây kiểm tra ba trường hợp điển hình:

~~~python
import torch
from torch import nn

# 1) Nhiều cảm biến theo thời gian: (batch, channels, length)
sensor = torch.randn(4, 8, 1000)
conv1 = nn.Conv1d(8, 32, kernel_size=7, padding=3)
out1 = conv1(sensor)
assert out1.shape == (4, 32, 1000)

# 2) Ảnh đa phổ: (batch, channels, height, width)
multispectral = torch.randn(2, 13, 128, 128)
conv2 = nn.Conv2d(13, 32, kernel_size=3, padding=1)
out2 = conv2(multispectral)
assert out2.shape == (2, 32, 128, 128)

# 3) Video RGB: (batch, channels, time, height, width)
video = torch.randn(2, 3, 12, 64, 64)
conv3 = nn.Conv3d(
    3, 16,
    kernel_size=(3, 3, 3),
    padding=(1, 1, 1),
)
out3 = conv3(video)
assert out3.shape == (2, 16, 12, 64, 64)

print(out1.shape, out2.shape, out3.shape)
~~~

Điều quan trọng không phải ghi nhớ một shape mẫu, mà là biết trục nào là batch, channel và trục tích chập. Trước khi gọi model, in shape của batch đầu tiên và kiểm tra bằng assertion.

## 12. Các lỗi thiết kế và chẩn đoán thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra/cách xử lý |
|---|---|---|
| `expected input to have 3 channels, but got 1` | Stem khai báo RGB nhưng dữ liệu xám | Đổi `in_channels=1` hoặc chuyển đổi input có chủ đích |
| `expected 13 channels, got 3` | Model multispectral nhưng loader chỉ trả RGB | Kiểm tra dataset, band selection và metadata |
| H/W bị đảo | NHWC đưa vào Conv2d channels-first | `permute(0,3,1,2)` và kiểm tra contiguous |
| Video Conv3d sai shape | Đặt T/H/W sai vị trí | Đảm bảo \((N,C,T,H,W)\) |
| Model chạy nhưng chất lượng rất kém | RGB/BGR lẫn, thứ tự band sai, normalization sai | Kiểm tra vài mẫu sau decode và preprocessing |
| Volume mất chi tiết theo chiều sâu | Resampling/kernel không xét voxel spacing | Kiểm tra spacing, interpolation và kernel anisotropic |
| OOM với Conv3d | Activation volume quá lớn | Giảm patch/batch, checkpointing, mixed precision đã kiểm chứng |
| Segmentation mask có nhãn lạ | Dùng bilinear cho mask class-index | Resize mask bằng nearest-neighbor |
| Dự báo chuỗi quá tốt bất thường | Convolution nhìn sang thời điểm tương lai | Kiểm tra causal padding và split theo thời gian |
| Mô hình đa kênh không chịu được band thiếu | Train và inference có chính sách missing khác nhau | Định nghĩa mask/missing policy và kiểm tra robustness |

### 12.1. Channel mismatch không được chữa bằng reshape tùy tiện

Nếu model cần 3 kênh mà tensor chỉ có 1, `view` hoặc `reshape` không tạo thêm thông tin màu. Chỉ nhân bản grayscale thành ba kênh khi đó là lựa chọn thiết kế có chủ đích. Với ảnh đa phổ, không bỏ band hoặc lặp band chỉ để làm vừa model nếu không có lý do dữ liệu.

### 12.2. Trộn trục sai có thể không gây exception

Một tensor \((N,H,W,C)\) đưa vào Conv2d có thể vẫn chạy nếu \(H\) tình cờ bằng số kênh model mong đợi, nhưng kết quả sai về ngữ nghĩa. Assertion shape phải kiểm tra từng trục, không chỉ số chiều tensor.

### 12.3. Dữ liệu nhiều chiều và leakage

Khi volume được cắt thành nhiều patch hoặc video thành nhiều clip, patch/clip của cùng bệnh nhân, video hoặc recording không nên tự động rải ngẫu nhiên qua train và test nếu mục tiêu là đối tượng mới. CNN có thể học đặc điểm nguồn/đối tượng thay vì tín hiệu cần dự đoán. Chia theo thực thể gốc trước khi cắt patch/clip.

## 13. Quy trình chọn kiến trúc CNN

Một quy trình thiết kế có thể thực hiện theo thứ tự:

1. **Xác định cấu trúc dữ liệu:** số channel, số trục, ý nghĩa từng trục, spacing/time resolution và đơn vị dự đoán.
2. **Kiểm tra dữ liệu gốc:** channel order, đơn vị, missing values, mask và cách chuẩn hóa.
3. **Chọn convolution dimension:** Conv1d cho trục chuỗi, Conv2d cho lưới 2D, Conv3d cho volume/video có cấu trúc lân cận 3D.
4. **Thiết kế stem:** `in_channels` đúng; số feature maps, kernel và stride phù hợp.
5. **Tính output shape và chi phí:** dùng công thức, đo memory/FLOPs/latency trên batch đại diện.
6. **Chọn encoder/head:** classification, segmentation, forecasting hoặc prediction theo frame/voxel.
7. **Kiểm tra một batch:** forward, loss, backward, optimizer step và overfit một batch nhỏ nếu phù hợp.
8. **Đánh giá baseline:** so với mô hình đơn giản và metric validation theo nhóm.
9. **Ablation có giả thuyết:** so 2D/2.5D/3D, dense/depthwise, early/late fusion hoặc kernel anisotropic.
10. **Đánh giá cuối:** khóa cấu hình và test protocol; không dùng test để lựa chọn.

### 13.1. Gợi ý chọn nhanh

| Dữ liệu | Baseline nên thử | Khi nào mở rộng |
|---|---|---|
| Ảnh xám | CNN 2D, `in_channels=1` | Nhiều scale, attention hoặc pretrained backbone |
| RGB | CNN 2D, `in_channels=3` | Pretrained model, augmentation và resolution lớn |
| Multispectral | CNN 2D nhận đúng số band | Band-specific stem, spectral attention hoặc modality branches |
| Chuỗi nhiều cảm biến | Conv1d nhận số sensor channels | Dilated/causal conv, TCN hoặc temporal attention |
| Spectrogram | CNN 2D | Kernel bất đối xứng hoặc model kết hợp thời gian |
| Volume | Conv3d hoặc 2.5D | Anisotropic kernels, patch-based 3D, U-Net 3D |
| Video | 2D CNN + temporal module hoặc Conv3d | Factorized 3D, temporal shift/attention |
| Point cloud/graph | Mạng chuyên biệt theo cấu trúc | Voxelization chỉ khi phù hợp và chấp nhận mất thông tin |

CNN tiêu chuẩn giả định dữ liệu nằm trên lưới đều. Point cloud và graph có quan hệ không gian/đồ thị không đều; không thể áp Conv2d/3d trực tiếp lên thứ tự node tùy ý rồi mong giữ được cấu trúc. Cần kiến trúc point-cloud/GNN hoặc một phép chuyển sang lưới được định nghĩa rõ.

## 14. Bài tập tự kiểm tra

### Bài 1 — Phân biệt channel và dimension

Một batch ảnh vệ tinh có shape \((8,13,256,256)\). Hãy xác định batch size, số channel, H/W và lớp convolution đầu tiên nên nhận bao nhiêu input channels.

### Bài 2 — Sửa shape grayscale

Dataset trả về một batch có shape \((16,64,64)\). Model dùng `nn.Conv2d(1, 32, 3, padding=1)\).

1. Vì sao shape hiện tại chưa đúng quy ước đầu vào?
2. Viết phép biến đổi để thêm channel dimension.
3. Shape sau convolution là gì?

### Bài 3 — Tính tham số

Một `Conv2d` nhận 5 channels, tạo 24 channels, kernel \(3\times3\), có bias. Tính số tham số. Nếu đổi thành `groups=5\), cấu hình `out_channels=24` có hợp lệ không?

### Bài 4 — Video RGB

Tensor video có shape \((4,3,20,112,112)\). Một Conv3d dùng `out_channels=16`, kernel \((3,3,3)\), stride \((1,2,2)\), padding \((1,1,1)\).

1. Ba là số kênh hay số frame?
2. Shape output là bao nhiêu?
3. Nếu dùng kernel \((1,3,3)\), mô hình còn tích chập qua thời gian ở lớp này không?

### Bài 5 — Chọn 2.5D hay 3D

Một volume y tế có 40 lát cắt, mỗi lát \(256\times256\), spacing theo chiều sâu lớn hơn spacing trong mặt phẳng. Nêu một lợi ích và hai hạn chế của việc dùng 5 lát cắt lân cận làm 5 channels cho CNN 2D. Khi nào nên thử Conv3d anisotropic?

### Bài 6 — Dự báo chuỗi thời gian

Một input có 12 cảm biến và 500 timestep, shape \((B,12,500)\). Model Conv1d nhận `in_channels=500`.

1. Có khả năng nhầm trục nào?
2. `in_channels` phù hợp là bao nhiêu?
3. Khi dự báo tương lai, cần chú ý gì về padding?

### Bài 7 — Lỗi segmentation

Ảnh có shape \((B,3,H,W)\), mask có class ID 0, 1, 2. Sau augmentation, mask xuất hiện giá trị 0,4 và 1,7.

Vì sao điều này có thể xảy ra? Cần dùng kiểu interpolation nào cho mask nhãn rời rạc?

### Đáp án và hướng dẫn đối chiếu

**Bài 1.** Batch size \(N=8\), channel \(C=13\), \(H=W=256\). Stem phù hợp là `nn.Conv2d(in_channels=13, ...)`.

**Bài 2.** Tensor thiếu channel axis; `Conv2d` mong đợi \((N,C,H,W)\). Dùng `x = x.unsqueeze(1)`, shape thành \((16,1,64,64)\). Với kernel 3, padding 1, stride 1, output là \((16,32,64,64)\).

**Bài 3.** Dense conv có \(24\times5\times3\times3+24=1.104\) tham số. `groups=5` không hợp lệ vì \(C_{\mathrm{out}}=24\) không chia hết cho 5; cả input và output channels phải chia hết cho số groups.

**Bài 4.** 3 là số channel màu; 20 là số frame. Với stride \((1,2,2)\), padding 1 và kernel 3, output là \((4,16,20,56,56)\). Kernel \((1,3,3)\) không kết hợp lân cận thời gian trong lớp đó; nó chỉ tích chập không gian.

**Bài 5.** Lợi ích: dùng được backbone 2D và thường ít tốn bộ nhớ hơn 3D. Hạn chế: chiều sâu trở thành channel cố định, không có weight sharing/trượt theo lát cắt; mô hình phụ thuộc số lát và vị trí stack. Conv3d anisotropic đáng thử khi ngữ cảnh giữa lát cắt có giá trị và kernel/stride có thể phản ánh spacing không đồng nhất.

**Bài 6.** Có thể đã nhầm 500 timestep với số channel. `in_channels=12`; input shape \((B,12,500)\). Forecasting cần causal/left padding hoặc thiết kế bảo đảm output tại \(t\) không nhìn dữ liệu tương lai.

**Bài 7.** Interpolation bilinear/bicubic đã tạo giá trị pha trộn giữa các class ID. Mask nhãn rời rạc cần nearest-neighbor; transform hình học phải đồng bộ với ảnh.

## 15. Checklist trước khi huấn luyện CNN

- [ ] Phân biệt rõ batch, channel và từng trục không gian/thời gian.
- [ ] Input shape đúng quy ước \((N,C,L)\), \((N,C,H,W)\) hoặc \((N,C,D,H,W)\).
- [ ] `in_channels` bằng số kênh dữ liệu thực tế.
- [ ] Thứ tự channel, đơn vị và normalization được xác minh bằng mẫu gốc.
- [ ] Kích thước đầu ra phù hợp sau kernel, stride, padding và dilation.
- [ ] Số tham số, receptive field và chi phí bộ nhớ được ước lượng.
- [ ] Với multispectral/multimodal, band và modality được căn chỉnh, xử lý missing rõ ràng.
- [ ] Với video/volume, spacing và cấu trúc theo trục thứ ba được cân nhắc.
- [ ] Với forecasting, convolution không nhìn sang thời điểm tương lai.
- [ ] Augmentation áp dụng nhất quán cho các channel/frame/mask liên quan.
- [ ] Mask nhãn rời rạc dùng nearest-neighbor khi resize.
- [ ] Train/validation/test được chia theo thực thể gốc hoặc thời gian phù hợp.
- [ ] Forward, loss, backward và optimizer step chạy được trên batch đại diện.
- [ ] Đã kiểm tra batch có kích thước lớn/khó nhất để phát hiện OOM.
- [ ] So sánh 1D/2D/3D hoặc 2.5D bằng thí nghiệm có kiểm soát và metric phù hợp.

## Kết luận

Thiết kế CNN cho ảnh một kênh, nhiều kênh và dữ liệu nhiều chiều bắt đầu từ việc hiểu đúng **channel axis** và **các trục mà kernel di chuyển**. Conv1d phù hợp với chuỗi, Conv2d với lưới không gian 2D, còn Conv3d với volume hoặc video có cấu trúc lân cận ba chiều. Số kênh đầu vào quyết định cách stem tiếp nhận dữ liệu; số feature maps đầu ra là lựa chọn biểu diễn của kiến trúc.

Không có cấu hình convolution tối ưu cho mọi modality. Ảnh xám, RGB, multispectral, spectrogram, volume CT và video khác nhau về đơn vị, spacing, kích thước, tương quan và chi phí bộ nhớ. Cần tính shape/tham số/receptive field, chuẩn hóa theo dữ liệu train, kiểm tra pipeline trên batch nhỏ và so sánh các thiết kế 2D, 2.5D, 3D hoặc factorized bằng thực nghiệm có kiểm soát. Những kiểm tra này giúp kết quả trên ảnh, âm thanh, chuỗi thời gian và các biểu diễn dạng lưới có thể được diễn giải đúng và tái lập.
