# Lựa chọn augmentation và tính bất biến cần học

> **Học phần:** **AI_DEEP_LEARNING** — chương **Học tự giám sát**. Trong học tự giám sát (self-supervised learning, SSL), mô hình tạo tín hiệu học từ chính dữ liệu chưa gán nhãn. Augmentation tạo ra các view khác nhau của cùng một mẫu để mô hình học biểu diễn ổn định trước những biến đổi được xem là không làm thay đổi ý nghĩa cần giữ. Chọn augmentation vì vậy là một quyết định về ngữ nghĩa của bài toán: mô hình nên bỏ qua yếu tố nào, giữ lại yếu tố nào và phải phản ứng ra sao khi dữ liệu biến đổi. Bài học trình bày tính bất biến và tính tương đương biến đổi, cách chọn augmentation cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, cách ghép view cho các mục tiêu SSL, cùng quy trình đánh giá để tránh học mất thông tin quan trọng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích augmentation trong SSL và vai trò của hai hoặc nhiều view từ cùng một mẫu.
2. Phân biệt tính bất biến (invariance) với tính tương đương biến đổi (equivariance).
3. Xác định yếu tố nhiễu cần bỏ qua và thông tin ngữ nghĩa phải giữ lại theo từng tác vụ.
4. Phân biệt augmentation hợp lệ với phép biến đổi làm thay đổi nhãn hoặc mục tiêu học.
5. Chọn và điều chỉnh augmentation cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị.
6. Giải thích false negatives, representation collapse và các rủi ro khi học tương phản.
7. Thiết kế hai view dương tính mà vẫn giữ đủ thông tin của mẫu gốc.
8. Cài đặt một số phép biến đổi cơ bản bằng PyTorch, torchvision và torchaudio.
9. Đánh giá chất lượng representation bằng linear probe, fine-tuning, retrieval và kiểm tra robustness.
10. Thực hiện ablation để xác định augmentation nào thực sự cải thiện tác vụ downstream.
11. Ghi version, xác suất, cường độ và seed để tái lập pipeline augmentation.
12. Nhận diện các lỗi như augmentation quá mạnh, shortcut learning, leakage và invariance không phù hợp.

## 2. Augmentation trong học tự giám sát

### 2.1. Từ một mẫu tạo nhiều view

Cho mẫu dữ liệu gốc \(x\), một augmentation là phép biến đổi ngẫu nhiên \(T\) được lấy từ một chính sách hoặc phân phối biến đổi \(\mathcal A\):

\[
T\sim\mathcal A,\qquad \tilde x=T(x).
\]

Trong SSL, thường tạo hai view độc lập có điều kiện trên cùng mẫu:

\[
\tilde x_1=T_1(x),\qquad
\tilde x_2=T_2(x),\qquad T_1,T_2\sim\mathcal A.
\]

Mô hình mã hóa mỗi view thành representation:

\[
z_1=f_\theta(\tilde x_1),\qquad
z_2=f_\theta(\tilde x_2).
\]

Mục tiêu học phụ thuộc phương pháp. Với contrastive learning, hai view từ cùng mẫu thường là positive pair; các view từ mẫu khác có thể được dùng làm negative. Với non-contrastive learning, mô hình có thể kéo hai view về gần nhau và dùng stop-gradient, predictor, variance/covariance regularization hoặc cơ chế khác để tránh collapse. Với masked prediction, mô hình dự đoán phần bị che từ ngữ cảnh còn lại.

Điểm chung là augmentation tạo ra một quan hệ giám sát tự động giữa các view. Nếu quan hệ này không đúng với tác vụ, mô hình có thể học một representation đẹp theo objective nhưng kém hữu ích khi triển khai.

### 2.2. Augmentation không chỉ là làm dữ liệu đa dạng

Một phép biến đổi có thể:
- mô phỏng điều kiện thu nhận khác nhau;
- loại bỏ yếu tố không liên quan đến nhãn;
- buộc model dựa vào cấu trúc ổn định hơn;
- tạo positive pairs cho contrastive learning;
- tạo vùng thiếu để học dự đoán hoặc khôi phục.

Tuy nhiên, biến đổi quá mạnh có thể xóa mất tín hiệu cần học. Ví dụ crop ảnh có thể bỏ vật thể chính; time masking có thể che mất từ khóa trong tiếng nói; time-series scaling có thể xóa mức biên độ vốn mang ý nghĩa tải.

Vì vậy, không có danh sách augmentation tốt cho mọi dataset. Mỗi phép biến đổi cần được đánh giá dựa trên mục tiêu downstream.

### 2.3. Nuisance factors và task-relevant information

Nuisance factor là yếu tố làm thay đổi dữ liệu quan sát nhưng không nên làm thay đổi quyết định cần học trong một tác vụ cụ thể.

Ví dụ trong phân loại ảnh chó/mèo:
- ánh sáng hoặc cân bằng trắng có thể là nuisance;
- hình dạng và cấu trúc cơ thể là thông tin quan trọng;
- việc lật ngang thường vẫn giữ nhãn chó/mèo.

Trong phân loại ảnh chữ số:
- vị trí hoặc độ nghiêng nhỏ có thể là nuisance;
- lật ngang chữ số có thể làm thay đổi ý nghĩa hoặc tạo hình không hợp lệ.

Một yếu tố không phải nuisance trong mọi tác vụ. Biên độ có thể không quan trọng trong phân loại loại âm thanh, nhưng lại là tín hiệu chính khi phát hiện mức âm thanh vượt ngưỡng. Pitch có thể là nuisance trong nhận dạng nội dung câu nói, nhưng lại mang thông tin quan trọng trong phân loại cao độ hoặc một số tác vụ speaker analysis.

### 2.4. Nguyên tắc chọn augmentation

Trước khi thêm một phép biến đổi, hãy trả lời:

1. **Tác vụ cần dự đoán điều gì?** Nhãn hoặc thông tin nào phải được giữ?
2. **Biến đổi mô phỏng điều kiện nào?** Thiết bị, góc nhìn, nhiễu, tốc độ, thiếu dữ liệu hay thay đổi cấu trúc?
3. **Biến đổi có giữ ngữ nghĩa không?** Sau biến đổi, con người có còn gán cùng nhãn hoặc cùng mục tiêu không?
4. **Thông tin nào bị mất?** Có làm mất từ phủ định, vị trí, thứ tự thời gian, quan hệ cạnh hoặc mức biên độ không?
5. **Mức biến đổi có thực tế không?** Cường độ có nằm trong miền dữ liệu triển khai?
6. **Có cần biến đổi nhãn đi kèm không?** Với bài toán dự đoán vị trí hoặc chuỗi, output có thể phải được biến đổi tương ứng.
7. **Đo bằng cách nào?** Dùng downstream metric, robustness test và ablation để xác nhận.

## 3. Invariance và equivariance

### 3.1. Tính bất biến (invariance)

Một representation bất biến trước phép biến đổi \(T\) nếu:

\[
f(Tx)\approx f(x).
\]

Ý nghĩa: thay đổi đầu vào theo một yếu tố được xem là không quan trọng nhưng representation vẫn gần như giữ nguyên.

Ví dụ:
- ảnh cùng một vật thể chụp dưới ánh sáng khác nhau;
- câu nói cùng nội dung được thu bằng hai microphone;
- tín hiệu cảm biến có nhiễu nhỏ nhưng trạng thái cần phân loại không đổi.

Invariance hữu ích khi biến đổi không làm thay đổi thông tin cần dự đoán. Nhưng bất biến quá mức có thể xóa thông tin phân biệt các lớp hoặc điều kiện vận hành.

### 3.2. Tính tương đương biến đổi (equivariance)

Một representation hoặc output equivariant khi biến đổi đầu vào dẫn đến biến đổi output theo một quy luật tương ứng:

\[
f(Tx)\approx \rho(T)f(x),
\]

trong đó \(\rho(T)\) mô tả cách output phải thay đổi.

