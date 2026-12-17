# Transposed convolution, upsampling và hiện tượng checkerboard

Trong mạng tích chập, bộ mã hóa thường giảm kích thước không gian bằng convolution có stride hoặc pooling. Ở bộ giải mã, mô hình cần tăng độ phân giải để tạo ảnh, mặt nạ phân đoạn, bản đồ đặc trưng hoặc tín hiệu có chiều dài lớn hơn. Có nhiều cách thực hiện việc này: **transposed convolution**, nội suy (*upsampling/interpolation*) rồi convolution, hoặc các phép biến đổi đặc trưng khác.

Transposed convolution có thể học cách tạo ra các giá trị ở độ phân giải cao, nhưng nếu các vị trí đầu ra nhận số lượng đóng góp khác nhau, kết quả có thể xuất hiện **checkerboard artifacts** — các ô sáng/tối hoặc các mẫu lặp dạng bàn cờ. Hiểu rõ công thức kích thước, cơ chế chồng lấp và các lựa chọn upsampling giúp thiết kế bộ giải mã ổn định hơn.

Bài thuộc chương **Mạng tích chập** của module **AI_DEEP_LEARNING**: thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

Sau bài học, người học có thể:

- Giải thích ý nghĩa của phép chuyển vị trong transposed convolution và phân biệt nó với phép nghịch đảo convolution.
- Tính kích thước đầu ra theo kernel, stride, padding, dilation và output padding.
- Mô tả cách các kernel đóng góp vào vị trí đầu ra và vì sao overlap không đều tạo checkerboard.
- Dùng ConvTranspose1d/2d/3d và kiểm tra shape trong PyTorch.
- So sánh transposed convolution với nearest/bilinear upsampling rồi convolution.
- Chọn cấu hình, thiết kế ablation và kiểm tra artifact trên ảnh hoặc tín hiệu sinh ra.

## 1. Transposed convolution là gì?

Convolution thông thường biến một tensor đầu vào có kích thước không gian lớn thành tensor đầu ra. Khi viết convolution dưới dạng một phép biến đổi tuyến tính, có thể biểu diễn:

$$
y = A x,
$$

trong đó \(x\) là vector hóa đầu vào, \(A\) là ma trận thưa được tạo bởi kernel, stride, padding và cách sắp xếp các vị trí, còn \(y\) là vector hóa đầu ra.

**Transposed convolution** thực hiện phép biến đổi với ma trận chuyển vị:

$$
\widetilde{x}=A^\top y.
$$

Trong triển khai thực tế, ta không tạo ma trận \(A\) lớn; framework tính phép toán tương đương bằng cách phân phối các giá trị đầu vào qua kernel và cộng các phần đóng góp tại vị trí chồng lấp.

Điểm quan trọng: \(A^\top\) là **phép chuyển vị**, không phải ma trận nghịch đảo \(A^{-1}\). Vì vậy transposed convolution:

- Không tự khôi phục chính xác đầu vào đã bị convolution giảm kích thước.
- Không đảo ngược được thông tin đã mất do stride, pooling hoặc phép chiếu có hạng thấp.
- Có thể tăng kích thước không gian, nhưng các giá trị đầu ra vẫn được học từ tham số kernel.
- Không cần kernel của nó là nghịch đảo hay đối ngẫu số học của kernel convolution trước đó.

### 1.1. Trực giác bằng ma trận

Giả sử một convolution đơn giản ánh xạ vector 4 chiều sang vector 2 chiều:

$$
A=
\begin{bmatrix}
1&1&0&0\\
0&0&1&1
\end{bmatrix},
\qquad
y=Ax.
$$

Transposed convolution tương ứng với:

$$
A^\top y=
\begin{bmatrix}
1&0\\
1&0\\
0&1\\
0&1
\end{bmatrix}
\begin{bmatrix}y_1\\y_2\end{bmatrix}
=
\begin{bmatrix}y_1\\y_1\\y_2\\y_2\end{bmatrix}.
$$

Phép chuyển vị đưa tín hiệu hai phần tử trở lại một không gian bốn phần tử, nhưng không thể biết hai giá trị ban đầu trong từng cặp có khác nhau hay không. Ví dụ, cả \([1,3,5,7]\) và \([2,2,6,6]\) đều có thể được ánh xạ thành \([4,12]\) theo ma trận \(A\) trên; phép chuyển vị không thể phân biệt các đầu vào đó.

Đây là trực giác về toán tử tuyến tính. Một mạng thực tế còn có bias, phi tuyến, nhiều kênh và các tầng nối tiếp.

## 2. Cơ chế tính: phân phối giá trị rồi cộng overlap

Một cách hình dung transposed convolution trong một chiều:

