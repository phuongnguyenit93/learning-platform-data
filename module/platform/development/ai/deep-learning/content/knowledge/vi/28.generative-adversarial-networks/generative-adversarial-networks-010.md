# So sánh GAN với VAE về biểu diễn và chất lượng mẫu sinh

## 1. Hai hướng tiếp cận cho mô hình sinh

Generative Adversarial Network (GAN) và Variational Autoencoder (VAE) đều học phân phối dữ liệu để tạo mẫu mới, nhưng dùng hai nguyên lý huấn luyện khác nhau. GAN học thông qua trò chơi đối kháng giữa generator và discriminator; VAE học mô hình latent-variable bằng cách tối đa hóa một cận dưới của log-likelihood.

Khác biệt này ảnh hưởng đến cách mỗi mô hình biểu diễn dữ liệu, cách lấy mẫu, khả năng tái tạo input, mức độ đa dạng và cách đánh giá. GAN thường được biết đến với ảnh sinh sắc nét, nhưng có thể bỏ sót mode của phân phối. VAE có encoder cung cấp posterior cho từng input và objective xác suất rõ ràng, nhưng reconstruction có thể mờ khi likelihood/decoder không mô tả tốt cấu trúc perceptual.

Không có kết luận tuyệt đối rằng một họ mô hình luôn tạo mẫu tốt hơn. Kết quả phụ thuộc kiến trúc, likelihood, objective, dữ liệu, compute, cách chọn checkpoint và metric. Một so sánh đúng phải đo riêng fidelity, diversity, coverage và chất lượng representation.

Trong chương **Mạng sinh đối kháng** của module **AI_DEEP_LEARNING**, bài học này tập trung so sánh GAN với VAE về biểu diễn và chất lượng mẫu sinh. Module hướng đến thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

> **Nguyên tắc:** Chất lượng mẫu sinh, độ bao phủ phân phối và chất lượng embedding là ba câu hỏi khác nhau. FID thấp không tự chứng minh representation tốt; reconstruction tốt cũng không chứng minh mô hình tạo được mẫu đa dạng.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích mục tiêu adversarial của GAN và ELBO của VAE.
- So sánh latent space, inference và khả năng encode một quan sát.
- Phân tích trade-off giữa fidelity, diversity, coverage và reconstruction.
- Giải thích mode collapse ở GAN và posterior collapse ở VAE.
- Chọn metric phù hợp: FID, Inception Score, precision/recall, density/coverage, NLL hoặc reconstruction metrics.
- Hiểu các giới hạn khi so sánh GAN và VAE bằng một metric duy nhất.
- Xây dựng baseline GAN và VAE bằng PyTorch.
- Thiết kế thí nghiệm công bằng và báo cáo representation lẫn sample quality.

## 2. GAN: generator học phân phối qua discriminator

### 2.1. Kiến trúc cơ bản

GAN gồm hai mạng:

- **Generator** \(G_\theta\): nhận latent noise \(z\sim p(z)\) và tạo mẫu giả \(\tilde x=G_\theta(z)\).
- **Discriminator** \(D_\phi\): nhận một mẫu \(x\) và dự đoán mẫu đó đến từ dữ liệu thật hay generator.

Với ảnh, generator có thể là mạng convolutional/up-sampling; discriminator có thể là CNN phân loại real/fake. Với dữ liệu khác, hai mạng được thiết kế theo modality tương ứng.

### 2.2. Minimax objective

Objective GAN gốc:

\[
\boxed{
\min_G\max_D
V(D,G)=
\mathbb E_{x\sim p_{\mathrm{data}}}[\log D(x)]
+\mathbb E_{z\sim p(z)}[\log(1-D(G(z)))].
}
\]

Discriminator tối đa hóa khả năng phân biệt real/fake; generator tối thiểu hóa objective đối kháng. Khi generator tạo phân phối trùng với dữ liệu và discriminator đạt điều kiện tối ưu lý tưởng, discriminator không phân biệt được hai nguồn và output tiến về 0,5.

### 2.3. Non-saturating generator loss

Trong thực tế, generator thường dùng non-saturating loss:

\[
\boxed{
\mathcal L_G=-\mathbb E_{z\sim p(z)}
[\log D(G(z))].
}
\]

Discriminator dùng binary cross-entropy:

\[
\mathcal L_D=
-\mathbb E_x[\log D(x)]
-\mathbb E_z[\log(1-D(G(z)))].
\]

Non-saturating loss có thể cung cấp gradient hữu ích hơn ở giai đoạn đầu khi discriminator phân biệt fake rất tốt. Đây là biến thể tối ưu phổ biến, không phải thay đổi định nghĩa generator/discriminator.

### 2.4. Vai trò của discriminator

Discriminator tạo tín hiệu học cho generator bằng cách phân biệt mẫu thật và mẫu giả. Trong nhiều GAN, discriminator học các feature hữu ích cho việc đánh giá cấu trúc và texture của dữ liệu. Tuy nhiên, discriminator được tối ưu cho nhiệm vụ real/fake, không nhất thiết tạo embedding tối ưu cho classification, retrieval hoặc clustering.

Có thể dùng intermediate features của discriminator làm representation, nhưng cần đánh giá bằng linear probe, k-NN hoặc downstream task thay vì mặc định chúng là semantic embeddings tốt.

### 2.5. GAN không có encoder trong cấu hình cơ bản

Generator ánh xạ từ latent \(z\) sang dữ liệu \(x\), nhưng không cung cấp trực tiếp hàm nghịch đảo \(x\rightarrow z\). Với một ảnh quan sát, muốn tìm latent code tương ứng cần:

- Tối ưu latent \(z\) để \(G(z)\) khớp ảnh.
- Huấn luyện encoder riêng.
- Dùng kiến trúc có inference path như BiGAN/ALI hoặc encoder-based GAN.

