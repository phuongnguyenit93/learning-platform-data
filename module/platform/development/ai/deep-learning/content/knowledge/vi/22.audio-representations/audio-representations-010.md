# Đánh giá theo clip, đoạn thời gian và sự kiện âm thanh

Một bản ghi âm có thể chứa nhiều loại thông tin ở những mức thời gian khác nhau. Một clip dài 20 giây có thể được gán nhãn “có tiếng còi”; một đoạn từ giây 8 đến giây 10 có thể được đánh dấu là tiếng còi; và trong đoạn đó có thể có hai lần còi riêng biệt. Ba cách mô tả này dẫn đến ba bài toán đánh giá khác nhau.

- **Clip-level evaluation:** dự đoán nhãn cho toàn bộ clip.
- **Segment-level evaluation:** dự đoán nhãn trên các khung hoặc đoạn thời gian cố định.
- **Event-level evaluation:** phát hiện từng sự kiện với thời điểm bắt đầu, kết thúc và lớp sự kiện.

Không thể dùng một metric duy nhất cho cả ba mức. Một mô hình có thể phân loại đúng clip vì nghe thấy tiếng còi ở đâu đó, nhưng định vị sai thời điểm; hoặc dự đoán đúng vùng thời gian nhưng gộp hai lần còi thành một sự kiện. Đánh giá cần khớp với cách nhãn được tạo và cách hệ thống sẽ được sử dụng.

Bài học thuộc chương **Biểu diễn âm thanh** của mô-đun **AI_DEEP_LEARNING**, tập trung vào thiết kế nhãn, metric, ghép dự đoán với ground truth, tổng hợp đầu ra từ các cửa sổ âm thanh, kiểm soát rò rỉ dữ liệu và triển khai đánh giá bằng Python.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt bài toán phân loại clip, phát hiện theo đoạn và phát hiện sự kiện.
2. Xác định đơn vị đánh giá, cấu trúc ground truth và đầu ra dự đoán.
3. Chọn metric phù hợp cho phân loại đơn nhãn và đa nhãn ở mức clip.
4. Tính precision, recall, F1, AP/mAP, ROC-AUC và PR-AUC trong đúng ngữ cảnh.
5. Phân biệt segment-based metrics với event-based metrics.
6. Tính temporal intersection over union (tIoU) giữa hai khoảng thời gian.
7. Ghép dự đoán với sự kiện thật theo lớp và theo quy tắc matching.
8. Hiểu onset/offset collar, event F1 và các metric phát hiện âm thanh như PSDS.
9. Tổng hợp dự đoán từ sliding windows, xử lý overlap và chọn threshold.
10. Thiết kế train/validation/test split để tránh rò rỉ từ cùng bản ghi.
11. Xây dựng pipeline đánh giá clip, segment và event bằng Python.
12. Báo cáo metric cùng đơn vị, thời gian, threshold và quy tắc hậu xử lý.

## 2. Ba mức biểu diễn nhãn âm thanh

### 2.1. Clip-level: sự kiện có xuất hiện trong clip không?

Clip-level tagging gán một hoặc nhiều nhãn cho toàn bộ bản ghi. Nhãn thường không chứa thời điểm cụ thể.

Ví dụ:

~~~text
recording_001.wav (00:00–00:20)
Labels: [car_horn, traffic, speech]
~~~

Câu hỏi đánh giá là: mô hình có nhận ra những lớp âm thanh xuất hiện ở bất kỳ đâu trong clip không?

Dữ liệu clip-level phù hợp với phân loại âm thanh môi trường, phân loại thể loại âm nhạc, phân loại cảnh âm thanh hoặc gắn tag cho thư viện audio. Nhãn clip có thể là:

- **Single-label:** mỗi clip thuộc đúng một lớp, ví dụ phân loại tiếng còi, tiếng chó hoặc tiếng mưa.
- **Multi-label:** một clip có thể chứa nhiều lớp đồng thời, ví dụ tiếng xe, người nói và tiếng còi.

Trong bài toán multi-label, mỗi lớp có một nhãn nhị phân độc lập. Tổng các nhãn không nhất thiết bằng 1.

### 2.2. Segment-level: lớp nào có mặt ở từng đoạn?

Segment-level evaluation chia clip thành các khung thời gian hoặc đoạn có độ dài xác định rồi đánh giá nhãn trên từng đơn vị.

Ví dụ với bước thời gian 1 giây:

~~~text
Thời gian:  0–1  1–2  2–3  3–4  4–5
Speech:      0    1    1    1    0
Dog bark:    0    0    1    0    0
Rain:        1    1    1    1    1
~~~

Một đoạn có thể có nhiều lớp cùng lúc. Đây là cách đánh giá thường dùng cho sound event detection (SED) khi mô hình xuất xác suất theo frame hoặc segment.

Cần xác định rõ:

- Độ dài frame/segment.
- Hop size giữa hai frame.
- Nhãn được gán theo bất kỳ phần giao nào, theo tỷ lệ thời gian hay theo tâm frame.
- Cách xử lý sự kiện cắt qua ranh giới segment.
- Mask cho vùng không được gán nhãn hoặc vùng không chắc chắn.

Thay đổi frame length hoặc hop size có thể làm thay đổi metric, nên phải báo cáo các tham số này.

### 2.3. Event-level: sự kiện bắt đầu và kết thúc khi nào?

Event-level evaluation xem mỗi lần xuất hiện là một instance có lớp và khoảng thời gian:

~~~text
Ground truth:
  car_horn  [2.40 s, 2.95 s]
  car_horn  [5.10 s, 5.55 s]
  dog_bark  [4.80 s, 6.20 s]

Prediction:
  car_horn  [2.30 s, 3.00 s]
  car_horn  [5.20 s, 5.70 s]
  dog_bark  [4.70 s, 6.10 s]
~~~

Một sự kiện thường được biểu diễn:

\[
e=(c,t_{\mathrm{on}},t_{\mathrm{off}})
\]

