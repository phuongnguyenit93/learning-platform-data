# Truncated backpropagation through time cho chuỗi dài

Mạng tuần tự như RNN, GRU và LSTM xử lý dữ liệu theo từng bước thời gian. Khi chuỗi rất dài, huấn luyện bằng **backpropagation through time (BPTT)** đầy đủ phải giữ đồ thị tính toán của nhiều bước để lan truyền gradient ngược về quá khứ. Điều này có thể tiêu tốn nhiều bộ nhớ, làm thời gian cập nhật dài và khiến việc huấn luyện khó mở rộng.

**Truncated backpropagation through time (TBPTT)** giới hạn chiều dài đoạn thời gian mà gradient được phép đi ngược. Ta chia chuỗi thành các chunk liên tiếp, tiếp tục truyền trạng thái ẩn từ chunk trước sang chunk sau, nhưng **detach trạng thái tại ranh giới chunk** để cắt đồ thị autograd. Nhờ đó, mô hình vẫn nhận được trạng thái tuần tự đã tích lũy từ quá khứ trong forward pass, trong khi gradient chỉ đi qua một cửa sổ thời gian hữu hạn.

Điểm cần hiểu thật rõ là: **TBPTT cắt đường truyền gradient, không nhất thiết xóa trạng thái nhớ ở forward pass**. Trạng thái ẩn vẫn được chuyển tiếp giữa các chunk; chỉ có quan hệ đạo hàm qua ranh giới bị ngắt. Đây là một xấp xỉ của gradient BPTT đầy đủ, tạo trade-off giữa bộ nhớ, tốc độ cập nhật và khả năng học phụ thuộc dài hạn.

Bài học thuộc chương **Mạng tuần tự** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này tập trung vào RNN/GRU/LSTM và cách huấn luyện chuỗi dài bằng TBPTT.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích BPTT đầy đủ và vì sao đồ thị tính toán tăng theo chiều dài chuỗi.
2. Mô tả cách chia chuỗi thành chunk và truyền trạng thái ẩn giữa các chunk.
3. Phân biệt việc giữ hidden state trong forward với việc giữ graph để backpropagate.
4. Viết công thức gradient bị cắt tại ranh giới TBPTT.
5. Cài đặt TBPTT cho GRU/LSTM bằng PyTorch, bao gồm detach đúng trạng thái.
6. Chọn truncation length và đánh giá ảnh hưởng đến bộ nhớ, độ ổn định và phụ thuộc dài hạn.
7. Xử lý batch tuần tự, chuỗi có độ dài khác nhau, padding và ranh giới sequence.
8. Phân biệt TBPTT với huấn luyện các cửa sổ độc lập, gradient clipping và checkpointing.
9. Thiết kế thí nghiệm so sánh full BPTT và các mức TBPTT trên dữ liệu chuỗi.

## 1. BPTT đầy đủ trong mạng tuần tự

Một RNN có thể được mô tả bằng:

\[
\mathbf h_t=f_\theta(\mathbf x_t,\mathbf h_{t-1}),
\]

\[
\hat{\mathbf y}_t=g_\theta(\mathbf h_t),
\]

trong đó:

- \(\mathbf x_t\): đầu vào tại bước thời gian \(t\).
- \(\mathbf h_t\): trạng thái ẩn.
- \(f_\theta\): phép cập nhật trạng thái có tham số \(\theta\).
- \(g_\theta\): head tạo dự đoán.
- \(\hat{\mathbf y}_t\): dự đoán tại bước \(t\).

Với chuỗi dài \(T\), loss có thể được cộng qua các bước:

\[
L=\sum_{t=1}^{T}\ell(\hat{\mathbf y}_t,\mathbf y_t).
\]

Trong BPTT đầy đủ, ta mở rộng mạng tuần tự thành một đồ thị tính toán theo thời gian rồi áp dụng quy tắc dây chuyền từ loss về tất cả trạng thái và tham số có liên quan. Trọng số \(\theta\) được dùng lặp lại ở mọi bước thời gian, nên gradient của nó là tổng đóng góp từ nhiều thời điểm.

### 1.1. Đường gradient qua thời gian

Với một loss tại bước \(t\), gradient theo trạng thái ở bước trước có dạng:

\[
\frac{\partial L_t}{\partial\mathbf h_{t-1}}
=
\left(
\frac{\partial\mathbf h_t}{\partial\mathbf h_{t-1}}
\right)^\top
\frac{\partial L_t}{\partial\mathbf h_t}.
\]

Đi ngược nhiều bước sẽ tạo tích các Jacobian:

\[
\frac{\partial\mathbf h_t}{\partial\mathbf h_k}
=
\prod_{j=k+1}^{t}
\frac{\partial\mathbf h_j}{\partial\mathbf h_{j-1}},
\qquad k<t.
\]

Tích này có thể khiến gradient suy giảm hoặc tăng rất mạnh khi đi qua nhiều bước. Đây là một nguồn của vanishing/exploding gradients trong RNN. LSTM và GRU tạo các đường cập nhật có cổng để hỗ trợ ghi nhớ, nhưng không loại bỏ hoàn toàn mọi khó khăn tối ưu.

### 1.2. Chi phí của BPTT đầy đủ

Nếu chuỗi có \(T\) bước, autograd cần giữ các activation trung gian phục vụ backward. Bộ nhớ cho phần đồ thị tuần tự thường tăng theo \(T\), ngoài bộ nhớ cho tham số, optimizer state và dữ liệu.

