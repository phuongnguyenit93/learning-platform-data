# Phân biệt tổng số tham số với số tham số kích hoạt cho mỗi token và đo chi phí bộ nhớ, tính toán, truyền dữ liệu của MoE

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích kiến trúc **Mixture of Experts (MoE)** và vai trò của router, expert, top-k routing, shared experts.
2. Phân biệt **tổng số tham số được lưu** với **số tham số được kích hoạt trên đường đi của một token**.
3. Tính số tham số của expert MLP, router và toàn bộ lớp MoE; mở rộng phép tính cho nhiều MoE layers.
4. Ước lượng MACs/FLOPs cho expert được chọn và phân biệt chi phí đó với chi phí attention, router và các phép toán phụ.
5. Ước lượng bộ nhớ trọng số, activation, optimizer, KV cache và bộ đệm giao tiếp; phân biệt bộ nhớ toàn cụm với bộ nhớ trên mỗi GPU.
6. Ước lượng lượng dữ liệu truyền giữa các expert-parallel ranks và giải thích ảnh hưởng của top-k, hidden size, dtype, token count và vị trí expert.
7. Phân tích load imbalance, expert capacity, token overflow và lý do FLOPs thấp chưa chắc latency thấp.
8. Dùng công thức và Python để ước lượng chi phí trước, sau đó thiết kế benchmark có thể so sánh được trên phần cứng triển khai.

Bài thuộc chương **Attention và Transformer** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. MoE là một cách mở rộng Transformer bằng nhiều expert có trọng số riêng, trong đó router chọn một số expert cho mỗi token. Cấu trúc này có thể tăng dung lượng tham số mà không buộc mọi token chạy qua toàn bộ expert, nhưng đổi lại đặt ra yêu cầu về bộ nhớ phân tán, cân bằng tải và giao tiếp giữa thiết bị.

> **Nguyên tắc quan trọng:** Tổng số tham số trả lời mô hình có bao nhiêu trọng số cần lưu hoặc phân phối. Số tham số kích hoạt trên mỗi token mô tả phần trọng số tham gia đường tính toán của token theo một quy ước đếm cụ thể. Hai con số này không thay thế cho MACs/FLOPs, peak memory, latency hay network traffic.

## 1. MoE giải quyết bài toán gì?

Một Transformer dense truyền thống thường áp dụng cùng một mạng feed-forward (FFN) lên mọi token ở mỗi layer. Khi tăng hidden size hoặc intermediate dimension, dung lượng biểu diễn và chi phí tính toán đều tăng.

MoE thay FFN dense ở một số layer bằng một tập expert. Mỗi expert là một mạng con, thường là FFN/MLP có cấu trúc tương tự nhưng bộ trọng số riêng. Một **router/gating network** tính điểm cho các expert rồi chọn một hoặc một vài expert để xử lý mỗi token.

Với \(E\) expert và top-k routing:

- Mỗi token được router đánh giá trên \(E\) expert.
- Router chọn \(k\) expert có điểm cao nhất, thường với \(k\ll E\).
- Token được gửi tới các expert được chọn.
- Kết quả expert được kết hợp theo trọng số routing rồi đưa về luồng Transformer.

Vì chỉ một phần expert được chạy cho từng token, MoE có thể có tổng số tham số rất lớn nhưng số tham số expert hoạt động trên một token nhỏ hơn nhiều so với tổng số tham số expert.

### 1.1. Luồng xử lý một token

~~~mermaid
flowchart TD
    X["Hidden state của token"] --> R["Router: score E experts"]
    R --> K["Chọn top-k experts"]
    K --> D["Dispatch token tới experts"]
    D --> E1["Expert 1"]
    D --> E2["Expert 2"]
    D --> EN["Expert được chọn khác"]
    E1 --> C["Kết hợp output theo routing weights"]
    E2 --> C
    EN --> C
    C --> Y["Hidden state sau MoE"]
~~~

Đây là sơ đồ khái niệm. Trong triển khai expert parallelism, token có thể phải đi qua mạng tới GPU đang chứa expert; việc dispatch và combine thường được tổ chức thành các phép all-to-all.

### 1.2. Dense FFN và sparse MoE

| Đặc điểm | Dense FFN | Sparse MoE |
|---|---|---|
| Mạng FFN cho mỗi token | Một FFN chung | Một hoặc một số expert được chọn |
| Số bộ trọng số FFN | Một | Nhiều expert độc lập |
| Tham số lưu trữ | Thấp hơn nếu cùng kích thước mỗi FFN | Tăng theo số expert |
| Tính toán FFN mỗi token | Chạy FFN dense | Chạy top-k expert và router |
| Phân phối tải | Tương đối đều theo token | Có thể lệch giữa expert |
| Giao tiếp phân tán | Tùy tensor/pipeline parallelism | Có thể thêm all-to-all dispatch/combine |

MoE thường thay thế FFN trong một số layer; attention vẫn là phần dense và được thực thi cho các token theo kiến trúc Transformer. Vì vậy, không thể lấy tỷ lệ expert được kích hoạt để suy ra tỷ lệ FLOPs của toàn mô hình.

## 2. Router, expert và top-k routing

### 2.1. Router tạo điểm cho expert

Gọi hidden state của một token là:

\[
x\in\mathbb{R}^{d},
\]

với \(d\) là model dimension. Một router tuyến tính đơn giản có ma trận:

\[
W_r\in\mathbb{R}^{E\times d}.
\]

Điểm routing:

\[
s=W_rx+b_r,\qquad s\in\mathbb{R}^{E}.
\]

Có thể biến điểm thành xác suất bằng softmax:

\[
p_i=\frac{\exp(s_i)}{\sum_{j=1}^{E}\exp(s_j)}.
\]

Router chọn tập expert \(S(x)\) gồm \(k\) expert có score cao nhất. Trọng số routing có thể được chuẩn hóa trong tập được chọn:

\[
\tilde p_i=\frac{p_i}{\sum_{j\in S(x)}p_j},
\quad i\in S(x).
\]

Đây là một dạng top-k gating minh họa. Một số implementation dùng cách chuẩn hóa hoặc biến thể routing khác, nên khi đọc model/config cần xác minh đúng thuật toán.

