# Ý tưởng Wasserstein GAN và regularization cho discriminator

Generative Adversarial Network (GAN) học cách tạo dữ liệu mới thông qua trò chơi đối kháng giữa **generator** và **discriminator**. Generator tạo mẫu giả để đánh lừa discriminator; discriminator phân biệt mẫu thật và mẫu sinh. Tuy nhiên, GAN cổ điển có thể khó huấn luyện do gradient yếu, mất cân bằng giữa hai mạng và mode collapse.

**Wasserstein GAN (WGAN)** thay objective phân biệt nhị phân bằng một mục tiêu dựa trên khoảng cách Wasserstein-1 giữa phân phối dữ liệu thật và phân phối do generator tạo ra. Mạng đánh giá mẫu trong WGAN thường được gọi là **critic**: nó trả về một score thực, không phải xác suất mẫu là thật. Để objective có ý nghĩa theo đối ngẫu Kantorovich–Rubinstein, critic cần thỏa điều kiện 1-Lipschitz.

Điều kiện Lipschitz là phần khó trong thực tế. Các hướng regularization phổ biến gồm:

- **Weight clipping:** giới hạn trực tiếp giá trị trọng số của critic.
- **Gradient penalty (WGAN-GP):** phạt gradient norm lệch khỏi 1 trên các điểm nội suy giữa mẫu thật và mẫu giả.
- **Spectral normalization:** chuẩn hóa spectral norm của các layer để kiểm soát độ khuếch đại của mạng.

Bài thuộc chương **Mạng sinh đối kháng** của module **AI_DEEP_LEARNING**: thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

Sau bài học, người học có thể:

- Giải thích Wasserstein-1 distance và trực giác Earth Mover's Distance.
- Trình bày đối ngẫu Kantorovich–Rubinstein và vai trò của điều kiện 1-Lipschitz.
- Phân biệt discriminator xác suất của GAN cổ điển với critic của WGAN.
- Viết objective của critic và generator theo đúng dấu.
- So sánh weight clipping, gradient penalty và spectral normalization.
- Triển khai gradient penalty cho WGAN-GP bằng PyTorch.
- Nhận biết các vấn đề khi huấn luyện critic: quá mạnh, quá yếu, gradient bất ổn và overfitting.
- Đánh giá chất lượng, độ đa dạng và độ ổn định của mẫu sinh thay vì chỉ dựa vào critic score.

## 1. GAN cổ điển và giới hạn của objective phân loại

GAN cơ bản có hai mạng:

- **Generator G:** nhận latent noise \(z\sim p(z)\) và tạo mẫu giả \(\hat{x}=G(z)\).
- **Discriminator D:** nhận mẫu x và dự đoán mẫu đến từ dữ liệu thật hay generator.

~~~text
Latent noise z
      |
      v
  Generator G
      |
      v
  Fake sample ------------------+
                                |
Real sample ----------------+   |
                            v   v
                       Discriminator D
                            |
                            v
                   Real / Fake score
~~~

Objective minimax thường viết:

$$
\min_G\max_D
V(D,G)=
\mathbb{E}_{x\sim p_{\mathrm{data}}}[\log D(x)]
+
\mathbb{E}_{z\sim p(z)}
[\log(1-D(G(z)))].
$$

Discriminator tối đa hóa khả năng phân biệt thật/giả; generator tối thiểu hóa objective để mẫu giả khó bị nhận ra.

### 1.1. Vì sao GAN có thể khó huấn luyện?

- Nếu discriminator phân biệt quá dễ, đầu ra sigmoid có thể bão hòa và generator nhận gradient yếu theo objective minimax ban đầu.
- Nếu discriminator quá yếu, tín hiệu hướng dẫn generator không đủ chính xác.
- Hai mạng thay đổi liên tục, nên objective của một mạng thay đổi theo đối thủ.
- Generator có thể tập trung sinh một số kiểu mẫu dễ đánh lừa discriminator, dẫn đến mode collapse.
- Các phân phối thật và giả có thể nằm trên những manifold có giao nhau rất ít trong không gian dữ liệu, làm các metric phân phối kiểu divergence gặp khó khăn trong một số giai đoạn huấn luyện.

WGAN thay cách đo sự khác biệt giữa hai phân phối, nhằm tạo tín hiệu học hữu ích hơn khi phân phối thật và giả còn cách xa nhau.

## 2. Wasserstein-1 distance

### 2.1. Trực giác Earth Mover's Distance

Wasserstein-1 distance thường được hình dung như chi phí tối thiểu để vận chuyển khối lượng xác suất từ phân phối này sang phân phối khác.

Giả sử phân phối thật là \(P_r\), phân phối generator là \(P_g\). Ta muốn chuyển xác suất ở các vị trí của \(P_g\) đến các vị trí của \(P_r\), với chi phí tỷ lệ khoảng cách giữa vị trí nguồn và đích.

