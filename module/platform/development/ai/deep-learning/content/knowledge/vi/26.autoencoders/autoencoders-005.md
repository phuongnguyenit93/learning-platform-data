# Lựa chọn kích thước latent space và đánh giá thông tin giữ lại

**Latent space** là không gian biểu diễn mà encoder của autoencoder ánh xạ dữ liệu đầu vào vào trước khi decoder tái tạo dữ liệu. Kích thước latent space quyết định một phần năng lực biểu diễn của bottleneck: quá nhỏ có thể làm mất cấu trúc cần thiết, còn quá lớn có thể khiến mô hình ghi nhớ dữ liệu hoặc giữ nhiều chi tiết không hữu ích. Vì vậy, lựa chọn latent dimension cần dựa trên chất lượng tái tạo, mục tiêu sử dụng biểu diễn, khả năng tổng quát hóa, chi phí lưu trữ/tính toán và độ ổn định của kết quả.

Một điểm cần phân biệt là **số chiều latent không đồng nghĩa với lượng thông tin thực sự được sử dụng**. Một latent vector có 128 chiều vẫn có thể chỉ biến thiên đáng kể trên một số chiều; decoder có thể bỏ qua một số tọa độ; và reconstruction tốt chưa chắc giữ lại tín hiệu quan trọng cho một tác vụ downstream. Bài học này xây dựng quy trình đánh giá nhiều góc nhìn để chọn bottleneck có lý do thực nghiệm.

Bài học thuộc chương **Autoencoder** của mô-đun **AI_DEEP_LEARNING**. Mô-đun tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này tập trung vào latent dimension, reconstruction-distortion trade-off, effective latent usage và kiểm chứng thông tin được giữ lại trong biểu diễn.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của encoder, latent representation, bottleneck và decoder.
2. Phân biệt latent dimension với số chiều hiệu dụng và lượng thông tin thực sự được dùng.
3. Phân tích trade-off giữa compression, reconstruction error, generalization và downstream utility.
4. Thiết kế thí nghiệm latent dimension sweep có kiểm soát.
5. Chọn metric tái tạo phù hợp với loại dữ liệu và mục tiêu ứng dụng.
6. Đánh giá latent usage bằng variance, active units, covariance spectrum và ablation.
7. Hiểu vai trò của KL divergence và posterior collapse trong Variational Autoencoder (VAE).
8. So sánh latent size bằng Pareto frontier và validation protocol.
9. Triển khai thí nghiệm bằng PyTorch và báo cáo kết quả có thể tái lập.
10. Tránh data leakage và tránh kết luận quá mức từ reconstruction hoặc visualization.

## 2. Autoencoder và latent bottleneck

Autoencoder học ánh xạ dữ liệu đầu vào về chính nó thông qua hai mạng:

- **Encoder** $f_\theta$: ánh xạ input $x$ thành latent representation $z$.
- **Decoder** $g_\phi$: ánh xạ $z$ thành reconstruction $\hat x$.

$$
z=f_\theta(x),\qquad
\hat x=g_\phi(z).
$$

Mục tiêu cơ bản là giảm reconstruction loss:

$$
\mathcal L_{\mathrm{AE}}=
\mathbb E_{x\sim p_{\mathrm{data}}}
\left[\ell(x,\hat x)\right].
$$

Với dữ liệu vector, một lựa chọn phổ biến là mean squared error (MSE):

$$
\ell_{\mathrm{MSE}}(x,\hat x)
=\frac{1}{D}\sum_{d=1}^{D}(x_d-\hat x_d)^2.
$$

Ở đây $D$ là số chiều của input sau preprocessing. Với ảnh, $D$ có thể là số pixel nhân số channel; với chuỗi thời gian, $D$ có thể là số timestep nhân số feature; với graph, reconstruction có thể bao gồm node features, edges hoặc cả hai.

### Bottleneck và latent dimension

Nếu latent vector có $d_z$ tọa độ:

$$
z\in\mathbb R^{d_z},
$$

thì $d_z$ thường được gọi là latent dimension hoặc bottleneck dimension. Với undercomplete autoencoder, $d_z<D$ và encoder phải nén dữ liệu vào số chiều nhỏ hơn input.

Một latent dimension nhỏ buộc mô hình tìm cách biểu diễn các yếu tố có ích cho reconstruction trong không gian hạn chế. Nhưng nó cũng có thể làm mất chi tiết, đặc biệt khi dữ liệu có nhiều yếu tố độc lập hoặc mục tiêu yêu cầu khôi phục chi tiết nhỏ.

Latent dimension lớn làm tăng khả năng biểu diễn, nhưng không tự động cải thiện chất lượng tổng quát hóa. Mô hình có thể học identity-like mapping, ghi nhớ đặc điểm riêng của train samples hoặc dùng các chiều dư thừa mà không đem lại lợi ích thực tế.

### Undercomplete và overcomplete

| Loại | Đặc điểm | Khi cân nhắc |
| --- | --- | --- |
| Undercomplete AE | $d_z<D$ | Nén, giảm chiều, học biểu diễn gọn |
| Overcomplete AE | $d_z\ge D$ hoặc bottleneck không hạn chế theo số chiều | Học biểu diễn với regularization như sparsity, denoising hoặc contractive penalty |
| Convolutional/spatial AE | Latent có thể là feature map nhiều channel và vị trí | Giữ cấu trúc không gian, ảnh hoặc dữ liệu có topology |

Số chiều không phải yếu tố duy nhất tạo bottleneck. Kiến trúc convolution, stride, pooling, receptive field, sparsity và regularization đều ảnh hưởng lượng thông tin encoder có thể truyền tới decoder.

### Ví dụ trực quan

Giả sử ảnh đầu vào có kích thước $64\times64\times3$, tức 12.288 giá trị pixel. Một AE có latent dimension 64 nén vector này thành 64 số thực. Tỷ lệ số phần tử là $12.288/64=192$ lần. Tuy nhiên, đây chưa phải compression ratio thực tế của hệ thống: cần tính precision lưu latent, metadata, overhead, decoder weights và chi phí truyền/giải mã.

Nếu latent là float32, 64 giá trị chiếm 256 byte trước metadata. Ảnh float32 ban đầu chiếm 49.152 byte. Tỷ lệ này chỉ so sánh payload tensor đầu vào và latent, không bao gồm model weights hoặc preprocessing.

Có thể định nghĩa tỷ lệ nén payload:

$$
\operatorname{CR}=
\frac{\operatorname{bytes}(x)}
{\operatorname{bytes}(z)}.
$$

Nếu dùng quantization hoặc entropy coding, phải tính byte sau coding thực tế; không lấy số chiều latent làm số bit.