Với batch size \(B\), hidden size \(H\), số layer \(L\), và các gate/activation bên trong cell, lượng lưu trữ thực tế còn phụ thuộc kiến trúc; không thể chỉ lấy \(BTH\) để tính chính xác toàn bộ bộ nhớ. Tuy nhiên, chiều dài chuỗi là một yếu tố chính khiến bộ nhớ tăng.

BPTT đầy đủ hữu ích khi chuỗi ngắn hoặc khi cần gradient chính xác qua toàn bộ chuỗi. Với chuỗi rất dài, giữ graph qua hàng nghìn hoặc hàng triệu bước có thể không khả thi.

## 2. Ý tưởng của truncated BPTT

TBPTT chia chuỗi thành các đoạn liên tiếp có độ dài giới hạn \(K\), thường gọi là **truncation length** hoặc **backpropagation window**.

Ví dụ chuỗi 12 bước, \(K=4\):

~~~text
Thời gian:  1  2  3  4 | 5  6  7  8 | 9 10 11 12
Chunk:      [ chunk 1 ]  [ chunk 2 ]  [ chunk 3 ]
Forward:    --------->   --------->   --------->
Backward:   <---------   <---------   <---------
Detach:                  ^            ^
~~~

Tại mỗi ranh giới:

1. Trạng thái cuối chunk trước được chuyển làm trạng thái đầu chunk sau.
2. Trạng thái được detach khỏi đồ thị autograd.
3. Forward tiếp tục với giá trị trạng thái đó.
4. Loss trong chunk mới được backpropagate qua tối đa \(K\) bước trong chunk.

### 2.1. Giữ state, cắt graph

Giả sử chunk đầu tạo ra trạng thái cuối:

\[
\mathbf h_{K}=f_\theta(\mathbf x_K,\ldots,f_\theta(\mathbf x_1,\mathbf h_0)).
\]

Chunk tiếp theo bắt đầu từ:

\[
\mathbf h_{K+1}=f_\theta(\mathbf x_{K+1},\mathbf h_K).
\]

Trong TBPTT, ta truyền giá trị \(\mathbf h_K\) sang chunk sau nhưng dùng:

\[
\boxed{
\tilde{\mathbf h}_K=\operatorname{stopgrad}(\mathbf h_K).
}
\]

Stop-gradient có nghĩa là giá trị tensor được giữ nguyên trong forward, nhưng autograd không tính gradient đi ngược qua phép tính đã tạo tensor đó.

Do vậy, chunk sau có thể sử dụng thông tin đã được nén vào hidden state từ quá khứ, nhưng loss ở chunk sau không thể truyền gradient qua ranh giới để điều chỉnh trực tiếp các phép tính tạo ra \(\mathbf h_K\).

Đây là khác biệt cốt lõi giữa **forward context** và **gradient horizon**:

- Forward context: trạng thái có thể mang thông tin từ nhiều chunk trước.
- Gradient horizon: số bước thời gian mà gradient có thể đi ngược qua graph hiện tại, thường tối đa \(K\).

### 2.2. Công thức gradient bị cắt

Với loss tại bước \(t\), BPTT đầy đủ có thể truyền gradient đến các bước trước đó trong toàn chuỗi. TBPTT độ dài \(K\) chỉ giữ các đường gradient về những trạng thái trong cửa sổ:

\[
\boxed{
\frac{\partial L_t}{\partial\mathbf h_k}=0
\quad\text{qua graph bị detach nếu } k
\text{ nằm trước ranh giới chunk gần nhất.}
}
\]

Trong một chunk bắt đầu tại \(s\) và kết thúc tại \(s+K-1\), loss của chunk có thể truyền gradient qua các phép tính từ \(\mathbf h_s\) đến trạng thái cuối chunk. Trạng thái đầu \(\mathbf h_{s-1}\) được xem như một tensor đầu vào cố định đối với backward của chunk đó.

Vì vậy, TBPTT không phải phép tính gradient đầy đủ được chia nhỏ về mặt bộ nhớ; nó **thay đổi gradient bằng cách cắt các phụ thuộc đạo hàm qua ranh giới**.

## 3. BPTT đầy đủ, TBPTT và cửa sổ độc lập

Ba cách huấn luyện dễ bị nhầm:

| Cách huấn luyện | Chia chuỗi? | Trạng thái giữa các chunk | Gradient qua ranh giới? |
|---|---|---|---|
| Full BPTT | Không, hoặc giữ graph liên tục toàn chuỗi | Tiếp tục | Có, qua toàn bộ chuỗi |
| TBPTT | Có, theo chunk | Truyền hidden/cell state sang chunk sau | Không, detach tại ranh giới |
| Huấn luyện cửa sổ độc lập | Có, tạo nhiều cửa sổ riêng | Thường reset state ở đầu mỗi cửa sổ | Không, và không mang state từ cửa sổ trước |

Huấn luyện cửa sổ độc lập có thể phù hợp khi mỗi window thực sự là một mẫu độc lập hoặc khi muốn giới hạn ngữ cảnh đầu vào. Nhưng nếu dữ liệu là một stream liên tục, reset state ở mọi window sẽ làm mất thông tin forward từ các đoạn trước.

TBPTT giữ trạng thái tuần tự qua chunk, vì thế phù hợp hơn khi muốn huấn luyện stream dài mà không giữ toàn bộ graph.

### 3.1. Ví dụ khác biệt

Một mô hình dự báo cảm biến theo chuỗi:

\[
x_1,x_2,\ldots,x_{10000}.
\]

Nếu dùng cửa sổ độc lập dài 100 và reset hidden state ở đầu mỗi cửa sổ, dự đoán trong window thứ hai không có hidden state được xây từ window thứ nhất.

