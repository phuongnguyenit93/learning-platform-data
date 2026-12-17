# Thực hành lỗi định vị, lỗi phân loại và chất lượng ranh giới mask

## 1. Mục tiêu: biết mô hình sai ở đâu

Một hệ thống phát hiện và phân đoạn có thể đạt metric tổng thể khá tốt nhưng vẫn mắc những lỗi quan trọng trong vận hành. Detector có thể tìm đúng vật thể nhưng đặt bounding box lệch; dự đoán box đúng vị trí nhưng gán sai lớp; hoặc sinh nhiều box cho cùng một đối tượng. Segmentation model có thể phủ đúng phần lớn diện tích nhưng làm mờ ranh giới, bỏ sót cấu trúc mảnh hoặc lấn sang vùng lân cận.

**Phân tích lỗi định vị, lỗi phân loại và chất lượng ranh giới mask** (*localization, classification and mask-boundary error analysis*) là quy trình xem xét dự đoán ở cấp đối tượng và pixel để xác định nguyên nhân của metric, ưu tiên lỗi cần sửa và kiểm tra tác động sau khi thay đổi mô hình.

Trong module **AI_DEEP_LEARNING**, nội dung này thuộc chương **Phát hiện và phân đoạn**. Mục tiêu rộng hơn của module là thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu bằng thực nghiệm. Với bài học này, ta tập trung vào ảnh và mask; các nguyên tắc kiểm tra dữ liệu, metric, matching và đánh giá có kiểm soát vẫn có thể áp dụng cho pipeline thị giác khác.

Sau bài học, người học có thể:

- Phân biệt lỗi phân loại với lỗi định vị trong object detection.
- Đọc IoU, precision/recall, AP và hiểu ảnh hưởng của ngưỡng đánh giá.
- Phân loại false positive, false negative, duplicate, background và class confusion.
- Đánh giá mask theo vùng và theo biên, biết khi nào IoU/Dice chưa đủ.
- Tạo overlay, bảng lỗi và ví dụ định lượng để tìm nguyên nhân.
- Thiết kế vòng sửa lỗi có đối chứng, tránh điều chỉnh dựa trên test.

> **Nguyên tắc:** Metric tổng thể cho biết mức hiệu năng; phân tích lỗi cho biết hiệu năng đó đến từ đâu. Một kết luận tốt cần có ví dụ trực quan, số liệu theo nhóm và quy tắc matching được ghi rõ.

### 1.1. Ba câu hỏi khác nhau

| Khía cạnh | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Phân loại (*classification*) | Đối tượng được gán đúng nhãn chưa? | Xe máy bị nhận thành xe đạp |
| Định vị (*localization*) | Vùng dự đoán có khớp vị trí/kích thước đối tượng không? | Box lệch khỏi vật thể hoặc quá rộng |
| Ranh giới mask (*mask boundary*) | Đường biên phân đoạn có bám sát biên thật không? | Mask phủ gần đúng diện tích nhưng lẹm vào vật thể bên cạnh |

Ba loại lỗi có thể đồng thời xuất hiện. Ví dụ một box vừa lệch vừa gán sai lớp; một mask vừa thiếu vùng bên trong vừa có biên răng cưa. Khi lập báo cáo, cần định nghĩa cách gán nhãn lỗi để tránh đếm một trường hợp nhiều lần mà không giải thích.

## 2. Nền tảng đánh giá object detection

### 2.1. Bounding box và quy ước tọa độ

Một box thường được biểu diễn theo một trong các dạng:

- \`xyxy\`: \((x_{\min},y_{\min},x_{\max},y_{\max})\).
- \`xywh\`: \((x_{\min},y_{\min},w,h)\).
- \`cxcywh\`: tâm \((c_x,c_y)\), chiều rộng và chiều cao.
- Tọa độ chuẩn hóa trong \([0,1]\) theo kích thước ảnh.

Trước khi phân tích, xác nhận:

- Box có theo thứ tự \(x,y\) hay \(y,x\).
- Tọa độ dùng pixel liên tục, pixel index hay normalized coordinates.
- \(x_{\max},y_{\max}\) là biên mở hay bao gồm pixel cuối theo quy ước thư viện.
- Box đã được chuyển ngược từ resize/letterbox về ảnh gốc chưa.
- Box có bị clip vào biên ảnh hay có tọa độ âm/ngoài ảnh.

Sai quy ước tọa độ có thể làm mọi IoU thấp dù mô hình dự đoán hợp lý. Với ảnh có kích thước \(W\times H\), box \([x_1,y_1,x_2,y_2]\) theo quy ước biên liên tục có:

\[
A=(x_2-x_1)(y_2-y_1),
\]

với điều kiện \(x_2>x_1\) và \(y_2>y_1\). Không tự cộng thêm 1 vào chiều rộng/chiều cao trừ khi định dạng dữ liệu và thư viện sử dụng quy ước pixel-inclusive.

### 2.2. Intersection over Union (IoU)

IoU đo mức chồng lấp giữa box dự đoán \(B_p\) và box ground truth \(B_g\):

\[
\boxed{
\operatorname{IoU}(B_p,B_g)=
\frac{|B_p\cap B_g|}{|B_p\cup B_g|}
=\frac{A_{\mathrm{intersection}}}
{A_p+A_g-A_{\mathrm{intersection}}}.
}
\]

IoU nằm trong \([0,1]\). IoU bằng 1 khi hai vùng trùng khít; bằng 0 khi không giao nhau.

Ví dụ: box thật có diện tích 100, box dự đoán có diện tích 100, phần giao là 80:

\[
\operatorname{IoU}=\frac{80}{100+100-80}
=\frac{80}{120}\approx0{,}667.
\]

IoU không cho biết box lệch theo hướng nào. Hai box có cùng IoU có thể khác nhau về lệch tâm, sai kích thước, sai tỷ lệ khung hình hoặc sai vị trí biên. Vì vậy, hãy xem thêm overlay và các thành phần tọa độ.

### 2.3. IoU của box và IoU của mask

Với mask nhị phân \(M_p,M_g\), IoU được tính tương tự nhưng trên tập pixel:

\[
\boxed{
\operatorname{IoU}_{\mathrm{mask}}=
\frac{|M_p\cap M_g|}{|M_p\cup M_g|}.
}
\]

Không thể thay IoU box bằng IoU mask. Một box có thể bao phủ tốt đối tượng dù mask bên trong sai hình dạng; ngược lại, mask có thể tốt nhưng box bao ngoài chưa khớp nếu box được sinh từ nhánh riêng.

## 3. Nhận diện lỗi định vị trong detection

### 3.1. Các kiểu lỗi thường gặp

| Lỗi | Dấu hiệu | Nguyên nhân cần kiểm tra |
| --- | --- | --- |
| Box lệch tâm | Box dịch sang trái/phải/lên/xuống | Regression target, resize/letterbox, annotation |
| Box quá rộng hoặc quá hẹp | Một hoặc nhiều cạnh vượt/thiếu rõ rệt | Scale regression, anchor/proposal, loss |
| Sai tỷ lệ khung hình | Chiều rộng đúng nhưng chiều cao sai hoặc ngược lại | Decode box, normalization, aspect-ratio prior |
| Box cắt mất đối tượng | Một phần vật thể nằm ngoài box | Occlusion, truncation, regression khó |
| Box bao quá nhiều nền | Box chứa vùng nền lớn | Localization loss, object extent mơ hồ |
| Bỏ sót đối tượng | Không có detection phù hợp | Recall thấp, objectness, kích thước nhỏ, threshold |
| Box trùng lặp | Nhiều detection cùng chỉ một vật thể | NMS, confidence ranking, duplicate predictions |
| Lỗi ở biên ảnh | Box bị cắt hoặc tọa độ âm | Transform, clipping, padding |

### 3.2. Tách sai lệch tâm và sai lệch kích thước

Với box thật \(B_g=(c_x^g,c_y^g,w_g,h_g)\) và box dự đoán \(B_p=(c_x^p,c_y^p,w_p,h_p)\), trong đó \(c_x,c_y\) là tọa độ tâm, có thể theo dõi:

\[
\Delta c_x=c_x^p-c_x^g,\qquad
\Delta c_y=c_y^p-c_y^g,
\]

\[
r_w=\frac{w_p}{w_g},\qquad
r_h=\frac{h_p}{h_g}.
\]

Nếu \(r_w,r_h\) gần 1 nhưng \(|\Delta c_x|\) hoặc \(|\Delta c_y|\) lớn, lỗi chủ yếu là dịch chuyển. Nếu tâm gần đúng nhưng \(r_w\) hoặc \(r_h\) lệch xa 1, lỗi chủ yếu nằm ở kích thước. Đây là phép phân tích phụ trợ; không thay thế IoU và không áp dụng khi box ground truth có kích thước bằng 0.

Nên thống kê sai lệch theo:

- Lớp đối tượng.
- Kích thước box (small/medium/large theo quy ước benchmark).
- Tỷ lệ khung hình.
- Mức che khuất và truncation.
- Vị trí trong ảnh, đặc biệt vùng biên.
- Điều kiện ánh sáng, độ mờ và độ phân giải.

### 3.3. Lỗi định vị do transform

Một lỗi phổ biến là mô hình dự đoán trong ảnh đã resize/letterbox nhưng kết quả được so với ground truth ở ảnh gốc mà chưa đảo transform. Với letterbox, phải trừ phần padding rồi chia theo scale tương ứng; với resize không đồng tỷ lệ, phải đảo scale riêng theo trục \(x,y\).

Checklist:

1. Lưu kích thước ảnh gốc.
2. Lưu scale và padding thực tế sau preprocessing.
3. Xác định box model trả về ở tọa độ nào.
4. Chuyển box về cùng hệ tọa độ với ground truth.
5. Clip theo kích thước ảnh nếu protocol yêu cầu.
6. Tính IoU sau khi chuẩn hóa quy ước tọa độ.

Nếu lỗi chỉ xuất hiện trên ảnh có tỷ lệ khung hình đặc biệt hoặc gần biên, ưu tiên kiểm tra transform trước khi thay kiến trúc.

## 4. Nhận diện lỗi phân loại trong detection

### 4.1. Phân loại đúng vị trí nhưng sai lớp

Một prediction có thể có IoU cao với một ground-truth object nhưng nhãn sai. Ví dụ box bao đúng con chó nhưng model gán lớp mèo. Đây là **classification error** nếu vị trí đủ khớp theo ngưỡng matching đã chọn.

Phân tích theo:

- Confusion matrix trên các đối tượng đã match.
- Precision/recall từng lớp.
- Các cặp lớp thường nhầm lẫn.
- Confidence của lớp đúng so với lớp dự đoán.
- Kích thước, góc nhìn, occlusion và chất lượng ảnh.

Không nên tính confusion matrix detection bằng cách ghép tất cả box dự đoán với ground truth chỉ dựa trên thứ tự. Cần một quy tắc matching không gian rõ ràng, thường dựa trên IoU và one-to-one assignment.

### 4.2. Objectness và class confidence

Trong nhiều detector, điểm số cuối cùng kết hợp objectness với xác suất lớp; một số detector dự đoán class scores trực tiếp. Cách định nghĩa score phụ thuộc kiến trúc. Khi lỗi phân loại tăng, cần xác định:

- Objectness có thấp dù vật thể rõ không?
- Lớp đúng có score thấp hơn lớp nhầm bao nhiêu?
- Detector có dự đoán nhầm nền thành một lớp không?
- Confidence có được calibration phù hợp không?
- Ngưỡng confidence có loại bỏ quá nhiều đối tượng khó không?

Một detection sai lớp nhưng confidence cao có thể làm tăng false positive ở lớp được dự đoán và false negative ở lớp thật. Hãy xem cả hai phía của nhầm lẫn.

### 4.3. Phân biệt threshold và chất lượng mô hình

Giảm confidence threshold thường tăng recall nhưng cũng có thể tăng false positives. Tăng threshold thường tăng precision nhưng làm mất đối tượng khó. Threshold là lựa chọn operating point; nó không sửa được lỗi localization hoặc class representation.

Nên vẽ precision–recall curve và đánh giá nhiều threshold trên validation. Chọn threshold theo yêu cầu sản phẩm (ví dụ ưu tiên recall trong sàng lọc) rồi khóa trước test. Không chọn threshold bằng cách xem test liên tục.

## 5. False positive, false negative và quy tắc matching

### 5.1. Các nhóm lỗi ở cấp detection

| Nhóm | Mô tả | Hệ quả |
| --- | --- | --- |
| True positive (TP) | Detection đúng lớp và IoU đạt ngưỡng | Được tính là phát hiện đúng |
| Localization error | Có vùng trùng với đối tượng nhưng IoU chưa đạt ngưỡng | Không được tính TP theo ngưỡng đó |
| Classification error | Box khớp đối tượng nhưng nhãn sai | FP cho lớp dự đoán, ảnh hưởng FN lớp thật theo protocol |
| Duplicate detection | Nhiều prediction cùng match một ground truth | Các prediction dư bị tính FP |
| Background false positive | Prediction không khớp đối tượng nào | FP |
| Missed detection | Ground truth không được prediction phù hợp nào phát hiện | FN |
| Class + localization error | Vừa sai lớp vừa chưa đủ IoU | Cần quy tắc gán nhóm nhất quán trong audit |

Trong metric detection chuẩn, TP/FP phụ thuộc class, confidence ranking, IoU threshold và quy tắc matching. Bảng trên là taxonomy chẩn đoán; một audit nội bộ có thể dùng nhóm lỗi kết hợp để giúp kỹ sư tìm nguyên nhân.

### 5.2. Matching một-một

Với từng ảnh và từng lớp, benchmark thường ghép prediction với ground truth theo IoU và thứ tự confidence. Mỗi ground-truth object chỉ được match tối đa một prediction ở một ngưỡng IoU. Những prediction còn lại có thể trở thành duplicate false positives.

Khi chẩn đoán classification error, có thể bổ sung một phép ghép **class-agnostic**: tìm ground truth chồng lấp nhất để nhận biết prediction đặt đúng vùng nhưng gán sai lớp. Phép audit này hữu ích để giải thích lỗi, nhưng không được nhầm với cách tính AP class-aware chính thức.

### 5.3. Quy tắc audit minh họa

Một quy tắc đơn giản có thể dùng cho bảng lỗi:

1. Sắp prediction theo confidence giảm dần.
2. Với mỗi prediction, tìm ground truth chưa được gán có IoU cao nhất.
3. Nếu IoU đạt ngưỡng và class đúng: TP.
4. Nếu IoU đạt ngưỡng nhưng class sai: classification error.
5. Nếu IoU dưới ngưỡng chính nhưng vẫn vượt ngưỡng lân cận và class đúng: localization error.
6. Nếu prediction chủ yếu chồng lên ground truth đã được gán: duplicate.
7. Nếu không có vùng chồng lấp đáng kể: background FP.
8. Ground truth còn lại sau quá trình audit: missed object.

Ngưỡng lân cận trong audit (ví dụ 0,1) chỉ để tìm các box gần đối tượng; nó không phải chuẩn benchmark. Ghi lại cả IoU, class, score và ngưỡng đã dùng.

## 6. IoU threshold, precision/recall và Average Precision

### 6.1. Một prediction có thể đúng ở ngưỡng này nhưng sai ở ngưỡng khác

Giả sử prediction có IoU 0,62 với ground truth:

- Ở IoU threshold 0,50: có thể được xem là match nếu class và quy tắc matching hợp lệ.
- Ở IoU threshold 0,75: chưa đạt.
- Ở IoU threshold 0,90: sai rõ rệt về localization.

Do đó, báo AP ở nhiều ngưỡng giúp nhìn rõ chất lượng định vị. Trong COCO-style evaluation, AP thường được trung bình trên IoU thresholds từ 0,50 đến 0,95 với bước 0,05, cùng các quy tắc recall interpolation và category/area handling của benchmark. Không nên gọi một metric chỉ tính ở IoU 0,5 là COCO mAP đầy đủ.

### 6.2. Precision và recall

\[
\operatorname{Precision}=\frac{TP}{TP+FP},
\qquad
\operatorname{Recall}=\frac{TP}{TP+FN}.
\]

Precision trả lời: trong các detection được đưa ra, tỷ lệ đúng là bao nhiêu? Recall trả lời: trong các đối tượng thật, tỷ lệ được phát hiện là bao nhiêu?

AP là diện tích dưới precision–recall curve theo quy tắc nội suy của benchmark. mAP thường là trung bình AP qua các lớp; cách tính cụ thể phụ thuộc protocol (IoU thresholds, số điểm recall, area ranges, max detections).

### 6.3. Đọc AP50 và AP75

| Quan sát | Diễn giải cần kiểm tra |
| --- | --- |
| AP50 cao, AP75 thấp | Model thường tìm đúng vùng gần đúng nhưng box chưa chính xác |
| AP50 và AP75 đều thấp | Có thể vừa thiếu recall vừa localization/classification yếu |
| AP nhỏ thấp hơn AP lớn | Đối tượng nhỏ khó phát hiện; xem resolution, feature stride, annotation |
| AP theo lớp chênh lệch lớn | Mất cân bằng, độ khó lớp, annotation hoặc nhầm lớp |
| Recall cao, precision thấp | Nhiều background FP hoặc duplicate; xem threshold/NMS |
| Precision cao, recall thấp | Threshold quá cao, objectness yếu hoặc bỏ sót vật thể |

Đây là tín hiệu chẩn đoán, không phải kết luận nguyên nhân. Cần xem các mẫu lỗi và phân nhóm theo dữ liệu.

### 6.4. Confidence threshold và NMS threshold là hai thứ khác nhau

- **Confidence threshold:** loại prediction có score thấp.
- **NMS IoU threshold:** quyết định có loại box chồng lấp với box điểm cao hơn hay không (tùy NMS variant).
- **Evaluation IoU threshold:** quyết định prediction có khớp ground truth hay không.

Ba ngưỡng này có vai trò khác nhau. Điều chỉnh NMS threshold có thể giảm duplicate nhưng nếu đặt quá thấp có thể loại hai vật thể thật nằm sát nhau. Điều chỉnh confidence có thể thay precision/recall, nhưng không làm box khớp hơn.

## 7. Thực hành audit lỗi detection bằng Python

### 7.1. Hàm tính IoU cho box \`xyxy\`

Đoạn mã dùng NumPy, giả định box theo pixel liên tục với biên phải/dưới mở:

```python
import numpy as np


