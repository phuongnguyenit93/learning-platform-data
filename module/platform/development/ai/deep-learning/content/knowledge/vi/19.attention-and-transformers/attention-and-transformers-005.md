# Cấu trúc Transformer block với residual, normalization và feed-forward

Transformer được xây dựng từ các **block** lặp lại. Mỗi block kết hợp cơ chế attention để trao đổi thông tin giữa các token, mạng feed-forward để biến đổi biểu diễn của từng token, residual connection để duy trì đường truyền thông tin và normalization để ổn định quá trình tối ưu. Hiểu cách các thành phần này phối hợp giúp người học đọc được kiến trúc encoder/decoder, chọn Pre-LayerNorm hay Post-LayerNorm và triển khai block bằng PyTorch.

Bài thuộc chương **Attention và Transformer** của module **AI_DEEP_LEARNING**: thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

Sau bài học, người học có thể:

- Mô tả luồng dữ liệu trong một Transformer encoder block và decoder block.
- Giải thích Multi-Head Attention, residual connection, normalization và position-wise feed-forward network.
- Viết phương trình và phân biệt Pre-LN với Post-LN.
- Hiểu LayerNorm, RMSNorm và vị trí áp dụng normalization.
- Triển khai một Pre-LN Transformer block bằng PyTorch, kiểm tra shape và padding mask.
- Phân tích vai trò của dropout, activation, gated FFN và các lựa chọn huấn luyện.

## 1. Tổng quan một Transformer block

Một encoder block tiêu chuẩn gồm hai sublayer chính:

1. **Multi-Head Self-Attention (MHSA):** mỗi token kết hợp thông tin từ các token khác trong chuỗi.
2. **Position-wise Feed-Forward Network (FFN):** biến đổi biểu diễn của từng token qua các lớp tuyến tính và activation.

Mỗi sublayer có một nhánh biến đổi và một residual connection. Normalization được đặt trước hoặc sau phép cộng residual tùy kiến trúc.

~~~text
Input token representations
          |
          v
   Multi-Head Attention
          |
       Dropout
          |
      Residual Add <------ đường tắt từ input
          |
      Normalization
          |
          v
   Feed-Forward Network
          |
       Dropout
          |
      Residual Add <------ đường tắt từ attention output
          |
      Normalization
          |
          v
     Output representations
~~~

Sơ đồ trên mô tả một cách bố trí Post-LN. Trong Pre-LN, normalization được đặt trước attention và FFN, còn residual addition tạo đầu ra của mỗi sublayer. Phần tiếp theo sẽ viết rõ hai phương án.

### 1.1. Shape của tensor

Với batch-first convention, đầu vào thường có dạng:

$$
X\in\mathbb{R}^{B\times T\times D},
$$

trong đó:

- \(B\): batch size.
- \(T\): số token trong chuỗi.
- \(D\): embedding dimension hoặc model dimension.

Một Transformer block chuẩn giữ nguyên \(B,T,D\) ở đầu vào và đầu ra. Attention trộn thông tin giữa các vị trí token, FFN biến đổi chiều đặc trưng bên trong rồi chiếu trở lại \(D\), còn residual addition yêu cầu hai nhánh có cùng shape.

Nếu muốn thay đổi model dimension, cần có phép chiếu phù hợp trước khi cộng residual; không thể cộng trực tiếp hai tensor khác kích thước.

## 2. Multi-Head Self-Attention bên trong block

Attention tạo các vector Query, Key và Value từ biểu diễn đầu vào:

$$
Q=XW_Q,\qquad K=XW_K,\qquad V=XW_V.
$$

Scaled dot-product attention được tính:

$$
\operatorname{Attention}(Q,K,V)=
\operatorname{softmax}
\left(\frac{QK^\top}{\sqrt{d_k}}+M\right)V,
$$

trong đó \(d_k\) là chiều của key trong một head và \(M\) đại diện cho mask hoặc bias attention phù hợp. Những vị trí bị cấm thường nhận giá trị rất âm trước softmax để xác suất chú ý gần bằng 0.

### 2.1. Multi-head attention

Thay vì chỉ dùng một phép attention, Multi-Head Attention chia biểu diễn thành nhiều head:

$$
\operatorname{head}_i=
\operatorname{Attention}(Q_i,K_i,V_i),
$$

