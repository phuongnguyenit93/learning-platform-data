# Thiết kế kiến trúc tích chập cho sinh ảnh

Trong Generative Adversarial Network (GAN) sinh ảnh, **generator** biến latent vector hoặc điều kiện đầu vào thành ảnh, còn **discriminator** học phân biệt ảnh thật và ảnh do generator tạo ra. Kiến trúc tích chập quyết định cách thông tin được biến đổi giữa không gian latent, feature maps và pixel: generator thường tăng dần độ phân giải bằng upsampling, còn discriminator giảm dần độ phân giải để trích xuất đặc trưng và đánh giá ảnh.

Thiết kế hai mạng cần được xem như một hệ thống cân bằng. Generator quá yếu khó tạo ảnh có cấu trúc; discriminator quá mạnh có thể khiến gradient generator kém hữu ích; discriminator quá yếu không cung cấp tín hiệu phân biệt tốt. Số tầng, số channel, kernel, stride, padding, normalization, activation và receptive field đều ảnh hưởng đến chất lượng mẫu, độ ổn định huấn luyện và chi phí tính toán.

Bài học thuộc chương **Mạng sinh đối kháng** của mô-đun **AI_DEEP_LEARNING**. Mô-đun tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này tập trung thiết kế generator/discriminator tích chập cho sinh ảnh, từ baseline DCGAN đến các biến thể residual, conditional và multi-scale.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của convolution trong generator và discriminator của GAN sinh ảnh.
2. Thiết kế generator tăng độ phân giải theo từng stage và discriminator giảm độ phân giải tương ứng.
3. Tính kích thước feature map từ kernel, stride, padding và output padding.
4. Chọn số channel, kernel, normalization, activation và initialization phù hợp.
5. Nhận diện checkerboard artifacts và chọn phương án upsampling thay thế.
6. Hiểu receptive field, residual blocks, skip connections và multi-scale discrimination.
7. Mô tả cách thêm điều kiện class hoặc thuộc tính vào generator/discriminator.
8. Triển khai một DCGAN 64×64 bằng PyTorch.
9. Chẩn đoán mất cân bằng giữa generator và discriminator từ loss, gradient và ảnh mẫu.
10. Thiết kế ablation để so sánh kiến trúc bằng chất lượng ảnh, độ đa dạng và chi phí.

## 2. Vai trò của generator và discriminator

GAN gồm hai mạng được huấn luyện đối kháng:

- Generator $G_\theta$ nhận latent vector $z$ và sinh ảnh giả $\hat x=G_\theta(z)$.
- Discriminator $D_\phi$ nhận ảnh và tạo score để phân biệt ảnh thật với ảnh giả.

Với latent prior:

$$
z\sim p_z(z),\qquad
\hat x=G_\theta(z).
$$

Trong GAN không điều kiện, generator chỉ nhận $z$. Trong conditional GAN, generator nhận thêm điều kiện $c$:

$$
\hat x=G_\theta(z,c).
$$

Discriminator có thể nhận ảnh riêng hoặc cả ảnh và điều kiện:

$$
D_\phi(x)\quad\text{hoặc}\quad D_\phi(x,c).
$$

### Vì sao dùng convolution?

Ảnh có cấu trúc lưới hai chiều. Các pixel lân cận thường có tương quan; cùng một pattern như cạnh, texture hoặc góc có thể xuất hiện ở nhiều vị trí. Convolution tận dụng:

- **Local connectivity:** kernel chỉ kết nối với một vùng cục bộ.
- **Weight sharing:** cùng bộ lọc được dùng tại nhiều vị trí.
- **Spatial hierarchy:** tầng đầu học cạnh/texture, tầng sâu kết hợp thành cấu trúc lớn hơn.
- **Translation equivariance:** dịch input thường làm dịch feature map tương ứng, trong giới hạn padding/stride.

Trong generator, convolution biến feature maps thành cấu trúc ảnh ở độ phân giải tăng dần. Trong discriminator, convolution gom thông tin cục bộ và toàn cục để đánh giá tính chân thực.

### Generator và discriminator có nhiệm vụ đối nghịch

Generator cần học phân phối ảnh gần với dữ liệu thật, trong khi discriminator cần tìm ra khác biệt giữa hai phân phối. Kiến trúc không nên được chọn riêng rẽ chỉ theo số tham số:

- Generator quá nhỏ có thể thiếu capacity để mô hình hóa hình dạng, texture và bố cục.
- Generator quá lớn có thể khó tối ưu, tăng memory và tạo các mode không ổn định.
- Discriminator quá mạnh có thể phân biệt ảnh thật/giả quá dễ trong giai đoạn đầu.
- Discriminator quá yếu có thể không cung cấp gradient đủ giàu cho generator.

Một thiết kế tốt tạo được feature hierarchy phù hợp cho ảnh mục tiêu và giữ cho hai mạng có năng lực tương xứng.

## 3. Quy hoạch độ phân giải và số channel

### Generator: từ latent tới ảnh

Một generator tích chập phổ biến bắt đầu bằng phép chiếu latent vector thành feature tensor nhỏ, ví dụ:

$$
z\in\mathbb R^{d_z}
\longrightarrow
h_0\in\mathbb R^{C_0\times4\times4}.
$$

Sau đó, các stage upsampling tăng kích thước không gian:

| Stage | Feature map | Channel ví dụ |
| --- | ---: | ---: |
| Seed | 4×4 | 512 |
| 1 | 8×8 | 256 |
| 2 | 16×16 | 128 |
| 3 | 32×32 | 64 |
| Output | 64×64 | 3 |

Đây là cấu hình minh họa cho ảnh RGB 64×64, không phải quy tắc bắt buộc. Khi resolution tăng gấp đôi mỗi chiều, số vị trí không gian tăng gấp bốn; giảm channel theo từng stage giúp kiểm soát số activation và compute.

### Discriminator: từ ảnh tới score

Discriminator thường thực hiện chiều ngược lại:

| Stage | Feature map | Channel ví dụ |
| --- | ---: | ---: |
| Input | 64×64 | 3 |
| 1 | 32×32 | 64 |
| 2 | 16×16 | 128 |
| 3 | 8×8 | 256 |
| 4 | 4×4 | 512 |
| Output | 1×1 | 1 |

