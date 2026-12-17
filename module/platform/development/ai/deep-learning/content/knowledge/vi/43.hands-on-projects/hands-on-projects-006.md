# Huấn luyện mô hình ngôn ngữ nhỏ và so sánh các cách giải mã

Một mô hình ngôn ngữ tự hồi quy học dự đoán token tiếp theo dựa trên ngữ cảnh trước đó. Sau khi huấn luyện, cùng một mô hình có thể tạo ra các câu trả lời rất khác nhau tùy cách giải mã: greedy luôn chọn token có xác suất cao nhất; temperature điều chỉnh độ ngẫu nhiên; top-k giới hạn lựa chọn vào k token có xác suất cao nhất; top-p giữ tập token nhỏ nhất có tổng xác suất đạt ngưỡng p. Vì vậy, chất lượng văn bản được tạo ra phụ thuộc cả mô hình đã học lẫn chiến lược lấy mẫu khi inference.

Trong dự án này, bạn sẽ xây dựng một mô hình ngôn ngữ nhỏ dạng decoder-only Transformer bằng PyTorch trên một corpus văn bản được phép sử dụng. Để tập trung vào cơ chế autoregressive và decoding, ví dụ triển khai dùng tokenizer ký tự (character-level), phù hợp cho prototype giáo dục và corpus nhỏ. Sau khi huấn luyện, bạn sẽ giữ nguyên checkpoint và so sánh greedy, temperature sampling, top-k và top-p trên cùng prompts, cùng số lượng generations và cùng giới hạn token.

Kết quả cần trả lời hai câu hỏi riêng: mô hình học phân phối văn bản đến mức nào trên dữ liệu chưa thấy, và mỗi cách giải mã tạo ra văn bản có độ liên quan, mạch lạc, đa dạng, lặp lại và chi phí ra sao. Perplexity trên held-out text đánh giá mô hình ngôn ngữ theo teacher forcing; nó không trực tiếp xếp hạng chất lượng của các decoding strategies. Đánh giá decoding cần thêm phân tích đầu ra, metrics về repetition/diversity và human review theo rubric.

Bài học thuộc chương **Dự án thực hành** trong module **AI_DEEP_LEARNING**: thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

> **Nguyên tắc thực nghiệm:** Chốt train/validation/test split trước khi tuning; dùng cùng checkpoint, prompts và generation budget để so decoding; không chọn cấu hình bằng test set; báo cả ví dụ tốt lẫn lỗi và giới hạn của corpus/model nhỏ.

## 1. Mục tiêu học tập

Sau dự án, bạn có thể:

1. Chuẩn bị corpus văn bản có nguồn gốc, quyền sử dụng và split rõ ràng.
2. Xây dựng tokenizer ký tự và vocabulary chỉ từ training split.
3. Tạo các chuỗi input/target cho causal language modeling.
4. Cài đặt decoder-only Transformer với causal self-attention.
5. Huấn luyện mô hình dự đoán token tiếp theo bằng cross-entropy.
6. Lưu checkpoint tốt nhất dựa trên validation loss.
7. Tính test loss và character-level perplexity trên held-out data.
8. Giải thích greedy, temperature, top-k và top-p decoding.
9. So sánh các chiến lược trên cùng prompts, seeds và token budgets.
10. Đánh giá fluency, relevance, diversity, repetition và latency.
11. Phân biệt model quality với decoding behavior.
12. Viết báo cáo có thể tái lập và nhận diện failure modes.

## 2. Đề bài dự án

Xây dựng một small autoregressive language model cho một miền văn bản được xác định trước, ví dụ:

- Tài liệu hướng dẫn kỹ thuật có license phù hợp;
- Văn bản tiếng Việt thuộc public domain hoặc có giấy phép cho phép sử dụng;
- Bộ câu hỏi/đáp án do nhóm tự biên soạn;
- Tài liệu domain-specific đã được phê duyệt để dùng trong nghiên cứu.

Huấn luyện một decoder-only Transformer nhỏ, sau đó so sánh ít nhất bốn cách giải mã:

| Cách giải mã | Quy tắc |
|---|---|
| Greedy | Chọn token có logit lớn nhất ở mỗi bước |
| Temperature sampling | Lấy mẫu từ phân phối softmax sau khi chia logits cho temperature |
| Top-k | Chỉ giữ k token có logit cao nhất trước khi lấy mẫu |
| Top-p (nucleus) | Giữ tập token có cumulative probability đạt ngưỡng p nhỏ nhất trước khi lấy mẫu |

Mỗi chiến lược phải được chạy trên cùng prompt set, cùng model checkpoint và cùng maximum new tokens. Với các chiến lược ngẫu nhiên, chạy nhiều generation seeds. Đánh giá đầu ra theo cùng rubric và lưu toàn bộ cấu hình.

### 2.1. Sản phẩm cần nộp

- Corpus manifest: nguồn, license, số tài liệu và quy tắc làm sạch;
- Train/validation/test split manifest;
- Mã tokenizer, dataset, model và training loop;
- Checkpoint tốt nhất theo validation loss;
- Test loss và character-level perplexity;
- Bảng so sánh decoding methods;
- Ví dụ sinh văn bản và failure analysis;
- Báo cáo latency/tokens per second;
- Cấu hình, seeds, versions và hướng dẫn tái lập.

### 2.2. Phạm vi của prototype

Mô hình character-level trong bài này nhằm giúp quan sát rõ cơ chế next-character prediction và decoding. Nó không tương đương một SLM hiện đại dùng subword tokenizer, pretraining quy mô lớn, instruction tuning và alignment. Khi hoàn thành baseline, có thể mở rộng sang BPE/SentencePiece hoặc fine-tune một pretrained small LM.

## 3. Chuẩn bị dữ liệu và trách nhiệm sử dụng

### 3.1. Chọn corpus

Ưu tiên corpus có:
- Nguồn và license rõ ràng;
- Nội dung liên quan đến task/domain dự kiến;
- Đủ số lượng tài liệu độc lập để chia split;
- Ít bản sao trùng lặp;
- Chất lượng văn bản và encoding ổn định.

Không thu thập dữ liệu riêng tư, dữ liệu nhạy cảm hoặc nội dung không được phép sử dụng. Nếu corpus có thông tin cá nhân, cần có cơ sở xử lý, giảm thiểu dữ liệu và kiểm soát truy cập phù hợp.

### 3.2. Một file cho một tài liệu

Ví dụ cấu trúc:

~~~text
project/
  data/
    doc_001.txt
    doc_002.txt
    doc_003.txt
    ...
  train.py
  generate.py
  artifacts/
~~~

Mỗi file .txt là một tài liệu hoặc một đơn vị nguồn độc lập. Cách tổ chức này giúp split theo document, tránh các đoạn gần nhau của cùng tài liệu lọt vào cả train và test.

### 3.3. Làm sạch và chuẩn hóa

- Đọc UTF-8;
- Chuẩn hóa Unicode về NFC để giảm khác biệt giữa ký tự dựng sẵn và tổ hợp dấu;
- Giữ dấu câu, khoảng trắng và dấu xuống dòng có ý nghĩa;
- Loại bỏ file rỗng, bản sao chính xác và nội dung hỏng;
- Không xóa các đoạn khó chỉ vì chúng làm model score thấp;
- Ghi lại mọi quy tắc làm sạch.

