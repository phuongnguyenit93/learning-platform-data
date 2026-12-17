# Scaled dot-product attention và multi-head attention

> **Học phần:** AI_DEEP_LEARNING  
> **Chương:** Attention và Transformer  
> **Phạm vi:** Thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; bài học tập trung vào cơ chế attention và cách cơ chế này được dùng trong Transformer.

Attention cho phép một vị trí trong chuỗi chọn lọc thông tin từ những vị trí khác. Thay vì nén toàn bộ quá khứ vào một trạng thái ẩn cố định, mô hình tạo các trọng số phụ thuộc dữ liệu để kết hợp những biểu diễn đang cần thiết. Cơ chế **scaled dot-product attention** thực hiện việc này bằng ba tensor Query (Q), Key (K) và Value (V). **Multi-head attention** chạy nhiều attention head song song trên các phép chiếu khác nhau rồi kết hợp kết quả.

Đây là thành phần cốt lõi của Transformer, được dùng trong xử lý ngôn ngữ, thị giác máy tính, âm thanh, chuỗi thời gian và nhiều bài toán đa phương thức. Để hiểu và triển khai đúng, người học cần nắm rõ ý nghĩa của Q/K/V, chiều của tensor, phép chia tỷ lệ theo căn bậc hai của chiều key, softmax, mask và cách tách/gộp head.

Sau bài này, người học có thể:

1. Giải thích vai trò của Query, Key và Value.
2. Tính scaled dot-product attention bằng tay và bằng PyTorch.
3. Giải thích vì sao logits được chia cho \(\sqrt{d_k}\).
4. Phân biệt self-attention, cross-attention, padding mask và causal mask.
5. Mô tả cách multi-head attention chiếu, tách, tính và gộp các head.
6. Kiểm tra shape, masking, dropout và các lỗi thường gặp khi triển khai.
7. Đánh giá chi phí tính toán, giới hạn độ dài chuỗi và vai trò của attention trong Transformer.

## 1. Trực giác: mỗi vị trí cần thông tin từ vị trí nào?

### 1.1. Ví dụ trong ngôn ngữ

Xét câu: “Con mèo nằm trên ghế vì nó rất êm.” Khi biểu diễn từ “nó”, mô hình có thể cần xem lại “ghế” để hiểu vật được mô tả là êm. Một vị trí không chỉ phụ thuộc token liền trước; nó có thể cần thông tin từ một vị trí cách xa trong câu.

Attention tạo một cơ chế để vị trí hiện tại tính mức liên quan với các vị trí khác, sau đó lấy tổ hợp có trọng số của các biểu diễn tương ứng. Trọng số này thay đổi theo đầu vào, vì vậy cùng một vị trí trong các câu khác nhau có thể tập trung vào các token khác nhau.

### 1.2. Ví dụ ngoài văn bản

- **Ảnh:** một patch có thể cần thông tin từ patch ở xa để nhận diện bộ phận của cùng vật thể.
- **Âm thanh:** một frame có thể cần ngữ cảnh từ các frame trước và sau để phân biệt âm vị.
- **Chuỗi thời gian:** thời điểm hiện tại có thể phụ thuộc vào chu kỳ hoặc sự kiện xảy ra từ lâu.
- **Đồ thị:** một node có thể tổng hợp biểu diễn từ những node khác theo quan hệ đã mã hóa.

Attention không tự biết vị trí nào gần nhau về mặt không gian/thời gian. Mô hình cần positional encoding, cấu trúc mask, graph bias hoặc tín hiệu quan hệ phù hợp để thể hiện thông tin đó.

### 1.3. Attention như phép truy xuất mềm

- Query: thông tin mà vị trí hiện tại đang tìm.
- Key: mô tả để so khớp từng vị trí có thể được truy xuất.
- Value: nội dung sẽ được lấy nếu vị trí đó được chú ý.

Query so sánh với các Key để tạo điểm số. Softmax biến điểm số thành trọng số. Các Value được cộng có trọng số để tạo đầu ra. Đây là phép truy xuất mềm (*soft retrieval*): mô hình thường kết hợp nhiều vị trí, thay vì chọn duy nhất một vị trí.

## 2. Query, Key và Value

### 2.1. Đầu vào và các phép chiếu

Giả sử chuỗi đầu vào đã được biểu diễn thành ma trận:

\[
X\in\mathbb R^{L\times d_{\mathrm{model}}},
\]

trong đó \(L\) là số token và \(d_{\mathrm{model}}\) là chiều biểu diễn. Ta tạo ba phép chiếu tuyến tính:

\[
Q=XW^Q,\qquad K=XW^K,\qquad V=XW^V.
\]

Với self-attention, Q, K và V được tạo từ cùng một tensor \(X\), nhưng dùng các ma trận trọng số khác nhau. Với cross-attention, Q thường đến từ chuỗi truy vấn (ví dụ decoder), còn K và V đến từ chuỗi nguồn (ví dụ encoder).

### 2.2. Vai trò từng thành phần

| Thành phần | Vai trò | Câu hỏi trực giác |
|---|---|---|
| Query \(Q\) | Biểu diễn yêu cầu của vị trí đang truy xuất | “Tôi đang tìm loại thông tin nào?” |
| Key \(K\) | Biểu diễn để tính độ tương thích với Query | “Vị trí này có phù hợp với yêu cầu không?” |
| Value \(V\) | Nội dung được tổng hợp sau khi có trọng số | “Nếu chọn vị trí này, tôi nhận thông tin gì?” |

Key và Value có cùng số vị trí nguồn nhưng không cần cùng chiều đặc trưng. Query và Key phải có cùng chiều \(d_k\) để tích vô hướng hợp lệ. Value có chiều \(d_v\), là chiều của đầu ra mỗi head.

### 2.3. Chiếu tuyến tính học được

Các ma trận \(W^Q,W^K,W^V\) được học qua backpropagation. Chúng cho phép mô hình biến đổi biểu diễn đầu vào thành không gian phù hợp cho việc so khớp và truyền thông tin. Q/K không phải nhãn hoặc từ khóa được con người viết sẵn; chúng là biểu diễn được học.

Một token có thể có Key hữu ích để các vị trí khác tìm đến, đồng thời có Query hữu ích để nó truy xuất thông tin. Hai vai trò này được biểu diễn bằng hai phép chiếu riêng.

## 3. Scaled dot-product attention

### 3.1. Tính điểm tương thích