trong đó \(c\) là lớp, \(t_{\mathrm{on}}\) là thời điểm bắt đầu và \(t_{\mathrm{off}}\) là thời điểm kết thúc.

Câu hỏi đánh giá gồm:

- Có phát hiện đúng lớp không?
- Có phát hiện đúng instance không?
- Onset có gần thời điểm thật không?
- Offset có gần thời điểm thật không?
- Mô hình có bỏ sót sự kiện ngắn hoặc tạo nhiều dự đoán giả không?

Event-level quan trọng trong cảnh báo âm thanh, giám sát thiết bị, phân tích tiếng động bất thường, đếm tiếng vỗ tay, phát hiện còi hoặc định vị sự kiện trong âm thanh dài.

### 2.4. Không đánh đồng clip, segment và event

| Mức | Ground truth | Prediction | Câu hỏi chính |
|---|---|---|---|
| Clip | Một hoặc nhiều nhãn cho cả file | Nhãn/xác suất cho cả file | Clip có chứa lớp này không? |
| Segment | Nhãn trên frame hoặc đoạn cố định | Nhãn/xác suất theo frame/đoạn | Lớp có mặt ở thời điểm này không? |
| Event | Danh sách instance có lớp, onset, offset | Danh sách event dự đoán | Có tìm đúng từng lần xuất hiện và thời gian không? |

Một mô hình clip classifier không thể được xem là event detector chỉ vì nó nhận ra lớp âm thanh. Muốn đánh giá định vị thời gian, phải có output thời gian và ground truth tương ứng.

## 3. Xây dựng ground truth và annotation

### 3.1. Annotation ở mức clip

Với clip-level labels, cần quy định:

- Một lớp có được gán khi chỉ xuất hiện rất ngắn không?
- Âm thanh ở nền có được tính là lớp xuất hiện không?
- Người gán nhãn có được phép chọn “không chắc chắn” không?
- Các lớp có loại trừ nhau hay có thể cùng tồn tại?
- Clip bị cắt giữa sự kiện được gán nhãn thế nào?

Ví dụ, clip 30 giây có tiếng còi chỉ trong 200 ms. Nếu quy tắc là “bất kỳ lần xuất hiện nghe được nào”, clip phải mang nhãn car_horn. Nếu quy tắc yêu cầu lớp chiếm một tỷ lệ thời gian tối thiểu, nhãn có thể khác. Định nghĩa này phải được chốt trước khi đánh giá.

### 3.2. Annotation segment

Với annotation theo frame/segment, người gán nhãn cần đánh dấu khoảng thời gian hoạt động của từng lớp. Cần thống nhất:

- Mốc thời gian tính từ đầu file hay từ một đoạn crop?
- Thời gian tính theo giây hay sample index?
- Có bao gồm tiếng vang/đuôi âm thanh không?
- Hai sự kiện cùng lớp liền nhau có được gộp không?
- Nhiều lớp chồng lấp được ghi thành các track độc lập hay một nhãn tổng hợp?

Không nên làm tròn thời gian tùy ý trước khi lưu annotation. Hãy giữ độ chính xác phù hợp với sample rate và độ chính xác annotation, sau đó áp dụng tolerance ở bước đánh giá.

### 3.3. Annotation event

Một event annotation thường có tối thiểu:

| Trường | Ý nghĩa |
|---|---|
| `recording_id` | Bản ghi nguồn |
| `event_id` | Định danh instance |
| `class_name` | Lớp âm thanh |
| `onset` | Thời điểm bắt đầu, giây |
| `offset` | Thời điểm kết thúc, giây |
| `annotator_id` | Người gán nhãn, nếu cần |
| `confidence` | Độ tin cậy annotation, nếu có |
| `uncertain` | Cờ vùng không chắc chắn, nếu protocol dùng |

Một bản ghi có thể chứa nhiều event chồng lấp. Không ép các khoảng thời gian thành một nhãn duy nhất nếu âm thanh thực tế là polyphonic.

### 3.4. Chất lượng và độ nhất quán annotation

Trước khi so sánh mô hình, cần kiểm tra:

- Onset nhỏ hơn offset.
- Thời gian nằm trong độ dài file.
- Class name thuộc ontology đã công bố.
- Không có event trùng hoàn toàn do nhập dữ liệu lặp.
- Các annotator dùng quy tắc onset/offset nhất quán.
- Vùng không chắc chắn được xử lý theo protocol, không âm thầm coi là negative.

Với các lớp khó phân định, có thể dùng nhiều annotator, adjudication hoặc vùng tolerance. Độ không chắc chắn của ground truth đặt ra giới hạn cho độ chính xác thời gian mà mô hình có thể đạt.

## 4. Clip-level metrics

### 4.1. Confusion matrix cho phân loại đơn nhãn

Với bài toán phân loại đơn nhãn, mỗi clip có một ground-truth class và một predicted class. Confusion matrix cho biết số mẫu của lớp thật được dự đoán thành từng lớp.

Từ confusion matrix, có thể tính:

\[
\mathrm{Accuracy}
=
\frac{\text{số dự đoán đúng}}{\text{tổng số clip}}.
\]

Accuracy dễ hiểu nhưng có thể gây hiểu lầm khi dữ liệu mất cân bằng. Ví dụ, nếu 95% clip là “traffic”, mô hình luôn dự đoán traffic có accuracy 95% nhưng không phát hiện được các lớp hiếm.

Với từng lớp:

\[
\mathrm{Precision}=\frac{TP}{TP+FP},
\qquad
\mathrm{Recall}=\frac{TP}{TP+FN},
\]

\[
F1=2\cdot\frac{\mathrm{Precision}\cdot\mathrm{Recall}}
{\mathrm{Precision}+\mathrm{Recall}}.
\]

- Precision cao: ít dự đoán dương tính sai.
- Recall cao: ít bỏ sót mẫu dương tính.
- F1 cân bằng precision và recall theo trung bình điều hòa.

