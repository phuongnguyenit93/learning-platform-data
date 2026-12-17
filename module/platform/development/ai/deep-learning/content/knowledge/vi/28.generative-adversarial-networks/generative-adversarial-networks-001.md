# Vai trò generator, discriminator và trò chơi tối ưu đối kháng

Trong **AI_DEEP_LEARNING**, chúng ta thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị. Với bài toán sinh dữ liệu, mục tiêu không chỉ là dự đoán một nhãn hay tái tạo một đầu vào; mô hình cần học cách tạo ra mẫu mới có phân phối gần với dữ liệu thực. **Generative Adversarial Network (GAN)** thực hiện điều đó bằng một trò chơi tối ưu giữa hai mạng nơ-ron: generator và discriminator.

**Generator** \(G\) nhận một latent vector ngẫu nhiên \(z\) và tạo mẫu giả \(G(z)\). **Discriminator** \(D\) nhận một mẫu \(x\) và ước lượng xác suất mẫu đó đến từ dữ liệu thực thay vì generator tạo ra. Generator học cách tạo mẫu khiến discriminator khó phân biệt; discriminator học cách phân biệt mẫu thật và mẫu giả.

Hai mạng có mục tiêu đối lập nhưng phụ thuộc lẫn nhau. Nếu discriminator quá yếu, generator có thể nhận tín hiệu học không đủ hữu ích. Nếu discriminator quá mạnh quá sớm, generator có thể nhận gradient yếu trong objective minimax gốc. Huấn luyện GAN vì vậy là một bài toán tối ưu động, không đơn giản là tối thiểu hóa một loss cố định của một mạng duy nhất.

**Nguyên tắc:** Hãy hiểu rõ ai tối ưu tham số nào, dấu của objective và nhãn mục tiêu trong từng bước cập nhật. Nhiều lỗi GAN xuất phát từ việc đảo nhầm mục tiêu của generator/discriminator hoặc dùng loss không tương thích với output logits/probabilities.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của generator và discriminator trong GAN.
2. Viết minimax objective và phân biệt tham số được cập nhật ở mỗi lượt.
3. Giải thích ý nghĩa của Nash equilibrium trong trò chơi GAN.
4. Suy ra optimal discriminator khi generator cố định.
5. Liên hệ objective GAN với Jensen–Shannon divergence trong điều kiện lý tưởng.
6. Phân biệt minimax/saturating generator loss và non-saturating loss.
7. Triển khai một training loop luân phiên hai mạng bằng PyTorch.
8. Nhận biết dấu hiệu discriminator/generator mất cân bằng và mode collapse.
9. Hiểu giới hạn của loss/accuracy khi đánh giá GAN.
10. Chọn một số biện pháp ổn định huấn luyện và thiết kế thí nghiệm có kiểm soát.

## 1. GAN gồm hai mạng có vai trò khác nhau

### 1.1. Generator: học ánh xạ từ latent space sang dữ liệu

Generator là mạng:

\[
G_\theta:\mathcal{Z}\rightarrow\mathcal{X},
\]

trong đó \(\theta\) là tham số generator, \(\mathcal{Z}\) là latent space và \(\mathcal{X}\) là không gian mẫu dữ liệu. Ta thường lấy:

\[
z\sim p_z(z),
\]

với \(p_z\) là một phân phối đơn giản, chẳng hạn:

\[
p_z(z)=\mathcal{N}(0,I)
\quad\text{hoặc}\quad
z\sim\mathcal{U}([-1,1]^d).
\]

Generator tạo:

\[
\tilde{x}=G_\theta(z).
\]

Khi \(z\) được lấy ngẫu nhiên, generator xác định một phân phối sinh \(p_g\) trên không gian dữ liệu. Ta không cần viết tường minh mật độ \(p_g(x)\); có thể lấy mẫu từ nó bằng cách lấy \(z\) rồi chạy qua \(G_\theta\).

Generator không nhận nhãn thật/fake trực tiếp. Nó nhận gradient từ discriminator thông qua mẫu giả, rồi cập nhật tham số để làm mẫu giả trở nên khó phân biệt hơn.

### 1.2. Discriminator: phân biệt mẫu thật và mẫu giả

Discriminator là mạng:

\[
D_\phi:\mathcal{X}\rightarrow[0,1],
\]

với \(\phi\) là tham số discriminator. Trong GAN gốc, output được hiểu là:

\[
D_\phi(x)\approx P(\text{real}\mid x).
\]

Với một mẫu thật \(x\sim p_{\mathrm{data}}\), discriminator nên cho output gần 1. Với mẫu giả \(\tilde{x}=G_\theta(z)\), nó nên cho output gần 0.

Trong triển khai, discriminator thường xuất một **logit** \(a_\phi(x)\in\mathbb{R}\). Xác suất được suy ra qua sigmoid:

\[
D_\phi(x)=\sigma(a_\phi(x))
=\frac{1}{1+\exp(-a_\phi(x))}.
\]

Logit là giá trị chưa qua sigmoid. Dùng logits trực tiếp với `BCEWithLogitsLoss` thường ổn định số học hơn so với tự áp sigmoid rồi gọi binary cross-entropy.

### 1.3. Hai mạng không chia sẻ mục tiêu cập nhật

| Thành phần | Đầu vào | Đầu ra | Mục tiêu |
|---|---|---|---|
| Generator \(G\) | Latent noise \(z\) | Mẫu giả \(G(z)\) | Tạo mẫu khiến \(D\) đánh giá là real |
| Discriminator \(D\) | Mẫu thật \(x\) hoặc giả \(G(z)\) | Xác suất/logit real | Gán real cho mẫu thật, fake cho mẫu giả |

Discriminator được cập nhật bằng dữ liệu thật và mẫu giả được tạo từ generator hiện tại. Generator được cập nhật thông qua phản hồi của discriminator. Khi cập nhật \(D\), ta không tối ưu \(\theta\); khi cập nhật \(G\), ta không tối ưu \(\phi\).

## 2. Trò chơi minimax của GAN

GAN gốc định nghĩa value function:

\[
\boxed{
V(D,G)=
\mathbb{E}_{x\sim p_{\mathrm{data}}(x)}
[\log D(x)]
+
\mathbb{E}_{z\sim p_z(z)}
[\log(1-D(G(z)))]
}
\]

Discriminator muốn **tối đa hóa** \(V(D,G)\), còn generator muốn **tối thiểu hóa** giá trị đó:

\[
\boxed{
\min_G\max_D V(D,G).
}
\]

### 2.1. Mục tiêu của discriminator