### 2.2. Expert FFN

Một expert nhận vector \(x\) và trả vector có cùng chiều \(d\). Với FFN hai phép chiếu:

\[
\operatorname{FFN}(x)=W_2\,\sigma(W_1x+b_1)+b_2,
\]

trong đó intermediate dimension là \(m\):

\[
W_1\in\mathbb{R}^{m\times d},\qquad
W_2\in\mathbb{R}^{d\times m}.
\]

Nếu bỏ bias, một expert có:

\[
\boxed{P_{\mathrm{expert}}=2dm.}
\]

Với FFN kiểu SwiGLU, thường có ba phép chiếu:

\[
\operatorname{SwiGLU}(x)=
W_{\mathrm{down}}\left(
\operatorname{SiLU}(W_{\mathrm{gate}}x)
\odot W_{\mathrm{up}}x
\right).
\]

Khi các projection không có bias:

\[
\boxed{P_{\mathrm{expert,SwiGLU}}=3dm.}
\]

SwiGLU có ba ma trận trọng số lớn nên số tham số khác FFN hai phép chiếu cùng \(d,m\). Phải xác định loại expert FFN trước khi ước lượng.

### 2.3. Shared experts

Một số MoE có thêm một hoặc nhiều **shared experts** được chạy cho mọi token, ngoài các routed experts. Khi đó:

- Routed experts chỉ chạy nếu router chọn.
- Shared experts luôn được dùng theo thiết kế.
- Số tham số shared expert thuộc tổng model parameters và cũng thuộc phần active path mỗi token.

Không được nhầm shared expert với router hay với dense attention/FFN. Khi tính phải ghi riêng để tránh đếm thiếu hoặc đếm hai lần.

## 3. Tổng số tham số và số tham số kích hoạt trên mỗi token

### 3.1. Tổng số tham số được lưu

Xét một MoE layer có:

- \(P_{\mathrm{dense}}\): các tham số luôn có trong mô hình ngoài routed experts và router, theo quy ước đã chọn.
- \(E\): số routed experts.
- \(P_{\mathrm{expert}}\): số tham số của một routed expert.
- \(P_{\mathrm{router}}\): số tham số router.
- \(P_{\mathrm{shared}}\): tổng tham số của các shared experts.

Tổng số tham số:

\[
\boxed{
P_{\mathrm{total}}
=P_{\mathrm{dense}}+E P_{\mathrm{expert}}
+P_{\mathrm{router}}+P_{\mathrm{shared}}.
}
\]

Với nhiều MoE layers:

\[
\boxed{
P_{\mathrm{total}}
=P_{\mathrm{dense}}
+\sum_{\ell=1}^{L_{\mathrm{MoE}}}
\left(E_\ell P_{\mathrm{expert},\ell}
+P_{\mathrm{router},\ell}
+P_{\mathrm{shared},\ell}\right).
}
\]

Nếu các expert không cùng kích thước, thay \(E_\ell P_{\mathrm{expert},\ell}\) bằng tổng tham số của từng expert ở layer đó.

### 3.2. Số tham số kích hoạt trên mỗi token

Với top-k routing, một token chỉ đi qua \(k\) routed experts trong mỗi MoE layer. Nếu các expert cùng kích thước:

\[
\boxed{
P_{\mathrm{active/token}}
=P_{\mathrm{dense,path}}+P_{\mathrm{router}}
+kP_{\mathrm{expert}}+P_{\mathrm{shared}}.
}
\]

Ở đây \(P_{\mathrm{dense,path}}\) là các tham số dense tham gia vào đường xử lý token theo quy ước đếm. Với nhiều MoE layers:

\[
P_{\mathrm{active/token}}
=P_{\mathrm{dense,path}}
+\sum_{\ell=1}^{L_{\mathrm{MoE}}}
\left(P_{\mathrm{router},\ell}
+\sum_{i\in S_\ell(x)}P_{\mathrm{expert},\ell,i}
+P_{\mathrm{shared},\ell}\right).
\]

Nếu mọi expert bằng nhau và mỗi layer dùng cùng top-k:

\[
P_{\mathrm{active/token}}
=P_{\mathrm{dense,path}}
+\sum_{\ell=1}^{L_{\mathrm{MoE}}}
\left(P_{\mathrm{router},\ell}
+kP_{\mathrm{expert},\ell}
+P_{\mathrm{shared},\ell}\right).
\]

**Lưu ý về quy ước:** embedding, output projection, normalization, router, shared experts và weight tying có thể được tính khác nhau giữa các báo cáo. Ví dụ, embedding lookup chỉ truy cập hàng tương ứng token, còn output projection có thể dùng toàn bộ ma trận vocabulary để tính logits. Hãy công bố rõ các thành phần được tính trong \(P_{\mathrm{dense,path}}\) và không so sánh hai con số active parameters nếu quy ước khác nhau.

### 3.3. Ví dụ số: nhiều tham số nhưng chỉ kích hoạt một phần

Giả sử một MoE layer có:

- Model dimension \(d=4096\).
- SwiGLU intermediate dimension \(m=14336\).
- \(E=64\) routed experts.
- Top-k \(=2\).
- Không dùng bias trong expert/router để phép tính dễ theo dõi.
- Các phần dense luôn hoạt động ngoài layer này có \(P_{\mathrm{dense,path}}=8.000.000.000\) tham số.

Một expert SwiGLU có:

\[
\begin{aligned}
P_{\mathrm{expert}}
&=3dm\\
&=3\times4096\times14336\\
&=\boxed{176.160.768}.
\end{aligned}
\]

Tổng tham số của 64 experts:

\[
64\times176.160.768
=\boxed{11.274.289.152}.
\]

Router tuyến tính có:

\[
P_{\mathrm{router}}=dE=4096\times64=262.144.
\]

Tổng số tham số theo quy ước ví dụ:

\[
\begin{aligned}
P_{\mathrm{total}}
&=8.000.000.000\\
&\quad+11.274.289.152+262.144\\
&=\boxed{19.274.551.296}.
\end{aligned}
\]

Số tham số kích hoạt trên mỗi token:

\[
\begin{aligned}
P_{\mathrm{active/token}}
&=8.000.000.000\\
&\quad+2\times176.160.768+262.144\\
&=\boxed{8.352.583.680}.
\end{aligned}
\]

Chỉ \(2/64=3,125\%\) số expert weights được chọn cho một token ở layer này. Nhưng active parameters của **toàn mô hình** vẫn khoảng 8,35B vì phần dense 8B luôn tham gia. Do đó không thể nói mô hình 19,27B chỉ chạy 3,125% tham số; tỷ lệ đó chỉ áp dụng cho phần routed experts.

### 3.4. Active parameters không có nghĩa là trọng số không được chọn biến mất

Trong batch hoặc một chuỗi dài, các token khác nhau có thể chọn các expert khác nhau. Qua nhiều token, hầu hết hoặc toàn bộ experts đều có thể được dùng. Vì vậy:

- Tổng weights cần được lưu/phân phối vẫn gồm tất cả experts.
- Active parameters/token chỉ mô tả số trọng số được chọn cho một token cụ thể hoặc theo một quy ước trung bình.
- Số experts hoạt động trong toàn batch có thể lớn hơn \(k\), thậm chí bao gồm toàn bộ \(E\) experts.

Đây là khác biệt quan trọng khi ước lượng VRAM và dung lượng checkpoint.

## 4. Tính tham số của router và expert qua nhiều layer

### 4.1. Router parameters

Với router tuyến tính từ \(d\) chiều tới \(E\) experts:

\[
P_{\mathrm{router}}=dE
\]

nếu không bias; nếu có bias thì cộng thêm \(E\). Router vẫn cần tính score cho toàn bộ \(E\) experts, dù chỉ chọn top-k. Top-k không làm ma trận router nhỏ đi.

### 4.2. Expert parameters qua nhiều MoE layers

Nếu có \(L_{\mathrm{MoE}}\) layer giống nhau, mỗi layer có \(E\) experts cùng kích thước:

\[
P_{\mathrm{all\ experts}}
=L_{\mathrm{MoE}}E P_{\mathrm{expert}}.
\]

Số expert parameters active trên mỗi token qua các layer:

\[
P_{\mathrm{active\ experts/token}}
=L_{\mathrm{MoE}}kP_{\mathrm{expert}}.
\]

Nếu một số Transformer layers vẫn dùng dense FFN, tham số của chúng nằm trong \(P_{\mathrm{dense}}\) và được tính vào đường active của mọi token.

### 4.3. Những gì cần kiểm tra trong model config

- Số Transformer layers và số MoE layers thực sự.
- Expert count theo từng layer; có thể không giống nhau.
- Expert FFN type: GELU/ReLU, SwiGLU hay cấu trúc khác.
- Intermediate dimension của mỗi expert.
- Top-k, shared experts và router projection.
- Bias có bật không; có weight tying hay không.
- Có dense FFN layers xen kẽ MoE layers không.
- Có embedding/output head hoặc auxiliary modules cần tính riêng không.

Không nhân số expert của một layer với toàn bộ số Transformer layers nếu chỉ một phần layer là MoE.

## 5. Tham số kích hoạt và FLOPs là hai đại lượng khác nhau

Active parameters đếm các trọng số tham gia vào đường tính toán theo một quy ước. FLOPs/MACs đếm số phép toán thực hiện. Hai đại lượng có liên quan nhưng không đồng nhất.

Với một expert SwiGLU, bỏ bias và activation cost:

- Gate projection: \(dm\) MACs/token.
- Up projection: \(dm\) MACs/token.
- Down projection: \(md\) MACs/token.

Tổng:

\[
\operatorname{MACs}_{\mathrm{expert/token}}=3dm.
\]

Với top-k experts:

\[
\boxed{
\operatorname{MACs}_{\mathrm{experts/token}}
=3kdm.
}
\]

Router tuyến tính cần xấp xỉ:

\[
\operatorname{MACs}_{\mathrm{router/token}}=dE.
\]

Theo quy ước 1 MAC = 2 FLOPs:

\[
\operatorname{FLOPs}_{\mathrm{experts/token}}
\approx6kdm.
\]

Chưa tính đầy đủ:

- Softmax/top-k selection và routing metadata.
- SwiGLU activation, elementwise multiplication và weighted combination.
- Attention Q/K/V/O projections và attention score/value products.
- Normalization, residual, embedding và output projection.
- Padding do expert capacity, token dispatch/combine và các phép copy.

### 5.1. Ví dụ FLOPs của expert trong ví dụ số

Với \(d=4096\), \(m=14336\), \(k=2\):

\[
\begin{aligned}
\operatorname{MACs}_{\mathrm{experts/token}}
&=3\times2\times4096\times14336\\
&=\boxed{352.321.536\ \text{MACs/token}}.
\end{aligned}
\]

Theo quy ước 2 FLOPs/MAC:

\[
\operatorname{FLOPs}_{\mathrm{experts/token}}
\approx704.643.072.
\]

Router cần thêm \(4096\times64=262.144\) MACs/token theo phép nhân ma trận tuyến tính đơn giản. Đây chỉ là chi phí của một MoE layer; toàn Transformer còn attention và các layer khác.

### 5.2. Attention vẫn tốn chi phí

MoE thường làm sparse phần FFN, không tự động làm sparse attention. Trong decoder Transformer:

- Prefill xử lý nhiều token cùng lúc; self-attention có tương tác giữa các vị trí trong chuỗi.
- Decode sinh từng token; token mới cần attention tới KV cache của các token trước.
- Q/K/V/O projections vẫn chạy theo kiến trúc dense.

Do đó, khi sequence length dài, attention và KV cache có thể là phần chi phí đáng kể ngay cả khi FFN đã dùng MoE. Không được lấy active expert parameters làm đại diện cho toàn bộ inference FLOPs.

## 6. Ước lượng bộ nhớ trọng số

Nếu mô hình có \(P\) tham số và mỗi tham số được lưu bằng \(b\) bytes:

\[
\boxed{M_{\mathrm{weights}}=P\times b.}
\]

Một số kích thước phổ biến:

| Dtype | Bytes/parameter thường dùng để ước lượng |
|---|---:|
| FP32 | 4 |
| FP16 | 2 |
| BF16 | 2 |
| INT8 | 1 |
| INT4 | 0,5 (chưa tính scale/zero-point và metadata) |

