# Bidirectional RNN và giới hạn khi dự đoán trực tuyến

Trong dữ liệu tuần tự, một phần tử thường có ý nghĩa nhờ cả những gì xảy ra trước đó lẫn những gì xuất hiện sau nó. Khi gán nhãn từng từ trong một câu đã có đầy đủ, thông tin ở bên phải từ hiện tại có thể giúp hiểu ngữ cảnh. **Bidirectional RNN (BiRNN)** khai thác điều này bằng hai mạng hồi quy: một mạng đọc chuỗi từ trái sang phải, mạng còn lại đọc từ phải sang trái. Hai biểu diễn được kết hợp để tạo đầu ra.

Khả năng nhìn cả quá khứ và tương lai hữu ích cho các tác vụ **offline**, khi toàn bộ chuỗi đã có sẵn. Nhưng với dự đoán **trực tuyến (online/streaming)**, tại thời điểm \(t\), các phần tử \(x_{t+1},x_{t+2},\ldots\) chưa đến. Nhánh chạy ngược cần chính những phần tử tương lai ấy, nên BiRNN hai chiều đầy đủ không thể tạo đầu ra tức thời cho vị trí hiện tại mà vẫn giữ đúng ngữ nghĩa đã huấn luyện. Muốn dùng trong hệ thống streaming, phải chấp nhận độ trễ/lookahead, xử lý theo chunk hoặc chuyển sang kiến trúc nhân quả (causal).

Bài học thuộc chương **Mạng tuần tự** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua thực nghiệm. Bài này giải thích cơ chế BiRNN, phân biệt dự đoán offline và online, hướng dẫn dùng `nn.RNN`, `nn.GRU`, `nn.LSTM` trong PyTorch và cách đánh giá đúng ràng buộc thời gian.

Sau bài học, người học có thể:

1. Mô tả nhánh forward và backward của BiRNN bằng công thức và sơ đồ.
2. Giải thích vì sao biểu diễn tại vị trí \(t\) phụ thuộc vào phần tương lai của chuỗi.
3. Phân biệt sequence classification, sequence labeling, forecasting và streaming prediction.
4. Chọn BiRNN cho tác vụ offline và nhận diện khi nào phải dùng mô hình causal.
5. Đọc đúng shape output/hidden state của BiRNN trong PyTorch.
6. Xử lý chuỗi có độ dài khác nhau và thiết kế đánh giá không rò rỉ tương lai.
7. So sánh chất lượng, độ trễ và chi phí khi có ràng buộc triển khai trực tuyến.

## 1. RNN một chiều: trạng thái được xây từ quá khứ

Một RNN một chiều xử lý chuỗi \(x_1,x_2,\ldots,x_T\) theo thứ tự thời gian. Ở mỗi bước \(t\), trạng thái ẩn mới phụ thuộc phần tử hiện tại và trạng thái trước:

\[
h_t=f(x_t,h_{t-1}).
\]

Với RNN cơ bản, một dạng cập nhật thường dùng là:

\[
h_t=\tanh(W_{xh}x_t+W_{hh}h_{t-1}+b_h).
\]

Đầu ra tại bước \(t\) có thể được tính từ hidden state:

\[
y_t=g(W_{hy}h_t+b_y).
\]

Khi đọc từ trái sang phải, \(h_t\) chứa thông tin đã tích lũy từ \(x_1\) đến \(x_t\), theo khả năng biểu diễn của mạng. Nó không phụ thuộc vào \(x_{t+1},\ldots,x_T\), vì các phần tử đó chưa được đọc.

~~~mermaid
flowchart LR
    X1["x₁"] --> H1["h₁"]
    X2["x₂"] --> H2["h₂"]
    X3["x₃"] --> H3["h₃"]
    XN["xₜ"] --> HN["hₜ"]
    H1 --> H2
    H2 --> H3
    H3 --> HN
~~~

Đây là cấu trúc phù hợp tự nhiên cho **causal prediction**: tại thời điểm \(t\), mô hình chỉ dùng dữ liệu đến \(t\). Khi chuỗi dài dần, có thể cập nhật hidden state và tạo dự đoán mới mà không cần đọc lại toàn bộ lịch sử, miễn là trạng thái và preprocessing được duy trì đúng.

## 2. Bidirectional RNN: hai hướng đọc cùng một chuỗi

BiRNN gồm hai RNN riêng:

- **Forward RNN:** đọc \(x_1\rightarrow x_2\rightarrow\cdots\rightarrow x_T\).
- **Backward RNN:** đọc \(x_T\rightarrow x_{T-1}\rightarrow\cdots\rightarrow x_1\).

Ở vị trí \(t\), forward state:

\[
\overrightarrow h_t=f_{\rightarrow}(x_t,\overrightarrow h_{t-1}),
\]

backward state:

\[
\overleftarrow h_t=f_{\leftarrow}(x_t,\overleftarrow h_{t+1}).
\]

Hai nhánh có tham số riêng. Chúng cùng đọc chuỗi, nhưng theo hai thứ tự khác nhau. Biểu diễn tại vị trí \(t\) thường được kết hợp bằng nối vector (concatenation):

\[
h_t=[\overrightarrow h_t;\overleftarrow h_t].
\]

Nếu mỗi hướng có hidden size \(H\), vector kết hợp có kích thước \(2H\).

~~~mermaid
flowchart TB
    subgraph F["Forward RNN: trái → phải"]
      direction LR
      X1["x₁"] --> F1["→h₁"]
      X2["x₂"] --> F2["→h₂"]
      X3["x₃"] --> F3["→h₃"]
      X4["x₄"] --> F4["→h₄"]
      F1 --> F2 --> F3 --> F4
    end
    subgraph B["Backward RNN: phải → trái"]
      direction RL
      Y1["x₁"] --> B1["←h₁"]
      Y2["x₂"] --> B2["←h₂"]
      Y3["x₃"] --> B3["←h₃"]
      Y4["x₄"] --> B4["←h₄"]
      B4 --> B3 --> B2 --> B1
    end
    F2 --> C["Ghép hai trạng thái tại vị trí"]
    B2 --> C
    C --> O["Đầu ra tại vị trí t"]
~~~

Trong hình, hai nhánh nhận cùng các phần tử đầu vào nhưng xử lý theo chiều ngược nhau. Ở mỗi vị trí, output được ghép từ hai trạng thái tương ứng của cùng vị trí đó.

## 3. Công thức và ý nghĩa của hai hướng

Với chuỗi dài \(T\), forward state tại \(t\) chỉ phụ thuộc prefix:

\[
\overrightarrow h_t
=f_{\rightarrow}(x_1,\ldots,x_t).
\]

Backward state tại \(t\) phụ thuộc suffix:

\[
\overleftarrow h_t
=f_{\leftarrow}(x_t,\ldots,x_T).
\]

