# Đánh giá bằng IoU, mAP, Dice và metric theo từng lớp

> **Chương:** Phát hiện và phân đoạn  
> **Module:** AI_DEEP_LEARNING — thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt nhiệm vụ object detection, semantic segmentation và instance segmentation để chọn metric đúng.
2. Tính và diễn giải Intersection over Union (IoU) cho bounding box và mask.
3. Tính Dice coefficient, hiểu quan hệ giữa Dice và IoU và nhận biết khi hai cách aggregate cho kết luận khác nhau.
4. Giải thích precision, recall, Average Precision (AP) và mean Average Precision (mAP) trong đánh giá object detection.
5. Phân biệt AP50, AP75 và mAP@[.50:.95], hiểu vai trò của confidence threshold, IoU threshold và matching.
6. Đọc metric theo từng lớp, support, confusion matrix và các nhóm kích thước đối tượng.
7. Thiết kế quy trình đánh giá nhất quán về annotation, resize, ignore region, NMS và checkpoint.
8. Tính IoU/Dice theo lớp bằng PyTorch, sử dụng công cụ đánh giá detection và báo cáo độ bất định đúng đơn vị độc lập.

## 1. Chọn metric theo đúng bài toán

Các bài toán thị giác có thể cùng dùng CNN hoặc backbone Transformer nhưng đầu ra và cách đánh giá khác nhau. Trước khi chọn metric, cần xác định mô hình đang trả lời câu hỏi nào.

| Nhiệm vụ | Đầu ra | Metric thường dùng | Đơn vị đánh giá |
|---|---|---|---|
| **Object detection** | Hộp giới hạn, nhãn lớp, confidence | AP, mAP, AP50, AP75, AR | Ảnh và tập đối tượng trong ảnh |
| **Semantic segmentation** | Nhãn lớp cho từng pixel | IoU, mean IoU, Dice, pixel accuracy | Pixel, ảnh hoặc volume theo quy ước |
| **Instance segmentation** | Mask riêng cho từng đối tượng, lớp và confidence | Mask AP, mAP theo IoU | Instance/object |
| **Panoptic segmentation** | Phân vùng semantic và instance thống nhất | PQ, SQ, RQ cùng IoU | Segment/instance |
| **Keypoint detection** | Tọa độ keypoint và confidence | AP theo OKS hoặc khoảng cách | Đối tượng/người |

Một metric không thể thay thế mọi metric khác. Ví dụ:

- Bounding-box IoU đánh giá mức chồng lấp của hai hộp, không đo chất lượng mask từng pixel.
- Dice đánh giá độ trùng nhau giữa hai tập pixel, không trực tiếp đo khả năng phát hiện đúng số lượng instance.
- mAP của object detection phụ thuộc cả confidence ranking, phân loại, localization và matching; nó không chỉ là trung bình IoU.
- Pixel accuracy có thể rất cao khi nền chiếm gần hết ảnh, dù mô hình bỏ sót hoàn toàn vùng đối tượng nhỏ.

Trong bài này, phần chính tập trung vào IoU, Dice, mAP và metric theo lớp cho detection và segmentation.

### 1.1. Ba loại phân đoạn cần phân biệt

**Semantic segmentation** gán một class ID cho mỗi pixel. Hai đối tượng cùng lớp không nhất thiết được phân biệt thành hai instance.

**Instance segmentation** dự đoán mask riêng cho từng đối tượng. Hai chiếc xe cạnh nhau có cùng class “car” nhưng cần hai mask khác nhau.

**Panoptic segmentation** kết hợp hai góc nhìn: vùng “stuff” như đường/bầu trời và các “thing” có instance như xe/người.

Nếu mục tiêu chỉ là phân loại pixel, mean IoU hoặc Dice theo lớp có thể phù hợp. Nếu cần đếm và định vị từng vật thể, phải đánh giá instance matching và AP. Dùng một metric sai nhiệm vụ có thể khiến hệ thống trông tốt nhưng không đáp ứng yêu cầu sản phẩm.

## 2. Intersection over Union (IoU)

IoU đo tỷ lệ phần giao giữa dự đoán và ground truth so với phần hợp:

\[
\operatorname{IoU}(A,B)=
\frac{|A\cap B|}{|A\cup B|}
=
\frac{|A\cap B|}
{|A|+|B|-|A\cap B|}.
\]

Giá trị nằm trong \([0,1]\):

- 1: dự đoán trùng hoàn toàn ground truth.
- 0: không có phần giao.
- Giá trị ở giữa: mức chồng lấp một phần.

IoU có thể dùng cho bounding box, mask nhị phân, vùng semantic của một lớp hoặc instance mask. Cần nêu rõ đối tượng A/B là gì và cách tính trên ảnh hay toàn tập.

### 2.1. Ví dụ tính IoU bằng tay

Giả sử ground-truth mask có 100 pixel thuộc lớp lỗi, dự đoán có 80 pixel, trong đó 60 pixel trùng nhau:

\[
|A\cap B|=60,
\qquad
|A\cup B|=100+80-60=120.
\]

Do đó:

\[
\operatorname{IoU}=\frac{60}{120}=0{,}5.
\]

Dự đoán bao phủ đúng 60 pixel nhưng cũng bỏ sót 40 pixel ground truth và thêm 20 pixel ngoài vùng. IoU phản ánh đồng thời false positive và false negative qua hợp của hai tập.

### 2.2. IoU cho bounding box

Với hộp theo quy ước tọa độ xyxy:

\[
b=(x_{\min},y_{\min},x_{\max},y_{\max}),
\]

diện tích hộp là:

\[
A=(x_{\max}-x_{\min})(y_{\max}-y_{\min})
\]

khi quy ước tọa độ liên tục với biên phải/dưới không bao gồm pixel kế tiếp. Một số định dạng cũ dùng tọa độ pixel nguyên và quy tắc inclusive có cộng 1; không được trộn hai quy ước trong cùng phép tính.

Giao của hai hộp:

\[
x_1=\max(x_{\min}^{(A)},x_{\min}^{(B)}),\quad
y_1=\max(y_{\min}^{(A)},y_{\min}^{(B)}),
\]

\[
x_2=\min(x_{\max}^{(A)},x_{\max}^{(B)}),\quad
y_2=\min(y_{\max}^{(A)},y_{\max}^{(B)}).
\]

