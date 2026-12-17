# Xây dựng CNN baseline và đánh giá theo điều kiện dữ liệu

> **Chương:** Mạng tích chập  
> **Module:** AI_DEEP_LEARNING — thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định một CNN baseline đủ đơn giản, có thể tái lập và phù hợp với bài toán thị giác.
2. Kiểm tra nguồn ảnh, nhãn, đơn vị độc lập, split và các điều kiện thu thập trước khi huấn luyện.
3. Thiết lập preprocessing, normalization và augmentation phù hợp với ý nghĩa dữ liệu.
4. Huấn luyện một CNN nhỏ bằng PyTorch, theo dõi loss/metric và chọn checkpoint bằng validation.
5. Đánh giá không chỉ metric tổng thể mà còn hiệu năng theo điều kiện chụp, thiết bị, kích thước đối tượng, lớp và chất lượng ảnh.
6. Thiết kế các phép thử robustness có kiểm soát để phân biệt lỗi dữ liệu, domain shift và hạn chế kiến trúc.
7. Báo cáo baseline cùng chi phí, độ bất định, phân tích lỗi và giới hạn khái quát.

## 1. Vì sao cần CNN baseline?

CNN baseline là mô hình tích chập đầu tiên được dùng làm **mốc tham chiếu** trước khi thử backbone lớn, attention, multi-scale feature, pretraining hoặc pipeline phức tạp. Mục tiêu không phải đạt kết quả cao nhất ngay từ đầu mà là xác định:

- Dữ liệu và nhãn có đủ thông tin để học không?
- Một kiến trúc nhỏ có học được đặc trưng không gian cơ bản không?
- Hiệu năng hiện tại khác baseline đơn giản như thế nào?
- Những điều kiện dữ liệu nào làm mô hình sai nhiều?
- Một cải tiến kiến trúc có thật sự giúp hay chỉ tăng số tham số và chi phí?

Một CNN baseline tốt cần có cấu trúc dễ hiểu, số tham số vừa phải, pipeline tiền xử lý rõ ràng, metric phù hợp và cách chạy có thể tái lập. Khi baseline không hoạt động, tăng độ sâu hoặc thêm attention thường chỉ làm việc chẩn đoán khó hơn.

### 1.1. Ba mốc cần có trước khi thử mô hình lớn

| Mốc | Ví dụ | Câu hỏi |
|---|---|---|
| Quy tắc đơn giản | Dự đoán lớp phổ biến nhất | Mô hình có học được điều gì vượt qua phân phối nhãn cơ bản? |
| Baseline đặc trưng | Logistic regression trên histogram/embedding cố định | Tín hiệu đơn giản có phân biệt được lớp không? |
| CNN baseline | 2–4 block convolution và một classification head | Học đặc trưng không gian có tạo thêm giá trị? |

Với phân loại ảnh mất cân bằng, baseline lớp đa số có thể đạt accuracy cao nhưng recall của lớp hiếm bằng 0. Vì vậy, không đánh giá CNN chỉ bằng accuracy; cần metric phản ánh mục tiêu ứng dụng.

### 1.2. Baseline phải phản ánh đúng tác vụ

Một CNN phân loại toàn ảnh không phải baseline phù hợp nếu yêu cầu là định vị vùng lỗi. Hãy chọn head và metric theo mục tiêu:

- **Image classification:** một nhãn cho mỗi ảnh; logits shape \((B,C)\).
- **Multi-label classification:** mỗi ảnh có nhiều nhãn đồng thời; logits \((B,C)\), thường dùng BCEWithLogitsLoss.
- **Object detection:** dự đoán lớp và bounding boxes; cần mAP và quy tắc IoU matching.
- **Semantic segmentation:** dự đoán nhãn từng pixel; logits \((B,C,H,W)\), metric IoU/Dice.
- **Image retrieval:** học embedding và xếp hạng ảnh; metric Recall@K, MRR hoặc NDCG.

Trong bài này, phần mã tập trung vào **phân loại ảnh nhiều lớp** để minh họa một baseline có thể chạy được. Các phần sau mở rộng nguyên tắc đánh giá sang các dạng đầu ra khác.

## 2. Xác định điều kiện dữ liệu trước khi thiết kế mô hình

Hai tập ảnh có cùng số lượng mẫu nhưng có thể rất khác về độ khó. CNN học các pattern xuất hiện trong dữ liệu huấn luyện; nếu điều kiện thu thập thay đổi giữa train và triển khai, mô hình có thể dựa vào tín hiệu phụ như nền, ánh sáng, watermark hoặc camera thay vì đặc trưng của đối tượng.

### 2.1. Những trục điều kiện cần ghi nhận

| Điều kiện | Ví dụ giá trị | Rủi ro nếu không theo dõi |
|---|---|---|
| Nguồn/thiết bị | Camera A/B, điện thoại, scanner, kính hiển vi | Mô hình học đặc trưng riêng của thiết bị |
| Ánh sáng | Trong nhà, ngoài trời, thiếu sáng, ngược sáng | Độ sáng/màu làm thay đổi feature |
| Độ phân giải | 128×128, 512×512, ảnh crop | Đối tượng nhỏ bị mất chi tiết khi resize |
| Góc nhìn | Chính diện, nghiêng, từ trên xuống | Hình dạng và tỷ lệ thay đổi |
| Khoảng cách/scale | Đối tượng chiếm 5% hay 70% khung hình | CNN không nhìn thấy đủ chi tiết hoặc ngữ cảnh |
| Nền | Nền cố định, nền phức tạp, vật thể lẫn nền | Shortcut learning từ background |
| Chất lượng ảnh | Mờ, noise, nén JPEG, rung | Feature bị suy giảm |
| Thời gian/địa điểm | Tháng, mùa, dây chuyền, site | Distribution shift theo thời gian/địa điểm |
| Nhãn | Người gán, mức đồng thuận, phiên bản taxonomy | Label noise hoặc mapping không nhất quán |
| Nhóm thực thể | Sản phẩm, bệnh nhân, recording, camera | Leakage giữa train và test |

Không phải mọi dự án đều có đầy đủ metadata. Hãy ghi rõ điều kiện nào có sẵn, điều kiện nào chưa được đo và các giới hạn phân tích tương ứng. Không suy diễn thuộc tính nhạy cảm hoặc danh tính từ ảnh nếu không cần thiết và không được phép cho mục tiêu nghiên cứu.

### 2.2. Đơn vị độc lập quan trọng hơn số lượng file

Nếu 10.000 ảnh được tạo từ 200 sản phẩm, mỗi sản phẩm có 50 góc chụp, thì 10.000 file không tương đương 10.000 sản phẩm độc lập. Khi mục tiêu là dự đoán trên sản phẩm mới, split phải theo product_id, không chia ngẫu nhiên từng ảnh.

Các ví dụ tương tự:

- Nhiều ảnh từ cùng bệnh nhân: split theo bệnh nhân.
- Nhiều frame từ cùng video: split theo video hoặc recording.
- Nhiều ảnh cùng camera/phiên thu thập: cân nhắc split theo session/site nếu triển khai ở nguồn mới.
- Nhiều patch từ một ảnh/volume: chia theo ảnh/volume gốc trước khi tạo patch.

Nếu ảnh gần trùng xuất hiện ở train và test, CNN có thể ghi nhớ nền, đối tượng hoặc dấu vết nén; metric test khi đó đánh giá khả năng nhận ra bản gần giống, không phải khái quát sang đối tượng mới.

### 2.3. Kiểm tra phân phối nhãn theo điều kiện

Một bảng chéo giúp phát hiện nhóm nào thiếu lớp hoặc bị lệch:

| Nguồn ảnh | Bình thường | Lỗi nhẹ | Lỗi nặng | Tổng |
|---|---:|---:|---:|---:|
| Camera A | 1.200 | 180 | 70 | 1.450 |
| Camera B | 800 | 40 | 10 | 850 |
| Camera C | 600 | 120 | 80 | 800 |

Số liệu trên chỉ là ví dụ. Camera B có rất ít ảnh lỗi nặng; nếu test theo camera, metric của nhóm này có thể bất định lớn. Nếu camera B chỉ xuất hiện ở một lớp, mô hình có thể học camera như shortcut để đoán nhãn.

Nên kiểm tra:

- Tỷ lệ lớp theo nguồn, thời gian, thiết bị và nhóm đối tượng.
- Nhãn thiếu hoặc nhãn không hợp lệ theo từng nhóm.
- Số đơn vị độc lập, không chỉ số ảnh.
- Có nhóm nào chỉ xuất hiện trong một split không?
- Các điều kiện test có đại diện cho môi trường triển khai không?

### 2.4. Xem ảnh thật trước khi huấn luyện

Chọn ngẫu nhiên và chọn có chủ đích một số ảnh từ từng lớp/điều kiện. Hiển thị ảnh cùng nhãn, ID, metadata cần thiết và phiên bản sau transform. Kiểm tra:

- Kênh màu có đúng thứ tự RGB/BGR không?
- Ảnh có bị xoay, crop mất đối tượng hoặc resize méo không?
- Nhãn có khớp với ảnh không?
- Ảnh có watermark, viền, mã thiết bị hoặc chữ ghi chú tương quan với nhãn không?
- Lớp lỗi có thực sự nhìn thấy ở độ phân giải dùng huấn luyện không?

Một CNN có thể đạt metric cao nhờ học dấu hiệu ngoài ý muốn. Việc xem ảnh gốc và ảnh sau preprocessing là bước kiểm tra baseline quan trọng.

## 3. Thiết kế split và tránh leakage

Một quy trình split thường gồm train, validation và test:

- **Train:** cập nhật trọng số, fit normalization statistics và các thành phần tiền xử lý có tham số.
- **Validation:** chọn kiến trúc, hyperparameter, checkpoint, augmentation và threshold.
- **Test:** đánh giá cuối sau khi pipeline được khóa.

### 3.1. Chọn split theo mục tiêu triển khai

| Mục tiêu | Cách split nên cân nhắc |
|---|---|
| Ảnh mới từ cùng nhóm sản phẩm đã thấy | Chia theo ảnh, nhưng rà soát near-duplicates và session |
| Sản phẩm mới | Group split theo product ID |
| Bệnh nhân mới | Group split theo patient ID |
| Camera/địa điểm mới | Holdout theo camera/site |
| Dữ liệu tương lai | Temporal split; train trước, test sau |
| Video mới | Group split theo video/recording |
| Ảnh vệ tinh khu vực mới | Spatial/geographic holdout theo vùng |

Không có tỷ lệ 80/10/10 nào tự động đúng. Tỷ lệ cần bảo đảm đủ đơn vị độc lập và đủ mẫu lớp quan trọng cho validation/test. Nếu dữ liệu ít, có thể dùng cross-validation theo group trong giai đoạn phát triển, rồi giữ một test ngoài nếu có.

### 3.2. Các bước preprocessing phải fit trên train

Mean/std, imputer, color statistics, feature selection và các phép biến đổi học từ dữ liệu cần được fit trên train. Sau đó áp dụng nguyên trạng cho validation/test.

Ví dụ, nếu tính mean RGB từ toàn bộ ảnh rồi mới chia tập, thông tin phân phối test đã tham gia preprocessing. Mức rò rỉ có thể nhỏ trong một số bối cảnh, nhưng vẫn làm sai giao thức đánh giá. Với pretrained backbone, normalization theo checkpoint phải được dùng đúng như cấu hình pretrained; không tùy tiện thay bằng thống kê test.

### 3.3. Phát hiện near-duplicates

Có thể kiểm tra hash ảnh, perceptual hash hoặc embedding similarity để tìm bản gần trùng xuyên split. Không phải mọi ảnh giống nhau đều cần loại: mục tiêu có thể cố ý đánh giá các ảnh từ cùng sản phẩm. Điều quan trọng là quy tắc split phải khớp mục tiêu triển khai và được định trước.

### 3.4. Giữ test khỏi quá trình chọn cấu hình

Không thử nhiều augmentation hoặc threshold trên test rồi giữ phương án tốt nhất. Nếu test đã được dùng để thay đổi thiết kế, cần một đánh giá độc lập mới cho phiên bản cuối hoặc thừa nhận test đã trở thành một phần của quá trình phát triển.

## 4. Xây dựng CNN baseline nhỏ

Một baseline có thể gồm ba block convolution, giảm dần độ phân giải, tăng số feature maps và kết thúc bằng global average pooling:

~~~mermaid
flowchart TD
    A["Ảnh B×3×224×224"] --> B["Conv 3→32, 3×3 + BN + ReLU"]
    B --> C["MaxPool 2×2"]
    C --> D["Conv 32→64, 3×3 + BN + ReLU"]
    D --> E["MaxPool 2×2"]
    E --> F["Conv 64→128, 3×3 + BN + ReLU"]
    F --> G["MaxPool 2×2"]
    G --> H["Global Average Pool"]
    H --> I["Linear 128→C"]
    I --> J["Logits"]
~~~

Thiết kế này đủ nhỏ để kiểm tra pipeline, nhưng có năng lực học pattern không gian nhiều tầng. Không nhất thiết phải dùng BatchNorm nếu batch nhỏ hoặc dữ liệu đặc biệt; có thể thử GroupNorm nhưng phải xem đó là một thay đổi kiến trúc.

### 4.1. Ví dụ PyTorch

~~~python
import torch
from torch import nn

