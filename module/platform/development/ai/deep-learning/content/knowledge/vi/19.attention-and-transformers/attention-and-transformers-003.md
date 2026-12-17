# Self-attention, cross-attention và causal masking

Attention là cơ chế cho phép một vị trí trong chuỗi **chọn lọc thông tin từ những vị trí khác** dựa trên mức độ liên quan được tính từ dữ liệu. Thay vì chỉ truyền thông tin tuần tự qua một trạng thái ẩn như RNN, attention tạo trọng số cho các vị trí nguồn rồi kết hợp biểu diễn của chúng.

Ba khái niệm cần phân biệt là:

- **Self-attention:** query, key và value được tạo từ cùng một chuỗi. Mỗi token có thể lấy thông tin từ các token khác trong chuỗi.
- **Cross-attention:** query đến từ một chuỗi, còn key và value đến từ một chuỗi khác. Cơ chế này giúp một chuỗi truy vấn thông tin từ chuỗi nguồn.
- **Causal masking:** giới hạn những vị trí mà query được phép nhìn thấy, thường để bảo đảm dự đoán tự hồi quy không sử dụng token tương lai.

Ba khái niệm có thể kết hợp trong cùng một mô hình. Ví dụ, decoder của Transformer thường dùng causal self-attention để đọc phần tiền tố đã có, sau đó dùng cross-attention để truy vấn biểu diễn của encoder. Bài học thuộc chương **Attention và Transformer** của mô-đun **AI_DEEP_LEARNING**, hỗ trợ thiết kế và đánh giá mạng nơ-ron cho văn bản, ảnh, âm thanh, chuỗi thời gian và các dạng dữ liệu có cấu trúc.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò của query, key và value trong attention.
2. Viết công thức scaled dot-product attention và giải thích hệ số \(1/\sqrt{d_k}\).
3. Phân biệt self-attention với cross-attention qua nguồn tạo Q, K và V.
4. Giải thích multi-head attention và cách ghép kết quả các head.
5. Xây dựng causal mask để một vị trí không nhìn thấy các vị trí tương lai.
6. Phân biệt causal mask, padding mask và mask dùng trong cross-attention.
7. Hiểu sự khác nhau về quy ước boolean mask giữa PyTorch SDPA và nn.MultiheadAttention.
8. Cài đặt attention cơ bản, self-attention có causal mask và cross-attention bằng PyTorch.
9. Nhận biết lỗi rò rỉ tương lai, lệch target và mask sai chiều.
10. Phân tích chi phí tính toán và lựa chọn attention phù hợp với tác vụ.

## 2. Query, key và value

### 2.1. Trực giác

Có thể hình dung attention như một thao tác tra cứu:

- **Query (Q):** thông tin mà vị trí hiện tại muốn tìm.
- **Key (K):** đặc trưng dùng để so khớp với query.
- **Value (V):** nội dung sẽ được lấy và kết hợp nếu key phù hợp.

Với mỗi query, mô hình so sánh nó với tất cả key được phép truy cập. Điểm tương đồng được chuyển thành trọng số bằng softmax. Sau đó, mô hình lấy tổng có trọng số của các value.

Ví dụ trong câu “Mô hình học từ dữ liệu”, biểu diễn của token “học” có thể chú ý đến “Mô hình” và “dữ liệu” để xây dựng ngữ cảnh. Trọng số attention được học từ dữ liệu thông qua các phép chiếu Q/K và quá trình tối ưu.

### 2.2. Tạo Q, K và V

Cho biểu diễn đầu vào:

\[
X\in\mathbb R^{B\times L\times d_{\mathrm{model}}},
\]

trong đó \(B\) là batch size, \(L\) là độ dài chuỗi và \(d_{\mathrm{model}}\) là số chiều embedding.

Ba phép chiếu tuyến tính tạo:

\[
Q=XW_Q,\qquad K=XW_K,\qquad V=XW_V.
\]

Nếu cùng một chuỗi tạo cả ba tensor, đây là cấu trúc self-attention. Với một head đơn giản:

\[
W_Q,W_K\in\mathbb R^{d_{\mathrm{model}}\times d_k},
\qquad
W_V\in\mathbb R^{d_{\mathrm{model}}\times d_v}.
\]

Trong thực tế, các phép chiếu thường có bias và được đóng gói thành một hoặc vài lớp linear để tính hiệu quả.

### 2.3. Tính điểm tương đồng

Với query \(q_i\) và key \(k_j\), điểm tương đồng thường dùng tích vô hướng:

\[
s_{ij}=q_i^\top k_j.
\]

Nếu chiều vector lớn, độ lớn của tích vô hướng có thể tăng theo \(d_k\), khiến logits lớn và softmax dễ bão hòa. Khi softmax bão hòa, gradient có thể nhỏ và việc học trở nên khó khăn hơn.

Scaled dot-product attention chia điểm số cho căn bậc hai của chiều key:

\[
s_{ij}=\frac{q_i^\top k_j}{\sqrt{d_k}}.
\]

Sau đó chuẩn hóa theo trục key:

\[
\alpha_{ij}
=
\frac{\exp(s_{ij})}
{\sum_{r}\exp(s_{ir})}.
\]

Trọng số \(\alpha_{ij}\) không âm và tổng theo \(j\) bằng 1 trên các key hợp lệ.

### 2.4. Kết hợp value

Đầu ra tại query \(i\):

