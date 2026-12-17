# Nguyên lý transducer và nhận dạng dạng streaming

**Transducer** là một họ mô hình nhận dạng tiếng nói ánh xạ chuỗi đặc trưng âm thanh thành chuỗi ký hiệu văn bản, đồng thời học cách căn chỉnh hai chuỗi có độ dài khác nhau. Recurrent Neural Network Transducer (RNN-T) là kiến trúc tiêu biểu: encoder đọc đặc trưng âm thanh, prediction network mô hình hóa lịch sử ký hiệu đã phát ra, còn joint network kết hợp hai nguồn thông tin để dự đoán ký hiệu tiếp theo hoặc ký hiệu blank.

Điểm quan trọng của transducer là có thể phát ra nhiều ký hiệu khi vẫn ở cùng một bước thời gian âm thanh, rồi dùng blank để chuyển sang bước tiếp theo. Cơ chế này cho phép xây dựng hệ thống **nhận dạng tiếng nói streaming**: mô hình nhận các frame âm thanh theo thời gian, duy trì trạng thái giữa các chunk và cập nhật transcript khi có thêm tín hiệu.

Bài học thuộc chương **Mạng cho giọng nói** của mô-đun **AI_DEEP_LEARNING**. Mô-đun tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này trình bày nguyên lý transducer, tập trung vào RNN-T, và cách biến một mô hình nhận dạng offline thành một pipeline có thể vận hành theo luồng.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Mô tả pipeline nhận dạng tiếng nói từ waveform đến token transcript.
2. Giải thích ba thành phần encoder, prediction network và joint network của RNN-T.
3. Hiểu vai trò của blank và cách các alignment path kết nối frame âm thanh với token đầu ra.
4. Giải thích vì sao RNN-T marginalize nhiều alignment thay vì cần một alignment cố định.
5. Phân biệt greedy decoding, beam search và shallow fusion với language model.
6. Thiết kế encoder và feature pipeline có giới hạn look-ahead cho streaming.
7. Đo word error rate, character error rate, latency, real-time factor và endpoint delay.
8. Nhận diện các lỗi thường gặp về blank, tokenization, chunk boundary, state caching và đánh giá.

## 2. Bài toán nhận dạng tiếng nói

Automatic Speech Recognition (ASR) chuyển tín hiệu tiếng nói thành chuỗi văn bản. Gọi waveform đầu vào là:

$$
x=(x_1,x_2,\ldots,x_N),
$$

với $N$ sample âm thanh. Mục tiêu là dự đoán chuỗi token:

$$
y=(y_1,y_2,\ldots,y_U),
$$

trong đó $U$ thường khác xa số sample và cũng có thể khác số frame đặc trưng. Token có thể là ký tự, wordpiece, BPE/subword hoặc đơn vị ngữ âm tùy hệ thống.

Khác biệt độ dài giữa âm thanh và văn bản khiến việc căn chỉnh từng frame với từng token trở thành vấn đề quan trọng. Một âm vị có thể kéo dài nhiều frame; một frame có thể chưa chứa đủ bằng chứng để phát ra token; và nhiều token có thể được phát ra trong một vùng thời gian ngắn.

### Offline và streaming ASR

- **Offline ASR:** nhận toàn bộ utterance rồi mới giải mã. Encoder có thể dùng ngữ cảnh cả hai phía và xử lý toàn chuỗi.
- **Streaming ASR:** nhận âm thanh theo các chunk/frame đến dần theo thời gian. Mô hình phải tạo kết quả khi chưa có phần âm thanh tương lai.

Một hệ thống streaming thường cần:

- Encoder causal hoặc chunkwise với look-ahead được giới hạn.
- Trạng thái encoder được giữ qua các chunk.
- Trạng thái prediction network được giữ sau mỗi token đã phát.
- Decoder có thể cập nhật transcript khi nhận frame mới.
- Endpointing/VAD để xác định khi nào người nói đã kết thúc lượt nói.

Một mô hình chỉ chạy trên từng chunk nhưng reset toàn bộ trạng thái sau mỗi chunk chưa phải streaming transducer đúng nghĩa; nó có thể mất ngữ cảnh qua ranh giới chunk.

## 3. Pipeline âm thanh trước khi vào transducer

### Waveform và đặc trưng phổ

Waveform thường được lấy mẫu ở tần số cố định, chẳng hạn 16 kHz hoặc 8 kHz tùy miền ứng dụng. Hệ thống có thể đưa waveform trực tiếp vào neural encoder, hoặc chuyển thành đặc trưng thời gian-tần số như log-Mel filterbank.

Một pipeline log-Mel điển hình:

1. Chuẩn hóa sample rate và số kênh.
2. Chia waveform thành các frame ngắn có overlap.
3. Tính STFT hoặc filterbank energies.
4. Chiếu năng lượng qua Mel filters.
5. Lấy log và tùy chọn chuẩn hóa.
6. Đưa chuỗi feature frames vào encoder.

Nếu frame shift là 10 ms, một giây âm thanh tạo xấp xỉ 100 feature frames trước subsampling. Con số thực tế phụ thuộc framing, padding và cách xử lý frame biên.

### Cẩn thận với look-ahead khi tạo feature

STFT với cửa sổ đặt đối xứng quanh tâm frame có thể cần sample ở phía sau timestamp của frame. Trong offline processing, điều này thường không đáng kể; trong streaming, phần sample tương lai đó tạo look-ahead latency.

Vì vậy cần ghi:

- Window length và frame shift.
- Frame timestamp được đặt ở đầu, tâm hay cuối cửa sổ.
- Có dùng centered STFT hay không.
- Số mili giây âm thanh tương lai cần chờ trước khi feature sẵn sàng.
- Cách giữ buffer waveform giữa các chunk.

Không nên gọi pipeline là causal nếu feature extraction vẫn chờ một cửa sổ tương lai mà không tính phần chờ đó vào latency.

### Encoder subsampling

Encoder thường giảm số frame bằng convolution stride hoặc pooling. Nếu subsampling factor là 4, khoảng 100 frame/giây có thể giảm còn khoảng 25 encoder steps/giây. Điều này giảm chi phí joint network và decoder, nhưng cũng làm giảm độ phân giải thời gian.

Subsampling quá mạnh có thể khiến các âm ngắn, phụ âm cuối hoặc ranh giới token khó căn chỉnh. Khi đánh giá streaming, subsampling cũng ảnh hưởng thời gian chờ trước khi encoder tạo ra một bước output mới.

### Chuỗi token mục tiêu

Transcript được chuẩn hóa và token hóa theo vocabulary cố định:

- Character-level: vocabulary nhỏ, chuỗi đầu ra dài.
- Word-level: chuỗi ngắn hơn nhưng vocabulary lớn, từ hiếm/OOV khó xử lý.
- Subword/BPE/WordPiece: cân bằng độ dài chuỗi và khả năng biểu diễn từ chưa gặp.

Normalization phải thống nhất giữa train và evaluation. Ví dụ, viết hoa, dấu câu, chữ số, viết tắt, ký hiệu và cách chuẩn hóa tiếng Việt có thể làm WER/CER thay đổi đáng kể.

## 4. Transducer giải quyết căn chỉnh như thế nào?

Giả sử encoder tạo ra chuỗi biểu diễn âm thanh:

$$
H=(h_1,h_2,\ldots,h_T),
$$

và transcript mục tiêu là:

$$
Y=(y_1,y_2,\ldots,y_U).
$$

Hai chuỗi có độ dài khác nhau. RNN-T xây dựng một không gian alignment đơn điệu giữa các bước thời gian $t$ và vị trí output $u$.

### Blank và label transition

Ở một trạng thái tương ứng với frame $t$ và prefix đã phát ra $u$ token:

- **Label transition:** phát ra token mục tiêu kế tiếp, tăng vị trí output $u$ nhưng vẫn ở cùng bước encoder $t$.
- **Blank transition:** phát ra ký hiệu blank, tăng bước thời gian encoder lên frame tiếp theo nhưng không thêm token vào transcript.

Blank là ký hiệu đặc biệt của transducer. Nó có nghĩa “chưa phát ra token văn bản tại bước này, chuyển tiếp theo trục thời gian”; nó không phải khoảng trắng trong câu, không phải silence và cũng không tự động có nghĩa utterance đã kết thúc.

Do label transition không làm tăng thời gian, một frame encoder có thể phát ra nhiều token trước khi mô hình chọn blank để tiến tới frame kế tiếp.

### Alignment lattice

Có thể hình dung lattice là lưới các trạng thái $(t,u)$:

- Trục ngang biểu diễn số frame âm thanh đã tiêu thụ.
- Trục dọc biểu diễn số token transcript đã phát ra.
- Cạnh blank đi sang frame kế tiếp.
- Cạnh label đi sang token kế tiếp.

Mỗi đường đi hợp lệ từ trạng thái đầu tới trạng thái kết thúc biểu diễn một cách căn chỉnh âm thanh với transcript. Nhiều đường đi khác nhau có thể tạo ra cùng chuỗi token cuối cùng.

### Vì sao không cần alignment cố định?

Một từ có thể bắt đầu hoặc kết thúc ở các frame khác nhau tùy tốc độ nói, người nói, ngữ cảnh âm vị và cách encoder subsample. Nếu buộc mỗi token gắn với một frame duy nhất, mô hình sẽ phụ thuộc vào một căn chỉnh cứng có thể không phù hợp với âm thanh thực.

RNN-T cộng xác suất của các alignment path tương thích với transcript. Nhờ đó, mô hình học đồng thời:

- Biểu diễn âm thanh có ích cho nhận dạng.
- Quan hệ giữa prefix văn bản và token kế tiếp.
- Thời điểm tương đối để phát token so với tiến trình âm thanh.

## 5. Ba thành phần của RNN-T

**Encoder:** nhận feature frames và tạo chuỗi vector $h_t$.

**Prediction network:** nhận prefix token đã phát ra và tạo trạng thái $g_u$.

**Joint network:** kết hợp $h_t$ với $g_u$, rồi dự đoán phân phối trên vocabulary cộng blank.

### 5.1. Encoder

Encoder biến đặc trưng âm thanh thành biểu diễn theo thời gian:

$$
H=\operatorname{Encoder}(X).
$$

Các lựa chọn thường gặp:

- LSTM/BLSTM: mô hình hóa chuỗi bằng trạng thái hồi quy; BLSTM phù hợp offline hơn vì nhìn cả hai chiều.
- CNN + RNN: convolution trích xuất pattern cục bộ, RNN xử lý phụ thuộc theo thời gian.
- Transformer: attention giúp trao đổi thông tin giữa các frame; cần causal/chunkwise attention nếu streaming.
- Conformer: kết hợp self-attention với convolution để học phụ thuộc dài và đặc trưng cục bộ; bản streaming cần giới hạn look-ahead và quản lý cache.

Encoder streaming phải có cách xử lý trạng thái qua chunk. Với RNN, giữ hidden/cell state. Với Transformer/Conformer chunkwise, giữ các key/value hoặc memory cần thiết và quy định rõ vùng quá khứ/tương lai được phép nhìn.

### 5.2. Prediction network

Prediction network tạo biểu diễn từ các token đã phát ra:

$$
g_u=\operatorname{Prediction}(y_1,\ldots,y_u).
$$

Trong huấn luyện, nó thường nhận prefix gold (teacher forcing). Trong suy luận, nó nhận prefix do decoder đã dự đoán.

Prediction network có thể là:

- LSTM/GRU một chiều.
- Transformer decoder nhỏ với causal mask.
- Một mạng embedding + recurrent layer.

Prediction network học quan hệ ngôn ngữ giữa các token. Ví dụ, sau một prefix nhất định, một số token có xác suất cao hơn vì cấu trúc từ/câu. Tuy nhiên, nó không thay thế bằng chứng âm thanh: joint network vẫn phải kết hợp trạng thái encoder để dự đoán.

Blank không được thêm như một token văn bản thông thường vào transcript. Prediction network thường cập nhật theo các non-blank labels đã phát ra; blank chỉ làm thời gian encoder tiến lên.

### 5.3. Joint network

Joint network kết hợp encoder representation $h_t$ với prediction representation $g_u$. Một dạng đơn giản:

$$
z_{t,u}=
W_o\left[
\tanh(W_eh_t+W_pg_u+b)
\right]+b_o.
$$

Sau đó:

$$
p(k\mid t,u)=\operatorname{softmax}(z_{t,u})_k,
$$

trong đó $k$ thuộc vocabulary mở rộng thêm một lớp blank.

Joint network có thể dùng projection riêng cho hai nhánh trước khi cộng, concatenate hoặc dùng một kiến trúc nhỏ khác. Thiết kế thực tế cần cân bằng biểu diễn, số tham số và chi phí tính toán.

### Vì sao phải kết hợp cả hai nhánh?

- Chỉ encoder: mô hình có bằng chứng âm thanh nhưng thiếu biểu diễn prefix token rõ ràng.
- Chỉ prediction network: mô hình có prior ngôn ngữ nhưng không biết âm thanh hiện tại nói gì.
- Joint network: quyết định token tiếp theo dựa trên cả acoustic evidence và lịch sử văn bản.