Với mẫu thật, \(D(x)\) nên lớn để \(\log D(x)\) gần 0. Với mẫu giả, \(D(G(z))\) nên nhỏ để \(\log(1-D(G(z)))\) gần 0.

Do đó, discriminator tối đa hóa cả hai thành phần:

\[
\max_D
\left[
\mathbb{E}_{x\sim p_{\mathrm{data}}}\log D(x)
+
\mathbb{E}_{z\sim p_z}\log(1-D(G(z)))
\right].
\]

Tương đương, discriminator có thể tối thiểu hóa binary cross-entropy với nhãn 1 cho real và nhãn 0 cho fake.

### 2.2. Mục tiêu minimax gốc của generator

Trong minimax objective, generator tối thiểu hóa:

\[
\min_G
\mathbb{E}_{z\sim p_z}
[\log(1-D(G(z)))].
\]

Generator muốn tăng \(D(G(z))\), khiến discriminator tin mẫu giả là thật. Vì generator tối thiểu hóa thành phần fake của value function, nó cố làm phần log này nhỏ hơn.

### 2.3. Cập nhật luân phiên

Trong thực tế, không giải minimax toàn cục tại mỗi bước. Ta cập nhật luân phiên:

1. Lấy batch dữ liệu thật.
2. Lấy latent noise và sinh batch giả.
3. Cập nhật discriminator để phân biệt real/fake.
4. Lấy latent noise mới (hoặc một batch noise mới) và cập nhật generator thông qua discriminator.
5. Lặp lại qua nhiều iteration/epoch.

Mỗi bước chỉ cập nhật một nhóm tham số, giữ nhóm còn lại cố định trong lượt đó. Đây là cách tối ưu luân phiên theo gradient.

## 3. Ý nghĩa trò chơi và Nash equilibrium

GAN có thể được xem là trò chơi hai người chơi:

- Người chơi thứ nhất là generator, chọn phân phối \(p_g\).
- Người chơi thứ hai là discriminator, chọn hàm phân biệt \(D\).

Mỗi người chơi chọn chiến lược để tối ưu mục tiêu của mình khi biết chiến lược hiện tại của người kia.

### 3.1. Nash equilibrium

Một cặp \((G^*,D^*)\) là Nash equilibrium nếu không người chơi nào có thể cải thiện mục tiêu của mình bằng cách đơn phương thay đổi chiến lược trong khi chiến lược của người kia giữ nguyên.

Trong GAN lý tưởng với năng lực mô hình đủ lớn, dữ liệu và tối ưu lý tưởng, cân bằng mong muốn đạt được khi:

\[
p_g(x)=p_{\mathrm{data}}(x).
\]

Khi hai phân phối bằng nhau, discriminator tối ưu không thể phân biệt nguồn của mẫu chỉ dựa trên \(x\). Xác suất real tối ưu là:

\[
D^*(x)=\frac{1}{2}
\]

trên miền có xác suất. Output 1/2 không có nghĩa discriminator bị lỗi; đó là hành vi mong muốn khi phân phối thật và giả trùng nhau.

### 3.2. Cân bằng không đồng nghĩa hai mạng có accuracy bằng nhau trong mọi tình huống

Trong training thực tế, discriminator accuracy gần 50% có thể xuất hiện vì:

- Generator đã tạo phân phối rất gần dữ liệu thật.
- Discriminator chưa học đủ hoặc learning rate quá thấp.
- Discriminator bị underfit hoặc kiến trúc không đủ năng lực.
- Batch/label/preprocessing có lỗi khiến tín hiệu real/fake không rõ.
- Generator tạo một số mẫu dễ phân biệt nhưng accuracy trung bình che khuất mode collapse.

Vì vậy, không thể kết luận GAN đã hội tụ chỉ từ discriminator accuracy xấp xỉ 50%. Cần xem chất lượng mẫu, độ đa dạng, metric phân phối và đường cong training.

### 3.3. Vì sao đây là bài toán tối ưu khó?

Hai mạng thay đổi liên tục để phản ứng với nhau. Khi generator cải thiện, discriminator phải học một ranh giới mới; khi discriminator cải thiện, gradient mà generator nhận cũng thay đổi. Objective không phải một hàm loss tĩnh được tối thiểu hóa bởi một optimizer duy nhất.

Điều này có thể dẫn đến dao động, chu kỳ, mất cân bằng hoặc không hội tụ. Một mạng có thể tạm thời thắng đối thủ mà không làm tiến bộ phân phối tổng thể.

## 4. Optimal discriminator khi generator cố định

Để hiểu mục tiêu GAN, ta xét generator đã cố định và discriminator có đủ năng lực để tối ưu từng điểm \(x\). Value function có thể viết dưới dạng tích phân:

\[
V(D,G)=
\int p_{\mathrm{data}}(x)\log D(x)\,dx
+
\int p_g(x)\log(1-D(x))\,dx.
\]

Gom các phần tử theo \(x\):

\[
V(D,G)=
\int
\left[
p_{\mathrm{data}}(x)\log D(x)
+
p_g(x)\log(1-D(x))
\right]dx.
\]

Với một \(x\) cố định, đặt \(a=p_{\mathrm{data}}(x)\), \(b=p_g(x)\), và \(d=D(x)\). Ta tối đa hóa:

\[
f(d)=a\log d+b\log(1-d).
\]

Đạo hàm theo \(d\):

\[
\frac{df}{dd}=\frac{a}{d}-\frac{b}{1-d}.
\]

Cho đạo hàm bằng 0:

\[
\frac{a}{d}=\frac{b}{1-d}
\quad\Longrightarrow\quad
a(1-d)=bd.
\]

Suy ra:

\[
\boxed{
D^*(x)=
\frac{p_{\mathrm{data}}(x)}
{p_{\mathrm{data}}(x)+p_g(x)}.
}
\]

Đây là discriminator tối ưu khi generator cố định và các giả định mật độ phù hợp.

### 4.1. Diễn giải

- Nếu \(p_{\mathrm{data}}(x)\gg p_g(x)\), \(D^*(x)\) gần 1.
- Nếu \(p_g(x)\gg p_{\mathrm{data}}(x)\), \(D^*(x)\) gần 0.
- Nếu hai mật độ bằng nhau tại \(x\), \(D^*(x)=1/2\).

Discriminator tối ưu không cần biết nhãn semantic hay class của mẫu. Nó chỉ cần nhận ra vùng nào trong không gian dữ liệu có xác suất thật lớn hơn xác suất sinh.

### 4.2. Điều kiện tại điểm không có mật độ

