# Trực giác attention và phép tính query, key, value

## 1. Vì sao mô hình cần attention?

Một câu văn có thể chứa đại từ cần tham chiếu đến từ xuất hiện trước đó. Một ảnh có thể chứa nhiều vùng mà ý nghĩa của một vùng phụ thuộc vào các vùng khác. Một chuỗi thời gian có thể cần kết hợp thông tin từ những thời điểm cách xa nhau. Nếu mỗi vị trí chỉ xử lý một cửa sổ cố định, mô hình có thể khó chọn đúng ngữ cảnh cần thiết cho từng đầu vào.

**Attention** là cơ chế cho phép một biểu diễn tại vị trí đang xét chọn lọc và tổng hợp thông tin từ những vị trí khác. Mức độ chú ý được tính từ độ tương thích giữa các vector **query** và **key**; các trọng số đó được dùng để trộn những vector **value**.

Trong chương **Attention và Transformer** của module **AI_DEEP_LEARNING**, ba phép chiếu query, key, value (Q, K, V) là nền tảng để hiểu self-attention, cross-attention và multi-head attention. Đây là các thành phần được dùng trong nhiều kiến trúc xử lý ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị.

> **Trực giác cốt lõi:** Query biểu diễn điều vị trí hiện tại đang tìm; key biểu diễn đặc điểm dùng để so khớp; value mang thông tin sẽ được tổng hợp. Mô hình học các phép chiếu Q/K/V từ dữ liệu, vì vậy đây không phải ba nhãn được gán thủ công cho từng token.

### 1.1. Ví dụ gần gũi

Hãy tưởng tượng một thư viện:

- Người đọc đưa ra câu hỏi: đó là **query**.
- Thẻ mục lục mô tả nội dung mỗi cuốn sách: đó là **key**.
- Nội dung cuốn sách được lấy ra để trả lời: đó là **value**.

Người đọc so sánh câu hỏi với các thẻ mục lục, phân bổ mức ưu tiên cho những cuốn phù hợp, rồi kết hợp nội dung từ các cuốn đã chọn.

Trong mạng nơ-ron, phép so khớp là phép tính số học giữa vector query và key. Trọng số attention được chuẩn hóa bằng softmax, sau đó nhân với các vector value. Mỗi query có thể tạo ra một phân phối trọng số khác nhau.

### 1.2. Attention giải quyết điều gì?

| Tình huống | Điều attention cho phép |
| --- | --- |
| Văn bản | Một token kết hợp thông tin từ token trước đó hoặc các token liên quan |
| Ảnh | Một patch kết hợp thông tin từ vùng ảnh khác |
| Âm thanh | Một frame tổng hợp ngữ cảnh từ những frame có liên quan |
| Chuỗi thời gian | Một thời điểm truy cập các mốc lịch sử cần thiết |
| Đồ thị | Một nút tổng hợp thông tin từ các nút lân cận được phép kết nối |

Attention không tự biết vị trí, thứ tự, quan hệ nhân quả hoặc ý nghĩa của token. Những thông tin đó phải đến từ positional encoding, cấu trúc dữ liệu, mask, mục tiêu học và các tầng khác của kiến trúc.

## 2. Query, key và value được tạo như thế nào?

### 2.1. Biểu diễn đầu vào

Giả sử một chuỗi có \(N\) token, mỗi token được biểu diễn bởi vector chiều \(D\). Với batch size \(B\), tensor đầu vào:

\[
X\in\mathbb R^{B\times N\times D}.
\]

Mỗi hàng \(x_i\in\mathbb R^D\) là biểu diễn của token ở vị trí \(i\). Trong Transformer, biểu diễn này thường đã chứa thông tin embedding và vị trí từ các bước trước.

Attention tạo ba biểu diễn mới bằng các phép chiếu tuyến tính:

\[
\boxed{
Q=XW_Q,\qquad K=XW_K,\qquad V=XW_V.
}
\]

Trong trường hợp self-attention, cả ba phép chiếu dùng cùng chuỗi đầu vào \(X\), nhưng có ma trận trọng số riêng:

- \(W_Q\): biến biểu diễn thành query.
- \(W_K\): biến biểu diễn thành key.
- \(W_V\): biến biểu diễn thành value.

Các ma trận này được học thông qua lan truyền ngược cùng phần còn lại của mô hình.

### 2.2. Kích thước tensor

Với một head attention:

\[
W_Q\in\mathbb R^{D\times d_k},\quad
W_K\in\mathbb R^{D\times d_k},\quad
W_V\in\mathbb R^{D\times d_v}.
\]

Khi đó:

\[
Q,K\in\mathbb R^{B\times N\times d_k},
\qquad
V\in\mathbb R^{B\times N\times d_v}.
\]

Trong attention tổng quát có thể dùng \(d_k\ne d_v\). Với multi-head attention thông dụng, các head thường có \(d_k=d_v=D/h\), trong đó \(h\) là số head.

### 2.3. Tại sao không dùng trực tiếp X?

Nếu dùng cùng vector đầu vào cho mọi vai trò, mô hình bị hạn chế trong cách xác định mức liên quan và nội dung cần truyền. Ba phép chiếu riêng cho phép học:

- Không gian đặc trưng dùng để đặt câu hỏi.
- Không gian đặc trưng dùng để xác định một vị trí có phù hợp với câu hỏi hay không.
- Không gian thông tin được truyền đến vị trí nhận.

Q/K được tối ưu để tạo ra điểm tương thích hữu ích; V được tối ưu để mang nội dung cần tổng hợp. Không nhất thiết mỗi chiều của Q/K/V có thể diễn giải thành một khái niệm con người hiểu được.

### 2.4. Một query so khớp với nhiều key

Với query \(q_i\), mô hình tính điểm tương thích với key ở từng vị trí \(j\):

\[
s_{ij}=q_i^\top k_j.
\]

