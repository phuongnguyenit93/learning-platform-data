# Layer normalization, group normalization và instance normalization

Trong mạng nơ-ron sâu, phân phối và độ lớn của các activation có thể rất khác nhau giữa các lớp, vị trí không gian, đặc trưng và ví dụ. Điều này tác động đến độ lớn tín hiệu, gradient và độ ổn định khi tối ưu. **Normalization** là một nhóm kỹ thuật biến đổi activation dựa trên thống kê trung bình và phương sai của một tập phần tử được lựa chọn. Điểm khác nhau quan trọng nhất giữa **Layer Normalization (LN)**, **Group Normalization (GN)** và **Instance Normalization (IN)** là: **những phần tử nào được đưa vào cùng một nhóm để tính thống kê chuẩn hóa?**

Bài thuộc chương **Chuẩn hóa và điều chuẩn** trong module **AI_DEEP_LEARNING**. Các kỹ thuật này liên quan trực tiếp đến việc thiết kế, huấn luyện và đánh giá mạng cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; chúng cũng là biến số quan trọng khi so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

> **Phạm vi:** Bài tập trung vào cách tính, chọn trục chuẩn hóa, hành vi train/eval, tác động đến biểu diễn và triển khai thực tế. Normalization có thể giúp tối ưu và trong vài bối cảnh mang tác động điều chuẩn gián tiếp, nhưng **không đồng nghĩa với regularization có penalty**, không thay thế kiểm soát overfitting và không bảo đảm cải thiện mọi mô hình.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt LN, GN, IN và Batch Normalization (BN) theo nhóm phần tử dùng để tính mean/variance.
2. Tính tay kết quả chuẩn hóa trên tensor nhỏ, nêu đúng kích thước và các trục tính thống kê.
3. Suy ra quan hệ giữa GN với \(G=1\), GN với \(G=C\), LN và IN; phân biệt **thống kê giống nhau** với **lớp hoàn toàn tương đương**.
4. Giải thích tác dụng của \(\varepsilon\), hệ số học được \(\gamma,\beta\), kích thước nhóm và số chiều không gian.
5. Sử dụng đúng API PyTorch và TensorFlow/Keras cho tensor ảnh NCHW/NHWC và tensor chuỗi \((B,T,D)\).
6. Chọn phương pháp chuẩn hóa hợp lý cho CNN batch nhỏ, Transformer, bài toán biến đổi phong cách ảnh và đầu vào theo chuỗi.
7. Tránh sai sót do nhầm trục, padding, chuẩn hóa trên thời gian tương lai hoặc đặt layer ở vị trí không phù hợp.
8. Thiết kế thí nghiệm đo chất lượng, tốc độ, bộ nhớ và độ ổn định trên cùng điều kiện dữ liệu.

## 2. Công thức chuẩn hóa chung

Cho một tập \(S\) gồm \(m=|S|\) activation cần chuẩn hóa. Với \(x_i\) là phần tử thứ \(i\) trong tập đó:

\[
\mu_S=\frac1m\sum_{i\in S}x_i,\qquad
\sigma_S^2=\frac1m\sum_{i\in S}(x_i-\mu_S)^2.
\]

Giá trị đã chuẩn hóa là:

\[
\boxed{\widehat x_i=
\frac{x_i-\mu_S}{\sqrt{\sigma_S^2+\varepsilon}}}.
\]

Nếu layer có tham số affine học được:

\[
\boxed{y_i=\gamma_i\widehat x_i+\beta_i}.
\]

Trong đó:

- **Mean** \(\mu_S\) dịch các phần tử trong nhóm về gần tâm 0.
- **Variance** \(\sigma_S^2\) mô tả mức phân tán; công thức chuẩn hóa thường dùng mẫu số \(m\), không phải \(m-1\).
- **\(\varepsilon>0\)** tránh chia cho 0 và ảnh hưởng đến hành vi khi phương sai rất nhỏ.
- **\(\gamma\)** học lại thang đo cần thiết.
- **\(\beta\)** học lại độ lệch cần thiết.

Khi \(\varepsilon\) nhỏ so với variance, \(\widehat x\) có mean gần 0 và variance gần 1 theo nhóm; với variance rất nhỏ, variance sau chuẩn hóa có thể nhỏ hơn 1 đáng kể do \(\varepsilon\).

**Quan trọng:** \(\gamma,\beta\) có thể là một hệ số cho mỗi channel, cho mỗi feature, hoặc cho từng vị trí trong một shape tùy loại normalization và cách khai báo. Không mặc định mọi layer có cùng số tham số affine.

### 2.1. Ví dụ một nhóm bốn giá trị

Cho \(S=[1,2,3,4]\), với \(\varepsilon\) đủ nhỏ để bỏ qua trong phép tính minh họa:

\[
\mu=\frac{1+2+3+4}{4}=2{,}5,
\]

\[
\sigma^2=
\frac{(1-2{,}5)^2+(2-2{,}5)^2+(3-2{,}5)^2+(4-2{,}5)^2}{4}
=1{,}25.
\]

Suy ra:

\[
\widehat x\approx
[-1{,}34164,\ -0{,}44721,\ 0{,}44721,\ 1{,}34164].
\]

Nếu \(\gamma=2,\beta=1\), kết quả affine:

\[
y=2\widehat x+1
\approx[-1{,}68328,\ 0{,}10558,\ 1{,}89442,\ 3{,}68328].
\]

Dù các bước chuẩn hóa làm nhóm dữ liệu có đặc tính thống kê nhất định, affine cho mạng khả năng lựa chọn biểu diễn có thang đo và độ lệch khác. Đây là lý do normalization không đơn giản chỉ là “ép mọi feature phải có mean 0 và variance 1” ở đầu ra cuối cùng của layer.

## 3. Điểm cốt lõi: chọn các trục để tính thống kê

Xét tensor đặc trưng CNN ở định dạng PyTorch **NCHW**:

\[
X\in\mathbb R^{N\times C\times H\times W},
\]

trong đó:

- \(N\): số mẫu trong batch.
- \(C\): số kênh đặc trưng.
- \(H,W\): hai trục không gian.

Ba kỹ thuật chuẩn hóa có thể được mô tả bằng cách chọn tập \(S\) khác nhau:

| Phương pháp | Tập phần tử dùng chung mean/variance trong NCHW | Phụ thuộc các mẫu khác trong batch? | Kích thước nhóm |
|---|---|---|---|
| **BatchNorm2d** | Mọi mẫu \(N\) và mọi vị trí \(H,W\) của cùng channel \(c\) | **Có** trong train | \(NHW\) trên mỗi channel |
| **LayerNorm toàn CHW** | Mọi channel và vị trí \(C,H,W\) của từng mẫu \(n\) | Không | \(CHW\) trên mỗi mẫu |
| **GroupNorm với \(G\) nhóm** | Các channel thuộc cùng nhóm \(g\), cùng mọi vị trí \(H,W\), trong một mẫu \(n\) | Không | \((C/G)HW\) trên mỗi mẫu và nhóm |
| **InstanceNorm2d** | Mọi vị trí \(H,W\) của cùng channel \(c\), trong một mẫu \(n\) | Không, theo mặc định | \(HW\) trên mỗi mẫu và channel |

Bảng dùng **LayerNorm toàn CHW** để đối chiếu trực tiếp với GN/IN. Trong Transformer hoặc CNN có LayerNorm theo **channel ở mỗi pixel**, tập chuẩn hóa thường khác; không được gọi mọi LayerNorm là “luôn lấy mean trên tất cả CHW”.

### 3.1. Hình dung các trục

~~~mermaid
flowchart TD
    X["X: N × C × H × W"] --> BN["BN: nhóm theo channel c\nthống kê trên N,H,W"]
    X --> LN["LN toàn CHW: nhóm theo mẫu n\nthống kê trên C,H,W"]
    X --> GN["GN: nhóm theo n và group g\nthống kê trên C/G,H,W"]
    X --> IN["IN: nhóm theo n và channel c\nthống kê trên H,W"]
    BN --> OUT["Trừ mean, chia std, affine tùy cấu hình"]
    LN --> OUT
    GN --> OUT
    IN --> OUT
~~~