Với Query \(q_i\) tại vị trí \(i\) và Key \(k_j\) tại vị trí \(j\), điểm tương thích là tích vô hướng:

\[
s_{ij}=q_i^\top k_j.
\]

Điểm càng lớn thì vị trí \(j\) càng được ưu tiên đối với Query \(i\). Với toàn bộ chuỗi:

\[
S=QK^\top.
\]

Nếu có \(L_q\) query và \(L_k\) key, ma trận score có shape \(L_q\times L_k\).

### 3.2. Vì sao cần scale?

Nếu các thành phần của Query và Key có trung bình gần 0, phương sai gần 1 và tương đối độc lập, phương sai của tích vô hướng có xu hướng tăng theo số chiều \(d_k\). Khi \(d_k\) lớn, score có thể có trị tuyệt đối lớn.

Softmax trên các logits quá lớn thường trở nên rất nhọn: một phần tử chiếm gần hết xác suất, các phần tử còn lại gần 0. Khi đó gradient qua softmax có thể nhỏ ở nhiều vị trí, khiến quá trình học khó hơn.

Scaled dot-product attention chia score cho căn bậc hai của chiều Key:

\[
\boxed{\mathrm{Attention}(Q,K,V)
=\mathrm{softmax}\left(
\frac{QK^\top}{\sqrt{d_k}}
\right)V.}
\]

Hệ số \(\frac{1}{\sqrt{d_k}}\) giữ thang logits ổn định hơn khi thay đổi chiều head. Đây là lý do thiết kế chính; nó không bảo đảm logits luôn có phương sai đúng bằng 1 trong mọi mạng thực tế.

### 3.3. Tại sao không chia cho \(d_k\)?

Theo giả định độc lập và phương sai gần 1, tổng \(d_k\) tích thành phần có phương sai xấp xỉ \(d_k\), do đó độ lệch chuẩn tăng xấp xỉ \(\sqrt{d_k}\). Chia cho \(\sqrt{d_k}\) giúp đưa độ lệch chuẩn về thang gần ổn định. Chia cho \(d_k\) có thể làm logits quá nhỏ và softmax quá phẳng.

### 3.4. Softmax và tổng hợp Value

Trọng số attention:

\[
A=\mathrm{softmax}\left(\frac{QK^\top}{\sqrt{d_k}}\right).
\]

Softmax được áp dụng trên chiều Key, tức mỗi hàng tương ứng một Query và tổng trọng số của hàng bằng 1 trước dropout:

\[
\sum_{j=1}^{L_k}A_{ij}=1.
\]

Đầu ra:

\[
O=AV,\qquad
o_i=\sum_{j=1}^{L_k}A_{ij}v_j.
\]

Query không trực tiếp lấy trung bình các Key; Key chỉ tham gia tạo trọng số, còn Value mới là nội dung được tổng hợp.

## 4. Tính attention bằng một ví dụ số

Giả sử có một Query và hai cặp Key/Value:

\[
q=[1,0],\quad
k_1=[1,0],\quad
k_2=[0,1],
\]
\[
v_1=[2,0],\qquad v_2=[0,4].
\]

Với \(d_k=2\), score chưa scale là:

\[
q^\top k_1=1,\qquad q^\top k_2=0.
\]

Sau khi chia cho \(\sqrt{2}\):

\[
s_1=\frac{1}{\sqrt2}\approx0{,}7071,\qquad s_2=0.
\]

Softmax:

\[
\alpha_1=\frac{e^{0{,}7071}}{e^{0{,}7071}+e^0}
\approx0{,}670,\qquad \alpha_2\approx0{,}330.
\]

Đầu ra attention:

\[
o=\alpha_1v_1+\alpha_2v_2
\approx[1{,}340,\ 1{,}320].
\]

Query tương đồng với \(k_1\) hơn nên Value \(v_1\) nhận trọng số lớn hơn. Nhưng đầu ra vẫn kết hợp cả hai Value. Nếu bỏ scale, softmax của score \([1,0]\) xấp xỉ \([0{,}731,0{,}269]\), nhọn hơn trong ví dụ này.

## 5. Kích thước tensor và phép tính theo batch

### 5.1. Shape tổng quát

Với batch gồm \(B\) chuỗi:

| Tensor | Shape |
|---|---|
| Query | \(B\times L_q\times d_k\) |
| Key | \(B\times L_k\times d_k\) |
| Value | \(B\times L_k\times d_v\) |
| Score \(QK^\top\) | \(B\times L_q\times L_k\) |
| Attention weights | \(B\times L_q\times L_k\) |
| Output | \(B\times L_q\times d_v\) |

Trong multi-head attention, có thêm chiều head \(H\):

| Tensor | Shape |
|---|---|
| Q | \(B\times H\times L_q\times d_k\) |
| K | \(B\times H\times L_k\times d_k\) |
| V | \(B\times H\times L_k\times d_v\) |
| Scores/weights | \(B\times H\times L_q\times L_k\) |
| Output từng head | \(B\times H\times L_q\times d_v\) |

### 5.2. Các phép nhân ma trận

Với Q shape \(B\times H\times L_q\times d_k\), K shape \(B\times H\times L_k\times d_k\):

\[
QK^\top:
(B,H,L_q,d_k)\times(B,H,d_k,L_k)
\rightarrow(B,H,L_q,L_k).
\]

Sau softmax, nhân với V:

\[
AV:
(B,H,L_q,L_k)\times(B,H,L_k,d_v)
\rightarrow(B,H,L_q,d_v).
\]

Lỗi thường gặp là transpose sai chiều K, hoặc dùng nhầm chiều sequence với chiều head. Hãy viết shape ở từng bước trước khi gọi phép nhân ma trận.

### 5.3. Ví dụ reshape multi-head

Giả sử batch \(B=8\), sequence length \(L=128\), model dimension \(d_{\mathrm{model}}=512\), số head \(H=8\). Mỗi head có \(d_k=d_v=64\).

Sau linear projection, Q/K/V ban đầu có shape \(8\times128\times512\). Reshape và transpose để đưa head lên trước sequence:

\[
(8,128,512)\rightarrow(8,128,8,64)
\rightarrow(8,8,128,64).
\]

Attention weights có shape \(8\times8\times128\times128\). Kết quả các head có shape \(8\times8\times128\times64\), rồi transpose/reshape về \(8\times128\times512\).

## 6. Multi-head attention