Wasserstein-1:

$$
W_1(P_r,P_g)=
\inf_{\gamma\in\Pi(P_r,P_g)}
\mathbb{E}_{(x,y)\sim\gamma}
[\,\|x-y\|\,],
$$

trong đó:

- \(\Pi(P_r,P_g)\) là tập các joint distributions có marginal lần lượt là \(P_r\) và \(P_g\).
- \(\gamma\) mô tả một cách ghép khối lượng xác suất từ nguồn sang đích.
- Khoảng cách \(\|x-y\|\) là chi phí vận chuyển giữa hai mẫu theo metric đã chọn.

Đây là một định nghĩa theo primal transport plan. Trong huấn luyện WGAN, ta thường dùng dạng đối ngẫu để tối ưu bằng mạng neural.

### 2.2. Vì sao Wasserstein hữu ích?

Wasserstein distance có thể thay đổi liên tục khi phân phối dịch chuyển nhỏ, ngay cả khi hai phân phối có support gần như không giao nhau. Điều này tạo một tín hiệu về hướng và độ lớn của sự khác biệt giữa phân phối.

Ví dụ đơn giản: phân phối thật tập trung quanh điểm 0, phân phối giả tập trung quanh điểm a. Khi a tiến gần 0, khoảng cách vận chuyển giảm theo độ dịch chuyển. Với một số divergence khác, hai phân phối có support rời nhau có thể cho giá trị gần như không cung cấp thông tin về độ gần xa.

Điều đó không có nghĩa WGAN luôn ổn định hoặc luôn hội tụ tốt. Kết quả vẫn phụ thuộc critic capacity, Lipschitz regularization, optimizer, dữ liệu và cách cập nhật hai mạng.

## 3. Đối ngẫu Kantorovich–Rubinstein

Với metric thích hợp và các giả định về moment của phân phối, Wasserstein-1 có biểu diễn đối ngẫu:

$$
W_1(P_r,P_g)=
\sup_{\|f\|_L\le1}
\left(
\mathbb{E}_{x\sim P_r}[f(x)]
-
\mathbb{E}_{\tilde{x}\sim P_g}[f(\tilde{x})]
\right),
$$

trong đó \(f\) là hàm 1-Lipschitz:

$$
|f(x)-f(y)|\le\|x-y\|
\quad\forall x,y.
$$

WGAN dùng neural network \(f_w\) để xấp xỉ hàm trong supremum. Mạng này được gọi là **critic**.

### 3.1. Điều kiện 1-Lipschitz

Một hàm 1-Lipschitz không thay đổi đầu ra nhanh hơn khoảng cách giữa hai đầu vào. Nếu đầu vào thay đổi một lượng nhỏ, score của critic cũng bị giới hạn mức thay đổi.

Nếu critic không thỏa điều kiện này, objective tối ưu có thể không còn là xấp xỉ hợp lệ của Wasserstein-1 dual. Do đó, regularization của critic không phải chi tiết phụ; nó gắn trực tiếp với cơ sở lý thuyết của objective.

### 3.2. Critic không phải xác suất

Trong GAN cổ điển, discriminator thường kết thúc bằng sigmoid và đầu ra được diễn giải như xác suất thật/giả.

Trong WGAN:

- Critic trả về một scalar score.
- Không cần sigmoid ở đầu ra critic.
- Không dùng binary cross-entropy làm objective WGAN chuẩn.
- Score không bị giới hạn trong [0,1].
- Chênh lệch trung bình score giữa real và fake được dùng làm ước lượng mục tiêu Wasserstein theo critic hiện tại.

Không nên diễn giải critic score 0.8 là xác suất mẫu thật 80%.

### 3.3. Critic score gap

Với critic đã huấn luyện:

$$
\Delta_D=
\mathbb{E}_{x\sim P_r}[D(x)]
-
\mathbb{E}_{\tilde{x}\sim P_g}[D(\tilde{x})].
$$

Nếu critic đủ năng lực và được regularize phù hợp, score gap có thể là chỉ báo hữu ích về sự khác biệt giữa hai phân phối. Trong huấn luyện thực tế, đây chỉ là ước lượng phụ thuộc critic, dữ liệu minibatch và mức độ Lipschitz constraint; không phải phép đo chính xác tuyệt đối của khoảng cách thật.

## 4. Objective của Wasserstein GAN

Từ đối ngẫu, critic muốn tối đa:

$$
\max_D
\left[
\mathbb{E}_{x\sim P_r}D(x)
-
\mathbb{E}_{z\sim p(z)}D(G(z))
\right]
$$

với điều kiện D là 1-Lipschitz.

Generator muốn giảm score của mẫu giả theo critic:

$$
\min_G
\left[
-\mathbb{E}_{z\sim p(z)}D(G(z))
\right].
$$

Trong code tối ưu bằng gradient descent, thường viết loss dạng minimize:

$$
\mathcal{L}_D=
\mathbb{E}_{z}[D(G(z))]
-
\mathbb{E}_{x}[D(x)]
+\mathcal{R}_D,
$$

$$
\mathcal{L}_G=
-\mathbb{E}_{z}[D(G(z))].
$$

\(\mathcal{R}_D\) là regularization áp dụng cho critic, ví dụ gradient penalty.

### 4.1. Kiểm tra dấu của loss

Với critic:

- Muốn score real cao.
- Muốn score fake thấp.
- Khi minimize, dùng mean fake score trừ mean real score.

Với generator:

- Muốn score fake cao hơn theo critic.
- Khi minimize, dùng âm mean fake score.

Nhầm dấu sẽ khiến hai mạng tối ưu theo hướng ngược mục tiêu.

### 4.2. Không có sigmoid và BCE trong WGAN chuẩn

Nếu critic kết thúc bằng sigmoid và dùng binary cross-entropy, đó là objective GAN phân loại, không còn là WGAN chuẩn theo công thức trên. Một số biến thể kết hợp các kỹ thuật khác, nhưng cần ghi rõ objective thay vì gọi chung mọi GAN có critic là WGAN.

## 5. Lipschitz constraint và regularization

Đối ngẫu Kantorovich–Rubinstein yêu cầu critic 1-Lipschitz trên miền liên quan. Neural network có nhiều layer, activation và residual paths nên khó kiểm soát Lipschitz constant chính xác.

Ba hướng thường gặp:

1. Giới hạn tham số trực tiếp.
2. Phạt gradient theo input.
3. Chuẩn hóa độ khuếch đại của layer.

Mỗi cách tạo một xấp xỉ/regularization khác nhau; không cách nào tự động bảo đảm toàn bộ mạng thỏa chính xác điều kiện trong mọi điểm của input space.

## 6. Weight clipping trong WGAN ban đầu

### 6.1. Ý tưởng

Giới hạn mọi trọng số critic trong khoảng:

$$
w\leftarrow\operatorname{clip}(w,-c,c).
$$

Việc giới hạn tham số nhằm hạn chế độ nhạy của critic và tạo một họ hàm bị ràng buộc.

Weight clipping không trực tiếp đặt Lipschitz constant của toàn mạng bằng 1. Nó giới hạn miền tham số; mức kiểm soát độ nhạy thực tế còn phụ thuộc kiến trúc, số layer và cách các layer kết hợp.

### 6.2. Ưu điểm

- Đơn giản, dễ cài đặt.
- Không cần tính gradient bậc hai theo input.
- Là baseline lịch sử của WGAN.

### 6.3. Hạn chế

- Clipping có thể làm critic dùng một miền trọng số quá hẹp.
- Nếu c quá nhỏ, critic thiếu capacity và gradient yếu.
- Nếu c quá lớn, constraint có thể không đủ hiệu quả.
- Các layer có thể bị dồn nhiều trọng số vào biên clipping.
- Weight clipping không trực tiếp kiểm soát gradient norm tại các vùng dữ liệu quan trọng.

Do đó, WGAN dùng weight clipping có thể khó tối ưu và tạo critic chưa đủ linh hoạt. WGAN-GP được đề xuất để thay clipping bằng gradient penalty.

## 7. Gradient penalty trong WGAN-GP

### 7.1. Trực giác

Với critic khả vi, điều kiện 1-Lipschitz gợi ý rằng gradient norm theo input không vượt quá 1 ở mọi nơi mà điều kiện áp dụng. WGAN-GP phạt gradient norm lệch khỏi 1 trên các điểm nội suy giữa mẫu thật và mẫu giả.

Lấy:

$$
\hat{x}=\epsilon x+(1-\epsilon)\tilde{x},
\qquad \epsilon\sim U(0,1),
$$

trong đó x là mẫu thật và \(\tilde{x}\) là mẫu giả.

Gradient penalty:

$$
\mathcal{L}_{GP}=
\mathbb{E}_{\hat{x}}
\left[
\left(
\|\nabla_{\hat{x}}D(\hat{x})\|_2-1
\right)^2
\right].
$$

Critic loss khi minimize:

$$
\mathcal{L}_D=
\mathbb{E}[D(\tilde{x})]
-
\mathbb{E}[D(x)]
+\lambda\mathcal{L}_{GP}.
$$

\(\lambda\) điều khiển mức phạt.

### 7.2. Vì sao lấy điểm nội suy?

Điểm nội suy tạo các vị trí giữa real và fake samples, nơi critic cần có gradient ổn định để cung cấp tín hiệu cho generator. WGAN-GP regularize gradient tại những vị trí được lấy mẫu này.