Đầu ra BiRNN cho từng vị trí thường có dạng:

\[
y_t=g([\overrightarrow h_t;\overleftarrow h_t]).
\]

Vì vậy, \(y_t\) có thể sử dụng cả **ngữ cảnh bên trái và bên phải**. Đây là lợi ích chính của BiRNN trong các tác vụ cần diễn giải một vị trí dựa trên toàn chuỗi.

### Ví dụ ngôn ngữ

Trong câu “Tôi gửi tiền vào ngân hàng”, từ “ngân hàng” có thể được hiểu qua các từ đứng trước. Nhưng với câu “Tôi ngồi trên bờ ngân hàng”, ngữ cảnh sau hoặc cấu trúc câu có thể giúp phân biệt nghĩa trong một ví dụ giả định. Mạng hai chiều có thể dùng cả prefix và suffix để biểu diễn từ đang xét.

Trong nhận dạng thực thể (NER), một từ có thể mơ hồ nếu chỉ nhìn bên trái. BiRNN có thể dùng từ sau để hỗ trợ quyết định nhãn cho từ hiện tại. Với nhận dạng tiếng nói offline, âm thanh sau một frame có thể giúp xác định âm vị ở frame trước.

## 4. Kết hợp forward và backward state

Có một số cách kết hợp hai nhánh:

### 4.1. Concatenation

\[
h_t=[\overrightarrow h_t;\overleftarrow h_t]
\in\mathbb R^{2H}.
\]

Concatenation giữ riêng thông tin của hai hướng và là cách thường gặp trong BiRNN. Lớp phía sau nhận vector có kích thước gấp đôi hidden size một hướng.

### 4.2. Sum hoặc average

\[
h_t=\overrightarrow h_t+\overleftarrow h_t
\]

hoặc:

\[
h_t=\frac{\overrightarrow h_t+\overleftarrow h_t}{2}.
\]

Hai cách này giữ kích thước \(H\), nhưng trộn hai biểu diễn theo từng chiều. Cần bảo đảm hai nhánh có cùng kích thước và cách học tương thích.

### 4.3. Học phép kết hợp

Có thể đưa hai state qua projection/gate hoặc một lớp MLP:

\[
h_t=\phi(W_f\overrightarrow h_t+
W_b\overleftarrow h_t+b).
\]

Cách này tăng khả năng học cách kết hợp nhưng thêm tham số và compute. Nó không loại bỏ phụ thuộc tương lai của nhánh backward.

## 5. BiRNN dùng ở đâu?

BiRNN phù hợp khi **toàn bộ chuỗi đầu vào đã sẵn có trước khi cần tạo đầu ra**:

- **Sequence labeling offline:** gán nhãn từng từ trong một văn bản đã hoàn chỉnh.
- **NER/POS tagging:** xác định thực thể hoặc từ loại bằng ngữ cảnh hai phía.
- **Audio transcription offline:** xử lý một đoạn âm thanh đã thu xong.
- **Phân loại chuỗi:** phân loại toàn bộ câu, đoạn âm thanh hoặc chuỗi cảm biến đã ghi nhận.
- **Phân tích chuỗi y sinh:** gán nhãn vị trí dựa trên cả vùng trước và sau trong chuỗi đã quan sát.
- **Encoder cho chuỗi lịch sử:** mã hóa toàn bộ cửa sổ quá khứ đã có để dự báo một horizon tương lai.

BiRNN không mặc định phù hợp với mọi tác vụ tuần tự. Nếu yêu cầu tạo output ngay khi mỗi phần tử mới đến, phải xét kỹ giới hạn của nhánh backward.

## 6. Giới hạn cốt lõi khi dự đoán trực tuyến

Giả sử hệ thống đang nhận dữ liệu tại thời điểm \(t\). Ta đã có \(x_1,\ldots,x_t\), nhưng chưa có \(x_{t+1},\ldots,x_T\).

Forward state \(\overrightarrow h_t\) có thể tính ngay vì nó chỉ dùng dữ liệu đã đến. Nhưng backward state:

\[
\overleftarrow h_t
=f_{\leftarrow}(x_t,\ldots,x_T)
\]

cần biết các phần tử tương lai đến cuối chuỗi (hoặc đến một giới hạn lookahead được quy định). Vì thế, **BiRNN hai chiều đầy đủ không thể tạo chính xác output chuẩn của nó tại thời điểm \(t\) khi chưa nhận phần tương lai**.

Đây không chỉ là vấn đề tốc độ tính toán. Đó là vấn đề **thông tin chưa tồn tại tại thời điểm quyết định**. Nếu lấy cả chuỗi hoàn chỉnh trong lúc huấn luyện nhưng lại giả định có thể phát output tức thời trong triển khai, mô hình và giao thức sử dụng đang không khớp nhau.

### 6.1. Output tại prefix có thể thay đổi

Giả sử đầu vào ban đầu là `x1, x2, x3`. BiRNN có thể tạo output cho vị trí 2 bằng cách dùng:

- Forward state từ `x1, x2`.
- Backward state từ `x3, x2`.

Khi dữ liệu mới `x4, x5` đến, backward context đúng cho vị trí 2 trở thành `x5, x4, x3, x2`. Vì thế, output tại vị trí 2 có thể thay đổi. Kết quả được tính trên prefix ngắn không nhất thiết bằng kết quả khi xử lý chuỗi hoàn chỉnh.

### 6.2. Không thể duy trì backward state giống forward state

Với RNN một chiều, trạng thái được cập nhật tuần tự khi có phần tử mới. Với nhánh backward của BiRNN, một phần tử mới đến ở cuối chuỗi lại là dữ liệu nằm **trước** theo thứ tự tính ngược. Để tính lại state backward cho các vị trí đã qua, hệ thống thường phải đợi đủ ngữ cảnh và chạy lại phần liên quan, hoặc dùng một thiết kế lookahead/chunk cụ thể.

### 6.3. BiRNN có thể dùng trong dự báo tương lai không?

Có, nếu phân biệt đúng **đầu vào lịch sử** và **mục tiêu tương lai**. Ví dụ tại 12:00, hệ thống đã có 24 giờ dữ liệu quá khứ và muốn dự báo 1 giờ tiếp theo. Một BiRNN có thể đọc hai chiều **bên trong cửa sổ 24 giờ đã quan sát**, rồi dùng biểu diễn cuối để dự báo horizon tương lai. Nó không dùng dữ liệu sau 12:00 nếu cửa sổ đầu vào được tạo đúng.

Ngược lại, nếu muốn dự đoán nhãn tại từng thời điểm \(t\) ngay khi \(x_t\) đến, dùng BiRNN trên toàn chuỗi có thể sử dụng \(x_{t+1:T}\), gây rò rỉ tương lai so với yêu cầu online. Điều quan trọng là xác định **thời điểm dự đoán** và dữ liệu thực sự có sẵn tại thời điểm đó.