def box_iou_xyxy(box, boxes):
    box = np.asarray(box, dtype=float)
    boxes = np.asarray(boxes, dtype=float).reshape(-1, 4)
    if box.shape != (4,):
        raise ValueError("box phải có 4 tọa độ xyxy")
    if len(boxes) == 0:
        return np.zeros((0,), dtype=float)

    x1 = np.maximum(box[0], boxes[:, 0])
    y1 = np.maximum(box[1], boxes[:, 1])
    x2 = np.minimum(box[2], boxes[:, 2])
    y2 = np.minimum(box[3], boxes[:, 3])

    intersection = np.maximum(0.0, x2 - x1) * np.maximum(0.0, y2 - y1)
    area_box = max(0.0, box[2] - box[0]) * max(0.0, box[3] - box[1])
    area_boxes = (
        np.maximum(0.0, boxes[:, 2] - boxes[:, 0])
        * np.maximum(0.0, boxes[:, 3] - boxes[:, 1])
    )
    union = area_box + area_boxes - intersection
    return np.divide(
        intersection,
        union,
        out=np.zeros_like(intersection),
        where=union > 0,
    )


gt = np.array([[10, 10, 50, 50]], dtype=float)
pred = np.array([12, 10, 52, 50], dtype=float)
print(box_iou_xyxy(pred, gt))  # khoảng 0.9048
```

### 7.2. Phân loại lỗi theo một quy tắc audit minh họa

Hàm sau ghép prediction theo confidence với ground truth **không xét class ở bước tìm vùng gần nhất**, để có thể phát hiện box đúng vùng nhưng sai nhãn. Quy tắc này chỉ phục vụ audit; AP chuẩn cần dùng evaluator chính thức của dataset.

```python
import numpy as np


