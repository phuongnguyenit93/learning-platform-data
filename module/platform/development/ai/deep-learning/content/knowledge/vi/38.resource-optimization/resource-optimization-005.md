# Tối ưu batch, padding và bucketing theo kích thước đầu vào

> **Học phần:** **AI_DEEP_LEARNING** — chương **Tối ưu tài nguyên**. Khi các mẫu có độ dài hoặc kích thước khác nhau, cách gom batch ảnh hưởng trực tiếp tới lượng padding, bộ nhớ, throughput và độ ổn định của tối ưu hóa. Một batch có cùng số mẫu nhưng độ dài chênh lệch lớn có thể phải cấp phát tensor theo mẫu dài nhất, khiến phần lớn phép tính dành cho padding. Padding masks và loss masks bảo đảm vùng đệm không bị hiểu nhầm là dữ liệu thật; bucketing gom các mẫu có kích thước gần nhau để giảm lãng phí; token/pixel/node budget giúp kiểm soát tài nguyên tốt hơn batch size cố định. Bài học trình bày cách đo padding waste, xây dựng batch sampler, chọn giới hạn ngân sách, xử lý dữ liệu đa phương thức và huấn luyện phân tán công bằng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích batch size, microbatch, effective batch size và variable-length batching.
2. Mô tả vì sao padding phát sinh và cách nó ảnh hưởng memory/compute.
3. Tính padding ratio và utilization của một batch.
4. Phân biệt padding mask, attention mask và loss mask.
5. Chọn pad value và padding side phù hợp với tác vụ.
6. Thiết kế length bucketing, sortish sampling và token-budget batching.
7. Dùng PyTorch Dataset, collate_fn, BatchSampler và DataLoader.
8. Xử lý truncation, special tokens, sequence packing và length metadata.
9. Mở rộng batching cho ảnh khác độ phân giải, audio, video và graph.
10. Hiểu trade-off giữa batch size cố định, token budget và dynamic batching.
11. Chuẩn hóa loss đúng khi batch có số token hợp lệ khác nhau.
12. Xử lý bucketing trong DistributedDataParallel (DDP).
13. Đo throughput, memory, padding waste và latency một cách công bằng.
14. Xây dựng quy trình benchmark và chọn cấu hình batch phù hợp.

## 2. Batch size và kích thước đầu vào biến thiên

### 2.1. Batch là gì?

Batch là tập các mẫu được xử lý trong một lần forward/backward. Với batch size B, tensor đầu vào thường có chiều đầu tiên bằng B.

Ví dụ:
- ảnh cùng kích thước: [B, C, H, W];
- chuỗi token cùng chiều dài: [B, L];
- audio features: [B, T, F];
- video frames: [B, T, C, H, W];
- graph batch: số node/edge tổng hợp hoặc danh sách graph theo framework.

Batch size không nhất thiết là đơn vị tài nguyên tốt nhất. Với sequence variable-length, hai batch đều có B=32 nhưng một batch chứa 32 câu dài 20 token, batch kia chứa 32 đoạn dài 2.000 token. Compute và memory của chúng khác nhau rất lớn.

### 2.2. Fixed-size và variable-size samples

Với fixed-size samples, mọi mẫu có shape giống nhau. DataLoader có thể stack trực tiếp.

Với variable-size samples:
- sequence có độ dài khác nhau;
- ảnh có chiều cao/rộng khác nhau;
- audio có số frame khác nhau;
- video có số frame khác nhau;
- graph có số node/edge khác nhau.

Để tạo dense tensor, thường cần:
- padding tới kích thước chung;
- resize/crop về kích thước cố định;
- bucketing để gom mẫu gần kích thước;
- packing để đặt nhiều sequence trong một block;
- ragged/nested representation nếu operator hỗ trợ.

Mỗi lựa chọn thay đổi semantics, memory và cách tính toán.

### 2.3. Batch size, microbatch và effective batch size

- **Batch size:** số mẫu trong một forward/backward hoặc một optimizer update tùy cách dùng thuật ngữ.
- **Microbatch:** phần nhỏ của logical batch, xử lý riêng để tiết kiệm memory.
- **Gradient accumulation:** cộng gradient từ nhiều microbatches rồi mới optimizer step.
- **Effective batch size:** số mẫu tương đương được đóng góp vào một optimizer update.

Với DDP world size R, mỗi rank xử lý local batch B và accumulation K:

\[
B_{\mathrm{effective}}=R\times B\times K
\]

nếu mọi microbatch có cùng số mẫu. Với variable-length data, số token hợp lệ có thể khác nhau dù số mẫu bằng nhau; vì vậy cần báo thêm effective tokens per update.

## 3. Padding và chi phí lãng phí

### 3.1. Vì sao cần padding?

Tensor dense cần các mẫu trong batch có cùng chiều ở những trục cần stack. Nếu sequence lengths là [5,8,3,7], batch cần chiều dài tối đa 8. Các sequence ngắn được thêm pad tokens:

~~~text
sample 1: a b c d e PAD PAD PAD
sample 2: a b c d e f g h
sample 3: a b c PAD PAD PAD PAD PAD
sample 4: a b c d e f g PAD
~~~

Padding giúp biểu diễn batch bằng một tensor chữ nhật. Tuy nhiên, vị trí padding không chứa thông tin của mẫu và phải được mask ở attention/loss khi thích hợp.

### 3.2. Padding ratio

Với B sequence có độ dài \(L_i\), chiều dài batch \(L_{\max}\):

\[
N_{\mathrm{valid}}=\sum_{i=1}^{B}L_i,
\qquad
N_{\mathrm{allocated}}=B L_{\max}.
\]

Padding ratio:

\[
\rho_{\mathrm{pad}}=
1-\frac{\sum_i L_i}{B L_{\max}}.
\]

Utilization:

\[
U_{\mathrm{token}}=
\frac{\sum_i L_i}{B L_{\max}}
=1-\rho_{\mathrm{pad}}.
\]

Ví dụ lengths [5,8,3,7]:

\[
N_{\mathrm{valid}}=23,\quad
N_{\mathrm{allocated}}=32,
\]

\[
\rho_{\mathrm{pad}}=1-\frac{23}{32}
=0.28125.
\]

Khoảng 28,1% vị trí trong tensor là padding. Đây là utilization theo số vị trí token, chưa phải ước lượng đầy đủ FLOPs.

### 3.3. Padding cost với self-attention

Với dense self-attention, chi phí attention score thường tăng gần theo \(L^2\). Batch padded có chi phí tỷ lệ với:

\[
C_{\mathrm{padded}}\propto B L_{\max}^{2}.
\]

Nếu xử lý từng sequence riêng:

\[
C_{\mathrm{individual}}\propto\sum_i L_i^2.
\]

Một chỉ số ước lượng attention-work waste:

\[
\rho_{\mathrm{attn}}=
1-\frac{\sum_i L_i^2}{B L_{\max}^2}.
\]

Chỉ số này minh họa chi phí do padding trong attention dense. Nó không mô tả chính xác mọi kernel: FlashAttention, variable-length attention hoặc unpadding kernels có thể bỏ qua nhiều phép tính trên padding.

