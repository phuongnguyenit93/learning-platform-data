# So sánh diffusion với GAN và VAE dưới ngân sách thực nghiệm đã nêu

Ba họ mô hình sinh phổ biến là Variational Autoencoder (VAE), Generative Adversarial Network (GAN) và diffusion model. Chúng học phân phối dữ liệu theo những cách khác nhau:

- **VAE** tối ưu cận dưới biến phân (ELBO), cân bằng khả năng tái tạo với regularization của latent distribution.
- **GAN** học qua trò chơi đối kháng giữa generator và discriminator/critic, thường tạo mẫu bằng một lần forward qua generator.
- **Diffusion** học đảo quá trình thêm nhiễu, sau đó tạo mẫu bằng nhiều bước denoising.

Không thể kết luận mô hình nào tốt nhất chỉ từ số optimizer steps, parameter count hoặc một metric duy nhất. Bài này xây dựng một protocol so sánh cụ thể trên CIFAR-10 32×32: cùng dữ liệu, preprocessing, GPU T4 và ngân sách tối đa 14 GPU-hours cho mỗi họ. Kết quả chính được so sánh theo **equal GPU-hours**, đồng thời báo chất lượng, độ đa dạng, chi phí huấn luyện và chi phí sinh mẫu.

Bài thuộc chương **Mô hình khuếch tán** của module **AI_DEEP_LEARNING**: thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

Sau bài học, người học có thể:

- Giải thích sự khác nhau giữa ELBO của VAE, adversarial objective của GAN và noise prediction của DDPM.
- Mô tả kiến trúc VAE tích chập, DCGAN/ResNet GAN và DDPM small U-Net.
- Thiết kế so sánh công bằng với cùng dữ liệu, preprocessing, phần cứng và ngân sách GPU-hours.
- Phân biệt số optimizer updates, số ảnh đã thấy, FLOPs/update và inference NFE.
- Đọc FID, KID, precision/recall cùng khoảng tin cậy và giới hạn cỡ mẫu.
- Đo latency, throughput và peak memory ở batch size 1 và 64.
- Xây dựng quality-cost Pareto view thay vì chọn winner bằng một con số.
- Báo cáo failed runs/seeds và giới hạn của kết luận thực nghiệm.

## 1. Câu hỏi thực nghiệm và phạm vi so sánh

### 1.1. Câu hỏi chính

Với cùng dữ liệu CIFAR-10 và cùng ngân sách tối đa 14 GPU-hours cho mỗi họ mô hình, VAE, GAN và diffusion đạt chất lượng, độ đa dạng và tốc độ sinh ảnh như thế nào?

Protocol thực nghiệm: **PRIME_DESIGNED_PROTOCOL_001**.

Đây là so sánh giữa ba **họ objective và sampling procedures**, không phải phép kiểm tra một implementation duy nhất đại diện cho toàn bộ họ. Kết luận phải gắn với kiến trúc và cấu hình cụ thể đã chạy.

### 1.2. Ba cấu hình được giao

| Họ | Cấu hình | Objective chính | Cách sinh ảnh |
|---|---|---|---|
| VAE | Convolutional encoder/decoder, latent dimension 128 | Gaussian reconstruction likelihood, ELBO với β=1 | Sample z từ prior rồi decoder một lần |
| GAN | DCGAN hoặc ResNet generator/discriminator | Hinge loss và R1 regularization | Sample latent z rồi generator một lần |
| Diffusion | DDPM small U-Net, epsilon prediction | MSE dự đoán noise, cosine schedule, 1000 train timesteps | DDIM 50 steps là operating point chính |

GAN được phép chọn DCGAN hoặc ResNet G/D sau tuning trong giới hạn compute. Không thay đổi architecture sau khi đã xem test results.

### 1.3. Phạm vi kết luận

Protocol đánh giá unconditional image generation. Không dùng class labels để điều kiện hóa generator; nhãn CIFAR-10 chỉ dùng để stratify train/validation split và có thể dùng phân tích phụ sau khi đã khóa cấu hình.

Kết quả trên CIFAR-10 32×32 không tự động suy rộng sang ảnh độ phân giải cao, dữ liệu ngoài tự nhiên, conditional generation hoặc modality khác.

## 2. Dataset, split và preprocessing

### 2.1. Dữ liệu chính thức

Sử dụng CIFAR-10:

- Official train: 50.000 ảnh RGB 32×32.
- Official test: 10.000 ảnh RGB 32×32.
- Mỗi ảnh có kích thước 32×32×3.

Chia official train thành:

- 45.000 ảnh train.
- 5.000 ảnh validation.

Dùng stratified split theo class với seed cố định để tỷ lệ 10 lớp được giữ gần tương đương giữa train và validation. Lưu chính xác split indices, seed và phiên bản thư viện dùng để tạo split.

Official test 10.000 ảnh chỉ được dùng sau khi đã khóa architecture, hyperparameters, checkpoint-selection rule và evaluation code.

### 2.2. Quy tắc dùng test

Test set không được dùng để:

- Chọn learning rate, batch size hoặc architecture.
- Chọn checkpoint.
- Chọn mask/noise/sampling hyperparameters.
- Chọn regularization hoặc threshold.
- Quyết định mô hình nào được báo cáo như cấu hình cuối.

Sau khi khóa cấu hình, chạy final evaluation trên test một lần theo protocol. Nếu phát hiện lỗi kỹ thuật khiến phải chạy lại, ghi rõ nguyên nhân, thay đổi và phạm vi chạy lại; không âm thầm dùng test như validation.

### 2.3. Preprocessing chung

- Giữ ảnh RGB 32×32.
- Chuẩn hóa pixel về khoảng [-1,1] cho cả ba họ.
- Dùng cùng random horizontal flip augmentation và cùng data pipeline cho VAE, GAN và diffusion.
- Chỉ áp dụng random horizontal flip cho train; validation và test dùng preprocessing xác định, không random augmentation.
- Giữ cùng quy tắc chuyển tensor, channel order và dtype.

