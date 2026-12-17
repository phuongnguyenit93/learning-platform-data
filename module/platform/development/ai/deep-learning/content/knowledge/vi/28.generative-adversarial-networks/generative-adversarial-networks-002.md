# Huấn luyện GAN cơ bản và luân phiên cập nhật hai mạng

Generative Adversarial Network (GAN) là một mô hình sinh dữ liệu gồm hai mạng nơ-ron được huấn luyện trong một trò chơi đối kháng. **Generator** tạo mẫu giả từ một vector nhiễu hoặc điều kiện đầu vào; **Discriminator** học phân biệt mẫu thật từ dữ liệu huấn luyện và mẫu do Generator tạo ra. Generator cải thiện bằng cách tạo mẫu khiến Discriminator khó nhận ra là giả.

GAN không tối ưu reconstruction của từng mẫu đầu vào như autoencoder. Mục tiêu cơ bản là làm cho phân phối dữ liệu sinh ra gần với phân phối dữ liệu thật. Vì hai mạng có mục tiêu cạnh tranh, việc cân bằng cập nhật, chọn loss và theo dõi quá trình huấn luyện là phần cốt lõi của thiết kế GAN.

Bài học thuộc chương **Mạng sinh đối kháng** của mô-đun **AI_DEEP_LEARNING**, nằm trong phạm vi thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị. Nội dung tập trung vào huấn luyện GAN cơ bản: xác định Generator và Discriminator, chọn hàm mục tiêu, cập nhật Discriminator trên dữ liệu thật/giả rồi cập nhật Generator qua Discriminator, cuối cùng theo dõi độ ổn định và chất lượng mẫu sinh. Ví dụ PyTorch minh họa trọn một vòng cập nhật luân phiên.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò và luồng dữ liệu của Generator (G) và Discriminator (D).
2. Phân biệt dữ liệu thật, dữ liệu sinh và latent noise.
3. Viết hàm mục tiêu minimax của GAN và diễn giải hai mục tiêu đối kháng.
4. Phân biệt minimax generator loss với non-saturating generator loss.
5. Giải thích cách cập nhật luân phiên D và G bằng backpropagation.
6. Chọn output layer và loss phù hợp, đặc biệt khi dùng logits với BCEWithLogitsLoss.
7. Nhận biết ảnh hưởng của latent dimension, kiến trúc, activation và normalization.
8. Triển khai một GAN cơ bản bằng PyTorch.
9. Nhận diện mode collapse, vanishing gradients, mất cân bằng và dao động khi huấn luyện.
10. Phân biệt GAN không điều kiện và conditional GAN.
11. Đánh giá mẫu sinh bằng metric, kiểm tra đa dạng và đánh giá trực quan.
12. Thiết kế thí nghiệm GAN có thể tái lập.

## 2. GAN học phân phối dữ liệu như thế nào?

### 2.1. Phân phối dữ liệu thật

Giả sử dữ liệu thật được lấy từ một phân phối chưa biết \(p_{\mathrm{data}}(x)\). Ví dụ, \(x\) có thể là ảnh khuôn mặt, âm thanh, đoạn văn bản hoặc cửa sổ chuỗi thời gian.

Mục tiêu sinh là học một phân phối \(p_g(x)\) có đặc điểm gần với phân phối dữ liệu thật. GAN tiếp cận bài toán bằng hai mạng:

- Generator \(G\) biến latent noise \(z\) thành mẫu sinh \(G(z)\).
- Discriminator \(D\) nhận một mẫu \(x\) và đưa ra score cho biết mẫu có giống dữ liệu thật hay không.

Latent noise thường được lấy từ một phân phối đơn giản, ví dụ:

\[
z\sim p_z(z)=\mathcal{N}(0,I)
\]

hoặc phân phối uniform trên một miền hữu hạn. Generator học phép biến đổi:

\[
G_{\theta}(z)=x_{\mathrm{fake}},
\]

trong đó \(\theta\) là tham số Generator.

### 2.2. Luồng dữ liệu

~~~text
                  Latent noise z
                        │
                        ▼
                 ┌─────────────┐
                 │ Generator G │
                 └──────┬──────┘
                        │
                        ▼
                 Fake sample G(z)
                        │
                        ├────────────────┐
                        │                │
Real sample x           │                │
      │                 │                │
      └──────────┬──────┘                │
                 ▼                       │
          ┌────────────────┐             │
          │ Discriminator D│◄────────────┘
          └───────┬────────┘
                  │
                  ▼
          Real/Fake score
                  │
                  ▼
        Adversarial objectives
           │              │
           ▼              ▼
        Update D        Update G
~~~

Trong bước cập nhật D, Generator tạo mẫu giả nhưng gradient không truyền ngược vào G. Trong bước cập nhật G, D được dùng như một hàm đánh giá có thể truyền gradient qua đầu vào giả để cập nhật G.

### 2.3. Discriminator không phải classifier đa lớp thông thường

Với GAN cơ bản, Discriminator thường là binary classifier:

\[
D(x)\in(0,1)
\]

được diễn giải là xác suất mẫu \(x\) thuộc dữ liệu thật trong thiết lập BCE tiêu chuẩn.

- \(D(x_{\mathrm{real}})\) nên gần 1.
- \(D(G(z))\) nên gần 0 khi cập nhật D.
- G muốn \(D(G(z))\) tăng lên khi cập nhật G.

Trong nhiều triển khai hiện đại, D trả về **logit** chưa qua sigmoid thay vì xác suất. Khi đó, hàm loss phải được chọn tương ứng.

### 2.4. Vì sao cần hai mạng?

