# Phát hiện đối tượng hoặc phân đoạn ảnh với phân tích lỗi theo lớp

## Mục tiêu dự án

Xây dựng một pipeline thị giác máy tính, huấn luyện baseline pretrained và đánh giá lỗi theo từng lớp cũng như điều kiện dữ liệu. Dự án có hai track thay thế:

- **Track A — Object detection:** dự đoán bounding boxes, class labels và confidence scores.
- **Track B — Segmentation:** dự đoán class cho từng pixel (semantic segmentation) hoặc mask riêng cho từng instance (instance segmentation).

Chọn một track phù hợp với annotation và use case. Hai track dùng chung quy trình quản lý dữ liệu, huấn luyện, đánh giá, phân tích lỗi và báo cáo; output, loss và metric khác nhau.

Sau khi hoàn thành, người học có thể xác định task và tiêu chí thành công; audit annotation; thiết kế split tránh leakage; xây Dataset/DataLoader; fine-tune model pretrained; đánh giá metric tổng thể và per-class; phân loại false positives, false negatives, localization hoặc boundary errors; tạo error slices; thiết kế ablation dựa trên bằng chứng và lưu artifacts để tái lập.

Bài thuộc chương **Dự án thực hành** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Dự án kết hợp kiến thức về convolutional networks, vision architectures, detection/segmentation, data pipelines, model evaluation và experimental design.

> **Nguyên tắc thực hiện:** Không dừng ở một con số mAP hoặc mIoU. Cần biết model sai ở lớp nào, sai trong điều kiện nào, loại lỗi nào gây ảnh hưởng lớn nhất và thay đổi nào có thể giảm lỗi mà không làm suy giảm các lớp khác.

## 1. Chọn bài toán và track

### 1.1. Object detection

Output là tập đối tượng:

\[
\mathcal{D}(x)=\{(b_i,c_i,s_i)\}_{i=1}^{K},
\]

trong đó \(b_i=(x_{\min},y_{\min},x_{\max},y_{\max})\) là bounding box, \(c_i\) là class ID và \(s_i\) là confidence score. Chọn detection khi cần biết có những đối tượng nào và chúng nằm ở đâu, ví dụ phát hiện sản phẩm lỗi, xe, linh kiện hoặc thiết bị bảo hộ.

### 1.2. Semantic và instance segmentation

Semantic segmentation gán class cho từng pixel:

\[
\hat{Y}\in\{0,\ldots,C-1\}^{H\times W}.
\]

Các pixel cùng class thuộc một vùng chung; hai đối tượng cùng class không nhất thiết được tách riêng.

Instance segmentation tạo mask riêng cho từng object instance, thường kèm class và score. Chọn instance segmentation nếu cần phân biệt vật thể chồng lấn hoặc đếm từng đối tượng.

| Tiêu chí | Detection | Semantic segmentation | Instance segmentation |
|---|---|---|---|
| Annotation | Bounding boxes | Pixel masks | Mask riêng từng instance |
| Output | Boxes, classes, scores | Class map | Instance masks, classes, scores |
| Metric chính | AP/mAP | mIoU, Dice | Mask AP |
| Phân tích lỗi | Miss, false alarm, localization, class confusion | Pixel confusion, boundary, region omission | Missed instances, mask quality, merge/split |

Không chuyển đổi tùy tiện giữa box và mask nếu chuyển đổi làm thay đổi định nghĩa nhãn. Ghi rõ task và annotation protocol trước khi tạo split.

## 2. Xác định mục tiêu và phạm vi

Viết project brief trước khi huấn luyện:

- **Use case:** hệ thống hỗ trợ quyết định gì?
- **Input:** ảnh tĩnh hay frame video; độ phân giải; camera/thiết bị nào?
- **Output:** boxes, semantic map hay instance masks?
- **Classes:** danh sách class và ranh giới giữa chúng.
- **Operating conditions:** ánh sáng, khoảng cách, occlusion, motion blur, background.
- **Error cost:** bỏ sót hay báo nhầm gây hậu quả lớn hơn?
- **Deployment constraints:** latency, memory, hardware và batch/concurrency.
- **Success criteria:** metric tổng thể, metric theo lớp và ngưỡng vận hành.

Ví dụ, với kiểm tra lỗi sản phẩm, false negative có thể để lọt sản phẩm lỗi; false positive có thể tăng số lần kiểm tra thủ công. Hai loại lỗi cần được đánh giá riêng.

