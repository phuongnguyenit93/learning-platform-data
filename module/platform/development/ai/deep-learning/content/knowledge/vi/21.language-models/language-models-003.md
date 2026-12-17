# Xây dựng mô hình ngôn ngữ nhỏ để quan sát quy luật học

> **Chương:** Mô hình ngôn ngữ  
> **Mô-đun:** AI_DEEP_LEARNING

Một mô hình ngôn ngữ (language model, LM) học cách dự đoán token tiếp theo dựa trên các token đã xuất hiện. Dù một mô hình hiện đại có thể chứa hàng tỷ tham số, nguyên lý huấn luyện cơ bản vẫn có thể quan sát bằng một mô hình rất nhỏ: chuẩn hóa văn bản, tạo tokenizer, xây dựng mạng causal, tối ưu cross-entropy và đánh giá trên dữ liệu chưa dùng để cập nhật trọng số.

Mục tiêu của bài này không phải tạo ra một chatbot có chất lượng sản phẩm. Ta xây dựng một **mô hình ngôn ngữ nhỏ (small language model, SLM)** để nhìn thấy các quy luật học quan trọng: loss giảm theo dữ liệu và compute, mô hình lớn hơn có thể học nhanh hơn nhưng dễ overfit khi dữ liệu ít, context dài chỉ hữu ích khi tác vụ có phụ thuộc xa, và validation loss có thể tăng trở lại dù training loss tiếp tục giảm.

Ta dùng một decoder-only Transformer ở mức ký tự (character-level) bằng PyTorch. Cách làm này giúp code ngắn, dễ kiểm tra causal mask và không cần thư viện tokenizer bên ngoài. Sau khi hiểu pipeline, có thể thay tokenizer ký tự bằng BPE/subword và dùng corpus lớn hơn.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả bài toán causal language modeling và next-token prediction.
2. Chuẩn bị corpus, tokenizer đơn giản và train/validation split tránh leakage.
3. Xây dựng decoder-only Transformer nhỏ với causal self-attention.
4. Huấn luyện mô hình bằng cross-entropy, theo dõi loss và perplexity.
5. Sinh văn bản tự hồi quy với temperature và top-k sampling.
6. Quan sát underfitting, overfitting, tác động của dữ liệu, kích thước mô hình, context length và learning rate.
7. Thiết kế thí nghiệm scaling nhỏ với ngân sách dữ liệu/compute được kiểm soát.
8. Nhận biết giới hạn của một mô hình ký tự nhỏ và tránh khái quát quá mức từ kết quả toy experiment.

## 1. Mô hình ngôn ngữ học điều gì?

### 1.1. Phân rã xác suất chuỗi

Với chuỗi token $x_1,x_2,\ldots,x_T$, mô hình ngôn ngữ tự hồi quy phân rã xác suất chuỗi thành:

$$
P(x_1,\ldots,x_T)
=
\prod_{t=1}^{T}P(x_t\mid x_1,\ldots,x_{t-1}).
$$

Nghĩa là tại mỗi vị trí, mô hình dự đoán token kế tiếp dựa trên phần tiền tố (prefix). Trong huấn luyện, toàn bộ chuỗi đã có sẵn; ta dịch chuỗi một vị trí để tạo input và target:

- Input: `x_1, x_2, \ldots, x_{T-1}`
- Target: `x_2, x_3, \ldots, x_T`

Mỗi vị trí input học dự đoán token kế tiếp tương ứng. Causal mask bảo đảm biểu diễn ở vị trí $t$ không nhìn thấy token tương lai.

### 1.2. Next-token cross-entropy

Nếu $p_\theta(x_t\mid x_{<t})$ là xác suất mô hình gán cho token đúng, negative log-likelihood trung bình là:

$$
\mathcal{L}_{\mathrm{CE}}
=
-\frac{1}{N}
\sum_{t=1}^{N}
\log p_\theta(x_t\mid x_{<t}).
$$

Cross-entropy thấp nghĩa là mô hình gán xác suất cao hơn cho token thực tế trên tập đang đo. Đây là mục tiêu huấn luyện phổ biến cho causal language model.

Perplexity được định nghĩa:

$$
\mathrm{PPL}=\exp(\mathcal{L}_{\mathrm{CE}}).
$$

Nếu loss tính bằng log tự nhiên và trung bình trên cùng đơn vị token, perplexity có thể được hiểu như số lựa chọn hiệu dụng mà mô hình còn phân vân ở mỗi vị trí. PPL càng thấp thường càng tốt trên cùng một tập đánh giá và cùng tokenizer. Không nên so PPL trực tiếp giữa hai tokenizer hoặc hai đơn vị token khác nhau.

### 1.3. Vì sao mô hình cần causal mask?

Nếu token tại vị trí $t$ được phép nhìn token $t+1$, mô hình có thể đọc trực tiếp đáp án trong lúc huấn luyện. Khi đó loss thấp nhưng không phản ánh khả năng dự đoán thực tế.

Với self-attention, causal mask chặn các phần tử phía trên đường chéo của ma trận attention. Query ở vị trí $t$ chỉ được attention tới key ở vị trí $j\le t$.

```text
Vị trí query:  1  2  3  4
Key được thấy:
q1             x
q2             x  x
q3             x  x  x
q4             x  x  x  x
```

Causal mask là điều kiện nền tảng để huấn luyện và sinh tự hồi quy nhất quán.

## 2. Phạm vi của mô hình thực hành

Ta chọn **character-level decoder-only Transformer**:

- Token là một ký tự Unicode sau khi chuẩn hóa văn bản.
- Token embedding chuyển ID ký tự thành vector.
- Positional embedding cung cấp thông tin thứ tự.
- Transformer block gồm causal self-attention và feed-forward network.
- Linear head dự đoán phân phối ký tự tiếp theo.

Ưu điểm của character-level:
- Dễ tự xây tokenizer.
- Vocabulary nhỏ.
- Nhìn được cách mô hình học dấu câu, khoảng trắng và mẫu ký tự.
- Không cần cài thư viện tokenizer.

