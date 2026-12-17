# Image-to-image translation có cặp và không có cặp

Trong module **AI_DEEP_LEARNING**, mạng sinh đối kháng (Generative Adversarial Networks — GAN) học cách tạo dữ liệu có đặc điểm giống một phân phối mục tiêu. Với **image-to-image translation**, đầu vào là một ảnh thuộc miền X và đầu ra là ảnh được chuyển sang miền Y. Ví dụ, mô hình có thể chuyển ảnh ban ngày thành ảnh ban đêm, ảnh vệ tinh thành bản đồ, ảnh phác thảo thành ảnh màu hoặc ảnh chụp chưa xử lý thành ảnh theo một phong cách khác.

Có hai thiết lập dữ liệu quan trọng. **Paired image-to-image translation** có các cặp ảnh nguồn–đích tương ứng, thường được căn chỉnh ở mức pixel hoặc ít nhất ở mức hình học. Mô hình có thể học trực tiếp từ cặp (x,y), kết hợp adversarial loss với reconstruction loss. **Unpaired image-to-image translation** chỉ có hai tập ảnh thuộc hai miền X và Y, không có ảnh đích tương ứng cho từng ảnh nguồn. Mô hình phải học ánh xạ giữa hai phân phối, thường dùng CycleGAN với hai generator và hai discriminator cùng cycle-consistency loss.

Sự khác biệt về dữ liệu quyết định objective, kiến trúc, cách huấn luyện và cách đánh giá. Paired methods có thể bị phạt trực tiếp nếu output lệch khỏi target, trong khi unpaired methods cần các ràng buộc gián tiếp và không có một đáp án pixel duy nhất. Cycle consistency giúp hạn chế ánh xạ tùy tiện nhưng không bảo đảm giữ nguyên ngữ nghĩa. Bài học thuộc chương **Mạng sinh đối kháng** trình bày pix2pix, conditional GAN, U-Net, PatchGAN, CycleGAN, cycle/identity losses, preprocessing, đánh giá và các giới hạn thực tế.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Định nghĩa image-to-image translation và hai miền ảnh X, Y.
2. Phân biệt dữ liệu paired và unpaired theo mức độ tương ứng.
3. Giải thích vì sao pixel alignment quan trọng với supervised reconstruction losses.
4. Mô tả conditional GAN và vai trò của điều kiện đầu vào.
5. Giải thích pix2pix, U-Net generator và PatchGAN discriminator.
6. Phân tích L1, L2, perceptual và adversarial losses trong paired translation.
7. Thiết kế preprocessing bảo toàn alignment của cặp ảnh.
8. Mô tả CycleGAN với hai generator và hai discriminator.
9. Viết cycle-consistency loss và identity loss.
10. Phân biệt adversarial objective với ràng buộc giữ nội dung.
11. Hiểu các kỹ thuật ổn định GAN training.
12. Xây dựng loss/training step cơ bản bằng PyTorch.
13. Chọn metric phù hợp cho paired và unpaired evaluation.
14. Nhận diện mode collapse, identity mapping, semantic drift và texture artifacts.
15. Thiết kế benchmark công bằng, kiểm soát leakage và domain shift.
16. Chọn thiết lập paired/unpaired phù hợp với dữ liệu và yêu cầu ứng dụng.

## 2. Bài toán image-to-image translation

Cho ảnh nguồn x thuộc miền X. Mục tiêu là học generator:

\[
G:X\rightarrow Y,
\qquad
\hat y=G(x),
\]

trong đó y_hat là ảnh được sinh trong miền đích Y.

Ví dụ:

| Miền nguồn X | Miền đích Y | Ứng dụng |
|---|---|---|
| Ảnh ban ngày | Ảnh ban đêm | Mô phỏng điều kiện ánh sáng |
| Ảnh vệ tinh | Bản đồ | Bản đồ hóa địa lý |
| Ảnh phác thảo | Ảnh sản phẩm | Thiết kế và minh họa |
| Ảnh MRI modality A | MRI modality B | Hỗ trợ xử lý ảnh y khoa |
| Ảnh ngựa | Ảnh ngựa vằn | Nghiên cứu domain translation |
| Ảnh nhiệt | Ảnh RGB gần đúng | Hợp nhất/biểu diễn cảm biến |

Một generator có thể cần thay đổi màu sắc, texture, ánh sáng hoặc cấu trúc. Phạm vi biến đổi phải được xác định theo ứng dụng: có tác vụ chỉ cần đổi appearance, có tác vụ đòi hỏi suy luận cấu trúc mới.

### 2.1. Content và style

Có thể xem ảnh gồm nội dung (content) và cách thể hiện (appearance/style). Translation mong muốn thay đổi một số thuộc tính miền nhưng giữ lại các yếu tố quan trọng khác.

Ví dụ chuyển ảnh ban ngày thành ban đêm có thể đổi ánh sáng và màu tổng thể nhưng cần giữ vị trí đường, nhà và phương tiện. Nếu generator thay đổi vị trí vật thể, output có thể trông hợp miền đích nhưng sai nội dung.

### 2.2. Translation không nhất thiết là phép biến đổi một-một

Nhiều ánh xạ có thể hợp lý. Một bản đồ có thể tương ứng với nhiều ảnh vệ tinh do thời tiết, mùa, thời điểm và cảm biến. Ngược lại, một ảnh nguồn có thể không chứa đủ thông tin để xác định duy nhất ảnh đích.

Vì vậy, cần phân biệt:
- Tái tạo target quan sát được.
- Sinh một output hợp lý thuộc domain đích.
- Giữ các thuộc tính nội dung được chỉ định.
- Ước lượng phân phối có điều kiện hoặc không điều kiện.

## 3. Paired và unpaired data

**Paired data** gồm các cặp (x_i,y_i), trong đó x_i và y_i mô tả cùng đối tượng, cảnh hoặc thời điểm theo hai miền.

**Unpaired data** gồm tập X={x_i} và tập Y={y_j}; không có ánh xạ từng ảnh x_i tới ảnh y_j cụ thể.

### 3.1. Paired correspondence

Một cặp có thể được thu bằng hai cảm biến đồng thời, hai quy trình chụp cùng cảnh, hoặc hai phiên bản trước/sau của cùng ảnh. Paired không nhất thiết có pixel alignment hoàn hảo. Có thể có sai khác do:
- Camera pose hoặc góc nhìn.
- Registration error.
- Thời điểm chụp khác nhau.
- Độ phân giải và field of view.
- Chuyển động vật thể.
- Biến dạng hình học.

Nếu dùng pixel-wise L1/L2 mà cặp ảnh lệch vị trí, model bị phạt ngay cả khi output hợp lý về mặt ngữ nghĩa.

### 3.2. Unpaired correspondence