Nếu chỉ có Generator và một loss cố định so với từng mẫu thật, mô hình có thể cần cặp input-target rõ ràng như autoencoder. GAN không yêu cầu mỗi mẫu giả phải ghép với một mẫu thật cụ thể. Discriminator cung cấp tín hiệu học từ sự khác biệt giữa hai phân phối.

Nếu chỉ có Discriminator mà không có Generator, ta chỉ có bộ phân loại thật/giả, không có cơ chế sinh mẫu mới. Hai mạng tạo thành một quá trình học cạnh tranh.

## 3. Generator: tạo mẫu từ latent noise

### 3.1. Input của Generator

Generator thường nhận vector latent:

\[
z\in\mathbb{R}^{d_z}.
\]

\(d_z\) là latent dimension. Ví dụ \(d_z=64\) hoặc 128. Đây là số chiều của noise input, không nhất thiết bằng số chiều của dữ liệu đầu ra.

Một latent vector khác thường tạo ra một mẫu khác:

\[
z_1\ne z_2
\quad\Rightarrow\quad
G(z_1)\ \text{có thể khác}\ G(z_2).
\]

Nếu Generator bỏ qua phần lớn latent dimensions, nhiều noise vectors có thể tạo ra các mẫu rất giống nhau; đây có thể là dấu hiệu latent usage kém hoặc mode collapse.

### 3.2. Cấu trúc Generator cho dữ liệu vector

Với dữ liệu vector có \(D\) feature, Generator có thể dùng các lớp fully connected:

~~~text
Noise z (latent_dim)
       │
   Linear + ReLU
       │
   Linear + ReLU
       │
   Linear + Tanh
       │
Generated vector (D features)
~~~

Output activation phụ thuộc miền giá trị dữ liệu:

- Tanh thường dùng khi dữ liệu đã được scale về [-1,1].
- Sigmoid có thể dùng khi target nằm trong [0,1].
- Linear output phù hợp khi dữ liệu liên tục không bị giới hạn trong một khoảng cố định.

Không chọn activation chỉ theo thói quen. Nếu output bị giới hạn nhưng dữ liệu thật nằm ngoài miền đó, Generator không thể biểu diễn đầy đủ phân phối cần học.

### 3.3. Cấu trúc Generator cho ảnh

DCGAN là một thiết kế kinh điển dùng convolutional layers:

~~~text
Latent vector z
      │
Linear / reshape to feature map
      │
Transposed Conv + BatchNorm + ReLU
      │
Transposed Conv + BatchNorm + ReLU
      │
Transposed Conv + Tanh
      │
Generated image
~~~

Generator thường tăng dần chiều cao/rộng và giảm số kênh feature. Batch normalization có thể giúp ổn định phân phối activation trong một số kiến trúc, nhưng không phải cấu hình bắt buộc cho mọi GAN.

Có thể dùng upsampling kết hợp convolution thay cho transposed convolution. Cách này có thể giúp kiểm soát checkerboard artifacts, nhưng cần kiểm tra thực nghiệm.

### 3.4. Generator cho dữ liệu khác

Cùng nguyên tắc latent-to-sample có thể triển khai với cấu trúc theo miền:

- Âm thanh: 1D convolution, neural vocoder hoặc mô hình sinh waveform/spectrogram.
- Văn bản: decoder sinh token tuần tự hoặc kiến trúc chuyên biệt cho chuỗi rời rạc.
- Chuỗi thời gian: temporal convolution, recurrent network hoặc Transformer decoder.
- Đồ thị: sinh node/edge hoặc adjacency theo một quy tắc có cấu trúc.

Không thể áp dụng nguyên xi một Generator ảnh cho văn bản hay đồ thị. Cần xác định kiểu dữ liệu, cấu trúc đầu ra, tính rời rạc/liên tục và cách lấy mẫu hợp lệ.

## 4. Discriminator: phân biệt thật và giả

### 4.1. Input và output

Discriminator nhận một mẫu trong cùng không gian dữ liệu với mẫu thật:

\[
D_{\phi}(x)\in\mathbb{R}
\]

nếu trả về logit, hoặc \(D_{\phi}(x)\in(0,1)\) nếu trả về xác suất sau sigmoid. \(\phi\) là tham số Discriminator.

Với BCE, D học hai mục tiêu:

\[
D(x_{\mathrm{real}})\rightarrow 1,
\qquad
D(x_{\mathrm{fake}})\rightarrow 0.
\]

### 4.2. Cấu trúc Discriminator cho vector

~~~text
Input vector (D features)
       │
   Linear + LeakyReLU
       │
   Linear + LeakyReLU
       │
   Linear (one logit)
       │
Real/Fake score
~~~

Discriminator thường dùng LeakyReLU để giữ gradient khi activation âm. Output cuối là một logit cho mỗi mẫu trong batch.

Nếu dùng BCEWithLogitsLoss, không thêm sigmoid ở cuối mạng. Hàm loss tự kết hợp sigmoid và binary cross-entropy theo cách ổn định số học.

### 4.3. Cấu trúc Discriminator cho ảnh

~~~text
Input image
    │
Conv + LeakyReLU
    │
Conv + Normalization + LeakyReLU
    │
Conv + LeakyReLU
    │
Flatten / global pooling
    │
Linear (one logit)
    │
Real/Fake score
~~~

D cần đủ năng lực nhận ra khác biệt giữa dữ liệu thật và giả. Nếu D quá yếu, G có thể nhận tín hiệu gradient kém chất lượng. Nếu D học quá nhanh và phân biệt giả gần như hoàn hảo ngay từ đầu, G có thể nhận gradient yếu trong minimax formulation.

### 4.4. Không để Discriminator trở thành đường tắt

D có thể học các dấu hiệu giả dễ nhận như:

- Khác biệt về scale hoặc normalization.
- Padding hoặc artifact ở biên.
- Metadata hoặc thứ tự dữ liệu bị lệch.
- Khác biệt preprocessing giữa real và fake.
- Dấu vết nhân tạo không phản ánh cấu trúc semantic.

Nếu real và fake đi qua pipeline tiền xử lý khác nhau, D có thể phân biệt bằng artifact của pipeline thay vì chất lượng mẫu. Cần đảm bảo hai nguồn được biểu diễn và chuẩn hóa nhất quán.

## 5. Hàm mục tiêu minimax của GAN

### 5.1. Objective gốc

GAN tiêu chuẩn có hàm giá trị:

\[
\boxed{
\min_G\max_D V(D,G)
=
\mathbb{E}_{x\sim p_{\mathrm{data}}}
[\log D(x)]
+
\mathbb{E}_{z\sim p_z}
[\log(1-D(G(z)))]
}
\]

Discriminator tối đa hóa objective:

- Tăng \(\log D(x)\) với mẫu thật.
- Tăng \(\log(1-D(G(z)))\) với mẫu giả.

Generator tối thiểu hóa objective để làm Discriminator khó phân biệt mẫu giả.

### 5.2. Diễn giải hai vế

Vế dữ liệu thật:

\[
\mathbb{E}_{x\sim p_{\mathrm{data}}}[\log D(x)]
\]

khuyến khích D gán score cao cho dữ liệu thật.

Vế dữ liệu giả:

\[
\mathbb{E}_{z\sim p_z}[\log(1-D(G(z)))]
\]

khuyến khích D gán score thấp cho mẫu do G tạo ra.

Khi D cập nhật, cả hai vế đều hướng tới phân biệt thật và giả. Khi G cập nhật theo minimax objective, G tìm cách làm vế thứ hai khó tối ưu cho D.

### 5.3. Ý nghĩa cân bằng lý tưởng

Trong trường hợp lý tưởng, nếu phân phối sinh trùng với phân phối thật:

\[
p_g(x)=p_{\mathrm{data}}(x),
\]

Discriminator không thể phân biệt nguồn dữ liệu chỉ từ mẫu \(x\). Với prior cân bằng giữa real và fake, nghiệm tối ưu có:

\[
D^*(x)=\frac{1}{2}.
\]

Đây là mô tả lý thuyết, không phải tiêu chí duy nhất để kết luận một GAN thực tế đã hội tụ. D có output gần 0.5 có thể do D quá yếu, lỗi implementation hoặc mất cân bằng huấn luyện, chứ không nhất thiết do phân phối sinh đã tốt.

### 5.4. Discriminator tối ưu khi Generator cố định

Với Generator cố định, nghiệm tối ưu của Discriminator trong GAN gốc là:

\[
D^*(x)=
\frac{p_{\mathrm{data}}(x)}
{p_{\mathrm{data}}(x)+p_g(x)}.
\]

Nếu hai phân phối giống nhau, tỷ lệ này bằng 1/2. Nếu tại một vùng dữ liệu, mật độ thật lớn hơn mật độ sinh, D tối ưu sẽ có xu hướng đánh giá vùng đó là thật hơn.

Kết quả này giải thích vì sao D học tín hiệu về sự khác biệt giữa hai phân phối. Tuy nhiên, trong thực tế D là mạng hữu hạn, được tối ưu bằng số bước hữu hạn và có thể không đạt nghiệm tối ưu.

## 6. Generator loss: minimax và non-saturating

### 6.1. Minimax generator loss

Theo objective gốc, G tối thiểu hóa:

\[
\mathcal{L}^{G}_{\mathrm{minimax}}
=
\mathbb{E}_{z\sim p_z}
[\log(1-D(G(z)))].
\]

Ở giai đoạn đầu, D có thể phân biệt mẫu giả rất tốt, khiến \(D(G(z))\) gần 0. Khi đó gradient của biểu thức minimax qua sigmoid có thể rất nhỏ, làm G học chậm.

### 6.2. Non-saturating generator loss

Một lựa chọn phổ biến là thay mục tiêu của G bằng:

\[
\boxed{
\mathcal{L}^{G}_{\mathrm{NS}}
=
-\mathbb{E}_{z\sim p_z}
[\log D(G(z))]
}
\]

G vẫn muốn D đánh giá mẫu giả là thật, nhưng gradient thường mạnh hơn khi D đang phân biệt tốt.

Đây là thay đổi objective tối ưu của G trong thực hành, không phải thay đổi mục tiêu cuối cùng của trò chơi. Discriminator vẫn được huấn luyện để phân biệt real và fake.

### 6.3. Discriminator BCE loss

Với real target bằng 1 và fake target bằng 0:

\[
\mathcal{L}_D
=
-\mathbb{E}_{x\sim p_{\mathrm{data}}}\log D(x)
-\mathbb{E}_{z\sim p_z}\log(1-D(G(z))).
\]

Khi D trả về logits, có thể dùng BCEWithLogitsLoss trên logits real với target 1 và logits fake với target 0.

### 6.4. Generator BCE loss

Với non-saturating loss, fake sample được gán target 1 trong bước cập nhật G:

\[
\mathcal{L}_G
=
-\mathbb{E}_{z\sim p_z}\log D(G(z)).
\]

Trong code BCEWithLogitsLoss, ta truyền logits của fake samples và target toàn 1. Không cần tạo nhãn thật cho mẫu sinh trong dataset; nhãn 1 ở đây thể hiện mục tiêu mà G muốn D dự đoán.

## 7. Một số họ adversarial loss khác

BCE/minimax là điểm bắt đầu dễ hiểu, nhưng không phải lựa chọn duy nhất. Các họ loss khác thay đổi cách đo khác biệt và tín hiệu gradient.