1. Đặt các giá trị đầu vào cách nhau theo stride, tương đương chèn các vị trí 0 giữa chúng trong một cách diễn giải đơn giản.
2. Mỗi giá trị đầu vào được nhân với các hệ số kernel và đóng góp vào một vùng đầu ra.
3. Những vùng đóng góp chồng lên nhau được **cộng lại**.
4. Bias, padding và các tham số cấu hình quyết định vị trí/phạm vi đầu ra.

Ví dụ một đầu vào một chiều \(x=[a,b,c]\), kernel có ba hệ số \([k_0,k_1,k_2]\) và stride 2. Trước khi xét biên và padding, mỗi phần tử tạo một bản đóng góp:

~~~text
Đầu vào:       a           b           c
Vị trí:        0           2           4

Đóng góp:
              a*k0       b*k0       c*k0
                a*k1       b*k1       c*k1
                  a*k2       b*k2       c*k2

Các giá trị tại cùng vị trí đầu ra được cộng lại.
~~~

Không nên hiểu thao tác “chèn số 0” là một bước bắt buộc mà chương trình phải thực hiện bằng cách tạo tensor lớn. Đây chỉ là trực giác tương đương để hiểu khoảng cách giữa các điểm lấy mẫu; kernel và quy tắc cộng overlap mới là cơ chế cốt lõi.

### 2.1. Công thức kích thước đầu ra

Với một chiều không gian, kích thước đầu ra của transposed convolution trong PyTorch là:

$$
L_{\mathrm{out}}=
(L_{\mathrm{in}}-1)s
-2p
+d(k-1)
+o+1,
$$

trong đó:

- \(L_{\mathrm{in}}\): chiều dài đầu vào.
- \(s\): stride.
- \(p\): padding.
- \(d\): dilation.
- \(k\): kích thước kernel.
- \(o\): output padding.

Với ảnh hai chiều, áp dụng riêng theo chiều cao và chiều rộng:

$$
H_{\mathrm{out}}=
(H_{\mathrm{in}}-1)s_H-2p_H
+d_H(k_H-1)+o_H+1,
$$

$$
W_{\mathrm{out}}=
(W_{\mathrm{in}}-1)s_W-2p_W
+d_W(k_W-1)+o_W+1.
$$

Khi stride, padding, dilation hoặc output padding là tuple, từng thành phần ứng với một chiều không gian.

### 2.2. Ví dụ tính tay

Một tầng có:

- \(L_{\mathrm{in}}=4\)
- \(k=3\)
- \(s=2\)
- \(p=1\)
- \(d=1\)
- \(o=1\)

Khi đó:

$$
L_{\mathrm{out}}
=(4-1)\cdot2-2\cdot1+1\cdot(3-1)+1+1
=8.
$$

Nếu đổi output padding từ 1 thành 0, chiều dài đầu ra sẽ là 7. Nếu không đổi các tham số còn lại, stride lớn hơn thường làm tăng nhanh kích thước đầu ra.

### 2.3. Output padding thực sự làm gì?

Output padding giúp phân biệt các kích thước đầu vào có thể tạo ra cùng một kích thước sau convolution có stride. Nó cho phép chọn thêm kích thước ở phía biên của kết quả transposed convolution.

**Output padding không phải là thao tác thêm các số 0 vào tensor đầu ra**, và cũng không làm kernel học thêm một vùng giá trị mới theo nghĩa độc lập. Nó điều chỉnh phép tính kích thước để chọn một trong các shape có thể phù hợp với phép convolution tương ứng.

Trong PyTorch, mỗi thành phần output padding phải nhỏ hơn stride hoặc dilation tương ứng theo các ràng buộc của module. Không chọn output padding tùy ý chỉ để ép shape; hãy kiểm tra quan hệ giữa convolution encoder và tầng decoder.

## 3. Các tham số của ConvTranspose2d trong PyTorch

Module phổ biến:

~~~python
import torch
from torch import nn

layer = nn.ConvTranspose2d(
    in_channels=64,
    out_channels=32,
    kernel_size=4,
    stride=2,
    padding=1,
    output_padding=0,
    bias=True,
)

x = torch.randn(2, 64, 16, 16)
y = layer(x)

print(x.shape)  # [2, 64, 16, 16]
print(y.shape)  # [2, 32, 32, 32]
~~~

Tính shape theo công thức:

$$
H_{\mathrm{out}}=(16-1)\cdot2-2\cdot1+(4-1)+1=32.
$$

Chiều rộng cũng bằng 32. Batch size giữ nguyên; số kênh đầu ra bằng out_channels = 32.

### 3.1. Số kênh và shape của trọng số

Với groups bằng 1:

- Conv2d có weight shape \([C_{\mathrm{out}},C_{\mathrm{in}},k_H,k_W]\).
- ConvTranspose2d có weight shape \([C_{\mathrm{in}},C_{\mathrm{out}},k_H,k_W]\).