Không dùng test text để xây vocabulary hoặc quyết định normalization rules theo kết quả. Các phép biến đổi cố định, không học tham số từ dữ liệu, có thể áp dụng nhất quán cho mọi split.

### 3.4. Split theo tài liệu

Chia thành train, validation và test theo document/source. Một tỷ lệ khởi đầu có thể là 80/10/10, nhưng cần cân nhắc số tài liệu, domain và thời gian. Nếu dữ liệu có thứ tự thời gian, dùng chronological split; nếu nhiều tài liệu cùng tác giả/site/series, cân nhắc group split để tránh source leakage.

Không chia ngẫu nhiên các ký tự hoặc các đoạn chồng lấn của cùng tài liệu vào ba splits.

### 3.5. Giữ test set độc lập

Validation dùng để chọn checkpoint và điều chỉnh decoding. Test chỉ dùng sau khi đã chốt mô hình, decoding configs và evaluation protocol. Nếu liên tục xem test output rồi sửa cấu hình, test set đã trở thành một phần của development loop.

## 4. Cấu hình môi trường và thí nghiệm

Ví dụ dùng Python 3, PyTorch và thư viện chuẩn. Có thể cài PyTorch phù hợp CPU/GPU từ nguồn phân phối chính thức. Ghi lại phiên bản Python, PyTorch, CUDA/driver (nếu có) và loại thiết bị.

Cấu hình baseline gợi ý:

| Tham số | Giá trị minh họa | Vai trò |
|---|---:|---|
| Block size | 128 ký tự | Độ dài ngữ cảnh |
| Embedding dimension | 128 | Kích thước biểu diễn |
| Attention heads | 4 | Số attention heads |
| Transformer blocks | 4 | Độ sâu model |
| Dropout | 0,1 | Regularization |
| Batch size | 32 | Số windows mỗi batch |
| Learning rate | 3e-4 | AdamW learning rate |
| Weight decay | 0,1 | Regularization |
| Training steps | 5.000 | Ngân sách khởi đầu |
| Gradient clip | 1,0 | Giới hạn norm gradient |

Đây là cấu hình minh họa, không phải bảo đảm hội tụ. Corpus, vocabulary size, phần cứng và độ dài văn bản có thể yêu cầu điều chỉnh. Khi so decoding, phải cố định cùng checkpoint.

## 5. Tokenizer ký tự và vocabulary

### 5.1. Character-level tokenization

Tokenizer biến mỗi Unicode code point thành một token. Với tiếng Việt, chuẩn hóa NFC trước khi tách ký tự để hạn chế một chữ có nhiều biểu diễn Unicode tương đương.

Ví dụ, chuỗi “mô hình” được ánh xạ thành một dãy token ký tự. Dấu cách và dấu câu cũng là tokens. Cách này dễ cài đặt nhưng sequence length dài hơn tokenizer subword.

### 5.2. Special tokens

Dự án dùng hai special tokens:
- <unk>: ký tự không xuất hiện trong training vocabulary;
- <eos>: kết thúc một tài liệu.

<eos> giúp mô hình học ranh giới tài liệu và cho phép generation dừng tự nhiên.

### 5.3. Chỉ fit vocabulary trên train

Ký tự chỉ xuất hiện trong validation/test được ánh xạ về <unk>. Đây là cách giữ evaluation split độc lập. Báo tỷ lệ unknown characters để biết vocabulary coverage.

### 5.4. Code tạo vocabulary

~~~python
import unicodedata

UNK_TOKEN = "<unk>"
EOS_TOKEN = "<eos>"

def normalize_text(text):
    return unicodedata.normalize("NFC", text)


def build_vocabulary(train_documents):
    characters = set()
    for document in train_documents:
        characters.update(normalize_text(document))

    vocabulary = [UNK_TOKEN, EOS_TOKEN] + sorted(characters)
    stoi = {token: index for index, token in enumerate(vocabulary)}
    itos = vocabulary
    return stoi, itos


def encode_text(text, stoi):
    text = normalize_text(text)
    unknown_id = stoi[UNK_TOKEN]
    return [stoi.get(character, unknown_id) for character in text]


def decode_tokens(token_ids, itos):
    output = []
    for token_id in token_ids:
        token = itos[int(token_id)]
        if token == EOS_TOKEN:
            break
        if token == UNK_TOKEN:
            output.append("�")
        else:
            output.append(token)
    return "".join(output)
~~~

## 6. Đọc corpus và chia train/validation/test

Đoạn code dưới đây chia ở cấp document. Với dữ liệu cùng tác giả, cùng người dùng hoặc cùng chuỗi thời gian, thay random split bằng group/temporal split phù hợp.

~~~python
from pathlib import Path
import random
import unicodedata

def load_documents(data_dir="data"):
    paths = sorted(Path(data_dir).glob("*.txt"))
    documents = []

    for path in paths:
        text = path.read_text(encoding="utf-8")
        text = unicodedata.normalize("NFC", text).strip()
        if text:
            documents.append(text)

    if len(documents) < 3:
        raise ValueError(
            "Need at least three non-empty documents for train/val/test"
        )

    # Remove exact duplicates before splitting.
    unique_documents = list(dict.fromkeys(documents))
    if len(unique_documents) < 3:
        raise ValueError("Need at least three unique documents")

    return unique_documents


def split_documents(documents, seed=42):
    items = list(documents)
    random.Random(seed).shuffle(items)

    n = len(items)
    n_test = max(1, int(0.10 * n))
    n_val = max(1, int(0.10 * n))
    n_train = n - n_val - n_test

    if n_train < 1:
        raise ValueError("Not enough documents for three non-empty splits")

    train_docs = items[:n_train]
    val_docs = items[n_train:n_train + n_val]
    test_docs = items[n_train + n_val:]

    return train_docs, val_docs, test_docs


documents = load_documents("data")
train_docs, val_docs, test_docs = split_documents(documents, seed=42)

stoi, itos = build_vocabulary(train_docs)

print({
    "documents": len(documents),
    "train_documents": len(train_docs),
    "validation_documents": len(val_docs),
    "test_documents": len(test_docs),
    "vocabulary_size": len(itos),
})
~~~

Random document split chỉ phù hợp khi documents độc lập và đại diện cùng population. Nếu corpus có nhiều phiên bản của cùng nội dung hoặc nhiều tài liệu từ cùng nguồn, deduplicate/group trước khi split. Lưu danh sách document IDs của từng split để tái lập.

## 7. Tạo dataset cho causal language modeling

### 7.1. Next-token objective

Với chuỗi token:

\[
[x_0,x_1,\ldots,x_T],
\]

input và target được dịch một vị trí:

\[
X=[x_0,x_1,\ldots,x_{T-1}],
\qquad
Y=[x_1,x_2,\ldots,x_T].
\]

Model dự đoán token tiếp theo tại mỗi vị trí. Causal mask bảo đảm vị trí t không nhìn thấy token tương lai.

### 7.2. Chia thành windows

