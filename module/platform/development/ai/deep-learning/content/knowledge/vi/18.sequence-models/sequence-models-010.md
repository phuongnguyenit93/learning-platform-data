# Xử lý vanishing gradient và giới hạn bộ nhớ dài hạn

> **Chương:** Mạng tuần tự  
> **Mô-đun:** AI_DEEP_LEARNING

Mạng tuần tự phải học từ những tín hiệu xuất hiện ở các thời điểm khác nhau. Một dự đoán hiện tại có thể phụ thuộc vào sự kiện vừa xảy ra, nhưng cũng có thể phụ thuộc vào thông tin xuất hiện hàng trăm hoặc hàng nghìn bước trước. Ví dụ, một từ ở đầu câu có thể quyết định cách hiểu một từ ở cuối câu; một đoạn âm thanh ngắn có thể mang thông tin về người nói; một cảm biến có thể báo hiệu sự cố từ lâu trước khi sự cố biểu hiện rõ.

Hai khó khăn thường xuất hiện khi học các quan hệ dài hạn là **vanishing gradient (gradient tiêu biến)** và **giới hạn bộ nhớ dài hạn**. Gradient tiêu biến làm tín hiệu học từ các bước xa khó truyền về những bước trước. Giới hạn bộ nhớ khiến trạng thái ẩn có kích thước hữu hạn phải nén, giữ và cập nhật nhiều thông tin cạnh tranh nhau. Hai vấn đề liên quan nhưng không đồng nhất: cải thiện đường truyền gradient không tự động làm bộ nhớ có dung lượng vô hạn.

Bài học này giải thích cơ chế của RNN, LSTM và GRU, các kỹ thuật ổn định huấn luyện, vai trò của truncated backpropagation through time (TBPTT), attention và các hướng kiến trúc khác. Ta cũng xây dựng cách chẩn đoán bằng gradient, thiết kế thí nghiệm trên phụ thuộc dài hạn và nhận biết giới hạn còn lại.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao gradient trong RNN có thể tiêu biến hoặc bùng nổ qua nhiều bước thời gian.
2. Phân tích vai trò của Jacobian, trọng số hồi quy và đạo hàm hàm kích hoạt.
3. Mô tả đường truyền trạng thái ô nhớ của LSTM và cơ chế cập nhật của GRU.
4. Phân biệt khả năng giữ trạng thái ở suy luận với khả năng truyền gradient khi huấn luyện.
5. Áp dụng khởi tạo phù hợp, gradient clipping, normalization và TBPTT đúng mục đích.
6. Giải thích vì sao LSTM/GRU vẫn có thể quên hoặc không học được quan hệ rất dài.
7. So sánh RNN có cổng, attention/Transformer và các kiến trúc tuần tự khác theo bộ nhớ, compute và độ trễ.
8. Thiết kế phép thử để đo khả năng ghi nhớ thông tin theo khoảng cách thời gian.

## 1. RNN và phụ thuộc dài hạn

### 1.1. RNN cơ bản

Một RNN cập nhật trạng thái ẩn theo từng bước:

$$
h_t=\phi(W_{hh}h_{t-1}+W_{xh}x_t+b_h),
$$

trong đó $x_t$ là đầu vào tại thời điểm $t$, $h_t$ là trạng thái ẩn, $W_{hh}$ là ma trận trọng số hồi quy, $W_{xh}$ là ma trận ánh xạ đầu vào và $\phi$ thường là tanh hoặc một hàm kích hoạt khác.

Đầu ra có thể được tính từ trạng thái:

$$
y_t=g(W_{hy}h_t+b_y).
$$

Vì cùng một bộ trọng số được dùng ở mọi bước, RNN có thể xử lý chuỗi có độ dài thay đổi. Trạng thái $h_t$ đóng vai trò một bản tóm tắt có kích thước cố định của lịch sử đã quan sát.

### 1.2. Huấn luyện qua thời gian (BPTT)

Khi huấn luyện RNN, ta mở rộng phép tính theo các bước thời gian và áp dụng backpropagation through time (BPTT). Nếu loss là tổng theo thời gian:

$$
\mathcal{L}=\sum_{t=1}^{T}\mathcal{L}_t,
$$

gradient của loss tại thời điểm $t$ đối với trạng thái ở thời điểm $k<t$ phải truyền qua nhiều phép cập nhật liên tiếp:

$$
\frac{\partial \mathcal{L}_t}{\partial h_k}
=
\frac{\partial \mathcal{L}_t}{\partial h_t}
\prod_{j=k+1}^{t}
\frac{\partial h_j}{\partial h_{j-1}}.
$$

Thứ tự nhân ma trận trong biểu thức đầy đủ phụ thuộc quy ước viết vector; ý chính là gradient chứa tích của nhiều Jacobian qua các bước thời gian. Với RNN cơ bản:

$$
\frac{\partial h_j}{\partial h_{j-1}}
=
D_j W_{hh},
$$

trong đó $D_j$ là ma trận đường chéo chứa đạo hàm của hàm kích hoạt tại bước $j$.

Gradient đi qua một khoảng dài $t-k$ phải nhân lặp nhiều ma trận. Đây là nguồn gốc của hai hiện tượng:

- **Vanishing gradient:** độ lớn gradient giảm rất nhanh khi truyền ngược qua thời gian.
- **Exploding gradient:** độ lớn gradient tăng rất nhanh, có thể tạo cập nhật trọng số cực lớn hoặc không ổn định.

### 1.3. Trực giác bằng tích các hệ số

Trong trường hợp đơn giản một chiều, giả sử mỗi bước nhân gradient với hệ số $a$. Sau $n$ bước:

$$
g_n=g_0a^n.
$$

Nếu $|a|<1$, gradient giảm theo hàm mũ; nếu $|a|>1$, gradient tăng theo hàm mũ. Nếu $|a|\approx1$, gradient có thể được giữ tốt hơn, nhưng điều này không tự bảo đảm việc học ổn định.