$$
\operatorname{MHA}(X)=
\operatorname{Concat}(\operatorname{head}_1,\ldots,
\operatorname{head}_h)W_O.
$$

Mỗi head có thể học một kiểu quan hệ hoặc phép tổng hợp thông tin khác nhau. Tuy nhiên, không nên mặc định mỗi head tương ứng một khái niệm ngữ nghĩa rõ ràng; cách diễn giải head cần được kiểm chứng.

Trong cấu hình phổ biến, \(D\) chia hết cho số head \(h\), và chiều mỗi head là:

$$
d_k=D/h.
$$

Ví dụ \(D=512\), \(h=8\) thì mỗi head có chiều 64. Sau khi ghép các head và chiếu qua \(W_O\), attention output trở về chiều \(D=512\), phù hợp để cộng với residual.

### 2.2. Self-attention, cross-attention và causal attention

- **Self-attention:** Q, K và V được tạo từ cùng một chuỗi biểu diễn. Encoder thường dùng self-attention hai chiều.
- **Causal self-attention:** mỗi vị trí chỉ được nhìn thấy vị trí trước đó và chính nó. Decoder tự hồi quy dùng causal mask để không truy cập token tương lai.
- **Cross-attention:** Q đến từ decoder, còn K và V đến từ encoder output hoặc một nguồn memory khác.

Trong decoder của Transformer encoder-decoder, một block thường có ba sublayer: causal self-attention, cross-attention và FFN. Mỗi sublayer có residual connection và normalization tương ứng.

### 2.3. Attention mask và padding mask

Mask quyết định cặp token nào được phép tương tác. Causal mask và key padding mask giải quyết hai vấn đề khác nhau:

- Causal mask ngăn token nhìn vào tương lai.
- Key padding mask ngăn các vị trí PAD được dùng làm key/value.

Khi dùng PyTorch, phải kiểm tra quy ước boolean của API. Với nn.MultiheadAttention, key_padding_mask=True đánh dấu key cần bỏ qua. Với nn.TransformerEncoder, src_key_padding_mask=True cũng đánh dấu vị trí bị che. Một số API attention cấp thấp có quy ước boolean khác, vì vậy không sao chép mask giữa các API mà chưa kiểm tra.

## 3. Position-wise Feed-Forward Network

Sau attention, mỗi token đi qua một mạng feed-forward riêng theo vị trí. Cùng một bộ trọng số FFN được dùng cho tất cả vị trí trong chuỗi; FFN không trực tiếp trộn thông tin giữa các token.

Một FFN tiêu chuẩn gồm hai lớp tuyến tính và một activation:

$$
\operatorname{FFN}(x)=
W_2\,\sigma(W_1x+b_1)+b_2.
$$

Trong đó:

- \(W_1\) mở rộng chiều từ \(D\) lên \(D_{\mathrm{ff}}\).
- \(\sigma\) thường là ReLU hoặc GELU.
- \(W_2\) chiếu từ \(D_{\mathrm{ff}}\) trở lại \(D\).

Giá trị thường gặp là \(D_{\mathrm{ff}}\approx4D\), nhưng đây là lựa chọn thiết kế, không phải yêu cầu bắt buộc.

### 3.1. FFN biến đổi từng token, attention trộn token

Nếu đầu vào có shape [B,T,D], phép FFN có thể được hiểu như:

1. Áp dụng cùng một linear projection lên chiều D cho mỗi token.
2. Mở rộng thành [B,T,D_ff].
3. Áp dụng activation.
4. Chiếu về [B,T,D].

Các vị trí không tương tác trực tiếp với nhau trong FFN chuẩn. Sự trao đổi thông tin theo chiều T xảy ra ở attention.

### 3.2. Vì sao FFN thường mở rộng chiều?

Lớp đầu mở rộng biểu diễn sang một không gian trung gian lớn hơn. Activation tạo tính phi tuyến; lớp thứ hai kết hợp và nén về model dimension. Nếu chỉ dùng một phép biến đổi tuyến tính duy nhất mà không có activation, hai linear layers liên tiếp có thể gộp thành một linear layer tương đương, nên không tạo thêm khả năng biểu diễn phi tuyến.

### 3.3. Activation và gated FFN

Các lựa chọn thường gặp:

- **ReLU:** đơn giản, đặt giá trị âm về 0.
- **GELU:** activation trơn, được dùng rộng rãi trong Transformer.
- **SwiGLU/GEGLU:** kết hợp một nhánh nội dung với một nhánh gate để điều tiết thông tin.

Một dạng SwiGLU có thể viết:

$$
\operatorname{SwiGLU}(x)=
\operatorname{SiLU}(xW_g)\odot(xW_v),
$$

$$
\operatorname{FFN}_{\mathrm{gated}}(x)=
\operatorname{SwiGLU}(x)W_o.
$$

Gated FFN có cấu trúc và số tham số khác FFN hai lớp cơ bản. Khi so sánh hai kiến trúc, cần tính đến chiều trung gian và số tham số thực tế thay vì chỉ giữ cùng một con số \(D_{\mathrm{ff}}\).

## 4. Residual connection: đường truyền thông tin và gradient

Residual connection cộng đầu vào của một sublayer với kết quả biến đổi:

$$
y=x+F(x).
$$

Trong Transformer, \(F(x)\) có thể là attention output hoặc FFN output sau dropout. Đường tắt giữ lại một đường truyền trực tiếp từ \(x\) đến \(y\), trong khi nhánh \(F(x)\) học phần biến đổi bổ sung.

### 4.1. Tác động đến lan truyền gradient

Đạo hàm theo đầu vào:

$$
\frac{\partial y}{\partial x}
=I+\frac{\partial F(x)}{\partial x}.
$$

Thành phần identity \(I\) tạo đường gradient trực tiếp. Nó giúp tín hiệu gradient có thể đi qua nhiều block dễ dàng hơn so với một chuỗi chỉ có phép biến đổi nối tiếp.

Residual connection không bảo đảm gradient luôn ổn định: nhánh \(F\) vẫn có thể tạo gradient lớn hoặc nhỏ, và normalization, initialization, learning rate cùng độ sâu đều ảnh hưởng. Tuy nhiên, đường tắt là một thành phần quan trọng giúp huấn luyện mạng sâu.

### 4.2. Vì sao hai nhánh phải cùng shape?

Phép cộng \(x+F(x)\) được thực hiện theo từng phần tử. Do đó, nhánh biến đổi thường phải trả về đúng model dimension và cùng batch/token dimensions với residual branch.

Nếu input dimension khác output dimension, có thể chiếu shortcut:

$$
y=W_sx+F(x),
$$

trong đó \(W_s\) đưa residual về đúng shape. Transformer block thông thường giữ \(D\) cố định nên không cần projection shortcut.

### 4.3. Dropout đặt ở đâu?

Dropout thường được áp dụng lên nhánh biến đổi trước khi cộng residual:

$$
y=x+\operatorname{Dropout}(F(x)).
$$

Đường tắt identity thường được giữ nguyên. Attention cũng có thể có dropout trên attention probabilities; FFN có thể có dropout giữa các lớp và/hoặc trên output. Các vị trí này có vai trò khác nhau và tùy kiến trúc.

Khi gọi model.eval(), dropout được tắt. Nếu quên chuyển sang evaluation mode, đầu ra suy luận có thể tiếp tục ngẫu nhiên.

## 5. Normalization: LayerNorm và RMSNorm

Normalization điều chỉnh phân phối activation để việc tối ưu dễ kiểm soát hơn. Transformer thường dùng normalization theo chiều đặc trưng của từng token thay vì BatchNorm trên thống kê toàn batch.

### 5.1. LayerNorm

Với vector đặc trưng \(x\in\mathbb{R}^{D}\), LayerNorm tính trung bình và phương sai theo chiều D:

$$
\mu=\frac{1}{D}\sum_{j=1}^{D}x_j,
\qquad
\sigma^2=\frac{1}{D}\sum_{j=1}^{D}(x_j-\mu)^2.
$$

Sau đó chuẩn hóa và áp dụng tham số học được:

$$
\operatorname{LN}(x)=
\gamma\odot
\frac{x-\mu}{\sqrt{\sigma^2+\epsilon}}+\beta.
$$

Trong tensor [B,T,D], LayerNorm(D) tính thống kê riêng cho từng cặp batch-token trên chiều cuối D. Nó không lấy trung bình qua các mẫu trong batch như BatchNorm.

### 5.2. RMSNorm

RMSNorm chuẩn hóa theo root mean square:

$$
\operatorname{RMS}(x)=
\sqrt{\frac{1}{D}\sum_{j=1}^{D}x_j^2+\epsilon},
$$

$$
\operatorname{RMSNorm}(x)=
\gamma\odot\frac{x}{\operatorname{RMS}(x)}.
$$

RMSNorm không trừ mean như LayerNorm và thường không có bias cộng \(\beta\) trong dạng cơ bản. Nó có thể giảm một số phép tính, nhưng lợi ích tốc độ thực tế phụ thuộc kernel và phần cứng.

### 5.3. Vì sao Transformer ít dùng BatchNorm?

BatchNorm thường tính thống kê theo batch (và có thể theo spatial dimensions tùy module). Với chuỗi có độ dài khác nhau, padding, batch size thay đổi và các token có vị trí/ngữ nghĩa khác nhau, thống kê batch có thể không thuận tiện. LayerNorm hoạt động độc lập trên vector đặc trưng của từng token, không phụ thuộc batch size theo cách đó.

Điều này không có nghĩa BatchNorm không thể dùng trong bất kỳ mô hình chuỗi nào; chỉ là LayerNorm/RMSNorm phù hợp hơn với cấu trúc Transformer tiêu chuẩn.

## 6. Pre-LN và Post-LN

Vị trí normalization tương đối với residual addition tạo ra hai cách bố trí phổ biến.

### 6.1. Post-LayerNorm

Post-LN chuẩn hóa sau phép cộng residual:

$$
x'=\operatorname{LN}\left(
x+\operatorname{Dropout}(\operatorname{MHA}(x))
\right),
$$

$$
y=\operatorname{LN}\left(
x'+\operatorname{Dropout}(\operatorname{FFN}(x'))
\right).
$$

Đây là cách bố trí trong Transformer encoder gốc năm 2017. Mỗi sublayer tạo ra kết quả residual rồi LayerNorm chuẩn hóa kết quả đó.

### 6.2. Pre-LayerNorm

Pre-LN chuẩn hóa đầu vào trước mỗi sublayer:

$$
x'=x+\operatorname{Dropout}(
\operatorname{MHA}(\operatorname{LN}(x))
),
$$

