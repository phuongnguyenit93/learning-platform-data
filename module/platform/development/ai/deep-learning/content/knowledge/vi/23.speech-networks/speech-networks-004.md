# Encoder-decoder với attention cho nhận dạng giọng nói

Nhận dạng giọng nói tự động (Automatic Speech Recognition — ASR) chuyển tín hiệu âm thanh thành chuỗi ký tự hoặc token. Tín hiệu đầu vào thường có hàng trăm đến hàng nghìn frame, trong khi transcript có ít token hơn và không có căn chỉnh một-một cố định giữa frame âm thanh với token văn bản. Một kiến trúc **encoder-decoder với attention** giải quyết bài toán này bằng cách mã hóa chuỗi đặc trưng âm thanh thành một chuỗi biểu diễn, rồi dùng decoder sinh transcript từng bước và attention chọn thông tin âm thanh cần thiết ở mỗi bước.

Khác với mô hình gán một nhãn cho mỗi frame, decoder attention tạo đầu ra tự hồi quy:

\[
p(Y\mid X)=\prod_{u=1}^{U}p(y_u\mid y_{<u},X).
\]

Trong đó \(X\) là chuỗi acoustic features, \(Y\) là transcript, \(T\) là số frame và \(U\) là số token đầu ra. Attention tạo context vector từ encoder states cho mỗi bước decoder, giúp mô hình căn chỉnh mềm giữa âm thanh và văn bản mà không cần annotation frame-token tường minh.

Bài học thuộc chương **Mạng cho giọng nói** trong module **AI_DEEP_LEARNING**: thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

> **Điểm cần nhớ:** Attention là cơ chế truy cập thông tin từ encoder theo từng bước sinh, không phải thuật toán tự động tạo forced alignment chính xác. Một mô hình global attention có thể nhìn lại cùng một vùng âm thanh hoặc bỏ qua một vùng; với streaming ASR, cần kiến trúc và cơ chế attention có ràng buộc thời gian phù hợp.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả bài toán ASR như ánh xạ chuỗi âm thanh dài sang chuỗi token ngắn hơn.
2. Xây dựng pipeline waveform → spectrogram/log-Mel → encoder states.
3. Giải thích vai trò của encoder, decoder và attention trong mô hình seq2seq.
4. Phân biệt additive, dot-product, location-aware và monotonic attention.
5. Tổ chức decoder tự hồi quy với BOS, EOS, teacher forcing và shifted targets.
6. Xử lý acoustic lengths, padding mask, decoder causal structure và loss mask.
7. Viết mô hình minh họa BiLSTM encoder + additive attention + LSTM decoder bằng PyTorch.
8. Phân biệt attention-based ASR với CTC và hybrid CTC-attention.
9. Dùng greedy decoding và beam search, hiểu length normalization và coverage.
10. Đánh giá bằng WER/CER, phân tích lỗi insertion/deletion/substitution và alignment.
11. Nhận diện giới hạn của global attention trong streaming/low-latency ASR.
12. Thiết kế dữ liệu, augmentation, batching và split để huấn luyện ASR có thể tái lập.

## 2. ASR là bài toán sequence-to-sequence

### 2.1. Đầu vào và đầu ra

Âm thanh sau tiền xử lý được biểu diễn thành chuỗi vector:

\[
X=(x_1,x_2,\ldots,x_T),\qquad x_t\in\mathbb R^F.
\]

Trong đó:

- \(T\): số frame acoustic;
- \(F\): số đặc trưng mỗi frame;
- \(Y=(y_1,\ldots,y_U)\): chuỗi token transcript;
- \(U\): số token đầu ra.

Thông thường \(T\) lớn hơn \(U\) đáng kể. Một âm vị có thể trải qua nhiều frame; một token có thể ứng với nhiều âm vị; ranh giới từ không nhất thiết trùng ranh giới frame.

### 2.2. Vì sao không gán một token cho mỗi frame?

Một frame ngắn thường không đủ thông tin để xác định một ký tự/từ. Phát âm liên tục khiến âm vị chồng lấn và biến đổi theo người nói, tốc độ, môi trường. Do đó ASR thường học biểu diễn theo chuỗi và mô hình hóa quan hệ giữa nhiều frame với token transcript.

Hai hướng phổ biến:

- **Frame-wise/CTC:** encoder phát phân phối nhãn ở từng frame và CTC marginalize trên các alignment có thể.
- **Attention encoder-decoder:** decoder sinh token, mỗi bước truy cập chuỗi encoder qua attention.

### 2.3. Các đơn vị đầu ra

Transcript có thể được biểu diễn bằng:

- Ký tự;
- Grapheme hoặc phoneme;
- Subword/BPE/SentencePiece;
- Wordpiece;
- Từ.

Subword thường cân bằng vocabulary size và khả năng biểu diễn từ hiếm. Với tiếng Việt, quy ước tokenization, khoảng trắng, dấu thanh, chuẩn hóa chữ hoa và dấu câu ảnh hưởng trực tiếp tới CER/WER. Phải thống nhất tokenizer và normalization giữa train, validation, test và decoder.

## 3. Acoustic frontend: waveform thành chuỗi đặc trưng

Encoder thường không nhận file WAV thô trực tiếp trong mô hình LSTM/Transformer cơ bản. Một frontend biến waveform thành đặc trưng theo frame.

### 3.1. STFT và spectrogram

Với waveform \(x[n]\), Short-Time Fourier Transform tính phổ cục bộ trên các frame có cửa sổ:

\[
X(m,k)=
\sum_n x[n]w[n-mH]e^{-j2\pi kn/N},
\]

trong đó \(w\) là window, H là hop length và N là FFT size. Magnitude/power spectrogram mô tả năng lượng theo thời gian và tần số.

### 3.2. Mel filterbank và log-Mel

Mel filterbank gom năng lượng phổ vào các dải tần theo thang Mel. Log-Mel feature thường được tính:

\[
F_{m,t}=\log(\epsilon+\operatorname{MelEnergy}_{m,t}).
\]

Đặc trưng log-Mel có shape thường là \((T,F)\), ví dụ 80 mel bins mỗi frame. Số mel bins, FFT size, window length, hop, pre-emphasis và normalization cần khớp recipe model.

### 3.3. MFCC

MFCC áp dụng log Mel energies rồi DCT để tạo hệ số cepstral. MFCC thường có ít chiều hơn log-Mel và được dùng trong nhiều hệ thống speech truyền thống. Các mô hình deep ASR hiện đại thường dùng log-Mel hoặc waveform frontend học được, nhưng MFCC vẫn có giá trị trong baseline và một số pipeline.

### 3.4. Chuẩn hóa đặc trưng

Có thể chuẩn hóa theo mean/std toàn train set hoặc per-utterance. Hai cách có ảnh hưởng khác nhau:

- Global CMVN giữ mức phân phối nhất quán giữa utterances;
- Per-utterance normalization giảm khác biệt mức ghi âm nhưng có thể loại bỏ một số thông tin về speaker/channel.

