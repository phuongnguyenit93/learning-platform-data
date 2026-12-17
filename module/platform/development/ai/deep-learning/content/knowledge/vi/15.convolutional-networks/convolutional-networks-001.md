# Phép convolution, kernel, stride, padding và receptive field

**Convolution** là phép toán cốt lõi của mạng nơ-ron tích chập (CNN). Thay vì kết nối mọi pixel với mọi neuron như một lớp fully connected, lớp convolution dùng các **kernel có trọng số được học**, trượt trên vùng lân cận của đầu vào để tạo ra feature map. Cách kết nối cục bộ và chia sẻ trọng số giúp CNN khai thác cấu trúc không gian của ảnh, tín hiệu âm thanh, chuỗi thời gian và dữ liệu nhiều chiều.

Bốn khái niệm quyết định cách một lớp convolution biến đổi dữ liệu là:

- **Kernel/filter:** vùng trọng số được áp dụng tại mỗi vị trí.
- **Stride:** khoảng dịch kernel giữa hai vị trí đầu ra liên tiếp.
- **Padding:** phần giá trị bổ sung quanh biên đầu vào.
- **Receptive field:** vùng đầu vào có thể ảnh hưởng đến một phần tử đặc trưng ở lớp đang xét.

Bài thuộc chương **Mạng tích chập** của mô-đun **AI_DEEP_LEARNING**. Mô-đun hướng tới thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Hiểu chính xác kích thước đầu ra và receptive field là nền tảng để thiết kế CNN, xác định độ phân giải feature map, kiểm soát chi phí tính toán và tránh làm mất thông tin quan trọng.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Mô tả phép convolution rời rạc và phân biệt cách tính cross-correlation trong các thư viện deep learning.
2. Giải thích vai trò của kernel, số kênh đầu vào/đầu ra và trọng số được chia sẻ.
3. Tính kích thước đầu ra theo input size, kernel size, stride, padding và dilation.
4. Phân tích tác động của stride, padding và dilation lên độ phân giải, vùng quan sát và chi phí tính toán.
5. Tính receptive field lý thuyết của một chuỗi lớp convolution/pooling.
6. Đọc và triển khai các lớp PyTorch Conv1d, Conv2d, Conv3d, kiểm tra shape và tránh lỗi thường gặp.

## 2. Convolution trong CNN làm gì?

Trong xử lý tín hiệu, convolution kết hợp một tín hiệu với một kernel để tạo ra tín hiệu mới. Trong CNN, kernel chứa các trọng số học được; mỗi vị trí của kernel nhìn vào một vùng cục bộ và tính tổng có trọng số. Khi trượt kernel trên đầu vào, cùng một bộ trọng số được dùng tại nhiều vị trí.

Điều này tạo ra hai đặc tính quan trọng:

- **Kết nối cục bộ (local connectivity):** một đầu ra chỉ phụ thuộc vào một vùng nhỏ của đầu vào ở lớp đó.
- **Chia sẻ trọng số (weight sharing):** cùng kernel được áp dụng ở nhiều vị trí, giảm số tham số so với kết nối đầy đủ và giúp phát hiện cùng một mẫu cục bộ ở nhiều nơi.

Ví dụ, một kernel được học có thể phản hồi mạnh với cạnh dọc, kết cấu hoặc một mẫu hình học. Tuy nhiên, trong mạng học sâu, không cần gán trước ý nghĩa “kernel cạnh” cho từng filter; trọng số được tối ưu từ dữ liệu và loss.

### Convolution toán học và phép tính trong thư viện

Convolution rời rạc theo một chiều có thể viết:

$$
(x*w)[t]=\sum_{u}x[t-u]w[u].
$$

Phép convolution toán học đảo kernel theo chỉ số trước khi trượt. Phần lớn lớp convolution trong thư viện deep learning, bao gồm `torch.nn.Conv1d`, `Conv2d` và `Conv3d`, thực tế tính **cross-correlation**: dùng kernel theo đúng thứ tự phần tử, không lật kernel.

Trong CNN, cách gọi “convolution” đã trở thành quy ước phổ biến. Vì trọng số kernel được học, mạng có thể học cách sắp xếp trọng số phù hợp dù toán tử thực hiện là cross-correlation. Khi tự kiểm tra kết quả bằng tay, cần nhớ rằng PyTorch **không tự lật kernel**.

### Ví dụ tính tay một kernel 2 × 2

Cho đầu vào:

$$
X=
\begin{bmatrix}
1&2&0&1\\
3&1&2&2\\
0&1&3&1\\
2&2&1&0
\end{bmatrix}
,\qquad
K=
\begin{bmatrix}
1&0\\
0&-1
\end{bmatrix}.
$$

Dùng stride 1, không padding, tại vị trí góc trên trái:

$$
1(1)+2(0)+3(0)+1(-1)=0.
$$

Tại vị trí kế tiếp theo chiều ngang:

$$
2(1)+0(0)+1(0)+2(-1)=0.
$$

Lặp lại ở mọi vị trí hợp lệ, ta được:

$$
Y=
\begin{bmatrix}
0&0&-2\\
2&-2&1\\
-2&0&3
\end{bmatrix}.
$$

