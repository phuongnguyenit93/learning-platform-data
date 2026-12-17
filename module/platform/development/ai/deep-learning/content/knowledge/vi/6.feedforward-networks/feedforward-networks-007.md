# Thiết kế mạng cho hồi quy và đầu ra nhiều biến

Trong học sâu, mạng truyền thẳng (feedforward neural network) không chỉ dùng để phân loại. Nó còn có thể dự đoán **một đại lượng liên tục** như mức tiêu thụ điện, thời gian xử lý hoặc nhiệt độ, và **một vector gồm nhiều đại lượng** cùng lúc. Một hệ thống có thể cần dự đoán đồng thời thời lượng vận hành tính bằng phút và điện năng tiêu thụ tính bằng kWh; hai kết quả có đơn vị, phân bố và giá trị nghiệp vụ khác nhau.

Bài học thuộc chương **Mạng truyền thẳng** của module **AI_DEEP_LEARNING**, trong phạm vi thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị. Trọng tâm là cách thiết kế đầu ra, chuẩn hóa nhãn, chọn hàm mất mát và đánh giá các mục tiêu hồi quy trên cùng một cơ sở thực nghiệm. Các ý tưởng này có thể dùng trực tiếp với dữ liệu dạng bảng hoặc dùng một MLP làm **đầu dự đoán (prediction head)** cho embedding do CNN, Transformer hay GNN tạo ra.

Sau bài học, người học cần:

1. Xác định đúng **đối tượng dự đoán, loại nhãn, số chiều đầu ra và đơn vị vật lý**.
2. Thiết kế một MLP cho **hồi quy một biến**, **hồi quy nhiều đầu ra** hoặc **nhiều đầu hồi quy có chung phần trích đặc trưng**.
3. Chọn hàm kích hoạt cuối, loss, cách chuẩn hóa từng mục tiêu và trọng số loss phù hợp.
4. Huấn luyện một ví dụ PyTorch có train/validation/test, tránh rò rỉ thống kê và tính metric ở **đơn vị gốc**.
5. Nhận diện các vấn đề như broadcast sai shape, đầu ra không hợp lệ, mục tiêu lấn át loss, nhãn thiếu hoặc các đầu ra gây hại lẫn nhau.

## 1. Phát biểu một bài toán hồi quy rõ ràng

**Hồi quy** dự đoán giá trị số, thay vì chọn một lớp rời rạc. Giá trị có thể là số thực bất kỳ, dương, nằm trong một khoảng đã biết hoặc phải thỏa ràng buộc liên hệ với các giá trị khác.

Ví dụ: tại thời điểm bắt đầu một ca vận hành, hệ thống biết tải dự kiến, nhiệt độ máy hiện tại, nhiệt độ môi trường và số chu kỳ dự kiến. Mục tiêu là dự đoán:

- Điện năng tiêu thụ **của cả ca**, đơn vị **kWh**.
- Thời lượng ca vận hành thực tế, đơn vị **phút**.

Mỗi ca là **một đơn vị quan sát**; nhãn của ca chỉ đủ để huấn luyện sau khi ca kết thúc. Các đầu vào được xác định ở **đầu ca**, tránh đưa số chu kỳ thực tế, thời gian thực tế hoặc dữ liệu cuối ca vào các đặc trưng được cho phép.

Một mẫu có thể viết dưới dạng:

\[
x_i\in\mathbb R^d,\qquad
y_i=\begin{bmatrix}y_i^{(\mathrm{energy})}\\y_i^{(\mathrm{duration})}\end{bmatrix}
\in\mathbb R^2.
\]

Với \(N\) mẫu, dữ liệu đầu vào và nhãn có dạng:

\[
X\in\mathbb R^{N\times d},\qquad
Y\in\mathbb R^{N\times m},
\]

trong đó \(m\) là **số biến cần dự đoán**. Nếu một ca có 4 đặc trưng và cần 2 dự đoán, một mini-batch 32 ca có dạng **[32, 4] → [32, 2]**.

### Ba khái niệm dễ nhầm

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Hồi quy một đầu ra** | Một mẫu có một giá trị đích | Dự đoán thời gian hoàn tất một ca |
| **Hồi quy nhiều đầu ra (multi-output regression)** | Một mẫu có vector gồm nhiều giá trị đích | Dự đoán cả kWh và phút |
| **Học đa nhiệm (multi-task learning)** | Chia sẻ một phần mô hình cho nhiều nhiệm vụ, có thể khác kiểu đầu ra/loss | Cùng embedding để dự đoán kWh và xác suất lỗi |

Hồi quy nhiều đầu ra thường là một dạng bài toán phù hợp với học đa nhiệm, nhưng hai thuật ngữ **không hoàn toàn đồng nghĩa**. Hồi quy nhiều đầu ra có thể dùng một lớp cuối với \(m\) neuron; học đa nhiệm có thể dùng các đầu dự đoán và hàm mất mát riêng, kể cả kết hợp phân loại với hồi quy.

## 2. Mạng truyền thẳng tính đầu ra như thế nào?

Một MLP gồm các lớp affine và hàm kích hoạt phi tuyến:

\[
h_0=x,\qquad
h_\ell=\phi_\ell(W_\ell h_{\ell-1}+b_\ell),\quad \ell=1,\ldots,L,
\]

\[
\hat y=W_{\mathrm{out}}h_L+b_{\mathrm{out}}.
\]

Trong đó \(h_L\) là biểu diễn học được, còn \(\hat y\) là vector dự đoán. Với đầu vào \(d\) chiều, các lớp ẩn có độ rộng tùy chọn, và \(m\) biến đích, lớp cuối có **m neuron**:

~~~mermaid
flowchart LR
    X["Đầu vào: d đặc trưng"] --> H1["Dense + kích hoạt"]
    H1 --> H2["Dense + kích hoạt"]
    H2 --> O["Dense tuyến tính: m neuron"]
    O --> Y["Dự đoán: m giá trị liên tục"]
~~~

Ví dụ kiến trúc 4 → 64 → 32 → 2:

| Lớp | Đầu vào | Đầu ra | Vai trò |
|---|---|---|---|
| Linear + ReLU | 4 | 64 | Học tổ hợp đặc trưng phi tuyến |
| Linear + ReLU | 64 | 32 | Học biểu diễn trung gian |
| Linear | 32 | 2 | Dự đoán hai đại lượng liên tục |

Số lớp, số neuron và hàm kích hoạt là **siêu tham số**; kiến trúc lớn hơn không mặc nhiên tốt hơn. Với tập nhỏ và dữ liệu dạng bảng, một MLP vừa phải cùng với baseline tuyến tính hoặc mô hình cây thường là điểm khởi đầu hữu ích. Cần kiểm chứng mức tăng chất lượng có xứng đáng với bộ nhớ, thời gian và độ phức tạp hay không.

### Vì sao đầu ra hồi quy thường tuyến tính?

Lớp đầu ra **không có hàm kích hoạt** cho phép \(\hat y\) nhận giá trị thực bất kỳ. Đây là lựa chọn phổ biến khi nhãn có thể âm hoặc dương, hoặc khi giá trị đã được **chuẩn hóa thành số âm và số dương**.

Đặt **softmax** ở đầu ra thường sai cho hồi quy độc lập: softmax buộc các thành phần không âm và tổng bằng 1. Đặt **sigmoid** sẽ ép mỗi thành phần vào (0, 1), không phù hợp với điện năng tính bằng kWh hoặc thời gian tính bằng phút nếu chưa thiết kế biến đổi đơn vị một cách có chủ đích.

## 3. Chọn hàm kích hoạt đầu ra theo miền giá trị

Không có một hàm kích hoạt cuối dùng cho mọi bài toán:

| Ràng buộc của nhãn | Cách thiết kế | Điều cần cân nhắc |
|---|---|---|
| Số thực bất kỳ | **Linear** (identity) | Có thể cho giá trị âm hoặc vượt ngưỡng nếu dữ liệu và loss cho phép |
| Không âm | **Softplus** hoặc mô hình hóa một phép biến đổi phù hợp | Softplus cho kết quả dương, tiệm cận 0; không chạm đúng 0 ở độ chính xác lý tưởng |
| Trong khoảng \([a,b]\) cố định | \(a+(b-a)\operatorname{sigmoid}(z)\) | Sigmoid tiến gần hai biên nhưng không đạt đúng biên với \(z\) hữu hạn; dễ bão hòa |
| Tỷ lệ trong (0, 1) | **Sigmoid** | Chỉ dùng nếu đúng định nghĩa tỷ lệ; quan tâm tới sai số sát biên |
| Các phần tử không âm và tổng bằng 1 | **Softmax** | Phù hợp dữ liệu cấu phần/tỷ trọng có tổng 1, không phải các mục tiêu hồi quy độc lập |

Chẳng hạn, dùng **Softplus** ở đầu ra kWh có thể hợp lý khi huấn luyện trực tiếp trong đơn vị kWh. Tuy nhiên, nếu nhãn đã được chuẩn hóa:

\[
y'_j=\frac{y_j-\mu_j}{s_j},
\]

thì \(y'_j\) có thể âm. **Không áp Softplus trực tiếp lên \(y'_j\)** nếu muốn mô hình học cả giá trị chuẩn hóa âm; làm vậy sẽ vô tình cấm các nhãn nhỏ hơn trung bình. Một cách đơn giản là dùng **đầu ra tuyến tính trên thang chuẩn hóa**, rồi hoàn nguyên về đơn vị gốc. Nếu cần ràng buộc vật lý cứng, thiết kế ràng buộc trên thang phù hợp hoặc biến đổi nhãn tương ứng ngay từ đầu.

Không nên sửa tất cả dự đoán âm bằng cách cắt về 0 rồi giả định mô hình đã học đúng. Cắt giá trị có thể hữu ích như ràng buộc nghiệp vụ lúc suy luận, nhưng cần đánh giá sai lệch, khả năng hiệu chuẩn và hành vi gần biên.

## 4. Một lớp đầu ra hay nhiều head riêng?

Có hai cấu trúc phổ biến cho nhiều biến đích.

### 4.1. Một lớp cuối có \(m\) neuron

~~~text
           Input x
              |
         Shared MLP
              |
         Linear(H, m)
              |
    [y1, y2, ..., ym]
~~~

Ví dụ:

~~~python
import torch.nn as nn

model = nn.Sequential(
    nn.Linear(4, 64),
    nn.ReLU(),
    nn.Linear(64, 32),
    nn.ReLU(),
    nn.Linear(32, 2),  # 2 đầu ra: điện năng và thời gian.
)
~~~

Ưu điểm là ngắn gọn, ít thành phần, dễ chuẩn hóa và đánh giá. Các đầu ra cùng sử dụng một biểu diễn ẩn; các gradient từ từng mục tiêu được cộng lại khi cập nhật phần dùng chung.

### 4.2. Một thân mạng dùng chung, nhiều head

~~~mermaid
flowchart TD
    X["Đặc trưng đầu vào"] --> T["Shared trunk: Dense + ReLU"]
    T --> A["Head điện năng"]
    T --> B["Head thời lượng"]
    A --> EA["kWh dự đoán"]
    B --> DB["Phút dự đoán"]
