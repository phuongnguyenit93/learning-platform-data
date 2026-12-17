# Đánh giá kiến trúc trên cùng split, augmentation và lịch huấn luyện

Khi so sánh hai kiến trúc thị giác, điểm validation cao hơn chưa chắc đến từ kiến trúc tốt hơn. Kết quả còn phụ thuộc vào **mẫu dữ liệu được chia, preprocessing, augmentation, độ phân giải ảnh, optimizer, learning-rate schedule, ngân sách cập nhật, checkpoint được chọn và cách đo metric**. Nếu các yếu tố này thay đổi cùng lúc, ta không thể quy chênh lệch kết quả cho riêng kiến trúc.

Bài học thuộc chương **Kiến trúc thị giác** của mô-đun **AI_DEEP_LEARNING**. Mô-đun tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này tập trung vào thực nghiệm thị giác: CNN, Vision Transformer (ViT), mô hình hybrid và các biến thể backbone cho phân loại, detection hoặc segmentation.

**Nguyên tắc chính:** giữ cùng dữ liệu và giao thức đánh giá; kiểm soát augmentation và lịch huấn luyện; cấp ngân sách tuning tương đương; chạy nhiều seed; báo cáo đồng thời chất lượng và chi phí. Một phép so sánh công bằng phải xác định rõ đang đo **chất lượng kiến trúc dưới một recipe chung** hay **chất lượng tốt nhất mỗi kiến trúc đạt được sau một ngân sách tối ưu hóa tương đương**. Hai câu hỏi này liên quan nhưng không giống nhau.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Xây dựng câu hỏi và giả thuyết khi so sánh các kiến trúc thị giác.
2. Cố định cùng train/validation/test split và tránh leakage theo bệnh nhân, người chụp, video hoặc nguồn dữ liệu.
3. Thiết kế preprocessing và augmentation nhất quán giữa các kiến trúc.
4. Chọn lịch huấn luyện và ngân sách so sánh theo epoch, optimizer steps, số mẫu đã thấy hoặc compute.
5. Phân biệt thí nghiệm recipe chung với thí nghiệm tuning công bằng cho từng kiến trúc.
6. Đánh giá bằng cùng metric, quy tắc chọn checkpoint, nhiều seed và quy trình thống kê.
7. Báo cáo chất lượng, latency, throughput, VRAM, tham số và chi phí huấn luyện để lựa chọn kiến trúc có căn cứ.

## 2. Xác định chính xác câu hỏi so sánh

Trước khi chạy mô hình, cần viết rõ điều muốn kết luận. Ví dụ:

> Với cùng tập dữ liệu, cùng split, cùng preprocessing, augmentation, số optimizer updates và quy tắc chọn checkpoint, backbone A có đạt macro-F1 cao hơn backbone B hay không?

Hoặc:

> Trong cùng ngân sách tìm kiếm siêu tham số và cùng giới hạn GPU-hours, kiến trúc nào đạt trade-off tốt hơn giữa chất lượng, độ trễ và bộ nhớ?

Hai câu hỏi dẫn đến hai giao thức:

| Giao thức | Câu hỏi | Điều được giữ cố định |
| --- | --- | --- |
| **Recipe chung (controlled recipe)** | Nếu dùng cùng recipe, kiến trúc nào hoạt động tốt hơn? | Split, preprocessing, augmentation, optimizer/scheduler, batch hiệu dụng, số updates, validation và seed protocol. |
| **Tối ưu công bằng (equal tuning budget)** | Mỗi kiến trúc có thể đạt chất lượng nào khi được tối ưu với cùng nguồn lực? | Split, dữ liệu, search space hoặc ngân sách tuning, số lần thử, compute và quy tắc đánh giá. |

Không nên gọi một mô hình là “kém hơn về kiến trúc” chỉ vì nó được dùng learning rate hoặc regularization không phù hợp. Recipe chung trả lời câu hỏi kiểm soát; equal tuning budget trả lời câu hỏi thực dụng hơn về hiệu năng sau tối ưu. Báo cáo tốt có thể trình bày cả hai.

### Phân biệt biến độc lập và biến kiểm soát

- **Biến độc lập:** kiến trúc/backbone cần so sánh, ví dụ ResNet, ConvNeXt, ViT hoặc hybrid.
- **Biến phụ thuộc:** metric chất lượng, latency, throughput, memory, số tham số và chi phí train.
- **Biến kiểm soát:** split, dữ liệu, preprocessing, augmentation, batch protocol, optimizer, schedule, số bước, precision, checkpoint rule và môi trường.

Nếu một yếu tố bắt buộc phải khác giữa các kiến trúc, ghi rõ đó là một phần của câu hỏi. Ví dụ, dùng input resolution riêng cho ViT và CNN là so sánh **hệ thống được cấu hình tối ưu**, không còn là phép cô lập riêng tác động của backbone.

## 3. Cố định dataset và split

### Dùng cùng danh sách mẫu

Tạo một manifest có định danh ổn định cho từng mẫu, ví dụ `sample_id`, đường dẫn hoặc object key, nhãn, nhóm nguồn và split. Mọi kiến trúc phải đọc cùng manifest. Không chia lại ngẫu nhiên cho từng mô hình.

Một split chuẩn có thể gồm:

- **Train:** dùng cập nhật tham số và augmentation ngẫu nhiên.
- **Validation:** dùng chọn checkpoint, threshold và siêu tham số theo quy tắc đã định.
- **Test:** chỉ đánh giá cuối sau khi đã khóa cấu hình và quy trình chọn mô hình.