## 3. Latent dimension ảnh hưởng điều gì?

### Reconstruction distortion

Khi tăng latent dimension, mô hình thường có thêm khả năng giữ chi tiết để tái tạo. Trong điều kiện cùng kiến trúc, dữ liệu, training budget và tối ưu, train reconstruction error thường không tăng khi capacity tăng; validation error có thể giảm rồi đạt plateau, hoặc tăng nếu mô hình overfit/optimization không ổn định.

Không nên giả định đường validation luôn đơn điệu. Kết quả còn phụ thuộc initialization, regularization, optimizer, training duration và kiến trúc decoder.

### Compression và chi phí

Latent dimension nhỏ thường giảm:

- Số giá trị cần lưu hoặc truyền cho mỗi sample.
- Chi phí xử lý downstream nếu model sử dụng trực tiếp latent.
- Một phần compute của decoder/encoder, tùy kiến trúc.

Tuy vậy, nếu tăng dimension làm tăng số tham số của decoder hoặc số head/layer, tổng model size có thể tăng. Cần đo byte thực tế và latency thay vì suy ra tất cả từ $d_z$.

### Generalization

Một bottleneck quá rộng có thể cho phép mô hình giữ cả nhiễu hoặc đặc điểm riêng của train data. Nhưng latent size nhỏ quá mức cũng có thể khiến biểu diễn thiếu khả năng tổng quát hóa vì không giữ được các yếu tố biến thiên có ý nghĩa.

Để phát hiện overfitting, so sánh train và validation reconstruction metrics, kiểm tra hiệu năng trên distribution shift và đánh giá các nhóm dữ liệu hiếm. Train loss thấp đơn độc không đủ để chọn latent dimension.

### Downstream utility

Latent representation thường được dùng cho:

- Classification hoặc regression.
- Clustering và retrieval.
- Anomaly detection.
- Visualization hoặc exploratory analysis.
- Compression và truyền dữ liệu.
- Khởi tạo biểu diễn cho một model khác.

Biểu diễn giữ tốt pixel-level details chưa chắc tốt cho classification. Ngược lại, biểu diễn loại bỏ texture hoặc noise có thể giúp phân loại nhưng làm reconstruction kém hơn. Vì vậy phải xác định “thông tin cần giữ” theo mục tiêu sử dụng.

### Robustness và fairness

Latent dimension cũng có thể ảnh hưởng cách mô hình giữ tín hiệu của nhóm dữ liệu khác nhau. Một model có reconstruction error trung bình thấp vẫn có thể tái tạo kém ở nhóm hiếm, thiết bị thu thập khác hoặc điều kiện nhiễu đặc biệt.

Nên báo cáo metric theo subgroup có ý nghĩa, kiểm tra sensitivity với corruption và xem latent có làm mất thuộc tính quan trọng đối với ứng dụng hay không. Không suy ra fairness chỉ từ một con số reconstruction tổng.

## 4. Reconstruction tốt có nghĩa là giữ đúng thông tin không?

Không nhất thiết. Autoencoder thông thường tối ưu một loss đã chọn. Loss đó quyết định mô hình được thưởng/phạt cho những sai khác nào; các đặc điểm không ảnh hưởng nhiều đến loss có thể bị bỏ qua.

### Loss quyết định khái niệm “giữ lại”

- MSE phạt sai khác bình phương, nhạy với sai số lớn và scale feature.
- MAE phạt sai khác tuyệt đối, ít nhạy hơn với outliers so với MSE.
- Binary cross-entropy phù hợp một số input được chuẩn hóa trong [0,1] hoặc target Bernoulli.
- Perceptual loss so sánh feature ở một mạng đã huấn luyện, thường dùng cho ảnh.
- Spectral/audio losses có thể nhấn mạnh cấu trúc phổ hoặc chất lượng âm thanh.
- Reconstruction loss cho graph có thể kết hợp node feature loss, edge prediction loss và regularization.

Một metric có thể tốt hơn metric khác theo mục tiêu, nhưng không có một metric duy nhất đại diện cho toàn bộ thông tin.

### Ví dụ: ảnh và đặc điểm hiếm

Giả sử một tập ảnh chủ yếu chứa nền trời và cây xanh, còn một vật thể nhỏ xuất hiện trong ít ảnh. MSE trung bình có thể ưu tiên tái tạo vùng nền lớn vì vùng này chiếm nhiều pixel. Mô hình có thể làm mờ vật thể hiếm nhưng vẫn đạt MSE thấp.

Nếu vật thể hiếm là tín hiệu quan trọng cho downstream classification hoặc phát hiện lỗi, cần đo thêm metric theo vùng/nhãn hoặc hiệu năng downstream. Chỉ nhìn ảnh reconstruction trung bình có thể bỏ sót vấn đề.

### Ví dụ: chuỗi thời gian

Một AE dự đoán gần đúng xu hướng tổng thể nhưng làm phẳng các spike ngắn. MSE có thể không phạt đủ mạnh nếu spike hiếm, trong khi anomaly detection lại cần giữ chính các spike đó. Cần đánh giá riêng reconstruction error trên sự kiện hiếm, peak timing và khả năng phân biệt anomaly.

### Ví dụ: văn bản và graph

Với văn bản, token-level reconstruction tốt có thể không giữ được quan hệ ngữ nghĩa cần cho retrieval hoặc intent classification. Với graph, tái tạo node features tốt không có nghĩa là giữ đúng cấu trúc edges hoặc communities. Chọn objective và metric phải phù hợp với thành phần thông tin cần bảo toàn.

## 5. Metric đánh giá reconstruction theo loại dữ liệu

Trước khi sweep latent dimension, cần xác định metric chính trên validation. Metric phải phù hợp với representation, preprocessing và mục tiêu ứng dụng.

### Dữ liệu vector/tabular

**MSE:**

$$
\operatorname{MSE}=\frac{1}{nD}
\sum_{i=1}^{n}\sum_{d=1}^{D}
(x_{id}-\hat x_{id})^2.
$$

**MAE:**

$$
\operatorname{MAE}=\frac{1}{nD}
\sum_{i=1}^{n}\sum_{d=1}^{D}
|x_{id}-\hat x_{id}|.
$$

Nếu feature có scale khác nhau, feature có variance lớn có thể chi phối MSE. Cần chuẩn hóa bằng thống kê train split hoặc báo metric theo từng feature. Không fit scaler trên toàn bộ dữ liệu trước khi chia split nếu việc đó làm lộ thông tin validation/test.

