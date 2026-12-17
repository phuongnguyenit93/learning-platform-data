# Biểu diễn chuỗi, thứ tự và trạng thái ẩn trong mạng nơ-ron

> **Học phần:** **AI_DEEP_LEARNING** — chương **Mạng tuần tự**. Nhiều dữ liệu không chỉ gồm các giá trị riêng lẻ mà còn mang thông tin về **thứ tự và quan hệ theo thời gian hoặc vị trí**: từ trong câu, khung hình trong video, đoạn âm thanh, phép đo cảm biến và chuỗi sự kiện. Mạng tuần tự biểu diễn các phần tử theo thứ tự và cập nhật **trạng thái ẩn (hidden state)** để tích lũy ngữ cảnh. Bài học xây dựng nền tảng từ cách mã hóa chuỗi, recurrence và hidden state đến RNN, GRU, LSTM, xử lý độ dài biến thiên và các ràng buộc nhân quả.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Biểu diễn một chuỗi thành tensor và giải thích vai trò của batch, timestep, feature và sequence length.
2. Phân biệt thứ tự chuỗi với một tập hợp không có thứ tự; giải thích vì sao hoán vị phần tử có thể làm thay đổi ý nghĩa.
3. Mô tả recurrence và công thức cập nhật hidden state của RNN cơ bản.
4. Phân biệt hidden state, cell state, output theo từng bước và trạng thái cuối chuỗi.
5. So sánh RNN thường, GRU và LSTM ở mức cơ chế cổng, khả năng lưu thông tin và chi phí tính toán.
6. Chọn cách đọc đầu ra cho bài toán many-to-one, one-to-many và many-to-many.
7. Xử lý chuỗi có độ dài khác nhau bằng padding, mask và packed sequence.
8. Nhận diện khi nào bidirectional RNN phù hợp và khi nào nó gây rò rỉ thông tin tương lai.
9. Giải thích Backpropagation Through Time (BPTT), vanishing/exploding gradients và truncated BPTT.
10. Xây dựng một bộ phân loại chuỗi bằng GRU trong PyTorch và kiểm tra shape, loss, padding cùng trạng thái ẩn.

## 2. Chuỗi là gì và biểu diễn như thế nào?

Một chuỗi có thứ tự gồm \(T\) phần tử:

\[
X=(x_1,x_2,\ldots,x_T).
\]

Mỗi \(x_t\) là một vector đặc trưng tại bước \(t\). Tùy miền dữ liệu, một phần tử có thể là:

- **Văn bản:** token ID, embedding của token hoặc vector đặc trưng ngôn ngữ.
- **Âm thanh:** frame phổ, vector MFCC/log-mel hoặc embedding của một đoạn waveform.
- **Chuỗi thời gian:** vector gồm các phép đo tại thời điểm \(t\), chẳng hạn nhiệt độ, áp suất và độ rung.
- **Video:** feature vector của frame hoặc clip nhỏ theo thứ tự thời gian.
- **Đồ thị động:** đặc trưng của một sự kiện, nút hoặc snapshot đồ thị tại thời điểm \(t\).

Nếu mỗi phần tử có \(F\) đặc trưng, ta có thể viết:

\[
x_t\in\mathbb R^F,\qquad
X\in\mathbb R^{T\times F}.
\]

Trong một batch gồm \(B\) chuỗi có cùng độ dài \(T\), tensor thường có shape:

\[
X_{\mathrm{batch}}\in\mathbb R^{B\times T\times F}.
\]

Ba trục có ý nghĩa khác nhau:

| Trục | Ký hiệu | Ý nghĩa |
| --- | --- | --- |
| Batch | \(B\) | Số chuỗi được xử lý cùng lúc |
| Time | \(T\) | Số bước/phần tử trong mỗi chuỗi |
| Feature | \(F\) | Số chiều biểu diễn tại mỗi bước |

Trong PyTorch, nếu dùng **batch_first=True**, input của RNN/GRU/LSTM có dạng [B, T, F]. Nếu không, mặc định thường là [T, B, F]. Phải thống nhất quy ước này giữa DataLoader, model và phần tính loss.

### 2.1. Chuỗi có thứ tự khác với tập hợp

Xét hai câu:

- “Con chó đuổi con mèo.”
- “Con mèo đuổi con chó.”

Chúng có các token gần như giống nhau nhưng thứ tự khác và vai trò ngữ nghĩa khác. Với chuỗi thời gian, hai giá trị 10 và 20 theo thứ tự tăng có thể mô tả xu hướng khác với 20 rồi 10.

Một phép hoán vị \(P\) trên phần tử chuỗi thường tạo ra chuỗi mới:

\[
P(X)=(x_{\pi(1)},x_{\pi(2)},\ldots,x_{\pi(T)}).
\]

Trong nhiều tác vụ tuần tự:

\[
f(P(X))\ne f(X).
\]

Điều này khác với một số mô hình xử lý tập hợp, nơi thứ tự đầu vào không nên ảnh hưởng đến dự đoán. Tuy nhiên, không phải mọi bài toán chuỗi đều nhạy với mọi phép dịch: một tác vụ phân loại âm thanh có thể không phụ thuộc vị trí chính xác của một âm tiết trong cửa sổ, nhưng vẫn phụ thuộc thứ tự các âm tiết.

### 2.2. Thời gian, vị trí và khoảng cách giữa các bước

Chỉ số \(t\) thể hiện thứ tự, nhưng không nhất thiết cho biết khoảng cách thời gian thực. Ví dụ chuỗi cảm biến có thể lấy mẫu mỗi giây hoặc có khoảng trống 10 phút giữa hai quan sát. Nếu khoảng cách thời gian ảnh hưởng đến động lực hệ thống, cần đưa delta-time, timestamp hoặc đặc trưng thời gian vào input.

