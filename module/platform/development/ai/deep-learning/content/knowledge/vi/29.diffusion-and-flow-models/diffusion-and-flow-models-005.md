# Điều kiện hóa theo nhãn, văn bản hoặc dữ liệu đầu vào khác

Mô hình khuếch tán (diffusion model) có thể tạo dữ liệu mới bằng cách học quá trình đảo ngược việc thêm nhiễu dần dần vào dữ liệu thật. Nếu chỉ học phân phối \(p_\theta(x)\), mô hình tạo mẫu theo phân phối chung mà không nhất thiết đáp ứng một yêu cầu cụ thể. Trong nhiều ứng dụng, ta muốn kiểm soát nội dung sinh ra: tạo ảnh thuộc một lớp nhất định, tạo hình theo mô tả văn bản, chuyển ảnh phác thảo thành ảnh hoàn chỉnh, tô vùng bị khuyết hoặc tạo ảnh theo bản đồ độ sâu.

**Conditional diffusion** mở rộng mô hình bằng một điều kiện \(c\), để học phân phối:

\[
p_\theta(x\mid c).
\]

Điều kiện có thể là nhãn lớp, embedding văn bản, ảnh đầu vào, segmentation map, pose, depth map, mask hoặc kết hợp nhiều nguồn. Trong quá trình khử nhiễu, mạng nhận cả trạng thái nhiễu \(x_t\), timestep \(t\) và biểu diễn điều kiện \(c\), sau đó dự đoán nhiễu hoặc một đại lượng tương đương để hướng mẫu về dữ liệu phù hợp với điều kiện.

Điều kiện hóa là nền tảng của text-to-image, class-conditional generation, image-to-image, inpainting và các hệ thống điều khiển sinh ảnh. Hiệu quả phụ thuộc chất lượng cặp dữ liệu, cách đưa điều kiện vào mạng, chiến lược guidance và cách đánh giá mức độ tuân thủ điều kiện. Mô hình tạo ảnh đẹp nhưng bỏ qua prompt hoặc làm sai cấu trúc điều kiện vẫn là mô hình conditional kém.

Bài học thuộc chương **Mô hình khuếch tán** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này tập trung vào nguyên lý điều kiện hóa trong diffusion, các dạng condition, guidance, triển khai và đánh giá.

Sau bài học, người học có thể:

1. Phân biệt unconditional diffusion và conditional diffusion.
2. Diễn giải forward process và reverse denoising có điều kiện.
3. Đưa class labels, text embeddings và spatial inputs vào U-Net/denoiser.
4. Giải thích classifier guidance và classifier-free guidance (CFG).
5. Xây dựng training objective với condition dropout.
6. Chọn cách điều kiện hóa cho text-to-image, image-to-image, inpainting và control.
7. Đánh giá đồng thời chất lượng mẫu, độ đa dạng và conditional fidelity.

## 1. Unconditional và conditional generation

Unconditional diffusion học phân phối dữ liệu:

\[
p_\theta(x).
\]

Khi lấy mẫu, chỉ cần khởi tạo nhiễu \(x_T\) và chạy reverse process. Kết quả có thể thuộc nhiều kiểu nội dung trong tập huấn luyện.

Conditional diffusion nhận thêm điều kiện \(c\):

\[
p_\theta(x\mid c).
\]

Ví dụ:

| Điều kiện \(c\) | Mục tiêu sinh |
|---|---|
| Nhãn `dog` | Ảnh thuộc lớp chó |
| Prompt “a red bicycle on a bridge” | Ảnh phù hợp mô tả |
| Segmentation map | Ảnh tuân theo bố cục vùng semantic |
| Depth map | Ảnh giữ cấu trúc chiều sâu |
| Pose skeleton | Ảnh người có tư thế chỉ định |
| Ảnh độ phân giải thấp | Phiên bản độ phân giải cao |
| Ảnh + mask | Hoàn thiện vùng được che |
| Audio/text embedding | Nội dung hình ảnh/video phù hợp điều kiện đa phương thức |

Điều kiện không bảo đảm mô hình sẽ tuân thủ tuyệt đối. Mức độ tuân thủ phải được học từ dữ liệu và có thể điều chỉnh thêm khi inference bằng guidance.

## 2. Ký hiệu và bài toán conditional diffusion

Gọi:

- \(x_0\): dữ liệu sạch, ví dụ ảnh thật.
- \(x_t\): dữ liệu sau khi thêm nhiễu ở timestep \(t\).
- \(c\): điều kiện.
- \(\epsilon\sim\mathcal N(0,I)\): Gaussian noise.
- \(\theta\): tham số denoising network.

Forward process thường không phụ thuộc condition:

\[
q(x_t\mid x_0)=
\mathcal N\left(
\sqrt{\bar\alpha_t}x_0,
(1-\bar\alpha_t)I
\right).
\]

Reverse model được điều kiện hóa:

\[
p_\theta(x_{t-1}\mid x_t,c).
\]

Mục tiêu là lấy mẫu \(x_0\) có phân phối phù hợp với condition \(c\). Trong DDPM noise-prediction parameterization, mạng dự đoán:

\[
\epsilon_\theta(x_t,t,c).
\]

Điều kiện được đưa vào mạng ở mọi bước khử nhiễu, hoặc thông qua các representation/skip paths tương ứng với kiến trúc.

## 3. Forward diffusion: thêm nhiễu vào dữ liệu

Với lịch variance \(\beta_t\), đặt:

\[
\alpha_t=1-\beta_t,\qquad
\bar\alpha_t=\prod_{s=1}^{t}\alpha_s.
\]

Ta có thể lấy trực tiếp \(x_t\) từ \(x_0\):

\[
x_t=
\sqrt{\bar\alpha_t}x_0+
\sqrt{1-\bar\alpha_t}\epsilon,
\qquad \epsilon\sim\mathcal N(0,I).
\]

Điều kiện \(c\) thường không bị nhiễu cùng ảnh trong baseline conditional DDPM. Nó được giữ lại như context để denoiser biết mẫu đang được yêu cầu tạo ra là gì.

Ví dụ class-conditional:

- \(x_0\): ảnh một chiếc xe đạp.
- \(c\): nhãn `bicycle`.
- \(x_t\): ảnh xe đạp đã bị thêm nhiễu.
- Denoiser nhận \(x_t,t,c\) để ước lượng nhiễu.

Ví dụ text-conditional:

- \(x_0\): ảnh khớp caption.
- \(c\): token embeddings của caption.
- Denoiser dùng cross-attention để liên kết vùng ảnh với từ/cụm từ.

## 4. Conditional reverse process

Trong DDPM, một dạng reverse transition:

\[
p_\theta(x_{t-1}\mid x_t,c)
=\mathcal N(
\mu_\theta(x_t,t,c),
\Sigma_\theta(x_t,t,c)
).
\]