Với categorical features, dùng loss phù hợp như cross-entropy theo từng trường thay vì coi ID category là số liên tục. Với mixed data, có thể tổng hợp weighted loss cho numeric, categorical và binary fields; weights phải được xác định trước hoặc tune trên validation.

### Ảnh

- Pixel MSE/MAE: đo sai khác pixel.
- PSNR: biểu diễn MSE trên thang decibel, thường dùng khi pixel range được cố định.
- SSIM: đo tương đồng cấu trúc cục bộ.
- Perceptual distance: so sánh feature ở một mạng pretrained; phản ánh khía cạnh cảm nhận khác với pixel error.

Với pixel range tối đa $L$:

$$
\operatorname{PSNR}=10\log_{10}
\left(\frac{L^2}{\operatorname{MSE}}\right).
$$

PSNR chỉ có ý nghĩa khi biết $L$, cách scale ảnh và quy ước tính MSE. Nếu một thí nghiệm dùng ảnh [0,1] và thí nghiệm khác dùng [0,255], không so sánh PSNR trực tiếp khi chưa chuẩn hóa.

### Âm thanh

Có thể đánh giá waveform reconstruction bằng MAE/MSE, hoặc dùng metric phù hợp với chất lượng âm thanh như:

- Log-spectral distance.
- Multi-resolution STFT loss.
- SI-SDR hoặc SDR trong các tác vụ tách/khôi phục nguồn.
- Perceptual metrics nếu có protocol và điều kiện áp dụng phù hợp.

Metric cho speech separation không tự động phù hợp với mọi audio autoencoder. Cần xác định mục tiêu là khôi phục waveform, giữ nội dung lời nói, giữ speaker identity hay giữ thông tin cho một downstream task.

### Văn bản

Với discrete text autoencoder, có thể dùng token reconstruction accuracy hoặc negative log-likelihood/cross-entropy trên token targets. Exact sequence match rất nghiêm ngặt và thường giảm nhanh với chuỗi dài. Nếu mục tiêu là semantic representation, nên đánh giá thêm retrieval, clustering hoặc downstream task trên validation/test theo protocol riêng.

Không diễn giải token accuracy cao thành ngữ nghĩa được giữ đầy đủ. Một chuỗi có thể sai một token quan trọng nhưng vẫn đạt accuracy cao.

### Đồ thị

Tùy graph autoencoder tái tạo thành phần nào:

- Node feature reconstruction: MSE/MAE hoặc cross-entropy theo loại feature.
- Edge reconstruction: binary cross-entropy, ROC-AUC hoặc average precision trên positive/negative edges.
- Graph-level attributes: metric theo loại thuộc tính.
- Community/structure retention: modularity hoặc task-specific clustering metrics nếu phù hợp.

Nếu dùng link prediction, phải tạo held-out edges đúng cách. Không đánh giá trên edges mà encoder đã nhìn thấy trong message-passing graph.

### Báo cáo nhiều metric

Nên chọn một metric chính để chọn checkpoint/latent size, sau đó báo các metric bổ sung để hiểu trade-off. Nếu nhiều metric mâu thuẫn, không nên chọn theo một metric sau khi đã xem test; hãy xác định ưu tiên sản phẩm từ trước và dùng validation để quyết định.

## 6. Số chiều latent và số chiều hiệu dụng

Latent dimension $d_z$ là kích thước tensor đầu ra của encoder. Nhưng các tọa độ không nhất thiết được dùng đồng đều.

### Variance theo từng chiều

Với tập validation gồm $n$ latent vectors, tính variance theo chiều $k$:

$$
v_k=\operatorname{Var}_{x\in\mathcal D_{\mathrm{val}}}
[z_k(x)].
$$

Nếu $v_k$ gần 0, tọa độ $k$ gần như không thay đổi trên tập dữ liệu đang xét. Đây có thể là dấu hiệu latent dimension dư thừa, nhưng không phải kết luận đầy đủ: một chiều có variance thấp vẫn có thể mang tín hiệu nhỏ nhưng quan trọng.

Để tính variance đúng, đưa dữ liệu qua encoder ở evaluation mode, không bật dropout và dùng cùng preprocessing như inference. Với batch normalization, dùng running statistics.

### Active units

Một cách thực hành là gọi latent unit $k$ là active nếu variance của nó trên tập dữ liệu vượt ngưỡng $\tau$:

$$
\operatorname{Active}(k)=
\mathbf 1[v_k>\tau].
$$

Số active units:

$$
N_{\mathrm{active}}=
\sum_{k=1}^{d_z}\operatorname{Active}(k).
$$

Ngưỡng $\tau$ phụ thuộc scale latent, preprocessing và kiến trúc. Cần ghi ngưỡng cùng protocol; không dùng một ngưỡng tùy tiện để so sánh các model có latent scale khác nhau.

### Covariance spectrum và effective rank

Tính covariance matrix của latent vectors:

$$
C_z=\operatorname{Cov}(Z).
$$

Gọi eigenvalues không âm là $\lambda_1,\ldots,\lambda_{d_z}$. Chuẩn hóa:

$$
p_k=\frac{\lambda_k}{\sum_j\lambda_j}.
$$

Một effective rank có thể được định nghĩa qua entropy:

$$
r_{\mathrm{eff}}=
\exp\left(-\sum_k p_k\log p_k\right).
$$

Nếu variance tập trung vào một số hướng, effective rank thấp hơn latent dimension. Nếu variance phân bố đều, effective rank gần số chiều. Đây là phép đo mức phân tán của covariance, không phải lượng semantic information chính xác.

Khi tổng variance gần 0, $p_k$ không xác định ổn định; cần xử lý riêng thay vì tính entropy trực tiếp.

### Correlation và redundancy

Hai latent coordinates có thể cùng thay đổi theo một hướng tương tự. Có thể kiểm tra correlation matrix hoặc singular values của ma trận latent đã center. Nhiều chiều tương quan cao gợi ý redundancy tuyến tính.

Tuy nhiên, tương quan thấp không đảm bảo các chiều độc lập thống kê; và tương quan cao không có nghĩa có thể xóa một chiều mà không ảnh hưởng decoder. Cần kiểm tra bằng ablation hoặc retraining.

### Decoder sensitivity

Một chiều latent có thể variance thấp nhưng decoder vẫn nhạy với nó. Có thể thay thế chiều $k$ bằng mean, zero hoặc sample từ phân phối tham chiếu rồi đo reconstruction change:

$$
\Delta_k=
\mathbb E_x[
\ell(x,g(z_{\setminus k},\tilde z_k))
-\ell(x,g(z))
].
$$