Ví dụ, với $a=0.9$, sau 100 bước:

$$
0.9^{100}\approx2.66\times10^{-5}.
$$

Với $a=1.1$:

$$
1.1^{100}\approx13{,}780.6.
$$

RNN thực tế dùng ma trận và đạo hàm thay đổi theo từng mẫu, từng bước; phép tính một chiều chỉ minh họa tác động tích lũy. Trong nhiều chiều, singular values và các hướng riêng của tích Jacobian mới quyết định gradient co hay giãn theo từng hướng.

## 2. Vì sao gradient tiêu biến?

Có ba yếu tố thường kết hợp: trọng số hồi quy có thể co gradient theo một số hướng; đạo hàm của hàm kích hoạt có thể nhỏ khi tanh/sigmoid bão hòa; tích nhiều Jacobian lặp qua các bước thời gian khuếch đại hiệu ứng co/giãn.

### 2.1. Hàm kích hoạt bão hòa

Với sigmoid:

$$
\sigma(z)=\frac{1}{1+e^{-z}},
\qquad
\sigma'(z)=\sigma(z)(1-\sigma(z)).
$$

Đạo hàm lớn nhất chỉ bằng 0,25 tại $z=0$ và tiến gần 0 khi $|z|$ lớn.

Với tanh:

$$
\tanh'(z)=1-\tanh^2(z).
$$

Khi $|z|$ lớn, tanh tiến gần -1 hoặc 1 và đạo hàm gần 0. Nếu nhiều bước liên tiếp nằm trong vùng bão hòa, gradient truyền qua các bước đó rất yếu.

ReLU có đạo hàm 1 ở miền dương, nhưng bằng 0 ở miền âm; vì thế thay tanh bằng ReLU không tự giải quyết toàn bộ vấn đề của RNN. Đường hồi quy và cấu trúc nhân lặp vẫn quan trọng.

### 2.2. Trọng số hồi quy và phổ ma trận

Nếu chuẩn toán tử của $W_{hh}$ nhỏ hơn 1, phép nhân lặp có xu hướng co vector gradient. Nếu lớn hơn 1, một số hướng có thể bị khuếch đại. Tuy nhiên, chỉ nhìn spectral radius hoặc norm của $W_{hh}$ chưa đủ để dự đoán chính xác hành vi vì:
- Jacobian còn chứa đạo hàm kích hoạt theo trạng thái.
- Ma trận có thể không chuẩn tắc (non-normal), tạo khuếch đại tạm thời dù eigenvalue không lớn.
- Dữ liệu và trạng thái làm Jacobian thay đổi theo thời gian.
- Gradient có thể co theo hướng này nhưng giãn theo hướng khác.

Vì vậy, vanishing/exploding gradient là hiện tượng của **chuỗi Jacobian thực tế**, không chỉ của một ma trận trọng số riêng lẻ.

### 2.3. Tín hiệu xa yếu đi trước khi cập nhật trọng số

Giả sử một từ ở đầu câu quyết định nhãn ở cuối câu. Loss ở cuối chuỗi cần gửi tín hiệu về trạng thái đã đọc từ đầu câu. Nếu gradient đã tiêu biến khi đi qua nhiều bước, optimizer gần như không nhận được thông tin hữu ích để điều chỉnh cách trạng thái đầu chuỗi được tạo ra.

Kết quả có thể là mô hình học tốt các phụ thuộc gần nhưng thất bại trên tác vụ cần ghi nhớ một tín hiệu xa. Tăng số epoch không giải quyết được vấn đề nếu tín hiệu gradient vẫn yếu. Loss train có thể giảm nhưng năng lực ghi nhớ dài hạn không tăng.

## 3. Exploding gradient và cách nhận biết

Exploding gradient xảy ra khi norm gradient tăng mạnh qua các bước thời gian hoặc qua các tầng. Dấu hiệu gồm loss tăng đột ngột hoặc dao động mạnh, gradient norm rất lớn, tham số trở thành NaN/Inf, một vài batch gây cập nhật quá lớn hoặc kết quả phụ thuộc mạnh vào learning rate và seed.

### 3.1. Gradient clipping

Gradient clipping giới hạn độ lớn gradient trước khi optimizer cập nhật. Với global norm clipping:

$$
g \leftarrow g\cdot
\min\left(1,\frac{\tau}{\|g\|_2}\right),
$$

trong đó $\tau$ là ngưỡng norm. Nếu norm nhỏ hơn $\tau$, gradient giữ nguyên; nếu lớn hơn, gradient được co đồng đều để norm không vượt ngưỡng.

Ví dụ PyTorch:

```python
import torch

loss.backward()

grad_norm = torch.nn.utils.clip_grad_norm_(
    model.parameters(),
    max_norm=1.0,
)

optimizer.step()
```

`clip_grad_norm_` trả về norm tổng trước khi clipping. Có thể ghi log giá trị này để biết clipping xảy ra thường xuyên hay không.

Gradient clipping hữu ích để kiểm soát exploding gradient, nhưng **không khôi phục gradient đã tiêu biến**. Nếu gradient gần 0, clipping không thể làm nó lớn lên. Ngưỡng quá thấp cũng có thể làm cập nhật nhỏ đến mức học chậm.

### 3.2. Clip theo value và clip theo norm

- **Clip by value:** giới hạn từng phần tử gradient trong khoảng $[-c,c]$.
- **Clip by norm:** giới hạn norm của toàn bộ vector gradient hoặc từng nhóm tham số.

Clip theo norm giữ tương đối hướng gradient trong khi co độ lớn; clip theo value có thể thay đổi hướng vì các phần tử bị cắt độc lập. Cần ghi rõ cách clipping và ngưỡng khi báo cáo thí nghiệm.