## 6. Xác suất chuỗi và hàm mất mát RNN-T

RNN-T dự đoán xác suất cho từng transition trên lattice. Với một alignment path $a$:

$$
p(a\mid X)=\prod_{(t,u)\in a}p(a_{t,u}\mid t,u,X,Y_{<u}).
$$

Xác suất của transcript mục tiêu là tổng xác suất của mọi alignment path có thể collapse thành chuỗi $Y$:

$$
p(Y\mid X)=\sum_{a\in\mathcal A(X,Y)}p(a\mid X).
$$

Hàm mất mát:

$$
\mathcal L_{\mathrm{RNNT}}=-\log p(Y\mid X).
$$

Việc cộng xác suất alignment được tính hiệu quả bằng dynamic programming trên lattice, dùng log-sum-exp để ổn định số học thay vì liệt kê từng path.

### Forward dynamic programming

Tại mỗi trạng thái $(t,u)$, thuật toán lưu tổng xác suất của mọi prefix alignment đã tới trạng thái đó. Từ trạng thái hiện tại có hai nhánh:

1. Blank: cộng xác suất blank và chuyển sang trạng thái có frame index kế tiếp.
2. Label: cộng xác suất của token gold tiếp theo và chuyển sang trạng thái có output index kế tiếp.

Các đường đi hội tụ về cùng trạng thái được kết hợp bằng phép cộng xác suất (trong log space là phép log-sum-exp). Giá trị tại trạng thái kết thúc cho log probability của transcript mục tiêu.

Có thể mô tả cập nhật trong log space như sau. Gọi $\alpha(t,u)$ là log tổng xác suất của các prefix alignment đi tới trạng thái $(t,u)$:

$$
\alpha(t+1,u)\leftarrow
\operatorname{logaddexp}\left(
\alpha(t+1,u),
\alpha(t,u)+\log p(\varnothing\mid t,u)
\right),
$$

$$
\alpha(t,u+1)\leftarrow
\operatorname{logaddexp}\left(
\alpha(t,u+1),
\alpha(t,u)+\log p(y_{u+1}\mid t,u)
\right).
$$

Hai cập nhật lần lượt là blank transition và label transition. Chỉ áp dụng transition khi trạng thái đích còn nằm trong lattice hợp lệ; cách đánh chỉ số và xử lý biên cuối được quy định theo RNNT loss implementation.

Backward dynamic programming tính xác suất phần còn lại từ mỗi trạng thái; forward và backward có thể dùng để tính posterior của các transition và gradient.

### Độ phức tạp và memory

Số trạng thái lattice tỉ lệ với:

$$
O(TU).
$$

Tại mỗi trạng thái cần phân phối trên vocabulary kích thước $V+1$ (có blank). Nếu materialize logits cho mọi $(t,u)$, tensor có kích thước gần:

$$
B\times T\times(U+1)\times(V+1).
$$

Đây có thể là phần memory rất lớn với chuỗi dài, batch lớn hoặc vocabulary lớn. Các implementation RNNT loss tối ưu có thể fuse joint/loss hoặc tính theo block để giảm việc lưu logits trung gian. Chi phí thực tế phụ thuộc kernel và cách triển khai.

### Teacher forcing trong training

Prediction network nhận chuỗi teacher-forcing có start token và toàn bộ target:

$$
(\langle sos\rangle,y_1,\ldots,y_U).
$$

Nó tạo các prediction states $g_0,\ldots,g_U$, trong đó $g_u$ điều kiện hóa trên prefix gồm start context và $u$ target labels đầu tiên. Encoder chạy trên feature frames; joint network kết hợp từng encoder step với các prediction states tương ứng. RNNT loss sau đó marginalize alignment.

Trong inference, prefix không còn là gold mà là chuỗi model đã phát ra. Vì vậy cần đánh giá cả khả năng dự đoán token lẫn hành vi khi prefix có lỗi.

### Blank và vocabulary

Vocabulary của RNN-T có thêm một chỉ số blank:

$$
\mathcal V'=\mathcal V\cup\{\varnothing\}.
$$

Blank ID phải được cấu hình nhất quán giữa output dimension của joint network, RNNT loss implementation, greedy/beam decoder và serialization. Target transcript không được chứa blank ID. Nếu blank ID bị nhầm với một token thật hoặc khác nhau giữa train và decode, mô hình có thể train được nhưng output inference sai hoàn toàn.

## 7. Giải mã RNN-T

Sau khi huấn luyện, decoder nhận encoder frames theo thứ tự và dùng prediction network state để phát token. Khác với CTC greedy decoding, RNN-T có thể phát nhiều non-blank labels tại cùng một encoder step.

### Greedy decoding

Ở mỗi encoder frame:

1. Lấy trạng thái prediction network tương ứng với prefix hiện tại.
2. Joint network tạo logits từ encoder state và prediction state.
3. Chọn token có xác suất cao nhất.
4. Nếu token là blank, chuyển sang encoder frame tiếp theo.
5. Nếu token là non-blank, thêm token vào transcript, cập nhật prediction state rồi tiếp tục ở cùng encoder frame.

Pseudo-code:

~~~python
def greedy_decode(encoder_frames, predictor, joint, blank_id,
                  max_symbols_per_frame):
    tokens = []
    predictor_state, pred_state = predictor.start_with_sos()

    for encoder_state in encoder_frames:
        emitted = 0
        while emitted < max_symbols_per_frame:
            logits = joint(encoder_state, pred_state)
            token_id = int(logits.argmax())

            if token_id == blank_id:
                break

            tokens.append(token_id)
            predictor_state, pred_state = predictor.advance(
                token_id, predictor_state
            )
            emitted += 1

        # Khi chạm giới hạn, decoder buộc chuyển frame để bảo đảm tiến triển.
        # Cấu hình giới hạn này cần được ghi trong inference protocol.

    return tokens
~~~

Đây là pseudo-code minh họa luồng điều khiển; API thực tế của prediction network có thể trả hidden state và output theo cách khác. Hàm `start_with_sos` tạo trạng thái đầu sau start token; `advance` chỉ được gọi khi phát ra non-blank token. Điều cốt yếu là **blank không cập nhật prefix văn bản**, còn non-blank token cập nhật prediction state và giữ nguyên encoder frame hiện tại.

### Giới hạn số token trên mỗi frame

