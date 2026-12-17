# Padding mask, attention mask và kiểm tra rò rỉ thông tin tương lai

Attention cho phép mỗi vị trí trong chuỗi kết hợp thông tin từ những vị trí khác. Nhưng không phải vị trí nào cũng được phép tham gia: một batch có thể chứa token padding, decoder tự hồi quy không được nhìn token tương lai, và cross-attention có thể cần bỏ qua phần đệm của chuỗi nguồn. Nếu mask sai, mô hình có thể học từ dữ liệu không hợp lệ hoặc vô tình nhìn thấy đáp án tương lai trong lúc huấn luyện.

Ba khái niệm cần phân biệt:

- **Padding mask** loại các vị trí đệm khỏi quá trình attention, thường bằng cách ngăn chúng làm key/value.
- **Attention mask** là quy tắc tổng quát cho phép hoặc cấm một query nhìn vào một key cụ thể.
- **Causal mask** là attention mask có cấu trúc thời gian, cấm vị trí hiện tại nhìn vào các vị trí tương lai.

Masking đúng là một phần của tính đúng đắn mô hình. Nó phải phù hợp với cách tạo input, thứ tự token, chiều dữ liệu, API của framework và mục tiêu dự đoán. Một mô hình có loss thấp nhưng nhìn thấy target hoặc future features trong lúc train có thể cho kết quả đánh giá không phản ánh khả năng dự báo thực tế.

Bài học thuộc chương **Attention và Transformer** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này tập trung vào mask trong self-attention, cross-attention và cách phát hiện leakage trong các bài toán tuần tự.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Viết công thức scaled dot-product attention và xác định vị trí áp dụng mask.
2. Phân biệt padding mask, attention mask, causal mask và query/output mask.
3. Xây dựng mask cho encoder self-attention, decoder self-attention và encoder-decoder cross-attention.
4. Đọc đúng shape mask theo batch, head, query length và key length.
5. Hiểu khác biệt quy ước boolean mask giữa PyTorch MultiheadAttention và scaled_dot_product_attention.
6. Tạo input decoder shift-right để dự đoán token tiếp theo mà không nhìn target hiện tại.
7. Kiểm tra future leakage bằng perturbation và gradient tests.
8. Nhận diện leakage đến từ pipeline dữ liệu, feature engineering, normalization và split.
9. Áp dụng masking cho văn bản, âm thanh, chuỗi thời gian, video và patch ảnh.
10. Thiết kế checklist đánh giá để bảo đảm mask được dùng nhất quán khi train và inference.

## 1. Attention nhìn các vị trí khác như thế nào?

Trong scaled dot-product attention, đầu vào được chiếu thành query, key và value:

\[
Q=XW_Q,\qquad K=XW_K,\qquad V=XW_V.
\]

Với key dimension \(d_k\), attention score trước softmax là:

\[
S=\frac{QK^\top}{\sqrt{d_k}}.
\]

Attention output:

\[
\boxed{
\operatorname{Attention}(Q,K,V)
=
\operatorname{softmax}\left(
\frac{QK^\top}{\sqrt{d_k}}
\right)V.
}
\]

Mỗi hàng của ma trận score ứng với một query; mỗi cột ứng với một key. Query tại vị trí \(i\) có thể kết hợp value từ vị trí \(j\) theo trọng số attention sau softmax.

Nếu tất cả vị trí đều được phép tham gia, query có thể nhìn cả token padding hoặc token tương lai. Mask bổ sung quy tắc để giới hạn các cặp query-key được phép.

### 1.1. Mask dưới dạng ma trận cộng vào score

Ta có thể định nghĩa additive mask \(B\):

\[
B_{ij}=
\begin{cases}
0,&\text{nếu query }i\text{ được phép nhìn key }j,\\
-\infty,&\text{nếu cặp }(i,j)\text{ bị cấm}.
\end{cases}
\]

Attention có mask:

\[
\boxed{
A=\operatorname{softmax}
\left(
\frac{QK^\top}{\sqrt{d_k}}+B
\right),
\qquad
O=AV.
}
\]

Ở vị trí bị cấm, score trở thành âm vô cùng; softmax cho trọng số bằng 0 trong số học lý tưởng. Trong implementation, framework có thể dùng boolean mask hoặc additive float mask với giá trị âm lớn/âm vô cùng.

Với batch và multi-head, mask có thể được broadcast hoặc mở rộng theo batch/head. Cần kiểm tra shape và quy ước API thay vì chỉ dựa vào tên tham số.

### 1.2. Quy ước allowed và blocked

Để suy luận rõ ràng, bài học dùng hai khái niệm:

- **Allowed:** cặp query-key được phép attention.
- **Blocked:** cặp query-key bị cấm attention.

Khi chuyển sang API cụ thể, cần xác định boolean True biểu diễn allowed hay blocked. Đây là nguồn lỗi phổ biến vì các API khác nhau có thể dùng quy ước ngược nhau.

## 2. Padding và padding mask

Trong một batch, các sequence thường có độ dài khác nhau. Để ghép thành tensor hình chữ nhật, ta thêm token đệm (padding) vào sequence ngắn hơn.

Ví dụ với padding token là PAD:

~~~text
Sequence A: [Tôi, thích, học, PAD, PAD]
Sequence B: [Mô, hình, attention, rất, hữu ích]
Sequence C: [Chuỗi, dài, PAD, PAD, PAD]
~~~

Padding giúp batch hóa nhưng PAD không phải nội dung thực. Nếu mô hình attention vào các vị trí padding, biểu diễn có thể bị nhiễu, pooling có thể sai và các vị trí đệm có thể ảnh hưởng đến những vị trí hợp lệ.

### 2.1. Key padding mask

Với token IDs có shape \([B,S]\), key padding mask thường có shape:

\[
P\in\{0,1\}^{B\times S},
\]

trong đó:

\[
P_{b,j}=
\begin{cases}
1,&\text{vị trí }j\text{ của mẫu }b\text{ là PAD},\\
0,&\text{vị trí }j\text{ là token thật}.
\end{cases}
\]

Trong self-attention, mask này ngăn các vị trí PAD được dùng làm key/value. Vì key/value được chia sẻ giữa mọi query, loại PAD khỏi cột tương ứng bảo đảm query hợp lệ không lấy thông tin từ token đệm.