Unpaired chỉ có thể bảo đảm hai tập đại diện cho các miền cần chuyển đổi. Ví dụ tập ảnh ngựa và tập ảnh ngựa vằn có thể không chứa cùng cá thể, tư thế hoặc nền cảnh.

Không được giả định ảnh đầu tiên của X tương ứng ảnh đầu tiên của Y chỉ vì chúng cùng index hoặc được lưu gần nhau trong folder.

### 3.3. Paired yếu (weakly paired)

Một số dữ liệu có cùng đối tượng hoặc cùng địa điểm nhưng không căn chỉnh pixel chính xác. Đây là weakly paired data. Có thể cần registration, feature-level matching, perceptual losses hoặc objective chịu sai lệch thay vì áp L1 pixel quá mạnh.

## 4. Khi nào chọn paired hoặc unpaired?

| Điều kiện dữ liệu và mục tiêu | Thiết lập phù hợp để bắt đầu |
|---|---|
| Có ảnh nguồn–đích căn chỉnh tốt | Paired translation |
| Có target cho từng source và cần tái tạo chi tiết | Paired, có reconstruction loss |
| Chỉ có hai tập ảnh độc lập | Unpaired translation |
| Cần đổi style nhưng giữ cấu trúc | Paired nếu có correspondence; nếu không, unpaired cần kiểm chứng content preservation |
| Cặp ảnh có registration error đáng kể | Weakly paired hoặc loss ở feature level |
| Ứng dụng yêu cầu không thay đổi giải phẫu/vật thể | Ưu tiên dữ liệu có kiểm soát và đánh giá bảo toàn cấu trúc chặt chẽ |

Unpaired không phải lúc nào cũng tốt hơn chỉ vì thu thập dễ hơn. Nếu correspondence có thể thu được với chi phí hợp lý và pixel alignment đủ tốt, paired supervision thường cung cấp tín hiệu trực tiếp hơn. Nếu target tương ứng không tồn tại hoặc không thể thu thập, unpaired methods là lựa chọn phù hợp nhưng cần chấp nhận tính bất định cao hơn.

## 5. Conditional GAN cho paired translation

GAN có generator G và discriminator D. Trong conditional GAN, cả hai mạng được điều kiện hóa theo ảnh nguồn x:
- Generator tạo G(x).
- Discriminator nhận cặp (x,y) và đánh giá cặp đó có phải real pair hay fake pair.

Discriminator học phân biệt real pair (x,y) với fake pair (x,G(x)). Generator học tạo output vừa hợp miền Y vừa phù hợp với điều kiện x.

### 5.1. Adversarial objective

Một dạng logistic conditional GAN objective:

\[
\mathcal{L}_{cGAN}(G,D)=
\mathbb{E}_{x,y}[\log D(x,y)]
+
\mathbb{E}_{x}[\log(1-D(x,G(x)))].
\]

Discriminator tối đa hóa objective, generator cố gắng làm discriminator phân loại fake thành real. Trong thực hành, generator thường dùng non-saturating loss:

\[
\mathcal{L}_{G,adv}
=-\mathbb{E}_x[\log D(x,G(x))].
\]

Cần ghi rõ dạng loss đang dùng vì logistic minimax, non-saturating và least-squares GAN có biểu thức khác nhau.

### 5.2. Reconstruction term

Với paired data, có target y cho mỗi x. Một objective thường dùng:

\[
\mathcal{L}_{G}
=
\mathcal{L}_{G,adv}
+\lambda_{L1}\mathcal{L}_{L1},
\]

\[
\mathcal{L}_{L1}
=
\mathbb{E}_{x,y}\left[\|y-G(x)\|_1\right].
\]

L1 khuyến khích output gần target theo pixel. Lambda_L1 cân bằng realism do discriminator đánh giá và fidelity với paired target.

### 5.3. Vì sao kết hợp adversarial và L1?

L1 đơn thuần có thể tạo output mượt do tối ưu sai số trung bình. Adversarial loss khuyến khích texture và chi tiết trông giống phân phối ảnh thật. Ngược lại, adversarial loss đơn thuần có thể tạo ảnh hợp miền nhưng không khớp nội dung target. Kết hợp hai loss giúp cân bằng hai mục tiêu.

## 6. Pix2pix: baseline paired translation

Pix2pix là một framework paired image-to-image translation dựa trên conditional GAN, thường dùng U-Net generator và PatchGAN discriminator. Generator nhận ảnh nguồn, discriminator đánh giá cặp source-target.

### 6.1. U-Net generator

U-Net có encoder giảm độ phân giải và decoder tăng độ phân giải. Skip connections nối feature maps ở các mức tương ứng của encoder và decoder.

Lợi ích:
- Giữ thông tin không gian chi tiết.
- Truyền cạnh, vị trí và cấu trúc từ input.
- Giảm gánh nặng cho bottleneck phải mã hóa mọi chi tiết.
- Phù hợp với tác vụ cần output căn chỉnh với input.

Skip connections có thể làm model dựa nhiều vào input structure; điều này phù hợp nếu task cần giữ hình học nhưng không thay thế kiểm tra chất lượng translation.

### 6.2. PatchGAN discriminator

PatchGAN phân loại các patch cục bộ thay vì đưa ra một nhãn duy nhất cho toàn ảnh. Output là một grid logits; mỗi vị trí tương ứng receptive field trên ảnh.

PatchGAN khuyến khích texture và local statistics hợp miền đích. Nó thường ít tốn tham số hơn discriminator toàn ảnh ở cùng cấu hình, nhưng có thể bỏ qua lỗi cấu trúc toàn cục nếu receptive field không đủ lớn.

### 6.3. Kích thước patch và receptive field

Patch nhỏ tập trung texture cục bộ. Patch lớn hơn đánh giá cấu trúc ở vùng rộng hơn. Cần chọn receptive field theo tác vụ: texture chuyển đổi có thể cần patch vừa, còn layout hoặc hình dạng lớn cần đánh giá toàn cục bổ sung.

## 7. Generator architecture cho paired translation

Các lựa chọn thường gặp:
- U-Net cho output cần giữ cấu trúc không gian.
- ResNet generator cho translation ở độ phân giải cao hoặc biến đổi appearance.
- Encoder-decoder có attention khi quan hệ vùng xa quan trọng.
- Multi-scale generator/discriminator cho ảnh có nhiều mức cấu trúc.

### 7.1. Skip connections

Skip connections chuyển feature encoder tới decoder ở cùng scale. Chúng giúp khôi phục vị trí và chi tiết, nhưng cũng có thể truyền artifacts hoặc thông tin miền nguồn không mong muốn.

### 7.2. Normalization

