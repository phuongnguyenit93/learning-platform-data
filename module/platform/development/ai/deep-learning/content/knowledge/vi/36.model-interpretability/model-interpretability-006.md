# Sử dụng attention visualization với thận trọng về diễn giải nhân quả

> **Học phần:** AI_DEEP_LEARNING  
> **Chương:** Giải thích mô hình  
> **Phạm vi:** Thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; bài học tập trung vào cách trực quan hóa attention và đánh giá đúng giới hạn của các diễn giải rút ra từ attention.

Attention visualization biến các trọng số attention bên trong Transformer thành heatmap, bản đồ trên ảnh hoặc đồ thị liên kết giữa các token. Những hình ảnh này giúp quan sát mô hình đang phân phối trọng số giữa các vị trí đầu vào trong một lớp và một head cụ thể. Chúng hữu ích để kiểm tra luồng thông tin, phát hiện hành vi bất thường và hình thành giả thuyết về cách mô hình xử lý dữ liệu.

Tuy nhiên, một vùng sáng trên heatmap không tự động có nghĩa vùng đó là nguyên nhân khiến mô hình đưa ra dự đoán. Attention weights là một phần của phép tính trộn value vectors; đầu ra cuối còn phụ thuộc vào embedding, value vectors, output projection, residual connections, normalization, MLP và các lớp phía sau. Nhiều cấu hình attention khác nhau có thể tạo ra dự đoán tương tự. Vì vậy, attention visualization là công cụ quan sát nội bộ, không phải bằng chứng nhân quả độc lập.

Bài học đi từ công thức scaled dot-product attention đến cách lấy trọng số theo head bằng PyTorch, cách đọc attention map cho văn bản và Vision Transformer, attention rollout, gradient-weighted attention và các kiểm tra faithfulness. Người học sẽ phân biệt attention weight, feature attribution và causal intervention; đồng thời xây dựng protocol để tránh diễn giải quá mức.

Sau bài này, người học có thể:

1. Giải thích Query, Key, Value và scaled dot-product attention.
2. Đọc đúng trục query/key, head, layer, mask và token position trong attention map.
3. Lấy attention weights theo từng head từ PyTorch MultiheadAttention.
4. Trực quan hóa self-attention cho văn bản và ảnh.
5. Tính attention rollout và nêu rõ các giả định xấp xỉ.
6. Phân biệt attention visualization với gradient attribution và feature importance.
7. Thiết kế intervention để kiểm tra ảnh hưởng của một head, token hoặc attention edge.
8. Đánh giá faithfulness, stability và human plausibility bằng các phép kiểm tra phù hợp.
9. Trình bày kết quả mà không suy diễn quan hệ nhân quả từ heatmap đơn lẻ.

## 1. Attention trong Transformer

### 1.1. Query, Key và Value

Với chuỗi biểu diễn đầu vào \(X\), một lớp attention tạo ba phép chiếu:

\[
Q=XW_Q,\qquad K=XW_K,\qquad V=XW_V.
\]

- Query biểu diễn thông tin mà vị trí hiện tại đang tìm kiếm.
- Key biểu diễn thông tin dùng để so khớp với query.
- Value chứa nội dung được trộn vào biểu diễn đầu ra.

Scaled dot-product attention:

\[
\operatorname{Attention}(Q,K,V)
=\operatorname{softmax}\left(
\frac{QK^\top}{\sqrt{d_k}}+M
\right)V,
\]

trong đó \(d_k\) là chiều của key và \(M\) là attention mask nếu có; mask cộng thường gán giá trị rất âm (chẳng hạn âm vô cùng) cho vị trí bị chặn. Softmax được tính trên chiều key cho từng query, nên trước attention dropout, mỗi hàng của attention matrix là một phân phối trọng số có tổng bằng 1 trên các key được phép nhìn thấy. Trong training mode, dropout trên attention có thể làm các trọng số sau dropout không còn tổng bằng 1; ví dụ trực quan hóa bên dưới dùng eval mode.

### 1.2. Attention matrix

Với chuỗi có \(N\) token, self-attention tạo ma trận:

\[
A\in\mathbb R^{N\times N}.
\]

Phần tử \(A_{ij}\) là trọng số mà query tại vị trí \(i\) gán cho key tại vị trí \(j\). Theo quy ước này:

- Hàng là query token.
- Cột là key token.
- Một hàng cho biết query đó phân phối trọng số lên các vị trí nguồn nào.

Khi trực quan hóa, cần ghi rõ quy ước trục. Một số thư viện hoặc bài báo có thể đảo trục khi vẽ.

### 1.3. Multi-head attention

Multi-head attention chạy nhiều phép attention song song:

\[
\operatorname{head}_h=
\operatorname{Attention}(Q_h,K_h,V_h),
\]

\[
\operatorname{MHA}(X)=
\operatorname{Concat}(\operatorname{head}_1,\ldots,
\operatorname{head}_H)W_O.
\]

Mỗi head có thể học một kiểu tương tác khác nhau. Tuy nhiên, không nên mặc định một head tương ứng với một khái niệm ngôn ngữ hoặc vùng ngữ nghĩa cố định. Vai trò của head phụ thuộc dữ liệu, layer, nhiệm vụ và các head còn lại.

### 1.4. Attention weights không phải toàn bộ phép tính

Attention matrix chỉ là trọng số trộn value vectors. Đầu ra của một head còn phụ thuộc:

- Nội dung và hướng của các value vectors.
- Output projection.
- Residual path.
- Layer normalization.
- Feed-forward network.
- Các lớp tiếp theo và cách chúng kết hợp thông tin.

Hai token có attention weight tương tự nhưng value vectors khác nhau có thể đóng góp rất khác nhau vào biểu diễn. Ngược lại, một token có attention weight nhỏ vẫn có thể ảnh hưởng đáng kể nếu value vector hoặc các đường xử lý khác có tác động lớn.

## 2. Attention visualization biểu diễn điều gì?

### 2.1. Heatmap theo query và key

Một heatmap self-attention thường có:

- Trục dọc: query positions.
- Trục ngang: key positions.
- Màu sắc: attention weight.

Mỗi hàng được chuẩn hóa riêng. Vì vậy, màu đậm ở một ô có nghĩa query đó dành tỷ trọng attention tương đối lớn cho key tương ứng trong head/layer đang xem. Nó không trực tiếp biểu thị mức đóng góp tuyệt đối vào logit dự đoán.

### 2.2. Một hàng khác với một cột

Đọc một hàng trả lời câu hỏi: query token này đang phân phối attention đến những key nào? Đọc một cột trả lời câu hỏi: những query nào đang phân phối attention đến key token này? Hai cách đọc mô tả hai hướng khác nhau của ma trận.

### 2.3. Attention mask

Mask loại bỏ các liên kết không được phép. Ví dụ:

- Causal mask trong decoder-only Transformer ngăn token hiện tại nhìn thấy token tương lai.
- Padding mask ngăn attention vào vị trí padding.
- Task-specific mask giới hạn tương tác theo cấu trúc.

Các vị trí bị mask không nên được diễn giải như thể mô hình đã xem xét và chủ động bỏ qua chúng. Chúng không thuộc tập lựa chọn hợp lệ của phép attention.

### 2.4. Softmax và tính tương đối

Attention weights là phân phối chuẩn hóa. Nếu một key tăng tỷ trọng, tỷ trọng của các key khác trong cùng hàng phải giảm tương đối. Do đó, attention weight phụ thuộc vào các key cùng xuất hiện trong context. Không thể diễn giải một giá trị riêng lẻ như thước đo độc lập, bất biến về tầm quan trọng.

### 2.5. Layer và head

Một Transformer có nhiều layer và mỗi layer có nhiều head. Một heatmap đơn lẻ chỉ mô tả một lát cắt của mô hình. Khi báo cáo, ghi:

- Model/checkpoint.
- Layer index.
- Head index hoặc cách gộp head.
- Query/key token mapping.
- Mask và preprocessing.
- Input sample và target output nếu có.

Không chọn một head có hình ảnh hấp dẫn rồi khái quát thành hành vi của toàn mô hình.

## 3. Các loại attention map theo kiến trúc

### 3.1. Encoder self-attention cho văn bản

Trong encoder hai chiều, một token có thể attention đến các token ở cả bên trái và bên phải, trừ các vị trí bị mask. Heatmap có thể cho thấy tương tác giữa từ, subword hoặc special tokens.

Tokenizer thường chia một từ thành nhiều subword. Trước khi gắn heatmap về từ gốc, cần lưu offset mapping và quy tắc gộp subword. Nếu không, nhãn từ hiển thị có thể không khớp với vị trí thực tế trong attention matrix.

### 3.2. Causal self-attention cho decoder

Trong decoder autoregressive, attention matrix có cấu trúc tam giác: query ở vị trí \(i\) chỉ nhìn thấy key ở vị trí \(j\leq i\), tùy quy ước indexing và mask. Vùng phía trên đường chéo thường bị mask.

Attention của token cuối chỉ mô tả cách token cuối truy cập context trong layer đó. Nó không chứng minh các token được chú ý là nguyên nhân duy nhất tạo ra token tiếp theo.

### 3.3. Cross-attention

Trong encoder-decoder hoặc multimodal model, query và key có thể đến từ hai chuỗi khác nhau. Ví dụ:

- Decoder token truy vấn encoder tokens.
- Text query truy vấn image patches.
- Audio frame truy vấn text tokens.

Ma trận cross-attention có shape \(N_q\times N_k\), trong đó số query và key có thể khác nhau. Khi vẽ, cần ghi rõ chuỗi nào nằm trên mỗi trục.

### 3.4. Vision Transformer

Vision Transformer (ViT) chia ảnh thành patch tokens, thường thêm một class token (CLS). Attention từ CLS đến patch tokens có thể được reshape về lưới patch để tạo heatmap trên ảnh.

Ví dụ với patch size \(P\), ảnh có chiều cao \(H\), chiều rộng \(W\), số patch thường là:

\[
N_p=\frac{H}{P}\frac{W}{P},
\]

nếu hai kích thước chia hết cho P và không có padding đặc biệt. Heatmap patch có thể nội suy lên kích thước ảnh để hiển thị, nhưng nội suy không tạo ra độ phân giải giải thích cao hơn độ phân giải patch gốc.

### 3.5. Audio và time series

Với audio spectrogram hoặc chuỗi thời gian, query/key positions có thể tương ứng với frame, cửa sổ thời gian hoặc patch thời gian-tần số. Cần ghi rõ:

- Frame duration và hop length.
- Cách chia patch.
- Trục thời gian và tần số.
- Mask cho padding hoặc vùng tương lai.
- Cách ánh xạ attention token về thời gian thực.

Một vùng attention nổi bật trên spectrogram không đồng nghĩa vùng đó là tín hiệu âm học duy nhất quyết định nhãn.

### 3.6. Graph Transformer

Với graph attention, token có thể là node hoặc edge. Attention mask có thể giới hạn tương tác ở hàng xóm hoặc cho phép global attention. Khi vẽ lên graph, phải phân biệt:

- Attention weight giữa hai node.
- Edge có tồn tại trong graph gốc hay được phép bởi mask.
- Hướng của cạnh.
- Head/layer được quan sát.

Attention weight cao giữa hai node không chứng minh cạnh đó có quan hệ nhân quả trong hệ thống thực.

## 4. Đọc heatmap một cách có kiểm soát

### 4.1. Chuẩn hóa màu

Heatmap có thể được scale riêng theo từng head, từng layer hoặc toàn mô hình. Scale riêng làm nổi tương phản trong mỗi map nhưng khiến màu giữa các map không so sánh trực tiếp. Scale chung giữ khả năng so sánh cường độ nhưng có thể làm một số map trông gần như đồng nhất.

Luôn ghi colorbar và normalization policy. Không so sánh hai heatmap chỉ bằng màu nếu mỗi hình dùng một thang đo khác nhau.