Nếu dùng TBPTT với \(K=100\), hidden state cuối chunk 1 được chuyển sang chunk 2. Dự đoán ở chunk 2 vẫn có thể phản ánh trạng thái đã tích lũy từ quá khứ, nhưng gradient của loss chunk 2 không quay ngược qua 100 bước của chunk 1.

## 4. Truncation length K và trade-off

\(K\) là số bước tối đa mà gradient được phép đi ngược trong một chunk. Chọn \(K\) ảnh hưởng đến bộ nhớ, thời gian mỗi lần backward và khả năng học phụ thuộc dài hạn.

| K | Đặc điểm | Rủi ro/cân nhắc |
|---:|---|---|
| Nhỏ | Graph ngắn, bộ nhớ thấp, cập nhật thường xuyên | Gradient không gán credit cho sự kiện cách xa quá K bước. |
| Trung bình | Cân bằng chi phí và độ dài phụ thuộc | Cần chọn dựa trên độ dài pattern trong dữ liệu. |
| Lớn | Gradient đi qua nhiều bước hơn, gần full BPTT hơn | Bộ nhớ và chi phí backward tăng; gradient vẫn có thể vanishing/exploding. |
| Bằng toàn chuỗi | Tương đương full BPTT về truncation | Không còn lợi ích cắt graph theo thời gian. |

### 4.1. K nhỏ có thể bỏ lỡ quan hệ dài hạn

Giả sử nhãn ở thời điểm \(t\) phụ thuộc vào một sự kiện xảy ra ở \(t-500\). Nếu \(K=100\), loss tại \(t\) không truyền gradient qua toàn bộ đường tính toán về thời điểm \(t-500\).

Hidden state tại \(t-1\) vẫn có thể chứa thông tin sự kiện cũ, nhưng mô hình không nhận được gradient trực tiếp từ loss hiện tại để điều chỉnh cách mã hóa sự kiện đó ở quá khứ. Nó chỉ nhận gradient từ loss trong những chunk mà sự kiện và hậu quả cùng nằm trong một cửa sổ.

### 4.2. K lớn không tự động giải quyết vanishing gradient

Tăng \(K\) mở rộng đường gradient, nhưng tích Jacobian vẫn có thể suy giảm hoặc tăng mạnh. Vì vậy:

- TBPTT kiểm soát độ dài graph.
- Gradient clipping giúp hạn chế exploding gradients.
- GRU/LSTM và thiết kế gate hỗ trợ luồng thông tin.
- Initialization, normalization, learning rate và loss scaling vẫn quan trọng.
- Kiến trúc attention có thể cung cấp đường truy cập thông tin khác, nhưng có chi phí và giới hạn context riêng.

Không nên coi tăng K là cách chữa mọi vấn đề học phụ thuộc dài hạn.

### 4.3. Chọn K theo dữ liệu và tài nguyên

Có thể thử một dải K, ví dụ 32, 64, 128, 256 bước, nhưng các giá trị chỉ là điểm khởi đầu minh họa. Cần xem:

- Độ dài pattern cần học.
- Thời gian giữa tín hiệu và nhãn.
- Kích thước hidden state và số layer.
- Batch size và GPU memory.
- Gradient norm, tốc độ hội tụ và validation metric.
- Độ dài chuỗi thật và cách cắt chunk.
- Mức độ phụ thuộc dài hạn trong ứng dụng.

Chọn K bằng validation hoặc thiết kế thí nghiệm; không chọn bằng test metric.

## 5. TBPTT cho GRU bằng PyTorch

Ví dụ sau dùng GRU để dự đoán nhãn ở từng bước thời gian. Input có shape \([B,T,F]\), target có shape \([B,T]\). Ta chia chiều thời gian thành các chunk liên tiếp, giữ hidden state và detach tại ranh giới.

### 5.1. Định nghĩa mô hình

~~~python
import torch
from torch import nn

class GRUSequenceTagger(nn.Module):
    def __init__(
        self,
        input_size: int,
        hidden_size: int,
        num_classes: int,
        num_layers: int = 1,
    ):
        super().__init__()
        self.gru = nn.GRU(
            input_size=input_size,
            hidden_size=hidden_size,
            num_layers=num_layers,
            batch_first=True,
        )
        self.head = nn.Linear(hidden_size, num_classes)

    def forward(self, x, hidden=None):
        # x: [batch, time, input_size]
        features, hidden = self.gru(x, hidden)
        logits = self.head(features)
        return logits, hidden
~~~

Với batch_first=True, input và output sequence có thứ tự chiều \([B,T,\ldots]\). Hidden state của GRU vẫn có shape:

\[
[num\_layers,\ B,\ hidden\_size].
\]

### 5.2. Vòng lặp TBPTT

~~~python
import torch.nn.functional as F

model = GRUSequenceTagger(
    input_size=12,
    hidden_size=64,
    num_classes=5,
).to(device)

optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)
chunk_len = 64

model.train()
hidden = None

# x: [B, T, 12], y: [B, T]
for start in range(0, x.size(1), chunk_len):
    end = min(start + chunk_len, x.size(1))

    x_chunk = x[:, start:end].to(device)
    y_chunk = y[:, start:end].to(device)

    optimizer.zero_grad(set_to_none=True)

    logits, hidden = model(x_chunk, hidden)

    loss = F.cross_entropy(
        logits.reshape(-1, logits.size(-1)),
        y_chunk.reshape(-1),
    )

    loss.backward()

    torch.nn.utils.clip_grad_norm_(
        model.parameters(),
        max_norm=1.0,
    )

    optimizer.step()

    # Giữ giá trị state cho chunk tiếp theo,
    # nhưng cắt graph để backward không đi qua chunk cũ.
    hidden = hidden.detach()