Đầu ra có kích thước 3 × 3 vì kernel 2 × 2 trượt một bước trên đầu vào 4 × 4 và không thêm padding.

## 3. Kernel, filter và số kênh

Trong xử lý ảnh, đầu vào thường có nhiều kênh màu. Tensor đầu vào theo quy ước PyTorch là:

$$
X\in\mathbb R^{N\times C_{\mathrm{in}}\times H\times W},
$$

trong đó $N$ là batch size, $C_{\mathrm{in}}$ là số kênh đầu vào (ví dụ 3 với RGB), còn $H,W$ là chiều cao và chiều rộng.

Một lớp convolution có $C_{\mathrm{out}}$ filter sẽ tạo ra $C_{\mathrm{out}}$ kênh đầu ra. Với convolution chuẩn không chia nhóm (`groups=1`), mỗi filter có trọng số trên **tất cả kênh đầu vào**:

$$
W\in\mathbb R^{C_{\mathrm{out}}\times C_{\mathrm{in}}\times K_H\times K_W}.
$$

Vì thế, một filter không phải chỉ là một ma trận 2D khi đầu vào có nhiều kênh. Nó là một khối trọng số có chiều sâu bằng số kênh đầu vào; kết quả trên các kênh được cộng lại để tạo một feature map.

### Công thức nhiều kênh

Đặt $X_{\mathrm{pad}}$ là đầu vào sau padding. Với stride $(S_H,S_W)$ và dilation $(D_H,D_W)$:

$$
\begin{aligned}
Y[n,o,i,j]
={}&b_o+
\sum_{c=0}^{C_{\mathrm{in}}-1}
\sum_{u=0}^{K_H-1}
\sum_{v=0}^{K_W-1}\\
&W[o,c,u,v]\,
X_{\mathrm{pad}}[n,c,\ iS_H+uD_H,\ jS_W+vD_W].
\end{aligned}
$$

Trong đó $o$ chọn kênh đầu ra, còn $i,j$ chọn vị trí không gian của đầu ra. Bias $b_o$ là một giá trị cho mỗi kênh đầu ra nếu bật bias.

### Ví dụ: RGB sang 16 feature maps

Một lớp `nn.Conv2d(in_channels=3, out_channels=16, kernel_size=3)` có 16 filter, mỗi filter có kích thước 3 × 3 × 3. Nếu dùng bias, số tham số là:

$$
16\times3\times3\times3+16=448.
$$

Nếu đầu vào là `[N, 3, 32, 32]`, không padding, stride 1, output có shape `[N, 16, 30, 30]`.

### Số tham số tổng quát và convolution theo nhóm

Với `groups=1`, số tham số của lớp Conv2d là:

$$
P=C_{\mathrm{out}}C_{\mathrm{in}}K_HK_W+
\begin{cases}
C_{\mathrm{out}},&\text{nếu có bias},\\
0,&\text{nếu không có bias}.
\end{cases}
$$

Với `groups=G`, mỗi nhóm xử lý $C_{\mathrm{in}}/G$ kênh đầu vào và tạo $C_{\mathrm{out}}/G$ kênh đầu ra:

$$
P=\frac{C_{\mathrm{out}}C_{\mathrm{in}}}{G}K_HK_W+
\text{(số bias nếu bật)}.
$$

Điều kiện là $C_{\mathrm{in}}$ và $C_{\mathrm{out}}$ đều chia hết cho $G$. **Depthwise convolution** là trường hợp đặc biệt thường đặt `groups=C_in`; có thể dùng multiplier để tạo nhiều kênh đầu ra cho mỗi kênh đầu vào. Convolution theo nhóm giảm kết nối giữa các nhóm, nên không còn mọi kênh đầu ra kết hợp trực tiếp với mọi kênh đầu vào như convolution chuẩn.

## 4. Kích thước đầu ra của convolution

Để tính kích thước feature map, cần biết $L$ là chiều dài đầu vào theo một trục, $K$ là kernel size, $S$ là stride, $P$ là padding ở mỗi phía nếu padding đối xứng, và $D$ là dilation.

Kernel có dilation $D$ có kích thước hiệu dụng:

$$
K_{\mathrm{eff}}=D(K-1)+1.
$$

Đây là khoảng cách từ phần tử kernel đầu tiên đến phần tử cuối cùng, tính cả các khoảng trống do dilation.

Kích thước đầu ra theo một trục với padding đối xứng:

$$
L_{\mathrm{out}}
=\left\lfloor
\frac{L+2P-D(K-1)-1}{S}+1
\right\rfloor.
$$

Viết bằng kernel hiệu dụng:

$$
L_{\mathrm{out}}
=\left\lfloor
\frac{L+2P-K_{\mathrm{eff}}}{S}
\right\rfloor+1.
$$

Với ảnh 2D, áp dụng độc lập cho chiều cao và chiều rộng:

$$
H_{\mathrm{out}}
=\left\lfloor
\frac{H+2P_H-D_H(K_H-1)-1}{S_H}+1
\right\rfloor,
$$

$$
W_{\mathrm{out}}
=\left\lfloor
\frac{W+2P_W-D_W(K_W-1)-1}{S_W}+1
\right\rfloor.
$$