Một cách tạo mask trong PyTorch:

~~~python
import torch

pad_id = 0
token_ids = torch.tensor([
    [12, 35, 18, 0, 0],
    [21, 44, 52, 63, 71],
    [ 9, 16,  0, 0, 0],
])

key_padding_mask = token_ids.eq(pad_id)  # [B, S]
print(key_padding_mask)
~~~

Theo quy ước của PyTorch MultiheadAttention, giá trị True trong key_padding_mask có nghĩa key tương ứng bị bỏ qua. Quy ước này cần được phân biệt với boolean mask của scaled_dot_product_attention ở phần sau.

### 2.2. Padding mask không tự động xóa output của query PAD

Một chi tiết dễ bỏ sót: key padding mask thường chặn vị trí PAD làm key/value, nhưng không nhất thiết chặn query tại vị trí PAD.

Ví dụ query ở vị trí PAD vẫn có thể attention đến các key hợp lệ. Vì vậy output ở vị trí query PAD có thể khác 0. Qua residual connection, LayerNorm và feed-forward network, biểu diễn tại vị trí PAD vẫn có thể mang giá trị.

Điều này không nhất thiết gây vấn đề nếu các vị trí PAD luôn bị bỏ qua ở loss, pooling và các phép tổng hợp. Nhưng khi cần bảo đảm output padding không được sử dụng, có thể:

- Mask loss tại các vị trí PAD.
- Dùng masked pooling chỉ trên token hợp lệ.
- Zero output tại vị trí PAD sau block nếu kiến trúc yêu cầu.
- Giữ mask nhất quán ở các tầng downstream.

Key padding mask và query/output mask giải quyết hai vấn đề khác nhau.

### 2.3. Mask loss khác padding mask trong attention

Với bài toán dự đoán token, loss thường bỏ qua target PAD:

~~~python
loss_fn = torch.nn.CrossEntropyLoss(ignore_index=pad_id)
loss = loss_fn(
    logits.reshape(-1, logits.size(-1)),
    target_ids.reshape(-1),
)
~~~

ignore_index ngăn vị trí target PAD đóng góp vào loss. Nó **không** ngăn query/key PAD tham gia attention. Ngược lại, key padding mask không tự loại vị trí PAD khỏi loss. Một pipeline đúng thường cần cả hai nếu batch có padding.

### 2.4. Masked mean pooling

Không nên lấy trung bình tất cả vị trí nếu sequence có padding. Ví dụ:

\[
\mathbf z_b=
\frac{\sum_{j=1}^{S}(1-P_{b,j})\mathbf h_{b,j}}
{\sum_{j=1}^{S}(1-P_{b,j})}.
\]

Trong đó \(P=1\) tại padding. Một implementation đơn giản:

~~~python
valid = (~key_padding_mask).unsqueeze(-1)  # [B, S, 1]
masked_hidden = hidden_states * valid
denominator = valid.sum(dim=1).clamp_min(1)
pooled = masked_hidden.sum(dim=1) / denominator
~~~

Nếu một sequence hoàn toàn rỗng, mẫu số được clamp để tránh chia cho 0; tuy nhiên cần quyết định rõ có cho phép sequence rỗng trong dữ liệu hay phải loại/đánh dấu riêng.

## 3. Attention mask tổng quát

Padding mask chỉ là một loại mask. Attention mask tổng quát mô tả quan hệ được phép giữa từng query và từng key.

Với query length \(L\) và key length \(S\), mask 2D có thể có shape:

\[
M\in\{0,1\}^{L\times S}.
\]

Ví dụ:

- Local attention: query chỉ nhìn các key trong cửa sổ lân cận.
- Block-sparse attention: query chỉ nhìn một số block.
- Prefix attention: một phần chuỗi được nhìn hai chiều, phần còn lại nhìn theo chiều nhân quả.
- Causal attention: query tại \(i\) không nhìn key ở vị trí \(j>i\).
- Cross-attention có ràng buộc: query chỉ nhìn một vùng nguồn được phép.

Mask có thể kết hợp với padding mask. Ví dụ, một key bị cấm nếu nó là PAD hoặc nằm ở tương lai so với query.

### 3.1. Kết hợp nhiều điều kiện mask

Dùng additive mask, có thể định nghĩa:

\[
B_{b,i,j}=
\begin{cases}
-\infty,&\text{nếu PAD hoặc vi phạm attention rule},\\
0,&\text{nếu được phép}.
\end{cases}
\]

Nếu có causal mask \(C\) và key padding mask \(P\), một cặp bị cấm khi:

\[
\operatorname{blocked}_{b,i,j}
=
C_{i,j}\lor P_{b,j}.
\]

Cần nhớ padding mask theo key thường chỉ phụ thuộc chỉ số key \(j\), trong khi attention mask tổng quát có thể phụ thuộc cả query \(i\) và key \(j\).

### 3.2. Shape và broadcast

Với tensor attention nhiều head:

\[
Q\in\mathbb R^{B\times H\times L\times d_k},
\quad
K,V\in\mathbb R^{B\times H\times S\times d_k},
\]

score có shape:

\[
S_{\mathrm{attn}}\in\mathbb R^{B\times H\times L\times S}.
\]

Một key padding mask \([B,S]\) cần được mở rộng theo chiều head và query để broadcast, ví dụ thành \([B,1,1,S]\). Một causal mask \([L,S]\) có thể broadcast qua batch và head. Tuy nhiên, API module có thể yêu cầu shape khác; phải đọc đúng contract của hàm đang gọi.

## 4. Causal mask: cấm nhìn thông tin tương lai

Trong mô hình tự hồi quy, dự đoán tại thời điểm \(t\) chỉ được dùng thông tin có sẵn đến thời điểm \(t\). Query ở vị trí \(i\) được phép nhìn key \(j\) nếu \(j\le i\), và bị cấm nếu \(j>i\).

Ma trận allowed cho causal self-attention có dạng tam giác dưới:

\[
A_{ij}^{\mathrm{allowed}}=
\begin{cases}
1,&j\le i,\\
0,&j>i.
\end{cases}
\]

Với chuỗi có bốn vị trí:

~~~text
Query \ Key     1   2   3   4
      1         ✓   x   x   x
      2         ✓   ✓   x   x
      3         ✓   ✓   ✓   x
      4         ✓   ✓   ✓   ✓
