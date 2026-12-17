# Patch embedding và cơ chế xử lý ảnh của Vision Transformer

## 1. Từ ảnh hai chiều đến chuỗi token

Convolutional Neural Network (CNN) thường xử lý ảnh bằng các kernel trượt trên lưới pixel. **Vision Transformer (ViT)** chuyển ảnh thành một chuỗi vector (*tokens*) rồi dùng các khối Transformer để học quan hệ giữa các vùng ảnh. Bước biến các vùng ảnh thành token được gọi là **patch embedding**.

Ý tưởng cơ bản:

1. Chia ảnh thành các patch có kích thước cố định.
2. Làm phẳng từng patch thành một vector.
3. Chiếu vector đó vào không gian embedding có chiều \(D\).
4. Thêm thông tin vị trí để mô hình biết token đến từ vùng nào.
5. Đưa chuỗi token qua Transformer encoder.
6. Dùng token phân loại hoặc tổng hợp các token để dự đoán.

Trong chương **Kiến trúc thị giác** của module **AI_DEEP_LEARNING**, nội dung này giúp hiểu cách thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, đồng thời so sánh kiến trúc và cách học biểu diễn bằng thực nghiệm. Patch embedding là giao diện quan trọng giữa cấu trúc ảnh dạng lưới và mô hình xử lý chuỗi.

> **Điểm cốt lõi:** Patch embedding không phải chỉ là cắt ảnh thành các ô. Mỗi patch được biến đổi thành một vector học được; sau đó vị trí, ngữ cảnh toàn cục và mục tiêu huấn luyện quyết định cách mô hình sử dụng biểu diễn đó.

### 1.1. Luồng xử lý tổng quát

```mermaid
flowchart TD
    A["Ảnh đầu vào [B, C, H, W]"] --> B["Tiền xử lý và chuẩn hóa"]
    B --> C["Chia patch P × P"]
    C --> D["Flatten từng patch"]
    D --> E["Linear projection / Conv2d"]
    E --> F["Patch tokens [B, N, D]"]
    F --> G["Thêm positional embedding"]
    G --> H["Thêm CLS token (nếu dùng)"]
    H --> I["Transformer encoder"]
    I --> J["Norm + pooling / CLS"]
    J --> K["Classification head hoặc decoder"]
    K --> L["Dự đoán"]
```

Với phân loại ảnh, đầu ra thường là logits theo lớp. Với segmentation hoặc detection, cần giữ lại cấu trúc lưới patch và dùng decoder/head thích hợp để tạo dự đoán không gian.

## 2. Patch embedding: công thức và kích thước

### 2.1. Chia ảnh thành patch

Cho ảnh đầu vào:

\[
X\in\mathbb R^{B\times C\times H\times W},
\]

trong đó \(B\) là batch size, \(C\) là số kênh, \(H,W\) là chiều cao và chiều rộng. Giả sử dùng patch vuông kích thước \(P\times P\), không chồng lấp và \(H,W\) chia hết cho \(P\).

Số patch theo từng chiều:

\[
G_h=H/P,\qquad G_w=W/P.
\]

Tổng số patch:

\[
\boxed{N=G_hG_w=\frac{HW}{P^2}.}
\]

Mỗi patch chứa \(P^2C\) giá trị. Sau khi làm phẳng:

\[
x_p^i\in\mathbb R^{P^2C},\qquad i=1,\ldots,N.
\]

Thứ tự flatten phải nhất quán với phép chiếu và cách tái tạo lưới sau này. Trong PyTorch, ảnh thường có channel-first \([B,C,H,W]\); khi chia patch thủ công, cần tránh nhầm thứ tự channel, hàng và cột.

### 2.2. Chiếu tuyến tính patch vào embedding

Mỗi vector patch được chiếu tuyến tính:

\[
\boxed{z_i=x_p^iE+b,}
\]

với:

- \(E\in\mathbb R^{P^2C\times D}\): ma trận chiếu học được.
- \(b\in\mathbb R^D\): bias.
- \(z_i\in\mathbb R^D\): patch embedding.
- \(D\): embedding dimension của Transformer.

Sau phép chiếu, ảnh trở thành ma trận token:

\[
Z_{\mathrm{patch}}\in\mathbb R^{B\times N\times D}.
\]

Patch embedding làm thay đổi số chiều biểu diễn, nhưng không tự mã hóa đầy đủ quan hệ không gian giữa các patch. Thông tin vị trí sẽ được bổ sung ở bước positional embedding hoặc cơ chế vị trí tương ứng.

### 2.3. Ví dụ số: ảnh 224 × 224, patch 16 × 16

Giả sử ảnh RGB \(224\times224\), patch \(P=16\), embedding dimension \(D=768\):

\[
G_h=G_w=224/16=14,
\qquad
N=14\times14=\boxed{196}.
\]

Mỗi patch có:

\[
16\times16\times3=\boxed{768}
\]

giá trị đầu vào. Phép chiếu ánh xạ vector 768 chiều sang embedding 768 chiều. Số tham số của phép chiếu có bias:

\[
768\times768+768=\boxed{590\,592}.
\]

Do đó patch tokens có shape \([B,196,768]\). Nếu thêm một CLS token, chuỗi đưa vào Transformer có shape \([B,197,768]\).

### 2.4. Ví dụ số với nhiều patch size

Giữ ảnh \(224\times224\):

| Patch size \(P\) | Grid | Số patch \(N\) | Số token khi có CLS |
| ---: | ---: | ---: | ---: |
| 8 | \(28\times28\) | 784 | 785 |
| 16 | \(14\times14\) | 196 | 197 |
| 32 | \(7\times7\) | 49 | 50 |

Patch nhỏ giữ chi tiết không gian tốt hơn nhưng tạo chuỗi dài hơn. Patch lớn giảm số token và chi phí attention, nhưng có thể làm mất cấu trúc nhỏ hoặc ranh giới mảnh.

## 3. Patch embedding bằng Conv2d

### 3.1. Tương đương giữa Linear projection và convolution

Patch projection không chồng lấp có thể triển khai bằng:

\[
\boxed{
\operatorname{Conv2d}(
C_{\mathrm{in}},D,
\operatorname{kernel}=P,
\operatorname{stride}=P
).
}
\]

Mỗi cửa sổ \(P\times P\) được ánh xạ trực tiếp thành \(D\) kênh. Vì stride bằng kernel size, các cửa sổ không chồng lấp. Tensor đầu ra:

\[
F\in\mathbb R^{B\times D\times G_h\times G_w}.
\]