Một thay đổi nhỏ trong trục thống kê có thể tạo ra biểu diễn rất khác, ngay cả với cùng tensor đầu vào. **Batch size nhỏ** là lý do thường cân nhắc LN/GN/IN thay BN, nhưng không phải lý do duy nhất: phải xem đặc điểm channel, chiều không gian, độ dài chuỗi và thông tin mà nhiệm vụ cần giữ lại.

## 4. Layer Normalization (LN)

### 4.1. Định nghĩa tổng quát

Layer Normalization chuẩn hóa **những chiều feature được chỉ định** trong từng phần tử/nhóm độc lập với batch. Với vector feature \(h\in\mathbb R^D\):

\[
\mu=\frac1D\sum_{j=1}^{D}h_j,\qquad
\sigma^2=\frac1D\sum_{j=1}^{D}(h_j-\mu)^2,
\]

\[
\boxed{
y_j=\gamma_j\frac{h_j-\mu}{\sqrt{\sigma^2+\varepsilon}}+\beta_j}.
\]

Với dạng thường gặp, \(\gamma,\beta\in\mathbb R^D\), tức mỗi feature có tham số affine riêng. Thống kê ở ví dụ này không phụ thuộc vào số phần tử trong batch.

### 4.2. LN trong Transformer: theo từng token

Giả sử tensor có shape:

\[
X\in\mathbb R^{B\times T\times D},
\]

với \(B\) là batch, \(T\) là số token/time step, \(D\) là chiều embedding. Cấu hình thông dụng:

~~~python
import torch
from torch import nn

x = torch.randn(4, 16, 128)  # (batch, token, feature)
ln = nn.LayerNorm(128)        # normalized_shape là 128

y = ln(x)
print(y.shape)                # (4, 16, 128)
~~~

Với nn.LayerNorm(128), PyTorch tính mean/variance trên **trục cuối D**, cho từng cặp \((b,t)\) riêng biệt. Không gộp tất cả token và không gộp các mẫu trong batch.

Cấu hình này có đặc tính quan trọng: LN tại token \(t\) **không trực tiếp trộn thống kê với token tương lai**. Điều đó phù hợp với mô hình ngôn ngữ tự hồi quy (causal), miễn các layer còn lại cũng tuân thủ causal mask.

LN **không thay thế attention mask**: token padding vẫn có thể cần mask để không góp vào attention hoặc loss; LN chỉ chuẩn hóa feature ở mỗi vị trí.

### 4.3. LN trong CNN: có hơn một cách đặt trục

Một tensor CNN NCHW có shape \((N,C,H,W)\). Hai lựa chọn đều dùng LayerNorm nhưng có ý nghĩa khác:

**A. LN trên toàn \(C,H,W\) của mỗi ảnh:**

~~~python
x = torch.randn(2, 32, 8, 8)
ln_all = nn.LayerNorm((32, 8, 8))
y = ln_all(x)
~~~

Thống kê được tính trên cả \(32\cdot8\cdot8\) phần tử trong mỗi mẫu. Với mặc định elementwise_affine=True, PyTorch tạo \(\gamma,\beta\) **theo từng phần tử của shape \((32,8,8)\)**, nên số tham số lớn và bị gắn với chiều không gian 8×8.

**B. LN trên channel \(C\) tại mỗi pixel:**

~~~python
x = torch.randn(2, 32, 8, 8)  # NCHW
ln_channels = nn.LayerNorm(32)

x_nhwc = x.permute(0, 2, 3, 1)    # (N,H,W,C)
y_nhwc = ln_channels(x_nhwc)      # normalize trên C
y = y_nhwc.permute(0, 3, 1, 2)    # trở lại NCHW
~~~

Lúc này thống kê tính trên 32 channel **riêng tại từng pixel**, và \(\gamma,\beta\) có shape \((32,)\). Hai cấu hình **không tương đương**, dù đều có tên LayerNorm. Khi đọc một kiến trúc như ConvNeXt hoặc dùng LN cho CNN, phải kiểm tra cụ thể cách sắp xếp trục và phép chuẩn hóa.

### 4.4. Khi nào cân nhắc LN?

- Transformer, attention và MLP trên embedding token/patch.
- Mô hình chuỗi có batch size thay đổi.
- Kiến trúc residual dùng **pre-norm** hoặc **post-norm**.
- Những bối cảnh cần normalization độc lập với các mẫu khác trong batch.

LN không luôn tối ưu cho CNN xử lý mọi ảnh. Trong CNN, chọn giữa LN theo channel, LN toàn CHW, GN và BN cần dựa trên thiết kế thực nghiệm và chi phí chuyển layout/bộ nhớ.

## 5. Group Normalization (GN)

### 5.1. Định nghĩa và ký hiệu

Với tensor \(X\in\mathbb R^{N\times C\times H\times W}\), chia \(C\) channel thành \(G\) nhóm không chồng lấn, mỗi nhóm có:

\[
C_g=C/G,
\]

giả sử \(C\) chia hết cho \(G\).

Với mẫu \(n\), nhóm \(g\), tập phần tử:

\[
S_{n,g}=
\{(n,c,h,w)\mid c\in\mathcal C_g,\ 
1\le h\le H,\ 1\le w\le W\}.
\]

Có:

\[
m=|S_{n,g}|=\frac CG HW.
\]

Tính mean và variance của từng nhóm:

\[
\mu_{n,g}=\frac1m
\sum_{c\in\mathcal C_g}\sum_{h,w}X_{n,c,h,w},
\]

\[
\sigma^2_{n,g}=\frac1m
\sum_{c\in\mathcal C_g}\sum_{h,w}
(X_{n,c,h,w}-\mu_{n,g})^2.
\]

Sau đó:

\[
\boxed{
Y_{n,c,h,w}
=\gamma_c
\frac{X_{n,c,h,w}-\mu_{n,g(c)}}
{\sqrt{\sigma^2_{n,g(c)}+\varepsilon}}
+\beta_c
}.
\]

Trong PyTorch GroupNorm thông thường, \(\gamma_c,\beta_c\) là **tham số theo channel**, không phải theo từng pixel. Việc phân nhóm channel là quyết định của kiến trúc; nhóm channel gần nhau trong thứ tự tensor không nhất thiết tương ứng với nhóm ngữ nghĩa có thể giải thích được.

### 5.2. Lựa chọn số nhóm \(G\)

Điều kiện hợp lệ:

\[
1\le G\le C,\qquad C\bmod G=0.
\]

Ví dụ với \(C=32\):

| \(G\) | Channel mỗi nhóm \(C/G\) | Tập thống kê trên mỗi mẫu |
|---:|---:|---|
| 1 | 32 | Toàn bộ 32 channel và mọi vị trí không gian |
| 2 | 16 | 16 channel × H × W |
| 4 | 8 | 8 channel × H × W |
| 8 | 4 | 4 channel × H × W |
| 16 | 2 | 2 channel × H × W |
| 32 | 1 | Từng channel riêng trên H × W |

Không có giá trị \(G\) tốt nhất phổ quát. Nhiều nhóm tạo thống kê cục bộ hơn theo channel; ít nhóm trộn nhiều channel vào một thống kê hơn. Độ phân tán và thông tin giữ lại phụ thuộc \(C,H,W\), kích thước nhóm, loại đặc trưng và nhiệm vụ.

### 5.3. API PyTorch

~~~python
import torch
from torch import nn

x = torch.randn(2, 32, 16, 16)  # NCHW

gn = nn.GroupNorm(
    num_groups=8,
    num_channels=32,
    eps=1e-5,
    affine=True,
)
y = gn(x)

print(y.shape)  # (2, 32, 16, 16)
print(gn.weight.shape)  # torch.Size([32])
print(gn.bias.shape)    # torch.Size([32])
~~~

Nếu chọn num_groups=7 với num_channels=32, cấu hình không hợp lệ vì \(32\) không chia hết cho \(7\). Việc kiểm tra chia hết nên được thực hiện khi xây kiến trúc, nhất là CNN thay đổi số kênh giữa các stage.

### 5.4. Tại sao GN phù hợp với CNN batch nhỏ?

BatchNorm2d tính thống kê theo batch (và các vị trí không gian) trong train; nếu batch rất nhỏ, thống kê có thể nhiễu hoặc không đại diện, tùy dữ liệu. GN không dùng các mẫu khác, nên **kết quả chuẩn hóa của một mẫu không đổi do thêm/bớt mẫu khác trong batch**, nếu giữ nguyên đầu vào và trạng thái layer.

