# Lựa chọn backbone có tiền huấn luyện theo dữ liệu và ngân sách

Trong **AI_DEEP_LEARNING**, chúng ta thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu qua thực nghiệm. Với bài toán thị giác máy tính, một quyết định quan trọng là chọn **backbone có tiền huấn luyện** (*pretrained backbone*) phù hợp với dữ liệu, nhiệm vụ và giới hạn tài nguyên.

Backbone là phần mạng chính dùng để biến ảnh đầu vào thành các đặc trưng (*features*). Một head ở phía sau sử dụng các đặc trưng đó để phân loại, phát hiện vật thể, phân đoạn hoặc dự đoán đại lượng khác. Thay vì học toàn bộ bộ lọc từ đầu, ta có thể khởi tạo backbone bằng trọng số đã học trên một tập dữ liệu lớn, sau đó **đóng băng**, **fine-tune một phần** hoặc **fine-tune toàn bộ** trên dữ liệu của nhiệm vụ đích.

Không có một backbone tốt nhất cho mọi bài toán. ResNet có thể là baseline đáng tin cậy và dễ triển khai; EfficientNet hoặc MobileNet có thể phù hợp khi compute/latency hạn chế; ConvNeXt, ViT hoặc Swin có thể có lợi khi cần biểu diễn mạnh và có checkpoint phù hợp; DINOv2 hoặc CLIP có thể cung cấp biểu diễn tự giám sát/đa phương thức hữu ích; SAM phục vụ phân đoạn theo prompt và không phải bộ phân loại đa dụng. Quyết định đúng phải xét **mức độ phù hợp của dữ liệu tiền huấn luyện, số mẫu độc lập, loại nhiệm vụ, chi phí huấn luyện và chi phí suy luận**.

**Nguyên tắc:** Bắt đầu từ mục tiêu triển khai và dữ liệu thực tế, chọn một vài ứng viên có lý do rõ ràng, rồi so sánh trên cùng giao thức validation/test. Không chọn mô hình chỉ theo số tham số, tên kiến trúc hoặc điểm benchmark công bố ở điều kiện khác.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của backbone, pretrained weights và task-specific head.
2. Đánh giá mức độ phù hợp giữa dữ liệu tiền huấn luyện và dữ liệu đích.
3. Chọn họ CNN, Vision Transformer, hierarchical Transformer hoặc vision foundation model theo nhiệm vụ.
4. Phân biệt linear probing, frozen feature extraction, partial fine-tuning, full fine-tuning và parameter-efficient fine-tuning.
5. Ước lượng ảnh hưởng của độ phân giải, số token, batch size, activation memory, FLOPs và latency.
6. Xây dựng quy trình chọn backbone công bằng, tránh leakage và contamination.
7. Triển khai transfer learning bằng PyTorch, chọn checkpoint trên validation và đánh giá test sau khi khóa lựa chọn.

## 1. Backbone, head và pretrained weights

Một mô hình thị giác thường có hai phần khái niệm:

\[
\text{Image}\xrightarrow{\text{Backbone}}
\text{Feature representation}
\xrightarrow{\text{Task head}}
\text{Prediction}.
\]

- **Backbone:** học đặc trưng từ ảnh. Với CNN, đầu ra thường là feature map nhiều channels; với ViT, đầu ra là chuỗi token hoặc embedding.
- **Neck (nếu có):** kết hợp feature ở nhiều mức độ phân giải hoặc nhiều tầng, thường gặp trong detection/segmentation.
- **Head:** biến đặc trưng thành kết quả theo nhiệm vụ, ví dụ logits phân loại, bounding boxes, mask hoặc embedding.
- **Pretrained weights:** trọng số backbone (đôi khi cả head) đã được tối ưu trên một dữ liệu và mục tiêu tiền huấn luyện trước đó.

Khi chuyển từ ImageNet-1K classification sang phân loại 12 loại lỗi sản phẩm, head 1.000 lớp cũ thường không còn phù hợp. Ta giữ backbone, thay head bằng lớp 12 đầu ra, rồi lựa chọn mức độ fine-tune.

### 1.1. Pretraining học điều gì?

Tùy dữ liệu và mục tiêu, pretraining có thể học:

- **Supervised classification:** đặc trưng phân biệt các lớp trong tập có nhãn.
- **Self-supervised learning:** biểu diễn từ cấu trúc dữ liệu mà không cần nhãn thủ công, ví dụ dự đoán phần bị che hoặc học tương đồng giữa các view.
- **Contrastive / image-text learning:** đưa ảnh và mô tả tương ứng vào không gian biểu diễn chung.
- **Domain-specific pretraining:** học trên ảnh y tế, ảnh vệ tinh, ảnh công nghiệp hoặc dữ liệu chuyên ngành gần với đích.

Trọng số tiền huấn luyện không phải tri thức phổ quát. Chúng mang dấu vết của **nguồn dữ liệu, cách lấy mẫu, nhãn, độ phân giải, preprocessing và mục tiêu học**. Nếu nguồn tiền huấn luyện khác xa dữ liệu đích, lợi ích transfer có thể giảm hoặc cần fine-tune nhiều hơn.

## 2. Đọc dữ liệu trước khi chọn backbone

Trước khi so sánh kiến trúc, hãy mô tả dữ liệu theo những yếu tố thực sự ảnh hưởng đến transfer learning:

| Yếu tố | Câu hỏi cần trả lời | Ảnh hưởng đến lựa chọn |
|---|---|---|
| Số mẫu độc lập | Có bao nhiêu bệnh nhân, sản phẩm, camera, phiên chụp hoặc nguồn ảnh? | Số crop/augmentation không thay thế số thực thể độc lập |
| Miền ảnh | Ảnh tự nhiên, y tế, vệ tinh, kính hiển vi, tài liệu hay công nghiệp? | Quyết định độ gần với pretraining |
| Độ phân giải | Chi tiết nhỏ nhất cần nhận biết có kích thước bao nhiêu pixel? | Ảnh hưởng input resolution và chi phí |
| Số kênh | RGB, grayscale, multispectral, depth hay nhiều modality? | Có thể cần sửa lớp đầu vào hoặc cách mã hóa |
| Nhãn | Classification, detection, segmentation, keypoint hay regression? | Quyết định backbone/neck/head và feature levels |
| Phân phối | Ánh sáng, camera, góc chụp, thiết bị, mùa và địa điểm có đa dạng không? | Domain shift và nhu cầu fine-tuning |
| Mất cân bằng | Lớp hiếm có đủ mẫu và đủ nhóm độc lập không? | Ảnh hưởng metric, sampler và đánh giá |
| Ràng buộc | Batch, GPU memory, latency, điện năng và kích thước model tối đa? | Giới hạn ứng viên thực tế |