Flatten hai chiều không gian và transpose:

\[
\boxed{Z=\operatorname{flatten}(F_{H,W})^\top
\in\mathbb R^{B\times N\times D}.}
\]

Conv2d dùng cùng một bộ trọng số projection tại mọi vị trí patch, tương đương phép chiếu tuyến tính được chia sẻ theo không gian. Với cùng thứ tự flatten và cách sắp xếp trọng số, hai cách triển khai có thể cho kết quả giống nhau.

### 3.2. Tại sao dùng Conv2d?

- Tận dụng kernel convolution tối ưu của PyTorch và phần cứng.
- Không cần tự viết vòng lặp cắt từng patch.
- Dễ thay kernel size, stride hoặc dùng patch embedding có chồng lấp.
- Đầu ra vẫn giữ lưới không gian trước khi chuyển thành chuỗi token.

Không nên nhầm rằng Conv2d ở đây đã tạo ra một CNN sâu. Trong patch embedding cơ bản, convolution thường chỉ là một phép chiếu tuyến tính theo từng patch; nó chưa có nhiều tầng chia sẻ cấu trúc cục bộ như một convolutional stem.

### 3.3. Mã PatchEmbedding tối giản

```python
import torch
import torch.nn as nn


class PatchEmbedding(nn.Module):
    def __init__(
        self,
        in_channels: int = 3,
        embed_dim: int = 768,
        patch_size: int = 16,
    ):
        super().__init__()
        self.patch_size = patch_size
        self.proj = nn.Conv2d(
            in_channels,
            embed_dim,
            kernel_size=patch_size,
            stride=patch_size,
        )

    def forward(self, x):
        batch, channels, height, width = x.shape
        p = self.patch_size
        if height % p != 0 or width % p != 0:
            raise ValueError(
                f"Image size {(height, width)} must be divisible by {p}"
            )

        features = self.proj(x)       # [B, D, Gh, Gw]
        grid_h, grid_w = features.shape[-2:]
        tokens = features.flatten(2).transpose(1, 2)
        return tokens, (grid_h, grid_w)


patch_embed = PatchEmbedding(
    in_channels=3, embed_dim=768, patch_size=16
)
images = torch.randn(4, 3, 224, 224)
tokens, grid = patch_embed(images)

print(tokens.shape)  # torch.Size([4, 196, 768])
print(grid)          # (14, 14)
```

Ví dụ yêu cầu chiều cao và chiều rộng chia hết cho patch size. Xử lý ảnh không chia hết sẽ được bàn ở mục 7; không nên âm thầm bỏ phần biên nếu nhiệm vụ cần giữ mọi pixel.

## 4. Tạo chuỗi token và positional embedding

### 4.1. Vì sao Transformer cần thông tin vị trí?

Self-attention cơ bản không tự biết token nào nằm ở góc trên trái, góc dưới phải hay ở giữa ảnh. Nếu chỉ hoán vị token đầu vào mà không thay đổi thông tin vị trí, cơ chế attention không có cơ sở để khôi phục thứ tự không gian ban đầu.

Với ViT dùng positional embedding tuyệt đối, vector vị trí được cộng vào patch embedding:

\[
\boxed{z_i^{(0)}=z_i+e_i^{\mathrm{pos}}.}
\]

Trong đó \(e_i^{\mathrm{pos}}\in\mathbb R^D\) là embedding vị trí của patch thứ \(i\). Positional embedding có thể học được hoặc được tạo bằng công thức cố định.

### 4.2. CLS token

Nhiều ViT thêm một vector học được \(x_{\mathrm{cls}}\) ở đầu chuỗi:

\[
\boxed{
Z_0=
[x_{\mathrm{cls}};\ z_1;\ldots;z_N]
+E_{\mathrm{pos}}.
}
\]

CLS token không tương ứng với một vùng pixel cụ thể. Qua các lớp self-attention, nó có thể tổng hợp thông tin từ các patch; vector CLS cuối cùng thường được đưa vào classification head.

CLS không phải bắt buộc. Một số kiến trúc dùng global average pooling trên patch tokens hoặc các token tổng hợp khác. Khi dùng nhiều token đặc biệt (ví dụ distillation token), phải giữ đúng số token đặc biệt khi khởi tạo và nội suy positional embedding.

### 4.3. Vị trí tuyệt đối và vị trí tương đối

| Cách biểu diễn vị trí | Cơ chế | Ưu điểm | Điểm cần lưu ý |
| --- | --- | --- | --- |
| Learned absolute embedding | Mỗi vị trí lưới có vector học được | Linh hoạt, dễ dùng trong ViT cơ bản | Đổi grid size thường cần nội suy hoặc thích nghi |
| 2D sinusoidal embedding | Tạo embedding từ tọa độ hàng/cột bằng hàm sin/cos | Không cần học riêng mọi vị trí | Cách kết hợp hai trục phải được xác định |
| Relative position bias | Thêm bias phụ thuộc độ lệch tương đối giữa hai vị trí | Mã hóa quan hệ tương đối, phù hợp window attention | Cần quy tắc cho khoảng cách và kích thước cửa sổ |
| Rotary/coordinate-based methods | Biến đổi hoặc mã hóa vị trí trong attention | Có thể hỗ trợ biến thiên vị trí/độ dài theo thiết kế | Chi tiết phụ thuộc kiến trúc và cách triển khai |

Không có một loại positional encoding tốt nhất cho mọi tác vụ. Cần giữ phương pháp vị trí nhất quán khi so sánh patch size hoặc độ phân giải, nếu không ta đang thay đổi nhiều yếu tố cùng lúc.

### 4.4. Nội suy positional embedding khi đổi độ phân giải

Giả sử checkpoint được huấn luyện trên grid \(G_h^{\mathrm{old}}\times G_w^{\mathrm{old}}\), nhưng ảnh mới tạo grid \(G_h^{\mathrm{new}}\times G_w^{\mathrm{new}}\). Với learned absolute position embeddings:

1. Tách embedding của CLS/special tokens khỏi patch positions.
2. Reshape patch positions về lưới hai chiều cũ.
3. Nội suy lưới (thường bicubic cho embedding ảnh).
4. Flatten lại theo đúng thứ tự patch.
5. Ghép lại special-token embeddings.

Mã minh họa:

```python
import torch
import torch.nn.functional as F


def interpolate_positional_embedding(
    pos_embed: torch.Tensor,
    old_grid: tuple[int, int],
    new_grid: tuple[int, int],
):
    # pos_embed: [1, 1 + old_h * old_w, D]
    old_h, old_w = old_grid
    new_h, new_w = new_grid
    cls_pos = pos_embed[:, :1]
    patch_pos = pos_embed[:, 1:]
    dim = patch_pos.shape[-1]

    if patch_pos.shape[1] != old_h * old_w:
        raise ValueError("old_grid does not match patch positions")

    patch_pos = patch_pos.reshape(1, old_h, old_w, dim)
    patch_pos = patch_pos.permute(0, 3, 1, 2)
    patch_pos = F.interpolate(
        patch_pos.float(),
        size=(new_h, new_w),
        mode="bicubic",
        align_corners=False,
    )
    patch_pos = patch_pos.to(pos_embed.dtype)
    patch_pos = patch_pos.flatten(2).transpose(1, 2)
    return torch.cat([cls_pos, patch_pos], dim=1)


pos = torch.randn(1, 197, 768)  # 1 CLS + 14*14 patches
resized = interpolate_positional_embedding(
    pos, old_grid=(14, 14), new_grid=(24, 24)
)
print(resized.shape)  # [1, 577, 768]
```

Nội suy vị trí không làm thay đổi patch projection. Nếu thay cả patch size, số chiều đầu vào của phép chiếu cũng thay đổi (\(P^2C\)); chỉ nội suy positional embedding **không đủ** để tương thích checkpoint. Khi đổi patch size, cần chiến lược thích nghi/reinitialize patch projection hoặc huấn luyện lại, và phải kiểm chứng chất lượng.

## 5. Transformer xử lý chuỗi patch như thế nào?

### 5.1. Self-attention

Với token matrix \(Z\in\mathbb R^{B\times N_t\times D}\), trong đó \(N_t=N\) hoặc \(N+1\) nếu có CLS, một attention head tạo:

\[
Q=ZW_Q,\quad K=ZW_K,\quad V=ZW_V.
\]

Scaled dot-product attention:

\[
\boxed{
\operatorname{Attention}(Q,K,V)
=\operatorname{softmax}\left(
\frac{QK^\top}{\sqrt{d_k}}
\right)V.
}
\]

Mỗi patch có thể trao đổi thông tin với các patch khác trong cùng chuỗi. Với global self-attention, patch ở góc ảnh có thể tương tác trực tiếp với patch ở góc đối diện chỉ trong một lớp attention.

### 5.2. Transformer encoder block

Một dạng pre-LayerNorm block thường gặp:

\[
\begin{aligned}
Z'&=Z+\operatorname{MSA}(\operatorname{LN}(Z)),\\
Z_{\mathrm{next}}&=Z'+\operatorname{MLP}(\operatorname{LN}(Z')).
\end{aligned}
\]

MSA là multi-head self-attention; MLP thường gồm hai linear layers, activation (ví dụ GELU) và có thể dropout. Residual connections giúp truyền thông tin qua nhiều tầng.

Một số kiến trúc dùng post-LayerNorm hoặc biến thể khác. Khi so sánh checkpoint hoặc tái tạo kiến trúc, phải khớp thứ tự normalization, activation, dropout, bias và cách khởi tạo; khác biệt nhỏ có thể làm kết quả không tương thích.

### 5.3. Classification head

Với CLS pooling:

\[
\hat y=\operatorname{Head}(\operatorname{LN}(z_{\mathrm{cls}}^{(L)})).
\]

Với global average pooling:

\[
\bar z=\frac{1}{N}\sum_{i=1}^{N}z_i^{(L)},
\qquad
\hat y=\operatorname{Head}(\operatorname{LN}(\bar z)).
\]

Đây là hai cách tổng hợp khác nhau; không nên thay CLS bằng average pooling trong một checkpoint mà không huấn luyện hoặc fine-tune lại theo đúng thiết kế.

## 6. Patch size và chi phí attention

### 6.1. Số token tăng theo bình phương độ phân giải

Với ảnh vuông cạnh \(S\), patch size \(P\):

\[
N=(S/P)^2.
\]

Kích thước ma trận attention của mỗi head tỷ lệ \(N_t^2\), với \(N_t=N\) hoặc \(N+1\) nếu có CLS. Vì vậy, khi giảm patch size một nửa, số patch tăng khoảng 4 lần và số phần tử attention tăng khoảng 16 lần.

Với global self-attention, phép tính ma trận \(QK^\top\) có chi phí xấp xỉ \(O(N_t^2D)\) cho mỗi layer (bỏ qua hệ số theo số head); bộ nhớ lưu attention scores tỷ lệ \(O(hN_t^2)\), với \(h\) là số head nếu triển khai lưu ma trận cho từng head. Một số kernel như FlashAttention giảm nhu cầu vật chất hóa toàn bộ ma trận scores trong bộ nhớ, nhưng phép tính tương tác toàn cục vẫn có chi phí bậc hai theo số token. Projection Q/K/V và output projection có chi phí cỡ \(O(N_tD^2)\). Vì vậy, attention tương tác giữa token trở thành thành phần đáng kể khi \(N_t\) lớn.

Với ảnh \(224\times224\):

| Patch size | Patch tokens | Tỷ lệ \(N^2\) so với \(P=16\) |
| ---: | ---: | ---: |
| 32 | 49 | \(1/16\) |
| 16 | 196 | 1 |
| 8 | 784 | 16 |

Các tỷ lệ dùng số patch, bỏ qua chênh lệch nhỏ do CLS token. Chi phí toàn khối Transformer còn có projection và MLP, thường có các thành phần tỷ lệ \(O(N_tD^2)\); không phải toàn bộ thời gian chạy chỉ do ma trận attention. Số tham số của patch projection phụ thuộc \(P^2C\) và \(D\), còn số token \(N\) chủ yếu ảnh hưởng kích thước activation và chi phí xử lý chuỗi.

### 6.2. Đánh đổi patch nhỏ và patch lớn

| Patch nhỏ | Patch lớn |
| --- | --- |
| Giữ chi tiết và cấu trúc cục bộ tốt hơn | Token ít, tiết kiệm bộ nhớ attention |
| Hữu ích với vật thể nhỏ, texture và biên mảnh | Có thể phù hợp phân loại ngữ cảnh toàn ảnh |
| Tăng độ dài chuỗi và thời gian/bộ nhớ | Có nguy cơ gộp nhiều đối tượng vào một patch |
| Có thể cần batch nhỏ hơn | Có thể tăng batch hoặc độ phân giải trong cùng ngân sách |

