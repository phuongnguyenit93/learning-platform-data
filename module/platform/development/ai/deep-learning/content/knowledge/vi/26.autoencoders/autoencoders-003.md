# Convolutional autoencoder cho dữ liệu ảnh

Autoencoder là mạng nơ-ron học cách tái tạo đầu vào của chính nó. Với dữ liệu ảnh, **convolutional autoencoder (CAE)** dùng các lớp tích chập để mã hóa ảnh thành biểu diễn có kích thước nhỏ hơn, sau đó dùng decoder để khôi phục ảnh từ biểu diễn đó.

Một CAE thường có hai phần:

- **Encoder:** trích xuất đặc trưng không gian và giảm dần chiều cao/rộng của feature maps.
- **Latent representation (bottleneck):** biểu diễn nén giữ lại thông tin cần thiết để tái tạo ảnh.
- **Decoder:** tăng dần độ phân giải và tạo ảnh tái tạo có shape tương ứng với ảnh đầu vào.

Khác với autoencoder dùng fully connected layers trên toàn bộ pixel, CAE khai thác cấu trúc lân cận và chia sẻ trọng số theo không gian. Điều này giúp mô hình tận dụng các mẫu cục bộ như cạnh, góc, texture và bộ phận hình ảnh.

Bài học thuộc chương **Autoencoder** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này tập trung thiết kế, huấn luyện và đánh giá convolutional autoencoder cho dữ liệu ảnh.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích nguyên lý encoder, latent representation và decoder của CAE.
2. Phân biệt fully connected autoencoder với convolutional autoencoder.
3. Tính kích thước feature map qua Conv2d và ConvTranspose2d.
4. Thiết kế bottleneck dạng feature map hoặc vector.
5. Chọn reconstruction loss và chuẩn hóa pixel phù hợp.
6. Viết CAE bằng PyTorch, huấn luyện và tái tạo ảnh.
7. Nhận diện checkerboard artifacts, blur và các lỗi shape.
8. Đánh giá reconstruction bằng MSE, MAE, PSNR, SSIM và kiểm tra trực quan.
9. Phân biệt CAE tái tạo ảnh, denoising autoencoder và ứng dụng anomaly detection.
10. Thiết kế train/validation/test split để tránh rò rỉ ảnh gần trùng.

## 1. Autoencoder học điều gì?

Cho ảnh đầu vào \(x\), encoder \(f_\theta\) tạo latent representation \(z\):

\[
z=f_\theta(x).
\]

Decoder \(g_\phi\) tạo ảnh tái tạo:

\[
\hat x=g_\phi(z)=g_\phi(f_\theta(x)).
\]

Mục tiêu cơ bản là làm cho \(\hat x\) gần \(x\) theo một hàm mất mát tái tạo:

\[
\boxed{
L_{\mathrm{recon}}(\theta,\phi)
=
\frac{1}{N}\sum_{i=1}^{N}
\ell(x_i,\hat x_i).
}
\]

Trong đó \(N\) là số ảnh trong tập huấn luyện, còn \(\ell\) đo sai khác giữa ảnh gốc và ảnh tái tạo.

### 1.1. Vì sao cần bottleneck?

Nếu decoder có thể truy cập trực tiếp toàn bộ pixel đầu vào qua một đường truyền không bị giới hạn, bài toán tái tạo có thể trở nên quá dễ và biểu diễn học được không cần nén thông tin.

Bottleneck giới hạn dung lượng biểu diễn bằng cách giảm kích thước không gian, số kênh hoặc số chiều latent. Mô hình phải học những đặc trưng đủ hữu ích để khôi phục ảnh.

Bottleneck không bảo đảm latent representation tự động có ý nghĩa ngữ nghĩa hoặc phân tách các yếu tố biến thiên. Nếu chỉ tối ưu pixel reconstruction, mô hình có thể ưu tiên thông tin cần để tái tạo pixel, kể cả chi tiết không quan trọng cho downstream task.

### 1.2. Autoencoder không phải mô hình sinh ảnh tùy ý

CAE thông thường học ánh xạ ảnh đầu vào sang ảnh tái tạo. Khi inference, nó tái tạo từ ảnh hoặc latent code được tạo bởi encoder.

Latent space của autoencoder cơ bản không nhất thiết có phân phối xác suất trơn hoặc dễ lấy mẫu. Vì vậy, không thể mặc định lấy một vector ngẫu nhiên từ Gaussian rồi đưa vào decoder sẽ tạo ra ảnh hợp lý. Đó là khác biệt với Variational Autoencoder (VAE), vốn thêm một mục tiêu xác suất và regularization lên latent distribution.

## 2. Vì sao dùng convolution cho ảnh?

Ảnh có cấu trúc lưới hai chiều. Pixel gần nhau thường có quan hệ mạnh; cạnh, texture và hình dạng có thể xuất hiện ở nhiều vị trí khác nhau.

Convolution khai thác hai đặc tính:

- **Local connectivity:** kernel chỉ kết hợp một vùng lân cận của ảnh/feature map.
- **Weight sharing:** cùng bộ lọc được áp dụng ở nhiều vị trí.

