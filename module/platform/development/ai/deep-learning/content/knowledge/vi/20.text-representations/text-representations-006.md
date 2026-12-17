# Contextual embedding từ mạng tuần tự và Transformer

## 1. Vì sao cần biểu diễn phụ thuộc ngữ cảnh?

Một từ có thể mang nhiều nghĩa tùy câu. Trong tiếng Việt, từ **“đường”** có thể chỉ con đường di chuyển trong câu “Con đường dẫn vào làng”, nhưng lại chỉ chất tạo vị ngọt trong câu “Cho thêm đường vào trà”. Nếu gán một vector cố định cho từ “đường”, mô hình phải dùng các tầng sau để tự giải quyết sự nhập nhằng. Một biểu diễn phụ thuộc ngữ cảnh có thể tạo vector khác nhau cho hai lần xuất hiện đó ngay tại tầng biểu diễn.

**Contextual embedding** (embedding theo ngữ cảnh) là vector biểu diễn của một token hoặc một đơn vị văn bản được tính từ chính token đó cùng những thành phần ngữ cảnh mà mô hình được phép quan sát. Vì vậy, cùng một từ hoặc subword có thể nhận các vector khác nhau trong những câu khác nhau.

Trong chương **Biểu diễn văn bản** của module **AI_DEEP_LEARNING**, chủ đề này nối các phương pháp biểu diễn từ tĩnh với mạng tuần tự và Transformer. Mục tiêu của module là thiết kế, huấn luyện và đánh giá mạng nơ-ron trên ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; với dữ liệu văn bản, contextual embedding là nền tảng cho phân loại, nhận dạng thực thể, truy xuất thông tin, hỏi đáp và nhiều tác vụ ngôn ngữ khác.

> **Ý chính:** Embedding tĩnh gắn một vector với một mục từ; contextual embedding gắn một vector với một lần xuất hiện của token trong một ngữ cảnh cụ thể.

### 1.1. Ví dụ hai ngữ cảnh

```text
Câu A: Con đường dẫn vào làng rất quanh co.
       └── "đường": lối đi, tuyến giao thông

Câu B: Mẹ cho thêm đường vào tách trà.
       └── "đường": chất tạo vị ngọt
```

Một mô hình contextual có thể tạo:

\[
h_{\text{đường}}^{(A)}
\ne
h_{\text{đường}}^{(B)}.
\]

Vector không tự chứa một nhãn nghĩa tường minh như “lối đi” hay “chất tạo ngọt”. Nó là biểu diễn học được; ý nghĩa có thể được kiểm tra thông qua tác vụ downstream, phép đo tương đồng, probing hoặc các phân tích khác.

### 1.2. Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt embedding tĩnh và embedding theo ngữ cảnh.
- Mô tả cách RNN, LSTM và BiLSTM tạo biểu diễn phụ thuộc ngữ cảnh.
- Giải thích cách ELMo kết hợp biểu diễn ở nhiều tầng và hai chiều.
- Mô tả cách Transformer encoder và decoder tạo contextual token embeddings.
- Phân biệt contextual token embedding với sentence embedding.
- Trích xuất vector token/câu bằng PyTorch và thư viện Transformers.
- Chọn cách pooling, layer và evaluation phù hợp với mục tiêu sử dụng.

## 2. Embedding tĩnh và contextual embedding

### 2.1. Embedding tĩnh

Với embedding tĩnh, một từ trong từ vựng có một vector tra cứu:

\[
E:\mathcal V\rightarrow\mathbb R^D,\qquad
w\mapsto e_w.
\]

Nếu cùng một token ID xuất hiện nhiều lần, phép tra cứu trả về cùng vector \(e_w\), không phụ thuộc câu chứa nó. Word2Vec, GloVe và FastText là những ví dụ quen thuộc của họ biểu diễn tĩnh (FastText có thêm cấu trúc subword khi tạo vector từ).

Ưu điểm:

- Tra cứu nhanh và dễ lưu trong bảng embedding.
- Có thể dùng khi dữ liệu gán nhãn ít hoặc mô hình downstream nhỏ.
- Vector từ có thể được tái sử dụng giữa nhiều tác vụ.

Hạn chế:

- Không tự phân biệt các nghĩa của từ đa nghĩa.
- Không phản ánh trực tiếp quan hệ cú pháp và ngữ nghĩa của lần xuất hiện cụ thể.
- Từ ngoài từ vựng có thể khó biểu diễn nếu không có cơ chế subword/character.

### 2.2. Contextual embedding

Với chuỗi token \(x_1,\ldots,x_T\), contextual encoder tạo:

\[
\boxed{
H=f_\theta(x_1,\ldots,x_T),\qquad
H=[h_1,\ldots,h_T],\quad h_i\in\mathbb R^D.
}
\]

Vector \(h_i\) phụ thuộc vào token tại vị trí \(i\), các token khác và quy tắc ngữ cảnh của mô hình. Viết rõ hơn:

\[
h_i=f_\theta(x_i,\mathcal C_i),
\]

trong đó \(\mathcal C_i\) là ngữ cảnh mà kiến trúc được phép sử dụng. Với BiLSTM hoặc Transformer encoder hai chiều, ngữ cảnh có thể gồm cả trái và phải; với decoder nhân quả như GPT, ngữ cảnh tại vị trí \(i\) chỉ gồm các token trước đó và token hiện tại.

### 2.3. So sánh

| Đặc điểm | Embedding tĩnh | Contextual embedding |
| --- | --- | --- |
| Vector của cùng từ | Thường cố định | Thay đổi theo ngữ cảnh |
| Ngữ cảnh | Không được mã hóa trực tiếp trong vector tra cứu | Được encoder tổng hợp |
| Đa nghĩa | Khó tách nghĩa ở bước embedding | Có thể tạo biểu diễn khác nhau cho từng lần xuất hiện |
| Chi phí | Tra cứu bảng tương đối rẻ | Cần chạy encoder |
| Phụ thuộc chuỗi | Không trực tiếp | Có |
| Ví dụ | Word2Vec, GloVe, FastText | ELMo, BERT, GPT hidden states |

