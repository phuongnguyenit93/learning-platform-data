# Sequence-to-sequence với encoder, decoder và teacher forcing

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích bài toán **sequence-to-sequence (seq2seq)** và các ứng dụng chuyển một chuỗi đầu vào thành một chuỗi đầu ra có độ dài khác nhau.
2. Mô tả vai trò của encoder, decoder, trạng thái ẩn, token bắt đầu/kết thúc và biểu diễn ngữ cảnh.
3. Diễn giải cách decoder sinh chuỗi tự hồi quy và cách tính xác suất của toàn bộ chuỗi đầu ra.
4. Giải thích **teacher forcing**, cách dịch chuỗi target sang phải và cách tính loss trên token đích.
5. Phân tích khác biệt giữa huấn luyện bằng token đúng và suy luận bằng token mô hình tự dự đoán; hiểu exposure bias và scheduled sampling.
6. Xây dựng vòng train và greedy decoding cơ bản bằng PyTorch, xử lý padding, EOS, mask và shape tensor.
7. Đánh giá seq2seq bằng metric phù hợp, kiểm soát leakage và phân tích lỗi ở cấp chuỗi.

Bài thuộc chương **Mạng tuần tự** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Seq2seq là một khuôn mẫu quan trọng khi đầu vào và đầu ra đều là chuỗi nhưng không nhất thiết cùng độ dài, chẳng hạn dịch máy, tóm tắt, nhận dạng tiếng nói và chuyển đổi chuỗi thời gian.

> **Ý chính:** Encoder đọc chuỗi nguồn và tạo biểu diễn; decoder sinh chuỗi đích từng bước. Trong huấn luyện, teacher forcing thường đưa token đích đúng ở bước trước làm đầu vào decoder. Khi suy luận, token trước đó phải do chính mô hình dự đoán. Khác biệt này giúp huấn luyện dễ tối ưu hơn nhưng cũng tạo ra exposure bias cần được đánh giá.

## 1. Bài toán sequence-to-sequence

Trong phân loại chuỗi, mô hình thường ánh xạ một chuỗi đầu vào thành một nhãn hoặc vector cố định. Trong **sequence-to-sequence**, mô hình ánh xạ một chuỗi nguồn sang một chuỗi đích:

\[
X=(x_1,x_2,\ldots,x_S)
\quad\longrightarrow\quad
Y=(y_1,y_2,\ldots,y_T).
\]

Trong đó:

- \(S\): độ dài chuỗi nguồn.
- \(T\): độ dài chuỗi đích; thường khác \(S\).
- \(x_s\): token/quan sát thứ \(s\) của nguồn.
- \(y_t\): token/giá trị thứ \(t\) của đích.

Ví dụ:

| Tác vụ | Chuỗi nguồn | Chuỗi đích |
|---|---|---|
| Dịch máy | Câu tiếng Việt | Câu tiếng Anh |
| Tóm tắt | Một tài liệu dài | Một đoạn tóm tắt ngắn |
| Nhận dạng tiếng nói | Các frame âm học | Chuỗi ký tự hoặc token |
| Chuyển đổi chuỗi thời gian | Đoạn tín hiệu cảm biến | Chuỗi dự báo hoặc chuỗi đã biến đổi |
| Hội thoại | Lịch sử hội thoại | Câu trả lời tiếp theo |

Mô hình cần học cả **nội dung** lẫn **thứ tự** của đầu ra. Một chuỗi đích có thể kết thúc sớm hoặc dài hơn dự kiến, vì vậy decoder cần một cơ chế xác định khi nào dừng.

### 1.1. Token đặc biệt

Trong seq2seq dạng token, thường có các token:

- **BOS** (beginning of sequence): báo hiệu bắt đầu chuỗi đích.
- **EOS** (end of sequence): báo hiệu kết thúc chuỗi đích.
- **PAD** (padding): lấp đầy batch để các chuỗi có cùng chiều dài tensor.
- **UNK** (unknown): biểu diễn token ngoài từ vựng, nếu pipeline dùng từ vựng hữu hạn.

Một chuỗi target huấn luyện có thể lưu dưới dạng:

\[
[y_1,y_2,\ldots,y_T,\mathrm{EOS}]
\]

và decoder nhận:

\[
[\mathrm{BOS},y_1,\ldots,y_T].
\]

Hai dãy này lệch nhau một vị trí. Ở mỗi bước, decoder nhận token đứng trước và được yêu cầu dự đoán token kế tiếp.

## 2. Kiến trúc encoder–decoder

### 2.1. Encoder

Encoder đọc chuỗi nguồn và biến đổi nó thành biểu diễn có ích cho việc sinh chuỗi đích. Với RNN/GRU/LSTM, encoder xử lý lần lượt các phần tử:

\[
h_s^{enc}=f_{enc}(x_s,h_{s-1}^{enc}).
\]

Ở cuối chuỗi, hidden state có thể đóng vai trò tóm tắt thông tin nguồn:

\[
c=h_S^{enc}.
\]

Trong mô hình encoder–decoder cơ bản không attention, vector \(c\) được dùng để khởi tạo decoder hoặc làm ngữ cảnh cho toàn bộ quá trình sinh.