Nếu $\Delta_k$ gần 0, decoder ít phụ thuộc vào chiều đó trong phép can thiệp đang xét. Nhưng kết quả còn phụ thuộc giá trị thay thế $\tilde z_k$; can thiệp nằm ngoài latent distribution có thể tạo mẫu không hợp lệ.

### Active units không phải số chiều thông tin tuyệt đối

Variance, covariance rank, correlation và decoder ablation cung cấp các góc nhìn khác nhau. Không có một phép đo đơn giản nào cho biết chính xác “bao nhiêu bit thông tin” được giữ trong latent continuous representation mà không cần giả định hoặc phương pháp ước lượng bổ sung.

## 7. VAE: KL divergence, rate và posterior collapse

Variational Autoencoder (VAE) dùng encoder để dự đoán phân phối latent có điều kiện theo input:

$$
q_\phi(z\mid x)=
\mathcal N(\mu_\phi(x),
\operatorname{diag}(\sigma_\phi^2(x))).
$$

Latent được lấy mẫu bằng reparameterization:

$$
z=\mu_\phi(x)+
\sigma_\phi(x)\odot\epsilon,\qquad
\epsilon\sim\mathcal N(0,I).
$$

Khi đánh giá latent vectors của VAE, cần thống nhất dùng posterior mean $\mu_\phi(x)$ hay sample $z$. Posterior mean cho kết quả deterministic; sampling phản ánh stochasticity của encoder. Nếu dùng sample, nên cố định seed hoặc lặp sampling và báo độ biến thiên.

VAE tối ưu Evidence Lower Bound (ELBO), tương đương tối thiểu hóa reconstruction term cộng KL regularization:

$$
\mathcal L_{\mathrm{VAE}}=
\mathbb E_{q_\phi(z\mid x)}
[-\log p_\theta(x\mid z)]
+D_{\mathrm{KL}}(q_\phi(z\mid x)\Vert p(z)).
$$

Với prior chuẩn tắc $p(z)=\mathcal N(0,I)$ và posterior Gaussian diagonal, KL theo từng chiều có dạng:

$$
D_{\mathrm{KL}}=
\frac12\sum_{k=1}^{d_z}
\left(
\mu_k^2+\sigma_k^2-\log\sigma_k^2-1
\right).
$$

### Latent dimension và KL capacity

Tăng $d_z$ làm tăng số tọa độ có thể dùng, nhưng KL penalty kiểm soát mức độ posterior khác prior. Một dimension có thể được cấp nhưng không mang nhiều thông tin về input nếu posterior gần prior.

Có thể xem tổng KL như một proxy cho rate trong rate-distortion trade-off:

$$
R\approx
\mathbb E_x[
D_{\mathrm{KL}}(q_\phi(z\mid x)\Vert p(z))
],
\qquad
D\approx\mathbb E[\ell(x,\hat x)].
$$

Với các giả định của variational coding view, KL liên quan tới chi phí mã hóa latent so với prior. Nó không phải số bit chính xác của mọi triển khai nếu chưa xác định log base, coding scheme và discretization.

### Beta-VAE

Một biến thể dùng hệ số $\beta$:

$$
\mathcal L_{\beta\text{-VAE}}=
\mathbb E_q[-\log p_\theta(x\mid z)]
+\beta D_{\mathrm{KL}}(q_\phi(z\mid x)\Vert p(z)).
$$

$\beta$ lớn tăng regularization và có thể làm latent có cấu trúc hơn theo một số tiêu chí, nhưng cũng có thể làm reconstruction kém. Không nên chọn $\beta$ chỉ để tạo latent dimension “đẹp”; cần đo reconstruction, downstream utility và mức sử dụng latent.

### Posterior collapse

Posterior collapse xảy ra khi posterior của một số hoặc toàn bộ latent dimensions gần prior, và decoder tái tạo phần lớn input mà không cần thông tin từ $z$. Khi đó KL có thể rất thấp và latent không được dùng hiệu quả.

Dấu hiệu có thể gồm:

- KL per dimension gần 0.
- $\mu_k(x)$ thay đổi rất ít giữa các samples.
- $\sigma_k^2(x)$ gần prior variance.
- Decoder output thay đổi ít khi latent thay đổi trong vùng hợp lý.

Các cách khắc phục có thể thử gồm KL warm-up/annealing, free bits, điều chỉnh decoder capacity hoặc kiến trúc, và thay đổi optimizer/training schedule. Mỗi biện pháp có trade-off và cần ablation; không phải mọi latent dimension inactive đều do posterior collapse.

## 8. Linear autoencoder và liên hệ với PCA

Principal Component Analysis (PCA) là baseline quan trọng cho lựa chọn latent dimension trên dữ liệu vector. PCA tìm các hướng trực giao giải thích nhiều variance nhất trong dữ liệu đã center.

Với PCA có $d_z$ components, explained variance ratio tích lũy:

$$
\operatorname{EVR}(d_z)=
\frac{\sum_{k=1}^{d_z}\lambda_k}
{\sum_{k=1}^{D}\lambda_k},
$$

trong đó $\lambda_k$ là eigenvalues của covariance matrix, sắp theo thứ tự giảm dần.

Trong điều kiện squared reconstruction error, dữ liệu đã center và một linear autoencoder được tối ưu toàn cục với bottleneck $d_z$, không ràng buộc phi tuyến đặc biệt, không regularization bổ sung và decoder/encoder đủ năng lực, không gian con tối ưu tương ứng với principal subspace của PCA. Linear AE có thể học một cơ sở khác của cùng subspace do phép biến đổi trong latent không duy nhất.

### Vì sao nên dùng PCA làm baseline?

- Cung cấp một đường cong explained variance theo số chiều.
- Nhanh và dễ tái lập trên dữ liệu vector vừa phải.
- Cho biết lợi ích của phi tuyến so với phép chiếu tuyến tính.
- Giúp kiểm tra pipeline preprocessing và reconstruction metric.

Nếu AE phi tuyến không cải thiện reconstruction hoặc downstream utility so với PCA ở cùng latent size, cần xem lại kiến trúc, optimization hoặc liệu dữ liệu có thực sự cần biểu diễn phi tuyến.

### Giới hạn của explained variance

Explained variance đo lượng variance tuyến tính của input được giữ trong principal components. Nó không trực tiếp đo semantic information, task relevance, robustness hay khả năng tái tạo cấu trúc phi tuyến.

Một feature có variance nhỏ có thể rất quan trọng cho classification. Ngược lại, hướng có variance lớn có thể chỉ phản ánh nuisance factors như ánh sáng, background hoặc thiết bị thu thập. Vì vậy không chọn latent dimension chỉ bằng ngưỡng 90%/95% explained variance nếu mục tiêu không phải compression theo squared error.