Điểm càng lớn thì vị trí \(j\) càng được ưu tiên tương đối đối với query \(i\), trước khi chuẩn hóa. Một query có thể ưu tiên token gần nó, token xa nó, hoặc phân phối chú ý trên nhiều vị trí.

Điểm tương thích không phải xác suất. Nó có thể âm, dương hoặc rất lớn; softmax ở bước tiếp theo mới biến các điểm thành trọng số không âm có tổng bằng 1 trên các key hợp lệ.

## 3. Scaled dot-product attention

### 3.1. Tính ma trận điểm tương thích

Với \(N_q\) query và \(N_k\) key:

\[
Q\in\mathbb R^{B\times N_q\times d_k},
\qquad
K\in\mathbb R^{B\times N_k\times d_k}.
\]

Điểm tương thích cho mọi cặp query-key:

\[
\boxed{S=QK^\top\in\mathbb R^{B\times N_q\times N_k}.}
\]

Phần tử \(S_{ij}\) đo mức tương thích giữa query ở vị trí \(i\) và key ở vị trí \(j\). Với mỗi query, ta có một hàng gồm \(N_k\) điểm.

### 3.2. Vì sao cần chia cho căn bậc hai của chiều key?

Scaled dot-product attention dùng:

\[
\boxed{S_{\mathrm{scaled}}=\frac{QK^\top}{\sqrt{d_k}}.}
\]

Nếu các thành phần của query và key có trung bình gần 0, phương sai cỡ 1 và tương đối độc lập, tổng tích vô hướng gồm \(d_k\) thành phần có phương sai tăng theo \(d_k\). Khi \(d_k\) lớn, điểm tương thích có thể có trị tuyệt đối lớn; softmax dễ rơi vào vùng bão hòa, khiến gradient nhỏ và việc học kém ổn định.

Chia cho \(\sqrt{d_k}\) giúp giữ thang điểm ở mức phù hợp hơn khi chiều vector tăng. Đây là lý do chuẩn hóa trong công thức attention gốc; nó không phải thao tác chuẩn hóa từng query thành vector đơn vị.

### 3.3. Softmax tạo trọng số attention

Với từng query \(i\), softmax được tính trên chiều key:

\[
\boxed{
\alpha_{ij}
=\frac{\exp(s_{ij}/\sqrt{d_k})}
{\sum_{t=1}^{N_k}\exp(s_{it}/\sqrt{d_k})}.
}
\]

Các trọng số thỏa:

\[
\alpha_{ij}\ge0,\qquad
\sum_{j=1}^{N_k}\alpha_{ij}=1.
\]

Mỗi hàng của ma trận attention là một phân phối trọng số trên các vị trí key hợp lệ. Hai query khác nhau có thể tạo hai phân phối khác nhau dù cùng nhìn vào một tập key/value.

### 3.4. Tổng hợp value

Đầu ra tại query \(i\) là tổng có trọng số của các value:

\[
\boxed{o_i=\sum_{j=1}^{N_k}\alpha_{ij}v_j.}
\]

Viết dạng ma trận:

\[
\boxed{
\operatorname{Attention}(Q,K,V)
=\operatorname{softmax}\left(
\frac{QK^\top}{\sqrt{d_k}}
\right)V.
}
\]

Kết quả có shape:

\[
O\in\mathbb R^{B\times N_q\times d_v}.
\]

Kích thước đầu ra theo số query, không phải số key. Mỗi query nhận một vector tổng hợp value.

### 3.5. Quy trình tính toán

```mermaid
flowchart TD
    A["Query Q"] --> C["Q × Kᵀ"]
    B["Key K"] --> C
    C --> D["Chia √d_k"]
    D --> E["Cộng mask nếu có"]
    E --> F["Softmax theo chiều key"]
    G["Value V"] --> H["Attention weights × V"]
    F --> H
    H --> I["Output O"]
```

Thứ tự rất quan trọng: tính điểm tương thích, scale, áp dụng mask, softmax theo key, rồi mới nhân với V. Nếu softmax nhầm chiều query hoặc nhân nhầm thứ tự tensor, mô hình vẫn có thể chạy nhưng ý nghĩa phép tính đã sai.

## 4. Ví dụ tính tay Q, K, V và attention

### 4.1. Hai vị trí để lựa chọn

Xét một query \(q\) và hai key:

\[
q=\begin{bmatrix}\sqrt2&0\end{bmatrix},\quad
k_1=\begin{bmatrix}1&0\end{bmatrix},\quad
k_2=\begin{bmatrix}0&1\end{bmatrix}.
\]

Chiều key \(d_k=2\). Điểm tương thích trước scale:

\[
qk_1^\top=\sqrt2,\qquad qk_2^\top=0.
\]

Sau khi chia \(\sqrt2\):

\[
s_1=1,\qquad s_2=0.
\]

Softmax:

\[
\alpha_1=\frac{e^1}{e^1+e^0}\approx0{,}731,
\qquad
\alpha_2=\frac{e^0}{e^1+e^0}\approx0{,}269.
\]

Giả sử hai value:

\[
v_1=\begin{bmatrix}10&0\end{bmatrix},\qquad
v_2=\begin{bmatrix}0&20\end{bmatrix}.
\]

Đầu ra:

\[
\begin{aligned}
o&=0{,}731v_1+0{,}269v_2\\
&=\begin{bmatrix}7{,}31&5{,}38\end{bmatrix}.
\end{aligned}
\]

Query tương thích với key thứ nhất hơn, nên value thứ nhất đóng góp nhiều hơn. Tuy vậy, value thứ hai vẫn đóng góp một phần vào vector đầu ra.

### 4.2. Thay query thì trọng số thay đổi

Nếu query mới gần với \(k_2\) hơn, softmax sẽ phân bổ trọng số lớn hơn cho value \(v_2\). Như vậy, attention là phép tổng hợp **phụ thuộc nội dung**: cùng một tập K/V nhưng query khác có thể tạo đầu ra khác.