Nếu cả hai mật độ đều bằng 0 tại một điểm, biểu thức trên không xác định nhưng điểm đó không đóng góp vào kỳ vọng. Nếu chỉ một mật độ dương, nghiệm tối ưu nằm ở biên 0 hoặc 1 theo giới hạn. Các kết luận về discriminator thực tế còn phụ thuộc năng lực mạng, regularization và dữ liệu hữu hạn.

## 5. Liên hệ với Jensen–Shannon divergence

Thay optimal discriminator \(D^*\) vào value function:

\[
\begin{aligned}
V(D^*,G)
&=
\mathbb{E}_{p_{\mathrm{data}}}
\left[
\log\frac{p_{\mathrm{data}}(x)}
{p_{\mathrm{data}}(x)+p_g(x)}
\right]\\
&\quad+
\mathbb{E}_{p_g}
\left[
\log\frac{p_g(x)}
{p_{\mathrm{data}}(x)+p_g(x)}
\right].
\end{aligned}
\]

Đặt phân phối hỗn hợp:

\[
m(x)=\frac{1}{2}
\left(p_{\mathrm{data}}(x)+p_g(x)\right).
\]

Khi đó:

\[
\frac{p_{\mathrm{data}}(x)}
{p_{\mathrm{data}}(x)+p_g(x)}
=\frac{p_{\mathrm{data}}(x)}{2m(x)}.
\]

Tách log và gom kỳ vọng, ta được:

\[
\boxed{
V(D^*,G)
=-\log4
+2\,\operatorname{JSD}
(p_{\mathrm{data}}\|p_g).
}
\]

Jensen–Shannon divergence được định nghĩa:

\[
\operatorname{JSD}(P\|Q)
=\frac{1}{2}D_{\mathrm{KL}}(P\|M)
+\frac{1}{2}D_{\mathrm{KL}}(Q\|M),
\quad M=\frac{P+Q}{2}.
\]

### 5.1. Ý nghĩa của kết quả

- JSD không âm và bằng 0 khi hai phân phối bằng nhau (theo điều kiện tương ứng).
- Với \(p_g=p_{\mathrm{data}}\), JSD bằng 0 và value function đạt \(-\log4\).
- Generator trong GAN minimax lý tưởng đang cố giảm độ khác biệt JSD giữa phân phối sinh và dữ liệu thật, khi discriminator luôn tối ưu.

Đây là kết quả lý thuyết với discriminator tối ưu và giả định phân phối phù hợp. Trong huấn luyện bằng mạng hữu hạn, discriminator không đạt optimum chính xác ở mỗi bước; do đó không thể xem loss thực nghiệm là JSD chính xác.

### 5.2. Hạn chế khi hai phân phối có support ít chồng lấp

Ở giai đoạn đầu, phân phối sinh có thể nằm xa vùng dữ liệu thật. Khi hai support gần như rời nhau, discriminator lý tưởng có thể phân loại rất dễ, và JSD có thể gần hằng số cực đại. Khi đó, tín hiệu gradient hữu ích cho generator theo minimax objective có thể rất yếu.

Đây là một lý do GAN gốc có thể khó huấn luyện dù objective lý thuyết rõ ràng. Non-saturating loss và các objective khác được đề xuất để cải thiện tín hiệu tối ưu trong thực tế.

## 6. Saturating và non-saturating generator loss

### 6.1. Minimax/saturating loss

Generator theo minimax gốc tối thiểu hóa:

\[
\mathcal{L}_{G}^{\mathrm{sat}}
=\mathbb{E}_{z\sim p_z}
[\log(1-D(G(z)))].
\]

Khi discriminator dễ phân biệt fake và cho \(D(G(z))\approx0\), đạo hàm của loss theo logit discriminator có độ lớn nhỏ. Vì thế gradient truyền ngược về generator có thể yếu.

### 6.2. Non-saturating loss

Một lựa chọn thực tế phổ biến là để generator tối thiểu hóa:

\[
\boxed{
\mathcal{L}_{G}^{\mathrm{ns}}
=-\mathbb{E}_{z\sim p_z}
[\log D(G(z))].
}
\]

Generator vẫn muốn discriminator đánh giá fake là real. Objective này không còn là phép tối thiểu trực tiếp thành phần generator của minimax value function, nhưng có cùng mục tiêu điểm tối ưu mong muốn trong điều kiện lý tưởng và thường cho gradient ban đầu mạnh hơn.

### 6.3. So sánh gradient theo logit

Đặt \(a=a_\phi(G(z))\) và \(D(G(z))=\sigma(a)\).

Với saturating loss:

\[
\frac{\partial\log(1-\sigma(a))}{\partial a}
=\sigma(a)=D(G(z)).
\]

Với non-saturating loss:

\[
\frac{\partial[-\log\sigma(a)]}{\partial a}
=\sigma(a)-1=D(G(z))-1.
\]

Nếu \(D(G(z))\) gần 0:

- Saturating gradient gần 0.
- Non-saturating gradient gần \(-1\), có độ lớn lớn hơn.

Đây là gradient theo logit; gradient thực tế theo tham số generator còn nhân với đạo hàm của discriminator và generator theo input/parameters. Tuy vậy, so sánh này giải thích vì sao non-saturating loss thường được dùng.

### 6.4. Không nhầm nhãn generator với nhãn discriminator

Khi cập nhật discriminator:

- Real target = 1.
- Fake target = 0.

Khi cập nhật generator với non-saturating loss:

- Fake target = 1, vì generator muốn discriminator chấm mẫu giả là real.

Nhãn mục tiêu 1 ở lượt generator không có nghĩa mẫu giả trở thành dữ liệu thật. Nó chỉ biểu diễn hướng gradient mà generator cần theo đuổi.

## 7. Các objective GAN thường gặp

GAN gốc là một lựa chọn quan trọng, nhưng nhiều biến thể thay đổi loss để cải thiện gradient hoặc ổn định tối ưu.

### 7.1. Least-squares GAN (LSGAN)

Discriminator dùng hồi quy bình phương đến nhãn:

\[
\mathcal{L}_D
=\frac{1}{2}\mathbb{E}_{x\sim p_{\mathrm{data}}}
[(D(x)-1)^2]
+\frac{1}{2}\mathbb{E}_{z\sim p_z}
[D(G(z))^2].
\]

Generator tối thiểu hóa:

\[
\mathcal{L}_G
=\frac{1}{2}\mathbb{E}_{z\sim p_z}
[(D(G(z))-1)^2].
\]

LSGAN có thể cung cấp gradient khác BCE và giảm một số vấn đề gradient bão hòa, nhưng không loại bỏ mọi bất ổn của adversarial training.

### 7.2. Hinge GAN

Một dạng hinge discriminator loss:

\[
\mathcal{L}_D
=\mathbb{E}_{x\sim p_{\mathrm{data}}}
[\max(0,1-D(x))]
+\mathbb{E}_{z\sim p_z}
[\max(0,1+D(G(z)))].
\]

Generator thường tối thiểu hóa:

\[
\mathcal{L}_G
=-\mathbb{E}_{z\sim p_z}[D(G(z))].
\]

Trong hinge GAN, output \(D\) là score không nhất thiết là xác suất đã chuẩn hóa. Không áp sigmoid chỉ vì tên gọi discriminator.

### 7.3. Wasserstein GAN

WGAN thay phân biệt xác suất bằng critic score và dùng Wasserstein-1 distance:

\[
\min_G\max_{f\in\mathcal{F}_{1}}
\left[
\mathbb{E}_{x\sim p_{\mathrm{data}}}f(x)
-
\mathbb{E}_{z\sim p_z}f(G(z))
\right],
\]

trong đó \(\mathcal{F}_{1}\) là lớp hàm 1-Lipschitz. Critic không xuất xác suất real/fake; nó cho score có thể âm hoặc dương.

Điều kiện Lipschitz có thể được khuyến khích bằng weight clipping trong WGAN ban đầu hoặc gradient penalty trong WGAN-GP. Đây là thay đổi đáng kể về lý thuyết và cách huấn luyện, không phải chỉ thay BCE bằng một hàm loss tùy ý.

### 7.4. Bảng so sánh

| Objective | Output của D/critic | Generator loss | Điểm cần nhớ |
|---|---|---|---|
| GAN gốc, non-saturating | Logit hoặc xác suất sigmoid | \(-\mathbb{E}\log D(G(z))\) | Phổ biến, dùng BCEWithLogits |
| LSGAN | Score thực | Bình phương đến target real | Loss dạng least-squares |
| Hinge GAN | Score thực | \(-\mathbb{E}D(G(z))\) | Margin loss, không diễn giải score thành xác suất |
| WGAN | Critic score | \(-\mathbb{E}f(G(z))\) | Cần ràng buộc Lipschitz |

Không trộn loss của một biến thể với output convention của biến thể khác. Trước khi cài đặt, xác định discriminator trả logits, probabilities hay unrestricted scores.

## 8. Một training loop GAN bằng PyTorch

Ví dụ dưới đây dùng GAN gốc với **non-saturating generator loss** và discriminator trả logits. Hai mạng và hai optimizer được cập nhật riêng.

### 8.1. Discriminator update

Với batch real \(x\) và noise \(z\):

\[
\mathcal{L}_D
=\frac{1}{2}
\left[
\operatorname{BCELogits}(a_D(x),1)
+
\operatorname{BCELogits}(a_D(G(z)),0)
\right].
\]

Mẫu giả được detach trong lượt này để gradient discriminator không lan ngược vào generator.

### 8.2. Generator update

Sau khi cập nhật discriminator, lấy noise mới và tối thiểu hóa:

\[
\mathcal{L}_G
=\operatorname{BCELogits}(a_D(G(z)),1).
\]

Ở lượt này, discriminator đóng vai trò cung cấp gradient cho generator. Ta không cập nhật tham số discriminator.

### 8.3. Code mẫu

```python
import torch
import torch.nn as nn

criterion = nn.BCEWithLogitsLoss()

# Giả định G(z) tạo tensor cùng shape với ảnh real.
# D(x) trả logits shape [batch_size, 1], không có sigmoid cuối.
G = Generator(latent_dim=latent_dim).to(device)
D = Discriminator().to(device)

optimizer_G = torch.optim.Adam(
    G.parameters(), lr=2e-4, betas=(0.5, 0.999)
)
optimizer_D = torch.optim.Adam(
    D.parameters(), lr=2e-4, betas=(0.5, 0.999)
)

for epoch in range(num_epochs):
    for batch in train_loader:
        real = batch[0] if isinstance(batch, (tuple, list)) else batch
        real = real.to(device)
        batch_size = real.size(0)

        # -------------------------
        # 1) Update discriminator
        # -------------------------
        optimizer_D.zero_grad(set_to_none=True)

        z = torch.randn(batch_size, latent_dim, device=device)
        fake = G(z)

        logits_real = D(real)
        logits_fake = D(fake.detach())

        loss_D_real = criterion(
            logits_real, torch.ones_like(logits_real)
        )
        loss_D_fake = criterion(
            logits_fake, torch.zeros_like(logits_fake)
        )
        loss_D = 0.5 * (loss_D_real + loss_D_fake)

        loss_D.backward()
        optimizer_D.step()

        # Clear discriminator gradients before generator update.
        optimizer_D.zero_grad(set_to_none=True)

        # -------------------------
        # 2) Update generator
        # -------------------------
        for parameter in D.parameters():
            parameter.requires_grad_(False)

        optimizer_G.zero_grad(set_to_none=True)
        z = torch.randn(batch_size, latent_dim, device=device)
        fake_for_G = G(z)
        logits_fake_for_G = D(fake_for_G)

        # Generator wants fake samples classified as real (target = 1).
        loss_G = criterion(
            logits_fake_for_G,
            torch.ones_like(logits_fake_for_G),
        )

        loss_G.backward()
        optimizer_G.step()

        for parameter in D.parameters():
            parameter.requires_grad_(True)

    print(
        f"epoch={epoch} "
        f"D_loss={loss_D.item():.4f} "
        f"G_loss={loss_G.item():.4f}"
    )
```

Đây là khung minh họa; `Generator`, `Discriminator`, `train_loader`, `latent_dim`, `device` và `num_epochs` cần được định nghĩa theo dataset. Nếu loader trả thêm label, ví dụ lấy tensor đầu tiên làm ảnh đầu vào.

### 8.4. Vì sao phải detach và tách optimizer?

- `fake.detach()` trong D step ngăn gradient discriminator cập nhật generator.
- Dùng optimizer riêng bảo đảm mỗi optimizer chỉ cập nhật tham số của mạng tương ứng.
- Trong G step, D parameters được tạm đóng gradient, nhưng phép đạo hàm của D theo input fake vẫn được tính để gradient truyền về G.
- Dùng noise mới cho G step giúp generator tối ưu theo discriminator vừa được cập nhật.

`requires_grad_(False)` không tự ngăn các stateful layers như BatchNorm cập nhật running statistics khi module vẫn ở train mode. Nếu discriminator có BatchNorm hoặc Dropout, cần xác định rõ hành vi ở G step và giữ nhất quán với kiến trúc đã chọn. Một số GAN hiện đại hạn chế BatchNorm trong discriminator và dùng normalization khác.