## 4. LSTM: đường truyền trạng thái ô nhớ

LSTM (Long Short-Term Memory) được thiết kế để tạo một đường cập nhật bộ nhớ có cổng, giúp mô hình kiểm soát thông tin cần giữ và thông tin cần thay đổi.

Một dạng LSTM phổ biến:

$$
i_t=\sigma(W_i x_t+U_i h_{t-1}+b_i),
$$
$$
f_t=\sigma(W_f x_t+U_f h_{t-1}+b_f),
$$
$$
o_t=\sigma(W_o x_t+U_o h_{t-1}+b_o),
$$
$$
\tilde c_t=\tanh(W_c x_t+U_c h_{t-1}+b_c),
$$
$$
c_t=f_t\odot c_{t-1}+i_t\odot\tilde c_t,
$$
$$
h_t=o_t\odot\tanh(c_t).
$$

Trong đó $i_t$ là input gate, $f_t$ là forget gate, $o_t$ là output gate, $\tilde c_t$ là nội dung ứng viên, $c_t$ là cell state và $\odot$ là phép nhân từng phần tử.

### 4.1. Vì sao cell state giúp giảm vanishing gradient?

Cập nhật cell có đường cộng:

$$
c_t=f_t\odot c_{t-1}+i_t\odot\tilde c_t.
$$

Nếu tạm bỏ qua các đường phụ thuộc khác, đạo hàm trực tiếp theo cell trước đó là:

$$
\frac{\partial c_t}{\partial c_{t-1}}\approx f_t.
$$

Qua nhiều bước:

$$
\frac{\partial c_t}{\partial c_{t-k}}
\approx
\prod_{j=t-k+1}^{t}f_j.
$$

Khi forget gate gần 1 trên một chiều cell, thông tin và gradient trên chiều đó có thể được giữ lâu hơn so với RNN cơ bản. Đường cộng này giúp tránh phải nhân qua cùng một phép biến đổi phi tuyến ở mọi bước.

Tuy nhiên, nếu forget gate thường xuyên nhỏ hơn nhiều so với 1, tích vẫn suy giảm. LSTM **giảm nguy cơ vanishing gradient**, chứ không bảo đảm ghi nhớ vô hạn hoặc loại bỏ mọi trường hợp gradient yếu.

### 4.2. Forget gate và thời gian giữ thông tin

Nếu một chiều cell có forget gate gần như hằng số $f$ qua $k$ bước, phần trạng thái cũ còn lại xấp xỉ:

$$
m(k)=f^k.
$$

Ta có thể ước lượng số bước để tín hiệu còn một nửa:

$$
k_{1/2}=\frac{\ln(0.5)}{\ln(f)}.
$$

Ví dụ: $f=0.9$ cho half-life khoảng 6,6 bước; $f=0.99$ cho khoảng 69 bước; $f=0.999$ cho khoảng 693 bước.

Đây là mô hình đơn giản giả định gate cố định và không xét nội dung mới được ghi, tương tác giữa các chiều hay các đường gradient khác. Nó giúp trực giác hóa rằng một forget gate gần 1 có thể giữ thông tin lâu, nhưng không phải thước đo dung lượng bộ nhớ thực của LSTM.

### 4.3. Khởi tạo forget gate

Một số thực hành khởi tạo bias forget gate dương để ban đầu mô hình có xu hướng giữ trạng thái cũ. Điều này có thể hỗ trợ học phụ thuộc dài hơn trong giai đoạn đầu, nhưng giá trị bias cần được kiểm chứng theo tác vụ.

Không nên mặc định tăng bias càng lớn càng tốt: gate có thể khó học cách quên khi cần thiết, và các framework có cách tổ chức gate/bias khác nhau. Cần kiểm tra đúng thứ tự gate trong implementation.

## 5. GRU: cập nhật trạng thái với ít cổng hơn

GRU (Gated Recurrent Unit) dùng cấu trúc gọn hơn LSTM. Một quy ước phổ biến:

$$
z_t=\sigma(W_zx_t+U_zh_{t-1}+b_z),
$$
$$
r_t=\sigma(W_rx_t+U_rh_{t-1}+b_r),
$$
$$
\tilde h_t=\tanh(W_hx_t+U_h(r_t\odot h_{t-1})+b_h),
$$
$$
h_t=(1-z_t)\odot h_{t-1}+z_t\odot\tilde h_t.
$$

Trong đó $z_t$ là update gate, $r_t$ là reset gate, $\tilde h_t$ là trạng thái ứng viên và $h_t$ là trạng thái mới. Một số tài liệu/framework dùng quy ước update gate theo chiều ngược lại; khi đọc công thức hoặc so sánh implementation, cần kiểm tra định nghĩa cụ thể.

### 5.1. So sánh LSTM và GRU

| Tiêu chí | LSTM | GRU |
| --- | --- | --- |
| Trạng thái | Hidden state $h_t$ và cell state $c_t$ | Một hidden state $h_t$ |
| Cổng chính | Input, forget, output | Update, reset |
| Cấu trúc | Nhiều phép biến đổi/cổng hơn | Thường gọn hơn |
| Chi phí | Có thể cao hơn về tham số và compute | Có thể thấp hơn tùy hidden size và implementation |
| Khả năng giữ thông tin | Cell state tạo đường lưu trữ riêng | Update gate cho phép trộn trạng thái cũ và ứng viên |
| Lựa chọn | Hữu ích khi cần thử cơ chế cell/gate riêng | Baseline gọn, thường dễ thử nghiệm |

Không có kết luận phổ quát rằng LSTM luôn tốt hơn GRU hoặc ngược lại. Cần so sánh trên cùng split, ngân sách tối ưu, số tham số/compute và nhiều seed nếu có thể.

## 6. Vì sao LSTM/GRU vẫn có giới hạn bộ nhớ dài hạn?