Mỗi class cần tên và ID ổn định, mô tả đối tượng được tính vào class, quy tắc xử lý vật thể bị che khuất/cắt khỏi khung hình/quá nhỏ, ví dụ positive/negative và quy tắc phân biệt với class gần nghĩa. Tạo annotation guide và quy trình adjudication nếu annotators bất đồng.

## 3. Chuẩn bị dữ liệu và annotation

### 3.1. Cấu trúc dữ liệu gợi ý

~~~text
project/
  data/images/{train,val,test}/
  data/annotations/{train,val,test}.json
  configs/experiment.yaml
  checkpoints/
  predictions/
  reports/
~~~

Có thể dùng COCO JSON, Pascal VOC XML, YOLO labels hoặc mask images nếu chuyển đổi bảo toàn semantics. Lưu manifest ánh xạ image ID, source group, split, dimensions và annotation version.

### 3.2. Annotation audit

Kiểm tra:

- Box coordinates nằm trong ảnh và có xmin < xmax, ymin < ymax.
- Class ID nằm trong danh sách cho phép.
- Không thiếu object thuộc annotation scope hoặc tạo box cho object ngoài scope.
- Mask đúng dimensions, class IDs và ignore index.
- Instance IDs không trùng trong cùng ảnh.
- Crowd/ambiguous/occluded objects có policy nhất quán.
- Ảnh hỏng, trùng lặp và metadata sai được phát hiện.

Với segmentation, kiểm tra overlay mask lên ảnh; dùng nearest-neighbor khi resize categorical masks. Bilinear interpolation có thể tạo class IDs không tồn tại.

Chọn mẫu ảnh đại diện để hai annotators gán nhãn độc lập hoặc một người gán và một người review. Đo disagreement phù hợp: box IoU/class disagreement cho detection; pixel disagreement/class IoU cho semantic masks; instance matching IoU và unmatched instances cho instance masks. Review trường hợp bất đồng và cập nhật guideline.

## 4. Chia train, validation và test

Không chia ngẫu nhiên từng ảnh nếu nhiều ảnh đến từ cùng video, camera burst, scene hoặc sản phẩm. Ảnh gần như giống nhau có thể rơi vào nhiều split và làm metric test cao giả tạo.

Ưu tiên split theo đơn vị độc lập phù hợp mục tiêu: video/camera session, scene/location, production batch, device/site, product/subject ID hoặc thời gian. Validation dùng để chọn hyperparameters, threshold và checkpoint. Test chỉ dùng cho đánh giá cuối sau khi khóa protocol.

Kiểm tra số ảnh và số instances/pixels theo class, kích thước object/region, occlusion/truncation, lighting, camera/site, scene density và background. Đừng chỉ stratify theo image-level labels nếu một ảnh có nhiều class.

## 5. Preprocessing và augmentation

Ghi rõ color order RGB/BGR, input resolution, resize policy, aspect ratio, padding/letterbox, normalization mean/std, interpolation và mask interpolation. Với detection, resize/pad phải cập nhật box coordinates. Với segmentation, ảnh và mask phải được biến đổi đồng bộ. Dùng bilinear/bicubic cho ảnh nhưng nearest-neighbor cho categorical masks để không tạo class IDs trung gian.

Có thể thử horizontal flip khi không đổi semantics, random scale/crop, brightness/contrast, blur/noise/compression, copy-paste hoặc mosaic cho detection và class-aware sampling cho class hiếm. Không dùng vertical flip hoặc color transforms máy móc nếu orientation/màu là đặc trưng class.

Augmentation chỉ áp dụng cho training. Validation/test giữ preprocessing deterministic. Nếu dùng test-time augmentation, ghi rõ và đo thêm latency.

## 6. Baseline cho Track A — Object detection

Một baseline là Faster R-CNN với ResNet-FPN pretrained; detector one-stage như RetinaNet hoặc YOLO-family có thể phù hợp hơn khi latency là ưu tiên.

### 6.1. Dataset contract của torchvision

Mỗi sample trả:

- Image: float32 tensor [3,H,W], pixel values trong [0,1].
- Target boxes: float32 tensor [N,4], format xyxy.
- Target labels: int64 tensor [N]. Background là ID 0; object classes bắt đầu từ 1.
- Target image_id: ID ảnh ổn định.

Ảnh không có object có boxes shape [0,4] và labels shape [0]. Không gán background như một box label trong target.

### 6.2. Dataset skeleton

Ví dụ giả định mỗi record có image_id ổn định, image path, boxes và class names. Mapping class phải chuyển sang contiguous IDs bắt đầu từ 1.

