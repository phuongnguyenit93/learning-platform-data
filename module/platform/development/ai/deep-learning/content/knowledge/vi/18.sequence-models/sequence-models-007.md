# Thiết kế many-to-one, one-to-many và many-to-many

Mô hình tuần tự nhận dữ liệu có thứ tự theo thời gian hoặc vị trí: từ trong câu, frame trong video, mẫu âm thanh, bước cảm biến hoặc sự kiện trong một chuỗi. Khi thiết kế mô hình, câu hỏi đầu tiên là **mỗi chuỗi đầu vào cần tạo ra bao nhiêu đầu ra, và các đầu ra có căn chỉnh với từng bước đầu vào hay không?**

Ba kiểu ánh xạ thường gặp là:

- **Many-to-one:** nhiều bước đầu vào tạo một đầu ra, ví dụ phân loại cảm xúc của cả câu hoặc dự đoán trạng thái máy từ một cửa sổ cảm biến.
- **One-to-many:** một đầu vào hoặc một biểu diễn ngữ cảnh tạo ra một chuỗi đầu ra, ví dụ sinh mô tả ảnh, tạo chuỗi âm thanh hoặc dự báo nhiều bước tương lai.
- **Many-to-many:** một chuỗi đầu vào tạo một chuỗi đầu ra. Đầu ra có thể căn chỉnh từng bước với đầu vào, như gán nhãn từ loại, hoặc không căn chỉnh, như dịch máy và nhận dạng tiếng nói.

Phân loại này mô tả **cấu trúc ánh xạ dữ liệu**, không phải tên của một kiến trúc cụ thể. RNN, LSTM, GRU, Temporal CNN và Transformer đều có thể được dùng cho nhiều kiểu ánh xạ nếu tổ chức encoder, decoder, mask và loss phù hợp.

Bài học thuộc chương **Mạng tuần tự** trong module **AI_DEEP_LEARNING**, nơi người học thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện bài toán many-to-one, one-to-many, many-to-many aligned và many-to-many unaligned.
2. Xác định đơn vị thời gian, độ dài input/output và quan hệ căn chỉnh giữa chúng.
3. Chọn cách tổ chức encoder, decoder, pooling và trạng thái ẩn cho từng kiểu ánh xạ.
4. Giải thích vai trò của RNN, LSTM, GRU, bidirectional RNN và Transformer.
5. Thiết kế tensor shape, padding, attention mask và loss mask cho chuỗi có độ dài khác nhau.
6. Dùng teacher forcing khi huấn luyện decoder tự hồi quy và hiểu exposure bias khi suy luận.
7. Phân biệt token-level loss, sequence loss và CTC loss.
8. Chọn metric phù hợp cho phân loại chuỗi, gán nhãn, sinh văn bản, nhận dạng tiếng nói và dự báo.
9. Viết ví dụ PyTorch và TensorFlow/Keras cho các kiểu ánh xạ.
10. Thiết kế đánh giá tránh leakage theo người nói, người dùng, thiết bị, phiên ghi nhận hoặc thời gian.

## 2. Biểu diễn chuỗi và ký hiệu

Một chuỗi đầu vào có thể viết:

\[
X=(x_1,x_2,\ldots,x_T)
\]

trong đó \(T\) là số bước và mỗi \(x_t\) có thể là:

- Token ID hoặc embedding của từ;
- Vector đặc trưng âm thanh tại frame \(t\);
- Vector cảm biến ở thời điểm \(t\);
- Feature map của frame video;
- Biểu diễn sự kiện trong một đồ thị động.

Đầu ra có thể là:

\[
Y=(y_1,y_2,\ldots,y_U)
\]

với độ dài \(U\). Không nhất thiết \(T=U\). Mỗi \(y_u\) có thể là class ID, token, vector hồi quy hoặc một phân phối xác suất.

### 2.1. Kích thước tensor thường gặp

Với batch gồm nhiều chuỗi:

\[
X\in\mathbb R^{B\times T\times F}
\]

theo quy ước batch-first, trong đó:

- \(B\): batch size;
- \(T\): số bước thời gian;
- \(F\): số đặc trưng ở mỗi bước.

Với token ID, tensor thường có shape \((B,T)\), sau embedding thành \((B,T,D)\). Đầu ra phân loại theo bước thường có logits \((B,T,C)\); phân loại cả chuỗi có logits \((B,C)\).

### 2.2. Độ dài biến đổi

Các câu, đoạn âm thanh và chuỗi cảm biến thường có độ dài khác nhau. Khi ghép batch, ta thường padding các chuỗi ngắn đến độ dài chung \(T_{\max}\). Cần lưu độ dài thật hoặc mask để mô hình và loss không coi padding là dữ liệu thật.

Ví dụ:

- Chuỗi A: [a, b, c, d]
- Chuỗi B: [a, b]
- Sau padding: [a, b, PAD, PAD]

PAD chỉ là ký hiệu bổ sung để tạo tensor đều; nó không phải một quan sát mới.

## 3. Bản đồ ba kiểu ánh xạ

Gọi \(X\) là chuỗi input và \(Y\) là output:

| Kiểu | Ánh xạ | Độ dài output | Ví dụ |
|---|---|---:|---|
| Many-to-one | \(x_{1:T}\rightarrow y\) | 1 | Phân loại cảm xúc câu, phân loại hoạt động |
| One-to-many | \(x\rightarrow y_{1:U}\) | U | Mô tả ảnh, sinh chuỗi, dự báo nhiều bước |
| Many-to-many aligned | \(x_{1:T}\rightarrow y_{1:T}\) | Thường T | POS tagging, NER, dự đoán nhãn từng frame |
| Many-to-many unaligned | \(x_{1:T}\rightarrow y_{1:U}\) | U, có thể khác T | Dịch máy, ASR, tóm tắt |

Tên many-to-many đôi khi được dùng cho cả hai loại cuối. Vì vậy, khi mô tả một bài toán, hãy ghi rõ **đầu ra có căn chỉnh theo từng bước input hay không**.

## 4. Many-to-one: nhiều bước vào, một dự đoán ra

### 4.1. Bản chất