Đây là ước lượng dung lượng thô. Quantization thực tế còn có scale, zero-point, padding, alignment và một số tensor giữ ở độ chính xác cao hơn.

### 6.1. Ví dụ dung lượng weights

Với tổng số tham số ví dụ \(P_{\mathrm{total}}\approx19,275\) tỷ:

- BF16: khoảng \(19,275\times2=38,55\) GB theo đơn vị thập phân.
- FP32: khoảng \(77,10\) GB.
- INT8 lý tưởng: khoảng \(19,27\) GB, chưa tính metadata và tensor không quantize.

38,55 GB tương đương khoảng 35,9 GiB. Cần ghi rõ GB (10^9 bytes) hay GiB (2^30 bytes), vì hai đơn vị không giống nhau.

### 6.2. Dung lượng active parameters không phải dung lượng model cần lưu

Nếu lấy active parameters/token khoảng 8,353B và nhân BF16, ta được dung lượng tương đương khoảng 16,7 GB trọng số được dùng trên đường đi của một token. Nhưng con số này **không có nghĩa** có thể chỉ cấp 16,7 GB bộ nhớ để chạy mô hình.

Router có thể chọn bất kỳ expert nào trong 64 experts ở các token khác nhau. Do đó hệ thống phải:

- Giữ tất cả expert weights trong bộ nhớ của cụm thiết bị; hoặc
- Offload một phần experts sang CPU/host memory hoặc storage, chấp nhận chi phí nạp/di chuyển; hoặc
- Dùng một cơ chế phân phối/định tuyến chuyên biệt để đảm bảo expert được chọn có thể truy cập.

Active parameters/token hữu ích để ước lượng compute và số weights được truy cập theo token, nhưng không thay cho tổng dung lượng weights phải phục vụ.

## 7. Bộ nhớ huấn luyện: weights, gradients, optimizer và activations

Trong training, peak memory không chỉ là weights. Có thể gồm:

\[
M_{\mathrm{train}}\approx
M_{\mathrm{weights}}+
M_{\mathrm{gradients}}+
M_{\mathrm{optimizer}}+
M_{\mathrm{activations}}+
M_{\mathrm{workspace}}+
M_{\mathrm{communication}}.
\]

### 7.1. Gradients và optimizer states

Với Adam/AdamW, optimizer thường lưu hai moment cho mỗi tham số. Một ước lượng thô cho training có thể gồm:

- Weights ở BF16/FP16: khoảng 2 bytes/parameter.
- Gradients: khoảng 2–4 bytes/parameter tùy dtype và implementation.
- Hai optimizer moments FP32: khoảng 8 bytes/parameter.
- Master weights FP32 nếu dùng: thêm khoảng 4 bytes/parameter.

Như vậy, có thể gặp 16 bytes/parameter hoặc hơn trong một cấu hình mixed precision cụ thể, nhưng đây không phải hằng số chung cho mọi framework, optimizer, sharding và precision policy. Với ZeRO/FSDP hoặc optimizer sharding, trạng thái được phân chia giữa ranks.

### 7.2. Activations

Activation memory phụ thuộc:

- Batch size và số token trong batch.
- Hidden dimension.
- Số layer cần giữ activation cho backward.
- Số expert nhận token và capacity/padding.
- Checkpointing/recomputation.
- Dtype và layout tensor.

Trong MoE, token có thể được copy/dispatch tới expert, có buffer cho từng expert và buffer để combine output. Vì vậy, activation/buffer memory không chỉ là tensor hidden state ban đầu.

### 7.3. KV cache khi inference

Với decoder-only Transformer, KV cache là bộ nhớ cho key và value của các token trước. Ước lượng đơn giản:

\[
\boxed{
M_{\mathrm{KV}}=
2LBTn_{\mathrm{kv}}d_{\mathrm{head}}b
}
\]

bytes, trong đó:

- \(L\): số attention layers.
- \(B\): batch size hoặc số sequence đang chạy.
- \(T\): số token đã lưu trong cache.
- \(n_{\mathrm{kv}}\): số KV heads.
- \(d_{\mathrm{head}}\): dimension mỗi head.
- \(b\): bytes cho mỗi phần tử cache.
- Hệ số 2 là hai tensor K và V.

MoE FFN không trực tiếp loại bỏ KV cache; nếu số attention layers và cấu hình attention giữ nguyên, KV cache vẫn cần được tính riêng.

## 8. Phân phối expert weights trên nhiều GPU

Vì tổng expert weights có thể rất lớn, MoE thường dùng **expert parallelism (EP)**: các experts khác nhau được đặt trên các GPU/ranks khác nhau.

Ví dụ, 64 experts được phân phối tương đối đều trên 8 EP ranks, mỗi rank quản lý khoảng 8 experts. Router trên rank nguồn chọn experts; token được chuyển tới rank sở hữu expert tương ứng.

### 8.1. Tổng bộ nhớ cụm và bộ nhớ từng rank

Nếu expert weights chia đều trên \(N_{\mathrm{EP}}\) ranks và không replication:

\[
M_{\mathrm{expert/rank}}\approx
\frac{E P_{\mathrm{expert}}b}{N_{\mathrm{EP}}}.
\]

Đây chỉ là phần expert weights. Mỗi GPU còn có thể chứa:

- Dense Transformer weights hoặc một phần được tensor-parallel sharding.
- Router weights.
- Activations, KV cache, communication buffers và workspace.
- Optimizer states/gradients trong training.

Tổng dung lượng weights toàn cụm không giảm chỉ vì chia ra nhiều GPU; mỗi rank chỉ giữ một phần. Nếu expert replication hoặc imbalance xảy ra, dung lượng thực tế mỗi rank sẽ khác phép chia đều.

### 8.2. EP, TP và PP khác nhau

