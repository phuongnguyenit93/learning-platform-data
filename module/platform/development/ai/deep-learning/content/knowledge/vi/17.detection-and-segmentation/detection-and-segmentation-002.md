# Phân biệt object detection, semantic segmentation và instance segmentation

Trong thị giác máy tính, cùng một ảnh có thể được hiểu theo nhiều mức độ chi tiết. Một hệ thống có thể chỉ cần biết **có những đối tượng nào và chúng nằm ở đâu**, một hệ thống khác cần biết **từng pixel thuộc lớp nào**, còn một hệ thống khác phải **tách riêng từng đối tượng kể cả khi chúng cùng lớp**. Ba yêu cầu đó tương ứng với object detection, semantic segmentation và instance segmentation.

Điểm khác biệt cốt lõi nằm ở **đơn vị dự đoán và cấu trúc đầu ra**:

- **Object detection:** dự đoán hộp bao (bounding box), nhãn lớp và độ tin cậy cho từng đối tượng.
- **Semantic segmentation:** dự đoán một nhãn lớp cho mỗi pixel; các đối tượng cùng lớp không được tách thành các instance riêng.
- **Instance segmentation:** dự đoán mặt nạ (mask), nhãn lớp và điểm tin cậy cho từng đối tượng riêng biệt.

Bài học thuộc chương **Phát hiện và phân đoạn** trong module **AI_DEEP_LEARNING**. Nội dung giúp thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, đồng thời tạo nền tảng để so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

> **Cách nhớ:** Detection trả lời “đối tượng nào ở đâu?”; semantic segmentation trả lời “pixel này thuộc lớp nào?”; instance segmentation trả lời “pixel này thuộc đối tượng cụ thể nào?”. Một kiến trúc có thể kết hợp nhiều đầu ra, nhưng nhãn và metric của từng nhiệm vụ vẫn phải được xác định riêng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt object detection, semantic segmentation và instance segmentation bằng đầu ra và câu hỏi nghiệp vụ.
2. Chọn cách biểu diễn annotation phù hợp: bounding boxes, class maps và instance masks.
3. Giải thích cách các mô hình một giai đoạn, hai giai đoạn và mô hình mask tạo dự đoán.
4. Phân biệt classification loss, box regression loss và pixel/mask loss.
5. Tính IoU cho bounding box và mask, đồng thời hiểu precision, recall, AP, mAP, Dice và mIoU.
6. Giải thích matching ground truth với prediction, confidence threshold và non-maximum suppression.
7. Dùng PyTorch/torchvision để dựng mô hình Faster R-CNN, Mask R-CNN và semantic segmentation.
8. Xây dựng đầu ra segmentation trong TensorFlow/Keras và quản lý ignore label.
9. Thiết kế augmentation, split dữ liệu và đánh giá tránh leakage.
10. Chọn nhiệm vụ theo yêu cầu ứng dụng và xây dựng benchmark phù hợp.

## 2. Ba nhiệm vụ trả lời ba câu hỏi khác nhau

Xét một ảnh trong siêu thị có hai chai nước, một hộp sữa và mặt bàn.

### 2.1. Object detection

Mô hình trả về các đối tượng dưới dạng danh sách:

- Chai nước: box A, confidence 0,97.
- Chai nước: box B, confidence 0,93.
- Hộp sữa: box C, confidence 0,91.

Mỗi prediction thường gồm:

\[
(\text{box},\ \text{class},\ \text{score}).
\]

Box chỉ ra vùng chứa đối tượng; các pixel bên trong box có thể gồm nền hoặc vật thể khác. Detection không cung cấp đường biên chính xác của vật thể.

### 2.2. Semantic segmentation

Mô hình tạo bản đồ nhãn cùng kích thước không gian với ảnh. Mỗi pixel thuộc một lớp, ví dụ:

- Pixel của chai nước → lớp bottle.
- Pixel của hộp sữa → lớp milk_carton.
- Pixel của mặt bàn → lớp table.
- Pixel nền → lớp background.

Hai chai nước đều có cùng nhãn bottle. Semantic segmentation không nói pixel đó thuộc chai thứ nhất hay chai thứ hai.

### 2.3. Instance segmentation

Mô hình tạo mask riêng cho từng đối tượng:

- Instance 1: chai nước thứ nhất, class bottle, mask M1.
- Instance 2: chai nước thứ hai, class bottle, mask M2.
- Instance 3: hộp sữa, class milk_carton, mask M3.

Hai chai cùng lớp nhưng có instance ID khác nhau. Mask mô tả hình dạng đối tượng chi tiết hơn bounding box.

### 2.4. Bảng so sánh nhanh

| Tiêu chí | Object detection | Semantic segmentation | Instance segmentation |
|---|---|---|---|
| Đơn vị dự đoán | Đối tượng | Pixel | Đối tượng và pixel |
| Đầu ra chính | Box + class + score | Class map | Mask + class + score cho mỗi instance |
| Đường biên chính xác | Không | Có theo lớp | Có theo từng đối tượng |
| Tách hai vật cùng lớp | Có, bằng hai box | Không | Có, bằng hai mask/ID |
| Annotation chính | Bounding box | Pixel class map | Mask riêng từng đối tượng |
| Metric thường gặp | AP/mAP theo box IoU | mIoU, Dice, pixel accuracy | AP theo mask IoU |
| Ứng dụng | Đếm/định vị đối tượng | Phân vùng bề mặt/đường | Đếm và tách từng vật thể |

## 3. Hình dung bằng một ví dụ

Ảnh có ba vật thể: hai vật cùng lớp và một vật khác lớp.

~~~mermaid
flowchart TD
    IMG["Ảnh đầu vào"] --> DET["Object detection"]
    IMG --> SEM["Semantic segmentation"]
    IMG --> INS["Instance segmentation"]
    DET --> DOUT["Box A: bottle\nBox B: bottle\nBox C: milk"]
    SEM --> SOUT["Pixel map:\nbottle / milk / background"]
    INS --> IOUT["Mask 1: bottle\nMask 2: bottle\nMask 3: milk"]