Với fixed variance và noise prediction, mean có thể được tính từ dự đoán \(\epsilon_\theta\):

\[
\mu_\theta(x_t,t,c)=
\frac{1}{\sqrt{\alpha_t}}
\left(
x_t-
\frac{\beta_t}{\sqrt{1-\bar\alpha_t}}
\epsilon_\theta(x_t,t,c)
\right).
\]

Điều kiện \(c\) tác động qua \(\epsilon_\theta\) (và có thể qua variance nếu mô hình học variance). Khi lặp từ \(T\) về 0, mỗi bước denoising tiếp tục sử dụng cùng điều kiện.

### 4.1. Dự đoán epsilon, x0 hay velocity

Các mô hình diffusion có thể dự đoán các target khác nhau:

- \(\epsilon\)-prediction: dự đoán noise đã thêm.
- \(x_0\)-prediction: dự đoán dữ liệu sạch.
- \(v\)-prediction: dự đoán velocity parameterization kết hợp tín hiệu và noise.

Scheduler cần biết prediction type để chuyển output thành đại lượng dùng cho reverse step. Không thể đổi prediction head từ epsilon sang v mà giữ nguyên scheduler config.

## 5. Conditional denoising objective

Noise-prediction loss cơ bản:

\[
\mathcal L_{\mathrm{cond}}=
\mathbb E_{x_0,c,t,\epsilon}
\left[
\left\|
\epsilon-
\epsilon_\theta(x_t,t,c)
\right\|_2^2
\right],
\]

với:

\[
x_t=\sqrt{\bar\alpha_t}x_0+
\sqrt{1-\bar\alpha_t}\epsilon.
\]

So với unconditional objective, thay đổi cốt lõi là denoiser nhận condition \(c\). Dữ liệu train cần có cặp \((x_0,c)\) đúng ngữ nghĩa; nếu caption hoặc label không khớp ảnh, mô hình học một conditional distribution nhiễu.

### 5.1. Điều kiện hóa không phải nhãn đích của classifier

Trong class-conditional diffusion, class label được đưa vào denoiser như context. Mạng không nhất thiết là classifier dự đoán class từ ảnh nhiễu; nhiệm vụ chính vẫn là denoising. Classifier guidance là một kỹ thuật riêng, dùng một classifier phụ để điều chỉnh sampling.

## 6. Sơ đồ tổng quát

~~~mermaid
flowchart LR
    A["Clean sample x0"] --> B["Forward noise q(xt | x0)"]
    C["Condition c"] --> D["Condition encoder"]
    B --> E["Denoiser: xt, t, condition"]
    D --> E
    E --> F["Predicted noise / v / x0"]
    F --> G["Conditional reverse sampler"]
    G --> H["Generated sample x0-hat"]
~~~

Condition encoder có thể là embedding lookup, text encoder, CNN, vision encoder hoặc một nhánh mạng chuyên xử lý dữ liệu điều khiển. Denoiser thường là U-Net hoặc Transformer-based diffusion backbone.

## 7. Các cách đưa condition vào denoiser

Không có một cơ chế duy nhất cho mọi condition. Các cách phổ biến:

1. Embedding cộng vào timestep embedding.
2. Concatenate condition map với noisy input.
3. FiLM/adaptive normalization điều chỉnh activation.
4. Cross-attention cho token sequence hoặc spatial context.
5. Adapter/ControlNet cho nhánh điều khiển riêng.

Lựa chọn phụ thuộc condition là scalar/category, vector, sequence hay spatial tensor.

### 7.1. Embedding cộng vào timestep

Với class label \(y\), embedding:

\[
e_y=\operatorname{Embed}(y).
\]

Timestep embedding \(e_t\) được kết hợp:

\[
e=e_t+e_y
\]

hoặc qua MLP:

\[
e=\operatorname{MLP}([e_t;e_y]).
\]

Embedding này điều chỉnh residual blocks của U-Net. Cách này gọn khi condition là một nhãn hoặc vector toàn cục.

### 7.2. Concatenation

Với spatial condition \(c\) có kích thước tương thích với \(x_t\), có thể nối theo channel:

\[
\tilde x_t=\operatorname{Concat}(x_t,c).
\]

Ví dụ: noisy RGB image có 3 channels và mask có 1 channel, đầu vào denoiser có 4 channels. Nếu condition có độ phân giải khác, cần resize/encode phù hợp; không nên resize label maps bằng bilinear nếu cần giữ class IDs, hãy dùng nearest-neighbor.

### 7.3. FiLM và adaptive normalization

Feature map \(h\) được điều chỉnh bằng scale/shift do condition sinh ra:

\[
\operatorname{FiLM}(h,c)=
\gamma(c)\odot h+\beta(c).
\]

Adaptive GroupNorm/LayerNorm thường dùng condition embedding để sinh scale và shift. Cách này đưa condition vào nhiều tầng mà không cần nối toàn bộ spatial map.

### 7.4. Cross-attention

Với image features làm queries và condition tokens làm keys/values:

\[
\operatorname{CrossAttn}(Q,K,V)=
\operatorname{softmax}
\left(\frac{QK^\top}{\sqrt{d_k}}\right)V.
\]

Ví dụ text-to-image:

- \(Q\): spatial features của U-Net.
- \(K,V\): token embeddings của prompt.
- Output: image features đã được điều chỉnh theo nội dung văn bản.

Cross-attention cho phép mỗi vùng ảnh truy cập các token liên quan, phù hợp condition có nhiều thành phần ngữ nghĩa.

## 8. Điều kiện hóa theo nhãn (class-conditional)

Class-conditional diffusion nhận nhãn \(y\) từ tập \(1,\ldots,C\). Nhãn được biến thành embedding:

\[
e_y=E[y].
\]

Embedding có thể được cộng vào timestep embedding hoặc dùng trong adaptive normalization. Denoiser:

\[
\epsilon_\theta(x_t,t,y).
\]

Ví dụ dataset ảnh có 10 lớp. Mỗi batch gồm ảnh `x0` và integer labels `y`; khi tạo noisy image, giữ nguyên label tương ứng.

### 8.1. Nhãn đơn và multi-label

- Single-label: mỗi ảnh có đúng một class ID.
- Multi-label: mỗi ảnh có nhiều tags, có thể dùng multi-hot vector hoặc pooled label embeddings.
- Hierarchical labels: class có quan hệ cha/con, có thể encode cả cấp cụ thể và cấp tổng quát.

Nếu label có nhiều tags, cần xác định thứ tự/semantics và cách xử lý khi thiếu nhãn. Multi-label không nên ép thành một class ID duy nhất.

### 8.2. Label dropout

