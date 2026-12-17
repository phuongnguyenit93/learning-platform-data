# Trực quan hóa attention cùng giới hạn khi dùng để giải thích mô hình

Trong **AI_DEEP_LEARNING**, chúng ta thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu qua thực nghiệm. Với Transformer, attention là cơ chế cho phép mỗi token tổng hợp thông tin từ các token khác. Ma trận attention thường được trực quan hóa bằng heatmap, biểu đồ kết nối hoặc overlay lên ảnh để quan sát cách mô hình phân bổ trọng số giữa các vị trí.

Attention visualization hữu ích để **kiểm tra hành vi nội bộ**, phát hiện mẫu bất thường, so sánh head/layer và hình thành giả thuyết về cách mô hình xử lý dữ liệu. Tuy nhiên, một vùng có attention weight cao không tự động chứng minh vùng đó là nguyên nhân khiến mô hình đưa ra dự đoán. Attention weights là hệ số trộn các value vectors; đóng góp cuối cùng còn phụ thuộc nội dung value, phép chiếu, residual connections, normalization, MLP và các tầng tiếp theo.

Vì vậy, cần phân biệt ba câu hỏi:

1. **Mô hình đang phân bổ attention ở đâu?** Có thể quan sát trực tiếp bằng ma trận attention.
2. **Thông tin nào đang ảnh hưởng đến biểu diễn hoặc dự đoán?** Cần xét value, các đường truyền qua nhiều tầng và những phép biến đổi tiếp theo.
3. **Nếu loại bỏ hoặc thay đổi thông tin đó, dự đoán có đổi không?** Cần kiểm tra bằng perturbation, ablation hoặc phương pháp đánh giá faithfulness.

**Nguyên tắc:** Dùng attention map như một tín hiệu chẩn đoán và giả thuyết giải thích. Muốn kết luận về mức độ ảnh hưởng đến dự đoán, hãy kiểm chứng bằng các phép thử độc lập và nêu rõ giới hạn của chúng.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích ma trận attention và ý nghĩa của query, key, value.
2. Đọc đúng trục của attention map trong self-attention và cross-attention.
3. Trích xuất attention weights từ PyTorch và trực quan hóa bằng heatmap.
4. Diễn giải attention trong văn bản, ảnh và chuỗi nhiều modality.
5. Phân biệt attention weights, value contributions, feature attribution và causal influence.
6. Hiểu giới hạn của attention rollout/attention flow khi tổng hợp nhiều tầng.
7. Thiết kế phép thử deletion, insertion, ablation và sanity check để đánh giá lời giải thích.
8. Báo cáo attention visualization một cách trung thực, tránh kết luận vượt quá bằng chứng.

## 1. Attention đang tính toán điều gì?

Trong scaled dot-product attention, đầu vào được chiếu thành ba ma trận:

- **Query (Q):** biểu diễn của vị trí đang cần tổng hợp thông tin.
- **Key (K):** biểu diễn dùng để đánh giá mức độ phù hợp của từng vị trí nguồn.
- **Value (V):** nội dung được trộn vào đầu ra.

Với một head:

\[
\operatorname{Attention}(Q,K,V)
=\operatorname{softmax}\left(
\frac{QK^\top}{\sqrt{d_k}}+M
\right)V.
\]

Trong đó:

- \(Q\in\mathbb{R}^{T_q\times d_k}\), \(K\in\mathbb{R}^{T_k\times d_k}\).
- \(V\in\mathbb{R}^{T_k\times d_v}\).
- \(d_k\) là chiều của key/query.
- \(M\) là mask cộng vào điểm attention; vị trí bị cấm thường nhận giá trị \(-\infty\).
- Softmax được tính theo trục key/source cho từng query.

Ma trận trọng số:

\[
A=\operatorname{softmax}\left(
\frac{QK^\top}{\sqrt{d_k}}+M
\right)
\in\mathbb{R}^{T_q\times T_k}.
\]

Đầu ra tại query \(i\):

\[
z_i=\sum_{j=1}^{T_k}A_{ij}v_j.
\]

Mỗi hàng \(A_{i,:}\) cho biết query ở vị trí \(i\) phân bổ trọng số lên các value ở vị trí nguồn nào. Nếu không có dropout sau softmax và mỗi query có ít nhất một key hợp lệ, tổng trọng số trên một hàng bằng 1.

### 1.1. Ví dụ nhỏ với ba token

Giả sử chuỗi gồm ba token: `["Tôi", "thích", "học"]`. Với một head, attention matrix có thể có dạng minh họa:

\[
A=
\begin{bmatrix}
0.70&0.20&0.10\\
0.15&0.65&0.20\\
0.10&0.25&0.65
\end{bmatrix}.
\]

Hàng thứ ba cho biết query tại token “học” phân bổ 10% lên token đầu, 25% lên token thứ hai và 65% lên chính vị trí thứ ba. Đây chỉ là ví dụ số để đọc ma trận, không phải kết quả của một mô hình đã huấn luyện.

### 1.2. Attention weight không phải xác suất token đúng

Attention weight là hệ số chuẩn hóa trong phép trộn value vectors. Một trọng số 0,8 không có nghĩa token đó có 80% khả năng là nguyên nhân của dự đoán, cũng không có nghĩa mô hình “hiểu” token đó với độ tin cậy 80%.