## 7. Độ trễ, lookahead và xử lý theo chunk

BiRNN đầy đủ thường đợi hết chuỗi trước khi tạo biểu diễn hai chiều cho mọi vị trí. Trong một số hệ thống streaming, có thể chấp nhận một phần tương lai giới hạn để cân bằng chất lượng và độ trễ.

### 7.1. Lookahead cố định

Giả sử hệ thống cho phép chờ \(L\) bước tương lai. Khi dự đoán cho thời điểm \(t\), hệ thống có thể đợi tới khi nhận \(x_{t+L}\), sau đó dùng context trong khoảng từ \(t\) đến \(t+L\) ở nhánh backward.

Đổi lại:

- Đầu ra cho \(t\) bị trễ ít nhất khoảng \(L\) bước (cộng thêm thời gian xử lý và truyền dữ liệu).
- Không cần đợi hết toàn bộ chuỗi.
- Kết quả chỉ tương ứng với mô hình được thiết kế/huấn luyện cho lookahead giới hạn đó, không tự động bằng BiRNN chạy trên chuỗi đầy đủ.

Độ trễ thời gian thực phụ thuộc tốc độ lấy mẫu. Với audio 10 ms/frame, lookahead 5 frame tương ứng khoảng 50 ms; với cảm biến 1 mẫu/giây, 5 bước là 5 giây.

### 7.2. Chunked BiRNN

Một cách khác là chia stream thành các chunk có độ dài \(C\), rồi chạy BiRNN trong từng chunk. Có thể thêm một vùng lookahead hoặc overlap giữa các chunk để giảm ảnh hưởng biên:

~~~text
Chunk 1: [x1 ........ xC | lookahead]
Chunk 2:          [xC+1 ........ x2C | lookahead]
Chunk 3:                     [x2C+1 .......]
~~~

Ưu điểm là giới hạn lượng dữ liệu cần chờ. Tuy nhiên:

- Output gần biên chunk có ít ngữ cảnh hơn output ở giữa.
- Cần quy định vùng overlap, phần nào được phát output và phần nào bị bỏ/ghi đè.
- Hidden state forward có thể được chuyển giữa chunk nếu kiến trúc và quy trình huấn luyện cho phép; backward context thường được tính lại trong chunk.
- Nếu huấn luyện bằng chuỗi dài đầy đủ nhưng triển khai theo chunk, phân bố ngữ cảnh không khớp có thể làm giảm chất lượng.

Chunked BiRNN không phải “BiRNN không độ trễ”; nó là **một thiết kế có độ trễ hữu hạn**. Cần đo latency thực tế và chất lượng theo vị trí trong chunk.

### 7.3. Streaming với cửa sổ trượt

Với một cửa sổ gần nhất có độ dài \(W\), có thể chạy BiRNN trên `[x_{t-W+1},...,x_t]` mỗi khi có mẫu mới. Khi cửa sổ dịch, biểu diễn của các vị trí cũ có thể thay đổi vì suffix của cửa sổ thay đổi. Cách này đơn giản nhưng có thể tốn compute lặp lại và output ở đầu cửa sổ có thể khác do context bị cắt.

Nếu chỉ cần một dự đoán cho **điểm cuối cửa sổ**, dùng BiRNN trong cửa sổ quá khứ đã có thể hợp lệ: mọi phần tử của cửa sổ đều đã đến. Nhưng nếu cần output tức thời cho mọi vị trí trong cửa sổ, backward context lại phụ thuộc các điểm sau vị trí đang xét.

## 8. Lựa chọn kiến trúc khi cần dự đoán online

| Thiết kế | Có dùng dữ liệu tương lai của vị trí đang dự đoán? | Độ trễ | Tình huống phù hợp |
|---|---|---|---|
| **Unidirectional RNN/GRU/LSTM** | Không | Có thể phát sau mỗi bước | Streaming, causal forecasting |
| **Full BiRNN** | Có, tới cuối chuỗi | Thường đợi hết chuỗi | Offline labeling/classification |
| **BiRNN với lookahead \(L\)** | Có, nhưng giới hạn \(L\) bước | Ít nhất lookahead | Streaming có thể chấp nhận trễ |
| **Chunked BiRNN** | Có trong chunk/lookahead | Theo chunk | Audio/video streaming có ngân sách latency |
| **BiRNN encoder + causal decoder** | Encoder có thể dùng toàn bộ source đã có; decoder không nhìn target tương lai | Phụ thuộc source và decoder | Sequence-to-sequence với source hoàn chỉnh |
| **Causal convolution/Transformer** | Không nếu mask causal đúng | Có thể streaming tùy cache/chunk | Chuỗi dài, cần thiết kế song song hoặc context lớn |

Khi độ trễ bằng 0 hoặc rất thấp là yêu cầu cứng, lựa chọn đơn giản và dễ kiểm soát nhất thường là **mô hình một chiều/causal**. Nếu ứng dụng cho phép trễ có giới hạn, hãy định nghĩa rõ lookahead và huấn luyện/đánh giá đúng chế độ đó.

## 9. BiRNN với RNN, GRU và LSTM

“Bidirectional” mô tả **số hướng xử lý**, còn RNN/GRU/LSTM mô tả **cơ chế cập nhật trạng thái**. Có thể tạo BiRNN từ cả ba loại:

- **BiRNN cơ bản:** hai nhánh RNN tanh/ReLU.
- **BiGRU:** hai nhánh GRU, dùng update/reset gates để điều tiết thông tin.
- **BiLSTM:** hai nhánh LSTM, dùng hidden state và cell state cùng các cổng input/forget/output.

GRU/LSTM thường được dùng khi phụ thuộc dài hạn là quan trọng; bidirectional giúp khai thác ngữ cảnh hai phía trong chuỗi có sẵn. Tuy nhiên, hai hướng không tự giải quyết mọi vấn đề gradient, độ dài chuỗi hay chi phí tính toán.

### 9.1. Kích thước đầu vào và đầu ra

Giả sử:

- Batch size \(B\).
- Sequence length \(T\).
- Feature size \(D\).
- Hidden size mỗi hướng \(H\).
- Số recurrent layers \(L\).

Với BiRNN, output theo từng bước thường có shape:

\[
\text{output}\in\mathbb R^{B\times T\times 2H}
\]

nếu `batch_first=True`. Nếu `batch_first=False`, shape là `[T,B,2H]`.

Hidden state cuối có shape:

\[
h_n\in\mathbb R^{(L\cdot2)\times B\times H}.
\]

Với LSTM, cả `h_n` và `c_n` có shape này. `batch_first` chỉ thay đổi cách sắp xếp input/output; nó **không** thay đổi shape của hidden state.

### 9.2. Số hướng và thứ tự hidden state