### 6.1. Công thức

Thay vì chỉ chạy một attention duy nhất, multi-head attention tạo nhiều phép chiếu độc lập:

\[
\mathrm{head}_i
=\mathrm{Attention}(QW_i^Q,KW_i^K,VW_i^V).
\]

Sau đó nối các đầu ra:

\[
\boxed{
\mathrm{MultiHead}(Q,K,V)
=\mathrm{Concat}(\mathrm{head}_1,\ldots,\mathrm{head}_H)W^O.
}
\]

Mỗi head có bộ trọng số chiếu riêng. Nhờ vậy, các head có thể học các kiểu quan hệ khác nhau trong không gian biểu diễn. Đây là khả năng mà một attention đơn với cùng tổng chiều không nhất thiết tái hiện theo cách tham số hóa giống hệt.

### 6.2. Vì sao cần nhiều head?

Trong một bài toán ngôn ngữ, các head có thể học cách tập trung vào quan hệ cú pháp, tham chiếu, vị trí gần hoặc phụ thuộc xa. Trong ảnh, các head có thể tổng hợp thông tin từ patch khác nhau. Đây là các xu hướng có thể quan sát, không phải cam kết rằng mỗi head luôn có một vai trò ngữ nghĩa tách biệt.

Các head có thể trùng lặp, ít hoạt động hoặc học các mẫu khó diễn giải. Không nên kết luận một head “chắc chắn là head cú pháp” chỉ từ một vài bản đồ attention.

### 6.3. Chiều của mỗi head

Thiết kế phổ biến đặt:

\[
d_k=d_v=\frac{d_{\mathrm{model}}}{H}.
\]

Ví dụ \(d_{\mathrm{model}}=512\), \(H=8\), mỗi head có chiều 64. Sau khi nối \(H\) head, chiều tổng trở lại 512 rồi qua phép chiếu đầu ra \(W^O\).

Không bắt buộc mọi kiến trúc đều dùng đúng công thức này; có thể dùng chiều key/value khác hoặc các biến thể multi-query/grouped-query. Nhưng trong multi-head attention tiêu chuẩn, đây là cấu hình thông dụng.

### 6.4. Các tham số chiếu

Với self-attention tiêu chuẩn:

- Q projection: \(d_{\mathrm{model}}\rightarrow H d_k\).
- K projection: \(d_{\mathrm{model}}\rightarrow H d_k\).
- V projection: \(d_{\mathrm{model}}\rightarrow H d_v\).
- Output projection: \(H d_v\rightarrow d_{\mathrm{model}}\).

Nếu \(d_k=d_v=d_{\mathrm{model}}/H\), tổng số tham số ma trận chiếu xấp xỉ \(4d_{\mathrm{model}}^2\), chưa tính bias. Vì vậy, tăng số head trong khi giữ \(d_{\mathrm{model}}\) cố định thường giữ tổng chiều Q/K/V gần như không đổi; nó thay cách chia biểu diễn thành nhiều head nhỏ.

## 7. Self-attention và cross-attention

### 7.1. Self-attention

Q, K và V được tạo từ cùng một chuỗi:

\[
Q=XW^Q,\quad K=XW^K,\quad V=XW^V.
\]

Mỗi vị trí trong chuỗi có thể truy xuất thông tin từ những vị trí khác trong cùng chuỗi, tùy mask. Encoder Transformer thường dùng self-attention hai chiều (không causal), còn decoder tự hồi quy dùng causal self-attention.

### 7.2. Cross-attention

Q đến từ một chuỗi, K/V đến từ chuỗi khác:

\[
Q=X_{\mathrm{query}}W^Q,\quad
K=X_{\mathrm{source}}W^K,\quad
V=X_{\mathrm{source}}W^V.
\]

Ví dụ trong Transformer encoder-decoder:

- Query đến từ hidden states của decoder.
- Key và Value đến từ output của encoder.
- Mỗi vị trí decoder chọn thông tin liên quan trong chuỗi nguồn.

### 7.3. So sánh

| Thuộc tính | Self-attention | Cross-attention |
|---|---|---|
| Nguồn Q | Chuỗi hiện tại | Chuỗi truy vấn |
| Nguồn K/V | Cùng chuỗi với Q | Chuỗi nguồn khác |
| Ví dụ | Token nhìn các token khác trong câu | Decoder nhìn biểu diễn encoder |
| Kích thước score | \(L\times L\) nếu cùng độ dài | \(L_q\times L_k\) |

Cross-attention là nền tảng cho nhiều hệ thống đa phương thức: ví dụ biểu diễn văn bản truy xuất feature ảnh, hoặc decoder âm thanh truy xuất biểu diễn văn bản.

## 8. Masking: giới hạn những vị trí được chú ý

### 8.1. Vì sao cần mask?

Không phải vị trí nào cũng được phép truy cập mọi vị trí khác:

- Token padding không chứa nội dung thật và không nên được dùng làm Key.
- Decoder tự hồi quy không được nhìn token tương lai.
- Một số tác vụ có cấu trúc truy cập riêng, chẳng hạn attention theo cửa sổ hoặc graph neighborhood.

Mask được cộng vào score hoặc dùng để đánh dấu những phần tử không hợp lệ trước softmax.

### 8.2. Padding mask

Giả sử các chuỗi trong batch được padding về cùng độ dài. Với mỗi mẫu, chỉ một số token là hợp lệ. Padding mask ngăn Query chú ý đến Key thuộc vị trí padding.

Một quy ước rõ ràng trong bài này:

- Boolean **True**: vị trí Key được phép tham gia attention.
- Boolean **False**: vị trí Key bị mask.

Nếu valid_tokens có shape \(B\times L_k\), có thể mở rộng thành \(B\times1\times1\times L_k\) để broadcast trên head và query.

Lưu ý API: Boolean mask của **torch.nn.functional.scaled_dot_product_attention** dùng True để chỉ phần tử **được phép** tham gia. Trong khi đó, **key_padding_mask** của **nn.MultiheadAttention** dùng True để chỉ vị trí **bị bỏ qua**. Hai quy ước ngược nhau; cần đọc tài liệu đúng API thay vì dùng chung một mask mà không đổi dấu.

### 8.3. Causal mask

Trong decoder tự hồi quy, vị trí \(i\) chỉ được nhìn vị trí \(j\le i\). Causal mask có dạng tam giác dưới:

\[
M_{ij}=
\begin{cases}
0,&j\le i\\
-\infty,&j>i.
\end{cases}
\]

Sau khi cộng mask vào score, các vị trí tương lai có score âm vô hạn nên trọng số softmax bằng 0.

~~~text
Allowed positions (1 = visible):
[[1, 0, 0, 0],
 [1, 1, 0, 0],
 [1, 1, 1, 0],
 [1, 1, 1, 1]]
~~~

### 8.4. Kết hợp padding và causal mask

Trong decoder có padding, cả hai điều kiện phải được thỏa mãn:

1. Key là token thật, không phải padding.
2. Key không nằm ở tương lai của Query.

Nếu boolean True nghĩa là được phép, mask kết hợp là phép AND giữa causal mask và key-valid mask. Ngoài ra, đầu ra ở vị trí Query padding thường được bỏ qua trong loss hoặc đặt về 0 sau attention.

Một hàng Query không được phép nhìn bất kỳ Key nào sẽ làm softmax trên toàn bộ \(-\infty\), tạo NaN. Vì vậy cần bảo đảm mỗi Query hợp lệ có ít nhất một Key hợp lệ được phép nhìn (trong causal self-attention, thường chính nó). Với Query padding, có thể cho phép một Key hợp lệ để tránh hàng rỗng rồi đặt đầu ra Query padding về 0.

### 8.5. Attention mask dạng số thực

Mask không nhất thiết chỉ là Boolean. Một additive mask dạng số thực có thể cộng trực tiếp vào logits:

\[
S_{\mathrm{masked}}=S+M.
\]

Giá trị 0 giữ score, giá trị \(-\infty\) loại score. Một số mô hình dùng bias tương đối theo vị trí thay vì chỉ mask cứng. Hãy kiểm tra dtype, shape và quy ước broadcast của mask.

## 9. Dropout trên attention weights

Sau softmax, có thể áp dropout lên attention weights để regularize:

\[
\tilde A=\mathrm{Dropout}(A),\qquad O=\tilde A V.
\]

Dropout thường chỉ bật khi huấn luyện. Sau dropout, tổng trọng số một hàng không nhất thiết còn bằng 1 vì một số phần tử đã bị đặt về 0 và các phần tử còn lại được scale theo quy tắc dropout.

Một lỗi thường gặp với API **scaled_dot_product_attention** là truyền **dropout_p** cố định khác 0 ngay cả khi model ở evaluation mode. Hàm này nhận xác suất dropout trực tiếp; caller cần truyền 0 khi đánh giá/inference.

Dropout trên attention weights khác dropout trên output projection hoặc residual stream. Transformer thường có thể dùng nhiều vị trí dropout khác nhau.

## 10. Triển khai scaled dot-product attention bằng PyTorch

### 10.1. Phiên bản trực tiếp

Đoạn mã sau dùng Q/K/V đã có shape [batch, heads, sequence, head_dim]. Boolean mask có quy ước True là được phép nhìn:

~~~python
import math
import torch
import torch.nn.functional as F

def scaled_dot_product_attention(
    q,
    k,
    v,
    allowed_mask=None,
    dropout_p=0.0,
    training=False,
):
    if q.ndim != 4 or k.ndim != 4 or v.ndim != 4:
        raise ValueError("q, k, v must have shape [B, H, L, D]")
    if q.shape[:2] != k.shape[:2] or k.shape[:2] != v.shape[:2]:
        raise ValueError("batch and head dimensions must match")
    if q.shape[-1] != k.shape[-1]:
        raise ValueError("query and key dimensions must match")
    if k.shape[-2] != v.shape[-2]:
        raise ValueError("key and value sequence lengths must match")

    d_k = q.shape[-1]
    scores = torch.matmul(q, k.transpose(-2, -1))
    scores = scores / math.sqrt(d_k)

    if allowed_mask is not None:
        if allowed_mask.dtype == torch.bool:
            scores = scores.masked_fill(~allowed_mask, float("-inf"))
        else:
            scores = scores + allowed_mask

    # Mỗi hàng query cần có ít nhất một key hợp lệ.
    weights = torch.softmax(scores, dim=-1)
    weights = F.dropout(
        weights,
        p=dropout_p,
        training=training,
    )
    output = torch.matmul(weights, v)
    return output, weights

B, H, L, D = 2, 4, 16, 32
q = torch.randn(B, H, L, D)
k = torch.randn(B, H, L, D)
v = torch.randn(B, H, L, D)

out, weights = scaled_dot_product_attention(q, k, v)
print(out.shape)      # [2, 4, 16, 32]
print(weights.shape)  # [2, 4, 16, 16]
~~~

Trong ứng dụng thật, cần kiểm tra mask không tạo hàng toàn False hoặc toàn \(-\infty\). Đoạn mã minh họa không tự suy ra quy ước mask từ API khác.

### 10.2. Tạo causal mask

~~~python
def make_causal_allowed_mask(length, device):
    # True ở tam giác dưới: query i được nhìn key j khi j <= i.
    return torch.ones(
        length, length, dtype=torch.bool, device=device
    ).tril()[None, None, :, :]

q = torch.randn(2, 4, 8, 32)
k = torch.randn(2, 4, 8, 32)
v = torch.randn(2, 4, 8, 32)
causal_mask = make_causal_allowed_mask(8, q.device)

out, weights = scaled_dot_product_attention(
    q, k, v, allowed_mask=causal_mask
)
~~~

Mask shape [1, 1, L, L] được broadcast cho mọi mẫu và head. Với causal self-attention, mỗi hàng có ít nhất một vị trí hợp lệ do đường chéo được giữ.

### 10.3. Padding mask

~~~python
def make_allowed_mask(valid_tokens):
    # valid_tokens: [B, L], True = token thật.
    # Kết quả: [B, 1, 1, L], chỉ mask theo chiều key.
    return valid_tokens[:, None, None, :]

valid_tokens = torch.tensor([
    [True, True, True, False, False],
    [True, True, True, True, False],
])
allowed_mask = make_allowed_mask(valid_tokens)
print(allowed_mask.shape)  # [2, 1, 1, 5]
~~~

Mask này ngăn các Query nhìn Key padding. Nếu cần bỏ đầu ra tại Query padding, phải áp dụng thêm query-valid mask ở output hoặc loại các vị trí đó khỏi loss.

### 10.4. Kết hợp causal và padding mask an toàn