Với LSTM, trạng thái gồm hidden state \(h_s\) và cell state \(c_s\). Cần phân biệt cell state của LSTM với vector context thường cũng được ký hiệu \(c\); trong code nên đặt tên khác để tránh nhầm.

### 2.2. Decoder

Decoder sinh từng token đích. Với decoder RNN:

\[
h_t^{dec}=f_{dec}(e(y_{t-1}),h_{t-1}^{dec},c),
\]

\[
p(y_t\mid y_{<t},X)=
\operatorname{softmax}(W_oh_t^{dec}+b_o).
\]

Trong đó \(e(y_{t-1})\) là embedding của token đầu vào ở bước trước. Hidden state ban đầu thường được khởi tạo từ trạng thái cuối encoder hoặc qua một lớp chiếu:

\[
h_0^{dec}=g(h_S^{enc}).
\]

Hàm \(g\) có thể là đồng nhất nếu hai hidden dimension tương thích, hoặc là Linear + activation nếu cần chuyển chiều.

### 2.3. Sơ đồ tổng quát

~~~mermaid
flowchart LR
    X["Chuỗi nguồn x1...xS"] --> E["Encoder"]
    E --> C["Context / encoder states"]
    C --> D["Decoder"]
    BOS["BOS"] --> D
    D --> Y1["Dự đoán y1"]
    Y1 --> Y2["Dự đoán y2"]
    Y2 --> YT["... yt"]
    YT --> EOS["EOS / dừng"]
~~~

Trong huấn luyện với teacher forcing, đầu vào decoder ở bước kế tiếp thường là token ground truth, không phải token vừa dự đoán. Khi suy luận, đầu vào kế tiếp là token được mô hình sinh ra.

## 3. Xác suất chuỗi và mục tiêu huấn luyện

Theo quy tắc chuỗi xác suất:

\[
\boxed{
P(Y\mid X)=\prod_{t=1}^{T}
P(y_t\mid y_1,\ldots,y_{t-1},X).
}
\]

Lấy log:

\[
\log P(Y\mid X)=
\sum_{t=1}^{T}\log P(y_t\mid y_{<t},X).
\]

Mục tiêu maximum likelihood tương đương tối thiểu hóa negative log-likelihood:

\[
\boxed{
\mathcal L_{\mathrm{NLL}}
=-\sum_{t=1}^{T}
\log P(y_t^{*}\mid y_{<t}^{*},X).
}
\]

Ở đây \(y_t^*\) là token đích đúng. Nếu dùng padding, chỉ tính loss trên các vị trí hợp lệ:

\[
\mathcal L=
-\frac{
\sum_{b,t}m_{b,t}
\log P(y_{b,t}^{*}\mid y_{b,<t}^{*},X_b)
}{
\sum_{b,t}m_{b,t}
},
\]

với \(m_{b,t}=1\) ở token thật (thường gồm EOS) và bằng 0 ở PAD. Cách chia trung bình theo số token hợp lệ giúp loss ít phụ thuộc độ dài batch hơn so với lấy mean trên cả phần padding.

## 4. Teacher forcing là gì?

**Teacher forcing** là chiến lược huấn luyện trong đó decoder nhận token đích đúng ở bước trước làm đầu vào tại bước hiện tại.

Giả sử target là:

\[
[\mathrm{BOS},\ \text{Tôi},\ \text{đang},\ \text{học},\ \mathrm{EOS}].
\]

Các cặp input–target của decoder là:

| Bước | Decoder input | Token cần dự đoán |
|---:|---|---|
| 1 | BOS | Tôi |
| 2 | Tôi | đang |
| 3 | đang | học |
| 4 | học | EOS |

Khi teacher forcing được dùng hoàn toàn, mô hình không cần dùng dự đoán của chính nó để tạo input cho bước tiếp theo trong quá trình train. Mỗi vị trí được giám sát bằng token đúng ở vị trí kế tiếp.

### 4.1. Vì sao teacher forcing hữu ích?

- **Tín hiệu học ổn định:** decoder luôn được điều kiện hóa trên prefix đúng của câu đích.
- **Học song song hơn ở một số kiến trúc:** với RNN, recurrence vẫn chạy tuần tự theo thời gian; nhưng input từng bước đã biết trước. Với Transformer decoder, toàn bộ shifted target có thể đưa vào cùng lượt forward nhờ causal mask.
- **Giảm lỗi dây chuyền lúc đầu:** một dự đoán sai ở bước sớm không lập tức làm thay đổi input của tất cả bước sau trong batch huấn luyện.
- **Tối ưu likelihood trực tiếp:** loss ở mỗi bước được tính theo prefix ground truth, phù hợp mục tiêu maximum likelihood.

### 4.2. Teacher forcing không phải là cho decoder xem token tương lai

Decoder chỉ nhận token **đứng trước** vị trí cần dự đoán. Với Transformer, target được dịch phải và causal mask chặn attention tới các vị trí tương lai. Nếu để decoder nhìn thấy token đích tại chính vị trí đang dự đoán hoặc token ở tương lai, mô hình bị rò rỉ nhãn và loss không còn đo khả năng dự đoán đúng.

## 5. Teacher forcing ratio