### 7.1. Hinge loss

Một dạng hinge discriminator loss:

\[
\mathcal{L}_D
=
\mathbb{E}_{x\sim p_{\mathrm{data}}}
[\max(0,1-D(x))]
+
\mathbb{E}_{z\sim p_z}
[\max(0,1+D(G(z)))].
\]

Generator thường tối thiểu hóa:

\[
\mathcal{L}_G=-\mathbb{E}_{z\sim p_z}[D(G(z))].
\]

Trong thiết lập này, D thường được gọi là critic/score network. Hinge loss được dùng trong một số GAN hiện đại và thường kết hợp với regularization phù hợp.

### 7.2. Wasserstein GAN

Wasserstein GAN thay binary classification objective bằng việc học một critic score và tối ưu xấp xỉ Earth Mover's distance (Wasserstein-1 distance) giữa phân phối thật và phân phối sinh.

Một dạng objective critic:

\[
\max_D
\mathbb{E}_{x\sim p_{\mathrm{data}}}[D(x)]
-
\mathbb{E}_{z\sim p_z}[D(G(z))].
\]

Generator tối thiểu hóa:

\[
\mathcal{L}_G
=
-\mathbb{E}_{z\sim p_z}[D(G(z))].
\]

Critic không có sigmoid và score không được diễn giải như xác suất thật/giả. Để có cơ sở Wasserstein, critic phải thỏa điều kiện 1-Lipschitz.

### 7.3. Gradient penalty

WGAN-GP dùng gradient penalty để khuyến khích critic thỏa điều kiện Lipschitz:

\[
\mathcal{L}_{\mathrm{GP}}
=
\lambda
\mathbb{E}_{\tilde{x}}
\left(
\|\nabla_{\tilde{x}}D(\tilde{x})\|_2-1
\right)^2.
\]

\(\tilde{x}\) thường được lấy trên các đoạn nội suy giữa real sample và fake sample. Critic loss thường gồm negative Wasserstein estimate cộng gradient penalty.

Gradient penalty không phải một BCE term và không nên thêm tùy tiện vào GAN BCE mà không có mục tiêu rõ ràng.

### 7.4. So sánh ở mức khái quát

| Objective | Output D/critic | Generator loss thường dùng | Lưu ý |
|---|---|---|---|
| Original minimax | Probability | \(\mathbb{E}[\log(1-D(G(z)))]\) | Có thể bão hòa gradient |
| Non-saturating BCE | Logit hoặc probability | BCE target 1 cho fake | Phổ biến, dễ triển khai |
| Hinge GAN | Score không xác suất | \(-\mathbb{E}[D(G(z))]\) | Cần cấu hình phù hợp |
| WGAN | Critic score | \(-\mathbb{E}[D(G(z))]\) | Cần điều kiện Lipschitz |
| WGAN-GP | Critic score | Như WGAN | Dùng gradient penalty |

Không trộn công thức giữa các họ loss. Ví dụ, WGAN critic không dùng sigmoid + BCE; WGAN-GP cần gradient penalty và hệ số tương ứng.

## 8. Huấn luyện luân phiên Generator và Discriminator

### 8.1. Một vòng cập nhật

Một vòng huấn luyện GAN cơ bản gồm:

1. Lấy batch dữ liệu thật.
2. Lấy latent noise và sinh batch giả.
3. Cập nhật D bằng real và fake samples.
4. Giữ nguyên D trong bước cập nhật G.
5. Sinh hoặc sử dụng fake samples có gradient qua G.
6. Cập nhật G để D đánh giá fake là real.
7. Lặp lại qua các batch và epochs.

~~~text
Sample real batch ──────────────────┐
                                    ▼
Sample noise z → Generator → fake ─► Discriminator
                                    │
                                    ▼
                           Discriminator loss
                                    │
                                    ▼
                              Update D
                                    │
                                    ▼
Sample noise z → Generator → fake ─► Discriminator (D frozen)
                                    │
                                    ▼
                              Generator loss
                                    │
                                    ▼
                              Update G
~~~

### 8.2. Vì sao phải detach fake khi cập nhật D?

Trong bước D, mục tiêu chỉ cập nhật Discriminator. Dùng:

~~~python
fake = generator(noise)
fake_logits = discriminator(fake.detach())
~~~

detach() ngắt graph gradient giữa fake sample và Generator. Dùng cách này để gradient không đi vào G khi optimizer D cập nhật.

### 8.3. Vì sao không detach khi cập nhật G?

Trong bước G, cần gradient từ loss qua Discriminator về fake sample rồi về Generator:

\[
\mathcal{L}_G
\rightarrow D(G(z))
\rightarrow G(z)
\rightarrow \theta.
\]

Nếu detach fake trong bước này, gradient không thể cập nhật Generator. Có thể đóng băng tham số D bằng cách đặt requires_grad=False cho D trong lượt G, nhưng vẫn cần gradient theo input fake.

### 8.4. Tỷ lệ cập nhật D và G

Một số thiết lập cập nhật D một lần rồi G một lần. Thiết lập khác cập nhật D nhiều lần cho mỗi lần G, đặc biệt trong WGAN.

Không có tỷ lệ tối ưu chung. Nếu D quá yếu, G nhận tín hiệu không đủ phân biệt. Nếu D quá mạnh, G có thể nhận gradient kém hoặc quá trình mất cân bằng. Cần theo dõi chất lượng mẫu và loss curves, sau đó thử thay đổi tỷ lệ cập nhật có kiểm soát.

### 8.5. Optimizer và learning rate

Adam thường được dùng cho GAN. Một cấu hình thường gặp trong một số kiến trúc DCGAN là learning rate nhỏ và beta1 thấp hơn mặc định; đây chỉ là điểm khởi đầu thực nghiệm, không phải quy tắc phổ quát.

