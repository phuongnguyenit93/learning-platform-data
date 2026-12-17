# Đánh giá sai số theo nhóm và khả năng đại diện của dữ liệu

Một mô hình có thể đạt accuracy cao trên toàn bộ tập đánh giá nhưng vẫn dự đoán kém cho một nhóm người dùng, khu vực hoặc điều kiện vận hành cụ thể. Khi các nhóm có quy mô khác nhau, lỗi của nhóm đông có thể che lấp lỗi của nhóm nhỏ. Vì vậy, đánh giá mô hình cần xem cả hiệu năng tổng thể lẫn sai số theo nhóm, đồng thời kiểm tra dữ liệu đánh giá có đại diện cho quần thể mà mô hình sẽ phục vụ hay không.

**Đánh giá sai số theo nhóm** (group-wise error analysis) đo chất lượng dự đoán riêng cho các nhóm được xác định trước. **Khả năng đại diện của dữ liệu** (data representativeness) xem mẫu dữ liệu có phản ánh các nhóm và điều kiện trong quần thể mục tiêu hay không. Hai việc này liên quan nhưng không giống nhau: một tập dữ liệu có thể cân bằng nhóm mà vẫn không đại diện cho phân phối thực tế; một mô hình có thể có sai số tương tự giữa các nhóm trong tập hiện tại nhưng vẫn thất bại khi triển khai ở một nhóm chưa được quan sát đầy đủ.

Bài học thuộc chương **Độ tin cậy và công bằng** của module **AI_MACHINE_LEARNING**. Module tập trung chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Phân tích theo nhóm giúp phát hiện điểm yếu mà chỉ số tổng thể không thể hiện, còn kiểm tra tính đại diện giúp xác định phạm vi mà kết quả đánh giá có thể áp dụng.

Sau bài học, bạn có thể:

- Giải thích vì sao cần báo cáo sai số theo nhóm bên cạnh metric tổng thể.
- Tính accuracy, precision, recall, FPR và FNR cho từng nhóm.
- Đọc chênh lệch metric giữa nhóm và nhận biết giới hạn của các tỷ lệ so sánh.
- Phân biệt tính đại diện của mẫu với cân bằng lớp và cân bằng nhóm.
- Kiểm tra độ bao phủ, tỷ lệ nhóm và giao cắt giữa nhiều thuộc tính.
- Ước lượng độ bất định khi cỡ mẫu của một nhóm nhỏ.
- Thiết kế đánh giá theo nhóm mà không rò rỉ dữ liệu.
- Hiểu các tiêu chí công bằng phổ biến và sự đánh đổi giữa chúng.
- Dùng Python để lập bảng metric và kiểm tra tỷ lệ đại diện.
- Đề xuất cách thu thập dữ liệu và cải thiện mô hình dựa trên bằng chứng.

## 1. Vì sao phải đánh giá sai số theo nhóm?

Metric tổng thể là trung bình hoặc tỷ lệ tính trên toàn bộ tập đánh giá. Nếu một nhóm chiếm phần lớn dữ liệu, kết quả của nhóm đó có ảnh hưởng lớn hơn đến metric chung.

Ví dụ, một hệ thống phát hiện giao dịch đáng ngờ đạt accuracy 96%. Con số này có thể che giấu việc hệ thống bỏ sót nhiều giao dịch gian lận ở một khu vực có dữ liệu ít. Tương tự, mô hình phân loại hồ sơ có thể hoạt động tốt với nhóm khách hàng phổ biến nhưng sai nhiều hơn với người dùng mới, thiết bị cũ hoặc ngôn ngữ ít xuất hiện trong tập train.

Đánh giá theo nhóm giúp trả lời:

- Nhóm nào có tỷ lệ false negative cao?
- Nhóm nào thường bị gắn nhãn dương tính sai?
- Hiệu năng có ổn định giữa các khu vực, thiết bị, độ tuổi hoặc ngôn ngữ không?
- Có nhóm nào có quá ít mẫu để đưa ra kết luận đáng tin cậy?
- Dữ liệu huấn luyện và đánh giá có bỏ sót một phần quần thể mục tiêu không?

### 1.1. Metric tổng thể có thể che khuất vấn đề

Giả sử 90% mẫu thuộc nhóm A và 10% thuộc nhóm B. Nếu mô hình đạt accuracy 98% ở A nhưng chỉ 70% ở B, accuracy tổng thể là:

$$
0,9\times0,98+0,1\times0,70=0,952.
$$

Accuracy chung 95,2% trông có vẻ cao, nhưng nhóm B chỉ đạt 70%. Vì thế cần báo cáo phân bố nhóm và metric riêng cho từng nhóm.

### 1.2. Nhóm được xác định theo mục tiêu đánh giá

Nhóm có thể dựa trên:

- Thuộc tính nhân khẩu học phù hợp và được phép sử dụng.
- Khu vực, ngôn ngữ hoặc kênh truy cập.
- Loại thiết bị, phiên bản phần mềm hoặc điều kiện cảm biến.
- Nhóm thời gian, nguồn dữ liệu hoặc loại tình huống.
- Nhóm nghiệp vụ có mức rủi ro khác nhau.