~~~

Ở hàng query 1, chỉ token đầu tiên được nhìn thấy. Ở hàng query 3, token 1, 2 và 3 được nhìn; token 4 là tương lai nên bị chặn.

### 4.1. Tạo causal mask

Với API PyTorch MultiheadAttention, boolean True trong attn_mask nghĩa là vị trí bị cấm. Ta có thể tạo upper-triangular mask phía trên đường chéo:

~~~python
seq_len = 4
causal_block_mask = torch.triu(
    torch.ones(seq_len, seq_len, dtype=torch.bool),
    diagonal=1,
)
print(causal_block_mask)
~~~

Kết quả True ở các vị trí \(j>i\), đúng với các cặp cần cấm trong MultiheadAttention.

Đừng nhầm giữa ma trận allowed tam giác dưới và ma trận blocked tam giác trên. Hai ma trận biểu diễn cùng quy tắc nhưng có giá trị boolean ngược nhau.

### 4.2. Vì sao encoder thường không cần causal mask?

Encoder Transformer cho phân loại toàn sequence thường dùng bidirectional self-attention: token có thể nhìn cả token trước và sau. Điều này phù hợp khi toàn bộ sequence đã có sẵn tại thời điểm suy luận, ví dụ phân loại một câu hoàn chỉnh.

Decoder tự hồi quy để sinh token tiếp theo cần causal mask vì token tương lai chưa được biết khi dự đoán. Một mô hình forecasting cũng cần causal constraint nếu output tại thời điểm \(t\) chỉ được phép dùng dữ liệu đến \(t\).

Không nên áp dụng causal mask cho mọi Transformer một cách máy móc. Mask phải phản ánh thông tin thực sự sẵn có tại thời điểm dự đoán.

### 4.3. Causal mask trong forecasting

Giả sử chuỗi sensor:

\[
x_1,x_2,\ldots,x_T
\]

và mục tiêu là dự đoán \(x_{t+1}\) từ lịch sử đến \(t\). Mô hình tại vị trí \(t\) không được nhìn \(x_{t+1}\) hoặc các quan sát sau đó.

Causal mask chỉ kiểm soát đường attention. Nếu input feature tại vị trí \(t\) đã được tạo từ cửa sổ trung bình chứa \(x_{t+1}\), leakage vẫn xảy ra dù attention mask đúng. Do đó, causal mask cần đi cùng thiết kế feature và split thời gian đúng.

## 5. Mask cho encoder, decoder và cross-attention

Một Transformer encoder-decoder thường có ba luồng attention:

1. Encoder self-attention trên source.
2. Decoder masked self-attention trên target prefix.
3. Decoder cross-attention từ target queries đến encoder memory.

Mỗi luồng có quy tắc mask riêng.

### 5.1. Encoder self-attention

Encoder xử lý source sequence. Nếu source có padding, dùng source key padding mask để không attention vào PAD. Với tác vụ dùng toàn bộ source đã biết, encoder thường không cần causal mask.

Ví dụ:

~~~python
# src_ids: [B, S]
# src_embeddings: [B, S, D]
src_pad_mask = src_ids.eq(pad_id)

src_hidden, _ = encoder_self_attn(
    src_embeddings,
    src_embeddings,
    src_embeddings,
    key_padding_mask=src_pad_mask,
    need_weights=False,
)
~~~

Ở đây src_pad_mask ngăn PAD làm key/value. Nếu cần output tại vị trí PAD bằng 0, xử lý thêm query/output mask như đã trình bày.

### 5.2. Decoder masked self-attention

Decoder tự hồi quy có target prefix. Cần hai mask:

- Target key padding mask để bỏ qua PAD.
- Causal mask để query không nhìn target token tương lai.

~~~python
tgt_len = tgt_embeddings.size(1)
# Mask must follow the shifted decoder inputs, not the unshifted labels.
tgt_pad_mask = decoder_input_ids.eq(pad_id)

tgt_causal_mask = torch.triu(
    torch.ones(
        tgt_len, tgt_len,
        dtype=torch.bool,
        device=tgt_embeddings.device,
    ),
    diagonal=1,
)

tgt_hidden, _ = decoder_self_attn(
    tgt_embeddings,
    tgt_embeddings,
    tgt_embeddings,
    attn_mask=tgt_causal_mask,
    key_padding_mask=tgt_pad_mask,
    need_weights=False,
)
~~~

Đoạn code dùng quy ước của nn.MultiheadAttention: True trong cả attn_mask và key_padding_mask có nghĩa vị trí bị chặn/bỏ qua.

### 5.3. Decoder cross-attention

Trong cross-attention:

- Query đến từ decoder.
- Key/value đến từ encoder output.
- Query length có thể là \(T\).
- Key length là \(S\).

Thông thường, decoder có thể nhìn toàn bộ source sequence đã biết, nhưng không được nhìn source padding. Vì vậy dùng source key padding mask:

~~~python
decoded, _ = cross_attention(
    query=tgt_hidden,
    key=src_hidden,
    value=src_hidden,
    key_padding_mask=src_pad_mask,
    need_weights=False,
)
~~~

Không cần causal mask theo trục target-source trong seq2seq chuẩn nếu toàn bộ source đã có sẵn. Nếu source là stream chưa hoàn chỉnh hoặc task có giới hạn nhìn trước, có thể cần memory mask theo thời gian hoặc monotonic attention rule.

### 5.4. Bảng tổng hợp mask

| Thành phần | Query | Key/Value | Padding mask | Causal mask |
|---|---|---|---|---|
| Encoder self-attention | Source | Source | Source key padding | Thường không |
| Decoder self-attention | Target | Target | Target key padding | Có trong autoregressive decoder |
| Decoder cross-attention | Target | Encoder memory | Source key padding | Thường không trong seq2seq chuẩn |
| Causal time-series attention | Time step | Time step | Mask điểm thời gian thiếu/đệm nếu có | Có |
| Bidirectional text encoder | Token | Token | Token padding | Không |

Bảng là cấu hình phổ biến. Các biến thể streaming, prefix-LM, local attention hoặc multimodal alignment có thể thêm mask khác.

## 6. Target shifting và teacher forcing

