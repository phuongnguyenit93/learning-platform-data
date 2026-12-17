# Giới thiệu attention tiết kiệm bộ nhớ và các cách giảm độ phức tạp

Self-attention cho phép mỗi token kết hợp thông tin từ nhiều vị trí trong chuỗi. Khả năng này mạnh nhưng có chi phí đáng kể: với N token, attention toàn cục phải xét các cặp query-key, khiến lượng tính toán tăng theo bình phương N và ma trận attention có kích thước N × N cho mỗi head. Khi chuỗi dài, bộ nhớ cho các activation trung gian có thể trở thành nút thắt trước cả số tham số của mô hình.

Có nhiều hướng tối ưu nhưng chúng giải quyết các vấn đề khác nhau:

- **FlashAttention và fused scaled dot-product attention:** tính exact attention nhưng giảm việc ghi/đọc ma trận attention trung gian từ bộ nhớ GPU dung lượng lớn.
- **Sparse hoặc local attention:** chỉ cho mỗi token tương tác với một tập con token, nhờ đó giảm số cặp cần tính.
- **Linear hoặc low-rank attention:** xấp xỉ phép attention bằng biểu diễn có số chiều trung gian nhỏ hơn.
- **Giảm số token:** patch lớn hơn, pooling, token merging hoặc token pruning làm giảm N trước attention.
- **Tối ưu suy luận tự hồi quy:** GQA/MQA và KV cache quantization giảm bộ nhớ key/value được lưu qua các bước sinh.

Bài thuộc chương **Attention và Transformer** của module **AI_DEEP_LEARNING**: thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

Sau bài học, người học có thể:

- Tính độ phức tạp thời gian và bộ nhớ của attention toàn cục.
- Phân biệt tối ưu bộ nhớ với giảm độ phức tạp tính toán.
- Giải thích nguyên lý tiling và online softmax của FlashAttention.
- Dùng scaled dot-product attention trong PyTorch và kiểm tra backend thực tế.
- So sánh local/sparse attention, linear attention, low-rank attention và token reduction.
- Phân biệt tối ưu attention trong training với KV cache trong autoregressive inference.
- Thiết kế benchmark có kiểm soát cho chuỗi dài.

## 1. Vì sao self-attention tốn tài nguyên?

Với đầu vào X có N token và chiều biểu diễn D, attention tạo Query, Key và Value:

$$
Q=XW_Q,\qquad K=XW_K,\qquad V=XW_V.
$$

Điểm tương đồng giữa các query và key:

$$
S=\frac{QK^\top}{\sqrt{d_k}},
$$

Sau đó áp dụng softmax theo chiều key và nhân với V:

$$
A=\operatorname{softmax}(S),\qquad O=AV.
$$

Với H head, ma trận score/attention có dạng:

$$
S,A\in\mathbb{R}^{B\times H\times N\times N}.
$$

Mỗi query có thể tương tác với mọi key. Do đó:

- Phép nhân QKᵀ có chi phí xấp xỉ O(BN²D).
- Phép nhân AV cũng có chi phí xấp xỉ O(BN²D).
- Ma trận attention có lượng phần tử O(BHN²).

Khi D và H cố định, phần tính toán pairwise tăng theo N². Đây là nguyên nhân attention toàn cục trở nên đắt khi context length tăng.

### 1.1. Ví dụ lượng bộ nhớ của ma trận attention

Giả sử batch size B=1, số head H=32, chiều dài N=8192 và mỗi phần tử score dùng 16 bit (2 byte). Chỉ riêng một tensor score có kích thước:

$$
1\times32\times8192\times8192
=2\,147\,483\,648
$$

phần tử, tương đương:

$$
2\,147\,483\,648\times2
=4\,294\,967\,296\text{ byte}=4\text{ GiB}.
$$

Đây mới là một tensor score. Một implementation có thể cần thêm attention probabilities, dropout mask, gradient và các activation khác. Bộ nhớ thực tế còn phụ thuộc dtype, kernel, checkpointing và cách framework triển khai.

### 1.2. Vì sao độ dài tăng nhanh làm chi phí tăng mạnh?

Nếu tăng gấp đôi số token:

$$
\frac{(2N)^2}{N^2}=4.
$$

Số cặp query-key tăng bốn lần. Với ảnh, nếu tăng gấp đôi cả chiều cao lẫn chiều rộng mà giữ patch size, số patch tăng khoảng bốn lần; số cặp attention tăng khoảng mười sáu lần.

Vì vậy, với ảnh độ phân giải cao, video hoặc chuỗi thời gian dài, giảm N có thể tạo khác biệt lớn hơn việc chỉ giảm một ít chiều embedding.

## 2. Phân biệt bộ nhớ, FLOPs và độ trễ

Ba khái niệm thường bị nhầm:

- **Memory complexity:** lượng bộ nhớ cần để lưu tensor, activation, cache và trạng thái trung gian.
- **Arithmetic complexity:** số phép toán cần thực hiện, thường mô tả bằng FLOPs hoặc bậc Big-O.
- **Latency/throughput:** thời gian thực tế cho một yêu cầu hoặc số token/ảnh xử lý mỗi giây.