Vì vậy, GAN cơ bản phù hợp với sampling từ prior nhưng không thuận tiện cho reconstruction từng input nếu không bổ sung cơ chế inference.

## 3. VAE: latent-variable model và variational inference

### 3.1. Generative model

VAE giả định dữ liệu được sinh từ latent \(z\):

\[
p_\theta(x,z)=p(z)p_\theta(x\mid z).
\]

Trong đó \(p(z)\) là prior, thường là \(\mathcal N(0,I)\), còn decoder \(p_\theta(x\mid z)\) định nghĩa likelihood của dữ liệu khi biết latent.

Marginal likelihood:

\[
p_\theta(x)=\int p(z)p_\theta(x\mid z)\,dz.
\]

Tích phân này thường khó tính trực tiếp, nên VAE dùng encoder để xấp xỉ posterior:

\[
q_\phi(z\mid x).
\]

### 3.2. ELBO

Với một quan sát \(x\):

\[
\boxed{
\mathcal L_{\mathrm{ELBO}}(x)
=\mathbb E_{q_\phi(z\mid x)}
[\log p_\theta(x\mid z)]
-D_{\mathrm{KL}}(q_\phi(z\mid x)\|p(z)).
}
\]

ELBO là cận dưới của log-likelihood:

\[
\log p_\theta(x)=
\mathcal L_{\mathrm{ELBO}}(x)
+D_{\mathrm{KL}}(q_\phi(z\mid x)\|p_\theta(z\mid x)).
\]

Huấn luyện VAE tối đa hóa ELBO, tương đương tối thiểu hóa:

\[
\mathcal L_{\mathrm{VAE}}
=\mathcal L_{\mathrm{reconstruction}}
+\mathcal L_{\mathrm{KL}}.
\]

Reconstruction term phụ thuộc likelihood được chọn. KL regularization đưa posterior gần prior để sampling từ prior có thể tạo latent ở vùng mà decoder đã học.

### 3.3. Encoder và reparameterization

Với posterior Gaussian diagonal:

\[
q_\phi(z\mid x)=
\mathcal N(\mu_\phi(x),\operatorname{diag}(\sigma_\phi^2(x))).
\]

Lấy mẫu bằng reparameterization:

\[
z=\mu_\phi(x)+\sigma_\phi(x)\odot\epsilon,
\qquad \epsilon\sim\mathcal N(0,I).
\]

Encoder cung cấp posterior riêng theo từng input. Có thể dùng posterior mean làm deterministic embedding, hoặc lấy mẫu latent để biểu diễn uncertainty.

### 3.4. Likelihood ảnh hưởng đến reconstruction

VAE không mặc định dùng MSE hoặc BCE cho mọi dữ liệu. Likelihood cần phù hợp:

- Bernoulli/BCE: dữ liệu nhị phân hoặc pixels được diễn giải theo Bernoulli.
- Gaussian: dữ liệu liên tục với noise model Gaussian.
- Discretized logistic: một lựa chọn cho pixel intensity rời rạc.
- Likelihood phù hợp modality: categorical cho token, count distribution cho dữ liệu đếm, v.v.

Nếu decoder giả định pixels độc lập có điều kiện theo \(z\), likelihood đơn giản có thể tạo trung bình của nhiều khả năng khác nhau và khiến ảnh trông mờ. Đây là một nguyên nhân thường gặp của blur trong một số VAE, không phải tính chất bắt buộc của mọi VAE.

## 4. So sánh mục tiêu huấn luyện

### 4.1. GAN tối ưu sự phân biệt giữa hai phân phối

GAN không trực tiếp tối đa hóa likelihood của từng mẫu quan sát. Generator nhận gradient thông qua discriminator để tạo mẫu khiến discriminator khó phân biệt. Chất lượng mẫu phụ thuộc vào trò chơi tối ưu giữa hai mạng.

### 4.2. VAE tối ưu cận dưới likelihood

VAE tối ưu reconstruction likelihood và regularization posterior. Objective xác suất giúp đánh giá NLL hoặc bound liên quan, nhưng cận ELBO có thể lỏng và phụ thuộc chất lượng variational posterior.

### 4.3. Bảng so sánh

| Khía cạnh | GAN cơ bản | VAE |
| --- | --- | --- |
| Mục tiêu | Adversarial distribution matching | Variational lower bound của log-likelihood |
| Thành phần chính | Generator + discriminator | Encoder + decoder |
| Latent input | Sample từ prior \(p(z)\) | Posterior \(q(z\mid x)\) khi encode; prior khi sinh |
| Inference \(x\rightarrow z\) | Không có sẵn trong GAN cơ bản | Có encoder |
| Reconstruction | Cần inversion/encoder bổ sung | Là thành phần trực tiếp của objective |
| Likelihood tường minh | Thường không tractable | Có likelihood decoder |
| Failure mode điển hình | Mode collapse, training instability | Posterior collapse, blurry samples tùy likelihood |
| Đánh giá | Sample metrics, diversity/coverage | Likelihood/bounds, reconstruction, sample metrics |

GAN và VAE có nhiều biến thể lai. Ví dụ VAE-GAN thêm adversarial loss cho decoder; BiGAN/ALI học inference mapping cho GAN; adversarial autoencoder dùng discriminator để regularize aggregate latent distribution. Khi so sánh, cần gọi đúng kiến trúc và objective thực sự được huấn luyện.

## 5. Latent representation: khả năng encode và cấu trúc không gian

### 5.1. Latent của GAN

Trong GAN cơ bản, \(z\sim p(z)\) là nguồn biến thiên dùng để sinh mẫu. Thay đổi \(z\) có thể thay đổi thuộc tính của output, nhưng không có bảo đảm mỗi chiều latent tương ứng với một yếu tố ngữ nghĩa độc lập.