**Đếm mẫu đúng đơn vị.** 20.000 crop từ 40 bệnh nhân vẫn chỉ có 40 bệnh nhân độc lập nếu mục tiêu là dự đoán trên bệnh nhân mới. 50.000 ảnh từ một camera có thể không đại diện cho camera khác. Chia train/validation/test cần phản ánh đối tượng triển khai, chẳng hạn theo bệnh nhân, sản phẩm, camera, nhà máy hoặc thời gian.

### 2.1. Độ gần miền dữ liệu quan trọng hơn tên tập dữ liệu

Một backbone pretrained trên ảnh tự nhiên có thể chuyển tốt sang ảnh công nghiệp nếu hình dạng, texture và cấu trúc thị giác liên quan. Nhưng ảnh kính hiển vi, ảnh nhiệt hoặc ảnh đa phổ có thể khác đáng kể về thống kê và ngữ nghĩa. Trong trường hợp đó, checkpoint được pretrain trên dữ liệu chuyên ngành hoặc self-supervised pretraining trên ảnh đích không nhãn có thể đáng thử.

Không nên chỉ hỏi “pretrained trên ImageNet hay chưa?”. Cần hỏi:

- Ảnh pretraining có cùng loại cảm biến và dải phổ không?
- Độ phân giải và quy trình crop có làm mất tín hiệu quan trọng không?
- Nhãn pretraining có liên quan đến tác vụ đích không?
- Dữ liệu tiền huấn luyện có chứa ảnh trùng hoặc gần trùng benchmark/test không?
- Giấy phép, điều khoản sử dụng và nguồn checkpoint có phù hợp dự án không?

## 3. Các họ backbone thường gặp

| Họ / ví dụ | Đặc điểm | Thường phù hợp khi | Điểm cần cân nhắc |
|---|---|---|---|
| **ResNet** | CNN residual, hệ sinh thái rộng, dễ làm baseline | Dataset vừa/nhỏ, cần mô hình ổn định, transfer phổ biến | Backbone sâu có thể nặng hơn model mobile |
| **EfficientNet** | Cân bằng depth, width và resolution theo thiết kế compound scaling | Muốn trade-off accuracy/compute | Tốc độ phụ thuộc phần cứng và kernel hỗ trợ |
| **MobileNet** | CNN nhẹ, depthwise separable convolution | Thiết bị biên, latency/điện năng thấp | Biểu diễn hoặc độ chính xác có thể hạn chế ở tác vụ khó |
| **ConvNeXt** | CNN hiện đại với nhiều thiết kế huấn luyện/khối cập nhật mới | Cần CNN mạnh, feature map thuận tiện cho vision tasks | Model lớn và resolution cao vẫn tốn compute |
| **ViT / DeiT** | Chia ảnh thành patch tokens và dùng self-attention | Có pretrained weights mạnh, cần biểu diễn toàn cục | Attention toàn cục tốn chi phí theo số token |
| **Swin Transformer** | Attention theo cửa sổ, cấu trúc phân cấp và nhiều mức feature | Detection/segmentation, ảnh có nhiều độ phân giải | Cấu hình, window size và checkpoint cần khớp |
| **CLIP image encoder** | Học biểu diễn ảnh liên kết với văn bản | Zero-shot, retrieval, few-shot hoặc phân loại có nhãn ngôn ngữ | Không mặc định tối ưu cho phân đoạn pixel hoặc nhãn chuyên biệt |
| **DINOv2 / self-supervised ViT** | Biểu diễn thị giác tự giám sát có thể tái sử dụng | Ít nhãn, retrieval, classification và một số tác vụ dense | Kích thước model và chi phí feature extraction |
| **SAM / SAM 2** | Mô hình phân đoạn theo prompt, có image encoder và mask decoder | Tạo mask tương tác hoặc khởi tạo nhãn phân đoạn | Không phải backbone classification dùng thay trực tiếp trong mọi tác vụ |

Đây là các nhóm ứng viên, không phải bảng xếp hạng. Phiên bản, checkpoint, pretraining corpus và cấu hình input có thể làm thay đổi đáng kể chất lượng cũng như chi phí.

### 3.1. CNN: locality và feature pyramid

CNN có inductive bias về tính cục bộ và chia sẻ trọng số. Các tầng sâu dần tăng receptive field và thường tạo feature map ở nhiều độ phân giải. Điều này hữu ích với detection, segmentation và bài toán cần thông tin vị trí.

ResNet là baseline tốt vì cấu trúc residual giúp huấn luyện mạng sâu và có nhiều checkpoint được hỗ trợ. EfficientNet và MobileNet tập trung nhiều hơn vào hiệu quả tham số/compute. ConvNeXt hiện đại hóa thiết kế CNN và có thể cạnh tranh tốt với Transformer khi được pretrain phù hợp.

### 3.2. ViT: patch tokens và attention

ViT chia ảnh thành các patch, biến mỗi patch thành token embedding rồi xử lý bằng Transformer. Nếu ảnh có kích thước \(H\times W\), patch size \(P\times P\), số patch xấp xỉ:

\[
N=\frac{H}{P}\frac{W}{P}.
\]

Với global self-attention, phần tính attention có độ phức tạp theo số cặp token xấp xỉ \(O(N^2)\). Tăng gấp đôi chiều cao và chiều rộng làm số token tăng khoảng 4 lần và số cặp token tăng khoảng 16 lần (nếu patch size giữ nguyên). Đây là lý do độ phân giải cao có thể đắt với ViT global attention.

ViT có thể học quan hệ toàn cục linh hoạt, nhưng thường hưởng lợi rõ từ pretraining quy mô lớn và augmentation phù hợp. Khi dữ liệu nhãn ít, một checkpoint ViT pretrained tốt có thể rất hữu ích; huấn luyện ViT lớn từ đầu trên vài trăm ảnh thường là lựa chọn rủi ro.

### 3.3. Swin và kiến trúc phân cấp

Swin Transformer dùng attention theo cửa sổ cục bộ và dịch chuyển cửa sổ giữa các tầng. Cách này hạn chế tương tác toàn cục ở mỗi block, giảm chi phí so với global attention khi ảnh lớn, đồng thời tạo feature ở nhiều mức phân giải. Vì vậy, Swin thường là ứng viên hợp lý cho detection và segmentation cần feature pyramid.