~~~

Một head riêng hữu ích khi các đích có **ràng buộc đầu ra**, độ phức tạp hoặc hàm mất mát khác nhau:

~~~python
import torch
import torch.nn as nn

class TwoHeadRegressor(nn.Module):
    def __init__(self, n_features: int):
        super().__init__()
        self.trunk = nn.Sequential(
            nn.Linear(n_features, 64), nn.ReLU(),
            nn.Linear(64, 32), nn.ReLU()
        )
        self.energy_head = nn.Linear(32, 1)
        self.duration_head = nn.Linear(32, 1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        h = self.trunk(x)
        energy = self.energy_head(h)
        duration = self.duration_head(h)
        return torch.cat([energy, duration], dim=-1)  # [batch, 2]
~~~

Hai head trong ví dụ đều tuyến tính vì ta giả định nhãn được chuẩn hóa trước huấn luyện. Nếu cần tối ưu với loss riêng, mô hình có thể trả **dictionary** gồm hai tensor thay vì nối lại. Khi đó phải đảm bảo mỗi loss được tính từ đúng head và mỗi head có đường gradient về phần thân dùng chung.

**Chia sẻ thông tin có lợi khi** các đầu ra liên quan và cùng hưởng lợi từ các mẫu. Tuy nhiên, có thể xảy ra **negative transfer** khi mục tiêu cạnh tranh: cải thiện một đầu ra làm đầu ra còn lại tệ đi. So sánh với **hai mô hình độc lập** là phép đối chứng hữu ích khi chất lượng các đầu ra không đồng đều.

## 5. Chọn loss cho hồi quy một và nhiều đầu ra

Giả sử \(N\) mẫu, \(m\) biến đích; sai số của mẫu \(i\), đầu ra \(j\) là \(e_{ij}=\hat y_{ij}-y_{ij}\).

### MSE: bình phương sai số

\[
\mathrm{MSE}=\frac{1}{Nm}\sum_{i=1}^{N}\sum_{j=1}^{m}e_{ij}^{2}.
\]

MSE phạt các sai số lớn mạnh hơn sai số nhỏ, cho gradient trơn và phù hợp với nhiều bài toán có giả định nhiễu kiểu Gaussian. Hạn chế là **nhạy với giá trị ngoại lệ**.

### MAE: trị tuyệt đối sai số

\[
\mathrm{MAE}=\frac{1}{Nm}\sum_{i=1}^{N}\sum_{j=1}^{m}|e_{ij}|.
\]

MAE ít bị chi phối bởi ngoại lệ hơn MSE và dễ diễn giải trong đơn vị gốc. Đạo hàm tại sai số bằng 0 không xác định theo nghĩa thông thường nhưng các bộ tối ưu dùng quy ước subgradient để huấn luyện.

### Huber: kết hợp vùng bậc hai và tuyến tính

\[
\mathcal L_\delta(e)=
\begin{cases}
\frac12e^2, & |e|\le\delta,\\
\delta\bigl(|e|-\frac12\delta\bigr), & |e|>\delta.
\end{cases}
\]

Huber cho gradient thay đổi mượt gần 0 và ít nhạy với ngoại lệ hơn MSE ở vùng sai số lớn. Tham số \(\delta\) xác định ngưỡng chuyển vùng, nên **đơn vị và thang đo của nhãn** ảnh hưởng trực tiếp đến cách chọn \(\delta\).

| Loss | Ưu điểm | Hạn chế thường gặp |
|---|---|---|
| MSE | Trơn, dễ tối ưu, phạt sai số lớn | Bị chi phối bởi ngoại lệ và đầu ra có thang lớn |
| MAE | Dễ diễn giải, bớt nhạy ngoại lệ | Gradient kém trơn gần 0; có thể tối ưu chậm hơn tùy dữ liệu |
| Huber | Cân bằng hai đặc tính | Cần chọn \(\delta\) phù hợp với thang đo |

**Không có loss luôn tốt nhất**. Hãy chọn theo phân bố sai số, chi phí nghiệp vụ và kiểm định trên tập validation. Nếu sai số quá mức ở phía trên và dưới gây thiệt hại khác nhau, loss đối xứng như MSE/MAE có thể chưa phản ánh hết mục tiêu; khi đó cân nhắc **quantile loss** hoặc loss bất đối xứng được định nghĩa rõ.

## 6. Vấn đề trung tâm: nhiều biến đích có thang đo khác nhau

Giả sử một mẫu có:

| Biến đích | Giá trị thật | Dự đoán | Sai số |
|---|---:|---:|---:|
| Điện năng | 12 kWh | 13 kWh | +1 kWh |
| Thời lượng | 40 phút | 42 phút | +2 phút |

Nếu tính MSE trực tiếp cho hai số theo đơn vị gốc:

\[
\mathrm{MSE}_{\mathrm{raw}}=\frac{1^2+2^2}{2}=2.5.
\]

Con số **2.5** ở đây trộn bình phương của **kWh** và **phút**, không có ý nghĩa như một đại lượng vật lý thống nhất. Đặc biệt, biến có giá trị số lớn và phương sai lớn có thể lấn át gradient.

### 6.1. Chuẩn hóa mỗi cột nhãn bằng thống kê train

Với từng đầu ra \(j\):

\[
z_{ij}=\frac{y_{ij}-\mu_j^{\mathrm{train}}}
{s_j^{\mathrm{train}}+\varepsilon},
\]

trong đó \(\mu_j\) và \(s_j\) là trung bình, độ lệch chuẩn ước lượng **chỉ từ train**, \(\varepsilon\) ngăn chia cho 0. Trong thực hành có thể dùng cách **clamp** độ lệch chuẩn tối thiểu để tránh khuếch đại mạnh các cột có phương sai gần 0.

Ví dụ, nếu độ lệch chuẩn trên train của điện năng là 2 kWh và của thời lượng là 10 phút, thì hai sai số trên tương ứng:

\[
e_{\mathrm{energy,norm}}=\frac{1}{2}=0.5,\qquad
e_{\mathrm{duration,norm}}=\frac{2}{10}=0.2.
\]

MSE chuẩn hóa của mẫu là:

\[
\mathrm{MSE}_{\mathrm{norm}}
=\frac{0.5^2+0.2^2}{2}=0.145.
\]

Với cách này, sai số được so sánh tương đối theo độ biến thiên của từng mục tiêu. **Mỗi đầu ra được đối xử cân bằng theo độ lệch chuẩn, chưa chắc cân bằng về chi phí nghiệp vụ**.

Sau khi mô hình dự đoán \(\hat z_j\), cần **hoàn nguyên**:

\[
\hat y_j=\hat z_j(s_j^{\mathrm{train}}+\varepsilon)
+\mu_j^{\mathrm{train}}.
\]

Để tránh biến đổi ngoài ý muốn giữa phép chuẩn hóa và hoàn nguyên, phải dùng **cùng một công thức và tham số thang đo** ở cả hai chiều. Ví dụ PyTorch bên dưới dùng \(s_j=\max(\mathrm{std}_j,10^{-6})\), không cộng thêm epsilon.

### 6.2. Trọng số loss theo mục tiêu

Đôi khi doanh nghiệp ưu tiên thời lượng hơn điện năng. Khi đó có thể định nghĩa:

\[
\mathcal L=\sum_{j=1}^{m}\alpha_j\mathcal L_j,\qquad
\alpha_j\ge 0,\quad \sum_{j=1}^{m}\alpha_j=1,
\]

trong đó \(\mathcal L_j\) là MSE hoặc loss của **một đầu ra** sau khi thống nhất thang đo.

Ví dụ, \(\alpha_{\mathrm{energy}}=0.3\) và \(\alpha_{\mathrm{duration}}=0.7\) nhấn mạnh sai số thời lượng. Đây chỉ là một giả định; trọng số cần được lựa chọn bằng validation và yêu cầu nghiệp vụ, không tùy ý đặt theo cảm tính.

~~~python
# pred_scaled và target_scaled đều có shape [batch, 2].
per_output_mse = (pred_scaled - target_scaled).square().mean(dim=0)
weights = pred_scaled.new_tensor([0.3, 0.7])
loss = (weights * per_output_mse).sum()
~~~

Nếu không có lý do để ưu tiên đầu ra nào, có thể bắt đầu bằng loss trung bình trên các mục tiêu **đã chuẩn hóa**. Sau đó theo dõi metric riêng từng biến để phát hiện mục tiêu bị bỏ quên.

## 7. Ví dụ PyTorch đầy đủ: dự đoán kWh và phút

Ví dụ tạo **dữ liệu tổng hợp** để người học có thể chạy độc lập. Mỗi hàng mô phỏng một ca sản xuất; bốn đầu vào đều **đã biết ở đầu ca**:

1. Tải dự kiến của máy.
2. Nhiệt độ máy đo ở đầu ca.
3. Nhiệt độ môi trường ở đầu ca.
4. Số chu kỳ **được lên kế hoạch** cho ca.

Hai nhãn là điện năng kWh và thời lượng phút **sau khi ca kết thúc**. Dữ liệu tổng hợp không phản ánh một nhà máy thật và không dùng để kết luận mô hình sẽ đạt độ chính xác tương tự ngoài thực tế.

### 7.1. Tạo dữ liệu, chia theo thời gian, chuẩn hóa chỉ trên train

~~~python
import copy
import torch
from torch import nn

torch.manual_seed(7)

n = 240
t = torch.arange(n, dtype=torch.float32)

# Đặc trưng có sẵn trước mỗi ca, chỉ mang tính minh họa.
planned_load = 0.55 + 0.20 * torch.sin(t / 13.0) + 0.03 * torch.randn(n)
initial_temp = 47.0 + 7.0 * planned_load + 1.7 * torch.sin(t / 19.0)
ambient_temp = 25.0 + 3.0 * torch.cos(t / 24.0)
planned_cycles = 650.0 + 180.0 * planned_load + 25.0 * torch.sin(t / 11.0)

X = torch.stack([
    planned_load, initial_temp, ambient_temp, planned_cycles
], dim=1)                            # [240, 4]

# Hai nhãn chỉ được quan sát sau ca; nhiễu độc lập để minh họa.
energy_kwh = (
    4.0 + 5.0 * planned_load
    + 0.015 * planned_cycles
    + 0.06 * (initial_temp - 45.0)
    + 0.25 * torch.randn(n)
)
duration_min = (
    20.0 + 8.0 * planned_load
    + 0.018 * planned_cycles
    + 0.09 * (ambient_temp - 25.0)
    + 0.60 * torch.randn(n)
)
Y = torch.stack([energy_kwh, duration_min], dim=1)  # [240, 2]

# Các mẫu được sắp theo thứ tự thời gian.
X_train, X_val, X_test = X[:168], X[168:204], X[204:]
Y_train, Y_val, Y_test = Y[:168], Y[168:204], Y[204:]

# Chỉ tính thống kê từ tập train để không lộ thông tin test.
X_mu = X_train.mean(dim=0, keepdim=True)
X_scale = X_train.std(dim=0, correction=0, keepdim=True).clamp_min(1e-6)
Y_mu = Y_train.mean(dim=0, keepdim=True)
Y_scale = Y_train.std(dim=0, correction=0, keepdim=True).clamp_min(1e-6)

def scale_x(batch):
    return (batch - X_mu) / X_scale

def scale_y(batch):
    return (batch - Y_mu) / Y_scale

def inverse_y(batch):
    return batch * Y_scale + Y_mu

X_train_s, X_val_s, X_test_s = map(scale_x, (X_train, X_val, X_test))
Y_train_s, Y_val_s = scale_y(Y_train), scale_y(Y_val)

assert X_train_s.shape == (168, 4)
assert Y_train_s.shape == (168, 2)
~~~

Vì dữ liệu được mô phỏng thành chuỗi ca theo thứ tự, cách chia **train trước, validation ở giữa, test sau** hợp lý cho mục tiêu dự báo các ca tương lai. Việc dùng cùng một thực thể hoặc nhiều máy, trạm khác nhau trong hệ thống thật có thể cần chia thêm theo **nhóm máy**, vị trí hoặc khoảng thời gian không chồng lấn.

### 7.2. Khởi tạo MLP và huấn luyện

~~~python
model = nn.Sequential(
    nn.Linear(4, 64),
    nn.ReLU(),
    nn.Linear(64, 32),
    nn.ReLU(),
    nn.Linear(32, 2),     # Tuyến tính vì Y_train_s chứa số âm và dương.
)

optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)
loss_fn = nn.MSELoss()