Phần floor rất quan trọng: nếu kích thước không chia hết theo stride, cửa sổ cuối không đủ điều kiện để đặt thêm một vị trí kernel sẽ bị loại. Không được tự làm tròn lên trừ khi một API/padding cụ thể quy định như vậy.

### Trường hợp padding bất đối xứng

Nếu phía trước và phía sau một trục có padding khác nhau, gọi chúng là $P_{\mathrm{before}}$ và $P_{\mathrm{after}}$:

$$
L_{\mathrm{out}}=
\left\lfloor
\frac{L+P_{\mathrm{before}}+P_{\mathrm{after}}-D(K-1)-1}{S}+1
\right\rfloor.
$$

Trong PyTorch, `Conv2d(padding=(p_h,p_w))` chỉ định padding đối xứng theo mỗi trục; nếu cần padding bất đối xứng, có thể gọi `torch.nn.functional.pad` trước convolution.

## 5. Stride: bước dịch kernel

**Stride** là số vị trí kernel dịch chuyển giữa hai phần tử đầu ra liền kề. Với stride 1, kernel dịch một pixel mỗi lần. Với stride 2, kernel dịch hai pixel mỗi lần, thường làm giảm khoảng một nửa kích thước mỗi chiều khi kernel/padding phù hợp.

Minh họa một trục:

```text
Input:   [ x0  x1  x2  x3  x4  x5  x6  x7 ]
Kernel:  [ k0  k1  k2 ]

Stride 1:
         [------]             vị trí 0
            [------]          vị trí 1
               [------]       vị trí 2
                  [------]    vị trí 3

Stride 2:
         [------]             vị trí 0
               [------]       vị trí 2
                     [------] vị trí 4
```

### Tác động của stride

- **Giảm độ phân giải:** số vị trí đầu ra giảm, thường giúp giảm chi phí ở các lớp sau.
- **Tăng khoảng cách lấy mẫu:** mỗi output quan sát một vị trí cách xa hơn trên input.
- **Mất chi tiết định vị:** stride lớn có thể làm mất tín hiệu nhỏ, biên mảnh hoặc sự kiện ngắn.
- **Tác động lên receptive field theo tọa độ input:** stride của lớp hiện tại làm tăng bước nhảy giữa hai vị trí đầu ra kế tiếp khi quy về input gốc.

Stride không tự động là một bộ lọc chống aliasing. Khi downsample tín hiệu, đặc biệt là ảnh hoặc chuỗi có thành phần tần số cao, cần xem xét nguy cơ aliasing và có thể cần lọc/anti-aliasing hoặc thiết kế downsampling phù hợp. Một convolution stride 2 học được trọng số không bảo đảm nó luôn loại bỏ tần số cao trước khi giảm mẫu.

### Ví dụ tính kích thước

Đầu vào có chiều dài $L=32$, kernel $K=3$, dilation $D=1$, padding $P=1$:

- Stride 1:

$$
L_{\mathrm{out}}=\left\lfloor\frac{32+2-3}{1}\right\rfloor+1=32.
$$

- Stride 2:

$$
L_{\mathrm{out}}=\left\lfloor\frac{32+2-3}{2}\right\rfloor+1
=\lfloor15.5\rfloor+1=16.
$$

Với cùng kernel và padding, stride 2 giảm chiều dài từ 32 xuống 16.

## 6. Padding: xử lý vùng biên

Khi kernel trượt sát biên, một phần cửa sổ có thể nằm ngoài input. **Padding** bổ sung giá trị xung quanh input để điều khiển số vị trí hợp lệ và cách xử lý biên.

### Valid padding

`valid` nghĩa là không thêm padding:

$$
P=0,\qquad
L_{\mathrm{out}}=
\left\lfloor\frac{L-K_{\mathrm{eff}}}{S}\right\rfloor+1.
$$

Với $L=32,K=3,S=1,D=1$, output có chiều dài 30. Ở mỗi lớp stride 1, feature map bị co lại hai vị trí theo mỗi chiều nếu không padding.

### Same padding

Mục tiêu của same padding là giữ kích thước không gian đầu ra bằng đầu vào khi stride 1. Với kernel lẻ, dilation và stride 1, padding đối xứng mỗi phía:

$$
P=\frac{D(K-1)}{2}
$$

nếu biểu thức là số nguyên. Ví dụ $K=3,D=1$ cần padding 1 mỗi phía; $K=3,D=2$ có kernel hiệu dụng 5 nên cần padding 2 mỗi phía.

Với kernel hiệu dụng chẵn hoặc khi stride lớn hơn 1, việc giữ kích thước cần phân bổ padding bất đối xứng và phải xác định rõ quy ước. PyTorch `Conv1d/2d/3d` hỗ trợ `padding='same'` với stride 1; cấu hình này không hỗ trợ stride khác 1 trong các lớp Conv đó. Nếu cần output theo quy tắc same khi stride lớn hơn 1, hãy tính padding tường minh theo framework hoặc tự pad input.

### Zero padding và các chế độ padding khác

Zero padding đặt giá trị 0 ngoài biên. Đây là mặc định phổ biến, nhưng không phải lúc nào cũng là giả định biên tốt nhất.