### 3.4. Vision foundation models

- **CLIP:** học liên kết ảnh–văn bản; hữu ích khi lớp đích có tên/mô tả ngôn ngữ hoặc cần retrieval. Zero-shot score cần được đánh giá trên dữ liệu đích, prompt cũng là một lựa chọn cần kiểm soát.
- **DINOv2:** học biểu diễn ảnh tự giám sát; có thể dùng frozen features, fine-tune hoặc trích đặc trưng cho tác vụ downstream.
- **SAM/SAM 2:** hướng đến phân đoạn dựa trên prompt (điểm, hộp, mask hoặc tín hiệu tương tác tùy phiên bản). Có thể giúp tạo nhãn hoặc hỗ trợ segmentation, nhưng không thay thế trực tiếp mọi backbone phân loại/phát hiện.

Foundation model thường lớn hơn và tốn tài nguyên hơn. Hãy kiểm tra license, yêu cầu sử dụng, phiên bản checkpoint, domain và cách tính latency trước khi đưa vào sản phẩm.

## 4. Chọn backbone theo quy mô dữ liệu có nhãn

Không có ngưỡng số ảnh chung áp dụng cho mọi lĩnh vực. 1.000 ảnh độc lập đa dạng có thể cung cấp tín hiệu khác hẳn 100.000 crop gần trùng từ một nguồn. Hãy xem số **đơn vị độc lập**, số lớp, độ đa dạng domain, độ nhiễu nhãn và mức gần với pretraining.

| Tình huống dữ liệu | Chiến lược khởi đầu | Vì sao |
|---|---|---|
| Rất ít nhãn, miền gần ảnh tự nhiên | Frozen backbone + linear probe; sau đó thử unfreeze một phần | Giảm số tham số cần cập nhật và nguy cơ overfit |
| Ít nhãn, miền đích khác xa pretraining | So sánh frozen features với fine-tune nhẹ; cân nhắc domain/self-supervised pretraining | Frozen representation có thể không chứa tín hiệu chuyên ngành |
| Dữ liệu vừa, nhãn tương đối sạch | Partial fine-tuning, mở dần các tầng sâu | Cân bằng khả năng thích nghi và ổn định |
| Nhiều dữ liệu đa dạng, nhãn tốt | Full fine-tuning và so nhiều họ backbone | Có đủ tín hiệu để cập nhật biểu diễn sâu |
| Dữ liệu không nhãn lớn nhưng nhãn ít | Self-supervised/domain-adaptive pretraining rồi fine-tune | Tận dụng cấu trúc ảnh đích |
| Dữ liệu nhiều nhưng rất mất cân bằng | Chọn backbone theo compute; chú trọng sampler/loss/metric theo lớp | Backbone lớn không tự giải quyết thiếu mẫu lớp hiếm |

### 4.1. Ít dữ liệu: frozen features là baseline, không phải kết luận cuối

Khi dữ liệu nhãn rất ít, đóng băng backbone và chỉ huấn luyện head có một số lợi thế:

- Ít tham số được cập nhật, training nhanh.
- Ít nguy cơ phá vỡ biểu diễn pretrained.
- Có thể trích feature một lần rồi thử nhiều head tuyến tính.
- Dễ xác định liệu biểu diễn pretrained đã phân tách lớp đích ở mức cơ bản hay chưa.

Nhược điểm là backbone không thích nghi với domain mới. Nếu frozen model không nhận ra texture, cấu trúc hoặc tín hiệu quan trọng của ảnh đích, cần thử mở một vài stage cuối, fine-tune toàn bộ với learning rate nhỏ hoặc tìm checkpoint pretrained gần miền hơn.

### 4.2. Nhiều dữ liệu: fine-tune toàn bộ có thể tận dụng domain

Khi có nhiều mẫu độc lập, đa dạng và nhãn chất lượng tốt, full fine-tuning có thể giúp backbone điều chỉnh các tầng sâu và cả tầng thấp theo dữ liệu đích. Tuy nhiên, nhiều ảnh không đồng nghĩa dữ liệu độc lập: các crop từ cùng video, bệnh nhân hoặc sản phẩm vẫn có tương quan.

Với domain shift mạnh, mở toàn bộ model ngay ở learning rate cao có thể làm mất biểu diễn hữu ích (*catastrophic forgetting*). Nên bắt đầu bằng learning rate nhỏ cho backbone, head learning rate lớn hơn, warmup nếu cần và theo dõi validation theo nhóm.

## 5. Chọn theo loại nhiệm vụ thị giác

| Nhiệm vụ | Backbone/đặc điểm nên ưu tiên | Những gì head/neck cần |
|---|---|---|
| Image classification | ResNet, EfficientNet, ConvNeXt, ViT hoặc CLIP/DINO features | Global pooling/CLS token + classifier |
| Object detection | CNN/Transformer có feature maps nhiều scale; ví dụ ResNet, ConvNeXt, Swin | FPN/neck, region/query head, box/class heads |
| Semantic segmentation | Backbone phân cấp, feature đa độ phân giải; CNN hoặc Swin | Decoder/upsampling, pixel-level logits |
| Instance segmentation | Feature map đa scale và biểu diễn vị trí tốt | Detection head + mask head |
| Keypoint/pose | Giữ thông tin không gian và resolution phù hợp | Heatmap hoặc coordinate head |
| Image retrieval | Embedding có tính phân biệt và metric learning phù hợp | Projection/normalization và distance search |
| Few-shot / open-vocabulary | CLIP hoặc self-supervised representation là ứng viên | Prompt/prototype hoặc similarity head |

**Classification backbone không tự động là backbone tốt nhất cho segmentation.** Một classifier thường kết thúc bằng global pooling và có thể bỏ mất thông tin vị trí. Với dense prediction, cần các feature map trung gian hoặc một decoder có thể khôi phục độ phân giải.

## 6. Ngân sách: training, inference và phần cứng

Một backbone phải phù hợp cả quá trình huấn luyện lẫn môi trường triển khai.