Contextual embedding không làm embedding tĩnh trở nên vô dụng. Vector tĩnh vẫn phù hợp với baseline gọn nhẹ, dữ liệu ít, tài nguyên hạn chế hoặc khi cần biểu diễn từ ổn định. Có thể dùng embedding tĩnh làm đầu vào cho RNN để tạo biểu diễn theo ngữ cảnh ở các tầng sau.

## 3. Cách mạng tuần tự tạo biểu diễn theo ngữ cảnh

### 3.1. Recurrent Neural Network

RNN đọc chuỗi theo thứ tự. Ở thời điểm \(t\), hidden state được cập nhật từ embedding đầu vào \(x_t\) và trạng thái trước đó \(h_{t-1}\):

\[
\boxed{h_t=\phi(W_xx_t+W_hh_{t-1}+b).}
\]

Trong đó \(\phi\) là hàm kích hoạt, chẳng hạn tanh. Vì \(h_t\) được tính từ chuỗi đã đọc đến thời điểm \(t\), nó có thể chứa thông tin của các token trước đó.

RNN một chiều thường tạo **context trái**:

\[
h_t^{\rightarrow}=f(x_1,\ldots,x_t).
\]

Nó không thể sử dụng token ở tương lai \(x_{t+1},\ldots,x_T\) nếu không có một đường xử lý ngược riêng.

### 3.2. Vấn đề phụ thuộc dài hạn

Khi chuỗi dài, thông tin từ token xa có thể khó truyền qua nhiều bước cập nhật. Gradient qua nhiều phép nhân ma trận và đạo hàm activation có thể suy giảm hoặc tăng mạnh, dẫn đến vanishing/exploding gradients.

RNN có thể phù hợp với chuỗi ngắn hoặc tác vụ streaming, nhưng việc học quan hệ xa thường khó hơn. Gradient clipping, khởi tạo phù hợp, gated recurrent units và kiến trúc hai chiều là một số cách cải thiện tùy bài toán.

### 3.3. LSTM

Long Short-Term Memory (LSTM) bổ sung cell state \(c_t\) và các cổng để kiểm soát thông tin:

\[
\begin{aligned}
 i_t&=\sigma(W_i[x_t,h_{t-1}]+b_i),\\
 f_t&=\sigma(W_f[x_t,h_{t-1}]+b_f),\\
 o_t&=\sigma(W_o[x_t,h_{t-1}]+b_o),\\
 \tilde c_t&=\tanh(W_c[x_t,h_{t-1}]+b_c),\\
 c_t&=f_t\odot c_{t-1}+i_t\odot\tilde c_t,\\
 h_t&=o_t\odot\tanh(c_t).
\end{aligned}
\]

- \(i_t\): input gate, điều chỉnh thông tin mới được ghi vào cell.
- \(f_t\): forget gate, điều chỉnh lượng cell state cũ được giữ lại.
- \(o_t\): output gate, điều chỉnh thông tin cell được đưa ra hidden state.
- \(\tilde c_t\): nội dung ứng viên.

Các cổng được học từ dữ liệu. Đường truyền cell state có thể giúp thông tin tồn tại qua nhiều bước hơn so với RNN đơn giản, nhưng LSTM vẫn xử lý tuần tự và không bảo đảm giữ mọi thông tin dài hạn.

### 3.4. BiLSTM

Bidirectional LSTM chạy hai LSTM:

- Forward LSTM đọc từ trái sang phải.
- Backward LSTM đọc từ phải sang trái.

Hai hidden states tại vị trí \(t\) được ghép:

\[
\boxed{h_t^{\mathrm{bi}}=
[h_t^{\rightarrow};h_t^{\leftarrow}].}
\]

Nếu mỗi hướng có hidden size \(H\), vector contextual tại mỗi token có chiều \(2H\). Forward state chứa ngữ cảnh bên trái; backward state chứa ngữ cảnh bên phải.

Ví dụ trong câu “Tôi ngồi bên bờ sông”, biểu diễn của “sông” có thể sử dụng các token phía trước; trong câu “Tôi dùng sông để...” (ví dụ câu chưa hoàn chỉnh), backward context của một token có thể thay đổi khi phần sau được bổ sung.

BiLSTM cần toàn bộ chuỗi hoặc ít nhất một vùng phải của chuỗi trước khi tạo biểu diễn hoàn chỉnh. Vì vậy, nó phù hợp với tác vụ xử lý toàn câu như NER hoặc phân loại chuỗi, nhưng không trực tiếp phù hợp với dự đoán nhân quả streaming nếu dùng cả chiều ngược.

### 3.5. Biểu diễn token và biểu diễn câu từ BiLSTM

Đầu ra theo từng bước:

\[
H_{\mathrm{token}}\in\mathbb R^{B\times T\times2H}
\]

là contextual embedding cho từng token. Để tạo vector câu, có thể:

- Dùng hidden state cuối của hai hướng.
- Mean pooling các token hợp lệ.
- Max pooling theo chiều thời gian.
- Dùng attention pooling học được.

Các lựa chọn này không tương đương. Với BiLSTM, ghép forward/backward final states của tầng cuối thường là một sentence representation; mean pooling các token tạo một vector tổng hợp theo vị trí.

## 4. ELMo: biểu diễn ngôn ngữ theo ngữ cảnh từ nhiều tầng

### 4.1. Ý tưởng của ELMo

ELMo (Embeddings from Language Models) dùng một language model hai chiều dựa trên LSTM để tạo biểu diễn theo ngữ cảnh. Ở kiến trúc gốc, biểu diễn đầu vào token được tạo từ các đặc trưng ký tự (character CNN), sau đó đi qua các tầng BiLSTM. Mô hình ngôn ngữ được huấn luyện dự đoán token kế tiếp theo chiều forward và token trước đó theo chiều backward.

Ở mỗi token, ELMo giữ các biểu diễn từ nhiều tầng của mạng. Các tầng có thể học loại thông tin khác nhau: tầng thấp thường nhạy với đặc trưng cục bộ/cú pháp, tầng cao có thể chứa thông tin ngữ nghĩa và phụ thuộc nhiệm vụ. Đây là xu hướng quan sát, không phải quy tắc cố định cho mọi dữ liệu.

### 4.2. Kết hợp các tầng