### 3.4. Ví dụ so sánh

| Batch | Lengths | Max length | Valid tokens | Allocated tokens | Padding ratio |
| --- | --- | ---: | ---: | ---: | ---: |
| A | 5, 8, 3, 7 | 8 | 23 | 32 | 28,1% |
| B | 7, 8, 8, 7 | 8 | 30 | 32 | 6,25% |

Batch B có utilization cao hơn dù cùng batch size và max length. Nếu sampler gom các mẫu có độ dài gần nhau, padding waste có thể giảm đáng kể.

### 3.5. Padding có chi phí bộ nhớ và tính toán khác nhau

Với tensor [B,L,D], activation storage xấp xỉ tỷ lệ BLD. Với attention score [B,H,L,L], một số implementation có thể dùng bộ nhớ tỷ lệ BHL².

Do đó:
- padding một token trong hidden state có chi phí gần tuyến tính theo D;
- padding trong dense attention có thể làm tăng chi phí gần bậc hai theo L;
- attention mask không nhất thiết loại bỏ compute nếu kernel vẫn tính toàn bộ ma trận.

Không được đồng nhất “đã có mask” với “đã tiết kiệm compute”. Muốn tiết kiệm FLOPs, cần kernel/representation thực sự bỏ qua vùng padding hoặc gom batch hợp lý.

## 4. Padding mask, attention mask và loss mask

### 4.1. Padding mask

Padding mask cho biết vị trí nào là dữ liệu thật và vị trí nào được thêm vào để đồng nhất shape.

Với lengths [3,5] và max length 5:

~~~text
valid mask:
sample 1: 1 1 1 0 0
sample 2: 1 1 1 1 1
~~~

Một quy ước boolean phổ biến:
- True: token hợp lệ;
- False: padding.

Nhưng API từng framework có thể dùng quy ước ngược. Phải đọc semantics của operator.

### 4.2. Attention mask

Attention mask điều khiển vị trí nào query/key được phép tham gia attention. Có thể kết hợp:
- padding mask;
- causal mask;
- local/window mask;
- prefix mask;
- modality mask.

Ví dụ:
- padding mask loại bỏ key/value là padding;
- causal mask ngăn token nhìn vào tương lai;
- local mask giới hạn attention trong cửa sổ;
- cross-attention mask hạn chế kết nối giữa các modality.

Không dùng một tensor mask mà không kiểm tra shape, dtype và quy ước True/False của API.

### 4.3. Loss mask

Loss mask xác định phần tử nào đóng góp vào objective. Với language modeling:
- input padding có thể được mask khỏi attention;
- target padding phải được bỏ khỏi loss;
- label ignore index thường dùng -100 trong PyTorch CrossEntropyLoss.

Nếu chỉ mask attention mà vẫn tính loss trên pad targets, mô hình có thể học dự đoán pad token và metric bị sai.

### 4.4. Ba loại mask không thay thế nhau

| Mask | Mục đích | Ví dụ |
| --- | --- | --- |
| Padding mask | Phân biệt dữ liệu thật và pad | Bỏ qua pad keys |
| Attention mask | Điều khiển luồng thông tin | Causal, local, cross-modal |
| Loss mask | Chọn vị trí tính objective | Bỏ pad labels/unknown labels |

Một tác vụ có thể cần cả ba mask cùng lúc.

### 4.5. Pad value và pad token ID

Pad value phải được định nghĩa rõ:
- NLP: thường là pad_token_id;
- audio features: zero hoặc giá trị chuẩn hóa được chọn;
- ảnh: zero, mean color hoặc border value theo preprocessing;
- graph: không nhất thiết thêm node giả; có thể dùng disjoint union/batch vector.

Nếu zero là một giá trị hợp lệ của feature, không thể suy ra padding chỉ bằng cách kiểm tra x == 0. Cần mask tường minh.

### 4.6. Left padding và right padding

- **Right padding:** dữ liệu thật nằm đầu sequence, pad ở cuối. Thường thuận tiện cho training encoder và nhiều tác vụ supervised.
- **Left padding:** pad ở đầu, dữ liệu thật căn phải. Thường được dùng trong batched autoregressive generation để vị trí cuối tensor tương ứng token cuối của từng prompt.

Không có quy tắc duy nhất. Position IDs, causal mask và generation cache phải nhất quán với padding side.

## 5. Truncation và giới hạn độ dài

### 5.1. Truncation là gì?

Nếu sequence dài hơn max length, có thể cắt bớt:
- cắt cuối;
- cắt đầu;
- giữ prefix và suffix;
- sliding windows;
- chunking;
- hierarchical encoding.

Truncation làm mất dữ liệu thật, khác với padding. Vì vậy, không gộp truncation ratio vào padding ratio.

### 5.2. Chọn max length

Max length nên dựa trên:
- phân phối lengths;
- yêu cầu tác vụ;
- memory/compute budget;
- latency target;
- tỷ lệ truncation chấp nhận được;
- vị trí thông tin quan trọng trong sequence.

Báo percentile như p50, p90, p95, p99 và tỷ lệ vượt max length. Chọn max length quá thấp có thể tiết kiệm compute nhưng làm giảm recall của thông tin ở phần bị cắt.

### 5.3. Sliding windows và overlap

Với văn bản/audio dài, chia thành windows có overlap:
- window length L;
- overlap O;
- stride \(L-O\).

Cần tránh:
- cùng target bị đếm nhiều lần;
- leakage giữa train/test do windows từ cùng recording/document;
- mất ngữ cảnh ở biên;
- metric tính theo window thay vì document/recording.

Split theo nguồn gốc document/recording trước khi tạo windows nếu mục tiêu là generalization sang nguồn mới.

### 5.4. Truncation metadata

Nên lưu:
- original length;
- effective length;
- max length;
- truncation side;
- số token/frame bị bỏ;
- window ID và parent sample ID.

Thông tin này giúp phân tích lỗi theo độ dài và xác định liệu model kém ở sequence dài vì truncation hay vì model capacity.

## 6. Bucketing theo kích thước

### 6.1. Ý tưởng

Bucketing gom các mẫu có length gần nhau vào cùng batch. Ví dụ:
- bucket ngắn: 1–64 tokens;
- bucket vừa: 65–128;
- bucket dài: 129–256;
- bucket rất dài: 257–512.

Nếu batch chứa lengths tương tự, Lmax gần trung bình của batch và padding ratio giảm.

### 6.2. Fixed buckets và dynamic buckets

**Fixed buckets** dùng ranh giới xác định trước. Ưu điểm là đơn giản và dễ dự đoán memory; nhược điểm là có thể có nhiều padding trong bucket rộng.

**Dynamic buckets** tạo nhóm theo phân vị hoặc length distribution của dữ liệu. Chúng thích ứng với dataset nhưng cần tái tạo khi phân phối dữ liệu thay đổi.

### 6.3. Sortish sampling

Sortish sampling là cách cân bằng giữa:
- giảm padding bằng cách gom length gần nhau;
- giữ randomness để tránh batch order quá có cấu trúc.

