# Mode collapse, mất cân bằng huấn luyện và tín hiệu hội tụ sai lệch

Generative adversarial network (GAN) học cách sinh dữ liệu thông qua một trò chơi giữa hai mạng nơ-ron: **generator** tạo mẫu giả và **discriminator** phân biệt mẫu thật với mẫu do generator tạo. Khi huấn luyện cân bằng và đủ tốt, phân phối dữ liệu sinh \(p_g\) có thể tiến gần phân phối dữ liệu thật \(p_{\mathrm{data}}\).

Tuy nhiên, GAN có thể gặp **mode collapse**: generator tạo ra một số ít kiểu mẫu lặp lại dù latent input thay đổi. Một lỗi liên quan là **mất cân bằng huấn luyện**, khi discriminator quá mạnh hoặc quá yếu so với generator, khiến gradient không còn cung cấp tín hiệu hữu ích. Đặc biệt, loss giảm, discriminator accuracy gần 50%, hoặc một chỉ số chất lượng mẫu tăng không đủ để chứng minh mô hình đã hội tụ đúng.

Bài học tập trung vào cách hiểu động lực GAN, nhận diện mode collapse, chẩn đoán mất cân bằng, chọn objective và regularization phù hợp, theo dõi độ đa dạng và thiết kế thí nghiệm có thể tái lập. Trọng tâm là chất lượng của toàn bộ phân phối sinh, không chỉ một vài mẫu đẹp.

Bài học thuộc chương **Mạng sinh đối kháng** trong module **AI_DEEP_LEARNING**: thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

> **Nguyên tắc chẩn đoán:** GAN tốt cần đồng thời tạo mẫu hợp lý và bao phủ được nhiều kiểu dữ liệu thật. Một generator có thể tạo ảnh rất sắc nét nhưng chỉ tạo vài mode; một discriminator có accuracy 50% có thể đang ở cân bằng, nhưng cũng có thể chỉ đang đoán ngẫu nhiên vì underfit.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả GAN như trò chơi minimax giữa generator và discriminator.
2. Diễn giải mục tiêu tối ưu và cân bằng Nash lý tưởng của GAN.
3. Phân biệt mode collapse hoàn toàn, một phần và collapse có điều kiện.
4. Giải thích vì sao generator có thể bỏ qua nhiều vùng latent.
5. Nhận diện discriminator quá mạnh, quá yếu và overfit.
6. Hiểu vì sao loss/accuracy đơn lẻ có thể tạo tín hiệu hội tụ sai lệch.
7. Đọc generator loss, discriminator loss, logits, gradient norms và sample diversity cùng nhau.
8. So sánh minimax, non-saturating, hinge và Wasserstein objectives.
9. Sử dụng spectral normalization, gradient penalty, R1 và data augmentation có kiểm soát.
10. Giải thích TTUR, update ratio, feature matching, minibatch discrimination và unrolled GAN.
11. Đánh giá GAN bằng FID, KID, precision/recall, density/coverage và kiểm tra memorization.
12. Xây dựng training loop GAN cơ bản bằng PyTorch.
13. Thiết kế quy trình chẩn đoán mode collapse và mất cân bằng có thể lặp lại.
14. Thực hiện ablation và báo cáo kết quả theo nhiều seed, nhiều metric.

## 2. GAN gồm generator và discriminator

### 2.1. Generator

Generator ánh xạ latent noise \(z\) sang một mẫu tổng hợp:

\[
z\sim p(z),\qquad \tilde x=G_\theta(z).
\]

Prior phổ biến là Gaussian chuẩn hoặc uniform distribution. Generator học biến đổi các latent samples thành dữ liệu có đặc trưng giống dữ liệu thật.

### 2.2. Discriminator

Discriminator nhận mẫu x và trả score:

\[
D_\phi(x)\in(0,1),
\]

trong GAN cơ bản với sigmoid output, giá trị càng gần 1 càng nghiêng về real; càng gần 0 càng nghiêng về fake. Trong các biến thể hinge hoặc Wasserstein, discriminator/critic có thể trả score thực không bị giới hạn trong [0,1], nên không diễn giải như xác suất.

### 2.3. Phân phối sinh

Nếu \(z\sim p(z)\) và \(\tilde x=G(z)\), generator xác định phân phối sinh \(p_g\). Mục tiêu của GAN là làm \(p_g\) gần \(p_{\mathrm{data}}\). Việc học không yêu cầu mô hình viết ra likelihood tường minh cho từng mẫu, vì discriminator cung cấp tín hiệu đối kháng.

### 2.4. Huấn luyện luân phiên

Một bước huấn luyện thường gồm:

1. Cập nhật discriminator bằng batch real và fake đã detach khỏi generator;
2. Cập nhật generator để làm discriminator đánh giá fake là real;
3. Lặp lại theo lịch update đã chọn.

Hai mạng có mục tiêu đối nghịch. Cập nhật một mạng làm thay đổi mục tiêu tối ưu tức thời của mạng còn lại, nên GAN là bài toán tối ưu động chứ không đơn giản là tối thiểu hóa một loss cố định.

## 3. Objective minimax và cân bằng lý tưởng

### 3.1. Hàm mục tiêu gốc

GAN nguyên bản định nghĩa trò chơi:

\[
\min_G\max_D V(D,G)
=
\mathbb E_{x\sim p_{\mathrm{data}}}[\log D(x)]
+
\mathbb E_{z\sim p(z)}[\log(1-D(G(z)))].
\]

Discriminator tối đa hóa khả năng phân biệt real/fake; generator tối thiểu hóa mục tiêu này để fake khó phân biệt hơn.

### 3.2. Discriminator tối ưu khi generator cố định

Với một generator cố định, discriminator tối ưu theo từng x có dạng:

\[
D^*(x)=
\frac{p_{\mathrm{data}}(x)}
{p_{\mathrm{data}}(x)+p_g(x)}.
\]

Nếu hai phân phối trùng nhau, \(p_g=p_{\mathrm{data}}\), thì:

\[
D^*(x)=\frac12.
\]

Đây là trực giác quan trọng của cân bằng lý tưởng: discriminator không thể phân biệt tốt hơn đoán 50/50 khi hai phân phối thật sự giống nhau.

### 3.3. Jensen-Shannon divergence

Khi thay discriminator bằng nghiệm tối ưu, objective GAN gốc liên hệ với Jensen-Shannon divergence:

\[
V(D^*,G)
=
-\log 4+
2\,JS(p_{\mathrm{data}}\|p_g).
\]

Điều này giải thích mục tiêu lý thuyết, nhưng không có nghĩa gradient thực tế luôn ổn định. Trong không gian dữ liệu phức tạp, hai phân phối có thể gần như không overlap; discriminator dễ phân biệt hoàn hảo và gradient minimax cho generator có thể yếu.

### 3.4. Cân bằng Nash không đồng nghĩa loss có một giá trị cố định

