# Đọc FID cùng giới hạn về bộ đặc trưng và cỡ mẫu

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích Fréchet Inception Distance (FID) và lý do metric này được dùng để đánh giá ảnh do GAN sinh.
2. Dẫn giải công thức FID từ khoảng cách Wasserstein-2 giữa hai phân phối Gaussian trên feature space.
3. Phân biệt phân phối ảnh thật/ảnh sinh với Gaussian approximation trên đặc trưng của mạng trích xuất.
4. Phân tích ảnh hưởng của feature extractor, trọng số pretrained, layer đặc trưng và preprocessing.
5. Giải thích finite-sample bias, covariance estimation và vì sao FID phụ thuộc số lượng mẫu.
6. Thiết kế protocol so sánh công bằng với cùng reference set, số mẫu sinh và implementation.
7. Tính FID từ feature vectors bằng NumPy/SciPy và kiểm tra vấn đề số học.
8. Dùng KID, precision/recall và các kiểm tra bổ sung để tránh diễn giải FID quá mức.

Bài thuộc chương **Mạng sinh đối kháng** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Với GAN tạo ảnh, FID là một metric phân phối thường dùng để so sánh tập ảnh sinh với tập ảnh thật. Tuy nhiên, FID không đo chất lượng ảnh một cách tuyệt đối: nó đo khác biệt giữa hai phân phối Gaussian được ước lượng trong feature space của một mạng cố định.

> **Ý chính:** FID thấp hơn thường biểu thị phân phối feature của ảnh sinh gần phân phối feature của ảnh thật hơn theo bộ trích xuất đã chọn. Kết quả chỉ có ý nghĩa khi feature extractor, preprocessing, reference data, số lượng mẫu và cách tính được giữ nhất quán. FID không thay thế đánh giá độ đa dạng, chất lượng từng ảnh hay sự phù hợp ngữ nghĩa.

## 1. FID đo điều gì?

Fréchet Inception Distance (FID) so sánh tập ảnh thật và tập ảnh sinh sau khi đưa chúng qua một feature extractor cố định, thường là một mạng Inception pretrained. Thay vì so sánh pixel trực tiếp, FID so sánh thống kê của các vector đặc trưng.

Quy trình khái quát:

1. Lấy một tập ảnh thật từ reference split.
2. Sinh một tập ảnh từ generator.
3. Đưa cả hai tập qua cùng feature extractor và cùng preprocessing.
4. Thu thập feature vectors tại layer được quy định.
5. Ước lượng mean và covariance của hai tập feature.
6. Tính khoảng cách Fréchet giữa hai Gaussian có các thống kê đó.

Nếu ký hiệu feature thật là \(f_r\) và feature sinh là \(f_g\), FID so sánh:

\[
\mathcal N(\mu_r,\Sigma_r)
\quad\text{và}\quad
\mathcal N(\mu_g,\Sigma_g).
\]

FID càng thấp thường càng tốt trong cùng một protocol. FID bằng 0 về lý thuyết khi hai Gaussian feature distributions trùng nhau; với ước lượng hữu hạn, giá trị thực nghiệm còn chịu sai số lấy mẫu và sai số số học.

### 1.1. Vì sao dùng feature space?

Khoảng cách pixel giữa hai ảnh không phản ánh tốt mức tương đồng ngữ nghĩa. Hai ảnh cùng loại đối tượng có thể khác pixel vì vị trí, ánh sáng hoặc texture. Feature extractor pretrained tạo biểu diễn mà một số biến đổi pixel được gom lại theo đặc trưng học được.

Điều này cũng tạo ra một giới hạn: FID chỉ nhìn dữ liệu qua lăng kính của feature extractor. Nếu mạng đặc trưng không biểu diễn tốt domain hoặc thuộc tính mà ta quan tâm, FID có thể bỏ sót lỗi quan trọng.

## 2. Feature extractor và phân phối Gaussian

Trong thiết lập FID phổ biến, ảnh được đưa qua Inception-v3 pretrained và lấy activation ở một layer sâu, thường là pooled feature vector 2048 chiều. Các activation này được dùng như biểu diễn của ảnh.

Gọi:

\[
f_r^{(i)}=\phi(x_r^{(i)}),\qquad
f_g^{(j)}=\phi(x_g^{(j)}),
\]

trong đó \(\phi\) là feature extractor cố định.

Với \(n_r\) ảnh thật và \(n_g\) ảnh sinh, ước lượng:

\[
\mu_r=\frac{1}{n_r}\sum_i f_r^{(i)},\qquad
\mu_g=\frac{1}{n_g}\sum_j f_g^{(j)}.
\]

Covariance mẫu:

\[
\Sigma_r=\frac{1}{n_r-1}
\sum_i(f_r^{(i)}-\mu_r)(f_r^{(i)}-\mu_r)^\top,
\]

\[
\Sigma_g=\frac{1}{n_g-1}
\sum_j(f_g^{(j)}-\mu_g)(f_g^{(j)}-\mu_g)^\top.
\]