Để hỗ trợ classifier-free guidance, có thể ngẫu nhiên thay class condition bằng null/unconditional token trong training. Khi dropout, ảnh vẫn giữ nguyên target \(x_0\); chỉ condition bị thay. Tỷ lệ dropout là hyperparameter và cần đủ ví dụ conditional lẫn unconditional.

## 9. Điều kiện hóa theo văn bản (text-conditional)

Text-to-image diffusion thường dùng text encoder để chuyển prompt thành token embeddings:

\[
C=E_{\mathrm{text}}(p)
\in\mathbb R^{L\times d_c},
\]

trong đó \(p\) là prompt, \(L\) là số token sau tokenization và \(d_c\) là chiều embedding. U-Net/denoiser dùng cross-attention tới \(C\).

### 9.1. Tokenization và text encoder

Pipeline thường gồm:

1. Chuẩn hóa prompt theo tokenizer.
2. Tokenize và thêm special tokens.
3. Cắt/pad tới context length.
4. Chạy text encoder.
5. Đưa token embeddings và attention mask vào denoiser.

Tokenizer và text encoder phải tương thích với checkpoint diffusion. Không thể thay tokenizer bằng một tokenizer khác mà không kiểm tra/huấn luyện lại embedding space.

### 9.2. Frozen hay fine-tuned text encoder?

- Frozen text encoder: giữ representation pretrained ổn định, giảm compute và nguy cơ overfit.
- Fine-tuned text encoder: có thể thích nghi domain-specific vocabulary, nhưng cần dữ liệu đủ và learning rate nhỏ.
- Adapter/LoRA: thích nghi một phần với chi phí tham số thấp hơn.

Nếu text encoder thay đổi, item/prompt embeddings hoặc cached text representations có thể không còn tương thích; cần version hóa cùng model.

### 9.3. Chất lượng caption

Caption phải mô tả đúng nội dung ảnh. Dữ liệu web có thể chứa caption ngắn, SEO text, watermark text hoặc nội dung không liên quan. Cần lọc:

- Caption rỗng hoặc quá chung chung.
- Cặp ảnh-caption sai.
- Duplicate ảnh và caption.
- Text chứa thông tin không nên dùng hoặc không phù hợp mục tiêu.
- Ngôn ngữ/độ dài ngoài khả năng text encoder.

Caption càng chi tiết chưa chắc càng tốt nếu chi tiết không có trong ảnh. Có thể dùng nhiều caption cho một ảnh nhưng cần kiểm soát tính nhất quán.

### 9.4. Prompt composition

Prompt có thể mô tả:

- Subject: đối tượng chính.
- Attributes: màu sắc, chất liệu, kích thước.
- Action/pose: hành động hoặc tư thế.
- Scene: bối cảnh.
- Composition/camera: góc nhìn, bố cục.
- Style/medium: phong cách hoặc chất liệu hình ảnh.

Mô hình không bảo đảm thực hiện chính xác mọi quan hệ ngữ pháp. Các quan hệ đếm số lượng, vị trí trái/phải và nhiều đối tượng tương tác thường khó hơn mô tả chủ thể đơn.

## 10. Điều kiện hóa bằng dữ liệu đầu vào không phải văn bản

Các điều kiện khác nhau đòi hỏi kiến trúc khác nhau:

| Condition | Dạng dữ liệu | Cơ chế thường dùng |
|---|---|---|
| Class ID | Scalar/category | Embedding + timestep embedding |
| Segmentation | Spatial class map | Concatenate, encoder nhánh riêng, ControlNet |
| Depth | Spatial continuous map | Concatenate, ControlNet |
| Edge/sketch | Spatial map | ControlNet hoặc adapter |
| Pose/keypoints | Coordinates/heatmaps | Pose encoder, spatial control |
| Low-resolution image | Image tensor | Image encoder/concat/cross-attention |
| Reference image | Image features | Image encoder, cross-attention, adapter |
| Mask | Binary/soft spatial map | Concatenate hoặc inpainting-specific input |
| Audio/video context | Sequence/features | Temporal encoder và cross-attention |

Condition phải được đồng bộ với target: segmentation/depth/pose map cần cùng geometry; audio/text phải cùng sample hoặc clip; timestamp cần cùng timebase.

## 11. Spatial conditioning và ControlNet

Với spatial condition \(c\), chẳng hạn edge map hoặc depth map, mô hình cần giữ quan hệ vị trí giữa condition và ảnh sinh ra. Một hướng là nối condition vào input; một hướng khác dùng encoder riêng và đưa feature vào nhiều tầng U-Net.

**ControlNet** là một kiến trúc điều khiển phổ biến: nhánh mạng nhận condition map và tạo residual features để điều chỉnh backbone diffusion. Các nhánh zero-convolution thường được khởi tạo gần zero nhằm giữ backbone ban đầu ổn định khi bắt đầu fine-tuning.

### 11.1. Control strength

Trong inference, residual control có thể được nhân với hệ số:

\[
h'=h+\lambda_{\mathrm{control}}r(c).
\]

\(\lambda_{\mathrm{control}}\) lớn tăng mức tuân thủ điều kiện nhưng có thể làm ảnh kém tự nhiên hoặc giảm đa dạng. Đây là tham số riêng với classifier-free guidance scale.

### 11.2. Alignment condition-target

Ví dụ edge-conditioned generation:

- Edge map phải được tạo từ cùng ảnh target hoặc một nguồn có geometry tương ứng.
- Resize/crop/flip augmentation phải áp dụng nhất quán lên ảnh và edge map.
- Nếu ảnh bị crop mà condition không crop tương tự, cặp train sai alignment.

Với segmentation, dùng interpolation giữ class IDs; với depth liên tục, dùng interpolation phù hợp và giữ mask cho vùng depth thiếu.

## 12. Image-to-image diffusion

Image-to-image nhận ảnh nguồn \(x_{\mathrm{src}}\) làm điều kiện và tạo ảnh đích \(x_{\mathrm{tgt}}\):

\[
p_\theta(x_{\mathrm{tgt}}\mid x_{\mathrm{src}}).
\]

Ứng dụng:

- Sketch-to-image.
- Low-resolution-to-high-resolution.
- Day-to-night translation.
- Style transfer có kiểm soát.
- Khôi phục ảnh bị suy giảm.

Một cách phổ biến là encode ảnh nguồn vào latent, thêm noise theo mức strength, rồi denoise có điều kiện từ ảnh nguồn. `strength` càng cao thường thêm nhiều noise và cho phép thay đổi lớn hơn; strength thấp giữ ảnh nguồn nhiều hơn.

Image-to-image không nhất thiết dùng chung cơ chế với text-to-image. Có thể condition bằng concat, cross-attention hoặc encoder riêng.

## 13. Inpainting và mask conditioning

Inpainting khôi phục vùng bị che trong ảnh. Input thường gồm:

- Noisy image/latent.
- Mask \(m\), trong đó 1 chỉ vùng cần sinh (quy ước phải xác nhận).
- Ảnh gốc đã giữ lại ở vùng không bị mask.

