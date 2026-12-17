# Undercomplete, sparse và denoising autoencoder

Trong module **AI_DEEP_LEARNING**, autoencoder là một kiến trúc học biểu diễn bằng cách mã hóa dữ liệu đầu vào thành một latent representation rồi giải mã để tái tạo dữ liệu. Mô hình nhận một mẫu x, tạo mã z qua encoder và sinh bản tái tạo x_hat qua decoder. Khi được huấn luyện đúng cách, latent representation có thể giữ lại những yếu tố quan trọng của dữ liệu, giảm nhiễu hoặc hỗ trợ phát hiện mẫu bất thường.

Ba họ autoencoder thường gặp áp đặt những thiên hướng học khác nhau. **Undercomplete autoencoder** giới hạn số chiều latent nhỏ hơn số chiều đầu vào, buộc mô hình nén thông tin qua bottleneck. **Sparse autoencoder** khuyến khích chỉ một phần nhỏ neuron latent hoạt động mạnh ở mỗi mẫu, thường bằng penalty trên activation hoặc ràng buộc sparsity mục tiêu. **Denoising autoencoder** làm nhiễu đầu vào trong lúc huấn luyện nhưng yêu cầu decoder tái tạo phiên bản sạch, qua đó học biểu diễn bền vững với một số biến dạng đã định nghĩa.

Bài học thuộc chương **Autoencoder** trình bày objective tái tạo, bottleneck, capacity, sparsity penalty, corruption process, regularization và cách chọn mô hình theo mục tiêu. Các ví dụ PyTorch minh họa undercomplete AE, sparse penalty và denoising training. Phần đánh giá phân biệt reconstruction error, activation sparsity, robustness và anomaly detection; người học sẽ biết cách xây dựng benchmark, tránh leakage và diễn giải đúng trade-off giữa nén, độ thưa và khả năng khử nhiễu.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả encoder, latent representation, decoder và reconstruction objective.
2. Giải thích bottleneck và vì sao undercomplete AE hạn chế capacity.
3. Phân biệt giảm chiều bằng bottleneck với sparse regularization.
4. Giải thích sparse activation và các cách áp đặt sparsity.
5. Tính L1 activation penalty và KL sparsity penalty.
6. Mô tả corruption distribution trong denoising autoencoder.
7. Phân biệt noise trên input với regularization trên latent representation.
8. Chọn reconstruction loss phù hợp kiểu dữ liệu và normalization.
9. Xây dựng undercomplete, sparse và denoising AE bằng PyTorch.
10. Thiết kế train/validation/test split không rò rỉ thông tin.
11. Đánh giá chất lượng tái tạo, độ thưa và robustness riêng biệt.
12. Sử dụng reconstruction error cho anomaly detection một cách có kiểm soát.
13. Phân tích lỗi do bottleneck quá nhỏ, sparsity quá mạnh hoặc noise không phù hợp.
14. So sánh các biến thể trên cùng protocol và ngân sách tính toán.

## 2. Autoencoder cơ bản

Autoencoder học một phép biến đổi từ input về một representation trung gian rồi tái tạo input:

\[
z=f_{\theta}(x),
\qquad
\hat{x}=g_{\phi}(z).
\]

Trong đó:
- x là dữ liệu đầu vào.
- f_theta là encoder với tham số theta.
- z là latent code hoặc latent representation.
- g_phi là decoder với tham số phi.
- x_hat là dữ liệu được tái tạo.

Mô hình thường được huấn luyện để x_hat gần x theo một reconstruction loss:

\[
\mathcal{L}_{rec}
=\frac{1}{N}\sum_{i=1}^{N}
\ell(x_i,\hat{x}_i).
\]

Autoencoder không nhất thiết học một latent space có ý nghĩa ngữ nghĩa chỉ vì reconstruction loss giảm. Kết quả phụ thuộc kiến trúc, capacity, dữ liệu, objective và cách đánh giá downstream.

### 2.1. Encoder

Encoder biến dữ liệu đầu vào thành latent code. Với MLP:

\[
h_1=\sigma(W_1x+b_1),
\qquad
z=\sigma_z(W_zh_{L-1}+b_z).
\]

Các tầng ẩn có thể dùng ReLU, GELU, tanh hoặc activation khác. Lựa chọn latent activation ảnh hưởng đến phân phối và khả năng áp sparsity.

### 2.2. Decoder

Decoder ánh xạ z về không gian dữ liệu ban đầu:

\[
\hat{x}=g_{\phi}(z).
\]

Output activation phải phù hợp với miền dữ liệu. Sigmoid thường dùng khi target được scale về [0,1]; linear output thường phù hợp với dữ liệu liên tục đã chuẩn hóa; categorical reconstruction có thể dùng logits và cross-entropy theo từng trường.

### 2.3. Reconstruction objective

Loss phải phản ánh kiểu dữ liệu:
- MSE phạt bình phương sai số và nhạy với sai số lớn.
- MAE ít nhạy hơn với outliers.
- Binary cross-entropy phù hợp với target Bernoulli hoặc pixel đã chuẩn hóa về [0,1] theo mô hình xác suất tương ứng.
- Categorical cross-entropy phù hợp với biến phân loại.
- Với audio/spectrogram có thể dùng spectral loss, log-magnitude loss hoặc kết hợp nhiều objective.

Không chọn loss chỉ theo thói quen. Cần xem output distribution, scale và ý nghĩa sai số của từng feature.

## 3. Undercomplete autoencoder

Undercomplete autoencoder có latent dimension nhỏ hơn input dimension:

\[
d_z<d_x.
\]

Encoder buộc phải nén input qua một bottleneck. Decoder chỉ nhận z để tái tạo x, do đó mô hình phải học giữ lại những yếu tố có ích cho reconstruction.

Ví dụ input vector có 784 chiều, latent code có 32 chiều. Mô hình phải biểu diễn mẫu bằng ít giá trị hơn nhiều so với số chiều ban đầu.

### 3.1. Bottleneck buộc mô hình chọn lọc thông tin