FID giả định hai phân phối feature có thể được xấp xỉ bằng Gaussian với mean và covariance vừa ước lượng. Đây là xấp xỉ bậc hai, không có nghĩa feature distribution thực sự là Gaussian.

### 2.1. Ý nghĩa hai thống kê

- Mean khác nhau phản ánh độ lệch vị trí trung tâm của feature distributions.
- Covariance khác nhau phản ánh khác biệt về độ phân tán và tương quan giữa các chiều feature.

Hai tập có mean gần nhau nhưng covariance khác nhau vẫn có FID lớn. Ngược lại, hai phân phối có cùng mean và covariance nhưng khác cấu trúc đa mode hoặc higher-order moments có thể cho FID thấp dù khác biệt thực tế vẫn đáng kể.

## 3. Công thức FID từ Wasserstein-2

Với hai phân phối Gaussian đa biến:

\[
P_r=\mathcal N(\mu_r,\Sigma_r),\qquad
P_g=\mathcal N(\mu_g,\Sigma_g),
\]

bình phương khoảng cách Wasserstein-2 có công thức:

\[
\boxed{
\operatorname{FID}(P_r,P_g)=
\|\mu_r-\mu_g\|_2^2+
\operatorname{Tr}\left(
\Sigma_r+\Sigma_g
-2(\Sigma_r^{1/2}\Sigma_g\Sigma_r^{1/2})^{1/2}
\right).
}
\]

Một dạng thường thấy trong code là:

\[
\boxed{
\operatorname{FID}=
\|\mu_r-\mu_g\|_2^2+
\operatorname{Tr}\left(
\Sigma_r+\Sigma_g-2(\Sigma_r\Sigma_g)^{1/2}
\right).
}
\]

Hai cách viết liên hệ qua tính chất trace của ma trận trong điều kiện covariance đối xứng nửa xác định dương. Trong tính toán số, tích \(\Sigma_r\Sigma_g\) không nhất thiết đối xứng, vì vậy căn bậc hai ma trận có thể xuất hiện phần ảo rất nhỏ do sai số làm tròn.

### 3.1. Thành phần mean

\[
D_{\mathrm{mean}}=\|\mu_r-\mu_g\|_2^2.
\]

Thành phần này phạt sự dịch chuyển trung tâm feature. Nếu generator tạo ảnh có nội dung hoặc appearance lệch rõ so với reference, mean feature có thể thay đổi.

### 3.2. Thành phần covariance

\[
D_{\mathrm{cov}}=
\operatorname{Tr}\left(
\Sigma_r+\Sigma_g
-2(\Sigma_r^{1/2}\Sigma_g\Sigma_r^{1/2})^{1/2}
\right).
\]

Thành phần này so sánh hình dạng Gaussian approximation, bao gồm độ phân tán và tương quan giữa các chiều. Nó không trực tiếp đếm số mode hay đo độ đa dạng theo một định nghĩa riêng.

### 3.3. Ví dụ một chiều

Trong một chiều, covariance chỉ là variance. FID giữa:

\[
P_r=\mathcal N(0,1),\qquad
P_g=\mathcal N(1,4)
\]

là:

\[
\operatorname{FID}=(0-1)^2+
(\sqrt{1}-\sqrt{4})^2
=1+(1-2)^2=2.
\]

Ví dụ cho thấy metric phạt cả khác biệt mean lẫn khác biệt độ lệch chuẩn. Đây là minh họa toán học, không phải kết quả benchmark ảnh.

## 4. FID phụ thuộc feature extractor

Feature extractor quyết định những khác biệt nào giữa ảnh được xem là quan trọng. Hai implementation cùng mang tên FID nhưng dùng khác mạng, weights, layer hoặc preprocessing có thể cho kết quả khác nhau.

Các lựa chọn cần cố định:

- Kiến trúc feature extractor, ví dụ Inception-v3.
- Checkpoint pretrained và nguồn weights.
- Layer lấy activation, ví dụ pooled representation.
- Cách xử lý ảnh đầu vào: RGB, kích thước, interpolation và antialias.
- Dải giá trị pixel và quy tắc chuyển đổi từ tensor sang ảnh.
- Phiên bản thư viện và implementation FID.

### 4.1. Feature extractor có thiên lệch domain

Inception pretrained trên ImageNet học biểu diễn hữu ích cho nhiều ảnh tự nhiên. Nhưng domain khác có thể không được biểu diễn đầy đủ:

- Ảnh y tế: khác biệt nhỏ về cấu trúc có thể rất quan trọng.
- Ảnh vệ tinh: màu sắc, tỷ lệ và hình học có ý nghĩa riêng.
- Ảnh công nghiệp: lỗi bề mặt nhỏ có thể quan trọng hơn ngữ nghĩa vật thể.
- Ảnh nghệ thuật: texture và phong cách có thể không tương ứng với feature semantics của ImageNet.

