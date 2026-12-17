# Non-maximum suppression, confidence threshold và hậu xử lý

> **Học phần:** AI_DEEP_LEARNING  
> **Chương:** Phát hiện và phân đoạn  
> **Phạm vi:** Thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; bài học này tập trung vào phát hiện đối tượng và phân đoạn ảnh.

Một bộ phát hiện đối tượng thường tạo ra nhiều hộp giới hạn (*bounding boxes*) cùng điểm số cho một ảnh. Nhiều hộp có thể cùng bao quanh một vật thể, hoặc nhiều hộp gần nhau có thể mô tả các vật thể khác nhau. Nếu trả tất cả dự đoán thô, kết quả sẽ có nhiều phát hiện trùng lặp. **Non-maximum suppression (NMS)** là thuật toán hậu xử lý thường dùng để chọn các hộp có điểm số cao và loại bớt những hộp chồng lấn quá mức.

NMS thường được dùng cùng **confidence threshold** để loại ứng viên có điểm tin cậy thấp. Hai ngưỡng này kiểm soát hai việc khác nhau:

- Confidence threshold quyết định ứng viên nào đủ điểm để được xem xét.
- NMS IoU threshold quyết định hai hộp chồng lấn đến mức nào thì hộp có điểm thấp hơn bị loại.

Chọn sai ngưỡng có thể làm mất vật thể nhỏ/hiếm, bỏ sót các vật thể đứng gần nhau hoặc giữ quá nhiều hộp trùng. Với segmentation, hậu xử lý còn phụ thuộc loại bài toán: instance segmentation có thể cần NMS trên hộp hoặc mask; semantic segmentation thường chọn lớp theo từng pixel và không dùng box NMS.

Sau bài này, người học có thể giải thích NMS greedy, tính IoU, phân biệt class-aware và class-agnostic NMS, xây dựng pipeline hậu xử lý bằng PyTorch, điều chỉnh confidence/NMS threshold trên validation và hiểu khi nào cần Soft-NMS hoặc phương pháp khác.

## 1. Đầu ra thô của mô hình phát hiện đối tượng

### 1.1. Một dự đoán gồm những gì?

Một detector thường tạo các ứng viên có:

| Thành phần | Ý nghĩa |
|---|---|
| Bounding box | Vị trí đối tượng, thường biểu diễn bằng \((x_1,y_1,x_2,y_2)\) |
| Confidence / score | Mức độ mô hình tin ứng viên là một phát hiện thuộc lớp |
| Class label | Lớp được dự đoán, ví dụ người, xe, chó |
| Mask (nếu có) | Mặt nạ pixel của instance trong mô hình instance segmentation |
| Keypoints (nếu có) | Các điểm mốc như mắt, vai, khuỷu tay |

Đầu ra thực tế phụ thuộc kiến trúc. Detector anchor-based có thể dự đoán offset hộp và class score cho nhiều anchor; anchor-free dự đoán điểm/tâm và kích thước; two-stage detector tạo proposal trước rồi phân loại/tinh chỉnh. Sau decode, các kiến trúc thường đưa về một tập ứng viên tương tự để hậu xử lý.

### 1.2. Từ logits đến confidence score

Mô hình có thể xuất logits \(z\), chưa phải xác suất. Tùy thiết kế:

- Với sigmoid cho từng lớp: \(p_k=\sigma(z_k)\).
- Với softmax cho phân loại loại trừ lẫn nhau: \(p_k=\frac{e^{z_k}}{\sum_j e^{z_j}}\).
- Một số detector dự đoán objectness \(p_{\mathrm{obj}}\) và class probability riêng; score cho lớp \(k\) có thể là \(p_{\mathrm{obj}}p_k\).
- Faster R-CNN thường có score phân lớp cho mỗi proposal; quy ước score cụ thể phụ thuộc implementation.

Không được mặc định mọi detector đều dùng cùng công thức score. Hãy đọc hợp đồng đầu ra của model và thư viện. NMS cần score để xếp hạng ứng viên; confidence threshold cũng phải áp trên đúng loại score đó.

### 1.3. Một hộp có thể tạo nhiều ứng viên lớp

Trong multi-label detection, một hộp có thể có score cao cho nhiều lớp. Pipeline có thể tạo một ứng viên riêng cho mỗi cặp (hộp, lớp). Class-aware NMS sẽ xử lý các ứng viên theo từng lớp; class-agnostic NMS có thể loại hộp của lớp này vì hộp lớp khác chồng lấn cao.

Với detector chỉ cho một nhãn duy nhất mỗi hộp, thường chọn lớp có score cao nhất trước khi NMS. Hai cách tạo ứng viên khác nhau có thể tạo kết quả khác dù dùng cùng IoU threshold.

## 2. Bounding box và Intersection over Union (IoU)

### 2.1. Biểu diễn tọa độ

Một định dạng phổ biến là:

\[
b=(x_1,y_1,x_2,y_2),
\]

trong đó \((x_1,y_1)\) là góc trên trái và \((x_2,y_2)\) là góc dưới phải. Diện tích:

\[
A(b)=\max(0,x_2-x_1)\max(0,y_2-y_1).
\]

Một số thư viện dùng \((x_c,y_c,w,h)\), hoặc tọa độ chuẩn hóa trong khoảng 0–1. Trước khi tính IoU/NMS, phải chuyển về đúng định dạng mà hàm yêu cầu. Trộn xywh với xyxy là lỗi phổ biến: chương trình vẫn có thể chạy nhưng kết quả loại hộp sai.

### 2.2. Công thức IoU

Với hai hộp \(A\) và \(B\):

\[
\mathrm{IoU}(A,B)
=\frac{|A\cap B|}{|A\cup B|}
=\frac{|A\cap B|}{|A|+|B|-|A\cap B|}.
\]

IoU nằm trong \([0,1]\):

- 0: không giao nhau.
- Gần 0: chồng lấn ít.
- Gần 1: hai hộp gần như trùng nhau.
- 1: hai hộp giống hệt nhau.