~~~

Nếu mục tiêu chỉ là đếm chai và xác định vị trí tương đối, detection có thể đủ. Nếu cần biết toàn bộ vùng bề mặt chai chiếm bao nhiêu pixel, semantic segmentation có thể đủ khi chỉ quan tâm lớp. Nếu cần đo diện tích, hình dạng và vị trí của **từng chai riêng**, instance segmentation phù hợp hơn.

## 4. Biểu diễn dữ liệu và annotation

Chất lượng mô hình phụ thuộc mạnh vào cách gán nhãn. Ba nhiệm vụ cần ba dạng target khác nhau; không thể chuyển đổi tùy tiện mà không làm mất thông tin.

### 4.1. Bounding box cho detection

Một box thường được biểu diễn bằng:

\[
b=(x_{\min},y_{\min},x_{\max},y_{\max})
\]

trong đó \((x_{\min},y_{\min})\) là góc trên trái và \((x_{\max},y_{\max})\) là góc dưới phải.

Một số định dạng khác dùng:

\[
(x_c,y_c,w,h)
\]

với tâm box, chiều rộng và chiều cao. Tọa độ có thể ở đơn vị pixel hoặc chuẩn hóa về \([0,1]\).

Ví dụ ảnh \(640\times480\), box:

\[
(100,80,300,280)
\]

có chiều rộng 200 pixel và chiều cao 200 pixel nếu dùng quy ước tọa độ biên liên tục. Khi chuyển định dạng, phải thống nhất quy ước tọa độ và quy tắc clipping.

**Lưu ý:** một số thư viện dùng tọa độ biên theo quy ước half-open, một số định dạng annotation lưu tọa độ pixel nguyên. Tránh lỗi lệch một pixel khi convert box, crop hoặc resize.

### 4.2. Class map cho semantic segmentation

Target thường là ma trận số nguyên:

\[
Y\in\{0,1,\ldots,C-1\}^{H\times W}.
\]

Mỗi phần tử \(Y_{i,j}\) là class ID của pixel. Ví dụ:

- 0: background;
- 1: road;
- 2: person;
- 3: vehicle;
- 255: ignore label (không tính vào loss/metric, nếu protocol quy định).

Đối với bài toán đa lớp loại trừ nhau, mỗi pixel có đúng một class ID. Nếu một pixel có thể đồng thời thuộc nhiều nhãn (multi-label segmentation), target và loss phải được thiết kế khác, thường dùng nhiều kênh binary mask và sigmoid.

### 4.3. Instance masks

Một ảnh có \(K\) đối tượng được gán nhãn có thể có:

\[
M\in\{0,1\}^{K\times H\times W}
\]

cùng vector class:

\[
c\in\{1,\ldots,C\}^{K}.
\]

Mỗi mask \(M_k\) biểu diễn vùng pixel của instance thứ \(k\). Tùy dataset, box có thể lưu sẵn hoặc tính từ mask.

Trong nhiều framework, class ID 0 được dành cho background, còn các instance thật dùng ID từ 1 trở lên. Quy tắc này phải nhất quán giữa dataset, model head và evaluator.

### 4.4. Vật thể che khuất và vùng chồng lấn

Khi hai vật thể che nhau, annotation thường mô tả phần nhìn thấy (visible mask), nhưng một số bài toán chuyên biệt có thể dùng amodal mask, tức dự đoán cả phần bị che. Phải xác định rõ protocol.

Các mask instance có thể được lưu riêng dù chúng chạm nhau hoặc chồng lấn theo quy ước annotation. Nếu chuyển thành một ảnh instance-ID duy nhất, mỗi pixel chỉ chứa được một ID nên cần quy tắc ưu tiên/occlusion. Không tự ý ghi đè mask của vật thể ở phía sau.

## 5. Từ annotation sang đầu ra mô hình

### 5.1. Detection output

Một ảnh có thể có số đối tượng khác nhau, vì vậy output thường là danh sách có độ dài biến đổi:

\[
\{(b_i,c_i,s_i)\}_{i=1}^{N_{\mathrm{pred}}}.
\]

Trong đó:

- \(b_i\): box dự đoán;
- \(c_i\): class;
- \(s_i\): confidence score;
- \(N_{\mathrm{pred}}\): số prediction sau threshold và post-processing.

### 5.2. Semantic output

Mô hình thường tạo logits:

\[
Z\in\mathbb R^{C\times H'\times W'}
\]

hoặc theo batch:

\[
Z\in\mathbb R^{B\times C\times H'\times W'}.
\]

Sau khi resize logits về kích thước target nếu cần:

\[
\hat Y_{i,j}=\arg\max_c Z_{c,i,j}.
\]

Softmax thường được dùng để diễn giải xác suất giữa các lớp, nhưng với CrossEntropyLoss trong PyTorch, đầu vào nên là logits chưa softmax.

### 5.3. Instance output

Một prediction instance thường gồm:

\[
(\text{mask}_i,\ \text{box}_i,\ \text{class}_i,\ \text{score}_i).
\]

Một số kiến trúc tạo mask trực tiếp; một số kiến trúc tạo proposal/box trước rồi dự đoán mask trong từng vùng RoI. Kích thước mask có thể là mask cục bộ trong RoI, sau đó được chiếu về tọa độ ảnh.

## 6. Object detection: kiến trúc và cách huấn luyện

Detection thường được chia thành mô hình một giai đoạn (one-stage) và hai giai đoạn (two-stage).

### 6.1. Two-stage detector

Ví dụ tiêu biểu là Faster R-CNN:

1. Backbone trích xuất feature map.
2. Region Proposal Network (RPN) đề xuất vùng có khả năng chứa vật thể.
3. RoI feature extraction lấy biểu diễn cho từng proposal.
4. Box/class head phân loại proposal và tinh chỉnh bounding box.
5. Post-processing lọc prediction trùng lặp.

