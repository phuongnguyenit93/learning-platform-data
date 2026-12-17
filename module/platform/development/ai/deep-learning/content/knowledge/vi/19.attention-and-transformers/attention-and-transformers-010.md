# Ảnh hưởng của sequence length đến chi phí bộ nhớ và tính toán

Trong Transformer, **sequence length** $T$ là số token hoặc vị trí mà mô hình xử lý trong một lần forward. Khi $T$ tăng, chi phí không chỉ tăng theo số token: self-attention đầy đủ phải tính tương tác giữa nhiều cặp vị trí, khiến phần attention tăng xấp xỉ theo **bình phương độ dài chuỗi**. Bộ nhớ cho attention, activation khi huấn luyện và KV cache khi sinh tự hồi quy cũng tăng theo những quy luật khác nhau.

Bài học thuộc chương **Attention và Transformer** của mô-đun **AI_DEEP_LEARNING**. Mô-đun tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Sequence length vì thế không chỉ là một tham số của NLP: nó còn được quyết định bởi patch size của ảnh, frame/hop của âm thanh, số frame video và cách chia cửa sổ chuỗi thời gian.

Hiểu đúng ảnh hưởng của $T$ giúp ước lượng GPU memory, chọn batch size và context window, thiết kế mô hình long-context, giải thích giới hạn throughput/latency và tránh benchmark sai. Cần phân biệt **chi phí lý thuyết của attention**, **bộ nhớ thực tế do kernel triển khai**, **chi phí huấn luyện** và **chi phí sinh từng token**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định sequence length trong văn bản, ảnh, âm thanh, video và chuỗi thời gian.
2. Giải thích vì sao attention đầy đủ có chi phí tính toán bậc hai theo $T$.
3. Phân biệt chi phí attention với projection Q/K/V, output projection và feed-forward network.
4. Ước lượng bộ nhớ của attention matrix, activation và KV cache.
5. Tính tác động của việc tăng context length, resolution hoặc batch size lên tài nguyên.
6. Giải thích FlashAttention, local/sparse attention và các kỹ thuật xử lý chuỗi dài.
7. Thiết kế benchmark và lựa chọn context length theo chất lượng, memory, throughput và latency.

## 2. Sequence length là gì?

Sequence length, ký hiệu $T$, là số vị trí trong chuỗi sau khi dữ liệu được chuyển thành biểu diễn mà Transformer xử lý. Nó không nhất thiết bằng số ký tự, số pixel hoặc số giây của dữ liệu thô.

| Loại dữ liệu | Một vị trí/token có thể đại diện cho | Yếu tố quyết định $T$ |
| --- | --- | --- |
| Văn bản | Subword, byte hoặc token | Tokenizer, độ dài văn bản, special tokens |
| Ảnh | Patch hoặc vùng ảnh | Chiều cao, chiều rộng, patch size |
| Âm thanh | Frame phổ, chunk hoặc audio token | Thời lượng, hop length, codec/tokenizer |
| Video | Patch của một frame hoặc frame token | Số frame, frame sampling, resolution, patch size |
| Chuỗi thời gian | Một timestep hoặc một đoạn được mã hóa | Số bước, sampling rate, windowing |

Với batch có $B$ chuỗi, tensor thường có dạng:

$$
X\in\mathbb R^{B\times T\times d},
$$

trong đó $d$ là hidden dimension/model dimension. Trong attention nhiều head:

$$
d=H d_h,
$$

với $H$ là số attention heads và $d_h$ là head dimension. Khi so sánh chi phí theo $T$, cần ghi rõ $B$, $d$, $H$, dtype và số layer vì chúng cũng ảnh hưởng tài nguyên.

### Sequence length và context window

**Context window** là số token tối đa mô hình có thể tiếp nhận trong một lần xử lý theo cấu hình đang dùng. Nó có thể bao gồm prompt, nội dung hội thoại, special tokens và phần output đã sinh được giữ trong context.

Context window lớn hơn cho phép mô hình truy cập nhiều thông tin hơn, nhưng không bảo đảm chất lượng tăng tương ứng. Mô hình có thể không sử dụng hiệu quả mọi token; dữ liệu dài hơn cũng có thể chứa nhiễu hoặc thông tin không liên quan.

### Token count không bằng số từ

Tokenizer có thể chia một từ thành nhiều subword, hoặc biểu diễn ký tự/ngôn ngữ khác nhau với số token khác nhau. Code, văn bản đa ngôn ngữ, số và chuỗi ký hiệu có thể tạo token count khác đáng kể. Vì vậy, khi dự trù tài nguyên cho NLP, nên đo token count bằng đúng tokenizer của mô hình.

## 3. Vì sao self-attention tăng theo bình phương sequence length?

Với input $X\in\mathbb R^{B\times T\times d}$, self-attention tạo Query, Key và Value:

$$
Q=XW_Q,\qquad K=XW_K,\qquad V=XW_V.
$$

Trong một head, attention score giữa vị trí $i$ và $j$ là:

$$
s_{ij}=\frac{q_i^\top k_j}{\sqrt{d_h}}.
$$

Vì mỗi query có thể so sánh với mỗi key, số cặp vị trí là:

$$
T\times T=T^2.
$$

Ma trận score của một batch và nhiều head có shape:

$$
S\in\mathbb R^{B\times H\times T\times T}.
$$