| Parallelism | Chia phần nào? | Giao tiếp điển hình |
|---|---|---|
| Data Parallelism (DP) | Bản sao model xử lý batch khác nhau. | Gradient all-reduce hoặc sharded equivalent. |
| Tensor Parallelism (TP) | Ma trận/tensor của một layer chia giữa GPU. | All-reduce, all-gather hoặc reduce-scatter. |
| Pipeline Parallelism (PP) | Các layer/model stages chia theo thiết bị. | Activation gửi giữa stages. |
| Expert Parallelism (EP) | Experts chia giữa ranks. | All-to-all dispatch/combine token. |

Một hệ thống MoE có thể kết hợp EP với TP, PP và DP. Khi báo chi phí, phải ghi world size từng loại và topology thiết bị.

## 9. Đo chi phí truyền dữ liệu của MoE

Trong expert parallelism, token có thể cần rời GPU đang xử lý phần trước để đến GPU chứa expert được chọn. Quy trình thường có hai lượt chính:

1. **Dispatch:** gửi hidden states của token đến expert owner.
2. **Combine:** expert trả output về rank nguồn để kết hợp theo routing weights.

Đây là phần giao tiếp all-to-all trong nhiều triển khai.

### 9.1. Ước lượng bytes cho dispatch và combine

Đặt:

- \(N\): tổng số token được routing trong một routing group (thường gần \(B\times T\), sau khi loại padding tùy implementation).
- \(k\): số expert được chọn mỗi token.
- \(d\): hidden dimension.
- \(b\): bytes mỗi phần tử activation.
- \(\rho\): tỷ lệ assignments phải truyền sang rank khác, từ 0 đến 1.

Mỗi assignment cần gửi một vector hidden size \(d\), rồi nhận một vector output cùng kích thước xấp xỉ. Lượng traffic activation forward tổng hợp gần đúng:

\[
\boxed{
V_{\mathrm{forward}}\approx
2\rho N k d b\ \text{bytes}.
}
\]

Hệ số 2 là dispatch và return/combine. Đây là ước lượng traffic cho activation; không bao gồm:

- Routing indices, weights và metadata.
- Padding do capacity hoặc alignment.
- Header/protocol overhead và collective algorithm.
- Backward communication trong training.
- Gradient/optimizer communication do DP/TP/PP.

Nếu mọi assignment đều ở local rank thì \(\rho\) gần 0 và không cần network transfer cho assignment đó. Nếu expert phân bố trên nhiều ranks, \(\rho\) tăng. Cách đếm aggregate bytes cũng cần được định nghĩa rõ: tổng bytes qua các link, bytes gửi từ một rank hay bytes trên một chiều.

### 9.2. Ví dụ traffic

Giả sử:

- \(N=128\) token trong routing group.
- \(k=2\).
- \(d=4096\).
- Activation BF16, \(b=2\) bytes.
- Mọi assignment đều remote, \(\rho=1\).

\[
\begin{aligned}
V_{\mathrm{forward}}
&=2\times128\times2\times4096\times2\\
&=\boxed{4.194.304\ \text{bytes}}\\
&\approx4\ \text{MiB}.
\end{aligned}
\]

Nếu chỉ 50% assignments phải sang rank khác, traffic ước lượng còn khoảng 2 MiB. Số liệu này chưa tính backward và overhead của all-to-all.

### 9.3. Vì sao top-k làm tăng communication?

Khi tăng \(k\):

- Số expert assignments mỗi token tăng.
- Số hidden vectors cần dispatch tăng.
- Số expert outputs cần combine tăng.
- Expert FFN compute cũng tăng gần tuyến tính theo \(k\), nếu các expert có cùng kích thước.

Top-k lớn có thể tăng chất lượng hoặc độ ổn định trong một số thiết kế, nhưng cũng tăng compute và traffic. Cần đo cùng lúc chất lượng, latency và network utilization.

## 10. Token load, expert capacity và load balancing

### 10.1. Số token trung bình trên mỗi expert

Với \(N\) token và top-k, tổng assignments là:

\[
A=Nk.
\]

Nếu phân phối đều trên \(E\) experts, số assignments trung bình mỗi expert:

\[
\boxed{\bar n_{\mathrm{expert}}=\frac{Nk}{E}.}
\]

Thực tế router có thể chọn một số expert nhiều hơn những expert khác. Trung bình bằng nhau không có nghĩa tải từng expert bằng nhau.

### 10.2. Capacity factor

Một số implementation đặt giới hạn số token tối đa mỗi expert nhận trong một routing group. Capacity minh họa:

\[
\boxed{
C=\left\lceil
\text{capacity factor}\times\frac{Nk}{E}
\right\rceil.
}
\]

Capacity factor lớn giảm khả năng token overflow nhưng tăng buffer/padding và memory. Capacity factor nhỏ tiết kiệm buffer nhưng có thể làm token bị drop hoặc reroute theo chính sách của implementation.

Ví dụ \(N=128\), \(k=2\), \(E=64\), capacity factor \(=1,25\):

\[
C=\left\lceil1,25\times\frac{128\times2}{64}\right\rceil
=\lceil5\rceil=5
\]

assignments cho mỗi expert trong routing group. Một số hệ thống tính capacity theo batch, sequence group hoặc microbatch khác nhau; cần đọc đúng cấu hình.

### 10.3. Load imbalance gây chậm như thế nào?

Nếu một expert nhận nhiều token hơn, GPU chứa expert đó có thể phải xử lý lâu hơn trong khi các GPU khác đã xong. Thời gian bước MoE thường bị chi phối bởi rank/expert chậm nhất, không chỉ bởi số token trung bình.

Hậu quả:

- Một số expert bận, một số expert nhàn.
- Buffer/capacity của expert nóng có thể đầy.
- Token bị drop, reroute hoặc chờ.
- All-to-all có thể bị ảnh hưởng bởi rank chậm.
- Throughput toàn cụm thấp dù tổng FLOPs lý thuyết không đổi.

### 10.4. Auxiliary load-balancing loss

Để tránh router luôn chọn một vài expert, quá trình train có thể thêm auxiliary loss khuyến khích phân phối token và router importance cân bằng hơn. Các công thức cụ thể khác nhau giữa kiến trúc; cần ghi:

- Metric/load statistic được dùng.
- Hệ số loss và cách chuẩn hóa.
- Có áp dụng theo layer hay toàn model.
- Tỷ lệ token overflow/drop và phân phối expert thực tế.

