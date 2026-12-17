# Dilated convolution và mở rộng receptive field

## 1. Bài toán: nhìn được ngữ cảnh rộng mà không tăng kernel

Trong mạng tích chập (*Convolutional Neural Network*, CNN), một neuron ở tầng sâu chỉ nhận thông tin từ một vùng của đầu vào gọi là **receptive field** (trường tiếp nhận). Kernel nhỏ như \(3\times3\) có ưu điểm là ít tham số và dễ xếp chồng, nhưng vùng ảnh hưởng của một tầng đơn lẻ khá hẹp. Có thể tăng receptive field bằng cách thêm nhiều tầng, tăng kernel, dùng pooling hoặc convolution có stride. Tuy nhiên, những lựa chọn này có thể làm mạng sâu hơn, giảm độ phân giải đặc trưng hoặc tăng chi phí tính toán.

**Dilated convolution** (tích chập giãn, còn gọi là atrous convolution) chèn các khoảng cách đều giữa những vị trí kernel lấy mẫu. Nhờ đó, kernel có thể bao phủ một vùng rộng hơn mà vẫn giữ nguyên số phần tử trọng số. Với kernel \(3\times3\), dilation rate bằng 2 tạo vùng phủ hiệu dụng \(5\times5\), nhưng vẫn chỉ có 9 vị trí trọng số trên mỗi cặp kênh.

Trong chương **Mạng tích chập** của module **AI_DEEP_LEARNING**, kỹ thuật này có ý nghĩa khi thiết kế và đánh giá CNN cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị. Ta cần hiểu chính xác receptive field tăng bao nhiêu, cách padding ảnh hưởng đến kích thước đầu ra, khi nào xuất hiện lỗ lấy mẫu (*gridding artifacts*) và cách kiểm tra lợi ích thực nghiệm.

> Dilated convolution mở rộng **vùng hỗ trợ lý thuyết** của một tầng. Nó không tự bảo đảm mô hình tận dụng hiệu quả toàn bộ ngữ cảnh mới, cũng không bảo đảm chất lượng dự đoán tốt hơn.

## 2. Định nghĩa và công thức

### 2.1. Tích chập một chiều

Với tín hiệu đầu vào \(x[n]\), kernel \(w[r]\) có kích thước \(k\), dilation \(d\), stride \(s\) và padding trái/phải phù hợp, một dạng tích chập một chiều có thể viết:

\[
y[m]=\sum_{r=0}^{k-1}w[r]\,
x[ms-p+rd],
\]

trong đó \(p\) là lượng padding ở phía trái theo quy ước chỉ số trên. Chỉ số đầu vào cách nhau \(d\) vị trí thay vì liên tiếp. Với \(d=1\), ta thu được tích chập thông thường.

Ví dụ kernel ba phần tử:

| Dilation \(d\) | Các offset được lấy mẫu | Kích thước kernel hiệu dụng |
| ---: | --- | ---: |
| 1 | \(0,1,2\) | 3 |
| 2 | \(0,2,4\) | 5 |
| 3 | \(0,3,6\) | 7 |
| 4 | \(0,4,8\) | 9 |

Các vị trí ở giữa không có trọng số kernel trực tiếp. Chúng có thể ảnh hưởng đến đầu ra thông qua những tầng khác, nhưng không được lấy mẫu bởi kernel giãn đơn lẻ này.

### 2.2. Effective kernel size

Với kernel có kích thước \(k\) và dilation \(d\), khoảng cách từ vị trí lấy mẫu đầu tiên đến vị trí cuối cùng là \(d(k-1)\). Do đó, kích thước kernel hiệu dụng (*effective kernel size*):

\[
\boxed{k_{\mathrm{eff}}=d(k-1)+1.}
\]

Kiểm tra một vài trường hợp:

- \(k=3,d=1\Rightarrow k_{\mathrm{eff}}=3\).
- \(k=3,d=2\Rightarrow k_{\mathrm{eff}}=5\).
- \(k=3,d=4\Rightarrow k_{\mathrm{eff}}=9\).
- \(k=5,d=2\Rightarrow k_{\mathrm{eff}}=9\).

Lưu ý: \(k_{\mathrm{eff}}\) mô tả **độ rộng vùng phủ**, không phải số trọng số. Số phần tử kernel vẫn là \(k\), không phải \(k_{\mathrm{eff}}\).

### 2.3. Công thức đầu ra

Với đầu vào dài \(L\), kernel \(k\), dilation \(d\), padding tổng cộng \(p_{\mathrm{left}}+p_{\mathrm{right}}=2p\) nếu padding đối xứng, và stride \(s\), độ dài đầu ra:

\[
\boxed{
L_{\mathrm{out}}
=\left\lfloor
\frac{L+2p-d(k-1)-1}{s}+1
\right\rfloor
=\left\lfloor
\frac{L+2p-k_{\mathrm{eff}}}{s}+1
\right\rfloor.
}
\]

Với ảnh hai chiều, áp dụng công thức riêng cho chiều cao và chiều rộng:

\[
H_{\mathrm{out}}=
\left\lfloor\frac{H+2p_h-k_{\mathrm{eff},h}}{s_h}+1\right\rfloor,
\quad
W_{\mathrm{out}}=
\left\lfloor\frac{W+2p_w-k_{\mathrm{eff},w}}{s_w}+1\right\rfloor.
\]