~~~python
import numpy as np
import torch
from PIL import Image
from torch.utils.data import Dataset


class DetectionDataset(Dataset):
    def __init__(self, records, class_to_label, transforms=None):
        self.records = records
        self.class_to_label = class_to_label
        self.transforms = transforms

    def __len__(self):
        return len(self.records)

    def __getitem__(self, index):
        record = self.records[index]
        image = Image.open(record["image_path"]).convert("RGB")
        width, height = image.size
        boxes = torch.as_tensor(
            record["boxes"], dtype=torch.float32
        ).reshape(-1, 4)
        labels = torch.as_tensor(
            [self.class_to_label[name] for name in record["classes"]],
            dtype=torch.int64,
        )

        if boxes.numel():
            if not torch.isfinite(boxes).all():
                raise ValueError("boxes chứa NaN hoặc Inf")
            if (boxes[:, 2] <= boxes[:, 0]).any():
                raise ValueError("box có width không dương")
            if (boxes[:, 3] <= boxes[:, 1]).any():
                raise ValueError("box có height không dương")
            if (boxes[:, 0] < 0).any() or (boxes[:, 1] < 0).any():
                raise ValueError("box có tọa độ âm")
            if (boxes[:, 2] > width).any() or (boxes[:, 3] > height).any():
                raise ValueError("box vượt image bounds")

        image = torch.from_numpy(
            np.asarray(image).copy()
        ).permute(2, 0, 1).float() / 255.0
        target = {
            "boxes": boxes,
            "labels": labels,
            "image_id": torch.tensor(
                record["image_id"], dtype=torch.int64
            ),
        }
        if self.transforms is not None:
            image, target = self.transforms(image, target)
        return image, target


def detection_collate_fn(batch):
    return tuple(zip(*batch))
~~~

Augmentation hình học phải cập nhật cả boxes và image; không áp dụng image-only transform lên detection sample.

### 6.3. Khởi tạo Faster R-CNN

num_classes bao gồm background:

~~~python
from torchvision.models.detection import (
    fasterrcnn_resnet50_fpn,
    FasterRCNN_ResNet50_FPN_Weights,
)
from torchvision.models.detection.faster_rcnn import FastRCNNPredictor


def build_detector(num_object_classes):
    weights = FasterRCNN_ResNet50_FPN_Weights.DEFAULT
    model = fasterrcnn_resnet50_fpn(weights=weights)
    in_features = model.roi_heads.box_predictor.cls_score.in_features
    model.roi_heads.box_predictor = FastRCNNPredictor(
        in_features, num_object_classes + 1
    )
    return model
~~~

Thay predictor để model trả đúng số classes của dataset mới. Ghi checkpoint/version torchvision và preprocessing của weights; API có thể khác giữa các phiên bản thư viện.

### 6.4. Training loop detection

Torchvision detection models trả dictionary loss khi ở train mode và nhận images/targets dạng lists:

~~~python
import torch


def train_one_epoch(model, loader, optimizer, device):
    model.train()
    total_loss = 0.0
    steps = 0
    for images, targets in loader:
        images = [image.to(device) for image in images]
        targets = [
            {key: value.to(device) for key, value in target.items()}
            for target in targets
        ]
        loss_dict = model(images, targets)
        loss = sum(loss_dict.values())
        if not torch.isfinite(loss):
            raise FloatingPointError("detection loss không hữu hạn")
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        optimizer.step()
        total_loss += float(loss.detach())
        steps += 1
    return total_loss / max(steps, 1)
~~~

Đây là skeleton một GPU/process. Với mixed precision, gradient clipping, distributed training hoặc scheduler, ghi rõ protocol và kiểm tra numerical stability. Loss giảm không đồng nghĩa AP tăng; cần validation evaluator.

## 7. Baseline cho Track B — Segmentation

### 7.1. Semantic segmentation với DeepLabV3

Với C classes, model trả logits [B,C,H,W]; target mask có shape [B,H,W] và dtype long. Mỗi pixel chứa class ID, không phải one-hot vector.

~~~python
import torch.nn as nn
from torchvision.models.segmentation import (
    deeplabv3_resnet50,
    DeepLabV3_ResNet50_Weights,
)
from torchvision.models.segmentation.deeplabv3 import DeepLabHead


def build_segmenter(num_classes):
    model = deeplabv3_resnet50(
        weights=DeepLabV3_ResNet50_Weights.DEFAULT
    )
    in_channels = model.classifier[4].in_channels
    model.classifier = DeepLabHead(in_channels, num_classes)
    if model.aux_classifier is not None:
        aux_in = model.aux_classifier[4].in_channels
        model.aux_classifier[4] = nn.Conv2d(
            aux_in, num_classes, kernel_size=1
        )
    return model
