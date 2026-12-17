# Latent diffusion và nén không gian biểu diễn

Latent diffusion model (LDM) tạo dữ liệu bằng cách học quá trình khử nhiễu trong một **không gian biểu diễn đã được nén**. Thay vì thêm nhiễu trực tiếp lên từng pixel của ảnh độ phân giải cao, mô hình trước hết dùng autoencoder để ánh xạ ảnh sang latent tensor nhỏ hơn; diffusion model sau đó học phân phối của latent tensor này. Khi sinh mẫu, mô hình khử nhiễu latent từ noise rồi dùng decoder tái tạo ảnh.

Thiết kế hai giai đoạn này giảm số phần tử cần xử lý trong mỗi bước diffusion, nhờ đó tiết kiệm bộ nhớ và compute, đồng thời cho phép dùng U-Net hoặc Transformer lớn hơn trong cùng ngân sách. Đổi lại, chất lượng sinh bị giới hạn bởi khả năng biểu diễn và giải mã của autoencoder: chi tiết bị mất ở bước nén không thể được diffusion khôi phục một cách đáng tin cậy chỉ từ latent.

Trong module **AI_DEEP_LEARNING**, người học thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài thuộc chương **Mô hình khuếch tán**, tập trung vào latent diffusion và cách nén không gian biểu diễn.

Sau bài học, người học có thể:

- Giải thích sự khác nhau giữa pixel-space diffusion và latent diffusion.
- Mô tả vai trò của encoder, decoder và latent representation.
- Tính compression ratio theo kích thước không gian và số channel.
- Giải thích autoencoder loss, KL regularization và perceptual compression.
- Viết forward noising process và denoising objective trong latent space.
- Mô tả cách condition bằng text embedding hoặc các tín hiệu khác.
- Phân tích latent scaling, noise schedule, sampler và classifier-free guidance.
- Đánh giá riêng reconstruction, generative quality, diversity và chi phí inference.
- Xây dựng pipeline latent diffusion cơ bản bằng PyTorch/Diffusers.
- Chẩn đoán mất chi tiết, latent mismatch, posterior collapse và domain shift.

## 1. Từ pixel-space diffusion đến latent diffusion

### 1.1. Diffusion trong không gian pixel

Diffusion model học đảo ngược một quá trình dần phá hủy dữ liệu bằng Gaussian noise. Với ảnh \(x_0\), forward process tạo các trạng thái nhiễu \(x_t\) theo timestep \(t\). Mạng denoiser học dự đoán noise hoặc một đại lượng tương đương để khôi phục mẫu.

Ở pixel space, tensor ảnh có kích thước \(H\times W\times C\). Ảnh 1024×1024 RGB có hơn ba triệu giá trị. Mỗi denoising step phải xử lý tensor lớn cùng feature maps trung gian của U-Net/Transformer; memory và compute tăng nhanh theo resolution.

### 1.2. Ý tưởng latent diffusion

LDM đưa một autoencoder vào trước diffusion:

1. Encoder nén ảnh \(x\) thành latent \(z\).
2. Diffusion model học denoise latent \(z\) thay vì pixel \(x\).
3. Decoder biến latent đã sinh thành ảnh.

\[
z=E_\phi(x),\qquad
\hat x=D_\psi(z).
\]

Khi sinh:

\[
z_T\sim\mathcal N(0,I)
\longrightarrow z_0
\longrightarrow \hat x=D_\psi(z_0).
\]

Autoencoder thường được huấn luyện trước; sau đó encoder/decoder được giữ cố định khi train diffusion U-Net. Một số nghiên cứu có thể fine-tune hoặc joint-train các phần, nhưng pipeline hai giai đoạn giúp ổn định mục tiêu và dễ tách đánh giá.

### 1.3. Hai phân phối cần học

Autoencoder tạo một biểu diễn mà decoder có thể tái tạo dữ liệu:

\[
p_\psi(x\mid z),\qquad z\sim q_\phi(z\mid x).
\]

Diffusion model sau đó học phân phối latent:

\[
p_\theta(z)\quad\text{hoặc}\quad p_\theta(z\mid c),
\]

trong đó \(c\) là condition như text, class label, segmentation map hoặc ảnh nguồn.

Chất lượng hệ thống phụ thuộc cả hai phân phối. Nếu autoencoder bỏ mất cấu trúc quan trọng, diffusion model không thể học sinh lại phần thông tin không còn trong latent.

### 1.4. Pipeline hai giai đoạn

~~~mermaid
flowchart TD
    X["Training image x"] --> E["Encoder E"]
    E --> Z["Compressed latent z"]
    Z --> AE["Decoder D"]
    AE --> XR["Reconstruction x_hat"]
    Z --> N["Forward noising q(z_t | z_0)"]
    T["Timestep t"] --> N
    N --> U["Denoising network"]
    C["Condition c"] --> U
    U --> L["Diffusion loss"]
    R["Random latent noise z_T"] --> S["Reverse sampling"]
    S --> Z0["Generated latent z_0"]
    Z0 --> DEC["Frozen decoder"]
    DEC --> OUT["Generated sample"]
~~~

Sơ đồ thể hiện hai công việc khác nhau: autoencoder học cách nén/giải mã, còn denoiser học phân phối latent. Không nên gộp reconstruction loss và diffusion noise-prediction loss thành một mục tiêu duy nhất nếu pipeline đang dùng hai giai đoạn độc lập.

### 1.5. Pixel-space và latent-space diffusion

| Tiêu chí | Pixel-space diffusion | Latent diffusion |
| --- | --- | --- |
| Không gian denoise | Pixel hoặc waveform/token representation gốc | Latent tensor đã nén |
| Kích thước tensor | Thường lớn | Nhỏ hơn theo compression factor |
| Chi phí mỗi step | Cao ở resolution lớn | Thấp hơn đáng kể nếu nén hiệu quả |
| Chi tiết đầu ra | Không có bottleneck autoencoder | Bị giới hạn bởi reconstruction decoder |
| Hạ tầng | Không cần autoencoder riêng | Cần encoder/decoder và checkpoint tương thích |
| Failure mode | Chi phí, artifact do denoiser | Mất chi tiết, latent mismatch, decoder artifacts |

Latent diffusion không tự động nhanh hơn trong mọi cấu hình: encode/decode có chi phí, latent U-Net có thể lớn, và số sampling steps vẫn có thể chi phối latency.

### 1.6. Khi nào nên nén?

Nén có lợi khi input có độ phân giải lớn và encoder giữ được cấu trúc quan trọng. Với dữ liệu nhỏ, low-resolution hoặc tác vụ nhạy với chi tiết pixel, chi phí autoencoder có thể không đáng. Quyết định cần dựa trên reconstruction quality, downstream generation quality, latency và memory đo thực tế.

## 2. Autoencoder làm nền cho latent diffusion

### 2.1. Encoder và decoder

Encoder \(E_\phi\) ánh xạ dữ liệu đầu vào thành latent representation; decoder \(D_\psi\) tái tạo dữ liệu từ latent:

\[
z=E_\phi(x),\qquad \hat x=D_\psi(z).
\]

Với ảnh, encoder thường là convolutional network có các downsampling blocks. Decoder dùng upsampling hoặc transposed convolution. Nếu input là \(H\times W\times3\), latent có thể là \(h\times w\times d\), với \(h,w\) nhỏ hơn \(H,W\).

### 2.2. Compression factor

Số phần tử pixel:

\[
N_x=HWC.
\]

Số phần tử latent:

\[
N_z=hwd.
\]

Compression ratio theo số phần tử:

\[
R=\frac{N_x}{N_z}
=\frac{HWC}{hwd}.
\]

Ví dụ ảnh 512×512×3 được nén thành latent 64×64×4:

\[
R=\frac{512\cdot512\cdot3}{64\cdot64\cdot4}
=\boxed{48}.
\]

Latent có số phần tử bằng \(1/48\) số phần tử pixel. Đây là ratio theo số scalar, không nhất thiết bằng compression ratio theo bytes: dtype, quantization, entropy coding và overhead lưu trữ cũng ảnh hưởng.

### 2.3. Spatial downsampling factor

Nếu encoder giảm mỗi chiều không gian theo hệ số \(f\), thì:

\[
h=H/f,\qquad w=W/f.
\]

Số vị trí không gian giảm \(f^2\) lần. Tổng compression ratio còn phụ thuộc số channel latent \(d\) so với số channel input \(C\):

\[
R=f^2\frac{C}{d}.
\]

Không nhầm spatial downsampling factor \(f\) với compression ratio tổng \(R\). Ví dụ \(f=8\), \(C=3\), \(d=4\) cho \(R=48\), không phải 8.

### 2.4. Latent là feature map, không nhất thiết là vector

Trong image LDM, latent thường vẫn giữ cấu trúc không gian dưới dạng tensor \(h\times w\times d\), không phải vector một chiều. Vì vậy denoiser vẫn có thể dùng convolution, attention và multi-scale features để xử lý cấu trúc spatial.

