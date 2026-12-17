# KV cache và nguyên lý tăng tốc sinh chuỗi tự hồi quy

> **Chương:** Attention và Transformer  
> **Mô-đun:** AI_DEEP_LEARNING

Trong sinh văn bản tự hồi quy (autoregressive generation), mô hình dự đoán token tiếp theo dựa trên prompt và các token đã sinh. Ở mỗi bước, Transformer cần attention tới những token trước đó. Nếu tính lại toàn bộ prompt và phần văn bản đã sinh sau mỗi token, mô hình lặp lại nhiều phép chiếu và phép tính key/value không thay đổi. **KV cache** giải quyết phần tính toán lặp này bằng cách lưu các key (K) và value (V) đã tạo ở từng layer, rồi chỉ tính K/V cho token mới.

KV cache là kỹ thuật suy luận quan trọng để giảm lượng tính toán lặp và cải thiện tốc độ sinh chuỗi. Nó không loại bỏ tính tuần tự của autoregressive decoding: token tiếp theo vẫn phải chờ token hiện tại được xác định. Nó cũng sử dụng thêm bộ nhớ GPU/CPU, và dung lượng cache tăng theo độ dài context, batch size, số layer và số KV heads.

Bài học này giải thích luồng prefill/decode, công thức chi phí và dung lượng cache, cách triển khai attention có cache, các biến thể MHA/GQA/MQA, kỹ thuật quản lý cache và cách benchmark tốc độ sinh một cách công bằng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao sinh tự hồi quy không có cache phải tính lại nhiều K/V ở các bước sau.
2. Mô tả quá trình prefill prompt và decode từng token với KV cache.
3. Viết công thức ước lượng dung lượng KV cache theo layer, batch, sequence length, KV heads và dtype.
4. Phân biệt Multi-Head Attention (MHA), Multi-Query Attention (MQA) và Grouped-Query Attention (GQA) về cache.
5. Hiểu vai trò của causal mask, position IDs, RoPE và cache theo từng layer.
6. Nhận biết các giới hạn: bộ nhớ, context length, batch/beam reordering, cache invalidation và latency tuần tự.
7. Đo time-to-first-token, inter-token latency, throughput và peak memory.
8. Chọn chiến lược cache phù hợp với phần cứng và workload triển khai.

## 1. Sinh chuỗi tự hồi quy hoạt động như thế nào?

Với chuỗi token đầu vào $x_1,\ldots,x_T$, mô hình causal language modeling ước lượng:

$$
P(x_1,\ldots,x_T)
=\prod_{t=1}^{T}P(x_t\mid x_1,\ldots,x_{t-1}).
$$

Khi sinh, mô hình lần lượt:
1. Nhận prompt.
2. Tính phân phối xác suất token tiếp theo.
3. Chọn token theo greedy decoding, sampling, beam search hoặc chính sách khác.
4. Nối token mới vào chuỗi.
5. Lặp lại cho đến khi gặp EOS hoặc điều kiện dừng.

Vì token ở bước $t+1$ phụ thuộc token đã chọn ở bước $t$, quá trình decode cơ bản có một chuỗi phụ thuộc tuần tự. KV cache giảm công việc lặp trong mỗi bước, nhưng không khiến token tương lai được sinh đồng thời khi vẫn dùng autoregressive decoding chuẩn.

### 1.1. Query, key và value trong self-attention

Ở mỗi Transformer layer, hidden states được chiếu thành query, key và value:

$$
Q=XW_Q,\qquad K=XW_K,\qquad V=XW_V.
$$

Scaled dot-product attention:

$$
\operatorname{Attention}(Q,K,V)
=
\operatorname{softmax}
\left(\frac{QK^\top}{\sqrt{d_k}}+M\right)V,
$$

trong đó $M$ là causal mask hoặc attention mask phù hợp. Query xác định thông tin cần tìm; key dùng để tính mức liên quan; value là nội dung được trộn theo trọng số attention.

Trong một lần forward trên toàn prefix, mỗi token có K và V riêng ở từng layer. Khi chỉ thêm token mới ở cuối chuỗi:
- K/V của các token cũ không đổi nếu model, weights, vị trí và prefix không đổi.
- Query của token mới cần được tính để truy cập các K/V trước đó.
- K/V của token mới được thêm vào cache.
- Token mới attention tới các vị trí hợp lệ trong prefix và chính nó.

KV cache lưu những tensor K/V đó để dùng lại.

## 2. Hai giai đoạn: prefill và decode

### 2.1. Prefill: xử lý prompt

Giả sử prompt có $P$ token. Ở giai đoạn prefill, mô hình chạy prompt qua các layer:
- Mỗi layer tính Q, K, V cho các token prompt.
- Causal attention bảo đảm token tại vị trí $t$ chỉ nhìn thấy vị trí không lớn hơn $t$.
- K và V được lưu theo layer để làm cache ban đầu.
- Hidden state tại vị trí cuối cung cấp logits cho token đầu tiên được sinh.

Prefill thường xử lý nhiều token cùng lúc bằng các phép toán ma trận lớn, nên GPU có thể tận dụng song song tốt. Với prompt dài, prefill vẫn tốn đáng kể compute và memory bandwidth.

### 2.2. Decode: thêm từng token

Sau khi có cache prompt, mỗi bước decode chỉ đưa token mới (hoặc một chunk token mới) vào mô hình:
- Tính Q/K/V mới ở từng layer.
- Nối K/V mới vào cache của layer đó.
- Query mới attention tới K/V đã cache.
- Tính hidden state và logits cho token kế tiếp.