Gradient penalty không kiểm tra mọi điểm trong toàn bộ không gian dữ liệu, vì vậy không phải chứng minh toán học rằng critic globally 1-Lipschitz. Đây là regularization thực nghiệm hiệu quả trong nhiều thiết lập.

### 7.3. Vì sao target gradient norm là 1?

Trong WGAN dual, hàm tối ưu trên các đường vận chuyển tối ưu có gradient norm bằng 1 ở những vị trí phù hợp với điều kiện lý thuyết. WGAN-GP dùng target 1 như một regularization heuristic có cơ sở từ optimal transport.

Không nên diễn giải rằng gradient norm của critic bắt buộc phải đúng 1 tại mọi điểm trong input space.

### 7.4. Vai trò của lambda

- Lambda quá nhỏ: gradient penalty yếu, critic có thể vi phạm Lipschitz constraint mạnh.
- Lambda quá lớn: critic bị regularize quá mức, score gap nhỏ và critic có thể không học đủ phân biệt.
- Lambda phù hợp phụ thuộc dữ liệu, kiến trúc, input scaling và optimizer.

Giá trị lambda bằng 10 thường được dùng như một cấu hình khởi đầu trong WGAN-GP kinh điển, không phải hằng số tối ưu cho mọi bài toán.

### 7.5. Batch normalization trong critic

BatchNorm khiến output của một mẫu phụ thuộc vào các mẫu khác trong minibatch. Khi tính gradient penalty theo từng input, sự phụ thuộc chéo batch có thể làm diễn giải gradient norm phức tạp.

Vì vậy, critic của WGAN-GP thường tránh BatchNorm. Có thể thử LayerNorm hoặc kiến trúc không dùng normalization, nhưng cần đánh giá theo tác vụ và cách tính gradient penalty.

## 8. Spectral normalization

### 8.1. Spectral norm

Với ma trận trọng số W, spectral norm là singular value lớn nhất:

$$
\|W\|_2=\sigma_{\max}(W).
$$

Spectral normalization tạo trọng số chuẩn hóa:

$$
\bar{W}=\frac{W}{\sigma_{\max}(W)}.
$$

Điều này giới hạn độ khuếch đại tuyến tính của layer theo chuẩn L2.

### 8.2. Tại sao hữu ích?

Với mạng gồm nhiều layer, Lipschitz constant của composition bị chặn trên bởi tích Lipschitz constants của từng layer. Kiểm soát spectral norm từng layer giúp kiểm soát độ nhạy tổng thể tốt hơn.

Trong thực tế, spectral norm thường được ước lượng bằng power iteration thay vì tính SVD đầy đủ mỗi bước.

### 8.3. Hạn chế

- Chuẩn hóa từng layer không nhất thiết tạo ra bound chặt cho toàn mạng.
- Residual connections, normalization và activation ảnh hưởng Lipschitz constant tổng thể.
- Với convolution, cần dùng cách tính spectral norm phù hợp với operator convolution, không đơn giản coi kernel tensor là ma trận bất kỳ trong mọi implementation.
- Có thể hạn chế capacity critic nếu áp dụng quá mạnh.

Spectral normalization là một phương pháp regularization phổ biến cho discriminator/critic, nhưng không đồng nghĩa objective WGAN-GP. Có thể xây dựng WGAN dùng spectral normalization, song cần nêu rõ objective và constraint được sử dụng.

## 9. Các regularization liên quan trong GAN

Không phải mọi gradient penalty đều là WGAN-GP. Một số regularizer được thiết kế cho GAN logistic hoặc mục tiêu khác.

### 9.1. R1 regularization

R1 phạt gradient của discriminator theo mẫu thật:

$$
\mathcal{L}_{R1}=
\frac{\gamma}{2}
\mathbb{E}_{x\sim P_r}
\left[\|\nabla_x D(x)\|_2^2\right].
$$

R1 thường được dùng trong logistic GAN để regularize discriminator quanh real data. Nó khác WGAN-GP:

- R1 dùng gradient norm hướng về 0 trên real samples.
- WGAN-GP phạt gradient norm lệch khỏi 1 trên điểm nội suy real-fake.
- Hai loss xuất phát từ objective và lập luận regularization khác nhau.

### 9.2. R2 regularization

R2 phạt gradient của discriminator trên fake samples. Đây là một biến thể regularization khác trong GAN logistic; cách dùng phụ thuộc mục tiêu và implementation.

### 9.3. DRAGAN

DRAGAN regularize gradient quanh vùng dữ liệu thật bằng các perturbations của real samples. Mục tiêu là làm discriminator bớt quá sắc gần manifold dữ liệu.

DRAGAN không giống gradient penalty nội suy real-fake của WGAN-GP.

### 9.4. So sánh nhanh

