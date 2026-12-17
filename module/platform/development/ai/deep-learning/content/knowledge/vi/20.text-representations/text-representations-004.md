# Embedding lookup và học vector biểu diễn từ

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích cách chuyển token thành ID và dùng ID để tra cứu vector trong embedding matrix.
2. Xác định shape, số tham số và dung lượng bộ nhớ của một embedding table.
3. Diễn giải gradient cập nhật các hàng embedding tương ứng với token xuất hiện trong batch.
4. Phân biệt embedding được học cùng tác vụ downstream với embedding được học trước bằng Word2Vec, GloVe hoặc FastText.
5. Mô tả CBOW, Skip-gram và mục tiêu negative sampling để học vector từ từ ngữ cảnh.
6. Dùng PyTorch với Embedding/EmbeddingBag, padding mask và một vòng huấn luyện Skip-gram đơn giản.
7. Chọn cách pooling, xử lý từ ngoài từ vựng và đánh giá embedding phù hợp với dữ liệu, tác vụ.

Bài thuộc chương **Biểu diễn văn bản** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Với dữ liệu văn bản, embedding lookup là bước biến token ID rời rạc thành vector số thực để mạng nơ-ron có thể xử lý và học các quan hệ hữu ích giữa từ hoặc subword.

> **Ý chính:** Token ID là khóa tra cứu, không phải đại lượng có ý nghĩa số học. Embedding matrix là bảng vector có thể học; mỗi lần lookup lấy hàng ứng với ID. Các vector này có thể được học trực tiếp từ loss của tác vụ hoặc được tiền huấn luyện bằng mục tiêu dự đoán ngữ cảnh.

## 1. Từ văn bản đến token ID

Mạng nơ-ron không tra cứu trực tiếp một chuỗi ký tự như "học". Trước tiên, tokenizer chuyển văn bản thành các token; vocabulary ánh xạ mỗi token sang một số nguyên:

\[
\text{text}\rightarrow
[w_1,w_2,\ldots,w_T]\rightarrow
[i_1,i_2,\ldots,i_T].
\]

Ví dụ minh họa:

| Token | Token ID |
|---|---:|
| PAD | 0 |
| UNK | 1 |
| học | 17 |
| máy | 42 |
| học máy nếu tokenizer xem là một token | 83 |

ID trong ví dụ chỉ để minh họa. ID thực tế phụ thuộc tokenizer và phiên bản vocabulary.

### 1.1. Token ID chỉ là chỉ mục

Không nên hiểu ID 42 là "lớn hơn" hoặc "gần" ID 17 theo nghĩa ngữ nghĩa. Các ID chỉ dùng để chọn hàng trong bảng embedding. Nếu hoán đổi ID của hai token và đồng thời hoán đổi đúng các hàng embedding tương ứng, phép tính của mô hình không đổi.

Vì vậy, không nên đưa token ID vào một mô hình như feature số liên tục rồi giả định khoảng cách giữa ID mang ý nghĩa. Cách biểu diễn phù hợp là lookup vector hoặc một cơ chế embedding khác.

### 1.2. Vocabulary và tokenization

Vocabulary có thể gồm:

- Từ hoàn chỉnh (word-level).
- Subword như BPE hoặc WordPiece.
- Ký tự hoặc byte.
- Token đặc biệt như PAD, UNK, BOS, EOS, MASK.

Word-level vocabulary dễ diễn giải nhưng dễ gặp từ mới và có thể rất lớn. Subword vocabulary giảm vấn đề từ ngoài từ vựng bằng cách phân rã từ hiếm thành các đơn vị nhỏ hơn. Khi dùng subword, embedding table biểu diễn **token/subword**, không nhất thiết là từ hoàn chỉnh.

Tokenizer, thứ tự vocabulary và các special token phải được version hóa cùng mô hình. Dùng tokenizer khác với tokenizer lúc train có thể làm mọi ID tra cứu sai hàng.

## 2. Embedding matrix và phép lookup

Giả sử vocabulary có \(V\) token, embedding dimension là \(d\). Embedding matrix:

\[
\boxed{E\in\mathbb{R}^{V\times d}.}
\]

Mỗi hàng \(E_i\) là vector biểu diễn của token có ID \(i\):

\[
E_i=(e_{i,1},e_{i,2},\ldots,e_{i,d}).
\]

Với token ID \(i\), embedding lookup trả về:

\[
\boxed{e_i=E[i,:]\in\mathbb{R}^{d}.}
\]

Một chuỗi \(T\) token có ID \([i_1,\ldots,i_T]\) được chuyển thành:

\[
X_{\mathrm{emb}}=
\begin{bmatrix}
E[i_1,:]\\
E[i_2,:]\\
\vdots\\
E[i_T,:]
\end{bmatrix}
\in\mathbb{R}^{T\times d}.
\]

Với batch có padding:

\[
\boxed{
\text{IDs}:[B,T]\quad\longrightarrow\quad
\text{Embeddings}:[B,T,d].
}
\]

Trong đó \(B\) là batch size, \(T\) là độ dài tensor sau padding.

