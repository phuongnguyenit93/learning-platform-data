# Nguyên lý two-stage detector và one-stage detector

Trong module **AI_DEEP_LEARNING**, mạng nơ-ron được thiết kế, huấn luyện và đánh giá cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị. Với ảnh, **object detection** giải quyết đồng thời hai câu hỏi: trong ảnh có những đối tượng nào và mỗi đối tượng nằm ở đâu? Một detector thường phải dự đoán lớp, hộp giới hạn (bounding box) và độ tin cậy cho nhiều đối tượng trong cùng ảnh. Vì vậy, thiết kế detector phải cân bằng khả năng nhận biết, độ chính xác định vị, tốc độ suy luận và chi phí bộ nhớ.

Hai họ kiến trúc kinh điển là **two-stage detector** và **one-stage detector**. Two-stage detector trước hết tìm các vùng có khả năng chứa đối tượng (region proposals), sau đó phân loại và tinh chỉnh hộp cho từng vùng. One-stage detector dự đoán lớp và hộp trực tiếp trên một hoặc nhiều feature map, không tạo một tầng region proposal riêng trước head phát hiện. Khác biệt này quyết định cách tổ chức phép dự đoán, cách gán nhãn, phân bố mẫu dương/âm và chi phí suy luận.

Bài học thuộc chương **Phát hiện và phân đoạn** giải thích nguyên lý hai họ detector, từ R-CNN, Fast R-CNN, Faster R-CNN đến SSD, YOLO, RetinaNet và FCOS; làm rõ anchor-based/anchor-free, box regression, IoU, matching, loss và NMS; sau đó trình bày cách đánh giá bằng AP, mAP và tốc độ. Các ví dụ số học và PyTorch giúp người học đọc được pipeline, hiểu các tensor đầu vào/đầu ra và thiết kế phép so sánh công bằng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt image classification, object detection và instance segmentation.
2. Mô tả pipeline backbone, neck, proposal/head, box regression và post-processing.
3. Giải thích hai giai đoạn của R-CNN family và cơ chế Region Proposal Network (RPN) trong Faster R-CNN.
4. Giải thích cách one-stage detector dự đoán dày đặc trên feature map.
5. Phân biệt trục phân loại two-stage/one-stage với trục anchor-based/anchor-free.
6. Tính Intersection over Union (IoU), hiểu box parameterization và các loss định vị.
7. Giải thích cách gán positive/negative samples, mất cân bằng foreground/background và vai trò của focal loss.
8. Mô tả Non-Maximum Suppression (NMS) và các tham số ảnh hưởng đến kết quả.
9. Đọc các metric IoU, AP, mAP, AP50, AP75, AP theo kích thước đối tượng và recall.
10. So sánh độ chính xác, latency, throughput và bộ nhớ theo một protocol có kiểm soát.
11. Dùng TorchVision để khởi tạo, huấn luyện một bước và suy luận với Faster R-CNN.
12. Chọn kiến trúc theo kích thước đối tượng, yêu cầu định vị, dữ liệu và giới hạn triển khai.

## 2. Object detection dự đoán điều gì?

### 2.1. Từ phân loại ảnh đến phát hiện đối tượng

**Image classification** thường gán một hoặc nhiều nhãn cho toàn ảnh. Ví dụ: ảnh có chứa xe buýt hay không.

**Object detection** cần xác định từng đối tượng và vị trí của nó. Một ảnh có thể chứa ba xe, hai người và một biển báo; đầu ra gồm nhiều bộ ba:

\[
(\text{class}_i,\text{box}_i,\text{score}_i).
\]

Trong đó:

- `\text{class}_i`: lớp của đối tượng thứ i.
- `\text{box}_i`: tọa độ hộp giới hạn.
- `\text{score}_i`: điểm tin cậy hoặc score dùng để xếp hạng dự đoán.

**Instance segmentation** bổ sung mask riêng cho từng đối tượng. Mask R-CNN là ví dụ mở rộng Faster R-CNN bằng một nhánh dự đoán mask. Vì thế detection và instance segmentation liên quan chặt chẽ, nhưng target và metric không giống nhau.

### 2.2. Quy ước bounding box

Một hộp giới hạn trục song song thường có thể biểu diễn theo hai dạng:

- **XYXY:** `(x_1,y_1,x_2,y_2)`, hai góc trên trái và dưới phải.
- **XYWH:** `(x_c,y_c,w,h)`, tâm hộp, chiều rộng và chiều cao.

Với quy ước pixel liên tục, diện tích hộp:

\[
A=(x_2-x_1)(y_2-y_1),
\]

với điều kiện `x_2>x_1` và `y_2>y_1`. Các hệ thống có thể dùng quy ước tọa độ pixel hoặc tọa độ chuẩn hóa khác nhau; cần đọc đúng API/dataset, không tự cộng/trừ 1 nếu chưa xác định quy ước.

Một số quy tắc dữ liệu:

- Tọa độ XYXY thường phải thỏa `0\le x_1<x_2\le W` và `0\le y_1<y_2\le H` sau khi clip theo ảnh.
- Box cần dùng cùng hệ tọa độ với ảnh sau resize/crop/flip.
- Nếu ảnh được resize theo hệ số khác nhau ở hai trục, tọa độ x và y cũng phải biến đổi theo hệ số tương ứng.
- Box rỗng, NaN, đảo góc hoặc ngoài ảnh có thể làm target/loss sai.

### 2.3. Ví dụ một ảnh có nhiều đối tượng

Giả sử ảnh kích thước 640×480 có hai đối tượng:

| Đối tượng | Lớp | Box XYXY |
|---|---|---|
| A | person | (50, 40, 180, 420) |
| B | bicycle | (120, 200, 430, 450) |

Một detector có thể dự đoán nhiều box chồng lấn cho mỗi đối tượng. Sau khi lọc score và áp dụng NMS, hệ thống giữ lại các dự đoán phù hợp. Ground truth và predictions được ghép bằng IoU theo quy tắc đánh giá để tính precision/recall và AP.

## 3. Các thành phần chung của detector

Dù là two-stage hay one-stage, nhiều detector hiện đại đều có các thành phần:

```mermaid
flowchart LR
    A["Image"] --> B["Backbone"]
    B --> C["Feature maps"]
    C --> D["Neck / multi-scale fusion"]
    D --> E["Detection head"]
    E --> F["Boxes + class scores"]
    F --> G["Filtering / NMS"]
    G --> H["Final detections"]
```

- **Backbone:** trích xuất đặc trưng từ ảnh, ví dụ ResNet, MobileNet hoặc một backbone hiện đại khác.
- **Neck:** kết hợp đặc trưng nhiều độ phân giải, ví dụ Feature Pyramid Network (FPN).
- **Detection head:** dự đoán class/objectness score và box coordinates/deltas.
- **Post-processing:** giải mã box, lọc score, clip theo ảnh và loại các dự đoán trùng lặp.

Backbone và neck thường được dùng chung cho cả hai họ. Khác biệt chính nằm ở cách tạo vùng/candidate và head thực hiện dự đoán.

### 3.1. Vì sao cần feature đa tỷ lệ?

Đối tượng có thể chiếm vài pixel hoặc gần toàn ảnh. Feature map độ phân giải cao giữ chi tiết nhỏ nhưng receptive field nhỏ; feature map sâu/độ phân giải thấp chứa ngữ nghĩa mạnh và ngữ cảnh rộng. FPN tạo các mức feature có ngữ nghĩa kết hợp từ tầng sâu và vị trí từ tầng nông.

