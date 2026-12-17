# Kiến trúc encoder-decoder và mục tiêu tái tạo dữ liệu

Autoencoder là một kiến trúc mạng nơ-ron học cách mã hóa dữ liệu đầu vào thành một biểu diễn tiềm ẩn (latent representation), sau đó giải mã biểu diễn đó để tái tạo dữ liệu ban đầu. Mạng được huấn luyện bằng cách so sánh đầu ra tái tạo với đầu vào hoặc với một mục tiêu tái tạo được xác định trước.

Một autoencoder cơ bản gồm ba thành phần:

- **Encoder:** biến đầu vào \(x\) thành vector hoặc tensor tiềm ẩn \(z\).
- **Latent representation:** biểu diễn trung gian có kích thước hoặc cấu trúc được lựa chọn theo bài toán.
- **Decoder:** biến \(z\) thành đầu ra tái tạo \(\hat{x}\), có cấu trúc tương thích với mục tiêu.

Mục tiêu huấn luyện thường tối thiểu hóa reconstruction loss giữa \(x\) và \(\hat{x}\). Thiết kế bottleneck, kiến trúc encoder-decoder, hàm loss và regularization quyết định mạng giữ lại thông tin nào và loại bỏ thông tin nào.

Bài học thuộc chương **Autoencoder** của mô-đun **AI_DEEP_LEARNING**, nằm trong phạm vi thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị. Trọng tâm ở đây là kiến trúc encoder-decoder và mục tiêu tái tạo dữ liệu; các biến thể chuyên biệt như variational autoencoder sẽ cần thêm giả định xác suất và mục tiêu riêng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích luồng tính toán input → encoder → latent → decoder → reconstruction.
2. Phân biệt encoder, latent representation, decoder và reconstruction target.
3. Thiết kế bottleneck và xác định kích thước latent phù hợp.
4. Phân biệt undercomplete và overcomplete autoencoder.
5. Giải thích quan hệ giữa linear autoencoder và PCA trong điều kiện thích hợp.
6. Chọn MSE, MAE, BCE hoặc loss có trọng số theo kiểu dữ liệu.
7. Xây dựng autoencoder fully connected và convolutional bằng PyTorch.
8. Huấn luyện bằng reconstruction loss, optimizer, validation và early stopping.
9. Đánh giá reconstruction theo nhiều metric và kiểm tra trực quan.
10. Nhận diện các lỗi như identity mapping, scaling sai, leakage và latent representation không hữu ích.
11. Phân biệt reconstruction quality với chất lượng biểu diễn cho tác vụ downstream.
12. Thiết kế thí nghiệm có thể tái lập để so sánh các cấu hình autoencoder.

## 2. Autoencoder giải quyết bài toán gì?

### 2.1. Học biểu diễn qua tái tạo

Giả sử dữ liệu đầu vào có \(D\) đặc trưng:

\[
x\in\mathbb{R}^{D}.
\]

Encoder là hàm tham số hóa:

\[
z=f_{\theta}(x),
\]

trong đó \(z\in\mathbb{R}^{d_z}\) là latent code và \(\theta\) là các tham số encoder.

Decoder nhận latent code và tạo reconstruction:

\[
\hat{x}=g_{\phi}(z)=g_{\phi}(f_{\theta}(x)),
\]

trong đó \(\phi\) là các tham số decoder.

Mục tiêu là làm cho \(\hat{x}\) gần với target \(x\) theo một hàm mất mát:

\[
\mathcal{L}_{\mathrm{recon}}
=
\frac{1}{N}\sum_{i=1}^{N}
\ell(x_i,\hat{x}_i).
\]

Mạng không nhất thiết phải tái tạo chính xác từng bit. Nó học một phép biến đổi nén và giải nén sao cho những thông tin được loss coi trọng được bảo toàn.

### 2.2. Sơ đồ kiến trúc

~~~text
Input x
  │
  ▼
┌───────────────┐
│    Encoder    │  f_theta(x)
│ Linear / Conv │
│ Attention /   │
│ sequence net  │
└───────┬───────┘
        │
        ▼
   Latent code z
   (bottleneck)
        │
        ▼
┌───────────────┐
│    Decoder    │  g_phi(z)
│ Linear /      │
│ Transposed    │
│ Conv / Upsample
└───────┬───────┘
        │
        ▼
Reconstruction x_hat
        │
        ▼
Compare with target x
        │
        ▼
Reconstruction loss
        │
        └── Backpropagation updates encoder + decoder
~~~

Ở quá trình huấn luyện, loss truyền gradient qua decoder và encoder. Trong một autoencoder tiêu chuẩn, cả hai phần đều được học đồng thời.

### 2.3. Ví dụ trực quan

Một ảnh xám kích thước \(28\times28\) có 784 pixel. Encoder có thể biến ảnh thành latent vector 32 chiều:

\[
x\in\mathbb{R}^{784}
\longrightarrow
z\in\mathbb{R}^{32}.
\]

Decoder nhận 32 giá trị này và tạo lại 784 pixel:

\[
z\in\mathbb{R}^{32}
\longrightarrow
\hat{x}\in\mathbb{R}^{784}.
\]

Mạng phải học cách giữ những cấu trúc quan trọng để reconstruction gần với ảnh đầu vào. Khi bottleneck nhỏ, không thể giữ nguyên mọi chi tiết độc lập; mạng cần học những quy luật và tương quan trong dữ liệu.

### 2.4. Autoencoder không cần nhãn lớp

Huấn luyện autoencoder cơ bản không yêu cầu class label. Target thường được lấy từ chính input:

\[
(x,\;x).
\]

Điều này thường được gọi là self-supervised hoặc unsupervised representation learning tùy cách phân loại tài liệu và thiết lập. Cần mô tả cụ thể nguồn target, vì một số biến thể tái tạo input sạch từ input bị nhiễu hoặc tái tạo một phần dữ liệu bị che.