Một cách ghép điều kiện:

\[
c=\operatorname{Concat}(x_{\mathrm{known}},m).
\]

Mô hình học tái tạo vùng thiếu trong khi giữ vùng đã biết nhất quán.

### 13.1. Mask convention

Một số pipeline quy ước mask trắng là vùng cần inpaint; một số công cụ có thể dùng quy ước ngược. Phải kiểm tra convention của dataset/API. Nếu đảo mask, mô hình sẽ sửa vùng cần giữ và bỏ qua vùng cần sửa.

### 13.2. Boundary consistency

Ảnh inpaint cần mạch lạc ở biên vùng mask: màu sắc, ánh sáng, texture và hình học. Có thể đánh giá cả vùng được sinh lẫn vùng xung quanh biên. Chỉ tính pixel loss bên trong mask có thể bỏ qua artifact tại boundary.

## 14. Super-resolution có điều kiện

Super-resolution tạo ảnh độ phân giải cao \(x_{\mathrm{HR}}\) từ ảnh thấp \(x_{\mathrm{LR}}\):

\[
p_\theta(x_{\mathrm{HR}}\mid x_{\mathrm{LR}}).
\]

Condition có thể là ảnh LR đã upscale lên kích thước target, latent representation hoặc multi-scale features. Mô hình cần học chi tiết tần số cao phù hợp với nội dung.

Trong super-resolution generative, nhiều ảnh HR khác nhau có thể phù hợp với cùng một ảnh LR. Vì vậy, PSNR/SSIM cao không luôn đồng nghĩa ảnh nhìn tự nhiên nhất; cần kết hợp perceptual metrics và đánh giá người dùng.

## 15. Classifier guidance

Classifier guidance dùng một classifier phụ \(p_\phi(c\mid x_t,t)\) được huấn luyện trên ảnh ở các mức nhiễu khác nhau. Theo Bayes:

\[
\nabla_{x_t}\log p(x_t\mid c)
=\nabla_{x_t}\log p(x_t)
+\nabla_{x_t}\log p(c\mid x_t).
\]

Vì vậy, score của unconditional diffusion được điều chỉnh bằng gradient của log-probability condition:

\[
s_{\mathrm{guided}}(x_t,t,c)=
s_\theta(x_t,t)+
\lambda\nabla_{x_t}\log p_\phi(c\mid x_t,t).
\]

Trong epsilon parameterization của DDPM, với score convention \(s=-\epsilon/\sqrt{1-\bar\alpha_t}\), có thể viết:

\[
\epsilon_{\mathrm{guided}}=
\epsilon_\theta-
\lambda\sqrt{1-\bar\alpha_t}
\nabla_{x_t}\log p_\phi(c\mid x_t,t).
\]

Classifier cần dự đoán condition từ noisy samples ở các timestep phù hợp; classifier chỉ train trên ảnh sạch không đủ để cung cấp gradient đúng cho mọi noise levels.

### 15.1. Ưu và nhược điểm

Ưu điểm:

- Có thể điều chỉnh độ mạnh guidance khi sampling.
- Có diễn giải theo gradient log-likelihood của condition.

Hạn chế:

- Cần huấn luyện và lưu classifier phụ.
- Phải backprop gradient qua classifier tại mỗi sampling step.
- Classifier có thể bị adversarial gradients hoặc out-of-distribution behavior ở noise levels cao.
- Tốn compute và có thể làm giảm diversity khi guidance quá mạnh.

## 16. Classifier-free guidance (CFG)

Classifier-free guidance không cần classifier phụ. Thay vào đó, cùng một denoiser được huấn luyện cả với condition và với condition bị bỏ:

\[
\epsilon_{\mathrm{cond}}=
\epsilon_\theta(x_t,t,c),
\]

\[
\epsilon_{\mathrm{uncond}}=
\epsilon_\theta(x_t,t,\varnothing).
\]

Khi inference, kết hợp:

\[
\epsilon_{\mathrm{CFG}}=
\epsilon_{\mathrm{uncond}}+
w(\epsilon_{\mathrm{cond}}-\epsilon_{\mathrm{uncond}}).
\]

Với \(w=0\), output là unconditional prediction; \(w=1\), output là conditional prediction; \(w>1\), điều kiện được nhấn mạnh hơn conditional prediction gốc theo công thức này.

Một số thư viện gọi tham số là `guidance_scale` và có convention/offset khác. Cần đọc công thức thực tế của pipeline thay vì suy luận chỉ từ tên tham số.

### 16.1. Vì sao CFG tăng conditional fidelity?

Hiệu số:

\[
\epsilon_{\mathrm{cond}}-\epsilon_{\mathrm{uncond}}
\]

ước lượng phần thay đổi trong denoising prediction khi có condition. Nhân hiệu số với \(w\) rồi cộng vào unconditional prediction làm reverse trajectory chịu ảnh hưởng mạnh hơn từ điều kiện.

### 16.2. Trade-off của guidance scale

Guidance scale quá thấp:

- Mẫu có thể đẹp nhưng prompt/class không rõ.
- Spatial condition có thể không được tuân thủ đủ.

Guidance scale quá cao:

- Giảm đa dạng giữa các samples.
- Màu sắc/texture có thể bão hòa hoặc artifact.
- Bố cục có thể cứng, thiếu tự nhiên.
- Có thể làm sai một số chi tiết dù tổng thể prompt alignment tăng.

Nên sweep một dải scale trên validation prompts/conditions, dùng cùng seed khi so sánh và báo cả fidelity lẫn diversity.

## 17. Huấn luyện CFG bằng condition dropout

Với xác suất \(p_{\mathrm{drop}}\), thay condition thật bằng null condition:

\[
\tilde c=
\begin{cases}
\varnothing,&\text{với xác suất }p_{\mathrm{drop}},\\
c,&\text{ngược lại}.
\end{cases}
\]

Loss:

\[
\mathcal L=
\mathbb E
\left[
\|\epsilon-\epsilon_\theta(x_t,t,\tilde c)\|_2^2
\right].
\]

Mô hình học dự đoán noise trong cả hai trường hợp. Khi inference, chạy denoiser với condition và null condition để tính CFG.

### 17.1. Chọn null condition

- Class condition: reserved `null_class_id` hoặc embedding riêng.
- Text condition: empty prompt hoặc learned null embedding, theo tokenizer/checkpoint.
- Spatial condition: có thể dùng zero map, learned null map hoặc dropout từng condition branch.

Không dùng một token ID hợp lệ ngẫu nhiên làm null condition. Cần thống nhất cách biểu diễn null trong training và inference.

### 17.2. Dropout theo từng modality

Với multi-condition model, có thể dropout riêng từng nguồn:

- Text condition.
- Depth/pose/edge condition.
- Reference image condition.

Điều này cho phép mô hình học cách hoạt động khi thiếu một modality. Tuy nhiên, nếu dropout tổ hợp condition không hợp lý, model có thể hiếm khi thấy đúng cấu hình inference. Cần thiết kế phân phối dropout theo use cases thực tế.

## 18. Pseudocode training step cho conditional DDPM

Đoạn mã dưới đây minh họa noise-prediction training. `denoiser` nhận noisy input, timestep và condition embedding; `scheduler` cung cấp `add_noise`. Cấu trúc condition encoder phụ thuộc modality.

~~~python
import torch
import torch.nn.functional as F

def conditional_ddpm_train_step(
    denoiser,
    scheduler,
    clean_images,
    condition_embeddings,
    optimizer,
    null_condition,
    condition_drop_prob=0.1,
):
    batch_size = clean_images.size(0)
    device = clean_images.device

    timesteps = torch.randint(
        0,
        scheduler.config.num_train_timesteps,
        (batch_size,),
        device=device,
        dtype=torch.long,
    )
    noise = torch.randn_like(clean_images)
    noisy_images = scheduler.add_noise(
        clean_images, noise, timesteps
    )

    drop_mask = (
        torch.rand(batch_size, device=device)
        < condition_drop_prob
    )
    condition = condition_embeddings.clone()
    null_condition = null_condition.to(
        device=device, dtype=condition.dtype
    )
    condition[drop_mask] = null_condition

    prediction = denoiser(
        noisy_images,
        timesteps,
        encoder_hidden_states=condition,
    ).sample
    loss = F.mse_loss(prediction.float(), noise.float())

    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    optimizer.step()
    return loss.detach()
~~~

Đây là pseudocode cho text-like condition embeddings có shape `[B, L, D]`; `null_condition` có shape `[L, D]` và được broadcast cho các hàng bị dropout. Với class labels, null condition thường là reserved class embedding; với spatial conditions, cần dropout/mask condition map và truyền đúng tensor shape. Một số denoiser API trả tensor trực tiếp thay vì object có `.sample`.

### 18.1. Prediction type phải khớp scheduler

Ví dụ trên giả định `scheduler` và `denoiser` dùng epsilon prediction. Nếu checkpoint dùng `v_prediction` hoặc sample/\(x_0\) prediction, target loss phải được tạo theo đúng prediction type:

- Epsilon: target là noise \(\epsilon\).
- Velocity: target là \(v_t\) theo scheduler convention.
- Sample: target là \(x_0\).

Không chỉ đổi tên output variable; phải đồng bộ scheduler config, training target và inference step.

### 18.2. Loss weighting theo timestep

MSE đơn giản cho mỗi timestep có thể không cân bằng các noise levels theo mục tiêu downstream. Một số phương pháp dùng timestep-dependent weighting:

\[
\mathcal L=
\mathbb E[w(t)\|\epsilon-\epsilon_\theta\|_2^2].
\]

Chọn \(w(t)\) ảnh hưởng phân bổ gradient giữa noise levels. Cần theo đúng parameterization và objective của thuật toán/checkpoint; không thêm weighting tùy tiện khi fine-tune mô hình pretrained.

## 19. Sampling với CFG

Ở mỗi reverse timestep:

1. Tính conditional prediction.
2. Tính unconditional prediction.
3. Kết hợp theo guidance scale.
4. Đưa prediction vào scheduler để lấy \(x_{t-1}\).

~~~python
import torch

@torch.no_grad()
def predict_cfg(
    denoiser,
    noisy_latents,
    timesteps,
    conditional_embeddings,
    unconditional_embeddings,
    guidance_scale,
):
    cond = denoiser(
        noisy_latents,
        timesteps,
        encoder_hidden_states=conditional_embeddings,
    ).sample
    uncond = denoiser(
        noisy_latents,
        timesteps,
        encoder_hidden_states=unconditional_embeddings,
    ).sample
    return uncond + guidance_scale * (cond - uncond)
~~~

Ví dụ minh họa hai lần forward; có thể concatenate conditional/unconditional batches thành một lần forward để tăng throughput. Trong pipeline thực tế, scheduler cần nhận đúng prediction type và timestep sequence. Latents, condition embeddings và model phải ở device/dtype tương thích.

### 19.1. Guidance scale và negative prompt

Một số text-to-image pipelines dùng negative prompt làm unconditional branch. Khi đó nhánh “unconditional” thực chất được condition bằng nội dung cần tránh, và công thức guidance mang ý nghĩa khác với null/empty condition thuần túy.

Không nên xem negative prompt là bộ lọc an toàn hoặc bảo đảm loại bỏ nội dung. Nó chỉ là một tín hiệu điều kiện trong mô hình sinh.

## 20. Kết hợp nhiều điều kiện

Một request có thể gồm prompt \(c_{\mathrm{text}}\), depth map \(c_{\mathrm{depth}}\) và pose \(c_{\mathrm{pose}}\):

\[
\epsilon_\theta(
x_t,t,
c_{\mathrm{text}},
c_{\mathrm{depth}},
c_{\mathrm{pose}}
).
\]

Các condition có thể được:

- Encode riêng rồi concatenate embeddings.
- Đưa vào các cross-attention blocks khác nhau.
- Kết hợp spatial residuals từ nhiều ControlNets.
- Fusion bằng gated/attention module.

### 20.1. Condition conflicts

Các điều kiện có thể mâu thuẫn: prompt yêu cầu người đứng nhưng pose map biểu diễn người ngồi; text mô tả cảnh ban đêm nhưng reference image là ban ngày. Mô hình không có cách giải quyết đúng nếu không có quy tắc ưu tiên.

Nên kiểm tra condition compatibility, xác định modality nào giữ cấu trúc và modality nào điều khiển semantics/style. Có thể thêm condition priority hoặc scale riêng cho từng nhánh.

### 20.2. Condition dropout theo tổ hợp

Nếu model cần hỗ trợ text-only, depth-only và text+depth, training data phải có đủ các cấu hình này. Dropout độc lập từng modality tạo ra nhiều tổ hợp, nhưng một số tổ hợp có thể rất hiếm hoặc vô nghĩa. Có thể sample condition patterns theo tần suất inference dự kiến.

## 21. Fine-tuning conditional diffusion

Khi có pretrained diffusion backbone, fine-tuning giúp thích nghi với domain hoặc loại condition mới. Các lựa chọn:

- Full fine-tuning U-Net/denoiser.
- Fine-tune condition encoder và một phần denoiser.
- LoRA/adapters ở attention layers.
- ControlNet/branch riêng cho spatial condition.
- Train projection layer để ánh xạ condition embeddings vào không gian backbone.

### 21.1. Freeze và trainable parameters