IoU đo mức chồng lấn hình học, không trực tiếp đo độ đúng của nhãn lớp hay chất lượng mask.

### 2.3. Tính IoU từng bước

Cho hai hộp:

- \(A=(10,10,50,50)\).
- \(B=(15,15,55,55)\).

Diện tích mỗi hộp là \(40\times40=1600\). Phần giao có chiều rộng và cao đều là 35 nên diện tích giao là \(35\times35=1225\). Diện tích hợp:

\[
|A\cup B|=1600+1600-1225=1975.
\]

Vì vậy:

\[
\mathrm{IoU}(A,B)=\frac{1225}{1975}\approx0{,}6203.
\]

Nếu NMS threshold là 0,5, hai hộp chồng lấn vượt ngưỡng; nếu threshold là 0,7, chúng không bị loại chỉ vì cặp IoU này.

## 3. Confidence threshold: lọc ứng viên theo điểm số

### 3.1. Cách hoạt động

Giả sử mỗi ứng viên có score \(s_i\). Với confidence threshold \(t_c\), giữ các ứng viên:

\[
\mathcal B_c=\{b_i\mid s_i\ge t_c\}.
\]

Ví dụ:

| Ứng viên | Score | Threshold 0,25 | Threshold 0,60 |
|---|---:|---|---|
| A | 0,94 | Giữ | Giữ |
| B | 0,72 | Giữ | Giữ |
| C | 0,48 | Giữ | Loại |
| D | 0,18 | Loại | Loại |

Threshold cao giảm số ứng viên và có thể giảm false positives, nhưng cũng có thể loại true positives có score thấp. Threshold thấp giữ nhiều ứng viên hơn để NMS và bước đánh giá tiếp tục xử lý.

### 3.2. Confidence không đồng nghĩa xác suất đúng đã được calibration

Một score 0,8 không nhất thiết có nghĩa xác suất đúng là 80%. Score có thể chỉ hữu ích để xếp hạng và bị lệch calibration. Điều này đặc biệt quan trọng khi dùng một confidence threshold cố định giữa các lớp, camera hoặc domain khác nhau.

Nếu score calibration kém:

- Có thể chọn threshold trên validation theo mục tiêu precision/recall.
- Có thể đánh giá reliability theo lớp hoặc phân khúc.
- Có thể cân nhắc calibration method nếu bài toán cần xác suất đáng tin cậy.

Không nên xem threshold 0,5 là mặc định tối ưu cho mọi detector.

### 3.3. Threshold theo lớp

Một số lớp dễ phát hiện hơn lớp khác; cùng một ngưỡng có thể tạo recall rất khác nhau. Có thể dùng \(t_{c,k}\) riêng cho lớp \(k\), nếu:

1. Có đủ dữ liệu validation cho lớp đó.
2. Quy tắc chọn ngưỡng được xác định trước.
3. Lưu ngưỡng cùng phiên bản model và label mapping.
4. Đánh giá trên test sau khi đã khóa các ngưỡng.

Với lớp hiếm có ít mẫu validation, threshold riêng dễ overfit. Cần báo support và độ bất định, hoặc dùng chính sách threshold chung nếu bằng chứng chưa đủ.

## 4. Non-maximum suppression (NMS)

### 4.1. Ý tưởng

Giả sử một vật thể được mô hình dự đoán bởi nhiều hộp gần nhau. Ta muốn giữ hộp có score cao nhất và loại các hộp còn lại nếu chúng chồng lấn quá mức với hộp đã giữ.

NMS greedy thực hiện:

1. Sắp xếp các hộp theo score giảm dần.
2. Chọn hộp có score cao nhất và đưa vào danh sách kết quả.
3. Tính IoU giữa hộp vừa chọn với các hộp còn lại.
4. Loại các hộp có IoU lớn hơn NMS threshold.
5. Lặp lại đến khi không còn ứng viên hoặc đạt giới hạn số phát hiện.

### 4.2. Pseudocode

~~~text
input: boxes, scores, iou_threshold, max_detections
keep = []
order = indices sorted by descending score

while order is not empty and len(keep) < max_detections:
    current = order[0]
    keep.append(current)
    remaining = order[1:]
    overlaps = IoU(boxes[current], boxes[remaining])
    order = remaining where overlaps <= iou_threshold

return keep
~~~

NMS chuẩn là thuật toán greedy. Nó không tìm tập hộp tối ưu toàn cục; thứ tự score ảnh hưởng trực tiếp đến kết quả.

### 4.3. NMS threshold điều khiển điều gì?

Gọi ngưỡng IoU là \(t_{\mathrm{NMS}}\). Sau khi chọn hộp \(b_i\), hộp \(b_j\) bị loại nếu:

\[
\mathrm{IoU}(b_i,b_j)>t_{\mathrm{NMS}}.
\]

- Threshold thấp: chỉ cần chồng lấn vừa phải là hộp bị loại; NMS mạnh, ít hộp trùng nhưng có thể xóa vật thể gần nhau.
- Threshold cao: chỉ hộp chồng lấn rất lớn mới bị loại; giữ nhiều hộp hơn, nhưng có thể còn duplicate.

NMS threshold không phải confidence threshold. Tăng confidence threshold không làm thay đổi tiêu chuẩn hình học giữa hai hộp; tăng NMS threshold không loại ứng viên chỉ vì score thấp.

## 5. Class-aware và class-agnostic NMS

### 5.1. Class-aware NMS

Class-aware NMS (còn gọi class-wise NMS) chỉ so sánh các hộp **cùng lớp**. Một hộp người và một hộp xe có thể chồng lấn cao nhưng vẫn được giữ nếu nhãn khác nhau.

Quy trình:

1. Chia ứng viên theo class label.
2. Chạy NMS riêng trong từng lớp.
3. Gộp các hộp được giữ.
4. Sắp xếp lại theo score và áp giới hạn số phát hiện cuối.

Đây là lựa chọn phổ biến khi các lớp có thể xuất hiện chồng lấn về mặt hình học hoặc một vùng có nhiều đối tượng thuộc lớp khác nhau.