Không có nhãn lớp không đồng nghĩa không cần chia dữ liệu. Vẫn cần train/validation/test độc lập để chọn cấu hình và đánh giá khả năng tổng quát hóa.

## 3. Ba thành phần cốt lõi

### 3.1. Encoder

Encoder biến input thành latent code:

\[
z=f_{\theta}(x).
\]

Encoder thường gồm một chuỗi phép biến đổi:

- Linear layers cho dữ liệu dạng vector hoặc bảng.
- Convolution layers cho ảnh hoặc tín hiệu cục bộ.
- Recurrent layers hoặc temporal convolutions cho chuỗi.
- Attention/Transformer blocks cho dữ liệu có quan hệ dài hạn.
- Message-passing layers cho dữ liệu đồ thị.

Encoder cần giữ thông tin cần thiết cho reconstruction target. Nếu kiến trúc bỏ mất cấu trúc không gian hoặc thời gian, decoder khó tái tạo chi tiết tương ứng.

### 3.2. Latent representation

Latent code \(z\) là biểu diễn trung gian sau encoder. Nó có thể là:

- Một vector cố định cho mỗi mẫu.
- Một tensor feature map có chiều không gian.
- Một chuỗi latent tokens.
- Một tập node embeddings hoặc graph-level embedding.

Kích thước latent không chỉ là số phần tử. Cấu trúc, normalization, phân phối giá trị và cách gom thông tin cũng ảnh hưởng khả năng giải mã.

Latent representation thường được dùng làm đầu vào cho clustering, visualization, retrieval hoặc mô hình downstream. Tuy nhiên, reconstruction loss chỉ trực tiếp tối ưu khả năng tái tạo; nó không bảo đảm latent space tách lớp tốt hay có khoảng cách ngữ nghĩa phù hợp.

### 3.3. Decoder

Decoder ánh xạ latent code về không gian target:

\[
\hat{x}=g_{\phi}(z).
\]

Đầu ra decoder cần tương thích với target:

- Vector có cùng số đặc trưng với input.
- Ảnh có cùng số kênh và kích thước không gian.
- Chuỗi có cùng số bước hoặc chiều dài target.
- Đồ thị có thể tái tạo adjacency, node attributes hoặc edge attributes tùy mục tiêu.

Output activation phụ thuộc miền giá trị và loss. Ví dụ, output sigmoid phù hợp khi tái tạo dữ liệu được scale vào [0,1] với binary cross-entropy; output tuyến tính thường phù hợp với dữ liệu liên tục được chuẩn hóa và MSE.

### 3.4. Reconstruction target

Target không phải lúc nào cũng là input thô nguyên vẹn. Các thiết lập thường gặp:

| Thiết lập | Encoder nhận | Decoder tái tạo | Mục tiêu |
|---|---|---|---|
| Basic autoencoder | \(x\) | \(x\) | Học nén và giải mã |
| Denoising autoencoder | \(x+\text{noise}\) | \(x\) sạch | Khôi phục tín hiệu từ nhiễu |
| Masked reconstruction | Input bị che một phần | Phần bị che hoặc toàn input | Học thông tin ngữ cảnh |
| Sequence reconstruction | Chuỗi hoặc cửa sổ | Chuỗi target | Giữ cấu trúc thời gian |
| Feature reconstruction | Một tập feature | Feature được chọn | Giữ thông tin được ưu tiên |

Phải ghi rõ encoder nhận dữ liệu nào và loss tính trên vị trí nào. Nếu input bị nhiễu nhưng target cũng bị nhiễu giống hệt, mô hình có thể học sao chép nhiễu thay vì khôi phục tín hiệu.

## 4. Bottleneck và khả năng nén

### 4.1. Undercomplete autoencoder

Undercomplete autoencoder có latent dimension nhỏ hơn input dimension:

\[
d_z < D.
\]

Ví dụ, 784 pixel được nén thành 32 latent values. Bottleneck giới hạn lượng thông tin có thể đi qua encoder, khuyến khích mạng học các cấu trúc quan trọng thay vì sao chép trực tiếp toàn bộ input.

Ưu điểm:

- Hạn chế đường đi identity đơn giản.
- Có thể học biểu diễn gọn.
- Giảm kích thước biểu diễn nếu latent được lưu hoặc truyền đi.

Hạn chế:

- Bottleneck quá nhỏ gây mất chi tiết.
- Reconstruction kém có thể do kiến trúc hoặc optimization, không chỉ do latent dimension.
- Các đặc trưng hiếm nhưng quan trọng có thể bị loại bỏ.

### 4.2. Overcomplete autoencoder

Overcomplete autoencoder có latent dimension bằng hoặc lớn hơn input dimension:

\[
d_z \ge D.
\]

Khi không có ràng buộc bổ sung, mạng có thể học identity mapping:

\[
z\approx x,\qquad \hat{x}\approx x.
\]

Reconstruction loss thấp trong trường hợp này không chứng minh mạng đã học một biểu diễn có ích. Để overcomplete autoencoder học cấu trúc thay vì sao chép, thường cần regularization hoặc ràng buộc kiến trúc.

Các lựa chọn gồm:

- Sparse penalty trên latent activations.
- Denoising objective.
- Contractive penalty.
- Weight decay hoặc dropout.
- Giới hạn kiến trúc và số tham số.
- Masked reconstruction.

### 4.3. Chọn latent dimension

Không có một latent dimension tối ưu cho mọi dữ liệu. Có thể thử một dải giá trị, ví dụ 8, 16, 32, 64 và 128, sau đó so sánh:

- Validation reconstruction loss.
- Metric theo feature hoặc vùng dữ liệu.
- Khả năng tái tạo chi tiết quan trọng.
- Kích thước latent và chi phí inference.
- Hiệu quả của latent trong tác vụ downstream nếu đó là mục tiêu.

Có thể vẽ đường cong latent dimension so với validation loss. Nếu tăng latent dimension chỉ cải thiện rất ít nhưng làm chi phí tăng đáng kể, cấu hình nhỏ hơn có thể hợp lý. Nếu loss giảm mạnh, cần xem xét liệu dữ liệu cần biểu diễn phong phú hơn hay mô hình nhỏ đang underfit.