### 4.2. Macro, micro và weighted average

Với nhiều lớp, cách tổng hợp metric ảnh hưởng đến cách diễn giải.

- **Macro-F1:** tính F1 riêng cho từng lớp rồi lấy trung bình đều. Lớp hiếm có trọng số ngang lớp phổ biến.
- **Micro-F1:** cộng TP, FP, FN trên tất cả lớp rồi tính F1. Lớp có nhiều mẫu ảnh hưởng lớn hơn.
- **Weighted-F1:** trung bình F1 theo support của từng lớp.

Nên báo cáo macro-F1 và per-class F1 khi lớp hiếm quan trọng; có thể thêm micro/weighted để mô tả hiệu năng tổng thể.

### 4.3. Multi-label clip tagging

Trong multi-label classification, mỗi clip có vector nhãn:

\[
y\in\{0,1\}^{C},
\qquad
\hat p\in[0,1]^C
\]

với \(C\) là số lớp. Mỗi lớp có thể đồng thời hiện diện.

Một threshold \(\tau_c\) biến xác suất thành nhãn dự đoán:

\[
\hat y_c=\mathbb{1}[\hat p_c\ge\tau_c].
\]

Threshold có thể chung cho mọi lớp hoặc được chọn riêng từng lớp trên validation. Không được chọn threshold bằng test set.

Các metric thường dùng:

- **mAP (mean Average Precision):** tính Average Precision cho từng lớp từ score liên tục, sau đó lấy trung bình qua lớp.
- **Macro/micro F1:** đánh giá nhãn nhị phân sau khi chọn threshold.
- **ROC-AUC:** đo khả năng xếp hạng positive cao hơn negative qua nhiều threshold.
- **PR-AUC / Average Precision:** hữu ích khi positive hiếm vì tập trung vào precision-recall.
- **Per-class AP:** cho biết lớp nào khó học hoặc thiếu dữ liệu.

ROC-AUC có thể trông tốt trong dữ liệu rất mất cân bằng dù precision ở vùng threshold vận hành thấp. Vì vậy, với sự kiện âm thanh hiếm, nên xem thêm PR curve, AP và false alarms theo giờ.

### 4.4. AP và mAP

Average Precision tổng hợp precision theo recall khi thay đổi threshold. Một dạng định nghĩa phổ biến:

\[
AP_c=\sum_n (R_n-R_{n-1})P_n
\]

với \(P_n,R_n\) là precision và recall tại các điểm trên đường PR sau khi sắp xếp score giảm dần. Có các cách nội suy AP khác nhau giữa benchmark; cần ghi rõ implementation/protocol.

Mean Average Precision:

\[
mAP=\frac{1}{C}\sum_{c=1}^{C}AP_c.
\]

Nếu một lớp không có positive trong tập đánh giá, AP của lớp đó không xác định theo cách tính thông thường. Cần nêu rõ lớp đó được loại khỏi macro average, gán quy ước riêng hay thiết kế lại split. Không nên âm thầm coi AP bằng 0 hoặc 1.

### 4.5. Chọn threshold

Threshold ảnh hưởng precision/recall và F1. Có thể:

- Dùng threshold cố định theo benchmark.
- Chọn threshold chung trên validation để tối đa hóa một metric đã xác định.
- Chọn threshold riêng theo lớp nếu ứng dụng cho phép và validation có đủ dữ liệu.

Với cảnh báo, chi phí false alarm và missed event có thể khác nhau. Threshold nên được chọn theo yêu cầu vận hành, ví dụ giới hạn số cảnh báo giả mỗi giờ, thay vì tối ưu F1 một cách máy móc.

## 5. Segment-level metrics

### 5.1. Dự đoán theo frame

Một mô hình SED có thể xuất ma trận score:

\[
S\in[0,1]^{T\times C}
\]

với \(T\) frame và \(C\) lớp. Ground truth cũng có thể biểu diễn bằng ma trận nhị phân:

\[
Y\in\{0,1\}^{T\times C}.
\]

Sau khi áp dụng threshold, có thể tính precision, recall và F1 trên các cặp (frame, class). Đây là cách đánh giá theo frame hoặc segment-based.

Nếu frame hop là \(h\) giây, frame \(t\) đại diện một khoảng thời gian theo quy ước của hệ thống. Cần công bố frame length, hop, cách căn giữa frame và quy tắc chuyển event interval thành frame labels.

### 5.2. Segment-based F1

Segment-based F1 thường chia âm thanh thành các segment cố định, sau đó đánh giá lớp nào xuất hiện trong mỗi segment. Cách đánh giá này ít nhạy với sai lệch vài mili giây hơn event-based matching, nhưng kết quả phụ thuộc độ dài segment và quy tắc gán nhãn.

Ví dụ, một tiếng gõ kéo dài 100 ms có thể chiếm một phần nhỏ của segment 1 giây. Nếu segment label được đặt theo “có bất kỳ overlap”, segment đó là positive; nếu dùng tỷ lệ overlap tối thiểu, kết quả có thể khác.

Cần ghi:

- Segment length.
- Segment hop.
- Quy tắc positive (any overlap, center point hoặc overlap ratio).
- Cách xử lý vùng không được gán nhãn.
- Macro/micro aggregation.

### 5.3. Frame-based F1

Frame-based F1 so sánh nhãn từng frame sau khi đưa ground truth và prediction về cùng lưới thời gian. Nó có thể hữu ích cho đánh giá SED, nhưng cần cẩn trọng:

- Frame dài làm mất chi tiết sự kiện ngắn.
- Frame quá ngắn khiến annotation boundary noise ảnh hưởng mạnh.
- Sai lệch nhỏ ở onset/offset có thể tạo nhiều frame FP/FN.
- Overlap nhiều lớp phải được đánh giá độc lập theo lớp.

Không nên so sánh frame-F1 của hai hệ thống có frame hop hoặc quy tắc rasterization khác nhau mà không chuẩn hóa protocol.