Cân bằng lý tưởng nói về quan hệ giữa phân phối thật và phân phối sinh, không chỉ một con số loss. Mạng hữu hạn, optimizer, batch sampling, regularization và dữ liệu hữu hạn khiến quá trình thực tế hiếm khi đạt nghiệm lý tưởng chính xác.

## 4. Mode collapse là gì?

**Mode** là một vùng hoặc kiểu mẫu có xác suất đáng kể trong phân phối dữ liệu. Ví dụ, tập ảnh khuôn mặt có nhiều kiểu tóc, góc nhìn, biểu cảm, độ tuổi và điều kiện ánh sáng. Một generator bị mode collapse có thể tạo ảnh nhìn hợp lý nhưng lặp đi lặp lại cùng vài kiểu khuôn mặt.

Về mặt phân phối, generator không bao phủ đầy đủ các vùng quan trọng của \(p_{\mathrm{data}}\). Latent inputs khác nhau có thể bị ánh xạ tới các đầu ra giống hoặc rất gần nhau.

### 4.1. Complete mode collapse

Generator tạo gần như một mẫu hoặc một nhóm mẫu rất hẹp, bất kể latent input thay đổi. Ví dụ, nhiều noise vectors đều sinh ảnh gần như cùng một tư thế.

### 4.2. Partial mode collapse

Generator tạo được nhiều kiểu mẫu nhưng bỏ sót một số mode. Một mô hình sinh chữ số có thể tạo tốt các chữ số 0, 1, 2, 3 nhưng hiếm khi tạo 7 hoặc 9.

### 4.3. Intra-class collapse

Trong GAN có điều kiện hoặc dữ liệu nhiều lớp, generator có thể tạo đủ các class nhưng trong mỗi class chỉ tạo một vài biến thể. Ví dụ class “xe hơi” xuất hiện đầy đủ, nhưng tất cả xe đều cùng góc chụp.

### 4.4. Latent insensitivity

Một biểu hiện là thay đổi z nhưng output chỉ thay đổi rất ít hoặc chỉ đổi chi tiết không quan trọng. Điều này có thể cho thấy generator bỏ qua một phần latent dimensions hoặc nhiều latent vectors cùng rơi vào một vùng đầu ra.

### 4.5. Collapse theo thời gian hoặc cấu trúc

Với video, âm thanh, chuỗi thời gian hoặc đồ thị, mode collapse có thể xuất hiện như:

- Video tạo các frame gần giống nhau, chuyển động nghèo nàn;
- Âm thanh sinh cùng một motif hoặc nhịp lặp;
- Chuỗi thời gian có biên độ và chu kỳ gần như cố định;
- Đồ thị sinh cùng một cấu trúc degree hoặc motif.

Đánh giá phải xem cả phân phối theo thời gian/cấu trúc, không chỉ chất lượng từng frame hoặc từng node.

## 5. Vì sao mode collapse xảy ra?

Không có một nguyên nhân duy nhất. Mode collapse thường là kết quả tương tác giữa objective, năng lực hai mạng, dữ liệu và động lực optimizer.

### 5.1. Gradient kéo generator về một vùng có score cao

Trong một giai đoạn, discriminator có thể cho một số vùng fake score cao hơn. Nhiều latent inputs nhận gradient hướng tới các vùng đó. Generator có thể tập trung tạo những mẫu hiện đang đánh lừa discriminator, thay vì duy trì coverage của toàn bộ dữ liệu.

### 5.2. Discriminator không phát hiện được thiếu đa dạng

Discriminator cơ bản đánh giá từng mẫu riêng lẻ. Nếu một fake sample trông đủ thật, discriminator có thể chấp nhận nó dù generator đang lặp cùng một kiểu mẫu. Discriminator không nhất thiết biết một batch fake thiếu diversity so với phân phối thật.

### 5.3. Discriminator quá mạnh hoặc quá yếu

- Quá mạnh: phân biệt real/fake quá dễ; generator có thể nhận gradient kém hữu ích hoặc bất ổn.
- Quá yếu: score của discriminator không phản ánh khác biệt quan trọng; generator có thể học theo tín hiệu nhiễu.
- Thay đổi quá nhanh: hai mạng đuổi theo nhau, tạo dao động và quên các vùng đã học.

### 5.4. Objective và phân phối ít overlap

Với minimax GAN, discriminator gần tối ưu có thể bão hòa khi phân phối real/fake cách xa nhau. Gradient của generator yếu có thể khiến nó khó dịch chuyển về vùng dữ liệu thật. Non-saturating loss cải thiện tín hiệu gradient đầu ra trong tình huống này, nhưng không bảo đảm loại bỏ mọi dạng collapse.

### 5.5. Generator capacity và latent mapping

Generator quá nhỏ có thể không biểu diễn đủ modes. Generator quá mạnh cũng có thể tìm một mapping dễ đánh lừa discriminator mà không bao phủ dữ liệu. Latent dimension, normalization và kiến trúc ảnh hưởng mức độ sử dụng z.

### 5.6. Dữ liệu mất cân bằng hoặc thiếu coverage

Nếu một số mode hiếm trong train, generator có thể không nhận đủ tín hiệu để học chúng. Dữ liệu trùng lặp, nhãn sai, preprocessing khác nhau giữa real/fake hoặc sampling không đều cũng có thể làm méo phân phối mục tiêu.

### 5.7. Discriminator overfit

Discriminator có thể ghi nhớ train examples, đạt accuracy rất cao trên train nhưng kém tổng quát trên dữ liệu thật chưa thấy. Generator lúc đó tối ưu để đánh lừa một discriminator đã học thuộc train set thay vì học cấu trúc phân phối thực.

## 6. Mất cân bằng huấn luyện

### 6.1. Discriminator thắng quá dễ

Dấu hiệu có thể gồm:

- Real logits rất dương và fake logits rất âm;
- Discriminator train accuracy gần 100%;
- Generator loss tăng hoặc gradient yếu;
- Fake samples không cải thiện qua nhiều bước;
- Discriminator validation accuracy cũng cao, cho thấy khoảng cách phân phối vẫn rõ.

Tuy nhiên, accuracy cao trên train và thấp trên validation còn có thể là overfitting, cần phân biệt với discriminator thực sự tổng quát tốt.

### 6.2. Generator lấn át discriminator

Dấu hiệu có thể gồm:

- Discriminator accuracy gần 50% rất sớm;
- Real/fake logits gần nhau nhưng sample quality vẫn thấp;
- Generator loss thấp nhưng mẫu thiếu cấu trúc;
- Discriminator không học được ranh giới phân biệt.

Discriminator accuracy 50% ở đây có thể là underfitting, không phải bằng chứng \(p_g=p_{\mathrm{data}}\).

### 6.3. Hai mạng dao động