Một thuật toán có thể giảm bộ nhớ nhưng vẫn thực hiện gần như cùng số phép nhân. Một thuật toán khác có thể giảm FLOPs nhưng dùng kernel kém tối ưu nên chưa chắc nhanh hơn trên phần cứng cụ thể.

| Kỹ thuật | Ma trận attention N × N có được materialize? | Tính toán pairwise | Mức thay đổi về attention |
|---|---|---|---|
| Attention chuẩn | Thường có trong implementation tường minh | O(N²D) | Exact |
| FlashAttention | Không lưu toàn bộ ma trận trong HBM | O(N²D) | Exact, sai khác số học nhỏ do thứ tự tính |
| Local/window attention | Chỉ tính các cặp trong cửa sổ | O(NwD) với cửa sổ w | Exact trong vùng được chọn |
| Block-sparse attention | Chỉ tính các block được chọn | Phụ thuộc số block hoạt động | Exact trên pattern sparse |
| Linear/kernel attention | Không tạo ma trận N × N | Thường O(NrD) với r chiều feature | Xấp xỉ hoặc thay đổi kernel |
| Low-rank attention | Dùng biểu diễn/projection hạng thấp | Thường O(NkD) hoặc biến thể | Xấp xỉ |
| Token reduction | Số token đầu vào nhỏ hơn | O(N'²D), N' < N | Thay đổi biểu diễn đầu vào |

Ký hiệu w là số vị trí lân cận mỗi token được phép chú ý; r là chiều feature của kernel map; k là số chiều/landmark trong phép xấp xỉ low-rank. Các công thức là dạng điển hình, bỏ qua một số hạng phụ và phụ thuộc implementation.

## 3. FlashAttention: exact attention với bộ nhớ trung gian nhỏ hơn

FlashAttention là thuật toán attention tối ưu theo cách di chuyển dữ liệu giữa HBM (bộ nhớ GPU dung lượng lớn) và SRAM/cache trên chip. Ý tưởng chính là **chia Q, K, V thành các block**, tính attention theo từng block và tích lũy kết quả mà không tạo ma trận N × N đầy đủ trong HBM.

FlashAttention không biến attention toàn cục thành phép tính tuyến tính theo N. Nó vẫn tính các tương tác query-key cần thiết, nên chi phí số học vẫn có bậc O(N²D). Lợi ích đến từ giảm lượng dữ liệu trung gian phải ghi/đọc và tận dụng tốt phép nhân ma trận trên GPU.

### 3.1. Tiling

Thay vì tính toàn bộ score cho mọi query và key cùng lúc:

1. Chia Q thành các block query nhỏ.
2. Chia K và V thành các block key/value.
3. Với mỗi block query, lần lượt xử lý các block key/value.
4. Cập nhật softmax và output tích lũy.
5. Ghi output cuối cùng, không cần lưu toàn bộ attention matrix.

Sơ đồ khái niệm:

~~~text
Q blocks:  [Q1] [Q2] [Q3] ...
             |    |    |
             v    v    v
K/V blocks: [K1,V1] -> [K2,V2] -> [K3,V3] ...
             |          |          |
             +----------+----------+
                 online softmax
                       |
                       v
                output block
~~~

Mỗi block query được so sánh lần lượt với các block key/value. Kết quả softmax của các block được gộp bằng quy tắc online, nên không cần giữ score của toàn bộ chuỗi.

### 3.2. Online softmax

Softmax thông thường cần chuẩn hóa mỗi hàng score bằng tổng exp của toàn bộ phần tử. FlashAttention duy trì các thống kê từng phần khi đọc thêm block.

Với một hàng score đã xử lý một số key, lưu:

- m: giá trị score lớn nhất hiện tại.
- l: tổng exp(score - m).
- u: tổng có trọng số của value sau cùng hệ số ổn định exp(score - m).

Khi nhận một block mới với thống kê m_b, l_b, u_b, gộp với trạng thái cũ m_a, l_a, u_a:

$$
m=\max(m_a,m_b),
$$

$$
l=e^{m_a-m}l_a+e^{m_b-m}l_b,
$$

$$
u=e^{m_a-m}u_a+e^{m_b-m}u_b.
$$

Kết quả attention cuối cùng của hàng là:

$$
o=\frac{u}{l}.
$$

Các biểu thức này cho phép tính softmax chính xác về mặt toán học trong giới hạn sai số số học dấu phẩy động, dù score được xử lý theo từng block. Trong implementation thực tế, mỗi hàng query có các thống kê tương ứng và được tính song song.

### 3.3. FlashAttention giảm bộ nhớ bằng cách nào?

Implementation tường minh thường tạo tensor attention [B,H,N,N] rồi dùng nó nhân với V. FlashAttention tránh lưu toàn bộ tensor này ở HBM. Nó chỉ giữ các block score nhỏ trong bộ nhớ nhanh và các thống kê tích lũy cần thiết.

Nhờ vậy, bộ nhớ trung gian không còn tăng theo N² theo cách materialize attention matrix; phần lưu Q/K/V/output và các trạng thái phụ vẫn tăng theo chiều dài chuỗi. Backward có thể dùng các thống kê đã lưu và tính lại một số block thay vì lưu toàn bộ xác suất attention.

Điều này có thể giảm đáng kể memory traffic và peak memory, đặc biệt với chuỗi dài.

### 3.4. Exact không có nghĩa bitwise-identical

FlashAttention thực hiện cùng công thức attention dense, không cắt bỏ các cặp query-key như local attention. Tuy nhiên, thứ tự phép cộng và cách tính dấu phẩy động khác implementation tường minh; kết quả có thể sai khác rất nhỏ ở mức số học. Vì vậy, “exact attention” mô tả thuật toán toán học, không cam kết bitwise-identical trên mọi phần cứng.

## 4. Scaled Dot-Product Attention trong PyTorch

PyTorch cung cấp torch.nn.functional.scaled_dot_product_attention (SDPA). API có thể chọn kernel fused phù hợp như FlashAttention hoặc memory-efficient attention khi thiết bị, dtype, shape và mask đáp ứng điều kiện; nếu không, framework có thể dùng backend math.

Ví dụ:

~~~python
import torch
import torch.nn.functional as F

batch_size = 2
num_heads = 8
seq_len = 2048
head_dim = 64
device = "cuda"

q = torch.randn(
    batch_size, num_heads, seq_len, head_dim,
    device=device, dtype=torch.float16,
)
k = torch.randn_like(q)
v = torch.randn_like(q)

out = F.scaled_dot_product_attention(
    q, k, v,
    attn_mask=None,
    dropout_p=0.0,
    is_causal=True,
)

print(out.shape)  # [2, 8, 2048, 64]
~~~

Ví dụ giả định môi trường có CUDA GPU và backend hỗ trợ dtype/shape đã chọn. Trên máy không có CUDA hoặc khi kernel fused không hỗ trợ cấu hình, cần chọn thiết bị/dtype phù hợp và có thể nhận backend khác.

### 4.1. Dropout trong SDPA

Hàm SDPA nhận dropout_p trực tiếp. Nó không tự suy ra module đang ở train hay eval mode; khi suy luận phải truyền dropout_p=0.0. Nếu muốn dropout trong training:

~~~python
dropout_p = 0.1 if model.training else 0.0
out = F.scaled_dot_product_attention(
    q, k, v,
    dropout_p=dropout_p,
    is_causal=True,
)
~~~

Không để dropout_p khác 0 trong inference chỉ vì đã gọi model.eval() nếu lời gọi SDPA không được bao bọc bởi logic kiểm tra training.

### 4.2. Làm sao biết backend nào được dùng?

Không thể kết luận chỉ từ việc gọi SDPA rằng FlashAttention chắc chắn đã chạy. Backend phụ thuộc:

- GPU architecture và compute capability.
- PyTorch/CUDA version.
- dtype như float16 hoặc bfloat16.
- Head dimension, strides, layout và alignment.
- Loại mask, causal mode và dropout.
- Các ràng buộc cụ thể của kernel trong phiên bản đang dùng.

Khi benchmark, dùng profiler hoặc cơ chế chọn backend được phiên bản PyTorch hỗ trợ để xác nhận kernel. Nếu cần tái lập kết quả, ghi phiên bản PyTorch, CUDA, GPU, dtype và backend thực tế.

### 4.3. MultiheadAttention và SDPA

nn.MultiheadAttention có thể sử dụng SDPA tối ưu trong những trường hợp phù hợp. Khi chỉ cần output và không cần attention weights, đặt need_weights=False có thể giúp framework chọn đường tính hiệu quả hơn.

Không yêu cầu trả attention weights nếu không dùng chúng cho loss, phân tích hoặc trực quan hóa; materialize weights có thể làm tăng đáng kể bộ nhớ.

## 5. Local và window attention

Thay vì cho mỗi token chú ý toàn bộ N token, local attention chỉ cho phép tương tác với một cửa sổ lân cận có kích thước w.

Với chuỗi một chiều, mỗi query có thể nhìn w key gần nhất:

$$
\text{Attention cost}=O(NwD).
$$

Nếu w cố định khi N tăng, chi phí tăng gần tuyến tính theo N.

### 5.1. Sliding-window attention

Ví dụ, token tại vị trí i chỉ chú ý các vị trí:

$$
\max(0,i-r)\le j\le \min(N-1,i+r),
$$

với cửa sổ tổng cộng xấp xỉ w=2r+1.

Ưu điểm:

- Giữ được quan hệ cục bộ thường quan trọng trong ngôn ngữ và tín hiệu.
- Giảm số cặp attention khi cửa sổ nhỏ so với N.
- Phù hợp với streaming hoặc chuỗi dài có cấu trúc cục bộ.

Hạn chế:

- Token xa nhau không tương tác trực tiếp trong một layer.
- Thông tin toàn cục phải truyền qua nhiều layer, memory token hoặc cơ chế global khác.
- Chọn cửa sổ quá nhỏ có thể bỏ lỡ quan hệ dài hạn quan trọng.

### 5.2. Window attention cho ảnh

Với ảnh chia thành lưới patch, window attention giới hạn tương tác trong các cửa sổ 2D. Nếu mỗi cửa sổ có M token và có N token toàn ảnh, số cặp gần với O(NMD) thay vì O(N²D).

Kiến trúc như Swin Transformer dùng shifted windows: cửa sổ được dịch giữa các block để token ở hai cửa sổ lân cận có thể trao đổi thông tin ở block kế tiếp. Các stage giảm dần số token và tăng chiều đặc trưng, tạo biểu diễn phân cấp.

### 5.3. Global token và block-sparse pattern

Local attention có thể kết hợp một số token toàn cục để tổng hợp thông tin rộng:

- Mỗi token nhìn cửa sổ cục bộ.
- Một số global token có thể đọc hoặc phát thông tin đến nhiều vị trí.
- Có thể thêm các kết nối thưa theo block, landmark hoặc vị trí đặc biệt.

Nếu có g token toàn cục và cửa sổ cục bộ w, số tương tác có thể gần O(N(w+g)D), tùy pattern và chiều kết nối. Nếu một global token được kết nối với toàn bộ chuỗi, phải tính cả chi phí các kết nối đó.

### 5.4. Causal attention không tự động là sparse

Causal mask chỉ cấm token nhìn về tương lai. Ma trận hợp lệ có dạng tam giác, với khoảng N(N+1)/2 cặp thay vì N². Bậc độ phức tạp vẫn là O(N²).

Một kernel fused có thể tận dụng cấu trúc tam giác để tránh tính phần bị che, giúp giảm hằng số; nhưng causal masking không biến attention toàn cục thành O(N). Muốn giảm bậc, cần local/sparse pattern hoặc phương pháp xấp xỉ khác.

## 6. Block-sparse attention

Block-sparse attention chia chuỗi thành các block token và chỉ tính một số block-pair được cho phép. Ví dụ:

~~~text
      K blocks
       1 2 3 4 5
Q  1 [X X . . .]
   2 [X X X . .]
   3 [. X X X .]
   4 [. . X X X]
   5 [. . . X X]

X = block attention được tính
. = block bị bỏ qua
~~~

Pattern có thể là cửa sổ cục bộ, đường chéo, global block hoặc cấu trúc phụ thuộc nhiệm vụ. Nếu mỗi query block chỉ tương tác với số lượng block cố định, chi phí có thể tăng gần tuyến tính theo số block.

### 6.1. Vì sao mask dense không đủ để giảm compute?

Nếu tạo một boolean mask dense kích thước N × N rồi gọi một kernel dense thông thường, kernel vẫn có thể thực hiện phép nhân trên toàn ma trận và chỉ che score sau đó. Số phép toán có thể vẫn là O(N²D).

Để đạt lợi ích sparse thực sự, implementation cần kernel hoặc data structure chỉ duyệt các block hoạt động. Một mask logic không tự bảo đảm tiết kiệm compute.

### 6.2. Khi nào sparse attention hữu ích?

- Chuỗi có quan hệ cục bộ rõ ràng.
- Tài liệu rất dài nhưng mỗi token chỉ cần một phần ngữ cảnh.
- Đồ thị hoặc dữ liệu có cấu trúc kết nối thưa.
- Video/ảnh độ phân giải cao với tương tác theo vùng.

Nếu quan hệ quan trọng có thể nằm ở vị trí xa bất kỳ, pattern sparse cố định có nguy cơ bỏ lỡ thông tin. Có thể thêm global tokens, retrieval hoặc tầng tổng hợp nhiều mức.

## 7. Linear và kernel attention

Softmax attention tiêu chuẩn có thể viết:

$$
\operatorname{Attn}(Q,K,V)=
\operatorname{softmax}(QK^\top)V.
$$

Phần tử score sau softmax phụ thuộc cặp query-key. Kernel/linear attention tìm cách biểu diễn kernel tương đồng bằng tích của các feature map:

$$
\exp(q^\top k/\sqrt{d})
\approx \phi(q)^\top\phi(k).
$$

Khi đó:

$$
\operatorname{Attn}(Q,K,V)
\approx
\frac{\phi(Q)\left(\phi(K)^\top V\right)}
{\phi(Q)\left(\phi(K)^\top\mathbf{1}\right)}.
$$

Các phép tính có thể được sắp xếp lại:

1. Tính tổng \(\phi(K)^\top V\) trên chiều token.
2. Tính tổng \(\phi(K)^\top\mathbf{1}\).
3. Nhân với \(\phi(Q)\) để lấy output cho từng query.

Với chiều feature map r cố định, chi phí có thể gần O(NrD) thay cho O(N²D). Kết quả là xấp xỉ softmax attention hoặc dùng một kernel tương đồng khác, tùy phương pháp.

### 7.1. Performer

Performer dùng random feature mapping để xấp xỉ kernel softmax bằng một biểu diễn có chiều r. Nhờ khả năng đổi thứ tự phép nhân, nó có thể xử lý chuỗi dài với chi phí gần tuyến tính theo N khi r cố định.

Đánh đổi:

- Chất lượng phụ thuộc độ chính xác của xấp xỉ và số random features.
- Có thể có phương sai hoặc sai số xấp xỉ.
- Cần đánh giá độ ổn định, chất lượng và chi phí trên nhiệm vụ thực tế.

### 7.2. Linear attention không nhất thiết tương đương softmax attention

Một số phương pháp dùng feature map dương như ELU(x)+1 hoặc một kernel khác để tạo phép attention tuyến tính. Khi thay kernel, phân phối trọng số attention không còn là softmax(QKᵀ) chuẩn.

Vì vậy, không nên mô tả mọi linear attention là “softmax attention chính xác nhưng nhanh hơn”. Cần nêu rõ đó là phép xấp xỉ kernel, thay đổi hàm tương đồng hay một dạng attention khác.

## 8. Low-rank attention và các phép xấp xỉ

Một hướng khác là giả định ma trận tương tác attention có thể được xấp xỉ bằng biểu diễn hạng thấp hoặc một số lượng nhỏ landmark.

### 8.1. Linformer

Linformer chiếu chiều chuỗi của Key và Value từ N xuống k, với k nhỏ hơn N:

$$
\widetilde{K}=E^\top K,\qquad
\widetilde{V}=F^\top V,
$$

trong đó E và F thực hiện phép chiếu theo chiều sequence. Query vẫn có N vị trí, nhưng chỉ tương tác với k key/value đã nén.

Chi phí attention gần O(NkD) thay vì O(N²D). Nếu k được giữ nhỏ hoặc tăng chậm hơn N, có thể tiết kiệm đáng kể.

Đánh đổi là phép chiếu có thể làm mất thông tin vị trí hoặc quan hệ hiếm; hiệu quả phụ thuộc giả định hạng thấp và cách học projection.

### 8.2. Nyström approximation

Nyström-style attention dùng một số landmark đại diện để xấp xỉ ma trận attention lớn từ các tương tác giữa token và landmark. Khi số landmark m nhỏ hơn N, có thể giảm chi phí so với xây dựng đầy đủ N × N, nhưng vẫn có các hạng phụ thuộc m và cách tính nghịch đảo/ổn định số.

Độ chính xác phụ thuộc cách chọn landmark và phân phối token. Không phải mọi chuỗi đều có thể nén tốt bằng một số ít landmark.

### 8.3. Reformer và locality-sensitive hashing

Reformer dùng locality-sensitive hashing (LSH) để nhóm các vector query/key tương tự rồi attention trong nhóm. Ý tưởng là các token có biểu diễn gần nhau có thể được gom để giảm số tương tác. Chi phí lý thuyết có thể gần O(N log N) trong các giả định nhất định, nhưng triển khai phức tạp hơn và kết quả phụ thuộc hash, bucket và xử lý token biên.

Các phương pháp low-rank, landmark và hashing là những lựa chọn xấp xỉ. Cần so sánh chất lượng với attention chuẩn trên cùng ngân sách, không chỉ nhìn Big-O.

## 9. Giảm số token trước khi attention

Vì chi phí attention tăng theo N², giảm số token đầu vào là một cách trực tiếp để giảm cả memory lẫn compute.

### 9.1. Patch size và downsampling

Trong Vision Transformer, patch lớn hơn làm số token giảm. Nếu mỗi chiều patch tăng gấp đôi, số patch giảm xấp xỉ bốn lần; số cặp attention giảm xấp xỉ mười sáu lần.

Đánh đổi: patch lớn có thể làm mất chi tiết nhỏ, gây khó cho detection/segmentation hoặc các tác vụ cần định vị chính xác.

### 9.2. Token pooling và merging

Token pooling/merging kết hợp các token tương tự hoặc lân cận thành token đại diện. Điều này giảm sequence length ở các tầng sau. Phương pháp cần giữ đủ thông tin để các vùng quan trọng không bị hòa lẫn.

### 9.3. Token pruning

Token pruning loại các token được đánh giá là ít quan trọng theo một tiêu chí như attention score, độ tương đồng hoặc bộ dự đoán importance. Số token giảm giúp các block tiếp theo nhẹ hơn.

Rủi ro:

- Một token ít quan trọng ở tầng đầu có thể chứa thông tin cần cho nhiệm vụ ở tầng sau.
- Pruning quá mạnh làm giảm khả năng nhận diện đối tượng nhỏ hoặc sự kiện hiếm.
- Cần đo chi phí của chính bộ dự đoán importance và thao tác gather/scatter.

### 9.4. Hierarchical Transformer

Kiến trúc phân cấp giảm số token qua nhiều stage, đồng thời tăng chiều đặc trưng. Swin Transformer là ví dụ sử dụng window attention và patch merging. Đây là cách kết hợp locality, multi-scale representation và kiểm soát chi phí theo độ phân giải.

## 10. Chunking, gradient checkpointing và các cách giảm activation memory

### 10.1. Chunking query/key

Có thể xử lý một phần query tại một thời điểm nhưng vẫn cho mỗi query nhìn toàn bộ key. Nếu dùng online softmax và lặp qua key blocks, kết quả có thể giữ nguyên công thức attention toàn cục.

Chunking như vậy giảm lượng score phải giữ đồng thời, nhưng tổng số cặp query-key vẫn là N². Đây là tối ưu bộ nhớ/IO, không phải giảm bậc tính toán.

Nếu chia chuỗi thành các chunk và chỉ cho token nhìn trong chunk của nó, đó lại là local/chunked attention và đã thay đổi phạm vi tương tác.

### 10.2. Gradient checkpointing

Gradient checkpointing chỉ lưu một số activation ở ranh giới block rồi tính lại các activation bên trong khi backward. Nó giảm bộ nhớ activation trong training bằng cách đánh đổi thêm compute.

Nó không tự thay đổi công thức attention và không làm số cặp query-key giảm. Có thể kết hợp checkpointing với FlashAttention hoặc sparse attention nếu bộ nhớ vẫn là nút thắt.

### 10.3. Mixed precision

Float16 hoặc bfloat16 giảm dung lượng tensor và có thể tăng throughput trên phần cứng hỗ trợ. Tuy nhiên:

- Softmax và phép cộng tích lũy có thể cần xử lý ổn định số.
- Một số backend có ràng buộc dtype.
- Kết quả có sai khác số học so với float32.
- Mixed precision giảm bytes/element, không tự thay đổi bậc O(N²) của attention dense.

## 11. KV cache, MQA và GQA trong autoregressive inference

Khi sinh token từng bước, decoder tự hồi quy không cần tính lại Key và Value của toàn bộ token trước ở mỗi bước nếu chúng được lưu trong **KV cache**. Ở bước mới, mô hình chỉ tạo Q/K/V cho token mới, nối K/V mới vào cache rồi attention query hiện tại lên toàn bộ cache.

KV cache làm giảm compute lặp lại nhưng bộ nhớ cache tăng theo chiều dài context.

Với batch B, số layer L, số KV heads H_kv, chiều head d và chiều dài cache T, bộ nhớ KV xấp xỉ:

$$
M_{\mathrm{KV}}\propto
2BLH_{\mathrm{kv}}Td\cdot\text{bytes per element}.
$$

Hệ số 2 là Key và Value.

### 11.1. Multi-Head Attention, MQA và GQA

- **MHA:** mỗi query head có key head và value head tương ứng.
- **MQA (Multi-Query Attention):** nhiều query head chia sẻ một KV head.
- **GQA (Grouped-Query Attention):** một nhóm query head chia sẻ một KV head; số KV head nằm giữa MHA và MQA.

Nếu H_kv giảm trong khi số query heads giữ nguyên, KV cache giảm tương ứng. Điều này đặc biệt hữu ích trong autoregressive decoding, nơi đọc cache có thể bị giới hạn bởi băng thông bộ nhớ.

GQA/MQA không tự làm attention prefill toàn cục có số cặp query-key giảm từ N² xuống tuyến tính. Chúng chủ yếu giảm số lượng key/value heads cần lưu và đọc trong cache, đồng thời thay đổi cấu trúc projection.

### 11.2. KV cache quantization

Có thể lưu cache bằng dtype ít bit hơn, ví dụ int8 hoặc dạng quantized khác, nhằm giảm dung lượng và băng thông. Cần scale/zero point hoặc quy tắc quantization phù hợp và đánh giá sai số tích lũy qua các bước sinh.

Quantization giảm dung lượng lưu trữ; nó không loại bỏ việc query phải tương tác với các key trong context nếu vẫn dùng global attention.

## 12. Bảng so sánh các nhóm phương pháp

| Nhóm | Ví dụ | Exact với global softmax attention? | Bộ nhớ attention | Chi phí attention điển hình | Đánh đổi chính |
|---|---|---|---|---|---|
| Fused exact attention | FlashAttention, SDPA fused kernel | Có | Tránh materialize N × N trong HBM | O(N²D) | Cần backend/hardware phù hợp |
| Local/window | Sliding window, Swin windows | Exact trong phạm vi cửa sổ | Gần O(Nw) score | O(NwD) | Giảm tương tác xa trực tiếp |
| Block sparse | Sparse block pattern | Exact trên pattern sparse | Theo số block hoạt động | Theo số cặp block | Cần pattern và kernel sparse |
| Kernel/linear | Performer, linear attention | Thường xấp xỉ hoặc kernel khác | Không cần N × N | O(NrD) | Sai số/khác kernel |
| Low-rank/landmark | Linformer, Nyström-style | Xấp xỉ | Theo N×k hoặc N×m | O(NkD) hoặc biến thể | Mất thông tin do nén |
| Hashing | Reformer LSH | Xấp xỉ/nhóm tương tự | Theo bucket | Có thể gần O(N log N) | Hashing và xử lý bucket phức tạp |
| Token reduction | Pooling, merging, pruning | Attention sau reduction là exact trên token còn lại | Theo N'² | O(N'²D) | Có thể bỏ mất token quan trọng |
| KV cache optimization | MQA/GQA, cache quantization | Không thay đổi công thức attention được dùng | Giảm cache KV | Decode vẫn đọc context đã lưu | Chủ yếu tối ưu autoregressive inference |