Chiều rộng/cao phần giao là:

\[
w_I=\max(0,x_2-x_1),\qquad
h_I=\max(0,y_2-y_1),
\]

và \(A_I=w_Ih_I\). Sau đó:

\[
\operatorname{IoU}=\frac{A_I}{A_A+A_B-A_I}.
\]

IoU hộp chỉ phản ánh overlap hình chữ nhật. Một hộp có thể có IoU cao dù tâm đối tượng lệch nhẹ, hoặc có IoU thấp với đối tượng rất nhỏ khi sai lệch tọa độ chỉ vài pixel.

### 2.3. IoU cho segmentation mask

Với một lớp \(c\), xác định:

- TP: pixel dự đoán là lớp \(c\) và ground truth cũng là \(c\).
- FP: pixel dự đoán là \(c\) nhưng ground truth là lớp khác.
- FN: pixel ground truth là \(c\) nhưng dự đoán thành lớp khác.

Khi đó:

\[
\boxed{\operatorname{IoU}_c=
\frac{TP_c}{TP_c+FP_c+FN_c}.}
\]

True negative không xuất hiện trong công thức IoU. Đây là một ưu điểm khi nền chiếm diện tích rất lớn: hàng triệu pixel nền được dự đoán đúng không trực tiếp làm IoU lớp đối tượng tăng.

### 2.4. Ngưỡng IoU không phải metric hoàn chỉnh

Trong detection, IoU thường dùng làm điều kiện xác định một detection có khớp ground-truth object hay không. Ví dụ IoU ≥ 0,5 có thể được xem là match ở ngưỡng 0,5, nếu lớp đúng và ground truth chưa được match trước đó.

Một ngưỡng cố định không cho biết toàn bộ chất lượng localization. Detection có IoU 0,51 và detection có IoU 0,91 đều là true positive tại ngưỡng 0,5. Vì vậy, benchmark thường báo cáo nhiều ngưỡng IoU.

## 3. Dice coefficient

Dice đo độ trùng giữa hai tập bằng hai lần phần giao chia cho tổng kích thước hai tập:

\[
\operatorname{Dice}(A,B)
=\frac{2|A\cap B|}{|A|+|B|}.
\]

Với segmentation theo một lớp:

\[
\boxed{
\operatorname{Dice}_c=
\frac{2TP_c}{2TP_c+FP_c+FN_c}.
}
\]

Dice nằm trong \([0,1]\), bằng 1 khi hai mask trùng hoàn toàn. Dice cũng không dùng true negative.

### 3.1. Quan hệ giữa Dice và IoU

Với cùng một cặp tập A và B, cùng cách tính trên cùng pixel:

\[
\operatorname{Dice}
=\frac{2\operatorname{IoU}}{1+\operatorname{IoU}},
\qquad
\operatorname{IoU}
=\frac{\operatorname{Dice}}{2-\operatorname{Dice}}.
\]

Ví dụ IoU = 0,5 thì:

\[
\operatorname{Dice}=\frac{2(0{,}5)}{1+0{,}5}
=\frac{2}{3}\approx0{,}667.
\]

Quan hệ đơn điệu này cho thấy với một mask nhị phân đơn lẻ, Dice và IoU xếp hạng các dự đoán giống nhau. Tuy nhiên, khi tổng hợp qua ảnh, lớp hoặc batch theo các cách khác nhau, mean Dice và mean IoU có thể cho kết quả và thứ hạng mô hình khác nhau.

### 3.2. Dice có lợi thế gì?

Dice đặt trọng số lớn hơn cho phần giao so với tổng diện tích hai vùng và thường được dùng trong segmentation y tế hoặc bài toán vùng nhỏ. Dice có thể dễ diễn giải với người dùng quan tâm mức độ trùng mask.

Tuy nhiên, Dice không tự giải quyết:

- Lớp không xuất hiện trong ground truth.
- Mất cân bằng giữa các lớp.
- Sai khác lớn ở một nhóm bệnh nhân/ảnh.
- Chất lượng ranh giới ở các đối tượng rất nhỏ.
- Sự khác nhau giữa aggregate theo pixel và aggregate theo ảnh.

Các trường hợp này cần quy ước rõ và metric bổ trợ.

### 3.3. Ví dụ TP, FP, FN

Giả sử một lớp vùng tổn thương có:

\[
TP=60,\quad FP=20,\quad FN=40.
\]

Khi đó:

\[
\operatorname{IoU}=\frac{60}{60+20+40}=0{,}5,
\]

\[
\operatorname{Dice}=\frac{120}{120+20+40}
=\frac{120}{180}\approx0{,}667.
\]

Nếu chỉ báo Dice mà không nêu metric được tính theo lớp/ảnh hay toàn tập, người đọc chưa thể so sánh kết quả với một báo cáo khác.

## 4. Mean IoU và Dice theo từng lớp

Với \(C\) lớp, tính IoU riêng từng lớp:

\[
\operatorname{mIoU}=
\frac1C\sum_{c=1}^{C}\operatorname{IoU}_c.
\]

Tương tự:

\[
\operatorname{MeanDice}=
\frac1C\sum_{c=1}^{C}\operatorname{Dice}_c.
\]

Cách trung bình đều cho mỗi lớp trọng số bằng nhau, bất kể lớp đó có 100 pixel hay 10 triệu pixel. Đây là lý do mIoU hữu ích khi muốn tránh để lớp nền áp đảo.

### 4.1. Macro, micro và weighted averaging

| Cách aggregate | Cách tính | Điều được nhấn mạnh |
|---|---|---|
| **Macro** | Tính metric từng lớp rồi trung bình đều | Hiệu năng cân bằng giữa lớp phổ biến và hiếm |
| **Weighted macro** | Trung bình metric theo support của lớp | Lớp nhiều pixel/mẫu có trọng số lớn |
| **Micro/global** | Cộng TP/FP/FN qua lớp trước rồi tính | Tổng số pixel/đối tượng đóng góp |
| **Per-image mean** | Tính metric từng ảnh rồi trung bình | Mỗi ảnh có trọng số bằng nhau |

Các cách này trả lời câu hỏi khác nhau. Ví dụ, global IoU cho lớp lỗi trên toàn tập có thể cao vì ảnh có vùng lỗi lớn đóng góp nhiều pixel; per-image mean có thể nhấn mạnh các ảnh có vùng lỗi nhỏ hơn.