Một cách thực hiện:
1. xáo trộn toàn bộ indices;
2. chia thành các pool lớn;
3. sort theo length trong từng pool;
4. cắt thành batches;
5. xáo trộn thứ tự batches.

Mỗi epoch dùng seed khác nhau. Các mẫu không bị bỏ chỉ vì bucket trống hoặc length hiếm.

### 6.4. Global sorting có thể gây hại

Nếu sort toàn bộ dataset theo length rồi tạo batches tuần tự:
- batch đầu có thể toàn mẫu ngắn;
- batch cuối toàn mẫu dài;
- training order bị correlated với length;
- optimizer thấy distribution thay đổi theo thời gian;
- một số label/domain có thể tập trung ở từng vùng.

Sortish sampling và shuffle batch order giúp giảm vấn đề này.

### 6.5. Bucketing không thay thế shuffle

Cần xáo trộn samples trong pool, thứ tự batches và dữ liệu giữa epochs. Có thể sort nội bộ batch theo length nếu cần packing hoặc giảm padding, nhưng không nên để toàn bộ training luôn đi từ shortest đến longest.

### 6.6. Bucket boundaries

Ranh giới bucket có thể dựa trên:
- fixed ranges;
- quantiles;
- powers of two;
- token budget;
- memory profiling;
- task-specific length distribution.

Ví dụ powers of two dễ quản lý shape và kernel caching, nhưng có thể lãng phí ở sát biên. Quantile buckets cân bằng số mẫu nhưng không nhất thiết cân bằng compute.

## 7. Batch size cố định hay token budget?

### 7.1. Fixed example batch size

Batch size B cố định:
- dễ thiết lập;
- số examples per step ổn định;
- số token/compute có thể dao động mạnh.

Phù hợp khi input sizes gần nhau hoặc workload cần kiểm soát số examples.

### 7.2. Fixed token budget

Giới hạn tổng token hoặc padded tokens mỗi batch:
- batch có sequence ngắn chứa nhiều mẫu;
- batch có sequence dài chứa ít mẫu;
- compute/memory ổn định hơn so với B cố định.

Cần định nghĩa rõ budget là:
- **valid-token budget:** tổng độ dài thật;
- **padded-token budget:** B nhân Lmax;
- **attention budget:** gần B nhân Lmax bình phương;
- hoặc kết hợp các giới hạn.

Valid-token budget không bảo đảm memory nếu một batch có một sequence rất dài vì padding dense vẫn phụ thuộc Lmax.

### 7.3. Max tokens per batch

Với padded-token budget M, một batch có max length L có thể chứa tối đa:

\[
B=\left\lfloor\frac{M}{L}\right\rfloor.
\]

Có thể thêm max_examples và max_length để tránh batch quá lớn hoặc sequence cực dài.

### 7.4. Attention-aware budget

Nếu attention dense là bottleneck, có thể giới hạn:

\[
B L_{\max}^{2}\le C.
\]

Khi L tăng gấp đôi, batch size theo attention budget có thể cần giảm gần bốn lần. Đây là xấp xỉ cho dense attention, không phải mọi Transformer kernel.

### 7.5. Token count và optimizer semantics

Khi batch token count thay đổi:
- số token đóng góp loss mỗi update thay đổi;
- gradient magnitude có thể đổi nếu loss reduction không chuẩn hóa;
- scheduler theo steps không còn tương ứng cùng số tokens;
- gradient accumulation cần tính theo valid tokens;
- DDP ranks có thể có token counts khác nhau.

Nên báo examples/update, valid tokens/update và padded tokens/update.

## 8. Sequence packing

### 8.1. Packing là gì?

Sequence packing đặt nhiều sequence ngắn vào một block để giảm padding. Ví dụ:

~~~text
[sequence A][EOS][sequence B][EOS][sequence C][PAD]
~~~

Packing có thể cải thiện token utilization, nhưng cần ngăn attention giữa các sequence nếu tác vụ yêu cầu chúng độc lập.

### 8.2. Attention isolation

Nếu sequence A, B, C được đóng gói chung:
- attention mask phải ngăn A nhìn B/C;
- causal mask phải đúng trong từng segment;
- position IDs có thể reset theo sequence hoặc tiếp tục tùy model;
- labels phải bỏ các vị trí separator/padding theo objective.

Nếu chỉ nối tokens mà không có block-diagonal attention, model có thể học tương tác giữa các ví dụ vốn độc lập.

### 8.3. Packing trong causal language modeling

Trong causal LM, có thể nối document với EOS. Nhưng nếu mục tiêu là giữ độc lập từng document, cần attention boundaries thích hợp. Nếu cho phép cross-document context, đó là một protocol khác và phải ghi rõ.

### 8.4. Packing và metric

Khi pack nhiều samples:
- metric phải được tách lại theo sample/document;
- token counts không được tính separator/pad sai;
- sample boundaries cần được lưu;
- không để target của sample này bị tính vào sample khác.

Packing tăng utilization nhưng làm collator, mask và metric phức tạp hơn.

## 9. PyTorch: padding và collate_fn

### 9.1. Dataset trả sequence cùng length metadata

~~~python
from torch.utils.data import Dataset


class TokenDataset(Dataset):
    def __init__(self, examples):
        self.examples = examples
        self.lengths = [
            len(example["input_ids"])
            for example in examples
        ]

    def __len__(self):
        return len(self.examples)

    def __getitem__(self, index):
        return self.examples[index]
~~~

Tính lengths sau tokenization và sau khi thêm special tokens cần thiết. Không dùng length trước tokenizer nếu tokenizer có thể thêm BOS/EOS hoặc làm thay đổi số token.

### 9.2. Collate với right padding

~~~python
import torch
from torch.nn.utils.rnn import pad_sequence


def collate_tokens(examples, pad_token_id=0, ignore_index=-100):
    input_sequences = [
        torch.tensor(item["input_ids"], dtype=torch.long)
        for item in examples
    ]
    label_sequences = [
        torch.tensor(item["labels"], dtype=torch.long)
        for item in examples
    ]

    lengths = torch.tensor(
        [len(sequence) for sequence in input_sequences],
        dtype=torch.long,
    )

    input_ids = pad_sequence(
        input_sequences,
        batch_first=True,
        padding_value=pad_token_id,
    )
    labels = pad_sequence(
        label_sequences,
        batch_first=True,
        padding_value=ignore_index,
    )

    max_length = input_ids.shape[1]
    positions = torch.arange(max_length).unsqueeze(0)
    attention_mask = positions < lengths.unsqueeze(1)
    loss_mask = labels.ne(ignore_index)

    return {
        "input_ids": input_ids,
        "attention_mask": attention_mask,
        "labels": labels,
        "loss_mask": loss_mask,
        "lengths": lengths,
    }
~~~

Ví dụ giả định input_ids và labels đã được căn chỉnh cùng chiều dài trong từng sample. Với causal language modeling, labels thường được shift theo cách model/loss implementation quy định; cần áp dụng ignore index cho vị trí padding sau khi shift.