class SmallCNN(nn.Module):
    def __init__(self, num_classes):
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv2d(3, 32, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(32),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(2),

            nn.Conv2d(32, 64, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(64),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(2),

            nn.Conv2d(64, 128, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(128),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(2),

            nn.AdaptiveAvgPool2d((1, 1)),
        )
        self.classifier = nn.Linear(128, num_classes)

    def forward(self, x):
        features = self.features(x)
        features = torch.flatten(features, start_dim=1)
        return self.classifier(features)

model = SmallCNN(num_classes=3)
example = torch.randn(8, 3, 224, 224)
logits = model(example)
assert logits.shape == (8, 3)
~~~

Với ảnh đầu vào 224×224, ba lần MaxPool giảm kích thước không gian còn khoảng 28×28 trước adaptive pooling. Global average pooling đưa mỗi feature map về một số, giúp head có ít tham số hơn so với flatten toàn bộ feature map.

### 4.2. Số tham số và chi phí

Số tham số một convolution dense có bias:

\[
P=C_{\mathrm{out}}C_{\mathrm{in}}k_hk_w+C_{\mathrm{out}}.
\]

Trong code, convolution dùng bias=False vì BatchNorm có tham số affine riêng. Khi so sánh với mô hình khác, ghi số tham số trainable, FLOPs hoặc latency thực tế. Số tham số thấp hơn không luôn đồng nghĩa inference nhanh hơn vì kernel và phần cứng có thể khác.

### 4.3. Khi nào baseline này chưa đủ?

- Đối tượng rất nhỏ: cần độ phân giải cao hơn hoặc feature pyramid.
- Nhiều scale: cân nhắc multi-scale features.
- Định vị pixel: dùng decoder/skip connections thay vì classification head.
- Dataset nhỏ: có thể cần pretrained backbone.
- Ảnh có cấu trúc 3D hoặc video: Conv2d độc lập từng frame có thể thiếu ngữ cảnh theo chiều thứ ba.
- Nhiều band phổ: stem phải nhận đúng số channel và chuẩn hóa theo từng band.

Đừng tăng mô hình trước khi xác nhận input, nhãn, split và metric đúng.

## 5. Preprocessing và normalization theo điều kiện ảnh

### 5.1. Resize/crop cần giữ ý nghĩa đối tượng

Resize tất cả ảnh về một kích thước giúp batch hóa, nhưng có thể:

- Làm méo tỷ lệ hình học nếu ép cả chiều cao và rộng.
- Làm mất đối tượng nhỏ khi giảm độ phân giải.
- Thay đổi tỷ lệ pixel/vùng lỗi.
- Tạo interpolation artifacts trên ảnh y tế hoặc công nghiệp.

Các lựa chọn:

- Resize giữ tỷ lệ rồi center crop/pad.
- RandomResizedCrop khi crop không làm mất nhãn hoặc vùng quan trọng.
- Tiling/patch inference cho ảnh lớn.
- Multi-scale training khi kích thước đối tượng thay đổi rộng.

Phải ghi rõ quy tắc crop/pad và đánh giá trên cùng preprocessing dùng khi triển khai.

### 5.2. Normalization

Với kênh \(c\):

\[
x'_c=\frac{x_c-\mu_c}{\sigma_c+\epsilon}.
\]

Mean/std nên được tính trên train hoặc lấy theo pretrained model đã chọn. Với ảnh đa phổ hoặc ảnh cảm biến, từng kênh có thể có đơn vị và miền giá trị khác nhau; cần normalization theo band hoặc calibration vật lý phù hợp.

Không nên áp một mean/std RGB mặc định cho ảnh nhiệt, ảnh X-quang, ảnh vệ tinh nhiều band hoặc dữ liệu đã chuẩn hóa theo thiết bị mà chưa xác minh.

### 5.3. Augmentation phải hợp lệ với nhãn

| Augmentation | Có thể hữu ích khi | Rủi ro |
|---|---|---|
| Horizontal flip | Hướng trái/phải không mang ý nghĩa nhãn | Làm đảo chữ, laterality hoặc cấu trúc bất đối xứng |
| Random crop/resize | Đối tượng vẫn còn đủ để nhận dạng | Crop mất vùng lỗi hoặc làm thay đổi nhãn |
| Color jitter | Màu/ánh sáng thay đổi trong triển khai | Làm mất tín hiệu màu có ý nghĩa |
| Blur/noise | Muốn kiểm tra/huấn luyện chịu ảnh kém chất lượng | Tạo biến dạng vượt điều kiện thực tế |
| Random erasing | Một phần đối tượng có thể bị che | Che đúng vùng duy nhất mang tín hiệu |
| Rotation | Góc đặt ảnh thay đổi tự nhiên | Làm thay đổi hướng có ý nghĩa hoặc tạo interpolation artifacts |

Augmentation không phải danh sách phép biến đổi cần bật hết. Chọn dựa trên điều kiện triển khai và kiểm tra ảnh sau augmentation. Nếu muốn đánh giá tác động của một augmentation, thay đổi riêng nó trong một ablation.

### 5.4. Không augmentation test

Validation và test thông thường dùng preprocessing xác định, không dùng augmentation ngẫu nhiên. Test-time augmentation chỉ được dùng khi nó là một phần của pipeline suy luận đã định trước; cần mô tả cách tổng hợp dự đoán và tính thêm latency.

## 6. Chọn metric theo mục tiêu và mất cân bằng lớp

### 6.1. Accuracy không đủ cho lớp hiếm

Giả sử 95% ảnh thuộc lớp bình thường. Một mô hình luôn dự đoán bình thường đạt 95% accuracy nhưng recall lớp lỗi bằng 0. Vì vậy, chọn metric chính theo chi phí sai lầm:

- Macro-F1: cân bằng đóng góp giữa các lớp.
- Recall lớp quan trọng: phù hợp khi bỏ sót gây hậu quả lớn.
- Precision: quan trọng khi cảnh báo sai tốn chi phí.
- PR-AUC/AP: hữu ích khi lớp dương hiếm và cần đánh giá nhiều threshold.
- ROC-AUC: đo khả năng xếp hạng xác suất trên các threshold, nhưng có thể không phản ánh precision tại tỷ lệ dương rất thấp.
- Balanced accuracy: trung bình recall theo lớp.

### 6.2. Confusion matrix

Với C lớp, confusion matrix \(C_{ij}\) đếm số mẫu thực tế lớp \(i\) được dự đoán thành lớp \(j\). Nó giúp phát hiện:

- Lớp nào bị nhầm với lớp nào.
- Mô hình có bỏ qua lớp hiếm không.
- Lỗi có tập trung ở một nhóm điều kiện không.
- Có class mapping sai giữa train và inference không?

Báo cáo cả số lượng và tỷ lệ theo hàng. Nếu chỉ hiển thị phần trăm, người đọc không biết nhóm có bao nhiêu mẫu.

### 6.3. Macro và weighted average

- **Macro-F1:** tính F1 riêng từng lớp rồi lấy trung bình đều.
- **Weighted-F1:** lấy trung bình theo số mẫu từng lớp; lớp lớn có trọng số cao hơn.
- **Micro-F1:** cộng TP/FP/FN qua các lớp rồi tính; với single-label multiclass, micro-F1 thường bằng accuracy.

Nếu lớp hiếm quan trọng, macro-F1 hoặc recall lớp đó thường cung cấp thông tin mà weighted-F1 che khuất. Cần công bố định nghĩa average và zero-division policy.

## 7. Đánh giá theo điều kiện dữ liệu

Đây là phần cốt lõi: một CNN baseline có thể có metric tổng thể tốt nhưng thất bại trên camera mới, ảnh thiếu sáng hoặc đối tượng nhỏ.

### 7.1. Slice-based evaluation

Chia test thành các lát (slices) theo metadata đã xác định trước:

- Camera/thiết bị.
- Điều kiện ánh sáng.
- Độ phân giải hoặc kích thước đối tượng.
- Nguồn, địa điểm, thời gian.
- Mức noise/blur/nén.
- Lớp và mức độ lỗi.
- Nhóm có/không có modality bổ sung.

Với mỗi slice, báo cáo:

1. Số ảnh.
2. Số đơn vị độc lập.
3. Phân phối lớp.
4. Metric chính và metric theo lớp.
5. Khoảng bất định nếu số lượng đủ và phương pháp phù hợp.

Một nhóm chỉ có 5 ảnh không nên được diễn giải như bằng chứng ổn định. Có thể gộp nhóm theo quy tắc chuyên môn đã định trước hoặc đánh dấu kết quả thăm dò.

### 7.2. Ví dụ bảng đánh giá theo camera

Các số sau là **minh họa giả định**, không phải kết quả đo thực:

| Camera | Số ảnh | Accuracy | Recall lớp lỗi | Macro-F1 |
|---|---:|---:|---:|---:|
| A | 500 | 0,96 | 0,91 | 0,93 |
| B | 300 | 0,90 | 0,68 | 0,78 |
| C | 120 | 0,84 | 0,52 | 0,65 |

Metric tổng thể có thể vẫn khá tốt vì camera A chiếm phần lớn dữ liệu, nhưng camera C hoạt động kém. Nếu camera C là nguồn triển khai quan trọng, cần điều tra và không chỉ báo cáo average.

### 7.3. Slice phải có ý nghĩa nghiệp vụ

Không chia dữ liệu thành hàng trăm nhóm tùy tiện rồi chọn nhóm có kết quả thuận lợi hoặc bất lợi nhất. Xác định nhóm dựa trên cơ chế có thể ảnh hưởng đến ảnh và mục tiêu triển khai:

- Khác camera có thể đổi màu và noise.
- Khác ánh sáng có thể làm biến mất texture.
- Đối tượng nhỏ có thể bị giảm khi resize.
- Khác địa điểm có thể thay đổi nền và quy trình chụp.
- Khác thời gian có thể phản ánh drift của thiết bị hoặc quy trình.

Nếu khám phá slice mới sau khi xem test, ghi là phân tích exploratory và tránh đưa ra kết luận xác nhận quá mạnh.

### 7.4. So sánh metric tổng thể với metric theo slice

Một mô hình mới có thể tăng accuracy tổng 1 điểm phần trăm nhưng giảm recall ở camera B. Cần xác định trước trade-off nào chấp nhận được. Có thể đặt tiêu chí:

- Metric tổng thể đạt ngưỡng.
- Recall của nhóm quan trọng không thấp hơn ngưỡng.
- Chênh lệch giữa các nhóm không vượt quá mức cho phép.
- Latency/memory đáp ứng triển khai.

Không nhất thiết mọi nhóm phải có metric bằng nhau; nhưng chênh lệch cần được giải thích bằng dữ liệu, mục tiêu và giới hạn đã biết.

## 8. Robustness evaluation: kiểm tra dưới biến đổi có kiểm soát

### 8.1. Phân biệt điều kiện trong phân phối và ngoài phân phối

- **In-distribution slice:** các điều kiện đã có đại diện trong train/validation/test.
- **Domain holdout:** một camera, site, thời kỳ hoặc nguồn không xuất hiện trong train.
- **Synthetic corruption:** ảnh được biến đổi có kiểm soát như blur/noise/compression.
- **Natural shift:** dữ liệu mới do thay camera, ánh sáng, quy trình hoặc quần thể.

Các phép thử này trả lời những câu hỏi khác nhau. Một CNN có thể robust với Gaussian noise nhưng vẫn thất bại trên camera mới vì màu sắc và optics khác.

### 8.2. Corruption severity

Nếu thử blur/noise ở nhiều cường độ, lập bảng metric theo severity:

| Severity | Clean | Nhẹ | Vừa | Mạnh |
|---|---:|---:|---:|---:|
| Macro-F1 | … | … | … | … |
| Recall lớp quan trọng | … | … | … | … |

Điền số liệu thực và ghi cách tạo từng mức. Không chọn một severity duy nhất sau khi xem kết quả vì nó làm nổi bật mô hình mong muốn.

### 8.3. Đo suy giảm tương đối

Nếu metric càng cao càng tốt, có thể tính:

\[
\Delta M(c)=M_{\mathrm{clean}}-M_{\mathrm{condition}=c}.
\]

Với metric càng thấp càng tốt, định nghĩa chênh lệch theo chiều ngược lại. Báo cáo cả metric tuyệt đối và suy giảm; một mô hình bắt đầu từ baseline thấp có thể có mức suy giảm tương đối khác.

### 8.4. Tách robustness test khỏi augmentation training

Có hai câu hỏi:

1. Mô hình baseline hiện tại chịu biến đổi như thế nào?
2. Huấn luyện với augmentation đó có cải thiện khả năng chịu biến đổi không?

Câu 1 là evaluation trên mô hình đã khóa. Câu 2 cần huấn luyện hai biến thể: có/không augmentation, chọn bằng validation và đánh giá test chung. Không thể kết luận augmentation hữu ích chỉ vì đã dùng corruption test để điều chỉnh model nhiều lần.

## 9. Quy trình huấn luyện CNN baseline bằng PyTorch

Phần thực hành dùng cấu trúc thư mục:

~~~text
dataset/
  train/
    class_0/
    class_1/
    class_2/
  val/
    class_0/
    class_1/
    class_2/
  test/
    class_0/
    class_1/
    class_2/
~~~

Split phải được tạo trước theo đơn vị độc lập phù hợp, ví dụ product ID hoặc patient ID. ImageFolder yêu cầu mỗi lớp là một thư mục con; thứ tự mapping lớp giữa ba split cần giống nhau.

### 9.1. Tính mean/std chỉ từ train

~~~python
import torch
from torch.utils.data import DataLoader
from torchvision import datasets, transforms

train_root = "dataset/train"

stats_transform = transforms.Compose([
    transforms.Resize(256),
    transforms.CenterCrop(224),
    transforms.ToTensor(),
])

raw_train = datasets.ImageFolder(
    train_root,
    transform=stats_transform,
)
stats_loader = DataLoader(
    raw_train,
    batch_size=32,
    shuffle=False,
    num_workers=0,
)

channel_sum = torch.zeros(3)
channel_sq_sum = torch.zeros(3)
pixel_count = 0

for images, _ in stats_loader:
    channel_sum += images.sum(dim=(0, 2, 3))
    channel_sq_sum += (images ** 2).sum(dim=(0, 2, 3))
    pixel_count += images.shape[0] * images.shape[2] * images.shape[3]

mean = channel_sum / pixel_count
variance = (channel_sq_sum / pixel_count - mean ** 2).clamp_min(1e-8)
std = variance.sqrt()

print("train mean:", mean.tolist())
print("train std:", std.tolist())
~~~

Đoạn này giả định ảnh RGB 3 kênh. Nếu dữ liệu grayscale hoặc multispectral, số kênh và phép tính phải thay đổi. Thống kê được tính trên ảnh đã resize/center crop không augmentation; cần ghi rõ lựa chọn đó. Không dùng validation/test để tính mean/std.

### 9.2. Tạo transform và DataLoader

~~~python
from torchvision import datasets, transforms
from torch.utils.data import DataLoader

# Horizontal flip chỉ phù hợp nếu đảo trái/phải không làm đổi nhãn.
train_transform = transforms.Compose([
    transforms.RandomResizedCrop(224, scale=(0.8, 1.0)),
    transforms.RandomHorizontalFlip(p=0.5),
    transforms.ToTensor(),
    transforms.Normalize(mean.tolist(), std.tolist()),
])

eval_transform = transforms.Compose([
    transforms.Resize(256),
    transforms.CenterCrop(224),
    transforms.ToTensor(),
    transforms.Normalize(mean.tolist(), std.tolist()),
])

train_dataset = datasets.ImageFolder(
    "dataset/train", transform=train_transform
)
val_dataset = datasets.ImageFolder(
    "dataset/val", transform=eval_transform
)
test_dataset = datasets.ImageFolder(
    "dataset/test", transform=eval_transform
)

assert train_dataset.class_to_idx == val_dataset.class_to_idx
assert train_dataset.class_to_idx == test_dataset.class_to_idx

generator = torch.Generator().manual_seed(2026)
train_loader = DataLoader(
    train_dataset, batch_size=32, shuffle=True,
    num_workers=0, generator=generator,
)
val_loader = DataLoader(
    val_dataset, batch_size=64, shuffle=False, num_workers=0,
)
test_loader = DataLoader(
    test_dataset, batch_size=64, shuffle=False, num_workers=0,
)

num_classes = len(train_dataset.classes)
print("classes:", train_dataset.classes)
~~~

Nếu dùng Windows, num_workers=0 giúp ví dụ đơn giản, tránh một số vấn đề khởi tạo worker trong notebook/script. Khi tối ưu throughput có thể tăng worker và kiểm tra lại tính tái lập. Với dữ liệu có metadata theo điều kiện, nên dùng Dataset tùy chỉnh hoặc manifest để trả thêm group ID cùng ảnh/nhãn.

### 9.3. Huấn luyện một epoch

~~~python
import torch.nn.functional as F

def train_one_epoch(model, loader, optimizer, device):
    model.train()
    total_loss = 0.0
    total_seen = 0

    for images, labels in loader:
        images = images.to(device)
        labels = labels.to(device)

        optimizer.zero_grad(set_to_none=True)
        logits = model(images)
        loss = F.cross_entropy(logits, labels)
        loss.backward()
        optimizer.step()

        batch_size = labels.size(0)
        total_loss += loss.detach().item() * batch_size
        total_seen += batch_size

    return total_loss / max(total_seen, 1)
~~~

Loss ở đây là mean cross-entropy trong mỗi batch; khi tổng hợp epoch, nhân lại với batch size để tính mean theo số mẫu. Với multi-label hoặc segmentation, phải thay loss và chuẩn hóa theo số phần tử hợp lệ.

### 9.4. Đánh giá validation/test và confusion matrix

~~~python
@torch.inference_mode()
def evaluate_classifier(model, loader, device, num_classes):
    model.eval()
    total_loss = 0.0
    total_seen = 0
    confusion = torch.zeros(
        num_classes, num_classes, dtype=torch.long
    )

    for images, labels in loader:
        images = images.to(device)
        labels = labels.to(device)

        logits = model(images)
        if not torch.isfinite(logits).all().item():
            raise ValueError("Non-finite logits")

        loss_sum = F.cross_entropy(
            logits, labels, reduction="sum"
        )
        predictions = logits.argmax(dim=1)

        total_loss += loss_sum.item()
        total_seen += labels.numel()

        flat = labels * num_classes + predictions
        confusion += torch.bincount(
            flat.cpu(),
            minlength=num_classes * num_classes,
        ).reshape(num_classes, num_classes)

    if total_seen == 0:
        raise ValueError("Evaluation loader is empty")

    diagonal = confusion.diag().float()
    support = confusion.sum(dim=1).float()
    predicted_count = confusion.sum(dim=0).float()

    recall = diagonal / support.clamp_min(1)
    precision = diagonal / predicted_count.clamp_min(1)
    f1 = (
        2 * precision * recall
        / (precision + recall).clamp_min(1e-12)
    )

    accuracy = diagonal.sum().item() / total_seen
    return {
        "loss": total_loss / total_seen,
        "accuracy": accuracy,
        "macro_f1": f1.mean().item(),
        "per_class_recall": recall.tolist(),
        "per_class_f1": f1.tolist(),
        "support": support.to(torch.long).tolist(),
        "confusion_matrix": confusion.tolist(),
    }
~~~

Đoạn mã tính macro-F1 trung bình trên các lớp đã khai báo. Nếu một lớp không xuất hiện trong validation/test, recall của lớp đó không được xác định theo dữ liệu; code dùng mẫu số clamp để tránh chia 0 và cho giá trị 0, nhưng báo cáo cần nêu lớp thiếu mẫu thay vì diễn giải số 0 như hiệu năng đo được. Có thể định nghĩa chính sách metric khác phù hợp benchmark.

### 9.5. Huấn luyện, chọn checkpoint bằng validation và test cuối

~~~python
import copy
import torch

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model = SmallCNN(num_classes=num_classes).to(device)
optimizer = torch.optim.AdamW(
    model.parameters(), lr=3e-4, weight_decay=1e-4
)

best_val_f1 = -1.0
best_state = copy.deepcopy(model.state_dict())

for epoch in range(20):
    train_loss = train_one_epoch(
        model, train_loader, optimizer, device
    )
    val_metrics = evaluate_classifier(
        model, val_loader, device, num_classes
    )

    print(
        f"epoch={epoch + 1} "
        f"train_loss={train_loss:.4f} "
        f"val_loss={val_metrics['loss']:.4f} "
        f"val_macro_f1={val_metrics['macro_f1']:.4f}"
    )

    if val_metrics["macro_f1"] > best_val_f1:
        best_val_f1 = val_metrics["macro_f1"]
        best_state = copy.deepcopy(model.state_dict())

model.load_state_dict(best_state)

# Chỉ đánh giá test sau khi đã chọn checkpoint.
test_metrics = evaluate_classifier(
    model, test_loader, device, num_classes
)
print("final test:", test_metrics)
~~~

Đây là vòng lặp minh họa. Dự án thật nên lưu checkpoint, config, seed, code commit và dataset version; có thể dùng early stopping/patience để giảm chi phí. Không điều chỉnh kiến trúc, augmentation hay epoch dựa trên test metrics sau lần đánh giá cuối.

## 10. Đánh giá theo condition metadata

ImageFolder chỉ trả ảnh và class ID. Muốn đánh giá theo camera, ánh sáng, site hoặc thời gian, cần một manifest chứa sample ID và metadata tương ứng, hoặc một Dataset tùy chỉnh trả thêm trường điều kiện.

Ví dụ manifest:

| sample_id | path | label | camera | lighting | object_scale |
|---|---|---|---|---|---|
| img_001 | … | defect | A | bright | large |
| img_002 | … | normal | B | low_light | small |
| img_003 | … | defect | C | mixed | medium |

Metadata không nhất thiết đưa vào CNN. Nó có thể chỉ dùng để **phân tích kết quả** sau inference.

### 10.1. Cách tổng hợp metric theo slice

Với mỗi điều kiện \(g\):

\[
\mathrm{Metric}(g)
=\mathrm{Metric}\{(y_i,\hat y_i):g_i=g\}.
\]

Không được tính mean accuracy từng batch rồi lấy trung bình đều nếu batch có kích thước khác nhau và mục tiêu là sample-weighted accuracy. Với macro-F1, cần gộp prediction/target của toàn slice rồi tính lại, không lấy trung bình F1 batch.

Các bước:

1. Chạy inference trên test đã khóa và lưu \((sample\_id,y,\hat y,p)\).
2. Join với manifest metadata bằng sample ID.
3. Lọc theo từng giá trị condition đã định trước.
4. Tính metric trên toàn slice và ghi số ảnh/số group.
5. Ước lượng CI theo đơn vị độc lập phù hợp.
6. Xem confusion matrix và các ví dụ lỗi đại diện theo quyền truy cập dữ liệu.

### 10.2. Ví dụ code phân tích accuracy theo group

~~~python
from collections import defaultdict

def accuracy_by_group(targets, predictions, group_ids):
    if not (
        len(targets) == len(predictions) == len(group_ids)
    ):
        raise ValueError("Arrays must have equal length")

    records = defaultdict(lambda: [0, 0])
    for target, prediction, group in zip(
        targets, predictions, group_ids
    ):
        records[group][1] += 1
        records[group][0] += int(target == prediction)

    return {
        group: {
            "accuracy": correct / total,
            "n_images": total,
        }
        for group, (correct, total) in records.items()
    }
~~~

Hàm này chỉ tính accuracy; với macro-F1 hoặc recall lớp lỗi, cần lưu toàn bộ target/prediction trong mỗi group rồi tính metric tương ứng. Nếu một group có nhiều ảnh cùng sản phẩm, số ảnh không phải số sản phẩm độc lập; nên báo cả số group thực thể.

### 10.3. Kiểm tra điều kiện kết hợp

Một mô hình có thể hoạt động tốt ở camera A và B, nhưng kém chỉ khi **camera C + thiếu sáng + đối tượng nhỏ** cùng xuất hiện. Slice đơn lẻ có thể không thấy tương tác đó. Có thể định trước một số tổ hợp điều kiện quan trọng, nhưng tránh tạo quá nhiều tổ hợp nhỏ đến mức mỗi slice chỉ có vài ảnh.

Phân tích tổ hợp là khám phá hữu ích; nếu phát hiện vấn đề rồi điều chỉnh mô hình, cần dùng validation hoặc test mới để xác nhận phiên bản sau.

## 11. Diễn giải các kiểu kết quả baseline

| Quan sát | Giả thuyết cần điều tra | Bước tiếp theo |
|---|---|---|
| Train và validation đều thấp | Pipeline/loss sai, dữ liệu thiếu tín hiệu, mô hình quá nhỏ | Kiểm tra nhãn, batch, overfit batch, preprocessing |
| Train cao, validation thấp | Overfit hoặc split khác phân phối | Xem group split, augmentation, data volume |
| Tổng metric cao, một camera thấp | Domain shift hoặc class distribution khác | Slice metrics, xem ảnh theo camera, thu thập dữ liệu đại diện |
| Recall lớp hiếm thấp | Mất cân bằng, threshold, nhãn hiếm/nhiễu | PR curve trên validation, class weights/sampling có kiểm soát |
| Ảnh sạch tốt, ảnh mờ kém | Sensitivity với blur/noise | Corruption test, augmentation phù hợp, cải thiện chất lượng ảnh |
| Chỉ ảnh độ phân giải thấp kém | Đối tượng mất khi resize hoặc crop | Đo object scale, patch/multi-scale |
| Metric rất cao bất thường | Leakage, duplicate, watermark hoặc shortcut | Rà soát split, metadata và ảnh gốc |
| Validation dao động lớn | Ít group độc lập, seed hoặc lớp hiếm | Nhiều seed, CI và đánh giá theo group |

Các dòng trong bảng là giả thuyết chẩn đoán, không phải kết luận tự động. Ví dụ train cao/validation thấp có thể do nhãn hoặc split sai, không nhất thiết chỉ là overfitting.

### 11.1. Shortcut learning

CNN có thể dựa vào dấu hiệu phụ tương quan với nhãn:

- Một lớp luôn có watermark hoặc viền khác.
- Ảnh lỗi được chụp bằng camera khác.
- Nền của lớp dương khác nền lớp âm.
- Thời điểm thu thập tương quan với nhãn.

Một số kiểm tra:

- Xem ảnh theo lớp và theo nguồn.
- Huấn luyện baseline chỉ trên background/crop vùng ngoài đối tượng (nếu phù hợp).
- Thử holdout theo camera/site.
- So sánh với crop tập trung vùng đối tượng.
- Kiểm tra heatmap/attribution như tín hiệu hỗ trợ, không xem đó là bằng chứng nhân quả.

Nếu model dự đoán tốt trên split ngẫu nhiên nhưng kém trên site mới, cần xem lại mục tiêu tổng quát hóa và cách chia dữ liệu.

### 11.2. Calibration và threshold

CNN phân loại nhiều lớp thường dùng softmax; confidence cao không đảm bảo xác suất được hiệu chuẩn. Nếu hệ thống dùng confidence để chuyển ca cho người kiểm tra hoặc ra quyết định tự động, có thể xem reliability diagram, Brier score hoặc ECE.

Với phân loại nhị phân, threshold phải được chọn trên validation theo chi phí false positive/false negative hoặc recall mục tiêu. Không chọn threshold trên test rồi báo cáo kết quả đó như độc lập.

## 12. Robustness và domain shift

### 12.1. Phân biệt điều kiện trong phân phối và ngoài phân phối

- **In-distribution slice:** các điều kiện đã có đại diện trong train/validation/test.
- **Domain holdout:** một camera, site, thời kỳ hoặc nguồn không xuất hiện trong train.
- **Synthetic corruption:** ảnh được biến đổi có kiểm soát như blur/noise/compression.
- **Natural shift:** dữ liệu mới do thay camera, ánh sáng, quy trình hoặc quần thể.

Các phép thử này trả lời những câu hỏi khác nhau. Một CNN có thể robust với Gaussian noise nhưng vẫn thất bại trên camera mới vì màu sắc và optics khác.

### 12.2. Corruption severity

Nếu thử blur/noise ở nhiều cường độ, lập bảng metric theo severity:

| Severity | Clean | Nhẹ | Vừa | Mạnh |
|---|---:|---:|---:|---:|
| Macro-F1 | … | … | … | … |
| Recall lớp quan trọng | … | … | … | … |

Điền số liệu thực và ghi cách tạo từng mức. Không chọn một severity duy nhất sau khi xem kết quả vì nó làm nổi bật mô hình mong muốn.

### 12.3. Đo suy giảm tương đối

Nếu metric càng cao càng tốt, có thể tính:

\[
\Delta M(c)=M_{\mathrm{clean}}-M_{\mathrm{condition}=c}.
\]

Với metric càng thấp càng tốt, định nghĩa chênh lệch theo chiều ngược lại. Báo cáo cả metric tuyệt đối và suy giảm; một mô hình bắt đầu từ baseline thấp có thể có mức suy giảm tương đối khác.

### 12.4. Tách robustness test khỏi augmentation training

Có hai câu hỏi:

1. Mô hình baseline hiện tại chịu biến đổi như thế nào?
2. Huấn luyện với augmentation đó có cải thiện khả năng chịu biến đổi không?

Câu 1 là evaluation trên mô hình đã khóa. Câu 2 cần huấn luyện hai biến thể: có/không augmentation, chọn bằng validation và đánh giá test chung. Không thể kết luận augmentation hữu ích chỉ vì đã dùng corruption test để điều chỉnh model nhiều lần.

## 13. Mở rộng baseline cho tác vụ CNN khác

### 13.1. Multi-label classification

Một ảnh có thể vừa chứa nhiều nhãn. Dùng logits \((B,C)\) và BCEWithLogitsLoss với target float cùng shape; metric có thể là macro/micro-F1, mAP hoặc recall@threshold. Cần chọn threshold từng lớp bằng validation nếu dùng.

### 13.2. Object detection

Baseline detection cần xác định anchor/anchor-free head, matching, NMS và metric mAP. Đánh giá theo kích thước đối tượng (small/medium/large), nguồn ảnh và số đối tượng mỗi ảnh. Một detector có mAP tổng tốt có thể bỏ sót vật thể nhỏ.

### 13.3. Segmentation

Dùng encoder-decoder CNN hoặc U-Net nhỏ. Metric IoU/Dice cần quy định aggregate theo ảnh hay gộp toàn pixel, cách xử lý lớp không xuất hiện và mask không hợp lệ. Slice có thể theo kích thước vùng, độ tương phản, loại thiết bị hoặc nguồn annotation.

### 13.4. Video và volume

CNN 2D trên frame/lát cắt có thể là baseline nhẹ; Conv3d hoặc kiến trúc factorized bổ sung ngữ cảnh theo thời gian/chiều sâu. Split phải theo video/volume hoặc thực thể gốc, không chia frame/patch ngẫu nhiên. Đánh giá theo clip length, frame rate, voxel spacing và nguồn thiết bị.

### 13.5. CNN trên spectrogram

Spectrogram âm thanh là lưới 2D với trục thời gian và tần số. CNN baseline có thể dùng Conv2d, nhưng augmentation theo trục tần số/thời gian phải phù hợp tác vụ. Đánh giá theo recording, speaker, thiết bị, môi trường nhiễu và độ dài tín hiệu; split theo recording/speaker khi mục tiêu cần khái quát sang nhóm mới.

## 14. Thiết kế thí nghiệm baseline có thể tái lập

Một run nên lưu:

- Dataset version và split manifest.
- Đơn vị group dùng để split.
- Danh sách lớp và mapping class ID.
- Preprocessing, mean/std, resize/crop và augmentation.
- Kiến trúc, số tham số và checkpoint.
- Loss, optimizer, LR, scheduler, batch size, số epoch/step.
- Seed, framework, CUDA/device và dtype.
- Metric tổng thể và theo slice.
- Thời gian huấn luyện, throughput, peak memory và latency.
- Test protocol, threshold và quy tắc loại mẫu.

### 14.1. Mẫu bảng so sánh baseline

Các số sau là ví dụ minh họa, không phải kết quả thật:

| Mô hình | Macro-F1 | Recall lớp lỗi | Params | Latency p95 |
|---|---:|---:|---:|---:|
| Majority | 0,31 | 0,00 | 0 | — |
| Linear trên feature cố định | 0,62 | 0,48 | 0,2M | 3 ms |
| SmallCNN | 0,78 | 0,71 | 0,5M | 7 ms |
| Pretrained CNN | 0,83 | 0,79 | 11M | 15 ms |

Một mô hình lớn hơn có thể cải thiện metric nhưng cần đánh giá thêm chi phí, độ ổn định qua seed và kết quả theo condition. Nếu chênh lệch nhỏ hơn độ bất định hoặc không quan trọng với ứng dụng, baseline nhỏ có thể là lựa chọn hợp lý hơn.

### 14.2. So sánh công bằng

Khi so SmallCNN và pretrained CNN:

- Cùng split và test units.
- Cùng metric và chính sách checkpoint selection.
- Preprocessing đúng theo từng checkpoint; khác biệt này cần công bố.
- Ngân sách tuning hợp lý và được mô tả.
- Nhiều seed nếu nguồn lực cho phép.
- Báo cáo số tham số, thời gian, bộ nhớ và latency.

Không cần ép hai mô hình dùng cùng normalization nếu pretrained model có yêu cầu riêng; nhưng phải tách bạch đây là khác biệt cấu hình có chủ đích, không phải vô tình.

## 15. Bài tập tự kiểm tra

### Bài 1 — Baseline lớp đa số

Một bộ ảnh có 8.000 ảnh bình thường và 2.000 ảnh lỗi. Mô hình luôn dự đoán bình thường.

1. Accuracy là bao nhiêu?
2. Recall lớp lỗi là bao nhiêu?
3. Vì sao cần thêm macro-F1 hoặc PR-AUC?

### Bài 2 — Chọn split

Có 5.000 ảnh từ 100 sản phẩm, mỗi sản phẩm có 50 ảnh. Mục tiêu triển khai là dự đoán trên sản phẩm mới.

1. Vì sao random split theo ảnh có thể gây leakage?
2. Nên chia theo đơn vị nào?
3. Khi tính CI, nên bootstrap theo ảnh hay sản phẩm?

### Bài 3 — Kiểm tra normalization

Một nhóm tính mean/std trên toàn bộ train, validation và test trước khi train. Sai ở đâu? Cần thay đổi quy trình thế nào?

### Bài 4 — Phân tích theo camera

CNN đạt macro-F1 0,88 tổng thể. Camera A đạt 0,94, camera B đạt 0,91, camera C đạt 0,60 nhưng chỉ có 12 ảnh.

Hãy nêu cách báo cáo và những kết luận nào chưa thể đưa ra từ nhóm C.

### Bài 5 — Augmentation có hợp lệ?

Một tác vụ phân loại ảnh chữ viết tay dùng horizontal flip. Mô hình có kết quả validation tốt hơn nhưng dự đoán chữ bị đảo thành lớp khác ở một số ví dụ.

Vì sao augmentation này có thể sai về ngữ nghĩa? Nêu cách thiết kế augmentation phù hợp hơn.

### Bài 6 — Đánh giá robustness

Một CNN có macro-F1 0,90 trên ảnh sạch, 0,87 trên blur nhẹ và 0,62 trên blur mạnh.

Có thể kết luận mô hình robust không? Cần biết thêm điều gì về cường độ blur và dữ liệu triển khai?

### Bài 7 — Nhận diện shortcut learning

Ảnh lớp lỗi luôn có viền đỏ do quy trình chụp, ảnh bình thường không có. CNN đạt 99% accuracy trên random split nhưng kém khi bỏ viền.

Nêu hai thí nghiệm giúp xác định mô hình đang dựa vào viền và một cách cải thiện dữ liệu.

### Đáp án và hướng dẫn đối chiếu

**Bài 1.** Accuracy \(=8.000/10.000=80\%\); recall lớp lỗi bằng 0 vì không ảnh lỗi nào được dự đoán dương. Macro-F1/PR-AUC giúp thấy mô hình không phát hiện lớp lỗi dù accuracy có vẻ cao.

**Bài 2.** Ảnh cùng sản phẩm có thể chia sẻ hình dạng, nền và đặc điểm gần trùng; random split cho mô hình thấy sản phẩm đó trong train và test. Group split theo product ID. Bootstrap theo sản phẩm nếu mục tiêu khái quát sang sản phẩm mới.

**Bài 3.** Validation/test đã đóng góp vào thống kê preprocessing, gây leakage. Tính mean/std chỉ trên train, lưu giá trị và áp dụng nguyên trạng cho validation/test.

**Bài 4.** Báo macro-F1 tổng thể cùng số ảnh và metric từng camera; camera C có 12 ảnh nên CI sẽ rộng và kết quả mang tính thăm dò. Chưa thể kết luận chắc chắn mô hình thất bại trên toàn bộ camera C hoặc nguyên nhân là camera; cần thêm mẫu đại diện và kiểm tra phân phối lớp/nhãn.

**Bài 5.** Horizontal flip có thể biến chữ thành ký tự khác hoặc dạng không hợp lệ; nhãn không còn giữ nguyên. Dùng crop/translation/rotation nhẹ hoặc biến đổi nét chữ đã xác minh không đổi ký tự; kiểm tra ảnh sau augmentation và tính hợp lệ theo taxonomy.

**Bài 6.** Kết quả cho thấy suy giảm rõ ở blur mạnh, nhưng chưa đủ để gọi robust hay không nếu chưa biết blur đó đại diện điều kiện nào, severity được tạo ra sao và tỷ lệ blur trong triển khai. Cần báo metric theo severity, số mẫu, loại blur và đánh giá trên dữ liệu tự nhiên từ thiết bị thực.

**Bài 7.** (1) Train/test split theo camera/session mới để kiểm tra khả năng khái quát; (2) crop/che viền có kiểm soát hoặc huấn luyện control chỉ trên viền/background để xem tín hiệu dự đoán. Cải thiện: thu thập ảnh có/không viền ở cả hai lớp và cân bằng điều kiện chụp, đồng thời giữ test độc lập theo sản phẩm/nguồn.

## 16. Checklist trước khi chấp nhận CNN baseline

- [ ] Mục tiêu đầu ra (classification, multi-label, detection, segmentation…) được xác định.
- [ ] Có baseline đơn giản để so sánh với CNN.
- [ ] Metadata điều kiện ảnh và đơn vị độc lập được ghi nhận ở mức cần thiết.
- [ ] Split phù hợp mục tiêu triển khai; không rò rỉ sản phẩm, bệnh nhân, video hoặc nguồn ảnh.
- [ ] Đã xem ảnh gốc và ảnh sau preprocessing/augmentation.
- [ ] Channel order, kích thước, normalization và nhãn được xác minh.
- [ ] Augmentation giữ nguyên ý nghĩa nhãn.
- [ ] CNN baseline có số tham số và chi phí phù hợp, output shape đúng.
- [ ] Forward, loss, backward và optimizer step hoạt động trên batch đại diện.
- [ ] Metric chính phản ánh chi phí lỗi; có metric theo lớp.
- [ ] Checkpoint được chọn bằng validation; test giữ độc lập.
- [ ] Đánh giá theo camera, ánh sáng, resolution, object scale hoặc điều kiện quan trọng.
- [ ] Robustness test dùng biến đổi có ý nghĩa và severity được mô tả.
- [ ] Có số lượng mẫu/nhóm và độ bất định cho kết luận quan trọng.
- [ ] Báo cáo latency, memory, thời gian và giới hạn khái quát.
- [ ] Kết quả có thể tái lập từ checkpoint, config, code commit và data version.

## Kết luận

CNN baseline là mốc đầu tiên để xác minh rằng dữ liệu, nhãn, preprocessing, kiến trúc và quy trình tối ưu đang hoạt động đúng. Một mạng nhỏ với ba block convolution có thể cung cấp tín hiệu hữu ích trước khi đầu tư vào backbone lớn hoặc thiết kế phức tạp. Nhưng metric tổng thể không đủ để đánh giá mô hình trong điều kiện triển khai đa dạng.

Cần đánh giá theo **nguồn ảnh, thiết bị, ánh sáng, độ phân giải, kích thước đối tượng, lớp và đơn vị thực thể**; kết hợp slice-based evaluation với robustness tests có kiểm soát. Split phải phản ánh mục tiêu khái quát, preprocessing chỉ fit trên train, checkpoint chọn bằng validation và test được giữ độc lập. Khi báo cáo cả metric, độ bất định, chi phí và nhóm dữ liệu yếu, baseline mới trở thành cơ sở đáng tin cậy để so sánh kiến trúc và phương pháp học sâu.