### 4.2. Head averaging

Trung bình attention weights qua các head:

\[
\bar A=\frac1H\sum_{h=1}^{H}A^{(h)}
\]

có thể tạo hình tổng quan gọn hơn. Nhưng trung bình có thể che giấu các head có hành vi khác nhau hoặc các pattern trái ngược. Nên giữ cả per-head maps khi phân tích chi tiết.

### 4.3. Layer averaging

Trung bình qua layer cũng có thể che mất sự thay đổi theo độ sâu. Các layer đầu có thể xử lý tương tác cục bộ, layer sâu hơn có thể tổng hợp ngữ cảnh; đây chỉ là khả năng cần kiểm tra, không phải quy luật chung.

### 4.4. Chọn query position

Heatmap toàn ma trận trả lời câu hỏi rộng nhưng khó đọc. Có thể chọn:

- CLS query trong ViT.
- Token dự đoán cuối cùng trong decoder.
- Token tương ứng với một thực thể hoặc từ cần phân tích.
- Một frame/cửa sổ thời gian cụ thể.

Phải nêu rõ query được chọn theo tiêu chí nào. Chọn query sau khi đã thấy hình có thể tạo selection bias.

### 4.5. Special tokens và padding

Các token như CLS, SEP, BOS, EOS hoặc padding có thể chiếm vị trí đáng kể. Cần quyết định có hiển thị chúng hay không và giải thích quy tắc. Không xóa cột/row rồi chuẩn hóa lại mà không nói rõ vì điều đó thay đổi phân phối đang được hiển thị.

## 5. PyTorch: lấy attention weights theo từng head

### 5.1. MultiheadAttention với need_weights

PyTorch MultiheadAttention có thể trả attention weights khi bật need_weights. Với average_attn_weights=False, trọng số được giữ riêng cho từng head. Ví dụ sau dùng batch_first=True:

~~~python
import torch
from torch import nn

class InspectableEncoderBlock(nn.Module):
    def __init__(self, embed_dim, num_heads, dropout=0.0):
        super().__init__()
        self.attn = nn.MultiheadAttention(
            embed_dim=embed_dim,
            num_heads=num_heads,
            dropout=dropout,
            batch_first=True,
        )
        self.norm1 = nn.LayerNorm(embed_dim)
        self.ffn = nn.Sequential(
            nn.Linear(embed_dim, 4 * embed_dim),
            nn.GELU(),
            nn.Linear(4 * embed_dim, embed_dim),
        )
        self.norm2 = nn.LayerNorm(embed_dim)

    def forward(self, x, key_padding_mask=None, attn_mask=None):
        attn_output, attention_weights = self.attn(
            x, x, x,
            key_padding_mask=key_padding_mask,
            attn_mask=attn_mask,
            need_weights=True,
            average_attn_weights=False,
        )
        x = self.norm1(x + attn_output)
        x = self.norm2(x + self.ffn(x))
        return x, attention_weights
~~~

Với batch_first=True, đầu vào có shape [batch, sequence, embedding]. Attention weights thường có shape [batch, heads, target_length, source_length]. Trong self-attention, target_length và source_length bằng nhau; trong cross-attention, chúng có thể khác nhau.

### 5.2. Lấy map trong inference

~~~python
model = InspectableEncoderBlock(
    embed_dim=128,
    num_heads=4,
    dropout=0.1,
)
model.eval()

tokens = torch.randn(1, 12, 128)
with torch.no_grad():
    encoded, attention = model(tokens)

print(encoded.shape)
print(attention.shape)
~~~

Khi model ở eval mode, dropout của attention bị tắt. Nếu cần quan sát hành vi training-time có dropout, phải mô tả riêng vì các trọng số và output có thể thay đổi theo mask ngẫu nhiên. Không trộn attention maps từ train mode và eval mode trong cùng một so sánh mà không nêu rõ.

### 5.3. Causal mask

Với decoder causal, có thể tạo boolean mask để chặn key ở tương lai:

~~~python
sequence_length = tokens.shape[1]
causal_mask = torch.triu(
    torch.ones(
        sequence_length,
        sequence_length,
        dtype=torch.bool,
    ),
    diagonal=1,
)

with torch.no_grad():
    encoded, causal_attention = model(
        tokens,
        attn_mask=causal_mask,
    )
~~~

Trong MultiheadAttention, boolean True ở attn_mask biểu thị vị trí bị chặn. Kiểm tra semantics của API và phiên bản thư viện khi chuyển giữa các implementation khác nhau.

### 5.4. Vẽ một head

~~~python
import matplotlib.pyplot as plt

def plot_attention_head(
    attention_weights,
    batch_index=0,
    head_index=0,
    query_labels=None,
    key_labels=None,
):
    matrix = attention_weights[
        batch_index, head_index
    ].detach().cpu().numpy()

    fig, ax = plt.subplots(figsize=(7, 6))
    image = ax.imshow(
        matrix,
        interpolation="nearest",
        aspect="auto",
    )
    ax.set_xlabel("Key position")
    ax.set_ylabel("Query position")
    if key_labels is not None:
        ax.set_xticks(range(len(key_labels)))
        ax.set_xticklabels(key_labels, rotation=90)
    if query_labels is not None:
        ax.set_yticks(range(len(query_labels)))
        ax.set_yticklabels(query_labels)
    fig.colorbar(image, ax=ax, label="Attention weight")
    fig.tight_layout()
    return fig, ax
~~~

Nếu labels là subword tokens, hãy dùng đúng thứ tự token của model. Với chuỗi dài, hiển thị toàn bộ labels có thể khó đọc; có thể zoom vào một vùng nhưng cần ghi rõ chỉ số query/key.

## 6. Trực quan hóa attention trên ảnh

### 6.1. Từ CLS đến patch tokens

Giả sử attention weights của một ViT layer có shape [B, heads, N, N], token 0 là CLS và các token còn lại là patch. Một cách đơn giản là lấy hàng CLS rồi trung bình head:

\[
m_j=\frac1H\sum_{h=1}^{H}A^{(h)}_{\mathrm{CLS},j}.
\]

Bỏ phần tử CLS nếu chỉ muốn hiển thị patch weights. Kết quả có \(N_p\) giá trị tương ứng patch positions.

### 6.2. Reshape thành patch grid

~~~python
def cls_to_patch_grid(attention_weights, grid_height, grid_width):
    # attention_weights: [batch, heads, tokens, tokens]
    cls_to_tokens = attention_weights[:, :, 0, :]
    patch_weights = cls_to_tokens[:, :, 1:]
    patch_weights = patch_weights.mean(dim=1)

    expected_patches = grid_height * grid_width
    if patch_weights.shape[-1] != expected_patches:
        raise ValueError("patch count does not match grid dimensions")

    return patch_weights.reshape(
        patch_weights.shape[0],
        grid_height,
        grid_width,
    )
~~~

Đoạn code giả định chỉ có một CLS token ở vị trí 0 và không có distillation token hoặc special tokens khác chen giữa CLS và patch tokens. Nếu kiến trúc khác, phải dùng đúng patch-token indices.

### 6.3. Overlay lên ảnh

~~~python
import torch.nn.functional as F
import matplotlib.pyplot as plt

def overlay_patch_attention(image_tensor, patch_grid, alpha=0.45):
    # image_tensor: [3, H, W], giá trị đã được đưa về [0, 1]
    # patch_grid: [grid_h, grid_w]
    height, width = image_tensor.shape[-2:]
    heatmap = F.interpolate(
        patch_grid[None, None],
        size=(height, width),
        mode="bilinear",
        align_corners=False,
    )[0, 0]
    heatmap = heatmap / heatmap.max().clamp_min(1e-8)

    image = image_tensor.detach().cpu().permute(1, 2, 0).numpy()
    heat = heatmap.detach().cpu().numpy()

    fig, ax = plt.subplots(figsize=(7, 7))
    ax.imshow(image)
    overlay = ax.imshow(
        heat,
        cmap="jet",
        alpha=alpha,
        vmin=0.0,
        vmax=1.0,
    )
    fig.colorbar(overlay, ax=ax, label="Relative attention")
    ax.axis("off")
    fig.tight_layout()
    return fig, ax
~~~

Overlay này là bản đồ attention tương đối đã nội suy. Nó không phải segmentation mask, xác suất pixel thuộc lớp hoặc bằng chứng vùng ảnh đó gây ra dự đoán. Nếu ảnh được normalize theo mean/std, phải inverse-normalize trước khi hiển thị.

## 7. Attention rollout

### 7.1. Động cơ

Một token ở layer sâu có thể nhận thông tin gián tiếp qua nhiều layer. Chỉ xem attention matrix ở layer cuối không thể hiện đầy đủ đường truyền nhiều bước. Attention rollout xấp xỉ sự lan truyền thông tin bằng cách kết hợp attention matrices qua các layer.

### 7.2. Thêm residual connection

Một phép xấp xỉ thường dùng là trung bình attention qua head, cộng identity để mô phỏng residual path, rồi chuẩn hóa lại theo hàng:

\[
\tilde A_l=
\operatorname{RowNorm}\left(
\frac1H\sum_h A_l^{(h)}+I
\right).
\]

Sau đó nhân các ma trận theo thứ tự layer để xấp xỉ đường truyền từ layer đầu đến layer cuối. Với quy ước hàng là query và cột là nguồn key, cập nhật từ layer nông đến layer sâu bằng:

\[
R_l=\tilde A_l R_{l-1},\qquad R_0=I.
\]

Hàng CLS của ma trận cuối có thể được dùng để xem các token đầu vào nào có đường truyền attention tổng hợp đến CLS cuối.

### 7.3. PyTorch: rollout

~~~python
def attention_rollout(attention_by_layer):
    if not attention_by_layer:
        raise ValueError("attention_by_layer must not be empty")

    batch_size, _, token_count, source_count = (
        attention_by_layer[0].shape
    )
    if token_count != source_count:
        raise ValueError("rollout requires square self-attention matrices")

    device = attention_by_layer[0].device
    identity = torch.eye(
        token_count,
        device=device,
        dtype=attention_by_layer[0].dtype,
    ).unsqueeze(0).expand(batch_size, -1, -1)
    joint = identity

    for attention in attention_by_layer:
        if attention.shape[0] != batch_size:
            raise ValueError("batch sizes must match across layers")
        if attention.shape[-2:] != (token_count, token_count):
            raise ValueError("all attention matrices must share token shape")

        mean_attention = attention.mean(dim=1)
        augmented = mean_attention + identity
        augmented = augmented / augmented.sum(
            dim=-1, keepdim=True
        ).clamp_min(1e-12)
        joint = augmented @ joint

    return joint
~~~

Đầu vào là list attention tensors theo thứ tự layer nông đến sâu; mỗi tensor có shape [B, heads, tokens, tokens]. Với CLS ở vị trí 0, có thể lấy rollout[:, 0, 1:] rồi reshape về patch grid.

### 7.4. Các giả định và giới hạn

Attention rollout là phép xấp xỉ:

- Gộp head bằng trung bình, có thể che giấu head specialization.
- Cộng identity để mô phỏng residual nhưng không tái tạo chính xác residual scaling và LayerNorm.
- Không mô hình hóa đầy đủ value vectors, output projection, MLP hoặc nonlinearities.
- Không thể hiện mọi đường truyền qua skip connections ngoài attention.
- Nhạy với cách chọn layer, mask và token indices.

Do đó, rollout hữu ích để tạo một bản đồ tổng hợp, nhưng không phải attribution chính xác hay causal explanation.

## 8. Attention flow và các biến thể

### 8.1. Attention flow

Attention flow mô hình hóa token/layer như các nút trong đồ thị có hướng; attention weights tạo trọng số cạnh giữa các lớp hoặc vị trí. Có thể tìm luồng tổng hợp từ input tokens đến output token. Kết quả phụ thuộc cách dựng graph, xử lý residual và chuẩn hóa.