Sau softmax và mask, trọng số attention được nhân với $V$ để tạo đầu ra. Do đó, cả phép tính $QK^\top$ và phép nhân attention với $V$ đều có thành phần tăng theo $T^2$.

### Ví dụ số lượng cặp vị trí

| Sequence length $T$ | Số cặp $T^2$ |
| ---: | ---: |
| 128 | 16.384 |
| 256 | 65.536 |
| 512 | 262.144 |
| 1.024 | 1.048.576 |
| 2.048 | 4.194.304 |
| 4.096 | 16.777.216 |
| 8.192 | 67.108.864 |

Khi tăng $T$ gấp đôi, số cặp vị trí tăng gấp bốn. Khi tăng $T$ gấp bốn, số cặp tăng gấp mười sáu. Đây là nguyên nhân chính khiến full self-attention trở nên đắt đỏ với chuỗi dài.

### Attention đầy đủ và causal attention

Với encoder bidirectional, một vị trí có thể attention tới mọi vị trí được phép, thường gồm cả hai phía. Với decoder causal, vị trí $t$ chỉ được nhìn các vị trí không vượt quá $t$.

Mask causal loại bỏ các kết nối tương lai về mặt ngữ nghĩa, nhưng nếu implementation vẫn dùng ma trận dense $T\times T$, số phần tử lưu trữ/tính toán có thể vẫn cùng bậc $O(T^2)$. Một số kernel có thể khai thác cấu trúc tam giác để giảm công việc, nhưng không nên mặc định mọi causal mask tự động biến full attention thành tuyến tính.

## 4. Chi phí tính toán của một Transformer block

Chỉ nói “Transformer có chi phí $O(T^2)$” là chưa đủ. Một Transformer block còn có các phép chiếu tuyến tính và feed-forward network (FFN), thường tăng tuyến tính theo $T$ khi hidden dimension cố định.

Đặt:

- $B$: batch size.
- $T$: sequence length.
- $d$: model dimension.
- $H$: số head, $d_h=d/H$.
- $d_{\mathrm{ff}}$: hidden dimension của FFN.

Ước lượng số multiply-accumulate (MACs) cho một block attention chuẩn:

| Thành phần | MACs gần đúng | Tăng theo $T$ |
| --- | ---: | --- |
| Q, K, V projections | $3BTd^2$ | Tuyến tính |
| Output projection | $BTd^2$ | Tuyến tính |
| $QK^\top$ | $BT^2d$ | Bình phương |
| Attention weights nhân $V$ | $BT^2d$ | Bình phương |
| Hai lớp tuyến tính của FFN | $2BTd\,d_{\mathrm{ff}}$ | Tuyến tính |

Bỏ qua bias, normalization, activation, embedding và các chi tiết implementation, tổng gần đúng:

$$
\mathrm{MACs}_{\mathrm{block}}
\approx 4BTd^2+2BT^2d+2BTd\,d_{\mathrm{ff}}.
$$

Nếu $d_{\mathrm{ff}}=4d$:

$$
\mathrm{MACs}_{\mathrm{block}}
\approx 12BTd^2+2BT^2d.
$$

Quy ước phổ biến là một MAC tương đương khoảng hai FLOPs (một phép nhân và một phép cộng). Công cụ benchmark có thể dùng quy ước đếm khác, nên cần ghi rõ khi báo FLOPs.

### Thành phần nào chiếm ưu thế?

- Khi $T$ còn ngắn so với $d$, các projection và FFN có thể chiếm phần lớn compute.
- Khi $T$ tăng, thành phần attention $2BT^2d$ tăng nhanh và có thể trở thành phần đáng kể hoặc chiếm ưu thế.
- Tăng $d$ cũng làm projection và FFN đắt hơn; vì vậy không thể dự đoán chi phí chỉ từ $T$.
- Tăng số layer gần như nhân chi phí block theo số layer.

Điều này giải thích vì sao một mô hình context 2.000 token với hidden size lớn có thể đắt hơn mô hình context dài hơn nhưng hidden size nhỏ. Phải so sánh toàn bộ cấu hình.

### Cross-attention có hai độ dài

Trong encoder-decoder hoặc multimodal model, query và key/value có thể đến từ hai chuỗi khác nhau. Gọi $T_q$ là số query positions và $T_k$ là số key/value positions. Attention matrix có shape:

$$
B\times H\times T_q\times T_k,
$$

và chi phí tương tác cặp vị trí tăng theo:

$$
O(BT_qT_kd).
$$

Do đó, khi phân tích cross-attention, cần ghi cả hai độ dài; không thể luôn thay bằng $T^2$ nếu encoder và decoder có chiều dài khác nhau.

## 5. Ảnh hưởng của sequence length đến bộ nhớ

### Attention matrix

Một attention score/probability tensor dense có:

$$
N_{\mathrm{elements}}=BHT^2
$$

phần tử. Nếu mỗi phần tử chiếm $q$ byte:

$$
M_{\mathrm{attention}}
=BHT^2q\ \text{bytes}.
$$

Ví dụ, với $B=8$, $H=16$, $T=4096$ và giả sử tensor được lưu bằng FP16/BF16 (2 byte mỗi phần tử):

$$
8\times16\times4096^2\times2
=4.294.967.296\ \text{bytes}
=4\ \text{GiB}.
$$