Với kernel vuông \(k\times k\) và dilation bằng nhau ở hai chiều, \(k_{\mathrm{eff}}=d(k-1)+1\). Trong thực tế, PyTorch cho phép đặt dilation và padding riêng theo từng chiều.

### 2.4. Ví dụ tính kích thước

Cho đầu vào một chiều \(L=32\), kernel \(k=3\), dilation \(d=2\), stride \(s=1\):

\[
k_{\mathrm{eff}}=2(3-1)+1=5.
\]

Nếu không padding (\(p=0\)):

\[
L_{\mathrm{out}}=\lfloor(32-5)/1+1\rfloor=\boxed{28}.
\]

Nếu padding đối xứng \(p=2\):

\[
L_{\mathrm{out}}=\lfloor(32+4-5)/1+1\rfloor=\boxed{32}.
\]

Vì vậy, muốn giữ chiều dài với stride 1 và kernel lẻ, một lựa chọn padding đối xứng là:

\[
\boxed{p=\frac{d(k-1)}{2}.}
\]

Biểu thức này cho padding nguyên khi \(k\) lẻ. Với kernel chẵn hoặc stride lớn hơn 1, cần tính padding tường minh theo kích thước đầu ra mong muốn; không thể áp dụng máy móc công thức trên.

## 3. Receptive field của một tầng và nhiều tầng

### 3.1. Receptive field của một convolution đơn

Nếu đầu vào có một vị trí ứng với một phần tử gốc, convolution kernel \(k\), dilation \(d\) và stride 1 có receptive field:

\[
\boxed{R=d(k-1)+1.}
\]

Với \(k=3,d=2\), mỗi vị trí đầu ra phụ thuộc vào các vị trí đầu vào có offset \(0,2,4\), do đó vùng bao phủ từ đầu đến cuối dài 5. Nhưng chỉ có 3 vị trí được kernel đọc trực tiếp.

### 3.2. Receptive field qua nhiều tầng

Với một chuỗi tầng convolution/pooling một chiều, ký hiệu:

- \(R_l\): receptive field của một vị trí ở tầng \(l\), tính theo số vị trí đầu vào gốc.
- \(J_l\): khoảng cách (*jump*) giữa hai vị trí kề nhau ở tầng \(l\), đo theo tọa độ đầu vào gốc.
- \(k_l\): kernel size của tầng \(l\).
- \(d_l\): dilation của tầng \(l\).
- \(s_l\): stride của tầng \(l\).

Khởi tạo \(R_0=1\), \(J_0=1\). Công thức đệ quy:

\[
\boxed{
R_l=R_{l-1}+(k_l-1)d_lJ_{l-1},
\qquad
J_l=J_{l-1}s_l.
}
\]

Receptive field tăng theo **effective span của tầng hiện tại nhân với jump trước tầng đó**. Công thức này giả định đường truyền tuần tự; với residual, multi-branch hoặc attention, cần xét từng đường và hợp của các vùng hỗ trợ.

### 3.3. Ví dụ: ba tầng kernel 3

Xếp ba convolution kernel \(k=3\), stride 1 với dilation lần lượt \(1,2,4\):

| Tầng | Dilation | Receptive field mới |
| ---: | ---: | ---: |
| Đầu vào | — | 1 |
| 1 | 1 | \(1+2\times1=3\) |
| 2 | 2 | \(3+2\times2=7\) |
| 3 | 4 | \(7+2\times4=15\) |

Do đó:

\[
\boxed{R=1+2(1+2+4)=15.}
\]

Mạng có receptive field lý thuyết 15 vị trí mà chỉ dùng ba kernel 3 phần tử. Nếu ba tầng đều dùng dilation 1, receptive field chỉ là:

\[
R=1+2+2+2=\boxed{7}.
\]

### 3.4. Receptive field hai chiều

Với kernel vuông \(3\times3\), stride 1 và dilation theo hai trục như nhau, có thể tính receptive field theo chiều cao và chiều rộng riêng. Nếu các tầng dùng cùng cấu hình, vùng tiếp nhận lý thuyết có thể là \(R\times R\).

Ví dụ ba tầng \(3\times3\) với dilation \(1,2,4\) tạo vùng bao phủ lý thuyết \(15\times15\). Mỗi tầng vẫn chỉ có 9 vị trí kernel trên mỗi cặp kênh, nhưng vị trí lấy mẫu của các tầng khác nhau.

Với kernel chữ nhật hoặc dilation khác nhau theo trục, receptive field có thể là \(R_h\times R_w\), không nhất thiết vuông.

### 3.5. Receptive field lý thuyết và effective receptive field

**Theoretical receptive field** là toàn bộ vùng đầu vào có thể ảnh hưởng đến một đầu ra theo cấu trúc kết nối của mạng.

**Effective receptive field** mô tả mức độ ảnh hưởng thực tế của từng vị trí đầu vào, thường quan sát bằng gradient của đầu ra theo đầu vào hoặc các phép đo độ nhạy. Dù một vị trí nằm trong vùng lý thuyết, ảnh hưởng của nó có thể rất nhỏ; phân phối ảnh hưởng thường tập trung mạnh hơn ở một phần vùng tiếp nhận.