BatchNorm, InstanceNorm hoặc GroupNorm có hành vi khác nhau theo batch size và domain. InstanceNorm thường xuất hiện trong style translation vì chuẩn hóa theo từng ảnh; tuy nhiên nó có thể loại bỏ thông tin về độ tương phản hoặc màu sắc cần giữ.

Không chọn normalization chỉ theo tên mô hình. Kiểm tra tác động lên các thuộc tính phải được bảo toàn.

### 7.3. Output activation

Nếu ảnh được chuẩn hóa về [-1,1], Tanh output là lựa chọn phổ biến. Nếu target nằm trong [0,1], Sigmoid có thể phù hợp. Với output không bị giới hạn, linear head có thể cần thiết. Preprocessing và output activation phải nhất quán.

## 8. Reconstruction losses trong paired setting

### 8.1. L1 loss

\[
\mathcal{L}_{L1}=
\frac{1}{CHW}\sum_{c,h,w}|y_{c,h,w}-\hat y_{c,h,w}|.
\]

L1 ít nhạy với outliers hơn L2 và thường giữ cạnh tốt hơn trong một số tác vụ ảnh.

### 8.2. L2/MSE loss

\[
\mathcal{L}_{L2}=
\frac{1}{CHW}\sum_{c,h,w}(y_{c,h,w}-\hat y_{c,h,w})^2.
\]

MSE phạt sai số lớn mạnh hơn. Nó có thể tạo output mượt khi target có nhiều khả năng hợp lệ hoặc bị lệch vị trí.

### 8.3. Perceptual loss

Perceptual loss so sánh feature maps của ảnh sinh và ảnh target qua một network feature extractor đã huấn luyện:

\[
\mathcal{L}_{perc}
=\sum_l w_l
\|\phi_l(\hat y)-\phi_l(y)\|_1.
\]

Nó có thể tập trung vào cấu trúc và đặc trưng thị giác thay vì pixel chính xác. Feature extractor, layer và weights phải được cố định, và domain của feature extractor cần phù hợp.

### 8.4. Structural/edge losses

Với tác vụ cần giữ biên hoặc hình học, có thể thêm edge/gradient loss hoặc structural similarity term. Những loss này phải phản ánh điều cần bảo toàn; nếu target thực sự đổi cấu trúc thì ép edge consistency quá mạnh có thể cản trở translation.

### 8.5. Tổng objective

\[
\mathcal{L}_{G}
=\mathcal{L}_{G,adv}
+\lambda_1\mathcal{L}_{L1}
+\lambda_p\mathcal{L}_{perc}
+\lambda_e\mathcal{L}_{edge}.
\]

Không nhất thiết dùng mọi thành phần. Thêm nhiều loss làm tăng độ phức tạp tune và có thể tạo xung đột gradient.

## 9. Chuẩn bị paired image dataset

Mỗi sample cần có source image và target image tương ứng. Cấu trúc thư mục có thể lưu cùng stem tên file hoặc dùng manifest rõ ràng:

| sample_id | source_path | target_path | split |
|---|---|---|---|
| scene_001 | source/scene_001.png | target/scene_001.png | train |
| scene_002 | source/scene_002.png | target/scene_002.png | train |
| scene_101 | source/scene_101.png | target/scene_101.png | validation |

Không ghép cặp bằng thứ tự file trong folder. Dùng ID hoặc manifest để bảo đảm correspondence.

### 9.1. Geometric transforms phải đồng bộ

Nếu crop, resize, flip hoặc rotate source, phải áp dụng cùng tham số hình học cho target. Nếu áp hai random crops độc lập, paired correspondence bị phá vỡ.

### 9.2. Photometric transforms

Color jitter hoặc brightness transforms cần được xem xét theo semantics. Nếu mục tiêu là chuyển màu, áp cùng color jitter lên cả source và target có thể làm sai supervision. Photometric augmentation có thể được áp riêng khi mô phỏng biến thiên sensor, nhưng phải giữ target mapping hợp lý.

### 9.3. Registration và resolution

Đưa ảnh về resolution phù hợp, nhưng không kéo méo aspect ratio nếu hình học có ý nghĩa. Nếu hai ảnh có kích thước khác nhau, cần registration/resampling có kiểm soát trước training. Lưu transform metadata nếu cần khôi phục tọa độ gốc.

### 9.4. Normalization

Source và target có thể thuộc hai domain có phân phối pixel khác nhau. Có thể chuẩn hóa cả hai theo cùng range nhưng không nhất thiết dùng cùng mean/std nếu preprocessing định nghĩa khác. Cần lưu preprocessing config để inference dùng đúng.

## 10. PyTorch: paired dataset và synchronized transforms

Ví dụ dưới đây dùng manifest chứa cặp đường dẫn. Crop được lấy một lần và áp dụng đồng bộ cho hai ảnh. Để đơn giản, ảnh giả định đã có cùng kích thước và RGB.

```python
from PIL import Image
from torch.utils.data import Dataset
import torchvision.transforms.functional as TF
import random

class PairedImageDataset(Dataset):
    def __init__(self, pairs, crop_size=256):
        self.pairs = pairs
        self.crop_size = crop_size

    def __len__(self):
        return len(self.pairs)

    def __getitem__(self, index):
        source_path, target_path = self.pairs[index]

        source = Image.open(source_path).convert("RGB")
        target = Image.open(target_path).convert("RGB")

        if source.size != target.size:
            raise ValueError("Paired images phải cùng kích thước sau registration")

        width, height = source.size
        size = self.crop_size
        if width < size or height < size:
            raise ValueError("Ảnh nhỏ hơn crop_size; cần resize/pad trước")

        top = random.randint(0, height - size)
        left = random.randint(0, width - size)

        source = TF.crop(source, top, left, size, size)
        target = TF.crop(target, top, left, size, size)

        if random.random() < 0.5:
            source = TF.hflip(source)
            target = TF.hflip(target)

        source = TF.to_tensor(source) * 2.0 - 1.0
        target = TF.to_tensor(target) * 2.0 - 1.0

        return source, target
```

Code minh họa đồng bộ crop và flip. Với ảnh y khoa, bản đồ hoặc dữ liệu định hướng, horizontal flip chỉ được dùng nếu phép biến đổi đó hợp lệ về mặt domain. Với ảnh kích thước khác nhau, hãy xử lý registration/resizing trong preprocessing trước khi dataset chạy.

## 11. PyTorch: paired pix2pix losses

Ví dụ dưới đây giả định generator nhận source và trả ảnh fake; discriminator nhận tensor ghép source với target/fake và trả patch logits.

