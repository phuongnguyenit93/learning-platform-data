# Cơ chế cổng và dòng bộ nhớ trong LSTM

Trong **AI_DEEP_LEARNING**, chúng ta thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu qua thực nghiệm. Với dữ liệu tuần tự, thứ tự các phần tử mang thông tin: một từ phụ thuộc vào ngữ cảnh trước đó, tín hiệu cảm biến thay đổi theo thời gian, và dự báo tại một thời điểm phải dựa trên lịch sử đã quan sát.

Mạng nơ-ron hồi quy (*Recurrent Neural Network — RNN*) xử lý chuỗi bằng cách cập nhật trạng thái qua từng bước. Tuy nhiên, RNN cơ bản có thể gặp khó khăn khi học phụ thuộc dài do gradient suy giảm hoặc bùng nổ qua nhiều bước thời gian. **Long Short-Term Memory (LSTM)** bổ sung một dòng trạng thái bộ nhớ (*cell state*) cùng các cơ chế cổng (*gates*) để điều tiết thông tin được giữ lại, ghi thêm và đưa ra trạng thái ẩn.

LSTM có ba cổng thường được nhắc đến: **forget gate** quyết định mức thông tin cũ được giữ; **input gate** điều tiết thông tin mới được ghi; **output gate** điều tiết phần bộ nhớ được biểu lộ thành hidden state. Các cổng là vector giá trị liên tục trong khoảng 0 đến 1, được học từ dữ liệu. Chúng không phải những công tắc nhị phân hay luật if/else cố định.

**Nguyên tắc:** Hãy phân biệt hai dòng trạng thái: \(c_t\) là bộ nhớ nội bộ được cập nhật qua thời gian; \(h_t\) là trạng thái ẩn được dùng làm biểu diễn đầu ra ở bước hiện tại. Các cổng điều tiết cách hai trạng thái này tương tác.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao LSTM được thiết kế để xử lý phụ thuộc dài trong chuỗi.
2. Viết và diễn giải công thức forget, input, candidate, output gate.
3. Mô tả dòng bộ nhớ từ \(c_{t-1}\) đến \(c_t\) và dòng hidden state \(h_t\).
4. Phân biệt cell state với hidden state và hiểu vai trò của từng trạng thái.
5. Đọc shape đầu vào, đầu ra và trạng thái của `nn.LSTM` trong PyTorch.
6. Xử lý chuỗi có độ dài khác nhau bằng padding, masking và packed sequences.
7. Chọn LSTM một chiều, hai chiều hoặc stateful theo mục tiêu dự đoán.
8. Nhận biết giới hạn của LSTM và các lỗi huấn luyện thường gặp.

## 1. Từ RNN cơ bản đến LSTM

RNN cơ bản cập nhật hidden state theo công thức khái quát:

\[
h_t=\phi(W_xx_t+W_hh_{t-1}+b),
\]

trong đó \(x_t\) là input tại thời điểm \(t\), \(h_{t-1}\) là trạng thái trước đó, \(W_x,W_h,b\) là tham số và \(\phi\) là hàm kích hoạt như tanh.

Trạng thái mới vừa lưu thông tin từ lịch sử, vừa làm đầu vào cho bước kế tiếp. Khi chuỗi dài, gradient truyền ngược qua nhiều phép nhân Jacobian. Nếu các hệ số hiệu dụng thường có độ lớn nhỏ hơn 1, gradient có thể giảm rất nhanh; nếu lớn hơn 1, gradient có thể tăng mạnh. Đây là hiện tượng **vanishing gradient** và **exploding gradient**.

LSTM thay một trạng thái duy nhất bằng hai trạng thái liên quan:

- **Cell state \(c_t\):** dòng bộ nhớ được cập nhật bằng một đường cộng có điều tiết.
- **Hidden state \(h_t\):** biểu diễn được đưa ra cho bước tiếp theo hoặc head dự đoán.

LSTM học các cổng để điều tiết lượng thông tin cũ, thông tin mới và phần bộ nhớ được xuất ra. Đường cập nhật cell state có dạng cộng có trọng số, giúp gradient có một con đường truyền thuận lợi hơn so với việc phải đi qua chuỗi phép biến đổi phi tuyến liên tiếp của RNN cơ bản.

## 2. Bốn thành phần trong một bước LSTM

Tại bước thời gian \(t\), LSTM nhận:

- Input hiện tại \(x_t\).
- Hidden state trước đó \(h_{t-1}\).
- Cell state trước đó \(c_{t-1}\).

Từ hai vector \(x_t\) và \(h_{t-1}\), mạng tính bốn vector cùng kích thước hidden:

1. Forget gate \(f_t\).
2. Input gate \(i_t\).
3. Candidate cell content \(\tilde c_t\).
4. Output gate \(o_t\).

Các phương trình chuẩn:

\[
\begin{aligned}
f_t&=\sigma(W_f x_t+U_fh_{t-1}+b_f),\\
i_t&=\sigma(W_i x_t+U_ih_{t-1}+b_i),\\
\tilde c_t&=\tanh(W_c x_t+U_ch_{t-1}+b_c),\\
o_t&=\sigma(W_o x_t+U_oh_{t-1}+b_o).
\end{aligned}
\]

Trong đó:

- \(\sigma(z)=1/(1+e^{-z})\) là sigmoid, cho giá trị trong khoảng \((0,1)\).
- \(\tanh(z)\) cho giá trị trong khoảng \((-1,1)\).
- \(W_\bullet\) kết nối input với cổng tương ứng.
- \(U_\bullet\) kết nối hidden state trước đó với cổng.
- \(b_\bullet\) là bias.