Vì vậy, tăng \(R\) từ 7 lên 31 không đồng nghĩa mô hình đã khai thác hữu ích toàn bộ 31 vị trí. Khi phân tích, nên kết hợp công thức kiến trúc với trực quan hóa gradient/activation hoặc đánh giá ablation theo phạm vi ngữ cảnh.

## 4. Minh họa vị trí lấy mẫu của kernel giãn

Với kernel 3 phần tử:

```text
Dilation = 1:  x  x  x
Dilation = 2:  x  .  x  .  x
Dilation = 3:  x  .  .  x  .  .  x

                 x = vị trí kernel đọc
                 . = vị trí không được kernel này đọc trực tiếp
```

Trong hai chiều, dilation 2 với kernel \(3\times3\) lấy mẫu trên lưới:

```text
x . x . x
. . . . .
x . x . x
. . . . .
x . x . x
```

Các điểm được lấy mẫu tạo thành lưới thưa. Đây là nguồn gốc của vấn đề **gridding artifacts** khi xếp chồng nhiều tầng giãn với pattern không phù hợp.

## 5. Dilation, tham số và chi phí tính toán

### 5.1. Số tham số

Với convolution thường (groups = 1) có \(C_{\mathrm{in}}\) kênh vào, \(C_{\mathrm{out}}\) kênh ra, kernel \(k_h\times k_w\) và bias:

\[
\boxed{
P=C_{\mathrm{out}}\left(C_{\mathrm{in}}k_hk_w+1\right).
}
\]

Dilation **không xuất hiện** trong công thức số tham số. Nếu giữ nguyên in/out channels và kernel size, thay \(d=1\) thành \(d=2\) không làm tăng số trọng số.

Với convolution nhóm có \(g\) groups, số tham số kernel là \(C_{\mathrm{out}}(C_{\mathrm{in}}/g)k_hk_w\); bias (nếu có) vẫn có \(C_{\mathrm{out}}\) phần tử.

### 5.2. MACs và thời gian chạy

Với output shape giữ nguyên, số multiply-accumulate (MACs) lý thuyết của convolution vẫn xấp xỉ:

\[
\boxed{
\mathrm{MACs}\approx
H_{\mathrm{out}}W_{\mathrm{out}}C_{\mathrm{out}}C_{\mathrm{in}}k_hk_w
}
\]

cho convolution 2D với groups = 1 (bỏ qua bias và các chi phí phụ). Với convolution nhóm, thay \(C_{\mathrm{in}}\) bằng \(C_{\mathrm{in}}/g\). Dilation không tăng số vị trí kernel, nên với output shape giống nhau, MACs lý thuyết tương tự convolution thường cùng kernel size.

Tuy nhiên, **latency thực tế không nhất thiết bằng nhau**. Dilation có thể tạo truy cập bộ nhớ thưa hơn, ảnh hưởng đến cache, kernel implementation, vectorization và hiệu suất phần cứng. Một số accelerator tối ưu tốt hơn cho pattern convolution thông thường. Vì vậy phải đo trên workload và thiết bị mục tiêu.

### 5.3. Những gì dilation không làm

- Không tự tăng số kênh hoặc số tham số.
- Không tự giảm kích thước feature map; output size phụ thuộc stride/padding.
- Không thay thế mọi pooling/strided convolution.
- Không tự tạo bất biến với dịch chuyển, xoay hoặc scale.
- Không bảo đảm tăng độ chính xác chỉ vì receptive field lớn hơn.
- Không tự xử lý thông tin biên bị thiếu do padding.

## 6. Padding và biên

### 6.1. Padding đối xứng