Khi dùng groups, số kênh được chia thành các nhóm độc lập và shape weight có các chiều tương ứng với số kênh mỗi nhóm. Do đó không nên sao chép weight từ Conv2d sang ConvTranspose2d mà không kiểm tra layout và ý nghĩa phép toán.

### 3.2. Dilation và groups

**Dilation** làm các phần tử kernel cách xa nhau hơn trong vùng tác động hiệu dụng. Kích thước vùng hiệu dụng theo một chiều là:

$$
k_{\mathrm{eff}}=d(k-1)+1.
$$

**Groups** chia kênh thành các nhóm để thực hiện phép tích chập riêng, giảm kết nối giữa các nhóm. Trong encoder-decoder, phải bảo đảm số kênh vào/ra tương thích với groups và các tầng liền kề.

### 3.3. ConvTranspose1d, 2d và 3d

| Module | Shape đầu vào thường dùng | Miền dữ liệu |
|---|---|---|
| nn.ConvTranspose1d | \([N,C,L]\) | Âm thanh một chiều, chuỗi thời gian, tín hiệu |
| nn.ConvTranspose2d | \([N,C,H,W]\) | Ảnh, feature map, phổ âm thanh |
| nn.ConvTranspose3d | \([N,C,D,H,W]\) | Video, thể tích y khoa, dữ liệu không gian 3D |

Tên module cho biết số chiều không gian, không phải tổng số chiều của tensor. Ví dụ tensor ảnh thường có bốn chiều gồm batch, channel, height và width.

## 4. Checkerboard artifacts xuất hiện như thế nào?

**Checkerboard artifact** là một mẫu dao động không gian lặp lại, thường trông giống bàn cờ hoặc lưới ô vuông trên ảnh sinh ra. Artifact có thể xuất hiện trong bộ giải mã của autoencoder, GAN, mô hình super-resolution hoặc mạng phân đoạn.

Một nguyên nhân quan trọng là **uneven overlap** — các vị trí đầu ra nhận số lượng đóng góp từ kernel khác nhau.

### 4.1. Ví dụ một chiều: kernel 3, stride 2

Giả sử kernel dài 3 và stride bằng 2. Các cửa sổ đóng góp bắt đầu cách nhau hai vị trí:

~~~text
Input position:     0       1       2
Output indices:

Input 0:            [0 1 2]
Input 1:                    [2 3 4]
Input 2:                            [4 5 6]

Số đóng góp tại output:
                    1 1 2 1 2 1 1
~~~

Các vị trí bên trong có thể nhận hai đóng góp trong khi vị trí lân cận chỉ nhận một. Với kernel có trọng số học được, sự khác nhau về số đóng góp có thể tạo ra chênh lệch cường độ có tính chu kỳ.

### 4.2. Từ một chiều sang hai chiều

Trong ảnh, overlap theo chiều cao và chiều rộng kết hợp với nhau. Với kernel vuông kích thước 3 và stride 2, ở vùng bên trong ảnh:

- Một loại vị trí có thể nhận 4 đóng góp.
- Loại vị trí khác có thể nhận 2 đóng góp.
- Loại còn lại có thể nhận 1 đóng góp.

Số đóng góp thay đổi theo pha chẵn/lẻ của tọa độ. Mẫu này theo cả hai chiều có thể tạo ra các vùng sáng/tối lặp lại giống checkerboard.

Đây là minh họa đếm overlap cho kernel và stride cụ thể; padding, dilation, biên ảnh và số kênh làm chi tiết thực tế thay đổi.

### 4.3. Vì sao kernel chia hết cho stride thường hữu ích?

Nếu kích thước kernel chia hết cho stride theo mỗi chiều, ví dụ kernel 4 và stride 2, các vị trí bên trong thường có số lượng overlap đều hơn so với kernel 3 và stride 2. Đây là một **heuristic thiết kế hữu ích**, không phải bảo đảm loại bỏ checkerboard.

Ngay cả khi số lượng đóng góp bằng nhau, các trọng số ở những vị trí kernel khác nhau vẫn được học khác nhau. Các pha lấy mẫu hoặc vị trí chẵn/lẻ vẫn có thể tạo ra đáp ứng không đồng đều. Biên ảnh cũng có số lượng đóng góp khác vùng bên trong. Vì vậy cần quan sát đầu ra và thử nghiệm, không chỉ dựa vào phép chia hết.

### 4.4. Overlap đều nhưng artifact vẫn có thể xuất hiện

Checkerboard không chỉ do đếm số đóng góp. Các trọng số ở những vị trí kernel khác nhau có thể học đáp ứng không cân bằng, nhất là khi mạng phải sinh các họa tiết tần số cao hoặc dữ liệu huấn luyện có phân phối không đều.

Các yếu tố có thể góp phần:

- Kernel có kích thước không tương thích với stride.
- Trọng số kernel tạo đáp ứng khác nhau giữa các pha không gian.
- Nhiều tầng upsampling nối tiếp làm artifact tích lũy.
- Mất cân bằng tần số trong dữ liệu hoặc loss.
- Bộ phân biệt trong GAN khuyến khích các mẫu cục bộ không tự nhiên.
- Padding và biên ảnh tạo pattern khác nhau ở vùng rìa.

Do đó, checkerboard là hiện tượng cần chẩn đoán từ **đầu ra và cấu hình tổng thể**, không thể quy kết duy nhất cho một tham số.

## 5. Minh họa overlap bằng ConvTranspose2d

Có thể dùng kernel toàn số 1 và input toàn số 1 để quan sát số lần các vùng đóng góp chồng lên nhau. Kết quả không phải ảnh thực tế, mà là bản đồ overlap.

~~~python
import torch
from torch import nn

def overlap_map(kernel_size, stride, input_size=4):
    layer = nn.ConvTranspose2d(
        1, 1,
        kernel_size=kernel_size,
        stride=stride,
        bias=False,
    )
    with torch.no_grad():
        layer.weight.fill_(1.0)

    x = torch.ones(1, 1, input_size, input_size)
    return layer(x)[0, 0]

uneven = overlap_map(kernel_size=3, stride=2)
more_even = overlap_map(kernel_size=4, stride=2)

print("Kernel 3, stride 2:")
print(uneven)
print("Kernel 4, stride 2:")
print(more_even)
~~~

Trong vùng bên trong, bản đồ với kernel 3/stride 2 thể hiện số lần overlap thay đổi theo pha. Kernel 4/stride 2 có overlap đều hơn ở vùng bên trong; vùng biên vẫn có thể ít đóng góp hơn. Đây là phép đo cấu trúc overlap, chưa phải kết luận rằng một cấu hình sẽ tạo ảnh đẹp hơn.

Nếu thay kernel toàn số 1 bằng trọng số ngẫu nhiên hoặc trọng số đã huấn luyện, đầu ra còn phụ thuộc dấu và độ lớn của các hệ số. Bias cũng có thể làm thay đổi giá trị nền nhưng không giải quyết nguyên nhân overlap.

## 6. Các cách upsampling thường dùng

Transposed convolution là một lựa chọn học được. Các phương pháp khác có cách tạo vị trí mới khác nhau:

| Phương pháp | Cách hoạt động | Ưu điểm | Hạn chế |
|---|---|---|---|
| Transposed convolution | Kernel học cách phân phối tín hiệu lên lưới lớn hơn | Có khả năng học bộ giải mã trực tiếp, linh hoạt | Có thể tạo overlap không đều/checkerboard |
| Nearest-neighbor + convolution | Lặp giá trị theo lưới gần nhất rồi dùng Conv2d | Đơn giản, thường tránh uneven overlap do transpose | Bản đồ nội suy ban đầu có các vùng hằng; convolution phải học làm mượt |
| Bilinear + convolution | Nội suy tuyến tính rồi convolution học được | Tạo chuyển tiếp trơn hơn trước convolution | Có thể làm mờ chi tiết; phụ thuộc align_corners và kích thước |
| Sub-pixel convolution / PixelShuffle | Tạo nhiều kênh rồi sắp xếp lại thành vị trí không gian | Hiệu quả trong super-resolution | Có thể có artifact theo pha kênh; cần khởi tạo và kiểm tra |
| Resize theo kích thước đích + convolution | Nội suy tới shape chính xác rồi convolution | Kiểm soát shape dễ, hợp skip connection | Cần chỉ định rõ kích thước và cách căn chỉnh |

### 6.1. Resize-convolution

Một phương pháp phổ biến là tách hai việc:

1. **Resize** tensor lên kích thước mong muốn bằng nearest hoặc bilinear interpolation.
2. Dùng convolution stride 1 để học cách kết hợp và tinh chỉnh đặc trưng.

Vì interpolation tạo lưới đầu ra trước, convolution sau đó không phải phân phối các kernel thưa theo stride như transposed convolution. Điều này thường giảm cơ chế uneven overlap gây checkerboard.

Ví dụ:

~~~python
import torch
from torch import nn
import torch.nn.functional as F

class ResizeConv2d(nn.Module):
    def __init__(self, in_channels, out_channels, mode="nearest"):
        super().__init__()
        self.mode = mode
        self.conv = nn.Conv2d(
            in_channels, out_channels,
            kernel_size=3, stride=1, padding=1,
        )

    def forward(self, x, output_size=None):
        if output_size is None:
            output_size = (x.shape[-2] * 2, x.shape[-1] * 2)

        if self.mode in ("bilinear", "bicubic"):
            x = F.interpolate(
                x, size=output_size, mode=self.mode,
                align_corners=False,
            )
        else:
            x = F.interpolate(
                x, size=output_size, mode=self.mode
            )
        return self.conv(x)