```mermaid
flowchart TD
    A[Prompt P tokens] --> B[Prefill: chạy prompt qua các layer]
    B --> C[KV cache ban đầu cho từng layer]
    B --> D[Logits của token đầu tiên]
    D --> E[Chọn token mới]
    E --> F[Decode token mới với cache]
    C --> F
    F --> G[Append K/V mới vào cache]
    G --> H[Logits token tiếp theo]
    H --> I{Đã dừng?}
    I -- Chưa --> E
    I -- Rồi --> J[Trả chuỗi kết quả]
```

KV cache không lưu logits để thay thế forward. Nó lưu K/V trung gian cần cho attention ở các bước tiếp theo. Các layer vẫn phải tính hidden state mới, query mới, MLP và các phép biến đổi còn lại cho token đang decode.

### 2.3. Không cache và có cache khác nhau ra sao?

Giả sử đã có prefix dài $t$ và muốn sinh token thứ $t+1$.

**Không dùng cache:** mô hình chạy lại prefix $x_1,\ldots,x_t$. Các layer tính lại Q/K/V và attention cho các token cũ, dù K/V của chúng giống lần trước.

**Có cache:** mô hình chỉ chạy phần token mới. K/V cũ được đọc từ cache, K/V mới được nối vào. Query mới được tính và so khớp với toàn bộ key hợp lệ.

| Thành phần | Không cache | Có KV cache |
| --- | --- | --- |
| K/V token cũ | Tính lại ở mỗi lần forward prefix | Đọc từ cache |
| K/V token mới | Tính trong forward | Tính một lần rồi lưu |
| Query token mới | Tính | Tính |
| Attention của query mới | Tính với prefix vừa chạy lại | Tính với K/V cache |
| MLP và các layer transform cho token mới | Tính | Vẫn phải tính |
| Bộ nhớ bổ sung | Ít hoặc không có cache dài hạn | Tăng theo số token đã cache |

## 3. Vì sao KV cache tăng tốc sinh chuỗi?

### 3.1. Giảm tính toán lặp

Trong self-attention đầy đủ, với $t$ token, số cặp query-key của một layer tỷ lệ với $t^2$. Nếu mỗi bước sinh lại chạy forward trên toàn prefix, attention work của nhiều lần forward bị lặp.

Giả sử prompt dài $P$ và sinh thêm $G$ token. Với cách đơn giản chạy lại toàn bộ prefix ở mỗi bước, tổng số cặp attention xấp xỉ:

$$
\sum_{g=1}^{G}(P+g)^2.
$$

Với KV cache, prefill xử lý prompt một lần, sau đó mỗi token mới chỉ cần attention tới prefix hiện có. Số cặp query-key trong phần decode xấp xỉ:

$$
\sum_{g=1}^{G}(P+g)
=GP+\frac{G(G+1)}{2}.
$$

Các biểu thức trên mô tả số tương tác attention theo chiều dài chuỗi, bỏ qua hệ số theo layer, head và hidden dimension. KV cache còn tránh tính lại projection K/V và activation của token cũ. Phần attention cho token mới vẫn phải đọc các key/value trước đó, nên chi phí mỗi token không cố định khi context tiếp tục dài ra.

### 3.2. Độ phức tạp cần hiểu đúng

- Prefill với full self-attention có chi phí attention bậc hai theo prompt length, ngoài các projection/MLP.
- Decode có cache vẫn cần attention của query mới với tất cả key đang được giữ; công việc attention mỗi token tăng theo context length.
- Tổng attention work của G token decode sau prompt P tăng gần theo $O(GP+G^2)$.
- Cách decode ngây thơ chạy lại toàn prefix ở mỗi bước lặp lại nhiều phép tính, với tổng attention work gần theo $O(GP^2+PG^2+G^3)$ khi chỉ xét xu hướng bậc lớn.

KV cache làm giảm phần công việc bị lặp, nhưng không loại bỏ phép attention giữa token mới và context cũ. Nếu context rất dài, đọc cache có thể trở thành bottleneck về memory bandwidth.

### 3.3. KV cache không song song hóa toàn bộ decode

Autoregressive decoding cần biết token vừa chọn trước khi tính token tiếp theo. KV cache giảm compute của mỗi bước và có thể tăng throughput hệ thống, nhưng độ trễ giữa các token vẫn chịu ràng buộc phụ thuộc tuần tự.

Các kỹ thuật như speculative decoding có thể đề xuất nhiều token rồi xác minh theo block để tăng tốc, nhưng đó là một cơ chế khác. KV cache thường vẫn được dùng cùng speculative decoding để tái sử dụng K/V.

## 4. Cấu trúc và công thức dung lượng KV cache

### 4.1. K/V được lưu ở đâu?

Trong một decoder Transformer có $L$ layer, mỗi layer có cache riêng:
- Key tensor cho các token đã xử lý.
- Value tensor tương ứng.
- Các tensor được phân tách theo batch, KV head, sequence position và head dimension.

Một dạng shape thường gặp:

```text
[B, n_kv_heads, T, head_dim]
```

Trong đó $B$ là batch size, $n_{\mathrm{kv}}$ là số KV heads, $T$ là số token đang được cache và $d_h$ là head dimension. Một số framework dùng thứ tự chiều khác, nhưng tổng số phần tử tương đương nếu cùng cấu hình.

### 4.2. Công thức dung lượng

Nếu K và V cùng dtype, mỗi phần tử chiếm $b$ bytes, dung lượng cache gần đúng:

$$
M_{\mathrm{KV}}
=
2LBTn_{\mathrm{kv}}d_hb.
$$

Hệ số 2 là do lưu cả key và value. Công thức chưa tính metadata, padding theo block, allocator overhead, cache phụ hoặc bản sao tạm thời.

Vì $D=n_{\mathrm{heads}}d_h$ trong cấu hình attention thông thường:
- MHA: $n_{\mathrm{kv}}=n_{\mathrm{heads}}$.
- MQA: $n_{\mathrm{kv}}=1$.
- GQA: $1<n_{\mathrm{kv}}<n_{\mathrm{heads}}$ theo nhóm.