### 8.2. Head selection

Có thể chọn head dựa trên tiêu chí định trước, chẳng hạn entropy thấp, pattern cục bộ hoặc tác động khi ablate. Nếu chọn head sau khi quan sát hàng trăm heatmaps rồi chỉ báo head đẹp nhất, cần công bố quy trình chọn và tránh khái quát quá mức.

### 8.3. Attention entropy

Entropy của hàng attention:

\[
H(A_i)=-\sum_j A_{ij}\log A_{ij}.
\]

Entropy thấp cho thấy phân phối tập trung vào ít key; entropy cao cho thấy phân phối trải rộng hơn. Entropy không nói trực tiếp head đó hữu ích hay quan trọng cho output.

### 8.4. Sparse hoặc top-k attention

Có thể hiển thị top-k keys để giảm rối mắt. Nhưng việc cắt bỏ phần còn lại là thao tác trực quan hóa; tổng trọng số của phần hiển thị có thể nhỏ hơn 1. Hãy ghi rõ top-k và tổng mass được giữ lại.

## 9. Gradient-weighted attention

### 9.1. Vì sao thêm gradient?

Raw attention weights không cho biết trực tiếp output target nhạy với từng trọng số attention đến đâu. Gradient của một target score theo attention weights có thể bổ sung thông tin về độ nhạy cục bộ.

Một phép tổng hợp minh họa:

\[
S_{ij}=
A_{ij}\frac{\partial f_y(x)}{\partial A_{ij}},
\]

trong đó \(f_y(x)\) là logit của lớp/target được chọn. Có thể lấy positive part hoặc giữ dấu để phân biệt tác động tăng/giảm; quy tắc phải được công bố.

### 9.2. Ví dụ tính gradient theo attention

~~~python
def attention_times_gradient(target_score, attention_weights):
    gradients, = torch.autograd.grad(
        target_score.sum(),
        attention_weights,
        retain_graph=True,
        create_graph=False,
    )
    return attention_weights * gradients
~~~

Để dùng hàm, attention_weights phải là tensor được giữ trong computation graph và target_score phải được tính từ output phụ thuộc tensor đó. Nếu model chạy trong torch.no_grad(), gradient không thể được tính.

### 9.3. Giới hạn của gradient-weighted attention

Gradient mô tả độ nhạy cục bộ quanh input và trạng thái hiện tại của model. Nó có thể bão hòa, nhiễu hoặc thay đổi mạnh theo target, baseline và layer. Tích attention-gradient không phải causal effect hữu hạn; muốn ước lượng hiệu ứng can thiệp cần thay đổi biến được nghiên cứu và chạy lại model theo protocol rõ ràng.

## 10. Attention visualization không đồng nghĩa feature attribution

### 10.1. Attention weight

Attention weight mô tả tỷ trọng chuẩn hóa dùng để trộn value vectors trong một phép attention cụ thể. Nó là đại lượng nội bộ của kiến trúc.

### 10.2. Feature attribution

Feature attribution gán điểm cho input features dựa trên ảnh hưởng của chúng đến một output, theo một định nghĩa attribution cụ thể. Ví dụ:

- Gradient saliency.
- Integrated Gradients.
- Occlusion sensitivity.
- Grad-CAM cho CNN hoặc feature maps phù hợp.
- SHAP trong các thiết lập có baseline và cách lấy mẫu phù hợp.

Các phương pháp này có giả định và giới hạn riêng. Không có một attribution map duy nhất là ground truth cho mọi mô hình.

### 10.3. Model explanation

Một lời giải thích hữu ích nên chỉ rõ:

- Output/target đang giải thích.
- Input và preprocessing.
- Đơn vị feature được chấm điểm.
- Phương pháp tạo explanation.
- Baseline và perturbation policy nếu có.
- Kiểm tra faithfulness và stability.

Attention map có thể là một thành phần trong phân tích, nhưng không thay thế các kiểm tra này.

## 11. Vì sao attention không tự chứng minh quan hệ nhân quả?

### 11.1. Trọng số là một phần của phép tính

Attention weight điều khiển cách value vectors được trộn trong một head. Nó không phải phép đo trực tiếp việc một input token gây ra dự đoán. Output còn phụ thuộc nội dung value, phép chiếu, residual và các đường xử lý khác.

### 11.2. Nhiều attention maps có thể tương thích với output tương tự

Do mô hình có nhiều head, nhiều layer và các phép biến đổi tuyến tính/phi tuyến khác, những cấu hình attention khác nhau có thể tạo biểu diễn cuối tương tự. Một heatmap không phải nghiệm duy nhất giải thích output.

### 11.3. Attention có tính tương đối theo context

Softmax chuẩn hóa các điểm số trong cùng một hàng. Thay đổi tập key, mask hoặc context có thể làm trọng số thay đổi dù query token giữ nguyên. Vì thế, không nên diễn giải một giá trị attention như importance cố định của token qua mọi input.

### 11.4. Quan sát khác với can thiệp

Quan sát attention cho biết phép tính hiện tại phân bổ trọng số thế nào. Một câu hỏi nhân quả đòi hỏi can thiệp vào một thành phần được định nghĩa rõ và so sánh output trong điều kiện kiểm soát.

Ví dụ câu hỏi quan sát:

- Head 2 ở layer 5 dành trọng số lớn cho token phủ định nào?

Ví dụ câu hỏi can thiệp:

- Nếu vô hiệu hóa head 2 ở layer 5, target logit hoặc hành vi downstream thay đổi bao nhiêu, so với baseline và các can thiệp đối chứng?

Ngay cả kết quả can thiệp trong mô hình cũng chỉ chứng minh quan hệ nhân quả nội tại theo can thiệp đó, không tự động chứng minh quan hệ nhân quả ngoài thế giới thực.

## 12. Intervention để kiểm tra ảnh hưởng

### 12.1. Head ablation