Khi resolution giảm một nửa mỗi chiều, channel thường tăng để giữ năng lực biểu diễn. Cuối mạng, pooling hoặc convolution có thể chuyển feature map thành một scalar logit.

### Chọn base channel

Một cách cấu hình là dùng base channel $C$ và các bội số:

- Generator: $8C,4C,2C,C$ khi resolution tăng.
- Discriminator: $C,2C,4C,8C$ khi resolution giảm.

Ví dụ $C=64$ cho generator channels 512, 256, 128, 64. Các con số phải được điều chỉnh theo độ phức tạp dữ liệu, batch size, GPU memory và số tham số mong muốn.

### Số channel không phải năng lực duy nhất

Capacity còn phụ thuộc:

- Số block và độ sâu.
- Kernel size và receptive field.
- Residual/skip connections.
- Normalization và activation.
- Attention hoặc self-modulation.
- Latent dimension và cách đưa latent vào các tầng.

Không nên tăng channel ở mọi tầng cùng lúc mà không kiểm tra compute và khả năng tối ưu.

## 4. Kích thước feature map qua convolution

Với convolution 2D, mỗi chiều không gian của output được tính:

$$
H_{\mathrm{out}}=
\left\lfloor
\frac{H_{\mathrm{in}}+2P-D(K-1)-1}{S}+1
\right\rfloor,
$$

trong đó:

- $H_{\mathrm{in}}$: chiều cao input.
- $K$: kernel size.
- $S$: stride.
- $P$: padding mỗi phía.
- $D$: dilation.

Chiều rộng tính tương tự. Với kernel 4, stride 2, padding 1 và dilation 1:

$$
H_{\mathrm{out}}=
\left\lfloor\frac{H+2-3-1}{2}+1\right\rfloor
=\frac{H}{2}
$$

khi $H$ chẵn. Do đó, 64×64 → 32×32 → 16×16 → 8×8 → 4×4.

### Transposed convolution

Transposed convolution thường được dùng để tăng spatial resolution. Kích thước output một chiều:

$$
H_{\mathrm{out}}=
(H_{\mathrm{in}}-1)S-2P+D(K-1)
+O+1,
$$

trong đó $O$ là output padding. Với $K=4,S=2,P=1,D=1,O=0$:

$$
H_{\mathrm{out}}=2H_{\mathrm{in}}.
$$

Ví dụ 4×4 → 8×8 → 16×16. output_padding điều chỉnh kích thước output trong một số cấu hình stride; nó không phải padding pixel được thêm vào theo nghĩa thông thường.

### Bảng tính nhanh

| Phép biến đổi | Cấu hình | Kích thước |
| --- | --- | --- |
| Conv downsample | K=4, S=2, P=1 | 64 → 32 |
| Conv downsample | K=4, S=2, P=1 | 32 → 16 |
| ConvTranspose upsample | K=4, S=2, P=1, O=0 | 4 → 8 |
| ConvTranspose upsample | K=4, S=2, P=1, O=0 | 8 → 16 |
| Conv giữ resolution | K=3, S=1, P=1 | H → H |

Luôn tính shape cho cả hai chiều và kiểm tra số channel ở mỗi stage. Một lỗi lệch một pixel có thể khiến skip connection hoặc real/fake batch không thể ghép đúng.

## 5. Thiết kế generator tích chập

### 5.1. Latent projection

Generator thường nhận latent vector:

$$
z\sim\mathcal N(0,I)
\quad\text{hoặc}\quad
z\sim\mathcal U(-1,1).
$$

Một fully connected layer chiếu $z$ thành $C_0\times4\times4$ giá trị rồi reshape:

$$
h_0=\operatorname{reshape}(W_z z+b_z).
$$

Latent dimension $d_z$ kiểm soát số tọa độ đầu vào cho generator, còn $C_0\times4\times4$ là kích thước feature seed. Hai đại lượng này khác nhau.

### 5.2. Upsampling blocks

Mỗi block có thể gồm:

1. Upsampling hoặc transposed convolution để tăng độ phân giải.
2. Normalization để điều chỉnh feature distribution.
3. Activation phi tuyến.
4. Một hoặc nhiều convolution để tinh chỉnh feature.

Mẫu block:

$$
h_{s+1}=
\operatorname{Act}\left(
\operatorname{Norm}(
\operatorname{ConvTranspose}(h_s))
\right).
$$

Các tầng đầu tạo cấu trúc lớn và bố cục; tầng sau bổ sung cạnh, texture và chi tiết tần số cao. Số block và channel nên được tăng/giảm theo độ phức tạp ảnh mục tiêu.

### 5.3. Output layer

Với ảnh RGB được scale về [-1,1], generator thường dùng convolution cuối tạo 3 channels và Tanh:

$$
\hat x=\tanh(W_oh+b_o).
$$

Nếu dữ liệu nằm trong [0,1], có thể dùng sigmoid hoặc một output parameterization phù hợp. Quan trọng là preprocessing thật và output range của generator phải nhất quán.

Không dùng Tanh một cách máy móc nếu dữ liệu được chuẩn hóa theo mean/std khác; khi đó cần xác định output transform tương ứng.

### 5.4. Residual generator blocks

Với ảnh lớn hoặc mạng sâu, residual block giúp gradient đi qua các tầng dễ hơn. Một block có thể có nhánh chính gồm normalization, activation và convolution, cùng nhánh skip:

$$
h' = F(h)+S(h),
$$

trong đó $S$ là identity hoặc projection nếu số channel/resolution thay đổi.

Residual connections không tự động giải quyết mode collapse hay training instability, nhưng thường hỗ trợ tối ưu mạng sâu và giữ thông tin từ tầng trước.

## 6. Upsampling và checkerboard artifacts

### Transposed convolution không phải phép đảo convolution

Transposed convolution là phép nhân với ma trận chuyển vị tương ứng của một convolution tuyến tính trong cách biểu diễn phù hợp. Nó không tự động khôi phục input đã bị convolution nén và không phải inverse convolution tổng quát.

Trong generator, transposed convolution học cách phân bố tín hiệu lên lưới có độ phân giải cao hơn. Tuy nhiên, cách các kernel overlap có thể tạo ra pattern tuần hoàn nếu một số vị trí output nhận số đóng góp khác nhau.

