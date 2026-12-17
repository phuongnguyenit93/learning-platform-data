# Attention theo cửa sổ và biểu diễn phân cấp cho ảnh

Vision Transformer (ViT) đưa ảnh về một chuỗi patch token rồi dùng self-attention để mô hình hóa quan hệ giữa các vùng ảnh. Cách làm này linh hoạt, nhưng self-attention toàn cục có chi phí tăng theo bình phương số token. Khi độ phân giải ảnh tăng, số patch tăng nhanh và attention trở nên tốn bộ nhớ lẫn phép tính.

Một hướng giải quyết là **attention theo cửa sổ (window-based attention)**: chia feature map thành các cửa sổ nhỏ và chỉ cho token trong cùng cửa sổ tương tác ở mỗi block. Để thông tin không bị mắc kẹt trong những cửa sổ cố định, các block kế tiếp có thể **dịch cửa sổ (shifted windows)**, cho phép token ở hai cửa sổ cũ trao đổi thông tin. Kết hợp với **biểu diễn phân cấp (hierarchical representation)**, mạng giảm dần độ phân giải không gian và tăng số kênh qua nhiều stage, tạo đặc trưng đa tỷ lệ gần với cấu trúc kim tự tháp thường dùng trong thị giác máy tính.

Một ví dụ tiêu biểu là Swin Transformer. Bài học tập trung vào nguyên lý chung của attention cục bộ theo cửa sổ và biểu diễn phân cấp, sau đó dùng các thành phần kiểu Swin để minh họa cách triển khai.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao global self-attention tốn kém khi số patch của ảnh lớn.
2. Mô tả cách partition feature map thành cửa sổ và tính attention độc lập trong từng cửa sổ.
3. Giải thích vai trò của shifted window và attention mask trong việc trao đổi thông tin qua ranh giới cửa sổ.
4. Trình bày cách patch merging tạo biểu diễn phân cấp với độ phân giải giảm và số kênh tăng.
5. Phân tích độ phức tạp của global attention và window attention theo số token, kích thước cửa sổ và số kênh.
6. Hiểu cấu trúc một stage/block gồm LayerNorm, attention, MLP và residual connection.
7. Cài đặt các phép partition/reverse window và patch merging cơ bản bằng PyTorch.
8. Lựa chọn đặc trưng đa tỷ lệ phù hợp cho phân loại, detection và segmentation.

## 2. Từ ảnh đến chuỗi token

Giả sử ảnh đầu vào có kích thước \(H_0\times W_0\), gồm \(C_0\) kênh. Một cách phổ biến để tạo token là chia ảnh thành các patch không chồng lấp kích thước \(P\times P\), sau đó chiếu phẳng từng patch thành vector có chiều \(C\).

Số token ban đầu:

\[
N=\frac{H_0}{P}\frac{W_0}{P},
\]

giả sử \(H_0,W_0\) chia hết cho \(P\).

Feature sau patch embedding có thể được biểu diễn dưới dạng:

\[
X\in\mathbb R^{B\times H\times W\times C},
\qquad
H=H_0/P,\quad W=W_0/P,
\]

hoặc flatten thành tensor:

\[
X_{\mathrm{seq}}\in\mathbb R^{B\times N\times C}.
\]

Trong thực hành, định dạng channels-last \((B,H,W,C)\) thuận tiện khi partition cửa sổ và thao tác theo lưới. Một số thư viện convolution sử dụng channels-first \((B,C,H,W)\); cần chuyển đổi rõ ràng để tránh nhầm trục.

### 2.1. Global self-attention

Với \(N\) token, self-attention tạo query, key và value:

\[
Q=XW_Q,\qquad K=XW_K,\qquad V=XW_V.
\]

Attention scaled dot-product:

\[
\operatorname{Attention}(Q,K,V)
=
\operatorname{softmax}
\left(
\frac{QK^\top}{\sqrt{d_k}}
\right)V.
\]

Ma trận \(QK^\top\) có kích thước \(N\times N\) cho mỗi head. Vì vậy, phần tính attention có chi phí bậc hai theo số token:

\[
\mathcal O(N^2C)
\]

cho số chiều tổng \(C\), ngoài chi phí chiếu tuyến tính và MLP. Bộ nhớ lưu ma trận attention cũng tỷ lệ với \(N^2\) nếu triển khai tường minh.

Khi tăng độ phân giải ảnh gấp đôi theo cả chiều cao và chiều rộng, số patch tăng khoảng 4 lần; kích thước ma trận attention toàn cục tăng khoảng 16 lần. Đây là lý do cần cơ chế attention hiệu quả hơn cho ảnh độ phân giải cao.

## 3. Attention theo cửa sổ

### 3.1. Chia feature map thành các cửa sổ

Thay vì để mọi token tương tác với toàn bộ \(N\) token, ta chia feature map thành các cửa sổ không chồng lấp kích thước \(M\times M\). Trong mỗi cửa sổ, self-attention chỉ chạy trên \(M^2\) token.