Cổng giúp điều khiển luồng thông tin, nhưng trạng thái ẩn vẫn có kích thước hữu hạn. Mỗi bước phải mã hóa lịch sử vào vector $h_t$ hoặc $(h_t,c_t)$.

### 6.1. Nút thắt nén thông tin

Một chuỗi dài có thể chứa nhiều thực thể, sự kiện, quan hệ và mốc thời gian. Một vector trạng thái cố định không thể lưu mọi chi tiết với độ chính xác tùy ý.

Mô hình phải quyết định thông tin nào cần giữ, thông tin nào có thể bỏ, thông tin nào cần cập nhật, cách phân biệt các sự kiện gần giống nhau và khi nào một sự kiện cũ trở nên quan trọng trở lại.

Nếu hai lịch sử khác nhau bị nén thành trạng thái gần nhau, mô hình có thể khó phân biệt chúng ở bước sau. Đây là giới hạn biểu diễn và dung lượng, không chỉ là vấn đề gradient.

### 6.2. Quên có chủ đích và quên ngoài ý muốn

Forget/update gate có thể học bỏ thông tin không còn hữu ích. Nhưng nếu gate đóng quá sớm hoặc không nhận ra một tín hiệu sẽ quan trọng ở tương lai, mô hình có thể xóa thông tin cần thiết.

Ngược lại, nếu giữ quá nhiều thông tin, trạng thái có thể bị nhiễu bởi lịch sử không liên quan; tín hiệu mới khó ghi đè hoặc tách khỏi tín hiệu cũ; các chiều cell bị dùng cho nhiều mục tiêu cạnh tranh; mô hình phản ứng chậm khi phân phối thay đổi.

Vì vậy, bộ nhớ tốt cần cân bằng **retention** (giữ) và **update/forgetting** (cập nhật/quên), chứ không chỉ tối đa hóa thời gian giữ.

### 6.3. Thông tin xa khó truy xuất chính xác

RNN/LSTM/GRU truyền lịch sử qua một trạng thái tuần tự. Khi cần truy xuất một sự kiện cụ thể ở xa, mô hình phải giải mã sự kiện đó từ trạng thái đã bị cập nhật nhiều lần. Nếu chuỗi chứa nhiều thông tin tương tự, tín hiệu có thể bị lẫn.

Một phép thử hữu ích là yêu cầu mô hình nhớ một token hoặc giá trị được đưa vào sớm, rồi truy xuất sau một khoảng cách thay đổi. Nếu accuracy giảm mạnh theo độ trễ, kiến trúc hoặc huấn luyện chưa giữ/truy xuất thông tin đủ tốt cho tác vụ.

## 7. TBPTT: giới hạn độ dài truyền gradient

BPTT đầy đủ truyền gradient qua toàn bộ chuỗi. Với chuỗi rất dài, graph tính toán lớn, tốn bộ nhớ và thời gian. **Truncated BPTT (TBPTT)** chia chuỗi thành các đoạn ngắn, chỉ truyền gradient trong mỗi đoạn.

Giả sử chuỗi dài $T$ được chia thành các chunk dài $K$: forward có thể tiếp tục trạng thái ẩn từ chunk trước; sau mỗi chunk, detach trạng thái để cắt graph gradient; backward chỉ đi qua các bước trong chunk hiện tại; optimizer cập nhật theo lịch của chunk/batch.

Điểm quan trọng: **trạng thái số có thể được mang qua ranh giới chunk, nhưng gradient không truyền qua ranh giới đã detach**. Vì thế mô hình vẫn có thể dùng trạng thái mang thông tin từ trước khi dự đoán, nhưng khó học quan hệ phụ thuộc vào cách trạng thái đó được tạo ra từ rất xa.

### 7.1. Minh họa TBPTT

```mermaid
flowchart LR
    A[Chunk 1: t1..tK] --> B[Detach hidden state]
    B --> C[Chunk 2: tK+1..t2K]
    C --> D[Detach hidden state]
    D --> E[Chunk 3: t2K+1..t3K]
    A -. Gradient không đi qua .-> C
    C -. Gradient không đi qua .-> E
```

TBPTT là đánh đổi giữa bộ nhớ huấn luyện và độ dài phụ thuộc có thể học trực tiếp bằng gradient. Nếu $K$ quá ngắn so với độ trễ cần học, mô hình có thể không nhận đủ tín hiệu để học cách lưu thông tin qua ranh giới chunk.

### 7.2. Ví dụ code TBPTT với LSTM

Đoạn mã sau minh họa một chuỗi đã được chia thành các chunk liên tiếp. Model nhận input có shape [batch, time, features] và trả logits ở từng bước; nhãn có shape [batch, time].

```python
import torch
from torch import nn


class SequenceTagger(nn.Module):
    def __init__(self, input_size, hidden_size, num_classes):
        super().__init__()
        self.rnn = nn.LSTM(
            input_size=input_size,
            hidden_size=hidden_size,
            num_layers=1,
            batch_first=True,
        )
        self.head = nn.Linear(hidden_size, num_classes)

    def forward(self, x, state=None):
        outputs, state = self.rnn(x, state)
        logits = self.head(outputs)
        return logits, state


def detach_lstm_state(state):
    if state is None:
        return None
    h, c = state
    return h.detach(), c.detach()


model = SequenceTagger(
    input_size=16,
    hidden_size=128,
    num_classes=5,
)
optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)
criterion = nn.CrossEntropyLoss()

# x_seq: [B, T, 16], y_seq: [B, T]
chunk_len = 32
state = None
model.train()

for start in range(0, x_seq.size(1), chunk_len):
    end = min(start + chunk_len, x_seq.size(1))
    x_chunk = x_seq[:, start:end]
    y_chunk = y_seq[:, start:end]

    optimizer.zero_grad(set_to_none=True)
    logits, state = model(x_chunk, state)

    loss = criterion(
        logits.reshape(-1, logits.size(-1)),
        y_chunk.reshape(-1),
    )
    loss.backward()

    torch.nn.utils.clip_grad_norm_(
        model.parameters(), max_norm=1.0
    )
    optimizer.step()

    # Giữ giá trị hidden/cell cho chunk kế tiếp,
    # nhưng cắt đường gradient qua ranh giới chunk.
    state = detach_lstm_state(state)
```