Model chỉ nhận tối đa block_size token mỗi lần. Mỗi tài liệu được mã hóa, thêm <eos> và chia thành windows cố định. Ví dụ dưới đây dùng các windows không chồng lấn; phần cuối không đủ độ dài bị bỏ qua.

~~~python
import torch
from torch.utils.data import Dataset

class NextTokenDataset(Dataset):
    def __init__(self, documents, stoi, block_size):
        self.examples = []
        eos_id = stoi[EOS_TOKEN]

        for document in documents:
            ids = encode_text(document, stoi) + [eos_id]

            for start in range(0, len(ids) - block_size, block_size):
                window = ids[start:start + block_size + 1]
                if len(window) == block_size + 1:
                    self.examples.append(
                        torch.tensor(window, dtype=torch.long)
                    )

        if not self.examples:
            raise ValueError(
                "No full training windows; add longer documents "
                "or reduce block_size"
            )

    def __len__(self):
        return len(self.examples)

    def __getitem__(self, index):
        window = self.examples[index]
        inputs = window[:-1]
        targets = window[1:]
        return inputs, targets
~~~

### 7.3. Vì sao chia windows sau khi split?

Nếu chia văn bản thành windows trước rồi random split, hai windows gần nhau có thể chứa phần lớn nội dung giống nhau và xuất hiện ở cả train lẫn test. Điều đó làm test loss lạc quan. Split theo document trước, sau đó mới tạo windows trong từng split.

## 8. Xây dựng decoder-only Transformer

### 8.1. Token và positional embeddings

Token embedding chuyển token IDs thành vectors. Positional embedding cung cấp thông tin thứ tự. Tổng hai embeddings được đưa qua các Transformer blocks.

### 8.2. Causal self-attention

Attention tại vị trí t chỉ được phép dùng keys ở vị trí không lớn hơn t. Causal mask chặn các vị trí tương lai bằng negative infinity trước softmax.

### 8.3. Feed-forward network và residual connections

Mỗi block gồm:
- LayerNorm;
- Causal multi-head self-attention;
- Residual connection;
- LayerNorm;
- Feed-forward MLP với GELU;
- Residual connection.

### 8.4. PyTorch implementation

~~~python
import torch
import torch.nn as nn
import torch.nn.functional as F

class CausalSelfAttention(nn.Module):
    def __init__(self, n_embd, n_head, dropout):
        super().__init__()
        if n_embd % n_head != 0:
            raise ValueError("n_embd must be divisible by n_head")

        self.n_head = n_head
        self.head_dim = n_embd // n_head
        self.qkv = nn.Linear(n_embd, 3 * n_embd)
        self.proj = nn.Linear(n_embd, n_embd)
        self.attn_dropout = nn.Dropout(dropout)
        self.resid_dropout = nn.Dropout(dropout)

    def forward(self, x):
        batch_size, sequence_length, channels = x.shape

        q, k, v = self.qkv(x).chunk(3, dim=-1)

        def split_heads(tensor):
            return tensor.view(
                batch_size,
                sequence_length,
                self.n_head,
                self.head_dim,
            ).transpose(1, 2)

        q = split_heads(q)
        k = split_heads(k)
        v = split_heads(v)

        scores = (q @ k.transpose(-2, -1)) * (self.head_dim ** -0.5)

        future_mask = torch.triu(
            torch.ones(
                sequence_length,
                sequence_length,
                dtype=torch.bool,
                device=x.device,
            ),
            diagonal=1,
        )
        scores = scores.masked_fill(future_mask, float("-inf"))

        weights = F.softmax(scores, dim=-1)
        weights = self.attn_dropout(weights)
        output = weights @ v

        output = output.transpose(1, 2).contiguous().view(
            batch_size,
            sequence_length,
            channels,
        )
        output = self.proj(output)
        return self.resid_dropout(output)


class TransformerBlock(nn.Module):
    def __init__(self, n_embd, n_head, dropout):
        super().__init__()
        self.ln1 = nn.LayerNorm(n_embd)
        self.attn = CausalSelfAttention(n_embd, n_head, dropout)
        self.ln2 = nn.LayerNorm(n_embd)
        self.mlp = nn.Sequential(
            nn.Linear(n_embd, 4 * n_embd),
            nn.GELU(),
            nn.Linear(4 * n_embd, n_embd),
            nn.Dropout(dropout),
        )

    def forward(self, x):
        x = x + self.attn(self.ln1(x))
        x = x + self.mlp(self.ln2(x))
        return x


class MiniGPT(nn.Module):
    def __init__(
        self,
        vocab_size,
        block_size=128,
        n_embd=128,
        n_head=4,
        n_layer=4,
        dropout=0.1,
    ):
        super().__init__()
        self.block_size = block_size
        self.token_embedding = nn.Embedding(vocab_size, n_embd)
        self.position_embedding = nn.Embedding(block_size, n_embd)
        self.blocks = nn.Sequential(*[
            TransformerBlock(n_embd, n_head, dropout)
            for _ in range(n_layer)
        ])
        self.final_norm = nn.LayerNorm(n_embd)
        self.lm_head = nn.Linear(n_embd, vocab_size, bias=False)

        self.apply(self._init_weights)

    @staticmethod
    def _init_weights(module):
        if isinstance(module, nn.Linear):
            nn.init.normal_(module.weight, mean=0.0, std=0.02)
            if module.bias is not None:
                nn.init.zeros_(module.bias)
        elif isinstance(module, nn.Embedding):
            nn.init.normal_(module.weight, mean=0.0, std=0.02)

    def forward(self, token_ids, targets=None):
        batch_size, sequence_length = token_ids.shape

        if sequence_length > self.block_size:
            raise ValueError("Input sequence exceeds block_size")

        positions = torch.arange(
            sequence_length,
            device=token_ids.device,
        )

        x = (
            self.token_embedding(token_ids)
            + self.position_embedding(positions)[None, :, :]
        )
        x = self.blocks(x)
        x = self.final_norm(x)
        logits = self.lm_head(x)

        loss = None
        if targets is not None:
            loss = F.cross_entropy(
                logits.reshape(-1, logits.size(-1)),
                targets.reshape(-1),
            )

        return logits, loss
~~~

Đây là implementation giáo dục để làm rõ causal attention. Các thư viện Transformer tối ưu có thể dùng fused attention kernels, KV cache và các kỹ thuật khác để inference nhanh hơn. Model trên chưa có KV cache; mỗi token mới sẽ tính lại forward trên context hiện có.

## 9. Tạo DataLoaders và khởi tạo model

~~~python
from torch.utils.data import DataLoader
import torch

BLOCK_SIZE = 128
BATCH_SIZE = 32

train_dataset = NextTokenDataset(train_docs, stoi, BLOCK_SIZE)
val_dataset = NextTokenDataset(val_docs, stoi, BLOCK_SIZE)
test_dataset = NextTokenDataset(test_docs, stoi, BLOCK_SIZE)

device = torch.device(
    "cuda" if torch.cuda.is_available() else "cpu"
)

train_loader = DataLoader(
    train_dataset,
    batch_size=BATCH_SIZE,
    shuffle=True,
    pin_memory=(device.type == "cuda"),
)
val_loader = DataLoader(
    val_dataset,
    batch_size=BATCH_SIZE,
    shuffle=False,
    pin_memory=(device.type == "cuda"),
)
test_loader = DataLoader(
    test_dataset,
    batch_size=BATCH_SIZE,
    shuffle=False,
    pin_memory=(device.type == "cuda"),
)