Many-to-one tổng hợp thông tin từ toàn chuỗi thành một vector đại diện rồi dùng vector đó để dự đoán một nhãn hoặc giá trị:

\[
h=f_\theta(x_1,\ldots,x_T),\qquad
\hat y=g_\phi(h).
\]

Ví dụ:

- Phân loại cảm xúc tích cực/tiêu cực của một câu;
- Dự đoán người dùng có rời dịch vụ trong 30 ngày tới từ lịch sử sự kiện;
- Phân loại trạng thái bất thường của máy từ cửa sổ cảm biến;
- Dự đoán chất lượng một đoạn âm thanh;
- Phân loại một video bằng chuỗi feature frame.

### 4.2. Dùng trạng thái cuối của RNN

Với RNN/GRU/LSTM một chiều, trạng thái ẩn cuối có thể tóm tắt chuỗi:

\[
h_t=\operatorname{RNN}(x_t,h_{t-1}),\qquad
\hat y=g(h_T).
\]

Trong GRU/LSTM, trạng thái cuối có thể giữ thông tin qua nhiều bước. Tuy nhiên, với chuỗi dài, trạng thái cuối có thể khó bảo toàn mọi thông tin quan trọng; attention hoặc pooling trên toàn bộ hidden states có thể hữu ích hơn.

### 4.3. Pooling trên các bước

Nếu encoder trả hidden states:

\[
H=(h_1,\ldots,h_T),
\]

ta có thể dùng:

- Last-state pooling: lấy \(h_T\);
- Mean pooling: trung bình hidden states hợp lệ;
- Max pooling: lấy max theo từng chiều;
- Attention pooling: học trọng số quan trọng của từng bước.

Mean pooling cần loại padding. Với attention pooling, mask phải ngăn các bước PAD nhận trọng số.

### 4.4. Bidirectional encoder

Bidirectional RNN chạy một chiều từ đầu đến cuối và một chiều từ cuối về đầu, sau đó kết hợp hai biểu diễn:

\[
h_t=[\overrightarrow h_t;\overleftarrow h_t].
\]

Điều này hữu ích cho phân loại toàn câu hoặc gán nhãn offline vì mô hình được nhìn cả ngữ cảnh trước và sau. Nó không phù hợp trực tiếp cho dự đoán online nhân quả tại thời điểm \(t\), nếu chiều ngược sử dụng các bước tương lai chưa xuất hiện.

### 4.5. Chọn đầu ra

- Phân loại nhị phân: một logit và Binary Cross Entropy with logits, hoặc hai logits với Cross Entropy.
- Phân loại nhiều lớp: \(C\) logits và Cross Entropy.
- Multi-label: \(C\) logits độc lập và BCEWithLogits.
- Hồi quy: một hoặc nhiều giá trị liên tục với MAE/MSE/Huber tùy mục tiêu.

## 5. One-to-many: một ngữ cảnh tạo chuỗi đầu ra

### 5.1. Bản chất

One-to-many nhận một vector hoặc một biểu diễn nguồn rồi sinh nhiều bước:

\[
c\rightarrow(y_1,y_2,\ldots,y_U).
\]

Ví dụ:

- Image captioning: ảnh → chuỗi từ;
- Sinh mô tả một sự kiện → câu;
- Dự báo nhiều bước: lịch sử đã mã hóa → các giá trị tương lai;
- Sinh âm thanh hoặc chuỗi hành động từ điều kiện ban đầu.

Trong image captioning, CNN hoặc Vision Transformer mã hóa ảnh thành vector/feature map \(c\), decoder ngôn ngữ sinh token từng bước.

### 5.2. Decoder tự hồi quy

Một decoder autoregressive dự đoán token kế tiếp dựa trên ngữ cảnh và các token đã sinh:

\[
p(Y\mid c)
=\prod_{u=1}^{U}p(y_u\mid y_{<u},c).
\]

Ở bước \(u\), decoder nhận embedding của token trước đó và trạng thái ẩn, rồi tạo phân phối xác suất cho token tiếp theo. Quá trình dừng khi sinh EOS hoặc đạt giới hạn độ dài.

### 5.3. Điều kiện hóa decoder

Có một số cách đưa vector ngữ cảnh vào decoder:

- Dùng \(c\) để khởi tạo hidden state;
- Nối \(c\) vào input ở mỗi bước;
- Dùng attention để decoder truy cập một tập feature nguồn;
- Dùng cross-attention trong Transformer decoder.

Với nguồn là ảnh hoặc feature nhiều vùng, attention thường giữ thông tin không gian tốt hơn việc nén toàn ảnh vào một vector duy nhất.

### 5.4. Dự báo nhiều bước

Trong dự báo chuỗi thời gian, một encoder có thể mã hóa lịch sử \(x_{1:T}\) thành trạng thái \(c\), rồi decoder sinh:

\[
\hat y_{T+1},\hat y_{T+2},\ldots,\hat y_{T+U}.
\]

Nếu dự báo nhiều biến, mỗi bước output là vector. Cần xác định dự báo direct (các horizon cùng được dự đoán) hay autoregressive (đưa dự báo trước vào để dự đoán bước sau). Hai cách có lỗi tích lũy và chi phí suy luận khác nhau.

## 6. Many-to-many aligned: một nhãn cho mỗi bước

### 6.1. Bản chất

Trong many-to-many aligned, mỗi bước input có một target tương ứng:

\[
x_t\leftrightarrow y_t,\qquad t=1,\ldots,T.
\]

Ví dụ:

- Gán nhãn từ loại (POS tagging);
- Named Entity Recognition (NER);
- Phân loại từng frame video;
- Phát hiện trạng thái hoạt động ở mỗi thời điểm;
- Dự đoán tín hiệu cảm biến tại cùng thời điểm từ ngữ cảnh.

Encoder tạo hidden states \(h_1,\ldots,h_T\), và một head dùng chung trên từng bước:

\[
\hat y_t=g(h_t).
\]

### 6.2. Vì sao cần ngữ cảnh hai chiều?

Trong NER, từ “Apple” có thể là tên công ty hoặc tên quả tùy từ xung quanh. Biểu diễn tại vị trí đó có lợi khi biết cả ngữ cảnh trái và phải. BiLSTM hoặc bidirectional Transformer encoder có thể dùng trong thiết lập offline.