### 4.3. Ví dụ tính dung lượng

Giả sử:
- $L=32$ layer.
- $B=1$ sequence.
- $T=8192$ token.
- $n_{\mathrm{kv}}=8$.
- $d_h=128$.
- BF16, mỗi phần tử 2 bytes.

Khi đó:

$$
M_{\mathrm{KV}}
=2\cdot32\cdot1\cdot8192\cdot8\cdot128\cdot2
$$

$$
=1{,}073{,}741{,}824\ \text{bytes}
\approx1\ \text{GiB}.
$$

Nếu cùng cấu hình dùng MHA với 32 KV heads, dung lượng tăng gấp 4, xấp xỉ 4 GiB. Nếu batch size tăng từ 1 lên 8 và mọi sequence cùng độ dài, cache payload cũng tăng gấp 8.

Con số này chỉ là cache K/V. Nó chưa gồm model weights, activation/workspace, logits, CUDA context, temporary buffers hoặc memory của các request khác.

### 4.4. Code ước lượng cache

```python
def estimate_kv_cache_bytes(
    num_layers,
    batch_size,
    sequence_length,
    num_kv_heads,
    head_dim,
    bytes_per_element=2,
):
    values = (
        2
        * num_layers
        * batch_size
        * sequence_length
        * num_kv_heads
        * head_dim
    )
    return values * bytes_per_element


def to_gib(num_bytes):
    return num_bytes / (1024 ** 3)


cache_bytes = estimate_kv_cache_bytes(
    num_layers=32,
    batch_size=1,
    sequence_length=8192,
    num_kv_heads=8,
    head_dim=128,
    bytes_per_element=2,
)
print(f"KV cache: {to_gib(cache_bytes):.2f} GiB")
```

Hàm ước lượng giả định mọi layer có cùng số KV heads/head dimension, cache lưu đủ token và không có nén. Với multi-modal model, sliding window, hybrid attention hoặc layer có cấu hình khác nhau, nên tính riêng từng layer rồi cộng lại.

## 5. MHA, MQA và GQA ảnh hưởng đến cache

### 5.1. Multi-Head Attention (MHA)

Trong MHA, mỗi query head có key head và value head tương ứng. Nếu có $H$ attention heads, thường có $H$ KV heads. Cache cần lưu K/V cho tất cả head, nên dung lượng tăng theo số head.

MHA linh hoạt nhưng KV cache có thể rất lớn ở context dài hoặc batch lớn.

### 5.2. Multi-Query Attention (MQA)

MQA dùng nhiều query heads nhưng chia sẻ một key head và một value head. Như vậy $n_{\mathrm{kv}}=1$ trong công thức cache.

Lợi ích:
- Giảm mạnh dung lượng K/V.
- Giảm lượng dữ liệu phải đọc từ cache khi decode.
- Có thể cải thiện throughput khi inference bị giới hạn bởi memory bandwidth.

Đánh đổi là nhiều query heads dùng chung K/V; chất lượng và hiệu năng phụ thuộc model/training. Không thể chuyển một model MHA đã huấn luyện sang MQA chỉ bằng cách đổi số head ở inference mà bảo đảm giữ nguyên hành vi.

### 5.3. Grouped-Query Attention (GQA)

GQA chia query heads thành các nhóm; mỗi nhóm dùng chung một KV head. Nếu có 32 query heads và 8 KV heads, mỗi KV head phục vụ 4 query heads.

GQA thường là điểm cân bằng giữa MHA và MQA:
- Cache nhỏ hơn MHA.
- Nhiều KV heads hơn MQA, cho phép giữ nhiều nhóm biểu diễn K/V.
- Cần huấn luyện hoặc chuyển đổi trọng số theo phương pháp phù hợp.

| Cơ chế | Query heads | KV heads | Cache tương đối nếu cùng $L,B,T,d_h$ |
| --- | ---: | ---: | ---: |
| MHA | 32 | 32 | 1× |
| GQA | 32 | 8 | 0,25× |
| MQA | 32 | 1 | 0,03125× |

Bảng chỉ so payload K/V; không khẳng định latency tổng giảm theo cùng tỷ lệ vì còn projection, attention kernel, batch, memory layout và phần cứng.

## 6. Cài đặt self-attention có KV cache bằng PyTorch

Ví dụ dưới đây minh họa một attention layer với MHA. Nó dùng cache dạng tensor và nối K/V mới vào cache cũ. Để làm rõ masking, code tạo causal mask theo **vị trí tuyệt đối** của query và key. Ví dụ chưa triển khai RoPE, GQA, padding mask, dropout hay cache paging; các phần này cần bổ sung theo model thực tế.

### 6.1. Attention layer có cache

Đoạn code minh họa:

```python
import torch
from torch import nn
import math


class CachedSelfAttention(nn.Module):
    def __init__(self, hidden_size, num_heads):
        super().__init__()
        if hidden_size % num_heads != 0:
            raise ValueError("hidden_size phải chia hết cho num_heads")

        self.hidden_size = hidden_size
        self.num_heads = num_heads
        self.head_dim = hidden_size // num_heads

        self.q_proj = nn.Linear(hidden_size, hidden_size)
        self.k_proj = nn.Linear(hidden_size, hidden_size)
        self.v_proj = nn.Linear(hidden_size, hidden_size)
        self.out_proj = nn.Linear(hidden_size, hidden_size)

    def split_heads(self, x):
        batch, length, _ = x.shape
        x = x.view(
            batch, length, self.num_heads, self.head_dim
        )
        return x.transpose(1, 2)

    def forward(self, x, past_key_value=None):
        # x: [B, Q, hidden_size]
        batch, query_length, _ = x.shape

        q = self.split_heads(self.q_proj(x))
        new_k = self.split_heads(self.k_proj(x))
        new_v = self.split_heads(self.v_proj(x))

        if past_key_value is None:
            past_length = 0
            key = new_k
            value = new_v
        else:
            past_key, past_value = past_key_value
            past_length = past_key.size(-2)
            key = torch.cat([past_key, new_k], dim=-2)
            value = torch.cat([past_value, new_v], dim=-2)

        key_length = key.size(-2)

        scores = torch.matmul(q, key.transpose(-2, -1))
        scores = scores / math.sqrt(self.head_dim)

        # Query positions: past_length ... past_length + Q - 1
        # Key positions: 0 ... key_length - 1
        query_positions = (
            past_length
            + torch.arange(query_length, device=x.device)
        )
        key_positions = torch.arange(key_length, device=x.device)

        causal_allowed = (
            key_positions.unsqueeze(0)
            <= query_positions.unsqueeze(1)
        )
        scores = scores.masked_fill(
            ~causal_allowed[None, None, :, :],
            float("-inf"),
        )

        weights = torch.softmax(scores, dim=-1)
        context = torch.matmul(weights, value)

        context = context.transpose(1, 2).contiguous()
        context = context.view(
            batch, query_length, self.hidden_size
        )
        output = self.out_proj(context)

        present_key_value = (key, value)
        return output, present_key_value
```

Ở prefill, gọi layer với `past_key_value=None` và toàn bộ prompt; output cache chứa K/V của prompt. Khi decode, truyền một token mới cùng cache trước đó; layer chỉ chiếu token mới rồi nối K/V vào cache.

Mask trong ví dụ so sánh vị trí query và key, nên dùng được cả khi query length bằng 1 và khi đưa một chunk mới có nhiều token. Điều này tránh nhầm lẫn giữa causal mask căn trái của một số API attention và trường hợp query chunk bắt đầu sau một prefix đã cache.

Đây là cách viết dễ đọc để minh họa nguyên lý. Mỗi lần gọi `torch.cat` tạo tensor K/V mới và có thể sao chép toàn bộ cache cũ; nếu làm vậy ở từng token, chi phí sao chép cũng tăng theo chiều dài context. Runtime production thường dùng static/preallocated cache hoặc block-based/paged cache để ghi K/V mới vào vùng đã cấp phát, tránh nối và sao chép toàn bộ prefix ở mỗi bước.

### 6.2. Vì sao KV cache chủ yếu dùng cho inference?

Trong huấn luyện causal language model với teacher forcing, toàn bộ chuỗi token đích đã có sẵn. Mô hình có thể tính các vị trí của chuỗi trong cùng một forward với causal mask, tận dụng tính song song trên sequence dimension và giữ graph cần thiết cho backward. Việc sinh từng token rồi giữ cache không phải cách huấn luyện tiêu chuẩn; nếu cache bị detach, gradient sẽ không đi qua các vị trí trước như mục tiêu BPTT/full-sequence training yêu cầu.

KV cache phù hợp nhất với autoregressive inference, khi prefix đã xử lý không thay đổi và hệ thống cần sinh thêm token. Một số phương pháp huấn luyện theo chunk hoặc stateful có cơ chế tái sử dụng trạng thái riêng, nhưng phải thiết kế rõ gradient horizon và không đồng nhất chúng với cache inference.

### 6.3. Dùng cache qua nhiều layer

Một Transformer decoder có nhiều attention layer. Mỗi layer cần cache riêng vì K/V được chiếu từ hidden state khác nhau. Mô hình thường quản lý một tuple/list có một cặp K/V cho mỗi layer:

```python
# Pseudocode: mỗi decoder layer có cache riêng.
past_key_values = None

# Prefill
hidden = embed(prompt_ids)
new_layer_caches = []

for layer in decoder_layers:
    hidden, layer_kv = layer(
        hidden,
        past_key_value=None,
    )
    new_layer_caches.append(layer_kv)

past_key_values = tuple(new_layer_caches)

# Decode một token mới
hidden = embed(next_token_ids)
updated_layer_caches = []

for layer, layer_kv in zip(decoder_layers, past_key_values):
    hidden, updated_kv = layer(
        hidden,
        past_key_value=layer_kv,
    )
    updated_layer_caches.append(updated_kv)

past_key_values = tuple(updated_layer_caches)
```

Đây là pseudocode để mô tả luồng dữ liệu, không phải một decoder hoàn chỉnh: còn cần residual connections, normalization, MLP, positional encoding, output head và xử lý batch. API cụ thể của framework có thể trả cache theo object thay vì tuple.

### 6.4. Dùng trong vòng sinh

Một vòng sinh khái niệm:

```python
model.eval()

with torch.inference_mode():
    output = model(
        prompt_ids,
        use_cache=True,
    )
    past_key_values = output.past_key_values
    next_token = select_token(output.logits[:, -1, :])

    generated = [next_token]

    for _ in range(max_new_tokens - 1):
        output = model(
            next_token,
            past_key_values=past_key_values,
            use_cache=True,
        )
        past_key_values = output.past_key_values
        next_token = select_token(output.logits[:, -1, :])
        generated.append(next_token)
```

Tên tham số và cấu trúc output khác nhau giữa thư viện/model. Một số API dùng `past_key_values`, `cache_position`, `position_ids` hoặc một cache object có thể cập nhật tại chỗ. Cần theo tài liệu đúng phiên bản, không giả định mọi model có cùng interface.

## 7. Vị trí, causal mask và tính đúng đắn của cache

KV cache chỉ đúng khi token mới được gắn với vị trí và mask giống như cách model được huấn luyện.

### 7.1. Position IDs

Nếu dùng learned absolute positional embeddings, token mới phải nhận position ID tiếp nối prefix. Nếu luôn đặt position về 0 khi gọi model cho từng token, mô hình sẽ diễn giải sai vị trí.

