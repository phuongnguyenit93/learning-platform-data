# Low-rank approximation và các dạng phân rã trọng số

> **Chương:** Nén mô hình  
> **Module:** AI_DEEP_LEARNING — thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích rank, numerical rank và low-rank approximation của ma trận trọng số.
2. Dùng Singular Value Decomposition (SVD) để tạo xấp xỉ hạng thấp và diễn giải sai số Frobenius/spectral.
3. Tính số tham số và MACs trước/sau khi phân rã một Linear layer.
4. Chọn rank dựa trên singular-value spectrum, ngân sách bộ nhớ và chất lượng validation.
5. Phân rã convolution kernel thành các phép tích chập nhỏ hơn và xác định điều kiện tương đương.
6. Phân biệt matrix factorization với CP, Tucker và Tensor Train decomposition.
7. Đánh giá ảnh hưởng của factorization đến parameters, FLOPs, activation memory và runtime.
8. Phân biệt low-rank approximation để nén mô hình với LoRA để học cập nhật hạng thấp.
9. Xây dựng và fine-tune các layer low-rank bằng PyTorch.
10. Thiết kế thí nghiệm so sánh chất lượng, kích thước, độ trễ và khả năng tổng quát hóa sau phân rã.

## 1. Vì sao phân rã trọng số có thể nén mô hình?

Một layer có thể lưu ma trận trọng số lớn nhưng các hàng hoặc cột của ma trận không hoàn toàn độc lập. Nếu ma trận gần như được tạo bởi một số ít hướng cơ sở, ta có thể biểu diễn nó bằng tích của các ma trận nhỏ hơn.

Ý tưởng **low-rank approximation** là thay ma trận W bằng một tích:

\[
W\approx AB,
\]

trong đó rank trung gian r nhỏ hơn nhiều so với hai chiều của W.

Nếu \(W\in\mathbb R^{m\times n}\), ta có thể chọn:

\[
A\in\mathbb R^{m\times r},\qquad
B\in\mathbb R^{r\times n}.
\]

Ma trận gốc có \(mn\) phần tử, còn hai factor có \(r(m+n)\) phần tử. Khi r đủ nhỏ, số tham số giảm. Phép nhân \(Wx\) cũng được thay bằng hai phép nhân nhỏ hơn:

\[
Wx\approx A(Bx).
\]

Cách làm này có thể giảm model size và số phép tính lý thuyết. Tuy nhiên, lợi ích thực tế phụ thuộc rank, shape, kernel, phần cứng và sai số mà tác vụ chấp nhận được.

### 1.1. Trực giác hình học

Mỗi cột của W có thể xem là một vector trong không gian m chiều. Nếu các vector này nằm gần một không gian con r chiều, ta chỉ cần lưu:
- Một cơ sở gồm r hướng.
- Hệ số biểu diễn mỗi cột theo các hướng đó.

Hai factor A và B lưu hai phần thông tin này. Rank thấp nghĩa là nhiều chiều có thể được biểu diễn gần đúng từ ít thành phần tiềm ẩn.

### 1.2. Ứng dụng

Low-rank decomposition có thể áp dụng cho:
- Fully connected layers lớn.
- Projection matrices trong Transformer.
- Attention và MLP weights.
- Embedding matrices.
- Convolution kernels.
- Một số tensor trong RNN và mô hình đa phương thức.

Không phải layer nào cũng phù hợp. Một ma trận có phổ singular values suy giảm chậm có thể cần rank cao để giữ chất lượng, khiến phần tiết kiệm nhỏ.

## 2. Rank và numerical rank

Rank của ma trận W là số chiều độc lập tuyến tính của hàng hoặc cột. Tương đương, rank là số singular values khác zero trong số học chính xác.

Nếu W có kích thước \(m\times n\), rank tối đa là:

\[
\operatorname{rank}(W)\le\min(m,n).
\]

### 2.1. Rank thấp chính xác

Nếu rank(W)=r, tồn tại A và B sao cho:

\[
W=AB
\]

với A có r cột và B có r hàng. Khi đó factorization không tạo sai số biểu diễn về mặt toán học.

### 2.2. Numerical rank

Trong tính toán thực tế, singular values rất nhỏ có thể bị xem là không đáng kể so với singular values lớn. Numerical rank phụ thuộc:
- Ngưỡng tương đối hoặc tuyệt đối.
- Precision.
- Nhiễu dữ liệu.
- Mức sai số chấp nhận được.

Một ma trận có full rank theo đại số vẫn có thể được xấp xỉ tốt bằng rank thấp.

### 2.3. Rank không trực tiếp nói lên chất lượng mô hình

Rank thấp của một layer có thể phù hợp nếu các hướng quan trọng được giữ lại. Nhưng giảm rank quá mạnh có thể loại bỏ thông tin quan trọng cho task.

Cần đánh giá rank cùng:
- Singular-value spectrum.
- Sensitivity của layer.
- Validation metrics.
- Các nhóm dữ liệu khó.
- Runtime trên thiết bị đích.

## 3. Singular Value Decomposition (SVD)

Với ma trận thực W kích thước \(m\times n\), SVD phân rã:

\[
W=U\Sigma V^\top.
\]

Trong đó:
- U có các left singular vectors.
- V có các right singular vectors.
- \(\Sigma\) là ma trận đường chéo chứa singular values \(\sigma_1\ge\sigma_2\ge\cdots\ge0\).

Với reduced SVD, có thể biểu diễn:

\[
W=U_k\Sigma_kV_k^\top,
\quad k=\min(m,n).
\]

Các singular values đo mức đóng góp của từng hướng trong phép biến đổi tuyến tính.

### 3.1. Truncated SVD

Giữ r singular values lớn nhất:

\[
W_r=U_r\Sigma_rV_r^\top.
\]

Đây là truncated SVD. Nó tạo ma trận rank không vượt quá r.

Có thể viết thành hai factor:

\[
A=U_r\Sigma_r,\qquad B=V_r^\top,
\]

nên:

\[
W_r=AB.
\]

Một lựa chọn khác là phân phối căn bậc hai singular values cho hai phía:

\[
A=U_r\Sigma_r^{1/2},\qquad
B=\Sigma_r^{1/2}V_r^\top.
\]

Hai cách có cùng tích AB. Việc phân phối scale có thể ảnh hưởng điều kiện tối ưu hóa khi tiếp tục fine-tune, nhưng không đổi ma trận xấp xỉ ban đầu.

### 3.2. Định lý Eckart–Young–Mirsky

Trong chuẩn Frobenius, truncated SVD là xấp xỉ rank-r tốt nhất:

\[
\min_{\operatorname{rank}(X)\le r}
\|W-X\|_F
=
\left(\sum_{i>r}\sigma_i^2\right)^{1/2}.
\]

Trong chuẩn spectral:

\[
\min_{\operatorname{rank}(X)\le r}
\|W-X\|_2
=\sigma_{r+1}.
\]

Kết quả này nói rằng SVD tối ưu cho xấp xỉ ma trận theo các chuẩn nói trên. Nó không bảo đảm truncated SVD tối ưu trực tiếp cho accuracy, loss hoặc task metric của mạng nơ-ron.

### 3.3. Năng lượng singular values

Có thể đo tỷ lệ năng lượng được giữ lại:

\[
E(r)=
\frac{\sum_{i=1}^{r}\sigma_i^2}
{\sum_{i=1}^{k}\sigma_i^2}.
\]

Nếu E(r) gần 1, rank r giữ phần lớn Frobenius energy của ma trận. Nhưng năng lượng ma trận không đồng nghĩa với tầm quan trọng đối với task; một hướng có năng lượng nhỏ vẫn có thể chứa feature quan trọng.

## 4. Chọn rank

Rank r quyết định trade-off giữa mức nén và sai số xấp xỉ.

### 4.1. Chọn theo tỷ lệ năng lượng

Một cách khởi đầu:
1. Tính singular values.
2. Tính cumulative energy E(r).
3. Chọn rank nhỏ nhất đạt ngưỡng năng lượng định trước.
4. Thay layer bằng factorized layer.
5. Fine-tune và đánh giá trên validation.

Ngưỡng năng lượng chỉ là heuristic. Không nên chọn rank chỉ từ một ngưỡng chung cho mọi layer.

### 4.2. Chọn theo ngân sách tham số

Với W kích thước \(m\times n\), số tham số factorized là:

\[
N_r=r(m+n).
\]

Để ít tham số hơn ma trận gốc:

\[
r(m+n)<mn,
\]

hay:

\[
r<\frac{mn}{m+n}.
\]

Với ma trận vuông \(n\times n\), điều kiện trở thành:

\[
r<\frac n2.
\]

Nếu r lớn hơn ngưỡng break-even, factorization có thể làm số tham số tăng thay vì giảm.

### 4.3. Chọn theo validation metric

Một protocol tốt hơn:
- Tạo một tập rank ứng viên.
- Thay layer hoặc nhóm layer.
- Fine-tune với ngân sách cố định.
- Đo quality, model size, FLOPs và latency.
- Chọn rank thỏa quality constraint và deployment budget.

Không dùng test set cuối cùng để chọn rank. Dùng validation để lựa chọn, sau đó khóa cấu hình và chỉ đánh giá test một lần theo protocol.

### 4.4. Rank đồng đều hay rank theo layer?

Gán cùng một rank cho mọi layer đơn giản nhưng thường không tối ưu:
- Layer đầu có thể nhạy với mất thông tin.
- Layer cuối có thể có cấu trúc phổ khác.
- Attention projections và MLP projections có kích thước, vai trò khác nhau.
- Một số layer có nhiều redundancy hơn layer khác.

Có thể phân bổ rank theo:
- Singular-value decay.
- Sensitivity khi perturb layer.
- Gradient/Hessian-based importance.
- Validation degradation.
- Budget tham số hoặc FLOPs toàn mô hình.

## 5. Matrix factorization cho Linear layer

Một Linear layer tính:

\[
y=Wx+b,
\]

với \(W\in\mathbb R^{m\times n}\).

Thay W bằng AB:

\[
y\approx A(Bx)+b.
\]

Hai layer tương ứng:
1. Linear \(n\rightarrow r\), không bias.
2. Linear \(r\rightarrow m\), giữ bias gốc.

Không chèn activation giữa hai factor nếu mục tiêu là xấp xỉ đúng một phép biến đổi tuyến tính ban đầu. Thêm ReLU/GELU sẽ tạo một hàm khác, không còn tương đương với W_r x.

### 5.1. Parameter count

Layer gốc:

\[
N_{\mathrm{original}}=mn+m
\]

nếu có bias.

Layer factorized:

\[
N_{\mathrm{factor}}=nr+rm+m.
\]

Bias được giữ ở layer thứ hai. Phần tiết kiệm tương đối chủ yếu đến từ thay \(mn\) bằng \(r(n+m)\).

### 5.2. MACs

Với một vector input, layer gốc cần khoảng mn MACs. Factorized layer cần:

\[
nr+rm=r(n+m)
\]

MACs.

Với batch B, nhân cả hai số với B. Theo quy ước 2 FLOPs/MAC, FLOPs xấp xỉ gấp đôi MACs.

### 5.3. Ví dụ số

Cho Linear 4096 → 4096:
- Ma trận gốc: \(4096^2=16.777.216\) weights.
- Rank r=512: \(512(4096+4096)=4.194.304\) weights.
- Số weight giảm 75%.

Bias có 4096 phần tử và được giữ nguyên nên tỷ lệ tổng tham số hơi khác 75%, nhưng chênh lệch nhỏ ở kích thước này.

Nếu rank r=256, phần weight factor còn 2.097.152, giảm 87,5%. Đổi lại, xấp xỉ có thể kém hơn; phải đo task quality.

### 5.4. Khi nào factorization không có lợi?