~~~

Điểm quan trọng nằm ở dòng detach hidden state sau mỗi chunk:

- Không khởi tạo lại hidden bằng None ở mỗi vòng.
- Không giữ graph của chunk trước.
- Không detach trước khi tính loss chunk hiện tại.
- Optimizer cập nhật tham số sau backward của chunk hiện tại.

Trong ví dụ này, mỗi chunk tạo một optimizer step. Đây là một cách triển khai TBPTT phổ biến; có thể gom gradient qua vài chunk rồi mới step, nhưng nếu vẫn detach state tại từng ranh giới thì gradient vẫn bị truncate theo K.

### 5.3. Tính loss khi có padding

Nếu chuỗi trong batch có độ dài khác nhau, target thường được padding bằng một ignore_index. Không tính loss trên các vị trí padding:

~~~python
ignore_index = -100

flat_logits = logits.reshape(-1, logits.size(-1))
flat_targets = y_chunk.reshape(-1)

valid = flat_targets.ne(ignore_index)

if valid.any():
    loss = F.cross_entropy(
        flat_logits[valid],
        flat_targets[valid],
    )
    loss.backward()
    torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
    optimizer.step()

# Dù chunk không có target hợp lệ, vẫn cần giữ state forward
# nếu nó thuộc cùng một stream và chunk tiếp theo sẽ tiếp tục stream đó.
hidden = hidden.detach()
~~~

Trong code thực tế, cần xử lý trường hợp chunk không có target hợp lệ: không gọi backward/step với loss rỗng hoặc NaN, nhưng vẫn có thể cần chuyển trạng thái forward. Với chuỗi có độ dài khác nhau, phải đảm bảo hidden state của mẫu đã kết thúc không bị dùng tiếp như thể nó thuộc cùng sequence.

### 5.4. TBPTT với LSTM

LSTM trả về cặp \((h,c)\), gồm hidden state và cell state. Cần detach **cả hai**:

~~~python
def detach_lstm_state(state):
    h, c = state
    return h.detach(), c.detach()

# logits, state = model(x_chunk, state)
# ... backward và optimizer.step() ...
# state = detach_lstm_state(state)
~~~

Nếu chỉ detach hidden state mà quên cell state, graph vẫn có thể được giữ qua nhánh cell state và làm tăng bộ nhớ hoặc khiến gradient vượt qua ranh giới ngoài dự kiến.

## 6. Quản lý trạng thái giữa các chunk và batch

TBPTT chỉ đúng khi hidden state được chuyển tiếp theo đúng sequence. Đây là một nguồn lỗi triển khai thường gặp.

### 6.1. Stateful batching

Trong stateful batching, mỗi hàng batch đại diện cho một stream/sequence liên tục. Ví dụ batch có 4 stream:

~~~text
Chunk 1:
row 0 -> stream A, steps 1..64
row 1 -> stream B, steps 1..64
row 2 -> stream C, steps 1..64
row 3 -> stream D, steps 1..64

Chunk 2:
row 0 -> stream A, steps 65..128
row 1 -> stream B, steps 65..128
row 2 -> stream C, steps 65..128
row 3 -> stream D, steps 65..128
~~~

Hidden state ở row 0 của chunk 1 phải được chuyển sang row 0 của chunk 2 vì chúng cùng stream A. Nếu thứ tự stream thay đổi mà hidden state không được sắp xếp lại tương ứng, mô hình sẽ nhận trạng thái của sequence khác.

### 6.2. Khi nào phải reset state?

Reset state khi bắt đầu một sequence độc lập mới, chẳng hạn:

- Bắt đầu một văn bản mới nếu không muốn mô hình mang ngữ cảnh từ văn bản trước.
- Bắt đầu một bản ghi âm mới.
- Bắt đầu một chuỗi sensor độc lập.
- Một stream kết thúc và batch slot được gán cho sequence mới.
- Có ranh giới tài liệu trong language modeling mà protocol yêu cầu reset.

Không reset chỉ vì bắt đầu chunk tiếp theo của cùng một sequence. Ngược lại, không giữ state qua ranh giới hai mẫu độc lập nếu chúng không có quan hệ tuần tự.

### 6.3. Shuffling và state

Có thể shuffle **các sequence độc lập** ở cấp sample rồi xử lý từng sequence từ đầu. Nhưng không được shuffle các chunk của cùng một stream trong khi vẫn dùng hidden state tuần tự như thể chúng liền nhau.

Nếu DataLoader trả về các chunk ngẫu nhiên không có quan hệ nối tiếp, hãy khởi tạo state phù hợp cho từng chunk hoặc thiết kế lại sampling. Không thể dùng stateful TBPTT đúng nếu không biết chunk nào nối tiếp chunk nào.

### 6.4. Chuỗi có độ dài khác nhau

Với batch có sequence kết thúc ở các thời điểm khác nhau:

- Dùng padding/mask để bỏ loss ở vị trí không hợp lệ.
- Theo dõi chiều dài thực của từng sequence.
- Reset state cho mẫu đã kết thúc trước khi batch slot nhận sequence mới.
- Không để padding cập nhật hidden state theo cách làm nhiễm chunk tiếp theo nếu state được giữ lại.
- Có thể dùng packed sequences hoặc xử lý từng stream theo lịch phù hợp.

