# Masking, padding, packed sequence và batching chuỗi có độ dài khác nhau

Dữ liệu tuần tự thường có độ dài không đồng nhất. Một câu có thể có 7 token, câu khác có 42 token; một bản ghi âm có thể dài vài giây, bản ghi khác dài vài phút; chuỗi cảm biến có thể kết thúc ở những thời điểm khác nhau. Trong khi đó, các phép tính tensor trên GPU thường xử lý một batch có cùng kích thước. Vì vậy, pipeline cần một cách biểu diễn các chuỗi có độ dài khác nhau mà vẫn giữ đúng ranh giới dữ liệu.

Bốn kỹ thuật thường phối hợp với nhau:

- **Padding:** thêm phần tử đệm để các chuỗi trong batch có cùng chiều dài tensor.
- **Masking:** đánh dấu vị trí thật và vị trí đệm để mô hình hoặc hàm loss bỏ qua phần không hợp lệ.
- **Packed sequence:** biểu diễn dữ liệu theo các bước thời gian còn hiệu lực, tránh đưa các bước padding vào một số mô hình RNN.
- **Length-aware batching:** gom các chuỗi có độ dài gần nhau hoặc giới hạn tổng số token để giảm padding lãng phí.

Bài thuộc chương **Mạng tuần tự** của module **AI_DEEP_LEARNING**: thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

Sau bài học, người học có thể:

- Tạo batch từ chuỗi có độ dài khác nhau bằng padding và lưu độ dài gốc.
- Phân biệt attention mask, key padding mask, causal mask và loss mask.
- Dùng packed sequence với RNN/GRU/LSTM trong PyTorch.
- Xác định khi nào padding có thể làm sai hidden state hoặc metric.
- Thiết kế dynamic batching, length bucketing và batch theo token budget.
- Đánh giá hiệu suất sử dụng token và tránh các lỗi thường gặp trong train/inference.

## 1. Vì sao các chuỗi cần được xử lý đặc biệt?

Giả sử có ba chuỗi token:

~~~text
Chuỗi A: [Tôi, thích, học]
Chuỗi B: [Mạng, nơ-ron, có, thể, học]
Chuỗi C: [Dữ, liệu, tuần, tự]
~~~

Độ dài lần lượt là 3, 5 và 4. Tensor batch thông thường cần một chiều thời gian chung, nên có thể thêm token đệm vào cuối:

~~~text
A: [Tôi, thích, học, PAD, PAD]
B: [Mạng, nơ-ron, có, thể, học]
C: [Dữ, liệu, tuần, tự, PAD]
~~~

Batch lúc này có shape [3, 5]. Nhưng hai vị trí PAD của A và một vị trí PAD của C không phải nội dung thật. Nếu mô hình dùng chúng như token bình thường, chúng có thể ảnh hưởng tới attention, hidden state, pooling, loss hoặc metric.

Do đó, padding chỉ giải quyết **shape tensor**. Masking và/hoặc packed sequence mới xác định phần nào của tensor là dữ liệu hợp lệ.

### 1.1. Độ dài thật và độ dài tensor

Với batch gồm B chuỗi, đặt:

- L_i: độ dài thật của chuỗi thứ i.
- T: chiều dài tensor sau padding.
- T thường bằng max(L_i) trong dynamic padding theo batch.

Tensor đầu vào có dạng [B, T, D] với embedding/feature dimension D; mask vị trí có dạng [B, T].

Phải lưu L_i trước khi padding. Không nên suy ra độ dài thật bằng cách đếm phần tử khác 0 nếu token ID 0 có thể là dữ liệu hợp lệ hoặc feature có giá trị 0. Dùng độ dài gốc hoặc một quy ước PAD riêng biệt, rõ ràng.

### 1.2. Chọn PAD token

Trong NLP, PAD thường có token ID riêng, khác với UNK, BOS, EOS và các token nội dung. Trong chuỗi số thực, giá trị đệm có thể là 0, nhưng vẫn cần lengths hoặc mask vì 0 có thể xuất hiện tự nhiên trong dữ liệu.

Với embedding trong PyTorch, có thể đặt:

~~~python
import torch
from torch import nn

pad_id = 0
embedding = nn.Embedding(
    num_embeddings=10000,
    embedding_dim=256,
    padding_idx=pad_id,
)
~~~

Tham số padding_idx khiến embedding của PAD không được cập nhật như embedding thông thường. Tuy nhiên, điều đó **không tự động che PAD khỏi self-attention, loss hoặc pooling**. Vẫn phải truyền mask đúng ở những nơi cần thiết.

## 2. Padding: đưa các chuỗi về cùng kích thước

Padding có thể được thực hiện theo nhiều quy ước:

- **Right padding:** dữ liệu thật ở đầu chuỗi, PAD ở cuối.
- **Left padding:** PAD ở đầu chuỗi, dữ liệu thật ở cuối.
- **Fixed-length padding:** mọi chuỗi được pad/cắt về một chiều dài cố định.
- **Dynamic padding:** chỉ pad đến độ dài lớn nhất của các chuỗi trong batch hiện tại.