Latent space cũng không đồng nghĩa với embedding ngữ nghĩa hoàn hảo. Latent của autoencoder được học chủ yếu để hỗ trợ reconstruction theo objective của nó; semantic alignment có thể cần thêm loss hoặc condition model.

### 2.5. Deterministic autoencoder

Một autoencoder deterministic dùng:

\[
z=E_\phi(x).
\]

Encoder trả một latent duy nhất cho mỗi input. Cách này đơn giản, nhưng latent distribution có thể không chuẩn hóa hoặc có cấu trúc phức tạp. Diffusion model vẫn có thể học phân phối đó, song cần kiểm tra scale, mean, variance và tails.

### 2.6. Variational autoencoder

VAE encoder dự đoán posterior, thường là Gaussian diagonal:

\[
q_\phi(z\mid x)=
\mathcal N(\mu_\phi(x),
\operatorname{diag}(\sigma_\phi^2(x))).
\]

Khi train, sample:

\[
z=\mu_\phi(x)+\sigma_\phi(x)\odot\epsilon,
\qquad \epsilon\sim\mathcal N(0,I).
\]

KL regularization khuyến khích posterior gần prior \(p(z)=\mathcal N(0,I)\), tạo latent distribution có cấu trúc thuận lợi hơn cho generative modeling. Trong thực tế, latent của VAE vẫn có thể khác chuẩn ở các thống kê aggregate; cần đo thay vì giả định hoàn toàn Gaussian.

### 2.7. VAE objective

ELBO loss thường gồm reconstruction term và KL term:

\[
\mathcal L_{\mathrm{VAE}}
=\mathbb E_{q_\phi(z\mid x)}
[-\log p_\psi(x\mid z)]
+\beta D_{\mathrm{KL}}
(q_\phi(z\mid x)\Vert p(z)).
\]

Reconstruction term khuyến khích giữ thông tin của input. KL term khuyến khích latent gần prior, giúp regularize và tạo không gian có thể sample. \(\beta\) điều khiển trade-off: quá lớn có thể làm latent mất thông tin; quá nhỏ có thể khiến aggregate latent distribution khó khớp prior.

### 2.8. Perceptual reconstruction loss

Pixel-wise MSE/L1 có thể ưu tiên sai khác từng pixel hơn cấu trúc perceptual. Có thể thêm feature-space loss:

\[
\mathcal L_{\mathrm{perc}}
=\sum_l\lambda_l
\|\Phi_l(x)-\Phi_l(\hat x)\|_1,
\]

trong đó \(\Phi_l\) là feature map ở tầng \(l\) của một network perceptual. Loss này khuyến khích giữ cấu trúc/texture theo feature representation.

### 2.9. Adversarial loss cho decoder

Một discriminator phụ có thể khuyến khích reconstruction trông sắc nét:

\[
\mathcal L_{\mathrm{AE}}
=\mathcal L_{\mathrm{rec}}
+\lambda_p\mathcal L_{\mathrm{perc}}
+\lambda_{\mathrm{adv}}\mathcal L_{\mathrm{adv}}.
\]

Adversarial reconstruction loss có thể tăng perceptual sharpness, nhưng cũng có thể tạo texture không trung thực hoặc thay đổi chi tiết. Cần kiểm tra reconstruction theo task, không chỉ độ sắc nét.

### 2.10. Quantized latent và VQ-VAE

VQ-VAE ánh xạ encoder outputs tới các vector trong codebook:

\[
z_q(x)=e_{k^*},\qquad
k^*=\arg\min_k\|z_e(x)-e_k\|_2.
\]

Quantization tạo discrete latent codes, có thể thuận lợi cho một số generative models. Tuy nhiên, latent diffusion liên tục thường dùng autoencoder latent liên tục; VQ latent đòi hỏi xử lý đặc thù nếu muốn thêm Gaussian noise. Không áp dụng công thức continuous Gaussian diffusion cho discrete token mà không có thiết kế phù hợp.

## 3. Thiết kế và lựa chọn không gian nén

### 3.1. Bottleneck và mức nén

Latent có ít phần tử hơn giúp denoising rẻ hơn, nhưng compression quá mạnh làm mất chi tiết. Một số thông tin dễ bị mất:

- Texture nhỏ và cạnh mảnh.
- Chữ, ký hiệu hoặc pattern lặp có tần số cao.
- Ranh giới vật thể nhỏ.
- Quan hệ màu sắc hoặc local geometry tinh tế.
- Chi tiết hiếm nhưng quan trọng với tác vụ downstream.

Mức nén cần được chọn bằng reconstruction quality và chất lượng sinh trên validation. Không chọn chỉ vì ratio lớn.

### 3.2. Spatial compression và channel capacity

Hai autoencoder có cùng số phần tử latent nhưng hình dạng khác nhau có thể giữ thông tin khác nhau. Latent 32×32×16 và 64×64×4 có cùng số scalar, nhưng một bên giữ nhiều vị trí không gian hơn trong khi bên kia có nhiều channel hơn mỗi vị trí. Spatial resolution ảnh hưởng localization; channel capacity ảnh hưởng số đặc trưng có thể mã hóa tại từng vị trí.

### 3.3. Rate-distortion trade-off

Có thể xem nén như trade-off giữa rate (số bit/phần tử cần lưu) và distortion (mức sai khác sau decode). Với latent diffusion, distortion không chỉ là pixel MSE; cần tính perceptual và task-specific distortion.

Một lựa chọn compression tốt giữ lại thông tin có ích cho phân phối cần sinh, chứ không nhất thiết giữ mọi pixel giống hệt. Ví dụ, với ảnh tự nhiên, sai khác rất nhỏ về texture có thể ít quan trọng hơn cấu trúc vật thể; với ảnh y khoa hoặc ảnh công nghiệp, chi tiết nhỏ có thể mang ý nghĩa quyết định.

### 3.4. Latent distribution và prior mismatch

Autoencoder có thể tạo latent với mean khác 0, variance khác 1, channel scales khác nhau hoặc phân phối đa mode. Diffusion training thường dùng Gaussian noise với lịch variance đã định. Nếu latent scale quá lớn/nhỏ hoặc lệch mạnh, signal-to-noise ratio (SNR) tại các timestep có thể không phù hợp.

Vì vậy cần đo thống kê latent trên train set:

- Mean/std tổng thể và theo channel.
- Percentiles và tails.
- Correlation giữa channels.
- Norm theo sample và theo spatial position.
- Thống kê theo class/domain nếu có điều kiện.

### 3.5. Latent scaling factor

Một số pipeline nhân latent với hệ số \(s\) trước diffusion:

\[
z_{\mathrm{diff}}=s\,z_{\mathrm{AE}}.
\]

Khi decode, phải đưa latent về scale decoder mong đợi:

\[
z_{\mathrm{AE}}=z_{\mathrm{diff}}/s.
\]

Scale thường được chọn để latent có variance phù hợp với noise schedule. Một số checkpoint Stable Diffusion phổ biến dùng scaling factor xấp xỉ 0.18215, nhưng giá trị này thuộc cấu hình/checkpoint cụ thể; không phải hằng số cho mọi VAE hay LDM.

### 3.6. Vì sao scale sai gây lỗi?

Nếu latent đưa vào diffusion có magnitude sai, signal/noise ratio không còn như lúc train. Nếu latent khi decode không được inverse-scale, decoder nhận distribution ngoài miền đã học. Kết quả có thể bị washed-out, contrast sai, màu lệch, artifact hoặc noise mạnh.

Không suy ra scaling factor từ tên model. Đọc đúng config/checkpoint và dùng nhất quán trong encode, train, sampling và decode.

### 3.7. Posterior sample hay posterior mode?

Với VAE, encoder có thể trả \(\mu,\log\sigma^2\). Có hai lựa chọn thường gặp:

- Sample \(z=\mu+\sigma\odot\epsilon\): giữ stochastic posterior behavior.
- Dùng \(z=\mu\): deterministic encode, giảm variance khi tái tạo.

Training diffusion cần dùng cùng convention latent như pipeline inference. Nếu train denoiser trên posterior samples nhưng inference encode/decode theo convention khác, distribution mismatch có thể xuất hiện. Với pretrained LDM, không tự thay convention.

### 3.8. Freeze hay fine-tune autoencoder?

Quy trình phổ biến:

1. Train/fine-tune autoencoder cho reconstruction/perceptual quality.
2. Chốt encoder, decoder, latent scale.
3. Freeze autoencoder và train diffusion model trên latent cố định.

Freeze giúp target distribution ổn định. Nếu encoder thay đổi trong lúc diffusion training, latent distribution drift theo từng step và denoiser phải học một target đang chuyển động. Joint training có thể có lợi trong nghiên cứu nhưng cần objective và lịch tối ưu chuyên biệt.