### 4.2. Có tính background vào mIoU không?

Không có một quy tắc duy nhất cho mọi benchmark. Một số giao thức tính cả background, một số loại background khỏi mean. Nếu background chiếm phần lớn ảnh, tính nó vào mIoU có thể làm điểm tổng tăng đáng kể dù các lớp đối tượng chưa tốt.

Báo cáo phải nêu:

- Danh sách class ID được tính.
- Background có được tính hay không.
- Ignore label/void region được xử lý ra sao.
- Lớp không có ground truth được tính, bỏ qua hay gán một quy ước cụ thể.
- Mean được tính theo lớp, theo ảnh hay theo volume.

Không được âm thầm bỏ lớp khó hoặc lớp không xuất hiện chỉ trong một mô hình.

### 4.3. Lớp không xuất hiện trong ground truth

Nếu một lớp không xuất hiện trong một ảnh, nhưng mô hình cũng không dự đoán lớp đó, union của lớp bằng 0 nên IoU không xác định. Nếu mô hình dự đoán nhầm lớp đó, union > 0 và IoU bằng 0.

Một số benchmark bỏ qua lớp absent trong ảnh khi tính per-image mean; số khác gộp pixel toàn tập trước khi tính; số khác quy định lớp absent có điểm 1 nếu cả prediction và ground truth đều rỗng. Những chính sách này không tương đương. Cần dùng đúng quy tắc benchmark và ghi rõ.

## 5. Confusion matrix cho semantic segmentation

Confusion matrix pixel-level có kích thước \(C\times C\), trong đó hàng là class ground truth, cột là class prediction:

\[
M_{ij}=\#\{p:y_p=i,\hat y_p=j\}.
\]

Với lớp \(c\):

\[
TP_c=M_{cc},
\]

\[
FN_c=\sum_jM_{cj}-M_{cc},
\qquad
FP_c=\sum_iM_{ic}-M_{cc}.
\]

Từ đó tính IoU, Dice, precision và recall theo lớp.

### 5.1. Ví dụ ma trận nhầm lẫn

Giả sử có ba lớp: background, road, vehicle:

| Ground truth \ Prediction | Background | Road | Vehicle |
|---|---:|---:|---:|
| Background | 800 | 30 | 20 |
| Road | 40 | 500 | 10 |
| Vehicle | 15 | 25 | 60 |

Với lớp vehicle:

- TP = 60.
- FN = 15 + 25 = 40.
- FP = 20 + 10 = 30.

\[
\operatorname{IoU}_{vehicle}
=\frac{60}{60+40+30}
\approx0{,}462.
\]

\[
\operatorname{Dice}_{vehicle}
=\frac{120}{120+40+30}
\approx0{,}632.
\]

Ma trận cho biết vehicle bị nhầm với background và road bao nhiêu, điều mà một con số mIoU không thể hiện.

### 5.2. Ignore index và vùng không đánh giá

Trong annotation có thể có pixel chưa được gán nhãn, vùng bị che, vùng ngoài phạm vi hoặc nhãn đặc biệt. Các pixel này cần được loại khỏi loss/metric theo đúng benchmark, thường qua ignore_index hoặc valid mask.

Nếu coi ignore pixel là background, mô hình bị phạt sai hoặc được thưởng sai. Nếu bỏ quá nhiều pixel sau khi xem prediction, metric sẽ bị thiên lệch. Quy tắc ignore phải dựa trên annotation/protocol, không dựa trên việc mô hình làm tốt hay kém ở vùng đó.

## 6. Object detection: precision, recall và Average Precision

Object detection trả về một danh sách detection cho mỗi ảnh. Mỗi detection thường gồm:

- Bounding box.
- Class label.
- Confidence score.

Để đánh giá, cần ghép prediction với ground-truth objects. Một detection thường được xem là true positive nếu:

1. Lớp dự đoán đúng.
2. IoU với một ground-truth object chưa được ghép đạt ngưỡng yêu cầu.
3. Nó là detection hợp lệ theo quy tắc matching của benchmark.

Các detection còn lại có thể là false positive; ground-truth object chưa được phát hiện là false negative.

### 6.1. Matching là một-một

Trong đánh giá phổ biến, mỗi ground-truth object chỉ được ghép với tối đa một detection. Nếu hai hộp dự đoán cùng khớp một đối tượng, detection có confidence cao hơn được xét trước; detection trùng còn lại bị tính false positive.

Điều này ngăn mô hình tạo nhiều hộp quanh cùng một vật thể để tăng số true positive. Quy tắc matching chính xác còn phụ thuộc benchmark, crowd/ignore regions và thứ tự confidence.

### 6.2. Precision và recall

\[
\operatorname{Precision}=\frac{TP}{TP+FP},
\qquad
\operatorname{Recall}=\frac{TP}{TP+FN}.
\]

Precision trả lời: trong các detection được đưa ra, bao nhiêu detection đúng? Recall trả lời: trong các đối tượng ground truth, bao nhiêu đối tượng được phát hiện?

Khi thay đổi confidence threshold:

- Threshold cao: thường ít detection hơn, precision có thể tăng nhưng recall giảm.
- Threshold thấp: thường nhiều detection hơn, recall có thể tăng nhưng false positive cũng tăng.

Không thể chọn một confidence threshold duy nhất rồi chỉ báo precision/recall nếu muốn đánh giá toàn bộ khả năng xếp hạng detection. AP tổng hợp thông tin trên nhiều threshold confidence.

### 6.3. Precision-recall curve

Sắp xếp detection theo confidence giảm dần. Khi lần lượt thêm detection, tính cumulative TP/FP và recall/precision. Ta thu được đường precision-recall:

- Trục x: recall.
- Trục y: precision.

Một detector tốt duy trì precision cao khi recall tăng. AP tóm tắt diện tích dưới đường PR theo quy ước nội suy của benchmark.

### 6.4. Average Precision (AP)

AP được tính riêng cho từng lớp tại một ngưỡng IoU và một giao thức matching. Có nhiều quy ước tính diện tích dưới PR curve:

- Nội suy precision envelope rồi tích phân theo các điểm recall.
- Lấy trung bình precision tại một số mức recall cố định, ví dụ 11 hoặc 101 điểm.
- Cách tích phân/định nghĩa riêng của benchmark.