### Checkerboard artifacts

Checkerboard artifacts là các pattern dạng ô vuông hoặc lưới lặp lại trong ảnh sinh. Một nguyên nhân phổ biến là overlap không đồng đều của transposed convolution, đặc biệt khi kernel size không chia hết cho stride.

Ví dụ, kernel 3 và stride 2 có thể tạo số lần overlap khác nhau giữa các vị trí output. Mạng có thể học cách khuếch đại pattern này thành các vùng sáng/tối lặp lại.

Không phải mọi artifact đều do transposed convolution; chúng cũng có thể đến từ loss, discriminator, dữ liệu, normalization hoặc optimization. Cần xem ảnh mẫu ở nhiều seed và kiểm tra phổ tần số/texture.

### Cách giảm checkerboard

**Resize-convolution:** trước hết upsample bằng nearest-neighbor hoặc bilinear, sau đó dùng convolution stride 1:

$$
h'=\operatorname{Conv}(\operatorname{Upsample}(h)).
$$

Phương pháp này tách thao tác tăng kích thước khỏi phép học bộ lọc và thường giảm overlap không đều. Tuy vậy, nearest-neighbor có thể tạo blockiness nếu convolution phía sau không đủ năng lực; bilinear có thể làm mượt chi tiết.

**Kernel size chia hết cho stride:** với transposed convolution, chọn kernel/stride có overlap đều hơn, ví dụ kernel 4 và stride 2. Đây là lựa chọn phổ biến trong DCGAN nhưng vẫn cần kiểm tra output artifacts.

**Blur/anti-aliasing:** có thể thêm low-pass filtering sau upsampling hoặc trước downsampling để giảm aliasing. Bộ lọc cần được áp dụng nhất quán và không làm mất chi tiết cần thiết.

### So sánh các lựa chọn upsampling

| Phương pháp | Ưu điểm | Hạn chế cần kiểm tra |
| --- | --- | --- |
| ConvTranspose2d | Gộp upsampling và học kernel trong một layer | Có thể tạo overlap không đều/checkerboard |
| Nearest + Conv2d | Dễ kiểm soát, thường giảm checkerboard | Có thể tạo blockiness nếu thiếu refinement |
| Bilinear + Conv2d | Upsample mượt, ít pattern ô vuông | Có thể làm mờ chi tiết tần số cao |
| Pixel shuffle | Tái sắp xếp channel thành spatial positions | Cần thiết kế channel và artifact pattern phù hợp |

Không có phương pháp tốt nhất cho mọi ảnh. Nên giữ cùng dữ liệu, loss và training budget khi ablation upsampling.

## 7. Thiết kế discriminator tích chập

Discriminator thường dùng convolution stride 2 để giảm resolution, tăng channels và dần tích hợp thông tin trên vùng ảnh lớn hơn.

### 7.1. Downsampling stages

Một block cơ bản:

$$
h_{s+1}=
\operatorname{Act}\left(
\operatorname{Norm}(
\operatorname{Conv}_{K=4,S=2,P=1}(h_s))
\right).
$$

Ví dụ với ảnh 64×64:

$$
64\rightarrow32\rightarrow16\rightarrow8\rightarrow4.
$$

Ở mỗi stage, discriminator có thể tăng channel 64 → 128 → 256 → 512. Sau đó dùng convolution cuối hoặc global pooling + linear layer để tạo scalar logit.

### 7.2. Scalar logit và PatchGAN

**Global discriminator** tạo một score cho toàn ảnh:

$$
D(x)\in\mathbb R.
$$

Score toàn ảnh phản ánh đánh giá tổng thể, bao gồm cấu trúc lớn và các pattern được receptive field bao phủ.

**Patch discriminator (PatchGAN)** tạo ma trận score, mỗi vị trí đánh giá một receptive field cục bộ:

$$
D(x)\in\mathbb R^{H'\times W'}.
$$

PatchGAN hữu ích khi realism của texture/chi tiết cục bộ quan trọng. Loss có thể average trên patch logits. Tuy nhiên, nếu chỉ dùng patch discriminator, mô hình có thể ít chú ý tới bố cục toàn ảnh; có thể kết hợp global và local discriminators.

### 7.3. Receptive field

Receptive field là vùng input có thể ảnh hưởng đến một activation. Với một chuỗi convolution, receptive field tăng theo kernel, stride và dilation của các tầng trước.

Gọi $r_l$ là receptive field tại layer $l$, $j_l$ là khoảng cách giữa hai vị trí feature map liền kề quy về input:

$$
r_l=r_{l-1}+(K_l-1)D_lj_{l-1},
$$

$$
j_l=j_{l-1}S_l,
$$

với $r_0=j_0=1$. Công thức giúp ước lượng vùng ảnh mà một logit cuối có thể nhìn thấy.

Nếu receptive field quá nhỏ, discriminator khó đánh giá cấu trúc toàn cục như tỷ lệ, bố cục hoặc quan hệ giữa các vật thể. Nếu receptive field đủ lớn nhưng số tầng/channel quá thấp, feature capacity vẫn có thể không đủ.

### 7.4. Không cần sigmoid ở output khi dùng logits loss

Với binary cross entropy, nên để discriminator trả raw logits và dùng BCEWithLogitsLoss hoặc công thức softplus tương đương. Hàm loss kết hợp sigmoid và cross entropy theo cách ổn định số học.

Nếu dùng hinge loss hoặc Wasserstein objective, discriminator/critic cũng thường trả score không qua sigmoid. Không đặt sigmoid mặc định ở cuối discriminator khi loss đã được định nghĩa trên logits/critic scores.

## 8. Normalization, activation và initialization

### Batch normalization

BatchNorm chuẩn hóa activation theo thống kê batch và có learnable scale/shift. Trong DCGAN cổ điển:

- Generator thường dùng BatchNorm ở các tầng ẩn.
- Discriminator thường dùng BatchNorm ở các tầng giữa, nhưng tầng đầu và tầng output thường bỏ.
- Generator output không dùng BatchNorm sau Tanh.