Điều này giúp số tham số nhỏ hơn so với fully connected layer nối mọi pixel với mọi hidden unit, đồng thời giữ được cấu trúc không gian trong các feature maps.

### 2.1. Encoder trích xuất đặc trưng phân cấp

Các lớp convolution đầu có thể học cạnh, đường biên và texture đơn giản. Các lớp sâu hơn kết hợp chúng thành cấu trúc lớn hơn như góc, bộ phận hoặc mẫu hình phức tạp.

Encoder thường dùng:

- Conv2d để trích xuất đặc trưng.
- Stride lớn hơn 1 hoặc pooling để giảm độ phân giải.
- Activation như ReLU/GELU.
- Normalization nếu phù hợp với batch và dữ liệu.

Ví dụ luồng kích thước:

~~~text
Ảnh đầu vào       [B, 3, 64, 64]
Conv block 1      [B, 32, 32, 32]
Conv block 2      [B, 64, 16, 16]
Conv block 3      [B, 128, 8, 8]
Latent projection [B, 32, 8, 8]
~~~

Ở đây B là batch size, 3 là số kênh RGB, 64×64 là chiều cao/rộng ảnh. Latent representation là feature map 32 kênh ở độ phân giải 8×8.

### 2.2. Decoder khôi phục cấu trúc không gian

Decoder biến latent feature map thành ảnh. Các cách phổ biến:

- ConvTranspose2d để tăng độ phân giải.
- Interpolation (nearest/bilinear) rồi Conv2d.
- Pixel shuffle hoặc các upsampling blocks chuyên biệt.

Luồng kích thước đối xứng:

~~~text
Latent            [B, 32, 8, 8]
Decoder block 1   [B, 128, 8, 8]
Upsample block 1  [B, 64, 16, 16]
Upsample block 2  [B, 32, 32, 32]
Output            [B, 3, 64, 64]
~~~

Decoder cần khôi phục đúng số kênh, chiều cao và chiều rộng theo target. Nếu output lệch một hoặc vài pixel, cần kiểm tra kernel size, stride, padding, dilation và output_padding.

## 3. Kích thước tensor qua convolution

Với một chiều không gian của Conv2d, kích thước output được tính:

\[
\boxed{
H_{\mathrm{out}}
=
\left\lfloor
\frac{H_{\mathrm{in}}+2P-D(K-1)-1}{S}+1
\right\rfloor
}
\]

Trong đó:

- \(H_{\mathrm{in}}\): chiều cao đầu vào.
- \(K\): kernel size.
- \(S\): stride.
- \(P\): padding.
- \(D\): dilation.

Công thức tương tự áp dụng cho chiều rộng.

### 3.1. Ví dụ convolution giảm một nửa

Với kernel 4, stride 2, padding 1, dilation 1:

\[
H_{\mathrm{out}}
=
\left\lfloor\frac{H+2-4}{2}+1\right\rfloor
=
\frac{H}{2}
\]

khi \(H\) chẵn.

Do đó:

- 64 thành 32.
- 32 thành 16.
- 16 thành 8.

Chọn kích thước ảnh chia hết cho \(2^K\) thường giúp kiến trúc có \(K\) tầng downsampling dễ khớp kích thước.

### 3.2. ConvTranspose2d và output size

Một chiều của ConvTranspose2d có kích thước:

\[
\boxed{
H_{\mathrm{out}}
=
(H_{\mathrm{in}}-1)S
-2P
+D(K-1)
+\mathrm{output\_padding}
+1.
}
\]

Với kernel 4, stride 2, padding 1, dilation 1 và output_padding 0:

\[
H_{\mathrm{out}}=2H_{\mathrm{in}}.
\]

Ví dụ 8 thành 16, 16 thành 32 và 32 thành 64.

output_padding giúp chọn kích thước output trong trường hợp phép tích chập ngược có nhiều kích thước đầu vào tương thích. Nó điều chỉnh shape output, không phải thao tác thêm một dải pixel zero theo nghĩa thông thường.

### 3.3. Shape không khớp là lỗi phổ biến

Một số nguyên nhân:

- Ảnh đầu vào có kích thước lẻ hoặc không chia hết cho số lần downsampling.
- Encoder và decoder dùng padding/kernel không đối xứng.
- Dùng output_padding không phù hợp.
- Crop hoặc resize ảnh ở preprocessing nhưng target chưa được resize giống hệt.
- Nhầm thứ tự trục channel và spatial dimensions.

Luôn in shape ở từng block trong lần chạy đầu và kiểm tra:

\[
\operatorname{shape}(\hat x)=\operatorname{shape}(x).
\]

## 4. Latent representation: feature map hay vector?

CAE có thể giữ latent dưới dạng tensor không gian hoặc chuyển thành vector.

### 4.1. Latent feature map

Ví dụ:

\[
z\in\mathbb R^{B\times C_z\times H_z\times W_z}.
\]

Ưu điểm:

- Giữ vị trí không gian tương đối.
- Decoder có thể dùng convolution để khôi phục cấu trúc.
- Không cần flatten toàn bộ feature map vào fully connected layer lớn.

Nhược điểm:

- Latent vẫn giữ một lưới không gian và có thể có dung lượng lớn.
- Thông tin vị trí/texture có thể được giữ nhiều, không nhất thiết tạo embedding compact cho retrieval hoặc clustering.

### 4.2. Vector bottleneck

Có thể flatten feature map rồi dùng Linear để tạo vector \(z\in\mathbb R^d\). Decoder dùng Linear để mở rộng về feature map trước khi upsample.

Ưu điểm:

- Dễ dùng latent vector cho clustering, retrieval hoặc downstream MLP.
- Có thể đặt giới hạn rõ ràng về số chiều latent.

Nhược điểm:

- Fully connected layers có thể có nhiều tham số.
- Mất cấu trúc lưới trực tiếp ở bottleneck.
- Với ảnh lớn, flatten vector có thể tốn bộ nhớ và tham số.

### 4.3. Ví dụ tỷ lệ nén

Ảnh RGB 64×64 có:

\[
64\times64\times3=12\,288
\]

giá trị pixel.

Latent map 32×8×8 có:

\[
32\times8\times8=2\,048
\]

giá trị.

Tỷ lệ số phần tử đầu vào trên latent là:

\[
\frac{12\,288}{2\,048}=6.
\]

Đây là tỷ lệ giảm số phần tử, không phải tỷ lệ nén file hoặc bảo đảm mất đúng một phần sáu thông tin. Số phần tử không mô tả đầy đủ năng lực biểu diễn, entropy hay chất lượng tái tạo.

### 4.4. Bottleneck quá lớn hoặc quá nhỏ

- Latent quá lớn: mô hình có thể gần như copy input, ít bị buộc học biểu diễn nén.
- Latent quá nhỏ: mất chi tiết, ảnh tái tạo mờ hoặc không giữ được cấu trúc cần thiết.
- Latent phù hợp: cân bằng giữa độ trung thực, dung lượng, compute và mục tiêu downstream.

Không có kích thước latent tốt nhất cho mọi dataset. Cần thử nhiều mức và so sánh trên validation cùng mục tiêu sử dụng.

## 5. Hàm mất mát tái tạo ảnh

Loss quyết định mô hình ưu tiên loại sai số nào.

### 5.1. Mean Squared Error (MSE)

\[
\boxed{
L_{\mathrm{MSE}}
=
\frac{1}{NCHW}
\sum_{i,c,h,w}
(x_{i,c,h,w}-\hat x_{i,c,h,w})^2.
}
\]

MSE phạt mạnh sai số lớn. Nó đơn giản, khả vi và thường ổn định. Tuy nhiên, khi nhiều cách tái tạo có thể hợp lý, tối ưu pixel MSE có thể tạo ảnh trung bình và trông mờ.

MSE phù hợp làm baseline cho ảnh đã chuẩn hóa về miền số thực nhất quán, ví dụ [0,1] hoặc [-1,1].

### 5.2. Mean Absolute Error (MAE/L1)

\[
L_{\mathrm{L1}}
=
\frac{1}{NCHW}
\sum |x-\hat x|.
\]

L1 ít nhạy với outlier hơn MSE và đôi khi giữ biên tốt hơn. Tuy nhiên, L1 cũng là pixel loss và không đảm bảo cấu trúc cảm nhận tốt.

### 5.3. Binary cross-entropy

Nếu pixel được chuẩn hóa về [0,1], có thể dùng BCE như một mục tiêu tái tạo Bernoulli gần đúng:

\[
L_{\mathrm{BCE}}
=
-\frac{1}{NCHW}
\sum
[x\log \hat x+(1-x)\log(1-\hat x)].
\]

BCE thường được dùng với ảnh nhị phân hoặc dữ liệu pixel được diễn giải như giá trị trong [0,1]. Với ảnh màu tự nhiên, BCE không mặc định tốt hơn MSE; phải kiểm tra giả định và kết quả thực nghiệm.

Nếu decoder trả logits, dùng BCEWithLogitsLoss để kết hợp sigmoid và BCE ổn định số học. Không áp sigmoid trước rồi lại đưa vào BCEWithLogitsLoss.

### 5.4. Perceptual và structural losses

Pixel loss không luôn tương quan tốt với chất lượng cảm nhận. Có thể bổ sung:

- SSIM loss để khuyến khích cấu trúc và độ tương phản cục bộ.
- Perceptual loss so sánh feature maps từ một mạng pretrained.
- Gradient/edge loss để nhấn mạnh biên.
- Frequency-domain loss khi chi tiết phổ có ý nghĩa.

Các loss này tăng độ phức tạp và có thể tạo thiên lệch theo feature extractor. Cần mô tả pretrained network, preprocessing và trọng số loss.

Một loss kết hợp có thể viết:

\[
L=
\lambda_{\mathrm{pix}}L_{\mathrm{MSE}}
+
\lambda_{\mathrm{ssim}}(1-\mathrm{SSIM})
+
\lambda_{\mathrm{perc}}L_{\mathrm{perc}}.
\]

Các \(\lambda\) phải được chọn trên validation; không chọn bằng test set.

## 6. Chuẩn hóa và miền giá trị ảnh

Output activation và loss phải tương thích với preprocessing.

### 6.1. Ảnh trong [0,1]