| Phương pháp | Đối tượng regularize | Vị trí tính gradient/constraint | Ghi chú |
|---|---|---|---|
| Weight clipping | Trọng số critic | Tham số W | Đơn giản nhưng có thể giảm capacity |
| WGAN-GP | Gradient norm của critic | Điểm nội suy real-fake | Target norm 1 |
| Spectral normalization | Spectral norm layer | Trọng số/operator của layer | Kiểm soát độ khuếch đại |
| R1 | Gradient discriminator | Real samples | Thường dùng với logistic GAN |
| R2 | Gradient discriminator | Fake samples | Regularizer của logistic GAN |
| DRAGAN | Gradient discriminator | Perturbations quanh real data | Khác WGAN-GP |

## 10. Quy trình huấn luyện WGAN-GP

WGAN thường cập nhật critic nhiều lần cho mỗi lần cập nhật generator, vì critic cần ước lượng chênh lệch score đủ tốt để tạo gradient hữu ích.

### 10.1. Critic update

Một bước:

1. Lấy batch real x.
2. Lấy noise z và tạo fake \(\tilde{x}=G(z)\).
3. Tính score real và fake.
4. Lấy điểm nội suy \(\hat{x}\).
5. Tính gradient penalty.
6. Tối ưu critic loss.

### 10.2. Generator update

1. Lấy batch noise z mới.
2. Tạo fake sample.
3. Tính critic score của fake.
4. Tối ưu âm của score fake.

Trong lúc cập nhật generator, gradient phải truyền qua critic về generator. Không detach fake ở generator step.

### 10.3. Critic steps per generator step

WGAN-GP thường dùng nhiều critic updates cho một generator update, ví dụ \(n_{\mathrm{critic}}=5\) trong cấu hình kinh điển. Đây là giá trị khởi đầu; cần điều chỉnh theo tốc độ học, dataset và capacity.

Nếu critic update quá ít, critic có thể chưa theo kịp generator. Nếu update quá nhiều, compute tăng và critic có thể overfit hoặc generator nhận gradient không ổn định.

### 10.4. Optimizer

Các cấu hình WGAN/WGAN-GP thường dùng Adam với learning rate và beta được điều chỉnh riêng. Ví dụ trong WGAN-GP kinh điển thường thấy learning rate \(10^{-4}\), \(\beta_1=0\), \(\beta_2=0.9\), nhưng không nên coi đó là thiết lập bắt buộc cho mọi kiến trúc.

WGAN ban đầu dùng weight clipping và một recipe optimizer khác; không nên trộn lẫn hyperparameters giữa các biến thể mà không kiểm tra.

## 11. Ví dụ PyTorch: gradient penalty

Hàm dưới đây giả định critic trả về một scalar score cho mỗi mẫu. Input có thể là vector hoặc tensor ảnh.

~~~python
import torch

def gradient_penalty(critic, real, fake):
    batch_size = real.size(0)
    device = real.device

    # Một epsilon cho mỗi mẫu, broadcast qua các chiều còn lại.
    alpha_shape = [batch_size] + [1] * (real.ndim - 1)
    alpha = torch.rand(alpha_shape, device=device)

    interpolated = (
        alpha * real + (1.0 - alpha) * fake.detach()
    ).requires_grad_(True)

    scores = critic(interpolated)
    grad_outputs = torch.ones_like(scores)

    gradients = torch.autograd.grad(
        outputs=scores,
        inputs=interpolated,
        grad_outputs=grad_outputs,
        create_graph=True,
        retain_graph=True,
        only_inputs=True,
    )[0]

    gradients = gradients.reshape(batch_size, -1)
    gradient_norm = gradients.norm(2, dim=1)
    penalty = ((gradient_norm - 1.0) ** 2).mean()
    return penalty
~~~

create_graph=True cần thiết để gradient penalty có thể truyền gradient qua phép đạo hàm về tham số critic. fake.detach() ngăn critic update vô tình cập nhật generator.

## 12. Ví dụ vòng lặp huấn luyện WGAN-GP

Đây là skeleton minh họa cho critic và generator update. generator, critic, optimizer_g, optimizer_d, real_data_iterator và latent_dim cần được định nghĩa theo dataset/kiến trúc.

~~~python
import torch

lambda_gp = 10.0
n_critic = 5
device = next(generator.parameters()).device

# Critic updates
for _ in range(n_critic):
    real = next(real_data_iterator).to(device)
    current_batch_size = real.size(0)
    z = torch.randn(current_batch_size, latent_dim, device=device)

    with torch.no_grad():
        fake = generator(z)

    real_score = critic(real).mean()
    fake_score = critic(fake).mean()
    gp = gradient_penalty(critic, real, fake)

    critic_loss = fake_score - real_score + lambda_gp * gp

    optimizer_d.zero_grad(set_to_none=True)
    critic_loss.backward()
    optimizer_d.step()