### 4.4. Linear autoencoder và PCA

Một linear autoencoder có encoder/decoder tuyến tính và reconstruction loss bình phương. Trong điều kiện bottleneck, tối ưu toàn cục và dữ liệu được xử lý thích hợp, không gian con mà mô hình tái tạo có thể tương ứng với principal subspace do PCA tìm được.

Tuy nhiên:

- Latent coordinates không nhất thiết giống các principal component theo cùng thứ tự và dấu.
- Nhiều phép biến đổi trong latent space có thể biểu diễn cùng một subspace.
- Bias, weight constraints, regularization và cách tối ưu có thể làm thay đổi nghiệm cụ thể.
- Autoencoder phi tuyến có thể học manifold/biến đổi mà PCA tuyến tính không biểu diễn được.

PCA là baseline hữu ích cho dimensionality reduction. So sánh với PCA giúp xác định lợi ích của phi tuyến và kiến trúc sâu.

## 5. Hàm mất mát tái tạo

Reconstruction loss xác định thế nào là một reconstruction tốt. Chọn sai loss có thể khiến mô hình tối ưu một mục tiêu không phù hợp với dữ liệu hoặc ứng dụng.

### 5.1. Mean Squared Error (MSE)

Với target vector có \(D\) chiều:

\[
\mathcal{L}_{\mathrm{MSE}}
=
\frac{1}{D}\sum_{j=1}^{D}(x_j-\hat{x}_j)^2.
\]

Cho batch \(N\):

\[
\mathcal{L}_{\mathrm{MSE}}
=
\frac{1}{ND}\sum_{i=1}^{N}\sum_{j=1}^{D}
(x_{ij}-\hat{x}_{ij})^2.
\]

MSE phạt sai số lớn mạnh hơn sai số nhỏ. Nó phổ biến với dữ liệu liên tục và tương ứng với giả định nhiễu Gaussian đồng phương sai trong một diễn giải likelihood đơn giản.

Ưu điểm:

- Trơn và dễ tối ưu.
- Sai số lớn có ảnh hưởng mạnh.
- Phù hợp với dữ liệu liên tục khi khoảng cách Euclidean có ý nghĩa.

Hạn chế:

- Nhạy với outlier.
- Có thể tạo reconstruction bị làm mờ khi nhiều kết quả khác nhau đều có xác suất cao.
- Các feature có scale lớn có thể chi phối loss.

### 5.2. Mean Absolute Error (MAE)

\[
\mathcal{L}_{\mathrm{MAE}}
=
\frac{1}{ND}\sum_{i=1}^{N}\sum_{j=1}^{D}
|x_{ij}-\hat{x}_{ij}|.
\]

MAE ít nhạy với outlier hơn MSE và dễ diễn giải theo độ lệch tuyệt đối. Tuy nhiên, hàm trị tuyệt đối không khả vi tại 0; các framework xử lý bằng subgradient.

MAE có thể phù hợp khi sai số tuyệt đối quan trọng và dữ liệu có outlier. Cần kiểm tra độ ổn định tối ưu và so sánh validation với MSE.

### 5.3. Huber loss

Huber loss kết hợp bình phương ở sai số nhỏ và trị tuyệt đối ở sai số lớn:

\[
L_{\delta}(e)=
\begin{cases}
\frac{1}{2}e^2,& |e|\le\delta,\\
\delta(|e|-\frac{1}{2}\delta),& |e|>\delta.
\end{cases}
\]

\(\delta\) điều khiển điểm chuyển. Huber có thể là lựa chọn trung gian khi muốn giữ gradient trơn quanh 0 nhưng giảm ảnh hưởng của outlier lớn.

### 5.4. Binary Cross-Entropy (BCE)

Với target nhị phân hoặc giá trị xác suất trong [0,1], BCE cho từng phần tử là:

\[
\ell(x,\hat p)=
-x\log(\hat p)-(1-x)\log(1-\hat p).
\]

BCE phù hợp khi output được diễn giải như xác suất Bernoulli. Với ảnh nhị phân hoặc pixel được scale về [0,1], BCE là một lựa chọn thường gặp.

Nếu decoder trả logits chưa qua sigmoid, nên dùng BCEWithLogitsLoss, vì hàm này kết hợp sigmoid và BCE theo cách số học ổn định. Không đưa logits thô vào BCELoss; cũng không sigmoid trước rồi lại dùng BCEWithLogitsLoss.

BCE không tự động phù hợp với mọi dữ liệu liên tục trong [0,1]. Cần xem giả định phân phối, mục tiêu và cách biểu diễn dữ liệu.

### 5.5. Weighted reconstruction loss

Không phải mọi phần tử của input đều quan trọng như nhau. Có thể gán trọng số \(w_j\):

\[
\mathcal{L}_{\mathrm{weighted}}
=
\frac{1}{N}\sum_{i=1}^{N}
\frac{\sum_j w_j\,\ell(x_{ij},\hat{x}_{ij})}
{\sum_j w_j}.
\]

Ví dụ:

- Tăng trọng số cho vùng ảnh chứa đối tượng quan trọng.
- Tăng trọng số cho kênh cảm biến có ý nghĩa.
- Tập trung vào các bước thời gian gần sự kiện.
- Giảm trọng số cho vùng padding hoặc missing.

Trọng số phải được định nghĩa từ yêu cầu tác vụ hoặc validation, không chọn dựa trên test.

### 5.6. Masked reconstruction loss

Với dữ liệu có missing values hoặc padding, không nên tính loss trên các vị trí không hợp lệ. Gọi \(m_{ij}\in\{0,1\}\) là mask:

\[
\mathcal{L}_{\mathrm{masked}}
=
\frac{\sum_{i,j}m_{ij}\ell(x_{ij},\hat{x}_{ij})}
{\sum_{i,j}m_{ij}}.
\]