| Ràng buộc | Đại lượng nên đo | Cách giảm chi phí có thể thử |
|---|---|---|
| GPU memory khi train | Peak allocated/reserved memory, batch tối đa | Giảm batch/resolution, AMP, checkpointing, freeze stage |
| Thời gian train | Seconds/epoch, tổng GPU-hours, số lần thử | Frozen feature extraction, model nhỏ, cache features |
| Inference latency | p50/p95, batch size thực tế, preprocessing + model | Mobile backbone, quantization, tối ưu runtime |
| Throughput | Images/second ở batch/luồng mục tiêu | Batch inference, kernel tối ưu, pipeline song song |
| Model footprint | Số tham số, kích thước checkpoint | Backbone nhỏ, pruning/quantization sau kiểm chứng |
| Điện năng/thiết bị | Mức tiêu thụ và nhiệt độ trong điều kiện triển khai | Model nhẹ, giảm resolution, tăng hiệu quả pipeline |

### 6.1. Độ phân giải ảnh có thể làm chi phí tăng nhanh

Với CNN, số vị trí feature map ở các tầng đầu thường tỷ lệ gần với \(H\times W\); tăng gấp đôi cả chiều cao và chiều rộng có thể làm compute/activation ở những tầng đó tăng xấp xỉ 4 lần.

Với ViT patch size cố định, số token tỷ lệ \(H W\), còn global attention có phần chi phí tỷ lệ \(N^2\). Tăng gấp đôi mỗi chiều ảnh có thể làm phần attention tăng xấp xỉ 16 lần. Mức tăng thực tế còn phụ thuộc các tầng MLP, attention implementation, windowing và phần cứng.

**Đừng giảm resolution tùy tiện** nếu lỗi cần phát hiện rất nhỏ. Thay vào đó, so sánh crop/tiling, multi-scale, patch size, feature pyramid hoặc kiến trúc phù hợp. Mỗi thay đổi phải được đánh giá trên cùng split và metric.

### 6.2. Frozen feature extraction giúp tiết kiệm khi thử nhiều head

Nếu backbone được đóng băng và preprocessing xác định, có thể trích feature train/validation một lần rồi huấn luyện nhiều classifier head trên feature đó. Điều này tiết kiệm thời gian khi thử linear classifier hoặc các phương pháp downstream đơn giản.

Không dùng cache features nếu backbone còn thay đổi trọng số; feature cache sẽ trở nên lỗi thời sau mỗi lần update. Cache cũng cần gắn với phiên bản checkpoint, preprocessing, độ phân giải và manifest dữ liệu để tránh dùng nhầm.

### 6.3. Số tham số không phải latency

Hai model có số tham số gần nhau có thể có tốc độ khác nhau vì kernel, memory access, layout, operator fusion và mức hỗ trợ của phần cứng. Depthwise convolution có ít MACs nhưng không phải lúc nào cũng nhanh hơn convolution thường trên mọi GPU/CPU. Hãy benchmark bằng **batch size, resolution, precision và runtime thật**.

## 7. Các chiến lược transfer learning

### 7.1. Linear probing / frozen backbone

Đóng băng toàn bộ backbone, trích embedding, huấn luyện một linear head:

\[
z=f_{\theta_{\mathrm{pretrained}}}(x),\qquad
\hat y=Wz+b.
\]

Đây là phép kiểm tra nhanh chất lượng biểu diễn. Nếu linear probe đã tốt, pretrained features có thể phù hợp. Nếu kém, nguyên nhân có thể là domain shift, lớp đích cần tương tác phi tuyến hoặc preprocessing sai; chưa đủ để kết luận kiến trúc không phù hợp.

### 7.2. Partial fine-tuning

Đóng băng các tầng đầu, mở một hoặc vài stage cuối. Tầng thấp thường học đặc trưng tổng quát hơn, trong khi tầng sâu gần nhiệm vụ đích hơn; đây là xu hướng chứ không phải quy luật tuyệt đối. Với ảnh chuyên ngành rất khác, tầng thấp cũng có thể cần thích nghi.

Partial fine-tuning thường phù hợp khi dữ liệu vừa phải hoặc GPU memory hạn chế. Có thể mở dần thêm stage nếu validation cho thấy mô hình chưa thích nghi.

### 7.3. Full fine-tuning

Cho phép cập nhật toàn bộ backbone và head. Dùng khi có nhiều dữ liệu/regularization và muốn thích nghi sâu với domain đích. Thường dùng learning rate backbone nhỏ hơn head:

\[
\eta_{\mathrm{backbone}}<
\eta_{\mathrm{head}}.
\]

Nếu dùng cùng learning rate lớn cho mọi tầng, các trọng số pretrained có thể bị thay đổi quá mạnh trong những bước đầu.

### 7.4. Parameter-efficient fine-tuning

Các kỹ thuật như adapter hoặc LoRA thêm/điều chỉnh một lượng tham số nhỏ trong một số kiến trúc Transformer. Chúng có thể giảm bộ nhớ optimizer và chi phí lưu checkpoint cho mỗi nhiệm vụ. Nhưng:

- Không phải mọi backbone vision đều hỗ trợ cùng một PEFT method.
- Adapter/LoRA vẫn cần forward/backward qua một phần mạng và có thể không giảm inference latency.
- Hiệu quả phụ thuộc vị trí gắn module, rank, dữ liệu và cách fine-tune.
- Cần so với frozen probe và partial/full fine-tuning trên cùng protocol.

## 8. Quy trình chọn backbone có kiểm soát

Một quy trình thực tế nên giới hạn số ứng viên ban đầu và ghi rõ lý do đưa từng ứng viên vào.

```mermaid
flowchart TD
    A["Xác định nhiệm vụ, đơn vị triển khai và metric"] --> B["Kiểm kê dữ liệu, domain, nhãn và split"]
    B --> C["Xác định budget: memory, latency, throughput, model size"]
    C --> D["Chọn 2-4 backbone có pretrained weights phù hợp"]
    D --> E["Kiểm tra preprocessing, license và nguồn pretraining"]
    E --> F["Chạy frozen/linear probe làm baseline"]
    F --> G["Thử partial hoặc full fine-tuning"]
    G --> H["So validation, chi phí và độ ổn định"]
    H --> I["Khóa cấu hình và checkpoint"]
    I --> J["Đánh giá test độc lập"]
```

### 8.1. Các bước cụ thể