Không nên chọn patch size chỉ dựa trên accuracy tổng. Với segmentation, OCR hoặc phát hiện vật thể nhỏ, hãy xem metric theo kích thước/ranh giới; với classification, xem độ nhạy theo độ phân giải và chi phí suy luận.

### 6.3. Ví dụ độ phức tạp khi đổi patch size

Từ \(P=16\) sang \(P=8\) trên ảnh \(224\times224\):

\[
N_{16}=196,\qquad N_8=784=4N_{16}.
\]

Số cặp token:

\[
\frac{N_8^2}{N_{16}^2}
=\left(\frac{784}{196}\right)^2
=\boxed{16}.
\]

Do đó attention matrix có khoảng 16 lần số phần tử. Đây là lý do patch size nhỏ có thể tăng chi phí đáng kể dù số tham số của patch projection không tăng theo cùng tỷ lệ.

## 7. Độ phân giải, ảnh không vuông và patch ở biên

### 7.1. Kích thước không chia hết cho patch size

Với Conv2d kernel \(P\), stride \(P\), padding 0:

\[
G_h=\left\lfloor H/P\right\rfloor,\qquad
G_w=\left\lfloor W/P\right\rfloor.
\]

Phần pixel dư ở cạnh dưới/phải có thể bị bỏ. Ví dụ \(H=230,W=224,P=16\): grid là \(14\times14\), nên 6 hàng pixel cuối không tham gia patch nào.

Các cách xử lý:

- **Resize/crop:** đưa ảnh về kích thước chia hết cho \(P\), nhưng có thể thay đổi tỷ lệ hoặc cắt thông tin.
- **Padding:** pad cạnh dưới/phải đến bội số của \(P\), nhưng patch biên có thể chứa cả pixel thật và pixel đệm.
- **Patch embedding có stride khác:** có thể giữ thông tin biên/overlap, nhưng số token thay đổi.

Với classification, resize/crop thường dễ kiểm soát. Với dense prediction hoặc ảnh y tế, việc cắt/pad có thể làm mất vùng quan trọng; cần định nghĩa rõ mask và cách ánh xạ dự đoán về tọa độ gốc.

### 7.2. Ảnh chữ nhật

Không bắt buộc \(H=W\). Với \(H=256,W=384,P=16\):

\[
G_h=16,\quad G_w=24,\quad N=16\times24=\boxed{384}.
\]

Positional embedding và reshape token phải giữ đúng cả hai chiều \((G_h,G_w)\). Không được giả định grid luôn là hình vuông rồi dùng \(\sqrt N\) để suy ra cả chiều cao và chiều rộng nếu ảnh có tỷ lệ khác.

### 7.3. Overlapping patch embedding

Patch embedding cơ bản có kernel \(P\) và stride \(P\), nên patch không chồng lấp. Có thể dùng kernel \(K\) lớn hơn stride \(S\), với \(S<K\), để các vùng patch chồng lấp. Với padding đối xứng \(p\) ở mỗi phía:

\[
G_h=\left\lfloor\frac{H+2p-K}{S}\right\rfloor+1,\qquad
G_w=\left\lfloor\frac{W+2p-K}{S}\right\rfloor+1.
\]

Overlap có thể giữ chi tiết biên và tạo đặc trưng cục bộ liên tục hơn, nhưng làm tăng số token và chi phí attention. Nhiều kiến trúc phân cấp dùng overlapping convolutional embedding ở đầu mỗi stage.

## 8. Các biến thể kiến trúc quanh patch embedding

### 8.1. ViT chuẩn

ViT cơ bản dùng patch embedding không chồng lấp, positional embedding tuyệt đối và global self-attention trên toàn bộ chuỗi patch ở mỗi block. Ưu điểm là các vùng ảnh có thể tương tác toàn cục trực tiếp; hạn chế là attention tốn kém khi số patch lớn và mô hình thường hưởng lợi nhiều từ pretraining quy mô lớn.

### 8.2. DeiT và distillation token

Data-efficient Image Transformer (DeiT) tập trung vào recipe huấn luyện hiệu quả hơn trên dữ liệu ảnh có quy mô vừa phải và có biến thể thêm **distillation token**. Distillation token học từ tín hiệu của teacher theo thiết kế huấn luyện. Nó là một token đặc biệt bổ sung; không phải một patch ảnh mới.

Khi load checkpoint có CLS và distillation tokens, phải tách đúng các special-token embeddings khỏi patch positional embeddings khi thay đổi grid. Không được coi mọi token trước patch đầu tiên đều là một vị trí ảnh.

### 8.3. Swin Transformer

Swin chia token thành các cửa sổ cục bộ và tính attention trong từng window; các tầng dùng **shifted windows** để thông tin đi qua ranh giới cửa sổ. Kiến trúc thường tạo feature hierarchy bằng patch merging.

Nếu mỗi cửa sổ có \(M\) token và có khoảng \(N/M\) cửa sổ, phần attention theo cửa sổ có quy mô gần \(O(NM D)\), thay vì \(O(N^2D)\) của global attention, với \(M\) được giữ tương đối nhỏ. Đây là cách mở rộng lên ảnh lớn hiệu quả hơn trong nhiều thiết lập, nhưng cần quản lý mask và dịch chuyển cửa sổ.

### 8.4. Pyramid Vision Transformer và kiến trúc phân cấp

Các kiến trúc phân cấp giảm dần kích thước lưới và tăng số kênh qua các stage, gần với cách CNN tạo feature pyramid. Patch merging hoặc spatial reduction giúp giới hạn số token ở các tầng sâu. Điều này thuận lợi cho detection/segmentation cần đặc trưng nhiều tỉ lệ.

### 8.5. Hybrid CNN–Transformer và convolutional stem

Một số mô hình dùng vài tầng convolution trước khi tạo token. Convolutional stem cung cấp bias cục bộ và xử lý biên/texture ở độ phân giải cao; Transformer sau đó học quan hệ rộng hơn. Patch embedding lúc này có thể nhận feature map thay vì pixel RGB trực tiếp.

Khi so sánh ViT thuần và hybrid, cần kiểm soát số tham số, FLOPs, feature resolution, pretrained data và recipe huấn luyện. Nếu thay cả stem, patch size và depth, không thể quy kết chênh lệch cho riêng patch embedding.

### 8.6. Masked Autoencoder (MAE)

Trong masked image modeling, một phần patch bị che và encoder chỉ xử lý các patch còn nhìn thấy; decoder học tái tạo nội dung bị che. Patch embedding và vị trí vẫn quan trọng vì mô hình phải biết patch nào còn lại và patch nào bị mask.