Một detector có thể dự đoán trên các mức P3, P4, P5... với stride khác nhau. Đối tượng nhỏ thường cần mức feature có stride nhỏ; đối tượng lớn có thể được phát hiện ở mức stride lớn hơn. Cách phân công chính xác tùy kiến trúc và cơ chế matching.

## 4. Two-stage detector: ý tưởng hai bước

Two-stage detector tách quy trình thành:

1. **Region proposal:** tìm các vùng có khả năng chứa đối tượng, thường với objectness score và box refinement.
2. **Region classification/refinement:** trích feature cho từng vùng đề xuất, phân loại lớp và tinh chỉnh hộp.

Sơ đồ khái niệm:

```mermaid
flowchart TD
    A["Input image"] --> B["Backbone / feature maps"]
    B --> C["Stage 1: region proposals"]
    C --> D["Proposal filtering / NMS"]
    D --> E["RoI feature extraction"]
    E --> F["Stage 2: class prediction"]
    E --> G["Stage 2: box refinement"]
    F --> H["Final detections"]
    G --> H
```

Giai đoạn đầu ưu tiên tạo vùng đề xuất có recall cao: cần đưa đối tượng thật vào danh sách candidate. Giai đoạn sau tập trung phân biệt lớp và định vị chính xác từng candidate.

### 4.1. R-CNN: CNN trên từng region proposal

R-CNN nguyên bản sử dụng thuật toán đề xuất vùng bên ngoài (ví dụ Selective Search), crop/resize từng region proposal rồi chạy CNN để trích đặc trưng. Sau đó dùng classifier và box regressor để phân loại/tinh chỉnh.

Hạn chế chính:

- Mỗi ảnh có thể có hàng nghìn proposal; CNN phải xử lý nhiều crop riêng.
- Huấn luyện nhiều bước/khâu tách rời, pipeline phức tạp.
- Suy luận chậm do lặp tính toán CNN cho từng vùng.

Đóng góp lịch sử quan trọng của R-CNN là cho thấy feature CNN có thể cải thiện mạnh việc phân loại vùng đối tượng. Các kiến trúc tiếp theo tìm cách chia sẻ tính toán trên toàn ảnh.

### 4.2. Fast R-CNN: chia sẻ feature map

Fast R-CNN chạy backbone CNN **một lần trên toàn ảnh**, sau đó ánh xạ proposal lên feature map. RoI Pooling lấy feature có kích thước cố định cho từng vùng; các fully connected head dự đoán class và box refinement.

Ưu điểm:

- Không chạy lại CNN cho từng crop.
- Feature convolution được chia sẻ giữa các proposal.
- Có thể tối ưu classification và box regression trong một mạng.

Tuy nhiên, proposal vẫn đến từ thuật toán bên ngoài như Selective Search, nên bước tạo proposal còn tốn thời gian và không được học chung trong mạng Fast R-CNN nguyên bản.

### 4.3. Faster R-CNN: Region Proposal Network

Faster R-CNN đưa proposal generation vào mạng bằng **Region Proposal Network (RPN)**. RPN dùng feature map backbone để dự đoán:

- **Objectness:** anchor có chứa đối tượng hay background.
- **Box deltas:** độ dịch chuyển/kích thước cần thiết để biến anchor thành proposal.

RPN chia sẻ feature với detector head, giảm phụ thuộc vào thuật toán proposal bên ngoài.

```mermaid
flowchart TD
    A["Image"] --> B["Backbone + FPN"]
    B --> C["RPN: objectness + box deltas"]
    C --> D["Decode anchors to proposals"]
    D --> E["Proposal NMS / top-k"]
    B --> F["Shared feature maps"]
    E --> G["RoI Align / RoI Pool"]
    F --> G
    G --> H["RoI classifier"]
    G --> I["RoI box regressor"]
    H --> J["Final class + boxes"]
    I --> J
    J --> K["Final per-class filtering / NMS"]
```

**RPN** không nhất thiết biết class cụ thể (person, car, dog...). Nó chủ yếu đề xuất vùng foreground có khả năng chứa đối tượng. **RoI head** sau đó dự đoán lớp cụ thể và tinh chỉnh box.

Một Faster R-CNN điển hình có thể gồm:

1. Backbone tạo feature maps.
2. FPN tạo các mức đặc trưng.
3. RPN đặt anchors trên feature map và dự đoán objectness/box deltas.
4. Decode box, clip, lọc top-k và NMS để tạo proposals.
5. RoI Align trích feature cho mỗi proposal.
6. RoI head phân loại và hồi quy box.
7. Score filtering và NMS cuối cùng tạo detections.

### 4.4. RoI Pooling và RoI Align

**RoI Pooling** chia vùng proposal trên feature map thành các bin có kích thước cố định rồi max pool trong từng bin. Việc lượng tử hóa tọa độ vùng và bin có thể gây sai lệch vị trí, đặc biệt với đối tượng nhỏ.

**RoI Align** dùng nội suy tại các vị trí lấy mẫu fractional, tránh lượng tử hóa tọa độ quá sớm. Điều này giúp căn chỉnh feature với box chính xác hơn, đặc biệt hữu ích cho segmentation và định vị.

Không nên nhầm RoI Align với phép resize ảnh crop thông thường: RoI Align lấy feature từ feature map đã được backbone tính, dựa trên tọa độ proposal đã ánh xạ.

### 4.5. Loss của two-stage detector

Một Faster R-CNN thường tối ưu các thành phần:

\[
L=L_{\mathrm{RPN,obj}}+
L_{\mathrm{RPN,box}}+
L_{\mathrm{RoI,cls}}+
L_{\mathrm{RoI,box}}.
\]

- RPN objectness loss phân biệt anchor foreground/background.
- RPN box loss học delta để điều chỉnh anchor về ground-truth.
- RoI classification loss dự đoán lớp cho proposal.
- RoI box loss tinh chỉnh bounding box theo lớp hoặc theo quy tắc head.

Các chi tiết như positive/negative sampling, box coder, loss type và normalization phụ thuộc triển khai. Không phải mọi implementation dùng đúng một công thức hoặc trọng số cố định.

## 5. One-stage detector: dự đoán trực tiếp

One-stage detector không có tầng region proposal riêng trước head phân loại/refinement. Nó dự đoán dày đặc trên một hoặc nhiều feature map:

\[
\text{feature maps}
\longrightarrow
\{\text{class/objectness scores, box predictions}\}.
\]

Mỗi vị trí feature có thể gắn với một hoặc nhiều candidate (anchor hoặc điểm tham chiếu). Head dự đoán điểm lớp và tọa độ hộp; sau đó decoder và NMS tạo danh sách cuối.

```mermaid
flowchart TD
    A["Input image"] --> B["Backbone + neck"]
    B --> C["Multi-scale feature maps"]
    C --> D["Dense detection head"]
    D --> E["Class/objectness scores"]
    D --> F["Box predictions"]
    E --> G["Decode + score filter"]
    F --> G
    G --> H["NMS / final detections"]
```

Vì head dự đoán dày đặc trên nhiều vị trí, số candidate ban đầu có thể rất lớn. One-stage detector phải xử lý mất cân bằng giữa rất nhiều vị trí background và số ít vị trí chứa đối tượng.

### 5.1. SSD

SSD (Single Shot MultiBox Detector) dự đoán class scores và box offsets trên nhiều feature map có độ phân giải khác nhau. Mỗi vị trí có một tập default boxes với scale và aspect ratio khác nhau.

- Feature map lớn hỗ trợ đối tượng nhỏ hơn.
- Feature map sâu/nhỏ hỗ trợ đối tượng lớn hơn.
- Mỗi default box dự đoán độ tin cậy lớp và offset tọa độ.