Nếu mẫu số bằng 0, batch không có vị trí hợp lệ và cần bỏ qua hoặc xử lý theo quy tắc rõ ràng. Không thay missing bằng 0 rồi coi 0 là target thật nếu 0 mang ý nghĩa dữ liệu hợp lệ.

### 5.7. Kết hợp nhiều loss

Một số ứng dụng cần vừa khớp giá trị pixel vừa giữ cấu trúc hoặc đặc tính miền. Có thể kết hợp:

\[
\mathcal{L}
=
\lambda_1\mathcal{L}_{\mathrm{value}}
+\lambda_2\mathcal{L}_{\mathrm{structure}}
+\lambda_3\mathcal{L}_{\mathrm{regularization}}.
\]

Ví dụ, ảnh có thể dùng pixel loss cùng perceptual loss; âm thanh có thể dùng loss trên waveform và spectral representation. Hệ số \(\lambda\) điều chỉnh tầm quan trọng từng mục tiêu và phải được chọn bằng validation.

Không nên thêm nhiều loss chỉ vì chúng phổ biến. Mỗi thành phần cần có lý do, đơn vị/scale được hiểu và ablation để kiểm tra đóng góp.

## 6. Kiến trúc encoder-decoder theo kiểu dữ liệu

### 6.1. Fully connected autoencoder

Với dữ liệu dạng vector hoặc bảng, một encoder có thể gồm các lớp Linear và activation:

~~~text
Input: 128 features
       │
   Linear 128 → 64
       │
      ReLU
       │
   Linear 64 → 16
       │
      ReLU
       │
Latent: 8
       │
   Linear 8 → 16
       │
      ReLU
       │
   Linear 16 → 64
       │
      ReLU
       │
   Linear 64 → 128
       │
Reconstruction: 128 features
~~~

Ưu điểm là đơn giản và phù hợp dữ liệu đã vector hóa. Nhược điểm là không tận dụng trực tiếp cấu trúc không gian, thời gian hoặc quan hệ cục bộ.

### 6.2. Convolutional autoencoder

Với ảnh, convolutional layers giữ cấu trúc không gian và chia sẻ trọng số theo vị trí.

~~~text
Image H × W × C
      │
 Conv + Downsample
      │
 Conv + Downsample
      │
 Latent feature map
      │
 ConvTranspose / Upsample
      │
 ConvTranspose / Upsample
      │
Reconstructed image H × W × C
~~~

Encoder giảm chiều cao/rộng và tăng số kênh feature. Decoder tăng dần kích thước không gian để tái tạo ảnh.

Cần kiểm tra:

- Kích thước đầu vào có chia hết cho hệ số downsampling không.
- padding, stride và output_padding.
- Decoder output có cùng shape với target không.
- Output activation khớp với range của ảnh.
- Upsampling có tạo checkerboard artifacts không.

Có thể dùng interpolation + convolution thay cho transposed convolution nếu muốn kiểm soát artifacts.

### 6.3. Sequence autoencoder

Với chuỗi thời gian hoặc chuỗi âm thanh, encoder có thể là:

- 1D convolution.
- GRU/LSTM.
- Transformer encoder.
- Temporal pooling.

Decoder có thể tạo lại toàn chuỗi hoặc từng bước theo thời gian. Cần quy định mô hình nhận cửa sổ có độ dài cố định hay chuỗi biến độ dài; padding và mask phải được xử lý nhất quán.

Nếu mục tiêu là tái tạo chuỗi tại cùng thời điểm, decoder có thể dùng latent sequence. Nếu mục tiêu là tái tạo toàn bộ chuỗi từ vector cuối, mô hình phải nén nhiều bước vào một vector, dễ mất thông tin khi chuỗi dài.

### 6.4. Graph autoencoder

Với dữ liệu đồ thị, encoder có thể tạo node embeddings hoặc graph embedding. Decoder có thể tái tạo:

- Adjacency matrix hoặc edge existence.
- Node attributes.
- Edge attributes.
- Cấu trúc con được chọn.

Loss cần phản ánh mục tiêu. Adjacency thường mất cân bằng mạnh vì số cặp không có cạnh có thể lớn hơn nhiều số cặp có cạnh. Có thể dùng sampling negative edges hoặc weighted BCE, nhưng phải giữ protocol nhất quán.

### 6.5. Skip connections

Skip connections truyền feature từ encoder sang decoder ở cùng mức độ phân giải:

~~~text
Encoder level 1 ───────────────────► Decoder level 1
       │                                  ▲
       ▼                                  │
Encoder level 2 ───────────────► Decoder level 2
       │                                  ▲
       ▼                                  │
                 Latent
~~~

Skip connections giúp decoder khôi phục chi tiết cục bộ mà bottleneck có thể làm mất. Nhưng nếu mục tiêu là buộc toàn bộ thông tin đi qua latent code, skip connection có thể tạo đường tắt và làm latent ít cần thiết hơn.

Do đó:

- Dùng skip connections khi reconstruction chi tiết là ưu tiên.
- Hạn chế hoặc kiểm soát skip connections khi muốn đánh giá năng lực nén của latent.
- Báo cáo kiến trúc skip rõ ràng khi so sánh latent dimensions.

## 7. Regularization và biến thể cơ bản

### 7.1. Weight decay

Weight decay thêm penalty lên trọng số:

\[
\mathcal{L}_{\mathrm{total}}
=
\mathcal{L}_{\mathrm{recon}}+\lambda\|\theta\|_2^2.
\]

Nó hạn chế độ lớn tham số và có thể giúp giảm overfitting. Trong thực tế, optimizer AdamW thường tách weight decay khỏi gradient update theo cách triển khai riêng.

### 7.2. Sparse autoencoder

Sparse autoencoder khuyến khích phần lớn latent activations gần 0. Một dạng loss:

\[
\mathcal{L}
=
\mathcal{L}_{\mathrm{recon}}
+\lambda\|z\|_1.
\]