### 2.1. Lookup tương đương one-hot nhân ma trận

Có thể biểu diễn token ID \(i\) bằng one-hot vector \(x_i\in\mathbb{R}^{V}\), chỉ có một phần tử bằng 1:

\[
e_i=x_i^\top E.
\]

Ví dụ vocabulary có 5 token, token ID 2:

\[
x_2=[0,0,1,0,0].
\]

Nhân one-hot với embedding matrix sẽ chọn đúng hàng thứ 2 (nếu đánh số từ 0). Tuy nhiên, tạo one-hot đầy đủ rất tốn bộ nhớ và phép nhân không cần thiết; embedding lookup trực tiếp thực hiện thao tác chọn hàng.

### 2.2. Ví dụ số

Cho \(V=5\), \(d=3\):

\[
E=
\begin{bmatrix}
0.1&0.2&0.3\\
0.4&0.5&0.6\\
0.7&0.8&0.9\\
1.0&1.1&1.2\\
1.3&1.4&1.5
\end{bmatrix}.
\]

Với chuỗi ID \([2,0,3]\), lookup trả về:

\[
\begin{bmatrix}
0.7&0.8&0.9\\
0.1&0.2&0.3\\
1.0&1.1&1.2
\end{bmatrix}.
\]

Thứ tự vector đầu ra giữ nguyên thứ tự token đầu vào. Lookup không tự cộng, trung bình hoặc mã hóa thứ tự vị trí.

## 3. Shape, số tham số và bộ nhớ

Một embedding table có:

\[
\boxed{P_{\mathrm{embedding}}=Vd}
\]

tham số nếu không có vector phụ.

Dung lượng weights xấp xỉ:

\[
\boxed{M_{\mathrm{weights}}=Vd\,b\ \text{bytes},}
\]

với \(b\) là số bytes cho mỗi phần tử.

Ví dụ \(V=50.000\), \(d=300\):

\[
P=50.000\times300=15.000.000
\]

tham số. Nếu lưu FP32 (4 bytes):

\[
M=15.000.000\times4=60.000.000\ \text{bytes}
\approx57,2\ \text{MiB}.
\]

Nếu lưu FP16/BF16 (2 bytes), weights thô cần khoảng 30 MB theo đơn vị thập phân, chưa tính gradient, optimizer states, alignment và overhead.

### 3.1. Embedding table lớn có thể là nút thắt bộ nhớ

Khi vocabulary và embedding dimension tăng, số tham số tăng tuyến tính theo cả \(V\) và \(d\). Embedding table lớn có thể chiếm nhiều bộ nhớ dù mỗi lần lookup chỉ lấy một số hàng nhỏ.

Trong huấn luyện, ngoài weights còn có:

- Gradient của embedding rows.
- Optimizer states như moment của Adam.
- Activation của chuỗi sau lookup.
- Các bảng embedding khác nếu có nhiều loại token hoặc nhiều trường dữ liệu.

Trong hệ thống phân tán, embedding table có thể được shard theo vocabulary hoặc chiều embedding. Khi đó, lookup có thể cần giao tiếp để lấy vector từ shard sở hữu ID tương ứng.

## 4. Embedding lookup trong PyTorch

PyTorch cung cấp lớp nn.Embedding với hai tham số chính:

- num_embeddings: số hàng, thường bằng vocabulary size.
- embedding_dim: chiều vector.
- Input là tensor integer chứa token IDs.
- Output có thêm chiều embedding ở cuối.

~~~python
import torch
from torch import nn

vocab_size = 5
embedding_dim = 3

embedding = nn.Embedding(
    num_embeddings=vocab_size,
    embedding_dim=embedding_dim,
)

token_ids = torch.tensor([
    [2, 0, 3],
    [1, 4, 0],
], dtype=torch.long)

vectors = embedding(token_ids)

print("IDs:", token_ids.shape)       # [2, 3]
print("Vectors:", vectors.shape)     # [2, 3, 3]
print("Token 2:", vectors[0, 0])     # Hàng E[2]
~~~

Input IDs phải nằm trong khoảng từ 0 đến num_embeddings - 1. ID âm hoặc ID lớn hơn vocabulary size sẽ gây lỗi index. PyTorch thường yêu cầu input dạng integer, phổ biến là torch.long.

### 4.1. Tra cứu một token và một batch

~~~python
single_id = torch.tensor(17, dtype=torch.long)
single_vector = embedding(single_id)
# Shape: [embedding_dim]

sentence_ids = torch.tensor([2, 0, 3], dtype=torch.long)
sentence_vectors = embedding(sentence_ids)
# Shape: [sequence_length, embedding_dim]

batch_ids = torch.tensor([
    [2, 0, 3],
    [1, 4, 0],
], dtype=torch.long)
batch_vectors = embedding(batch_ids)
# Shape: [batch_size, sequence_length, embedding_dim]
~~~

Lookup hoạt động trên từng phần tử ID và giữ lại các chiều batch/sequence ban đầu, sau đó nối thêm chiều embedding.

## 5. Padding và từ ngoài vocabulary

### 5.1. PAD không phải token nội dung