Việc dùng cùng preprocessing giúp hạn chế khác biệt do dữ liệu. Mỗi mô hình vẫn có thể cần cách parameterize output phù hợp objective, nhưng phải ghi rõ và không thay đổi dữ liệu gốc hoặc thang đo giữa các họ. Khi tính metric, chuyển output của cả ba họ về cùng pixel range mà Inception extractor yêu cầu; nếu extractor nhận [0,1], áp dụng cùng phép clamp trong [-1,1] rồi đổi sang [0,1]. Ghi rõ quy tắc này vì Gaussian VAE có thể sinh giá trị ngoài miền [-1,1].

### 2.4. Gaussian likelihood trên ảnh đã chuẩn hóa

VAE dùng Gaussian reconstruction likelihood. Cần ghi rõ:

- Decoder dự đoán mean của Gaussian hay cả mean và variance.
- Variance cố định hay học được.
- Cách tính log-likelihood trên 3×32×32 pixel.
- Có clamp log-variance hoặc output range hay không.

Nếu dùng Gaussian variance cố định, negative log-likelihood tương đương MSE nhân một hệ số cộng hằng số. Không nên ghi đơn giản “MSE” rồi tuyên bố đã dùng Gaussian likelihood nếu không nêu giả định variance.

## 3. Ngân sách compute và quy tắc công bằng

### 3.1. Phần cứng và phần mềm

Mỗi họ chạy trên cùng:

- Một NVIDIA T4 16GB.
- Cùng host.
- Cùng CUDA/driver.
- Cùng framework và phiên bản thư viện.
- Cùng precision.

Ghi lại GPU model, driver, CUDA, framework, precision, host và các thiết lập benchmark. Không thay GPU hoặc precision riêng cho một họ.

### 3.2. Ngân sách tối đa mỗi họ

| Giai đoạn | Ngân sách mỗi họ | Ràng buộc |
|---|---:|---|
| Tuning | 2 GPU-hours | Tối đa 4 trials, chỉ dùng validation |
| Final training | 10 GPU-hours | 3 seeds cố định, chia đều tối đa 3h20/seed |
| Evaluation/benchmark | 2 GPU-hours | Bao gồm generation, quality metrics và tốc độ |
| **Tổng** | **14 GPU-hours** | Không cấp thêm compute riêng |

Các giới hạn này là trần cho từng họ. Dừng khi chạm trần; không chuyển giờ dư từ một họ sang họ khác và không cấp thêm compute cho mô hình đang có kết quả kém.

Ghi cả GPU-hours thực tế và wall-clock time. Với một T4, định nghĩa nhất quán GPU-hours là tổng thời lượng GPU được cấp cho các jobs của từng phase; wall-clock là thời gian thực tế từ lúc bắt đầu đến khi kết thúc phase theo đồng hồ. Ghi thêm GPU utilization nếu có để giải thích compute bị giới hạn bởi data loader/CPU. Không dùng utilization thấp để tự ý giảm số GPU-hours đã tiêu thụ.

### 3.3. Tuning budget

Mỗi họ có tối đa 2 GPU-hours và 4 trials. Mỗi trial phải ghi:

- Cấu hình thử và search space.
- Seed.
- Thời điểm bắt đầu/kết thúc.
- GPU-hours đã tiêu thụ.
- Lý do dừng: hoàn tất, early stop, lỗi hoặc hết budget.
- Validation metrics dùng để chọn cấu hình.

Không chạy thêm trial ngoài giới hạn để cứu một họ mô hình. Nếu một trial thất bại, ghi failed run và phần compute đã tiêu thụ.

### 3.4. Final training budget

Sau tuning, khóa một cấu hình cho mỗi họ và chạy ba seeds cố định. Tổng final-training budget là 10 GPU-hours/họ, chia đều tối đa 3 giờ 20 phút cho mỗi seed.

Không tăng thời gian một seed bằng cách lấy phần giờ của seed khác. Ghi rõ:

- Thời gian thực tế mỗi seed.
- Số optimizer updates.
- Số ảnh thật đã được đưa qua training pipeline.
- Batch size.
- Số epoch tương đương nếu có ý nghĩa.
- Parameter count.
- FLOPs/update.
- Peak memory.
- Failed runs và checkpoint cuối cùng được giữ.

### 3.5. Equal GPU-hours không phải equal updates

Ba objective có chi phí mỗi update khác nhau:

- VAE thường thực hiện encoder và decoder cho một batch.
- GAN có discriminator và generator updates; có thể có nhiều D updates cho một G update.
- Diffusion thực hiện U-Net prediction ở một timestep được lấy mẫu cho mỗi training example.

Vì vậy, equal GPU-hours không đảm bảo equal optimizer steps, equal images seen hay equal FLOPs. Đây là lý do phải báo tất cả các đại lượng đó riêng biệt. Kết luận chính dựa trên kết quả đạt được trong cùng compute budget, không dựa vào việc ép số updates bằng nhau.

## 4. VAE: convolutional encoder/decoder

### 4.1. Kiến trúc

VAE nhận ảnh x, encoder dự đoán tham số của posterior Gaussian:

$$
q_\phi(z\mid x)=
\mathcal{N}(\mu_\phi(x),
\operatorname{diag}(\sigma_\phi^2(x))).
$$

Latent dimension được cố định bằng 128. Reparameterization:

$$
z=\mu_\phi(x)+\sigma_\phi(x)\odot\epsilon,
\qquad \epsilon\sim\mathcal{N}(0,I).
$$

Decoder nhận z và parameterize Gaussian likelihood:

$$
p_\theta(x\mid z)=
\mathcal{N}(\mu_\theta(z),\Sigma_\theta(z)).
$$

Pipeline:

~~~text
RGB image 32x32
       |
       v
Convolutional encoder
       |
       v
mu(x), logvar(x)
       |
       v
Reparameterization -> z (128 dims)
       |
       v
Convolutional decoder
       |
       v
Gaussian reconstruction parameters
       |
       v
Reconstruction likelihood + KL
~~~

### 4.2. ELBO và β=1

ELBO:

$$
\operatorname{ELBO}(x)=
\mathbb{E}_{q_\phi(z\mid x)}
[\log p_\theta(x\mid z)]
-
D_{\mathrm{KL}}(q_\phi(z\mid x)\|p(z)).
$$

Loss tối thiểu hóa với β=1:

$$
\mathcal{L}_{VAE}=
\mathbb{E}_{q_\phi(z\mid x)}
[-\log p_\theta(x\mid z)]
+
D_{\mathrm{KL}}(q_\phi(z\mid x)\|p(z)).
$$