### 5.2. Class-agnostic NMS

Class-agnostic NMS bỏ qua nhãn lớp và so sánh mọi hộp với nhau. Cách này có thể phù hợp khi mỗi vật thể chỉ nên có một dự đoán tổng thể hoặc các lớp có quan hệ loại trừ mạnh.

Nhược điểm: hộp của một lớp có thể triệt tiêu hộp của lớp khác dù cả hai đều đúng, ví dụ người ngồi trên xe hoặc vật thể nằm trong vật thể khác.

### 5.3. So sánh

| Thuộc tính | Class-aware | Class-agnostic |
|---|---|---|
| Nhóm so sánh | Cùng class | Mọi class |
| Giữ hộp khác lớp chồng lấn | Có thể giữ cả hai | Có thể loại một hộp |
| Phù hợp | Nhiều lớp có thể cùng xuất hiện/chồng lấn | Bài toán cần một phát hiện duy nhất bất kể nhãn |
| Rủi ro | Duplicate cùng vật thể nhưng dự đoán nhầm nhiều lớp vẫn có thể tồn tại | Triệt tiêu nhầm đối tượng khác lớp |

Không có lựa chọn tốt cho mọi dataset. Phải xác định một vùng ảnh có thể chứa nhiều lớp hợp lệ hay không.

## 6. NMS qua ví dụ cụ thể

Giả sử detector tạo ba hộp cùng lớp:

| Hộp | Tọa độ | Score |
|---|---|---:|
| A | (10, 10, 50, 50) | 0,95 |
| B | (15, 15, 55, 55) | 0,90 |
| C | (60, 10, 100, 50) | 0,80 |

Ta đã tính \(\mathrm{IoU}(A,B)\approx0,6203\). Hộp C không giao với A nên IoU bằng 0.

**Nếu NMS threshold = 0,5:**

1. Chọn A vì score 0,95 cao nhất.
2. Loại B vì IoU(A,B) ≈ 0,6203 lớn hơn 0,5.
3. Giữ C vì IoU(A,C) = 0.
4. Kết quả là A và C.

**Nếu NMS threshold = 0,7:**

1. Chọn A.
2. B không bị loại vì 0,6203 không vượt 0,7.
3. C cũng không bị loại.
4. Sau đó chọn B rồi C; kết quả gồm cả ba hộp.

Ví dụ cho thấy NMS threshold cao hơn không nhất thiết làm mô hình “tốt hơn”; nó chỉ thay đổi mức loại hộp trùng.

## 7. Những giới hạn của hard NMS

### 7.1. Hai vật thể gần nhau có thể bị triệt tiêu nhầm

Trong ảnh đông người, kệ hàng hoặc vật thể xếp sát nhau, hai hộp thật có thể chồng lấn cao. Hard NMS có thể loại một đối tượng đúng chỉ vì IoU lớn với hộp có score cao hơn.

Điều này thường xảy ra với người đứng sát nhau, sản phẩm đặt gần nhau trên băng chuyền, vật thể nhỏ nằm trong vùng chật hoặc đối tượng bị che khuất một phần.

Giải pháp có thể gồm tăng NMS threshold, dùng Soft-NMS, cải thiện detector/dữ liệu, hoặc dùng mask-aware suppression trong instance segmentation. Tăng ngưỡng quá cao lại làm duplicate tồn tại; cần kiểm tra precision và recall.

### 7.2. Duplicate có thể không bị loại

Nếu hai hộp cùng vật thể nhưng lệch nhau nhiều, IoU có thể thấp hơn ngưỡng; cả hai cùng được giữ. NMS chỉ nhìn hình học hộp và score, không biết chắc chúng có phải cùng một vật thể.

### 7.3. Score ranking sai

NMS giữ hộp có score cao nhất trong các hộp chồng lấn. Nếu hộp định vị tốt có score thấp hơn hộp định vị kém, NMS có thể giữ hộp kém. Điều này cho thấy chất lượng score ranking và box regression quan trọng như nhau.

### 7.4. Hộp lớn có thể che nhiều hộp nhỏ

Một hộp lớn bao phủ vùng ảnh rộng có thể có IoU cao với nhiều hộp nhỏ. Class-agnostic NMS hoặc threshold thấp có thể triệt tiêu các đối tượng nhỏ nằm gần nhau. Cần kiểm tra riêng recall theo kích thước object (small/medium/large) và cảnh đông.

## 8. Soft-NMS và các phương pháp liên quan

### 8.1. Soft-NMS

Hard NMS loại hẳn hộp khi IoU vượt ngưỡng. Soft-NMS thay việc loại ngay bằng **giảm score** của hộp chồng lấn với hộp đã chọn, rồi sắp xếp lại:

- Linear decay: giảm score theo mức IoU khi vượt ngưỡng.
- Gaussian decay: giảm score liên tục theo hàm Gaussian của IoU.

Một dạng Gaussian:

\[
s_j\leftarrow s_j
\exp\left(-\frac{\mathrm{IoU}(b_i,b_j)^2}{\sigma}\right).
\]

Soft-NMS có thể giữ lại một hộp hợp lệ trong cảnh đông người dù nó chồng lấn với hộp khác. Tuy nhiên, score đã bị thay đổi nên confidence threshold cần áp dụng đúng thứ tự trong implementation. Soft-NMS không tự giải quyết mọi duplicate và có thể tăng chi phí tính toán.

### 8.2. DIoU-NMS

DIoU-NMS bổ sung khoảng cách giữa tâm hai hộp vào tiêu chuẩn suppression. Trực giác là hai hộp có IoU tương tự nhưng tâm cách xa nhau có thể biểu thị các vật thể khác nhau; khoảng cách tâm giúp phân biệt thêm. Công thức và hệ số cụ thể phụ thuộc implementation; cần ghi rõ biến thể sử dụng.

### 8.3. Weighted Boxes Fusion (WBF)