Gọi \(h_{t,k}^{\mathrm{LM}}\) là biểu diễn token \(t\) ở tầng \(k\), bao gồm biểu diễn đầu vào và các tầng LSTM hai chiều theo cách định nghĩa của mô hình. ELMo tạo tổ hợp có trọng số:

\[
\boxed{
\operatorname{ELMo}_t^{\mathrm{task}}
=\gamma^{\mathrm{task}}
\sum_{k=0}^{L}s_k^{\mathrm{task}}h_{t,k}^{\mathrm{LM}},
}
\]

trong đó \(s_k^{\mathrm{task}}=\operatorname{softmax}(a^{\mathrm{task}})_k\) là trọng số tầng được chuẩn hóa bằng softmax, còn \(\gamma^{\mathrm{task}}\) là hệ số scale học được cho tác vụ. Mỗi tác vụ downstream có thể học cách kết hợp các tầng khác nhau.

### 4.3. Vì sao trộn nhiều tầng?

Một tác vụ gán nhãn từ loại có thể cần thông tin hình thái/cú pháp, trong khi tác vụ phân loại cảm xúc có thể cần biểu diễn ngữ nghĩa ở tầng cao. Học trọng số tầng cho phép tác vụ downstream điều chỉnh tỷ lệ sử dụng từng mức biểu diễn thay vì luôn lấy duy nhất tầng cuối.

### 4.4. ELMo và embedding tĩnh

ELMo khác embedding tra cứu tĩnh ở chỗ biểu diễn của một lần xuất hiện phụ thuộc câu. Cùng một từ có thể có hidden states khác nhau nếu ngữ cảnh khác nhau. ELMo cũng cho thấy có thể pretrain language model trên văn bản không gán nhãn rồi chuyển biểu diễn sang tác vụ có nhãn.

## 5. Transformer tạo contextual embedding

### 5.1. Token embedding và positional information

Transformer thường bắt đầu bằng token embeddings:

\[
X_{\mathrm{token}}\in\mathbb R^{B\times T\times D}.
\]

Do self-attention thuần không tự biểu diễn thứ tự, mô hình bổ sung positional information (absolute/relative embeddings, rotary encoding hoặc cơ chế khác):

\[
H^{(0)}=X_{\mathrm{token}}+P
\]

trong trường hợp dùng positional embeddings cộng trực tiếp. Không phải mọi Transformer đều dùng đúng phép cộng này; một số kiến trúc mã hóa vị trí trong attention hoặc dùng cách biểu diễn khác.

### 5.2. Self-attention cập nhật từng token

Ở mỗi tầng, token tạo query, key, value rồi tổng hợp thông tin từ các token được phép truy cập:

\[
\operatorname{Attention}(Q,K,V)
=\operatorname{softmax}\left(
\frac{QK^\top}{\sqrt{d_k}}+M
\right)V,
\]

trong đó \(M\) là attention mask/bias phù hợp. Sau attention, Transformer block thường có output projection, residual connection, normalization và feed-forward network.

Do mỗi token nhận một vector đầu ra sau khi kết hợp thông tin từ các token khác, hidden state cuối của token là một contextual embedding.

### 5.3. Transformer encoder hai chiều: BERT

BERT là encoder Transformer được huấn luyện để tạo biểu diễn hai chiều. Trong self-attention của encoder, token thường có thể truy cập các token hợp lệ ở cả bên trái và bên phải (padding vẫn bị mask). Vì vậy, vector của một token có thể phản ánh ngữ cảnh hai phía.

BERT được pretrain bằng các mục tiêu ngôn ngữ như masked language modeling; các phiên bản/biến thể có recipe khác nhau. Sau pretraining, hidden states có thể được dùng làm feature cho NER, phân loại, QA hoặc fine-tune toàn mô hình.

Ví dụ: trong câu “Tôi đã gửi thư qua bưu điện”, biểu diễn của “thư” được tạo từ cả phần trước và phần sau; nó có thể khác biểu diễn của “thư” trong câu “Tôi viết thư cho bạn”.

### 5.4. Transformer decoder nhân quả: GPT

Decoder nhân quả dùng causal mask để vị trí \(t\) chỉ truy cập các vị trí \(\le t\):

\[
h_t=f_\theta(x_1,\ldots,x_t).
\]

Do không nhìn token tương lai, hidden state tại vị trí cuối của prompt có thể dùng để dự đoán token tiếp theo. Hidden states này cũng là contextual embeddings, nhưng **context bị giới hạn về bên trái**; không nên gọi chúng là biểu diễn hai chiều như BERT.

### 5.5. Encoder-decoder Transformer

Trong kiến trúc encoder-decoder:

- Encoder tạo contextual states từ chuỗi nguồn, thường có thể nhìn cả chuỗi nguồn.
- Decoder tự attention nhân quả trên chuỗi đích đã sinh.
- Cross-attention cho decoder truy cập encoder memory.

Do đó, hidden state ở encoder và decoder có ngữ cảnh khác nhau dù cùng thuộc một mô hình Transformer.

## 6. So sánh contextual embedding từ mạng tuần tự và Transformer

| Tiêu chí | RNN/LSTM một chiều | BiLSTM | Transformer encoder | Transformer decoder nhân quả |
| --- | --- | --- | --- | --- |
| Ngữ cảnh token | Trái | Trái và phải | Thường hai chiều | Chỉ trái và hiện tại |
| Xử lý theo thời gian | Tuần tự | Hai lượt tuần tự | Có thể song song theo vị trí trong tầng | Causal theo vị trí khi train/inference |
| Phụ thuộc xa | Có thể khó trên chuỗi dài | Có cải thiện nhưng vẫn tuần tự | Attention kết nối trực tiếp các vị trí hợp lệ | Attention kết nối các vị trí quá khứ |
| Streaming | Phù hợp với mô hình một chiều | Không trực tiếp do cần chiều phải | Encoder thường cần toàn đoạn | Phù hợp sinh từng bước với KV cache |
| Chi phí attention | Không có ma trận attention chuẩn trong RNN cơ bản | Không có ma trận attention chuẩn trong BiLSTM cơ bản | Global attention thường bậc hai theo số token | Global causal attention cũng có tương tác bậc hai khi xử lý prompt |
| Ví dụ | RNN/LSTM LM | BiLSTM/ELMo | BERT | GPT |