Cần ghi:

- Optimizer riêng cho G và D.
- Learning rate của từng mạng.
- Adam betas hoặc momentum.
- Batch size.
- Số bước D/G mỗi vòng.
- Kiểu normalization.
- Loss family và mọi regularization.

## 9. Cài đặt GAN fully connected bằng PyTorch

Ví dụ dưới đây sinh vector liên tục có \(D=20\) chiều. Dữ liệu thật được giả định đã scale về [-1,1], vì Generator dùng Tanh. Discriminator trả logits, không dùng sigmoid cuối mạng.

### 9.1. Định nghĩa Generator

~~~python
import torch
import torch.nn as nn


class Generator(nn.Module):
    def __init__(self, latent_dim=32, output_dim=20):
        super().__init__()

        self.net = nn.Sequential(
            nn.Linear(latent_dim, 64),
            nn.ReLU(),
            nn.Linear(64, 128),
            nn.ReLU(),
            nn.Linear(128, output_dim),
            nn.Tanh(),
        )

    def forward(self, z):
        return self.net(z)


generator = Generator(latent_dim=32, output_dim=20)
~~~

### 9.2. Định nghĩa Discriminator

~~~python
class Discriminator(nn.Module):
    def __init__(self, input_dim=20):
        super().__init__()

        self.net = nn.Sequential(
            nn.Linear(input_dim, 128),
            nn.LeakyReLU(0.2),
            nn.Linear(128, 64),
            nn.LeakyReLU(0.2),
            nn.Linear(64, 1),
        )

    def forward(self, x):
        return self.net(x)


discriminator = Discriminator(input_dim=20)
~~~

Output shape của D là [batch_size, 1]. Giá trị này là logit. Khi dùng BCEWithLogitsLoss, không thêm sigmoid ở cuối Discriminator.

### 9.3. Một vòng train

~~~python
import torch
import torch.nn as nn


device = "cuda" if torch.cuda.is_available() else "cpu"

latent_dim = 32
generator = generator.to(device)
discriminator = discriminator.to(device)

criterion = nn.BCEWithLogitsLoss()

optimizer_g = torch.optim.Adam(
    generator.parameters(),
    lr=2e-4,
    betas=(0.5, 0.999),
)

optimizer_d = torch.optim.Adam(
    discriminator.parameters(),
    lr=2e-4,
    betas=(0.5, 0.999),
)


def train_step(real_samples):
    real_samples = real_samples.to(device).float()
    batch_size = real_samples.size(0)

    # 1. Sinh fake samples.
    noise = torch.randn(batch_size, latent_dim, device=device)
    fake_samples = generator(noise)

    # 2. Cập nhật Discriminator.
    optimizer_d.zero_grad(set_to_none=True)

    real_logits = discriminator(real_samples)
    fake_logits = discriminator(fake_samples.detach())

    real_targets = torch.ones_like(real_logits)
    fake_targets = torch.zeros_like(fake_logits)

    loss_d_real = criterion(real_logits, real_targets)
    loss_d_fake = criterion(fake_logits, fake_targets)
    loss_d = loss_d_real + loss_d_fake

    loss_d.backward()
    optimizer_d.step()

    # 3. Cập nhật Generator qua Discriminator đã cập nhật.
    optimizer_g.zero_grad(set_to_none=True)

    for parameter in discriminator.parameters():
        parameter.requires_grad_(False)

    fake_logits_for_g = discriminator(fake_samples)
    generator_targets = torch.ones_like(fake_logits_for_g)
    loss_g = criterion(fake_logits_for_g, generator_targets)

    loss_g.backward()
    optimizer_g.step()

    for parameter in discriminator.parameters():
        parameter.requires_grad_(True)

    return {
        "loss_d": float(loss_d.detach().cpu()),
        "loss_g": float(loss_g.detach().cpu()),
    }
~~~

Đoạn mã giả định real_samples đã có cùng số feature và range [-1,1] với output của Generator. Nếu dữ liệu có range khác, cần đổi preprocessing hoặc output activation. Đây là một train step minh họa; dự án thật cần epoch loop, validation protocol, checkpoint và logging.

### 9.4. Huấn luyện qua DataLoader

~~~python
num_epochs = 100

for epoch in range(num_epochs):
    generator.train()
    discriminator.train()

    d_losses = []
    g_losses = []

    for batch in train_loader:
        # Dataset vector có thể trả (features, label).
        real_samples = batch[0] if isinstance(batch, (tuple, list)) else batch
        metrics = train_step(real_samples)

        d_losses.append(metrics["loss_d"])
        g_losses.append(metrics["loss_g"])

    mean_d = sum(d_losses) / max(len(d_losses), 1)
    mean_g = sum(g_losses) / max(len(g_losses), 1)

    print(
        f"epoch={epoch + 1} "
        f"loss_d={mean_d:.4f} "
        f"loss_g={mean_g:.4f}"
    )
~~~

GAN loss không nhất thiết giảm đều như loss của một mô hình supervised đơn. Generator và Discriminator liên tục thay đổi mục tiêu của nhau. Vì vậy, không nên kết luận mô hình tốt chỉ vì một loss giảm hoặc đạt một giá trị cụ thể.

### 9.5. Sinh mẫu sau huấn luyện

~~~python
generator.eval()

with torch.no_grad():
    noise = torch.randn(16, latent_dim, device=device)
    generated_samples = generator(noise)

print(generated_samples.shape)
~~~

Nếu dữ liệu đã scale trước huấn luyện, cần inverse transform để đưa mẫu về đơn vị gốc. Không bỏ qua preprocessing khi diễn giải hoặc xuất mẫu.