Việc chọn nhóm cần có lý do liên quan đến mục tiêu, rủi ro và tác động của hệ thống. Không nên chia nhóm tùy tiện chỉ để tìm ra một khác biệt có ý nghĩa thống kê.

## 2. Ma trận nhầm lẫn theo từng nhóm

Với phân loại nhị phân, mỗi nhóm có một confusion matrix:

| | Dự đoán dương | Dự đoán âm |
| --- | ---: | ---: |
| **Thực tế dương** | TP | FN |
| **Thực tế âm** | FP | TN |

Trong đó:

- TP (true positive): dự đoán dương đúng.
- FN (false negative): bỏ sót mẫu thực tế dương.
- FP (false positive): cảnh báo dương nhầm.
- TN (true negative): dự đoán âm đúng.

Phải tính ma trận riêng cho từng nhóm. Khi gộp tất cả mẫu, các lỗi của nhóm nhỏ có thể bị che khuất.

### 2.1. Các metric quan trọng

**Accuracy**

$$
\operatorname{Accuracy}=\frac{TP+TN}{TP+TN+FP+FN}.
$$

**Precision (positive predictive value)**

$$
\operatorname{Precision}=\frac{TP}{TP+FP}.
$$

**Recall / True Positive Rate (TPR)**

$$
\operatorname{Recall}=\operatorname{TPR}
=\frac{TP}{TP+FN}.
$$

**False Positive Rate (FPR)**

$$
\operatorname{FPR}=\frac{FP}{FP+TN}.
$$

**False Negative Rate (FNR)**

$$
\operatorname{FNR}=\frac{FN}{FN+TP}=1-\operatorname{TPR}.
$$

Precision trả lời: trong các mẫu bị dự đoán dương, bao nhiêu mẫu thực sự dương? Recall trả lời: trong các mẫu thực tế dương, mô hình phát hiện được bao nhiêu? FPR đo tỷ lệ báo động nhầm trong các mẫu thực tế âm; FNR đo tỷ lệ bỏ sót trong các mẫu thực tế dương.

Không có một metric duy nhất phù hợp cho mọi hệ thống. Nếu bỏ sót bệnh hoặc gian lận gây hậu quả lớn, recall/FNR có thể quan trọng. Nếu cảnh báo nhầm tạo gánh nặng vận hành, precision/FPR cũng cần được theo dõi.

### 2.2. Mẫu số phải được đọc cùng metric

Recall của một nhóm chỉ dựa trên số mẫu thực tế dương trong nhóm. FPR chỉ dựa trên số mẫu thực tế âm. Precision chỉ dựa trên số dự đoán dương. Vì vậy, một nhóm có tổng số mẫu lớn nhưng chỉ có vài trường hợp dương vẫn có thể có recall rất không ổn định.

Nếu mẫu số bằng 0, metric tương ứng không xác định. Nên ghi NA và báo rõ không có đủ trường hợp để tính; không tự động thay bằng 0 rồi diễn giải như hiệu năng bằng 0.

## 3. Ví dụ tính sai số cho hai nhóm

Giả sử một bộ phân loại cảnh báo rủi ro được đánh giá trên hai nhóm A và B, mỗi nhóm có 200 mẫu.

| Nhóm | TP | FN | FP | TN | Tổng |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 72 | 18 | 20 | 90 | 200 |
| B | 45 | 15 | 14 | 126 | 200 |

Metric của từng nhóm:

| Metric | Nhóm A | Nhóm B |
| --- | ---: | ---: |
| Accuracy | 81,0% | 85,5% |
| Precision | 78,3% | 76,3% |
| Recall / TPR | 80,0% | 75,0% |
| FPR | 18,2% | 10,0% |
| FNR | 20,0% | 25,0% |

Diễn giải:

- Nhóm B có accuracy cao hơn, nhưng recall thấp hơn: tỷ lệ bỏ sót mẫu dương cao hơn.
- Nhóm A có FPR cao hơn: nhóm A nhận nhiều cảnh báo dương nhầm hơn trong các mẫu thực tế âm.
- Precision của hai nhóm khá gần nhau, nhưng điều này không xóa bỏ khác biệt về FPR và FNR.

Nếu chỉ báo accuracy, người đọc có thể kết luận nhóm B tốt hơn. Khi xem nhiều metric, ta thấy mỗi nhóm có kiểu lỗi khác nhau và cần xem xét theo chi phí sai lầm của ứng dụng.

### 3.1. Chênh lệch tuyệt đối

Có thể báo chênh lệch giữa hai nhóm:

$$
\Delta_{\operatorname{TPR}}
=\operatorname{TPR}_A-\operatorname{TPR}_B
=0,80-0,75=0,05.
$$

Recall của A cao hơn B 5 điểm phần trăm. Tương tự:

$$
\Delta_{\operatorname{FPR}}
=0,182-0,10=0,082.
$$