Trọng số phụ thuộc:

- Các query/key đã được học và phép chiếu trước attention.
- Những token có mặt trong context và mask.
- Các vị trí cạnh tranh trong cùng hàng softmax.
- Head, layer, input sample và trạng thái mô hình.

Nếu thêm hoặc bỏ token, toàn bộ phân phối softmax có thể thay đổi. Vì vậy, attention map là một phân phối tương đối trong context cụ thể, không phải thước đo tuyệt đối của tầm quan trọng.

## 2. Self-attention, cross-attention và multi-head

### 2.1. Self-attention

Trong self-attention, Q, K và V được tạo từ cùng một chuỗi biểu diễn đầu vào. Mỗi token có thể tổng hợp thông tin từ những token khác trong cùng chuỗi, trừ các vị trí bị mask.

Attention matrix có shape:

\[
A_{\text{self}}\in\mathbb{R}^{T\times T}.
\]

Hàng \(i\) là query token \(i\); cột \(j\) là key/value token \(j\). Đây là quy ước quan trọng khi đọc heatmap: trục dọc thường là query, trục ngang là key.

### 2.2. Cross-attention

Trong cross-attention, query đến từ một chuỗi và key/value đến từ một chuỗi khác. Ví dụ decoder trong encoder–decoder có thể dùng query của token đích để lấy thông tin từ các token nguồn.

\[
A_{\text{cross}}\in\mathbb{R}^{T_{\text{target}}\times T_{\text{source}}}.
\]

Vì hai trục có thể có độ dài khác nhau, không được tự động diễn giải một heatmap cross-attention như ma trận vuông self-attention.

### 2.3. Multi-head attention

Multi-head attention chạy nhiều phép attention với các phép chiếu riêng:

\[
\operatorname{head}_r
=\operatorname{Attention}(QW_r^Q,KW_r^K,VW_r^V).
\]

Các head được ghép lại rồi chiếu qua \(W^O\). Mỗi head có thể học một kiểu tương tác khác, nhưng không nên gán nhãn ngữ nghĩa cho head chỉ bằng cách nhìn một vài heatmap.

Với batch-first PyTorch MultiheadAttention, nếu yêu cầu trả trọng số riêng từng head thì tensor thường có shape:

\[
(B,\ H_{\text{heads}},\ T_q,\ T_k).
\]

Nếu lấy trung bình các head, chiều head biến mất. Việc trung bình giúp tạo một hình tổng quát, nhưng có thể che khuất sự khác biệt hoặc triệt tiêu các pattern đối lập giữa các head.

## 3. Cách đọc heatmap attention

Một heatmap tốt phải ghi rõ:

- **Query axis:** token/vị trí đang truy vấn.
- **Key axis:** token/vị trí được truy vấn.
- **Head và layer:** attention của head nào, layer nào, hoặc cách tổng hợp.
- **Mask:** vị trí nào không được phép tham gia.
- **Sample:** dữ liệu đầu vào và dự đoán tương ứng.
- **Chế độ mô hình:** train hay eval; có dropout hay không.

Không nên chỉ tô màu đậm rồi để người xem tự suy luận. Chú thích cần nêu đơn vị của mỗi trục, tokenization hoặc patch layout, và cách chọn head/layer.

### 3.1. Diễn giải màu sắc

Thông thường màu sáng/đậm thể hiện attention weight thấp/cao theo color scale. Cần có colorbar với phạm vi rõ ràng. Nếu mỗi heatmap tự động dùng min/max riêng, hai hình có thể trông giống nhau dù phân phối trọng số rất khác.

Khi so sánh nhiều head hoặc nhiều model:

- Dùng cùng thang màu nếu muốn so giá trị tuyệt đối.
- Ghi rõ nếu từng hình được chuẩn hóa riêng.
- Không so trực tiếp màu của các hình có scale khác nhau.
- Có thể hiển thị thêm số hoặc phân phối thống kê khi khác biệt nhỏ.

### 3.2. Chú ý trục query/key

Một lỗi phổ biến là đảo trục khi diễn giải. Với \(A_{ij}\), query \(i\) nhìn tới key \(j\). Nếu ma trận được vẽ với hàng là query và cột là key, hãy ghi rõ điều đó trên hình.

Trong causal self-attention, query ở bước \(t\) chỉ được nhìn các key ở bước \(0,\ldots,t\). Heatmap vì vậy thường có cấu trúc tam giác; vùng tương lai bị mask không phải vùng có attention bằng 0 do mô hình tự học, mà là vùng bị cấm bởi kiến trúc.

## 4. Trực quan hóa attention cho văn bản

Với văn bản, các trục thường là token positions. Quy trình:

1. Lấy đúng token IDs mà mô hình nhận.
2. Chuyển ID thành token string bằng tokenizer tương ứng.
3. Lấy attention từ layer/head cần phân tích.
4. Hiển thị query và key tokens trên hai trục.
5. Ghi rõ special tokens, padding và tokenization.

### 4.1. Subword tokenization

Một từ có thể được tách thành nhiều subword tokens. Ví dụ một từ hiếm có thể thành hai hoặc nhiều mảnh; attention map hoạt động trên các token thực tế, không tự động trên từ hoàn chỉnh.

Khi muốn hiển thị ở cấp từ:

- Gộp các subword theo word IDs nếu tokenizer cung cấp mapping đáng tin cậy.
- Ghi rõ phép gộp, ví dụ tổng, trung bình hoặc max.
- Không cộng trọng số một cách tùy tiện nếu cần bảo toàn cách diễn giải ma trận.
- Giữ special tokens như CLS/SEP/BOS/EOS riêng hoặc nêu rõ cách loại chúng.

Một từ có nhiều subword có thể nhận nhiều hàng/cột. Trung bình các ô thành một ô word-level là phép tổng hợp để trực quan hóa, không phải attention matrix gốc của mô hình.

### 4.2. Padding và special tokens

Token padding thường bị loại khỏi key positions bằng key padding mask. Nếu không lọc padding khi vẽ, hình có thể chứa các cột không mang nội dung. Special tokens có thể nhận attention đáng kể; không nên bỏ chúng mà không ghi chú vì chúng có thể tham gia tổng hợp biểu diễn.

### 4.3. Causal attention trong language model

Trong mô hình sinh tự hồi quy, token tại vị trí \(t\) không được nhìn token tương lai. Heatmap có dạng tam giác dưới nếu hàng là query và cột là key theo thứ tự tăng dần. Đây là kết quả của causal mask.

Nếu heatmap có trọng số ở phía tương lai, hãy kiểm tra:

- Có đang xem đúng self-attention và đúng chiều ma trận không?
- Có đang dùng causal mask trong lần forward không?
- Model có ở đúng chế độ decoder causal không?
- Có nhầm cross-attention với self-attention không?

## 5. Trực quan hóa attention cho ảnh và Vision Transformer

Vision Transformer thường chia ảnh thành patch, chuyển mỗi patch thành token và có thể thêm CLS token. Attention giữa các patch có thể được biểu diễn như ma trận \(N\times N\), với \(N\) là số patch tokens (có thể cộng thêm special tokens).

### 5.1. Attention từ CLS đến patch

Trong một số ViT có CLS token ở vị trí 0, hàng query CLS và các cột patch có thể được lấy bằng:

\[
a_{\text{CLS}\rightarrow\text{patch}}
=A_{0,1:}.
\]

Nếu patch grid có \(H_p\times W_p\), vector này có thể reshape thành heatmap patch:

\[
\mathbb{R}^{H_pW_p}\rightarrow
\mathbb{R}^{H_p\times W_p}.
\]

Sau đó nội suy lên kích thước ảnh gốc và overlay. Hình cho thấy CLS query phân bổ attention lên patch keys như thế nào ở layer/head đã chọn.

**Giới hạn:** Đây là attention từ CLS đến patch ở một lớp cụ thể. Nó không tự chứng minh rằng patch có màu đậm là bằng chứng nhân quả cho nhãn. Với mô hình không có CLS token, cần chọn query hoặc phép pooling phù hợp với kiến trúc.

### 5.2. Attention giữa các patch

Ma trận patch-to-patch cho biết mỗi patch query lấy thông tin từ các patch key nào. Có thể hiển thị:

- Một hàng để xem một patch query.
- Một cột để xem patch nào được nhiều query chú ý.
- Trung bình head hoặc từng head riêng.
- Một số layer đầu, giữa và cuối.

Không nên chỉ chọn head đẹp nhất sau khi xem kết quả rồi coi đó là đại diện cho toàn mô hình. Nếu chọn head theo một tiêu chí, hãy định nghĩa tiêu chí trước hoặc báo rõ đây là ví dụ minh họa được chọn sau quan sát.

### 5.3. Overlay lên ảnh gốc

Để overlay:

1. Reshape attention vector thành patch grid đúng thứ tự patch embedding.
2. Nội suy lên ảnh gốc.
3. Chuẩn hóa color scale và alpha blending.
4. Hiển thị ảnh gốc cạnh ảnh overlay.
5. Ghi patch size, layer, head và cách chọn query.

Nội suy chỉ làm bản đồ trông mịn hơn; nó không tăng độ phân giải thực của attention. Nếu patch size là 16×16, bản đồ gốc chỉ có một giá trị cho mỗi patch (trừ khi kiến trúc có token/feature map chi tiết hơn).

### 5.4. Ảnh có nhiều crop hoặc độ phân giải động

Nếu mô hình dùng crop, tiling, window attention hoặc patch merging, cần giữ mapping từ token về vùng ảnh gốc. Với kiến trúc phân cấp, số token và vị trí token có thể đổi theo layer; không được reshape mọi ma trận thành cùng một lưới nếu cấu trúc token đã thay đổi.

## 6. Trích xuất attention bằng PyTorch

PyTorch có lớp `nn.MultiheadAttention`, có thể trả attention weights khi gọi forward với `need_weights=True`. Đặt `average_attn_weights=False` để giữ riêng từng head.

### 6.1. Lấy attention weights từ MultiheadAttention

```python
import torch
from torch import nn

batch_size = 2
seq_len = 6
embed_dim = 32
num_heads = 4

x = torch.randn(batch_size, seq_len, embed_dim)
mha = nn.MultiheadAttention(
    embed_dim=embed_dim,
    num_heads=num_heads,
    batch_first=True,
)
mha.eval()

with torch.inference_mode():
    output, attention = mha(
        x, x, x,
        need_weights=True,
        average_attn_weights=False,
    )

print(output.shape)     # (2, 6, 32)
print(attention.shape)  # (2, 4, 6, 6)
```