Một cấu hình phổ biến là xác suất sử dụng token đúng tại mỗi bước, gọi là teacher forcing ratio \(r\):

\[
r=P(\text{dùng token ground truth ở bước kế tiếp}).
\]

- \(r=1\): luôn dùng token đúng (full teacher forcing).
- \(r=0\): luôn dùng token mô hình vừa dự đoán (free-running trong quá trình train).
- \(0<r<1\): trộn token đúng và token dự đoán theo một quy tắc lấy mẫu.

Teacher forcing ratio có thể đặt cố định hoặc thay đổi theo thời gian. Trong cách huấn luyện phổ biến nhất, \(r=1\) là baseline đơn giản và ổn định; sau đó mới thử lịch giảm ratio nếu có lý do thực nghiệm.

### 5.1. Lấy mẫu ở cấp batch hay từng mẫu/từng bước?

Có nhiều quy tắc:

- Một quyết định cho cả batch ở mỗi timestep.
- Một quyết định riêng cho mỗi mẫu trong batch.
- Một quyết định riêng cho từng mẫu và từng timestep.
- Lịch xác suất thay đổi theo epoch hoặc số bước train.

Các quy tắc này tạo phân phối prefix khác nhau. Khi báo cáo thí nghiệm, cần ghi cách lấy mẫu, ratio ban đầu/cuối và lịch thay đổi, không chỉ ghi "dùng scheduled teacher forcing".

## 6. Exposure bias và sai khác train–inference

Trong train với teacher forcing, decoder thường thấy prefix đúng:

\[
y_1^*,y_2^*,\ldots,y_{t-1}^*.
\]

Khi inference, decoder chỉ thấy prefix do chính nó sinh:

\[
\hat y_1,\hat y_2,\ldots,\hat y_{t-1}.
\]

Nếu một token đầu tiên sai, các bước sau có thể nhận một ngữ cảnh chưa từng xuất hiện thường xuyên trong train. Lỗi có thể lan truyền và làm cả câu đầu ra kém chất lượng. Sự khác biệt giữa phân phối prefix khi train và inference được gọi là **exposure bias**.

Ví dụ, mô hình cần sinh "Tôi đang học máy". Nếu bước đầu dự đoán "Bạn", các bước sau phải tiếp tục dựa trên "Bạn" thay vì prefix đúng "Tôi". Mô hình có thể vẫn sinh câu hợp ngữ pháp nhưng lệch nội dung, hoặc rơi vào một chuỗi lặp.

### 6.1. Teacher forcing cao có phải luôn tốt?

Teacher forcing cao thường giúp tối ưu likelihood ổn định, nhưng không bảo đảm khả năng sinh tự do tốt. Giảm teacher forcing quá sớm hoặc quá mạnh cũng có thể làm việc học khó hơn vì mô hình phải điều kiện hóa trên những prefix sai khi nó chưa biết cách sửa lỗi.

Không có ratio tối ưu chung cho mọi tác vụ. Cần chọn theo validation metric trong chế độ sinh tự do, không chỉ dựa vào train loss.

### 6.2. Cách giảm tác động của exposure bias

- **Scheduled sampling:** dần thay một phần token ground truth bằng token mô hình dự đoán.
- **Sequence-level training:** tối ưu mục tiêu ở cấp chuỗi hoặc metric gần với mục tiêu sử dụng, khi phương pháp và tác vụ phù hợp.
- **Data augmentation/noise trên prefix:** huấn luyện decoder chịu được một số prefix bị nhiễu có kiểm soát.
- **Beam search hoặc decoding policy phù hợp:** cải thiện quá trình tìm chuỗi khi inference, nhưng không loại bỏ hoàn toàn sai khác phân phối prefix.
- **Đánh giá free-running thường xuyên:** kiểm tra đầu ra thực tế thay vì chỉ nhìn loss teacher-forced.

## 7. Scheduled sampling

Scheduled sampling thay đổi xác suất dùng token đúng theo thời gian. Một lịch minh họa có thể giảm ratio từ gần 1 xuống một giá trị thấp hơn khi mô hình đã học được dự đoán cơ bản.

Một dạng lịch tuyến tính:

\[
r(e)=\max(r_{\min},1-\alpha e),
\]

trong đó \(e\) là epoch và \(\alpha\) là tốc độ giảm. Các lịch khác có thể giảm theo hàm inverse sigmoid hoặc theo số bước train.

### 7.1. Ưu điểm

- Decoder dần tiếp xúc với prefix do mô hình sinh.
- Có thể giảm khoảng cách giữa điều kiện hóa trong train và inference.
- Có thể hữu ích khi lỗi ở bước đầu thường làm chuỗi hỏng ở các bước sau.

### 7.2. Giới hạn

- Token được lấy từ argmax hoặc sampling thường không truyền gradient qua lựa chọn rời rạc.
- Prefix dự đoán sai có thể tạo tín hiệu học nhiễu, nhất là ở giai đoạn đầu.
- Lịch ratio là một hyperparameter khác cần điều chỉnh.
- Scheduled sampling không bảo đảm tối ưu trực tiếp metric cấp chuỗi; cách lấy mẫu và objective có thể không nhất quán với maximum likelihood.