def audit_one_image(
    gt_boxes,
    gt_labels,
    pred_boxes,
    pred_labels,
    pred_scores,
    iou_threshold=0.50,
    near_threshold=0.10,
):
    gt_boxes = np.asarray(gt_boxes, dtype=float).reshape(-1, 4)
    gt_labels = np.asarray(gt_labels)
    pred_boxes = np.asarray(pred_boxes, dtype=float).reshape(-1, 4)
    pred_labels = np.asarray(pred_labels)
    pred_scores = np.asarray(pred_scores, dtype=float)

    if not (
        len(gt_boxes) == len(gt_labels)
        and len(pred_boxes) == len(pred_labels) == len(pred_scores)
    ):
        raise ValueError("Số box, label và score không khớp")
    if not (0 <= near_threshold <= iou_threshold <= 1):
        raise ValueError("Cần 0 <= near_threshold <= iou_threshold <= 1")

    order = np.argsort(-pred_scores)
    matched_gt = set()
    records = []

    for pred_idx in order:
        box = pred_boxes[pred_idx]
        if len(gt_boxes) == 0:
            records.append({
                "pred_idx": int(pred_idx),
                "error": "background_fp",
                "score": float(pred_scores[pred_idx]),
                "best_iou": 0.0,
            })
            continue

        all_ious = box_iou_xyxy(box, gt_boxes)
        best_any_idx = int(np.argmax(all_ious))
        best_any_iou = float(all_ious[best_any_idx])

        unmatched = np.array(
            [i for i in range(len(gt_boxes)) if i not in matched_gt],
            dtype=int,
        )
        if len(unmatched):
            unmatched_ious = all_ious[unmatched]
            best_gt_idx = int(unmatched[np.argmax(unmatched_ious)])
            best_gt_iou = float(np.max(unmatched_ious))
        else:
            best_gt_idx = None
            best_gt_iou = -1.0

        if best_gt_iou >= iou_threshold:
            matched_gt.add(best_gt_idx)
            same_class = pred_labels[pred_idx] == gt_labels[best_gt_idx]
            error = "tp" if same_class else "classification_error"
            assigned_gt = best_gt_idx
            used_iou = best_gt_iou
        elif (
            best_any_iou >= iou_threshold
            and best_any_idx in matched_gt
        ):
            error = "duplicate"
            assigned_gt = best_any_idx
            used_iou = best_any_iou
        elif best_gt_iou >= near_threshold:
            matched_gt.add(best_gt_idx)
            same_class = pred_labels[pred_idx] == gt_labels[best_gt_idx]
            error = (
                "localization_error"
                if same_class
                else "class_and_localization_error"
            )
            assigned_gt = best_gt_idx
            used_iou = best_gt_iou
        elif (
            best_any_iou >= near_threshold
            and best_any_idx in matched_gt
        ):
            error = "duplicate_or_poor_localization"
            assigned_gt = best_any_idx
            used_iou = best_any_iou
        else:
            error = "background_fp"
            assigned_gt = None
            used_iou = best_any_iou

        records.append({
            "pred_idx": int(pred_idx),
            "gt_idx": None if assigned_gt is None else int(assigned_gt),
            "error": error,
            "score": float(pred_scores[pred_idx]),
            "best_iou": float(used_iou),
        })

    missed = [
        int(i) for i in range(len(gt_boxes)) if i not in matched_gt
    ]
    return records, missed


gt_boxes = np.array([
    [10, 10, 50, 50],
    [70, 20, 110, 60],
])
gt_labels = np.array([0, 1])
pred_boxes = np.array([
    [11, 10, 51, 50],   # khớp object 0
    [72, 20, 112, 60],  # vị trí đúng, class sai
    [12, 11, 52, 51],   # duplicate object 0
    [150, 10, 180, 40], # nền
])
pred_labels = np.array([0, 0, 0, 1])
pred_scores = np.array([0.95, 0.90, 0.70, 0.60])

records, missed = audit_one_image(
    gt_boxes, gt_labels,
    pred_boxes, pred_labels, pred_scores,
)
for record in records:
    print(record)
