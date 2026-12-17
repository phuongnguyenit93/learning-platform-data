# Xử lý đối tượng nhỏ, lớp hiếm và nhãn không đầy đủ

Trong bài toán phát hiện và phân đoạn ảnh, mô hình có thể đạt metric tổng thể khá cao nhưng vẫn bỏ sót những đối tượng nhỏ, dự đoán kém ở các lớp hiếm hoặc bị đánh giá sai vì tập nhãn chưa bao phủ hết những gì xuất hiện trong ảnh. Đây là ba vấn đề liên quan nhưng khác nhau: **mất thông tin không gian**, **mất cân bằng dữ liệu/lớp**, và **thiếu hoặc không chắc chắn về nhãn**. Chỉ tăng số epoch hay đổi optimizer thường không giải quyết được nguyên nhân gốc.

Một hệ thống thị giác máy tính cần xác định đúng đơn vị dự đoán, cách gán nhãn, cách lấy mẫu, loss và metric. Đối tượng nhỏ có thể cần độ phân giải cao hơn hoặc đặc trưng đa tỉ lệ; lớp hiếm có thể cần chiến lược sampling/loss phù hợp; nhãn không đầy đủ cần cơ chế ignore, positive-unlabeled learning hoặc quy trình rà soát annotation. Những thay đổi này phải được đánh giá trên dữ liệu tách biệt theo đúng đơn vị độc lập.

Trong module **AI_DEEP_LEARNING**, bài học thuộc chương **Phát hiện và phân đoạn**, nằm trong phạm vi thiết kế, huấn luyện và đánh giá mạng nơ-ron cho dữ liệu ảnh cũng như các miền khác. Trọng tâm ở đây là detection và segmentation, với các nguyên tắc có thể chuyển sang âm thanh, văn bản, chuỗi thời gian hoặc đồ thị khi bài toán có sự kiện nhỏ, lớp hiếm hay nhãn thiếu.

Sau bài học, người học có thể:

- Chẩn đoán vì sao đối tượng nhỏ bị mất khi resize, stride, pooling hoặc gán anchor/point.
- Thiết kế multi-scale features, feature pyramid, crop/tiling và augmentation cho đối tượng nhỏ.
- Đo mất cân bằng ở cấp ảnh, object, pixel và class; phân biệt long-tail với thiếu nhãn.
- Chọn sampling và loss như weighted cross-entropy, focal loss, class-balanced loss một cách có kiểm soát.
- Xử lý vùng chưa gán nhãn bằng ignore regions, masked loss và positive-unlabeled reasoning.
- Đánh giá detection bằng AP theo kích thước/lớp và segmentation bằng IoU/Dice theo lớp.
- Thiết kế thí nghiệm đối chứng, kiểm soát rò rỉ và báo cáo hiệu năng trên nhóm khó.

## 1. Ba vấn đề cần phân biệt

### 1.1. Đối tượng nhỏ: vấn đề về độ phân giải và biểu diễn

Đối tượng nhỏ chiếm ít pixel so với toàn ảnh. Khi ảnh được resize, feature map đi qua nhiều lớp stride 2 hoặc pooling, một vật thể chỉ còn vài vị trí đặc trưng, thậm chí biến mất. Detector có thể không tạo proposal/positive location phù hợp; segmentation model có thể làm mờ biên hoặc bỏ hẳn vùng nhỏ.

Ví dụ, một vật thể rộng 12 pixel trong ảnh gốc 1024 pixel. Nếu resize cạnh dài xuống 256 pixel, vật thể chỉ còn khoảng \(12\times256/1024=3\) pixel. Qua feature map stride 8, kích thước biểu diễn theo lý thuyết chỉ còn \(3/8<1\) ô. Một số thông tin không gian có thể đã bị mất trước khi head dự đoán.

### 1.2. Lớp hiếm: vấn đề về phân phối và tín hiệu học

Lớp hiếm xuất hiện ít hơn đáng kể so với lớp phổ biến. Sự mất cân bằng có thể xảy ra ở nhiều cấp:

- **Image-level:** ít ảnh chứa lớp hiếm.
- **Instance-level:** số object của lớp hiếm thấp, dù ảnh chứa nhiều lớp phổ biến.
- **Pixel-level:** vùng mask của lớp hiếm chiếm tỷ lệ rất nhỏ.
- **Group/domain-level:** lớp hiếm chỉ xuất hiện ở một số thiết bị, môi trường hoặc nguồn dữ liệu.

Nếu tối ưu loss trung bình theo mẫu/pixel, lớp phổ biến có thể chi phối gradient. Accuracy tổng thể có thể cao dù recall của lớp hiếm rất thấp.

### 1.3. Nhãn không đầy đủ: vấn đề về supervision

Nhãn không đầy đủ có nghĩa ảnh có đối tượng nhưng annotation không ghi nhận đầy đủ tất cả đối tượng hoặc pixel. Ví dụ, một ảnh có 4 xe nhưng chỉ 3 xe được gán bounding box. Nếu coi vùng còn lại là background, mô hình bị phạt khi dự đoán đúng đối tượng chưa gán nhãn.

Các trường hợp cần phân biệt:

| Trường hợp | Ý nghĩa | Xử lý thường phù hợp |
| --- | --- | --- |
| Negative/background đã xác minh | Biết chắc vùng không chứa đối tượng cần tìm | Có thể dùng làm negative |
| Unlabeled/unknown | Chưa biết vùng có đối tượng hay không | Ignore hoặc phương pháp PU/weak supervision |
| Annotation bị bỏ sót | Có đối tượng thật nhưng không có nhãn | Bổ sung nhãn, ignore vùng nghi ngờ hoặc PU |
| Nhãn sai (false positive/false negative) | Annotation không phản ánh sự thật | Rà soát, sửa hoặc mô hình hóa noise |
| Mask biên không chính xác | Vùng object có nhãn nhưng biên lệch | Xác định tolerance, uncertainty hoặc quy trình sửa |

**Không đồng nhất “không có annotation” với “background”.** Đây là một trong những nguyên nhân tạo false negative giả trong huấn luyện detector và segmentation.

### 1.4. Vì sao ba vấn đề thường xuất hiện cùng nhau?

Đối tượng nhỏ thường khó gán nhãn và dễ bị bỏ sót. Lớp hiếm thường có ít ví dụ nên annotation cũng thiếu ổn định. Nếu người gán nhãn chỉ đánh dấu những vật thể dễ thấy, các object nhỏ và hiếm có xác suất bị bỏ sót cao hơn. Vì vậy cần phân tích chéo:

- Kích thước object × class.
- Tần suất class × nguồn ảnh/thiết bị.
- Kích thước object × tỷ lệ annotation đầy đủ.
- Pixel count × chất lượng biên mask.

Một kỹ thuật sampling có thể tăng số lần nhìn thấy lớp hiếm nhưng không tự sửa annotation bị thiếu. Một FPN có thể giữ đặc trưng nhỏ nhưng không giải quyết được lớp hiếm. Một loss có ignore mask có thể tránh negative giả nhưng không tạo ra nhãn chính xác cho object chưa biết.

## 2. Đối tượng nhỏ trong detection và segmentation

### 2.1. Tỷ lệ vật thể và quy ước kích thước

Kích thước object có thể được đo bằng diện tích bounding box \(A=w\cdot h\), diện tích mask hoặc kích thước cạnh ngắn. Trong COCO evaluation, phép chia size dùng trường area của annotation; với dataset riêng, cần quy định rõ dùng box area, mask area hay đại lượng khác. Các ngưỡng COCO thường được diễn giải như sau:

| Nhóm | Diện tích theo pixel bình phương |
| --- | ---: |
| Small | \(A<32^2\) |
| Medium | \(32^2\leq A<96^2\) |
| Large | \(A\geq96^2\) |

Đây là quy ước của benchmark, không phải ngưỡng phổ quát cho mọi ảnh. Với ảnh độ phân giải khác hoặc ứng dụng khác, cần phân tích phân phối kích thước và chọn ngưỡng phù hợp. Nên báo metric theo bins kích thước thay vì chỉ một ngưỡng small/large.

### 2.2. Resize và stride có thể xóa thông tin

Nếu đầu vào có chiều \(H\times W\) và backbone tạo feature map stride \(s\), kích thước feature map xấp xỉ:

\[
H_s=\left\lceil\frac{H}{s}\right\rceil,\qquad
W_s=\left\lceil\frac{W}{s}\right\rceil.
\]

Vật thể có cạnh \(d\) pixel có quy mô khoảng \(d/s\) vị trí trên feature map. Đây chỉ là trực giác hình học; receptive field, padding, interpolation và kiến trúc cụ thể còn ảnh hưởng đến thông tin thực sự giữ lại.