BatchNorm có thể giúp tối ưu, nhưng phụ thuộc batch statistics. Với batch nhỏ, batch size thay đổi hoặc conditional generation, thống kê batch có thể không ổn định. Trong discriminator, BatchNorm còn làm một sample phụ thuộc vào các sample khác trong cùng batch.

### Instance, Layer và Group normalization

- **InstanceNorm:** chuẩn hóa từng sample theo spatial dimensions; thường dùng trong image translation nhưng có thể loại bỏ một phần thông tin contrast/style.
- **LayerNorm:** chuẩn hóa trên các chiều được chỉ định; ít phụ thuộc batch size.
- **GroupNorm:** chia channels thành nhóm và chuẩn hóa trong từng nhóm; hữu ích khi batch nhỏ.
- **No normalization:** có thể phù hợp trong một số discriminator/critic, nhất là khi dùng spectral normalization hoặc loss yêu cầu kiểm soát Lipschitz.

Không nên áp dụng cùng một normalization một cách máy móc cho cả G và D. Vai trò hai mạng khác nhau và normalization ảnh hưởng gradient cũng khác nhau.

### Spectral normalization

Spectral normalization điều chỉnh trọng số tuyến tính/convolution theo ước lượng spectral norm:

$$
\bar W=\frac{W}{\sigma(W)},
$$

trong đó $\sigma(W)$ là singular value lớn nhất (hoặc ước lượng của nó). Kỹ thuật này được dùng phổ biến trong discriminator để kiểm soát độ nhạy của score theo input và cải thiện ổn định trong một số thiết lập.

Spectral normalization không tự động đảm bảo toàn bộ discriminator là 1-Lipschitz trong mọi kiến trúc và cách reshape; nó là một regularization hữu ích cần kết hợp với thiết kế/loss phù hợp.

### Activation functions

| Mạng | Activation thường gặp | Lý do |
| --- | --- | --- |
| Generator hidden layers | ReLU | Tạo phi tuyến, thường dùng trong DCGAN |
| Generator output | Tanh hoặc sigmoid | Khớp miền giá trị ảnh |
| Discriminator hidden layers | LeakyReLU | Giữ gradient khi activation âm |
| Residual blocks | ReLU, LeakyReLU, SiLU tùy kiến trúc | Cân bằng tối ưu và biểu diễn |

LeakyReLU:

$$
\operatorname{LReLU}(x)=
\begin{cases}
x,&x\ge0,\\
\eta x,&x<0,
\end{cases}
$$

với $\eta$ là negative slope, thường chọn giá trị nhỏ như 0,2 trong baseline DCGAN.

### Weight initialization

Một khởi tạo kinh điển cho DCGAN:

- Conv/ConvTranspose weights: normal với mean 0, standard deviation 0,02.
- BatchNorm weights: normal với mean 1, standard deviation 0,02.
- BatchNorm bias: zero.

Initialization này là điểm bắt đầu thực nghiệm, không phải bảo đảm ổn định. Với residual GAN, spectral normalization hoặc kiến trúc khác, có thể dùng initialization phù hợp theo paper/implementation.

## 9. Conditional convolutional GAN

Trong conditional GAN, generator cần sinh ảnh phù hợp với điều kiện $c$, chẳng hạn class label, thuộc tính, segmentation map hoặc văn bản đã mã hóa.

### 9.1. Nối latent với class embedding

Với class label $y$, tạo embedding:

$$
e_y=\operatorname{Embedding}(y).
$$

Sau đó nối với latent:

$$
u=[z\Vert e_y],
$$

rồi chiếu $u$ thành seed feature map. Cách này đơn giản và dễ triển khai, nhưng điều kiện chỉ đi vào ở đầu mạng; các tầng sau phải giữ thông tin class qua quá trình upsampling.

### 9.2. Điều kiện hóa nhiều tầng

Có thể đưa class embedding vào nhiều generator blocks thông qua:

- Concatenation với feature maps sau khi broadcast theo spatial dimensions.
- Conditional BatchNorm hoặc conditional affine modulation.
- Feature-wise Linear Modulation (FiLM).
- Adaptive normalization với scale/shift phụ thuộc điều kiện.

Một dạng modulation:

$$
\operatorname{Mod}(h\mid c)=
\gamma(c)\odot\operatorname{Norm}(h)+\beta(c).
$$

Việc đưa điều kiện qua nhiều tầng giúp class/attribute signal tác động ở nhiều mức: cấu trúc lớn, hình dạng và texture.

### 9.3. Projection discriminator

Discriminator có thể kết hợp ảnh feature $h(x)$ với embedding class $e_y$:

$$
D(x,y)=u^\top h(x)+
e_y^\top h(x)+b.
$$

Term $u^\top h(x)$ là score không điều kiện; term $e_y^\top h(x)$ đánh giá mức tương thích giữa ảnh và class. Projection discriminator thường là một thiết kế hiệu quả cho class-conditional GAN.

### 9.4. Kiểm tra điều kiện

Trong training, ảnh thật phải ghép với đúng condition. Nếu label bị shuffle sai, discriminator học quan hệ sai giữa class và ảnh. Với conditional GAN, đánh giá không chỉ bằng realism mà còn bằng class consistency hoặc condition adherence.

Với segmentation map hoặc spatial condition, có thể encode condition thành feature maps cùng resolution rồi concatenate hoặc fuse ở nhiều tầng. Cần giữ alignment không gian giữa ảnh và condition khi crop, resize và augmentation.

## 10. Kiến trúc cho ảnh độ phân giải cao

Khi tăng resolution từ 64×64 lên 128×128, 256×256 hoặc cao hơn, số pixel tăng theo bình phương cạnh ảnh. Nếu giữ nguyên số channel ở mọi tầng, activation memory và compute có thể tăng nhanh.

### 10.1. Tăng resolution theo stage

Một generator 256×256 có thể bắt đầu từ 4×4 rồi tăng gấp đôi:

$$
4\rightarrow8\rightarrow16\rightarrow32
\rightarrow64\rightarrow128\rightarrow256.
$$

Các stage thấp resolution thường dùng nhiều channels để xử lý bố cục và cấu trúc lớn; stage cao resolution giảm channels để kiểm soát memory nhưng vẫn cần đủ năng lực cho texture.

### 10.2. Progressive growing

