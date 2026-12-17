# Thiết kế data augmentation theo đặc tính từng miền dữ liệu

> **Học phần:** **AI_DEEP_LEARNING** — chương **Dữ liệu và pipeline**. Khi thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, chất lượng dữ liệu đầu vào có thể quan trọng không kém kiến trúc mô hình. Bài này hướng dẫn lựa chọn **data augmentation (tăng cường dữ liệu)** theo bản chất tín hiệu, ý nghĩa nhãn và giao thức đánh giá; đồng thời trình bày cách đưa phép biến đổi vào pipeline huấn luyện, kiểm soát ngẫu nhiên và kiểm chứng hiệu quả bằng thực nghiệm.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao một phép augmentation có thể hữu ích trong nhiệm vụ này nhưng làm **sai nhãn** ở nhiệm vụ khác.
2. Phân biệt **bất biến (invariance)**, **tương biến (equivariance)** và trường hợp phép biến đổi yêu cầu cập nhật nhãn.
3. Thiết kế chính sách augmentation thích hợp cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; xác định mức độ, xác suất áp dụng và các điều kiện không được vi phạm.
4. Tổ chức pipeline áp dụng phép biến đổi ngẫu nhiên cho **train**, giữ validation/test nhất quán, tránh rò rỉ dữ liệu và kiểm soát hạt giống ngẫu nhiên.
5. Hiện thực và kiểm tra một phép biến đổi đồng bộ giữa ảnh và segmentation mask bằng PyTorch.
6. Đánh giá chính sách bằng ablation, nhiều seed, metric phù hợp, tính ổn định và chi phí tính toán.

## 2. Bản chất toán học: augmentation không chỉ là “tạo thêm dữ liệu”

Gọi \(x\) là dữ liệu, \(y\) là nhãn, \(f_\theta\) là mô hình, \(\ell\) là hàm mất mát. Một chính sách augmentation lấy ngẫu nhiên phép biến đổi \(T\) từ phân phối \(\mathcal A\). Nếu phép biến đổi chỉ thay đổi đầu vào mà **giữ nguyên ý nghĩa nhãn**, mục tiêu huấn luyện có thể viết:

\[
\min_{\theta}\;
\mathbb E_{(x,y)\sim D_{\mathrm{train}}}
\mathbb E_{T\sim\mathcal A}
\big[\ell(f_\theta(T(x)),y)\big].
\]

Công thức này ngầm yêu cầu **\(y\) vẫn đúng với \(T(x)\)**. Nếu nhãn cũng phải biến đổi, cần viết đầy đủ:

\[
\min_{\theta}\;
\mathbb E_{(x,y)\sim D_{\mathrm{train}}}
\mathbb E_{T\sim\mathcal A}
\big[\ell(f_\theta(T_x(x)),T_y(y))\big].
\]

Ở đây \(T_x\) tác động lên đầu vào, \(T_y\) là phép biến đổi nhãn tương ứng. Với phân đoạn ảnh, lật ảnh cần lật cả mask. Với nhận dạng thực thể trong văn bản, thay đổi độ dài chuỗi có thể buộc căn chỉnh lại các span nhãn. Với dự báo chuỗi thời gian, dịch thời điểm có thể khiến target horizon phải cập nhật.

### 2.1. Ba quan hệ giữa phép biến đổi và nhãn

| Loại quan hệ | Điều kiện kỳ vọng | Ví dụ |
| --- | --- | --- |
| **Bất biến** | \(y(T(x))=y(x)\) | Thay đổi độ sáng nhẹ của ảnh vật thể khi nhãn chỉ là loại vật thể |
| **Tương biến** | \(y(T(x))=T_y(y(x))\) | Lật ảnh phân đoạn và lật mask; xoay ảnh phát hiện vật thể và tính lại bounding box |
| **Có thể thay đổi nhãn/ngữ nghĩa** | Không có bảo đảm giữ nhãn, cần gán lại hoặc không dùng | Đảo chiều tín hiệu thời gian trong dự báo; xóa từ phủ định trong phân loại cảm xúc; chuyển âm cao thấp trong phân loại nốt nhạc |

Ví dụ, lật ngang ảnh chó/mèo thường giữ nhãn **chó/mèo**. Nhưng lật ngang phim X-quang có dấu đánh bên trái/phải có thể tạo ví dụ không hợp lệ; với nhãn “vật thể nằm bên trái” phép lật còn **đảo nhãn**. Do đó, phép biến đổi không thể được đánh giá là “an toàn” nếu chưa xác định **nhiệm vụ và quy tắc gán nhãn**.

### 2.2. Augmentation đang đưa giả định gì vào mô hình?

Augmentation là một cách đưa **thiên kiến quy nạp (inductive bias)**: các thay đổi nhất định không nên làm thay đổi quyết định, hoặc đầu ra phải thay đổi theo quy tắc biết trước. Một chính sách tốt mô phỏng những biến thiên có thể xuất hiện lúc triển khai: camera đổi ánh sáng, micro có nhiễu nền, cách diễn đạt khác nhau nhưng cùng ý định, cảm biến bị lệch nhẹ.

Augmentation quá mạnh có thể:

- Làm mất thông tin phân biệt lớp, ví dụ crop bỏ mất vùng bệnh hoặc tiếng cảnh báo ngắn.
- Tạo mẫu phi thực tế, ví dụ biến dạng phổ âm thanh vượt ngoài đặc điểm của thiết bị.
- Tăng **label noise** do giữ nhãn dù nội dung đã đổi.
- Khiến train distribution xa khỏi phân phối thực tế, làm giảm validation/test dù train loss có thể thay đổi theo chiều có vẻ tốt.
- Tạo shortcut mới: mô hình học dấu vết của phương pháp biến đổi thay vì đặc trưng của hiện tượng.