L1 penalty trên latent code thúc đẩy sparsity. Cần cân bằng \(\lambda\): quá nhỏ không tạo sparsity đáng kể, quá lớn làm mất thông tin cần tái tạo.

Một cách khác là regularize activation mean hoặc dùng penalty gần với một target sparsity. Cần ghi rõ regularizer đang áp dụng lên activation nào và cách tính qua batch.

### 7.3. Denoising autoencoder

Denoising autoencoder nhận input bị nhiễu nhưng target là input sạch:

\[
\tilde{x}\sim q(\tilde{x}|x),
\qquad
z=f_{\theta}(\tilde{x}),
\qquad
\hat{x}=g_{\phi}(z).
\]

Loss:

\[
\mathcal{L}_{\mathrm{denoise}}
=
\ell(x,\hat{x}).
\]

Nhiễu có thể là Gaussian noise, masking, salt-and-pepper hoặc nhiễu đặc thù miền. Mức nhiễu phải đủ để buộc mạng học cấu trúc nhưng không phá hủy thông tin cần khôi phục.

Denoising objective khác basic autoencoder: input và target không giống nhau. Nếu code tạo nhiễu cả target, mô hình không còn được yêu cầu khôi phục dữ liệu sạch.

### 7.4. Contractive autoencoder

Contractive autoencoder phạt độ nhạy của latent representation đối với thay đổi nhỏ của input. Một dạng penalty:

\[
\mathcal{L}
=
\mathcal{L}_{\mathrm{recon}}
+\lambda\left\|
\frac{\partial f_{\theta}(x)}{\partial x}
\right\|_F^2.
\]

Jacobian penalty khuyến khích latent code ít thay đổi với nhiễu nhỏ quanh input. Tính toán Jacobian có thể tốn kém, đặc biệt với input lớn; cần cân nhắc chi phí triển khai.

### 7.5. Reconstruction loss và regularization

Cần phân biệt hai vai trò:

- Reconstruction loss đo độ khớp giữa output và target.
- Regularization áp đặt thêm cấu trúc lên weights, latent code hoặc mapping.

Tổng objective có thể là:

\[
\mathcal{L}_{\mathrm{total}}
=
\mathcal{L}_{\mathrm{recon}}
+\lambda\mathcal{R}.
\]

Nếu tăng regularization, reconstruction loss có thể tăng nhưng biểu diễn có thể gọn hoặc bền vững hơn. Vì vậy, không đánh giá cấu hình chỉ bằng training reconstruction loss.

## 8. Huấn luyện autoencoder

### 8.1. Chuẩn bị dữ liệu

Trước khi huấn luyện:

1. Xác định input shape và target shape.
2. Kiểm tra missing, NaN, Inf và giá trị ngoài range.
3. Chia train/validation/test theo nguồn dữ liệu phù hợp.
4. Fit scaler trên train rồi áp dụng cho validation/test.
5. Chọn loss tương thích với dữ liệu và output activation.
6. Tạo batch và mask nếu có padding/missing.
7. Ghi lại preprocessing cùng model config.

Với ảnh pixel [0,255], nếu dùng sigmoid + BCE, thường scale pixel về [0,1]. Với dữ liệu liên tục chuẩn hóa z-score, output linear và MSE thường là điểm bắt đầu hợp lý. Không áp dụng một output activation cho mọi loại dữ liệu.

### 8.2. Forward và loss

Mỗi batch thực hiện:

1. Đưa input vào encoder.
2. Tạo latent code.
3. Đưa latent code vào decoder.
4. Tính reconstruction loss với target.
5. Cộng regularization nếu có.

Với basic autoencoder, input và target là cùng tensor. Với denoising hoặc masked autoencoder, cần giữ riêng corrupted input và clean target/mask.

### 8.3. Backpropagation và optimizer

Gradient của reconstruction loss truyền qua decoder rồi encoder. Optimizer cập nhật tham số của cả hai:

\[
(\theta,\phi)
\leftarrow
\operatorname{Optimizer}
\left(
\nabla_{\theta,\phi}\mathcal{L}_{\mathrm{total}}
\right).
\]

Adam/AdamW thường là điểm khởi đầu thực dụng; SGD cũng có thể dùng trong một số thiết lập. Learning rate, batch size, scheduler, weight decay và số epochs cần được chọn bằng validation.

### 8.4. Early stopping

Theo dõi validation reconstruction loss. Có thể dừng khi metric không cải thiện sau một số epochs (patience). Lưu checkpoint tốt nhất theo validation, không nhất thiết là checkpoint cuối cùng.

Không chọn checkpoint bằng test loss. Test chỉ được dùng sau khi kiến trúc, preprocessing và hyperparameters đã được khóa.

## 9. Cài đặt fully connected autoencoder bằng PyTorch

Ví dụ dưới đây dùng dữ liệu vector liên tục đã được chuẩn hóa. Decoder có output tuyến tính và loss MSE. Giả sử mỗi mẫu có 128 feature.

### 9.1. Định nghĩa model

~~~python
import torch
import torch.nn as nn


class VectorAutoencoder(nn.Module):
    def __init__(self, input_dim=128, latent_dim=8):
        super().__init__()

        self.encoder = nn.Sequential(
            nn.Linear(input_dim, 64),
            nn.ReLU(),
            nn.Linear(64, 32),
            nn.ReLU(),
            nn.Linear(32, latent_dim),
        )

        self.decoder = nn.Sequential(
            nn.Linear(latent_dim, 32),
            nn.ReLU(),
            nn.Linear(32, 64),
            nn.ReLU(),
            nn.Linear(64, input_dim),
        )

    def encode(self, x):
        return self.encoder(x)

    def decode(self, z):
        return self.decoder(z)

    def forward(self, x):
        z = self.encode(x)
        reconstruction = self.decode(z)
        return reconstruction, z


model = VectorAutoencoder(input_dim=128, latent_dim=8)

x = torch.randn(16, 128)
x_hat, z = model(x)