Vì vậy, hai con số cùng tên AP có thể không hoàn toàn so sánh được nếu dùng evaluator khác nhau. Khi công bố, nêu benchmark, IoU thresholds, interpolation và các giới hạn detection.

### 6.5. Ví dụ tính AP minh họa

Một lớp có 3 ground-truth objects. Các detection sau khi sắp confidence giảm dần có kết quả:

| Thứ tự | Kết quả | TP tích lũy | FP tích lũy | Precision | Recall |
|---:|---|---:|---:|---:|---:|
| 1 | TP | 1 | 0 | 1,000 | 0,333 |
| 2 | FP | 1 | 1 | 0,500 | 0,333 |
| 3 | TP | 2 | 1 | 0,667 | 0,667 |
| 4 | TP | 3 | 1 | 0,750 | 1,000 |

Với precision envelope, precision tại recall 1/3 có thể lấy giá trị lớn nhất đạt được ở recall bằng hoặc lớn hơn 1/3; tương tự tại 2/3 và 1. Trong ví dụ đơn giản này, các mức precision nội suy lần lượt là 1, 0,75 và 0,75. AP theo cách lấy diện tích bậc thang là:

\[
AP=\frac13(1)+\frac13(0{,}75)+\frac13(0{,}75)
\approx0{,}833.
\]

Đây là minh họa cách hiểu AP, không thay thế evaluator chính thức như COCO. AP 101-point có thể cho con số hơi khác vì cách lấy mẫu recall cố định.

## 7. mAP, AP50, AP75 và COCO AP

### 7.1. Mean Average Precision

Nếu có \(C\) lớp và AP của lớp \(c\) là \(AP_c\), mean AP theo các lớp được tính:

\[
\operatorname{mAP}=\frac1C\sum_{c=1}^{C}AP_c.
\]

mAP cho mỗi lớp trọng số bằng nhau theo cách aggregate macro. Nếu dataset có lớp phổ biến và hiếm, mAP có thể phản ánh tốt hơn trung bình AP theo lớp so với một metric gộp theo số detection.

Tuy nhiên, cần biết lớp nào được đưa vào trung bình, lớp không có ground truth được xử lý ra sao và benchmark có lọc class/category nào không.

### 7.2. AP50 và AP75

- **AP50:** AP tính với điều kiện match IoU ≥ 0,50.
- **AP75:** AP tính với điều kiện match IoU ≥ 0,75.

AP50 dễ đạt hơn vì cho phép hộp lệch nhiều hơn. AP75 đòi hỏi localization chính xác hơn. Nếu AP50 cao nhưng AP75 thấp, mô hình có thể tìm đúng đối tượng nhưng hộp chưa khít.

### 7.3. mAP@[.50:.95]

Trong COCO-style evaluation, AP thường được tính tại các IoU thresholds:

\[
0{,}50,\ 0{,}55,\ 0{,}60,\ldots,\ 0{,}95
\]

rồi lấy trung bình theo ngưỡng và lớp theo quy tắc evaluator. Chỉ số thường được gọi mAP@[.50:.95] hoặc COCO AP. Nó nghiêm ngặt hơn AP50 đơn lẻ vì đánh giá localization trên nhiều mức overlap.

COCO evaluator còn có các quy tắc về recall sampling, area ranges (small/medium/large), maximum detections, crowd annotations và ignore regions. Khi báo cáo, ghi tên benchmark và evaluator thay vì chỉ ghi “mAP”.

### 7.4. AP theo kích thước đối tượng

Một detector có thể tốt với vật thể lớn nhưng kém với vật thể nhỏ. COCO-style metrics thường tách AP small, medium và large theo diện tích ground-truth object và quy ước benchmark.

Báo cáo theo kích thước giúp chẩn đoán:

- Resize đầu vào có làm mất vật thể nhỏ không?
- Feature map stride có quá lớn?
- Anchor/proposal có phù hợp scale?
- NMS có loại nhầm các đối tượng gần nhau?
- Dataset có đủ mẫu nhỏ/khó không?

Không so AP-small giữa hai benchmark nếu ngưỡng diện tích và cách xử lý ảnh khác nhau.

## 8. Metric theo từng lớp và theo từng nhóm

Metric tổng thể có thể che giấu một lớp hoạt động kém. Cần báo cáo per-class metrics cùng support.

### 8.1. Per-class segmentation metrics

Với mỗi lớp, nên báo:

- IoU.
- Dice.
- Precision và recall.
- Số ảnh/volume có xuất hiện lớp.
- Số pixel hoặc số instance ground truth.
- Khoảng bất định khi phù hợp.

Ví dụ minh họa:

| Lớp | Support (ảnh có lớp) | IoU | Dice |
|---|---:|---:|---:|
| Background | 500 | 0,98 | 0,99 |
| Road | 480 | 0,87 | 0,93 |
| Vehicle | 260 | 0,61 | 0,76 |
| Pedestrian | 90 | 0,42 | 0,59 |

Mean IoU có thể trông chấp nhận được nhờ background và road, nhưng pedestrian yếu. Nếu người đi bộ là lớp quan trọng, cần đặt tiêu chí riêng.

### 8.2. Per-class detection AP

AP được tính riêng theo lớp nên mAP không cho biết lớp nào có AP thấp. Hãy xem AP theo category, số ground-truth instances và kích thước object.

Một lớp có rất ít instance có thể có AP dao động mạnh. Không kết luận chắc chắn từ AP 0,0 trên 2 object hoặc AP 0,9 trên 3 object; phải xem support và độ bất định.

### 8.3. Slice theo điều kiện dữ liệu

Ngoài class, có thể phân tích theo:

- Camera, site, thiết bị.
- Ánh sáng, blur, noise, compression.
- Kích thước đối tượng, độ che khuất.
- Mật độ đối tượng trong ảnh.
- Nguồn annotation hoặc thời gian thu thập.
- Nhóm ảnh có/không có đối tượng.

Các slice quan trọng nên được xác định trước. Nếu tạo quá nhiều tổ hợp sau khi xem test, kết quả dễ bị selection bias. Mỗi slice cần ghi số ảnh, số instance và số đơn vị độc lập.

## 9. Aggregation: pixel, ảnh, instance hay volume?