# Generator update
for parameter in critic.parameters():
    parameter.requires_grad_(False)

z = torch.randn(current_batch_size, latent_dim, device=device)
fake = generator(z)
generator_loss = -critic(fake).mean()

optimizer_g.zero_grad(set_to_none=True)
generator_loss.backward()
optimizer_g.step()

for parameter in critic.parameters():
    parameter.requires_grad_(True)
~~~

Đoạn code giả định iterator có thể cung cấp batch mới cho mỗi critic step và trả tensor trực tiếp. Mỗi lần lấy batch, latent noise được tạo theo batch size thực tế nên vẫn xử lý được batch cuối nhỏ hơn. Trong training loop thực tế cần xử lý batch dạng tuple/dict, logging, checkpoint, mixed precision nếu dùng và seed. Khi cập nhật generator, critic parameters được tạm đóng băng nhưng gradient vẫn truyền qua critic về input fake; sau generator step, parameters được bật lại. Critic nên trả output shape tương thích với torch.ones_like(scores), thường là một scalar cho mỗi mẫu.

## 13. Theo dõi quá trình huấn luyện

### 13.1. Critic loss và generator loss

Theo dõi:

- Real score mean.
- Fake score mean.
- Score gap.
- Gradient penalty.
- Critic total loss.
- Generator loss.

Không kỳ vọng critic loss hoặc generator loss luôn giảm đơn điệu. Hai mạng tối ưu đối kháng; các giá trị có thể dao động. Cần đọc chúng cùng sample quality và gradient diagnostics.

### 13.2. Gradient norm

Theo dõi phân phối:

$$
\|\nabla_{\hat{x}}D(\hat{x})\|_2.
$$

Nếu gradient norm thường xuyên rất lớn, regularization có thể chưa đủ hoặc critic đang quá nhạy. Nếu gradient norm bị ép quá nhỏ ở vùng quan trọng, critic có thể không cung cấp tín hiệu phân biệt hữu ích.

Với WGAN-GP, penalty chỉ lấy mẫu tại các điểm nội suy; không nên kết luận global Lipschitz compliance chỉ từ mean penalty.

### 13.3. Sample quality và mode collapse

Lưu mẫu sinh ở các checkpoint cố định với cùng latent seeds để quan sát tiến triển:

- Độ sắc nét hoặc tính hợp lý của mẫu.
- Độ đa dạng giữa các mẫu.
- Lặp lại cùng một mode.
- Artifact hoặc cấu trúc bất thường.
- Chất lượng theo từng lớp nếu conditional GAN.

Một generator có thể tạo vài mẫu đẹp nhưng thiếu diversity. Đánh giá cần bao phủ cả fidelity và coverage.

### 13.4. Critic overfitting

Nếu critic phân biệt quá tốt trên train nhưng không phản ánh khác biệt trên validation, nó có thể ghi nhớ dữ liệu train. Theo dõi score gap trên train/validation và kiểm tra diversity của dữ liệu.

Regularization không thay thế việc split dữ liệu đúng và kiểm tra trùng lặp mẫu.

## 14. Đánh giá chất lượng GAN

### 14.1. FID

Fréchet Inception Distance so sánh phân phối feature của ảnh thật và ảnh sinh, thường giả định Gaussian trên feature:

$$
\operatorname{FID}=
\|\mu_r-\mu_g\|_2^2+
\operatorname{Tr}\left(
\Sigma_r+\Sigma_g
-2(\Sigma_r\Sigma_g)^{1/2}
\right).
$$

FID thấp thường được diễn giải là feature distributions gần nhau hơn. Tuy nhiên:

- FID phụ thuộc feature extractor và preprocessing.
- Ước lượng covariance nhạy với sample count.
- So sánh giữa dataset/domain khác nhau có thể không hợp lệ.
- FID không đo đầy đủ diversity, semantic correctness hoặc chất lượng theo từng nhóm.

Phải giữ cùng số mẫu, preprocessing và feature extractor khi so sánh.

### 14.2. KID

Kernel Inception Distance dùng MMD trên feature space. KID có estimator không chệch theo cách tính chuẩn và có thể hữu ích khi số mẫu hạn chế. KID cũng phụ thuộc feature extractor và kernel, nên vẫn cần protocol nhất quán.

### 14.3. Precision và recall cho generative models

Generative precision gần với fidelity: mẫu sinh có nằm gần manifold dữ liệu thật không?

Generative recall gần với coverage: mô hình có bao phủ các mode của dữ liệu thật không?

Một mô hình có precision cao nhưng recall thấp có thể tạo mẫu đẹp nhưng thiếu đa dạng; recall cao nhưng precision thấp có thể bao phủ rộng nhưng sinh nhiều mẫu kém chất lượng.