Không mặc định “augment nhiều hơn là tốt hơn”. Cần kiểm tra chất lượng mẫu đã biến đổi và đo ảnh hưởng trên giao thức đánh giá độc lập.

## 3. Thiết kế chính sách theo nhiệm vụ trước khi chọn phép biến đổi

Trước khi mở thư viện augmentation, trả lời sáu câu hỏi:

1. **Dự đoán cái gì?** Nhãn cấp mẫu, nhãn từng pixel/token/thời điểm, bounding box, liên kết đồ thị, hay giá trị tương lai?
2. **Yếu tố nào nên được bảo toàn?** Ví dụ danh tính vật thể, câu nói, cấu trúc mùa vụ, kết nối thiết yếu của đồ thị.
3. **Biến thiên nào có thật khi triển khai?** Góc chụp, tiếng ồn, lỗi gõ, drift cảm biến, thiếu cạnh — có tồn tại trong dữ liệu đích không?
4. **Điều kiện bất khả xâm phạm?** Không lộ dữ liệu tương lai, không đảo nhãn bên trái/bên phải, không mất timestamp của sự kiện, không thay đổi token phủ định hoặc topology quyết định nhãn.
5. **Mức độ và xác suất nào?** Chọn tập tham số như góc xoay, dải SNR, tốc độ đọc, tỷ lệ che đặc trưng, xác suất rơi cạnh.
6. **Đo kết quả thế nào?** Metric chính, metric phân nhóm, chi phí huấn luyện và bằng chứng cải thiện ngoài seed đơn lẻ.

Một policy có thể gồm nhiều phép biến đổi với xác suất \(p_i\) và độ mạnh \(s_i\). Thứ tự biến đổi cũng quan trọng: cắt ảnh trước rồi thay đổi màu có thể khác thay đổi màu trước rồi cắt; trên âm thanh, nhiễu ở waveform khác với che ô trong spectrogram. Phải ghi lại **thứ tự**, **đơn vị** và **miền tham số**.

### 3.1. Phân biệt augmentation và tiền xử lý bắt buộc

| Thành phần | Ví dụ | Train | Validation/test |
| --- | --- | --- | --- |
| Chuẩn hóa đầu vào | Dùng mean/std học từ train | Áp dụng | Áp dụng **cùng** thống kê từ train |
| Biến đổi kỹ thuật cố định | Chuyển ảnh về kích thước mô hình nhận, tokenize với vocabulary đã chốt | Áp dụng | Áp dụng như đã định |
| Augmentation ngẫu nhiên | Lật, thay ánh sáng, thêm nhiễu, masking | Thường bật | Thường tắt |
| Đánh giá tăng cường (TTA) | Trung bình dự đoán của nhiều phiên bản ảnh | Không phải bước train | Chỉ dùng nếu định nghĩa riêng giao thức TTA và chi phí |

**Thống kê chuẩn hóa và từ điển phải được fit theo train**; không dùng mean/std toàn bộ dataset hay nhãn test trong lựa chọn policy. Một phép resize cố định có thể cần ở cả train và test, nhưng random crop kiểu train thường phải thay bằng phép crop xác định khi đánh giá.

## 4. Ảnh: biến đổi hình học và hình thức quan sát

Với ảnh, hai nhóm phổ biến là **hình học** (flip, rotate, crop, scale, translate, perspective) và **quang học** (brightness, contrast, saturation, blur, noise, compression). Có thể thêm che vùng (random erasing), MixUp, CutMix, nhưng cần xem ý nghĩa nhãn.

| Phép biến đổi | Khi hữu ích | Khi nguy hiểm hoặc cần cập nhật nhãn |
| --- | --- | --- |
| Lật ngang | Vật thể không phụ thuộc hướng trái/phải, như nhiều bài toán phân loại ảnh tự nhiên | Ảnh y khoa có laterality, ký tự/chữ viết, ký hiệu giao thông hoặc nhãn bên trái/phải |
| Xoay/góc nhìn nhẹ | Góc chụp thực tế thay đổi và nhãn giữ nguyên | Nhãn phụ thuộc hướng; ảnh vệ tinh với quy ước hướng cụ thể; bounding box phải tính lại |
| Random crop/resize | Vật thể vẫn nhận dạng được sau crop; tăng đa dạng tỉ lệ | Crop mất vật thể hiếm, tổn thương nhỏ hoặc đoạn cần phân loại |
| Color jitter/blur/noise | Ánh sáng, camera, nén và điều kiện chụp thay đổi | Màu là tín hiệu nhãn (mức chín, nhuộm mô); blur làm mất chi tiết bệnh |
| Random erasing | Mô hình cần chịu che khuất một phần | Vùng bị che chính là bằng chứng duy nhất của nhãn |
| MixUp/CutMix | Bài toán có thể dùng nhãn mềm hoặc nhãn diện tích chính xác | Không phù hợp nếu giả định nhãn hỗn hợp không còn đúng, hoặc đối tượng nhỏ bị che mất |

### 4.1. Bảo toàn nhãn với phân đoạn, phát hiện và keypoint

- **Phân loại ảnh:** nếu phép biến đổi thật sự không đổi lớp, có thể giữ nhãn \(y\).
- **Semantic segmentation:** ảnh và mask phải được biến đổi **cùng tọa độ**. Với phép thay đổi độ sáng hoặc màu, mask **không đổi giá trị lớp**. Nếu resize mask, dùng nội suy **nearest-neighbor** cho ID lớp rời rạc; bilinear có thể sinh nhãn không hợp lệ.
- **Object detection:** phải biến đổi cả tọa độ bounding box; crop có thể làm mất hoặc cắt object, cần quy tắc lọc box và cập nhật nhãn.
- **Keypoint/pose:** biến đổi tất cả keypoint cùng hình học; khi lật trái/phải có thể cần **hoán đổi tên cặp keypoint** như tay trái/tay phải.
- **Depth/optical flow:** tùy phép biến đổi, không chỉ warp tensor đích mà còn phải điều chỉnh vector hay đơn vị vật lý.