Trong PyTorch, `bidirectional=True` tạo hai hướng cho mỗi layer. Ở mỗi layer, hidden state của hướng forward và backward nằm theo thứ tự hướng trong chiều đầu. Với một layer:

- `h_n[0]`: hidden cuối của forward.
- `h_n[1]`: hidden cuối của backward.

Với nhiều layer, hai state của layer cuối là `h_n[-2]` và `h_n[-1]`.

### 9.3. Dropout giữa các recurrent layers

Trong `nn.RNN`, `nn.GRU` và `nn.LSTM`, tham số `dropout` của module recurrent được áp dụng giữa các recurrent layers, ngoại trừ layer cuối. Vì vậy, nếu `num_layers=1`, đặt `dropout=0.2` trong constructor recurrent không tạo dropout giữa các layer (vì không có cặp layer nào). Nếu cần dropout trên output/representation, có thể thêm `nn.Dropout` riêng ở head hoặc giữa các khối theo thiết kế.

Với BiRNN nhiều layer, cần ghi rõ `num_layers`, `dropout` và vị trí dropout khi so sánh; chúng ảnh hưởng regularization và chất lượng nhưng không thay đổi nguyên tắc phụ thuộc tương lai của nhánh backward.

## 10. Dùng BiGRU/BiLSTM trong PyTorch

### 10.1. BiGRU cho sequence labeling

~~~python
import torch
from torch import nn

batch_size = 4
seq_len = 12
input_size = 20
hidden_size = 32
num_classes = 5

model = nn.GRU(
    input_size=input_size,
    hidden_size=hidden_size,
    num_layers=1,
    batch_first=True,
    bidirectional=True,
)

x = torch.randn(batch_size, seq_len, input_size)
output, h_n = model(x)

print(output.shape)  # [4, 12, 64]
print(h_n.shape)     # [2, 4, 32]

tag_head = nn.Linear(2 * hidden_size, num_classes)
logits = tag_head(output)
print(logits.shape)  # [4, 12, 5]
~~~

Mỗi vị trí nhận vector nối hai hướng, sau đó `Linear` tạo logits cho 5 nhãn. Nếu dùng `CrossEntropyLoss`, thường reshape logits thành `[B*T,K]` và target thành `[B*T]`, đồng thời bỏ qua padding bằng `ignore_index` hoặc mask hợp lệ.

### 10.2. BiLSTM cho phân loại toàn chuỗi

Với phân loại toàn chuỗi, một cách phổ biến là nối **final hidden state của hai hướng ở layer cuối**:

~~~python
import torch
from torch import nn

class BiLSTMClassifier(nn.Module):
    def __init__(self, input_size, hidden_size, num_classes):
        super().__init__()
        self.encoder = nn.LSTM(
            input_size=input_size,
            hidden_size=hidden_size,
            num_layers=1,
            batch_first=True,
            bidirectional=True,
        )
        self.head = nn.Linear(2 * hidden_size, num_classes)

    def forward(self, x):
        # x: [B, T, D], giả định mọi chuỗi cùng độ dài.
        _, (h_n, c_n) = self.encoder(x)
        forward_final = h_n[-2]   # [B, H]
        backward_final = h_n[-1]  # [B, H]
        representation = torch.cat(
            [forward_final, backward_final], dim=1
        )                          # [B, 2H]
        return self.head(representation)
~~~

**Không nên mặc định lấy `output[:, -1, :]` để thay cho việc nối hai final states.** Ở vị trí cuối chuỗi, phần forward của output là forward state cuối, nhưng phần backward tại vị trí cuối chỉ phản ánh state backward ở vị trí đó (đã đọc từ cuối vào tới vị trí cuối, tức chưa đi qua các phần tử trước). Để có hai hidden states cuối theo hướng, dùng `h_n[-2]` và `h_n[-1]` như ví dụ.

Với chuỗi có padding, không thể lấy `h_n` đúng bằng cách chạy trực tiếp trên batch padded như thể mọi chuỗi có cùng độ dài. Hãy dùng packed sequences hoặc mask/pooling có xét độ dài.

## 11. Chuỗi có độ dài khác nhau: padding và packed sequences

Trong NLP, audio và chuỗi sự kiện, mỗi mẫu có thể có độ dài khác nhau. Khi ghép batch, thường pad các chuỗi ngắn tới độ dài lớn nhất:

~~~text
Sequence A: x1 x2 x3 x4 x5
Sequence B: x1 x2 x3 PAD PAD
Sequence C: x1 x2 PAD PAD PAD
~~~

Nếu đưa tensor padded thẳng vào BiRNN, nhánh backward có thể đọc các vị trí PAD trước khi đọc dữ liệu thật. Điều này làm hidden state bị ảnh hưởng bởi padding nếu không có cơ chế xử lý phù hợp. Một cách chuẩn trong PyTorch là `pack_padded_sequence`.

### 11.1. Sequence classification với packed BiLSTM

~~~python
import torch
from torch import nn
from torch.nn.utils.rnn import pack_padded_sequence

class PackedBiLSTMClassifier(nn.Module):
    def __init__(self, input_size, hidden_size, num_classes):
        super().__init__()
        self.encoder = nn.LSTM(
            input_size=input_size,
            hidden_size=hidden_size,
            batch_first=True,
            bidirectional=True,
        )
        self.head = nn.Linear(2 * hidden_size, num_classes)

    def forward(self, x, lengths):
        # x: [B, T_max, D], lengths: độ dài thật của từng chuỗi.
        packed = pack_padded_sequence(
            x,
            lengths.cpu(),
            batch_first=True,
            enforce_sorted=False,
        )
        _, (h_n, _) = self.encoder(packed)
        representation = torch.cat([h_n[-2], h_n[-1]], dim=1)
        return self.head(representation)
~~~

`lengths` phải chứa độ dài thật, dương và không vượt `T_max`. Khi truyền tensor lengths, PyTorch yêu cầu lengths ở CPU trong API thông dụng; `enforce_sorted=False` cho phép batch không cần sắp xếp giảm dần theo độ dài.

### 11.2. Sequence labeling với packed BiGRU

Với gán nhãn từng bước, cần khôi phục output về tensor padded để tính loss cùng target:

~~~python
import torch
from torch import nn
from torch.nn.utils.rnn import (
    pack_padded_sequence,
    pad_packed_sequence,
)

class PackedBiGRUTagger(nn.Module):
    def __init__(self, input_size, hidden_size, num_tags):
        super().__init__()
        self.encoder = nn.GRU(
            input_size=input_size,
            hidden_size=hidden_size,
            batch_first=True,
            bidirectional=True,
        )
        self.tag_head = nn.Linear(2 * hidden_size, num_tags)

    def forward(self, x, lengths):
        packed = pack_padded_sequence(
            x, lengths.cpu(), batch_first=True, enforce_sorted=False
        )
        packed_output, _ = self.encoder(packed)
        output, _ = pad_packed_sequence(
            packed_output, batch_first=True, total_length=x.size(1)
        )
        return self.tag_head(output)  # [B, T_max, num_tags]