### 4.3. Ba điều cần quan sát

1. Q và K quyết định **vị trí nào được chú ý**.
2. Softmax quyết định **mức đóng góp tương đối** của từng vị trí.
3. V quyết định **nội dung nào được truyền** từ vị trí đó.

Hai vị trí có trọng số attention giống nhau nhưng value khác nhau vẫn có thể tạo đầu ra khác. Ngược lại, một vị trí có trọng số cao nhưng value gần 0 trong các chiều liên quan có thể đóng góp ít vào kết quả cuối.

## 5. Self-attention và cross-attention

### 5.1. Self-attention

Trong self-attention, Q, K và V được tạo từ cùng một chuỗi đầu vào:

\[
Q=XW_Q,\qquad K=XW_K,\qquad V=XW_V.
\]

Mỗi token có thể truy cập biểu diễn của những token khác trong cùng chuỗi, tùy mask. Ví dụ trong câu “Con mèo nằm trên ghế vì nó mệt”, biểu diễn của “nó” có thể kết hợp thông tin từ “con mèo” để xử lý tham chiếu.

Self-attention không tự bảo đảm mô hình giải đúng tham chiếu; nó chỉ cung cấp cơ chế kết hợp thông tin để quá trình học có thể tìm ra quan hệ hữu ích.

### 5.2. Cross-attention

Trong cross-attention, query đến từ một chuỗi, còn key và value đến từ một chuỗi khác:

\[
Q=X_qW_Q,\qquad
K=X_{kv}W_K,\qquad
V=X_{kv}W_V.
\]

Ví dụ encoder-decoder:

- Encoder biến câu nguồn thành memory \(X_{kv}\).
- Decoder tạo query từ trạng thái hiện tại \(X_q\).
- Cross-attention chọn thông tin trong memory để hỗ trợ sinh token tiếp theo.

Shapes:

\[
Q\in\mathbb R^{B\times N_q\times d_k},\quad
K\in\mathbb R^{B\times N_k\times d_k},\quad
V\in\mathbb R^{B\times N_k\times d_v}.
\]

Đầu ra có \(N_q\) vị trí. \(N_q\) có thể khác \(N_k\), vì số query và số vị trí memory không cần bằng nhau.

### 5.3. So sánh

| Đặc điểm | Self-attention | Cross-attention |
| --- | --- | --- |
| Query lấy từ | Chuỗi X | Chuỗi/biểu diễn thứ nhất |
| Key và value lấy từ | Cùng chuỗi X | Chuỗi/biểu diễn thứ hai |
| Mục đích | Trộn thông tin trong một tập biểu diễn | Truy xuất thông tin từ memory/nguồn khác |
| Ví dụ | Token trong câu nhìn các token khác | Decoder nhìn đầu ra encoder |
| Số query và key | Thường cùng N | Có thể khác \(N_q,N_k\) |

Trong mô hình đa phương thức, cross-attention có thể dùng văn bản làm query để truy cập feature ảnh, hoặc dùng feature ảnh làm query để truy cập biểu diễn âm thanh. Cần xác định rõ modality nào sinh Q và modality nào sinh K/V.

## 6. Multi-head attention

### 6.1. Vì sao cần nhiều head?

Một head attention học một cách chiếu Q/K/V và một kiểu phân phối chú ý. Nhiều head cho phép mô hình đồng thời học nhiều phép kết hợp thông tin trong các không gian con khác nhau.

Ví dụ, trong một câu, các head có thể học những kiểu liên hệ khác nhau như quan hệ cú pháp, tham chiếu đại từ hoặc phụ thuộc xa. Đây là trực giác, không phải cam kết rằng mỗi head luôn tương ứng một chức năng ngôn ngữ riêng, ổn định và dễ diễn giải.

### 6.2. Công thức multi-head

Với \(h\) head:

\[
\operatorname{head}_i
=\operatorname{Attention}
(QW_i^Q,KW_i^K,VW_i^V).
\]

Ghép các đầu ra:

\[
\boxed{
\operatorname{MHA}(Q,K,V)
=\operatorname{Concat}(\operatorname{head}_1,\ldots,
\operatorname{head}_h)W^O.
}
\]

Ma trận \(W^O\) trộn thông tin giữa các head sau khi ghép.

### 6.3. Kích thước điển hình

Giả sử model dimension \(D=512\), số head \(h=8\):

\[
d_k=d_v=D/h=512/8=\boxed{64}.
\]

Với đầu vào \([B,N,512]\), sau khi chiếu và tách head:

\[
Q,K,V\in\mathbb R^{B\times8\times N\times64}.
\]

Mỗi head tạo output \([B,8,N,64]\). Ghép các head trở lại:

\[
[B,N,8\times64]=[B,N,512].
\]

Kích thước model dimension được giữ nguyên trước khi qua output projection \(W^O\).

### 6.4. Head không nhất thiết có cùng trọng số

Mỗi head có các phép chiếu riêng. Do đó, cùng một token có thể có Q/K/V khác nhau trong từng head. Việc chia thành nhiều head không chỉ là chia vector thành các đoạn cố định rồi áp dụng cùng một phép tính; các phép chiếu học được quyết định không gian con mà mỗi head sử dụng.

### 6.5. Có phải càng nhiều head càng tốt?

Không. Nếu giữ \(D\) cố định, tăng số head làm chiều mỗi head nhỏ hơn. Quá nhiều head có thể tạo head ít hữu ích, tăng overhead hoặc khó tối ưu; quá ít head có thể hạn chế các kiểu tương tác song song. Cần đánh giá theo dữ liệu, kích thước mô hình và ngân sách tính toán.

## 7. Masking: giới hạn những vị trí được chú ý

### 7.1. Padding mask

Batch thường chứa chuỗi có độ dài khác nhau. Để ghép thành tensor chữ nhật, các vị trí thiếu được padding. Padding mask ngăn query sử dụng những vị trí padding làm key/value.