Trong các domain này, FID chuẩn vẫn có thể được báo cáo để đối chiếu benchmark, nhưng nên bổ sung feature extractor/metric được xác nhận cho domain. Nếu thay extractor, phải đặt tên metric và protocol riêng; không so sánh trực tiếp con số với FID chuẩn dùng Inception khác.

### 4.2. Layer và kích thước feature

Layer sớm thường nhạy với cạnh, màu và texture; layer sâu thường mang thông tin ngữ nghĩa trừu tượng hơn. Đổi layer làm thay đổi chiều feature và hình học khoảng cách. Vì vậy, một FID dùng layer khác không còn cùng thang đo với protocol ban đầu.

## 5. Preprocessing ảnh ảnh hưởng kết quả

FID chỉ có thể so sánh công bằng khi ảnh thật và ảnh sinh được xử lý theo cùng quy trình.

### 5.1. Kích thước và interpolation

Inception-v3 thường nhận ảnh ở kích thước chuẩn của pipeline feature extractor. Cách resize (bilinear, bicubic, area), antialias và thứ tự resize/crop có thể làm thay đổi feature activations.

Không tự ý resize ảnh thật bằng một thư viện và ảnh sinh bằng thư viện khác. Cần dùng cùng transform, cùng tham số và cùng thứ tự thao tác.

### 5.2. Dải pixel

Generator thường xuất tensor trong [-1,1] qua tanh, trong khi image loader có thể trả [0,1] hoặc [0,255]. Cần chuyển đổi đúng theo contract của feature extractor.

Ví dụ:

\[
x_{[0,1]}=\frac{x_{[-1,1]}+1}{2}.
\]

Không được áp dụng chuyển đổi này hai lần hoặc để ảnh thật ở [0,1] còn ảnh sinh ở [-1,1].

### 5.3. Kênh màu và dữ liệu không phải RGB

Nếu dữ liệu grayscale, RGBA hoặc multispectral, cần định nghĩa chuyển đổi rõ ràng. Lặp grayscale thành ba kênh là một lựa chọn cho một số pipeline, nhưng không tự động phù hợp với mọi domain. Alpha channel thường cần được xử lý nhất quán trước khi trích feature.

### 5.4. Augmentation và crop

Không thêm random augmentation vào một phía khi tính FID. Nếu benchmark yêu cầu center crop hoặc resize cố định, áp dụng giống nhau cho real/fake. Mọi thay đổi preprocessing cần được ghi vào báo cáo.

## 6. Cỡ mẫu và finite-sample bias

FID được tính từ mean và covariance mẫu. Khi số ảnh hữu hạn, các thống kê này chỉ là ước lượng của thống kê quần thể. Do FID là hàm phi tuyến của mean và covariance, FID ước lượng có finite-sample bias.

Hệ quả:

- FID trên ít ảnh thường biến động mạnh.
- FID ước lượng có thể lệch khỏi giá trị quần thể ngay cả khi generator không thay đổi.
- Hai mô hình có FID gần nhau có thể đổi thứ hạng khi số mẫu hoặc seed thay đổi.
- Không nên so sánh FID tính từ số ảnh rất khác nhau mà không công bố và phân tích ảnh hưởng cỡ mẫu.

Trong nhiều thiết lập, finite-sample bias khiến FID bị ước lượng cao hơn giá trị giới hạn khi số mẫu tăng, nhưng độ lớn bias phụ thuộc phân phối và feature statistics; không nên dùng một hệ số hiệu chỉnh chung cho mọi dataset.

### 6.1. Covariance và số chiều feature

Với feature dimension \(d\), covariance mẫu có rank tối đa \(\min(d,n-1)\). Nếu số mẫu \(n\le d\), covariance không thể có full rank. Ngay cả khi \(n>d\), ước lượng vẫn có thể nhiễu nếu n chỉ lớn hơn d một chút.

Với Inception pooled features 2048 chiều, vài trăm mẫu là ít so với số chiều. Đây không phải ngưỡng cứng để cấm tính FID, nhưng covariance sẽ thiếu ổn định và độ bất định lớn. Nhiều benchmark dùng hàng chục nghìn ảnh; số mẫu cụ thể phải theo protocol của dataset và mục tiêu so sánh.

### 6.2. Số ảnh thật và ảnh sinh

Khi so sánh nhiều generator:

- Dùng cùng reference real set.
- Dùng cùng số lượng ảnh sinh cho mỗi generator.
- Dùng cùng cách lấy mẫu latent/condition và cùng preprocessing.
- Nếu có thể, lặp nhiều random seeds để thấy độ biến thiên của generator sampling.

Giữ số mẫu bằng nhau không loại bỏ finite-sample bias, nhưng giúp so sánh ít bị nhiễu bởi khác biệt sample count.

### 6.3. Vì sao không thể chỉ báo một con số?

FID là ước lượng từ tập mẫu. Một chênh lệch nhỏ giữa hai model có thể nằm trong độ dao động do lấy mẫu. Cần báo số lượng ảnh, seed, protocol và nếu có thể khoảng tin cậy hoặc phân phối kết quả qua nhiều lần chạy.