# Ví dụ loss: target có PAD_TAG ở các vị trí padding.
PAD_TAG = -100
logits = torch.randn(3, 5, 7)  # [B, T_max, num_tags]
targets = torch.tensor([
    [1, 2, 3, 4, 0],
    [2, 1, 0, PAD_TAG, PAD_TAG],
    [3, 4, PAD_TAG, PAD_TAG, PAD_TAG],
])
loss = nn.CrossEntropyLoss(ignore_index=PAD_TAG)(
    logits.reshape(-1, logits.size(-1)),
    targets.reshape(-1),
)
~~~

Ví dụ phần loss minh họa cách bỏ qua padding; trong ứng dụng, `logits` phải được tạo từ model và target phải khớp đúng batch/độ dài. `PAD_TAG=-100` là một quy ước thường dùng với CrossEntropyLoss, nhưng có thể chọn giá trị ignore khác không trùng class ID.

Packed sequences bỏ qua bước padding trong tính toán recurrent. Nếu dùng attention/pooling sau RNN, vẫn cần mask các vị trí padding để không đưa chúng vào phép tổng hợp.

## 12. Stateful unidirectional RNN cho streaming

Khi dữ liệu đến từng bước, RNN một chiều có thể nhận hidden state từ lần gọi trước:

~~~python
import torch
from torch import nn

class StreamingGRU(nn.Module):
    def __init__(self, input_size, hidden_size, num_classes):
        super().__init__()
        self.gru = nn.GRU(
            input_size=input_size,
            hidden_size=hidden_size,
            batch_first=True,
        )
        self.head = nn.Linear(hidden_size, num_classes)

    @torch.inference_mode()
    def predict_chunk(self, x_chunk, state=None):
        # x_chunk: [B, chunk_length, input_size]
        self.eval()
        output, next_state = self.gru(x_chunk, state)
        logits = self.head(output[:, -1, :])
        return logits, next_state

model = StreamingGRU(input_size=16, hidden_size=32, num_classes=3)
state = None

for _ in range(4):
    new_chunk = torch.randn(1, 5, 16)  # 5 bước dữ liệu vừa đến
    logits, state = model.predict_chunk(new_chunk, state)
~~~

Mỗi lần gọi, `state` mang thông tin từ các chunk trước; mô hình không cần đưa lại toàn bộ lịch sử. Trong ứng dụng thực:

- Reset state khi bắt đầu một stream mới hoặc đổi thực thể.
- Không trộn hidden state giữa hai người dùng/thiết bị khác nhau.
- Lưu state cùng phiên bản model và preprocessing nếu stream bị gián đoạn rồi tiếp tục.
- Xác định đầu ra ở đây là dự đoán cho cuối chunk; nếu cần output mỗi bước, dùng `output` và áp head lên toàn bộ chiều thời gian.
- Khi huấn luyện truncated backpropagation through time, thường detach state giữa các đoạn theo chính sách đã định; khi suy luận, không cần giữ đồ thị gradient.

Ví dụ trên là RNN một chiều. Nếu thay GRU bằng BiGRU đầy đủ, không thể chỉ truyền một `state` để có output hai chiều chính xác ngay khi chunk đến, vì backward state còn cần dữ liệu phía sau.

## 13. Không thể “tắt” nhánh backward ở inference mà không đổi mô hình

Một lỗi thiết kế là huấn luyện BiRNN trên chuỗi đầy đủ, rồi khi triển khai online chỉ lấy phần forward và kỳ vọng giữ nguyên chất lượng. Điều này thường không hợp lệ vì:

1. Head có thể được huấn luyện nhận vector nối \(2H\); bỏ một nửa làm thay đổi kích thước đầu vào.
2. Nếu thay head để nhận \(H\), trọng số head cũ không còn tương thích.
3. Forward encoder được tối ưu cùng backward encoder trong quá trình train; phân bố biểu diễn có thể khác khi chỉ dùng một hướng.
4. Mục tiêu train có thể đã khai thác future context, nên dự đoán prefix không tương đương với mục tiêu online.

Muốn triển khai causal, hãy **thiết kế và huấn luyện một mô hình causal** (hoặc fine-tune/huấn luyện lại với giao thức nhân quả), dùng dữ liệu đầu vào chỉ chứa thông tin có sẵn tại thời điểm dự đoán. Không chỉ đổi một cờ cấu hình khi inference.

## 14. BiRNN trong encoder–decoder và dự báo chuỗi

Bidirectionality có thể dùng ở encoder trong một số kiến trúc sequence-to-sequence:

- Encoder đọc toàn bộ chuỗi nguồn đã có, ví dụ câu văn bản cần dịch hoặc đoạn audio đã thu.
- Decoder tạo chuỗi đích theo cách autoregressive, mỗi bước chỉ dùng token đích trước đó (và context encoder).

Trong trường hợp này, encoder hai chiều không nhất thiết gây leakage vì **toàn bộ chuỗi nguồn đã sẵn có trước khi decoder tạo đầu ra**. Nhưng nếu nguồn cũng đến streaming, encoder BiRNN đầy đủ vẫn cần đợi nguồn hoặc dùng lookahead/chunking.

### 14.1. Forecasting từ cửa sổ lịch sử

Giả sử tại mốc \(t\), hệ thống có cửa sổ:

\[
X_t=[x_{t-W+1},\ldots,x_t]
\]

và cần dự báo:

\[
\hat Y_t=[y_{t+1},\ldots,y_{t+H}].
\]

BiRNN có thể đọc hai chiều trong **cửa sổ \(X_t\)** vì tất cả \(W\) quan sát đã xảy ra và sẵn có tại mốc dự báo. Dùng backward direction bên trong lịch sử không đồng nghĩa dùng dữ liệu sau mốc \(t\).

Điều kiện là:

- Mỗi feature trong \(X_t\) phải thật sự có `available_at <= t`.
- Không dùng thống kê chuẩn hóa, imputation hoặc feature engineering fit từ tương lai của test.
- Target \(Y_t\) phải nằm hoàn toàn sau mốc dự báo và không được đưa vào encoder.
- Train/validation/test phải chia theo thời gian hoặc thực thể phù hợp.

Nếu dự báo nhiều mốc rolling, cần tạo từng cửa sổ theo đúng thời điểm thông tin có sẵn; không tạo feature bằng cách nhìn toàn bộ chuỗi rồi cắt sau vì có thể vô tình mang tương lai vào lịch sử.

## 15. So sánh offline và online bằng ví dụ