Nếu hệ thống cần dự đoán trực tuyến mà không nhìn tương lai, dùng causal RNN/Transformer hoặc cửa sổ chỉ chứa quá khứ.

### 6.3. Loss theo từng bước

Với class target \(y_t\), loss thường là tổng/trung bình cross-entropy trên các bước hợp lệ:

\[
L
=-\frac1{|\mathcal V|}
\sum_{(b,t)\in\mathcal V}
\log p_\theta(y_{b,t}\mid X_b),
\]

trong đó \(\mathcal V\) chỉ gồm các vị trí không phải padding hoặc ignore label.

Không được tính loss trên PAD như thể đó là một class bình thường; nếu không, mô hình có thể học dự đoán PAD thay vì nhãn thật.

## 7. Many-to-many unaligned: chuỗi vào, chuỗi ra khác độ dài

### 7.1. Bản chất

Ở dạng này, input và output có độ dài khác nhau và không có quan hệ một-một giữa các bước:

\[
x_{1:T}\rightarrow y_{1:U},\qquad T\ne U\ \text{có thể xảy ra}.
\]

Ví dụ:

- Dịch một câu 12 token thành câu 9 token;
- Chuyển âm thanh nhiều frame thành transcript ngắn hơn;
- Tóm tắt một tài liệu dài thành một đoạn ngắn;
- Chuyển chuỗi sự kiện thành mô tả ngôn ngữ.

### 7.2. Encoder-decoder

Kiến trúc seq2seq tiêu chuẩn gồm:

1. Encoder đọc chuỗi nguồn và tạo hidden states.
2. Decoder sinh chuỗi đích.
3. Attention/cross-attention cho decoder truy cập thông tin nguồn.
4. EOS báo kết thúc chuỗi.

~~~mermaid
flowchart LR
    X["Input tokens x1...xT"] --> ENC["Encoder"]
    ENC --> MEM["Encoder states / memory"]
    MEM --> ATT["Attention / cross-attention"]
    BOS["BOS"] --> DEC["Autoregressive decoder"]
    PREV["Token trước đó"] --> DEC
    ATT --> DEC
    DEC --> Y["y1, y2, ... yU, EOS"]
~~~

### 7.3. Attention

Attention cho phép decoder tập trung vào các vị trí encoder phù hợp với bước sinh hiện tại:

\[
\operatorname{Attention}(Q,K,V)
=\operatorname{softmax}\left(\frac{QK^\top}{\sqrt{d_k}}\right)V.
\]

Trong seq2seq, query thường đến từ decoder; key/value đến từ encoder. Attention mask cần loại các vị trí padding ở nguồn. Với decoder tự hồi quy, causal mask ngăn truy cập token tương lai trong chuỗi đích.

### 7.4. RNN seq2seq và Transformer

- RNN encoder-decoder xử lý tuần tự, có thể phù hợp chuỗi vừa/ngắn hoặc dữ liệu streaming.
- Transformer encoder-decoder xử lý song song các vị trí trong lúc training (với causal mask cho decoder), hỗ trợ quan hệ xa tốt nhưng có chi phí attention theo độ dài chuỗi.
- Transformer decoder-only có thể sinh chuỗi theo điều kiện bằng cách nối prompt/context vào prefix.
- Encoder-only thường phù hợp biểu diễn/phân loại hoặc gán nhãn hơn là sinh chuỗi tự hồi quy trực tiếp.

## 8. Bốn sơ đồ kiến trúc điển hình

~~~mermaid
flowchart TB
    subgraph M1["Many-to-one"]
      A1["x1, x2, ..., xT"] --> E1["Sequence encoder"]
      E1 --> P1["Pooling / final state"]
      P1 --> O1["One label or value"]
    end
    subgraph M2["One-to-many"]
      A2["One input / context"] --> C2["Encoder"]
      C2 --> D2["Autoregressive decoder"]
      D2 --> O2["y1, y2, ..., yU"]
    end
    subgraph M3["Many-to-many aligned"]
      A3["x1, x2, ..., xT"] --> E3["Sequence encoder"]
      E3 --> O3["y1, y2, ..., yT"]
    end
    subgraph M4["Many-to-many unaligned"]
      A4["x1, x2, ..., xT"] --> E4["Encoder"]
      E4 --> D4["Decoder + attention"]
      D4 --> O4["y1, y2, ..., yU"]
    end
~~~

Sơ đồ mô tả cấu trúc logic, không bắt buộc mỗi bài toán phải dùng đúng một loại cell hay một lớp duy nhất.

## 9. RNN, LSTM, GRU và Transformer trong các kiểu ánh xạ

### 9.1. RNN cơ bản

RNN cập nhật trạng thái:

\[
h_t=\tanh(W_xx_t+W_hh_{t-1}+b).
\]

RNN có cấu trúc đơn giản nhưng khó học phụ thuộc dài do vanishing/exploding gradients. Gradient clipping, khởi tạo phù hợp và chuỗi ngắn có thể giúp, nhưng LSTM/GRU thường là lựa chọn thực tế tốt hơn cho nhiều chuỗi dài vừa.

### 9.2. LSTM và GRU

LSTM dùng cell state và các gate để điều tiết thông tin; GRU kết hợp một số gate để có cấu trúc gọn hơn. Cả hai có thể:

- Lấy hidden state cuối cho many-to-one;
- Dùng encoder-decoder cho one-to-many/seq2seq;
- Trả hidden state ở mọi bước cho many-to-many aligned.

### 9.3. Transformer

Transformer thay recurrence bằng self-attention và feed-forward blocks. Mask quyết định vị trí nào được phép tham gia attention:

- Encoder bidirectional: nhìn các token nguồn ở cả hai hướng;
- Decoder causal: chỉ nhìn token hiện tại và quá khứ;
- Cross-attention: decoder nhìn encoder memory;
- Padding mask: bỏ các vị trí PAD.

Transformer không tự xác định kiểu ánh xạ. Cách tổ chức head, mask, decoder và loss mới quyết định nó là many-to-one, one-to-many hay many-to-many.