SSD là ví dụ điển hình của one-stage, anchor/default-box-based detector. Hard negative mining được dùng trong các thiết kế SSD để kiểm soát số lượng background examples đóng góp vào classification loss.

### 5.2. YOLO

Họ YOLO (You Only Look Once) phát triển ý tưởng dự đoán detection trong một lượt qua mạng. Các thế hệ YOLO thay đổi đáng kể backbone, neck, head, assignment, loss, anchor usage và post-processing.

Ở mức nguyên lý, YOLO dự đoán box và score từ feature maps đa tỷ lệ; head có thể dùng thiết kế anchor-based hoặc anchor-free tùy phiên bản. Không nên mô tả mọi YOLO bằng một lưới ô vuông duy nhất hoặc giả định mọi thế hệ dùng cùng cách encode box.

Ưu điểm thực tế thường được nhấn mạnh là pipeline gọn và khả năng đạt throughput cao. Nhưng tốc độ thực còn phụ thuộc độ phân giải ảnh, kích thước mô hình, backend, batch size và NMS.

### 5.3. RetinaNet và focal loss

RetinaNet là one-stage detector sử dụng backbone/FPN và các dense classification/box regression heads. Một đóng góp quan trọng là **Focal Loss**, nhằm giảm ảnh hưởng của các mẫu dễ, đặc biệt là background chiếm đa số.

Với xác suất mô hình gán cho nhãn đúng là `p_t`:

\[
FL(p_t)=-\alpha_t(1-p_t)^\gamma\log(p_t).
\]

- Khi mẫu dễ và `p_t` gần 1, hệ số `(1-p_t)^\gamma` nhỏ, loss giảm mạnh.
- Khi mẫu khó hoặc bị phân loại sai, hệ số lớn hơn nên mẫu tiếp tục đóng góp đáng kể.
- `\gamma\ge0` điều khiển mức tập trung vào mẫu khó.
- `\alpha_t` cân bằng lớp theo một quy tắc định trước.

Focal loss không tự giải quyết mọi mất cân bằng dữ liệu. Nếu nhãn sai, assignment kém hoặc positive quá hiếm, vẫn cần sampling, augmentation, loss weighting và kiểm tra dữ liệu phù hợp.

### 5.4. FCOS và anchor-free dense prediction

FCOS (Fully Convolutional One-Stage Object Detection) là ví dụ one-stage **anchor-free**. Thay vì đặt nhiều anchor boxes tại mỗi vị trí, FCOS dự đoán box distances từ điểm feature đến bốn cạnh hộp (left, top, right, bottom), cùng class score và centerness.

Anchor-free không có nghĩa không cần tham chiếu vị trí hay matching. Mỗi điểm feature vẫn cần được gán positive/negative theo quy tắc, chẳng hạn điểm nằm trong vùng ground-truth và có quy tắc phân công theo mức feature. Centerness có thể giảm trọng số dự đoán xa tâm box.

## 6. So sánh hai họ detector

| Tiêu chí | Two-stage detector | One-stage detector |
|---|---|---|
| Cấu trúc chính | Proposal stage rồi RoI head | Dense head dự đoán trực tiếp |
| Candidate ban đầu | Region proposals được lọc trước RoI | Nhiều vị trí/anchor trên feature maps |
| Head phân loại | Theo từng proposal/RoI | Theo từng vị trí/anchor |
| Định vị | RPN box refinement và RoI box refinement | Box regression trực tiếp từ dense candidates |
| Mất cân bằng foreground/background | Có ở RPN và RoI sampling | Thường rất lớn ở dense head |
| Loss thường gặp | CE/objectness + Smooth L1/IoU box losses | Focal/CE/BCE + box/IoU losses tùy kiến trúc |
| Post-processing | Proposal NMS và final NMS thường có | Score filtering và NMS thường có |
| Độ phức tạp | Có thêm proposal/RoI processing | Head gọn hơn về pipeline, nhưng candidate có thể nhiều |
| Điểm mạnh thường gặp | Proposal filtering và RoI refinement có thể hỗ trợ localization | Hiệu quả suy luận tốt trong nhiều cấu hình |
| Giới hạn cần đo | Proposal stage, RoI cost, nhiều bước xử lý | Dense imbalance, số candidate và post-processing |

Các xu hướng trên không phải định luật. Two-stage không luôn chậm hơn mọi one-stage; one-stage không luôn chính xác thấp hơn. Detector hiện đại có thể thu hẹp đáng kể khoảng cách chất lượng, trong khi mô hình nhỏ hoặc triển khai tối ưu có thể thay đổi thứ hạng tốc độ.

### 6.1. Vì sao two-stage có thể đạt localization tốt?

RPN tìm vùng candidate có recall cao; RoI head sau đó nhận feature đã căn theo từng proposal để phân loại và tinh chỉnh. Việc tách proposal và refinement có thể giúp tập trung năng lực vào vùng có khả năng chứa đối tượng.

Tuy nhiên, nếu RPN bỏ sót đối tượng, RoI head không thể phục hồi nó từ proposal không tồn tại. Vì vậy **proposal recall** là chỉ số chẩn đoán quan trọng. Two-stage vẫn có thể thất bại với vật thể rất nhỏ, proposal kém hoặc feature stride quá lớn.

### 6.2. Vì sao one-stage có thể nhanh?

One-stage bỏ tầng proposal riêng và thực hiện dự đoán dense từ feature maps. Các head thường có cấu trúc song song, thuận lợi cho GPU/accelerator. Nhưng tốc độ cuối cùng vẫn gồm backbone, neck, head, decode, score filtering và NMS; số candidate lớn có thể làm post-processing tốn thời gian.

### 6.3. Không chọn kiến trúc chỉ theo tên họ

Một so sánh công bằng cần ghi rõ:

- Cùng dataset split và annotation convention.
- Cùng kích thước ảnh đầu vào hoặc nêu rõ khác biệt.
- Cùng backbone/pretraining khi mục tiêu là so sánh head; hoặc tuning budget tương đương nếu so sánh hệ thống tổng thể.
- Cùng phần cứng, precision, batch size và cách đo latency.
- Cùng quy tắc NMS, score threshold và max detections nếu các tham số này được chuẩn hóa trong benchmark.
- Cùng metric AP và cách xử lý class mapping.

## 7. Two-stage/one-stage và anchor-based/anchor-free là hai trục khác nhau

Đây là điểm dễ nhầm. **Two-stage/one-stage** mô tả có hay không có giai đoạn proposal riêng trước head cuối. **Anchor-based/anchor-free** mô tả cách tạo điểm tham chiếu và biểu diễn/gán target cho box.

| | Anchor-based | Anchor-free |
|---|---|---|
| One-stage | SSD, RetinaNet, một số thế hệ YOLO | FCOS, CenterNet và một số detector hiện đại |
| Two-stage | Faster R-CNN với RPN anchors là ví dụ phổ biến | Có các thiết kế proposal/point-based hoặc query-based; không phải mọi two-stage đều buộc dùng anchor cổ điển |

Anchor-based detector đặt trước tập anchor với nhiều scale/aspect ratios tại các vị trí feature. Mạng học objectness/class và offsets so với anchor. Anchor-free detector dự đoán từ điểm, tâm, vùng hoặc query mà không cần tập anchor boxes cố định kiểu cổ điển.

Không suy ra anchor-free luôn đơn giản hơn: nó vẫn cần assignment, box parameterization và quy tắc giải mã. Ngược lại, anchor-based cần thiết kế anchor phù hợp với phân bố kích thước/tỷ lệ đối tượng; anchor không phù hợp có thể làm matching khó.