Về lý thuyết, decoder có thể tiếp tục phát non-blank labels tại cùng một frame. Để tránh vòng lặp quá dài hoặc lỗi triển khai khi blank không được chọn, nhiều decoder đặt `max_symbols_per_frame`/`max_symbols_per_step`.

Nếu chạm giới hạn, implementation thường buộc tiến sang frame kế tiếp. Đây là một ràng buộc suy luận có thể ảnh hưởng output; cần kiểm tra giới hạn đủ cao cho tốc độ token thực tế và báo cáo giá trị khi benchmark.

### Beam search

Greedy chọn token tốt nhất tại từng transition, nên có thể bỏ lỡ chuỗi có tổng xác suất cao hơn. Beam search giữ nhiều prefix/hypotheses cùng lúc:

- Hypothesis blank giữ nguyên transcript và tiến sang frame tiếp theo.
- Hypothesis non-blank thêm token mới và cập nhật prediction state.
- Các hypothesis tương đương prefix có thể được gộp theo quy tắc của decoder.
- Chỉ giữ một số lượng beam giới hạn theo score.

Beam width lớn có thể cải thiện chất lượng nhưng tăng latency, memory và số phép tính joint network. Cần đo WER cùng thời gian decode; beam width không nên được chọn chỉ theo WER.

### Shallow fusion với external language model

Một external language model (LM) có thể bổ sung prior ngôn ngữ trong quá trình beam search. Score tổng quát có thể viết:

$$
S(Y)=\log p_{\mathrm{RNNT}}(Y\mid X)
+\lambda\log p_{\mathrm{LM}}(Y)
+\beta |Y|,
$$

trong đó $\lambda$ là trọng số LM và $\beta$ là insertion bonus/length bias theo quy ước decoder.

Shallow fusion có thể giúp từ hiếm hoặc domain-specific, nhưng nếu LM quá mạnh có thể khiến decoder ưu tiên câu nghe có vẻ hợp lý hơn âm thanh thực. Cần tuning $\lambda,\beta$ trên validation và kiểm tra false substitutions, đặc biệt với tên riêng, số, địa chỉ và thuật ngữ.

### Contextual biasing

Một số ứng dụng cần nhận diện tên sản phẩm, tên người, địa điểm hoặc lệnh nằm trong một danh sách nhỏ. Contextual biasing đưa các từ/phrase ưu tiên vào decoder thông qua contextual graph, biasing score hoặc cơ chế tương tự.

Nên đánh giá cả recall của từ/phrase cần bias, false insertion khi phrase không được nói, tác động lên WER tổng và chi phí cập nhật danh sách theo phiên hoặc theo người dùng. Không nên dùng danh sách chứa transcript của test để tạo bias trong benchmark.

## 8. Làm cho RNN-T streaming

RNN-T có cơ chế phát token đơn điệu, nhưng kiến trúc chỉ thực sự streaming nếu **encoder, feature extraction và decoder đều hoạt động nhân quả hoặc có look-ahead được giới hạn**.

### Trạng thái cần giữ qua các chunk

Một streaming session thường duy trì:

| Thành phần | Trạng thái cần giữ | Mục đích |
| --- | --- | --- |
| Feature extractor | Waveform buffer, frame boundary | Tạo frame liên tục, không mất mẫu ở ranh giới chunk |
| RNN encoder | Hidden state/cell state | Tiếp tục xử lý từ frame trước |
| Transformer/Conformer encoder | KV cache hoặc memory theo chunk | Giữ ngữ cảnh quá khứ mà không xử lý lại toàn bộ prefix |
| Prediction network | Hidden state và token cuối | Tiếp tục điều kiện hóa trên transcript đã phát |
| Decoder | Beam/prefix hypotheses, score | Tiếp tục tìm kiếm trên cùng session |
| Endpointing | VAD/silence state, timers | Quyết định thời điểm kết thúc utterance |

Nếu reset prediction state ở mỗi chunk, mô hình mất lịch sử token. Nếu reset encoder state, mô hình mất ngữ cảnh âm học. Nếu xử lý trùng frame ở overlap mà không loại phần output trùng, transcript có thể lặp token.

### Chunking và look-ahead

Với chunk dài $C$ frame và look-ahead $R$ frame:

- Mô hình xử lý chunk hiện tại cùng một phần tương lai tối đa $R$ frame.
- Output thuộc phần chunk đã đủ ngữ cảnh được phát ra.
- Phần look-ahead có thể được giữ lại để dùng khi chunk tiếp theo đến.

Chunk lớn thường tăng thời gian chờ trước khi có output nhưng có thể tăng hiệu quả kernel và ngữ cảnh. Chunk nhỏ giảm thời gian chờ nhưng tăng overhead, số lần gọi kernel và độ phức tạp state management.

Một số Transformer/Conformer streaming dùng block processing: chỉ commit output của vùng trung tâm, còn right-context dùng làm look-ahead và được xử lý theo chính sách cache/recompute đã định. Cần ghi rõ vùng nào được commit, vùng nào được tái sử dụng để tránh double-count.

### Causal attention và limited right context

- **Causal:** vị trí chỉ nhìn hiện tại và quá khứ; không cần look-ahead ở attention.
- **Chunkwise/limited right context:** vị trí được nhìn một số frame tương lai cố định trong chunk; giảm độ trễ so với offline full attention nhưng vẫn có look-ahead.
- **Full bidirectional:** vị trí có thể nhìn toàn bộ utterance; phù hợp offline, không phải streaming latency thấp.

Một encoder bidirectional không thể trở thành causal chỉ bằng cách chia input thành chunk. Nếu attention hoặc convolution vẫn đọc phần tương lai ngoài giới hạn, kết quả sẽ phụ thuộc âm thanh chưa đến.

### Partial transcript và revision

Streaming decoder có thể hiển thị partial transcript trước khi utterance kết thúc. Khi thêm frame mới, beam search hoặc mô hình có thể sửa một vài token cuối. Giao diện có thể hiển thị vùng partial chưa ổn định, chỉ commit token khi vượt qua một stability rule, hoặc giữ một suffix ngắn có thể được sửa ở lần cập nhật sau.

Commit quá sớm làm tăng lỗi không thể sửa; chờ quá lâu làm tăng perceived latency. Đây là lựa chọn product/decoder cần đo bằng cả độ ổn định transcript và thời gian hiển thị.

### Latency budget

Độ trễ đầu ra có thể được phân tích thành:

$$
L_{\mathrm{total}}\approx
L_{\mathrm{feature}}+
L_{\mathrm{lookahead}}+
L_{\mathrm{chunk}}+
L_{\mathrm{encoder}}+
L_{\mathrm{decode}}+
L_{\mathrm{endpoint}}.
$$