### 9.4. Chọn kiến trúc theo nhiệm vụ

| Nhiệm vụ | Cấu hình có thể dùng | Điểm cần lưu ý |
|---|---|---|
| Phân loại chuỗi | GRU/LSTM + pooling; Transformer encoder + pooling/[CLS] | Tóm tắt chuỗi, mask padding |
| Sinh chuỗi từ vector | Decoder GRU/LSTM hoặc Transformer decoder | BOS/EOS, autoregressive generation |
| Gán nhãn từng bước | BiGRU/BiLSTM; Transformer encoder | Alignment, ignore PAD, causal hay bidirectional |
| Dịch máy/tóm tắt | Encoder-decoder với attention hoặc Transformer | Input/output length khác nhau, teacher forcing |
| ASR | Encoder + CTC hoặc attention decoder | Alignment frame-token, WER/CER |
| Forecast nhiều horizon | Direct multi-output head hoặc autoregressive decoder | Horizon, lỗi tích lũy, temporal split |

## 10. Padding, mask và độ dài chuỗi

### 10.1. Padding không phải dữ liệu

Khi batch chuỗi có độ dài khác nhau, PAD được thêm để tensor có shape đồng nhất. Nếu không mask, mô hình có thể học từ padding hoặc loss bị tính trên các vị trí không có target.

Cần phân biệt ba khái niệm:

- **Padding:** thêm phần tử giả để tạo tensor đều.
- **Attention mask:** ngăn attention nhìn vào vị trí PAD hoặc tương lai.
- **Loss mask:** loại các vị trí không hợp lệ khỏi phép tính loss/metric.

Một bài toán có thể cần cả ba mask với ý nghĩa khác nhau.

### 10.2. PyTorch packed sequences

Với RNN PyTorch, có thể dùng pack_padded_sequence để encoder chỉ xử lý phần tử hợp lệ. Cần truyền đúng lengths và lưu ý lengths thường phải ở CPU khi dùng API này. Khi dùng bidirectional RNN, phải lấy và ghép hidden state của cả hai hướng đúng cách.

### 10.3. Attention mask trong Transformer

Padding mask thường có shape phụ thuộc API, ví dụ \((B,T)\) hoặc \((B,1,1,T)\). Boolean convention có thể khác giữa các API: có API True nghĩa là vị trí bị che, API khác dùng 1 để giữ. Đọc documentation và kiểm tra một ví dụ nhỏ thay vì giả định quy ước.

### 10.4. Mask cho loss

Với target token có PAD ID, có thể dùng ignore_index trong CrossEntropyLoss của PyTorch. Với Keras, dùng sample_weight hoặc custom loss để bỏ các bước không hợp lệ. Khi tính accuracy/F1, cũng phải áp dụng cùng mask.

## 11. Teacher forcing và autoregressive inference

### 11.1. Teacher forcing

Khi huấn luyện decoder sinh chuỗi, target trước đó được đưa làm input ở bước kế tiếp:

\[
\text{decoder input}=(\mathrm{BOS},y_1,\ldots,y_{U-1}),
\]

\[
\text{target}=(y_1,y_2,\ldots,y_U).
\]

Như vậy, logits ở vị trí \(u\) học dự đoán \(y_u\) từ prefix đúng. Với Transformer decoder, toàn bộ chuỗi shifted có thể được đưa vào song song trong training nhờ causal mask.

### 11.2. Inference tự hồi quy

Khi suy luận, không có target đúng để đưa vào. Mô hình dùng token đã dự đoán:

1. Bắt đầu với BOS;
2. Dự đoán phân phối token kế tiếp;
3. Chọn token bằng greedy, sampling hoặc beam search;
4. Nối token vừa chọn vào prefix;
5. Lặp đến EOS hoặc max length.

### 11.3. Exposure bias

Trong training, decoder thường nhìn prefix đúng; trong inference, nó nhìn prefix do chính mô hình sinh ra. Một lỗi sớm có thể làm các bước sau lệch khỏi phân phối đã gặp trong training. Đây là exposure bias.

Có thể khảo sát scheduled sampling hoặc các objective sequence-level, nhưng chúng có trade-off và không phải lúc nào cũng cải thiện. Cần đánh giá bằng quy trình sinh thực tế, không chỉ token accuracy trong teacher forcing.

### 11.4. Greedy và beam search

- Greedy chọn token có xác suất cao nhất tại mỗi bước; đơn giản, nhanh nhưng không tối ưu toàn chuỗi.
- Beam search giữ nhiều prefix có score cao; có thể tăng chất lượng nhưng tốn compute và dễ ưu tiên chuỗi ngắn/dài tùy score.
- Sampling phù hợp sinh đa dạng, nhưng kết quả phụ thuộc temperature/top-k/top-p và random seed.

Ghi rõ decoding strategy khi báo metric sinh chuỗi.

## 12. Loss theo kiểu ánh xạ

| Kiểu | Loss thường dùng | Target |
|---|---|---|
| Many-to-one classification | Cross-entropy, BCEWithLogits | Một nhãn/chuỗi |
| Many-to-one regression | MAE, MSE, Huber | Một vector giá trị |
| One-to-many token generation | Token cross-entropy | Chuỗi token dịch phải |
| Many-to-many aligned | Token/frame-wise CE hoặc BCE | Nhãn từng bước |
| Many-to-many unaligned | Seq2seq CE, CTC, sequence-level objectives | Chuỗi đích có thể khác độ dài |

### 12.1. Token cross-entropy

Với decoder, loss token:

\[
L_{\mathrm{seq}}
=-\sum_{u=1}^{U}
\log p_\theta(y_u\mid y_{<u},X).
\]

Trong thực tế thường chia cho số token hợp lệ để so sánh giữa batch có độ dài khác nhau. PAD và ignore token không được tính vào loss.

### 12.2. CTC loss

Connectionist Temporal Classification (CTC) phù hợp khi input có nhiều frame nhưng không có alignment frame-token tường minh. CTC định nghĩa nhiều alignment có thể dẫn tới cùng một output sequence thông qua blank và phép collapse lặp.

\[
L_{\mathrm{CTC}}=-\log\sum_{\pi\in\mathcal B^{-1}(Y)}
p(\pi\mid X),
\]