Nếu latent dimension quá nhỏ, không thể giữ mọi chi tiết đầu vào. Mô hình thường ưu tiên những cấu trúc giúp giảm reconstruction loss trung bình. Điều này có thể tạo representation gọn, nhưng không bảo đảm các yếu tố quan trọng cho tác vụ downstream được giữ lại.

Ví dụ với ảnh chữ số, latent code nhỏ có thể giữ hình dạng tổng thể nhưng bỏ các nét nhỏ. Với dữ liệu y sinh, một feature hiếm nhưng quan trọng có thể bị mất nếu nó đóng góp ít vào loss trung bình.

### 3.2. Capacity không chỉ là latent dimension

Capacity còn phụ thuộc:
- Số tầng và hidden dimensions.
- Loại activation.
- Skip connections.
- Weight sharing.
- Decoder complexity.
- Regularization và optimization.
- Số lượng và độ đa dạng dữ liệu.

Một latent code nhỏ vẫn có thể biểu diễn hàm phức tạp nếu encoder/decoder đủ mạnh; ngược lại, bottleneck rộng không bảo đảm mô hình học representation hữu ích.

### 3.3. Undercomplete và linear AE

Với linear encoder/decoder, MSE reconstruction loss và một số điều kiện tối ưu nhất định, không gian con được học có liên hệ với principal component subspace của PCA. Tuy nhiên, các tọa độ latent không nhất thiết trùng với PCA components theo cùng thứ tự hoặc scale do tính bất định của phép biến đổi trong latent space.

Khi dùng nonlinear layers, undercomplete AE có thể học manifold phi tuyến, nhưng không tự động tốt hơn PCA. Cần so sánh trên downstream task và reconstruction protocol.

## 4. Sparse autoencoder

Sparse autoencoder khuyến khích latent activation thưa: với một mẫu, chỉ một phần nhỏ các latent units có activation đáng kể. Sparse AE có thể dùng latent dimension nhỏ hoặc lớn hơn input; sparsity được tạo bởi penalty/constraint trên activation.

Một objective phổ biến:

\[
\mathcal{L}
=
\mathcal{L}_{rec}
+\lambda_s\mathcal{L}_{sparse}.
\]

Lambda_s điều khiển mức độ phạt sparsity. Nếu lambda_s quá nhỏ, activation có thể không đủ thưa; nếu quá lớn, encoder có thể gần như tắt nhiều neuron và mất khả năng tái tạo.

### 4.1. Sparse representation không đồng nghĩa latent dimension nhỏ

Một sparse AE có thể overcomplete:

\[
d_z>d_x,
\]

nhưng mỗi input chỉ kích hoạt một số ít latent units. Nhiều unit có thể tồn tại như một dictionary lớn, trong đó mỗi mẫu sử dụng một tổ hợp nhỏ các thành phần.

Undercomplete AE hạn chế số tọa độ latent. Sparse AE hạn chế số tọa độ hoạt động mạnh. Đây là hai inductive biases khác nhau.

### 4.2. Vì sao sparsity hữu ích?

Sparsity có thể:
- Khuyến khích feature detectors chuyên biệt.
- Giảm việc nhiều latent units cùng phản hồi cho một mẫu.
- Tạo representation dễ phân tích hơn trong một số dữ liệu.
- Hạn chế hoạt động không cần thiết.
- Hỗ trợ học dictionary-like representations.

Tuy nhiên, sparse activation không tự động đồng nghĩa interpretability, disentanglement hoặc generalization tốt. Các tính chất đó cần được đo riêng.

## 5. L1 activation penalty

Một cách đơn giản là phạt trị tuyệt đối của latent activations:

\[
\mathcal{L}_{L1}
=
\frac{1}{B d_z}
\sum_{i=1}^{B}\sum_{j=1}^{d_z}|z_{ij}|.
\]

Objective:

\[
\mathcal{L}
=
\mathcal{L}_{rec}
+\lambda_s\mathcal{L}_{L1}.
\]

L1 khuyến khích nhiều activation tiến gần 0. Mức sparsity phụ thuộc activation function, scale của z và lambda_s.

### 5.1. L1 trên activation và L1 trên weights

Hai penalty khác nhau:

- L1 activation phạt output của encoder, trực tiếp khuyến khích latent code thưa.
- L1 weight phạt tham số mạng, khuyến khích một số trọng số tiến gần 0.

Weight sparsity không bảo đảm activation sparsity. Nếu mục tiêu là latent code thưa, hãy đo và regularize z.

### 5.2. ReLU và activation âm

Nếu latent dùng ReLU, z không âm và L1 penalty tương đương tổng activation. Nếu latent dùng tanh, trị tuyệt đối cần thiết vì activation có thể âm. Phải hiểu range của latent trước khi diễn giải mean activation.

## 6. KL sparsity penalty

Một cách khác là đặt target average activation rho nhỏ, rồi phạt sai lệch giữa activation trung bình của mỗi latent unit và rho.

Với activation nằm trong (0,1), có thể định nghĩa:

\[
\hat{\rho}_j
=\frac{1}{B}\sum_{i=1}^{B}z_{ij}.
\]

KL penalty cho từng unit:

\[
KL(\rho\|\hat{\rho}_j)
=
\rho\log\frac{\rho}{\hat{\rho}_j}
+(1-\rho)\log
\frac{1-\rho}{1-\hat{\rho}_j}.
\]

Tổng penalty:

\[
\mathcal{L}_{KL}
=\sum_{j=1}^{d_z}KL(\rho\|\hat{\rho}_j).
\]

Rho thường nhỏ hơn 0.5, nhưng phải chọn theo dữ liệu và kiến trúc. Công thức này giả định activation có miền như xác suất; sigmoid bottleneck là lựa chọn thường gặp.

### 6.1. Numerical stability

Nếu rho_hat gần 0 hoặc 1, log có thể không ổn định. Dùng clamp epsilon trước khi tính log. Epsilon không nên quá lớn đến mức làm thay đổi objective đáng kể.

### 6.2. Batch estimate

rho_hat được ước lượng từ batch. Batch quá nhỏ có thể làm penalty dao động; moving average có thể ổn định thống kê nhưng thay đổi cách tối ưu. Khi báo cáo, nêu rõ penalty tính trên batch, minibatch average hay running estimate.