~~~

Trong một số torchvision versions, cấu trúc auxiliary classifier hoặc API weights có thể thay đổi; xác minh module của version đang dùng. Segmentation model không tự áp dụng đầy đủ image preprocessing cho bạn: dùng normalization mean/std phù hợp với pretrained checkpoint hoặc thống kê training đã chọn, rồi cố định cùng preprocessing ở validation/test. Nếu auxiliary head được bật, output có thể chứa out và aux; kết hợp loss theo hệ số được ghi trong config.

### 7.2. Loss và ignore index

Cross entropy nhận logits [B,C,H,W] và target [B,H,W], bỏ qua pixels có ignore index. Có thể bổ sung Dice loss khi class imbalance lớn, nhưng ghi cách tính class averaging và xử lý absent classes. Không gộp background vào macro metric nếu mục tiêu là đánh giá foreground classes.

### 7.3. Instance segmentation

Có thể dùng Mask R-CNN. Dataset target bổ sung masks shape [N,H,W] ngoài boxes và labels. Mỗi mask là binary mask cho một instance; class labels và instance ordering phải tương ứng với boxes. Khi đánh giá, dùng mask AP theo IoU thresholds, không dùng semantic mIoU thay thế.

## 8. Đánh giá model

### 8.1. Detection metrics

- **AP:** area under precision–recall curve cho một class tại IoU threshold.
- **AP50:** AP tại IoU = 0.50.
- **AP75:** AP tại IoU = 0.75, yêu cầu localization chặt hơn.
- **AP50:95:** trung bình AP tại IoU thresholds từ 0.50 đến 0.95 theo bước 0.05.
- **AP per class:** AP riêng cho từng class.
- **AR:** average recall ở giới hạn số detections nhất định.

AP phụ thuộc evaluator, max detections, area ranges và annotation format. Ghi rõ COCO-style hoặc evaluator khác, IoU thresholds và class mapping.

### 8.2. Segmentation metrics

Với class c:

\[
\operatorname{IoU}_c=
\frac{TP_c}{TP_c+FP_c+FN_c}.
\]

Mean IoU:

\[
\operatorname{mIoU}=
\frac{1}{|\mathcal{C}_{valid}|}
\sum_{c\in\mathcal{C}_{valid}}\operatorname{IoU}_c.
\]

Dice:

\[
\operatorname{Dice}_c=
\frac{2TP_c}{2TP_c+FP_c+FN_c}.
\]

Pixels có ignore index không tham gia confusion matrix. Ghi rõ absent-class policy: class không xuất hiện trong ground truth hoặc prediction có được bỏ khỏi macro average hay được xử lý theo quy tắc nào.

### 8.3. Báo cáo per-class

Metric tổng thể có thể bị chi phối bởi class phổ biến hoặc background. Một model có mIoU tốt vẫn có thể bỏ sót class hiếm; detection mAP tốt vẫn có thể có recall thấp cho class quan trọng.

Báo AP/IoU/Dice từng class, support (số ảnh, instances hoặc pixels), precision/recall, confusion counts, confidence intervals hoặc variation qua seeds, và performance theo điều kiện dữ liệu.

## 9. Phân tích lỗi theo lớp

Tạo error taxonomy và gắn từng lỗi với class, điều kiện, mức độ và ví dụ ảnh.

### 9.1. Detection error taxonomy

| Loại lỗi | Dấu hiệu | Nguyên nhân có thể |
|---|---|---|
| False negative / missed object | Ground-truth object không có prediction phù hợp | Object nhỏ, che khuất, threshold cao, class hiếm |
| False positive | Prediction không khớp object thật | Background giống object, annotation thiếu, score threshold thấp |
| Localization error | Đúng class nhưng box IoU thấp | Box quá rộng/hẹp, object méo, resize/annotation mismatch |
| Classification confusion | Box khớp object nhưng sai class | Class gần nghĩa, label ambiguity, thiếu ví dụ |
| Duplicate detection | Nhiều boxes cho cùng object | NMS/score threshold hoặc detector behavior |
| Poor confidence ranking | Detection đúng có score thấp hơn false positives | Calibration, hard negatives hoặc training imbalance |

Với COCO-style error analysis, có thể phân biệt localization, classification, duplicate, background và missed detections. Xem cả false negatives và predictions có IoU gần ngưỡng.

### 9.2. Segmentation error taxonomy