Batch thường chứa các câu có độ dài khác nhau. Để gom thành tensor chữ nhật, câu ngắn được thêm PAD:

~~~text
[học, máy, rất, thú_vị]
[học, sâu, PAD, PAD]
~~~

PAD chỉ đánh dấu vị trí không có token thật. Không nên để mô hình coi PAD như một từ có nội dung.

PyTorch hỗ trợ padding_idx:

~~~python
PAD_ID = 0
embedding = nn.Embedding(
    num_embeddings=10000,
    embedding_dim=128,
    padding_idx=PAD_ID,
)
~~~

Hàng tại padding_idx không được cập nhật bởi gradient của embedding lookup. Tuy vậy, các lớp sau vẫn có thể tạo activation khác 0 từ bias, normalization hoặc residual; do đó cần mask padding khi tính pooling, attention và loss nếu tác vụ yêu cầu.

### 5.2. UNK và OOV

OOV (out-of-vocabulary) là token không có trong vocabulary. Một cách xử lý là ánh xạ token đó về UNK:

\[
\text{token không có trong vocab}\rightarrow\mathrm{UNK}.
\]

Điều này tránh lỗi index nhưng làm mất thông tin khác biệt giữa các từ mới. Nếu nhiều token khác nhau đều thành UNK, mô hình chỉ học một vector chung cho chúng.

### 5.3. Subword giảm OOV

Với tokenizer subword, từ mới có thể được tách thành các mảnh đã có trong vocabulary. Cách này giúp tận dụng cấu trúc chính tả/hình thái nhưng cần lưu ý:

- Một từ có thể thành nhiều token nên độ dài chuỗi tăng.
- Embedding của từng subword không phải vector riêng cho toàn từ.
- Tokenizer phải giống nhau giữa train và inference.
- Các từ cùng gốc có thể chia sẻ một số subword nhưng không đảm bảo ngữ nghĩa hoàn toàn giống nhau.

## 6. Gradient cập nhật embedding như thế nào?

Embedding matrix là tham số học được. Giả sử loss là \(\mathcal L\), gradient của hàng \(i\):

\[
\frac{\partial\mathcal L}{\partial E_i}.
\]

Nếu token ID \(i\) không xuất hiện trong batch và không được sử dụng ở một nhánh khác, lookup của batch không tạo gradient trực tiếp cho hàng đó. Các hàng được truy cập nhận gradient từ loss thông qua các phép tính phía sau.

Với một token xuất hiện nhiều lần, gradient từ các vị trí đó được cộng dồn vào cùng hàng embedding trước bước optimizer update.

### 6.1. Trực giác bằng one-hot

Vì \(e_i=x_i^\top E\), gradient theo E có dạng outer product giữa one-hot \(x_i\) và gradient theo vector \(e_i\). One-hot chỉ có một vị trí khác 0, nên chỉ hàng tương ứng token nhận gradient trực tiếp.

Trong một batch có nhiều token, gradient là tổng đóng góp từ các lần xuất hiện. Optimizer sau đó cập nhật các hàng có gradient.

### 6.2. Dense gradient và sparse gradient

Mặc định, một số cấu hình embedding tạo gradient biểu diễn dạng dense dù chỉ một phần hàng có giá trị khác 0. sparse=True có thể tạo sparse gradient để tiết kiệm một số chi phí khi vocabulary rất lớn.

Không phải mọi optimizer đều hỗ trợ sparse gradients. Cần kiểm tra optimizer tương thích; các lựa chọn thường được dùng cho sparse embedding gồm SGD, SparseAdam hoặc Adagrad trong các điều kiện hỗ trợ tương ứng. Không bật sparse=True một cách tùy tiện trong mô hình đang dùng optimizer không hỗ trợ.

## 7. Embedding được học từ đâu?

Có hai con đường phổ biến:

### 7.1. Học embedding cùng tác vụ downstream

Embedding được khởi tạo ban đầu rồi tối ưu cùng mô hình qua loss của tác vụ:

\[
\text{token IDs}\rightarrow E\rightarrow
\text{encoder/classifier}\rightarrow
\mathcal L_{\mathrm{task}}.
\]

Gradient từ task loss truyền ngược qua các lớp về những hàng embedding đã dùng.

Ví dụ phân loại cảm xúc:

1. Tra cứu vector cho mỗi token.
2. Gộp các vector trong câu.
3. Đưa vector câu qua classifier.
4. Tính cross entropy với nhãn cảm xúc.
5. Cập nhật classifier và embedding table.

Ưu điểm là embedding được tối ưu cho mục tiêu cụ thể. Hạn chế là dữ liệu task nhỏ có thể không đủ để học vector tốt cho token hiếm; embedding có thể chuyên biệt hóa quá mức cho domain.

### 7.2. Pretrained word embeddings

Embedding có thể được học trước trên corpus lớn bằng mục tiêu tự giám sát, sau đó nạp vào mô hình downstream. Các phương pháp tiêu biểu:

- Word2Vec: CBOW và Skip-gram.
- GloVe: khai thác thống kê đồng xuất hiện toàn cục.
- FastText: biểu diễn từ dựa trên các character n-grams.