Một trong những nguyên nhân khiến các báo cáo không so sánh được là cùng tên metric nhưng khác cách tổng hợp.

### 9.1. Global IoU (gộp toàn pixel)

Cộng TP/FP/FN trên tất cả ảnh trước rồi tính IoU. Ảnh có nhiều pixel lớp đó đóng góp nhiều hơn.

Phù hợp khi estimand là tỷ lệ pixel đúng trên toàn bộ tập và các pixel được coi là đơn vị đóng góp theo quy ước.

### 9.2. Mean per-image IoU

Tính IoU riêng từng ảnh rồi trung bình. Mỗi ảnh có trọng số bằng nhau, dù ảnh có vùng đối tượng lớn hay nhỏ.

Có thể phản ánh tốt trải nghiệm trung bình trên một ảnh, nhưng ảnh không có lớp đó tạo ra vấn đề union bằng 0 và cần quy tắc xử lý.

### 9.3. Per-volume hoặc per-patient mean

Trong ảnh y tế, một bệnh nhân có thể có nhiều lát cắt hoặc volume. Tính metric theo từng bệnh nhân rồi trung bình có thể phù hợp hơn khi mục tiêu là hiệu năng trên bệnh nhân mới. Nếu gộp mọi pixel của tất cả bệnh nhân, bệnh nhân có volume lớn hơn có thể chi phối kết quả.

### 9.4. Instance-level AP

Detection/instance segmentation đánh giá từng instance với matching một-một. Không thể thay bằng pixel-level IoU trung bình nếu nhiệm vụ cần đếm số đối tượng và phát hiện từng vật thể.

Báo cáo cần ghi rõ đơn vị aggregate, vì “IoU = 0,8” chưa đủ mô tả metric.

## 10. Quy trình đánh giá nhất quán

Trước khi chạy evaluator, khóa các quyết định:

1. Dataset version và test manifest.
2. Class mapping, annotation format và ignore labels.
3. Kích thước ảnh, resize, crop, interpolation và coordinate convention.
4. Model checkpoint và chế độ inference.
5. Confidence threshold, NMS hoặc postprocessing nếu metric yêu cầu.
6. IoU thresholds, AP interpolation và evaluator version.
7. Quy tắc aggregate theo lớp/ảnh/instance/volume.
8. Chính sách lớp absent, crowd, ignored object và ảnh không có object.
9. Metric chính, metric bổ trợ và subgroup đã định trước.

### 10.1. Detection inference

Một pipeline detection thường gồm:

- Model forward tạo logits/class scores và box regression.
- Decode box về tọa độ ảnh gốc.
- Clip box theo biên ảnh.
- Chuyển scores thành confidence.
- Áp dụng score threshold và NMS nếu kiến trúc yêu cầu.
- Đưa danh sách prediction cùng ground truth vào evaluator.

Thứ tự và tham số NMS ảnh hưởng trực tiếp số detection, precision và recall. Cần khóa NMS IoU threshold, class-aware/class-agnostic policy và maximum detections. Không điều chỉnh NMS theo test để chọn kết quả đẹp.

### 10.2. Segmentation inference

Với semantic segmentation:

- Model trả logits \((B,C,H',W')\).
- Resize logits hoặc prediction về kích thước annotation theo protocol.
- Chọn class bằng argmax hoặc threshold theo lớp.
- Bỏ qua pixel có ignore label.
- Tính confusion matrix hoặc TP/FP/FN theo lớp.

Nếu resize logits, thường nội suy logits trước argmax; nếu resize nhãn rời rạc, dùng nearest-neighbor. Không dùng bilinear trực tiếp trên class ID vì có thể tạo nhãn trung gian không hợp lệ.

### 10.3. Kiểm tra alignment và annotation

Một metric có thể sai dù code không báo lỗi nếu:

- Box dùng xywh nhưng evaluator hiểu xyxy.
- Tọa độ normalized [0,1] bị hiểu là pixel.
- Mask bị lệch một pixel do crop/resize không đồng bộ.
- Class ID trong prediction khác mapping ground truth.
- Ignore label bị coi là class thật.
- Prediction được ghép với nhãn của ảnh khác.

Nên kiểm tra trực quan một số ảnh với ground truth và prediction được vẽ chồng, gồm cả trường hợp đúng, sai và không có đối tượng.

## 11. Thực hành PyTorch: IoU và Dice theo lớp

Đoạn code dưới đây tính confusion matrix pixel-level cho semantic segmentation multiclass. Giả định:

- Prediction logits có shape \((B,C,H,W)\).
- Target class-index có shape \((B,H,W)\), dtype integer.
- Giá trị ignore được quy định bằng ignore_index.
- Prediction và target đã cùng kích thước không gian.

~~~python
import torch

@torch.no_grad()
def segmentation_confusion_matrix(
    logits,
    targets,
    num_classes,
    ignore_index=255,
):
    if logits.ndim != 4:
        raise ValueError("logits must have shape (B, C, H, W)")
    if targets.ndim != 3:
        raise ValueError("targets must have shape (B, H, W)")
    if logits.shape[0] != targets.shape[0]:
        raise ValueError("Batch dimensions do not match")
    if logits.shape[-2:] != targets.shape[-2:]:
        raise ValueError("Spatial dimensions do not match")
    if logits.shape[1] != num_classes:
        raise ValueError("Unexpected number of classes")

    predictions = logits.argmax(dim=1)
    valid = targets != ignore_index

    y_true = targets[valid].long()
    y_pred = predictions[valid].long()

    if y_true.numel() == 0:
        raise ValueError("No valid pixels after applying ignore_index")

    if ((y_true < 0) | (y_true >= num_classes)).any():
        raise ValueError("Target contains an invalid class ID")

    encoded = y_true * num_classes + y_pred
    matrix = torch.bincount(
        encoded,
        minlength=num_classes * num_classes,
    ).reshape(num_classes, num_classes)

    return matrix
~~~

Từ confusion matrix, tính các metric:

~~~python
def metrics_from_confusion(matrix):
    matrix = matrix.to(torch.float64)
    tp = matrix.diag()
    fp = matrix.sum(dim=0) - tp
    fn = matrix.sum(dim=1) - tp

    union = tp + fp + fn
    dice_denominator = 2 * tp + fp + fn

    iou = torch.full_like(tp, float("nan"))
    dice = torch.full_like(tp, float("nan"))

    present = union > 0
    iou[present] = tp[present] / union[present]

    dice_present = dice_denominator > 0
    dice[dice_present] = (
        2 * tp[dice_present] / dice_denominator[dice_present]
    )

    # Macro trung bình trên lớp có union > 0 trong tập đánh giá.
    mean_iou = iou[present].mean() if present.any() else torch.tensor(float("nan"))
    mean_dice = dice[dice_present].mean() if dice_present.any() else torch.tensor(float("nan"))

    return {
        "iou_per_class": iou,
        "dice_per_class": dice,
        "mean_iou_present_classes": mean_iou,
        "mean_dice_present_classes": mean_dice,
        "support_per_class": matrix.sum(dim=1),
        "confusion_matrix": matrix,
    }
~~~

Ví dụ sử dụng:

~~~python
num_classes = 4
logits = torch.randn(2, num_classes, 64, 64)
targets = torch.randint(0, num_classes, (2, 64, 64))
targets[:, :4, :4] = 255

matrix = segmentation_confusion_matrix(
    logits, targets, num_classes, ignore_index=255
)
result = metrics_from_confusion(matrix)

print("confusion matrix:\n", result["confusion_matrix"])
print("IoU per class:", result["iou_per_class"])
print("Dice per class:", result["dice_per_class"])
print("mean IoU:", result["mean_iou_present_classes"].item())
~~~

Trong ví dụ, lớp absent ở cả target lẫn prediction không có union và được trả về NaN, sau đó loại khỏi mean. Đây chỉ là một chính sách minh họa; benchmark cụ thể có thể yêu cầu cách xử lý khác. Khi so sánh các mô hình, phải dùng cùng chính sách và báo rõ lớp nào không có support.

### 11.1. Vì sao không lấy trung bình IoU của từng batch?

Nếu batch có số pixel hợp lệ khác nhau, trung bình các IoU batch với trọng số bằng nhau không bằng IoU tính từ confusion matrix cộng dồn toàn bộ tập. Cách ổn định là cộng confusion matrix của mọi batch trước, rồi tính TP/FP/FN và metric ở cuối.

Với per-image mean, cần tính metric từng ảnh và aggregate theo ảnh có quy tắc absent-class được định trước. Không trộn per-image mean với global IoU rồi gọi cả hai là mIoU.

## 12. Thực hành detection: sử dụng evaluator chuẩn

Detection có matching, confidence ranking, nhiều IoU thresholds và quy tắc xử lý object khó. Tự viết evaluator đơn giản dễ sai ở các trường hợp duplicate detection, crowd, ignored object hoặc recall interpolation.

Trong PyTorch, có thể dùng TorchMetrics với backend phù hợp để đánh giá bounding boxes. Ví dụ sau minh họa cấu trúc dữ liệu đầu vào; phiên bản package và backend phải được pin trong dự án:

~~~python
# pip install torchmetrics torchvision pycocotools

import torch
from torchmetrics.detection import MeanAveragePrecision

metric = MeanAveragePrecision(
    box_format="xyxy",
    iou_type="bbox",
)

preds = [
    {
        "boxes": torch.tensor(
            [[10.0, 12.0, 50.0, 60.0],
             [70.0, 20.0, 95.0, 55.0]]
        ),
        "scores": torch.tensor([0.95, 0.72]),
        "labels": torch.tensor([1, 2]),
    }
]

targets = [
    {
        "boxes": torch.tensor(
            [[11.0, 13.0, 51.0, 59.0],
             [68.0, 22.0, 94.0, 56.0]]
        ),
        "labels": torch.tensor([1, 2]),
    }
]

metric.update(preds, targets)
computed = metric.compute()

for name, value in computed.items():
    print(name, value)
~~~

Mỗi phần tử trong danh sách tương ứng một ảnh. Boxes có shape \((N_{\mathrm{obj}},4)\), scores là confidence và labels là class IDs. Target chứa boxes và labels. Một ảnh có thể có zero detections hoặc zero ground-truth objects; cần giữ đúng cấu trúc rỗng mà evaluator yêu cầu.

### 12.1. Kiểm tra kết quả evaluator

Các trường metric cụ thể phụ thuộc phiên bản TorchMetrics/backend. Thông thường cần xem các giá trị như mAP, mAP50, mAP75, mAR và các metric theo kích thước. Nếu cần AP từng lớp, kiểm tra cấu hình class-wise metrics của phiên bản đã pin và xác minh class ID mapping.

Không so kết quả TorchMetrics với COCO API hoặc một thư viện khác khi chưa xác minh:

- IoU thresholds.
- Recall thresholds/interpolation.
- Max detections.
- Area ranges.
- Crowd/ignore handling.
- Class/category filtering.
- Box coordinate convention.

### 12.2. Detection không có ground truth

Ảnh không có đối tượng vẫn quan trọng: mọi detection sai trên ảnh đó là false positive theo quy tắc evaluator. Không được bỏ ảnh negative khỏi test chỉ vì nó không có object.

Ngược lại, lớp không có ground truth trong toàn bộ test có thể khiến AP của lớp đó không xác định. Hãy dùng chính sách evaluator và báo số instance theo lớp; không tự gán AP = 0 hoặc 1 nếu benchmark không quy định.

## 13. Diễn giải metric và lỗi thường gặp

### 13.1. mIoU cao nhưng lớp nhỏ kém

Background hoặc lớp phổ biến có thể đóng góp phần lớn pixel. Xem IoU từng lớp, support và confusion matrix; không chỉ nhìn mean.

### 13.2. AP50 cao nhưng AP75 thấp

Mô hình thường tìm được vùng đối tượng nhưng localization chưa chính xác. Kiểm tra box regression, input resolution, feature stride, annotation quality và kích thước object.

### 13.3. Precision cao nhưng recall thấp

Confidence threshold hoặc score ranking có thể quá bảo thủ; mô hình bỏ sót nhiều object. Kiểm tra PR curve và threshold trên validation, cùng object size và class support.

### 13.4. Recall cao nhưng precision thấp

Mô hình phát ra nhiều detection sai hoặc nhiều duplicate boxes. Kiểm tra confidence threshold, NMS, class confusion và ảnh nền không có object.