Ví dụ:
- khi ảnh được dịch sang phải, heatmap vị trí vật thể cũng cần dịch sang phải;
- khi đảo thứ tự các node trong một đồ thị, output node-level phải được hoán vị tương ứng;
- khi kéo giãn trục thời gian, timestamp hoặc alignment output cần được cập nhật theo phép biến đổi.

Với phân loại ảnh, output class thường mong muốn bất biến trước crop/flip hợp lệ. Với segmentation, mask cần biến đổi cùng ảnh; yêu cầu phù hợp hơn là equivariance theo không gian.

### 3.3. Bất biến không phải lúc nào cũng tốt

Nếu tác vụ cần phân biệt trái/phải, orientation hoặc thứ tự thời gian, học bất biến trước các yếu tố đó sẽ gây hại.

Ví dụ:
- phân loại ảnh biển báo: lật ngang có thể làm thay đổi ý nghĩa;
- nhận dạng cử chỉ: đảo thời gian có thể biến một hành động thành hành động khác;
- dự báo chuỗi: dịch chuyển dữ liệu tương lai vào quá khứ làm vi phạm nhân quả;
- đồ thị giao thông có hướng: đảo chiều cạnh có thể đổi quan hệ nguồn–đích.

Mục tiêu không phải làm representation bất biến trước mọi biến đổi. Mục tiêu là học đúng những bất biến phù hợp với ngữ nghĩa và cách sử dụng model.

### 3.4. Phép biến đổi giữ nhãn và phép biến đổi cần cập nhật nhãn

Có hai tình huống:

- **Label-preserving:** nhãn không đổi sau biến đổi. Ví dụ thay đổi độ sáng vừa phải trong phân loại ảnh.
- **Label-transforming:** nhãn/output phải được biến đổi cùng input. Ví dụ dịch ảnh trong object localization thì bounding box cũng phải dịch.

Một phép biến đổi có thể hợp lệ ở một tác vụ nhưng không hợp lệ ở tác vụ khác. Hãy xác định rõ phép biến đổi thuộc loại nào trước khi đưa vào pipeline.

## 4. Augmentation và các họ mục tiêu SSL

### 4.1. Contrastive learning

Contrastive learning kéo representation của hai view cùng mẫu lại gần và đẩy các mẫu được coi là khác ra xa. Một dạng InfoNCE:

\[
\mathcal L_i=
-\log
\frac{\exp(\operatorname{sim}(z_i,z_i^+)/\tau)}
{\sum_{a\ne i}\exp(\operatorname{sim}(z_i,z_a)/\tau)}.
\]

Trong đó:
- \(z_i\): representation của một view;
- \(z_i^+\): representation của view dương tính cùng mẫu;
- \(\operatorname{sim}\): thường là cosine similarity;
- \(\tau\): temperature;
- mẫu ở mẫu số có thể gồm positive và negative theo thiết kế.

Augmentation quyết định positive pair có khác biệt đủ để học hay đã khác ngữ nghĩa. Nếu hai crop không còn cùng đối tượng, positive pair có thể tạo tín hiệu sai.

### 4.2. False negatives

False negative xảy ra khi hai mẫu bị coi là negative dù thực tế có cùng ngữ nghĩa hoặc cùng lớp liên quan. Ví dụ hai ảnh cùng loài chim nhưng đến từ hai file khác nhau có thể bị đẩy xa trong contrastive objective.

Rủi ro này tăng khi:
- batch chứa nhiều mẫu cùng lớp;
- dữ liệu có nhiều bản ghi gần trùng;
- nhãn ngữ nghĩa có cấu trúc phân cấp;
- negative mining chọn mẫu quá giống positive.

Có thể giảm bằng multi-positive learning, debiased contrastive objective, metadata/group-aware sampling hoặc mục tiêu non-contrastive phù hợp.

### 4.3. Non-contrastive learning

Một số phương pháp không dùng negative pairs trực tiếp. Ví dụ:
- BYOL dùng online network, target network và stop-gradient;
- SimSiam dùng predictor và stop-gradient;
- VICReg kiểm soát variance và covariance của representation;
- Barlow Twins giảm redundancy giữa các chiều representation.

Các cơ chế này khác nhau, nhưng đều phải tránh nghiệm suy biến khi mọi mẫu có representation giống nhau. Augmentation vẫn đóng vai trò tạo hai view mà model cần liên kết.

### 4.4. Masked prediction và reconstruction

Masked prediction che một phần input rồi yêu cầu model dự đoán token, patch hoặc đoạn bị che. Ví dụ:
- masked language modeling che token;
- masked image modeling che patch;
- dự đoán vùng thời gian bị che trong chuỗi cảm biến.

Masking không nhất thiết tạo một positive pair theo cách contrastive. Nó tạo một bài toán dự đoán tự giám sát từ phần ngữ cảnh còn lại. Cần chọn tỷ lệ mask sao cho bài toán đủ khó nhưng không mất hết ngữ cảnh.

### 4.5. Augmentation phải khớp objective

| Objective | Vai trò của augmentation | Rủi ro chính |
| --- | --- | --- |
| Contrastive | Tạo positive views và định nghĩa bất biến | Positive pair khác ngữ nghĩa, false negatives |
| Non-contrastive | Tạo hai view để consistency objective học representation | Collapse hoặc view quá dễ/khó |
| Masked prediction | Tạo vùng thiếu để model dự đoán | Mask quá ít hoặc che hết tín hiệu cần thiết |
| Clustering/self-labeling | Tạo view ổn định để gán pseudo-target | Pseudo-label sai bị củng cố |
| Cross-modal alignment | Tạo view mà quan hệ giữa các modality vẫn đúng | Phá đồng bộ hoặc lệch alignment |

## 5. Các nhóm augmentation tổng quát

### 5.1. Biến đổi hình học

Ví dụ:
- crop và resize;
- translate;
- rotate;
- flip;
- affine/perspective transform.

Chúng thay đổi vị trí, góc nhìn hoặc tỷ lệ. Cần kiểm tra xem tác vụ có phụ thuộc orientation, vị trí tuyệt đối hoặc hình dạng chính xác không.

### 5.2. Biến đổi cường độ và màu sắc

Ví dụ:
- brightness/contrast;
- saturation/hue;
- grayscale;
- blur;
- noise;
- histogram changes.

Chúng mô phỏng điều kiện chiếu sáng, camera và chất lượng ảnh. Mức quá mạnh có thể biến đổi màu hoặc texture vốn là dấu hiệu phân lớp.

### 5.3. Nhiễu và biến đổi tín hiệu

Ví dụ:
- additive noise;
- gain;
- filtering;
- reverberation;
- time shift;
- time/frequency masking.

Chúng có thể làm representation robust với thiết bị hoặc môi trường. Phải bảo đảm tín hiệu mục tiêu còn tồn tại sau biến đổi.

### 5.4. Masking, dropout và erasing

Che một phần input hoặc feature:
- random erasing trên ảnh;
- time/frequency masking trên spectrogram;
- token masking trên văn bản;
- feature masking trên chuỗi;
- node/edge masking trên đồ thị.

Masking khuyến khích model khai thác ngữ cảnh, nhưng có thể làm mất phần duy nhất chứa nhãn.

### 5.5. Mixup và interpolation

Mixup tạo mẫu mới bằng cách trộn hai mẫu:

\[
\tilde x=\lambda x_i+(1-\lambda)x_j.
\]

Với supervised learning, nhãn thường được trộn cùng trọng số. Trong SSL, cách sử dụng mixup phụ thuộc objective và cách diễn giải representation. Không nên mặc định mọi phép trộn hai mẫu đều tạo positive view hợp lệ của cùng một instance.

### 5.6. Composition và xác suất

Một pipeline thường ghép nhiều phép biến đổi:

\[
T=T_k\circ T_{k-1}\circ\cdots\circ T_1.
\]

Cần xác định:
- xác suất áp dụng từng phép;
- thứ tự;
- cường độ;
- giới hạn hợp lệ;
- phép biến đổi nào được chọn độc lập cho mỗi view.

Nếu tất cả phép biến đổi luôn xuất hiện cùng lúc, khó biết phép nào gây cải thiện hoặc gây hại. Bắt đầu với một tập nhỏ, sau đó thêm dần và đo ablation.