trong đó \(\pi\) là một alignment trên frame, \(\mathcal B\) là phép collapse blank và các nhãn lặp. CTC thường dùng trong ASR và một số bài toán nhận dạng chuỗi.

CTC không giống token CE teacher-forced: nó marginalize trên nhiều alignment hợp lệ. Cần bảo đảm độ dài input đủ để biểu diễn target và cấu hình blank ID đúng.

## 13. Metric phải phù hợp với đầu ra

### 13.1. Many-to-one

- Accuracy, precision, recall, F1 cho classification;
- ROC-AUC/PR-AUC khi cần đánh giá thứ hạng xác suất;
- MAE/RMSE cho regression;
- Calibration nếu xác suất được dùng để ra quyết định.

### 13.2. Many-to-many aligned

- Token/frame accuracy;
- Macro-F1 hoặc per-class F1;
- Sequence exact match nếu toàn bộ chuỗi phải đúng;
- Boundary/event F1 khi thời điểm bắt đầu/kết thúc quan trọng.

Token accuracy có thể che lớp hiếm. Ví dụ nhãn O chiếm đa số trong NER, mô hình dự đoán O gần như mọi nơi có thể đạt accuracy cao nhưng recall thực thể rất thấp.

### 13.3. Many-to-many unaligned

- BLEU, chrF hoặc ROUGE cho một số bài toán sinh/dịch/tóm tắt, với protocol rõ;
- WER/CER cho nhận dạng tiếng nói;
- Exact match cho một số tác vụ có câu trả lời chuẩn;
- MAE/RMSE theo horizon cho dự báo chuỗi thời gian.

Metric sinh chuỗi thường nhạy với normalization, tokenizer, case, punctuation và nhiều reference. Ghi rõ evaluator/version và preprocessing.

### 13.4. Không so sánh metric khác nhiệm vụ

Không dùng token accuracy để thay WER, hoặc BLEU để thay metric dự báo. Metric cần phản ánh điều hệ thống thực sự phải làm và cách downstream sử dụng output.

## 14. PyTorch: many-to-one với GRU

Ví dụ phân loại chuỗi cảm biến thành một trong C lớp. Input có shape batch-first \((B,T,F)\); lengths lưu độ dài thật từng chuỗi.

~~~python
import torch
import torch.nn as nn
from torch.nn.utils.rnn import pack_padded_sequence

class GRUSequenceClassifier(nn.Module):
    def __init__(self, input_size, hidden_size, num_classes):
        super().__init__()
        self.encoder = nn.GRU(
            input_size=input_size,
            hidden_size=hidden_size,
            batch_first=True,
        )
        self.head = nn.Linear(hidden_size, num_classes)

    def forward(self, x, lengths):
        packed = pack_padded_sequence(
            x,
            lengths.cpu(),
            batch_first=True,
            enforce_sorted=False,
        )
        _, h_n = self.encoder(packed)
        sequence_vector = h_n[-1]
        return self.head(sequence_vector)

batch_size, max_steps, features = 8, 20, 6
num_classes = 3
x = torch.randn(batch_size, max_steps, features)
lengths = torch.tensor([20, 18, 17, 15, 14, 12, 10, 8])
labels = torch.randint(0, num_classes, (batch_size,))

model = GRUSequenceClassifier(features, 64, num_classes)
logits = model(x, lengths)
loss = nn.CrossEntropyLoss()(logits, labels)
print(logits.shape, loss.item())  # (8, 3)
~~~

Ví dụ dùng GRU một chiều. Nếu chuyển thành bidirectional, hidden state cuối cần lấy cả hai hướng và ghép theo đúng chiều; không chỉ lấy h_n[-1]. Với dữ liệu thực, padding phải nằm sau phần tử hợp lệ theo lengths mà bạn truyền vào.

## 15. PyTorch: many-to-many aligned với BiGRU

Ví dụ gán nhãn từng bước, chẳng hạn POS tagging hoặc phân loại từng frame. PAD ở target được bỏ qua bằng ignore_index.

~~~python
import torch
import torch.nn as nn
from torch.nn.utils.rnn import pack_padded_sequence, pad_packed_sequence

class BiGRUTagger(nn.Module):
    def __init__(self, input_size, hidden_size, num_classes):
        super().__init__()
        self.encoder = nn.GRU(
            input_size=input_size,
            hidden_size=hidden_size,
            batch_first=True,
            bidirectional=True,
        )
        self.classifier = nn.Linear(hidden_size * 2, num_classes)

    def forward(self, x, lengths):
        packed = pack_padded_sequence(
            x,
            lengths.cpu(),
            batch_first=True,
            enforce_sorted=False,
        )
        packed_out, _ = self.encoder(packed)
        states, _ = pad_packed_sequence(
            packed_out,
            batch_first=True,
            total_length=x.size(1),
        )
        return self.classifier(states)

B, T, F, C = 4, 12, 10, 5
x = torch.randn(B, T, F)
lengths = torch.tensor([12, 10, 8, 6])
targets = torch.randint(0, C, (B, T))
for b, length in enumerate(lengths):
    targets[b, length:] = -100

model = BiGRUTagger(F, 32, C)
logits = model(x, lengths)
loss = nn.CrossEntropyLoss(ignore_index=-100)(
    logits.reshape(-1, C),
    targets.reshape(-1),
)
print(logits.shape, loss.item())  # (4, 12, 5)
~~~

BiGRU nhìn cả hai hướng, phù hợp gán nhãn offline. Nếu cần dự đoán online tại từng thời điểm, hãy dùng encoder causal hoặc chỉ dùng ngữ cảnh quá khứ.

## 16. PyTorch: one-to-many bằng GRU decoder và teacher forcing

Ví dụ minh họa decoder sinh token từ vector context. Giả sử encoder của nguồn (chẳng hạn feature ảnh) đã tạo context vector. Token ID 0 là PAD, 1 là BOS, 2 là EOS.

~~~python
import torch
import torch.nn as nn