Giả sử \(H,W\) chia hết cho \(M\). Số cửa sổ trên một ảnh là:

\[
n_W=\frac{H}{M}\frac{W}{M}
=\frac{HW}{M^2}.
\]

Mỗi cửa sổ được flatten thành chuỗi độ dài \(M^2\). Với batch size \(B\), ta có \(B n_W\) chuỗi cửa sổ.

~~~text
Feature map H × W
┌────────┬────────┬────────┐
│ Window │ Window │ Window │
├────────┼────────┼────────┤
│ Window │ Window │ Window │
├────────┼────────┼────────┤
│ Window │ Window │ Window │
└────────┴────────┴────────┘

Self-attention được tính riêng trong từng window.
Token ở hai window khác nhau chưa tương tác trong block này.
~~~

### 3.2. Độ phức tạp

Mỗi cửa sổ có \(M^2\) token. Chi phí attention trong một cửa sổ là:

\[
\mathcal O((M^2)^2C)=\mathcal O(M^4C).
\]

Có \(HW/M^2\) cửa sổ trên một ảnh, do đó tổng chi phí attention:

\[
\boxed{
\mathcal O\left(
\frac{HW}{M^2}M^4C
\right)
=
\mathcal O(HWM^2C)
}
\]

Nếu \(M\) cố định, chi phí tăng tuyến tính theo số vị trí không gian \(HW\), thay vì bình phương theo \(HW\) như global attention:

\[
\text{Global: }\mathcal O((HW)^2C),
\qquad
\text{Window: }\mathcal O(HWM^2C).
\]

Đây là chi phí của phần attention. Một block Transformer còn có phép chiếu Q/K/V, phép chiếu đầu ra và MLP, thường có thành phần chi phí tỷ lệ với \(HWC^2\). Vì vậy, không nên diễn giải công thức trên như tổng FLOPs của toàn bộ block.

### 3.3. Ví dụ định lượng

Giả sử feature map có \(H=W=56\), kích thước cửa sổ \(M=7\):

- Số token toàn ảnh: \(N=56\times56=3\,136\).
- Số token mỗi cửa sổ: \(M^2=49\).
- Số cửa sổ: \(3\,136/49=64\).

Global attention tạo ma trận attention \(3\,136\times3\,136\) cho mỗi head. Window attention tạo 64 ma trận \(49\times49\). Tổng số phần tử attention (mỗi head) giảm từ:

\[
3\,136^2=9\,834\,496
\]

xuống:

\[
64\times49^2=153\,664.
\]

Tỷ lệ còn khoảng 1,56% trong ví dụ này. Phép tính chỉ xét kích thước attention matrix, không bao gồm Q/K/V projection, MLP, padding, mask hay chi phí kernel.

### 3.4. Local attention có giới hạn gì?

Window attention tiết kiệm chi phí nhưng mỗi block chỉ trao đổi thông tin trong một vùng cục bộ. Nếu cửa sổ không thay đổi, token ở hai cửa sổ khác nhau không thể giao tiếp trực tiếp qua các block chỉ dùng cùng partition.

Điều này có thể hạn chế khả năng mô hình hóa quan hệ xa, đặc biệt khi một vật thể lớn hoặc một cấu trúc ngữ nghĩa trải qua nhiều cửa sổ. Shifted window giải quyết một phần vấn đề bằng cách thay đổi cách nhóm token giữa các block.

## 4. Shifted window: dịch cửa sổ để trao đổi thông tin

### 4.1. Ý tưởng dịch cửa sổ

Giả sử block thứ nhất chia feature map thành các cửa sổ không chồng lấp. Block tiếp theo dịch feature map theo hai chiều một khoảng thường là \(M/2\), rồi partition lại thành cửa sổ.

Do các cửa sổ mới lệch so với cửa sổ cũ, một cửa sổ mới có thể chứa token vốn thuộc nhiều cửa sổ cũ. Nhờ vậy, thông tin đi qua ranh giới cửa sổ sau hai block liên tiếp.

~~~text
Block A: cửa sổ ban đầu

┌────────┬────────┐
│   A    │   B    │
├────────┼────────┤
│   C    │   D    │
└────────┴────────┘

Block B: lưới cửa sổ được dịch

Các cửa sổ mới cắt qua ranh giới cũ,
nên một cửa sổ mới có thể chứa token từ nhiều vùng cũ.
~~~

Sơ đồ trên minh họa ý tưởng, không mô tả chính xác mọi vùng mask của một implementation. Trong Swin Transformer, các block W-MSA và SW-MSA thường luân phiên: một block dùng cửa sổ thông thường, block kế tiếp dùng cửa sổ dịch.

### 4.2. Cyclic shift và attention mask