Đây là **một tensor** score hoặc probability theo giả định trên, cho một layer. Nếu implementation đồng thời giữ nhiều tensor trung gian và cần lưu gradient, memory thực tế có thể cao hơn đáng kể. Nếu tensor dùng FP32, cùng số phần tử cần khoảng 8 GiB.

### Activation tuyến tính theo sequence length

Các tensor Q/K/V, residual stream và activation FFN có số phần tử gần tuyến tính theo $T$:

- Q, K, V: mỗi tensor có dạng $B\times T\times d$.
- Residual/hidden activation: thường có dạng $B\times T\times d$.
- FFN intermediate: có thể có dạng $B\times T\times d_{\mathrm{ff}}$.

Huấn luyện nhiều layer phải lưu activation cần thiết cho backward, trừ khi dùng recomputation/checkpointing. Do đó, tổng memory phụ thuộc số layer, batch, hidden dimension, FFN dimension, dtype, attention kernel và chiến lược lưu activation.

### Padding làm tăng chi phí không cần thiết

Nếu các chuỗi trong batch có độ dài $T_1,\ldots,T_B$ nhưng đều được pad tới $T_{\max}$, dense attention có thể xử lý tensor theo $T_{\max}$ cho mọi mẫu. Số cặp lý tưởng theo từng chuỗi là:

$$
\sum_{i=1}^{B}T_i^2,
$$

trong khi batch padded có thể tạo ma trận với:

$$
BT_{\max}^2
$$

phần tử. Mức sử dụng attention hữu ích tương đối có thể ước lượng:

$$
\rho_{\mathrm{attn}}
=\frac{\sum_iT_i^2}{BT_{\max}^2}.
$$

Ví dụ, batch có độ dài 256, 512, 768 và 1024 nhưng tất cả pad tới 1024 sẽ có nhiều vùng padding. **Length bucketing** (gom các chuỗi có độ dài gần nhau), batch theo token budget hoặc variable-length attention có thể giảm phần tính toán lãng phí.

Mask giúp mô hình không sử dụng padding về mặt ngữ nghĩa, nhưng không phải mọi kernel đều bỏ qua toàn bộ compute của vùng padding. Cần kiểm tra implementation.

## 6. Tăng sequence length làm thay đổi compute và memory thế nào?

Giả sử giữ $B$, $d$, $H$, số layer và dtype cố định:

| Thay đổi $T$ | Thành phần tuyến tính theo $T$ | Thành phần attention theo $T^2$ |
| --- | ---: | ---: |
| $T\rightarrow2T$ | ×2 | ×4 |
| $T\rightarrow3T$ | ×3 | ×9 |
| $T\rightarrow4T$ | ×4 | ×16 |
| $T\rightarrow8T$ | ×8 | ×64 |

Đây là tỷ lệ cho các thành phần tương ứng, không phải tỷ lệ tổng compute của toàn mô hình. Tổng compute có cả phần tuyến tính và bậc hai.

### Ví dụ: tăng context từ 2.048 lên 8.192

Tăng sequence length gấp 4:

- Q/K/V và FFN activation theo vị trí tăng khoảng 4 lần.
- Số cặp attention tăng 16 lần.
- Attention matrix dense tăng 16 lần phần tử.
- Batch size có thể phải giảm để vừa GPU memory.
- Thời gian prefill thường tăng mạnh; throughput theo token có thể giảm.

Vì vậy, hỗ trợ context 8K không chỉ là đổi `max_position_embeddings` hoặc cấu hình tokenizer. Cần bảo đảm positional method, attention implementation, memory budget, training data và recipe đều hỗ trợ chiều dài đó.

## 7. Sequence length trong các modality

### Văn bản

Với văn bản, $T$ phụ thuộc tokenizer và nội dung. Một đoạn 1.000 từ không nhất thiết có 1.000 token. Code, ngôn ngữ có cách phân tách từ khác nhau và văn bản chứa nhiều ký hiệu có thể có token count cao.

Các lựa chọn giảm $T$:

- Dùng tokenizer phù hợp để tránh phân mảnh quá mức.
- Loại bỏ nội dung trùng lặp hoặc không liên quan bằng preprocessing có kiểm soát.
- Chia tài liệu thành chunk với overlap phù hợp.
- Dùng retrieval để đưa vào context các đoạn liên quan thay vì nối toàn bộ tài liệu.

Rút ngắn token bằng cách xóa nội dung có thể làm mất bằng chứng quan trọng; cần đánh giá chất lượng theo tác vụ.

### Ảnh và Vision Transformer

Với ảnh kích thước $H_{\mathrm{img}}\times W_{\mathrm{img}}$ được chia thành patch vuông cạnh $P$ (giả sử hai chiều chia hết cho $P$):

$$
T=\frac{H_{\mathrm{img}}}{P}
\times
\frac{W_{\mathrm{img}}}{P}.
$$

Nếu có class token hoặc register tokens, cần cộng số token bổ sung tương ứng.

Ví dụ với patch size 16:

| Độ phân giải ảnh | Patch grid | Số patch tokens |
| --- | --- | ---: |
| 224 × 224 | 14 × 14 | 196 |
| 448 × 448 | 28 × 28 | 784 |
| 896 × 896 | 56 × 56 | 3.136 |

Tăng mỗi chiều ảnh gấp đôi làm số patch tokens gấp bốn và số cặp attention gấp mười sáu. Đây là lý do tăng resolution của ViT có thể làm memory/compute tăng nhanh.