Không có kiến trúc tốt nhất cho mọi tình huống. BiLSTM có thể là baseline mạnh, gọn và dễ huấn luyện cho chuỗi vừa phải. Transformer tận dụng tính toán song song và attention linh hoạt, nhưng thường cần tài nguyên và dữ liệu/recipe phù hợp. Decoder nhân quả là lựa chọn tự nhiên cho sinh chuỗi; encoder hai chiều thường phù hợp cho feature extraction trên toàn văn bản.

## 7. Contextual token embedding không đồng nghĩa sentence embedding

### 7.1. Token embedding

Một encoder thường trả về:

\[
H=[h_1,\ldots,h_T]\in\mathbb R^{T\times D}.
\]

Mỗi \(h_i\) biểu diễn token ở vị trí \(i\), có chứa ngữ cảnh. Đây là đầu ra phù hợp cho tác vụ cần gán nhãn từng token như NER, POS tagging hoặc sequence labeling.

### 7.2. Sentence embedding

Sentence embedding là một vector duy nhất cho toàn câu/đoạn:

\[
z_{\mathrm{sent}}\in\mathbb R^D.
\]

Có thể tạo từ token embeddings bằng pooling hoặc một token đặc biệt. Tuy nhiên, việc lấy vector từ một encoder ngôn ngữ không tự động làm cho khoảng cách cosine giữa hai câu phản ánh tốt mức tương đồng ngữ nghĩa. Sentence representation cần được đánh giá theo mục tiêu sử dụng; nhiều mô hình sentence-transformer được fine-tune bằng objective tương phản hoặc objective chuyên biệt cho similarity/retrieval.

### 7.3. Các cách pooling thường gặp

**CLS pooling:** dùng hidden state của token [CLS] (nếu kiến trúc có token này và recipe được huấn luyện để dùng nó).

\[
z_{\mathrm{CLS}}=h_{\mathrm{CLS}}.
\]

**Mean pooling có mask:** trung bình hidden states của token hợp lệ:

\[
\boxed{
z_{\mathrm{mean}}=
\frac{\sum_{i=1}^{T}m_i h_i}
{\sum_{i=1}^{T}m_i},
}
\]

với \(m_i=1\) cho token hợp lệ, \(m_i=0\) cho padding/special tokens nếu quy ước pooling loại chúng.

**Max pooling:** lấy giá trị lớn nhất theo từng chiều trong các token hợp lệ. Cách này nhấn mạnh feature kích hoạt mạnh nhưng có thể nhạy với nhiễu.

**Last-token pooling:** dùng hidden state cuối cùng của decoder nhân quả, thường phù hợp với representation tại cuối prompt nếu mô hình và objective downstream được thiết kế tương ứng.

**Attention pooling:** học trọng số cho token rồi tổng hợp. Cần train pooling head trên dữ liệu downstream.

Không chọn pooling theo thói quen. Dùng đúng recipe của checkpoint hoặc so sánh các cách pooling trên validation.

### 7.4. Special tokens và padding

Các token như [CLS], [SEP], [BOS], [EOS] có vai trò theo tokenizer/kiến trúc. Khi mean pooling, cần quyết định có bao gồm chúng hay không. Padding tokens phải bị loại bằng attention mask. Nếu cộng cả padding vào trung bình, vector câu sẽ phụ thuộc độ dài padding của batch.

## 8. Tokenization, subword và ánh xạ về từ gốc

### 8.1. Token không nhất thiết là từ

Transformer hiện đại thường dùng subword tokenizer như WordPiece, BPE hoặc SentencePiece. Một từ có thể bị tách thành nhiều token con; một token cũng có thể tương ứng dấu câu hoặc khoảng trắng theo quy ước tokenizer.

Ví dụ minh họa:

```text
Văn bản:      "unbelievable"
Subwords:     ["un", "##believ", "##able"]
Hidden states: [h1, h2, h3]
```

Các mảnh trên chỉ minh họa một kiểu tokenizer; cách tách thực tế phụ thuộc vocabulary và tokenizer cụ thể.

### 8.2. Gộp subword thành biểu diễn từ

Nếu tác vụ yêu cầu một vector cho mỗi từ gốc, có thể:

- Lấy vector của subword đầu tiên.
- Lấy vector của subword cuối cùng.
- Mean pooling các subword thuộc từ.
- Max pooling hoặc học phép gộp.

Chọn quy tắc nhất quán giữa train và inference. Với NER, nhãn từ gốc cần được ánh xạ sang subword theo convention của dataset (ví dụ chỉ gán nhãn cho subword đầu, các subword tiếp theo dùng ignore hoặc nhãn I- theo scheme).

### 8.3. Token alignment

Khi dùng tokenizer, phải giữ ánh xạ từ ký tự/từ gốc sang token index. Fast tokenizers có thể cung cấp offset mapping để xác định span ký tự tương ứng với token. Với văn bản tiếng Việt, dấu cách không luôn tương đương ranh giới từ theo ngôn ngữ học; các từ ghép có thể gồm nhiều âm tiết cách nhau bằng khoảng trắng. Do đó, alignment cần theo annotation guideline của tác vụ, không suy ra ranh giới từ chỉ từ whitespace.

### 8.4. Truncation và sliding window

Mô hình có giới hạn chiều dài đầu vào. Nếu văn bản dài hơn, tokenizer có thể truncate, chia thành chunks hoặc dùng sliding window. Cắt bỏ phần cuối có thể làm mất bằng chứng cần thiết; overlap giữa cửa sổ giúp giữ ngữ cảnh gần biên nhưng có thể khiến một span xuất hiện nhiều lần. Cần quy tắc hợp nhất dự đoán và ánh xạ offset về văn bản gốc.

## 9. Trích xuất contextual embeddings bằng PyTorch

### 9.1. BiLSTM cho token embeddings

Ví dụ sau dùng embedding layer có thể học và BiLSTM. Đầu ra theo token có chiều \(2H\); hidden states cuối hai hướng được ghép thành sentence representation. Hàm nhận lengths để không cho LSTM xử lý phần padding như nội dung chuỗi.