Ở đây:

- `output` là biểu diễn sau attention và output projection.
- `attention[b,h,i,j]` là trọng số từ query \(i\) tới key \(j\), trong sample \(b\), head \(h\).
- `eval()` tắt dropout của module; `inference_mode()` tránh lưu graph gradient.

Với mô hình Transformer hoàn chỉnh, không phải mọi API đều trả attention weights mặc định. Có kiến trúc dùng scaled dot-product attention hoặc fused/Flash Attention để tăng tốc và tiết kiệm bộ nhớ; khi đó có thể cần cấu hình riêng hoặc instrument module để lấy ma trận, và việc xuất weights có thể làm tăng bộ nhớ/thời gian. Hãy kiểm tra đúng implementation thay vì giả định mọi model có cùng API.

### 6.2. Vẽ heatmap cho một sample và một head

```python
import matplotlib.pyplot as plt

# Lấy sample 0, head 0.
matrix = attention[0, 0].detach().cpu().numpy()

fig, ax = plt.subplots(figsize=(6, 5))
image = ax.imshow(
    matrix,
    cmap="viridis",
    vmin=0.0,
    vmax=1.0,
    interpolation="nearest",
)
ax.set_xlabel("Key position")
ax.set_ylabel("Query position")
ax.set_title("Self-attention: sample 0, head 0")
fig.colorbar(image, ax=ax, label="Attention weight")
fig.tight_layout()
plt.show()
```

Nếu dùng token strings, có thể đặt tick labels theo token. Với chuỗi dài, hiển thị quá nhiều nhãn sẽ khó đọc; hãy chọn vùng con có lý do và ghi rõ vị trí bị cắt.

### 6.3. Causal mask

Trong PyTorch `nn.MultiheadAttention`, boolean `attn_mask` có giá trị `True` tại những vị trí query-key bị cấm. Ví dụ tạo mask tam giác trên:

```python
import torch
from torch import nn

seq_len = 6
x = torch.randn(2, seq_len, 32)
mha = nn.MultiheadAttention(
    embed_dim=32,
    num_heads=4,
    batch_first=True,
)

# True có nghĩa là vị trí tương ứng bị mask.
causal_mask = torch.triu(
    torch.ones(seq_len, seq_len, dtype=torch.bool),
    diagonal=1,
)

with torch.inference_mode():
    output, attention = mha(
        x, x, x,
        attn_mask=causal_mask,
        need_weights=True,
        average_attn_weights=False,
    )

assert torch.allclose(
    attention.triu(diagonal=1),
    torch.zeros_like(attention.triu(diagonal=1)),
    atol=1e-6,
)
```

Mask có shape `(T,T)` và được áp dụng cho các batch/head. Với padding, `key_padding_mask` có shape `(B,T)` và boolean `True` chỉ vị trí key bị bỏ qua. Nếu dùng đồng thời nhiều mask, phải kiểm tra quy ước dtype/shape của phiên bản PyTorch và đảm bảo không tạo hàng query mà tất cả key đều bị mask.

### 6.4. Attention weights có thể làm thay đổi hiệu năng

Yêu cầu trả toàn bộ attention matrix có thể tốn bộ nhớ \(O(BHT_qT_k)\). Với chuỗi dài, tensor này lớn và có thể làm mất lợi thế của các kernel attention tối ưu. Vì vậy:

- Chỉ trích xuất một số sample, layer hoặc batch cần phân tích.
- Chạy ở chế độ eval khi mục tiêu là xem hành vi suy luận.
- Không bật lưu attention cho toàn bộ training run nếu không cần.
- Tách lượt profiling/visualization khỏi benchmark latency chính.

## 7. Nhiều layer: attention rollout và attention flow

Một heatmap ở một layer chỉ mô tả phép trộn ở layer đó. Trong Transformer nhiều tầng, token cuối đã trải qua nhiều lần attention, residual, normalization và MLP. Vì vậy, một cách trực quan hóa nhiều tầng là tổng hợp ma trận attention.

### 7.1. Attention rollout

Một xấp xỉ thường dùng:

1. Trung bình attention giữa các head trong mỗi layer.
2. Thêm ma trận đơn vị để mô phỏng đường residual.
3. Chuẩn hóa lại từng hàng.
4. Nhân các ma trận qua nhiều layer theo thứ tự lan truyền từ layer cuối về đầu vào.

Với \(A^{(l)}\) là attention matrix đã tổng hợp ở layer \(l\):

\[
\tilde A^{(l)}
=\operatorname{RowNorm}(A^{(l)}+I).
\]

Rollout qua \(L\) layer có thể viết theo quy ước query-row/key-column:

\[
R=\tilde A^{(L)}\tilde A^{(L-1)}
\cdots\tilde A^{(1)}.
\]

Hàng tương ứng token đầu ra cuối cùng của \(R\) xấp xỉ cách thông tin có thể đi ngược qua các vị trí token ở đầu vào.

### 7.2. Mã minh họa rollout