Đây là skeleton minh họa. Trong huấn luyện thực tế cần xử lý chunk cuối có thể ngắn hơn; mask/padding cho chuỗi có độ dài khác nhau; reset state khi chuyển sang chuỗi độc lập; và không mang state từ batch này sang batch khác nếu chúng không phải các đoạn liên tiếp của cùng chuỗi.

Đoạn code cập nhật optimizer sau mỗi chunk; đây là một lịch online TBPTT. Có thể tích lũy gradient qua nhiều chunk rồi cập nhật, nhưng vẫn cần detach tại ranh giới gradient đã chọn và phải quản lý graph/memory rõ ràng.

### 7.3. Chọn chunk length

Chunk length $K$ ảnh hưởng bộ nhớ graph và activation, số bước thời gian có gradient trực tiếp, tần suất optimizer update và độ nhiễu của gradient. Nên thử nhiều giá trị $K$ dựa trên độ trễ phụ thuộc của tác vụ. Không chọn $K$ chỉ vì vừa GPU: cần đo xem metric trên các phụ thuộc xa có suy giảm không.

## 8. Các cách cải thiện khả năng học phụ thuộc dài hạn

### 8.1. Khởi tạo trọng số hồi quy

Khởi tạo orthogonal cho ma trận hồi quy có thể giúp giữ norm theo một số hướng ban đầu tốt hơn so với khởi tạo ngẫu nhiên không kiểm soát. Với ma trận vuông, trực giao có singular values bằng 1. Tuy nhiên, đạo hàm activation và trạng thái vẫn làm Jacobian tổng thay đổi; orthogonal initialization không bảo đảm gradient luôn ổn định.

Ví dụ:

```python
nn.init.orthogonal_(rnn.weight_hh_l0)
nn.init.xavier_uniform_(rnn.weight_ih_l0)
```

Tên tham số phụ thuộc loại RNN và số layer/bidirectional. Với LSTM/GRU, mỗi tensor có thể chứa nhiều ma trận gate ghép lại; nếu muốn khởi tạo từng gate riêng, phải chia tensor đúng theo quy ước của framework.

### 8.2. Gradient clipping

Dùng clipping để giới hạn gradient bùng nổ. Theo dõi norm trước clipping để chọn ngưỡng có căn cứ; clipping quá thường xuyên có thể làm cập nhật bị co đáng kể.

### 8.3. Normalization

Layer normalization có thể ổn định phân phối activation trong mạng tuần tự mà không phụ thuộc batch statistics như BatchNorm. Tuy nhiên, vị trí đặt normalization trong recurrent cell ảnh hưởng động lực học và cần kiểm tra theo kiến trúc.

Batch normalization trên RNN có các biến thể và cách áp dụng khác nhau theo thời gian; không nên áp dụng một cách máy móc như CNN.

### 8.4. Residual/skip connections

Residual connection giữa các block hoặc tầng giúp gradient có đường truyền ngắn hơn trong chiều sâu mạng. Nó hỗ trợ tối ưu khi stack nhiều tầng, nhưng không tự loại bỏ tích Jacobian qua thời gian của một recurrent chain rất dài.

### 8.5. Curriculum và cấu trúc dữ liệu

Có thể bắt đầu bằng chuỗi ngắn hoặc độ trễ nhỏ rồi tăng dần độ khó. Cách này giúp mô hình học tín hiệu cơ bản trước khi phải giải quyết phụ thuộc xa. Tuy nhiên, curriculum phải phản ánh tác vụ cuối; đánh giá cuối vẫn cần chuỗi có độ dài và độ trễ thực tế.

Cũng cần kiểm tra dữ liệu: thứ tự thời gian có chính xác không; padding có bị tính như dữ liệu thật không; hidden state có reset sai giữa các chuỗi không; nhãn có bị lệch một bước so với input không; các feature tương lai có vô tình lọt vào input không. Lỗi pipeline có thể trông giống vanishing gradient nhưng không thể khắc phục bằng đổi kiến trúc.

## 9. Attention và Transformer: truy xuất thay vì chỉ nén vào trạng thái

RNN truyền thông tin tuần tự qua trạng thái. Attention cho phép một vị trí truy cập trực tiếp các biểu diễn ở nhiều vị trí khác trong context.

Với query $q_t$, key $k_j$ và value $v_j$, scaled dot-product attention:

$$
\mathrm{Attention}(Q,K,V)
=
\mathrm{softmax}\left(
\frac{QK^\top}{\sqrt{d_k}}
\right)V.
$$

Một token hiện tại có thể gán trọng số cao cho token xuất hiện từ xa mà không phải truyền toàn bộ thông tin qua từng bước trạng thái ẩn trung gian. Điều này tạo đường truy cập ngắn hơn cho quan hệ dài hạn.

### 9.1. Lợi ích và chi phí