## 10. Conditional GAN

### 10.1. Ý tưởng

GAN không điều kiện lấy mẫu chỉ từ noise:

\[
x_{\mathrm{fake}}=G(z).
\]

Conditional GAN (cGAN) thêm điều kiện \(c\), ví dụ class label, thuộc tính, văn bản hoặc tín hiệu đầu vào:

\[
x_{\mathrm{fake}}=G(z,c).
\]

Discriminator cũng nhận điều kiện:

\[
D(x,c).
\]

Generator phải tạo mẫu vừa giống dữ liệu thật vừa phù hợp điều kiện. Discriminator phân biệt real/fake trong bối cảnh điều kiện tương ứng.

### 10.2. Ví dụ theo nhãn lớp

Với ảnh chữ số, điều kiện có thể là class label từ 0 đến 9. Có thể:

- One-hot encode label rồi nối với noise.
- Dùng embedding cho label.
- Ghép embedding vào feature map.
- Dùng projection discriminator để kết hợp class embedding với feature của ảnh.

Khi huấn luyện, real image phải đi cùng label đúng; fake image phải được sinh từ label đã chọn. Nếu ghép sai label, mô hình có thể học điều kiện không nhất quán.

### 10.3. Conditional objective

Một dạng objective:

\[
\min_G\max_D
\mathbb{E}_{(x,c)\sim p_{\mathrm{data}}}
[\log D(x,c)]
+
\mathbb{E}_{z\sim p_z,c\sim p(c)}
[\log(1-D(G(z,c),c))].
\]

Cần lấy điều kiện \(c\) theo phân phối mục tiêu. Nếu sampling labels lệch với cách triển khai, chất lượng sinh theo từng lớp có thể không đồng đều.

## 11. Đánh giá GAN

### 11.1. Không chỉ nhìn loss

GAN không có một reconstruction target duy nhất cho từng latent noise, nên không thể đánh giá đầy đủ bằng pixel-wise reconstruction loss như autoencoder.

Cần xem nhiều khía cạnh:

- **Quality:** mẫu sinh có giống dữ liệu thật không?
- **Diversity:** Generator có tạo được nhiều kiểu mẫu không?
- **Coverage:** Generator có bỏ sót mode của phân phối thật không?
- **Condition fidelity:** với cGAN, mẫu có tuân theo điều kiện không?
- **Memorization:** Generator có ghi nhớ hoặc sao chép mẫu train không?

Một Generator có thể tạo vài mẫu rất đẹp nhưng lặp lại cùng một kiểu. Chỉ kiểm tra một số ảnh tốt nhất sẽ che giấu mode collapse.

### 11.2. Fréchet Inception Distance (FID)

FID so sánh phân phối feature của ảnh thật và ảnh sinh trong một không gian feature được trích xuất từ mạng pretrained. Dạng công thức:

\[
FID=
\|\mu_r-\mu_g\|_2^2
+
\operatorname{Tr}
\left(
\Sigma_r+\Sigma_g
-2(\Sigma_r\Sigma_g)^{1/2}
\right).
\]

\(\mu_r,\Sigma_r\) là mean/covariance của feature ảnh thật; \(\mu_g,\Sigma_g\) tương ứng với ảnh sinh. FID thấp hơn thường được xem là tốt hơn trong cùng protocol.

FID phụ thuộc feature extractor, preprocessing, độ phân giải và số lượng mẫu. Không so trực tiếp các con số FID nếu pipeline khác nhau. Feature Inception được huấn luyện trên ảnh tự nhiên có thể không phù hợp với ảnh y tế, ảnh vệ tinh hoặc dữ liệu chuyên ngành; cần chọn feature representation phù hợp miền.

### 11.3. Inception Score (IS)

Inception Score sử dụng phân phối dự đoán lớp của classifier pretrained để xem ảnh sinh có prediction confident và đa dạng giữa các lớp hay không. IS không cần tập real samples làm đối chiếu trực tiếp.

Hạn chế:

- Không đo trực tiếp khoảng cách với phân phối dữ liệu thật.
- Phụ thuộc classifier và ontology của classifier.
- Có thể bỏ sót mode hoặc đánh giá sai miền dữ liệu.
- Không thay thế kiểm tra fidelity và coverage.

### 11.4. Precision và recall cho generative models

Một số protocol ước lượng:

- Precision: mẫu sinh nằm gần vùng manifold của dữ liệu thật đến mức nào.
- Recall: phân phối sinh bao phủ được bao nhiêu vùng của dữ liệu thật.

Hai đại lượng bổ sung cho nhau. Precision cao nhưng recall thấp có thể cho thấy mẫu đẹp nhưng thiếu đa dạng; recall cao nhưng precision thấp có thể cho thấy bao phủ rộng nhưng nhiều mẫu kém chất lượng.

### 11.5. Đánh giá theo miền và con người

Với âm thanh, có thể dùng metric perceptual hoặc metric theo tác vụ, cùng nghe đánh giá có kiểm soát. Với văn bản, cần đánh giá tính mạch lạc, tính đa dạng, độ đúng điều kiện và các lỗi ngữ nghĩa. Với chuỗi thời gian, xem phân phối, autocorrelation, seasonality, extreme events và tính hợp lệ miền.

Human evaluation nên có protocol rõ: câu hỏi, số người đánh giá, cách random hóa mẫu, tiêu chí và độ đồng thuận. Không chỉ chọn mẫu đẹp để đưa cho người đánh giá.

## 12. Các vấn đề thường gặp khi huấn luyện GAN

### 12.1. Mode collapse