```python
import torch

def attention_rollout(attention_per_layer):
    """
    attention_per_layer: list các tensor (B, heads, N, N)
    Mỗi tensor là self-attention của một layer, cùng N token.
    """
    if not attention_per_layer:
        raise ValueError("Cần ít nhất một attention matrix")

    first = attention_per_layer[0]
    batch_size, _, num_tokens, key_tokens = first.shape
    if num_tokens != key_tokens:
        raise ValueError("Rollout minh họa yêu cầu self-attention vuông")

    identity = torch.eye(
        num_tokens, device=first.device, dtype=first.dtype
    ).unsqueeze(0).expand(batch_size, -1, -1)
    result = identity.clone()

    for weights in attention_per_layer:
        if weights.shape[0] != batch_size:
            raise ValueError("Batch size không đồng nhất")
        if weights.shape[-2:] != (num_tokens, num_tokens):
            raise ValueError("Các layer phải có cùng số token")

        averaged = weights.mean(dim=1)
        mixed = averaged + identity
        mixed = mixed / mixed.sum(dim=-1, keepdim=True).clamp_min(1e-12)
        result = mixed @ result

    return result
```

Ví dụ này là một **xấp xỉ để trực quan hóa**, không phải phép phân rã chính xác đóng góp của mô hình. Nó giả định các layer có cùng token count và dùng attention matrix vuông. Không áp dụng trực tiếp cho cross-attention, token merging, thay đổi resolution hoặc kiến trúc có đường truyền khác mà chưa điều chỉnh.

### 7.3. Giới hạn của rollout

- Cộng identity là cách xấp xỉ residual path; residual trong Transformer còn qua projection, normalization và các phép biến đổi khác.
- Trung bình head có thể làm mất sự khác nhau giữa các head.
- MLP, value vectors và output projections không được mô hình hóa đầy đủ bởi tích attention matrix.
- Thứ tự và cách chuẩn hóa ma trận ảnh hưởng kết quả.
- Một đường attention lớn không nhất thiết tương ứng với đóng góp lớn vào logit cuối.

Vì vậy, rollout có thể hữu ích để quan sát đường truyền thông tin gần đúng, nhưng không nên gọi là causal attribution nếu chưa có phép kiểm chứng bổ sung.

### 7.4. Attention flow

Attention flow mô hình hóa các token/layer như một mạng luồng có trọng số và ước lượng lượng luồng có thể đi từ token đầu vào tới biểu diễn đầu ra. Cách này cố gắng xét nhiều đường kết nối thay vì chỉ xem một ma trận riêng lẻ.

Attention flow cũng dựa trên giả định về cách kết hợp attention qua tầng. Nó không tự động giải quyết vai trò của value, MLP, residual scaling hoặc các phép biến đổi phi tuyến. Cần xem đây là một góc nhìn bổ sung, không phải phép đo nhân quả hoàn chỉnh.

## 8. Vì sao attention weight không tự động là lời giải thích?

Attention cho biết hệ số dùng để trộn value vectors. Nhưng hệ số đó không thể hiện đầy đủ đóng góp của token vào dự đoán.

### 8.1. Value vectors quyết định nội dung được trộn

Xét:

\[
z_i=\sum_j A_{ij}v_j.
\]

Giả sử hai value vectors bằng nhau: \(v_1=v_2\). Hai phân phối attention `[1,0]` và `[0,1]` đều tạo cùng context vector. Attention map thay đổi hoàn toàn nhưng đầu ra của phép trộn không đổi.

Ngược lại, nếu hai value vectors có độ lớn/hướng khác nhau, cùng một attention weight có thể tạo tác động khác nhau. Vì thế, chỉ nhìn \(A_{ij}\) mà không xét \(v_j\) và các phép chiếu sau đó sẽ không cho biết đầy đủ mức đóng góp.

### 8.2. Residual, MLP và các tầng sau

Một block Transformer thường kết hợp attention với residual connection, normalization và feed-forward network. Đầu ra cuối còn chịu ảnh hưởng của:

- Input/residual stream đi vòng qua attention.
- Output projection sau khi ghép heads.
- MLP hoặc feed-forward sublayer.
- Layer normalization và cách đặt normalization.
- Các attention/MLP block tiếp theo.
- Pooling, CLS token hoặc task-specific head.

Một token có attention thấp ở một head vẫn có thể ảnh hưởng tới dự đoán qua residual path, head khác hoặc tầng khác. Ngược lại, token nhận attention cao có thể đóng góp ít nếu value vector hoặc các phép biến đổi sau đó làm giảm ảnh hưởng.

### 8.3. Softmax tạo tính tương đối

Attention weights trong một hàng phụ thuộc tất cả key cạnh tranh. Nếu thêm một token mới, phân phối có thể thay đổi dù query và các key cũ không đổi. Do đó, weight cao có nghĩa là vị trí được ưu tiên tương đối trong context đã cho; không phải thước đo độc lập với những token còn lại.

### 8.4. Có thể có nhiều attention map khác nhau cho cùng hành vi

Các tham số chiếu Q/K/V và các value representations có thể phối hợp để tạo đầu ra tương tự với phân phối attention khác nhau. Do đó, một heatmap cụ thể không nhất thiết là cách duy nhất để mô tả hành vi của mô hình.

Các nghiên cứu về attention interpretability đã tranh luận về việc attention có thể được xem là explanation trong điều kiện nào. Một kết luận thận trọng là: **attention weights có thể hữu ích cho diễn giải, nhưng không phải bằng chứng đầy đủ về feature importance hay causal influence**.

## 9. Phân biệt attention visualization với feature attribution