1. **Xác định mục tiêu:** classification, detection, segmentation, retrieval hay tác vụ khác; xác định mẫu mới, bệnh nhân mới, camera mới hay domain mới.
2. **Chốt split:** group/time split nếu dữ liệu có phụ thuộc; giữ test ngoài quá trình lựa chọn.
3. **Đặt budget:** giới hạn GPU memory, thời gian train, latency p95, batch size, model size và thiết bị.
4. **Chọn ứng viên:** một baseline CNN phổ biến, một model nhẹ nếu có ràng buộc, và một kiến trúc/representation khác nếu có lý do.
5. **Kiểm tra checkpoint:** nguồn, license, pretraining data, input channels, normalization, resolution và version.
6. **Chạy frozen probe:** kiểm tra chất lượng biểu diễn với chi phí thấp.
7. **Fine-tune có kiểm soát:** partial/full/PEFT; thay đổi learning rate, augmentation hoặc regularization trong phạm vi validation.
8. **So sánh công bằng:** cùng dữ liệu, split, metric, ngân sách tuning và quy tắc checkpoint.
9. **Đánh giá vận hành:** benchmark inference trên phần cứng thật, đo p50/p95 và peak memory.
10. **Khóa lựa chọn:** chỉ sau đó mới mở test để báo cáo cuối.

### 8.2. Ma trận quyết định nhanh

| Dữ liệu và điều kiện | Ứng viên khởi đầu | Chế độ huấn luyện đầu tiên |
|---|---|---|
| Ít ảnh RGB, gần ảnh tự nhiên, GPU nhỏ | ResNet/EfficientNet nhỏ | Frozen head, sau đó unfreeze stage cuối |
| Ít ảnh nhưng cần ngữ nghĩa mở/văn bản | CLIP image encoder | Zero-shot/prototype hoặc linear probe |
| Ít nhãn, cần feature tổng quát mạnh | DINOv2 hoặc ViT pretrained phù hợp | Frozen feature, rồi partial fine-tune |
| Ảnh lớn, cần detection/segmentation | ResNet/ConvNeXt/Swin phân cấp | Backbone + neck/head, fine-tune stage |
| Nhiều ảnh đa dạng, compute đủ | ConvNeXt/ViT/Swin hoặc CNN mạnh | Full fine-tuning, so nhiều seed |
| Thiết bị edge, latency thấp | MobileNet/EfficientNet-Lite hoặc model triển khai tối ưu | Fine-tune, sau đó benchmark/quantize |
| CT/MRI hoặc ảnh chuyên ngành | Backbone domain-specific nếu có; CNN/ViT phù hợp | Kiểm tra channel/spacing, partial/full tune |
| Cần tạo mask tương tác | SAM/SAM 2 phù hợp phiên bản | Prompt-based evaluation hoặc adaptation theo use case |

Đây là điểm xuất phát để tạo shortlist. Không coi các hàng là công thức cố định; phải kiểm tra checkpoint cụ thể và dữ liệu thực.

## 9. Ví dụ PyTorch: fine-tune ResNet pretrained

Ví dụ dùng ResNet-50 pretrained từ torchvision cho bài toán phân loại ảnh có 5 lớp. Ta đóng băng backbone ban đầu, thay classifier, rồi mở `layer4` để fine-tune một phần. Đây là baseline minh họa; số lớp, resolution, augmentation và mức mở tầng cần điều chỉnh theo dữ liệu.

### 9.1. Nạp trọng số và thay head

```python
import copy
import torch
from torch import nn
from torchvision.models import resnet50, ResNet50_Weights

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
num_classes = 5

weights = ResNet50_Weights.DEFAULT
model = resnet50(weights=weights)

# Đóng băng toàn bộ backbone.
for parameter in model.parameters():
    parameter.requires_grad = False

# Thay classifier theo số lớp đích.
in_features = model.fc.in_features
model.fc = nn.Linear(in_features, num_classes)

# Mở stage cuối để thích nghi với domain đích.
for parameter in model.layer4.parameters():
    parameter.requires_grad = True

model = model.to(device)
```

`ResNet50_Weights.DEFAULT` trỏ tới bộ trọng số mặc định mà phiên bản torchvision đang cài đặt cung cấp. Khi tái lập, hãy ghi rõ phiên bản torchvision và tên enum/checkpoint; không giả định `DEFAULT` luôn trỏ đến cùng artifact ở mọi phiên bản tương lai.

### 9.2. Preprocessing và augmentation

Trọng số pretrained thường đi kèm preprocessing khuyến nghị. Với ImageNet weights, normalization RGB phổ biến dùng mean/std tương ứng của bộ trọng số. Tập train có thể dùng augmentation hợp lý, còn validation/test dùng phép resize/crop và normalization xác định.

```python
from torchvision import transforms

train_transform = transforms.Compose([
    transforms.RandomResizedCrop(224),
    transforms.RandomHorizontalFlip(p=0.5),
    transforms.ToTensor(),
    transforms.Normalize(
        mean=(0.485, 0.456, 0.406),
        std=(0.229, 0.224, 0.225),
    ),
])

eval_transform = transforms.Compose([
    transforms.Resize(256),
    transforms.CenterCrop(224),
    transforms.ToTensor(),
    transforms.Normalize(
        mean=(0.485, 0.456, 0.406),
        std=(0.229, 0.224, 0.225),
    ),
])
```

Các phép augmentation phải giữ nhãn và phù hợp domain. Ví dụ lật ngang có thể không hợp với ảnh chữ, ảnh y tế có định hướng giải phẫu hoặc ảnh công nghiệp mà hướng sản phẩm mang ý nghĩa. Nếu dùng checkpoint có preprocessing riêng, hãy theo đúng yêu cầu của checkpoint đó.

### 9.3. Optimizer với learning rate riêng

```python
optimizer = torch.optim.AdamW(
    [
        {"params": model.layer4.parameters(), "lr": 1e-5},
        {"params": model.fc.parameters(), "lr": 1e-4},
    ],
    weight_decay=1e-4,
)
criterion = nn.CrossEntropyLoss()
```

Head được khởi tạo mới nên có thể cần learning rate cao hơn backbone pretrained. Hai giá trị trên chỉ là ví dụ để bắt đầu; cần chọn bằng validation và điều chỉnh theo batch size, optimizer, domain gap và số lượng dữ liệu.

### 9.4. Huấn luyện và chọn checkpoint theo validation

Giả sử `train_loader` và `val_loader` đã được tạo từ split hợp lệ. Nếu batch nhỏ, BatchNorm trong ResNet có thể có running statistics không ổn định. Hàm dưới giữ các BatchNorm ở eval mode trong lúc fine-tune; với batch đủ lớn và domain phù hợp, có thể thử cập nhật thống kê BatchNorm như một ablation riêng.