\[
z_i=\sum_j\alpha_{ij}v_j.
\]

Viết theo ma trận:

\[
\boxed{
\operatorname{Attention}(Q,K,V)
=
\operatorname{softmax}
\left(
\frac{QK^\top}{\sqrt{d_k}}
\right)V
}
\]

Nếu có mask, mask được áp dụng lên logits trước softmax để loại bỏ những cặp query-key không được phép tương tác.

### 2.5. Kích thước tensor

Với một head:

| Tensor | Shape |
|---|---|
| \(Q\) | \((B,L_q,d_k)\) |
| \(K\) | \((B,L_k,d_k)\) |
| \(V\) | \((B,L_k,d_v)\) |
| \(QK^\top\) | \((B,L_q,L_k)\) |
| Attention output | \((B,L_q,d_v)\) |

\(L_q\) là số vị trí truy vấn, \(L_k\) là số vị trí nguồn để tra cứu. Trong self-attention thông thường, \(L_q=L_k=L\). Trong cross-attention, hai độ dài có thể khác nhau.

## 3. Self-attention

### 3.1. Q, K và V đến từ cùng chuỗi

Trong self-attention, cùng một biểu diễn \(X\) được chiếu thành Q, K và V:

\[
Q=XW_Q,\qquad K=XW_K,\qquad V=XW_V.
\]

Mỗi token có thể truy vấn thông tin từ các token khác trong cùng chuỗi, tùy theo mask.

~~~text
Chuỗi đầu vào X
      │
      ├────────► Linear WQ ─────► Q
      ├────────► Linear WK ─────► K
      └────────► Linear WV ─────► V

       Q, K ──► điểm attention ──► softmax
                                      │
                                      ▼
                              trọng số × V
                                      │
                                      ▼
                               biểu diễn đầu ra
~~~

Trong encoder Transformer, self-attention thường cho phép mỗi token nhìn thấy tất cả token hợp lệ trong chuỗi, gồm cả vị trí trước và sau. Cơ chế này phù hợp khi toàn bộ đầu vào đã có sẵn, ví dụ mã hóa một câu để phân loại hoặc trích xuất biểu diễn.

### 3.2. Mỗi token có thể kết hợp ngữ cảnh toàn chuỗi

Giả sử chuỗi gồm token \(x_1,\ldots,x_L\). Attention output ở vị trí \(i\) là tổng có trọng số của các value \(v_1,\ldots,v_L\):

\[
z_i=\sum_{j=1}^{L}\alpha_{ij}v_j.
\]

Do đó, biểu diễn đầu ra tại vị trí \(i\) có thể phụ thuộc vào mọi vị trí \(j\) được phép attention. Đây là khác biệt quan trọng so với RNN một chiều, nơi thông tin thường truyền qua trạng thái từ trái sang phải.

Self-attention không tự bảo đảm thứ tự token. Nếu không đưa thông tin vị trí vào biểu diễn hoặc attention, phép attention có tính tương đương hoán vị theo các token đầu vào; Transformer thường bổ sung positional embedding/encoding hoặc relative position bias để cung cấp thông tin vị trí.

### 3.3. Self-attention không nhất thiết là causal

Self-attention mô tả **nguồn Q/K/V**; causal mô tả **quyền truy cập** giữa các vị trí. Hai khái niệm độc lập:

- Encoder self-attention thường không causal: token có thể nhìn cả hai phía.
- Decoder self-attention thường causal: token chỉ nhìn vị trí hiện tại và quá khứ.
- Self-attention cho chuỗi thời gian có thể cần causal nếu dự đoán online, nhưng có thể không cần causal nếu mã hóa toàn bộ cửa sổ lịch sử đã biết để phân loại.

Vì vậy, không nên gọi mọi self-attention là causal attention.

## 4. Cross-attention

### 4.1. Q và K/V đến từ hai nguồn khác nhau

Trong cross-attention, query đến từ một chuỗi, còn key và value đến từ một chuỗi khác:

\[
Q=X_qW_Q,
\qquad
K=X_sW_K,
\qquad
V=X_sW_V.
\]

Ở đây \(X_q\) là biểu diễn của chuỗi truy vấn và \(X_s\) là biểu diễn của chuỗi nguồn (source/memory).

Attention output có độ dài theo chuỗi truy vấn:

\[
Z=
\operatorname{softmax}
\left(
\frac{QK^\top}{\sqrt{d_k}}
\right)V.
\]

Nếu chuỗi truy vấn có \(L_q\) vị trí và chuỗi nguồn có \(L_s\) vị trí, ma trận điểm số có shape \((B,L_q,L_s)\).

### 4.2. Ví dụ encoder-decoder

Trong Transformer encoder-decoder:

1. Encoder đọc toàn bộ chuỗi nguồn và tạo memory \(H_s\).
2. Decoder tạo biểu diễn hiện tại \(H_q\) từ các token đích đã có.
3. Cross-attention dùng query của decoder để tra cứu key/value từ encoder memory.

~~~text
Chuỗi nguồn
    │
    ▼
 Transformer Encoder
    │
    ▼
 Encoder memory ─────► Key, Value
                            ▲
                            │
Chuỗi đích đã có             │
    │                       │
    ▼                       │
 Causal Decoder ─────► Query
    │
    ▼
 Cross-attention (Q từ decoder, K/V từ encoder)
    │
    ▼
 Biểu diễn decoder đã nhận thông tin nguồn
    │
    ▼
 Dự đoán token tiếp theo