Với Rotary Position Embedding (RoPE), query và key được xoay theo vị trí. Thông thường:
- Tính RoPE cho query/key mới với position ID đúng.
- Lưu key đã áp dụng RoPE vào cache (theo cách triển khai phổ biến).
- Không áp dụng RoPE lần thứ hai lên key cũ khi đọc cache.

Một số kiến trúc có scaling/extension RoPE hoặc positional scheme đặc biệt; cách xác định position và cache phải theo đúng implementation.

### 7.2. Causal mask

Trong prefill, token $t$ không được nhìn token tương lai. Trong decode một token ở cuối prefix, mọi key đã cache đều thuộc quá khứ hoặc vị trí hiện tại, nên query mới có thể nhìn tất cả key đó.

Khi decode theo chunk nhiều token, mask phải bảo đảm query đầu chunk không nhìn key của token ở tương lai trong cùng chunk. Không thể bỏ causal mask chỉ vì đã có cache.

### 7.3. Padding và sequence length khác nhau

Trong batch, các prompt có thể dài khác nhau. Padding mask phải ngăn query attention vào vị trí padding không hợp lệ. Cache cần biết độ dài thực của từng sequence; không được coi padding token là nội dung thật khi tiếp tục decode.

Nếu mỗi sequence có cache length khác nhau, hệ thống có thể gom các sequence có độ dài gần nhau, dùng cache có block/page và metadata length riêng, mask theo độ dài từng sequence hoặc dùng batching động với cơ chế quản lý request.

## 8. Bộ nhớ và các chiến lược quản lý cache

KV cache có thể trở thành phần lớn bộ nhớ suy luận khi context dài và concurrency cao. Có nhiều cách giảm hoặc quản lý áp lực này.

### 8.1. GQA/MQA

Giảm số KV heads làm giảm payload K/V theo đúng tỷ lệ $n_{\mathrm{kv}}$. Đây là lựa chọn ở cấp kiến trúc/model; thông thường cần huấn luyện hoặc chuyển đổi model có kiểm soát.

### 8.2. Cache quantization

Lưu K/V ở dtype ít bit hơn có thể giảm dung lượng:
- FP16/BF16 thường dùng 2 bytes mỗi phần tử.
- INT8 hoặc định dạng 8-bit có thể giảm payload gần một nửa so với 16-bit, chưa tính scale/zero-point.
- 4-bit có thể giảm thêm nhưng cần kỹ thuật lượng tử hóa phù hợp và metadata.

Quantization có thể làm thay đổi độ chính xác số, chất lượng sinh hoặc ổn định ở context dài. Phải đánh giá trên các độ dài prompt và loại tác vụ thực tế, không chỉ đo memory.

### 8.3. Offload cache

Có thể chuyển một phần cache từ GPU sang CPU hoặc bộ nhớ khác khi thiếu VRAM. Cách này giảm áp lực GPU nhưng có thể thêm chi phí truyền dữ liệu qua bus và tăng latency. Offload hữu ích khi workload ưu tiên capacity hơn tốc độ tối đa hoặc có chính sách prefetch phù hợp.

### 8.4. Sliding-window/local attention

Nếu kiến trúc chỉ cho phép mỗi token nhìn một cửa sổ gần nhất, có thể giữ cache trong cửa sổ đó và bỏ các K/V cũ hơn. Cache khi đó tăng theo window size thay vì toàn bộ lịch sử.

Điều kiện quan trọng: **không tự ý cắt cache của một model được huấn luyện với full attention rồi kỳ vọng giữ nguyên hành vi**. Sliding window phải phù hợp với attention pattern/định nghĩa model hoặc được đánh giá như một thay đổi có chủ đích.

### 8.5. Paged KV cache

Paged cache chia K/V thành các block có kích thước cố định và quản lý bằng bảng ánh xạ. Cách này:
- Hỗ trợ sequence có độ dài khác nhau.
- Hạn chế phải cấp phát một vùng liên tục rất lớn cho mỗi request.
- Giảm lãng phí do cấp phát trước dung lượng tối đa.
- Hỗ trợ batching động và chia sẻ prefix trong một số hệ thống.

Paged cache chủ yếu cải thiện quản lý cấp phát và sử dụng bộ nhớ; nó không làm biến mất số byte K/V cần giữ cho toàn bộ token hợp lệ.

### 8.6. Prefix caching

Nhiều request có thể dùng chung một system prompt hoặc prefix dài. Nếu token prefix, model weights, adapter, position và cấu hình attention giống nhau, một hệ thống có thể tái sử dụng cache prefix để tránh prefill lại.

Prefix cache cần quản lý:
- Định danh chính xác của token prefix và phiên bản model.
- Position/attention settings.
- Quyền sở hữu và vòng đời cache.
- Cơ chế copy-on-write hoặc tách nhánh khi các request tiếp tục khác nhau.

Không được tái sử dụng cache của một prefix chỉ vì văn bản nhìn giống nhau nếu tokenization, model version, adapter hoặc position khác. Cache là tensor phụ thuộc chính xác vào phép tính đã chạy.

## 9. Các trường hợp phải cập nhật hoặc vô hiệu cache

Cache chỉ hợp lệ cho đúng chuỗi và đúng cấu hình đã tạo ra nó. Cần tạo mới hoặc điều chỉnh cache khi:
- Prefix token thay đổi.
- Model weights hoặc adapter/LoRA thay đổi.
- Position IDs hoặc positional configuration thay đổi.
- Attention mask/window policy thay đổi.
- Batch được sắp xếp lại nhưng cache không được reorder tương ứng.
- Beam search chọn nhánh khác và cache không được gather theo beam indices.
- Request kết thúc hoặc bị hủy; cache cần được giải phóng theo vòng đời hệ thống.

### 9.1. Beam search và batch reordering