Nếu layer nhỏ hoặc r gần break-even:
- Số tham số tiết kiệm ít.
- Hai phép nhân có thể tốn nhiều launch overhead.
- Intermediate tensor kích thước B×r phát sinh.
- Runtime có thể chậm hơn một GEMM lớn đã được tối ưu.

Vì vậy, factorization là một phép biến đổi kiến trúc; lợi ích phải được xác nhận bằng benchmark.

## 6. Phân rã các ma trận trong Transformer

Transformer chứa nhiều ma trận tuyến tính lớn:
- Query, Key, Value projections.
- Output projection.
- MLP up/down projections.
- Embedding và output matrices.

Mỗi ma trận có phổ singular values và mức nhạy khác nhau.

### 6.1. Attention projections

Có thể xấp xỉ riêng Wq, Wk, Wv, Wo hoặc factorize một số ma trận kết hợp nếu layout và semantics phù hợp. Cần bảo toàn:
- Số heads và head dimension.
- Projection ordering.
- Bias.
- Grouped-query hoặc multi-query attention structure.
- Weight tying nếu có.

### 6.2. MLP projections

MLP expansion matrix thường lớn. Factorization có thể giảm tham số và MACs, nhưng nếu rank quá thấp sẽ làm giảm năng lực biểu diễn trung gian.

Nên thử rank theo từng projection và đo perplexity/task metric sau fine-tune.

### 6.3. Embedding matrices

Embedding có thể rất lớn theo vocabulary size × hidden dimension. Low-rank embedding factorization thay:

\[
E\in\mathbb R^{V\times d}
\]

bằng:

\[
E\approx AB,\quad
A\in\mathbb R^{V\times r},\
B\in\mathbb R^{r\times d}.
\]

Mỗi token lookup lấy hàng của A rồi nhân B. Điều này có thể giảm storage nếu r đủ nhỏ, nhưng thêm một phép biến đổi cho embedding và có thể ảnh hưởng latency.

### 6.4. Weight tying

Nếu input embedding và output projection dùng chung weights, cần giữ quan hệ chia sẻ hoặc xử lý factorization đồng bộ. Factorize hai bản riêng có thể làm mất weight tying và tăng tổng model size.

## 7. Phân rã convolution kernel

Một Conv2D kernel chuẩn có shape:

\[
W\in\mathbb R^{C_{\mathrm{out}}\times C_{\mathrm{in}}\times K_h\times K_w}
\]

với groups=1.

Có thể reshape thành ma trận:

\[
W_{\mathrm{mat}}\in
\mathbb R^{C_{\mathrm{out}}\times(C_{\mathrm{in}}K_hK_w)}
\]

rồi dùng truncated SVD:

\[
W_{\mathrm{mat}}\approx AB.
\]

Reshape B thành kernel Conv2D thứ nhất có r output channels; A trở thành 1×1 convolution từ r channels sang Cout.

### 7.1. Hai lớp convolution tương ứng

Một cách triển khai:
1. Conv2D Cin → r với kernel Kh×Kw, giữ stride/padding/dilation của layer gốc.
2. Conv2D r → Cout với kernel 1×1.

Không chèn activation hoặc normalization giữa hai phép tích chập nếu muốn giữ phép biến đổi tuyến tính đã xấp xỉ. Bias gốc được đặt ở convolution thứ hai.

### 7.2. Parameter count

Layer gốc không bias:

\[
N_{\mathrm{original}}=C_{\mathrm{out}}C_{\mathrm{in}}K_hK_w.
\]

Layer factorized:

\[
N_{\mathrm{factor}}=
rC_{\mathrm{in}}K_hK_w+C_{\mathrm{out}}r.
\]

Có lợi về số tham số khi:

\[
r<
\frac{C_{\mathrm{out}}C_{\mathrm{in}}K_hK_w}
{C_{\mathrm{in}}K_hK_w+C_{\mathrm{out}}}.
\]

### 7.3. Hạn chế

- Phân rã ma trận đã flatten có thể không khai thác toàn bộ cấu trúc không gian của kernel.
- Rank thấp có thể gây suy giảm accuracy.
- Hai convolution có thể cần hai kernel launch.
- Grouped/depthwise convolution cần cách phân rã phù hợp riêng.
- Padding mode, stride và dilation phải được giữ đúng.

### 7.4. Spatial separability

Một kernel 2D có thể gần tích của kernel dọc và kernel ngang. Khi đó có thể thay K×K convolution bằng:
- K×1 convolution.
- 1×K convolution.

Đây là dạng separable convolution. Không phải mọi kernel đều tách chính xác được như vậy; có thể cần nhiều thành phần separable để xấp xỉ tốt.

## 8. Tensor decomposition: khi trọng số có nhiều chiều

Không phải mọi tensor trọng số đều nên flatten thành ma trận. Tensor decomposition khai thác cấu trúc ở nhiều mode.

### 8.1. CP decomposition

Một tensor bậc d được xấp xỉ bằng tổng R tensor rank-1:

\[
\mathcal W\approx
\sum_{r=1}^{R}
\lambda_r
a_r^{(1)}\otimes
a_r^{(2)}\otimes\cdots\otimes
a_r^{(d)}.
\]

Với convolution kernel bốn chiều, CP decomposition có thể biểu diễn kernel bằng các factor theo output channel, input channel và hai chiều không gian.

CP có thể tạo ra chuỗi phép toán nhỏ hơn, nhưng tối ưu rank và factor có thể khó; nghiệm có thể nhạy với initialization và dữ liệu.

### 8.2. Tucker decomposition

Tucker factorization biểu diễn tensor qua một core tensor và các factor matrices theo từng mode:

\[
\mathcal W\approx
\mathcal G\times_1 U_1
\times_2 U_2\cdots\times_d U_d.
\]

Mỗi \(U_i\) giảm chiều của một mode; core tensor giữ tương tác giữa các chiều đã giảm.

Tucker linh hoạt vì mỗi mode có thể có rank riêng. Chi phí phụ thuộc kích thước core và các factor matrices.