Ví dụ, object có cạnh 16 pixel:

| Stride | Kích thước biểu diễn xấp xỉ |
| ---: | ---: |
| 4 | 4 ô |
| 8 | 2 ô |
| 16 | 1 ô |
| 32 | 0.5 ô |

Ở stride lớn, vị trí object có thể không còn được phân biệt tốt. Đối với segmentation, biên và các vùng rất mảnh cũng chịu ảnh hưởng tương tự.

### 2.3. Feature Pyramid Network (FPN)

FPN kết hợp đặc trưng từ nhiều độ phân giải. Một nhánh bottom-up trích xuất feature theo chiều sâu; nhánh top-down đưa thông tin ngữ nghĩa từ tầng sâu về tầng nông; lateral connections kết hợp feature cùng mức:

\[
P_l=\phi_l(C_l)+\operatorname{Upsample}(P_{l+1}),
\]

trong đó \(C_l\) là feature backbone tại stage \(l\), \(\phi_l\) thường là convolution \(1\times1\) để đưa về cùng số kênh; \(P_l\) là feature pyramid sau kết hợp. Một convolution \(3\times3\) có thể được dùng để làm mượt feature sau phép cộng.

~~~mermaid
flowchart TD
    C2["Backbone C2: độ phân giải cao"] --> L2["Lateral 1×1"]
    C3["Backbone C3"] --> L3["Lateral 1×1"]
    C4["Backbone C4"] --> L4["Lateral 1×1"]
    C5["Backbone C5: ngữ nghĩa sâu"] --> L5["Lateral 1×1"]
    L5 --> P5["P5"]
    P5 --> U4["Upsample ×2"]
    L4 --> A4["Kết hợp"]
    U4 --> A4
    A4 --> P4["P4"]
    P4 --> U3["Upsample ×2"]
    L3 --> A3["Kết hợp"]
    U3 --> A3
    A3 --> P3["P3"]
    P3 --> U2["Upsample ×2"]
    L2 --> A2["Kết hợp"]
    U2 --> A2
    A2 --> P2["P2: chi tiết không gian"]
~~~

Pyramid cung cấp feature độ phân giải cao hơn cho object nhỏ và feature ngữ nghĩa mạnh hơn cho object lớn. Detector như Faster R-CNN/FPN, RetinaNet hoặc các biến thể anchor-free có thể dự đoán ở nhiều mức. Segmentation decoder cũng có thể kết hợp skip features ở nhiều độ phân giải.

FPN không tự đảm bảo phát hiện được object nhỏ. Cần kiểm tra:

- Mức pyramid nào nhận positive object theo kích thước?
- Stride nhỏ nhất có đủ độ phân giải không?
- Anchor sizes/point assignment có phù hợp phân phối box không?
- Feature map có đủ receptive field và ngữ nghĩa không?
- Memory/latency có chấp nhận được khi tăng độ phân giải?

### 2.4. Tăng độ phân giải đầu vào

Tăng kích thước ảnh có thể giữ object nhỏ ở nhiều pixel hơn. Tuy nhiên, nếu tăng mỗi chiều lên hệ số \(r\), số pixel tăng xấp xỉ \(r^2\). Ví dụ từ 640×640 lên 1280×1280 làm số pixel tăng 4 lần; activation memory và FLOPs có thể tăng đáng kể.

Có thể thử:

- Tăng resolution toàn ảnh.
- Multi-scale training: lấy mẫu kích thước đầu vào trong một khoảng xác định.
- Test-time multi-scale: suy luận ở nhiều scale rồi hợp nhất dự đoán; tăng chi phí inference.
- Crop/tiling: chia ảnh lớn thành các vùng nhỏ có overlap.

Phải đánh giá cùng một quy tắc inference khi so sánh các mô hình; không dùng multi-scale test cho một mô hình nhưng chỉ single-scale cho baseline nếu mục tiêu là so kiến trúc thuần túy.

### 2.5. Crop và tiling

Crop tập trung vào vùng có khả năng chứa object nhỏ, giúp object chiếm nhiều pixel hơn. Nhưng cần xử lý box/mask khi cắt:

1. Chuyển tọa độ box sang hệ tọa độ crop.
2. Clip box vào biên crop.
3. Tính phần diện tích còn lại so với box gốc.
4. Quy định ngưỡng giữ/drop box; không giữ box có diện tích còn lại quá nhỏ hoặc sai hình học.
5. Nếu crop cắt object nhưng không gán nhãn phần còn lại, cần ignore vùng đó để tránh negative giả.

Tiling chia ảnh thành patch có thể có overlap. Khi inference, box từ các tile phải được chuyển về tọa độ ảnh gốc rồi hợp nhất bằng NMS/weighted box fusion phù hợp. Segmentation cần ghép logits/mask với vùng overlap bằng một quy tắc nhất quán, ví dụ weighted averaging ở vùng biên.

**Nguy cơ leakage:** nếu các tile/crop từ cùng ảnh gốc nằm ở cả train và test, mô hình có thể ghi nhớ nền/đối tượng và metric bị lạc quan. Hãy chia theo ảnh gốc, video, bệnh nhân hoặc group trước khi tạo tile.

## 3. Lớp hiếm và long-tail distribution

### 3.1. Đo mức mất cân bằng

Với \(C\) lớp và \(n_c\) mẫu của lớp \(c\), tỷ lệ lớp:

\[
p_c=\frac{n_c}{\sum_{j=1}^{C}n_j}.
\]

Imbalance ratio có thể được định nghĩa:

\[
\operatorname{IR}=\frac{\max_c n_c}{\min_{c:n_c>0}n_c}.
\]

IR lớn cho thấy chênh lệch tần suất giữa lớp phổ biến và lớp hiếm. Tuy nhiên, một con số IR không mô tả đầy đủ khó khăn: class hiếm có thể dễ phân biệt, còn class phổ biến có thể rất đa dạng hoặc nhiều nhãn nhiễu.

Đối với detection, cần đếm **instances theo class**, số ảnh chứa class và số positive matches theo anchor/point. Đối với segmentation, cần đếm pixel theo class, số ảnh có class và số connected components/instances nếu tác vụ cần instance-level.

### 3.2. Image frequency và instance frequency khác nhau

Một ảnh có thể chứa nhiều object cùng lớp. Lấy mẫu ảnh có chứa class hiếm không bảo đảm số instance hiếm cân bằng, nhất là khi mỗi ảnh có số lượng object rất khác nhau. Ngược lại, sampling theo instance có thể làm một số ảnh chứa nhiều object được lặp quá thường xuyên.

Nên lưu ít nhất:

- Số ảnh chứa mỗi lớp.
- Tổng số instance mỗi lớp.
- Phân phối số instance trên ảnh.
- Diện tích/độ dài cạnh box hoặc mask theo lớp.
- Tỷ lệ annotation đầy đủ theo lớp và nguồn.

### 3.3. Pixel imbalance trong segmentation

Trong segmentation, background có thể chiếm phần lớn pixel. Cross-entropy trung bình pixel có thể tối ưu tốt cho background nhưng bỏ sót các vùng nhỏ. Ví dụ, nếu foreground chiếm 1% pixel, mô hình dự đoán toàn background vẫn có pixel accuracy 99%, dù IoU foreground bằng 0.

Các metric như per-class IoU, Dice, macro average và recall theo lớp giúp nhìn rõ hơn. Weighted average theo pixel có thể vẫn bị lớp phổ biến chi phối; vì vậy báo cả macro/per-class metrics.

### 3.4. Phân biệt long-tail với annotation thiếu

Một lớp có ít nhãn có thể vì:

- Thực sự ít xuất hiện trong thế giới dữ liệu.
- Quy trình thu thập lấy mẫu chưa đại diện.
- Người gán nhãn thường bỏ qua lớp đó.
- Lớp khó nhận dạng hoặc bị nhầm với lớp khác.

Sampling/loss reweighting chỉ thay đổi cách học từ nhãn hiện có; nó không tạo ra nhãn chính xác cho các mẫu chưa được annotate. Trước khi áp dụng loss cho lớp hiếm, cần audit annotation và đo coverage.

## 4. Sampling và augmentation cho lớp hiếm

### 4.1. Image-level oversampling

Oversampling tăng xác suất chọn ảnh chứa lớp hiếm trong mỗi epoch. Có thể dùng sampler với trọng số theo ảnh:

\[
w_i=\sum_{c\in\mathcal{C}(i)}\alpha_c,
\]

trong đó \(\mathcal{C}(i)\) là tập lớp xuất hiện trong ảnh \(i\), \(\alpha_c\) là trọng số lớp. Một cách khác là dùng trọng số dựa trên tần suất nghịch đảo:

\[
\alpha_c=\frac{1}{(n_c+\epsilon)^\gamma},
\quad \gamma\in[0,1].
\]