## 8. IoU và chất lượng hộp giới hạn

### 8.1. Intersection over Union

Với ground-truth box `B_{gt}` và predicted box `B_p`:

\[
IoU(B_p,B_{gt})
=\frac{|B_p\cap B_{gt}|}{|B_p\cup B_{gt}|}.
\]

IoU nằm trong [0,1]. IoU = 1 khi hai hộp trùng khít; IoU = 0 khi không giao nhau (theo diện tích). IoU được dùng để gán positive/negative samples, đo chất lượng localization và quyết định hai box có bị NMS loại trùng hay không, nhưng ngưỡng có thể khác nhau theo từng mục đích.

### 8.2. Ví dụ tính IoU

Cho:

- Box A: `(0,0,10,10)`, diện tích 100.
- Box B: `(5,0,15,10)`, diện tích 100.

Vùng giao có chiều rộng 5, chiều cao 10, diện tích 50. Hợp:

\[
A_{\cup}=100+100-50=150.
\]

Do đó:

\[
IoU=\frac{50}{150}=\frac13\approx0.333.
\]

Hai hộp có tâm khác nhau nhưng vẫn chồng lấn một phần ba diện tích hợp.

### 8.3. IoU và box regression

Nhiều detector encode box target dưới dạng offsets so với anchor/proposal:

\[
t_x=\frac{x_{gt}-x_a}{w_a},\quad
t_y=\frac{y_{gt}-y_a}{h_a},
\]

\[
t_w=\log\frac{w_{gt}}{w_a},\quad
t_h=\log\frac{h_{gt}}{h_a}.
\]

Trong đó `(x_a,y_a,w_a,h_a)` là tâm/kích thước anchor, `(x_{gt},y_{gt},w_{gt},h_{gt})` là ground truth. Box coder có thể nhân scale factors và dùng biến thể khác; công thức trên là dạng minh họa phổ biến.

Sau khi mô hình dự đoán deltas, decoder chuyển chúng về box coordinates. Cần clip box, kiểm tra kích thước dương và xử lý tọa độ ngoài ảnh theo pipeline.

### 8.4. Các loss định vị

- **Smooth L1:** gần L2 khi sai số nhỏ, gần L1 khi sai số lớn; thường được dùng trong các detector R-CNN cổ điển.
- **L1:** phạt trị tuyệt đối của sai số tọa độ.
- **IoU loss:** tối ưu trực tiếp mức chồng lấn, có thể có gradient không hữu ích khi hai box không giao nhau tùy định nghĩa.
- **GIoU:** bổ sung vùng hộp bao nhỏ nhất để tạo tín hiệu khi hai box không giao.
- **DIoU/CIoU:** bổ sung khoảng cách tâm và/hoặc tỷ lệ hình dạng.

Không có một box loss tốt nhất cho mọi detector. Việc chọn loss phải phù hợp box coder, assignment, scale và cách chuẩn hóa loss.

## 9. Anchor và matching: xác định dự đoán nào học đối tượng nào

### 9.1. Anchor-based detector

Anchor là hộp tham chiếu được đặt tại vị trí feature. Một vị trí có thể có nhiều anchor với scale và aspect ratio khác nhau. Mạng dự đoán objectness/class score và box delta cho mỗi anchor.

Anchor cần bao phủ đa dạng kích thước/tỷ lệ đối tượng. Nếu anchor quá nhỏ hoặc quá dài so với đối tượng, IoU ban đầu thấp và việc học offsets có thể khó hơn.

### 9.2. Gán positive/negative trong RPN

Một quy tắc minh họa thường gặp:

- Anchor có IoU với ground truth cao hơn ngưỡng positive được gán foreground.
- Anchor có IoU thấp hơn ngưỡng negative được gán background.
- Anchor nằm giữa hai ngưỡng có thể bị bỏ qua.
- Có thể ép anchor có IoU tốt nhất cho mỗi ground truth thành positive để tránh một đối tượng không có anchor dương.

Ví dụ minh họa dùng ngưỡng positive 0.7 và negative 0.3. Đây **không phải giá trị bắt buộc**; implementation có thể dùng ngưỡng khác, sampling khác hoặc assignment động.

### 9.3. Gán target cho one-stage

One-stage cần xác định vị trí/anchor nào chịu trách nhiệm cho từng ground-truth box. Các chiến lược có thể gồm:

- IoU matching giữa anchors và ground-truth.
- Gán các điểm nằm trong box hoặc vùng tâm.
- Gán theo mức feature phù hợp với kích thước đối tượng.
- Dynamic assignment dựa trên chất lượng dự đoán hiện tại.

Assignment ảnh hưởng số positive, chất lượng localization và độ khó của classification. Một detector có thể dùng loss tốt nhưng kết quả vẫn kém nếu quy tắc matching không phù hợp.

### 9.4. Anchor-free vẫn cần assignment

Ví dụ FCOS có thể gán điểm feature vào ground-truth nếu điểm nằm trong hộp hoặc vùng tâm theo quy tắc, đồng thời dùng mức feature theo kích thước đối tượng. Điểm ngoài vùng được xem là negative hoặc ignore.

Vì vậy anchor-free không loại bỏ việc ghép dự đoán với ground truth; nó thay đổi **đối tượng tham chiếu** từ hộp anchor cố định sang điểm/vùng/query.

## 10. Mất cân bằng foreground/background và loss

### 10.1. Vì sao dense detector gặp mất cân bằng?

Một ảnh có thể chỉ chứa 5–20 đối tượng, trong khi feature maps tạo ra hàng nghìn vị trí/anchor. Phần lớn candidate là background. Nếu tất cả background dễ đều đóng góp loss như nhau, gradient từ chúng có thể lấn át tín hiệu positive.

Two-stage detector cũng gặp mất cân bằng, nhưng thường dùng sampling ở RPN và RoI head để giới hạn số positive/negative mỗi batch. One-stage dense detector thường phải xử lý số lượng negative lớn hơn, nên focal loss là một giải pháp nổi bật.

### 10.2. Focal loss

\[
FL(p_t)=-\alpha_t(1-p_t)^\gamma\log(p_t).
\]

Khi `p_t\to1`, mẫu dễ có trọng số rất nhỏ. Khi `p_t` thấp, loss vẫn lớn hơn để mô hình tập trung vào mẫu khó. Nếu `\gamma=0`, focal loss trở về cross-entropy có trọng số alpha theo định nghĩa tương ứng.

Focal loss không đồng nghĩa oversampling. Nó điều chỉnh trọng số loss theo độ khó của dự đoán, còn sampling thay đổi phân bố mẫu được đưa vào loss.

### 10.3. Multi-task loss

Một detector thường có nhiều mục tiêu:

\[
L=\lambda_{cls}L_{cls}
+\lambda_{box}L_{box}
+\lambda_{obj}L_{obj}
+\lambda_{aux}L_{aux}.
\]

Không phải mọi mô hình đều có đủ bốn thành phần; một số gộp objectness và class score, hoặc thêm centerness, quality estimation hay mask loss. Các hệ số lambda cân bằng độ lớn loss và gradient. Nếu một nhánh có gradient lớn hơn nhiều, nó có thể chi phối quá trình học.

Khi debug, theo dõi loss từng nhánh và số positive samples. Tổng loss giảm không đảm bảo AP tăng nếu một thành phần chi phối hoặc assignment có vấn đề.

## 11. NMS và post-processing

### 11.1. Tại sao cần NMS?

Một đối tượng có thể được nhiều anchor/điểm dự đoán bằng các box gần nhau. Nếu giữ tất cả, hệ thống báo cùng một đối tượng nhiều lần. NMS chọn box có score cao nhất, rồi loại các box cùng lớp có IoU vượt ngưỡng với box đã chọn; lặp lại cho đến khi hết candidate hoặc đạt giới hạn.