~~~

Cross-attention cho phép mỗi vị trí decoder chọn những vùng nguồn hữu ích. Ví dụ khi dịch máy, một token ở ngôn ngữ đích có thể chú ý đến một hoặc nhiều token ở câu nguồn.

### 4.3. Cross-attention có cần causal mask không?

Thông thường, cross-attention của encoder-decoder **không dùng causal mask theo chiều nguồn** nếu encoder đã đọc toàn bộ câu nguồn và câu nguồn có sẵn trước khi sinh đầu ra. Decoder có thể truy vấn bất kỳ vị trí hợp lệ nào của source memory.

Tuy nhiên, cross-attention vẫn thường cần **source padding mask** để không chú ý đến token padding. Trong hệ thống streaming hoặc tác vụ có ràng buộc thời gian, có thể cần mask bổ sung để decoder chỉ truy cập phần nguồn đã quan sát tại thời điểm đó.

Causal mask thường áp dụng cho decoder self-attention để ngăn nhìn thấy token đích tương lai. Nó không tự động áp dụng cho cross-attention.

### 4.4. Các ví dụ cross-attention khác

| Nguồn query | Nguồn key/value | Ví dụ |
|---|---|---|
| Token văn bản | Feature ảnh | Text-to-image grounding, hỏi đáp hình ảnh |
| Feature ảnh | Token văn bản | Image captioning, vision-language fusion |
| Decoder âm thanh | Biểu diễn văn bản | Text-conditioned speech generation |
| Trạng thái decoder | Encoder time-series | Dự báo có điều kiện theo biến ngoại sinh |
| Token truy vấn học được | Feature đầu vào | Query-based object detection |
| Một chuỗi cảm biến | Chuỗi cảm biến khác | Kết hợp thông tin đa nguồn |

Điểm chung là query quyết định **vị trí nào cần thông tin**, còn key/value cung cấp **nguồn thông tin được tra cứu**.

## 5. Multi-head attention

### 5.1. Vì sao cần nhiều head?

Một attention head tạo một cách kết hợp ngữ cảnh dựa trên một không gian chiếu Q/K/V. Multi-head attention dùng nhiều bộ chiếu song song để các head có thể học những quan hệ khác nhau.

Ví dụ, trong văn bản, một head có thể tập trung vào quan hệ gần, head khác vào chủ thể-vị ngữ, và head khác vào tham chiếu xa. Đây là cách diễn giải trực giác; không có bảo đảm mỗi head sẽ học đúng một vai trò ngôn ngữ dễ đặt tên.

### 5.2. Công thức

Với \(h\) heads:

\[
\operatorname{head}_i
=
\operatorname{Attention}
(QW_i^Q,KW_i^K,VW_i^V).
\]

Các đầu ra được nối theo chiều feature rồi chiếu tuyến tính:

\[
\boxed{
\operatorname{MHA}(Q,K,V)
=
\operatorname{Concat}
(\operatorname{head}_1,\ldots,\operatorname{head}_h)W^O
}
\]

Nếu tổng chiều model là \(d_{\mathrm{model}}\), thiết kế phổ biến dùng:

\[
d_k=d_v=d_{\mathrm{head}}
=\frac{d_{\mathrm{model}}}{h}.
\]

Mỗi head có không gian feature nhỏ hơn, còn concat khôi phục tổng chiều trước output projection.

### 5.3. Shape trong multi-head attention

Với batch-first và self-attention, \(X\) có shape \((B,L,d_{\mathrm{model}})\). Sau chiếu và tách heads:

\[
Q,K,V:(B,h,L,d_{\mathrm{head}}).
\]

Điểm số có shape \((B,h,L,L)\). Sau softmax và nhân V, đầu ra vẫn có shape \((B,h,L,d_{\mathrm{head}})\). Ghép heads và output projection trả về \((B,L,d_{\mathrm{model}})\).

### 5.4. Cross-attention nhiều head

Trong cross-attention:

\[
Q:(B,h,L_q,d_{\mathrm{head}}),
\]

\[
K,V:(B,h,L_s,d_{\mathrm{head}}).
\]

Ma trận attention có shape \((B,h,L_q,L_s)\), và output có shape \((B,L_q,d_{\mathrm{model}})\) sau khi ghép head và chiếu.

Số query và số key/value có thể khác nhau. Đây là điều bình thường, không cần pad hai chuỗi về cùng độ dài chỉ để attention chạy được.

## 6. Causal masking

### 6.1. Vì sao cần che token tương lai?

Trong sinh chuỗi tự hồi quy, mô hình dự đoán token tiếp theo dựa trên tiền tố đã biết:

\[
P(x_1,\ldots,x_T)
=
\prod_{t=1}^{T}P(x_t\mid x_1,\ldots,x_{t-1}).
\]

Khi huấn luyện song song trên cả chuỗi, decoder nhận nhiều vị trí cùng lúc. Nếu mỗi vị trí được phép attention đến token tương lai, mô hình có thể đọc trực tiếp đáp án mà nó cần dự đoán. Đây là **rò rỉ thông tin tương lai** (*future leakage*).

Causal mask giới hạn vị trí \(i\) chỉ được nhìn các key \(j\le i\):

\[
\boxed{
M_{ij}=
\begin{cases}
0,&j\le i\\
-\infty,&j>i
\end{cases}
}
\]