Giới hạn:
- Chuỗi ký tự dài hơn nhiều so với chuỗi subword cho cùng một văn bản.
- Mô hình phải học quy tắc từ và ngữ nghĩa qua nhiều bước ký tự.
- PPL theo ký tự không so sánh trực tiếp với PPL theo BPE token.
- Một vocabulary ký tự chỉ phù hợp corpus và chuẩn Unicode cụ thể.

Trong tiếng Việt, một chữ có thể được biểu diễn bằng ký tự dựng sẵn hoặc chuỗi dấu kết hợp. Vì vậy nên chuẩn hóa Unicode NFC trước khi tạo vocabulary để giảm các dạng biểu diễn tương đương.

## 3. Chuẩn bị dữ liệu và tokenizer

### 3.1. Corpus

Một corpus tốt cho thí nghiệm nên:
- Thuộc cùng miền nội dung với mục tiêu.
- Có đủ độ dài và đa dạng câu.
- Loại bỏ dữ liệu trùng lặp quá mức.
- Không chứa văn bản validation/test bị đưa vào train.
- Có quy tắc chuẩn hóa thống nhất.

Để code chạy ngay, ta cung cấp một corpus minh họa nhỏ. Khi thực hành nghiêm túc, hãy đặt dữ liệu văn bản của bạn vào file `corpus.txt` cùng thư mục chạy chương trình. Corpus mẫu chỉ giúp kiểm tra pipeline và quan sát overfitting; nó không đủ để kết luận về năng lực ngôn ngữ tổng quát.

### 3.2. Tách train và validation theo tài liệu

Không nên chia ngẫu nhiên từng ký tự của cùng một tài liệu vào train và validation. Những đoạn gần như giống nhau có thể xuất hiện ở cả hai tập, khiến validation quá lạc quan.

Ưu tiên:
- Chia theo tài liệu/nguồn.
- Với dữ liệu thời gian, dùng chia theo thời điểm.
- Loại bỏ bản sao hoặc near-duplicate xuyên split.
- Chỉ dùng validation để chọn hyperparameter/checkpoint; giữ test độc lập cho đánh giá cuối.

Đoạn code dưới đây tách theo đoạn văn. Với corpus thực, nên dùng document ID và split manifest rõ ràng.

### 3.3. Mã hóa ký tự

Tokenizer đơn giản ánh xạ mỗi ký tự thành một số nguyên:

$$
\mathrm{encode}:\text{text}\rightarrow\text{IDs},
\qquad
\mathrm{decode}:\text{IDs}\rightarrow\text{text}.
$$

Ta thêm một ID `UNK` để xử lý ký tự ngoài alphabet của corpus. Trong ví dụ, alphabet ký tự được cố định từ tập ký tự xuất hiện trong corpus trước khi huấn luyện; trọng số mô hình chỉ được cập nhật trên train split. Đây là lựa chọn tiện lợi cho tokenizer ký tự vì ta chỉ lấy danh sách ký hiệu, không dùng tần suất hay target validation để học tham số. Với một test set được niêm phong nghiêm ngặt, nên định nghĩa alphabet từ trước hoặc dùng tokenizer được fit trên train và có quy tắc unknown-token được huấn luyện phù hợp.

```python
from pathlib import Path
import unicodedata

demo_text = """
Học máy bắt đầu từ dữ liệu và một mục tiêu có thể đo lường.
Mô hình ngôn ngữ dự đoán ký tự hoặc token tiếp theo dựa trên ngữ cảnh.
Khi đọc một câu, mô hình dần học dấu cách, dấu câu và những mẫu thường gặp.

Một thí nghiệm tốt chỉ thay đổi một yếu tố tại một thời điểm.
Ta ghi lại loss huấn luyện, loss validation và số token đã xử lý.
Nếu loss train giảm nhưng loss validation tăng, mô hình có thể đang ghi nhớ dữ liệu.

Attention cho phép mỗi vị trí kết hợp thông tin từ những vị trí trước đó.
Causal mask ngăn mô hình nhìn thấy token ở tương lai.
Embedding biểu diễn token bằng vector và positional embedding cung cấp thứ tự.

Dữ liệu đa dạng giúp mô hình gặp nhiều cách diễn đạt khác nhau.
Dữ liệu trùng lặp có thể làm kết quả đánh giá lạc quan.
Một tập validation độc lập giúp phát hiện mô hình không tổng quát hóa.

Learning rate quá lớn có thể làm loss dao động hoặc tăng.
Learning rate quá nhỏ có thể khiến quá trình học tiến triển chậm.
Batch size ảnh hưởng độ nhiễu của gradient và hiệu quả sử dụng phần cứng.

Mô hình nhỏ có thể học cấu trúc cục bộ trước khi học quan hệ xa.
Context dài chỉ hữu ích nếu thông tin xa có liên quan tới mục tiêu.
Ta cần đo kết quả trên những ví dụ thật sự đòi hỏi ghi nhớ dài hạn.

Một mô hình tốt cần được đánh giá bằng dữ liệu chưa dùng để cập nhật trọng số.
Loss là tín hiệu định lượng, còn mẫu sinh giúp ta quan sát lỗi định tính.
Không nên kết luận chỉ từ một lần chạy hoặc một ví dụ sinh văn bản.
"""

corpus_path = Path("corpus.txt")
if corpus_path.exists():
    raw_text = corpus_path.read_text(encoding="utf-8")
else:
    raw_text = demo_text

raw_text = unicodedata.normalize("NFC", raw_text.strip())
documents = [part.strip() for part in raw_text.split("\n\n") if part.strip()]

if len(documents) < 2:
    raise ValueError(
        "Cần ít nhất hai tài liệu/đoạn độc lập để tách train và validation."
    )

split_at = max(1, int(0.8 * len(documents)))
train_text = "\n\n".join(documents[:split_at])
val_text = "\n\n".join(documents[split_at:])

# Character alphabet là quy ước tokenizer cố định lấy từ corpus;
# trọng số mô hình vẫn chỉ được cập nhật bằng train split.
chars = sorted(set(raw_text))
stoi = {ch: i for i, ch in enumerate(chars)}
unk_id = len(chars)
itos = chars + ["<UNK>"]
vocab_size = len(itos)

def encode(text):
    text = unicodedata.normalize("NFC", text)
    return [stoi.get(ch, unk_id) for ch in text]

def decode(ids):
    return "".join(
        itos[int(i)] if int(i) != unk_id else "�"
        for i in ids
    )

print("Train characters:", len(train_text))
print("Validation characters:", len(val_text))
print("Vocabulary size:", vocab_size)
```