print("Missed ground truth:", missed)
```

Trong ví dụ, prediction thứ hai có thể được gán vào vùng object 1 nhưng sai lớp; nó được đánh dấu classification error và object đó không bị đếm thêm như missed trong taxonomy audit. Đây là quy ước phân rã lỗi để con người đọc; evaluator AP class-aware có thể tính FP/FN theo quy tắc khác. Khi triển khai trên cả dataset, phải chạy riêng theo ảnh, giữ image ID và tổng hợp kết quả theo lớp.

### 7.3. Kiểm tra score và threshold

Lập bảng theo confidence bins (ví dụ 0–0,1; 0,1–0,2; ...):

- Số prediction mỗi bin.
- Tỷ lệ TP/FP theo quy tắc matching.
- Tỷ lệ classification/localization/background errors.
- Precision và recall khi áp dụng threshold.

Nếu score cao thường đi kèm prediction sai, mô hình có thể calibration kém hoặc class/objectness head chưa đáng tin. Nếu score thấp nhưng nhiều prediction đúng, threshold hiện tại có thể đang làm mất recall.

## 8. Đánh giá segmentation: vùng và ranh giới

### 8.1. Region overlap: IoU và Dice

Với mask nhị phân:

\[
\operatorname{IoU}=\frac{TP}{TP+FP+FN},
\]

\[
\boxed{\operatorname{Dice}
=\frac{2TP}{2TP+FP+FN}
=\frac{2|M_p\cap M_g|}{|M_p|+|M_g|}.}
\]

IoU và Dice đánh giá mức trùng lấp diện tích. Dice thường lớn hơn IoU trên cùng cặp mask; hai metric có quan hệ:

\[
\operatorname{Dice}=\frac{2\operatorname{IoU}}{1+\operatorname{IoU}}.
\]

Region metrics hữu ích nhưng có thể che khuất lỗi biên. Với một vật thể lớn, vài pixel lệch ở đường biên chỉ chiếm tỷ lệ diện tích nhỏ, khiến IoU vẫn cao dù đường viền nhìn thấy rõ là sai.

### 8.2. Ví dụ vì sao IoU cao vẫn có thể biên kém

Một mask hình chữ nhật lớn có diện tích hàng chục nghìn pixel. Nếu dự đoán lệch 2 pixel quanh chu vi, phần sai chỉ chiếm tỷ lệ nhỏ so với diện tích. IoU có thể vẫn trên 0,9, trong khi với ảnh y tế, sai số 2 mm ở biên một cơ quan hoặc tổn thương có thể quan trọng.

Vì vậy, metric biên cần trả lời một câu hỏi khác: **đường biên dự đoán cách đường biên thật bao xa và có bao nhiêu phần biên được khớp trong dung sai cho phép?**

## 9. Các metric chất lượng ranh giới mask

### 9.1. Boundary precision, recall và F-score

Trích xuất pixel biên của mask dự đoán \(B_p\) và ground truth \(B_g\). Với dung sai khoảng cách \(\tau\):

- Pixel biên dự đoán được xem là khớp nếu cách một pixel biên ground truth không quá \(\tau\).
- Boundary precision là tỷ lệ pixel biên dự đoán được khớp.
- Boundary recall là tỷ lệ pixel biên ground truth được khớp.

\[
P_b=\frac{\#\{\text{pred boundary pixels within }\tau
\text{ of GT boundary}\}}{|B_p|},
\]

\[
R_b=\frac{\#\{\text{GT boundary pixels within }\tau
\text{ of pred boundary}\}}{|B_g|}.
\]

Boundary F-score:

\[
\boxed{
F_b=\frac{2P_bR_b}{P_b+R_b}.
}
\]

Nếu \(P_b\) thấp, dự đoán có thể có biên thừa, răng cưa hoặc lấn sang nền. Nếu \(R_b\) thấp, dự đoán có thể bỏ sót các đoạn biên, làm trơn quá mức hoặc cắt cụt cấu trúc.

Phải báo dung sai \(\tau\) (pixel hoặc đơn vị vật lý) và cách trích biên. Một tolerance 2 pixel ở ảnh 64×64 không tương đương 2 pixel ở ảnh 4K; với ảnh y tế nên cân nhắc spacing theo mm.

### 9.2. Boundary-band IoU

Một phép chẩn đoán đơn giản là tạo dải hẹp quanh đường biên mỗi mask, sau đó tính IoU giữa hai dải. Gọi \(D_\tau(B)\) là vùng trong khoảng cách \(\tau\) quanh biên \(B\):

\[
\operatorname{BoundaryBandIoU}_\tau=
\frac{|D_\tau(B_p)\cap D_\tau(B_g)|}
{|D_\tau(B_p)\cup D_\tau(B_g)|}.
\]

Tên và định nghĩa của các biến thể **Boundary IoU** trong benchmark có thể khác nhau; công thức trên được định nghĩa rõ ở đây như một diagnostic boundary-band IoU. Khi báo cáo benchmark, dùng đúng implementation/định nghĩa chính thức thay vì coi mọi metric vùng biên là tương đương.

### 9.3. Hausdorff distance và HD95

Khoảng cách Hausdorff đo khoảng cách lớn nhất từ một tập điểm biên đến tập còn lại:

\[
d_H(B_p,B_g)=
\max\left\{
\sup_{p\in B_p}\inf_{g\in B_g}d(p,g),
\sup_{g\in B_g}\inf_{p\in B_p}d(g,p)
\right\}.
\]

Hausdorff nhạy với một điểm ngoại lai ở rất xa. Trong thực hành segmentation, **HD95** thường lấy phân vị 95% của các khoảng cách bề mặt theo hai chiều sau khi gộp:

\[
\operatorname{HD95}=
Q_{0.95}\left(
\{d(p,B_g):p\in B_p\}
\cup
\{d(g,B_p):g\in B_g\}
\right).
\]

HD95 càng thấp càng tốt. Phải ghi đơn vị pixel hay mm, spacing và cách xử lý mask rỗng. Nếu một mask rỗng còn mask kia không rỗng, khoảng cách bề mặt thường được xem là vô hạn hoặc không xác định theo protocol; không nên âm thầm bỏ qua trường hợp đó.

### 9.4. Trimap IoU và đánh giá vùng biên

Một cách đơn giản khác là tạo **trimap** quanh ground-truth boundary: dải pixel ở hai phía đường biên với độ rộng cố định. Tính IoU chỉ trên vùng này để đo chất lượng tại khu vực dễ nhầm lẫn. Có thể báo:

- Interior IoU: vùng bên trong, bỏ dải biên.
- Boundary/trimap IoU: vùng gần biên.
- Overall IoU: toàn mask.

Nếu overall IoU cao nhưng trimap IoU thấp, lỗi tập trung ở ranh giới. Khi so sánh, phải dùng cùng cách tạo trimap và cùng dung sai.

### 9.5. Metric theo instance và theo lớp

Với semantic segmentation, pixel được gán một lớp; thường tính per-class IoU rồi lấy mean (mIoU). Với instance segmentation, mỗi object có mask riêng; cần matching instance trước rồi mới tính mask IoU/AP theo protocol. Không gộp mọi instance cùng lớp thành một mask nếu câu hỏi là chất lượng phân đoạn từng đối tượng.

## 10. Phân loại lỗi mask

| Lỗi mask | Biểu hiện | Metric/kiểm tra hữu ích |
| --- | --- | --- |
| Under-segmentation | Mask thiếu phần thuộc đối tượng | Recall pixel, Dice, boundary recall |
| Over-segmentation | Mask lấn ra nền/vật thể khác | Precision pixel, IoU, boundary precision |
| Boundary shift | Biên bị dịch vào trong/ra ngoài | BF-score, trimap IoU, HD95 |
| Boundary smoothing | Mất góc hoặc cấu trúc nhỏ | Boundary F-score, trực quan zoom |
| Jagged boundary | Biên răng cưa/nhiễu | Boundary precision, độ dài biên, overlay |
| Holes | Có lỗ sai bên trong đối tượng | Connected components, hole count, region metrics |
| Disconnected fragments | Mask bị tách thành nhiều mảnh | Component count, object-level recall |
| Leakage giữa hai instance | Hai đối tượng bị dính mask | Instance matching, overlap và topology |
| Thin-structure miss | Mạch, dây, ranh giới mảnh bị mất | Skeleton/centerline recall, boundary metrics |
| Topology error | Đứt nối hoặc nối nhầm cấu trúc | Connectivity, Euler characteristic hoặc task-specific checks |

Không phải mọi lỗi topology đều được phản ánh tốt bởi IoU. Ví dụ một đường mảnh bị đứt ở một điểm có thể chỉ làm mất vài pixel nhưng thay đổi hoàn toàn tính liên thông. Với nhiệm vụ cần topology, phải thêm metric hoặc kiểm tra chuyên biệt.

## 11. Thực hành đo chất lượng mask bằng Python

### 11.1. IoU và Dice cho mask nhị phân

```python
import numpy as np


def binary_iou_dice(pred_mask, gt_mask):
    pred = np.asarray(pred_mask, dtype=bool)
    gt = np.asarray(gt_mask, dtype=bool)
    if pred.shape != gt.shape:
        raise ValueError("Prediction và ground truth phải cùng shape")

    intersection = np.logical_and(pred, gt).sum()
    union = np.logical_or(pred, gt).sum()
    pred_area = pred.sum()
    gt_area = gt.sum()

    # Quy ước explicit: cả hai mask rỗng thì xem là khớp hoàn toàn.
    # Khi báo cáo dataset, vẫn cần đếm riêng số trường hợp empty-empty.
    if union == 0:
        return 1.0, 1.0

    iou = intersection / union
    dice_denominator = pred_area + gt_area
    dice = (
        1.0 if dice_denominator == 0
        else 2.0 * intersection / dice_denominator
    )
    return float(iou), float(dice)
```

Quy ước empty-empty bằng 1 có thể khác evaluator benchmark. Với lớp hiếm, nên báo số ảnh không có ground-truth instance và số prediction rỗng/không rỗng, đồng thời dùng protocol nhất quán.

### 11.2. Boundary F-score bằng distance transform

Ví dụ sau cần SciPy. Boundary được định nghĩa là mask trừ đi erosion với cấu trúc 8-neighborhood; dung sai đo bằng pixel hoặc spacing truyền vào:

```python
import numpy as np
from scipy import ndimage


def mask_boundary(mask):
    mask = np.asarray(mask, dtype=bool)
    structure = np.ones((3, 3), dtype=bool)
    eroded = ndimage.binary_erosion(
        mask, structure=structure, border_value=0
    )
    return mask & ~eroded