### 8.3. Tensor Train (TT)

TT biểu diễn tensor nhiều chiều thành chuỗi core tensors với TT-ranks. Với tensor có mode sizes \(n_1,\ldots,n_d\), số tham số có dạng gần:

\[
N_{\mathrm{TT}}=
\sum_{k=1}^{d}
r_{k-1}n_kr_k,
\]

với \(r_0=r_d=1\).

TT hữu ích cho tensor bậc cao hoặc ma trận được tensorize thành nhiều mode. Hiệu quả phụ thuộc cách reshape và lựa chọn TT-ranks.

### 8.4. So sánh khái quát

| Phân rã | Ý tưởng | Điểm mạnh | Hạn chế |
|---|---|---|---|
| Matrix SVD | Hai factor ma trận | Tối ưu xấp xỉ rank-r theo chuẩn phổ/Frobenius | Có thể bỏ qua cấu trúc tensor |
| CP | Tổng tensor rank-1 | Dạng factor gọn, có thể tạo operator nhỏ | Tối ưu khó, nhạy với rank |
| Tucker | Core + factor theo từng mode | Kiểm soát rank từng chiều | Core có thể lớn |
| Tensor Train | Chuỗi core tensors | Hữu ích cho tensor bậc cao | Phụ thuộc tensorization và TT-ranks |

Không có phân rã tốt nhất cho mọi tensor. Cần so sánh parameter count, operator count, approximation error và runtime sau khi ánh xạ thành kernels.

## 9. Phân biệt low-rank approximation và LoRA

Hai ý tưởng thường bị nhầm vì cùng sử dụng tích hai ma trận nhỏ.

### 9.1. Low-rank approximation để nén

Ta thay trọng số gốc:

\[
W\approx AB.
\]

Mục tiêu là biểu diễn cùng phép biến đổi bằng ít tham số hơn. Khi triển khai, hai factor thay cho ma trận W đầy đủ.

### 9.2. LoRA để fine-tune tiết kiệm tham số

LoRA giữ trọng số nền W0 và học một cập nhật hạng thấp:

\[
W=W_0+\Delta W,\qquad
\Delta W=BA.
\]

Trong quá trình fine-tune, W0 thường frozen; chỉ A và B được train.

Mục tiêu chính là giảm số tham số trainable và optimizer states trong quá trình adaptation, không phải tự động nén base model.

### 9.3. Tác động đến inference

- Nếu giữ base weight và adapter riêng, inference có thể cần thêm phép tính BAx hoặc một đường adapter.
- Có thể merge BA vào W0 thành một ma trận dense mới; khi đó inference không cần adapter branch riêng, nhưng số phần tử dense của base weight không giảm.
- Low-rank approximation thay W bằng hai factor; nó có thể giảm storage và compute nếu rank đủ thấp.

LoRA là phương pháp parameter-efficient fine-tuning. Không nên báo cáo số trainable parameters của LoRA như thể toàn bộ model parameters đã được nén.

## 10. Nén sau huấn luyện và huấn luyện với factorized weights

Có hai cách tiếp cận chính.

### 10.1. Post-training decomposition

Quy trình:
1. Train mô hình dense.
2. Trích ma trận/tensor weights.
3. Phân rã bằng SVD hoặc tensor decomposition.
4. Chọn rank.
5. Thay layer bằng factorized modules.
6. Fine-tune để phục hồi task performance.
7. Export và benchmark.

Ưu điểm là có một model dense tốt làm điểm xuất phát. Hạn chế là factorization có thể làm thay đổi biểu diễn đã học.

### 10.2. Train directly in low-rank form

Khởi tạo A và B rồi tối ưu trực tiếp:

\[
W_{\mathrm{effective}}=AB.
\]

Ưu điểm:
- Số tham số trainable thấp.
- Có thể kiểm soát rank ngay từ đầu.
- Không cần tạo ma trận dense đầy đủ trong một số implementation.

Hạn chế:
- Tối ưu phi tuyến theo A và B dù phép biến đổi W tuyến tính.
- Initialization và scale của hai factor quan trọng.
- Rank quá thấp giới hạn capacity.
- Có thể khó hội tụ hơn train dense rồi factorize.

### 10.3. Fine-tuning sau phân rã

Sau khi thay layer:
- Dùng learning rate nhỏ lúc đầu.
- Có thể fine-tune toàn bộ factor hoặc một phần.
- Theo dõi validation metric và calibration.
- So sánh với baseline dense.
- Giữ checkpoint tốt nhất theo validation.

Không nên chỉ đo sai số ma trận W_r−W. Sai số task cần được đánh giá qua output và hành vi của toàn mạng.

## 11. Độ nhạy của layer với rank reduction

Cùng một sai số Frobenius ở hai layer có thể gây suy giảm task khác nhau.

Các yếu tố:
- Layer gần input có thể ảnh hưởng nhiều tầng sau.
- Layer output trực tiếp ảnh hưởng logits hoặc prediction.
- Residual paths có thể bù một phần sai lệch.
- Attention projections ảnh hưởng routing thông tin.
- MLP expansion ảnh hưởng capacity phi tuyến.
- LayerNorm/normalization có thể thay đổi scale sau perturbation.

### 11.1. Sensitivity test

Với từng layer:
1. Tạo vài rank ứng viên.
2. Thay layer đó trong model copy.
3. Đánh giá validation trước fine-tune.
4. Fine-tune cùng ngân sách.
5. Ghi degradation và chi phí.
6. Phân bổ rank dựa trên marginal benefit.

### 11.2. Rank allocation theo ngân sách

Có thể chọn rank r_l cho mỗi layer l sao cho:

\[
\min_{\{r_l\}}
\sum_l C_l(r_l)
\]

với ràng buộc tổng parameters hoặc FLOPs:

\[
\sum_l P_l(r_l)\le P_{\mathrm{budget}}.
\]

C_l có thể là degradation ước lượng trên validation hoặc sensitivity proxy. Đây là bài toán tối ưu rời rạc; greedy allocation có thể là heuristic, không phải nghiệm tối ưu tổng quát.