Điều này làm GN thường đáng thử với:

- Phát hiện vật thể/phân đoạn ảnh độ phân giải lớn, batch mỗi GPU nhỏ.
- CNN xử lý âm thanh dạng spectrogram.
- Mô hình mà mỗi thiết bị huấn luyện chỉ chứa rất ít mẫu.
- Những hệ thống mà tính phụ thuộc giữa các mẫu trong batch là không mong muốn.

GN có thể giảm độ nhạy với batch size so với BN, nhưng không đảm bảo **độ chính xác cao hơn**; cần thí nghiệm đối chứng, nhất là khi batch lớn hoặc pretrained weights sử dụng BN.

## 6. Instance Normalization (IN)

### 6.1. Định nghĩa

Với NCHW, Instance Normalization tính thống kê **riêng cho từng mẫu \(n\) và từng channel \(c\)**, trên các vị trí không gian:

\[
\mu_{n,c}=\frac1{HW}\sum_{h,w}X_{n,c,h,w},
\]

\[
\sigma^2_{n,c}=\frac1{HW}
\sum_{h,w}(X_{n,c,h,w}-\mu_{n,c})^2.
\]

Đầu ra:

\[
\boxed{
Y_{n,c,h,w}
=\gamma_c
\frac{X_{n,c,h,w}-\mu_{n,c}}
{\sqrt{\sigma^2_{n,c}+\varepsilon}}
+\beta_c
}.
\]

Trong nhiều triển khai, affine \(\gamma,\beta\) có thể được bật hoặc tắt. **PyTorch InstanceNorm2d mặc định affine=False và track_running_stats=False**, nên khác GroupNorm mặc định affine=True ngay cả khi các thống kê trùng nhau.

### 6.2. Khác biệt biểu diễn so với GN và LN

IN chuẩn hóa mỗi channel riêng, nên có xu hướng loại bớt thông tin về **mean và contrast/scale trong không gian** của channel đó. Điều này có thể hữu ích trong style transfer hoặc khi nhiễu về phong cách/thống kê ảnh không liên quan tới nhãn.

Nhưng trong những nhiệm vụ mà độ sáng, cường độ âm thanh, biên độ cảm biến hoặc giá trị tuyệt đối mang tín hiệu quan trọng, IN có thể **loại bỏ đặc trưng hữu ích**. Ví dụ, nếu cần dự báo dựa vào mức tín hiệu tuyệt đối, chuẩn hóa mỗi cửa sổ thời gian riêng biệt có thể xóa thông tin về mức trung bình hoặc độ biến thiên của cửa sổ. Không chọn IN chỉ vì khả năng chịu batch nhỏ.

### 6.3. API PyTorch cho ảnh

~~~python
import torch
from torch import nn

x = torch.randn(4, 16, 32, 32)

instance_norm = nn.InstanceNorm2d(
    num_features=16,
    eps=1e-5,
    affine=False,
    track_running_stats=False,
)
y = instance_norm(x)

print(y.shape)  # (4, 16, 32, 32)
~~~

InstanceNorm1d thường dùng cho \((N,C,L)\), InstanceNorm2d cho \((N,C,H,W)\), InstanceNorm3d cho \((N,C,D,H,W)\). Tên "instance" nói tới việc thống kê được tính **riêng từng mẫu** và channel, không có nghĩa nó chỉ phù hợp khi batch size bằng 1.

Nếu track_running_stats=True, InstanceNorm của PyTorch có thể sử dụng thống kê chạy tích lũy trong chế độ eval. Vì vậy nhận định "IN luôn tính cùng cách trong train và eval" **chỉ đúng với cấu hình không theo dõi running stats**.

### 6.4. Lưu ý khi kích thước không gian bằng 1

Nếu channel chỉ có một phần tử không gian cần chuẩn hóa, variance của nhóm bằng 0 và thống kê không còn hữu ích. Một số triển khai InstanceNorm có thể yêu cầu nhiều hơn một phần tử không gian trong chế độ dùng thống kê đầu vào. Đối với layer rất sâu với \(H=W=1\), cần kiểm tra tương thích shape, lựa chọn normalization khác hoặc thay đổi vị trí layer.

## 7. Quan hệ giữa LN, GN và IN

Những quan hệ sau thường được phát biểu ngắn gọn nhưng dễ gây hiểu lầm khi triển khai.

### 7.1. GroupNorm với \(G=1\)

Khi chỉ có một nhóm:

\[
G=1\Longrightarrow C/G=C.
\]

GN tính thống kê trên **toàn bộ C,H,W trong mỗi mẫu**, giống LN được cấu hình chuẩn hóa trên toàn bộ \((C,H,W)\).

Vì vậy:

\[
\boxed{
\operatorname{GN}(G=1)
\text{ và LN toàn CHW có cùng tập tính mean/variance}
}.
\]

Tuy nhiên:

- GN thường học affine theo **channel** \((C,)\).
- PyTorch LayerNorm((C,H,W)) mặc định học affine theo **từng phần tử** \((C,H,W)\).
- LN theo **channel tại mỗi pixel** có tập thống kê khác GN(G=1).

Do đó không được kết luận hai **layer** luôn giống nhau khi affine được bật. Nếu tắt affine và dùng cùng \(\varepsilon\), kết quả chuẩn hóa phải khớp đến sai số số học theo cùng quy ước variance.

### 7.2. GroupNorm với \(G=C\)

Khi mỗi nhóm chỉ có một channel:

\[
G=C\Longrightarrow C/G=1.
\]

GN tính thống kê trên H,W của mỗi mẫu và channel, **giống IN2d dùng input stats**.

\[
\boxed{
\operatorname{GN}(G=C)
\text{ có cùng tập mean/variance với IN2d}
}.
\]

Điều kiện để đầu ra trùng về số học: \(\varepsilon\) thống nhất, affine tắt hoặc affine cùng giá trị, cùng dữ liệu và cùng chế độ thống kê đầu vào. Nếu InstanceNorm theo dõi running stats và dùng chúng ở eval, tương đương này không còn giữ trong chế độ đó.

### 7.3. LN theo channel không phải IN

Trong CNN dạng NHWC:

- **LN(axis=-1)** ở mỗi \((n,h,w)\) chuẩn hóa **qua các channel**.
- **IN2d** ở mỗi \((n,c)\) chuẩn hóa **qua các vị trí H,W**.

Hai phép này khác nhau về trục thống kê. Với tensor \((N,C,H,W)\), không nên chỉ so sánh tên class và số chiều cuối mà bỏ qua cách sắp xếp dữ liệu.

## 8. Ví dụ tính tay trên một tensor ảnh nhỏ

Xét một mẫu \(N=1\), \(C=4\) channel, mỗi channel có \(H=W=2\) (bốn phần tử):

\[
X_1=[1,1,1,1],\quad
X_2=[2,3,4,5],
\]

\[
X_3=[6,7,8,9],\quad
X_4=[10,10,10,10].
\]

Chọn \(\gamma=1,\beta=0\); để phép tính gọn, tạm bỏ qua \(\varepsilon\) khi variance dương. Đây là ví dụ toán học trên tensor giả định, **không phải dữ liệu ảnh thực**.

### 8.1. InstanceNorm2d

Thống kê riêng theo channel:

| Channel | Mean | Variance (chia cho 4) |
|---|---:|---:|
| \(X_1\) | 1 | 0 |
| \(X_2\) | 3,5 | 1,25 |
| \(X_3\) | 7,5 | 1,25 |
| \(X_4\) | 10 | 0 |

Với \(X_2=[2,3,4,5]\), đầu ra chuẩn hóa xấp xỉ:

\[
[-1{,}34164,\ -0{,}44721,\ 0{,}44721,\ 1{,}34164].
\]

Với các channel hằng \(X_1,X_4\), vì tử số \(x-\mu=0\), đầu ra trước affine đều là 0 **khi có \(\varepsilon>0\)**. Không được tính trực tiếp \(0/\sqrt0\) trong ví dụ: \(\varepsilon\) chính là cơ chế giúp phép tính xác định.

### 8.2. GroupNorm với \(G=2\)

Hai nhóm là \(\{X_1,X_2\}\) và \(\{X_3,X_4\}\).