| Chế độ | Ý nghĩa | Khi có thể cân nhắc |
| --- | --- | --- |
| `zeros` | Bổ sung các giá trị 0 | CNN thông thường; cần hiểu giả định biên |
| `reflect` | Phản chiếu giá trị từ bên trong biên | Ảnh, khi muốn giảm đường biên nhân tạo do số 0 |
| `replicate` | Lặp lại giá trị biên gần nhất | Khi giả định vùng ngoài biên gần giá trị tại biên |
| `circular` | Nối vòng hai đầu | Dữ liệu có tính tuần hoàn, nếu phù hợp miền dữ liệu |

Các chế độ này thay đổi giá trị được nhìn thấy tại vùng biên và do đó có thể thay đổi kết quả học. Chúng không chỉ là các cách viết khác nhau của cùng một phép tính.

### Padding bất đối xứng trong PyTorch

`torch.nn.functional.pad` với tensor 2D NCHW nhận thứ tự padding từ chiều cuối về chiều đầu: `(left, right, top, bottom)`.

```python
import torch
import torch.nn.functional as F
from torch import nn

x = torch.randn(2, 3, 5, 7)  # N, C, H, W
x_pad = F.pad(x, (1, 2, 1, 0), mode="constant", value=0)
assert x_pad.shape == (2, 3, 6, 10)

conv = nn.Conv2d(3, 8, kernel_size=3, stride=1, padding=0)
y = conv(x_pad)
assert y.shape == (2, 8, 4, 8)
```

Padding bất đối xứng có thể cần thiết để căn chỉnh feature map, giữ kích thước theo quy ước hoặc triển khai convolution causal. Phải xác định rõ bên nào được thêm padding, vì cùng tổng padding nhưng lệch trái/phải có thể dịch vị trí căn chỉnh đầu ra.

## 7. Dilation: mở rộng vùng kernel nhìn thấy

**Dilation** (còn gọi là atrous convolution) chèn khoảng trống giữa các phần tử kernel. Với kernel size $K$ và dilation $D$, kích thước hiệu dụng:

$$
K_{\mathrm{eff}}=D(K-1)+1.
$$

Ví dụ:

| Kernel | Dilation | Kích thước hiệu dụng |
| ---: | ---: | ---: |
| 3 | 1 | 3 |
| 3 | 2 | 5 |
| 3 | 3 | 7 |
| 5 | 2 | 9 |

Kernel 3 với dilation 2 dùng ba trọng số trên mỗi trục nhưng lấy mẫu cách nhau hai vị trí; vùng bao phủ có kích thước 5. Trong 2D, các vị trí kernel tạo thành lưới thưa bên trong vùng hiệu dụng.

### Vì sao dùng dilation?

- Mở rộng receptive field mà không cần tăng số trọng số kernel.
- Có thể giữ độ phân giải feature map nếu kết hợp padding phù hợp và stride 1.
- Hữu ích khi cần ngữ cảnh rộng trong segmentation, audio hoặc chuỗi thời gian mà không downsample thêm.

### Giới hạn của dilation

- Các vị trí lấy mẫu thưa có thể bỏ qua chi tiết cục bộ hoặc tạo hiệu ứng lưới (*gridding*) nếu các dilation được xếp chồng không hợp lý.
- Kernel hiệu dụng lớn hơn làm tăng yêu cầu padding và ảnh hưởng vùng biên.
- Dilation không tăng số tham số kernel trong cùng kích thước kernel, nhưng không có nghĩa chi phí triển khai và truy cập bộ nhớ luôn như nhau trên mọi phần cứng.
- Dilation không thay thế mọi downsampling; receptive field lớn hơn nhưng feature map vẫn giữ nhiều vị trí, nên chi phí không gian có thể cao.

### Ví dụ giữ nguyên kích thước bằng dilation

Input có kích thước 32, kernel 3, dilation 2 nên $K_{\mathrm{eff}}=5$. Dùng stride 1 và padding 2:

$$
L_{\mathrm{out}}
=\left\lfloor\frac{32+2(2)-5}{1}\right\rfloor+1=32.
$$

Đầu ra giữ kích thước 32 nhưng mỗi phần tử có thể phụ thuộc vào vùng input trải rộng 5 vị trí theo trục đó.

## 8. Receptive field là gì?

**Receptive field (trường tiếp nhận)** của một phần tử đặc trưng là vùng input gốc có thể ảnh hưởng đến phần tử đó thông qua các lớp phía trước. Ở lớp convolution đầu tiên, receptive field thường tương ứng với vùng kernel bao phủ. Qua nhiều lớp convolution/pooling, vùng ảnh hưởng mở rộng.

Một receptive field lớn giúp neuron ở tầng sâu kết hợp ngữ cảnh rộng. Nhưng receptive field quá nhỏ có thể khó nhận biết cấu trúc toàn cục; quá lớn hoặc tăng quá nhanh có thể làm giảm khả năng giữ chi tiết cục bộ tùy bài toán.

### Công thức đệ quy cho một trục

Giả sử lớp đầu vào có:

$$
r_0=1,\qquad j_0=1,
$$

trong đó $r_l$ là kích thước receptive field lý thuyết tại lớp $l$ và $j_l$ là bước nhảy giữa hai vị trí kề nhau của lớp $l$ khi quy về tọa độ input ban đầu.