layer = ResizeConv2d(64, 32, mode="nearest")
x = torch.randn(2, 64, 16, 16)
y = layer(x, output_size=(32, 32))
print(y.shape)  # [2, 32, 32, 32]
~~~

Trong ví dụ, output_size có thể lấy từ kích thước skip connection của encoder để bảo đảm hai nhánh khớp nhau. Với bilinear, align_corners=False là một lựa chọn phổ biến; cần giữ nhất quán giữa train và inference. Không truyền align_corners cho mode nearest.

### 6.2. Chọn nearest hay bilinear?

- **Nearest** giữ nguyên giá trị của một điểm gần nhất và không tạo trung bình giữa các điểm lân cận. Nó giữ cạnh sắc hơn nhưng có thể tạo dạng khối trước convolution.
- **Bilinear** nội suy tuyến tính theo hai chiều, thường cho bề mặt trơn hơn. Tuy nhiên, nội suy có thể làm mờ các biên mảnh hoặc chi tiết tần số cao.
- Với mask phân đoạn dạng nhãn nguyên, không dùng bilinear trực tiếp để nội suy nhãn class-index; thường dùng nearest để không tạo nhãn phân số. Với logits hoặc feature map dạng float, có thể thử bilinear.

Phép nội suy phù hợp phụ thuộc vào tensor đang resize: nhãn rời rạc, xác suất, logits hay đặc trưng liên tục.

### 6.3. Sub-pixel convolution

Sub-pixel convolution thường tạo tensor có số kênh gấp bội rồi dùng PixelShuffle để sắp xếp các kênh thành các vị trí không gian:

~~~python
import torch
from torch import nn

scale = 2
block = nn.Sequential(
    nn.Conv2d(64, 32 * scale * scale, kernel_size=3, padding=1),
    nn.PixelShuffle(upscale_factor=scale),
)

x = torch.randn(2, 64, 16, 16)
y = block(x)
print(y.shape)  # [2, 32, 32, 32]
~~~

PixelShuffle không phải phép nội suy. Nó đổi cách sắp xếp các kênh thành không gian. Các nhóm kênh ứng với những pha không gian khác nhau có thể học đáp ứng khác nhau; do đó vẫn cần kiểm tra pattern lặp theo pha. Khởi tạo kiểu ICNR có thể giúp các nhánh pha ban đầu đồng đều hơn trong một số cấu hình, nhưng không đảm bảo loại mọi artifact sau huấn luyện.

## 7. So sánh ConvTranspose2d và resize-convolution trong cùng một decoder

Khi xây decoder, cần bảo đảm hai phương pháp tạo cùng shape và có số kênh đầu ra tương đương. Ví dụ:

~~~python
import torch
from torch import nn
import torch.nn.functional as F

class TransposeUpBlock(nn.Module):
    def __init__(self, in_channels, out_channels):
        super().__init__()
        self.up = nn.ConvTranspose2d(
            in_channels, out_channels,
            kernel_size=4, stride=2, padding=1,
        )
        self.act = nn.ReLU(inplace=False)

    def forward(self, x):
        return self.act(self.up(x))

class ResizeUpBlock(nn.Module):
    def __init__(self, in_channels, out_channels):
        super().__init__()
        self.conv = nn.Conv2d(
            in_channels, out_channels,
            kernel_size=3, stride=1, padding=1,
        )
        self.act = nn.ReLU(inplace=False)

    def forward(self, x, size=None):
        if size is None:
            size = (x.shape[-2] * 2, x.shape[-1] * 2)
        x = F.interpolate(x, size=size, mode="nearest")
        return self.act(self.conv(x))

x = torch.randn(2, 64, 16, 16)
a = TransposeUpBlock(64, 32)(x)
b = ResizeUpBlock(64, 32)(x)
print(a.shape, b.shape)
~~~

Hai khối này có shape đầu ra giống nhau nhưng **không có cùng số tham số, receptive field hiệu dụng hoặc cách tính toán**. Một so sánh công bằng cần giữ tương đương các yếu tố khác như số kênh, số tầng, loss, optimizer, dữ liệu và ngân sách huấn luyện; đồng thời báo số tham số và chi phí tính toán.

### 7.1. Dùng skip connection trong encoder-decoder

Trong U-Net hoặc encoder-decoder, feature map từ encoder thường được nối hoặc cộng với feature map decoder. Kích thước hai nhánh có thể lệch một pixel do cách padding, kernel, stride và odd/even input dimensions.

Một cách kiểm soát là resize trực tiếp đến shape của skip feature:

~~~python
import torch.nn.functional as F

# decoder_x: [B, C1, h, w]
# skip_x:    [B, C2, H, W]
decoder_x = F.interpolate(
    decoder_x,
    size=skip_x.shape[-2:],
    mode="bilinear",
    align_corners=False,
)
merged = torch.cat([decoder_x, skip_x], dim=1)
~~~