### 9.3. Tính loss bỏ padding

~~~python
import torch.nn.functional as F


def masked_token_loss(logits, labels, ignore_index=-100):
    # logits: [B, L, V], labels: [B, L]
    vocab_size = logits.shape[-1]

    loss_sum = F.cross_entropy(
        logits.reshape(-1, vocab_size),
        labels.reshape(-1),
        ignore_index=ignore_index,
        reduction="sum",
    )

    valid_tokens = labels.ne(ignore_index).sum()
    if valid_tokens == 0:
        raise ValueError("Batch has no valid target tokens")

    return loss_sum / valid_tokens
~~~

Loss trung bình theo valid tokens giúp batch có padding khác nhau vẫn có cùng ý nghĩa trung bình trên token. Nếu task cần sequence-level weighting, hãy chuẩn hóa theo sequence thay vì token.

### 9.4. Lưu ý mask của PyTorch Transformer

Một số API có quy ước khác nhau:
- Hugging Face attention mask thường dùng 1 cho token hợp lệ và 0 cho padding.
- nn.MultiheadAttention với key_padding_mask dùng True để đánh dấu key cần bỏ qua.
- nn.Transformer dùng src_key_padding_mask với True cho vị trí cần mask.

Ví dụ chuyển quy ước:

~~~python
# attention_mask: True means valid token
key_padding_mask = ~attention_mask
~~~

Đừng truyền trực tiếp mask nếu chưa xác minh convention và shape của API đang dùng.

## 10. PyTorch: sortish bucket batch sampler

### 10.1. Sampler theo pool

~~~python
import math
import random
from torch.utils.data import Sampler


class SortishBucketBatchSampler(Sampler):
    def __init__(
        self,
        lengths,
        batch_size,
        pool_multiplier=50,
        drop_last=False,
        seed=0,
    ):
        if batch_size < 1:
            raise ValueError("batch_size must be positive")
        if pool_multiplier < 1:
            raise ValueError("pool_multiplier must be positive")

        self.lengths = list(map(int, lengths))
        self.batch_size = batch_size
        self.pool_size = batch_size * pool_multiplier
        self.drop_last = drop_last
        self.seed = seed
        self.epoch = 0

        if any(length < 1 for length in self.lengths):
            raise ValueError("All lengths must be positive")

    def set_epoch(self, epoch):
        self.epoch = int(epoch)

    def __len__(self):
        if self.drop_last:
            return len(self.lengths) // self.batch_size
        return math.ceil(len(self.lengths) / self.batch_size)

    def __iter__(self):
        rng = random.Random(self.seed + self.epoch)
        indices = list(range(len(self.lengths)))
        rng.shuffle(indices)

        batches = []
        for start in range(0, len(indices), self.pool_size):
            pool = indices[start:start + self.pool_size]
            pool.sort(
                key=lambda index: self.lengths[index],
                reverse=True,
            )

            for batch_start in range(0, len(pool), self.batch_size):
                batch = pool[batch_start:batch_start + self.batch_size]

                if len(batch) < self.batch_size and self.drop_last:
                    continue

                rng.shuffle(batch)
                batches.append(batch)

        rng.shuffle(batches)
        yield from batches
~~~

Dùng với DataLoader:

~~~python
from torch.utils.data import DataLoader


batch_sampler = SortishBucketBatchSampler(
    lengths=dataset.lengths,
    batch_size=32,
    pool_multiplier=50,
    seed=123,
)

loader = DataLoader(
    dataset,
    batch_sampler=batch_sampler,
    collate_fn=collate_tokens,
    num_workers=4,
    pin_memory=True,
)

for epoch in range(num_epochs):
    batch_sampler.set_epoch(epoch)
    for batch in loader:
        ...
~~~

Không truyền đồng thời batch_size, shuffle, sampler hoặc drop_last vào DataLoader khi đã dùng batch_sampler; các tham số này do batch sampler quản lý. set_epoch thay đổi thứ tự giữa epochs nhưng vẫn tái lập nếu seed và epoch giống nhau.

### 10.2. Pool multiplier

Pool lớn:
- tăng khả năng gom lengths gần nhau;
- có thể giảm padding;
- giảm tính ngẫu nhiên cục bộ;
- tăng chi phí sort.

Pool nhỏ:
- randomness tốt hơn;
- ít sort hơn;
- batch lengths có thể chênh lệch nhiều hơn.

Chọn multiplier bằng benchmark. Giá trị 50 trong ví dụ chỉ là điểm bắt đầu, không phải cấu hình tối ưu phổ quát.

## 11. PyTorch: token-budget batch sampler

### 11.1. Greedy batching theo padded-token budget

Với mỗi batch, giới hạn:

\[
|batch|\times \max(L_i)\le M.
\]

Thuật toán:
1. shuffle indices;
2. sortish trong pool;
3. thêm mẫu theo thứ tự length giảm dần;
4. trước khi thêm mẫu mới, kiểm tra padded tokens;
5. nếu vượt budget hoặc max_examples, đóng batch và bắt đầu batch mới.

~~~python
import random
from torch.utils.data import Sampler


class TokenBudgetBatchSampler(Sampler):
    def __init__(
        self,
        lengths,
        max_padded_tokens,
        max_examples=None,
        pool_size=1024,
        seed=0,
    ):
        if max_padded_tokens < 1:
            raise ValueError("max_padded_tokens must be positive")
        if pool_size < 1:
            raise ValueError("pool_size must be positive")

        self.lengths = list(map(int, lengths))
        self.max_padded_tokens = int(max_padded_tokens)
        self.max_examples = max_examples
        self.pool_size = int(pool_size)
        self.seed = seed
        self.epoch = 0

        if any(length < 1 for length in self.lengths):
            raise ValueError("All lengths must be positive")
        if max_examples is not None and max_examples < 1:
            raise ValueError("max_examples must be positive")
        if any(length > self.max_padded_tokens for length in self.lengths):
            raise ValueError(
                "A sample exceeds max_padded_tokens; truncate or handle it separately"
            )

    def set_epoch(self, epoch):
        self.epoch = int(epoch)

    def _build_batches(self):
        rng = random.Random(self.seed + self.epoch)
        indices = list(range(len(self.lengths)))
        rng.shuffle(indices)

        batches = []

        for start in range(0, len(indices), self.pool_size):
            pool = indices[start:start + self.pool_size]
            pool.sort(
                key=lambda index: self.lengths[index],
                reverse=True,
            )

            current = []
            current_max = 0

            for index in pool:
                candidate_max = max(
                    current_max,
                    self.lengths[index],
                )
                candidate_size = len(current) + 1
                padded_tokens = candidate_size * candidate_max

                exceeds_examples = (
                    self.max_examples is not None
                    and candidate_size > self.max_examples
                )

                if current and (
                    padded_tokens > self.max_padded_tokens
                    or exceeds_examples
                ):
                    batches.append(current)
                    current = []
                    current_max = 0

                current.append(index)
                current_max = max(
                    current_max,
                    self.lengths[index],
                )

            if current:
                batches.append(current)

        rng.shuffle(batches)
        return batches

    def __iter__(self):
        yield from self._build_batches()

    def __len__(self):
        return len(self._build_batches())