### 4.2. Ví dụ PyTorch: lật ảnh và mask đồng bộ

Giả sử bài toán **semantic segmentation ảnh tự nhiên** và nhãn lớp không phụ thuộc trái/phải. Ảnh là tensor float chuẩn hóa miền \([0,1]\) với shape \([C,H,W]\); mask là tensor nguyên chứa ID lớp với shape \([H,W]\). Ta muốn lật ngang với xác suất 0,5 và thay đổi độ sáng nhẹ; hai đầu vào luôn giữ căn chỉnh không gian.

~~~python
import torch


def augment_pair(image: torch.Tensor,
                 mask: torch.Tensor,
                 generator: torch.Generator):
    # Ví dụ chạy trên CPU, mỗi lần gọi sinh quyết định từ generator.
    assert image.ndim == 3                 # [C, H, W]
    assert mask.ndim == 2                  # [H, W]
    assert tuple(image.shape[-2:]) == tuple(mask.shape)
    assert image.is_floating_point()
    assert mask.dtype == torch.long

    image = image.clone()
    mask = mask.clone()

    if torch.rand((), generator=generator).item() < 0.5:
        image = image.flip(-1)
        mask = mask.flip(-1)              # Hình học phải đồng bộ.

    gain = 0.9 + 0.2 * torch.rand((), generator=generator).item()
    image = (image * gain).clamp(0.0, 1.0)
    # Thay độ sáng KHÔNG thay ID lớp của mask.
    return image, mask


# Ví dụ nhỏ không cần dataset bên ngoài.
image = torch.arange(48, dtype=torch.float32).reshape(3, 4, 4) / 47
mask = torch.tensor([
    [0, 0, 1, 1],
    [0, 1, 1, 0],
    [0, 1, 0, 0],
    [1, 1, 0, 0],
], dtype=torch.long)

rng1 = torch.Generator().manual_seed(21)
rng2 = torch.Generator().manual_seed(21)

image_a, mask_a = augment_pair(image, mask, rng1)
image_b, mask_b = augment_pair(image, mask, rng2)

assert torch.equal(image_a, image_b)      # Lặp lại cùng seed.
assert torch.equal(mask_a, mask_b)
assert torch.equal(mask_a, mask) or torch.equal(mask_a, mask.flip(-1))
assert set(mask_a.unique().tolist()) == {0, 1}
assert image_a.shape == image.shape
~~~

**Giới hạn ví dụ:** sử dụng một generator trong luồng đơn trên CPU để dễ quan sát. Khi dùng DataLoader đa worker hoặc augmentation trên GPU, phải bố trí RNG/seed theo worker và thiết bị phù hợp, tránh mọi worker dùng cùng một luồng ngẫu nhiên bị sao chép. Nếu nhãn có phân biệt hướng trái/phải hoặc ảnh không cho phép flip, phải thay phép biến đổi; code chạy đúng shape không đủ chứng minh tính hợp lệ học thuật.

### 4.3. MixUp và nhãn mềm

MixUp kết hợp hai mẫu train:

\[
\tilde x=\lambda x_i+(1-\lambda)x_j,\qquad
\tilde y=\lambda y_i+(1-\lambda)y_j,
\quad 0\le\lambda\le1.
\]

Với phân loại \(C\) lớp, \(y_i,y_j\) là vector one-hot hoặc phân phối nhãn; **không làm tròn** \(\tilde y\) thành một nhãn nguyên trước khi tính loss. Ví dụ PyTorch:

~~~python
import torch
import torch.nn.functional as F

lambda_mix = 0.7
logits = torch.tensor([[2.0, 0.5], [0.2, 1.8]])  # [B=2, C=2]
label_a = torch.tensor([0, 1])
label_b = torch.tensor([1, 0])

soft_a = F.one_hot(label_a, num_classes=2).float()
soft_b = F.one_hot(label_b, num_classes=2).float()
soft_target = lambda_mix * soft_a + (1 - lambda_mix) * soft_b

loss = -(soft_target * F.log_softmax(logits, dim=-1)).sum(dim=-1).mean()
assert soft_target.shape == logits.shape
assert torch.allclose(soft_target.sum(dim=-1), torch.ones(2))
~~~

Chỉ thực hiện trộn các mẫu **thuộc train**. Nhãn mềm có thể phù hợp phân loại ảnh tổng quát, nhưng không mặc nhiên hợp lệ với phát hiện sự kiện cực ngắn, nhãn phân cấp hoặc tác vụ có ràng buộc vật lý; cần kiểm tra giả định mô hình hóa nhãn.

## 5. Âm thanh: bảo toàn nội dung khi làm biến thiên tín hiệu

Âm thanh được biểu diễn dưới dạng waveform \([C,T]\), chuỗi frame hoặc spectrogram \([F,T]\). Phép biến đổi phải tính đến **tần số lấy mẫu (sample rate)**, độ dài, kênh, biên độ, phổ tần và thời điểm sự kiện.