| Phương pháp | Đo hoặc hiển thị điều gì? | Điểm mạnh | Giới hạn |
|---|---|---|---|
| Attention heatmap | Hệ số attention giữa query và key | Trực tiếp, dễ xem cấu trúc tương tác | Không bao quát đầy đủ value và các đường khác |
| Attention rollout | Xấp xỉ tổng hợp attention qua layer | Quan sát đường kết nối nhiều tầng | Dựa trên giả định về residual/head và phép nhân ma trận |
| Attention flow | Luồng qua mạng token-layer | Xét nhiều đường kết nối | Vẫn là xấp xỉ cấu trúc attention |
| Gradient × Input | Gradient đầu ra theo input nhân input | Phản ánh độ nhạy cục bộ có xét input | Có thể nhiễu, phụ thuộc điểm đánh giá |
| Integrated Gradients | Tích phân gradient từ baseline tới input | Có thuộc tính completeness dưới điều kiện nhất định | Phụ thuộc baseline và đường nội suy |
| Occlusion / deletion | Thay hoặc loại bỏ vùng/token rồi đo thay đổi dự đoán | Kiểm tra hành vi mô hình khi perturb input | Perturbation có thể tạo dữ liệu ngoài phân phối |
| SHAP | Phân bổ giá trị dự đoán theo định nghĩa game/coalition | Có khung attribution rõ ràng | Tính toán tốn kém và phụ thuộc cách định nghĩa feature/background |

Attention visualization trả lời câu hỏi “các vị trí tương tác thế nào trong phép attention?”. Feature attribution cố gắng trả lời “đầu vào nào đóng góp cho một đầu ra theo định nghĩa attribution cụ thể?”. Hai mục tiêu có liên quan nhưng không đồng nhất.

## 10. Đánh giá faithfulness của attention-based explanation

Một explanation được gọi là **faithful** khi nó phản ánh trung thực cách mô hình sử dụng thông tin theo một tiêu chí đánh giá xác định. Không có một metric đơn lẻ giải quyết mọi khía cạnh; nên kết hợp các phép thử.

### 10.1. Deletion test

1. Xếp hạng token/patch theo explanation score.
2. Loại bỏ hoặc thay thế dần các vị trí có score cao nhất.
3. Chạy lại mô hình và theo dõi logit/xác suất của lớp đang giải thích.
4. So với xóa vị trí ngẫu nhiên hoặc xóa vị trí score thấp.

Nếu loại bỏ các vị trí được cho là quan trọng làm dự đoán thay đổi mạnh hơn baseline, đó là bằng chứng hỗ trợ faithfulness theo phép thử này.

**Cảnh báo:** Xóa token/patch có thể tạo input ngoài phân phối. Với văn bản, xóa token làm câu mất ngữ pháp; với ảnh, vùng đen hoặc blur có thể là tín hiệu nhân tạo. Hãy thử nhiều baseline perturbation và ghi rõ cách thay thế.

### 10.2. Insertion test

Bắt đầu từ baseline ít thông tin, sau đó lần lượt đưa các token/patch được xếp hạng cao trở lại. Theo dõi tốc độ khôi phục score của lớp. Một explanation hữu ích có thể khôi phục dự đoán nhanh hơn baseline xếp hạng ngẫu nhiên hoặc score thấp.

Deletion và insertion đo hành vi dưới các perturbation cụ thể; chúng không chứng minh quan hệ nhân quả trong thế giới thực.

### 10.3. Comprehensiveness và sufficiency

- **Comprehensiveness:** mức dự đoán giảm khi bỏ phần được explanation chọn là quan trọng.
- **Sufficiency:** mức dự đoán được giữ lại khi chỉ giữ phần được explanation chọn.

Hai phép đo này bổ sung cho nhau. Một tập token nhỏ có thể đủ để giữ dự đoán (sufficiency cao), nhưng không nhất thiết bao quát mọi bằng chứng quan trọng; bỏ nó có thể làm dự đoán giảm (comprehensiveness cao).

### 10.4. Sanity checks

Một explanation tốt nên phản ánh mô hình đã học. Có thể:

- Randomize dần các tầng hoặc tham số và kiểm tra explanation có thay đổi.
- So explanation của checkpoint đã huấn luyện với model khởi tạo ngẫu nhiên.
- Thử thay nhãn/đầu ra mục tiêu và kiểm tra attribution có phản ứng phù hợp.
- So độ ổn định khi thay seed, crop, augmentation hoặc nhiễu nhỏ.

Nếu heatmap gần như không đổi sau khi randomize trọng số quan trọng, nó có thể đang phản ánh cấu trúc input hoặc prior của phương pháp nhiều hơn là tri thức mô hình đã học.

### 10.5. Plausibility và faithfulness là hai tiêu chí khác nhau

- **Plausibility:** explanation có hợp lý với con người hoặc chuyên gia domain không?
- **Faithfulness:** explanation có phản ánh hành vi thực tế của model theo phép thử đã chọn không?

Một heatmap có thể trông hợp lý nhưng không faithful; ngược lại, explanation faithful theo một metric có thể khó đọc hoặc không trùng với cách con người lý giải. Nếu dùng attention map để hỗ trợ chuyên gia, cần đánh giá cả hai khía cạnh và nêu rõ người đánh giá.

## 11. Thực hành phân tích một attention map