Với văn bản, vị trí token có thể quan trọng ngay cả khi các token giống nhau. Với chuỗi thời gian không đều, chỉ dùng thứ tự mẫu có thể làm mất thông tin về thời gian trôi qua. Vì vậy, biểu diễn chuỗi cần xác định **đơn vị của một bước** và ý nghĩa của khoảng cách giữa các bước.

### 2.3. Mã hóa từng phần tử

Mạng tuần tự thường không nhất thiết nhận dữ liệu thô trực tiếp. Một pipeline có thể gồm:

~~~text
Dữ liệu thô
   -> phân đoạn / tokenization / feature extraction
   -> vector x1, x2, ..., xT
   -> sequence encoder
   -> hidden states h1, h2, ..., hT
   -> pooling hoặc prediction head
   -> dự đoán
~~~

Ví dụ văn bản thường chuyển token ID thành embedding:

\[
x_t=E[v_t],
\]

trong đó \(v_t\) là ID token và \(E\) là embedding matrix. Với âm thanh, mỗi \(x_t\) có thể là vector log-mel của một frame; với chuỗi cảm biến, \(x_t\) là các phép đo cùng timestamp.

Cần ghi rõ feature extraction có dùng thông tin tương lai hay không. Một phép biến đổi cửa sổ âm thanh có thể dùng frame ở cả hai phía của thời điểm hiện tại; điều đó có thể phù hợp cho phân loại toàn đoạn nhưng không phù hợp cho streaming real-time.

## 3. Recurrence và trạng thái ẩn

### 3.1. Ý tưởng cập nhật trạng thái

Mạng tuần tự xử lý từng phần tử theo thứ tự. Ở bước \(t\), nó nhận input hiện tại \(x_t\) và trạng thái trước đó \(h_{t-1}\), rồi tạo trạng thái mới:

\[
\boxed{h_t=f_\theta(x_t,h_{t-1})}.
\]

Ký hiệu:

- \(x_t\): input tại bước hiện tại;
- \(h_{t-1}\): thông tin được truyền từ các bước trước;
- \(h_t\): hidden state mới;
- \(\theta\): tham số được chia sẻ qua các bước thời gian.

Cùng một hàm \(f_\theta\) được áp dụng tại mọi timestep. Nhờ vậy, mô hình có thể xử lý chuỗi dài ngắn khác nhau mà không cần một bộ trọng số riêng cho từng vị trí.

Trạng thái ban đầu \(h_0\) thường được đặt bằng zero, được học như tham số hoặc được truyền từ đoạn trước trong một hệ thống stateful. Nếu mỗi chuỗi là một ví dụ độc lập, trạng thái phải được khởi tạo/reset đúng cách để không mang thông tin từ mẫu trước sang mẫu sau.

### 3.2. RNN cơ bản

Một RNN vanilla thường dùng:

\[
a_t=W_xx_t+W_hh_{t-1}+b_h,
\]

\[
h_t=\tanh(a_t),
\]

\[
o_t=W_yh_t+b_y.
\]

Trong đó \(W_x\) ánh xạ input vào không gian hidden, \(W_h\) kết nối trạng thái trước, còn \(W_y\) ánh xạ hidden state sang output. Nếu dùng softmax cho phân loại, xác suất lớp là:

\[
p(y_t\mid x_{1:t})=\operatorname{softmax}(o_t).
\]

Điểm quan trọng là \(h_t\) phụ thuộc đệ quy vào \(x_t\) và \(h_{t-1}\), nên nó có thể mang thông tin từ quá khứ:

\[
h_t=f_\theta(x_t,f_\theta(x_{t-1},\ldots,f_\theta(x_1,h_0))).
\]

Không cần mở rộng công thức này thành một mạng có tầng riêng cho mỗi timestep; khi triển khai, các bước dùng chung \(W_x,W_h,b_h\).

### 3.3. Hidden state là bản tóm tắt có giới hạn

Có thể xem \(h_t\) là một **bản tóm tắt học được của ngữ cảnh đã đọc đến bước \(t\)**. Nhưng không nên hiểu nó là bộ nhớ hoàn hảo lưu nguyên vẹn mọi phần tử trước đó.

- Hidden dimension nhỏ có thể tạo nút thắt thông tin.
- Thông tin cũ có thể bị suy giảm qua nhiều lần cập nhật.
- Mô hình có thể học lưu thông tin quan trọng cho nhiệm vụ, nhưng không bảo đảm giữ mọi chi tiết.
- Cùng một hidden vector có thể mã hóa nhiều yếu tố đan xen, không nhất thiết mỗi chiều có một ý nghĩa con người dễ diễn giải.

Đối với chuỗi dài, khả năng duy trì thông tin dài hạn trở thành thách thức chính của RNN thường.

### 3.4. Tham số được chia sẻ theo thời gian

Nếu một RNN xử lý 100 bước, nó không có 100 bộ ma trận \(W_x,W_h\) khác nhau. Cùng tham số được tái sử dụng:

~~~text
x1 -> [RNN cell] -> h1
                    |
x2 -> [RNN cell] -> h2
                    |
x3 -> [RNN cell] -> h3
                    |
...                 ...
                    |
xT -> [RNN cell] -> hT
~~~

Sơ đồ “unroll theo thời gian” chỉ biểu diễn cách tính toán; các cell là những lần áp dụng cùng một hàm tham số. Điều này giúp mô hình dùng được với chuỗi độ dài khác nhau và giảm số tham số so với một mạng fully connected có trọng số riêng cho từng vị trí.

## 4. Hidden state, output và các kiểu ánh xạ chuỗi

Không phải bài toán nào cũng chỉ dùng trạng thái cuối \(h_T\). Cần phân biệt **trạng thái bên trong encoder** với **đầu ra được đưa tới loss hoặc downstream head**.

### 4.1. Many-to-one