best_val_loss = float("inf")
best_state = None
patience = 25
stale_epochs = 0

for epoch in range(300):
    model.train()

    # Chỉ shuffle các mẫu trong train; không trộn val/test vào training.
    for ids in torch.randperm(len(X_train_s)).split(32):
        pred_s = model(X_train_s[ids])
        loss = loss_fn(pred_s, Y_train_s[ids])
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        optimizer.step()

    model.eval()
    with torch.no_grad():
        val_loss = loss_fn(model(X_val_s), Y_val_s).item()

    if val_loss < best_val_loss - 1e-6:
        best_val_loss = val_loss
        best_state = copy.deepcopy(model.state_dict())
        stale_epochs = 0
    else:
        stale_epochs += 1
        if stale_epochs >= patience:
            break

assert best_state is not None
model.load_state_dict(best_state)
~~~

Trong ví dụ này, **validation dùng để chọn checkpoint**, còn **test** không được nhìn tới trong vòng cập nhật. Mỗi mini-batch có đầu ra **[B, 2]** và nhãn **[B, 2]**, nên MSE lấy trung bình trên cả hai chiều. Với dữ liệu thật, nên chọn learning rate, độ rộng và regularization bằng validation; test chỉ dùng một lần để báo cáo kết quả đã chốt.