## 7. Reference set và nguy cơ đánh giá sai

Reference set nên phản ánh phân phối thật mà generator cần mô phỏng và phải được chọn trước khi đánh giá.

### 7.1. Train, validation và test

- Dùng train set làm reference có thể khiến đánh giá kém phản ánh khả năng generalize, đặc biệt nếu generator ghi nhớ mẫu train.
- Validation có thể dùng để chọn checkpoint/hyperparameters.
- Test held-out nên được giữ cho đánh giá cuối cùng nếu protocol yêu cầu báo cáo generalization.

Không chọn reference set sau khi đã xem kết quả để làm một mô hình trông tốt hơn.

### 7.2. Memorization

GAN có thể tạo ảnh rất gần ảnh train. FID không trực tiếp phát hiện ảnh sinh là bản sao hay gần bản sao của dữ liệu huấn luyện. Nên bổ sung nearest-neighbor analysis trong feature/pixel space và kiểm tra duplicate/memorization khi đây là rủi ro của tác vụ.

### 7.3. Conditional generation

Với conditional GAN, phân phối nhãn của ảnh sinh phải tương ứng với reference set. Nếu chỉ tính một FID tổng trên tập trộn, generator có thể tạo sai tỷ lệ lớp mà vẫn có metric khó diễn giải.

Có thể báo FID theo lớp hoặc theo điều kiện, cùng cách lấy mẫu cân bằng. Phải ghi class prior/condition distribution và không dùng nhãn test để chọn mẫu thuận lợi.

## 8. FID không đo mọi khía cạnh chất lượng sinh

FID hữu ích nhưng có các giới hạn quan trọng:

1. **Phụ thuộc feature extractor:** khác biệt mà extractor không biểu diễn có thể không ảnh hưởng nhiều đến FID.
2. **Gaussian approximation:** chỉ so sánh mean/covariance, không mô tả đầy đủ multimodality và higher-order structure.
3. **Không tách fidelity và coverage:** một con số không cho biết riêng chất lượng từng ảnh và mức độ bao phủ các mode của dữ liệu thật.
4. **Không đo semantic correctness tuyệt đối:** feature pretrained có thể không nhạy với lỗi quan trọng của domain.
5. **Nhạy với sample count và preprocessing:** protocol khác nhau làm con số không còn so sánh trực tiếp.
6. **Không phát hiện chắc chắn memorization:** cần kiểm tra trùng lặp riêng.

### 8.1. Mode collapse

Nếu generator chỉ tạo một phần nhỏ các kiểu ảnh, coverage của phân phối thật giảm. FID có thể phản ánh một phần sự sai khác qua covariance/mean, nhưng không cung cấp chẩn đoán đầy đủ về mode collapse.

Nên quan sát:

- Grid ảnh sinh với nhiều latent seeds.
- Feature diversity và nearest-neighbor similarities.
- Precision/recall hoặc density/coverage metrics.
- Phân phối class/condition khi có điều kiện.

Không kết luận generator đa dạng chỉ vì FID thấp.

## 9. KID: Kernel Inception Distance

Kernel Inception Distance (KID) cũng dùng feature vectors từ một extractor, nhưng so sánh hai phân phối bằng Maximum Mean Discrepancy (MMD) với kernel polynomial.

Một kernel thường dùng:

\[
k(x,y)=\left(\frac{x^\top y}{d}+1\right)^3,
\]

trong đó \(d\) là số chiều feature.

Với \(m\) feature thật và \(n\) feature sinh, unbiased MMD-squared estimator:

\[
\begin{aligned}
\operatorname{KID}={}&
\frac{1}{m(m-1)}\sum_{i\ne j}k(x_i,x_j)\\
&+\frac{1}{n(n-1)}\sum_{i\ne j}k(y_i,y_j)\\
&-\frac{2}{mn}\sum_{i,j}k(x_i,y_j).
\end{aligned}
\]

### 9.1. KID khác FID thế nào?

| Tiêu chí | FID | KID |
|---|---|---|
| So sánh | Gaussian approximation qua mean/covariance | MMD với kernel trên feature samples |
| Thống kê | Ước lượng mean/covariance | Ước lượng U-statistic từ pairwise kernels |
| Finite-sample | Có bias do plug-in estimator | Estimator MMD-squared dạng U-statistic là unbiased |
| Giá trị mẫu | Thường không âm về lý thuyết, sai số số học có thể tạo giá trị âm rất nhỏ | Ước lượng hữu hạn có thể âm dù MMD population không âm |
| Tính toán | Ma trận covariance và matrix square root | Pairwise kernel comparisons |

KID không xóa mọi vấn đề cỡ mẫu; estimator unbiased vẫn có variance và kết quả thay đổi theo sample size, subset sampling và feature extractor. Một số implementation báo KID nhân 1000 để dễ đọc; cần ghi rõ scale.