| Kỹ thuật | Thay đổi chủ yếu | Ví dụ phù hợp | Trường hợp cần cẩn trọng |
| --- | --- | --- | --- |
| Cộng nhiễu nền theo SNR | Chất lượng tín hiệu | Nhận dạng lời nói trong môi trường ồn | Nhiễu quá lớn che mất âm tiết/tín hiệu hiếm |
| Thay đổi gain/âm lượng | Biên độ | Phân loại loại âm thanh không phụ thuộc loudness tuyệt đối | Phát hiện mức âm lượng/ngưỡng vật lý |
| Dịch thời gian có kiểm soát | Vị trí sự kiện trong cửa sổ | Nhận dạng loại sự kiện mà vị trí không quan trọng | Phát hiện onset/offset, alignment giữa frame và nhãn |
| Time stretching | Thời lượng/tốc độ | Speech commands nếu vẫn rõ âm tiết | Phân loại nhịp độ, thời lượng bệnh lý, nhãn theo timestamp |
| Pitch shifting | Cao độ | Một số nhiệm vụ phân loại nguồn phát âm | Phân loại nốt nhạc, cao độ giọng hoặc định danh tín hiệu |
| SpecAugment: che dải thời gian/tần số | Một vùng trong biểu diễn phổ | ASR và mô hình học biểu diễn âm thanh | Che mất toàn bộ âm hiếm hoặc vùng phổ quyết định nhãn |
| Reverberation/room impulse response | Phản xạ phòng | Giọng nói/âm thanh môi trường trong phòng khác nhau | Nhiệm vụ định vị âm nguồn, ước lượng đặc tính phòng |

### 5.1. Thiết kế mức nhiễu bằng SNR

Với tín hiệu \(x\) và nhiễu \(n\), tỉ số công suất tín hiệu/nhiễu tính bằng decibel:

\[
\mathrm{SNR}_{\mathrm{dB}}=10\log_{10}
\left(\frac{P_x}{P_n}\right).
\]

Nếu muốn SNR mục tiêu \(s\), với \(P_x=\operatorname{mean}(x^2)\), \(P_n=\operatorname{mean}(n^2)\), hệ số nhân nhiễu là:

\[
\alpha=\sqrt{\frac{P_x}{P_n\,10^{s/10}}},\qquad
x' = x+\alpha n.
\]

Ví dụ CPU với tín hiệu float đơn kênh, khác 0, và generator riêng:

~~~python
import torch


def add_noise_snr(waveform: torch.Tensor,
                  snr_db: float,
                  generator: torch.Generator):
    # waveform: [T], float32, CPU.
    assert waveform.ndim == 1 and waveform.is_floating_point()
    noise = torch.randn(
        waveform.shape, generator=generator, dtype=waveform.dtype
    )
    signal_power = waveform.square().mean()
    noise_power = noise.square().mean()
    eps = torch.finfo(waveform.dtype).eps

    # Nếu tín hiệu chỉ gồm số 0, quy ước giữ nguyên để tránh
    # việc định nghĩa SNR không có ý nghĩa trên vùng im lặng.
    if signal_power <= eps:
        return waveform.clone()

    scale = torch.sqrt(
        signal_power / (noise_power.clamp_min(eps) * 10.0 ** (snr_db / 10.0))
    )
    return waveform + scale * noise


waveform = torch.sin(torch.linspace(0, 20, 16000))
rng = torch.Generator().manual_seed(7)
augmented = add_noise_snr(waveform, snr_db=15.0, generator=rng)

assert augmented.shape == waveform.shape
~~~

Code minh họa **không giới hạn clipping** và không xử lý stereo, nên pipeline thật còn cần kiểm tra biên độ đỉnh, sample rate và tương quan nhiễu giữa kênh. Các nhãn dạng mốc thời gian hoặc phiên âm phải được **căn chỉnh lại** nếu dùng phép thay đổi độ dài hay tốc độ.

Trong spectrogram, che một dải tần số hoặc thời gian là thao tác trên **biểu diễn sau feature extraction**, không giống cộng nhiễu trên waveform. Việc chọn mức che phải dựa trên số frame, tần số và độ dài sự kiện ngắn nhất cần nhận diện.

## 6. Văn bản: ràng buộc về ngữ nghĩa mạnh hơn bề mặt

Văn bản chứa thông tin rời rạc; thay một token có thể đảo nghĩa cả câu. Vì vậy phải xác định **tương đương ngữ nghĩa theo nhiệm vụ**, không chỉ giống câu về mặt ngôn ngữ.

| Phương pháp | Có thể phù hợp | Nguy cơ |
| --- | --- | --- |
| Thay cách diễn đạt/paraphrase được kiểm duyệt | Phân loại chủ đề, intent khi ý nghĩa thực sự giữ nguyên | Chuyển phủ định, định lượng, thời gian, chủ thể hoặc mức độ chắc chắn |
| Mô phỏng lỗi gõ/ký tự | Robustness trước người dùng nhập sai | Đổi tên riêng, số tiền, mã sản phẩm, entity cần trích xuất |
| Back-translation | Tạo biến thể cú pháp cho một số bài toán | Dịch sai thuật ngữ chuyên môn, quan hệ nguyên nhân, đại từ |
| Masking/token deletion | Pretraining với mục tiêu masked language modeling đã quy định | Loại mất từ quyết định nhãn, thay đổi mục tiêu huấn luyện |
| Thay từ đồng nghĩa có ngữ cảnh | Nhiều cách diễn đạt cùng ý định | “không”, “trừ”, “chưa”, con số, thuật ngữ pháp lý không thể thay bừa |

Ví dụ cặp câu:

- “Khách hàng **đã thanh toán** đơn hàng.”
- “Khách hàng **chưa thanh toán** đơn hàng.”

Nếu nhãn là “đã trả tiền/chưa trả tiền”, thay hoặc xóa từ **chưa** sẽ làm sai nhãn. Với bài toán Named Entity Recognition, thay tên người hoặc ghép thêm từ còn đòi hỏi tính lại **span và BIO tags**. Với hỏi đáp, paraphrase có thể đổi đáp án hoặc vị trí đoạn chứng cứ; với dịch máy, biến đổi câu nguồn phải được cân nhắc với câu đích tương ứng.