Một generator có thể tạo manifold dữ liệu từ prior noise. Tuy nhiên:

- Một số chiều latent có thể bị generator bỏ qua.
- Các directions có thể tương quan hoặc khó diễn giải.
- Một vùng latent có thể sinh mẫu chất lượng kém.
- Nhiều latent codes có thể cho output gần nhau.

Do không có encoder, GAN cơ bản không trực tiếp cung cấp \(q(z\mid x)\) cho một mẫu thực.

### 5.2. Latent của VAE

VAE học posterior \(q_\phi(z\mid x)\), do đó có thể ánh xạ một input vào phân phối latent. Mean \(\mu_\phi(x)\) thường dùng làm embedding; variance biểu diễn mức độ bất định theo posterior family.

KL term khuyến khích posterior gần prior, giúp latent space có thể sampling. Nhưng nếu KL pressure quá mạnh hoặc decoder quá mạnh, posterior có thể gần prior cho mọi input (posterior collapse), làm latent mất thông tin.

### 5.3. Smoothness và interpolation

VAE thường khuyến khích latent posterior nằm trong vùng prior thông qua KL, nên interpolation giữa latent codes có thể đi qua vùng decoder đã được regularize. Tuy nhiên, smoothness phụ thuộc prior, posterior, decoder và dữ liệu; không được bảo đảm chỉ vì dùng VAE.

GAN có thể tạo interpolation mượt nếu generator học ánh xạ liên tục và latent codes nằm trong vùng prior hợp lý. Với Gaussian prior, spherical interpolation (slerp) đôi khi phù hợp hơn linear interpolation vì giữ độ lớn latent gần mức điển hình của prior.

### 5.4. Disentanglement

Disentangled representation mong muốn các dimensions hoặc directions phản ánh những yếu tố biến thiên riêng biệt. VAE có thể tăng áp lực factorization bằng beta-VAE hoặc các regularizers; GAN có thể dùng latent factorization, InfoGAN hoặc mapping networks. Nhưng:

- Latent dimension không tự động tương ứng một thuộc tính có ý nghĩa.
- Thứ tự, scale và hướng latent có thể thay đổi giữa các lần train.
- Disentanglement không thể được suy ra chỉ từ ảnh interpolation đẹp.
- Cần metric hoặc đánh giá theo yếu tố đã biết, khi có ground truth phù hợp.

### 5.5. Dùng embedding cho downstream task

VAE encoder cung cấp embedding theo từng input một cách tự nhiên. Có thể đánh giá bằng linear probe, k-NN, retrieval, clustering hoặc regression/classification downstream. Posterior variance có thể hữu ích cho tác vụ cần uncertainty.

GAN cơ bản có thể dùng discriminator features hoặc huấn luyện encoder inversion. Nhưng embedding đó phụ thuộc cách xây dựng inference path và không tương đương latent prior \(z\) được lấy mẫu cho generation.

### 5.6. Representation quality không đồng nghĩa generation quality

Generator có thể tạo ảnh đẹp nhưng latent không tách lớp tốt. Ngược lại, VAE encoder có thể tạo embedding hữu ích cho classification dù ảnh reconstruction không sắc nét nhất. Vì thế cần tách:

1. Sample quality: mẫu sinh trông có thật và hợp phân phối không?
2. Coverage/diversity: mô hình có bao phủ nhiều mode không?
3. Representation quality: embedding có giữ cấu trúc phục vụ downstream task không?
4. Inference quality: encoder/inversion có ánh xạ input về latent phù hợp không?

## 6. Chất lượng mẫu sinh: fidelity, diversity và coverage

### 6.1. Fidelity

Fidelity là mức độ mẫu sinh trông giống mẫu thật hoặc phù hợp phân phối dữ liệu theo một tiêu chí. Với ảnh, fidelity có thể liên quan texture, biên, cấu trúc và tính hợp lý ngữ nghĩa. Với âm thanh, fidelity liên quan timbre, phổ, nhịp và artifact; với chuỗi thời gian, liên quan phân phối biên, autocorrelation và động lực theo thời gian.

GAN thường có lợi thế trong một số thiết lập về sharpness/perceptual fidelity vì discriminator cung cấp tín hiệu adversarial tập trung vào đặc trưng phân biệt. Nhưng GAN có thể tạo mẫu sắc nét mà thiếu các mode hiếm.

### 6.2. Diversity

Diversity đo mức biến thiên giữa các mẫu sinh. Một generator tạo nhiều mẫu khác nhau có thể có diversity cao, nhưng nếu khác biệt chỉ là noise hoặc artifact thì không có nghĩa chất lượng tốt.

### 6.3. Coverage

Coverage hỏi liệu mô hình có sinh được các vùng/mode khác nhau của phân phối thật hay không. Mô hình có thể đạt fidelity cao ở một vài mode nhưng bỏ sót các mode còn lại.

### 6.4. Mode collapse trong GAN

Mode collapse xảy ra khi generator chỉ tạo một phần nhỏ các mode của dữ liệu. Nhiều latent codes khác nhau có thể cho output gần giống nhau. Discriminator có thể chưa phát hiện hoặc generator khai thác một vùng dễ đánh lừa.

Dấu hiệu:

- Nhiều mẫu sinh gần trùng nhau.
- Feature embeddings của generated samples có diversity thấp.
- Một số lớp/nhóm hiếm biến mất.
- Precision có thể cao nhưng recall/coverage thấp.

### 6.5. Posterior collapse trong VAE

Posterior collapse là khi:

\[
q_\phi(z\mid x)\approx p(z)
\]

cho nhiều input \(x\). Encoder không truyền đủ thông tin input vào latent; decoder có thể tái tạo bằng các đường khác. Đây không phải mode collapse: một bên là generator không bao phủ đủ mode; bên kia là posterior latent ít phụ thuộc input.