Đoạn sau giả định mỗi chuỗi có ít nhất một token hợp lệ. Với Query padding, nó cho phép truy cập các Key hợp lệ để tránh hàng attention rỗng; đầu ra Query padding được đặt về 0 sau đó:

~~~python
def make_causal_padding_mask(valid_tokens):
    # valid_tokens: [B, L], True = token thật.
    batch_size, length = valid_tokens.shape
    if not valid_tokens.any(dim=-1).all():
        raise ValueError("Each sequence must contain a valid token")

    causal = torch.ones(
        length, length,
        dtype=torch.bool,
        device=valid_tokens.device,
    ).tril()[None, None, :, :]
    key_valid = valid_tokens[:, None, None, :]
    allowed = causal & key_valid

    # Query padding không được dùng ở output; cho phép nó nhìn key hợp lệ
    # để không tạo hàng softmax toàn False.
    query_is_padding = ~valid_tokens[:, None, :, None]
    allowed = torch.where(query_is_padding, key_valid, allowed)
    return allowed

valid_tokens = torch.tensor([
    [True, True, True, False, False],
    [False, False, True, True, True],
])
mask = make_causal_padding_mask(valid_tokens)
~~~

Sau attention, nhân output với valid_tokens.unsqueeze(-1) để đặt biểu diễn ở vị trí Query padding về 0. Trong các hệ thống production, cần kiểm tra lại chính sách padding, đặc biệt với left padding, cached decoding và mask có độ dài query/key khác nhau.

## 11. Xây dựng Multi-head Self-attention bằng PyTorch

### 11.1. Module minh họa

~~~python
import torch
from torch import nn
import torch.nn.functional as F

class MultiHeadSelfAttention(nn.Module):
    def __init__(self, d_model, num_heads, dropout=0.0):
        super().__init__()
        if d_model % num_heads != 0:
            raise ValueError("d_model must be divisible by num_heads")

        self.d_model = d_model
        self.num_heads = num_heads
        self.head_dim = d_model // num_heads
        self.dropout_p = dropout

        self.q_proj = nn.Linear(d_model, d_model)
        self.k_proj = nn.Linear(d_model, d_model)
        self.v_proj = nn.Linear(d_model, d_model)
        self.out_proj = nn.Linear(d_model, d_model)

    def _split_heads(self, x):
        batch_size, length, _ = x.shape
        x = x.view(
            batch_size, length,
            self.num_heads, self.head_dim
        )
        return x.transpose(1, 2)

    def forward(self, x, valid_tokens=None, causal=False):
        batch_size, length, _ = x.shape

        q = self._split_heads(self.q_proj(x))
        k = self._split_heads(self.k_proj(x))
        v = self._split_heads(self.v_proj(x))

        allowed_mask = None
        if valid_tokens is not None:
            if valid_tokens.shape != (batch_size, length):
                raise ValueError("valid_tokens must have shape [B, L]")
            if not valid_tokens.any(dim=-1).all():
                raise ValueError("Each sequence needs a valid token")
            allowed_mask = valid_tokens[:, None, None, :]

        if causal:
            causal_mask = torch.ones(
                length, length,
                dtype=torch.bool,
                device=x.device,
            ).tril()[None, None, :, :]
            if allowed_mask is None:
                allowed_mask = causal_mask
            else:
                combined = allowed_mask & causal_mask
                query_is_padding = ~valid_tokens[:, None, :, None]
                allowed_mask = torch.where(
                    query_is_padding, allowed_mask, combined
                )

        scores = torch.matmul(q, k.transpose(-2, -1))
        scores = scores / (self.head_dim ** 0.5)
        if allowed_mask is not None:
            scores = scores.masked_fill(~allowed_mask, float("-inf"))

        weights = torch.softmax(scores, dim=-1)
        weights = F.dropout(
            weights,
            p=self.dropout_p,
            training=self.training,
        )
        context = torch.matmul(weights, v)

        context = context.transpose(1, 2).contiguous()
        context = context.view(batch_size, length, self.d_model)
        output = self.out_proj(context)

        if valid_tokens is not None:
            output = output * valid_tokens.unsqueeze(-1).to(output.dtype)
        return output

attention = MultiHeadSelfAttention(
    d_model=128,
    num_heads=4,
    dropout=0.1,
)
x = torch.randn(2, 10, 128)
valid = torch.tensor([
    [True] * 10,
    [True] * 7 + [False] * 3,
])
y = attention(x, valid_tokens=valid, causal=False)
print(y.shape)  # [2, 10, 128]
~~~

Module này dùng cùng chiều \(d_k=d_v=d_{\mathrm{model}}/H\), tách các head bằng reshape/transpose, tính attention, gộp head rồi chiếu đầu ra. Nó minh họa cách tổ chức tensor; một implementation tối ưu có thể dùng fused projection, fused kernel và attention API của framework.

### 11.2. Vì sao cần contiguous sau transpose?

Transpose thường tạo tensor view với stride khác, không nhất thiết lưu dữ liệu liên tục trong bộ nhớ. Gọi contiguous trước view giúp đảm bảo bố trí phù hợp với thao tác reshape. Có thể dùng reshape trong một số trường hợp; PyTorch sẽ tạo bản sao khi cần, nhưng cần hiểu chi phí bộ nhớ.

### 11.3. Kiểm tra shape và gradient

~~~python
module = MultiHeadSelfAttention(
    d_model=64,
    num_heads=8,
    dropout=0.0,
)
x = torch.randn(3, 12, 64, requires_grad=True)
y = module(x)
assert y.shape == x.shape

loss = y.square().mean()
loss.backward()
assert x.grad is not None
assert torch.isfinite(x.grad).all()
print("forward/backward OK")
~~~

Đây là kiểm tra kỹ thuật cơ bản. Nó không chứng minh attention học được quan hệ hữu ích; cần huấn luyện trên dữ liệu, theo dõi loss/metric và so sánh baseline.

## 12. Dùng scaled_dot_product_attention tối ưu của PyTorch

PyTorch cung cấp **torch.nn.functional.scaled_dot_product_attention**, có thể chọn kernel phù hợp thiết bị và dtype, bao gồm các implementation tối ưu như FlashAttention khi điều kiện hỗ trợ đáp ứng.

### 12.1. Ví dụ self-attention

~~~python
import torch
import torch.nn.functional as F