### 7.3. Hoàn nguyên về đơn vị và tính metric riêng

~~~python
model.eval()
with torch.no_grad():
    pred_test_s = model(X_test_s)     # [36, 2]
    pred_test = inverse_y(pred_test_s)

assert pred_test.shape == Y_test.shape

mae = (pred_test - Y_test).abs().mean(dim=0)
rmse = ((pred_test - Y_test).square().mean(dim=0)).sqrt()

# Baseline đơn giản: luôn dự đoán trung bình từng nhãn trên train.
baseline_pred = Y_mu.expand_as(Y_test)
baseline_mae = (baseline_pred - Y_test).abs().mean(dim=0)

names = ["Điện năng (kWh)", "Thời lượng (phút)"]
for j, name in enumerate(names):
    print(
        name,
        "MAE =", round(mae[j].item(), 3),
        "RMSE =", round(rmse[j].item(), 3),
        "Baseline MAE =", round(baseline_mae[j].item(), 3),
    )
~~~

Đoạn mã sẽ **in các số đo được sau khi chạy**; không giả định trước giá trị. Một kết quả có thể tốt hơn baseline cho kWh nhưng không tốt hơn baseline cho phút. Khi đó cần phân tích từng đầu ra thay vì chỉ so một con số loss tổng.

Baseline trung bình là mốc rất đơn giản. Với bài toán vận hành thực, nên bổ sung baseline có ý nghĩa như mô hình tuyến tính, giá trị ca gần nhất hoặc phương pháp dự báo đang được sử dụng; mục tiêu là chứng minh MLP mang lại cải thiện có thể kiểm chứng.

## 8. Ranh giới giữa hình dạng tensor và ý nghĩa dự đoán

Với đầu ra nhiều biến, lỗi shape dễ bị che giấu bởi cơ chế **broadcasting** của framework.

~~~python
# Sai nếu pred có [32, 1] còn target có [32] :
# một số phép toán sẽ broadcast thành ma trận [32, 32].
# Loss khi đó không còn so từng cặp dự đoán - nhãn tương ứng.

pred = model(batch_x)          # Dự kiến [B, 2].
target = batch_y               # Bắt buộc [B, 2].
assert pred.shape == target.shape, (pred.shape, target.shape)
loss = (pred - target).square().mean()
~~~

Nếu chỉ hồi quy **một biến**, hãy thống nhất dùng **[B, 1]** cho cả dự đoán và nhãn hoặc cùng **[B]**. Đừng tùy tiện gọi `squeeze()` vì với batch size 1, cả chiều batch cũng có thể biến mất; nếu cần bỏ chiều cuối, dùng `squeeze(-1)` và kiểm tra.