Sau khi nạp, có thể:

- **Freeze:** giữ embedding cố định, không cập nhật.
- **Fine-tune:** cho phép gradient cập nhật embedding trên task.
- **Partial fine-tuning:** chỉ cập nhật một phần hoặc dùng learning rate nhỏ hơn.

Không có lựa chọn luôn tốt nhất. Freeze giảm số tham số cần tối ưu và có thể ổn định khi task data ít; fine-tune giúp thích nghi domain nhưng có nguy cơ làm mất một phần kiến thức đã học trước.

## 8. Word2Vec: học vector từ ngữ cảnh

Word2Vec học embedding bằng cách khai thác quan hệ giữa từ và ngữ cảnh xuất hiện gần nó trong corpus. Hai kiến trúc kinh điển là CBOW và Skip-gram.

### 8.1. CBOW (Continuous Bag of Words)

CBOW dự đoán từ trung tâm dựa trên các từ ngữ cảnh xung quanh:

\[
(w_{t-c},\ldots,w_{t-1},w_{t+1},\ldots,w_{t+c})
\rightarrow w_t.
\]

Ví dụ câu:

> Mô hình học biểu diễn từ trong văn bản.

Nếu từ trung tâm là "biểu", ngữ cảnh cửa sổ có thể gồm "học", "diễn", "từ" tùy kích thước window và quy tắc tokenization. CBOW gộp các vector context (thường bằng tổng hoặc trung bình) rồi dự đoán từ trung tâm.

CBOW thường hiệu quả khi từ xuất hiện nhiều và dự đoán từ trung tâm từ nhiều context.

### 8.2. Skip-gram

Skip-gram làm chiều ngược lại: lấy từ trung tâm để dự đoán các từ ngữ cảnh:

\[
w_t\rightarrow
(w_{t-c},\ldots,w_{t-1},w_{t+1},\ldots,w_{t+c}).
\]

Với cùng ví dụ, từ trung tâm "biểu" được dùng để dự đoán các từ xuất hiện xung quanh. Skip-gram tạo nhiều cặp center-context từ một câu.

Skip-gram thường hữu ích với từ hiếm vì mỗi lần xuất hiện có thể tạo nhiều cặp huấn luyện; chi phí và chất lượng còn phụ thuộc window, negative sampling và corpus.

### 8.3. So sánh CBOW và Skip-gram

| Tiêu chí | CBOW | Skip-gram |
|---|---|---|
| Đầu vào | Các từ ngữ cảnh | Từ trung tâm |
| Mục tiêu | Dự đoán từ trung tâm | Dự đoán từ ngữ cảnh |
| Tổ chức context | Gộp các vector context | Mỗi center tạo các cặp center-context |
| Từ phổ biến | Thường học hiệu quả | Cũng học được từ context phong phú |
| Từ hiếm | Có thể ít ví dụ làm target | Một lần xuất hiện tạo nhiều cặp context |
| Chi phí | Phụ thuộc số context và output objective | Có thể nhiều cặp hơn, nhất là window lớn |

## 9. Negative sampling trong Skip-gram

Nếu dùng softmax đầy đủ trên vocabulary, mỗi cặp center-context cần tính score với mọi \(V\) từ:

\[
P(o\mid c)=
\frac{\exp(u_o^\top v_c)}
{\sum_{w=1}^{V}\exp(u_w^\top v_c)}.
\]

Với vocabulary lớn, phép tính này tốn chi phí. **Negative sampling** thay bài toán nhiều lớp bằng phân loại nhị phân trên:

- Một cặp positive \((c,o)\) thực sự xuất hiện trong corpus.
- \(K\) cặp negative \((c,n_j)\) được lấy mẫu từ phân phối nhiễu.

Gọi \(v_c\) là input embedding của center, \(u_o\) là output embedding của context. Mục tiêu cho một positive pair:

\[
\boxed{
\mathcal L(c,o)=
-\log\sigma(u_o^\top v_c)
-\sum_{j=1}^{K}
\log\sigma(-u_{n_j}^\top v_c).
}
\]

Trong đó \(\sigma\) là sigmoid. Mô hình học tăng score cho cặp thật và giảm score cho cặp negative.

### 9.1. Phân phối lấy negative

Một lựa chọn kinh điển là:

\[
P_n(w)=\frac{f(w)^{3/4}}
{\sum_{v\in V}f(v)^{3/4}},
\]

trong đó \(f(w)\) là tần suất từ. Số mũ \(3/4\) làm phân phối bớt tập trung vào các từ cực phổ biến so với lấy mẫu trực tiếp theo tần suất.

Trong triển khai, cần cân nhắc tránh lấy đúng positive context làm negative của cùng mẫu. Có thể dùng alias table hoặc multinomial sampler để lấy mẫu hiệu quả.

### 9.2. Input embedding và output embedding

Skip-gram thường dùng hai bảng:

- Input embeddings \(V_{\mathrm{in}}\in\mathbb R^{V\times d}\).
- Output embeddings \(V_{\mathrm{out}}\in\mathbb R^{V\times d}\).