| Kiến trúc | Cách mang thông tin | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| Vanilla RNN | Một hidden state cập nhật tuần tự | Gọn, xử lý online | Dễ vanishing/exploding; nén lịch sử vào state |
| LSTM/GRU | State có cổng điều khiển | Giữ/cập nhật thông tin tốt hơn RNN cơ bản | State hữu hạn; tính tuần tự; vẫn có thể quên |
| Transformer | Attention trên context | Truy cập trực tiếp vị trí xa trong context | Attention đầy đủ có chi phí theo bình phương độ dài |
| Local/window attention | Attention trong cửa sổ | Giảm chi phí và bộ nhớ | Quan hệ xa cần nhiều lớp hoặc cơ chế truyền thông tin bổ sung |
| State-space/sequence models | Biến đổi trạng thái có cấu trúc | Có thể xử lý chuỗi dài hiệu quả theo thiết kế | Khả năng truy xuất và hiệu quả phụ thuộc kiến trúc, tác vụ |
| External memory/retrieval | Lưu thông tin ngoài trạng thái tham số/ẩn | Có thể truy xuất dữ kiện dài hạn | Cần cơ chế ghi, tìm kiếm, cập nhật và kiểm soát bộ nhớ |

Với self-attention đầy đủ, ma trận attention có kích thước $T\times T$ cho chuỗi dài $T$, nên số tương tác query-key và chi phí tính toán attention tăng theo $O(T^2)$ (ngoài các phép chiếu theo hidden dimension). Cách triển khai trực tiếp còn có thể cần bộ nhớ tỷ lệ với $T^2$ để lưu attention scores; các kernel tiết kiệm bộ nhớ như FlashAttention giảm lượng ma trận trung gian phải lưu, nhưng không loại bỏ số tương tác bậc hai của attention đầy đủ. Đây là một giới hạn khác với RNN.

### 9.2. Attention không phải bộ nhớ vô hạn

Transformer chỉ truy cập các token nằm trong context được cung cấp cho lần tính toán đó. Nếu lịch sử dài hơn context window, cần cắt/chọn đoạn, tóm tắt lịch sử, dùng sliding window hoặc attention phân cấp, lưu cache/key-value trong suy luận tự hồi quy, dùng retrieval/external memory hoặc kiến trúc xử lý chuỗi dài chuyên biệt.

KV cache giảm việc tính lại key/value của token trước trong autoregressive inference, nhưng dung lượng cache vẫn tăng theo số token được giữ và số layer/head. Nó là bộ nhớ phục vụ tính toán, không tự động là cơ chế hiểu/ghi nhớ mọi thông tin hữu ích.

## 10. Phân biệt ba loại “bộ nhớ”

Khi nói một mô hình có “long-term memory”, cần xác định đang nói đến loại nào:

1. **Memory trong forward state:** hidden/cell state mang thông tin từ bước trước sang bước sau khi suy luận tuần tự.
2. **Gradient horizon khi huấn luyện:** khoảng thời gian mà loss có thể truyền tín hiệu ngược để dạy mô hình cách tạo và giữ state.
3. **Context/external memory:** các token, bản ghi hoặc dữ kiện được lưu bên ngoài và có thể truy cập lại.

Ba loại này không đồng nghĩa:
- LSTM có thể mang cell state qua hàng nghìn bước, nhưng nếu TBPTT chỉ truyền gradient 32 bước thì mô hình không trực tiếp nhận gradient qua ranh giới xa hơn 32 bước trong lần cập nhật đó.
- Transformer có thể attention đến token xa trong context, nhưng không thể truy cập token đã bị loại khỏi context nếu không có cơ chế lưu/truy xuất.
- External memory có thể lưu dữ kiện, nhưng mô hình vẫn cần học cách ghi và truy xuất đúng dữ kiện.

Đây là phân biệt quan trọng khi thiết kế hệ thống chuỗi dài: hãy nói rõ cần **giữ trạng thái**, **học phụ thuộc xa**, hay **truy xuất dữ kiện cũ**.

## 11. Chẩn đoán vanishing gradient trong thực nghiệm

Không nên kết luận vanishing gradient chỉ vì mô hình không học được chuỗi dài. Cần thu thập bằng chứng.

### 11.1. Theo dõi gradient norm

Có thể ghi norm gradient của từng nhóm tham số sau backward:

```python
def grad_norm_by_parameter(model):
    result = {}

    for name, param in model.named_parameters():
        if param.grad is None:
            continue
        result[name] = float(param.grad.detach().norm().cpu())

    return result


loss.backward()
grad_stats = grad_norm_by_parameter(model)
for name, value in grad_stats.items():
    print(name, value)
```

Nếu muốn đo gradient theo thời điểm, cần giữ gradient của các hidden state trung gian (ví dụ gọi `retain_grad()` trên tensor cần kiểm tra) hoặc dùng hook phù hợp. Không nên suy ra gradient tại từng bước chỉ từ norm của toàn bộ tham số.

Dấu hiệu cần quan sát:
- Gradient ở các phần liên quan bước đầu chuỗi nhỏ hơn nhiều so với bước cuối.
- Gradient norm giảm khi tăng sequence length.
- Gradient bùng nổ ở một số batch hoặc chuỗi cụ thể.
- Clipping kích hoạt liên tục.
- Loss không cải thiện trên tác vụ yêu cầu nhớ tín hiệu xa.

### 11.2. Kiểm tra bằng synthetic delayed-copy task

Một phép thử có kiểm soát:
1. Sinh chuỗi có một token/bit ngẫu nhiên ở đầu.
2. Thêm một đoạn nhiễu hoặc distractor dài thay đổi.
3. Yêu cầu mô hình dự đoán lại token/bit ban đầu ở cuối.
4. Tăng dần khoảng cách giữa tín hiệu và vị trí cần dự đoán.
5. Đo accuracy theo độ trễ.

Nếu accuracy giảm theo khoảng cách, mô hình chưa giữ/truy xuất thông tin đủ tốt. Tác vụ này không đại diện mọi dữ liệu thực, nhưng giúp cô lập năng lực nhớ dài hạn mà không bị nhiễu bởi chất lượng nhãn phức tạp.

### 11.3. Ablation để tìm nguyên nhân