Nếu dùng transposed convolution, có thể thiết kế các tham số sao cho shape khớp, hoặc dùng output_size khi module hỗ trợ lựa chọn output shape phù hợp. Không cắt tensor tùy tiện để sửa shape mà chưa xác định lệch phát sinh từ đâu; việc cắt có thể làm dịch tọa độ không gian và ảnh hưởng căn chỉnh pixel.

## 8. Chẩn đoán checkerboard trong thực nghiệm

Checkerboard thường dễ thấy trên ảnh sinh ra hơn trên loss scalar. Nên kiểm tra trực tiếp feature map hoặc ảnh đầu ra ở nhiều thời điểm huấn luyện.

### 8.1. Quan sát ảnh và bản đồ tần số

Các cách chẩn đoán hữu ích:

- Hiển thị ảnh đầu ra với cùng thang màu, không tự động normalize riêng từng ảnh nếu việc đó che sự khác biệt biên độ.
- Quan sát crop phóng đại vùng phẳng, gradient mượt hoặc vùng nền; checkerboard có thể khó thấy trên ảnh nhiều texture.
- Xem từng kênh của feature map trước và sau upsampling.
- So sánh đầu ra của tầng upsampling với đầu vào hằng hoặc xung đơn vị để quan sát pattern đáp ứng.
- Phân tích phổ Fourier/2D power spectrum nếu nghi ngờ năng lượng bất thường ở tần số gắn với stride.

Một phép đo phụ trợ là so sánh trung bình các nhóm pixel theo pha modulo stride. Ví dụ với stride 2, chia pixel theo tọa độ chẵn/lẻ:

$$
\mu_{ab}=\operatorname{mean}
\{X_{ij}: i\bmod2=a,\ j\bmod2=b\},
\quad a,b\in\{0,1\}.
$$

Nếu các nhóm pha có mean hoặc variance chênh lệch rõ trong vùng vốn phải trơn, đó là tín hiệu cần kiểm tra thêm. Tuy nhiên ảnh thật có cấu trúc, cạnh và texture; khác biệt pha không tự động chứng minh có checkerboard.

### 8.2. Một đoạn mã đo trung bình theo pha

~~~python
import torch

def phase_means(image, stride=2):
    # image: [B, C, H, W], dùng một kênh hoặc tensor float.
    values = {}
    for row_phase in range(stride):
        for col_phase in range(stride):
            phase = image[
                :, :,
                row_phase::stride,
                col_phase::stride,
            ]
            values[(row_phase, col_phase)] = phase.mean().item()
    return values

generated = torch.randn(4, 3, 64, 64)
print(phase_means(generated, stride=2))
~~~

Đoạn mã chỉ tạo số liệu thống kê cho một tensor. Với ảnh thực, nên chọn vùng tương đối đồng nhất, bỏ vùng biên nếu cần, tách từng kênh hoặc từng ảnh và so sánh với baseline resize-convolution. Không dùng một ngưỡng cố định cho mọi dataset.

### 8.3. Tách lỗi upsampling khỏi lỗi dữ liệu và loss

Nếu ảnh có pattern lặp, hãy kiểm tra lần lượt:

1. Artifact đã xuất hiện ngay sau tầng upsampling nào?
2. Pattern có chu kỳ trùng với stride không?
3. Pattern có hiện diện khi dùng input hằng và kernel khởi tạo đơn giản không?
4. Thay transposed convolution bằng resize-convolution có làm pattern giảm không?
5. Thay loss, discriminator hoặc augmentation có làm pattern thay đổi?
6. Pattern xuất hiện ở mọi mẫu hay chỉ một nhóm dữ liệu?

Đặt hook để lưu activation ở các tầng decoder có thể giúp tìm tầng đầu tiên sinh artifact. Nếu pattern đã có trong feature map trước upsampling, thay ConvTranspose2d cuối cùng có thể không giải quyết được nguyên nhân gốc.

## 9. Cách giảm checkerboard và chọn kiến trúc

Không có một kỹ thuật duy nhất phù hợp mọi decoder. Có thể thử theo thứ tự:

### 9.1. Chọn kernel tương thích stride

Thử kernel size chia hết cho stride theo từng chiều, chẳng hạn kernel 4/stride 2, nếu receptive field và chi phí phù hợp. Điều này thường làm số lượng overlap bên trong đồng đều hơn. Vẫn cần kiểm tra trọng số học được và vùng biên.

### 9.2. Dùng resize-convolution

Nếu artifact có liên hệ rõ với uneven overlap, thay transposed convolution bằng nearest/bilinear resize rồi Conv2d stride 1 là một phép thử có cơ sở. Chọn mode theo bản chất tensor và đánh giá độ sắc nét, chi phí cùng metric nhiệm vụ.

### 9.3. Khởi tạo và regularization