| Loại lỗi | Dấu hiệu | Nguyên nhân có thể |
|---|---|---|
| Class confusion | Pixel vùng A dự đoán thành class B | Appearance giống nhau, class definition mơ hồ |
| Boundary error | Viền mask lệch | Resolution thấp, annotation không nhất quán |
| Region omission | Bỏ sót một phần vùng/object | Occlusion, class imbalance, receptive field |
| Region leakage | Mask tràn sang background/class khác | Context yếu, threshold/postprocessing |
| Small-region failure | Vùng nhỏ biến mất | Downsampling, loss dominated by large regions |
| Instance merge/split | Hai instance nhập làm một hoặc một instance bị tách | Overlap, weak separation cues, annotation policy |

Semantic segmentation không có instance identity; không gọi hai vùng cùng class bị nhập là instance merge nếu task chỉ dự đoán class map.

### 9.3. Error slices

Phân tích theo small/medium/large objects hoặc regions; occlusion/truncation; low/high illumination, glare và shadow; motion blur, defocus và compression; dense scenes và overlap; camera/site/product batch; class frequency và co-occurring classes.

Định nghĩa bins trước khi xem test outcomes hoặc chỉ dùng validation để khám phá. Nếu thử nhiều slices trên test rồi chỉ báo nhóm tệ nhất, kết luận dễ bị selection bias.

## 10. Confusion và error tables

Với detection, không thể lấy confusion matrix bằng cách so class IDs trực tiếp. Trước hết match predictions với ground-truth boxes bằng IoU và assignment policy; sau đó tính TP/FP/FN theo class. Một prediction chỉ được match một ground-truth object và ngược lại trong protocol một-to-một.

Với segmentation, confusion matrix pixel-level có hàng là ground-truth class, cột là predicted class; loại ignore pixels; báo raw counts và normalized rates.

| Class | Support | AP/IoU | Precision | Recall | Top error | Priority |
|---|---:|---:|---:|---:|---|---|
| Class A | ... | ... | ... | ... | Missed small objects | ... |
| Class B | ... | ... | ... | ... | Confused with C | ... |
| Class C | ... | ... | ... | ... | Boundary leakage | ... |

Điền bằng kết quả thực nghiệm của chính dataset. Không tạo số liệu giả để minh họa model performance.

## 11. PyTorch: confusion matrix cho semantic segmentation

Hàm dưới đây tạo confusion matrix từ target và prediction dạng [B,H,W]. ignore_index được loại khỏi phép đếm:

~~~python
import torch


@torch.no_grad()
def segmentation_confusion_matrix(
    targets, predictions, num_classes, ignore_index=255
):
    targets = targets.reshape(-1).to(torch.int64)
    predictions = predictions.reshape(-1).to(torch.int64)
    if targets.shape != predictions.shape:
        raise ValueError("targets và predictions phải cùng số phần tử")
    valid = targets != ignore_index
    if ((targets[valid] < 0) | (targets[valid] >= num_classes)).any():
        raise ValueError("target chứa class ID ngoài phạm vi")
    if ((predictions[valid] < 0) | (predictions[valid] >= num_classes)).any():
        raise ValueError("prediction chứa class ID ngoài phạm vi")
    encoded = num_classes * targets[valid] + predictions[valid]
    matrix = torch.bincount(
        encoded, minlength=num_classes * num_classes
    )
    return matrix.reshape(num_classes, num_classes)


def per_class_iou(confusion):
    confusion = confusion.to(torch.float64)
    true_positive = confusion.diag()
    false_positive = confusion.sum(dim=0) - true_positive
    false_negative = confusion.sum(dim=1) - true_positive
    denominator = true_positive + false_positive + false_negative
    iou = true_positive / denominator.clamp_min(1)
    present = denominator > 0
    return iou, present
~~~

predictions là class IDs sau argmax, không phải logits. present cho biết class có union khác 0; cần báo absent-class policy khi tính mIoU. Với distributed evaluation, cộng confusion matrices từ mọi workers trước khi tính IoU.

### 11.1. Training step cho semantic segmentation

Ví dụ giả định images là batch tensor [B,3,H,W], masks là [B,H,W], và model trả dictionary có khóa out cùng khóa aux tùy cấu hình:

~~~python
import torch
import torch.nn.functional as F