Không nên cộng trọng số lớp một cách máy móc nếu ảnh chứa nhiều lớp hiếm vì ảnh đó có thể bị lấy quá thường xuyên. Có thể dùng trọng số trung bình theo các lớp xuất hiện, clipping trọng số cực lớn hoặc thiết kế sampler theo mục tiêu instance.

Oversampling có thể khiến mô hình nhìn đi nhìn lại một số ảnh ít ỏi, tăng overfitting. Hãy kết hợp augmentation hợp lệ, theo dõi train/validation theo lớp và thử mức sampling vừa phải.

### 4.2. Class-aware sampling

Class-aware sampling trước tiên chọn lớp theo phân phối mục tiêu, sau đó chọn ảnh/instance chứa lớp đó. Cách này hữu ích khi cần bảo đảm mỗi batch có cơ hội nhìn thấy lớp hiếm. Nhưng với ảnh nhiều nhãn, một ảnh được chọn cho lớp hiếm vẫn mang theo các lớp phổ biến; cần xác định ảnh đó có được lặp nhiều lần hay không.

Một sampler cần bảo đảm:

- Không làm rò rỉ ảnh giữa train và validation/test.
- Không tạo batch chỉ có một lớp nếu loss/BatchNorm cần đa dạng.
- Có kiểm soát tần suất lặp của ảnh.
- Ghi rõ phân phối sampling thực tế, không chỉ phân phối lớp mục tiêu.

### 4.3. Copy-paste và instance augmentation

Copy-paste lấy object đã annotate từ một ảnh và ghép vào ảnh khác, đồng thời chuyển box/mask tương ứng. Có thể tăng số lần quan sát object hiếm hoặc object nhỏ. Nhưng augmentation phải giữ tính hợp lý:

- Tách object theo mask/box đủ chính xác.
- Chọn vị trí/scale không tạo tình huống phi thực tế quá mức.
- Xử lý occlusion và thứ tự lớp đúng.
- Cập nhật annotation cho cả object nguồn, object được paste và vùng bị che.
- Không paste qua biên crop rồi để box/mask không khớp.

Copy-paste không nên dùng với object bị cắt thiếu annotation nếu không biết vùng paste có che đối tượng khác chưa gán nhãn. Cần lưu nguồn ảnh và bảo đảm các ảnh nguồn đều thuộc train.

### 4.4. Augmentation dành cho object nhỏ

Các phép biến đổi có thể hữu ích:

- Scale jitter và random resize để object xuất hiện ở nhiều kích thước.
- Crop có điều kiện giữ object nhỏ.
- Mosaic/mixup/copy-paste tùy detector và cách cập nhật nhãn.
- Điều chỉnh contrast/brightness hoặc noise nếu phù hợp nguồn ảnh.
- Augmentation hình học đồng bộ cho ảnh, box và mask.

Tránh biến đổi làm mất object nhỏ: crop cắt hết object, resize xuống dưới độ phân giải có thể nhận dạng, blur quá mạnh hoặc phép biến dạng làm sai hình dạng. Nên thống kê tỷ lệ object còn lại sau augmentation, tỷ lệ box bị drop và tỷ lệ ảnh không còn positive.

### 4.5. Weighted sampling có thể làm thay đổi prior

Oversampling làm phân phối lớp trong minibatch khác phân phối triển khai. Điều này có thể cải thiện recall lớp hiếm nhưng làm xác suất dự đoán lệch calibration. Nếu cần xác suất phản ánh prevalence thực tế, hãy đánh giá calibration trên tập validation đại diện và cân nhắc prior correction/calibration sau huấn luyện.

Không nên áp dụng đồng thời oversampling mạnh, class weights rất lớn và focal loss mà không có thí nghiệm ablation. Các cơ chế này có thể cộng dồn, khiến mô hình quá ưu tiên lớp hiếm và làm tăng false positives.

### 4.6. Ví dụ image-level sampling cho dữ liệu nhiều nhãn

Với dataset nhiều nhãn, một ảnh có thể chứa nhiều lớp. Đoạn mã dưới đây tạo trọng số ảnh bằng trung bình trọng số của các lớp hiện diện:

~~~python
import torch
from torch.utils.data import WeightedRandomSampler

# image_labels: multi-hot tensor [N, C], chỉ thống kê trên TRAIN.
image_labels = image_labels.float()
class_counts = image_labels.sum(dim=0).clamp_min(1.0)
class_weights = class_counts.rsqrt()
class_weights = class_weights / class_weights.mean()

sample_weights = torch.ones(
    image_labels.shape[0], dtype=torch.float64
)
has_labels = image_labels.sum(dim=1) > 0
sample_weights[has_labels] = (
    image_labels[has_labels] * class_weights
).sum(dim=1).div(
    image_labels[has_labels].sum(dim=1)
).double()

sampler = WeightedRandomSampler(
    weights=sample_weights,
    num_samples=len(sample_weights),
    replacement=True,
)
# DataLoader(dataset, batch_size=..., sampler=sampler)
~~~

Đây là heuristic ở **cấp ảnh**, không bảo đảm số instance từng lớp được cân bằng. Ảnh chứa nhiều lớp hiếm có thể nhận trọng số lớn; ảnh không có nhãn được giữ trọng số 1 như negative images. Cần xem histogram số lần lấy mẫu theo class/ảnh sau khi sampler chạy và so sánh với phân phối triển khai.

### 4.7. Chuyển box khi crop

Ví dụ hàm chuyển tọa độ box sang crop, clip box ở biên và lọc object có phần diện tích còn lại quá nhỏ:

~~~python
import torch

def boxes_in_crop(boxes, crop_xyxy, min_visible=0.3):
    # boxes: [N, 4] theo xyxy; crop_xyxy = (x0, y0, x1, y1).
    x0, y0, x1, y1 = crop_xyxy
    crop_area = max(0.0, x1 - x0) * max(0.0, y1 - y0)
    if crop_area <= 0:
        raise ValueError("Crop có diện tích không hợp lệ.")

    clipped = boxes.clone()
    clipped[:, 0::2] = clipped[:, 0::2].clamp(x0, x1)
    clipped[:, 1::2] = clipped[:, 1::2].clamp(y0, y1)

    original_wh = (boxes[:, 2:] - boxes[:, :2]).clamp_min(0)
    clipped_wh = (clipped[:, 2:] - clipped[:, :2]).clamp_min(0)
    original_area = original_wh.prod(dim=1).clamp_min(1e-8)
    clipped_area = clipped_wh.prod(dim=1)
    visible_fraction = clipped_area / original_area
    keep = (clipped_area > 0) & (visible_fraction >= min_visible)

    translated = clipped[keep].clone()
    translated[:, 0::2] -= x0
    translated[:, 1::2] -= y0
    return translated, keep
~~~

Hàm chỉ xử lý box axis-aligned, giả định tọa độ đầu vào đúng và crop nằm trong ảnh. Nếu box bị cắt nhưng object vẫn còn trong crop mà bị drop khỏi annotation, cần đánh dấu vùng liên quan là ignore hoặc có quy tắc rõ ràng để tránh negative giả. Với mask, cần crop mask đồng bộ rồi xác định lại object còn tồn tại.

## 5. Loss cho mất cân bằng lớp

### 5.1. Weighted cross-entropy

Với phân loại \(C\) lớp, cross-entropy có trọng số:

\[
\mathcal{L}_{\mathrm{WCE}}
=-\frac{1}{N}\sum_{i=1}^{N}
w_{y_i}\log p_{i,y_i}.
\]

Trọng số \(w_c\) tăng đóng góp của lớp hiếm. Một cách khởi tạo là nghịch đảo tần suất hoặc inverse square root frequency, sau đó chuẩn hóa để tránh scale loss thay đổi quá lớn.

Ví dụ PyTorch cho segmentation logits shape `[B,C,H,W]`:

~~~python
import torch
import torch.nn.functional as F

# class_weights: tensor [C], được xác định từ TRAIN split.
# targets: [B,H,W], giá trị lớp trong [0, C-1], ignore_index=255.
loss = F.cross_entropy(
    logits,
    targets.long(),
    weight=class_weights.to(logits.device),
    ignore_index=255,
)
~~~

Trọng số phải được tính từ train, không dùng nhãn validation/test để chọn trọng số. Khi dùng reduction `mean` với class weights, PyTorch chuẩn hóa theo tổng trọng số của các phần tử hợp lệ; hãy đọc đúng reduction semantics khi tự tính metric/loss toàn tập.

### 5.2. Focal loss

Focal loss giảm trọng số các ví dụ dễ và tập trung vào ví dụ khó. Với xác suất đúng lớp \(p_t\):