Ưu điểm là có cơ chế proposal riêng và thường là baseline mạnh cho bài toán cần localization tốt. Hạn chế là pipeline phức tạp hơn và có chi phí proposal/RoI.

### 6.2. One-stage detector

Các họ như YOLO và RetinaNet dự đoán box/class trực tiếp trên feature maps ở nhiều vị trí hoặc nhiều mức feature.

- Có thể có độ trễ thấp và phù hợp ứng dụng realtime.
- RetinaNet dùng focal loss để xử lý mất cân bằng giữa rất nhiều vị trí nền và ít vị trí vật thể.
- Các phiên bản YOLO khác nhau có head, assignment và loss khác nhau; không nên coi mọi phiên bản YOLO dùng cùng một công thức.

### 6.3. Anchor-based và anchor-free

- **Anchor-based:** đặt các box prior/anchor tại vị trí feature; dự đoán độ lệch và class so với anchor.
- **Anchor-free:** dự đoán tâm, điểm tham chiếu, khoảng cách đến biên hoặc box trực tiếp mà không cần bộ anchor truyền thống.
- **Set-based:** một số mô hình như DETR dự đoán tập đối tượng và dùng matching để gán prediction với ground truth.

Ba nhóm này khác cách tạo candidate và assignment, nhưng mục tiêu vẫn là tìm các đối tượng và vị trí của chúng.

### 6.4. Loss cho detection

Một objective điển hình có thể gồm:

\[
L_{\mathrm{det}}
=\lambda_{\mathrm{cls}}L_{\mathrm{cls}}
+\lambda_{\mathrm{box}}L_{\mathrm{box}}
+\lambda_{\mathrm{obj}}L_{\mathrm{obj}}.
\]

Không phải detector nào cũng có đủ ba thành phần đúng tên như vậy. Tùy kiến trúc, có thể có RPN objectness, classification, box regression, centerness hoặc distributional regression.

- **Classification loss:** cross-entropy hoặc focal loss.
- **Box regression loss:** Smooth L1, L1 hoặc loss dựa trên IoU như GIoU/DIoU/CIoU.
- **Objectness/quality loss:** dự đoán khả năng vùng chứa đối tượng hoặc chất lượng localization.

Assignment giữa prediction và ground truth là một phần quan trọng của training. Cách gán positive/negative, số positive trên mỗi ảnh và xử lý object nhỏ có thể ảnh hưởng lớn đến kết quả.

## 7. Semantic segmentation: kiến trúc và loss

Semantic segmentation tạo class label ở mức pixel. Các kiến trúc phổ biến gồm:

- **FCN:** chuyển classifier CNN thành mạng dự đoán dense map, dùng upsampling để khôi phục độ phân giải.
- **U-Net:** encoder-decoder với skip connections, thường hữu ích khi cần chi tiết không gian và dữ liệu không quá lớn.
- **DeepLab:** dùng atrous/dilated convolution và các nhánh multi-scale context.
- **SegFormer:** kết hợp encoder Transformer hiệu quả với decoder segmentation gọn.

### 7.1. Pixel-wise cross-entropy

Với logits \(z_{i,j,c}\) và class target \(y_{i,j}\):

\[
L_{\mathrm{CE}}
=-\frac1{|\Omega|}
\sum_{(i,j)\in\Omega}
\log
\frac{\exp(z_{i,j,y_{i,j}})}
{\sum_{c=1}^{C}\exp(z_{i,j,c})},
\]

trong đó \(\Omega\) là tập pixel hợp lệ, đã loại ignore label.

Cross-entropy là baseline phổ biến, nhưng khi lớp hiếm hoặc vùng đối tượng rất nhỏ, loss trung bình theo pixel có thể bị nền chi phối.

### 7.2. Dice loss

Với binary mask, Dice coefficient:

\[
\operatorname{Dice}
=\frac{2|P\cap G|+\varepsilon}
{|P|+|G|+\varepsilon}.
\]

Dice loss thường lấy:

\[
L_{\mathrm{Dice}}=1-\operatorname{Dice}.
\]

Với multi-class, có thể tính Dice từng lớp rồi macro-average, hoặc dùng biến thể soft Dice trên xác suất. Phải xác định có bỏ lớp vắng mặt trong ảnh hay không và smoothing \(\varepsilon\) được dùng thế nào.

### 7.3. Kết hợp loss

Một objective segmentation thường dùng:

\[
L=\lambda_{\mathrm{CE}}L_{\mathrm{CE}}
+\lambda_{\mathrm{Dice}}L_{\mathrm{Dice}}.
\]

CE cung cấp tín hiệu phân loại theo pixel; Dice trực tiếp tối ưu độ trùng vùng. Trọng số \(\lambda\) và cách tính theo lớp cần được chọn trên validation.

### 7.4. Class imbalance và boundary

Nếu nền chiếm 95% pixel, mô hình dự đoán nền gần như mọi nơi vẫn có pixel accuracy cao. Có thể cân nhắc:

- Class-weighted CE;
- Focal loss;
- Dice/Tversky;
- Sampling crop có chứa lớp hiếm;
- Boundary loss hoặc loss theo khoảng cách khi đường biên quan trọng.

Mọi biện pháp phải được đánh giá theo metric phù hợp và không làm méo phân phối validation/test.

## 8. Instance segmentation: kiến trúc và loss

Instance segmentation kết hợp định vị đối tượng và dự đoán mask riêng cho từng đối tượng.

### 8.1. Mask R-CNN

Mask R-CNN mở rộng Faster R-CNN:

1. Backbone và feature pyramid tạo feature maps.
2. RPN sinh proposals.
3. RoIAlign trích feature cho từng proposal.
4. Box/class head dự đoán lớp và box.
5. Mask head dự đoán mask cho từng positive RoI.

Mask head thường dự đoán một mask cho mỗi lớp trong vùng RoI; mask tương ứng với class dự đoán được chọn khi suy luận. Nhờ tách nhánh box và mask, mô hình vừa localization vừa phân vùng instance.