## 10. Precision/recall cho generative models

Precision và recall trong đánh giá sinh dữ liệu được thiết kế để tách hai khía cạnh:

- **Precision:** ảnh sinh có nằm gần manifold/region của dữ liệu thật hay không, phản ánh fidelity.
- **Recall:** generator có bao phủ được nhiều vùng của phân phối thật hay không, phản ánh coverage/diversity.

Các phương pháp thực tế xây dựng neighborhood/manifold trong feature space, vì vậy vẫn phụ thuộc feature extractor, số mẫu và hyperparameters. Chúng bổ sung thông tin cho FID thay vì tạo ra phép đo hoàn toàn độc lập.

### 10.1. Kết hợp metric

Một báo cáo GAN có thể gồm:

- FID: khoảng cách Gaussian feature distributions.
- KID: kernel-based distribution distance.
- Precision/recall hoặc density/coverage: fidelity và coverage.
- Human evaluation hoặc task-specific metric nếu domain yêu cầu.
- Nearest-neighbor analysis: kiểm tra memorization.

Không cần dùng mọi metric trong mọi bài toán. Chọn metric dựa trên failure modes cần phát hiện và mô tả protocol rõ ràng.

## 11. Thu thập feature vectors bằng PyTorch

Đoạn code dưới đây giả định dataloader trả ảnh tensor và feature extractor đã được cấu hình để xuất activation vector [B,D] ở đúng layer của protocol. Preprocessing phải được áp dụng nhất quán trước extractor.

~~~python
import torch


@torch.inference_mode()
def collect_features(dataloader, feature_extractor, device):
    feature_extractor.eval()
    batches = []

    for batch in dataloader:
        images = batch[0] if isinstance(batch, (tuple, list)) else batch
        images = images.to(device)
        features = feature_extractor(images)

        # Nếu wrapper trả nhiều output, chọn rõ activation cần đánh giá.
        if isinstance(features, (tuple, list)):
            features = features[0]
        features = features.flatten(start_dim=1)

        if features.ndim != 2:
            raise ValueError("feature extractor phải trả tensor [B, D]")
        if not torch.isfinite(features).all():
            raise ValueError("feature vectors chứa NaN hoặc Inf")

        batches.append(features.cpu())

    if not batches:
        raise ValueError("dataloader không có ảnh")
    return torch.cat(batches, dim=0).numpy()
~~~

Wrapper feature extractor cần xác định rõ weights, layer, RGB conversion, resize, interpolation, antialias và input range. Không thay bằng output logits phân loại nếu protocol yêu cầu pooled feature layer. Code trên chỉ thu thập vectors; nó không tự định nghĩa canonical Inception preprocessing.

## 12. NumPy/SciPy: tính FID từ feature vectors

Hàm sau nhận hai ma trận feature có shape [N,D], ước lượng mean/covariance và tính FID. Nó dùng float64 cho ổn định số học và kiểm tra phần ảo của matrix square root.

~~~python
import warnings
import numpy as np
from scipy.linalg import sqrtm


def calculate_fid(real_features, fake_features, eps=1e-6):
    real = np.asarray(real_features, dtype=np.float64)
    fake = np.asarray(fake_features, dtype=np.float64)

    if real.ndim != 2 or fake.ndim != 2:
        raise ValueError("features phải có shape [N, D]")
    if real.shape[1] < 1:
        raise ValueError("feature dimension phải >= 1")
    if real.shape[1] != fake.shape[1]:
        raise ValueError("real và fake phải cùng feature dimension")
    if real.shape[0] < 2 or fake.shape[0] < 2:
        raise ValueError("mỗi tập cần ít nhất hai samples")
    if eps <= 0:
        raise ValueError("eps phải lớn hơn 0")
    if not np.isfinite(real).all() or not np.isfinite(fake).all():
        raise ValueError("features chứa NaN hoặc Inf")

    n_real, dimension = real.shape
    n_fake = fake.shape[0]
    if min(n_real, n_fake) <= dimension:
        warnings.warn(
            "sample count không lớn hơn feature dimension; "
            "covariance sẽ thiếu rank và FID có thể không ổn định",
            RuntimeWarning,
        )

    mu_real = real.mean(axis=0)
    mu_fake = fake.mean(axis=0)
    sigma_real = np.atleast_2d(np.cov(real, rowvar=False))
    sigma_fake = np.atleast_2d(np.cov(fake, rowvar=False))

    # Giảm sai số bất đối xứng do phép tính floating point.
    sigma_real = 0.5 * (sigma_real + sigma_real.T)
    sigma_fake = 0.5 * (sigma_fake + sigma_fake.T)

    diff = mu_real - mu_fake
    covmean = sqrtm(sigma_real @ sigma_fake)

    if not np.isfinite(covmean).all():
        offset = np.eye(dimension, dtype=np.float64) * eps
        covmean = sqrtm(
            (sigma_real + offset) @ (sigma_fake + offset)
        )
    if not np.isfinite(covmean).all():
        raise ValueError("matrix square root không hữu hạn sau regularization")

    if np.iscomplexobj(covmean):
        max_imaginary = np.max(np.abs(covmean.imag))
        if max_imaginary > 1e-3:
            raise ValueError(
                "matrix square root có phần ảo đáng kể; "
                "hãy kiểm tra covariance và số mẫu"
            )
        covmean = covmean.real

    fid = (
        diff @ diff
        + np.trace(sigma_real)
        + np.trace(sigma_fake)
        - 2.0 * np.trace(covmean)
    )

    # Chỉ clamp số âm rất nhỏ do sai số floating point.
    if fid < -1e-6:
        raise ValueError("FID âm đáng kể; cần kiểm tra tính ổn định số")
    return float(max(fid, 0.0))