model = MiniGPT(
    vocab_size=len(itos),
    block_size=BLOCK_SIZE,
    n_embd=128,
    n_head=4,
    n_layer=4,
    dropout=0.1,
).to(device)

print("parameters:", sum(p.numel() for p in model.parameters()))
print("device:", device)
print("train windows:", len(train_dataset))
~~~

Nếu validation/test documents không có window đủ dài, hãy điều chỉnh block_size hoặc thu thập corpus phù hợp. Không giảm block size chỉ để làm test score đẹp hơn; ghi thay đổi trong experiment config và giữ nhất quán khi so sánh.

## 10. Huấn luyện mô hình

### 10.1. Loss function

Causal language modeling dùng cross-entropy giữa logits tại mỗi vị trí và token target kế tiếp:

\[
\mathcal L
=
-\frac{1}{N}
\sum_{i=1}^{N}\log p_\theta(y_i\mid y_{<i}).
\]

Training dùng teacher forcing: các token trước trong chuỗi tham chiếu được cung cấp làm context. Model không phải tự lấy mẫu token của chính nó trong bước loss này.

### 10.2. Validation loss

Validation loss được dùng để theo dõi generalization và chọn checkpoint. Không dùng test loss để early stopping hoặc chọn model.

### 10.3. Training code

~~~python
import torch
from pathlib import Path

def estimate_loss(model, loader, device, max_batches=None):
    was_training = model.training
    model.eval()

    total_loss = 0.0
    total_examples = 0

    with torch.inference_mode():
        for batch_index, (inputs, targets) in enumerate(loader):
            if max_batches is not None and batch_index >= max_batches:
                break

            inputs = inputs.to(device, non_blocking=True)
            targets = targets.to(device, non_blocking=True)
            _, loss = model(inputs, targets)

            batch_size = inputs.size(0)
            total_loss += float(loss.item()) * batch_size
            total_examples += batch_size

    model.train(was_training)

    if total_examples == 0:
        raise ValueError("Evaluation loader has no examples")

    return total_loss / total_examples


def train_model(
    model,
    train_loader,
    val_loader,
    device,
    vocabulary,
    checkpoint_path="artifacts/mini_gpt.pt",
    max_steps=5000,
    eval_interval=250,
    learning_rate=3e-4,
):
    Path(checkpoint_path).parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=learning_rate,
        weight_decay=0.1,
    )

    best_val_loss = float("inf")
    train_iterator = iter(train_loader)

    for step in range(max_steps):
        model.train()

        try:
            inputs, targets = next(train_iterator)
        except StopIteration:
            train_iterator = iter(train_loader)
            inputs, targets = next(train_iterator)

        inputs = inputs.to(device, non_blocking=True)
        targets = targets.to(device, non_blocking=True)

        optimizer.zero_grad(set_to_none=True)
        _, loss = model(inputs, targets)
        loss.backward()

        torch.nn.utils.clip_grad_norm_(
            model.parameters(),
            max_norm=1.0,
        )
        optimizer.step()

        if (step + 1) % eval_interval == 0 or step + 1 == max_steps:
            train_loss = estimate_loss(
                model, train_loader, device, max_batches=50
            )
            val_loss = estimate_loss(
                model, val_loader, device
            )

            print(
                f"step={step + 1} "
                f"train_loss={train_loss:.4f} "
                f"val_loss={val_loss:.4f}"
            )

            if val_loss < best_val_loss:
                best_val_loss = val_loss
                torch.save(
                    {
                        "model_state_dict": model.state_dict(),
                        "vocabulary": vocabulary,
                        "config": {
                            "block_size": model.block_size,
                            "n_embd": 128,
                            "n_head": 4,
                            "n_layer": 4,
                            "dropout": 0.1,
                        },
                        "best_val_loss": best_val_loss,
                        "step": step + 1,
                    },
                    checkpoint_path,
                )

    return best_val_loss
~~~

Trước khi gọi hàm, cố định random seeds:

~~~python
import random
import torch

SEED = 42
random.seed(SEED)
torch.manual_seed(SEED)
if torch.cuda.is_available():
    torch.cuda.manual_seed_all(SEED)

best_val_loss = train_model(
    model,
    train_loader,
    val_loader,
    device,
    vocabulary=itos,
)
~~~

Code trên lưu checkpoint tốt nhất theo validation loss. Để báo cáo variance của training, nên chạy nhiều model seeds và giữ log riêng cho từng run. Với dự án nhỏ, có thể bắt đầu một seed để kiểm tra pipeline, sau đó tăng số seeds khi đánh giá kết luận.

## 11. Đánh giá language model trên held-out data

### 11.1. Test loss và perplexity

Perplexity được tính từ average token negative log-likelihood:

\[
PPL=\exp(\mathcal L_{\mathrm{test}}).
\]

Vì tokenizer của dự án là character-level, đây là **character-level perplexity**. Không so trực tiếp với word-level hoặc subword perplexity từ model dùng tokenizer khác.

### 11.2. Load checkpoint tốt nhất và đánh giá test một lần

~~~python
import math
import torch

checkpoint = torch.load(
    "artifacts/mini_gpt.pt",
    map_location=device,
    weights_only=True,
)

model.load_state_dict(checkpoint["model_state_dict"])

test_loss = estimate_loss(model, test_loader, device)
test_perplexity = math.exp(test_loss)

print({
    "test_character_loss": test_loss,
    "test_character_perplexity": test_perplexity,
    "checkpoint_step": checkpoint["step"],
})
~~~

Test set chỉ dùng để báo cáo kết quả cuối. Nếu sau đó bạn thay vocabulary, model size, training steps hoặc decoding configs dựa trên test results, hãy xem test cũ là development feedback và cần một holdout mới cho kết luận xác nhận.

### 11.3. Perplexity không đánh giá decoding strategy

Teacher-forced perplexity đo xác suất model gán cho token tham chiếu. Greedy, temperature, top-k và top-p là các quy tắc biến phân phối model thành chuỗi được sinh. Khi giữ nguyên model, teacher-forced perplexity không thay đổi theo decoding config.

Không dùng perplexity của một generated string như metric duy nhất để kết luận output tốt hơn. Một chuỗi lặp lại hoặc vô nghĩa vẫn có thể chứa token có xác suất cao dưới model.

## 12. Các chiến lược giải mã

Ở mỗi bước, model tạo logits z cho vocabulary. Softmax biến logits thành phân phối:

\[
p_i=\frac{\exp(z_i)}{\sum_j\exp(z_j)}.
\]

Decoding strategy quyết định cách chọn token tiếp theo từ phân phối này.

### 12.1. Greedy decoding

Chọn token có xác suất lớn nhất:

\[
x_{t+1}=\arg\max_i p_i.
\]

Ưu điểm:
- Deterministic khi model và prompt cố định;
- Nhanh, đơn giản;
- Dễ tái lập.

Hạn chế:
- Có thể lặp cụm từ;
- Chọn local optimum ở từng bước, không tối ưu toàn bộ câu;
- Output có thể đơn điệu và ít đa dạng.