### 5.4. Frame metrics không đo trực tiếp số event

Nếu mô hình dự đoán một event thật thành hai đoạn liền nhau do ngắt score, frame-level F1 có thể vẫn cao vì hầu hết frame đúng. Nhưng event-level metric có thể tính một false negative và hai false positives tùy matching protocol.

Ngược lại, một event dài được dự đoán thành một đoạn hơi lệch thời gian có thể có frame-F1 khá tốt nhưng event matching thất bại nếu collar quá chặt. Vì vậy, nên dùng segment-based và event-based metrics bổ sung cho nhau.

## 6. Event-level metrics và temporal matching

### 6.1. Temporal intersection over union

Với ground truth interval \(g=[g_s,g_e]\) và predicted interval \(p=[p_s,p_e]\), temporal intersection là độ dài phần giao:

\[
I=\max(0,\min(g_e,p_e)-\max(g_s,p_s)).
\]

Union là độ dài hợp của hai khoảng:

\[
U=(g_e-g_s)+(p_e-p_s)-I.
\]

Temporal IoU:

\[
\boxed{tIoU(g,p)=\frac{I}{U}}
\]

nếu \(U>0\).

tIoU bằng 1 khi hai khoảng trùng nhau; bằng 0 khi không giao nhau. Một predicted event được xem là match với ground truth nếu cùng lớp và tIoU đạt ngưỡng đã định, ví dụ 0.5. Ngưỡng cụ thể phải theo benchmark hoặc yêu cầu ứng dụng.

### 6.2. Ghép một-một

Không thể cho một dự đoán match nhiều ground-truth events cùng lúc. Mỗi event thật và mỗi event dự đoán chỉ được ghép tối đa một lần.

Quy trình tổng quát:

1. Chia events theo recording và class.
2. Tính ma trận tIoU giữa predicted intervals và ground-truth intervals.
3. Tìm phép ghép một-một có tổng chất lượng overlap cao.
4. Chỉ chấp nhận các cặp đạt ngưỡng tIoU.
5. Dự đoán chưa ghép là FP; ground truth chưa ghép là FN.

Có thể dùng thuật toán assignment tối ưu như Hungarian algorithm để tránh kết quả phụ thuộc thứ tự duyệt. Một số benchmark có matching rule riêng; phải dùng đúng rule benchmark khi báo cáo kết quả chính thức.

### 6.3. Event precision, recall và F1

Sau matching:

\[
TP=\text{số cặp event được ghép},
\]

\[
FP=\text{số predicted events không được ghép},
\]

\[
FN=\text{số ground-truth events không được ghép}.
\]

Từ đó:

\[
P_{\mathrm{event}}=\frac{TP}{TP+FP},
\qquad
R_{\mathrm{event}}=\frac{TP}{TP+FN},
\]

\[
F1_{\mathrm{event}}=
2\frac{P_{\mathrm{event}}R_{\mathrm{event}}}
{P_{\mathrm{event}}+R_{\mathrm{event}}}.
\]

Cần định nghĩa cách xử lý trường hợp mẫu số bằng 0, lớp không có event thật hoặc recording không có event. Nhiều thư viện dùng quy ước zero_division; hãy ghi rõ.

### 6.4. Onset/offset collar

Một số giao thức event-based không dùng tIoU mà dùng tolerance (collar) cho onset và offset. Ví dụ, predicted event có thể được ghép nếu:

\[
|p_s-g_s|\le\delta_{\mathrm{on}}
\]

và:

\[
|p_e-g_e|\le\delta_{\mathrm{off}}.
\]

Một số benchmark đặt collar cố định; số khác cho phép offset tolerance phụ thuộc độ dài event. Không có một cặp collar phổ quát cho mọi dataset. Hãy báo cáo rõ tolerance, quy tắc matching và cách xử lý event rất ngắn.

Collar phù hợp khi mục tiêu là đánh giá độ chính xác của ranh giới bắt đầu/kết thúc. tIoU phù hợp khi muốn đánh giá mức độ chồng lấp tổng thể của hai interval. Hai protocol có thể xếp hạng mô hình khác nhau.

### 6.5. PSDS và metric phát hiện sự kiện âm thanh

Trong sound event detection đa âm (*polyphonic SED*), nhiều lớp có thể xuất hiện đồng thời. PSDS (Polyphonic Sound Detection Score) là một metric được thiết kế cho đánh giá phát hiện sự kiện đa âm, xét hành vi phát hiện và false positives theo các operating points cùng các tham số protocol.

PSDS không đơn giản là F1 tại một threshold. Việc tính cần cấu hình chi tiết về detection tolerance, cross-trigger, class-wise behavior và operating range theo định nghĩa benchmark. Khi sử dụng, nên dùng implementation tham chiếu của benchmark, công bố phiên bản và toàn bộ tham số thay vì tự viết một phép xấp xỉ rồi gọi là PSDS.

## 7. Tổng hợp dự đoán từ clip và sliding windows

### 7.1. Vì sao cần tổng hợp?

Mô hình âm thanh thường nhận đầu vào có độ dài cố định. Một recording dài được chia thành nhiều cửa sổ (windows/chunks). Mỗi cửa sổ có thể tạo score clip-level hoặc score theo frame.

~~~text
Recording: 0 -------------------------------------- 30 s

Window 1:  [0 -------- 5]
Window 2:       [3 -------- 8]
Window 3:            [6 -------- 11]
Window 4:                 [9 -------- 14]
...
~~~

Các cửa sổ có thể overlap để giảm nguy cơ sự kiện bị cắt ở biên. Tuy nhiên, cùng một sự kiện có thể xuất hiện trong nhiều cửa sổ; nếu cộng số dự đoán trực tiếp, hệ thống có thể đếm trùng.

### 7.2. Tổng hợp clip score

Nếu mỗi window tạo một score cho mỗi lớp, có thể tổng hợp thành clip score bằng:

- **Max pooling:** lớp có score cao nhất trong bất kỳ window nào quyết định clip score.
- **Mean pooling:** trung bình score qua các window.
- **Top-k mean:** trung bình k score lớn nhất.
- **Log-sum-exp pooling:** phép tổng hợp mềm, điều chỉnh bằng temperature.

Các cách tổng hợp phản ánh giả định khác nhau:

- Max pooling phù hợp khi một sự kiện ngắn cũng đủ làm clip positive, nhưng dễ nhạy với false positive đơn lẻ.
- Mean pooling phù hợp khi lớp xuất hiện kéo dài hoặc lặp lại, nhưng có thể làm loãng sự kiện ngắn.
- Top-k pooling là trung gian, nhưng k cần được chọn theo độ dài/đặc điểm dữ liệu.
- Log-sum-exp pooling cân bằng giữa max và mean tùy temperature.

Chọn pooling trên validation, không chọn dựa trên test.

### 7.3. Chuyển local time về global time

Nếu một window bắt đầu tại thời điểm \(t_0\), event dự đoán trong window có local interval \([s,e]\), thì thời gian toàn recording là:

\[
[s_{\mathrm{global}},e_{\mathrm{global}}]
=
[t_0+s,t_0+e].
\]

Nếu window được resample hoặc feature frame có padding, phải tính đúng mapping từ frame index về giây dựa trên sample rate, hop length và offset của crop.

### 7.4. Gộp các dự đoán overlap

Một event nằm ở vùng overlap có thể được phát hiện từ nhiều window. Một số cách xử lý:

- Ghép interval cùng lớp nếu overlap vượt ngưỡng hoặc khoảng cách giữa chúng nhỏ hơn một tolerance.
- Áp dụng non-maximum suppression (NMS) theo temporal IoU và score.
- Trung bình frame scores trên lưới thời gian chung rồi mới threshold.
- Dùng stitching rule để loại dự đoán ở vùng biên không đáng tin cậy của mỗi window.

Không có một cách gộp tốt cho mọi lớp. Tiếng gõ ngắn, tiếng còi kéo dài và tiếng mưa nền có cấu trúc thời gian khác nhau. Hãy đánh giá tác động của merge gap, NMS threshold và window overlap trên validation.

## 8. Từ frame scores sang event intervals

### 8.1. Thresholding

Với lớp \(c\), mô hình tạo score theo thời gian \(s_t^c\). Áp dụng threshold \(\tau_c\):

\[
a_t^c=\mathbb{1}[s_t^c\ge\tau_c].
\]

Các frame positive liên tiếp có thể được gom thành một interval. Tuy nhiên, score có thể dao động quanh threshold khiến một sự kiện bị chia thành nhiều đoạn.

### 8.2. Smoothing và hysteresis

Các kỹ thuật hậu xử lý thường gặp:

- Moving average hoặc median filter để làm mượt score.
- Hysteresis threshold: dùng threshold cao để bắt đầu event và threshold thấp hơn để duy trì event.
- Minimum event duration để loại các activation rất ngắn.
- Maximum gap/merge gap để nối các đoạn gần nhau.
- Per-class threshold vì từng lớp có phân phối score khác nhau.

Hậu xử lý làm thay đổi TP/FP/FN. Vì vậy, phải xem nó là một phần của hệ thống và chọn tham số trên validation. Không được chỉnh merge gap hoặc threshold sau khi xem kết quả test.

### 8.3. Quy đổi frame index sang giây

Giả sử feature frame có hop length \(H\) samples và sample rate \(f_s\). Thời gian giữa hai frame:

\[
\Delta t=\frac{H}{f_s}.
\]

Nếu frame index bắt đầu từ 0 và mỗi frame đại diện thời điểm bắt đầu theo quy ước đơn giản, onset có thể được tính:

\[
t_{\mathrm{on}}=i\frac{H}{f_s}.
\]

Offset thường dựa vào frame sau cùng hoặc ranh giới cuối của frame. Cách quy đổi chính xác còn phụ thuộc center padding, window length và feature extractor. Phải dùng cùng quy ước trong training, inference và evaluation.

## 9. Cài đặt metric clip-level bằng Python

### 9.1. Phân loại đơn nhãn

~~~python
import numpy as np
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)

y_true = np.array([0, 1, 1, 2, 0, 2])
y_pred = np.array([0, 1, 0, 2, 0, 1])

print("accuracy:", accuracy_score(y_true, y_pred))
print("macro F1:", f1_score(y_true, y_pred, average="macro"))
print("weighted F1:", f1_score(y_true, y_pred, average="weighted"))
print(confusion_matrix(y_true, y_pred))
print(classification_report(y_true, y_pred, zero_division=0))
~~~

Cần truyền `labels` cố định nếu muốn confusion matrix luôn có đủ các lớp, kể cả lớp không xuất hiện trong một split. `classification_report` cung cấp precision/recall/F1 theo lớp; hãy xem per-class metrics thay vì chỉ đọc accuracy.

### 9.2. Multi-label clip tagging

~~~python
import numpy as np
from sklearn.metrics import (
    average_precision_score,
    f1_score,
)

# Shape: (number_of_clips, number_of_classes)
y_true = np.array([
    [1, 0, 1],
    [0, 1, 0],
    [1, 1, 0],
    [0, 0, 1],
])

y_score = np.array([
    [0.90, 0.20, 0.75],
    [0.15, 0.80, 0.10],
    [0.65, 0.55, 0.25],
    [0.20, 0.30, 0.85],
])

threshold = 0.5
y_pred = (y_score >= threshold).astype(int)

macro_f1 = f1_score(
    y_true, y_pred, average="macro", zero_division=0
)
micro_f1 = f1_score(
    y_true, y_pred, average="micro", zero_division=0
)
per_class_ap = average_precision_score(
    y_true, y_score, average=None
)

print("macro F1:", macro_f1)
print("micro F1:", micro_f1)
print("per-class AP:", per_class_ap)
print("mAP:", np.nanmean(per_class_ap))
~~~