```python
import torch
import torch.nn as nn
from torch.nn.utils.rnn import pack_padded_sequence, pad_packed_sequence


class BiLSTMContextEncoder(nn.Module):
    def __init__(
        self,
        vocab_size,
        embedding_dim,
        hidden_size,
        pad_id=0,
        num_layers=1,
        dropout=0.0,
    ):
        super().__init__()
        self.embedding = nn.Embedding(
            vocab_size, embedding_dim, padding_idx=pad_id
        )
        self.lstm = nn.LSTM(
            input_size=embedding_dim,
            hidden_size=hidden_size,
            num_layers=num_layers,
            batch_first=True,
            bidirectional=True,
            dropout=dropout if num_layers > 1 else 0.0,
        )

    def forward(self, token_ids, lengths):
        # token_ids: [B, T], lengths: [B]
        if lengths.ndim != 1 or lengths.shape[0] != token_ids.shape[0]:
            raise ValueError("lengths phải có shape [B]")
        if (lengths <= 0).any() or (lengths > token_ids.shape[1]).any():
            raise ValueError("Mỗi length phải nằm trong [1, T]")
        x = self.embedding(token_ids)
        packed = pack_padded_sequence(
            x,
            lengths.detach().cpu(),
            batch_first=True,
            enforce_sorted=False,
        )
        packed_out, (h_n, c_n) = self.lstm(packed)
        token_states, _ = pad_packed_sequence(
            packed_out,
            batch_first=True,
            total_length=token_ids.shape[1],
        )
        # Với tầng cuối: forward là h_n[-2], backward là h_n[-1].
        sentence_state = torch.cat([h_n[-2], h_n[-1]], dim=-1)
        return token_states, sentence_state


encoder = BiLSTMContextEncoder(
    vocab_size=20000,
    embedding_dim=128,
    hidden_size=96,
    pad_id=0,
)
ids = torch.tensor([
    [5, 9, 3, 0, 0],
    [8, 2, 7, 4, 6],
])
lengths = torch.tensor([3, 5])
token_states, sentence_state = encoder(ids, lengths)
print(token_states.shape)   # [2, 5, 192]
print(sentence_state.shape) # [2, 192]
```

Lưu ý:

- Với BiLSTM, vector token ở vị trí hợp lệ chứa cả ngữ cảnh trái và phải.
- Padding positions trong tensor sau unpack không phải contextual states hợp lệ; luôn dùng lengths/mask khi pooling hoặc tính loss.
- Với nhiều tầng, PyTorch áp dụng dropout giữa các tầng khi num_layers > 1; không phải dropout trên recurrent connections.
- Nếu dùng pretrained static embeddings, có thể khởi tạo trọng số embedding rồi quyết định đóng băng hay fine-tune.

### 9.2. Mean pooling an toàn với padding

```python
import torch


def masked_mean_pool(token_states, attention_mask):
    # token_states: [B, T, D], attention_mask: [B, T]
    mask = attention_mask.to(
        device=token_states.device, dtype=token_states.dtype
    ).unsqueeze(-1)
    summed = (token_states * mask).sum(dim=1)
    counts = mask.sum(dim=1).clamp_min(1.0)
    return summed / counts


states = torch.randn(2, 5, 192)
mask = torch.tensor([
    [1, 1, 1, 0, 0],
    [1, 1, 1, 1, 1],
])
sentence_vectors = masked_mean_pool(states, mask)
print(sentence_vectors.shape)  # [2, 192]
```

Nếu muốn loại special tokens, tạo pooling mask riêng từ attention mask bằng cách loại đúng vị trí special tokens. Không dùng token ID của padding làm mask nếu tokenizer có nhiều loại special tokens hoặc padding side thay đổi.

## 10. Trích xuất contextual embeddings từ Transformer pretrained

### 10.1. Dùng AutoTokenizer và AutoModel

Ví dụ dùng thư viện Hugging Face Transformers với một checkpoint BERT đa ngôn ngữ. Cần cài package phù hợp và tải checkpoint theo chính sách môi trường trước khi chạy:

```python
import torch
from transformers import AutoTokenizer, AutoModel


checkpoint = "bert-base-multilingual-cased"
tokenizer = AutoTokenizer.from_pretrained(checkpoint)
model = AutoModel.from_pretrained(
    checkpoint,
    output_hidden_states=True,
)
model.eval()

texts = [
    "Con đường dẫn vào làng rất quanh co.",
    "Mẹ cho thêm đường vào tách trà.",
]
batch = tokenizer(
    texts,
    padding=True,
    truncation=True,
    max_length=128,
    return_tensors="pt",
)

with torch.inference_mode():
    outputs = model(**batch)

token_embeddings = outputs.last_hidden_state
attention_mask = batch["attention_mask"]
sentence_embeddings = masked_mean_pool(
    token_embeddings, attention_mask
)

print(token_embeddings.shape)   # [B, T, hidden_size]
print(sentence_embeddings.shape) # [B, hidden_size]
```

Đây là cách trích xuất feature, chưa phải sentence embedding được tối ưu riêng cho semantic similarity. Với BERT checkpoint thông thường, masked mean pooling là baseline có thể thử; trong ví dụ này attention mask giữ cả [CLS] và [SEP], nên hai special tokens cũng được tính vào trung bình. Nếu muốn loại chúng, tạo pooling mask riêng. Cần đánh giá trên tác vụ mục tiêu.

### 10.2. Lấy hidden states ở nhiều tầng

Khi bật output_hidden_states, nhiều model trả về tuple gồm embedding output và hidden states sau từng layer. Số phần tử thường là số Transformer layers cộng một biểu diễn đầu vào, nhưng chi tiết phụ thuộc kiến trúc. Với một số model, last_hidden_state có thể trải qua xử lý riêng nên không nhất thiết đồng nhất tuyệt đối với phần tử cuối của hidden_states; kiểm tra tài liệu model cụ thể:

```python
with torch.inference_mode():
    outputs = model(**batch)

all_layers = outputs.hidden_states
print("Number of returned states:", len(all_layers))
for layer_index, state in enumerate(all_layers):
    print(layer_index, state.shape)
```

Có thể so sánh:

- Tầng cuối.
- Một tầng giữa.
- Mean của một nhóm tầng.
- Tổ hợp có trọng số học được.

Không giả định tầng cuối luôn tốt nhất cho mọi tác vụ. Hãy chọn layer bằng validation hoặc theo recipe của checkpoint, tránh lựa chọn bằng test.