Progressive growing bắt đầu huấn luyện ở resolution thấp rồi dần thêm các tầng cho resolution cao hơn. Ý tưởng là học cấu trúc lớn trước, sau đó tinh chỉnh chi tiết.

Ưu điểm có thể gồm:

- Giảm chi phí ở giai đoạn đầu.
- Tạo lộ trình từ bố cục lớn tới chi tiết.
- Hữu ích khi dữ liệu và kiến trúc hỗ trợ tăng resolution theo giai đoạn.

Hạn chế:

- Cần lịch thêm tầng và chuyển tiếp ổn định.
- Có thể phát sinh artifact ở giai đoạn fade-in.
- Không phải kiến trúc hiện đại nào cũng cần progressive growing.

### 10.3. Skip connections và multi-scale features

Generator có thể dùng skip connections giữa các stage để truyền thông tin cấu trúc. Tuy nhiên, skip connection từ input ảnh không phù hợp với unconditional generation thuần túy nếu không có input ảnh điều kiện; với image-to-image translation, skip connections thường hữu ích để giữ spatial alignment.

Với unconditional GAN, skip có thể nối các tầng latent-derived feature maps ở nhiều resolution hoặc dùng residual blocks. Cần đảm bảo skip không tạo đường tắt khiến generator bỏ qua latent diversity.

### 10.4. Multi-scale discriminator

Có thể dùng nhiều discriminator hoặc nhiều nhánh ở các resolution:

- Nhánh low-resolution đánh giá bố cục và cấu trúc toàn cục.
- Nhánh high-resolution đánh giá texture và chi tiết cục bộ.
- Các nhánh có thể dùng chung một phần backbone hoặc độc lập.

Loss tổng:

$$
\mathcal L_D=\sum_{s=1}^{S}\lambda_s
\mathcal L_D^{(s)},\qquad
\mathcal L_G=\sum_{s=1}^{S}\lambda_s
\mathcal L_G^{(s)}.
$$

Trọng số $\lambda_s$ điều chỉnh đóng góp của từng scale. Nhiều discriminator làm tăng compute và có thể khiến tổng lực discriminator quá mạnh; cần tune số nhánh và trọng số.

### 10.5. Self-attention và convolution

Convolution hiệu quả trong xử lý cục bộ, nhưng quan hệ xa giữa các vùng ảnh có thể khó truyền qua nhiều tầng. Self-attention cho phép feature ở một vị trí tương tác với vị trí khác trong feature map.

Có thể đặt attention ở resolution thấp hoặc trung bình để kiểm soát chi phí. Attention toàn cục ở feature map lớn có memory tăng theo số vị trí bình phương, nên cần cân nhắc windowed attention, axial attention hoặc các cơ chế tiết kiệm hơn.

## 11. Liên hệ giữa kiến trúc và GAN objective

Kiến trúc convolution ảnh hưởng cách discriminator tạo score và cách generator nhận gradient. Nhưng loss function cũng quyết định ý nghĩa score và đặc tính gradient.

### 11.1. Logistic/non-saturating GAN

Discriminator trả logits $D(x)$. Một cách viết loss:

$$
\mathcal L_D=
\mathbb E_{x\sim p_{\mathrm{data}}}
[\operatorname{softplus}(-D(x))]
+
\mathbb E_{z\sim p_z}
[\operatorname{softplus}(D(G(z)))].
$$

Generator dùng non-saturating loss:

$$
\mathcal L_G=
\mathbb E_{z\sim p_z}
[\operatorname{softplus}(-D(G(z)))].
$$

Loss này khuyến khích discriminator cho score cao với ảnh thật và thấp với ảnh giả; generator cố làm score ảnh giả cao hơn. Discriminator output là raw logits, không cần sigmoid ở cuối nếu dùng softplus/BCEWithLogits.

### 11.2. Hinge loss

Một lựa chọn phổ biến:

$$
\mathcal L_D=
\mathbb E_x[\max(0,1-D(x))]
+
\mathbb E_z[\max(0,1+D(G(z)))],
$$

$$
\mathcal L_G=-\mathbb E_z[D(G(z))].
$$

Hinge loss thường đi cùng spectral normalization trong discriminator ở một số kiến trúc ảnh. Đây là một cấu hình cần benchmark, không phải mặc định tối ưu cho mọi dataset.

### 11.3. Wasserstein objective và gradient penalty

Wasserstein GAN dùng critic score thay cho xác suất real/fake. Một dạng objective:

$$
\mathcal L_D=
\mathbb E_z[D(G(z))]
-\mathbb E_x[D(x)]
+\lambda_{\mathrm{GP}}\mathcal L_{\mathrm{GP}},
$$

với gradient penalty:

$$
\mathcal L_{\mathrm{GP}}=
\mathbb E_{\tilde x}
\left(\|\nabla_{\tilde x}D(\tilde x)\|_2-1\right)^2.
$$

Khi dùng WGAN-GP, discriminator được gọi là critic; output không qua sigmoid. Kiến trúc và normalization cần được chọn sao cho phù hợp với gradient penalty. BatchNorm trong critic có thể gây tương tác giữa các samples và làm gradient penalty khó diễn giải theo từng sample.

### Objective không thay thế thiết kế kiến trúc

Một loss tốt không cứu được generator có shape sai, output range không khớp hoặc discriminator không có receptive field phù hợp. Ngược lại, kiến trúc lớn không bảo đảm GAN hội tụ. Nên xem objective, architecture, regularization và training schedule là các thành phần đồng thiết kế.

## 12. Ví dụ DCGAN 64×64 bằng PyTorch

Ví dụ dưới đây minh họa generator và discriminator tích chập cho ảnh RGB 64×64. Ảnh thật được chuẩn hóa về [-1,1] để khớp Tanh ở output generator.

### Generator

~~~python
import torch
from torch import nn