### 6.3. L1 hay KL?

| Tiêu chí | L1 activation | KL sparsity |
|---|---|---|
| Cách điều khiển | Phạt tổng độ lớn activation | Đặt target mean activation rho |
| Activation | Có thể dùng nhiều miền | Thường cần activation trong (0,1) |
| Hyperparameter | Lambda_s | Rho và beta_s |
| Đặc điểm | Đơn giản, dễ triển khai | Kiểm soát mức hoạt động trung bình theo unit |
| Rủi ro | Scale z ảnh hưởng penalty | Nhạy với clamp và batch estimate |

Không có penalty tốt nhất cho mọi bài toán. So sánh bằng validation và theo dõi cả reconstruction lẫn sparsity.

## 7. Denoising autoencoder

Denoising autoencoder (DAE) nhận một phiên bản bị làm nhiễu của dữ liệu nhưng học tái tạo dữ liệu sạch.

Gọi q(x_tilde | x) là corruption process:

\[
\tilde{x}\sim q(\tilde{x}\mid x).
\]

Encoder và decoder tạo:

\[
z=f_{\theta}(\tilde{x}),
\qquad
\hat{x}=g_{\phi}(z).
\]

Objective:

\[
\mathcal{L}_{DAE}
=
\mathbb{E}_{x\sim p_{data}}
\mathbb{E}_{\tilde{x}\sim q(\tilde{x}\mid x)}
[\ell(x,g_{\phi}(f_{\theta}(\tilde{x})))].
\]

Input là x_tilde, target vẫn là x sạch. Nếu target cũng bị làm nhiễu giống input, mô hình không được huấn luyện đúng mục tiêu denoising.

### 7.1. Ý tưởng học

Mô hình không thể chỉ sao chép nguyên xi input bị nhiễu nếu muốn giảm loss trên target sạch. Nó phải học cấu trúc và tương quan của dữ liệu để khôi phục phần bị hỏng.

DAE có thể học representation ổn định trước corruption distribution đã chọn. Nó không bảo đảm khử được loại noise hoàn toàn khác với noise trong huấn luyện.

## 8. Các kiểu corruption

Corruption process cần mô phỏng biến dạng có thể gặp trong ứng dụng.

### 8.1. Gaussian noise

\[
\tilde{x}=x+\epsilon,
\qquad
\epsilon\sim\mathcal{N}(0,\sigma^2I).
\]

Sigma điều khiển mức nhiễu. Với dữ liệu chuẩn hóa, sigma phải tương thích với scale feature. Có thể clip về miền hợp lệ nếu dữ liệu có giới hạn, nhưng clipping làm thay đổi phân phối noise.

### 8.2. Masking noise

Chọn một số chiều rồi thay bằng 0 hoặc mask token. Với ảnh, có thể che pixel/patch; với bảng, che feature; với chuỗi, che frame hoặc đoạn thời gian.

Masking noise khuyến khích mô hình suy luận giá trị bị thiếu từ ngữ cảnh. Cần phân biệt mask thật trong dữ liệu production với mask augmentation được tạo khi training.

### 8.3. Salt-and-pepper noise

Với dữ liệu ảnh, một số pixel bị thay bằng giá trị cực trị. Kiểu corruption này có thể dùng để huấn luyện phục hồi ảnh bị nhiễu impulse. Mức corruption phải tương thích với dữ liệu và mục tiêu.

### 8.4. Audio corruption

Với waveform hoặc spectrogram, corruption có thể gồm additive noise, band masking, time masking, channel dropout hoặc reverberation augmentation. Noise cần giữ đúng đơn vị và sample rate. Nếu tạo noise ở waveform, phải đảm bảo scale âm lượng phù hợp; nếu tạo ở spectrogram, phải hiểu feature domain.

### 8.5. Corruption theo domain

Không nên áp một noise process chung cho mọi loại dữ liệu. Ví dụ:
- Tabular: feature dropout, missing values, measurement noise.
- Image: Gaussian, blur, masking, compression artifacts.
- Audio: background noise, reverberation, time/frequency masking.
- Time series: missing intervals, jitter hoặc sensor noise.
- Graph: edge dropout hoặc feature masking, nhưng phải giữ semantics và tránh biến đổi target edges sai quy tắc.

## 9. So sánh ba họ autoencoder

| Thuộc tính | Undercomplete AE | Sparse AE | Denoising AE |
|---|---|---|---|
| Ràng buộc chính | Latent dimension nhỏ | Activation thưa | Input bị corruption |
| Objective | Reconstruction | Reconstruction + sparsity penalty | Clean reconstruction từ noisy input |
| Latent dimension | Thường nhỏ hơn input | Có thể nhỏ hoặc overcomplete | Không bắt buộc nhỏ |
| Inductive bias | Nén qua bottleneck | Dùng ít latent units cho mỗi mẫu | Bền vững với corruption đã chọn |
| Hyperparameters | Latent size, depth | Lambda/rho/beta, latent size | Noise type/level, corruption rate |
| Rủi ro | Mất chi tiết do bottleneck | Underactive/over-regularized units | Học noise model không đại diện |
| Đánh giá trọng tâm | Reconstruction và downstream utility | Reconstruction, sparsity và downstream utility | Clean reconstruction từ noisy input và robustness |

Các biến thể có thể kết hợp: undercomplete denoising AE hoặc sparse denoising AE. Khi kết hợp, cần ablation để biết lợi ích đến từ bottleneck, sparsity hay corruption objective.

## 10. Reconstruction loss và lựa chọn output

### 10.1. Mean squared error

\[
MSE=\frac{1}{D}\sum_{j=1}^{D}(x_j-\hat{x}_j)^2.
\]

MSE nhạy với sai số lớn và thường phù hợp với dữ liệu liên tục. Với ảnh, MSE có thể làm output mượt và mất chi tiết sắc nét.

### 10.2. Mean absolute error

\[
MAE=\frac{1}{D}\sum_{j=1}^{D}|x_j-\hat{x}_j|.
\]