Các công thức là độ phức tạp điển hình, không phải cam kết latency. Đối với sparse và approximate attention, chất lượng phụ thuộc nhiệm vụ, pattern và cách huấn luyện.

## 13. Quy trình chọn kỹ thuật tối ưu

Trước khi thay kiến trúc, xác định nút thắt thực tế:

1. **Đo baseline:** context length, batch size, số head, head dimension, dtype, peak memory, tokens/second và latency.
2. **Xác định giai đoạn:** training, prefill hay autoregressive decode. Ba giai đoạn có bottleneck khác nhau.
3. **Nếu memory trung gian attention là nút thắt:** thử SDPA/FlashAttention hoặc fused kernel exact trước.
4. **Nếu compute N² là nút thắt:** cân nhắc local/window, block-sparse, linear/low-rank hoặc token reduction.
5. **Nếu KV cache là nút thắt:** đánh giá GQA/MQA, cache quantization, giới hạn context hoặc eviction policy.
6. **Nếu số token quá lớn:** xem patch size, pooling, merging, pruning, chunking hoặc hierarchical processing.
7. **Đánh giá chất lượng:** so với attention baseline bằng metric của nhiệm vụ, không chỉ so tốc độ.
8. **Kiểm tra tương thích:** dtype, mask, causal behavior, dropout, padding, gradient và backend.
9. **Benchmark trên phần cứng đích:** đồng bộ GPU, warmup, lặp nhiều lần và ghi peak allocated/reserved memory.
10. **Báo cáo đánh đổi:** quality, memory, FLOPs, latency, throughput và độ dài context.

