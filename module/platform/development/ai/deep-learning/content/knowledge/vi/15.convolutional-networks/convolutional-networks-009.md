# Global average pooling và thiết kế classification head

Trong một mạng tích chập (CNN) phân loại ảnh, backbone thường tạo ra một tensor đặc trưng có dạng `[B, C, H, W]`: mỗi channel biểu diễn một kiểu đặc trưng, còn hai chiều \(H,W\) giữ thông tin không gian. Trước khi đưa tensor này vào bộ phân loại cuối, ta cần chuyển nó thành biểu diễn phù hợp với số lớp đầu ra. Một cách phổ biến là **Global Average Pooling (GAP)**: lấy trung bình từng channel trên toàn bộ vị trí không gian, biến `[B,C,H,W]` thành `[B,C]`, rồi dùng một lớp tuyến tính làm **classification head**.

GAP thường giúp giảm mạnh số tham số của head, giảm phụ thuộc vào kích thước feature map và tạo một kết nối khá trực tiếp giữa channel đặc trưng với điểm số lớp. Tuy nhiên, GAP cũng tổng hợp thông tin vị trí: nó không giữ nguyên vị trí chính xác của đặc trưng. Vì thế, lựa chọn GAP, flatten, pooling khác hay attention pooling cần dựa vào loại bài toán, kích thước đối tượng, yêu cầu định vị và kết quả thực nghiệm.

Bài học thuộc chương **Mạng tích chập** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Nội dung bài này tập trung vào biểu diễn không gian do CNN tạo ra và cách xây classification head cho phân loại một lớp, nhị phân và đa nhãn.

Sau bài học, người học có thể:

1. Giải thích phép biến đổi tensor của GAP và phân biệt GAP với flatten, global max pooling và các dạng pooling học được.
2. Tính số tham số của classification head và ước lượng mức giảm khi thay flatten bằng GAP.
3. Hiểu mối liên hệ giữa GAP, lớp Linear và class activation map (CAM) trong một kiến trúc phù hợp.
4. Thiết kế head cho multi-class, binary và multi-label classification với logits/loss đúng.
5. Cài đặt `AdaptiveAvgPool2d`, kiểm tra shape, xử lý kích thước ảnh và fine-tune backbone bằng PyTorch.
6. So sánh các head bằng ablation có kiểm soát, validation và test độc lập.

## 1. Từ feature map đến điểm số lớp

Giả sử ảnh đầu vào đi qua nhiều lớp convolution, activation, normalization và downsampling. Backbone tạo ra feature map:

\[
F\in\mathbb R^{B\times C\times H\times W},
\]

trong đó:

- \(B\): batch size.
- \(C\): số channel đặc trưng.
- \(H,W\): chiều cao và chiều rộng của feature map cuối.

Mỗi channel \(c\) là một bản đồ kích hoạt \(F_{b,c,i,j}\) trên không gian. Classification head cần chuyển các bản đồ này thành một vector cho mỗi ảnh, rồi ánh xạ vector đó thành \(K\) điểm số (logits), với \(K\) là số lớp.

~~~mermaid
flowchart LR
    A["Ảnh đầu vào\n[B, 3, H0, W0]"] --> B["CNN backbone"]
    B --> C["Feature map\n[B, C, H, W]"]
    C --> D["Global Average Pooling"]
    D --> E["Vector đặc trưng\n[B, C]"]
    E --> F["Classification head\nLinear(C, K)"]
    F --> G["Logits\n[B, K]"]
~~~

Một cách thiết kế đơn giản là:

1. Backbone trích xuất feature map.
2. GAP tổng hợp từng channel.
3. Flatten các chiều còn lại thành vector `[B,C]` (sau GAP 2D, thao tác này chỉ loại bỏ hai chiều có kích thước 1).
4. Lớp Linear ánh xạ từ \(C\) đặc trưng sang \(K\) logits.

Điểm quan trọng là **GAP không phân loại**. Nó chỉ là phép tổng hợp đặc trưng; classification head mới tạo điểm số cho các lớp.

## 2. Công thức Global Average Pooling

Với một mẫu \(b\), channel \(c\), GAP lấy trung bình trên toàn bộ \(H\times W\) vị trí:

\[
z_{b,c}=\frac{1}{HW}
\sum_{i=1}^{H}\sum_{j=1}^{W}F_{b,c,i,j}.
\]

Đầu ra:

\[
Z\in\mathbb R^{B\times C}.
\]

Mỗi giá trị \(z_{b,c}\) tóm tắt mức kích hoạt trung bình của channel \(c\) trên vùng không gian của ảnh \(b\). Sau đó head tuyến tính:

\[
\ell_{b,k}=\sum_{c=1}^{C}w_{k,c}z_{b,c}+b_k,
\qquad k=1,\ldots,K.
\]

Trong đó \(\ell_{b,k}\) là logit lớp \(k\), \(w_{k,c}\) là trọng số kết nối channel \(c\) với lớp \(k\), và \(b_k\) là bias.

### Ví dụ tính bằng tay

Một feature map của một ảnh có \(C=2\), \(H=W=2\):

\[
F_1=\begin{bmatrix}1&3\\5&7\end{bmatrix},
\qquad
F_2=\begin{bmatrix}2&4\\6&8\end{bmatrix}.
\]

GAP cho:

\[
z_1=\frac{1+3+5+7}{4}=4,
\qquad
z_2=\frac{2+4+6+8}{4}=5.
\]

Vector đặc trưng sau pooling là \([4,5]\). Nếu head có hai lớp:

\[
W=\begin{bmatrix}1&-1\\0.5&2\end{bmatrix},
\qquad b=\begin{bmatrix}0.2&-0.5\end{bmatrix},
\]

thì logits:

\[
\ell_1=1(4)-1(5)+0.2=-0.8,
\]

\[
\ell_2=0.5(4)+2(5)-0.5=11.5.
\]

Logit lớp thứ hai lớn hơn trong ví dụ này. Để biến logits thành xác suất trong bài toán multi-class, có thể áp softmax khi suy luận; khi huấn luyện với `CrossEntropyLoss`, thường truyền trực tiếp logits.

## 3. GAP trong PyTorch

Với feature map `[B,C,H,W]`, có thể dùng `nn.AdaptiveAvgPool2d((1,1))`:

~~~python
import torch
from torch import nn

features = torch.randn(8, 512, 7, 7)  # [B, C, H, W]
pool = nn.AdaptiveAvgPool2d((1, 1))