Mask loss và mask state là hai vấn đề khác nhau. ignore_index chỉ loại vị trí khỏi loss; nó không tự ngăn RNN cập nhật hidden state qua token padding.

## 7. Cách tính loss và optimizer step

Có nhiều cách tổ chức cập nhật trong TBPTT.

### 7.1. Một optimizer step mỗi chunk

Cách đơn giản:

1. Forward chunk.
2. Tính loss chunk.
3. Backward.
4. Clip gradient nếu cần.
5. Optimizer step.
6. Detach state.
7. Chuyển sang chunk sau.

Ưu điểm là graph được giải phóng sau mỗi chunk và cập nhật thường xuyên. Nhưng tham số có thể thay đổi sau từng chunk; hidden state được tạo từ tham số trước bước cập nhật rồi dùng làm state đầu vào cho chunk sau. Đây là đặc điểm của kiểu huấn luyện online TBPTT, không phải phép tính gradient toàn chuỗi với một bộ tham số cố định.

### 7.2. Accumulate gradient qua nhiều chunk

Có thể chạy backward cho nhiều chunk, detach state sau từng chunk, nhưng chỉ optimizer step sau một nhóm chunk. Khi đó:

- Mỗi chunk vẫn có gradient horizon giới hạn bởi ranh giới detach.
- Gradient từ các chunk có thể được cộng trước khi cập nhật.
- Tham số không đổi trong nhóm chunk đó.
- Peak memory graph vẫn chủ yếu gắn với chunk đang backward nếu mỗi chunk backward rồi giải phóng graph.

Ví dụ khái niệm:

~~~python
optimizer.zero_grad(set_to_none=True)

for chunk_index, (x_chunk, y_chunk) in enumerate(chunks):
    logits, hidden = model(x_chunk, hidden)
    loss = criterion(logits, y_chunk) / accumulation_steps
    loss.backward()

    hidden = hidden.detach()

    if (chunk_index + 1) % accumulation_steps == 0:
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()
        optimizer.zero_grad(set_to_none=True)
~~~

Đoạn mã chỉ là khung khái niệm; cần xử lý nhóm cuối chưa đủ accumulation_steps, loss reduction và padding để đảm bảo tỷ trọng token đúng. Detach vẫn cắt gradient qua ranh giới chunk dù optimizer chưa step.

### 7.3. Loss reduction và chunk cuối ngắn

Nếu chunk cuối chỉ có vài bước trong khi các chunk khác có K bước, dùng mean loss riêng cho từng chunk rồi optimizer step mỗi chunk có thể khiến chunk ngắn có trọng số cập nhật tương đương chunk dài.

Có thể cân nhắc:

- Cộng loss theo số token hợp lệ và chuẩn hóa theo tổng token trong nhóm update.
- Tích lũy gradient theo số token.
- Xử lý chunk cuối theo cách đã định trước và ghi rõ.
- Đảm bảo padding không góp vào mẫu số.

Không có một lựa chọn duy nhất cho mọi task; điều quan trọng là mục tiêu tối ưu được định nghĩa rõ và nhất quán giữa các thí nghiệm.

## 8. TBPTT và gradient clipping

TBPTT và gradient clipping giải quyết hai vấn đề khác nhau:

- **TBPTT:** giới hạn graph/độ dài gradient qua thời gian.
- **Gradient clipping:** giới hạn độ lớn gradient trước khi cập nhật tham số.

Với norm clipping:

\[
g\leftarrow g\cdot
\min\left(1,\frac{\tau}{\|g\|_2}\right),
\]

trong đó \(\tau\) là ngưỡng norm. Nếu norm vượt \(\tau\), gradient được co lại.

Clipping có thể giảm exploding gradients, nhưng không khôi phục gradient đã bị truncate hoặc biến gradient vanishing thành gradient hữu ích. TBPTT không thay thế clipping; clipping cũng không thay thế TBPTT.

## 9. Đánh giá ảnh hưởng của truncation length

Một thí nghiệm cơ bản có thể so sánh:

| Run | Truncation length K | Mục tiêu |
|---|---:|---|
| A | 32 | Chi phí thấp, gradient horizon ngắn |
| B | 64 | Mức trung gian |
| C | 128 | Gradient horizon dài hơn |
| D | 256 | Kiểm tra lợi ích khi mở rộng cửa sổ |
| E | Full BPTT nếu khả thi | Mốc tham chiếu gradient đầy đủ |

Các K là ví dụ để lập kế hoạch, cần thay theo độ dài và tài nguyên của task.

### 9.1. Giữ các yếu tố khác công bằng

Khi so K, cần cố định hoặc báo rõ:

- Dataset version và split.
- Kiến trúc, hidden size, số layer.
- Optimizer, learning rate và scheduler.
- Batch size hiệu dụng.
- Số token/time steps đã xử lý.
- Số optimizer updates và quy tắc accumulation.
- Seed và checkpoint selection.
- Cách xử lý chunk cuối, padding và state reset.
- Phần cứng, precision và giới hạn memory.

Cùng số epoch không nhất thiết cùng số optimizer steps nếu số chunk hoặc accumulation thay đổi. Nên báo cả lượng dữ liệu đã xử lý, số updates và thời gian.

### 9.2. Metric nên theo dõi

Tùy task:

- Language modeling: negative log-likelihood/perplexity trên token hợp lệ.
- Sequence tagging: token-level accuracy, macro-F1, span/entity F1.
- Forecasting: MAE/RMSE theo forecast horizon.
- Event detection: precision/recall theo event, false alarms và miss rate.
- Audio sequence: WER/CER hoặc metric theo frame/event phù hợp.