Nếu `key_padding_mask[b,j] = True` biểu thị vị trí \(j\) là padding, điểm tương thích được đặt thành \(-\infty\) trước softmax:

\[
S_{b,i,j}=
\begin{cases}
-\infty,&\text{nếu key }j\text{ là padding},\\
S_{b,i,j},&\text{nếu key }j\text{ hợp lệ}.
\end{cases}
\]

Sau softmax, trọng số ở vị trí padding bằng 0. Trong self-attention, đầu ra tại các query padding cũng thường được bỏ qua hoặc mask ở các bước tiếp theo.

### 7.2. Causal mask

Trong sinh chuỗi tự hồi quy, vị trí \(i\) chỉ được nhìn vị trí \(j\le i\), không được nhìn token tương lai \(j>i\). Causal mask chặn phần tam giác phía trên của ma trận điểm:

\[
M_{ij}=
\begin{cases}
-\infty,&j>i,\\
0,&j\le i.
\end{cases}
\]

Ví dụ với 4 token, các vị trí được phép nhìn:

```text
Query 1:  K  X  X  X
Query 2:  K  K  X  X
Query 3:  K  K  K  X
Query 4:  K  K  K  K

K = được phép chú ý
X = bị mask
```

Vị trí đầu chỉ nhìn chính nó; vị trí cuối có thể nhìn toàn bộ token trước đó và chính nó.

### 7.3. Attention mask tổng quát

Mask có thể được cộng vào score trước softmax. Với mask cộng:

- Giá trị 0: không thay đổi score.
- Giá trị \(-\infty\): loại vị trí khỏi softmax.
- Bias hữu hạn: tăng hoặc giảm mức ưu tiên tương đối.

Quy ước mask boolean phụ thuộc API. Trong ví dụ code tự viết ở bài này, `True` nghĩa là **chặn**; một số API khác có thể dùng quy ước ngược. Phải đọc đúng hợp đồng của hàm đang sử dụng.

### 7.4. Không được mask toàn bộ key của một query

Nếu một hàng score đều là \(-\infty\), softmax không có phân phối hợp lệ và có thể tạo NaN. Mỗi query được tính phải còn ít nhất một key hợp lệ. Khi xử lý padding và causal mask đồng thời, đặc biệt chú ý chuỗi rỗng, left padding và query padding.

## 8. Attention và thông tin vị trí

### 8.1. Attention thuần không biết thứ tự

Nếu hoán vị đồng thời các token và Q/K/V tương ứng, self-attention không có thông tin vị trí vẫn hoán vị đầu ra theo cùng cách. Cơ chế này không tự biết “từ đứng trước”, “patch nằm bên trái” hay “thời điểm xảy ra trước”.

Để xử lý thứ tự và cấu trúc, Transformer thường kết hợp:

- Positional embeddings tuyệt đối.
- Relative position bias.
- Rotary position embeddings hoặc biến thể mã hóa vị trí khác.
- Mask theo causal order, window hoặc topology.

Với ảnh, vị trí có thể là tọa độ patch hàng/cột; với chuỗi thời gian, có thể gồm thứ tự, timestamp hoặc khoảng cách thời gian.

### 8.2. Vị trí và nội dung có vai trò khác nhau

Query-key score phản ánh độ tương thích trong không gian đã học. Positional encoding hoặc relative bias giúp score/biểu diễn chứa thông tin vị trí. Nếu bỏ thông tin vị trí trong một bài toán mà thứ tự quan trọng, mô hình có thể khó phân biệt các cấu trúc chỉ khác vị trí.

Không phải mọi tác vụ đều cần cùng loại positional encoding. Ví dụ, graph attention có thể dùng đặc trưng cạnh, khoảng cách hoặc cấu trúc neighborhood thay cho vị trí trên một lưới đều.

## 9. Cài đặt scaled dot-product attention bằng PyTorch

### 9.1. Hàm attention cho tensor nhiều head

Quy ước tensor:

- Q: \([B,h,N_q,d_k]\).
- K: \([B,h,N_k,d_k]\).
- V: \([B,h,N_k,d_v]\).
- Mask boolean: broadcast được tới \([B,h,N_q,N_k]\), True nghĩa là chặn.

```python
import math
import torch


def scaled_dot_product_attention(q, k, v, mask=None):
    if q.shape[-1] != k.shape[-1]:
        raise ValueError("Q và K phải cùng key dimension")
    if k.shape[-2] != v.shape[-2]:
        raise ValueError("K và V phải có cùng số key positions")

    scores = torch.matmul(q, k.transpose(-2, -1))
    scores = scores / math.sqrt(q.shape[-1])
    if not torch.isfinite(scores).all():
        raise ValueError("Q/K tạo score NaN hoặc Inf")

    if mask is not None:
        mask = mask.to(device=scores.device, dtype=torch.bool)
        # True nghĩa là bị chặn. Không cho phép một query
        # không còn bất kỳ key hợp lệ nào.
        if mask.all(dim=-1).any():
            raise ValueError("Mỗi query phải có ít nhất một key hợp lệ")
        scores = scores.masked_fill(mask, float("-inf"))

    weights = torch.softmax(scores, dim=-1)
    output = torch.matmul(weights, v)
    return output, weights


q = torch.randn(2, 4, 5, 32)  # [B, heads, Nq, dk]
k = torch.randn(2, 4, 7, 32)  # [B, heads, Nk, dk]
v = torch.randn(2, 4, 7, 16)  # [B, heads, Nk, dv]

output, weights = scaled_dot_product_attention(q, k, v)
print(output.shape)  # [2, 4, 5, 16]
print(weights.shape) # [2, 4, 5, 7]
```

Hàm kiểm tra mask có broadcast phù hợp trong phép tính hay không; nếu mask có shape không hợp lệ, PyTorch sẽ báo lỗi ở phép masked_fill. Hàm không áp dụng dropout. Trong huấn luyện, có thể dùng dropout trên attention weights; khi đánh giá, dropout phải tắt.