\[
\boxed{
\mathcal{L}_{\mathrm{focal}}
=-\alpha_t(1-p_t)^\gamma\log(p_t)
}.
\]

Trong đó \(\gamma\geq0\) điều khiển mức giảm trọng số ví dụ dễ; \(\alpha_t\) có thể cân bằng lớp. Khi \(\gamma=0\), focal loss trở về cross-entropy có trọng số \(\alpha_t\). Với object detection dense như RetinaNet, focal loss thường được áp dụng cho phân loại anchor/point, vì số lượng negative locations rất lớn so với positive.

Ví dụ tính focal loss nhị phân ổn định số:

~~~python
import torch
import torch.nn.functional as F


def binary_focal_loss_with_logits(
    logits, targets, alpha=0.25, gamma=2.0, reduction="mean"
):
    targets = targets.to(dtype=logits.dtype)
    bce = F.binary_cross_entropy_with_logits(
        logits, targets, reduction="none"
    )
    probabilities = torch.sigmoid(logits)
    p_t = probabilities * targets + (
        1.0 - probabilities
    ) * (1.0 - targets)
    alpha_t = alpha * targets + (1.0 - alpha) * (
        1.0 - targets
    )
    loss = alpha_t * (1.0 - p_t).pow(gamma) * bce

    if reduction == "mean":
        return loss.mean()
    if reduction == "sum":
        return loss.sum()
    if reduction == "none":
        return loss
    raise ValueError("reduction không hợp lệ.")
~~~

Đoạn code trên là focal loss **nhị phân** cho logits và targets cùng shape; nó chưa phải toàn bộ loss của một detector. Với dense detection, cần xử lý anchor/point labels, ignore states và chuẩn hóa theo số positive (hoặc quy tắc của thuật toán) đúng như kiến trúc.

### 5.3. Focal loss cho phân loại đa lớp

Với softmax probability \(p_{i,c}\) và nhãn \(y_i\), có thể dùng:

\[
\mathcal{L}_{\mathrm{focal,CE}}
=-\frac{1}{N}\sum_i
\alpha_{y_i}(1-p_{i,y_i})^\gamma
\log p_{i,y_i}.
\]

Trong bài toán multi-label, mỗi lớp có sigmoid riêng và có thể áp dụng focal loss theo từng nhãn. Không thay thế softmax bằng sigmoid hoặc ngược lại nếu kiến trúc/nhãn không tương ứng.

### 5.4. Class-balanced loss theo effective number

Một cách xác định trọng số là dùng effective number của mẫu:

\[
E_{n_c}=\frac{1-\beta^{n_c}}{1-\beta},
\qquad
w_c=\frac{1-\beta}{1-\beta^{n_c}},
\]

với \(0\leq\beta<1\). Ý tưởng là những mẫu cùng lớp có thể có vùng thông tin trùng lặp; tăng số mẫu không nhất thiết tăng lượng thông tin độc lập tuyến tính. Khi \(\beta\) gần 1, trọng số phản ánh rõ hơn mức hiếm nhưng có thể trở nên lớn; cần chuẩn hóa và kiểm tra độ ổn định.

Đây là một lựa chọn loss reweighting, không tự giải quyết nhãn thiếu hoặc lỗi annotation. Nếu lớp hiếm có nhiều nhãn sai, tăng trọng số có thể khuếch đại gradient sai.

### 5.5. Dice loss và IoU loss trong segmentation

Với dự đoán xác suất mask \(p_i\) và ground-truth \(y_i\), Dice score dạng mềm:

\[
\operatorname{Dice}
=\frac{2\sum_i p_i y_i+\epsilon}
{\sum_i p_i+\sum_i y_i+\epsilon},
\qquad
\mathcal{L}_{\mathrm{Dice}}=1-\operatorname{Dice}.
\]

Dice/IoU loss tập trung vào overlap và ít bị chi phối trực tiếp bởi số pixel background như pixel accuracy. Tuy nhiên, với lớp không xuất hiện trong batch, mẫu số và cách xử lý empty mask cần được quy định. Có thể kết hợp Dice với cross-entropy để giữ tín hiệu pixel-wise.

Ví dụ soft Dice cho một lớp:

~~~python
import torch

def soft_dice_loss(logits, targets, eps=1e-6):
    # logits: [B, 1, H, W]; targets: [B, H, W] dạng 0/1.
    probabilities = torch.sigmoid(logits[:, 0])
    targets = targets.float()
    intersection = (probabilities * targets).sum()
    denominator = probabilities.sum() + targets.sum()
    dice = (2.0 * intersection + eps) / (denominator + eps)
    return 1.0 - dice
~~~

Đây là Dice gộp toàn batch và không có ignore mask. Với nhiều lớp, cần tính theo từng lớp rồi quy định macro/weighted average. Nếu có pixel ignore, loại chúng khỏi cả intersection và denominator.

### 5.6. Không tăng trọng số lớp theo công thức máy móc

Trọng số nghịch đảo tần suất có thể quá lớn với lớp cực hiếm. Các cách ổn định gồm:

- Inverse square-root frequency thay vì inverse frequency.
- Clip trọng số vào một khoảng xác định.
- Chuẩn hóa mean weight về 1.
- Dùng class-balanced effective number.
- Kết hợp sampling nhẹ với loss weighting nhẹ.
- Theo dõi gradient norm và per-class precision/recall.

Chọn trọng số bằng validation hoặc quy tắc xác định trên train; không điều chỉnh bằng test. Cần kiểm tra false positives, vì tăng recall lớp hiếm thường có thể làm precision giảm.

## 6. Nhãn không đầy đủ trong detection

### 6.1. Background chỉ là negative khi đã xác minh

Trong detector one-stage, các anchor/point không match ground-truth thường được gán background. Nếu annotation thiếu object, vị trí tương ứng có thể bị gán negative sai. Detector sau đó bị phạt khi dự đoán một object thật nhưng chưa được annotate.

Một trạng thái nhãn hữu ích là:

- **Positive:** được match với object đã gán nhãn.
- **Negative:** đã xác minh là background hoặc không chứa object mục tiêu.
- **Ignore/unknown:** không đủ thông tin để xem là positive hay negative.

Vùng ignore không tham gia classification loss (và thường không tham gia regression loss). Cần định nghĩa rõ quy tắc ignore theo annotation protocol, không gán ignore tùy tiện để che các false positive.

### 6.2. Ignore regions

Nếu annotation có vùng không đáng tin hoặc vùng crowd, có thể đánh dấu bằng polygon/box và bỏ qua các prediction nằm đủ nhiều trong vùng đó theo một quy tắc overlap. Với segmentation, có thể dùng ignore label cho pixel chưa xác minh.

Ví dụ loss segmentation:

~~~python
import torch.nn.functional as F

loss = F.cross_entropy(
    segmentation_logits,  # [B, C, H, W]
    target_mask.long(),    # [B, H, W]
    ignore_index=255,
)
~~~

Các pixel có nhãn 255 không đóng góp vào cross-entropy. Nhưng `ignore_index` không tự biết vùng nào thiếu nhãn; dataset loader phải gán đúng mã ignore cho pixel unknown theo annotation protocol.

### 6.3. Matching detection và vùng không xác minh

Với detector dựa trên anchor, quy trình điển hình:

1. Tính IoU giữa anchors và ground-truth boxes đã xác minh.
2. Gán positive cho anchors có overlap đủ cao hoặc được ép match theo quy tắc.
3. Gán negative cho anchors có overlap thấp **và nằm ngoài vùng ignore**.
4. Gán ignore cho anchors trong khoảng IoU trung gian hoặc vùng chưa xác minh theo thuật toán.
5. Chỉ tính box regression loss trên positives.

Với anchor-free detector, logic tương tự được thực hiện trên points/cells: positive assignment vào object, negative chỉ ở vị trí được xác nhận và ignore ở vùng không có supervision đáng tin.

Ngưỡng IoU, center sampling và assignment khác nhau giữa các detector; không có một bộ ngưỡng dùng chung. Cần tuân theo định nghĩa của kiến trúc và ghi rõ khi thay đổi.

Ví dụ khái quát cho detector có một trạng thái mỗi anchor: 1 là positive, 0 là negative đã xác minh, -1 là ignore:

~~~python
import torch.nn.functional as F

# cls_logits: [N, A] binary logits
# cls_targets: [N, A] với giá trị 0/1
# anchor_state: [N, A] với giá trị -1/0/1
valid = anchor_state >= 0
classification_map = F.binary_cross_entropy_with_logits(
    cls_logits,
    cls_targets.float(),
    reduction="none",
)
classification_loss = (
    classification_map * valid
).sum() / valid.sum().clamp_min(1)