Đặt output của một head về 0 hoặc thay bằng baseline được định nghĩa, sau đó chạy lại forward pass. Đo thay đổi target logit, accuracy hoặc task metric.

Head ablation có thể làm thay đổi phân phối biểu diễn và đưa model ra ngoài trạng thái thường gặp. Nên so sánh với random-head ablations, nhiều heads và nhiều samples.

### 12.2. Attention edge masking

Có thể chặn một số query-key links rồi tính lại output. Cần phân biệt:

- Mask trước softmax: loại liên kết và chuẩn hóa lại phần còn lại.
- Zero một attention weight sau softmax: có thể làm hàng không còn tổng bằng 1.
- Thay đổi logits trước softmax: can thiệp vào score, không phải trực tiếp vào normalized weight.

Ba thao tác này không tương đương nhau. Phải mô tả chính xác cách can thiệp.

### 12.3. Token occlusion

Thay token bằng mask token, baseline embedding hoặc xóa token rồi đánh giá lại output. Kết quả phụ thuộc baseline và cách giữ vị trí/sequence length. Với ngôn ngữ, việc xóa token có thể làm thay đổi cú pháp; với ảnh, vùng bị che có thể tạo input ngoài phân phối.

### 12.4. Activation patching

Có thể thay activation tại một layer/token/head trong một input bằng activation tương ứng từ một input đối chứng. So sánh output giúp khảo sát thành phần nào truyền thông tin liên quan đến thay đổi dự đoán.

Patching cần xác định cặp input, vị trí, tensor và metric trước. Nếu chọn cặp sau khi đã quan sát kết quả, cần tính đến selection bias.

### 12.5. Counterfactual input

Thay đổi một thuộc tính của input trong khi cố giữ các yếu tố khác ổn định. Với dữ liệu tự nhiên, rất khó thay đổi một yếu tố mà không làm thay đổi yếu tố khác. Counterfactual phải hợp lệ theo miền và có kiểm tra chất lượng.

## 13. Đánh giá faithfulness

### 13.1. Faithfulness là gì?

Faithfulness hỏi liệu explanation có phản ánh các yếu tố thực sự ảnh hưởng đến output của model theo một phép kiểm tra cụ thể hay không. Nó khác với human plausibility: một heatmap có thể trông hợp lý với con người nhưng không dự đoán đúng tác động khi perturb input.

### 13.2. Deletion test

Xếp hạng feature theo explanation score, lần lượt xóa hoặc thay thế các feature đứng đầu, rồi theo dõi target score:

\[
f_y(x),\quad f_y(x\setminus R_k).
\]

Nếu bỏ các feature được xếp hạng quan trọng làm target score giảm nhanh hơn baseline, explanation có tín hiệu faithfulness theo deletion protocol đó.

### 13.3. Insertion test

Bắt đầu từ baseline input rồi lần lượt đưa các feature được xếp hạng cao trở lại. Theo dõi target score tăng nhanh đến đâu. Kết quả phụ thuộc baseline, thứ tự insertion và cách tạo input trung gian.

### 13.4. Comprehensiveness và sufficiency

Với tập feature được giải thích \(R\) và target score \(f_y\):

\[
\operatorname{Comprehensiveness}(R)
=f_y(x)-f_y(x\setminus R).
\]

Giá trị lớn cho thấy bỏ R làm target score giảm đáng kể.

\[
\operatorname{Sufficiency}(R)
=f_y(x)-f_y(x_R).
\]

Giá trị nhỏ cho thấy chỉ giữ R vẫn duy trì phần lớn target score. Hai chỉ số bổ sung nhau nhưng phụ thuộc cách định nghĩa x\R, x_R và baseline.

### 13.5. Perturbation có thể gây OOD

Xóa token hoặc che patch có thể tạo input không tự nhiên. Khi đó, output thay đổi có thể phản ánh phản ứng của model với perturbation lạ, không chỉ vai trò của feature bị xóa. Nên thử nhiều baseline hợp lý và kiểm tra chất lượng input sau perturbation.

### 13.6. Sanity checks bằng randomization

Một explanation method nên phản ứng khi model thay đổi:

- Randomize dần model parameters và quan sát explanation.
- Huấn luyện với labels bị randomize rồi so sánh maps.
- So sánh với random attribution hoặc baseline đơn giản.

Nếu explanation gần như không thay đổi khi model bị randomize, nó có thể chủ yếu phản ánh cấu trúc input hoặc prior của visualization thay vì kiến thức đã học.

### 13.7. Stability

Kiểm tra explanation có ổn định khi:

- Thay đổi nhỏ input nhưng giữ nhãn/prediction.
- Thay đổi random seed hoặc checkpoint gần nhau.
- Thay đổi cách tokenize hoặc resize trong phạm vi hợp lệ.
- Thay đổi normalization/visualization scale.

Stability không đồng nghĩa faithfulness: một explanation có thể ổn định nhưng không phản ánh đúng ảnh hưởng đến output.

## 14. Human plausibility và task utility

### 14.1. Human plausibility

Chuyên gia có thể đánh giá heatmap có tập trung vào vùng họ cho là hợp lý hay không. Đây là đánh giá về tính dễ hiểu hoặc phù hợp với kiến thức miền, không tự động chứng minh explanation faithful.

### 14.2. Task utility

Một visualization có ích nếu giúp người dùng thực hiện một nhiệm vụ tốt hơn, chẳng hạn:

- Phát hiện lỗi dữ liệu.
- Xác định shortcut learning.
- Ưu tiên mẫu cần review.
- Hỗ trợ debug mô hình.
- Định hướng thí nghiệm tiếp theo.

Đo task utility bằng thời gian, độ chính xác hoặc chất lượng quyết định của người dùng trong một study có protocol rõ.

### 14.3. Ba tiêu chí khác nhau

| Tiêu chí | Câu hỏi | Ví dụ kiểm tra |
|---|---|---|
| Faithfulness | Explanation phản ánh ảnh hưởng đến output không? | Deletion, insertion, ablation |
| Human plausibility | Người dùng có thấy hợp lý/dễ hiểu không? | Expert review |
| Task utility | Explanation có cải thiện công việc không? | User study, error detection |