Freeze backbone có thể giảm compute và hạn chế catastrophic forgetting, nhưng condition mới có thể không được tích hợp đủ nếu các layer cần thích nghi đều bị đóng băng. Cần xác nhận:

- Condition encoder có gradient và được cập nhật khi cần.
- Projection/cross-attention layers được train.
- Frozen modules ở đúng mode (`eval()` nếu cần tắt dropout).
- Optimizer chỉ nhận parameters `requires_grad=True`.

### 21.2. Learning rate

Fine-tuning pretrained denoiser thường dùng learning rate nhỏ hơn train-from-scratch. Có thể dùng learning rate riêng cho condition branch và backbone. Nếu branch mới khởi tạo, nó có thể cần learning rate lớn hơn một chút; phải kiểm tra loss, gradient norms và sample quality trên validation.

### 21.3. LoRA

LoRA thêm cập nhật hạng thấp cho weight:

\[
W'=W+\frac{\alpha}{r}BA,
\]

trong đó \(A\) và \(B\) có rank \(r\) nhỏ. LoRA giảm số tham số trainable, thuận tiện khi fine-tune text attention hoặc domain-specific style. Khi lưu adapter, cần lưu base model identifier/version, tokenizer/text encoder config và LoRA config tương ứng.

## 22. Dữ liệu huấn luyện và pair alignment

Conditional model học từ các cặp:

\[
\mathcal D=\{(x^{(n)},c^{(n)})\}_{n=1}^{N}.
\]

Chất lượng condition-target alignment quan trọng không kém số lượng dữ liệu.

### 22.1. Text-image pairs

- Kiểm tra ảnh và caption thuộc cùng sample.
- Loại duplicate hoặc near-duplicate train/test.
- Kiểm tra caption spam, watermark, OCR noise và nội dung sai.
- Giữ ngôn ngữ nhất quán với tokenizer/text encoder.
- Không đưa metadata tương lai vào caption.

### 22.2. Spatial pairs

Với ảnh và condition map, mọi augmentation hình học phải áp dụng đồng bộ. Crop, flip, resize và rotation trên ảnh nhưng không áp dụng tương ứng lên segmentation/depth/pose sẽ phá alignment.

### 22.3. Labels

Label noise khiến mô hình học class boundaries không rõ. Cần định nghĩa taxonomy, xử lý multi-label/ambiguous examples và kiểm tra phân bố class. Class imbalance có thể khiến conditional model sinh kém ở lớp hiếm; cân nhắc balanced sampling hoặc loss weighting nhưng theo dõi calibration và diversity.

## 23. Augmentation có điều kiện

Augmentation phải giữ đúng quan hệ giữa target và condition:

| Augmentation | Ảnh target | Condition |
|---|---|---|
| Horizontal flip | Flip | Flip segmentation/depth/pose tương ứng |
| Random crop | Crop | Crop cùng vùng và cùng tọa độ |
| Resize | Resize | Resize theo semantics của map |
| Color jitter | Có thể áp dụng | Không áp dụng lên geometry maps |
| Noise | Có thể áp dụng theo objective | Không làm hỏng label/map nếu không chủ đích |
| Text paraphrase | Ảnh giữ nguyên | Chỉ dùng caption vẫn mô tả đúng ảnh |

Segmentation labels nên resize bằng nearest-neighbor; depth/continuous maps có thể dùng bilinear và validity masks; keypoints cần biến đổi tọa độ theo cùng affine transform.

## 24. Đánh giá conditional generation

Đánh giá cần tách ít nhất ba khía cạnh:

1. **Sample quality:** ảnh có tự nhiên, ít artifact không?
2. **Conditional fidelity:** ảnh có đáp ứng condition không?
3. **Diversity:** nhiều seeds có tạo ra các biến thể hợp lệ không?

Một model có thể đạt ảnh đẹp nhưng không tuân thủ prompt; hoặc tuân thủ prompt tốt nhưng tất cả samples gần giống nhau.

### 24.1. FID và Inception Score

FID so sánh phân phối feature của real và generated samples:

\[
\operatorname{FID}=
\|\mu_r-\mu_g\|_2^2+
\operatorname{Tr}
\left(
\Sigma_r+\Sigma_g-
2(\Sigma_r\Sigma_g)^{1/2}
\right).
\]

FID thấp thường được xem là tốt hơn trong cùng protocol/model feature extractor. Tuy nhiên, FID là metric phân phối tổng thể, không trực tiếp đo một prompt cụ thể có được tuân thủ hay không.

Inception Score đo mức độ confident của classifier và diversity của predicted classes. Nó phụ thuộc classifier, có thể không phù hợp domain hoặc không phản ánh semantic fidelity.

### 24.2. Text-image alignment

CLIPScore hoặc cosine similarity giữa image/text embeddings có thể đo mức alignment. Nhưng CLIP-like metrics có bias, có thể bỏ qua chi tiết số lượng/vị trí và không thay thế human evaluation.

### 24.3. Class-conditional fidelity

Có thể đo class accuracy của generated samples bằng classifier độc lập, đồng thời báo per-class metrics. Classifier có thể sai với ảnh ngoài phân phối hoặc bị shortcut; không dùng một classifier duy nhất làm bằng chứng tuyệt đối.

### 24.4. Spatial condition fidelity

Tùy condition:

- Segmentation: mIoU hoặc pixel agreement qua segmentation model.
- Pose: keypoint detection error/PCK.
- Depth: depth consistency/error.
- Edge: edge alignment hoặc boundary metrics.
- Inpainting: error/perceptual quality trong vùng mask và boundary.

Metric phải được tính trên cùng coordinate system và có quy tắc xử lý vùng không hợp lệ.

### 24.5. Image-to-image metrics

PSNR/SSIM đo pixel/structure similarity; LPIPS đo perceptual feature distance. Các metric này hữu ích khi có paired ground truth, nhưng một output generative hợp lý có thể khác pixel so với một target cụ thể.

## 25. Human evaluation

Khi chất lượng cảm nhận quan trọng, cần đánh giá con người:

- Prompt/condition adherence.
- Visual quality và realism.
- Spatial consistency.
- Artifact rate.
- Diversity giữa samples.

Thiết kế evaluation nên randomize thứ tự mẫu, ẩn model identity, dùng nhiều annotators và báo inter-rater agreement. Cần có rubric rõ ràng và ví dụ anchor để giảm khác biệt chủ quan.

## 26. Ablation study cho conditional diffusion

Một thí nghiệm có thể so sánh:

| Experiment | Condition mechanism | Guidance |
|---|---|---|
| A | Class/text embedding cơ bản | Không CFG |
| B | Cùng architecture | CFG |
| C | Cross-attention | CFG |
| D | Control branch/ControlNet | CFG + control scale |
| E | Multi-condition fusion | Scale riêng từng condition |