Các cổng thường được tính bằng phép chiếu tuyến tính kết hợp input và hidden state. Mỗi chiều hidden có thể học một quy tắc điều tiết riêng; ví dụ một chiều lưu dấu hiệu cú pháp, chiều khác theo dõi xu hướng hoặc thông tin khác của chuỗi.

### 2.1. Forget gate — giữ lại bao nhiêu bộ nhớ cũ?

\[
f_t=\sigma(W_f x_t+U_fh_{t-1}+b_f).
\]

Forget gate tạo vector \(f_t\) có các phần tử từ 0 đến 1. Cell state cũ được nhân theo từng phần tử với vector này:

\[
f_t\odot c_{t-1}.
\]

- Nếu một phần tử của \(f_t\) gần 1, thành phần tương ứng của bộ nhớ cũ được giữ lại nhiều.
- Nếu gần 0, thành phần đó bị giảm mạnh.
- Nếu nằm giữa, thông tin cũ được giữ một phần.

Đây là điều tiết liên tục, theo từng chiều của cell state. Không nên diễn giải rằng forget gate bằng 0 thì toàn bộ quá khứ bị xóa; chỉ thành phần tương ứng của vector bộ nhớ bị giảm ở bước đó.

### 2.2. Input gate — ghi thêm bao nhiêu thông tin mới?

\[
i_t=\sigma(W_i x_t+U_ih_{t-1}+b_i).
\]

Input gate điều tiết mức độ thông tin mới được ghi vào cell state. Bản thân thông tin mới được đề xuất bởi candidate:

\[
\tilde c_t=\tanh(W_c x_t+U_ch_{t-1}+b_c).
\]

Candidate có thể chứa giá trị dương hoặc âm. Input gate quyết định phần nào của candidate được thêm vào bộ nhớ:

\[
i_t\odot\tilde c_t.
\]

Input gate và candidate có vai trò khác nhau: candidate tạo **nội dung có thể ghi**, còn input gate điều tiết **mức độ ghi** nội dung đó.

### 2.3. Cell state — dòng bộ nhớ

Đây là phương trình cập nhật cốt lõi:

\[
\boxed{
c_t=f_t\odot c_{t-1}+i_t\odot\tilde c_t.
}
\]

Cell state mới là tổng của hai phần:

- Phần bộ nhớ cũ còn được giữ lại.
- Phần nội dung mới được ghi thêm.

Phép cộng này tạo một đường truyền thông tin trực tiếp hơn qua thời gian. LSTM có thể học giữ một tín hiệu qua nhiều bước khi forget gate phù hợp gần 1 và input gate không ghi đè quá mạnh. Tuy vậy, LSTM **không bảo đảm** mọi thông tin sẽ được giữ vô hạn: các cổng vẫn có thể quên, cell state có thể bị thay đổi và việc tối ưu vẫn có thể khó khăn trên chuỗi rất dài.

### 2.4. Output gate — biểu lộ bộ nhớ thành hidden state

Output gate được tính:

\[
o_t=\sigma(W_o x_t+U_oh_{t-1}+b_o).
\]

Hidden state mới:

\[
\boxed{
h_t=o_t\odot\tanh(c_t).
}
\]

LSTM không đưa nguyên cell state ra ngoài. Nó biến đổi \(c_t\) qua tanh rồi dùng output gate điều tiết phần được biểu lộ thành \(h_t\). Hidden state được dùng làm:

- Input hồi quy cho các cổng ở bước kế tiếp.
- Đặc trưng cho dự đoán tại bước \(t\).
- Đầu vào cho lớp tiếp theo trong mạng LSTM nhiều tầng.

Cell state và hidden state có cùng hidden dimension trong LSTM chuẩn, nhưng mang chức năng khác nhau.

## 3. Sơ đồ dòng thông tin và bộ nhớ

Sơ đồ dưới đây tóm tắt cách thông tin đi qua một bước LSTM:

```mermaid
flowchart LR
    X["Input x_t"] --> G["Tính bốn vector cổng"]
    HP["Hidden h_(t-1)"] --> G
    CP["Cell c_(t-1)"] --> F["Nhân forget gate f_t"]
    G --> F
    G --> I["Input gate i_t"]
    G --> CAND["Candidate c~_t"]
    I --> ADD["Cộng hai dòng bộ nhớ"]
    CAND --> ADD
    F --> ADD
    ADD --> CT["Cell state c_t"]
    G --> O["Output gate o_t"]
    CT --> TANH["tanh(c_t)"]
    TANH --> MUL["Nhân output gate"]
    O --> MUL
    MUL --> HT["Hidden state h_t"]
    CT --> NEXTC["Bước t+1: c_(t+1)"]
    HT --> NEXTG["Bước t+1: tính cổng"]
```

Có thể đọc luồng theo thứ tự:

1. \(x_t\) và \(h_{t-1}\) tạo ra các cổng và candidate.
2. \(f_t\) điều tiết \(c_{t-1}\).
3. \(i_t\) điều tiết candidate \(\tilde c_t\).
4. Hai phần được cộng thành \(c_t\).
5. \(o_t\) điều tiết \(\tanh(c_t)\) để tạo \(h_t\).
6. Cặp \((h_t,c_t)\) được chuyển sang bước tiếp theo.

### 3.1. Bảng ghi nhớ vai trò