### 8.2. Loss cho Mask R-CNN

Một objective khái quát:

\[
L=L_{\mathrm{RPN}}
+L_{\mathrm{cls}}
+L_{\mathrm{box}}
+\lambda_{\mathrm{mask}}L_{\mathrm{mask}}.
\]

Mask loss thường là binary cross-entropy trên mask của positive RoI. Mỗi proposal positive được giám sát bằng mask target đã crop/resize theo RoI.

### 8.3. Mô hình instance một giai đoạn

Các kiến trúc như YOLACT và một số biến thể YOLO-seg tạo mask bằng prototype hoặc head trực tiếp, giảm một số bước RoI truyền thống. Chúng có thể phù hợp realtime, nhưng tốc độ và chất lượng phụ thuộc runtime, resolution, số instance và cách post-process.

### 8.4. Detection và instance segmentation có thể dùng chung backbone

Hai nhiệm vụ có thể dùng chung backbone/feature pyramid. Instance segmentation thường có thêm mask head, tăng compute và memory. Nếu ứng dụng chỉ cần box, dự đoán mask có thể là chi phí không cần thiết.

## 9. IoU: thước đo giao và hợp

Intersection over Union (IoU) dùng cho cả bounding box lẫn mask:

\[
\boxed{
\operatorname{IoU}(A,B)
=\frac{|A\cap B|}{|A\cup B|}
}
\]

Trong đó \(A\) là vùng ground truth, \(B\) là vùng prediction.

### 9.1. IoU của bounding box

Cho ground truth:

\[
G=(10,10,30,30)
\]

và prediction:

\[
P=(15,10,35,30).
\]

Mỗi box có diện tích \(20\cdot20=400\). Phần giao có chiều rộng 15 và chiều cao 20:

\[
|G\cap P|=15\cdot20=300.
\]

Diện tích hợp:

\[
|G\cup P|=400+400-300=500.
\]

Do đó:

\[
\operatorname{IoU}=300/500=0{,}6.
\]

### 9.2. IoU của mask

Giả sử mask ground truth có 100 pixel, prediction có 90 pixel, giao nhau 80 pixel:

\[
|G\cup P|=100+90-80=110,
\]

\[
\operatorname{IoU}=80/110\approx0{,}7273.
\]

### 9.3. Quan hệ giữa IoU và Dice

Với hai tập nhị phân:

\[
\operatorname{Dice}
=\frac{2|A\cap B|}{|A|+|B|}
=\frac{2\operatorname{IoU}}{1+\operatorname{IoU}}.
\]

Trong ví dụ mask:

\[
\operatorname{Dice}
=\frac{160}{190}\approx0{,}8421.
\]

IoU và Dice đều đo overlap nhưng có thang điểm khác nhau. Không so sánh trực tiếp hai con số mà không nói metric.

## 10. Metric cho object detection

### 10.1. Precision và recall

Sau khi matching prediction với ground truth theo class và ngưỡng IoU:

\[
\operatorname{Precision}
=\frac{TP}{TP+FP},
\qquad
\operatorname{Recall}
=\frac{TP}{TP+FN}.
\]

- TP: prediction khớp một ground-truth object chưa được match.
- FP: prediction sai class, box overlap thấp, hoặc trùng lặp một object đã được match.
- FN: ground-truth object không có prediction hợp lệ.

Một prediction không được match hai ground-truth object cùng lúc. Cách xử lý matching và thứ tự confidence phải theo evaluator đã chọn.

### 10.2. Average Precision (AP)

AP là diện tích dưới đường precision-recall theo cách nội suy/tích phân được quy định bởi benchmark. Các evaluator có thể khác nhau về interpolation, điểm recall và cách xử lý class không có ground truth.

**mAP** thường là trung bình AP qua các lớp. Luôn ghi rõ cách tính và tập lớp được tính.

### 10.3. IoU threshold

Một số cách báo cáo:

- AP50: matching tại IoU threshold 0,50.
- AP75: matching tại 0,75.
- COCO-style AP: trung bình AP tại nhiều threshold từ 0,50 đến 0,95, bước 0,05.

AP50 dễ đạt hơn AP75 vì yêu cầu localization lỏng hơn. Không nên báo “mAP” mà không nói benchmark và IoU protocol.

### 10.4. Các metric bổ sung

- AP theo kích thước đối tượng (small/medium/large);
- Average Recall (AR);
- Precision/recall theo class;
- Latency và throughput;
- Số prediction trung bình mỗi ảnh.

Với dữ liệu mất cân bằng, AP theo từng class và nhóm kích thước có thể cho thấy mô hình bỏ sót đối tượng nhỏ dù mAP tổng tương đối tốt.

## 11. Metric cho semantic segmentation

### 11.1. Per-class IoU và mean IoU

Với lớp \(c\):

\[
\operatorname{IoU}_c
=\frac{TP_c}{TP_c+FP_c+FN_c}.
\]

Mean IoU:

\[
\boxed{
\operatorname{mIoU}
=\frac1C\sum_{c=1}^{C}\operatorname{IoU}_c
}
\]

theo tập lớp được evaluator quy định. Cần nêu cách xử lý lớp không xuất hiện trong ground truth và ignore pixels.

### 11.2. Pixel accuracy

\[
\operatorname{PixelAccuracy}
=\frac{\text{số pixel dự đoán đúng}}
{\text{số pixel hợp lệ}}.
\]

Metric này dễ hiểu nhưng có thể bị nền chi phối. Vì vậy thường báo cùng mIoU hoặc Dice.

### 11.3. Dice theo lớp

Với mỗi lớp:

\[
\operatorname{Dice}_c
=\frac{2TP_c}{2TP_c+FP_c+FN_c}.
\]

Có thể báo macro Dice hoặc weighted Dice. Macro cho mỗi lớp trọng số ngang nhau; weighted phụ thuộc số pixel/số mẫu. Phải nói rõ cách aggregation.

### 11.4. Ví dụ minh họa

Một lớp có:

- Ground truth: 100 pixel;
- Prediction: 90 pixel;
- Intersection: 80 pixel.

Khi đó:

\[
IoU=80/(100+90-80)=0{,}7273,
\]

\[
Dice=160/(100+90)=0{,}8421.
\]

Nếu nền chiếm 90% ảnh, pixel accuracy tổng có thể vẫn cao dù IoU của lớp hiếm thấp. Vì vậy cần xem confusion matrix và metric theo lớp.

## 12. Metric cho instance segmentation

Instance segmentation đánh giá **cả phân loại, số lượng đối tượng và hình dạng mask**.

COCO-style mask AP thường:

1. Chia prediction theo class và confidence.
2. So sánh mask prediction với mask ground truth bằng mask IoU.
3. Match prediction với ground truth theo IoU threshold và quy tắc unique matching.
4. Tính precision-recall và AP.
5. Trung bình qua lớp và các IoU threshold theo protocol.

Cần phân biệt:

- **Box AP:** IoU tính trên bounding boxes.
- **Mask AP:** IoU tính trên segmentation masks.

Một model có thể có Box AP cao nhưng Mask AP thấp nếu định vị box tốt nhưng đường biên mask chưa chính xác.

Các metric bổ sung gồm mask AP theo kích thước, AR, per-class AP, số instance bỏ sót và chất lượng mask ở vùng chồng lấn.

## 13. Matching, confidence threshold và NMS

### 13.1. Matching prediction với ground truth

Trong detection/instance evaluation, prediction thường được sắp theo confidence. Với từng class và IoU threshold:

- Prediction được match với ground truth phù hợp chưa được sử dụng thì là TP.
- Prediction trùng với ground truth đã match có thể thành FP.
- Prediction không đạt IoU hoặc sai class là FP.
- Ground truth còn lại là FN.

Evaluator chuẩn có thể dùng quy tắc matching riêng; phải dùng cùng evaluator khi so sánh model.

### 13.2. Confidence threshold

Threshold loại prediction score thấp. Threshold quá cao có thể giảm FP nhưng tăng FN; threshold quá thấp có thể tăng recall nhưng giảm precision và tăng chi phí post-processing.

Nếu threshold được chọn theo validation, phải khóa trước khi đánh giá test. Với AP, evaluator thường quét nhiều mức confidence để tạo PR curve, nên AP không giống F1 tại một threshold duy nhất.

### 13.3. Non-maximum suppression (NMS)

NMS giảm các prediction trùng nhau:

1. Sắp box theo score.
2. Giữ box score cao nhất.
3. Loại các box cùng lớp có IoU vượt ngưỡng với box đã giữ.
4. Lặp lại đến khi hết candidate hoặc đạt giới hạn.

Soft-NMS giảm score thay vì loại ngay. Một số kiến trúc set-based dùng cơ chế khác và không cần NMS truyền thống.

NMS threshold, score threshold và max detections ảnh hưởng kết quả. Cần ghi chúng trong protocol benchmark.

## 14. Chọn nhiệm vụ theo yêu cầu ứng dụng

| Yêu cầu | Nhiệm vụ phù hợp | Lý do |
|---|---|---|
| Đếm xe và xác định vị trí gần đúng | Object detection | Mỗi xe có một box/class |
| Tô vùng đường, nước, cây | Semantic segmentation | Quan tâm lớp theo từng pixel, không cần ID từng đối tượng |
| Đếm từng quả trên cây và đo diện tích từng quả | Instance segmentation | Cần mask riêng cho từng quả |
| Đo diện tích vùng bệnh nhưng không cần tách từng tổn thương | Semantic segmentation | Vùng cùng lớp có thể gộp |
| Đếm và đo từng tế bào chạm nhau | Instance segmentation | Cần tách từng tế bào |
| Phát hiện kiện hàng trên băng chuyền | Detection | Box đủ cho định vị/đếm nếu không cần đường biên |
| Tách người đi bộ chồng lấn trong camera | Instance segmentation hoặc pose/detection tùy mục tiêu | Cần tách từng người nếu đo vùng riêng |
| Phân vùng nền đường và vỉa hè | Semantic segmentation | Các vùng là lớp pixel |

Không phải lúc nào cần output chi tiết hơn cũng tốt hơn. Instance segmentation đòi hỏi annotation tốn công và compute cao hơn; nếu downstream chỉ cần box, detection có thể hiệu quả hơn.

## 15. PyTorch/torchvision: Faster R-CNN cho object detection

Ví dụ thay prediction head của Faster R-CNN pretrained. num_classes bao gồm background.

~~~python
import torch
from torchvision.models.detection import (
    fasterrcnn_resnet50_fpn,
    FasterRCNN_ResNet50_FPN_Weights,
)
from torchvision.models.detection.faster_rcnn import FastRCNNPredictor

weights = FasterRCNN_ResNet50_FPN_Weights.DEFAULT
model = fasterrcnn_resnet50_fpn(weights=weights)

num_classes = 4  # background + 3 lớp đối tượng
in_features = model.roi_heads.box_predictor.cls_score.in_features
model.roi_heads.box_predictor = FastRCNNPredictor(
    in_features, num_classes
)

# Mỗi ảnh: float tensor [C,H,W], thường ở miền [0,1].
image = torch.rand(3, 480, 640)

# Box theo xyxy; labels bắt đầu từ 1, 0 dành cho background.
target = {
    "boxes": torch.tensor(
        [[100, 80, 300, 280], [350, 100, 500, 320]],
        dtype=torch.float32,
    ),
    "labels": torch.tensor([1, 2], dtype=torch.int64),
}

model.train()
loss_dict = model([image], [target])
loss = sum(loss_dict.values())
print(loss_dict.keys(), loss.item())

model.eval()
with torch.inference_mode():
    predictions = model([image])
print(predictions[0].keys())  # boxes, labels, scores
~~~

Trong torchvision detection API, model nhận danh sách ảnh vì mỗi ảnh có thể khác kích thước. Training trả về dictionary các loss; inference trả về danh sách prediction. Tên weights và chi tiết API có thể thay đổi theo phiên bản torchvision.