Loss và sample quality có thể lên xuống theo chu kỳ. Generator học một vùng, discriminator thích nghi, generator chuyển vùng khác rồi mất vùng trước đó. Đây là động lực game có thể xảy ra ngay cả khi mỗi optimizer step đều giảm loss riêng của mạng đang cập nhật.

### 6.4. Discriminator overfitting

So sánh train và validation:

| Quan sát | Diễn giải có thể |
|---|---|
| Train accuracy cao, validation accuracy cao | Real/fake còn dễ phân biệt |
| Train accuracy cao, validation accuracy thấp | Discriminator có thể overfit |
| Cả hai gần 50%, sample diversity tốt | Có thể gần cân bằng, cần metric khác xác nhận |
| Cả hai gần 50%, mẫu lặp/không hợp lý | Discriminator có thể underfit hoặc objective yếu |
| Train/validation loss dao động mạnh | Optimization có thể bất ổn |

Accuracy chỉ là một phần của chẩn đoán; cần xem logits, gradient và mẫu sinh.

## 7. Tín hiệu hội tụ sai lệch

### 7.1. Generator loss giảm

Generator loss giảm chỉ cho biết generator đang tối ưu theo discriminator hiện tại. Nó không đảm bảo generator bao phủ nhiều modes. Generator có thể tạo một nhóm nhỏ mẫu khiến discriminator khó phân biệt.

### 7.2. Discriminator loss gần log(2)

Trong GAN BCE cân bằng, nếu real và fake đều được đánh giá như xác suất 0,5 thì tổng discriminator loss theo quy ước trung bình có thể gần \(2\log 2\), còn mỗi thành phần gần \(\log 2\). Nhưng loss gần giá trị này cũng có thể do discriminator underfit, input pipeline lỗi hoặc nhãn bị đảo.

Luôn ghi rõ loss là sum hay mean và được cộng hay trung bình giữa real/fake.

### 7.3. Discriminator accuracy gần 50%

Có thể là cân bằng lý tưởng, nhưng cũng có thể là discriminator không học, dữ liệu bị scale sai, label mapping lỗi hoặc batch quá nhỏ/nhiễu. Phải kiểm tra sample diversity và khả năng phân biệt trên một discriminator đánh giá độc lập nếu cần.

### 7.4. FID giảm

FID thấp hơn thường là tín hiệu tốt hơn theo embedding phân phối đã chọn, nhưng FID có thể không phát hiện đầy đủ mode collapse, nhạy với sample count, preprocessing và feature extractor. Không dùng một FID đơn lẻ để kết luận.

### 7.5. Một số ảnh đẹp

Một grid nhỏ có thể tình cờ chứa các mẫu tốt trong khi phần lớn latent space tạo mẫu lặp hoặc lỗi. Lưu fixed-noise grid giúp so sánh tiến triển nhưng cần thêm noise batches mới và thống kê diversity.

### 7.6. Loss phẳng

Loss phẳng có thể là trạng thái ổn định, nhưng cũng có thể là gradient gần zero, optimizer kẹt, discriminator/generator không cập nhật hoặc metric không nhạy với thay đổi. Kiểm tra parameter update và gradient norms.

## 8. Quy trình chẩn đoán có hệ thống

Khi nghi ngờ mode collapse hoặc mất cân bằng:

1. Lưu checkpoint và fixed latent vectors tại thời điểm phát hiện.
2. Sinh nhiều batch noise độc lập, không chỉ một grid.
3. Kiểm tra duplicate gần đúng và khoảng cách giữa generated samples.
4. So sánh feature distributions của real, train real và validation real.
5. Theo dõi real/fake logits, discriminator accuracy và generator/discriminator gradient norms.
6. So sánh discriminator train với validation để phát hiện overfit.
7. Kiểm tra class/condition coverage nếu có nhãn.
8. Đo FID/KID cùng precision/recall hoặc density/coverage.
9. Kiểm tra preprocessing, normalization, augmentation và label mapping.
10. Thay đổi một yếu tố trong mỗi ablation để tìm nguyên nhân.

Không nên đồng thời đổi learning rate, loss, architecture, batch size và regularization. Nếu kết quả cải thiện, sẽ không biết thay đổi nào tạo ra tác động.

## 9. Đo độ đa dạng và coverage

### 9.1. Pixel diversity không đủ

Khoảng cách pixel lớn không đồng nghĩa semantic diversity. Hai ảnh có cùng lớp nhưng khác noise pixel có thể xa về pixel; hai ảnh thuộc hai mode khác nhau nhưng màu nền giống nhau có thể gần nhau.

Nên đo diversity trong feature space phù hợp với domain, đồng thời kiểm tra bằng con người hoặc domain-specific metrics khi cần.

### 9.2. Pairwise feature distance

Trích embedding \(f(x)\) từ một feature extractor cố định, rồi tính khoảng cách giữa các generated samples. Nếu nhiều cặp có khoảng cách rất nhỏ, có thể có duplicate hoặc collapse.

Metric này phụ thuộc feature extractor. Feature extractor phải được chọn phù hợp và giữ cố định khi so sánh.

### 9.3. Coverage theo class/condition

Nếu có nhãn hoặc condition, thống kê:

- Số class có mẫu sinh;
- Số mẫu hợp lệ theo class;
- Diversity trong từng class;
- Recall theo class;
- Tần suất mode hiếm.

Class coverage cao vẫn có thể che intra-class collapse, nên phải đánh giá cả within-class diversity.

### 9.4. Nearest-neighbor audit

Với mỗi generated sample, tìm nearest neighbors trong train set và validation/test real set. Mục đích:

- Phát hiện generated sample trùng hoặc gần như sao chép train;
- Kiểm tra generator có tạo vùng dữ liệu mới;
- Nhận diện train memorization;
- Phát hiện generated outliers xa dữ liệu thật.

Nearest-neighbor distance không tự xác định chất lượng; cần xem cả generated-to-real và real-to-generated.

## 10. Metrics cho GAN

| Metric | Đo lường chính | Điểm cần thận trọng |
|---|---|---|
| FID | Khoảng cách Gaussian giữa feature distributions real/fake | Nhạy sample count, preprocessing và feature extractor |
| KID | MMD với kernel trên feature embeddings | Vẫn phụ thuộc feature space và sample protocol |
| Inception Score | Confidence và diversity của predicted classes | Không so trực tiếp được mọi domain; không đo coverage đầy đủ |
| Precision (generative) | Mẫu sinh nằm gần manifold dữ liệu thật | Có thể tốt dù bỏ sót nhiều mode |
| Recall (generative) | Mức độ bao phủ manifold dữ liệu thật | Có thể cao khi mẫu kém chất lượng nếu dùng riêng |
| Density/Coverage | Độ chính xác cục bộ và coverage của manifold | Phụ thuộc embedding, neighborhood và hyperparameters |
| MS-SSIM | Tương đồng cấu trúc giữa các mẫu ảnh | Không thay thế semantic diversity |
| Class coverage | Phân bố lớp/condition sinh | Cần nhãn hoặc classifier đáng tin |