Causal mask không đủ nếu target được đưa vào sai vị trí. Trong language modeling, mô hình dự đoán token tiếp theo. Decoder input cần được dịch phải một bước so với label.

Ví dụ target sequence:

~~~text
Nhãn cần dự đoán:     [Tôi, thích, học, AI, EOS]
Decoder input:        [BOS, Tôi, thích, học, AI]
Logit tại vị trí:        1     2      3    4     5
~~~

Ở vị trí đầu, mô hình nhìn BOS và dự đoán Tôi. Ở vị trí thứ hai, mô hình nhìn BOS, Tôi và dự đoán thích.

Nếu đưa trực tiếp [Tôi, thích, học, AI, EOS] làm decoder input và dùng causal mask, output ở vị trí token vẫn có thể nhìn chính token đó. Khi đó mô hình có thể học copy target hiện tại thay vì dự đoán token tiếp theo.

### 6.1. Code shift-right

~~~python
# target_ids: [B, T], chứa token đích đã có EOS và padding nếu cần.
decoder_input_ids = torch.full_like(target_ids, pad_id)
decoder_input_ids[:, 0] = bos_id
decoder_input_ids[:, 1:] = target_ids[:, :-1]

labels = target_ids
~~~

Cần xử lý riêng sequence rỗng, BOS/EOS và padding theo quy ước tokenizer. Nếu target đã được shift trong data pipeline, không shift lần nữa. Ghi rõ nơi thực hiện shift để tránh off-by-one.

### 6.2. Teacher forcing không phải leakage nếu shift đúng

Teacher forcing cung cấp các token đúng trước đó làm context khi huấn luyện. Đây là cách huấn luyện chuẩn cho decoder tự hồi quy nếu:

- Input decoder được shift-right.
- Causal mask chặn token tương lai.
- Label được căn đúng vị trí.
- PAD bị mask khỏi attention và loss.
- Inference dùng prefix đã sinh, không truy cập target thật.

Leakage xuất hiện khi decoder nhìn thấy token mà tại thời điểm dự đoán thực tế chưa có, ví dụ token target cùng vị trí hoặc token tương lai.

## 7. Quy ước mask trong PyTorch: cần đặc biệt chú ý

Tên tham số giống nhau không bảo đảm boolean mask có cùng ý nghĩa giữa các API.

### 7.1. nn.MultiheadAttention

Với PyTorch MultiheadAttention:

- key_padding_mask shape thường là \([B,S]\).
- attn_mask 2D có shape \([L,S]\).
- attn_mask 3D có thể có shape \([B\cdot H,L,S]\).
- Với boolean mask, True có nghĩa vị trí không được tham gia attention.
- Với float mask, giá trị được cộng vào attention score; thường dùng 0 cho allowed và \(-\infty\) cho blocked.

Ví dụ đã dùng ở phần encoder/decoder là boolean mask theo quy ước này.

### 7.2. scaled_dot_product_attention

PyTorch scaled_dot_product_attention dùng quy ước boolean khác:

- Boolean True trong attn_mask nghĩa là vị trí được phép tham gia attention.
- Boolean False nghĩa là bị chặn.
- Float mask được cộng vào score, giống dạng additive mask.
- Mask phải broadcast được với attention weights có shape tương ứng \([B,\ldots,H,L,S]\).

Vì vậy, không được lấy trực tiếp causal mask boolean của MultiheadAttention rồi chuyển sang SDPA mà không đảo quy ước.

Ví dụ SDPA với mask boolean theo kiểu allowed:

~~~python
import torch.nn.functional as F

# q, k, v có shape [B, H, L/S, D]
B, H, L, D = q.shape
S = k.size(-2)

# True nghĩa là key hợp lệ/được phép.
key_allowed = (~key_padding_mask)[:, None, None, :]  # [B, 1, 1, S]

# True khi key index j <= query index i.
causal_allowed = torch.ones(
    L, S, dtype=torch.bool, device=q.device
).tril()

allowed = key_allowed & causal_allowed[None, None, :, :]

out = F.scaled_dot_product_attention(
    q, k, v,
    attn_mask=allowed,
    dropout_p=0.0,
    is_causal=False,
)
~~~

Ở đây causal mask và padding mask được kết hợp trong một mask allowed. Không đặt thêm is_causal=True khi đã truyền attn_mask kết hợp; hãy dùng một cách biểu diễn rõ ràng theo API và phiên bản framework.

Trong module tự viết, nếu dùng SDPA khi train, dropout_p phải được đặt theo trạng thái train/eval của module; hàm functional không tự suy ra trạng thái module cha. Ví dụ trên dùng 0.0 cho suy luận/kiểm tra.

### 7.3. nn.Transformer

Với nn.Transformer hoặc TransformerEncoder/Decoder, các tham số thường gặp gồm:

- src_key_padding_mask
- tgt_key_padding_mask
- memory_key_padding_mask
- src_mask
- tgt_mask
- memory_mask

Các key padding masks thường có shape \([B,S]\) hoặc \([B,T]\). Attention masks áp dụng cho quan hệ query-key và có shape phụ thuộc chiều source/target. Với boolean masks trong các module Transformer này, True thường biểu thị vị trí bị cấm attention, tương tự MultiheadAttention.

Một số phiên bản có tham số is_causal để gợi ý hoặc chỉ rõ causal behavior. Chỉ dùng hint này khi mask thực sự đúng cấu trúc causal mà API kỳ vọng; khai báo sai có thể dẫn đến kết quả sai hoặc tối ưu kernel không phù hợp.

### 7.4. Bảng quy ước boolean

| API | Boolean True nghĩa là |
|---|---|
| nn.MultiheadAttention key_padding_mask | Bỏ qua key tương ứng |
| nn.MultiheadAttention attn_mask | Chặn cặp query-key |
| nn.Transformer masks | Chặn vị trí attention |
| F.scaled_dot_product_attention attn_mask | Cho phép vị trí attention |

Luôn kiểm tra tài liệu API của phiên bản PyTorch đang dùng. Một phép đảo mask sai có thể khiến mô hình chỉ nhìn tương lai và chặn quá khứ, hoặc ngược lại.

## 8. Các trường hợp đặc biệt và lỗi mask

### 8.1. Một query không có key hợp lệ