| Trường hợp | Dạng dự đoán thường dùng | Dạng nhãn tương ứng |
|---|---|---|
| Một giá trị mỗi mẫu | `[B, 1]` | `[B, 1]` |
| Hai đại lượng liên tục mỗi mẫu | `[B, 2]` | `[B, 2]` |
| Dự báo ba biến trong năm bước tương lai | `[B, 5, 3]` | `[B, 5, 3]` |
| Một phân bố tham số hóa cho một biến | Ví dụ `[B, 2]` gồm mean và log-variance | Thường `[B, 1]` cho giá trị thật; loss chuyên biệt |

**Đầu ra nhiều biến** không tự động là **dự báo nhiều bước thời gian**. Với dự báo chuỗi, phải phân biệt hai trục: **horizon** và **target dimension**. Một tensor `[B, H, M]` có nghĩa là \(H\) bước và \(M\) đại lượng mỗi bước.

## 9. Nếu một số đầu ra bị thiếu nhãn thì sao?

Không phải ví dụ nào cũng có đủ \(m\) nhãn. Có thể đo được kWh nhưng thiếu thời lượng do hỏng cảm biến. Nếu thay nhãn thiếu bằng **0 rồi tính MSE bình thường**, mô hình sẽ học một mục tiêu giả.

Giải pháp là **masked loss**: chỉ tính trên những vị trí thực sự có nhãn. Với một mini-batch đã được đưa về cùng thang đo:

\[
\mathcal L_j=
\frac{\sum_i M_{ij}(\hat y_{ij}-y_{ij})^2}
{\sum_i M_{ij}},
\]

trong đó \(M_{ij}=1\) khi nhãn hợp lệ và bằng 0 khi nhãn thiếu. Không tính \(\mathcal L_j\) cho một đầu ra nếu cả batch không có nhãn của đầu ra ấy.

~~~python
import torch

def masked_mse(pred: torch.Tensor, target: torch.Tensor) -> torch.Tensor:
    # pred và target có cùng shape [B, M]; NaN biểu diễn nhãn thiếu.
    assert pred.shape == target.shape
    valid = torch.isfinite(target)
    if not bool(valid.any()):
        raise ValueError("Batch không có nhãn hợp lệ")

    safe_target = torch.where(valid, target, torch.zeros_like(target))
    squared_error = (pred - safe_target).square()
    n_valid = valid.sum(dim=0)
    active = n_valid > 0

    # Trung bình riêng mỗi mục tiêu có ít nhất một nhãn.
    per_target = (
        (squared_error * valid).sum(dim=0)[active]
        / n_valid[active]
    )
    return per_target.mean()
~~~

Ở đây hàm giả định mọi đầu ra **đã ở thang đo thích hợp cho việc cộng loss**. Nếu nhãn gốc có NaN, bước tính trung bình/độ lệch chuẩn trên train cũng phải **bỏ qua giá trị thiếu theo từng cột**; không dùng các hàm `mean()` hay `std()` trực tiếp trên ma trận chứa NaN rồi khiến toàn bộ thống kê thành NaN.

Nếu thiếu nhãn có hệ thống (ví dụ chỉ đo điện năng ở ca bất thường), tập có nhãn có thể **không đại diện cho quần thể**. Masked loss xử lý phép tính, **không tự sửa thiên lệch chọn mẫu**. Cần báo cáo tỷ lệ nhãn thiếu theo từng biến, thiết bị, thời gian và nhóm mẫu.

## 10. Ràng buộc liên hệ giữa các đầu ra

Đôi khi nhiều giá trị cần dự đoán **không độc lập về mặt nghiệp vụ hoặc vật lý**.

- **Giới hạn đơn biến:** năng lượng, lưu lượng hoặc thời lượng phải không âm.
- **Quan hệ cộng:** tổng năng lượng phải bằng năng lượng các thành phần nếu được xác định cùng phạm vi.
- **Quan hệ thứ tự:** thời gian kết thúc không thể trước thời gian bắt đầu.
- **Quan hệ hình học:** tọa độ một đối tượng có thể phải nằm trong khung hình.

Chỉ huấn luyện một lớp Linear có \(m\) neuron **không bảo đảm** các quan hệ ấy. Nếu ràng buộc là yêu cầu cứng, có thể thiết kế đầu ra có cấu trúc, ví dụ dự đoán các thành phần không âm rồi **tính tổng như một phép toán xác định**:

~~~python
components = torch.nn.functional.softplus(raw_components)
total = components.sum(dim=-1, keepdim=True)
# Khi tổng có định nghĩa đúng bằng tổng các thành phần,
# tính total từ components giúp bảo đảm nhất quán.
~~~

Nếu ràng buộc chỉ gần đúng hoặc phép đo có sai số, một **penalty** mềm trong loss có thể phù hợp hơn, nhưng cần kiểm tra đánh đổi với độ chính xác từng đầu ra. Tránh áp dụng ràng buộc vật lý sai vì nó có thể cản mô hình học những dữ liệu hợp lệ.

Một khả năng nâng cao là mô hình dự đoán **độ không chắc chắn** thay vì chỉ giá trị điểm. Ví dụ một head trả **mean** \(\mu_j(x)\) và **log-variance** \(s_j(x)\) cho mỗi biến, rồi tối ưu negative log-likelihood dưới giả định Gaussian độc lập có dạng tỷ lệ:

\[
\mathcal L(x,y)=\frac12\sum_j
\left[s_j(x)+(y_j-\mu_j(x))^2 e^{-s_j(x)}\right]
+\text{hằng số}.
\]

Thiết kế này có thể học mức nhiễu khác nhau giữa các mục tiêu, nhưng **không mặc định mô hình hóa tương quan nhiễu giữa các đầu ra**. Cần kiểm tra giới hạn số học khi \(s_j\) quá lớn/nhỏ, hiệu chuẩn khoảng dự đoán và đánh giá trên dữ liệu độc lập. Không thay loss bằng NLL chỉ để nhận “độ tin cậy” mà chưa kiểm chứng.