Vì vậy, nên xem scheduled sampling là một biến thể cần ablation, không phải kỹ thuật mặc định luôn tốt hơn full teacher forcing.

## 8. Attention: không nén toàn bộ nguồn vào một vector

Encoder–decoder cơ bản dùng một context vector cuối cùng cho toàn bộ quá trình sinh. Với chuỗi nguồn dài, một vector cố định có thể trở thành nút thắt thông tin.

Attention cho phép decoder nhìn lại các encoder states ở từng bước. Gọi encoder outputs là:

\[
H=(h_1^{enc},\ldots,h_S^{enc}).
\]

Tại bước \(t\), decoder tính điểm tương thích:

\[
e_{t,s}=\operatorname{score}(h_{t-1}^{dec},h_s^{enc}),
\]

trọng số attention:

\[
\alpha_{t,s}=
\frac{\exp(e_{t,s})}{\sum_{j=1}^{S}\exp(e_{t,j})},
\]

và context:

\[
\boxed{c_t=\sum_{s=1}^{S}\alpha_{t,s}h_s^{enc}.}
\]

Decoder dùng \(c_t\) cùng trạng thái trước để dự đoán token tiếp theo. Nhờ đó, mỗi token đầu ra có thể tập trung vào các phần khác nhau của chuỗi nguồn.

### 8.1. Luồng attention

~~~mermaid
flowchart TD
    X["Source tokens"] --> E["Encoder"]
    E --> H["Encoder states h1...hS"]
    H --> A["Attention scores"]
    D["Decoder state ở bước t"] --> A
    A --> W["Softmax: alpha(t,1...S)"]
    H --> C["Weighted sum context c(t)"]
    W --> C
    C --> O["Decoder output / next-token logits"]
    D --> O
~~~

### 8.2. Mask nguồn

Trong batch có padding, attention không được phân bổ trọng số vào vị trí PAD. Nếu source mask có giá trị True ở token thật, có thể đặt score của vị trí không hợp lệ thành âm vô cực trước softmax:

\[
e_{t,s}=-\infty\quad\text{nếu }x_s=\mathrm{PAD}.
\]

Nếu không mask, mô hình có thể học sử dụng vị trí padding như thông tin giả và kết quả phụ thuộc độ dài padding của batch.

## 9. Teacher forcing trong Transformer seq2seq

Transformer encoder–decoder không dùng recurrence như GRU/LSTM, nhưng nguyên tắc teacher forcing vẫn tương tự.

Với target:

\[
[y_1,y_2,\ldots,y_T,\mathrm{EOS}],
\]

decoder input được dịch phải:

\[
[\mathrm{BOS},y_1,y_2,\ldots,y_T].
\]

Trong một forward pass, decoder có thể xử lý các vị trí target song song. **Causal mask** bảo đảm vị trí \(t\) chỉ attention tới các vị trí không vượt quá \(t\) trong decoder input, tương ứng chỉ biết prefix trước token cần dự đoán. Padding mask loại các vị trí PAD.

| Thành phần | RNN/GRU/LSTM decoder | Transformer decoder |
|---|---|---|
| Trạng thái tuần tự | Hidden/cell state qua từng bước. | Self-attention và positional information. |
| Teacher forcing | Cấp token đúng ở bước trước. | Shift target sang phải làm decoder input. |
| Mask tương lai | Thường tự nhiên do xử lý từng bước. | Cần causal mask khi train song song. |
| Parallelism khi train | Recurrence theo thời gian hạn chế song song. | Có thể tính nhiều vị trí cùng lúc. |
| Inference | Sinh autoregressive từng bước. | Thường vẫn sinh autoregressive từng token. |

Teacher forcing không phải một kiến trúc riêng. Nó là cách tạo đầu vào decoder khi huấn luyện mô hình sinh tự hồi quy.

## 10. Chuẩn bị dữ liệu và dịch target

Một batch seq2seq thường gồm:

- source tokens: \([B,S]\).
- decoder input: \([B,T]\), bắt đầu bằng BOS và không chứa token cuối cùng trong target đã shift.
- target labels: \([B,T]\), bắt đầu từ token đầu tiên cần dự đoán và thường gồm EOS.
- source lengths hoặc source mask để bỏ qua padding.
- target padding mask hoặc ignore_index cho loss.

Ví dụ một mẫu:

| Tensor | Dãy token |
|---|---|
| Target đầy đủ | [Tôi, đang, học, EOS] |
| Decoder input | [BOS, Tôi, đang, học] |
| Target labels | [Tôi, đang, học, EOS] |

Khi padding nhiều mẫu thành batch, ví dụ:

~~~text
decoder_input:
[BOS, Tôi, đang, học]
[BOS, Bạn, học, PAD]

target:
[Tôi, đang, học, EOS]
[Bạn, học, EOS, PAD]
~~~

PAD trong target không được tính vào loss. EOS là nhãn thật và phải được tính loss để mô hình học dừng đúng lúc.

### 10.1. Tránh lệch một vị trí

Lỗi phổ biến là đưa target chưa shift vào decoder và cũng dùng chính target đó làm nhãn. Khi đó decoder có thể nhìn thấy token cần dự đoán, làm loss thấp giả tạo.