Quy trình khái niệm:

```mermaid
flowchart TD
    A["Decoded boxes + scores"] --> B["Score threshold"]
    B --> C["Sort candidates by score"]
    C --> D["Select highest-score box"]
    D --> E["Suppress overlapping boxes"]
    E --> F{"Candidates remain?"}
    F -->|Yes| D
    F -->|No| G["Final detections"]
```

NMS thường chạy theo từng lớp (class-aware). Class-agnostic NMS loại box chồng lấn dù khác lớp; lựa chọn này có thể gây xóa nhầm hai đối tượng khác lớp nằm gần nhau.

### 11.2. Ngưỡng NMS

- Ngưỡng IoU thấp: loại nhiều box chồng lấn, có nguy cơ bỏ hai đối tượng gần nhau.
- Ngưỡng IoU cao: giữ nhiều box gần nhau, có nguy cơ duplicate detections.
- Score threshold cao: giảm candidate và false positives nhưng có thể bỏ đối tượng khó/nhỏ.
- Max detections thấp: giới hạn số box cuối, có thể cắt mất đối tượng trong ảnh đông.

Các tham số này ảnh hưởng trực tiếp precision/recall và latency. Chọn chúng trên validation theo giao thức đã định, không tinh chỉnh trên test.

### 11.3. Soft-NMS và biến thể

Soft-NMS giảm score của box chồng lấn thay vì loại bỏ ngay. Điều này có thể giữ lại một số box hợp lệ khi các đối tượng gần nhau. Các biến thể như class-agnostic NMS, DIoU-NMS hoặc weighted box fusion có hành vi khác nhau và phải được đánh giá theo dữ liệu.

NMS là post-processing không khả vi trong dạng tiêu chuẩn; box predictions được học qua detection loss trước đó. Có những detector hiện đại dùng set prediction và matching để giảm phụ thuộc NMS, nhưng đó là một hướng thiết kế khác.

## 12. Đánh giá detector: IoU, AP và mAP

### 12.1. Matching prediction với ground truth

Để đánh giá một lớp ở một ngưỡng IoU:

1. Sắp xếp predicted boxes theo score giảm dần.
2. Với mỗi prediction, tìm ground-truth chưa được ghép có IoU lớn nhất trong cùng ảnh và cùng lớp.
3. Nếu IoU đạt ngưỡng và ground truth chưa được match, tính TP.
4. Nếu không đạt ngưỡng hoặc ground truth đã được match, tính FP.
5. Ground-truth chưa được phát hiện là FN.

Một ground truth chỉ được ghép một lần trong quy tắc AP thông dụng. Một prediction duplicate sau prediction đúng thường bị tính FP.

### 12.2. Precision–recall và AP

Khi duyệt predictions theo score giảm dần, ta tạo precision và recall tại các điểm. Average Precision (AP) tổng hợp đường precision–recall theo quy tắc benchmark.

AP cao nghĩa là detector xếp hạng tốt các detection đúng và duy trì precision khi recall tăng. AP không phải accuracy của từng box; nó phụ thuộc score ranking, matching, IoU threshold, class và quy tắc interpolation/integration.

### 12.3. mAP và các ngưỡng IoU

Mean Average Precision (mAP) thường là trung bình AP qua các lớp; trong một số benchmark, AP còn được trung bình qua nhiều IoU thresholds. Luôn ghi rõ quy ước benchmark.

- **AP50:** AP ở IoU threshold 0.50; tiêu chuẩn match dễ hơn.
- **AP75:** AP ở IoU threshold 0.75; đòi hỏi localization chính xác hơn.
- **COCO AP:** thường lấy trung bình AP qua IoU từ 0.50 đến 0.95 với bước 0.05, đồng thời tổng hợp theo lớp.
- **AP_S / AP_M / AP_L:** AP theo nhóm kích thước đối tượng nhỏ, vừa và lớn theo định nghĩa dataset/benchmark.

Không so sánh AP50 của mô hình này với COCO AP của mô hình khác như thể cùng metric. Ghi rõ dataset, IoU thresholds, max detections, area ranges và evaluator.

### 12.4. Proposal recall trong two-stage detector

Để chẩn đoán RPN, có thể đo recall của proposals trước RoI head: tỷ lệ ground-truth có ít nhất một proposal đạt IoU trên ngưỡng khi lấy top-k proposals. Nếu proposal recall thấp, RoI head không thể sửa lỗi do vùng thật không được đề xuất.

Nên báo recall theo top-k và IoU threshold, ví dụ recall@100 hoặc recall@1000. Chỉ số này là chẩn đoán nội bộ; nó không thay AP cuối.

### 12.5. Detection không dùng pixel accuracy

Pixel accuracy phù hợp hơn với một số tác vụ segmentation, nhưng ngay cả segmentation cũng có thể bị background áp đảo. Với object detection, đơn vị dự đoán là box/instance và metric tiêu chuẩn là AP/mAP, recall, precision theo matching; không dùng accuracy pixel để thay AP.

## 13. Tốc độ, throughput và chi phí triển khai

### 13.1. Latency và throughput khác nhau

- **Latency:** thời gian để xử lý một ảnh hoặc một yêu cầu từ đầu đến cuối.
- **Throughput:** số ảnh/giây khi xử lý theo batch hoặc luồng.
- **Peak memory:** bộ nhớ GPU/CPU cao nhất.
- **Compute:** FLOPs hoặc phép tính ước lượng.
- **Model size:** số tham số và kích thước checkpoint.

Mô hình có throughput cao với batch lớn chưa chắc có latency thấp cho một yêu cầu đơn lẻ. Hệ thống real-time cần đo batch size phù hợp với luồng triển khai.

### 13.2. Đo toàn pipeline

Khi so sánh two-stage và one-stage, đo cả:

1. Decode/resize/normalize ảnh.
2. Backbone và neck.
3. Proposal generation hoặc dense head.
4. Box decode và score filtering.
5. NMS.
6. Chuyển dữ liệu giữa CPU/GPU và serialize kết quả nếu có.

Chỉ đo thời gian forward của backbone sẽ bỏ qua phần chi phí có thể khác biệt đáng kể giữa detector.

### 13.3. Các yếu tố cần giữ cố định

- Cùng GPU/CPU, driver và framework.
- Cùng input resolution và preprocessing.
- Cùng precision (FP32, FP16, BF16) và backend.
- Cùng batch size và số warm-up iterations.
- Đồng bộ CUDA trước khi đo thời gian GPU.
- Báo percentile latency (p50/p95) nếu ứng dụng nhạy với tail latency.
- Ghi NMS implementation và số candidate đầu vào.

Không suy ra mô hình “real-time” chỉ từ FPS trên một máy khác. Real-time là yêu cầu của hệ thống và phải gắn với phần cứng, batch, độ phân giải và latency budget cụ thể.

## 14. Chọn two-stage hay one-stage theo bài toán

| Điều kiện | Two-stage có thể phù hợp khi | One-stage có thể phù hợp khi |
|---|---|---|
| Độ chính xác định vị | Cần proposal refinement và có ngân sách tính toán | Cần AP tốt nhưng ưu tiên pipeline gọn |
| Tốc độ | Latency cho phép nhiều bước xử lý | Throughput/latency là ràng buộc lớn |
| Đối tượng nhỏ | Có FPN/proposal đủ recall và RoI refinement | Có feature stride nhỏ, multi-scale head phù hợp |
| Ảnh đông đối tượng | Proposal top-k đủ lớn, RoI xử lý được | Dense head và NMS xử lý được candidate đông |
| Thiết bị biên | Có thể dùng backbone/ROI tối ưu nhưng memory cần đo | Có model nhỏ/accelerator-friendly phù hợp |
| Nghiên cứu | Muốn phân tích proposal recall và RoI refinement | Muốn khảo sát dense assignment, focal loss, anchor-free |