~~~

__len__ xây dựng cùng batch plan xác định bởi seed và epoch, vì vậy số batches trả về khớp với __iter__. Pool size lớn hơn thường giảm padding nhưng làm sort nhiều hơn; chọn bằng benchmark. Ví dụ giữ lại batch cuối của mỗi pool để không bỏ mẫu.

### 11.2. Max length và outlier

Một sequence cực dài có thể:
- vượt token budget một mình;
- làm giảm batch size xuống 1;
- làm memory peak tăng mạnh;
- kéo theo padding cho các mẫu khác nếu không bucket tốt.

Các lựa chọn:
- truncate theo task policy;
- chunk thành windows;
- xử lý long-sequence batch riêng;
- dùng sparse/linear attention;
- đặt max length;
- dùng sample-level gradient accumulation.

Không tự động bỏ outlier vì đó có thể là dữ liệu quan trọng.

### 11.3. Budget không chỉ là token count

Với Transformer dense attention, batch có thể thỏa token budget nhưng vẫn vượt memory do Lmax². Có thể kết hợp:
- max padded tokens;
- max examples;
- max sequence length;
- max attention cells B nhân Lmax bình phương;
- profiling memory theo model/hardware.

## 12. Variable-size images, audio, video và graph

### 12.1. Ảnh có độ phân giải khác nhau

Các chiến lược:
- resize về một resolution;
- resize cạnh ngắn rồi pad;
- bucket theo pixel area;
- multi-scale training;
- crop patches;
- batch theo aspect ratio.

Nếu batch ảnh [B,C,Hmax,Wmax], pixel utilization:

\[
U_{\mathrm{pixel}}=
\frac{\sum_i H_iW_i}{B H_{\max}W_{\max}}.
\]

Với convolution, compute gần tỷ lệ pixel; với vision transformer, số patch và attention có thể làm chi phí tăng nhanh hơn. Pad height/width tới bội số patch size hoặc stride khi model yêu cầu.

### 12.2. Aspect-ratio buckets

Gom ảnh theo aspect ratio giúp giảm vùng pad:
- portrait;
- square;
- landscape;
- ultra-wide.

Nếu resize làm biến dạng object, có thể pad giữ aspect ratio hoặc dùng crop policy. Cần kiểm tra label preservation và metric theo kích thước ảnh.

### 12.3. Audio và video

Audio:
- batch theo số frames sau feature extraction;
- ghi sample rate và hop length;
- tránh padding waveform trước khi resampling sai cách;
- mask frame padding trong encoder/loss.

Video:
- batch theo frame count, resolution hoặc spatiotemporal token count;
- temporal sampling phải giữ semantics;
- mask padded frames và spatial padding;
- theo dõi clip duration.

### 12.4. Graph batching

Graph có số node/edge khác nhau. Một số framework gộp graph thành disjoint union và lưu batch vector thay vì padding mỗi graph tới số node lớn nhất. Nếu dùng dense adjacency tensors, padding có thể gây chi phí gần Nmax².

Có thể bucket theo:
- node count;
- edge count;
- graph density;
- estimated message-passing cost.

Graph có cùng node count nhưng edge count khác nhau vẫn có compute khác nhau. Nên giới hạn cả nodes và edges.

### 12.5. Multimodal batches

Một mẫu có thể gồm text, image, audio và video với các kích thước khác nhau. Cần:
- lưu length/shape từng modality;
- bucket theo cost estimate tổng;
- mask riêng cho từng modality;
- không để modality missing bị nhầm với padding;
- cân bằng batch composition nếu một modality có chi phí áp đảo.

Cost estimate có thể là weighted sum hoặc max theo bottleneck; phải đo trên workload thật.

## 13. Dynamic batching khi inference

### 13.1. Khác training batching

Training thường tạo batches trước theo epoch. Serving nhận requests đến không đồng bộ:
- request có prompt length khác nhau;
- output generation length chưa biết trước;
- deadline/latency khác nhau;
- GPU cần ghép requests đang chờ.

Dynamic batching gom requests trong một cửa sổ thời gian hoặc tới khi đạt token/memory budget.

### 13.2. Throughput và latency

Batch lớn thường tăng throughput nhưng có thể tăng:
- queueing delay;
- p95/p99 latency;
- memory peak;
- head-of-line blocking.

Batch nhỏ giảm waiting time nhưng có thể giảm GPU utilization. Cần tối ưu theo SLA, không chỉ tokens/sec.

### 13.3. Continuous batching

Trong autoregressive generation:
- request mới có thể được thêm khi request cũ kết thúc;
- sequence đang decode có length khác nhau;
- KV cache memory phụ thuộc số tokens đã sinh;
- scheduler phải quản lý prefill và decode phases.

Bucketing prefill prompts theo length và quản lý KV cache theo token budget giúp tăng utilization. Cần bảo đảm request isolation, cancellation và fairness.

### 13.4. Padding trong serving

Nếu batch request có prompt lengths chênh lệch lớn, pad-to-max làm lãng phí prefill compute. Có thể:
- bucket theo prompt length;
- dùng ragged/varlen attention;
- paged KV cache;
- continuous batching;
- cap max batch tokens.

Left padding thường tiện cho một số batched decoder generation flows; position IDs và cache indexing phải tương thích với implementation.

## 14. Distributed training và token normalization

### 14.1. Vấn đề local token counts khác nhau

Trong DDP, mỗi rank có thể nhận batch cùng số examples nhưng số valid tokens khác nhau. Nếu mỗi rank tính mean loss riêng rồi DDP average gradients, mỗi rank có trọng số như nhau dù số token hợp lệ khác nhau.

Ví dụ:
- rank 0 có 1.000 valid tokens;
- rank 1 có 500 valid tokens.

Average hai local mean losses không bằng global token mean nếu muốn mỗi token có trọng số ngang nhau.

### 14.2. Global token-weighted loss

Gọi \(S_r\) là tổng loss trên valid tokens của rank r và \(N=\sum_r N_r\) là tổng valid tokens toàn process group.

Mục tiêu:

\[
L_{\mathrm{global}}=
\frac{\sum_r S_r}{\sum_r N_r}.
\]

Vì DDP thường average gradients qua R ranks, mỗi rank có thể backpropagate:

\[
L_r=S_r\frac{R}{N}.
\]

Sau DDP gradient averaging:

\[
\frac{1}{R}\sum_r\nabla L_r
=
\frac{1}{N}\sum_r\nabla S_r.
\]

Đây là cách chuẩn hóa để mỗi valid token có trọng số ngang nhau, giả định DDP reduction là average theo world size. Nếu framework/hook dùng reduction khác, phải điều chỉnh hệ số.

### 14.3. Pseudocode cho distributed token loss

~~~python
import torch
import torch.distributed as dist
import torch.nn.functional as F