pooled = pool(features)               # [8, 512, 1, 1]
vector = torch.flatten(pooled, 1)     # [8, 512]

print(features.shape)
print(pooled.shape)
print(vector.shape)
~~~

`AdaptiveAvgPool2d((1,1))` tạo đầu ra có spatial size 1×1 bất kể \(H,W\) đầu vào (miễn tensor có kích thước hợp lệ). Đây là lý do nó thuận tiện khi ảnh đầu vào hoặc feature map có kích thước không cố định trong các giới hạn mà backbone hỗ trợ.

Có thể dùng phép toán tương đương:

~~~python
vector = features.mean(dim=(2, 3))  # [B, C]
~~~

`mean(dim=(2,3))` và `AdaptiveAvgPool2d((1,1))` thực hiện cùng ý tưởng GAP cho tensor NCHW. Module pooling thường được ưa dùng trong kiến trúc vì thể hiện rõ ý định và dễ kết hợp trong `nn.Sequential`.

## 4. GAP so với Flatten + Linear

Phương án thay thế trực tiếp là flatten toàn bộ feature map:

\[
F\in\mathbb R^{B\times C\times H\times W}
\longrightarrow
x_{\mathrm{flat}}\in\mathbb R^{B\times CHW}.
\]

Sau đó dùng Linear:

\[
\ell=W x_{\mathrm{flat}}+b.
\]

### Số tham số của classification head

Với \(K\) lớp:

- **Flatten + Linear:** \(CHW\times K+K\) tham số.
- **GAP + Linear:** \(C\times K+K\) tham số.

Ví dụ \(C=512\), \(H=W=7\), \(K=1000\):

\[
P_{\mathrm{flatten}}=512\times7\times7\times1000+1000
=25.089.000,
\]

\[
P_{\mathrm{GAP}}=512\times1000+1000=513.000.
\]

Trong ví dụ này, head dùng GAP có số tham số ít hơn khoảng **48,9 lần**. Tỷ lệ thực tế phụ thuộc kích thước feature map và số lớp.

| Tiêu chí | Flatten + Linear | GAP + Linear |
|---|---|---|
| Kích thước vector | \(CHW\) | \(C\) |
| Số tham số head | Lớn hơn theo \(HW\) | Nhỏ hơn, không phụ thuộc \(H,W\) |
| Thông tin vị trí | Giữ từng vị trí feature map | Tổng hợp vị trí trong mỗi channel |
| Kích thước đầu vào | Head gắn với \(H,W\) cố định | Head nhận cùng \(C\) khi \(H,W\) thay đổi |
| Khả năng học quan hệ không gian ở head | Có thể học trọng số riêng cho từng vị trí | Không giữ vị trí riêng trong vector sau pooling |
| Rủi ro | Nhiều tham số, dễ overfit hơn khi dữ liệu ít | Có thể mất tín hiệu vị trí hoặc đặc trưng nhỏ |

GAP thường là lựa chọn tốt cho classifier ảnh khi backbone đã tạo feature map ngữ nghĩa mạnh. Flatten có thể phù hợp nếu vị trí tuyệt đối mang ý nghĩa quan trọng và kích thước ảnh được cố định, nhưng chi phí tham số và nguy cơ overfit cần được cân nhắc.

**GAP không làm toàn bộ mô hình bất biến với mọi thay đổi vị trí.** Nó tổng hợp vị trí ở feature map cuối; receptive field, padding, stride, pooling trước đó và cấu trúc backbone vẫn ảnh hưởng đầu ra.

## 5. Global Max Pooling và các cách tổng hợp khác

GAP không phải lựa chọn pooling duy nhất. Các phương án khác có cách nhấn mạnh thông tin khác nhau.

### 5.1. Global Max Pooling (GMP)

Global Max Pooling lấy giá trị lớn nhất của mỗi channel:

\[
z_{b,c}=\max_{i,j}F_{b,c,i,j}.
\]

GMP giữ lại **kích hoạt mạnh nhất** trong channel. Nó có thể hữu ích khi chỉ cần một vùng nhỏ chứa tín hiệu quyết định, chẳng hạn một chi tiết bất thường nhỏ. Tuy nhiên, nó bỏ qua mức độ xuất hiện rộng và nhạy với một activation cực đại do nhiễu.

So sánh trực giác:

- GAP phản ánh mức kích hoạt **trung bình** trên toàn feature map.
- GMP phản ánh kích hoạt **mạnh nhất** ở bất kỳ vị trí nào.

Không có quy tắc rằng max luôn phát hiện vật thể nhỏ tốt hơn average: điều đó còn phụ thuộc feature map, receptive field, cách huấn luyện và dữ liệu.

### 5.2. Generalized Mean Pooling (GeM)

GeM là một dạng tổng quát hóa giữa average và max trên các giá trị không âm:

\[
z_c=\left(
\frac{1}{HW}\sum_{i,j}F_{c,i,j}^{\,p}
\right)^{1/p},
\qquad p>0.
\]

Với \(p=1\), GeM trở thành average pooling; khi \(p\) tăng lớn, phép tổng hợp ngày càng nhấn mạnh giá trị lớn và tiến gần max pooling trong giới hạn phù hợp. Trong một số ứng dụng retrieval, \(p\) có thể được học.

Nếu feature có thể âm, cần xác định cách xử lý (ví dụ activation không âm hoặc biến đổi phù hợp) trước khi lũy thừa với \(p\) không nguyên. Không áp dụng công thức trên cho mọi tensor bất kỳ mà bỏ qua miền giá trị.

### 5.3. Attention pooling

Attention pooling học trọng số không gian \(a_{i,j}\), thường không âm và tổng bằng 1:

\[
z_c=\sum_{i,j}a_{i,j}F_{c,i,j},
\qquad
\sum_{i,j}a_{i,j}=1.
\]

Thay vì gán trọng số đều như GAP, mô hình học cách tập trung vào vùng hữu ích. Đổi lại, attention pooling có thêm phép tính và tham số, có thể tăng nguy cơ overfit hoặc chi phí triển khai. Attention weight cũng **không tự động là lời giải thích nhân quả** cho dự đoán.

### 5.4. Bảng so sánh