```python
def train_mode_with_frozen_bn(model):
    model.train()
    for module in model.modules():
        if isinstance(module, nn.BatchNorm2d):
            module.eval()

@torch.inference_mode()
def evaluate_classifier(model, loader, device):
    model.eval()
    loss_sum = 0.0
    correct = 0
    count = 0
    for images, labels in loader:
        images = images.to(device)
        labels = labels.to(device, dtype=torch.long)
        logits = model(images)
        loss_sum += nn.functional.cross_entropy(
            logits, labels, reduction="sum"
        ).item()
        correct += (logits.argmax(dim=1) == labels).sum().item()
        count += labels.numel()
    if count == 0:
        raise ValueError("Validation loader rỗng")
    return loss_sum / count, correct / count

best_val_loss = float("inf")
best_state = None
best_epoch = None
patience = 8
wait = 0

for epoch in range(1, 31):
    train_mode_with_frozen_bn(model)
    for images, labels in train_loader:
        images = images.to(device)
        labels = labels.to(device, dtype=torch.long)
        optimizer.zero_grad(set_to_none=True)
        logits = model(images)
        loss = criterion(logits, labels)
        loss.backward()
        optimizer.step()

    val_loss, val_accuracy = evaluate_classifier(
        model, val_loader, device
    )
    print(
        f"epoch={epoch:02d} "
        f"val_loss={val_loss:.4f} "
        f"val_accuracy={val_accuracy:.4f}"
    )

    if val_loss < best_val_loss:
        best_val_loss = val_loss
        best_state = copy.deepcopy(model.state_dict())
        best_epoch = epoch
        wait = 0
    else:
        wait += 1

    if wait >= patience:
        break

if best_state is None:
    raise RuntimeError("Không lưu được checkpoint tốt nhất")
model.load_state_dict(best_state)
model.eval()
print("Selected epoch:", best_epoch)
```

Ví dụ này minh họa cách chọn checkpoint bằng validation loss. Trong dự án thật, có thể chọn macro-F1 hoặc metric khác phù hợp lớp mất cân bằng; khi đó phải đổi quy tắc so sánh theo đúng chiều metric. Không dùng test để điều chỉnh patience, learning rate hoặc checkpoint.

Sau khi đã khóa model và toàn bộ preprocessing, mới đánh giá test độc lập:

```python
# Chỉ chạy sau khi đã khóa mọi lựa chọn phát triển.
test_loss, test_accuracy = evaluate_classifier(
    model, test_loader, device
)
print("Final test:", test_loss, test_accuracy)
```

## 10. Những điều cần kiểm tra khi dùng checkpoint pretrained

### 10.1. Input channels và ảnh không phải RGB

Nhiều checkpoint được huấn luyện với ảnh RGB ba kênh. Nếu ảnh đích là grayscale, depth, thermal hoặc multispectral, có một số lựa chọn:

- Lặp grayscale thành ba kênh nếu điều đó hợp lý và chấp nhận được.
- Thay convolution đầu tiên để nhận số kênh mới; cần khởi tạo trọng số có chủ đích.
- Dùng một stem riêng để ánh xạ input channels sang số channels backbone mong đợi.
- Tìm checkpoint đã pretrain trên modality gần hơn.

Không nên ghép ba band multispectral bất kỳ vào RGB rồi giả định normalization ImageNet vẫn phù hợp. Cần xác định thứ tự band, dải giá trị và phép chuẩn hóa dựa trên train.

### 10.2. Resolution và crop

Checkpoint có thể được huấn luyện ở 224×224 nhưng tác vụ đích cần chi tiết nhỏ. Có thể thử resolution cao hơn nếu kiến trúc hỗ trợ, nhưng cần:

- Kiểm tra positional embeddings của ViT có cần nội suy không.
- Kiểm tra BatchNorm/feature stride và head có phù hợp không.
- Tăng memory/compute và điều chỉnh batch size.
- Đánh giá crop/tiling để giữ vật thể nhỏ.
- So sánh ở cùng quy tắc validation và test.

Với ảnh lớn, tiling có thể làm tăng số lần inference trên mỗi ảnh; latency sản phẩm phải tính cả bước chia tile và hợp nhất kết quả.

### 10.3. BatchNorm và batch nhỏ

BatchNorm dùng thống kê batch khi train và running statistics khi eval. Khi batch rất nhỏ hoặc phân phối đích khác nhiều, running stats có thể không ổn định. Có thể:

- Giữ BatchNorm ở eval mode trong khi fine-tune phần còn lại.
- Fine-tune running stats với batch đủ lớn.
- Dùng GroupNorm/LayerNorm trong kiến trúc mới nếu phù hợp.

Đây là quyết định cần được kiểm chứng; đóng băng BatchNorm không phải quy tắc tuyệt đối cho mọi dataset.

### 10.4. License, dữ liệu và contamination

Trước khi dùng checkpoint, kiểm tra:

- Nguồn tải và checksum/version.
- License của code, weights và dữ liệu pretraining.
- Điều khoản dùng cho nghiên cứu hay thương mại.
- Có dữ liệu benchmark/test trùng hoặc gần trùng trong pretraining corpus không.
- Có yêu cầu attribution hoặc giới hạn phân phối model không.

Nếu checkpoint đã nhìn thấy ảnh test hoặc ảnh gần trùng, đánh giá không còn cùng điều kiện với mô hình inductive chưa từng thấy test. Phải công bố phạm vi exposure và không diễn giải điểm số như khả năng tổng quát hóa hoàn toàn độc lập.

## 11. Đánh giá ứng viên công bằng

Khi so backbone, giữ các yếu tố khác nhất quán nhất có thể:

| Thành phần | Quy tắc so sánh |
|---|---|
| Split dữ liệu | Cùng train/validation/test hoặc cùng outer folds |
| Metric | Chọn trước metric chính và metric phụ |
| Resolution | Ghi rõ; nếu khác nhau, coi là một phần của cấu hình và báo compute |
| Augmentation | Công bố theo model; tránh để một ứng viên có lợi thế do pipeline không tương đương |
| Search budget | Số lần thử hoặc compute tuning tương đương |
| Fine-tuning | Ghi frozen/partial/full/PEFT và các stage mở |
| Optimizer/LR | Ghi parameter groups và scheduler |
| Seeds | Chạy nhiều seed nếu ngân sách cho phép; không chỉ báo seed tốt nhất |
| Compute | Thời gian train, peak memory, latency và throughput |
| Checkpoint | Chọn bằng validation; test chỉ đánh giá sau khi khóa |

### 11.1. Metric phải phù hợp nhiệm vụ