### 13.1. Thiết kế benchmark

Khi đo thời gian CUDA, cần warmup và đồng bộ trước khi đọc đồng hồ:

~~~python
import time
import torch

def benchmark_cuda(fn, warmup=10, repeats=50):
    for _ in range(warmup):
        fn()
    torch.cuda.synchronize()

    start = time.perf_counter()
    for _ in range(repeats):
        fn()
    torch.cuda.synchronize()
    return (time.perf_counter() - start) / repeats
~~~

Ví dụ trên chỉ là khung đo thời gian. Benchmark thực tế cần tạo input giống production, giữ cùng dtype/shape/mask, kiểm soát concurrent workload, ghi GPU model và đo peak memory riêng. Không so sánh một lần chạy đầu tiên khi kernel còn đang khởi tạo hoặc compile.

### 13.2. Ablation gợi ý

| Thí nghiệm | Thay đổi | Đo lường |
|---|---|---|
| A | SDPA fused so với attention tường minh | Peak memory, latency, sai số output/gradient |
| B | Global so với local window | Quality, memory, throughput theo N |
| C | Các window size khác nhau | Chất lượng quan hệ dài hạn và compute |
| D | Linear/low-rank với các chiều r/k | Sai số, quality, memory và latency |
| E | Token pruning/merging ở các tỷ lệ | Quality theo số token còn lại |
| F | MHA so với GQA/MQA trong decode | KV cache size, decode tokens/second |