class GRUSequenceDecoder(nn.Module):
    def __init__(self, vocab_size, context_size, embedding_size, hidden_size):
        super().__init__()
        self.embedding = nn.Embedding(vocab_size, embedding_size, padding_idx=0)
        self.context_to_hidden = nn.Linear(context_size, hidden_size)
        self.decoder = nn.GRU(
            embedding_size,
            hidden_size,
            batch_first=True,
        )
        self.output = nn.Linear(hidden_size, vocab_size)

    def forward(self, context, decoder_input_ids):
        # context: (B, context_size)
        # decoder_input_ids: (B, U), bắt đầu bằng BOS
        embedded = self.embedding(decoder_input_ids)
        initial_hidden = torch.tanh(
            self.context_to_hidden(context)
        ).unsqueeze(0)
        states, _ = self.decoder(embedded, initial_hidden)
        return self.output(states)

B, context_size, vocab_size, U = 4, 128, 1000, 9
context = torch.randn(B, context_size)
full_sequence = torch.randint(3, vocab_size, (B, U + 1))
full_sequence[:, 0] = 1   # BOS
full_sequence[:, -1] = 2  # EOS
full_sequence[0, -2:] = 0 # PAD ở cuối một chuỗi ngắn hơn
decoder_input = full_sequence[:, :-1]
target = full_sequence[:, 1:]

decoder = GRUSequenceDecoder(vocab_size, context_size, 64, 128)
logits = decoder(context, decoder_input)
loss = nn.CrossEntropyLoss(ignore_index=0)(
    logits.reshape(-1, vocab_size),
    target.reshape(-1),
)
print(logits.shape, loss.item())  # (4, 9, 1000)
~~~

Đây là teacher forcing: decoder input chứa BOS và các token đúng trước đó; target là cùng chuỗi đã dịch sang trái một bước, bỏ BOS và giữ EOS. Các chuỗi ngắn được PAD ở cuối và PAD bị loại khỏi loss. Trong pipeline thực, phải tạo full_sequence từ tokenized target thật, không sinh token ngẫu nhiên như dữ liệu minh họa ở đây.

### 16.1. Sinh autoregressive ở inference

Ở inference, decoder không nhận target đúng. Quy trình khái quát:

~~~python
# Pseudocode: mỗi bước lấy token được sinh ở bước trước
tokens = [BOS]
hidden = initialize_from_context(context)

for step in range(max_length):
    logits, hidden = decoder_step(tokens[-1], hidden, context)
    next_token = logits.argmax(dim=-1)
    tokens.append(next_token)
    if next_token == EOS:
        break
~~~

Đoạn pseudocode mô tả logic; API decoder_step cần được triển khai riêng để xử lý một bước GRU và batch kết thúc khác nhau. Khi dùng sampling/beam search, thay argmax bằng chiến lược decoding tương ứng.

## 17. TensorFlow/Keras: one-to-many và many-to-many

### 17.1. One-to-many với RepeatVector và GRU

Ví dụ dự báo một vector đầu vào đã mã hóa thành chuỗi có độ dài cố định U. Đây là kiến trúc minh họa đơn giản, không phải decoder autoregressive:

~~~python
import tensorflow as tf

input_features = 12
context_size = 64
output_steps = 6
output_features = 3

inputs = tf.keras.Input(shape=(input_features,))
context = tf.keras.layers.Dense(context_size, activation="relu")(inputs)
repeated = tf.keras.layers.RepeatVector(output_steps)(context)
states = tf.keras.layers.GRU(
    96,
    return_sequences=True,
)(repeated)
outputs = tf.keras.layers.TimeDistributed(
    tf.keras.layers.Dense(output_features)
)(states)

model = tf.keras.Model(inputs, outputs)
model.compile(
    optimizer=tf.keras.optimizers.Adam(1e-3),
    loss="mae",
)
~~~

Input có shape \((B,F)\), output có shape \((B,U,F_{out})\). RepeatVector lặp context để decoder có một input ở mỗi bước; đây là cách điều kiện hóa đơn giản. Với dự báo phụ thuộc mạnh vào giá trị output trước, có thể dùng decoder autoregressive nhận dự báo/target trước đó.

### 17.2. Many-to-many aligned với BiGRU

~~~python
import tensorflow as tf

num_features = 10
num_classes = 5

inputs = tf.keras.Input(shape=(None, num_features))
x = tf.keras.layers.Masking(mask_value=0.0)(inputs)
x = tf.keras.layers.Bidirectional(
    tf.keras.layers.GRU(32, return_sequences=True)
)(x)
logits = tf.keras.layers.TimeDistributed(
    tf.keras.layers.Dense(num_classes)
)(x)

model = tf.keras.Model(inputs, logits)
model.compile(
    optimizer=tf.keras.optimizers.Adam(1e-3),
    loss=tf.keras.losses.SparseCategoricalCrossentropy(from_logits=True),
    metrics=["sparse_categorical_accuracy"],
)
~~~

Masking có thể truyền mask qua các layer hỗ trợ masking, nhưng target PAD vẫn cần được loại khỏi loss/metric bằng sample weights hoặc custom loss. Nếu dùng nhãn PAD như class thật, model sẽ bị tối ưu sai. Trong dữ liệu có vector hợp lệ bằng toàn số 0, không nên dùng giá trị zero làm mask sentinel nếu có thể nhầm với dữ liệu thật; hãy truyền mask tường minh.

## 18. Quy trình huấn luyện và suy luận

### 18.1. Many-to-one

1. Chuẩn hóa chuỗi và tạo feature theo thời gian.
2. Chia batch với lengths/mask.
3. Encoder tạo biểu diễn toàn chuỗi.
4. Head dự đoán class/value.
5. Loss tính trên một target mỗi chuỗi.
6. Chọn checkpoint bằng validation metric.

### 18.2. One-to-many

1. Mã hóa điều kiện đầu vào.
2. Chuẩn bị decoder input bắt đầu bằng BOS.
3. Dùng teacher forcing và target đã shift khi training.
4. Mask PAD và tính token loss.
5. Khi inference, sinh từng bước đến EOS/max length.
6. Đánh giá bằng metric sinh chuỗi hoặc metric downstream.

### 18.3. Many-to-many aligned