Right padding thường thuận tiện cho RNN packed sequence và nhiều pipeline NLP. Left padding cũng được dùng trong một số bài toán sinh tự hồi quy để token cuối của mọi chuỗi nằm cùng một vị trí tensor. Khi dùng left padding, phải xây mask, position IDs và logic lấy hidden state đúng theo vị trí thật.

### 2.1. Padding bằng pad_sequence

PyTorch cung cấp `torch.nn.utils.rnn.pad_sequence` để ghép danh sách tensor có chiều dài khác nhau:

~~~python
import torch
from torch.nn.utils.rnn import pad_sequence

sequences = [
    torch.tensor([[1.0, 0.5], [0.2, 0.1], [0.7, 0.4]]),
    torch.tensor([[0.3, 0.8], [0.6, 0.9]]),
    torch.tensor([[0.4, 0.2], [0.9, 0.1], [0.5, 0.6], [0.1, 0.3]]),
]

lengths = torch.tensor([len(seq) for seq in sequences])
padded = pad_sequence(
    sequences,
    batch_first=True,
    padding_value=0.0,
)

print(padded.shape)  # [3, 4, 2]
print(lengths)       # [3, 2, 4]
~~~

Với `batch_first=True`, tensor đầu ra có dạng [B, T, *]. Nếu để mặc định `batch_first=False`, dạng đầu ra là [T, B, *], phù hợp với một số API RNN truyền thống.

### 2.2. Truncation và padding cố định

Trong một số pipeline, chuỗi dài hơn giới hạn T_max bị cắt bớt; chuỗi ngắn hơn được pad đến T_max. Cần chọn quy tắc cắt có ý nghĩa với nhiệm vụ:

- Với văn bản, có thể giữ phần đầu, phần cuối hoặc cắt theo cửa sổ; phải cân nhắc vị trí chứa thông tin quan trọng.
- Với chuỗi thời gian, có thể lấy cửa sổ gần nhất, cửa sổ đầu tiên hoặc chia thành nhiều đoạn.
- Với âm thanh, có thể cắt theo thời lượng, dùng chunking hoặc xử lý streaming.

Không nên cắt chuỗi một cách âm thầm. Ghi lại tỷ lệ mẫu bị cắt, phân phối độ dài và tác động đến nhãn hoặc sự kiện mục tiêu.

Sau khi cắt, cập nhật length theo số bước thực sự còn lại trong tensor, ví dụ `effective_length = min(original_length, T_max)`. Nếu giữ length cũ lớn hơn chiều dài tensor đã cắt, mask và packed sequence sẽ không còn mô tả đúng dữ liệu.

### 2.3. Right padding và left padding

Với right padding, dữ liệu hợp lệ chiếm các vị trí từ 0 đến L_i-1:

~~~text
valid valid valid PAD PAD
0     1     2     3   4
~~~

Với left padding:

~~~text
PAD PAD valid valid valid
0   1   2     3     4
~~~

Đối với `pack_padded_sequence`, cách dùng tiêu chuẩn giả định các bước hợp lệ nằm ở đầu chuỗi tensor, vì vậy dùng right padding. Nếu dữ liệu được left pad, cần chuyển lại thứ tự hoặc tạo biểu diễn phù hợp trước khi pack.

## 3. Tạo mask từ lengths

Mask mô tả vị trí hợp lệ. Một quy ước dễ đọc là:

- `valid_mask[b,t] = True` nếu vị trí t là dữ liệu thật.
- `valid_mask[b,t] = False` nếu vị trí t là PAD.

Từ lengths, có thể tạo mask:

~~~python
import torch

lengths = torch.tensor([3, 5, 4])
max_len = 5
positions = torch.arange(max_len).unsqueeze(0)
valid_mask = positions < lengths.unsqueeze(1)
pad_mask = ~valid_mask

print(valid_mask)
~~~

Kết quả:

~~~text
tensor([[ True,  True,  True, False, False],
        [ True,  True,  True,  True,  True],
        [ True,  True,  True,  True, False]])
~~~

Nếu tạo mask trên GPU, chuyển lengths và positions sang cùng device trước khi so sánh. Giữ lengths ở CPU khi cần truyền vào `pack_padded_sequence`.

Không để một mẫu có toàn bộ key bị che trong phép attention, vì softmax trên một hàng chỉ chứa giá trị bị mask có thể không xác định hoặc tạo NaN tùy implementation. Với chuỗi rỗng, hãy lọc mẫu khỏi batch, xử lý riêng hoặc thêm một token sentinel hợp lệ theo quy ước bài toán; không coi PAD là dữ liệu thật.

### 3.1. Masking cho attention

Self-attention có thể để một token PAD nhận hoặc phát thông tin nếu không được mask. Với Transformer encoder, thường cần ngăn các vị trí PAD trở thành key/value mà token thật có thể chú ý tới.

Với `nn.TransformerEncoder`, tham số `src_key_padding_mask` có shape [B, T]; giá trị True đánh dấu vị trí cần bỏ qua. Do đó, nếu `valid_mask` dùng True cho token thật thì:

~~~python
src_key_padding_mask = ~valid_mask
~~~

Ví dụ:

~~~python
import torch
from torch import nn

encoder_layer = nn.TransformerEncoderLayer(
    d_model=128,
    nhead=4,
    batch_first=True,
)
encoder = nn.TransformerEncoder(encoder_layer, num_layers=3)