Nhiều phần tử đầu vào tạo một dự đoán cấp chuỗi:

~~~text
x1 -> x2 -> x3 -> ... -> xT
 \________________________/
             |
      sequence prediction
~~~

Ví dụ:

- phân loại cảm xúc câu;
- phân loại một đoạn âm thanh;
- dự đoán trạng thái máy từ cửa sổ cảm biến;
- phân loại một chuỗi hành động.

Cách đơn giản là dùng \(h_T\) làm biểu diễn chuỗi:

\[
z=h_T,\qquad \hat y=g_\phi(z).
\]

Một số lựa chọn khác là mean/max pooling trên tất cả hidden states, attention pooling hoặc kết hợp nhiều vị trí. Dùng \(h_T\) tiện lợi nhưng có thể tạo nút thắt nếu chuỗi rất dài hoặc thông tin quan trọng xuất hiện xa cuối chuỗi.

### 4.2. Many-to-many: dự đoán tại mỗi bước

Mỗi phần tử đầu vào tạo một output tương ứng:

~~~text
x1 -> x2 -> x3 -> ... -> xT
 |     |     |           |
y1    y2    y3          yT
~~~

Ví dụ:

- gán nhãn token trong câu;
- nhận diện hoạt động theo frame;
- phát hiện sự kiện trong âm thanh;
- dự đoán giá trị hoặc trạng thái ở mỗi timestep.

Khi đó mô hình dùng chuỗi hidden states:

\[
H=(h_1,h_2,\ldots,h_T),
\qquad \hat y_t=g_\phi(h_t).
\]

Loss có thể tính tại mọi timestep hợp lệ; padding phải được mask để không đóng góp vào loss.

### 4.3. One-to-many

Một vector đầu vào hoặc context tạo ra một chuỗi output:

~~~text
context
   |
sequence decoder
   |
y1 -> y2 -> y3 -> ... -> yT
~~~

Ví dụ sinh mô tả, sinh chuỗi hành động hoặc tạo tín hiệu theo thời gian. Decoder thường có hidden state được khởi tạo từ context và dự đoán từng bước; output trước có thể được đưa làm input cho bước tiếp theo.

### 4.4. Sequence-to-sequence

Một chuỗi đầu vào được ánh xạ sang chuỗi đầu ra có thể khác độ dài:

~~~text
x1 -> x2 -> ... -> xT
          |
        encoder
          |
      context/state
          |
        decoder
          |
y1 -> y2 -> ... -> yU
~~~

Ví dụ dịch máy, nhận dạng tiếng nói hoặc chuyển đổi chuỗi. \(T\) và \(U\) không cần bằng nhau. Các hệ encoder-decoder có thể dùng hidden state cuối làm context, hoặc dùng attention để decoder truy cập nhiều hidden states của encoder thay vì nén mọi thông tin vào một vector duy nhất.

## 5. RNN thường, GRU và LSTM

### 5.1. RNN thường: đơn giản nhưng khó lưu thông tin dài hạn

RNN vanilla dùng một hidden state và một hàm cập nhật lặp lại. Nó có ít thành phần hơn GRU/LSTM và hữu ích để học recurrence cơ bản. Tuy nhiên, khi gradient phải đi qua nhiều timestep, đạo hàm lặp của phép biến đổi trạng thái có thể khiến gradient:

- **Vanishing:** độ lớn giảm dần, tín hiệu từ bước xa khó ảnh hưởng tới cập nhật tham số.
- **Exploding:** độ lớn tăng mạnh, gây cập nhật bất ổn hoặc NaN/Inf.

Do đó RNN vanilla thường khó học quan hệ phụ thuộc dài hạn, dù có thể hoạt động tốt trên chuỗi ngắn hoặc nhiệm vụ có tín hiệu cục bộ.

### 5.2. LSTM: hidden state và cell state

Long Short-Term Memory (LSTM) bổ sung cell state \(c_t\) cùng các cổng điều khiển thông tin. Một dạng công thức phổ biến:

\[
i_t=\sigma(W_ix_t+U_ih_{t-1}+b_i),
\]

\[
f_t=\sigma(W_fx_t+U_fh_{t-1}+b_f),
\]

\[
g_t=\tanh(W_gx_t+U_gh_{t-1}+b_g),
\]

\[
o_t=\sigma(W_ox_t+U_oh_{t-1}+b_o),
\]

\[
c_t=f_t\odot c_{t-1}+i_t\odot g_t,
\]

\[
h_t=o_t\odot\tanh(c_t).
\]

Ý nghĩa trực giác:

- **Input gate \(i_t\):** điều khiển lượng thông tin mới được ghi vào cell state.
- **Forget gate \(f_t\):** điều khiển lượng thông tin cũ được giữ lại.
- **Candidate \(g_t\):** nội dung đề xuất để cập nhật bộ nhớ.
- **Output gate \(o_t\):** điều khiển phần cell state được đưa ra hidden state.
- **Cell state \(c_t\):** đường lưu trữ có phép cập nhật cộng, hỗ trợ duy trì thông tin qua nhiều bước.

LSTM có thể học giữ hoặc quên thông tin theo nội dung và ngữ cảnh. Nó thường có nhiều tham số và phép tính hơn RNN vanilla vì có nhiều cổng.

### 5.3. GRU: cổng cập nhật và cổng reset

Gated Recurrent Unit (GRU) dùng một trạng thái ẩn và hai cổng chính. Một dạng công thức thường dùng:

\[
z_t=\sigma(W_zx_t+U_zh_{t-1}+b_z),
\]

\[
r_t=\sigma(W_rx_t+U_rh_{t-1}+b_r),
\]

\[
\tilde h_t=\tanh(W_hx_t+U_h(r_t\odot h_{t-1})+b_h),
\]