Khi tính score, lấy vector center từ bảng input và vector context/negative từ bảng output. Sau huấn luyện, người ta có thể dùng input embeddings, output embeddings hoặc một cách kết hợp (ví dụ trung bình) tùy mục đích.

Do đó, số tham số Word2Vec Skip-gram với hai bảng là xấp xỉ \(2Vd\), chưa tính các thành phần khác.

## 10. PyTorch: huấn luyện Skip-gram với negative sampling

Đoạn code sau minh họa phần model và loss. Đầu vào là các cặp positive center-context đã được tạo từ corpus; negative IDs được lấy từ phân phối đã chuẩn bị. Trong dự án thực tế, nên xây sampler theo unigram^0.75, lọc PAD và kiểm soát việc lấy trùng positive context.

~~~python
import torch
from torch import nn
import torch.nn.functional as F


class SkipGramNS(nn.Module):
    def __init__(self, vocab_size, embedding_dim):
        super().__init__()
        self.input_embeddings = nn.Embedding(vocab_size, embedding_dim)
        self.output_embeddings = nn.Embedding(vocab_size, embedding_dim)

        nn.init.uniform_(
            self.input_embeddings.weight,
            -0.5 / embedding_dim,
            0.5 / embedding_dim,
        )
        nn.init.zeros_(self.output_embeddings.weight)

    def forward(self, center_ids, positive_ids, negative_ids):
        # center_ids:   [B]
        # positive_ids: [B]
        # negative_ids: [B, K]
        center = self.input_embeddings(center_ids)       # [B, D]
        positive = self.output_embeddings(positive_ids)  # [B, D]
        negative = self.output_embeddings(negative_ids)  # [B, K, D]

        positive_score = (center * positive).sum(dim=-1)  # [B]
        negative_score = torch.bmm(
            negative, center.unsqueeze(-1)
        ).squeeze(-1)                                     # [B, K]

        positive_loss = F.logsigmoid(positive_score)
        negative_loss = F.logsigmoid(-negative_score).sum(dim=-1)
        return -(positive_loss + negative_loss).mean()


vocab_size = 10000
embedding_dim = 100
num_negatives = 5
batch_size = 32

model = SkipGramNS(vocab_size, embedding_dim)
optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)

# Dữ liệu minh họa: thay bằng positive pairs tạo từ corpus thật.
center_ids = torch.randint(0, vocab_size, (batch_size,))
positive_ids = torch.randint(0, vocab_size, (batch_size,))
negative_ids = torch.randint(
    0, vocab_size, (batch_size, num_negatives)
)

model.train()
optimizer.zero_grad(set_to_none=True)
loss = model(center_ids, positive_ids, negative_ids)
loss.backward()
optimizer.step()

print("loss:", float(loss.detach()))
print("input embedding table:", model.input_embeddings.weight.shape)
~~~

Các ID ngẫu nhiên trong đoạn code chỉ giúp kiểm tra shape và vòng cập nhật; chúng **không tạo ra corpus hay kết quả embedding có ý nghĩa ngôn ngữ**. Muốn huấn luyện thực tế phải tạo positive pairs từ văn bản và lấy negative IDs từ phân phối nhiễu đã định nghĩa.

### 10.1. Tạo positive pairs từ cửa sổ ngữ cảnh

~~~python
def make_skipgram_pairs(token_ids, window_size):
    pairs = []
    for center_pos, center_id in enumerate(token_ids):
        left = max(0, center_pos - window_size)
        right = min(len(token_ids), center_pos + window_size + 1)
        for context_pos in range(left, right):
            if context_pos == center_pos:
                continue
            pairs.append((center_id, token_ids[context_pos]))
    return pairs


example_ids = [10, 21, 15, 33, 42]
pairs = make_skipgram_pairs(example_ids, window_size=2)
print(pairs)
~~~

Đây là cửa sổ đối xứng cố định. Word2Vec có thể dùng dynamic window, subsampling từ phổ biến và các quy tắc tiền xử lý khác. Khi xây dữ liệu, không tạo context vượt qua ranh giới câu/tài liệu nếu tác vụ định nghĩa cửa sổ theo câu.

## 11. Dùng embedding cho tác vụ downstream

Embedding thường là bước đầu của mô hình phân loại văn bản. Một ví dụ đơn giản là lấy trung bình các vector token hợp lệ rồi đưa qua classifier.

~~~python
import torch
from torch import nn


class MeanEmbeddingClassifier(nn.Module):
    def __init__(self, vocab_size, embedding_dim, num_classes, pad_id=0):
        super().__init__()
        self.embedding = nn.Embedding(
            vocab_size, embedding_dim, padding_idx=pad_id
        )
        self.classifier = nn.Linear(embedding_dim, num_classes)
        self.pad_id = pad_id

    def forward(self, token_ids):
        # token_ids: [B, T]
        mask = token_ids.ne(self.pad_id)             # [B, T]
        vectors = self.embedding(token_ids)          # [B, T, D]
        vectors = vectors * mask.unsqueeze(-1)       # bỏ PAD khỏi tổng
        summed = vectors.sum(dim=1)                  # [B, D]
        lengths = mask.sum(dim=1, keepdim=True).clamp_min(1)
        pooled = summed / lengths                    # mean trên token thật
        return self.classifier(pooled)                # [B, num_classes]