B, H, L, D = 2, 8, 128, 64
q = torch.randn(B, H, L, D, device="cuda")
k = torch.randn(B, H, L, D, device="cuda")
v = torch.randn(B, H, L, D, device="cuda")

out = F.scaled_dot_product_attention(
    q, k, v,
    attn_mask=None,
    dropout_p=0.0,
    is_causal=True,
)
print(out.shape)  # [2, 8, 128, 64]
~~~

Ví dụ giả định môi trường có CUDA. Trên CPU có thể bỏ device cuda nếu phiên bản PyTorch hỗ trợ API tương ứng.

### 12.2. Dùng padding mask với SDPA

~~~python
valid_tokens = torch.tensor(
    [[True, True, True, False],
     [True, True, False, False]],
    device=q.device,
)
allowed_mask = valid_tokens[:, None, None, :]

out = F.scaled_dot_product_attention(
    q[:, :, :4],
    k[:, :, :4],
    v[:, :, :4],
    attn_mask=allowed_mask,
    dropout_p=0.0,
    is_causal=False,
)
~~~

Với Boolean mask của SDPA, True là vị trí được phép chú ý. Nếu cần đồng thời padding và causal, tạo mask kết hợp rõ ràng rồi truyền is_causal=False; không dựa vào hai cơ chế mask cùng lúc nếu API/phiên bản không hỗ trợ tổ hợp đó.

### 12.3. Dropout khi inference

scaled_dot_product_attention không tự đọc trạng thái model.training để tự đặt dropout về 0. Hãy truyền:

~~~python
dropout_p = self.dropout_p if self.training else 0.0
out = F.scaled_dot_product_attention(
    q, k, v,
    attn_mask=mask,
    dropout_p=dropout_p,
)
~~~

Đây là khác biệt thực hành quan trọng so với việc chỉ gọi model.eval() rồi kỳ vọng mọi hàm functional tự tắt dropout.

## 13. Attention trong một Transformer block

### 13.1. Vị trí của multi-head attention

Một Transformer encoder block thường gồm:

1. Multi-head self-attention.
2. Residual connection và LayerNorm.
3. Feed-forward network (FFN) áp dụng theo từng vị trí.
4. Residual connection và LayerNorm.

Một dạng post-norm:

\[
X'=\mathrm{LayerNorm}(X+\mathrm{MHA}(X)),
\qquad
Y=\mathrm{LayerNorm}(X'+\mathrm{FFN}(X')).
\]

Một số Transformer hiện đại dùng pre-norm:

\[
X'=X+\mathrm{MHA}(\mathrm{LayerNorm}(X)),
\qquad
Y=X'+\mathrm{FFN}(\mathrm{LayerNorm}(X')).
\]

Thứ tự normalization ảnh hưởng động lực tối ưu và ổn định khi tăng độ sâu. Bài này tập trung vào attention; không nên nhầm thay đổi pre/post-norm với thay đổi công thức QK/V.

### 13.2. Residual connection quanh attention

Output của multi-head attention có cùng chiều \(d_{\mathrm{model}}\) với đầu vào để có thể cộng residual. Attention cung cấp thông tin đã tổng hợp; residual giữ đường truyền biểu diễn ban đầu. LayerNorm giúp chuẩn hóa đặc trưng theo thiết kế block.

### 13.3. FFN bổ sung gì?

Attention trộn thông tin giữa các vị trí. FFN thường là hai phép chiếu tuyến tính có activation ở giữa, áp dụng độc lập tại từng vị trí:

\[
\mathrm{FFN}(x)=W_2\,\phi(W_1x+b_1)+b_2.
\]

Attention tạo tương tác theo chiều sequence; FFN biến đổi chiều feature của từng vị trí. Hai thành phần bổ sung cho nhau.

## 14. Độ phức tạp tính toán và bộ nhớ

### 14.1. Chi phí self-attention

Với sequence length \(L\), model dimension \(d\), phép tạo score \(QK^\top\) có chi phí xấp xỉ:

\[
O(L^2d).
\]

Phép nhân attention weights với V cũng có chi phí cùng bậc. Các phép chiếu Q/K/V/output có chi phí xấp xỉ \(O(Ld^2)\). Khi \(L\) lớn, thành phần attention theo cặp vị trí có thể chi phối.

Ma trận attention có \(H L^2\) phần tử cho mỗi mẫu nếu lưu đầy đủ theo head. Vì vậy bộ nhớ cho attention weights tăng bậc hai theo độ dài chuỗi.

### 14.2. Cross-attention

Với \(L_q\) query và \(L_k\) key, phần tính attention có chi phí:

\[
O(L_qL_kd).
\]

Nếu chuỗi nguồn rất dài, cross-attention vẫn tốn kém dù chuỗi query ngắn.

### 14.3. Ví dụ độ dài chuỗi

Nếu tăng sequence length từ 1.024 lên 2.048, số cặp vị trí \(L^2\) tăng gấp 4:

\[
\frac{2048^2}{1024^2}=4.
\]

Điều này giải thích tại sao tăng độ dài ngữ cảnh có thể làm bộ nhớ và thời gian attention tăng nhanh.

### 14.4. FlashAttention và tối ưu bộ nhớ

FlashAttention là cách tính attention chính xác (theo công thức attention chuẩn, sai khác số học do thứ tự tính có thể tồn tại) với chiến lược chia tile và giảm việc ghi/đọc ma trận attention trung gian từ bộ nhớ chậm. Nó cải thiện hiệu quả I/O và thường giảm memory footprint.

FlashAttention không làm biến mất bản chất quadratic của phép tính dense full attention theo độ dài chuỗi. Nó tối ưu cách thực hiện phép tính, không tự biến attention đầy đủ thành thuật toán tuyến tính theo \(L\).

### 14.5. Một số biến thể giảm chi phí

- **Local/window attention:** mỗi vị trí chỉ nhìn một cửa sổ lân cận; giảm số cặp tương tác.
- **Sparse attention:** chỉ tính một tập quan hệ thưa theo quy tắc.
- **Linear attention:** thay đổi phép biến đổi để tránh materialize ma trận \(L\times L\), thường dựa trên kernel/feature map và có trade-off xấp xỉ hoặc giả định riêng.
- **Multi-query attention (MQA):** nhiều query head dùng chung một nhóm Key/Value, giảm bộ nhớ KV cache.
- **Grouped-query attention (GQA):** nhóm query head chia sẻ các head Key/Value; là điểm cân bằng giữa MHA và MQA.