Với lớp $l$ có kernel $k_l$, stride $s_l$, dilation $d_l$:

$$
j_l=j_{l-1}s_l,
$$

$$
r_l=r_{l-1}+(k_l-1)d_lj_{l-1}.
$$

Giải thích: kernel hiện tại thêm $(k_l-1)d_l$ khoảng cách trên feature map trước đó; mỗi bước trên feature map trước tương ứng $j_{l-1}$ bước ở input ban đầu; stride hiện tại làm khoảng cách giữa hai vị trí đầu ra tăng lên theo hệ số $s_l$.

Với convolution 2D, tính riêng cho chiều cao và chiều rộng. Pooling cũng có kernel/stride nên có thể đưa vào cùng công thức.

### Ví dụ: ba lớp convolution

| Lớp | Kernel $k$ | Stride $s$ | Dilation $d$ |
| --- | ---: | ---: | ---: |
| 1 | 3 | 1 | 1 |
| 2 | 3 | 2 | 1 |
| 3 | 3 | 1 | 2 |

Ban đầu $r_0=1,j_0=1$.

**Lớp 1:**

$$
j_1=1\times1=1,\qquad
r_1=1+(3-1)\times1\times1=3.
$$

**Lớp 2:**

$$
j_2=1\times2=2,\qquad
r_2=3+(3-1)\times1\times1=5.
$$

**Lớp 3:**

$$
j_3=2\times1=2,\qquad
r_3=5+(3-1)\times2\times2=13.
$$

Mỗi phần tử đầu ra lớp 3 có receptive field lý thuyết 13 × 13 trên input 2D nếu các thông số áp dụng giống nhau ở hai trục. Hai vị trí đầu ra cạnh nhau cách nhau 2 pixel theo tọa độ input ban đầu.

### Padding ảnh hưởng receptive field như thế nào?

Padding không làm thay đổi kích thước receptive field **lý thuyết** theo công thức kernel/stride/dilation. Nhưng ở gần biên, một phần receptive field rơi vào vùng padding thay vì dữ liệu thật. Với zero padding, các vị trí ngoài ảnh có giá trị 0; do đó số pixel input thật có thể ảnh hưởng tới output ở biên nhỏ hơn vùng receptive field danh nghĩa.

Với padding bất đối xứng, vị trí căn chỉnh (center/start offset) của receptive field cũng dịch chuyển. Nếu cần tính tọa độ chính xác của vùng ảnh gốc tương ứng một output, không chỉ tính kích thước $r_l$ mà còn phải theo dõi offset của vị trí đầu tiên qua từng lớp.

### Receptive field lý thuyết và effective receptive field

Receptive field lý thuyết là toàn bộ vùng input có **đường phụ thuộc tính toán** đến output. Trong một mạng đã huấn luyện, mức độ ảnh hưởng thực tế thường không đồng đều: một số vị trí có gradient/tác động mạnh hơn vị trí khác. Phân bố ảnh hưởng đó thường được gọi là *effective receptive field*.

Vì vậy, tính receptive field lý thuyết không chứng minh mô hình thật sự sử dụng đồng đều toàn bộ vùng đó. Muốn nghiên cứu vùng ảnh hưởng thực tế, có thể phân tích gradient theo input, perturbation hoặc attribution với quy trình phù hợp.

## 9. Chồng nhiều convolution và lựa chọn kernel

Một mạng sâu thường chồng nhiều lớp kernel nhỏ thay vì dùng một kernel rất lớn ngay từ đầu.

Ví dụ, hai convolution 3 × 3 stride 1 liên tiếp có receptive field lý thuyết 5 × 5:

$$
r_1=3,\qquad r_2=3+(3-1)=5.
$$

Với số kênh trung gian bằng $C$, hai lớp 3 × 3 có khoảng $2\times9C^2=18C^2$ trọng số (bỏ bias), trong khi một lớp 5 × 5 có $25C^2$ trọng số. Hai lớp nhỏ còn có thể đặt activation giữa chúng, tạo thêm phi tuyến. Đây là một lý do kiến trúc dùng kernel nhỏ phổ biến.

Tuy nhiên, hai thiết kế không hoàn toàn tương đương: hai lớp có thêm activation/norm giữa chúng; chiều sâu tăng ảnh hưởng gradient và latency; số kênh, nhóm, padding và vị trí residual làm thay đổi số tham số/đường tính toán; kernel lớn có thể hữu ích nếu bài toán cần tổng hợp ngữ cảnh lớn ở một bước.

### Kernel vuông hay kernel chữ nhật?

Không bắt buộc $K_H=K_W$. Ví dụ kernel 1 × 7 có thể ưu tiên gom ngữ cảnh theo chiều ngang; kernel 7 × 1 theo chiều dọc. Trong chuỗi thời gian một chiều, chỉ có kernel theo trục thời gian; trong video hoặc spectrogram, thiết kế kernel có thể khác nhau theo thời gian và tần số.

Chọn kernel nên dựa trên kích thước và hình dạng mẫu cần nhận diện, độ phân giải input, mức downsampling, receptive field cần có, chi phí tham số/MACs/latency và tính bất biến/nhạy với dịch chuyển mà tác vụ yêu cầu.