FPR của A cao hơn B khoảng 8,2 điểm phần trăm. Nên dùng điểm phần trăm khi so sánh hai tỷ lệ, và ghi rõ thứ tự phép trừ.

### 3.2. Chênh lệch tương đối

Đôi khi dùng tỷ số:

$$
\operatorname{Ratio}_{TPR}
=\frac{\operatorname{TPR}_A}{\operatorname{TPR}_B}.
$$

Với ví dụ trên, tỷ số TPR là \(0,80/0,75\approx1,067\). Tỷ số có thể giúp mô tả mức tương đối, nhưng dễ gây hiểu nhầm khi mẫu số nhỏ hoặc gần 0. Vì vậy nên báo chênh lệch tuyệt đối cùng tỷ số nếu dùng.

## 4. Chênh lệch metric không tự động chứng minh bất công

Metric khác nhau giữa các nhóm là tín hiệu cần điều tra, nhưng chưa đủ để kết luận nguyên nhân hoặc kết luận pháp lý/đạo đức. Khác biệt có thể đến từ:

- Cỡ mẫu và độ bất định khác nhau.
- Chất lượng nhãn hoặc quy trình gán nhãn khác nhau.
- Phân phối đặc trưng, tỷ lệ lớp hoặc độ khó tình huống khác nhau.
- Dữ liệu huấn luyện thiếu đại diện.
- Ngưỡng phân loại không phù hợp với mục tiêu vận hành.
- Quy trình thu thập dữ liệu tạo ra sai lệch chọn mẫu.

Ngược lại, metric tổng thể hoặc metric theo nhóm gần nhau cũng không chứng minh hệ thống công bằng trong mọi khía cạnh. Cần xem bối cảnh sử dụng, hậu quả của lỗi, quyền lợi của người bị ảnh hưởng và quy định áp dụng.

## 5. Một số tiêu chí công bằng theo nhóm

Các tiêu chí dưới đây là những cách nhìn định lượng khác nhau. Chúng không thay thế phân tích bối cảnh và có thể xung đột khi tỷ lệ nền giữa các nhóm khác nhau.

### 5.1. Demographic parity

Tỷ lệ dự đoán dương giống nhau giữa các nhóm:

$$
\Pr(\hat Y=1\mid G=A)
=\Pr(\hat Y=1\mid G=B).
$$

Tiêu chí này không xét trực tiếp nhãn thật. Nó có thể hữu ích trong một số bài toán phân bổ cơ hội, nhưng không đảm bảo các nhóm có cùng tỷ lệ đúng/sai.

### 5.2. Equal opportunity

Yêu cầu TPR bằng nhau giữa các nhóm:

$$
\Pr(\hat Y=1\mid Y=1,G=A)
=\Pr(\hat Y=1\mid Y=1,G=B).
$$

Đây là tiêu chí tập trung vào việc các trường hợp thực tế dương có cơ hội được phát hiện tương đương.

### 5.3. Equalized odds

Yêu cầu cả TPR và FPR bằng nhau giữa các nhóm:

$$
\operatorname{TPR}_A=\operatorname{TPR}_B,
\qquad
\operatorname{FPR}_A=\operatorname{FPR}_B.
$$

Tiêu chí này kiểm tra cả bỏ sót và báo động nhầm có điều kiện theo nhãn thật.

### 5.4. Predictive parity và calibration

Predictive parity yêu cầu precision/PPV bằng nhau:

$$
\Pr(Y=1\mid\hat Y=1,G=A)
=\Pr(Y=1\mid\hat Y=1,G=B).
$$

Calibration theo nhóm yêu cầu trong các mẫu có cùng điểm dự đoán, tỷ lệ thực tế dương tương tự giữa các nhóm. Ví dụ, trong các trường hợp được chấm điểm rủi ro 0,8, tỷ lệ xảy ra sự kiện thực tế nên xấp xỉ 0,8 ở từng nhóm nếu mô hình được hiệu chỉnh tốt.

### 5.5. Không thể mặc định mọi tiêu chí đều đạt đồng thời

Khi tỷ lệ nền của nhãn thật khác nhau giữa các nhóm, một số tiêu chí công bằng có thể không đồng thời thỏa mãn, trừ các trường hợp đặc biệt như dự đoán hoàn hảo hoặc các điều kiện xác suất cụ thể. Vì vậy, nhóm phát triển cần xác định tiêu chí nào phù hợp với mục tiêu, rủi ro và bối cảnh triển khai; không nên chọn metric sau khi xem kết quả chỉ vì nó làm mô hình trông tốt hơn.

## 6. Khả năng đại diện của dữ liệu là gì?

Một tập dữ liệu đại diện phản ánh đủ các nhóm và điều kiện trong quần thể mục tiêu mà mô hình sẽ được sử dụng. Đại diện không chỉ là có đúng tỷ lệ nhân khẩu học tổng thể; còn cần xem:

- Phân phối đặc trưng quan trọng.
- Tỷ lệ lớp và mức độ khó của tình huống.
- Nhóm giao cắt giữa nhiều thuộc tính.
- Khu vực, thời gian, thiết bị và kênh thu thập.
- Mẫu thiếu dữ liệu, outlier và trường hợp hiếm.
- Cách nhãn được tạo và mức độ nhất quán giữa nguồn.