### 14.4. Inception Score

Inception Score dùng entropy của dự đoán classifier trên mẫu sinh để đánh giá tính rõ lớp và diversity dự đoán giữa các mẫu. Nó có hạn chế:

- Không so trực tiếp với phân phối thật.
- Phụ thuộc classifier và domain.
- Có thể bị tối ưu theo đặc tính của classifier.

Không dùng IS làm metric duy nhất.

### 14.5. Metric phù hợp modality

GAN có thể sinh ảnh, âm thanh, chuỗi hoặc dữ liệu khác. Metric phải phù hợp modality:

- Ảnh: FID, KID, precision/recall, perceptual evaluation.
- Âm thanh: spectral metrics, MOS/listening test, task-specific metrics.
- Chuỗi: distributional statistics, temporal correlation, forecast utility và constraint violations.
- Dữ liệu có điều kiện: kiểm tra cả fidelity lẫn consistency với điều kiện.

## 15. So sánh các phương pháp regularization critic

| Tiêu chí | Weight clipping | WGAN-GP | Spectral normalization |
|---|---|---|---|
| Can thiệp | Giới hạn trọng số | Phạt input-gradient norm | Chuẩn hóa spectral norm layer |
| Mục tiêu | Hạn chế họ hàm critic | Khuyến khích gradient norm gần 1 trên điểm nội suy | Hạn chế độ khuếch đại tuyến tính |
| Ưu điểm | Đơn giản, rẻ | Thường ổn định hơn clipping | Chi phí thường vừa phải, dùng được trong nhiều GAN |
| Hạn chế | Dễ giảm capacity | Tốn tính gradient bậc cao, phụ thuộc lambda | Bound toàn mạng chỉ là xấp xỉ và phụ thuộc kiến trúc |
| Vị trí áp dụng | Mọi tham số được clip | Interpolated real/fake inputs | Các linear/conv layers |
| Thường đi với | WGAN gốc | WGAN-GP | GAN/WGAN variants |

Không nên cộng weight clipping, WGAN-GP và spectral normalization một cách mặc định. Mỗi cách tạo ràng buộc khác nhau; kết hợp có thể regularize quá mạnh. Nếu kết hợp, cần ablation riêng.

## 16. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng sigmoid ở output critic | Giới hạn score và thay đổi objective | Critic WGAN chuẩn trả scalar không sigmoid |
| Dùng BCE cho critic WGAN | Không còn đúng Wasserstein objective | Dùng score gap real/fake |
| Đảo dấu critic loss | Critic tối ưu ngược mục tiêu | Minimize fake mean trừ real mean |
| Dùng generator loss bằng fake mean | Generator giảm score fake thay vì tăng | Minimize âm fake score |
| Bỏ Lipschitz regularization | Dual objective không còn cơ sở phù hợp | Chọn clipping, GP hoặc spectral norm |
| Clip weight quá chặt | Critic thiếu capacity, gradient yếu | Tune c hoặc dùng regularizer khác |
| Cho rằng GP đảm bảo global 1-Lipschitz | Diễn giải quá mức | Nêu rõ GP chỉ regularize điểm nội suy được lấy mẫu |
| Tính GP với create_graph=False | Penalty không truyền gradient đúng về critic parameters | Dùng create_graph=True |
| Không detach fake khi cập nhật critic | Gradient không cần thiết đi vào generator | Dùng fake.detach() hoặc no_grad() |
| Dùng BatchNorm trong critic WGAN-GP mà không cân nhắc | Gradient của một mẫu phụ thuộc batch | Tránh BatchNorm hoặc đánh giá normalization khác |
| Cập nhật critic quá ít | Critic chưa cung cấp score gap hữu ích | Thử tăng n_critic và theo dõi convergence |
| Cập nhật critic quá nhiều | Tốn compute, có thể overfit | Điều chỉnh n_critic theo validation |
| Chỉ xem critic loss | Bỏ qua mode collapse và sample quality | Lưu mẫu, FID/KID, precision/recall |
| So FID với sample count/preprocessing khác nhau | So sánh không công bằng | Cố định pipeline đánh giá |

## 17. Quy trình lựa chọn và huấn luyện