Hãy kiểm tra bằng một ví dụ nhỏ rằng:

- input ở vị trí 0 là BOS.
- logits ở vị trí 0 được so với target token đầu tiên.
- logits ở vị trí cuối hợp lệ được so với EOS.

## 11. PyTorch: encoder–decoder GRU với teacher forcing

Ví dụ dưới đây dùng GRU một chiều, batch_first=True và cùng hidden dimension cho encoder/decoder để minh họa cơ chế cơ bản. Target tensor không chứa BOS; nó có dạng [token_1, ..., EOS, PAD, ...].

~~~python
import random
import torch
from torch import nn


class Seq2SeqGRU(nn.Module):
    def __init__(
        self,
        src_vocab_size,
        tgt_vocab_size,
        embedding_dim,
        hidden_dim,
        bos_id,
        pad_id,
    ):
        super().__init__()
        self.bos_id = bos_id
        self.pad_id = pad_id

        self.src_embedding = nn.Embedding(
            src_vocab_size, embedding_dim, padding_idx=pad_id
        )
        self.tgt_embedding = nn.Embedding(
            tgt_vocab_size, embedding_dim, padding_idx=pad_id
        )
        self.encoder = nn.GRU(
            embedding_dim, hidden_dim, batch_first=True
        )
        self.decoder = nn.GRU(
            embedding_dim, hidden_dim, batch_first=True
        )
        self.output_projection = nn.Linear(hidden_dim, tgt_vocab_size)

    def encode(self, src):
        # src: [B, S]
        embedded = self.src_embedding(src)       # [B, S, E]
        _, hidden = self.encoder(embedded)       # [1, B, H]
        return hidden

    def forward(self, src, target, teacher_forcing_ratio=1.0):
        # target: [B, T], không chứa BOS; có thể chứa EOS và PAD.
        if target.ndim != 2:
            raise ValueError("target phải có shape [B, T]")
        if not 0.0 <= teacher_forcing_ratio <= 1.0:
            raise ValueError("teacher_forcing_ratio phải nằm trong [0, 1]")

        batch_size, target_len = target.shape
        hidden = self.encode(src)
        input_token = torch.full(
            (batch_size, 1),
            self.bos_id,
            dtype=torch.long,
            device=src.device,
        )

        all_logits = []
        for t in range(target_len):
            embedded = self.tgt_embedding(input_token)  # [B, 1, E]
            decoder_output, hidden = self.decoder(embedded, hidden)
            step_logits = self.output_projection(decoder_output)
            # step_logits: [B, 1, V]
            all_logits.append(step_logits)

            predicted = step_logits.argmax(dim=-1)  # [B, 1]
            use_teacher = (
                random.random() < teacher_forcing_ratio
            )
            if use_teacher:
                input_token = target[:, t:t + 1]
            else:
                input_token = predicted

        return torch.cat(all_logits, dim=1)  # [B, T, V]


# Các ID chỉ là ví dụ; trong bài toán thật lấy từ tokenizer/vocabulary.
PAD_ID = 0
BOS_ID = 1
EOS_ID = 2

model = Seq2SeqGRU(
    src_vocab_size=5000,
    tgt_vocab_size=6000,
    embedding_dim=128,
    hidden_dim=256,
    bos_id=BOS_ID,
    pad_id=PAD_ID,
)

src = torch.tensor([
    [10, 11, 12, 13, 0],
    [21, 22, 23, 0, 0],
])
target = torch.tensor([
    [31, 32, 33, EOS_ID],
    [41, 42, EOS_ID, PAD_ID],
])

logits = model(src, target, teacher_forcing_ratio=1.0)
print("logits shape:", tuple(logits.shape))  # [2, 4, 6000]
~~~

Để giữ ví dụ tập trung vào teacher forcing, encoder trên chưa pack chuỗi theo source lengths. GRU vẫn đọc cả vị trí PAD; embedding padding được đặt bằng vector zero ban đầu nhưng trạng thái GRU vẫn có thể thay đổi qua bước padding. Trong hệ thống thật, nên dùng lengths với pack_padded_sequence hoặc mask/encoder phù hợp để hidden state không bị ảnh hưởng bởi padding. Nếu dùng bidirectional encoder, cần ghép/chiếu hidden states đúng cách trước khi khởi tạo decoder.

### 11.1. Tính loss bỏ qua PAD

~~~python
criterion = nn.CrossEntropyLoss(ignore_index=PAD_ID)
optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)

model.train()
optimizer.zero_grad(set_to_none=True)

logits = model(src, target, teacher_forcing_ratio=1.0)
# logits: [B, T, V]; target: [B, T]
loss = criterion(
    logits.reshape(-1, logits.size(-1)),
    target.reshape(-1),
)

loss.backward()
torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
optimizer.step()

print("loss:", float(loss.detach()))
~~~

CrossEntropyLoss nhận logits chưa qua softmax và class index. ignore_index=PAD_ID loại các vị trí PAD khỏi loss. Nếu PAD_ID trùng một nhãn hợp lệ hoặc target có quy ước khác, phải điều chỉnh tokenizer và loss cho nhất quán.