| Tác vụ | Toàn bộ chuỗi đã có? | Có thể dùng full BiRNN? | Ghi chú |
|---|---|---|---|
| Gán POS cho câu hoàn chỉnh | Có | Có | Cần context hai phía |
| Phân loại một file audio đã thu xong | Có | Có | Không cần phát kết quả trong lúc thu |
| Phát hiện từ khóa ngay khi người dùng nói | Không | Không, nếu cần output tức thời | Dùng causal hoặc lookahead giới hạn |
| Gán nhãn frame video trực tiếp từ camera | Không | Không, nếu cần nhãn ngay frame hiện tại | Chunked/lookahead hoặc causal |
| Dự báo nhu cầu ngày mai từ 30 ngày đã kết thúc | Có, với cửa sổ lịch sử | Có thể | Không đưa ngày mai vào input |
| Dự đoán lỗi máy ở mỗi giây khi cảm biến stream | Không | Không, nếu dự đoán tức thời | Stateful causal RNN |
| Nhận dạng thực thể trong tài liệu đã tải đầy đủ | Có | Có | Có thể xử lý toàn văn bản |

Từ “online” cần được định nghĩa theo ứng dụng. Có hệ thống gọi API theo từng request nhưng request chứa cả một đoạn chuỗi hoàn chỉnh; đó là online ở mức phục vụ nhưng vẫn có **input sequence đầy đủ** cho mỗi request. Ngược lại, streaming online nhận dữ liệu từng phần và phải quyết định trước khi phần sau xuất hiện.

## 16. Chi phí tính toán và độ trễ của BiRNN

Với cùng hidden size \(H\), một BiRNN có hai recurrent directions. Mỗi bước thời gian cần tính cả forward và backward state. So với RNN một chiều cùng \(H\), chi phí recurrent thường xấp xỉ gấp đôi, dù thời gian thực còn phụ thuộc kernel, batch, sequence length và phần cứng.

Các tác động thường gặp:

- **Tham số recurrent:** hai nhánh có bộ trọng số riêng, nên số tham số phần recurrent tăng.
- **Kích thước output:** từ \(H\) lên \(2H\) nếu nối hai hướng.
- **Head phía sau:** lớp Linear nhận \(2H\) thay vì \(H\), nên có thể tăng tham số.
- **Bộ nhớ activation:** phải lưu thông tin cho cả hai hướng khi huấn luyện bằng backpropagation through time.
- **Độ trễ:** full BiRNN phải đợi đủ chuỗi hoặc đủ lookahead, không chỉ phụ thuộc tốc độ kernel.

Nếu muốn giữ output dimension gần bằng nhau giữa hai mô hình, có thể giảm hidden size mỗi hướng của BiRNN, nhưng khi đó capacity từng hướng thay đổi. So sánh công bằng cần ghi cả hidden size mỗi hướng, tổng output dimension, số tham số, FLOPs/throughput và ngân sách huấn luyện.

### 16.1. Độ trễ không chỉ là thời gian forward

Với streaming, latency từ lúc dữ liệu xuất hiện tới lúc quyết định được phát ra có thể gồm:

\[
T_{\mathrm{latency}}=
T_{\mathrm{buffer/lookahead}}+
T_{\mathrm{preprocess}}+
T_{\mathrm{model}}+
T_{\mathrm{postprocess}}+
T_{\mathrm{queue/network}}.
\]

Full BiRNN có thành phần buffer chờ phần tương lai/đợi hết chuỗi. Chunked BiRNN có lookahead và thời gian chờ chunk. Causal RNN có thể phát output sau mỗi bước, nhưng vẫn có preprocessing, model compute và queue.

Khi benchmark, báo p50/p95/p99 latency, throughput, độ dài chunk/lookahead và cách đo end-to-end. Chỉ đo thời gian gọi `model(x)` trên một tensor hoàn chỉnh sẽ bỏ qua thời gian chờ dữ liệu và không phản ánh độ trễ streaming.

## 17. Thiết kế đánh giá để phát hiện leakage tương lai

Với chuỗi thời gian, lỗi phổ biến là tạo cửa sổ train/test bằng cách chia ngẫu nhiên từng timestep hoặc window chồng lấn. Hai tập có thể chứa phần lớn cùng một lịch sử, khiến kết quả test lạc quan.

### 17.1. Xác định prediction timestamp

Với mỗi ví dụ, cần xác định:

- **Prediction time \(t\):** thời điểm hệ thống phải đưa ra dự đoán.
- **Input availability:** những feature nào đã thực sự có sẵn trước hoặc tại \(t\).
- **Target horizon:** nhãn hoặc giá trị cần dự đoán nằm trong khoảng nào sau \(t\).
- **Data latency:** feature có thể được ghi nhận muộn hơn thời điểm sự kiện xảy ra hay không.

Một feature mang timestamp \(t\) nhưng chỉ được hệ thống nhận lúc \(t+5\) không thể dùng cho dự đoán phát lúc \(t\). Nên lưu hoặc mô phỏng `available_at` khi dữ liệu có độ trễ thu thập.

### 17.2. Chia theo thời gian và thực thể

Ví dụ với dữ liệu cảm biến của nhiều máy:

- Train: các giai đoạn trước tháng 9.
- Validation: tháng 9.
- Test: tháng 10.

Nếu mục tiêu là tổng quát hóa sang máy mới, cần thêm group split theo `machine_id`. Nếu mục tiêu là dự báo tương lai cho chính các máy đã biết, có thể giữ máy trong nhiều split nhưng ranh giới thời gian phải rõ. Không có một cách chia duy nhất phù hợp cho mọi mục tiêu triển khai.

### 17.3. BiRNN offline không đồng nghĩa leakage

Nếu tại mốc dự báo \(t\), toàn bộ cửa sổ \(x_{t-W+1:t}\) đã quan sát, BiRNN có thể đọc hai chiều **bên trong cửa sổ này**. Không có leakage chỉ vì encoder có backward direction. Leakage xảy ra khi input chứa thông tin chưa sẵn có tại \(t\), chẳng hạn:

- Dùng một cửa sổ centered có cả \(x_{t+1}\) trong khi dự đoán tại \(t\).
- Fit scaler/imputer trên toàn bộ chuỗi bao gồm test tương lai.
- Dùng nhãn hoặc aggregate được tính từ khoảng thời gian sau prediction time.
- Chia các cửa sổ chồng lấn ngẫu nhiên khiến phần tương lai gần của cùng sự kiện xuất hiện trong train.

Vì vậy, cần đánh giá **thời điểm thông tin có sẵn**, không chỉ nhìn tên kiến trúc.

### 17.4. Kiểm tra prefix consistency cho mô hình causal

Với mô hình sequence labeling causal, dự đoán tại vị trí \(t\) phải giống nhau khi chạy trên prefix kết thúc ở \(t\) và khi chạy trên chuỗi dài hơn có cùng prefix, giả sử preprocessing, trạng thái ban đầu và chế độ đánh giá giống nhau:

~~~python
import torch