### 6.6. Blur và sharpness

VAE với likelihood pixel-wise đơn giản có thể dự báo trung bình giữa nhiều khả năng, tạo ảnh mờ. GAN dùng adversarial loss có thể khuyến khích texture sắc nét. Tuy nhiên, VAE với decoder/autoregressive likelihood mạnh, hierarchical latent hoặc perceptual/adversarial objectives có thể tạo mẫu rất chất lượng; GAN cũng có thể sinh artifact hoặc mất coverage.

## 7. Metric đánh giá mẫu sinh

### 7.1. Fréchet Inception Distance (FID)

FID so sánh phân phối feature của ảnh thật và ảnh sinh trong một feature space, thường dùng activations của Inception network. Giả sử hai phân phối feature được xấp xỉ Gaussian với mean \(\mu_r,\mu_g\) và covariance \(\Sigma_r,\Sigma_g\):

\[
\boxed{
\operatorname{FID}
=\|\mu_r-\mu_g\|_2^2
+\operatorname{Tr}\left(
\Sigma_r+\Sigma_g
-2(\Sigma_r\Sigma_g)^{1/2}
\right).
}
\]

FID thấp hơn thường được diễn giải là hai phân phối feature gần nhau hơn. Nhưng FID:

- Phụ thuộc feature extractor và preprocessing.
- Có bias/variance phụ thuộc số lượng mẫu.
- Có thể không phát hiện mọi dạng mode dropping.
- Không đo trực tiếp representation quality cho downstream task.

Khi so sánh, dùng cùng feature extractor, resize/normalization, sample count, real split và implementation. Không so số FID từ hai pipeline khác nhau như thể chúng cùng thang đo.

### 7.2. Inception Score (IS)

IS dùng phân phối class prediction \(p(y\mid x)\) từ classifier pretrained:

\[
\boxed{
\operatorname{IS}
=\exp\left(
\mathbb E_{x\sim p_g}
D_{\mathrm{KL}}(p(y\mid x)\|p(y))
\right).
}
\]

IS cao khi mỗi ảnh có class prediction sắc nét và phân phối class tổng thể đa dạng. Hạn chế:

- Không cần real reference set để tính.
- Phụ thuộc classifier và taxonomy của classifier.
- Không phát hiện tốt mọi dạng mode collapse.
- Có thể bị đánh lừa bởi mẫu có classifier confidence cao nhưng không thật.

IS không nên dùng một mình để kết luận chất lượng mẫu.

### 7.3. Precision và recall cho generative models

Precision trong generative modeling thường mô tả tỷ lệ mẫu sinh nằm gần manifold dữ liệu thật, như một chỉ báo fidelity. Recall mô tả mức độ manifold dữ liệu thật được bao phủ bởi mẫu sinh, như một chỉ báo coverage.

Một mô hình có precision cao, recall thấp có thể tạo mẫu rất thật nhưng thiếu mode. Mô hình có recall cao, precision thấp có thể bao phủ rộng nhưng tạo nhiều mẫu kém chất lượng.

### 7.4. Density và coverage

Density/coverage là các metric dựa trên neighborhood/manifold trong feature space:

- Density đánh giá generated samples nằm trong vùng lân cận của real data ở mức nào.
- Coverage đánh giá bao nhiêu real samples được generated distribution bao phủ.

Chúng bổ sung cho precision/recall bằng cách đo mật độ và độ bao phủ theo quy tắc neighborhood. Kết quả phụ thuộc feature space, số neighbors và implementation.

### 7.5. Likelihood và NLL

VAE có likelihood decoder nên có thể đánh giá log-likelihood hoặc NLL, dù marginal likelihood thường không tính chính xác và ELBO chỉ là lower bound. Importance Weighted Autoencoder (IWAE) có thể cung cấp bound chặt hơn khi dùng nhiều importance samples.

GAN cơ bản không có tractable normalized likelihood cho dữ liệu, vì generator ánh xạ latent sang data và thường không có phép biến đổi khả nghịch với Jacobian tractable. Vì vậy, không thể so NLL của GAN với VAE nếu chưa bổ sung một density estimator hoặc một phương pháp likelihood estimation chung.

NLL tốt cũng không nhất thiết đồng nghĩa perceptual quality tốt. Với ảnh phức tạp, likelihood pixel-space có thể ưu tiên chi tiết thống kê mà con người ít quan tâm.

### 7.6. Reconstruction metrics

Với mô hình có encoder-decoder như VAE:

- MSE/MAE: đo sai khác pixel/giá trị.
- PSNR: biến đổi từ MSE theo dynamic range.
- SSIM: đo cấu trúc cục bộ theo cách gần với perception hơn MSE trong một số trường hợp.
- Perceptual distance: so feature representations từ mạng pretrained.

Các metric này chỉ đánh giá reconstruction theo một input. GAN cơ bản không có encoder nên cần inversion hoặc encoder bổ sung để có phép so sánh tương ứng.

### 7.7. Metric theo modality

| Modality | Fidelity/quality | Diversity/coverage | Lưu ý |
| --- | --- | --- | --- |
| Ảnh | FID, precision, human evaluation | Recall, coverage, nearest-neighbor diversity | Feature extractor phải phù hợp domain |
| Âm thanh | FAD, spectral metrics, listening tests | Coverage theo speaker/event/style | Không chỉ dựa waveform MSE |
| Văn bản | Human evaluation, task-specific quality | Distinct-n, self-BLEU, semantic coverage | Fluency và diversity có thể xung đột |
| Chuỗi thời gian | Distributional/statistical distances, forecast utility | Mode/regime coverage, temporal diversity | Giữ autocorrelation và temporal constraints |
| Đồ thị | Validity, motif/statistics distances | Degree/subgraph/motif coverage | Kiểm tra graph constraints và domain validity |