## 9. Tốc độ học và số bước cập nhật hai mạng

Không bắt buộc mỗi iteration chỉ cập nhật discriminator một lần và generator một lần. Có thể cập nhật discriminator nhiều lần trước một bước generator, đặc biệt trong WGAN hoặc khi critic cần theo kịp generator.

### 9.1. Update ratio

Gọi \(n_D\) là số bước discriminator và \(n_G\) là số bước generator trong một chu kỳ. Tỷ lệ này ảnh hưởng đến tốc độ mỗi người chơi thích nghi.

- D cập nhật quá ít: discriminator có thể không học được tín hiệu phân biệt hữu ích.
- D cập nhật quá nhiều hoặc quá mạnh: discriminator có thể áp đảo, khiến generator nhận gradient khó tối ưu.
- G cập nhật quá nhiều khi D yếu: generator có thể khai thác điểm yếu tạm thời của D mà không cải thiện phân phối thật.

WGAN ban đầu thường dùng nhiều critic steps cho mỗi generator step; các cấu hình GAN khác có thể dùng 1:1 hoặc tỷ lệ khác. Không có một tỷ lệ tối ưu phổ quát.

### 9.2. Learning rate và TTUR

Two Time-Scale Update Rule (TTUR) dùng learning rates khác nhau cho generator và discriminator. Ý tưởng là cho hai mạng thích nghi ở tốc độ khác nhau thay vì ép dùng cùng một learning rate.

Khi thử TTUR, giữ các yếu tố khác cố định và theo dõi:

- Gradient norms của G và D.
- D loss trên real/fake.
- G loss.
- Chất lượng và độ đa dạng mẫu qua thời gian.
- Metric phân phối trên validation samples.

Learning rate lớn hơn không đồng nghĩa một mạng luôn học tốt hơn; optimizer, batch size, normalization và kiến trúc đều ảnh hưởng.

## 10. Dấu hiệu mất cân bằng và mode collapse

### 10.1. Discriminator quá mạnh

Các dấu hiệu có thể gồm:

- D phân loại gần như mọi real/fake với độ tin cậy cao.
- \(D(G(z))\) gần 0 trong thời gian dài.
- Saturating generator loss cho gradient yếu.
- G loss không giảm hoặc mẫu sinh không cải thiện.

Biện pháp có thể thử:

- Dùng non-saturating generator loss.
- Giảm learning rate hoặc số bước D.
- Tăng capacity/learning rate G nếu G thực sự underfit.
- Dùng regularization phù hợp cho D.
- Kiểm tra preprocessing real/fake có nhất quán không.

Không nên cố tình làm D yếu đến mức không phân biệt được dữ liệu; G cần một critic đủ tốt để cung cấp tín hiệu có ý nghĩa.

### 10.2. Generator quá mạnh hoặc discriminator yếu

Nếu D không phân biệt được ngay cả các mẫu giả kém chất lượng, gradient của nó có thể ít thông tin. Có thể cần:

- Kiểm tra D có đủ capacity và input pipeline đúng không.
- Tăng learning rate hoặc số bước D trong phạm vi hợp lý.
- Dùng normalization/regularization phù hợp.
- Xem D accuracy cùng sample quality, tránh diễn giải riêng lẻ.

### 10.3. Mode collapse

**Mode collapse** xảy ra khi generator tạo ra ít kiểu mẫu dù dữ liệu thật có nhiều mode. Ví dụ, tập ảnh có nhiều lớp và kiểu dáng nhưng generator lặp đi lặp lại một số mẫu tương tự vì chúng đủ đánh lừa discriminator hiện tại.

Một số dạng:

- **Complete collapse:** nhiều noise vectors tạo output gần như giống nhau.
- **Partial collapse:** chỉ một phần modes của dữ liệu được tạo.
- **Mode dropping:** generator bỏ qua một số mode thật.

Mode collapse không nhất thiết làm G loss tăng rõ rệt. Discriminator hiện tại có thể đã bị đánh lừa bởi một tập mẫu ít đa dạng.

### 10.4. Vì sao mode collapse có thể xảy ra?

- Generator khai thác một số vùng mà discriminator đánh giá cao.
- Discriminator không bao quát được mọi mode dữ liệu.
- Gradient và cập nhật đối kháng dao động, không ổn định.
- Latent mapping bỏ qua một phần chiều noise.
- Batch diversity hoặc dữ liệu huấn luyện không đủ đại diện.

### 10.5. Biện pháp giảm mode collapse

| Biện pháp | Mục đích | Lưu ý |
|---|---|---|
| Minibatch discrimination / minibatch features | Cho D biết các mẫu fake có quá giống nhau không | Tăng chi phí và thay đổi D architecture |
| Feature matching | G khớp thống kê feature trung gian của real | Objective phụ trợ, cần chọn layer |
| Unrolled GAN | Cho G tính đến phản ứng cập nhật D trong vài bước | Tốn compute/memory |
| Diversity regularization | Khuyến khích latent khác nhau tạo output khác nhau | Có thể làm giảm fidelity nếu đặt quá mạnh |
| WGAN/WGAN-GP hoặc hinge loss | Thay đổi tín hiệu tối ưu và regularization | Không bảo đảm loại bỏ collapse |
| Data augmentation | Giúp D học đặc trưng ổn định hơn | Augmentation phải hợp lệ với dữ liệu |

Không có một kỹ thuật nào bảo đảm tránh collapse cho mọi dataset. Cần quan sát mẫu qua nhiều latent seeds và đánh giá cả chất lượng lẫn độ bao phủ phân phối.

## 11. Đánh giá generator và discriminator

GAN không có một validation loss đơn giản phản ánh đầy đủ chất lượng sinh dữ liệu. Cần đánh giá riêng năng lực phân biệt của D, chất lượng mẫu của G, độ đa dạng và mức độ gần phân phối dữ liệu thật.

### 11.1. Vì sao không thể chỉ nhìn GAN loss?

- D loss thấp có thể nghĩa là D phân biệt dễ, nhưng không cho biết G đang tiến bộ hay không.
- D loss cao có thể do D yếu, do G tốt, hoặc do training mất cân bằng.
- G loss giảm có thể do G khai thác điểm yếu của D hiện tại, không nhất thiết phân phối sinh gần dữ liệu thật hơn.
- Hai objective loss phụ thuộc vào nhau và có thể dao động ngay cả khi sample quality cải thiện.

Do đó, hãy lưu sample grids qua các checkpoint, dùng fixed latent seeds để so sánh trực quan và tính metric phân phối trên tập mẫu độc lập.

### 11.2. Discriminator diagnostics

Theo dõi:

- Real logits và fake logits theo epoch.
- Tỷ lệ D dự đoán đúng trên real/fake validation batches.
- Histogram xác suất D(real) và D(fake).
- Gradient norms và parameter update magnitudes.
- Khả năng phân biệt real/fake sau khi generator thay đổi.

Nếu D accuracy luôn gần 100%, có thể D đang áp đảo, nhưng cũng cần kiểm tra preprocessing và khả năng real/fake có artifact khác nhau. Nếu accuracy gần 50%, không thể tự kết luận generator tốt.

### 11.3. Generator diagnostics

Theo dõi:

- Sample grid từ cùng một tập latent vectors qua các checkpoint.
- Độ đa dạng giữa nhiều noise vectors.
- Mẫu sinh có phủ nhiều mode/nhóm dữ liệu không.
- Độ nhạy output khi thay đổi từng chiều latent.
- Tính ổn định của chất lượng mẫu qua nhiều random seeds.

Nếu mọi latent vector tạo output gần giống nhau, đó là dấu hiệu latent code chưa được khai thác đầy đủ hoặc mode collapse.

### 11.4. Inception Score (IS)

Với ảnh, Inception Score dùng classifier pretrained để đánh giá hai đặc điểm: dự đoán class rõ ràng cho từng ảnh và phân phối class đa dạng trên toàn bộ tập ảnh.

\[
\operatorname{IS}
=\exp\left(
\mathbb{E}_{x}
D_{\mathrm{KL}}(p(y\mid x)\|p(y))
\right).
\]

IS cao thường được diễn giải là ảnh có class confidence cao và tập ảnh có class diversity. Tuy nhiên, IS phụ thuộc classifier pretrained, không so sánh trực tiếp tốt với dữ liệu ngoài miền classifier và có thể bỏ sót mode không được classifier nhận diện.

### 11.5. Fréchet Inception Distance (FID)

FID so sánh feature distributions của ảnh thật và ảnh sinh trong không gian embedding của một mạng pretrained. Thường xấp xỉ hai phân phối feature bằng Gaussian:

\[
\operatorname{FID}
=\|\mu_r-\mu_g\|_2^2
+
\operatorname{Tr}
\left(
\Sigma_r+\Sigma_g
-2(\Sigma_r\Sigma_g)^{1/2}
\right).
\]

Trong đó \(\mu_r,\Sigma_r\) là mean/covariance của real features; \(\mu_g,\Sigma_g\) tương ứng với generated features. FID thấp hơn thường tốt hơn trong cùng một protocol.

FID phụ thuộc số lượng mẫu, preprocessing, resize/crop, feature extractor và cách tính covariance. So sánh FID chỉ có ý nghĩa khi protocol thống nhất. FID cũng không đo trực tiếp semantic correctness, fairness hoặc độ hữu ích của từng mẫu.

### 11.6. Precision và recall cho generative models

Precision thường phản ánh tỷ lệ mẫu sinh nằm gần manifold/region của dữ liệu thật (sample fidelity). Recall phản ánh mức độ generator bao phủ các vùng/mode của dữ liệu thật (coverage). Một mô hình có thể precision cao nhưng recall thấp nếu sinh rất giống thật nhưng chỉ tạo vài kiểu mẫu.

Các metric precision/recall phụ thuộc embedding, neighborhood definition và estimator. Cần báo rõ phương pháp, số mẫu và feature space.

### 11.7. Human evaluation và domain metrics

Với âm thanh, văn bản, chuỗi thời gian hoặc dữ liệu đồ thị, metric ảnh như FID/IS không phù hợp. Có thể cần:

- Human evaluation theo rubric rõ ràng.
- Domain-specific validity/constraint checks.
- Diversity và coverage metrics phù hợp dữ liệu.
- Downstream utility: dùng mẫu sinh để tăng dữ liệu huấn luyện rồi đo hiệu quả.
- Privacy/memorization checks nếu dữ liệu nhạy cảm.

Không thay thế kiểm tra chuyên môn bằng một metric tổng hợp duy nhất.

## 12. Conditional GAN: khi generator và discriminator nhận điều kiện

GAN có thể tạo dữ liệu có điều kiện \(y\), chẳng hạn class label, văn bản mô tả, ảnh đầu vào hoặc metadata.

Generator nhận cả noise và điều kiện:

\[
\tilde{x}=G(z,y).
\]

Discriminator nhận mẫu và điều kiện:

\[
D(x,y).
\]

Objective conditional GAN:

\[
\min_G\max_D
\mathbb{E}_{(x,y)\sim p_{\mathrm{data}}}
[\log D(x,y)]
+
\mathbb{E}_{z\sim p_z,y}
[\log(1-D(G(z,y),y))].
\]

Discriminator cần kiểm tra cả tính real của mẫu lẫn sự phù hợp với điều kiện. Generator cần tạo mẫu vừa có chất lượng vừa tương thích \(y\).

### 12.1. Ví dụ

- Class-conditional image GAN: \(y\) là class label.
- Text-to-image GAN: \(y\) là embedding của mô tả văn bản.
- Image-to-image translation: điều kiện có thể là ảnh nguồn hoặc bản đồ segmentation.
- Time-series GAN: điều kiện có thể là nhóm thiết bị, lịch hoặc biến ngoại sinh.

Với conditional GAN, phải đảm bảo real pairs \((x,y)\) và fake pairs \((G(z,y),y)\) được tạo nhất quán. Nếu nhãn bị lệch hoặc discriminator có thể nhận ra artifact tương quan với label, mô hình có thể học shortcut thay vì quan hệ điều kiện mong muốn.

## 13. Một số kỹ thuật ổn định huấn luyện

### 13.1. Spectral normalization

Spectral normalization chuẩn hóa trọng số của layer theo spectral norm (giá trị kỳ dị lớn nhất), giúp kiểm soát độ nhạy của discriminator/critic và có thể hỗ trợ điều kiện Lipschitz gần đúng.

Kỹ thuật này thường dùng trong discriminator của GAN ảnh. Nó không bảo đảm hội tụ nhưng có thể hạn chế discriminator trở nên quá nhạy với một số hướng input.

### 13.2. Gradient penalty

Trong WGAN-GP, gradient penalty khuyến khích norm gradient của critic theo input gần 1 trên các điểm nội suy giữa real và fake:

\[
\mathcal{L}_{\mathrm{GP}}
=\lambda
\mathbb{E}_{\hat{x}}
\left[
(\|\nabla_{\hat{x}}f(\hat{x})\|_2-1)^2
\right].
\]