Một cách triển khai hiệu quả là dùng phép dịch vòng `torch.roll` theo chiều cao và chiều rộng. Dịch vòng sẽ đưa phần tử ở một mép sang mép đối diện. Nếu không xử lý, token ở hai mép ảnh có thể bị coi là hàng xóm dù trên ảnh gốc chúng không liền kề.

Vì vậy, cần tạo **attention mask** để chặn các cặp token chỉ gặp nhau do wrap-around. Mask thường gán một giá trị âm rất lớn (hoặc \(-\infty\) theo implementation) vào vị trí không được phép attention trước softmax.

Khái quát:

\[
A=
\operatorname{softmax}
\left(
\frac{QK^\top}{\sqrt{d_k}}+B+M_{\mathrm{shift}}
\right)V,
\]

trong đó:

- \(B\) là relative position bias.
- \(M_{\mathrm{shift}}\) là shifted-window mask; các cặp hợp lệ nhận giá trị 0, các cặp bị chặn nhận giá trị âm lớn.

Mask này xử lý ranh giới do dịch vòng. Nó không phải mask padding của token ảnh bị thiếu; nếu feature map không chia hết cho kích thước cửa sổ, padding cần được xử lý riêng.

### 4.3. Vì sao cần relative position bias?

Attention dot-product thuần túy không tự biết hai token cách nhau bao xa hoặc nằm ở vị trí tương đối nào trong cửa sổ. Với ảnh, vị trí tương đối có ý nghĩa hình học.

Một bảng relative position bias cho cửa sổ \(M\times M\) có thể học bias theo độ lệch:

\[
(\Delta h,\Delta w),
\quad
\Delta h,\Delta w\in\{-(M-1),\ldots,M-1\}.
\]

Số vị trí tương đối khác nhau là:

\[
(2M-1)^2.
\]

Với \(n_h\) attention heads, bảng bias thường có dạng:

\[
B_{\mathrm{table}}\in
\mathbb R^{(2M-1)^2\times n_h}.
\]

Khi tính attention, mỗi cặp token trong cửa sổ tra bias ứng với độ lệch của chúng rồi cộng vào logits trước softmax. Bias được học cùng mô hình.

Relative position bias không thay thế shifted-window mask: một cái cung cấp thông tin vị trí tương đối, cái còn lại ngăn kết nối sai do cyclic shift.

## 5. Biểu diễn phân cấp cho ảnh

### 5.1. Vì sao cần nhiều stage?

Ảnh chứa thông tin ở nhiều tỷ lệ:

- Vùng nhỏ: cạnh, góc, texture.
- Vùng trung bình: bộ phận và cấu trúc cục bộ.
- Vùng lớn: hình dạng tổng thể và quan hệ giữa các bộ phận.

Một biểu diễn chỉ có một độ phân giải có thể không thuận tiện cho mọi nhiệm vụ. CNN thường tạo feature pyramid bằng cách giảm kích thước không gian qua các stage. Kiến trúc Transformer thị giác phân cấp cũng có thể xây dựng các mức biểu diễn tương tự.

Một backbone kiểu Swin thường có patch embedding để tạo lưới token ban đầu, một hoặc nhiều Transformer block ở mỗi stage, và patch merging giữa các stage để giảm độ phân giải và tăng số kênh.

### 5.2. Patch merging

Patch merging kết hợp nhóm \(2\times2\) token lân cận. Mỗi token có \(C\) kênh, nên bốn token được nối theo chiều kênh thành vector \(4C\), sau đó chuẩn hóa và chiếu tuyến tính về \(2C\) kênh.

Trước patch merging:

\[
X\in\mathbb R^{B\times H\times W\times C}.
\]

Sau khi ghép các vị trí chẵn/lẻ:

\[
X_{\mathrm{cat}}
\in\mathbb R^{B\times (H/2)\times(W/2)\times4C}.
\]

Sau LayerNorm và linear reduction:

\[
\boxed{
X_{\mathrm{next}}
\in\mathbb R^{B\times(H/2)\times(W/2)\times2C}
}
\]

Giả sử \(H,W\) là số chẵn. Như vậy, số token giảm 4 lần còn số kênh tăng 2 lần. Tổng số phần tử feature giảm còn một nửa:

\[
\frac{(HW/4)\cdot 2C}{HWC}=\frac12.
\]

Patch merging không đơn thuần là resize ảnh. Nó học cách kết hợp thông tin từ bốn vị trí lân cận qua phép chiếu tuyến tính.

### 5.3. Sơ đồ phân cấp

Một ví dụ cấu hình backbone kiểu Swin, với patch size ban đầu là 4:

~~~text
Ảnh đầu vào: H0 × W0 × 3
          │
          ▼
Patch embedding, stride 4
          │
          ▼
Stage 1: H0/4 × W0/4, C channels
          │
      Patch merging
          │
          ▼
Stage 2: H0/8 × W0/8, 2C channels
          │
      Patch merging
          │
          ▼
Stage 3: H0/16 × W0/16, 4C channels
          │
      Patch merging
          │
          ▼