| Thành phần | Công thức chính | Câu hỏi mà nó điều tiết |
|---|---|---|
| Forget gate \(f_t\) | \(\sigma(W_fx_t+U_fh_{t-1}+b_f)\) | Giữ lại bao nhiêu cell state cũ? |
| Input gate \(i_t\) | \(\sigma(W_ix_t+U_ih_{t-1}+b_i)\) | Ghi bao nhiêu nội dung mới? |
| Candidate \(\tilde c_t\) | \(\tanh(W_cx_t+U_ch_{t-1}+b_c)\) | Nội dung mới đề xuất là gì? |
| Cell state \(c_t\) | \(f_t\odot c_{t-1}+i_t\odot\tilde c_t\) | Bộ nhớ nội bộ sau cập nhật là gì? |
| Output gate \(o_t\) | \(\sigma(W_ox_t+U_oh_{t-1}+b_o)\) | Bao nhiêu bộ nhớ được biểu lộ? |
| Hidden state \(h_t\) | \(o_t\odot\tanh(c_t)\) | Biểu diễn được xuất ra ở bước này là gì? |

## 4. Ví dụ số: một chiều bộ nhớ qua một bước cập nhật

Để hiểu phép cập nhật, xét một chiều cell state (các vector thực tế có nhiều chiều). Giả sử tại bước trước:

\[
c_{t-1}=0{,}8.
\]

Tại bước \(t\), mạng tạo ra:

\[
f_t=0{,}75,\qquad i_t=0{,}40,\qquad
\tilde c_t=0{,}50.
\]

Cell state mới:

\[
\begin{aligned}
c_t
&=f_tc_{t-1}+i_t\tilde c_t\\
&=0{,}75(0{,}8)+0{,}40(0{,}5)\\
&=0{,}60+0{,}20\\
&=0{,}80.
\end{aligned}
\]

Ở ví dụ này, phần bộ nhớ cũ đóng góp 0,60 và phần nội dung mới đóng góp 0,20. Giá trị cell state vẫn là 0,80, nhưng thành phần tạo nên nó đã thay đổi.

Giả sử output gate là \(o_t=0{,}6\), hidden state:

\[
h_t=0{,}6\tanh(0{,}8)\approx0{,}399.
\]

Như vậy, cell state 0,8 không được xuất nguyên vẹn; output gate chỉ biểu lộ một phần qua tanh.

### 4.1. Quan sát tác động của forget gate

Giữ \(c_{t-1}=0{,}8\), \(i_t\tilde c_t=0{,}2\):

| Forget gate | Phần bộ nhớ cũ | Phần mới | Cell state mới |
|---:|---:|---:|---:|
| 0,0 | 0,00 | 0,20 | 0,20 |
| 0,5 | 0,40 | 0,20 | 0,60 |
| 0,75 | 0,60 | 0,20 | 0,80 |
| 1,0 | 0,80 | 0,20 | 1,00 |

Bảng chỉ minh họa phép toán với các giá trị cổng đã cho. Trong mô hình thật, các giá trị cổng được học từ \(x_t\), \(h_{t-1}\) và tham số mạng, không được người lập trình đặt cố định cho từng bước.

## 5. Vì sao cell state giúp truyền gradient?

Điểm quan trọng của LSTM là cập nhật cell state theo đường cộng:

\[
c_t=f_t\odot c_{t-1}+i_t\odot\tilde c_t.
\]

Nếu tạm xét đường trực tiếp qua cell state và giữ các cổng cố định, đạo hàm theo thành phần tương ứng của cell state trước là:

\[
\left.\frac{\partial c_t}{\partial c_{t-1}}\right|_{\text{direct}}
=f_t.
\]

Qua nhiều bước, đóng góp gradient theo đường trực tiếp có dạng tích các forget gate:

\[
\prod_{k=t-m+1}^{t}f_k.
\]

Nếu các giá trị forget gate gần 1, đường truyền này có thể duy trì gradient tốt hơn so với việc liên tục nhân qua các ma trận hồi quy và đạo hàm phi tuyến trong RNN cơ bản.

Tuy nhiên, biểu thức trên chỉ mô tả **đường trực tiếp của cell state**. Trong LSTM đầy đủ, các cổng và candidate còn phụ thuộc \(h_{t-1}\), nên gradient thực tế có thêm các nhánh phụ thuộc. LSTM giảm một nguồn khó khăn của RNN cơ bản chứ không loại bỏ hoàn toàn vanishing/exploding gradients.

### 5.1. Forget gate gần 1 không có nghĩa phải luôn giữ mọi thứ

Nếu forget gate luôn bằng 1 và input gate liên tục ghi thêm, cell state có thể tích lũy giá trị không mong muốn. Mô hình cần học khi nào nên duy trì, khi nào nên cập nhật và khi nào nên giảm thông tin cũ. Việc học này phụ thuộc dữ liệu, khởi tạo, tối ưu và độ dài chuỗi.

### 5.2. Gradient clipping

LSTM vẫn có thể gặp exploding gradients, đặc biệt với chuỗi dài hoặc learning rate không phù hợp. Gradient clipping giới hạn norm của gradient trước optimizer step:

```python
import torch

loss.backward()
torch.nn.utils.clip_grad_norm_(
    model.parameters(),
    max_norm=1.0,
)
optimizer.step()
```

`max_norm=1.0` chỉ là giá trị minh họa. Cần theo dõi gradient norm và validation để chọn ngưỡng phù hợp. Clipping giúp kiểm soát gradient quá lớn; nó không sửa lỗi dữ liệu, learning rate quá cao hoặc kiến trúc không phù hợp.

## 6. LSTM trong PyTorch: quy ước input và output

PyTorch cung cấp `torch.nn.LSTM`. Với `batch_first=True`, input có shape:

\[
x\in\mathbb{R}^{B\times T\times F},
\]

trong đó \(B\) là batch size, \(T\) là số bước thời gian và \(F\) là số đặc trưng mỗi bước.

Với LSTM một chiều, một tầng:

- `output`: `(B, T, H)` khi `batch_first=True`.
- `h_n`: `(1, B, H)`.
- `c_n`: `(1, B, H)`.

Trong đó \(H\) là `hidden_size`.

Với `num_layers=L` và `bidirectional=True`, số hướng \(D=2\), trạng thái cuối có shape:

\[
(L\times D,\ B,\ H).
\]

Output theo thời gian có shape `(B, T, D*H)` khi `batch_first=True`. `batch_first` chỉ đổi thứ tự hai trục đầu của input/output theo thời gian; **không đổi shape của `h_n` và `c_n`**.

### 6.1. Ví dụ LSTM sequence-to-sequence

```python
import torch
from torch import nn

batch_size = 8
seq_len = 20
input_size = 12
hidden_size = 32

x = torch.randn(batch_size, seq_len, input_size)
lstm = nn.LSTM(
    input_size=input_size,
    hidden_size=hidden_size,
    num_layers=1,
    batch_first=True,
)

output, (h_n, c_n) = lstm(x)

print(output.shape)  # (8, 20, 32)
print(h_n.shape)     # (1, 8, 32)
print(c_n.shape)     # (1, 8, 32)
```

`output[:, t, :]` là hidden state của mọi mẫu tại bước \(t\). `h_n` chứa hidden state cuối cùng theo từng layer và hướng. `c_n` chứa cell state cuối cùng theo từng layer và hướng.

### 6.2. Sequence-to-one: phân loại toàn chuỗi

Với một nhãn cho mỗi chuỗi, có thể dùng hidden state cuối của layer cuối:

```python
import torch
from torch import nn

class LSTMClassifier(nn.Module):
    def __init__(self, input_size, hidden_size, num_classes):
        super().__init__()
        self.lstm = nn.LSTM(
            input_size=input_size,
            hidden_size=hidden_size,
            batch_first=True,
        )
        self.head = nn.Linear(hidden_size, num_classes)

    def forward(self, x):
        _, (h_n, _) = self.lstm(x)
        final_hidden = h_n[-1]  # (B, hidden_size)
        return self.head(final_hidden)

x = torch.randn(16, 50, 10)
model = LSTMClassifier(
    input_size=10,
    hidden_size=64,
    num_classes=4,
)
logits = model(x)
assert logits.shape == (16, 4)
```

Ví dụ giả định mọi chuỗi có cùng độ dài 50. Với chuỗi có độ dài khác nhau, không thể mặc định hidden state sau padding là trạng thái cuối hợp lệ; cần packed sequence hoặc lấy đúng vị trí cuối theo length.

### 6.3. Bidirectional LSTM

Bidirectional LSTM chạy một LSTM theo chiều xuôi và một LSTM theo chiều ngược. Hai hidden representation được ghép ở mỗi vị trí. Nó phù hợp khi dự đoán một chuỗi đã có đầy đủ hai phía ngữ cảnh, ví dụ gán nhãn chuỗi văn bản offline.

Không dùng bidirectional LSTM cho dự báo online hoặc autoregressive nếu chiều ngược nhìn thấy dữ liệu tương lai mà tại thời điểm dự đoán chưa có. Trong bài toán đó, dùng LSTM một chiều hoặc kiến trúc causal.

Ví dụ lấy hidden cuối của hai hướng:

```python
import torch
from torch import nn

lstm = nn.LSTM(
    input_size=10,
    hidden_size=32,
    num_layers=2,
    batch_first=True,
    bidirectional=True,
)
x = torch.randn(8, 40, 10)
output, (h_n, c_n) = lstm(x)

# h_n: (num_layers * directions, B, H) = (4, 8, 32)
# Hai hướng ở layer cuối là hai phần tử cuối của trục đầu.
forward_final = h_n[-2]
backward_final = h_n[-1]
sequence_embedding = torch.cat(
    [forward_final, backward_final], dim=-1
)
assert sequence_embedding.shape == (8, 64)
```

## 7. Cài đặt một LSTM cell bằng các phép toán cơ bản

Để nhìn rõ cơ chế cổng, ta có thể tự cài đặt một cell. Ví dụ dưới đây ghép bốn phép chiếu thành một phép tuyến tính lớn rồi chia kết quả thành bốn phần theo thứ tự **input, forget, candidate, output**:

```python
import torch
from torch import nn

class SimpleLSTMCell(nn.Module):
    def __init__(self, input_size, hidden_size):
        super().__init__()
        self.hidden_size = hidden_size
        self.x_proj = nn.Linear(input_size, 4 * hidden_size)
        self.h_proj = nn.Linear(
            hidden_size, 4 * hidden_size, bias=False
        )

    def forward(self, x_t, state):
        h_prev, c_prev = state
        gates = self.x_proj(x_t) + self.h_proj(h_prev)
        i_pre, f_pre, g_pre, o_pre = gates.chunk(4, dim=-1)

        i_t = torch.sigmoid(i_pre)
        f_t = torch.sigmoid(f_pre)
        g_t = torch.tanh(g_pre)
        o_t = torch.sigmoid(o_pre)

        c_t = f_t * c_prev + i_t * g_t
        h_t = o_t * torch.tanh(c_t)
        return h_t, c_t

batch_size = 5
input_size = 7
hidden_size = 11
x_t = torch.randn(batch_size, input_size)
h_prev = torch.zeros(batch_size, hidden_size)
c_prev = torch.zeros(batch_size, hidden_size)

cell = SimpleLSTMCell(input_size, hidden_size)
h_t, c_t = cell(x_t, (h_prev, c_prev))
assert h_t.shape == (batch_size, hidden_size)
assert c_t.shape == (batch_size, hidden_size)
```