## 6. Augmentation cho ảnh

### 6.1. Random resized crop

Crop một vùng rồi resize về kích thước chuẩn. Điều này giúp model không phụ thuộc vị trí chính xác và học đặc trưng cục bộ.

Rủi ro:
- crop bỏ toàn bộ vật thể;
- vật thể nhỏ bị loại;
- tỷ lệ crop quá cực đoan làm thay đổi ngữ nghĩa;
- ảnh có nhiều đối tượng nhưng crop chỉ còn một phần không đại diện.

Với phân loại ảnh tự nhiên, random resized crop thường hữu ích. Với ảnh y tế hoặc ảnh vệ tinh, vùng nhỏ có thể chứa toàn bộ tín hiệu bệnh lý/đối tượng; cần crop policy dựa trên domain.

### 6.2. Horizontal và vertical flip

Horizontal flip thường giữ nhãn cho nhiều tác vụ phân loại tự nhiên, nhưng không phải luôn luôn:
- chữ và ký hiệu có thể bị đảo;
- trái/phải có thể là nhãn;
- ảnh y tế có thể chứa thông tin laterality;
- vật thể bất đối xứng có thể có ý nghĩa định hướng.

Vertical flip thường ít hợp lệ hơn với ảnh cảnh tự nhiên, vì trọng lực và hướng trên/dưới mang thông tin. Chỉ bật khi domain cho phép.

### 6.3. Rotation và translation

Rotation nhỏ mô phỏng góc chụp khác nhau. Translation thay đổi vị trí đối tượng. Cường độ phải phù hợp dữ liệu thực tế; xoay ảnh chữ hoặc ảnh y tế quá lớn có thể tạo mẫu không hợp lệ.

Với localization/segmentation, phải biến đổi bounding boxes hoặc masks cùng input. Nếu chỉ biến đổi ảnh mà giữ nhãn pixel ở vị trí cũ, training target sẽ sai.

### 6.4. Color jitter và grayscale

Color jitter thay đổi brightness, contrast, saturation và hue. Nó có thể giảm phụ thuộc vào điều kiện ánh sáng hoặc camera.

Grayscale loại thông tin màu. Chỉ nên dùng nếu màu không phải tín hiệu quyết định. Với phân loại bệnh qua màu sắc mô, nhận diện đèn tín hiệu hoặc phân loại vật liệu, grayscale có thể xóa đặc trưng quan trọng.

### 6.5. Gaussian blur và noise

Blur mô phỏng mất nét hoặc độ phân giải thấp. Noise mô phỏng cảm biến. Mức quá mạnh có thể xóa cạnh và texture cần cho phân lớp.

Có thể chọn xác suất blur thấp hơn hoặc dùng sigma theo khoảng hẹp để mô phỏng điều kiện camera mục tiêu.

### 6.6. Random erasing và cutout

Che một vùng hình chữ nhật. Model phải dựa vào ngữ cảnh và phần còn lại của đối tượng.

Nếu vùng che thường lớn hơn vật thể chính hoặc che mất vùng phân biệt duy nhất, augmentation trở thành label noise. Kích thước và vị trí vùng che cần được kiểm tra trực quan.

### 6.7. Bảng chọn augmentation cho ảnh

| Phép biến đổi | Có thể học bất biến với | Rủi ro/ngữ cảnh cần tránh |
| --- | --- | --- |
| Random crop/resize | Vị trí và framing nhỏ | Đối tượng nhỏ, nhãn phụ thuộc vị trí |
| Horizontal flip | Hướng trái/phải trong tác vụ không nhạy hướng | Chữ, laterality, biển báo |
| Rotation nhỏ | Góc chụp | Orientation là nhãn |
| Color jitter | Ánh sáng/camera | Màu là tín hiệu chính |
| Grayscale | Màu sắc không quan trọng | Tác vụ phụ thuộc màu |
| Blur | Độ nét và chất lượng camera | Texture/cạnh nhỏ quan trọng |
| Gaussian noise | Noise cảm biến | Tín hiệu yếu hoặc ảnh low-SNR |
| Random erasing | Thiếu một vùng cục bộ | Vật thể nhỏ, vùng che xóa nhãn |

### 6.8. Hai view cho ảnh bằng torchvision

Ví dụ sau tạo hai view ngẫu nhiên từ cùng một ảnh. Cấu hình chỉ là điểm bắt đầu cho một tác vụ phân loại ảnh tự nhiên; cần điều chỉnh theo domain.

~~~python
from torchvision import transforms


def make_image_augmentation(size=224):
    return transforms.Compose([
        transforms.RandomResizedCrop(
            size=size,
            scale=(0.2, 1.0),
        ),
        transforms.RandomHorizontalFlip(p=0.5),
        transforms.RandomApply(
            [
                transforms.ColorJitter(
                    brightness=0.4,
                    contrast=0.4,
                    saturation=0.4,
                    hue=0.1,
                )
            ],
            p=0.8,
        ),
        transforms.RandomGrayscale(p=0.2),
        transforms.RandomApply(
            [
                transforms.GaussianBlur(
                    kernel_size=23,
                    sigma=(0.1, 2.0),
                )
            ],
            p=0.5,
        ),
        transforms.ToTensor(),
    ])


augmentation = make_image_augmentation()

# image là ảnh PIL.
view_1 = augmentation(image)
view_2 = augmentation(image)

assert view_1.shape == view_2.shape
~~~

Hai lần gọi augmentation lấy hai biến đổi ngẫu nhiên khác nhau. Nếu cần normalization theo mean/std, thêm bước đó theo thống kê và preprocessing của model. Khi hiển thị view, chuyển tensor về range phù hợp và kiểm tra crop có còn giữ đối tượng chính không.

## 7. Augmentation cho âm thanh

### 7.1. Waveform và spectrogram là hai miền khác nhau

Waveform là tín hiệu biên độ theo thời gian. Spectrogram/log-mel biểu diễn năng lượng theo thời gian–tần số. Một augmentation có thể áp dụng:
- trước feature extraction trên waveform;
- sau feature extraction trên spectrogram.

Không phải phép biến đổi trên spectrogram nào cũng tương đương một biến đổi vật lý của waveform. Ví dụ che một dải mel là thao tác regularization trên representation, không phải lúc nào cũng tương ứng với một bộ lọc âm thanh cụ thể.

### 7.2. Gain perturbation

Gain thay đổi mức âm lượng:

\[
\tilde x[n]=a\,x[n],
\]

với a là hệ số biên độ. Có thể dùng để giảm phụ thuộc vào khoảng cách microphone hoặc mức ghi âm.

Không dùng mức gain làm clipping tín hiệu. Nếu tác vụ phân loại mức âm lượng hoặc phát hiện âm thanh theo ngưỡng tuyệt đối, gain perturbation có thể làm thay đổi nhãn.

### 7.3. Additive noise

Thêm nhiễu có kiểm soát theo SNR. Mục tiêu là giúp model chịu được noise nền thực tế. Cần chọn noise type và SNR theo môi trường triển khai; noise quá lớn có thể che mất phoneme hoặc sự kiện ngắn.

### 7.4. Reverberation và room impulse response

Convolution với room impulse response có thể mô phỏng đặc tính phòng và microphone. Điều này hữu ích cho speech/audio recognition trong môi trường thu khác nhau.

Cần tránh impulse response không thực tế hoặc quá dài làm mờ transient và âm tiết. Nếu tác vụ cần xác định đặc tính phòng, reverberation có thể là tín hiệu cần giữ thay vì nuisance.

### 7.5. Time shift, crop và speed perturbation

- **Time shift:** dịch tín hiệu trong khoảng nhỏ.
- **Crop:** chọn đoạn con có độ dài cố định.
- **Speed perturbation:** thay đổi tốc độ phát, thường ảnh hưởng đồng thời thời lượng và pitch tùy cách thực hiện.
- **Time stretch:** thay đổi thời lượng mà cố gắng giữ pitch.

Với nhận dạng tiếng nói, crop không được làm mất từ mục tiêu. Nếu biến đổi tốc độ hoặc thời lượng, timestamp/word alignment phải được cập nhật khi tác vụ cần thời gian. Với speaker recognition, thay đổi pitch có thể làm thay đổi đặc trưng nhận diện người nói.