Giả sử một mô hình phân loại văn bản dự đoán một câu thuộc lớp “tích cực”. Ta muốn xem attention của một head ở layer giữa.

### 11.1. Quy trình phân tích

1. Lưu input gốc, token IDs, token strings và prediction.
2. Chạy model ở eval mode.
3. Trích attention weights từ đúng layer.
4. Vẽ heatmap có nhãn query/key.
5. Ghi nhận các token được chú ý nhiều, nhưng chỉ coi đây là giả thuyết.
6. Dùng deletion/insertion hoặc gradient attribution để kiểm tra các token đó.
7. So sánh với baseline và các sample khác.

### 11.2. Bảng ghi chép

| Thành phần | Cần ghi |
|---|---|
| Model | Kiến trúc, checkpoint, phiên bản |
| Input | Văn bản/ảnh và preprocessing |
| Output | Lớp, logit hoặc score được phân tích |
| Attention | Layer, head, self/cross, query/key axes |
| Mask | Padding, causal hoặc mask chuyên biệt |
| Visualization | Color scale, token mapping, cách gộp head |
| Validation | Deletion/insertion, random baseline, gradient comparison |
| Kết luận | Điều quan sát được và điều chưa thể kết luận |

### 11.3. Mẫu kết luận thận trọng

> Ở sample này, query của token cuối phân bổ attention tương đối cao lên hai token đứng trước trong head 2, layer 5. Đây là quan sát về phép trộn value tại block đó. Deletion test trên các token tương ứng làm logit lớp mục tiêu giảm nhiều hơn baseline ngẫu nhiên trong cấu hình perturbation đã mô tả. Kết quả hỗ trợ giả thuyết rằng các token này có ảnh hưởng đến dự đoán trong mô hình và protocol đang xét; nó chưa chứng minh quan hệ nhân quả ngoài dữ liệu hoặc khái quát cho mọi sample.

Tránh các kết luận như “mô hình dự đoán vì token X” chỉ dựa trên một heatmap.

## 12. Các lỗi thường gặp khi trực quan hóa

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Gọi attention weight là xác suất quan trọng | Diễn giải quá mức | Nêu đây là trọng số trộn value có điều kiện theo query |
| Đảo query/key axis | Gán sai hướng tương tác | Ghi rõ hàng=query, cột=key |
| Trung bình head mà không báo | Che mất khác biệt giữa head | Báo head riêng và phép tổng hợp |
| Chỉ chọn head có hình đẹp | Selection bias | Định nghĩa tiêu chí chọn hoặc báo đây là ví dụ minh họa |
| So heatmap có color scale khác | So sánh sai cường độ | Dùng cùng scale hoặc ghi chuẩn hóa riêng |
| Bỏ token đặc biệt không giải thích | Mất thông tin về cấu trúc | Ghi rõ CLS/SEP/padding được xử lý thế nào |
| Gộp subword thành word tùy tiện | Mất mapping gốc | Công bố quy tắc tổng hợp và giữ bản token-level |
| Nội suy patch map rồi coi là pixel-level | Tạo cảm giác chi tiết giả | Ghi patch resolution và phép nội suy |
| Xem một layer là toàn bộ mô hình | Bỏ qua residual/MLP/layer khác | So nhiều layer hoặc dùng phép thử bổ sung |
| Dùng attention rollout như causal attribution | Kết luận vượt quá giả định | Gọi là xấp xỉ connectivity và kiểm tra faithfulness |
| Bật attention weights khi benchmark chính | Tăng memory/latency | Đo hiệu năng riêng với cấu hình triển khai |
| Deletion bằng một giá trị bất thường | Perturbation OOD gây sai lệch | So nhiều baseline thay thế và random control |
| Chỉ báo một sample | Khái quát từ ví dụ đơn lẻ | Phân tích nhiều sample, nhóm đúng/sai và nhóm domain |

## 13. Quy trình báo cáo attention visualization

Một báo cáo có thể tái lập nên gồm:

1. **Mục tiêu:** đang khảo sát tương tác token, patch, head hay layer?
2. **Model:** checkpoint, kiến trúc, layer/head và phiên bản thư viện.
3. **Dữ liệu:** sample ID nội bộ, preprocessing, tokenizer/patch size.
4. **Mask:** causal, padding, cross-attention hoặc mask khác.
5. **Trích xuất:** API/hook và tensor shape.
6. **Hiển thị:** query/key axes, color scale, cách gộp head và cách overlay.
7. **Giả thuyết:** điều gì được quan sát từ heatmap.
8. **Kiểm chứng:** deletion/insertion, gradient attribution, ablation hoặc sanity check.
9. **Giới hạn:** perturbation, sample selection, tokenization, residual/value và phạm vi tổng quát.

Nếu báo cáo dùng nhiều mô hình, hãy giữ cùng protocol, cùng loại sample và cùng phép đo. Nếu kiến trúc có số token/head khác nhau, cần giải thích cách chuẩn hóa hoặc so sánh thay vì đặt các heatmap cạnh nhau rồi suy ra mô hình nào “chú ý tốt hơn”.

## 14. Bài tập tự luyện

**Câu 1 — Đọc ma trận.** Với ma trận attention 3×3, hàng thứ hai là `[0.1, 0.7, 0.2]`. Diễn giải hàng này nếu hàng là query và cột là key.