def train_segmentation_step(
    model, images, masks, optimizer, device,
    ignore_index=255, aux_weight=0.4
):
    model.train()
    images = images.to(device)
    masks = masks.to(device=device, dtype=torch.long)
    outputs = model(images)
    logits = outputs["out"]
    if logits.shape[-2:] != masks.shape[-2:]:
        logits = F.interpolate(
            logits, size=masks.shape[-2:],
            mode="bilinear", align_corners=False
        )
    loss = F.cross_entropy(
        logits, masks, ignore_index=ignore_index
    )
    if "aux" in outputs:
        aux_logits = outputs["aux"]
        if aux_logits.shape[-2:] != masks.shape[-2:]:
            aux_logits = F.interpolate(
                aux_logits, size=masks.shape[-2:],
                mode="bilinear", align_corners=False
            )
        loss = loss + aux_weight * F.cross_entropy(
            aux_logits, masks, ignore_index=ignore_index
        )
    if not torch.isfinite(loss):
        raise FloatingPointError("segmentation loss không hữu hạn")
    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    optimizer.step()
    return float(loss.detach())
~~~

Resize logits bằng bilinear là phù hợp cho continuous score maps; không resize target class-ID masks bằng bilinear. Nếu batch có ảnh kích thước khác nhau, cần resize/pad đồng bộ trước khi stack và dùng ignore_index cho vùng padding.

## 12. PyTorch: lưu detection predictions

Torchvision detector ở eval mode trả mỗi ảnh một dictionary gồm boxes, labels và scores. Có thể lưu prediction và target theo image ID để chạy evaluator hoặc xem lỗi:

~~~python
import torch


@torch.no_grad()
def collect_detection_outputs(model, loader, device, score_threshold=0.0):
    model.eval()
    rows = []
    for images, targets in loader:
        images = [image.to(device) for image in images]
        outputs = model(images)
        for target, output in zip(targets, outputs):
            keep = output["scores"] >= score_threshold
            rows.append({
                "image_id": int(target["image_id"]),
                "gt_boxes": target["boxes"].cpu(),
                "gt_labels": target["labels"].cpu(),
                "pred_boxes": output["boxes"][keep].cpu(),
                "pred_labels": output["labels"][keep].cpu(),
                "pred_scores": output["scores"][keep].cpu(),
            })
    return rows
~~~

Đoạn code thu thập outputs, chưa tự tính AP hoặc matching. Dùng evaluator chuẩn như COCO API/torchmetrics với mapping category IDs chính xác. Chọn score threshold thấp đủ để giữ candidate predictions khi tính AP; threshold cao ở bước export có thể loại detections cần cho precision–recall curve.

## 13. Trực quan hóa và review lỗi

Tạo ba nhóm ảnh: correct cases; false positives; false negatives/localization/boundary errors. Mỗi hình nên có image ID/source group, ground-truth boxes/masks, predicted boxes/masks và labels, confidence hoặc per-pixel probability khi cần, loại lỗi và điều kiện slice.

Lấy mẫu có hệ thống từ từng class và error category, kèm số lượng tổng trong nhóm. Không chỉ chọn ví dụ gây ấn tượng.

| Image ID | Class | Error type | Condition | Root-cause hypothesis | Evidence | Proposed action |
|---|---|---|---|---|---|---|
| ... | ... | False negative | Small object | Resolution quá thấp | Overlay + dimensions | Thử multi-scale |
| ... | ... | Class confusion | Similar appearance | Class boundary mơ hồ | Annotation review | Làm rõ guideline |
| ... | ... | Boundary error | Low contrast | Mask edge khó thấy | Overlay + audit | Tăng resolution/edge loss |

Root-cause hypothesis cần được kiểm chứng. Không gán nguyên nhân “thiếu data” chỉ vì model sai; có thể là label noise, preprocessing mismatch, threshold hoặc domain shift.

## 14. Cải thiện model dựa trên bằng chứng

| Finding | Thay đổi có thể thử | Rủi ro cần theo dõi |
|---|---|---|
| Missed small objects | Tăng input resolution, multi-scale training | Tăng memory/latency |
| Class hiếm recall thấp | Class-aware sampling, loss reweighting | False positives hoặc calibration xấu |
| Class confusion | Review labels, thêm hard examples | Class definition phức tạp hơn |
| Boundary errors | Tăng resolution, Dice/boundary-aware loss | Nhạy với noisy masks |
| Lighting sensitivity | Photometric augmentation, domain-specific data | Augmentation làm lệch màu quan trọng |
| Duplicate detections | Tune NMS/score threshold | Recall có thể giảm |
| Camera/site shift | Domain-diverse training, held-out site validation | Overfit vào site mới |