positive = anchor_state == 1
if positive.any():
    box_loss = F.smooth_l1_loss(
        box_predictions[positive],
        box_targets[positive],
        reduction="sum",
    ) / positive.sum().clamp_min(1)
else:
    box_loss = box_predictions.sum() * 0.0
~~~

Đây là pseudocode minh họa cho một logit nhị phân mỗi anchor; detector đa lớp hoặc multi-label cần điều chỉnh shape và mask theo class. `anchor_state` phải được tạo bởi matching protocol có căn cứ. Không thể xác định ignore state chỉ từ score dự đoán của mô hình sau khi xem kết quả.

### 6.4. Partial annotation và positive-unlabeled learning

Trong **positive-unlabeled (PU) learning**, ta có positive labels được xác nhận và một tập unlabeled chưa biết nhãn. Unlabeled không được mặc định là negative. Mục tiêu là học từ positive cùng phân phối unlabeled với giả định lấy mẫu/SCAR hoặc các điều kiện khác được nêu rõ.

Với detection/segmentation, PU phức tạp hơn phân loại toàn ảnh vì nhãn là spatial instances/pixels, các object có thể chồng lấp và sampling annotation không đồng đều. Một số hướng xử lý:

- Ignore các vùng không annotate nếu không thể xác minh background.
- Dùng positive-unlabeled risk estimator khi có giả định về cơ chế gán nhãn.
- Dùng teacher/pseudo-labeling để đề xuất object chưa gán nhãn, sau đó lọc và xác minh.
- Dùng quy trình human-in-the-loop để bổ sung annotation cho các vùng mô hình không chắc chắn.

Không thể suy ra xác suất object chưa gán nhãn chỉ từ việc không có box. Nếu cơ chế annotation ưu tiên object lớn/dễ thấy, giả định positive được lấy ngẫu nhiên có thể không đúng; cần phân tích bias của quy trình gán nhãn.

## 7. Nhãn không đầy đủ trong segmentation

### 7.1. Pixel không được gán nhãn phải có trạng thái rõ ràng

Trong semantic segmentation, mỗi pixel thường có nhãn lớp. Nhưng với annotation không đầy đủ, một số pixel có thể là:

- Foreground đã xác minh.
- Background đã xác minh.
- Unknown/unlabeled.
- Ignore do biên không chắc chắn, vùng che khuất hoặc chất lượng ảnh kém.

Nếu unknown bị gán thành background, mô hình học một tín hiệu sai có hệ thống. Một giải pháp là tạo target mask có giá trị ignore riêng và loại pixel đó khỏi loss, metric trong train/validation theo protocol đã xác định.

### 7.2. Masked cross-entropy

Với mask hợp lệ \(m_i\in\{0,1\}\), loss có thể viết:

\[
\mathcal{L}_{\mathrm{masked}}
=\frac{\sum_i m_i\,\ell_i}
{\sum_i m_i+\epsilon},
\]

trong đó \(\ell_i\) là cross-entropy tại pixel \(i\). Mẫu số là số pixel được xác minh, không phải tổng số pixel nếu có ignore.

PyTorch có thể dùng `ignore_index`:

~~~python
import torch.nn.functional as F

IGNORE = 255
loss = F.cross_entropy(
    logits,                 # [B, C, H, W]
    target.long(),          # [B, H, W]
    ignore_index=IGNORE,
    reduction="mean",
)
~~~

Nếu một batch toàn pixel ignore, cần xử lý trường hợp không có pixel hợp lệ theo đúng phiên bản framework và quy tắc training của dự án; không để loss NaN hoặc coi batch đó là background. Có thể bỏ batch khỏi optimizer step nếu không có supervision hợp lệ.

### 7.3. Masked Dice loss

Với \(m_i\) là mask hợp lệ:

\[
\operatorname{Dice}_{m}
=\frac{2\sum_i m_i p_i y_i+\epsilon}
{\sum_i m_i p_i+\sum_i m_i y_i+\epsilon}.
\]

Ví dụ:

~~~python
def masked_binary_dice_loss(logits, targets, valid_mask, eps=1e-6):
    # logits, targets, valid_mask: [B, H, W]
    probabilities = torch.sigmoid(logits)
    valid = valid_mask.to(dtype=probabilities.dtype)
    targets = targets.to(dtype=probabilities.dtype)

    intersection = (valid * probabilities * targets).sum()
    pred_sum = (valid * probabilities).sum()
    target_sum = (valid * targets).sum()
    dice = (2.0 * intersection + eps) / (
        pred_sum + target_sum + eps
    )
    return 1.0 - dice
~~~

Mask hợp lệ phải có cùng shape và chỉ đánh dấu những pixel được xác minh. Hàm trên gộp toàn batch; nếu muốn macro theo ảnh hoặc theo lớp, cần tính từng đơn vị rồi lấy trung bình theo quy tắc được công bố. Với batch không có pixel hợp lệ, nên kiểm tra `valid.sum()` và bỏ qua loss/step thay vì xem epsilon là supervision.

### 7.4. Biên mask không chắc chắn

Biên object thường khó xác định do blur, độ phân giải thấp, occlusion hoặc bản chất nhãn mơ hồ. Một số cách:

- Dùng vùng boundary tolerance khi đánh giá nếu benchmark cho phép.
- Đánh dấu dải biên uncertain là ignore trong training nếu annotation protocol quy định.
- Dùng soft labels hoặc probabilistic masks khi có người gán nhãn cung cấp mức đồng thuận/uncertainty.
- Dùng loss boundary-aware nhưng chỉ khi biên tham chiếu đủ tin cậy.

Không tự mở rộng ignore band chỉ để tăng metric. Nếu metric dùng tolerance, phải ghi rõ độ rộng pixel hoặc quy tắc matching; nếu không, so sánh với benchmark khác sẽ không còn cùng định nghĩa.

### 7.5. Scribble, point và weak labels

Không phải segmentation dataset nào cũng có full masks. Có thể chỉ có scribbles, points, bounding boxes hoặc image-level labels. Những dạng supervision này không cho phép coi toàn bộ pixel chưa gán là background.

Các chiến lược có thể gồm:

- **Partial cross-entropy:** tính loss tại pixel có nhãn.
- **Seed expansion/region propagation:** lan truyền nhãn từ scribble theo feature/affinity.
- **Consistency regularization:** yêu cầu dự đoán nhất quán dưới augmentation, nhưng cần tránh xác nhận sai lặp lại.
- **Pseudo-mask:** teacher đề xuất vùng, lọc confidence/shape và đưa vào train với trọng số thấp hơn.
- **Box-supervised segmentation:** dùng ràng buộc bên trong/ngoài box và prior hình dạng, không giả định box là mask chính xác.

Mỗi phương pháp dựa trên giả định khác nhau; cần tách metric trên pixel đã xác minh với metric trên full masks của một tập test được annotate đầy đủ.

## 8. Pseudo-labeling và teacher-student

### 8.1. Quy trình cơ bản

Pseudo-labeling dùng mô hình teacher để đề xuất nhãn cho dữ liệu chưa gán nhãn:

1. Huấn luyện teacher trên tập có nhãn đã xác minh.
2. Chạy teacher trên tập unlabeled.
3. Chọn dự đoán theo confidence, kích thước, consistency hoặc điều kiện hình học.
4. Gán pseudo-label với trạng thái/weight thể hiện độ tin cậy.
5. Huấn luyện student trên dữ liệu có nhãn thật và pseudo-label.
6. Đánh giá trên tập test có nhãn thật, độc lập.

~~~mermaid
flowchart TD
    A["Tập có nhãn xác minh"] --> B["Huấn luyện teacher"]
    U["Tập unlabeled"] --> C["Teacher dự đoán"]
    B --> C
    C --> D["Lọc pseudo-label + ignore uncertain"]
    D --> E["Train student: ground truth + pseudo-label"]
    A --> E
    E --> F["Đánh giá trên test annotate đầy đủ"]
~~~

### 8.2. Threshold theo lớp và theo kích thước

Một ngưỡng confidence chung có thể loại bỏ hầu hết dự đoán của lớp hiếm nếu teacher vốn ít tự tin với lớp đó. Có thể dùng threshold theo lớp, nhưng phải chọn bằng validation hoặc quy tắc dựa trên train; không chọn từ test. Với object nhỏ, confidence thường thấp hơn do tín hiệu ít pixel; ngưỡng theo kích thước có thể hữu ích nhưng cũng dễ đưa false positives vào pseudo-label.

Nên theo dõi:

- Số pseudo instances theo class và size bin.
- Precision ước lượng trên một tập pseudo-label được audit thủ công.
- Tỷ lệ box/mask bị lọc và tỷ lệ ignore.
- Độ thay đổi giữa các vòng teacher/student.

### 8.3. Confirmation bias và nhiễu tích lũy