### 7.6. Pitch shift

Pitch shift thay đổi cao độ. Nó có thể hữu ích cho một số tác vụ phân loại âm thanh hoặc robustness, nhưng có thể làm sai nhãn trong:
- nhận diện người nói;
- phân loại cao độ;
- phân tích nhạc cụ theo register;
- ước lượng F0.

Chỉ dùng khi pitch thực sự là nuisance theo mục tiêu.

### 7.7. SpecAugment

SpecAugment thường áp dụng trên spectrogram hoặc log-mel:
- frequency masking: che một dải tần;
- time masking: che một đoạn frame;
- time warping: làm biến dạng trục thời gian trong một số thiết kế.

Mask giúp model khai thác thông tin ở nhiều vùng thay vì phụ thuộc một dải duy nhất. Mức mask phải nhỏ hơn cấu trúc cần giữ; che toàn bộ phụ âm, từ khóa hoặc sự kiện ngắn có thể làm positive view không còn cùng nội dung.

### 7.8. Bảng chọn augmentation cho âm thanh

| Phép biến đổi | Có thể học bất biến với | Rủi ro/ngữ cảnh cần tránh |
| --- | --- | --- |
| Gain | Mức ghi âm | Tác vụ phụ thuộc loudness |
| Additive noise | Noise nền | Noise che mất phoneme/event |
| Reverberation | Phòng/microphone | Tác vụ nhận diện phòng |
| Time shift | Vị trí bắt đầu nhỏ | Timestamp tuyệt đối quan trọng |
| Crop | Vị trí đoạn con | Mất nội dung hoặc từ mục tiêu |
| Speed/time stretch | Tốc độ nói trong giới hạn | Alignment, pitch hoặc nhịp là target |
| Pitch shift | Biến thiên cao độ không liên quan | Speaker/pitch/music task |
| Time/frequency mask | Thiếu cục bộ trong spectrogram | Che mất tín hiệu duy nhất |

### 7.9. Ví dụ additive noise theo SNR

~~~python
import torch


def add_noise_at_snr(waveform, snr_db):
    # waveform có shape [T] hoặc [channels, T].
    noise = torch.randn_like(waveform)

    signal_power = waveform.square().mean().clamp_min(1e-10)
    noise_power = noise.square().mean().clamp_min(1e-10)

    desired_ratio = 10.0 ** (snr_db / 10.0)
    noise_scale = torch.sqrt(
        signal_power / (noise_power * desired_ratio)
    )

    return waveform + noise_scale * noise


# SNR cao hơn nghĩa là noise nhỏ hơn tương đối với tín hiệu.
noisy_waveform = add_noise_at_snr(waveform, snr_db=15.0)
~~~

Nếu waveform gần như im lặng, phép tính vẫn tránh chia cho zero nhờ clamp nhưng tỷ lệ SNR có thể không còn ý nghĩa thực tế. Nên phát hiện silence và xử lý theo policy riêng.

### 7.10. Ví dụ masking trên spectrogram với torchaudio

~~~python
import torchaudio


frequency_mask = torchaudio.transforms.FrequencyMasking(
    freq_mask_param=12
)
time_mask = torchaudio.transforms.TimeMasking(
    time_mask_param=30
)

# spectrogram có shape [..., frequency, time].
augmented_spec = frequency_mask(spectrogram)
augmented_spec = time_mask(augmented_spec)
~~~

Hai phép masking thường được gọi tuần tự. Kiểm tra shape, dtype, range và số frame trước khi áp dụng. Với clip rất ngắn, time mask có thể chiếm phần lớn tín hiệu nên cần điều chỉnh theo độ dài.

## 8. Augmentation cho văn bản

### 8.1. Văn bản có cấu trúc ngữ nghĩa nhạy với thay đổi nhỏ

Một từ có thể đảo nghĩa của cả câu. Ví dụ, xóa từ phủ định hoặc thay đổi thực thể có thể biến positive pair thành hai câu mang ý nghĩa khác nhau.

Do đó, augmentation văn bản cần bảo toàn:
- phủ định;
- số lượng và đơn vị;
- tên riêng và thực thể;
- quan hệ chủ thể–đối tượng;
- thứ tự thời gian khi có ý nghĩa;
- quan hệ nhân quả hoặc điều kiện.

Không dùng random deletion/swap như một quy tắc chung cho mọi tác vụ ngôn ngữ.

### 8.2. Token masking

Che một số token và yêu cầu model dự đoán token gốc. Đây là masked language modeling hoặc một biến thể masked prediction.

Masking giúp model sử dụng ngữ cảnh hai phía hoặc ngữ cảnh được phép. Cần tránh:
- chỉ mask special tokens;
- mask quá ít khiến bài toán quá dễ;
- mask toàn bộ thực thể/thuật ngữ trong một câu ngắn;
- để target mask bị lệch sau padding hoặc truncation.

### 8.3. Token/span dropout

Có thể bỏ hoặc che một số token/span trong sentence-level contrastive learning để tạo hai view. Nhưng bỏ từ tùy ý có thể làm thay đổi ngữ nghĩa, đặc biệt với:
- từ phủ định;
- số;
- giới từ;
- tên riêng;
- từ chỉ thời gian;
- từ phân biệt chủ thể.

Span dropout nên được giới hạn theo loại token và xác suất nhỏ, sau đó đánh giá trên retrieval/classification downstream.

### 8.4. Synonym replacement và paraphrasing

Thay từ đồng nghĩa hoặc diễn đạt lại câu có thể tạo view đa dạng về mặt bề mặt. Rủi ro:
- từ đồng nghĩa chỉ gần nghĩa, không hoàn toàn tương đương;
- thuật ngữ chuyên ngành bị thay sai;
- paraphrase model thêm hoặc bỏ chi tiết;
- ngôn ngữ ít tài nguyên có chất lượng paraphrase không ổn định.

Nên dùng từ điển/domain lexicon hoặc kiểm tra ngữ nghĩa trên tập mẫu. Không xem paraphrase sinh tự động là ground truth.

### 8.5. Back translation

Dịch câu sang ngôn ngữ khác rồi dịch ngược có thể tạo paraphrase. Nó hữu ích trong một số tác vụ, nhưng có thể:
- thay tên riêng;
- thay số/đơn vị;
- làm mất sắc thái;
- thay quan hệ thời gian;
- thêm thông tin không có trong câu gốc.

Cần kiểm tra các thực thể và số liệu trước khi coi hai câu là positive pair.

### 8.6. Casing, punctuation và whitespace

Các biến đổi này có thể hợp lệ nếu tác vụ không phụ thuộc định dạng. Ví dụ sentence embedding cho tìm kiếm có thể cần bớt nhạy với khác biệt chữ hoa/dấu câu. Nhưng trong code, tên định danh hoặc tác vụ punctuation restoration, chúng có thể mang thông tin quan trọng.

Với tiếng Việt, không loại dấu thanh hoặc dấu nguyên âm như một augmentation mặc định; điều đó có thể đổi từ và ý nghĩa.

### 8.7. Bảng chọn augmentation cho văn bản

| Phép biến đổi | Có thể học bất biến với | Rủi ro/ngữ cảnh cần tránh |
| --- | --- | --- |
| Unicode/whitespace normalization | Khác biệt mã hóa/khoảng trắng | Chuẩn hóa làm mất ký hiệu có nghĩa |
| Lowercase | Chữ hoa không mang thông tin | Acronym, tên riêng, code |
| Punctuation dropout | Dấu câu không thuộc target | Cảm xúc, cấu trúc, punctuation task |
| Token/span masking | Thiếu token cục bộ | Câu ngắn, phủ định, thực thể |
| Synonym replacement | Biến thể từ vựng | Thuật ngữ, nghĩa không tương đương |
| Back translation | Cách diễn đạt tương đương | Số, tên riêng, sắc thái, hallucination |
| Random token deletion | Robust với từ nhiễu | Đổi nghĩa hoặc mất quan hệ cú pháp |
| Token shuffle | Không nên mặc định dùng | Phá trật tự và ngữ nghĩa câu |