Một tập có 50% nhóm A và 50% nhóm B có thể hữu ích để đo riêng hiệu năng hai nhóm. Nhưng nếu quần thể triển khai có 80% A và 20% B, tập đó không đại diện cho tỷ lệ nhóm của quần thể. Nó có thể là tập đánh giá được lấy mẫu có chủ đích để tăng độ chính xác cho nhóm nhỏ; khi tính metric tổng thể theo quần thể, cần cân nhắc trọng số phù hợp.

## 7. Đo độ bao phủ và tỷ lệ đại diện

Giả sử tập đánh giá có tỷ lệ mẫu theo nhóm \(p_g^{sample}\), còn quần thể mục tiêu có tỷ lệ \(p_g^{population}\). Có thể xem tỷ số đại diện:

$$
R_g=\frac{p_g^{sample}}{p_g^{population}}.
$$

Diễn giải:

- \(R_g=1\): tỷ lệ mẫu bằng tỷ lệ quần thể.
- \(R_g<1\): nhóm bị thiếu đại diện theo tỷ lệ.
- \(R_g>1\): nhóm được lấy nhiều hơn tỷ lệ quần thể.

Ví dụ, mẫu đánh giá có 50% A và 50% B, trong khi quần thể mục tiêu có 70% A và 30% B:

| Nhóm | Tỷ lệ mẫu | Tỷ lệ quần thể | Tỷ số đại diện |
| --- | ---: | ---: | ---: |
| A | 50% | 70% | 0,71 |
| B | 50% | 30% | 1,67 |

Nhóm A thiếu đại diện theo tỷ lệ, còn B được lấy nhiều hơn tỷ lệ quần thể. Tuy nhiên, lấy mẫu cân bằng có thể là lựa chọn có chủ đích để ước lượng metric nhóm nhỏ chính xác hơn. Cần phân biệt mục tiêu đánh giá metric từng nhóm với mục tiêu ước lượng metric tổng thể trong quần thể.

### 7.1. Khi không biết phân phối quần thể

Nếu không có số liệu đáng tin cậy về quần thể mục tiêu, không thể khẳng định mẫu đại diện chỉ bằng cách nhìn phân phối trong dataset. Cần ghi rõ thiếu dữ liệu tham chiếu, tìm nguồn thống kê phù hợp hoặc thiết kế khảo sát bổ sung.

Không nên dùng phân phối của tập train làm chuẩn quần thể mặc định; train có thể đã bị lấy mẫu có chủ đích hoặc bị lệch từ đầu.

## 8. Nhóm giao cắt và nhóm nhỏ

Phân tích riêng từng thuộc tính có thể bỏ sót nhóm giao cắt. Ví dụ, mô hình có thể hoạt động tốt với người dùng lớn tuổi nói ngôn ngữ phổ biến và tốt với người dùng trẻ nói ngôn ngữ ít phổ biến, nhưng lại kém với người dùng lớn tuổi thuộc nhóm ngôn ngữ ít phổ biến.

Có thể phân tích giao cắt như:

- Khu vực × ngôn ngữ.
- Nhóm tuổi × loại thiết bị.
- Giới tính × khu vực, khi phù hợp và được phép.
- Nguồn dữ liệu × thời gian.

Nhưng càng chia nhỏ, cỡ mẫu mỗi nhóm càng giảm. Một tỷ lệ lỗi 0/5 không có nghĩa nhóm đó không có rủi ro; khoảng bất định rất rộng. Nên công bố số mẫu, số mẫu theo từng lớp và khoảng tin cậy cùng metric.

### 8.1. Tránh suy luận sinh thái

Không suy ra đặc điểm hoặc hành vi của từng cá nhân từ tỷ lệ trung bình của nhóm. Metric nhóm dùng để phát hiện xu hướng ở cấp nhóm, không chứng minh mọi cá nhân trong nhóm đều có cùng đặc điểm.

### 8.2. Xử lý nhóm không rõ hoặc thiếu thuộc tính

Không tự động loại bỏ mẫu thiếu thông tin nhóm. Tùy mục tiêu và quyền riêng tư, có thể báo riêng nhóm “không rõ/không khai báo”, đánh giá mức độ thiếu và xem việc thiếu thông tin có liên quan tới kết quả hay không. Việc thu thập thuộc tính nhạy cảm cần có cơ sở pháp lý, mục đích rõ ràng, bảo vệ dữ liệu và kiểm soát truy cập.

## 9. Độ bất định của metric theo nhóm

Metric nhóm là ước lượng từ một mẫu hữu hạn. Nhóm ít mẫu thường có khoảng tin cậy rộng hơn. Không nên xếp hạng nhóm chỉ dựa trên vài phần trăm chênh lệch nếu độ bất định lớn.

Với tỷ lệ nhị thức như accuracy hoặc recall, khoảng tin cậy Wilson thường ổn định hơn xấp xỉ chuẩn đơn giản, đặc biệt khi tỷ lệ gần 0 hoặc 1 và cỡ mẫu không lớn.