~~~

Đây là công thức FID dạng plug-in minh họa. Muốn tái lập một benchmark cụ thể, phải dùng đúng implementation và preprocessing mà benchmark quy định; hai đoạn code feature extraction và FID tổng quát ở đây không tự bảo đảm trùng với mọi thư viện FID phổ biến.

### 12.1. Sử dụng

~~~python
# real_features và fake_features được thu thập bằng cùng feature extractor.
fid_value = calculate_fid(real_features, fake_features)
print("FID:", fid_value)
~~~

Không dùng cùng một tập ảnh sinh để thay cho real reference. Hai ma trận phải đến từ hai nguồn tương ứng: ảnh thật của reference split và ảnh do generator tạo ra.

## 13. Ước lượng KID từ feature vectors

Ví dụ sau tính unbiased polynomial-kernel MMD-squared estimator. Ma trận pairwise có chi phí bộ nhớ bậc hai theo số mẫu, vì vậy thực tế thường tính theo subsets hoặc blocks.

~~~python
import numpy as np


def polynomial_kernel(x, y):
    dimension = x.shape[1]
    return (x @ y.T / dimension + 1.0) ** 3


def calculate_kid(real_features, fake_features):
    real = np.asarray(real_features, dtype=np.float64)
    fake = np.asarray(fake_features, dtype=np.float64)

    if real.ndim != 2 or fake.ndim != 2:
        raise ValueError("features phải có shape [N, D]")
    if real.shape[1] < 1:
        raise ValueError("feature dimension phải >= 1")
    if real.shape[1] != fake.shape[1]:
        raise ValueError("feature dimensions không khớp")
    m, n = real.shape[0], fake.shape[0]
    if m < 2 or n < 2:
        raise ValueError("KID cần ít nhất hai samples mỗi tập")
    if not np.isfinite(real).all() or not np.isfinite(fake).all():
        raise ValueError("features chứa NaN hoặc Inf")

    k_rr = polynomial_kernel(real, real)
    k_ff = polynomial_kernel(fake, fake)
    k_rf = polynomial_kernel(real, fake)

    # U-statistic: bỏ đường chéo self-kernel ở hai tập cùng loại.
    np.fill_diagonal(k_rr, 0.0)
    np.fill_diagonal(k_ff, 0.0)

    term_real = k_rr.sum() / (m * (m - 1))
    term_fake = k_ff.sum() / (n * (n - 1))
    term_cross = 2.0 * k_rf.mean()
    return float(term_real + term_fake - term_cross)
~~~

KID ước lượng có thể âm do variance hữu hạn; không tự động clamp về 0. Khi so sánh nhiều model, dùng cùng feature extractor, cùng kernel, cùng subset policy và báo scale của metric.

## 14. Khoảng tin cậy và độ ổn định

Một giá trị FID đơn lẻ không thể hiện độ bất định do chọn mẫu. Có thể đánh giá độ ổn định bằng:

1. Sinh nhiều tập ảnh với các random seeds độc lập.
2. Bootstrap real/fake feature vectors để ước lượng phân phối FID.
3. Tính khoảng tin cậy cho chênh lệch FID giữa hai generator trên các resamples tương ứng.
4. Báo median/mean và độ phân tán giữa các lần chạy, tùy protocol.

Bootstrap không loại bỏ mọi bias của FID và không thay thế test set độc lập. Nó cung cấp thêm thông tin về sampling variability trong dữ liệu đã thu.

### 14.1. So sánh paired

Khi so sánh hai generator trên cùng reference set, nên dùng cùng các resampled reference indices trong từng bootstrap replicate để giảm nhiễu từ việc chọn real images khác nhau. Fake samples có thể bootstrap riêng theo từng generator. Cần công bố cách bootstrap và số replicates.

### 14.2. Sample-count curve

Có thể tính FID tại nhiều cỡ mẫu tăng dần, ví dụ vài nghìn, 10 nghìn và số mẫu lớn nhất có thể, để quan sát độ ổn định. Các điểm trên đường cong dùng để chẩn đoán sensitivity, không được trình bày như các benchmark độc lập nếu cùng lấy từ một pool mẫu.