## 12. Tác động đến FLOPs, memory và runtime

Low-rank decomposition có thể thay đổi nhiều đại lượng:

| Đại lượng | Tác động có thể có | Điều cần kiểm tra |
|---|---|---|
| Parameter count | Giảm nếu rank dưới break-even | Tính cả bias và factor |
| Weight storage | Giảm nếu factor lưu hiệu quả | Dtype, metadata, serialization |
| MACs/FLOPs | Giảm theo r(m+n) thay mn | Input shape và operator convention |
| Activation memory | Có thể tăng do intermediate rank tensor | Batch/sequence và lifetime |
| Peak memory | Có thể giảm hoặc tăng | Temporary buffers và kernel |
| Latency | Có thể giảm hoặc tăng | Kernel efficiency và launch overhead |
| Throughput | Phụ thuộc batching và hardware | Batch/concurrency thực tế |
| Quality | Có thể suy giảm | Validation/test theo task |

### 12.1. Intermediate activation

Linear factorization tạo intermediate có shape B×r. Nếu r nhỏ, tensor này có thể nhỏ hơn output hoặc hidden dimension; nhưng nó vẫn cần memory và có thể gây memory traffic.

### 12.2. Hai GEMM so với một GEMM

Một GEMM lớn có thể tận dụng tensor cores tốt hơn hai GEMM nhỏ. Nếu rank không đủ thấp, factorization giảm FLOPs lý thuyết nhưng tăng latency do:
- Kernel launch thêm.
- Intermediate write/read.
- Matrix shapes kém tối ưu.
- Fusion không được compiler thực hiện.

### 12.3. Fusion và compile

Có thể compile/fuse hai phép tuyến tính trong một số graph hoặc backend, nhưng không giả định điều đó tự xảy ra. Kiểm tra execution trace và benchmark trên runtime thực tế.

## 13. Ảnh hưởng theo modality

### 13.1. Ảnh

CNN có convolution kernels nhiều chiều; low-rank factorization có thể giảm channel mixing hoặc spatial kernel complexity. Cần đánh giá theo resolution, object size, AP/IoU và latency.

### 13.2. Âm thanh

Audio models có projection matrices và convolutional frontends. Sequence length phụ thuộc duration, sample rate, hop size và chunking. Factorization có thể giảm model weights nhưng không giải quyết trực tiếp frontend hoặc streaming buffers.

### 13.3. Văn bản

Transformer có attention/MLP matrices và embedding lớn. Cần đo perplexity/task metrics, prefill/decode latency, KV cache và context length. Factorize embedding có thể thêm computation sau token lookup.

### 13.4. Chuỗi thời gian

Temporal projections, channel mixing và MLP blocks có thể được factorize. Cần kiểm tra forecast error theo từng horizon và regime; rank thấp có thể loại bỏ tín hiệu hiếm nhưng quan trọng.

### 13.5. Đồ thị

GNN thường có feature transformation matrices, nhưng runtime còn phụ thuộc graph structure và message passing. Factorize linear projections có thể giảm compute per node; aggregation/scatter và edge processing vẫn có thể là bottleneck.

## 14. Ví dụ lựa chọn rank bằng singular-value energy

Giả sử một matrix có singular values giảm nhanh. Có thể tính cumulative energy:

\[
E(r)=\frac{\sum_{i=1}^{r}\sigma_i^2}
{\sum_i\sigma_i^2}.
\]

Ví dụ minh họa giả định:
- r=64 giữ 90% energy.
- r=128 giữ 97%.
- r=256 giữ 99,5%.

Nếu chọn r=64, nén mạnh hơn nhưng approximation error lớn hơn. Chọn r=256 giữ nhiều energy hơn nhưng số factor parameters tăng. Đây chỉ là minh họa; phải tính spectrum thực của layer và kiểm tra task quality.

### 14.1. Spectrum phẳng

Nếu singular values giảm chậm, cần rank cao để giữ phần lớn energy. Layer đó có thể không phù hợp với low-rank compression mạnh.

### 14.2. Spectrum tập trung

Nếu một số ít singular values chiếm phần lớn energy, low-rank approximation có tiềm năng tốt hơn. Tuy vậy, cần xác nhận bằng validation.

## 15. Python: factorize một Linear layer bằng truncated SVD

Ví dụ sau thay một nn.Linear bằng hai nn.Linear. Code giả định layer dense, không có activation giữa hai phép linear và rank hợp lệ.

~~~python
import torch
from torch import nn

def factorize_linear(layer: nn.Linear, rank: int) -> nn.Sequential:
    weight = layer.weight.detach()
    out_features, in_features = weight.shape
    max_rank = min(out_features, in_features)

    if not 1 <= rank <= max_rank:
        raise ValueError("rank must be between 1 and min(out, in)")

    # W = U @ diag(S) @ Vh
    u, singular_values, vh = torch.linalg.svd(
        weight.float(),
        full_matrices=False,
    )

    # W_r = A @ B, A=(U_r * S_r), B=Vh_r
    a = u[:, :rank] * singular_values[:rank].unsqueeze(0)
    b = vh[:rank, :]

    first = nn.Linear(
        in_features,
        rank,
        bias=False,
        device=weight.device,
        dtype=weight.dtype,
    )
    second = nn.Linear(
        rank,
        out_features,
        bias=layer.bias is not None,
        device=weight.device,
        dtype=weight.dtype,
    )

    with torch.no_grad():
        first.weight.copy_(b.to(dtype=weight.dtype))
        second.weight.copy_(a.to(dtype=weight.dtype))

        if layer.bias is not None:
            second.bias.copy_(layer.bias)

    return nn.Sequential(first, second)
~~~

SVD được tính ở FP32 để tăng độ ổn định trong ví dụ, sau đó factor được chuyển về dtype của layer. Với ma trận rất lớn, full SVD có thể tốn thời gian và memory; có thể cân nhắc randomized SVD hoặc thư viện chuyên dụng.