MAE ít bị outlier chi phối hơn MSE, nhưng gradient không thay đổi theo độ lớn sai số như MSE.

### 10.3. Binary cross-entropy

Với target trong [0,1] và decoder sigmoid, BCE có thể phù hợp nếu mô hình hóa mỗi chiều như Bernoulli. Nếu dữ liệu liên tục chỉ được scale về [0,1], việc dùng BCE vẫn là một lựa chọn objective cần được biện minh, không phải quy tắc mặc định.

### 10.4. Mixed reconstruction objective

Với dữ liệu nhiều loại trường, có thể dùng loss riêng:
- MSE/MAE cho numerical fields.
- BCE cho binary fields.
- Cross-entropy cho categorical fields.
- Spectral loss cho audio features.

Tổng loss cần scale/weight để một nhóm feature có nhiều chiều không lấn át nhóm khác.

## 11. Undercomplete AE: thiết kế kiến trúc

Một MLP undercomplete AE cho vector input:

\[
x\in\mathbb R^{d_x}
\rightarrow h
\rightarrow z\in\mathbb R^{d_z}
\rightarrow \hat{h}
\rightarrow \hat{x}.
\]

Chọn d_z nhỏ hơn d_x. Hidden dimensions có thể giảm dần về bottleneck rồi tăng đối xứng ở decoder, nhưng đối xứng không bắt buộc.

### 11.1. Latent size sweep

Thử nhiều latent dimensions, ví dụ 8, 16, 32, 64. Với mỗi cấu hình:
- Huấn luyện cùng split.
- Dùng cùng loss và optimizer budget.
- Theo dõi train/validation reconstruction.
- Đánh giá downstream task nếu representation được dùng tiếp.
- Ghi model size, latency và memory.

Reconstruction tốt nhất có thể thuộc latent size lớn nhất, nhưng representation nhỏ hơn có thể tiết kiệm tài nguyên và đủ tốt cho downstream task.

### 11.2. Bottleneck quá nhỏ

Dấu hiệu:
- Train và validation reconstruction đều cao.
- Output mất cấu trúc quan trọng.
- Downstream performance giảm.
- Latent codes khác nhau không phân biệt được mẫu.

Cách xử lý: tăng latent size, cải thiện preprocessing, tăng model capacity có kiểm soát hoặc dùng loss phản ánh chi tiết quan trọng.

### 11.3. Bottleneck quá lớn

Nếu latent dimension gần bằng hoặc lớn hơn input, mô hình có thể học gần identity mapping, đặc biệt khi decoder đủ mạnh. Reconstruction tốt nhưng latent representation có thể không nén hay loại bỏ yếu tố không cần thiết.

Có thể thêm regularization, noise, sparsity hoặc đánh giá downstream để tránh chỉ tối ưu tái tạo.

## 12. Sparse AE: chọn sparsity target

Sparsity target phải được chọn theo mục tiêu và activation statistics. Nếu rho quá thấp, nhiều unit gần như không bao giờ hoạt động; nếu rho quá cao, penalty không còn khuyến khích sparsity rõ rệt.

Theo dõi:
- Mean activation theo từng unit.
- Tỷ lệ activation gần 0.
- Số active units trung bình trên mỗi mẫu.
- Phân phối activation.
- Dead units.
- Reconstruction loss.

### 12.1. Dead units

Một latent unit có activation gần 0 trên hầu hết dữ liệu có thể là dead unit. Một vài dead units không nhất thiết gây vấn đề nếu representation vẫn đủ capacity, nhưng tỷ lệ lớn có thể báo hiệu sparsity quá mạnh hoặc optimization kém.

### 12.2. Active units per sample

Đặt threshold tau, có thể đo:

\[
K_i=\sum_j \mathbb{1}(|z_{ij}|>\tau).
\]

Tau cần được định nghĩa theo activation scale. Không so sánh K giữa hai model nếu normalization hoặc latent activation scale khác nhau mà không chuẩn hóa cách đo.

### 12.3. Unit usage across dataset

Sparsity per sample khác với việc chỉ một vài unit được dùng trong toàn bộ dataset. Một representation tốt có thể dùng nhiều unit khác nhau ở các mẫu khác nhau nhưng mỗi mẫu chỉ kích hoạt một phần nhỏ. Hãy báo cả sparsity theo mẫu và unit utilization trên dataset.

## 13. Denoising AE: chọn noise level

Noise quá nhẹ khiến task gần reconstruction identity; noise quá mạnh có thể xóa thông tin không thể khôi phục. Chọn corruption level theo:
- Noise thực tế của dữ liệu.
- Độ khó cần giải quyết.
- Tần suất và mức độ thiếu dữ liệu.
- Mức biến dạng có thể chấp nhận.
- Năng lực model và context có sẵn.

### 13.1. Noise curriculum

Có thể bắt đầu với noise nhẹ rồi tăng dần, hoặc lấy sigma ngẫu nhiên trong một khoảng để model gặp nhiều mức corruption. Cần đánh giá riêng theo từng noise level; một điểm trung bình có thể che giấu model thất bại ở noise mạnh.

### 13.2. Train-clean và train-noisy

Với DAE, input huấn luyện là noisy view còn target là clean sample. Validation/test phải giữ cặp noisy-clean được tạo bằng quy trình xác định. Không tạo noise từ target test để cập nhật model hoặc chọn hyperparameters ngoài validation protocol.

### 13.3. Noise mismatch

Nếu train dùng Gaussian noise nhưng production gặp clipping, reverberation hoặc missing bursts, model có thể không robust. Hãy tạo corruption suite đại diện và báo metric theo từng loại corruption.

## 14. Regularization bổ sung

Autoencoder có thể dùng:
- Weight decay.
- Dropout.
- Early stopping.
- Data augmentation.
- Noise injection.
- Sparsity penalty.
- Latent norm penalty.
- Contractive penalty trong các thiết kế phù hợp.

Không nên bật tất cả cùng lúc. Mỗi regularizer thay đổi objective và có thể tương tác với bottleneck hoặc denoising.

### 14.1. Weight decay