Đây là cell minh họa phương trình LSTM chuẩn với bias ở phép chiếu input. Cách khởi tạo, tham số bias và chi tiết tối ưu có thể khác `nn.LSTM`; không so trực tiếp trọng số giữa hai implementation nếu chưa ánh xạ đúng gate order và bias.

### 7.1. Gate order trong PyTorch

Trong tham số của `nn.LSTM`, bốn khối gate được lưu theo thứ tự **i, f, g, o**:

- `i`: input gate.
- `f`: forget gate.
- `g`: cell candidate.
- `o`: output gate.

Các tên thường gặp trong state dict là `weight_ih_l0`, `weight_hh_l0`, `bias_ih_l0` và `bias_hh_l0` cho layer 0. Kích thước trọng số thường có trục đầu bằng \(4H\). Khi tự chuyển trọng số giữa framework hoặc viết cell tương đương, cần kiểm tra đúng thứ tự bốn khối.

## 8. Khởi tạo, bias forget gate và dropout

### 8.1. Forget gate bias

Một số cấu hình khởi tạo đặt bias forget gate dương, chẳng hạn +1, để ban đầu mạng có xu hướng giữ một phần cell state cũ. Đây là một lựa chọn khởi tạo thường dùng trong một số thực nghiệm, không phải yêu cầu bắt buộc hay bảo đảm hiệu năng.

Với `nn.LSTM`, PyTorch có hai vector bias `bias_ih` và `bias_hh` được cộng trong phép tính. Gate order là `i, f, g, o`, nên nếu muốn đặt tổng bias forget gate bằng +1, cần tránh vô tình cộng +1 vào cả hai vector.

```python
import torch
from torch import nn

lstm = nn.LSTM(input_size=10, hidden_size=32, batch_first=True)

with torch.no_grad():
    hidden_size = lstm.hidden_size
    # Gate order PyTorch: input, forget, cell, output.
    lstm.bias_ih_l0[hidden_size:2 * hidden_size].fill_(1.0)
    lstm.bias_hh_l0[hidden_size:2 * hidden_size].zero_()
```

Ví dụ trên chỉ minh họa layer 0, một chiều. Với nhiều layer hoặc bidirectional, cần áp dụng đúng cho từng tensor bias tương ứng.

### 8.2. Dropout trong nn.LSTM

Tham số `dropout` của `nn.LSTM` áp dụng dropout lên đầu ra giữa các layer LSTM xếp chồng, ngoại trừ layer cuối. Vì vậy:

- Với `num_layers=1`, đặt `dropout>0` không tạo dropout giữa các recurrent layers vì không có tầng trung gian.
- Dropout này không đồng nghĩa với dropout được đặt trên mọi recurrent connection bên trong cell.
- Có thể dùng dropout ở input, output hoặc giữa các layer theo thiết kế riêng; cần phân biệt các vị trí đó.

```python
from torch import nn

lstm = nn.LSTM(
    input_size=20,
    hidden_size=64,
    num_layers=3,
    dropout=0.2,
    batch_first=True,
)
```

## 9. Chuỗi có độ dài khác nhau: padding và packed sequences

Trong cùng một batch, chuỗi thường có độ dài khác nhau. Một cách phổ biến là padding chuỗi ngắn bằng giá trị 0 để tạo tensor chữ nhật. Nhưng nếu đưa tensor đã padding trực tiếp vào LSTM, các bước padding vẫn được xử lý như input; hidden/cell state có thể tiếp tục thay đổi sau phần dữ liệu thật.

Có hai cách phổ biến:

1. Dùng mask và chỉ lấy trạng thái tại vị trí cuối hợp lệ; phù hợp khi cấu trúc model và loss được xử lý cẩn thận.
2. Dùng `pack_padded_sequence` để LSTM chỉ xử lý số bước hợp lệ của từng chuỗi.

### 9.1. Packed sequence

```python
import torch
from torch import nn
from torch.nn.utils.rnn import (
    pack_padded_sequence,
    pad_packed_sequence,
)

# Batch có 3 chuỗi, đã pad tới độ dài tối đa 5.
x = torch.randn(3, 5, 4)
lengths = torch.tensor([5, 3, 2])

lstm = nn.LSTM(
    input_size=4,
    hidden_size=8,
    batch_first=True,
)

packed = pack_padded_sequence(
    x,
    lengths.cpu(),
    batch_first=True,
    enforce_sorted=False,
)
packed_output, (h_n, c_n) = lstm(packed)

output, output_lengths = pad_packed_sequence(
    packed_output,
    batch_first=True,
    total_length=x.size(1),
)

print(output.shape)         # (3, 5, 8)
print(output_lengths)       # tensor([5, 3, 2])
print(h_n.shape, c_n.shape) # (1, 3, 8), (1, 3, 8)
```

`lengths` phải phản ánh số bước hợp lệ của từng chuỗi, không bao gồm padding. Khi `enforce_sorted=False`, PyTorch xử lý thứ tự nội bộ và trả output theo thứ tự batch ban đầu. Nếu tự sắp xếp dữ liệu, cần giữ mapping để khôi phục thứ tự nhãn.

### 9.2. Mask loss khi dự đoán theo từng bước

Nếu head dự đoán tại mọi bước, không tính loss trên vị trí padding. Ví dụ với regression:

```python
import torch

# predictions, targets: (B, T, D)
predictions = torch.randn(3, 5, 2)
targets = torch.randn(3, 5, 2)
lengths = torch.tensor([5, 3, 2])

time = torch.arange(predictions.size(1)).unsqueeze(0)
mask = time < lengths.unsqueeze(1)  # (B, T)
mask = mask.unsqueeze(-1).expand_as(predictions)

element_loss = (predictions - targets).square()
loss = element_loss[mask].mean()
```