Các biến thể trên thay đổi chi phí và khả năng biểu diễn; khi so sánh phải ghi rõ biến thể, số query/KV head, context length và chất lượng thực nghiệm.

## 15. Những lưu ý về số học và độ ổn định

### 15.1. Softmax ổn định số học

Một cách tính softmax ổn định là trừ giá trị lớn nhất trong hàng trước khi lấy hàm mũ:

\[
\mathrm{softmax}(x_i)
=\frac{e^{x_i-m}}{\sum_j e^{x_j-m}},
\qquad m=\max_j x_j.
\]

Việc trừ cùng một hằng số không thay đổi kết quả softmax, nhưng giúp giảm nguy cơ overflow. PyTorch softmax đã triển khai các biện pháp ổn định số học phù hợp.

### 15.2. Mixed precision

Trong FP16/BF16, attention scores và softmax cần được tính cẩn thận. Kernel tối ưu có thể dùng tích lũy độ chính xác cao hơn tùy backend. Nếu tự viết attention, theo dõi:

- NaN/Inf trong score, weights và output.
- Mask có giá trị âm vô hạn đúng vị trí.
- Scale có áp dụng đúng một lần.
- Softmax chạy trên đúng chiều Key.
- Loss và gradient có hữu hạn hay không.

Không tự ép mọi tensor sang FP16 chỉ để giảm bộ nhớ nếu chưa kiểm tra ổn định và hiệu năng trên backend.

### 15.3. Hàng mask toàn bộ

Nếu mọi key của một query đều bị mask, softmax không có phân phối hợp lệ. Với logits toàn \(-\infty\), kết quả thường là NaN. Phải thiết kế mask sao cho query hợp lệ nhìn thấy ít nhất một key hợp lệ hoặc loại query đó khỏi phép tính/đầu ra một cách an toàn.

### 15.4. Sai chiều softmax

Attention weights cần chuẩn hóa theo các Key mà một Query có thể nhìn. Nếu dùng softmax(scores, dim=-2) thay vì dim=-1 trong layout [B,H,Lq,Lk], tổng có thể bằng 1 theo Query thay vì theo Key, làm thay đổi hoàn toàn ý nghĩa attention.

## 16. Cách đọc attention weights và giới hạn diễn giải

### 16.1. Bản đồ attention

Với một head, attention weights có thể hiển thị thành ma trận \(L_q\times L_k\). Hàng là Query, cột là Key. Giá trị lớn biểu thị Query đang gán trọng số cao cho Key tương ứng.

Trong causal self-attention, ma trận thường có dạng tam giác dưới. Trong encoder self-attention hai chiều, mọi vị trí có thể nhìn các vị trí khác nếu không có padding/structural mask.

### 16.2. Attention weights không phải lời giải thích đầy đủ

Attention weights cho biết cách một lớp attention trộn Value trong một head tại một layer. Nhưng dự đoán cuối còn phụ thuộc:

- Các phép chiếu Q/K/V và output projection.
- Nhiều head và nhiều layer.
- Residual stream, LayerNorm và FFN.
- Positional information và mask.
- Các tương tác phi tuyến ở phần sau.

Vì vậy, không nên coi một attention map riêng lẻ là bằng chứng nhân quả hoặc giải thích hoàn chỉnh cho dự đoán. Muốn giải thích mô hình, cần kết hợp phân tích ablation, attribution, counterfactual hoặc phương pháp kiểm chứng phù hợp.

### 16.3. Head redundancy

Một số head có thể học mẫu tương tự hoặc đóng góp ít. Pruning head có thể giảm chi phí trong một số trường hợp, nhưng cần đo lại chất lượng và latency thực tế; bỏ một head không nhất thiết giảm latency nếu kernel/shape không tận dụng được thay đổi.

## 17. Lỗi thường gặp khi triển khai

| Lỗi | Hậu quả | Cách kiểm tra |
|---|---|---|
| Quên chia cho \(\sqrt{d_k}\) | Logits có thể quá lớn, softmax nhọn | Kiểm tra scale đúng một lần |
| Transpose sai Key | Ma trận score sai shape hoặc tính sai trục | Ghi shape Q/K trước phép nhân ma trận |
| Softmax sai chiều | Trọng số chuẩn hóa theo Query thay vì Key | Kiểm tra tổng mỗi hàng bằng 1 trước dropout |
| Nhầm Boolean mask | Vị trí padding được chú ý hoặc token hợp lệ bị loại | Ghi rõ True = allowed hay blocked theo API |
| Không dùng causal mask cho decoder tự hồi quy | Rò rỉ token tương lai khi train | Kiểm tra ma trận mask tam giác dưới |
| Có query row bị mask toàn bộ | Softmax tạo NaN | Kiểm tra số key hợp lệ mỗi hàng |
| Dropout vẫn bật lúc inference | Kết quả dự đoán ngẫu nhiên | Truyền dropout_p=0 khi eval cho SDPA |
| Quên transpose/reshape head | Sai thứ tự chiều hoặc trộn head | In shape trước/sau split và merge |
| Dùng view trên tensor không contiguous | Lỗi runtime hoặc reshape sai giả định | Dùng contiguous hoặc reshape đúng chỗ |
| Không mask padding ở loss/output | Padding làm nhiễu biểu diễn và metric | Mask query positions và loss |
| Nhầm attention score với xác suất đúng | Diễn giải sai confidence | Phân biệt score ranking, weight và calibration |
| Cho rằng nhiều head luôn tốt hơn | Tăng chi phí mà không chắc tăng chất lượng | Ablation số head với cùng ngân sách |

## 18. Bài tập thực hành và lời giải tự đối chiếu

Các bài tập dưới đây dùng dữ kiện giả định độc lập. Hãy tự làm trước khi xem lời giải.

### Bài 1 — Tính scaled dot-product attention

Cho \(q=[1,0]\), \(k_1=[1,0]\), \(k_2=[0,1]\), \(v_1=[2,0]\), \(v_2=[0,4]\). Tính score sau scale, hai trọng số softmax và output gần đúng.

### Bài 2 — Shape của attention

Một batch có \(B=4\), \(H=8\), \(L_q=20\), \(L_k=30\), \(d_k=64\), \(d_v=32\). Nêu shape của Q, K, V, scores, attention weights và output.

### Bài 3 — Lý do scale