### Âm thanh

Với biểu diễn spectrogram, sequence length gần bằng số frame:

$$
T\approx\frac{\text{duration}}{\text{hop length}}.
$$

Nếu âm thanh dài 10 giây và hop length 10 ms, số frame xấp xỉ 1.000 (bỏ qua khác biệt do cách padding và số frame biên). Giảm hop length giúp giữ chi tiết thời gian nhưng làm $T$ tăng; tăng hop length giảm chi phí nhưng có thể mất sự kiện ngắn.

Audio tokenizer/neural codec có thể chuyển âm thanh thành token rời rạc; khi đó token rate quyết định $T$. Cần ghi sample rate, frame rate/hop hoặc codec token rate khi so sánh.

### Video

Nếu mỗi frame được chia thành $P_h\times P_w$ patch, sequence length có thể gần:

$$
T=F_{\mathrm{frames}}
\times\frac{H_{\mathrm{img}}}{P_h}
\times\frac{W_{\mathrm{img}}}{P_w},
$$

chưa tính special tokens. Video kết hợp nhiều frame và patch nên có thể tạo sequence rất dài. Giảm frame rate, tăng patch size hoặc dùng factorized/spatiotemporal attention là các cách kiểm soát chi phí, nhưng đều có trade-off về thông tin thời gian và không gian.

### Chuỗi thời gian

Với chuỗi cảm biến có tần suất lấy mẫu $r$ mẫu/giây trong cửa sổ dài $D$ giây:

$$
T=rD
$$

nếu mỗi sample là một token. Có thể gộp nhiều bước thành patch/chunk, downsample hoặc dùng temporal convolution trước Transformer. Những cách này giảm token count nhưng cần bảo toàn sự kiện ngắn và căn chỉnh thời gian của target.

## 8. KV cache và bộ nhớ khi sinh tự hồi quy

Trong autoregressive decoding, mô hình sinh token mới dựa trên prefix đã có. Nếu không lưu trạng thái attention của các token trước, mô hình phải tính lại key/value của prefix ở mỗi bước. **KV cache** lưu Key và Value đã tính để token mới chỉ cần tạo query mới và attention tới cache.

Với:

- $L$: số Transformer layers.
- $B$: batch size.
- $H_{\mathrm{KV}}$: số KV heads.
- $T$: số token đang lưu trong cache.
- $d_h$: head dimension.
- $q$: số byte mỗi phần tử cache.

Bộ nhớ KV cache xấp xỉ:

$$
M_{\mathrm{KV}}
=2LBH_{\mathrm{KV}}Td_hq\ \text{bytes}.
$$

Hệ số 2 là hai tensor Key và Value.

Với Multi-Head Attention thông thường, $H_{\mathrm{KV}}=H$ và $Hd_h=d$, do đó:

$$
M_{\mathrm{KV}}\approx2LBTdq.
$$

Khác với attention matrix $O(T^2)$, KV cache tăng **tuyến tính theo số token đã lưu**.

### Ví dụ tính KV cache

Giả sử model có 32 layers, batch size 1, 32 KV heads, head dimension 128, context 8.192 tokens và cache FP16:

$$
M_{\mathrm{KV}}
=2\times32\times1\times32\times8192\times128\times2
=4\ \text{GiB}.
$$

Đây chỉ là KV cache; còn phải dành memory cho weights, activation tạm, workspace của kernel, logits và các thành phần runtime.

### Multi-Query và Grouped-Query Attention

Multi-Query Attention (MQA) dùng ít KV heads (thường một KV head) cho nhiều query heads. Grouped-Query Attention (GQA) chia query heads thành nhóm và dùng chung KV heads trong từng nhóm.

Nếu giữ $d_h$ và số layer không đổi, giảm $H_{\mathrm{KV}}$ từ 32 xuống 8 làm KV cache giảm khoảng 4 lần. Trong ví dụ trên, cache giảm từ 4 GiB xuống khoảng 1 GiB.

GQA/MQA giảm memory bandwidth và cache footprint, nhưng cần đánh giá chất lượng, throughput và hỗ trợ kernel trên phần cứng cụ thể. Không phải mọi cấu hình MHA đều có thể đổi sang GQA mà không huấn luyện hoặc chuyển đổi weights phù hợp.

### Prefill và decode có chi phí khác nhau

- **Prefill:** xử lý prompt/context ban đầu. Full self-attention thực hiện tương tác giữa các token prompt, nên có thành phần $O(T^2d)$.
- **Decode:** sinh từng token. Với KV cache, token mới attention tới các key/value đã lưu; chi phí attention cho một token tăng gần tuyến tính theo chiều dài context hiện tại.

Nếu sinh thêm $N$ token từ prompt dài $T_0$, phần attention decode tích lũy có bậc gần:

$$
O\left(Ld\left(NT_0+N^2\right)\right),
$$

bỏ qua hệ số và các phép chiếu/FFN theo token. Do đó, latency của từng token có thể tăng khi context/cache dài lên, dù không phải tính lại toàn bộ attention matrix của prefix.

KV cache tiết kiệm phép tính lặp lại nhưng chiếm bộ nhớ tăng theo context length. Khi phục vụ nhiều request đồng thời, cache của mọi sequence trong batch cùng cộng dồn; continuous batching và paged KV cache giúp quản lý phân mảnh/đặt chỗ cache hiệu quả hơn.