class Generator64(nn.Module):
    def __init__(self, latent_dim=128, base_channels=64, image_channels=3):
        super().__init__()
        c = base_channels
        self.net = nn.Sequential(
            # [B, latent_dim, 1, 1] -> [B, 8c, 4, 4]
            nn.ConvTranspose2d(latent_dim, 8 * c, 4, 1, 0, bias=False),
            nn.BatchNorm2d(8 * c),
            nn.ReLU(True),

            # 4 -> 8
            nn.ConvTranspose2d(8 * c, 4 * c, 4, 2, 1, bias=False),
            nn.BatchNorm2d(4 * c),
            nn.ReLU(True),

            # 8 -> 16
            nn.ConvTranspose2d(4 * c, 2 * c, 4, 2, 1, bias=False),
            nn.BatchNorm2d(2 * c),
            nn.ReLU(True),

            # 16 -> 32
            nn.ConvTranspose2d(2 * c, c, 4, 2, 1, bias=False),
            nn.BatchNorm2d(c),
            nn.ReLU(True),

            # 32 -> 64
            nn.ConvTranspose2d(c, image_channels, 4, 2, 1, bias=False),
            nn.Tanh(),
        )

    def forward(self, z):
        return self.net(z)
~~~

### Discriminator

~~~python
class Discriminator64(nn.Module):
    def __init__(self, base_channels=64, image_channels=3):
        super().__init__()
        c = base_channels
        self.net = nn.Sequential(
            # [B, 3, 64, 64] -> [B, c, 32, 32]
            nn.Conv2d(image_channels, c, 4, 2, 1, bias=False),
            nn.LeakyReLU(0.2, inplace=True),

            # 32 -> 16
            nn.Conv2d(c, 2 * c, 4, 2, 1, bias=False),
            nn.BatchNorm2d(2 * c),
            nn.LeakyReLU(0.2, inplace=True),

            # 16 -> 8
            nn.Conv2d(2 * c, 4 * c, 4, 2, 1, bias=False),
            nn.BatchNorm2d(4 * c),
            nn.LeakyReLU(0.2, inplace=True),

            # 8 -> 4
            nn.Conv2d(4 * c, 8 * c, 4, 2, 1, bias=False),
            nn.BatchNorm2d(8 * c),
            nn.LeakyReLU(0.2, inplace=True),

            # 4 -> 1, output raw logit
            nn.Conv2d(8 * c, 1, 4, 1, 0, bias=False),
        )

    def forward(self, image):
        return self.net(image).flatten(start_dim=1).squeeze(1)
~~~

### Khởi tạo trọng số

~~~python
def dcgan_init(module):
    name = module.__class__.__name__
    if "Conv" in name:
        nn.init.normal_(module.weight.data, 0.0, 0.02)
    elif "BatchNorm" in name:
        nn.init.normal_(module.weight.data, 1.0, 0.02)
        nn.init.constant_(module.bias.data, 0.0)


G = Generator64(latent_dim=128, base_channels=64)
D = Discriminator64(base_channels=64)
G.apply(dcgan_init)
D.apply(dcgan_init)

z = torch.randn(8, 128, 1, 1)
fake_images = G(z)
scores = D(fake_images)
assert fake_images.shape == (8, 3, 64, 64)
assert scores.shape == (8,)
~~~

Đoạn code giả định input ảnh RGB 64×64. Với grayscale, đặt image_channels=1; với ảnh khác resolution, cần thay số stage và kiểm tra shape đầu/cuối. Ví dụ không bao gồm data loader hoặc training loop đầy đủ.

## 13. Training loop và các quy ước quan trọng

### 13.1. Chuẩn hóa dữ liệu

Nếu generator dùng Tanh, ảnh thật thường được scale về [-1,1]:

$$
x_{\mathrm{norm}}=2x_{[0,1]}-1.
$$

Khi lưu ảnh sinh để xem, chuyển ngược về [0,1] và clamp cho hiển thị. Không tính metric trên ảnh thật ở [0,1] trong khi ảnh giả vẫn ở [-1,1].

### 13.2. Non-saturating logistic training

Ví dụ dưới đây dùng softplus trực tiếp trên discriminator logits. Data loader giả định trả batch ảnh đã chuẩn hóa về [-1,1].

~~~python
import torch.nn.functional as F


def train_step(real_images, G, D, opt_g, opt_d, latent_dim, device):
    real_images = real_images.to(device)
    batch_size = real_images.size(0)

    # Update discriminator.
    opt_d.zero_grad(set_to_none=True)
    z = torch.randn(batch_size, latent_dim, 1, 1, device=device)
    with torch.no_grad():
        fake_for_d = G(z)

    real_logits = D(real_images)
    fake_logits = D(fake_for_d)
    d_loss = (
        F.softplus(-real_logits).mean()
        + F.softplus(fake_logits).mean()
    )
    d_loss.backward()
    opt_d.step()

    # Update generator; discriminator weights are fixed for this step.
    for parameter in D.parameters():
        parameter.requires_grad_(False)

    opt_g.zero_grad(set_to_none=True)
    z = torch.randn(batch_size, latent_dim, 1, 1, device=device)
    fake_for_g = G(z)
    generated_logits = D(fake_for_g)
    g_loss = F.softplus(-generated_logits).mean()
    g_loss.backward()
    opt_g.step()

    for parameter in D.parameters():
        parameter.requires_grad_(True)

    return {
        "d_loss": float(d_loss.detach()),
        "g_loss": float(g_loss.detach()),
        "real_score": float(real_logits.detach().mean()),
        "fake_score": float(fake_logits.detach().mean()),
    }
~~~

Trong bước cập nhật G, discriminator vẫn ở training mode nên các BatchNorm running statistics của D có thể được cập nhật khi xử lý ảnh giả. Một số dự án chọn freeze/update running statistics theo protocol riêng; cần giữ quy tắc nhất quán và ghi rõ.

### 13.3. Optimizer

DCGAN thường dùng Adam với learning rate khoảng $2\times10^{-4}$ và $\beta_1=0,5,\beta_2=0,999$ như một baseline tham khảo:

~~~python
opt_g = torch.optim.Adam(
    G.parameters(), lr=2e-4, betas=(0.5, 0.999)
)
opt_d = torch.optim.Adam(
    D.parameters(), lr=2e-4, betas=(0.5, 0.999)
)
~~~

Không xem đây là bộ hyperparameters tối ưu cho mọi dataset. Learning rate, betas, batch size, số lần cập nhật D/G và regularization cần được tune bằng validation/monitoring phù hợp.

### 13.4. Fixed latent vectors