Nếu ảnh được đọc thành float và scale về [0,1]:

- Decoder có thể dùng sigmoid để giới hạn output trong [0,1].
- MSE có thể so sánh sigmoid output với target.
- BCEWithLogitsLoss có thể dùng trực tiếp với decoder logits và target [0,1].

### 6.2. Ảnh trong [-1,1]

Nếu preprocessing chuẩn hóa ảnh về [-1,1]:

- Tanh output là một lựa chọn để giới hạn reconstruction.
- MSE/L1 có thể dùng trực tiếp.
- BCE không phù hợp trực tiếp với target âm; phải đổi miền hoặc chọn loss khác.

### 6.3. Không chuẩn hóa train và test khác cách

Cùng một model phải nhận cùng preprocessing trong train, validation, test và inference. Nếu mỗi ảnh được normalize theo mean/std riêng không có chủ đích, mô hình có thể mất thông tin độ sáng hoặc màu sắc vốn quan trọng cho task.

Với ảnh RGB, có thể dùng mean/std theo channel được tính trên train. Lưu các giá trị đó và áp dụng nguyên vẹn cho validation/test. Nếu dùng sigmoid output, hãy đảm bảo target thực sự nằm trong [0,1], không phải z-score có giá trị âm/dương tùy ý.

## 7. Kiến trúc CAE minh họa trong PyTorch

Ví dụ dưới đây dùng ảnh RGB 64×64 và latent feature map 32×8×8. Encoder giảm không gian ba lần; decoder tăng lại ba lần. Decoder trả logits để có thể dùng BCEWithLogitsLoss hoặc chuyển sigmoid rồi dùng MSE.

~~~python
import torch
import torch.nn as nn
import torch.nn.functional as F

class ConvAutoencoder(nn.Module):
    def __init__(self, in_channels=3, latent_channels=32):
        super().__init__()

        self.encoder = nn.Sequential(
            nn.Conv2d(in_channels, 32, kernel_size=4, stride=2, padding=1),
            nn.ReLU(inplace=True),

            nn.Conv2d(32, 64, kernel_size=4, stride=2, padding=1),
            nn.ReLU(inplace=True),

            nn.Conv2d(64, 128, kernel_size=4, stride=2, padding=1),
            nn.ReLU(inplace=True),

            nn.Conv2d(128, latent_channels, kernel_size=3, stride=1, padding=1),
            nn.ReLU(inplace=True),
        )

        self.decoder = nn.Sequential(
            nn.Conv2d(latent_channels, 128, kernel_size=3, padding=1),
            nn.ReLU(inplace=True),

            nn.ConvTranspose2d(
                128, 64, kernel_size=4, stride=2, padding=1
            ),
            nn.ReLU(inplace=True),

            nn.ConvTranspose2d(
                64, 32, kernel_size=4, stride=2, padding=1
            ),
            nn.ReLU(inplace=True),

            nn.ConvTranspose2d(
                32, in_channels, kernel_size=4, stride=2, padding=1
            ),
        )

    def encode(self, x):
        return self.encoder(x)

    def decode_logits(self, z):
        return self.decoder(z)

    def forward(self, x):
        z = self.encode(x)
        reconstruction_logits = self.decode_logits(z)
        return reconstruction_logits
~~~

Với input [B,3,64,64], latent có shape [B,32,8,8], output logits có shape [B,3,64,64]. Kiến trúc này yêu cầu chiều cao/rộng đầu vào tương thích với ba lần downsampling; ví dụ 64×64 hoặc các kích thước chia hết cho 8. Với kích thước khác, cần điều chỉnh padding/output size hoặc resize/crop nhất quán.

### 7.1. Kiểm tra shape trước khi train

~~~python
model = ConvAutoencoder(in_channels=3, latent_channels=32)
dummy = torch.randn(4, 3, 64, 64)

with torch.no_grad():
    latent = model.encode(dummy)
    logits = model(dummy)

print("input:", tuple(dummy.shape))
print("latent:", tuple(latent.shape))
print("output:", tuple(logits.shape))

assert logits.shape == dummy.shape
~~~

Kiểm tra này phát hiện sớm lỗi dimension trước khi chạy nhiều epoch.

## 8. Huấn luyện CAE

Dataset cho autoencoder thường trả về ảnh. Không cần class label nếu mục tiêu là tái tạo đầu vào.

### 8.1. Training loop với MSE

Ví dụ giả định DataLoader trả ảnh float trong [0,1], shape [B,3,64,64]:

~~~python
import torch
import torch.nn.functional as F

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model = ConvAutoencoder(in_channels=3, latent_channels=32).to(device)
optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)

for epoch in range(1, 51):
    model.train()
    total_loss = 0.0
    total_images = 0

    for batch in train_loader:
        images = batch[0] if isinstance(batch, (tuple, list)) else batch
        images = images.to(device, dtype=torch.float32)

        optimizer.zero_grad(set_to_none=True)

        logits = model(images)
        reconstruction = torch.sigmoid(logits)
        loss = F.mse_loss(reconstruction, images)

        loss.backward()
        optimizer.step()

        batch_size = images.size(0)
        total_loss += loss.item() * batch_size
        total_images += batch_size

    mean_train_loss = total_loss / max(total_images, 1)
    print(f"epoch={epoch} train_mse={mean_train_loss:.6f}")