### 3.9. Đánh giá autoencoder trước khi train diffusion

Tối thiểu cần:

- Reconstruction images trên validation.
- PSNR/SSIM hoặc pixel loss khi phù hợp.
- Perceptual metric (LPIPS hoặc feature distance) nếu task cần.
- Visual inspection ở nhiều loại sample, nhất là rare details.
- Reconstruction theo class/domain/condition.
- Latent statistics và decoder output range.

Nếu reconstruction đã mất chữ, cạnh hoặc cấu trúc mục tiêu, không nên kỳ vọng diffusion stage tự khôi phục chúng.

### 3.10. Autoencoder không phải bộ lọc anomaly

Latent compression có thể loại bỏ noise hoặc chi tiết không quan trọng theo training objective, nhưng cũng có thể loại bỏ tín hiệu hiếm. Không coi latent bottleneck là cơ chế tự động loại bỏ nuisance hoặc đảm bảo semantic disentanglement.

## 4. Huấn luyện diffusion trong latent space

### 4.1. Ký hiệu

Gọi \(z_0\) là latent clean đã encode và scale. Forward diffusion thêm Gaussian noise qua \(T\) timestep:

\[
q(z_t\mid z_{t-1})
=\mathcal N(\sqrt{1-\beta_t}\,z_{t-1},
\beta_t I),
\]

với \(\beta_t\in(0,1)\) là noise schedule. Đặt:

\[
\alpha_t=1-\beta_t,\qquad
\bar\alpha_t=\prod_{s=1}^{t}\alpha_s.
\]

### 4.2. Closed-form forward noising

Có thể sample trực tiếp latent tại timestep \(t\):

\[
z_t=\sqrt{\bar\alpha_t}\,z_0
+\sqrt{1-\bar\alpha_t}\,\epsilon,
\qquad \epsilon\sim\mathcal N(0,I).
\]

Đây là công thức huấn luyện quan trọng: không cần chạy tuần tự tất cả forward steps để tạo \(z_t\). Sample timestep ngẫu nhiên, noise Gaussian và tạo noisy latent bằng closed form.

### 4.3. Noise prediction objective

Denoiser \(\epsilon_\theta(z_t,t,c)\) nhận noisy latent, timestep và condition \(c\), dự đoán noise:

\[
\mathcal L_{\mathrm{simple}}
=\mathbb E_{z_0,\epsilon,t,c}
\left[
\|\epsilon-
\epsilon_\theta(z_t,t,c)\|_2^2
\right].
\]

Trong nhiều DDPM/LDM, đây là MSE noise prediction loss. Có thể thêm timestep weighting hoặc objective khác. Mục tiêu không phải tái tạo ảnh trực tiếp ở mỗi step mà ước lượng thành phần noise trong latent.

### 4.4. v-prediction và x0-prediction

Ngoài epsilon prediction, một số model dự đoán velocity:

\[
v_t=\sqrt{\bar\alpha_t}\,\epsilon
-\sqrt{1-\bar\alpha_t}\,z_0.
\]

Hoặc dự đoán clean latent \(z_0\) trực tiếp. Ba parameterizations liên hệ với nhau qua \(z_t,\bar\alpha_t\), nhưng target scaling và loss weighting khác nhau. Scheduler/model config phải thống nhất với prediction type; không đổi target mà giữ nguyên scheduler như thể tương đương.

### 4.5. Timestep embedding

Denoiser cần biết mức noise của \(z_t\). Timestep \(t\) thường được biến đổi thành sinusoidal hoặc learned embedding, rồi đưa vào residual blocks/attention. Timestep thấp thường giữ nhiều signal; timestep cao gần Gaussian noise hơn.

### 4.6. Denoiser U-Net

LDM thường dùng U-Net có downsampling path, bottleneck và upsampling path với skip connections. Latent spatial resolution nhỏ hơn pixel resolution nên U-Net có thể xử lý context rộng hơn trong cùng memory budget. Attention layers cho phép kết hợp thông tin global hoặc condition embeddings.

### 4.7. Training loop về mặt khái niệm

Mỗi minibatch:

1. Encode ảnh thành \(z_0\) bằng encoder đã freeze.
2. Nhân latent scaling factor.
3. Sample timestep \(t\) và Gaussian noise \(\epsilon\).
4. Tạo \(z_t\) theo closed-form noising.
5. Encode condition \(c\) (ví dụ text embedding).
6. Denoiser dự đoán noise/velocity theo config.
7. Tính loss giữa prediction và target, cập nhật denoiser.

Autoencoder thường không nhận gradient trong giai đoạn này. Nếu dùng online encoder, cần xác định rõ việc latent distribution có thay đổi không.

### 4.8. Noise schedule và SNR

Noise schedule quy định \(\beta_t\), \(\bar\alpha_t\) và SNR theo timestep:

\[
\operatorname{SNR}(t)=
\frac{\bar\alpha_t}{1-\bar\alpha_t}.
\]

Biểu thức trên giả định latent signal đã được scale để variance xấp xỉ 1. Tổng quát hơn, nếu variance latent là \(\sigma_z^2\), thì:

\[
\operatorname{SNR}(t)=
\frac{\bar\alpha_t\sigma_z^2}{1-\bar\alpha_t}.
\]

SNR cao nghĩa clean latent còn chi phối; SNR thấp nghĩa noise chi phối. Schedule không phù hợp có thể khiến model học khó ở một số dải noise. Cosine, linear và các schedule khác tạo phân phối timestep/noise khác nhau.

### 4.9. Latent scaling tương tác với schedule

Nếu \(z_0\) có variance khác mức kỳ vọng, cùng noise schedule sẽ tạo SNR thực tế khác. Vì vậy latent scaling, posterior convention và noise schedule phải được xem như một bộ cấu hình. Thay VAE mà giữ nguyên diffusion checkpoint không đảm bảo latent distribution còn tương thích.

### 4.10. Loss weighting

Simple MSE coi các timestep theo cách lấy mẫu/weighting đã chọn. Một số phương pháp dùng SNR weighting hoặc loss reweighting để điều chỉnh tầm quan trọng timestep. Cần ghi rõ weighting và prediction parameterization khi so sánh model.

## 5. Điều kiện hóa trong latent diffusion

### 5.1. Condition là gì?

Condition \(c\) là thông tin điều khiển mẫu sinh, ví dụ:

- Class ID hoặc attribute vector.
- Text prompt embedding.
- Ảnh nguồn, depth map, pose hoặc segmentation map.
- Audio/text embedding hoặc dữ liệu context.

Diffusion model học:

\[
p_\theta(z_0\mid c).
\]

Điều kiện có thể tác động vào denoiser qua concatenation, adaptive normalization, cross-attention hoặc các adapter.

### 5.2. Text-conditioned latent diffusion

Với text-to-image, prompt được tokenizer và text encoder biến thành sequence embeddings:

\[
c=\operatorname{TextEncoder}(\operatorname{Tokenizer}(prompt)).
\]

Denoiser nhận latent \(z_t\), timestep \(t\) và text embeddings \(c\). Text encoder có thể frozen hoặc fine-tuned tùy pipeline. Token sequence giữ thông tin theo vị trí; không nhất thiết chỉ là một vector pooled duy nhất.

### 5.3. Cross-attention

Trong cross-attention, feature từ latent tạo Query, còn condition embedding tạo Key và Value:

\[
Q=W_Q h,\qquad K=W_K c,\qquad V=W_V c,
\]

\[
\operatorname{CrossAttn}(h,c)
=\operatorname{softmax}
\left(\frac{QK^\top}{\sqrt{d_k}}\right)V.
\]

Mỗi spatial feature có thể attend tới các token condition. Nhờ vậy text tokens có thể ảnh hưởng khác nhau tới các vùng/feature của latent. Cross-attention là cơ chế conditioning phổ biến trong text-conditioned LDM.

### 5.4. Concatenation conditioning

Với spatial condition như segmentation map hoặc depth map, có thể encode condition rồi concatenate với noisy latent theo channel:

\[
\tilde z_t=\operatorname{Concat}(z_t,c_{\mathrm{spatial}}).
\]

Hai tensor phải có spatial dimensions tương thích; nếu khác resolution cần resample/encode theo kiến trúc. Spatial alignment là yếu tố quan trọng với image-to-image hoặc layout-conditioned generation.

### 5.5. Class embedding và adaptive normalization

Class ID có thể ánh xạ thành embedding rồi dùng trong timestep/feature blocks. Conditional normalization điều chỉnh scale/bias của feature maps theo class hoặc condition. Cách này phù hợp khi condition là vector gọn, còn cross-attention phù hợp sequence condition có nhiều token.

### 5.6. Classifier-free guidance

Classifier-free guidance (CFG) huấn luyện model có lúc nhận condition, có lúc condition bị drop (unconditional/null condition). Khi inference, denoiser chạy hai nhánh:

- Unconditional prediction \(\epsilon_u\).
- Conditional prediction \(\epsilon_c\).

Kết hợp:

\[
\epsilon_{\mathrm{cfg}}
=\epsilon_u+w(\epsilon_c-\epsilon_u),
\]

với \(w\) là guidance scale. \(w=0\) cho unconditional prediction; \(w=1\) bằng conditional prediction. Giá trị lớn hơn 1 khuếch đại hướng theo condition.

### 5.7. Guidance trade-off

Guidance scale cao thường làm output bám prompt/condition mạnh hơn, nhưng có thể:

- Giảm diversity.
- Tạo saturation hoặc artifact.
- Làm chi tiết mất tự nhiên.
- Làm phân phối output lệch khỏi real data.

Không có guidance scale tối ưu chung. Tune trên validation với cùng sampler, steps và prompt set; báo cả fidelity và condition alignment.

### 5.8. Negative prompt

Trong nhiều pipeline text-to-image, negative prompt tạo một conditional branch khác (ví dụ text embedding của mô tả cần tránh) và được dùng trong CFG theo cách implementation cụ thể. Nó không phải một nhãn negative trong classifier. Cần ghi rõ unconditional embedding là empty prompt hay negative prompt, và cách scheduler/pipeline kết hợp hai nhánh.

### 5.9. Condition dropout

Trong training, sample mask \(m\) để condition đôi khi bị thay bằng null condition:

\[
c'=\begin{cases}
c,&\text{với xác suất }1-p_{\mathrm{drop}},\\
c_{\varnothing},&\text{với xác suất }p_{\mathrm{drop}}.
\end{cases}
\]

Tỷ lệ drop quyết định model học unconditional branch tốt đến đâu. Nếu inference cần CFG nhưng training không có unconditional/null examples, unconditional prediction có thể không đáng tin.

### 5.10. Multi-condition và condition conflicts

Có thể kết hợp text, class, pose và depth. Cần quy định cách encode, scale và ưu tiên khi condition xung đột. Ví dụ text mô tả “một người” nhưng segmentation map có hai người; mô hình phải được train trên các combination phù hợp nếu muốn tuân thủ cả hai.

### 5.11. Cross-attention không đảm bảo semantic control

Việc đưa text embeddings vào cross-attention chỉ cung cấp đường truyền thông tin. Nó không đảm bảo mọi từ đều được tuân thủ, quan hệ đếm/chồng lấp được giữ hoặc prompt phức tạp được hiểu đúng. Đánh giá cần kiểm tra prompt-specific properties và human review.

## 6. Sampling và sinh mẫu

### 6.1. Reverse denoising

Inference bắt đầu từ latent Gaussian noise:

\[
z_T\sim\mathcal N(0,I).
\]

Ở mỗi timestep, denoiser dự đoán noise/velocity theo model config, scheduler dùng prediction đó để tạo latent ít nhiễu hơn. Lặp tới \(z_0\), rồi decode:

\[
\hat x=D_\psi(z_0/s)
\]

nếu latent đã được scale \(z_{\mathrm{diff}}=s z_{\mathrm{AE}}\) ở đầu pipeline. Công thức inverse-scale phải theo đúng convention của VAE/checkpoint.

### 6.2. DDPM sampling

DDPM dùng stochastic reverse transitions theo learned denoising model. Sampling có thể cần nhiều steps; mỗi step gọi denoiser nên latency lớn. Với latent space, mỗi call rẻ hơn pixel-space ở cùng spatial scale tương đối, nhưng vẫn là phần compute chính trong nhiều pipeline.

### 6.3. DDIM sampling

DDIM tạo một family of sampling trajectories có thể dùng ít steps hơn và có thể deterministic khi chọn noise parameter phù hợp. Cùng checkpoint có thể được sampling bằng scheduler khác nếu prediction parameterization và config tương thích. Ít steps hơn giảm latency nhưng có thể giảm fidelity hoặc diversity.

### 6.4. Solver-based samplers

Các sampler như DPM-Solver hoặc các solver khác khai thác cấu trúc phương trình để giảm số function evaluations. Chất lượng phụ thuộc solver order, step schedule, guidance và model. So sánh sampler cần cố định checkpoint, prompt/seed và evaluation settings.

### 6.5. Số bước và latency

Tổng thời gian inference gần đúng:

\[
T_{\mathrm{total}}
=T_{\mathrm{encode\ condition}}
+N_{\mathrm{steps}}T_{\mathrm{denoiser}}
+T_{\mathrm{decode}}
+T_{\mathrm{overhead}}.
\]

Với text-to-image, text embedding có thể cache cho prompt lặp lại. Nếu batch size tăng, throughput có thể tăng nhưng latency per request và memory cũng thay đổi.

### 6.6. Deterministic và stochastic sampling

Seed và sampler noise ảnh hưởng output. Khi so sánh model, dùng cùng prompt, seed và sampling protocol để giảm variance. Deterministic sampler có thể cho cùng output với cùng seed/config; stochastic sampler cần quản lý generator state/noise draws.

### 6.7. Tạo nhiều mẫu từ một prompt

Giữ prompt cố định và thay initial latent seeds để khảo sát diversity. Nếu muốn so tác động của guidance scale hoặc sampler, dùng cùng initial noise cho từng cấu hình. Lưu prompt, negative prompt, seed, steps, scheduler, guidance scale, resolution và checkpoint.

### 6.8. Tăng độ phân giải

Nếu VAE downsampling factor là \(f\), ảnh \(H\times W\) tạo latent khoảng \(H/f\times W/f\). Tăng gấp đôi cả chiều cao và rộng làm latent spatial positions tăng bốn lần; memory/compute denoiser thường cũng tăng đáng kể. Không thể giả định độ phân giải gấp đôi chỉ tốn gấp đôi tài nguyên.

### 6.9. Tiled VAE và tiled denoising

Tiled VAE chia ảnh thành tiles để encode/decode trong memory hạn chế. Tiled denoising hoặc patch-based inference chia latent thành vùng nhỏ. Cần overlap/blending để tránh seams; context xuyên tile có thể mất, dẫn tới discontinuities. Đánh giá cả local quality và consistency toàn ảnh.

### 6.10. Batching và memory

Batch nhiều latent samples giúp tăng throughput nhưng tăng activation memory. Có thể dùng mixed precision, attention slicing, memory-efficient attention, gradient checkpointing trong training hoặc sequential offload tùy phần cứng. Đo peak memory và latency thực tế.

### 6.11. Inference pipeline

Một pipeline text-to-image điển hình:

1. Tokenize prompt và encode text.
2. Sample initial latent noise theo batch/resolution.
3. Scale latent noise theo scheduler convention.
4. Tại mỗi timestep, gọi denoiser (có thể hai nhánh CFG).
5. Scheduler cập nhật latent.
6. Inverse-scale latent theo VAE convention.
7. Decode latent thành ảnh, clamp/convert về image range.

Sai một bước scale, dtype hoặc shape có thể làm output hỏng dù checkpoint đúng.

## 7. Ví dụ PyTorch: train denoiser trên latent

### 7.1. Bài toán minh họa

Ví dụ dùng các thành phần kiểu Hugging Face Diffusers:

- VAE đã pretrained để encode/decode ảnh.
- Text encoder và tokenizer đã pretrained.
- Conditional U-Net nhận noisy latent, timestep và text embeddings.
- Noise scheduler cung cấp forward noising và target theo prediction type.

Mục tiêu là minh họa training step cho denoiser. Các model/config phải tương thích về latent channels, cross-attention dimension, latent scaling và prediction type. Đây không phải script đầy đủ để tái tạo một checkpoint cụ thể.

### 7.2. Freeze VAE và text encoder

~~~python
import torch
import torch.nn.functional as F

# vae, text_encoder, tokenizer, unet, noise_scheduler
# được load từ các checkpoint tương thích.
vae.requires_grad_(False)
text_encoder.requires_grad_(False)
vae.eval()
text_encoder.eval()
unet.train()

optimizer = torch.optim.AdamW(
    unet.parameters(), lr=1e-5, weight_decay=1e-2
)
~~~

Trong pipeline pretrained, VAE và text encoder thường được freeze trong fine-tuning diffusion U-Net. Một số phương pháp fine-tune text encoder hoặc adapter; khi đó cần xác định rõ tham số nào được cập nhật và lưu đầy đủ checkpoint.

### 7.3. Encode image thành latent

~~~python
def encode_images(vae, pixel_values):
    with torch.no_grad():
        posterior = vae.encode(pixel_values).latent_dist
        latents = posterior.sample()
        latents = latents * vae.config.scaling_factor
    return latents
~~~

`pixel_values` phải dùng preprocessing/normalization mà VAE đã được train, thường là range \([-1,1]\) cho image VAE phổ biến. Nếu dùng posterior mode thay sample, phải tuân theo convention của checkpoint. Không tự nhân thêm scaling factor lần thứ hai.