### 9.2. Tạo causal mask

```python
import torch

def make_causal_mask(length, device):
    # True ở vị trí tương lai cần chặn.
    return torch.triu(
        torch.ones(length, length, dtype=torch.bool, device=device),
        diagonal=1,
    )


length = 4
mask = make_causal_mask(length, device="cpu")
print(mask.int())
# tensor([[0, 1, 1, 1],
#         [0, 0, 1, 1],
#         [0, 0, 0, 1],
#         [0, 0, 0, 0]], dtype=torch.int32)
```

Mask này broadcast được tới batch và head nếu dùng trong hàm ở mục 9.1. Khi kết hợp padding mask, cần hợp nhất hai mask theo quy ước True nghĩa là bị chặn.

### 9.3. Multi-head self-attention tối giản

```python
import math
import torch
import torch.nn as nn


class MultiHeadSelfAttention(nn.Module):
    def __init__(self, dim, num_heads, dropout=0.0):
        super().__init__()
        if dim % num_heads != 0:
            raise ValueError("dim phải chia hết cho num_heads")

        self.dim = dim
        self.num_heads = num_heads
        self.head_dim = dim // num_heads
        self.qkv = nn.Linear(dim, 3 * dim)
        self.attn_dropout = nn.Dropout(dropout)
        self.out_proj = nn.Linear(dim, dim)

    def forward(self, x, key_padding_mask=None, causal=False):
        # x: [B, N, D]
        batch, length, dim = x.shape
        qkv = self.qkv(x)
        qkv = qkv.reshape(
            batch, length, 3, self.num_heads, self.head_dim
        )
        qkv = qkv.permute(2, 0, 3, 1, 4)
        q, k, v = qkv.unbind(0)
        # q, k, v: [B, heads, N, head_dim]

        scores = torch.matmul(q, k.transpose(-2, -1))
        scores = scores / math.sqrt(self.head_dim)
        if not torch.isfinite(scores).all():
            raise ValueError("Q/K tạo score NaN hoặc Inf")

        if key_padding_mask is not None:
            # True nghĩa là vị trí key là padding.
            key_padding_mask = key_padding_mask.to(
                device=x.device, dtype=torch.bool
            )
            if key_padding_mask.shape != (batch, length):
                raise ValueError("key_padding_mask phải có shape [B, N]")
            if key_padding_mask.all(dim=-1).any():
                raise ValueError("Mỗi chuỗi phải có ít nhất một token hợp lệ")
            scores = scores.masked_fill(
                key_padding_mask[:, None, None, :], float("-inf")
            )

        if causal:
            causal_mask = torch.triu(
                torch.ones(
                    length, length, dtype=torch.bool, device=x.device
                ),
                diagonal=1,
            )
            scores = scores.masked_fill(
                causal_mask[None, None, :, :], float("-inf")
            )

        if torch.isneginf(scores).all(dim=-1).any():
            raise ValueError("Có query không còn key hợp lệ sau khi mask")

        weights = torch.softmax(scores, dim=-1)
        weights = self.attn_dropout(weights)
        out = torch.matmul(weights, v)
        out = out.transpose(1, 2).contiguous()
        out = out.reshape(batch, length, dim)
        out = self.out_proj(out)

        # Không dùng đầu ra ở những query padding trong self-attention.
        if key_padding_mask is not None:
            out = out.masked_fill(key_padding_mask[:, :, None], 0.0)
        return out


layer = MultiHeadSelfAttention(dim=128, num_heads=4, dropout=0.1)
x = torch.randn(2, 10, 128)
y = layer(x)
print(y.shape)  # [2, 10, 128]
```

Đây là lớp self-attention để học luồng tensor, chưa bao gồm residual connection, LayerNorm, MLP hoặc positional encoding của một Transformer block hoàn chỉnh. Khi dùng causal mask với padding, ví dụ giả định chuỗi được right-pad và mỗi chuỗi có ít nhất một token hợp lệ; left padding cần quy tắc xử lý query padding cẩn thận hơn.

### 9.4. Cross-attention với nn.MultiheadAttention

PyTorch cung cấp module sẵn có. Với batch_first=True, query, key và value có shape \([B,N,D]\):

```python
import torch
import torch.nn as nn

batch = 2
num_heads = 4
dim = 128

decoder_queries = torch.randn(batch, 5, dim)  # Nq = 5
encoder_memory = torch.randn(batch, 9, dim)   # Nk = 9
memory_padding_mask = torch.zeros(batch, 9, dtype=torch.bool)
memory_padding_mask[1, 7:] = True

cross_attention = nn.MultiheadAttention(
    embed_dim=dim,
    num_heads=num_heads,
    batch_first=True,
)

context, weights = cross_attention(
    query=decoder_queries,
    key=encoder_memory,
    value=encoder_memory,
    key_padding_mask=memory_padding_mask,
    need_weights=True,
    average_attn_weights=False,
)
print(context.shape)  # [2, 5, 128]
print(weights.shape)  # [2, 4, 5, 9]
```

Trong API này, key_padding_mask=True đánh dấu key cần bỏ qua. Đây là quy ước của nn.MultiheadAttention; không suy ra quy ước boolean của API khác từ ví dụ này. Khi chỉ cần output và không cần trực quan hóa weights, đặt need_weights=False có thể giúp framework dùng đường thực thi tối ưu hơn.

### 9.5. SDPA API có sẵn

Các phiên bản PyTorch hiện đại cung cấp torch.nn.functional.scaled_dot_product_attention. API này có thể dùng kernel tối ưu tùy thiết bị, dtype và shape:

```python
import torch
import torch.nn.functional as F

q = torch.randn(2, 4, 8, 32)
k = torch.randn(2, 4, 8, 32)
v = torch.randn(2, 4, 8, 32)

out = F.scaled_dot_product_attention(
    q, k, v,
    attn_mask=None,
    dropout_p=0.0,
    is_causal=True,
)
print(out.shape)  # [2, 4, 8, 32]
```

Hợp đồng boolean mask của SDPA khác quy ước trong hàm tự viết ở mục 9.1: với SDPA, boolean True biểu thị phần tử **được phép tham gia attention**. Đọc tài liệu đúng phiên bản PyTorch trước khi truyền mask. Khi đánh giá, đặt dropout_p=0.0; SDPA nhận xác suất dropout trực tiếp và không tự suy ra trạng thái train/eval của module gọi nó.

## 10. Chi phí tính toán và giới hạn

### 10.1. Chi phí self-attention

Với \(N\) token, model dimension \(D\), số head \(h\), tổng chi phí tạo Q/K/V và output projection có bậc xấp xỉ \(O(ND^2)\). Phần tính tương tác QK và trộn V có bậc:

\[
\boxed{O(N^2D).}
\]

Ma trận attention có \(hN^2\) phần tử cho mỗi mẫu nếu được vật chất hóa đầy đủ. Vì vậy, khi số token tăng gấp đôi, phần tương tác attention tăng khoảng bốn lần.

Với cross-attention có \(N_q\) query và \(N_k\) key:

\[
\boxed{O(N_qN_kD)}
\]

cho phần tương tác attention. Đây là lý do cross-attention có chi phí phụ thuộc cả chiều dài chuỗi query và memory.

### 10.2. Attention không phải lúc nào cũng là nút thắt duy nhất

Transformer block còn có:

- Q/K/V và output projections.
- Feed-forward network (MLP).
- LayerNorm, activation và residual.
- Data movement, kernel launch và lưu activation.

Với \(D\) lớn, MLP và projections có thể chiếm phần đáng kể thời gian. Cần profile thực tế thay vì chỉ nhìn công thức \(N^2\).

### 10.3. Cách mở rộng lên chuỗi dài

Một số hướng:

- **Local/window attention:** mỗi query chỉ nhìn một cửa sổ lân cận.
- **Sparse attention:** chỉ tính một tập liên kết được chọn.
- **Hierarchical attention:** giảm số token qua các tầng hoặc gom nhóm.
- **Linear/low-rank attention:** thay đổi cách xấp xỉ hoặc phân rã phép tính.
- **FlashAttention:** tính attention theo tile để giảm đọc/ghi bộ nhớ trung gian, trong khi vẫn thực hiện phép attention chính xác theo công thức.

Các phương pháp này có trade-off về độ chính xác, biểu diễn, khả năng song song và chi phí triển khai. FlashAttention giảm nhu cầu vật chất hóa ma trận attention trong bộ nhớ, nhưng không làm số cặp tương tác global attention biến mất về mặt bậc tính toán.

## 11. Đọc attention weights một cách thận trọng

### 11.1. Attention weights cho biết điều gì?

Với một query, hàng attention weights cho biết tỷ lệ chuẩn hóa mà phép tính dùng để kết hợp các value. Có thể trực quan hóa hàng này để xem vị trí nào nhận trọng số lớn trong một head và một layer cụ thể.

### 11.2. Attention weights không phải lời giải thích đầy đủ

Không nên kết luận một token “quan trọng nhất đối với quyết định cuối cùng” chỉ vì nó nhận trọng số attention cao. Đầu ra còn phụ thuộc:

- Nội dung và hướng của vector value.
- Output projection và các head khác.
- Residual connections và MLP.
- Các layer trước/sau.
- Tương tác phi tuyến và trạng thái biểu diễn của toàn mô hình.

Trọng số attention là một phần của phép tính, không tự động là attribution đầy đủ cho dự đoán.

### 11.3. So sánh attention weights đúng cách

Khi trực quan hóa:

- Ghi rõ layer, head, query token và key positions.
- Hiển thị padding/causal mask.
- Không so trực tiếp độ lớn giữa các query nếu chưa xét phân phối chuẩn hóa riêng.
- Xem nhiều head và nhiều mẫu, tránh chọn một ví dụ thuận mắt.
- Kết hợp ablation, gradient-based attribution hoặc perturbation nếu cần kiểm tra vai trò nhân quả.

Một head có pattern dễ nhìn không nhất thiết là head duy nhất mang thông tin hữu ích; nhiều head có thể dư thừa hoặc phối hợp với nhau.

## 12. Ứng dụng Q/K/V theo từng loại dữ liệu

| Miền | Query | Key | Value | Mask/cấu trúc thường gặp |
| --- | --- | --- | --- | --- |
| Văn bản | Biểu diễn token đang cập nhật | Biểu diễn token có thể tham chiếu | Nội dung token được tổng hợp | Padding, causal, relative position |
| Ảnh | Patch đang cập nhật | Các patch khác | Đặc trưng patch | 2D position, window hoặc global attention |
| Âm thanh | Frame hoặc segment đang xử lý | Frame/segment trong ngữ cảnh | Đặc trưng âm học | Padding theo độ dài, local/causal |
| Chuỗi thời gian | Thời điểm dự báo | Mốc lịch sử hợp lệ | Giá trị/đặc trưng lịch sử | Causal mask, time encoding |
| Đồ thị | Nút trung tâm | Nút lân cận | Thông điệp từ nút lân cận | Neighborhood/edge mask, edge features |

### 12.1. Văn bản

Trong decoder sinh văn bản, query tại vị trí hiện tại so khớp với key của những token trước đó và chính nó. Causal mask bảo đảm mô hình không truy cập token tương lai trong huấn luyện next-token prediction. Value truyền thông tin từ các token hợp lệ vào biểu diễn hiện tại.

### 12.2. Ảnh

Trong Vision Transformer, patch embeddings tạo thành chuỗi token. Self-attention cho phép một patch kết hợp thông tin từ patch khác. Với ảnh lớn, window attention hoặc hierarchical attention có thể giảm chi phí global attention.