Trong phân loại token, có thể dùng ignore index hoặc mask tương ứng. Hãy chắc chắn rằng mẫu số loss là số phần tử hợp lệ; nếu lấy trung bình trên cả tensor đã padding, các chuỗi ngắn sẽ bị tính sai trọng số.

## 10. Stateful LSTM và truncated backpropagation through time

### 10.1. Stateful processing

LSTM có thể tiếp tục xử lý một chuỗi qua nhiều chunk bằng cách truyền cặp trạng thái \((h,c)\) từ chunk trước sang chunk sau. Điều này hữu ích khi chuỗi quá dài để xử lý một lần hoặc dữ liệu streaming.

Quy tắc quan trọng:

- Chỉ truyền trạng thái sang chunk kế tiếp nếu chunk đó thuộc **cùng một chuỗi logic** và thứ tự thời gian liên tục.
- Reset trạng thái khi bắt đầu chuỗi độc lập mới.
- Không truyền state của một mẫu sang mẫu khác chỉ vì chúng nằm ở cùng vị trí batch.
- Nếu batch được shuffle giữa các chunk, cần giữ mapping sequence ID chính xác hoặc không dùng stateful batching.

### 10.2. Truncated BPTT

Backpropagation through time (BPTT) tính gradient qua các bước thời gian. Với chuỗi rất dài, giữ toàn bộ computation graph gây tốn bộ nhớ. **Truncated BPTT** chia chuỗi thành các chunk; trạng thái số học được chuyển tiếp, nhưng graph được tách bằng `detach()` để gradient không đi ngược qua ranh giới chunk.

```python
import torch
from torch import nn

input_size = 6
hidden_size = 16
model = nn.LSTM(
    input_size=input_size,
    hidden_size=hidden_size,
    batch_first=True,
)
head = nn.Linear(hidden_size, 1)
optimizer = torch.optim.AdamW(
    list(model.parameters()) + list(head.parameters()),
    lr=1e-3,
)

# Ví dụ một chuỗi dài đã chia thành các chunk liên tiếp.
hidden = None
for x_chunk, y_chunk in stream_chunks:
    optimizer.zero_grad(set_to_none=True)
    output, hidden = model(x_chunk, hidden)
    prediction = head(output)
    loss = nn.functional.mse_loss(prediction, y_chunk)
    loss.backward()
    torch.nn.utils.clip_grad_norm_(
        list(model.parameters()) + list(head.parameters()),
        max_norm=1.0,
    )
    optimizer.step()

    # Giữ giá trị state cho chunk sau nhưng cắt graph cũ.
    hidden = tuple(state.detach() for state in hidden)
```

`stream_chunks` là iterable do pipeline dữ liệu cung cấp, trong đó mỗi chunk nối tiếp chunk trước của cùng các sequence trong batch. Nếu batch đổi sequence ID giữa các chunk, phải reset/ghép lại state theo ID trước khi truyền. Ví dụ cũng giả định optimizer step theo từng chunk; đây là một lựa chọn huấn luyện cần được ghi rõ vì nó khác với tính gradient trên toàn chuỗi rồi mới update.

## 11. LSTM một chiều, hai chiều và lựa chọn theo nhiệm vụ

| Tình huống | Kiến trúc thường phù hợp | Lý do |
|---|---|---|
| Dự báo giá trị tương lai | Unidirectional LSTM | Chỉ dùng lịch sử đã quan sát |
| Phân loại chuỗi hoàn chỉnh | Unidirectional hoặc bidirectional | Có thể dùng toàn bộ chuỗi đã có |
| Gán nhãn từng token trong văn bản offline | Bidirectional LSTM | Mỗi vị trí có thể dùng ngữ cảnh trái và phải |
| Nhận dạng sự kiện streaming | Unidirectional LSTM | Không nhìn dữ liệu tương lai |
| Chuỗi rất dài, cần mở rộng context | LSTM nhiều tầng/dilation kết hợp hoặc so Transformer/TCN | LSTM có giới hạn tính tuần tự và bộ nhớ |
| Nhiều biến cảm biến | LSTM với input vector nhiều feature | Mỗi bước nhận nhiều kênh đặc trưng |

### 11.1. Âm thanh và chuỗi thời gian

Với waveform hoặc feature âm thanh theo frame, LSTM có thể học sự thay đổi theo thời gian. Nếu tác vụ streaming, dùng một chiều và chỉ cập nhật state với frame mới. Nếu phân loại một đoạn âm thanh đã thu xong, bidirectional có thể khai thác cả ngữ cảnh trước và sau.

Với chuỗi cảm biến đa biến, input mỗi bước có thể là vector gồm nhiệt độ, áp suất, tốc độ và dòng điện. Cần chuẩn hóa từng feature dựa trên train, xử lý missing values và chia dữ liệu theo thiết bị/phiên/thời gian nếu mục tiêu là tổng quát hóa sang đơn vị mới.

### 11.2. Văn bản

LSTM có thể được dùng trong language modeling, sequence tagging, phân loại câu hoặc encoder–decoder. Bidirectional LSTM hữu ích cho tagging offline; mô hình sinh văn bản autoregressive phải dùng một chiều để không nhìn token tương lai.

### 11.3. Đồ thị và chuỗi sự kiện

LSTM không tự khai thác cấu trúc cạnh của graph. Nếu dữ liệu là chuỗi sự kiện của node hoặc graph, có thể dùng GNN để tạo embedding tại từng thời điểm rồi đưa chuỗi embedding vào LSTM. Khi đó cần tách rõ:

- GNN mã hóa quan hệ không gian/cấu trúc.
- LSTM mã hóa diễn tiến theo thời gian.