## 10. Từ ảnh sang âm thanh, chuỗi thời gian và dữ liệu thể tích

Phép convolution không chỉ áp dụng cho ảnh 2D.

| Lớp | Tensor PyTorch | Kernel | Ví dụ ứng dụng |
| --- | --- | --- | --- |
| `Conv1d` | `[N, C, L]` | 1D | Sóng âm, chuỗi cảm biến, chuỗi token đã biểu diễn thành đặc trưng |
| `Conv2d` | `[N, C, H, W]` | 2D | Ảnh, spectrogram, bản đồ đặc trưng |
| `Conv3d` | `[N, C, D, H, W]` | 3D | Thể tích y tế, video clip, dữ liệu không gian 3D |

### Conv1d và dữ liệu thời gian

Với Conv1d, kernel trượt trên trục $L$. Receptive field cho biết một output phụ thuộc vào bao nhiêu bước thời gian của input. Stride lớn làm giảm độ phân giải thời gian; dilation tăng khoảng nhìn theo thời gian mà không tăng số trọng số kernel.

**Causal convolution** là trường hợp cần thiết khi dự báo tương lai: output tại thời điểm $t$ chỉ được phép phụ thuộc vào input ở thời điểm $t$ và quá khứ, không được nhìn các thời điểm tương lai. Để làm điều này, dùng padding chỉ ở bên trái với lượng $D(K-1)$ cho stride 1, thay vì padding đối xứng.

Ví dụ:

```python
import torch
import torch.nn.functional as F
from torch import nn

class CausalConv1d(nn.Module):
    def __init__(self, in_channels, out_channels, kernel_size, dilation=1):
        super().__init__()
        self.left_pad = dilation * (kernel_size - 1)
        self.conv = nn.Conv1d(
            in_channels,
            out_channels,
            kernel_size=kernel_size,
            stride=1,
            padding=0,
            dilation=dilation,
        )

    def forward(self, x):
        x = F.pad(x, (self.left_pad, 0))
        return self.conv(x)

x = torch.randn(4, 8, 100)  # N, C, thời gian
layer = CausalConv1d(8, 16, kernel_size=3, dilation=2)
y = layer(x)
assert y.shape == (4, 16, 100)
```

Nếu dùng padding đối xứng trong bài toán dự báo chuỗi, output ở thời điểm hiện tại có thể nhìn thấy giá trị tương lai trong cửa sổ. Đây là **data leakage theo thời gian** dù code vẫn chạy và loss vẫn giảm.

### Conv3d và thể tích/video

Conv3d dùng kernel theo ba trục không gian/thời gian. Công thức output áp dụng riêng cho $D,H,W$. Với video, có thể dùng kernel 3D để kết hợp không gian và thời gian; với ảnh y tế, ba trục có thể có độ phân giải vật lý khác nhau (ví dụ khoảng cách giữa lát cắt lớn hơn pixel trong mặt phẳng), nên kernel 3D không nhất thiết phải là hình lập phương đồng nhất.

## 11. Triển khai và kiểm tra shape bằng PyTorch

### Conv2d cơ bản

```python
import torch
from torch import nn

x = torch.randn(8, 3, 64, 64)
conv = nn.Conv2d(
    in_channels=3,
    out_channels=16,
    kernel_size=3,
    stride=2,
    padding=1,
)
y = conv(x)
print(y.shape)  # [8, 16, 32, 32]
assert y.shape == (8, 16, 32, 32)
```

Giải thích: 8 mẫu trong batch; 3 kênh RGB ở đầu vào; 16 filter nên đầu ra có 16 kênh; kernel 3 × 3, stride 2 và padding 1. Mỗi chiều không gian là $\lfloor(64+2-3)/2\rfloor+1=32$.

### Dilation và receptive field

```python
import torch
from torch import nn

x = torch.randn(2, 16, 32, 32)
conv = nn.Conv2d(
    in_channels=16,
    out_channels=32,
    kernel_size=3,
    stride=1,
    padding=2,
    dilation=2,
)
y = conv(x)
assert y.shape == (2, 32, 32, 32)
```

Kernel hiệu dụng là $2(3-1)+1=5$; padding 2 giữ kích thước không gian khi stride 1.

### Kiểm tra số tham số

```python
from torch import nn

conv = nn.Conv2d(3, 16, kernel_size=3, bias=True)
parameter_count = sum(p.numel() for p in conv.parameters())
print(parameter_count)  # 448
assert parameter_count == 448
```

### So sánh groups và depthwise convolution

```python
import torch
from torch import nn

x = torch.randn(4, 32, 64, 64)
standard = nn.Conv2d(32, 64, kernel_size=3, padding=1)
grouped = nn.Conv2d(32, 64, kernel_size=3, padding=1, groups=4)
depthwise = nn.Conv2d(32, 32, kernel_size=3, padding=1, groups=32)

assert standard(x).shape == (4, 64, 64, 64)
assert grouped(x).shape == (4, 64, 64, 64)
assert depthwise(x).shape == (4, 32, 64, 64)

print("standard:", sum(p.numel() for p in standard.parameters()))
print("grouped:", sum(p.numel() for p in grouped.parameters()))
print("depthwise:", sum(p.numel() for p in depthwise.parameters()))
```