def ddp_token_mean_loss(logits, labels, ignore_index=-100):
    vocab_size = logits.shape[-1]

    local_loss_sum = F.cross_entropy(
        logits.reshape(-1, vocab_size),
        labels.reshape(-1),
        ignore_index=ignore_index,
        reduction="sum",
    )

    local_tokens = labels.ne(ignore_index).sum().to(
        device=logits.device,
        dtype=torch.float32,
    )

    global_tokens = local_tokens.clone()
    dist.all_reduce(
        global_tokens,
        op=dist.ReduceOp.SUM,
    )

    if global_tokens.item() == 0:
        raise ValueError("No valid tokens across all ranks")

    world_size = dist.get_world_size()
    return local_loss_sum * world_size / global_tokens
~~~

Ví dụ giả định process group đã được khởi tạo, mọi rank gọi hàm cùng thứ tự và dùng DDP gradient averaging mặc định. Việc gọi item() có thể đồng bộ device; trong training loop tối ưu hiệu năng, có thể xử lý zero-token condition bằng một protocol phù hợp mà không tạo sync không cần thiết.

### 14.4. Gradient accumulation với variable token counts

Nếu accumulation window có K microbatches, số valid tokens mỗi microbatch khác nhau. Không nên đơn giản lấy mean loss từng microbatch rồi chia K nếu muốn mỗi token có trọng số ngang nhau.

Cách đúng theo global token mean:
1. tính local loss sum cho mỗi microbatch;
2. cộng loss sums trong accumulation window;
3. cộng valid-token counts;
4. all-reduce tổng token count theo đúng synchronization schedule;
5. chuẩn hóa tổng loss sum theo global valid tokens;
6. backward/optimizer step theo protocol đã chọn.

Có thể backward từng microbatch loss sum và chia gradient theo tổng token count sau đó, nhưng phải bảo đảm DDP synchronization và AMP scaling không làm scale/unscale sai. Thiết kế này cần kiểm thử riêng vì no_sync, GradScaler và all-reduce counts có thứ tự phụ thuộc.

### 14.5. Equal steps giữa ranks

DDP yêu cầu các ranks tham gia collective operations tương thích. Nếu bucket sampler tạo số batches khác nhau:
- một rank có thể hết dữ liệu sớm;
- rank khác chờ all-reduce;
- training treo hoặc lỗi;
- optimizer update count lệch.

Cần:
- chia batch plan sao cho mỗi rank có cùng số steps;
- dùng drop/pad batch plan có chủ đích;
- gọi set_epoch nhất quán;
- lưu rõ samples bị lặp hoặc bỏ;
- nếu dùng uneven-input join protocol, hiểu rõ semantics của optimizer và scheduler.

Không giải quyết bằng cách để rank tự dừng khi hết batch.

## 15. Đo lường hiệu quả batching

### 15.1. Metrics cơ bản

Theo dõi:

| Metric | Công thức/ý nghĩa |
| --- | --- |
| Examples/sec | Số mẫu xử lý mỗi giây |
| Valid tokens/sec | Số token không padding mỗi giây |
| Padded tokens/sec | Số vị trí tensor được xử lý mỗi giây |
| Padding ratio | Padding positions / allocated positions |
| Token utilization | Valid tokens / allocated positions |
| Peak memory | Bộ nhớ GPU tối đa |
| Step time | Thời gian mỗi optimizer step |
| p50/p95 latency | Độ trễ inference |
| GPU utilization | Mức sử dụng thiết bị |
| OOM rate | Tần suất out-of-memory |

Examples/sec có thể gây hiểu lầm khi lengths khác nhau. Tokens/sec và padding ratio thường phản ánh tốt hơn workload sequence.

### 15.2. Throughput phải tính theo valid work

Với sequence task, báo cả:
- valid tokens/sec;
- padded tokens/sec;
- examples/sec.

Một sampler có thể tăng padded tokens/sec vì xử lý tensor lớn nhanh, nhưng valid tokens/sec mới phản ánh số token hữu ích. Với image/video, báo valid pixels/frames hoặc patches/sec nếu phù hợp.

### 15.3. Benchmark protocol

Để so sánh:
- dùng cùng dataset và sample order policy;
- warm-up trước khi đo;
- đo đủ nhiều steps;
- đồng bộ CUDA trước khi lấy thời gian nếu dùng CUDA events hoặc wall clock;
- tách data loading khỏi compute;
- ghi GPU, dtype, framework version;
- dùng cùng effective tokens/update khi có thể;
- ghi peak memory và OOM.

Không đo thời gian của một batch duy nhất rồi kết luận sampler nhanh hơn.

### 15.4. Padding ratio theo batch và toàn epoch

Mean padding ratio của batches không nhất thiết bằng ratio tính trên toàn epoch nếu batch sizes khác nhau. Nên tính weighted utilization:

\[
U_{\mathrm{epoch}}=
\frac{\sum_b \sum_{i\in b}L_i}
{\sum_b |b|L_{\max,b}}.
\]

Đây là tỷ lệ valid positions trên tổng allocated positions của toàn epoch.

### 15.5. Quality và convergence

Bucketing thay đổi batch composition và có thể ảnh hưởng optimization. Ngoài throughput, so:
- validation quality;
- convergence steps;
- total valid tokens seen;
- optimizer updates;
- gradient statistics;
- class/domain composition per batch.

Nếu quality thay đổi, cần kiểm tra sampler có vô tình thay đổi distribution hoặc thứ tự dữ liệu không.

## 16. Python: đo padding utilization

~~~python
import numpy as np


def padding_statistics(lengths):
    lengths = np.asarray(lengths, dtype=np.int64)

    if lengths.ndim != 1 or lengths.size == 0:
        raise ValueError("lengths must be a non-empty 1D array")
    if np.any(lengths < 1):
        raise ValueError("lengths must be positive")

    batch_size = len(lengths)
    max_length = int(lengths.max())
    valid_tokens = int(lengths.sum())
    allocated_tokens = batch_size * max_length

    token_utilization = valid_tokens / allocated_tokens
    padding_ratio = 1.0 - token_utilization

    individual_attention_work = int(np.square(lengths).sum())
    padded_attention_work = batch_size * max_length**2
    attention_work_utilization = (
        individual_attention_work / padded_attention_work
    )

    return {
        "batch_size": batch_size,
        "max_length": max_length,
        "valid_tokens": valid_tokens,
        "allocated_tokens": allocated_tokens,
        "token_utilization": token_utilization,
        "padding_ratio": padding_ratio,
        "attention_work_utilization_estimate": attention_work_utilization,
    }


print(padding_statistics([5, 8, 3, 7]))
~~~

Attention work utilization là ước lượng cho dense attention nếu mỗi sequence được tính riêng so với batch padded. Kernel thực tế có thể có overhead và tối ưu khác.

## 17. Python: kiểm tra batch plan