Mode collapse xảy ra khi Generator chỉ tạo một số kiểu mẫu hạn chế dù latent noise thay đổi. Discriminator có thể bị đánh lừa bởi một nhóm mẫu lặp lại, khiến Generator không học bao phủ đầy đủ phân phối.

Dấu hiệu:

- Nhiều noise vectors cho output gần giống nhau.
- Độ đa dạng mẫu thấp.
- Một số lớp/kiểu dữ liệu không xuất hiện.
- Chất lượng mẫu thay đổi mạnh theo checkpoint.

Hướng điều tra:

- Xem grid mẫu từ fixed noise và random noise.
- Kiểm tra diversity theo latent interpolation hoặc feature space.
- Điều chỉnh cân bằng G/D.
- Thử objective hoặc regularization phù hợp.
- Kiểm tra data imbalance và preprocessing.

### 12.2. Vanishing gradients

Nếu D phân biệt real/fake quá dễ trong GAN minimax, G có thể nhận gradient rất nhỏ. Non-saturating loss là một cách phổ biến để cải thiện tín hiệu gradient của G.

Cần phân biệt vanishing gradients với learning rate thấp, lỗi detach, output activation bão hòa hoặc D/G không được cập nhật đúng.

### 12.3. Discriminator quá mạnh hoặc quá yếu

D quá mạnh có thể làm G khó cải thiện. D quá yếu có thể đưa ra score gần như ngẫu nhiên và không cung cấp tín hiệu hữu ích.

Theo dõi:

- Loss D trên real và fake riêng biệt.
- Accuracy D nếu dùng probability/logit threshold phù hợp.
- Gradient norm của G và D.
- Chất lượng và độ đa dạng mẫu qua checkpoint.
- Tốc độ thay đổi loss và score theo thời gian.

Không có một tỷ lệ loss hoặc accuracy duy nhất xác nhận cân bằng. Phải kết hợp log với mẫu sinh.

### 12.4. Dao động và không hội tụ ổn định

GAN là bài toán tối ưu hai người chơi; cập nhật một mạng làm thay đổi objective của mạng kia. Vì vậy, loss có thể dao động hoặc mô hình thay đổi chất lượng giữa các checkpoint.

Các yếu tố cần thử có kiểm soát:

- Learning rate riêng cho G và D.
- Số bước cập nhật D/G.
- Optimizer và betas.
- Batch size.
- Normalization.
- Loss family và regularization.

Thay một nhóm nhỏ biến mỗi lần và lưu seed/checkpoint để hiểu nguyên nhân.

### 12.5. Artifacts trong mẫu sinh

Ảnh có thể có checkerboard artifacts do transposed convolution hoặc cấu trúc upsampling. Âm thanh có thể có spectral artifacts; chuỗi thời gian có thể mất autocorrelation hoặc tạo giá trị ngoài miền hợp lệ.

Cần đánh giá mẫu theo đặc tính miền thay vì chỉ xem output tensor có shape đúng.

### 12.6. Memorization

GAN có thể ghi nhớ một số mẫu training, nhất là khi dữ liệu ít hoặc mô hình lớn. So sánh nearest neighbors giữa generated samples và training samples trong feature space hoặc miền gốc có thể giúp phát hiện mẫu sinh quá giống dữ liệu train.

Cần có test set độc lập và xem xét quyền sử dụng dữ liệu. FID thấp không chứng minh mô hình không memorization.

## 13. Các lỗi triển khai thường gặp

**Dùng sigmoid ở cuối D rồi lại dùng BCEWithLogitsLoss.** BCEWithLogitsLoss nhận logits; bỏ sigmoid cuối D.

**Quên detach fake trong bước D.** Khi cập nhật D, dùng fake.detach() để không tạo gradient cho G.

**Detach fake trong bước G.** Điều này cắt gradient về Generator; bước G cần fake có computation graph.

**Cập nhật optimizer sai mạng.** D step chỉ gọi optimizer D; G step chỉ gọi optimizer G. Kiểm tra tham số nào thực sự được cập nhật.

**Không cân bằng range dữ liệu và output activation.** Nếu G dùng tanh, dữ liệu thật cần được scale tương thích [-1,1].

**Dùng cùng nhãn mục tiêu cho hai bước.** D nhận real target 1, fake target 0; G muốn fake được D đánh giá là 1 trong non-saturating BCE.

**Chỉ xem một sample.** Một mẫu đẹp không chứng minh đa dạng hoặc coverage. Lưu fixed-noise grid qua epochs và sinh thêm noise ngẫu nhiên.

**So sánh FID khác protocol.** Phải giữ cùng preprocessing, feature extractor, resolution và sample count.

**Chọn checkpoint bằng test set.** Chọn trên validation hoặc protocol phát triển; giữ test cho đánh giá cuối.

**Bỏ qua điều kiện của cGAN.** Real và fake phải ghép đúng condition; nếu không, objective học sai quan hệ điều kiện.

**Trộn loss giữa GAN và WGAN.** BCE, hinge và Wasserstein có output semantics và regularization khác nhau; không trộn từng phần công thức tùy tiện.

## 14. Bài tập thực hành

### Bài 1. Xác định vai trò của hai mạng

Một GAN nhận noise 64 chiều và sinh ảnh 32×32×3. Discriminator nhận ảnh và trả một logit.

1. Generator nhận input nào và tạo output nào?
2. Discriminator nhận input nào?
3. Vì sao D trả logit có thể dùng BCEWithLogitsLoss?
4. Tại sao G không được cập nhật trong bước D?

### Bài 2. Diễn giải minimax objective

Viết objective:

\[
\min_G\max_D
\mathbb{E}_{x\sim p_{\mathrm{data}}}[\log D(x)]
+
\mathbb{E}_{z\sim p_z}[\log(1-D(G(z)))].
\]