- Classification mất cân bằng: macro-F1, balanced accuracy, recall lớp quan trọng và confusion matrix.
- Detection: mAP theo IoU thresholds, AP theo kích thước vật thể và latency.
- Segmentation: Dice/IoU theo lớp, metric theo đối tượng và vùng khó.
- Retrieval: Recall@K, mAP hoặc metric ranking theo protocol.
- Triển khai thực tế: p50/p95 latency, throughput, memory và độ ổn định theo camera/nhà máy.

Một backbone có accuracy tổng cao nhưng bỏ sót lớp lỗi hiếm có thể không phù hợp. Không nên chọn chỉ theo một metric tổng hợp nếu chi phí nghiệp vụ không đối xứng.

### 11.2. Benchmark latency đúng điều kiện

Đo trên đúng phần cứng triển khai, với:

- Batch size thực tế (batch 1 nếu hệ thống xử lý từng ảnh).
- Resolution và precision thực tế.
- Cùng cách tính preprocessing, resize, normalization và postprocessing.
- Warmup trước khi đo; đồng bộ GPU khi cần đo thời gian.
- Nhiều lần chạy để báo p50/p95, không chỉ một lần.

Latency model-only có thể thấp nhưng pipeline đầy đủ chậm do decode ảnh, resize, chuyển device, NMS hoặc tile merge. Báo riêng và tổng hợp đúng mục tiêu sản phẩm.

## 12. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chọn backbone chỉ theo benchmark công bố | Điều kiện dữ liệu/compute khác dự án | Benchmark trên split và phần cứng đích |
| Coi số crop là số mẫu độc lập | Overestimate lượng thông tin | Đếm bệnh nhân/sản phẩm/camera/nguồn độc lập |
| Dùng preprocessing sai checkpoint | Feature distribution lệch | Theo đúng normalization, channel order và resolution |
| Fine-tune toàn bộ với LR lớn | Làm hỏng biểu diễn pretrained | LR backbone nhỏ, warmup, mở tầng dần |
| Frozen backbone trong domain quá khác | Feature không thích nghi | Thử partial/full fine-tune hoặc domain pretraining |
| Đưa classifier head cũ vào tác vụ mới | Sai số lớp/ý nghĩa output | Thay head theo label space mới |
| BatchNorm cập nhật với batch rất nhỏ | Running stats nhiễu | Thử freeze BN hoặc cấu hình phù hợp |
| Dùng ViT resolution cao mà không tính token | OOM hoặc latency tăng mạnh | Tính token budget, thử patch/window/ảnh nhỏ hơn |
| Dùng Conv3D/Transformer lớn cho tác vụ nhỏ | Tốn compute không cần thiết | So baseline CNN nhẹ và 2D+temporal |
| So model với augmentation/search budget khác nhau | Kết luận thiếu công bằng | Ghi rõ pipeline và cân bằng ngân sách |
| Chọn checkpoint bằng test | Test trở thành validation | Chọn bằng validation, test sau khi khóa |
| Bỏ qua license/pretraining exposure | Rủi ro sử dụng và kết quả đánh giá không minh bạch | Kiểm tra nguồn, điều khoản và contamination |

## 13. Tình huống thực hành: phân loại lỗi trên dây chuyền sản xuất

Một nhà máy có 8.000 ảnh RGB từ 4 camera, gồm 6 loại lỗi. Nhiều ảnh chụp cùng sản phẩm và cùng ca sản xuất; lớp lỗi hiếm chỉ có vài chục sản phẩm độc lập. Hệ thống chạy trên một GPU tầm trung ở máy chủ nội bộ, mục tiêu p95 dưới 80 ms cho một ảnh 224×224. Đây là **tình huống giả định để thiết kế thí nghiệm**, không phải kết quả đo thực tế.

### 13.1. Phân tích trước khi chọn model

- Số ảnh 8.000 không phải 8.000 mẫu độc lập nếu nhiều ảnh cùng sản phẩm.
- Mục tiêu triển khai cần phát hiện sản phẩm/ca mới; split theo sản phẩm hoặc ca, không random từng ảnh.
- Lớp hiếm cần metric như macro-F1 và recall theo từng lớp, không chỉ accuracy.
- Input RGB 224×224 gần với ImageNet hơn ảnh thermal/multispectral; ImageNet pretrained là ứng viên hợp lý để baseline, nhưng cần kiểm tra lỗi rất nhỏ.
- p95 dưới 80 ms khiến latency thực tế và batch size 1 quan trọng, không thể chỉ so số tham số.

### 13.2. Shortlist hợp lý

| Ứng viên | Vai trò trong thí nghiệm | Chế độ đầu tiên |
|---|---|---|
| ResNet-50 pretrained | Baseline phổ biến, dễ tái lập | Frozen head, rồi mở layer4 |
| EfficientNet nhỏ | Ứng viên hiệu quả tài nguyên | Fine-tune head và stage cuối |
| MobileNet | Ứng viên ưu tiên latency | Fine-tune toàn bộ hoặc stage cuối |
| DINOv2/ViT phù hợp | Kiểm tra giá trị biểu diễn tự giám sát | Frozen feature/linear probe |

Không cần chạy tất cả nếu budget không cho phép. Có thể bắt đầu ba ứng viên: ResNet baseline, model nhẹ theo latency và một representation khác biệt (DINOv2 hoặc ViT pretrained).

### 13.3. Quy trình quyết định

1. Chia theo sản phẩm/ca và giữ một tập test gồm nhóm sản phẩm/ca độc lập.
2. Đo frozen probe cho ResNet và DINOv2; ghi macro-F1, recall lớp hiếm và thời gian trích feature.
3. Fine-tune một phần backbone trên development data; dùng augmentation chỉ khi giữ đúng ngữ nghĩa sản phẩm.
4. Chọn checkpoint bằng validation; chạy nhiều seed nếu có đủ ngân sách.
5. Benchmark p50/p95 trên GPU triển khai, batch 1, bao gồm preprocessing.
6. Chọn cấu hình đáp ứng đồng thời metric nghiệp vụ và latency; khóa model.
7. Đánh giá test độc lập và báo kết quả theo camera, ca và lớp lỗi.

Một model có macro-F1 cao hơn nhưng p95 vượt 80 ms có thể không phù hợp triển khai. Ngược lại, model nhẹ hơn một chút nhưng recall lớp lỗi nghiêm trọng thấp có thể không đạt yêu cầu. Quyết định cuối phải xét **ràng buộc chất lượng và vận hành cùng lúc**.

## 14. Bài tập tự luyện