Tỷ lệ mask, cách lấy mẫu patch, decoder và loss tái tạo là các yếu tố của pretraining recipe. Không nhầm masked pretraining với dropout: mask patch có cấu trúc và mục tiêu tái tạo, còn dropout ngẫu nhiên tắt activation trong quá trình huấn luyện.

## 9. Mô hình Vision Transformer bằng PyTorch

### 9.1. Patch embedding và learned position

Đoạn mã dưới đây là một ViT phân loại đơn giản, dùng kích thước ảnh đầu vào được khai báo lúc khởi tạo. Nếu nhận grid mới, mã nội suy positional embedding patch positions, còn CLS embedding được giữ nguyên.

```python
import torch
import torch.nn as nn
import torch.nn.functional as F


class PatchEmbedding(nn.Module):
    def __init__(self, in_channels, embed_dim, patch_size):
        super().__init__()
        self.patch_size = patch_size
        self.proj = nn.Conv2d(
            in_channels,
            embed_dim,
            kernel_size=patch_size,
            stride=patch_size,
        )

    def forward(self, images):
        _, _, height, width = images.shape
        p = self.patch_size
        if height % p or width % p:
            raise ValueError("Image height/width must divide by patch_size")
        x = self.proj(images)
        grid = (x.shape[-2], x.shape[-1])
        x = x.flatten(2).transpose(1, 2)
        return x, grid


def resize_pos_embed(pos_embed, old_grid, new_grid):
    old_h, old_w = old_grid
    new_h, new_w = new_grid
    cls_pos = pos_embed[:, :1]
    patch_pos = pos_embed[:, 1:]
    dim = patch_pos.shape[-1]
    if patch_pos.shape[1] != old_h * old_w:
        raise ValueError("Positional embedding and old_grid disagree")

    patch_pos = patch_pos.reshape(1, old_h, old_w, dim)
    patch_pos = patch_pos.permute(0, 3, 1, 2)
    patch_pos = F.interpolate(
        patch_pos.float(),
        size=(new_h, new_w),
        mode="bicubic",
        align_corners=False,
    ).to(pos_embed.dtype)
    patch_pos = patch_pos.flatten(2).transpose(1, 2)
    return torch.cat([cls_pos, patch_pos], dim=1)


class VisionTransformer(nn.Module):
    def __init__(
        self,
        image_size=224,
        patch_size=16,
        in_channels=3,
        num_classes=10,
        embed_dim=384,
        depth=6,
        num_heads=6,
        dropout=0.0,
    ):
        super().__init__()
        if isinstance(image_size, int):
            image_size = (image_size, image_size)
        if image_size[0] % patch_size or image_size[1] % patch_size:
            raise ValueError("Configured image_size must divide by patch_size")

        self.patch_embed = PatchEmbedding(
            in_channels, embed_dim, patch_size
        )
        self.base_grid = (
            image_size[0] // patch_size,
            image_size[1] // patch_size,
        )
        num_patches = self.base_grid[0] * self.base_grid[1]

        self.cls_token = nn.Parameter(torch.zeros(1, 1, embed_dim))
        self.pos_embed = nn.Parameter(
            torch.zeros(1, num_patches + 1, embed_dim)
        )

        layer = nn.TransformerEncoderLayer(
            d_model=embed_dim,
            nhead=num_heads,
            dim_feedforward=4 * embed_dim,
            dropout=dropout,
            activation="gelu",
            batch_first=True,
            norm_first=True,
        )
        self.blocks = nn.TransformerEncoder(layer, num_layers=depth)
        self.norm = nn.LayerNorm(embed_dim)
        self.head = nn.Linear(embed_dim, num_classes)

        nn.init.trunc_normal_(self.cls_token, std=0.02)
        nn.init.trunc_normal_(self.pos_embed, std=0.02)
        # Khởi tạo lại các Linear riêng sau khi TransformerEncoder clone layers.
        for module in self.modules():
            if isinstance(module, nn.MultiheadAttention):
                if module.in_proj_weight is not None:
                    nn.init.xavier_uniform_(module.in_proj_weight)
                if module.in_proj_bias is not None:
                    nn.init.zeros_(module.in_proj_bias)
            elif isinstance(module, nn.Linear):
                nn.init.trunc_normal_(module.weight, std=0.02)
                if module.bias is not None:
                    nn.init.zeros_(module.bias)
            elif isinstance(module, nn.Conv2d):
                nn.init.trunc_normal_(module.weight, std=0.02)
                if module.bias is not None:
                    nn.init.zeros_(module.bias)

    def forward(self, images):
        patches, grid = self.patch_embed(images)
        batch = patches.shape[0]
        cls = self.cls_token.expand(batch, -1, -1)
        tokens = torch.cat([cls, patches], dim=1)

        if grid == self.base_grid:
            pos = self.pos_embed
        else:
            pos = resize_pos_embed(
                self.pos_embed, self.base_grid, grid
            )

        tokens = tokens + pos
        tokens = self.blocks(tokens)
        features = self.norm(tokens[:, 0])
        return self.head(features)


model = VisionTransformer(
    image_size=224,
    patch_size=16,
    num_classes=10,
    embed_dim=384,
    depth=6,
    num_heads=6,
)
images = torch.randn(8, 3, 224, 224)
logits = model(images)
print(logits.shape)  # [8, 10]
```

Đây là mô hình minh họa để hiểu luồng tensor, không phải bản sao một checkpoint ViT cụ thể. Một số lưu ý:

- \`TransformerEncoder\` ở đây dùng global attention, nên chi phí tăng nhanh theo số patch.
- Mã yêu cầu ảnh chia hết cho patch size; chưa tự pad hoặc mask patch biên.
- Nội suy positional embedding xử lý thay đổi grid khi patch size giữ nguyên.
- Model dùng CLS token cho classification; không có decoder cho segmentation/detection.
- Khi dùng pretrained checkpoint, phải khớp cấu trúc, norm, head, special tokens, preprocessing và cách khởi tạo.

### 9.2. Vòng lặp huấn luyện tối thiểu

```python
import torch
import torch.nn.functional as F

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model = model.to(device)
optimizer = torch.optim.AdamW(
    model.parameters(), lr=3e-4, weight_decay=0.05
)

model.train()
for images, labels in train_loader:
    images = images.to(device)
    labels = labels.to(device, dtype=torch.long)

    optimizer.zero_grad(set_to_none=True)
    logits = model(images)
    loss = F.cross_entropy(logits, labels)
    loss.backward()
    optimizer.step()

    print("loss:", float(loss.detach()))