Ngoài metric chính, theo dõi:

- Peak GPU memory.
- Steps/second hoặc tokens/second.
- Wall-clock time đến chất lượng mục tiêu.
- Gradient norm và tỷ lệ NaN/Inf.
- Metric theo độ dài sequence.
- Metric theo khoảng cách giữa tín hiệu và target nếu biết.

### 9.3. Phân tích phụ thuộc dài hạn

Có thể tạo các slice theo:

- Sequence length.
- Khoảng cách thời gian giữa tín hiệu và nhãn.
- Tần suất sự kiện hiếm.
- Giai đoạn đầu/cuối chuỗi.
- Các mẫu cần ngữ cảnh dài.
- Sequence có reset, missing data hoặc gap.

Nếu K nhỏ làm metric giảm chủ yếu ở các mẫu cần ngữ cảnh dài, đó là dấu hiệu truncation length có thể quá ngắn cho nhiệm vụ. Nếu tăng K không cải thiện metric nhưng memory tăng mạnh, cần xem kiến trúc, dữ liệu, loss và optimizer thay vì cứ tăng K.

## 10. Áp dụng TBPTT theo loại dữ liệu

### 10.1. Văn bản và language modeling

Với language modeling theo stream token, mô hình dự đoán token tiếp theo. Một batch có thể chứa nhiều stream liên tục; hidden state được truyền giữa các đoạn token kế tiếp.

Cần chú ý:

- Token chunk phải liền nhau theo đúng thứ tự tài liệu/stream.
- Target thường được shift một bước so với input.
- Không truyền state qua ranh giới tài liệu nếu protocol yêu cầu reset.
- Padding và EOS phải được xử lý nhất quán.
- Perplexity tính trên token hợp lệ, không tính padding.
- Nếu batch slot đổi stream, phải reset hoặc ánh xạ lại state tương ứng.

TBPTT giới hạn gradient horizon theo token, nhưng hidden state vẫn có thể mang thông tin từ các chunk trước.

### 10.2. Âm thanh và chuỗi frame

Với âm thanh được biểu diễn thành frame hoặc feature theo thời gian, GRU/LSTM có thể xử lý stream dài. Chunking có thể giảm memory khi huấn luyện trên bản ghi dài.

Cần giữ liên tục:

- Thứ tự frame và timestamp.
- Sample rate, frame hop và cửa sổ phân tích.
- State giữa các chunk của cùng bản ghi.
- Nhãn frame/event và độ trễ nhãn.
- Mask cho padding và vùng im lặng nếu task yêu cầu.

Không cắt rời hoặc shuffle frame trong một stream rồi truyền hidden state như thể chúng nối tiếp nhau.

### 10.3. Chuỗi thời gian và dự báo

Với dự báo online, hidden state tại chunk mới tóm tắt quá khứ và được cập nhật theo quan sát mới. TBPTT phù hợp khi cần học từ stream dài nhưng không muốn giữ graph qua toàn bộ lịch sử.

Cần tránh leakage:

- Feature tại thời điểm t chỉ dùng thông tin đã có đến t.
- Target tương lai phải được align đúng với input.
- Chunk boundary không được làm target của chunk trước lẫn vào input sai thời điểm.
- Validation/test phải giữ thứ tự thời gian.
- State có thể được warm-up bằng lịch sử trước vùng đánh giá nếu protocol triển khai cho phép, nhưng không dùng nhãn tương lai.

### 10.4. Video và dữ liệu tuần tự đa phương thức

Một video có thể được xử lý thành chuỗi feature frame. TBPTT có thể áp dụng cho temporal RNN sau CNN encoder. Nếu mỗi chunk gồm các frame liên tiếp, hidden state chuyển qua chunk để giữ ngữ cảnh thời gian.

Với mô hình có CNN + RNN:

- CNN trích feature từng frame.
- RNN xử lý feature theo thời gian.
- TBPTT cắt gradient qua temporal recurrence.
- Gradient vẫn có thể cập nhật CNN từ các frame trong chunk hiện tại.
- Không có gradient từ loss chunk sau quay về CNN computation ở các chunk trước nếu state đã detach.

Đây là một hệ quả quan trọng: truncation có thể giới hạn cả khả năng gán credit qua thời gian cho encoder dùng chung.

## 11. Những giới hạn và tình huống cần cẩn thận

### 11.1. Phụ thuộc dài hơn K

Nếu nhiệm vụ yêu cầu kết nối sự kiện ở xa hơn K bước, gradient không thể trực tiếp gán credit qua toàn bộ khoảng cách đó trong một chunk. Hidden state có thể mang thông tin, nhưng mô hình phải học cách giữ thông tin dựa trên tín hiệu gradient ở các đoạn ngắn hơn.

### 11.2. Bidirectional RNN

RNN hai chiều xử lý chuỗi theo cả hướng thuận và ngược. Không thể áp dụng streaming TBPTT đơn giản bằng cách chỉ truyền state tiến qua chunk, vì trạng thái chiều ngược phụ thuộc các bước tương lai.

Có thể huấn luyện bidirectional RNN trên các cửa sổ có đủ ngữ cảnh hai phía hoặc thiết kế truncation riêng cho từng hướng, nhưng phải xác định rõ ngữ cảnh và ranh giới. Không nên coi ví dụ stateful unidirectional bên trên là code trực tiếp cho mọi bidirectional model.

### 11.3. State bị nhiễm giữa các sequence