**Câu 1 — Số mẫu độc lập.** Có 12.000 crop ảnh từ 40 bệnh nhân. Mục tiêu là dự đoán trên bệnh nhân mới. Vì sao không nên xem 12.000 crop là 12.000 mẫu độc lập khi chọn backbone và chia test?

**Câu 2 — Chọn họ kiến trúc.** Chọn ứng viên khởi đầu cho (a) phân loại ảnh RGB trên thiết bị edge; (b) segmentation ảnh độ phân giải cao; (c) retrieval ảnh theo mô tả văn bản; (d) video cần học chuyển động.

**Câu 3 — Frozen hay fine-tune?** Một bộ dữ liệu có ít nhãn nhưng ảnh đích rất khác ảnh tự nhiên. Nêu hai thí nghiệm nên chạy để kiểm tra biểu diễn pretrained và khả năng thích nghi.

**Câu 4 — ViT token budget.** Ảnh 224×224 dùng patch 16×16. Tính số patch tokens (bỏ qua class token). Nếu tăng ảnh lên 448×448 và giữ patch size, số token và số cặp token attention tăng bao nhiêu lần?

**Câu 5 — BatchNorm.** Khi fine-tune ResNet với batch size 4, tại sao running statistics của BatchNorm có thể không ổn định? Nêu một chiến lược và một thí nghiệm đối chứng.

**Câu 6 — Head.** Vì sao classifier head 1.000 lớp của ImageNet thường được thay khi target dataset có 8 lớp lỗi? Những gì nên giữ lại?

**Câu 7 — Ngân sách.** Model A có accuracy validation cao hơn nhưng p95 latency 120 ms; model B thấp hơn 1 điểm phần trăm nhưng p95 55 ms. Mục tiêu sản phẩm yêu cầu p95 dưới 80 ms. Cần cân nhắc những metric nào trước khi chọn?

**Câu 8 — Checkpoint.** Một nhóm chọn epoch tốt nhất bằng test accuracy sau khi chạy 50 epoch. Vì sao kết quả test không còn độc lập? Quy trình sửa là gì?

**Câu 9 — Grayscale và multispectral.** Nêu ba cách xử lý khi checkpoint RGB nhận đầu vào ảnh grayscale hoặc multispectral. Vì sao lặp ba kênh không phải lúc nào cũng phù hợp?

**Câu 10 — Pretraining contamination.** Một backbone pretrained tự giám sát trên toàn bộ ảnh benchmark, bao gồm ảnh test không nhãn. Điều này khác gì với đánh giá inductive? Cần báo cáo điều gì?

### Đáp án tự đối chiếu

1. Các crop cùng bệnh nhân có tương quan; mục tiêu là bệnh nhân mới nên chia theo **patient ID**. Số bệnh nhân độc lập là đơn vị quan trọng hơn số crop.
2. (a) MobileNet/EfficientNet nhỏ; (b) backbone phân cấp có feature đa độ phân giải như ResNet/ConvNeXt/Swin; (c) CLIP image encoder là ứng viên tự nhiên; (d) Conv3D hoặc CNN 2D theo frame + temporal module.
3. So frozen feature/linear probe với partial fine-tuning hoặc domain-specific/self-supervised pretraining; dùng split theo thực thể và validation để đánh giá.
4. \(224/16=14\) patch mỗi chiều, nên \(N=14^2=196\). 448/16=28 mỗi chiều, \(N=784\), gấp 4 lần; số cặp attention \(N^2\) gấp \(4^2=16\) lần.
5. Batch nhỏ làm ước lượng mean/variance theo batch nhiễu. Có thể giữ BatchNorm ở eval mode khi fine-tune; đối chứng là cập nhật running stats với cùng split, seed và ngân sách.
6. Head cũ ánh xạ sang label space ImageNet, không tương ứng 8 lớp đích. Giữ backbone pretrained và thay classifier head thành 8 logits.
7. B cần đáp ứng p95 dưới 80 ms; so macro-F1/recall lớp quan trọng, confusion matrix, latency đầy đủ pipeline, memory và độ ổn định theo camera. A không đạt ràng buộc latency hiện tại.
8. Test đã được dùng để chọn checkpoint nên trở thành validation. Chọn epoch bằng validation, khóa checkpoint rồi đánh giá test một lần theo protocol.
9. Lặp grayscale thành 3 kênh; thay stem đầu vào; hoặc dùng stem riêng ánh xạ modality sang backbone. Multispectral có ý nghĩa band và scale riêng, không thể tùy tiện gán vào RGB normalization.
10. Model đã nhìn thấy đặc trưng ảnh test trong pretraining, nên đó là exposure theo hướng transductive thay vì inductive hoàn toàn. Cần công bố corpus, cách dùng dữ liệu không nhãn, khả năng trùng benchmark và protocol đánh giá.

## Ghi nhớ

- **Backbone pretrained** cung cấp biểu diễn đã học; head phải được thay hoặc điều chỉnh theo nhiệm vụ đích.
- Chọn model theo **độ gần miền dữ liệu, số mẫu độc lập, loại nhiệm vụ, resolution và budget**, không chỉ theo tên hoặc số tham số.
- ResNet/EfficientNet/MobileNet/ConvNeXt là các ứng viên CNN; ViT/Swin khai thác Transformer theo cách khác; CLIP, DINOv2 và SAM phục vụ các mục tiêu representation/vision khác nhau.
- Ít nhãn có thể bắt đầu bằng frozen features/linear probe; dữ liệu và domain phù hợp hơn có thể cho phép partial hoặc full fine-tuning.
- Fine-tune backbone thường dùng learning rate nhỏ hơn head; cần xem xét BatchNorm, preprocessing, input channels và resolution.
- ViT global attention nhạy với số token; Conv3D/ảnh độ phân giải cao cũng có thể làm tăng memory và compute.
- Đánh giá cả chất lượng, latency p50/p95, throughput, peak memory và license/pretraining exposure.
- Chọn checkpoint và siêu tham số bằng validation; **test chỉ dùng sau khi đã khóa lựa chọn**.

Lựa chọn backbone có tiền huấn luyện là bài toán cân bằng giữa **biểu diễn, dữ liệu và ngân sách**. Một quy trình tốt bắt đầu từ mục tiêu triển khai, kiểm tra nguồn pretraining, tạo shortlist có lý do, so sánh fine-tuning công bằng và benchmark trên phần cứng thật. Nhờ vậy, kết quả mới giúp chọn kiến trúc thị giác phù hợp và có thể tái lập trong **AI_DEEP_LEARNING**.