Không thay nhiều thành phần cùng lúc rồi quy kết kết quả cho một kỹ thuật. Giữ seed, dữ liệu, optimizer và ngân sách tương đương khi mục tiêu là so sánh kiến trúc.

## 14. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách xử lý |
|---|---|---|
| Gọi FlashAttention là linear attention | FlashAttention vẫn tính tương tác toàn cục N² | Phân biệt tối ưu IO/memory với giảm arithmetic complexity |
| Nghĩ attention mask dense tự giảm FLOPs | Kernel dense có thể vẫn tính các vị trí bị che | Dùng sparse kernel hoặc pattern được kernel khai thác |
| Cho rằng causal mask làm độ phức tạp tuyến tính | Số cặp tam giác vẫn là O(N²) | Dùng local/sparse hoặc phương pháp khác nếu cần giảm bậc |
| Dùng SDPA nhưng mặc định FlashAttention đã chạy | Backend có thể fallback | Profiling và ghi backend, dtype, GPU |
| Yêu cầu attention weights khi không cần | Có thể buộc materialize tensor lớn | Tắt need_weights hoặc dùng SDPA output-only |
| Chia chuỗi thành chunk nhưng gọi là exact global attention | Nếu chỉ nhìn trong chunk thì đã bỏ tương tác xa | Phân biệt query chunking exact với local chunk attention |
| Dùng linear attention mà không kiểm tra chất lượng | Phép kernel/approximation có thể thay đổi biểu diễn | Đánh giá metric và sai số so với baseline |
| Prune token quá sớm | Có thể loại thông tin hiếm hoặc đối tượng nhỏ | Đo quality theo tỷ lệ prune và vị trí prune |
| Dùng GQA để tuyên bố giảm prefill N² | GQA chủ yếu giảm KV heads/cache | Đo riêng prefill và decode |
| Quên tắt dropout trong SDPA inference | Kết quả suy luận vẫn ngẫu nhiên | Truyền dropout_p=0.0 khi eval |
| Chỉ báo FLOPs, không đo latency | Kernel launch, memory bandwidth và phần cứng ảnh hưởng lớn | Benchmark trên thiết bị đích |
| So sánh độ dài context khác nhau | Không cùng lượng công việc | Giữ N, batch, dtype và mask tương đương |