Nếu hidden state của mẫu A được truyền vào mẫu B, mô hình có thể học từ dữ liệu không liên quan và metric trở nên khó diễn giải. Đây là lỗi nghiêm trọng trong stateful batching.

Giải pháp là gắn state với sequence ID, reset tại ranh giới và đảm bảo thứ tự batch ổn định hoặc reorder state tương ứng.

### 11.4. Chunk boundary tạo bias

Nếu pattern quan trọng thường bắt đầu ngay trước ranh giới và kết thúc ngay sau ranh giới, gradient bị cắt có thể làm mô hình học khó hơn. Có thể thử:

- Tăng K.
- Thay đổi vị trí bắt đầu chunk qua epoch hoặc stream.
- Dùng overlap ở input nhưng xác định rõ vùng loss để tránh tính lặp không chủ đích.
- Thiết kế chunk theo sự kiện nếu điều đó phù hợp với nhiệm vụ.

Nếu dùng overlap, phải tránh tính loss trùng cho cùng token/frame nhiều lần trừ khi đó là chủ đích.

### 11.5. Optimizer step và state stale

Trong kiểu step sau mỗi chunk, hidden state được tạo bằng tham số trước update nhưng được đưa vào chunk sau sau khi tham số đã cập nhật. State này không được tính lại với tham số mới. Đây là một xấp xỉ thường gặp trong online TBPTT.

Nếu điều này gây vấn đề, có thể điều chỉnh cách tổ chức update, giảm tần suất optimizer step hoặc thiết kế lại sampling; cần benchmark thay vì mặc định state phải được tái tính toàn bộ.

## 12. TBPTT so với các kỹ thuật giảm bộ nhớ khác

| Kỹ thuật | Cách giảm memory | Có cắt gradient qua thời gian không? | Trade-off |
|---|---|---|---|
| TBPTT | Giữ graph trong chunk K rồi detach state | Có, tại ranh giới chunk | Gradient là xấp xỉ, giới hạn credit assignment. |
| Gradient checkpointing | Không lưu một số activation, tính lại khi backward | Không nhất thiết | Tốn thêm compute, có thể giữ gradient đầy đủ qua vùng checkpoint. |
| Mixed precision | Dùng dtype thấp hơn cho một số phép toán | Không | Giảm memory/compute nhưng cần kiểm tra numerical stability. |
| Smaller batch | Giảm số sequence song song | Không | Ít mẫu mỗi update, có thể thay đổi tối ưu. |
| Truncated input windows độc lập | Chỉ đưa một cửa sổ vào model và reset state | Có, đồng thời mất forward context trước window | Đơn giản nhưng khác TBPTT stateful. |

Gradient checkpointing và TBPTT không tương đương. Checkpointing thường đổi cách lưu/tính lại activation để tiết kiệm bộ nhớ mà vẫn giữ đường gradient theo graph được định nghĩa. TBPTT chủ động cắt graph nên thay đổi gradient.

## 13. Quy trình triển khai và kiểm tra

1. **Xác định sequence:** một stream là gì, khi nào bắt đầu/kết thúc, state có được truyền qua sample không?
2. **Chọn K ban đầu:** dựa trên pattern thời gian, memory và kích thước mô hình.
3. **Tổ chức chunk:** bảo đảm các chunk liên tiếp và đúng thứ tự.
4. **Forward:** truyền hidden/cell state từ chunk trước.
5. **Loss:** tính trên target hợp lệ của chunk hiện tại, loại padding.
6. **Backward:** chỉ qua graph của chunk hiện tại.
7. **Clip/update:** nếu dùng clipping, áp dụng trước optimizer step.
8. **Detach:** detach toàn bộ state (GRU hidden hoặc cả LSTM hidden/cell).
9. **Reset đúng chỗ:** reset khi bắt đầu sequence độc lập, không reset tại ranh giới chunk của cùng stream.
10. **Validation:** eval/no-grad, giữ state qua chunk và reset đúng ranh giới.
11. **Benchmark:** metric, memory, throughput, gradient norm và slice theo độ dài/phụ thuộc.
12. **Lưu cấu hình:** K, state policy, chunking, seed, optimizer steps và dataset version.

### 13.1. Kiểm tra shape và state detach

~~~python
# Sau forward của GRU:
logits, hidden = model(x_chunk, hidden)

# State có thể mang graph của chunk hiện tại.
if hidden.grad_fn is not None:
    print("State is connected to the current chunk graph")

hidden = hidden.detach()
assert hidden.grad_fn is None
assert not hidden.requires_grad

# Với LSTM:
# hidden_state, cell_state = state
# state = (hidden_state.detach(), cell_state.detach())
~~~

Ở chunk đầu tiên, hidden có thể được khởi tạo bằng zeros và có thể không có grad_fn; vì vậy kiểm tra trước detach chỉ mang tính minh họa. Điều cần xác nhận sau detach là state không còn graph nối về chunk trước.

### 13.2. Kiểm tra state continuity

Một kiểm tra hữu ích là chạy một sequence liên tục qua các chunk và so sánh:

- Cách A: forward liên tiếp qua chunk, truyền state.
- Cách B: reset state tại mỗi chunk.

Hai cách thường cho output khác nhau sau chunk đầu vì cách B bỏ mất forward context. Nếu code TBPTT vô tình reset state ở mỗi vòng, mô hình đang hoạt động gần giống huấn luyện cửa sổ độc lập.

## 14. Bài tập tự luyện