Nên lưu version dataset, split ID, hash manifest, số mẫu mỗi split và phân bố nhãn. Nếu có mẫu bị loại vì ảnh hỏng hoặc nhãn không hợp lệ, phải áp dụng cùng quy tắc cho mọi kiến trúc và ghi lại danh sách.

### Chia theo đơn vị độc lập của dữ liệu

Chia ngẫu nhiên từng ảnh có thể gây leakage nếu nhiều ảnh liên quan đến cùng đối tượng hoặc nguồn thu thập:

| Dữ liệu | Đơn vị nên cân nhắc để chia | Nguy cơ nếu chia sai |
| --- | --- | --- |
| Ảnh y tế | Bệnh nhân, lần khám hoặc cơ sở | Ảnh/crop cùng bệnh nhân xuất hiện ở train và test |
| Ảnh sản phẩm | Sản phẩm, phiên chụp hoặc catalog | Góc chụp gần trùng làm mô hình ghi nhớ |
| Ảnh từ camera | Camera, địa điểm, ngày hoặc video | Frame liền kề rò rỉ qua split |
| Ảnh vệ tinh | Khu vực địa lý, tile hoặc thời điểm | Tile chồng lấn hoặc cùng vùng xuất hiện hai phía |
| Ảnh sinh học | Cá thể, mẫu vật hoặc phiên thí nghiệm | Nhiều ảnh của cùng mẫu bị chia rải rác |

Chọn đơn vị chia theo cách hệ thống sẽ được sử dụng. Nếu mục tiêu là tổng quát hóa sang bệnh nhân mới, split theo bệnh nhân quan trọng hơn stratify từng ảnh. Có thể dùng stratification ở cấp nhóm để giữ phân bố nhãn hợp lý, nhưng không phá vỡ nhóm độc lập.

### Kiểm tra split trước khi huấn luyện

```python
def validate_splits(train_ids, valid_ids, test_ids):
    train_ids = set(train_ids)
    valid_ids = set(valid_ids)
    test_ids = set(test_ids)

    assert train_ids.isdisjoint(valid_ids)
    assert train_ids.isdisjoint(test_ids)
    assert valid_ids.isdisjoint(test_ids)
    assert train_ids and valid_ids and test_ids


# Mỗi kiến trúc nhận đúng các manifest này.
validate_splits(train_ids, valid_ids, test_ids)
```

Nếu có group ID, cũng phải kiểm tra các group không giao nhau giữa các split. Với detection/segmentation, giữ nguyên annotation và quy tắc xử lý ảnh không có object. Với multi-label, lưu phân bố từng nhãn và cân nhắc chiến lược iterative stratification ở cấp đơn vị độc lập nếu phù hợp.

## 4. Cố định preprocessing và input contract

Preprocessing biến ảnh thô thành tensor đầu vào. Các mô hình phải nhận dữ liệu từ cùng nguồn và theo quy tắc được mô tả:

- Giải mã ảnh và xử lý ảnh lỗi giống nhau.
- Quy định rõ RGB/BGR, alpha channel, bit depth và dải giá trị.
- Resize/crop/pad theo cùng kích thước và interpolation nếu mục tiêu là so sánh backbone trên cùng input.
- Chuẩn hóa theo mean/std đã định; không ước lượng lại từ validation/test.
- Xử lý aspect ratio, ảnh panorama hoặc ảnh kích thước thay đổi bằng cùng quy tắc.
- Với segmentation/detection, biến đổi ảnh và annotation đồng bộ để tọa độ mask/box vẫn chính xác.

### Kích thước ảnh và patch size

Input resolution ảnh hưởng trực tiếp đến độ khó và chi phí. Với ViT patch size $P$, ảnh vuông cạnh $R$ tạo khoảng:

$$
T=(R/P)^2
$$

patch tokens nếu $R$ chia hết cho $P$ và không tính class token. Self-attention toàn cục có chi phí theo chiều dài chuỗi tăng xấp xỉ bậc hai theo $T$ ở phần attention. CNN cũng tốn nhiều phép tính hơn khi feature map có độ phân giải cao, nhưng quy luật chi phí khác.

Vì vậy:

- **So sánh backbone trên cùng input:** dùng cùng resolution và quy tắc resize/crop nếu tất cả kiến trúc hỗ trợ.
- **So sánh cấu hình triển khai tốt nhất:** có thể dùng resolution khác nhau nhưng phải báo cáo đây là so sánh toàn bộ cấu hình, không cô lập kiến trúc.
- **So sánh nhiều resolution:** coi resolution là một biến thực nghiệm riêng và chạy đủ tổ hợp cần thiết, thay vì thay resolution chỉ cho một mô hình rồi kết luận về backbone.

Nếu ViT yêu cầu kích thước chia hết cho patch size, hãy chọn resolution chung thỏa điều kiện hoặc ghi rõ phép pad/crop bổ sung. Không âm thầm làm biến dạng ảnh của một kiến trúc.

### Chuẩn hóa theo pretrained weights

Một số pretrained checkpoint yêu cầu mean/std hoặc preprocessing riêng. Nếu đánh giá transfer learning, có thể cần tuân theo contract của pretrained weights. Khi đó hãy chọn một trong hai cách:

1. So sánh từ đầu với cùng normalization và không dùng pretrained weights.
2. So sánh pretrained transfer, dùng đúng preprocessing của từng checkpoint và ghi rõ nguồn, dữ liệu pretraining, recipe và mức khác biệt.

Không được trộn một mô hình pretrained với preprocessing bị sai chỉ để ép tất cả dùng cùng mean/std. Công bằng là kiểm soát đúng yếu tố cần so sánh và công khai các khác biệt có lý do.