```python
import torch
import torch.nn.functional as F

def pix2pix_discriminator_loss(discriminator, source, target, fake):
    real_pair = torch.cat([source, target], dim=1)
    fake_pair = torch.cat([source, fake.detach()], dim=1)

    real_logits = discriminator(real_pair)
    fake_logits = discriminator(fake_pair)

    real_loss = F.binary_cross_entropy_with_logits(
        real_logits,
        torch.ones_like(real_logits),
    )
    fake_loss = F.binary_cross_entropy_with_logits(
        fake_logits,
        torch.zeros_like(fake_logits),
    )

    return 0.5 * (real_loss + fake_loss)


def pix2pix_generator_loss(
    discriminator,
    source,
    target,
    fake,
    lambda_l1=100.0,
):
    fake_pair = torch.cat([source, fake], dim=1)
    fake_logits = discriminator(fake_pair)

    adversarial = F.binary_cross_entropy_with_logits(
        fake_logits,
        torch.ones_like(fake_logits),
    )
    reconstruction = F.l1_loss(fake, target)

    total = adversarial + lambda_l1 * reconstruction
    return total, adversarial.detach(), reconstruction.detach()
```

Lambda L1 ở đây là ví dụ khởi điểm thường thấy trong pix2pix-style setup, không phải hằng số tối ưu cho mọi dữ liệu. Scale ảnh, loss reduction và kích thước discriminator output có thể làm thay đổi độ lớn loss.

### 11.1. Training step

```python
# G: generator, D: conditional discriminator
# opt_G và opt_D: optimizer riêng

for source, target in train_loader:
    source = source.to(device)
    target = target.to(device)

    fake = G(source)

    opt_D.zero_grad(set_to_none=True)
    loss_D = pix2pix_discriminator_loss(D, source, target, fake)
    loss_D.backward()
    opt_D.step()

    opt_G.zero_grad(set_to_none=True)
    fake = G(source)
    loss_G, loss_adv, loss_l1 = pix2pix_generator_loss(
        D, source, target, fake, lambda_l1=100.0
    )
    loss_G.backward()
    opt_G.step()
```

Đây là loop rút gọn. Trong triển khai đầy đủ, có thể đóng băng discriminator parameters trong generator step để tránh tính gradient không cần thiết cho D. Cần theo dõi D/G learning balance, checkpoint, scheduler, validation và seed.

## 12. Unpaired translation: bài toán hai phân phối

Trong unpaired setting, ta có samples x~p_data(X) và y~p_data(Y), nhưng không có cặp tương ứng (x,y). Mục tiêu là học generator G:X→Y sao cho phân phối G(X) giống phân phối Y.

Chỉ dùng adversarial loss có thể tạo output thuộc miền Y nhưng không giữ lại nội dung của input. Ví dụ generator có thể biến mọi ảnh nguồn thành một ảnh đích phổ biến, miễn discriminator khó phân biệt. Cần thêm ràng buộc giữ nội dung hoặc cấu trúc.

### 12.1. Distribution matching

Adversarial discriminator D_Y phân biệt ảnh thật y~Y với ảnh fake G(x). Generator cố làm G(x) trông như sample từ Y.

Objective logistic cho G:

\[
\mathcal{L}_{GAN}(G,D_Y,X,Y)
=
\mathbb E_{y\sim Y}[\log D_Y(y)]
+
\mathbb E_{x\sim X}[\log(1-D_Y(G(x)))].
\]

Đây là matching phân phối, không phải matching từng ảnh.

### 12.2. Ambiguity

Nhiều output trong miền Y có thể phù hợp với một input x. Không có paired target để xác định pixel nào là đúng. Vì thế, unpaired translation cần các giả định bổ sung và đánh giá theo mục tiêu content/style preservation.

## 13. CycleGAN: hai mappings và hai discriminators

CycleGAN học hai generator:

\[
G:X\rightarrow Y,
\qquad
F:Y\rightarrow X.
\]

Và hai discriminator:
- D_Y phân biệt ảnh thật trong Y với ảnh sinh G(x).
- D_X phân biệt ảnh thật trong X với ảnh sinh F(y).

Generator G cần tạo output thuộc Y. Generator F cần tạo output thuộc X. Hai discriminator đánh giá tính chân thực theo từng domain.

### 13.1. Sơ đồ chu trình

```mermaid
flowchart LR
    X["x from domain X"] --> G["Generator G: X to Y"]
    G --> YHAT["G(x) in Y"]
    YHAT --> F["Generator F: Y to X"]
    F --> XREC["F(G(x))"]
    X --> CYCLE["Compare with x"]
    XREC --> CYCLE
    Y["y from domain Y"] --> F2["Generator F: Y to X"]
    F2 --> XHAT["F(y) in X"]
    XHAT --> G2["Generator G: X to Y"]
    G2 --> YREC["G(F(y))"]
    Y --> CYCLE2["Compare with y"]
    YREC --> CYCLE2
```

### 13.2. Vì sao cần hai chiều?

Nếu chỉ có G:X→Y và adversarial loss, G có thể bỏ qua cấu trúc input. Cycle path F(G(x)) buộc output sinh ra còn giữ đủ thông tin để F có thể tái tạo x. Tương tự G(F(y)) tái tạo y.

Hai generator không nhất thiết là nghịch đảo toán học chính xác. Cycle loss chỉ khuyến khích tái tạo trong dữ liệu và objective đã huấn luyện.

## 14. Cycle-consistency loss

Cycle consistency yêu cầu ánh xạ đi và về gần với input ban đầu:

\[
\mathcal{L}_{cyc}
=
\mathbb E_{x\sim X}
[\|F(G(x))-x\|_1]
+
\mathbb E_{y\sim Y}
[\|G(F(y))-y\|_1].
\]

Lambda_cyc điều khiển mức độ ràng buộc chu trình trong tổng generator objective.

### 14.1. Ý nghĩa

Cycle loss khuyến khích mapping giữ lại đủ thông tin để khôi phục input sau khi đi qua domain đích và quay về domain nguồn. Nó giúp hạn chế một số ánh xạ tùy tiện chỉ tối ưu domain realism.

### 14.2. Giới hạn của cycle consistency

Cycle consistency không bảo đảm:
- Output G(x) giữ đúng mọi semantic attributes.
- Mapping là duy nhất.
- Không có hidden information encoding.
- Mọi pixel hoặc cấu trúc được bảo toàn.
- Translation đúng với mục tiêu ứng dụng.

Một model có thể giấu thông tin nguồn trong texture khó nhận biết để generator ngược khôi phục input, trong khi output nhìn không tự nhiên ở một số chi tiết. Cycle loss thấp không đủ để chứng minh content preservation.

### 14.3. Cycle weight quá lớn hoặc quá nhỏ

Lambda_cyc quá nhỏ có thể khiến mapping thay đổi nội dung nhiều hoặc bỏ qua input. Quá lớn có thể cản trở biến đổi domain cần thiết, khiến model gần identity hoặc chỉ thay đổi nhẹ. Cần sweep trên validation và kiểm tra trực quan/task-specific metrics.