Nếu một hàng attention bị mask toàn bộ, softmax trên toàn giá trị âm vô cùng có thể tạo NaN hoặc hành vi phụ thuộc implementation. Điều này có thể xảy ra khi:

- Sequence rỗng.
- Batch item toàn padding.
- Causal mask và padding mask kết hợp sai.
- Query ở vị trí không hợp lệ bị chặn tất cả key.
- Local attention window không có key nào trong vùng cho phép.

Cách xử lý:

- Không đưa sequence rỗng vào attention nếu không có quy tắc riêng.
- Dùng sentinel/CLS hợp lệ nếu kiến trúc cần một vị trí luôn tồn tại.
- Bỏ qua sample không hợp lệ hoặc xử lý bằng nhánh riêng.
- Kiểm tra mỗi query được tính loss có ít nhất một key hợp lệ.
- Kiểm tra logits/output có NaN/Inf sau attention.

Không nên đơn giản thay toàn bộ âm vô cùng bằng một số âm hữu hạn mà không hiểu hệ quả; khi tất cả key bị cấm, softmax có thể trở thành phân phối đều trên các key vốn không được phép.

### 8.2. Left padding và right padding

Right padding đặt PAD ở cuối sequence; left padding đặt PAD ở đầu. Cả hai đều có thể dùng nếu mask và positional encoding được xử lý nhất quán.

Với left padding trong generation, cần chú ý:

- Vị trí token thật và position IDs.
- Cách lấy logits ở vị trí cuối cùng hợp lệ.
- Batch có chiều dài khác nhau.
- Causal mask theo chỉ số tensor có phù hợp với thứ tự token thật không.

Causal rule vẫn là không nhìn token tương lai trong thứ tự sequence. Nhưng position IDs và việc chọn vị trí output phải khớp với cách padding.

### 8.3. Mask cho local/window attention

Trong local attention, query tại vị trí \(i\) chỉ nhìn key trong một cửa sổ, ví dụ:

\[
|i-j|\le w.
\]

Nếu kết hợp causal local attention, thêm điều kiện \(j\le i\). Nếu kết hợp padding, bỏ tiếp các key PAD.

Local attention giảm số kết nối so với full attention, nhưng cần bảo đảm cửa sổ không vô tình chứa future positions trong task tự hồi quy.

### 8.4. Prefix-LM và bidirectional prefix

Một số mô hình cho phép prefix được attention hai chiều, trong khi các token sinh sau prefix chỉ nhìn prefix và token trước đó. Đây không phải causal mask tam giác đơn giản.

Cần định nghĩa rõ:

- Token nào thuộc prefix đã biết.
- Token nào được sinh tự hồi quy.
- Query thuộc prefix có được nhìn các token prefix phía sau không.
- Query sinh có được nhìn toàn bộ prefix không.
- Các token sinh có được nhìn future generated tokens không.

Hãy tạo allowed matrix từ quy tắc task rồi kiểm tra trực quan bằng ma trận nhỏ trước khi huấn luyện.

## 9. Future leakage là gì?

Future leakage xảy ra khi mô hình dùng thông tin tại thời điểm dự đoán mà trong vận hành thực tế chưa thể biết. Leakage có thể xuất hiện ở attention mask, target alignment, preprocessing, feature engineering, data split hoặc evaluation.

Một mô hình có thể đạt metric rất cao vì vô tình được cung cấp đáp án hoặc tín hiệu tương lai. Khi triển khai theo đúng luồng thời gian, chất lượng có thể giảm mạnh.

### 9.1. Leakage do causal mask thiếu hoặc sai chiều

Trong decoder tự hồi quy, nếu không có causal mask hoặc mask bị đảo, query ở vị trí \(i\) có thể nhìn token \(j>i\). Khi huấn luyện teacher forcing, token tương lai là target thật đã có trong input, nên mô hình học cách tận dụng thông tin không có ở inference.

Ví dụ với chuỗi 4 token, nếu dùng ma trận tam giác dưới làm blocked mask trong API yêu cầu True=blocked, mô hình sẽ chặn quá khứ và cho phép tương lai. Cần kiểm tra ý nghĩa True/False và ma trận sau khi chuyển đổi.

### 9.2. Leakage do target không shift

Nếu decoder input và label cùng vị trí chứa cùng token, causal mask không ngăn query tại vị trí \(i\) nhìn chính token \(i\). Mô hình có thể copy target hiện tại.

Cần dùng shift-right đúng một bước và kiểm tra alignment bằng một ví dụ nhỏ có BOS, token và EOS.

### 9.3. Leakage do feature engineering

Ví dụ dự báo doanh thu ngày \(t+1\):

- Feature trung bình trượt được tính từ \(t-3\) đến \(t+1\) thay vì chỉ đến \(t\).
- Chuẩn hóa dùng mean/std của toàn bộ chuỗi bao gồm tương lai.
- Một biến tổng hợp được cập nhật sau khi sự kiện xảy ra.
- Feature chứa trạng thái cuối ngày nhưng được dùng để dự đoán giữa ngày.

Causal attention mask không thể sửa feature đã chứa thông tin tương lai. Phải xây dựng feature theo thời điểm thực sự có sẵn.

### 9.4. Leakage do split và overlap

Các trường hợp phổ biến:

- Random split các cửa sổ thời gian chồng lấn, khiến train và test chứa gần như cùng một đoạn.
- Một người dùng, thiết bị, phiên ghi hoặc tài liệu xuất hiện ở cả train và test dù mục tiêu cần generalize sang nhóm mới.
- Duplicate hoặc near-duplicate mẫu bị chia sang các split khác nhau.
- Split theo dòng dữ liệu thay vì theo thời gian/sequence ID.
- Target tương lai được tạo trước khi split rồi vô tình đưa vào feature.

Với time series, thường cần temporal split hoặc rolling-origin evaluation. Với dữ liệu nhóm, cần group split theo thực thể độc lập phù hợp.

### 9.5. Leakage qua normalization và preprocessing

Nếu scaler, tokenizer statistics, imputation hoặc feature selection được fit trên toàn bộ dữ liệu trước khi chia train/test, thông tin từ validation/test có thể ảnh hưởng pipeline.

Cách đúng thường là:

1. Chia dữ liệu theo protocol trước.
2. Fit preprocessing trên train.
3. Áp dụng transform đã fit lên validation/test.
4. Nếu dùng calibration hoặc threshold selection, chỉ fit/chọn trên tập được phép.
5. Giữ test cuối cùng cho đánh giá sau khi khóa quy trình.