~~~

Trong ví dụ, sigmoid đưa output về [0,1] và MSE so với ảnh target cùng miền. Nếu DataLoader trả tuple (image, label), code lấy phần tử đầu và bỏ label vì đây là unsupervised reconstruction objective.

### 8.2. Training với BCEWithLogitsLoss

Nếu dùng BCE với target trong [0,1], có thể thay loss trong loop bằng:

~~~python
logits = model(images)
loss = F.binary_cross_entropy_with_logits(logits, images)
~~~

Không cần gọi sigmoid trước loss này. Khi hiển thị ảnh tái tạo, vẫn dùng sigmoid:

~~~python
with torch.no_grad():
    reconstruction = torch.sigmoid(model(images))
~~~

Với ảnh tự nhiên liên tục, MSE/L1 thường là baseline dễ diễn giải. Hãy chọn dựa trên dữ liệu và metric validation.

### 8.3. Validation và checkpoint

Không chỉ theo dõi training loss. Dùng validation set để phát hiện overfitting và chọn checkpoint:

~~~python
model.eval()
val_sum = 0.0
val_count = 0

with torch.no_grad():
    for batch in val_loader:
        images = batch[0] if isinstance(batch, (tuple, list)) else batch
        images = images.to(device, dtype=torch.float32)

        reconstruction = torch.sigmoid(model(images))
        batch_mse = F.mse_loss(reconstruction, images, reduction="mean")

        val_sum += batch_mse.item() * images.size(0)
        val_count += images.size(0)

val_mse = val_sum / max(val_count, 1)
print("validation MSE:", val_mse)
~~~

Đoạn validation này lấy trung bình MSE theo ảnh; nếu mọi ảnh cùng kích thước, điều đó tương đương trung bình theo pixel trên toàn tập. Nếu kích thước ảnh khác nhau, cần định nghĩa rõ cách weighting hoặc resize/pad về kích thước thống nhất.

Nên lưu checkpoint tốt nhất theo validation metric, cùng preprocessing config, model architecture, optimizer state và random seed nếu cần tiếp tục training.

## 9. Đánh giá chất lượng tái tạo

Không có một metric duy nhất mô tả mọi khía cạnh của ảnh tái tạo.

### 9.1. MSE và MAE

- MSE nhấn mạnh sai số lớn vì bình phương chênh lệch.
- MAE đo sai số tuyệt đối trung bình và ít nhạy hơn với outlier.

Cần báo miền pixel và reduction. MSE trên ảnh [0,1] không thể so trực tiếp với MSE trên ảnh [0,255] nếu không quy đổi.

### 9.2. Peak Signal-to-Noise Ratio (PSNR)

Với maximum pixel value \(I_{\max}\):

\[
\boxed{
\mathrm{PSNR}
=
10\log_{10}
\left(
\frac{I_{\max}^2}{\mathrm{MSE}}
\right).
}
\]

Nếu ảnh nằm trong [0,1], \(I_{\max}=1\). PSNR cao hơn thường biểu thị pixel error thấp hơn, nhưng không phải lúc nào cũng phản ánh chất lượng cảm nhận tốt hơn.

Nếu MSE bằng 0, PSNR lý tưởng là vô cùng; trong báo cáo có thể biểu diễn là perfect reconstruction hoặc xử lý riêng.

### 9.3. Structural Similarity (SSIM)

SSIM so sánh độ sáng, tương phản và cấu trúc cục bộ giữa hai ảnh. Nó thường gần với cảm nhận thị giác hơn pixel MSE ở một số tình huống, nhưng vẫn phụ thuộc window size, data range, channel handling và implementation.

Khi báo SSIM, cần ghi:
- Data range (1 hay 255).
- Tính trên RGB hay luminance.
- Window size và implementation.
- Mean theo ảnh hay theo patch.

Không dùng một con số SSIM mà thiếu protocol để so sánh các thí nghiệm khác nhau.

### 9.4. Kiểm tra trực quan

Luôn hiển thị cùng lúc:

1. Ảnh gốc.
2. Ảnh tái tạo.
3. Bản đồ sai số tuyệt đối hoặc phóng đại residual.
4. Một số ví dụ tốt, trung bình và xấu.

Hãy xem ảnh theo nhiều nhóm: class, kích thước vật thể, nền, độ sáng, texture và domain. Metric trung bình có thể che giấu việc model chỉ tái tạo tốt nền và làm mất đối tượng nhỏ.

## 10. Các lỗi thường thấy ở convolutional autoencoder

### 10.1. Ảnh tái tạo bị mờ

Nguyên nhân có thể:

- Bottleneck quá nhỏ.
- MSE khuyến khích dự đoán trung bình khi có nhiều cách tái tạo.
- Downsampling làm mất high-frequency details.
- Decoder không đủ năng lực.
- Huấn luyện chưa hội tụ hoặc learning rate không phù hợp.

Có thể thử tăng latent capacity, thêm tầng decoder, dùng L1/perceptual/SSIM term, hoặc điều chỉnh downsampling. So sánh bằng validation và kiểm tra cấu trúc quan trọng của ảnh.