### 12.2. Temperature sampling

Chia logits cho temperature tau:

\[
p_i^{(\tau)}
=
\operatorname{softmax}(z_i/\tau).
\]

- tau < 1: phân phối sắc hơn, thiên về token có xác suất cao;
- tau = 1: giữ phân phối gốc;
- tau > 1: phân phối phẳng hơn, tăng ngẫu nhiên.

Temperature thấp có thể tăng tính ổn định nhưng dễ lặp; temperature cao tăng diversity nhưng có thể sinh token kém phù hợp.

### 12.3. Top-k sampling

Chỉ giữ k token có logits cao nhất, đặt các logits còn lại thành negative infinity, rồi lấy mẫu từ phân phối đã chuẩn hóa.

Top-k giới hạn tập lựa chọn nhưng k cố định không thích nghi với độ tập trung của phân phối. Khi phân phối rất sắc, k lớn có thể giữ nhiều token ít hợp lý; khi phân phối phẳng, k nhỏ có thể loại bỏ lựa chọn hữu ích.

### 12.4. Top-p / nucleus sampling

Sắp token theo xác suất giảm dần và giữ tập nhỏ nhất có cumulative probability ít nhất p. Sau đó chuẩn hóa và lấy mẫu.

Top-p có kích thước candidate set thay đổi theo độ bất định của model:
- Phân phối tập trung: candidate set nhỏ;
- Phân phối phẳng: candidate set lớn hơn.

### 12.5. Kết hợp temperature, top-k và top-p

Có thể áp dụng temperature trước, rồi top-k và/hoặc top-p. Khi kết hợp, phải ghi thứ tự lọc vì thứ tự có thể ảnh hưởng phân phối cuối. Trong benchmark cơ bản, nên so từng phương pháp riêng trước khi thử kết hợp.

### 12.6. Beam search

Beam search giữ nhiều chuỗi ứng viên có cumulative log probability cao. Nó phù hợp một số tác vụ có output mục tiêu rõ như translation, nhưng có thể làm văn bản sinh kém đa dạng hoặc thiên về chuỗi an toàn. Beam search là phần mở rộng, không bắt buộc trong baseline này.

## 13. Hàm generation dùng chung

Hàm dưới đây nhận prompt token IDs và hỗ trợ greedy, temperature, top-k và top-p. Model được chuyển về trạng thái training ban đầu sau generation.

~~~python
import torch
import torch.nn.functional as F

@torch.inference_mode()
def generate(
    model,
    input_ids,
    max_new_tokens,
    eos_id,
    do_sample=True,
    temperature=1.0,
    top_k=None,
    top_p=None,
    generator=None,
):
    was_training = model.training
    model.eval()

    if do_sample and temperature <= 0:
        raise ValueError("temperature must be positive")
    if top_k is not None and top_k < 1:
        raise ValueError("top_k must be at least 1")
    if top_p is not None and not (0 < top_p <= 1):
        raise ValueError("top_p must be in (0, 1]")

    generated = input_ids

    try:
        for _ in range(max_new_tokens):
            context = generated[:, -model.block_size:]
            logits, _ = model(context)
            next_logits = logits[:, -1, :]

            if do_sample:
                next_logits = next_logits / temperature

            if top_k is not None:
                k = min(top_k, next_logits.size(-1))
                kth_value = torch.topk(
                    next_logits,
                    k,
                    dim=-1,
                ).values[:, -1].unsqueeze(-1)
                next_logits = next_logits.masked_fill(
                    next_logits < kth_value,
                    float("-inf"),
                )

            if top_p is not None and top_p < 1.0:
                sorted_logits, sorted_indices = torch.sort(
                    next_logits,
                    descending=True,
                    dim=-1,
                )
                sorted_probs = F.softmax(sorted_logits, dim=-1)
                cumulative_probs = sorted_probs.cumsum(dim=-1)

                remove_sorted = cumulative_probs > top_p
                remove_sorted[..., 1:] = remove_sorted[..., :-1].clone()
                remove_sorted[..., 0] = False

                remove_original = torch.zeros_like(
                    remove_sorted
                ).scatter(
                    dim=-1,
                    index=sorted_indices,
                    src=remove_sorted,
                )
                next_logits = next_logits.masked_fill(
                    remove_original,
                    float("-inf"),
                )

            if do_sample:
                probabilities = F.softmax(next_logits, dim=-1)
                next_token = torch.multinomial(
                    probabilities,
                    num_samples=1,
                    generator=generator,
                )
            else:
                next_token = torch.argmax(
                    next_logits,
                    dim=-1,
                    keepdim=True,
                )

            generated = torch.cat(
                [generated, next_token],
                dim=1,
            )

            if next_token.shape[0] == 1 and int(next_token.item()) == eos_id:
                break

        return generated
    finally:
        model.train(was_training)
~~~

Đây là generation baseline không dùng KV cache. Với batch size lớn hơn một, ví dụ chỉ dừng khi batch có một sequence; trong dự án này nên sinh từng prompt riêng để có thể dừng chính xác khi gặp EOS. Với production generation, cần quản lý EOS riêng cho từng sequence.

## 14. Cấu hình decoding để so sánh

Một ma trận cấu hình khởi đầu:

| Tên | do_sample | Temperature | top_k | top_p |
|---|---:|---:|---:|---:|
| Greedy | False | — | — | — |
| Temperature 0.8 | True | 0,8 | — | — |
| Top-k 40 | True | 0,8 | 40 | — |
| Top-p 0.9 | True | 0,8 | — | 0,9 |

Đây là các điểm khởi đầu. Có thể thử thêm temperature 0,6/1,0/1,2; top-k 10/20/40; top-p 0,8/0,9/0,95 trên validation. Giữ cùng tuning budget cho mỗi phương pháp và khóa cấu hình trước test.

### 14.1. Cùng prompts

Chọn prompts trước khi xem output. Bao gồm nhiều chủ đề/độ dài/kiểu câu đại diện corpus. Không chỉ chọn prompt mà model đã sinh tốt trong lần thử trước.

### 14.2. Cùng output budget

Đặt cùng max_new_tokens và cùng quy tắc dừng EOS. Báo cả số tokens thực tế vì một số method có thể dừng sớm.

### 14.3. Cùng generation seeds

Với các phương pháp stochastic, dùng cùng danh sách seeds cho từng prompt để tạo comparison có kiểm soát. Cùng seed không tạo ra cùng chuỗi ngẫu nhiên hiệu dụng sau khi phân phối bị lọc, nhưng giúp tái lập thí nghiệm.

## 15. Chạy generation trên nhiều prompts

~~~python
import torch

def generate_for_prompt(
    model,
    prompt,
    stoi,
    itos,
    device,
    settings,
    max_new_tokens=120,
    seed=100,
):
    prompt_ids = encode_text(prompt, stoi)
    if not prompt_ids:
        raise ValueError("Prompt must contain at least one known/unknown char")

    input_ids = torch.tensor(
        [prompt_ids],
        dtype=torch.long,
        device=device,
    )

    generator = torch.Generator(device=device)
    generator.manual_seed(seed)

    output_ids = generate(
        model,
        input_ids,
        max_new_tokens=max_new_tokens,
        eos_id=stoi[EOS_TOKEN],
        generator=generator,
        **settings,
    )

    new_ids = output_ids[0, len(prompt_ids):].tolist()
    return decode_tokens(new_ids, itos)