Không chỉ báo auxiliary loss thấp rồi kết luận tải đã cân bằng. Hãy đo assignments, token count và utilization của từng expert trong workload thật.

## 11. Ước lượng compute và traffic bằng Python

Đoạn code sau ước lượng một MoE layer có các expert SwiGLU cùng kích thước, không bias và một router tuyến tính. Dense parameters được truyền vào riêng để tránh đếm lẫn.

~~~python
import math


def estimate_moe_layer(
    d_model,
    d_ff,
    num_experts,
    top_k,
    dense_params,
    num_tokens,
    bytes_per_weight=2,
    bytes_per_activation=2,
    remote_fraction=1.0,
    capacity_factor=1.25,
    shared_experts=0,
):
    if not (1 <= top_k <= num_experts):
        raise ValueError("top_k phải nằm trong [1, num_experts]")
    if not (0.0 <= remote_fraction <= 1.0):
        raise ValueError("remote_fraction phải nằm trong [0, 1]")

    # SwiGLU: gate, up và down projections; giả định không bias.
    expert_params = 3 * d_model * d_ff
    router_params = d_model * num_experts
    shared_params = shared_experts * expert_params

    total_params = (
        dense_params
        + num_experts * expert_params
        + router_params
        + shared_params
    )
    active_params_per_token = (
        dense_params
        + top_k * expert_params
        + router_params
        + shared_params
    )

    router_macs_per_token = d_model * num_experts
    expert_macs_per_token = top_k * 3 * d_model * d_ff
    total_macs_per_token_for_moe_path = (
        router_macs_per_token + expert_macs_per_token
    )

    forward_network_bytes = (
        2
        * remote_fraction
        * num_tokens
        * top_k
        * d_model
        * bytes_per_activation
    )
    assignments_per_expert_average = (
        num_tokens * top_k / num_experts
    )
    expert_capacity = math.ceil(
        capacity_factor * assignments_per_expert_average
    )

    return {
        "expert_params_each": expert_params,
        "router_params": router_params,
        "total_params_including_dense": total_params,
        "active_params_per_token": active_params_per_token,
        "active_expert_fraction": top_k / num_experts,
        "expert_macs_per_token": expert_macs_per_token,
        "router_macs_per_token": router_macs_per_token,
        "moe_path_macs_per_token": total_macs_per_token_for_moe_path,
        "weight_bytes_total": total_params * bytes_per_weight,
        "forward_network_bytes": forward_network_bytes,
        "average_assignments_per_expert": assignments_per_expert_average,
        "capacity_per_expert": expert_capacity,
    }


result = estimate_moe_layer(
    d_model=4096,
    d_ff=14336,
    num_experts=64,
    top_k=2,
    dense_params=8_000_000_000,
    num_tokens=128,
    bytes_per_weight=2,       # BF16
    bytes_per_activation=2,   # BF16
    remote_fraction=1.0,
    capacity_factor=1.25,
)

for name, value in result.items():
    print(f"{name}: {value}")
~~~

Đây là phép ước lượng lý thuyết, không phải profiler. Nó giả định tất cả experts cùng kích thước, mỗi token được xử lý bởi đúng top-k experts, mọi assignments đều được giữ và không có bias. Nó không tính attention, activation functions, output head, padding thực tế, backward, network protocol overhead hoặc memory fragmentation.

## 12. Đo latency và throughput thực tế

FLOPs/MACs chỉ phản ánh lượng phép tính theo quy ước. Latency MoE còn phụ thuộc:

- Kích thước routing group và số token trên mỗi expert.
- Top-k, expert capacity và load imbalance.
- Expert weights có nằm trên GPU hiện tại hay cần truyền qua mạng.
- Bandwidth và latency của interconnect (NVLink, InfiniBand, Ethernet...).
- All-to-all implementation, collective library và topology.
- Kernel fusion, grouped GEMM, padding và utilization của GPU.
- Batch size, sequence length, prefill/decode, dtype và quantization.

### 12.1. Benchmark cần ghi

| Nhóm | Thông tin cần ghi |
|---|---|
| Model | Tổng params, active params/token theo quy ước, số MoE layers, experts/layer, top-k, shared experts. |
| Workload | Batch size, số token, sequence length, prefill hay decode, số request đồng thời. |
| Precision | BF16/FP16/FP8/INT8/INT4 và cách quantize. |
| Parallelism | Số GPU, EP/TP/PP/DP world size, expert placement. |
| Compute | MACs/FLOPs theo công cụ và quy ước, expert utilization. |
| Memory | Peak VRAM từng rank, weights, activations, KV cache, communication buffers. |
| Communication | Bytes all-to-all, thời gian dispatch/combine, link utilization. |
| Performance | Token/s, request/s, latency median và p95/p99, time-to-first-token. |
| Chất lượng | Metric validation/test, tỷ lệ overflow/drop, phân phối expert load. |

### 12.2. Đo đúng trên GPU phân tán

1. Warm-up đủ để khởi tạo kernel và communication collectives.
2. Đồng bộ thiết bị/ranks tại ranh giới đo phù hợp; tránh chỉ đo CPU launch time.
3. Đo toàn bộ đường đi: router, dispatch, expert compute, combine và các layer còn lại.
4. Thu thập peak memory và thời gian trên từng rank; rank chậm nhất thường quyết định latency.
5. Báo median, p95/p99 và throughput trên workload đại diện, không chỉ một batch thuận lợi.
6. Chạy nhiều lần với cùng model, sequence length, batch, dtype và topology khi so sánh.

Một microbenchmark chỉ đo GEMM của expert không đại diện cho latency toàn MoE vì bỏ qua router và all-to-all.

## 13. Vì sao ít active parameters chưa chắc chạy nhanh?

MoE có thể giảm số expert weights được nhân với mỗi token, nhưng vẫn có những nút thắt:

### 13.1. Communication-bound

Nếu expert nằm trên GPU khác, token phải được dispatch và output phải quay lại. Với batch nhỏ, chi phí khởi tạo all-to-all và latency mạng có thể lớn hơn thời gian tính expert.

### 13.2. Expert GEMM nhỏ