x = torch.randn(3, 5, 128)
lengths = torch.tensor([3, 5, 4])
positions = torch.arange(x.size(1)).unsqueeze(0)
valid_mask = positions < lengths.unsqueeze(1)

encoded = encoder(
    x,
    src_key_padding_mask=~valid_mask,
)
print(encoded.shape)  # [3, 5, 128]
~~~

Mask này ngăn vị trí PAD làm key/value cho các query hợp lệ theo semantics của API. Đầu ra tại chính query PAD vẫn có thể là một vector khác 0 do residual, bias hoặc các phép biến đổi; nếu downstream dùng pooling hoặc loss, vẫn phải mask các vị trí đó.

### 3.2. Cẩn thận: quy ước True/False thay đổi theo API

Không có một quy ước boolean duy nhất cho mọi hàm attention:

| API / tham số | Ý nghĩa thường gặp của True |
|---|---|
| `nn.Transformer` / `src_key_padding_mask` | Vị trí bị bỏ qua/che |
| `nn.MultiheadAttention` / `key_padding_mask` | Key bị bỏ qua/che |
| `nn.MultiheadAttention` / `attn_mask` dạng boolean | Cặp query-key bị cấm chú ý |
| `F.scaled_dot_product_attention` / `attn_mask` dạng boolean | Vị trí được phép chú ý |
| Attention mask trong nhiều thư viện NLP | Thường 1/True là token hợp lệ, 0/False là PAD |

Đặc biệt, boolean mask của `scaled_dot_product_attention` có ý nghĩa ngược với mask boolean trong một số module attention cấp cao. Khi chuyển mask giữa API, phải đọc đúng tài liệu của phiên bản đang dùng và kiểm tra bằng một ví dụ nhỏ.

### 3.3. Causal mask khác padding mask

Padding mask loại bỏ các vị trí không phải dữ liệu. **Causal mask** ngăn token tại thời điểm t nhìn thấy các token tương lai t+1, t+2,... trong mô hình tự hồi quy.

Hai mask giải quyết hai vấn đề khác nhau:

- Padding mask: vị trí nào không tồn tại trong chuỗi?
- Causal mask: vị trí nào chưa được phép quan sát vì quy tắc thời gian?

Decoder Transformer có thể cần cả hai. Ngoài ra, trong encoder-decoder attention, decoder còn cần mask các vị trí PAD trong chuỗi nguồn (memory/source key padding mask).

## 4. Masking trong loss và metric

Che PAD khỏi attention không tự động loại PAD khỏi hàm loss. Nếu target có token PAD, cross entropy vẫn tính lỗi tại những vị trí đó trừ khi được chỉ định bỏ qua.

### 4.1. Dùng ignore_index cho token classification

Với dự đoán token-level, logits có shape [B, T, V], target có shape [B, T], trong đó V là kích thước vocabulary. Có thể đặt nhãn PAD thành một giá trị ignore riêng:

~~~python
import torch
import torch.nn.functional as F

batch_size, seq_len, vocab_size = 3, 5, 100
logits = torch.randn(batch_size, seq_len, vocab_size)
targets = torch.tensor([
    [12, 25, 31, -100, -100],
    [8,  9,  10, 11,   12],
    [4,  7,  2,  5,   -100],
])

loss = F.cross_entropy(
    logits.reshape(-1, vocab_size),
    targets.reshape(-1),
    ignore_index=-100,
)
~~~

Các vị trí có target bằng -100 không đóng góp vào loss. Giá trị ignore phải thống nhất với cách tạo target; đừng nhầm token ID PAD trong vocabulary với giá trị ignore nếu hai giá trị không giống nhau.

### 4.2. Tự tính loss có mask

Nếu dùng loss khác không hỗ trợ ignore_index, có thể tính loss từng vị trí rồi nhân valid mask:

~~~python
per_token_loss = F.cross_entropy(
    logits.transpose(1, 2),
    targets,
    reduction="none",
)
valid = targets.ne(-100)
loss = (per_token_loss * valid).sum() / valid.sum().clamp_min(1)
~~~

Chia cho số token hợp lệ giúp loss phản ánh trung bình trên dữ liệu thật, thay vì giảm giả tạo khi batch có nhiều PAD. Nếu mục tiêu huấn luyện yêu cầu tổng loss theo chuỗi hoặc theo mẫu, quy tắc chuẩn hóa có thể khác; phải chọn và ghi rõ.

### 4.3. Mask metric

Accuracy, precision, recall, F1 hoặc token-level metric cũng phải loại PAD:

~~~python
predictions = logits.argmax(dim=-1)
valid = targets.ne(-100)
correct = (predictions.eq(targets) & valid).sum()
count = valid.sum()
token_accuracy = correct.float() / count.clamp_min(1)
~~~

Nếu metric được tính theo chuỗi, trước hết phải xác định cách gộp token-level score thành sequence-level score. Không tính PAD như một lớp dễ đoán vì nó có thể làm accuracy cao giả tạo.

## 5. Packed sequence cho RNN, GRU và LSTM

Padding giúp tensor có shape đồng nhất, nhưng RNN thông thường vẫn có thể chạy qua các bước PAD. Điều đó gây hai vấn đề:

1. **Tốn compute:** mô hình thực hiện phép tính tại vị trí không có dữ liệu.
2. **Sai hidden state cuối:** nếu RNN đọc PAD sau token thật, hidden state tiếp tục được cập nhật từ phần đệm. Với RNN hai chiều, chiều backward còn có thể đọc PAD trước khi đi qua token thật.

Packed sequence biểu diễn batch theo các bước thời gian còn hoạt động, giúp RNN xử lý các chuỗi ngắn mà không chạy qua phần padding.

### 5.1. Cách PackedSequence biểu diễn batch

Giả sử độ dài ba chuỗi là 5, 3 và 2. Sau khi sắp xếp giảm dần:

~~~text
Thời điểm 0:  A B C
Thời điểm 1:  A B C
Thời điểm 2:  A B
Thời điểm 3:  A
Thời điểm 4:  A

batch_sizes = [3, 3, 2, 1, 1]
~~~

Thay vì lưu tensor chữ nhật [3, 5, D] với 15 vị trí, phần dữ liệu packed chỉ chứa 5+3+2=10 bước hợp lệ. `batch_sizes` cho biết còn bao nhiêu chuỗi hoạt động tại từng thời điểm.

### 5.2. Dùng pack_padded_sequence

Ví dụ với GRU:

~~~python
import torch
from torch import nn
from torch.nn.utils.rnn import pack_padded_sequence

batch_size = 3
max_len = 5
feature_dim = 16

x = torch.randn(batch_size, max_len, feature_dim)
lengths = torch.tensor([5, 3, 2])  # right padded, giảm dần

gru = nn.GRU(
    input_size=feature_dim,
    hidden_size=32,
    batch_first=True,
    bidirectional=False,
)

packed = pack_padded_sequence(
    x,
    lengths.cpu(),
    batch_first=True,
    enforce_sorted=True,
)
packed_output, hidden = gru(packed)

print(packed_output.data.shape)  # [10, 32]
print(hidden.shape)              # [1, 3, 32]
~~~

Với `enforce_sorted=True`, lengths phải được sắp xếp giảm dần và các chuỗi trong batch phải được xếp theo cùng thứ tự. Nếu không muốn tự sắp xếp, đặt `enforce_sorted=False`; PyTorch sẽ xử lý thứ tự nội bộ.

Tensor lengths nên nằm trên CPU khi truyền vào `pack_padded_sequence`. Mỗi length phải dương và không vượt quá chiều dài tensor đầu vào. Chuỗi rỗng cần được xử lý riêng, chẳng hạn loại khỏi batch RNN hoặc định nghĩa một biểu diễn đặc biệt; không truyền length bằng 0 cho API này.

### 5.3. Pad output trở lại tensor chữ nhật

Nếu cần output tại từng bước thời gian, dùng `pad_packed_sequence`:

~~~python
from torch.nn.utils.rnn import pad_packed_sequence

output, output_lengths = pad_packed_sequence(
    packed_output,
    batch_first=True,
    total_length=max_len,
)

print(output.shape)         # [3, 5, 32]
print(output_lengths)       # lengths của các chuỗi
~~~

Các vị trí được pad lại trong output không phải kết quả dự đoán hợp lệ. Dùng output_lengths hoặc valid mask để bỏ qua chúng trong loss, pooling và metric.

### 5.4. Phân loại toàn chuỗi bằng hidden state

Với GRU một chiều, hidden state cuối của mỗi chuỗi trong batch đã được tính theo độ dài hợp lệ khi dùng packed input:

~~~python
classifier = nn.Linear(32, 4)
sequence_logits = classifier(hidden[-1])
print(sequence_logits.shape)  # [3, 4]
~~~

Với LSTM, module trả về cặp (h_n, c_n); dùng hidden state h_n cho biểu diễn cuối, còn c_n là cell state. Với RNN hai chiều hoặc nhiều layer, phải lấy đúng hidden state của layer cuối và ghép hai hướng theo thiết kế. Không lấy hidden tại vị trí T-1 của tensor đã pad như thể mọi chuỗi đều dài T.

### 5.5. Chuỗi không được sắp xếp theo độ dài

Có thể dùng `enforce_sorted=False`:

~~~python
lengths = torch.tensor([2, 5, 3])
packed = pack_padded_sequence(
    x,
    lengths.cpu(),
    batch_first=True,
    enforce_sorted=False,
)
packed_output, hidden = gru(packed)
output, output_lengths = pad_packed_sequence(
    packed_output,
    batch_first=True,
    total_length=x.size(1),
)
~~~

PyTorch lưu thông tin hoán vị trong PackedSequence và các hàm RNN xử lý thứ tự tương ứng. Nếu tự sort batch trước khi gọi pack, phải áp dụng cùng permutation cho input, lengths, labels và metadata; khi cần trả kết quả theo thứ tự ban đầu, áp dụng inverse permutation.

## 6. Khi nào dùng padding, masking hay packed sequence?

Ba kỹ thuật không thay thế hoàn toàn cho nhau:

| Kỹ thuật | Giải quyết vấn đề | Thường dùng với |
|---|---|---|
| Padding | Tạo tensor batch có shape chung | Hầu hết mô hình tensor-batch |
| Attention mask | Ngăn attention dùng vị trí PAD hoặc vị trí bị cấm | Transformer, attention layer |
| Loss mask / ignore index | Không tính lỗi tại vị trí không hợp lệ | Token classification, language modeling, sequence labeling |
| Packed sequence | Bỏ các bước padding khỏi luồng tính toán tuần tự | RNN, GRU, LSTM trong PyTorch |
| Length bucketing | Giảm lượng padding trong mỗi batch | RNN, Transformer và các pipeline tuần tự |

### 6.1. Với RNN

Nếu cần hidden state cuối chính xác hoặc muốn tránh compute trên PAD, packed sequence là lựa chọn phù hợp. Nếu chỉ dùng padding, phải xử lý cẩn thận hidden state tại độ dài thật, đặc biệt với bidirectional RNN. Có thể dùng mask và gather hidden/output tại vị trí hợp lệ, nhưng điều đó không tự loại bỏ compute đã chạy qua PAD.

### 6.2. Với Transformer

Transformer thường dùng tensor padded cùng attention mask. PackedSequence không phải biểu diễn chuẩn cho self-attention của Transformer vì attention xử lý quan hệ giữa các token trong ma trận; các thư viện attention có thể hỗ trợ varlen/packed token theo API riêng, nhưng đó không phải `pack_padded_sequence` dành cho RNN.

Một điểm quan trọng: **attention mask không nhất thiết giảm compute**. Trong attention dense thông thường, mô hình vẫn có thể tạo ma trận tính toán trên kích thước T × T rồi che các vị trí không hợp lệ. Muốn giảm compute thực sự, cần dynamic batching hiệu quả, kernel hỗ trợ variable-length hoặc cơ chế attention thưa/đóng gói phù hợp.

## 7. Batching chuỗi có độ dài khác nhau

Nếu một batch chứa chuỗi dài 100, 98, 95 và 8 bước, dynamic padding sẽ pad cả bốn chuỗi tới 100. Chuỗi cuối chỉ dùng 8 bước nhưng chiếm tensor 100 bước.

Một thước đo hiệu suất sử dụng token:

$$
\eta_{\mathrm{token}}=
\frac{\sum_{i=1}^{B}L_i}{B\,T_{\max}}.
$$

Với attention dense, số cặp query-key hữu ích theo độ dài thật gần với tổng \(\sum_i L_i^2\), trong khi tensor padded có thể tạo công việc tỷ lệ \(B T_{\max}^2\). Một tỷ lệ tham khảo là:

$$
\eta_{\mathrm{attn}}=
\frac{\sum_{i=1}^{B}L_i^2}{B\,T_{\max}^2}.
$$

Đây là chỉ số trực giác để đánh giá padding waste, không phải phép đo latency chính xác; kernel, mask, batch shape, phần cứng và cách triển khai attention đều ảnh hưởng thời gian thực.

### 7.1. Dynamic padding theo batch

Thay vì pad mọi mẫu tới một max length cố định của toàn dataset, chỉ pad tới chuỗi dài nhất trong batch. Điều này giảm lãng phí khi các batch có độ dài tương đối đồng đều.

~~~python
from torch.nn.utils.rnn import pad_sequence

def collate_sequences(batch, pad_value=0):
    # batch: danh sách tensor [L_i, D]
    lengths = torch.tensor([item.size(0) for item in batch])
    padded = pad_sequence(
        batch,
        batch_first=True,
        padding_value=pad_value,
    )
    return padded, lengths
~~~

Trong NLP, cùng nguyên tắc áp dụng cho danh sách token ID; chỉ khác tensor đầu vào có thể là [B,T] thay vì [B,T,D].

### 7.2. Length bucketing

**Bucketing** gom các mẫu có độ dài gần nhau vào cùng batch. Một quy trình thường dùng:

1. Xáo trộn thứ tự dữ liệu ở cấp epoch.
2. Chia dữ liệu thành các nhóm hoặc cửa sổ đủ lớn.
3. Sắp xếp gần đúng theo length trong từng cửa sổ.
4. Tạo batch từ các mẫu lân cận về độ dài.
5. Xáo trộn thứ tự các batch để tránh thứ tự huấn luyện quá cố định.

Ví dụ:

~~~text
Lengths:  12, 95, 14, 88, 10, 91, 16, 84, 13, 90, 18, 86

Batch thường:
  [12, 95, 14, 88] -> pad tới 95
  [10, 91, 16, 84] -> pad tới 91
  [13, 90, 18, 86] -> pad tới 90

Batch sau bucketing:
  [10, 12, 13, 14] -> pad tới 14
  [16, 18, 84, 86] -> pad tới 86
  [88, 90, 91, 95] -> pad tới 95
~~~

Các số liệu chỉ minh họa. Trong thực tế, nên chọn bucket width hoặc cửa sổ sao cho giảm padding nhưng vẫn đủ xáo trộn. Nếu luôn lấy các mẫu dài ngắn theo cùng thứ tự, gradient và thứ tự dữ liệu có thể bị ảnh hưởng.

### 7.3. Batch theo token budget

Thay vì cố định số chuỗi trong mỗi batch, có thể đặt giới hạn tổng số token hoặc số vị trí padded:

- Batch chứa nhiều chuỗi ngắn.
- Batch chứa ít chuỗi dài.
- Mục tiêu là giữ bộ nhớ và compute gần một ngân sách xác định.

Ví dụ quy tắc đơn giản: với batch có B chuỗi và chiều dài lớn nhất T_max, chỉ thêm mẫu nếu \(B\cdot T_{\max}\leq M\), trong đó M là ngân sách vị trí tensor. Với Transformer dense, có thể cần ràng buộc gần với \(B\cdot T_{\max}^2\), hoặc dùng ước lượng compute/memory theo model cụ thể.

Batch theo token budget giúp ổn định tài nguyên hơn fixed batch size, nhưng số mẫu mỗi batch thay đổi. Nếu optimizer hoặc learning rate schedule được định nghĩa theo batch, cần xác định rõ schedule theo optimizer step, số token đã xử lý hay epoch.

### 7.4. Giữ batch ổn định khi phân tán

Trong distributed training, các rank cần phối hợp số bước và quy tắc chia batch. Nếu mỗi rank nhận lượng token quá khác nhau, một số rank có thể chờ rank khác ở bước đồng bộ. Nên phân phối bucket cân bằng giữa rank và bảo đảm sampler phân tán không vô tình lặp hoặc bỏ mẫu.

Khi shuffle theo epoch, lưu seed/epoch và quy tắc sampler để kết quả có thể tái lập. Nếu cần resume giữa epoch, phải lưu tiến độ sampler theo rank.

## 8. Ví dụ hoàn chỉnh: collate, mask và Transformer encoder

Ví dụ sau minh họa danh sách chuỗi vector có độ dài khác nhau. Collate function tạo padded batch, lengths và valid mask; Transformer nhận key padding mask.

~~~python
import torch
from torch import nn
from torch.nn.utils.rnn import pad_sequence

def collate_fn(batch):
    # Mỗi phần tử là tensor [L_i, input_dim].
    lengths = torch.tensor([x.size(0) for x in batch], dtype=torch.long)
    padded = pad_sequence(
        batch,
        batch_first=True,
        padding_value=0.0,
    )
    positions = torch.arange(padded.size(1)).unsqueeze(0)
    valid_mask = positions < lengths.unsqueeze(1)
    return padded, lengths, valid_mask

class SequenceTransformer(nn.Module):
    def __init__(self, input_dim, d_model, num_heads, num_layers, num_classes):
        super().__init__()
        self.projection = nn.Linear(input_dim, d_model)
        layer = nn.TransformerEncoderLayer(
            d_model=d_model,
            nhead=num_heads,
            batch_first=True,
        )
        self.encoder = nn.TransformerEncoder(layer, num_layers)
        self.classifier = nn.Linear(d_model, num_classes)

    def forward(self, x, valid_mask):
        h = self.projection(x)
        h = self.encoder(
            h,
            src_key_padding_mask=~valid_mask,
        )

        # Masked mean pooling: chỉ lấy các bước hợp lệ.
        weights = valid_mask.unsqueeze(-1).to(h.dtype)
        pooled = (h * weights).sum(dim=1)
        pooled = pooled / weights.sum(dim=1).clamp_min(1.0)
        return self.classifier(pooled)

samples = [
    torch.randn(7, 12),
    torch.randn(4, 12),
    torch.randn(9, 12),
]
batch, lengths, valid_mask = collate_fn(samples)

model = SequenceTransformer(
    input_dim=12,
    d_model=64,
    num_heads=4,
    num_layers=2,
    num_classes=3,
)
logits = model(batch, valid_mask)
print(logits.shape)  # [3, 3]
~~~

Masked mean pooling là phần quan trọng: dù encoder đã có padding mask, vector tại query PAD không nhất thiết bằng 0. Nếu lấy trung bình toàn bộ T vị trí, PAD vẫn có thể làm sai biểu diễn chuỗi.

## 9. Ví dụ hoàn chỉnh: GRU với packed sequence

Với tác vụ phân loại toàn chuỗi, có thể pack batch và lấy hidden state cuối:

~~~python
import torch
from torch import nn
from torch.nn.utils.rnn import pad_sequence, pack_padded_sequence

class PackedGRUClassifier(nn.Module):
    def __init__(self, input_dim, hidden_dim, num_classes):
        super().__init__()
        self.gru = nn.GRU(
            input_size=input_dim,
            hidden_size=hidden_dim,
            batch_first=True,
        )
        self.head = nn.Linear(hidden_dim, num_classes)

    def forward(self, padded, lengths):
        packed = pack_padded_sequence(
            padded,
            lengths.cpu(),
            batch_first=True,
            enforce_sorted=False,
        )
        _, hidden = self.gru(packed)
        return self.head(hidden[-1])

sequences = [
    torch.randn(5, 8),
    torch.randn(2, 8),
    torch.randn(4, 8),
]
lengths = torch.tensor([5, 2, 4])
padded = pad_sequence(sequences, batch_first=True)

model = PackedGRUClassifier(
    input_dim=8,
    hidden_dim=32,
    num_classes=3,
)
logits = model(padded, lengths)
print(logits.shape)  # [3, 3]
~~~