### 15.1. Kiểm tra approximation error

~~~python
def relative_frobenius_error(original_weight, factorized_weight):
    numerator = torch.linalg.norm(
        original_weight.float() - factorized_weight.float(),
        ord="fro",
    )
    denominator = torch.linalg.norm(
        original_weight.float(),
        ord="fro",
    ).clamp_min(1e-12)

    return (numerator / denominator).item()


def reconstruct_linear_weight(factorized: nn.Sequential):
    first, second = factorized[0], factorized[1]
    return second.weight @ first.weight
~~~

Kiểm tra sai số ma trận giúp xác nhận decomposition. Nhưng quyết định cuối cùng cần đo validation loss/metrics sau khi thay layer và fine-tune.

## 16. Python: factorize Conv2D kernel

Ví dụ dưới đây flatten kernel Conv2D thành ma trận rồi áp dụng truncated SVD. Chỉ hỗ trợ groups=1 và không chèn nonlinear operation giữa hai convolution.

~~~python
import torch
from torch import nn

def factorize_conv2d(conv: nn.Conv2d, rank: int) -> nn.Sequential:
    if conv.groups != 1:
        raise ValueError("This example supports groups=1 only")

    out_channels, in_channels, kh, kw = conv.weight.shape
    matrix = conv.weight.detach().float().reshape(out_channels, -1)

    u, singular_values, vh = torch.linalg.svd(
        matrix,
        full_matrices=False,
    )

    max_rank = min(matrix.shape)
    if not 1 <= rank <= max_rank:
        raise ValueError("Invalid rank")

    first_weight = vh[:rank].reshape(rank, in_channels, kh, kw)
    second_weight = (
        u[:, :rank] * singular_values[:rank].unsqueeze(0)
    ).reshape(out_channels, rank, 1, 1)

    first = nn.Conv2d(
        in_channels,
        rank,
        kernel_size=conv.kernel_size,
        stride=conv.stride,
        padding=conv.padding,
        dilation=conv.dilation,
        groups=1,
        bias=False,
        padding_mode=conv.padding_mode,
    )

    second = nn.Conv2d(
        rank,
        out_channels,
        kernel_size=1,
        stride=1,
        padding=0,
        bias=conv.bias is not None,
    )

    with torch.no_grad():
        first.weight.copy_(
            first_weight.to(
                device=conv.weight.device,
                dtype=conv.weight.dtype,
            )
        )
        second.weight.copy_(
            second_weight.to(
                device=conv.weight.device,
                dtype=conv.weight.dtype,
            )
        )
        if conv.bias is not None:
            second.bias.copy_(conv.bias)

    return nn.Sequential(first, second)
~~~

Đây là một factorization theo mode output-channel so với toàn bộ input-channel/spatial kernel. Nó không tương đương với mọi loại spatial separability. Cần kiểm tra padding behavior, output shape, numerical error và task metric sau khi thay layer.

## 17. Python: tính parameter break-even và energy retained

~~~python
def factorized_parameter_count(m, n, rank, bias=True):
    return rank * (m + n) + (m if bias else 0)


def dense_parameter_count(m, n, bias=True):
    return m * n + (m if bias else 0)


def parameter_reduction_ratio(m, n, rank, bias=True):
    dense = dense_parameter_count(m, n, bias)
    factorized = factorized_parameter_count(m, n, rank, bias)
    return 1.0 - factorized / dense


def retained_spectral_energy(singular_values, rank):
    values = singular_values.float()
    total = values.square().sum().clamp_min(1e-12)
    retained = values[:rank].square().sum()
    return (retained / total).item()


print("Reduction:", parameter_reduction_ratio(4096, 4096, 512))
~~~

Tỷ lệ này chỉ xét tham số của một Linear layer. Khi tính toàn model, cộng các factorized layers, layer không đổi, embeddings, biases và buffers theo đúng cấu hình.

## 18. Benchmark sau phân rã

Một benchmark cần so sánh dense baseline và factorized model trên cùng điều kiện.

Ghi:
- Model architecture/checkpoint.
- Rank từng layer.
- Input shape.
- Batch size.
- Dtype/precision.
- Hardware và software versions.
- Warm-up và số lần đo.
- Latency p50/p95/p99.
- Throughput.
- Peak memory.
- Quality metrics.

### 18.1. Đo model-only và end-to-end

Model-only benchmark giúp phân tích kernel. End-to-end benchmark gồm preprocessing, transfer, model và postprocessing. Factorization có thể làm forward nhanh hơn nhưng export hoặc preprocessing khác có thể tạo thêm overhead.

### 18.2. Kiểm tra nhiều batch sizes

Factorized layer có thể không nhanh ở batch 1 nhưng tốt ở batch lớn, hoặc ngược lại. Benchmark ít nhất:
- Batch 1 cho single-request latency.
- Batch đại diện deployment.
- Batch lớn nếu throughput là mục tiêu.

### 18.3. Kiểm tra quality và calibration

Sau factorization, đo:
- Accuracy/F1/AP/IoU hoặc task metric phù hợp.
- Validation loss/perplexity.
- Per-class/per-domain degradation.
- Calibration nếu confidence được dùng.
- Failure cases mới.

Không chọn rank chỉ theo reconstruction error của weights.

## 19. Những lỗi thường gặp