Giải thích mỗi vế tác động lên D như thế nào và G tìm cách thay đổi phân phối sinh ra sao.

### Bài 3. Chọn generator loss

Ở giai đoạn đầu, D phân biệt fake rất tốt và \(D(G(z))\) gần 0. So sánh minimax generator loss với non-saturating generator loss. Vì sao non-saturating thường được chọn trong thực hành?

### Bài 4. Tìm lỗi trong train step

Một đoạn code cập nhật D dùng D(G(z)) không detach. Bước G sau đó cũng dùng D(G(z).detach()).

1. Hai lỗi gradient là gì?
2. Sửa cách dùng detach ở từng bước.
3. Mạng nào được optimizer cập nhật trong mỗi bước?

### Bài 5. Chẩn đoán mode collapse

Một Generator sinh 1.000 ảnh nhưng chỉ có khoảng 20 kiểu ảnh gần giống nhau. FID không quá cao trên một tập nhỏ.

1. Vì sao FID đơn lẻ chưa đủ?
2. Đề xuất cách kiểm tra diversity và coverage.
3. Nêu ba hướng điều tra hoặc điều chỉnh.

### Bài 6. Thiết kế conditional GAN

Bạn muốn sinh ảnh chữ số theo nhãn từ 0 đến 9. Hãy mô tả cách đưa label vào G và D, cách ghép real/fake với label và cách đánh giá condition fidelity.

### Gợi ý tự đối chiếu

**Bài 1.**

Generator nhận latent noise 64 chiều và tạo tensor ảnh 32×32×3. Discriminator nhận ảnh thật hoặc ảnh sinh và trả logit cho mỗi mẫu. BCEWithLogitsLoss kết hợp sigmoid với BCE ổn định số học. D step chỉ tối ưu D, vì mục tiêu bước đó là cải thiện bộ phân biệt.

**Bài 2.**

Vế thứ nhất tăng khi D gán score cao cho real. Vế thứ hai tăng khi D gán score thấp cho fake. D tối đa hóa cả hai để phân biệt. G tối thiểu hóa objective gốc nhằm làm mẫu sinh khiến D khó phân biệt; ở thực hành thường dùng non-saturating loss để cải thiện gradient.

**Bài 3.**

Minimax loss dùng log(1-D(G(z))); khi D(G(z)) gần 0, sigmoid có thể làm gradient của G yếu. Non-saturating loss dùng -log D(G(z)), tạo tín hiệu học mạnh hơn trong tình huống này, trong khi vẫn khuyến khích D đánh giá fake là real.

**Bài 4.**

D step nên dùng D(G(z).detach()) để gradient không đi vào G. G step phải dùng D(G(z)) không detach để gradient truyền về G. D optimizer chỉ cập nhật D; G optimizer chỉ cập nhật G. Khi cập nhật G có thể đóng băng tham số D nhưng vẫn truyền gradient qua D theo input.

**Bài 5.**

FID phản ánh thống kê feature và có thể không phát hiện đầy đủ mode bị bỏ sót, đặc biệt với tập mẫu nhỏ. Kiểm tra nhiều noise vectors, nearest-neighbor/diversity trong feature space và precision-recall generative metrics. Điều tra cân bằng G/D, dữ liệu mất cân bằng, loss/regularization và learning rate.

**Bài 6.**

Đưa label embedding hoặc one-hot label vào G cùng noise; D nhận ảnh và label rồi trả score. Mỗi ảnh thật phải đi với label đúng; fake được sinh từ cùng label đã chọn. Đánh giá chất lượng ảnh, độ đa dạng trong từng lớp và tỷ lệ ảnh phù hợp với label bằng classifier độc lập hoặc human evaluation có kiểm soát.

## 15. Checklist thiết kế và huấn luyện GAN

- **Xác định dữ liệu:** miền, shape, range, phân phối và chất lượng dữ liệu.
- **Chọn latent prior:** Gaussian hoặc uniform và latent dimension.
- **Thiết kế Generator:** output shape, activation và khả năng biểu diễn dữ liệu.
- **Thiết kế Discriminator:** logits/score, capacity và normalization.
- **Chọn objective:** minimax, non-saturating BCE, hinge hoặc WGAN/WGAN-GP.
- **Khớp output với loss:** logits dùng BCEWithLogitsLoss; critic WGAN không dùng sigmoid.
- **Tổ chức train step:** detach fake khi cập nhật D, giữ đường gradient qua D khi cập nhật G.
- **Cân bằng cập nhật:** optimizer, learning rate, betas và số bước G/D.
- **Theo dõi:** loss từng mạng, gradient, fixed-noise samples và random samples.
- **Kiểm tra diversity:** mode collapse, coverage, nearest neighbors và memorization.
- **Đánh giá:** FID/IS hoặc metric miền phù hợp, precision-recall và human evaluation nếu cần.
- **Conditional fidelity:** với cGAN, kiểm tra output có tuân theo condition.
- **Tái lập:** seed, checkpoint, preprocessing, loss config, sample count và metric implementation.

**Ghi nhớ:** Generator biến latent noise thành mẫu; Discriminator phân biệt dữ liệu thật và giả. GAN gốc tối ưu trò chơi minimax, nhưng non-saturating generator loss thường giúp gradient hữu ích hơn khi Discriminator đang phân biệt fake tốt. Khi huấn luyện, detach fake trong bước D và giữ đường gradient qua D trong bước G. Chất lượng GAN phải được đánh giá cả fidelity, diversity và coverage; loss hoặc một vài mẫu đẹp không đủ để kết luận mô hình tốt. Cấu trúc mạng, miền giá trị, objective, cân bằng cập nhật và protocol đánh giá phải nhất quán với dữ liệu và ứng dụng.