Stage 4: H0/32 × W0/32, 8C channels
~~~

Các kích thước là cấu trúc điển hình khi kích thước đầu vào phù hợp với patching và merging. Trong implementation thực tế, padding có thể làm kích thước trung gian được làm tròn khi chiều không chia hết.

### 5.4. Vai trò của đặc trưng đa tỷ lệ

Sau mỗi stage, feature map có độ phân giải thấp hơn nhưng số kênh lớn hơn. Các mức này có thể dùng như sau:

- **Phân loại ảnh:** thường lấy đặc trưng stage cuối, pooling và classifier.
- **Object detection:** kết hợp nhiều stage qua neck/FPN để dự đoán vật thể ở các kích thước khác nhau.
- **Semantic segmentation:** đưa đặc trưng nhiều tỷ lệ vào decoder để phục hồi chi tiết không gian.
- **Instance segmentation:** dùng backbone phân cấp làm đầu vào cho head phát hiện và mask.

Đặc trưng stage sớm giữ vị trí chi tiết hơn; stage sâu có receptive field và ngữ cảnh lớn hơn. Không nên bỏ qua stage sớm nếu tác vụ cần ranh giới hoặc vật thể nhỏ.

## 6. Cấu trúc một Swin Transformer block

Một block kiểu Swin thường gồm hai nhánh residual:

1. LayerNorm → Window MSA hoặc Shifted Window MSA → residual.
2. LayerNorm → MLP hai lớp → residual.

Với đầu vào \(X\):

\[
\hat X=X+\operatorname{W\!-\!MSA}(\operatorname{LN}(X)),
\]

\[
Y=\hat X+\operatorname{MLP}(\operatorname{LN}(\hat X)).
\]

Ở block shifted, W-MSA được thay bằng SW-MSA cùng mask tương ứng.

MLP thường mở rộng chiều kênh từ \(C\) lên \(rC\), dùng activation như GELU, rồi chiếu về \(C\):

\[
\operatorname{MLP}(x)
=
W_2\,\sigma(W_1x+b_1)+b_2.
\]

Trong đó \(r\) là expansion ratio. Residual connection giúp truyền thông tin và hỗ trợ tối ưu mạng sâu.

### 6.1. Multi-head attention trong cửa sổ

Nếu có \(n_h\) heads và tổng chiều kênh \(C\), mỗi head có:

\[
d_h=C/n_h.
\]

Cần \(C\) chia hết cho số heads. Trong từng cửa sổ, Q/K/V có thể được reshape thành:

\[
Q,K,V\in
\mathbb R^{B n_W\times n_h\times M^2\times d_h}.
\]

Attention được tính riêng cho từng head và từng cửa sổ. Tính độc lập giữa các cửa sổ là điều giúp giảm chi phí.

### 6.2. Luân phiên W-MSA và SW-MSA

Một stage có thể xếp các block theo thứ tự:

~~~text
Block 1: W-MSA  → MLP
Block 2: SW-MSA → MLP
Block 3: W-MSA  → MLP
Block 4: SW-MSA → MLP
...
~~~

Cấu trúc luân phiên cho phép mô hình vừa học quan hệ trong vùng cục bộ, vừa truyền thông tin qua biên giữa các cửa sổ ở block tiếp theo. Số block, window size, số heads và số kênh là các hyperparameter kiến trúc cần ghi khi tái lập thực nghiệm.

## 7. Cài đặt window partition và reverse bằng PyTorch

Phần quan trọng đầu tiên là biến feature map thành batch các cửa sổ, rồi ghép chúng lại sau attention. Ví dụ dưới đây dùng channels-last (B, H, W, C) và yêu cầu H, W chia hết cho window_size.

~~~python
import torch


def window_partition(x, window_size):
    """
    x: (B, H, W, C)
    return: (B * num_windows, window_size, window_size, C)
    """
    batch, height, width, channels = x.shape
    m = window_size

    if height % m != 0 or width % m != 0:
        raise ValueError("H và W phải chia hết cho window_size")

    x = x.reshape(
        batch,
        height // m, m,
        width // m, m,
        channels,
    )
    # Đưa hai trục số cửa sổ lên trước hai trục bên trong cửa sổ.
    x = x.permute(0, 1, 3, 2, 4, 5).contiguous()

    return x.reshape(-1, m, m, channels)