Chỉ thay một hoặc một nhóm yếu tố có kiểm soát trong mỗi ablation. Giữ baseline và log config. Nếu tăng recall cho class hiếm làm false positives tăng mạnh ở class phổ biến, quyết định phụ thuộc cost matrix và khả năng review; báo trade-off precision–recall.

## 15. Error analysis có tính thống kê

Với từng class/slice, báo sample count và support, metric estimate, confidence interval hoặc variation across seeds, số lỗi và loại lỗi, tỷ lệ trên denominator phù hợp. Không kết luận model cải thiện 10% trên slice có vài ảnh mà không nêu uncertainty.

Với ảnh cùng video/scene, bootstrap theo group độc lập thay vì resample từng ảnh như thể độc lập. Dùng paired evaluation: hai model dự đoán trên cùng test examples, sau đó so sánh per-image/per-group outcomes. Với AP hoặc mIoU, có thể bootstrap theo source groups và tính lại metric trên mỗi resample.

## 16. Tổ chức thí nghiệm và lưu artifacts

Mỗi run nên lưu architecture và pretrained checkpoint/version; dataset snapshot, annotation version và split manifest; class mapping và ignore/crowd policies; resize/normalization/augmentation config; optimizer, learning rate, scheduler, batch size và epochs; random seed, code revision và environment versions; best checkpoint theo validation rule; test và per-class metrics; predictions, error review sheet và visualizations; hardware, training time, latency và peak memory.

Đặt tên run có thể đọc được, ví dụ detector-res50-1024-baseline-seed01. Không ghi đè checkpoint của run khác. Lưu model selection criterion để tránh chọn checkpoint theo test.

## 17. Báo cáo dự án

Một báo cáo ngắn nên có:

1. **Problem and scope:** task, classes, use case và success criteria.
2. **Dataset:** nguồn, số ảnh/instances, split unit, annotation quality.
3. **Method:** architecture, preprocessing, augmentation, training protocol.
4. **Overall results:** metric tổng thể và efficiency.
5. **Per-class results:** support, AP/IoU, precision/recall.
6. **Error analysis:** taxonomy, slices, visual examples và root-cause hypotheses.
7. **Ablations:** thay đổi nào được thử và tác động đo được.
8. **Limitations:** class/slices thiếu dữ liệu, domain shift và uncertainty.
9. **Next steps:** hành động ưu tiên và metric để xác minh.

| Model/run | Overall metric | Class A | Class B | Class C | Latency | Peak memory |
|---|---:|---:|---:|---:|---:|---:|
| Baseline | ... | ... | ... | ... | ... | ... |
| Experiment 1 | ... | ... | ... | ... | ... | ... |
| Experiment 2 | ... | ... | ... | ... | ... | ... |

Điền số liệu thực nghiệm. Nếu có nhiều seeds, ghi mean và standard deviation/interval; nếu chỉ có một run, nêu rõ đây là kết quả đơn lẻ.

## 18. Bài tập tự kiểm tra

### Bài 1 — Chọn task

Một ảnh nhà kho cần xác định vị trí từng thùng hàng, còn một ảnh khác cần xác định toàn bộ vùng sàn bị tràn chất lỏng.

1. Chọn detection hay segmentation cho từng mục tiêu.
2. Khi nào cần instance segmentation?
3. Nêu annotation format phù hợp.

### Bài 2 — Split leakage

Một dataset có 10 frame liên tiếp từ mỗi video. Các frame được shuffle rồi chia train/validation/test.

1. Vì sao metric test có thể lạc quan?
2. Đề xuất split unit.
3. Metadata nào cần giữ để kiểm tra split?

### Bài 3 — Detection labels

Dataset có 4 object classes. Một ảnh không có object.

1. Với torchvision detection, background label có ID nào?
2. Object labels bắt đầu từ ID nào?
3. Shape boxes/labels của ảnh rỗng là gì?

### Bài 4 — Segmentation metric

Một class có TP=60, FP=20, FN=20.

1. Tính IoU.
2. Tính Dice.
3. Nếu class đó không xuất hiện trong ground truth và prediction, cần nêu policy nào khi tính mIoU?

### Bài 5 — Per-class error

Model có mAP tổng thể tốt nhưng recall của class hiếm thấp.

1. Những loại lỗi nào cần kiểm tra?
2. Slice nào giúp xác định nguyên nhân?
3. Chọn hai biện pháp cải thiện và nêu trade-off.

### Bài 6 — Localization

Detector dự đoán đúng class nhưng box IoU với ground truth chỉ là 0,42.