Teacher sai có thể tạo pseudo-label sai; student học theo pseudo-label rồi tạo thêm dự đoán sai có confidence cao. Đây là confirmation bias. Các biện pháp giảm rủi ro:

- Bắt đầu từ teacher đủ tốt và tập nhãn có chất lượng.
- Dùng confidence threshold nhưng không coi confidence là độ đúng tuyệt đối.
- Giữ một tập validation được annotate đầy đủ.
- Gán weight thấp hơn cho pseudo-label so với ground truth.
- Dùng consistency giữa nhiều augmentation/model hoặc temporal consistency nếu phù hợp.
- Kiểm tra thủ công một mẫu pseudo-label theo class/size/domain.

Không được dùng pseudo-label tạo từ test để đưa ngược vào train nếu sau đó vẫn báo test đó như đánh giá độc lập.

### 8.4. Exponential moving average teacher

Một teacher có thể được cập nhật bằng EMA từ student weights:

\[
\theta_{\mathrm{teacher}}
\leftarrow
\mu\theta_{\mathrm{teacher}}
+(1-\mu)\theta_{\mathrm{student}},
\quad 0\leq\mu<1.
\]

EMA làm teacher ít dao động hơn theo từng optimizer step, nhưng không tự sửa bias hoặc annotation noise. Cần quy định cách cập nhật buffers như BatchNorm và cách đồng bộ giữa các rank; không chỉ cập nhật trainable parameters mà bỏ qua running statistics nếu inference phụ thuộc chúng.

## 9. Đánh giá detection cho object nhỏ và lớp hiếm

### 9.1. IoU và matching

Với hai bounding boxes \(A,B\):

\[
\operatorname{IoU}(A,B)
=\frac{|A\cap B|}{|A\cup B|}.
\]

Một prediction thường được ghép với ground truth cùng lớp theo IoU threshold và thứ tự confidence. Prediction được match có thể là true positive; prediction không match là false positive; ground truth không có prediction match là false negative. Quy tắc xử lý duplicate predictions, crowd/ignore regions và class-specific matching phải theo evaluator.

### 9.2. AP và mAP

Average Precision (AP) là diện tích dưới precision-recall curve theo quy ước interpolation/sampling của benchmark. Với nhiều lớp, mAP thường là trung bình AP theo lớp:

\[
\operatorname{mAP}=\frac{1}{C}\sum_{c=1}^{C}\operatorname{AP}_c.
\]

Với COCO-style evaluation, AP được trung bình qua nhiều IoU thresholds từ 0.50 đến 0.95, bước 0.05; AP50 và AP75 báo ở các ngưỡng riêng. Cần nêu đúng protocol vì VOC-style AP và COCO AP có khác biệt.

### 9.3. AP theo kích thước

COCO báo AP-small, AP-medium, AP-large. Đây là cách quan sát trực tiếp hiệu năng theo kích thước, giúp phát hiện trường hợp mAP tổng thể tốt nhưng object nhỏ kém. Cần xem thêm recall theo size và per-class AP vì một lớp hiếm thường cũng có object nhỏ.

Metric small-object phụ thuộc annotation và độ phân giải. Box chỉ lệch vài pixel có thể làm IoU giảm mạnh khi object rất nhỏ; do đó cần audit box quality và báo phân phối diện tích.

### 9.4. Per-class AP và macro/weighted summaries

Với lớp hiếm, mAP trung bình theo lớp có thể nhạy với AP thấp ở một vài lớp; weighted AP theo tần suất có thể che khuất chúng. Báo:

- AP từng lớp, số ground-truth instances và số ảnh chứa lớp.
- Macro mAP và AP weighted nếu có lý do.
- Recall theo class và size bin.
- False positives theo class và nguồn/domain.
- Khoảng tin cậy/biến thiên theo seed hoặc bootstrap theo ảnh/group.

Không tính AP cho lớp không có ground-truth trong split rồi mặc định là 0 hoặc bỏ qua mà không ghi rõ. Cần tuân theo benchmark evaluator và báo những lớp không đủ support.

### 9.5. Đánh giá khi annotation chưa đầy đủ

Nếu test ground truth thiếu object, prediction đúng nhưng không được annotate có thể bị tính false positive, làm AP thấp giả tạo. Có ba lựa chọn:

1. **Bổ sung/audit annotation test:** giải pháp tốt nhất nếu có thể.
2. **Ignore/crowd evaluation:** nếu benchmark định nghĩa vùng ignore hoặc crowd, dùng evaluator đúng protocol.
3. **Báo giới hạn annotation:** nếu không thể hoàn thiện nhãn, không diễn giải AP như ground truth tuyệt đối; thực hiện phân tích sensitivity/audit bổ sung.

Không tự gán những prediction chưa match thành ignore sau khi xem kết quả nếu protocol không cho phép. Điều đó tạo đánh giá thiên lệch có lợi cho mô hình.

## 10. Đánh giá segmentation cho lớp hiếm và nhãn thiếu

### 10.1. Confusion counts theo lớp

Với mỗi lớp \(c\), có thể tính:

- \(TP_c\): pixel dự đoán và ground truth đều là lớp \(c\).
- \(FP_c\): pixel dự đoán lớp \(c\), ground truth thuộc lớp khác.
- \(FN_c\): pixel ground truth lớp \(c\), mô hình dự đoán lớp khác.

IoU và Dice:

\[
\operatorname{IoU}_c
=\frac{TP_c}{TP_c+FP_c+FN_c},
\qquad
\operatorname{Dice}_c
=\frac{2TP_c}{2TP_c+FP_c+FN_c}.
\]

Hai metric có quan hệ:

\[
\operatorname{Dice}_c
=\frac{2\operatorname{IoU}_c}{1+\operatorname{IoU}_c}.
\]

IoU/Dice chỉ tính trên vùng hợp lệ theo evaluation mask. Pixel ignore không được đưa vào TP/FP/FN. Nếu annotation thiếu nhưng evaluator coi pixel đó là background, prediction đúng ở vùng chưa annotate sẽ bị tính FP giả.

### 10.2. Macro IoU và frequency-weighted IoU

Mean IoU thường là trung bình trên các lớp được đánh giá:

\[
\operatorname{mIoU}
=\frac{1}{|\mathcal C_{\mathrm{eval}}|}
\sum_{c\in\mathcal C_{\mathrm{eval}}}\operatorname{IoU}_c.
\]

Frequency-weighted IoU:

\[
\operatorname{FWIoU}
=\sum_c\frac{n_c}{N}\operatorname{IoU}_c,
\]

trong đó \(n_c\) là số pixel ground-truth lớp \(c\), \(N\) là tổng pixel hợp lệ. FWIoU phản ánh phân phối pixel nhưng lớp phổ biến có trọng số lớn. mIoU làm nổi bật lớp hiếm hơn, nhưng một lớp có ít pixel/ảnh có thể tạo estimate rất nhiễu.

Nên báo per-class IoU, mIoU và pixel prevalence. Với lớp không xuất hiện trong ground truth của một split, phải nêu quy tắc: bỏ khỏi macro average theo evaluator, tính theo quy ước benchmark hoặc báo là undefined. Không tự gán IoU=1 vì không có ground truth và cũng không mặc định IoU=0.

### 10.3. Dice và IoU theo ảnh hay gộp toàn tập

Có hai cách tổng hợp phổ biến:

- **Global/micro:** cộng TP/FP/FN của toàn bộ ảnh rồi tính IoU/Dice.
- **Per-image macro:** tính metric từng ảnh rồi lấy trung bình.

Hai cách có thể khác đáng kể khi kích thước ảnh hoặc vùng object khác nhau. Global metric bị chi phối nhiều hơn bởi ảnh có nhiều pixel; per-image macro cho mỗi ảnh trọng số gần như nhau. Cần ghi rõ cách tính và không trộn hai cách giữa các lần chạy.

### 10.4. Boundary metrics

Với segmentation object nhỏ, chỉ số overlap có thể nhạy với lệch biên vài pixel. Có thể bổ sung boundary F-score, Hausdorff distance hoặc surface distance nếu bài toán cần đánh giá hình dạng/biên. Các metric này phụ thuộc độ phân giải, spacing vật lý (đặc biệt ảnh y khoa) và tolerance; phải nêu đơn vị/tolerance và cách xử lý mask rỗng.

### 10.5. Đánh giá với partial ground truth

Nếu chỉ một phần pixel được xác minh, báo metric trên vùng được xác minh và coverage:

\[
\operatorname{Coverage}
=\frac{\#\text{pixel được xác minh}}
{\#\text{pixel toàn ảnh}}.
\]

Metric trên vùng được xác minh có thể thiên lệch nếu vùng đó được chọn có chủ đích (ví dụ chỉ annotate vùng dễ hoặc vùng có tổn thương). Coverage cao không tự bảo đảm đại diện; cần mô tả cơ chế lấy mẫu annotation và audit các vùng chưa xác minh.

## 11. Kiểm tra chất lượng annotation và phân tích lỗi

### 11.1. Annotation audit

Trước khi thay loss hoặc sampler, chọn mẫu ảnh theo các chiều:

- Lớp phổ biến và lớp hiếm.
- Object nhỏ, trung bình, lớn.
- Ảnh có nhiều object và ảnh chỉ có một object.
- Nguồn camera/thiết bị/miền khác nhau.
- Các ảnh mô hình có confidence cao nhưng bị evaluator tính sai.
- Vùng có nhiều prediction không match hoặc segmentation boundary sai.

Người đánh giá kiểm tra bỏ sót object, box lệch, nhầm class, mask thiếu, ignore region và ảnh khó. Nên lưu kết quả audit với quy tắc nhất quán và nếu có thể, hai người đánh giá độc lập cho một phần mẫu để đo agreement.

### 11.2. Coverage của annotation

Nếu có quy trình audit sample, có thể ước lượng tỷ lệ object bị bỏ sót:

\[
\widehat{\operatorname{MissRate}}
=\frac{\text{số object thật chưa được annotate trong mẫu audit}}
{\text{tổng số object thật phát hiện trong mẫu audit}}.
\]

Ước lượng này cần trọng số sampling nếu các nhóm được lấy mẫu không đồng đều. Ví dụ, oversample ảnh có lớp hiếm để audit thì không lấy trung bình thô rồi xem đó là miss rate toàn tập.

### 11.3. Phân tích false negatives và false positives

Với detection:

- **False negative:** object ground truth không có prediction match; phân tích theo size, class, occlusion, crowding và image quality.
- **False positive:** prediction không match; phân tích background khó, annotation thiếu, class confusion, duplicate boxes và vùng ignore.

Với segmentation:

- **False negative pixels:** vùng object bị bỏ sót, thường ở lớp nhỏ hoặc biên.
- **False positive pixels:** vùng nền bị dự đoán thành lớp, có thể do texture giống lớp hiếm.
- **Boundary error:** mask lệch biên, thủng vùng hoặc dính hai object.
- **Instance merging/splitting:** các object chạm nhau bị gộp hoặc một object bị tách thành nhiều vùng.

Đừng xem mọi false positive detection trên test là lỗi mô hình khi annotation chưa được xác minh; nhưng cũng không được tự bỏ các prediction khó để làm đẹp metric. Hãy audit và cập nhật annotation theo protocol độc lập.

### 11.4. Kiểm tra calibration và threshold

Lớp hiếm và object nhỏ có thể có confidence khác với lớp phổ biến. Nếu detector dùng score threshold chung, lớp hiếm có thể bị loại nhiều hơn. Có thể báo precision-recall theo class, calibration theo class và recall theo threshold. Nếu dùng threshold riêng cho từng lớp, chọn trên validation và đóng băng trước khi test.

NMS threshold, score threshold, maximum detections và top-k cũng ảnh hưởng AP/recall. Phải cố định hoặc tune theo validation với ngân sách rõ ràng; không chọn các ngưỡng bằng test.

## 12. Thiết kế thí nghiệm có đối chứng

### 12.1. Thiết lập baseline

Một quy trình hợp lý:

1. Xây baseline detector/segmenter đã biết, dùng annotation hiện tại.
2. Lập bảng phân phối class, object size, image count và annotation coverage.
3. Chọn metric chính theo mục tiêu, chẳng hạn COCO mAP, AP-small, rare-class AP hoặc mIoU.
4. Giữ train/validation/test split cố định theo ảnh gốc/group/thời gian.
5. Ghi seed, input resolution, augmentation, optimizer, schedule và budget.

### 12.2. Ablation theo giả thuyết

| Thí nghiệm | Thay đổi | Câu hỏi cần trả lời |
| --- | --- | --- |
| A — Resolution | 640, 800, 1024 hoặc mức phù hợp | AP-small/recall có cải thiện không, chi phí tăng bao nhiêu? |
| B — Feature pyramid | Backbone đơn scale so với FPN | Lợi ích đến từ multi-scale features hay số tham số tăng? |
| C — Crop/tiling | Không tiling so với tiling có overlap | Object nhỏ được cải thiện không, duplicate/edge errors ra sao? |
| D — Sampling | Uniform so với class-aware/oversampling nhẹ | Recall lớp hiếm và false positives thay đổi thế nào? |
| E — Loss | CE/BCE so với focal/weighted loss | Lớp hiếm có cải thiện mà lớp phổ biến không suy giảm quá mức? |
| F — Annotation handling | Treat unknown as negative so với ignore/PU | False negative giả có làm sai hướng học? |
| G — Augmentation | Baseline so với copy-paste/scale jitter | Object nhỏ/hiếm có tăng mà không tạo artifacts? |
| H — Pseudo-label | Không dùng so với teacher-student | Pseudo-label có precision đủ cao để giúp student? |

Không thay cùng lúc resolution, loss, sampling và annotation policy rồi quy kết quả cho một yếu tố. Nếu phải kết hợp nhiều thay đổi, dùng thiết kế factorial hoặc ablation theo từng giai đoạn và ghi rõ tương tác có thể xảy ra.

### 12.3. Chỉ số cần báo cáo

**Detection**

- mAP theo protocol benchmark.
- AP50, AP75 và AP-small/AP-medium/AP-large.
- AP từng lớp, rare-class macro AP và per-class recall.
- Số instances/ảnh theo class, size distribution.
- Latency, throughput, peak VRAM và số tham số.

**Segmentation**

- mIoU, per-class IoU, Dice theo lớp.
- Macro và global/micro aggregation.
- Boundary metric nếu biên quan trọng.
- Coverage pixel/ảnh được xác minh và số mẫu mỗi lớp.
- Latency, throughput, peak VRAM.

**Annotation**

- Tỷ lệ ảnh đã audit.
- Ước lượng bỏ sót theo class/size/domain.
- Agreement giữa annotators nếu có.
- Quy tắc ignore/unknown và phiên bản nhãn.

### 12.4. Lặp seed và khoảng tin cậy

Với lớp hiếm, metric có thể thay đổi mạnh nếu chỉ vài instances khác nhau được dự đoán đúng. Chạy nhiều seed và bootstrap theo **ảnh/group độc lập** để ước lượng biến thiên. Nếu ảnh cùng video hoặc cùng bệnh nhân có tương quan, không bootstrap từng crop/instance như thể độc lập.

Báo mean và độ lệch chuẩn hoặc khoảng tin cậy, cùng số instance hỗ trợ metric. Không chỉ báo best seed. Nếu test nhỏ, cần thận trọng khi diễn giải chênh lệch vài phần trăm AP/IoU.

## 13. Checklist triển khai

- [ ] Đã phân biệt object nhỏ, lớp hiếm và nhãn không đầy đủ; không coi chúng là một vấn đề.
- [ ] Đã thống kê class frequency ở cấp ảnh, instance và pixel.
- [ ] Đã thống kê size bins, box/mask quality và annotation coverage.
- [ ] Đã chia dữ liệu theo ảnh gốc, group, bệnh nhân, video hoặc thời gian trước khi crop/tile.
- [ ] Đã kiểm tra resize, stride, feature pyramid và assignment cho object nhỏ.
- [ ] Đã chọn sampling/augmentation với kiểm soát lặp ảnh và artifacts.
- [ ] Đã thử loss phù hợp, không cộng dồn quá mạnh nhiều cơ chế reweighting.
- [ ] Đã phân biệt negative đã xác minh với unknown/unlabeled và dùng ignore/PU đúng protocol.
- [ ] Đã xử lý pixel/box ignore trong cả loss và metric.
- [ ] Đã chọn evaluator đúng benchmark và báo per-class/per-size metrics.
- [ ] Đã audit false positives có thể do annotation thiếu.
- [ ] Đã cố định threshold/NMS và các tham số inference bằng validation.
- [ ] Đã lặp seed hoặc báo độ bất định khi lớp hiếm có ít instances.
- [ ] Đã báo cả chất lượng dự đoán, tài nguyên và giới hạn annotation.

## 14. Bài tập thực hành và tự đối chiếu

Các bài độc lập; dữ kiện được nêu riêng trong từng câu. Hãy giải trước khi xem đáp án.

### Bài 1 — Ảnh hưởng của resize và stride

Một ảnh 1200×1200 được resize về 600×600. Một object vuông cạnh 20 pixel trong ảnh gốc. Backbone có feature map stride 8 tính từ ảnh đã resize.

1. Object còn bao nhiêu pixel mỗi cạnh sau resize?
2. Kích thước biểu diễn xấp xỉ bao nhiêu ô trên feature map?
3. Nêu hai biện pháp có thể cải thiện khả năng phát hiện object này và một đánh đổi của mỗi biện pháp.

### Bài 2 — Growth của phân phối lớp

Dataset detection có 10.000 instances: class A có 8.000, B có 1.500, C có 500 instances.

1. Tính prevalence mỗi lớp.
2. Tính imbalance ratio.
3. Vì sao oversampling ảnh chứa class C chưa chắc cân bằng instance count?

### Bài 3 — Focal loss

Với binary focal loss \(\alpha=0.25,\gamma=2\), một positive sample có \(p_t=0.9\), một positive sample khác có \(p_t=0.2\). Viết biểu thức loss của mỗi mẫu và giải thích mẫu nào được giảm trọng số mạnh hơn. Không cần tính log chính xác.

### Bài 4 — Masked cross-entropy

Một batch segmentation có 100 pixel, trong đó 70 pixel đã xác minh và 30 pixel unknown. Tổng cross-entropy trên 70 pixel hợp lệ là 21.

1. Loss mean trên pixel hợp lệ là bao nhiêu?
2. Nếu chia cho 100 pixel, loss là bao nhiêu và vì sao không đúng với mục tiêu masked mean?
3. Nếu cả batch đều unknown, cần xử lý thế nào?

### Bài 5 — IoU và Dice

Với một lớp hiếm, \(TP=40, FP=10, FN=30\). Tính IoU và Dice. Giải thích tại sao pixel accuracy có thể vẫn cao nếu background chiếm 99% ảnh.

### Bài 6 — Ignore trong detection

Một ảnh có ba xe thật, nhưng annotation chỉ ghi hai box. Detector dự đoán box thứ ba đúng vị trí. Nếu evaluator coi vùng chưa annotate là background, prediction có thể bị tính thế nào? Đề xuất hai cách xử lý hợp lệ và một cách xử lý không hợp lệ.

### Bài 7 — AP-small và rare-class AP

Một mô hình có mAP tổng thể tăng từ 0.42 lên 0.46, nhưng AP-small giảm từ 0.24 xuống 0.18 và AP của hai lớp hiếm cũng giảm. Có nên kết luận mô hình mới tốt hơn không? Nêu các bảng/metric cần kiểm tra thêm.

### Bài 8 — Thiết kế train/validation/test

Một dataset có 2.000 ảnh chụp từ 100 camera, mỗi camera có nhiều ảnh liên tiếp. Mục tiêu triển khai trên camera mới. Đề xuất cách chia dữ liệu, thứ tự tạo tiles và cách fit normalization. Giải thích rủi ro khi chia ngẫu nhiên các tiles.

### Bài 9 — Pseudo-label cho lớp hiếm

Teacher có confidence thấp hơn rõ rệt trên class hiếm. Nếu dùng một threshold 0.9 cho mọi lớp, điều gì có thể xảy ra? Đề xuất cách đánh giá và chọn threshold theo lớp mà không dùng test.

### Bài 10 — Thiết kế ablation

Bạn muốn xác định cải thiện AP-small đến từ FPN, tăng resolution hay focal loss. Hãy đề xuất ít nhất bốn run có đối chứng, chỉ rõ những yếu tố giữ cố định và metric/tài nguyên cần ghi.

<details>
<summary><strong>Đáp án và gợi ý tự đối chiếu</strong></summary>

**Bài 1.** Sau resize hệ số 0.5, object cạnh \(20\cdot0.5=10\) pixel. Với stride 8, quy mô biểu diễn xấp xỉ \(10/8=1.25\) ô mỗi cạnh. Có thể dùng feature pyramid stride nhỏ hơn hoặc tăng resolution/crop tiling; FPN tăng feature computation/memory, còn tăng resolution làm số pixel tăng theo bình phương hệ số.

**Bài 2.** A \(=80\%\), B \(=15\%\), C \(=5\%\). Imbalance ratio \(8000/500=\boxed{16}\). Một ảnh class C có thể chứa một instance, còn ảnh khác chứa nhiều; image-level sampling không trực tiếp cân bằng instance count. Cần thống kê cả số ảnh và số object.

**Bài 3.** Positive có \(\alpha_t=0.25\). Với \(p_t=0.9\): \(-0.25(0.1)^2\log(0.9)\). Với \(p_t=0.2\): \(-0.25(0.8)^2\log(0.2)\). Mẫu \(p_t=0.9\) dễ được giảm trọng số mạnh hơn vì \((1-p_t)^\gamma\) nhỏ; mẫu khó có loss lớn hơn.

**Bài 4.** Masked mean \(=21/70=\boxed{0.3}\). Chia cho 100 cho 0.21, thấp giả tạo vì 30 pixel unknown bị coi như không có loss nhưng vẫn nằm trong mẫu số. Nếu cả batch unknown, không có supervision; bỏ qua loss/optimizer step cho batch đó hoặc xử lý theo policy được định nghĩa, không coi unknown là background.

**Bài 5.** IoU \(=40/(40+10+30)=\boxed{0.5}\). Dice \(=80/(80+10+30)=\boxed{0.6667}\). Nếu background chiếm 99%, dự đoán gần như toàn background vẫn có pixel accuracy xấp xỉ 99% nhưng IoU lớp hiếm có thể bằng 0.

**Bài 6.** Prediction đúng nhưng không match box đã annotate có thể bị tính false positive. Có thể audit/bổ sung box bị thiếu vào ground truth hoặc dùng ignore/crowd region nếu benchmark protocol cho phép. Không hợp lệ là xem mọi prediction không match thành ignore sau khi nhìn kết quả mà không có quy tắc độc lập.

**Bài 7.** Không thể kết luận mô hình mới tốt hơn cho mục tiêu object nhỏ/lớp hiếm. Cần xem AP từng lớp, AP theo size, recall, precision, số instances, confusion/false positives, cùng chi phí latency/VRAM. Nếu mục tiêu ưu tiên object nhỏ và lớp hiếm, mô hình mới có thể tệ hơn dù mAP tăng.

**Bài 8.** Chia theo camera trước (camera không giao nhau giữa train/validation/test), có thể giữ thêm khoảng thời gian liên tục nếu mục tiêu cần đánh giá theo thời gian. Chia ảnh gốc rồi mới tạo tiles/crops riêng trong từng split. Fit normalization trên train; áp dụng cùng transform cho validation/test. Chia ngẫu nhiên tiles làm tiles cùng ảnh/camera xuất hiện ở nhiều tập, gây leakage về nền và điều kiện chụp.

**Bài 9.** Threshold 0.9 có thể loại hầu hết pseudo-label class hiếm, khiến lớp đó tiếp tục thiếu supervision. Có thể audit một tập validation có nhãn đầy đủ, ước lượng precision/recall pseudo-label theo lớp, chọn threshold theo mục tiêu precision tối thiểu hoặc risk budget, sau đó đóng băng threshold và test độc lập. Cần ghi số pseudo instances và không chọn bằng test.

**Bài 10.** Ví dụ: R1 baseline single-scale; R2 chỉ thêm FPN; R3 chỉ tăng input resolution; R4 chỉ thay CE bằng focal loss; R5 kết hợp các yếu tố sau khi đã hiểu tác động riêng. Giữ dataset/split, backbone nếu có thể, optimizer, schedule, augmentation, seed và inference protocol. Ghi mAP/AP-small/AP-class, recall, số tham số, FLOPs, latency, peak VRAM và nhiều seed. Nếu FPN thay topology, báo chi phí thay đổi.

</details>

## 15. Tổng kết

Đối tượng nhỏ, lớp hiếm và nhãn không đầy đủ cần được chẩn đoán riêng trước khi thay kiến trúc hoặc loss. Đối tượng nhỏ cần bảo toàn độ phân giải, feature đa tỉ lệ, assignment và crop/tiling hợp lý. Lớp hiếm cần thống kê đúng ở cấp ảnh/instance/pixel, sampling và loss có kiểm soát, đồng thời theo dõi precision–recall theo lớp. Nhãn không đầy đủ cần phân biệt background đã xác minh với vùng unknown, dùng ignore/masked loss hoặc PU/pseudo-labeling theo giả định rõ ràng.

Một kết quả tốt không chỉ là mAP hay mIoU tổng thể tăng. Cần xem AP-small, per-class AP/IoU, recall của lớp hiếm, annotation coverage, độ bất định và chi phí triển khai. Mọi lựa chọn phải được kiểm chứng trên validation có giao thức độc lập; test giữ nguyên cho đánh giá cuối. Khi đó, hệ thống detection/segmentation mới có thể được so sánh công bằng và kết quả có ý nghĩa với dữ liệu thực tế.