1. Xây dựng cặp input-target có cùng alignment.
2. Encoder tạo hidden states theo từng bước.
3. Head tạo logits cho từng bước.
4. Bỏ PAD/ignore positions khỏi loss và metric.
5. Đánh giá per-class và theo toàn chuỗi nếu cần.

### 18.4. Many-to-many unaligned

1. Xây dựng nguồn và đích độc lập độ dài.
2. Encoder tạo memory và source padding mask.
3. Decoder nhận shifted target trong training.
4. Dùng causal mask và cross-attention mask.
5. Tính token CE hoặc CTC theo kiến trúc.
6. Inference autoregressive/CTC decoding.
7. Đánh giá bằng metric sequence-level phù hợp.

## 19. Chia dữ liệu và tránh leakage

Dữ liệu tuần tự thường có tương quan theo thời gian và nguồn. Chia ngẫu nhiên từng cửa sổ có thể khiến những đoạn gần như trùng lặp xuất hiện ở train và test.

Các quy tắc quan trọng:

- **Time series:** dùng temporal split; không để cửa sổ tương lai rò rỉ vào train khi mục tiêu là dự báo tương lai.
- **Speech:** split theo speaker/session nếu muốn đánh giá khả năng tổng quát sang người nói mới.
- **Video:** split theo video hoặc scene, không chia frame ngẫu nhiên nếu frame kề nhau gần giống.
- **User event sequences:** split theo user hoặc thời gian tùy câu hỏi triển khai.
- **Text:** tránh bản sao/paraphrase gần trùng giữa train và test; giữ tài liệu cùng nguồn trong một split khi phù hợp.

Chuẩn hóa thống kê, vocabulary, tokenizer hoặc feature selection phải được fit trên train (hoặc nguồn pretraining được phép), rồi áp dụng cho validation/test. Không dùng thông tin tương lai khi tạo feature dự báo.

## 20. Các lỗi thường gặp

1. **Nhầm many-to-many aligned với unaligned:** dẫn đến target shift hoặc loss sai vị trí.
2. **Lấy hidden state cuối sau padding:** trạng thái có thể phản ánh PAD thay vì bước hợp lệ cuối.
3. **Không mask PAD trong loss:** mô hình học dự đoán token giả.
4. **Mask attention nhưng quên mask metric:** kết quả bị ảnh hưởng bởi vị trí padding.
5. **Dùng bidirectional encoder cho dự báo online:** vô tình truy cập tương lai.
6. **Teacher forcing sai shift:** decoder học dự đoán lại token hiện tại hoặc lệch một bước.
7. **Đánh giá autoregressive nhưng training metric chỉ teacher-forced:** không phản ánh lỗi sinh tích lũy.
8. **Không dừng ở EOS:** sinh chuỗi quá dài hoặc token sau kết thúc.
9. **Không ghi decoding strategy:** BLEU/WER/ROUGE không thể tái lập.
10. **Dùng token accuracy cho lớp hiếm:** che recall/F1 thấp.
11. **Tính metric trung bình từng batch không đúng:** WER, F1 và các metric toàn chuỗi cần tổng hợp đúng đơn vị.
12. **Chia ngẫu nhiên cửa sổ thời gian:** tạo leakage do cửa sổ chồng lấn.
13. **Dùng CTC khi target/alignment assumptions không phù hợp:** độ dài input hoặc blank handling sai.
14. **Coi một vector context là đủ cho mọi nguồn:** ảnh/video dài có thể cần attention trên nhiều feature.
15. **Không khóa horizon dự báo:** metric ở horizon 1 không tương đương horizon 24.
16. **Không kiểm tra padding mask của Transformer:** attention có thể nhìn PAD hoặc tương lai.

## 21. Bài tập thực hành

### Bài 1 — Phân loại kiểu ánh xạ

Phân loại các tác vụ sau thành many-to-one, one-to-many, many-to-many aligned hoặc many-to-many unaligned:

1. Một cửa sổ 60 giây từ cảm biến dự đoán trạng thái máy.
2. Một ảnh tạo ra câu mô tả.
3. Mỗi từ trong câu được gán nhãn NER.
4. Một đoạn âm thanh được chuyển thành transcript.
5. Lịch sử 24 giờ dự báo 12 giờ tiếp theo.
6. Mỗi frame video được gán nhãn hoạt động.

Giải thích trường hợp nào có thể được mô hình hóa theo hơn một cách.

### Bài 2 — Tensor shape

Một batch có 16 chuỗi, mỗi chuỗi tối đa 50 bước và 12 feature. Encoder BiGRU có hidden size 32 mỗi hướng, classifier có 7 lớp.

1. Input tensor shape là gì?
2. Hidden sequence shape là gì khi batch_first=True?
3. Logits many-to-many có shape gì?
4. Logits many-to-one có shape gì nếu ghép hai hidden state cuối?

### Bài 3 — Padding và loss mask

Hai chuỗi token có độ dài 4 và 2. Sau padding, target là:

\[
[[2,3,4,5],[1,2,\mathrm{PAD},\mathrm{PAD}]].
\]

1. Có bao nhiêu token hợp lệ?
2. Nếu PAD được tính như class bình thường, loss bị ảnh hưởng thế nào?
3. Trong PyTorch, có thể dùng tham số nào để bỏ PAD khỏi CrossEntropyLoss?

### Bài 4 — Teacher forcing

Target sequence là [BOS, A, B, C, EOS].

1. Viết decoder input và target đã shift.
2. Vì sao decoder không thể dùng target đúng ở inference?
3. Exposure bias xuất hiện như thế nào?

### Bài 5 — Chọn loss

Chọn loss phù hợp:
1. Phân loại cảm xúc một câu thành 3 lớp.
2. NER gán nhãn mỗi token trong câu.
3. Dịch máy với decoder autoregressive.
4. ASR không có alignment frame-token tường minh.
5. Dự báo 6 giá trị nhiệt độ tương lai.

Giải thích điều kiện mask/target cần có.

### Bài 6 — Causal hay bidirectional?

Một hệ thống phải cảnh báo lỗi máy ngay khi cảm biến phát hiện dấu hiệu bất thường tại thời điểm hiện tại. Có nên dùng BiLSTM trên toàn cửa sổ bao gồm cả các bước sau thời điểm cần cảnh báo không? Đề xuất cách tổ chức input phù hợp.