Không áp dụng FID/IS mặc định cho mọi modality. Chọn feature extractor và metric phù hợp với dữ liệu, domain và mục tiêu ứng dụng.

## 8. Bảng so sánh tổng hợp

| Tiêu chí | GAN | VAE |
| --- | --- | --- |
| Sample sharpness | Thường mạnh trong một số bài toán ảnh | Có thể mờ với likelihood pixel-wise đơn giản |
| Diversity/coverage | Có nguy cơ mode collapse | Có thể bao phủ tốt hơn nhưng phụ thuộc latent/prior/decoder |
| Input encoding | Cần inversion/encoder bổ sung | Encoder posterior có sẵn |
| Reconstruction | Không phải mục tiêu trực tiếp của GAN cơ bản | Có trong ELBO |
| Latent uncertainty | Prior noise khi sinh; không có posterior mặc định | Posterior \(q(z\mid x)\) |
| Likelihood | Không tractable trong GAN cơ bản | Likelihood decoder và ELBO/NLL bound |
| Training | Minimax/adversarial dynamics, có thể bất ổn | Variational optimization, thường ổn định hơn nhưng có thể posterior collapse |
| Feature learning | Discriminator features có thể hữu ích | Encoder latent có thể dùng trực tiếp |
| Failure mode | Mode collapse, artifacts, instability | Posterior collapse, blur, prior mismatch |
| Metric chính | FID, precision/recall, density/coverage, human evaluation | ELBO/NLL bound, reconstruction, FID và diversity metrics |

Đây là xu hướng thường gặp, không phải định luật. Các kiến trúc hiện đại và objective lai có thể thay đổi trade-off đáng kể.

## 9. PyTorch: baseline GAN và VAE trên ảnh vector hóa

Ví dụ sau minh họa cấu trúc huấn luyện trên ảnh grayscale 28×28. Mục đích là làm rõ gradient flow và objective; không phải cấu hình đạt kết quả benchmark. Hai mô hình dùng cùng kích thước input để dễ theo dõi, nhưng objective khác nhau nên không so raw loss trực tiếp.

### 9.1. Generator và discriminator

```python
import torch
import torch.nn as nn


class Generator(nn.Module):
    def __init__(self, latent_dim=64, output_dim=784):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(latent_dim, 256),
            nn.LeakyReLU(0.2),
            nn.Linear(256, 512),
            nn.BatchNorm1d(512),
            nn.LeakyReLU(0.2),
            nn.Linear(512, output_dim),
            nn.Tanh(),
        )

    def forward(self, z):
        return self.net(z)


class Discriminator(nn.Module):
    def __init__(self, input_dim=784):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(input_dim, 512),
            nn.LeakyReLU(0.2),
            nn.Dropout(0.2),
            nn.Linear(512, 256),
            nn.LeakyReLU(0.2),
            nn.Linear(256, 1),  # logits, không sigmoid
        )

    def forward(self, x):
        return self.net(x)


latent_dim = 64
generator = Generator(latent_dim=latent_dim)
discriminator = Discriminator()
```

Generator dùng Tanh nên dữ liệu ảnh phải được chuẩn hóa về [-1,1]. Discriminator trả logits để dùng BCEWithLogitsLoss, tránh sigmoid tách rời.

### 9.2. Một bước cập nhật GAN

```python
import torch
import torch.nn as nn


criterion = nn.BCEWithLogitsLoss()
g_optimizer = torch.optim.Adam(
    generator.parameters(), lr=2e-4, betas=(0.5, 0.999)
)
d_optimizer = torch.optim.Adam(
    discriminator.parameters(), lr=2e-4, betas=(0.5, 0.999)
)


def gan_train_step(real_images, latent_dim, generator, discriminator):
    batch_size = real_images.shape[0]
    real_images = real_images.flatten(1)
    device = real_images.device

    # 1) Update discriminator.
    discriminator.train()
    generator.train()
    z = torch.randn(batch_size, latent_dim, device=device)
    fake_images = generator(z)

    real_logits = discriminator(real_images)
    fake_logits = discriminator(fake_images.detach())
    real_targets = torch.ones_like(real_logits)
    fake_targets = torch.zeros_like(fake_logits)

    d_loss = (
        criterion(real_logits, real_targets)
        + criterion(fake_logits, fake_targets)
    )
    d_optimizer.zero_grad(set_to_none=True)
    d_loss.backward()
    d_optimizer.step()

    # 2) Update generator; discriminator parameters stay fixed.
    for parameter in discriminator.parameters():
        parameter.requires_grad_(False)

    z = torch.randn(batch_size, latent_dim, device=device)
    generated = generator(z)
    generated_logits = discriminator(generated)
    g_loss = criterion(
        generated_logits, torch.ones_like(generated_logits)
    )

    g_optimizer.zero_grad(set_to_none=True)
    g_loss.backward()
    g_optimizer.step()

    for parameter in discriminator.parameters():
        parameter.requires_grad_(True)

    return d_loss.detach(), g_loss.detach()
```

Đây là non-saturating GAN với BCE logits. Thực nghiệm thực tế có thể cần điều chỉnh số lần cập nhật D/G, learning rate, normalization, spectral normalization hoặc objective như hinge/WGAN-GP. Không xem loss D/G riêng lẻ là metric sample quality.

### 9.3. VAE encoder-decoder