| Phép tổng hợp | Quy tắc | Ưu điểm | Giới hạn |
|---|---|---|---|
| **GAP** | Trung bình mọi vị trí | Đơn giản, ít tham số, ổn định theo kích thước feature map | Có thể làm loãng tín hiệu cục bộ nhỏ |
| **GMP** | Lấy max | Nhấn mạnh kích hoạt nổi bật | Nhạy với cực đại/nhiễu, bỏ qua vùng còn lại |
| **GeM** | Trung bình lũy thừa | Điều chỉnh được mức nhấn mạnh activation lớn | Cần chọn/học \(p\), chú ý miền giá trị |
| **Attention pooling** | Tổng có trọng số học được | Có thể tập trung vùng quan trọng | Phức tạp hơn, cần kiểm tra overfit và chi phí |
| **Flatten** | Giữ mọi vị trí | Bảo toàn thông tin vị trí cho head | Vector lớn, nhiều tham số, phụ thuộc kích thước |

Một lựa chọn thực tế là bắt đầu với GAP làm baseline, rồi so GMP, GeM hoặc attention pooling nếu có giả thuyết rằng thông tin cục bộ/vùng chọn lọc quan trọng đối với nhiệm vụ.

## 6. Tại sao GAP có thể giúp giảm overfitting?

Flatten đưa \(CHW\) giá trị vào head. Head có thể học trọng số riêng cho từng channel **tại từng vị trí**. GAP nén mỗi channel thành một số, do đó head chỉ học \(C\) giá trị đầu vào. Số tham số giảm có thể hạn chế việc head ghi nhớ vị trí cụ thể trong tập train.

Tuy nhiên:

- Giảm tham số **không đồng nghĩa chắc chắn giảm overfitting**.
- GAP có thể làm mất thông tin cần thiết nếu vị trí mang ý nghĩa (ví dụ phân biệt bên trái/phải hoặc vùng giải phẫu).
- Backbone vẫn có thể overfit, kể cả khi head nhỏ.
- Data augmentation, weight decay, dropout, dữ liệu và cách chia tập vẫn có vai trò riêng.

GAP nên được xem là một **inductive bias**: nó giả định rằng tổng mức hiện diện của channel trên toàn vùng không gian có ích cho phân loại. Nếu bài toán cần xác định “vật thể nằm ở đâu” hoặc “có bao nhiêu vật thể”, giả định này có thể chưa đủ.

## 7. GAP và Class Activation Map (CAM)

Một lợi ích đáng chú ý của kiến trúc **GAP + Linear** là có thể biểu diễn trực tiếp điểm số lớp dưới dạng trung bình của một bản đồ kích hoạt theo lớp.

Ta có:

\[
z_c=\frac{1}{HW}\sum_{i,j}F_{c,i,j},
\qquad
\ell_k=b_k+\sum_cw_{k,c}z_c.
\]

Thay \(z_c\) vào:

\[
\ell_k=b_k+\frac{1}{HW}\sum_{i,j}
\left(\sum_cw_{k,c}F_{c,i,j}\right).
\]

Định nghĩa **Class Activation Map** cho lớp \(k\):

\[
\operatorname{CAM}_k(i,j)=\sum_cw_{k,c}F_{c,i,j}.
\]

Khi đó:

\[
\ell_k=b_k+\frac{1}{HW}\sum_{i,j}
\operatorname{CAM}_k(i,j).
\]

Như vậy, trong kiến trúc GAP + Linear, CAM thể hiện đóng góp không gian của các channel vào logit lớp. Có thể nội suy CAM lên kích thước ảnh gốc để quan sát vùng feature map đóng góp nhiều vào dự đoán.

**Giới hạn cần nhớ:**

- CAM có độ phân giải của feature map cuối, thường thấp hơn ảnh gốc.
- CAM chỉ phản ánh đóng góp theo công thức của kiến trúc; không chứng minh mô hình đã “hiểu” đối tượng hay dùng đúng nguyên nhân.
- Nếu có nhiều lớp phi tuyến/MLP sau GAP, quan hệ tuyến tính trực tiếp ở trên không còn áp dụng nguyên dạng.
- Các phương pháp như Grad-CAM có thể áp dụng cho nhiều kiến trúc khác, kể cả không dùng GAP + Linear, nhưng công thức và cách diễn giải khác.

GAP + Linear vì vậy hữu ích khi muốn một classifier đơn giản và có thể tạo CAM trực tiếp, nhưng không thay thế các phương pháp giải thích và kiểm tra mô hình phù hợp với bài toán.

## 8. Thiết kế classification head cơ bản

Một head đơn giản thường có dạng:

~~~text
Feature map [B, C, H, W]
       |
Global Average Pooling
       |
Vector [B, C]
       |
Dropout (tùy chọn)
       |
Linear(C, K)
       |
Logits [B, K]
~~~

Trong PyTorch:

~~~python
import torch
from torch import nn

class GAPClassifierHead(nn.Module):
    def __init__(self, in_channels: int, num_classes: int,
                 dropout: float = 0.0):
        super().__init__()
        self.pool = nn.AdaptiveAvgPool2d(1)
        self.dropout = nn.Dropout(p=dropout)
        self.fc = nn.Linear(in_channels, num_classes)

    def forward(self, features):
        # features: [B, C, H, W]
        x = self.pool(features)       # [B, C, 1, 1]
        x = torch.flatten(x, 1)       # [B, C]
        x = self.dropout(x)
        logits = self.fc(x)           # [B, K]
        return logits
~~~

Lớp `Dropout` là tùy chọn. Khi dùng `model.train()`, Dropout ngẫu nhiên bỏ một phần phần tử; khi `model.eval()`, Dropout được tắt. Không bật dropout chỉ vì thấy head nào cũng có; cần kiểm tra dữ liệu, quy mô head và validation.

### Vì sao head thường trả logits?

Logits là điểm số chưa chuẩn hóa. Với multi-class, `CrossEntropyLoss` trong PyTorch đã kết hợp log-softmax và negative log-likelihood theo cách ổn định số. Do đó, **không thêm Softmax trước `CrossEntropyLoss`** trong vòng huấn luyện thông thường.

Khi suy luận, có thể dùng `softmax(logits, dim=1)` để nhận phân bố xác suất giữa các lớp. Xác suất này vẫn cần kiểm tra calibration nếu được dùng như xác suất đáng tin trong quyết định.

## 9. Classification head cho từng loại bài toán

### 9.1. Multi-class: mỗi ảnh thuộc đúng một lớp

Với \(K\) lớp loại trừ nhau:

- Output: logits `[B,K]`.
- Target: chỉ số lớp nguyên `[B]`, từ 0 tới \(K-1\).
- Loss thường dùng: `nn.CrossEntropyLoss()`.

~~~python
num_classes = 5
head = GAPClassifierHead(in_channels=512, num_classes=num_classes)

features = torch.randn(16, 512, 7, 7)
logits = head(features)                    # [16, 5]
labels = torch.randint(0, num_classes, (16,))  # [16]

criterion = nn.CrossEntropyLoss()
loss = criterion(logits, labels)
~~~

Mỗi ảnh có đúng một lớp mục tiêu. Nếu dùng label smoothing, class weighting hoặc ignore index, phải xác định cấu hình tương ứng và báo rõ khi đánh giá.

### 9.2. Binary classification: một nhãn 0/1

Với một logit cho mỗi ảnh:

- Output: `[B,1]` hoặc `[B]` (chọn một quy ước shape nhất quán).
- Target: float 0/1 cùng shape với logits khi dùng BCE.
- Loss: `nn.BCEWithLogitsLoss()`.

~~~python
binary_head = GAPClassifierHead(in_channels=512, num_classes=1)
features = torch.randn(16, 512, 7, 7)
logits = binary_head(features)              # [16, 1]
targets = torch.randint(0, 2, (16, 1)).float()

criterion = nn.BCEWithLogitsLoss()
loss = criterion(logits, targets)

probabilities = torch.sigmoid(logits)       # Dùng khi cần xác suất
predictions = (probabilities >= 0.5).long()
~~~

Không dùng `CrossEntropyLoss` với một logit duy nhất và nhãn 0/1 theo cách trên. Nếu dùng hai logits cho hai lớp, có thể dùng `CrossEntropyLoss` với target số nguyên `[B]`; hai cách biểu diễn cần nhất quán với loss.

### 9.3. Multi-label: một ảnh có thể chứa nhiều nhãn

Với \(K\) nhãn độc lập (có thể cùng đúng):

- Output: `[B,K]`.
- Target: multi-hot float `[B,K]`.
- Loss: `nn.BCEWithLogitsLoss()`.
- Xác suất từng nhãn: sigmoid độc lập.

~~~python
multi_label_head = GAPClassifierHead(in_channels=512, num_classes=4)
features = torch.randn(8, 512, 7, 7)
logits = multi_label_head(features)  # [8, 4]
targets = torch.tensor([
    [1., 0., 1., 0.],
    [0., 1., 0., 0.],
    [1., 1., 0., 1.],
    [0., 0., 0., 1.],
    [0., 1., 1., 0.],
    [1., 0., 0., 0.],
    [0., 0., 1., 1.],
    [1., 1., 0., 0.],
])

criterion = nn.BCEWithLogitsLoss()
loss = criterion(logits, targets)
probabilities = torch.sigmoid(logits)
~~~

Không dùng softmax nếu các nhãn có thể đồng thời đúng, vì softmax buộc tổng xác suất các lớp bằng 1 và tạo cạnh tranh loại trừ nhau. Threshold có thể riêng cho từng nhãn, được chọn trên validation.

### 9.4. Bảng chọn output và loss

| Bài toán | Số output | Target | Loss thường dùng | Chuyển đổi lúc suy luận |
|---|---:|---|---|---|
| Multi-class single-label | \(K\) logits | Long `[B]` | CrossEntropyLoss | Softmax/argmax |
| Binary với một logit | 1 logit | Float `[B,1]` | BCEWithLogitsLoss | Sigmoid + threshold |
| Binary với hai logits | 2 logits | Long `[B]` | CrossEntropyLoss | Softmax/argmax |
| Multi-label | \(K\) logits | Float `[B,K]` | BCEWithLogitsLoss | Sigmoid từng nhãn + threshold |

Đây là các cấu hình phổ biến. Bài toán ordinal, hierarchical hoặc segmentation có thể cần head và loss khác; phải thiết kế theo cấu trúc nhãn thay vì ép vào một trong các dạng trên.

## 10. Thiết kế head có hidden layer, dropout hoặc bottleneck

Head tuyến tính sau GAP là baseline gọn. Trong một số bài toán, có thể dùng MLP nhỏ để học tổ hợp phi tuyến của các channel:

~~~python
import torch
from torch import nn

class MLPGAPHead(nn.Module):
    def __init__(self, in_channels, num_classes, hidden_dim=256,
                 dropout=0.2):
        super().__init__()
        self.pool = nn.AdaptiveAvgPool2d(1)
        self.classifier = nn.Sequential(
            nn.Flatten(1),
            nn.Linear(in_channels, hidden_dim),
            nn.ReLU(inplace=True),
            nn.Dropout(dropout),
            nn.Linear(hidden_dim, num_classes),
        )

    def forward(self, features):
        return self.classifier(self.pool(features))
~~~

Các lựa chọn thường gặp:

- **Hidden layer:** học tổ hợp phi tuyến của các channel sau pooling.
- **Dropout:** có thể giảm phụ thuộc vào một số chiều đặc trưng khi train; phải kiểm tra `train()`/`eval()`.
- **Normalization:** có thể đặt trong head nếu có lý do về tối ưu/ổn định; không tự động cần thiết sau GAP.
- **Bottleneck:** giảm chiều từ \(C\) xuống \(d<C\) trước classifier để tạo biểu diễn gọn hoặc giảm chi phí.

Ví dụ head bottleneck:

~~~python
import torch
from torch import nn

class BottleneckGAPHead(nn.Module):
    def __init__(self, in_channels, bottleneck_dim, num_classes):
        super().__init__()
        self.pool = nn.AdaptiveAvgPool2d(1)
        self.projection = nn.Linear(in_channels, bottleneck_dim)
        self.activation = nn.ReLU(inplace=True)
        self.classifier = nn.Linear(bottleneck_dim, num_classes)

    def forward(self, features):
        x = torch.flatten(self.pool(features), 1)
        x = self.activation(self.projection(x))
        return self.classifier(x)
~~~

Head có nhiều tầng có thể phù hợp khi dữ liệu đủ lớn hoặc quan hệ giữa channel cần tổ hợp phi tuyến. Trên dataset nhỏ, MLP có thể overfit hơn head Linear. Cần so sánh bằng validation; không mặc định head nhiều tầng luôn tốt hơn.

## 11. Adaptive pooling và kích thước ảnh đầu vào