Một số phép biến đổi không học tham số có thể áp dụng độc lập từng sample; vẫn cần kiểm tra xem chúng có dùng vùng tương lai trong cùng sample hay không.

## 10. Kiểm tra leakage bằng thí nghiệm

Không nên chỉ nhìn code mask rồi kết luận không có leakage. Có thể dùng các kiểm tra thực nghiệm bổ sung.

### 10.1. Future perturbation test

Với causal model, giữ nguyên prefix đến vị trí \(t\), thay đổi toàn bộ suffix sau \(t\). Logits tại các vị trí không muộn hơn \(t\) phải không đổi, nếu toàn bộ kiến trúc và preprocessing đều causal.

Ý tưởng:

~~~python
model.eval()

x_changed = x.clone()
x_changed[:, t + 1:] = torch.randn_like(x_changed[:, t + 1:])

with torch.no_grad():
    logits_a = model(x)
    logits_b = model(x_changed)

# So sánh logits ở prefix [0, ..., t].
prefix_a = logits_a[:, :t + 1]
prefix_b = logits_b[:, :t + 1]

max_diff = (prefix_a - prefix_b).abs().max()
print("prefix max difference:", max_diff.item())
~~~

Trong kiểm tra này:

- Tắt dropout bằng eval mode.
- Không dùng batch operations phụ thuộc thống kê trên toàn thời gian.
- Giữ nguyên mọi input ở prefix.
- Chỉ thay suffix.
- So sánh logits trước softmax ở prefix.

Nếu prefix logits thay đổi đáng kể, có đường thông tin từ suffix hoặc một phép xử lý ngoài attention đang phụ thuộc tương lai. Sai số floating-point nhỏ có thể xuất hiện; đặt tolerance phù hợp.

### 10.2. Gradient test

Với output score tại vị trí \(t\), tính gradient theo input ở các vị trí tương lai:

\[
\frac{\partial z_t}{\partial x_j},\qquad j>t.
\]

Trong một kiến trúc causal đúng, các gradient này phải bằng 0 hoặc gần 0 theo tolerance số học, nếu không có đường phụ thuộc tương lai khác.

~~~python
x_test = x.detach().clone().requires_grad_(True)
logits = model(x_test)

target_score = logits[:, t].sum()
gradient = torch.autograd.grad(
    target_score,
    x_test,
    retain_graph=False,
)[0]

future_gradient = gradient[:, t + 1:]
print("future gradient max:", future_gradient.abs().max().item())
~~~

Gradient test chỉ kiểm tra đường đạo hàm trong computation graph đang chạy. Nó không phát hiện feature đã được tạo từ dữ liệu tương lai trước khi đưa vào model nếu input tensor đã chứa giá trị đó tại prefix.

### 10.3. Attention weight inspection

Nếu API cho phép trả attention weights, có thể kiểm tra các vị trí bị cấm có trọng số bằng 0. Với causal mask, phần phía trên đường chéo phải không nhận attention; với padding, cột key PAD phải bằng 0.

Tuy nhiên:

- Một số implementation dùng fused kernels không trả weights.
- Attention weights có thể được dropout hoặc tổng hợp theo head.
- Việc xem weights không chứng minh toàn pipeline không leakage.
- Kiểm tra mask logic bằng tensor nhỏ và unit test thường đáng tin hơn chỉ xem heatmap.

### 10.4. Prefix invariance test theo từng độ dài

Có thể chạy future perturbation cho nhiều vị trí \(t\), không chỉ một điểm:

- Đầu sequence.
- Giữa sequence.
- Gần cuối sequence.
- Trước/sau ranh giới chunk.
- Gần vị trí padding.

Kiểm tra này giúp phát hiện lỗi off-by-one, broadcast sai hoặc mask không được áp dụng ở một số layer.

## 11. Ứng dụng mask theo từng miền dữ liệu

### 11.1. Văn bản

- Encoder phân loại toàn câu thường dùng padding mask và bidirectional attention.
- Decoder sinh văn bản dùng causal mask, target shift-right và target padding mask.
- Encoder-decoder dùng source padding mask ở cross-attention.
- Prefix-LM cần mask hỗn hợp theo prefix và generated tokens.
- Nếu sequence có ranh giới tài liệu, không để attention hoặc recurrent state đi qua tài liệu khác nếu protocol không cho phép.

Một lỗi thường gặp là dùng mask causal cho encoder phân loại văn bản dù toàn câu đã có sẵn; điều này thay đổi bài toán từ bidirectional sang causal và có thể làm giảm thông tin ngữ cảnh.

### 11.2. Chuỗi thời gian

- Forecasting tại thời điểm t chỉ được nhìn dữ liệu đến t.
- Temporal patching không được tạo patch chứa thời điểm tương lai nếu patch được gán cho thời điểm sớm hơn.
- Feature normalization phải fit trên train hoặc dùng thống kê quá khứ theo thiết kế online.
- Padding mask loại time steps không tồn tại; missing-value mask có thể là một loại mask khác với padding.
- Nếu nhiều chuỗi độc lập được batch chung, không cho attention qua ranh giới giữa các chuỗi.

Với forecasting nhiều horizon, cần xác định output tại origin t được phép nhìn đến đâu. Nếu dự đoán cả vector tương lai một lần, các output horizon có thể dùng chung lịch sử quá khứ, nhưng không được dùng giá trị tương lai thật làm input trừ khi đó là covariate đã biết trước.

### 11.3. Âm thanh và speech

- Frame padding trong batch audio cần key padding mask.
- Causal streaming ASR không được nhìn frame âm thanh chưa đến.
- Non-streaming ASR có thể dùng bidirectional context nếu toàn bộ utterance có sẵn.
- Chunked audio cần attention window hoặc cache policy bảo đảm không nhìn vượt latency budget.
- Cross-attention giữa text token và audio frame cần mask đúng vùng audio hợp lệ.

Phải ghi rõ sample rate, frame hop, windowing và thời điểm frame trở nên khả dụng. Một frame feature có thể chứa mẫu âm thanh từ cả hai phía của timestamp nếu dùng cửa sổ centered; điều đó có thể tạo look-ahead dù causal mask trên frame index đúng.