model = MeanEmbeddingClassifier(
    vocab_size=20000,
    embedding_dim=128,
    num_classes=3,
    pad_id=0,
)
batch_ids = torch.tensor([
    [12, 45, 71, 0],
    [23, 88, 0, 0],
])
logits = model(batch_ids)
print(logits.shape)  # [2, 3]
~~~

Mean pooling không giữ thứ tự từ. Hai câu có cùng tập token nhưng thứ tự khác nhau có thể tạo vector trung bình giống nhau. Đây là baseline đơn giản, phù hợp làm mốc so sánh, nhưng không thay thế encoder có khả năng mô hình hóa thứ tự và quan hệ phụ thuộc.

### 11.1. EmbeddingBag

PyTorch có nn.EmbeddingBag để tra cứu và gộp embedding của các token trong mỗi mẫu mà không nhất thiết tạo tensor trung gian đầy đủ [B,T,D]. Các mode phổ biến:

- sum: cộng vector.
- mean: lấy trung bình.
- max: lấy cực đại theo từng chiều.

EmbeddingBag hữu ích cho mô hình bag-of-words hoặc phân loại văn bản nhẹ. Nếu cần vị trí token, attention hoặc RNN/Transformer, cần giữ lại chuỗi embedding thay vì gộp ngay.

## 12. Từ static embeddings đến contextual embeddings

Word2Vec, GloVe và FastText thường tạo **static embedding**: cùng một token ID tra cứu cùng một vector bất kể ngữ cảnh.

Ví dụ từ "đường" trong:

- "Con đường trước nhà rất rộng."
- "Tôi cho thêm đường vào cà phê."

Static embedding dùng cùng vector cho hai lần xuất hiện, nên không thể biểu diễn trực tiếp hai nghĩa khác nhau chỉ bằng lookup.

Transformer contextual hóa token qua self-attention và các layer tiếp theo:

\[
H^{(0)}=E[\text{token IDs}]+P,
\]

\[
H^{(\ell+1)}=
\operatorname{TransformerBlock}(H^{(\ell)}).
\]

Vector cuối của token phụ thuộc các token xung quanh. Vì vậy cần phân biệt:

- **Embedding table:** vector tra cứu ban đầu, thường cố định theo token ID.
- **Contextual representation:** vector sau khi đi qua encoder/layers, thay đổi theo ngữ cảnh.

Trong mô hình Transformer, embedding table vẫn là bước quan trọng, nhưng không phải toàn bộ biểu diễn cuối cùng.

## 13. Các lựa chọn biểu diễn và cách đánh giá

### 13.1. Word2Vec, GloVe và FastText

| Phương pháp | Tín hiệu học | Điểm mạnh | Hạn chế |
|---|---|---|---|
| Word2Vec CBOW | Dự đoán từ trung tâm từ context | Đơn giản, hiệu quả với corpus lớn | Static; không trực tiếp phân biệt nghĩa theo ngữ cảnh |
| Word2Vec Skip-gram | Dự đoán context từ từ trung tâm | Có thể học tốt từ hiếm với nhiều cặp context | Cần negative sampling/softmax và corpus phù hợp |
| GloVe | Thống kê đồng xuất hiện toàn cục | Kết hợp thông tin co-occurrence toàn cục | Static; phụ thuộc ma trận thống kê và tiền xử lý |
| FastText | Từ và character n-grams | Hỗ trợ từ hiếm/OOV qua cấu trúc subword | Vector có thể chịu ảnh hưởng của hình thái/chính tả; không phải luôn phản ánh nghĩa |
| Transformer | Dự đoán token/context theo ngữ cảnh | Biểu diễn contextual, linh hoạt theo câu | Compute, memory và inference cost cao hơn |

### 13.2. Intrinsic evaluation

Đánh giá nội tại có thể gồm:

- Word similarity: so cosine similarity với đánh giá tương đồng của con người.
- Word analogy: kiểm tra quan hệ tuyến tính kiểu \(a-b+c\approx d\).
- Clustering hoặc nearest neighbors: xem các từ gần nhau có quan hệ hợp lý không.

Các phép đo này hữu ích để chẩn đoán, nhưng không đảm bảo embedding cải thiện tác vụ downstream. Kết quả analogy có thể phụ thuộc cách chuẩn hóa, vocabulary coverage và cách chọn tập từ.

### 13.3. Extrinsic evaluation

Đánh giá ngoại tại dùng embedding trong tác vụ thực tế:

- Phân loại văn bản: Accuracy, macro-F1, per-class recall.
- Nhận dạng thực thể: span-level Precision/Recall/F1.
- Tìm kiếm ngữ nghĩa: Recall@K, MRR, nDCG.
- Phân cụm: silhouette hoặc metric dựa trên nhãn nếu có.