Depthwise convolution thường được ghép với pointwise convolution (kernel 1 × 1) để trộn thông tin giữa các kênh. Chỉ depthwise không tự kết hợp các kênh đầu vào khác nhau.

## 12. Chi phí tính toán và trade-off kiến trúc

Với convolution nhóm $G$, số phép nhân-cộng (MACs) gần đúng cho một lớp 2D:

$$
\mathrm{MACs}
=N H_{\mathrm{out}}W_{\mathrm{out}}C_{\mathrm{out}}
\frac{C_{\mathrm{in}}}{G}K_HK_W.
$$

Nếu quy ước một phép nhân-cộng là hai FLOPs, FLOPs xấp xỉ gấp đôi MACs. Một số công cụ báo MACs, số khác báo FLOPs theo quy ước riêng; khi so sánh, cần thống nhất định nghĩa.

### Những lựa chọn thường làm tăng/giảm chi phí

- Tăng $C_{\mathrm{out}}$ làm tăng số kênh đầu ra, tham số và phép tính.
- Tăng $C_{\mathrm{in}}$ làm mỗi filter phải kết hợp nhiều kênh hơn.
- Tăng kernel size làm tăng trọng số và MACs theo diện tích kernel.
- Tăng stride thường giảm kích thước feature map, giảm chi phí các lớp tiếp theo.
- Tăng dilation mở rộng vùng bao phủ mà không tăng số phần tử kernel, nhưng có thể ảnh hưởng hiệu suất kernel và bộ nhớ.
- Tăng groups giảm kết nối giữa kênh, giảm tham số/MACs nhưng cũng thay đổi khả năng trộn đặc trưng.

Số MACs thấp không luôn đồng nghĩa latency thấp hơn trên thiết bị thực tế. Kernel nhỏ, grouped/depthwise, layout tensor, kích thước batch và mức tối ưu của thư viện có thể làm hiệu suất khác nhau. Cần đo trên phần cứng mục tiêu.

## 13. Lỗi thường gặp khi thiết kế convolution

1. **Nhầm số filter với kích thước kernel:** `out_channels` quyết định số feature maps; `kernel_size` quyết định vùng không gian của mỗi filter.
2. **Quên chiều kênh:** kernel convolution chuẩn có trọng số trên tất cả kênh đầu vào, không chỉ là ma trận 2D.
3. **Tính output size mà bỏ dilation:** phải dùng $K_{\mathrm{eff}}=D(K-1)+1$.
4. **Làm tròn output size lên:** công thức chuẩn dùng floor trong cấu hình padding/stride thông thường.
5. **Nghĩ padding='same' luôn hỗ trợ stride bất kỳ:** Conv1d/2d/3d của PyTorch chỉ hỗ trợ chế độ này với stride 1.
6. **Nhầm thứ tự padding của F.pad:** với NCHW 2D, thứ tự là left, right, top, bottom.
7. **Dùng padding đối xứng cho causal convolution:** có thể làm mô hình nhìn thấy tương lai trong tác vụ dự báo.
8. **Cho rằng stride 2 luôn chống aliasing:** downsampling có thể làm mất hoặc gập tần số nếu không kiểm soát tín hiệu.
9. **Tính receptive field chỉ bằng cách cộng kernel size:** cần tính cả dilation và bước nhảy $j$ do stride trước đó.
10. **Nghĩ padding làm tăng receptive field lý thuyết:** padding thay đổi vùng dữ liệu thật ở biên và vị trí căn chỉnh, không làm tăng công thức kích thước receptive field.
11. **Coi receptive field lý thuyết là mức ảnh hưởng đồng đều:** effective receptive field có thể tập trung vào một phần vùng lý thuyết.
12. **Dùng depthwise convolution mà không pointwise mixing:** các kênh không được trộn trực tiếp trong depthwise layer đơn lẻ.
13. **Đánh đồng MACs và FLOPs:** phải ghi quy ước đếm.
14. **Chỉ so số tham số mà không đo latency:** tốc độ phụ thuộc phần cứng và implementation.

## 14. Bài tập tự luyện

### Bài A — Tính kích thước đầu ra

Đầu vào ảnh có shape `[N, 3, 64, 64]`. Lớp Conv2d có `out_channels=24`, kernel 5 × 5, stride 2, padding 2, dilation 1. Tính kích thước đầu ra.

### Bài B — Dilation

Đầu vào một chiều có $L=40$, kernel $K=3$, dilation $D=2$, stride $S=1$, padding $P=2$. Tính kernel hiệu dụng và chiều dài đầu ra. Giải thích vì sao padding 2 giữ nguyên chiều dài.

### Bài C — Padding valid

Input 28 × 28 đi qua hai lớp convolution liên tiếp, mỗi lớp kernel 3 × 3, stride 1, padding 0. Tính kích thước feature map sau từng lớp.

### Bài D — Receptive field nhiều lớp

Một mạng có ba lớp theo thứ tự:

| Lớp | Kernel | Stride | Dilation |
| --- | ---: | ---: | ---: |
| 1 | 3 | 1 | 1 |
| 2 | 3 | 2 | 1 |
| 3 | 3 | 1 | 2 |

Tính receptive field lý thuyết và bước nhảy $j$ ở lớp cuối theo một trục.