## 15. Bài tập tự kiểm tra

1. Với B=2, H=16 và N=4096, ma trận attention có bao nhiêu phần tử?
2. Nếu N tăng gấp đôi, số cặp query-key tăng bao nhiêu lần?
3. Vì sao FlashAttention có thể giảm bộ nhớ mà vẫn giữ chi phí tính toán bậc O(N²D)?
4. Online softmax cần duy trì những thống kê nào để gộp nhiều block key?
5. Với local attention cửa sổ w cố định, chi phí theo N tăng theo bậc nào?
6. Vì sao tạo dense boolean mask rồi dùng dense attention không bảo đảm tiết kiệm FLOPs?
7. Phân biệt local attention và linear attention.
8. Performer dùng feature map để thay đổi phép tính attention như thế nào?
9. Linformer giảm chiều nào của Key và Value?
10. Gradient checkpointing giảm bộ nhớ bằng cách đánh đổi điều gì?
11. MQA/GQA giúp giảm thành phần bộ nhớ nào trong autoregressive inference?
12. Một mô hình dùng causal mask nhưng vẫn có attention toàn cục. Độ phức tạp pairwise theo N là gì?
13. Nếu ảnh tăng gấp đôi chiều cao và chiều rộng, giữ nguyên patch size, số cặp global attention tăng khoảng bao nhiêu lần?
14. Hãy đề xuất kỹ thuật nếu hệ thống bị giới hạn bởi (a) attention activation memory trong training, (b) FLOPs của context dài, (c) KV cache khi decode.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. \(2\times16\times4096^2=536\,870\,912\) phần tử.
2. Tăng 4 lần vì \((2N)^2=4N^2\).
3. Nó xử lý score theo block và dùng online softmax, tránh ghi toàn bộ ma trận N×N vào HBM; nhưng vẫn xét các cặp query-key toàn cục.
4. Giá trị lớn nhất m, tổng exp đã chuẩn hóa l và tổng có trọng số value u; sau khi gộp, output bằng u/l.
5. \(O(NwD)\), gần tuyến tính theo N khi w cố định.
6. Mask chỉ che kết quả; kernel dense vẫn có thể thực hiện phép tính trên toàn ma trận.
7. Local attention bỏ các cặp xa theo pattern; linear attention đổi cách phân rã/xấp xỉ kernel để sắp xếp phép nhân theo hướng tránh ma trận N×N.
8. Nó ánh xạ query/key sang feature space hữu hạn để xấp xỉ kernel softmax và đổi thứ tự phép nhân với V.
9. Chiều sequence length của K và V được chiếu từ N xuống k.
10. Tính lại activation trong backward, đổi thêm compute lấy ít bộ nhớ lưu activation hơn.
11. Số KV heads trong cache; GQA/MQA giảm dung lượng Key/Value cần lưu và đọc.
12. Vẫn là \(O(N^2D)\) về bậc tính toán; causal có thể giảm hằng số nếu kernel tận dụng tam giác.
13. Số patch tăng khoảng 4 lần, số cặp tăng khoảng 16 lần.
14. (a) SDPA/FlashAttention hoặc checkpointing; (b) local/block-sparse, linear/low-rank hoặc giảm token; (c) GQA/MQA, KV cache quantization hoặc context/cache policy.

</details>

**Ghi nhớ:** FlashAttention giảm bộ nhớ trung gian và memory traffic nhưng vẫn tính exact global attention với chi phí pairwise bậc N². Local/sparse attention giảm số cặp thực sự được tính; linear/low-rank attention dùng xấp xỉ hoặc kernel khác; token reduction giảm N trước attention. GQA/MQA và quantization chủ yếu tối ưu KV cache khi decode. Hãy xác định đúng bottleneck, đo trên phần cứng đích và so sánh chất lượng cùng chi phí trước khi chọn phương pháp.