def boundary_f1(pred_mask, gt_mask, tolerance=2.0, spacing=None):
    pred = np.asarray(pred_mask, dtype=bool)
    gt = np.asarray(gt_mask, dtype=bool)
    if pred.shape != gt.shape:
        raise ValueError("Prediction và ground truth phải cùng shape")

    pred_boundary = mask_boundary(pred)
    gt_boundary = mask_boundary(gt)
    n_pred = int(pred_boundary.sum())
    n_gt = int(gt_boundary.sum())

    if n_pred == 0 and n_gt == 0:
        return {"precision": 1.0, "recall": 1.0, "f1": 1.0}
    if n_pred == 0 or n_gt == 0:
        return {"precision": 0.0, "recall": 0.0, "f1": 0.0}

    # Distance tại mỗi pixel đến biên gần nhất của mask đối diện.
    distance_to_gt = ndimage.distance_transform_edt(
        ~gt_boundary, sampling=spacing
    )
    distance_to_pred = ndimage.distance_transform_edt(
        ~pred_boundary, sampling=spacing
    )

    precision = np.mean(distance_to_gt[pred_boundary] <= tolerance)
    recall = np.mean(distance_to_pred[gt_boundary] <= tolerance)
    denominator = precision + recall
    f1 = (
        0.0 if denominator == 0
        else 2 * precision * recall / denominator
    )
    return {
        "precision": float(precision),
        "recall": float(recall),
        "f1": float(f1),
    }
```

Nếu ảnh y tế có pixel spacing \((s_y,s_x)\), truyền \`spacing=(s_y,s_x)\` và đặt \`tolerance\` theo mm. Thứ tự spacing phải khớp thứ tự trục của array (row, column). Nếu không có spacing, metric tính theo pixel.

### 11.3. HD95

```python
import numpy as np
from scipy import ndimage


def hd95(pred_mask, gt_mask, spacing=None):
    pred_boundary = mask_boundary(pred_mask)
    gt_boundary = mask_boundary(gt_mask)

    if not pred_boundary.any() and not gt_boundary.any():
        return 0.0
    if not pred_boundary.any() or not gt_boundary.any():
        return float("inf")

    dist_to_gt = ndimage.distance_transform_edt(
        ~gt_boundary, sampling=spacing
    )
    dist_to_pred = ndimage.distance_transform_edt(
        ~pred_boundary, sampling=spacing
    )
    distances = np.concatenate([
        dist_to_gt[pred_boundary],
        dist_to_pred[gt_boundary],
    ])
    return float(np.percentile(distances, 95))
```

Hàm này dùng cùng định nghĩa biên như ví dụ Boundary F-score. Với benchmark y tế, hãy kiểm tra cách benchmark trích bề mặt (surface voxels), xử lý spacing 3D và percentile; không mặc định hàm 2D này tương đương evaluator chuyên ngành.

### 11.4. Boundary-band IoU cho mục đích chẩn đoán

```python
import numpy as np
from scipy import ndimage


def boundary_band_iou(pred_mask, gt_mask, radius=2):
    pred_boundary = mask_boundary(pred_mask)
    gt_boundary = mask_boundary(gt_mask)
    structure = np.ones((3, 3), dtype=bool)

    pred_band = ndimage.binary_dilation(
        pred_boundary, structure=structure, iterations=radius
    )
    gt_band = ndimage.binary_dilation(
        gt_boundary, structure=structure, iterations=radius
    )
    union = np.logical_or(pred_band, gt_band).sum()
    if union == 0:
        return 1.0
    intersection = np.logical_and(pred_band, gt_band).sum()
    return float(intersection / union)
```

Đây là boundary-band IoU được định nghĩa cho bài thực hành, không thay thế implementation Boundary IoU của một benchmark cụ thể. Dilation ở đây tạo dải quanh đường biên; radius lớn làm phép đo dễ chấp nhận sai lệch rộng hơn.

## 12. Trực quan hóa lỗi detection và mask

### 12.1. Overlay ground truth và prediction

Một hình trực quan nên phân biệt rõ:

- Ground-truth box/mask.
- Predicted box/mask.
- Class label và confidence.
- IoU hoặc metric biên.
- ID ảnh và nhóm lỗi.

Đối với detection, có thể vẽ ground truth màu xanh và prediction màu đỏ/cam. Với segmentation, chồng mask bằng alpha thấp để vẫn nhìn thấy ảnh gốc; dùng màu khác nhau cho false positive và false negative.

```python
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle


def show_detection_audit(
    image, gt_boxes, pred_boxes, pred_scores=None, title="Detection audit"
):
    fig, ax = plt.subplots(figsize=(8, 8))
    ax.imshow(image)
    for box in gt_boxes:
        x1, y1, x2, y2 = box
        ax.add_patch(Rectangle(
            (x1, y1), x2 - x1, y2 - y1,
            fill=False, edgecolor="lime", linewidth=2,
        ))
    for i, box in enumerate(pred_boxes):
        x1, y1, x2, y2 = box
        ax.add_patch(Rectangle(
            (x1, y1), x2 - x1, y2 - y1,
            fill=False, edgecolor="red", linewidth=2,
        ))
        if pred_scores is not None:
            ax.text(x1, y1, f"{pred_scores[i]:.2f}", color="white",
                    bbox={"facecolor": "red", "alpha": 0.7})
    ax.set_title(title)
    ax.axis("off")
    plt.show()
```

Trong báo cáo tự động, nên lưu ảnh có tên chứa image ID và nhóm lỗi, không chỉ hiển thị ngẫu nhiên vài ảnh. Có thể xếp hạng theo confidence, IoU thấp, kích thước vật thể hoặc mức độ nghiêm trọng.

### 12.2. Overlay mask, false positive và false negative

Với binary masks:

- TP pixel: prediction và ground truth cùng foreground.
- FP pixel: prediction foreground, ground truth background.
- FN pixel: prediction background, ground truth foreground.

```python
import numpy as np
import matplotlib.pyplot as plt


def show_mask_errors(image, pred_mask, gt_mask, title="Mask errors"):
    pred = np.asarray(pred_mask, dtype=bool)
    gt = np.asarray(gt_mask, dtype=bool)
    if pred.shape != gt.shape:
        raise ValueError("Mask shape mismatch")

    overlay = np.zeros((*gt.shape, 3), dtype=float)
    tp = pred & gt
    fp = pred & ~gt
    fn = ~pred & gt

    # RGB: TP xanh lá, FP đỏ, FN xanh dương.
    overlay[tp] = (0.0, 1.0, 0.0)
    overlay[fp] = (1.0, 0.0, 0.0)
    overlay[fn] = (0.0, 0.3, 1.0)

    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    axes[0].imshow(image)
    axes[0].set_title("Ảnh gốc")
    axes[1].imshow(image)
    axes[1].imshow(overlay, alpha=0.55)
    axes[1].set_title("TP: xanh | FP: đỏ | FN: xanh dương")
    for ax in axes:
        ax.axis("off")
    fig.suptitle(title)
    plt.show()