## 9. Các cách xử lý chuỗi dài

Không có kỹ thuật nào loại bỏ miễn phí chi phí của ngữ cảnh dài. Mỗi cách giảm compute hoặc memory đều có giả định và trade-off.

| Kỹ thuật | Ý tưởng | Đặc tính và đánh đổi |
| --- | --- | --- |
| FlashAttention | Tính attention theo block/tile, tránh materialize toàn bộ score matrix trong HBM | Attention chính xác theo công thức, giảm memory traffic/footprint trung gian; phép tính tương tác đầy đủ vẫn bậc hai theo $T$ |
| Local/window attention | Mỗi token chỉ nhìn cửa sổ $w$ lân cận | Chi phí gần $O(Twd)$; có thể bỏ phụ thuộc xa trực tiếp |
| Sparse/block-sparse attention | Chỉ tính các block được chọn | Giảm số kết nối nếu pattern thưa; chất lượng phụ thuộc pattern |
| Dilated attention | Chọn vị trí cách quãng theo cấu trúc | Mở rộng vùng quan sát với ít kết nối hơn; có thể bỏ sót chi tiết |
| Linear/kernelized attention | Biến đổi phép tính để tránh tạo ma trận $T\times T$ | Có thể đạt tuyến tính theo $T$ với feature dimension cố định; thường thay đổi xấp xỉ/đặc tính toán tử |
| Chunking | Chia chuỗi thành đoạn, xử lý từng đoạn | Giảm peak memory; có nguy cơ mất ngữ cảnh giữa chunk |
| Sliding window + overlap | Xử lý các cửa sổ chồng lấn | Giữ ngữ cảnh cục bộ; cần hợp nhất output và tránh tính lặp quá nhiều |
| Retrieval-augmented context | Truy xuất đoạn liên quan thay vì đưa toàn bộ tài liệu | Giảm token đưa vào model; chất lượng phụ thuộc retrieval và khả năng tìm đúng bằng chứng |
| Recurrent memory | Nén/truyền thông tin từ chunk trước sang chunk sau | Giảm context trực tiếp; bộ nhớ nén có thể làm mất chi tiết |
| Token/patch merging | Gộp các token ít quan trọng hoặc tương đồng | Giảm $T$; có thể làm mất chi tiết định vị hoặc thông tin hiếm |

### FlashAttention không biến full attention thành tuyến tính

FlashAttention là thuật toán triển khai attention theo block để giảm việc ghi/đọc ma trận attention lớn từ bộ nhớ GPU. Nó tránh lưu toàn bộ ma trận $T\times T$ ở HBM cùng lúc và có thể giảm đáng kể memory footprint/traffic.

Tuy vậy, FlashAttention vẫn tính full attention theo công thức chính xác (trong giới hạn sai số số học của implementation), nên số tương tác query-key vẫn có bậc $O(T^2d)$. Nó giải quyết vấn đề memory traffic và materialization hiệu quả hơn; không làm biến mất quy luật bậc hai của phép tính full attention.

### Local attention và vùng phụ thuộc qua nhiều lớp

Nếu mỗi token chỉ attention tới $w$ vị trí lân cận, một layer có khoảng $O(Twd)$ tương tác thay vì $O(T^2d)$. Khi xếp nhiều layer, thông tin có thể truyền xa dần qua các cửa sổ lân cận. Tuy nhiên, điều đó khác với việc mọi token truy cập trực tiếp mọi vị trí trong một layer.

Có thể thêm global tokens hoặc các kết nối thưa để truyền thông tin xa. Cần đo xem pattern sparse có phù hợp cấu trúc dữ liệu và tác vụ không.

### Chunking và overlap

Chunking chia chuỗi thành các đoạn có độ dài giới hạn. Với chunk length $C$ và overlap $O$, các chunk kế tiếp giữ lại một phần ngữ cảnh trước đó. Overlap giúp giảm mất ngữ cảnh ở biên nhưng làm tăng token xử lý lặp lại.

Chunking đơn thuần không đảm bảo mô hình tổng hợp được mọi thông tin toàn cục. Nếu câu trả lời phụ thuộc vào quan hệ giữa hai đoạn xa, cần cơ chế tổng hợp cấp tài liệu, retrieval, memory hoặc bước reasoning trên các chunk.

## 10. Chọn sequence length và batch size

Trong huấn luyện, batch size và sequence length cùng quyết định memory. Nếu GPU memory là giới hạn, tăng $T$ có thể buộc giảm $B$, gradient accumulation hoặc activation footprint.

### Token budget

Thay vì chỉ cố định số mẫu mỗi batch, có thể đặt token budget:

$$
N_{\mathrm{tokens}}\approx B T_{\mathrm{effective}}.
$$

Với batch variable-length, token budget giúp tránh batch có tổng token quá lớn. Tuy nhiên, attention cost phụ thuộc gần tổng bình phương độ dài từng chuỗi, nên hai batch có cùng tổng token nhưng phân bố độ dài khác nhau vẫn có thể có compute khác.

Ví dụ:

- Batch A có 8 chuỗi, mỗi chuỗi 512 token.
- Batch B có 1 chuỗi 4.096 token.

Cả hai có 4.096 token tổng cộng, nhưng tổng cặp attention theo từng chuỗi lần lượt là $8\times512^2$ và $4096^2$; batch B có lượng tương tác attention lớn hơn nhiều nếu xử lý độc lập theo sequence.