### 10.2. Checkerboard artifacts

ConvTranspose2d có thể tạo các pattern dạng ô bàn cờ do overlap không đồng đều giữa các kernel khi upsampling. Hiện tượng này phụ thuộc kernel, stride và cách thiết kế decoder.

Biện pháp thử:

- Chọn kernel size tương thích với stride, ví dụ kernel 4 và stride 2.
- Upsample bằng interpolation rồi Conv2d.
- Kiểm tra output trên ảnh phẳng hoặc ảnh có gradient mượt.
- Xem residual/spectra để phát hiện pattern tuần hoàn.

### 10.3. Output sai miền giá trị

Nếu target chuẩn hóa về [-1,1] nhưng decoder sigmoid chỉ tạo [0,1], model không thể tái tạo nửa miền âm. Nếu target [0,1] nhưng output logits được so trực tiếp với MSE mà không sigmoid, miền output không còn bị giới hạn và có thể học khác mục tiêu mong muốn.

Kiểm tra min/max target và reconstruction ở mỗi lần debug.

### 10.4. Model học identity quá dễ

Nếu latent không đủ hạn chế, model có thể giữ gần như toàn bộ thông tin đầu vào. Reconstruction tốt nhưng latent có thể không hữu ích cho mục tiêu nén hoặc biểu diễn.

Có thể giảm latent dimension, thêm regularization, corruption/denoising objective hoặc kiểm tra downstream task. Tuy nhiên, nếu mục tiêu chỉ là tái tạo trung thực thì identity-like mapping không nhất thiết là lỗi; tiêu chí phụ thuộc ứng dụng.

### 10.5. Overfitting

Dấu hiệu:
- Train reconstruction loss tiếp tục giảm.
- Validation loss dừng cải thiện hoặc tăng.
- Ảnh train tái tạo tốt nhưng ảnh mới bị mất chi tiết.

Biện pháp:
- Tăng dữ liệu hoặc augmentation phù hợp.
- Giảm model capacity.
- Weight decay hoặc dropout ở vị trí phù hợp.
- Early stopping theo validation.
- Kiểm tra duplicate/leakage và split theo nguồn ảnh.

## 11. Denoising convolutional autoencoder

Denoising autoencoder học khôi phục ảnh sạch từ ảnh đầu vào bị nhiễu. Input và target không còn giống nhau:

\[
\tilde x=x+\epsilon,
\qquad
\hat x=g_\phi(f_\theta(\tilde x)),
\]

và loss so sánh reconstruction với ảnh sạch \(x\):

\[
L_{\mathrm{denoise}}=\ell(x,\hat x).
\]

Noise có thể là Gaussian noise, salt-and-pepper, blur, compression artifacts hoặc corruption mô phỏng điều kiện thực tế.

Không được tạo cả input noisy và target noisy giống nhau nếu mục tiêu là khôi phục ảnh sạch. Cần giữ cặp noisy-clean được căn chỉnh chính xác.

### 11.1. Denoising không đồng nghĩa phục hồi hoàn hảo

Thông tin đã bị xóa hoàn toàn hoặc nhiễu quá mạnh có thể không khôi phục duy nhất. Model dự đoán dựa trên prior đã học từ dữ liệu; nó có thể tạo chi tiết có vẻ hợp lý nhưng không đúng với ảnh gốc.

Với ảnh y tế, pháp chứng hoặc kiểm tra công nghiệp, cần đánh giá rủi ro thay đổi chi tiết quan trọng chứ không chỉ nhìn ảnh mượt hơn.

### 11.2. Code tạo Gaussian noise

~~~python
def add_gaussian_noise(images, sigma=0.1):
    noisy = images + sigma * torch.randn_like(images)
    return noisy.clamp(0.0, 1.0)

for batch in train_loader:
    clean = batch[0] if isinstance(batch, (tuple, list)) else batch
    clean = clean.to(device, dtype=torch.float32)
    noisy = add_gaussian_noise(clean, sigma=0.1)

    optimizer.zero_grad(set_to_none=True)
    reconstruction = torch.sigmoid(model(noisy))
    loss = F.mse_loss(reconstruction, clean)

    loss.backward()
    optimizer.step()
~~~

Đây là minh họa cho ảnh [0,1]. Nếu corruption được dùng trong train, validation/test nên có corruption protocol đại diện và cần báo cả metric trên ảnh sạch lẫn ảnh nhiễu nếu sản phẩm cần cả hai.

## 12. Ứng dụng CAE cho anomaly detection

Một ứng dụng phổ biến là huấn luyện autoencoder trên dữ liệu bình thường. Khi gặp ảnh bất thường, reconstruction error có thể cao hơn vì model chưa học được cách tái tạo mẫu đó.

Quy trình khái niệm:

1. Huấn luyện CAE trên ảnh normal thuộc train.
2. Tính reconstruction error trên validation normal và validation anomaly nếu có.
3. Chọn threshold theo mục tiêu false positive/false negative.
4. Đánh giá trên test độc lập.
5. Kiểm tra error map để xác định vùng bất thường.