Gradient penalty được thêm vào critic objective theo dấu tương ứng với cách định nghĩa loss. Nó là một cách khuyến khích Lipschitz behavior, không phải chứng minh toàn cục critic đã 1-Lipschitz.

### 13.3. One-sided label smoothing

Trong discriminator BCE, có thể thay nhãn real 1 bằng giá trị nhỏ hơn 1, chẳng hạn 0.9. Cách này làm giảm xu hướng D quá tự tin trên real samples. Không nhất thiết phải smooth nhãn fake; smoothing cả hai phía có thể thay đổi mục tiêu theo cách không mong muốn.

### 13.4. Instance noise

Thêm nhiễu nhỏ vào real và fake inputs của D có thể làm hai phân phối có support chồng lấp hơn trong giai đoạn đầu. Có thể giảm noise theo thời gian. Nếu noise quá lớn hoặc không được giảm hợp lý, D sẽ học phân biệt một bài toán đã bị biến đổi quá nhiều.

### 13.5. Data augmentation

Augmentation có thể giúp D học đặc trưng bền vững hơn, nhất là khi dataset nhỏ. Với GAN, augmentation phải được áp dụng nhất quán cho real và fake theo đúng mục tiêu. Augmentation không hợp lệ với miền dữ liệu có thể xóa mất đặc trưng cần sinh.

### 13.6. Exponential moving average (EMA) của generator

Có thể duy trì bản sao trung bình trượt của tham số G:

\[
\theta_{\mathrm{EMA}}
\leftarrow
\alpha\theta_{\mathrm{EMA}}
+(1-\alpha)\theta.
\]

EMA thường tạo checkpoint generator ổn định hơn để sampling/evaluation. Cần ghi rõ dùng raw G hay EMA G khi báo metric; không so sánh hai protocol khác nhau.

## 14. Dữ liệu và kiến trúc phải nhất quán

### 14.1. Chuẩn hóa input/output

Nếu generator dùng output activation `tanh`, dữ liệu thật thường được scale về \([-1,1]\). Nếu generator dùng sigmoid, dữ liệu thường nằm trong \([0,1]\). Real và fake phải có cùng:

- Shape và thứ tự channel.
- Dtype và numerical range.
- Resize/crop/normalization.
- Color space hoặc feature convention.

Nếu real images được chuẩn hóa về \([-1,1]\) nhưng fake images nằm trong \([0,1]\), discriminator có thể phân biệt chỉ bằng range pixel. Generator khi đó học khắc phục preprocessing mismatch thay vì học phân phối ảnh.

### 14.2. Tránh shortcut trong discriminator

Discriminator chỉ nên nhận tín hiệu có ý nghĩa về mẫu. Các shortcut phổ biến:

- Real và fake được resize bằng hai pipeline khác nhau.
- Real có compression artifacts nhưng fake không có, hoặc ngược lại.
- Một nguồn có padding/border khác nguồn còn lại.
- Real và fake có dtype hoặc range khác nhau.
- Batch real/fake được tạo từ các nguồn có metadata dễ nhận biết.

Hãy kiểm tra bằng cách huấn luyện một classifier đơn giản trên preprocessing pipeline hoặc trực quan hóa real/fake sau mọi phép biến đổi. Nếu classifier phân biệt chỉ bằng artifact, GAN sẽ học sai mục tiêu.

### 14.3. Batch composition

Khi D nhận một batch real và một batch fake, loss nên cân bằng cách đóng góp của hai nhóm theo protocol đã định. Nếu số lượng real/fake khác nhau, cần hiểu reduction mặc định của loss và quyết định weighting. Nếu không, nhóm có nhiều phần tử hơn có thể chi phối gradient.

### 14.4. Kiến trúc generator và discriminator

Với ảnh, convolutional architectures thường khai thác locality và cấu trúc không gian:

- Generator dùng latent projection rồi upsampling/transposed convolutions để tăng resolution.
- Discriminator dùng convolution/downsampling để trích xuất feature và cuối cùng xuất logit/score.
- Residual blocks, attention hoặc multi-scale features có thể hỗ trợ dữ liệu độ phân giải cao.

Với âm thanh, văn bản, chuỗi thời gian và đồ thị, kiến trúc cần phản ánh cấu trúc tương ứng: convolution 1D, recurrent/Transformer, graph message passing hoặc mô hình nhiều chiều. Không nên bê nguyên kiến trúc ảnh sang mọi modality.

## 15. Quy trình huấn luyện và đánh giá có thể tái lập

1. **Xác định dữ liệu:** modality, sample definition, kích thước, range, preprocessing và train/validation/test split.
2. **Chọn latent prior:** dimension, Gaussian hay uniform, và cách lấy noise.
3. **Thiết kế G/D:** xác định output shape, output activation và logits/score convention.
4. **Chọn objective:** GAN BCE non-saturating, LSGAN, hinge hay WGAN; không trộn loss giữa các biến thể.
5. **Xác định update schedule:** số D steps/G steps, optimizer, learning rates và batch size.
6. **Kiểm tra một batch:** shape, dtype, range, labels và gradient flow.
7. **Huấn luyện:** log D real/fake, G loss, gradient norms và sample grids cố định.
8. **Chẩn đoán:** kiểm tra D quá mạnh/yếu, mode collapse và sample diversity.
9. **Chọn checkpoint:** dùng validation samples/metrics; chỉ đánh giá test sau khi khóa lựa chọn.
10. **Báo cáo:** ghi seed, architecture, objective, optimizer, schedule, preprocessing, số mẫu đánh giá và metric protocol.

### 15.1. Bảng theo dõi một run

| Nhóm | Thông tin cần lưu |
|---|---|
| Data | Dataset version, split, preprocessing, normalization |
| Generator | Kiến trúc, latent dimension, output activation |
| Discriminator | Kiến trúc, logits/score convention, normalization |
| Objective | Loss variant, labels, reduction, regularization |
| Optimization | Optimizers, learning rates, betas, update ratio |
| Sampling | Fixed latent seeds, checkpoint raw/EMA |
| Evaluation | Metric, feature extractor, số mẫu, preprocessing |
| Reproducibility | Random seeds, framework versions, hardware |