~~~python
def validate_batches(
    batches,
    lengths,
    max_padded_tokens=None,
    max_examples=None,
):
    lengths = list(map(int, lengths))
    seen = []
    errors = []

    for batch_index, batch in enumerate(batches):
        if not batch:
            errors.append(f"Batch {batch_index} is empty")
            continue

        if any(index < 0 or index >= len(lengths) for index in batch):
            errors.append(f"Batch {batch_index} has invalid index")
            continue

        seen.extend(batch)
        max_length = max(lengths[index] for index in batch)
        padded_tokens = len(batch) * max_length

        if (
            max_padded_tokens is not None
            and padded_tokens > max_padded_tokens
        ):
            errors.append(
                f"Batch {batch_index} exceeds padded-token budget"
            )

        if (
            max_examples is not None
            and len(batch) > max_examples
        ):
            errors.append(
                f"Batch {batch_index} exceeds max_examples"
            )

    duplicates = len(seen) - len(set(seen))
    missing = sorted(set(range(len(lengths))) - set(seen))

    if duplicates:
        errors.append(f"Found {duplicates} duplicated sample assignments")
    if missing:
        errors.append(f"Found {len(missing)} missing samples")

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "num_batches": len(batches),
        "num_assigned": len(seen),
        "num_unique": len(set(seen)),
    }
~~~

Nếu sampler cố ý dùng replacement sampling hoặc distributed padding bằng cách lặp mẫu để các ranks có cùng số steps, validator cần nhận policy đó và phân biệt duplicates hợp lệ với lỗi. Với một epoch không replacement, mỗi sample thường xuất hiện đúng một lần.

## 18. Lựa chọn cấu hình theo workload

### 18.1. NLP encoder

Thường phù hợp:
- right padding;
- length bucketing;
- fixed example batch hoặc token budget;
- attention mask;
- loss mask nếu token-level labels;
- max length theo percentile và task.

Với sentence classification, batch size theo examples có thể đủ nếu lengths hẹp. Với long documents, token budget thường hữu ích hơn.

### 18.2. Autoregressive language model

Cân nhắc:
- packed sequences;
- causal attention boundaries;
- token budget;
- dynamic/continuous batching khi serving;
- left padding cho một số generation batch;
- position IDs và KV cache consistency.

### 18.3. Speech recognition

Bucket theo số frames sau feature extraction hoặc số audio seconds. Cân nhắc:
- frame padding;
- subsampling ratio của encoder;
- CTC input lengths;
- sequence loss masking;
- duration-based batch budget.

CTC loss cần input lengths thực, không dùng padded frame count làm length cho mọi mẫu.

### 18.4. Vision

Bucket theo:
- pixel area;
- aspect ratio;
- patch count;
- image resolution.

Với detection/segmentation, resize/pad phải cập nhật bounding boxes/masks đúng. Padding vùng ảnh không được tính như background thật nếu loss/evaluation cần mask.

### 18.5. Video

Bucket theo số frames và resolution; giới hạn spatiotemporal token count. Một clip có 16 frames ở 224×224 có cost rất khác clip 128 frames ở 720p. Báo duration, frame sampling policy và valid frame counts.

### 18.6. Graph neural networks

Batch theo node/edge budget thay vì số graph cố định nếu graph size biến thiên mạnh. Theo dõi:
- total nodes;
- total edges;
- max graph size;
- density;
- memory peak.

Graph batch cần giữ graph boundaries để pooling và label mapping không trộn lẫn.

## 19. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng batch size cố định cho lengths chênh lệch lớn | Padding waste và memory không ổn định | Bucketing/token budget |
| Có attention mask nhưng nghĩ compute đã giảm | Dense kernel vẫn tính padding | Dùng varlen kernel hoặc bucket |
| Mask attention nhưng không mask loss | Model học trên pad labels | Ignore index/loss mask |
| Dùng 0 để nhận diện padding | Nhầm zero hợp lệ với pad | Mask tường minh |
| Tính length trước special tokens | Sampler dự đoán sai shape | Tính sau tokenization |
| Global sort toàn epoch | Batch order bị correlated với length | Sortish sampling và shuffle |
| Bucket quá hẹp | Nhiều batch nhỏ/ít randomness | Benchmark bucket width/pool |
| Bucket quá rộng | Padding vẫn cao | Điều chỉnh boundaries |
| Token budget chỉ tính valid tokens | Một sequence dài gây padded memory lớn | Giới hạn padded tokens/max length |
| Quên xử lý long outliers | Batch size tụt hoặc OOM | Chunk/truncate/long batch policy |
| Truncation không được báo | Mất thông tin mà không biết | Lưu original/effective length |
| Left/right padding không nhất quán | Position IDs/causal mask sai | Khóa padding side theo model |
| Loss mean theo batch thay vì valid tokens | Batch lengths khác nhau có trọng số sai | Normalize theo valid tokens |
| DDP average local means | Rank nhiều token và ít token có trọng số ngang nhau | Global token-weighted loss |
| Ranks có số batches khác nhau | Collective hang hoặc optimizer lệch | Batch plan cùng số steps |
| Accumulation chia đều microbatch khi size khác nhau | Token weighting sai | Normalize theo tổng valid tokens |
| Pack sequence không có boundary mask | Cross-sample attention leakage | Block-diagonal/segment mask |
| Benchmark chỉ examples/sec | Che workload length | Báo valid tokens/sec và padding |
| So sampler với batch size khác nhau | So sánh không công bằng | Cùng compute/token budget |
| Bỏ mẫu hiếm vì quá dài | Mất coverage | Long-sequence path riêng |

## 20. Quy trình tối ưu batching

1. **Đo phân phối kích thước:** p50/p90/p95/p99 length, pixel area, frames, nodes/edges.
2. **Xác định bottleneck:** memory, attention compute, data loading hay communication.
3. **Chọn đơn vị budget:** examples, valid tokens, padded tokens, attention cells, pixels hoặc nodes/edges.
4. **Thiết lập baseline:** fixed batch size và padding thông thường.
5. **Thêm masks:** padding mask, attention mask và loss mask đúng semantics.
6. **Thử bucketing:** fixed buckets và sortish pools.
7. **Thử dynamic batch sizing:** max tokens/max examples/max length.
8. **Xử lý outliers:** truncate, chunk, packing hoặc long-sample path.
9. **Kiểm tra objective:** normalize loss theo valid tokens/samples đúng mục tiêu.
10. **Kiểm tra distributed:** số steps/rank, token counts và gradient reduction.
11. **Benchmark:** warm-up, throughput, padding ratio, peak memory, latency.
12. **Đánh giá quality:** convergence, validation metric và group coverage.
13. **Chọn cấu hình:** tối ưu theo SLA và compute budget thực tế.
14. **Lưu cấu hình:** sampler seed, bucket policy, token budget, masks và framework version.

### 20.1. Mẫu báo cáo batching

| Hạng mục | Nội dung cần ghi |
| --- | --- |
| Dataset/version | ... |
| Modality/task | ... |
| Length/shape percentiles | ... |
| Padding side/value | ... |
| Mask conventions | ... |
| Batch sampler | Fixed/random/bucket/token budget |
| Bucket boundaries/pool size | ... |
| Max examples | ... |
| Max padded tokens | ... |
| Max sequence length | ... |
| Packing policy | ... |
| Mean padding ratio | ... |
| Valid tokens/update | ... |
| Examples/sec | ... |
| Valid tokens/sec | ... |
| Peak memory | ... |
| Step time/latency p95 | ... |
| DDP world size | ... |
| Loss normalization | ... |
| Validation quality | ... |
| Truncation rate | ... |
| Known limitations | ... |