**Câu 2 — Shape.** Một MultiheadAttention batch-first có batch 4, 8 heads, query length 12 và key length 20. Nếu giữ weights riêng từng head, tensor attention có shape nào?

**Câu 3 — Self hay cross?** Một decoder có 15 target tokens và encoder có 30 source tokens. Cross-attention matrix có shape nào? Hàng và cột đại diện cho gì?

**Câu 4 — Causal mask.** Trong decoder causal, vì sao các ô phía trên đường chéo của heatmap bị bằng 0? Có thể kết luận mô hình tự học rằng tương lai không quan trọng không?

**Câu 5 — Vision Transformer.** Một ảnh 224×224 được chia patch 16×16, có một CLS token. Có bao nhiêu patch token? Nếu lấy attention từ CLS tới patch, vector có bao nhiêu phần tử và reshape thành grid nào?

**Câu 6 — Value vectors.** Nếu hai value vectors bằng nhau, vì sao hai phân phối attention khác nhau vẫn có thể tạo cùng context vector?

**Câu 7 — Rollout.** Nêu hai giả định/xấp xỉ của attention rollout và ít nhất một lý do khiến rollout không phải causal attribution chính xác.

**Câu 8 — Faithfulness.** Mô tả deletion test và một nguy cơ khi xóa token/patch khỏi input.

**Câu 9 — Plausibility và faithfulness.** Một heatmap trùng với vùng mà chuyên gia cho là quan trọng, nhưng randomize model weights mà heatmap gần như không đổi. Nên kết luận điều gì?

**Câu 10 — Báo cáo.** Liệt kê ít nhất sáu thông tin cần ghi để một attention visualization có thể được diễn giải và tái lập.

### Đáp án tự đối chiếu

1. Query ở hàng thứ hai phân bổ 10% trọng số lên key 1, 70% lên key 2 và 20% lên key 3. Đây là hệ số trộn value trong hàng đó.
2. `(4, 8, 12, 20)` tương ứng `(B, heads, target/query length, source/key length)`.
3. `(15, 30)`. Hàng là target queries của decoder; cột là source keys/values của encoder.
4. Causal mask đặt các vị trí tương lai thành vị trí bị cấm trước softmax. Không; đây là ràng buộc kiến trúc, không phải lựa chọn tự học của mô hình.
5. Mỗi chiều có \(224/16=14\) patch, nên có \(14^2=196\) patch tokens. Có CLS nên tổng 197 tokens. Attention CLS-to-patch có 196 phần tử, reshape thành grid 14×14.
6. Context là tổng có trọng số của value vectors. Nếu hai value giống nhau, chuyển trọng số giữa chúng không làm đổi tổng đó.
7. Rollout thường trung bình heads, thêm identity để xấp xỉ residual và nhân ma trận qua layer. Nó bỏ qua đầy đủ value, output projection, MLP và các phi tuyến; do đó không phải attribution nhân quả chính xác.
8. Xếp hạng token/patch theo score, xóa dần phần được xếp hạng cao và đo thay đổi logit. Xóa có thể tạo câu/ảnh ngoài phân phối hoặc tạo artifact, nên cần baseline perturbation và random control.
9. Heatmap có plausibility với chuyên gia nhưng sanity check cho thấy nó không nhạy với trọng số đã học; chưa đủ bằng chứng về faithfulness. Cần kiểm tra lại phương pháp, thử attribution khác và perturbation có kiểm soát.
10. Có thể kể: model/checkpoint/version; sample/input/preprocessing; output mục tiêu; layer/head; self/cross-attention; query/key axes; mask; tokenization/patch size; color scale; cách tổng hợp; phép kiểm chứng; giới hạn.

## Ghi nhớ

- Attention matrix \(A\) là phân phối trọng số từ query tới key/value; hàng thường tương ứng query, cột tương ứng key.
- Self-attention dùng cùng chuỗi cho Q/K/V; cross-attention dùng query và source riêng; multi-head tạo nhiều ma trận khác nhau.
- Heatmap cho biết cách mô hình trộn value trong một head/layer/context cụ thể, không phải xác suất token là nguyên nhân của dự đoán.
- Với ViT, CLS-to-patch attention có thể reshape thành patch grid; nội suy chỉ làm mịn hình, không tăng độ phân giải gốc.
- Attention rollout/flow tổng hợp kết nối qua nhiều layer nhưng dựa trên giả định và bỏ qua nhiều phép biến đổi khác.
- Phải phân biệt attention visualization với feature attribution, deletion/occlusion và causal intervention.
- Đánh giá explanation bằng deletion/insertion, comprehensiveness/sufficiency, randomization sanity checks và độ ổn định.
- **Plausibility** với con người khác **faithfulness** với hành vi mô hình; cần kiểm tra và báo cáo cả hai khi phù hợp.
- Một kết luận tốt nêu rõ điều quan sát được, phép kiểm chứng đã làm và giới hạn còn lại.

Trực quan hóa attention giúp quan sát cách Transformer phân bổ thông tin giữa các vị trí, nhưng một heatmap đơn lẻ không giải thích đầy đủ dự đoán. Khi kết hợp attention map với phân tích value, nhiều layer, perturbation và sanity checks, chúng ta có thể xây dựng một đánh giá thận trọng và có thể tái lập hơn về hành vi của mô hình trong **AI_DEEP_LEARNING**.