### 10.1. FID

FID so sánh mean và covariance của feature embeddings real/fake:

\[
FID=
\|\mu_r-\mu_g\|_2^2+
\operatorname{Tr}
\left(
\Sigma_r+\Sigma_g
-2(\Sigma_r^{1/2}\Sigma_g\Sigma_r^{1/2})^{1/2}
\right).
\]

FID thấp hơn thường tốt hơn theo feature extractor đã chọn. Tuy nhiên, kết quả phụ thuộc số lượng mẫu, cách resize/normalize và feature network. Cần dùng protocol nhất quán và báo số samples.

### 10.2. Precision và recall cho generative models

Precision phản ánh generated samples có nằm trong vùng dữ liệu thật không; recall phản ánh vùng dữ liệu thật có được generated distribution bao phủ không. Hai chiều này giúp phân biệt chất lượng mẫu và độ đa dạng/coverage.

Một generator có precision cao nhưng recall thấp có thể tạo mẫu đẹp, ít mode. Ngược lại, recall cao nhưng precision thấp có thể bao phủ rộng nhưng sinh nhiều mẫu không hợp lý.

### 10.3. KID và Inception Score

KID dựa trên Maximum Mean Discrepancy trong feature space, thường có estimator unbiased theo mẫu hữu hạn. Inception Score đo entropy dự đoán class có điều kiện và entropy marginal; nó không so trực tiếp fake với real distribution và có thể bị đánh lừa bởi classifier hoặc domain mismatch.

### 10.4. Metric phải đi cùng protocol

Báo rõ:

- Feature extractor và phiên bản;
- Sample count;
- Preprocessing/resize/normalization;
- Real split dùng làm reference;
- Cách lấy random seeds;
- Mean/std qua nhiều lần hoặc nhiều seed;
- Có lọc mẫu lỗi hay không.

Không chọn metric hoặc threshold sau khi xem test nhiều lần rồi báo như đánh giá độc lập.

## 11. Objective generator: minimax và non-saturating

### 11.1. Minimax generator loss

Generator tối thiểu hóa:

\[
\mathcal L_G^{\mathrm{minimax}}
=
\mathbb E_z[\log(1-D(G(z)))].
\]

Khi discriminator dễ phân biệt fake và \(D(G(z))\approx0\), gradient theo output probability có thể bão hòa và yếu.

### 11.2. Non-saturating generator loss

Thực tế thường dùng:

\[
\mathcal L_G^{\mathrm{NS}}
=
-\mathbb E_z[\log D(G(z))].
\]

Mục tiêu này tạo gradient hữu ích hơn khi discriminator ban đầu phân biệt fake dễ dàng. Nó có cùng mục tiêu fixed point lý tưởng với minimax trong thiết lập GAN gốc, nhưng đường đi tối ưu khác nhau.

### 11.3. Discriminator BCE loss

\[
\mathcal L_D=
-\mathbb E_{x\sim p_{\mathrm{data}}}\log D(x)
-\mathbb E_z\log(1-D(G(z))).
\]

Trong PyTorch, dùng logits và BCEWithLogitsLoss để ổn định số học, tránh sigmoid thủ công trước loss.

### 11.4. Label smoothing và noisy labels

One-sided label smoothing có thể làm discriminator bớt overconfident, ví dụ real target nhỏ hơn 1 một chút. Có thể thêm instance noise hoặc input augmentation để regularize. Các kỹ thuật này phải tune vì làm tín hiệu real/fake kém sắc nét nếu áp dụng quá mạnh.

## 12. Hinge loss và Wasserstein GAN

### 12.1. Hinge GAN

Discriminator/critic dùng score thực:

\[
\mathcal L_D=
\mathbb E_{x\sim p_{\mathrm{data}}}
[\max(0,1-D(x))]
+
\mathbb E_z[\max(0,1+D(G(z)))].
\]

Generator:

\[
\mathcal L_G=-\mathbb E_z[D(G(z))].
\]

Hinge loss thường kết hợp spectral normalization. Output discriminator không qua sigmoid và không được diễn giải như xác suất.

### 12.2. Wasserstein GAN

WGAN dùng critic \(C(x)\) và objective:

\[
\max_C
\mathbb E_{x\sim p_{\mathrm{data}}}[C(x)]
-
\mathbb E_{z}[C(G(z))],
\]

với ràng buộc critic là 1-Lipschitz. Generator tối thiểu hóa:

\[
\mathcal L_G=-\mathbb E_z[C(G(z))].
\]

Wasserstein distance có thể cung cấp tín hiệu thay đổi liên tục hơn khi phân phối ít overlap, nếu critic được tối ưu và ràng buộc Lipschitz được thực hiện tốt.

### 12.3. Gradient penalty

WGAN-GP phạt gradient norm của critic trên các điểm nội suy:

\[
\mathcal L_{\mathrm{GP}}=
\lambda\,
\mathbb E_{\hat x}
\left[
(\|\nabla_{\hat x}C(\hat x)\|_2-1)^2
\right],
\]

với \(\hat x=\epsilon x+(1-\epsilon)G(z)\). Critic loss thường là:

\[
\mathcal L_C=
\mathbb E[C(G(z))]
-\mathbb E[C(x)]
+\mathcal L_{\mathrm{GP}}.
\]

Gradient penalty không phải bảo đảm Lipschitz toàn cục chính xác; nó regularize gradient trên các điểm nội suy được lấy mẫu.

### 12.4. Chọn objective

Không có objective luôn tốt nhất. BCE non-saturating đơn giản và dễ triển khai; hinge thường đi cùng spectral normalization; WGAN-GP có thêm chi phí gradient penalty và critic updates. So sánh trong cùng protocol, compute budget và kiến trúc.

## 13. Regularization discriminator

### 13.1. Spectral normalization

Spectral normalization điều chỉnh trọng số tuyến tính theo spectral norm lớn nhất:

\[
W_{\mathrm{SN}}=\frac{W}{\sigma(W)}.
\]

Nó giúp kiểm soát Lipschitz behavior và hạn chế discriminator thay đổi quá gắt. Spectral normalization thường nhẹ hơn gradient penalty trong nhiều kiến trúc, nhưng không giải quyết mọi vấn đề optimization hoặc collapse.

### 13.2. R1 gradient penalty

R1 regularization phạt gradient discriminator theo input real:

\[
\mathcal R_1=
\frac{\gamma}{2}
\mathbb E_{x\sim p_{\mathrm{data}}}
\|\nabla_x D(x)\|_2^2.
\]

R1 khuyến khích discriminator score thay đổi mượt quanh dữ liệu thật. Có thể áp dụng mỗi bước hoặc lazy regularization theo chu kỳ với hệ số điều chỉnh tương ứng.

### 13.3. Instance noise