## 16. PyTorch/torchvision: Mask R-CNN cho instance segmentation

Mask R-CNN có box head và mask head. Ví dụ thay cả hai head theo số lớp của dataset:

~~~python
import torch
from torchvision.models.detection import (
    maskrcnn_resnet50_fpn,
    MaskRCNN_ResNet50_FPN_Weights,
)
from torchvision.models.detection.faster_rcnn import FastRCNNPredictor
from torchvision.models.detection.mask_rcnn import MaskRCNNPredictor

weights = MaskRCNN_ResNet50_FPN_Weights.DEFAULT
model = maskrcnn_resnet50_fpn(weights=weights)

num_classes = 4  # background + 3 lớp đối tượng

box_features = model.roi_heads.box_predictor.cls_score.in_features
model.roi_heads.box_predictor = FastRCNNPredictor(
    box_features, num_classes
)

mask_features = model.roi_heads.mask_predictor.conv5_mask.in_channels
model.roi_heads.mask_predictor = MaskRCNNPredictor(
    mask_features, 256, num_classes
)

image = torch.rand(3, 480, 640)
masks = torch.zeros((2, 480, 640), dtype=torch.uint8)
masks[0, 80:280, 100:300] = 1
masks[1, 100:320, 350:500] = 1

target = {
    "boxes": torch.tensor(
        [[100, 80, 300, 280], [350, 100, 500, 320]],
        dtype=torch.float32,
    ),
    "labels": torch.tensor([1, 2], dtype=torch.int64),
    "masks": masks,
}

model.train()
loss_dict = model([image], [target])
loss = sum(loss_dict.values())
print(loss_dict.keys(), loss.item())

model.eval()
with torch.inference_mode():
    predictions = model([image])

print(predictions[0]["masks"].shape)
~~~

Trong ví dụ, mask hình chữ nhật chỉ minh họa shape target; dữ liệu thật phải có mask theo biên đối tượng. Target masks thường có shape [num_instances, H, W], dtype uint8/bool tùy API. Box phải khớp mask. Với ảnh không có instance, cần tạo tensor đúng shape [0,H,W] và tuân thủ evaluator/dataloader.

Khi inference, predictions[0]["masks"] thường có shape [N,1,H,W] với xác suất; có thể threshold để tạo mask nhị phân. Không threshold logits hoặc probabilities trước khi kiểm tra quy ước output của model.

## 17. PyTorch/torchvision: semantic segmentation với FCN

Ví dụ dùng FCN-ResNet50 pretrained và thay classifier head. ignore_index=255 giúp bỏ pixel không được gán nhãn khỏi loss.

~~~python
import torch
import torch.nn as nn
import torch.nn.functional as F
from torchvision.models.segmentation import (
    fcn_resnet50,
    FCN_ResNet50_Weights,
)

num_classes = 4
weights = FCN_ResNet50_Weights.DEFAULT
model = fcn_resnet50(weights=weights)

model.classifier[4] = nn.Conv2d(512, num_classes, kernel_size=1)
if model.aux_classifier is not None:
    model.aux_classifier[4] = nn.Conv2d(256, num_classes, kernel_size=1)

images = torch.rand(2, 3, 256, 256)
targets = torch.randint(0, num_classes, (2, 256, 256))
targets[:, :8, :8] = 255  # vùng ignore minh họa

model.train()
outputs = model(images)
logits = outputs["out"]

if logits.shape[-2:] != targets.shape[-2:]:
    logits = F.interpolate(
        logits,
        size=targets.shape[-2:],
        mode="bilinear",
        align_corners=False,
    )

loss = F.cross_entropy(
    logits,
    targets.long(),
    ignore_index=255,
)
print(logits.shape, loss.item())
~~~

Nếu model có auxiliary classifier và muốn sử dụng auxiliary loss, cần tính loss riêng từ outputs["aux"] rồi cộng theo trọng số. Ví dụ trên tập trung vào nhánh out. Khi resize target mask, dùng nearest-neighbor để không tạo class ID trung gian; với logits, bilinear interpolation thường phù hợp trước argmax.

## 18. TensorFlow/Keras: đầu ra semantic segmentation

Trong Keras, ảnh thường có layout NHWC. Một decoder segmentation có thể kết thúc bằng Conv2D 1x1 để tạo logits theo lớp.

~~~python
import tensorflow as tf

num_classes = 4
inputs = tf.keras.Input(shape=(256, 256, 3))

# Placeholder backbone/decoder features trong ví dụ.
x = tf.keras.layers.Conv2D(64, 3, padding="same", activation="relu")(inputs)
x = tf.keras.layers.Conv2D(64, 3, padding="same", activation="relu")(x)
logits = tf.keras.layers.Conv2D(
    num_classes, kernel_size=1, padding="same"
)(x)

model = tf.keras.Model(inputs, logits)
model.compile(
    optimizer=tf.keras.optimizers.Adam(1e-3),
    loss=tf.keras.losses.SparseCategoricalCrossentropy(from_logits=True),
    metrics=["sparse_categorical_accuracy"],
)

# targets có shape (batch, height, width), integer class IDs.
~~~

Đây là ví dụ head dense đơn giản, chưa phải U-Net hoàn chỉnh. Với model thực tế, backbone cần encoder-decoder hoặc feature upsampling để giữ ngữ cảnh và khôi phục chi tiết. Nếu có ignore label, dùng loss tùy biến hoặc sample weights/mask để pixel ignore không góp loss và metric; không đưa ID 255 vào một lớp thông thường nếu num_classes=4.

Với multi-label segmentation, dùng sigmoid/BinaryCrossentropy và target nhiều kênh thay vì SparseCategoricalCrossentropy. Chọn loss theo quan hệ giữa các lớp: mutually exclusive hay có thể chồng lấn.

## 19. Pipeline dữ liệu và augmentation

### 19.1. Detection