Cả hai họ đều cần kiểm tra chất lượng annotation, split, metric và chi phí. Không có lựa chọn đúng chỉ từ việc biết dataset là ảnh hay mô hình có tên phổ biến.

### 14.1. Câu hỏi ra quyết định

Trước khi chọn detector, hãy trả lời:

1. Đối tượng nhỏ nhất chiếm bao nhiêu pixel sau resize?
2. Có bao nhiêu đối tượng trung bình/tối đa mỗi ảnh?
3. Cần AP50, COCO AP hay recall ở một threshold cụ thể?
4. Latency p95 và bộ nhớ tối đa là bao nhiêu?
5. Có cần instance masks hoặc keypoints không?
6. Dữ liệu có lớp hiếm, ảnh đông hoặc domain shift không?
7. Có đủ dữ liệu để tuning anchors, assignment và threshold không?

## 15. Dữ liệu, annotation và augmentation

### 15.1. Chất lượng box labels

Box lệch vài pixel có thể ảnh hưởng mạnh AP75 hoặc đối tượng nhỏ. Cần kiểm tra:

- Box có bao đúng đối tượng theo quy ước annotation?
- Có bỏ sót object instances không?
- Nhãn class có nhất quán không?
- Box có bị đảo tọa độ, bằng 0 hoặc vượt ảnh không?
- Crowd/ignore regions được biểu diễn theo evaluator không?
- Cùng một đối tượng có box trùng lặp trong annotation không?

Label noise ở localization có thể làm box regression khó hội tụ và tạo trần chất lượng thấp dù backbone mạnh.

### 15.2. Chia tập chống leakage

Nếu nhiều ảnh từ cùng video, scene, camera, bệnh nhân hoặc phiên ghi nhận, chia ngẫu nhiên từng ảnh có thể để ảnh gần trùng lặp ở train và test. Hãy chia theo đơn vị tổng quát hóa mong muốn: video, scene, camera, bệnh nhân, thời gian hoặc nguồn dữ liệu.

Các ảnh gốc và bản augment/crop của chúng phải ở cùng split. Không tạo crop/patch trước rồi chia ngẫu nhiên nếu chúng cùng nguồn ảnh.

### 15.3. Augmentation phải biến đổi box đồng bộ

- Horizontal flip: biến đổi cả ảnh và x-coordinates của box.
- Resize: nhân tọa độ x/y theo scale tương ứng.
- Crop: dịch tọa độ, clip theo crop và loại box không còn hợp lệ theo quy tắc.
- Mosaic/MixUp/CutMix: cần cập nhật boxes và labels của các ảnh nguồn; cách xử lý vùng bị che phụ thuộc implementation.
- Rotation/affine: cần biến đổi bốn góc và tính lại axis-aligned box nếu format yêu cầu.

Chỉ augment ảnh mà không biến đổi box tương ứng sẽ tạo target sai. Với đối tượng nhỏ, augmentation crop mạnh có thể vô tình xóa nhiều positive instances.

## 16. PyTorch/TorchVision: tạo target và huấn luyện Faster R-CNN

Ví dụ dưới đây minh họa giao diện detection của TorchVision. Giả sử dataset trả về ảnh RGB float tensor có shape `(C,H,W)` với giá trị trong [0,1], và target có boxes XYXY cùng labels. Trong Faster R-CNN của TorchVision, nhãn 0 dành cho background nên các lớp foreground thường được đánh số từ 1 đến K.

### 16.1. Cấu trúc một mẫu

```python
import torch

image = torch.rand(3, 480, 640)

target = {
    "boxes": torch.tensor(
        [
            [50.0, 40.0, 180.0, 420.0],
            [120.0, 200.0, 430.0, 450.0],
        ],
        dtype=torch.float32,
    ),
    "labels": torch.tensor([1, 2], dtype=torch.int64),
}

assert image.ndim == 3
assert target["boxes"].shape == (2, 4)
assert target["labels"].shape == (2,)
assert torch.all(target["boxes"][:, 2] > target["boxes"][:, 0])
assert torch.all(target["boxes"][:, 3] > target["boxes"][:, 1])
```

Trong dataset thật, mỗi ảnh có số box khác nhau nên không thể stack targets thành một tensor hình chữ nhật đơn giản. Detection DataLoader thường dùng collate function giữ images và targets dưới dạng list.

```python
def detection_collate_fn(batch):
    images, targets = zip(*batch)
    return list(images), list(targets)
```

### 16.2. Khởi tạo Faster R-CNN

```python
import torch
from torchvision.models.detection import fasterrcnn_resnet50_fpn

NUM_FOREGROUND_CLASSES = 3
NUM_CLASSES_WITH_BACKGROUND = NUM_FOREGROUND_CLASSES + 1

model = fasterrcnn_resnet50_fpn(
    weights=None,
    weights_backbone=None,
    num_classes=NUM_CLASSES_WITH_BACKGROUND,
)
```

Đoạn này khởi tạo mô hình không dùng pretrained weights. Nếu dùng weights pretrained, cách thay predictor/head và cách ánh xạ class names phải tuân theo phiên bản TorchVision. Việc thay num_classes cần đảm bảo số nhãn dataset tương thích với head.

### 16.3. Một bước huấn luyện

```python
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model.to(device)
model.train()

images = [image.to(device)]
targets = [{
    "boxes": target["boxes"].to(device),
    "labels": target["labels"].to(device),
}]

optimizer = torch.optim.SGD(
    [p for p in model.parameters() if p.requires_grad],
    lr=0.005,
    momentum=0.9,
    weight_decay=0.0005,
)

loss_dict = model(images, targets)
total_loss = sum(loss for loss in loss_dict.values())

optimizer.zero_grad(set_to_none=True)
total_loss.backward()
optimizer.step()

print({name: float(value.detach()) for name, value in loss_dict.items()})
```

Ở chế độ train, TorchVision detection model nhận list ảnh và list target, rồi trả dictionary loss. Tên và số loss phụ thuộc model; không hard-code giả định mọi detector đều trả cùng các key. Với batch thực, dùng collate function để tạo list ảnh/target.

### 16.4. Suy luận và đọc output

```python
model.eval()

with torch.inference_mode():
    predictions = model([image.to(device)])

prediction = predictions[0]
boxes = prediction["boxes"].cpu()
scores = prediction["scores"].cpu()
labels = prediction["labels"].cpu()

keep = scores >= 0.5
boxes = boxes[keep]
scores = scores[keep]
labels = labels[keep]

print(boxes.shape, scores.shape, labels.shape)
```

Ở chế độ eval, mô hình trả list detection; mỗi phần tử thường có boxes, labels và scores. Các box đã qua post-processing theo cấu hình model. Threshold 0.5 ở ví dụ chỉ là minh họa; chọn score threshold trên validation theo mục tiêu và không xem đây là ngưỡng chung cho mọi lớp/dataset.

### 16.5. Lưu ý khi dùng RetinaNet/one-stage

TorchVision cũng có các one-stage model như RetinaNet. API khởi tạo, head và quy ước nhãn có thể khác Faster R-CNN; đặc biệt cách mã hóa foreground/background của classification head không nên suy ra từ ví dụ Faster R-CNN. Khi đổi kiến trúc:

- Đọc đúng tài liệu phiên bản đang dùng.
- Kiểm tra miền giá trị và format boxes/labels.
- Xác nhận target label range cho model đó.
- In loss dictionary và kiểm tra từng loss hữu hạn.
- Chạy một batch nhỏ qua train/eval trước khi chạy toàn bộ dataset.

Không dùng chung target label mapping cho mọi thư viện detector nếu chưa xác nhận quy ước.

## 17. Ví dụ tính IoU và NMS bằng TorchVision

### 17.1. Tính IoU của hai box

```python
import torch
from torchvision.ops import box_iou

boxes_a = torch.tensor([[0., 0., 10., 10.]])
boxes_b = torch.tensor([[5., 0., 15., 10.]])

ious = box_iou(boxes_a, boxes_b)
print(ious)  # tensor([[0.3333]])
```

`box_iou` nhận tensor box XYXY. Kiểm tra box có tọa độ hợp lệ và cùng quy ước trước khi tính. Nếu dùng box normalized XYWH, phải chuyển về XYXY theo đúng kích thước ảnh trước.

### 17.2. NMS cho một lớp

```python
import torch
from torchvision.ops import nms

boxes = torch.tensor([
    [10., 10., 100., 100.],
    [12., 12., 98., 98.],
    [200., 200., 260., 260.],
])
scores = torch.tensor([0.95, 0.82, 0.70])

keep = nms(boxes, scores, iou_threshold=0.5)
print(keep)
```

NMS trả chỉ số box được giữ, theo thứ tự score giảm dần. Ví dụ hai box đầu chồng lấn mạnh nên box score thấp hơn có thể bị loại; box thứ ba ở xa nên được giữ.

### 17.3. NMS theo lớp

Khi nhiều lớp có thể xuất hiện ở cùng vị trí, dùng NMS theo lớp để box của class khác nhau không triệt tiêu lẫn nhau. TorchVision cung cấp `batched_nms` nhận class index như nhóm.

```python
from torchvision.ops import batched_nms

labels = torch.tensor([1, 1, 2])
keep = batched_nms(
    boxes,
    scores,
    labels,
    iou_threshold=0.5,
)
```

Trong pipeline production, model có thể đã áp dụng NMS nội bộ. Không áp dụng NMS lần thứ hai mà không hiểu output semantics, vì có thể làm mất detection hợp lệ.

## 18. Thiết kế benchmark two-stage và one-stage

Một benchmark có ý nghĩa cần trả lời rõ đang so sánh **kiến trúc tổng thể** hay **cơ chế head/proposal**.

### 18.1. Protocol đề xuất

1. Chia train/validation/test theo scene, video, camera hoặc thực thể độc lập phù hợp.
2. Cố định class mapping, box format và annotation rules.
3. Chọn baseline two-stage và one-stage có quy mô/backbone hợp lý.
4. Xác định input resolution, augmentation và pretrained data.
5. Dùng ngân sách tuning tương đương, hoặc ghi rõ đây là ablation cố định hyperparameter.
6. Chọn checkpoint và threshold/NMS trên validation.
7. Đánh giá test bằng evaluator và cấu hình đã chốt.
8. Đo latency, throughput và memory trên cùng phần cứng.
9. Lặp seed hoặc split khi ngân sách cho phép; báo biến thiên.
10. Phân tích AP theo lớp/kích thước, proposal recall và lỗi định vị.

### 18.2. Bảng kết quả nên có

| Detector | Backbone | Input size | AP | AP50 | AP75 | AP small | Latency p50/p95 | Peak memory |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Two-stage baseline | Ghi rõ | Ghi rõ | Đo | Đo | Đo | Đo | Đo | Đo |
| One-stage baseline | Ghi rõ | Ghi rõ | Đo | Đo | Đo | Đo | Đo | Đo |

Không điền số liệu giả định vào báo cáo benchmark thật. Nếu chỉ có một lần chạy, nói rõ giới hạn; nếu nhiều seed, báo mean ± SD hoặc CI theo đơn vị phù hợp.

### 18.3. Phân tích lỗi theo nhóm

Ngoài metric tổng thể, nên xem:

- **Small objects:** box có quá ít pixel hoặc bị backbone downsample xóa?
- **Crowded scenes:** NMS có loại nhầm hai đối tượng gần nhau?
- **Occlusion:** box dự đoán thiếu phần bị che hay nhầm class?
- **Aspect ratio hiếm:** anchor có phù hợp hoặc regression có khó?
- **Class confusion:** các lớp giống nhau có bị nhầm?
- **Domain shift:** camera, ánh sáng, thời tiết hoặc thiết bị mới làm score/AP giảm?
- **Annotation quality:** prediction hợp lý nhưng ground truth không đầy đủ?

Một AP trung bình có thể che giấu việc mô hình gần như không phát hiện lớp hiếm hoặc vật thể nhỏ.

## 19. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra/sửa |
|---|---|---|
| Loss box NaN hoặc âm bất thường | Box sai format, tọa độ đảo, kích thước bằng 0 | Kiểm tra XYXY, clip và finite values |
| Không có positive samples | Anchor/assignment không phù hợp, label mapping sai | In số positive/negative theo batch và IoU |
| RPN proposal recall thấp | Anchors, feature stride hoặc proposal top-k không phù hợp | Đo recall@k theo IoU, xem kích thước box |
| One-stage loss bị background chi phối | Dense negative quá nhiều | Kiểm tra focal loss, sampling, positive assignment |
| AP50 tốt nhưng AP75 thấp | Localization chưa chính xác | Xem box regression, annotation, resolution và box loss |
| AP small thấp | Downsampling quá mạnh, feature stride lớn | Giữ feature độ phân giải cao, FPN, tăng input size |
| Nhiều duplicate boxes | Score/NMS hoặc class-wise handling chưa đúng | Kiểm tra IoU threshold, NMS theo lớp |
| Hai vật thể gần nhau bị gộp | NMS quá mạnh hoặc class-agnostic | Thử threshold/Soft-NMS và phân tích scene |
| Precision thấp | Score threshold thấp, class confusion hoặc annotation | Chọn threshold trên validation, xem PR và false positives |
| Recall thấp | Threshold cao, proposal thiếu hoặc object nhỏ | Kiểm tra proposal recall, score threshold và feature levels |
| Train tốt, test kém | Leakage, overfit hoặc domain shift | Group/time split, external validation, audit nguồn |
| Latency đo không ổn định | Chưa warm-up/sync, batch và NMS thay đổi | Đồng bộ CUDA, cố định input và đo p50/p95 |
| Target labels lỗi khi đổi model | Quy ước class index khác nhau | Đọc API và kiểm tra label range của detector |

## 20. Bài tập tự luyện và đáp án đối chiếu

### Bài 1 — Phân biệt hai pipeline

Mô tả ngắn gọn hai bước của Faster R-CNN. Vì sao RPN không cần dự đoán class cụ thể như person/car trong thiết kế phổ biến?

<details>
<summary>Đáp án bài 1</summary>

RPN tạo region proposals bằng objectness và box deltas; RoI head trích feature theo từng proposal, phân loại lớp cụ thể và tinh chỉnh box. RPN chỉ cần phân biệt vùng có đối tượng với background để đề xuất vùng; việc phân loại class cụ thể được thực hiện ở RoI head.

</details>

### Bài 2 — Tính IoU

Hai box có diện tích lần lượt 100 và 100, diện tích giao 50. Tính IoU và cho biết nếu ngưỡng matching là 0.5 thì prediction có đạt ngưỡng không?

<details>
<summary>Đáp án bài 2</summary>