Trong beam search, mỗi beam có một lịch sử token và cache tương ứng. Sau bước chọn beam mới, các beam có thể được sắp xếp lại hoặc nhiều beam mới cùng kế thừa một beam cha. Cache phải được gather/reorder theo beam parent indices. Nếu chỉ reorder token IDs mà không reorder cache, model sẽ attention vào lịch sử sai.

Trong continuous batching, request có thể được thêm hoặc kết thúc giữa lúc decode. Runtime phải cập nhật mapping request ↔ cache block và không trộn K/V của hai request khác nhau.

### 9.2. Cache không phải long-term memory

KV cache là bộ nhớ tạm phục vụ tính toán trong một lần suy luận hoặc một session được runtime quản lý. Nó không tự động:
- Lưu thông tin bền vững sau khi request kết thúc.
- Tóm tắt hoặc hiểu nội dung đã thấy.
- Giúp model truy xuất thông tin ngoài context đã cache.
- Bảo đảm token cũ luôn có ích hoặc luôn được giữ nếu cache policy giới hạn cửa sổ.

Muốn ghi nhớ xuyên phiên, hệ thống cần một cơ chế lưu trữ/truy xuất riêng như database, retrieval hoặc memory store; KV cache không thay thế các thành phần đó.

## 10. Latency, throughput và benchmark KV cache

Không nên đánh giá KV cache chỉ bằng thời gian một lần forward. Sinh chuỗi có ít nhất hai giai đoạn có đặc tính khác nhau.

### 10.1. Các chỉ số cần đo

- **Time to first token (TTFT):** thời gian từ khi nhận prompt đến khi có token đầu tiên; chịu ảnh hưởng lớn của prefill.
- **Time per output token (TPOT):** thời gian trung bình để sinh một token sau token đầu; có thể báo p50/p95.
- **Inter-token latency (ITL):** khoảng thời gian giữa các token liên tiếp.
- **Throughput:** số token/giây hoặc request/giây trong workload cụ thể.
- **Peak memory:** memory đỉnh, đặc biệt cache theo context và concurrency.
- **Quality:** output phải tương đương theo cùng decoding policy; cần kiểm tra nếu dùng cache quantization hoặc cache policy khác.

### 10.2. Benchmark công bằng

Khi so sánh bật/tắt KV cache:
- Cùng model weights, tokenizer và precision.
- Cùng prompt token IDs và output length.
- Cùng decoding policy, sampling parameters và stopping criteria.
- Cùng batch size, context length và concurrency.
- Warm-up trước khi đo; đồng bộ accelerator đúng cách.
- Đo riêng prefill và decode, không gộp rồi chỉ báo một số trung bình.
- Báo phần cứng, framework/runtime, cache implementation và dtype.
- Lặp nhiều lần và báo median/percentile, không chỉ một lượt.

Nếu đo tắt cache bằng cách chạy lại toàn prefix, cần dùng đúng cách triển khai thực tế. Một benchmark chỉ đo forward một token không đại diện chi phí sinh cả chuỗi.

### 10.3. Mẫu đo thời gian vòng decode

Đoạn mã khái niệm sau minh họa việc tách prefill và decode. Hàm `model_step` và `select_token` cần được thay bằng API của model thực tế.

```python
import time
import torch


def sync_if_cuda(device):
    if device.type == "cuda":
        torch.cuda.synchronize(device)


@torch.inference_mode()
def benchmark_cached_generation(
    model,
    prompt_ids,
    max_new_tokens,
    device,
):
    model.eval()
    sync_if_cuda(device)

    start_prefill = time.perf_counter()
    output = model(
        prompt_ids,
        use_cache=True,
    )
    sync_if_cuda(device)
    prefill_ms = (
        time.perf_counter() - start_prefill
    ) * 1000

    past_key_values = output.past_key_values
    next_token = select_token(output.logits[:, -1, :])

    token_latencies_ms = []

    for _ in range(max_new_tokens - 1):
        sync_if_cuda(device)
        start = time.perf_counter()

        output = model(
            next_token,
            past_key_values=past_key_values,
            use_cache=True,
        )
        sync_if_cuda(device)

        token_latencies_ms.append(
            (time.perf_counter() - start) * 1000
        )
        past_key_values = output.past_key_values
        next_token = select_token(output.logits[:, -1, :])

    return {
        "prefill_ms": prefill_ms,
        "decode_token_latencies_ms": token_latencies_ms,
    }
```

Đây là pseudocode vì tên cache và output phụ thuộc thư viện. Đồng bộ trước/sau mỗi token phù hợp để đo latency từng bước nhưng tạo overhead và không phản ánh throughput tối đa khi runtime chạy continuous batching. Để đo throughput, chạy một workload nhiều request/token rồi đồng bộ ở biên đo, không đồng bộ từng token.

### 10.4. Đo cache memory thực tế

Có thể đọc peak allocated/reserved memory của CUDA trước và sau workload:

```python
def reset_cuda_peak(device):
    torch.cuda.synchronize(device)
    torch.cuda.reset_peak_memory_stats(device)


def cuda_memory_report(device):
    torch.cuda.synchronize(device)
    return {
        "allocated_mb": (
            torch.cuda.memory_allocated(device) / 1024**2
        ),
        "reserved_mb": (
            torch.cuda.memory_reserved(device) / 1024**2
        ),
        "peak_allocated_mb": (
            torch.cuda.max_memory_allocated(device) / 1024**2
        ),
        "peak_reserved_mb": (
            torch.cuda.max_memory_reserved(device) / 1024**2
        ),
    }
```

Đo memory phải kiểm soát model đã được load, warm-up, batch, context length và các request khác đang chạy. `reserved` là bộ nhớ allocator giữ lại, không đồng nghĩa toàn bộ phần đó đang chứa KV cache. Muốn tách riêng cache payload, có thể tính theo shape/dtype hoặc đọc metadata của cache object nếu runtime hỗ trợ.

## 11. Những tình huống đặc biệt