### Bài 7 — Metric

Chọn metric phù hợp cho:
1. Phân loại chuỗi mất cân bằng lớp.
2. NER.
3. Dịch máy.
4. ASR.
5. Dự báo nhiều horizon.

Nêu một giới hạn của metric được chọn.

### Bài 8 — Chia tập

Một dataset có 100.000 cửa sổ cảm biến dài 60 bước, mỗi cửa sổ trượt 1 bước từ 20 máy. Nếu chia ngẫu nhiên theo cửa sổ, nguy cơ leakage là gì? Đề xuất hai split protocol cho hai mục tiêu tổng quát hóa khác nhau.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Bài 1.**
1. Many-to-one: một cửa sổ tạo một trạng thái.
2. One-to-many: một ảnh/biểu diễn ảnh tạo chuỗi caption.
3. Many-to-many aligned: mỗi token có một nhãn NER.
4. Many-to-many unaligned: số frame âm thanh và số token transcript khác nhau; có thể dùng CTC hoặc seq2seq.
5. One-to-many nếu xem vector lịch sử đã mã hóa là một context tạo 12 bước; cũng có thể mô hình hóa direct multi-output từ chuỗi lịch sử.
6. Many-to-many aligned nếu mỗi frame có một nhãn tương ứng.

**Bài 2.** Input \((16,50,12)\). BiGRU hidden sequence \((16,50,64)\). Logits many-to-many \((16,50,7)\). Nếu ghép hai hidden state cuối thành vector 64 chiều, logits many-to-one là \((16,7)\).

**Bài 3.** Có \(4+2=6\) token hợp lệ. Nếu PAD tính vào loss, mô hình bị khuyến khích dự đoán PAD ở các vị trí không có target, làm sai phân phối và làm loss phụ thuộc tỷ lệ padding. PyTorch dùng CrossEntropyLoss(ignore_index=pad_id) hoặc một loss mask tương đương.

**Bài 4.** Decoder input [BOS, A, B, C]; target [A, B, C, EOS]. Inference không có A/B/C đúng nên phải dùng token đã sinh. Nếu một token sinh sai, các bước tiếp theo nhận prefix khác với prefix đúng trong training; đây là exposure bias.

**Bài 5.**
1. CrossEntropyLoss cho 3 lớp; nếu lệch lớp, xem macro-F1/weighted loss.
2. Token-wise CrossEntropyLoss, bỏ PAD/ignore positions.
3. Token cross-entropy trên target shift, causal mask và padding mask.
4. CTC loss nếu đầu ra frame có thể căn chỉnh qua blank/collapse và input length đủ.
5. MAE/MSE/Huber hoặc quantile loss tùy mục tiêu; đánh giá theo từng horizon.

**Bài 6.** Không dùng BiLSTM nhìn cả tương lai sau thời điểm cảnh báo vì gây leakage thời gian. Dùng causal GRU/LSTM/Transformer hoặc cửa sổ chỉ chứa dữ liệu đến thời điểm hiện tại; split theo thời gian và tạo feature chỉ từ quá khứ.

**Bài 7.**
1. Macro-F1 và PR-AUC có thể hữu ích; macro-F1 phụ thuộc threshold.
2. Entity-level precision/recall/F1; cần quy tắc span matching.
3. BLEU/chrF hoặc metric phù hợp; có thể không phản ánh đầy đủ chất lượng ngữ nghĩa.
4. WER/CER; nhạy với normalization và tokenization.
5. MAE/RMSE theo horizon; metric tổng có thể che horizon khó.

**Bài 8.** Cửa sổ chồng lấn gần như trùng dữ liệu; cùng đoạn thời gian/máy có thể xuất hiện ở train và test, làm metric lạc quan. Để đánh giá tương lai trên cùng máy, dùng temporal split theo thời gian cho từng máy. Để đánh giá máy mới, dùng group split theo machine ID, giữ toàn bộ một số máy cho test.

</details>

## 22. Checklist thiết kế mô hình tuần tự

**Xác định ánh xạ**

- [ ] Đã xác định input là một vector hay một chuỗi.
- [ ] Đã xác định output là một nhãn, một chuỗi hay nhãn từng bước.
- [ ] Nếu many-to-many, đã xác định aligned hay unaligned.
- [ ] Đã xác định độ dài output có cố định hay biến đổi.

**Thiết kế kiến trúc**

- [ ] Chọn RNN/LSTM/GRU/Transformer theo latency, độ dài và ngữ cảnh cần thiết.
- [ ] Xác định encoder, decoder, pooling và attention.
- [ ] Chỉ dùng bidirectional khi dữ liệu tương lai được phép nhìn thấy.
- [ ] Với autoregressive decoder, xác định BOS/EOS và decoding strategy.

**Dữ liệu và loss**

- [ ] Lưu lengths và padding mask đúng.
- [ ] Attention mask và loss mask được kiểm tra riêng.
- [ ] Target được shift đúng cho teacher forcing.
- [ ] PAD/ignore positions không góp loss và metric.
- [ ] CTC blank ID và input/target lengths đúng nếu dùng CTC.

**Đánh giá**

- [ ] Metric khớp với output và đơn vị nghiệp vụ.
- [ ] Đánh giá generation bằng đúng decoding strategy.
- [ ] Split theo thời gian/nhóm nguồn để tránh leakage.
- [ ] Báo per-class/per-horizon và độ biến thiên khi cần.
- [ ] Chọn checkpoint trên validation, giữ test độc lập.

Many-to-one, one-to-many và many-to-many là ba cách tổ chức ánh xạ giữa dữ liệu tuần tự và dự đoán. Thiết kế đúng đòi hỏi xác định đơn vị đầu vào/đầu ra, quan hệ căn chỉnh, cách xử lý độ dài biến đổi, mask, loss và quy trình suy luận. Khi những yếu tố này khớp với bài toán, các mô hình RNN, LSTM, GRU và Transformer mới có thể được so sánh công bằng qua kết quả thực nghiệm trong **AI_DEEP_LEARNING**.