**Quy trình kiểm tra biến thể văn bản:** xác định tập token bảo vệ (phủ định, số, nhãn thực thể, đơn vị), giới hạn khoảng cách biến đổi, kiểm tra tính thông suốt và sự bảo toàn câu trả lời/nhãn. Với dữ liệu chuyên ngành, nên dùng kiểm tra của chuyên gia hoặc quy tắc kiểm chứng theo nhiệm vụ. Không coi xác suất giống nghĩa từ một mô hình tạo sinh là bằng chứng chắc chắn nhãn không đổi.

### 6.1. Augmentation theo mục tiêu tự giám sát khác supervised classification

Trong **masked language modeling**, việc che token được **gắn với mục tiêu dự đoán token bị che**; label của bài toán pretraining thay đổi theo mask. Với supervised intent classification, che một token tùy ý rồi giữ nhãn ý định có thể không phù hợp. Tương tự, sinh hai “view” tương phản (contrastive learning) đòi hỏi giả định hai view là cặp dương hợp lệ; nếu làm mất thông tin để phân biệt nhãn thì cấu trúc embedding học được có thể lệch mục tiêu ứng dụng.

## 7. Chuỗi thời gian: không phá cấu trúc nhân quả và trục thời gian

Với chuỗi \(X\in\mathbb R^{T\times F}\), cần phân biệt **phân loại chuỗi**, **phát hiện bất thường theo thời điểm** và **dự báo nhiều bước**. Cùng phép biến đổi có thể hợp lệ với phân loại hoạt động từ cảm biến nhưng sai trong dự báo giá.

| Kỹ thuật | Tình huống có thể dùng | Điều kiện phải giữ |
| --- | --- | --- |
| Jitter: nhiễu đo nhỏ | Cảm biến có nhiễu thiết bị thực tế | Nhiễu không làm mất bất thường nhỏ cần nhận diện |
| Scaling/amplitude shift | Biến thiên hiệu chuẩn hoặc cường độ | Nếu nhãn phụ thuộc biên độ tuyệt đối, phải tránh hoặc cập nhật nhãn |
| Time shifting/cropping | Phân loại chuỗi khi vị trí sự kiện không quan trọng | Không cắt mất sự kiện; cập nhật timestamp/nhãn frame |
| Time warping | Biến thiên tốc độ hành động | Không làm mất thứ tự nhân quả hoặc làm sai khoảng cách thời gian được gán nhãn |
| Frequency perturbation | Có cơ sở về biến thiên phổ/chu kỳ | Không phá tần số đặc trưng cho lớp hoặc quy luật mùa vụ |
| MixUp trên cửa sổ | Có giả thuyết dữ liệu pha trộn hợp lệ | Không trộn chuỗi từ hai chế độ không thể cùng xảy ra trong thực tế |

### 7.1. Ví dụ về nguy cơ nhìn thấy tương lai

Giả sử tại thời điểm \(t\), mô hình dự báo \(y_{t+1}\) từ cửa sổ \(x_{t-L+1:t}\). Một quy trình augmentation làm **dịch cửa sổ sang phải** để chứa \(x_{t+1}\), nhưng vẫn giữ target \(y_{t+1}\), đã làm lộ thông tin tại thời điểm cần dự báo. Tương tự, dùng thống kê chuẩn hóa được fit trên toàn bộ chuỗi (bao gồm giai đoạn test) có thể mang thông tin của tương lai vào train.

Một chính sách hợp lệ cần:

1. Chia train/validation/test theo thời gian trước khi thiết kế phép biến đổi liên quan đến cửa sổ.
2. Xác định rõ **prediction origin** và **forecast horizon**; chỉ dùng thông tin được phép xuất hiện trước thời điểm dự báo.
3. Fit scaler hoặc tham số tiền xử lý **trên train**; áp dụng thống kê đó cho validation/test.
4. Nếu biến đổi thời gian ảnh hưởng timestamp, cập nhật nhãn theo thời điểm hoặc loại bỏ phép biến đổi.
5. Kiểm tra đặc trưng có thực sự khả dụng lúc suy luận (độ trễ sensor, dữ liệu trễ cập nhật, calendar features hợp lệ).

Khi dùng augmentation ở **forecasting**, nhiều phép biến đổi đòi hỏi cập nhật cả input và target tương ứng, hoặc mô hình hóa nhiễu quan sát một cách rõ ràng. Không được ngầm hiểu mọi chuỗi dịch chuyển hay đảo ngược thời gian đều giữ nhãn.

## 8. Đồ thị: giữ quan hệ và cấu trúc quan trọng

Dữ liệu đồ thị \(G=(V,E,X)\) gồm tập nút \(V\), cạnh \(E\) và đặc trưng \(X\). Mô hình có thể dự đoán **nhãn đồ thị**, **nhãn nút** hoặc **sự tồn tại của cạnh**. Các phương pháp augmentation thường gặp:

| Phương pháp | Mục đích | Ràng buộc |
| --- | --- | --- |
| Đổi thứ tự/permutation ID nút | Kiểm tra tính bất biến của dự đoán graph-level | Phải hoán vị đồng bộ đặc trưng nút, chỉ số cạnh và nhãn theo nút |
| Che một số đặc trưng nút | Học biểu diễn chịu thiếu đặc trưng | Không xóa đặc trưng định danh nhãn hoặc làm mất thông tin không thể suy ra |
| Edge dropout | Giảm lệ thuộc vào một cạnh cụ thể | Có thể phá kết nối, đảo nhãn topology, xóa liên kết quan trọng |
| Node/subgraph sampling | Mở rộng quy mô và tạo view | Phải giữ nhãn/cấu trúc phù hợp, kiểm soát sampling bias |
| Perturbation trọng số cạnh | Mô phỏng sai số đo quan hệ | Không tạo trọng số vô nghĩa hoặc vi phạm định luật miền |
| Graph MixUp/rewiring | Tạo biến thể phức tạp | Cần quy tắc hợp lệ về topology và nhãn; không nên áp dụng máy móc |