## 15. Identity loss và các ràng buộc bổ sung

Identity loss thường yêu cầu generator không thay đổi ảnh vốn đã thuộc miền đích:

\[
\mathcal{L}_{id}
=
\mathbb E_{y\sim Y}[\|G(y)-y\|_1]
+
\mathbb E_{x\sim X}[\|F(x)-x\|_1].
\]

Ở đây G nhận ảnh thuộc Y và F nhận ảnh thuộc X. Identity term có thể giúp giữ màu sắc hoặc tránh thay đổi không cần thiết trong một số tác vụ.

### 15.1. Khi nào identity loss hữu ích?

Có thể hữu ích khi translation chủ yếu thay đổi một số thuộc tính appearance, còn màu sắc hoặc cấu trúc khác cần giữ. Tuy nhiên, nếu hai domain có khác biệt rộng, identity mapping có thể xung đột với mục tiêu translation.

### 15.2. Perceptual/content constraints

Có thể dùng feature consistency hoặc task-specific constraints để bảo toàn nội dung. Ví dụ giữ segmentation masks, landmarks hoặc identity embeddings. Các ràng buộc này cần ground truth hoặc feature extractor đáng tin cậy; nếu không, chúng có thể áp đặt bias sai.

### 15.3. Tổng CycleGAN objective

\[
\mathcal{L}_{G,F}
=
\mathcal{L}_{GAN}(G,D_Y)
+\mathcal{L}_{GAN}(F,D_X)
+\lambda_{cyc}\mathcal{L}_{cyc}
+\lambda_{id}\mathcal{L}_{id}.
\]

Tổng loss của discriminator được tối ưu riêng cho D_X và D_Y. Cần ghi rõ hệ số, adversarial formulation và cách tính trung bình các thành phần.

## 16. CycleGAN architecture

CycleGAN thường dùng ResNet-based generators và PatchGAN discriminators, nhưng có thể thay đổi theo độ phân giải và domain.

### 16.1. ResNet generator

Generator thường gồm:
- Downsampling layers để giảm resolution và tăng channels.
- Residual blocks để xử lý features ở latent spatial scale.
- Upsampling layers để khôi phục resolution.
- Output layer với activation phù hợp pixel range.

Residual blocks giúp truyền thông tin qua mạng sâu. Kiến trúc cần đủ receptive field để biến đổi các patterns liên quan.

### 16.2. Instance normalization

InstanceNorm thường được dùng trong style/domain translation. Nó chuẩn hóa feature map từng sample, giảm phụ thuộc batch statistics. Nhưng có thể loại bỏ thông tin contrast/intensity cần thiết; phải đánh giá theo domain.

### 16.3. Discriminator theo domain

D_X chỉ đánh giá ảnh thuộc X; D_Y chỉ đánh giá ảnh thuộc Y. Chúng không nhận paired condition như pix2pix. Nếu vô tình dùng chung discriminator hoặc điều kiện hóa sai, objective không còn tương ứng với CycleGAN chuẩn.

## 17. PyTorch: CycleGAN loss components

Ví dụ dưới đây dùng least-squares GAN (LSGAN) với MSE giữa discriminator score và target label. Đây là một lựa chọn phổ biến để giảm vấn đề gradient trong một số GAN settings.

```python
import torch
import torch.nn.functional as F

def lsgan_discriminator_loss(discriminator, real, fake):
    real_score = discriminator(real)
    fake_score = discriminator(fake.detach())

    loss_real = F.mse_loss(
        real_score,
        torch.ones_like(real_score),
    )
    loss_fake = F.mse_loss(
        fake_score,
        torch.zeros_like(fake_score),
    )
    return 0.5 * (loss_real + loss_fake)


def lsgan_generator_loss(discriminator, fake):
    score = discriminator(fake)
    return F.mse_loss(score, torch.ones_like(score))


def cycle_consistency_loss(x, y, fake_y, fake_x, rec_x, rec_y):
    return F.l1_loss(rec_x, x) + F.l1_loss(rec_y, y)


def identity_loss(x, y, same_x, same_y):
    return F.l1_loss(same_x, x) + F.l1_loss(same_y, y)
```

Trong code, fake_y=G(x), fake_x=F(y), rec_x=F(fake_y) và rec_y=G(fake_x). same_x=F(x) và same_y=G(y) chỉ được tính nếu dùng identity loss. Tên tham số nhằm nhấn mạnh dữ liệu và chiều mapping; cần bảo đảm generator nhận đúng channel count/domain.

### 17.1. Generator objective

```python
def cyclegan_generator_loss(
    G, F_map, D_X, D_Y, x, y,
    lambda_cycle=10.0,
    lambda_identity=5.0,
):
    fake_y = G(x)
    fake_x = F_map(y)

    rec_x = F_map(fake_y)
    rec_y = G(fake_x)

    adv_G = lsgan_generator_loss(D_Y, fake_y)
    adv_F = lsgan_generator_loss(D_X, fake_x)

    cyc = (
        F.l1_loss(rec_x, x)
        + F.l1_loss(rec_y, y)
    )

    same_x = F_map(x)
    same_y = G(y)
    ident = (
        F.l1_loss(same_x, x)
        + F.l1_loss(same_y, y)
    )

    total = (
        adv_G + adv_F
        + lambda_cycle * cyc
        + lambda_identity * ident
    )

    return total, {
        "adv_G": adv_G.detach(),
        "adv_F": adv_F.detach(),
        "cycle": cyc.detach(),
        "identity": ident.detach(),
    }
```

Identity loss ở ví dụ được bật mặc định theo lambda_identity; đặt hệ số bằng 0 nếu không dùng, nhưng khi đó có thể bỏ phép tính same_x/same_y để tiết kiệm compute. Việc gọi F_map(x) và G(y) yêu cầu số channels và preprocessing phù hợp giữa hai domain.

### 17.2. Discriminator update

```python
# D_X đánh giá real x và fake_x=F(y)
opt_D_X.zero_grad(set_to_none=True)
loss_D_X = lsgan_discriminator_loss(D_X, x, fake_x)
loss_D_X.backward()
opt_D_X.step()

# D_Y đánh giá real y và fake_y=G(x)
opt_D_Y.zero_grad(set_to_none=True)
loss_D_Y = lsgan_discriminator_loss(D_Y, y, fake_y)
loss_D_Y.backward()
opt_D_Y.step()
```

Đây là minh họa cho hai discriminator. Training loop hoàn chỉnh cần quản lý thứ tự cập nhật, tính fake outputs đúng thời điểm, optimizer riêng, scheduler và replay buffer nếu dùng.

## 18. Unpaired dataset và sampling

Unpaired loader trả về một ảnh từ X và một ảnh từ Y độc lập. Không cần cùng index hoặc cùng scene.