## 5. Thiết kế augmentation công bằng

Augmentation tạo biến thể của ảnh train để cải thiện khả năng tổng quát hóa. Một chính sách có thể gồm:

- Hình học: random resized crop, horizontal flip, affine, rotation.
- Màu sắc: brightness, contrast, saturation, hue.
- Xóa/che: random erasing, cutout.
- Trộn mẫu: MixUp, CutMix hoặc mosaic trong một số bài toán.
- Nhiễu miền: blur, noise, compression hoặc biến đổi ánh sáng.

Augmentation chỉ áp dụng trong training trừ khi bài toán có một giao thức test-time augmentation được khai báo riêng. Validation/test mặc định dùng preprocessing xác định, không random crop hoặc color jitter.

### Cùng chính sách và cùng cường độ

Trong thí nghiệm recipe chung, mọi kiến trúc nên dùng cùng danh sách phép biến đổi, xác suất áp dụng, khoảng tham số, interpolation và fill mode; cùng thứ tự phép biến đổi khi thứ tự có ý nghĩa; cùng chính sách áp dụng cho ảnh và annotation.

Ví dụ, nếu CNN dùng random resized crop với scale [0.7, 1.0], horizontal flip xác suất 0.5 và color jitter xác suất 0.2, ViT cũng dùng cùng policy trong phép so sánh recipe chung. Không để một kiến trúc nhận augmentation mạnh hơn mà không ghi nhận.

### Seed và augmentation theo cặp

Cùng một seed global chưa chắc tạo đúng cùng augmentation cho từng ảnh giữa hai pipeline, vì kiến trúc hoặc loader có thể tiêu thụ RNG theo thứ tự khác. Nếu cần paired comparison chặt chẽ, có thể sinh tham số augmentation theo tuple **run_seed, epoch, sample_id, transform_id** để cùng ảnh ở cùng epoch nhận cùng biến đổi ở các mô hình.

Đây là lựa chọn hữu ích khi muốn giảm nhiễu do augmentation; không bắt buộc cho mọi nghiên cứu. Nếu augmentation có thiết kế khác biệt hợp lý theo kiến trúc, phải ghi rõ và xem đó là so sánh recipe/architecture package thay vì chỉ so backbone.

### Ví dụ khai báo augmentation và validation transform

```python
from torchvision import transforms

train_transform = transforms.Compose([
    transforms.RandomResizedCrop(
        size=224,
        scale=(0.7, 1.0),
        interpolation=transforms.InterpolationMode.BICUBIC,
    ),
    transforms.RandomHorizontalFlip(p=0.5),
    transforms.ColorJitter(
        brightness=0.2,
        contrast=0.2,
        saturation=0.2,
        hue=0.05,
    ),
    transforms.ToTensor(),
    transforms.Normalize(
        mean=(0.485, 0.456, 0.406),
        std=(0.229, 0.224, 0.225),
    ),
])

valid_transform = transforms.Compose([
    transforms.Resize(
        256,
        interpolation=transforms.InterpolationMode.BICUBIC,
    ),
    transforms.CenterCrop(224),
    transforms.ToTensor(),
    transforms.Normalize(
        mean=(0.485, 0.456, 0.406),
        std=(0.229, 0.224, 0.225),
    ),
])
```

Các con số trên là **policy minh họa**, không phải mặc định tối ưu cho mọi dataset. Cần chọn policy phù hợp miền dữ liệu; ví dụ vertical flip có thể vô nghĩa hoặc gây sai ngữ nghĩa với ảnh y tế/ảnh đường phố, còn horizontal flip có thể làm đổi nhãn ở một số tác vụ định hướng.

### Tránh augmentation làm đổi nhãn

Một phép biến đổi chỉ hợp lệ nếu nhãn vẫn đúng hoặc annotation được biến đổi tương ứng:

- Lật ảnh có chữ có thể tạo chữ ngược.
- Lật trái/phải ảnh y tế có thể làm mất thông tin bên cơ thể nếu nhãn phụ thuộc vị trí.
- Crop có thể loại bỏ toàn bộ object hoặc vùng tổn thương.
- MixUp/CutMix có thể làm thay đổi cách định nghĩa nhãn và metric.
- Với segmentation, mask phải dùng interpolation phù hợp (thường nearest-neighbor cho nhãn rời rạc), không nội suy tuyến tính như ảnh RGB.

Nếu dùng MixUp/CutMix hoặc augmentation chuyên biệt, hãy dùng cùng policy trong phép so sánh chung hoặc đưa vào một ablation riêng để đo ảnh hưởng của augmentation.

## 6. Cố định lịch huấn luyện và ngân sách cập nhật

Lịch huấn luyện bao gồm số epoch/steps, optimizer, learning rate, warmup, scheduler, weight decay, batch size, gradient accumulation và precision. Thay đổi các yếu tố này có thể tạo chênh lệch lớn ngang hoặc lớn hơn thay đổi backbone.

### Epoch không đủ để mô tả ngân sách

Nếu tập train có $N$ ảnh, batch size mỗi tiến trình là $B$, có $W$ tiến trình đồng bộ và tích lũy $A$ microbatch, batch hiệu dụng gần đúng:

$$
B_{\mathrm{eff}}=BWA.
$$

Gọi $M$ là số microbatch do DataLoader tạo trên mỗi rank trong một epoch. Số optimizer updates mỗi epoch là:

$$
S_{\mathrm{epoch}}=
\begin{cases}
\left\lceil M/A\right\rceil,&\text{nếu cập nhật cả nhóm accumulation cuối chưa đầy},\\
\left\lfloor M/A\right\rfloor,&\text{nếu bỏ nhóm accumulation cuối chưa đầy}.
\end{cases}
$$

Trong DDP, `len(loader)` thường là số microbatch trên mỗi rank, nên $M=\text{len(loader)}$. Nếu không dùng accumulation ($A=1$), mỗi microbatch tạo một optimizer step. Nếu nhóm cuối không đủ $A$ microbatch nhưng vẫn cập nhật, cần chuẩn hóa loss/gradient theo số mẫu thực tế trong nhóm; nếu bỏ nhóm cuối, lượng dữ liệu được dùng trong epoch sẽ ít hơn. Phải ghi rõ cách xử lý nhóm cuối.

Hai mô hình cùng 100 epoch nhưng batch size, world size hoặc accumulation khác nhau có thể có số optimizer updates và số ảnh mỗi update khác nhau. Khi so sánh, cần ghi cả **số mẫu đã xử lý, số optimizer steps và batch hiệu dụng**.

### Chọn một ngân sách chính

| Ngân sách | Giữ tương đương điều gì? | Phù hợp khi |
| --- | --- | --- |
| Cùng số epoch | Số lượt qua dataset | Dataset hữu hạn, batch protocol giống nhau |
| Cùng optimizer steps | Số lần cập nhật tham số | Muốn so quỹ đạo cập nhật và batch hiệu dụng giống nhau |
| Cùng số ảnh đã thấy | Lượng dữ liệu được xử lý | Batch size khác nhau hoặc muốn chuẩn hóa theo exposure |
| Cùng wall-clock/GPU-hours | Nguồn lực thời gian/phần cứng | Đánh giá năng suất thực tế hoặc triển khai có giới hạn |
| Cùng FLOPs/compute budget | Ước lượng lượng tính toán | So kiến trúc có chi phí mỗi bước khác nhau |

Không có ngân sách duy nhất đúng cho mọi câu hỏi. Nếu batch size và số ảnh/step giống nhau, cùng số optimizer steps cũng làm số ảnh đã thấy tương đương. Nếu một kiến trúc dùng batch nhỏ hơn vì giới hạn VRAM, cùng số epoch sẽ cho số updates khác. Nếu mục tiêu là mô hình tốt nhất trong 8 GPU-hours, cùng số epoch có thể không phản ánh mục tiêu triển khai.

Nên xác định một ngân sách chính trước khi chạy và báo thêm các đại lượng còn lại để người đọc hiểu trade-off.

### Lịch learning rate theo step

Với warmup $S_w$ bước và tổng $S_t$ optimizer steps, tiến độ của giai đoạn cosine sau warmup có thể chuẩn hóa:

$$
p=\frac{s-S_w}{S_t-S_w},\qquad S_w\le s<S_t.
$$

Lịch cosine là một ví dụ:

$$
\eta(s)=\eta_{\min}
+\frac{1}{2}(\eta_{\max}-\eta_{\min})
\left(1+\cos(\pi p)\right)
$$

cho giai đoạn sau warmup; warmup có thể tăng learning rate từ giá trị nhỏ tới $\eta_{\max}$. Cần định nghĩa chính xác scheduler được gọi theo optimizer step hay epoch, thời điểm bắt đầu/kết thúc warmup và cách resume.

Nếu hai kiến trúc dùng cùng tổng steps nhưng một scheduler được gọi theo epoch còn scheduler kia theo batch, chúng không thực sự dùng cùng schedule. Cần đồng bộ đơn vị và log learning rate theo `global_step`.

## 7. Optimizer, batch size và hyperparameter tuning

### Recipe chung không có nghĩa một learning rate luôn phù hợp

CNN và ViT có thể phản ứng khác nhau với learning rate, weight decay, warmup và batch size. Một recipe chung hữu ích để kiểm soát thí nghiệm, nhưng một learning rate duy nhất có thể thiên vị một họ kiến trúc.

Nên tổ chức thành hai tầng:

1. **Baseline chung:** cùng optimizer, schedule, batch hiệu dụng, augmentation và số updates; chọn một recipe hợp lý được định trước.
2. **Tuning có ngân sách ngang nhau:** mỗi kiến trúc được thử cùng số cấu hình hoặc cùng GPU-hours, cùng split và validation protocol; ghi search space và quy tắc chọn.

Không tune một mô hình 100 lần rồi so với mô hình khác chỉ chạy một cấu hình mặc định. Cũng không chọn siêu tham số dựa trên test.

### Những siêu tham số cần ghi

- Optimizer (SGD, AdamW...), momentum hoặc betas.
- Learning rate ban đầu, warmup, scheduler và min learning rate.
- Weight decay và quy tắc áp dụng decay cho bias/norm parameters.
- Batch size mỗi device, world size, accumulation steps.
- Gradient clipping nếu có.
- Label smoothing, loss weights và class weights.
- Mixed precision (FP32, FP16, BF16) và GradScaler nếu dùng.
- EMA/SWA nếu có, cùng quy tắc cập nhật và chọn checkpoint.

### Tuning công bằng

Một kế hoạch tuning có thể quy định cùng số trial cho từng kiến trúc, cùng số seed pilot và cùng giới hạn steps/trial; cùng cách chọn validation metric và cùng search strategy hoặc ngân sách compute tương đương; không dùng test để chọn trial; lưu toàn bộ trial, kể cả trial không tốt hoặc lỗi; sau tuning, chạy final seeds theo kế hoạch đã khóa.