Nếu bài toán là **phân loại phân tử**, xóa một liên kết có thể tạo cấu trúc hóa học không hợp lệ hoặc thay đổi tính chất đích. Nếu bài toán là **dự đoán liên kết**, xóa cạnh đang giữ làm target phải được xử lý theo giao thức split, tránh để mô hình thấy trực tiếp liên kết cần dự đoán trong input.

### 8.1. Vì sao hoán vị nút thường an toàn hơn xóa cạnh?

Cho ma trận kề \(A\in\mathbb R^{N\times N}\) và đặc trưng nút \(X\in\mathbb R^{N\times F}\), đổi thứ tự nút bằng ma trận hoán vị \(P\) tạo:

\[
A'=PAP^\top,\qquad X'=PX.
\]

Đây là **đổi cách đánh số**, không đổi đồ thị về mặt cấu trúc. Một mô hình graph-level đúng đắn thường mong muốn \(f(A',X')=f(A,X)\); với dự đoán node-level, kỳ vọng đầu ra **hoán vị tương ứng**: \(f(A',X')=Pf(A,X)\), nếu ký hiệu \(f\) đại diện cho dự đoán từng nút.

Ngược lại, xóa cạnh làm thay đổi \(E\) và có thể phá một tính chất graph-level như “đồ thị liên thông” hoặc “có vòng”. Vì vậy edge dropout chỉ hợp lệ khi quan hệ nhãn và mức nhiễu được xác minh cho nhiệm vụ đang xét.

## 9. Đưa augmentation vào pipeline huấn luyện

Một pipeline nên tách rõ **biến đổi dùng chung** và **augmentation chỉ trong train**:

~~~mermaid
flowchart TD
    D["Dữ liệu gốc có ID/nguồn"] --> S["Chia train / validation / test theo nhóm, thời gian hoặc mẫu phù hợp"]
    S --> TR["Train"]
    S --> VA["Validation"]
    S --> TE["Test"]
    TR --> A["Augmentation ngẫu nhiên, đồng bộ nhãn"]
    A --> P1["Tiền xử lý cố định từ thống kê train"]
    VA --> P2["Tiền xử lý cố định, không random augmentation"]
    TE --> P3["Tiền xử lý cố định, không random augmentation"]
    P1 --> M["Huấn luyện và cập nhật mô hình"]
    M --> V["Chọn checkpoint / policy theo validation"]
    P2 --> V
    V --> F["Chốt mô hình và policy"]
    F --> E["Đánh giá test một lần theo giao thức đã định"]
    P3 --> E
~~~

**Tách train/test phải đi trước việc sinh và lưu phiên bản augmentation** nếu các phiên bản có thể trùng nguồn; nếu tạo bản sao rồi chia ngẫu nhiên, cùng ảnh gốc hoặc cùng đoạn ghi âm có thể xuất hiện cả train và test. Với nhiều mẫu cùng bệnh nhân, người nói, thiết bị, sản phẩm hoặc sự kiện, cần xét **group split** thay vì chỉ chia theo hàng.

### 9.1. Chính sách phải được lưu cùng thí nghiệm

Ví dụ cấu hình mô tả chính sách ảnh (minh họa, không phải lựa chọn tối ưu cho mọi dataset):

~~~yaml
dataset_split: patient_or_source_group_split
task: natural_image_semantic_segmentation
train_augmentation:
  horizontal_flip:
    probability: 0.5
    apply_to: [image, segmentation_mask]
  brightness_gain:
    probability: 1.0
    min: 0.9
    max: 1.1
    apply_to: [image]
validation_test_augmentation: none
preprocessing:
  resize: fixed_size
  normalize_statistics: train_only
experiment:
  seed: 21
  compare_multiple_seeds: true
~~~

Đây là **mẫu nội dung cấu hình**, không phải YAML dành riêng cho một thư viện nhất định. Nếu dataset chứa nhãn định hướng, policy flip phải bị vô hiệu hóa hoặc có quy tắc cập nhật nhãn. Nếu ảnh được phân đoạn pixel với nhiều lớp, tất cả biến đổi hình học phải thực hiện đồng bộ cho mask theo nội suy phù hợp.

### 9.2. Quy trình kiểm tra code và nhãn

Bên cạnh việc code chạy không lỗi, cần kiểm tra:

- **Shape, dtype và range:** sau augmentation, ảnh/spectrogram/tensor feature có shape và miền giá trị mà model chấp nhận; nhãn lớp không biến thành số thực do nội suy sai.
- **Đồng bộ nhiều đối tượng:** ảnh–mask, âm thanh–timestamp, câu–BIO tags, nút–cạnh–nhãn đều biến đổi nhất quán.
- **Tính ngẫu nhiên có kiểm soát:** cùng seed và môi trường có thể tái hiện một luồng biến đổi; việc sử dụng DataLoader nhiều worker phải seed đúng cách, tránh các worker nhận các chuỗi biến đổi trùng nhau ngoài ý muốn.
- **Trực quan và nghe kiểm tra:** lấy mẫu ngẫu nhiên từ từng class/phân nhóm; xem ảnh+mask chồng lớp, nghe waveform đã tăng cường, đọc văn bản sinh ra, vẽ cửa sổ chuỗi, quan sát subgraph.
- **Không làm thay đổi eval:** validation/test không bị “bật nhầm” phép tăng cường ngẫu nhiên; nếu dùng test-time augmentation thì nêu rõ phép gộp dự đoán và chi phí.
- **Không rò rỉ:** augmentation được áp dụng trên từng split sau khi xác định split; không dùng tham số fit từ test để chọn độ mạnh hoặc policy.