Trong ví dụ này teacher forcing ratio bằng 1, nên mỗi bước nhận token đích đúng. Khi dùng ratio nhỏ hơn 1, code lấy một quyết định cho cả batch tại mỗi timestep; đây chỉ là một biến thể sampling đơn giản, không phải lựa chọn duy nhất.

## 12. Greedy decoding khi suy luận

Khi inference, không có target đúng để đưa vào decoder. Ta bắt đầu từ BOS, lấy token có xác suất cao nhất, rồi đưa token đó trở lại decoder:

\[
\hat y_t=\arg\max_v P(v\mid\hat y_{<t},X).
\]

Quá trình dừng khi sinh EOS hoặc đạt max length. Đây là **greedy decoding**.

~~~python
@torch.no_grad()
def greedy_decode(model, src, bos_id, eos_id, max_len, pad_id):
    model.eval()
    hidden = model.encode(src)
    batch_size = src.size(0)
    input_token = torch.full(
        (batch_size, 1), bos_id,
        dtype=torch.long, device=src.device
    )

    generated = []
    finished = torch.zeros(
        batch_size, dtype=torch.bool, device=src.device
    )

    for _ in range(max_len):
        embedded = model.tgt_embedding(input_token)
        decoder_output, hidden = model.decoder(embedded, hidden)
        logits = model.output_projection(decoder_output[:, -1, :])
        next_token = logits.argmax(dim=-1)

        # Mẫu đã kết thúc tiếp tục nhận PAD trong batch.
        next_token = torch.where(
            finished,
            torch.full_like(next_token, pad_id),
            next_token,
        )
        generated.append(next_token)
        finished = finished | (next_token == eos_id)
        input_token = next_token.unsqueeze(1)

        if bool(finished.all()):
            break

    if not generated:
        return torch.empty(
            batch_size, 0, dtype=torch.long, device=src.device
        )
    return torch.stack(generated, dim=1)
~~~

Greedy decoding đơn giản và nhanh nhưng chỉ giữ một lựa chọn tốt nhất tại mỗi bước; token tốt nhất cục bộ không nhất thiết tạo chuỗi có xác suất tổng cao nhất. Với tác vụ phù hợp, có thể dùng beam search hoặc sampling. Cần báo decoding policy khi so sánh kết quả.

## 13. Beam search và các chính sách decoding

### 13.1. Greedy decoding

Ở mỗi bước chọn token có xác suất lớn nhất. Ưu điểm là dễ triển khai, chi phí thấp. Nhược điểm là quyết định sớm không được xem xét lại và có thể tạo chuỗi lặp hoặc kết thúc không hợp lý.

### 13.2. Beam search

Beam search giữ \(K\) giả thuyết có tổng log-probability tốt nhất:

\[
\operatorname{score}(Y)=
\sum_{t=1}^{T}\log P(y_t\mid y_{<t},X).
\]

Ở mỗi bước, mở rộng các giả thuyết rồi giữ lại K ứng viên tốt nhất. Beam width lớn tăng khả năng tìm chuỗi có score cao hơn nhưng tăng bộ nhớ và latency.

Vì tổng log-probability thường phạt chuỗi dài, một số tác vụ dùng length normalization hoặc length penalty. Cần ghi rõ quy tắc trong evaluation.

### 13.3. Sampling

Sampling lấy token theo phân phối softmax, có thể dùng temperature, top-k hoặc nucleus/top-p sampling. Cách này tạo đầu ra đa dạng hơn nhưng có tính ngẫu nhiên; cần cố định seed hoặc báo nhiều lần chạy khi đánh giá.

### 13.4. Dừng chuỗi

Một decoder đúng phải xử lý:

- EOS ở bất kỳ bước nào.
- Mẫu kết thúc sớm trong batch, các mẫu còn lại tiếp tục.
- max output length để tránh vòng lặp vô hạn.
- PAD không được xem như EOS nếu tokenizer định nghĩa hai token khác nhau.
- Có thể bỏ BOS khỏi chuỗi đầu ra khi decode text.

## 14. Đánh giá mô hình seq2seq

Không nên chỉ báo train loss. Cần đánh giá trong chế độ sinh tự do giống triển khai.

| Tác vụ | Metric thường dùng | Lưu ý |
|---|---|---|
| Dịch máy | BLEU, chrF, COMET hoặc đánh giá người | Cần ghi tokenizer, detokenization, test set và decoding policy. |
| Tóm tắt | ROUGE, BERTScore, đánh giá người | Metric n-gram không luôn phản ánh độ đúng sự kiện hoặc tính trung thực. |
| Nhận dạng tiếng nói | WER, CER | Chuẩn hóa văn bản, ngôn ngữ, dấu câu và quy tắc tokenization ảnh hưởng kết quả. |
| Chuỗi thời gian | MAE, RMSE, sMAPE hoặc metric theo tác vụ | Ghi forecast horizon, đơn vị và baseline. |
| Sinh hội thoại | Human evaluation, task success, safety/quality measures | Cần protocol đánh giá nội dung, tính nhất quán và lỗi nghiêm trọng. |

### 14.1. Token loss và sequence metric đo hai điều khác nhau