Mọi phép biến đổi hình học phải cập nhật box đồng bộ với ảnh:

- Resize: nhân tọa độ box theo scale.
- Crop: cắt box, clip về crop và loại box quá nhỏ theo quy tắc định trước.
- Horizontal flip: đổi tọa độ x và giữ class.
- Mosaic/mixup: cần quy tắc gộp box và nhãn tương ứng.

Không dùng augmentation chỉ biến đổi ảnh mà quên box.

### 19.2. Semantic segmentation

Ảnh và class map phải được biến đổi cùng hình học. Khi resize:

- Ảnh: bilinear/bicubic tùy pipeline.
- Mask nhãn nguyên: nearest-neighbor.

Bilinear trên class ID tạo giá trị trung gian không có nghĩa. Với crop, cần xử lý ignore/background theo protocol.

### 19.3. Instance segmentation

Cùng một phép biến đổi phải cập nhật ảnh, mask từng instance, box và class. Nếu crop làm một instance biến mất hoặc chỉ còn một vùng rất nhỏ, phải áp dụng quy tắc giữ/bỏ rõ ràng. Sau geometric transform, box thường nên được tính lại từ mask nếu annotation mask là nguồn chuẩn.

### 19.4. Chia tập dữ liệu

Tránh chia ngẫu nhiên theo ảnh khi các ảnh cùng video, bệnh nhân, camera, lô sản xuất hoặc phiên chụp có tương quan. Dùng group split hoặc temporal split phù hợp để tránh cùng một đối tượng xuất hiện ở train và test.

## 20. Đánh giá công bằng và chọn metric

| Nhiệm vụ | Metric chính gợi ý | Câu hỏi cần khóa |
|---|---|---|
| Detection | COCO AP hoặc AP50/AP75 | Box IoU thresholds, max detections, NMS |
| Semantic segmentation | mIoU hoặc Dice | Lớp được tính, ignore index, macro/weighted |
| Instance segmentation | Mask AP | Mask IoU, class matching, area ranges |
| Ứng dụng realtime | Quality + p95 latency | Hardware, batch, runtime, preprocessing |
| Ứng dụng đếm | Count MAE hoặc detection recall/precision | Quy tắc đếm và đối tượng bị che |
| Đo vùng | Per-class IoU/Dice và sai số diện tích | Visible/amodal mask, pixel scale |

Không so sánh trực tiếp mAP của detection với mIoU của semantic segmentation. Hai metric đo hai cấu trúc đầu ra khác nhau.

Khi chọn checkpoint, dùng validation metric đã xác định. Nếu threshold, NMS hoặc decoder được tune, thực hiện trên validation và khóa trước khi đánh giá test. Báo kết quả theo lớp, kích thước và nhóm điều kiện khi chúng quan trọng với ứng dụng.

## 21. Lỗi thường gặp

1. **Dùng semantic segmentation để đếm từng vật cùng lớp:** class map gộp các vật thể; cần instance ID hoặc một bước tách instance.
2. **Dùng box khi cần đo đường biên:** box chứa cả nền và không mô tả hình dạng chính xác.
3. **Nhầm class ID với instance ID:** một lớp có thể có nhiều instance.
4. **Dùng bilinear để resize mask nhãn:** tạo class ID giả; dùng nearest-neighbor.
5. **Không cập nhật box/mask khi augmentation:** ảnh và target không còn căn chỉnh.
6. **Quên background index:** đặc biệt khi dùng torchvision detection, class 0 thường dành cho background.
7. **Nhầm xywh và xyxy:** box có thể lệch hoặc sai diện tích.
8. **Không clip box sau crop:** tọa độ nằm ngoài ảnh hoặc box âm.
9. **Tính F1/AP theo batch rồi lấy trung bình:** metric toàn tập có thể sai.
10. **Bỏ ignore pixels không nhất quán:** loss và evaluator tính trên các vùng khác nhau.
11. **Không khóa NMS/score threshold:** kết quả detection thay đổi theo post-processing.
12. **Chỉ báo pixel accuracy:** nền lớn có thể che chất lượng lớp hiếm.
13. **Dùng box AP thay cho mask AP:** không đánh giá chất lượng mask instance.
14. **Không định nghĩa visible hay amodal masks:** annotation và metric không thống nhất.
15. **Chia train/test theo ảnh nhưng cùng video/bệnh nhân:** gây leakage.
16. **Chọn checkpoint bằng test:** làm test không còn độc lập.
17. **Không đo latency end-to-end:** bỏ qua resize, transfer, NMS và mask post-processing.
18. **Chỉ nhìn metric tổng:** bỏ sót lớp hiếm, object nhỏ hoặc điều kiện ánh sáng khó.

## 22. Bài tập thực hành

### Bài 1 — Chọn nhiệm vụ

Một camera ghi lại bốn quả táo, trong đó hai quả chạm nhau. Hệ thống cần đếm từng quả và đo diện tích nhìn thấy của từng quả.

1. Nên chọn detection, semantic segmentation hay instance segmentation?
2. Vì sao semantic segmentation đơn thuần chưa đủ?
3. Cần lưu annotation nào?

### Bài 2 — Tính IoU bounding box

Ground truth box \(G=(10,10,30,30)\), prediction \(P=(15,10,35,30)\).

1. Tính diện tích từng box.
2. Tính diện tích giao và hợp.
3. Tính IoU.

### Bài 3 — Tính IoU và Dice mask

Ground truth có 100 pixel, prediction có 90 pixel và giao nhau 80 pixel.

1. Tính IoU.
2. Tính Dice.
3. Vì sao Dice lớn hơn IoU trong ví dụ này?

### Bài 4 — Semantic segmentation

Một ảnh có 1.000 pixel hợp lệ. Mô hình dự đoán đúng 920 pixel, nhưng lớp đường chỉ có IoU 0,55 và lớp nền có IoU 0,95.

1. Pixel accuracy là bao nhiêu?
2. Nếu chỉ có hai lớp và mIoU macro, mIoU là bao nhiêu?
3. Vì sao pixel accuracy có thể tạo ấn tượng quá tốt?