Nếu augmentation quá nặng làm giảm tỷ lệ dữ liệu còn đủ thông tin nhãn, cần điều chỉnh tỉ lệ/độ mạnh hoặc thay phép biến đổi, không chỉ tăng số epoch để bù.

## 10. Đánh giá một chính sách augmentation bằng thực nghiệm

### 10.1. Giữ cố định những gì cần giữ

Muốn kết luận augmentation A có ích, nên so sánh ít nhất:

1. **Baseline:** mô hình và pipeline chuẩn không có augmentation A.
2. **+A:** giữ cùng kiến trúc, dữ liệu gốc, split, optimizer, lịch học, batch size, số bước/epoch và protocol metric; thêm A.
3. **Ablation/độ mạnh:** bỏ từng thành phần, thay xác suất và biên độ, kết hợp nhiều augmentation, kiểm tra tương tác.
4. **Độ ổn định:** thực hiện nhiều seed và có thể báo cáo theo nhóm hiếm hoặc phân phối ngoài tập train.

Nếu augmentation làm chi phí mỗi bước tăng, cần so sánh cả **thời gian**, **số bước học**, throughput, RAM/GPU memory và metric sau ngân sách tương đương. Với online augmentation, mỗi epoch có thể sinh biến thể mới nên số mẫu **được xem** không bằng số mẫu gốc; ghi rõ cách tính ngân sách.

### 10.2. Bảng minh họa kết quả giả định

Giả sử một bài toán phân loại ảnh tự nhiên với cùng dữ liệu, 5 seed, cùng số bước, metric chính là macro-F1 trên validation. Các số sau **hoàn toàn giả định** để luyện đọc kết quả:

| Chính sách | Macro-F1 validation ↑ (%) | Thời gian mỗi epoch ↓ (giây) | Nhận xét |
| --- | ---: | ---: | --- |
| Không augmentation | 80,2 ± 0,7 | 24 | Baseline |
| Flip ngang | 81,0 ± 0,6 | 25 | Cải thiện 0,8 điểm phần trăm |
| Flip + brightness nhẹ | **82,1 ± 0,5** | 28 | Cải thiện 1,9 điểm phần trăm |
| Flip + brightness mạnh | 79,8 ± 0,9 | 28 | Độ mạnh lớn có thể gây sai lệch |

Giải thích bảng:

- “82,1 − 80,2 = **1,9 điểm phần trăm**”, không viết “tăng 1,9% tương đối”.
- Kết quả **mean ± SD** của 5 seed không tự động là khoảng tin cậy 95% hoặc bằng chứng chắc chắn có ý nghĩa thống kê.
- Chính sách mạnh cho kết quả kém hơn baseline trong ví dụ; nguyên nhân **cần kiểm tra** bằng mẫu augmented, phân bố đặc trưng, per-class metric và seed, không được kết luận nguyên nhân chỉ từ bảng.
- Thời gian tăng từ 24 lên 28 giây/epoch; khi triển khai tài nguyên hạn chế, cần đánh đổi hiệu quả và throughput.
- Nếu các chính sách được chọn theo validation, **test** phải được giữ độc lập để đánh giá cuối cùng. Không chọn chính sách bằng test rồi công bố test như đánh giá chưa bị can thiệp.

### 10.3. Điều kiện để phép cải thiện đáng tin

Một báo cáo đủ mạnh nên nêu:

| Thành phần | Cần ghi |
| --- | --- |
| Chính sách | Danh sách phép biến đổi, xác suất, độ mạnh, thứ tự và thư viện |
| Phạm vi áp dụng | Train-only, loại nhãn và cách cập nhật nhãn, điều kiện loại bỏ mẫu |
| Dữ liệu | Nguồn, phiên bản, cách chia, group/time split, có/không leakage |
| Mô hình | Kiến trúc, pretrained weights, loss, optimizer, LR và schedule |
| So sánh | Baseline có cùng budget và tuning hợp lý; ablation từng thành phần |
| Đánh giá | Metric chính/phụ, seed, mean/SD hoặc CI, sai số và phân nhóm |
| Tài nguyên | Thời gian thực thi, GPU/CPU, batch, memory, chi phí inference nếu có TTA |

Augmentation có thể cải thiện tổng quát hóa nhưng vẫn làm giảm hiệu quả ở một nhóm quan trọng. Ví dụ, augment ảnh ngẫu nhiên có thể tăng accuracy chung nhưng làm mất tín hiệu từ tổn thương nhỏ; vì vậy nên xem **metric theo nhóm** và kiểm tra những mẫu thất bại thay vì chỉ tối ưu một con số tổng.

## 11. Luyện tập thiết kế policy theo từng miền

Hãy tự quyết định **nên/không nên dùng** từng phép biến đổi, cách xử lý nhãn và cách kiểm tra trước khi đọc phần tự đối chiếu.

### Đề bài