Giữ một tập latent vectors cố định để tạo ảnh ở các checkpoint khác nhau:

~~~python
fixed_z = torch.randn(64, 128, 1, 1, device=device)

G.eval()
with torch.no_grad():
    preview = G(fixed_z)
G.train()
~~~

Fixed noise giúp quan sát cùng một latent point qua thời gian, phát hiện cấu trúc tiến bộ, artifact hoặc collapse. Ngoài fixed samples, vẫn cần tạo latent vectors mới để kiểm tra diversity.

### 13.5. Loss không phải metric chất lượng ảnh

GAN loss là tín hiệu tối ưu đối kháng, không phải thước đo trực tiếp chất lượng cảm nhận. Loss G/D có thể dao động khi hai mạng liên tục thích nghi. Không kết luận mô hình tốt hơn chỉ vì một loss thấp hơn.

Nên lưu:

- G/D losses và score trung bình real/fake.
- Gradient norms của G và D.
- Ảnh fixed-noise qua checkpoint.
- Ảnh từ latent samples mới.
- FID/KID hoặc metric phù hợp khi có protocol đáng tin cậy.
- Runtime, peak memory và số tham số.

## 14. Cân bằng năng lực generator và discriminator

### Discriminator quá mạnh

Dấu hiệu có thể gồm:

- Real/fake scores tách biệt rất nhanh.
- D loss gần 0 trong khi G loss cao hoặc gradient G yếu.
- Ảnh sinh không cải thiện qua nhiều bước.
- D học artifact nhỏ mà người xem khó nhận ra.

Hướng kiểm tra:

- Giảm channel/depth của D hoặc tăng capacity G có kiểm soát.
- Điều chỉnh learning rate hoặc số D updates mỗi G update.
- Dùng spectral normalization, data augmentation hoặc regularization phù hợp.
- Kiểm tra dữ liệu thật và preprocessing có nhất quán không.

### Discriminator quá yếu

Dấu hiệu có thể gồm:

- D không phân biệt được real/fake và scores ít thay đổi.
- Ảnh giả có thể trông sơ sài nhưng D vẫn cho score cao.
- G học texture cục bộ nhưng cấu trúc toàn cục yếu.

Có thể tăng receptive field, channels hoặc depth của D; cải thiện augmentations/regularization; hoặc thêm global branch nếu patch discriminator chỉ thấy texture cục bộ.

### Generator thiếu capacity

Nếu ảnh luôn thiếu chi tiết hoặc bố cục không đa dạng, kiểm tra:

- Latent dimension và latent injection.
- Số stage, channels và residual blocks.
- Upsampling method và output resolution.
- Generator normalization/activation.
- Có đường truyền đủ thông tin tới high-resolution stages không.

### Mode collapse

Mode collapse xảy ra khi generator tạo ít kiểu ảnh hoặc lặp lại một số pattern dù latent khác nhau. Đây không chỉ là vấn đề số channel. Cần xem diversity giữa nhiều latent samples, pairwise distances, nearest neighbors trong train set và phân bố class/attribute.

Các hướng thử gồm điều chỉnh objective/regularization, minibatch discrimination hoặc feature matching, augmentations và cân bằng G/D. Mỗi thay đổi cần đánh giá cả fidelity lẫn diversity.

## 15. Thiết kế kiến trúc theo loại dữ liệu ảnh

### Ảnh mặt và vật thể căn chỉnh

Nếu ảnh có bố cục tương đối ổn định, DCGAN hoặc residual generator có thể là baseline. Cần đủ receptive field để học hình dạng tổng thể và đủ high-resolution capacity để tái tạo texture/chi tiết.

### Ảnh tự nhiên đa dạng

Ảnh tự nhiên có nền, góc nhìn, tỷ lệ và cấu trúc đa dạng. Có thể cần generator sâu hơn, residual blocks, attention ở resolution thấp/trung bình và discriminator có global receptive field.

### Texture và ảnh cục bộ

Nếu mục tiêu là texture hoặc patch realism, PatchGAN hoặc multi-scale discriminator có thể phù hợp. Nhưng nếu cần ảnh có object layout rõ, nên bổ sung global discriminator hoặc conditioning để đánh giá cấu trúc.

### Image-to-image translation

Khi input là ảnh nguồn và output cần giữ spatial alignment, encoder-decoder generator với skip connections (ví dụ U-Net-like) có thể phù hợp. Discriminator có thể là PatchGAN để đánh giá texture cục bộ.

Đây là conditional translation, khác với unconditional generation từ latent vector. Không nên đánh đồng việc dùng skip connection từ input ảnh với generator GAN không điều kiện.

### Ảnh có resolution rất cao

Có thể dùng progressive stages, residual blocks, attention tiết kiệm, latent/style modulation và multi-scale discriminators. Cần theo dõi activation memory vì high-resolution feature maps là phần chi phí lớn.

## 16. Đánh giá kiến trúc sinh ảnh

### Fréchet Inception Distance

FID so sánh phân phối feature của ảnh thật và ảnh sinh trong một mạng feature pretrained. Với Gaussian approximation:

$$
\operatorname{FID}=
\|\mu_r-\mu_g\|_2^2+
\operatorname{Tr}\left(
\Sigma_r+\Sigma_g
-2(\Sigma_r\Sigma_g)^{1/2}
\right).
$$

FID thấp hơn thường được xem là tốt hơn trong cùng protocol, nhưng phụ thuộc feature extractor, số lượng samples, preprocessing và implementation. Không so sánh FID giữa các nghiên cứu nếu cách tính khác nhau.

### Kernel Inception Distance

KID dùng Maximum Mean Discrepancy trên feature embeddings và có thể có estimator không chệch theo protocol. KID cũng phụ thuộc feature extractor và số samples; cần báo implementation, sample count và preprocessing.

### Precision và recall cho generative models

Generative precision thường phản ánh mức độ ảnh sinh nằm gần manifold của dữ liệu thật (fidelity); generative recall phản ánh mức độ bao phủ các mode của dữ liệu thật (diversity/coverage). Các metric này bổ sung cho FID nhưng phụ thuộc cách ước lượng manifold và feature space.

### Đánh giá bằng người