Diện tích hợp là `100+100-50=150`. IoU = `50/150=0.333`. Không đạt ngưỡng 0.5.

</details>

### Bài 3 — Anchor và anchor-free

Một detector dự đoán box offsets so với các anchor có scale/aspect ratio định trước. Detector khác dự đoán khoảng cách từ một điểm feature tới bốn cạnh box. Phân loại mỗi detector theo anchor-based/anchor-free. Điều này có tự xác định nó là one-stage hay two-stage không?

<details>
<summary>Đáp án bài 3</summary>

Detector đầu là anchor-based; detector thứ hai là anchor-free. Chỉ từ thông tin anchor-based/anchor-free không thể kết luận one-stage/two-stage; đó là hai trục kiến trúc khác nhau. Cần xem có proposal stage riêng trước head cuối hay không.

</details>

### Bài 4 — Tại sao cần focal loss?

Một ảnh tạo 10.000 candidate locations nhưng chỉ có 20 positive. Nếu dùng cross-entropy thông thường cho tất cả candidate, vấn đề nào có thể xảy ra? Focal loss thay đổi trọng số mẫu ra sao?

<details>
<summary>Đáp án bài 4</summary>

Các negative dễ có thể áp đảo tổng loss/gradient do số lượng quá lớn. Focal loss nhân cross-entropy với `(1-p_t)^\gamma`, làm giảm đóng góp của mẫu đã phân loại dễ và giữ trọng số tương đối lớn hơn cho mẫu khó. Nó không tự sửa nhãn sai hoặc assignment kém.

</details>

### Bài 5 — AP50 và AP75

Một detector có AP50 cao nhưng AP75 thấp. Điều đó gợi ý vấn đề gì? Nêu hai cách kiểm tra.

<details>
<summary>Đáp án bài 5</summary>

Detector thường nhận ra đúng đối tượng nhưng box chưa khớp đủ chính xác ở ngưỡng IoU cao. Có thể xem overlay prediction/ground truth, phân tích box regression loss, kích thước ảnh, feature stride, annotation quality và AP theo kích thước đối tượng.

</details>

### Bài 6 — NMS

Hai prediction cùng lớp có IoU 0.8, scores lần lượt 0.92 và 0.75. Nếu NMS threshold là 0.5, điều gì thường xảy ra? Nếu hai box thuộc hai lớp khác nhau và dùng class-aware NMS thì sao?

<details>
<summary>Đáp án bài 6</summary>

Box score 0.92 được chọn trước; box score 0.75 thường bị suppress vì IoU 0.8 vượt ngưỡng 0.5. Với class-aware NMS, hai box thuộc hai lớp khác nhau được xử lý ở các nhóm riêng và không triệt tiêu nhau chỉ vì overlap.

</details>

### Bài 7 — Proposal recall

Faster R-CNN có RPN recall@100 thấp. RoI classifier rất mạnh có thể khắc phục hoàn toàn vấn đề này không? Vì sao?

<details>
<summary>Đáp án bài 7</summary>

Không. RoI head chỉ xử lý proposals được tạo; nếu ground-truth object không có proposal đủ overlap, head không có vùng phù hợp để phân loại/refine. Cần kiểm tra anchor design, feature stride, proposal top-k, RPN objectness và box regression.

</details>

### Bài 8 — Tính toán latency

Detector A có forward 20 ms và NMS 8 ms. Detector B có forward 24 ms và NMS 2 ms. Bỏ qua phần khác, latency tổng mỗi ảnh là bao nhiêu? Có thể chỉ dựa forward time để chọn mô hình không?

<details>
<summary>Đáp án bài 8</summary>

A: 28 ms; B: 26 ms. Nếu chỉ xem forward, A có vẻ nhanh hơn nhưng toàn pipeline B nhanh hơn. Cần đo preprocessing, transfer, decode, NMS và latency ở batch/thiết bị triển khai.

</details>

### Bài 9 — Quy ước nhãn TorchVision

Trong ví dụ Faster R-CNN TorchVision có 3 lớp foreground. Vì sao cấu hình thường đặt `num_classes=4` và labels foreground bắt đầu từ 1?

<details>
<summary>Đáp án bài 9</summary>

Head Faster R-CNN của TorchVision có thêm class 0 cho background. Ba lớp foreground được đánh số 1, 2, 3, nên tổng số class head là 4. Quy ước này phụ thuộc model/API; không suy ra cùng mapping cho mọi one-stage detector hoặc framework.

</details>

### Bài 10 — Thiết kế benchmark

Bạn cần chọn detector cho camera giao thông, có xe máy nhỏ và yêu cầu latency p95 dưới 50 ms. Đề xuất ít nhất bốn yếu tố phải kiểm soát và ba metric/kết quả cần báo.

<details>
<summary>Gợi ý đáp án bài 10</summary>

Kiểm soát split theo camera/video/thời gian, input resolution, backbone/pretraining, augmentation, batch size, precision, GPU/backend, NMS và ngân sách tuning. Báo COCO AP hoặc AP50/AP75 theo benchmark, AP small/recall xe máy, latency p50/p95 và peak memory/throughput. Chọn threshold/NMS trên validation, đánh giá test độc lập. Phải đo trên phần cứng triển khai và cùng pipeline đầu-cuối.

</details>

## 21. Checklist trước khi chọn detector

- [ ] Đã xác định rõ tác vụ là detection box, instance segmentation hay tác vụ dense khác.
- [ ] Đã thống nhất box format, tọa độ, class mapping và quy tắc annotation.
- [ ] Đã kiểm tra số lượng/kích thước đối tượng, đặc biệt lớp hiếm và vật thể nhỏ.
- [ ] Đã xác định cần two-stage hay one-stage theo câu hỏi và ràng buộc triển khai.
- [ ] Đã phân biệt lựa chọn anchor-based/anchor-free với số giai đoạn detector.
- [ ] Đã kiểm tra backbone, neck, feature strides và multi-scale features.
- [ ] Đã kiểm tra matching, số positive/negative và từng thành phần loss.
- [ ] Đã định rõ score threshold, NMS mode, IoU threshold và max detections trên validation.
- [ ] Đã chọn evaluator, IoU thresholds, AP/mAP và area ranges đúng benchmark.
- [ ] Đã đo latency đầu-cuối, throughput và peak memory trên phần cứng mục tiêu.
- [ ] Đã chia tập theo video/scene/camera/đối tượng để tránh leakage.
- [ ] Đã lưu config, checkpoint, code version, seed và quy trình hậu xử lý.
- [ ] Đã đánh giá test độc lập sau khi chốt lựa chọn.

## 22. Ghi nhớ cốt lõi

**Two-stage detector** tạo proposals trước rồi dùng RoI head để phân loại và tinh chỉnh box; Faster R-CNN là ví dụ tiêu biểu với RPN chia sẻ feature backbone. **One-stage detector** dự đoán class/objectness và box trực tiếp trên các feature map; SSD, RetinaNet, YOLO và FCOS minh họa những cách thiết kế dense head khác nhau. Focal loss giúp giảm ảnh hưởng của các negative dễ trong dense prediction; FPN, assignment và NMS là những thành phần có ảnh hưởng lớn tới chất lượng cuối.

Không có họ detector nào luôn thắng. Hãy đánh giá bằng cùng dữ liệu, quy tắc matching, AP/mAP, nhóm kích thước đối tượng và phép đo latency đầu-cuối. Với **AI_DEEP_LEARNING**, lựa chọn kiến trúc tốt là lựa chọn đáp ứng được chất lượng định vị, khả năng phát hiện lớp/đối tượng khó, ngân sách tính toán và điều kiện triển khai của bài toán cụ thể.