Nhóm thứ nhất có tổng \(4+14=18\), gồm tám phần tử:

\[
\mu_{g1}=18/8=2{,}25.
\]

Tổng bình phương độ lệch bằng \(17{,}5\), do đó:

\[
\sigma_{g1}^2=17{,}5/8=2{,}1875.
\]

Nhóm thứ hai có tổng \(30+40=70\):

\[
\mu_{g2}=70/8=8{,}75,\qquad
\sigma_{g2}^2=2{,}1875.
\]

Chẳng hạn phần tử đầu tiên của \(X_2\) có giá trị 2, thuộc nhóm 1:

\[
\widehat x_{\mathrm{GN}}
=\frac{2-2{,}25}{\sqrt{2{,}1875}}
\approx-0{,}16903.
\]

Cùng phần tử này dưới InstanceNorm2d là:

\[
\widehat x_{\mathrm{IN}}
=\frac{2-3{,}5}{\sqrt{1{,}25}}
\approx-1{,}34164.
\]

Khác biệt này xuất phát hoàn toàn từ **tập thống kê**, không cần thay tham số học.

### 8.3. LN toàn CHW hoặc GroupNorm với \(G=1\)

Toàn bộ 16 phần tử có:

\[
\mu_{\mathrm{all}}=(18+70)/16=5{,}5.
\]

Phương sai bằng \(12{,}75\). Một cách kiểm tra là tổng hợp hai nhóm có mean 2,25 và 8,75, cùng variance nội bộ 2,1875:

\[
\sigma^2_{\mathrm{all}}
=2{,}1875+(3{,}25)^2
=2{,}1875+10{,}5625
=12{,}75.
\]

Phần tử có giá trị 2 sau chuẩn hóa:

\[
\widehat x_{\mathrm{LN\ all}}
=\frac{2-5{,}5}{\sqrt{12{,}75}}
\approx-0{,}98020.
\]

So sánh cùng một phần tử:

| Phương pháp | Mean dùng | Variance dùng | Giá trị chuẩn hóa của \(x=2\) |
|---|---:|---:|---:|
| IN2d, channel 2 | 3,5 | 1,25 | \(-1{,}34164\) |
| GN, \(G=2\), nhóm 1 | 2,25 | 2,1875 | \(-0{,}16903\) |
| GN, \(G=1\) hoặc LN toàn CHW | 5,5 | 12,75 | \(-0{,}98020\) |

Cùng tensor và cùng \(\gamma,\beta\) nhưng đầu ra khác nhau. Đây là lý do khi thay BN bằng GN/LN/IN trong một kiến trúc, không thể coi đó chỉ là thay tên layer.

## 9. Chế độ train/eval và running statistics

### 9.1. BatchNorm có trạng thái chạy

Với BatchNorm2d điển hình:

- **Train:** dùng mean/variance từ batch hiện tại và vị trí không gian; đồng thời cập nhật running mean/variance.
- **Eval:** thường dùng running statistics đã tích lũy trong train.

Do đó, đầu ra có thể khác giữa model.train() và model.eval() ngay trên cùng một tensor. Kích thước batch, thứ tự dữ liệu và dữ liệu domain mới có thể ảnh hưởng tới kết quả.

### 9.2. LN và GN thường không có running mean/variance

LayerNorm và GroupNorm trong PyTorch dùng thống kê của input ở cả train và eval, không tích lũy mean/variance chạy như BatchNorm. Với input cố định và cùng tham số, chỉ xét riêng layer LN/GN, thay đổi train/eval **không làm thay đổi phép chuẩn hóa**.

Điều này không có nghĩa **toàn bộ mô hình** cho cùng kết quả trong hai chế độ: Dropout và các tầng khác vẫn có thể thay đổi hành vi.

### 9.3. IN phụ thuộc cấu hình track_running_stats

InstanceNorm của PyTorch mặc định dùng thống kê input và không theo dõi running stats. Khi track_running_stats=True, chế độ eval có thể dùng thống kê đã tích lũy.

| Layer PyTorch | Thống kê train | Thống kê eval điển hình | Có phụ thuộc batch khác? |
|---|---|---|---|
| BatchNorm2d (track_running_stats=True) | Batch và không gian | Running stats | Có trong train |
| LayerNorm | Các normalized dimensions của input | Cùng các trục input | Không |
| GroupNorm | Theo nhóm channel trong mỗi mẫu | Cùng các nhóm input | Không |
| InstanceNorm2d (track_running_stats=False) | Theo channel và không gian mỗi mẫu | Cùng các trục input | Không |
| InstanceNorm2d (track_running_stats=True) | Theo channel và không gian mỗi mẫu | Running stats | Không dùng các mẫu khác để chuẩn hóa input lúc train theo định nghĩa IN, nhưng trạng thái running được cập nhật qua các batch |

**Ghi chú:** Các framework và phiên bản có thể dùng quy ước cập nhật moving variance khác nhau. Khi cần tái lập chính xác, kiểm tra cấu hình và phép tính của API cụ thể thay vì suy ra từ tên chuẩn hóa.

## 10. Gradient qua normalization và hệ quả tối ưu

Normalization dùng mean và variance **tính từ activation đầu vào**, nên gradient không chỉ đi qua phép trừ/chia mà còn đi qua chính mean/variance đó. Các phần tử trong **cùng nhóm chuẩn hóa** liên hệ với nhau trong backward.

### 10.1. Phác thảo đạo hàm trong một nhóm

Với một nhóm \(m\) phần tử:

\[
\widehat x_i=\frac{x_i-\mu}{\sqrt{\sigma^2+\varepsilon}},
\qquad y_i=\gamma_i\widehat x_i+\beta_i.
\]

Đặt:

\[
g_i=\frac{\partial L}{\partial y_i}\gamma_i,\qquad
s=\frac1{\sqrt{\sigma^2+\varepsilon}}.
\]

Khi các tham số affine là hằng số đối với phép tính gradient theo \(x\), quy tắc đạo hàm chuẩn hóa cho:

\[
\boxed{
\frac{\partial L}{\partial x_i}
=\frac{s}{m}
\left[
m g_i-\sum_{j\in S}g_j
-\widehat x_i\sum_{j\in S}g_j\widehat x_j
\right]
}.
\]

Biểu thức cho thấy gradient của phần tử \(i\) phụ thuộc tổng gradient và giá trị chuẩn hóa **của tất cả phần tử cùng nhóm**. Với LN/GN/IN, tập \(S\) khác nhau, nên đồ thị phụ thuộc và gradient cũng khác nhau.

Gradient affine riêng:

\[
\frac{\partial L}{\partial\gamma_i}
\text{ nhận đóng góp từ }\widehat x_i,
\qquad
\frac{\partial L}{\partial\beta_i}
\text{ nhận đóng góp từ }1,
\]

và được **cộng qua tất cả vị trí dùng chung** tham số affine đó. Ví dụ với GN, \(\gamma_c,\beta_c\) được dùng trên nhiều mẫu và nhiều pixel của cùng channel.

Trong code thực tế, autograd thực hiện những phép đạo hàm này; việc tự tính tay thường chỉ cần khi kiểm tra layer custom hoặc phân tích lỗi gradient.

### 10.2. Normalization có giải quyết gradient biến mất không?

Normalization có thể làm phân phối activation dễ tối ưu hơn trong một số cấu hình, nhưng không phải phương thuốc tuyệt đối cho gradient biến mất/bùng nổ. Tín hiệu gradient còn phụ thuộc:

- Cấu trúc residual/skip connection;
- Hàm activation, khởi tạo kernel và learning rate;
- Loss và cách giảm theo batch/token;
- Độ sâu và cách ghép attention/convolution;
- Giới hạn số học của dtype/precision.

Muốn kết luận normalization cụ thể cải thiện tối ưu, phải so sánh **gradient norm, đường loss, độ nhạy learning rate và metric validation** trên những điều kiện tương đương.

### 10.3. Normalization khác regularization trực tiếp