print("input:", x.shape)
print("latent:", z.shape)
print("reconstruction:", x_hat.shape)
~~~

Output reconstruction phải có cùng shape với target. Nếu input là tensor có nhiều chiều, hãy flatten có kiểm soát hoặc chọn kiến trúc giữ nguyên cấu trúc; không reshape tùy ý khiến thứ tự feature thay đổi.

### 9.2. Training loop tối giản

~~~python
import torch
import torch.nn as nn

device = "cuda" if torch.cuda.is_available() else "cpu"
model = model.to(device)

criterion = nn.MSELoss()
optimizer = torch.optim.AdamW(
    model.parameters(),
    lr=1e-3,
    weight_decay=1e-5,
)

for epoch in range(50):
    model.train()
    train_loss_sum = 0.0
    train_count = 0

    for batch in train_loader:
        # Với DataLoader trả về (features, labels), chỉ lấy features.
        # Nếu loader trả tensor trực tiếp, dùng batch.to(device).
        inputs = batch[0] if isinstance(batch, (tuple, list)) else batch
        inputs = inputs.to(device).float()

        optimizer.zero_grad(set_to_none=True)

        reconstructions, latent = model(inputs)
        loss = criterion(reconstructions, inputs)

        loss.backward()
        optimizer.step()

        batch_size = inputs.size(0)
        train_loss_sum += loss.item() * batch_size
        train_count += batch_size

    train_loss = train_loss_sum / max(train_count, 1)
    print(f"epoch={epoch + 1}, train_mse={train_loss:.6f}")
~~~

Đây là vòng lặp tối giản để minh họa objective. Trong dự án thật, cần thêm validation, early stopping, checkpoint, scheduler và logging. Nếu DataLoader có nhiều trường, phải xác định rõ trường nào là input và trường nào là target.

### 9.3. Validation và reconstruction

~~~python
model.eval()
val_loss_sum = 0.0
val_count = 0

with torch.no_grad():
    for batch in val_loader:
        inputs = batch[0] if isinstance(batch, (tuple, list)) else batch
        inputs = inputs.to(device).float()

        reconstructions, latent = model(inputs)
        loss = criterion(reconstructions, inputs)

        batch_size = inputs.size(0)
        val_loss_sum += loss.item() * batch_size
        val_count += batch_size

val_loss = val_loss_sum / max(val_count, 1)
print("validation MSE:", val_loss)
~~~

Khi suy luận, có thể lấy reconstruction hoặc latent code:

~~~python
model.eval()

with torch.no_grad():
    sample = sample.to(device).float()
    reconstruction, latent_code = model(sample)

# reconstruction: dữ liệu được tái tạo
# latent_code: biểu diễn trung gian
~~~

Không cần tính gradient khi chỉ encode/decode ở inference. Nếu lưu latent codes, cần lưu cùng scaler, preprocessing, phiên bản encoder và cấu hình để giải mã hoặc sử dụng về sau.

## 10. Convolutional autoencoder cho ảnh

Với ảnh, convolutional autoencoder thường giữ cấu trúc H×W×C qua feature maps thay vì flatten ngay từ đầu.

~~~python
import torch
import torch.nn as nn


class ConvAutoencoder(nn.Module):
    def __init__(self, in_channels=1):
        super().__init__()

        self.encoder = nn.Sequential(
            nn.Conv2d(in_channels, 16, kernel_size=3, stride=2, padding=1),
            nn.ReLU(),
            nn.Conv2d(16, 32, kernel_size=3, stride=2, padding=1),
            nn.ReLU(),
            nn.Conv2d(32, 64, kernel_size=3, stride=2, padding=1),
            nn.ReLU(),
        )

        self.decoder = nn.Sequential(
            nn.ConvTranspose2d(
                64, 32, kernel_size=4, stride=2, padding=1
            ),
            nn.ReLU(),
            nn.ConvTranspose2d(
                32, 16, kernel_size=4, stride=2, padding=1
            ),
            nn.ReLU(),
            nn.ConvTranspose2d(
                16, in_channels, kernel_size=4, stride=2, padding=1
            ),
            nn.Sigmoid(),
        )

    def forward(self, x):
        z = self.encoder(x)
        reconstruction = self.decoder(z)
        return reconstruction, z


model = ConvAutoencoder(in_channels=1)
images = torch.rand(8, 1, 32, 32)
reconstructions, latent = model(images)

print(images.shape, reconstructions.shape, latent.shape)
~~~

Với kích thước 32×32, ba lần downsampling stride 2 tạo feature map 4×4 và ba lần transposed convolution khôi phục output về 32×32. Các kích thước đầu vào khác có thể tạo output lệch một vài pixel do phép chia nguyên và padding. Hãy kiểm tra shape trên đúng dataset trước khi train.

Ví dụ dùng sigmoid nên giả định target ảnh nằm trong [0,1]. Nếu target đã chuẩn hóa theo mean/std hoặc có giá trị ngoài [0,1], cần thay output activation/loss tương ứng.

## 11. Đánh giá reconstruction

### 11.1. Reconstruction loss trên validation/test

Báo cáo train và validation loss để nhận biết overfitting. Sau khi khóa cấu hình, đánh giá test một lần theo protocol.

Cần nêu:

- Loss type và reduction (mean/sum).
- Có tính trên mọi phần tử hay chỉ vùng mask.
- Cách scale từng feature.
- Kích thước input/sequence/window.
- Metric tổng hợp qua mẫu hay qua feature.
- Số mẫu đánh giá và cách xử lý missing.

### 11.2. Đánh giá trực quan

Với ảnh, xem input và reconstruction cạnh nhau. Quan sát:

- Mất chi tiết nhỏ.
- Viền bị mờ.
- Cấu trúc tổng thể bị biến dạng.
- Artifact dạng ô lưới.
- Vùng hiếm bị tái tạo kém.

Với âm thanh, có thể nghe waveform tái tạo hoặc xem spectrogram. Với chuỗi thời gian, vẽ input và reconstruction theo thời gian, chú ý peak, phase và đoạn chuyển trạng thái.