### 12.3. Âm thanh

Các frame spectrogram hoặc embedding âm thanh có thể dùng làm token. Query của một frame có thể tập trung vào những frame chứa âm vị/sự kiện liên quan. Padding mask cần ngăn frame giả do padding tham gia làm key/value.

### 12.4. Chuỗi thời gian

Với dự báo, causal mask và timestamp encoding giúp phân biệt lịch sử hợp lệ. Nếu dữ liệu có nhiều biến, query của một biến/thời điểm có thể truy cập các biến hoặc thời điểm khác theo cấu trúc đã thiết kế. Không được để key/value chứa thông tin tương lai so với thời điểm dự báo.

### 12.5. Đồ thị

Trong graph attention, query của nút trung tâm so khớp với key của các nút lân cận; value của các nút lân cận được tổng hợp. Mask hoặc adjacency structure giới hạn tập lân cận. Có thể cộng edge features vào score hoặc dùng chúng trong phép chiếu; chi tiết phụ thuộc kiến trúc GNN.

## 13. Thí nghiệm nhỏ để hiểu attention

### 13.1. Kiểm tra shape và tổng trọng số

Với mask không chặn toàn bộ key của bất kỳ query nào, mỗi hàng attention weights trước dropout phải có tổng xấp xỉ 1:

\[
\sum_j\alpha_{ij}\approx1.
\]

Đây là phép kiểm tra cơ bản để phát hiện softmax sai chiều hoặc mask không đúng.

### 13.2. Thay đổi query, giữ key/value

Giữ K và V cố định, thay Q. Quan sát:

- Phân phối attention có thay đổi không?
- Output có thay đổi theo không?
- Query nào tạo phân phối tập trung, query nào phân tán?

Nếu Q thay đổi nhưng output không thay đổi, cần kiểm tra K/V, mask, softmax axis hoặc việc vô tình tái sử dụng tensor cũ.

### 13.3. Thay đổi value, giữ query/key

Giữ Q và K cố định, thay V. Attention weights phải giữ nguyên (nếu không thay mask), nhưng output sẽ thay đổi theo V. Thí nghiệm này kiểm tra việc tách vai trò “chọn vị trí” và “truyền nội dung”.

### 13.4. So sánh có và không scale

Thử tăng \(d_k\), so sánh phân phối softmax khi có và không chia \(\sqrt{d_k}\). Quan sát entropy, độ tập trung và gradient. Đây là thí nghiệm trực quan hóa tác dụng của scaling; không dùng nó để kết luận một mô hình thực tế tốt hơn nếu chưa kiểm soát các yếu tố khác.

### 13.5. Kiểm tra causal leakage

Trong causal self-attention:

1. Chạy chuỗi đầu vào và lưu output tại các vị trí.
2. Thay đổi token ở vị trí \(t\).
3. Kiểm tra output ở các vị trí \(i<t\) không đổi nếu mọi tầng đều causal và không có đường rò rỉ khác.
4. Output ở \(t\) hoặc sau \(t\) có thể thay đổi.

Đây là phép kiểm tra hữu ích cho decoder và mô hình dự báo chuỗi thời gian.

## 14. Lỗi thường gặp khi cài đặt attention

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Output shape sai | Nhầm trục batch/head/sequence | In shape Q/K/V trước và sau transpose |
| Attention weights không cộng thành 1 | Softmax sai chiều hoặc kiểm tra sau dropout | Softmax trên chiều key, kiểm tra trước dropout |
| NaN sau softmax | Một query bị mask toàn bộ key hoặc score không hữu hạn | Kiểm tra số key hợp lệ và score trước softmax |
| Mô hình nhìn thấy tương lai | Causal mask đảo chiều hoặc không truyền vào một tầng | Kiểm tra ma trận mask và perturbation test |
| Padding ảnh hưởng output | Padding mask không áp dụng trên chiều key | Kiểm tra các cột padding có trọng số bằng 0 |
| Kích thước không chia hết số head | \(D\) không chia hết cho \(h\) | Kiểm tra \(D\bmod h=0\) |
| Attention quá tập trung | Score scale sai, logits lớn hoặc mask lỗi | Kiểm tra chia \(\sqrt{d_k}\), histogram score |
| Cross-attention shape mismatch | Q và K/V có sequence length khác nhưng code giả định bằng nhau | Dùng \(N_q,N_k\) riêng |
| Attention map khó diễn giải | Gộp head/layer hoặc chọn ví dụ tùy ý | Ghi rõ head, layer, query và protocol |
| Kết quả train/eval khác bất thường | Dropout vẫn bật khi đánh giá | Gọi model.eval() và đặt dropout phù hợp |

### 14.1. Checklist shape

Trước khi chạy full training, xác nhận:

- Input embeddings: \([B,N,D]\).
- Q: \([B,h,N_q,d_k]\).
- K: \([B,h,N_k,d_k]\).
- V: \([B,h,N_k,d_v]\).
- Scores/weights: \([B,h,N_q,N_k]\).
- Attention output: \([B,h,N_q,d_v]\).
- Concatenated output: \([B,N_q,h d_v]\).
- Output projection: chiều cuối khớp model dimension.

### 14.2. Checklist mask

- Boolean True/False có đúng quy ước API?
- Mask đang chặn key hay query?
- Padding mask có đúng shape và broadcast?
- Causal mask có chặn \(j>i\) không?
- Mỗi query có ít nhất một key hợp lệ?
- Cross-attention có mask đúng memory positions?
- Khi đánh giá, dropout đã tắt?

## 15. Bài tập tự kiểm tra

### Bài 1 — Kích thước Q/K/V

Đầu vào có shape \([B,N,D]=[4,20,128]\). Một head dùng \(d_k=32,d_v=24\). Hãy viết shape của Q, K, V, ma trận score và output cho self-attention một head.