Nếu dùng search space khác nhau vì kiến trúc có đặc tính riêng (ví dụ ViT cần warmup dài hơn), phải công khai lý do và ngân sách. Điều cần công bằng là cơ hội tối ưu và nguồn lực, không phải ép mọi họ kiến trúc dùng cùng một miền siêu tham số thiếu hợp lý.

## 8. Pretraining và chuyển giao

Pretraining có thể làm thay đổi mạnh kết quả so sánh. Khi một mô hình dùng pretrained weights còn mô hình khác train from scratch, chênh lệch không chỉ phản ánh kiến trúc.

| Giao thức | Thiết kế | Kết luận được phép |
| --- | --- | --- |
| Train from scratch | Mọi kiến trúc khởi tạo theo quy tắc tương ứng, không dùng weights ngoài | So sánh khả năng học từ dữ liệu train của bài toán dưới recipe đã định |
| Cùng nguồn pretraining | Dùng checkpoint pretrain có dữ liệu/nguồn tương đương, cùng quy tắc fine-tune | So sánh transfer learning dưới điều kiện pretraining được kiểm soát |
| Pretrained tốt nhất sẵn có | Mỗi kiến trúc dùng checkpoint mạnh nhất có thể tiếp cận | So sánh hệ thống thực dụng, không cô lập tác động riêng của backbone |

Khi báo cáo pretrained, nêu nguồn, phiên bản, dữ liệu pretraining và objective; weights có supervised, self-supervised hay distillation; layer freeze/unfreeze và head initialization; preprocessing bắt buộc của checkpoint; số bước fine-tune và ngân sách tuning.

Không được coi “cùng tên dataset pretraining” là bằng chứng dữ liệu tương đương nếu quy mô, phiên bản hoặc nhãn khác nhau.

## 9. Metric và quy trình đánh giá giống nhau

Metric phải phù hợp với tác vụ và được tính bằng cùng implementation/aggregation.

| Tác vụ | Metric thường dùng | Quy tắc cần cố định |
| --- | --- | --- |
| Classification | Accuracy, macro/micro-F1, balanced accuracy, AUROC/PR-AUC | Label mapping, class averaging, threshold và xử lý multi-label |
| Object detection | mAP, AP50/AP75, AP theo kích thước | IoU thresholds, max detections, NMS, class mapping |
| Semantic segmentation | mIoU, Dice, pixel accuracy | Ignore index, background, empty masks, macro/micro |
| Instance segmentation | Mask AP, box AP | IoU, matching, NMS và quy tắc instance |
| Keypoint/pose | OKS AP, PCK | Skeleton definition, visibility và normalization |

### Chọn checkpoint và threshold

- Dùng cùng validation split và cùng lịch validation.
- Chọn checkpoint theo cùng metric chính đã định trước.
- Nếu cần threshold, chọn threshold trên validation bằng cùng quy tắc.
- Không dùng test để chọn epoch, threshold, augmentation hoặc kiến trúc.
- Sau khi khóa mô hình, đánh giá test một lần theo protocol đã công bố.

Với classification lệch lớp, macro-F1 có thể phù hợp hơn accuracy; với detection, mAP phải dùng cùng IoU thresholds và NMS; với segmentation, phải thống nhất cách tính lớp rỗng. Không được thay metric sau khi xem kết quả test chỉ để một mô hình có điểm cao hơn.

### Validation/test transform

Validation và test nên có preprocessing xác định, không random augmentation. Nếu sử dụng multi-crop hoặc test-time augmentation, áp dụng cùng số crop/flip và cùng quy tắc tổng hợp cho mọi mô hình hoặc báo cáo như một protocol riêng.

Khi so sánh resolution khác nhau, không nên dùng center crop cho mô hình này nhưng resize toàn ảnh cho mô hình kia mà không nêu rõ. Thay đổi cách nhìn ảnh cũng thay đổi bài toán đánh giá.

## 10. Nhiều seed và phân tích chênh lệch

Một lần chạy có thể gặp khởi tạo thuận lợi hoặc augmentation thuận lợi. Nên chọn trước một danh sách training seeds, ví dụ:

$$
\mathcal S=\{11,22,33,44,55\}.
$$

Với so sánh A/B, dùng paired seeds và cùng split. Tính chênh lệch từng cặp:

$$
d_i=m_{A,i}-m_{B,i}.
$$

Sau đó báo:

$$
\bar d=\frac{1}{n}\sum_{i=1}^{n}d_i,\qquad
s_d=\sqrt{\frac{\sum_i(d_i-\bar d)^2}{n-1}}.
$$

Ví dụ giả định:

| Seed | CNN macro-F1 | ViT macro-F1 | CNN − ViT |
| ---: | ---: | ---: | ---: |
| 11 | 0.842 | 0.851 | -0.009 |
| 22 | 0.848 | 0.854 | -0.006 |
| 33 | 0.839 | 0.846 | -0.007 |
| 44 | 0.845 | 0.850 | -0.005 |
| 55 | 0.843 | 0.852 | -0.009 |

Đây là số liệu minh họa, không phải benchmark thực tế. Chênh lệch trung bình là $-0.0072$; cần xem độ phân tán và khoảng tin cậy của chênh lệch, không chỉ so hai giá trị tốt nhất.

### Báo cáo độ phân tán

Với mỗi kiến trúc, nên báo cáo metric từng seed hoặc bảng dữ liệu đủ để tái tính; mean và sample standard deviation; số run thành công, thất bại và lý do; nếu phù hợp, confidence interval hoặc median/IQR; chênh lệch theo cặp khi thiết kế paired.