Token-level cross entropy đo xác suất mô hình gán cho token đúng khi được điều kiện hóa trên prefix đúng (trong full teacher forcing). Sequence metric đánh giá chuỗi mô hình thực sự sinh ra bằng greedy/beam/sampling. Hai đại lượng có liên quan nhưng không thay thế nhau.

Một mô hình có validation loss thấp hơn chưa chắc BLEU/ROUGE/WER tốt hơn nếu khác decoding, độ dài đầu ra hoặc lỗi tích lũy.

### 14.2. Phân tích lỗi

Nên phân tích:

- Chuỗi quá ngắn hoặc quá dài.
- Lặp token/cụm từ.
- Bỏ sót thông tin nguồn.
- Thêm thông tin không có trong nguồn.
- Lỗi thứ tự, ngữ pháp, tên riêng hoặc số liệu.
- Hiệu năng theo độ dài nguồn/đích, domain và nhóm ngôn ngữ.
- Tỷ lệ sinh EOS quá sớm hoặc không sinh EOS.

Với dữ liệu có nhiều mẫu từ cùng người dùng, tài liệu, người nói hoặc chuỗi thời gian, cần chia train/validation/test theo đơn vị độc lập để tránh leakage.

## 15. Những lỗi thường gặp khi triển khai seq2seq

| Lỗi | Hậu quả | Cách kiểm tra |
|---|---|---|
| Không dịch target sang phải | Decoder có thể nhìn thấy token cần dự đoán. | Kiểm tra BOS, decoder input và labels trên một mẫu. |
| Tính loss trên PAD | Mô hình học dự đoán padding thay vì token thật. | Dùng ignore_index hoặc mask loss. |
| Bỏ EOS khỏi nhãn | Mô hình không học thời điểm kết thúc. | Xác minh EOS nằm ở vị trí cuối hợp lệ của target. |
| Dùng PAD như EOS | Mẫu dừng sai hoặc batch kết thúc không đúng. | Kiểm tra ID token riêng biệt. |
| Không mask source padding trong attention | Context có thể tập trung vào vị trí giả. | Kiểm tra source mask trước softmax. |
| Dùng hidden dimension không tương thích | Lỗi shape khi truyền encoder state sang decoder. | Dùng projection/bridge hoặc cấu hình hidden đúng. |
| Dùng bidirectional encoder nhưng nối hidden sai | Decoder khởi tạo bằng trạng thái thiếu/hỏng chiều. | Kiểm tra shape [layers × directions, B, H]. |
| Dùng teacher forcing khi đánh giá đầu ra | Metric quá lạc quan so với inference. | Đánh giá free-running. |
| Không giới hạn max length | Decoder có thể lặp hoặc không dừng. | Đặt max length và theo dõi EOS rate. |
| Chọn beam width khác nhau giữa các lần so sánh | Kết quả và latency không công bằng. | Ghi beam width, length penalty và decoding settings. |

## 16. Bài tập tự kiểm tra

### Bài 1 — Shift target

Target đầy đủ là [Tôi, đang, học, EOS], BOS có ID riêng.

1. Viết decoder input và target labels.
2. Ở bước thứ ba, decoder nhận token nào và phải dự đoán token nào?
3. Vì sao không đưa target đầy đủ vào decoder mà không dịch phải?

### Bài 2 — Tính xác suất chuỗi

Một chuỗi đích có ba token cần dự đoán với xác suất có điều kiện lần lượt là 0,8; 0,5; 0,25 (đã gồm EOS ở bước cuối).

1. Tính xác suất của toàn chuỗi theo phân rã tự hồi quy.
2. Tính negative log-likelihood của chuỗi.
3. Nếu xác suất mỗi bước là độc lập có điều kiện theo prefix, tại sao vẫn cần nhân các xác suất?

### Bài 3 — Teacher forcing ratio

Một batch có 16 mẫu và decoder chạy 10 bước. Ở mỗi timestep, nhóm lấy một quyết định teacher forcing chung cho cả batch với ratio 0,75.

1. Xác suất một timestep dùng token đúng là bao nhiêu?
2. Số timestep kỳ vọng dùng token đúng trong 10 bước là bao nhiêu?
3. Cách lấy mẫu này có giống quyết định riêng cho từng mẫu không?

### Bài 4 — Exposure bias

Mô hình train với full teacher forcing nhưng khi inference, token đầu tiên dự đoán sai.

1. Giải thích vì sao các bước sau có thể sai dây chuyền.
2. Nêu hai cách giảm tác động và một giới hạn của mỗi cách.
3. Vì sao validation loss teacher-forced chưa đủ để chọn mô hình sinh chuỗi?

### Bài 5 — Mask padding

Một batch có target:

~~~text
[12, 13, 14, EOS]
[21, 22, EOS, PAD]
~~~

1. Có bao nhiêu token hợp lệ được tính loss nếu EOS được tính?
2. Vị trí nào phải được bỏ qua?
3. Nếu dùng CrossEntropyLoss, cần cấu hình gì?

### Bài 6 — Shape encoder–decoder

Encoder GRU một lớp, hidden size 256, batch size 8, decoder GRU một lớp cùng hidden size.

1. Shape hidden state của encoder là gì?
2. Shape embedding đầu vào decoder ở một bước với embedding size 128?
3. Nếu output projection có target vocab size 5.000, logits tại một bước có shape nào?