### 11.1. Chunked prefill

Prompt dài có thể được xử lý thành nhiều chunk để giới hạn memory peak và tránh một prefill quá lớn. Cache được cập nhật sau mỗi chunk. Mask và position IDs phải liên tục qua các chunk; chunk sau phải attention được tới phần prefix trước đó theo chính sách model.

Chunked prefill có thể cải thiện khả năng lập lịch nhiều request, nhưng có thể làm tăng overhead hoặc latency nếu chunk quá nhỏ.

### 11.2. Speculative decoding

Một draft model có thể đề xuất nhiều token; target model xác minh một block token trong một lần hoặc một số ít lần forward. Nếu chấp nhận nhiều token, số vòng decode tuần tự của target giảm.

KV cache cần được cập nhật đúng với số token được chấp nhận. Nếu một phần draft bị từ chối, cache phải rollback/truncate về vị trí hợp lệ rồi tiếp tục. Cơ chế này bổ sung cho KV cache; nó không phải cách thay thế cache.

### 11.3. Encoder-decoder Transformer

Trong encoder-decoder, decoder có self-attention cache cho prefix đã sinh. Cross-attention còn dùng key/value được chiếu từ encoder outputs; các K/V này có thể được tính một lần và tái sử dụng trong các bước decode. Đây là một cache khác về nguồn dữ liệu so với self-attention KV cache của decoder.

### 11.4. Non-autoregressive hoặc bidirectional models

KV cache như mô tả ở đây đặc biệt hữu ích cho causal autoregressive decoding. Mô hình bidirectional encoder xử lý toàn bộ input một lần, không sinh token tuần tự theo cùng cách. Một số tác vụ non-autoregressive hoặc diffusion-based text generation có cơ chế tính toán khác; không mặc định áp dụng vòng decode này.

## 12. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Token output khác khi bật cache | Position IDs, mask hoặc cache update sai | So sánh logits từng bước giữa cached và uncached |
| Output lệch sau token đầu | Chỉ cache một số layer hoặc nối sai chiều | Kiểm tra cache shape cho từng layer |
| Attention nhìn thấy token tương lai | Causal mask chunk decode sai | Tạo mask theo vị trí tuyệt đối của query/key |
| Output sai khi dùng RoPE | Position offset sai hoặc xoay key cũ lần hai | Kiểm tra vị trí RoPE và quy ước lưu K |
| OOM khi context dài | KV cache tăng theo B×T×L×KV heads | Giảm concurrency/context, dùng GQA/quantization/paging |
| GPU memory cao hơn công thức | Allocator, workspace, padding block, bản sao cache | Phân biệt allocated/reserved và payload |
| Decode chậm dù đã cache | Memory bandwidth, context dài, kernel/layout chưa tối ưu | Đo TPOT, profiler và thử GQA/paged runtime |
| Beam search sinh kết quả bất thường | Cache không reorder theo beam parent | Gather cache theo beam indices |
| Cache prefix dùng sai kết quả | Prefix/model/adapter/position không trùng | Khóa cache key theo cấu hình đầy đủ |
| Batching động gây lỗi lịch sử | Request mapping và cache block bị lệch | Kiểm tra request ID, sequence length và block table |
| Dùng cache cho train gây tốn memory | Autograd graph và cache giữ tensor không cần thiết | Dùng inference cache đúng mục đích; training dùng cơ chế phù hợp |
| Cache bị phình sau request kết thúc | Cache block chưa được giải phóng | Quản lý lifecycle và thu hồi block khi request hoàn tất |

### 12.1. Kiểm tra tính tương đương cached và uncached

Một test quan trọng:
1. Chọn prompt cố định.
2. Chạy prefill và lấy logits token tiếp theo.
3. Chọn một token cố định, tiếp tục decode có cache.
4. Chạy lại toàn bộ prefix từ đầu mà không cache.
5. So sánh logits ở bước tương ứng trong tolerance số học đã định.

Nếu logits khác lớn hơn sai số mong đợi, kiểm tra position IDs/cache position, RoPE hoặc positional embedding, causal/padding mask, thứ tự batch và beam, cache từng layer, dtype, quantization và kernel attention.

## 13. Checklist triển khai KV cache

### Tính đúng đắn
- [ ] Cache K/V riêng cho từng layer.
- [ ] Position IDs/cache positions tiếp nối chính xác prefix.
- [ ] Causal mask đúng khi prefill, decode một token và decode theo chunk.
- [ ] Padding mask và sequence length đúng với từng request.
- [ ] RoPE/positional encoding được áp dụng đúng một lần.
- [ ] Cache được reorder khi beam/batch thay đổi.
- [ ] Cache bị vô hiệu khi prefix/model/adapter/configuration thay đổi.
- [ ] Cached và uncached logits tương đương trong tolerance đã định.

### Bộ nhớ và hiệu năng
- [ ] Ước lượng cache theo $2LBTn_{\mathrm{kv}}d_hb$.
- [ ] Kiểm tra context length và concurrency dự kiến.
- [ ] Chọn MHA/GQA/MQA hoặc cache dtype theo chất lượng và memory budget.
- [ ] Đo peak allocated/reserved và phân biệt cache payload.
- [ ] Đo TTFT, TPOT/ITL và throughput riêng.
- [ ] Benchmark trên phần cứng, batch và prompt length gần triển khai.
- [ ] Có chính sách giải phóng cache khi request kết thúc.

## 14. Bài tập tự kiểm tra

### Bài 1 — Nguyên lý cache

Giải thích vì sao K/V của các token cũ có thể được tái sử dụng khi chỉ nối thêm token ở cuối một chuỗi causal. Nêu hai điều kiện khiến cache cũ không còn hợp lệ.

### Bài 2 — Ước lượng dung lượng