Với stride 1 và kernel lẻ, đặt \(p=d(k-1)/2\) ở mỗi phía giúp giữ chiều dài. Trong PyTorch, \`Conv1d\` và \`Conv2d\` nhận padding theo số phần tử **mỗi phía**; với kernel 3, dilation 4, padding 4 sẽ giữ chiều dài/chiều cao/chiều rộng khi stride 1.

Padding zero giả định tín hiệu ngoài biên bằng 0. Với ảnh, điều này có thể tạo viền nhân tạo; có thể cân nhắc reflect/replicate padding nếu phù hợp. Với tín hiệu vật lý hoặc chuỗi thời gian, padding cần phản ánh quy ước biên và không được vô tình đưa thông tin tương lai vào quá khứ.

### 6.2. Causal padding cho chuỗi thời gian

Trong dự báo thời gian, đầu ra tại thời điểm \(t\) không được phụ thuộc vào \(x_{t+1},x_{t+2},\ldots\). **Causal dilated convolution** chỉ lấy mẫu ở hiện tại và quá khứ. Với kernel \(k\), dilation \(d\), cần padding trái:

\[
\boxed{p_{\mathrm{left}}=d(k-1),\qquad p_{\mathrm{right}}=0.}
\]

Với stride 1, chiều dài đầu ra bằng chiều dài đầu vào. Không dùng padding đối xứng trong causal model nếu nó làm cửa sổ convolution nhìn sang tương lai.

### 6.3. Same padding và stride

Khi stride 1, kernel lẻ, padding đối xứng dễ giữ nguyên kích thước. Khi stride lớn hơn 1, số phần tử padding cần thiết để đạt output \(\lceil L/s\rceil\) có thể không chia đều hai bên. Nên tính tổng padding từ công thức output size và phân bổ rõ trái/phải.

Trong PyTorch, \`padding="same"\` có giới hạn theo phiên bản và không hỗ trợ mọi tổ hợp stride; kiểm tra API thực tế. Nếu cần output shape cụ thể, tính padding tường minh thay vì dựa vào tên gọi “same”.

## 7. Gridding artifacts và cách giảm

### 7.1. Gridding là gì?

Khi nhiều tầng liên tiếp dùng dilation có quan hệ lặp hoặc cùng một khoảng cách, các vị trí mà chúng trao đổi thông tin có thể tạo pattern lấy mẫu thưa. Một số vị trí lân cận không được kết nối hiệu quả qua đường truyền ngắn, tạo ra **lỗ trong độ bao phủ không gian** hoặc pattern dạng lưới. Trong phân đoạn ảnh, hiện tượng này có thể làm ranh giới mảnh, cấu trúc nhỏ hoặc vùng có texture bị bỏ sót.

Ví dụ trực giác: xếp nhiều tầng dilation 2 với kernel 3 có thể làm mạng lặp lại pattern cách 2 vị trí. Receptive field bao ngoài lớn, nhưng không có nghĩa mọi pixel trong vùng đó đều được kết hợp đều đặn.

### 7.2. Dùng lịch dilation đa dạng

Một cách giảm gridding là dùng **hybrid dilated convolution (HDC)**: lựa chọn các dilation rate khác nhau qua các tầng để tăng độ bao phủ và tránh lặp lại một pattern thưa đơn điệu.

Ví dụ lịch \(1,2,5\) hoặc \(1,2,3\) có thể tạo các khoảng cách lấy mẫu đa dạng hơn lịch lặp \(2,2,2\). Đây là các **ứng viên thiết kế**, không phải bảo đảm không có gridding cho mọi kernel, số tầng và hình dạng đầu vào. Cần kiểm tra vùng hỗ trợ thực tế.

### 7.3. Xen kẽ convolution thường và dilated convolution

Có thể dùng convolution thường \(d=1\) để kết hợp thông tin cục bộ, sau đó dùng tầng giãn để mở rộng ngữ cảnh. Một lựa chọn khác là xen kẽ các tầng giãn với residual block hoặc convolution \(1\times1\). Cách này giúp duy trì kết nối cục bộ và cho phép mô hình kết hợp đặc trưng ở các thang khác nhau.

### 7.4. ASPP: nhiều receptive field song song

**Atrous Spatial Pyramid Pooling (ASPP)** dùng nhiều nhánh convolution với dilation rate khác nhau trên cùng feature map, sau đó ghép hoặc hợp nhất đầu ra. Thay vì chỉ chọn một khoảng giãn, mô hình có thể thu thập ngữ cảnh ở nhiều phạm vi.

ASPP thường được dùng trong semantic segmentation. Các rate phải được chọn theo kích thước feature map; rate quá lớn trên feature map nhỏ có thể khiến nhiều vị trí kernel rơi ra ngoài vùng hữu ích, làm nhánh thu được ít thông tin thực chất.

## 8. So sánh với các cách mở rộng receptive field khác

| Cách làm | Cơ chế | Ưu điểm | Hạn chế |
| --- | --- | --- | --- |
| Tăng kernel | Dùng kernel \(5\times5\), \(7\times7\)... | Lấy mẫu dày trên vùng rộng | Số trọng số/MACs tăng theo diện tích kernel |
| Xếp chồng convolution nhỏ | Nhiều tầng \(3\times3\) | Phi tuyến nhiều lần, kết hợp cục bộ | Tăng độ sâu và đường truyền |
| Pooling/strided conv | Giảm độ phân giải feature map | Tăng vùng nhìn theo tọa độ gốc, giảm chi phí tầng sau | Mất chi tiết không gian/thời gian |
| Dilated convolution | Tăng khoảng cách giữa vị trí kernel | Mở rộng vùng phủ mà không tăng số trọng số kernel | Có thể tạo gridding, truy cập bộ nhớ thưa |
| ASPP | Nhiều nhánh dilation song song | Thu thập ngữ cảnh đa tỉ lệ | Tăng số nhánh, bộ nhớ và chi phí hợp nhất |
| Attention | Tương tác giữa các vị trí theo trọng số nội dung | Có thể kết nối xa và thích nghi theo dữ liệu | Chi phí bộ nhớ/tính toán phụ thuộc thiết kế; không tương đương convolution |

Không có phương pháp nào tốt nhất trong mọi tình huống. Với ảnh độ phân giải cao, dilated convolution có thể giữ feature map chi tiết trong khi mở rộng ngữ cảnh. Với mô hình thời gian, causal dilated convolution có thể bao phủ lịch sử dài mà không dùng pooling theo thời gian. Với dữ liệu cần quan hệ toàn cục linh hoạt, attention có thể phù hợp hơn.

## 9. Cài đặt bằng PyTorch

### 9.1. Conv1d với dilation

Input của \`nn.Conv1d\` có shape \([B,C,L]\). Ví dụ:

```python
import torch
import torch.nn as nn

x = torch.randn(4, 16, 128)  # [batch, channels, length]
conv = nn.Conv1d(
    in_channels=16,
    out_channels=32,
    kernel_size=3,
    stride=1,
    padding=2,      # d * (k - 1) // 2
    dilation=2,
)
y = conv(x)