Weight decay hạn chế độ lớn tham số, thường triển khai với AdamW. Nó regularize weights chứ không trực tiếp bảo đảm sparse latent codes.

### 14.2. Dropout

Dropout tắt ngẫu nhiên một phần activation trong training. Nó có thể khuyến khích biểu diễn phân tán/robust, nhưng không tương đương với L1 sparsity penalty hay input corruption DAE.

### 14.3. Early stopping

Theo dõi validation reconstruction hoặc metric downstream. Dừng khi metric không cải thiện theo patience đã định. Không chọn epoch theo test score.

## 15. Ví dụ PyTorch: undercomplete autoencoder

Ví dụ dùng vector đầu vào đã chuẩn hóa về [0,1]. Encoder nén input 784 chiều xuống latent 32 chiều. Decoder dùng sigmoid để tạo output trong [0,1].

```python
import torch
import torch.nn as nn

class UndercompleteAE(nn.Module):
    def __init__(self, input_dim=784, latent_dim=32):
        super().__init__()

        self.encoder = nn.Sequential(
            nn.Linear(input_dim, 256),
            nn.ReLU(),
            nn.Linear(256, 64),
            nn.ReLU(),
            nn.Linear(64, latent_dim),
        )

        self.decoder = nn.Sequential(
            nn.Linear(latent_dim, 64),
            nn.ReLU(),
            nn.Linear(64, 256),
            nn.ReLU(),
            nn.Linear(256, input_dim),
            nn.Sigmoid(),
        )

    def forward(self, x):
        z = self.encoder(x)
        reconstruction = self.decoder(z)
        return reconstruction, z


model = UndercompleteAE(input_dim=784, latent_dim=32)
```

### 15.1. Training step

```python
import torch.nn.functional as F

model.train()
optimizer = torch.optim.AdamW(
    model.parameters(),
    lr=1e-3,
    weight_decay=1e-5,
)

for images, _ in train_loader:
    x = images.view(images.size(0), -1)

    reconstruction, z = model(x)
    loss = F.mse_loss(reconstruction, x)

    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    optimizer.step()
```

Đây là training step minh họa. Pipeline hoàn chỉnh cần epoch loop, validation, checkpointing, seed control và data normalization được fit trên train. Nếu input không thuộc [0,1], sigmoid output có thể không phù hợp.

## 16. Ví dụ PyTorch: sparse autoencoder với L1

Có thể dùng cùng kiến trúc encoder-decoder nhưng thêm penalty trên latent activation:

```python
def sparse_ae_loss(x, reconstruction, z, lambda_sparse=1e-3):
    reconstruction_loss = F.mse_loss(reconstruction, x)
    sparsity_loss = z.abs().mean()

    total_loss = (
        reconstruction_loss
        + lambda_sparse * sparsity_loss
    )

    return total_loss, {
        "reconstruction": reconstruction_loss.detach(),
        "sparsity": sparsity_loss.detach(),
    }


model = UndercompleteAE(input_dim=784, latent_dim=64)
optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)

for images, _ in train_loader:
    x = images.view(images.size(0), -1)
    reconstruction, z = model(x)

    loss, parts = sparse_ae_loss(
        x,
        reconstruction,
        z,
        lambda_sparse=1e-3,
    )

    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    optimizer.step()
```

Ở đây latent size 64 vẫn nhỏ hơn input 784, nhưng có thể tăng lên lớn hơn input để tạo overcomplete sparse AE. Lambda_sparse phải được tune trên validation. Nên log hai thành phần loss riêng, không chỉ tổng loss.

## 17. Ví dụ PyTorch: KL sparsity penalty

KL penalty thường dùng sigmoid latent activations để có miền (0,1).

```python
def kl_sparsity_penalty(z, rho=0.05, eps=1e-6):
    # z phải là activation trong (0, 1), ví dụ sigmoid output
    rho_hat = z.mean(dim=0).clamp(eps, 1.0 - eps)
    rho_value = torch.full_like(rho_hat, rho)

    kl = (
        rho_value * torch.log(rho_value / rho_hat)
        + (1.0 - rho_value)
        * torch.log((1.0 - rho_value) / (1.0 - rho_hat))
    )

    return kl.sum()


# Ví dụ encoder có sigmoid ở bottleneck:
class KLSparseAE(nn.Module):
    def __init__(self, input_dim=784, latent_dim=128):
        super().__init__()
        self.encoder = nn.Sequential(
            nn.Linear(input_dim, 256),
            nn.ReLU(),
            nn.Linear(256, latent_dim),
            nn.Sigmoid(),
        )
        self.decoder = nn.Sequential(
            nn.Linear(latent_dim, 256),
            nn.ReLU(),
            nn.Linear(256, input_dim),
            nn.Sigmoid(),
        )

    def forward(self, x):
        z = self.encoder(x)
        return self.decoder(z), z
```

### 17.1. Loss và batch estimate

```python
model = KLSparseAE(input_dim=784, latent_dim=128)
optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)
beta_sparse = 1e-2

for images, _ in train_loader:
    x = images.view(images.size(0), -1)
    reconstruction, z = model(x)
    rec_loss = F.binary_cross_entropy(reconstruction, x)
    sparse_loss = kl_sparsity_penalty(z, rho=0.05)
    loss = rec_loss + beta_sparse * sparse_loss

    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    optimizer.step()
```

Biến beta_sparse cần được khai báo và tune. Với batch nhỏ, rho_hat dao động mạnh; theo dõi running statistics trên train để hiểu activation usage. Không dùng validation/test batches để cập nhật running estimate trong training.

## 18. Ví dụ PyTorch: denoising autoencoder

Ví dụ tạo Gaussian corruption cho input trong [0,1], clip về miền hợp lệ và dùng clean input làm target.

```python
def add_gaussian_noise(x, sigma=0.2):
    noisy = x + sigma * torch.randn_like(x)
    return noisy.clamp(0.0, 1.0)


model = UndercompleteAE(input_dim=784, latent_dim=64)
optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)

for images, _ in train_loader:
    clean = images.view(images.size(0), -1)
    noisy = add_gaussian_noise(clean, sigma=0.2)

    reconstruction, z = model(noisy)
    loss = F.mse_loss(reconstruction, clean)

    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    optimizer.step()
```