## 9. Quy trình chọn latent dimension bằng thực nghiệm

### Bước 1 — Xác định mục tiêu và ràng buộc

Trước khi chạy model, ghi rõ mục tiêu chính: reconstruction fidelity, compression ratio/byte budget, downstream performance, anomaly detection quality, latency/throughput hoặc robustness với corruption/distribution shift. Đồng thời xác định giới hạn bộ nhớ, thời gian inference, kích thước file và yêu cầu triển khai.

### Bước 2 — Chọn dải latent dimensions

Chọn dải đủ rộng để quan sát vùng bottleneck quá nhỏ, vùng cải thiện rõ và vùng plateau. Có thể dùng dải tăng theo bội số:

$$
d_z\in\{4,8,16,32,64,128,256\}.
$$

Đây chỉ là ví dụ. Dải hợp lý phụ thuộc input dimension, sample count, kiến trúc và chi phí. Với ảnh/âm thanh có cấu trúc không gian, latent feature maps có thể cần mô tả bằng cả channel và spatial dimensions thay vì một số scalar duy nhất.

### Bước 3 — Giữ các yếu tố khác cố định

Trong một latent sweep cơ bản, giữ nguyên train/validation/test split, preprocessing, encoder/decoder family, optimizer, learning rate, scheduler, regularization, batch size, epoch budget, loss weights, augmentation, evaluation code và checkpoint selection rule.

Thay latent dimension thường làm thay đổi số tham số ở các layer nối bottleneck. Cần ghi parameter count cho từng model; nếu so sánh compute/capacity nghiêm ngặt, cân nhắc kiểm soát tổng tham số hoặc báo rõ đây là một phần của trade-off.

### Bước 4 — Chạy nhiều random seeds

Một seed có thể cho kết quả tốt bất thường. Với mỗi latent dimension, nên chạy nhiều seeds (ví dụ 3–5 nếu tài nguyên cho phép), báo mean và standard deviation hoặc confidence interval. Giữ cùng danh sách seeds giữa các cấu hình để so sánh paired runs.

### Bước 5 — Đánh giá trên validation

Mỗi run nên lưu train/validation reconstruction loss, metric chuyên biệt theo modality, downstream metrics nếu có, compression size/ratio, parameter count, latent variance/active units/effective rank, runtime, peak memory, inference latency và subgroup/robustness metrics.

Chỉ dùng validation để chọn latent dimension và hyperparameters. Test set chỉ dùng để báo cáo cuối cùng sau khi đã khóa lựa chọn.

### Bước 6 — Vẽ đường cong trade-off

Vẽ validation distortion theo $d_z$, downstream metric theo $d_z$, effective rank/active units theo $d_z$, và model/latent bytes hoặc latency theo $d_z$. Quan sát điểm mà tăng latent size chỉ cải thiện rất ít metric chính nhưng làm tăng đáng kể chi phí.

### Bước 7 — Chọn trên Pareto frontier

Một cấu hình là Pareto-dominated nếu tồn tại cấu hình khác có distortion không tệ hơn, downstream utility không thấp hơn và chi phí không cao hơn, đồng thời cải thiện ít nhất một tiêu chí.

Các cấu hình không bị dominated tạo thành Pareto frontier. Chọn điểm trên frontier theo ưu tiên sản phẩm: nếu byte budget là cứng, chọn distortion thấp nhất trong budget; nếu downstream F1 là yêu cầu, chọn latent nhỏ nhất đạt ngưỡng validation; nếu latency là ràng buộc, chọn cấu hình đạt SLA với metric chất lượng chấp nhận được.

Không nhất thiết chọn latent dimension lớn nhất hoặc điểm distortion thấp nhất.

### Bước 8 — Xác nhận bằng test một lần

Sau khi khóa latent size, checkpoint selection rule, preprocessing và decoder, chạy test một lần; báo metric chính, metric phụ, chi phí và độ biến thiên; lưu config, seed, data version, checkpoint và evaluation script. Nếu kết quả test khiến nhóm muốn đổi latent dimension hoặc hyperparameters, test đã trở thành validation và cần một test set mới hoặc protocol đánh giá độc lập.

## 10. Elbow, threshold và Pareto decision

### Elbow method

Elbow là điểm trên đường cong mà lợi ích biên giảm rõ. Ví dụ, tăng latent từ 8 lên 16 giảm MSE nhiều; từ 16 lên 32 giảm ít hơn; từ 32 lên 64 chỉ giảm rất nhỏ. Điểm 32 có thể là ứng viên nếu chi phí tăng theo dimension.

Elbow thường mang tính trực quan và có thể không rõ ràng. Để quyết định tái lập, có thể định nghĩa trước mức cải thiện tối thiểu đáng giá hoặc dùng tiêu chí một-standard-error.

### Threshold theo mục tiêu

Nếu ứng dụng yêu cầu downstream F1 ít nhất $F_{\min}$, chọn latent nhỏ nhất có validation F1 đạt ngưỡng và thỏa các constraint khác. Nếu yêu cầu PSNR tối thiểu, chọn latent nhỏ nhất vượt ngưỡng với độ ổn định phù hợp. Threshold phải được xác định từ yêu cầu sản phẩm/domain, không chọn sau khi nhìn test.

### One-standard-error rule

Nếu nhiều latent dimensions có metric validation gần nhau, có thể chọn cấu hình nhỏ hơn nằm trong một standard error của cấu hình tốt nhất, với điều kiện chi phí nhỏ hơn là ưu tiên đã định trước.

Ví dụ, nếu MSE tốt nhất là $0,0100\pm0,0005$, cấu hình nhỏ hơn có MSE $0,0103$ và nằm trong sai số đã định có thể được ưu tiên vì tiết kiệm bộ nhớ. Quy tắc này cần xác định cách tính standard error và số seeds; không dùng nó như luật phổ quát.

### Khi metric mâu thuẫn

Ví dụ, latent 32 cho reconstruction PSNR tốt và latency thấp, còn latent 64 cho downstream F1 tốt hơn. Không có lựa chọn đúng nếu chưa xác định ưu tiên. Với compression ảnh, ưu tiên distortion và byte budget; với classifier, ưu tiên downstream metric; với real-time, latency/throughput có thể là constraint cứng.

Hãy biểu diễn trade-off bằng bảng hoặc Pareto plot và đưa ra quyết định dựa trên yêu cầu ứng dụng.

## 11. Kiểm tra latent representation bằng thực nghiệm