| Triệu chứng/sai lầm | Nguyên nhân | Cách xử lý |
|---|---|---|
| Số tham số tăng sau factorization | Rank vượt break-even | Tính r(m+n) trước |
| Accuracy giảm mạnh | Rank quá thấp hoặc layer nhạy | Rank sweep và fine-tune |
| Reconstruction error nhỏ nhưng task metric giảm | Weight error không phản ánh task sensitivity | Đánh giá output và validation |
| Factorized layer chạy chậm hơn | Hai GEMM/kernel launch và intermediate traffic | Benchmark target backend, thử fusion |
| SVD tốn quá nhiều memory | Ma trận lớn, full decomposition | Randomized/truncated methods |
| Convolution output sai shape | Padding/stride/dilation không khớp | Unit test shape và coordinate |
| Grouped conv bị sai | Ví dụ factorization giả định groups=1 | Xử lý từng group hoặc dùng decomposition khác |
| Bias bị áp dụng hai lần | Đặt bias ở cả hai factor | Giữ bias ở factor cuối |
| Có ReLU giữa hai factor | Đổi hàm tuyến tính thành phi tuyến | Không chèn activation khi thay phép linear |
| LoRA bị gọi là model compression | Base weights vẫn còn | Báo trainable parameters và total model size riêng |
| Weight tying bị mất | Factorize shared weights độc lập | Giữ sharing hoặc thiết kế chung |
| Chọn rank bằng test set | Test leakage | Chọn trên validation, khóa trước test |

## 20. Thiết kế thí nghiệm low-rank compression

Một protocol thực nghiệm có thể gồm:

1. Lưu dense baseline và xác định validation/test split.
2. Đếm parameters, MACs và latency của từng layer.
3. Tính singular-value spectrum cho các layer ứng viên.
4. Chọn rank sweep theo ngân sách.
5. Factorize từng layer hoặc nhóm layer.
6. Đánh giá ngay sau phân rã trước fine-tune.
7. Fine-tune các candidate với cùng ngân sách.
8. Đo quality, model size, MACs, peak memory và runtime.
9. Kiểm tra nhiều input shapes và batch sizes.
10. Chọn candidate trên validation theo deployment constraints.
11. Khóa cấu hình rồi đánh giá test cuối.
12. Lưu decomposition metadata và checkpoint reproducible.

### 20.1. Ablation

Có thể so sánh:
- SVD so với CP/Tucker/TT cho tensor phù hợp.
- Rank đồng đều so với rank theo sensitivity.
- Factorization trước và sau fine-tune.
- Matrix flattening so với structured convolution factorization.
- Dense model so với low-rank model cùng parameter budget.
- Eager mode so với compiled/fused runtime.

### 20.2. Báo cáo kết quả

| Model | Rank policy | Parameters | MACs | Weight size | Latency p50/p95 | Quality |
|---|---|---:|---:|---:|---:|---:|
| Dense baseline | — | ... | ... | ... | ... | ... |
| Low-rank uniform | Same rank | ... | ... | ... | ... | ... |
| Low-rank adaptive | Per-layer rank | ... | ... | ... | ... | ... |
| Tensor factorized | CP/Tucker/TT | ... | ... | ... | ... | ... |

Nêu rõ input shape, batch, dtype, hardware và số lần đo cùng bảng.

## 21. Bài tập tự kiểm tra

### Bài 1 — Break-even rank

Một Linear layer có W kích thước 2048×1024, không bias.

1. Tính số tham số gốc.
2. Viết điều kiện rank r để factorization giảm số tham số.
3. Tính số tham số factorized khi r=256.
4. Tính phần trăm giảm tham số.

### Bài 2 — SVD approximation error

Một ma trận có singular values giả định:

\[
[10,\ 5,\ 2,\ 1,\ 0.5].
\]

1. Tính Frobenius approximation error khi giữ rank 2.
2. Tính spectral norm error.
3. Tính tỷ lệ năng lượng được giữ lại.
4. Vì sao kết quả này chưa đủ để kết luận task accuracy?

### Bài 3 — Factorized Linear

Một layer có input dimension 4096 và output dimension 4096. Dùng rank 512.

1. Tính số weight gốc.
2. Tính số weight sau factorization.
3. Tính tỷ lệ giảm.
4. Nêu hai nguyên nhân runtime thực tế có thể không giảm theo cùng tỷ lệ.

### Bài 4 — Conv2D factorization

Một Conv2D có Cin=64, Cout=128, kernel 3×3, groups=1, không bias. Chọn rank r=32.

1. Tính parameter count gốc.
2. Tính parameter count của hai convolution factorized.
3. Tính phần trăm giảm.
4. Nêu ba điều kiện cần giữ để phép thay thế có cùng cấu trúc không gian.

### Bài 5 — CP, Tucker và TT

Một tensor trọng số có bốn mode: output channels, input channels, kernel height và kernel width.

1. Mô tả ý tưởng CP decomposition.
2. Mô tả core tensor và factor matrices trong Tucker.
3. Giải thích TT-ranks kiểm soát kích thước các core như thế nào.
4. Vì sao reshape tensor trước khi factorization có thể thay đổi hiệu quả nén?

### Bài 6 — Low-rank compression và LoRA

Một model giữ nguyên W0 và train hai ma trận A, B để tạo cập nhật BA.

1. Đây là low-rank approximation hay LoRA-style adaptation?
2. Total base model parameter count có giảm không?
3. Khi merge BA vào W0, inference có cần adapter branch riêng không?
4. Vì sao không được báo trainable parameter count như total compressed model size?

### Bài 7 — Chọn rank theo sensitivity

Hai layer có singular-value energy decay tương tự, nhưng khi giảm rank:
- Layer A làm accuracy giảm mạnh.
- Layer B gần như không đổi.

1. Có nên dùng cùng rank cho hai layer không?
2. Đề xuất một protocol rank allocation.
3. Metric nào cần xem ngoài reconstruction error?

### Bài 8 — Thiết kế benchmark

Bạn muốn nén một Transformer projection matrix bằng truncated SVD.

Hãy thiết kế thí nghiệm gồm:
- Dense baseline.
- Rank sweep.
- Reconstruction error.
- Fine-tuning budget.
- Validation/test protocol.
- Parameters/MACs/weight bytes.
- Latency theo batch/context length.
- Peak memory.
- Per-domain quality.
- Nhiều lần chạy và báo cáo trade-off.

### Đáp án và hướng dẫn đối chiếu

**Bài 1.** Số tham số gốc \(2048\times1024=2.097.152\). Điều kiện giảm là \(r(2048+1024)<2048\times1024\), tức \(r<682,67\). Với r=256, số tham số là \(256\times3072=786.432\). Mức giảm là \(1-786.432/2.097.152=62,5\%\).