Đây là ví dụ nhỏ minh họa shape và phép tính. Trong dataset thật, một lớp có thể không có positive hoặc không có negative trong split; ROC-AUC/AP khi đó có thể không xác định. Cần kiểm tra support từng lớp và báo cáo cách xử lý lớp không đủ dữ liệu.

## 10. Cài đặt temporal IoU và event matching

### 10.1. Temporal IoU

~~~python
def temporal_iou(a, b):
    """
    a, b: (start_seconds, end_seconds)
    """
    a_start, a_end = a
    b_start, b_end = b

    if a_end <= a_start or b_end <= b_start:
        return 0.0

    intersection = max(
        0.0,
        min(a_end, b_end) - max(a_start, b_start),
    )
    union = (a_end - a_start) + (b_end - b_start) - intersection

    return intersection / union if union > 0 else 0.0


print(temporal_iou((1.0, 3.0), (2.0, 4.0)))  # 1/3
~~~

Ví dụ hai khoảng [1,3] và [2,4] giao nhau 1 giây, hợp dài 3 giây nên tIoU bằng 1/3.

### 10.2. Ghép event theo lớp bằng Hungarian assignment

Đoạn mã sau minh họa ghép một-một theo tổng tIoU lớn nhất trong từng lớp. Nó cần SciPy. Các cặp có tIoU dưới ngưỡng bị loại sau assignment; protocol benchmark cụ thể có thể yêu cầu một quy tắc khác.

~~~python
import numpy as np
from scipy.optimize import linear_sum_assignment


def match_events_iou(
    ground_truth,
    predictions,
    iou_threshold=0.5,
):
    """
    Gọi hàm riêng cho từng recording. Mỗi event là dict:
      {"class": str, "start": float, "end": float}

    Trả về TP, FP, FN và các cặp đã match.
    Matching một-một, tách riêng theo lớp.
    """
    classes = {
        event["class"]
        for event in ground_truth + predictions
    }

    matches = []

    for class_name in classes:
        gt = [e for e in ground_truth if e["class"] == class_name]
        pred = [e for e in predictions if e["class"] == class_name]

        if not gt or not pred:
            continue

        iou_matrix = np.zeros((len(gt), len(pred)), dtype=float)

        for i, g in enumerate(gt):
            for j, p in enumerate(pred):
                iou_matrix[i, j] = temporal_iou(
                    (g["start"], g["end"]),
                    (p["start"], p["end"]),
                )

        # Chỉ cho phép các cạnh đạt ngưỡng tham gia matching.
        # Hungarian tối thiểu hóa cost nên cạnh hợp lệ dùng cost âm.
        cost = np.where(
            iou_matrix >= iou_threshold,
            -iou_matrix,
            1e6,
        )
        row_ind, col_ind = linear_sum_assignment(cost)

        for i, j in zip(row_ind, col_ind):
            score = iou_matrix[i, j]
            if score >= iou_threshold:
                matches.append((gt[i], pred[j], score))

    tp = len(matches)
    fp = len(predictions) - tp
    fn = len(ground_truth) - tp

    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "matches": matches,
    }


def event_precision_recall_f1(result):
    tp, fp, fn = result["tp"], result["fp"], result["fn"]

    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall else 0.0
    )

    return precision, recall, f1
~~~

Đây là implementation minh họa. Với benchmark chính thức, hãy dùng evaluator tham chiếu vì có thể khác ở cách xử lý event trùng, vùng không chắc chắn, class-wise averaging, collar hoặc assignment. Không được gọi kết quả từ code minh họa là PSDS hay metric benchmark nếu chưa thực hiện đúng protocol.

## 11. Thiết kế split và tránh rò rỉ dữ liệu âm thanh

### 11.1. Vì sao random clip split có thể sai?

Một recording dài thường được chia thành nhiều crop hoặc sliding windows. Nếu các crop từ cùng recording xuất hiện ở cả train và test, mô hình có thể học:

- Nhiễu nền đặc trưng của recording.
- Microphone và thiết bị ghi.
- Phòng, địa điểm hoặc môi trường.
- Người nói hoặc nguồn âm thanh.
- Đặc điểm codec, gain và preprocessing.

Khi đó, metric test không phản ánh khả năng tổng quát hóa sang recording hoặc môi trường mới.

### 11.2. Group split theo nguồn độc lập

Tùy mục tiêu sử dụng, có thể split theo:

- Recording ID: mọi crop từ một file nằm cùng split.
- Session hoặc recording session.
- Speaker/source ID.
- Device hoặc microphone.
- Site/location.
- Ngày ghi hoặc chiến dịch thu thập.

Không phải lúc nào cũng cần group theo tất cả thuộc tính. Hãy chọn nhóm phản ánh điều kiện triển khai. Ví dụ, nếu hệ thống sẽ chạy trên microphone mới, cần kiểm tra generalization theo thiết bị.

### 11.3. Sliding windows không phải sample độc lập

Nếu một clip 60 giây được cắt thành 12 window 5 giây, 12 window đó không phải 12 bản ghi độc lập. Cần gán split ở recording level trước khi cắt window, hoặc bảo đảm toàn bộ window cùng nguồn nằm trong một split.

Khi tổng hợp clip score, mỗi recording chỉ nên đóng góp theo protocol đã định; không để recording có nhiều window được tính như nhiều clip độc lập trong metric clip-level.

### 11.4. Validation và test có vai trò khác nhau

Dùng validation để:

- Chọn threshold.
- Chọn pooling.
- Chọn smoothing, minimum duration và merge gap.
- Chọn tIoU threshold nếu protocol cho phép tuning.
- Chọn checkpoint và hyperparameter.

Giữ test cho đánh giá cuối cùng sau khi pipeline đã được khóa. Nếu liên tục điều chỉnh hệ thống theo test score, test dần trở thành validation và metric không còn là ước lượng độc lập.

## 12. Báo cáo kết quả và phân tích lỗi

### 12.1. Báo cáo theo lớp