### 7.4. Encode prompt

~~~python
def encode_prompts(tokenizer, text_encoder, prompts, device):
    tokens = tokenizer(
        prompts,
        padding="max_length",
        truncation=True,
        max_length=tokenizer.model_max_length,
        return_tensors="pt",
    )
    with torch.no_grad():
        embeddings = text_encoder(
            tokens.input_ids.to(device)
        )[0]
    return embeddings
~~~

Ví dụ giả định text encoder trả `last_hidden_state` ở phần tử đầu. Một số text encoders trả output/pooled embeddings khác; dùng đúng output mà denoiser checkpoint mong đợi.

### 7.5. Tạo noisy latent và target

~~~python
def diffusion_training_loss(
    unet, vae, text_encoder, tokenizer,
    noise_scheduler, pixel_values, prompts, device
):
    latents = encode_images(vae, pixel_values)
    latents = latents.to(device)
    text_embeddings = encode_prompts(
        tokenizer, text_encoder, prompts, device
    )

    noise = torch.randn_like(latents)
    batch_size = latents.shape[0]
    timesteps = torch.randint(
        0,
        noise_scheduler.config.num_train_timesteps,
        (batch_size,),
        device=device,
    ).long()

    noisy_latents = noise_scheduler.add_noise(
        latents, noise, timesteps
    )
    model_pred = unet(
        noisy_latents,
        timesteps,
        encoder_hidden_states=text_embeddings,
    ).sample

    prediction_type = noise_scheduler.config.prediction_type
    if prediction_type == "epsilon":
        target = noise
    elif prediction_type == "v_prediction":
        target = noise_scheduler.get_velocity(
            latents, noise, timesteps
        )
    elif prediction_type == "sample":
        target = latents
    else:
        raise ValueError(f"Unsupported prediction_type: {prediction_type}")

    return F.mse_loss(model_pred.float(), target.float())
~~~

Đoạn code cho thấy ba parameterizations phổ biến. `prediction_type` trong scheduler và target training phải khớp config của model. Không đổi sang v-prediction chỉ bằng cách đổi target nếu checkpoint/model chưa được train theo quy ước đó.

### 7.6. Một training iteration

~~~python
for batch in train_dataloader:
    pixel_values = batch["pixel_values"].to(device)
    prompts = batch["prompts"]

    optimizer.zero_grad(set_to_none=True)
    loss = diffusion_training_loss(
        unet, vae, text_encoder, tokenizer,
        noise_scheduler, pixel_values, prompts, device
    )
    loss.backward()
    torch.nn.utils.clip_grad_norm_(unet.parameters(), 1.0)
    optimizer.step()
~~~

Training code thực tế còn cần mixed precision, gradient accumulation, distributed training, checkpointing, validation và data loading. Với pretrained U-Net, learning rate nhỏ thường là điểm khởi đầu khi fine-tune; giá trị phải tune theo dataset, batch size và optimizer.

### 7.7. Condition dropout cho CFG

Để hỗ trợ classifier-free guidance, có thể thay một phần prompt bằng empty prompt trong training. Ví dụ khái niệm:

~~~python
drop_mask = torch.rand(len(prompts), device=device) < 0.1
train_prompts = [
    "" if bool(drop_mask[i]) else prompts[i]
    for i in range(len(prompts))
]
~~~

Sau đó encode `train_prompts` như bình thường. Trong pipeline hiệu quả, nên batch encode empty prompts và conditional prompts hợp lý thay vì xử lý từng chuỗi Python. Tỷ lệ drop là hyperparameter và cần tương thích với cách inference dùng CFG.

### 7.8. Decode latent để kiểm tra

~~~python
@torch.no_grad()
def decode_latents(vae, latents):
    latents = latents / vae.config.scaling_factor
    decoded = vae.decode(latents).sample
    images = (decoded / 2 + 0.5).clamp(0, 1)
    return images
~~~

Hàm trên giả định decoder output ở \([-1,1]\) và latent đã được scale một lần trước diffusion. Nếu dùng VAE/checkpoint có convention khác, cần sửa theo config. Không dùng hàm decode này cho arbitrary latent tensors chưa được tạo theo đúng latent distribution.

## 8. Inference bằng Diffusers pipeline

### 8.1. Dùng pipeline đã đóng gói

Pipeline giúp quản lý tokenizer, text encoder, scheduler, U-Net, VAE và scaling convention. Ví dụ khái niệm:

~~~python
import torch
from diffusers import StableDiffusionPipeline

pipe = StableDiffusionPipeline.from_pretrained(
    "your-compatible-latent-diffusion-checkpoint",
    torch_dtype=torch.float16,
)
pipe = pipe.to("cuda")

generator = torch.Generator(device="cuda").manual_seed(1234)
result = pipe(
    prompt="A small red fox sitting in a snowy forest",
    negative_prompt="blurry, distorted, low quality",
    num_inference_steps=30,
    guidance_scale=7.0,
    generator=generator,
    height=512,
    width=512,
)
image = result.images[0]
~~~

Tên model ở ví dụ là placeholder; phải thay bằng checkpoint tương thích và có quyền sử dụng phù hợp. API và tham số có thể thay đổi theo phiên bản Diffusers và pipeline. Pipeline đã xử lý latent scaling/decoding theo config; không tự chia hoặc nhân scale factor thêm lần nữa.

### 8.2. Chọn scheduler

Có thể thay scheduler nếu pipeline/model hỗ trợ và prediction config tương thích. Ví dụ các họ scheduler gồm DDIM, Euler, PNDM hoặc DPM-Solver. Cần kiểm tra:

- Prediction type của U-Net.
- Training noise schedule và inference timestep spacing.
- Variance/noise settings.
- CFG implementation và guidance rescale nếu có.

Không có sampler nào tốt nhất cho mọi checkpoint/prompt. Đo chất lượng và latency trên cùng evaluation set.

### 8.3. Resolution và latent shape

Với VAE factor \(f\), latent spatial shape thường là:

\[
(B,d,H/f,W/f).
\]

Height/width phải tương thích với downsampling architecture; một số model yêu cầu bội số của factor. Nếu input dimensions không hợp lệ, pipeline có thể pad/crop hoặc báo lỗi. Ghi rõ resolution và cách xử lý.

### 8.4. Seed và reproducibility

Seed cố định giúp so sánh output, nhưng không bảo đảm bitwise identical giữa GPU khác nhau, library versions hoặc kernel implementations. Ghi seed, hardware, dtype, framework versions, scheduler và model revision để tái lập gần nhất có thể.

### 8.5. Batch inference

Nếu tạo nhiều ảnh cùng prompt, có thể truyền prompt list hoặc tăng `num_images_per_prompt` tùy API. Batch size lớn có thể tăng throughput nhưng cũng tăng peak VRAM. Với production, benchmark latency theo batch/concurrency thực tế.

### 8.6. Mixed precision

FP16/BF16 có thể giảm memory và tăng throughput trên hardware hỗ trợ. Một số VAE hoặc attention ops nhạy numerical stability; có thể cần decode ở dtype an toàn hơn hoặc giữ một số layers ở FP32 theo khuyến nghị của checkpoint. Kiểm tra NaN/Inf và image artifacts khi đổi dtype.

## 9. Đánh giá latent diffusion theo từng tầng

### 9.1. Không gộp reconstruction và generation quality

Đánh giá LDM cần ít nhất hai tầng:

1. **Autoencoder reconstruction:** latent có giữ đủ thông tin để decoder tái tạo dữ liệu không?
2. **Diffusion generation:** denoiser có học phân phối latent và tạo mẫu tốt không?

Nếu reconstruction kém, diffusion model có thể tạo latent đẹp trong latent space nhưng decoder vẫn sinh ảnh thiếu chi tiết. Nếu reconstruction tốt nhưng generation kém, cần xem denoiser, condition, scheduler hoặc training dynamics.

### 9.2. Reconstruction metrics

Với ảnh, có thể dùng:

- MSE/MAE: sai khác pixel.
- PSNR: tỷ lệ tín hiệu trên nhiễu theo pixel distortion.
- SSIM: cấu trúc cục bộ.
- LPIPS: perceptual distance trong feature space.
- Human review: kiểm tra artifact và chi tiết quan trọng theo task.

Không metric đơn lẻ nào mô tả đầy đủ reconstruction. PSNR cao có thể đi cùng ảnh mờ; LPIPS thấp không đảm bảo giữ chữ hoặc chi tiết y khoa.

### 9.3. Generated distribution metrics

FID so sánh feature distributions giữa ảnh real và generated. Kết quả phụ thuộc feature extractor, resolution, preprocessing và số samples. Dùng cùng evaluation protocol khi so model/checkpoint. FID không đo trực tiếp condition fidelity.

### 9.4. Precision/recall và coverage