### 10.3. Token embeddings và subword alignment

Để giữ offset mapping:

```python
encoded = tokenizer(
    "Con đường dẫn vào làng.",
    return_offsets_mapping=True,
    return_tensors="pt",
)
offsets = encoded.pop("offset_mapping")[0].tolist()
model_inputs = {
    key: value for key, value in encoded.items()
    if key in tokenizer.model_input_names
}

with torch.inference_mode():
    outputs = model(**model_inputs)

states = outputs.last_hidden_state[0]
for token_id, offset, state in zip(
    encoded["input_ids"][0].tolist(), offsets, states
):
    token_text = tokenizer.convert_ids_to_tokens(token_id)
    print(token_text, offset, tuple(state.shape))
```

Offset mapping thường chỉ có ở fast tokenizer. Special tokens có offset rỗng hoặc vị trí đặc biệt theo tokenizer. Khi map dự đoán về ký tự gốc, phải giữ nguyên chuỗi đầu vào và không giả định token index tương ứng trực tiếp một từ cách nhau bằng dấu cách.

### 10.4. Trích xuất biểu diễn từ token cuối của decoder

Với decoder nhân quả, hidden state ở token cuối hợp lệ của prompt chứa thông tin từ prefix đã đọc. Khi batch có padding bên phải, index cuối hợp lệ là length minus one; nếu padding bên trái, vị trí cuối hợp lệ thường là vị trí cuối tensor. Phải dùng attention mask và quy ước padding thực tế, không lấy cứng cột cuối cho mọi batch.

## 11. Fine-tuning hay feature extraction?

### 11.1. Feature extraction (đóng băng encoder)

Đóng băng pretrained encoder và chỉ huấn luyện head downstream:

- Ít tham số được cập nhật.
- Tiết kiệm optimizer state và giảm nguy cơ overfit khi dữ liệu ít.
- Dễ so sánh các biểu diễn pretrained.
- Có thể không thích nghi đủ với miền dữ liệu khác biệt.

### 11.2. Fine-tuning toàn bộ

Cho phép gradient cập nhật encoder:

- Có thể thích nghi biểu diễn với nhãn và miền dữ liệu.
- Cần chọn learning rate cẩn thận, thường thấp hơn cho backbone so với head.
- Tốn bộ nhớ optimizer/activation và dễ overfit nếu dữ liệu ít.
- Cần kiểm soát catastrophic forgetting và tính ổn định.

### 11.3. Partial fine-tuning và parameter-efficient tuning

Có thể mở một số layer cuối, dùng adapters hoặc LoRA để giảm số tham số trainable. Những cách này hữu ích khi tài nguyên hạn chế hoặc cần quản lý nhiều tác vụ trên cùng backbone. Kết quả phụ thuộc vị trí adapter, rank, target modules và recipe; cần ghi rõ khi báo cáo.

### 11.4. So sánh công bằng

Khi so BiLSTM, ELMo, BERT và GPT:

- Dùng cùng train/validation/test split.
- Ghi checkpoint và nguồn pretraining.
- So sánh cùng loại input và quy tắc tokenization/alignment phù hợp.
- Phân biệt frozen features với full fine-tuning.
- Báo số tham số trainable, compute, latency và memory.
- Dùng cùng metric và quy tắc chọn checkpoint.
- Chạy nhiều seed nếu kết luận cần độ ổn định.

Không thể quy chênh lệch chất lượng cho kiến trúc nếu đồng thời thay dữ liệu pretraining, tokenizer, độ lớn mô hình, dữ liệu downstream và ngân sách huấn luyện mà không kiểm soát.

## 12. Đánh giá chất lượng contextual embeddings

### 12.1. Đánh giá theo tác vụ downstream

Đây thường là cách kiểm tra thực tế nhất: contextual embeddings có giúp cải thiện tác vụ mà hệ thống cần làm hay không?

| Tác vụ | Đơn vị dự đoán | Metric có thể dùng |
| --- | --- | --- |
| Text classification | Câu/đoạn | Accuracy, macro-F1, AUROC khi phù hợp |
| NER/POS tagging | Token hoặc span | Entity-level F1, token F1/accuracy |
| Extractive QA | Span | Exact Match, token F1 |
| Semantic similarity | Cặp câu | Spearman/Pearson, task-specific score |
| Retrieval | Query-document | Recall@k, MRR, nDCG |
| Language modeling | Token kế tiếp | Cross-entropy, perplexity |

Metric phải phù hợp với cách sử dụng. Accuracy có thể gây hiểu lầm khi lớp mất cân bằng; token accuracy có thể che khuất lỗi span trong NER.

### 12.2. Intrinsic evaluation

Một số phép đo trực tiếp trên embedding:

- Tương đồng cosine giữa các lần xuất hiện của từ.
- Khả năng phân cụm theo nghĩa hoặc sense.
- Word/sentence similarity benchmark.
- Probing tasks để kiểm tra thông tin cú pháp/ngữ nghĩa có thể đọc ra từ vector.

Intrinsic score không nhất thiết dự báo tốt downstream performance. Kết quả probing cũng phụ thuộc độ mạnh của probe và nguy cơ probe học thay phần biểu diễn.

### 12.3. Kiểm tra biểu diễn đa nghĩa

Với một từ xuất hiện trong hai ngữ cảnh khác nhau:

1. Trích vector tại vị trí tương ứng.
2. Chuẩn hóa vector nếu dùng cosine similarity.
3. So sánh với các lần xuất hiện cùng nghĩa và khác nghĩa.
4. Xem phân cụm trên nhiều ví dụ, không chỉ hai câu.

Nếu vector cùng nghĩa gần nhau hơn vector khác nghĩa, đó là bằng chứng biểu diễn có phân biệt ngữ cảnh trong tập ví dụ; chưa đủ để kết luận mô hình hiểu nghĩa theo cách con người.

### 12.4. Layer-wise analysis

Có thể đánh giá hidden states ở từng tầng bằng cùng một downstream probe hoặc linear classifier. Dùng cùng split, cùng regularization và cùng ngân sách tuning để tránh tầng được tuning nhiều hơn có lợi thế không công bằng.