Mask được cộng vào logits trước softmax. Các vị trí tương lai nhận \(-\infty\), nên trọng số sau softmax bằng 0.

### 6.2. Ma trận causal mask

Với chuỗi dài 4, ma trận cho phép truy cập (1 = được phép) là:

~~~text
Query \ Key     1   2   3   4
      1         1   0   0   0
      2         1   1   0   0
      3         1   1   1   0
      4         1   1   1   1
~~~

Query ở vị trí 1 chỉ nhìn key 1; query ở vị trí 2 nhìn key 1 và 2; query ở vị trí 3 nhìn key 1, 2 và 3; query ở vị trí 4 nhìn toàn bộ tiền tố đến vị trí 4. Đường chéo được giữ vì token hiện tại có thể sử dụng biểu diễn của chính nó.

### 6.3. Causal mask trong huấn luyện next-token

Giả sử chuỗi token thật là:

~~~text
[BOS] Tôi thích học AI [EOS]
~~~

Một cách tạo dữ liệu teacher-forcing là:

~~~text
Input:  [BOS] Tôi   thích học
Target: Tôi   thích học   AI
~~~

Ở mỗi vị trí, mô hình dự đoán token tiếp theo. Causal mask bảo đảm vị trí input hiện tại không nhìn token input ở tương lai. Trong mô hình decoder-only, tất cả vị trí có thể được xử lý song song trong forward vì mask đã giới hạn vùng nhìn thấy.

Không nên đưa target chưa dịch vào input mà không có mask phù hợp. Cần kiểm tra cách căn chỉnh token, đặc biệt ở vị trí BOS/EOS và padding.

### 6.4. Causal mask không phải padding mask

Causal mask trả lời câu hỏi: **query ở vị trí này được phép nhìn về phía nào của thời gian?**

Padding mask trả lời câu hỏi: **vị trí nào chỉ là phần đệm và không chứa dữ liệu thật?**

Hai mask có thể cần dùng đồng thời. Với decoder có padding ở cuối chuỗi, một query hợp lệ không được nhìn key padding và cũng không được nhìn key tương lai.

### 6.5. Causal mask cho dự đoán chuỗi thời gian

Trong dự báo chuỗi thời gian, causal masking giúp bảo đảm dự đoán tại thời điểm \(t\) chỉ sử dụng dữ liệu đến thời điểm \(t\) (hoặc đến \(t-1\), tùy target alignment). Điều này quan trọng khi đánh giá dự báo tương lai.

Cần kiểm tra thêm:

- Feature normalization có được fit chỉ trên train hay vô tình dùng thống kê tương lai?
- Sliding window có vô tình chứa target ở horizon cần dự đoán?
- Feature ngoại sinh có thực sự sẵn có tại thời điểm inference?
- Train/validation/test có chia theo thời gian hợp lệ không?

Causal mask không tự ngăn mọi dạng leakage. Nó chỉ giới hạn kết nối attention; pipeline dữ liệu và feature engineering vẫn phải đúng.

## 7. Padding mask và các loại mask khác

### 7.1. Padding mask

Khi các chuỗi trong batch có độ dài khác nhau, thường cần pad về cùng chiều dài. Ví dụ:

~~~text
Chuỗi A: Tôi thích học AI
Chuỗi B: Mô hình học <PAD> <PAD>
~~~

Nếu PAD được phép làm key/value, query có thể lấy thông tin từ các vị trí không chứa dữ liệu thật. Padding mask chặn các vị trí đó.

Với key padding mask có shape \((B,L_k)\), mỗi phần tử biểu thị vị trí key có hợp lệ hay không. Các vị trí padding bị loại khỏi phép softmax attention.

Trong PyTorch nn.MultiheadAttention, key_padding_mask=True nghĩa là vị trí key tương ứng bị bỏ qua. Quy ước này cần phân biệt với boolean mask của scaled_dot_product_attention.

### 7.2. Kết hợp causal và padding mask

Với decoder self-attention, ta có thể kết hợp hai điều kiện:

\[
\operatorname{allowed}(i,j)
=
(j\le i)\land \operatorname{validKey}(j).
\]

Nếu validKey(j)=False, key bị chặn bất kể nó nằm ở quá khứ hay tương lai. Nếu key hợp lệ nhưng \(j>i\), causal mask vẫn chặn nó.

Với cross-attention, thường chỉ cần source padding mask. Nếu hệ thống có giới hạn truy cập theo thời gian, có thể kết hợp thêm một mask theo thời điểm.

### 7.3. Query padding và loss masking

Key padding mask chủ yếu ngăn các vị trí padding được dùng làm nguồn key/value. Nó không nhất thiết xóa mọi output được tính tại query padding. Các output đó thường cần được bỏ qua khi tính loss hoặc khi tổng hợp biểu diễn.

Vì vậy, cần phân biệt:

- Attention key mask: chặn vị trí nguồn không hợp lệ.
- Query/output mask: bỏ qua output ở vị trí query padding khi cần.
- Loss mask/ignore index: không tính loss trên target padding.

Chỉ mask attention mà vẫn tính loss trên target padding là chưa đủ.

## 8. Cài đặt scaled dot-product attention bằng PyTorch

Đoạn mã sau minh họa attention một head. Mask boolean ở đây dùng quy ước **True là được phép truy cập**. Mask phải có shape có thể broadcast đến ma trận điểm số \((B,L_q,L_k)\).

~~~python
import math
import torch