1. **Ảnh:** Bộ dữ liệu phân đoạn đường đi có ảnh RGB và mask pixel. Nhóm muốn dùng flip ngang, crop ngẫu nhiên và color jitter. Hãy cho biết phép nào cần biến đổi mask; khi crop phải kiểm tra điều gì?
2. **Âm thanh:** Mô hình phân loại **nốt nhạc** từ một đoạn waveform. Có nên random pitch shifting rồi giữ nguyên nhãn không? Còn với bài toán phân loại “tiếng vỗ tay” trong môi trường có nhiễu nền?
3. **Văn bản:** Bài toán phân loại đơn hàng “đã thanh toán/chưa thanh toán”. Một phương pháp paraphrase thay “chưa thanh toán” thành “đã thanh toán”. Có thể giữ nhãn cũ không? Nếu bài toán là NER, việc chèn từ còn ảnh hưởng gì?
4. **Chuỗi thời gian:** Dự báo nhiệt độ ngày tiếp theo từ 30 ngày quá khứ. Một phép augmentation lấy đoạn dài 30 ngày có chứa ngày dự báo; giải thích lỗi và cách sửa.
5. **Đồ thị:** Mô hình dự đoán nhãn một đồ thị có/không chu trình. Nhóm muốn xóa ngẫu nhiên 10% cạnh và giữ nhãn. Tại sao phải kiểm tra lại nhãn? Hoán vị chỉ số nút có thay đổi tính chất chu trình không?
6. **Thực nghiệm:** Hai chính sách được so sánh trên 3 seed, nhưng nhóm tạo bản augmented từ dữ liệu gốc **trước khi chia train/test** rồi chia từng bản sao ngẫu nhiên. Vấn đề nào phát sinh? Viết lại quy trình đánh giá tối thiểu.
7. **Triển khai:** Khi chọn chính sách tăng cường chỉ dựa trên accuracy, nhóm bỏ qua throughput huấn luyện và hiệu quả trên nhóm dữ liệu hiếm. Nên bổ sung phép đo nào?

### Tự đối chiếu

1. **Flip và crop** phải áp dụng hình học đồng bộ cho mask; **color jitter** chỉ thay đổi ảnh. Crop không được làm mất toàn bộ vật thể/vùng nhãn quan trọng ngoài quy tắc đã chấp nhận. Khi thay kích thước mask ID lớp, dùng nội suy nearest-neighbor.
2. Với **nốt nhạc**, pitch shift có thể đổi chính nhãn nốt, nên không giữ nhãn cũ trừ khi có phép cập nhật chính xác hoặc cấu trúc nhãn khác. Với “tiếng vỗ tay”, cộng nhiễu nền ở SNR thực tế có thể tăng khả năng chịu ồn, nhưng phải kiểm tra tín hiệu vỗ tay không bị che mất.
3. Không. Phép thay đã đảo nhãn “chưa/đã”. Với NER, chèn/xóa token có thể thay span, độ dài và BIO tags nên phải cập nhật nhãn theo token.
4. Phép augment đã đưa **thông tin tương lai** vào input. Chỉ tạo biến thể từ cửa sổ đã có tại prediction origin, giữ đúng forecast horizon và không fit biến đổi từ validation/test.
5. Xóa cạnh có thể làm mất chu trình nên giữ nhãn sẽ sai; hoán vị nhất quán chỉ đổi cách đánh số nút, không đổi chu trình. Với nhãn theo nút cần hoán vị nhãn tương ứng.
6. Các bản sao của cùng mẫu có thể nằm ở cả train và test, gây **rò rỉ**. Chia dữ liệu gốc theo ID/nhóm/thời gian trước, fit preprocessing từ train, áp dụng random augmentation chỉ trong train, chọn policy theo validation rồi đánh giá test theo giao thức đã chốt. Chạy nhiều seed và báo cáo độ biến thiên.
7. Đo thời gian từng epoch, throughput, bộ nhớ, số bước tới ngưỡng metric, hiệu quả theo lớp/nhóm hiếm và độ ổn định qua seed. Nếu có TTA, báo cáo thêm latency suy luận.

## 12. Checklist thiết kế data augmentation

Trước khi sử dụng một policy trong báo cáo học sâu, xác minh:

- [ ] Nhiệm vụ, ý nghĩa nhãn và các điều kiện bất biến/tương biến đã được định nghĩa rõ.
- [ ] Phép biến đổi phù hợp với biến thiên **có thể xuất hiện khi triển khai**.
- [ ] Không làm mất bằng chứng quan trọng, đảo nghĩa nhãn hoặc tạo dữ liệu vi phạm ràng buộc vật lý/logic.
- [ ] Ảnh–mask/box, âm thanh–timestamp, văn bản–span, chuỗi–horizon, đồ thị–nút/cạnh/nhãn được cập nhật đồng bộ khi cần.
- [ ] Train/validation/test được chia từ dữ liệu gốc trước augmentation, có kiểm soát nhóm, người nói, bệnh nhân, thời gian hoặc thực thể trùng.
- [ ] Random augmentation chỉ áp dụng cho train; đánh giá validation/test có tiền xử lý nhất quán và quy tắc TTA riêng nếu dùng.
- [ ] Seed, thư viện, thứ tự, xác suất và biên độ của các phép biến đổi được lưu cùng run.
- [ ] Có kiểm tra trực quan hoặc tương đương theo loại dữ liệu trên các mẫu gốc và mẫu đã tăng cường.
- [ ] Baseline, ablation, nhiều seed, metric theo nhóm và chi phí tính toán được so sánh trên giao thức công bằng.
- [ ] Kết luận chỉ khẳng định hiệu quả đã được quan sát trên dữ liệu và điều kiện đo đã báo cáo.

**Điểm cốt lõi:** data augmentation là một **giả định có thể kiểm nghiệm về điều gì được phép thay đổi mà vẫn giữ đúng mục tiêu học**. Thiết kế tốt bắt đầu từ đặc tính miền dữ liệu và nhãn, sau đó mới đến hàm biến đổi, mức độ ngẫu nhiên và thử nghiệm. Khi kết hợp đúng chính sách với pipeline không rò rỉ, kiểm soát seed và đánh giá công bằng, kết quả học sâu sẽ có giá trị giải thích và khả năng tái lập cao hơn.