Độ lệch chuẩn mô tả biến thiên giữa các run; standard error của mean là $s/\sqrt n$. Khoảng tin cậy phải ghi rõ phương pháp và đơn vị resampling. Nếu test gồm nhiều ảnh từ cùng bệnh nhân/camera, bootstrap ở cấp ảnh có thể đánh giá quá lạc quan; đơn vị resampling nên phù hợp group độc lập.

## 11. So sánh chất lượng với chi phí tính toán

Kiến trúc tốt không chỉ là kiến trúc có accuracy cao nhất. Cần xem chất lượng đạt được với chi phí nào:

| Nhóm | Đại lượng | Cách đo |
| --- | --- | --- |
| Kích thước | Số tham số, checkpoint size | Cùng quy tắc đếm, cùng precision lưu |
| Tính toán | MACs/FLOPs | Cùng input shape và quy ước một MAC bằng một hay hai FLOPs |
| Bộ nhớ | Peak GPU memory/VRAM | Cùng batch, resolution, precision và forward/backward protocol |
| Huấn luyện | Wall-clock, GPU-hours, energy nếu có | Cùng phần cứng và đo cả validation/checkpoint overhead |
| Suy luận | Latency, throughput | Cùng thiết bị, batch size, warmup, số lần lặp |
| Chất lượng | Metric chính và metric theo nhóm | Cùng split và evaluator |

### Đo latency đúng cách

Không nên đo một lần forward ngay sau khi khởi động CUDA. Cần:

1. Đặt model ở `eval()` và dùng `inference_mode()` khi benchmark inference.
2. Warmup một số lượt để kernel/autotuning và runtime ổn định.
3. Đồng bộ GPU trước/sau vùng đo khi dùng CUDA timing.
4. Đo nhiều lần, báo median hoặc phân vị phù hợp.
5. Giữ cố định batch size, resolution, precision, memory format và phần cứng.
6. Báo riêng latency batch 1 và throughput batch lớn nếu cả hai đều quan trọng.

Một mô hình có ít FLOPs hơn vẫn có thể chậm hơn nếu kernel không được tối ưu tốt hoặc truy cập bộ nhớ kém hiệu quả. Hãy đo trên phần cứng mục tiêu.

### Pareto frontier

Khi một kiến trúc có accuracy cao nhưng latency lớn, còn kiến trúc khác nhanh và nhẹ hơn, không có một lựa chọn tốt nhất cho mọi giới hạn. Có thể xem xét Pareto frontier: một cấu hình bị trội nếu có cấu hình khác vừa chất lượng không thấp hơn vừa chi phí không cao hơn, và ít nhất một tiêu chí tốt hơn.

Ví dụ, nếu A có mAP 0.42, latency 18 ms và B có mAP 0.41, latency 9 ms, lựa chọn phụ thuộc SLA và mức giảm chất lượng chấp nhận được. Cần nêu điều kiện triển khai thay vì chỉ xếp hạng theo một metric.

## 12. Mẫu protocol thực nghiệm

Một protocol nên được khóa trước khi chạy final seeds. Ví dụ dưới đây là schema minh họa:

```yaml
experiment_id: vision_backbone_comparison_v1
task: image_classification
dataset:
  version: dataset_snapshot_01
  split_id: group_split_100
  train_manifest_hash: "record hash"
  valid_manifest_hash: "record hash"
  test_manifest_hash: "record hash"
input:
  color_space: RGB
  resolution: 224
  interpolation: bicubic
  normalization: fixed_mean_std
augmentation:
  policy_id: vision_policy_v1
  random_resized_crop_scale: [0.7, 1.0]
  horizontal_flip_probability: 0.5
  color_jitter_probability: 0.2
training:
  batch_size_per_device: 64
  world_size: 1
  accumulation_steps: 1
  total_optimizer_steps: 30000
  optimizer: AdamW
  learning_rate: 0.0003
  warmup_steps: 1500
  scheduler: cosine
  weight_decay: 0.05
  precision: bf16
evaluation:
  primary_metric: macro_f1
  validation_interval_steps: 1000
  checkpoint_selection: best_validation_macro_f1
  test_evaluation: after_protocol_lock
runs:
  seeds: [11, 22, 33, 44, 55]
  paired_seeds: true
```

Giá trị trong YAML chỉ minh họa cách tổ chức. Không coi chúng là cấu hình khuyến nghị cho mọi dataset hoặc kiến trúc. Mỗi run cần ghi architecture name, model config, pretrained source, số tham số, best checkpoint, metric, thời gian, peak memory và trạng thái hoàn thành.

### Bảng kết quả nên có

| Kiến trúc | Pretraining | Input | Seeds | Metric mean ± std | Params | MACs | Latency | Peak VRAM |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CNN A | Scratch | 224 | 5 | Điền kết quả | Điền | Điền | Điền | Điền |
| CNN B | Scratch | 224 | 5 | Điền kết quả | Điền | Điền | Điền | Điền |
| ViT A | Scratch | 224 | 5 | Điền kết quả | Điền | Điền | Điền | Điền |
| Hybrid A | Scratch | 224 | 5 | Điền kết quả | Điền | Điền | Điền | Điền |

Không điền số ước lượng vào bảng kết quả thực tế. Nếu mỗi kiến trúc dùng pretraining khác nhau hoặc input resolution khác nhau, ghi rõ để người đọc không hiểu nhầm đây là so sánh backbone thuần túy.

## 13. Ví dụ cấu trúc chạy nhiều kiến trúc trên cùng protocol