### Bài E — Số tham số

Một Conv2d có `in_channels=8`, `out_channels=16`, kernel 3 × 3, `groups=1`, có bias. Tính số tham số. Nếu thay bằng `groups=4` nhưng giữ nguyên các thông số còn lại, số tham số thay đổi thế nào?

### Bài F — Causal convolution

Một chuỗi thời gian có 100 bước. Dùng Conv1d kernel size 5, dilation 2, stride 1. Cần padding trái bao nhiêu để output vẫn dài 100 và không nhìn tương lai? Vì sao padding đối xứng không phù hợp?

### Bài G — Chọn stride và receptive field

Một mô hình segmentation cần định vị chính xác các vật thể rất nhỏ. Nhóm tăng stride ở hai tầng đầu từ 1 lên 4 để giảm VRAM. Hãy phân tích lợi ích và rủi ro, nêu ít nhất hai cách giữ thông tin không gian hoặc mở rộng ngữ cảnh mà không downsample quá sớm.

### Đáp án tự đối chiếu

**A.** Mỗi chiều:

$$
L_{\mathrm{out}}=
\left\lfloor\frac{64+2(2)-1(5-1)-1}{2}+1\right\rfloor
=\lfloor31.5\rfloor+1=32.
$$

Output shape là `[N, 24, 32, 32]`.

**B.** Kernel hiệu dụng $K_{\mathrm{eff}}=2(3-1)+1=5$. Output:

$$
L_{\mathrm{out}}=\left\lfloor\frac{40+4-5}{1}\right\rfloor+1=40.
$$

Padding tổng cộng 4 phần tử, hai phía mỗi phía 2, bù đúng phần mở rộng hiệu dụng 5 của kernel để giữ chiều dài ở stride 1.

**C.** Sau lớp đầu: $28-3+1=26$, nên feature map 26 × 26. Sau lớp thứ hai: $26-3+1=24$, nên còn 24 × 24.

**D.** Khởi tạo $r_0=1,j_0=1$. Lớp 1: $r_1=3,j_1=1$. Lớp 2: $r_2=3+(3-1)\times1\times1=5,j_2=2$. Lớp 3: $r_3=5+(3-1)\times2\times2=13,j_3=2$. Receptive field cuối 13 và bước nhảy 2.

**E.** Với groups 1: $16\times8\times3\times3+16=1\,168$ tham số. Với groups 4: $16\times(8/4)\times3\times3+16=304$ tham số. Số tham số giảm do mỗi output channel chỉ kết nối với một phần kênh input.

**F.** Padding trái $D(K-1)=2(5-1)=8$ bước; không padding phải. Với stride 1, output length $=100+8-8=100$. Padding đối xứng đưa một phần input tương lai vào cửa sổ của output hiện tại, gây leakage cho dự báo causal.

**G.** Stride lớn giảm kích thước feature map và chi phí các tầng sau, nhưng có thể loại bỏ tín hiệu vật thể nhỏ, làm định vị thô và tăng aliasing. Có thể giữ stride nhỏ ở tầng đầu, chỉ downsample sau khi trích đặc trưng; dùng dilation để mở rộng receptive field; dùng skip connections/decoder đa tỉ lệ để khôi phục chi tiết; hoặc dùng anti-aliasing/downsampling được kiểm soát. Cần so sánh metric theo kích thước vật thể và latency/VRAM trên validation.

## 15. Checklist khi thiết kế một lớp convolution

- [ ] Xác định đúng thứ tự chiều tensor và số kênh đầu vào.
- [ ] Chọn `out_channels` theo số feature maps cần học.
- [ ] Ghi rõ `kernel_size`, `stride`, `padding`, `dilation` và `groups`.
- [ ] Tính output shape bằng công thức trước khi ghép các tầng.
- [ ] Kiểm tra padding đối xứng/bất đối xứng và quy ước biên.
- [ ] Với chuỗi thời gian dự báo, bảo đảm convolution causal và không nhìn tương lai.
- [ ] Tính receptive field theo cả kernel, dilation và stride của các tầng trước.
- [ ] Kiểm tra vùng biên nơi receptive field chứa padding thay vì dữ liệu thật.
- [ ] Cân bằng receptive field với độ phân giải cần giữ cho tác vụ.
- [ ] Ước lượng tham số/MACs và đo latency trên phần cứng triển khai.
- [ ] Với grouped/depthwise conv, xác nhận cách trộn thông tin giữa các kênh.
- [ ] So sánh kiến trúc trên cùng split, metric và ngân sách huấn luyện.

**Kết luận:** Kernel xác định vùng và trọng số được áp dụng; stride quyết định khoảng dịch và mức giảm độ phân giải; padding điều khiển cách xử lý biên và kích thước output; dilation mở rộng vùng kernel lấy mẫu; receptive field mô tả vùng input có thể ảnh hưởng đến đặc trưng ở tầng sâu. Trong **AI_DEEP_LEARNING**, cần kết hợp các yếu tố này với số kênh, cấu trúc dữ liệu và mục tiêu ảnh, âm thanh, văn bản, chuỗi thời gian hoặc đồ thị để thiết kế mạng tích chập có khả năng biểu diễn phù hợp và chi phí tính toán có thể kiểm soát.