Việc tách theo đoạn văn chỉ là ví dụ. Nếu các đoạn đều được cắt từ cùng một tài liệu dài, chúng vẫn có thể chia sẻ nội dung gần nhau. Với dữ liệu thực, hãy split theo document/source/time trước khi chuẩn hóa hoặc tạo cửa sổ training.

### 3.4. Tạo các cặp input-target

Với context length $T$, mỗi batch gồm các cửa sổ độ dài $T$ và target dịch sang phải một ký tự:

```python
import torch

torch.manual_seed(42)

device = torch.device(
    "cuda" if torch.cuda.is_available() else "cpu"
)

train_data = torch.tensor(encode(train_text), dtype=torch.long)
val_data = torch.tensor(encode(val_text), dtype=torch.long)

block_size = 96
batch_size = 16

def get_batch(split):
    source = train_data if split == "train" else val_data

    if len(source) < block_size + 1:
        raise ValueError(
            f"{split} cần dài hơn block_size + 1 ký tự"
        )

    starts = torch.randint(
        0,
        len(source) - block_size,
        (batch_size,),
    )

    x = torch.stack([
        source[i:i + block_size] for i in starts
    ])
    y = torch.stack([
        source[i + 1:i + block_size + 1] for i in starts
    ])

    return x.to(device), y.to(device)
```

Mỗi target ở vị trí $t$ là ký tự ngay sau input tại vị trí $t$. Các cửa sổ được lấy ngẫu nhiên trong split, nhưng không vượt ranh giới train/validation.

Nếu corpus quá ngắn, tăng dữ liệu hoặc giảm block size. Không nên lặp dữ liệu mẫu nhiều lần chỉ để vượt điều kiện độ dài rồi coi validation là độc lập.

## 4. Xây dựng decoder-only Transformer nhỏ

### 4.1. Cấu trúc tổng thể

```mermaid
flowchart TD
    A[Input token IDs] --> B[Token embedding]
    C[Position IDs] --> D[Position embedding]
    B --> E[Add embeddings]
    D --> E
    E --> F[Transformer block 1]
    F --> G[Transformer block 2]
    G --> H[Final LayerNorm]
    H --> I[Linear language-model head]
    I --> J[Next-token logits]
    J --> K[Cross-entropy with shifted targets]
```

Các thành phần:
- **Token embedding:** học vector cho mỗi ký tự.
- **Position embedding:** biểu diễn vị trí trong context.
- **Causal self-attention:** trộn thông tin từ các vị trí trước và hiện tại.
- **Feed-forward network:** biến đổi đặc trưng riêng tại mỗi vị trí.
- **Residual connection và LayerNorm:** hỗ trợ tối ưu.
- **Language-model head:** tạo logits trên vocabulary.

### 4.2. Attention có causal mask

Ta dùng `nn.MultiheadAttention` của PyTorch. Với boolean attention mask, giá trị `True` nghĩa là vị trí đó bị chặn. Ma trận mask tam giác trên bảo đảm query không nhìn thấy key ở tương lai.

### 4.3. Code mô hình

```python
import torch.nn as nn
import torch.nn.functional as F


class CausalSelfAttention(nn.Module):
    def __init__(self, n_embd, n_head, dropout):
        super().__init__()
        if n_embd % n_head != 0:
            raise ValueError("n_embd phải chia hết cho n_head")

        self.attn = nn.MultiheadAttention(
            embed_dim=n_embd,
            num_heads=n_head,
            dropout=dropout,
            batch_first=True,
        )
        self.resid_dropout = nn.Dropout(dropout)

    def forward(self, x):
        _, time_steps, _ = x.shape

        # True tại vị trí tương lai: attention không được nhìn.
        causal_mask = torch.triu(
            torch.ones(
                time_steps,
                time_steps,
                dtype=torch.bool,
                device=x.device,
            ),
            diagonal=1,
        )

        out, _ = self.attn(
            x, x, x,
            attn_mask=causal_mask,
            need_weights=False,
        )
        return self.resid_dropout(out)


class TransformerBlock(nn.Module):
    def __init__(self, n_embd, n_head, dropout):
        super().__init__()
        self.ln1 = nn.LayerNorm(n_embd)
        self.attn = CausalSelfAttention(
            n_embd, n_head, dropout
        )
        self.ln2 = nn.LayerNorm(n_embd)
        self.ffn = nn.Sequential(
            nn.Linear(n_embd, 4 * n_embd),
            nn.GELU(),
            nn.Linear(4 * n_embd, n_embd),
            nn.Dropout(dropout),
        )

    def forward(self, x):
        x = x + self.attn(self.ln1(x))
        x = x + self.ffn(self.ln2(x))
        return x


class TinyLanguageModel(nn.Module):
    def __init__(
        self,
        vocab_size,
        block_size,
        n_embd=96,
        n_head=4,
        n_layer=3,
        dropout=0.1,
    ):
        super().__init__()
        self.block_size = block_size

        self.token_emb = nn.Embedding(vocab_size, n_embd)
        self.position_emb = nn.Embedding(block_size, n_embd)

        self.blocks = nn.Sequential(*[
            TransformerBlock(n_embd, n_head, dropout)
            for _ in range(n_layer)
        ])

        self.final_norm = nn.LayerNorm(n_embd)
        self.lm_head = nn.Linear(n_embd, vocab_size)

        self.apply(self._init_weights)

    @staticmethod
    def _init_weights(module):
        if isinstance(module, nn.Linear):
            nn.init.normal_(module.weight, mean=0.0, std=0.02)
            if module.bias is not None:
                nn.init.zeros_(module.bias)
        elif isinstance(module, nn.Embedding):
            nn.init.normal_(module.weight, mean=0.0, std=0.02)

    def forward(self, idx, targets=None):
        batch, time_steps = idx.shape
        if time_steps > self.block_size:
            raise ValueError("Sequence dài hơn block_size")

        positions = torch.arange(
            time_steps, device=idx.device
        )

        x = (
            self.token_emb(idx)
            + self.position_emb(positions)[None, :, :]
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

    @torch.no_grad()
    def generate(
        self,
        idx,
        max_new_tokens,
        temperature=1.0,
        top_k=None,
    ):
        self.eval()

        for _ in range(max_new_tokens):
            idx_cond = idx[:, -self.block_size:]
            logits, _ = self(idx_cond)
            logits = logits[:, -1, :]

            temperature = max(float(temperature), 1e-5)
            logits = logits / temperature

            if top_k is not None:
                k = min(int(top_k), logits.size(-1))
                if k < 1:
                    raise ValueError("top_k phải là số nguyên dương")
                values, _ = torch.topk(logits, k)
                cutoff = values[:, [-1]]
                logits = logits.masked_fill(
                    logits < cutoff,
                    float("-inf"),
                )

            probabilities = torch.softmax(logits, dim=-1)
            next_id = torch.multinomial(probabilities, num_samples=1)
            idx = torch.cat([idx, next_id], dim=1)

        return idx


n_embd = 96
n_head = 4
n_layer = 3
dropout = 0.1

model = TinyLanguageModel(
    vocab_size=vocab_size,
    block_size=block_size,
    n_embd=n_embd,
    n_head=n_head,
    n_layer=n_layer,
    dropout=dropout,
).to(device)

num_parameters = sum(
    parameter.numel() for parameter in model.parameters()
)
print(f"Parameters: {num_parameters:,}")
```