### 11.4. Video và ảnh dạng patch

Với video, temporal attention thường cần causal mask nếu dự đoán online theo frame. Spatial attention trong cùng frame có thể bidirectional nếu toàn frame đã có sẵn.

Với ảnh có kích thước khác nhau được chia patch:

- Padding patch cần bị mask khỏi key/value.
- Patch thật cần giữ đúng tọa độ và positional encoding.
- Nếu ảnh được resize/pad, metadata mask phải khớp với patch grid sau preprocessing.
- Mask theo cửa sổ hoặc shifted window cần bảo đảm các patch không hợp lệ không được attention.

Nếu dùng video clip offline, bidirectional temporal attention có thể hợp lệ; nếu task là dự đoán thời gian thực, future frames phải bị chặn.

### 11.5. Đồ thị và dữ liệu đa phương thức

Trong graph attention, mask có thể biểu diễn cạnh được phép hoặc neighborhood hợp lệ. Cần phân biệt:

- Padding mask cho node slot đệm.
- Adjacency/neighborhood mask cho cạnh được phép.
- Temporal mask ngăn dùng cạnh hoặc node feature xuất hiện trong tương lai.
- Modality mask cho token/image/audio segment không tồn tại.

Nếu graph được dựng từ toàn bộ dữ liệu tương lai, attention mask không thể tự sửa leakage do edge construction. Cần dựng graph theo snapshot thời điểm dự đoán.

## 12. Checklist kiểm tra mask và leakage

Trước khi huấn luyện:

- Xác định rõ sequence, query, key và value trong từng attention block.
- Ghi quy tắc allowed/blocked bằng lời và bằng ma trận nhỏ.
- Xác định padding ID, padding side và sequence lengths.
- Kiểm tra shape của key padding mask và attention mask.
- Xác nhận quy ước boolean True của API.
- Kiểm tra decoder input shift-right và target alignment.
- Xác định task cần causal hay bidirectional context.
- Xác nhận cross-attention source memory không chứa thông tin ngoài thời điểm cho phép.
- Fit preprocessing chỉ trên split được phép.
- Xây dựng split theo thời gian/nhóm phù hợp.

Trong khi huấn luyện:

- Kiểm tra logits/loss không có NaN/Inf.
- Xác nhận PAD không đóng góp attention weights hoặc loss.
- Xác nhận mỗi query hợp lệ có ít nhất một key được phép.
- Kiểm tra output padding không ảnh hưởng pooling.
- Theo dõi sample ID và sequence ID qua batch.
- Chạy future perturbation test trên một batch cố định.
- Kiểm tra các layer phụ như convolution, normalization và pooling có giữ tính causal hay không.

Trước khi báo cáo:

- Khóa mask configuration cùng model checkpoint.
- Báo rõ padding, causal và cross-attention mask.
- Nêu target shift và quy tắc split.
- Báo metric theo thời gian/horizon nếu là forecasting.
- Xác nhận không dùng test để chọn threshold hoặc hyperparameter.
- Lưu unit tests cho mask shape, mask polarity và future invariance.

## 13. Ví dụ kiểm tra mask bằng ma trận nhỏ

Giả sử một batch có hai chuỗi độ dài 3 và 5, được padding đến 5:

~~~text
Mẫu A: [a1, a2, a3, PAD, PAD]
Mẫu B: [b1, b2, b3, b4, b5]
~~~

Key padding mask:

~~~text
A: [0, 0, 0, 1, 1]
B: [0, 0, 0, 0, 0]
~~~

Với decoder causal, blocked matrix cho mẫu A là hợp của:

- Phần phía trên đường chéo: future keys.
- Hai cột PAD cuối: key padding.

Với query ở vị trí 2 (zero-based), allowed keys của mẫu A là a1, a2, a3; PAD và các vị trí tương lai đều bị chặn. Với query PAD ở vị trí 4, key hợp lệ theo causal có thể là a1, a2, a3; nhưng output của query PAD thường không được dùng cho loss/pooling và có thể được zero riêng nếu kiến trúc yêu cầu.

Mẫu B không có padding, nên chỉ causal condition được áp dụng.

### 13.1. Pseudocode kết hợp mask

~~~python
# pad_block: [B, S], True nếu key là PAD
# future_block: [L, S], True nếu key nằm ngoài vùng được phép
blocked = (
    pad_block[:, None, None, :]
    | future_block[None, None, :, :]
)

# Dạng additive:
additive_mask = torch.zeros(
    blocked.shape,
    dtype=q.dtype,
    device=q.device,
)
additive_mask = additive_mask.masked_fill(
    blocked,
    float("-inf"),
)
~~~

Đây là dạng khái niệm cho attention score có shape tương thích \([B,H,L,S]\); cần broadcast hoặc mở rộng chiều head theo API cụ thể. Với boolean mask của SDPA, hãy dùng allowed mask và đảo điều kiện blocked. Với MultiheadAttention, True trong boolean mask nghĩa blocked.

## 14. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng key padding mask như thể nó zero query PAD | Output tại vị trí PAD vẫn có thể khác 0 | Mask loss/pooling và zero query output khi cần. |
| Nghĩ ignore_index thay thế attention padding mask | PAD vẫn có thể làm key/value | Dùng cả attention mask và loss mask đúng mục đích. |
| Dùng causal mask ngược chiều | Có thể chặn quá khứ và cho phép tương lai | Viết ma trận allowed/blocked nhỏ và kiểm tra polarity. |
| Chuyển mask boolean giữa MHA và SDPA mà không đảo | Hành vi attention bị đảo | Kiểm tra True=blocked hay True=allowed. |
| Quên target shift-right | Query có thể nhìn chính target cần dự đoán | Dùng BOS + target[:-1], label target. |
| Dùng causal mask cho mọi encoder | Mất bidirectional context không cần thiết | Chọn mask theo thông tin có sẵn ở inference. |
| Bỏ source padding mask trong cross-attention | Decoder có thể nhìn encoder PAD | Dùng memory/source key padding mask. |
| Chỉ kiểm tra attention weights | Có thể bỏ sót leakage từ preprocessing hoặc feature | Kiểm tra pipeline và future perturbation. |
| Tính normalization trên toàn chuỗi trước split | Thống kê tương lai ảnh hưởng train | Fit transform trên train hoặc dùng thống kê quá khứ. |
| Random split cửa sổ chồng lấn | Train/test gần trùng nhau | Temporal/group split theo protocol. |
| Mask một số layer nhưng quên layer khác | Đường attention khác vẫn có thể nhìn tương lai | Kiểm tra mọi block và đường skip/feature. |
| Mọi query bị mask hết key | Softmax có thể tạo NaN | Xử lý sequence rỗng và bảo đảm key hợp lệ. |
| Không mask output PAD trước pooling | Vector pooled bị lệch theo số PAD | Masked pooling và kiểm tra chiều dài thực. |
| Không giữ sequence ID khi batch chunk | Attention/state có thể trộn các sequence | Quản lý stream ID và ranh giới rõ ràng. |