Input của model là noisy; target của loss là clean. Nếu vô tình tính loss giữa reconstruction và noisy, mô hình sẽ học tái tạo noise thay vì loại bỏ noise.

### 18.1. Masking noise

```python
def add_masking_noise(x, drop_probability=0.25):
    keep_mask = (
        torch.rand_like(x) >= drop_probability
    ).to(x.dtype)
    return x * keep_mask


noisy = add_masking_noise(clean, drop_probability=0.25)
reconstruction, z = model(noisy)
loss = F.mse_loss(reconstruction, clean)
```

Masking có thể phù hợp với missing-feature recovery hoặc patch reconstruction. Cần đảm bảo giá trị 0 là mask sentinel phù hợp; nếu 0 là giá trị thực, model có thể khó phân biệt missing với observed zero trừ khi có mask indicator riêng.

## 19. Đánh giá reconstruction

### 19.1. Reconstruction MSE/MAE

Tính metric trên validation/test độc lập. Với DAE, input là noisy sample nhưng target là clean sample. Với ordinary AE, input và target đều là clean sample.

Nên báo metric theo sample và theo feature group khi dữ liệu có nhiều loại trường. Một MSE tổng có thể bị chi phối bởi feature scale lớn.

### 19.2. Ảnh

Với ảnh, có thể xem:
- MSE/MAE hoặc PSNR.
- SSIM cho cấu trúc thị giác.
- Visual inspection theo các nhóm lỗi.
- Downstream accuracy nếu latent được dùng làm representation.

PSNR và SSIM bổ sung cho pixel error nhưng không thay thế đánh giá task. Ảnh nhìn mượt có thể đã mất chi tiết nhỏ quan trọng.

### 19.3. Audio và time series

Với audio, có thể đo waveform loss hoặc spectral/log-spectral distances, tùy mục tiêu. Với time series, xem MAE/MSE theo channel, forecasting/reconstruction error theo thời điểm và khả năng giữ event hiếm.

Không so metric giữa các pipeline nếu sample rate, windowing, normalization hoặc feature scaling khác nhau.

## 20. Đánh giá sparsity và representation quality

Reconstruction loss thấp không chứng minh latent representation thưa đúng mức. Cần đo:

- Mean absolute activation.
- Fraction of activations dưới threshold.
- Active units per sample.
- Fraction of units được dùng trên toàn dataset.
- Dead-unit ratio.
- Downstream task performance.

### 20.1. Threshold sparsity

Với threshold tau:

\[
S_{\tau}
=
1-\frac{1}{B d_z}
\sum_{i,j}\mathbb{1}(|z_{ij}|>\tau).
\]

S_tau là tỷ lệ activation không vượt threshold. Threshold phải được cố định trước khi so sánh hoặc chọn trên validation; báo cả giá trị threshold và activation scale.

### 20.2. Downstream evaluation

Nếu latent được dùng cho classification, clustering hoặc retrieval, hãy freeze encoder và huấn luyện một probe đơn giản theo protocol. So sánh với raw input, PCA và baseline representation. Điều này kiểm tra latent giữ thông tin hữu ích cho task chứ không chỉ tái tạo input.

## 21. Denoising evaluation và robustness

DAE cần được đánh giá trên nhiều corruption levels:

| Corruption | Mức cần kiểm tra | Metric |
|---|---|---|
| Gaussian noise | Nhiều sigma | MSE/MAE, PSNR nếu là ảnh |
| Masking | Nhiều drop rates | Error trên vùng bị che và toàn mẫu |
| Blur/compression | Mức biến dạng khác nhau | Reconstruction metric và visual review |
| Audio background noise | Nhiều SNR/noise types | Spectral metric và downstream ASR/event metric |
| Missing time intervals | Nhiều gap lengths | Error trên vùng thiếu và toàn chuỗi |

### 21.1. Error trên vùng bị corrupt

Với masking noise, cần báo riêng reconstruction error ở vị trí bị che và vị trí không bị che. Model có thể tái tạo tốt phần còn nguyên nhưng thất bại ở vùng cần khôi phục.

### 21.2. Generalization sang noise chưa thấy

Tách corruption types dùng trong training khỏi corruption types chỉ dùng evaluation. Điều này đo robustness ngoài phân phối noise đã học. Không tune model trên test corruption.

### 21.3. Identity baseline

So DAE với baseline giữ nguyên noisy input. Nếu model không cải thiện trên corruption suite, denoising objective hoặc kiến trúc chưa mang lại giá trị thực tế.

## 22. Autoencoder cho anomaly detection

Một ứng dụng phổ biến là huấn luyện AE trên dữ liệu bình thường rồi dùng reconstruction error làm anomaly score:

\[
s(x)=\ell(x,\hat{x}).
\]

Ý tưởng là mẫu bình thường có thể được tái tạo tốt hơn mẫu bất thường. Tuy nhiên, neural network có thể tái tạo cả anomaly nếu capacity lớn hoặc anomaly gần phân phối train. Reconstruction error không phải xác suất anomaly.

### 22.1. Protocol

1. Xác định tập train đại diện cho normal data.
2. Fit preprocessing chỉ trên train.
3. Huấn luyện AE theo objective đã chọn.
4. Dùng validation để chọn threshold và hyperparameters.
5. Đánh giá test có nhãn độc lập.
6. Báo precision, recall, F1, AUROC, AUPRC và false alarm rate phù hợp.

### 22.2. Chọn threshold

Có thể chọn threshold theo false positive rate mục tiêu trên validation normal data, hoặc tối ưu metric đã định trước trên validation có nhãn. Không chọn threshold bằng cách tối ưu test performance.

### 22.3. Per-feature residual

Với dữ liệu bảng, anomaly có thể chỉ xuất hiện ở một số trường. Có thể xem residual theo feature, nhóm feature hoặc weighted score. Nếu dùng weights, cần chọn trên validation và giải thích ý nghĩa.

### 22.4. Sparse/denoising AE trong anomaly detection