## 15. Cách đọc và báo cáo FID

Khi đọc bảng kết quả:

- So sánh trực tiếp chỉ khi feature extractor, preprocessing, reference set protocol và sample count tương thích.
- Chênh lệch nhỏ cần xem cùng variance/CI và số seeds.
- FID thấp hơn không tự động có nghĩa ảnh sắc nét hơn, đa dạng hơn hoặc đúng điều kiện hơn.
- Nếu conditional, xem metric theo class/condition và class prior.
- Nếu domain khác ImageNet, bổ sung đánh giá domain-specific.

### 15.1. Bảng báo cáo gợi ý

| Thành phần | Thông tin cần ghi |
|---|---|
| Feature extractor | Kiến trúc, checkpoint, layer và chiều feature |
| Preprocessing | RGB, resize, interpolation, antialias, pixel range |
| Real reference | Dataset split, số ảnh, lọc dữ liệu |
| Generated | Số ảnh, latent/condition sampling, random seeds |
| FID implementation | Tên thư viện, version, cấu hình |
| Bất định | Số lần chạy, bootstrap/CI nếu có |
| Metric bổ sung | KID, precision/recall, nearest-neighbor, human/task metric |

### 15.2. Ví dụ diễn giải đúng

Giả sử Model A có FID 12,4 và Model B có FID 12,1 trong cùng một protocol. Có thể nói B có FID thấp hơn trong lần đánh giá đó. Chưa thể kết luận B chắc chắn tốt hơn nếu chênh lệch nhỏ hơn độ dao động giữa seeds hoặc bootstrap. Cần xem số mẫu, khoảng tin cậy, chất lượng ảnh, coverage và các lỗi theo domain.

## 16. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng khác Inception weights | Feature space khác, FID không cùng thang đo | Cố định checkpoint/extractor |
| Lấy nhầm logits thay pooled features | Đổi representation và chiều feature | Chọn đúng layer theo protocol |
| Resize real/fake khác nhau | Metric phản ánh preprocessing mismatch | Dùng cùng transform |
| Real ở [0,1], fake ở [-1,1] | Feature distributions lệch giả tạo | Chuẩn hóa cùng pixel range |
| Số mẫu quá ít | Mean/covariance nhiễu, bias lớn | Tăng sample count, báo độ bất định |
| Covariance rank-deficient | Matrix square root kém ổn định | Tăng mẫu và kiểm tra số chiều |
| So sánh các FID từ implementation khác nhau | Kết luận không công bằng | Ghi version và dùng cùng implementation |
| Dùng train set làm reference mà bỏ qua memorization | Có thể đánh giá quá lạc quan khả năng generalize | Dùng held-out reference và nearest-neighbor checks |
| Chỉ báo một FID | Bỏ qua coverage, diversity và lỗi ngữ nghĩa | Bổ sung KID, precision/recall hoặc metric task-specific |
| Clamp mọi FID âm về 0 | Che giấu lỗi số học | Chỉ clamp sai số âm rất nhỏ; kiểm tra giá trị âm đáng kể |
| Dùng conditional labels không cân bằng | Metric tổng che khuất lỗi theo lớp | Báo per-class/condition và class prior |
| Chọn sample count khác nhau cho mỗi model | Thêm sai lệch so sánh | Giữ sample count bằng nhau |

## 17. Bài tập tự kiểm tra

### Bài 1 — Diễn giải FID

Một nhóm báo FID của GAN trên ảnh sinh và ảnh thật.

1. FID được tính trong pixel space hay feature space?
2. Hai thống kê nào của feature distribution được ước lượng?
3. Vì sao không thể coi FID là phép đo chất lượng ảnh tuyệt đối?

### Bài 2 — Tính FID một chiều

Hai Gaussian feature distributions:

\[
P_r=\mathcal N(0,1),\qquad P_g=\mathcal N(2,9).
\]

1. Tính thành phần mean.
2. Tính thành phần covariance trong trường hợp một chiều.
3. Tính FID.

### Bài 3 — Feature extractor

Bạn đánh giá GAN tạo ảnh X-quang bằng Inception pretrained trên ImageNet.

1. Nêu một giới hạn domain của feature extractor này.
2. Nếu thay bằng extractor pretrained trên ảnh y tế, metric mới có được so trực tiếp với FID chuẩn không?
3. Cần ghi những thông tin nào để tái lập?

### Bài 4 — Cỡ mẫu

Feature dimension là 2048 nhưng mỗi tập chỉ có 500 ảnh.

1. Covariance mẫu có thể full rank không?
2. Điều gì có thể xảy ra với FID?
3. Đề xuất cách cải thiện protocol.

### Bài 5 — Preprocessing

Ảnh thật được đưa vào extractor ở dải [0,1], ảnh sinh ở dải [-1,1].

1. Vì sao so sánh này không hợp lệ?
2. Nêu công thức chuyển từ [-1,1] sang [0,1].
3. Ngoài pixel range, nêu ba preprocessing settings phải giống nhau.