WBF kết hợp tọa độ các hộp tương đồng có trọng số theo score, thường dùng để hợp nhất dự đoán từ nhiều model hoặc nhiều augmentation. Nó không giống hard NMS: NMS chọn một hộp, còn WBF tạo một hộp tổng hợp. WBF có thể hữu ích cho ensemble nhưng không mặc định tốt hơn cho một detector đơn lẻ.

### 8.4. So sánh nhanh

| Phương pháp | Hành động với hộp chồng lấn | Điểm cần cân nhắc |
|---|---|---|
| Hard NMS | Loại hộp dưới score thấp hơn | Nhanh, đơn giản; có thể xóa object gần nhau |
| Soft-NMS | Giảm score thay vì loại ngay | Hữu ích trong cảnh đông; cần chọn decay và threshold |
| DIoU-NMS | Dùng IoU kết hợp khoảng cách tâm | Thay đổi tiêu chí hình học |
| WBF | Hợp nhất tọa độ nhiều hộp | Thường phù hợp ensemble; cần nhóm hộp đúng |

## 9. Pipeline hậu xử lý điển hình

~~~mermaid
flowchart TD
    A["Raw model outputs"] --> B["Decode boxes / scores / labels"]
    B --> C["Convert coordinates to xyxy"]
    C --> D["Clip boxes and remove invalid/small boxes"]
    D --> E["Confidence threshold"]
    E --> F["Pre-NMS top-k"]
    F --> G["Class-aware or class-agnostic NMS"]
    G --> H["Post-NMS max detections"]
    H --> I["Map boxes back to original image"]
    I --> J["Return detections / masks"]
~~~

Thứ tự chính xác phụ thuộc detector và thư viện. Một số implementation lọc score trước clipping, một số xử lý hộp theo cách riêng; điều quan trọng là hiểu và giữ nhất quán với decoder, tọa độ và benchmark. Các bước cần phân biệt:

1. **Decode:** chuyển raw outputs thành box, score và label.
2. **Coordinate conversion:** đổi về xyxy hoặc định dạng hàm NMS yêu cầu.
3. **Sanitize:** loại NaN/Inf, hộp có diện tích không dương, hộp quá nhỏ theo policy; clip vào biên ảnh nếu cần.
4. **Confidence filtering:** bỏ ứng viên dưới score threshold.
5. **Pre-NMS top-k:** giới hạn số ứng viên để giảm chi phí; phải đủ lớn để không làm mất lớp hiếm.
6. **NMS:** suppression theo lớp hoặc toàn cục.
7. **Post-NMS limit:** giới hạn số kết quả cuối cùng trên mỗi ảnh.
8. **Coordinate restoration:** nếu model resize/letterbox ảnh, đưa box về tọa độ ảnh gốc bằng đúng scale/padding đã áp dụng.

### 9.1. Clip và kiểm tra hộp

Với ảnh rộng \(W\), cao \(H\), tọa độ xyxy thường được giới hạn:

\[
x_1,x_2\in[0,W],\qquad y_1,y_2\in[0,H].
\]

Sau clip, cần kiểm tra \(x_2>x_1\), \(y_2>y_1\). Hộp có diện tích 0 hoặc kích thước dưới mức tối thiểu có thể bị loại theo policy. Nếu model dùng normalized coordinates, chuyển về pixel trước khi clip hoặc thực hiện theo quy ước nhất quán.

### 9.2. Pre-NMS top-k và max detections khác nhau

- Pre-NMS top-k giới hạn số ứng viên được đưa vào NMS.
- Post-NMS max detections giới hạn số kết quả cuối cùng trả về.

Nếu pre-NMS top-k quá nhỏ, true positive có score thấp có thể bị bỏ trước khi NMS có cơ hội xử lý. Nếu max detections quá nhỏ, ảnh đông vật thể có thể bị cắt mất các detection hợp lệ. Hai giới hạn này cần được ghi riêng.

## 10. Cài đặt NMS bằng PyTorch và torchvision

### 10.1. Dùng hàm NMS của torchvision

Hàm NMS nhận boxes có shape `[N, 4]` theo xyxy, scores có shape `[N]` và ngưỡng IoU. Hàm trả về chỉ số các hộp được giữ:

~~~python
import torch
from torchvision.ops import nms

boxes = torch.tensor([
    [10.0, 10.0, 50.0, 50.0],
    [15.0, 15.0, 55.0, 55.0],
    [60.0, 10.0, 100.0, 50.0],
])
scores = torch.tensor([0.95, 0.90, 0.80])

keep = nms(boxes, scores, iou_threshold=0.5)
print(keep)  # Hai hộp đầu ra: index 0 và 2
~~~

Hàm NMS của torchvision làm việc trên tensor và có thể chạy trên CPU/GPU theo thiết bị của đầu vào. Khi score bằng nhau, kết quả chọn hộp có thể khác giữa CPU và GPU; nếu cần tái lập chặt, tránh score tie hoặc ghi nhận hành vi của môi trường.

### 10.2. Class-aware NMS với batched_nms

Hàm batched NMS nhận thêm idxs để NMS độc lập giữa các nhóm, thường là class IDs:

~~~python
import torch
from torchvision.ops import batched_nms

boxes = torch.tensor([
    [10.0, 10.0, 50.0, 50.0],
    [12.0, 12.0, 52.0, 52.0],
    [11.0, 11.0, 51.0, 51.0],
])
scores = torch.tensor([0.95, 0.90, 0.88])
labels = torch.tensor([0, 0, 1])

keep = batched_nms(
    boxes, scores, labels, iou_threshold=0.5
)
print(keep)
~~~

Hai hộp lớp 0 cạnh tranh suppression với nhau; hộp lớp 1 được xử lý độc lập nên có thể cùng tồn tại dù chồng lấn. Nếu muốn class-agnostic NMS, dùng hàm nms trực tiếp.

### 10.3. Hàm hậu xử lý tổng quát cho một ảnh

Hàm sau minh họa một pipeline cho các hộp đã decode. Giả định box ở pixel xyxy trên ảnh gốc, score đã là confidence score phù hợp và mỗi hộp có một label:

~~~python
import torch
from torchvision.ops import nms, batched_nms