### 8.8. Ví dụ token masking

~~~python
import torch


def mask_input_tokens(
    input_ids,
    special_tokens_mask,
    mask_token_id,
    probability=0.15,
):
    # input_ids và special_tokens_mask cùng shape [B, T].
    candidate = ~special_tokens_mask.bool()
    selected = (
        torch.rand(input_ids.shape, device=input_ids.device)
        < probability
    ) & candidate

    masked_input = input_ids.clone()
    labels = torch.full_like(input_ids, fill_value=-100)

    masked_input[selected] = mask_token_id
    labels[selected] = input_ids[selected]

    return masked_input, labels, selected


# labels dùng ignore_index=-100 trong CrossEntropyLoss.
masked_ids, mlm_labels, mask_positions = mask_input_tokens(
    input_ids,
    special_tokens_mask,
    mask_token_id,
)
~~~

Đây là biến thể chỉ thay token được chọn bằng mask token. Một số recipe MLM dùng chính sách 80/10/10 (mask token, token ngẫu nhiên, giữ nguyên token); nếu dùng chính sách đó, labels vẫn chỉ tính tại vị trí được chọn và phải ghi rõ xác suất.

## 9. Augmentation cho chuỗi thời gian

### 9.1. Đặc thù của dữ liệu thời gian

Chuỗi thời gian có thứ tự, khoảng cách thời gian và quan hệ nhân quả. Một biến đổi hợp lệ cần giữ đúng cấu trúc mà tác vụ cần.

Ví dụ:
- jitter nhỏ có thể mô phỏng noise cảm biến;
- scaling có thể mô phỏng khác biệt gain;
- crop có thể tạo view từ đoạn con;
- time warping có thể mô phỏng tốc độ biến thiên;
- channel dropout có thể mô phỏng sensor bị mất.

Nhưng các phép biến đổi này không mặc định hợp lệ cho forecasting. Nếu mức tuyệt đối là target, scaling có thể làm thay đổi nhãn. Nếu chuỗi có hướng thời gian, đảo ngược hoặc hoán vị các đoạn có thể phá causal structure.

### 9.2. Jittering

Thêm noise nhỏ:

\[
\tilde x_t=x_t+\epsilon_t,\qquad
\epsilon_t\sim\mathcal N(0,\sigma^2).
\]

Jitter có thể giúp model bớt nhạy với noise đo nhỏ. Chọn sigma theo noise floor của cảm biến hoặc validation. Jitter quá lớn có thể xóa dao động nhỏ mang thông tin.

### 9.3. Scaling

Nhân chuỗi với hệ số:

\[
\tilde x_t=a x_t.
\]

Có thể dùng để mô phỏng gain hoặc khác biệt biên độ giữa thiết bị. Tuy nhiên, với dự báo tải điện, huyết áp, nhiệt độ hoặc nhu cầu, scale có thể mang ý nghĩa vật lý. Không dùng nếu cần giữ absolute level, trừ khi có chuẩn hóa và biến đổi target tương ứng theo thiết kế rõ ràng.

### 9.4. Magnitude warping và time warping

- Magnitude warping thay đổi biên độ theo một hàm trơn theo thời gian.
- Time warping thay đổi tốc độ tiến triển dọc trục thời gian.

Chúng có thể mô phỏng biến thiên tốc độ hoặc gain không đồng đều. Cần kiểm soát tính trơn và mức biến đổi; warping mạnh có thể phá đỉnh, thời điểm sự kiện hoặc phase của chu kỳ.

### 9.5. Window slicing và cropping

Lấy một đoạn con của chuỗi để tạo view. Hữu ích khi nhãn phụ thuộc pattern cục bộ và vị trí tuyệt đối không quan trọng.

Không dùng crop tùy tiện nếu:
- target phụ thuộc toàn bộ chu kỳ;
- sự kiện quan trọng chỉ xuất hiện ở đầu/cuối;
- cần bảo toàn forecast origin;
- input và target phải có quan hệ thời gian chính xác.

### 9.6. Permutation và time reversal

Hoán vị các đoạn hoặc đảo thời gian có thể được dùng trong một số tác vụ phân loại hoạt động, nhưng thường phá thứ tự nhân quả và động lực hệ thống. Với forecasting, không đảo quá khứ thành tương lai hoặc dùng dữ liệu tương lai để tạo view lịch sử.

### 9.7. Channel dropout và masking

Che một số feature channel hoặc khoảng thời gian để mô phỏng sensor missingness. Nếu model cần phát hiện missingness, giữ missingness indicator để phân biệt zero thật với giá trị bị che.

Masking có thể hỗ trợ representation học từ ngữ cảnh, nhưng không nên che đồng thời mọi sensor mang thông tin cần thiết.

### 9.8. Bảng chọn augmentation cho chuỗi thời gian

| Phép biến đổi | Có thể học bất biến với | Rủi ro/ngữ cảnh cần tránh |
| --- | --- | --- |
| Jitter | Noise đo nhỏ | Dao động nhỏ là tín hiệu |
| Scaling | Gain khác nhau | Mức tuyệt đối mang ý nghĩa |
| Magnitude warping | Gain biến thiên trơn | Biến đổi peak/biên độ quan trọng |
| Time warping | Tốc độ thay đổi nhỏ | Timestamp và tốc độ là target |
| Window slicing | Pattern cục bộ | Cần toàn chu kỳ hoặc forecast origin |
| Segment permutation | Thứ tự không quan trọng trong tác vụ cụ thể | Tác vụ phụ thuộc temporal order |
| Time reversal | Một số pattern đối xứng thời gian | Causal forecasting và process direction |
| Channel dropout | Sensor không luôn có sẵn | Sensor đó là tín hiệu duy nhất |

### 9.9. Ví dụ jitter và scaling cho tensor

~~~python
import torch


def jitter_and_scale(
    x,
    noise_std=0.01,
    scale_std=0.05,
):
    # x có shape [B, T, C].
    # Mỗi sample/channel có một scale dùng xuyên suốt thời gian.
    scale = 1.0 + scale_std * torch.randn(
        x.size(0), 1, x.size(2),
        device=x.device,
        dtype=x.dtype,
    )
    noise = noise_std * torch.randn_like(x)
    return x * scale + noise


augmented_series = jitter_and_scale(
    batch_series,
    noise_std=0.01,
    scale_std=0.05,
)
~~~

Đây là ví dụ cho tác vụ representation learning khi mức scale nhỏ được xem là nuisance. Với forecasting hoặc dự báo biến có đơn vị vật lý, cần đánh giá xem phép scale có làm thay đổi target semantics hay không. Nếu áp dụng một phép biến đổi lên input-target pair, phải xác định cách biến đổi target và covariates tương ứng.

### 9.10. Causality trong forecasting

Tại forecast origin t, input chỉ được chứa thông tin đã có tới t. Augmentation phải được tạo từ đoạn lịch sử đó và không được đọc target tương lai để quyết định cách biến đổi.

Nếu mục tiêu là SSL pretraining trên toàn bộ chuỗi chưa gán nhãn, cần phân biệt:
- pretraining offline/transductive có quyền truy cập một tập dữ liệu không nhãn rộng hơn;
- representation được dùng trong hệ thống online chỉ được phép dùng thông tin phù hợp với thời điểm triển khai;
- đánh giá downstream phải công bố protocol và phạm vi dữ liệu pretraining.

Không trộn lẫn các thiết lập này khi báo kết quả.

## 10. Augmentation cho đồ thị

### 10.1. Đồ thị và ngữ nghĩa cấu trúc

Đồ thị có thể biểu diễn:
- mạng xã hội;
- phân tử;
- mạng giao thông;
- quan hệ thực thể;
- đồ thị tương tác người dùng–sản phẩm;
- mạng thiết bị.

Một đồ thị thường có node, edge, node features, edge attributes và có thể có nhiều loại node/edge. Augmentation cần bảo toàn tính chất mà tác vụ cần dự đoán.

### 10.2. Node feature masking