Tuy nhiên, reconstruction error không phải anomaly score hoàn hảo. Model có thể tái tạo tốt cả anomaly chưa từng thấy, hoặc tái tạo kém một ảnh normal khác domain. Threshold phải được chọn bằng validation và kiểm tra trên các domain thực tế.

Metric phù hợp có thể gồm AUROC, average precision, sensitivity/specificity tại threshold và pixel-level localization metric nếu có mask anomaly.

## 13. Data pipeline và tránh leakage

Autoencoder không dùng label trong loss tái tạo cơ bản, nhưng vẫn có thể rò rỉ thông tin qua cách chia dữ liệu và preprocessing.

### 13.1. Split theo nguồn ảnh

Nếu nhiều ảnh là các frame gần nhau từ cùng video, nhiều crop từ cùng ảnh gốc, hoặc nhiều phiên chụp của cùng bệnh nhân/vật thể, random split theo file có thể để ảnh gần trùng ở train và test.

Chọn split theo mục tiêu:
- Image classification/representation trên ảnh độc lập: split theo image ID.
- Video frames: split theo video/session.
- Ảnh y tế: split theo patient/site nếu cần generalization.
- Công nghiệp: split theo sản phẩm/thiết bị/lô sản xuất nếu triển khai trên nguồn mới.

### 13.2. Fit preprocessing trên train

Các phép biến đổi có tham số học được như channel mean/std, PCA, color normalization hoặc codebook phải fit trên train. Validation/test chỉ được transform bằng tham số đã fit.

Resize, crop, color conversion và normalization cần nhất quán. Augmentation ngẫu nhiên chỉ nên áp dụng theo policy của train; không làm validation/test ngẫu nhiên theo cách gây khó so sánh nếu không định nghĩa rõ.

### 13.3. Leakage trong denoising và anomaly detection

- Không để clean/noisy pair của cùng ảnh rơi vào split khác nhau khi mục tiêu là ảnh mới.
- Không dùng ảnh anomaly test để chọn threshold.
- Không fit normalization trên cả test.
- Không dùng các crop chồng lấn từ cùng ảnh gốc ở nhiều split.
- Với video, không random split frame liền kề.
- Ghi rõ train chỉ chứa normal hay có cả anomaly.

## 14. Quy trình thực nghiệm CAE

1. Xác định loại ảnh, số kênh, kích thước và miền giá trị.
2. Chọn split theo image/source/patient/video/site phù hợp.
3. Xây encoder và decoder, ghi rõ shape qua từng block.
4. Chọn latent map/vector và tỷ lệ nén mục tiêu.
5. Chọn loss tương thích preprocessing.
6. Huấn luyện bằng train set và theo dõi validation reconstruction.
7. Lưu checkpoint tốt nhất theo validation metric.
8. Đánh giá MSE/MAE/PSNR/SSIM cùng error maps.
9. Kiểm tra ví dụ theo class/domain/texture và kích thước vật thể.
10. Thử ablation latent size, depth, upsampling và loss.
11. Với denoising, giữ cặp noisy-clean và corruption protocol cố định.
12. Với anomaly detection, chọn threshold trên validation và đánh giá test độc lập.
13. Lưu seed, model config, preprocessing, split manifest và checkpoint.

## 15. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng fully connected layer cho mọi pixel mà không cân nhắc cấu trúc ảnh | Nhiều tham số, bỏ qua locality | Dùng convolutional blocks khi phù hợp. |
| Decoder output lệch kích thước | Không tính được reconstruction loss | Tính shape theo kernel/stride/padding/output_padding. |
| Latent quá lớn | Nén yếu, biểu diễn có thể chỉ copy input | Thử bottleneck nhỏ hơn và đánh giá mục tiêu downstream. |
| Latent quá nhỏ | Mất cấu trúc/chi tiết quan trọng | Tăng capacity hoặc giảm downsampling. |
| Dùng sigmoid với target [-1,1] | Không thể tái tạo giá trị âm | Đồng bộ output activation và normalization. |
| Dùng BCEWithLogitsLoss sau sigmoid | Áp sigmoid hai lần | Truyền logits trực tiếp vào BCEWithLogitsLoss. |
| Đánh giá chỉ bằng MSE | Bỏ qua cấu trúc và chất lượng cảm nhận | Bổ sung SSIM, PSNR và visual inspection. |
| Checkerboard từ ConvTranspose2d | Artifact tuần hoàn trong ảnh | Thử resize-conv hoặc kernel/stride phù hợp. |
| Denoising target cũng bị nhiễu | Model học identity trên corrupted input | Dùng noisy input và clean target đã căn chỉnh. |
| Train/test chứa frame/crop gần trùng | Metric test quá lạc quan | Group split theo nguồn ảnh. |
| Chọn anomaly threshold trên test | Test leakage | Chọn threshold bằng validation. |
| Chỉ xem ảnh tái tạo đẹp | Bỏ qua lỗi trên class/domain hiếm | Phân tích error map và metric theo slice. |

## 16. Bài tập tự luyện

**Bài 1 — Mục tiêu autoencoder.** Với ảnh đầu vào \(x\), viết công thức encoder, decoder và reconstruction loss. Vì sao bottleneck có thể khuyến khích học biểu diễn nén?