Đây là một Transformer nhỏ để học nguyên lý. Nó chưa dùng KV cache, mixed precision, weight tying, RoPE, FlashAttention hoặc các tối ưu serving. Trong hàm generate, mô hình chạy lại context hiện tại ở mỗi bước để code đơn giản; bài về KV cache giải thích cách tránh tính lại K/V của prefix.

## 5. Huấn luyện mô hình

### 5.1. Ước lượng loss trên train và validation

Khi đánh giá, cần tắt dropout và không tạo gradient:

```python
@torch.no_grad()
def estimate_loss(model, eval_iters=20):
    model.eval()
    results = {}

    for split in ("train", "val"):
        losses = torch.zeros(eval_iters)

        for k in range(eval_iters):
            xb, yb = get_batch(split)
            _, loss = model(xb, yb)
            losses[k] = loss.item()

        results[split] = losses.mean().item()

    model.train()
    return results


def perplexity(loss):
    return float(torch.exp(torch.tensor(loss)))
```

Train loss cho biết mô hình khớp dữ liệu huấn luyện đến đâu; validation loss phản ánh khả năng dự đoán trên dữ liệu chưa dùng cập nhật trọng số. Validation loss không phải phép đo tuyệt đối về mọi năng lực sinh văn bản, nhưng là tín hiệu quan trọng để phát hiện overfitting.

### 5.2. Training loop

Ta dùng AdamW, gradient clipping và đánh giá định kỳ. Đây là cấu hình khởi đầu, không phải hyperparameter tối ưu cho mọi corpus.

```python
learning_rate = 3e-4
weight_decay = 0.01
max_iters = 600
eval_interval = 100
eval_iters = 20
max_grad_norm = 1.0

optimizer = torch.optim.AdamW(
    model.parameters(),
    lr=learning_rate,
    weight_decay=weight_decay,
)

history = []

for step in range(max_iters):
    if step % eval_interval == 0 or step == max_iters - 1:
        metrics = estimate_loss(model, eval_iters=eval_iters)
        row = {
            "step": step,
            "train_loss": metrics["train"],
            "val_loss": metrics["val"],
            "train_ppl": perplexity(metrics["train"]),
            "val_ppl": perplexity(metrics["val"]),
        }
        history.append(row)
        print(row)

    xb, yb = get_batch("train")
    _, loss = model(xb, yb)

    optimizer.zero_grad(set_to_none=True)
    loss.backward()

    grad_norm = torch.nn.utils.clip_grad_norm_(
        model.parameters(),
        max_norm=max_grad_norm,
    )

    optimizer.step()

print("Final evaluation:", estimate_loss(model, eval_iters=50))
```

Một số lưu ý:
- `max_iters` là số lần cập nhật optimizer, không phải số epoch.
- Mỗi step xử lý khoảng `batch_size × block_size` target ký tự.
- Gradient clipping giúp kiểm soát gradient norm quá lớn; nó không sửa được dữ liệu sai hoặc learning rate không phù hợp.
- Nếu dùng GPU, có thể bổ sung mixed precision sau khi baseline chạy đúng.
- Nếu corpus rất nhỏ, 600 bước có thể đã đủ để mô hình ghi nhớ nhiều mẫu; hãy quan sát validation thay vì tăng step một cách máy móc.

### 5.3. Vẽ learning curve

Danh sách `history` trong training loop lưu train/validation loss theo step. Có thể vẽ hai đường trên cùng biểu đồ để nhận ra giai đoạn mô hình bắt đầu overfit:

```python
import matplotlib.pyplot as plt

steps = [row["step"] for row in history]
train_losses = [row["train_loss"] for row in history]
val_losses = [row["val_loss"] for row in history]

plt.plot(steps, train_losses, label="train")
plt.plot(steps, val_losses, label="validation")
plt.xlabel("Training step")
plt.ylabel("Cross-entropy loss")
plt.legend()
plt.grid(True)
plt.show()
```