Đây là cách phân rã để tìm bottleneck; các stage có thể chạy chồng lấp nên tổng latency thực tế cần đo trên pipeline hoàn chỉnh. Thành phần endpoint chỉ liên quan tới việc chốt utterance cuối cùng, không nhất thiết phải chặn mọi partial token.

Để giảm latency có thể thử giảm feature window/look-ahead, giảm chunk size hoặc encoder right-context, tối ưu subsampling và encoder kernel, dùng greedy hoặc beam width nhỏ cho interactive mode, tối ưu prediction/joint network và cache state, hoặc tách partial-result latency khỏi endpoint latency. Mỗi thay đổi cần được đánh giá lại WER/CER vì giảm context hoặc giảm beam có thể làm chất lượng giảm.

### Blank không phải endpoint

Blank là quyết định của transducer tại một trạng thái lattice để tiến frame, không phải xác nhận người nói đã ngừng nói. Một chuỗi silence có thể tạo nhiều blank, nhưng blank cũng xuất hiện giữa các từ trong lời nói liên tục.

Endpointing thường kết hợp VAD/silence duration, acoustic evidence, decoder state và chính sách ứng dụng. Nếu chốt câu chỉ vì thấy blank, hệ thống có thể cắt câu giữa chừng hoặc kết thúc quá sớm.

## 9. So sánh RNN-T, CTC và attention encoder-decoder

Ba họ mô hình đều có thể học ánh xạ âm thanh sang văn bản, nhưng giả định về alignment và quan hệ giữa output tokens khác nhau.

| Tiêu chí | CTC | RNN-T | Attention encoder-decoder |
| --- | --- | --- | --- |
| Đầu ra tại một bước | Blank hoặc một label | Blank hoặc một label transition | Decoder phát token theo bước output |
| Alignment | Monotonic, collapse blank và lặp | Monotonic lattice giữa frame và output prefix | Attention phân phối trên encoder positions |
| Phụ thuộc output | Thường giả định độc lập có điều kiện giữa frame-level labels khi đã biết encoder | Prediction network điều kiện hóa trên prefix token | Decoder autoregressive điều kiện hóa trên prefix |
| Nhiều token trên cùng frame | Không theo cách CTC collapse chuẩn | Có thể qua nhiều label transitions trước blank | Không gắn trực tiếp với một frame cố định |
| Streaming | Có thể với encoder causal/chunkwise | Thiết kế tự nhiên cho streaming với encoder phù hợp | Cần monotonic/chunkwise attention hoặc cơ chế streaming khác |
| Huấn luyện | CTC forward-backward | Transducer forward-backward trên lattice hai chiều | Teacher forcing với cross-attention và token loss |
| Decode | Greedy collapse hoặc prefix beam | Greedy/beam với prediction state | Autoregressive beam/sampling |

### CTC

Connectionist Temporal Classification (CTC) đưa ra phân phối tại mỗi frame encoder trên vocabulary cộng blank. Một alignment là chuỗi frame-level labels; phép collapse gộp các nhãn lặp liền kề rồi loại blank để thu transcript.

CTC đơn giản và hiệu quả, nhưng output labels được giả định độc lập có điều kiện theo encoder outputs trong phép phân rã chuẩn. CTC vẫn có thể học biểu diễn âm học mạnh; tuy nhiên, quan hệ ngôn ngữ giữa các token thường phải được học gián tiếp qua encoder hoặc bổ sung bằng external LM.

### RNN-T

RNN-T thêm prediction network nên xác suất token phụ thuộc prefix đã phát:

$$
p(y_u\mid X,y_{<u})
$$

được thực hiện thông qua trạng thái encoder hiện tại, prediction state và joint network trên lattice. Điều này giúp mô hình học trực tiếp phụ thuộc giữa các token và phát nhiều token ở cùng encoder step.

Đổi lại, training lattice có chiều $T\times U$ và joint distribution có thể tốn memory/compute. Inference cũng cần giữ prediction state và quản lý vòng lặp blank/non-blank.

### Attention encoder-decoder

Attention encoder-decoder thường mã hóa toàn bộ âm thanh rồi decoder sinh transcript bằng cross-attention. Cơ chế này linh hoạt và có thể tận dụng ngữ cảnh toàn câu, nhưng encoder bidirectional và attention tới toàn bộ audio thường phù hợp offline hơn.

Có các biến thể monotonic attention, chunkwise attention và streaming encoder-decoder. Khi dùng chúng, cần mô tả rõ giới hạn nhìn tương lai, cách cập nhật attention/cache và latency. Không nên kết luận mọi attention encoder-decoder đều không thể streaming; cần xét đúng biến thể.

### Chọn baseline

Một thực nghiệm ASR nên có baseline CTC và RNN-T nếu mục tiêu là nghiên cứu transducer. Nếu dữ liệu nhỏ, một encoder CTC mạnh có thể là baseline tốt và dễ huấn luyện hơn. Nếu cần partial output và latency thấp, RNN-T là lựa chọn đáng thử. Nếu ứng dụng offline và tận dụng ngữ cảnh toàn utterance, attention encoder-decoder có thể phù hợp.

## 10. Huấn luyện RNN-T trong thực tế

### Chuẩn bị dữ liệu audio-text

Mỗi mẫu huấn luyện thường gồm:

- Waveform hoặc feature matrix.
- Transcript chuẩn hóa.
- Audio length sau feature extraction/subsampling.
- Target length sau tokenization.
- Speaker/session/source IDs để chia split và phân tích.

Audio và transcript phải khớp chính xác. Transcript thiếu từ, dấu câu không nhất quán hoặc timestamp bị lệch có thể làm mô hình học alignment sai.

### Data augmentation

Các kỹ thuật thường dùng:

- Speed perturbation: thay đổi tốc độ audio và điều chỉnh thời lượng tương ứng.
- Noise/reverberation augmentation: mô phỏng môi trường thu âm khác nhau.
- SpecAugment: che một số vùng thời gian/tần số trong feature matrix.
- Volume perturbation hoặc channel augmentation khi phù hợp.

Augmentation phải giữ transcript đúng. Không dùng time stretch/crop làm mất âm tiết mà vẫn giữ nguyên toàn bộ transcript. SpecAugment cần được áp dụng nhất quán trên feature frames và không làm hỏng độ dài/mask.

### Batching chuỗi có độ dài khác nhau

Audio có thời lượng khác nhau, transcript có target length khác nhau. Padding tới $T_{\max}$ và $U_{\max}$ giúp tạo batch tensor nhưng có thể lãng phí compute:

- Encoder padding theo chiều thời gian.
- Prediction network padding theo target length.
- RNNT loss cần input lengths và target lengths chính xác.
- Các phần padding không được tham gia alignment hợp lệ.

Length bucketing hoặc batch theo tổng frame/token budget giúp giảm padding waste. Khi dùng distributed training, cần bảo đảm mỗi rank có batch và length metadata hợp lệ.

### Loss và optimizer

Một training step khái quát:

~~~python
# Pseudocode: API RNNT loss thay đổi theo thư viện.
audio_features = batch["features"]
feature_lengths = batch["feature_lengths"]
targets = batch["targets"]
target_lengths = batch["target_lengths"]

encoder_states, encoder_lengths = encoder(audio_features, feature_lengths)
prediction_inputs = prepend_sos(targets, target_lengths)
prediction_states = prediction_network(prediction_inputs, target_lengths + 1)

# Joint logits: [B, T, U + 1, V + 1]
joint_logits = joint_network(encoder_states, prediction_states)

loss = rnnt_loss(
    joint_logits,
    targets,
    encoder_lengths,
    target_lengths,
    blank=blank_id,
)

optimizer.zero_grad(set_to_none=True)
loss.backward()
torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=grad_clip)
optimizer.step()
~~~

Đây là skeleton minh họa, không phải API thống nhất giữa các thư viện. Một số RNNT loss nhận raw logits, một số wrapper có quy ước khác; cần theo đúng contract của implementation đang dùng. Kiểm tra shape, blank index, input lengths và target lengths bằng một batch nhỏ trước khi chạy quy mô lớn.

### Teacher forcing và target shift

Prediction network phải tạo đúng trạng thái cho từng prefix. Với quy ước dùng start token, input predictor có dạng `[SOS, y_1, ..., y_U]` và output có $U+1$ trạng thái cho các prefix từ rỗng đến toàn bộ target. Joint network ở trạng thái $u$ dùng biểu diễn chỉ phụ thuộc $u$ target labels đầu tiên; lệch một vị trí sẽ làm mô hình điều kiện hóa trên token tương lai hoặc token sai.

Đây là lỗi khó phát hiện vì loss vẫn có thể giảm. Nên kiểm tra thủ công một transcript ngắn và in ra mapping giữa prefix, next target và prediction state index.

### Khởi tạo và ổn định huấn luyện

Các yếu tố cần thử/ghi lại:

- Encoder architecture, subsampling factor, hidden dimension và số layer.
- Prediction network type/size và joint dimension.
- Vocabulary/tokenizer và blank ID.
- Optimizer, learning rate, warmup, weight decay và scheduler.
- Batch theo frame/token, gradient accumulation và số optimizer steps.
- Gradient clipping, dropout, SpecAugment và augmentation policy.
- Checkpoint selection trên validation WER/CER.
- Precision, distributed setup, RNNT loss kernel và phiên bản thư viện.

Blank thường có tần suất cao vì số frame lớn hơn số token. Nếu mô hình học phát blank quá dễ, nó có thể phát ít token và bị deletion. Theo dõi blank posterior, output length/reference length ratio và deletion rate để chẩn đoán. Không nên chỉ nhìn training loss.

## 11. Đánh giá chất lượng và độ trễ

### Word Error Rate

Word Error Rate (WER) đo số phép sửa tối thiểu để biến hypothesis thành reference:

$$
\mathrm{WER}=\frac{S+D+I}{N},
$$

trong đó:

- $S$: substitutions, thay từ.
- $D$: deletions, thiếu từ.
- $I$: insertions, thừa từ.
- $N$: số từ trong reference.

WER có thể lớn hơn 1 nếu số lỗi vượt số từ tham chiếu. Cần công bố cách chuẩn hóa văn bản trước khi tính: lowercase, punctuation, number normalization, tokenization và quy tắc với từ viết tắt.

Ví dụ reference có bốn từ `xin chào thế giới` và hypothesis là `xin chào thế`. Có một deletion, nên WER là $1/4=25\%$.

### Character Error Rate

Với ngôn ngữ hoặc tác vụ không có ranh giới từ ổn định, Character Error Rate (CER) có thể hữu ích:

$$
\mathrm{CER}=\frac{S_c+D_c+I_c}{N_c},
$$

trong đó các đại lượng được tính trên ký tự theo quy tắc normalization đã định. Với tiếng Việt, phải thống nhất Unicode normalization, dấu thanh, khoảng trắng và cách xử lý ký tự có dấu.

Tiếng Việt dùng khoảng trắng để tách âm tiết, nên WER tính bằng cách split whitespace không nhất thiết tương đương đánh giá theo từ đã word-segment. Khi báo WER, cần ghi rõ tokenizer/word segmenter và quy tắc chuẩn hóa.

### Không chỉ báo WER tổng

Nên phân tích:

- WER/CER theo speaker, accent, miền nội dung và điều kiện nhiễu.
- Substitution/deletion/insertion rates riêng.
- Từ hiếm, tên riêng, số, địa chỉ và thuật ngữ.
- Utterance ngắn/dài và speech rate.
- Streaming delay so với vị trí từ được nói.
- Tỷ lệ transcript bị sửa sau khi đã hiển thị partial.

Một mô hình có WER tổng tốt nhưng deletion cao ở cuối câu hoặc tên riêng có thể không phù hợp ứng dụng cụ thể.

### Streaming metrics

Các metric vận hành quan trọng:

- **Time to first partial:** thời gian từ lúc bắt đầu nhận audio đến partial transcript đầu tiên.
- **Emission latency:** chênh lệch giữa thời điểm từ được nói và lúc token tương ứng được phát/commit.
- **Endpoint latency:** thời gian từ lúc người nói kết thúc tới khi hệ thống chốt transcript.
- **Real-time factor (RTF):** thời gian xử lý chia cho thời lượng audio; RTF nhỏ hơn 1 nghĩa là xử lý nhanh hơn thời gian thực theo phép đo đó.
- **Throughput:** số giây audio xử lý mỗi giây wall-clock hoặc số stream đồng thời.
- **Memory:** peak memory theo stream, batch và context.

WER không phản ánh latency; RTF thấp cũng không đảm bảo partial transcript xuất hiện sớm nếu chunking hoặc endpointing chờ lâu.

### Đo emission delay

Nếu có reference word timestamps, có thể tính delay của từ $i$:

$$
d_i=t^{\mathrm{emit}}_i-t^{\mathrm{ref-end}}_i.
$$