`AdaptiveAvgPool2d((1,1))` cho output có spatial size 1×1 bất kể \(H,W\) của feature map đầu vào:

~~~python
import torch
from torch import nn

pool = nn.AdaptiveAvgPool2d((1, 1))
for h, w in [(7, 7), (10, 12), (14, 9)]:
    features = torch.randn(4, 512, h, w)
    pooled = pool(features)
    vector = pooled.flatten(1)
    print((h, w), pooled.shape, vector.shape)
~~~

Mỗi trường hợp đều cho vector `[4,512]`. Điều này giúp head dùng cùng số channel khi backbone tạo feature map có kích thước không gian khác nhau.

Tuy nhiên, **Adaptive pooling không tự làm toàn bộ CNN hỗ trợ mọi kích thước ảnh**:

- Backbone vẫn có thể có ràng buộc tối thiểu về \(H,W\) do stride, pooling hoặc patching.
- Kích thước ảnh khác làm thay đổi receptive field tương đối, độ chi tiết và phân bố activation.
- Batch thông thường cần tensor cùng shape; ảnh khác kích thước thường cần resize/crop/pad hoặc batch theo kích thước tương thích.
- Nếu padding ảnh để tạo batch, vùng padding có thể ảnh hưởng feature map và GAP nếu không được xử lý đúng.

Vì vậy, GAP giúp **classification head độc lập với kích thước feature map**, nhưng không thay thế chính sách preprocessing, batching và kiểm tra miền kích thước của backbone.

### 11.1. Pool ra lưới nhỏ thay vì 1×1

Có thể dùng `AdaptiveAvgPool2d((r,s))` để giữ một lưới không gian nhỏ:

~~~python
import torch
from torch import nn

pool_grid = nn.AdaptiveAvgPool2d((2, 2))
features = torch.randn(8, 512, 7, 7)
pooled = pool_grid(features)       # [8, 512, 2, 2]
vector = pooled.flatten(1)        # [8, 2048]
~~~

Lưới 2×2 giữ lại một phần thông tin vị trí thô so với GAP 1×1, nhưng head có kích thước \(Crs\), nên số tham số tăng tương ứng. Đây là lựa chọn trung gian giữa GAP toàn cục và flatten đầy đủ.

### 11.2. Global pooling cho tín hiệu 1D và 3D

Ý tưởng pooling toàn cục cũng áp dụng cho feature map ngoài ảnh 2D:

| Dạng tensor | Module | Shape sau pooling | Trục được tổng hợp |
|---|---|---|---|
| Audio/chuỗi 1D `[B,C,L]` | `AdaptiveAvgPool1d(1)` | `[B,C,1]` | Thời gian \(L\) |
| Ảnh 2D `[B,C,H,W]` | `AdaptiveAvgPool2d(1)` | `[B,C,1,1]` | Không gian \(H,W\) |
| Video/feature 3D `[B,C,T,H,W]` | `AdaptiveAvgPool3d(1)` | `[B,C,1,1,1]` | Thời gian \(T\) và không gian \(H,W\) |

Ví dụ với encoder video:

~~~python
import torch
from torch import nn

video_features = torch.randn(4, 256, 8, 7, 7)  # [B,C,T,H,W]
pooled = nn.AdaptiveAvgPool3d(1)(video_features)
vector = pooled.flatten(1)                     # [4, 256]
~~~

Pooling trên cả chiều thời gian giúp classifier gọn nhưng **loại bỏ thứ tự thời điểm** ở vector cuối. Nếu thời điểm xảy ra sự kiện hoặc diễn tiến theo thời gian quan trọng, có thể giữ một lưới thời gian, dùng temporal attention hoặc một sequence head thay vì gộp toàn bộ \(T\) về 1.

## 12. Khi GAP không phải lựa chọn phù hợp nhất

GAP tổng hợp vị trí trong mỗi channel, nên cần thận trọng nếu:

1. **Vị trí tuyệt đối quan trọng:** tín hiệu ở góc trái có ý nghĩa khác góc phải.
2. **Đối tượng rất nhỏ:** activation chỉ xuất hiện ở vài vị trí có thể bị làm loãng khi lấy trung bình trên vùng lớn.
3. **Số lượng đối tượng quan trọng:** trung bình activation không trực tiếp đếm được số đối tượng.
4. **Cần định vị:** classifier GAP chỉ tạo nhãn ảnh, không trực tiếp trả bounding box hoặc mask.
5. **Nhiều vùng có ý nghĩa khác nhau:** một vector trung bình có thể gộp các vùng có ngữ nghĩa đối lập.

Các phương án thay thế hoặc cải tiến:

- Pooling theo lưới (spatial pyramid/adaptive pooling nhiều vùng).
- Attention pooling để học trọng số vùng.
- GeM khi muốn điều chỉnh mức tập trung vào activation lớn.
- Detection head hoặc segmentation decoder nếu cần vị trí/biên đối tượng.
- Multi-scale feature fusion khi đối tượng có kích thước rất khác nhau.

**Không nên dùng GAP để giải bài toán định vị chỉ vì nó tạo head gọn.** Chọn biểu diễn theo loại đầu ra cần dự đoán.

## 13. Classification head trong transfer learning

Trong transfer learning, backbone pretrained thường có head gốc dành cho số lớp của dataset tiền huấn luyện. Khi chuyển sang bài toán mới có \(K\) lớp, thường thay classifier cuối:

1. Nạp backbone pretrained.
2. Bỏ hoặc thay head cũ.
3. Thêm GAP nếu backbone trả feature map.
4. Thêm Linear mới có `out_features=K`.
5. Huấn luyện head mới; có thể freeze backbone ở giai đoạn đầu.
6. Fine-tune một phần hoặc toàn bộ backbone với learning rate phù hợp.

Ví dụ cấu trúc tổng quát:

~~~python
import torch
from torch import nn

class CNNWithGAP(nn.Module):
    def __init__(self, backbone, feature_channels, num_classes):
        super().__init__()
        self.backbone = backbone  # Trả feature map [B,C,H,W]
        self.pool = nn.AdaptiveAvgPool2d(1)
        self.classifier = nn.Linear(feature_channels, num_classes)

    def forward(self, x):
        features = self.backbone(x)
        if isinstance(features, (tuple, list)):
            features = features[-1]
        vector = self.pool(features).flatten(1)
        return self.classifier(vector)
~~~