\[
h_t=(1-z_t)\odot\tilde h_t+z_t\odot h_{t-1}.
\]

- **Update gate \(z_t\):** cân bằng giữa trạng thái cũ và candidate mới.
- **Reset gate \(r_t\):** điều khiển mức sử dụng trạng thái trước khi tạo candidate.
- **Candidate \(\tilde h_t\):** trạng thái đề xuất.

Một số tài liệu hoặc implementation dùng quy ước ký hiệu update gate ngược lại; cần đọc công thức cụ thể của nguồn hoặc framework. PyTorch nn.GRU triển khai một biến thể có chi tiết thứ tự phép nhân bias khác một số biểu thức chuẩn trong tài liệu.

### 5.4. So sánh tổng quát

| Thuộc tính | RNN vanilla | GRU | LSTM |
| --- | --- | --- | --- |
| Trạng thái | Hidden state \(h_t\) | Hidden state \(h_t\) | Hidden state \(h_t\) và cell state \(c_t\) |
| Cổng | Không | Update, reset | Input, forget, output |
| Độ phức tạp cell | Thấp | Trung bình | Cao hơn |
| Khả năng giữ thông tin dài | Hạn chế hơn | Thường tốt hơn RNN thường | Thường tốt hơn RNN thường |
| Tham số/tính toán | Ít nhất trong ba loại | Thường ít hơn LSTM cùng hidden size | Thường nhiều hơn GRU cùng hidden size |
| Khi cân nhắc | Chuỗi ngắn, baseline đơn giản | Cân bằng tốc độ và khả năng nhớ | Chuỗi có phụ thuộc dài và cần cơ chế bộ nhớ linh hoạt |

Không có kết luận rằng LSTM luôn chính xác hơn GRU hoặc GRU luôn nhanh hơn trong mọi môi trường. Kết quả phụ thuộc hidden size, số layer, sequence length, kernel backend, batch và phần cứng. Cần đo chất lượng và latency trên workload thực.

## 6. Trạng thái cuối và chuỗi hidden states trong PyTorch

### 6.1. Shape của RNN/GRU

Với batch_first=True:

- Input: [B, T, F].
- Output: [B, T, D * H], trong đó \(D=1\) nếu unidirectional, \(D=2\) nếu bidirectional và \(H\) là hidden size.
- Hidden state cuối: [num_layers * D, B, H].

batch_first chỉ thay đổi cách sắp xếp input/output, **không** thay đổi shape của hidden state cuối.

Ví dụ:

~~~python
import torch
from torch import nn

batch_size = 4
seq_len = 7
input_size = 5
hidden_size = 16

rnn = nn.GRU(
    input_size=input_size,
    hidden_size=hidden_size,
    num_layers=2,
    batch_first=True,
)

x = torch.randn(batch_size, seq_len, input_size)
output, h_n = rnn(x)

print(output.shape)  # [4, 7, 16]
print(h_n.shape)     # [2, 4, 16]
~~~

output[:, t, :] là hidden output tại timestep t của tầng cuối. h_n[-1] là hidden state cuối của layer cuối trong mạng unidirectional. Với nhiều layer, h_n chứa trạng thái cuối của từng layer.

### 6.2. Shape của LSTM

LSTM trả về một tuple trạng thái:

~~~python
lstm = nn.LSTM(
    input_size=5,
    hidden_size=16,
    num_layers=2,
    batch_first=True,
)

output, (h_n, c_n) = lstm(x)

print(output.shape)  # [4, 7, 16]
print(h_n.shape)     # [2, 4, 16]
print(c_n.shape)     # [2, 4, 16]
~~~

h_n là hidden state cuối; c_n là cell state cuối. Không được nhầm output với h_n: output chứa trạng thái theo từng timestep của layer cuối, còn h_n chứa trạng thái cuối của mỗi layer và mỗi hướng.

### 6.3. Bidirectional RNN

Bidirectional RNN có hai luồng:
- forward đọc \(x_1\to x_T\);
- backward đọc \(x_T\to x_1\).

Ở layer cuối, output tại mỗi timestep thường nối hidden forward và backward, nên chiều cuối là \(2H\). Hidden state cuối có shape [2 * num_layers, B, H].

Với một layer bidirectional, có thể lấy hai hướng cuối bằng:

~~~python
forward_last = h_n[-2]   # [B, H]
backward_last = h_n[-1]  # [B, H]
sequence_repr = torch.cat(
    [forward_last, backward_last], dim=-1
)  # [B, 2H]
~~~

Bidirectional hữu ích khi toàn bộ chuỗi đã có sẵn, ví dụ phân loại câu hoặc gán nhãn offline. Nó không phù hợp nếu tại timestep t mô hình chỉ được phép dùng quá khứ mà luồng backward đọc cả tương lai. Với dự báo online hoặc streaming, cần mô hình causal hoặc kiến trúc chỉ sử dụng thông tin đã quan sát.

## 7. Chuỗi có độ dài biến thiên: padding, mask và packing

### 7.1. Vì sao cần padding?

Một batch tensor chữ nhật cần cùng chiều T, nhưng chuỗi thật có thể dài khác nhau. Ví dụ:

- Chuỗi A: 5 bước.
- Chuỗi B: 3 bước.
- Chuỗi C: 4 bước.

Ta có thể pad về độ dài 5:

~~~text
A: x1 x2 x3 x4 x5
B: x1 x2 x3 PAD PAD
C: x1 x2 x3 x4 PAD
~~~

Khi đó tensor có shape [B, 5, F], đồng thời cần lưu lengths [5, 3, 4]. Padding là giá trị kỹ thuật để tạo batch; nó không phải một quan sát thật và không được phép ảnh hưởng đến loss hoặc biểu diễn chuỗi theo cách không chủ đích.

### 7.2. Mask trong loss