model.eval()
t = 5  # Vị trí cần kiểm tra, zero-based.

with torch.inference_mode():
    prefix_logits = model(x[:, :t + 1])[:, -1, :]
    full_logits = model(x)[:, t, :]

torch.testing.assert_close(prefix_logits, full_logits)
~~~

Đoạn kiểm tra giả định `model` trả logits theo từng timestep `[B,T,K]`, không dùng padding gây khác biệt và là mô hình causal. Với BiRNN đầy đủ, hai kết quả **có thể khác nhau** vì khi chạy toàn chuỗi, backward state tại \(t\) nhìn thấy suffix dài hơn. Đây là khác biệt mong đợi, không phải lỗi số học.

## 18. Quy trình chọn BiRNN hay mô hình causal

Một quy trình quyết định:

1. **Xác định input có hoàn chỉnh không:** nếu cả chuỗi có sẵn trước khi dự đoán, BiRNN là lựa chọn hợp lệ để thử.
2. **Định nghĩa latency budget:** output cần ngay, trễ 50 ms, trễ một chunk hay sau khi thu xong?
3. **Xác định đơn vị output:** toàn chuỗi, từng timestep, từng frame, từng token hay một horizon tương lai.
4. **Chọn kiến trúc phù hợp:** full BiRNN cho offline; causal RNN/GRU/LSTM cho streaming; lookahead/chunked BiRNN nếu chấp nhận trễ hữu hạn.
5. **Thiết kế train/inference nhất quán:** cùng chiều context, padding, chunk boundaries và state handling.
6. **Chia dữ liệu theo mục tiêu:** time split, group split hoặc domain split phù hợp.
7. **Đo đồng thời chất lượng và vận hành:** metric tác vụ, p95 latency, throughput, bộ nhớ, tỷ lệ miss deadline.
8. **Kiểm tra prefix/chunk:** so output theo từng phần dữ liệu để xác nhận không vô tình dùng tương lai.

### Bảng quyết định nhanh

| Điều kiện | Hướng thiết kế khởi đầu |
|---|---|
| Có toàn bộ câu/tài liệu trước khi gán nhãn | BiLSTM/BiGRU |
| Có toàn bộ file audio trước khi nhận dạng | BiRNN offline có thể phù hợp |
| Phải phát nhãn ngay khi frame/timestep đến | Unidirectional RNN/GRU/LSTM |
| Có thể chờ một số frame tương lai | Lookahead-limited hoặc chunked BiRNN |
| Dự báo horizon từ một cửa sổ lịch sử hoàn chỉnh | BiRNN encoder có thể dùng trong cửa sổ lịch sử |
| Sinh chuỗi đích từng token | Decoder causal/autoregressive; encoder hai chiều chỉ khi source đã có |
| Latency cực thấp và throughput lớn | So causal RNN với causal convolution/Transformer theo benchmark |

## 19. Các lỗi thường gặp

| Lỗi | Vì sao xảy ra | Cách khắc phục |
|---|---|---|
| Dùng BiRNN cho output tức thời | Nhánh backward cần phần tử tương lai | Dùng causal RNN hoặc lookahead/chunk có giới hạn |
| Train full sequence, infer prefix | Ngữ cảnh train khác inference | Huấn luyện với cùng giao thức streaming/prefix |
| Bỏ backward branch lúc inference | Head và biểu diễn đã học với hai hướng | Thiết kế/huấn luyện lại mô hình causal |
| Lấy `output[:, -1, :]` làm hai final states | Backward state ở vị trí cuối không phải final backward state toàn chuỗi | Dùng `h_n[-2]` và `h_n[-1]` ở layer cuối |
| Quên chiều output tăng gấp đôi | `bidirectional=True` nối hai hướng | Đặt head `in_features=2*hidden_size` |
| Nhầm shape hidden state với batch-first | `batch_first` không áp dụng cho hidden state | Đọc shape `[layers*directions, B, H]` |
| Dùng padded batch mà không pack/mask | PAD đi vào recurrence, nhất là nhánh backward | Dùng packed sequences hoặc mask hợp lệ |
| Không reset state giữa stream | Trạng thái của thực thể trước rò sang thực thể sau | Quản lý state theo stream/session |
| Chia ngẫu nhiên các cửa sổ thời gian | Các cửa sổ tương quan/chồng lấn lọt qua split | Chia theo thời gian/thực thể |
| Đánh giá latency chỉ bằng forward trên chuỗi đầy đủ | Bỏ qua buffer/lookahead/queue | Đo end-to-end theo stream |
| Dùng backward context qua ranh giới target | Mô hình vô tình nhìn nhãn tương lai | Xác định prediction time và availability của feature |
| So BiRNN với RNN nhưng hidden size không rõ | Capacity/output dimension khác | Báo hidden size mỗi hướng, tham số và compute |

## 20. Bài tập thực hành

### Bài A — Xác định ngữ cảnh của hai hướng

Một chuỗi có 6 phần tử \(x_1,\ldots,x_6\). Với BiRNN đầy đủ:

1. Forward state tại \(t=3\) phụ thuộc vào những phần tử nào?
2. Backward state tại \(t=3\) phụ thuộc vào những phần tử nào?
3. Nếu hệ thống chỉ nhận đến \(x_3\), có thể tính chính xác backward state tại \(t=3\) như khi có đủ chuỗi không? Giải thích.

### Bài B — Shape của BiGRU trong PyTorch

Một `nn.GRU` có `input_size=24`, `hidden_size=40`, `num_layers=2`, `bidirectional=True`, `batch_first=True`. Input có shape `[8,15,24]`.

1. Shape của `output` là gì?
2. Shape của `h_n` là gì?
3. Lớp Linear để phân loại từng timestep thành 6 nhãn cần `in_features` và `out_features` bao nhiêu?
4. `batch_first=True` có thay đổi shape `h_n` không?

### Bài C — Sequence classification và final hidden state

Một BiLSTM một layer, hidden size 32, batch size 10, dùng để phân loại toàn câu thành 4 lớp.

1. Lấy hai final hidden states từ `h_n` bằng chỉ số nào?
2. Shape của vector nối hai hướng là gì?
3. Shape logits của classifier là gì?
4. Vì sao `output[:, -1, :]` không thay thế trực tiếp cho vector nối final states?

### Bài D — Dự báo chuỗi thời gian

Tại 12:00, hệ thống đã có 48 mẫu cảm biến theo giờ từ 12:00 hôm trước đến 12:00 hiện tại và muốn dự báo 3 giờ tiếp theo.

1. Có thể dùng BiRNN để mã hóa 48 mẫu lịch sử không?
2. Dữ liệu nào tuyệt đối không được đưa vào encoder?
3. Nếu muốn phát cảnh báo mỗi giờ ngay khi mẫu mới đến, nên cân nhắc kiến trúc nào?
4. Nêu hai nguy cơ leakage ngoài việc dùng trực tiếp giá trị tương lai.