Thêm noise nhỏ vào real và fake inputs có thể làm hai phân phối overlap hơn trong giai đoạn đầu, giúp discriminator không phân biệt quá dễ. Noise quá lớn làm mất chi tiết và khiến discriminator học tín hiệu sai.

### 13.4. Data augmentation và ADA

Augmentation nhất quán trên real và fake có thể regularize discriminator. Adaptive discriminator augmentation (ADA) điều chỉnh xác suất augmentation theo dấu hiệu overfitting. Augmentation phải giữ semantics và được áp dụng nhất quán; ví dụ lật ảnh không hợp lệ nếu nhãn/định hướng có ý nghĩa.

### 13.5. Spectral norm và gradient penalty

Hai kỹ thuật kiểm soát discriminator theo cách khác nhau. Không mặc định cộng mọi regularizer với cường độ lớn. Theo dõi gradient norms, sample quality, discriminator generalization và training stability để chọn.

## 14. Kỹ thuật khuyến khích diversity

### 14.1. Minibatch discrimination

Discriminator được bổ sung đặc trưng phụ thuộc vào các mẫu khác trong cùng batch. Khi batch fake thiếu đa dạng và nhiều mẫu gần nhau, discriminator có thể nhận biết sự lặp lại. Kỹ thuật này khiến đánh giá batch-aware, nên batch size và cách batch được tạo ảnh hưởng đến hành vi.

### 14.2. Feature matching

Thay vì chỉ yêu cầu discriminator đánh giá fake là real, generator khớp thống kê feature trung gian:

\[
\mathcal L_{\mathrm{FM}}=
\left\|
\mathbb E_{x\sim p_{\mathrm{data}}}f(x)
-
\mathbb E_z f(G(z))
\right\|_2^2.
\]

Feature matching có thể giảm việc generator chỉ tối ưu một tín hiệu discriminator cục bộ. Tuy nhiên, matching mean feature không bảo đảm khớp mọi mode hoặc covariance.

### 14.3. Unrolled GAN

Generator tính đến tác động của một số bước cập nhật discriminator tương lai. Điều này có thể giúp generator tránh các hướng làm discriminator phản ứng quá dễ, nhưng tốn bộ nhớ/compute và phức tạp hóa gradient.

### 14.4. PacGAN

PacGAN đưa nhiều mẫu vào discriminator như một pack. Một pack thiếu diversity có thể dễ phân biệt hơn so với từng mẫu đơn lẻ. Cách này trực tiếp tạo tín hiệu về phân phối theo batch, nhưng làm thay đổi input shape và yêu cầu chọn pack size.

### 14.5. Latent reconstruction và mutual information

Có thể huấn luyện thêm một network dự đoán latent code từ generated sample, hoặc tối đa hóa mutual information giữa một phần latent code và thuộc tính output. InfoGAN là ví dụ sử dụng latent code có cấu trúc và auxiliary recognition network.

Mục tiêu này có thể khuyến khích generator sử dụng latent dimensions, nhưng không bảo đảm mọi kiểu diversity tự nhiên được bao phủ.

### 14.6. Diversity regularization

Một số objective phạt generator nếu hai latent codes khác nhau tạo output quá giống nhau. Cần thiết kế khoảng cách latent/output phù hợp; phạt quá mạnh có thể sinh khác biệt giả tạo, noise hoặc artifact thay vì semantic diversity.

## 15. Cân bằng tốc độ học: TTUR và update ratio

### 15.1. Two Time-Scale Update Rule

TTUR dùng learning rates khác nhau cho generator và discriminator:

\[
\eta_G\ne\eta_D.
\]

Mục tiêu là cho hai mạng thích nghi ở tốc độ phù hợp. Không có quy tắc cứng discriminator luôn phải có learning rate cao hơn; lựa chọn phụ thuộc kiến trúc, objective và dữ liệu.

### 15.2. Số lần cập nhật discriminator

Có thể cập nhật discriminator nhiều lần cho mỗi bước generator, đặc biệt trong WGAN:

\[
n_{\mathrm{critic}}>1.
\]

Critic cần gần tối ưu hơn ở một số bước để cung cấp gradient hữu ích. Nhưng quá nhiều critic updates có thể làm discriminator quá mạnh hoặc overfit, vì vậy phải kiểm tra validation behavior.

### 15.3. Learning rate và optimizer

Adam thường được dùng trong GAN; beta parameters và learning rates có ảnh hưởng đáng kể. Cấu hình lịch sử như Adam với beta1 thấp là điểm bắt đầu ở một số GAN ảnh, không phải quy tắc phổ quát. Cần tune đồng thời learning rates, beta values và update ratio.

### 15.4. Batch size

Batch quá nhỏ làm ước lượng gradient và thống kê diversity nhiễu. Batch lớn có thể ổn định hơn nhưng tăng memory và thay đổi batch statistics. Với minibatch discrimination hoặc BatchNorm, batch composition có ảnh hưởng trực tiếp.

### 15.5. EMA của generator

Exponential moving average (EMA) giữ bản sao trọng số generator được làm mượt:

\[
\theta_{\mathrm{EMA}}
\leftarrow
\beta_{\mathrm{EMA}}\theta_{\mathrm{EMA}}
+(1-\beta_{\mathrm{EMA}})\theta_G.
\]

EMA có thể làm mẫu sinh ổn định hơn và giảm dao động ngắn hạn. Đánh giá EMA và raw generator riêng, ghi rõ checkpoint nào được báo.

## 16. Ví dụ PyTorch — GAN cơ bản với BCE logits

Ví dụ minh họa trên dữ liệu vector/ảnh đã flatten. Dữ liệu thật cần được chuẩn hóa về [-1,1] vì generator kết thúc bằng tanh. Discriminator trả logits, không có sigmoid ở cuối.

~~~python
import torch
import torch.nn as nn

class Generator(nn.Module):
    def __init__(self, latent_dim=100, output_dim=784):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(latent_dim, 256),
            nn.BatchNorm1d(256),
            nn.LeakyReLU(0.2, inplace=True),
            nn.Linear(256, 512),
            nn.BatchNorm1d(512),
            nn.LeakyReLU(0.2, inplace=True),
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
            nn.LeakyReLU(0.2, inplace=True),
            nn.Dropout(0.2),
            nn.Linear(512, 256),
            nn.LeakyReLU(0.2, inplace=True),
            nn.Linear(256, 1),  # logits
        )

    def forward(self, x):
        return self.net(x)


latent_dim = 100
G = Generator(latent_dim=latent_dim, output_dim=784)
D = Discriminator(input_dim=784)
~~~

Đây là baseline minh họa cho dữ liệu đơn giản. Với ảnh độ phân giải cao, thường dùng convolutional generator/discriminator; với âm thanh, chuỗi thời gian hoặc đồ thị, cần kiến trúc giữ cấu trúc miền dữ liệu.

### 16.1. Training loop non-saturating GAN

~~~python
import torch.nn.functional as F

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
G = G.to(device)
D = D.to(device)