**Bài 2 — Kích thước convolution.** Một Conv2d có input 64×64, kernel 4, stride 2, padding 1, dilation 1. Tính output height/width. Nếu áp dụng ba tầng tương tự thì kích thước là bao nhiêu?

**Bài 3 — ConvTranspose2d.** Một ConvTranspose2d nhận feature map 8×8, kernel 4, stride 2, padding 1, output_padding 0. Output có kích thước bao nhiêu? Vai trò của output_padding là gì?

**Bài 4 — Latent compression.** Ảnh RGB 64×64 được mã hóa thành latent map 32×8×8. Tính số phần tử đầu vào, số phần tử latent và tỷ lệ giảm số phần tử. Vì sao không thể xem tỷ lệ này là tỷ lệ nén thông tin chính xác?

**Bài 5 — Chọn loss.** Ảnh được chuẩn hóa về [-1,1]. Bạn có nên dùng BCEWithLogitsLoss trực tiếp với target này không? Đề xuất một loss/output activation phù hợp.

**Bài 6 — Denoising.** Một CAE nhận ảnh Gaussian-noisy và được huấn luyện với target cũng là ảnh noisy. Model đang học mục tiêu gì? Nếu muốn denoising đúng nghĩa, cần thay đổi gì?

**Bài 7 — Anomaly detection.** Vì sao reconstruction error cao không luôn đồng nghĩa ảnh bất thường? Hãy nêu cách chọn threshold và metric đánh giá.

**Bài 8 — Thiết kế thí nghiệm.** Bạn xây CAE tái tạo ảnh sản phẩm 128×128 từ nhiều camera và nhiều phiên chụp. Hãy đề xuất split, preprocessing, kiến trúc/latent, loss, metric và các kiểm tra leakage cần có.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. \(z=f_\theta(x)\), \(\hat x=g_\phi(z)\), \(L=\ell(x,\hat x)\). Bottleneck giảm dung lượng biểu diễn, buộc model chọn thông tin cần cho reconstruction.
2. \(H_{\mathrm{out}}=\lfloor(64+2-4)/2+1\rfloor=32\). Ba tầng: 64→32→16→8.
3. \(H_{\mathrm{out}}=(8-1)2-2+3+0+1=16\). output_padding giúp chọn kích thước output khi phép tích chập ngược có nhiều shape hợp lệ; nó không đơn giản là thêm viền zero.
4. Input có \(64×64×3=12.288\) phần tử; latent có \(32×8×8=2.048\); giảm 6 lần. Số phần tử không mô tả entropy, độ phụ thuộc giữa phần tử hay lượng thông tin được giữ.
5. Không nên dùng BCE trực tiếp với target [-1,1] vì BCE giả định target [0,1]. Có thể dùng tanh output và MSE/L1, hoặc đổi preprocessing về [0,1] và dùng BCEWithLogitsLoss với logits.
6. Model học tái tạo ảnh noisy thay vì khôi phục ảnh sạch. Dùng noisy input nhưng clean target đã căn chỉnh.
7. Ảnh normal khác domain cũng có thể có reconstruction error cao; anomaly có thể được model tái tạo tốt. Chọn threshold trên validation, báo AUROC/AP và sensitivity/specificity, kiểm tra error map và domain.
8. Group split theo sản phẩm/phiên/camera tùy mục tiêu deployment; resize/crop và normalize nhất quán, fit thống kê train-only; chọn encoder/decoder theo kích thước chia hết cho số lần downsample; thử latent map/vector và MSE/L1; báo MSE/PSNR/SSIM cùng visual error maps; giữ ảnh cùng sản phẩm/phiên/crop trong một split và không chọn threshold bằng test.

</details>

## Ghi nhớ khi áp dụng

- **Convolutional autoencoder** dùng encoder tích chập để tạo latent representation và decoder để tái tạo ảnh.
- Bottleneck có thể là latent feature map hoặc vector; số phần tử latent là chỉ báo dung lượng, không phải thước đo thông tin chính xác.
- Tính kích thước qua Conv2d/ConvTranspose2d trước khi train; xác nhận output có cùng shape với target.
- Đồng bộ miền pixel, output activation và loss: sigmoid với target [0,1], tanh có thể dùng với [-1,1], BCEWithLogitsLoss nhận logits chưa sigmoid.
- MSE/L1 là baseline pixel losses; PSNR/SSIM và kiểm tra trực quan bổ sung góc nhìn về chất lượng tái tạo.
- Checkerboard artifacts có thể xuất hiện từ transposed convolution; thử interpolation rồi convolution nếu cần.
- Denoising autoencoder dùng noisy input và clean target; corruption phải đại diện điều kiện thực tế.
- Reconstruction error có thể hỗ trợ anomaly detection nhưng không tự bảo đảm phát hiện mọi anomaly; threshold phải chọn trên validation.
- Split theo nguồn ảnh, patient, video, sản phẩm hoặc session khi các mẫu liên quan có thể trùng/near-duplicate.
- Lưu model config, latent shape, preprocessing, split manifest và checkpoint để tái lập thực nghiệm.