Giá trị dương nghĩa là token được phát sau khi từ kết thúc theo timestamp tham chiếu; giá trị âm có thể xảy ra khi mô hình phát token trước mốc kết thúc từ. Timestamp reference và token-to-word mapping phải được định nghĩa nhất quán. Báo median, p90/p95 và phân bố delay thay vì chỉ một trung bình.

### Thiết kế benchmark streaming

Một benchmark hữu ích cần:

1. Dùng cùng audio, transcript normalization và split cho mọi mô hình.
2. Chạy trên phần cứng mục tiêu với cùng concurrency/batch policy.
3. Ghi chunk size, look-ahead, feature window và endpointing threshold.
4. Đo time-to-first-partial, emission delay, endpoint latency và RTF riêng.
5. Đo WER/CER của transcript cuối và partial transcript theo thời điểm.
6. Ghi beam width, max symbols per frame, LM fusion và contextual biasing.
7. Báo peak memory và throughput khi có nhiều stream đồng thời.

## 12. Case study: nhận dạng lệnh tiếng Việt theo luồng

Giả sử một thiết bị điều khiển bằng giọng nói cần nhận dạng các câu lệnh tiếng Việt như:

> Mở đèn phòng khách.

> Tăng âm lượng lên hai mức.

Thiết bị phải hiển thị partial transcript nhanh và thực thi lệnh sau khi xác định người nói đã kết thúc.

### Pipeline đề xuất

1. Nhận waveform liên tục từ microphone, chuẩn hóa sample rate và channel.
2. Tạo log-Mel features theo frame shift cố định, giữ waveform buffer qua ranh giới chunk.
3. Dùng Conformer encoder streaming với right-context giới hạn và KV cache.
4. Dùng prediction network một chiều để lưu prefix token.
5. Joint network phát token hoặc blank; greedy decoding cho chế độ latency thấp.
6. Hiển thị partial transcript; chỉ gửi câu lệnh tới bộ thực thi sau endpointing và kiểm tra intent.

### Quy tắc đánh giá

- Train/validation/test chia theo người nói hoặc session để đo khả năng tổng quát hóa sang giọng nói mới.
- Báo WER/CER với normalization tiếng Việt đã định nghĩa.
- Báo recall chính xác các slot quan trọng như thiết bị, phòng và mức âm lượng.
- Đo time-to-first-partial, endpoint latency và emission delay.
- Kiểm tra tiếng ồn, khoảng cách microphone, giọng địa phương và tốc độ nói.

### Ví dụ phân tích lỗi

| Reference | Hypothesis | Loại lỗi | Hệ quả |
| --- | --- | --- | --- |
| Mở đèn phòng khách | Mở đèn phòng | Deletion | Thiếu vị trí cần điều khiển |
| Tăng âm lượng hai mức | Tăng âm lượng ba mức | Substitution | Thực thi sai giá trị |
| Tắt quạt | Tắt quạt quạt | Insertion | Câu bị lặp token |

Không phải mọi lỗi WER có mức độ tác động như nhau. Với lệnh điều khiển, cần đánh giá thêm exact match của intent/slot hoặc tỷ lệ thực thi đúng; một lỗi ở số lượng hoặc tên thiết bị có thể nghiêm trọng hơn một lỗi dấu câu.

### Đánh đổi chunk size

Thử nghiệm có thể so sánh chunk 160 ms, 320 ms và 640 ms với cùng encoder/look-ahead policy. Chunk nhỏ có thể giảm thời gian chờ nhưng tăng số lần gọi kernel và overhead. Chunk lớn có thể cải thiện throughput nhưng làm partial transcript xuất hiện muộn hơn. Chỉ chọn cấu hình sau khi đo cả WER, latency và tài nguyên trên thiết bị đích.

## 13. Các lỗi thường gặp

1. **Nhầm blank với silence:** blank là transition của mô hình, không phải nhãn cho khoảng lặng và không tự xác định endpoint.
2. **Cho target transcript chứa blank:** blank chỉ thuộc alignment vocabulary, không phải token văn bản gold.
3. **Sai blank ID:** output head, loss và decoder dùng các blank indices khác nhau.
4. **Lệch target shift:** prediction network nhận token tương lai hoặc sai prefix.
5. **Sai input length sau subsampling:** RNNT loss nhận số feature frames ban đầu thay vì số encoder steps thực tế.
6. **Reset encoder state ở mỗi chunk:** mất ngữ cảnh âm học và có thể gây lỗi tại ranh giới chunk.
7. **Reset prediction state ở mỗi chunk:** mô hình mất lịch sử token đã phát.
8. **Xử lý overlap hai lần:** frame hoặc output vùng overlap bị lặp trong transcript.
9. **Dùng BLSTM/full attention nhưng tuyên bố streaming:** encoder vẫn đọc âm thanh tương lai ngoài look-ahead đã công bố.
10. **Bỏ qua look-ahead của STFT:** feature extractor đã tạo latency nhưng benchmark không tính.
11. **Chunk quá lớn:** partial output đến muộn dù RTF tổng vẫn tốt.
12. **Chunk quá nhỏ:** overhead kernel và quản lý state có thể làm throughput giảm.
13. **Không giới hạn symbols per frame:** decoder có thể lặp non-blank quá lâu hoặc mắc vòng lặp khi blank không được chọn.
14. **Giới hạn symbols quá thấp:** token cần thiết bị ép sang frame kế tiếp hoặc bị bỏ qua tùy implementation.
15. **Beam width chỉ chọn theo WER:** latency và memory có thể vượt giới hạn sản phẩm.
16. **LM fusion quá mạnh:** decoder sửa âm thanh theo câu quen thuộc và làm sai tên riêng/số.
17. **Audio-text mismatch:** transcript thiếu từ hoặc sai normalization làm alignment target không còn khớp.
18. **Chỉ theo dõi training loss:** blank dominance có thể khiến mô hình phát quá ít token; cần xem deletion và output length ratio.
19. **Chia dữ liệu theo utterance ngẫu nhiên:** cùng speaker/session hoặc câu lặp có thể xuất hiện ở nhiều split.
20. **WER không thống nhất normalization:** so sánh không công bằng nếu cách viết số, dấu câu hoặc word segmentation khác nhau.
21. **Chỉ báo cáo RTF:** RTF thấp không đồng nghĩa first partial hoặc endpoint latency thấp.
22. **Không đánh giá partial revisions:** transcript cuối đúng nhưng giao diện có thể hiển thị nhiều từ sai trước khi sửa.

## 14. Bài tập tự luyện

### Bài A — Phân biệt blank và token

Một decoder tại encoder frame hiện tại phát ra lần lượt token “xin”, token “chào”, rồi blank. Hãy mô tả trạng thái nào thay đổi sau mỗi transition và vì sao cả hai token có thể được phát ra tại cùng frame.