print(x.shape)  # [4, 16, 128]
print(y.shape)  # [4, 32, 128]
```

Với \(k=3,d=2\), padding 2 giữ chiều dài 128 khi stride bằng 1. Nếu đặt padding 0, chiều dài đầu ra là 124.

### 9.2. Conv2d cho ảnh

Input của \`nn.Conv2d\` có shape \([B,C,H,W]\):

```python
import torch
import torch.nn as nn

image_features = torch.randn(2, 64, 128, 128)
conv = nn.Conv2d(
    64, 128,
    kernel_size=3,
    stride=1,
    padding=4,      # dilation * (kernel_size - 1) // 2
    dilation=4,
)
out = conv(image_features)

print(image_features.shape)  # [2, 64, 128, 128]
print(out.shape)             # [2, 128, 128, 128]
```

Kích thước không gian được giữ nguyên. Số kênh thay đổi từ 64 lên 128 do \`out_channels\`, không phải do dilation.

### 9.3. Residual block với dilation

Một residual block 1D đơn giản có thể dùng cùng dilation ở hai convolution:

```python
import torch
import torch.nn as nn


class DilatedResidualBlock1d(nn.Module):
    def __init__(self, channels: int, dilation: int):
        super().__init__()
        self.conv1 = nn.Conv1d(
            channels, channels, kernel_size=3,
            padding=dilation, dilation=dilation,
        )
        self.norm1 = nn.BatchNorm1d(channels)
        self.conv2 = nn.Conv1d(
            channels, channels, kernel_size=3,
            padding=dilation, dilation=dilation,
        )
        self.norm2 = nn.BatchNorm1d(channels)
        self.activation = nn.ReLU(inplace=True)

    def forward(self, x):
        residual = x
        z = self.activation(self.norm1(self.conv1(x)))
        z = self.norm2(self.conv2(z))
        return self.activation(z + residual)


block = DilatedResidualBlock1d(channels=32, dilation=4)
x = torch.randn(8, 32, 256)
y = block(x)
assert y.shape == x.shape
```

Block này giữ số kênh và chiều dài, nên residual có thể cộng trực tiếp. Nếu thay stride, channels hoặc padding khiến shape khác, cần projection/điều chỉnh residual path. BatchNorm có thể không phù hợp với batch rất nhỏ; khi đó cần cân nhắc LayerNorm, GroupNorm hoặc cách chuẩn hóa khác theo bài toán.

### 9.4. Causal dilated Conv1d

Để không nhìn tương lai, chỉ padding bên trái:

```python
import torch
import torch.nn as nn
import torch.nn.functional as F


class CausalConv1d(nn.Module):
    def __init__(self, in_channels, out_channels, kernel_size, dilation=1):
        super().__init__()
        self.left_padding = dilation * (kernel_size - 1)
        self.conv = nn.Conv1d(
            in_channels, out_channels,
            kernel_size=kernel_size,
            padding=0,
            dilation=dilation,
        )

    def forward(self, x):
        x = F.pad(x, (self.left_padding, 0))
        return self.conv(x)


x = torch.randn(4, 8, 100)
layer = CausalConv1d(8, 16, kernel_size=3, dilation=4)
y = layer(x)
assert y.shape == (4, 16, 100)
```

Với \(k=3,d=4\), padding trái bằng 8. Đầu ra ở thời điểm \(t\) phụ thuộc vào \(x_t,x_{t-4},x_{t-8}\) theo cách đánh chỉ số của convolution, không phụ thuộc \(x_{t+1}\). Nếu xếp nhiều causal layers, phải bảo đảm mọi tầng đều tuân thủ causal padding; chỉ một tầng đối xứng cũng có thể làm rò rỉ tương lai.

### 9.5. Tính receptive field bằng mã

```python
def receptive_field(kernels, dilations, strides):
    if not (len(kernels) == len(dilations) == len(strides)):
        raise ValueError("Ba danh sách phải cùng độ dài")

    field = 1
    jump = 1
    for kernel, dilation, stride in zip(
        kernels, dilations, strides
    ):
        field += (kernel - 1) * dilation * jump
        jump *= stride
    return field, jump


rf, jump = receptive_field(
    kernels=[3, 3, 3],
    dilations=[1, 2, 4],
    strides=[1, 1, 1],
)
print("Receptive field:", rf)  # 15
print("Input-space jump:", jump)  # 1