DECODING_CONFIGS = {
    "greedy": {
        "do_sample": False,
    },
    "temperature_0.8": {
        "do_sample": True,
        "temperature": 0.8,
    },
    "top_k_40": {
        "do_sample": True,
        "temperature": 0.8,
        "top_k": 40,
    },
    "top_p_0.9": {
        "do_sample": True,
        "temperature": 0.8,
        "top_p": 0.9,
    },
}

PROMPTS = [
    "Trong học sâu, mô hình ngôn ngữ",
    "Một thí nghiệm tốt cần",
    "Khi dữ liệu huấn luyện",
]

results = []

for prompt_index, prompt in enumerate(PROMPTS):
    for method_name, settings in DECODING_CONFIGS.items():
        for replicate in range(3):
            generated_text = generate_for_prompt(
                model=model,
                prompt=prompt,
                stoi=stoi,
                itos=itos,
                device=device,
                settings=settings,
                max_new_tokens=120,
                seed=10000 + prompt_index * 100 + replicate,
            )
            results.append({
                "prompt_id": prompt_index,
                "prompt": prompt,
                "method": method_name,
                "replicate": replicate,
                "generated_text": generated_text,
            })

for item in results[:4]:
    print(item["method"], item["generated_text"])
~~~

Lưu results thành JSONL/CSV trong experiment artifacts. Không ghi đè kết quả cũ khi thay cấu hình; mỗi run cần có experiment ID, config và seed riêng. Nếu prompt chứa dữ liệu nhạy cảm, không lưu vào artifact công khai.

## 16. Đánh giá chất lượng decoding

Không có một metric đơn lẻ phản ánh đầy đủ chất lượng văn bản sinh. Dùng nhiều góc nhìn bổ sung.

### 16.1. Relevance / prompt adherence

Đầu ra có tiếp tục đúng chủ đề, tuân theo điều kiện và không tự chuyển sang nội dung không liên quan không? Human reviewers có thể chấm theo rubric 1–5.

### 16.2. Fluency và coherence

Đầu ra có ngữ pháp, liên kết câu, tính nhất quán và mạch lạc không? Với character-level model nhỏ, lỗi chính tả và dấu tiếng Việt có thể xuất hiện; ghi nhận riêng.

### 16.3. Diversity

Đo mức độ đa dạng giữa nhiều generations cho cùng prompt và giữa các prompts. Có thể dùng distinct-n, unique n-gram ratio hoặc self-BLEU như chỉ số phụ. Diversity cao không đồng nghĩa chất lượng cao nếu văn bản mất nghĩa.

### 16.4. Repetition

Đo tỷ lệ n-gram lặp lại, chuỗi lặp liên tiếp hoặc đoạn văn lặp. Greedy và temperature thấp đôi khi dễ rơi vào vòng lặp, nhưng kết quả phụ thuộc model và corpus.

### 16.5. Length và EOS behavior

Báo output length, tỷ lệ dừng bằng EOS, tỷ lệ chạm max_new_tokens và tỷ lệ output rỗng. Không so sánh repetition rate mà bỏ qua khác biệt lớn về độ dài.

### 16.6. Validity và safety

Kiểm tra output rỗng, encoding lỗi, nội dung ngoài domain và thông tin nhạy cảm nếu corpus có nguy cơ ghi nhớ. Một model nhỏ không được mặc định là an toàn vì có ít tham số.

## 17. Python — metrics diversity và repetition đơn giản

Với corpus tiếng Việt, ví dụ dùng whitespace tokenization ở mức từ để minh họa. Nếu cần đánh giá chuẩn hơn, cố định một Vietnamese tokenizer và version của nó cho mọi candidate.

~~~python
import re

def word_tokens(text):
    return re.findall(r"\w+|[^\w\s]", text.lower(), flags=re.UNICODE)


def distinct_n(text, n=2):
    tokens = word_tokens(text)
    if len(tokens) < n:
        return 0.0

    ngrams = [
        tuple(tokens[index:index + n])
        for index in range(len(tokens) - n + 1)
    ]
    return len(set(ngrams)) / len(ngrams)


def repeated_ngram_rate(text, n=3):
    tokens = word_tokens(text)
    if len(tokens) < n:
        return 0.0

    ngrams = [
        tuple(tokens[index:index + n])
        for index in range(len(tokens) - n + 1)
    ]
    return 1.0 - len(set(ngrams)) / len(ngrams)


def text_length_stats(text):
    return {
        "characters": len(text),
        "words": len(word_tokens(text)),
        "distinct_1": distinct_n(text, 1),
        "distinct_2": distinct_n(text, 2),
        "repeated_trigram_rate": repeated_ngram_rate(text, 3),
    }
~~~

Các chỉ số này không đánh giá factuality, relevance hay ngữ pháp. Khi output ngắn, distinct-n có thể thay đổi mạnh; luôn báo length cùng metrics.

## 18. Human evaluation theo rubric

Đánh giá thủ công cần có protocol để tránh người chấm ưu ái một decoding method.

### 18.1. Rubric gợi ý

| Tiêu chí | 1 điểm | 3 điểm | 5 điểm |
|---|---|---|---|
| Relevance | Lạc đề | Liên quan một phần | Bám prompt rõ |
| Fluency | Khó đọc | Đọc được nhưng nhiều lỗi | Tự nhiên, dễ đọc |
| Coherence | Rời rạc | Có liên kết nhưng thiếu ổn định | Mạch lạc |
| Repetition | Lặp nghiêm trọng | Có lặp | Ít lặp không cần thiết |
| Usefulness | Không hữu ích | Có vài ý dùng được | Nội dung hữu ích |

### 18.2. Blind review

Ẩn tên decoding method, xáo trộn thứ tự output và dùng cùng prompts. Nếu có nhiều reviewers, báo số người chấm và agreement. Không chỉ lấy một nhận xét thuận lợi.

### 18.3. Pairwise preference

Có thể yêu cầu reviewer chọn output A, B hoặc tie theo từng prompt. Randomize trái/phải để giảm position bias. Báo tỷ lệ preference và uncertainty.

### 18.4. Failure analysis

Gắn tags như:
- Lặp token/phrase;
- Sai dấu hoặc lỗi từ;
- Chuyển chủ đề;
- Kết thúc đột ngột;
- Bịa thông tin;
- Không tuân thủ prompt;
- Lặp lại prompt;
- Không tạo được nội dung có nghĩa.

## 19. So sánh latency và generation throughput

### 19.1. Định nghĩa phép đo

Đo thời gian từ khi tokenized prompt sẵn sàng đến khi generation hoàn tất, hoặc đo riêng model-only latency. Nêu rõ có tính tokenizer, data transfer và decode text hay không.

### 19.2. Warm-up và synchronization

Với CUDA, synchronize trước và sau vùng đo để tránh đọc thời gian khi kernels chưa hoàn thành. Tách cold-start khỏi steady-state.

### 19.3. Tokens per second

\[
TokensPerSecond=
\frac{\text{number of generated tokens}}
{\text{elapsed seconds}}.
\]