Một model có 24 layer, batch size 4, context 4096 token, 8 KV heads, head dimension 128 và cache FP16 (2 bytes/phần tử). Tính dung lượng K/V theo bytes và GiB. Chưa tính overhead.

### Bài 3 — MHA, GQA và MQA

Một model có 32 query heads. So sánh số KV heads và dung lượng cache tương đối nếu dùng MHA 32 KV heads, GQA 8 KV heads và MQA 1 KV head.

### Bài 4 — Prefill và decode

Một request có prompt 3000 token và sinh 500 token. Giai đoạn nào xử lý nhiều token song song hơn? Vì sao decode vẫn tuần tự dù có KV cache?

### Bài 5 — Causal mask theo chunk

Prefix đã cache có 5 token. Một lần decode mới đưa vào chunk gồm 3 token ở vị trí 5, 6, 7. Với query ở vị trí 5, những key position nào được phép nhìn thấy? Vì sao không thể cho query này nhìn key ở vị trí 6 và 7?

### Bài 6 — RoPE và cache

Nếu key đã được áp dụng RoPE ở vị trí 10 trước khi lưu cache, khi dùng lại ở bước sau có nên xoay key đó lần nữa không? Giải thích và nêu điều gì phải bảo đảm cho query/key mới.

### Bài 7 — Benchmark

Một nhóm báo “KV cache nhanh hơn 5 lần” nhưng chỉ đo một forward trên batch 1. Hãy nêu các phép đo còn thiếu để kết luận có ý nghĩa cho hệ thống sinh chuỗi.

### Bài 8 — Chẩn đoán cache sai

Khi bật cache, token đầu tiên giống baseline nhưng từ token thứ hai kết quả khác đáng kể. Nêu ít nhất bốn nguyên nhân cần kiểm tra và cách kiểm chứng.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Trong causal Transformer, biểu diễn K/V của prefix chỉ phụ thuộc các token ở vị trí đó và trước nó; việc nối token ở cuối không thay đổi prefix. Cache không còn hợp lệ nếu prefix token thay đổi hoặc model weights/adapter/position/attention configuration thay đổi.

**Bài 2:** $M=2×24×4×4096×8×128×2=1{,}610{,}612{,}736$ bytes, tương đương 1,5 GiB (chia cho $1024^3$). Đây là payload cache K/V, chưa gồm overhead.

**Bài 3:** MHA có 32 KV heads và là mốc 1×; GQA có 8 KV heads, cache khoảng 0,25×; MQA có 1 KV head, cache khoảng 1/32 = 0,03125×, nếu các chiều khác giữ nguyên.

**Bài 4:** Prefill xử lý prompt theo ma trận token song song trong một lần forward; decode cần chờ token trước được chọn rồi mới tính token tiếp theo. KV cache giảm tính lại K/V nhưng không phá phụ thuộc autoregressive.

**Bài 5:** Query vị trí 5 được nhìn key positions 0 đến 5. Nó không được nhìn 6 và 7 vì đó là token tương lai trong cùng chunk, vi phạm causal masking.

**Bài 6:** Không xoay key cũ lần nữa nếu implementation lưu K sau RoPE. Query/key mới phải dùng đúng position ID tiếp nối; quy ước lưu cache của kiến trúc phải nhất quán.

**Bài 7:** Cần đo TTFT/prefill, TPOT/ITL, throughput ở nhiều batch/concurrency/context lengths, peak memory, warm-up, nhiều lượt và cùng decoding policy/hardware/dtype. Cũng cần so chất lượng/output equivalence.

**Bài 8:** Kiểm tra cache concat theo đúng sequence axis; cache riêng từng layer; position IDs/cache_position; causal mask; RoPE; thứ tự batch; dtype/kernel. So sánh logits cached và uncached sau mỗi bước để tìm bước đầu tiên lệch.

</details>

## 15. Tài liệu tham khảo

- [Fast Transformer Decoding: One Write-Head is All You Need (MQA)](https://arxiv.org/abs/1911.02150): multi-query attention và giảm băng thông K/V khi decode.
- [GQA: Training Generalized Multi-Query Transformer Models from Multi-Head Checkpoints](https://arxiv.org/abs/2305.13245): grouped-query attention.
- [Efficient Memory Management for Large Language Model Serving with PagedAttention](https://arxiv.org/abs/2309.06180): quản lý KV cache theo block cho serving.
- [FlashAttention](https://arxiv.org/abs/2205.14135): attention tiết kiệm memory traffic và bộ nhớ trung gian.
- [PyTorch scaled_dot_product_attention](https://docs.pytorch.org/docs/stable/generated/torch.nn.functional.scaled_dot_product_attention.html): API attention và các lưu ý về mask.

Các công thức là ước lượng cho decoder Transformer tiêu chuẩn. Kiến trúc có sliding-window, hybrid attention, latent attention, multi-modal cache hoặc cache compression có thể có cấu trúc và dung lượng khác; hãy kiểm tra implementation cụ thể trước khi lập ngân sách.

## Tổng kết

**KV cache lưu key và value đã tính ở mỗi layer để tái sử dụng trong các bước sinh tiếp theo.** Prefill tạo cache từ prompt; decode tính Q/K/V cho token mới, attention tới K/V cũ và nối K/V mới vào cache. Cách này loại bỏ nhiều phép tính lặp của việc chạy lại toàn prefix, nhưng token vẫn được sinh tuần tự và query mới vẫn phải đọc context được giữ.

Dung lượng cache tăng theo số layer, batch, độ dài context, số KV heads, head dimension và bytes mỗi phần tử. GQA/MQA, quantization, offload, sliding window và paged cache giúp kiểm soát tài nguyên theo những cách khác nhau. Để triển khai an toàn, cần bảo đảm position/mask/cache đúng, xử lý reordering và lifecycle, rồi benchmark riêng TTFT, TPOT, throughput và memory trên workload thực tế.