Không thay thế một tiêu chí bằng tiêu chí khác.

## 15. Các lỗi diễn giải thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Gọi vùng sáng là nguyên nhân dự đoán | Attention là trọng số trộn value, không phải causal effect | Thực hiện intervention có đối chứng |
| Gọi attention weight là feature importance | Bỏ qua value vectors và các đường xử lý khác | Đối chiếu attribution và perturbation |
| Chỉ xem một head | Một head không đại diện toàn mô hình | Kiểm tra nhiều head/layer theo protocol |
| Trung bình mọi head rồi kết luận | Averaging có thể che pattern khác nhau | Báo cả per-head và aggregate |
| Bỏ qua mask | Vị trí bị chặn không phải lựa chọn của model | Hiển thị mask và token mapping |
| Đọc nhầm query/key axes | Diễn giải ngược hướng attention | Ghi trục rõ ràng |
| Overlay patch như segmentation | Patch map có độ phân giải thô và nội suy | Ghi patch grid và scale |
| So sánh màu khác normalization | Color scale không tương đương | Dùng colorbar và scale policy rõ |
| Chọn heatmap đẹp nhất | Selection bias | Định nghĩa selection trước và báo nhiều ví dụ |
| Dùng deletion mà không xét baseline | Perturbation có thể tạo OOD input | Thử nhiều baseline và control |
| Đồng nhất human plausibility với faithfulness | Người xem thấy hợp lý không chứng minh ảnh hưởng | Đánh giá riêng từng tiêu chí |
| Bỏ qua residual/MLP | Rollout không mô hình hóa toàn bộ mạng | Ghi rõ giả định xấp xỉ |

## 16. Protocol thực nghiệm cho attention visualization

### 16.1. Xác định câu hỏi trước

Ví dụ:

- Head nào phân phối attention vào special tokens?
- CLS attention thay đổi theo lớp dự đoán ra sao?
- Attention rollout có tương quan với occlusion sensitivity không?
- Ablate một head có làm thay đổi target logit không?

Tránh tạo hàng trăm hình rồi chọn câu chuyện phù hợp sau khi quan sát.

### 16.2. Khóa model và input set

Ghi model checkpoint, tokenizer/preprocessing, input IDs hoặc sample IDs, target class và cách chọn samples. Nếu có nhiều checkpoints, xác định trước checkpoints sẽ so sánh.

### 16.3. Ghi đầy đủ cấu hình visualization

Bao gồm:

- Layer/head indices.
- Self-attention hay cross-attention.
- Query position và key positions.
- Mask.
- Head/layer aggregation.
- Attention rollout policy.
- Color normalization.
- Patch/token mapping.

### 16.4. Có baseline

So sánh raw attention với ít nhất một phương pháp khác phù hợp:

- Gradient saliency hoặc Integrated Gradients.
- Occlusion sensitivity.
- Gradient-weighted attention.
- Random baseline.
- Uniform attention baseline.

Các baseline trả lời câu hỏi khác nhau; không giả định chúng phải giống nhau.

### 16.5. Kiểm tra faithfulness và robustness

Thực hiện deletion/insertion, head ablation hoặc token/patch intervention. Kiểm tra nhiều baseline perturbation, nhiều samples và nhiều seeds. Báo mean cùng độ phân tán, không chỉ một ví dụ.

### 16.6. Báo cáo giới hạn

Ghi rõ heatmap là quan sát attention nội bộ, rollout là xấp xỉ, perturbation có thể tạo OOD input và intervention chỉ hỗ trợ kết luận trong phạm vi model/protocol đã thử.

## 17. Ví dụ phân tích một mô hình phân loại ảnh

Giả sử một ViT phân loại ảnh thành hai lớp: chim và máy bay. Một heatmap CLS-to-patch cho thấy trọng số attention tập trung ở vùng bầu trời và phần thân vật thể.

### 17.1. Quan sát ban đầu

Ta có thể ghi nhận:

- CLS query ở layer 8, head 3 phân phối trọng số cao đến một số patch.
- Những patch này nằm quanh vùng cánh và nền trời.
- Attention rollout cũng làm nổi một số vùng lân cận.

Đây chỉ là mô tả heatmap. Chưa thể kết luận mô hình dựa vào cánh hay bầu trời để phân loại.

### 17.2. Kiểm tra attribution

Tạo Integrated Gradients hoặc occlusion map cho cùng target logit. So sánh vùng nổi bật và ghi rõ baseline. Nếu các map khác nhau, đó là tín hiệu cần phân tích thêm chứ không nhất thiết một phương pháp sai.

### 17.3. Intervention

Che patch trên thân vật thể và patch nền trời theo các baseline hợp lệ, chạy lại model và đo target logit. So sánh với patch ngẫu nhiên có cùng diện tích và vị trí phân phối tương đương.

Nếu che nền trời làm logit giảm mạnh hơn che thân vật thể, mô hình có thể đang phụ thuộc vào nền trong mẫu này. Để kết luận shortcut learning, cần lặp trên nhiều ảnh, kiểm soát class và background, cùng các counterfactual phù hợp.

### 17.4. Báo cáo

Một báo cáo tốt nêu rõ:

- Checkpoint và preprocessing.
- Số ảnh và cách lấy mẫu.
- Layer/head và rollout configuration.
- Baseline perturbation.
- Logit change và confidence interval.
- Kết quả theo subgroup/background.
- Giới hạn của intervention.

Không kết luận nhân quả từ một overlay duy nhất.

## 18. Bài tập thực hành và lời giải tự đối chiếu

Các bài tập dùng dữ kiện giả định độc lập. Hãy tự giải trước khi xem lời giải.

### Bài 1 — Đọc attention matrix

Một hàng attention có trọng số [0,1; 0,7; 0,2]. Query token đang phân phối trọng số như thế nào? Tổng hàng bằng bao nhiêu?

### Bài 2 — Multi-head