Khởi tạo kernel phù hợp, theo dõi activation và gradient, hoặc điều chỉnh regularization có thể làm giảm sự khác biệt giữa các pha. Trong một số kiến trúc sub-pixel, ICNR được dùng để khởi tạo các nhóm kênh pha đồng đều hơn.

Khởi tạo chỉ tác động điểm bắt đầu; mô hình vẫn có thể học ra các đáp ứng không đồng đều. Cần đánh giá sau huấn luyện.

### 9.4. Bộ lọc làm mượt

Một số pipeline thêm phép lọc thông thấp hoặc blur sau upsampling để giảm năng lượng tần số cao không mong muốn. Cách này có thể làm giảm checkerboard nhưng cũng có thể làm mờ biên và chi tiết. Nên dùng như một cấu hình thí nghiệm có kiểm soát, không áp dụng mặc định.

### 9.5. Xem lại loss và mục tiêu

Với GAN, discriminator có thể nhạy với pattern lặp cục bộ; với segmentation, loss pixel-level có thể không phản ánh rõ chất lượng biên; với super-resolution, metric pixel và perceptual metric có thể ưu tiên đặc tính khác nhau. Kiểm tra cả ảnh, metric phù hợp và độ ổn định huấn luyện.

## 10. Bài toán khác nhau cần cách upsampling khác nhau

| Ứng dụng | Mục tiêu upsampling | Điều cần lưu ý |
|---|---|---|
| Sinh ảnh/GAN | Tạo ảnh mới ở độ phân giải cao | Checkerboard dễ thấy ở vùng phẳng và texture lặp |
| Autoencoder | Tái tạo ảnh hoặc tín hiệu đầu vào | So sánh reconstruction, biên và pattern định kỳ |
| Semantic segmentation | Tạo logits theo từng pixel | Căn chỉnh tọa độ với skip connection; resize logits/feature map đúng cách |
| Super-resolution | Tăng độ phân giải và khôi phục chi tiết | Đánh giá cả PSNR/SSIM và chất lượng cảm nhận tùy mục tiêu |
| Âm thanh | Tăng số frame hoặc mẫu thời gian | Artifact tuần hoàn có thể nghe thành tiếng rít/nhịp; xem phổ và waveform |
| Video/3D | Tăng kích thước theo thời gian và không gian | Artifact có thể xuất hiện theo một hoặc nhiều trục |

Đối với âm thanh, transposed convolution 1D có thể tạo mẫu lặp theo stride trong waveform hoặc feature sequence. Cần xem cả dạng sóng, phổ biên độ và metric nghe/nhận dạng; một hình checkerboard trong ảnh không phải mô tả trực quan phù hợp cho mọi modality.

## 11. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Coi transposed convolution là inverse convolution | Kỳ vọng khôi phục chính xác thông tin đã mất | Hiểu nó là toán tử chuyển vị của phép tuyến tính tương ứng |
| Tính output shape như Conv2d | Sai kích thước decoder | Dùng công thức transposed convolution theo từng chiều |
| Dùng output padding để thêm giá trị 0 | Hiểu sai cơ chế và biên đầu ra | Xem output padding là tham số chọn kích thước |
| Nghĩ kernel chia hết stride sẽ loại mọi checkerboard | Bỏ qua trọng số học được và biên ảnh | Dùng đây như heuristic rồi kiểm tra output |
| Chỉ nhìn loss để kết luận không có artifact | Bỏ sót pattern không thể hiện rõ trong scalar loss | Lưu và xem ảnh/feature map |
| Resize nhãn class-index bằng bilinear | Tạo nhãn phân số không hợp lệ | Dùng nearest cho nhãn rời rạc |
| Ép shape bằng crop không căn chỉnh | Dịch tọa độ pixel, hỏng skip connection | Xác định shape từ công thức hoặc resize đến kích thước đích |
| So sánh hai upsampler với số tham số/điều kiện khác xa | Không biết cải thiện đến từ đâu | Thiết kế ablation và báo compute/parameter count |
| Gán mọi artifact cho tầng cuối | Bỏ qua lỗi từ tầng trước hoặc dữ liệu | Hook các tầng decoder và tìm nơi artifact xuất hiện đầu tiên |
| Chỉ dùng blur để che artifact | Làm mờ chi tiết nhưng không sửa nguồn | Kiểm tra overlap, weights, kiến trúc và loss |

## 12. Quy trình thực nghiệm so sánh upsampling

Một thí nghiệm có kiểm soát có thể gồm:

| Cấu hình | Upsampling | Kernel/stride | Mục tiêu |
|---|---|---|---|
| A | Transposed convolution | Kernel 3, stride 2 | Baseline có overlap không đều |
| B | Transposed convolution | Kernel 4, stride 2 | Kiểm tra heuristic overlap đều |
| C | Nearest + Conv2d | Resize x2, conv stride 1 | Kiểm tra resize-convolution |
| D | Bilinear + Conv2d | Resize x2, conv stride 1 | Kiểm tra tác động nội suy trơn |