## 11. Đánh giá và so sánh thí nghiệm đúng cách

**Loss huấn luyện thường tính trên nhãn đã chuẩn hóa**, còn kết quả mô hình cần được công bố bằng **đơn vị mà người dùng hiểu**:

| Biến | Metric cần báo cáo | Cách diễn giải |
|---|---|---|
| Điện năng | MAE/RMSE kWh | Sai khác giữa dự đoán và điện năng thật |
| Thời lượng | MAE/RMSE phút | Sai khác giữa dự đoán và thời lượng thật |
| Từng nhóm ca | MAE theo thiết bị, ca, tải, mùa | Kiểm tra mô hình có lệch nhóm nào không |
| Toàn bộ đầu ra | Loss chuẩn hóa, nếu cần | Phục vụ huấn luyện, không thay cho metric mỗi biến |

Nếu dùng \(R^2\), cần kiểm tra mục tiêu có **phương sai khác 0** và báo riêng từng biến. Giá trị \(R^2\) có thể âm trên test nếu mô hình kém hơn một baseline hằng số theo định nghĩa metric; không ép chỉ số về [0, 1].

**Một bảng so sánh thí nghiệm** nên giữ các yếu tố không được nghiên cứu càng nhất quán càng tốt:

| Phương án | Kiến trúc | Loss | Câu hỏi kiểm chứng |
|---|---|---|---|
| Baseline | Trung bình train, tuyến tính hoặc quy tắc nghiệp vụ | Theo baseline | Mô hình phức tạp có thật sự cần? |
| A | Một MLP 2 đầu ra | MSE trên nhãn chuẩn hóa | Chia sẻ mọi lớp có đủ tốt? |
| B | Shared trunk + hai head | MSE mỗi head, trọng số bằng nhau | Head riêng có giúp mục tiêu khó? |
| C | Hai MLP độc lập | MSE từng mục tiêu | Chia sẻ biểu diễn có gây negative transfer? |
| D | Shared trunk + head có trọng số | Loss có trọng số theo yêu cầu | Ưu tiên nghiệp vụ cải thiện metric mục tiêu nào? |

Trong cùng thí nghiệm, nên giữ **cách chia dữ liệu, mốc dự đoán, cách xử lý nhãn, định nghĩa metric** như nhau. Để đánh giá ảnh hưởng kiến trúc, cần kiểm soát hoặc công bố khác biệt về số tham số và ngân sách huấn luyện. Có thể chạy nhiều seed và báo mức dao động nếu mức khác biệt giữa các mô hình nhỏ.

### Phân tích lỗi có ý nghĩa hơn một con số trung bình

Ngoài MAE/RMSE, hãy khảo sát:

1. **Residual** \(e=\hat y-y\) theo giá trị thật và giá trị dự đoán: có xu hướng dự đoán thấp cho ca có năng lượng cao hay không?
2. **Sai số theo nhóm:** ca dài, nhiệt độ cao, tải cao, thiết bị ít gặp.
3. **Sai số theo thời gian:** drift, mùa vụ, thay đổi quy trình.
4. **Mối tương quan sai số:** hai đầu ra cùng sai trên một nhóm ca có thể chỉ ra một đặc trưng chưa được mô tả.
5. **Tính hợp lệ vật lý:** có dự đoán âm, vi phạm khoảng/quan hệ hay không?

Với dữ liệu thời gian, **không trộn tương lai vào train** rồi đánh giá trên quá khứ. Với nhiều thiết bị hoặc khách hàng, cần cân nhắc giữ nguyên **nhóm thực thể** khi thiết kế tập đánh giá cho thực thể mới.

## 12. Những lỗi triển khai phổ biến

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách xử lý |
|---|---|---|
| Model chỉ học tốt một đầu ra | Thang đo nhãn chênh lệch, loss bị mục tiêu lớn chi phối | Chuẩn hóa mỗi đầu ra từ train; quan sát per-output loss |
| Dự đoán kWh/phút bị ép từ 0 đến 1 | Dùng sigmoid cuối mà không biến đổi nhãn tương ứng | Dùng đầu ra tuyến tính hoặc thiết kế lại miền giá trị |
| Loss thấp nhưng sai số vật lý cao | Báo loss trên thang chuẩn hóa như thể là kWh/phút | Hoàn nguyên rồi tính MAE/RMSE cho từng biến |
| Val tốt nhưng test tệ | Dữ liệu thời gian trôi, quá khớp hoặc leak trong validation | Kiểm tra split, thống kê tiền xử lý, drift |
| Cả batch có một nhãn sai lệch, loss bùng tăng | Ngoại lệ, lỗi đơn vị hoặc nhãn lỗi | Kiểm tra dữ liệu, so MSE với Huber, phân tích residual |
| Kết quả có shape bất thường | Broadcasting do `[B]` và `[B, 1]` hoặc mất chiều khi squeeze | Assert shape ngay trước loss và metric |
| Một head không cải thiện | Nhãn thiếu, loss không kết nối, trọng số quá nhỏ, negative transfer | Kiểm tra grad, loss từng head và so với mô hình độc lập |
| Một số dự đoán vi phạm giới hạn | Đầu ra không có ràng buộc thích hợp | Thiết kế output hợp lý, kiểm tra trên thang nhãn đúng |
| MSE tốt nhưng người dùng không thấy lợi ích | Chọn nhãn/metric không khớp với quyết định | Kiểm tra lại hợp đồng dự đoán và chỉ số nghiệp vụ |