Reconstruction loss chỉ là một phép đo. Để biết latent giữ lại những gì, cần kiểm tra cả cấu trúc phân phối, mức sử dụng từng chiều và khả năng hỗ trợ tác vụ mục tiêu.

### Linear probe

Đóng băng encoder, trích xuất latent vectors và huấn luyện một mô hình tuyến tính nhỏ trên tập train labels riêng. Đánh giá trên validation/test theo protocol downstream.

Nếu linear probe tốt, thông tin cho tác vụ có thể được đọc ra bằng một ranh giới tuyến tính. Tuy nhiên, probe score phụ thuộc regularization, số lượng labels và cách chuẩn hóa latent; nó không phải phép đo thông tin tuyệt đối.

Nên báo linear-probe metric, số lượng labels dùng để train probe, cách chuẩn hóa latent (fit trên probe train), hyperparameters và regularization của probe, cùng kết quả qua nhiều seeds nếu dữ liệu nhỏ.

Có thể so sánh với nonlinear probe, nhưng nonlinear probe mạnh có thể học lại nhiều cấu trúc từ latent và làm khó đánh giá mức độ thông tin được biểu diễn tuyến tính.

### k-NN retrieval và clustering

Với latent vectors, có thể dùng cosine similarity hoặc Euclidean distance để kiểm tra nearest-neighbor retrieval. Nếu dữ liệu có nhãn, tính precision@k/recall@k hoặc label consistency trong neighborhood.

Clustering có thể đánh giá bằng silhouette score, adjusted Rand index hoặc normalized mutual information khi có ground-truth groups. Chỉ dùng các metric này khi giả định cluster phù hợp với mục tiêu; dữ liệu có thể có cấu trúc liên tục thay vì các cụm rời rạc.

### Reconstruction theo subgroup

Chia validation theo các nhóm có ý nghĩa như class, speaker, sensor, domain, mức nhiễu, độ dài chuỗi hoặc mức độ hiếm. Báo MSE/MAE/PSNR/metric tương ứng theo từng nhóm.

Nếu latent nhỏ làm trung bình reconstruction tốt hơn nhưng lỗi trên nhóm hiếm tăng mạnh, đây là dấu hiệu bottleneck đang hy sinh thông tin quan trọng của nhóm đó.

### Corruption robustness

Tạo các biến thể validation có corruption được định nghĩa trước (noise, blur, missing values, time masking, edge dropout...) rồi đo reconstruction quality trên input sạch và corrupted, downstream performance của latent, khoảng cách latent giữa sample gốc và sample corrupted, và tính ổn định của nearest neighbors hoặc cluster assignment.

Corruption phải phù hợp với cách dữ liệu có thể hỏng trong ứng dụng. Không dùng corruption tùy tiện rồi kết luận mô hình robust nói chung.

### Latent interpolation và traversal

Có thể thay đổi một latent coordinate hoặc nội suy giữa hai latent vectors rồi quan sát decoder output. Với VAE, interpolation giữa latent samples có thể giúp kiểm tra tính liên tục của latent space.

Visualization có thể phát hiện decoder output bất thường hoặc chiều latent gần như không ảnh hưởng. Nhưng một traversal đẹp không chứng minh latent disentangled, causal hay đầy đủ thông tin. Cần kiểm tra quantitative metrics và độ ổn định theo seed.

### Latent ablation

Một phép thử là thay một chiều bằng mean, zero hoặc giá trị tham chiếu; hoặc xóa một nhóm chiều có variance nhỏ. Đo thay đổi reconstruction và downstream prediction.

Nên thử single-dimension ablation, group ablation theo variance/correlation, random-dimension ablation làm baseline, và retraining model với dimension nhỏ hơn.

Inference-time ablation và retraining không tương đương. Xóa tọa độ từ model đã học có thể tạo latent ngoài phân phối; retraining với dimension nhỏ cho phép encoder/decoder thích nghi lại.

## 12. Ví dụ triển khai đo latent usage bằng PyTorch

Đo latent usage trên validation ở evaluation mode. Ví dụ sau giả định `model.encoder(x)` trả latent tensor và `model.decoder(z)` tái tạo input; nếu kiến trúc dùng tuple output, spatial latent hoặc nhiều latent heads, cần điều chỉnh phần lấy tensor tương ứng.

### Thu thập latent vectors và reconstruction metric

~~~python
import torch


@torch.no_grad()
def evaluate_autoencoder(model, loader, device):
    model.eval()
    squared_error = 0.0
    absolute_error = 0.0
    value_count = 0
    latent_batches = []

    for batch in loader:
        x = batch[0] if isinstance(batch, (tuple, list)) else batch
        x = x.to(device)

        z = model.encoder(x)
        x_hat = model.decoder(z)

        squared_error += (x_hat - x).square().sum().item()
        absolute_error += (x_hat - x).abs().sum().item()
        value_count += x.numel()
        latent_batches.append(z.flatten(start_dim=1).cpu())

    latents = torch.cat(latent_batches, dim=0)
    metrics = {
        "mse": squared_error / value_count,
        "mae": absolute_error / value_count,
        "num_samples": latents.shape[0],
        "latent": latents,
    }
    return metrics
~~~

Hàm trên tính MSE/MAE trung bình theo số phần tử, không phải trung bình MSE từng sample. Nếu mỗi sample có trọng số như nhau dù kích thước khác nhau, cần tính per-sample metric rồi average. Với chuỗi có padding, cần mask các timestep padding khi cộng error và value count. Với ảnh có pixel range [0,1], có thể tính PSNR từ MSE và $L=1$; phải xác nhận output decoder được đưa về đúng range.

### Active units và effective rank

~~~python
def latent_usage_stats(latents, variance_threshold=1e-4):
    # latents: [num_samples, latent_dim], collected in eval mode
    z = latents.float()
    variance = z.var(dim=0, unbiased=False)
    active_units = int((variance > variance_threshold).sum().item())

    centered = z - z.mean(dim=0, keepdim=True)
    denom = max(z.shape[0] - 1, 1)
    covariance = centered.T @ centered / denom
    eigenvalues = torch.linalg.eigvalsh(covariance).clamp_min(0)

    total = eigenvalues.sum()
    if total <= 1e-12:
        effective_rank = 0.0
    else:
        probabilities = eigenvalues / total
        entropy = -(
            probabilities * probabilities.clamp_min(1e-12).log()
        ).sum()
        effective_rank = float(entropy.exp().item())

    return {
        "active_units": active_units,
        "latent_dim": z.shape[1],
        "variance_per_dim": variance,
        "effective_rank": effective_rank,
    }
~~~

`variance_threshold` phụ thuộc scale latent. Nếu model dùng latent normalization hoặc VAE posterior, cần xác định threshold theo protocol thích hợp và báo cả variance/KL per dimension thay vì chỉ một active-unit count.