Để kết luận:

1. Dùng cùng split dữ liệu, preprocessing, loss, optimizer và lịch học.
2. Giữ số kênh và số tầng gần tương đương; báo số tham số và FLOPs/latency nếu so hiệu năng.
3. Dùng nhiều seed hoặc ít nhất một giao thức lặp đã định trước.
4. Lưu ảnh/feature map ở cùng checkpoint và cùng thang hiển thị.
5. Đánh giá metric chính của nhiệm vụ, chất lượng biên/texture và mức artifact.
6. Chốt cấu hình bằng validation, sau đó mới báo kết quả test.

Các cấu hình A–D là gợi ý thiết kế thí nghiệm, không phải kết quả đã chạy hay xếp hạng hiệu năng. Đặc biệt, kernel 3/stride 2 không nhất thiết tạo checkerboard trong mọi mạng; cấu hình này giúp kiểm tra giả thuyết về uneven overlap.

## 13. Bài tập tự kiểm tra

Hãy giải thích bằng công thức hoặc hình dung overlap:

1. Một ConvTranspose1d có input length 5, kernel 4, stride 2, padding 1, dilation 1 và output padding 0. Tính output length.
2. Nếu đổi output padding thành 1, output length thay đổi bao nhiêu? Output padding có phải là một dải số 0 được thêm vào cuối tensor không?
3. Vì sao transposed convolution không thể được coi là phép nghịch đảo của convolution stride 2?
4. Với kernel 3 và stride 2, vì sao các vị trí đầu ra có thể nhận số lượng đóng góp khác nhau?
5. Nếu kernel 4, stride 2 có overlap đều hơn ở vùng bên trong, tại sao vẫn cần quan sát checkerboard sau huấn luyện?
6. Với tensor ảnh [B,C,H,W], module nào trong PyTorch thường dùng để tăng gấp đôi độ phân giải bằng kernel học được?
7. Vì sao resize logits segmentation bằng bilinear có thể hợp lý nhưng resize target class-index bằng bilinear lại không phù hợp?
8. Khi dùng U-Net, tại sao resize decoder feature trực tiếp đến shape của skip feature có thể dễ kiểm soát hơn chỉ dùng scale_factor=2?
9. Nếu ảnh đầu ra có pattern theo chu kỳ 2 pixel, hãy nêu ba kiểm tra để xác định pattern có liên quan đến tầng upsampling.
10. Khi so transposed convolution với resize-convolution, cần giữ hoặc báo những điều kiện nào để kết luận công bằng?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. \(L_{\mathrm{out}}=(5-1)\cdot2-2\cdot1+(4-1)+0+1=8\).
2. Output length tăng thêm 1 thành 9. Output padding chọn shape đầu ra; nó không phải thao tác thêm một hàng/cột giá trị 0 theo cách hiểu thông thường.
3. Stride 2 làm giảm thông tin/kích thước và có thể ánh xạ nhiều đầu vào khác nhau về cùng một đầu ra. Phép chuyển vị không khôi phục thông tin đã mất.
4. Kernel dài 3 được đặt cách nhau 2 vị trí, nên vùng đóng góp lân cận chồng lấp khác nhau theo pha.
5. Trọng số kernel vẫn học đáp ứng không đồng đều; biên, padding, nhiều tầng và dữ liệu/loss cũng có thể tạo pattern.
6. nn.ConvTranspose2d.
7. Logits là giá trị float liên tục nên nội suy có thể dùng trước argmax; target class-index là nhãn rời rạc, bilinear tạo giá trị nhãn không hợp lệ.
8. Input có thể có kích thước lẻ hoặc đã bị crop/padding khác nhau; dùng shape skip feature bảo đảm hai nhánh khớp chính xác.
9. Quan sát feature map trước/sau từng upsampling; dùng input hằng và đo overlap; thay tạm bằng resize-convolution để xem pattern có giảm.
10. Giữ split, dữ liệu, loss, optimizer, lịch học và ngân sách; báo số tham số, chi phí tính toán, nhiều seed, metric nhiệm vụ và ảnh đầu ra ở cùng điều kiện.

</details>

**Ghi nhớ:** Transposed convolution là phép biến đổi tuyến tính dùng toán tử chuyển vị, có thể tăng kích thước nhưng không đảo ngược thông tin đã mất. Checkerboard thường liên quan đến overlap không đều giữa các vị trí đầu ra, song trọng số học được, biên và toàn bộ kiến trúc cũng ảnh hưởng. Hãy tính shape bằng công thức, kiểm tra trực tiếp feature map/ảnh và so sánh có kiểm soát với resize-convolution trước khi chọn bộ giải mã.