## 21. Bài tập và tự đối chiếu

### 21.1. Đề bài

1. Một batch có lengths [5, 8, 3, 7]. Tính valid tokens, allocated tokens và padding ratio.
2. Vì sao attention mask không luôn làm giảm FLOPs?
3. Phân biệt padding mask, attention mask và loss mask.
4. Khi nào left padding thường thuận tiện hơn right padding?
5. Một batch có B=16 và max length 1.000. Nếu token budget là 8.000 padded tokens, batch có vượt budget không?
6. Nếu max length tăng gấp đôi, dense attention work per example thay đổi xấp xỉ bao nhiêu lần?
7. Sortish sampling khác global sorting như thế nào?
8. Vì sao length phải được tính sau tokenization?
9. Một sequence vượt max length. Nêu ba cách xử lý và trade-off.
10. Vì sao fixed valid-token budget vẫn có thể OOM?
11. Một batch có 100 valid tokens và một batch có 1.000 valid tokens. Vì sao mean loss theo batch có thể làm weighting sai?
12. Trong DDP có hai rank với 1.000 và 500 valid tokens, vì sao average hai local mean loss không bằng global token mean?
13. Sequence packing cần attention boundary mask khi nào?
14. Với speech recognition dùng CTC, vì sao cần lưu input lengths thực?
15. Ảnh có kích thước khác nhau nên bucket theo tiêu chí nào?
16. Graph batching nên giới hạn những tài nguyên nào ngoài số graph?
17. Nêu bốn metric nên báo khi benchmark bucketing.
18. Vì sao dynamic batching serving phải cân bằng throughput với p95 latency?

### 21.2. Tự đối chiếu

1. Valid tokens = 5+8+3+7 = 23. Allocated = 4×8 = 32. Padding ratio = 1-23/32 = 0,28125, tức 28,125%.
2. Mask có thể chỉ làm xác suất/attention weights ở vị trí padding bằng zero, trong khi dense kernel vẫn tính các score trên tensor đầy đủ. Chỉ kernel varlen/unpadding hoặc batching hiệu quả mới thực sự bỏ phần compute.
3. Padding mask đánh dấu vị trí dữ liệu thật/pad; attention mask kiểm soát kết nối query-key; loss mask chọn vị trí đóng góp vào objective.
4. Left padding hữu ích trong một số batched autoregressive generation vì token cuối của mọi prompt nằm cùng cột cuối. Position IDs và cache phải được điều chỉnh tương ứng.
5. 16×1.000 = 16.000 padded tokens, vượt budget 8.000.
6. Dense attention work tỷ lệ gần L², nên tăng khoảng 4 lần.
7. Global sorting sắp cả dataset theo length và tạo batch tuần tự, dễ làm training order correlated với length. Sortish chỉ sort trong các pool đã shuffle và shuffle lại batch order.
8. Tokenizer có thể thêm special tokens, split/merge token hoặc truncate; length trước tokenization không phản ánh tensor thật.
9. Truncate giảm compute nhưng mất thông tin; chunking giữ nội dung nhưng tăng số windows và cần xử lý overlap/metric; long-sequence path giữ nguyên nhưng tốn memory/compute.
10. Vì padded memory phụ thuộc B×Lmax, còn dense attention phụ thuộc B×Lmax². Tổng valid tokens nhỏ vẫn có thể chứa một sequence cực dài.
11. Nếu mỗi batch mean được cộng trọng số bằng nhau, batch ít token có thể đóng góp ngang batch nhiều token. Dùng loss sum chia tổng valid tokens nếu muốn token-level mean.
12. DDP average local means cho mỗi rank trọng số bằng nhau; global token mean cần cộng loss sums và chia tổng 1.500 valid tokens.
13. Khi nhiều sequence độc lập được nối trong một block mà không muốn token của sequence này nhìn sequence khác. Cần segment/block-diagonal attention boundaries.
14. CTC loss cần biết số frame output hợp lệ của từng sample; padded frame count làm sai alignment và loss.
15. Pixel area, aspect ratio, patch count hoặc resolution; lựa chọn phụ thuộc model và mục tiêu giữ aspect ratio/label geometry.
16. Total nodes, edges, graph density và estimated message-passing memory/compute.
17. Valid tokens/sec, padding ratio, peak memory, step time, examples/sec, OOM rate hoặc p95 latency.
18. Batch lớn tăng throughput nhưng có thể tăng queueing delay và tail latency; serving cần đáp ứng SLA từng request.

## 22. Checklist tối ưu batch, padding và bucketing

- [ ] Đã đo phân phối length/shape và các percentile.
- [ ] Đã chọn đơn vị budget phù hợp với workload.
- [ ] Đã đo padding ratio và token/pixel utilization baseline.
- [ ] Đã phân biệt padding với truncation.
- [ ] Đã xác định pad value, pad token và padding side.
- [ ] Đã xây padding mask, attention mask và loss mask đúng semantics.
- [ ] Đã tính length sau tokenization/feature extraction.
- [ ] Đã thử sortish bucketing hoặc fixed/dynamic buckets.
- [ ] Đã shuffle batch order và thay seed theo epoch.
- [ ] Đã đặt max examples, max padded tokens và max length phù hợp.
- [ ] Đã có policy cho long outliers.
- [ ] Đã kiểm tra sequence packing và segment boundaries nếu dùng.
- [ ] Đã normalize loss theo valid tokens hoặc đơn vị objective phù hợp.
- [ ] Đã kiểm tra accumulation với microbatch sizes khác nhau.
- [ ] Đã bảo đảm DDP ranks có số steps tương thích.
- [ ] Đã chuẩn hóa loss theo global token count khi cần.
- [ ] Đã bucket ảnh/audio/video/graph theo cost estimate phù hợp.
- [ ] Đã benchmark sau warm-up với cùng workload và compute budget.
- [ ] Đã báo valid tokens/sec, padding ratio, memory và latency.
- [ ] Đã so validation quality/convergence trước và sau tối ưu.
- [ ] Đã lưu sampler seed, bucket policy, masks và version cấu hình.

**Kết luận:** Tối ưu batching cho dữ liệu có kích thước biến thiên cần phối hợp ba việc: gom các mẫu tương tự bằng bucketing, kiểm soát tổng tài nguyên bằng token/pixel/node budget và mask đúng vùng padding trong attention/loss. Padding ratio giúp định lượng lãng phí nhưng chưa phản ánh đầy đủ chi phí attention bậc hai. Khi huấn luyện phân tán, loss cần được chuẩn hóa theo số phần tử hợp lệ trên toàn process group nếu mục tiêu là token-level mean; các ranks cũng phải thực hiện số bước tương thích. Benchmark cần xem đồng thời valid throughput, memory, latency và chất lượng mô hình để chọn cấu hình phù hợp workload thực tế.