Giải thích vì sao phương sai của tích vô hướng có thể tăng theo \(d_k\) và điều gì có thể xảy ra với softmax khi logits quá lớn. Vì sao scale dùng \(\sqrt{d_k}\)?

### Bài 4 — Causal mask

Viết ma trận Boolean cho chuỗi độ dài 3 theo quy ước True = allowed. Query ở vị trí 1 được nhìn những key nào nếu đánh chỉ số từ 0?

### Bài 5 — Padding mask

Một batch có valid mask [True, True, False, False]. Vị trí nào được phép làm Key? Nếu chỉ mask Key mà không mask Query, đầu ra tại vị trí padding có tự động bằng 0 không?

### Bài 6 — Multi-head dimensions

Với \(d_{\mathrm{model}}=768\) và \(H=12\), mỗi head có chiều bao nhiêu nếu dùng cấu hình chuẩn \(d_k=d_v=d_{\mathrm{model}}/H\)? Sau khi nối 12 head, chiều cuối là bao nhiêu?

### Bài 7 — Self hay cross attention?

Trong encoder-decoder Transformer, decoder dùng Query từ hidden states của nó và Key/Value từ encoder output. Đây là loại attention nào? Nêu shape score nếu decoder length là 10 và encoder length là 25.

### Bài 8 — Độ phức tạp

Nếu sequence length tăng từ 512 lên 2.048, số phần tử trong ma trận attention dense tăng bao nhiêu lần? Giải thích hệ quả đối với bộ nhớ.

### Bài 9 — Debug mask và dropout

Một mô hình sinh văn bản cho kết quả NaN khi một số mẫu có nhiều padding; inference vẫn thay đổi qua các lần chạy dù đã gọi model.eval(). Nêu hai nguyên nhân có thể và cách kiểm tra.

### Lời giải tự đối chiếu

**Bài 1.** Score thô là [1, 0]; với \(d_k=2\), score scale là [0,7071, 0]. Softmax xấp xỉ [0,670, 0,330]. Output xấp xỉ \(0,670[2,0]+0,330[0,4]=[1,340,1,320]\).

**Bài 2.** Q [4,8,20,64]; K [4,8,30,64]; V [4,8,30,32]; scores và weights [4,8,20,30]; output [4,8,20,32].

**Bài 3.** Tích vô hướng là tổng \(d_k\) tích thành phần. Với giả định các tích có trung bình 0, phương sai gần 1 và tương đối độc lập, phương sai tổng tăng xấp xỉ \(d_k\). Logits lớn làm softmax nhọn và gradient có thể nhỏ; chia \(\sqrt{d_k}\) giữ độ lệch chuẩn ở thang ổn định hơn.

**Bài 4.** Ma trận:

~~~text
[[True, False, False],
 [True, True,  False],
 [True, True,  True ]]
~~~

Query vị trí 1 được nhìn key 0 và key 1.

**Bài 5.** Chỉ vị trí 0 và 1 được dùng làm Key. Nếu chỉ mask Key, Query ở vị trí padding vẫn có thể tổng hợp Value từ các Key hợp lệ; output không tự động bằng 0. Cần mask Query/output hoặc bỏ vị trí đó khỏi loss.

**Bài 6.** Mỗi head có chiều \(768/12=64\). Nối 12 head tạo chiều \(12\times64=768\), sau đó qua output projection.

**Bài 7.** Đây là cross-attention. Score có shape [B, H, 10, 25] trước khi xét các chiều batch/head cụ thể.

**Bài 8.** Tỷ lệ tăng là \((2048/512)^2=4^2=16\) lần. Ma trận attention dense có số phần tử tăng 16 lần cho mỗi head và mỗi mẫu; lưu weights có thể làm bộ nhớ tăng mạnh.

**Bài 9.** NaN có thể do một hàng Query bị mask toàn bộ (mọi Key đều padding hoặc causal/padding mask kết hợp sai); kiểm tra số Key hợp lệ ở từng hàng và quy ước True/False. Inference thay đổi có thể do dropout_p của hàm SDPA vẫn khác 0 dù model.eval(); truyền 0 khi evaluation. Cũng kiểm tra các nguồn ngẫu nhiên khác nếu kết quả vẫn biến động.

## 19. Checklist khi triển khai attention

- [ ] Đã xác định rõ self-attention hay cross-attention.
- [ ] Q/K có cùng chiều \(d_k\); K/V có cùng số vị trí nguồn.
- [ ] Đã chia logits cho \(\sqrt{d_k}\) đúng một lần.
- [ ] Softmax chạy theo chiều Key.
- [ ] Shape của Q, K, V, scores và output được kiểm tra.
- [ ] Multi-head split/merge giữ đúng thứ tự batch, head, sequence và feature.
- [ ] Boolean mask có quy ước allowed/blocked rõ ràng theo API.
- [ ] Padding mask ngăn Key padding tham gia attention.
- [ ] Causal mask ngăn Query nhìn token tương lai khi sinh tự hồi quy.
- [ ] Không có hàng Query hợp lệ bị mask toàn bộ.
- [ ] Query padding được loại khỏi loss hoặc output theo policy.
- [ ] Dropout trên attention weights chỉ bật khi huấn luyện.
- [ ] Mixed precision không tạo NaN/Inf; softmax và mask ổn định.
- [ ] Đã đo bộ nhớ, latency và throughput theo sequence length thực tế.
- [ ] Không diễn giải attention weights đơn lẻ như lời giải thích nhân quả đầy đủ.

**Ghi nhớ:** Scaled dot-product attention tạo score bằng \(QK^\top/\sqrt{d_k}\), chuẩn hóa theo chiều Key bằng softmax rồi dùng trọng số để tổng hợp Value. Multi-head attention thực hiện nhiều phép chiếu Q/K/V song song, nối các head và chiếu về \(d_{\mathrm{model}}\). Self-attention truy xuất trong cùng chuỗi; cross-attention truy xuất từ một chuỗi nguồn khác. Padding mask loại Key không hợp lệ, causal mask ngăn nhìn tương lai; quy ước Boolean mask phụ thuộc API và hàng bị mask toàn bộ có thể tạo NaN. Khi triển khai, phải kiểm tra shape, scale, chiều softmax, mask, dropout và chi phí \(O(L^2d)\) của dense self-attention. Attention là cơ chế tổng hợp thông tin mạnh, nhưng chất lượng cần được xác nhận bằng **thực nghiệm, ablation và metric trên dữ liệu phù hợp**.