Generative precision ước lượng độ chính xác/fidelity của mẫu sinh so với manifold dữ liệu thật; generative recall ước lượng độ bao phủ modes. Có thể dùng để phân biệt model sinh mẫu đẹp nhưng thiếu coverage với model tạo nhiều mẫu đa dạng nhưng có nhiều outliers.

### 9.5. Text-image alignment

Với text-conditioned LDM, CLIPScore hoặc text-image embedding similarity có thể đo mức tương thích giữa prompt và ảnh. Metric này có thể bỏ qua lỗi đếm, quan hệ không gian, chữ trong ảnh hoặc chi tiết hiếm. Kết hợp prompt-specific tests và human evaluation.

### 9.6. Condition-specific evaluation

Tạo evaluation set có prompt/condition được phân nhóm:

- Vật thể và thuộc tính.
- Số lượng và quan hệ không gian.
- Style, lighting và viewpoint.
- Negative/avoid constraints.
- Prompt dài, nhiều thành phần hoặc mơ hồ.

Báo kết quả theo nhóm để phát hiện condition nào model thường bỏ qua.

### 9.7. Diversity

Giữ condition cố định, sample nhiều seeds. Đo LPIPS hoặc pairwise feature distance; xem xét diversity theo object layout, pose, background và style. Diversity thấp gợi ý mode collapse; diversity cao nhưng không tuân prompt có thể là condition control yếu.

### 9.8. Downstream utility

Nếu latent diffusion dùng để tạo synthetic training data, metric quan trọng là hiệu quả của downstream model trên real held-out test. So sánh:

- Train trên real data.
- Train trên real + synthetic.
- Train trên synthetic only (nếu có ý nghĩa).

Kiểm tra class balance, label correctness, privacy/memorization và subgroup performance. Synthetic data không tự động cải thiện generalization.

### 9.9. Đánh giá latent space

Có thể kiểm tra:

- Mean/std và channel-wise distribution của latent.
- Reconstruction quality theo norm/region.
- Latent interpolation và decoder smoothness.
- Sensitivity khi perturb latent nhỏ.
- Nearest neighbors trong latent và image feature space.

Latent interpolation trơn không tự chứng minh latent semantic disentanglement; chỉ là một diagnostic.

### 9.10. System metrics

Đo:

- Encode/decode latency.
- Denoising latency mỗi step và tổng.
- Number of function evaluations.
- Peak VRAM và host RAM.
- Throughput theo batch.
- Output resolution và image/sec.
- Model/checkpoint size.

So sánh pixel-space và latent-space trên cùng hardware, resolution, quality target và batch protocol.

## 10. Lỗi thường gặp và chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Ảnh tái tạo mờ hoặc mất chữ | Compression quá mạnh, perceptual objective chưa phù hợp | Xem recon theo vùng/chi tiết và tăng latent capacity |
| Ảnh sinh có màu/contrast lệch | Latent scaling hoặc decoder normalization sai | Kiểm tra scale/inverse-scale và output range |
| Denoiser loss giảm nhưng ảnh kém | Latent mismatch, scheduler/prediction type sai, sampling config sai | So target, latent stats, noise schedule và sampler |
| Output có checkerboard/seams | Decoder upsampling hoặc tiled inference | Kiểm tra reconstruction và overlap/blending |
| Text prompt bị bỏ qua | Cross-attention/condition training yếu, CFG thấp hoặc quá cao | So conditional/unconditional prediction và prompt tests |
| Output quá bão hòa hoặc artifact | Guidance scale quá cao | Sweep guidance trên validation |
| Mất diversity | Guidance mạnh, mode collapse hoặc seed handling lỗi | Fixed prompt, nhiều seeds, LPIPS/coverage |
| VAE decode tạo noise | VAE checkpoint không tương thích hoặc inverse scale sai | Kiểm tra VAE ID, scaling factor, latent channels |
| Fine-tune không ổn định | Learning rate cao, encoder drift, batch nhỏ | Freeze modules, kiểm tra grad norms và config |
| Inference OOM | Resolution/batch/attention memory lớn | Giảm batch, dùng efficient attention hoặc tiling |
| Train/test khác chất lượng | Domain shift hoặc preprocessing khác | So distribution và transform pipeline |

### 10.1. Latent scale mismatch

Đây là lỗi dễ gặp khi thay VAE hoặc copy code giữa checkpoint. Kiểm tra:

1. VAE encoder và decoder có cùng checkpoint/version không?
2. Scaling factor có lấy từ đúng config không?
3. Latent có bị scale hai lần không?
4. Trước decode có inverse-scale đúng một lần không?
5. Posterior sample hay mode có khớp training convention không?

### 10.2. VAE và denoiser không tương thích

Denoiser đã học latent distribution từ một VAE cụ thể. Thay VAE có thể thay channel count, scale, posterior distribution và reconstruction characteristics. Shape đúng không có nghĩa distribution tương thích. Cần fine-tune/retrain denoiser hoặc dùng VAE được model hỗ trợ.

### 10.3. Compression quá mạnh

Nếu ảnh reconstruction đã mất texture/structure, giảm noise steps hoặc tăng guidance không khôi phục thông tin đã mất. Cần chọn VAE ít nén hơn, tăng latent channels/spatial resolution hoặc cải thiện perceptual reconstruction.

### 10.4. Posterior collapse

Trong VAE, KL regularization quá mạnh hoặc decoder quá mạnh có thể khiến latent mang ít thông tin (posterior collapse). Dấu hiệu gồm KL gần 0 ở nhiều dimensions, latent perturbation ít ảnh hưởng output và reconstruction phụ thuộc decoder prior. Kiểm tra KL per dimension, latent usage và reconstruction; tune \(\beta\), capacity hoặc objective.

### 10.5. Decoder artifacts

Decoder có thể tạo ringing, checkerboard hoặc texture lặp dù latent hợp lý. Kiểm tra reconstruction trên validation và decode interpolated/perturbed latents. Nếu artifact đã có ở reconstruction, cần sửa VAE trước khi đổ lỗi cho diffusion U-Net.

### 10.6. Scheduler và prediction mismatch

Model train theo epsilon prediction nhưng inference scheduler hiểu output là v-prediction (hoặc ngược lại) sẽ khử nhiễu sai. Xác minh `prediction_type`, noise schedule, timestep spacing, variance convention và scheduler configuration. Cùng model weights không có nghĩa mọi scheduler config đều thay thế trực tiếp được.

### 10.7. Condition và CFG sai

Nếu training không drop condition nhưng inference dùng CFG, unconditional branch không được học đúng. Nếu prompt encoding khác tokenizer/text encoder training, condition distribution thay đổi. Kiểm tra empty prompt embedding, text encoder revision, truncation, CFG scale và negative prompt policy.

### 10.8. Tiled inference seams

Tiling làm giảm memory nhưng mỗi tile thiếu context ngoài vùng của nó. Overlap/blending giảm seam nhưng không hoàn toàn phục hồi global consistency. Đánh giá tile boundaries, object continuity và global layout; so với full-frame inference khi có thể.

## 11. Tối ưu compute và chất lượng

### 11.1. Latent resolution

Giảm latent spatial dimensions giúp giảm activation size và attention cost. Tuy nhiên, giảm spatial resolution làm mất localization và fine details. Tăng latent channels có thể giữ nhiều thông tin hơn nhưng cũng tăng cost cho denoiser.

### 11.2. Attention cost

Self-attention trên \(N\) spatial tokens có chi phí attention matrix tăng gần \(O(N^2)\) theo số tokens trong cách triển khai dense. Giảm latent spatial resolution có thể giảm chi phí mạnh. Cross-attention còn phụ thuộc số condition tokens \(M\), với attention interaction thường tỷ lệ theo \(O(NM)\).

### 11.3. Mixed precision và memory-efficient attention

FP16/BF16, fused attention và memory-efficient kernels có thể giảm VRAM hoặc tăng throughput. Kết quả phụ thuộc GPU, framework và model. Kiểm tra numerical stability, image quality và deterministic behavior khi đổi kernel.

### 11.4. Gradient checkpointing

Gradient checkpointing bỏ lưu một số activations và tính lại trong backward. Nó đổi compute lấy memory, hữu ích khi fine-tune U-Net lớn. Benchmark thời gian epoch và peak memory để xem có phù hợp.

### 11.5. Gradient accumulation

Nếu batch thật không vừa VRAM, có thể chia thành microbatches và tích lũy gradient. Effective batch size gần bằng microbatch size nhân số accumulation steps (có điều chỉnh loss scaling). BatchNorm hoặc batch-dependent layers có thể khiến kết quả khác batch lớn thực.

### 11.6. Fewer sampling steps

Sampler hiệu quả giảm số lần gọi denoiser. Chọn step count theo quality-latency curve; không chỉ chọn ít steps nhất. Guidance hai nhánh CFG có thể tăng compute nếu pipeline chạy conditional và unconditional riêng, dù nhiều implementation ghép batch để giảm overhead.

### 11.7. Distillation và consistency models