Không nên biến node ID hoặc thứ tự lưu dữ liệu thành trục thời gian nếu thứ tự đó không mang ý nghĩa.

## 12. LSTM so với GRU và RNN cơ bản

| Đặc điểm | RNN cơ bản | LSTM | GRU |
|---|---|---|---|
| Trạng thái | Hidden state | Hidden + cell state | Hidden state |
| Cổng | Không có gate chuẩn | Forget, input, output | Update và reset |
| Cơ chế bộ nhớ | Cập nhật hidden trực tiếp | Đường cell state có điều tiết | Điều tiết cập nhật hidden |
| Tham số | Ít nhất trong ba loại | Thường nhiều hơn GRU | Thường ít hơn LSTM |
| Khả năng giữ phụ thuộc dài | Có thể khó học | Được thiết kế để cải thiện | Cũng cải thiện so với vanilla RNN |
| Tốc độ/chi phí | Thường đơn giản | Có thể tốn hơn | Có thể nhẹ hơn LSTM |

LSTM có nhiều cổng và cell state riêng, cho phép điều tiết tách biệt hơn giữa giữ, ghi và xuất bộ nhớ. GRU gộp một số cơ chế nên thường ít tham số hơn. Không thể kết luận LSTM luôn chính xác hơn GRU; cần so sánh trên cùng dữ liệu, split, compute budget và metric.

## 13. Các giới hạn và lỗi thường gặp

| Lỗi hoặc giới hạn | Hệ quả | Cách kiểm tra/sửa |
|---|---|---|
| Nhầm cell state \(c_t\) với hidden state \(h_t\) | Dùng sai tensor cho head hoặc state carry | Ghi rõ tuple `(h, c)` trong code |
| Nhầm gate order khi tự cài đặt | Trọng số bị ánh xạ sai | Kiểm tra thứ tự i, f, g, o |
| Dùng bidirectional cho dự báo tương lai | Leakage từ tương lai | Dùng unidirectional/causal protocol |
| Đưa padding vào LSTM mà không pack/mask | Trạng thái cuối bị ảnh hưởng bởi padding | Dùng packed sequence hoặc lấy đúng valid index |
| Tính loss trên padding | Metric/loss bị sai trọng số | Mask hoặc ignore index |
| Truyền state qua hai sequence khác nhau | Rò rỉ thông tin giữa mẫu | Reset state theo sequence ID |
| Shuffle chunk khi đang stateful | Mất thứ tự thời gian | Giữ chunk liên tục và mapping ID |
| Không detach state khi TBPTT | Graph phình qua nhiều chunk | Detach hidden và cell state sau chunk |
| Gradient bùng nổ | Loss/weight không ổn định | Theo dõi norm, clipping và điều chỉnh LR |
| LSTM quá lớn cho dữ liệu ít | Overfitting | Giảm hidden size/layers, regularize và tăng dữ liệu độc lập |
| Chuỗi rất dài | Tính toán tuần tự và gradient dài hạn vẫn khó | Thử TCN, attention/Transformer hoặc kiến trúc kết hợp |
| Dropout trong LSTM một tầng | Nghĩ rằng đã có dropout giữa tầng | `nn.LSTM(dropout=...)` chỉ có tác dụng giữa các recurrent layers |

## 14. Quy trình xây dựng mô hình LSTM

1. **Xác định nhiệm vụ:** sequence-to-one, sequence-to-sequence, tagging hay forecasting.
2. **Định nghĩa trục dữ liệu:** batch, time, feature; xác định đơn vị mỗi bước.
3. **Chia dữ liệu hợp lệ:** theo thời gian, người dùng, thiết bị, bệnh nhân hoặc sequence ID tùy mục tiêu.
4. **Tiền xử lý:** chuẩn hóa theo train, xử lý missing/padding và tạo length/mask.
5. **Chọn baseline:** RNN/GRU/LSTM nhỏ hoặc mô hình đơn giản phù hợp.
6. **Chọn chiều LSTM:** một chiều cho streaming/forecasting; hai chiều khi toàn chuỗi đã có.
7. **Chọn hidden size/layers:** bắt đầu nhỏ và tăng có kiểm soát theo validation.
8. **Huấn luyện:** theo dõi loss, gradient norm, clipping, dropout và learning rate.
9. **Chọn checkpoint:** dùng validation metric; không dùng test để chọn epoch.
10. **Đánh giá:** báo metric theo nhóm/horizon, độ trễ, memory và giới hạn.

### 14.1. Các chỉ số cần ghi

- Loss/metric chính theo nhiệm vụ (cross-entropy, MAE/RMSE, F1, WER/CER...).
- Độ dài chuỗi trung vị, phân vị 90/95 và cách padding/batching.
- Hidden size, số layer, số hướng và dropout.
- Số tham số, thời gian train, peak memory và latency mỗi bước hoặc mỗi chuỗi.
- Số seed và biến động kết quả.
- Cách reset/carry state, có dùng TBPTT hay không.

## 15. Bài tập tự luyện

**Câu 1.** Nêu chức năng của forget gate, input gate, candidate cell content và output gate. Thành phần nào trực tiếp tạo nội dung mới được đề xuất để ghi vào cell state?

**Câu 2.** Cho \(c_{t-1}=0{,}8\), \(f_t=0{,}75\), \(i_t=0{,}4\), \(\tilde c_t=0{,}5\). Tính \(c_t\). Nếu \(o_t=0{,}6\), tính gần đúng \(h_t\).

**Câu 3.** Vì sao cell state có đường cập nhật dạng cộng giúp gradient truyền qua nhiều bước thuận lợi hơn? Vì sao không thể nói LSTM loại bỏ hoàn toàn vanishing gradient?