optimizer_G = torch.optim.Adam(
    G.parameters(), lr=2e-4, betas=(0.5, 0.999)
)
optimizer_D = torch.optim.Adam(
    D.parameters(), lr=2e-4, betas=(0.5, 0.999)
)

for epoch in range(epochs):
    G.train()
    D.train()

    for real_batch, *_ in train_loader:
        real = real_batch.to(device).reshape(real_batch.size(0), -1)
        batch_size = real.size(0)

        # 1) Update discriminator.
        z = torch.randn(batch_size, latent_dim, device=device)
        fake = G(z).detach()

        real_logits = D(real)
        fake_logits = D(fake)

        d_real = F.binary_cross_entropy_with_logits(
            real_logits, torch.ones_like(real_logits)
        )
        d_fake = F.binary_cross_entropy_with_logits(
            fake_logits, torch.zeros_like(fake_logits)
        )
        d_loss = 0.5 * (d_real + d_fake)

        optimizer_D.zero_grad(set_to_none=True)
        d_loss.backward()
        optimizer_D.step()

        # 2) Update generator; freeze D weights but keep input gradient.
        for parameter in D.parameters():
            parameter.requires_grad_(False)

        z = torch.randn(batch_size, latent_dim, device=device)
        generated = G(z)
        generated_logits = D(generated)

        g_loss = F.binary_cross_entropy_with_logits(
            generated_logits, torch.ones_like(generated_logits)
        )

        optimizer_G.zero_grad(set_to_none=True)
        g_loss.backward()
        optimizer_G.step()

        for parameter in D.parameters():
            parameter.requires_grad_(True)
~~~

Trong bước cập nhật D, fake được detach để gradient không đi vào G. Trong bước cập nhật G, trọng số D được đóng băng nhưng phép đạo hàm qua input của D vẫn hoạt động, cho phép gradient đi về G. Với D có stateful layers hoặc spectral normalization, cần xem xét trạng thái cập nhật trong forward pass và giữ quy tắc train/eval nhất quán.

### 16.2. Chuẩn hóa dữ liệu

Vì G dùng tanh, real data nên cùng miền:

~~~python
from torchvision import transforms

image_transform = transforms.Compose([
    transforms.ToTensor(),
    transforms.Normalize(
        mean=(0.5, 0.5, 0.5),
        std=(0.5, 0.5, 0.5),
    ),
])
~~~

Ví dụ trên dành cho ảnh RGB ba kênh. Với ảnh grayscale, mean/std có một giá trị; với dữ liệu vector, áp dụng scaler phù hợp. Không chuẩn hóa real data về [0,1] trong khi fake nằm ở [-1,1].

## 17. Theo dõi training và sample diversity

### 17.1. Fixed latent grid

Tạo một tập latent vectors cố định và lưu output theo epoch. Điều này giúp quan sát cùng một latent point thay đổi ra sao khi generator được cập nhật.

Fixed grid không đo coverage toàn phân phối. Hãy bổ sung nhiều latent batches mới ở mỗi checkpoint để tránh chỉ quan sát một vùng z.

### 17.2. Logits và loss

Theo dõi:

- Mean/std real logits;
- Mean/std fake logits;
- D loss real và fake riêng;
- G loss;
- Discriminator accuracy trên train và validation;
- Generator/discriminator gradient norms;
- Parameter update norms.

Nếu loss giảm nhưng logits cực đoan, có thể discriminator đang quá tự tin. Nếu accuracy 50% nhưng logits gần zero và mẫu không có cấu trúc, có thể discriminator underfit.

### 17.3. Diversity theo feature space

Trích feature embeddings từ một network cố định, rồi tính pairwise distances, nearest-neighbor duplicates hoặc precision/recall. Cần giữ feature extractor và preprocessing cố định qua các checkpoint.

### 17.4. Class histogram

Với conditional GAN hoặc dataset có class labels, dùng classifier đánh giá độc lập để ước lượng class histogram của generated samples. Class distribution cân bằng không đảm bảo diversity trong từng class, nên xem thêm intra-class nearest neighbors và recall.

### 17.5. Train-vs-validation discriminator

Huấn luyện hoặc đánh giá discriminator trên split riêng có thể giúp phân biệt overfitting. Không dùng test set để tune generator; dùng validation diagnostic và giữ test cho báo cáo cuối.

## 18. Bảng chẩn đoán triệu chứng

| Triệu chứng | Nguyên nhân có thể | Kiểm tra tiếp theo |
|---|---|---|
| D accuracy gần 100%, G loss cao | D quá mạnh hoặc distributions tách xa | Gradient G, logits, learning rates, D regularization |
| D accuracy gần 50%, mẫu xấu | D underfit hoặc pipeline/labels lỗi | Real/fake logits, sanity check labels, sample range |
| G loss thấp, output lặp | Mode collapse | Pairwise feature distance, recall, latent traversal |
| FID tốt nhưng recall thấp | Chỉ sinh một phần modes | Precision/recall, coverage, class-wise recall |
| D train tốt, validation kém | D overfit | Regularization, augmentation, capacity, split |
| Loss dao động, samples thay đổi thất thường | Game dynamics/learning rates | TTUR, update ratio, EMA, gradient norms |
| Prior noise khác nhau nhưng output gần giống | Latent bị bỏ qua | Latent sensitivity, active dimensions, mutual information |
| Một class biến mất | Conditional imbalance hoặc class collapse | Per-class counts, condition sampling, class-wise metrics |
| Generated samples gần hệt train examples | Memorization | Nearest-neighbor audit, duplicate check, capacity/data size |

Bảng này đưa ra giả thuyết cần kiểm tra, không phải ánh xạ triệu chứng-nguyên nhân một-một.

## 19. Các lỗi pipeline có thể giả dạng mode collapse

Một số lỗi dữ liệu và code làm generator trông như bị collapse:

- Real và fake có miền giá trị khác nhau;
- Ảnh RGB/BGR hoặc channel order không nhất quán;
- Nhãn real/fake bị đảo;
- Discriminator có sigmoid nhưng loss lại dùng BCEWithLogitsLoss;
- Dùng BCE sau logits mà không sigmoid;
- BatchNorm nhận batch size quá nhỏ hoặc batch composition lệch;
- Generator output shape khác real nhưng bị reshape sai;
- Dataset loader chỉ lấy một subset do sampler/config lỗi;
- Augmentation chỉ áp dụng cho real hoặc chỉ áp dụng cho fake;
- Dùng fixed latent noise cho toàn bộ training mà không lấy noise mới;
- Checkpoint lưu nhầm generator/discriminator hoặc EMA/raw model;
- Evaluation dùng preprocessing khác training.

Trước khi thay architecture hoặc loss, chạy sanity checks trên một batch thật, một batch fake và kiểm tra shape, range, label, gradient.

## 20. Regularization và kỹ thuật ổn định: chọn theo nguyên nhân