Giữ cùng data split, training budget, scheduler, inference steps và evaluation prompts khi so sánh. Nếu thay nhiều thành phần cùng lúc, khó biết yếu tố nào tạo khác biệt.

## 27. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Condition-target pair sai | Model học mapping nhiễu | Audit alignment và metadata |
| Bỏ condition ở một số layer không chủ ý | Mẫu bỏ qua condition | Kiểm tra đường truyền condition |
| Null condition train/inference khác nhau | CFG không ổn định | Dùng cùng null representation |
| Không dropout condition khi định dùng CFG | Unconditional branch không được học đúng | Condition dropout khi training |
| Guidance scale quá cao | Artifact, giảm diversity | Sweep scale trên validation |
| Nhầm classifier guidance và CFG | Dùng sai công thức/gradient | Phân biệt classifier phụ với condition dropout |
| Prediction type lệch scheduler | Sampling sai | Đồng bộ epsilon/v/x0 config |
| Crop ảnh nhưng không crop map | Spatial condition sai vị trí | Đồng bộ geometric augmentation |
| Resize segmentation bằng bilinear | Tạo class IDs giả | Nearest-neighbor |
| Text encoder/tokenizer không khớp checkpoint | Prompt embedding sai không gian | Dùng đúng tokenizer/encoder |
| Condition map khác resolution không xử lý | Shape mismatch hoặc alignment kém | Resize/encode đúng semantics |
| Chỉ đo FID | Không biết prompt/control fidelity | Thêm condition-specific metrics |
| Chỉ đo CLIPScore | Bỏ qua cấu trúc, đếm và vị trí | Kết hợp human/task-specific evaluation |
| Dùng test prompts để tune guidance | Test leakage | Tune trên validation prompts |
| Fine-tune quá mạnh | Catastrophic forgetting | LR nhỏ, LoRA/adapters, early stopping |

## 28. Quy trình xây dựng conditional diffusion

1. **Định nghĩa condition:** class, text, image, mask, depth, pose hay multi-modal.
2. **Xác định output:** ảnh mới, image-to-image, inpainting, super-resolution hoặc video/audio.
3. **Audit pairs:** xác minh condition-target alignment và metadata timestamps.
4. **Chọn backbone:** U-Net/Transformer và prediction parameterization.
5. **Chọn condition encoder:** embedding, text encoder, CNN/spatial encoder.
6. **Chọn injection:** additive, concat, FiLM, cross-attention hoặc ControlNet.
7. **Chọn training objective:** epsilon/v/x0 prediction và condition dropout nếu cần CFG.
8. **Chia dữ liệu:** group/time split và loại near-duplicate leakage.
9. **Huấn luyện:** optimizer, LR, EMA/checkpoint và validation sampling.
10. **Sampling:** scheduler, inference steps, CFG scale và control scale.
11. **Đánh giá:** quality, conditional fidelity, diversity và task metrics.
12. **Ablation:** tách tác động của condition mechanism/guidance.
13. **Đóng gói:** base model, condition encoder, tokenizer, scheduler và adapter versions.

## 29. Ví dụ inference với Diffusers

API dưới đây minh họa cách gọi một pipeline pretrained. Tên model là placeholder; cần thay bằng checkpoint tương thích với pipeline, tokenizer và scheduler. Các lớp pipeline và tham số cụ thể phụ thuộc phiên bản Diffusers.

### 29.1. Text-to-image

~~~python
import torch
from diffusers import StableDiffusionPipeline

model_id = "your-compatible-text-to-image-checkpoint"
pipe = StableDiffusionPipeline.from_pretrained(
    model_id,
    torch_dtype=torch.float16,
)
pipe = pipe.to("cuda")

prompt = "A small wooden boat on a quiet lake at sunrise"
generator = torch.Generator("cuda").manual_seed(1234)

result = pipe(
    prompt=prompt,
    num_inference_steps=30,
    guidance_scale=7.0,
    generator=generator,
)
image = result.images[0]
~~~

`guidance_scale=7.0` chỉ là ví dụ. Giá trị phù hợp phụ thuộc checkpoint, scheduler, prompt và mục tiêu fidelity/diversity. Với phần cứng không hỗ trợ FP16, dùng dtype phù hợp.

### 29.2. Image-to-image

~~~python
import torch
from diffusers import StableDiffusionImg2ImgPipeline
from PIL import Image

pipe = StableDiffusionImg2ImgPipeline.from_pretrained(
    "your-compatible-img2img-checkpoint",
    torch_dtype=torch.float16,
).to("cuda")

source = Image.open("input.png").convert("RGB")
result = pipe(
    prompt="A watercolor painting of the same scene",
    image=source,
    strength=0.55,
    guidance_scale=6.5,
    num_inference_steps=30,
)
output = result.images[0]
~~~

`strength` điều khiển mức nhiễu hóa ảnh nguồn trong pipeline img2img; semantics cụ thể phụ thuộc implementation. Cần kiểm tra kích thước ảnh, preprocessing và scheduler.

### 29.3. Inpainting

~~~python
import torch
from diffusers import StableDiffusionInpaintPipeline
from PIL import Image

pipe = StableDiffusionInpaintPipeline.from_pretrained(
    "your-compatible-inpainting-checkpoint",
    torch_dtype=torch.float16,
).to("cuda")

image = Image.open("source.png").convert("RGB")
mask = Image.open("mask.png").convert("L")

result = pipe(
    prompt="A green plant on the table",
    image=image,
    mask_image=mask,
    num_inference_steps=30,
    guidance_scale=7.0,
)
output = result.images[0]
~~~

Mask convention và preprocessing phải theo checkpoint/pipeline; kiểm tra vùng trắng/đen trước khi chạy batch lớn.

## 30. Tái lập và quản lý thí nghiệm

Để so sánh conditional models:

- Lưu checkpoint, tokenizer/text encoder và scheduler configs.
- Ghi seed, prompt/condition inputs và preprocessing.
- Ghi guidance scale, control scale, inference steps và resolution.
- Dùng cùng seed khi so sánh các biến thể nếu muốn giảm nhiễu ngẫu nhiên.
- Lưu cả generated samples và metric outputs.
- Tách validation prompts khỏi test prompts.

Một model có thể thay đổi kết quả đáng kể khi scheduler, resolution hoặc guidance scale thay đổi. Chỉ báo tên checkpoint là chưa đủ để tái lập.

## 31. Bài tập thực hành

### Bài A — Phân biệt unconditional và conditional

Một mô hình được huấn luyện trên ảnh chó, mèo và chim. Hệ thống muốn tạo ảnh chỉ thuộc lớp mèo.

1. Viết phân phối mà unconditional model học.
2. Viết phân phối mà class-conditional model cần học.
3. Condition label được đưa vào denoiser ở những thành phần nào?

### Bài B — Forward noising

Cho:

\[
\bar\alpha_t=0.64,\qquad x_0=2,\qquad\epsilon=-1.
\]

1. Tính \(x_t\).
2. Nếu condition là class label `cat`, condition có bị thêm noise theo công thức trên không?
3. Mạng conditional dự đoán đại lượng nào trong epsilon-prediction DDPM?

### Bài C — Classifier-free guidance

Tại một timestep, mô hình dự đoán:

\[
\epsilon_{\mathrm{uncond}}=0.2,\qquad
\epsilon_{\mathrm{cond}}=0.6.
\]

1. Tính \(\epsilon_{\mathrm{CFG}}\) khi \(w=1\).
2. Tính khi \(w=2.5\).
3. Vì sao tăng \(w\) quá cao có thể làm ảnh kém tự nhiên?

### Bài D — Condition dropout

Một text-conditional diffusion model được train với condition dropout probability \(p=0.15\).

1. Trong 1.000 examples độc lập, số example kỳ vọng có null condition là bao nhiêu?
2. Vì sao target image không bị thay đổi khi dropout text condition?
3. Nếu inference dùng empty prompt nhưng training dùng một random token làm null, điều gì có thể xảy ra?

### Bài E — Chọn conditioning mechanism

Chọn cơ chế phù hợp và giải thích:

1. Class label đơn.
2. Caption dài có nhiều đối tượng.
3. Depth map cùng kích thước ảnh.
4. Pose skeleton cần điều khiển tư thế người.
5. Mask cần inpaint một vùng.

### Bài F — Alignment và augmentation

Một cặp train gồm ảnh và segmentation map. Pipeline random horizontal flip ảnh nhưng không flip segmentation map.

1. Model sẽ học vấn đề gì?
2. Vì sao resize segmentation bằng bilinear có thể sai?
3. Cách đồng bộ augmentation đúng?

### Bài G — Guidance và evaluation

Một nhóm tăng CFG scale từ 4 lên 12. CLIPScore tăng nhưng diversity giảm và ảnh xuất hiện artifact.

1. Giải thích trade-off.
2. Nên báo những metric nào ngoài CLIPScore?
3. Thiết kế một validation sweep như thế nào?

### Bài H — Prediction type và scheduler

Một checkpoint được train với `v_prediction`, nhưng inference scheduler được cấu hình `epsilon`.

1. Vì sao đây là mismatch?
2. Cần đồng bộ những thành phần nào?
3. Có thể sửa bằng cách chỉ đổi tên biến `prediction` thành `noise` không?

## 32. Tự đối chiếu

**Bài A:** Unconditional model học \(p_\theta(x)\); class-conditional model học \(p_\theta(x\mid y=\text{cat})\). Label được encode thành embedding và kết hợp với timestep embedding/adaptive normalization hoặc đưa vào các condition layers của denoiser.

**Bài B:** 

\[
x_t=\sqrt{0.64}(2)+\sqrt{1-0.64}(-1)
=0.8(2)+0.6(-1)=1.0.
\]

Class label không bị thêm Gaussian noise trong baseline này; nó được truyền riêng làm condition. Epsilon-prediction denoiser dự đoán noise \(\epsilon\).

**Bài C:** Với \(w=1\), \(\epsilon_{\mathrm{CFG}}=0.2+1(0.6-0.2)=0.6\), bằng conditional prediction. Với \(w=2.5\), \(0.2+2.5(0.4)=1.2\). Guidance mạnh khuếch đại hướng condition, có thể tăng fidelity nhưng làm mất diversity, đẩy sample ra khỏi vùng tự nhiên và tạo artifact.

**Bài D:** Số null-condition examples kỳ vọng \(1000\times0.15=150\). Target image giữ nguyên vì chỉ condition được dropout; mô hình vẫn học phân phối dữ liệu không điều kiện trên cùng ảnh. Null representation phải giống giữa train và inference, nếu không unconditional branch có thể không hoạt động đúng.

**Bài E:** (1) Class embedding cộng timestep/adaptive norm. (2) Text encoder + cross-attention. (3) Spatial concat hoặc encoder/ControlNet. (4) Pose heatmap/encoder + ControlNet hoặc spatial residual branch. (5) Inpainting pipeline nhận image và mask qua input channels/condition branch.

**Bài F:** Cặp condition-target bị lệch hình học nên model học quan hệ sai vị trí. Bilinear interpolation có thể tạo class IDs không tồn tại ở biên vùng. Áp dụng cùng flip/crop/rotation lên cả hai; resize segmentation bằng nearest-neighbor.

**Bài G:** CFG mạnh tăng chênh lệch conditional-unconditional prediction, có thể cải thiện prompt alignment nhưng giảm diversity và tạo artifact. Báo FID/sample quality, diversity, conditional adherence, human preference và các task-specific metrics. Sweep nhiều guidance scales trên cùng validation prompts/seeds, giữ scheduler/steps/resolution cố định.

**Bài H:** Denoiser output là velocity nhưng scheduler diễn giải như noise, nên chuyển đổi reverse step sai. Cần đồng bộ training target, model config, scheduler prediction type và sampling code. Chỉ đổi tên biến không thay đổi toán học của output.

## 33. Ghi nhớ

- Conditional diffusion học \(p_\theta(x\mid c)\), với condition có thể là class, text, image, mask, depth, pose hoặc dữ liệu đa phương thức.
- Forward noising thường tác động lên target \(x_0\); condition được encode riêng và đưa vào denoiser.
- Conditional denoising objective so sánh predicted noise/velocity/\(x_0\) với target tương ứng.
- Class embeddings phù hợp nhãn rời rạc; cross-attention phù hợp token sequence; concat/ControlNet phù hợp spatial conditions.
- Classifier guidance dùng classifier phụ và gradient \(\nabla_{x_t}\log p(c\mid x_t,t)\).
- Classifier-free guidance dùng condition dropout khi train và kết hợp conditional/unconditional predictions khi sampling.
- Guidance scale cao thường tăng fidelity nhưng có thể giảm diversity và tạo artifact.
- Image-to-image, inpainting và super-resolution là các bài toán conditional với input/target alignment riêng.
- Fine-tuning cần đồng bộ backbone, condition encoder, tokenizer, prediction type và scheduler.
- Đánh giá phải xem sample quality, conditional fidelity, diversity và metric phù hợp với loại condition.
- Pair alignment, temporal/data leakage, augmentation và candidate evaluation quyết định độ tin cậy của kết quả.

Điều kiện hóa biến diffusion từ bộ sinh mẫu tổng quát thành mô hình có thể đáp ứng yêu cầu cụ thể. Thiết kế hiệu quả cần lựa chọn representation và injection mechanism phù hợp với condition, huấn luyện cả nhánh conditional/unconditional nếu dùng CFG, và đánh giá riêng chất lượng mẫu lẫn mức độ tuân thủ điều kiện.