```python
import torch
import torch.nn as nn
import torch.nn.functional as F


class VAE(nn.Module):
    def __init__(self, input_dim=784, hidden_dim=400, latent_dim=32):
        super().__init__()
        self.encoder = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.ReLU(),
        )
        self.mu = nn.Linear(hidden_dim, latent_dim)
        self.logvar = nn.Linear(hidden_dim, latent_dim)
        self.decoder = nn.Sequential(
            nn.Linear(latent_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, input_dim),
        )

    def encode(self, x):
        h = self.encoder(x)
        return self.mu(h), self.logvar(h).clamp(-20.0, 10.0)

    @staticmethod
    def reparameterize(mu, logvar):
        std = torch.exp(0.5 * logvar)
        return mu + std * torch.randn_like(std)

    def decode(self, z):
        return self.decoder(z)  # Bernoulli logits

    def forward(self, x):
        mu, logvar = self.encode(x)
        z = self.reparameterize(mu, logvar)
        return self.decode(z), mu, logvar


def vae_loss(logits, x, mu, logvar):
    reconstruction = F.binary_cross_entropy_with_logits(
        logits, x, reduction="none"
    ).sum(dim=1).mean()
    kl = -0.5 * (
        1.0 + logvar - mu.pow(2) - logvar.exp()
    ).sum(dim=1).mean()
    return reconstruction + kl, reconstruction.detach(), kl.detach()
```

VAE này dùng Bernoulli likelihood nên target phải nằm trong [0,1]. Với ảnh liên tục hoặc dữ liệu có đặc tính khác, thay decoder distribution và reconstruction loss tương ứng.

### 9.4. Một bước cập nhật VAE

```python
import torch


vae = VAE(input_dim=784, hidden_dim=400, latent_dim=32)
vae_optimizer = torch.optim.Adam(vae.parameters(), lr=1e-3)


def vae_train_step(images, vae, optimizer):
    x = images.flatten(1)
    logits, mu, logvar = vae(x)
    loss, recon, kl = vae_loss(logits, x, mu, logvar)

    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    optimizer.step()
    return loss.detach(), recon, kl
```

Để tạo mẫu mới, lấy \(z\sim\mathcal N(0,I)\) rồi đưa qua decoder. Để encode input, dùng vae.encode(x); posterior mean là embedding deterministic đơn giản, còn logvar cung cấp thông tin uncertainty theo Gaussian posterior.

## 10. Đánh giá representation của GAN và VAE

### 10.1. Linear probe

Đóng băng encoder/backbone và huấn luyện một classifier tuyến tính trên labeled training subset. Với VAE, có thể dùng posterior mean. Với GAN, có thể dùng discriminator intermediate features hoặc encoder của một GAN có inference network.

So sánh cùng downstream labels và split, cùng protocol chọn checkpoint, cùng classifier head và số bước tối ưu; báo accuracy/F1/AUROC tùy bài toán.

Nếu GAN không có encoder, phải ghi rõ feature lấy từ discriminator layer nào; không lấy generator input \(z\) rồi xem đó là embedding của ảnh thật.

### 10.2. k-NN và retrieval

Tính embedding cho validation/test samples, chuẩn hóa nếu protocol yêu cầu, rồi đo k-NN accuracy hoặc retrieval Recall@K/mAP. Kiểm tra nearest neighbors có cùng semantic content hay chỉ trùng background, style hoặc nguồn dữ liệu.

### 10.3. Reconstruction và inversion

VAE có thể encode rồi decode input trực tiếp:

\[
\hat x=\operatorname{Decoder}(\mu_\phi(x)).
\]

GAN cơ bản cần latent inversion:

\[
z^*=\arg\min_z
\mathcal L_{\mathrm{perceptual}}(x,G(z))
+\lambda\mathcal R(z).
\]

Inversion phụ thuộc optimizer, initialization, regularization và số bước. Khi so reconstruction, phải ghi rõ encoder/inversion procedure và compute budget.

### 10.4. Latent traversal và interpolation

Chọn một input hoặc latent code, thay đổi từng dimension/direction rồi quan sát output. Traversal giúp hiểu generator/decoder nhạy với directions nào. Nhưng một direction tạo thay đổi trực quan không chứng minh nó là yếu tố nhân quả hay disentangled semantic factor.

Với \(z_a,z_b\), linear interpolation:

\[
z(\alpha)=(1-\alpha)z_a+\alpha z_b,
\qquad \alpha\in[0,1].
\]

Với Gaussian prior, có thể thử spherical interpolation để duy trì norm gần vùng điển hình của prior. So sánh interpolation về tính liên tục, artifact và thay đổi semantic; tránh kết luận chỉ từ một cặp latent.

## 11. Thiết kế so sánh sample quality công bằng

### 11.1. Kiểm soát dữ liệu và preprocessing

- Dùng cùng train/validation/test split.
- Chuẩn hóa input và output theo quy tắc phù hợp từng likelihood/activation.
- Dùng cùng resolution và sample count khi tính FID.
- Không để near-duplicates hoặc nguồn dữ liệu trùng giữa split.
- Không dùng test set để chọn checkpoint/hyperparameters.

### 11.2. Kiểm soát compute

So sánh cùng số epochs chưa chắc công bằng nếu throughput khác nhau. Nên báo GPU hours hoặc accelerator time, số optimizer steps, batch size toàn cục, parameter count, peak memory, thời gian sampling và compute dành cho tuning/checkpoint selection.

### 11.3. Sampling protocol

Với GAN, lấy \(z\) từ đúng prior và sampling settings đã công bố. Với VAE, lấy \(z\) từ prior khi đánh giá unconditional generation; không lấy posterior samples từ test inputs nếu mục tiêu là unconditional sample quality.

Nếu đánh giá conditional generation, dùng cùng điều kiện đầu vào/candidate conditions và báo rõ cách lấy latent.

### 11.4. Chọn checkpoint và random seeds

GAN có thể dao động theo thời gian; VAE cũng có thể trade-off giữa reconstruction, KL và sample quality. Chọn checkpoint bằng validation protocol được định trước. Dùng nhiều seeds, báo mean và độ phân tán; không chọn seed tốt nhất rồi xem đó là kết quả đại diện.