def window_reverse(windows, window_size, height, width, batch):
    """
    windows: (B * num_windows, M, M, C)
    return: (B, H, W, C)
    """
    m = window_size
    channels = windows.shape[-1]

    if height % m != 0 or width % m != 0:
        raise ValueError("H và W phải chia hết cho window_size")

    expected = batch * (height // m) * (width // m)
    if windows.shape[0] != expected:
        raise ValueError("Số cửa sổ không khớp batch và kích thước feature map")

    x = windows.reshape(
        batch,
        height // m,
        width // m,
        m,
        m,
        channels,
    )
    x = x.permute(0, 1, 3, 2, 4, 5).contiguous()

    return x.reshape(batch, height, width, channels)


# Kiểm tra round-trip: partition rồi reverse phải khôi phục input.
x = torch.randn(2, 28, 28, 96)
windows = window_partition(x, window_size=7)
restored = window_reverse(
    windows,
    window_size=7,
    height=28,
    width=28,
    batch=2,
)

assert torch.equal(x, restored)
print("windows:", windows.shape)
print("restored:", restored.shape)
~~~

Với input (2, 28, 28, 96) và cửa sổ 7×7, có 16 cửa sổ mỗi ảnh, tổng cộng 32 cửa sổ. Shape cửa sổ là (32, 7, 7, 96).

### 7.1. Attention cục bộ minh họa

Sau partition, mỗi cửa sổ được flatten thành chuỗi \(M^2\) token. Có thể dùng nn.MultiheadAttention để minh họa self-attention độc lập trên từng cửa sổ:

~~~python
import torch
import torch.nn as nn


class WindowAttentionDemo(nn.Module):
    def __init__(self, dim, num_heads, window_size):
        super().__init__()
        self.window_size = window_size
        self.attention = nn.MultiheadAttention(
            embed_dim=dim,
            num_heads=num_heads,
            batch_first=True,
        )

    def forward(self, x):
        # x: (B, H, W, C), giả định H/W chia hết cho M.
        batch, height, width, channels = x.shape
        windows = window_partition(x, self.window_size)

        # (B*nW, M, M, C) -> (B*nW, M*M, C)
        tokens = windows.reshape(
            windows.shape[0],
            self.window_size * self.window_size,
            channels,
        )
        attended, _ = self.attention(
            tokens, tokens, tokens, need_weights=False
        )

        attended = attended.reshape(
            -1,
            self.window_size,
            self.window_size,
            channels,
        )
        return window_reverse(
            attended,
            self.window_size,
            height,
            width,
            batch,
        )


x = torch.randn(2, 28, 28, 96)
module = WindowAttentionDemo(dim=96, num_heads=3, window_size=7)
y = module(x)
print(y.shape)
~~~

Đây là **ví dụ W-MSA tối giản** để minh họa partition và attention trong từng cửa sổ. Nó chưa phải implementation Swin hoàn chỉnh: chưa có relative position bias, shifted-window mask, cyclic shift, LayerNorm, residual, MLP và các chi tiết tối ưu kernel.

## 8. Cài đặt patch merging cơ bản

Patch merging lấy bốn lát feature ở các vị trí chẵn/lẻ, nối theo chiều kênh, chuẩn hóa và giảm chiều từ \(4C\) về \(2C\).

~~~python
import torch
import torch.nn as nn


class PatchMerging(nn.Module):
    def __init__(self, dim):
        super().__init__()
        self.norm = nn.LayerNorm(4 * dim)
        self.reduction = nn.Linear(4 * dim, 2 * dim, bias=False)

    def forward(self, x):
        # x: (B, H, W, C), H và W cần chẵn.
        batch, height, width, channels = x.shape
        if height % 2 != 0 or width % 2 != 0:
            raise ValueError("H và W phải là số chẵn")

        x00 = x[:, 0::2, 0::2, :]
        x10 = x[:, 1::2, 0::2, :]
        x01 = x[:, 0::2, 1::2, :]
        x11 = x[:, 1::2, 1::2, :]

        x = torch.cat([x00, x10, x01, x11], dim=-1)
        x = self.norm(x)
        x = self.reduction(x)
        return x


x = torch.randn(2, 56, 56, 96)
merge = PatchMerging(dim=96)
y = merge(x)

print("input:", x.shape)
print("output:", y.shape)  # (2, 28, 28, 192)
~~~

Thứ tự nối bốn lát là một quy ước triển khai; khi nạp checkpoint hoặc so sánh với implementation khác, cần giữ đúng thứ tự mà kiến trúc gốc sử dụng. Nếu đổi thứ tự, shape vẫn đúng nhưng ý nghĩa trọng số đã học thay đổi.

## 9. Xử lý kích thước không chia hết cho window size

Trong ví dụ partition ở trên, H và W phải chia hết cho \(M\). Với ảnh thực tế, feature map sau patch embedding hoặc patch merging có thể không chia hết cho window size.

Một cách phổ biến là padding feature map ở cạnh dưới/phải để kích thước chia hết cho \(M\), thực hiện window attention, rồi cắt bỏ phần padding sau khi reverse. Cần tạo mask để token padding không đóng góp vào attention hoặc loss theo cách sai.

Quy trình khái quát:

1. Tính phần padding cần thêm:
   \[
   p_H=(M-H\bmod M)\bmod M,
   \]
   \[
   p_W=(M-W\bmod M)\bmod M.
   \]
2. Pad feature map và lưu kích thước ban đầu.
3. Tạo window partition trên kích thước đã pad.
4. Áp dụng padding mask/attention mask phù hợp.
5. Reverse window và cắt về H,W ban đầu.

Cần phân biệt hai loại mask:

- **Shift mask:** ngăn attention giữa token bị ghép giả do cyclic shift qua hai biên ảnh.
- **Padding mask:** ngăn token padding được coi như nội dung ảnh hợp lệ.

Một implementation đầy đủ có thể kết hợp cả hai mask trước softmax.

## 10. So sánh ViT global attention, window attention và CNN

| Đặc điểm | ViT global attention | Window/shifted-window attention | CNN truyền thống |
|---|---|---|---|
| Phạm vi tương tác mỗi lớp | Toàn bộ token | Trong cửa sổ; shifted window đổi nhóm giữa các block | Vùng receptive field của kernel |
| Chi phí attention | Bậc hai theo số token | Tuyến tính theo số vị trí nếu window size cố định | Thường tuyến tính theo số vị trí với kernel cố định |
| Ngữ cảnh xa | Trực tiếp trong một lớp | Tích lũy qua block, shift và stage | Tích lũy qua nhiều lớp/downsampling |
| Biểu diễn phân cấp | Có thể bổ sung, nhưng ViT cơ bản thường giữ một độ phân giải token | Thường xây dựng trực tiếp qua patch merging/stages | Thường có qua stride/pooling |
| Inductive bias | Quan hệ giữa token linh hoạt | Ưu tiên tương tác cục bộ và cấu trúc phân cấp | Tính cục bộ và chia sẻ trọng số không gian |
| Đặc trưng đa tỷ lệ | Cần thiết kế thêm trong ViT cơ bản | Có sẵn ở nhiều stage | Thường có sẵn qua các stage CNN |

Không có kiến trúc nào luôn tốt nhất. Global attention thuận tiện khi số token vừa phải và cần tương tác toàn cục trực tiếp. Window attention phù hợp khi độ phân giải lớn và cần kiểm soát chi phí. CNN có hiệu quả tốt với các phép tích chập tối ưu và inductive bias cục bộ mạnh.

## 11. Cách chọn window size, patch size và stage

### 11.1. Window size

Window size \(M\) ảnh hưởng đến số token trong mỗi cửa sổ \(M^2\), phạm vi không gian được attention trực tiếp, chi phí attention, số cửa sổ và overhead partition/mask.

Cửa sổ lớn hơn cho vùng quan sát trực tiếp rộng hơn nhưng chi phí attention tăng. Cửa sổ nhỏ hơn giảm chi phí mỗi cửa sổ nhưng cần nhiều block hoặc stage để truyền thông tin xa.

Không nên chọn window size chỉ theo một công thức MACs. Hãy benchmark latency và memory trên phần cứng mục tiêu.

### 11.2. Patch size và độ phân giải

Patch size nhỏ tạo nhiều token hơn và giữ chi tiết không gian tốt hơn, nhưng làm tăng chi phí. Patch size lớn giảm số token nhưng có thể làm mất thông tin của vật thể nhỏ hoặc biên mảnh.

Với detection/segmentation, độ phân giải đặc trưng và stride của từng stage ảnh hưởng trực tiếp khả năng định vị. Cần đánh giá theo kích thước vật thể và yêu cầu của nhiệm vụ, không chỉ theo accuracy phân loại.

### 11.3. Số block và số heads

- Nhiều block hơn giúp thông tin đi qua nhiều vùng và tăng độ sâu biểu diễn.
- Nhiều heads hơn tạo nhiều không gian chú ý, nhưng tăng hoặc phân chia chiều head tùy tổng chiều kênh.
- Số kênh lớn hơn tăng năng lực biểu diễn và chi phí projection/MLP.
- Stage sâu thường có số kênh cao hơn và số token thấp hơn.

Khi so sánh hai cấu hình, ghi rõ số block mỗi stage, số heads, embedding dimension, MLP ratio, window size, patch size và quy tắc downsampling.

## 12. Dùng biểu diễn phân cấp cho các tác vụ thị giác

### 12.1. Phân loại ảnh

Đối với classification, backbone phân cấp thường lấy feature stage cuối, pooling theo không gian rồi dùng linear classifier. Các stage trước đóng góp thông tin để tạo đặc trưng ngữ nghĩa sâu hơn.

~~~text
Image
  → Patch embedding
  → Hierarchical Transformer stages
  → Global average pooling
  → Linear classifier
  → Class logits
~~~

### 12.2. Object detection

Detection cần phát hiện vật thể ở nhiều kích thước. Feature map độ phân giải cao hỗ trợ vật thể nhỏ, feature map sâu hỗ trợ ngữ nghĩa và vùng lớn.

Backbone có thể xuất các feature stage khác nhau cho FPN/neck. Neck kết hợp thông tin top-down và lateral để tạo feature pyramid trước detection head.

### 12.3. Semantic segmentation

Segmentation cần dự đoán nhãn ở mức pixel. Decoder thường kết hợp feature nhiều tỷ lệ, upsample feature sâu và trộn với feature có độ phân giải cao hơn. Nếu chỉ dùng stage cuối, biên vật thể nhỏ hoặc cấu trúc mảnh có thể bị mất.

### 12.4. Phân biệt backbone và head

Backbone học biểu diễn hình ảnh. Head biến biểu diễn thành dự đoán theo nhiệm vụ. Cùng một backbone phân cấp có thể dùng cho classification, detection hoặc segmentation với head/neck khác nhau.

Khi báo cáo kết quả, cần ghi cả backbone và head, input resolution, cách lấy feature stage, pretrained weights và protocol fine-tuning. Chỉ ghi tên backbone có thể chưa đủ để tái lập kết quả.

## 13. Những lỗi triển khai thường gặp

**Partition sai trục.** Dùng tensor (B,C,H,W) như thể là (B,H,W,C) khiến reshape vẫn có thể chạy nhưng gom sai phần tử. Hãy ghi rõ layout và kiểm tra shape.

**Không gọi contiguous sau permute/transpose.** Một số thao tác reshape yêu cầu vùng nhớ liên tục. Dùng .contiguous() trước .view() hoặc dùng .reshape() khi phù hợp.

**Window reverse sai thứ tự.** Partition và reverse phải là hai phép nghịch đảo. Kiểm tra `torch.equal(x, window_reverse(window_partition(x)))` trên tensor mẫu.

**Bỏ qua padding.** Nếu H/W không chia hết cho window size, cần pad và cắt đúng, đồng thời tạo padding mask.

**Shift mà không có mask.** Cyclic shift có thể nối giả hai mép ảnh. Cần attention mask để ngăn trao đổi sai qua biên.

**Nhầm shift mask với relative position bias.** Mask loại bỏ kết nối không hợp lệ; relative bias thêm thông tin về vị trí tương đối. Hai thành phần có vai trò khác nhau.

**Chỉ dùng W-MSA cố định.** Các cửa sổ không giao tiếp trực tiếp qua nhiều block nếu không có cơ chế kết nối chéo. Shifted window hoặc một cơ chế trộn vùng khác cần được cân nhắc.

**Patch merging nối sai bốn lát.** Thứ tự ghép phải nhất quán giữa huấn luyện và inference/checkpoint.

**Không đồng bộ kích thước feature giữa stage.** Sau patch merging, H/W giảm và C tăng; head hoặc neck cần biết chính xác shape của từng stage.

**Cho rằng ít attention matrix hơn đồng nghĩa latency luôn thấp hơn.** Chi phí partition, memory movement, projection, MLP và kernel backend vẫn ảnh hưởng thời gian.

## 14. Thiết kế thực nghiệm để đánh giá kiến trúc

Khi đánh giá window attention và biểu diễn phân cấp, nên thiết kế benchmark có kiểm soát:

1. **Baseline:** một CNN hoặc ViT phù hợp với ngân sách.
2. **Window size:** thử một số giá trị nhỏ/vừa/lớn trong phạm vi bộ nhớ.
3. **Shifted window:** so sánh cấu hình có và không có shift nếu mục tiêu là đo đóng góp của giao tiếp qua biên.
4. **Hierarchy:** thử số stage hoặc quy tắc patch merging khác nhau.
5. **Resolution:** giữ protocol train/validation nhất quán khi thay độ phân giải.
6. **Pretraining:** ghi rõ checkpoint, dataset pretraining và cách fine-tune.
7. **Compute:** ghi tham số, MACs/FLOPs, peak memory, latency và throughput.
8. **Quality:** dùng metric phù hợp như accuracy, mAP, IoU hoặc Dice.
9. **Seeds:** chạy nhiều seed nếu so sánh có tính nghiên cứu và báo độ phân tán.
10. **Hardware:** benchmark trên thiết bị đích, warm-up và đồng bộ CUDA khi đo thời gian.

Khi thay window size, số block, patch size và số kênh cùng lúc, rất khó xác định yếu tố nào tạo ra thay đổi. Nên thay một nhóm biến có chủ đích và giữ các điều kiện còn lại nhất quán.

## 15. Bài tập thực hành

### Bài 1. Tính số cửa sổ và chi phí attention

Một feature map có kích thước \(H=48,W=48\), số kênh \(C=96\), window size \(M=6\).

1. Có bao nhiêu token trong feature map?
2. Có bao nhiêu cửa sổ?
3. Mỗi cửa sổ có ma trận attention kích thước bao nhiêu cho một head?
4. Tổng số phần tử attention trên một head là bao nhiêu?

### Bài 2. So sánh global và window attention

Một feature map có \(64\times64\) token, window size \(8\times8\). Tính tỷ lệ tổng số phần tử attention matrix của window attention so với global attention, bỏ qua các yếu tố khác.

### Bài 3. Patch merging

Tensor đầu vào có shape (B=2, H=56, W=56, C=96). Sau một patch merging kiểu Swin, shape đầu ra là gì? Tổng số phần tử feature thay đổi ra sao?

### Bài 4. Shifted window và cyclic shift

Giải thích vì sao phép `torch.roll` cần đi kèm attention mask. Nếu không có mask, mô hình có thể học quan hệ không gian sai nào?

### Bài 5. Lựa chọn feature cho segmentation

Một mô hình segmentation bỏ qua ba stage đầu và chỉ dùng feature stage cuối. Hãy phân tích rủi ro đối với vật thể nhỏ, biên mảnh và định vị pixel. Đề xuất cách kết hợp feature nhiều tỷ lệ.

### Bài 6. Thiết kế benchmark

Bạn muốn so sánh window size 4, 7 và 8 trên cùng một backbone. Hãy liệt kê các biến cần giữ cố định, metric cần ghi và cách đo latency để phép so sánh có ý nghĩa.

### Gợi ý tự đối chiếu

**Bài 1.**

- Số token: \(48\times48=2\,304\).
- Số cửa sổ: \((48/6)\times(48/6)=8\times8=64\).
- Mỗi ma trận attention có shape \(36\times36\).
- Tổng số phần tử: \(64\times36^2=82\,944\) trên một head.

**Bài 2.**

Global attention có \(N=64^2=4\,096\) token nên có \(4\,096^2=16\,777\,216\) phần tử trên một head.

Window attention có \(M^2=64\) token mỗi cửa sổ và \(4\,096/64=64\) cửa sổ. Tổng là \(64\times64^2=262\,144\).

Tỷ lệ:

\[
\frac{262\,144}{16\,777\,216}=\frac1{64}\approx1.5625\%.
\]

**Bài 3.**

Sau patch merging:

\[
(B,H/2,W/2,2C)=(2,28,28,192).
\]

Trước merge có \(2\times56\times56\times96=602\,112\) phần tử. Sau merge có \(2\times28\times28\times192=301\,056\), bằng một nửa.

**Bài 4.**

`torch.roll` dịch vòng nên token ở mép phải có thể được chuyển sang cạnh trái và bị xếp cùng cửa sổ với token ở đó. Trên ảnh gốc, hai vùng này không liền kề. Attention mask chặn các cặp token chỉ được ghép với nhau do wrap-around.

**Bài 5.**

Stage cuối có độ phân giải thấp, nên vật thể nhỏ và biên mảnh có thể mất khi downsample. Kết hợp feature stage sớm và sâu qua FPN/decoder, upsample feature sâu, nối hoặc cộng feature lateral rồi dự đoán ở độ phân giải phù hợp.

**Bài 6.**

Giữ cố định dataset/split, augmentation, input resolution, patch size, số stage/block, embedding dimension, số heads, optimizer, learning-rate schedule, epochs/steps, batch size, precision, seed và pretrained checkpoint. Ghi accuracy/mAP/IoU phù hợp, tham số, MACs, peak memory, latency và throughput. Warm-up, đồng bộ CUDA, chạy lặp nhiều lần trên cùng phần cứng và báo median cùng độ phân tán.

## 16. Checklist khi xây dựng kiến trúc attention theo cửa sổ

- **Xác định token grid:** patch size và kích thước feature map ở mỗi stage.
- **Chọn window size:** cân bằng vùng quan sát trực tiếp, chi phí và latency.
- **Partition/reverse đúng:** xác minh hai phép là nghịch đảo.
- **Xử lý shifted window:** cyclic shift cần attention mask đúng ranh giới.
- **Tách biệt mask và bias:** shifted/padding mask khác relative position bias.
- **Xây dựng hierarchy:** patch merging giảm H/W và tăng số kênh.
- **Giữ feature đa tỷ lệ:** cung cấp stage phù hợp cho head/neck của nhiệm vụ.
- **Theo dõi shape:** ghi H/W/C trước và sau mỗi stage.
- **Đo chi phí thực tế:** MACs, memory, latency và throughput trên thiết bị đích.
- **Đánh giá chất lượng:** classification, detection hoặc segmentation bằng metric đúng nhiệm vụ.
- **Ghi cấu hình:** window size, shift size, heads, block depth, patch size, pretrained revision và protocol huấn luyện.

**Ghi nhớ:** attention theo cửa sổ giới hạn tương tác trong vùng nhỏ để giảm chi phí từ bậc hai theo tổng số token xuống gần tuyến tính theo số vị trí khi window size cố định. Shifted window giúp token trao đổi thông tin qua ranh giới cửa sổ, còn patch merging tạo biểu diễn phân cấp với độ phân giải giảm và số kênh tăng. Muốn chọn kiến trúc phù hợp, hãy kết hợp phân tích độ phức tạp với đánh giá đa tỷ lệ, chất lượng và benchmark trên phần cứng mục tiêu.