| Cơ chế | Tác động chính | Có penalty cộng tường minh vào loss? |
|---|---|---|
| LN/GN/IN | Chuẩn hóa activation theo nhóm phần tử | Không mặc định |
| Weight decay/L2 penalty | Hạn chế độ lớn tham số theo quy tắc tối ưu | Có thể là penalty hoặc cập nhật tách riêng, tùy thuật toán |
| Dropout | Ngẫu nhiên vô hiệu hóa activation trong train | Không phải cùng phép chuẩn hóa |
| Data augmentation | Thay đổi mẫu được đưa vào train | Không trực tiếp |
| Early stopping | Chọn thời điểm dừng theo validation | Không |
| Label smoothing | Thay đổi mục tiêu nhãn trong loss | Có thay đổi objective |

LN/GN/IN có thể thay đổi tính chất tối ưu và khái quát hóa, nhưng nếu mục tiêu là giảm overfitting, cần đánh giá thực nghiệm và cân nhắc thêm các kỹ thuật điều chuẩn phù hợp. Không tự kết luận “đã dùng LayerNorm nên không cần dropout”.

## 11. PyTorch: minh họa đối chiếu chính xác trục chuẩn hóa

Đoạn mã dưới đây chỉ dùng tensor tổng hợp. Mục tiêu là kiểm tra shape và quan hệ giữa những cấu hình normalization, **không** đo độ chính xác trên dữ liệu thật.

~~~python
import torch
from torch import nn

torch.manual_seed(42)
x = torch.randn(2, 4, 8, 8)  # NCHW

gn1 = nn.GroupNorm(
    num_groups=1, num_channels=4, eps=1e-5, affine=False
)
ln_all = nn.LayerNorm(
    (4, 8, 8), eps=1e-5, elementwise_affine=False
)

out_gn1 = gn1(x)
out_ln_all = ln_all(x)
torch.testing.assert_close(out_gn1, out_ln_all, atol=1e-5, rtol=1e-5)

gn_c = nn.GroupNorm(
    num_groups=4, num_channels=4, eps=1e-5, affine=False
)
in2d = nn.InstanceNorm2d(
    num_features=4,
    eps=1e-5,
    affine=False,
    track_running_stats=False,
)

out_gn_c = gn_c(x)
out_in = in2d(x)
torch.testing.assert_close(out_gn_c, out_in, atol=1e-5, rtol=1e-5)

print("GN(G=1) ~= LN toàn CHW:", out_gn1.shape)
print("GN(G=C) ~= IN2d:", out_gn_c.shape)
~~~

Các kiểm tra assert_close dùng sai số số học. Phép kiểm tra có ý nghĩa khi:

1. Các layer sử dụng **cùng input**;
2. \(\varepsilon\) và quy ước thống kê tương thích;
3. Affine đã tắt hoặc được đặt đồng nhất;
4. IN không dùng running stats ở eval;
5. Shape được hiểu đúng.

Nếu bật affine mặc định cho LN toàn CHW và GN, số lượng tham số khác nhau, nên không thể chỉ so sánh các layer vừa khởi tạo mà mong luôn ra cùng output sau khi huấn luyện.

### 11.1. LayerNorm theo channel trong CNN

~~~python
x = torch.randn(2, 32, 8, 8)  # NCHW

norm = nn.LayerNorm(32)
y = norm(x.permute(0, 2, 3, 1)).permute(0, 3, 1, 2)

assert y.shape == x.shape
~~~

Không gọi thẳng nn.LayerNorm(32)(x) cho tensor NCHW nếu trục cuối là W=8: normalized_shape=32 kỳ vọng 32 phần tử ở trục cuối, không phải channel C. Ngay cả khi \(W=C=32\), lời gọi vẫn chuẩn hóa **trục W**, có thể chạy mà sai ý nghĩa — một lỗi đặc biệt khó phát hiện.

## 12. PyTorch: một CNN dùng GroupNorm và vòng huấn luyện

~~~python
import torch
from torch import nn

class SmallGNClassifier(nn.Module):
    def __init__(self, num_classes=5):
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv2d(3, 32, kernel_size=3, padding=1),
            nn.GroupNorm(num_groups=8, num_channels=32),
            nn.SiLU(),
            nn.Conv2d(32, 64, kernel_size=3, padding=1),
            nn.GroupNorm(num_groups=8, num_channels=64),
            nn.SiLU(),
            nn.AdaptiveAvgPool2d(1),
        )
        self.head = nn.Linear(64, num_classes)

    def forward(self, x):
        h = self.features(x)    # (N,64,1,1)
        h = h.flatten(1)        # (N,64)
        return self.head(h)     # logits (N,5)

model = SmallGNClassifier(num_classes=5)
criterion = nn.CrossEntropyLoss()
optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)

# Batch tổng hợp, không phải dữ liệu thực nghiệm:
images = torch.randn(4, 3, 64, 64)
labels = torch.randint(0, 5, (4,))

model.train()
optimizer.zero_grad(set_to_none=True)

logits = model(images)
loss = criterion(logits, labels)
loss.backward()
optimizer.step()

print("logits shape:", logits.shape)   # (4,5)
print("loss:", loss.detach().item())

model.eval()
with torch.inference_mode():
    scores = model(images[:1])
    predicted_class = scores.argmax(dim=-1)
    print("prediction:", predicted_class)
~~~

Ví dụ minh họa cách một CNN batch size 4 dùng GN mà không cần ước lượng mean/variance trên các ảnh khác trong batch. Loss vẫn là cross-entropy cho 5 lớp loại trừ nhau và không yêu cầu softmax trước criterion.

Điều phải kiểm tra khi áp dụng vào dữ liệu ảnh thực:

- Ảnh đã được resize/chuẩn hóa đầu vào nhất quán chưa?
- Các split có tách theo bệnh nhân, người dùng, đối tượng, lô hoặc thiết bị nếu cần không?
- Batch nhỏ có do giới hạn bộ nhớ hay do dữ liệu không đồng nhất?
- Các lớp có đủ channel chia hết cho số nhóm đã chọn?
- Model có dùng pretrained BN weights và cần chuyển đổi cẩn thận không?
- Có sự khác biệt metric theo camera, kích thước vật thể hoặc lớp hiếm không?

## 13. TensorFlow/Keras: LayerNormalization, GroupNormalization và IN tùy biến

Trong TensorFlow/Keras, ảnh thường được biểu diễn theo **NHWC**, với channel ở trục cuối. API LayerNormalization có thể khai báo trục cần chuẩn hóa qua axis; GroupNormalization có thể sử dụng trực tiếp trong những phiên bản tf.keras phù hợp.

### 13.1. LN theo feature cuối

~~~python
import tensorflow as tf

x = tf.random.normal((2, 16, 128))  # batch, token, dim

ln = tf.keras.layers.LayerNormalization(
    axis=-1, epsilon=1e-5
)
y = ln(x)

print(y.shape)  # (2,16,128)
~~~

Cách này chuẩn hóa từng token qua 128 feature, phù hợp ví dụ Transformer. Không trộn token khác trong nhóm chuẩn hóa.

### 13.2. GN cho CNN NHWC

~~~python
images = tf.random.normal((4, 32, 32, 64))  # NHWC

gn = tf.keras.layers.GroupNormalization(
    groups=8,
    axis=-1,
    epsilon=1e-5,
)
normalized = gn(images)
print(normalized.shape)  # (4,32,32,64)
~~~

Ví dụ này giả định phiên bản tf.keras có GroupNormalization. Nếu môi trường không có API đó, cần kiểm tra phiên bản/bản phân phối và dùng layer hoặc thư viện tương thích; không tự lẫn các đối tượng từ hệ Keras/backend khác nhau mà chưa xác minh.

### 13.3. Instance Normalization NHWC với layer tùy biến

Khi cần IN trong môi trường không có lớp tương ứng, có thể viết một Layer đơn giản cho input **NHWC 4 chiều**. Mẫu dưới đây tính mean/variance trên \((H,W)\) riêng cho từng mẫu và channel, rồi học affine theo channel:

~~~python
class InstanceNorm2DNHWC(tf.keras.layers.Layer):
    def __init__(self, epsilon=1e-5, **kwargs):
        super().__init__(**kwargs)
        self.epsilon = epsilon

    def build(self, input_shape):
        channels = input_shape[-1]
        if channels is None:
            raise ValueError("Channel dimension must be known.")
        self.gamma = self.add_weight(
            name="gamma",
            shape=(channels,),
            initializer="ones",
            trainable=True,
        )
        self.beta = self.add_weight(
            name="beta",
            shape=(channels,),
            initializer="zeros",
            trainable=True,
        )
        super().build(input_shape)

    def call(self, inputs):
        mean, variance = tf.nn.moments(
            inputs,
            axes=[1, 2],
            keepdims=True,
        )
        normalized = (inputs - mean) * tf.math.rsqrt(
            variance + self.epsilon
        )
        return normalized * self.gamma + self.beta

    def get_config(self):
        config = super().get_config()
        config.update({"epsilon": self.epsilon})
        return config