def postprocess_detections(
    boxes,
    scores,
    labels,
    image_height,
    image_width,
    confidence_threshold=0.25,
    nms_iou_threshold=0.5,
    max_detections=100,
    pre_nms_topk=3000,
    class_agnostic=False,
    min_box_size=1.0,
):
    if boxes.ndim != 2 or boxes.shape[1] != 4:
        raise ValueError("boxes must have shape [N, 4] in xyxy format")
    if scores.ndim != 1 or labels.ndim != 1:
        raise ValueError("scores and labels must have shape [N]")
    if not (len(boxes) == len(scores) == len(labels)):
        raise ValueError("boxes, scores and labels must have equal length")

    if boxes.numel() == 0:
        return {
            "boxes": boxes.reshape(0, 4),
            "scores": scores.reshape(0),
            "labels": labels.reshape(0),
        }

    finite = torch.isfinite(boxes).all(dim=1) & torch.isfinite(scores)
    boxes = boxes[finite].clone()
    scores = scores[finite]
    labels = labels[finite].to(torch.long)

    if boxes.numel() == 0:
        return {
            "boxes": boxes.reshape(0, 4),
            "scores": scores.reshape(0),
            "labels": labels.reshape(0),
        }

    boxes[:, 0::2] = boxes[:, 0::2].clamp(0, image_width)
    boxes[:, 1::2] = boxes[:, 1::2].clamp(0, image_height)
    widths = boxes[:, 2] - boxes[:, 0]
    heights = boxes[:, 3] - boxes[:, 1]
    valid_size = (widths >= min_box_size) & (heights >= min_box_size)
    keep = valid_size & (scores >= confidence_threshold)

    boxes = boxes[keep]
    scores = scores[keep]
    labels = labels[keep]

    if scores.numel() == 0:
        return {
            "boxes": boxes.reshape(0, 4),
            "scores": scores.reshape(0),
            "labels": labels.reshape(0),
        }

    if pre_nms_topk is not None and len(scores) > pre_nms_topk:
        top_scores, top_idx = scores.topk(pre_nms_topk)
        boxes = boxes[top_idx]
        scores = top_scores
        labels = labels[top_idx]

    if class_agnostic:
        keep_idx = nms(boxes, scores, nms_iou_threshold)
    else:
        keep_idx = batched_nms(
            boxes, scores, labels, nms_iou_threshold
        )

    keep_idx = keep_idx[:max_detections]
    return {
        "boxes": boxes[keep_idx],
        "scores": scores[keep_idx],
        "labels": labels[keep_idx],
    }
~~~

Đây là ví dụ minh họa, không phải thay thế decoder/postprocessor của mọi model. Trong ứng dụng thật cần xác minh:

- Boxes đang ở tọa độ ảnh gốc hay ảnh đã resize/letterbox.
- Score là sigmoid, softmax, objectness × class score hay score đã được calibrate.
- Pre-NMS top-k áp dụng toàn cục hay riêng từng lớp. Top-k toàn cục có thể làm lớp hiếm bị mất ứng viên.
- min_box_size tính theo pixel hay normalized coordinates.
- NMS và giới hạn detection được áp theo từng ảnh, không gộp ứng viên từ nhiều ảnh thành một nhóm.

### 10.4. Tự kiểm tra class-aware và class-agnostic

~~~python
boxes = torch.tensor([
    [10.0, 10.0, 50.0, 50.0],
    [12.0, 12.0, 52.0, 52.0],
])
scores = torch.tensor([0.95, 0.90])
labels = torch.tensor([0, 1])

class_aware = batched_nms(boxes, scores, labels, 0.5)
class_agnostic = nms(boxes, scores, 0.5)

print("class-aware keeps:", class_aware.tolist())
print("class-agnostic keeps:", class_agnostic.tolist())
~~~

Với hai hộp chồng lấn cao nhưng khác lớp, class-aware có thể giữ cả hai; class-agnostic chỉ giữ hộp score cao hơn. Kết quả này là chủ ý của chính sách NMS, không phải lỗi thư viện.

## 11. NMS trong các họ detector

### 11.1. Two-stage detector: Faster R-CNN

Faster R-CNN thường có hai vùng cần hậu xử lý:

1. RPN tạo proposals; NMS loại proposals trùng trước khi đưa vào ROI head.
2. ROI head phân lớp và tinh chỉnh hộp; sau đó có thể dùng NMS theo lớp cho detections cuối.

Vì vậy có thể có **RPN NMS threshold** và **final detection NMS threshold** khác nhau. Không nhầm hai tham số này thành một ngưỡng duy nhất.

### 11.2. One-stage detector

SSD, RetinaNet và nhiều detector YOLO-style tạo số lượng lớn ứng viên trực tiếp. Pipeline thường decode hộp, tạo class score, lọc confidence, giới hạn top-k rồi NMS. Cách kết hợp objectness/class score, multi-label và class-aware NMS thay đổi theo phiên bản.

Với YOLO-style, cần xem đúng implementation vì các phiên bản có thể khác nhau ở score calculation, multi-label, class offset trick và NMS. Không áp dụng công thức score của một phiên bản cho mọi model cùng tên họ.

### 11.3. DETR và detector dựa trên query

DETR-style detector dự đoán một tập object queries có số lượng giới hạn và được huấn luyện với matching để giảm dự đoán trùng. Inference tiêu chuẩn thường không cần NMS truyền thống. Một số biến thể/hệ thống có thể thêm hậu xử lý khác, nhưng không nên mặc định mọi detector đều phải chạy NMS.

Điều này cho thấy NMS là lựa chọn hậu xử lý phụ thuộc kiến trúc, không phải thành phần bắt buộc của mọi object detector.

## 12. Hậu xử lý trong segmentation

### 12.1. Semantic segmentation

Semantic segmentation dự đoán lớp cho từng pixel. Với logits:

\[
P\in\mathbb R^{C\times H\times W},
\]

ta có thể dùng softmax theo chiều lớp rồi lấy argmax:

\[
\hat y_{h,w}=\arg\max_c P_{c,h,w}.
\]

Đầu ra là một bản đồ lớp, mỗi pixel thuộc một class theo quy tắc dự đoán. **Box NMS thường không áp dụng trực tiếp** vì semantic segmentation không tạo danh sách instance boxes.

Hậu xử lý có thể gồm resize logits về kích thước gốc, argmax, loại vùng nhỏ hoặc xử lý morphology nếu bài toán cho phép. Mọi bước làm thay đổi mask cần được đánh giá vì có thể xóa cấu trúc nhỏ nhưng hợp lệ.

### 12.2. Instance segmentation

Instance segmentation cần tách từng đối tượng riêng biệt, kể cả khi chúng cùng lớp. Mask R-CNN thường dự đoán class, box và mask cho từng ROI; pipeline có thể chạy NMS trên box theo lớp, sau đó lấy mask tương ứng.

Một lựa chọn khác là mask NMS: so sánh mức chồng lấn của các mask thay vì chỉ dùng box IoU. Mask IoU:

\[
\mathrm{IoU}_{mask}(M_i,M_j)
=\frac{|M_i\cap M_j|}{|M_i\cup M_j|}.
\]

Mask NMS có thể phân biệt tốt hơn hai instance có box chồng lấn nhưng vùng mask thực tế ít giao nhau. Tuy nhiên, chi phí tính toán cao hơn và phụ thuộc cách nhị phân hóa mask.

### 12.3. Threshold của mask khác confidence threshold

Instance segmentation thường có ít nhất hai loại ngưỡng:

- **Detection confidence threshold:** lọc instance theo score.
- **Mask probability threshold:** chuyển xác suất pixel thành mask nhị phân, ví dụ \(M(h,w)=\mathbb{1}[P(h,w)\ge t_m]\).

Hai ngưỡng này có tác dụng khác nhau. Tăng mask threshold làm vùng mask nhỏ lại; tăng detection confidence threshold làm giảm số instance được trả về.

### 12.4. Panoptic segmentation

Panoptic segmentation kết hợp semantic classes và instance IDs cho các vật thể đếm được. Hậu xử lý có thể cần giải quyết vùng overlap giữa các segment, ưu tiên score, thứ tự hoặc quy tắc kết hợp theo implementation. Không thể chỉ dùng NMS hộp rồi xem như đã hoàn thành panoptic fusion.

### 12.5. Khi nào dùng box NMS hay mask NMS?

| Bài toán | Hậu xử lý thường gặp |
|---|---|
| Semantic segmentation | Resize logits, softmax/argmax hoặc threshold theo lớp |
| Instance segmentation kiểu Mask R-CNN | Box NMS theo lớp rồi chọn mask tương ứng |
| Instance segmentation có mask proposals | Có thể dùng mask IoU/NMS |
| Panoptic segmentation | Hợp nhất semantic và instance, giải quyết vùng xung đột |

## 13. Điều chỉnh threshold bằng validation và metric đánh giá

### 13.1. Không chọn threshold bằng test

Quy trình phù hợp:

1. Huấn luyện model trên train.
2. Dùng validation để điều chỉnh confidence threshold, NMS threshold, top-k và max detections.
3. Chọn cấu hình theo metric/chi phí đã xác định.
4. Khóa cấu hình hậu xử lý cùng checkpoint.
5. Chạy test cuối theo protocol, không tiếp tục thử ngưỡng trên test.

Nếu sau khi xem test ta đổi threshold rồi báo lại metric trên chính test đó, test đã tham gia lựa chọn và không còn là đánh giá độc lập.

### 13.2. Confidence threshold và AP

Average Precision (AP) đánh giá chất lượng xếp hạng detection trên nhiều mức recall/precision. Khi tạo prediction cho benchmark AP, confidence floor thường phải đủ thấp để giữ phần lớn ứng viên hợp lệ; nếu đặt confidence threshold quá cao trước khi tính AP, true positives score thấp bị loại vĩnh viễn và recall tối đa giảm.

Do đó:

- Threshold inference triển khai có thể được chọn theo tốc độ/chi phí false alarm.
- Threshold prefilter khi tính AP cần tuân thủ benchmark và đủ thấp để không cắt mất recall.
- Phải ghi rõ evaluator, score floor, max detections và NMS policy.

### 13.3. NMS IoU threshold không phải evaluation IoU threshold

Hai loại ngưỡng thường bị nhầm:

- **NMS IoU threshold:** dùng giữa các dự đoán để quyết định hộp nào bị suppression.
- **Evaluation IoU threshold:** dùng giữa dự đoán và ground truth để xác định detection đúng.

COCO AP thường tổng hợp trên nhiều evaluation IoU thresholds từ 0,50 đến 0,95 theo bước 0,05; AP50 chỉ dùng IoU 0,50. Những con số này là tiêu chuẩn đánh giá, không phải NMS threshold mặc định. Một detector có thể dùng NMS IoU 0,6 nhưng được đánh giá tại IoU 0,5: hai tham số giải quyết hai phép so sánh khác nhau.

### 13.4. Metric nên theo dõi

| Metric | Ý nghĩa |
|---|---|
| AP / mAP | Chất lượng detection tổng hợp theo lớp và/hoặc IoU threshold |
| AP50, AP75 | AP ở IoU evaluation 0,50 hoặc 0,75 |
| AP-small/medium/large | Hiệu quả theo kích thước đối tượng |
| Recall | Tỷ lệ ground-truth object được phát hiện |
| Precision | Tỷ lệ detection được giữ là đúng |
| False positives/image | Số cảnh báo nhầm trung bình mỗi ảnh |
| Latency / throughput | Chi phí hậu xử lý và inference |

Để kiểm tra NMS, cần xem cả duplicate detections, recall ở cảnh đông, AP theo kích thước và số false positives. Chỉ nhìn mAP tổng thể có thể bỏ qua việc NMS xóa nhiều vật thể nhỏ hoặc liền kề.

## 14. Thiết kế thí nghiệm chọn confidence và NMS threshold