### Chọn batch theo giới hạn memory

Quy trình thực tế:

1. Xác định context length mục tiêu theo phân bố dữ liệu và tác vụ.
2. Chạy forward/backward thử ở batch nhỏ, đo peak memory.
3. Tăng batch hoặc sequence length từng bước để xác định giới hạn ổn định.
4. Nếu cần, dùng mixed precision, activation checkpointing hoặc efficient attention kernel.
5. Điều chỉnh gradient accumulation để đạt effective batch phù hợp.
6. Ghi rõ số token mỗi optimizer update, số updates và throughput.

Gradient accumulation tăng batch hiệu dụng mà không cần giữ toàn bộ microbatches trong memory cùng lúc, nhưng không làm giảm compute tổng cần thiết cho cùng số token đã xử lý. Nó cũng có thể thay đổi dynamics nếu scheduler, normalization hoặc batch-dependent layers không được điều chỉnh.

### Truncation và packing

- **Truncation:** cắt chuỗi vượt quá giới hạn. Cần xác định cắt đầu/cuối hay chọn đoạn liên quan; có thể làm mất thông tin cần dự đoán.
- **Packing:** ghép nhiều chuỗi ngắn vào một sequence để giảm padding. Phải dùng attention mask/segment boundary đúng để token của mẫu này không nhìn nhầm token của mẫu khác, trừ khi chủ ý cho phép.
- **Bucketing:** nhóm chuỗi có độ dài gần nhau để giảm padding waste.

Không dùng truncation một cách âm thầm. Nên báo tỷ lệ mẫu bị cắt, số token trung bình/tối đa và ảnh hưởng lên metric theo độ dài.

## 11. Đo memory, latency và throughput

Benchmark sequence length phải kiểm soát các yếu tố:

- Batch size, sequence length thực và padding length.
- Model dimension, số heads, số layers và FFN dimension.
- Dtype (FP32, FP16, BF16), attention backend và KV cache.
- Hardware, driver, framework và phiên bản kernel.
- Training hay inference; prefill hay decode.
- Warmup, synchronization, số lần đo và cách tổng hợp.

### Đo peak memory bằng PyTorch

Ví dụ đơn giản cho một lần forward/backward trên CUDA:

```python
import torch

device = "cuda"
model = model.to(device).train()
batch = batch.to(device)

torch.cuda.synchronize()
torch.cuda.reset_peak_memory_stats(device)

optimizer.zero_grad(set_to_none=True)
output = model(batch)
loss = loss_fn(output, targets.to(device))
loss.backward()
optimizer.step()

torch.cuda.synchronize()
peak_bytes = torch.cuda.max_memory_allocated(device)
print(f"Peak allocated: {peak_bytes / 1024**3:.2f} GiB")
```

Đây là peak memory allocated của tiến trình PyTorch trong vùng đo; nó không nhất thiết bằng toàn bộ VRAM mà hệ thống hoặc driver đang sử dụng. Cần warmup trước benchmark chính thức và đo nhiều cấu hình. Nếu optimizer state chưa được khởi tạo trước lần đo đầu, lần đầu có thể có peak khác các lần sau.

### Ước lượng attention matrix và KV cache

```python
def gibibytes(num_bytes):
    return num_bytes / (1024 ** 3)


# Một attention score/probability tensor dense, giả sử FP16.
batch_size = 8
num_heads = 16
sequence_length = 4096
bytes_per_element = 2

attention_bytes = (
    batch_size
    * num_heads
    * sequence_length
    * sequence_length
    * bytes_per_element
)
print("One attention tensor:", gibibytes(attention_bytes), "GiB")

# KV cache cho GQA: 32 layers, 8 KV heads, head_dim 128, FP16.
num_layers = 32
kv_heads = 8
head_dim = 128
cache_length = 8192
kv_bytes = (
    2
    * num_layers
    * batch_size
    * kv_heads
    * cache_length
    * head_dim
    * bytes_per_element
)
print("KV cache:", gibibytes(kv_bytes), "GiB")
```

Ước lượng này chỉ tính tensor được nêu trong công thức. Nó không bao gồm model weights, residual/FFN activations, gradient, optimizer state, CUDA workspace hoặc memory fragmentation.

### Dùng scaled dot-product attention

PyTorch cung cấp API scaled dot-product attention; backend được chọn tùy thiết bị, dtype, shape và mask:

```python
import torch
import torch.nn.functional as F

batch_size = 2
num_heads = 8
sequence_length = 1024
head_dim = 64

q = torch.randn(
    batch_size, num_heads, sequence_length, head_dim,
    device="cuda", dtype=torch.float16,
)
k = torch.randn_like(q)
v = torch.randn_like(q)

out = F.scaled_dot_product_attention(
    q, k, v,
    is_causal=True,
)
print(out.shape)
```

API có thể sử dụng fused/efficient backend khi điều kiện phù hợp, nhưng không nên mặc định mọi input đều chạy FlashAttention. Khi benchmark, hãy ghi backend thực tế nếu cần so sánh implementation.

### Đo prefill và decode riêng

Trong mô hình sinh tự hồi quy:

- Đo prefill với nhiều prompt lengths (ví dụ 512, 1.024, 2.048, 4.096).
- Đo decode tokens/second với KV cache đã bật.
- Đo latency token đầu tiên (time to first token) và inter-token latency.
- Thử batch size/concurrency khác nhau để xem cache memory và throughput.
- Báo median và p95/p99 nếu là dịch vụ trực tuyến.