Đoạn mã sau mô tả khung điều phối. Các hàm `build_model`, `build_loaders`, `train_and_validate` và `benchmark_model` được triển khai theo dự án; điều quan trọng là chúng nhận cùng manifest, transform policy và training budget.

```python
import random
import numpy as np
import torch


def seed_run(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


architectures = ["cnn_a", "cnn_b", "vit_a"]
seeds = [11, 22, 33, 44, 55]
all_results = []

for architecture in architectures:
    for seed in seeds:
        seed_run(seed)

        # Cùng split và policy; mỗi run có model/optimizer mới.
        train_loader, valid_loader = build_loaders(
            split_id="group_split_100",
            seed=seed,
            augmentation_policy="vision_policy_v1",
        )
        model = build_model(
            architecture=architecture,
            input_resolution=224,
        )

        run = train_and_validate(
            model=model,
            train_loader=train_loader,
            valid_loader=valid_loader,
            total_optimizer_steps=30000,
            validation_interval_steps=1000,
            seed=seed,
        )

        # Đánh giá test chỉ sau khi protocol/checkpoint đã khóa.
        all_results.append({
            "architecture": architecture,
            "seed": seed,
            "best_checkpoint": run["best_checkpoint"],
            "best_valid_metric": run["best_valid_metric"],
            "optimizer_steps": run["optimizer_steps"],
            "train_seconds": run["train_seconds"],
        })

print(all_results)
```

Để phép so sánh thực sự dùng cùng protocol, `build_loaders` phải trả về cùng danh sách sample ID và cùng evaluation transform; `train_and_validate` phải gọi scheduler theo đúng optimizer steps và lưu best theo cùng metric. Không được khởi tạo optimizer/scheduler bên ngoài run rồi tái sử dụng giữa các kiến trúc.

## 14. Các lỗi thường gặp khi so sánh kiến trúc

1. **Mỗi mô hình dùng split riêng:** metric khác nhau có thể do độ khó tập validation/test khác nhau.
2. **Chia ảnh thay vì chia group:** ảnh gần trùng, crop hoặc frame liên quan rơi vào cả train và test.
3. **Augmentation khác cường độ:** một mô hình nhận dữ liệu train khó hơn nhưng kết quả lại được quy cho backbone.
4. **Validation có random augmentation:** metric dao động do transform thay vì thay đổi trọng số.
5. **Input resolution khác nhau nhưng không ghi:** thay đổi độ khó, token count, receptive field và chi phí.
6. **So pretrained với scratch:** kết luận bị lẫn giữa kiến trúc và lợi thế dữ liệu/weights pretraining.
7. **Cùng epoch nhưng batch/updates khác:** ngân sách tối ưu hóa không tương đương.
8. **Scheduler gọi sai đơn vị:** một mô hình dùng schedule theo step, mô hình kia theo epoch.
9. **Một mô hình được tune nhiều hơn:** search budget không công bằng.
10. **Chọn checkpoint theo test:** test bị dùng trong quá trình lựa chọn.
11. **Metric/evaluator khác nhau:** NMS, IoU thresholds, ignore index hoặc averaging làm kết quả không so sánh được.
12. **Chỉ báo cáo seed tốt nhất:** che khuất độ biến thiên giữa các lần chạy.
13. **Chỉ báo cáo accuracy:** có thể che mất hiệu năng lớp hiếm hoặc chất lượng vùng nhỏ.
14. **Đo latency không warmup/không đồng bộ GPU:** số đo không phản ánh runtime thực.
15. **So FLOPs mà bỏ memory/latency:** compute lý thuyết không quyết định hoàn toàn tốc độ triển khai.
16. **Thay đổi nhiều yếu tố cùng lúc:** không thể xác định nguyên nhân gây chênh lệch.
17. **Không lưu config và manifest hash:** kết quả không thể kiểm tra lại.

## 15. Bài tập tự luyện

### Bài A — Nhận diện yếu tố gây nhiễu

Nhóm so sánh CNN và ViT trên cùng dataset nhưng CNN dùng random crop 160 × 160, batch size 128 và 100 epoch; ViT dùng center crop 224 × 224, batch size 64 và 100 epoch. ViT có accuracy cao hơn. Hãy nêu ít nhất bốn yếu tố khiến chưa thể kết luận ViT tốt hơn do kiến trúc.

### Bài B — Tính batch hiệu dụng

Một thí nghiệm dùng batch 32 mỗi GPU, 4 GPU DDP và accumulation 2. Tính batch hiệu dụng. Nếu loader có 800 microbatch mỗi rank và mọi nhóm accumulation đều đầy, có bao nhiêu optimizer steps mỗi epoch?

### Bài C — Epoch hay optimizer steps?

Hai kiến trúc được huấn luyện cùng 50 epoch nhưng một mô hình dùng batch 32, mô hình kia dùng batch 128 trên cùng dataset 12.800 ảnh, một GPU, không accumulation và giữ batch cuối. Tính optimizer steps mỗi epoch và tổng steps. Ngân sách nào đang khác?

### Bài D — Augmentation theo cặp

Hai pipeline cùng gọi `torch.manual_seed(42)` nhưng dùng DataLoader và transform khác nhau; ảnh đầu tiên trong epoch nhận crop khác nhau. Vì sao cùng seed chưa bảo đảm cùng augmentation? Nêu một cách tạo augmentation paired theo sample ID và epoch.

### Bài E — Pretraining

CNN được train from scratch, còn ViT dùng pretrained weights từ một tập ảnh lớn. Kết quả ViT tốt hơn. Hãy viết hai giao thức thực nghiệm bổ sung để phân biệt tác động của kiến trúc với tác động pretraining.