Đánh giá trực quan bổ sung cho metric, không thay thế test protocol. Nên chọn mẫu đại diện và cả các trường hợp lỗi, không chỉ chọn reconstruction đẹp.

### 11.3. Metric theo miền dữ liệu

| Dữ liệu | Metric/kiểm tra có thể dùng |
|---|---|
| Vector liên tục | MSE, MAE, RMSE, per-feature error |
| Ảnh | MSE, MAE, PSNR, SSIM (kèm kiểm tra trực quan) |
| Âm thanh | Waveform loss, spectral loss, SI-SDR hoặc metric theo tác vụ |
| Chuỗi thời gian | MAE/RMSE theo bước, shape/peak error |
| Đồ thị | Edge prediction metrics, node/edge attribute error |

Metric phải khớp representation. Ví dụ, waveform MSE có thể phạt sai lệch pha dù âm thanh nghe gần giống; spectral metrics đo đặc tính khác. Không nên so sánh metric từ các miền khác nhau như thể chúng cùng đơn vị.

### 11.4. Latent usefulness

Nếu mục tiêu cuối là dùng latent code cho tác vụ khác, cần đánh giá riêng:

- Linear probe hoặc classifier trên latent.
- Clustering quality với nhãn chỉ dùng để đánh giá.
- Retrieval hoặc nearest-neighbor quality.
- Robustness với nhiễu hoặc domain shift.
- Khả năng phân biệt các trạng thái quan trọng.

Reconstruction loss thấp không đảm bảo latent phân tách các lớp. Một biểu diễn có thể giữ thông tin nền và chi tiết pixel nhưng không làm rõ ranh giới semantic mà tác vụ downstream cần.

## 12. Autoencoder cho phát hiện bất thường

Một ứng dụng thường gặp là huấn luyện autoencoder trên dữ liệu bình thường rồi dùng reconstruction error làm anomaly score.

Với mẫu \(x\):

\[
s(x)=\ell(x,\hat{x}).
\]

Ý tưởng là mô hình học cấu trúc của dữ liệu bình thường và tái tạo mẫu bất thường kém hơn. Nhưng điều này không được bảo đảm:

- Autoencoder có thể tái tạo tốt một số anomaly nếu chúng giống cấu trúc đã học.
- Dữ liệu bình thường đa dạng có thể tạo reconstruction error cao.
- Scale feature khác nhau có thể làm score bị một feature chi phối.
- Threshold cần được chọn trên validation phù hợp, không dựa vào test labels.

Nếu có validation chứa cả normal và anomaly, có thể chọn threshold theo precision/recall hoặc chi phí vận hành. Nếu chỉ có normal validation, có thể chọn threshold theo quantile của normal reconstruction errors, nhưng phải mô tả quy tắc và đánh giá trên test độc lập.

Không được mặc định “reconstruction error cao = anomaly” mà không kiểm chứng bằng dữ liệu của ứng dụng.

## 13. Các lỗi thường gặp

**Encoder và decoder không khớp shape.** Luôn kiểm tra input, latent và reconstruction shapes bằng một batch mẫu.

**Latent dimension quá lớn nhưng không có regularization.** Mạng có thể học identity mapping, làm reconstruction đẹp nhưng latent ít hữu ích.

**Latent dimension quá nhỏ.** Mô hình mất cấu trúc quan trọng; cần so sánh nhiều kích thước và xem cả metric lẫn ví dụ.

**Chọn loss không phù hợp với miền giá trị.** BCE cần target phù hợp với xác suất; MSE phù hợp hơn với nhiều loại dữ liệu liên tục. Output activation và loss phải nhất quán.

**Dùng sigmoid cho target chuẩn hóa z-score.** Sigmoid giới hạn output trong [0,1], khiến mô hình không thể tái tạo giá trị âm hoặc lớn hơn 1.

**Dùng BCE hai lần sigmoid.** Nếu decoder trả logits, dùng BCEWithLogitsLoss trực tiếp; không sigmoid trước rồi lại dùng loss này.

**Tính loss trên padding hoặc missing values.** Dùng mask để chỉ tính vị trí hợp lệ.

**Fit scaler trên toàn bộ dữ liệu.** Fit preprocessing trên train rồi áp dụng nguyên trạng cho validation/test.

**Đánh giá chỉ bằng training reconstruction loss.** Training loss thấp có thể đi cùng overfitting; cần validation và test.

**Nhầm reconstruction tốt với latent tốt.** Nếu cần downstream representation, đánh giá latent bằng tác vụ downstream riêng.

**Bỏ qua skip connections khi diễn giải bottleneck.** Skip connections có thể truyền thông tin trực tiếp qua decoder, làm giảm mức thông tin phải đi qua latent.

**Dùng test set để chọn latent dimension hoặc threshold anomaly.** Chọn trên validation và giữ test cho đánh giá cuối.

**Không lưu preprocessing và phiên bản model.** Latent code không thể giải thích hoặc tái sử dụng đáng tin cậy nếu thiếu scaler, input schema và encoder revision.

## 14. Bài tập thực hành

### Bài 1. Theo dõi luồng encoder-decoder

Một vector input có 120 feature. Encoder lần lượt có các lớp 120→64, 64→24 và 24→8. Decoder có các lớp 8→24, 24→64 và 64→120.

1. Kích thước latent là bao nhiêu?
2. Reconstruction có bao nhiêu feature?
3. Vì sao kiến trúc này được gọi là undercomplete?
4. Những thông tin nào có nguy cơ bị mất khi nén?

### Bài 2. Chọn reconstruction loss

Một nhóm có ba loại dữ liệu:

- Pixel ảnh đã scale vào [0,1].
- Cảm biến liên tục đã chuẩn hóa z-score.
- Ma trận nhãn nhị phân cho sự hiện diện của các sự kiện.

Hãy đề xuất loss và output activation cho từng loại. Nêu điều kiện cần kiểm tra trước khi chọn.