```python
from PIL import Image
from torch.utils.data import Dataset
import random
import torchvision.transforms as T

class UnpairedImageDataset(Dataset):
    def __init__(self, files_x, files_y, transform=None):
        self.files_x = files_x
        self.files_y = files_y
        self.transform = transform

    def __len__(self):
        return max(len(self.files_x), len(self.files_y))

    def __getitem__(self, index):
        path_x = self.files_x[index % len(self.files_x)]
        path_y = random.choice(self.files_y)

        image_x = Image.open(path_x).convert("RGB")
        image_y = Image.open(path_y).convert("RGB")

        if self.transform is not None:
            image_x = self.transform(image_x)
            image_y = self.transform(image_y)

        return image_x, image_y


transform = T.Compose([
    T.Resize((256, 256)),
    T.ToTensor(),
    T.Normalize((0.5, 0.5, 0.5), (0.5, 0.5, 0.5)),
])
```

Đây là sampler đơn giản. Trong thực tế, cần kiểm tra domain không rỗng, quy tắc epoch/sampling, split độc lập và cân bằng dữ liệu. Nếu hai domain có kích thước khác nhau, phải xác định số steps/epoch và cách lấy mẫu để không bỏ qua một phần dữ liệu.

### 18.1. Không ghép cặp ngầm

Việc loader trả về (x,y) cùng một lần không có nghĩa chúng là paired. Loss cycle/adversarial không được tính L1 trực tiếp giữa x và y vì chúng không tương ứng.

## 19. Ổn định GAN training

GAN training là trò chơi tối ưu giữa generator và discriminator. Nếu một mạng áp đảo mạng kia, gradient hữu ích có thể suy giảm hoặc training dao động.

### 19.1. Least-squares GAN

LSGAN thay binary cross-entropy bằng bình phương sai số giữa discriminator score và nhãn real/fake. Nó có thể tạo gradient khác với logistic GAN và được dùng trong một số image translation recipes.

### 19.2. Replay buffer

CycleGAN thường dùng image pool/replay buffer để discriminator nhìn thấy một số fake images từ các bước trước thay vì chỉ fake images mới nhất. Điều này có thể làm discriminator update bớt dao động. Cần quản lý buffer đúng domain và không trộn fake_X với fake_Y.

### 19.3. Learning rate và update ratio

Có thể dùng learning rates khác nhau cho G và D hoặc điều chỉnh số lần update. Không có tỷ lệ cố định phù hợp mọi bài toán. Theo dõi adversarial losses, discriminator scores, visual outputs và validation metrics.

### 19.4. Normalization và initialization

Initialization, normalization và optimizer ảnh hưởng độ ổn định. InstanceNorm, BatchNorm, spectral normalization hoặc gradient penalty có thể được thử theo kiến trúc. Thay nhiều kỹ thuật cùng lúc sẽ khó xác định yếu tố cải thiện.

### 19.5. Data augmentation

Augmentation giúp tăng đa dạng nhưng phải áp dụng phù hợp:
- Paired: geometric transforms đồng bộ trên source và target.
- Unpaired: mỗi domain có thể được augment độc lập nếu semantics vẫn phù hợp.
- Không dùng augmentation làm mất alignment hoặc thay đổi nhãn ngầm.

## 20. Đánh giá paired translation

Vì có target y tương ứng, paired translation cho phép so sánh output với ground truth.

### 20.1. PSNR

Peak Signal-to-Noise Ratio được tính từ MSE và data range:

\[
PSNR=10\log_{10}\left(\frac{MAX^2}{MSE}\right).
\]

PSNR cao hơn nghĩa là pixel error thấp hơn theo cách đo này. Phải công bố data range, normalization và cách xử lý channel.

### 20.2. SSIM

Structural Similarity Index so sánh luminance, contrast và structure ở vùng ảnh. SSIM bổ sung cho pixel metrics nhưng không phản ánh đầy đủ realism hoặc độ đúng ngữ nghĩa.

### 20.3. LPIPS

LPIPS so sánh feature distances từ deep networks. Nó có thể phản ánh perceptual similarity tốt hơn pixel-wise metrics trong một số trường hợp. Cần ghi backbone và preprocessing.

### 20.4. Task-specific metrics

Với satellite-to-map có thể đo segmentation/road topology; với medical translation cần đánh giá cấu trúc giải phẫu, task performance và chuyên gia domain. PSNR/SSIM cao không chứng minh nội dung y khoa được bảo toàn.

### 20.5. Visual review

Xem source, target và generated image cạnh nhau. Chọn cả mẫu điển hình và failure cases; tránh chỉ trình bày những output đẹp nhất.

## 21. Đánh giá unpaired translation

Unpaired setting không có target cụ thể cho từng input, nên PSNR/SSIM pixel-wise thường không phù hợp như paired metrics.

### 21.1. FID

Fréchet Inception Distance so sánh thống kê feature distributions của ảnh real và generated. FID thấp hơn thường được diễn giải là distributions gần nhau hơn theo feature extractor đã chọn.

FID không đo trực tiếp:
- Content preservation cho từng input.
- Correspondence giữa source và generated output.
- Tính đúng đắn của cấu trúc trong ứng dụng.
- Mức độ một output cụ thể được dịch đúng.

Kết quả phụ thuộc số lượng samples, preprocessing, feature extractor và implementation.

### 21.2. KID

Kernel Inception Distance là một metric phân phối dựa trên kernel, có thể cung cấp ước lượng khác FID và có tính chất unbiased estimator trong formulation chuẩn. Cần dùng cùng preprocessing và số lượng samples khi so sánh.

### 21.3. Precision/recall for generative models

Các metric precision/recall cho generative models cố gắng phân biệt fidelity với coverage/diversity. Model có thể tạo ảnh chất lượng cao nhưng thiếu mode của domain, hoặc đa dạng nhưng nhiều ảnh không thực tế.

### 21.4. Content preservation

Vì không có paired target, cần đánh giá riêng việc giữ nội dung:
- Feature consistency qua pretrained encoders phù hợp.
- Segmentation/landmark consistency nếu có annotations.
- Object identity hoặc structure metrics theo domain.
- Human evaluation với rubric rõ ràng.
- Kiểm tra các thuộc tính không được phép thay đổi.

Cycle reconstruction error không thay thế các phép đo này.

### 21.5. Không so sánh FID một cách máy móc

FID giữa hai nghiên cứu chỉ có thể so sánh khi dataset, preprocessing, resolution, feature extractor, sample count và implementation tương thích. Không dùng FID đơn lẻ để kết luận model an toàn hoặc phù hợp domain-specific task.