Human evaluation có thể hữu ích khi metric tự động không phản ánh đúng mục tiêu. Cần định nghĩa:

- Nhiệm vụ người đánh giá: realism, preference, artifact detection hay condition adherence.
- Cách chọn và xáo trộn mẫu.
- Số người đánh giá và số lượt.
- Cách tổng hợp điểm và đo agreement.
- Cách tránh người đánh giá biết model identity.

### Đánh giá có điều kiện

Với conditional GAN, đo cả:

- Image realism.
- Class/attribute consistency.
- Spatial alignment với condition.
- Diversity trong cùng condition.
- Khả năng sinh đúng các điều kiện hiếm.

Một model có ảnh đẹp nhưng bỏ qua class condition vẫn không đạt mục tiêu conditional generation.

## 17. Bài tập tự luyện

### Bài A — Quy hoạch generator

Thiết kế bảng stage cho generator RGB 128×128 bắt đầu từ feature map 4×4. Đề xuất channel schedule, số lần upsample và output activation nếu ảnh thật được scale về [-1,1].

### Bài B — Tính shape

Một ConvTranspose2d nhận feature map 8×8, kernel 4, stride 2, padding 1, dilation 1, output padding 0. Tính output height/width. Nếu output channels là 64, shape tensor cho batch size 16 là gì?

### Bài C — Checkerboard

Một generator dùng transposed convolution kernel 3, stride 2 và tạo pattern ô vuông. Giải thích nguyên nhân có thể và đề xuất hai cách thay đổi kiến trúc để kiểm chứng.

### Bài D — Discriminator receptive field

Vì sao discriminator chỉ có receptive field nhỏ có thể đánh giá texture cục bộ tốt nhưng bỏ qua bố cục toàn ảnh? Đề xuất một thiết kế kết hợp local và global signals.

### Bài E — Conditional GAN

Một generator sinh ảnh theo 10 class labels nhưng thường bỏ qua class condition. Nêu hai cách đưa condition vào generator và một cách condition discriminator.

### Bài F — Output range

Ảnh thật được normalize về [-1,1], nhưng generator output dùng sigmoid. Vì sao mismatch này gây vấn đề? Cần điều chỉnh gì?

### Bài G — Đánh giá

Một GAN có FID tốt nhưng sinh ảnh lặp lại nhiều mẫu gần giống nhau. Metric hoặc kiểm tra nào giúp phát hiện vấn đề diversity?

### Đáp án tự đối chiếu

**A.** Có năm lần upsample: 4→8→16→32→64→128. Một schedule minh họa là 512→256→128→64→32 channels, rồi output 3 channels với Tanh. Có thể thay base channels theo memory và độ phức tạp ảnh.

**B.** $H_{\mathrm{out}}=(8-1)\times2-2+3+1=16$. Tensor có shape $[16,64,16,16]$.

**C.** Kernel 3 không chia hết cho stride 2 nên overlap có thể không đồng đều. Thử kernel 4/stride 2, hoặc nearest-neighbor upsample rồi Conv2d stride 1; giữ các yếu tố khác cố định để so sánh artifact.

**D.** Receptive field nhỏ chỉ nhìn một vùng ảnh nên khó kiểm tra quan hệ xa và bố cục. Có thể dùng global discriminator cùng PatchGAN/local discriminator hoặc tăng receptive field bằng depth/downsampling.

**E.** Nối class embedding với latent ở đầu generator; dùng conditional normalization/FiLM ở nhiều tầng. Với discriminator, dùng projection term giữa class embedding và image feature hoặc nối embedding với ảnh/feature.

**F.** Sigmoid tạo output trong [0,1], trong khi real images nằm trong [-1,1]. Discriminator có thể phân biệt chỉ dựa trên scale/range thay vì nội dung ảnh. Dùng Tanh hoặc đổi preprocessing và output transform sao cho hai miền khớp.

**G.** Dùng generative recall/precision-recall metrics, kiểm tra pairwise diversity và nearest-neighbor similarity giữa ảnh sinh, đồng thời so sánh coverage theo class/attribute. Chỉ FID không đủ để kết luận diversity.

## 18. Checklist thiết kế convolutional GAN

- [ ] Xác định resolution, channel count, color space và normalization của ảnh.
- [ ] Chọn latent prior, latent dimension và cách chiếu thành seed feature map.
- [ ] Lập bảng resolution/channel cho từng generator stage.
- [ ] Lập bảng downsampling/channel cho discriminator.
- [ ] Kiểm tra kernel, stride, padding, dilation và output padding bằng công thức shape.
- [ ] Chọn upsampling và kiểm tra checkerboard artifacts.
- [ ] Chọn normalization riêng cho generator và discriminator.
- [ ] Chọn activation và output activation khớp data range.
- [ ] Chọn initialization phù hợp architecture.
- [ ] Xác định receptive field và global/local discriminator needs.
- [ ] Với conditional GAN, đưa condition vào G và D theo cách kiểm tra được.
- [ ] Nếu dùng edge/multi-scale/patch branches, ghi rõ loss aggregation weights.
- [ ] Chọn GAN objective tương thích với output score và regularization.
- [ ] Kiểm tra shape và range bằng một batch giả lập trước training.
- [ ] Theo dõi G/D scores, losses, gradients và fixed-noise samples.
- [ ] Kiểm tra mode collapse bằng latent diversity và coverage.
- [ ] Đánh giá fidelity và diversity bằng protocol cố định.
- [ ] Chạy nhiều seeds và lưu checkpoint/config/data version.
- [ ] Báo parameter count, runtime, peak memory và resolution.

**Kết luận:** Kiến trúc tích chập cho GAN sinh ảnh cần quy hoạch đồng bộ generator và discriminator. Generator tăng resolution theo stage để chuyển latent thành cấu trúc ảnh; discriminator giảm resolution và mở rộng receptive field để đánh giá tính chân thực. Kernel/stride/padding, upsampling, normalization, activation, initialization, conditioning và loss đều ảnh hưởng chất lượng cũng như độ ổn định. Không chọn kiến trúc chỉ dựa trên số tham số hoặc GAN loss: cần kiểm tra shape, artifact, fidelity, diversity và chi phí bằng thực nghiệm có kiểm soát trong **AI_DEEP_LEARNING**.