Có thể distill nhiều-step teacher thành student ít-step hoặc dùng consistency/flow-based methods để giảm inference calls. Đây là thay đổi mô hình/objective, không đơn giản là đổi scheduler. Cần huấn luyện và đánh giá riêng; latent representation có thể được giữ hoặc thay.

### 11.8. VAE caching

Nếu dataset cố định và VAE freeze, có thể precompute latent để giảm chi phí encode mỗi epoch. Cần lưu latent với dtype/scale/convention rõ ràng, gắn dataset version và tránh dùng latent từ VAE khác. Caching tăng disk storage và I/O; benchmark tổng pipeline.

### 11.9. Tối ưu decoder

VAE decode chỉ chạy một lần sau sampling nhưng có thể tốn memory ở độ phân giải cao. Tiled decode hoặc slicing có thể giúp, song cần kiểm tra seam và color consistency. Đừng bỏ qua decoder khi profiling end-to-end.

## 12. Thiết kế thí nghiệm latent diffusion

### 12.1. Xác định mục tiêu

Trước khi tune, xác định ưu tiên:

- Reconstruction fidelity.
- Text/condition alignment.
- Diversity và coverage.
- Resolution hoặc detail preservation.
- Inference latency/throughput.
- VRAM và chi phí huấn luyện.

Một cấu hình có thể tốt hơn về FID nhưng tệ hơn về text alignment hoặc latency. Cần chọn operating point theo use case thay vì một metric đơn.

### 12.2. Baseline và ablation

| Run | Thay đổi | Câu hỏi |
| --- | --- | --- |
| R0 | Pixel-space diffusion nhỏ | Baseline không dùng compression |
| R1 | LDM với VAE mặc định | Latent compression cải thiện cost ra sao? |
| R2 | Latent spatial factor khác | Nén mạnh hơn ảnh hưởng detail thế nào? |
| R3 | Latent channels khác | Capacity theo vị trí ảnh hưởng ra sao? |
| R4 | MSE so với perceptual/adversarial VAE | Reconstruction quality thay đổi thế nào? |
| R5 | Epsilon so với v-prediction | Parameterization ảnh hưởng training/inference thế nào? |
| R6 | DDPM/DDIM/solver samplers | Quality-latency trade-off ra sao? |
| R7 | Guidance scale sweep | Alignment và diversity cân bằng thế nào? |

Thay một yếu tố chính mỗi run. Khi thay VAE, cần train/fine-tune denoiser tương ứng hoặc chứng minh latent distribution vẫn tương thích; không chỉ thay decoder ở inference rồi kết luận về diffusion model.

### 12.3. Tách đánh giá VAE và denoiser

Quy trình:

1. Đánh giá reconstruction của VAE trên held-out data.
2. Khóa VAE, scale và posterior convention.
3. Train denoiser trên latent của đúng VAE.
4. Đánh giá generated outputs bằng cùng decoder.
5. Khi so VAE khác, train denoiser tương ứng hoặc thiết kế controlled experiment.

Như vậy có thể phân biệt lỗi từ bottleneck với lỗi từ diffusion.

### 12.4. Quality-compute frontier

Với mỗi cấu hình, ghi:

- FID/LPIPS/condition alignment.
- Diversity/coverage.
- Sampling steps và denoiser function evaluations.
- Inference latency và peak VRAM.
- VAE encode/decode latency.
- Training compute và checkpoint size.

Vẽ quality theo latency hoặc memory để tìm Pareto frontier. Một model bị model khác vượt trội cả quality lẫn cost thường không cần giữ làm lựa chọn triển khai.

### 12.5. Prompt benchmark

Với text-conditioned generation, tạo prompt suite cố định, phân tầng theo độ khó và thuộc tính. Giữ prompt, seed và resolution nhất quán khi so sánh guidance/sampler. Tránh chỉ chọn prompt model làm tốt.

### 12.6. Resolution benchmark

Đánh giá ở nhiều resolution, không suy rộng từ một kích thước. Theo dõi:

- Reconstruction quality theo resolution.
- FID/condition alignment.
- Object/detail consistency.
- Memory và latency.
- Tỷ lệ OOM hoặc fallback tiling.

### 12.7. Statistical uncertainty

Generative metrics có sampling variance. Dùng nhiều seeds và sample counts đủ lớn; báo mean/std hoặc confidence interval. Khi so sánh model, paired prompts/seeds giúp giảm nhiễu do sample set khác nhau.

### 12.8. Reproducibility

Lưu:

- VAE checkpoint/revision và config.
- Latent scaling factor, posterior sample/mode convention.
- U-Net architecture, prediction type và noise schedule.
- Text encoder/tokenizer revision và max token length.
- Optimizer, learning rate, batch size, seeds và training steps.
- Scheduler, inference steps, CFG scale và seed.
- Resolution, preprocessing, dtype và hardware.

Không chỉ lưu U-Net weights. Thiếu VAE/config/scale có thể khiến checkpoint không tái tạo được.

## 13. Ứng dụng và mở rộng

### 13.1. Text-to-image

Text encoder cung cấp prompt embeddings, LDM khử nhiễu latent có điều kiện và VAE decoder tạo ảnh. Đánh giá cần cả realism, alignment, diversity và safety/quality review. Prompt dài có thể bị truncation; lưu tokenizer length và encoding convention.

### 13.2. Image-to-image

Ảnh nguồn được encode thành latent \(z_{\mathrm{src}}\), thêm noise ở một timestep \(t\) để tạo starting latent. Denoiser khử nhiễu có điều kiện theo prompt/ảnh nguồn. Mức noise/timestep ảnh hưởng độ mạnh của biến đổi:

- Noise thấp: giữ nhiều cấu trúc nguồn.
- Noise cao: cho phép thay đổi lớn hơn nhưng giảm fidelity với input.

Đánh giá cả source preservation và target prompt adherence.

### 13.3. Inpainting

Inpainting dùng mask xác định vùng cần thay đổi. Model nhận noisy latent cùng mask và masked-image latent hoặc condition tương ứng. Cần kiểm tra seam ở biên mask, consistency ánh sáng và bảo toàn vùng không mask.

### 13.4. Super-resolution

Low-resolution image có thể làm condition để sinh ảnh high-resolution. Latent diffusion học phân phối chi tiết có điều kiện theo ảnh đầu vào. Cần phân biệt chi tiết thực được khôi phục với chi tiết plausible do model hallucinate; trong tác vụ khoa học/y tế, hallucination có thể nguy hiểm.

### 13.5. Audio và video latent diffusion

Nguyên tắc hai giai đoạn có thể mở rộng: codec/autoencoder nén waveform hoặc video thành latent, diffusion model học phân phối latent sequence. Khi đó latent có temporal structure, sequence length và synchronization. Compression phải giữ thông tin thời gian/âm thanh/hình ảnh cần thiết; đánh giá gồm perceptual quality, temporal consistency và sync.

### 13.6. Latent diffusion cho dữ liệu cấu trúc

Với dữ liệu khoa học hoặc chuỗi thời gian, autoencoder có thể học latent từ trạng thái vật lý/sequence; diffusion sinh latent theo condition. Cần giữ các ràng buộc vật lý, đơn vị, causal/temporal ordering và valid ranges. Một latent reconstruction tốt theo MSE chưa chắc bảo toàn conservation laws hoặc sự kiện hiếm.

### 13.7. So với flow matching

Flow matching học vector field đưa noise distribution tới data distribution qua continuous-time dynamics; latent flow models cũng có thể hoạt động trong latent space. Cả latent diffusion và latent flow đều hưởng lợi từ compression, nhưng objective và sampling dynamics khác nhau. Không coi flow model là một sampler thay thế trực tiếp cho DDPM nếu model chưa được train theo flow objective.

### 13.8. Khi pixel-space vẫn phù hợp

Pixel-space diffusion có thể phù hợp khi resolution thấp, input dimension vừa phải, hoặc pixel-level fidelity là yêu cầu chính và autoencoder bottleneck gây mất thông tin. So sánh bằng cùng compute budget và target quality.

## 14. Bài tập thực hành và tự đối chiếu

Các số liệu trong bài tập được tạo để luyện tính toán, không phải kết quả benchmark.

### Bài 1 — Compression ratio

Ảnh RGB có kích thước 512×512×3 được encode thành latent 64×64×4.

1. Tính số phần tử của ảnh và latent.
2. Tính compression ratio theo số scalar.
3. Giải thích vì sao ratio này không đồng nghĩa số bytes lưu trữ giảm chính xác 48 lần.

### Bài 2 — Spatial factor và channel factor

Một encoder giảm mỗi chiều không gian 8 lần, input có 3 channels và latent có 4 channels.

1. Tính spatial reduction factor.
2. Tính compression ratio tổng.
3. Nếu latent channels tăng từ 4 lên 8, ratio thay đổi thế nào?

### Bài 3 — Latent scaling