Đoạn code giả định backbone trả một tensor `[B,C,H,W]` hoặc list/tuple có feature map cuối ở phần tử cuối. Nhiều thư viện model trả **logits**, dictionary hoặc cấu trúc đặc trưng khác; cần kiểm tra API của backbone và chọn đúng feature tensor, không giả định mọi model có cùng giao diện.

### 13.1. Freeze backbone và train head

~~~python
# Giả sử model là một instance CNNWithGAP đã khởi tạo.
for parameter in model.backbone.parameters():
    parameter.requires_grad = False

optimizer = torch.optim.AdamW(
    model.classifier.parameters(),
    lr=1e-3,
    weight_decay=1e-4,
)
~~~

Đây là cách huấn luyện head mới khi backbone đóng băng. Nếu backbone chứa BatchNorm, cần quyết định running statistics có được cập nhật hay không. Chỉ đặt `requires_grad=False` không tự ngăn BatchNorm cập nhật running buffers trong `train()`; có thể cần đặt các BatchNorm phù hợp về eval mode, nhưng phải kiểm soát việc gọi `model.train()` vì lệnh đó sẽ đặt lại mode của các module con.

### 13.2. Fine-tune toàn bộ mạng với learning rate khác nhau

Khi mở khóa backbone, có thể dùng learning rate nhỏ hơn cho backbone và lớn hơn cho head mới:

~~~python
optimizer = torch.optim.AdamW(
    [
        {"params": model.backbone.parameters(), "lr": 1e-5},
        {"params": model.classifier.parameters(), "lr": 1e-3},
    ],
    weight_decay=1e-4,
)
~~~

Learning rate trên chỉ là ví dụ. Tùy kích thước dataset, mức tương đồng với pretraining và độ nhạy của backbone, cần tune bằng validation. Khi backbone đã pretrained, cập nhật quá mạnh có thể làm mất biểu diễn hữu ích (catastrophic forgetting); đóng băng toàn bộ quá lâu cũng có thể khiến mô hình không thích nghi với domain mới.

## 14. Một CNN tối giản có GAP và classification head

Ví dụ sau xây một CNN cho ảnh RGB kích thước tùy theo batch. Backbone tạo 64 channel cuối; GAP đưa về 64 chiều; Linear tạo logits cho 10 lớp.

~~~python
import torch
from torch import nn

class SmallCNN(nn.Module):
    def __init__(self, num_classes=10):
        super().__init__()
        self.backbone = nn.Sequential(
            nn.Conv2d(3, 32, kernel_size=3, padding=1),
            nn.BatchNorm2d(32),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(2),
            nn.Conv2d(32, 64, kernel_size=3, padding=1),
            nn.BatchNorm2d(64),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(2),
            nn.Conv2d(64, 64, kernel_size=3, padding=1),
            nn.ReLU(inplace=True),
        )
        self.pool = nn.AdaptiveAvgPool2d(1)
        self.classifier = nn.Linear(64, num_classes)

    def forward(self, x):
        features = self.backbone(x)        # [B, 64, Hf, Wf]
        vector = self.pool(features).flatten(1)  # [B, 64]
        return self.classifier(vector)     # [B, num_classes]


model = SmallCNN(num_classes=10)
images = torch.randn(16, 3, 128, 128)
labels = torch.randint(0, 10, (16,))

logits = model(images)
loss = nn.CrossEntropyLoss()(logits, labels)
print("logits:", logits.shape)  # [16, 10]
print("loss:", float(loss))
~~~

Đây là mô hình minh họa kiến trúc và shape, không phải CNN đã được tối ưu cho một benchmark cụ thể. Dữ liệu thật cần preprocessing, augmentation, split và huấn luyện phù hợp. Kích thước ảnh đầu vào có thể thay đổi ở ví dụ này vì pooling và convolution được chọn để hỗ trợ các kích thước hợp lệ; cần thử các kích thước nhỏ để bảo đảm feature map không bị co về 0.

## 15. Kiểm tra shape và số tham số của head

Shape sai là lỗi thường gặp khi nối backbone với GAP. Cần kiểm tra:

- Backbone có thực sự trả `[B,C,H,W]` hay đã trả vector `[B,D]`?
- `in_channels` của Linear có bằng số channel sau pooling?
- Có flatten nhầm batch dimension hay không? Dùng `flatten(1)`, không dùng `flatten()` không tham số vì có thể gộp cả batch.
- Output có đúng `[B,K]` và target có shape phù hợp loss?

Đoạn mã kiểm tra số tham số:

~~~python
import torch
from torch import nn

def count_parameters(module):
    return sum(p.numel() for p in module.parameters() if p.requires_grad)

channels = 512
classes = 1000

gap_head = nn.Sequential(
    nn.AdaptiveAvgPool2d(1),
    nn.Flatten(1),
    nn.Linear(channels, classes),
)

flatten_head = nn.Sequential(
    nn.Flatten(1),
    nn.Linear(channels * 7 * 7, classes),
)

print("GAP head:", count_parameters(gap_head))
print("Flatten head:", count_parameters(flatten_head))
~~~

Kết quả theo công thức là 513.000 tham số cho GAP head và 25.089.000 cho flatten head. Lưu ý hàm `count_parameters` đếm **tham số trainable**, không tính activation, optimizer state hoặc bộ nhớ của backbone.

## 16. Thiết kế thực nghiệm để chọn classification head

Không thể kết luận GAP luôn tốt hơn flatten chỉ từ số tham số. Cần so sánh trên cùng bài toán và tách biến thể rõ ràng.

### 16.1. Các cấu hình ablation

Một thí nghiệm tối thiểu có thể so:

| Cấu hình | Pooling | Head | Giả thuyết |
|---|---|---|---|
| A | GAP | Linear | Baseline gọn |
| B | Flatten | Linear | Kiểm tra giá trị của thông tin vị trí |
| C | GAP | MLP nhỏ | Kiểm tra tổ hợp phi tuyến channel |
| D | GMP | Linear | Kiểm tra lợi ích của activation nổi bật |
| E | GeM | Linear | Kiểm tra pooling có mức tập trung điều chỉnh |
| F | Attention pooling | Linear | Kiểm tra học trọng số không gian |

Không cần chạy mọi cấu hình nếu không có lý do. Có thể bắt đầu với A và B, sau đó thêm biến thể khi kết quả gợi ý một giả thuyết cụ thể.

### 16.2. Những yếu tố cần giữ cố định