x = tf.random.normal((2, 16, 16, 32))  # NHWC
instance_norm = InstanceNorm2DNHWC()
y = instance_norm(x)
print(y.shape)  # (2,16,16,32)
~~~

Layer này minh họa **IN từ thống kê đầu vào**, không theo dõi running stats và có affine bật. Nó không phải bản sao đầy đủ của mọi lớp InstanceNorm ở mọi framework: khác biệt có thể đến từ mặc định affine, epsilon, dtype, cách tối ưu kernel và lưu/khôi phục đối tượng custom. Khi triển khai production, cần có unit test so sánh với một chuẩn đã chọn.

### 13.4. Cẩn trọng khi so sánh PyTorch và Keras

- PyTorch Conv2d mặc định dùng NCHW; TensorFlow Conv2D thường dùng NHWC.
- Một layer LN có thể mặc định \(\varepsilon\) khác giữa hai thư viện.
- InstanceNorm có thể mặc định affine hoặc running statistics khác.
- Dtype, phép tính variance và thứ tự ghép normalization/activation có thể tạo chênh lệch số.
- Mặc định khởi tạo affine \(\gamma=1,\beta=0\) thường giúp kiểm tra cơ bản nhưng không loại bỏ khác biệt trục.

Chỉ so sánh output số học khi đã khớp layout, thống kê, epsilon, affine, train/eval và dtype.

## 14. Pre-norm, post-norm và residual connection

Normalization không chỉ là chọn loại layer mà còn là **đặt layer ở đâu trong block**.

### 14.1. Hai kiểu sắp xếp

**Post-norm** (một cấu trúc khái quát):

\[
y=\operatorname{Norm}(x+F(x)).
\]

**Pre-norm**:

\[
y=x+F(\operatorname{Norm}(x)).
\]

Với \(F\) là sublayer như attention hoặc MLP. Hai công thức có dòng gradient khác nhau. Trong pre-norm, đường skip \(x\to y\) là phép cộng trực tiếp; trong post-norm, gradient của đầu ra còn đi qua normalization sau phép cộng. Điều này có thể ảnh hưởng khả năng tối ưu các mạng Transformer rất sâu.

Không thể kết luận pre-norm luôn tốt hơn post-norm cho mọi kiến trúc hoặc mục tiêu; độ sâu, cách khởi tạo, learning rate, residual scaling và normalization cụ thể đều quan trọng.

### 14.2. PyTorch: ví dụ một pre-norm attention block

~~~python
import torch
from torch import nn

class PreNormAttentionBlock(nn.Module):
    def __init__(self, dim=128, num_heads=4):
        super().__init__()
        self.norm1 = nn.LayerNorm(dim)
        self.attn = nn.MultiheadAttention(
            embed_dim=dim,
            num_heads=num_heads,
            batch_first=True,
        )
        self.norm2 = nn.LayerNorm(dim)
        self.mlp = nn.Sequential(
            nn.Linear(dim, dim * 4),
            nn.GELU(),
            nn.Linear(dim * 4, dim),
        )

    def forward(self, x, attn_mask=None):
        h = self.norm1(x)
        attended, _ = self.attn(
            h, h, h,
            attn_mask=attn_mask,
            need_weights=False,
        )
        x = x + attended
        x = x + self.mlp(self.norm2(x))
        return x

block = PreNormAttentionBlock(dim=128, num_heads=4)
tokens = torch.randn(2, 12, 128)
result = block(tokens)
print(result.shape)  # (2,12,128)
~~~

Mẫu trên minh họa cấu trúc normalization; nếu dùng cho sinh văn bản **tự hồi quy**, phải cung cấp causal attention mask và mask padding phù hợp. LayerNorm theo feature **không tự áp causal masking**.

## 15. Đặt normalization theo từng loại dữ liệu

### 15.1. Ảnh: CNN và bài toán giữ phong cách/độ sáng

- **CNN phân loại:** BN thường là baseline mạnh khi đủ batch phù hợp; GN có thể ổn định hơn về phụ thuộc batch khi batch mỗi GPU rất nhỏ.
- **Segmentation/detection:** đầu vào độ phân giải cao khiến batch nhỏ; GN là lựa chọn thường đáng đánh giá.
- **Style transfer:** IN thường được cân nhắc vì chuẩn hóa mean/variance không gian theo từng channel của mỗi ảnh; tuy nhiên có thể làm mất thông tin sắc độ hoặc độ sáng cần thiết cho một số mục tiêu.
- **Vision Transformer:** LN theo feature embedding từng patch/token là cấu hình phổ biến.

Nếu nhãn phụ thuộc độ sáng tuyệt đối, ví dụ nhận biết mức phát sáng hoặc thay đổi màu tinh tế, cần kiểm tra IN có loại bỏ thông tin đó hay không. Tập val/test nên chứa đủ các điều kiện ánh sáng để kết luận.

### 15.2. Âm thanh: waveform, spectrogram và sequence

Với spectrogram dạng \((N,C,T,F)\), GN hoặc IN trên \((T,F)\) có thể hữu ích trong CNN; nhưng IN theo từng mẫu/channel có thể loại bỏ thông tin về âm lượng hoặc mức năng lượng trung bình của bản ghi.

Trong mô hình nhận dạng lời nói hoặc Transformer audio có embedding \((B,T,D)\), LN theo D tại mỗi thời điểm thường tự nhiên. Cần tách khỏi **chuẩn hóa waveform đầu vào**, vốn là bước dữ liệu có thể ảnh hưởng đến độ lớn tín hiệu và yêu cầu nghiệp vụ.

### 15.3. Văn bản: token và tính nhân quả

LN trên chiều embedding D tại từng token thường dễ kết hợp với attention và hoạt động độc lập batch.

Không áp normalization trên **toàn trục thời gian T** một cách vô ý trong bài toán causal language modeling: nếu thống kê tại token \(t\) sử dụng embedding của token tương lai \(t+1,\ldots,T\), mô hình có thể nhận thông tin không được phép có ở thời điểm dự đoán.

Đây là loại rò rỉ **trong kiến trúc xử lý chuỗi**, khác với data leakage giữa train/test. Cần kiểm tra mọi phép tính gom theo thời gian, đặc biệt khi thay LN bằng GN/IN trên tensor đã transpose.

### 15.4. Chuỗi thời gian: thông tin mức tuyệt đối và dự báo nhiều bước

Với dữ liệu cảm biến, cùng một kênh có thể mang thông tin qua **mức trung bình, biên độ và xu hướng**. IN trên mỗi cửa sổ thời gian có thể làm mất thông tin về mean/scale mà bài toán dự báo cần.

Nếu normalization trên thời gian là lựa chọn có chủ đích, một số hệ thống có thể lưu thống kê từng cửa sổ để khôi phục thang đo của dự báo; nhưng cần bảo đảm chỉ dùng lịch sử **đã quan sát**, không tính mean/variance từ những bước tương lai hoặc nhãn dự báo.

### 15.5. Đồ thị: nút, cạnh và quy mô đồ thị

Embedding nút thường có shape \((N_{\mathrm{nodes}},D)\). LN trên trục D của mỗi nút hoạt động trực tiếp và không trộn thống kê giữa các nút khác nhau trong bước normalization đó.

Những phương pháp **graph normalization** chuyên biệt có thể chuẩn hóa theo đồ thị hoặc nhóm nút; chúng không tự động tương đương GN cho tensor CNN. Với dữ liệu đồ thị, phải xác định đang chuẩn hóa:

- Feature trong từng nút;
- Feature của các nút thuộc cùng đồ thị;
- Nhóm channel của một tensor đã được tổ chức lại;
- Hay các mẫu/đồ thị khác nhau trong mini-batch.

Mỗi lựa chọn ảnh hưởng đến thông tin cấu trúc được giữ lại. Trong transductive/inductive learning, cần đảm bảo phép thống kê không vô tình truy cập nhãn/đặc trưng ngoài phạm vi được phép.