### Bài 6 — Giới hạn Gaussian approximation

Hai feature distributions có cùng mean và covariance nhưng khác số mode.

1. FID Gaussian có nhất thiết phân biệt được chúng không?
2. Điều này phản ánh giới hạn nào của metric?
3. Nêu một cách đánh giá bổ sung coverage.

### Bài 7 — KID và FID

1. KID dùng ý tưởng kernel nào?
2. Vì sao unbiased KID estimate có thể âm?
3. KID có loại bỏ hoàn toàn ảnh hưởng của feature extractor và sample count không?

### Bài 8 — Thiết kế benchmark

Bạn cần so sánh ba GAN trên cùng dataset.

1. Những thành phần nào phải giữ cố định?
2. Nên chọn reference set từ split nào và vì sao?
3. Cần báo cáo số ảnh sinh, implementation và uncertainty ra sao?
4. Nêu ít nhất hai metric hoặc kiểm tra bổ sung FID.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** FID được tính trong feature space. Hai thống kê là mean và covariance. Nó phụ thuộc feature extractor, Gaussian approximation và sample count nên không đo mọi khía cạnh chất lượng.

**Bài 2.** Mean term là \((0-2)^2=4\). Covariance term trong một chiều là \((\sqrt1-\sqrt9)^2=(1-3)^2=4\). FID bằng 8.

**Bài 3.** ImageNet features có thể không nhạy với cấu trúc bệnh lý quan trọng trong X-quang. Metric dùng extractor y tế là một feature-distance metric khác, không so trực tiếp với FID chuẩn. Ghi checkpoint, layer, preprocessing, dataset split, sample count và implementation.

**Bài 4.** Rank covariance tối đa là \(n-1=499\), nhỏ hơn 2048 nên không full rank. FID có thể biến động và matrix square root kém ổn định. Tăng sample count, giữ cùng số mẫu giữa models, báo uncertainty và cân nhắc KID/subset analysis.

**Bài 5.** Extractor nhận hai phân phối pixel khác scale, nên chênh lệch feature có thể do preprocessing. Công thức: \(x_{[0,1]}=(x_{[-1,1]}+1)/2\). Các settings khác: RGB conversion, resize/interpolation, antialias, crop và feature layer.

**Bài 6.** Không nhất thiết; nếu mean/covariance giống nhau, Gaussian approximation cho FID bằng 0 dù phân phối thật khác mode. Đây là giới hạn bậc hai/Gaussian. Có thể bổ sung recall, density/coverage hoặc phân tích feature neighborhoods.

**Bài 7.** KID dùng polynomial kernel và MMD-squared U-statistic. U-statistic không bị bias theo kỳ vọng nhưng có variance hữu hạn, nên estimate có thể âm. KID vẫn phụ thuộc feature extractor, sample count và subset policy.

**Bài 8.** Giữ extractor, preprocessing, real reference split, sample count, generation conditions, seeds và implementation. Dùng held-out validation/test reference theo protocol; test nên giữ cho báo cáo cuối. Báo số ảnh, version, uncertainty/seed variation. Bổ sung KID, precision/recall, nearest-neighbor hoặc human/task-specific evaluation.

</details>

## 18. Checklist trước khi báo cáo FID

- [ ] Feature extractor, pretrained weights và activation layer được ghi rõ.
- [ ] Real và generated images dùng cùng RGB conversion, resize, interpolation và pixel range.
- [ ] Reference set được chọn trước và thuộc split phù hợp với mục tiêu generalization.
- [ ] Số ảnh thật và ảnh sinh được ghi rõ và giữ bằng nhau giữa các model so sánh.
- [ ] Feature vectors hữu hạn, cùng dimension và covariance được kiểm tra.
- [ ] Sample count đủ lớn so với feature dimension; nếu không, đã nêu giới hạn.
- [ ] Implementation/version và mọi epsilon/numerical handling được công bố.
- [ ] Có nhiều seeds hoặc khoảng bất định khi chênh lệch FID nhỏ.
- [ ] Conditional generation được phân tích theo class/condition khi cần.
- [ ] Không dùng FID đơn độc để kết luận diversity, memorization hoặc semantic correctness.
- [ ] Đã cân nhắc KID, precision/recall, nearest-neighbor hoặc metric chuyên domain.
- [ ] Bảng kết quả chỉ so sánh các runs dùng cùng protocol.

**Kết luận:** FID là khoảng cách Fréchet giữa hai Gaussian được khớp trên feature vectors của ảnh thật và ảnh sinh. Nó hữu ích để so sánh phân phối ảnh trong một protocol cố định, nhưng phụ thuộc feature extractor, preprocessing và cỡ mẫu; covariance ước lượng kém có thể làm metric dao động hoặc mất ổn định. Cần công bố đầy đủ pipeline, dùng số mẫu tương đương, đánh giá độ bất định và kết hợp metric về coverage/fidelity để có kết luận đáng tin cậy hơn.