Nếu đường validation bắt đầu tăng trong khi train tiếp tục giảm, hãy kiểm tra checkpoint tốt nhất và các giả thuyết về overfitting. Với validation nhỏ, nên lặp nhiều seed hoặc tăng số tài liệu validation để tránh phản ứng với dao động ngẫu nhiên.

### 5.4. Lưu checkpoint tốt nhất

Nên chọn checkpoint theo validation loss và lưu cả cấu hình/tokenizer để tái tạo:

```python
best_val_loss = float("inf")
best_checkpoint = None

# Trong vòng train thực tế, sau mỗi lần estimate_loss:
# if metrics["val"] < best_val_loss:
#     best_val_loss = metrics["val"]
#     best_checkpoint = {
#         "model": model.state_dict(),
#         "stoi": stoi,
#         "itos": itos,
#         "config": {
#             "block_size": block_size,
#             "n_embd": n_embd,
#             "n_head": n_head,
#             "n_layer": n_layer,
#         },
#     }
#     torch.save(best_checkpoint, "tiny_lm_best.pt")
```

Đoạn lưu được để dạng mẫu vì cần đặt ngay trong training loop sau khi tính validation. Trong dự án, nên lưu thêm optimizer state, scheduler state, seed, corpus manifest, commit/code version và số token đã xử lý để resume hoặc audit thí nghiệm.

## 6. Sinh văn bản và đọc kết quả

### 6.1. Sampling

Sau khi train, cung cấp một prefix để mô hình tiếp tục:

```python
model.eval()

prompt = "Mô hình"
prompt_ids = encode(prompt)

if not prompt_ids:
    prompt_ids = [0]

context = torch.tensor(
    [prompt_ids],
    dtype=torch.long,
    device=device,
)

generated_ids = model.generate(
    context,
    max_new_tokens=300,
    temperature=0.8,
    top_k=20,
)

print(decode(generated_ids[0].tolist()))
```

Nếu prompt chứa ký tự ngoài alphabet của corpus, chúng được ánh xạ thành `UNK`. Vì embedding `UNK` không xuất hiện trong dữ liệu train mẫu nên chưa được học có ý nghĩa; khi dùng dữ liệu thực, hãy định nghĩa alphabet/tokenizer phù hợp hoặc bổ sung quy trình huấn luyện unknown-token rõ ràng, rồi lưu tokenizer cùng checkpoint.

### 6.2. Temperature và top-k

Với logits $z_i$, temperature $T$ điều chỉnh phân phối:

$$
p_i=\operatorname{softmax}\left(\frac{z_i}{T}\right).
$$

- $T<1$: phân phối sắc hơn, ưu tiên token xác suất cao.
- $T=1$: giữ phân phối gốc.
- $T>1$: phân phối phẳng hơn, tăng đa dạng nhưng có thể tăng lỗi.

Top-k chỉ giữ $k$ token có logit cao nhất trước khi chuẩn hóa lại. Top-k nhỏ làm output dễ đoán hơn; top-k lớn cho nhiều lựa chọn hơn. Temperature và top-k thay đổi cách lấy mẫu, không thay đổi trọng số hay bản thân năng lực đã học của mô hình.

### 6.3. Đánh giá định lượng và định tính

Định lượng:
- Train/validation cross-entropy.
- Perplexity trên cùng tokenizer.
- Loss theo độ dài context hoặc nhóm dữ liệu.
- Tốc độ train (tokens/s), peak memory và tổng compute.

Định tính:
- Mẫu sinh có cấu trúc câu hay chỉ lặp ký tự?
- Dấu cách, dấu câu và dấu tiếng Việt có hợp lý?
- Mô hình có lặp cụm từ hoặc mắc vào vòng lặp không?
- Mô hình có tiếp tục đúng chủ đề từ prompt?
- Có ghi nhớ nguyên văn corpus train thay vì tổng quát hóa không?

Một mẫu sinh trôi chảy không chứng minh mô hình có perplexity tốt; ngược lại, loss tốt hơn cũng không bảo đảm output luôn phù hợp với mục tiêu sử dụng. Cần xem cả hai.

## 7. Quan sát các quy luật học

Đây là phần trọng tâm của bài. Hãy coi mỗi nhận định là một giả thuyết cần kiểm tra trên dữ liệu, không phải định luật đúng với mọi mô hình.

### 7.1. Learning curve: train loss và validation loss

Một hình dạng thường gặp:

```text
Loss
 ^
 | \          validation loss
 |  \__      /----
 |     \____/
 |  \________________ training loss
 +----------------------------> Training steps
```

Diễn giải:
- Ban đầu train và validation loss thường cùng giảm khi mô hình học pattern cơ bản.
- Nếu train loss tiếp tục giảm nhưng validation loss ngừng giảm hoặc tăng, mô hình có thể đang overfit.
- Nếu cả hai loss đều cao và gần nhau, mô hình có thể underfit, dữ liệu quá khó hoặc optimization chưa phù hợp.
- Nếu validation loss dao động mạnh, tập validation có thể quá nhỏ hoặc sampling/độ dài chuỗi chưa ổn định.

Early stopping thường chọn checkpoint có validation loss tốt nhất trong phạm vi đã định. Không dùng test set để chọn step hay hyperparameter.

### 7.2. Dữ liệu nhiều hơn thường giúp tổng quát hóa

Khi tăng số tài liệu train nhưng giữ validation cố định:
- Mô hình gặp nhiều cách diễn đạt và pattern hơn.
- Overfitting có thể giảm.
- Validation loss thường cải thiện nếu dữ liệu mới có chất lượng và cùng phân phối.
- Dữ liệu nhiễu, trùng lặp hoặc lệch miền có thể không giúp ích, thậm chí làm kết quả xấu đi.

Để quan sát tác động dữ liệu, thử các mức 10%, 25%, 50%, 100% tài liệu train. Giữ nguyên validation, tokenizer policy, model, optimizer protocol và số token xử lý hoặc báo rõ ngân sách khác nhau.