Báo batch size, prompt length, output length, device, precision và decoding strategy. Greedy/top-k/top-p có overhead khác nhau; sampling còn cần softmax/filtering.

### 19.4. Không so latency khi output lengths khác nhau mà không ghi

Một method dừng sớm có thể có latency thấp hơn vì sinh ít token. Báo latency/request và tokens/second, kèm số token thực tế.

## 20. Python — đo generation latency

~~~python
import math
import time
import torch

def synchronize_if_cuda(device):
    if device.type == "cuda":
        torch.cuda.synchronize(device)


def benchmark_generation(
    generate_fn,
    device,
    repetitions=20,
):
    device = torch.device(device)

    # Warm-up calls are excluded from measurement.
    for _ in range(3):
        generate_fn()
    synchronize_if_cuda(device)

    elapsed_values = []
    token_counts = []

    for _ in range(repetitions):
        synchronize_if_cuda(device)
        start = time.perf_counter()
        generated_token_count = int(generate_fn())
        synchronize_if_cuda(device)
        elapsed = time.perf_counter() - start

        elapsed_values.append(elapsed)
        token_counts.append(generated_token_count)

    elapsed_total = sum(elapsed_values)
    total_tokens = sum(token_counts)

    ordered = sorted(elapsed_values)
    p95_index = min(
        len(ordered) - 1,
        max(0, math.ceil(0.95 * len(ordered)) - 1),
    )

    return {
        "mean_latency_ms": (
            1000.0 * elapsed_total / repetitions
        ),
        "p95_latency_ms": 1000.0 * ordered[p95_index],
        "tokens_per_second": (
            total_tokens / max(elapsed_total, 1e-12)
        ),
        "repetitions": repetitions,
        "total_generated_tokens": total_tokens,
    }
~~~

generate_fn phải thực hiện một generation và trả về số token mới được sinh. Dùng cùng prompt set và seed policy cho các strategies. Với phép đo end-to-end, đưa tokenizer và text decoding vào callback; nếu đo model-only, chuẩn bị input trước và ghi rõ ranh giới.

## 21. Tổng hợp kết quả decoding

Một bảng kết quả nên có các cột:

| Method | Human relevance | Fluency | Distinct-2 | Repeated 3-gram | Mean tokens | Tokens/s |
|---|---:|---:|---:|---:|---:|---:|
| Greedy | ... | ... | ... | ... | ... | ... |
| Temperature | ... | ... | ... | ... | ... | ... |
| Top-k | ... | ... | ... | ... | ... | ... |
| Top-p | ... | ... | ... | ... | ... | ... |

Các ô ... được điền từ thực nghiệm. Không điền số minh họa thành kết quả đo. Tổng hợp trên cùng prompts và số generations; báo mean/median và độ biến thiên. Nếu chỉ có một prompt hoặc một generation, không thể kết luận về behavior tổng quát.

### 21.1. Diễn giải trade-off

- Greedy có thể ổn định nhưng lặp và ít đa dạng;
- Temperature thấp có thể tăng tính bảo thủ;
- Temperature cao có thể tăng diversity nhưng giảm relevance/fluency;
- Top-k kiểm soát candidate pool bằng số lượng cố định;
- Top-p điều chỉnh candidate pool theo phân phối hiện tại.

Đây là xu hướng có thể quan sát, không phải kết quả luôn đúng. Một model nhỏ hoặc corpus hẹp có thể tạo ra kết quả khác.

### 21.2. Chọn decoding theo mục tiêu

Nếu cần output ổn định và tái lập, greedy có thể là baseline phù hợp. Nếu cần nhiều biến thể, top-k/top-p có thể hữu ích. Nếu task yêu cầu factuality hoặc tuân thủ format, cần đánh giá lỗi và validity thay vì chỉ tối ưu diversity.

## 22. Ablation và câu hỏi mở rộng

Sau baseline, chọn từng thay đổi một:

1. Thay block size 64/128/256;
2. Thay model depth hoặc embedding dimension;
3. So sánh dropout;
4. So sánh số training steps;
5. Thay temperature;
6. Thay top-k;
7. Thay top-p;
8. So sánh kết hợp top-k và top-p;
9. Thử repetition penalty và đo tác dụng phụ;
10. Thay character tokenizer bằng BPE/SentencePiece.

Không thay đồng thời nhiều thành phần nếu muốn quy kết nguyên nhân. Mọi tuning dùng validation; test dành cho cấu hình đã khóa.

## 23. Những giới hạn cần ghi nhận

- Character-level vocabulary nhỏ nhưng sequence dài;
- Model nhỏ và corpus nhỏ có thể học thuộc hoặc lặp văn bản;
- Test loss phụ thuộc domain và chất lượng corpus;
- Distinct-n không đo ý nghĩa hoặc tính đúng sự thật;
- Human ratings phụ thuộc rubric và người chấm;
- Không có KV cache nên generation chậm hơn implementation production;
- Sampling methods có thể cần tuning riêng;
- Một benchmark nhỏ không chứng minh năng lực tổng quát;
- Model có thể tái tạo đoạn training text nếu corpus nhỏ hoặc lặp nhiều;
- Kết quả không đại diện cho pretrained SLM hiện đại.

Nếu phát hiện model ghi nhớ dữ liệu nhạy cảm hoặc nội dung không được phép, không phát hành checkpoint/output; xem lại corpus, deduplication, privacy controls và quy trình quản trị.

## 24. Các lỗi thường gặp

1. **Chia train/test theo ký tự hoặc windows trước:** tạo near-duplicate leakage.
2. **Fit vocabulary trên toàn corpus:** đưa thông tin test vào preprocessing.
3. **Không chuẩn hóa Unicode:** một ký tự có thể được biểu diễn thành nhiều code points.
4. **Quên EOS:** model khó học ranh giới tài liệu và dừng generation.
5. **Target không dịch một token:** objective không còn là next-token prediction đúng.
6. **Thiếu causal mask:** model nhìn thấy tương lai trong training.
7. **Dùng test loss để chọn checkpoint:** test set bị leakage vào model selection.
8. **Chỉ chạy một seed:** không đo variance.
9. **So decoding bằng prompts khác nhau:** input composition gây nhiễu.
10. **Dùng số token khác nhau mà không báo:** latency/repetition khó so.
11. **Coi perplexity là chất lượng văn bản:** PPL không đo đầy đủ relevance hoặc factuality.
12. **Chỉ tối ưu distinct-n:** model có thể sinh đa dạng nhưng vô nghĩa.
13. **Không báo output length:** repetition metrics bị diễn giải sai.
14. **Tune temperature/top-p trên test:** test không còn độc lập.
15. **Chỉ trình bày ví dụ tốt:** che failure modes.
16. **Không blind human evaluation:** tạo evaluator bias.
17. **Không cố định seed:** khó tái lập stochastic generation.
18. **Không synchronize CUDA:** latency đo thiếu thời gian thực thi.
19. **Quên giới hạn context window:** prompt quá dài hoặc bị cắt không rõ ràng.
20. **Coi char-level prototype là SLM production:** phạm vi kết luận vượt quá thiết kế.

## 25. Bài tập thực hành

### Bài 1 — Next-token targets