## 16. Padding, mask và biến đổi chiều dài

Khi dữ liệu có chiều dài biến đổi, padding thường được thêm để tạo batch tensor chữ nhật. **LN theo feature tại từng token** không trộn thống kê giữa token thật và token padding; tuy nhiên layer vẫn xử lý vector padding, và kết quả có thể khác 0 nếu có affine \(\beta\). Attention mask và loss mask vẫn bắt buộc nếu nhiệm vụ cần bỏ qua padding.

Ngược lại, GN/IN được áp trên một tensor chuỗi dưới dạng \((N,C,L)\) thường tính mean/variance qua chiều dài L. Nếu L chứa nhiều padding, thống kê bị ảnh hưởng bởi các vị trí đệm.

Ví dụ: một chuỗi thật có hai giá trị \([2,4]\), nhưng được pad thành \([2,4,0,0]\):

- Mean trên phần hợp lệ: \((2+4)/2=3\).
- Mean tính cả padding: \((2+4+0+0)/4=1{,}5\).

Hai cách chuẩn hóa khác nhau rõ rệt.

**Biện pháp:** cân nhắc mask-aware normalization, bucketing theo chiều dài hoặc lựa chọn chuẩn hóa theo feature không trộn trục padding. Khi thiết kế mask-aware normalization tùy biến, mẫu số phải là số phần tử hợp lệ và tránh chia 0 nếu một nhóm hoàn toàn bị mask.

## 17. Thiết kế thí nghiệm so sánh LN, GN và IN

### 17.1. Câu hỏi thử nghiệm cần rõ

Ví dụ với một CNN phân loại ảnh trong điều kiện batch nhỏ:

> Với cùng backbone, dữ liệu và ngân sách tối ưu, GN có cải thiện khả năng khái quát và độ ổn định so với BN hoặc IN không? Kết quả thay đổi thế nào theo batch size?

Không chỉ so sánh **train loss**. Cần lựa chọn metric phản ánh bài toán: accuracy/macro-F1/PR-AUC trong phân loại, mIoU/Dice trong segmentation, mAP trong detection, WER cho ASR, MAE/RMSE trong dự báo.

### 17.2. Các yếu tố cần kiểm soát

- Cùng phiên bản dữ liệu, split, tiền xử lý và augmentation.
- Cùng backbone, width/depth, activation, loss, optimizer, learning-rate schedule, số bước.
- Cùng quy trình chọn checkpoint bằng validation và đánh giá test độc lập.
- Cùng seed hoặc nhiều seed, nhất là khi sai khác metric nhỏ.
- Ghi batch size **mỗi GPU**, global batch size và gradient accumulation (nếu dùng).
- Ghi **group count**, \(\varepsilon\), affine True/False, trục và vị trí đặt normalization.
- Ghi số tham số bổ sung do affine, số phép toán và layout chuyển đổi.
- Nếu thay BN pretrained, ghi chính xác cách chuyển đổi và có fine-tune/retrain hay không.

Với GN(G=1) và LN toàn CHW, để cô lập tác động của **thống kê**, nên tắt affine hoặc dùng cách tham số hóa affine tương đương. Nếu không, khác biệt số tham số cũng là một biến của thí nghiệm.

### 17.3. Ma trận thử nghiệm minh họa

| Run | Normalization | Cấu hình | Batch/GPU | Dữ liệu/kiến trúc | Metric chính |
|---|---|---|---:|---|---|
| A | BatchNorm2d | Mặc định được ghi nhận | 2 | Cùng CNN | Val macro-F1 |
| B | GroupNorm | G=8, affine=True | 2 | Cùng CNN | Val macro-F1 |
| C | GroupNorm | G=1, affine=True | 2 | Cùng CNN | Val macro-F1 |
| D | InstanceNorm2d | affine=True, không running stats | 2 | Cùng CNN | Val macro-F1 |
| E | LN theo channel | Trên C mỗi pixel | 2 | Cùng CNN, chuyển layout đúng | Val macro-F1 |

Bảng này là **kế hoạch**, không chứa kết quả đo. Khi chạy, nên ghi train/validation loss, metric theo epoch, gradient norm, peak GPU memory, throughput, inference latency và metric theo nhóm ảnh/camera nếu mục tiêu triển khai yêu cầu.

### 17.4. Batch size 1 khác gradient accumulation

Gradient accumulation từ nhiều micro-batch có thể làm **effective batch size cho gradient** lớn hơn, nhưng **không thay đổi tập phần tử mà BatchNorm dùng để tính mean/variance ở từng lần forward**. Ví dụ dùng micro-batch 1 và accumulate 8 bước không biến thống kê BN mỗi forward thành thống kê của batch 8.

GN/LN/IN không phụ thuộc vào các mẫu khác trong batch theo định nghĩa chuẩn hóa, nhưng gradient accumulation vẫn có ảnh hưởng khác đến tối ưu. Khi so sánh, phải ghi rõ batch-size của forward và batch-size hiệu dụng cho cập nhật.

## 18. Những lỗi thường gặp

1. **Nhầm channel với chiều cuối:** PyTorch NCHW khác TensorFlow NHWC; nn.LayerNorm(C) chuẩn hóa các chiều cuối có shape C, không tự tìm channel.
2. **Gọi LN mà không nêu normalized_shape/axis:** LN toàn CHW, LN theo channel và LN trên token có trục thống kê khác nhau.
3. **Giả định GN(1) và LN luôn bằng nhau:** cùng thống kê khi LN trên toàn CHW, nhưng affine có thể khác shape/số tham số.
4. **Giả định GN(C) và IN luôn bằng nhau:** cần khớp affine, epsilon và chế độ running stats.
5. **Chọn G không chia hết cho C:** GroupNorm cần số nhóm là ước của số channel.
6. **Không kiểm tra \(H\cdot W\) nhỏ:** IN trên một phần tử không gian có thể không hữu ích hoặc không được API hỗ trợ khi dùng input stats.
7. **Bỏ qua padding khi GN/IN chuẩn hóa theo chiều thời gian:** mean/variance có thể bị pha bởi token/frame đệm.
8. **Dùng thống kê của token tương lai trong mô hình causal:** tạo đường truyền thông tin không hợp lệ.
9. **Đồng nhất model.eval() với không tính gradient:** eval đổi chế độ một số layer; muốn không ghi đồ thị thì dùng no_grad/inference_mode khi thích hợp.
10. **Quên InstanceNorm có thể theo dõi running stats:** PyTorch mặc định không, nhưng track_running_stats=True thay đổi hành vi eval.
11. **Dùng IN cho tác vụ cần giá trị tuyệt đối:** loại bỏ mean/contrast có thể xóa thông tin dự báo hoặc phát hiện.
12. **Tự cho rằng normalization thay thế weight decay/dropout:** không có bảo đảm về regularization.
13. **So sánh với BN pretrained mà không kiểm tra conversion:** đổi layer có thể làm sai hành vi vì affine, running stats và biểu diễn khác.
14. **Không kiểm tra dtype và epsilon:** variance rất nhỏ hoặc mixed precision có thể gây bất ổn số; thử nghiệm nên đo NaN/Inf và precision.
15. **Báo loss thấp hơn mà không báo metric và split:** optimization dễ hơn không tự chứng minh khái quát hóa tốt hơn.
16. **Nhầm group/channel của GNN với GroupNorm CNN:** tên gần nhau không bảo đảm cùng phép tính thống kê.

## 19. Bài tập thực hành

### Bài 1. Tính thống kê IN

Một ảnh có một channel gồm bốn pixel \([2,4,6,8]\). Chọn affine \(\gamma=1,\beta=0\) và bỏ qua \(\varepsilon\) trong phép tính xấp xỉ.

1. Tính mean, variance theo quy ước chia \(m\).
2. Tính vector normalized.
3. Nếu channel này chỉ có \([5,5,5,5]\), điều gì xảy ra khi có \(\varepsilon>0\)?

### Bài 2. GN với nhiều nhóm

Tensor có \(N=2\), \(C=24\), \(H=W=8\).

1. Có thể dùng \(G=5\) không?
2. Với \(G=6\), mỗi nhóm có bao nhiêu channel và bao nhiêu phần tử dùng chung thống kê?
3. Có bao nhiêu cặp mean/variance khác nhau trên toàn batch?