Nếu mỗi mức dữ liệu được train cùng số step, mô hình ở tập nhỏ có thể nhìn thấy một tài liệu nhiều lần hơn. Nếu mục tiêu là so data scaling, cần báo cả số token duy nhất và tổng token model đã xử lý; có thể chạy hai phép so sánh: cùng số step và cùng số lần quét dữ liệu.

### 7.3. Mô hình lớn hơn có thể giảm loss nhưng cần dữ liệu

Tăng số layer hoặc embedding dimension làm tăng năng lực biểu diễn và số tham số. Nếu dữ liệu đủ, mô hình lớn hơn có thể đạt validation loss thấp hơn hoặc đạt cùng loss với ít bước hơn. Nhưng khi dữ liệu quá ít:
- Train loss có thể giảm nhanh.
- Validation loss có thể không cải thiện.
- Bộ nhớ và compute tăng.
- Batch size có thể phải giảm, làm thay đổi động lực học tối ưu.

Do đó, “model lớn hơn tốt hơn” không phải kết luận độc lập với dữ liệu, compute và cách tối ưu.

### 7.4. Context length chỉ có ích khi thông tin xa có ích

Tăng block size cho phép attention nhìn xa hơn, nhưng cũng tăng chi phí attention và bộ nhớ. Nếu tác vụ chủ yếu dự đoán ký tự từ pattern cục bộ, context dài hơn có thể ít cải thiện. Nếu target phụ thuộc vào thông tin xuất hiện xa, context dài hơn có thể giúp.

Một phép thử có kiểm soát:
- Tạo tác vụ delayed-copy: đưa một ký tự/bit ở đầu chuỗi, chèn distractor, yêu cầu dự đoán lại ký tự đó ở cuối.
- Tăng delay theo các mức 8, 32, 64, 128 bước.
- So sánh model có block size đủ ngắn và đủ dài.
- Đo accuracy theo delay thay vì chỉ đo loss tổng thể.

### 7.5. Learning rate và batch size

Learning rate:
- Quá cao: loss dao động, tăng hoặc không ổn định.
- Quá thấp: loss giảm chậm, có thể chưa hội tụ trong ngân sách.
- Phù hợp: loss giảm ổn định và validation có xu hướng cải thiện.

Batch size:
- Batch nhỏ tạo gradient nhiễu hơn nhưng có thể giúp regularization và giảm memory.
- Batch lớn tận dụng phần cứng tốt hơn ở một số trường hợp nhưng cần điều chỉnh learning rate và số step.
- So sánh batch size phải ghi tổng số token/optimizer updates, không chỉ số epoch.

### 7.6. Scaling law là xu hướng thực nghiệm

Trên nhiều mô hình và miền dữ liệu, loss thường giảm theo dạng gần power law trong một khoảng ngân sách:

$$
L(N)\approx L_{\infty}+A N^{-\alpha},
$$

trong đó $N$ có thể đại diện số token train hoặc compute theo thiết lập nghiên cứu, $L_{\infty}$ là mức loss tiệm cận trong miền quan sát và $A,\alpha$ là tham số thực nghiệm.

Đây không phải công thức để dự đoán chính xác mọi mô hình nhỏ. Với corpus toy, dữ liệu hữu hạn, tokenizer và optimizer cụ thể, đường cong có thể lệch đáng kể. Chỉ fit power law khi có đủ nhiều điểm đo và một miền scaling hợp lý.

## 8. Thiết kế thí nghiệm để quan sát quy luật học

### 8.1. Thí nghiệm A — Underfit và overfit

| Run | Số layer | Embedding dim | Số step | Câu hỏi |
| --- | ---: | ---: | ---: | --- |
| A1 | 1 | 32 | 600 | Mô hình nhỏ có underfit không? |
| A2 | 3 | 96 | 600 | Capacity tăng có cải thiện validation? |
| A3 | 6 | 192 | 600 | Mô hình lớn có overfit/đắt hơn? |

Giữ corpus, split, context length, optimizer protocol và seed giống nhau. Do số tham số khác nhau, báo cả parameter count, tokens processed, throughput và peak memory. Có thể cần tune learning rate cho từng quy mô; nếu tune, ghi rõ ngân sách tune để so sánh công bằng.

### 8.2. Thí nghiệm B — Data scaling

Giữ model và validation cố định, thay lượng tài liệu train:

| Run | Tỷ lệ tài liệu train | Theo dõi |
| --- | ---: | --- |
| B1 | 10% | Train/validation loss |
| B2 | 25% | Train/validation loss |
| B3 | 50% | Train/validation loss |
| B4 | 100% | Train/validation loss |

Tạo subset bằng seed cố định. Không thay validation theo từng run; nếu thay cả train lẫn validation, không thể quy kết chênh lệch cho lượng dữ liệu train.

### 8.3. Thí nghiệm C — Context length

Thử block size 32, 64, 96, 128 trên cùng corpus. Đảm bảo:
- Validation có đủ chuỗi dài hơn block size.
- Mục tiêu dự đoán có phụ thuộc ở các khoảng cách đó.
- So sánh cùng số token xử lý hoặc báo compute thực tế.
- Ghi số tham số positional embedding nếu dùng learned position embedding.

Một context dài hơn không nhất thiết cải thiện nếu dữ liệu không có phụ thuộc xa hoặc tối ưu chưa đủ.

### 8.4. Thí nghiệm D — Learning rate

Thử một số learning rate cách nhau theo thang log, ví dụ $10^{-4}$, $3\times10^{-4}$, $10^{-3}$. Giữ seed, batch, model và dữ liệu giống nhau. Vẽ loss theo step và theo tokens processed. Nếu loss diverge, kiểm tra gradient norm và clipping frequency.

### 8.5. Ghi log thí nghiệm

Mỗi run nên lưu:
- Run ID, seed, model config, tokenizer version.
- Dataset manifest và split version.
- Optimizer, learning rate, scheduler, weight decay, batch size.
- Block size, số step, tổng token đã xử lý.
- Train/validation loss và perplexity.
- Parameter count, tokens/s, peak memory, thời gian chạy.
- Checkpoint được chọn và tiêu chí chọn.