## 12. Phân tích failure modes

### 12.1. GAN mode collapse

Triệu chứng gồm generated samples lặp lại, recall/coverage thấp dù precision/FID có thể tương đối tốt, và một số lớp hoặc vùng dữ liệu bị thiếu.

Hướng xử lý có thể gồm thay objective, điều chỉnh D/G balance, minibatch discrimination, spectral normalization, gradient penalty hoặc diversity regularization. Mỗi biện pháp có trade-off về ổn định, compute và fidelity.

### 12.2. GAN discriminator quá mạnh

Nếu discriminator phân biệt fake quá dễ, generator có thể nhận gradient yếu hoặc không hữu ích tùy objective. Cần theo dõi D/G losses, gradient norms, discriminator accuracy và sample snapshots; không điều chỉnh chỉ dựa trên một loss scalar.

### 12.3. VAE posterior collapse

Nếu KL gần 0 và posterior gần prior cho hầu hết input, decoder có thể bỏ qua latent. Kiểm tra KL theo dimension, active units, latent ablation và mutual information. Biện pháp có thể gồm KL warm-up, free bits, capacity control, cải thiện inference network hoặc điều chỉnh decoder.

### 12.4. VAE prior mismatch

Aggregate posterior có thể khác prior. Khi sampling từ prior, decoder có thể nhận latent ở vùng ít được posterior sử dụng và tạo mẫu kém. Có thể khảo sát richer priors, flow-based posterior/prior hoặc importance-weighted objectives; cần kiểm tra cả prior matching lẫn latent usage.

### 12.5. Blur không phải metric duy nhất

Một ảnh blur có thể có MSE thấp nếu là trung bình của nhiều khả năng; ảnh sắc nét có thể sai nội dung. Kết hợp pixel metrics, perceptual metrics, feature distribution metrics và human evaluation.

## 13. Mở rộng và mô hình lai

### 13.1. VAE-GAN

VAE-GAN kết hợp reconstruction/variational objective với adversarial signal. Decoder vừa phải tái tạo input vừa tạo mẫu giống dữ liệu thật theo discriminator. Điều này có thể cải thiện perceptual quality nhưng làm objective phức tạp hơn và cần cân bằng các loss terms.

### 13.2. BiGAN và ALI

BiGAN/ALI học generator \(G(z)\) cùng encoder \(E(x)\) trong một objective đối kháng trên cặp (data, latent). Nhờ đó có inference mapping cho dữ liệu thật. Đây không phải GAN cơ bản; cách học representation phụ thuộc objective joint distribution.

### 13.3. Adversarial autoencoder

Adversarial Autoencoder dùng autoencoder reconstruction và discriminator để khớp aggregate posterior với prior. Cách này regularize latent distribution theo adversarial loss thay vì KL divergence từng mẫu như VAE chuẩn.

### 13.4. Khi nào nên dùng mô hình lai?

Mô hình lai hữu ích khi cần cả reconstruction/encoding và perceptual sample quality. Nhưng nhiều loss terms làm tăng độ khó tuning, diễn giải và so sánh. Nên bắt đầu từ baseline rõ ràng, sau đó thêm một thành phần mỗi lần để đo đóng góp.

## 14. Chọn GAN hay VAE theo mục tiêu

| Nhu cầu | Hướng cân nhắc | Lý do |
| --- | --- | --- |
| Unconditional image synthesis với ưu tiên sharpness | GAN | Adversarial objective thường tạo texture sắc nét |
| Encode từng input thành latent posterior | VAE | Encoder inference có sẵn |
| Reconstruction và uncertainty trong latent | VAE | Posterior \(q(z\mid x)\) cung cấp mean/variance |
| Sample quality + reconstruction | VAE-GAN hoặc mô hình lai | Kết hợp hai tín hiệu |
| Discriminator features cho downstream | GAN với feature evaluation | Có thể dùng intermediate discriminator features |
| Likelihood/NLL hoặc probabilistic modeling | VAE | Decoder có likelihood tractable hoặc bound |
| Mode coverage quan trọng | Đánh giá cả hai bằng recall/coverage | FID/precision đơn lẻ không đủ |

Chọn theo mục tiêu vận hành, dữ liệu, latency, khả năng encode input và metric cần tối ưu. Không nên chọn chỉ vì một họ mô hình nổi tiếng có ảnh minh họa đẹp.

## 15. Bài tập tự kiểm tra

Các con số dưới đây là tình huống luyện tập, không phải kết quả benchmark.

### Bài 1 — Objective

Nêu thành phần generator và discriminator trong GAN. VAE tối đa hóa objective nào và vì sao cần encoder?

### Bài 2 — Khả năng encode

Một ứng dụng cần ánh xạ mỗi ảnh khách hàng tải lên thành latent vector để tìm kiếm ảnh tương tự. GAN cơ bản có cung cấp encoder không? Nêu hai cách để tạo inference path.

### Bài 3 — Fidelity và coverage

Mô hình A có precision cao nhưng recall thấp; mô hình B có precision thấp hơn nhưng recall cao hơn. Diễn giải trade-off và nêu một metric bổ sung cần báo cáo.

### Bài 4 — FID

FID so sánh hai phân phối feature dựa trên mean và covariance như thế nào? Nêu ba điều kiện cần giữ nhất quán khi so sánh FID.

### Bài 5 — Mode collapse và posterior collapse

Phân biệt mode collapse của GAN với posterior collapse của VAE. Nêu một diagnostic phù hợp cho mỗi hiện tượng.

### Bài 6 — Reconstruction

VAE tạo ảnh mờ nhưng MSE thấp hơn GAN sau latent inversion. Có thể kết luận VAE sinh ảnh tốt hơn không? Giải thích.