Gọi \(\hat p=x/n\), z là phân vị chuẩn (1,96 cho khoảng tin cậy 95%):

$$
\text{center}=
\frac{\hat p+z^2/(2n)}{1+z^2/n},
$$

$$
\text{half-width}=
\frac{z\sqrt{\hat p(1-\hat p)/n+z^2/(4n^2)}}
{1+z^2/n}.
$$

Khoảng Wilson là:

$$
[\text{center}-\text{half-width},
\text{center}+\text{half-width}].
$$

Với recall, x là TP và n là TP+FN. Với FPR, x là FP và n là FP+TN. Với precision, x là TP và n là TP+FP.

### 9.1. Chênh lệch giữa hai nhóm

Không nên kết luận hai nhóm khác nhau chỉ vì khoảng tin cậy riêng lẻ của chúng không chồng lấp hoặc có chồng lấp. Nếu câu hỏi là chênh lệch metric, hãy ước lượng trực tiếp khoảng tin cậy của chênh lệch, dùng bootstrap phù hợp với thiết kế lấy mẫu hoặc phương pháp kiểm định cho hai tỷ lệ.

### 9.2. Nhiều nhóm và nhiều metric

Nếu thử nhiều nhóm giao cắt và nhiều metric, xác suất phát hiện một chênh lệch ngẫu nhiên tăng lên. Nên xác định trước các nhóm/metric chính, phân biệt phân tích xác nhận với khám phá và cân nhắc hiệu chỉnh multiple comparisons.

## 10. Cài đặt metric theo nhóm bằng Python

Ví dụ dùng pandas và scikit-learn. Dữ liệu có các cột:

- group: nhãn nhóm.
- y_true: nhãn thật, mã hóa 0/1.
- y_pred: dự đoán nhị phân 0/1.

Hàm dưới đây tính confusion matrix và các metric cho từng nhóm, kèm khoảng tin cậy Wilson cho accuracy, precision, recall và FPR. Nếu mẫu số của metric bằng 0, kết quả được ghi NaN.

### 10.1. Hàm Wilson interval

~~~python
import numpy as np
import pandas as pd
from sklearn.metrics import confusion_matrix


def wilson_interval(successes, total, z=1.96):
    if total == 0:
        return (np.nan, np.nan)

    p = successes / total
    z2 = z * z
    denom = 1 + z2 / total
    center = (p + z2 / (2 * total)) / denom
    half = (
        z
        * np.sqrt(
            p * (1 - p) / total
            + z2 / (4 * total * total)
        )
        / denom
    )
    return center - half, center + half


def safe_rate(numerator, denominator):
    if denominator == 0:
        return np.nan
    return numerator / denominator
~~~

### 10.2. Bảng metric theo nhóm