$$
y=x'+\operatorname{Dropout}(
\operatorname{FFN}(\operatorname{LN}(x'))
).
$$

Residual path đi qua block mà không phải đi qua LayerNorm ở mỗi phép cộng. Cách này thường giúp tối ưu mạng sâu ổn định và ít phụ thuộc warmup hơn trong nhiều cấu hình thực tế. Một số mô hình Pre-LN đặt thêm final LayerNorm sau stack block.

### 6.3. So sánh trực tiếp

| Đặc điểm | Post-LN | Pre-LN |
|---|---|---|
| Vị trí LayerNorm | Sau residual addition | Trước sublayer |
| Công thức sublayer | LN(x + F(x)) | x + F(LN(x)) |
| Đường residual | Đi qua normalization sau phép cộng | Identity path được giữ trực tiếp qua sublayer |
| Tối ưu mạng sâu | Có thể nhạy hơn với initialization và warmup | Thường dễ tối ưu hơn ở mạng sâu |
| Final norm | Thường không cần final norm riêng trong dạng cơ bản | Nhiều thiết kế thêm final LayerNorm sau stack |
| Quan hệ với Transformer gốc | Cách bố trí trong bài báo gốc | Biến thể được dùng rộng rãi trong nhiều mô hình sau này |

Không có một vị trí normalization tốt nhất trong mọi trường hợp. Kết quả còn phụ thuộc độ sâu, optimizer, learning rate, initialization, residual scaling và dữ liệu. Khi thay Pre-LN bằng Post-LN hoặc ngược lại, nên điều chỉnh và kiểm chứng recipe huấn luyện.

### 6.4. Pre-LN không có nghĩa bỏ normalization

Pre-LN vẫn chuẩn hóa đầu vào của attention và FFN. Khác biệt là vị trí chuẩn hóa so với residual addition. Trong nhiều stack Pre-LN, final norm ở đầu ra giúp chuẩn hóa biểu diễn cuối trước head hoặc decoder.

## 7. Luồng của encoder block và decoder block

### 7.1. Encoder block

Encoder block thường gồm:

1. Self-attention không causal, có thể dùng padding mask.
2. Residual addition và normalization.
3. FFN theo từng token.
4. Residual addition và normalization.

Encoder có thể cho mỗi token chú ý tới các token khác trong chuỗi, bao gồm cả vị trí đứng sau, miễn là chúng không bị mask.

### 7.2. Decoder-only block

Decoder-only Transformer thường dùng causal self-attention:

1. Pre/Post norm tùy thiết kế.
2. Causal self-attention.
3. Residual addition.
4. FFN.
5. Residual addition.

Không có cross-attention tới encoder memory trong decoder-only block tiêu chuẩn. Causal mask bảo đảm dự đoán tại vị trí t không dùng token tương lai.

### 7.3. Encoder-decoder decoder block

Decoder trong kiến trúc encoder-decoder thường có ba sublayer:

1. Masked self-attention trên chuỗi đích.
2. Cross-attention với encoder output.
3. FFN.

Mỗi sublayer có residual và normalization. Trong cross-attention, decoder state tạo query; encoder output tạo key và value. Nhờ đó, decoder vừa giữ ngữ cảnh chuỗi đích vừa truy cập thông tin nguồn.

## 8. Ví dụ PyTorch: Pre-LN Transformer block

Ví dụ sau dùng nn.MultiheadAttention với batch-first tensor. Hai residual branch được giữ riêng; LayerNorm được đặt trước attention và FFN.

### 8.1. Cài đặt block

~~~python
import torch
from torch import nn

class PreNormTransformerBlock(nn.Module):
    def __init__(
        self,
        d_model=256,
        num_heads=8,
        d_ff=1024,
        dropout=0.1,
    ):
        super().__init__()
        self.norm1 = nn.LayerNorm(d_model)
        self.attn = nn.MultiheadAttention(
            embed_dim=d_model,
            num_heads=num_heads,
            dropout=dropout,
            batch_first=True,
        )
        self.attn_residual_dropout = nn.Dropout(dropout)

        self.norm2 = nn.LayerNorm(d_model)
        self.ffn = nn.Sequential(
            nn.Linear(d_model, d_ff),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(d_ff, d_model),
        )
        self.ffn_residual_dropout = nn.Dropout(dropout)

    def forward(
        self,
        x,
        key_padding_mask=None,
        attn_mask=None,
    ):
        # Pre-LN attention sublayer.
        h = self.norm1(x)
        attn_out, _ = self.attn(
            h, h, h,
            key_padding_mask=key_padding_mask,
            attn_mask=attn_mask,
            need_weights=False,
        )
        x = x + self.attn_residual_dropout(attn_out)

        # Pre-LN feed-forward sublayer.
        h = self.norm2(x)
        ffn_out = self.ffn(h)
        x = x + self.ffn_residual_dropout(ffn_out)
        return x

block = PreNormTransformerBlock(
    d_model=256,
    num_heads=8,
    d_ff=1024,
    dropout=0.1,
)

x = torch.randn(4, 20, 256)
output = block(x)
print(output.shape)  # [4, 20, 256]
~~~

key_padding_mask có shape [B,T] và True đánh dấu key bị bỏ qua. attn_mask dùng để giới hạn cặp query-key, ví dụ causal mask. Quy ước boolean của nn.MultiheadAttention cần được giữ đúng khi tạo mask.

### 8.2. Tạo causal mask

Với nn.MultiheadAttention, có thể tạo boolean mask trong đó True biểu thị vị trí không được chú ý:

~~~python
seq_len = 20
causal_mask = torch.triu(
    torch.ones(seq_len, seq_len, dtype=torch.bool),
    diagonal=1,
)

x = torch.randn(4, seq_len, 256)
output = block(x, attn_mask=causal_mask)
print(output.shape)
~~~

Hàng i, cột j của mask là True khi j lớn hơn i, tức query tại i không được nhìn key tương lai j. Nếu đồng thời có padding, truyền cả key_padding_mask và attn_mask với shape/quy ước đúng.

### 8.3. Xếp chồng nhiều block và final norm

~~~python
class PreNormTransformerEncoder(nn.Module):
    def __init__(
        self,
        num_layers=6,
        d_model=256,
        num_heads=8,
        d_ff=1024,
        dropout=0.1,
    ):
        super().__init__()
        self.layers = nn.ModuleList([
            PreNormTransformerBlock(
                d_model=d_model,
                num_heads=num_heads,
                d_ff=d_ff,
                dropout=dropout,
            )
            for _ in range(num_layers)
        ])
        self.final_norm = nn.LayerNorm(d_model)

    def forward(self, x, key_padding_mask=None):
        for layer in self.layers:
            x = layer(
                x,
                key_padding_mask=key_padding_mask,
            )
        return self.final_norm(x)

encoder = PreNormTransformerEncoder()
x = torch.randn(4, 20, 256)
padding_mask = torch.zeros(4, 20, dtype=torch.bool)
padding_mask[0, 16:] = True
padding_mask[1, 18:] = True
output = encoder(x, key_padding_mask=padding_mask)
print(output.shape)  # [4, 20, 256]
~~~

Ví dụ minh họa final LayerNorm sau stack. Vị trí final norm là một phần của thiết kế kiến trúc; khi tái tạo một mô hình cụ thể, phải tuân theo đúng cấu hình của mô hình đó.

## 9. Dùng TransformerEncoderLayer có sẵn

PyTorch cung cấp nn.TransformerEncoderLayer, cho phép chọn thứ tự normalization qua tham số norm_first:

~~~python
import torch
from torch import nn

pre_norm_layer = nn.TransformerEncoderLayer(
    d_model=256,
    nhead=8,
    dim_feedforward=1024,
    dropout=0.1,
    activation="gelu",
    batch_first=True,
    norm_first=True,
)

post_norm_layer = nn.TransformerEncoderLayer(
    d_model=256,
    nhead=8,
    dim_feedforward=1024,
    dropout=0.1,
    activation="gelu",
    batch_first=True,
    norm_first=False,
)

x = torch.randn(4, 20, 256)
pre_y = pre_norm_layer(x)
post_y = post_norm_layer(x)
print(pre_y.shape, post_y.shape)
~~~

- norm_first=True: Pre-LN.
- norm_first=False: Post-LN.
- batch_first=True: đầu vào có dạng [B,T,D].
- dim_feedforward: chiều ẩn của FFN.
- activation: activation trong FFN.

Nếu dùng nhiều layer, có thể tạo nn.TransformerEncoder và truyền mask/src_key_padding_mask tương ứng. Đọc tài liệu theo phiên bản PyTorch để xác nhận API mask, kiểu tensor và các tham số tùy chọn.

## 10. Ước lượng tham số và chi phí của một block

Giả sử model dimension là D, số head là h và FFN dimension là D_ff. Bỏ qua bias và normalization parameters:

### 10.1. Attention projections

Self-attention thường có bốn phép chiếu lớn:

- W_Q: D × D.
- W_K: D × D.
- W_V: D × D.
- W_O: D × D.

Tổng số tham số xấp xỉ:

$$
P_{\mathrm{attn}}\approx4D^2.
$$

Số head chủ yếu chia cách biểu diễn thành nhiều không gian con; nếu tổng D giữ nguyên, số tham số projection không tự tăng tuyến tính theo số head.

### 10.2. FFN parameters

Hai phép chiếu FFN có số tham số xấp xỉ:

$$
P_{\mathrm{FFN}}\approx2D D_{\mathrm{ff}}.
$$

Nếu \(D_{\mathrm{ff}}=4D\):

$$
P_{\mathrm{FFN}}\approx8D^2.
$$

Trong cấu hình này, FFN có thể chiếm phần lớn tham số tuyến tính của block. Cần tính thêm bias, LayerNorm, embedding và các thành phần khác khi báo tổng tham số.

### 10.3. Chi phí theo độ dài chuỗi

Attention dense có phần tương tác query-key và tổng hợp value với chi phí xấp xỉ:

$$
O(BT^2D).
$$

Các projection và FFN có chi phí gần tuyến tính theo T khi D và D_ff cố định, ví dụ O(BTD^2) và O(BTDD_ff). Với chuỗi dài, attention pairwise có thể trở thành nút thắt về compute và bộ nhớ.

Normalization và residual addition có chi phí tuyến tính theo số phần tử tensor, thường nhỏ hơn các phép projection lớn nhưng vẫn cần tính khi tối ưu hiệu năng.

## 11. Các biến thể và lựa chọn thiết kế

### 11.1. Pre-LN, Post-LN và residual scaling

Ngoài việc đặt LayerNorm trước hay sau residual, một số kiến trúc điều chỉnh biên độ nhánh residual:

$$
y=x+\alpha F(x),
$$

với \(\alpha\) là hệ số cố định hoặc tham số học được. LayerScale và các phương pháp residual scaling có thể giúp kiểm soát tín hiệu trong mạng sâu. Giá trị và cách khởi tạo phụ thuộc kiến trúc; không áp dụng một hệ số chung cho mọi mô hình.

### 11.2. DropPath / stochastic depth

Dropout thường bỏ ngẫu nhiên activation hoặc attention probability. **Stochastic depth** có thể bỏ cả nhánh residual trong lúc huấn luyện với xác suất nhất định, thường theo lịch thay đổi theo độ sâu. Nó hoạt động ở mức block/nhánh, khác dropout theo phần tử.

Khi dùng stochastic depth, phải bảo đảm cách scale nhánh phù hợp để kỳ vọng activation giữa train và inference được kiểm soát.

### 11.3. Gated FFN

SwiGLU hoặc GEGLU tăng khả năng điều tiết thông tin qua gate. Đổi lại, chúng có thể dùng thêm phép chiếu và thay đổi chi phí. Khi so sánh với FFN ReLU/GELU, cần điều chỉnh chiều trung gian để so sánh ngân sách tham số hoặc compute hợp lý.

### 11.4. RMSNorm

RMSNorm được dùng trong nhiều mô hình Transformer hiện đại. Nó bỏ phép trừ mean so với LayerNorm và chỉ chuẩn hóa theo RMS. Việc thay norm có thể ảnh hưởng tối ưu hóa, độ ổn định và tương thích checkpoint; không thay thế trực tiếp trong mô hình đã huấn luyện nếu không đánh giá lại.

### 11.5. Parallel attention và FFN

Một số thiết kế có thể tính attention branch và FFN branch song song từ cùng một biểu diễn đầu vào rồi kết hợp. Cách này khác block tuần tự tiêu chuẩn; thứ tự và phép cộng nhánh phải được mô tả rõ vì nó thay đổi luồng thông tin.

## 12. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Bỏ residual connection | Mất đường truyền identity, mạng sâu có thể khó tối ưu hơn | Giữ residual path và kiểm tra shape hai nhánh |
| Cộng hai tensor khác model dimension | Lỗi shape hoặc phải broadcast ngoài ý muốn | Chiếu nhánh về cùng D trước khi cộng |
| Đặt LayerNorm sai vị trí so với kiến trúc dự kiến | Khác mô hình gốc và động lực tối ưu | Viết rõ công thức Pre-LN/Post-LN và kiểm tra norm_first |
| Nghĩ Pre-LN nghĩa là không có normalization sau stack | Biểu diễn cuối khác cấu hình dự kiến | Kiểm tra final norm của kiến trúc |
| Dùng BatchNorm thay LayerNorm mà không đánh giá | Thống kê phụ thuộc batch/độ dài và phân phối token | Chọn normalization phù hợp và ablation |
| Quên chiếu FFN về D | Không cộng được residual | Dùng lớp linear cuối có output dimension D |
| Nhầm FFN trộn thông tin giữa token | Hiểu sai vai trò của sublayer | Nhớ FFN dùng chung weights theo vị trí, attention mới trộn token |
| Dùng causal mask sai chiều | Token nhìn thấy tương lai hoặc không nhìn được quá khứ | Kiểm tra quy ước hàng=query, cột=key |
| Mask PAD chỉ trong attention, không trong loss/pooling | PAD vẫn ảnh hưởng mục tiêu hoặc biểu diễn cuối | Dùng loss mask và masked pooling riêng |
| Dropout vẫn bật khi inference | Kết quả dự đoán không ổn định | Gọi eval mode |
| Tăng số head mà không kiểm tra D chia hết | Cấu hình attention không hợp lệ | Chọn D và số head tương thích |
| So sánh FFN thường và SwiGLU cùng d_ff nhưng bỏ qua số tham số | Kết luận compute không công bằng | Báo hidden width, parameter count và FLOPs |
| Thay LayerNorm bằng RMSNorm trên checkpoint có sẵn | Sai khác biểu diễn và tham số norm | Huấn luyện/finetune và đánh giá lại có chủ đích |

## 13. Quy trình thực nghiệm kiểm tra cấu trúc Transformer block

Khi thử các cấu hình block, nên thay đổi từng thành phần có chủ đích:

| Thí nghiệm | Thay đổi | Câu hỏi |
|---|---|---|
| A | Pre-LN so với Post-LN | Độ ổn định và tốc độ hội tụ thay đổi thế nào? |
| B | LayerNorm so với RMSNorm | Chất lượng, tốc độ và bộ nhớ có khác biệt không? |
| C | GELU FFN so với SwiGLU | Gated FFN có cải thiện dưới cùng ngân sách không? |
| D | Dropout rate hoặc stochastic depth | Mức regularization nào phù hợp? |
| E | D_ff khác nhau | Chiều FFN ảnh hưởng capacity và compute ra sao? |
| F | Residual scaling | Mạng sâu có ổn định hơn không? |

Giữ cố định hoặc ghi rõ:

- Dữ liệu, split, preprocessing, tokenizer và sequence length.
- Số layer, model dimension, số head và số tham số.
- Optimizer, learning rate, warmup, weight decay và batch/token budget.
- Dropout, seed, precision, gradient clipping và lịch huấn luyện.
- Checkpoint selection và metric validation.
- Thời gian, throughput, peak memory và phần cứng.

Khi so sánh Pre-LN và Post-LN, không nên chỉ nhìn loss ở một bước. Theo dõi đường cong train/validation, gradient norm, learning rate, số bước tới mức chất lượng mục tiêu và độ ổn định giữa các seed.

## 14. Bài tập tự kiểm tra

1. Một Transformer encoder block tiêu chuẩn có những sublayer chính nào?
2. Với tensor đầu vào [B,T,D], vì sao đầu ra attention phải được chiếu về D trước khi cộng residual?
3. FFN có trộn thông tin giữa các token không? Giải thích.
4. Nếu D=512 và số head là 8, chiều mỗi head là bao nhiêu?
5. Viết phương trình Post-LN cho một attention sublayer.
6. Viết phương trình Pre-LN cho một FFN sublayer.
7. Vì sao residual connection tạo đường gradient trực tiếp?
8. LayerNorm trong tensor [B,T,D] tính mean/variance theo chiều nào?
9. Nêu điểm khác nhau chính giữa LayerNorm và RMSNorm.
10. Trong decoder-only Transformer, causal mask ngăn điều gì?
11. Một block có D=256 và D_ff=1024. Ước lượng số tham số FFN, bỏ qua bias.
12. Vì sao khi so sánh GELU FFN và SwiGLU phải cân nhắc số tham số/compute?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Multi-Head Self-Attention và position-wise Feed-Forward Network; mỗi sublayer có residual và normalization.
2. Residual addition là phép cộng theo từng phần tử nên hai nhánh phải có cùng shape [B,T,D].
3. Không. FFN áp dụng cùng một phép biến đổi lên từng token độc lập; attention trộn thông tin giữa token.
4. 512/8 = 64.
5. x' = LN(x + Dropout(MHA(x))).
6. y = x' + Dropout(FFN(LN(x'))).
7. Đạo hàm của x+F(x) chứa thành phần identity I, tạo đường truyền gradient qua nhánh tắt.
8. Theo chiều đặc trưng cuối D, riêng cho mỗi token trong mỗi mẫu.
9. LayerNorm trừ mean rồi chia theo độ lệch chuẩn; RMSNorm chia theo root mean square mà không trừ mean trong dạng cơ bản.
10. Ngăn vị trí t truy cập token tương lai sau t.
11. 2DD_ff = 2 × 256 × 1024 = 524,288 tham số trọng số, chưa tính bias.
12. Gated FFN có các phép chiếu/nhánh gate khác nên cùng hidden width không nhất thiết cùng số tham số hoặc compute; cần so sánh dưới ngân sách được xác định.

</details>

**Ghi nhớ:** Transformer block phối hợp attention để trao đổi thông tin giữa token, FFN để biến đổi từng token, residual để duy trì đường truyền identity và normalization để kiểm soát activation. Pre-LN chuẩn hóa trước sublayer; Post-LN chuẩn hóa sau residual addition. Khi triển khai hoặc so sánh mô hình, phải giữ đúng shape residual, mask, vị trí norm, chiều FFN và recipe huấn luyện.