def scaled_dot_product_attention(q, k, v, allowed_mask=None):
    """
    q: (B, Lq, Dk)
    k: (B, Lk, Dk)
    v: (B, Lk, Dv)
    allowed_mask: boolean, True = query được phép đọc key
    """
    scores = torch.matmul(q, k.transpose(-2, -1))
    scores = scores / math.sqrt(q.shape[-1])

    if allowed_mask is not None:
        scores = scores.masked_fill(
            ~allowed_mask,
            float("-inf"),
        )

    weights = torch.softmax(scores, dim=-1)
    output = torch.matmul(weights, v)
    return output, weights


batch, length, dim = 2, 5, 16
q = torch.randn(batch, length, dim)
k = torch.randn(batch, length, dim)
v = torch.randn(batch, length, dim)

positions = torch.arange(length)
causal_allowed = positions[None, :] <= positions[:, None]
causal_allowed = causal_allowed[None, :, :]  # (1, L, L)

output, weights = scaled_dot_product_attention(
    q, k, v, causal_allowed
)

print("output:", output.shape)  # (2, 5, 16)
print("weights:", weights.shape)  # (2, 5, 5)
~~~

Hàm này dành cho minh họa và không có dropout, multi-head, padding mask hay kernel tối ưu. Khi dùng mask, cần bảo đảm mỗi query có ít nhất một key hợp lệ; nếu một hàng logits bị mask hoàn toàn bằng \(-\infty\), softmax có thể tạo NaN.

### 8.1. Kết hợp causal và padding trong ví dụ

~~~python
import torch

length = 5
pad_id = 0
tokens = torch.tensor([
    [4, 8, 9, 2, 0],
    [5, 3, 0, 0, 0],
])

positions = torch.arange(length, device=tokens.device)
causal = positions[None, :] <= positions[:, None]  # (L, L)

valid_keys = (tokens != pad_id)[:, None, :]         # (B, 1, L)
allowed = causal[None, :, :] & valid_keys           # (B, L, L)

print(allowed.shape)  # (2, 5, 5)
~~~

Trong ví dụ, allowed[b, i, j] là True khi key j không phải padding và không nằm sau query i. Khi mở rộng sang multi-head, thêm trục head để broadcast, ví dụ \((B,1,L,L)\).

Nếu một chuỗi rỗng hoặc một query không có bất kỳ key hợp lệ nào, cần xử lý riêng thay vì đưa hàng mask toàn False vào softmax.

## 9. Dùng PyTorch scaled_dot_product_attention

PyTorch cung cấp torch.nn.functional.scaled_dot_product_attention để thực hiện phép attention, có thể dùng kernel tối ưu tùy thiết bị, dtype và shape.

~~~python
import torch
import torch.nn.functional as F

batch, heads, length, head_dim = 2, 4, 12, 16
q = torch.randn(batch, heads, length, head_dim)
k = torch.randn(batch, heads, length, head_dim)
v = torch.randn(batch, heads, length, head_dim)

# Không truyền attn_mask khi chỉ cần causal attention.
output = F.scaled_dot_product_attention(
    q, k, v,
    attn_mask=None,
    dropout_p=0.0,
    is_causal=True,
)

print(output.shape)  # (2, 4, 12, 16)
~~~

Với SDPA, boolean attn_mask có quy ước **True là vị trí được phép tham gia attention**. Float mask được cộng vào attention score; giá trị âm lớn hoặc \(-\infty\) có thể dùng để chặn vị trí.

Nếu cần kết hợp causal mask với padding mask, tạo một boolean mask kết hợp rồi gọi SDPA với is_causal=False. Theo API SDPA, không truyền đồng thời một attn_mask tùy chỉnh và is_causal=True.

~~~python
import torch
import torch.nn.functional as F

batch, heads, length, head_dim = 2, 4, 5, 8
q = torch.randn(batch, heads, length, head_dim)
k = torch.randn(batch, heads, length, head_dim)
v = torch.randn(batch, heads, length, head_dim)

tokens = torch.tensor([
    [2, 7, 4, 9, 0],
    [2, 5, 0, 0, 0],
])

positions = torch.arange(length, device=tokens.device)
causal = positions[None, :] <= positions[:, None]  # (L, L)
valid_keys = (tokens != 0)[:, None, None, :]        # (B, 1, 1, L)
allowed = causal[None, None, :, :] & valid_keys     # (B, 1, L, L)

output = F.scaled_dot_product_attention(
    q, k, v,
    attn_mask=allowed,
    dropout_p=0.0,
    is_causal=False,
)
print(output.shape)
~~~

Trong thực tế, hãy kiểm tra tài liệu của phiên bản PyTorch đang cài đặt vì backend, kernel được chọn và một số tùy chọn hiệu năng phụ thuộc phiên bản/phần cứng. Khi mô hình ở chế độ evaluation, truyền dropout_p=0.0; SDPA nhận xác suất dropout trực tiếp trong lời gọi hàm.

## 10. Dùng nn.MultiheadAttention

nn.MultiheadAttention đóng gói phép chiếu Q/K/V, chia head, attention và output projection.

### 10.1. Causal self-attention

Trong nn.MultiheadAttention, boolean attn_mask=True có nghĩa là **không được phép attention**. Điều này ngược với boolean mask của SDPA, nơi True nghĩa là được phép.

~~~python
import torch
import torch.nn as nn