```

Các giá trị LR và weight decay chỉ là ví dụ, không phải cấu hình khuyến nghị cho mọi ViT. Trong thực nghiệm thật, cần scheduler, validation, checkpoint, mixed precision nếu phù hợp và nhiều seed.

### 9.3. Đánh giá

```python
model.eval()
correct = 0
total = 0

with torch.inference_mode():
    for images, labels in val_loader:
        images = images.to(device)
        labels = labels.to(device)
        logits = model(images)
        predictions = logits.argmax(dim=1)
        correct += (predictions == labels).sum().item()
        total += labels.numel()

if total == 0:
    raise ValueError("Validation set is empty")
accuracy = correct / total
print("Validation accuracy:", accuracy)
```

Với dữ liệu mất cân bằng, nên bổ sung macro-F1, balanced accuracy, per-class recall hoặc metric phù hợp. Validation phải dùng preprocessing cố định và \`model.eval()\`; không dùng test để chọn patch size, resolution hoặc checkpoint.

## 10. Từ patch tokens đến dense prediction

### 10.1. Classification và spatial output khác nhau

Với image classification, một vector CLS hoặc global pooled vector đủ để dự đoán nhãn toàn ảnh. Với semantic segmentation, mỗi pixel cần một nhãn; với detection, mô hình cần vị trí và kích thước đối tượng. Vì vậy, không thể chỉ lấy CLS token rồi kỳ vọng có bản đồ dự đoán không gian.

Một pipeline dense prediction thường:

1. Lấy patch tokens từ một hoặc nhiều tầng Transformer.
2. Bỏ special tokens và reshape thành lưới \([B,D,G_h,G_w]\).
3. Dùng decoder, upsampling, feature pyramid hoặc query-based head.
4. Ánh xạ dự đoán về độ phân giải ảnh theo đúng tọa độ.

### 10.2. Patch size ảnh hưởng độ chi tiết đầu ra

Nếu \(P=16\), một token đại diện vùng \(16\times16\) pixel đầu vào trước khi decoder phục hồi độ phân giải. Decoder có thể nội suy và kết hợp đặc trưng, nhưng không thể tự khôi phục thông tin đã mất hoàn toàn trong bước patch projection.

Với vật thể nhỏ hoặc ranh giới mảnh, có thể cần:

- Patch nhỏ hơn.
- Overlapping patch embedding.
- CNN stem hoặc feature map đa tỉ lệ.
- Decoder có skip connections từ tầng có độ phân giải cao.
- Supervision ở nhiều tầng hoặc multi-scale features.

Đổi patch size làm thay đổi số token và shape checkpoint; phải đánh giá lại cả chi phí lẫn chất lượng chi tiết.

### 10.3. Detection và multi-scale features

Detection thường cần feature maps ở nhiều mức độ phân giải để xử lý đối tượng nhỏ và lớn. ViT thuần có một chuỗi token ở một grid có thể cần neck như FPN hoặc kiến trúc phân cấp để tạo nhiều mức đặc trưng. Các backbone như Swin/PVT được thiết kế theo hướng phân cấp, thuận tiện hơn cho một số detector và segmenter.

## 11. Tiền xử lý và fine-tuning ViT

### 11.1. Tiền xử lý ảnh

Một pipeline thường gồm:

- Decode ảnh và xác định RGB/BGR.
- Resize/crop theo recipe của mô hình hoặc checkpoint.
- Chuyển pixel về miền số phù hợp.
- Normalize theo mean/std đã xác định.
- Augmentation chỉ trên train.
- Giữ cùng preprocessing khi validation/test/inference, ngoại trừ các phép biến đổi đánh giá đã định nghĩa rõ.

Với pretrained ViT, dùng đúng kích thước, interpolation, normalization và crop policy của checkpoint. Một mô hình pretrained trên ảnh \(224\times224\) có thể chạy ở độ phân giải khác nếu positional embedding và kiến trúc hỗ trợ, nhưng chất lượng không được bảo đảm chỉ nhờ nội suy.

### 11.2. Fine-tuning toàn bộ hay đóng băng encoder?

| Chiến lược | Cách làm | Khi cân nhắc |
| --- | --- | --- |
| Linear probing | Đóng băng encoder, chỉ học head | Đánh giá nhanh chất lượng biểu diễn pretrained |
| Partial fine-tuning | Mở một số tầng cuối | Dữ liệu/compute hạn chế hoặc muốn giữ đặc trưng thấp tầng |
| Full fine-tuning | Cập nhật toàn bộ encoder và head | Có dữ liệu/compute phù hợp, cần thích nghi miền |
| Parameter-efficient tuning | Thêm/adapt một phần tham số | Muốn giảm bộ nhớ optimizer hoặc giữ backbone chung |

Đây là các chế độ huấn luyện khác nhau; so sánh phải công bố số tham số trainable, LR theo param group, batch size và ngân sách update. Không kết luận kiến trúc tốt hơn chỉ vì một cấu hình được fine-tune toàn bộ còn cấu hình khác bị đóng băng.

### 11.3. Learning rate và regularization

ViT có thể nhạy với recipe huấn luyện, đặc biệt khi fine-tune checkpoint pretrained. Cần kiểm tra:

- Learning rate cho backbone và head.
- Weight decay và quy tắc loại bias/normalization khỏi decay.
- Warmup và decay schedule.
- Dropout, stochastic depth/DropPath.
- Mixup/CutMix, RandAugment hoặc augmentation phù hợp.
- Label smoothing và loss.
- Batch size, gradient accumulation, precision.

Các yếu tố này tương tác với patch size và dữ liệu. Khi nghiên cứu tác động riêng của patch embedding, giữ recipe ổn định hoặc thiết kế một nhánh re-tuned có ngân sách tương đương.

## 12. Mở rộng ý tưởng patch sang dữ liệu khác

Patch embedding gốc được thiết kế cho ảnh dạng lưới. Một số miền dữ liệu có thể dùng ý tưởng chia vùng, nhưng cấu trúc và đơn vị token phải được định nghĩa phù hợp:

| Miền | Biến thể có thể gặp | Khác biệt cần nhớ |
| --- | --- | --- |
| Ảnh | Patch \(P_h\times P_w\) trên lưới pixel | Đây là trường hợp ViT ảnh cơ bản |
| Âm thanh | Patch trên spectrogram thời gian–tần số | Patch có hai trục vật lý; phải giữ sample rate, hop length và mask |
| Video | Tubelet embedding \(P_t\times P_h\times P_w\) | Token mang cả thông tin thời gian; số token tăng theo số frame |
| Văn bản | Token/subword embedding | Thường dùng tokenizer; không chia chuỗi thành patch pixel |
| Đồ thị | Node/edge/graph embeddings | Không có lưới đều mặc định; positional/structural encoding khác |

Với video, số tubelets gần:

\[
N=\frac{T}{P_t}\frac{H}{P_h}\frac{W}{P_w},
\]

nếu các chiều chia hết cho kích thước tubelet và không overlap. Khi tăng số frame, token count tăng tuyến tính theo \(T\), nhưng global attention có thể tăng chi phí theo bình phương tổng token.

Không nên gọi mọi dạng chia nhóm dữ liệu là patch embedding. Cần xác định rõ đơn vị đầu vào, cách giữ cấu trúc, vị trí và mục tiêu học.

## 13. Thiết kế thực nghiệm để so sánh patch embedding

### 13.1. Câu hỏi nghiên cứu

Ví dụ: “Với cùng dữ liệu, backbone Transformer, optimizer và ngân sách cập nhật, patch size 8 có cải thiện macro-F1 cho lớp đối tượng nhỏ so với patch size 16 không, và mức tăng latency/VRAM là bao nhiêu?”

Các yếu tố cần cố định hoặc công bố:

- Dataset version, split và preprocessing.
- Kiến trúc Transformer, depth, width, heads và MLP ratio.
- Positional embedding và cách xử lý độ phân giải.
- Pretraining checkpoint/dữ liệu pretraining.
- Optimizer, LR schedule, batch size và số optimizer updates.
- Augmentation, loss, regularization và checkpoint selection.
- Phần cứng, precision và cách đo latency/peak memory.

Nếu đổi patch size mà đồng thời đổi embedding dimension, depth hoặc pretraining recipe, phải gọi đó là so sánh **cấu hình tổng thể**, không phải ablation thuần patch size.

### 13.2. Bảng ablation mẫu

| Cấu hình | Patch size | Token count trên 224² | Positional embedding | Primary metric | Latency / VRAM |
| --- | ---: | ---: | --- | --- | --- |
| A | 32 | 49 | Learned absolute | Chưa đo | Chưa đo |
| B | 16 | 196 | Learned absolute | Chưa đo | Chưa đo |
| C | 8 | 784 | Learned absolute | Chưa đo | Chưa đo |
| D | 16, overlap | Tính theo stride | Learned/relative | Chưa đo | Chưa đo |

Đây là bảng thiết kế, không phải kết quả thực nghiệm. Nếu dùng checkpoint riêng cho từng patch size, cần ghi rõ khác biệt pretraining và cách chuyển trọng số.

### 13.3. Metric theo nhiệm vụ

- **Classification:** top-1/top-5 accuracy, macro-F1, calibration.
- **Detection:** mAP theo IoU, AP theo kích thước vật thể, latency.
- **Segmentation:** mIoU, Dice, boundary metric, per-class IoU.
- **OCR:** character/word error rate và độ chính xác theo kích thước chữ.
- **Robustness:** metric theo độ mờ, nhiễu, độ phân giải hoặc domain shift.
- **Hiệu năng hệ thống:** throughput, latency p50/p95, peak VRAM, tham số và FLOPs/MACs.

Chạy nhiều seed nếu cần so sánh ổn định; chọn cấu hình bằng validation rồi khóa pipeline trước khi đánh giá test.

### 13.4. Phân tích lỗi

Nếu patch nhỏ tăng accuracy nhưng VRAM vượt giới hạn, cần xác định lợi ích có đáng chi phí không. Nếu patch lớn giảm latency nhưng bỏ sót vật thể nhỏ, hãy xem AP-small hoặc metric theo kích thước thay vì chỉ mAP chung. Nếu tăng độ phân giải nhưng positional embedding nội suy làm metric giảm, thử kiểm tra interpolation, crop policy và domain mismatch.

## 14. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Số token khác dự kiến | H/W không chia hết cho P, padding hoặc stride khác | In grid \((G_h,G_w)\), kiểm tra công thức |
| Transformer báo sai embedding shape | Sai embed_dim, head dimension hoặc pos_embed length | In shape \([B,N,D]\), special tokens và pos |
| Ảnh chữ nhật bị reshape sai | Giả định grid vuông từ \(\sqrt N\) | Lưu riêng \(G_h,G_w\) |
| Load checkpoint lỗi pos_embed | Độ phân giải/grid khác hoặc số special tokens khác | Tách CLS/distill tokens rồi nội suy patch grid |
| Load checkpoint lỗi patch projection | Patch size hoặc số kênh khác | Kiểm tra Conv2d weight shape; nội suy pos không đủ |
| Model chạy được nhưng accuracy thấp | Preprocessing/checkpoint normalization sai | Kiểm tra RGB, mean/std, resize/crop |
| VRAM tăng mạnh khi giảm patch | Token count tăng, attention matrix lớn | Ước lượng \(N^2\), profile peak memory |
| Dense prediction mất biên | Patch quá lớn hoặc decoder thiếu chi tiết | Metric boundary, patch nhỏ/overlap, high-res skip |
| Attention quá tốn trên ảnh lớn | Global attention trên chuỗi dài | Window/hierarchical attention hoặc giảm token |
| Kết quả không tái lập | Seed, augmentation, sampler, checkpoint không cố định | Ghi config/seed, chạy nhiều seed |

### 14.1. Kiểm tra shape nhanh

Trước khi chạy full training, in:

- Input: \([B,C,H,W]\).
- Patch grid: \((G_h,G_w)\).
- Patch tokens: \([B,G_hG_w,D]\).
- Special tokens: số lượng và shape.
- Positional embedding: \([1,N_{\mathrm{total}},D]\).
- Transformer output: \([B,N_{\mathrm{total}},D]\).
- Head output: \([B,K]\) hoặc shape theo task.

Đây là một smoke test rẻ giúp phát hiện sai số token, chiều embedding và thứ tự lưới.

## 15. Bài tập tự kiểm tra

### Bài 1 — Tính số patch

Ảnh RGB có kích thước \(384\times256\), patch vuông \(P=16\), không overlap. Tính \(G_h,G_w,N\). Nếu thêm một CLS token, chuỗi có bao nhiêu token?

### Bài 2 — Kích thước vector patch

Ảnh có 4 kênh, patch \(8\times8\), embedding dimension \(D=128\). Vector đầu vào patch có bao nhiêu phần tử? Ma trận projection \(E\) có shape nào? Bỏ qua bias, có bao nhiêu tham số?

### Bài 3 — Chi phí attention

Ảnh \(224\times224\) chuyển từ patch 16 sang patch 8. Số patch tăng bao nhiêu lần? Số phần tử trong ma trận attention mỗi head tăng xấp xỉ bao nhiêu lần, bỏ qua CLS?

### Bài 4 — Positional embedding

Checkpoint có patch positional embeddings cho grid \(14\times14\) và một CLS token. Ảnh mới tạo grid \(24\times24\), embedding dimension giữ nguyên. Cần thay đổi phần nào của positional embedding? Có cần nội suy CLS token không?

### Bài 5 — Ảnh không chia hết

Ảnh \(230\times224\), patch 16, Conv2d kernel/stride 16 và padding 0. Grid đầu ra là bao nhiêu? Phần pixel nào bị bỏ? Nêu hai cách xử lý.

### Bài 6 — Dense prediction

Một ViT dùng patch 32 đạt accuracy phân loại tốt nhưng segmentation mất các đường biên mảnh. Nêu ít nhất ba thay đổi kiến trúc hoặc đánh giá có thể thử.

### Bài 7 — Checkpoint và patch size

Bạn có checkpoint ViT patch 16 và muốn dùng patch 8. Vì sao chỉ nội suy positional embedding là không đủ? Cần xử lý thêm thành phần nào?

### Bài 8 — Thiết kế ablation

Hãy thiết kế phép so sánh patch 8, 16 và 32 sao cho có thể diễn giải tác động của patch size. Nêu các yếu tố phải cố định, metric và chi phí hệ thống cần đo.

### Đáp án và hướng tự đối chiếu

**Bài 1.**

\[
G_h=384/16=24,\quad G_w=256/16=16,
\]

\[
N=24\times16=\boxed{384}.
\]

Có CLS token thì tổng cộng \(\boxed{385}\) token.

**Bài 2.**

\[
P^2C=8\times8\times4=\boxed{256}.
\]

Ma trận projection có shape \(E\in\mathbb R^{256\times128}\). Số trọng số không tính bias:

\[
256\times128=\boxed{32\,768}.
\]

Nếu có bias thì cộng thêm 128 tham số.

**Bài 3.** Patch 16 có \(14\times14=196\) token; patch 8 có \(28\times28=784\) token, tăng \(\boxed{4}\) lần. Số phần tử attention tăng:

\[
(784/196)^2=4^2=\boxed{16}
\]

lần, bỏ qua CLS và các chi tiết triển khai.

**Bài 4.** Giữ CLS embedding riêng; reshape 196 patch positions thành lưới \(14\times14\), nội suy bicubic thành \(24\times24\), flatten và ghép lại với CLS. **Không nội suy CLS token**, vì nó không phải vị trí trên lưới ảnh.

**Bài 5.** Với padding 0, grid:

\[
G_h=\lfloor230/16\rfloor=14,\qquad
G_w=\lfloor224/16\rfloor=14.
\]

6 hàng pixel cuối ở đáy ảnh không được đưa vào patch. Có thể resize/crop ảnh về kích thước chia hết cho 16 hoặc pad cạnh dưới đến 240 rồi xử lý patch biên/mask phù hợp.

**Bài 6.** Có thể thử patch nhỏ hơn (16 hoặc 8), overlapping patch embedding, thêm convolutional stem/high-resolution features, dùng hierarchical backbone hoặc decoder với skip connections. Cần đo boundary F-score, IoU theo kích thước vật thể và chất lượng segmentation theo vùng, không chỉ accuracy classification.

**Bài 7.** Patch projection checkpoint patch 16 nhận vector \(16^2C\), trong khi patch 8 nhận vector \(8^2C\); shape trọng số và nội dung mỗi token khác nhau. Cần thích nghi hoặc khởi tạo lại patch projection (có thể dùng chiến lược chuyển trọng số có cơ sở), sau đó fine-tune/huấn luyện và đánh giá. Nội suy positional embedding chỉ thay đổi số lượng/vị trí token, không sửa phép chiếu đầu vào.

**Bài 8.** Giữ cùng dataset/split, preprocessing, Transformer depth/width/heads, optimizer, scheduler, ngân sách updates, augmentation, quy tắc checkpoint và pretrained data; nếu không thể giữ tương đương, phải công bố. Chạy nhiều seed, chọn bằng validation. Đo primary metric phù hợp nhiệm vụ, metric theo nhóm/kích thước, throughput, latency, peak VRAM, số tham số và FLOPs/MACs. Ghi rõ positional embedding và cách xử lý resolution/checkpoint cho từng patch size.

## 16. Checklist trước khi triển khai ViT

- [ ] Input channels, RGB/BGR, resize/crop và normalization khớp cấu hình/checkpoint.
- [ ] Patch size, stride, padding và grid \((G_h,G_w)\) đã được xác định.
- [ ] Số patch \(N=G_hG_w\) và token count gồm special tokens đúng.
- [ ] Patch projection có đúng input channels, kernel, stride và embedding dimension.
- [ ] Positional embedding khớp grid và thứ tự patch; interpolation xử lý đúng special tokens.
- [ ] CLS pooling hoặc global average pooling khớp kiến trúc/checkpoint.
- [ ] Attention memory/throughput phù hợp độ phân giải và batch size.
- [ ] Dense task có decoder/feature pyramid và metric không gian phù hợp.
- [ ] Pretraining, fine-tuning, optimizer, scheduler và regularization được ghi lại.
- [ ] Ablation giữ các yếu tố cần thiết cố định và dùng validation để chọn cấu hình.
- [ ] Test độc lập, nhiều seed và chi phí hệ thống được báo cáo khi cần.

**Ghi nhớ:** ViT biến ảnh thành chuỗi patch tokens bằng phép chiếu học được, bổ sung thông tin vị trí rồi dùng Transformer để kết hợp ngữ cảnh. Patch size quyết định độ chi tiết không gian và độ dài chuỗi; positional embedding phải tương thích với grid; kiến trúc phân cấp hoặc attention theo cửa sổ giúp mở rộng lên ảnh lớn. Khi thiết kế và đánh giá, hãy theo dõi đồng thời **chất lượng biểu diễn, cấu trúc không gian, chi phí attention và tính tương thích checkpoint**. Kết luận cuối cùng cần dựa trên thực nghiệm có đối chứng, không chỉ dựa vào số token hoặc receptive field lý thuyết.