### 14.1. Grid search trên validation

Ví dụ thử:

| Tham số | Giá trị minh họa |
|---|---|
| Confidence floor | 0,05; 0,10; 0,20; 0,30 |
| NMS IoU | 0,40; 0,50; 0,60; 0,70 |
| Pre-NMS top-k | 500; 1.000; 3.000 |
| Max detections/image | 50; 100; 300 |
| NMS mode | Class-aware; class-agnostic |

Đây là không gian tìm kiếm ví dụ, không phải giá trị chuẩn. Cần giới hạn theo kiến trúc và benchmark. Khi tính AP, confidence floor nên đủ thấp để không loại candidate có thể đóng góp vào recall.

### 14.2. So sánh theo phân khúc

Đừng chỉ chọn bộ ngưỡng có mAP cao nhất. Hãy phân tích:

- AP/recall theo lớp, đặc biệt lớp hiếm.
- AP theo object size.
- Recall trong ảnh đông vật thể.
- False positives trên mỗi ảnh.
- Latency hậu xử lý khi số candidate tăng.
- Tỷ lệ hộp/mask bị loại theo từng class.

Một cấu hình có mAP cao hơn rất nhỏ nhưng làm recall của lớp quan trọng giảm mạnh có thể không phù hợp ứng dụng.

### 14.3. Ghi cấu hình hậu xử lý

Mỗi run cần lưu:

- Confidence score definition và threshold.
- NMS type, class-aware/agnostic policy, IoU threshold.
- Pre-NMS top-k, post-NMS max detections.
- Min box size, clipping/coordinate restoration policy.
- Multi-label setting và class mapping.
- Mask threshold hoặc mask-NMS policy nếu có.
- Phiên bản thư viện/framework và evaluator.

Không lưu riêng model checkpoint rồi bỏ quên hậu xử lý; hai phần cùng quyết định output cuối.

## 15. Chẩn đoán lỗi hậu xử lý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Quá nhiều hộp trùng | NMS threshold quá cao, score ranking kém, NMS chưa chạy | Vẽ hộp trước/sau NMS, kiểm tra class grouping |
| Bỏ sót vật thể gần nhau | NMS threshold quá thấp hoặc class-agnostic | Kiểm tra cảnh đông, thử class-aware/Soft-NMS |
| Lớp hiếm mất nhiều detection | Confidence threshold hoặc global top-k quá cao | Báo candidate count và recall theo lớp trước/sau từng bước |
| Hộp nằm lệch khỏi ảnh | Đảo xywh/xyxy, quên scale/padding khi letterbox | Vẽ box trên ảnh gốc và ảnh model input |
| Hộp bị loại hết | Score tính sai, threshold sai thang, NaN, tọa độ invalid | In min/max score, số hộp qua từng filter |
| Sai lớp sau NMS | Nhầm label mapping hoặc class offset | Kiểm tra label trước và sau suppression |
| Instance mask bị mất | Box NMS quá mạnh hoặc mask gắn sai ROI | So sánh mask IoU và box IoU; kiểm tra index mapping |
| AP thấp nhưng ảnh demo đẹp | Confidence floor quá cao, max detections thấp, split/evaluator sai | Kiểm tra protocol benchmark và recall tối đa |
| Kết quả khác CPU/GPU ở score tie | NMS tie-breaking không xác định giữa thiết bị | Tránh tie hoặc ghi nhận implementation/backend |

Một phương pháp debug hữu ích là lưu số lượng ứng viên sau mỗi bước:

| Bước | Số lượng cần log |
|---|---|
| Decode | Tổng ứng viên ban đầu |
| Valid box | Hộp hữu hạn, diện tích dương |
| Confidence filter | Hộp qua score threshold |
| Pre-NMS top-k | Hộp đưa vào NMS |
| NMS | Hộp được giữ |
| Max detections | Hộp cuối cùng |

Nếu số lượng giảm đột ngột ở một bước, ta biết cần kiểm tra chính sách tại bước đó.

## 16. Ví dụ thực hành: chọn hậu xử lý cho ảnh kiểm tra sản phẩm

Một ảnh băng chuyền có bốn vật thể. Detector sinh:

| Ứng viên | Lớp | Score | Quan hệ hộp |
|---|---|---:|---|
| A | Sản phẩm lỗi | 0,96 | Hộp tốt cho vật thể 1 |
| B | Sản phẩm lỗi | 0,88 | Chồng lấn IoU 0,72 với A |
| C | Sản phẩm đạt | 0,85 | Chồng lấn IoU 0,68 với A |
| D | Sản phẩm lỗi | 0,42 | Hộp tốt cho vật thể 2, nằm gần A |

Xét confidence threshold 0,30 và NMS IoU threshold 0,50:

- Cả bốn ứng viên qua confidence filter.
- Class-aware NMS so A/B/D trong lớp sản phẩm lỗi; B bị loại vì IoU với A là 0,72; D được giữ nếu không chồng lấn quá ngưỡng với A.
- C thuộc lớp sản phẩm đạt, nên được xử lý độc lập và có thể giữ dù chồng lấn với A.
- Kết quả có thể gồm A, C, D.

Nếu dùng class-agnostic NMS, C có thể bị loại vì chồng lấn 0,68 với A dù khác lớp. Nếu confidence threshold tăng lên 0,50, D bị loại trước NMS dù box định vị tốt; recall vật thể 2 giảm.

Đây là tình huống giả định để thấy hai ngưỡng tương tác với nhau. Khi triển khai, cần đo score/IoU thực trên validation và xem nhãn lớp nào được phép chồng lấn.

## 17. Bài tập thực hành và lời giải tự đối chiếu

Các bài tập dùng dữ kiện giả định độc lập. Hãy tự giải trước khi xem đáp án.

### Bài 1 — Tính IoU

Cho hai hộp \(A=(0,0,20,20)\) và \(B=(10,10,30,30)\). Tính diện tích mỗi hộp, diện tích giao, diện tích hợp và IoU.

### Bài 2 — Chạy greedy NMS