### Bài 3. LN trong Transformer

Một tensor có shape \((B,T,D)=(8,128,256)\). Dùng nn.LayerNorm(256).

1. Mean/variance được tính trên trục nào?
2. Có bao nhiêu mean cho toàn tensor nếu mỗi token có thống kê riêng?
3. Thêm token padding vào một vị trí khác có trực tiếp thay đổi thống kê LN của token thật không?
4. Vì sao attention mask vẫn cần?

### Bài 4. Chọn normalization cho CNN

Một mô hình segmentation ảnh độ phân giải cao chỉ xử lý được 1 ảnh trên mỗi GPU, có stage feature gồm 64 channel. Bạn muốn thử GroupNorm với 8 nhóm.

1. Mỗi nhóm có bao nhiêu channel?
2. Vì sao có thể cân nhắc GN thay BN?
3. Cần đo và báo gì để kết luận GN có hiệu quả?

### Bài 5. So sánh LN và GN trên NCHW

Cho x shape (2,16,32,32). Ba lựa chọn:

- A: nn.LayerNorm((16,32,32))
- B: nn.LayerNorm(16) gọi trực tiếp trên x
- C: nn.GroupNorm(1,16)

1. Chọn nào chuẩn hóa toàn CHW từng mẫu?
2. Vì sao B sai shape?
3. A và C có cùng thống kê không? Affine mặc định có giống nhau không?

### Bài 6. Nhận diện nguy cơ leakage trong chuỗi

Một mô hình dự đoán token tiếp theo có input \((B,T,D)\). Người lập trình transpose sang \((B,D,T)\) rồi dùng InstanceNorm1d(D) trên toàn T, sau đó chạy causal attention.

Tại sao mô hình vẫn có thể nhìn thấy thông tin từ token tương lai? Đề xuất một phương án normalization thích hợp hơn.

### Bài 7. Tính tay từ tình huống phần 8

Với các channel \(X_1=[1,1,1,1]\), \(X_2=[2,3,4,5]\), \(X_3=[6,7,8,9]\), \(X_4=[10,10,10,10]\):

1. Mean của toàn 16 phần tử là bao nhiêu?
2. Variance toàn 16 phần tử là bao nhiêu?
3. Vì sao giá trị \(x=2\) có kết quả chuẩn hóa khác dưới IN, GN(G=2) và LN toàn CHW?

<details>
<summary>Đáp án tự đối chiếu</summary>

**Bài 1.** Mean \(=(2+4+6+8)/4=5\). Variance \(=[(-3)^2+(-1)^2+1^2+3^2]/4=20/4=5\). Vector chuẩn hóa \(=[-3,-1,1,3]/\sqrt5\approx[-1{,}34164,-0{,}44721,0{,}44721,1{,}34164]\). Với bốn giá trị 5, mean=5, variance=0; \((x-\mu)/\sqrt{\varepsilon}=0\) nên đầu ra trước affine bằng 0.

**Bài 2.** Không dùng G=5 vì \(24\bmod5\ne0\). Với G=6, mỗi nhóm có \(24/6=4\) channel và \(4\cdot8\cdot8=256\) phần tử. Mỗi mẫu có 6 cặp thống kê, nên toàn batch có \(2\cdot6=12\) cặp mean/variance.

**Bài 3.** LN chuẩn hóa trên trục D=256 ở từng token. Có \(8\cdot128=1.024\) mean. Padding ở token khác không trực tiếp thay đổi thống kê LN của token thật vì LN không lấy mean qua T; nhưng attention vẫn có thể đọc token padding nếu không mask, và loss cũng phải loại token không hợp lệ.

**Bài 4.** Mỗi nhóm chứa \(64/8=8\) channel. BN với batch mỗi GPU rất nhỏ có thể chịu ảnh hưởng của thống kê batch, trong khi GN tính theo từng mẫu; cần so sánh cùng split, architecture, optimizer, ngân sách, nhiều seed, validation mIoU/Dice, metric theo nhóm, throughput và memory, chứ không kết luận chỉ dựa trên train loss.

**Bài 5.** A và C đều dùng thống kê toàn CHW trên từng mẫu. B kỳ vọng chiều cuối có kích thước 16 nhưng W=32 nên cấu hình không phù hợp; nếu W vô tình bằng 16 thì vẫn normalize sai trục channel. A có affine theo \((16,32,32)\), C có affine theo channel \((16,)\) khi mặc định được bật; do đó không phải cùng layer hoàn chỉnh.

**Bài 6.** InstanceNorm1d(D) tính mean/variance trên chiều T của mỗi channel; nếu T có token tương lai, output tại token hiện tại phụ thuộc thống kê của cả chuỗi. Causal attention không thể loại bỏ thông tin đã trộn trước đó. Dùng LayerNorm(D) theo feature của từng token (và causal/padding mask ở nơi cần) là phương án thông dụng.

**Bài 7.** Mean toàn 16 phần tử là \(5{,}5\), variance là \(12{,}75\). Với \(x=2\): IN dùng mean 3,5, var 1,25; GN(G=2) dùng mean 2,25, var 2,1875; LN toàn CHW dùng mean 5,5, var 12,75. Vì vậy các giá trị normalized lần lượt xấp xỉ \(-1{,}34164\), \(-0{,}16903\), \(-0{,}98020\), khi bỏ qua \(\varepsilon\) ở các nhóm có variance dương.

</details>

## 20. Checklist và bảng tra nhanh

| Câu hỏi thiết kế | Layer/kiểm tra nên cân nhắc | Điều cần ghi trong thí nghiệm |
|---|---|---|
| Cần chuẩn hóa mỗi token trên các feature? | LayerNorm(D) | Feature dimension, epsilon |
| CNN có batch mỗi GPU rất nhỏ? | GroupNorm(G,C) | Số nhóm, kênh/nhóm, affine |
| Muốn giảm phụ thuộc phong cách thống kê ảnh? | InstanceNorm2d | Có mất độ sáng/contrast quan trọng không? |
| Muốn LN toàn activation của một mẫu? | LN((C,H,W)) hoặc GN(G=1) về thống kê | Khác biệt affine theo phần tử/channel |
| Muốn chuẩn hóa từng channel trên vị trí không gian? | IN2d hoặc GN(G=C) về thống kê | Epsilon, affine, running stats |
| Input theo NCHW hay NHWC? | Kiểm tra trục channel | Permute/axis đúng, chi phí layout |
| Dữ liệu có padding? | LN per-token hoặc mask-aware normalization | Mask, mẫu số, độ dài thật |
| Mô hình causal? | Tránh thống kê chứa token tương lai | Quy tắc thời gian/mask |
| Đánh giá model có Dropout/BN? | model.eval() và no_grad khi phù hợp | So sánh train/eval, running stats |
| So sánh hiệu năng của các chuẩn hóa? | Baseline và nhiều seed | Val/test metric, latency, memory, gradient |

Quy trình thực hành khuyến nghị:

1. **Viết ra shape thật** của tensor và đánh dấu batch, channel, không gian/thời gian, feature.
2. **Chỉ rõ tập thống kê \(S\)** cho từng normalization trước khi chọn API.
3. **Xác nhận affine và running stats**: số tham số, \(\varepsilon\), chế độ train/eval.
4. **Thử một tensor nhỏ** để kiểm tra mean/variance theo trục mong muốn.
5. **Kiểm tra padding, causal constraint và nguồn thông tin được phép** đối với dữ liệu chuỗi/đồ thị.
6. **Chạy một forward/backward** để xác minh loss hữu hạn và gradient hợp lý.
7. **So sánh có kiểm soát** với baseline theo loss, metric validation/test, tốc độ và bộ nhớ trên cùng dữ liệu.

Layer Normalization, Group Normalization và Instance Normalization đều dựa trên việc trừ mean và chia độ lệch chuẩn, nhưng **nhóm phần tử dùng để tính thống kê quyết định thông tin nào được giữ hoặc loại bỏ và gradient được liên kết ra sao**. Chọn đúng phương pháp đòi hỏi hiểu dữ liệu và kiến trúc; đánh giá đúng phương pháp đòi hỏi thí nghiệm có kiểm soát. Đó là nền tảng để so sánh thiết kế mạng và chiến lược tối ưu trong **AI_DEEP_LEARNING**.