Không chỉ đưa một con số tổng. Nên có bảng per-class:

| Class | Support | Precision | Recall | F1 / AP | Event count |
|---|---:|---:|---:|---:|---:|
| car_horn | ... | ... | ... | ... | ... |
| dog_bark | ... | ... | ... | ... | ... |
| speech | ... | ... | ... | ... | ... |

Support có thể là số clip positive, số segment positive hoặc số ground-truth events. Phải ghi rõ đơn vị support.

### 12.2. Báo cáo theo mức thời gian

Một báo cáo tốt nên tách:

- Clip-level: macro-F1, mAP, per-class AP, confusion matrix.
- Segment-level: frame/segment F1, segment duration/hop, class aggregation.
- Event-level: event precision/recall/F1, tIoU threshold hoặc onset/offset collar, matching protocol.
- Vận hành: false alarms per hour, latency và throughput nếu ứng dụng yêu cầu.

Không nên gộp các metric này vào một “accuracy” duy nhất vì chúng đo các khía cạnh khác nhau.

### 12.3. False alarms per hour

Với hệ thống cảnh báo, số false event trên mỗi giờ âm thanh có thể dễ diễn giải hơn precision tổng thể:

\[
FA/h=\frac{\text{số false positive events}}
{\text{tổng số giờ âm thanh được đánh giá}}.
\]

Cần xác định một false alarm là một event sau hậu xử lý hay một frame/segment positive. Nếu đếm từng frame positive, một cảnh báo kéo dài có thể bị tính hàng trăm lần. Thường nên đếm event sau khi merge theo cùng quy tắc triển khai.

### 12.4. Phân tích lỗi theo bối cảnh

Nên xem các nhóm lỗi:

- Event ngắn và âm lượng nhỏ.
- Nhiều nguồn âm chồng lấp.
- Tiếng nền liên tục.
- Âm thanh giống nhau giữa các lớp.
- Event gần biên clip/window.
- Recording chất lượng thấp hoặc bị clipping.
- Khác biệt thiết bị, môi trường và khoảng cách microphone.

Một số lỗi là lỗi phân loại, số khác là lỗi định vị, tách/gộp event hoặc domain shift. Chẩn đoán đúng loại lỗi giúp chọn hướng cải thiện phù hợp.

## 13. Chọn metric theo mục tiêu ứng dụng

| Mục tiêu | Metric nên xem | Lý do |
|---|---|---|
| Gắn tag cho thư viện clip | mAP, macro-F1, per-class AP | Đo khả năng tìm lớp trên toàn clip |
| Phân loại một cảnh âm thanh | Accuracy, macro-F1, confusion matrix | Mỗi clip có một nhãn chính |
| Phát hiện âm thanh theo thời gian | Segment/frame F1 và event F1 | Đo cả vùng hoạt động và instance |
| Định vị onset/offset chính xác | Event F1 với collar hoặc tIoU | Đo sai lệch ranh giới thời gian |
| SED đa âm | PSDS hoặc evaluator chuẩn của benchmark | Xét nhiều lớp đồng thời và operating points |
| Cảnh báo an toàn | Recall, precision, FA/h, latency | Cân bằng bỏ sót và cảnh báo giả |
| Đếm số lần xuất hiện | Event precision/recall, count error | Phân biệt phát hiện và đếm instance |
| Tìm kiếm âm thanh | mAP/Recall@K theo query | Đo khả năng xếp hạng clip phù hợp |

Không có metric tốt nhất độc lập với yêu cầu. Hãy xác định chi phí false positive, false negative, độ chính xác thời gian và độ trễ chấp nhận được trước khi chọn metric chính.

## 14. Các lỗi thường gặp

**Dùng accuracy clip để tuyên bố mô hình định vị sự kiện tốt.** Clip accuracy không đo onset, offset hay số lần xuất hiện.

**Coi mỗi sliding window là một clip độc lập.** Các window từ cùng recording tương quan mạnh và có thể gây rò rỉ giữa split.

**Dùng threshold 0,5 cho mọi lớp mà không kiểm tra.** Xác suất có thể chưa calibration và lớp có phân phối khác nhau. Chọn threshold trên validation theo mục tiêu.

**Tính mAP từ nhãn nhị phân đã threshold.** AP cần score liên tục để xếp hạng; thresholding trước làm mất thông tin thứ hạng.

**Dùng micro-F1 duy nhất khi lớp mất cân bằng.** Lớp phổ biến có thể che khuất hiệu năng lớp hiếm. Báo macro và per-class metrics.

**So sánh event F1 mà không nêu matching rule.** tIoU, onset/offset collar và one-to-one assignment có thể tạo kết quả khác nhau.

**Cho một prediction match nhiều ground-truth events.** Event matching cần ràng buộc một-một theo protocol; nếu không TP bị đếm quá mức.

**Gộp event quá mạnh.** Merge gap lớn có thể nhập nhiều instance riêng thành một event, làm giảm FP nhưng tăng FN hoặc count error.

**Không xử lý overlap của cửa sổ.** Cùng một sự kiện có thể bị đếm nhiều lần sau stitching.

**Quên quy đổi local time sang global time.** Event có thể bị dịch sai vị trí nếu bỏ qua offset crop hoặc sample-rate conversion.

**Thay frame hop nhưng vẫn so metric cũ.** Frame-based scores phụ thuộc độ phân giải thời gian và quy tắc rasterization.

**Tuning hậu xử lý trên test.** Threshold, smoothing và merge gap phải được chọn trên validation.

**Bỏ qua vùng uncertain hoặc annotation boundary noise.** Mô hình có thể bị phạt vì khác biệt nhỏ không đáng tin cậy trong ground truth; hãy theo đúng protocol uncertainty/collar.

**Báo cáo F1 mà không có support.** Không biết số clip, segment hoặc event thì khó đánh giá độ tin cậy của metric.

## 15. Bài tập thực hành

### Bài 1. Chọn mức đánh giá