### Bài 5 — Detection matching

Một ảnh có một ground-truth object. Mô hình tạo hai box cùng class, cả hai đều có IoU trên ngưỡng với ground truth; box A có score cao hơn box B.

Theo quy tắc matching một ground truth chỉ được match một lần, hai prediction được tính thế nào sau khi sắp theo score? Vì sao duplicate detection cần NMS hoặc matching rule?

### Bài 6 — Loss phù hợp

Chọn loss phù hợp cho:
1. Semantic segmentation đa lớp, mỗi pixel đúng một lớp.
2. Segmentation nhị phân vùng tổn thương nhỏ.
3. Detection box/class.
4. Instance mask trong Mask R-CNN.

Giải thích ngắn gọn vai trò của từng loss.

### Bài 7 — Data augmentation

Một ảnh instance segmentation được horizontal flip và resize. Hãy liệt kê những target nào phải được biến đổi đồng bộ. Nếu resize mask class ID bằng bilinear, lỗi gì có thể xảy ra?

### Bài 8 — Chọn metric và protocol

Một nhóm so sánh hai detector và hai instance segmenter. Hãy nêu metric phù hợp cho từng nhóm, các cấu hình post-processing cần khóa và cách sử dụng validation/test.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Bài 1.** Instance segmentation phù hợp vì cần đếm và đo từng quả riêng. Semantic segmentation chỉ biết pixel thuộc lớp táo, không phân biệt hai quả chạm nhau. Cần mask riêng cho mỗi quả, class ID, và có thể lưu box tính từ mask.

**Bài 2.** Mỗi box có diện tích \(20\cdot20=400\). Giao có kích thước \(15\cdot20=300\). Hợp \(=400+400-300=500\). IoU \(=300/500=0,6\).

**Bài 3.** Hợp \(=100+90-80=110\). IoU \(=80/110\approx0,7273\). Dice \(=2\cdot80/(100+90)=160/190\approx0,8421\). Dice lớn hơn vì công thức có hệ số 2 ở giao và mẫu số là tổng diện tích hai mask thay vì diện tích hợp.

**Bài 4.** Pixel accuracy \(=920/1000=0,92\). mIoU macro \(=(0,55+0,95)/2=0,75\). Pixel accuracy đếm mọi pixel, nên lớp nền hoặc lớp lớn có thể chi phối dù lớp đường bị phân vùng kém.

**Bài 5.** Box score cao hơn được match với ground truth và tính TP. Box còn lại là duplicate prediction, tính FP vì ground truth đó đã được match. NMS giúp giảm các box trùng trước khi đánh giá; evaluator cũng áp dụng unique matching.

**Bài 6.**
- Semantic đa lớp: pixel-wise CrossEntropyLoss với class ID và ignore_index phù hợp.
- Segmentation nhị phân vùng nhỏ: BCEWithLogits kết hợp Dice/Focal/Tversky có thể giúp cân bằng vùng nhỏ; chọn bằng validation.
- Detection: classification loss (CE/Focal) và box regression loss (Smooth L1/IoU-based) theo kiến trúc.
- Mask R-CNN: classification + box regression + binary mask loss trên positive RoI.

**Bài 7.** Cần biến đổi ảnh, từng instance mask, box và class/instance mapping đồng bộ. Resize mask nhãn bằng bilinear có thể tạo class ID trung gian không tồn tại; dùng nearest-neighbor cho mask rời rạc. Box cần cập nhật hoặc tính lại từ mask.

**Bài 8.** Detector: box AP/mAP theo IoU thresholds; instance segmenter: mask AP, có thể báo thêm box AP. Khóa score threshold, NMS/Soft-NMS, IoU matching, max detections, input resolution, class mapping và evaluator version. Chọn checkpoint/hyperparameter trên validation; test chỉ đánh giá sau khi khóa toàn bộ protocol.

</details>

## 23. Checklist trước khi huấn luyện và đánh giá

**Xác định nhiệm vụ**

- [ ] Đã xác định downstream cần box, class map hay mask từng instance.
- [ ] Đã xác định visible mask hay amodal mask nếu có occlusion.
- [ ] Đã xác định class ID, background ID và ignore ID.

**Chuẩn bị dữ liệu**

- [ ] Box dùng một format thống nhất (xyxy hoặc xywh) và quy ước tọa độ rõ.
- [ ] Semantic map có shape và dtype phù hợp.
- [ ] Instance masks khớp class labels và boxes.
- [ ] Augmentation cập nhật ảnh và target đồng bộ.
- [ ] Split theo group/time phù hợp, tránh leakage.

**Huấn luyện**

- [ ] Loss phù hợp với output và class imbalance.
- [ ] Assignment/matching và background handling đúng.
- [ ] Input resolution, batch size, optimizer và schedule được ghi.
- [ ] Checkpoint chọn bằng validation metric.

**Đánh giá**

- [ ] Detection dùng box AP; semantic dùng mIoU/Dice; instance dùng mask AP.
- [ ] IoU thresholds, ignore labels và class averaging được khóa.
- [ ] NMS/score threshold/max detections được ghi.
- [ ] Metric tính trên toàn tập theo đúng evaluator.
- [ ] Báo metric theo class và nhóm kích thước khi phù hợp.
- [ ] Đo latency end-to-end nếu triển khai realtime.
- [ ] Test được giữ độc lập cho đánh giá cuối.

Object detection, semantic segmentation và instance segmentation khác nhau ở đơn vị dự đoán: **đối tượng, pixel theo lớp, và pixel theo từng đối tượng**. Chọn đúng nhiệm vụ giúp annotation, kiến trúc, loss và metric phản ánh đúng yêu cầu ứng dụng. Khi protocol dữ liệu và đánh giá được xác định rõ, các kết quả so sánh trong **AI_DEEP_LEARNING** mới có thể diễn giải, tái lập và dùng để ra quyết định triển khai.