Chỉ fit thống kê global trên train; áp dụng cho validation/test. Nếu dùng per-utterance normalization, định nghĩa rõ cách xử lý utterance ngắn hoặc gần im lặng.

### 3.5. Subsampling

Acoustic sequence có thể rất dài. Encoder thường dùng convolutional subsampling để giảm số frame trước các layer LSTM/Transformer. Ví dụ stride 2 ở hai tầng có thể giảm độ dài gần 4 lần, tùy padding/kernel.

Nếu đầu vào dài T nhưng encoder output dài \(T'\), phải tính đúng:

- Output lengths sau mỗi tầng;
- Attention mask dùng \(T'\);
- CTC input lengths nếu có CTC auxiliary loss;
- Mapping timestamp nếu cần align về waveform.

Không truyền raw lengths T cho attention khi encoder output đã subsample thành \(T'\).

## 4. Encoder: mã hóa acoustic sequence

Encoder biến acoustic features thành chuỗi biểu diễn ngữ cảnh:

\[
H=(h_1,\ldots,h_{T'}),\qquad h_t\in\mathbb R^{D}.
\]

Mỗi \(h_t\) mang thông tin âm học cục bộ và ngữ cảnh theo kiến trúc.

### 4.1. BiLSTM encoder

Bidirectional LSTM đọc chuỗi theo chiều tiến và chiều lùi:

\[
h_t=[\overrightarrow h_t;\overleftarrow h_t].
\]

BiLSTM hữu ích cho offline ASR vì biểu diễn frame có thể dùng cả thông tin âm thanh trước và sau. Đổi lại, nó cần toàn bộ utterance hoặc chunk tương lai nên không tự nhiên cho streaming nhân quả.

### 4.2. CNN/Conformer/Transformer encoder

- **CNN/subsampling:** giảm thời gian và trích xuất pattern cục bộ;
- **Transformer encoder:** self-attention kết hợp thông tin xa, thường dùng positional encoding và padding mask;
- **Conformer:** kết hợp self-attention với convolution để nắm cả quan hệ dài hạn và đặc trưng cục bộ;
- **RNN-T encoder:** tạo biểu diễn phù hợp cho transducer, thường thiết kế theo streaming.

Kiến trúc encoder có thể thay đổi trong khi decoder attention giữ cấu trúc seq2seq. Khi thay encoder, phải kiểm tra chiều hidden, output length, latency và mask.

### 4.3. Context và độ dài

Encoder output có thể được padding thành \((B,T'_{\max},D)\). Mỗi utterance có length thật \(L_b\). Attention chỉ được phép xem \(h_t\) khi \(t<L_b\). Nếu không mask, decoder có thể gán attention vào padding và tạo context sai.

## 5. Decoder: sinh transcript từng token

Decoder dự đoán token tiếp theo dựa trên prefix đã sinh và thông tin acoustic được attention truy cập:

\[
p(y_u\mid y_{<u},X).
\]

### 5.1. BOS và EOS

- **BOS (beginning of sequence):** đánh dấu bắt đầu decoder;
- **EOS (end of sequence):** báo transcript hoàn tất;
- **PAD:** padding để tạo batch đồng nhất, không phải token nội dung.

Nếu target transcript là \(y_1,\ldots,y_U\), full target sequence thường là:

\[
[\mathrm{BOS},y_1,\ldots,y_U,\mathrm{EOS}].
\]

Decoder input khi teacher forcing:

\[
[\mathrm{BOS},y_1,\ldots,y_U],
\]

target dùng để tính loss:

\[
[y_1,\ldots,y_U,\mathrm{EOS}].
\]

Đây là dịch trái một bước. Nếu shift sai, decoder học dự đoán nhầm vị trí.

### 5.2. LSTM decoder

Một decoder LSTM cập nhật hidden/cell state theo từng bước. Input có thể là nối embedding token trước với attention context:

\[
r_u=[E(y_{u-1});c_u],
\]

\[
(s_u,m_u)=\operatorname{LSTM}(r_u,(s_{u-1},m_{u-1})).
\]

Logits đầu ra có thể được tính từ hidden state và context:

\[
z_u=W_o[s_u;c_u]+b_o.
\]

Softmax biến logits thành phân phối trên vocabulary. Decoder có thể có dropout và embedding/output weight tying theo thiết kế.

### 5.3. Vì sao decoder tự hồi quy?

Mỗi token phụ thuộc token trước. Trong training, teacher forcing cung cấp prefix đúng; trong inference, decoder phải dùng token vừa dự đoán. Vì vậy lỗi sớm có thể ảnh hưởng các bước sau (exposure bias).

## 6. Attention: decoder nhìn vào encoder ở đâu?

Ở bước decoder u, attention tính mức liên quan giữa decoder state \(s_{u-1}\) và mỗi encoder state \(h_t\).

\[
e_{u,t}=\operatorname{score}(s_{u-1},h_t).
\]

Chuẩn hóa:

\[
\alpha_{u,t}
=\frac{\exp(e_{u,t})}{\sum_{j=1}^{T'}\exp(e_{u,j})}.
\]

Context vector:

\[
c_u=\sum_{t=1}^{T'}\alpha_{u,t}h_t.
\]

Trong đó \(\alpha_{u,t}\ge0\) và tổng theo t bằng 1 trên các frame hợp lệ. Attention weights thay đổi theo bước decoder, nên mỗi token có thể tập trung vào vùng âm thanh khác nhau.

### 6.1. Additive/Bahdanau attention

Một dạng additive attention:

\[
e_{u,t}
=v^\top\tanh(W_hh_t+W_ss_{u-1}+b).
\]

Ưu điểm là score có thể học tương tác phi tuyến giữa encoder và decoder states. Dạng này thường được dùng trong các mô hình seq2seq ASR kiểu Listen, Attend and Spell (LAS).

### 6.2. Dot-product attention

Nếu query/key cùng chiều:

\[
e_{u,t}=q_u^\top k_t.
\]

Scaled dot-product dùng:

\[
e_{u,t}=\frac{q_u^\top k_t}{\sqrt{d_k}}.
\]

Dạng này hiệu quả khi dùng ma trận và multi-head attention, nhưng cần projection để chiều query/key tương thích.

### 6.3. Location-aware attention

Speech alignment thường có tính gần đơn điệu: khi transcript tiến về sau, attention thường dịch dần về frame sau. Location-aware attention bổ sung thông tin attention ở bước trước hoặc convolution trên alignment trước:

\[
e_{u,t}
=v^\top\tanh(W_hh_t+W_ss_{u-1}+W_f f_{u,t}+b).
\]

Trong đó \(f_{u,t}\) là feature vị trí được tạo từ alignment trước. Cơ chế này giúp decoder cân nhắc cả nội dung và vị trí đã chú ý, giảm một số lỗi lặp/bỏ sót.

### 6.4. Attention mask cho acoustic padding

Với batch, encoder states có độ dài chung \(T'_{\max}\) nhưng utterance b có length \(L_b\). Score của các vị trí \(t\ge L_b\) phải bị loại trước softmax:

\[
e_{u,t}=-\infty\quad\text{khi }t\ge L_b.
\]

Trong code, dùng boolean mask hoặc masked_fill. Không đặt mask sau softmax vì khi đó xác suất có thể không còn tổng bằng 1.

### 6.5. Attention weights không phải forced alignment

Attention weights là phân phối mà decoder dùng để tạo context. Chúng có thể trực quan hóa vùng được tham chiếu nhưng không bảo đảm một token ứng với một khoảng frame chính xác. Attention có thể:

- Phân tán trên nhiều frame;
- Nhảy lùi hoặc lặp lại vùng;
- Bỏ qua frame;
- Chú ý vào vị trí không đơn điệu;
- Thay đổi theo beam hypothesis.

Nếu cần forced alignment phục vụ timestamp/đánh giá phoneme, dùng aligner hoặc phương pháp alignment chuyên biệt và kiểm tra riêng.

## 7. Các kiểu attention cho speech

| Kiểu | Score/đặc điểm | Ưu điểm | Hạn chế |
|---|---|---|---|
| Additive | MLP trên decoder state và encoder state | Linh hoạt, dễ dùng khi chiều khác nhau | Tốn phép tính theo từng cặp |
| Dot-product | Tích vô hướng query-key | Dễ vector hóa, hiệu quả | Cần projection/scale phù hợp |
| Location-aware | Thêm alignment trước/vị trí | Hữu ích với cấu trúc gần đơn điệu của speech | Cần lưu và xử lý lịch sử alignment |
| Monotonic attention | Ràng buộc tiến về phía trước | Có thể hỗ trợ streaming | Khó tối ưu/thiết kế hơn |
| MoChA | Monotonic chunkwise attention | Chú ý chunk cục bộ trong streaming | Thêm giả định và hyperparameters |
| Global multi-head | Nhiều head truy cập toàn encoder | Biểu diễn phong phú | Latency/memory và không tự bảo đảm đơn điệu |

Không có attention mechanism nào tự động giải quyết mọi bài toán alignment. Chọn theo offline/streaming, độ trễ, độ dài utterance và khả năng huấn luyện.

## 8. Kiến trúc tổng thể encoder-decoder ASR

~~~mermaid
flowchart LR
    A["Waveform"] --> B["STFT / log-Mel frontend"]
    B --> C["Encoder (BiLSTM / Transformer / Conformer)"]
    C --> D["Encoder states H"]
    D --> E["Attention + acoustic context"]
    BOS["BOS / previous token"] --> F["Autoregressive decoder"]
    E --> F
    F --> G["Vocabulary logits"]
    G --> H["Greedy / beam search"]
    H --> I["Transcript + EOS"]
~~~

Trong training, decoder nhận shifted target bằng teacher forcing. Trong inference, decoder nhận token do chính nó dự đoán. Attention mask loại encoder padding; target padding bị loại khỏi loss.

### 8.1. Shape điển hình

Với batch-first:

| Tensor | Shape | Ý nghĩa |
|---|---|---|
| Acoustic features | \((B,T,F)\) | Input log-Mel |
| Encoder states | \((B,T',D)\) | Biểu diễn âm thanh |
| Encoder lengths | \((B,)\) | Độ dài hợp lệ sau subsampling |
| Decoder input IDs | \((B,U)\) | BOS + prefix đúng khi training |
| Decoder logits | \((B,U,V)\) | Phân phối chưa softmax |
| Target IDs | \((B,U)\) | Token kế tiếp, gồm EOS |
| Attention weights | \((B,U,T')\) | Alignment mềm theo decoder step |

Nếu encoder dùng subsampling, \(T'\ne T\). Nếu target có PAD, chỉ vị trí hợp lệ mới góp loss.

## 9. Teacher forcing và loss

### 9.1. Teacher forcing

Training dùng token đúng trước đó làm decoder input:

\[
\operatorname{input}_u=y_{u-1},\qquad
\operatorname{target}_u=y_u.
\]

Với Transformer decoder, shifted target có thể đưa song song qua causal mask. Với LSTM decoder, thường lặp theo bước u.

### 9.2. Token cross-entropy

Loss sequence:

\[
\mathcal L_{\mathrm{att}}
=-\sum_{u=1}^{U}
\log p_\theta(y_u\mid y_{<u},X).
\]

Thực tế thường trung bình trên số token hợp lệ trong batch. PAD không được tính. EOS nên được tính nếu mô hình cần học dừng chuỗi.

### 9.3. Label smoothing

Label smoothing phân phối một phần xác suất target sang các token khác, giúp giảm overconfidence trong một số thiết lập. Mức smoothing phải tune; token PAD và token đặc biệt cần xử lý đúng. Không làm mờ target EOS nếu điều đó phá mục tiêu học dừng chuỗi.

### 9.4. Scheduled sampling

Scheduled sampling thay một phần token đúng trong decoder input bằng token do model dự đoán trong training. Nó nhằm giảm khác biệt teacher forcing/inference, nhưng có thể tạo phân phối input không nhất quán với objective maximum likelihood và không phải lúc nào cũng cải thiện. Hãy coi là một biến thể cần ablation, không phải bước bắt buộc.

## 10. PyTorch: BiLSTM encoder và additive attention

Ví dụ sau tạo encoder states từ log-Mel features. Không dùng convolutional subsampling để code tập trung vào attention; lengths đầu vào cũng là lengths encoder output. Trong model thực tế có subsampling, phải cập nhật lengths theo từng tầng.

~~~python
import torch
import torch.nn as nn
from torch.nn.utils.rnn import (
    pack_padded_sequence,
    pad_packed_sequence,
)

class SpeechEncoder(nn.Module):
    def __init__(self, input_dim, hidden_dim):
        super().__init__()
        self.lstm = nn.LSTM(
            input_size=input_dim,
            hidden_size=hidden_dim,
            batch_first=True,
            bidirectional=True,
        )

    def forward(self, features, lengths):
        # features: (B, T, F), lengths: số frame hợp lệ
        packed = pack_padded_sequence(
            features,
            lengths.cpu(),
            batch_first=True,
            enforce_sorted=False,
        )
        packed_states, (h_n, c_n) = self.lstm(packed)
        states, _ = pad_packed_sequence(
            packed_states,
            batch_first=True,
            total_length=features.size(1),
        )
        # Ghép hidden state cuối của hai hướng ở layer cuối.
        final_hidden = torch.cat([h_n[-2], h_n[-1]], dim=-1)
        final_cell = torch.cat([c_n[-2], c_n[-1]], dim=-1)
        return states, final_hidden, final_cell
~~~

BiLSTM có hidden size H mỗi hướng nên encoder dimension là 2H. pack_padded_sequence tránh chạy RNN qua padding ở cuối chuỗi. Lengths phải là số frame hợp lệ, không phải tổng chiều dài tensor đã pad.

~~~python
class AdditiveAttention(nn.Module):
    def __init__(self, encoder_dim, decoder_dim, attention_dim):
        super().__init__()
        self.encoder_proj = nn.Linear(
            encoder_dim, attention_dim, bias=False
        )
        self.decoder_proj = nn.Linear(
            decoder_dim, attention_dim, bias=False
        )
        self.score = nn.Linear(attention_dim, 1, bias=False)

    def forward(self, encoder_states, decoder_hidden, encoder_lengths):
        # encoder_states: (B, T, D_enc)
        # decoder_hidden: (B, D_dec)
        # encoder_lengths: (B,)
        energy = torch.tanh(
            self.encoder_proj(encoder_states)
            + self.decoder_proj(decoder_hidden).unsqueeze(1)
        )
        scores = self.score(energy).squeeze(-1)  # (B, T)

        positions = torch.arange(
            encoder_states.size(1),
            device=encoder_states.device,
        ).unsqueeze(0)

        padding_mask = positions >= encoder_lengths.to(
            encoder_states.device
        ).unsqueeze(1)

        scores = scores.masked_fill(
            padding_mask,
            torch.finfo(scores.dtype).min,
        )
        weights = torch.softmax(scores.float(), dim=-1).to(scores.dtype)

        context = torch.bmm(
            weights.unsqueeze(1),
            encoder_states,
        ).squeeze(1)

        return context, weights
~~~

Attention score của các frame padding được mask trước softmax. Ví dụ giả định mỗi utterance có ít nhất một frame hợp lệ. Nếu encoder output có chiều dài sau subsampling, truyền lengths đã biến đổi tương ứng.

## 11. PyTorch: LSTM decoder với attention

Decoder dưới đây dùng embedding của token trước và attention context để cập nhật LSTMCell. Hidden/cell ban đầu được khởi tạo từ encoder final states.

~~~python
class AttentionDecoder(nn.Module):
    def __init__(
        self,
        vocab_size,
        embedding_dim,
        encoder_dim,
        decoder_dim,
        attention_dim,
        pad_id=0,
    ):
        super().__init__()
        self.embedding = nn.Embedding(
            vocab_size,
            embedding_dim,
            padding_idx=pad_id,
        )
        self.attention = AdditiveAttention(
            encoder_dim,
            decoder_dim,
            attention_dim,
        )
        self.init_hidden = nn.Linear(encoder_dim, decoder_dim)
        self.init_cell = nn.Linear(encoder_dim, decoder_dim)
        self.cell = nn.LSTMCell(
            embedding_dim + encoder_dim,
            decoder_dim,
        )
        self.output = nn.Linear(
            decoder_dim + encoder_dim,
            vocab_size,
        )

    def initial_state(self, encoder_final_hidden, encoder_final_cell):
        hidden = torch.tanh(self.init_hidden(encoder_final_hidden))
        cell = torch.tanh(self.init_cell(encoder_final_cell))
        return hidden, cell

    def forward(
        self,
        encoder_states,
        encoder_lengths,
        decoder_input_ids,
        encoder_final_hidden,
        encoder_final_cell,
    ):
        hidden, cell = self.initial_state(
            encoder_final_hidden,
            encoder_final_cell,
        )

        logits_steps = []
        attention_steps = []

        for step in range(decoder_input_ids.size(1)):
            context, attention_weights = self.attention(
                encoder_states,
                hidden,
                encoder_lengths,
            )
            token_embedding = self.embedding(
                decoder_input_ids[:, step]
            )
            decoder_input = torch.cat(
                [token_embedding, context],
                dim=-1,
            )
            hidden, cell = self.cell(
                decoder_input,
                (hidden, cell),
            )

            step_logits = self.output(
                torch.cat([hidden, context], dim=-1)
            )
            logits_steps.append(step_logits)
            attention_steps.append(attention_weights)

        logits = torch.stack(logits_steps, dim=1)
        attention = torch.stack(attention_steps, dim=1)
        return logits, attention
~~~

Đây là decoder autoregressive với teacher forcing vì mỗi bước lấy token từ decoder input đã chuẩn bị trước. Trong inference, thay token đúng bằng token vừa dự đoán và dừng khi tất cả chuỗi đã sinh EOS hoặc đạt max length.

## 12. PyTorch: ghép model và tính loss đúng

Ví dụ giả định token sequence có dạng BOS + transcript tokens + EOS + PAD, còn audio_lengths là số frame thật trong từng utterance.

~~~python
class AttentionASR(nn.Module):
    def __init__(
        self,
        input_dim,
        encoder_hidden,
        vocab_size,
        embedding_dim,
        decoder_dim,
        attention_dim,
        pad_id=0,
    ):
        super().__init__()
        encoder_dim = encoder_hidden * 2
        self.encoder = SpeechEncoder(input_dim, encoder_hidden)
        self.decoder = AttentionDecoder(
            vocab_size=vocab_size,
            embedding_dim=embedding_dim,
            encoder_dim=encoder_dim,
            decoder_dim=decoder_dim,
            attention_dim=attention_dim,
            pad_id=pad_id,
        )

    def forward(self, features, audio_lengths, decoder_input_ids):
        states, final_h, final_c = self.encoder(
            features,
            audio_lengths,
        )
        return self.decoder(
            states,
            audio_lengths,
            decoder_input_ids,
            final_h,
            final_c,
        )


pad_id = 0
model = AttentionASR(
    input_dim=80,
    encoder_hidden=128,
    vocab_size=1000,
    embedding_dim=128,
    decoder_dim=256,
    attention_dim=128,
    pad_id=pad_id,
)

# token_ids: BOS + transcript tokens + EOS
decoder_inputs = token_ids[:, :-1]
targets = token_ids[:, 1:]

logits, attention = model(
    features,
    audio_lengths,
    decoder_inputs,
)

loss = nn.CrossEntropyLoss(ignore_index=pad_id)(
    logits.reshape(-1, logits.size(-1)),
    targets.reshape(-1),
)
~~~

Loss tính cả token nội dung và EOS, bỏ PAD. Code giả định token_ids, features và audio_lengths đã được collate đúng. Cần bảo đảm target không chứa BOS ở vị trí đầu và decoder input không chứa token sau EOS như nội dung thật.

### 12.1. Kiểm tra shape

~~~python
print("features:", features.shape)              # (B, T, 80)
print("audio lengths:", audio_lengths.shape)     # (B,)
print("decoder inputs:", decoder_inputs.shape)  # (B, U)
print("logits:", logits.shape)                  # (B, U, vocab_size)
print("attention:", attention.shape)            # (B, U, T)
~~~

Trong ví dụ BiLSTM chưa subsample nên attention time dimension bằng T. Nếu thêm convolutional subsampling, attention shape là \((B,U,T')\) và phải truyền encoder_lengths đã tính sau subsampling.

## 13. Greedy decoding

Trong inference, bắt đầu từ BOS, dự đoán token kế tiếp, rồi đưa token đó trở lại decoder:

1. Khởi tạo hidden/cell từ encoder;
2. Đưa BOS vào decoder;
3. Tính attention context và logits;
4. Chọn token có score cao nhất;
5. Lặp cho đến EOS hoặc max output length.

~~~python
@torch.no_grad()
def greedy_decode(
    model,
    features,
    audio_lengths,
    bos_id,
    eos_id,
    pad_id,
    max_steps=300,
):
    model.eval()

    states, final_h, final_c = model.encoder(
        features,
        audio_lengths,
    )
    hidden, cell = model.decoder.initial_state(final_h, final_c)

    batch_size = features.size(0)
    previous = torch.full(
        (batch_size,),
        bos_id,
        dtype=torch.long,
        device=features.device,
    )
    finished = torch.zeros(
        batch_size,
        dtype=torch.bool,
        device=features.device,
    )

    output_tokens = []

    for _ in range(max_steps):
        context, weights = model.decoder.attention(
            states,
            hidden,
            audio_lengths,
        )
        embedding = model.decoder.embedding(previous)
        decoder_input = torch.cat([embedding, context], dim=-1)
        hidden, cell = model.decoder.cell(
            decoder_input,
            (hidden, cell),
        )
        logits = model.decoder.output(
            torch.cat([hidden, context], dim=-1)
        )

        next_token = logits.argmax(dim=-1)
        next_token = torch.where(
            finished,
            torch.full_like(next_token, pad_id),
            next_token,
        )
        output_tokens.append(next_token)

        finished = finished | (next_token == eos_id)
        previous = torch.where(
            finished,
            torch.full_like(next_token, pad_id),
            next_token,
        )

        if finished.all():
            break

    return torch.stack(output_tokens, dim=1)
~~~

Greedy decoding nhanh nhưng chọn token tối ưu cục bộ ở từng bước, không đảm bảo transcript có tổng xác suất cao nhất. Các mẫu đã kết thúc được đưa PAD ở bước sau; PAD không được diễn giải thành token transcript.

## 14. Beam search và rescoring

Beam search giữ K prefix có score cao nhất thay vì chỉ một prefix. Ở mỗi bước:

1. Mở rộng từng prefix bằng các token có xác suất cao;
2. Cộng log-probability;
3. Giữ lại K hypothesis tốt nhất;
4. Kết thúc hypothesis khi gặp EOS;
5. Chọn transcript cuối theo score đã chuẩn hóa.

Score cơ bản:

\[
S(Y)=\sum_{u=1}^{U+1}\log p(y_u\mid y_{<u},X),
\]

trong đó có thể tính EOS. Tổng log probability thường thiên về chuỗi ngắn hơn hoặc dài hơn tùy cách so sánh; nhiều hệ thống dùng length normalization:

\[
S_{\mathrm{norm}}(Y)=
\frac{S(Y)}{((5+|Y|)/6)^\alpha}.
\]

Một số hệ thống thêm coverage penalty để phạt hypothesis bỏ qua vùng encoder hoặc lặp attention. Các hệ số beam width, length penalty, coverage penalty và EOS handling phải tune trên validation.

### 14.1. Language model rescoring

Có thể kết hợp score acoustic seq2seq với external language model:

\[
S_{\mathrm{total}}=
S_{\mathrm{ASR}}+\lambda S_{\mathrm{LM}}+\beta |Y|.
\]

LM giúp tăng tính hợp ngôn ngữ nhưng có thể ưu tiên câu phổ biến và làm sai tên riêng, thuật ngữ hoặc từ hiếm. Tune \(\lambda,\beta\) trên validation và báo rõ có dùng external LM hay không.

### 14.2. Không so greedy và beam thiếu công bằng

Khi so sánh decoding, giữ checkpoint và tokenizer giống nhau; báo beam width, normalization, LM, latency và WER/CER. Beam rộng hơn tăng compute, chưa chắc cải thiện nếu score calibration kém.

## 15. Attention alignment: trực quan hóa và chẩn đoán

Attention matrix có shape \((U,T')\): hàng là decoder step/token, cột là encoder frame. Khi vẽ heatmap:

- Trục ngang: thời gian/frame;
- Trục dọc: token đầu ra;
- Màu: attention weight;
- Có thể quy đổi frame index về giây theo hop length và subsampling factor.

Một alignment thường có xu hướng tiến về phía trước theo token, nhưng không bắt buộc là đường chéo hoàn hảo. Một token có thể tập trung vào nhiều frame; frame có thể được nhiều token cùng chú ý.

### 15.1. Dấu hiệu alignment bất thường

- **Repeated attention:** nhiều token liên tiếp nhìn cùng vùng, có thể sinh lặp;
- **Skipped region:** attention nhảy qua đoạn có speech, có thể bỏ từ;
- **Backward jump:** attention quay về frame trước;
- **Diffuse attention:** phân tán trên nhiều frame, context kém tập trung;
- **End-of-utterance failure:** decoder không sinh EOS hoặc dừng quá sớm.

Đây là dấu hiệu để điều tra, không phải chẩn đoán nguyên nhân chắc chắn. Kiểm tra thêm transcript, audio feature, lengths, mask, teacher forcing, vocabulary và beam search.

### 15.2. Attention plot không phải timestamp chuẩn

Không dùng trực tiếp vị trí argmax của attention làm word boundary chuẩn nếu chưa xác thực. Nếu ứng dụng cần subtitle timestamps hoặc word-level alignment, dùng forced aligner hoặc mô hình alignment riêng, sau đó đánh giá sai số thời gian.

## 16. Attention ASR so với CTC

CTC và attention seq2seq cùng xử lý input-output sequence nhưng giả định khác nhau.

### 16.1. CTC

CTC phát phân phối nhãn ở từng frame, có blank token và phép collapse lặp. Loss marginalize trên mọi alignment frame-level có thể dẫn tới transcript:

\[
\mathcal L_{\mathrm{CTC}}
=-\log
\sum_{\pi\in\mathcal B^{-1}(Y)}
p(\pi\mid X).
\]

CTC không cần decoder autoregressive với attention ở mỗi token. Greedy path hoặc beam search CTC được dùng để giải mã.

### 16.2. Attention seq2seq

Attention decoder mô hình hóa xác suất token theo prefix và acoustic context. Nó có thể học phụ thuộc ngôn ngữ mạnh hơn trong decoder, nhưng phải sinh tự hồi quy và attention có thể sai alignment.

### 16.3. So sánh

| Khía cạnh | CTC | Attention encoder-decoder |
|---|---|---|
| Alignment | Marginalize qua frame-label paths | Học alignment mềm qua attention |
| Decoder | Frame-wise classifier + collapse | Autoregressive token decoder |
| Phụ thuộc token trước | Không trực tiếp trong CTC head cơ bản | Có |
| Inference | Có thể greedy song song theo frame | Sinh token từng bước |
| Streaming | Có thể phù hợp với encoder streaming | Global attention cần toàn bộ encoder; monotonic/triggered variant có thể streaming |
| Lỗi thường gặp | Blank dominance, alignment/length issue | Lặp, bỏ token, attention drift, EOS |
| Language modeling | Có thể cần external LM | Decoder học internal LM |

### 16.4. Hybrid CTC-attention

Một số hệ thống tối ưu kết hợp:

\[
\mathcal L
=\lambda\mathcal L_{\mathrm{CTC}}
+(1-\lambda)\mathcal L_{\mathrm{att}}.
\]

CTC auxiliary loss khuyến khích encoder học alignment gần đơn điệu và có thể giúp hội tụ; attention decoder cung cấp khả năng sinh chuỗi tự hồi quy. Hệ số \(\lambda\) là hyperparameter cần tune.

Không nên giả định hybrid luôn tốt hơn. Nó thêm loss, yêu cầu CTC head/length chính xác và có thể làm thay đổi cân bằng objective.

## 17. Streaming và low-latency speech recognition

Global attention trong encoder-decoder offline có thể truy cập toàn bộ acoustic sequence, bao gồm frame tương lai. Điều này không phù hợp trực tiếp với streaming khi người nói vẫn đang phát âm.

Các hướng xử lý:

- **Monotonic attention:** chỉ tiến về phía trước trên encoder time;
- **MoChA:** khi chọn một điểm, attention trên một chunk nhỏ xung quanh điểm đó;
- **Triggered attention:** decoder phát token khi encoder đủ thông tin theo trigger;
- **Chunk-based encoder:** encoder xử lý từng đoạn với look-ahead giới hạn;
- **Streaming Conformer/Transformer:** dùng causal/limited-context attention và cache state.

### 17.1. Độ trễ

Latency có thể gồm:

- Frontend frame window/look-ahead;
- Encoder right context;
- Attention/decoder trigger delay;
- Token emission delay;
- Chunk buffering và post-processing.

Một mô hình có WER tốt nhưng đợi hết utterance mới trả transcript không phải giải pháp streaming latency thấp. Đánh giá phải báo cả WER/CER lẫn latency, real-time factor và quy tắc phát token tạm thời/final.

### 17.2. Partial hypotheses

Streaming decoder có thể phát hypothesis tạm thời rồi sửa lại khi có âm thanh mới. Hệ thống cần xác định:

- Token nào đã commit;
- Token nào có thể thay đổi;
- Cách xử lý punctuation/casing;
- Độ trễ trước khi commit;
- Ảnh hưởng của revision đến UX.

## 18. Dữ liệu và augmentation cho ASR

### 18.1. Transcript normalization

Chuẩn hóa transcript phải nhất quán:

- Unicode normalization;
- Chữ hoa/chữ thường;
- Dấu câu;
- Số dạng chữ hay dạng số;
- Ký hiệu, viết tắt và từ ngoại ngữ;
- Quy ước khoảng trắng và tokenization.

WER/CER có thể thay đổi đáng kể chỉ vì normalization khác nhau. Lưu raw transcript và normalized transcript riêng để có thể audit.

### 18.2. Augmentation âm thanh

Một số augmentation phổ biến:

- Speed perturbation;
- Additive noise với SNR được kiểm soát;
- Reverberation/room impulse response;
- SpecAugment: time masking và frequency masking trên log-Mel;
- Gain perturbation;
- Channel/microphone simulation.

Augmentation phải giữ transcript đúng. Nếu time-stretch quá mạnh hoặc cắt waveform, có thể làm thay đổi nội dung hoặc timing. Với speed perturbation, cập nhật sample count/duration và metadata phù hợp.

### 18.3. SpecAugment

SpecAugment che các dải thời gian và tần số trong spectrogram/log-Mel khi training. Nó giúp mô hình không phụ thuộc quá mức vào một vùng đặc trưng, nhưng mask quá mạnh có thể xóa âm vị quan trọng. Tune frequency mask width, time mask width và số mask trên validation.

### 18.4. Speaker và domain balance

Dataset có thể lệch về speaker, accent, microphone, noise và môi trường. Theo dõi WER/CER theo subgroup nếu dữ liệu cho phép và được phép sử dụng. Tránh split ngẫu nhiên utterance khi cùng speaker/session xuất hiện cả train và test nếu mục tiêu là tổng quát hóa sang speaker mới.

## 19. Batching, padding và hiệu quả tính toán

### 19.1. Bucketing theo độ dài

Utterance có độ dài rất khác nhau. Nếu batch một utterance dài với nhiều utterance ngắn, padding lãng phí memory và compute. Bucketing nhóm utterances có độ dài gần nhau.

Có thể bucket theo:

- Acoustic frame length;
- Transcript token length;
- Tỷ lệ \(T/U\);
- Tổng cost ước lượng của encoder và decoder.

### 19.2. Hai loại length khác nhau

- **audio_lengths:** số frame hợp lệ trong encoder input/output;
- **target_lengths:** số token hợp lệ trong transcript, thường gồm EOS tùy cách định nghĩa.

Không dùng target lengths để mask acoustic attention hoặc ngược lại.

### 19.3. Padding mask

- Encoder attention mask loại acoustic PAD;
- Decoder target mask/loss ignore loại transcript PAD;
- Decoder causal mask cần nếu decoder dùng self-attention;
- LSTM autoregressive loop không cần causal attention mask, vì chỉ nhận token trước đó.

### 19.4. Gradient accumulation và mixed precision

ASR có thể có utterance dài gây memory lớn. Gradient accumulation tăng effective batch; phải chuẩn hóa loss theo số token hợp lệ hoặc quy tắc batch đã chọn. BF16/FP16 giảm memory nhưng cần kiểm tra overflow, attention softmax và loss stability. Khi dùng FP16 GradScaler, unscale trước gradient clipping.

## 20. PyTorch: collate variable-length audio và transcript

Ví dụ đơn giản padding acoustic features và token IDs. Giả định mỗi sample chứa features shape \((T,F)\) và tokens gồm BOS, transcript, EOS.

~~~python
import torch
from torch.nn.utils.rnn import pad_sequence

def collate_asr(batch, pad_id=0):
    feature_list = [item["features"] for item in batch]
    token_list = [item["tokens"] for item in batch]

    audio_lengths = torch.tensor(
        [x.size(0) for x in feature_list],
        dtype=torch.long,
    )
    target_lengths = torch.tensor(
        [y.size(0) for y in token_list],
        dtype=torch.long,
    )

    features = pad_sequence(
        feature_list,
        batch_first=True,
        padding_value=0.0,
    )
    token_ids = pad_sequence(
        token_list,
        batch_first=True,
        padding_value=pad_id,
    )

    return {
        "features": features,
        "audio_lengths": audio_lengths,
        "token_ids": token_ids,
        "target_lengths": target_lengths,
    }
~~~

Padding value 0.0 cho acoustic features chỉ là ví dụ. Nếu feature normalization khiến 0 là giá trị hợp lệ, điều đó không sao khi lengths/mask được dùng đúng; không suy luận padding chỉ từ giá trị zero.

## 21. Training loop và optimizer

Một training loop attention ASR thường:

1. Lấy batch và chuyển tensor lên device;
2. Tạo decoder input/target bằng shift;
3. Encoder xử lý acoustic features với lengths;
4. Decoder sinh logits bằng teacher forcing;
5. Tính token cross-entropy, bỏ PAD;
6. Backpropagate, clip gradient nếu cần;
7. Optimizer update và scheduler update;
8. Theo dõi loss, token count, gradient norm và validation WER/CER.

~~~python
import torch
import torch.nn as nn

pad_id = 0
optimizer = torch.optim.AdamW(
    model.parameters(),
    lr=3e-4,
    weight_decay=1e-4,
)
criterion = nn.CrossEntropyLoss(ignore_index=pad_id)

model.train()
for batch in train_loader:
    features = batch["features"].to(device)
    audio_lengths = batch["audio_lengths"]
    token_ids = batch["token_ids"].to(device)

    decoder_inputs = token_ids[:, :-1]
    targets = token_ids[:, 1:]

    optimizer.zero_grad(set_to_none=True)

    logits, attention = model(
        features,
        audio_lengths,
        decoder_inputs,
    )

    loss = criterion(
        logits.reshape(-1, logits.size(-1)),
        targets.reshape(-1),
    )

    loss.backward()
    torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
    optimizer.step()

    # scheduler.step() nếu lịch được định nghĩa theo optimizer updates.
~~~

Learning rate và clipping threshold ở đây chỉ là ví dụ. Cần xác định target token count, warmup, batch size và validation protocol theo model/dataset. Nếu dùng mixed precision, thêm autocast/GradScaler hoặc BF16 phù hợp thiết bị.

## 22. Đánh giá ASR bằng WER và CER

### 22.1. Word Error Rate

WER:

\[
WER=\frac{S+D+I}{N},
\]

trong đó:

- S: số từ thay thế (substitution);
- D: số từ bị xóa (deletion);
- I: số từ chèn thêm (insertion);
- N: số từ trong reference.

WER có thể lớn hơn 1 (100%) nếu số insertion nhiều. Phải thống nhất cách tokenize từ, chuẩn hóa chữ hoa/dấu câu và quy tắc xử lý số.

### 22.2. Character Error Rate

CER dùng ký tự thay vì từ:

\[
CER=\frac{S_c+D_c+I_c}{N_c}.
\]

CER hữu ích cho ngôn ngữ hoặc tác vụ mà ranh giới từ khó xác định, nhưng kết quả phụ thuộc Unicode normalization, khoảng trắng và đơn vị ký tự được dùng.

### 22.3. Phân tích lỗi

Ngoài WER/CER tổng, phân tích:

- Substitution: âm gần nhau, accent, từ hiếm;
- Deletion: âm yếu, noise, decoder bỏ token;
- Insertion: lặp token, decoder không dừng, LM bias;
- Lỗi tên riêng, số, thuật ngữ;
- Lỗi theo speaker, thiết bị, điều kiện noise và độ dài utterance.

Báo WER/CER theo từng nhóm giúp phát hiện model tốt trung bình nhưng kém ở một domain cụ thể.

### 22.4. Real-time factor

Với audio duration \(T_a\) và thời gian xử lý \(T_p\):

\[
RTF=\frac{T_p}{T_a}.
\]

RTF nhỏ hơn 1 thường biểu thị xử lý nhanh hơn thời gian thực trên môi trường đo, nhưng cần báo phần cứng, batch, decoder/beam width và có tính frontend/post-processing hay không.

## 23. Validation, checkpoint và tái lập

Lưu cùng checkpoint:

- Encoder/decoder weights;
- Optimizer và scheduler state;
- Vocabulary/tokenizer và special token IDs;
- Feature config (sample rate, FFT, hop, mel bins, normalization);
- Model config (hidden sizes, layers, dropout, attention type);
- Training step, tokens/frames đã xử lý và seed;
- Decoding config (beam width, length penalty, LM weight);
- Validation WER/CER và quy tắc chọn checkpoint.

Chọn checkpoint theo validation WER/CER hoặc metric mục tiêu đã định. Không dùng test để chọn beam width, normalization, vocabulary hoặc augmentation policy. Nếu thay tokenizer hoặc transcript normalization, kết quả không còn so sánh trực tiếp.

## 24. Các lỗi thường gặp

1. **Không mask encoder padding:** attention gán xác suất vào frame giả.
2. **Dùng raw audio lengths sau subsampling:** attention mask sai thời gian.
3. **Shift BOS/EOS sai:** decoder học sai target.
4. **Tính loss trên PAD:** mô hình học token giả.
5. **Không đưa EOS vào target:** decoder không học cách kết thúc.
6. **Decoder inference vẫn nhận ground-truth token:** đánh giá không phản ánh autoregressive generation.
7. **Global attention được hiểu là forced alignment:** attention plot không phải timestamp chuẩn.
8. **Attention lặp/nhảy lùi nhưng không kiểm tra:** có thể tạo repeated/deleted words.
9. **Chỉ dùng greedy và kết luận decoder kém:** beam search/score normalization có thể thay đổi kết quả.
10. **Beam search không giới hạn max length:** decoder có thể sinh vô hạn hoặc quá dài.
11. **Không thống nhất tokenizer/normalization:** WER/CER không có ý nghĩa so sánh.
12. **Dùng BiLSTM cho streaming mà không xét future context:** latency không thể đạt yêu cầu.
13. **Không cập nhật lengths sau convolutional subsampling:** attention và CTC mask sai.
14. **Trộn sample rate hoặc feature config:** model thấy phân phối input không nhất quán.
15. **Padding quá nhiều:** compute lãng phí, batch instability.
16. **Chia train/test theo utterance ngẫu nhiên khi speaker trùng:** leakage speaker/session.
17. **Augmentation làm đổi transcript:** label không còn đúng với âm thanh.
18. **Chỉ báo WER tổng:** che lỗi theo speaker, noise hoặc accent.
19. **Dùng attention argmax làm word timestamp:** alignment chưa được xác thực.
20. **Không lưu decoding parameters:** kết quả inference không tái lập.

## 25. Bài tập thực hành

### Bài 1 — Shape và length

Một batch có 4 utterances, mỗi utterance tối đa 1.200 acoustic frames, 80 log-Mel bins. BiLSTM encoder có hidden size 128 mỗi hướng. Transcript tối đa 90 token (đã gồm BOS/EOS).

1. Shape của input features?
2. Shape của encoder states nếu không subsample?
3. Encoder dimension là bao nhiêu?
4. Shape decoder logits nếu vocabulary size 1.500?
5. Attention matrix có shape gì?

### Bài 2 — Teacher forcing

Transcript token IDs là [BOS, 17, 23, 8, EOS].

1. Viết decoder input.
2. Viết target.
3. Vì sao EOS phải được đưa vào target?
4. PAD có được tính vào loss không?

### Bài 3 — Tính attention context

Có ba encoder states \(h_1,h_2,h_3\) và attention weights \([0,2;0,5;0,3]\). Giả sử:

\[
h_1=[1,0],\quad h_2=[0,2],\quad h_3=[1,1].
\]

Tính context vector \(c\). Giải thích vì sao tổng attention weights bằng 1.

### Bài 4 — Mask padding

Một batch có encoder lengths [5, 3] và tensor time dimension là 5.

1. Các vị trí nào của utterance thứ hai phải bị mask?
2. Nếu không mask, context có thể bị ảnh hưởng thế nào?
3. Nếu encoder subsampling giảm time dimension, phải thay đổi gì?

### Bài 5 — Attention và CTC

So sánh attention seq2seq với CTC về alignment, decoder, streaming và lỗi thường gặp. Khi nào hybrid CTC-attention có thể hữu ích?

### Bài 6 — WER/CER

Reference có 100 từ. Hypothesis có 4 substitution, 3 deletion và 2 insertion.

1. Tính WER.
2. Nếu normalization bỏ dấu câu khác nhau giữa reference và hypothesis, kết quả có đáng tin không?
3. Vì sao nên báo thêm CER?

### Bài 7 — Chẩn đoán attention

Một model thường lặp lại từ cuối hai lần và attention plot có nhiều token cùng tập trung vào một vùng frame.

1. Nêu ba nguyên nhân có thể.
2. Đề xuất các kiểm tra liên quan decoder, EOS, mask và training.
3. Có nên sửa bằng coverage penalty ngay không? Giải thích.

### Bài 8 — Thiết kế offline và streaming

Cùng một bộ dữ liệu speech, thiết kế hai cấu hình:

1. Offline ASR dùng BiLSTM/global attention;
2. Streaming ASR có giới hạn look-ahead.

Nêu khác biệt encoder, attention, batching, latency metric và cách so sánh WER công bằng.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Bài 1.** Input \((4,1200,80)\). BiLSTM states \((4,1200,256)\). BiLSTM có hidden size 128 mỗi hướng nên encoder dimension 256. Decoder logits \((4,90,1500)\) nếu decoder input/target có 90 bước. Attention matrix \((4,90,1200)\).

**Bài 2.** Decoder input [BOS, 17, 23, 8]; target [17, 23, 8, EOS]. EOS dạy decoder kết thúc chuỗi. PAD không góp loss; dùng ignore index hoặc loss mask.

**Bài 3.**
\[
c=0,2[1,0]+0,5[0,2]+0,3[1,1]
=[0,5;\ 1,3].
\]
Softmax tạo phân phối xác suất trên các encoder positions hợp lệ, vì vậy tổng bằng 1 (sai số số học nhỏ có thể có).

**Bài 4.** Với utterance thứ hai, vị trí index 3 và 4 (nếu đánh số từ 0) là padding và phải mask. Nếu không, attention có thể phân bổ trọng số vào encoder states giả và làm sai context. Khi subsampling, tính lengths mới theo đúng kernel/stride/padding của từng tầng và dùng lengths đó để mask encoder outputs.

**Bài 5.** CTC marginalize alignment frame-level qua blank/repeat collapse, không có autoregressive decoder cơ bản; attention decoder sinh token theo prefix với alignment mềm. CTC có thể streaming tốt với encoder phù hợp; global attention cần toàn bộ encoder context, còn monotonic/triggered attention có thể streaming. Hybrid dùng CTC auxiliary loss để hỗ trợ alignment/hội tụ trong khi attention decoder mô hình hóa chuỗi.

**Bài 6.** \(WER=(4+3+2)/100=0,09=9\%\). Normalization khác nhau khiến so sánh không đáng tin; phải chuẩn hóa cùng quy tắc. CER cung cấp góc nhìn ở cấp ký tự, hữu ích với từ hiếm hoặc ngôn ngữ mà tokenization từ không ổn định.

**Bài 7.** Nguyên nhân có thể gồm decoder không học EOS/target shift sai; attention alignment lặp hoặc mask sai; teacher forcing-exposure bias; beam length penalty/EOS scoring; dữ liệu transcript lặp. Kiểm tra shift, EOS frequency, PAD mask, attention plot, inference loop và beam settings. Không áp coverage penalty ngay trước khi xác định nguyên nhân; nó có thể giảm lặp nhưng cũng phạt hợp lý khi một token cần nhiều frame.

**Bài 8.** Offline có thể dùng BiLSTM hoặc global Transformer/Conformer và global attention trên toàn utterance. Streaming cần causal/chunk encoder, limited right context và monotonic/triggered/chunkwise attention hoặc transducer-style design; giữ state/cache giữa chunk. Đo WER/CER cùng latency/RTF, emission delay và revision rate. Dùng cùng test utterances và normalization; so sánh cả chất lượng lẫn độ trễ vì hai cấu hình có mục tiêu vận hành khác nhau.

</details>

## 26. Checklist triển khai attention-based ASR

**Dữ liệu và frontend**

- [ ] Sample rate, channel và feature config nhất quán.
- [ ] Transcript normalization và tokenizer được version hóa.
- [ ] Train/validation/test split theo speaker/session/domain phù hợp.
- [ ] Acoustic features có lengths đúng; normalization fit trên train.
- [ ] Augmentation không làm thay đổi transcript.

**Encoder và attention**

- [ ] Encoder output dimension và lengths đúng.
- [ ] Lengths được cập nhật sau subsampling.
- [ ] Attention score mask bỏ acoustic padding trước softmax.
- [ ] Attention mechanism phù hợp offline/streaming.
- [ ] Không coi attention weights là forced alignment chuẩn.

**Decoder và loss**

- [ ] BOS/EOS/PAD IDs đúng.
- [ ] Decoder input và target được shift đúng một bước.
- [ ] EOS được tính trong loss.
- [ ] PAD/ignore positions bị loại khỏi loss.
- [ ] Inference dùng token tự sinh, không dùng ground-truth prefix.
- [ ] Greedy/beam có max length và EOS handling.

**Đánh giá và triển khai**

- [ ] WER/CER dùng cùng normalization/tokenization.
- [ ] Phân tích S/D/I và subgroup errors.
- [ ] Beam width, length penalty và LM settings được ghi.
- [ ] Streaming báo latency/RTF và look-ahead.
- [ ] Checkpoint lưu tokenizer, frontend và decoding config.
- [ ] Test giữ độc lập khi tune hyperparameters.

Encoder-decoder với attention cho phép mô hình sinh transcript từng token bằng cách truy cập chuỗi acoustic states theo ngữ cảnh. Chất lượng ASR phụ thuộc đồng thời vào frontend, encoder, attention mask, decoder shift, EOS handling và decoding strategy. Global attention phù hợp nhiều bài toán offline; streaming cần cơ chế kiểm soát thời gian và độ trễ rõ ràng. Đánh giá WER/CER cùng latency, subgroup errors và khả năng tái lập mới cho phép so sánh đáng tin cậy các mô hình trong **AI_DEEP_LEARNING**.