| Vấn đề | Kỹ thuật có thể thử | Trade-off |
|---|---|---|
| D quá nhạy/gradient gắt | Spectral normalization, R1, augmentation | D có thể yếu đi quá mức |
| D overfit | ADA, augmentation nhất quán, giảm capacity | Augmentation sai semantics gây hại |
| Minimax gradient bão hòa | Non-saturating loss hoặc WGAN-style objective | Objective/critic behavior khác đi |
| Critic chưa đủ tối ưu | Nhiều critic updates trong WGAN | D/critic có thể overfit |
| Generator ít diversity | Minibatch discrimination, feature matching, latent regularization | Tăng compute, có thể tạo diversity giả |
| Training dao động | TTUR, EMA, điều chỉnh update ratio | Có thể làm chậm phản ứng |
| Một số class biến mất | Class-balanced sampling, conditional objective | Cần nhãn/điều kiện đáng tin |

Không áp dụng tất cả kỹ thuật cùng lúc. Chọn can thiệp dựa trên bằng chứng từ logits, gradient, coverage và validation metrics.

## 21. Conditional GAN và mode collapse theo lớp

Conditional GAN thêm điều kiện c vào generator và discriminator:

\[
\tilde x=G(z,c),\qquad D(x,c).
\]

Condition có thể là class label, thuộc tính, văn bản hoặc trạng thái. Generator cần học phân phối \(p(x\mid c)\).

### 21.1. Class imbalance

Nếu class hiếm ít xuất hiện trong training batches, generator có thể học kém class đó. Class-balanced sampling hoặc reweighting có thể giúp, nhưng phải giữ phân phối mục tiêu rõ ràng khi đánh giá.

### 21.2. Conditional consistency

Dùng classifier hoặc auxiliary head để kiểm tra generated sample có phù hợp condition không. Tuy nhiên, classifier có thể bị đánh lừa; kết hợp kiểm tra con người/domain rule và coverage trong từng condition.

### 21.3. Intra-class diversity

Báo precision/recall hoặc feature diversity riêng theo từng class. Một class có thể được tạo đúng nhưng chỉ có một kiểu pose/texture. Latent traversal trong từng condition giúp kiểm tra generator có dùng z hay không.

## 22. Đánh giá memorization và generalization

GAN có thể ghi nhớ train samples, đặc biệt khi dữ liệu nhỏ và discriminator/generator capacity lớn. Mẫu sinh trông hợp lệ chưa đủ để loại trừ memorization.

Một protocol:

1. Tạo nhiều generated samples từ latent seeds độc lập.
2. Tính nearest-neighbor trong feature space tới train và validation/test real sets.
3. Kiểm tra các cặp gần nhất bằng mắt hoặc domain-specific similarity.
4. So sánh khoảng cách generated-to-train với real-validation-to-train.
5. Kiểm tra duplicate chính xác và near-duplicate.
6. Báo rõ feature extractor, distance và ngưỡng audit.

Nếu generated samples gần train hơn đáng kể so với các mẫu validation bình thường, có thể có memorization. Tuy nhiên, nearest-neighbor similarity cao cũng có thể phản ánh mode phổ biến; cần diễn giải theo domain và dữ liệu.

## 23. Thí nghiệm ablation và lựa chọn checkpoint

### 23.1. Baseline trước khi tinh chỉnh

Ghi cấu hình baseline:

- Generator/discriminator architecture;
- Latent distribution/dimension;
- GAN objective;
- Optimizer và learning rates;
- Batch size;
- Update ratio;
- Normalization và augmentation;
- Training steps;
- Seed;
- Metric protocol.

### 23.2. Thay đổi có kiểm soát

Có thể lần lượt ablate:

1. Minimax so với non-saturating generator loss;
2. BCE so với hinge hoặc WGAN-GP;
3. Spectral normalization on/off;
4. R1 hoặc gradient penalty strength;
5. TTUR và update ratio;
6. EMA on/off;
7. Latent dimension;
8. Batch size;
9. Minibatch/feature matching;
10. Class-balanced sampling.

Mỗi thí nghiệm cần cùng split, sample count, preprocessing và budget hợp lý. Nếu compute khác nhau, báo rõ để người đọc hiểu trade-off.

### 23.3. Chọn checkpoint

GAN không có validation loss đơn giản tương đương supervised learning. Có thể chọn checkpoint dựa trên metric validation kết hợp:

- FID/KID;
- Precision/recall hoặc density/coverage;
- Diversity;
- Class/condition coverage;
- Visual/domain validity;
- Memorization audit.

Không chọn checkpoint chỉ theo G loss hoặc D accuracy. Có thể lưu nhiều checkpoint để so sánh, nhưng test chỉ dùng cho đánh giá cuối đã định trước.

## 24. Tái lập và báo cáo kết quả

Lưu cùng checkpoint hoặc artifact:

- Generator weights;
- Discriminator weights;
- EMA generator weights nếu có;
- Optimizer states;
- Latent dimension và prior;
- Objective/loss parameters;
- Learning rates, betas và update ratio;
- Batch size và số training steps;
- Dataset version/split;
- Preprocessing và augmentation config;
- Random seeds;
- Fixed latent vectors;
- Metric extractor/protocol;
- Validation metrics và checkpoint selection rule.

Báo kết quả qua nhiều seeds khi ngân sách cho phép. GAN nhạy với initialization và stochastic training; một seed duy nhất có thể cho kết luận không ổn định.

## 25. Bài tập thực hành

### Bài 1 — Cân bằng GAN

Cho GAN gốc với \(p_g=p_{\mathrm{data}}\).

1. Giá trị tối ưu của discriminator \(D^*(x)\) là bao nhiêu?
2. Vì sao accuracy gần 50% có thể phù hợp với cân bằng?
3. Nêu hai trường hợp khác khiến accuracy cũng gần 50% nhưng model chưa hội tụ.

### Bài 2 — Nhận diện mode collapse

Một generator tạo 10.000 ảnh. Các ảnh đều sắc nét, nhưng nearest-neighbor feature distances giữa generated samples rất nhỏ và recall thấp.

1. Chẩn đoán có khả năng nhất?
2. Vì sao precision có thể vẫn cao?
3. Nêu hai phép đo bổ sung để xác minh.

### Bài 3 — Mất cân bằng discriminator

Discriminator train accuracy là 99%, validation accuracy là 61%. Generator loss tăng và output không cải thiện.

1. Phân biệt discriminator overfit với discriminator tổng quát quá mạnh.
2. Nêu ba kiểm tra cần làm.
3. Chọn hai regularization/optimization intervention để thử.

### Bài 4 — So sánh loss

Viết generator loss cho minimax và non-saturating GAN. Giải thích vì sao non-saturating thường cho gradient hữu ích hơn khi discriminator dễ nhận ra fake.

### Bài 5 — Hinge và WGAN-GP