**Câu 4.** Một `nn.LSTM` có `batch_first=True`, `num_layers=2`, `bidirectional=True`, `hidden_size=32`, input `(B,T,F)=(8,50,10)`. Tính shape của `output`, `h_n` và `c_n`.

**Câu 5.** Vì sao bidirectional LSTM không phù hợp cho dự báo online tại thời điểm \(t\) nếu chiều ngược dùng các quan sát tương lai?

**Câu 6.** Ba chuỗi có length `[5,3,2]` được padding tới 5 bước. Nếu không dùng packed sequence, tại sao lấy `output[:, -1, :]` cho cả batch có thể sai?

**Câu 7.** Trong PyTorch, `dropout=0.3` ở `nn.LSTM(num_layers=1)` có tác dụng dropout giữa các recurrent layers không? Giải thích.

**Câu 8.** Khi xử lý một chuỗi streaming qua các chunk, khi nào cần truyền hidden/cell state sang chunk kế tiếp và khi nào cần reset?

**Câu 9.** TBPTT dùng `detach()` trên hidden và cell state sau mỗi chunk để làm gì? Việc này ảnh hưởng phạm vi gradient như thế nào?

**Câu 10.** So sánh LSTM và GRU về số trạng thái/cổng, chi phí và cách lựa chọn trong thực nghiệm.

### Đáp án tự đối chiếu

1. Forget gate điều tiết phần bộ nhớ cũ giữ lại; input gate điều tiết mức ghi; candidate tạo nội dung mới; output gate điều tiết phần cell state được biểu lộ. Candidate cell content là nội dung mới được đề xuất.
2. \(c_t=0{,}75(0{,}8)+0{,}4(0{,}5)=0{,}8\). \(h_t=0{,}6\tanh(0{,}8)\approx0{,}399\).
3. Đường trực tiếp có đạo hàm theo cell state trước tỷ lệ với forget gate; khi gate gần 1, gradient có thể duy trì tốt hơn. Gradient thực tế còn đi qua các nhánh cổng phụ thuộc hidden state, nên LSTM vẫn có thể gặp vanishing/exploding gradients.
4. Số hướng \(D=2\). `output`: `(8,50,64)`; `h_n`: `(4,8,32)`; `c_n`: `(4,8,32)`.
5. Chiều ngược sử dụng thông tin sau thời điểm dự đoán, tạo leakage so với môi trường online. Dùng unidirectional LSTM cho dự báo causal.
6. Với chuỗi ngắn, vị trí thứ 5 là padding; output ở đó đã xử lý padding và không phải hidden state cuối của dữ liệu thật. Dùng packed sequence hoặc lấy output tại `length-1` theo từng mẫu.
7. Không. PyTorch áp dụng dropout giữa các layer LSTM, ngoại trừ layer cuối. Một layer không có kết nối giữa hai recurrent layers để áp dụng dropout đó.
8. Truyền state nếu chunk sau nối tiếp cùng sequence theo thời gian; reset khi bắt đầu sequence độc lập mới hoặc khi sequence ID trong batch thay đổi.
9. `detach()` giữ giá trị state cho forward tiếp theo nhưng cắt computation graph cũ. Gradient chỉ lan truyền trong phạm vi chunk hiện tại (hoặc đoạn được giữ graph), giúp giới hạn bộ nhớ và thời gian BPTT.
10. LSTM có cell state và ba gate chính (forget/input/output cùng candidate); GRU chỉ có hidden state với update/reset gates và thường ít tham số hơn. Lựa chọn bằng benchmark cùng split, ngân sách và metric, không mặc định loại nào luôn tốt hơn.

## Ghi nhớ

- LSTM giữ hai trạng thái: **cell state \(c_t\)** cho dòng bộ nhớ và **hidden state \(h_t\)** cho biểu diễn được xuất ra.
- **Forget gate** điều tiết bộ nhớ cũ; **input gate** điều tiết lượng ghi; **candidate** tạo nội dung mới; **output gate** điều tiết phần bộ nhớ được biểu lộ.
- Phương trình cập nhật cốt lõi là \(c_t=f_t\odot c_{t-1}+i_t\odot\tilde c_t\); hidden state là \(h_t=o_t\odot\tanh(c_t)\).
- Đường cell state dạng cộng tạo con đường gradient thuận lợi hơn, nhưng LSTM không loại bỏ hoàn toàn vanishing/exploding gradients.
- Trong PyTorch, input với `batch_first=True` có shape `(B,T,F)`; `h_n` và `c_n` có shape `(layers × directions,B,H)`.
- Chuỗi biến độ dài cần packed sequence hoặc masking đúng; không tính loss trên padding.
- Chỉ carry state giữa các chunk thuộc cùng sequence; dùng `detach()` trong TBPTT để cắt graph tại ranh giới đã chọn.
- Bidirectional LSTM phù hợp khi toàn chuỗi đã có, không phù hợp cho dự báo online nếu chiều ngược nhìn thấy tương lai.
- So sánh LSTM với GRU/TCN/Transformer bằng thực nghiệm, tính cả chất lượng, chi phí và độ trễ.

Cơ chế cổng và dòng bộ nhớ là phần cốt lõi giúp LSTM điều tiết thông tin theo thời gian. Khi hiểu rõ \(f_t\), \(i_t\), \(\tilde c_t\), \(o_t\), \(c_t\) và \(h_t\), người học có thể đọc đúng trạng thái trong PyTorch, thiết kế batching cho chuỗi biến độ dài và lựa chọn LSTM phù hợp với bài toán tuần tự trong **AI_DEEP_LEARNING**.