### 13.5. Dice cao nhưng biên mask chưa tốt

Dice/IoU là overlap metrics, có thể ít nhạy với một số sai lệch biên ở vùng lớn. Với tác vụ cần ranh giới chính xác, bổ sung boundary IoU, Hausdorff distance hoặc surface distance theo giao thức phù hợp. Những metric này nhạy với spacing và cách xử lý empty mask.

### 13.6. Pixel accuracy cao nhưng mIoU thấp

Nền chiếm nhiều pixel nên dự đoán nền đúng tạo accuracy cao, trong khi các lớp foreground bị bỏ sót. Báo per-class IoU/Dice và confusion matrix.

### 13.7. Kết quả thay đổi mạnh khi resize mask

Có thể interpolation làm thay đổi class ID hoặc mask bị lệch so với ảnh. Dùng nearest-neighbor cho mask nhãn rời rạc; kiểm tra trực quan annotation sau crop/resize.

### 13.8. Metric cao bất thường

Rà soát duplicate images, patch/volume leakage, train/test patient overlap, class mapping, ảnh có watermark hoặc nhãn suy ra từ tên file. Metric không thay thế kiểm tra protocol.

## 14. Độ bất định và so sánh mô hình

Metric trên test là ước lượng từ số ảnh/instance hữu hạn. Một kết quả mAP hoặc mIoU duy nhất không thể hiện hết mức biến thiên.

### 14.1. Bootstrap theo đơn vị độc lập

Nếu nhiều ảnh thuộc cùng bệnh nhân/sản phẩm/video, bootstrap theo patient/product/video khi mục tiêu là đối tượng mới. Nếu lấy mẫu từng ảnh trong nhóm có tương quan, khoảng tin cậy có thể quá hẹp.

Với detection, lấy mẫu lại ảnh hoặc group ảnh rồi tính lại AP trên tập resampled, giữ toàn bộ prediction và ground truth của ảnh được chọn. Với segmentation, có thể bootstrap theo ảnh/volume/patient rồi tính lại metric theo đúng aggregate.

### 14.2. Paired bootstrap

Khi so mô hình A và B trên cùng test units:

1. Lấy cùng một danh sách ảnh/group có hoàn lại cho cả A và B.
2. Tính metric A và B trên đúng replicate đó.
3. Lưu chênh lệch \(\Delta=M_A-M_B\).
4. Lặp nhiều lần và lấy khoảng phân vị của \(\Delta\).

Paired resampling giữ lại độ khó chung của từng ảnh và thường phù hợp hơn việc bootstrap hai mô hình trên hai mẫu độc lập giả tạo.

### 14.3. Biến thiên theo seed khác với test uncertainty

Chạy nhiều seed để đo độ ổn định huấn luyện. Bootstrap test trên một checkpoint để đo độ bất định lấy mẫu test có điều kiện trên checkpoint. Hai nguồn này không thay thế nhau.

Nếu kết quả của hai mô hình chênh rất ít, báo cả seed-level variation, test CI và chi phí. Không chọn seed có metric test cao nhất rồi gọi đó là kết quả đại diện.

## 15. Thiết kế báo cáo đánh giá detection và segmentation

Một bảng báo cáo nên bao gồm metric chính và bối cảnh đủ để diễn giải.

### 15.1. Bảng segmentation mẫu

Các số dưới đây chỉ là **minh họa giả định**:

| Lớp | Số ảnh có lớp | Số đơn vị độc lập | IoU | Dice |
|---|---:|---:|---:|---:|
| Background | 500 | 80 | 0,97 | 0,985 |
| Defect-A | 210 | 62 | 0,78 | 0,876 |
| Defect-B | 95 | 41 | 0,54 | 0,701 |
| Defect-C | 30 | 18 | 0,39 | 0,561 |

Nếu Defect-C là loại lỗi nguy hiểm, mean IoU tổng thể không đủ để quyết định triển khai. Cần xem số lượng mẫu, CI, recall và các ví dụ bỏ sót.

### 15.2. Bảng detection mẫu

Các số dưới đây chỉ là **minh họa giả định**:

| Lớp | Ground-truth instances | AP50 | AP75 | AP@[.50:.95] |
|---|---:|---:|---:|---:|
| Person | 2.400 | 0,91 | 0,76 | 0,68 |
| Vehicle | 1.800 | 0,94 | 0,82 | 0,73 |
| Small defect | 240 | 0,72 | 0,41 | 0,36 |

AP50 cao nhưng AP75 thấp ở small defect cho thấy cần xem localization, resolution và annotation. Support thấp khiến ước lượng AP lớp này có thể dao động mạnh.

### 15.3. Thông tin protocol cần kèm theo

- Dataset version, split manifest và đơn vị độc lập.
- Số ảnh, số instance và số ảnh không có object.
- Class mapping và quy tắc ignore/crowd.
- Box coordinate format và mask interpolation.
- IoU thresholds, AP interpolation và evaluator version.
- NMS, confidence handling, max detections.
- Cách aggregate mIoU/Dice theo pixel, ảnh, volume hoặc patient.
- Per-class support, metric và CI.
- Seed, checkpoint, preprocessing, phần cứng và chi phí suy luận.

Không điền số liệu minh họa vào báo cáo thực nghiệm. Mỗi metric phải truy xuất được từ prediction và annotation đã khóa.

## 16. Bài tập tự kiểm tra

### Bài 1 — Tính IoU và Dice

Ground-truth mask có 120 pixel, prediction có 100 pixel và phần giao có 80 pixel.

1. Tính union.
2. Tính IoU.
3. Tính Dice.
4. Kiểm tra quan hệ chuyển đổi Dice từ IoU.

### Bài 2 — Per-class IoU từ confusion matrix

Một lớp có TP = 50, FP = 20, FN = 30.

1. Tính IoU.
2. Tính Dice.
3. Nếu background có IoU 0,98 và lớp foreground này có IoU 0,50, mIoU hai lớp bằng bao nhiêu khi tính đều cả hai?

### Bài 3 — Precision và recall detection

Một lớp có 100 ground-truth objects. Sau matching ở IoU threshold 0,5, evaluator tìm được 72 TP và 18 FP.

1. Tính precision.
2. Tính recall.
3. Còn bao nhiêu ground-truth object chưa được phát hiện?

### Bài 4 — AP và confidence ranking