Một clip 15 giây có tiếng mưa liên tục, hai tiếng còi ngắn và một lần chó sủa. Hãy mô tả ground truth ở ba mức clip, segment và event. Nêu câu hỏi mà mỗi mức có thể trả lời.

### Bài 2. Tính clip-level F1

Một lớp dog_bark có TP=40, FP=10, FN=20.

1. Tính precision.
2. Tính recall.
3. Tính F1.
4. Nếu chỉ báo accuracy, cần thêm thông tin nào để đánh giá đầy đủ?

### Bài 3. Tính temporal IoU

Ground-truth event là [2.0 s, 4.0 s], prediction là [3.0 s, 5.0 s].

1. Tính intersection.
2. Tính union.
3. Tính tIoU.
4. Nếu ngưỡng match là 0.5, hai event có được ghép không?

### Bài 4. Phân tích matching một-một

Một recording có hai ground-truth event cùng lớp: [1,2] và [2.2,3.0]. Mô hình tạo một prediction [1,3].

Giải thích vì sao không được tính prediction đó là hai TP. Nếu ngưỡng tIoU chỉ cho phép ghép với event đầu tiên, hãy xác định TP, FP và FN.

### Bài 5. Chọn pooling cho clip score

Một recording dài 60 giây chỉ có tiếng còi trong 0,4 giây. Mô hình chạy trên các window 5 giây có overlap. So sánh max pooling, mean pooling và top-k pooling. Đề xuất cách chọn pooling và threshold.

### Bài 6. Thiết kế split tránh leakage

Một dataset có 100 recording, mỗi recording được cắt thành 20 window. Hãy đề xuất cách chia train/validation/test để không có window từ cùng recording nằm ở nhiều split. Nếu mục tiêu là generalization sang microphone mới, cần điều chỉnh split thế nào?

### Gợi ý tự đối chiếu

**Bài 1.**

- Clip-level: nhãn gồm rain, car_horn và dog_bark.
- Segment-level: ma trận nhãn theo frame/đoạn, đánh dấu rain liên tục và các khoảng có còi/chó sủa.
- Event-level: một interval rain theo quy ước annotation, hai instance car_horn riêng và một instance dog_bark với onset/offset.
- Clip-level trả lời “có lớp nào”; segment-level trả lời “lớp có mặt ở đoạn nào”; event-level trả lời “từng lần xuất hiện bắt đầu/kết thúc khi nào”.

**Bài 2.**

\[
P=\frac{40}{40+10}=0.8
\]

\[
R=\frac{40}{40+20}\approx0.667
\]

\[
F1=\frac{2\times0.8\times0.667}{0.8+0.667}\approx0.727.
\]

Cần biết số negative, support từng lớp, class distribution và metric theo lớp để diễn giải accuracy.

**Bài 3.**

Intersection là [3,4], dài 1 giây. Union là [2,5], dài 3 giây. tIoU = 1/3 ≈ 0,333. Với ngưỡng 0,5, hai event không match.

**Bài 4.**

Một prediction chỉ có thể ghép với tối đa một ground-truth event. Nếu chỉ đạt ngưỡng với event đầu tiên, có TP=1, FP=0, FN=1. Prediction không được tái sử dụng để tính TP thứ hai.

**Bài 5.**

Max pooling giữ được score cao của window chứa tiếng còi ngắn nhưng nhạy với false positive. Mean pooling có thể làm loãng score vì phần lớn recording không có còi. Top-k pooling có thể giữ một số window score cao mà ít nhạy hơn max đơn lẻ. Chọn k, pooling và threshold trên validation, đánh giá cả AP/F1 và false alarms per hour.

**Bài 6.**

Chia 100 recording thành các nhóm train/validation/test trước, sau đó cắt window riêng trong từng nhóm; mọi window của recording thuộc cùng split. Nếu đánh giá trên microphone mới, group theo device và giữ thiết bị test hoàn toàn ngoài train/validation; cần đủ thiết bị để split có ý nghĩa.

## 16. Checklist đánh giá âm thanh

- **Xác định đơn vị:** clip, segment/frame hay event instance.
- **Chốt ontology:** tên lớp, quan hệ giữa lớp và khả năng overlap.
- **Chuẩn hóa annotation:** time base, onset/offset, uncertainty và quy tắc gán nhãn.
- **Chọn metric:** clip AP/F1, frame/segment F1, event F1, tIoU/collar hoặc PSDS theo mục tiêu.
- **Báo support:** số recording, clip, segment và event theo lớp.
- **Chốt split:** group theo recording/session/source/device khi phù hợp.
- **Tổng hợp window:** ghi window length, hop, pooling và stitching.
- **Chọn threshold:** chỉ tuning trên validation.
- **Hậu xử lý:** ghi smoothing, hysteresis, minimum duration, merge gap và NMS.
- **Đồng bộ thời gian:** kiểm tra sample rate, hop length, crop offset và local/global time.
- **Đánh giá overlap:** không ép các lớp đồng thời thành một nhãn duy nhất.
- **Phân tích lỗi:** event ngắn, nền ồn, lớp giống nhau, biên crop và domain shift.
- **Đo vận hành:** false alarms/hour, latency và throughput nếu cần.
- **Tái lập:** lưu evaluator version, metric config, threshold và checkpoint.

**Ghi nhớ:** Clip-level đánh giá mô hình có nhận ra lớp trong toàn bộ bản ghi hay không; segment-level đánh giá lớp xuất hiện ở những khung thời gian nào; event-level đánh giá từng instance cùng onset và offset. Clip AP/F1, frame/segment F1 và event F1 đo các khía cạnh khác nhau. Với event detection, phải quy định temporal matching một-một, tIoU hoặc onset/offset collar; với sliding windows, cần tổng hợp và gộp overlap đúng cách. Split theo recording hoặc nguồn độc lập, tuning threshold trên validation và báo cáo đầy đủ protocol là điều kiện để kết quả phản ánh khả năng triển khai thực tế.