| Run | Kiến trúc | Gradient strategy | Mục tiêu |
| --- | --- | --- | --- |
| A | Vanilla RNN | Full BPTT | Baseline |
| B | Vanilla RNN | Full BPTT + clipping | Kiểm tra exploding gradient |
| C | LSTM | Full BPTT | Kiểm tra tác dụng cổng/cell state |
| D | GRU | Full BPTT | So sánh cấu trúc gọn |
| E | LSTM | TBPTT với nhiều chunk length | Đo trade-off bộ nhớ/gradient horizon |
| F | Transformer hoặc attention model | Context được kiểm soát | So sánh truy cập trực tiếp thông tin xa |

Giữ cố định dataset/split, preprocessing, mục tiêu dự đoán, ngân sách train, seed, metric và điều kiện đánh giá. Khi so sánh kiến trúc có chi phí khác nhau, báo cả quality, compute, memory và latency.

## 12. Các lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra/xử lý |
| --- | --- | --- |
| Loss không giảm khi chuỗi dài | Gradient tiêu biến, model thiếu năng lực hoặc pipeline sai | Theo dõi gradient theo thời gian, kiểm tra alignment và mask |
| Loss bùng nổ/NaN | Exploding gradient, learning rate cao, dữ liệu bất thường | Clip norm, giảm learning rate, kiểm tra activation và input |
| LSTM vẫn quên sự kiện xa | Forget gate đóng, state hữu hạn, dữ liệu có distractor | Kiểm tra gate, tăng hidden size có kiểm soát, synthetic delayed task |
| TBPTT train ổn nhưng không học phụ thuộc xa | Chunk ngắn, gradient bị cắt ở ranh giới | Tăng chunk length hoặc dùng cơ chế truy cập khác |
| Validation dài kém, validation ngắn tốt | Độ dài chuỗi ngoài phân phối train hoặc bộ nhớ không đủ | Đánh giá theo length bucket, huấn luyện với độ dài phù hợp |
| Hidden state nhiễm giữa hai chuỗi | Không reset state hoặc batch không giữ thứ tự liên tục | Reset/mask state theo sequence ID |
| Kết quả khác khi đổi batch size | Stateful batching hoặc normalization phụ thuộc batch | Kiểm tra cách ghép chuỗi, state và normalization |
| Transformer hết memory trên chuỗi dài | Attention $O(T^2)$ và context lớn | Window/chunk attention, memory-efficient attention hoặc kiến trúc chuỗi dài |
| Accuracy tốt nhưng delayed-copy kém | Mô hình học shortcut ở phân phối train | Tạo test có độ trễ và distractor chưa thấy |
| Gradient clipping liên tục | Ngưỡng quá thấp hoặc gradient thường xuyên bùng nổ | Ghi pre-clip norm, xem learning rate/initialization/architecture |

## 13. Checklist thiết kế mô hình tuần tự dài hạn

### Trước khi huấn luyện
- [ ] Xác định độ trễ phụ thuộc cần học (số bước, giây, token hoặc event).
- [ ] Xác định thông tin phải giữ và thời điểm cần truy xuất.
- [ ] Xác định chuỗi có độ dài cố định hay thay đổi.
- [ ] Kiểm tra padding, mask, sequence boundary và thứ tự thời gian.
- [ ] Chọn baseline RNN/LSTM/GRU/attention phù hợp ngân sách.

### Trong huấn luyện
- [ ] Theo dõi loss và gradient norm.
- [ ] Dùng clipping khi có exploding gradient và ghi ngưỡng.
- [ ] Kiểm tra initialization của recurrent weights/gates.
- [ ] Chọn TBPTT chunk length theo độ trễ cần học.
- [ ] Reset/detach hidden state đúng ranh giới chuỗi/chunk.
- [ ] Theo dõi memory, throughput và clipping frequency.

### Khi đánh giá
- [ ] Báo metric theo độ dài chuỗi và khoảng cách phụ thuộc.
- [ ] Có delayed-copy hoặc retrieval-style diagnostic nếu phù hợp.
- [ ] Kiểm tra tác động của distractor và chuỗi dài ngoài phân phối.
- [ ] So sánh chất lượng cùng compute, memory và latency.
- [ ] Không gọi state carry-over là bằng chứng mô hình đã học gradient phụ thuộc vô hạn.

## 14. Bài tập tự kiểm tra

### Bài 1 — Tích gradient

Một mô hình đơn giản có hệ số truyền gradient mỗi bước $a=0.95$. Ước lượng hệ số còn lại sau 50 bước. Kết quả nói lên điều gì về việc học phụ thuộc dài?

### Bài 2 — Vanishing hay exploding?

Một RNN có loss dao động mạnh, thỉnh thoảng thành NaN và gradient norm tăng lên hàng nghìn. Hiện tượng nào có khả năng xảy ra? Nêu hai biện pháp và một chỉ số cần log để xác nhận.

### Bài 3 — Cơ chế LSTM

Giải thích vai trò của input gate, forget gate và output gate. Vì sao cell state tạo đường truyền gradient thuận lợi hơn RNN cơ bản? Tại sao LSTM vẫn có thể quên?

### Bài 4 — Half-life của forget gate

Giả sử một chiều cell có forget gate gần như cố định $f=0.99$. Dùng công thức $k_{1/2}=\ln(0.5)/\ln(f)$ để ước lượng half-life. Nêu một giả định làm phép ước lượng này chỉ mang tính trực giác.

### Bài 5 — TBPTT

Chuỗi được chia thành chunk 20 bước. Hidden state được truyền sang chunk tiếp theo nhưng detach tại ranh giới. Điều gì được giữ lại? Gradient có truyền về cách hidden state được tạo ra từ 100 bước trước không? Giải thích.

### Bài 6 — LSTM hay Transformer?