Với bài toán sequence tagging, target cũng có thể được pad. Khi dùng CrossEntropyLoss, có thể chọn ignore_index cho vị trí padding:

~~~python
criterion = nn.CrossEntropyLoss(ignore_index=-100)

# logits: [B, T, num_classes]
# targets: [B, T], vị trí pad mang giá trị -100
loss = criterion(
    logits.reshape(-1, logits.size(-1)),
    targets.reshape(-1),
)
~~~

Nếu metric được tính trên output, cũng phải loại vị trí padding khỏi phép đếm. Mask loss không tự ngăn RNN cập nhật hidden state qua timestep padding; để tránh trạng thái cuối bị ảnh hưởng bởi padding, cần dùng packed sequence hoặc lấy hidden state đúng tại độ dài thật.

### 7.3. Packed sequence

PyTorch cung cấp pack_padded_sequence để RNN chỉ xử lý phần tử hợp lệ theo lengths, tránh chạy cell trên vùng pad. Với input right-padded và batch_first=True:

~~~python
from torch.nn.utils.rnn import pack_padded_sequence

lengths = torch.tensor([5, 3, 4], dtype=torch.long)

packed = pack_padded_sequence(
    x, lengths.cpu(),
    batch_first=True,
    enforce_sorted=False,
)

packed_output, h_n = rnn(packed)
~~~

Một số lưu ý:

- lengths phải là độ dài thật, không tính padding.
- lengths thường được đưa về CPU.
- enforce_sorted=False cho phép input batch không cần sắp theo độ dài giảm dần; PyTorch tự xử lý thứ tự nội bộ.
- Mỗi chuỗi phải có length dương.
- Packed sequence hữu ích với RNN/GRU/LSTM; với Transformer hoặc attention tùy biến, thường dùng attention mask/padding mask.

### 7.4. Lấy biểu diễn cuối đúng cách

Nếu không pack và chạy RNN trên chuỗi đã pad, h_n có thể tương ứng với timestep cuối của tensor padded, không phải timestep cuối thật của từng chuỗi. Có thể:
- dùng packed sequence để RNN xử lý theo lengths;
- hoặc gather output tại chỉ số lengths - 1 cho RNN unidirectional khi đã bảo đảm cách xử lý padding phù hợp.

Với bidirectional, chỉ gather output tại vị trí length-1 không tự động tạo cả hai trạng thái cuối đúng; nên dùng packed sequence hoặc xử lý riêng hai hướng.

## 8. Tính nhân quả và lựa chọn hướng đọc chuỗi

### 8.1. Causal sequence model

Trong dự báo hoặc streaming, dự đoán ở thời điểm t chỉ được dùng thông tin có sẵn tới t:

\[
\hat y_t=f(x_1,\ldots,x_t).
\]

Không được dùng x_{t+1}, x_{t+2} để dự đoán y_t nếu các giá trị đó chưa có tại thời điểm dự báo. RNN unidirectional tự nhiên phù hợp với hướng đọc quá khứ tới hiện tại, miễn pipeline feature extraction cũng causal.

### 8.2. Bidirectional không phải lúc nào cũng tốt hơn

Bidirectional RNN có thêm ngữ cảnh tương lai trong chuỗi đã quan sát, có thể cải thiện:
- gán nhãn token offline;
- phân loại toàn câu;
- phân tích một đoạn âm thanh hoàn chỉnh;
- phân loại một cửa sổ thời gian đã kết thúc.

Nhưng với:
- dự báo giá trị tương lai;
- cảnh báo streaming;
- nhận dạng online cần phát kết quả sớm;
- điều khiển thời gian thực;

luồng backward có thể tạo **future leakage**. Chọn kiến trúc dựa trên thời điểm hệ thống thực sự được phép quan sát dữ liệu.

### 8.3. Chia tập theo thời gian và nhóm

Với chuỗi thời gian, chia ngẫu nhiên các cửa sổ chồng lắp có thể làm các đoạn gần như giống nhau xuất hiện ở train và test. Một quy trình an toàn hơn:

1. Xác định đơn vị độc lập: người dùng, bệnh nhân, thiết bị, phiên ghi hoặc chuỗi nguồn.
2. Chia theo nhóm hoặc theo thời gian trước khi tạo các cửa sổ.
3. Tạo window trong từng split, giữ nguyên ranh giới.
4. Fit scaler/normalizer chỉ trên train.
5. Bảo đảm mọi feature có trong input thực sự sẵn có tại prediction origin.

Ví dụ cửa sổ [t-9,...,t] dự báo t+1 không được chứa bất kỳ feature nào chỉ được biết sau t.

## 9. Huấn luyện RNN và Backpropagation Through Time

### 9.1. BPTT

Khi unroll RNN qua T timestep, loss cuối hoặc loss từng bước phụ thuộc vào các phép cập nhật hidden state trước đó. Backpropagation Through Time (BPTT) tính gradient bằng cách truyền ngược qua đồ thị theo thời gian.

Vì cùng tham số được dùng ở mọi bước, gradient tổng hợp các đóng góp từ nhiều timestep:

\[
\nabla_\theta L
=\sum_{t=1}^{T}
\frac{\partial L}{\partial h_t}
\frac{\partial h_t}{\partial \theta}
\quad\text{(dạng khái quát)}.
\]

Đạo hàm thực tế còn bao gồm đường phụ thuộc qua các trạng thái trước. Chuỗi càng dài, đồ thị tính toán và bộ nhớ activation cần giữ cho backward thường càng lớn.

### 9.2. Vanishing và exploding gradients

Gradient qua nhiều timestep chứa tích các Jacobian của phép chuyển trạng thái. Nếu norm của các phép biến đổi lặp thường nhỏ hơn 1, gradient có thể suy giảm; nếu lớn hơn 1, gradient có thể bùng nổ.