## 15. Bài tập tự luyện

**Bài 1 — Padding mask.** Một batch có token IDs:
- A: [4, 8, 2, 0, 0]
- B: [7, 3, 9, 5, 0]

Với PAD ID bằng 0, hãy viết key padding mask theo quy ước 1 là PAD. Mỗi mẫu có bao nhiêu token hợp lệ?

**Bài 2 — Causal mask.** Viết ma trận allowed cho chuỗi dài 4. Query ở vị trí 2 (đánh số từ 0) được phép nhìn những key nào? Nếu dùng boolean blocked mask trong MultiheadAttention, những phần tử nào là True?

**Bài 3 — Phân biệt query và key mask.** Vì sao key padding mask có thể ngăn PAD làm key/value nhưng output tại query PAD vẫn khác 0? Nêu hai cách xử lý output padding khi downstream không được dùng chúng.

**Bài 4 — Target shift.** Target là [A, B, C, EOS]. Với BOS, hãy viết decoder input và label. Nếu đưa target nguyên vẹn vào decoder input, vì sao causal mask vẫn không ngăn được leakage của token cùng vị trí?

**Bài 5 — Kết hợp mask.** Một decoder có target length 4, source length 5. Source padding ở vị trí 4; decoder self-attention cần causal mask. Hãy nêu shape và mục đích của target causal mask, target padding mask và source padding mask trong cross-attention.

**Bài 6 — PyTorch polarity.** Boolean True trong MultiheadAttention attn_mask và scaled_dot_product_attention attn_mask có ý nghĩa gì? Nếu chuyển cùng tensor causal mask từ MHA sang SDPA thì cần làm gì?

**Bài 7 — Future perturbation.** Bạn thay toàn bộ input sau thời điểm t nhưng logits ở prefix đến t thay đổi. Nêu ít nhất bốn nguyên nhân có thể xảy ra và cách điều tra.

**Bài 8 — Forecasting leakage.** Một mô hình dự báo doanh số ngày mai dùng causal attention mask nhưng vẫn đạt kết quả validation bất thường cao. Feature trung bình trượt được tạo từ cửa sổ [t-2, t+1]. Giải thích leakage và đề xuất cách sửa, chia dữ liệu và xác nhận.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. A: [0,0,0,1,1], có 3 token hợp lệ. B: [0,0,0,0,1], có 4 token hợp lệ.
2. Allowed:
   \[
   \begin{bmatrix}
   1&0&0&0\\
   1&1&0&0\\
   1&1&1&0\\
   1&1&1&1
   \end{bmatrix}
   \]
   Query vị trí 2 nhìn key 0, 1, 2. Trong blocked mask của MHA, phần tử True ở các vị trí j>i, tức tam giác trên phía trên đường chéo.
3. Key padding mask chặn cột PAD nhưng query PAD vẫn có thể truy cập key hợp lệ nên tạo output. Có thể mask loss/pooling và zero output tại query PAD sau block.
4. Decoder input [BOS, A, B, C], labels [A, B, C, EOS]. Nếu input chứa [A,B,C,EOS], query tại vị trí A vẫn nhìn được A vì causal chỉ chặn vị trí phía sau, không chặn vị trí hiện tại.
5. Target causal mask shape [4,4] chặn future target keys; target key padding mask shape [B,4] chặn PAD trong target; source key padding mask shape [B,5] chặn PAD của encoder memory trong cross-attention. Tùy API có thể broadcast/mở rộng theo head.
6. MultiheadAttention: True nghĩa blocked/ignored. SDPA: True nghĩa allowed. Khi chuyển mask boolean blocked sang SDPA, đảo mask hoặc tạo allowed mask tương đương.
7. Mask polarity/chiều causal sai; future leakage từ feature preprocessing; BatchNorm hoặc phép tổng hợp qua toàn thời gian; positional/patch mapping sai; cross-attention nhìn source tương lai; batch/window overlap; dropout hoặc trạng thái không deterministic. Kiểm tra từng layer, feature pipeline, mask matrix và gradient theo future inputs.
8. Cửa sổ [t-2, t+1] chứa ngày t+1 nên feature tại t đã biết doanh số tương lai. Sửa cửa sổ thành chỉ dùng dữ liệu có sẵn đến t, fit preprocessing trên train, temporal split/rolling-origin, chạy future perturbation và đánh giá lại trên test theo thời gian đã khóa.

</details>

## Ghi nhớ khi áp dụng

- **Padding mask** chặn vị trí đệm làm key/value; nó không tự động zero output của query PAD.
- **Attention mask** quy định cặp query-key nào được phép; **causal mask** cấm query nhìn key tương lai.
- Encoder bidirectional thường không cần causal mask; decoder tự hồi quy cần causal mask và target shift-right.
- Cross-attention seq2seq thường dùng source key padding mask; causal restriction bổ sung tùy task streaming.
- PyTorch MultiheadAttention boolean mask dùng True là blocked; scaled_dot_product_attention boolean mask dùng True là allowed.
- **ignore_index chỉ mask loss**, không thay thế padding mask trong attention. Pooling cũng cần loại PAD.
- Causal mask không sửa leakage đã có trong feature engineering, normalization, temporal split hoặc graph construction.
- Dùng future perturbation, gradient test, mask unit tests và kiểm tra dữ liệu để xác nhận không nhìn tương lai.
- Chọn mask theo thông tin thực sự có sẵn ở inference; ghi rõ shape, polarity, target shift và state/padding policy trong cấu hình thí nghiệm.