### Bài F — Chọn metric

Một tập dữ liệu có 95% ảnh âm tính và 5% ảnh dương tính. Hai mô hình có accuracy lần lượt 95.2% và 94.8%, nhưng chưa có macro-F1/recall. Có thể kết luận mô hình thứ nhất tốt hơn không? Cần báo cáo thêm metric nào?

### Bài G — Chất lượng và chi phí

Kiến trúc A có macro-F1 0.91, latency 28 ms và peak VRAM 8 GB. Kiến trúc B có macro-F1 0.90, latency 11 ms và peak VRAM 4 GB. Nếu thiết bị triển khai có giới hạn latency 15 ms và VRAM 6 GB, cấu hình nào khả thi hơn? Cần kiểm tra điều gì trước khi quyết định?

### Đáp án tự đối chiếu

**A.** Khác resolution/crop, augmentation (random so với center), batch size, số optimizer updates và có thể cả lịch learning rate/compute. Cần dùng cùng split, preprocessing/augmentation, batch protocol và ngân sách updates hoặc compute đã định trước; chạy nhiều seed và cùng evaluator.

**B.** Batch hiệu dụng $=32\times4\times2=256$. Optimizer steps mỗi epoch $=800/2=400$ vì 800 microbatch chia hết cho 2.

**C.** Batch 32: $12\,800/32=400$ steps/epoch, 50 epoch là 20.000 steps. Batch 128: $12\,800/128=100$ steps/epoch, 50 epoch là 5.000 steps. Cả hai thấy 640.000 lượt ảnh qua 50 epoch, nhưng số lần cập nhật khác nhau; batch hiệu dụng cũng khác nên dynamics tối ưu hóa không tương đương.

**D.** Các pipeline có thể tiêu thụ RNG theo thứ tự khác nhau, số worker/prefetch và transform khác nhau nên cùng global seed không ghép được phép biến đổi theo từng mẫu. Có thể tạo seed riêng từ hash ổn định của tuple (run_seed, epoch, sample_id, transform_id) rồi dùng generator cục bộ cho transform.

**E.** (1) Train cả hai from scratch trên cùng split, resolution, augmentation và ngân sách. (2) Dùng pretrained weights từ nguồn/dữ liệu tương đương cho cả hai, cùng quy tắc fine-tune và ngân sách. Nếu chỉ có pretrained checkpoint tốt nhất sẵn có, báo cáo đó là so sánh hệ thống thực dụng và mô tả rõ khác biệt pretraining.

**F.** Chưa thể kết luận. Với lệch lớp, accuracy có thể gần bằng baseline luôn dự đoán âm tính. Cần macro-F1, recall/sensitivity, precision, specificity, PR-AUC và confusion matrix; nếu có yêu cầu vận hành, báo recall tại precision hoặc false-positive rate mục tiêu.

**G.** B khả thi theo hai giới hạn nêu ra (11 ms và 4 GB); A vượt cả latency và VRAM. Trước quyết định cần xác nhận latency đo trên đúng thiết bị, batch size và precision triển khai, warmup/synchronization đúng, metric trên test độc lập, độ trễ tail (p95/p99), throughput và độ ổn định nhiều seed.

## 16. Checklist trước khi chạy so sánh kiến trúc

- [ ] Câu hỏi nghiên cứu xác định rõ so sánh recipe chung hay so sánh sau tuning công bằng.
- [ ] Tất cả mô hình dùng cùng dataset version, split ID và manifest sample/group.
- [ ] Đã kiểm tra không giao nhau giữa split ở cấp mẫu và group độc lập.
- [ ] Quy tắc decode, color space, resize/crop, interpolation và normalization được ghi.
- [ ] Input resolution và patch constraints được kiểm soát hoặc giải thích nếu khác.
- [ ] Training augmentation dùng cùng policy, xác suất và cường độ trong controlled comparison.
- [ ] Validation/test transform xác định và không có augmentation ngẫu nhiên ngoài protocol đã khai báo.
- [ ] Batch size, world size, accumulation, số optimizer steps và số ảnh đã thấy được ghi.
- [ ] Optimizer, learning rate, warmup, scheduler unit, weight decay và precision được khóa.
- [ ] Tuning budget và search space tương đương; không chọn theo test.
- [ ] Pretraining source, dữ liệu, objective và fine-tuning policy được công khai.
- [ ] Metric/evaluator, threshold, NMS, IoU và quy tắc aggregation giống nhau.
- [ ] Checkpoint được chọn theo validation bằng cùng quy tắc.
- [ ] Chạy nhiều seed, lưu từng run và báo mean/std hoặc thống kê phù hợp.
- [ ] Đo params, MACs/FLOPs, VRAM, train time, latency và throughput trên cùng môi trường.
- [ ] Báo cáo mọi khác biệt protocol và giới hạn diễn giải của kết luận.

**Kết luận:** So sánh kiến trúc thị giác đáng tin cậy đòi hỏi cùng split, preprocessing, augmentation, lịch huấn luyện và giao thức đánh giá, đồng thời cần ngân sách tuning và số lần chạy được thiết kế công bằng. Khi đánh giá CNN, ViT hoặc hybrid trong **AI_DEEP_LEARNING**, hãy phân biệt tác động của backbone với tác động của pretraining, resolution và recipe; báo cáo cả chất lượng lẫn chi phí triển khai. Chỉ khi các yếu tố này được kiểm soát và công khai, chênh lệch metric mới có thể được diễn giải đúng.