Biện pháp thường dùng:
- GRU/LSTM với cổng điều khiển;
- khởi tạo tham số hợp lý;
- chuẩn hóa/thiết kế kiến trúc phù hợp;
- gradient clipping;
- chọn sequence length và learning rate có kiểm soát;
- theo dõi gradient norm và loss theo thời gian.

Gradient clipping theo norm:

~~~python
loss.backward()
torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
optimizer.step()
~~~

Clipping hạn chế gradient norm vượt ngưỡng, nhưng không sửa lỗi dữ liệu, loss không hợp lệ hoặc kiến trúc sai. Nếu loss đã NaN trước clipping, cần tìm nguyên nhân số học.

### 9.3. Truncated BPTT

Với chuỗi rất dài, có thể chia thành các đoạn ngắn và chỉ truyền gradient trong một số bước gần nhất. Đây là truncated BPTT.

Một trạng thái hidden được chuyển tiếp sang chunk kế tiếp nhưng thường được detach khỏi đồ thị cũ:

~~~python
hidden = hidden.detach()
~~~

Detach ngăn backward đi xuyên qua toàn bộ lịch sử trước chunk hiện tại, giảm memory và chi phí. Đổi lại, mô hình không nhận gradient từ các quan hệ dài hơn độ dài truncation. Chỉ dùng state carry giữa các chunk khi chúng thực sự là phần liên tiếp của cùng một chuỗi; không mang hidden state từ một mẫu độc lập sang mẫu khác.

### 9.4. Stateful và stateless training

- **Stateless:** mỗi batch/chuỗi bắt đầu với hidden state được khởi tạo theo quy ước, thường là zero. Phù hợp khi các chuỗi là ví dụ độc lập.
- **Stateful:** giữ hidden state giữa các đoạn liên tiếp của cùng một stream. Phù hợp streaming hoặc chuỗi dài được cắt thành chunk, nhưng cần quản lý identity và reset đúng ranh giới.

Nếu DataLoader shuffle các chuỗi độc lập, không nên giữ hidden state từ batch trước vì batch kế tiếp có thể chứa stream khác. Với stateful training, sampler phải bảo đảm chunk tiếp theo thuộc đúng stream và đúng thứ tự.

## 10. Ví dụ PyTorch: phân loại chuỗi biến độ dài bằng GRU

Ví dụ này xây dựng bộ phân loại many-to-one. Mỗi mẫu là chuỗi vector feature có độ dài khác nhau; batch được right-pad và dùng packed sequence để GRU bỏ qua phần padding.

### 10.1. Model

~~~python
import torch
from torch import nn
from torch.nn.utils.rnn import pack_padded_sequence


class GRUSequenceClassifier(nn.Module):
    def __init__(
        self,
        input_size,
        hidden_size,
        num_classes,
        num_layers=1,
        dropout=0.0,
    ):
        super().__init__()
        self.gru = nn.GRU(
            input_size=input_size,
            hidden_size=hidden_size,
            num_layers=num_layers,
            batch_first=True,
            dropout=dropout if num_layers > 1 else 0.0,
        )
        self.classifier = nn.Linear(hidden_size, num_classes)

    def forward(self, x, lengths):
        # x: [B, T, F], lengths: [B]
        packed = pack_padded_sequence(
            x,
            lengths.cpu(),
            batch_first=True,
            enforce_sorted=False,
        )
        _, h_n = self.gru(packed)

        # GRU unidirectional: trạng thái cuối layer cuối.
        final_state = h_n[-1]  # [B, H]
        logits = self.classifier(final_state)
        return logits


model = GRUSequenceClassifier(
    input_size=6,
    hidden_size=32,
    num_classes=3,
)

# Batch có 3 chuỗi độ dài 5, 3 và 4.
x = torch.randn(3, 5, 6)
lengths = torch.tensor([5, 3, 4])
labels = torch.tensor([0, 2, 1], dtype=torch.long)

logits = model(x, lengths)
assert logits.shape == (3, 3)
~~~

dropout trong nn.GRU áp dụng giữa các recurrent layers, không áp dụng sau layer cuối; khi num_layers=1, tham số dropout của GRU không tạo dropout nội bộ nên ví dụ đặt bằng 0.

### 10.2. Vòng huấn luyện tối thiểu

~~~python
import torch.nn.functional as F

optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)

model.train()
optimizer.zero_grad(set_to_none=True)

logits = model(x, lengths)
loss = F.cross_entropy(logits, labels)

loss.backward()
torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
optimizer.step()

print("loss:", float(loss.detach()))
~~~

Đây là một bước cập nhật minh họa. Trong pipeline thật, cần DataLoader, nhiều epoch, validation, seed, checkpoint và metric phù hợp. Nhãn labels có shape [B] và kiểu long vì đây là phân loại single-label.

### 10.3. Kiểm tra padding và lengths

Các điều kiện nên kiểm tra trước khi train:

~~~python
assert x.ndim == 3
assert lengths.ndim == 1
assert lengths.numel() == x.size(0)
assert torch.all(lengths > 0)
assert torch.all(lengths <= x.size(1))
assert labels.shape[0] == x.size(0)
~~~

Padding cần được thêm ở cuối chuỗi (right padding) khi dùng lengths như ví dụ. Nếu chuỗi được left-pad, cách hiểu vị trí hợp lệ và việc đóng gói phải được xử lý nhất quán.

## 11. Ví dụ: sequence tagging và mask loss

Với gán nhãn từng bước, model cần output [B, T, C] và target [B, T]. Các vị trí padding của target dùng ignore_index:

~~~python
criterion = nn.CrossEntropyLoss(ignore_index=-100)

# logits: [B, T, num_tags]
# targets: [B, T], token padding được gán -100
loss = criterion(
    logits.reshape(-1, logits.size(-1)),
    targets.reshape(-1),
)
~~~