Một lớp có 4 ground-truth objects. Detection xếp theo confidence có chuỗi kết quả TP, TP, FP, TP, FP, TP.

Hãy tính precision và recall tích lũy sau từng detection. Vì sao AP phụ thuộc thứ tự confidence chứ không chỉ tổng số TP/FP cuối cùng?

### Bài 5 — AP50 và AP75

Một detector có AP50 = 0,88 và AP75 = 0,52.

Hãy nêu hai giả thuyết về lỗi localization và đề xuất hai kiểm tra trên ảnh prediction.

### Bài 6 — Lớp absent

Một test slice không có pixel ground truth của lớp “vehicle” và mô hình cũng không dự đoán vehicle. IoU lớp đó bằng bao nhiêu?

Giải thích vì sao cần theo protocol để quyết định bỏ qua, gán quy ước hay tính trên toàn tập.

### Bài 7 — Chọn bootstrap unit

Một bộ test có 2.000 ảnh từ 100 video, mỗi video 20 frame. Mục tiêu là phát hiện đối tượng trên video mới.

Nên bootstrap theo ảnh hay video? Vì sao? Khi so hai detector, cần giữ cấu trúc nào trong paired bootstrap?

### Đáp án và hướng dẫn đối chiếu

**Bài 1.**

\[
|A\cup B|=120+100-80=140.
\]

\[
IoU=80/140\approx0{,}5714.
\]

\[
Dice=160/(120+100)\approx0{,}7273.
\]

Từ IoU: \(2(0{,}5714)/(1+0{,}5714)\approx0{,}7273\).

**Bài 2.**

\[
IoU=50/(50+20+30)=0{,}50.
\]

\[
Dice=100/(100+20+30)=0{,}667.
\]

mIoU hai lớp \(=(0{,}98+0{,}50)/2=0{,}74\). Nếu loại background thì mean chỉ còn 0,50; vì vậy phải ghi rõ quy tắc tính lớp.

**Bài 3.**

\[
Precision=72/(72+18)=0{,}80.
\]

\[
Recall=72/100=0{,}72.
\]

Có \(100-72=28\) ground-truth objects chưa được phát hiện.

**Bài 4.** Sau từng detection:

| Detection | TP tích lũy | FP tích lũy | Precision | Recall |
|---:|---:|---:|---:|---:|
| TP | 1 | 0 | 1,000 | 0,25 |
| TP | 2 | 0 | 1,000 | 0,50 |
| FP | 2 | 1 | 0,667 | 0,50 |
| TP | 3 | 1 | 0,750 | 0,75 |
| FP | 3 | 2 | 0,600 | 0,75 |
| TP | 4 | 2 | 0,667 | 1,00 |

AP phụ thuộc vị trí của TP và FP trong danh sách confidence: TP xuất hiện sớm giúp precision cao ở recall cao; cùng số TP/FP cuối nhưng FP xuất hiện sớm hơn sẽ làm đường PR kém hơn.

**Bài 5.** Detector tìm được đối tượng nhưng hộp có thể chưa khít; hoặc hộp bị lệch nhiều hơn ở vật thể nhỏ/đối tượng chồng lấp. Kiểm tra overlay hộp dự đoán và ground truth; phân tích IoU distribution theo kích thước và lớp; kiểm tra resize/coordinate mapping và annotation.

**Bài 6.** Union bằng 0 nên IoU không xác định theo công thức. Một số evaluator bỏ lớp absent trong slice; một số tính trên toàn tập trước khi aggregate; chính sách phải theo benchmark. Không tự động coi đây là IoU 1 hoặc 0.

**Bài 7.** Bootstrap theo video vì các frame trong cùng video có tương quan và mục tiêu là video mới. Trong paired bootstrap, lấy cùng các video có hoàn lại cho hai detector và giữ toàn bộ frame, prediction và annotation của mỗi video được chọn.

## 17. Checklist trước khi công bố metric

- [ ] Đã xác định đúng nhiệm vụ detection, semantic segmentation hay instance segmentation.
- [ ] Đã khóa dataset, annotation, class mapping và test manifest.
- [ ] Đã xác minh box coordinate format, mask alignment và resize/interpolation.
- [ ] Ignore labels, crowd regions và object khó được xử lý theo protocol.
- [ ] IoU/Dice được tính đúng TP, FP, FN và quy tắc absent class.
- [ ] mIoU/Dice nêu rõ macro, weighted, global hay per-image/volume.
- [ ] Detection AP nêu IoU thresholds, matching, interpolation và evaluator.
- [ ] AP50, AP75 và mAP@[.50:.95] không bị gọi lẫn.
- [ ] NMS, score threshold và maximum detections được khóa.
- [ ] Có per-class metrics và support, không chỉ một mean tổng.
- [ ] Có phân tích theo object size, nguồn ảnh hoặc điều kiện quan trọng.
- [ ] Bootstrap/CI dùng đúng đơn vị độc lập; paired khi so mô hình trên cùng units.
- [ ] Số ảnh negative, số instance và số group được công bố.
- [ ] Prediction được ghép đúng sample ID với annotation.
- [ ] Checkpoint được chọn bằng validation; test không dùng để điều chỉnh metric hoặc postprocessing.
- [ ] Báo cáo có giới hạn, chi phí và evaluator version để tái lập.

## Kết luận

IoU, Dice và mAP đo những khía cạnh khác nhau của detection và segmentation. IoU và Dice lượng hóa overlap giữa vùng dự đoán với ground truth; mAP đánh giá khả năng xếp hạng detection qua confidence và điều kiện matching ở nhiều ngưỡng IoU. Metric theo từng lớp cho thấy những lớp hiếm hoặc khó mà một con số trung bình có thể che khuất.

Một đánh giá đáng tin cậy phải nêu rõ nhiệm vụ, đơn vị aggregate, class mapping, ignore policy, IoU thresholds, evaluator và cách xử lý lớp absent. Với dữ liệu có cấu trúc nhóm như bệnh nhân, video hoặc sản phẩm, độ bất định cũng phải được ước lượng theo đúng đơn vị độc lập. Khi kết hợp metric tổng thể, per-class support, phân tích lỗi và protocol tái lập, kết quả thực nghiệm mới phản ánh đúng chất lượng mô hình và khả năng sử dụng trong thực tế.