1. Đây là classification hay localization error?
2. AP50 và AP75 có thể phản ánh khác nhau ra sao?
3. Kiểm tra preprocessing/annotation nào trước khi đổi architecture?

### Bài 7 — Segmentation boundaries

Mask dự đoán bao phủ đúng phần lớn vùng object nhưng viền bị lệch vài pixels.

1. Pixel accuracy có thể che giấu vấn đề thế nào?
2. Metric và visualization nào nên xem?
3. Nêu hai giả thuyết root cause.

### Bài 8 — Error-driven experiment

Phân tích cho thấy model bỏ sót nhiều object nhỏ trong ảnh tối.

1. Đưa ra hai giả thuyết có thể kiểm chứng.
2. Thiết kế ablation để kiểm tra từng giả thuyết.
3. Metric/slice nào phải báo để đảm bảo cải thiện không gây hại cho class khác?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** Thùng hàng cần boxes/classes nên dùng detection; vùng sàn tràn cần pixel map nên dùng semantic segmentation. Nếu phải tách từng thùng chồng lấn cùng class, dùng instance segmentation. Annotation tương ứng là boxes, class masks hoặc per-instance masks.

**Bài 2.** Frame liên tiếp gần như trùng nhau có thể xuất hiện ở train và test, khiến model học background/scene thay vì tổng quát hóa. Split theo video hoặc recording session. Giữ video ID, camera ID, timestamp và source group.

**Bài 3.** Background ID là 0; object labels bắt đầu từ 1. Ảnh rỗng có boxes shape [0,4] và labels shape [0].

**Bài 4.** IoU = 60/(60+20+20) = 0,60. Dice = 120/(120+20+20) = 0,75. Cần nêu absent-class policy: bỏ class khỏi macro average, gán giá trị theo convention hoặc báo riêng; không âm thầm thay đổi denominator.

**Bài 5.** Kiểm tra missed objects, class confusion, localization và score ranking. Slices gồm size, occlusion, lighting, camera và co-occurring classes. Có thể thử class-aware sampling hoặc hard-example mining; theo dõi false positives, calibration và latency.

**Bài 6.** Đây là localization error vì class đúng nhưng box không khớp. AP50 có thể tính detection là match nếu IoU vượt 0,50; với IoU 0,42, prediction không đạt AP50 hoặc AP75 cho ground-truth đó. Kiểm tra coordinate convention, resize/letterbox transform, box bounds và annotation trước khi đổi architecture.

**Bài 7.** Background chiếm nhiều pixels nên pixel accuracy vẫn cao dù boundary sai. Xem per-class IoU/Dice, boundary metrics nếu có và overlay phóng to. Root causes có thể là downsampling/resolution hoặc annotation boundary không nhất quán.

**Bài 8.** Giả thuyết: input resolution thấp làm mất object nhỏ; low-light domain không đủ đại diện hoặc preprocessing làm giảm contrast. Thử tăng resolution riêng và bổ sung low-light augmentation/data riêng, mỗi lần một thay đổi. Báo AP-small/recall-small, per-class AP, low-light slice, false positives và latency/memory.

</details>

## 19. Checklist nghiệm thu dự án

- [ ] Track detection/semantic segmentation/instance segmentation được chọn và định nghĩa rõ.
- [ ] Class definitions và annotation guide được lưu.
- [ ] Boxes/masks được kiểm tra bounds, IDs, shape và ignore policies.
- [ ] Split theo video/scene/site/subject phù hợp, tránh leakage.
- [ ] Preprocessing và augmentation được ghi, đồng bộ ảnh với boxes/masks.
- [ ] Baseline pretrained và class head được khởi tạo đúng.
- [ ] Training config, seeds và checkpoint selection rule được lưu.
- [ ] Evaluator, IoU thresholds và absent-class policy được ghi rõ.
- [ ] Có overall và per-class metrics cùng support.
- [ ] Có error taxonomy và error slices.
- [ ] Có visual review cho false positives, false negatives và localization/boundary errors.
- [ ] Có ít nhất một error-driven ablation.
- [ ] Báo latency, throughput và peak memory.
- [ ] Limitations, uncertainty và next steps được trình bày.

**Kết luận:** Dự án hoàn thành khi có một baseline detection hoặc segmentation tái lập được, kết quả đánh giá đúng metric và một phân tích lỗi theo lớp có thể dẫn tới hành động cụ thể. Per-class metrics, error slices và visual evidence giúp phân biệt lỗi do dữ liệu, annotation, preprocessing, model hay threshold. Mọi cải tiến cần được kiểm chứng trên validation và xác nhận bằng test protocol đã khóa.