### Bài 7 — Chọn decoding

Một tác vụ dịch máy cần đầu ra ổn định và latency vừa phải. So sánh greedy decoding với beam search width 4. Nêu metric và thông tin cần ghi để so sánh công bằng.

### Bài 8 — Thiết kế thí nghiệm teacher forcing

Thiết kế thí nghiệm so sánh ratio 1.0 cố định với lịch giảm ratio từ 1.0 xuống 0.5:

1. Những yếu tố nào cần giữ cố định?
2. Theo dõi token loss và sequence metric nào?
3. Cần ghi thông tin gì về lịch ratio và decoding?
4. Khi nào có thể kết luận scheduled sampling hữu ích?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** Decoder input [BOS, Tôi, đang, học]; labels [Tôi, đang, học, EOS]. Ở bước 3, input là đang, nhãn cần dự đoán là học. Nếu không shift, mô hình có thể nhận chính token đang cần dự đoán và bị rò rỉ nhãn.

**Bài 2.** Xác suất chuỗi \(=0,8\times0,5\times0,25=0,1\). NLL \(=-\ln(0,1)\approx2,3026\). Xác suất chuỗi được phân rã thành tích các xác suất có điều kiện theo quy tắc chuỗi xác suất.

**Bài 3.** Xác suất mỗi timestep dùng token đúng là 0,75. Số timestep kỳ vọng \(=10\times0,75=7,5\). Quyết định chung cho batch khiến cả 16 mẫu cùng dùng teacher hoặc prediction tại timestep đó; không giống lấy mẫu độc lập theo từng mẫu.

**Bài 4.** Token sai trở thành prefix cho bước sau, đưa decoder vào ngữ cảnh ít gặp khi train và làm xác suất token tiếp theo lệch. Có thể thử scheduled sampling (lịch và prefix nhiễu có thể làm tối ưu khó hơn) hoặc sequence-level training (phức tạp, metric có thể không khả vi và cần estimator phù hợp). Cần free-running evaluation vì teacher-forced loss chỉ đo điều kiện trên prefix đúng.

**Bài 5.** Có 4 + 3 = 7 token hợp lệ, gồm hai EOS; vị trí PAD ở mẫu thứ hai bị bỏ qua. Dùng ignore_index=PAD_ID hoặc mask loss tương đương.

**Bài 6.** Hidden state encoder [1, 8, 256]. Decoder embedding ở một bước [8, 1, 128]. Decoder output [8, 1, 256]; logits [8, 1, 5000].

**Bài 7.** Greedy giữ một lựa chọn mỗi bước, nhanh và đơn giản; beam width 4 giữ nhiều giả thuyết, có thể tăng chất lượng nhưng tốn latency/memory. So cùng checkpoint, test set, preprocessing, max length, length penalty và tokenizer; báo BLEU/chrF, latency và độ dài đầu ra.

**Bài 8.** Giữ dữ liệu/split, kiến trúc, seed, optimizer, learning rate, batch, training budget và decoding. Theo dõi validation token NLL/perplexity cùng BLEU/chrF/ROUGE/WER phù hợp và độ dài/lỗi lặp. Ghi ratio theo epoch/step và cách sampling; decoding policy phải giống nhau. Scheduled sampling hữu ích khi cải thiện sequence metric free-running ổn định qua seed mà không làm suy giảm các tiêu chí khác quá mức.

</details>

## 17. Checklist khi xây dựng encoder–decoder

- [ ] Đã định nghĩa source/target, tokenization và quy ước BOS/EOS/PAD.
- [ ] Target được dịch phải; decoder không nhìn thấy token đang cần dự đoán hoặc token tương lai.
- [ ] Encoder state được truyền/chiếu sang decoder đúng shape.
- [ ] Source padding được xử lý bằng lengths/packing hoặc mask phù hợp.
- [ ] Target PAD bị loại khỏi loss; EOS vẫn được tính là nhãn.
- [ ] Teacher forcing ratio và quy tắc sampling được ghi rõ.
- [ ] Validation có đánh giá free-running bằng decoding giống triển khai.
- [ ] Max output length, EOS handling và PAD trong batch được xử lý đúng.
- [ ] Metric phù hợp tác vụ và tokenizer/evaluator được version hóa.
- [ ] So sánh mô hình giữ cùng split, decoding settings và điều kiện đánh giá.
- [ ] Đã phân tích lỗi chuỗi, độ dài, lặp, bỏ sót và hành vi ngoài miền.

**Kết luận:** Seq2seq dùng encoder để biểu diễn chuỗi nguồn và decoder để sinh chuỗi đích tự hồi quy. Teacher forcing cung cấp prefix đúng trong huấn luyện, giúp tối ưu likelihood ổn định; nhưng inference phải dùng token do mô hình tự sinh, nên có thể xuất hiện exposure bias và lỗi dây chuyền. Một hệ thống seq2seq đáng tin cần xử lý đúng shift target, EOS/PAD/mask, đánh giá free-running, chọn decoding phù hợp và báo metric theo tác vụ cho văn bản, âm thanh hoặc chuỗi thời gian.