Không ghi lại config thì khó giải thích tại sao hai run khác nhau, kể cả khi chỉ thay một hyperparameter.

## 9. Các công thức chi phí cơ bản

### 9.1. Số tham số xấp xỉ

Gọi:
- $V$: vocabulary size.
- $D$: embedding dimension.
- $T$: context length.
- $L$: số Transformer blocks.

Với kiến trúc trong bài và output head không weight tying, số tham số chính xấp xỉ:

$$
P\approx 2VD+TD+12LD^2,
$$

bỏ qua bias, LayerNorm và các hạng nhỏ. Hai hạng $VD$ đến từ token embedding và language-model head; $TD$ là positional embedding; mỗi block có attention projection xấp xỉ $4D^2$ và feed-forward xấp xỉ $8D^2$ khi expansion ratio bằng 4.

Công thức giúp hiểu xu hướng:
- Tăng vocabulary hoặc embedding dimension làm embedding/head lớn hơn.
- Tăng context length làm positional embedding lớn hơn trong mô hình dùng learned position.
- Tăng số layer làm tham số block tăng gần tuyến tính theo $L$.
- Tăng $D$ làm phần tham số block tăng gần theo $D^2$.

### 9.2. Compute và memory attention

Với batch $B$, context length $T$, hidden dimension $D$:
- Attention score/value có chi phí gần $O(BT^2D)$.
- Projection và feed-forward có chi phí gần $O(BTD^2)$.
- Attention matrix trực tiếp có kích thước theo $B\times H\times T\times T$.

Vì vậy tăng context length làm attention tốn kém nhanh; tăng embedding dimension làm projection/MLP đắt hơn. Đây là lý do phải báo cả model size, context, compute và memory.

### 9.3. Perplexity không phải xác suất câu trực tiếp

Perplexity là hàm mũ của cross-entropy trung bình theo token. Nó hữu ích để so sánh mô hình trên cùng tokenization và split. PPL không trực tiếp đo:
- Tính đúng sự thật.
- Tính an toàn.
- Khả năng làm theo hướng dẫn.
- Chất lượng hội thoại.
- Tính mới hoặc tính hữu ích của câu trả lời.

Một mô hình có PPL thấp hơn có thể dự đoán văn bản trong miền tốt hơn nhưng vẫn tạo thông tin sai hoặc không phù hợp với yêu cầu.

## 10. Những giới hạn và lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Train loss rất thấp, validation cao | Overfitting hoặc split lệch | Tăng dữ liệu đa dạng, regularization, kiểm tra split |
| Cả train và validation loss cao | Underfitting, model nhỏ, LR sai hoặc dữ liệu khó | Kiểm tra baseline, capacity và optimization |
| Validation quá tốt bất thường | Duplicate/leakage giữa split | Split theo document/source, deduplicate |
| Mẫu sinh lặp ký tự/cụm từ | Corpus nhỏ, training quá lâu, sampling chưa phù hợp | Tăng dữ liệu, chọn checkpoint tốt, xem temperature/top-k |
| Sinh sai dấu tiếng Việt | Unicode normalization/vocabulary không nhất quán | Chuẩn hóa NFC ở train và inference |
| Loss thấp nhưng text vô nghĩa | Token-level objective không đảm bảo ngữ nghĩa/chất lượng | Đánh giá mẫu sinh và tác vụ cụ thể |
| Context dài hơn không cải thiện | Tác vụ không cần phụ thuộc xa hoặc compute chưa đủ | Dùng delayed dependency task, kiểm tra context use |
| Model lớn hơn chỉ tăng train quality | Dữ liệu không đủ hoặc compute không công bằng | Tăng dữ liệu, so validation và ngân sách |
| Kết quả khó tái lập | Seed/config/data manifest không lưu | Ghi metadata và chạy nhiều seed |
| OOM khi tăng block size | Attention memory tăng theo $T^2$ | Giảm batch/context, dùng kernel hiệu quả hoặc model nhỏ |

## 11. Checklist hoàn thành thí nghiệm

### Dữ liệu và tokenizer
- [ ] Corpus có nguồn và phạm vi rõ ràng.
- [ ] Văn bản được chuẩn hóa Unicode nhất quán.
- [ ] Train/validation split theo tài liệu hoặc thời gian.
- [ ] Không có duplicate/leakage đáng kể.
- [ ] Tokenizer/vocabulary được lưu cùng checkpoint.

### Mô hình và huấn luyện
- [ ] Causal mask chặn token tương lai.
- [ ] Input và target được dịch đúng một bước.
- [ ] Loss dùng logits và target token IDs đúng shape.
- [ ] Optimizer, seed, batch size và context length được ghi lại.
- [ ] Gradient norm và loss được theo dõi.
- [ ] Checkpoint chọn theo validation, không theo test.

### Quan sát quy luật học
- [ ] Vẽ train và validation learning curves.
- [ ] Tính perplexity theo cùng tokenizer.
- [ ] So sánh ít nhất hai kích thước mô hình.
- [ ] So sánh ít nhất hai lượng dữ liệu train.
- [ ] Thử context length khác nhau trên tác vụ phù hợp.
- [ ] Báo tokens processed, compute proxy, memory và thời gian.
- [ ] Kiểm tra mẫu sinh với cùng prompt và sampling policy.

## 12. Bài tập tự kiểm tra

### Bài 1 — Next-token prediction

Với chuỗi ký tự `HỌC`, hãy tạo input-target theo quy tắc dịch một vị trí. Giải thích tại sao causal mask cần thiết dù target đã được dịch.

### Bài 2 — Cross-entropy và perplexity

Một mô hình đạt cross-entropy trung bình 1,5 nat/token. Tính perplexity gần đúng. Nếu loss giảm còn 1,0, perplexity thay đổi thế nào?

### Bài 3 — Overfitting