Che một số thuộc tính node để model học cấu trúc và ngữ cảnh lân cận. Ví dụ che một số feature của node trong graph representation learning.

Rủi ro:
- che thuộc tính duy nhất phân biệt node;
- che quá nhiều khiến node không còn thông tin;
- zero có thể là một giá trị hợp lệ, cần phân biệt mask với zero thật bằng mask token/indicator khi phù hợp.

### 10.3. Edge dropout

Xóa ngẫu nhiên một số cạnh để model không phụ thuộc quá mức vào một liên kết cụ thể. Hữu ích khi dữ liệu có cạnh nhiễu hoặc quan hệ không đầy đủ.

Rủi ro:
- phá kết nối graph;
- xóa cạnh quan trọng trong phân tử;
- phá cạnh có hướng;
- xóa một chiều của cạnh nếu đồ thị vô hướng được lưu bằng hai directed edges.

Với graph undirected được lưu thành hai chiều, cần drop cặp cạnh đối xứng cùng nhau.

### 10.4. Subgraph sampling

Lấy một subgraph hoặc neighborhood làm view. Điều này giúp model học representation từ vùng cục bộ và giảm compute cho graph lớn.

Cần xem:
- subgraph có giữ node trung tâm không;
- có giữ quan hệ cần thiết không;
- hai view có còn cùng ngữ nghĩa ở cấp graph/node không;
- sampling có bias về degree hoặc loại node không.

### 10.5. Node dropping

Xóa một số node có thể tạo view nhỏ hơn, nhưng rất rủi ro nếu node đó là thành phần quyết định nhãn. Với molecular graph, xóa nguyên tử có thể tạo phân tử khác. Với graph classification, cần hiểu liệu subgraph vẫn đại diện cùng instance hay đã đổi đối tượng.

### 10.6. Bảng chọn augmentation cho đồ thị

| Phép biến đổi | Có thể học bất biến với | Rủi ro/ngữ cảnh cần tránh |
| --- | --- | --- |
| Node feature masking | Thiếu thuộc tính cục bộ | Feature là tín hiệu duy nhất |
| Edge dropout | Cạnh nhiễu/thiếu | Quan hệ quan trọng hoặc connectivity |
| Subgraph sampling | Ngữ cảnh cục bộ | Nhãn phụ thuộc cấu trúc toàn graph |
| Node dropping | Node dư thừa | Node quan trọng, graph nhỏ |
| Attribute masking | Thiếu metadata | Thuộc tính định nghĩa class |
| Edge attribute perturbation | Noise đo cạnh nhỏ | Trọng số/hướng cạnh mang ý nghĩa |

### 10.7. Ví dụ feature masking và edge dropout

~~~python
import torch


def mask_node_features(x, mask_probability=0.15):
    # x: [num_nodes, num_features]
    mask = torch.rand_like(x) < mask_probability
    x_masked = x.masked_fill(mask, 0.0)
    return x_masked, mask


def drop_edges(edge_index, drop_probability=0.1):
    # edge_index: [2, num_edges]
    keep = (
        torch.rand(
            edge_index.size(1),
            device=edge_index.device,
        ) >= drop_probability
    )
    return edge_index[:, keep]


masked_x, feature_mask = mask_node_features(node_features)
view_edge_index = drop_edges(edge_index, drop_probability=0.1)
~~~

Hàm edge dropout trên chỉ minh họa cho edge list tổng quát. Với graph vô hướng lưu hai chiều, hãy tạo mask theo edge pair để giữ tính đối xứng. Với heterogeneous graph, cần sampling theo từng loại edge và bảo đảm schema vẫn hợp lệ.

## 11. Augmentation cho dữ liệu đa phương thức

### 11.1. Giữ alignment giữa các modality

Một mẫu có thể gồm ảnh và caption, audio và transcript, video và audio hoặc nhiều sensor đồng bộ. Khi tạo view, cần giữ quan hệ giữa các modality nếu objective học cross-modal alignment.

Ví dụ:
- crop một frame video nhưng giữ audio thuộc cùng đoạn thời gian;
- crop audio rồi cập nhật timestamp tương ứng;
- paraphrase caption nhưng không thay đổi đối tượng trong ảnh;
- drop một sensor channel nhưng vẫn giữ metadata về sensor bị thiếu.

Nếu biến đổi từng modality độc lập làm chúng không còn mô tả cùng sự kiện, positive pair cross-modal sẽ sai.

### 11.2. Shared và modality-specific augmentation

Có thể chia thành:
- **Shared transformation:** thay đổi đồng bộ ở nhiều modality, ví dụ crop cùng khoảng thời gian của audio và video.
- **Modality-specific transformation:** chỉ thay đổi một modality, ví dụ color jitter ảnh hoặc thêm noise audio.

Cần quyết định objective muốn học:
- bất biến với điều kiện thu nhận riêng từng modality;
- alignment giữa modality;
- representation có khả năng chịu thiếu một modality;
- hoặc đồng bộ thời gian giữa các modality.

### 11.3. Missing modality

Modality dropout có thể giúp model robust khi một sensor không có sẵn. Nhưng nếu modality bị drop luôn chứa tín hiệu duy nhất cho một số lớp, model sẽ không thể dự đoán tốt các lớp đó. Đánh giá riêng theo từng pattern modality available/missing.

## 12. Cường độ, xác suất và thứ tự augmentation

### 12.1. Cường độ (magnitude)

Cường độ quyết định một phép biến đổi mạnh đến đâu:
- góc rotation;
- tỷ lệ crop;
- sigma noise;
- dải pitch shift;
- tỷ lệ token mask;
- tỷ lệ edge dropout.

Tăng cường độ có thể làm nhiệm vụ khó hơn, nhưng cũng tăng nguy cơ phá nhãn. Cần tìm khoảng hợp lệ bằng kiểm tra trực quan, domain constraints và validation.

### 12.2. Xác suất áp dụng

Một phép biến đổi có thể:
- áp dụng luôn;
- áp dụng với xác suất p;
- chọn ngẫu nhiên từ một tập;
- áp dụng theo curriculum tăng dần/giảm dần.

Không phải mọi view đều cần cùng một phép biến đổi. Trong contrastive learning, hai view thường được lấy độc lập để model gặp nhiều biến thể.

### 12.3. Thứ tự biến đổi

Thứ tự có thể làm thay đổi kết quả. Ví dụ:
- crop trước resize khác resize trước crop;
- thêm noise trước normalize khác thêm noise sau normalize;
- mask trên waveform khác mask trên log-mel;
- node dropout trước subgraph sampling khác sampling trước dropout.

Ghi rõ thứ tự trong config. Không chỉ lưu tên augmentation.

### 12.4. Augmentation quá mạnh và quá yếu

- **Quá yếu:** hai view gần như giống nhau; objective dễ nhưng representation có thể không học invariance cần thiết.
- **Quá mạnh:** hai view khác ngữ nghĩa; positive pair tạo tín hiệu mâu thuẫn.
- **Không đa dạng:** model có thể học shortcut từ một loại biến đổi cụ thể.
- **Không thực tế:** model robust với biến đổi không xuất hiện ngoài đời nhưng yếu với nuisance thật.

Cần cân bằng độ khó, độ đa dạng và tính hợp lệ theo domain.

### 12.5. Curriculum và adaptive policy

Có thể bắt đầu với augmentation nhẹ, sau đó tăng cường độ khi representation ổn định. Hoặc chọn augmentation dựa trên chất lượng mẫu, ví dụ giảm crop strength cho ảnh vật thể nhỏ.

Nếu policy học tự động, cần giới hạn miền biến đổi hợp lệ và đánh giá riêng để tránh policy tối ưu objective pretext bằng shortcut.

## 13. Quy trình thiết kế augmentation