rf_downsampled, jump_downsampled = receptive_field(
    kernels=[3, 3, 3],
    dilations=[1, 1, 2],
    strides=[1, 2, 1],
)
print(rf_downsampled, jump_downsampled)
```

Hàm tính receptive field cho một đường tuần tự. Nếu mạng có skip connection, nhiều nhánh, pooling thích nghi hoặc attention, phải tính vùng hỗ trợ của từng đường và hợp chúng; một con số duy nhất có thể không mô tả đầy đủ kiến trúc.

## 10. Thiết kế thí nghiệm để kiểm tra lợi ích

Không nên kết luận dilated convolution tốt hơn chỉ từ receptive field lý thuyết. Cần thiết kế thực nghiệm có đối chứng.

### 10.1. Câu hỏi nghiên cứu

Ví dụ với semantic segmentation:

“Giữ nguyên encoder, số kênh, kernel size, optimizer và ngân sách cập nhật, thay một số convolution thường bằng dilated convolution có cải thiện mIoU ở vật thể lớn mà không làm giảm chất lượng ranh giới vật thể nhỏ không?”

Các biến cần kiểm soát:

- Cùng train/validation/test split và preprocessing.
- Cùng backbone ban đầu, số kênh và số lớp head nếu mục tiêu là cô lập dilation.
- Cùng optimizer, learning rate schedule, batch size và số optimizer updates.
- Cùng seed hoặc nhiều seed ghép cặp.
- Cùng quy tắc chọn checkpoint và cùng metric.

### 10.2. Các cấu hình ablation

| Cấu hình | Dilation ở các tầng được khảo sát | Câu hỏi |
| --- | --- | --- |
| A — baseline | \(1,1,1\) | Hiệu năng convolution thông thường |
| B | \(1,2,1\) | Thêm một tầng giãn có giúp không? |
| C | \(1,2,4\) | Tăng receptive field theo cấp số nhân có ích không? |
| D | \(1,2,3\) | Lịch dilation đa dạng có giảm gridding không? |
| E — multi-branch | ASPP với vài rate | Thu thập đa tỉ lệ có hữu ích không? |

Các cấu hình này là ví dụ thiết kế, không phải khuyến nghị rate tối ưu. Khi thay dilation, cần tính lại padding và kiểm tra output shape; nếu shape khác thì phép so sánh đã thay đổi thêm một yếu tố.

### 10.3. Metric và chẩn đoán

Với segmentation:

- mIoU/Dice tổng thể.
- IoU theo lớp và theo kích thước vật thể.
- Boundary F-score hoặc metric ranh giới nếu ranh giới quan trọng.
- Latency, throughput và peak memory.
- Độ nhạy với vật thể nhỏ, vùng biên và cấu trúc mảnh.

Với dự báo chuỗi thời gian:

- MAE/RMSE theo từng horizon.
- Sai số theo chu kỳ ngắn/dài.
- Độ trễ và khả năng causal.
- Throughput theo sequence length.

Nên trực quan hóa receptive field, activation hoặc gradient theo input. Nếu metric không tăng dù receptive field lý thuyết lớn hơn, có thể mô hình không khai thác được ngữ cảnh mới, lịch dilation gây gridding hoặc bài toán không cần ngữ cảnh rộng.

### 10.4. Đánh giá nhiều seed

Chạy nhiều seed để quan sát độ biến thiên do khởi tạo và thứ tự batch. Báo mean ± standard deviation hoặc khoảng tin cậy phù hợp. Khi so sánh hai cấu hình trên cùng split và seed, phân tích chênh lệch theo cặp giúp giảm một phần biến thiên chung.

Không dùng test để chọn dilation rates. Chọn kiến trúc và hyperparameters trên validation, khóa cấu hình rồi mới đánh giá test độc lập.

## 11. Ứng dụng theo năm miền dữ liệu

| Miền | Cách dùng dilation | Lợi ích kỳ vọng | Rủi ro cần kiểm tra |
| --- | --- | --- | --- |
| **Ảnh** | Dilated CNN, ASPP trong segmentation/detection | Ngữ cảnh rộng mà giữ độ phân giải feature map | Gridding, vật thể nhỏ và biên |
| **Âm thanh** | Dilated Conv1d trên waveform hoặc feature sequence | Bao phủ ngữ cảnh thời gian dài với kernel nhỏ | Padding, sample rate, mất chi tiết âm học |
| **Văn bản** | Dilated temporal convolution trên embedding/token features | Kết hợp token cách xa mà không cần tăng độ sâu quá nhiều | Token bị bỏ qua, causal/non-causal và độ dài chuỗi |
| **Chuỗi thời gian** | Causal dilated convolution, ví dụ TCN | Lịch sử dài, dự báo song song theo chuỗi | Rò rỉ tương lai, receptive field ngắn hơn lookback cần thiết |
| **Đồ thị** | Không áp dụng trực tiếp như dilation lưới ảnh; có thể dùng khái niệm mở rộng vùng lân cận trong message passing | Mở rộng phạm vi nút ảnh hưởng | Đồ thị không có khoảng cách lưới đều; oversquashing/oversmoothing và định nghĩa neighborhood |

### 11.1. Ảnh và semantic segmentation

Trong segmentation, feature map sâu thường có ngữ cảnh rộng nhưng độ phân giải thấp. Dilated convolution có thể tăng receptive field ở một tầng có stride 1, giúp duy trì độ phân giải không gian. ASPP kết hợp nhiều rate để thu thập vùng cục bộ và rộng.

Đánh đổi: dilation quá lớn trên feature map nhỏ có thể lấy mẫu phần lớn ở ngoài biên; cấu trúc mảnh có thể bị bỏ qua nếu pattern lấy mẫu không phù hợp. Nên phân tích theo kích thước đối tượng, không chỉ mIoU trung bình.

### 11.2. Âm thanh

Với waveform hoặc spectrogram theo thời gian, Conv1d giãn có thể bao phủ khoảng thời gian dài. Nếu đặc trưng có frame hop \(h\) giây, receptive field \(R\) frame tương ứng khoảng \(R\cdot h\) giây (tùy cách căn chỉ số và định nghĩa cửa sổ). Điều này giúp thiết kế ngữ cảnh phù hợp với phoneme, từ hoặc sự kiện âm thanh.

Không được nhầm dilation rate theo **frame** với số mẫu waveform. Nếu resample thay đổi sample rate hoặc hop length, cùng một dilation tạo ngữ cảnh thời gian vật lý khác nhau.

### 11.3. Văn bản

Temporal convolution trên embedding có thể dùng dilation để kết hợp token xa nhau. Tuy nhiên, pattern giãn có thể bỏ qua token quan trọng ở giữa; xếp tầng với dilation rate đa dạng hoặc kết hợp convolution thường có thể giúp. Với tác vụ sinh văn bản tự hồi quy, phải dùng causal padding để không nhìn token tương lai.

### 11.4. Chuỗi thời gian và Temporal Convolutional Network

Temporal Convolutional Network (TCN) thường kết hợp convolution nhân quả, dilation tăng theo tầng và residual block. Với kernel \(k\) và các dilation \(1,2,4,\ldots,2^{L-1}\), receptive field tăng theo tổng các khoảng giãn. Nếu mỗi tầng có một convolution:

\[
R=1+(k-1)\sum_{l=0}^{L-1}2^l
=1+(k-1)(2^L-1).
\]

Nếu mỗi block có **hai** convolution cùng dilation, mỗi block đóng góp \(2(k-1)d_l\), nên receptive field lớn hơn công thức một convolution mỗi tầng. Khi thiết kế, phải đếm đúng số convolution trên mỗi đường.

Chọn receptive field tối thiểu bao phủ lookback cần thiết, nhưng không nên tăng dilation vô hạn: lịch sử xa có thể chứa nhiễu hoặc phân phối khác. Kiểm tra theo từng forecast horizon và tránh dùng padding tương lai.

### 11.5. Đồ thị

Dilated convolution chuẩn giả định dữ liệu nằm trên lưới đều, nên không thể gán dilation integer trực tiếp cho mọi graph như với ảnh hoặc chuỗi. Trong GNN, có các cách mở rộng receptive field như message passing nhiều hop, sampling các nút ở khoảng cách hop nhất định hoặc kiến trúc đa tỉ lệ. Tuy nhiên, đây là **các cơ chế graph-specific**, không phải cùng phép tích chập giãn trên lưới.

Mở rộng số hop có thể làm tăng oversmoothing hoặc oversquashing; cần xem cấu trúc đồ thị, số lượng đường đi và cách tổng hợp thông điệp. Hãy mô tả đúng phép toán thay vì gọi mọi thao tác lấy nút xa là dilated convolution.

## 12. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Output shape sai | Padding tính theo \(k\) thay vì \(k_{\mathrm{eff}}\) | Tính lại công thức output size |
| Feature map co nhỏ ngoài ý muốn | Padding chưa đủ hoặc stride thay đổi | In shape sau từng tầng |
| Gridding hoặc bỏ sót cấu trúc nhỏ | Dilation lặp hoặc quá lớn | Trực quan hóa coverage, thử rate đa dạng |
| Không cải thiện metric | Bài toán không cần ngữ cảnh rộng, effective RF nhỏ | Đo ablation và gradient/activation |
| Latency tăng dù MACs tương tự | Kernel phần cứng không tối ưu truy cập thưa | Benchmark trên thiết bị thật |
| Biên ảnh bất thường | Zero padding hoặc vùng lấy mẫu vượt biên | Thử padding phù hợp và đánh giá riêng vùng biên |
| Dự báo thời gian quá tốt bất thường | Padding đối xứng hoặc preprocessing dùng tương lai | Audit causal path và split thời gian |
| Residual addition lỗi shape | Hai nhánh có stride/padding/channels khác nhau | In shape hai nhánh, thêm projection hợp lệ |
| Receptive field tính sai | Bỏ qua stride trước đó hoặc nhiều conv trong block | Dùng recurrence \(R_l,J_l\) cho từng tầng |

### 12.1. Checklist code

- Dilation được đặt đúng thứ tự chiều (height/width hoặc temporal axis).
- Padding dựa trên \(d(k-1)\), không chỉ kernel size.
- Stride và output shape đã được tính trước.
- Residual/skip path có shape tương thích.
- Causal model chỉ padding bên trái ở mọi tầng cần causal.
- Không vô tình dùng dilation trên chiều batch hoặc chiều channel.
- Test bằng input shape nhỏ và cả kích thước biên.

## 13. Bài tập tự kiểm tra

### Bài 1 — Effective kernel

Kernel \(k=5\) dùng dilation \(d=3\). Tính effective kernel size. Có bao nhiêu trọng số kernel trên mỗi cặp kênh vào/ra?

### Bài 2 — Output size

Đầu vào 1D dài \(L=50\), kernel \(k=3\), dilation \(d=2\), stride \(s=2\), padding đối xứng \(p=2\). Tính \(L_{\mathrm{out}}\).

### Bài 3 — Receptive field nhiều tầng

Ba tầng có kernel \(3,3,3\), dilation \(1,2,4\), stride đều bằng 1. Tính receptive field lý thuyết. Nếu cả ba dilation đều bằng 1 thì kết quả là bao nhiêu?

### Bài 4 — Ảnh hai chiều

Một feature map \(64\times64\) đi qua Conv2d kernel \(3\times3\), dilation 3, stride 1, padding 3. Tính output height và width. Số vị trí kernel được lấy mẫu trên mỗi output location là bao nhiêu?

### Bài 5 — Causal padding

Một Conv1d nhân quả dùng kernel \(k=4\), dilation \(d=5\), stride 1. Cần padding bao nhiêu bên trái và bao nhiêu bên phải để giữ chiều dài?

### Bài 6 — Gridding

Một mạng xếp bốn tầng kernel 3, dilation đều bằng 2. Nêu một nguy cơ khi dùng lịch này và đề xuất một lịch dilation khác để kiểm tra.

### Bài 7 — Đánh giá thực nghiệm

Một CNN dùng dilation có receptive field lý thuyết lớn gấp đôi baseline, MACs gần như bằng nhau, nhưng mIoU không tăng và latency cao hơn. Nêu ít nhất ba giả thuyết và các phép đo để phân biệt.

### Đáp án và hướng tự đối chiếu

**Bài 1.**

\[
k_{\mathrm{eff}}=3(5-1)+1=13.
\]

Kernel vẫn có **5 trọng số** trên mỗi cặp kênh vào/ra; vùng bao phủ dài 13 vị trí.

**Bài 2.**

\[
k_{\mathrm{eff}}=2(3-1)+1=5,
\qquad
L_{\mathrm{out}}=
\left\lfloor\frac{50+4-5}{2}+1\right\rfloor
=\lfloor25{,}5\rfloor=\boxed{25}.
\]

**Bài 3.** Với stride 1:

\[
R=1+2(1+2+4)=\boxed{15}.
\]

Nếu cả ba dilation bằng 1:

\[
R=1+2(1+1+1)=\boxed{7}.
\]

**Bài 4.** Effective kernel \(=3(3-1)+1=7\). Với padding 3:

\[
H_{\mathrm{out}}=W_{\mathrm{out}}
=\lfloor(64+6-7)/1+1\rfloor=\boxed{64}.
\]

Mỗi output location đọc \(3\times3=\boxed{9}\) vị trí kernel, không phải 49.

**Bài 5.** Padding trái \(=d(k-1)=5(4-1)=\boxed{15}\); padding phải bằng \(\boxed{0}\). Với stride 1, chiều dài đầu ra bằng chiều dài đầu vào.

**Bài 6.** Lặp dilation 2 có thể tạo pattern lấy mẫu thưa và gridding, khiến thông tin ở một số vị trí lân cận không được kết hợp hiệu quả. Có thể thử lịch \(1,2,3,1\) hoặc \(1,2,5,1\), xen convolution thường, rồi trực quan hóa coverage và so metric theo vùng nhỏ/biên. Không có lịch thay thế nào bảo đảm loại bỏ gridding cho mọi kiến trúc.

**Bài 7.** Các giả thuyết gồm: (1) effective receptive field tập trung ở trung tâm nên ngữ cảnh mới ít ảnh hưởng — kiểm tra gradient/occlusion theo khoảng cách; (2) gridding làm mất chi tiết nhỏ — xem boundary score và IoU theo kích thước vật thể; (3) dilation tạo truy cập bộ nhớ kém tối ưu — profile kernel và latency trên thiết bị thật; (4) bài toán không cần ngữ cảnh rộng — kiểm tra nhóm mẫu cần ngữ cảnh xa; (5) padding làm thay đổi vùng biên — phân tích lỗi ở biên. Cần chạy nhiều seed và giữ nguyên split, optimizer, updates để kết luận.

## 14. Checklist trước khi dùng dilated convolution

- [ ] Đã xác định vì sao receptive field hiện tại chưa đủ cho nhiệm vụ.
- [ ] Effective kernel size \(d(k-1)+1\) đã được tính cho mỗi tầng.
- [ ] Output shape, padding và stride được kiểm tra theo từng chiều.
- [ ] Receptive field nhiều tầng đã tính với jump \(J_l\), không chỉ cộng kernel.
- [ ] Causal model chỉ padding bên trái và không nhìn dữ liệu tương lai.
- [ ] Lịch dilation được xem xét để tránh gridding; có baseline convolution thường.
- [ ] Residual path và các nhánh có shape tương thích.
- [ ] Metric theo vùng/kích thước/horizon phù hợp đã được chọn.
- [ ] Latency, throughput và peak memory được đo trên thiết bị mục tiêu.
- [ ] So sánh dùng cùng dữ liệu, ngân sách cập nhật và nhiều seed khi cần.

**Ghi nhớ:** Dilated convolution tăng kích thước kernel hiệu dụng bằng cách giãn khoảng cách giữa các vị trí lấy mẫu. Công thức \(k_{\mathrm{eff}}=d(k-1)+1\) và quy tắc receptive field đệ quy giúp dự đoán vùng thông tin có thể đi tới mỗi đầu ra. Khi triển khai, cần tính padding chính xác, giữ causal constraint nếu dự báo thời gian, theo dõi gridding và đo **effective receptive field cùng hiệu năng thực tế**. Vùng tiếp nhận lớn hơn là một công cụ thiết kế; bằng chứng cuối cùng vẫn đến từ thí nghiệm có đối chứng trên dữ liệu đánh giá độc lập.