Cho token sequence [a, b, c, d, EOS].

1. Input và target được tạo như thế nào?
2. Vì sao target dịch một vị trí?
3. Causal mask ngăn lỗi gì?

### Bài 2 — Temperature

Một bước có logits [2.0, 1.0, 0.0].

1. Temperature thấp hơn 1 làm phân phối thay đổi theo hướng nào?
2. Temperature lớn hơn 1 có thể tạo lợi ích và rủi ro gì?
3. Vì sao không nên chọn temperature bằng test set?

### Bài 3 — Top-k và top-p

Phân biệt top-k=10 với top-p=0.9.

1. Phương pháp nào giữ số candidates cố định?
2. Phương pháp nào thay đổi số candidates theo phân phối?
3. Nêu một tình huống top-p giữ nhiều token hơn top-k.

### Bài 4 — Perplexity

Model A có character-level test loss 2,0; Model B có loss 2,2.

1. Tính perplexity tương ứng gần đúng.
2. Model nào gán likelihood cao hơn cho held-out characters?
3. Vì sao không thể từ đó kết luận greedy output của A luôn tốt hơn?

### Bài 5 — Repetition và diversity

Top-p có distinct-2 cao hơn greedy nhưng human relevance thấp hơn.

1. Kết quả gợi ý trade-off nào?
2. Có nên chọn top-p chỉ vì distinct-2 cao hơn?
3. Đề xuất thêm metrics/review.

### Bài 6 — Data leakage

Một tài liệu dài được chia thành windows, sau đó random split windows vào train/test.

1. Vì sao cách làm này tạo leakage?
2. Đơn vị split phù hợp hơn là gì?
3. Nếu cùng tác giả có nhiều tài liệu, cần kiểm tra thêm điều gì?

### Bài 7 — Generation benchmark

Greedy sinh trung bình 80 tokens trong 0,8 giây; top-p sinh 120 tokens trong 1,2 giây.

1. Tính tokens/second của mỗi phương pháp.
2. Vì sao latency/request một mình chưa đủ?
3. Cần giữ điều kiện nào giống nhau?

### Bài 8 — Thiết kế báo cáo

Thiết kế bảng báo cáo cho bốn decoding methods, gồm prompt count, generation seeds, output length, relevance, fluency, diversity, repetition, EOS rate, latency và tokens/second. Nêu cách chọn prompts, cách blind reviewers và cách khóa test protocol.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Bài 1.** Input [a,b,c,d], target [b,c,d,EOS]. Target dịch một vị trí để mỗi vị trí dự đoán token kế tiếp. Causal mask ngăn model sử dụng token tương lai khi dự đoán.

**Bài 2.** Temperature thấp làm softmax sắc hơn, tăng xác suất tương đối của token đứng đầu; temperature cao làm phân phối phẳng hơn. Temperature cao có thể tăng diversity nhưng cũng tăng token không phù hợp. Chọn temperature trên validation, vì chọn bằng test sẽ overfit evaluation set.

**Bài 3.** Top-k giữ tối đa k candidates; top-p giữ tập nhỏ nhất có cumulative probability đạt p nên số candidates thay đổi. Khi phân phối phẳng, top-p có thể cần giữ nhiều hơn 10 tokens để đạt 0,9 probability mass.

**Bài 4.** PPL A = \(e^2\approx7,39\); PPL B = \(e^{2,2}\approx9,03\). A có likelihood tốt hơn trên held-out characters theo teacher forcing. Greedy generation là chuỗi lựa chọn local argmax và không được đo trực tiếp bởi average teacher-forced loss; fluency/relevance còn phụ thuộc decoding và task.

**Bài 5.** Top-p có thể đa dạng hơn nhưng ít bám prompt hoặc kém mạch lạc. Không chọn chỉ theo distinct-2. Bổ sung relevance, fluency, repetition, length, validity và blind human review.

**Bài 6.** Windows gần nhau chứa nhiều ký tự giống nhau; train có thể gần như đã thấy test context. Split theo document/source trước khi tạo windows. Nếu cùng tác giả/series, cân nhắc group split theo author/source hoặc thời gian.

**Bài 7.** Cả hai đạt 100 tokens/second. Top-p có latency/request lớn hơn vì sinh nhiều tokens. Cần báo latency, length và tokens/s cùng prompt, hardware, precision, warm-up, seed policy và stop rule.

**Bài 8.** Chọn prompts đại diện trước; dùng cùng prompts và token budget; chạy nhiều seeds cho phương pháp stochastic; blind và randomize output order; dùng rubric cố định; báo aggregate và per-prompt results, length, EOS, diversity/repetition, latency/tokens/s; tuning trên validation và đánh giá test một lần sau khi khóa config.

</details>

## 26. Checklist hoàn thành dự án

**Dữ liệu**

- [ ] Corpus có nguồn/license và quyền sử dụng rõ ràng.
- [ ] Văn bản được chuẩn hóa Unicode và deduplicate.
- [ ] Train/validation/test split theo document/group/time phù hợp.
- [ ] Vocabulary chỉ được xây dựng từ train.
- [ ] Lưu split manifest và unknown-character rate.

**Mô hình và huấn luyện**

- [ ] Input/target dịch một token.
- [ ] Causal mask chặn future tokens.
- [ ] Model config, parameter count và seeds được lưu.
- [ ] Training loss và validation loss được ghi.
- [ ] Checkpoint được chọn bằng validation.
- [ ] Test loss/PPL chỉ được báo sau khi khóa model.

**Decoding**

- [ ] Có greedy, temperature, top-k và top-p.
- [ ] Dùng cùng checkpoint, prompts và max token budget.
- [ ] Có nhiều generation seeds.
- [ ] Ghi EOS rate, output length và decoding parameters.
- [ ] Không tune decoding trên test.

**Đánh giá**

- [ ] Báo character-level test perplexity đúng ngữ nghĩa.
- [ ] Báo relevance, fluency, coherence và diversity.
- [ ] Đo repetition và output length.
- [ ] Human review được blind và dùng rubric cố định.
- [ ] Báo latency, tokens/second, hardware và warm-up.
- [ ] Có failure cases và giới hạn corpus/model.

**Tái lập và báo cáo**

- [ ] Lưu code, config, checkpoint hash và package versions.
- [ ] Lưu prompts, seeds và generated outputs.
- [ ] Ghi rõ mọi tuning trials và protocol changes.
- [ ] Phân biệt kết quả minh họa với kết quả đo.
- [ ] Không khái quát prototype thành năng lực SLM production.

Dự án này cho thấy mô hình ngôn ngữ và decoding strategy là hai thành phần khác nhau của hệ thống sinh. Training objective quyết định phân phối token mà model học được; greedy, temperature, top-k và top-p quyết định cách chọn chuỗi từ phân phối đó. Perplexity trên held-out text giúp đánh giá model, trong khi relevance, fluency, diversity, repetition, human review và latency giúp so sánh cách giải mã. Một báo cáo có split độc lập, cùng prompts/budgets, nhiều seeds và failure analysis sẽ cho kết luận đáng tin cậy hơn về trade-off giữa tính ổn định, độ đa dạng và chi phí sinh văn bản trong **AI_DEEP_LEARNING**.