Sparse AE có thể tạo representation có cấu trúc nhưng không đảm bảo anomaly error cao hơn. DAE có thể học bỏ qua nhiễu nhỏ; điều đó hữu ích với sensor noise nhưng có thể làm anomaly yếu bị khôi phục như noise. Cần xác định anomaly cần phát hiện có giống corruption augmentation hay không.

## 23. Chia dữ liệu và tránh leakage

Với autoencoder, leakage có thể xảy ra dù không có labels:
- Fit scaler/normalizer trên toàn bộ dataset.
- Dùng test data để chọn latent dimension hoặc noise level.
- Tạo overlapping windows rồi chia ngẫu nhiên theo window.
- Đưa cùng recording/entity vào train và test.
- Chọn anomaly threshold theo test labels.
- Dùng duplicate hoặc near-duplicate samples ở nhiều split.

Chia theo entity, recording, session hoặc thời gian phù hợp mục tiêu deployment. Với time series, thường cần temporal split. Với anomaly detection, cần giữ test anomalies hoàn toàn độc lập theo protocol.

## 24. Thiết kế benchmark so sánh ba họ AE

Một thí nghiệm có thể so sánh undercomplete, sparse và denoising AE trên cùng dữ liệu.

### 24.1. Kiểm soát

- Cùng train/validation/test split.
- Cùng input normalization.
- Cùng encoder/decoder capacity nếu mục tiêu là so objective.
- Cùng optimizer và training budget.
- Ghi latent dimension và số tham số.
- Chọn hyperparameters bằng validation.
- Dùng nhiều seed nếu có ngân sách.
- Báo inference latency và memory nếu model được triển khai.

Nếu sparse AE có latent size lớn hơn undercomplete AE, hãy báo rõ vì đây là thay đổi capacity đồng thời với objective.

### 24.2. Bảng kết quả

| Model | Latent dim | Objective | Clean recon | Corrupted recon | Sparsity | Downstream score |
|---|---:|---|---:|---:|---:|---:|
| Undercomplete AE | Đo | Reconstruction | Đo | Đo | Đo | Đo |
| Sparse AE | Đo | Recon + sparsity | Đo | Đo | Đo | Đo |
| Denoising AE | Đo | Noisy-to-clean | Đo | Đo | Đo | Đo |
| Sparse DAE | Đo | Recon + sparsity + corruption | Đo | Đo | Đo | Đo |

Không điền số liệu giả định vào benchmark thật. Metric phải được tính trên đúng split và đúng corruption protocol.

### 24.3. Ablation

Có thể thay đổi:
- Latent dimension.
- Sparsity coefficient lambda.
- KL target rho.
- Corruption type.
- Noise sigma/drop rate.
- Decoder capacity.
- Reconstruction loss.
- Weight decay/dropout.

Mỗi ablation cần ghi giả thuyết, metric chính và điều kiện giữ cố định.

## 25. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Reconstruction tốt nhưng latent vô ích | Model học identity mapping hoặc decoder quá mạnh | Probe latent và so với PCA/raw input |
| Undercomplete AE mất chi tiết | Bottleneck quá nhỏ | Sweep latent dimensions và xem error slices |
| Sparse AE reconstruction kém | Lambda quá lớn hoặc rho quá thấp | Log từng loss term và activation statistics |
| Sparse AE không thưa | Penalty quá nhỏ hoặc activation scale lớn | Đo active units và fraction dưới threshold |
| Nhiều dead units | Regularization quá mạnh hoặc optimization kém | Theo dõi unit utilization |
| KL penalty NaN | rho_hat sát 0/1 hoặc log không clamp | Clamp ổn định và kiểm tra activation domain |
| DAE tái tạo cả noise | Target cũng bị corrupt hoặc corruption quá nhẹ | Kiểm tra noisy input/clean target pair |
| DAE làm mờ chi tiết | Noise quá mạnh hoặc MSE ưu tiên output trung bình | Đánh giá chi tiết và thử loss/architecture phù hợp |
| Robust với Gaussian nhưng fail noise thật | Corruption mismatch | Tạo corruption suite theo deployment |
| Anomaly score không tách lớp | Normal train không đại diện hoặc AE tái tạo anomaly | Phân tích score distribution và feature residual |
| Validation tốt, test kém | Leakage, domain shift hoặc tuning quá mức | Audit split và preprocessing |
| Kết quả không tái lập | Seed, data order hoặc noise generation thay đổi | Lưu seed, config và generator state |

## 26. Bài tập tự luyện và đáp án đối chiếu

### Bài 1 — Undercomplete bottleneck

Input có 500 chiều, latent code có 40 chiều. Đây có phải undercomplete AE không? Bottleneck tạo ra ràng buộc gì?

<details>
<summary>Đáp án bài 1</summary>

Có, vì 40 nhỏ hơn 500. Encoder phải nén dữ liệu qua 40 tọa độ latent, nên không thể giữ mọi biến thiên độc lập của input nếu chúng không thể biểu diễn trong bottleneck. Mô hình ưu tiên thông tin giúp giảm reconstruction loss.

</details>

### Bài 2 — Sparse khác undercomplete

Một AE có input 100 chiều và latent 256 chiều, nhưng penalty khuyến khích mỗi mẫu chỉ kích hoạt khoảng 10 units. Đây có thể là sparse AE không?

<details>
<summary>Đáp án bài 2</summary>

Có. Latent dimension lớn hơn input nên không undercomplete theo định nghĩa bottleneck, nhưng activation thưa tạo sparse representation. Sparse AE có thể overcomplete.

</details>

### Bài 3 — L1 activation

Latent vector của một mẫu là [0, 0.2, -0.1, 0, 0.7]. Tính mean absolute activation.

<details>
<summary>Đáp án bài 3</summary>

Tổng trị tuyệt đối = 0 + 0,2 + 0,1 + 0 + 0,7 = 1,0. Có 5 units nên mean absolute activation = 1,0/5 = 0,2.

</details>

### Bài 4 — Denoising target

Khi input là x_tilde được tạo bằng cách thêm Gaussian noise vào x, target của reconstruction loss nên là gì? Vì sao?