Ba hộp cùng lớp có score lần lượt 0,95; 0,90; 0,80. IoU(A,B)=0,62; IoU(A,C)=0,10; IoU(B,C)=0,08. Hộp nào được giữ với NMS threshold 0,5?

### Bài 3 — Phân biệt hai ngưỡng

Một ứng viên có score 0,35 và IoU 0,80 với hộp score 0,90. Với confidence threshold 0,40 và NMS threshold 0,50, ứng viên score thấp bị loại ở bước nào? Nếu confidence threshold hạ xuống 0,20 thì sao?

### Bài 4 — Class-aware hay class-agnostic?

Hai hộp cùng vị trí gần như trùng nhau nhưng một hộp dự đoán người, hộp kia dự đoán xe. Nêu kết quả suppression có thể xảy ra ở hai chế độ và khi nào mỗi chế độ hợp lý.

### Bài 5 — Chọn ngưỡng cho cảnh đông

Một detector bỏ sót nhiều người đứng sát nhau. Nêu hai điều chỉnh hậu xử lý có thể thử và metric cần xem để tránh chỉ tăng duplicate detections.

### Bài 6 — AP và confidence floor

Vì sao confidence floor đặt 0,8 trước evaluator có thể làm AP thấp giả tạo, ngay cả khi mô hình đã tạo một số true positive score 0,5?

### Bài 7 — Segmentation

Phân biệt hậu xử lý semantic segmentation và instance segmentation. Trong trường hợp hai mask thuộc hai instance cùng lớp có bounding box chồng lấn cao nhưng mask gần như không giao nhau, vì sao mask NMS có thể hợp lý hơn box NMS?

### Lời giải tự đối chiếu

**Bài 1.** Mỗi hộp có diện tích \(20\times20=400\). Giao có chiều rộng/cao 10 nên diện tích 100. Hợp \(=400+400-100=700\). IoU \(=100/700\approx0,1429\).

**Bài 2.** Chọn A trước vì score cao nhất. B bị loại do IoU(A,B)=0,62 lớn hơn 0,5. C được giữ vì IoU(A,C)=0,10. Kết quả A và C.

**Bài 3.** Với confidence threshold 0,40, score 0,35 bị loại ngay ở confidence filter, trước NMS. Nếu hạ xuống 0,20, ứng viên qua confidence filter nhưng sau đó bị NMS loại vì IoU 0,80 vượt 0,50.

**Bài 4.** Class-aware NMS xử lý hai lớp độc lập nên có thể giữ cả hai; class-agnostic có thể loại hộp score thấp. Class-aware phù hợp khi người và xe có thể chồng lấn hợp lệ; class-agnostic chỉ phù hợp nếu quy tắc bài toán yêu cầu một phát hiện duy nhất cho vùng đó.

**Bài 5.** Thử tăng NMS IoU threshold hoặc Soft-NMS; cân nhắc class-aware nếu đang dùng class-agnostic. Theo dõi recall theo số người/ảnh, AP, false positives/image, duplicate rate và latency. Không chỉ nhìn số detection giữ lại.

**Bài 6.** Các true positive score 0,5 bị loại trước khi evaluator xếp hạng. Recall tối đa trên tập prediction bị giảm, nên đường precision-recall và AP thấp hơn khả năng mà model scores có thể thể hiện.

**Bài 7.** Semantic segmentation dự đoán lớp cho từng pixel và thường resize logits rồi argmax/threshold; instance segmentation cần giữ ID từng đối tượng và có thể dùng box/mask NMS. Nếu box chồng lấn nhưng mask gần như không giao, mask IoU thấp có thể giữ cả hai instance mà box IoU cao sẽ suppression nhầm một instance.

## 18. Checklist trước khi phát hành detector/segmenter

- [ ] Đã xác nhận score đầu vào NMS được decode đúng (sigmoid/softmax/objectness × class score theo model).
- [ ] Bounding box ở đúng định dạng xyxy và đúng hệ tọa độ.
- [ ] Đã xử lý NaN/Inf, hộp rỗng, hộp ngoài ảnh và hộp quá nhỏ theo policy.
- [ ] Confidence threshold được chọn trên validation, không chọn trên test.
- [ ] NMS IoU threshold được phân biệt với evaluation IoU threshold.
- [ ] Đã quyết định class-aware hay class-agnostic dựa trên quan hệ giữa các lớp.
- [ ] Pre-NMS top-k và post-NMS max detections được ghi riêng.
- [ ] Đã kiểm tra ảnh đông, vật thể nhỏ, vật thể chồng lấn và lớp hiếm.
- [ ] Đã cân nhắc Soft-NMS/biến thể khác nếu hard NMS triệt tiêu nhầm.
- [ ] Với instance segmentation, đã phân biệt detection confidence và mask threshold.
- [ ] Với semantic segmentation, không áp dụng box NMS không phù hợp.
- [ ] Đã đo AP/mAP, recall, precision, AP theo kích thước và false positives/image.
- [ ] Đã đo latency/throughput và số candidate qua từng bước.
- [ ] Đã lưu model checkpoint cùng toàn bộ cấu hình hậu xử lý và phiên bản evaluator.

**Ghi nhớ:** confidence threshold lọc ứng viên theo score; NMS IoU threshold lọc các hộp chồng lấn theo hình học. Hard NMS greedy giữ hộp score cao rồi loại hộp cùng nhóm có IoU vượt ngưỡng; class-aware NMS xử lý từng lớp riêng, còn class-agnostic so sánh mọi lớp. Soft-NMS giảm score thay vì loại ngay và có thể hữu ích trong cảnh đông. Pipeline cần decode, kiểm tra tọa độ, lọc score, giới hạn top-k, NMS và giới hạn detection cuối theo đúng hợp đồng model. Trong segmentation, semantic và instance có yêu cầu hậu xử lý khác nhau. Hãy chọn ngưỡng trên validation, đánh giá bằng đúng protocol và kiểm tra **lớp hiếm, vật thể nhỏ, cảnh đông cùng chi phí inference** trước khi triển khai.