### Chạy latent dimension sweep

Một vòng sweep có thể tổ chức theo cấu trúc sau:

~~~python
latent_dims = [8, 16, 32, 64, 128]
seeds = [11, 23, 37]
results = []

for latent_dim in latent_dims:
    for seed in seeds:
        set_seed(seed)
        model = build_autoencoder(latent_dim=latent_dim).to(device)
        model = train_autoencoder(
            model,
            train_loader,
            validation_loader,
            seed=seed,
        )

        evaluated = evaluate_autoencoder(
            model, validation_loader, device
        )
        usage = latent_usage_stats(evaluated["latent"])

        results.append({
            "latent_dim": latent_dim,
            "seed": seed,
            "val_mse": evaluated["mse"],
            "val_mae": evaluated["mae"],
            "active_units": usage["active_units"],
            "effective_rank": usage["effective_rank"],
        })
~~~

Đây là skeleton; `set_seed`, `build_autoencoder` và `train_autoencoder` là các hàm của dự án. Training function phải chọn checkpoint theo validation metric đã định trước, khôi phục checkpoint tốt nhất và trả về model đó trước khi `evaluate_autoencoder` được gọi. Không dùng test loader trong vòng sweep.

## 13. Case study: chọn latent size cho autoencoder ảnh

Giả sử một hệ thống lưu trữ ảnh sản phẩm cần nén ảnh để truyền qua mạng chậm. Ảnh được resize về $64\times64\times3$, scale về [0,1]. Nhóm muốn chọn latent size sao cho reconstruction đủ tốt, latent payload nhỏ và embedding vẫn hỗ trợ phân loại nhóm sản phẩm.

### Protocol thí nghiệm

1. Chia train/validation/test theo product IDs hoặc nguồn ảnh để tránh ảnh gần trùng nằm ở nhiều split.
2. Fit preprocessing trên train; áp dụng nguyên trạng lên validation/test.
3. Dùng cùng encoder/decoder family, optimizer, augmentation và training budget.
4. Sweep latent dimensions 8, 16, 32, 64 và 128 với ba random seeds.
5. Chọn checkpoint theo validation MSE.
6. Báo validation MSE, PSNR, linear-probe F1, latent payload và active units.
7. Khóa lựa chọn rồi đánh giá test một lần.

### Bảng kết quả minh họa

Các số sau là **dữ liệu giả định để minh họa cách ra quyết định**, không phải kết quả đo từ một benchmark thực:

| Latent dim | Val MSE | PSNR (dB), $L=1$ | Linear-probe F1 | Active units | Payload float32 |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 8 | 0,032 | 14,95 | 0,78 | 8 | 32 B |
| 16 | 0,020 | 16,99 | 0,82 | 15 | 64 B |
| 32 | 0,014 | 18,54 | 0,85 | 29 | 128 B |
| 64 | 0,008 | 20,97 | 0,872 | 56 | 256 B |
| 128 | 0,007 | 21,55 | 0,873 | 91 | 512 B |

Trong bảng này, tăng latent từ 64 lên 128 chỉ giảm MSE từ 0,008 xuống 0,007, tăng PSNR khoảng 0,58 dB và F1 tăng 0,001, trong khi payload tăng gấp đôi. Nếu budget truyền là 256 byte/sample và validation F1 đã đạt yêu cầu ở 64, latent 64 là ứng viên hợp lý. Nếu chất lượng hình ảnh là yêu cầu chính và payload 512 byte vẫn nằm trong budget, latent 128 có thể được chọn.

### Những điều bảng chưa nói

- Active units là một phép đo theo threshold; nó không cho biết mọi chiều active đều hữu ích.
- Linear-probe F1 phụ thuộc nhãn và protocol huấn luyện probe.
- MSE/PSNR không phản ánh hoàn toàn chất lượng cảm nhận.
- Payload chưa tính metadata, quantization overhead, model weights và transport protocol.
- Kết quả phải được báo mean/std qua seeds, không chỉ một con số.

Vì vậy, quyết định cuối cùng cần kiểm tra thêm subgroup metrics, ảnh hiếm, corruption robustness và chi phí inference trên phần cứng đích.

## 14. Các lỗi thường gặp

1. **Chọn latent size chỉ theo train loss:** không phát hiện overfitting hoặc latent giữ nhiễu.
2. **Đồng nhất latent dimension với information content:** tensor rộng có thể có nhiều chiều inactive hoặc decoder không sử dụng.
3. **Chọn theo MSE duy nhất:** bỏ qua perceptual quality, downstream task hoặc sự kiện hiếm.
4. **Dùng metric sai scale:** so sánh PSNR khi pixel range khác nhau hoặc feature chưa được chuẩn hóa nhất quán.
5. **Chuẩn hóa trên toàn bộ dataset trước split:** tạo leakage từ validation/test vào preprocessing.
6. **Dùng test để chọn dimension:** biến test thành validation và làm kết quả lạc quan.
7. **Không chạy nhiều seeds:** kết luận dựa trên một lần khởi tạo may mắn.
8. **Thay nhiều yếu tố cùng lúc:** không biết cải thiện đến từ latent size, architecture hay optimizer.
9. **Không báo parameter count:** latent size tăng có thể đồng thời làm model lớn hơn.
10. **Đếm active units bằng threshold tùy tiện:** kết luận phụ thuộc scale và ngưỡng không được công bố.
11. **Coi explained variance là semantic information:** PCA giữ variance lớn, không đảm bảo giữ task-relevant features.
12. **Bỏ qua posterior collapse trong VAE:** latent được cấp nhưng posterior gần prior và decoder không dùng.
13. **Coi KL thấp luôn là tốt:** KL quá thấp có thể cho thấy latent không truyền đủ thông tin.
14. **Dùng visualization làm bằng chứng duy nhất:** interpolation đẹp không chứng minh disentanglement hoặc causal factors.
15. **Ablation tạo latent ngoài phân phối:** thay tọa độ bằng zero có thể không phải counterfactual hợp lệ.
16. **Không đánh giá subgroup:** trung bình tốt có thể che lỗi trên nhóm hiếm hoặc domain mới.
17. **Bỏ qua compression overhead:** latent payload nhỏ không đồng nghĩa toàn hệ thống có tỷ lệ nén tương ứng.
18. **So sánh probe không công bằng:** số labels, regularization hoặc preprocessing khác nhau làm metric không so sánh được.
19. **Không kiểm tra downstream split:** probe có thể vô tình học từ labels/records thuộc test.
20. **Chọn dimension lớn nhất theo mặc định:** chi phí tăng có thể vượt lợi ích biên.