So sánh embeddings phải giữ cùng tokenizer, split dữ liệu, classifier/encoder, training budget và cách fine-tune. Nếu thay cả embedding lẫn kiến trúc, khó quy kết mức cải thiện cho riêng embedding.

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng token ID như feature số liên tục | Mô hình gán ý nghĩa giả cho khoảng cách giữa ID. | Tra cứu vector qua embedding table. |
| Tokenizer khác giữa train và inference | ID trỏ tới sai hàng embedding. | Version hóa tokenizer và vocabulary. |
| ID vượt vocabulary size | Lỗi index khi lookup. | Kiểm tra mapping và xử lý UNK/subword. |
| Không mask PAD khi pooling | Vector câu bị kéo lệch bởi padding. | Dùng mask và chia theo số token hợp lệ. |
| Tính loss trên PAD | Gradient học từ vị trí không có nội dung. | Dùng ignore_index hoặc loss mask. |
| Chỉ dùng static embedding cho từ đa nghĩa | Không phân biệt được nghĩa theo ngữ cảnh. | Dùng contextual encoder hoặc thêm context features. |
| Nạp pretrained vectors sai thứ tự từ | Vector bị gán nhầm token. | Đồng bộ vocabulary và kiểm tra token mẫu. |
| Freeze embedding không có lý do | Không thích nghi domain mới. | So sánh freeze và fine-tune trên validation. |
| Fine-tune toàn bộ với dữ liệu quá ít | Embedding pretrained có thể bị lệch/overfit. | Thử learning rate nhỏ, regularization hoặc freeze. |
| Negative sampling lấy nhầm positive | Tín hiệu huấn luyện mâu thuẫn. | Loại positive context khỏi negative set khi cần. |
| Đánh giá chỉ bằng analogy | Kết quả nội tại không đại diện task thật. | Báo thêm extrinsic evaluation. |

## 15. Quy trình thực hành xây dựng embedding

1. **Chọn đơn vị token:** word, subword, character hoặc byte theo ngôn ngữ và tác vụ.
2. **Tạo vocabulary:** xác định min frequency, special tokens, OOV policy và phiên bản tokenizer.
3. **Chọn embedding dimension:** cân bằng dung lượng, chất lượng và compute; không mặc định dimension càng lớn càng tốt.
4. **Chọn nguồn khởi tạo:** random, pretrained Word2Vec/GloVe/FastText hoặc embedding từ mô hình nền.
5. **Chọn cách học:** task loss end-to-end, CBOW, Skip-gram/negative sampling hoặc objective phù hợp.
6. **Xử lý padding và batching:** mask đúng vị trí PAD; tránh context vượt ranh giới mẫu.
7. **Chọn pooling/encoder:** mean/sum, EmbeddingBag, RNN, CNN hoặc Transformer theo nhu cầu giữ thứ tự và ngữ cảnh.
8. **Đánh giá:** intrinsic và extrinsic; kiểm tra từ hiếm, OOV, domain shift và hiệu năng theo nhóm.
9. **Đóng gói:** lưu embedding weights, tokenizer/vocabulary, special token IDs, dimension, dtype và phiên bản dữ liệu.

## 16. Bài tập tự kiểm tra

### Bài 1 — Tính shape và số tham số

Vocabulary có 12.000 token, embedding dimension là 128, batch size 32 và sequence length 50.

1. Shape của embedding matrix là gì?
2. Có bao nhiêu tham số embedding?
3. Shape đầu ra lookup cho batch là gì?
4. Nếu weights dùng FP32, dung lượng thô là bao nhiêu bytes và xấp xỉ bao nhiêu MiB?

### Bài 2 — Lookup và one-hot

Cho vocabulary 4 token, embedding dimension 2 và ma trận:

\[
E=
\begin{bmatrix}
1&0\\
0&1\\
2&2\\
-1&1
\end{bmatrix}.
\]

1. Lookup token ID 2 cho vector nào?
2. Viết one-hot tương ứng ID 2.
3. Giải thích vì sao lookup không cần tạo one-hot vector dài 4 phần tử.

### Bài 3 — Padding và pooling

Một batch có:

~~~text
[5, 7, 9, PAD]
[2, 4, PAD, PAD]
~~~

1. Số token thật của mỗi mẫu là bao nhiêu?
2. Khi mean pooling, mẫu thứ nhất chia cho 3 hay 4?
3. Nếu không mask PAD, vector câu có thể bị ảnh hưởng thế nào?

### Bài 4 — Gradient của embedding

Trong batch, token ID 12 xuất hiện 3 lần, token ID 25 xuất hiện 1 lần, token ID 8 không xuất hiện.

1. Những hàng nào nhận gradient trực tiếp từ các lookup này?
2. Gradient cho hàng 12 được hình thành như thế nào?
3. Hàng 8 có được cập nhật từ loss batch này qua lookup không?

### Bài 5 — CBOW và Skip-gram

Cho câu token hóa:

~~~text
[mô, hình, học, vector, từ]
~~~

Lấy "học" làm từ trung tâm, window size 2.

1. Các context tokens của CBOW là gì?
2. CBOW dự đoán token nào?
3. Skip-gram tạo những cặp center-context nào?