Nếu dùng packed sequence, có thể unpack output với pad_packed_sequence trước head hoặc tính loss trên packed targets tương ứng. Cách đơn giản trong dự án nhỏ là unpack về [B,T,H], áp dụng head theo timestep và dùng mask loss; cần đảm bảo output pad không bị tính vào metric.

Không nên chỉ nhân target với mask sau khi tính loss nếu loss có thể chứa NaN ở vị trí padding hoặc phép reduction không đúng. ignore_index hoặc masked reduction rõ ràng thường an toàn hơn.

## 12. Chọn cách biểu diễn chuỗi theo miền dữ liệu

| Miền | Một timestep có thể là | Thứ tự quan trọng ở đâu? | Trạng thái cần nắm bắt |
| --- | --- | --- | --- |
| Văn bản | Token embedding | Cú pháp, phủ định, thứ tự từ | Ngữ cảnh từ trước và quan hệ xa |
| Âm thanh | Frame log-mel/MFCC | Âm vị, nhịp, diễn tiến sự kiện | Đặc trưng âm thanh theo thời gian |
| Chuỗi thời gian | Vector cảm biến | Xu hướng, chu kỳ, thứ tự sự kiện | Mức hiện tại, biến động và lịch sử |
| Video | Frame/clip embedding | Chuyển động, hành động, thứ tự cảnh | Ngữ cảnh giữa các frame |
| Đồ thị động | Event hoặc graph snapshot | Thứ tự thay đổi topology | Trạng thái graph trước và sau sự kiện |

### 12.1. Văn bản

Một câu được tokenize thành \(v_1,\ldots,v_T\), rồi lookup embedding \(x_t=E[v_t]\). Tokenization ảnh hưởng trực tiếp sequence length; một từ có thể thành nhiều subword tokens. Padding, attention mask hoặc packed sequence phải dùng đúng lengths sau tokenization.

Thứ tự từ mang ngữ nghĩa. Xóa hoặc hoán vị token có thể đổi nhãn; augmentation văn bản phải bảo toàn nghĩa theo nhiệm vụ.

### 12.2. Âm thanh

Waveform có thể được chia thành frame chồng lắp và chuyển thành spectrogram/log-mel. Một chuỗi feature frame thường dài hơn số từ trong transcript nhiều lần. Mô hình cần xử lý độ dài biến thiên theo thời lượng clip; metric như WER/CER phải được tính sau quy tắc chuẩn hóa transcript đã định.

Nếu nhiệm vụ streaming, feature extraction phải causal hoặc có giới hạn look-ahead rõ ràng. Nếu xử lý toàn clip offline, có thể dùng ngữ cảnh hai hướng.

### 12.3. Chuỗi thời gian

Một timestep có thể chứa nhiều biến:

\[
x_t=[x_t^{(1)},x_t^{(2)},\ldots,x_t^{(F)}].
\]

Các feature có thể khác đơn vị và thang đo, nên normalization thường được fit trên train. Timestamp và missingness có thể cần biểu diễn riêng. Khi dự báo, cần xác định prediction origin, horizon và không đưa dữ liệu tương lai vào input.

### 12.4. Video và đồ thị động

Video có thứ tự frame, nhưng không nhất thiết mọi frame đều cần giữ; sampling frame là một phần của biểu diễn và có thể bỏ mất hành động ngắn. Đồ thị động có thể được biểu diễn thành chuỗi sự kiện hoặc chuỗi snapshot; nếu thứ tự thay đổi cạnh/nút quan trọng, mô hình phải nhận được thời gian hoặc delta-time cùng trạng thái graph.

## 13. Các lỗi thường gặp khi làm việc với mạng tuần tự

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Đảo trục batch và time | Model đọc sai chiều tensor hoặc lỗi shape | Thống nhất [B,T,F] và batch_first |
| Dùng hidden state cuối trên batch padded mà không pack | Trạng thái cuối có thể bị ảnh hưởng bởi padding | Pack hoặc gather đúng timestep hợp lệ |
| Không reset hidden state giữa chuỗi độc lập | Rò rỉ thông tin giữa các mẫu | Khởi tạo/reset state theo ranh giới sequence |
| Giữ state khi DataLoader shuffle | State thuộc mẫu khác được đưa vào chuỗi hiện tại | Chỉ carry state với stream liên tục có identity |
| Dùng bidirectional cho dự báo online | Rò rỉ thông tin tương lai | Dùng causal/unidirectional encoder |
| Tính loss trên padding | Model học giá trị pad hoặc metric sai | Mask hoặc ignore_index |
| Quên lengths sau tokenization | Padding mask không khớp chuỗi thật | Tính lengths sau toàn bộ bước biến đổi |
| Chuỗi quá dài với BPTT đầy đủ | Tốn memory, gradient bất ổn | Truncated BPTT, chunking hoặc kiến trúc khác |
| Gradient exploding | Loss/weights có thể phân kỳ | Theo dõi grad norm, clipping, LR và dữ liệu |
| Chỉ dùng final hidden cho tagging | Mất dự đoán theo timestep | Dùng output sequence và mask |
| Chia cửa sổ chồng lắp ngẫu nhiên | Leakage giữa train và test | Split theo thời gian/nhóm trước khi tạo windows |
| Nhầm hidden state với model weights | Quản lý checkpoint/state sai | Phân biệt tham số học được và trạng thái runtime |

## 14. Bài tập và tự đối chiếu

### 14.1. Đề bài