Gộp prefill và decode thành một con số latency duy nhất có thể che khuất bottleneck thực sự.

## 12. Ví dụ phân tích tăng độ dài chuỗi

Giả sử một Transformer có cùng batch size, hidden dimension, số heads và số layers; chỉ thay sequence length:

| Cấu hình | $T$ | Attention pair count | Linear activation scale | Attention matrix scale |
| --- | ---: | ---: | ---: | ---: |
| A | 1.024 | 1.048.576 | 1× | 1× |
| B | 2.048 | 4.194.304 | 2× | 4× |
| C | 4.096 | 16.777.216 | 4× | 16× |
| D | 8.192 | 67.108.864 | 8× | 64× |

Nếu cấu hình A vừa GPU với batch size 16, không thể kết luận cấu hình D cũng vừa với batch size 16. Cần đo memory thật hoặc dùng ước lượng theo từng thành phần, sau đó thử batch nhỏ hơn.

### Quyết định theo giới hạn triển khai

Ví dụ một dịch vụ yêu cầu:

- Context tối đa 8.192 token.
- KV cache dưới 2 GiB cho mỗi replica.
- Time-to-first-token dưới giới hạn SLA.
- Throughput tối thiểu cho số request đồng thời dự kiến.

Các hướng có thể đánh giá:

1. GQA/MQA để giảm số KV heads.
2. Quantization KV cache nếu runtime hỗ trợ và chất lượng chấp nhận được.
3. Giới hạn context hoặc dùng retrieval để giảm prompt tokens.
4. Paged KV cache/continuous batching để quản lý memory nhiều request.
5. Chọn model dimension/layer count phù hợp.
6. Dùng attention kernel tối ưu và đo trên đúng GPU.

Phải đo cả chất lượng đầu ra và các chỉ tiêu dịch vụ; chỉ đạt context window trên giấy không có nghĩa cấu hình đáp ứng SLA.

## 13. Các lỗi thường gặp

1. **Cho rằng mọi chi phí Transformer đều là $O(T^2)$:** projection và FFN thường tăng tuyến tính theo $T$ khi $d$ cố định.
2. **Cho rằng tăng $T$ gấp đôi chỉ làm compute gấp đôi:** phần attention đầy đủ tăng khoảng bốn lần.
3. **Nhầm FLOPs với memory:** compute và số byte lưu trữ là các đại lượng khác nhau.
4. **Tính attention memory mà quên batch và số heads:** tensor dense có $BHT^2$ phần tử.
5. **Cho rằng FP16 luôn giảm mọi memory một nửa:** weights, optimizer state và một số activation có thể dùng dtype khác.
6. **Cho rằng causal mask làm attention tuyến tính:** dense causal attention vẫn có thể giữ cấu trúc $T\times T$.
7. **Nghĩ FlashAttention loại bỏ chi phí bậc hai:** nó giảm memory materialization/traffic, còn full attention vẫn có tương tác bậc hai.
8. **Đồng nhất context window với số từ:** token count phụ thuộc tokenizer và special tokens.
9. **Bỏ qua patch size khi tăng resolution ảnh:** gấp đôi mỗi chiều có thể làm số patch tăng bốn lần.
10. **Bỏ qua padding waste:** batch có chuỗi dài ngắn khác nhau có thể tính nhiều vùng padding.
11. **Nghĩ KV cache tăng theo $T^2$:** KV cache chuẩn tăng tuyến tính theo số token lưu.
12. **Không tính số layer và KV heads trong cache:** hai yếu tố này nhân trực tiếp cache footprint.
13. **Đo prefill và decode chung:** không nhìn ra bottleneck prompt processing hoặc token generation.
14. **Dùng cùng tổng token để suy ra cùng attention compute:** phân bố độ dài từng chuỗi cũng ảnh hưởng tổng $T_i^2$.
15. **Truncation không ghi nhận:** mô hình có thể mất bằng chứng ở đầu/cuối chuỗi.
16. **Packing không chặn segment boundary:** token giữa hai mẫu có thể attention lẫn nhau.
17. **Benchmark không warmup/synchronize:** số đo CUDA có thể không phản ánh thời gian thực.

## 14. Bài tập tự luyện

### Bài A — Tỷ lệ attention

Một Transformer xử lý chuỗi 1.024 token. Nhóm tăng context lên 4.096 token, giữ batch, hidden size và số heads không đổi. Số cặp attention tăng bao nhiêu lần? Các projection/FFN theo vị trí tăng bao nhiêu lần?

### Bài B — Ước lượng attention memory

Một layer có batch size 4, 8 attention heads và sequence length 2.048. Ước lượng memory của một attention matrix dense nếu lưu mỗi phần tử bằng FP16 (2 byte). Kết quả tính theo GiB.

### Bài C — Vision Transformer

Một ảnh 224 × 224 được chia patch 16 × 16. Sau đó ảnh tăng lên 448 × 448, vẫn dùng patch size 16. Số patch tokens thay đổi thế nào? Số cặp attention thay đổi theo hệ số nào?

### Bài D — KV cache

Một decoder có 24 layers, batch size 2, 16 KV heads, head dimension 64, cache length 4.096 và dtype FP16. Tính KV cache theo công thức $2LBH_{\mathrm{KV}}Td_hq$; đổi kết quả sang GiB.