Khi mỗi expert nhận ít token, ma trận GEMM nhỏ và GPU không đạt utilization cao. Một dense FFN lớn có thể chạy hiệu quả hơn nhờ kernel được tối ưu tốt và batch lớn.

### 13.3. Load imbalance

Một expert quá tải khiến rank tương ứng trở thành straggler. Tổng MACs trung bình không cho biết mức chênh lệch tải giữa các expert.

### 13.4. Padding và capacity

Nếu expert capacity lớn hơn số token thực, buffer có thể chứa padding. Nếu capacity nhỏ, token có thể bị drop/reroute. Cả hai đều ảnh hưởng compute hữu ích và chất lượng.

### 13.5. Attention và KV cache vẫn tồn tại

MoE chỉ làm sparse phần được thay bằng experts. Attention, router, embeddings và các layer dense vẫn tiêu tốn compute/memory theo thiết kế.

Vì vậy, lựa chọn MoE cần đo end-to-end latency và throughput trên phần cứng thực tế, không chỉ so active parameters hoặc theoretical FLOPs.

## 14. Các biến thể MoE và ảnh hưởng đến chi phí

| Biến thể | Đặc điểm | Ảnh hưởng cần đo |
|---|---|---|
| Top-1 routing | Mỗi token chọn một expert. | Ít assignments và traffic hơn, phụ thuộc chất lượng routing. |
| Top-2 routing | Mỗi token chọn hai experts. | Tăng compute/dispatch/combine; output thường kết hợp hai expert. |
| Shared experts | Một số expert chạy cho mọi token. | Tăng active parameters và compute nhưng tạo nhánh chung. |
| Expert parallelism | Experts đặt trên nhiều GPU. | Giảm expert weights mỗi GPU nhưng thêm all-to-all. |
| Expert replication | Nhân bản expert trên nhiều ranks. | Có thể giảm remote traffic/imbalance nhưng tăng bộ nhớ và đồng bộ weights. |
| Fine-grained experts | Nhiều expert nhỏ hơn. | Tăng lựa chọn routing; router/metadata/dispatch overhead có thể tăng. |
| Expert-choice routing | Expert chọn token thay vì token chọn expert trong một số thiết kế. | Thay đổi load balancing, capacity và cách tính token assignment. |

Không có một cấu hình top-k hoặc expert count tốt nhất cho mọi tác vụ. Cần cân nhắc chất lượng, tổng weights, active compute, traffic, capacity và phần cứng.

## 15. Thiết kế thí nghiệm so sánh MoE

Khi so sánh dense Transformer và MoE hoặc hai cấu hình MoE:

1. Giữ dataset, tokenizer, context length, optimizer, training tokens và tiêu chí checkpoint nhất quán.
2. Ghi rõ tổng params và active params/token cùng quy ước đếm.
3. Đo MACs/FLOPs cho cả attention, router, experts và các thành phần dense.
4. Đo memory trên từng GPU và tổng cụm; tách weights, optimizer, activations, KV cache và buffers nếu có thể.
5. Đo network bytes/time cho dispatch/combine, expert load distribution và token overflow.
6. Đo throughput và latency trên workload prefill/decode thực tế.
7. Đánh giá chất lượng trên cùng validation/test và báo nhiều seed hoặc khoảng bất định khi cần.

### 15.1. Ablation gợi ý

| Thí nghiệm | Thay đổi | Câu hỏi |
|---|---|---|
| A | Dense FFN baseline | Chất lượng/tốc độ tham chiếu ra sao? |
| B | MoE top-1 | Một expert/token có đủ không? |
| C | MoE top-2 | Chất lượng tăng bao nhiêu so với compute/traffic? |
| D | Tăng số experts, giữ top-k | Dung lượng tăng có cải thiện chất lượng mà không làm active compute tăng tương ứng không? |
| E | Thay capacity factor | Overflow và buffer utilization thay đổi thế nào? |
| F | Thay EP world size/placement | Communication và per-GPU memory thay đổi ra sao? |
| G | Thêm shared experts | Nhánh chung có cải thiện chất lượng và chi phí có chấp nhận được không? |

Khi tăng expert count, cần giữ rõ top-k. Nếu đồng thời tăng top-k, expert size và số MoE layers, không thể quy kết thay đổi chất lượng/latency cho riêng số experts.

## 16. Bài tập tự kiểm tra

### Bài 1 — Phân biệt total và active parameters

Một MoE layer có 16 experts, mỗi expert có 12 triệu tham số, router có 20 nghìn tham số, top-k = 2. Phần dense path có 500 triệu tham số và không có shared experts.

1. Tính tổng tham số của layer/model theo quy ước đã cho.
2. Tính active parameters/token.
3. Tỷ lệ expert parameters được kích hoạt trên mỗi token là bao nhiêu?
4. Vì sao không thể lấy active parameters/token để ước lượng đầy đủ bộ nhớ weights?

### Bài 2 — Tính tham số SwiGLU expert

Một expert SwiGLU có \(d=2048\), \(m=8192\), không bias.

1. Tính số tham số của một expert.
2. Nếu có 32 experts, tính tổng expert parameters.
3. Với top-k = 2, tính số expert parameters active/token.
4. Phân biệt số expert parameters active với active parameters toàn mô hình nếu dense path có 3 tỷ tham số.

### Bài 3 — Router parameters

Router tuyến tính nhận hidden size 4096 và tạo score cho 128 experts.

1. Tính số parameters nếu không bias.
2. Tính nếu có bias.
3. Top-k = 1 hay 4 có làm thay đổi số router parameters không? Vì sao?

### Bài 4 — MACs của expert FFN

Expert SwiGLU có \(d=1024\), \(m=4096\), top-k = 2.

1. Tính MACs expert/token.
2. Quy đổi FLOPs theo quy ước 2 FLOPs/MAC.
3. Nếu top-k tăng lên 4, phần expert MACs thay đổi thế nào?
4. Những thành phần Transformer nào chưa được tính?

### Bài 5 — Ước lượng memory

Một model có tổng 40 tỷ parameters và được lưu BF16.

1. Ước lượng dung lượng weights theo GB thập phân.
2. Đổi gần đúng sang GiB.
3. Nếu active parameters/token là 15 tỷ, vì sao không thể kết luận model chỉ cần bộ nhớ weights cho 15 tỷ tham số?
4. Kể thêm bốn thành phần bộ nhớ khi training hoặc inference.