Ở đây `enforce_sorted=False` cho phép batch giữ thứ tự ban đầu. Mô hình trả một vector hidden cuối cho mỗi chuỗi, không cần unpack output nếu tác vụ chỉ phân loại toàn chuỗi.

Nếu tác vụ dự đoán từng bước, unpack output và áp dụng loss mask theo lengths. Không lấy output ở vị trí padding làm nhãn hợp lệ.

## 10. Mask trong các bài toán tuần tự khác nhau

### 10.1. Language modeling

Với next-token prediction, đầu vào và target thường lệch nhau một bước:

~~~text
Input:   [BOS, Tôi, thích, học, PAD]
Target:  [Tôi, thích, học, EOS, PAD]
~~~

PAD ở target phải được bỏ khỏi loss. EOS là token thật nếu mục tiêu yêu cầu mô hình học kết thúc chuỗi; không được nhầm EOS với PAD.

### 10.2. Sequence labeling

Với POS tagging, NER hoặc gán nhãn từng bước thời gian, target có cùng độ dài thật với chuỗi. Padding target cần dùng ignore index hoặc mask. Khi tính span-level F1, phải giải mã trên đúng vùng token hợp lệ và xử lý special tokens theo giao thức đánh giá.

### 10.3. Time series và cảm biến

Với chuỗi thời gian, padding 0 có thể bị hiểu là một giá trị đo thật. Dùng lengths hoặc observation mask để phân biệt:

- Một thời điểm không tồn tại vì chuỗi đã kết thúc.
- Một phép đo tồn tại nhưng giá trị bằng 0.
- Một phép đo bị thiếu trong khi timeline vẫn tồn tại.

Trường hợp thứ ba cần **missing-value mask** riêng. Nó khác padding mask: thời điểm có thể thuộc chuỗi nhưng một hoặc nhiều feature không được quan sát. Có thể thêm mask làm feature đầu vào, dùng loss mask theo feature hoặc dùng phương pháp nội suy/imputation có kiểm soát.

### 10.4. Audio và video

Các clip audio/video có số frame hoặc sample khác nhau. Có thể pad theo thời gian, dùng attention mask hoặc chunking. Với waveform, padding có thể tạo vùng im lặng giả; mô hình cần biết ranh giới tín hiệu thật. Với video, một frame PAD không phải frame nền thực tế; phải mask khi pooling, attention và loss.

## 11. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ pad mà không mask | PAD ảnh hưởng attention, pooling hoặc loss | Tạo valid mask từ lengths và dùng ở đúng API |
| Dùng mask True/False sai quy ước | Che token thật hoặc cho PAD tham gia attention | Kiểm tra semantics từng tham số/API |
| Nghĩ attention mask luôn giảm compute | Vẫn tốn phần lớn chi phí dense attention trên tensor padded | Dùng bucketing hoặc kernel variable-length nếu cần giảm compute |
| Tính loss trên PAD | Metric/loss bị sai lệch, thường lạc quan giả tạo | Dùng ignore index hoặc loss mask |
| Lấy hidden state tại T-1 cho mọi chuỗi | Hidden state chứa ảnh hưởng PAD | Dùng packed sequence hoặc gather theo length |
| Pack chuỗi đã left pad | API hiểu nhầm các bước đầu là dữ liệu thật | Right pad trước khi pack |
| Truyền lengths bằng 0 | Pack API báo lỗi hoặc xử lý không hợp lệ | Lọc chuỗi rỗng hoặc định nghĩa cách xử lý riêng |
| Sắp xếp input nhưng quên labels | Nhãn không còn khớp chuỗi | Áp dụng cùng permutation cho mọi trường dữ liệu |
| Dùng fixed max length quá lớn | Lãng phí bộ nhớ và compute | Dynamic padding và length bucketing |
| Dùng truncation mà không thống kê | Mất sự kiện/nhãn ở phần bị cắt | Theo dõi tỷ lệ cắt và đánh giá chiến lược cửa sổ |
| Đếm PAD là token khi tính accuracy | Metric bị sai | Mask vị trí không hợp lệ |
| Nhầm missing-value mask với padding mask | Bỏ cả thời điểm có thật hoặc điền dữ liệu sai | Tách sequence length mask và feature observation mask |
| Mask query PAD nhưng vẫn pooling toàn T | PAD vẫn tác động biểu diễn cuối | Masked pooling hoặc lấy hidden state hợp lệ |
| Batch bucketing cố định thứ tự dữ liệu | Giảm ngẫu nhiên hóa, có thể gây bias theo độ dài | Shuffle trong cửa sổ và shuffle thứ tự batch |

## 12. Quy trình thiết kế batching và masking

Một quy trình triển khai có thể theo các bước:

1. **Xác định đơn vị chuỗi:** token, frame, sample thời gian hay sự kiện; định nghĩa thế nào là phần tử hợp lệ.
2. **Định nghĩa độ dài:** lưu length trước padding; quyết định EOS có được tính vào length hay không.
3. **Chọn quy ước padding:** right padding thường thuận tiện; chỉ dùng left padding khi pipeline cần và đã xử lý position/mask tương ứng.
4. **Tạo batch:** dynamic padding, bucketing hoặc token budget dựa trên phân phối độ dài và bộ nhớ.
5. **Tạo mask:** tách valid mask, key padding mask, causal mask, loss mask và missing-value mask theo mục đích.
6. **Chọn cách xử lý mô hình:** packed sequence cho RNN khi phù hợp; attention mask cho Transformer; kiểm tra pooling và hidden state.
7. **Tính loss/metric:** chỉ tính trên phần dữ liệu hợp lệ, chuẩn hóa theo số token hoặc mục tiêu đã định.
8. **Kiểm tra dữ liệu biên:** chuỗi ngắn nhất, dài nhất, chuỗi rỗng, PAD liên tiếp, EOS, missing values và batch chỉ có một mẫu.
9. **Đo hiệu suất:** padding ratio, tokens/second, peak memory và latency trên độ dài thực tế.
10. **Kiểm tra tái lập:** cố định seed/sampler và xác minh batch order, lengths, masks giữa các lần chạy.

### 12.1. Chỉ số theo dõi padding

Nên ghi lại:

- Độ dài trung bình, median, percentile 90/95/99 và độ dài lớn nhất.
- Số token hợp lệ và số vị trí PAD trên mỗi batch.
- Padding efficiency theo token.
- Số batch có độ dài cực đại bất thường.
- Tỷ lệ mẫu bị truncation.
- Throughput theo token hợp lệ, không chỉ theo số sequence.

Thông tin này giúp phân biệt mô hình chậm do kiến trúc với pipeline tạo batch kém hiệu quả.

## 13. Bài tập tự kiểm tra

1. Ba chuỗi có lengths [4, 2, 5]. Nếu right pad về T=5, có bao nhiêu vị trí PAD trong cả batch?
2. Tạo valid mask cho lengths [3, 5, 2] với T=5.
3. Với `nn.TransformerEncoder`, True trong `src_key_padding_mask` có nghĩa là vị trí hợp lệ hay bị bỏ qua?
4. Vì sao attention mask và causal mask là hai loại mask khác nhau?
5. Nếu target token-level dùng PAD ID bằng 0, vì sao có thể chọn -100 làm ignore index?
6. Một GRU nhận batch right padded nhưng không dùng packed sequence. Vì sao hidden state cuối của chuỗi ngắn có thể bị ảnh hưởng bởi PAD?
7. Với lengths [5, 3, 2], viết batch_sizes của packed sequence.
8. Khi dùng `enforce_sorted=False`, điều gì cần lưu ý nếu tự sort input trước đó?
9. Một batch có lengths [10, 12, 13, 100]. Tính padding efficiency theo token.
10. Vì sao padding mask trong Transformer dense không bảo đảm giảm compute tương ứng với số token PAD?
11. Phân biệt padding mask và missing-value mask trong chuỗi cảm biến.
12. Thiết kế một chiến lược batching cho dataset có độ dài từ 5 đến 4000 token nhưng GPU có bộ nhớ giới hạn.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Tổng vị trí tensor là 3×5=15; token hợp lệ là 4+2+5=11; có 4 vị trí PAD.
2. [[True, True, True, False, False], [True, True, True, True, True], [True, True, False, False, False]].
3. True đánh dấu vị trí cần che/bỏ qua trong key padding mask của TransformerEncoder.
4. Padding mask loại vị trí không có dữ liệu; causal mask ngăn truy cập token tương lai để bảo đảm thứ tự tự hồi quy.
5. PAD ID là một token trong vocabulary, còn -100 có thể là nhãn ignore riêng ngoài miền class index; CrossEntropyLoss bỏ qua target bằng ignore_index.
6. RNN tiếp tục cập nhật hidden state khi đọc các bước PAD, vì vậy hidden cuối không còn tương ứng với bước hợp lệ cuối cùng.
7. [3, 3, 2, 1, 1].
8. Nếu đã tự sort input, phải sort lengths, labels và metadata cùng permutation, rồi inverse permutation khi cần trả kết quả theo thứ tự gốc.
9. Tổng length = 135; tổng vị trí padded = 4×100=400; efficiency = 135/400 = 0,3375, tức 33,75%.
10. Mask chỉ loại ảnh hưởng của các vị trí bị che về mặt attention; kernel dense vẫn có thể tính trên ma trận T×T. Cần varlen/packed kernel hoặc bucketing để giảm phần tính toán.
11. Padding mask đánh dấu thời điểm nằm ngoài chuỗi; missing-value mask đánh dấu feature bị thiếu tại một thời điểm vẫn tồn tại trong chuỗi.
12. Dùng length bucketing với cửa sổ xáo trộn, batch theo token budget hoặc giới hạn B×T_max; giới hạn riêng chuỗi quá dài bằng chunking/windowing, theo dõi truncation và cân bằng số token giữa rank nếu phân tán.

</details>

**Ghi nhớ:** Padding tạo shape đồng nhất; masking xác định phần nào được phép tham gia attention, loss và pooling; packed sequence giúp RNN bỏ qua bước đệm; length-aware batching giảm lãng phí. Luôn lưu độ dài thật, kiểm tra quy ước boolean của từng API, giữ thứ tự input/label nhất quán và đánh giá hiệu suất theo số token hợp lệ.