### Bài B — Vai trò ba mạng

Một RNN-T có encoder tốt nhưng prediction network rất yếu. Nêu loại thông tin mô hình còn thiếu và tác động có thể xuất hiện trong transcript. Nếu prediction network quá mạnh thì rủi ro gì xảy ra?

### Bài C — Alignment marginalization

Vì sao RNN-T tính tổng xác suất của nhiều alignment path tương thích với cùng transcript thay vì chọn một frame cố định cho mỗi token? Liên hệ với tốc độ nói và subsampling.

### Bài D — WER

Reference là “mở đèn phòng khách” (4 từ). Hypothesis là “mở đèn phòng” (3 từ). Giả sử phép sửa tối thiểu là một deletion. Tính WER.

### Bài E — Streaming state

Một hệ thống nhận audio thành chunk 320 ms. Sau mỗi chunk, nhóm reset encoder hidden state và prediction network state. Hãy giải thích hai lỗi có thể xảy ra và đề xuất cách sửa.

### Bài F — Latency

Một pipeline có feature look-ahead 20 ms, chunk wait 160 ms, encoder compute 25 ms và decode 15 ms. Bỏ qua overlap giữa các stage, ước lượng latency partial tối thiểu theo phép cộng đơn giản. Vì sao con số thực tế có thể khác?

### Bài G — Chọn kiến trúc

Ứng dụng A là ghi âm cuộc họp, chỉ cần transcript sau khi kết thúc file. Ứng dụng B là điều khiển thiết bị bằng giọng nói và cần phản hồi khi người dùng đang nói. So sánh lựa chọn offline attention encoder-decoder, CTC và RNN-T cho hai ứng dụng.

### Đáp án tự đối chiếu

**A.** Khi phát “xin”, transcript được nối thêm token và prediction network cập nhật prefix state; encoder frame chưa đổi. Khi phát “chào”, prediction state lại cập nhật nhưng vẫn ở cùng frame. Khi phát blank, transcript và prediction state giữ nguyên, encoder tiến sang frame kế tiếp. Cơ chế label transition không tăng thời gian cho phép nhiều token được phát tại cùng frame.

**B.** Prediction network yếu khiến mô hình ít tận dụng phụ thuộc giữa token, có thể khó xử lý chuỗi token hợp lý và prefix dài. Nếu prediction network quá mạnh, prior ngôn ngữ có thể lấn át bằng chứng âm thanh, gây hallucination/substitution ở từ hiếm hoặc tên riêng. Cần đánh giá bằng acoustic conditions khác nhau và kiểm tra external LM/context biasing.

**C.** Cùng một token có thể được căn chỉnh với nhiều vị trí frame tùy tốc độ nói, độ dài âm và subsampling. Cộng xác suất nhiều path cho phép mô hình học alignment linh hoạt mà không cần một timestamp cứng cho từng token.

**D.** $S=0$, $D=1$, $I=0$, $N=4$, nên WER $=1/4=25\%$.

**E.** Reset encoder state làm mất ngữ cảnh âm học ở chunk trước, gây lỗi tại biên hoặc nhận dạng kém khi âm kéo dài qua chunk. Reset prediction state làm mất prefix transcript, khiến dự đoán token tiếp theo không còn điều kiện hóa trên các token đã phát. Cần giữ hidden/cell state hoặc KV cache của encoder, prediction state, decoder hypotheses và waveform/feature buffer qua các chunk.

**F.** Latency đơn giản xấp xỉ $20+160+25+15=220$ ms. Số thực tế có thể khác vì các stage chạy chồng lấp, timestamp frame, scheduling, buffer audio, queueing, network transport và endpointing.

**G.** Với A, offline attention encoder-decoder có thể tận dụng toàn bộ utterance và ưu tiên WER cuối; CTC là baseline gọn, còn RNN-T vẫn dùng được nếu cần. Với B, RNN-T streaming hoặc CTC với encoder causal/chunkwise là ứng viên phù hợp; attention encoder-decoder chỉ phù hợp nếu có biến thể monotonic/chunkwise và latency được kiểm soát. Cần đo WER cùng partial latency, endpoint latency và throughput.

## 15. Checklist triển khai transducer streaming

- [ ] Cố định sample rate, channel, feature extraction và frame timestamp.
- [ ] Tính look-ahead của STFT/windowing vào latency budget.
- [ ] Ghi feature frame rate và encoder subsampling factor.
- [ ] Cố định tokenizer, text normalization, vocabulary và blank ID.
- [ ] Kiểm tra target transcript không chứa blank.
- [ ] Xác minh prediction network nhận đúng shifted prefix.
- [ ] Xác minh input lengths là encoder lengths sau subsampling.
- [ ] Kiểm tra RNNT loss trên một batch nhỏ với shape/blank convention đúng.
- [ ] Theo dõi blank posterior, output/reference length ratio và deletion rate.
- [ ] Duy trì encoder, prediction, decoder và feature states qua chunk.
- [ ] Ghi chunk size, right-context/look-ahead và overlap policy.
- [ ] Đảm bảo frame overlap không tạo output lặp.
- [ ] Cấu hình max symbols per frame và beam width.
- [ ] Nếu dùng LM fusion/context biasing, tune trên validation và kiểm tra false insertions.
- [ ] Chia dữ liệu theo speaker/session/source phù hợp mục tiêu đánh giá.
- [ ] Báo WER/CER, normalization, substitution/deletion/insertion và per-domain results.
- [ ] Đo time-to-first-partial, emission delay, endpoint latency, RTF, throughput và memory.
- [ ] Đánh giá transcript partial và tỷ lệ revision, không chỉ transcript cuối.
- [ ] Benchmark trên phần cứng, concurrency và điều kiện âm thanh mục tiêu.

**Kết luận:** RNN-T kết hợp encoder âm thanh, prediction network và joint network để dự đoán blank hoặc token tiếp theo trên một alignment lattice đơn điệu. Việc marginalize nhiều alignment giúp học căn chỉnh linh hoạt giữa frame và transcript; khả năng phát nhiều token tại cùng encoder step giúp mô hình phù hợp với nhận dạng streaming. Tuy nhiên, streaming đòi hỏi toàn bộ pipeline—feature extraction, encoder, prediction state, decoder và endpointing—đều quản lý đúng ngữ cảnh và look-ahead. Trong **AI_DEEP_LEARNING**, cần đánh giá transducer đồng thời bằng WER/CER, latency, RTF, throughput và độ ổn định partial transcript trước khi triển khai.