1. **Cùng backbone và checkpoint khởi tạo** khi muốn cô lập tác động của head.
2. Cùng train/validation/test split, augmentation và preprocessing.
3. Cùng optimizer, scheduler hoặc ngân sách tune tương đương.
4. Cùng batch size, số epoch/steps và seed trong phép thử kiểm soát.
5. Cùng quy tắc chọn checkpoint và threshold (nếu có).
6. Ghi số tham số, thời gian train, latency suy luận và peak memory.
7. Chạy nhiều seed nếu chênh lệch nhỏ hoặc dataset hạn chế.

Nếu thay pooling, số tham số và FLOPs của head có thể thay đổi. Vì vậy nên báo cả **chất lượng** và **chi phí**; một head có accuracy tăng rất nhỏ nhưng latency/memory tăng lớn có thể không phù hợp triển khai.

### 16.3. Metric phù hợp

- Multi-class cân bằng: accuracy và macro-F1/per-class recall.
- Lớp hiếm: macro-F1, AP/PR-AUC, recall ở precision mục tiêu.
- Multi-label: per-label AP/F1, macro/micro averaging và threshold từng nhãn.
- Phân loại ảnh theo sản phẩm: metric theo sản phẩm hoặc phiên kiểm tra, không chỉ theo ảnh nếu nhiều ảnh cùng một sản phẩm.
- Khi cần định vị: thêm mAP/IoU/Dice; accuracy phân loại ảnh không đánh giá chất lượng box/mask.

Test chỉ được sử dụng sau khi đã chọn head, siêu tham số và policy bằng validation. Không chọn biến thể có test score cao nhất trong nhiều head rồi báo chính con số đó như test độc lập.

## 17. Những lỗi thường gặp khi triển khai GAP và classification head

| Lỗi | Nguyên nhân | Cách kiểm tra hoặc sửa |
|---|---|---|
| Linear báo sai `in_features` | Dùng \(CHW\) sau flatten nhưng cấu hình Linear chỉ nhận \(C\), hoặc ngược lại | In shape sau pooling và trước Linear |
| Mất batch dimension | Gọi `flatten()` không tham số | Dùng `flatten(1)` để giữ chiều batch |
| Dùng Softmax trước CrossEntropyLoss | Loss đã xử lý logits nội bộ | Truyền logits thô vào `CrossEntropyLoss` |
| Dùng Softmax cho multi-label | Các nhãn có thể cùng đúng nhưng softmax ép cạnh tranh | Dùng sigmoid độc lập và BCEWithLogitsLoss |
| Target BCE sai dtype/shape | Target integer hoặc khác shape logits | Chuyển target float và giữ shape tương thích |
| GAP làm giảm recall đối tượng nhỏ | Kích hoạt nhỏ bị trung bình hóa trên vùng lớn | Thử GeM, GMP, attention hoặc feature map độ phân giải cao hơn |
| GAP tốt trên ảnh crop nhưng kém trên ảnh toàn cảnh | Thay đổi kích thước/vùng nền làm đổi trung bình channel | Đánh giá theo kích thước đối tượng và điều kiện ảnh |
| Adaptive pooling bị hiểu là hỗ trợ mọi input | Backbone vẫn có ràng buộc kích thước và padding | Kiểm tra các shape đầu vào thực tế qua toàn bộ backbone |
| CAM bị coi là giải thích nhân quả | CAM chỉ biểu diễn đóng góp activation theo cấu trúc model | Kiểm tra bằng perturbation, localization ground truth hoặc phương pháp bổ sung |
| MLP head overfit | Head có nhiều tham số so với dữ liệu | So Linear baseline, dropout/weight decay và validation |
| Freeze backbone nhưng BN vẫn thay đổi | `requires_grad=False` không khóa running buffers | Quản lý train/eval cho BatchNorm và kiểm tra state |
| Thay head nhưng optimizer vẫn giữ tham số cũ | Optimizer được tạo trước khi thay module | Tạo lại optimizer/parameter groups sau khi thay head |
| Đánh giá nhiều head rồi chọn theo test | Test tham gia lựa chọn mô hình | Chọn trên validation, test sau khi chốt |

### Checklist trước khi huấn luyện

1. Chạy một batch qua backbone và ghi shape feature map.
2. Xác nhận pooling cho vector `[B,C]`.
3. Xác nhận head trả `[B,K]` và loss nhận đúng target.
4. Kiểm tra số tham số head và bộ nhớ.
5. Chạy một forward/backward và xác nhận loss/gradient hữu hạn.
6. Kiểm tra `model.train()`/`model.eval()` nếu dùng Dropout hoặc BatchNorm.
7. Đánh giá baseline GAP + Linear trước khi thêm MLP/attention.

## 18. Bài tập thực hành

### Bài A — Tính GAP bằng tay

Một tensor feature map của một ảnh có hai channel:

\[
F_1=\begin{bmatrix}2&4\\6&8\end{bmatrix},
\qquad
F_2=\begin{bmatrix}1&3\\5&7\end{bmatrix}.
\]

1. Tính GAP của từng channel.
2. Viết vector đầu ra sau pooling.
3. Nếu head Linear có 3 lớp, shape của trọng số \(W\) và logits là gì?

### Bài B — So sánh số tham số

Backbone trả feature map \(C=256\), \(H=W=14\), classifier có \(K=20\) lớp và một bias cho mỗi lớp.

1. Tính số tham số của Flatten + Linear.
2. Tính số tham số của GAP + Linear.
3. Tính tỷ lệ số tham số giữa hai head.
4. Nêu một thông tin Flatten giữ lại mà GAP làm mất.

### Bài C — Chọn pooling theo bài toán

Một bộ ảnh kiểm tra sản phẩm có một vết nứt rất nhỏ trên bề mặt. Nhóm dùng GAP và nhận thấy recall của lớp “có vết nứt” thấp, trong khi accuracy tổng thể cao.

1. Vì sao GAP có thể làm tín hiệu vết nứt nhỏ bị giảm ảnh hưởng?
2. Đề xuất ít nhất hai biến thể pooling/head để thử.
3. Metric nào cần xem ngoài accuracy?

### Bài D — Chọn loss đúng với classification head

Một ảnh có thể đồng thời chứa “xe”, “người” và “biển báo”. Backbone trả `[B,512,H,W]`, có \(K=3\) nhãn.