### Bài E — Thiết kế streaming có lookahead

Một hệ thống nhận audio theo frame 20 ms và chấp nhận lookahead tối đa 5 frame.

1. Độ trễ chờ tương lai tối thiểu do lookahead là bao nhiêu ms?
2. Vì sao đây không còn là zero-latency?
3. Nêu hai yếu tố khác cần cộng vào end-to-end latency.
4. Vì sao phải huấn luyện/đánh giá với cùng giới hạn lookahead khi triển khai?

### Bài F — Chuỗi có padding

Một batch có ba chuỗi độ dài 5, 3 và 2, được pad thành `[3,5,D]`.

1. Vì sao chạy BiRNN trực tiếp trên tensor padded có thể làm biểu diễn chuỗi ngắn sai?
2. API PyTorch nào giúp bỏ qua vị trí padding trong recurrent computation?
3. Khi tính loss cho sequence labeling, cần xử lý target padding ra sao?

### Bài G — Chọn kiến trúc theo yêu cầu

Chọn full BiRNN, chunked/lookahead BiRNN hoặc causal RNN cho từng tình huống và giải thích:

1. Gán nhãn thực thể cho tài liệu đã tải đầy đủ.
2. Phát hiện bất thường ngay khi sensor stream đến.
3. Nhận dạng audio trực tiếp, chấp nhận trễ tối đa 100 ms.
4. Dự báo ngày mai từ 30 ngày dữ liệu lịch sử đã kết thúc.

## 21. Tự đối chiếu

**Bài A:** Forward state tại \(t=3\) dùng \(x_1,x_2,x_3\). Backward state tại \(t=3\) dùng \(x_3,x_4,x_5,x_6\). Nếu mới nhận đến \(x_3\), chưa có \(x_4,x_5,x_6\), nên không thể tính backward state giống kết quả full sequence.

**Bài B:** Có 2 directions, output dimension mỗi timestep là \(2\times40=80\), nên `output` `[8,15,80]`. Hidden state có `[num_layers × directions, B, H]` = `[4,8,40]`. Tagging head là `Linear(80,6)`. `batch_first` không thay đổi shape hidden state.

**Bài C:** `h_n[-2]` là forward final state và `h_n[-1]` là backward final state của layer cuối. Mỗi state `[10,32]`; vector nối `[10,64]`; logits `[10,4]`. `output[:, -1, :]` chứa forward state cuối nhưng phần backward ở vị trí cuối không phải backward final state đã đọc toàn chuỗi theo chiều ngược.

**Bài D:** Có thể dùng BiRNN trên cửa sổ 48 mẫu lịch sử vì toàn bộ dữ liệu đó đã có lúc 12:00. Không đưa mẫu từ sau 12:00 hoặc feature chỉ được ghi nhận sau mốc dự báo vào encoder. Nếu cảnh báo từng giờ khi dữ liệu đến, cân nhắc GRU/LSTM một chiều hoặc kiến trúc causal. Leakage khác có thể đến từ scaler/imputer fit trên toàn bộ thời gian, hoặc chia cửa sổ chồng lấn ngẫu nhiên khiến cùng giai đoạn/sự kiện xuất hiện trong train và test.

**Bài E:** Lookahead 5 frame × 20 ms = 100 ms thời gian chờ tương lai tối thiểu. Đây không phải zero-latency vì phải đợi 5 frame chưa đến. End-to-end còn có preprocessing/feature extraction, model compute, postprocessing, buffering và network/queue. Huấn luyện với full future nhưng triển khai lookahead ngắn tạo mismatch ngữ cảnh; cần huấn luyện/đánh giá theo cùng chế độ và đo chất lượng tại đúng latency budget.

**Bài F:** Nhánh backward có thể đi qua các vị trí PAD ở cuối trước khi xử lý dữ liệu thật, làm state bị ảnh hưởng. `pack_padded_sequence` cho phép recurrent module bỏ qua phần padding theo lengths. Khi tính loss labeling, gán ignore index cho target padding hoặc mask chỉ các vị trí hợp lệ.

**Bài G:**

1. **Full BiRNN:** toàn bộ tài liệu có sẵn, context hai phía hữu ích.
2. **Causal RNN:** cần quyết định ngay khi sensor sample đến.
3. **Chunked/lookahead BiRNN:** có ngân sách trễ 100 ms, cần kiểm chứng chunk/lookahead tương ứng và end-to-end latency.
4. **Full BiRNN encoder có thể phù hợp:** 30 ngày lịch sử đã kết thúc trước thời điểm dự báo; không đưa dữ liệu ngày mai vào input.

## 22. Ghi nhớ

- **BiRNN** có hai nhánh: forward đọc từ đầu tới cuối, backward đọc từ cuối về đầu; output tại \(t\) thường nối hai hidden states và có kích thước \(2H\).
- Nhánh backward tại \(t\) phụ thuộc phần suffix \(x_{t:T}\), vì thế **full BiRNN cần toàn bộ chuỗi hoặc phải đợi/lookahead**.
- BiRNN phù hợp với offline sequence labeling/classification khi chuỗi đã hoàn chỉnh; không phù hợp cho output tức thời từng timestep nếu tương lai chưa đến.
- **Dự báo horizon từ một cửa sổ lịch sử hoàn chỉnh vẫn có thể dùng BiRNN** bên trong cửa sổ, miễn là không đưa thông tin sau prediction time vào input.
- Lookahead/chunked BiRNN giảm thời gian chờ so với full sequence nhưng vẫn có latency và cần huấn luyện/đánh giá đúng giao thức chunk.
- Trong PyTorch, `bidirectional=True` làm output có chiều cuối \(2H\); hidden state có shape `[num_layers*2, B, H]`, không phụ thuộc `batch_first`.
- Với sequence classification, nối final states `h_n[-2]` và `h_n[-1]`; với độ dài khác nhau, dùng packed sequences hoặc mask padding đúng cách.
- Không bỏ nhánh backward ở inference sau khi train BiRNN rồi kỳ vọng giữ nguyên chất lượng; hãy thiết kế causal model nếu yêu cầu online.
- Đánh giá phải ghi rõ prediction time, feature availability, lookahead, chunk size, latency end-to-end, throughput và cách chia dữ liệu theo thời gian/thực thể.

BiRNN mở rộng khả năng biểu diễn chuỗi bằng ngữ cảnh hai phía, nhưng lợi ích ấy chỉ hợp lệ khi phần tương lai đã có hoặc độ trễ được chấp nhận rõ ràng. **Chọn kiến trúc theo thời điểm dữ liệu có sẵn và thời điểm cần phát dự đoán** là nguyên tắc cốt lõi để tránh leakage và xây hệ thống tuần tự có thể triển khai thực tế.