### Bài 7 — Likelihood

Vì sao không thể so NLL của VAE trực tiếp với GAN cơ bản? VAE thường báo loại đại lượng nào khi marginal likelihood không tính chính xác?

### Bài 8 — Thiết kế thực nghiệm

Bạn cần so sánh GAN và VAE trên cùng tập ảnh. Đề xuất protocol để đánh giá sample quality, diversity/coverage và representation quality mà không dùng test set để tune.

### Đáp án và hướng tự đối chiếu

**Bài 1.** GAN có generator tạo mẫu từ latent prior và discriminator phân biệt real/fake; hai mạng tối ưu đối kháng. VAE tối đa hóa ELBO, gồm expected log-likelihood trừ KL posterior-prior. Encoder xấp xỉ \(q(z\mid x)\), cho phép suy luận latent từ input.

**Bài 2.** GAN cơ bản không có encoder. Có thể tối ưu latent inversion cho từng ảnh hoặc huấn luyện encoder riêng; cũng có thể dùng BiGAN/ALI để học inference path cùng generator.

**Bài 3.** A có thể tạo mẫu gần manifold thật (fidelity cao) nhưng bỏ sót nhiều mode (coverage thấp). B bao phủ rộng hơn nhưng có thể tạo mẫu kém chất lượng hơn. Báo cả precision/recall, density/coverage hoặc FID cùng human evaluation.

**Bài 4.** FID tính khoảng cách Fréchet giữa Gaussian approximations của feature distributions, dùng mean vector và covariance matrix. Giữ nhất quán feature extractor, preprocessing/resolution và số lượng mẫu; đồng thời dùng cùng real split và implementation.

**Bài 5.** Mode collapse: generator chỉ tạo một phần mode của dữ liệu; diagnostic là precision/recall, coverage và nearest-neighbor diversity. Posterior collapse: \(q(z\mid x)\) gần prior cho nhiều input; diagnostic là KL per-dimension, active units hoặc latent ablation.

**Bài 6.** Không. MSE thấp đo pixel error, còn độ sắc nét và perceptual fidelity là khía cạnh khác. Cần đánh giá FID/precision-recall, diversity/coverage và human/perceptual metrics; đồng thời mô tả latent inversion protocol của GAN.

**Bài 7.** GAN cơ bản không có normalized likelihood tractable nên không có NLL trực tiếp cùng định nghĩa với VAE. VAE có thể báo ELBO (negative ELBO như bound trên NLL) hoặc importance-weighted bound như IWAE, kèm số importance samples và estimator.

**Bài 8.** Dùng cùng dataset split, preprocessing/resolution và nhiều seeds. Chọn checkpoint bằng validation metrics; test chỉ đánh giá sau khi khóa cấu hình. Unconditional sample quality: cùng số mẫu và feature extractor cho FID; diversity/coverage: precision-recall hoặc density-coverage; representation: linear probe/k-NN/retrieval với embeddings được định nghĩa rõ. Báo compute, sampling budget, latent inversion/encoder protocol, mean và độ phân tán qua seeds.

## 16. Checklist trước khi kết luận GAN hay VAE tốt hơn

### Mục tiêu và mô hình

- [ ] Xác định rõ unconditional hay conditional generation.
- [ ] Ghi objective GAN hoặc ELBO/likelihood VAE.
- [ ] Nêu kiến trúc encoder, decoder, generator và discriminator.
- [ ] Ghi prior, latent dimension và cách lấy mẫu.
- [ ] Nếu GAN có encoder/inversion, mô tả cách tạo inference path.

### Chất lượng mẫu sinh

- [ ] Đánh giá fidelity và diversity riêng.
- [ ] Báo FID với cùng feature extractor, preprocessing và sample count.
- [ ] Không dùng IS hoặc FID đơn lẻ để kết luận.
- [ ] Đánh giá precision/recall hoặc density/coverage khi cần mode coverage.
- [ ] Kiểm tra nearest neighbors, duplicate samples và human evaluation.
- [ ] Dùng metric phù hợp modality thay vì áp dụng FID cho mọi dữ liệu.

### Representation và inference

- [ ] Định nghĩa embedding lấy từ encoder, latent mean hay discriminator features.
- [ ] Đánh giá linear probe, k-NN, retrieval hoặc downstream utility.
- [ ] Kiểm tra latent traversal/interpolation nhưng không suy ra disentanglement chỉ từ hình ảnh.
- [ ] So sánh reconstruction với protocol encoder/inversion được công bố.
- [ ] Theo dõi mode collapse ở GAN và posterior collapse ở VAE.

### Thực nghiệm công bằng

- [ ] Dùng cùng split, preprocessing và evaluation sample budget.
- [ ] Chọn checkpoint bằng validation, không tune trên test.
- [ ] Báo nhiều seeds và độ phân tán.
- [ ] Báo GPU hours, parameter count, memory và sampling latency.
- [ ] Không so NLL GAN/VAE nếu đại lượng không cùng định nghĩa.
- [ ] Ghi rõ objective variants và mọi loss weights.

**Ghi nhớ:** GAN học phân phối dữ liệu qua trò chơi generator-discriminator; VAE học latent-variable model bằng ELBO và có encoder posterior cho từng input. GAN cơ bản thường có thể tạo mẫu sắc nét nhưng dễ gặp mode collapse và không có inference encoder sẵn. VAE cung cấp latent posterior, reconstruction và likelihood/bound nhưng có thể posterior collapse hoặc tạo mẫu mờ tùy decoder likelihood. So sánh đáng tin cậy phải đánh giá riêng fidelity, diversity/coverage, representation và inference; kết hợp FID với precision/recall, density/coverage, likelihood hoặc reconstruction metrics phù hợp, cùng downstream tasks và protocol kiểm soát compute.