```

Với multi-class segmentation, cần tạo overlay theo từng lớp hoặc mã màu riêng. Không cộng tất cả lớp thành một foreground nếu mục tiêu là phân tích nhầm lẫn giữa các lớp.

## 13. Quy trình thực hành phân tích lỗi

### 13.1. Chuẩn bị dữ liệu đánh giá

Trước khi mở ảnh:

1. Khóa checkpoint, preprocessing và evaluator.
2. Lưu dự đoán cùng image ID, class ID, score, box/mask.
3. Giữ ground-truth annotation và metadata cần phân nhóm.
4. Ghi phiên bản dataset, split, label map và threshold.
5. Đảm bảo mọi tọa độ/mask đã được chuyển về cùng hệ quy chiếu.

Không sửa annotation trong lúc xem dự đoán mà không ghi version. Nếu phát hiện nhãn sai, tạo quy trình adjudication độc lập và lưu lại thay đổi.

### 13.2. Tạo bảng lỗi

Một bảng audit nên có tối thiểu:

| Trường | Mục đích |
| --- | --- |
| image_id / instance_id | Truy vết mẫu |
| ground_truth_class | Lớp thật |
| predicted_class | Lớp dự đoán |
| confidence | Mức tin cậy |
| box_iou / mask_iou | Mức khớp vùng |
| boundary_f1 / HD95 | Chất lượng ranh giới nếu có |
| error_type | Nhóm lỗi đã định nghĩa |
| object_size / occlusion | Phân tích theo độ khó |
| notes | Ghi chú của người đánh giá |

Lưu cả trường hợp đúng để so sánh với lỗi. Nếu chỉ xem top false positives, ta có thể bỏ qua các nhóm mà mô hình hoạt động tốt hoặc đánh giá sai tần suất lỗi.

### 13.3. Lấy mẫu ví dụ có hệ thống

Nên xem:

- Top lỗi confidence cao (nguy hiểm vì model rất tự tin).
- Lỗi localization có IoU sát ngưỡng.
- False negatives theo lớp và kích thước.
- Duplicate detections.
- Mask có region IoU cao nhưng boundary F-score thấp.
- Mask có boundary F-score cao nhưng thiếu toàn vùng (nếu dung sai biên nhỏ, cần kiểm tra region metrics).
- Mẫu ngẫu nhiên từ nhóm đúng để làm đối chứng.

Đừng chỉ chọn những ảnh gây ấn tượng. Báo số lượng và tỷ lệ lỗi trong từng nhóm để tránh thiên lệch chọn ví dụ.

### 13.4. Từ lỗi đến giả thuyết

| Quan sát | Giả thuyết | Phép kiểm tra tiếp |
| --- | --- | --- |
| AP50 tốt, AP75 kém | Box chưa đủ chính xác | Xem IoU distribution, regression loss và box overlay |
| Nhầm hai lớp có hình dạng gần nhau | Biểu diễn phân biệt lớp chưa đủ | Confusion matrix matched objects, crop-level review |
| Vật thể nhỏ thường bị bỏ | Feature stride/resolution không phù hợp | Recall theo size, tăng resolution hoặc feature pyramid |
| Duplicate nhiều | NMS hoặc ranking chưa phù hợp | Xem overlap giữa predictions, thử NMS threshold trên validation |
| Mask IoU cao, BF-score thấp | Lỗi tập trung ở đường biên | Zoom boundary, thử decoder/upsampling và loss biên |
| Mask thiếu cấu trúc mảnh | Downsampling hoặc loss làm mất tín hiệu | Recall theo component/skeleton, high-resolution feature |
| Lỗi tập trung ảnh có padding | Inverse transform sai | Kiểm tra scale, padding và tọa độ gốc |

Một giả thuyết cần có phép kiểm tra phân biệt được nó với các nguyên nhân khác. Ví dụ, AP75 thấp không tự chứng minh regression head yếu; annotation không chính xác hoặc transform sai cũng có thể tạo biểu hiện tương tự.

### 13.5. Sửa lỗi và đánh giá lại

Khi đã chọn một nguyên nhân:

1. Tạo thay đổi nhỏ, có mục tiêu (ví dụ sửa inverse letterbox hoặc điều chỉnh decoder).
2. Giữ nguyên split và evaluator.
3. Chạy lại validation để kiểm tra metric mục tiêu và metric phụ.
4. Kiểm tra nhóm lỗi dự kiến phải giảm, đồng thời quan sát nhóm khác có tăng không.
5. Nếu có nhiều thay đổi, dùng ablation để tách tác động.
6. Khóa cấu hình cuối trước khi chạy test độc lập.

Không được xem một ảnh được sửa đúng là bằng chứng toàn bộ nhóm lỗi đã được giải quyết. Cần thống kê trên tập validation và đánh giá độc lập.

## 14. Các lưu ý về annotation và tính nhất quán

### 14.1. Ground truth cũng có sai số

Ranh giới đối tượng có thể mơ hồ do blur, occlusion, vật thể mềm, ảnh y tế hoặc quy tắc annotator khác nhau. Một pixel biên có thể không có đáp án duy nhất. Nếu người gán nhãn không thống nhất, metric boundary quá nghiêm có thể phạt mô hình vì khác biệt nhỏ không có ý nghĩa.

Nên:

- Có hướng dẫn annotation rõ và ví dụ ranh giới khó.
- Đo inter-annotator agreement trên một phần dữ liệu.
- Có quy trình adjudication cho trường hợp bất đồng.
- Ghi rõ mask polygon, rasterization và interpolation.
- Xem xét vùng ignore/uncertain nếu protocol cho phép.

### 14.2. Resize mask phải dùng nội suy phù hợp

Mask nhãn dạng categorical không nên resize bằng bilinear/bicubic trực tiếp vì có thể tạo giá trị nhãn trung gian. Thường dùng nearest-neighbor cho label masks. Với probability maps/logits, bilinear interpolation có thể phù hợp trước khi threshold/argmax, nhưng cần thống nhất thứ tự resize và argmax.

Một pipeline sai có thể tạo biên răng cưa hoặc nhãn không hợp lệ, khiến metric mask thấp dù mô hình không phải nguyên nhân chính.

### 14.3. Instance matching cho mask

Trong instance segmentation, phải ghép từng predicted instance với ground-truth instance theo mask IoU và class theo evaluator. Hai mask có thể hợp vùng khi gộp nhưng instance identity sai; vì vậy cần phân tích:

- Instance bị tách thành nhiều mask (over-segmentation).
- Nhiều instance bị dính vào một mask (under-segmentation).
- Mask đúng lớp nhưng nhầm ID.
- Một instance bị bỏ sót.

Semantic mIoU không thể thay thế hoàn toàn AP instance-level.

## 15. Bài tập tự kiểm tra

Các số liệu dưới đây là tình huống luyện tập, không phải kết quả thực nghiệm của một mô hình cụ thể.

### Bài 1 — Tính IoU box

Ground-truth box có diện tích 120, prediction box có diện tích 100 và phần giao là 80. Tính IoU. Prediction có đạt ngưỡng 0,5 và 0,75 không?

### Bài 2 — Phân loại lỗi detection

Một ảnh có hai ground-truth objects. Detector đưa ra bốn prediction theo confidence giảm dần:

| Prediction | IoU tốt nhất với GT | Class đúng? | GT đã được detection trước đó? |
| --- | ---: | --- | --- |
| P1 | 0,82 | Có | Không |
| P2 | 0,77 | Không | Không |
| P3 | 0,80 | Có | Có, cùng object với P1 |
| P4 | 0,03 | Không | Không |

Với IoU threshold 0,5, hãy phân loại P1–P4 theo taxonomy audit và giải thích.

### Bài 3 — Đọc AP50 và AP75

Một detector đạt AP50 = 0,86 và AP75 = 0,48. Điều này gợi ý điều gì? Nêu hai giả thuyết khác nhau cần kiểm tra trước khi kết luận localization head yếu.

### Bài 4 — Confidence và NMS

Một nhóm tăng confidence threshold từ 0,2 lên 0,6 và thấy precision tăng, recall giảm. Nhóm giảm NMS IoU threshold và thấy số detection giảm. Giải thích vai trò của hai threshold và một rủi ro khi đặt NMS quá thấp.

### Bài 5 — IoU và Dice

Một mask có IoU = 0,6. Tính Dice theo quan hệ giữa hai metric.

### Bài 6 — Boundary F-score

Boundary precision là 0,8 và boundary recall là 0,6. Tính boundary F1. Nếu tolerance tăng lên, metric có xu hướng thay đổi thế nào?

### Bài 7 — Chọn metric biên

Một mask có overall IoU 0,94 nhưng HD95 = 12 pixel và boundary F1 thấp. Nêu cách diễn giải và hai phép kiểm tra trực quan/định lượng cần làm tiếp.

### Bài 8 — Thiết kế audit

Bạn đánh giá mô hình segmentation trên 500 ảnh. Hãy đề xuất một bảng lỗi có ít nhất sáu trường, cách lấy mẫu ảnh để xem và cách tránh điều chỉnh mô hình dựa trên test.

### Đáp án và hướng tự đối chiếu

**Bài 1.**

\[
\operatorname{IoU}=\frac{80}{120+100-80}
=\frac{80}{140}\approx\boxed{0{,}571}.
\]

Đạt ngưỡng 0,5 nhưng không đạt 0,75.

**Bài 2.**

- P1: TP, vì IoU 0,82 đạt ngưỡng và class đúng.
- P2: classification error, vì IoU 0,77 đạt ngưỡng nhưng class sai.
- P3: duplicate, vì đã có prediction trước đó gán cùng ground-truth object.
- P4: background FP, vì không có overlap đáng kể với ground truth.

Quy tắc audit class-agnostic được giả định trong bài; evaluator AP class-aware có thể ghi P2 là FP ở lớp dự đoán và làm ground truth lớp thật chưa được match.

**Bài 3.** AP50 cao hơn nhiều AP75 gợi ý detector tìm được vùng đối tượng tương đối đúng nhưng box chưa khớp chặt. Hai giả thuyết: (1) localization regression chưa chính xác; (2) transform/annotation hoặc quy ước box làm lệch tọa độ. Có thể xem IoU distribution theo lớp/size và overlay box sau inverse transform.

**Bài 4.** Confidence threshold lọc detection theo score nên tăng threshold thường tăng precision và giảm recall. NMS threshold kiểm soát mức overlap để loại box trùng lặp; giảm threshold khiến suppression mạnh hơn. Nếu đặt quá thấp, hai vật thể thật nằm sát hoặc chồng lấp có thể bị loại nhầm.

**Bài 5.**

\[
\operatorname{Dice}=\frac{2(0{,}6)}{1+0{,}6}
=\frac{1{,}2}{1{,}6}=\boxed{0{,}75}.
\]

**Bài 6.**

\[
F_b=\frac{2(0{,}8)(0{,}6)}{0{,}8+0{,}6}
=\frac{0{,}96}{1{,}4}\approx\boxed{0{,}686}.
\]

Khi tolerance tăng, nhiều pixel biên được xem là khớp hơn nên precision/recall và F1 thường không giảm; phải báo tolerance vì so sánh khác tolerance không công bằng.

**Bài 7.** Overall IoU cao cho thấy diện tích mask khớp tốt, nhưng HD95 cao và boundary F1 thấp cho thấy một phần biên có sai lệch đáng kể hoặc có đoạn biên bị bỏ. Cần overlay zoom vùng biên và kiểm tra HD95 theo spacing/đơn vị; đồng thời xem boundary precision/recall để phân biệt biên thừa với biên thiếu. Kiểm tra mask rỗng, component nhỏ và annotation disagreement nếu có.

**Bài 8.** Bảng có thể gồm image_id, class_id, instance_id, region IoU, Dice, boundary F1, HD95, error_type, object_size và ghi chú. Chọn top lỗi biên, lỗi IoU thấp, lỗi confidence cao và một mẫu ngẫu nhiên làm đối chứng; thống kê tỷ lệ theo lớp/kích thước. Dùng validation để chọn thay đổi, khóa pipeline rồi chỉ đánh giá test một lần theo protocol đã định.

## 16. Checklist trước khi kết luận lỗi mô hình

### Detection

- [ ] Box prediction và ground truth cùng hệ tọa độ, format và quy ước biên.
- [ ] Inverse resize/letterbox đã được kiểm tra.
- [ ] Matching một-một và class-aware/class-agnostic audit được mô tả rõ.
- [ ] IoU threshold, confidence threshold và NMS threshold không bị nhầm.
- [ ] Có AP50/AP75 hoặc metric nhiều IoU thresholds, precision/recall và per-class results.
- [ ] Có phân tích lỗi theo kích thước, occlusion, vị trí và lớp.

### Segmentation

- [ ] Mask prediction và ground truth cùng kích thước, alignment và label map.
- [ ] Cách resize categorical mask dùng nearest-neighbor.
- [ ] Báo region metric (IoU/Dice) và boundary metric phù hợp.
- [ ] Boundary tolerance, pixel spacing và cách trích biên được công bố.
- [ ] Trường hợp mask rỗng, ignore region và instance matching được xử lý nhất quán.
- [ ] Có overlay TP/FP/FN và ví dụ vùng biên khó.

### Thực nghiệm

- [ ] Checkpoint, dataset split, evaluator và preprocessing được khóa.
- [ ] Lỗi được tổng hợp bằng số liệu, không chỉ chọn một vài ảnh minh họa.
- [ ] Giả thuyết nguyên nhân có phép kiểm tra phân biệt.
- [ ] Thay đổi được đánh giá trên validation và có đối chứng.
- [ ] Test độc lập không được dùng để lặp lại việc chọn threshold/kiến trúc.

**Ghi nhớ:** Lỗi định vị, lỗi phân loại và lỗi ranh giới mask là ba góc nhìn bổ sung. IoU/AP cho biết detection khớp đối tượng đến đâu; confusion và matching giúp tìm nhầm lớp, duplicate hoặc background false positives; IoU/Dice đo vùng mask còn Boundary F-score, boundary-band IoU và HD95 soi kỹ đường biên. Khi thực hành, hãy chuẩn hóa tọa độ và annotation trước, chọn đúng đơn vị/matching, xem overlay có hệ thống và kiểm chứng giả thuyết bằng validation. Một mô hình chỉ được xem là cải thiện khi lỗi mục tiêu giảm trên dữ liệu đánh giá hợp lệ mà các nhóm lỗi khác và chi phí vận hành vẫn được theo dõi.