### Bài 2 — Scaled dot product

Cho \(q=[\sqrt2,0]\), \(k_1=[1,0]\), \(k_2=[0,1]\), \(d_k=2\). Tính hai score sau scaling và hai trọng số softmax gần đúng.

### Bài 3 — Tổng hợp value

Với trọng số \([0{,}75,0{,}25]\), \(v_1=[4,0]\), \(v_2=[0,8]\), tính output attention.

### Bài 4 — Self hay cross?

Decoder tạo query từ 6 token hiện tại, encoder memory có 10 token. Đây là loại attention nào? \(N_q,N_k\) bằng bao nhiêu? Output có bao nhiêu vị trí?

### Bài 5 — Multi-head shape

Model dimension \(D=384\), số head \(h=6\). Tính chiều mỗi head. Nếu input là \([B,N,D]=[2,50,384]\), Q/K/V sau khi tách head có shape nào trong trường hợp \(d_k=d_v\)?

### Bài 6 — Causal mask

Với 3 token, viết các vị trí key được phép nhìn của từng query trong causal self-attention. Vì sao query ở vị trí 1 không được nhìn token ở vị trí 2?

### Bài 7 — Padding mask

Một batch có hai chuỗi dài thực lần lượt 4 và 2, được pad thành chiều dài 4. Theo quy ước bài học, key_padding_mask của batch có giá trị True ở đâu? Nếu áp dụng đúng mask, trọng số đến key padding sau softmax phải ra sao?

### Bài 8 — Phân tích thí nghiệm

Bạn giữ K và V cố định nhưng thay Q; attention weights và output thay đổi. Sau đó giữ Q/K cố định nhưng thay V; weights giữ nguyên còn output thay đổi. Giải thích kết quả và nêu một lỗi code có thể làm thí nghiệm đầu không cho kết quả mong đợi.

### Đáp án và hướng tự đối chiếu

**Bài 1.** Với self-attention một head:

\[
Q,K\in\mathbb R^{4\times20\times32},
\qquad
V\in\mathbb R^{4\times20\times24}.
\]

Score và weights có shape \([4,20,20]\); output có shape \([4,20,24]\).

**Bài 2.** Tích vô hướng trước scale là \([\sqrt2,0]\). Chia \(\sqrt{d_k}=\sqrt2\) được score \([1,0]\). Softmax:

\[
\left[
\frac{e}{e+1},\frac{1}{e+1}
\right]\approx\boxed{[0{,}731,\ 0{,}269]}.
\]

**Bài 3.**

\[
o=0{,}75[4,0]+0{,}25[0,8]
=\boxed{[3,2]}.
\]

**Bài 4.** Đây là **cross-attention** vì query đến từ decoder còn key/value đến từ encoder memory. \(N_q=6,N_k=10\). Output có 6 vị trí query, tức chiều sequence là 6.

**Bài 5.**

\[
d_k=d_v=384/6=\boxed{64}.
\]

Sau khi tách head:

\[
Q,K,V\in\mathbb R^{2\times6\times50\times64}.
\]

**Bài 6.** Query 1 chỉ nhìn key 1; query 2 nhìn key 1 và 2; query 3 nhìn key 1, 2 và 3. Query ở vị trí 1 không được nhìn token 2 vì khi dự đoán token hiện tại, token tương lai chưa được quan sát; nhìn nó sẽ gây leakage.

**Bài 7.** Với quy ước True = padding:

\[
\text{mask}=
\begin{bmatrix}
F&F&F&F\\
F&F&T&T
\end{bmatrix}.
\]

Các key padding có score \(-\infty\) trước softmax và trọng số bằng 0 sau softmax, giả sử mỗi query còn ít nhất một key hợp lệ.

**Bài 8.** Q thay đổi làm điểm tương thích QK thay đổi, nên softmax weights có thể thay đổi; output vì thế thay đổi. Khi Q/K cố định, weights không đổi; thay V chỉ thay vector được tổng hợp nên output thay đổi. Nếu thí nghiệm đầu không đổi, hãy kiểm tra code có thực sự dùng query mới, có vô tình detach/cache score cũ, hoặc có mask/softmax làm mọi query chỉ còn một key hợp lệ hay không.

## 16. Checklist trước khi dùng attention trong mô hình

- [ ] Đã xác định rõ nguồn tạo Q, K và V.
- [ ] Shape \(B,N_q,N_k,D,d_k,d_v\) được ghi rõ.
- [ ] Score tính bằng \(QK^\top\) đúng trục.
- [ ] Đã scale theo \(\sqrt{d_k}\) trong scaled dot-product attention.
- [ ] Softmax chạy trên chiều key.
- [ ] Mask có đúng quy ước API và không chặn toàn bộ key của query.
- [ ] Padding và causal constraints được áp dụng đúng.
- [ ] Multi-head chia/ghép đúng chiều và output projection khớp model dimension.
- [ ] Positional/structural information phù hợp với modality.
- [ ] Dropout tắt khi đánh giá và attention weights được diễn giải thận trọng.
- [ ] Chi phí theo \(N_qN_kD\), bộ nhớ và latency được đo trên workload thực.
- [ ] Có test perturbation để phát hiện causal leakage khi tác vụ yêu cầu.

**Ghi nhớ:** Attention tạo trọng số bằng cách so khớp **query với key**, sau đó dùng các trọng số ấy để tổng hợp **value**. Scaled dot-product attention gồm phép nhân \(QK^\top\), chia \(\sqrt{d_k}\), áp dụng mask, softmax theo chiều key và nhân với \(V\). Self-attention dùng cùng chuỗi cho Q/K/V; cross-attention truy cập một nguồn memory khác; multi-head attention học nhiều phép kết hợp song song. Hiểu đúng shape, mask và trục softmax là điều kiện để triển khai chính xác trước khi đánh giá chất lượng mô hình trên dữ liệu thực nghiệm.