batch, length, dim, heads = 2, 6, 32, 4
x = torch.randn(batch, length, dim)

mha = nn.MultiheadAttention(
    embed_dim=dim,
    num_heads=heads,
    batch_first=True,
)

# True ở tam giác trên: chặn vị trí tương lai.
causal_mask = torch.triu(
    torch.ones(length, length, dtype=torch.bool),
    diagonal=1,
)

output, weights = mha(
    x, x, x,
    attn_mask=causal_mask,
    need_weights=False,
)

print(output.shape)  # (2, 6, 32)
~~~

Ở đây Q, K và V đều là x, nên đây là self-attention. Causal mask chặn key nằm sau query tương ứng.

### 10.2. Cross-attention

Trong cross-attention, query và memory có thể có độ dài khác nhau:

~~~python
import torch
import torch.nn as nn

batch, target_len, source_len, dim = 2, 5, 9, 32

decoder_states = torch.randn(batch, target_len, dim)
encoder_memory = torch.randn(batch, source_len, dim)

cross_attention = nn.MultiheadAttention(
    embed_dim=dim,
    num_heads=4,
    batch_first=True,
)

# True ở key_padding_mask nghĩa là key nguồn bị bỏ qua.
source_padding_mask = torch.tensor([
    [False, False, False, False, False, False, True, True, True],
    [False, False, False, False, False, False, False, True, True],
])

context, _ = cross_attention(
    query=decoder_states,
    key=encoder_memory,
    value=encoder_memory,
    key_padding_mask=source_padding_mask,
    need_weights=False,
)

print(context.shape)  # (2, 5, 32)
~~~

Kết quả có độ dài target_len=5 vì mỗi query decoder tạo một output. Key/value có độ dài 9 và các vị trí source padding bị bỏ qua.

### 10.3. Phân biệt quy ước mask của hai API

| API | Boolean mask True có nghĩa | Shape thường gặp |
|---|---|---|
| F.scaled_dot_product_attention | Cho phép attention | Có thể broadcast tới \((B,\ldots,L_q,L_k)\) |
| nn.MultiheadAttention.attn_mask | Chặn attention | \((L_q,L_k)\) hoặc \((B\cdot h,L_q,L_k)\) |
| nn.MultiheadAttention.key_padding_mask | Bỏ qua key/value tương ứng | \((B,L_k)\) |

Đây là nguồn lỗi dễ gặp khi chuyển code giữa hai API. Không nên tái sử dụng trực tiếp một boolean mask mà không kiểm tra ý nghĩa True/False và shape.

## 11. Causal attention trong decoder Transformer

Một decoder Transformer thường có các thành phần theo thứ tự:

1. Masked self-attention trên chuỗi đích.
2. Cross-attention tới encoder memory nếu là kiến trúc encoder-decoder.
3. Feed-forward network.
4. Residual connection và normalization quanh các sublayer theo biến thể kiến trúc.

~~~text
Target tokens (đã dịch phải)
          │
          ▼
  Causal self-attention
          │
          ▼
   Add & Normalize
          │
          ▼
  Cross-attention ◄──── Encoder memory
          │
          ▼
   Add & Normalize
          │
          ▼
      Feed-forward
          │
          ▼
   Add & Normalize
          │
          ▼
      Output logits
~~~

Decoder-only Transformer thường chỉ có masked self-attention và feed-forward trong mỗi block, không có encoder cross-attention. Encoder-decoder Transformer dùng cross-attention để decoder truy vấn memory từ encoder.

### 11.1. Teacher forcing và dịch phải

Trong huấn luyện sinh chuỗi, input decoder thường được dịch phải để tại vị trí t, mô hình dự đoán token kế tiếp. Ví dụ:

~~~text
Chuỗi thật: [BOS] A B C [EOS]

Decoder input: [BOS] A B C
Target:        A     B C [EOS]
~~~

Causal mask bảo đảm vị trí input hiện tại không đọc các vị trí input tương lai. Việc dịch input/target và causal mask cùng nhau tạo điều kiện huấn luyện tự hồi quy đúng.

### 11.2. Inference và KV cache

Khi sinh từng token, decoder chỉ cần query cho token mới nhưng vẫn cần key/value của tiền tố trước đó. **KV cache** lưu key/value đã tính ở các bước trước để không phải tính lại toàn bộ chúng cho mỗi token.

KV cache giúp giảm lượng phép chiếu lặp lại khi sinh autoregressive, đổi lại dùng bộ nhớ để lưu K/V theo chiều dài chuỗi. Causal mask hoặc cách tổ chức attention tương đương vẫn phải bảo đảm query mới chỉ đọc phần tiền tố hợp lệ.

## 12. Độ phức tạp và chi phí bộ nhớ

### 12.1. Self-attention

Với chuỗi dài \(L\), số chiều \(d\), phần tính điểm và kết hợp value có chi phí xấp xỉ:

\[
\mathcal O(BL^2d).
\]

Ma trận attention có \(BhL^2\) phần tử nếu lưu tường minh theo head. Các phép chiếu Q/K/V và output có chi phí xấp xỉ:

\[
\mathcal O(BLd^2)
\]

khi tổng chiều model là \(d\).

### 12.2. Cross-attention

Với query dài \(L_q\) và source dài \(L_s\), chi phí attention là:

\[
\boxed{
\mathcal O(BL_qL_sd)
}
\]

Bộ nhớ ma trận điểm số theo head tỷ lệ với:

\[
\mathcal O(BhL_qL_s).
\]

Cross-attention có thể rẻ hơn self-attention trên một chuỗi rất dài nếu một trong hai chiều ngắn, nhưng không phải luôn rẻ hơn: chi phí phụ thuộc tích \(L_qL_s\).

### 12.3. Causal mask có làm giảm chi phí bậc hai không?

Mask causal làm gần một nửa các cặp query-key ở tam giác trên không hợp lệ. Tuy nhiên, một implementation attention dense thông thường vẫn có thể tạo hoặc xử lý tensor kích thước \(L\times L\). Do đó, chỉ thêm mask không tự động biến độ phức tạp bộ nhớ/thời gian thành tuyến tính.

Một số kernel tối ưu có thể khai thác cấu trúc causal hoặc block-sparse để tránh tính phần bị che. Hiệu quả thực tế phụ thuộc backend, dtype, shape và thiết bị.

## 13. Ứng dụng self-attention, cross-attention và causal masking

| Miền | Self-attention | Cross-attention | Causal masking |
|---|---|---|---|
| Văn bản | Mã hóa quan hệ giữa token | Decoder truy vấn encoder hoặc kết hợp hai nguồn | Sinh token kế tiếp |
| Ảnh | Quan hệ giữa patch/region | Query văn bản truy vấn feature ảnh hoặc ngược lại | Mô hình sinh ảnh theo patch/token nếu tự hồi quy |
| Âm thanh | Quan hệ giữa frame/segment | Decoder âm thanh truy vấn văn bản hoặc feature điều kiện | Sinh waveform/token âm thanh theo thời gian |
| Chuỗi thời gian | Quan hệ giữa các thời điểm/biến | Chuỗi dự báo truy vấn feature ngoại sinh | Dự báo tương lai không nhìn dữ liệu sau thời điểm dự báo |
| Đồ thị động | Quan hệ giữa sự kiện hoặc node token | Truy vấn bộ nhớ sự kiện/đặc trưng khác | Chặn sự kiện xảy ra sau thời điểm truy vấn |

Trong mỗi miền, cần xác định rõ “một token” đại diện cho gì và thứ tự thời gian/không gian được mã hóa ra sao. Attention là cơ chế kết hợp biểu diễn; chất lượng phụ thuộc cách tạo token, vị trí, mask, dữ liệu và mục tiêu huấn luyện.

## 14. Những lỗi thường gặp

**Nhầm self-attention với cross-attention.** Nếu Q, K, V cùng bắt nguồn từ một chuỗi thì đó là self-attention. Nếu Q đến từ chuỗi khác K/V thì đó là cross-attention.

**Cho rằng cross-attention luôn cần causal mask.** Thông thường decoder cross-attention tới encoder memory đã có sẵn không cần causal mask. Source padding mask vẫn có thể cần thiết.

**Đặt causal mask ngược chiều.** Causal mask phải chặn key tương lai, tức tam giác trên nếu query là hàng và key là cột theo thứ tự tăng dần. Kiểm tra bằng ma trận nhỏ trước khi huấn luyện.

**Dùng nhầm quy ước boolean mask.** SDPA dùng True là được phép; nn.MultiheadAttention dùng True là bị chặn đối với attn_mask và key_padding_mask.

**Quên padding mask.** Token padding có thể ảnh hưởng biểu diễn nếu vẫn được dùng làm key/value. Cần mask attention và bỏ qua target padding trong loss.

**Mask tất cả key của một query.** Hàng logits toàn \(-\infty\) có thể làm softmax sinh NaN. Bảo đảm mỗi query có key hợp lệ hoặc có cách xử lý riêng.

**Dùng self-attention encoder cho tác vụ sinh mà không causal.** Khi dự đoán token tiếp theo, mô hình có thể đọc token tương lai và đạt metric giả tạo do leakage.

**Dịch input/target sai.** Kiểm tra BOS/EOS, vị trí dự đoán và causal mask cùng lúc; một bước lệch có thể khiến mô hình học sai mục tiêu.

**Bỏ qua positional information.** Attention không tự cung cấp thứ tự chuỗi; cần positional encoding/embedding hoặc cơ chế vị trí tương đối thích hợp.

**Đồng nhất số head với năng lực biểu diễn.** Tăng head count không tự động cải thiện chất lượng. Cần xét tổng chiều model, head dimension, chi phí và kết quả thực nghiệm.

**Dùng mask đúng nhưng split dữ liệu sai.** Causal mask không ngăn rò rỉ do chuẩn hóa trên toàn bộ dữ liệu, target nằm trong feature hoặc chia train/test sai theo thời gian.

## 15. Bài tập thực hành

### Bài 1. Xác định self-attention hay cross-attention

Với mỗi tình huống, xác định loại attention và nguồn tạo Q/K/V:

1. Encoder đọc một câu và cho phép mọi token nhìn các token khác.
2. Decoder dùng trạng thái hiện tại để truy vấn biểu diễn câu nguồn.
3. Các patch ảnh truy vấn lẫn nhau trong cùng feature map.
4. Token văn bản truy vấn feature của ảnh.

### Bài 2. Tính shape attention

Một batch có \(B=4\), chuỗi query dài \(L_q=6\), chuỗi key/value dài \(L_k=10\), số heads \(h=8\), head dimension \(d_h=16\).

1. Shape Q, K và V sau khi tách head là gì?
2. Shape ma trận attention là gì?
3. Shape output sau khi ghép heads là gì?