### Bài 3. Tính MSE

Target là:

\[
x=[1,2,3,4]
\]

và reconstruction là:

\[
\hat{x}=[1,1,4,4].
\]

Tính sai số từng phần tử, MSE và MAE. Giải thích vì sao MSE nhấn mạnh sai số lớn hơn MAE.

### Bài 4. Phân tích overcomplete autoencoder

Một mô hình có input 64 chiều và latent 256 chiều, không có regularization. Training reconstruction loss gần bằng 0.

1. Điều gì có thể xảy ra với mapping của mô hình?
2. Vì sao loss thấp chưa chứng minh latent representation hữu ích?
3. Đề xuất ba biện pháp regularization hoặc objective thay thế.

### Bài 5. Thiết kế denoising autoencoder

Bạn muốn khôi phục tín hiệu cảm biến từ dữ liệu bị nhiễu Gaussian.

1. Encoder nên nhận dữ liệu nào?
2. Decoder nên tái tạo target nào?
3. Nên đánh giá bằng metric nào?
4. Cần tạo nhiễu cho validation/test theo cách nào để kết quả có thể tái lập?

### Bài 6. Thiết kế thí nghiệm latent dimension

Một nhóm thử latent dimensions 8, 16, 32, 64 và 128. Hãy thiết kế protocol để chọn cấu hình, gồm split, preprocessing, loss, validation, metric và kiểm tra downstream representation nếu cần.

### Gợi ý tự đối chiếu

**Bài 1.**

Latent có 8 chiều; reconstruction có 120 feature. Vì 8 nhỏ hơn 120 nên kiến trúc có bottleneck undercomplete. Mạng có thể mất thông tin ít xuất hiện hoặc không được loss ưu tiên, cũng như các chi tiết khó nén.

**Bài 2.**

- Pixel [0,1]: có thể thử sigmoid + BCE nếu coi pixel như Bernoulli/probability target; MSE với sigmoid hoặc output phù hợp cũng có thể là baseline tùy mục tiêu.
- Cảm biến z-score: output linear + MSE hoặc Huber là điểm bắt đầu hợp lý.
- Nhãn nhị phân: output logits + BCEWithLogitsLoss; cần mask hoặc weighting nếu lớp mất cân bằng.

Phải kiểm tra miền giá trị, phân phối, class imbalance, missing và cách scale.

**Bài 3.**

Sai số \(x-\hat{x}=[0,1,-1,0]\). Bình phương sai số là [0,1,1,0]. MSE = 2/4 = 0,5. MAE = 2/4 = 0,5. Trong ví dụ này chúng bằng nhau; với một sai số lớn hơn, bình phương sẽ tăng nhanh hơn trị tuyệt đối.

**Bài 4.**

Mạng có thể học identity mapping hoặc gần identity vì latent lớn hơn input và không có ràng buộc. Loss thấp chỉ nói output gần input trên training data; latent có thể sao chép thông tin và không tổ chức theo semantic factors. Có thể giảm latent dimension, thêm sparsity/weight decay, dùng denoising hoặc masked reconstruction, hoặc contractive penalty.

**Bài 5.**

Encoder nhận tín hiệu đã thêm Gaussian noise; decoder tái tạo tín hiệu sạch ban đầu. Có thể dùng MAE, RMSE hoặc spectral/feature-domain metrics tùy tín hiệu. Sinh noise bằng seed và cùng quy tắc đã công bố cho từng split; test phải độc lập và không dùng để tuning noise level.

**Bài 6.**

Chia train/validation/test theo nguồn hoặc thời gian phù hợp, fit scaler trên train, giữ nguyên preprocessing cho các split. Huấn luyện từng latent dimension với cùng protocol và nhiều seed nếu cần. Chọn theo validation reconstruction loss cùng chi phí latent; đánh giá test sau khi khóa cấu hình. Nếu latent dùng cho phân loại hoặc clustering, chạy downstream evaluation riêng bằng protocol không rò rỉ.

## 15. Checklist xây dựng autoencoder

- **Xác định target:** input sạch, input gốc, vùng mask hay dữ liệu khác.
- **Chọn cấu trúc:** vector, ảnh, chuỗi, âm thanh hay đồ thị.
- **Thiết kế encoder:** giữ cấu trúc phù hợp và xác định các bước giảm chiều.
- **Chọn latent:** dimension, shape, normalization và mục tiêu sử dụng.
- **Thiết kế decoder:** output shape phải khớp target.
- **Chọn loss:** MSE, MAE, Huber, BCE hoặc loss có mask/weight.
- **Kiểm tra activation:** sigmoid, tanh hay linear theo range target.
- **Chọn regularization:** weight decay, sparsity, denoising, contractive hoặc masking nếu cần.
- **Chuẩn bị dữ liệu:** split đúng, scaler fit trên train, xử lý missing và padding.
- **Huấn luyện:** optimizer, learning rate, batch size, scheduler và early stopping.
- **Đánh giá:** train/validation/test loss, metric theo miền và trực quan hóa lỗi.
- **Kiểm tra latent:** downstream task nếu biểu diễn là mục tiêu.
- **Tái lập:** lưu kiến trúc, loss, preprocessing, seed, checkpoint và phiên bản thư viện.

**Ghi nhớ:** Autoencoder dùng encoder để nén input thành latent code và decoder để tái tạo target. Bottleneck undercomplete hạn chế khả năng sao chép trực tiếp, trong khi overcomplete thường cần regularization hoặc objective bổ sung. Reconstruction loss phải khớp kiểu dữ liệu và miền giá trị; MSE, MAE, Huber và BCE có giả định cùng hành vi khác nhau. Đánh giá cần tách reconstruction quality khỏi latent usefulness, dùng validation để chọn cấu hình và giữ test độc lập. Một autoencoder tốt không chỉ có loss thấp trên training data mà còn phải tái tạo ổn định và đáp ứng mục tiêu sử dụng biểu diễn.