1. Một batch có 8 chuỗi, mỗi chuỗi dài 20 bước và mỗi bước có 12 feature. Nếu batch_first=True, input tensor có shape nào?
2. Với RNN vanilla, viết công thức hidden state \(h_t\) từ \(x_t\) và \(h_{t-1}\). Vì sao cùng tham số được dùng tại mọi timestep?
3. Phân biệt output và h_n khi gọi nn.GRU với input [B,T,F], num_layers=2, hidden_size=32, unidirectional và batch_first=True.
4. Với LSTM, nêu vai trò khác nhau của hidden state \(h_t\) và cell state \(c_t\).
5. Một GRU unidirectional có num_layers=3, batch size 5, hidden size 64. Shape của h_n là gì?
6. Một RNN bidirectional có 2 layer, batch size 4 và hidden size 16. Shape của h_n và chiều cuối của output là bao nhiêu?
7. Ba chuỗi có lengths [6, 4, 2] được pad thành tensor [3, 6, 8]. Vị trí nào phải bị bỏ qua khi tính loss token-level?
8. Vì sao h_n của RNN chạy trực tiếp trên tensor padded có thể không đại diện cho trạng thái cuối thật của mỗi chuỗi?
9. Một hệ thống dự báo tại thời điểm t dùng bidirectional RNN trên cửa sổ chứa cả x_{t+1}. Vấn đề gì có thể xảy ra?
10. Nêu khác biệt giữa stateless training và stateful training. Khi nào không được carry hidden state giữa batch?
11. Vì sao gradient có thể vanishing hoặc exploding khi BPTT qua chuỗi dài? Gradient clipping giải quyết phần nào?
12. Một batch văn bản có 1.000 token sau padding nhưng chỉ 720 token hợp lệ. Khi tính token-level loss/metric, phải xử lý thế nào?

### 14.2. Tự đối chiếu

1. Shape là [8, 20, 12], tương ứng batch, time và feature.
2. \(h_t=\tanh(W_xx_t+W_hh_{t-1}+b_h)\). Tham số chia sẻ giúp xử lý chuỗi có độ dài khác nhau và học cùng quy tắc cập nhật ở mọi vị trí.
3. output có shape [B,T,32], chứa hidden output của layer cuối tại mọi timestep. h_n có shape [2,B,32], chứa trạng thái cuối của mỗi layer.
4. \(h_t\) là trạng thái ẩn được đưa ra để tạo output; \(c_t\) là cell memory được cập nhật qua các cổng, giúp giữ thông tin dài hạn.
5. [num_layers, B, H] = [3, 5, 64].
6. h_n có shape [num_layers * directions, B, H] = [4, 4, 16]. output có shape [B,T,2H], nên chiều cuối bằng 32.
7. Với tensor [3,6,8], trục 8 là feature dimension, padding nằm trên trục T. Chuỗi length 6 không có timestep pad; chuỗi length 4 bỏ qua timestep 4–5; chuỗi length 2 bỏ qua timestep 2–5 (đếm timestep từ 0).
8. RNN có thể tiếp tục cập nhật hidden state trên các bước pad; do đó h_n phản ánh timestep cuối của tensor chứ không nhất thiết timestep cuối hợp lệ của từng mẫu. Pack sequence hoặc lấy trạng thái theo lengths.
9. x_{t+1} chưa có tại thời điểm dự báo t; dùng nó tạo future leakage và metric offline không phản ánh triển khai causal.
10. Stateless khởi tạo state theo từng chuỗi độc lập. Stateful carry state giữa các chunk liên tiếp cùng stream. Không carry khi batch shuffle hoặc chuỗi thuộc identity khác.
11. Gradient là tích các Jacobian qua nhiều bước; norm có thể giảm hoặc tăng theo thời gian. Clipping giới hạn norm gradient trước optimizer update, giúp giảm exploding nhưng không chữa vanishing hoặc lỗi dữ liệu/loss.
12. Dùng lengths/mask hoặc ignore_index để chỉ tính loss/metric trên 720 token hợp lệ; không tính 280 vị trí pad như token thật.

## 15. Checklist xây dựng mô hình tuần tự

- [ ] Đã xác định một timestep là gì và feature vector có ý nghĩa gì.
- [ ] Đã thống nhất shape [B,T,F] hoặc [T,B,F] giữa data pipeline và model.
- [ ] Đã lưu sequence lengths và quy ước padding rõ ràng.
- [ ] Đã chọn many-to-one, one-to-many, many-to-many hoặc seq2seq đúng nhiệm vụ.
- [ ] Đã phân biệt hidden state, cell state và output sequence.
- [ ] Đã chọn RNN/GRU/LSTM theo chuỗi, compute và yêu cầu latency.
- [ ] Đã xác định mô hình được phép dùng quá khứ hay toàn chuỗi; không dùng bidirectional khi gây future leakage.
- [ ] Đã pack/mask padding trong recurrence, loss và metric.
- [ ] Đã reset/carry hidden state đúng ranh giới mẫu hoặc stream.
- [ ] Đã theo dõi gradient norm, loss và có clipping khi cần.
- [ ] Đã cân nhắc BPTT đầy đủ hay truncated BPTT cho chuỗi dài.
- [ ] Đã split dữ liệu theo thời gian/nhóm trước khi tạo cửa sổ chồng lắp.
- [ ] Đã đánh giá metric phù hợp và kiểm tra trên dữ liệu chưa thấy.

**Kết luận:** Mạng tuần tự xử lý dữ liệu bằng cách đọc từng phần tử theo thứ tự và cập nhật trạng thái ẩn để mang thông tin ngữ cảnh qua các bước. RNN cung cấp cơ chế recurrence cơ bản; GRU và LSTM bổ sung cổng để điều khiển việc giữ, quên và cập nhật thông tin. Thiết kế đúng còn phụ thuộc cách biểu diễn mỗi timestep, độ dài chuỗi, padding, hướng đọc và thời điểm thông tin có sẵn. Khi các yếu tố này được xác định rõ, hidden state trở thành một biểu diễn hữu ích cho phân loại chuỗi, gán nhãn theo bước và dự báo theo thời gian.