### Bài 3. Tạo causal mask

Với chuỗi dài 5, hãy viết ma trận allowed mask. Giải thích query ở vị trí 3 được phép đọc những key nào và vì sao key ở vị trí 4, 5 phải bị chặn.

### Bài 4. Kết hợp causal và padding mask

Một batch có hai chuỗi:

~~~text
A: [BOS, 4, 5, 6, PAD]
B: [BOS, 8, PAD, PAD, PAD]
~~~

Hãy mô tả key hợp lệ của mỗi chuỗi và cách kết hợp với causal mask. Vì sao loss ở các vị trí target PAD cũng cần được bỏ qua?

### Bài 5. Decoder encoder-decoder

Một decoder có 7 query token và encoder tạo 12 source token. Cross-attention có cần ma trận attention vuông không? Shape score matrix là gì? Nếu 3 source token cuối là padding, mask nào cần dùng?

### Bài 6. Phát hiện leakage trong dự báo

Một mô hình dự báo giá trị tại \(t+1\) dùng self-attention trên cửa sổ gồm \(x_{t-4},\ldots,x_t,x_{t+1}\), đồng thời không có causal mask. Hãy chỉ ra leakage và đề xuất cách sửa input, target và mask.

### Gợi ý tự đối chiếu

**Bài 1.**

1. Self-attention: Q, K, V đều từ biểu diễn câu encoder.
2. Cross-attention: Q từ decoder; K và V từ encoder memory.
3. Self-attention: Q, K, V từ feature map/patch token ảnh.
4. Cross-attention: Q từ token văn bản; K và V từ feature ảnh.

**Bài 2.**

- Q: \((4,8,6,16)\).
- K và V: \((4,8,10,16)\) nếu \(d_v=d_h=16\).
- Score matrix: \((4,8,6,10)\).
- Output sau ghép head: \((4,6,128)\), vì \(8\times16=128\).

**Bài 3.**

~~~text
1 0 0 0 0
1 1 0 0 0
1 1 1 0 0
1 1 1 1 0
1 1 1 1 1
~~~

Query ở vị trí 3 được đọc key 1, 2 và 3. Key 4 và 5 thuộc tương lai so với vị trí 3 nên phải bị chặn để tránh leakage.

**Bài 4.**

- Chuỗi A có 4 key hợp lệ: BOS, 4, 5, 6; PAD bị chặn.
- Chuỗi B có 2 key hợp lệ: BOS, 8; ba PAD bị chặn.
- Kết hợp causal mask với điều kiện key hợp lệ bằng phép AND trên allowed mask.
- Target PAD không phải token thật nên không được tính loss; nếu không, mô hình bị phạt hoặc được thưởng dựa trên vị trí không có mục tiêu ngữ nghĩa.

**Bài 5.**

Không cần vuông. Score matrix có shape \((B,h,7,12)\). Dùng source key padding mask để chặn ba vị trí cuối. Causal mask thường không cần nếu encoder memory đã có sẵn toàn bộ source.

**Bài 6.**

Input chứa \(x_{t+1}\), chính là giá trị cần dự báo, nên mô hình có thể đọc đáp án. Sửa input thành cửa sổ chỉ đến \(x_t\), target là \(x_{t+1}\), và bảo đảm mọi feature tại thời điểm dự đoán chỉ dùng thông tin đã có. Nếu mô hình dự đoán nhiều bước trong cùng chuỗi tự hồi quy, dùng causal mask để query ở mỗi vị trí không nhìn các bước tương lai.

## 16. Checklist triển khai attention

- **Xác định nguồn Q/K/V:** cùng chuỗi hay hai nguồn khác nhau.
- **Kiểm tra shape:** batch, head, query length, key length và head dimension.
- **Chọn loại attention:** self-attention encoder, causal self-attention decoder hay cross-attention.
- **Đặt positional information:** bảo đảm mô hình biết thứ tự hoặc vị trí khi tác vụ yêu cầu.
- **Chọn mask đúng:** causal, padding, source mask hoặc kết hợp nhiều điều kiện.
- **Kiểm tra quy ước API:** True có nghĩa cho phép hay chặn theo đúng hàm PyTorch đang dùng.
- **Tránh hàng mask rỗng:** mỗi query phải có key hợp lệ hoặc có cách xử lý riêng.
- **Căn chỉnh target:** kiểm tra dịch phải, BOS/EOS và next-token label.
- **Mask loss padding:** không tính loss trên target không hợp lệ.
- **Ngăn leakage dữ liệu:** kiểm tra feature, split, thời điểm và preprocessing.
- **Đo chi phí:** sequence length, head count, memory, latency và throughput.
- **Ghi cấu hình:** số heads, dimension, dropout, loại mask, positional encoding và phiên bản framework.

**Ghi nhớ:** Self-attention dùng Q, K và V từ cùng một chuỗi để các vị trí trao đổi thông tin; cross-attention dùng query của một chuỗi để truy vấn key/value từ chuỗi khác. Causal masking giới hạn mỗi query chỉ nhìn các vị trí quá khứ và hiện tại, còn padding mask loại bỏ những key không chứa dữ liệu thật. Hãy kiểm tra nguồn Q/K/V, chiều mask, quy ước boolean của API và cách căn chỉnh target trước khi huấn luyện để tránh lỗi shape và rò rỉ thông tin tương lai.