1. **Mô tả downstream task:** xác định label, target và đơn vị ngữ nghĩa cần giữ.
2. **Liệt kê nuisance factors:** ánh sáng, microphone, noise, gain, missing sensor, node/edge nhiễu.
3. **Liệt kê invariances hợp lệ:** điều gì có thể thay đổi mà output cần giữ nguyên?
4. **Xác định equivariances:** nếu output phải dịch/đổi theo input, mô tả mapping đó.
5. **Chọn augmentation cơ bản:** bắt đầu từ vài phép có cơ sở domain.
6. **Đặt mức và xác suất:** giới hạn cường độ dựa trên dữ liệu thực tế.
7. **Kiểm tra view:** hiển thị/nghe/đối chiếu các view và đánh dấu trường hợp mất ngữ nghĩa.
8. **Tạo positive pairs:** xác nhận hai view vẫn thuộc cùng instance hoặc cùng semantic target theo objective.
9. **Chọn SSL objective:** contrastive, non-contrastive, masked prediction hoặc cross-modal.
10. **Huấn luyện baseline:** giữ model, optimizer và budget cố định khi so augmentation.
11. **Đánh giá representation:** linear probe, fine-tuning, retrieval, robustness và OOD.
12. **Ablation:** bỏ từng augmentation, thay magnitude/probability và kiểm tra tương tác.
13. **Khóa pipeline:** lưu config, version, seed và preprocessing.
14. **Kiểm tra triển khai:** bảo đảm train/inference sử dụng preprocessing đúng với model contract.

## 14. Đánh giá augmentation và tính bất biến

### 14.1. Downstream evaluation

Representation được đánh giá trên tác vụ đích:
- linear probe: đóng băng encoder, train một linear classifier;
- fine-tuning: cập nhật một phần hoặc toàn bộ encoder;
- retrieval: tìm mẫu liên quan trong embedding space;
- clustering: kiểm tra cấu trúc nhóm;
- transfer learning: đánh giá trên domain hoặc dataset khác.

Không kết luận augmentation tốt chỉ từ SSL training loss. Objective loss thấp có thể phản ánh model giải quyết pretext task dễ hơn chứ không nhất thiết representation hữu ích hơn.

### 14.2. Invariance score

Có thể đo cosine similarity giữa representation của hai view:

\[
I_{\mathrm{sim}}=
\frac{1}{N}\sum_i
\frac{z_i^\top z_i^+}
{\|z_i\|_2\|z_i^+\|_2}.
\]

Similarity cao cho thấy representation ổn định trước augmentation đã chọn. Nhưng similarity quá cao trên mọi cặp, kể cả mẫu khác nhau, có thể là dấu hiệu collapse. Phải xem cùng với khả năng phân biệt giữa mẫu và downstream performance.

### 14.3. Equivariance error

Nếu output cần biến đổi theo \(\rho(T)\), có thể đo:

\[
E_{\mathrm{eq}}=
\frac{1}{N}\sum_i
\|f(Tx_i)-\rho(T)f(x_i)\|.
\]

Ví dụ với segmentation, biến đổi mask theo cùng phép hình học rồi so với prediction trên ảnh đã biến đổi. Sai số nhỏ cho thấy output tuân theo quy luật equivariance mong muốn.

### 14.4. Kiểm tra representation collapse

Các dấu hiệu cần theo dõi:
- embedding của nhiều mẫu gần như giống nhau;
- variance theo chiều embedding gần zero;
- effective rank rất thấp;
- nearest neighbors không có ý nghĩa;
- downstream linear probe gần mức ngẫu nhiên.

Một metric alignment cao giữa positive pairs không đủ để chứng minh representation tốt. Cần đo cả sự phân biệt và chất lượng downstream.

### 14.5. Robustness và out-of-distribution

Đánh giá trên:
- noise level khác nhau;
- thiết bị hoặc camera mới;
- điều kiện ánh sáng;
- accent/microphone khác;
- missing sensors;
- graph topology hoặc domain khác.

Nên báo metric theo từng điều kiện, không chỉ một aggregate. Augmentation có thể cải thiện robustness với một nuisance nhưng làm giảm accuracy trên phân phối chuẩn.

### 14.6. Ablation study

Một bảng ablation tối thiểu:

| Thí nghiệm | Augmentation | Kết quả downstream | Robustness | Ghi chú |
| --- | --- | --- | --- | --- |
| A | Không augmentation hoặc baseline nhẹ | ... | ... | Baseline |
| B | Crop/mask/noise cơ bản | ... | ... | Một họ biến đổi |
| C | B + augmentation thứ hai | ... | ... | Kiểm tra tương tác |
| D | C với magnitude thấp hơn | ... | ... | Độ nhạy cường độ |
| E | C với magnitude cao hơn | ... | ... | Nguy cơ phá ngữ nghĩa |

Khi so sánh, giữ split, encoder capacity, optimizer, training steps và seed policy nhất quán. Nếu tăng số phép biến đổi đồng thời thay model/budget, khó quy kết tác động.

## 15. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng augmentation theo thói quen | Phá thông tin cần cho task | Xác định invariance từ ngữ nghĩa |
| Crop quá mạnh | Positive view không còn cùng đối tượng | Giới hạn crop và kiểm tra view |
| Flip không hợp lệ | Đổi nghĩa trái/phải hoặc chữ | Xác minh domain trước khi bật |
| Color jitter quá mức | Xóa tín hiệu màu | Điều chỉnh theo vai trò màu |
| Pitch shift trong speaker task | Làm đổi đặc trưng identity | Chỉ dùng nếu pitch là nuisance |
| Xóa token phủ định | Đảo ý câu | Bảo vệ token/ngữ nghĩa quan trọng |
| Shuffle chuỗi thời gian | Phá thứ tự và nhân quả | Chỉ dùng cho task cho phép permutation |
| Scaling chuỗi có target level | Làm thay đổi mục tiêu vật lý | Không scale hoặc biến đổi target nhất quán |
| Edge dropout phá connectivity | Graph view không hợp lệ | Ràng buộc connectivity/domain |
| Drop một chiều cạnh vô hướng | Phá tính đối xứng | Drop theo edge pair |
| Positive pair khác ngữ nghĩa | Objective học quan hệ sai | Kiểm tra semantic consistency |
| False negatives | Đẩy mẫu cùng ngữ nghĩa ra xa | Sampling/group-aware hoặc multi-positive |
| Augmentation quá yếu | View không đủ đa dạng | Tăng mức có kiểm soát |
| Augmentation quá mạnh | Label noise và mất tín hiệu | Giảm magnitude hoặc xác suất |
| Chỉ theo dõi SSL loss | Bỏ qua downstream quality | Linear probe/fine-tuning/retrieval |
| Không kiểm tra collapse | Representation suy biến | Theo dõi variance, rank và retrieval |
| Pretraining/test overlap không công bố | Kết quả khó diễn giải | Ghi rõ transductive/inductive protocol |
| Không lưu config/seed | Không tái lập | Version hóa pipeline và experiment |

## 16. Quản lý pipeline và tái lập

### 16.1. Cấu hình cần lưu

Mỗi experiment nên lưu:
- tên và version augmentation;
- xác suất của từng phép;
- magnitude/range;
- thứ tự áp dụng;
- normalization trước/sau augmentation;
- sample rate/image size/tokenizer/graph schema;
- random seed và generator policy;
- SSL objective và temperature/masking ratio nếu có;
- train/validation split;
- dataset version và nguồn dữ liệu;
- library versions.

### 16.2. Determinism và randomness

Augmentation dùng randomness theo sample, epoch và worker. Muốn tái lập:
- seed Python/NumPy/PyTorch;
- seed DataLoader workers;
- ghi version thư viện;
- lưu config đầy đủ;
- phân biệt deterministic mode với augmentation stochastic;
- lưu checkpoint và experiment metadata.

Không nhất thiết phải ép mọi lần chạy tạo view giống hệt nhau nếu mục tiêu là stochastic training; nhưng cần có seed/config để tái tạo một run khi cần.

### 16.3. Augment sau khi chia split

Chia dữ liệu train/validation/test theo protocol trước. Sau đó augmentation ngẫu nhiên được áp dụng trên train theo epoch. Không tạo hai bản augmented của cùng một recording/image rồi đưa một bản vào train và bản kia vào test nếu chúng cùng nguồn và mục tiêu đánh giá cần generalization sang instance mới.