1. **Xác định dữ liệu và mục tiêu:** modality, unconditional/conditional, độ phân giải và yêu cầu diversity.
2. **Chọn GAN baseline:** kiến trúc generator/critic và preprocessing.
3. **Chọn objective:** logistic GAN hay Wasserstein objective; không trộn công thức mà không nêu rõ.
4. **Chọn Lipschitz regularization:** weight clipping, WGAN-GP hoặc spectral normalization.
5. **Thiết kế critic:** scalar output, không sigmoid trong WGAN; cân nhắc normalization và residual blocks.
6. **Chọn optimizer:** learning rate, beta, batch size và n_critic.
7. **Huấn luyện:** theo dõi real/fake scores, GP, gradient norms và generator loss.
8. **Lưu checkpoint định kỳ:** dùng latent seeds cố định để so sánh sample progression.
9. **Đánh giá:** FID/KID hoặc metric modality-specific, precision/recall và human inspection khi phù hợp.
10. **Phân tích mode collapse:** diversity, coverage và lỗi theo class/condition.
11. **Ablation:** thay từng regularizer, lambda, n_critic và critic capacity.
12. **Báo cáo chi phí:** compute, memory, training time và inference latency.

## 18. Bài tập tự kiểm tra

1. Wasserstein-1 distance có trực giác vận chuyển khối lượng xác suất như thế nào?
2. Viết biểu diễn đối ngẫu Kantorovich–Rubinstein và nêu điều kiện của hàm critic.
3. Vì sao WGAN gọi mạng đánh giá là critic thay vì discriminator xác suất?
4. Viết critic loss và generator loss dưới dạng minimize. Giải thích dấu của từng loss.
5. Vì sao WGAN chuẩn không dùng sigmoid ở output critic?
6. Weight clipping nhằm kiểm soát điều gì và có những hạn chế nào?
7. WGAN-GP lấy điểm nội suy giữa real và fake như thế nào?
8. Viết công thức gradient penalty và giải thích target norm 1.
9. Vì sao create_graph=True cần thiết khi tính gradient penalty trong PyTorch?
10. R1 khác WGAN-GP ở vị trí tính gradient và target norm như thế nào?
11. Spectral normalization chuẩn hóa đại lượng nào của weight matrix?
12. Vì sao BatchNorm trong critic có thể gây khó khăn khi tính gradient penalty?
13. Nếu critic score gap tăng nhưng ảnh sinh không đa dạng hơn, cần đánh giá thêm điều gì?
14. Thiết kế ablation để so sánh weight clipping, WGAN-GP và spectral normalization.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Tìm cách ghép và vận chuyển khối lượng xác suất từ phân phối sinh sang phân phối thật với chi phí khoảng cách kỳ vọng nhỏ nhất.
2. \(W_1(P_r,P_g)=\sup_{\|f\|_L\le1} E_{P_r}[f]-E_{P_g}[f]\); f phải 1-Lipschitz.
3. Critic trả scalar score thực để ước lượng chênh lệch phân phối, không trả xác suất thật/giả.
4. Critic: \(E[D(fake)]-E[D(real)]+\mathcal R\). Generator: \(-E[D(fake)]\). Critic nâng real và hạ fake; generator nâng score fake.
5. Sigmoid giới hạn output và tạo cách diễn giải xác suất không phù hợp với critic score WGAN.
6. Nó giới hạn trực tiếp tham số critic; có thể làm trọng số dồn ở biên và giảm capacity.
7. \(\hat{x}=\epsilon x+(1-\epsilon)\tilde{x}\), với epsilon lấy từ Uniform(0,1) theo từng mẫu.
8. \(\mathbb E[(\|\nabla_{\hat{x}}D(\hat{x})\|_2-1)^2]\); target 1 lấy từ lập luận gradient của optimal transport trên đường vận chuyển, nhưng chỉ được regularize ở điểm lấy mẫu.
9. Để autograd xây graph của phép đạo hàm theo input, cho phép penalty truyền gradient tiếp về tham số critic.
10. R1 phạt gradient norm về 0 trên real samples trong logistic GAN; WGAN-GP phạt norm lệch khỏi 1 trên điểm nội suy real-fake.
11. Spectral norm, tức singular value lớn nhất của ma trận/operator layer.
12. BatchNorm làm output một mẫu phụ thuộc các mẫu khác trong batch, khiến gradient input theo từng mẫu không còn tách biệt đơn giản.
13. Đánh giá precision/recall, diversity, mode coverage, FID/KID và mẫu sinh theo checkpoint; score gap không phải chất lượng ảnh.
14. Giữ dataset, split, architecture capacity, optimizer budget và seeds; thay một regularizer mỗi thí nghiệm; so gradient norms, score gap, FID/KID, precision/recall, compute và nhiều seed.

</details>

**Ghi nhớ:** WGAN dùng Wasserstein-1 và đối ngẫu Kantorovich–Rubinstein để tạo critic score hữu ích hơn cho việc so sánh phân phối. Critic phải được regularize để gần điều kiện 1-Lipschitz. Weight clipping giới hạn tham số nhưng có thể làm giảm capacity; WGAN-GP phạt gradient norm trên điểm nội suy; spectral normalization kiểm soát spectral norm của layer. Hãy kiểm tra đúng dấu loss, theo dõi gradient và đánh giá cả fidelity lẫn diversity của mẫu sinh.