**Bài 1 — Phân biệt state và graph.** Một GRU xử lý 1.000 bước với \(K=100\). Sau chunk đầu, hidden state được truyền sang chunk hai rồi detach. Thông tin từ 100 bước đầu có thể ảnh hưởng đến forward output ở chunk hai không? Loss chunk hai có gradient quay về phép tính hidden state trong chunk một không? Giải thích.

**Bài 2 — Số chunk.** Chuỗi dài \(T=1.050\), truncation length \(K=128\). Có bao nhiêu chunk? Độ dài chunk cuối là bao nhiêu?

**Bài 3 — Gradient horizon.** Một nhãn tại bước \(t\) phụ thuộc mạnh vào sự kiện tại \(t-250\). Nếu dùng \(K=100\), loss tại \(t\) có thể backpropagate trực tiếp qua sự kiện đó không? Hidden state vẫn có thể mang thông tin từ sự kiện không? Nêu khác biệt.

**Bài 4 — GRU và LSTM.** Khi detach state giữa các chunk, GRU cần detach tensor nào? LSTM cần detach những tensor nào? Vì sao bỏ quên cell state có thể khiến graph vẫn tồn tại?

**Bài 5 — Stateful batching.** Batch row 0 chứa stream A trong chunk đầu. Ở chunk tiếp theo, DataLoader đưa stream C vào row 0 nhưng code vẫn truyền hidden state row 0 cũ. Lỗi gì xảy ra? Cách tổ chức state nào giúp tránh?

**Bài 6 — Loss với padding.** Một chunk có 64 time steps nhưng chỉ 50 target hợp lệ, 14 vị trí padding. Nếu tính cross-entropy trên cả 64 vị trí mà không dùng ignore mask, điều gì có thể xảy ra? Hãy nêu cách sửa.

**Bài 7 — TBPTT và clipping.** Gradient norm thường vượt 100 trong khi clipping threshold là 1.0. Tăng K có giải quyết vấn đề này không? Nêu vai trò riêng của TBPTT và gradient clipping.

**Bài 8 — Thiết kế thí nghiệm.** Bạn huấn luyện GRU dự báo chuỗi sensor dài. Hãy đề xuất các giá trị K cần thử, metric chất lượng, metric tài nguyên và các slice để xác định liệu truncation quá ngắn có làm giảm khả năng học phụ thuộc dài hạn.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. Có thể. Hidden state giữ giá trị đã tích lũy từ chunk đầu nên ảnh hưởng forward ở chunk hai. Nhưng sau detach, loss chunk hai không truyền gradient qua graph đã tạo hidden state trong chunk một.
2. \(\lceil1050/128\rceil=9\) chunk. Tám chunk đầu có 128 bước, chunk cuối có \(1050-8\cdot128=26\) bước.
3. Với \(K=100\), gradient của loss tại t không đi trực tiếp qua 250 bước về sự kiện ở \(t-250\) nếu ranh giới detach nằm giữa. Hidden state có thể chứa dấu vết sự kiện đó, nhưng gradient hiện tại không quay về phép tính đã mã hóa nó.
4. GRU detach hidden state \(h\). LSTM detach cả hidden state \(h\) và cell state \(c\). Nếu chỉ detach một nhánh, nhánh còn lại có thể vẫn giữ graph qua thời gian.
5. Hidden state của stream A bị dùng nhầm cho stream C, gây nhiễm trạng thái giữa sequence. Cần gắn state với stream ID, giữ thứ tự batch ổn định hoặc reorder/reset state đúng khi slot thay đổi.
6. Padding có thể đóng góp loss sai và làm mô hình học nhãn giả tại vị trí không hợp lệ. Dùng ignore_index hoặc mask, chuẩn hóa loss theo số token hợp lệ.
7. Không. TBPTT giới hạn chiều dài graph; clipping giới hạn norm gradient. Giữ K hợp lý và clip gradient trước optimizer step; đồng thời kiểm tra learning rate, loss và dữ liệu.
8. Có thể thử K=32, 64, 128, 256 và full BPTT nếu khả thi. Đo MAE/RMSE theo horizon, memory đỉnh, tokens/steps per second, thời gian hội tụ, gradient norm. Phân slice theo khoảng cách từ tín hiệu đến target, độ dài chuỗi, sự kiện hiếm và giai đoạn đầu/cuối. Giữ split, seed, optimizer budget và state policy nhất quán.

</details>

## Ghi nhớ khi áp dụng

- **Full BPTT** giữ graph qua toàn chuỗi; chi phí activation memory tăng theo chiều dài chuỗi.
- **TBPTT** chia chuỗi thành chunk, truyền hidden/cell state về phía trước và detach tại ranh giới để cắt gradient.
- **Forward context có thể dài hơn K**, nhưng **gradient horizon** thường chỉ dài tối đa K bước trong chunk.
- **Không reset state tại mỗi chunk** của cùng một stream; chỉ reset khi bắt đầu sequence độc lập hoặc khi batch slot đổi sang stream khác.
- Với **LSTM**, phải detach cả hidden state và cell state. Với batch stateful, phải giữ đúng ánh xạ state với sequence ID.
- **K nhỏ** tiết kiệm memory nhưng có thể làm mất credit assignment cho phụ thuộc dài hạn; **K lớn** tốn tài nguyên và vẫn không tự giải quyết vanishing/exploding gradients.
- **Gradient clipping, checkpointing và TBPTT** giải quyết các vấn đề khác nhau; không thể thay thế trực tiếp cho nhau.
- Đánh giá TBPTT bằng cả metric nhiệm vụ, memory, throughput, độ ổn định và slice theo độ dài/phụ thuộc thời gian; chọn K trên validation và ghi rõ state/chunk policy.