Một tác vụ cần xử lý luồng cảm biến liên tục trên thiết bị có RAM thấp, nhưng đôi khi cần dùng sự kiện từ vài phút trước. So sánh một mô hình LSTM stateful với Transformer context dài theo latency, memory, khả năng truy xuất và chi phí huấn luyện. Nêu một phương án kết hợp có thể thử.

### Bài 7 — Thiết kế phép thử nhớ dài hạn

Thiết kế một delayed-copy task để đo khả năng giữ thông tin khi khoảng cách tăng. Nêu input, distractor, target, các mức delay và metric cần báo cáo.

### Bài 8 — Chẩn đoán thất bại

Một LSTM đạt accuracy cao trên chuỗi dài 50 bước nhưng giảm mạnh ở 500 bước. Hãy đưa ra ít nhất ba giả thuyết và đề xuất thí nghiệm phân biệt chúng.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** $0.95^{50}\approx0.077$. Chỉ còn khoảng 7,7% độ lớn ban đầu trong mô hình scalar lý tưởng. Trong RNN thực, Jacobian thay đổi theo bước và có nhiều hướng; đây chỉ là trực giác về tích lặp.

**Bài 2:** Có khả năng exploding gradient. Thử global norm clipping và giảm learning rate/kiểm tra initialization. Log gradient norm trước clipping, loss và số lần tensor có NaN/Inf.

**Bài 3:** Input gate điều khiển ghi thông tin mới; forget gate điều khiển giữ trạng thái cũ; output gate điều khiển thông tin cell được đưa ra hidden state. Đường cell có phép cập nhật cộng và đạo hàm trực tiếp qua forget gate, tránh một số phép nhân Jacobian phi tuyến liên tiếp. Nếu forget gate nhỏ hoặc state hữu hạn bị quá tải, LSTM vẫn quên.

**Bài 4:** $k_{1/2}\approx68.97$, xấp xỉ 69 bước. Giả định gate gần như cố định qua thời gian và bỏ qua các đường gradient khác, nội dung mới được ghi và tương tác giữa các chiều.

**Bài 5:** Giá trị hidden/cell được chuyển tiếp để forward chunk sau có thể dùng trạng thái tích lũy. Nhưng do detach, gradient của loss chunk sau không truyền qua graph trước ranh giới; nó không cập nhật trực tiếp cách state được tạo từ 100 bước trước.

**Bài 6:** LSTM stateful giữ state kích thước cố định, chi phí mỗi bước thường ổn định và phù hợp streaming, nhưng truy xuất sự kiện cụ thể xa phụ thuộc vào thông tin đã nén trong state. Transformer có thể truy cập token trong context nhưng memory/compute tăng theo độ dài context và latency có thể cao hơn. Có thể thử LSTM làm encoder luồng kết hợp bộ nhớ sự kiện/retrieval nhỏ hoặc attention trên các summary theo đoạn.

**Bài 7:** Đưa một bit/token ngẫu nhiên ở đầu chuỗi, tiếp theo là distractor ngẫu nhiên, yêu cầu dự đoán lại token ban đầu ở cuối. Tăng delay theo nhiều mức (ví dụ 10, 50, 100, 500); báo accuracy theo delay, nhiều seed và confidence interval nếu có.

**Bài 8:** Có thể do gradient horizon/vanishing, train chưa có chuỗi dài tương tự, state capacity không đủ, distractor gây nhiễu hoặc preprocessing/mask/state reset sai. Thử delayed-copy theo delay, tăng độ dài train, kiểm tra gradient/gate, tăng hidden size có kiểm soát và đối chiếu với attention baseline.

</details>

## 15. Tài liệu tham khảo

- [Learning Long-Term Dependencies with Gradient Descent is Difficult](https://www-dsi.unive.it/~swan/papers/Learning_long_term_dependencies.pdf): phân tích khó khăn khi học phụ thuộc dài hạn bằng gradient.
- [Long Short-Term Memory](https://www.bioinf.jku.at/publications/older/2604.pdf): kiến trúc LSTM và cell state.
- [Learning Phrase Representations using RNN Encoder–Decoder for Statistical Machine Translation](https://arxiv.org/abs/1406.1078): GRU và gated recurrent units.
- [On the difficulty of training Recurrent Neural Networks](https://arxiv.org/abs/1211.5063): exploding/vanishing gradients và gradient clipping.
- [Attention Is All You Need](https://arxiv.org/abs/1706.03762): self-attention và Transformer.
- [PyTorch — LSTM](https://docs.pytorch.org/docs/stable/generated/torch.nn.LSTM.html): API LSTM, state shape và batching.

Các công thức trong bài mô tả những dạng RNN/LSTM/GRU phổ biến. Khi áp dụng, cần kiểm tra quy ước gate, state layout, masking và cách framework triển khai cell cụ thể.

## Tổng kết

Vanishing gradient xuất hiện khi tích Jacobian qua nhiều bước thời gian làm tín hiệu học suy giảm; exploding gradient xảy ra khi tích đó khuếch đại quá mạnh. LSTM và GRU dùng cổng để kiểm soát đường truyền trạng thái, trong đó cell state của LSTM tạo một đường cộng giúp giữ thông tin và gradient thuận lợi hơn. Gradient clipping xử lý exploding gradient, còn TBPTT giảm bộ nhớ huấn luyện bằng cách cắt gradient ở ranh giới chunk.

Tuy vậy, **giữ trạng thái, truyền gradient dài hạn và truy xuất thông tin cũ là ba năng lực khác nhau**. LSTM/GRU vẫn có bộ nhớ hữu hạn và có thể quên; TBPTT có thể giới hạn khoảng cách học trực tiếp; Transformer mở đường truy cập xa trong context nhưng phải trả chi phí context và attention. Hãy xác định độ trễ thực tế cần học, đo gradient và hiệu năng theo khoảng cách, rồi chọn kiến trúc cùng chiến lược huấn luyện dựa trên chất lượng, bộ nhớ và latency của tác vụ.