Một model có 8 heads. Vì sao trung bình cả 8 attention maps có thể làm mất thông tin hữu ích?

### Bài 3 — Causal mask

Trong decoder autoregressive, vì sao các vị trí tương lai bị mask không nên được mô tả là token mà mô hình đã chú ý thấp?

### Bài 4 — CLS-to-patch

Một ViT có ảnh chia thành lưới 14 × 14 patch và một CLS token. Attention matrix có kích thước bao nhiêu theo token? Hàng CLS có bao nhiêu patch weights sau khi bỏ CLS?

### Bài 5 — Attention rollout

Vì sao rollout cộng identity trước khi nhân attention matrices? Nêu hai giới hạn của phép xấp xỉ này.

### Bài 6 — Faithfulness

Một explanation chọn tập feature R. Target logit trên input gốc là 4, sau khi bỏ R là 1, và khi chỉ giữ R là 3,5. Tính comprehensiveness và sufficiency theo công thức trong bài.

### Bài 7 — Causality

Một heatmap cho thấy query token chú ý mạnh đến token phủ định. Có thể kết luận token phủ định là nguyên nhân khiến prediction âm tính không? Cần thêm kiểm tra gì?

### Bài 8 — Human plausibility

Chuyên gia đánh giá heatmap hợp lý nhưng deletion test không làm target score giảm. Hai kết quả này nói gì về plausibility và faithfulness?

### Bài 9 — Intervention

Bạn ablate một head và accuracy giảm. Vì sao chưa đủ để kết luận head đó mã hóa một khái niệm ngữ nghĩa cụ thể?

### Lời giải tự đối chiếu

**Bài 1.** Query phân phối 0,1 cho key thứ nhất, 0,7 cho key thứ hai và 0,2 cho key thứ ba. Tổng bằng 1. Key thứ hai nhận tỷ trọng lớn nhất trong hàng đó.

**Bài 2.** Các head có thể học pattern khác nhau. Trung bình có thể làm mờ head specialization, triệt tiêu pattern đối lập hoặc che head quan trọng. Nên giữ per-head maps và nêu cách aggregate.

**Bài 3.** Các vị trí tương lai bị loại bởi causal mask, không nằm trong tập lựa chọn hợp lệ của softmax. Trọng số bằng 0 là do ràng buộc kiến trúc, không phải quyết định ưu tiên thấp sau khi cân nhắc.

**Bài 4.** Có 196 patch và 1 CLS, nên ma trận self-attention là 197 × 197. Hàng CLS có 196 patch weights sau khi bỏ phần CLS.

**Bài 5.** Identity xấp xỉ đường residual để token có thể giữ thông tin của chính nó qua layer. Giới hạn gồm không mô hình hóa chính xác LayerNorm/MLP/value vectors và việc trung bình head có thể che khác biệt giữa heads.

**Bài 6.** Comprehensiveness \(=4-1=3\). Sufficiency \(=4-3,5=0,5\). Theo protocol này, bỏ R làm score giảm nhiều; chỉ giữ R vẫn duy trì phần lớn score.

**Bài 7.** Không. Heatmap là quan sát trọng số trong một phép attention. Cần can thiệp token hoặc attention edge, chạy lại model, so sánh với baseline và lặp trên nhiều context; ngay cả vậy chỉ kết luận trong phạm vi model và intervention đã định nghĩa.

**Bài 8.** Human plausibility cao nhưng faithfulness theo deletion test yếu. Explanation có thể dễ hiểu với chuyên gia nhưng chưa phản ánh những feature thật sự ảnh hưởng output theo perturbation đó.

**Bài 9.** Ablation chỉ cho thấy head có ảnh hưởng đến output trong điều kiện can thiệp, không xác định duy nhất nội dung ngữ nghĩa mà head mã hóa. Cần kiểm tra nhiều samples, activation patterns, counterfactuals và các head/feature controls.

## 19. Checklist sử dụng attention visualization

- [ ] Xác định target output và câu hỏi phân tích.
- [ ] Ghi model checkpoint, tokenizer và preprocessing.
- [ ] Ghi layer, head, query positions và key positions.
- [ ] Phân biệt self-attention với cross-attention.
- [ ] Ghi mask và các special tokens.
- [ ] Xác nhận trục query/key trước khi đọc heatmap.
- [ ] Ghi head/layer aggregation và color normalization.
- [ ] Giữ per-head maps khi phân tích specialization.
- [ ] Khi dùng ViT, ghi CLS/patch indices và patch grid.
- [ ] Ghi rõ attention rollout là xấp xỉ và nêu residual assumptions.
- [ ] Không gọi attention weight là feature importance trực tiếp.
- [ ] Không suy ra quan hệ nhân quả từ heatmap đơn lẻ.
- [ ] So sánh với gradient/occlusion baselines phù hợp.
- [ ] Thực hiện deletion/insertion hoặc intervention có đối chứng.
- [ ] Kiểm tra perturbation có tạo input ngoài phân phối không.
- [ ] Chạy randomization sanity checks.
- [ ] Đánh giá stability trên nhiều samples và seeds.
- [ ] Phân biệt faithfulness, human plausibility và task utility.
- [ ] Báo số liệu định lượng, độ phân tán và giới hạn.
- [ ] Lưu code, model version, sample IDs và visualization settings.

**Ghi nhớ:** Attention visualization cho thấy trọng số mà query phân phối lên key trong một head/layer; nó giúp quan sát luồng thông tin nhưng không phải lời giải thích nhân quả tự động. Heatmap cần được đọc cùng mask, token mapping, value vectors, residual paths và các layer khác. Attention rollout là xấp xỉ; gradient-weighted maps bổ sung độ nhạy cục bộ nhưng cũng không tự chứng minh causality. Muốn đánh giá explanation, hãy kết hợp intervention, deletion/insertion, randomization sanity checks, stability và đánh giá người dùng. Luôn phân biệt **điều mô hình đang tính**, **điều explanation cho thấy** và **điều ta có thể kết luận về nguyên nhân**.