<details>
<summary>Đáp án bài 4</summary>

Target phải là x sạch. Mục tiêu DAE là khôi phục dữ liệu gốc từ phiên bản bị corrupt. Nếu target cũng là noisy input, mô hình được khuyến khích tái tạo noise.

</details>

### Bài 5 — Chọn corruption

Một cảm biến thỉnh thoảng mất hẳn một số trường đo, không phải nhiễu Gaussian nhỏ. Corruption augmentation nào phù hợp hơn để bắt đầu?

<details>
<summary>Đáp án bài 5</summary>

Feature masking hoặc missing-value corruption phù hợp hơn vì mô phỏng việc trường dữ liệu bị thiếu. Cần giữ mask indicator nếu giá trị zero cũng hợp lệ và đánh giá trên các kiểu missingness đại diện.

</details>

### Bài 6 — KL sparsity

Vì sao KL sparsity penalty thường dùng sigmoid activation ở latent layer?

<details>
<summary>Đáp án bài 6</summary>

Công thức KL so sánh rho và rho_hat như các giá trị trong (0,1). Sigmoid đưa activation vào miền này, giúp diễn giải rho_hat như mức hoạt động trung bình. Cần clamp để tránh log 0.

</details>

### Bài 7 — Anomaly threshold

Vì sao không nên chọn anomaly threshold bằng cách tối ưu F1 trực tiếp trên test set?

<details>
<summary>Đáp án bài 7</summary>

Điều đó dùng thông tin test để điều chỉnh hệ thống và làm kết quả test lạc quan. Threshold phải được chọn trên validation hoặc theo false-positive target đã định trước, rồi đánh giá một lần trên test độc lập.

</details>

### Bài 8 — Reconstruction loss và downstream task

Model A có MSE thấp hơn model B, nhưng model B cho classification probe tốt hơn. Có thể kết luận model A học representation tốt hơn không?

<details>
<summary>Đáp án bài 8</summary>

Không thể kết luận như vậy. Model A tái tạo input tốt hơn theo MSE, nhưng model B có thể giữ thông tin hữu ích hơn cho classification. Cần đánh giá theo mục tiêu sử dụng representation.

</details>

### Bài 9 — Noise mismatch

DAE được train với Gaussian noise nhưng production có reverberation và clipping. Cần bổ sung bước đánh giá nào?

<details>
<summary>Đáp án bài 9</summary>

Tạo evaluation suite riêng với reverberation và clipping ở các mức đại diện, không dùng chúng để train/tune nếu là test. Đo reconstruction và downstream quality theo từng corruption type để phát hiện domain mismatch.

</details>

### Bài 10 — Thiết kế benchmark

Đề xuất protocol so sánh undercomplete AE, sparse AE và DAE. Nêu ít nhất bốn yếu tố cần kiểm soát và bốn metric nên báo.

<details>
<summary>Gợi ý đáp án bài 10</summary>

Kiểm soát data split, preprocessing, encoder/decoder capacity, optimizer/training budget, seed và validation-based model selection. Báo clean reconstruction MSE/MAE, corrupted reconstruction error, activation sparsity/active units, downstream score, latency và memory nếu cần. Với DAE phải giữ clean targets và công bố corruption type/level. Với sparse AE phải báo latent dimension cùng penalty coefficient/target rho.

</details>

## 27. Checklist trước khi huấn luyện và đánh giá

- [ ] Đã xác định mục tiêu: nén, học representation, sparsity, denoising hay anomaly detection.
- [ ] Đã chọn latent dimension và ghi rõ undercomplete/overcomplete.
- [ ] Đã chọn activation ở latent layer phù hợp với sparsity objective.
- [ ] Đã phân biệt activation penalty với weight regularization.
- [ ] Đã xác định L1 coefficient hoặc KL target rho/beta.
- [ ] Đã xác định corruption process và noise levels nếu dùng DAE.
- [ ] Đã bảo đảm DAE input bị corrupt nhưng target là clean sample.
- [ ] Đã chọn reconstruction loss phù hợp kiểu dữ liệu và scale.
- [ ] Đã fit normalization/preprocessing chỉ trên train.
- [ ] Đã chia dữ liệu theo entity/session/time để tránh leakage.
- [ ] Đã theo dõi reconstruction và regularization terms riêng.
- [ ] Đã đo activation sparsity, active units và dead-unit ratio.
- [ ] Đã đánh giá trên clean và corruption suites phù hợp.
- [ ] Đã dùng validation để chọn hyperparameters/threshold.
- [ ] Đã đánh giá downstream utility nếu latent dùng cho tác vụ khác.
- [ ] Đã lưu model, preprocessing, corruption config, seed và metric protocol.

## 28. Ghi nhớ cốt lõi

Undercomplete AE tạo bottleneck bằng latent dimension nhỏ hơn input. Sparse AE khuyến khích mỗi mẫu chỉ sử dụng một phần nhỏ latent units bằng L1 activation penalty hoặc KL sparsity penalty; latent dimension có thể nhỏ hoặc overcomplete. Denoising AE nhận input bị corruption nhưng học tái tạo target sạch, nhờ đó có thể học biểu diễn bền vững với loại biến dạng đã mô phỏng.

Ba cách tiếp cận có thể kết hợp nhưng không thay thế lẫn nhau. Bottleneck điều khiển capacity qua số chiều, sparsity điều khiển pattern activation, còn denoising thay đổi quan hệ giữa input và target. Đánh giá cần tách reconstruction quality, activation sparsity, robustness và downstream utility. Với anomaly detection, reconstruction error chỉ là anomaly score cần được kiểm chứng và threshold phải chọn trên validation.

Với **AI_DEEP_LEARNING**, hãy chọn autoencoder theo mục tiêu thực tế, thiết kế objective khớp với dữ liệu và kiểm soát preprocessing/split để tránh leakage. Một mô hình tái tạo tốt chưa chắc tạo representation tốt; một latent code thưa chưa chắc dễ diễn giải; và một DAE chỉ robust trong phạm vi corruption mà nó được huấn luyện hoặc kiểm chứng.