## 22. Failure modes và chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Output giống target nhưng lệch vị trí | Paired registration sai hoặc crop không đồng bộ | Overlay source/target và kiểm tra landmarks |
| Output mờ | L1/L2 chi phối hoặc target đa nghiệm | Xem loss balance và perceptual quality |
| Texture giả/đốm checkerboard | Upsampling artifacts hoặc discriminator instability | Kiểm tra architecture và frequency artifacts |
| Generator đổi nội dung | Adversarial objective thiếu content constraint | Đo semantic/structure preservation |
| Cycle loss thấp nhưng translation sai | Model mã hóa thông tin ẩn hoặc giữ identity quá mức | Human review và task-specific checks |
| Mode collapse | Generator tạo ít kiểu output | Đo diversity và phân phối feature |
| Màu bị đổi không mong muốn | InstanceNorm/identity policy/loss weights | So màu theo vùng và ablate normalization |
| Domain Y realism tốt nhưng source structure mất | Discriminator chỉ đánh giá domain appearance | Thêm content constraints phù hợp và kiểm tra |
| Paired loss lớn bất thường | Pixel range hoặc normalization không khớp | Kiểm tra input/target ranges |
| Training dao động | G/D imbalance hoặc learning rate không phù hợp | Theo dõi scores, gradients và sample grids |
| Unpaired loader vô tình ghép cặp | Dựa trên file order hoặc index chung | Audit sampler và manifest |
| FID thấp nhưng output vô dụng | Metric chỉ phản ánh distribution-level appearance | Đánh giá content/task constraints riêng |

## 23. Giới hạn và rủi ro theo domain

Image translation có thể tạo chi tiết không tồn tại trong ảnh nguồn. Với ứng dụng sáng tạo, điều này có thể chấp nhận được; với y khoa, viễn thám hoặc kiểm tra công nghiệp, chi tiết sinh thêm có thể gây quyết định sai.

### 23.1. Medical image translation

Ảnh modality này sang modality khác không bảo đảm tương đương thông tin chẩn đoán. Model có thể xóa hoặc tạo cấu trúc nhỏ. Cần paired acquisition/registration phù hợp khi có thể, đánh giá theo task lâm sàng và chuyên gia, kiểm tra subgroup và failure cases. Không dùng ảnh sinh thay thế dữ liệu đo gốc nếu chưa được thẩm định.

### 23.2. Satellite-to-map

Một ảnh vệ tinh có thể thiếu thông tin do mây, bóng hoặc độ phân giải. Generator có thể suy đoán đường hoặc công trình không quan sát được. Cần đo topology, geospatial alignment và uncertainty, không chỉ đánh giá realism bản đồ.

### 23.3. Domain shift

Model có thể thất bại khi camera, mùa, quốc gia, cảm biến, ánh sáng hoặc acquisition protocol thay đổi. Cần test trên nguồn độc lập và phân tích theo domain.

### 23.4. Identity và semantic preservation

Nếu ứng dụng yêu cầu giữ danh tính, vật thể, cấu trúc hoặc số lượng thành phần, phải định nghĩa rõ invariants và metric. Không mặc định cycle consistency hoặc adversarial realism đủ để bảo toàn chúng.

## 24. Thiết kế benchmark paired và unpaired

Benchmark cần phản ánh đúng supervision setting.

### 24.1. Paired protocol

- Split theo scene, subject, location hoặc acquisition session trước khi tạo crop.
- Giữ source-target correspondence trong mọi transform hình học.
- Fit normalization trên train.
- Dùng validation chọn loss weights và checkpoint.
- Báo PSNR/SSIM/LPIPS cùng task-specific metrics.
- Báo số lượng pairs, resolution và registration quality.

### 24.2. Unpaired protocol

- Split độc lập theo subject/location/source cho cả X và Y.
- Không giả lập correspondence bằng index.
- Đánh giá distribution quality bằng FID/KID và diversity metrics.
- Đánh giá content preservation bằng metrics độc lập.
- Human review theo rubric và sampling protocol định trước.
- Kiểm tra output trên từng subgroup/domain.

### 24.3. Fair comparison

Khi so paired với unpaired methods:
- Ghi rõ lượng paired supervision được sử dụng.
- Dùng cùng test domain và resolution nếu so sánh hợp lệ.
- Không cho paired method dùng test target để tune.
- Không đánh giá unpaired bằng pixel metrics như thể có correspondence.
- Báo compute, parameter count, training steps và augmentation.

### 24.4. Ablation

Có thể ablate:
- Adversarial-only so với adversarial + L1.
- U-Net so với ResNet generator.
- PatchGAN receptive field.
- Lambda_L1, lambda_cycle, lambda_identity.
- Logistic GAN so với LSGAN.
- Có/không replay buffer.
- Có/không perceptual/content loss.
- Các mức augmentation và normalization.

Mỗi thí nghiệm cần giả thuyết và metric chính. Không thay đồng thời nhiều yếu tố nếu muốn xác định nguyên nhân.

## 25. Quy trình lựa chọn model

Một quy trình ra quyết định thực tế:

1. Xác định điều gì phải giữ nguyên: cấu trúc, vị trí, màu, identity hay chỉ domain appearance.
2. Kiểm tra có paired correspondence và registration quality hay không.
3. Chọn paired pix2pix-style baseline nếu có cặp đáng tin cậy.
4. Chọn unpaired CycleGAN-style baseline nếu chỉ có hai domain sets.
5. Xây dựng baseline đơn giản và đánh giá failure cases.
6. Chọn loss weights bằng validation.
7. Đánh giá chất lượng domain và content preservation riêng.
8. Kiểm tra domain shift và rủi ro ứng dụng trước khi triển khai.

Một model có FID hoặc adversarial score tốt nhưng thay đổi cấu trúc quan trọng không phù hợp với tác vụ đòi hỏi content preservation.

## 26. Bài tập tự luyện và đáp án đối chiếu

### Bài 1 — Paired hay unpaired?

Một nhóm có 2.000 ảnh chụp ban ngày và 2.000 ảnh chụp ban đêm từ các địa điểm khác nhau, không có cặp cùng cảnh. Đây là thiết lập nào? Vì sao?

<details>
<summary>Đáp án bài 1</summary>

Đây là unpaired setting. Hai tập đại diện cho hai miền day/night nhưng không có correspondence giữa từng ảnh. Không được ghép theo thứ tự file để tạo paired targets.

</details>

### Bài 2 — Registration error

Hai ảnh nguồn và đích mô tả cùng cảnh nhưng lệch nhau 8 pixel theo chiều ngang. Vì sao L1 loss có thể phạt mạnh dù output nhìn hợp lý?

<details>
<summary>Đáp án bài 2</summary>

Pixel-wise L1 so sánh cùng tọa độ. Khi ảnh lệch, một cạnh đúng về hình học nhưng nằm ở vị trí khác vẫn tạo sai số ở nhiều pixel. Cần registration tốt hơn hoặc loss ít nhạy với alignment tùy task.