Trong SSL pretraining trên dữ liệu không nhãn, nếu tập pretraining chứa dữ liệu test downstream, cần công bố rõ đây là thiết lập transductive hay inductive. Không dùng nhãn test để chọn augmentation hoặc model.

### 16.4. Lưu ví dụ view

Nên lưu một tập nhỏ các cặp view đại diện cho từng experiment:
- view gốc;
- view 1;
- view 2;
- augmentation parameters;
- sample ID;
- label chỉ dùng cho audit nếu được phép.

Việc này giúp phát hiện lỗi pipeline như ảnh bị crop trắng, audio thành silence, câu bị xóa phủ định hoặc graph bị rỗng.

## 17. Ví dụ thiết kế theo tác vụ

| Tác vụ | Invariance có thể cần | Augmentation cần thận trọng |
| --- | --- | --- |
| Phân loại ảnh vật thể | Ánh sáng, framing, noise camera | Flip/rotation nếu hướng mang nghĩa |
| Segmentation | Ánh sáng, noise; output equivariant theo hình học | Crop/resize phải biến đổi mask |
| Speech content recognition | Microphone, gain, noise, room response | Pitch/time stretch quá mạnh, crop mất từ |
| Speaker recognition | Channel/noise/reverb trong giới hạn | Pitch shift làm đổi identity cues |
| Text semantic retrieval | Casing/punctuation và paraphrase hợp lệ | Thay thực thể, phủ định, số |
| Time-series activity classification | Noise nhỏ, gain nếu hợp lệ, crop | Đảo thời gian, permutation |
| Time-series forecasting | Noise đo nhỏ trong lịch sử nếu hợp lệ | Dùng tương lai, thay target level không nhất quán |
| Graph classification | Node/edge noise nhỏ, subgraph phù hợp | Xóa node/cạnh làm đổi class |
| Node classification | Feature masking, neighborhood sampling | Hoán vị output node sai mapping |
| Cross-modal alignment | Nuisance riêng modality và shared temporal crop | Phá alignment giữa modality |

## 18. Bài tập và tự đối chiếu

### 18.1. Đề bài

1. Một ảnh con mèo được crop và đổi brightness. Trong SSL, vì sao hai view có thể được xem là positive pair?
2. Phân biệt invariance và equivariance bằng ví dụ ảnh classification và segmentation.
3. Vì sao horizontal flip hợp lệ với một số ảnh vật thể nhưng không hợp lệ với ảnh chữ hoặc tác vụ laterality?
4. Một mô hình speaker recognition dùng pitch shift mạnh. Rủi ro chính là gì?
5. Trong contrastive learning, false negative là gì? Nêu một ví dụ.
6. Vì sao SSL loss thấp không bảo đảm representation tốt?
7. Một câu có nội dung “không được bật máy” bị random deletion từ “không”. Điều gì xảy ra?
8. Với forecasting, tại forecast origin t, augmentation có được đọc target ở t+1 để quyết định cách crop lịch sử không? Giải thích.
9. Vì sao edge dropout trên đồ thị vô hướng lưu hai chiều cần drop cạnh theo cặp?
10. Nêu hai cách đánh giá representation sau pretraining.
11. Một log-mel spectrogram có 80 mel bins và 100 frames. Time masking che 60 frames. Vì sao mức này có thể quá mạnh?
12. Khi so sánh hai augmentation policy, những yếu tố nào cần giữ cố định?
13. Nêu một trường hợp cần equivariance thay vì invariance.
14. Một mô hình có cosine similarity giữa mọi embedding pair đều gần 1. Đây có thể là dấu hiệu gì?
15. Vì sao phải chia split trước khi tạo augmented copies?

### 18.2. Tự đối chiếu

1. Hai view cùng nguồn ảnh, vẫn giữ đối tượng mèo và nhãn không đổi. Crop/brightness mô phỏng khác biệt framing và ánh sáng nên có thể là positive pair nếu không xóa vật thể.
2. Invariance: class output không đổi khi ảnh được crop/đổi sáng hợp lệ. Equivariance: mask segmentation phải dịch/biến đổi theo ảnh.
3. Flip có thể đảo chữ hoặc đổi trái/phải, khiến ngữ nghĩa thay đổi dù pixel transform hợp lệ.
4. Pitch là một phần đặc trưng giọng nói; shift mạnh có thể làm thay đổi identity cues và khiến model học bất biến không mong muốn.
5. Hai mẫu khác ID bị coi là negative nhưng cùng semantic class, ví dụ hai ảnh của cùng loại xe hoặc hai câu diễn đạt cùng ý.
6. Model có thể tối ưu pretext objective bằng shortcut hoặc representation collapse; cần downstream evaluation và kiểm tra tính phân biệt.
7. Ý nghĩa bị đảo; view không còn cùng semantic target và không nên là positive pair.
8. Không. Target tương lai chưa có tại origin và đọc nó để tạo input là leakage. Augmentation chỉ dùng lịch sử đã có.
9. Nếu chỉ drop một hướng, graph không còn đối xứng và cấu trúc không còn tương đương với graph vô hướng ban đầu.
10. Linear probe/fine-tuning, retrieval, clustering, robustness/OOD evaluation hoặc downstream task metric.
11. Còn 40 frames; phần lớn ngữ cảnh thời gian bị che, có thể xóa gần hết sự kiện hoặc từ cần nhận dạng. Cần đặt mask theo duration và task.
12. Dataset split, encoder, training budget, optimizer, seed policy, preprocessing và evaluation protocol; thay đổi có chủ đích phải được ghi rõ.
13. Segmentation/localization: khi ảnh dịch, mask hoặc bounding box phải dịch tương ứng.
14. Có thể là representation collapse: các mẫu khác nhau bị ánh xạ gần như cùng một vector.
15. Nếu augmented copies của cùng nguồn vào các split khác nhau, test có thể gần trùng train và tạo leakage, làm kết quả quá lạc quan.

## 19. Checklist lựa chọn augmentation

- [ ] Đã mô tả rõ downstream task và thông tin cần giữ.
- [ ] Đã xác định nuisance factors có thể xuất hiện khi triển khai.
- [ ] Đã phân biệt invariance và equivariance cần học.
- [ ] Đã xác minh phép biến đổi giữ nhãn hoặc có mapping nhãn tương ứng.
- [ ] Đã đánh giá rủi ro riêng cho modality và domain.
- [ ] Đã chọn magnitude, probability và thứ tự áp dụng có cơ sở.
- [ ] Hai view dương tính vẫn cùng instance/semantic target theo objective.
- [ ] Đã kiểm tra false negatives và sampling policy nếu dùng contrastive learning.
- [ ] Đã xem ví dụ augmented views bằng mắt/nghe hoặc kiểm tra cấu trúc.
- [ ] Đã tránh phá phủ định, thực thể, timestamp, mức vật lý hoặc graph connectivity.
- [ ] Đã giữ causality và forecast-origin constraints cho chuỗi thời gian.
- [ ] Đã giữ alignment khi augmentation dữ liệu đa phương thức.
- [ ] Đã kiểm tra representation collapse và khả năng phân biệt mẫu.
- [ ] Đã đánh giá bằng downstream task, retrieval hoặc linear probe.
- [ ] Đã đo robustness theo điều kiện và nhóm dữ liệu.
- [ ] Đã làm ablation từng phép và cường độ.
- [ ] Đã chia split trước khi tạo augmented copies.
- [ ] Đã lưu config, seed, dataset version và library versions.
- [ ] Đã công bố protocol pretraining nếu dữ liệu không nhãn có thể trùng test downstream.

**Kết luận:** Augmentation định nghĩa những biến đổi mà SSL được khuyến khích xem là không làm thay đổi representation hoặc cần được phản ánh theo một quy luật equivariant. Lựa chọn đúng phụ thuộc ngữ nghĩa tác vụ, modality và điều kiện triển khai. Crop, noise, masking, paraphrase hay edge dropout đều có thể hữu ích trong một bối cảnh và phá thông tin trong bối cảnh khác. Hãy bắt đầu từ invariance cần học, kiểm tra từng view, đánh giá representation trên downstream tasks và dùng ablation để xác nhận tác động trước khi khóa pipeline.