### Bài E — Padding waste

Một batch có bốn sequence lengths là 128, 256, 512 và 1.024, tất cả được pad tới 1.024. Tính $\rho_{\mathrm{attn}}=\sum_iT_i^2/(4T_{\max}^2)$. Giải thích vì sao bucketing có thể giúp.

### Bài F — Chọn kỹ thuật long-context

Một tác vụ cần nhận dạng mẫu cục bộ trong chuỗi cảm biến dài 20.000 bước, GPU memory hạn chế và không cần mọi vị trí tương tác trực tiếp với mọi vị trí. Hãy đề xuất hai kỹ thuật attention/sequence processing phù hợp và nêu trade-off.

### Bài G — Benchmark dịch vụ sinh token

Một mô hình có time-to-first-token tốt ở prompt ngắn nhưng inter-token latency tăng khi context dài. Hãy giải thích vai trò của KV cache và đề xuất ít nhất ba phép đo/biện pháp để xác định bottleneck.

### Đáp án tự đối chiếu

**A.** Context tăng 4 lần ($4096/1024=4$), số cặp attention tăng $4^2=16$ lần. Các projection/FFN theo vị trí tăng khoảng 4 lần nếu giữ các chiều khác cố định.

**B.** Số phần tử là $4\times8\times2048^2=134.217.728$. Với 2 byte/phần tử, cần 268.435.456 bytes, tương đương 0,25 GiB cho một tensor dense.

**C.** 224 ảnh có $14\times14=196$ patch. 448 ảnh có $28\times28=784$ patch, gấp 4 lần. Số cặp attention tăng $4^2=16$ lần (bỏ qua class/special tokens).

**D.** $2\times24\times2\times16\times4096\times64\times2=805.306.368$ bytes, tương đương 0,75 GiB. Đây là cache Key+Value, chưa gồm weights và memory khác.

**E.** Tổng bình phương lengths là $128^2+256^2+512^2+1024^2=1.392.640$. Mẫu số là $4\times1024^2=4.194.304$. Tỷ lệ xấp xỉ 0,332 (33,2%). Bucketing gom các chuỗi gần độ dài để giảm padding và số cặp vị trí bị tính lãng phí.

**F.** Có thể dùng local/window attention với cửa sổ phù hợp, hoặc chunking có overlap kết hợp pooling/recurrent memory giữa chunk. Local attention giảm tương tác trực tiếp nhưng có thể bỏ phụ thuộc xa; chunking giảm peak memory nhưng cần cơ chế hợp nhất ngữ cảnh và xử lý biên. Nếu mẫu cục bộ là trọng tâm, temporal convolution/TCN cũng là baseline đáng thử.

**G.** KV cache tránh tính lại key/value của prefix nhưng cache tăng tuyến tính theo context; token mới vẫn phải attention tới các vị trí đã cache, nên công việc và memory bandwidth mỗi bước tăng theo chiều dài context. Cần đo prefill latency theo prompt length, time-to-first-token, inter-token latency theo context length, tokens/second, peak KV memory và concurrency. Có thể kiểm tra GQA, cache quantization, paged cache, batching và giới hạn context/retrieval.

## 15. Checklist khi thiết kế mô hình có sequence length lớn

- [ ] Đo sequence length bằng đúng tokenizer/patchifier/audio tokenizer của mô hình.
- [ ] Ghi rõ context length có bao gồm special tokens và padding hay không.
- [ ] Ước lượng $BHT^2$ và attention compute trước khi chọn batch/context.
- [ ] Tính riêng projection, FFN và attention; không gộp mọi chi phí thành $O(T^2)$.
- [ ] Xác định dtype và số byte của attention/activation/cache.
- [ ] Đo peak memory forward/backward trên cấu hình thực.
- [ ] Kiểm tra padding waste và dùng bucketing/variable-length batching khi phù hợp.
- [ ] Với ảnh/video/audio, đánh giá tác động của resolution, patch/frame/hop rate lên $T$.
- [ ] Chọn full, local, sparse hoặc efficient attention theo cấu trúc phụ thuộc cần học.
- [ ] Phân biệt FlashAttention giảm memory traffic với thuật toán attention tuyến tính/xấp xỉ.
- [ ] Tính KV cache theo layers, batch, KV heads, head dimension và dtype.
- [ ] Đo prefill và decode riêng, có/không có KV cache theo đúng mục tiêu.
- [ ] Báo context length, batch, throughput, latency và peak memory trên phần cứng mục tiêu.
- [ ] Ghi tỷ lệ truncation, chunk overlap và cách hợp nhất kết quả nếu dùng chunking.
- [ ] Đánh giá chất lượng trên các nhóm độ dài, không chỉ metric trung bình.

**Kết luận:** Với full self-attention, sequence length làm số tương tác query-key tăng theo $T^2$, trong khi projection và FFN thường tăng tuyến tính theo $T$ nếu giữ hidden dimension cố định. Attention matrix dense có thể chiếm nhiều memory khi batch, số heads và context lớn; KV cache khi decode lại tăng tuyến tính theo số token, số layer và KV heads. Trong **AI_DEEP_LEARNING**, cần đo token count thực tế của từng modality, chọn attention/long-context strategy phù hợp và benchmark riêng training, prefill, decode, memory và throughput trước khi quyết định context window.