</details>

### Bài 3 — Conditional discriminator

Trong pix2pix, vì sao discriminator nhận cả source image và target/fake image?

<details>
<summary>Đáp án bài 3</summary>

Discriminator cần đánh giá tính hợp lý của cặp điều kiện–đầu ra. Nếu chỉ nhìn target, nó chỉ học phân biệt ảnh thuộc domain Y, không kiểm tra output có phù hợp với source x hay không.

</details>

### Bài 4 — L1 và adversarial loss

Điều gì có thể xảy ra nếu chỉ dùng L1 trong paired translation? Điều gì có thể xảy ra nếu chỉ dùng adversarial loss?

<details>
<summary>Đáp án bài 4</summary>

Chỉ L1 có thể tạo output mượt và thiếu texture khi target đa nghiệm. Chỉ adversarial loss có thể tạo ảnh realistic trong domain Y nhưng không giữ đúng nội dung hoặc correspondence với source.

</details>

### Bài 5 — Cycle consistency

Viết hai nhánh cycle consistency của CycleGAN.

<details>
<summary>Đáp án bài 5</summary>

Nhánh X: F(G(x)) gần x. Nhánh Y: G(F(y)) gần y. Loss thường là tổng kỳ vọng L1 của hai sai số tái tạo này trên samples từ X và Y.

</details>

### Bài 6 — Identity loss

Nếu G:X→Y và ảnh y vốn đã thuộc miền Y, identity loss yêu cầu điều gì?

<details>
<summary>Đáp án bài 6</summary>

G(y) nên gần y. Tương tự F(x) nên gần x với x thuộc miền X. Điều này có thể giúp giữ các thuộc tính không cần thay đổi nhưng có thể cản trở translation nếu áp quá mạnh.

</details>

### Bài 7 — PatchGAN

PatchGAN đánh giá patch cục bộ. Một hạn chế có thể có nếu receptive field quá nhỏ là gì?

<details>
<summary>Đáp án bài 7</summary>

Discriminator có thể đánh giá texture cục bộ tốt nhưng bỏ qua bố cục hoặc cấu trúc toàn ảnh. Cần receptive field lớn hơn hoặc thêm global/task-specific evaluation.

</details>

### Bài 8 — Chọn metric

Một bài toán unpaired day-to-night translation không có target tương ứng cho từng input. Vì sao PSNR pixel-wise không phải metric chính phù hợp?

<details>
<summary>Đáp án bài 8</summary>

Không có ground-truth target tương ứng để tính pixel error có ý nghĩa. Có thể dùng FID/KID cho domain distribution, đồng thời đánh giá content preservation và human/task metrics riêng.

</details>

### Bài 9 — Cycle loss thấp

Cycle loss thấp có chứng minh generator giữ đúng semantic content không? Giải thích.

<details>
<summary>Đáp án bài 9</summary>

Không. Generator có thể giữ thông tin ẩn để inverse mapping khôi phục input, trong khi output translation vẫn thay đổi hoặc làm mất nội dung quan trọng. Cần metric content/task-specific và human review.

</details>

### Bài 10 — Thiết kế benchmark

Đề xuất benchmark so pix2pix và CycleGAN cho một tác vụ chuyển ảnh. Nêu điều kiện dữ liệu, metric và yếu tố cần kiểm soát.

<details>
<summary>Gợi ý đáp án bài 10</summary>

Tạo paired test set có registration đáng tin cậy để đánh giá pix2pix bằng PSNR/SSIM/LPIPS và task metrics. Với CycleGAN, huấn luyện chỉ bằng unpaired train domains, đánh giá domain quality bằng FID/KID, diversity và content preservation bằng metric độc lập. Giữ resolution, preprocessing, test domains, compute budget và protocol công bố rõ. Không dùng test pairs để tune CycleGAN và không áp pixel metrics cho unpaired samples không tương ứng.

</details>

## 27. Checklist trước khi huấn luyện

- [ ] Đã định nghĩa domain X, domain Y và thuộc tính cần thay đổi/giữ nguyên.
- [ ] Đã xác định dữ liệu paired, weakly paired hay unpaired.
- [ ] Đã kiểm tra correspondence và registration quality nếu paired.
- [ ] Đã tạo manifest source-target theo sample IDs, không ghép theo file order.
- [ ] Đã đồng bộ geometric transforms cho paired images.
- [ ] Đã xác định preprocessing, resolution, color space và pixel range.
- [ ] Đã chọn generator/discriminator phù hợp độ phân giải và task.
- [ ] Đã chọn adversarial objective và reconstruction/content losses.
- [ ] Đã tune lambda weights trên validation.
- [ ] Đã thiết kế cycle/identity terms đúng chiều nếu dùng CycleGAN.
- [ ] Đã kiểm tra unpaired sampler không tạo correspondence giả.
- [ ] Đã theo dõi G/D losses và lưu sample grids qua epochs.
- [ ] Đã đánh giá paired metrics hoặc unpaired metrics đúng setting.
- [ ] Đã đánh giá content preservation riêng với domain realism.
- [ ] Đã kiểm tra mode collapse, semantic drift và artifacts.
- [ ] Đã split theo subject/scene/location/session để tránh leakage.
- [ ] Đã test domain shift và các failure cases quan trọng.
- [ ] Đã lưu checkpoint, preprocessing, loss weights, seeds và evaluation protocol.

## 28. Ghi nhớ cốt lõi

Paired image-to-image translation có cặp source-target tương ứng và có thể dùng conditional GAN cùng reconstruction losses như L1, perceptual hoặc structural losses. Pix2pix là baseline tiêu biểu với U-Net generator và PatchGAN discriminator. Geometric transforms phải đồng bộ giữa hai ảnh; nếu registration sai, pixel-wise losses sẽ phạt cả những output hợp lý nhưng lệch tọa độ.

Unpaired translation chỉ có hai tập domain độc lập. CycleGAN học hai mappings G:X→Y và F:Y→X, hai discriminators theo domain, adversarial losses và cycle-consistency loss; identity loss có thể bổ sung khi cần giữ thuộc tính không đổi. Cycle consistency hạn chế một số ánh xạ tùy tiện nhưng không bảo đảm semantic preservation hay mapping duy nhất.

Với **AI_DEEP_LEARNING**, hãy chọn paired/unpaired theo chất lượng correspondence và mục tiêu ứng dụng. Paired evaluation có thể dùng PSNR, SSIM, LPIPS và task metrics; unpaired evaluation cần FID/KID, diversity, content-preservation metrics và human review phù hợp. Không để realism thay thế tính đúng nội dung, đặc biệt trong ảnh y khoa, viễn thám và các domain có ràng buộc cấu trúc nghiêm ngặt.