## 13. Những giới hạn và lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Cùng từ luôn có vector giống nhau | Đang lấy static embedding hoặc cache theo word type | Kiểm tra pipeline và token positions |
| Contextual vector thay đổi không hợp lý | Context bị truncate, mask sai hoặc input khác | So token IDs, attention mask và văn bản |
| Vector câu phụ thuộc padding | Mean pooling không mask padding | Dùng masked pooling |
| BERT CLS không tốt cho similarity | Checkpoint chưa được huấn luyện cho sentence similarity | So mean pooling hoặc sentence-transformer |
| NER lệch nhãn | Subword-to-word alignment sai | Kiểm tra offsets và label expansion |
| Vector token không khớp từ gốc | Tokenizer chia một từ thành nhiều subword | Xác định quy tắc pooling subword |
| BiLSTM dùng thông tin tương lai trong tác vụ streaming | Dùng chiều backward | Chọn encoder một chiều/causal |
| Decoder bị leakage | Mask causal hoặc target shift sai | Perturbation test và audit mask |
| Chất lượng thấp trên miền chuyên ngành | Domain shift, thuật ngữ/OOV, pretraining mismatch | Đánh giá theo domain và thử domain adaptation |
| So sánh mô hình thiếu công bằng | Khác checkpoint, split, tokenization hoặc compute | Ghi config và kiểm soát biến |

### 13.1. Leakage trong contextual embeddings

Nếu nhiệm vụ yêu cầu dự đoán tại thời điểm \(t\), không được trích embedding từ encoder hai chiều có nhìn token tương lai rồi dùng nó như feature causal. Với phân loại toàn câu, dùng ngữ cảnh hai chiều có thể hoàn toàn hợp lệ; với dự báo tuần tự hoặc streaming, nó có thể tạo leakage.

Leakage cũng có thể xảy ra do:

- Dùng dữ liệu test trong pretraining/fine-tuning có nhãn hoặc chọn hyperparameter.
- Chia train/test sau khi tạo các đoạn chồng lấp từ cùng tài liệu mà không nhóm theo nguồn.
- Tạo feature dùng thông tin ở tương lai.
- Dùng nhãn hoặc metadata đích trong preprocessing.

### 13.2. Context window và truncation

Contextual embedding chỉ phụ thuộc ngữ cảnh thực sự được encoder nhận. Nếu câu bị cắt, vector không thể sử dụng phần văn bản bị bỏ. Khi xử lý văn bản dài, cần kiểm tra độ dài, vị trí span, sliding window và cách hợp nhất feature.

### 13.3. Domain shift và ngôn ngữ

Checkpoint đa ngôn ngữ không bảo đảm chất lượng đồng đều trên mọi ngôn ngữ hoặc miền. Tiếng Việt có dấu, từ ghép, cách viết tắt, tên riêng và thuật ngữ chuyên ngành; tokenizer có thể chia các chuỗi này thành nhiều subword. Cần kiểm tra coverage, token fragmentation, hiệu năng theo nhóm dữ liệu và khả năng tổng quát hóa.

## 14. Quy trình thực hành chọn contextual representation

### 14.1. Xác định mục tiêu

Trước khi chọn encoder, hãy trả lời:

- Cần vector cho token, span, câu hay tài liệu?
- Có cần nhìn ngữ cảnh bên phải không?
- Tác vụ online/streaming hay xử lý toàn văn bản?
- Độ dài văn bản và giới hạn latency là bao nhiêu?
- Có checkpoint phù hợp ngôn ngữ/miền dữ liệu không?
- Có nhãn đủ để fine-tune hay cần frozen features?

### 14.2. Chọn baseline

Một lộ trình thực tế:

1. Baseline đơn giản: static embedding + BiLSTM hoặc bag-of-embeddings.
2. Contextual sequential: BiLSTM/ELMo nếu có checkpoint và tài nguyên phù hợp.
3. Transformer encoder: BERT-like cho tác vụ cần ngữ cảnh hai chiều.
4. Transformer decoder: GPT-like khi cần biểu diễn prefix hoặc sinh chuỗi nhân quả.
5. Sentence-transformer: khi mục tiêu chính là semantic similarity/retrieval.

Đây là lộ trình tham khảo. Nếu tác vụ và hệ thống đã có backbone pretrained, baseline hợp lý có thể là feature extraction từ checkpoint đó.

### 14.3. Đánh giá chi phí

Đo:

- Thời gian encode một batch và một tài liệu.
- Throughput theo token/giây.
- Latency p50/p95.
- Peak GPU/CPU memory.
- Kích thước vector và chi phí lưu trữ/index.
- Chi phí cập nhật embedding khi đổi checkpoint.

Với retrieval, nếu encoder thay đổi thì vector database/index thường phải tái tạo hoặc version hóa. Không chỉ so accuracy; phải tính chi phí vận hành và cập nhật.

### 14.4. Lưu trữ embedding có thể tái lập

Mỗi vector nên đi cùng metadata đủ để truy vết:

- Model/checkpoint revision.
- Tokenizer revision và preprocessing.
- Layer được lấy.
- Pooling rule.
- Text/document ID và span/token offsets.
- Context window, truncation và special-token policy.
- Dtype/normalization và thời điểm tạo embedding.

Nếu thay bất kỳ yếu tố nào trong số này, vector mới có thể không cùng không gian với vector cũ. Không nên trộn embedding từ hai checkpoint khác nhau trong cùng một similarity index nếu chưa có phép căn chỉnh/đánh giá phù hợp.

## 15. Bài tập tự kiểm tra

### Bài 1 — Static hay contextual?

Một hệ thống tra cứu embedding từ bảng từ vựng. Hai lần xuất hiện của token “đường” luôn nhận cùng vector dù câu khác nhau. Đây là loại biểu diễn nào? Muốn phân biệt hai nghĩa bằng biểu diễn phụ thuộc ngữ cảnh, cần thay đổi điều gì?

### Bài 2 — BiLSTM dimension

Một BiLSTM có hidden size 128 cho mỗi hướng. Vector contextual của một token có chiều bao nhiêu? Nếu chuỗi có 20 token, shape đầu ra token-level (batch size 4) là gì?

### Bài 3 — Ngữ cảnh trái/phải