1. Head cần trả bao nhiêu logits?
2. Target có shape và kiểu dữ liệu gì?
3. Dùng loss nào và chuyển logits thành score ra sao?
4. Vì sao softmax không phù hợp với định nghĩa nhãn này?

### Bài E — Đọc shape trong PyTorch

Cho:

~~~python
features = torch.randn(8, 128, 10, 12)
pool = nn.AdaptiveAvgPool2d(1)
pooled = pool(features)
vector = torch.flatten(pooled, 1)
head = nn.Linear(128, 5)
logits = head(vector)
~~~

Hãy nêu shape của `pooled`, `vector`, `logits`. Nếu thay `torch.flatten(pooled, 1)` bằng `torch.flatten(pooled)`, điều gì có thể xảy ra?

### Bài F — CAM trong GAP + Linear

Với GAP + Linear, hãy chứng minh:

\[
\ell_k=b_k+\frac1{HW}\sum_{i,j}
\operatorname{CAM}_k(i,j),
\qquad
\operatorname{CAM}_k(i,j)=\sum_cw_{k,c}F_{c,i,j}.
\]

Nêu hai giới hạn khi diễn giải CAM như lời giải thích cho dự đoán.

### Bài G — Thiết kế ablation

Nhóm muốn so GAP + Linear, GAP + MLP và Flatten + Linear trên cùng bộ ảnh. Hãy nêu:

1. Những yếu tố cần giữ cố định.
2. Những metric/chi phí cần báo.
3. Vì sao không nên chọn head theo test score sau khi đã thử nhiều cấu hình?

## 19. Tự đối chiếu

**Bài A:** Channel 1 có trung bình \((2+4+6+8)/4=5\); channel 2 có trung bình \((1+3+5+7)/4=4\). Vector sau GAP là `[5,4]`. Với 3 lớp, \(W\) có shape `[3,2]`, bias `[3]`, logits cho một ảnh có shape `[3]` (batch \(B\) thì `[B,3]`).

**Bài B:** Flatten có \(256\times14\times14=50.176\) đầu vào. Số tham số \(50.176\times20+20=1.003.540\). GAP có \(256\times20+20=5.140\). Tỷ lệ xấp xỉ \(1.003.540/5.140\approx195.24\) lần. Flatten giữ trọng số riêng cho từng vị trí không gian; GAP tổng hợp các vị trí trong mỗi channel.

**Bài C:** GAP trung bình activation trên toàn feature map; một vùng nứt nhỏ có thể bị pha loãng bởi vùng nền lớn. Có thể thử GeM, GMP, attention pooling, adaptive pooling theo lưới hoặc feature map độ phân giải cao hơn. Cần xem recall/precision lớp nứt, F1, AP/PR curve và metric theo kích thước vết nứt, không chỉ accuracy.

**Bài D:** Head trả 3 logits `[B,3]`. Target multi-hot float `[B,3]`. Dùng `BCEWithLogitsLoss`; sigmoid từng logit để có xác suất/score độc lập, rồi chọn threshold từng nhãn trên validation. Softmax ép tổng xác suất bằng 1 và khiến các nhãn cạnh tranh, không phù hợp khi chúng có thể đồng thời đúng.

**Bài E:** `pooled` có shape `[8,128,1,1]`; `vector` là `[8,128]`; `logits` là `[8,5]`. `torch.flatten(pooled)` không chỉ định start dimension sẽ gộp cả batch, tạo vector một chiều `[1024]`, làm mất chiều batch và khiến Linear không nhận đúng đầu vào cho 8 mẫu.

**Bài F:** Thay \(z_c=(1/HW)\sum_{i,j}F_{c,i,j}\) vào \(\ell_k=b_k+\sum_cw_{k,c}z_c\), đổi thứ tự tổng:

\[
\ell_k=b_k+\sum_cw_{k,c}\frac1{HW}\sum_{i,j}F_{c,i,j}
=b_k+\frac1{HW}\sum_{i,j}\sum_cw_{k,c}F_{c,i,j}.
\]

Nhận ra tổng trong cùng vị trí chính là CAM. CAM có độ phân giải thấp hơn ảnh gốc và chỉ thể hiện đóng góp theo cấu trúc tuyến tính của head, không chứng minh quan hệ nhân quả hay mô hình dựa trên đúng dấu hiệu nghiệp vụ.

**Bài G:** Giữ backbone/checkpoint, split, preprocessing/augmentation, seed, batch size, optimizer/scheduler hoặc ngân sách tune, quy tắc chọn checkpoint và threshold. Báo accuracy/macro-F1/per-class recall hoặc AP theo mục tiêu, số tham số, FLOPs, latency, peak memory và nhiều seed. Chọn head theo validation; nếu dùng test để chọn trong nhiều cấu hình, test không còn độc lập.

## 20. Ghi nhớ

- **GAP** lấy trung bình mỗi channel trên \(H\times W\), biến `[B,C,H,W]` thành `[B,C]`.
- **GAP + Linear** tạo head gọn với \(CK+K\) tham số; Flatten + Linear có \(CHWK+K\) tham số và giữ thông tin vị trí riêng.
- **GMP, GeM và attention pooling** nhấn mạnh đặc trưng theo cách khác; cần chọn theo giả thuyết và kiểm chứng.
- GAP + Linear có thể tạo **Class Activation Map** trực tiếp, nhưng CAM không phải lời giải thích nhân quả.
- Thiết kế head phải khớp bài toán: multi-class dùng logits + CrossEntropyLoss; binary/multi-label thường dùng BCEWithLogitsLoss theo đúng shape và target.
- `AdaptiveAvgPool2d(1)` giúp head nhận kích thước feature map linh hoạt, nhưng không tự bảo đảm backbone hỗ trợ mọi ảnh đầu vào.
- Trong transfer learning, thay head cần kiểm soát freeze/fine-tune, BatchNorm buffers và optimizer parameter groups.
- Chọn head bằng ablation công bằng, validation và metric phù hợp; test chỉ dùng sau khi cấu hình đã chốt.

Global average pooling là một cách tổng hợp feature map đơn giản nhưng có ảnh hưởng trực tiếp tới **số tham số, thông tin không gian và khả năng diễn giải của classification head**. Thiết kế tốt không chỉ chọn một lớp pooling phổ biến; nó phải phù hợp với loại tín hiệu cần phát hiện, cấu trúc nhãn, kích thước dữ liệu và chi phí triển khai của bài toán.