Latent AE có standard deviation xấp xỉ 2.0. Pipeline dùng \(s=0.5\) và định nghĩa \(z_{\mathrm{diff}}=s z_{\mathrm{AE}}\).

1. Standard deviation sau scale là bao nhiêu?
2. Muốn decoder nhận latent AE convention, cần biến đổi ngược thế nào?
3. Điều gì xảy ra nếu inverse-scale bị bỏ qua?

### Bài 4 — Forward noising

Cho \(\bar\alpha_t=0.64\), \(z_0=2\), \(\epsilon=-1\). Tính \(z_t\) theo:

\[
z_t=\sqrt{\bar\alpha_t}z_0+
\sqrt{1-\bar\alpha_t}\epsilon.
\]

### Bài 5 — SNR

Với \(\bar\alpha_t=0.8\), tính SNR. Diễn giải mức đóng góp tương đối của signal và noise.

### Bài 6 — Classifier-free guidance

Unconditional prediction là \(\epsilon_u=0.2\), conditional prediction là \(\epsilon_c=0.6\), guidance scale \(w=3\). Tính \(\epsilon_{\mathrm{cfg}}\). Nếu tăng \(w\), điều gì có thể xảy ra với fidelity, alignment và diversity?

### Bài 7 — Attention scaling

Số latent spatial tokens tăng từ \(N=512\) lên \(N=1024\). Với dense self-attention, kích thước attention matrix thay đổi theo tỷ lệ bao nhiêu? Vì sao latent compression có thể giúp nhiều ở attention-heavy U-Net?

### Bài 8 — Chẩn đoán lỗi

Một LDM tạo ảnh có màu bị nhạt. Reconstruction từ VAE cũng bị nhạt. Hãy nêu thứ tự kiểm tra để xác định lỗi nằm ở VAE, latent scaling hay denoiser.

### Bài 9 — Đánh giá hai tầng

Model A có VAE reconstruction LPIPS tốt nhưng FID generated kém. Model B có reconstruction LPIPS kém hơn nhưng FID tốt hơn. Nêu ít nhất bốn yếu tố cần kiểm tra trước khi chọn model.

### Bài 10 — Latency budget

Một pipeline có encode condition 10 ms, mỗi denoiser step 20 ms, dùng 30 steps, decode 15 ms và overhead 5 ms. Tính latency gần đúng. Nếu giảm xuống 20 steps nhưng mỗi step vẫn 20 ms, latency giảm bao nhiêu?

### Bài 11 — Thay VAE

Bạn thay VAE của một pretrained LDM bằng VAE khác có cùng latent shape. Vì sao vẫn có thể sinh ảnh hỏng? Nêu các thống kê và convention cần so sánh.

### Bài 12 — Thiết kế thí nghiệm

Bạn muốn giảm inference latency mà giữ text alignment. Thiết kế thí nghiệm so sánh sampler/step count/guidance scale. Nêu các biến phải cố định và metrics cần báo.

<details>
<summary><strong>Đáp án và gợi ý tự đối chiếu</strong></summary>

**Bài 1.** Pixel elements \(=512\cdot512\cdot3=786\,432\). Latent elements \(=64\cdot64\cdot4=16\,384\). Ratio \(=786\,432/16\,384=\boxed{48}\). Bytes còn phụ thuộc dtype, quantization, compression codec và metadata.

**Bài 2.** Spatial reduction \(=8^2=\boxed{64}\). Compression ratio tổng \(=64(3/4)=\boxed{48}\). Với 8 latent channels, ratio \(=64(3/8)=\boxed{24}\).

**Bài 3.** Std sau scale \(=0.5(2.0)=\boxed{1.0}\). Inverse-scale \(z_{\mathrm{AE}}=z_{\mathrm{diff}}/0.5=2z_{\mathrm{diff}}\). Nếu bỏ inverse-scale, decoder nhận latent có magnitude nhỏ hơn convention và có thể tạo output sai contrast/màu hoặc artifact.

**Bài 4.** \(\sqrt{0.64}=0.8\), \(\sqrt{0.36}=0.6\). \(z_t=0.8(2)+0.6(-1)=1.6-0.6=\boxed{1.0}\).

**Bài 5.** SNR \(=0.8/(1-0.8)=0.8/0.2=\boxed{4}\). Signal power theo hệ số là gấp 4 noise power ở timestep đó; latent vẫn còn signal chi phối hơn noise.

**Bài 6.** \(\epsilon_{\mathrm{cfg}}=0.2+3(0.6-0.2)=0.2+1.2=\boxed{1.4}\). Guidance cao có thể tăng prompt adherence nhưng giảm diversity, tạo saturation/artifacts hoặc làm realism giảm.

**Bài 7.** Dense self-attention matrix có \(N^2\) entries; tăng N gấp đôi làm số entries tăng \(\boxed{4}\) lần. Nén latent giảm token count, từ đó giảm attention memory/compute.

**Bài 8.** Trước hết xem VAE reconstruction với input/preprocessing đúng; kiểm tra decoder output range và normalization; xác minh latent scaling/inverse-scale và checkpoint VAE; sau đó mới so denoiser prediction/scheduler. Vì reconstruction đã nhạt, nghi ngờ VAE/preprocessing trước khi đổ lỗi denoiser.

**Bài 9.** Kiểm tra FID sample count/feature extractor; prompt/seed và resolution có giống nhau không; VAE reconstruction có làm mất detail nhưng diffusion bù distribution statistics không; latent scale và denoiser config; condition alignment/diversity; uncertainty qua nhiều seeds. FID và LPIPS đo khía cạnh khác nhau.

**Bài 10.** Latency \(=10+30(20)+15+5=\boxed{630\text{ ms}}\). Với 20 steps: \(10+20(20)+15+5=\boxed{430\text{ ms}}\). Giảm \(\boxed{200\text{ ms}}\), khoảng 31.75% so với 630 ms; cần đo chất lượng sau giảm steps.

**Bài 11.** Cùng shape nhưng latent distribution, channel scales, posterior variance, reconstruction behavior và scaling factor có thể khác. So mean/std per channel, tails, correlation, posterior sample/mode, preprocessing, decoder output range và VAE revision. Denoiser cần được train tương thích với latent distribution mới.

**Bài 12.** Giữ checkpoint, VAE, prompt suite, seeds, resolution, dtype và evaluation pipeline cố định; sweep scheduler, steps và guidance scale theo grid có kiểm soát. Báo latency, FID, CLIP/text alignment, diversity/coverage và human review; chọn Pareto point thỏa quality constraints.

</details>

## 15. Checklist triển khai latent diffusion

- [ ] Đã xác định mục tiêu và lý do cần latent compression.
- [ ] Đã đánh giá VAE reconstruction trên held-out data và task-specific details.
- [ ] Đã ghi latent shape, spatial downsampling factor, channels và compression ratio.
- [ ] Đã đo latent mean/std, tails và channel-wise statistics.
- [ ] Đã cố định VAE checkpoint, posterior sample/mode convention và scaling factor.
- [ ] Encoder/decoder convention và preprocessing nhất quán giữa train/inference.
- [ ] Denoiser được train trên latent của đúng VAE và latent scale.
- [ ] Prediction type, noise schedule và scheduler config tương thích.
- [ ] Condition encoder/tokenizer và cross-attention dimension khớp model.
- [ ] Nếu dùng CFG, training có condition dropout/null-condition examples.
- [ ] Đã kiểm tra guidance scale, sampler và step count trên validation.
- [ ] Đánh giá reconstruction tách biệt với generation quality.
- [ ] Báo FID/LPIPS/text alignment/diversity theo protocol và sample count rõ ràng.
- [ ] Đo encode/decode latency, denoiser calls, peak VRAM và throughput.
- [ ] Đã kiểm tra latent mismatch, VAE artifacts, posterior collapse và domain shift.
- [ ] Lưu VAE, U-Net, text encoder, tokenizer, scheduler và toàn bộ configs/revisions.
- [ ] Lưu seeds, prompts, resolution, dtype và inference settings để tái lập.
- [ ] Nếu dùng synthetic data, đánh giá downstream utility trên real held-out test.

**Kết luận:** Latent diffusion tách bài toán sinh thành hai giai đoạn: autoencoder nén dữ liệu vào một biểu diễn nhỏ hơn, rồi diffusion model học phân phối và khử nhiễu trong latent space. Nén giảm chi phí denoising nhưng tạo bottleneck; chất lượng đầu ra phụ thuộc reconstruction, latent distribution, scaling convention và khả năng của decoder. Muốn hệ thống hoạt động ổn định, cần giữ VAE/denoiser/scheduler tương thích, conditioning đúng cách, đánh giá riêng reconstruction và generation, đồng thời đo trade-off giữa fidelity, diversity, alignment, latency và memory. Compression ratio lớn chỉ có giá trị khi thông tin cần thiết cho tác vụ vẫn được giữ trong latent.