### Bài 6 — Ước lượng communication

Một routing group có 256 tokens, top-k = 2, hidden size 2048, activation FP16 (2 bytes), remote fraction 0,5.

1. Tính forward traffic dispatch + combine theo công thức gần đúng.
2. Nếu top-k tăng lên 4 và các yếu tố khác giữ nguyên, traffic thay đổi thế nào?
3. Nêu ít nhất ba loại overhead chưa có trong phép tính.

### Bài 7 — Capacity và load balancing

Một MoE có 64 experts, routing group 512 tokens, top-k = 2, capacity factor = 1,25.

1. Tính số assignments trung bình trên mỗi expert nếu phân phối đều.
2. Tính capacity theo công thức minh họa.
3. Nếu một expert nhận gấp ba lần mức trung bình, điều gì có thể xảy ra?
4. Nêu hai chỉ số cần theo dõi để đánh giá load balance.

### Bài 8 — Thiết kế benchmark MoE

Một nhóm muốn so sánh MoE top-1 và top-2 trên 8 GPU.

1. Liệt kê các thông tin model/config cần khóa.
2. Nêu các metric compute, memory và communication cần đo.
3. Vì sao cần báo p95 latency và peak memory từng rank?
4. Làm thế nào phân biệt lợi ích từ routing với khác biệt do batch size hoặc network topology?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** Expert weights tổng \(=16\times12=192\) triệu. Tổng parameters \(=500+192+0,02=692,02\) triệu. Active/token \(=500+2\times12+0,02=524,02\) triệu. Tỷ lệ expert weights active \(=2/16=12,5\%\). Tất cả 16 experts vẫn cần được lưu/phân phối vì token khác có thể chọn expert khác.

**Bài 2.** Một expert \(=3\times2048\times8192=50.331.648\) tham số. 32 experts \(=1.610.612.736\). Top-2 active expert parameters \(=100.663.296\). Active toàn mô hình theo quy ước ví dụ \(=3.000.000.000+100.663.296+P_{\mathrm{router}}\); cần cộng router và shared experts nếu có.

**Bài 3.** Không bias: \(4096\times128=524.288\). Có bias: 524.416. Top-k thay số experts được chọn nhưng router vẫn tạo score cho 128 experts nên số router parameters không đổi.

**Bài 4.** MACs \(=3\times2\times1024\times4096=25.165.824\) MAC/token. FLOPs xấp xỉ 50.331.648. Top-k 4 làm expert MACs tăng gấp đôi. Chưa tính router, attention, normalization, activation, residual, embedding/output head và communication.

**Bài 5.** BF16 weights \(=40\times10^9\times2=80\) GB, tương đương khoảng 74,5 GiB. Tất cả experts có thể được chọn qua các token khác nhau nên vẫn phải lưu/phân phối tổng weights. Thành phần khác: gradients, optimizer states, activations, KV cache, communication buffers, workspace.

**Bài 6.** \(V=2\times0,5\times256\times2\times2048\times2=2.097.152\) bytes, xấp xỉ 2 MiB. Top-k 4 làm traffic gần gấp đôi thành 4 MiB. Chưa tính metadata, padding/capacity, collective overhead, backward traffic và protocol overhead.

**Bài 7.** Assignments trung bình \(=512\times2/64=16\). Capacity \(=\lceil1,25\times16\rceil=20\). Expert nóng có thể overflow, drop/reroute token hoặc làm rank đó chậm hơn. Theo dõi token count/utilization từng expert, overflow/drop rate và độ lệch max/mean.

**Bài 8.** Khóa model/checkpoint, dataset/tokenizer, context, batch/token count, top-k, expert count/size, capacity, dtype, EP/TP/PP/DP, placement và network topology. Đo active/total params, MACs/FLOPs, token/s, latency median/p95/p99, peak VRAM từng rank, all-to-all bytes/time, expert utilization và overflow. p95 phản ánh tail latency; peak từng rank phát hiện bottleneck/imbalance. Dùng cùng workload và topology, chỉ thay top-k, chạy warm-up, nhiều lần và ghi đầy đủ config.

</details>

## 17. Checklist trước khi báo cáo chi phí MoE

- [ ] Đã xác định chính xác MoE layers và số experts trong từng layer.
- [ ] Đã ghi expert architecture, hidden/intermediate dimensions, bias và shared experts.
- [ ] Đã ghi top-k và thuật toán router/routing weights.
- [ ] Total parameters bao gồm tất cả experts; không chỉ cộng experts được chọn trong một batch.
- [ ] Active parameters/token có quy ước rõ về dense path, router, embeddings, output head và shared experts.
- [ ] MACs/FLOPs được tính riêng cho router, expert FFN, attention và các thành phần khác.
- [ ] Weight memory dùng dtype thực tế và phân biệt GB/GiB.
- [ ] Đã tính gradients, optimizer states, activations, KV cache và communication buffers khi phù hợp.
- [ ] Đã ghi EP/TP/PP/DP world size, expert placement và replication.
- [ ] Đã ước lượng hoặc đo dispatch/combine traffic; ghi remote fraction và đơn vị bytes.
- [ ] Đã đo expert load distribution, capacity, overflow/drop và utilization.
- [ ] Đã benchmark end-to-end latency, throughput, peak memory từng rank và network time trên workload triển khai.
- [ ] So sánh dense/MoE/top-k giữ cùng dữ liệu, batch, sequence length, precision và phần cứng.

**Kết luận:** MoE tách dung lượng mô hình khỏi lượng expert computation cho mỗi token bằng cách lưu nhiều experts nhưng chỉ kích hoạt top-k experts theo router. Vì thế, **total parameters** quyết định quy mô weights cần lưu/phân phối; **active parameters/token** mô tả phần weights trên đường đi của token; **FLOPs/MACs** mô tả lượng phép tính; còn **memory, latency và communication** phải được đo theo cách triển khai thực tế. Một báo cáo MoE đầy đủ cần nêu cả bốn khía cạnh, cùng expert load, capacity và cấu hình parallelism, thay vì chỉ công bố một con số tham số.