## 15. Bài tập tự luyện

### Bài A — Bottleneck và capacity

Một input có 1.024 features. Nhóm thử latent dimensions 16, 64 và 512. Giải thích trade-off có thể xảy ra và vì sao latent 512 không mặc nhiên tốt nhất.

### Bài B — Tính compression ratio

Một sample có 4.096 giá trị float32 và latent có 64 giá trị float32. Tính tỷ lệ payload input/latent, chưa tính metadata và model weights. Nêu ít nhất hai yếu tố có thể làm compression ratio thực tế khác con số này.

### Bài C — Active units

Một AE có latent dimension 32. Trên validation, 19 chiều có variance lớn hơn threshold đã định. Có thể kết luận gì? Có thể chưa kết luận điều gì?

### Bài D — Effective rank

Covariance spectrum của latent có phần lớn variance tập trung vào 4 eigen-directions, dù latent dimension là 64. Điều đó gợi ý điều gì về redundancy? Vì sao không thể khẳng định chỉ cần cắt latent còn 4 chiều mà không thử nghiệm?

### Bài E — VAE và KL

Một VAE có KL gần 0 trên hầu hết dimensions nhưng reconstruction vẫn tốt. Nêu hiện tượng có thể xảy ra và hai cách kiểm tra/khắc phục.

### Bài F — Chọn metric

Một AE chuỗi thời gian có MSE tổng thấp nhưng làm phẳng spike hiếm mà downstream anomaly detector cần phát hiện. Đề xuất metric hoặc đánh giá bổ sung.

### Bài G — Pareto decision

Hai cấu hình có kết quả validation:

| Cấu hình | Latent dim | MSE | Downstream F1 | Payload |
| --- | ---: | ---: | ---: | ---: |
| A | 32 | 0,012 | 0,91 | 128 B |
| B | 64 | 0,010 | 0,92 | 256 B |

Nếu budget payload tối đa 160 B, chọn cấu hình nào? Nếu F1 tối thiểu 0,92 là yêu cầu cứng và budget không giới hạn, lựa chọn thay đổi thế nào?

### Đáp án tự đối chiếu

**A.** Latent 16 nén mạnh nhưng có thể mất thông tin; 64 có thể cân bằng capacity và compression; 512 có capacity cao hơn nhưng có thể dư thừa, overfit hoặc tăng chi phí. Cần so sánh validation distortion, downstream utility và chi phí.

**B.** Input có $4096\times4=16.384$ byte; latent có $64\times4=256$ byte. Tỷ lệ payload là $16.384/256=64:1$. Tỷ lệ thực tế còn phụ thuộc metadata, quantization/coding, alignment, container format và model weights/decoder distribution.

**C.** Có 19 active units theo threshold và protocol đã chọn. Chưa thể kết luận 13 chiều còn lại hoàn toàn vô dụng, cũng chưa thể kết luận 19 chiều đó chứa đủ semantic information; cần xem decoder sensitivity, downstream performance và ablation.

**D.** Latent covariance có thể tập trung vào một số hướng, gợi ý các chiều có redundancy tuyến tính hoặc variance không đồng đều. Nhưng các chiều có variance nhỏ vẫn có thể chứa tín hiệu task-relevant; decoder cũng có thể sử dụng phối hợp nhiều chiều. Cần retrain với dimension nhỏ và so sánh metric.

**E.** Có thể xảy ra posterior collapse: decoder tái tạo mà ít dùng latent. Kiểm tra KL per dimension, posterior means/variances và sensitivity của decoder với latent; thử KL warm-up/free bits hoặc giảm decoder capacity rồi đánh giá lại reconstruction và latent utility.

**F.** Báo MSE riêng tại spike/event windows, peak amplitude/timing error, anomaly detection precision-recall/AUPRC và downstream detection performance. Cần định nghĩa event windows từ validation labels/annotation theo protocol rõ.

**G.** Với budget 160 B, chỉ A thỏa điều kiện nên chọn A. Nếu F1 tối thiểu 0,92 là constraint cứng và không có budget giới hạn, chọn B vì A không đạt threshold. Trong thực tế vẫn cần xem uncertainty qua seeds và test sau khi khóa quyết định.

## 16. Checklist lựa chọn latent dimension

- [ ] Xác định thông tin cần giữ theo mục tiêu ứng dụng.
- [ ] Chọn reconstruction loss/metric phù hợp modality và preprocessing.
- [ ] Xác định byte, memory, latency và compute constraints.
- [ ] Chọn latent dimension range đủ rộng để thấy bottleneck và plateau.
- [ ] Giữ split, optimizer, regularization, training budget và evaluation protocol nhất quán.
- [ ] Ghi parameter count khi latent dimension thay đổi.
- [ ] Chạy nhiều random seeds và báo mean/std hoặc confidence interval.
- [ ] Chọn checkpoint và dimension bằng validation, không dùng test để tune.
- [ ] Báo reconstruction metrics và downstream metrics nếu có.
- [ ] Kiểm tra latent variance, active units, covariance spectrum và effective rank.
- [ ] Với VAE, báo KL tổng và KL theo dimension; kiểm tra posterior collapse.
- [ ] Đánh giá subgroup, rare events và corruption robustness.
- [ ] Dùng linear probe/retrieval/clustering khi phù hợp mục tiêu.
- [ ] Thực hiện latent ablation hoặc retraining để kiểm chứng chiều dư thừa.
- [ ] So sánh với PCA/linear baseline khi dữ liệu vector phù hợp.
- [ ] Vẽ trade-off và chọn trên Pareto frontier theo ưu tiên đã định trước.
- [ ] Tính payload thực tế, bao gồm metadata và coding overhead.
- [ ] Khóa cấu hình rồi đánh giá test một lần.
- [ ] Lưu config, seeds, data version, preprocessing, checkpoint và metric definitions.

**Kết luận:** Latent dimension là giới hạn capacity của bottleneck, nhưng không trực tiếp cho biết bao nhiêu thông tin có ích được giữ lại. Cần kết hợp reconstruction metrics phù hợp modality, latent usage statistics, downstream evaluation, robustness, chi phí và độ ổn định qua nhiều seeds. Một quy trình latent sweep có kiểm soát, validation-based selection và Pareto analysis giúp chọn kích thước cân bằng giữa distortion, task utility và deployment constraints. Trong **AI_DEEP_LEARNING**, quyết định latent size cần được chứng minh bằng kết quả thực nghiệm theo mục tiêu cụ thể thay vì chọn một con số cố định cho mọi loại dữ liệu.