Không phải mọi sai số lớn đều do mô hình thiếu neuron. Dữ liệu có thể không chứa đủ thông tin tại thời điểm dự đoán, nhãn có nhiễu cao hoặc đầu ra mâu thuẫn. Bổ sung lớp không sửa được vấn đề định nghĩa dữ liệu.

## 13. Bài tập có hướng dẫn tự đối chiếu

### Bài A — Chọn shape và activation

Một mạng MLP nhận 10 đặc trưng cho mỗi mẫu, cần dự đoán ba giá trị liên tục: khối lượng sản phẩm (kg), thời gian xử lý (phút) và nhiệt độ cuối ca (°C). Có 16 mẫu trong một mini-batch.

**Yêu cầu:** xác định shape đầu vào, shape nhãn, số neuron ở lớp cuối và một lựa chọn activation cuối phù hợp nếu **tất cả nhãn đã được chuẩn hóa z-score**.

### Bài B — Vì sao phải chuẩn hóa từng đầu ra?

Một mẫu có giá trị thật và dự đoán:

| Mục tiêu | Giá trị thật | Dự đoán | Độ lệch chuẩn train |
|---|---:|---:|---:|
| Điện năng (kWh) | 12 | 13 | 2 |
| Thời lượng (phút) | 40 | 42 | 10 |

**Yêu cầu:** tính MSE trung bình của hai sai số trong **đơn vị gốc** và sau khi chia mỗi sai số cho **độ lệch chuẩn train**. Giải thích vì sao hai giá trị không nên so trực tiếp như cùng một metric vật lý.

### Bài C — Kiểm tra thiết kế học đa nhiệm

Một nhóm dự đoán đồng thời năng lượng và thời lượng bằng shared trunk + hai head. MAE của năng lượng giảm so với hai mô hình riêng, nhưng MAE thời lượng tăng; nhóm vẫn công bố “multi-task tốt hơn” vì tổng loss chuẩn hóa thấp hơn.

**Yêu cầu:** nêu những chỉ số và thí nghiệm cần bổ sung để quyết định có dùng chung mô hình hay không. Nếu thời lượng là kết quả ưu tiên của doanh nghiệp, nên đánh giá ra sao?

### Tự đối chiếu

**Bài A:** đầu vào `[16, 10]`, nhãn `[16, 3]`, lớp cuối có **3 neuron**. Với nhãn z-score, một lớp cuối **linear** là lựa chọn khởi đầu hợp lý vì nhãn chuẩn hóa có thể âm dù khối lượng thực tế không âm. Khi báo cáo kết quả phải hoàn nguyên từng cột.

**Bài B:** sai số trong đơn vị gốc là 1 kWh và 2 phút, MSE số học là \((1^2+2^2)/2=2.5\) nhưng trộn hai đơn vị. Sai số sau chuẩn hóa là 0.5 và 0.2; MSE chuẩn hóa \((0.5^2+0.2^2)/2=0.145\). Mỗi metric phục vụ một ý nghĩa khác nhau, nên đánh giá nghiệp vụ vẫn cần MAE/RMSE theo đơn vị gốc của từng biến.

**Bài C:** báo **MAE/RMSE từng đầu ra ở đơn vị gốc**, sai số theo phân khúc, độ ổn định qua nhiều seed và chi phí suy luận; so sánh shared trunk, head riêng và hai mô hình độc lập trên **cùng split**. Nếu thời lượng là ưu tiên cao, tiêu chí lựa chọn phải ưu tiên metric thời lượng và ràng buộc nghiệp vụ, có thể khảo sát điều chỉnh trọng số loss rồi kiểm tra đánh đổi trên validation. Tổng loss thấp hơn không chứng minh từng mục tiêu đều cải thiện.

## 14. Các nguyên tắc cần nhớ

- Một bài toán **hồi quy nhiều đầu ra** có \(m\) biến liên tục; lớp cuối thông thường có **m neuron** và một batch dự đoán có shape **[B, m]**.
- **Đầu ra tuyến tính** là lựa chọn mặc định linh hoạt, đặc biệt khi mục tiêu được chuẩn hóa thành cả giá trị âm và dương. Ràng buộc đầu ra chỉ nên áp dụng sau khi hiểu miền giá trị và thang đo.
- **Thang đo khác nhau cần được xử lý có chủ đích.** Chỉ fit các phép chuẩn hóa bằng thống kê train; khi đánh giá, hoàn nguyên để báo metric theo **đơn vị gốc**.
- **Một loss tổng không thay thế metric từng đầu ra.** Các đầu ra có thể hỗ trợ hoặc cản trở nhau; dùng baseline và thí nghiệm so sánh để phát hiện negative transfer.
- **Chọn mục tiêu, đơn vị quan sát, mốc dự đoán và cách chia tập đúng từ đầu.** Mô hình dù phức tạp vẫn có thể học sai nếu nhãn bị lệch hoặc đầu vào chứa thông tin của tương lai.
- **Mở rộng sang ảnh, văn bản, âm thanh, chuỗi và đồ thị:** dùng encoder phù hợp tạo biểu diễn, rồi thiết kế regression head và loss theo ý nghĩa các biến cần dự đoán.

Mạng truyền thẳng cho hồi quy cần được đánh giá bằng việc **dự đoán đúng các đại lượng liên tục mà hệ thống thực sự cần**, đúng thời điểm và đúng đơn vị. Chọn kiến trúc, chuẩn hóa và tối ưu là các quyết định có thể kiểm chứng bằng thực nghiệm khi mục tiêu và phép đo đã được xác định rõ.