### Bài 6 — Negative sampling

Một positive pair có score \(u_o^\top v_c=2\). Một negative pair có score \(-1\). Dùng một negative sample.

1. Viết loss cho cặp này.
2. Dấu của score positive và negative có phù hợp mục tiêu không?
3. Vì sao negative sampling giảm chi phí so với softmax trên toàn vocabulary?

### Bài 7 — Static và contextual embedding

Từ "đường" xuất hiện trong câu nói về con đường và câu nói về đường ăn.

1. Word2Vec static embedding biểu diễn hai lần xuất hiện thế nào?
2. Transformer contextual representation khác ra sao?
3. Khi nào static embedding vẫn là lựa chọn hợp lý?

### Bài 8 — Thiết kế thí nghiệm

Bạn cần chọn giữa embedding random, Word2Vec pretrained và FastText pretrained cho bộ phân loại văn bản có nhiều từ hiếm.

1. Những yếu tố nào cần giữ cố định?
2. Vì sao FastText có thể hữu ích với từ hiếm?
3. Đề xuất metric và các phân tích OOV/subgroup cần báo cáo.
4. Thiết kế so sánh freeze với fine-tune.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** Matrix [12.000, 128]; parameters \(=12.000\times128=1.536.000\). Output [32, 50, 128]. FP32 dùng \(1.536.000\times4=6.144.000\) bytes, khoảng 5,86 MiB.

**Bài 2.** ID 2 trả [2, 2]. One-hot là [0, 0, 1, 0]. Lookup chọn trực tiếp hàng tương ứng, tránh tạo vector one-hot và phép nhân với ma trận lớn.

**Bài 3.** Độ dài thật lần lượt là 3 và 2. Mean pooling chia cho 3 và 2. Nếu không mask, PAD có thể đóng góp vào tổng hoặc mẫu số, làm vector câu phụ thuộc độ dài padding.

**Bài 4.** Hàng 12 và 25 nhận gradient trực tiếp. Hàng 12 cộng dồn đóng góp từ ba lần xuất hiện; hàng 8 không nhận gradient trực tiếp qua lookup của batch này.

**Bài 5.** Context là [mô, hình, vector, từ]. CBOW dùng context để dự đoán "học". Skip-gram tạo các cặp (học,mô), (học,hình), (học,vector), (học,từ).

**Bài 6.** Loss \(=-\log\sigma(2)-\log\sigma(1)\), vì score negative là -1 nên negative term dùng \(-(-1)=1\). Score positive cao và score negative thấp là đúng hướng. Negative sampling chỉ tính một positive và K negatives thay vì score với toàn bộ vocabulary.

**Bài 7.** Static embedding tra cùng một vector cho cả hai lần xuất hiện của token "đường". Transformer tạo vector sau attention phụ thuộc câu, nên hai ngữ cảnh có thể khác. Static embedding phù hợp baseline nhẹ, dữ liệu nhỏ hoặc môi trường hạn chế tài nguyên khi domain tương đối ổn định.

**Bài 8.** Giữ tokenizer/split, classifier, training budget, optimizer, seed và preprocessing. FastText dùng character n-grams nên có thể chia sẻ tín hiệu giữa các từ hiếm có hình thái/chính tả liên quan. Báo macro-F1, per-class recall, OOV rate, kết quả theo tần suất từ/độ dài; so freeze và fine-tune trên cùng validation/test. Không để vocabulary hoặc pretrained corpus rò rỉ thông tin từ test.

</details>

## 17. Checklist khi dùng embedding

- [ ] Tokenizer và vocabulary được version hóa cùng mô hình.
- [ ] Token IDs nằm trong miền hợp lệ của embedding table.
- [ ] Shape được kiểm tra: IDs [B,T] và embeddings [B,T,D].
- [ ] Số tham số và dung lượng weights được tính theo V, D và dtype.
- [ ] PAD có padding_idx phù hợp; pooling, attention và loss có mask.
- [ ] UNK/OOV hoặc subword policy được định nghĩa rõ.
- [ ] Pretrained embedding được căn đúng thứ tự token trong vocabulary.
- [ ] Freeze/fine-tune được lựa chọn bằng validation, không theo cảm tính.
- [ ] Word2Vec training có context window và negative sampling được xác định.
- [ ] Không nhầm static embedding với contextual representation.
- [ ] Đánh giá cả chất lượng nội tại và hiệu năng downstream.
- [ ] Kiểm tra từ hiếm, OOV, domain shift và leakage dữ liệu.

**Kết luận:** Embedding lookup ánh xạ token ID thành hàng vector trong ma trận \(V\times d\). Các vector có thể được học trực tiếp qua loss downstream hoặc tiền huấn luyện từ quan hệ ngữ cảnh bằng CBOW, Skip-gram, GloVe hay FastText. Để dùng embedding đúng, cần quản lý tokenizer/vocabulary, shape, padding, OOV, gradient và cách đánh giá. Static embeddings là biểu diễn nền hữu ích; contextual embeddings tiếp tục biến đổi vector theo ngữ cảnh để xử lý từ đa nghĩa và quan hệ trong câu.