Sau 500 step, train loss tiếp tục giảm từ 1,2 xuống 0,5 nhưng validation loss tăng từ 1,3 lên 1,6. Nêu cách diễn giải và hai biện pháp tiếp theo. Vì sao không nên chọn checkpoint theo train loss?

### Bài 4 — Causal mask

Một sequence có 4 vị trí. Liệt kê các vị trí key được phép nhìn bởi query ở vị trí 3. Điều gì xảy ra nếu query vị trí 2 nhìn thấy key vị trí 4?

### Bài 5 — Vocabulary và Unicode

Vì sao cần chuẩn hóa NFC trước khi tạo character vocabulary cho tiếng Việt? Nêu hậu quả nếu cùng một ký tự hiển thị được mã hóa thành hai chuỗi code point khác nhau.

### Bài 6 — Data scaling

Bạn có bốn cấu hình dùng 10%, 25%, 50%, 100% tài liệu train. Hãy mô tả cách giữ validation cố định và hai cách đặt ngân sách huấn luyện để phân biệt lợi ích của nhiều dữ liệu với lợi ích do nhìn thấy nhiều token hơn.

### Bài 7 — Context length

Một mô hình có context 32 ký tự không giải được delayed-copy với delay 64, còn mô hình context 128 giải được. Nêu một kết luận hợp lý và hai yếu tố khác cần kiểm soát trước khi quy kết toàn bộ cải thiện cho context length.

### Bài 8 — Scaling law

Giải thích ý nghĩa của $L(N)\approx L_\infty + A N^{-\alpha}$. Vì sao không nên dùng một vài điểm đo từ corpus toy để dự đoán loss của mô hình lớn?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Input `HỌ` và target `ỌC` (bỏ qua cách biểu diễn token đặc biệt). Causal mask ngăn vị trí đầu đọc token tương lai trong cùng input, nếu không mô hình có thể nhìn thấy đáp án.

**Bài 2:** $PPL=e^{1.5}\approx4.48$. Với loss 1,0, $PPL=e^1\approx2.72$, thấp hơn trên cùng đơn vị token và tập đánh giá.

**Bài 3:** Có dấu hiệu overfitting. Có thể chọn checkpoint có validation loss thấp nhất, tăng dữ liệu/augmentation phù hợp, giảm capacity hoặc thêm regularization. Train loss chỉ đo độ khớp train nên không phản ánh tổng quát hóa.

**Bài 4:** Query ở vị trí 3 được nhìn key 1, 2, 3. Nếu nhìn key 4, nó tiếp cận token tương lai và gây leakage trong next-token training.

**Bài 5:** NFC hợp nhất các biểu diễn Unicode tương đương ở dạng chuẩn dựng sẵn khi có thể. Nếu không chuẩn hóa, một ký tự hiển thị giống nhau có thể thành nhiều ID, làm vocabulary phình và dữ liệu bị phân mảnh.

**Bài 6:** Dùng cùng một validation manifest cho mọi run. Có thể so cùng số optimizer steps (để thấy tác động trong cùng số update) và cùng tổng token xử lý (để tách hiệu quả dữ liệu khỏi lượng token model đã đọc). Ghi số token duy nhất và số lần lặp.

**Bài 7:** Context 128 có thể truy cập thông tin xa hơn 32 bước, nhưng cần kiểm soát số tham số positional embedding, compute, training tokens, optimizer tuning và seed. Nên lặp nhiều seed và dùng cùng tác vụ/dữ liệu.

**Bài 8:** $L_\infty$ là mức loss tiệm cận trong miền quan sát; $A$ và $\alpha$ mô tả mức giảm loss theo quy mô $N$. Corpus toy nhỏ không tạo miền scaling đủ rộng và chịu ảnh hưởng mạnh của dữ liệu hữu hạn, overfitting, tokenizer và optimization.

</details>

## 13. Tài liệu tham khảo

- [Attention Is All You Need](https://arxiv.org/abs/1706.03762): kiến trúc Transformer và self-attention.
- [Language Models are Few-Shot Learners](https://arxiv.org/abs/2005.14165): mô hình ngôn ngữ tự hồi quy quy mô lớn và đánh giá few-shot.
- [Scaling Laws for Neural Language Models](https://arxiv.org/abs/2001.08361): quan hệ thực nghiệm giữa loss, model size, data và compute.
- [Training Compute-Optimal Large Language Models (Chinchilla)](https://arxiv.org/abs/2203.15556): cân bằng số tham số và số token huấn luyện theo compute.
- [PyTorch MultiheadAttention](https://docs.pytorch.org/docs/stable/generated/torch.nn.MultiheadAttention.html): API multi-head attention và attention mask.
- [PyTorch CrossEntropyLoss](https://docs.pytorch.org/docs/stable/generated/torch.nn.CrossEntropyLoss.html): loss phân loại trên logits.

Các công thức scaling là mô tả xu hướng thực nghiệm trong những miền và điều kiện cụ thể. Không suy ra rằng một corpus nhỏ hay một lần chạy đơn lẻ đủ để xác định quy luật cho mọi model.

## Tổng kết

Một mô hình ngôn ngữ nhỏ giúp quan sát toàn bộ vòng học: corpus được chuẩn hóa và tách split; tokenizer ánh xạ văn bản thành ID; decoder-only Transformer dự đoán token kế tiếp bằng causal self-attention; cross-entropy cung cấp tín hiệu tối ưu; validation loss và perplexity giúp theo dõi khả năng tổng quát hóa; generation cho thấy hành vi định tính.

Các quy luật quan sát được cần gắn với điều kiện thí nghiệm. Dữ liệu nhiều hơn và mô hình lớn hơn có thể cải thiện loss nhưng hiệu quả phụ thuộc chất lượng dữ liệu, compute và optimization. Train loss giảm không bảo đảm validation tốt; context dài chỉ có ích khi nhiệm vụ cần thông tin xa; perplexity không thay thế đánh giá chất lượng nội dung. Hãy thay đổi từng yếu tố có chủ đích, giữ split độc lập, ghi tokens/compute/memory và lặp nhiều seed trước khi kết luận.