Với prior chuẩn tắc \(p(z)=\mathcal{N}(0,I)\) và posterior diagonal Gaussian:

$$
D_{\mathrm{KL}}=
-\frac12\sum_j
\left(1+\log\sigma_j^2-\mu_j^2-\sigma_j^2\right).
$$

β=1 nghĩa là dùng ELBO chuẩn. Không tự ý thay bằng β-VAE với β khác 1 trong final run.

### 4.3. Gaussian reconstruction likelihood

Với variance cố định \(\sigma_x^2\):

$$
-\log p_\theta(x\mid z)=
\frac12\sum_{c,h,w}
\left[
\frac{(x_{c,h,w}-\mu_{c,h,w}(z))^2}{\sigma_x^2}
+\log(2\pi\sigma_x^2)
\right].
$$

Nên tính tổng theo chiều pixel/channel cho từng ảnh rồi lấy mean theo batch để ELBO có scale nhất quán. Nếu thay bằng mean pixel loss mà không điều chỉnh KL tương ứng, trọng số tương đối giữa reconstruction và KL sẽ thay đổi.

### 4.4. Sampling và đánh đổi

Unconditional generation:

1. Lấy \(z\sim\mathcal{N}(0,I)\).
2. Đưa z qua decoder.
3. Lấy mean hoặc sample từ Gaussian likelihood theo quy ước đã khóa.
4. Đưa ảnh về thang pixel dùng cho evaluation.

VAE có sampling cost thấp, nhưng posterior regularization và likelihood objective có thể tạo ảnh mờ hơn GAN/diffusion trong một số cấu hình. Đây là giả thuyết thường gặp, không phải kết luận trước khi đo.

## 5. GAN: DCGAN hoặc ResNet G/D

### 5.1. Architecture selection

Trong tuning, chọn một trong hai cấu hình:

- DCGAN generator/discriminator.
- ResNet generator/discriminator.

Chọn cấu hình cuối bằng validation trong tối đa 4 trials và 2 GPU-hours. Ghi search space, số tham số G và D riêng, tổng số tham số, batch size và các hyperparameters được chọn.

Không đổi từ DCGAN sang ResNet sau khi xem test.

### 5.2. Hinge loss

Discriminator loss:

$$
\mathcal{L}_D=
\mathbb{E}_{x\sim P_r}
[\max(0,1-D(x))]
+
\mathbb{E}_{z}
[\max(0,1+D(G(z)))].
$$

Generator loss:

$$
\mathcal{L}_G=
-\mathbb{E}_{z}[D(G(z))].
$$

D(x) là score không bị giới hạn như xác suất. Hinge objective khuyến khích score real vượt margin +1 và score fake thấp hơn margin -1.

### 5.3. R1 regularization

R1 phạt gradient discriminator theo ảnh thật:

$$
\mathcal{L}_{R1}=
\frac{\gamma}{2}
\mathbb{E}_{x\sim P_r}
\left[\|\nabla_xD(x)\|_2^2\right].
$$

Tổng D objective:

$$
\mathcal{L}_{D,\mathrm{total}}=
\mathcal{L}_D+\mathcal{L}_{R1}.
$$

Nếu dùng lazy R1, ghi rõ regularization interval và hệ số đã hiệu chỉnh để phản ánh tần suất áp dụng. Tuning gamma, interval và optimizer trong budget cho phép; không tự gán một giá trị không được ghi trong experiment log.

### 5.4. Sampling

GAN unconditional sampling:

$$
z\sim p(z),\qquad \hat{x}=G(z).
$$

Một lần forward qua generator tạo một batch ảnh. Discriminator không cần chạy trong inference thông thường. Benchmark generation latency phải chỉ tính đường sinh mẫu; nếu báo thêm discriminator-assisted evaluation, tách riêng.

### 5.5. Mode collapse

GAN có thể tạo ảnh có fidelity cao nhưng thiếu coverage. Do đó, không kết luận GAN tốt chỉ từ một số ảnh đẹp hoặc critic loss. Cần xem precision và recall, diversity trực quan và metric trên đủ 10.000 mẫu mỗi seed.

## 6. Diffusion: DDPM small U-Net

### 6.1. Forward noising process

DDPM định nghĩa chuỗi thêm nhiễu:

$$
q(x_t\mid x_{t-1})=
\mathcal{N}(\sqrt{\alpha_t}x_{t-1},
\beta_t I),
\qquad \alpha_t=1-\beta_t.
$$

Với:

$$
\bar{\alpha}_t=\prod_{s=1}^{t}\alpha_s,
$$

có thể lấy trực tiếp:

$$
x_t=
\sqrt{\bar{\alpha}_t}x_0+
\sqrt{1-\bar{\alpha}_t}\epsilon,
\qquad \epsilon\sim\mathcal{N}(0,I).
$$

### 6.2. Epsilon prediction

Small U-Net nhận noisy image \(x_t\) và timestep t, dự đoán noise:

$$
\epsilon_\theta(x_t,t).
$$

Objective huấn luyện:

$$
\mathcal{L}_{\mathrm{diff}}=
\mathbb{E}_{x_0,t,\epsilon}
\left[
\|\epsilon-\epsilon_\theta(x_t,t)\|_2^2
\right].
$$

Timestep t được lấy mẫu từ các train timesteps theo quy tắc đã chọn. Protocol này cố định 1000 train timesteps và cosine noise schedule.

### 6.3. Cosine schedule và 1000 train timesteps

Cosine schedule định nghĩa tiến trình \(\bar{\alpha}_t\) theo một hàm cosine đã offset, sau đó suy ra beta values. Cần ghi implementation, offset, clipping và beta range cụ thể vì các chi tiết này có thể khác giữa thư viện.

1000 train timesteps là độ dài forward diffusion schedule. Nó không đồng nghĩa sampler inference phải chạy 1000 U-Net evaluations.

### 6.4. DDIM sampling

DDIM cho phép tạo mẫu bằng một chuỗi timestep con ít bước hơn. Từ noise prediction:

$$
\hat{x}_0=
\frac{x_t-\sqrt{1-\bar{\alpha}_t}
\epsilon_\theta(x_t,t)}
{\sqrt{\bar{\alpha}_t}}.
$$