1. Viết hinge discriminator loss và generator loss.
2. Viết gradient penalty của WGAN-GP.
3. Vì sao critic của WGAN không được diễn giải như xác suất?

### Bài 6 — Chọn metric

Một model A có FID tốt hơn model B nhưng recall thấp hơn nhiều.

1. Mô hình nào có thể có coverage tốt hơn?
2. Kết quả nói gì về trade-off precision/recall?
3. Cần kiểm tra protocol nào trước khi kết luận?

### Bài 7 — Latent sensitivity

Lấy 100 latent vectors khác nhau nhưng output gần như giống nhau.

1. Điều này gợi ý vấn đề gì?
2. Nêu ba nguyên nhân có thể.
3. Đề xuất hai cách chẩn đoán hoặc khuyến khích generator sử dụng latent.

### Bài 8 — Thiết kế ablation

Thiết kế thí nghiệm để xác định mode collapse đến từ discriminator overfit hay generator objective. Nêu baseline, các biến thay đổi, metric, seed, validation/test protocol và điều kiện kết luận.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Bài 1.** \(D^*(x)=p_{\mathrm{data}}(x)/(p_{\mathrm{data}}(x)+p_g(x))=1/2\) khi hai phân phối bằng nhau. Accuracy 50% phù hợp vì real/fake không thể phân biệt tốt hơn đoán ngẫu nhiên tại cân bằng. Nhưng D underfit, nhãn bị đảo, pipeline lỗi hoặc input normalization sai cũng có thể tạo accuracy gần 50%.

**Bài 2.** Có khả năng mode collapse một phần hoặc nghiêm trọng. Precision có thể cao vì các mẫu được sinh nằm trong manifold real, dù chỉ chiếm một phần nhỏ. Xác minh bằng recall/density-coverage, class-wise coverage, latent traversal và nhiều generated batches.

**Bài 3.** Train 99% nhưng validation 61% gợi ý discriminator overfit. Cần kiểm tra split/preprocessing, train-vs-validation logits, real/fake sample balance và nearest-neighbor/duplicate. Có thể thử spectral normalization hoặc R1, cùng augmentation nhất quán/ADA; giảm capacity hoặc điều chỉnh update ratio cũng là ablation hợp lý.

**Bài 4.** Minimax: \(\mathcal L_G=\mathbb E_z[\log(1-D(G(z)))]\). Non-saturating: \(\mathcal L_G=-\mathbb E_z[\log D(G(z))]\). Khi D(fake) gần 0, đạo hàm minimax qua log(1-D) có thể yếu; non-saturating cung cấp tín hiệu mạnh hơn để tăng D(fake).

**Bài 5.** Hinge:
\[
L_D=E[\max(0,1-D(x))]+E[\max(0,1+D(G(z)))],\quad
L_G=-E[D(G(z))].
\]
WGAN-GP:
\[
L_{GP}=\lambda E[(\|\nabla_{\hat x}C(\hat x)\|_2-1)^2].
\]
Critic trả score không chuẩn hóa thành xác suất; nó được tối ưu theo chênh lệch kỳ vọng và Lipschitz constraint.

**Bài 6.** Model B có thể bao phủ nhiều mode hơn do recall cao hơn; model A có thể có precision cao nhưng thiếu coverage. Cần xem feature extractor, sample count, resize/normalization, split real reference, seed và cách tính metric giống nhau.

**Bài 7.** Có thể latent insensitivity hoặc mode collapse. Nguyên nhân gồm generator bỏ qua z, discriminator chỉ thưởng một vùng, latent dimension/architecture không phù hợp, hoặc sampling/evaluation bug. Dùng latent traversal, output pairwise distances, latent regression/InfoGAN objective hoặc minibatch discrimination; so sánh diversity và coverage trên validation.

**Bài 8.** Bắt đầu baseline cố định architecture/data/split/seed protocol. Nhánh A giữ objective, thêm spectral norm/R1/augmentation hoặc giảm D capacity để kiểm tra overfit; nhánh B giữ D recipe, thay minimax/non-saturating hoặc hinge/WGAN-GP để kiểm tra gradient/objective. Đo train/validation D accuracy/logits, gradient norms, FID/KID, precision/recall, diversity và memorization. Dùng nhiều seed và validation để chọn; chỉ báo test sau khi chốt protocol. Kết luận một giả thuyết có hỗ trợ khi can thiệp có mục tiêu cải thiện đúng diagnostic cùng chất lượng/coverage trên nhiều seed mà không làm metric khác suy giảm nghiêm trọng.

</details>

## 26. Checklist triển khai GAN ổn định

**Objective và dữ liệu**

- [ ] Xác định objective và đúng cách diễn giải discriminator output.
- [ ] Real/fake preprocessing, range, shape và channel order nhất quán.
- [ ] Dùng generator noise mới; fixed noise chỉ để theo dõi.
- [ ] Kiểm tra nhãn real/fake và loss reduction.
- [ ] Dùng baseline đơn giản trước khi thêm kỹ thuật.

**Training balance**

- [ ] Theo dõi D loss real/fake và G loss riêng.
- [ ] Theo dõi real/fake logits và train/validation discriminator accuracy.
- [ ] Theo dõi gradient norms và parameter updates.
- [ ] Kiểm tra discriminator overfit và underfit.
- [ ] Ghi learning rates, update ratio, batch size và optimizer.
- [ ] Chỉ thêm regularization có giả thuyết chẩn đoán rõ.

**Diversity và metrics**

- [ ] Lưu fixed latent grid và nhiều noise batches độc lập.
- [ ] Đo feature-space diversity và duplicate/nearest neighbors.
- [ ] Báo FID/KID cùng precision/recall hoặc density/coverage.
- [ ] Đánh giá class/condition coverage và within-class diversity.
- [ ] Kiểm tra memorization so với train samples.
- [ ] Báo feature extractor, sample count và preprocessing.

**Đánh giá và tái lập**

- [ ] Chọn checkpoint trên validation bằng nhiều metric.
- [ ] Giữ test độc lập với tuning.
- [ ] Chạy nhiều seeds khi có thể.
- [ ] Lưu raw/EMA generator và cấu hình checkpoint.
- [ ] Báo rõ augmentation, regularization và compute budget.
- [ ] Không dùng loss phẳng hoặc accuracy 50% làm bằng chứng hội tụ duy nhất.

Mode collapse và mất cân bằng huấn luyện là vấn đề về động lực tối ưu và mức độ bao phủ phân phối, không thể chẩn đoán bằng một loss hay một batch ảnh. Cần xem đồng thời logits, gradient, generalization của discriminator, diversity, precision/recall và memorization. Việc chọn objective, regularization, update schedule và metric phải dựa trên giả thuyết có thể kiểm tra, được đánh giá bằng validation và xác nhận trên test độc lập. Đây là nền tảng để thiết kế, huấn luyện và đánh giá các mạng sinh đối kháng trong **AI_DEEP_LEARNING**.