**Bài 2.** Với rank 2, Frobenius error là \(\sqrt{2^2+1^2+0,5^2}=\sqrt{5,25}\approx2,291\). Spectral error là singular value tiếp theo, bằng 2. Năng lượng tổng là \(100+25+4+1+0,25=130,25\); năng lượng giữ lại là 125, nên tỷ lệ khoảng 95,97%. Đây chỉ là sai số ma trận; task metric còn phụ thuộc input distribution và sensitivity của mạng.

**Bài 3.** Gốc có \(4096^2=16.777.216\) weights. Factorized có \(512(4096+4096)=4.194.304\). Giảm 75%. Runtime có thể không giảm tương ứng do hai kernel launches, intermediate memory traffic, shape kém tối ưu hoặc GEMM gốc đã được tối ưu tốt.

**Bài 4.** Gốc: \(128\times64\times3\times3=73.728\). Factorized: \(32\times64\times3\times3+128\times32=18.432+4.096=22.528\). Giảm khoảng 69,44%. Cần giữ stride, padding, dilation và không chèn nonlinear operation; ví dụ cũng giả định groups=1 và padding mode tương thích.

**Bài 5.** CP xấp xỉ tensor bằng tổng các outer products rank-1. Tucker dùng core tensor cùng factor matrix theo từng mode. TT chia tensor thành chuỗi core tensors, kích thước bị điều khiển bởi TT-ranks giữa các mode. Reshape quyết định cách nhóm chiều và phổ/structure của tensor, nên rank hiệu quả có thể thay đổi mạnh.

**Bài 6.** Đây là LoRA-style adaptation vì W0 được giữ và BA là cập nhật trainable. Total base parameter count không giảm; nếu giữ adapter riêng, tổng storage có thể tăng. Khi merge BA vào W0, có thể dùng một ma trận dense merged và bỏ adapter branch riêng, nhưng số phần tử dense của W0 vẫn giữ nguyên. Trainable parameters chỉ là số weights được cập nhật trong fine-tuning.

**Bài 7.** Không nên áp dụng cùng rank chỉ vì spectrum tương tự; layer A nhạy hơn theo task. Có thể rank sweep từng layer, đo validation degradation, rồi phân bổ rank theo marginal quality gain trên mỗi parameter/MAC. Cần xem task metric, per-slice metrics, calibration và latency ngoài reconstruction error.

**Bài 8.** Khóa dense baseline và split. Tính SVD và thử rank ứng viên trên validation. Đo reconstruction error, sau đó fine-tune cùng ngân sách và so quality. Báo parameters, MACs, weight bytes, peak memory, latency theo batch/context, throughput và per-domain degradation. Chọn rank trên validation, khóa candidate và đánh giá test cuối với nhiều runs hoặc seeds khi fine-tuning có stochasticity.

## 22. Checklist trước khi áp dụng low-rank decomposition

- [ ] Đã xác định layer/tensor ứng viên và kích thước từng mode.
- [ ] Đã kiểm tra tied weights, shared parameters và bias.
- [ ] Đã tính break-even rank trước khi factorize.
- [ ] Đã xem singular-value spectrum hoặc tensor-rank diagnostics.
- [ ] Đã chọn rank bằng validation và ngân sách triển khai.
- [ ] Đã phân biệt numerical rank với exact rank.
- [ ] Đã hiểu truncated SVD tối ưu reconstruction norm, không trực tiếp tối ưu task metric.
- [ ] Đã giữ đúng bias placement và không chèn activation ngoài ý muốn.
- [ ] Conv factorization giữ groups, stride, padding, dilation và output shape phù hợp.
- [ ] Đã kiểm tra CP/Tucker/TT tensorization và factor shapes.
- [ ] Đã phân biệt low-rank compression với LoRA adaptation.
- [ ] Đã fine-tune sau phân rã khi cần.
- [ ] Đã đo parameters, weight bytes, MACs/FLOPs và peak memory.
- [ ] Đã benchmark latency/throughput trên phần cứng đích.
- [ ] Đã đo batch 1 và workload deployment.
- [ ] Đã kiểm tra chất lượng theo class/domain/horizon phù hợp.
- [ ] Đã so sánh dense baseline và factorized candidates cùng điều kiện.
- [ ] Đã khóa validation/test protocol để tránh leakage.
- [ ] Đã lưu rank configuration, decomposition factors và model version.
- [ ] Đã kiểm tra export/runtime backend có hỗ trợ các operator factorized.

## Kết luận

Low-rank approximation khai thác redundancy trong ma trận hoặc tensor trọng số bằng cách biểu diễn chúng qua các factor có chiều trung gian nhỏ hơn. Truncated SVD tạo xấp xỉ rank-r tối ưu theo chuẩn Frobenius và spectral, còn CP, Tucker và Tensor Train mở rộng ý tưởng sang tensor nhiều chiều. Với Linear và một số convolution layers, factorization có thể giảm parameters và MACs khi rank dưới ngưỡng break-even.

Rank là nút điều khiển chính của trade-off giữa nén và sai số. Singular-value energy giúp sàng lọc rank ứng viên, nhưng không thay thế validation vì layer sensitivity và task semantics quyết định mức suy giảm thực. Phân rã convolution cần giữ đúng stride, padding, dilation, groups và bias; tensor decomposition còn phụ thuộc cách tensorize các chiều.

Low-rank compression cũng cần được phân biệt với LoRA: approximation thay ma trận weights bằng factor, còn LoRA thường giữ base weights và học một cập nhật hạng thấp. Cuối cùng, ít parameters hoặc MACs hơn chưa chắc tạo runtime nhanh hơn. Hãy đo model size, FLOPs, activation/peak memory, latency và throughput trên phần cứng đích, đồng thời xác nhận chất lượng theo nhiều slice. Một cấu hình rank tốt là cấu hình đáp ứng đồng thời ngân sách triển khai và yêu cầu chất lượng của tác vụ.