Một dạng update DDIM:

$$
x_{t'}=
\sqrt{\bar{\alpha}_{t'}}\hat{x}_0+
\sqrt{1-\bar{\alpha}_{t'}-\sigma_t^2}
\epsilon_\theta(x_t,t)+
\sigma_t\xi,
$$

với \(\xi\sim\mathcal{N}(0,I)\) và \(\sigma_t\) điều khiển mức stochasticity. Cần cố định và báo eta/sigma convention, timestep spacing và clipping của predicted x0 để kết quả có thể tái lập.

### 6.5. Operating point và quality-cost points

- DDIM 50 steps là operating point chính.
- Nếu nằm trong 2 GPU-hours evaluation, đo thêm DDIM 10 và 25 steps.
- Báo số U-Net evaluations (NFE) thực tế.
- So sánh FID/KID và latency ở từng step count với cùng protocol, sample count và precision khi có thể.

Với diffusion, NFE gần với số lần gọi U-Net trong sampler. GAN và VAE generation thông thường dùng một forward pass qua generator/decoder, không ép phải có cùng số inference steps với diffusion.

## 7. Model capacity và compute accounting

### 7.1. Parameter count

Mục tiêu là khoảng 5–10 triệu parameters nếu khả thi. Đây là mục tiêu quy mô, không phải lý do phá vỡ compute cap hoặc thay đổi objective.

Báo:

- VAE: encoder, decoder và tổng trainable parameters.
- GAN: generator, discriminator và tổng trainable parameters.
- Diffusion: U-Net parameters.

Nếu một họ không đạt 5–10M, nêu rõ số thực tế và lý do. Không được tăng model size cho một họ mà không tính lại tuning/training compute.

### 7.2. FLOPs/update

Báo FLOPs/update và cách đo/ước lượng. Với GAN, cần tách:

- FLOPs của một discriminator update.
- FLOPs của một generator update.
- FLOPs của một training cycle theo lịch D/G đã dùng.

Với VAE và diffusion, nêu FLOPs của một training update gồm forward và backward theo convention của profiler. Nếu công cụ chỉ đo forward FLOPs, ghi rõ và không gọi đó là full training FLOPs.

### 7.3. Images seen và updates

Báo số ảnh thật đã xử lý trong training. Với GAN, discriminator có thể đọc nhiều real batches hơn số generator updates; vì vậy báo riêng D updates và G updates cùng số real images seen. Với VAE/diffusion, báo optimizer updates và tổng batch examples đã xử lý.

Không suy số ảnh đã thấy từ epoch nếu sampler, drop_last, early stopping hoặc repeated batches làm số thực khác dự kiến.

### 7.4. Peak memory

Đo peak allocated GPU memory trong training và inference. Ghi rõ:

- Batch size.
- Precision.
- Có activation checkpointing hay không.
- Có EMA model hay không nếu implementation dùng.
- Peak memory của model và data pipeline nếu profiler có thể phân biệt.

Không so peak memory của một model ở batch size khác với model còn lại mà không báo.

## 8. Tuning và khóa cấu hình

### 8.1. Search protocol

Mỗi họ có tối đa 4 trials trong 2 GPU-hours. Search space có thể gồm:

- Learning rate.
- Batch size.
- Optimizer parameters.
- Architecture variant trong phạm vi được phép.
- Regularization parameters.
- EMA hoặc sampling settings nếu implementation sử dụng.

Không cần ép các họ có cùng learning rate hay cùng batch size; cần dùng cùng compute budget và báo search space cùng selected config.

### 8.2. Chọn checkpoint

Checkpoint được chọn bằng validation. Quy tắc chọn phải xác định trước và phù hợp với từng họ, ví dụ validation FID/KID hoặc metric validation đã định nghĩa. Không chọn checkpoint bằng test FID.

Nếu dùng nhiều metric validation, nêu metric primary và tie-break rule. Lưu checkpoint cho từng seed và log quá trình.

### 8.3. Tính reproducibility

Ghi seed cho:

- Python, NumPy và framework.
- CUDA random generators.
- DataLoader worker seeds.
- Split generation.
- Model initialization.
- Noise sampling và latent sampling.

Deterministic kernels có thể giảm throughput; nếu bật/tắt, ghi rõ. Cùng seed không bảo đảm hai framework/kiến trúc sinh cùng chuỗi ngẫu nhiên, nhưng giúp tái lập từng implementation.

## 9. Các nguồn sai lệch khi so sánh

- **Preprocessing khác nhau:** làm thay đổi phân phối đầu vào.
- **Augmentation khác nhau:** một họ nhận dữ liệu hiệu quả hơn.
- **Validation leakage:** chọn config theo test hoặc test-like samples.
- **Unequal compute:** một họ được cấp thêm giờ hoặc trial.
- **Unequal sample count:** FID/KID có độ biến thiên khác nhau.
- **Different feature extractor:** metric không còn so sánh trực tiếp.
- **Different inference precision:** latency không cùng điều kiện.
- **Checkpoint cherry-picking:** chỉ báo seed tốt nhất.
- **Ignoring failed runs:** làm kết quả có vẻ ổn định hơn thực tế.

Mọi sai lệch đã xảy ra phải được ghi trong report, không xóa khỏi lịch sử.

## 10. Chất lượng mẫu: FID, KID, precision và recall

Mỗi seed sinh 10.000 ảnh. So sánh với cùng 10.000 ảnh official test sau khi đã khóa cấu hình. Dùng cùng Inception feature extractor, cùng phiên bản và cùng preprocessing cho tất cả họ.

### 10.1. Fréchet Inception Distance

FID fit Gaussian lên feature vectors của ảnh thật và ảnh sinh, rồi tính Fréchet distance:

$$
\operatorname{FID}=
\|\mu_r-\mu_g\|_2^2+
\operatorname{Tr}\left(
\Sigma_r+\Sigma_g
-2(\Sigma_r\Sigma_g)^{1/2}
\right).
$$

Trong đó \(\mu_r,\Sigma_r\) là mean/covariance feature của real images; \(\mu_g,\Sigma_g\) là của generated images. FID thấp hơn thường biểu thị hai phân phối feature gần nhau hơn.

FID không phải phép đo hoàn hảo:

- Phụ thuộc Inception extractor và preprocessing.
- Có bias hữu hạn mẫu và nhạy với sample count.
- Có thể không phản ánh tốt khác biệt về semantic fidelity trong domain không phù hợp với extractor.
- Một con số tổng hợp không cho biết mô hình bỏ sót mode nào.

Do đó, giữ cùng 10.000 real images, 10.000 generated images/seed, extractor version và preprocessing. Ghi rõ resize, interpolation, channel order, pixel range và normalization đưa vào extractor. Không so FID từ sample count khác nhau như thể chúng có cùng độ bất định.

### 10.2. Kernel Inception Distance

KID đo Maximum Mean Discrepancy (MMD) giữa Inception features bằng kernel polynomial trong cấu hình thường dùng. Estimator chuẩn của KID có tính không chệch, nhưng phương sai vẫn phụ thuộc sample size, kernel và cách chọn subsets.

KID thấp hơn thường tốt hơn. Báo cách chia subsets, số lần lấy mẫu và sample count. Không thay extractor hoặc kernel giữa các họ.

### 10.3. Generative precision và recall

Precision đo mức độ mẫu sinh nằm gần manifold dữ liệu thật, gần với fidelity. Recall đo mức độ mô hình bao phủ manifold dữ liệu thật, gần với coverage/diversity.

- Precision cao, recall thấp: ảnh sinh có thể trông hợp lý nhưng thiếu mode.
- Recall cao, precision thấp: mô hình bao phủ rộng nhưng có thể sinh nhiều mẫu kém chất lượng.
- Cả hai cao: fidelity và coverage cùng tốt hơn theo estimator đã chọn.

Precision/recall phụ thuộc feature space, neighborhood rule và estimator. Ghi rõ implementation, feature extractor, k hoặc neighborhood setting và sample count. Không diễn giải hai chỉ số này như precision/recall của classifier.

### 10.4. Kết hợp metric

Không chọn mô hình chỉ bằng FID. Cần xem đồng thời:

- FID và KID.
- Generative precision và recall.
- Visual samples được lấy theo seed cố định và quy tắc thống nhất.
- Chất lượng theo từng seed.
- Độ bất định do sample subsets.

Nếu FID tốt hơn nhưng recall giảm rõ, có thể mô hình tạo mẫu sắc nét hơn nhưng thiếu coverage. Nếu precision/recall và FID mâu thuẫn, báo trade-off thay vì tuyên bố winner tuyệt đối.

## 11. Sample count, bootstrap và uncertainty

### 11.1. Kết quả theo từng seed

Với ba seeds cố định, báo metric từng seed, mean và standard deviation:

$$
\bar{m}=\frac{1}{3}\sum_{s=1}^{3}m_s.
$$

Độ lệch chuẩn seed phản ánh một phần biến thiên do initialization và training stochasticity. Chỉ có ba seeds nên ước lượng variability giữa các lần train còn thô; không diễn giải như một phân phối ổn định của mọi lần huấn luyện.

### 11.2. Bootstrap trên sample subsets

Trong mỗi seed:

1. Giữ reference test set cố định và có cùng 10.000 ảnh.
2. Bootstrap chỉ số ảnh real và generated theo quy tắc đã định; trong cùng một bootstrap replicate, dùng cùng sampled real indices cho cả ba họ để phép so sánh được paired.
3. Tính lại FID/KID/precision/recall trên các resampled subsets.
4. Lặp đủ số bootstrap replicates đã ghi.
5. Lấy percentile interval 2.5%–97.5% làm 95% bootstrap CI.

Chọn trước số bootstrap replicates B (ví dụ 1.000 nếu nằm trong evaluation budget) và giữ cố định cho mọi họ. Ghi seed của bootstrap procedure.

Bootstrap ảnh ước lượng sampling uncertainty của metric trên tập mẫu hữu hạn; nó không thay thế seed variability và không biến ba seeds thành nhiều lần train độc lập.

### 11.3. Khoảng tin cậy kết hợp seed và subset

Có thể báo hai lớp:

- CI theo subsets trong từng seed.
- CI tổng hợp qua seed và subsets bằng hierarchical bootstrap: resample seed-level results, sau đó resample real/generated indices trong seed được chọn.

Vì chỉ có ba seeds, bootstrap ở cấp seed có độ phân giải thấp và không ổn định. Báo rõ CI này mang tính mô tả; đặt cạnh từng seed, mean±std và CI theo subsets để người đọc thấy cả hai nguồn bất định.

### 11.4. Giới hạn sample size

FID/KID trên 10.000 ảnh vẫn là ước lượng hữu hạn. Một bootstrap CI hẹp không bao quát mọi sai số do feature extractor, model selection, data split hoặc training randomness. Không dùng CI như bằng chứng rằng mọi khác biệt nhỏ đều có ý nghĩa thực tiễn.

Nếu thêm DDIM 10/25-step nhưng không đủ thời gian tạo đủ 10.000 ảnh mỗi seed, phải ghi sample count riêng. Không so trực tiếp FID ở sample count khác nhau mà không có phân tích sensitivity hoặc giới hạn rõ ràng.

## 12. Inference benchmark: latency, throughput và memory

### 12.1. Operating conditions

Benchmark tất cả mô hình trên cùng NVIDIA T4 16GB, cùng host, CUDA/driver, framework và precision. Đo ở:

- Batch size 1.
- Batch size 64.

Trước khi đo:

1. Load checkpoint và chuyển model sang evaluation mode.
2. Warmup cố định, ghi số warmup iterations.
3. Đồng bộ CUDA trước và sau vùng đo.
4. Lặp đủ số lần và ghi phân phối latency.
5. Reset và đọc peak memory theo cùng quy ước.

### 12.2. CUDA synchronization

CUDA operations thường chạy bất đồng bộ. Nếu chỉ dùng đồng hồ CPU mà không synchronize, thời gian đo có thể chỉ là thời gian enqueue kernels.

Pseudocode:

~~~python
import time
import numpy as np
import torch

def benchmark_call(fn, warmup=20, repeats=100):
    for _ in range(warmup):
        fn()
    torch.cuda.synchronize()

    times_ms = []
    for _ in range(repeats):
        torch.cuda.synchronize()
        start = time.perf_counter()
        fn()
        torch.cuda.synchronize()
        times_ms.append((time.perf_counter() - start) * 1000.0)

    return {
        "p50_ms": float(np.percentile(times_ms, 50)),
        "p95_ms": float(np.percentile(times_ms, 95)),
        "mean_ms": float(np.mean(times_ms)),
    }
~~~

Đoạn code là khung benchmark; trong thực nghiệm phải ghi warmup/repeats thực tế, batch, precision, có tính host-to-device transfer hay không và có bao gồm random latent/noise generation hay không.

### 12.3. Latency và throughput

Latency:

- p50: thời gian trung vị cho một lần sinh batch.
- p95: thời gian mà 95% lần đo không vượt quá.

Throughput:

$$
\operatorname{throughput}=
\frac{\text{số ảnh sinh}}
{\text{thời gian đo}}.
$$

Báo images/second ở batch 1 và 64. Batch 64 có thể tăng throughput nhưng không nhất thiết giảm latency cho một request đơn.

### 12.4. Peak memory

Reset peak memory stats trước benchmark và ghi peak allocated/reserved memory theo cùng API. Nêu rõ chỉ tính GPU model memory hay cả buffer/sampler. Không so sánh memory khi một mô hình giữ thêm batch hoặc output cache mà mô hình khác không giữ.

### 12.5. Đường sinh mẫu của từng họ

| Họ | Inference path | Số lần forward chính |
|---|---|---:|
| VAE | Sample z → decoder | 1 |
| GAN | Sample z → generator | 1 |
| Diffusion DDIM | Khởi tạo noise → U-Net lặp theo timestep | 10/25/50 NFE |

VAE không cần encoder khi sinh unconditional samples. GAN không cần discriminator khi sinh. Diffusion cần nhiều U-Net evaluations; đây là chi phí cốt lõi của iterative denoising.

### 12.6. Tách model-only và end-to-end

Nên ghi rõ benchmark đo:

- **Model-only:** latent/noise tensor đã ở GPU; đo đường forward sinh mẫu.
- **End-to-end:** gồm chuẩn bị noise/latent, chuyển dữ liệu, sampling và chuyển output nếu deployment cần.

Hai số trả lời câu hỏi khác nhau. Nếu chỉ có thời gian cho một benchmark, dùng cùng định nghĩa cho cả ba họ và nêu chính xác phạm vi đo.

## 13. Quality-cost curve và Pareto analysis

### 13.1. Trục chất lượng và chi phí

Với mỗi cấu hình, báo ít nhất:

- FID/KID.
- Precision/recall.
- Latency p50/p95.
- Throughput.
- Peak memory.
- NFE hoặc số forward calls.
- Parameter count và FLOPs.

Có thể vẽ FID theo latency hoặc throughput. Vì FID thấp tốt hơn, điểm ở phía dưới thường tốt hơn; throughput cao hơn tốt hơn. Với precision/recall, cần xem đồng thời cả hai.

### 13.2. Pareto frontier

Một cấu hình bị dominated nếu có cấu hình khác vừa có chất lượng không kém, vừa có chi phí không cao hơn, và ít nhất một chiều tốt hơn rõ rệt.

Các cấu hình không bị dominated tạo Pareto frontier. Không có một winner duy nhất nếu:

- Một mô hình có FID tốt hơn nhưng chậm hơn nhiều.
- Một mô hình có throughput cao nhưng recall thấp.
- Một mô hình có FID/KID tốt nhưng peak memory vượt giới hạn deployment.
- Khoảng tin cậy chồng lấn đáng kể.

### 13.3. Diffusion quality-cost points

DDIM 10, 25 và 50 steps tạo ba điểm trên quality-cost curve. Thông thường NFE tăng làm latency tăng; chất lượng có thể cải thiện nhưng không bảo đảm đơn điệu ở mọi implementation.

Operating point chính vẫn là DDIM 50. 10/25-step points là bổ sung nếu nằm trong 2 GPU-hours evaluation cap. Nếu hết budget trước khi hoàn thành, báo điểm đã đo và ghi rõ điểm chưa chạy.

GAN/VAE có một forward pass ở inference; không nhân tạo số bước lặp để ép chúng ngang diffusion. So sánh theo latency/throughput thực tế.

## 14. Bảng báo cáo kết quả

Không điền số liệu giả định vào bảng. Khi chạy thí nghiệm, điền giá trị đo thực tế, đơn vị, seed và CI.

### 14.1. Training và capacity

| Trường | VAE | GAN | Diffusion |
|---|---:|---:|---:|
| Architecture đã chọn | — | — | — |
| Trainable parameters | — | — | — |
| FLOPs/update | — | — | — |
| Optimizer updates | — | D updates / G updates | — |
| Images seen | — | — | — |
| Batch size | — | — | — |
| Peak training memory | — | — | — |
| Tuning GPU-hours | — | — | — |
| Final GPU-hours | — | — | — |
| Evaluation GPU-hours | — | — | — |
| Wall-clock time | — | — | — |
| Failed runs/seeds | — | — | — |

### 14.2. Quality

| Metric | VAE | GAN | Diffusion DDIM-50 |
|---|---:|---:|---:|
| FID, mean ± std across seeds | — | — | — |
| FID, 95% bootstrap CI | — | — | — |
| KID, mean ± std across seeds | — | — | — |
| KID, 95% bootstrap CI | — | — | — |
| Generative precision | — | — | — |
| Generative recall | — | — | — |
| Sample count per seed | 10.000 | 10.000 | 10.000 |

### 14.3. Inference

| Metric | VAE | GAN | Diffusion DDIM-10 | DDIM-25 | DDIM-50 |
|---|---:|---:|---:|---:|---:|
| NFE | 1 | 1 | 10 | 25 | 50 |
| Latency p50, batch 1 | — | — | — | — | — |
| Latency p95, batch 1 | — | — | — | — | — |
| Throughput, batch 1 | — | — | — | — | — |
| Latency p50, batch 64 | — | — | — | — | — |
| Latency p95, batch 64 | — | — | — | — | — |
| Throughput, batch 64 | — | — | — | — | — |
| Peak inference memory | — | — | — | — | — |

Nếu DDIM 10/25 không được đo do hết evaluation budget, đánh dấu **not run within cap**, không suy diễn hoặc nội suy kết quả.

## 15. Diễn giải kết quả và giới hạn

### 15.1. Chất lượng mẫu và objective

VAE tối ưu likelihood/ELBO; GAN tối ưu quan hệ đối kháng; diffusion tối ưu noise prediction theo forward noising process. Những objective này không cùng đơn vị, nên không so sánh raw training losses giữa ba họ.

Một VAE có ELBO tốt hơn không có nghĩa FID tốt hơn. GAN loss thấp hơn không trực tiếp có nghĩa ảnh đẹp hơn. Diffusion noise MSE giảm không bảo đảm sampler 50 steps có quality tốt nhất. Dùng metrics trên generated samples để so sánh chung.

### 15.2. Compute và số ảnh đã thấy

Nếu một họ có nhiều updates hơn trong cùng GPU-hours, điều đó có thể phản ánh update rẻ hơn, batch nhỏ hơn hoặc kiến trúc hiệu quả hơn. Đây là một phần của kết quả equal-compute, không phải lý do loại bỏ kết quả.

Tuy nhiên, phải báo images seen và FLOPs/update để người đọc hiểu mô hình đã nhận bao nhiêu dữ liệu và thực hiện bao nhiêu phép tính.

### 15.3. Training compute và inference compute

Equal training GPU-hours không có nghĩa inference cost bằng nhau. Diffusion có thể dùng nhiều NFE để tăng quality; GAN/VAE sinh bằng một forward pass. Vì vậy, báo riêng:

- Chất lượng sau cùng tại cùng training budget.
- Chi phí sinh một ảnh hoặc một batch.
- Quality-cost curve theo DDIM steps.

### 15.4. Không tuyên bố winner tuyệt đối khi metric mâu thuẫn

Nếu FID/KID, precision/recall và latency cho kết luận khác nhau, kết luận phải có điều kiện theo use case. Ví dụ:

- Ưu tiên latency thấp: chọn điểm có throughput/latency phù hợp.
- Ưu tiên coverage: xem recall cùng precision.
- Ưu tiên fidelity: xem FID/KID cùng visual inspection.
- Ưu tiên deployment: cân nhắc memory, batch size và p95 latency.

Khi CI chồng lấn, nói rõ dữ liệu chưa đủ để phân biệt chắc chắn. Không dùng một thứ hạng đơn giản để che độ bất định.

### 15.5. Giới hạn external validity

Kết quả chỉ áp dụng trực tiếp cho CIFAR-10 32×32, preprocessing, architectures, compute budget và hardware đã mô tả. Kết quả có thể đổi khi:

- Tăng độ phân giải.
- Dùng dataset lớn hoặc domain khác.
- Dùng conditional labels.
- Thay U-Net/ResNet capacity.
- Dùng GPU khác hoặc precision khác.
- Thay inference sampler hoặc quality evaluator.

## 16. Ví dụ loss và pseudo-code theo từng họ

### 16.1. VAE objective

~~~python
import torch

def vae_loss(x, recon_mean, mu, logvar, fixed_logvar):
    # Gaussian NLL với variance cố định.
    fixed_logvar = torch.as_tensor(
        fixed_logvar, device=x.device, dtype=x.dtype
    )
    variance = torch.exp(fixed_logvar)
    nll = 0.5 * (
        (x - recon_mean).pow(2) / variance + fixed_logvar
    )
    nll = nll.flatten(start_dim=1).sum(dim=1)

    kl = -0.5 * (
        1.0 + logvar - mu.pow(2) - logvar.exp()
    ).sum(dim=1)

    # beta = 1: negative ELBO
    return (nll + kl).mean()
~~~

Code giả định fixed_logvar là scalar hoặc tensor broadcast được, encoder trả mu/logvar cùng shape và decoder trả Gaussian mean. Cần thêm hằng số \(\frac12\log(2\pi)\) nếu cần báo NLL tuyệt đối; hằng số không ảnh hưởng gradient khi variance cố định.

### 16.2. GAN hinge và R1

~~~python
import torch
import torch.nn.functional as F

def discriminator_hinge_loss(real_scores, fake_scores):
    return (
        F.relu(1.0 - real_scores).mean()
        + F.relu(1.0 + fake_scores).mean()
    )

def r1_penalty(discriminator, real_images):
    real_images = real_images.detach().requires_grad_(True)
    scores = discriminator(real_images)
    gradients = torch.autograd.grad(
        outputs=scores.sum(),
        inputs=real_images,
        create_graph=True,
    )[0]
    return gradients.flatten(start_dim=1).pow(2).sum(dim=1).mean()

def generator_hinge_loss(fake_scores):
    return -fake_scores.mean()
~~~

Tổng D loss bằng hinge loss cộng \(\frac{\gamma}{2}\) nhân R1 penalty theo quy ước đã chọn. Nếu áp dụng lazy R1, cần điều chỉnh hệ số theo interval và báo đúng implementation.

### 16.3. DDPM epsilon prediction loss

~~~python
import torch
import torch.nn.functional as F

def diffusion_training_loss(unet, images, alpha_bar):
    batch_size = images.size(0)
    device = images.device
    num_steps = alpha_bar.numel()

    t = torch.randint(0, num_steps, (batch_size,), device=device)
    noise = torch.randn_like(images)

    a_bar = alpha_bar[t].view(batch_size, 1, 1, 1)
    noisy = a_bar.sqrt() * images + (1.0 - a_bar).sqrt() * noise

    predicted_noise = unet(noisy, t)
    return F.mse_loss(predicted_noise, noise)
~~~

Code giả định alpha_bar nằm cùng device, được index theo timestep 0-based và U-Net nhận timestep theo định dạng tương thích. Cosine schedule 1000 steps phải được tạo theo implementation đã khóa. Sampling DDIM dùng timestep subset riêng, không thay đổi số train timesteps.

## 17. Quy trình thực nghiệm từ đầu đến cuối

1. **Tạo split:** stratified 45k/5k từ official train 50k bằng seed cố định; lưu indices.
2. **Khóa test:** giữ official test 10k ngoài tuning và checkpoint selection.
3. **Chuẩn hóa dữ liệu:** RGB 32×32, [-1,1], random horizontal flip chung cho ba họ.
4. **Cố định môi trường:** cùng T4 16GB, host, CUDA/driver, framework và precision.
5. **Tuning:** tối đa 2 GPU-hours và 4 trials mỗi họ; chọn config bằng validation.
6. **Khóa architecture:** VAE conv latent 128 Gaussian ELBO β=1; GAN DCGAN hoặc ResNet hinge+R1; DDPM small U-Net epsilon/cosine/1000 steps.
7. **Final training:** ba seeds cố định trong tổng 10 GPU-hours mỗi họ, tối đa 3h20 mỗi seed.
8. **Ghi training accounting:** parameters, FLOPs/update, optimizer updates, images seen, peak memory, GPU-hours, wall-clock và failed runs.
9. **Chọn checkpoint:** dùng validation theo rule đã khóa.
10. **Sinh mẫu cuối:** mỗi seed tạo 10.000 ảnh; DDIM-50 là operating point chính.
11. **Đánh giá chất lượng:** cùng Inception extractor/preprocessing, FID/KID, precision/recall, mean và 95% bootstrap CI.
12. **Benchmark:** batch 1/64, warmup, CUDA synchronization, p50/p95, throughput và peak memory.
13. **Quality-cost:** nếu còn trong 2h evaluation cap, thêm DDIM 10/25 steps và so NFE/latency/quality.
14. **Phân tích:** xem metric mâu thuẫn, uncertainty, failed seeds và giới hạn sample size.
15. **Báo cáo:** kết luận theo equal GPU-hours và Pareto trade-off, không chọn winner tuyệt đối khi bằng chứng không nhất quán.

## 18. Bài tập tự kiểm tra

1. VAE, GAN và diffusion tối ưu ba objective nào?
2. Vì sao không thể so raw VAE ELBO, GAN hinge loss và diffusion noise MSE như cùng một thước đo?
3. Vì sao Gaussian likelihood của VAE cần ghi rõ variance parameterization?
4. Với latent dimension 128, VAE tạo unconditional sample bằng những bước nào?
5. Viết hinge discriminator loss, generator loss và R1 penalty.
6. Vì sao GAN cần báo D updates và G updates riêng?
7. DDPM 1000 train timesteps có nghĩa inference bắt buộc chạy 1000 U-Net calls không?
8. DDIM 50 steps khác 10 steps ở quality-cost trade-off nào cần đo?
9. Vì sao equal GPU-hours không đồng nghĩa equal optimizer steps hoặc equal images seen?
10. Tại sao official test 10k chỉ được dùng sau khi khóa cấu hình?
11. FID và KID có những giới hạn sample-size nào?
12. Generative precision và recall bổ sung thông tin gì so với FID?
13. Vì sao cần bootstrap theo subsets và báo seed-level variability riêng?
14. Vì sao benchmark latency phải gọi CUDA synchronize?
15. Nêu các trường phải ghi khi đo batch size 1 và 64.
16. Nếu diffusion DDIM-50 có FID tốt nhất nhưng p95 latency cao, còn GAN có throughput tốt hơn nhưng recall thấp, kết luận thế nào?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. VAE tối ưu negative ELBO; GAN tối ưu adversarial hinge objectives với R1; diffusion tối ưu noise prediction MSE.
2. Chúng là loss khác định nghĩa, scale và ý nghĩa; so sánh chung phải dựa trên generated-sample metrics và chi phí.
3. Variance quyết định scale NLL và cân bằng reconstruction/KL; fixed variance khiến NLL liên hệ với MSE nhưng có hệ số/hằng số cụ thể.
4. Sample z từ prior chuẩn, đưa qua convolutional decoder, lấy mean hoặc sample Gaussian theo quy ước, chuyển output về pipeline evaluation.
5. D: E[relu(1-D(real))]+E[relu(1+D(fake))]; G: -E[D(fake)]; R1: gamma/2 E[||grad_x D(x)||²].
6. D và G có lịch cập nhật/chi phí khác nhau; chỉ báo tổng updates sẽ che tần suất mỗi mạng được tối ưu.
7. Không. 1000 là train diffusion timesteps; DDIM có thể dùng timestep subset với 10/25/50 NFE.
8. 50 steps thường tốn nhiều U-Net calls hơn, có thể cải thiện chất lượng; cần đo FID/KID và latency/throughput để biết lợi ích thực.
9. Mỗi objective/architecture có FLOPs và chi phí mỗi update khác nhau; GAN còn có nhiều D/G updates.
10. Để tránh chọn model hoặc hyperparameters dựa trên kết quả test, làm lạc quan đánh giá cuối.
11. Metric hữu hạn mẫu có variance/bias; bootstrap CI chỉ mô tả sampling uncertainty và phụ thuộc extractor/subset.
12. Precision phản ánh fidelity, recall phản ánh coverage/diversity; một mô hình có thể tốt một chiều và kém chiều kia.
13. Subset bootstrap mô tả uncertainty do sample count; seed variability phản ánh training randomness. Ba seeds vẫn là cỡ mẫu nhỏ.
14. CUDA chạy bất đồng bộ; synchronize để thời gian đo bao trọn kernel execution.
15. Hardware/software/precision, warmup, repeats, p50/p95, throughput, memory, model-only hay end-to-end, batch và NFE.
16. Báo Pareto trade-off: diffusion có lợi thế fidelity tại chi phí latency cao; GAN có throughput cao nhưng coverage thấp hơn. Lựa chọn tùy mục tiêu và CI, không tuyên bố winner tuyệt đối.

</details>

**Ghi nhớ:** VAE, GAN và diffusion khác nhau ở objective, cách học và chi phí sinh mẫu. So sánh công bằng cần cùng CIFAR-10 split, preprocessing, T4 và ngân sách 14 GPU-hours mỗi họ, đồng thời báo updates, images seen, FLOPs và parameters. Dùng FID/KID cùng precision/recall và uncertainty; đo latency/throughput/memory với batch 1/64 và CUDA synchronization. Diffusion được đánh giá ở DDIM-50 làm operating point chính, thêm 10/25 steps nếu còn evaluation budget. Kết luận theo equal compute và Pareto quality-cost, giữ nguyên failed runs và không tuyên bố winner tuyệt đối khi các metric mâu thuẫn.