## 16. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng cùng nhãn fake=0 cho G step | Generator học làm D nhận fake | Với non-saturating loss, đặt target G là real=1 |
| Không detach fake ở D step | Gradient D step chạy ngược vào G ngoài ý muốn | Dùng `fake.detach()` khi cập nhật D |
| Cập nhật optimizer D trong G step | Tham số D thay đổi ngoài lịch đã định | Tách optimizer và freeze D parameters trong G step |
| Áp sigmoid rồi dùng BCEWithLogitsLoss | Sigmoid bị áp hai lần | Dùng logits thô với BCEWithLogitsLoss |
| Dùng sigmoid cho WGAN critic | Hạn chế score và sai objective | Critic WGAN trả score không giới hạn |
| Discriminator quá mạnh | Saturating generator gradient có thể rất yếu | Non-saturating loss, regularization, điều chỉnh update ratio |
| Chỉ nhìn accuracy 50% | Có thể nhầm D underfit với equilibrium | Xem sample quality, diversity, logits và metric phân phối |
| Chỉ nhìn G loss | Không thấy mode collapse hoặc D shortcut | Theo dõi sample grids, coverage và FID/metric phù hợp |
| Preprocessing real/fake khác nhau | D học artifact thay vì nội dung | Dùng pipeline nhất quán và kiểm tra range/shape |
| Generator output range sai | D phân biệt nguồn chỉ từ scale | Đồng bộ activation và normalization |
| Quá nhiều D steps hoặc learning rate D cao | G không theo kịp critic | Điều chỉnh TTUR/update ratio bằng validation |
| Mode collapse | Mẫu lặp lại, thiếu coverage | Kiểm tra latent usage, thử objective/regularization khác |
| Chọn checkpoint chỉ theo training loss | Có thể chọn model có metric/samples kém | Chọn theo validation sample quality và metric |
| So FID giữa protocol khác nhau | Kết luận không công bằng | Đồng nhất sample count, preprocessing và feature extractor |

## 17. Bài tập tự luyện

**Câu 1 — Vai trò.** Generator và discriminator nhận đầu vào gì, tạo đầu ra gì và tối ưu mục tiêu nào?

**Câu 2 — Minimax.** Viết value function của GAN gốc và giải thích vì sao D maximize còn G minimize.

**Câu 3 — Optimal discriminator.** Với \(p_{\mathrm{data}}(x)=0.6\) và \(p_g(x)=0.4\), tính \(D^*(x)\). Nếu hai mật độ bằng nhau thì sao?

**Câu 4 — Equilibrium.** Khi \(p_g=p_{\mathrm{data}}\), discriminator tối ưu cho xác suất real bao nhiêu? Value function tại điểm này bằng bao nhiêu?

**Câu 5 — JSD.** Nêu mối liên hệ giữa value function với optimal discriminator và Jensen–Shannon divergence.

**Câu 6 — Generator losses.** Viết saturating và non-saturating generator losses. Vì sao non-saturating thường có gradient ban đầu mạnh hơn khi \(D(G(z))\) gần 0?

**Câu 7 — Nhãn trong code.** Khi cập nhật D, nhãn real/fake là gì? Khi cập nhật G bằng non-saturating loss, target cho fake là gì?

**Câu 8 — Detach.** Vì sao phải dùng `fake.detach()` khi cập nhật discriminator?

**Câu 9 — Mode collapse.** Nêu một dấu hiệu và hai biện pháp có thể thử để giảm mode collapse.

**Câu 10 — Đánh giá.** Vì sao discriminator accuracy gần 50% chưa đủ chứng minh GAN đã hội tụ? Nêu hai cách đánh giá bổ sung.

### Đáp án tự đối chiếu

1. G nhận noise \(z\), tạo fake \(G(z)\), muốn D đánh giá fake là real. D nhận real/fake và học phân biệt nguồn.
2. \(V(D,G)=\mathbb{E}_{p_{\mathrm{data}}}\log D(x)+\mathbb{E}_{p_z}\log(1-D(G(z)))\). D maximize để nhận đúng real/fake; G minimize thành phần fake để tăng D(G(z)).
3. \(D^*=0.6/(0.6+0.4)=0.6\). Nếu hai mật độ bằng nhau, \(D^*=0.5\).
4. \(D^*=1/2\); \(V(D^*,G)=-\log4\), vì JSD bằng 0.
5. \(V(D^*,G)=-\log4+2\operatorname{JSD}(p_{\mathrm{data}}\|p_g)\). Trong điều kiện discriminator tối ưu, G minimax giảm JSD.
6. Saturating: \(\mathbb{E}\log(1-D(G(z)))\). Non-saturating: \(-\mathbb{E}\log D(G(z))\). Theo logit \(a\), gradient lần lượt là \(D(G(z))\) và \(D(G(z))-1\); khi D gần 0, gradient saturating gần 0 còn non-saturating gần -1.
7. D step: real target 1, fake target 0. G non-saturating step: fake target 1.
8. Detach ngăn gradient từ D loss truyền qua fake về tham số G; chỉ D được cập nhật trong lượt này.
9. Nhiều noise vectors tạo output gần như giống nhau. Có thể thử minibatch discrimination/feature matching, WGAN-GP/hinge, diversity regularization hoặc điều chỉnh kiến trúc/schedule.
10. D accuracy 50% cũng có thể do D underfit hoặc pipeline lỗi. Đánh giá thêm sample grids qua fixed latent seeds, FID/IS nếu phù hợp, precision/recall hoặc domain/human evaluation.

## Ghi nhớ

- Generator biến latent noise thành mẫu; discriminator phân biệt mẫu thật và giả.
- GAN gốc là trò chơi \(\min_G\max_D V(D,G)\); mỗi mạng cập nhật tham số riêng.
- Optimal discriminator là \(D^*(x)=p_{\mathrm{data}}(x)/(p_{\mathrm{data}}(x)+p_g(x))\).
- Khi hai phân phối trùng nhau, \(D^*=1/2\), JSD bằng 0 và value function đạt \(-\log4\) trong thiết lập lý tưởng.
- Minimax generator loss có thể saturate; non-saturating loss thường cho gradient mạnh hơn khi D dễ phân biệt fake.
- Khi cập nhật D, fake target là 0; khi cập nhật G bằng non-saturating loss, fake target là 1.
- Detach fake ở D step và tách optimizer/gradient của hai mạng.
- Mode collapse là vấn đề về diversity/coverage; loss thấp không bảo đảm generator bao phủ dữ liệu.
- FID, IS, precision/recall, human/domain metrics đánh giá những khía cạnh khác nhau; protocol phải nhất quán.
- Kiểm tra preprocessing, output range, logits/score convention, update ratio và validation samples khi chẩn đoán GAN.

Generator và discriminator tạo nên một trò chơi tối ưu đối kháng: G học phân phối sinh, D học ranh giới phân biệt, và mỗi mạng liên tục điều chỉnh trước đối thủ. Hiểu minimax objective, optimal discriminator, gradient của generator và cách đánh giá phân phối giúp ta thiết kế quy trình GAN có cơ sở hơn trong **AI_DEEP_LEARNING**.