~~~python
def group_error_report(df):
    required = {"group", "y_true", "y_pred"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Thiếu cột: {sorted(missing)}")
    if df.empty:
        raise ValueError("Tập đánh giá không được rỗng")
    if df[list(required)].isna().any().any():
        raise ValueError(
            "Cần xử lý nhãn hoặc group bị thiếu theo quy tắc đã định"
        )
    valid_labels = {0, 1}
    if not set(df["y_true"].unique()).issubset(valid_labels):
        raise ValueError("y_true phải được mã hóa bằng 0/1")
    if not set(df["y_pred"].unique()).issubset(valid_labels):
        raise ValueError("y_pred phải được mã hóa bằng 0/1")

    rows = []

    for group, part in df.groupby("group", sort=False):
        y_true = part["y_true"].to_numpy()
        y_pred = part["y_pred"].to_numpy()

        tn, fp, fn, tp = confusion_matrix(
            y_true,
            y_pred,
            labels=[0, 1],
        ).ravel()

        n = len(part)
        accuracy = safe_rate(tp + tn, n)
        precision = safe_rate(tp, tp + fp)
        recall = safe_rate(tp, tp + fn)
        fpr = safe_rate(fp, fp + tn)
        fnr = safe_rate(fn, fn + tp)

        acc_ci = wilson_interval(tp + tn, n)
        precision_ci = wilson_interval(tp, tp + fp)
        recall_ci = wilson_interval(tp, tp + fn)
        fpr_ci = wilson_interval(fp, fp + tn)

        rows.append({
            "group": group,
            "n": n,
            "positive_support": tp + fn,
            "negative_support": tn + fp,
            "TP": tp,
            "FP": fp,
            "FN": fn,
            "TN": tn,
            "accuracy": accuracy,
            "accuracy_ci_low": acc_ci[0],
            "accuracy_ci_high": acc_ci[1],
            "precision": precision,
            "precision_ci_low": precision_ci[0],
            "precision_ci_high": precision_ci[1],
            "recall": recall,
            "recall_ci_low": recall_ci[0],
            "recall_ci_high": recall_ci[1],
            "FPR": fpr,
            "FPR_ci_low": fpr_ci[0],
            "FPR_ci_high": fpr_ci[1],
            "FNR": fnr,
        })

    return pd.DataFrame(rows)


# eval_df chứa dự đoán của một mô hình trên tập đánh giá.
report = group_error_report(eval_df)
print(report.to_string(index=False))
~~~

Hàm giả định nhãn nhị phân 0/1 và group không thiếu. Nếu nhãn có kiểu khác, hãy chuẩn hóa có kiểm soát trước khi gọi hàm. Nếu dữ liệu có nhiều bản ghi của cùng người dùng hoặc thiết bị, Wilson interval ở trên không xử lý tương quan trong nhóm; cần bootstrap theo đơn vị độc lập phù hợp.

## 11. Kiểm tra tỷ lệ đại diện bằng Python

Giả sử ta có phân phối nhóm tham chiếu của quần thể mục tiêu từ một nguồn đáng tin cậy. Ví dụ dưới đây so sánh tỷ lệ trong tập đánh giá với tỷ lệ quần thể.

~~~python
import numpy as np
import pandas as pd

# Tỷ lệ nhóm trong quần thể mục tiêu, lấy từ nguồn tham chiếu phù hợp.
population_share = pd.Series({
    "A": 0.70,
    "B": 0.30,
})

if eval_df["group"].isna().any():
    raise ValueError("Cần xử lý group bị thiếu trước khi tính tỷ lệ")
if not np.isclose(population_share.sum(), 1.0):
    raise ValueError("population_share phải có tổng bằng 1")
if (population_share <= 0).any():
    raise ValueError("Các nhóm mục tiêu phải có tỷ lệ dương")

unknown_groups = set(eval_df["group"].unique()) - set(population_share.index)
if unknown_groups:
    raise ValueError(f"Nhóm chưa có tỷ lệ quần thể: {unknown_groups}")

sample_share = (
    eval_df["group"]
    .value_counts(normalize=True)
    .reindex(population_share.index, fill_value=0.0)
)

representation = pd.DataFrame({
    "sample_share": sample_share,
    "population_share": population_share,
})

representation["representation_ratio"] = (
    representation["sample_share"]
    / representation["population_share"]
)

print(representation)
~~~

Nếu một nhóm không xuất hiện trong tập đánh giá, sample_share bằng 0 và không thể ước lượng hiệu năng nhóm đó. Không được diễn giải đây là lỗi bằng 0; đó là thiếu khả năng đánh giá.

### 11.1. Trọng số để ước lượng metric tổng thể

Nếu lấy mẫu phân tầng khiến tỷ lệ nhóm trong dataset khác quần thể, có thể dùng post-stratification weight:

$$
w_g=\frac{p_g^{population}}{p_g^{sample}}.
$$

Các trọng số có thể giúp ước lượng metric tổng thể theo phân phối nhóm của quần thể khi:

- Tỷ lệ quần thể đáng tin cậy.
- Mỗi nhóm mục tiêu đều có xác suất được lấy mẫu dương.
- Trong từng nhóm, mẫu vẫn đại diện cho phần quần thể tương ứng đối với metric cần ước lượng.

Trọng số không sửa được thiếu đại diện bên trong nhóm, nhãn sai, nhóm không xuất hiện hoặc khác biệt phân phối không được mô hình hóa. Cần báo cả metric không trọng số theo nhóm và metric tổng thể có trọng số khi hai mục tiêu khác nhau.

Khi một nhóm mục tiêu không có mẫu trong tập đánh giá, không thể tính trọng số hữu hạn để khôi phục thông tin của nhóm đó. Cần thu thập mẫu bổ sung hoặc giới hạn kết luận vào các nhóm có quan sát.

Khi các điều kiện lấy mẫu phù hợp, có thể tính weighted accuracy như sau:

~~~python
if (sample_share == 0).any():
    raise ValueError("Không thể cân trọng số cho nhóm không có mẫu")

group_weights = population_share / sample_share
row_weights = eval_df["group"].map(group_weights).to_numpy()
is_correct = (
    eval_df["y_true"].to_numpy()
    == eval_df["y_pred"].to_numpy()
)
weighted_accuracy = np.average(
    is_correct.astype(float),
    weights=row_weights,
)
print("Population-weighted accuracy:", weighted_accuracy)
~~~

## 12. Thiết kế thu thập dữ liệu đại diện

### 12.1. Xác định quần thể mục tiêu

Trước khi thu thập dữ liệu, cần xác định mô hình sẽ phục vụ ai, ở đâu, trong khoảng thời gian nào, qua kênh nào và trong điều kiện nào. “Đại diện” chỉ có ý nghĩa khi gắn với một quần thể mục tiêu rõ ràng.

### 12.2. Lấy mẫu phân tầng

Nếu biết trước các nhóm quan trọng, có thể lấy mẫu phân tầng để bảo đảm mỗi nhóm có đủ mẫu. Có thể chủ động lấy nhiều mẫu hơn ở nhóm hiếm để ước lượng metric nhóm ổn định hơn.

Khi làm vậy, phải lưu xác suất lấy mẫu hoặc tỷ lệ quần thể để tính trọng số nếu cần ước lượng metric tổng thể. Không dùng mẫu cân bằng để giả định phân phối triển khai cũng cân bằng.

### 12.3. Bao phủ lớp và tình huống khó

Không chỉ cân bằng theo nhóm; cần xem mỗi nhóm có đủ mẫu dương/âm và đủ loại tình huống khó hay không. Một nhóm có 1.000 mẫu nhưng chỉ 3 mẫu dương vẫn không đủ để ước lượng recall chính xác.

### 12.4. Thu thập theo thời gian và địa điểm

Nếu hệ thống sẽ triển khai ở nhiều vùng hoặc theo thời gian, cần đánh giá trên dữ liệu từ các vùng và giai đoạn đó. Dữ liệu mới có thể thay đổi về thiết bị, hành vi, ngôn ngữ hoặc quy trình ghi nhận.

### 12.5. Chất lượng nhãn đồng đều

Quy trình gán nhãn cần được định nghĩa rõ và áp dụng nhất quán giữa các nhóm. Nếu một nhóm có nhãn khó hoặc người gán nhãn dùng tiêu chuẩn khác, metric thấp có thể phản ánh khác biệt nhãn thay vì chỉ khác biệt mô hình.

## 13. Theo dõi sau triển khai

Đánh giá theo nhóm không dừng lại ở thời điểm phát hành. Sau triển khai, phân phối người dùng và dữ liệu đầu vào có thể thay đổi.

Nên theo dõi:

- Tỷ lệ mẫu và tỷ lệ thiếu thuộc tính của từng nhóm.
- Tỷ lệ dự đoán dương/âm và phân phối score theo nhóm.
- Metric có nhãn khi nhãn thực tế được xác nhận.
- TPR, FPR, FNR, precision và calibration theo nhóm khi đủ mẫu.
- Drift theo thời gian, nguồn, khu vực hoặc thiết bị.
- Tỷ lệ mẫu nằm ngoài miền dữ liệu đã đánh giá.

Nếu nhãn đến trễ, có thể theo dõi chỉ số đầu vào và score như cảnh báo sớm, nhưng không coi đó là bằng chứng trực tiếp rằng sai số đã tăng hoặc công bằng đã giảm. Cần đánh giá lại khi có nhãn đáng tin cậy.

### 13.1. Ngưỡng cảnh báo

Ngưỡng cảnh báo nên dựa trên:

- Mức metric tối thiểu cần đạt cho từng nhóm.
- Mức chênh lệch tối đa được chấp nhận theo bối cảnh.
- Cỡ mẫu tối thiểu trước khi kết luận.
- Khoảng tin cậy và xu hướng qua nhiều kỳ.
- Mức độ nghiêm trọng của từng loại lỗi.

Không nên tự động kết luận có vấn đề chỉ vì một kỳ có dao động nhỏ; cũng không nên bỏ qua xu hướng xấu kéo dài chỉ vì metric tổng thể vẫn tốt.

## 14. Quy trình đánh giá sai số theo nhóm

1. **Xác định mục tiêu:** quần thể, quyết định mô hình hỗ trợ và hậu quả của false positive/false negative.
2. **Chọn nhóm có cơ sở:** thuộc tính hoặc điều kiện vận hành liên quan, tuân thủ yêu cầu về quyền riêng tư và sử dụng dữ liệu.
3. **Thiết kế split:** giữ test độc lập; chia theo người dùng/nhóm/thời gian khi các bản ghi có phụ thuộc.
4. **Kiểm tra đại diện:** so sánh phân phối nhóm, lớp, đặc trưng và điều kiện thu thập với quần thể mục tiêu.
5. **Tạo dự đoán:** chạy cùng pipeline trên tập đánh giá và lưu sample ID, nhãn, score, dự đoán, nhóm.
6. **Tính metric:** confusion matrix và các tỷ lệ phù hợp cho từng nhóm.
7. **Ước lượng độ bất định:** khoảng tin cậy, bootstrap theo group hoặc block nếu dữ liệu phụ thuộc.
8. **So sánh nhóm:** báo chênh lệch tuyệt đối, tỷ số khi phù hợp và cỡ mẫu/mẫu số.
9. **Điều tra nguyên nhân:** nhãn, đặc trưng, sampling, threshold, calibration, shift và optimizer.
10. **Chọn biện pháp:** bổ sung dữ liệu, cải thiện nhãn, thay đổi mô hình hoặc điều chỉnh chính sách theo mục tiêu đã xác định.
11. **Theo dõi:** giám sát theo nhóm sau triển khai và đánh giá lại theo lịch.

### 14.1. Checklist trước khi công bố kết quả

- Quần thể mục tiêu và các nhóm đã được định nghĩa?
- Có số lượng mẫu và số mẫu theo từng lớp cho mỗi nhóm?
- Metric được chọn phù hợp với chi phí sai lầm?
- Có báo confusion matrix hoặc các thành phần TP/FP/FN/TN?
- Có khoảng tin cậy hoặc mô tả độ bất định?
- Nhóm giao cắt và nhóm thiếu dữ liệu đã được xem xét?
- Tập đánh giá có đại diện cho quần thể triển khai?
- Có ghi rõ lấy mẫu phân tầng và trọng số nếu sử dụng?
- Có kiểm tra phụ thuộc theo người dùng, thiết bị hoặc thời gian?
- Có phân biệt chênh lệch thống kê với ý nghĩa thực tiễn?
- Các tiêu chí công bằng được chọn trước và phù hợp bối cảnh?
- Test có được giữ độc lập khỏi quá trình chọn mô hình?

## 15. Bài tập tự luyện

Các bài tập độc lập. Hãy tự giải trước khi xem phần tự đối chiếu.

**Bài 1 — Metric tổng thể.** Nhóm A chiếm 90% dữ liệu và có accuracy 98%; nhóm B chiếm 10% và có accuracy 70%. Tính accuracy tổng thể. Vì sao con số này chưa đủ?

**Bài 2 — Recall và FPR.** Một nhóm có TP = 72, FN = 18, FP = 20, TN = 90. Tính recall, FNR và FPR.

**Bài 3 — Chênh lệch nhóm.** Nhóm A có TPR 0,80 và nhóm B có TPR 0,75. Tính chênh lệch A − B theo điểm phần trăm.

**Bài 4 — Tỷ số đại diện.** Tỷ lệ nhóm A trong mẫu là 50%, trong quần thể là 70%. Tính representation ratio và diễn giải.

**Bài 5 — Cỡ mẫu nhỏ.** Một nhóm có recall 100% dựa trên 4 mẫu dương. Có thể kết luận mô hình phát hiện hoàn hảo nhóm đó không? Vì sao?

**Bài 6 — Tiêu chí công bằng.** Phân biệt equal opportunity và equalized odds.

**Bài 7 — Trọng số.** Khi nào post-stratification weight có thể giúp ước lượng metric tổng thể? Nêu một giới hạn của phương pháp.

**Bài 8 — Dữ liệu nhóm.** Vì sao bootstrap từng dòng có thể không phù hợp khi mỗi khách hàng có nhiều bản ghi?

**Bài 9 — Chọn hành động.** Nếu FNR của một nhóm cao, hãy nêu ít nhất ba giả thuyết cần kiểm tra trước khi quyết định thay đổi threshold hoặc thu thập thêm dữ liệu.

### Tự đối chiếu đáp án

1. Accuracy tổng thể \(=0,9\times0,98+0,1\times0,70=0,952\), tức 95,2%. Chưa đủ vì nhóm B chỉ đạt 70%; metric tổng thể bị nhóm đông chi phối.
2. Recall \(=72/(72+18)=0,80\). FNR \(=18/90=0,20\). FPR \(=20/(20+90)\approx0,182\).
3. \(0,80-0,75=0,05\), tức 5 điểm phần trăm.
4. \(R_A=0,50/0,70\approx0,714\). Nhóm A thiếu đại diện theo tỷ lệ trong mẫu so với quần thể mục tiêu.
5. Không. Bốn mẫu dương là cỡ mẫu rất nhỏ; ước lượng recall có độ bất định lớn. Cần thêm mẫu dương đại diện và báo khoảng tin cậy.
6. Equal opportunity yêu cầu TPR bằng nhau; equalized odds yêu cầu cả TPR và FPR bằng nhau giữa các nhóm.
7. Có thể dùng khi biết tỷ lệ quần thể đáng tin cậy, các nhóm đều có mặt trong mẫu và mẫu trong mỗi nhóm đại diện cho nhóm đó. Trọng số không sửa được selection bias bên trong nhóm hoặc nhóm hoàn toàn vắng mặt.
8. Các bản ghi cùng khách hàng tương quan, nên resample từng dòng giả định độc lập và thường đánh giá thấp độ bất định. Nên bootstrap theo customer ID.
9. Kiểm tra chất lượng nhãn và định nghĩa positive class; phân phối score/đặc trưng và độ đại diện của nhóm; calibration và threshold; cỡ mẫu dương; shift hoặc khác biệt điều kiện thu thập. Chỉ sau khi hiểu nguyên nhân mới chọn điều chỉnh threshold, mô hình hoặc dữ liệu.

## Ghi nhớ

Đánh giá sai số theo nhóm giúp phát hiện các loại lỗi bị metric tổng thể che khuất. Hãy tính confusion matrix, TPR, FPR, FNR, precision và accuracy riêng cho từng nhóm, đồng thời báo cỡ mẫu và độ bất định. Tính đại diện cần được đánh giá so với quần thể mục tiêu, không chỉ so với tỷ lệ trong tập train; lấy mẫu phân tầng có thể hữu ích cho metric nhóm nhưng cần trọng số khi ước lượng metric tổng thể. Các tiêu chí công bằng đo những khía cạnh khác nhau và có thể xung đột. Cần kiểm tra nhóm giao cắt, nhãn, sampling, shift và hậu quả nghiệp vụ, rồi theo dõi sai số theo nhóm sau triển khai.