Một tác vụ cần gán nhãn toàn câu sau khi đọc hết câu. BiLSTM có lợi thế gì so với LSTM một chiều? Một tác vụ dự báo streaming có nên dùng cùng biểu diễn BiLSTM không? Vì sao?

### Bài 4 — ELMo layer mixing

ELMo tạo biểu diễn bằng tổ hợp có trọng số các tầng. Vì sao một tác vụ có thể học trọng số tầng khác tác vụ khác? Trọng số này có phải xác suất từ loại hoặc xác suất nghĩa không?

### Bài 5 — BERT và GPT

Với token ở vị trí giữa câu, BERT encoder và GPT decoder có thể dùng những phần ngữ cảnh nào để tạo hidden state? Nêu một tình huống mà dùng encoder hai chiều cho feature sẽ gây leakage.

### Bài 6 — Mean pooling

Một batch có hai câu được pad đến chiều dài 5. Mask lần lượt là [1,1,1,0,0] và [1,1,1,1,1]. Vì sao phải dùng masked mean pooling? Viết công thức tổng quát.

### Bài 7 — Subword alignment

Tokenizer tách một từ gốc thành ba subword. Dataset NER chỉ gán nhãn ở cấp từ. Nêu hai cách ánh xạ nhãn/vector giữa subword và từ gốc, cùng một lỗi cần tránh.

### Bài 8 — Thiết kế đánh giá

Bạn cần tạo embedding cho tìm kiếm ngữ nghĩa tiếng Việt. Hãy đề xuất một quy trình so sánh BERT feature extraction, sentence-transformer và một baseline BiLSTM; nêu metric, pooling/alignment và chi phí cần đo.

### Đáp án và hướng tự đối chiếu

**Bài 1.** Đây là embedding tĩnh (lookup theo token ID). Cần đưa token vào encoder tuần tự hoặc Transformer để vector được tính từ ngữ cảnh, hoặc dùng contextual model pretrained.

**Bài 2.** Mỗi hướng có 128 chiều nên vector ghép có \(128+128=\boxed{256}\) chiều. Với batch size 4 và chuỗi dài 20, output token-level có shape \(\boxed{[4,20,256]}\).

**Bài 3.** BiLSTM kết hợp ngữ cảnh trái và phải, hữu ích khi gán nhãn toàn câu. Với streaming, chiều backward cần token tương lai nên gây trễ/leakage; dùng LSTM một chiều hoặc causal model.

**Bài 4.** Các tác vụ cần loại thông tin khác nhau; tác vụ cú pháp có thể hưởng lợi từ tầng khác tác vụ ngữ nghĩa. Trọng số tầng là hệ số trộn biểu diễn học được (thường qua softmax), không phải xác suất từ loại hay xác suất nghĩa.

**Bài 5.** BERT encoder có thể nhìn token hợp lệ ở cả trái và phải; GPT decoder chỉ nhìn prefix đến vị trí hiện tại. Nếu dự đoán một sự kiện tại thời điểm \(t\) nhưng dùng BERT trên toàn chuỗi có chứa tương lai sau \(t\), feature có thể rò rỉ thông tin tương lai.

**Bài 6.** Nếu lấy trung bình cả 5 vị trí, hai vector sẽ bị ảnh hưởng bởi số lượng padding khác nhau. Dùng:

\[
z=\frac{\sum_{i=1}^{T}m_i h_i}{\sum_{i=1}^{T}m_i},
\]

trong đó mask bằng 1 ở token hợp lệ và 0 ở padding (có thể loại special tokens bằng pooling mask riêng).

**Bài 7.** Có thể lấy vector subword đầu tiên làm đại diện từ hoặc mean pooling ba subword; khi train NER, chỉ gán nhãn ở subword đầu và mask loss ở các subword tiếp theo, hoặc mở rộng nhãn theo scheme đã quy định. Tránh lệch offset/token index, đặc biệt khi tokenizer thêm special tokens hoặc từ tiếng Việt gồm nhiều âm tiết.

**Bài 8.** Chia train/validation/test theo tài liệu hoặc nguồn để tránh rò rỉ; tạo query-positive/negative phù hợp; so BERT masked mean/CLS theo recipe, sentence-transformer theo pooling chuẩn và BiLSTM với sentence pooling; đo Recall@k, MRR hoặc nDCG cùng latency, throughput, memory và chi phí index. Giữ cùng dữ liệu, candidate set và quy tắc tuning; chọn bằng validation rồi đánh giá test độc lập. Với BERT, kiểm tra tokenizer/subword và pooling mask; với BiLSTM, xác định vocabulary, OOV và sentence pooling.

## 16. Checklist trước khi dùng contextual embedding

- [ ] Xác định cần token, span, sentence hay document embedding.
- [ ] Xác định mô hình có được phép dùng ngữ cảnh phải hay chỉ ngữ cảnh trái.
- [ ] Chọn checkpoint/tokenizer phù hợp ngôn ngữ, miền dữ liệu và tác vụ.
- [ ] Ghi rõ layer, special-token policy và pooling rule.
- [ ] Mask padding đúng khi pooling và tính loss.
- [ ] Giữ alignment giữa ký tự, từ gốc, subword và token index.
- [ ] Kiểm soát truncation, sliding windows và context length.
- [ ] Tránh future leakage trong dự báo/streaming.
- [ ] So sánh frozen features, partial fine-tuning và full fine-tuning công bằng.
- [ ] Đánh giá downstream bằng metric phù hợp, theo lớp/nhóm dữ liệu khi cần.
- [ ] Đo latency, throughput, memory và chi phí lưu trữ/index.
- [ ] Version hóa model, tokenizer, layer, pooling và preprocessing cùng embedding.

**Ghi nhớ:** Contextual embedding được tính từ token và ngữ cảnh mà kiến trúc được phép nhìn. RNN/LSTM tích lũy ngữ cảnh tuần tự; BiLSTM kết hợp hai hướng; ELMo trộn biểu diễn nhiều tầng của language model; Transformer tạo hidden states bằng self-attention và mask. Vector token chưa tự động là vector câu tốt cho tìm kiếm ngữ nghĩa: cần chọn pooling hoặc sentence encoder phù hợp và đánh giá theo downstream task. Luôn kiểm tra tokenization, alignment, padding, context window và nguy cơ leakage trước khi đưa embedding vào hệ thống thực tế.
