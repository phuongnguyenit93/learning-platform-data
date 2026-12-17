# Đánh giá theo lớp, phân khúc, độ khó và nhóm dữ liệu hiếm

> **Học phần:** AI_DEEP_LEARNING  
> **Chương:** Đánh giá mô hình  
> **Phạm vi:** Thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc và cách học biểu diễn dựa trên kết quả thực nghiệm.

Một mô hình có accuracy tổng thể 95% chưa chắc đã đáp ứng yêu cầu. Nếu 90% dữ liệu thuộc lớp phổ biến, mô hình luôn dự đoán lớp đó cũng có thể đạt accuracy cao nhưng bỏ sót phần lớn lớp hiếm. Một bộ phân loại ảnh có thể tốt trên ảnh đủ sáng nhưng kém ở ảnh thiếu sáng; mô hình âm thanh có thể nhận diện tốt giọng nói rõ nhưng sai nhiều với bản ghi nhiễu; mô hình dự báo chuỗi thời gian có thể tốt ở horizon gần nhưng sai lệch lớn ở horizon xa.

**Đánh giá theo lớp, phân khúc, độ khó và nhóm dữ liệu hiếm** giúp tìm ra những vùng mà chỉ số tổng thể che khuất. Thay vì chỉ hỏi “mô hình đúng bao nhiêu phần trăm?”, ta cần hỏi:

- Mô hình nhận diện từng lớp tốt đến đâu, đặc biệt lớp quan trọng hoặc hiếm?
- Hiệu quả có khác giữa các phân khúc như thiết bị, nguồn thu thập, độ dài chuỗi, điều kiện ánh sáng hay miền ngôn ngữ không?
- Khi mẫu khó hơn, lỗi tăng theo cách nào và có ổn định qua nhiều lần đánh giá không?
- Nhóm dữ liệu ít mẫu có đủ bằng chứng để kết luận hay cần thêm dữ liệu?
- Một cải thiện trung bình có đi kèm suy giảm nghiêm trọng ở nhóm cụ thể không?

Bài học trình bày quy trình từ định nghĩa slice, chọn metric, tính bất định cho nhóm hiếm đến báo cáo và kiểm tra bằng Python. Ví dụ chính dùng phân loại nhị phân và đa lớp; cuối bài mở rộng sang hồi quy, chuỗi thời gian, âm thanh, ảnh, văn bản và đồ thị.

## 1. Vì sao cần đánh giá sâu hơn chỉ số tổng thể?

### 1.1. Accuracy có thể che giấu lỗi ở lớp hiếm

Giả sử tập kiểm thử có 1.000 mẫu:

| Lớp | Số mẫu | Dự đoán đúng | Recall |
|---|---:|---:|---:|
| Sản phẩm đạt | 950 | 940 | \(940/950\approx98{,}95\%\) |
| Sản phẩm lỗi | 50 | 20 | \(20/50=40\%\) |
| **Tổng** | **1.000** | **960** | Accuracy \(=96\%\) |

Accuracy 96% trông rất cao, nhưng mô hình chỉ tìm được 40% sản phẩm lỗi. Nếu chi phí bỏ sót sản phẩm lỗi lớn, chỉ số tổng thể không đủ để quyết định triển khai.

Trong phân loại nhị phân, đặt lớp lỗi là positive:

\[
\mathrm{Recall}_{\mathrm{lỗi}}
=\frac{TP}{TP+FN}
=\frac{20}{20+30}=0{,}40.
\]

Một metric tổng thể có thể bị chi phối bởi lớp phổ biến. Vì vậy, cần báo **support** (số mẫu thật của mỗi lớp), confusion matrix và metric theo từng lớp.

### 1.2. Metric tốt trên trung bình có thể che giấu một phân khúc kém

Giả sử mô hình nhận diện lỗi trên hai camera:

| Nguồn ảnh | Số mẫu | Recall lớp lỗi |
|---|---:|---:|
| Camera A, đủ sáng | 900 | 95% |
| Camera B, thiếu sáng | 100 | 52% |

Recall tổng theo ước lượng gộp có thể vẫn cao do Camera A chiếm phần lớn. Nhưng nếu Camera B là dây chuyền có tỷ lệ lỗi cao hoặc điều kiện sử dụng quan trọng, kết quả này không thể bị bỏ qua.

Đánh giá theo phân khúc trả lời **mô hình hoạt động ở đâu và điều kiện nào làm lỗi tăng**. Nó không tự giải thích nguyên nhân; cần kiểm tra dữ liệu, nhãn, thiết bị, quy trình thu thập và tính đại diện.

### 1.3. Bốn chiều phân tích bổ sung

| Chiều phân tích | Câu hỏi | Ví dụ slice |
|---|---|---|
| **Theo lớp** | Lớp nào bị bỏ sót hoặc nhầm lẫn? | Lỗi bề mặt, lỗi hình dạng, sản phẩm đạt |
| **Theo phân khúc** | Điều kiện/nguồn nào làm hiệu quả khác nhau? | Camera, nhà máy, thiết bị, miền ngôn ngữ |
| **Theo độ khó** | Mẫu khó hơn làm metric thay đổi ra sao? | Độ nhiễu, độ mờ, độ dài, số cạnh/nút, mức thiếu dữ liệu |
| **Theo nhóm hiếm** | Nhóm ít mẫu có rủi ro lớn nào bị che khuất? | Lớp hiếm, thiết bị ít gặp, sự kiện hiếm, nhóm giao nhau |

Các chiều có thể kết hợp, ví dụ **recall lớp lỗi trên camera thiếu sáng** hoặc **MAE ở horizon 24 giờ cho nhóm thiết bị ít dữ liệu**. Tuy nhiên, số lượng tổ hợp có thể tăng rất nhanh; cần định nghĩa nhóm có lý do nghiệp vụ và tránh báo cáo quá nhiều slice không có giả thuyết.

## 2. Xây dựng quy tắc chia nhóm trước khi xem kết quả

### 2.1. Slice phải có định nghĩa rõ ràng

Một slice là tập con dữ liệu được xác định bằng quy tắc có thể tái lập. Ví dụ:

| Slice | Định nghĩa cần ghi |
|---|---|
| `camera_low_light` | Camera thuộc danh sách đã xác định và độ sáng dưới ngưỡng theo metadata/thuật toán cố định |
| `long_audio` | Thời lượng waveform lớn hơn 20 giây sau khi áp dụng quy tắc đo cố định |
| `long_text` | Số token theo tokenizer phiên bản X lớn hơn 512 |
| `long_horizon` | Horizon dự báo thuộc các mốc 24–72 bước |
| `sparse_graph` | Mật độ cạnh hoặc bậc trung bình dưới ngưỡng định nghĩa trước |
| `rare_label` | Nhãn có tần suất dưới ngưỡng trong **tập train**, không dùng tần suất test để quyết định nhóm |

Một định nghĩa tốt nêu:

1. Biến dùng để chia nhóm và nguồn biến đó.
2. Đơn vị đo, đơn vị thời gian, phiên bản tokenizer/decoder nếu có.
3. Ngưỡng, cách xử lý giá trị thiếu và quy tắc biên.
4. Thời điểm xác định quy tắc (trước khi xem metric test).
5. Mã phiên bản của hàm tạo slice.

Không nên đặt ngưỡng sau khi quan sát test chỉ để tạo một nhóm mà mô hình có kết quả nổi bật. Nếu phát hiện một vấn đề mới từ phân tích test, ghi rõ đó là **phân tích khám phá** và xác nhận trên tập đánh giá mới.

### 2.2. Phân khúc dựa trên metadata hay dự đoán?

Ưu tiên biến mô tả điều kiện dữ liệu có ý nghĩa độc lập với dự đoán: thiết bị, thời điểm, nguồn thu, độ dài, điều kiện ánh sáng, độ phân giải, loại graph hoặc domain. Các nhóm dựa trực tiếp vào confidence/loss của chính mô hình có thể hữu ích để chẩn đoán, nhưng không nên được trình bày như phân khúc độc lập mà không nói rõ cách tạo.

Ví dụ:

- **Có thể định nghĩa trước:** ảnh có độ sáng trung bình dưới ngưỡng cố định; audio có SNR dưới ngưỡng; chuỗi có tỷ lệ missing trên 20%.
- **Cần thận trọng:** “nhóm khó” được xác định là những mẫu mà chính mô hình hiện tại dự đoán sai. Đây là nhóm lỗi hậu nghiệm, không phải một phân khúc độc lập để so sánh công bằng giữa các model.
- **Có thể dùng nếu quy trình độc lập:** độ khó được ước lượng từ metadata, quy tắc chuyên gia, benchmark đã khóa hoặc một mô hình tham chiếu huấn luyện trên dữ liệu khác.

### 2.3. Không để rò rỉ giữa train, validation và test

Các slice có thể dùng để phân tích ở cả ba tập, nhưng việc **xây dựng ngưỡng/nhóm** phải tuân thủ vai trò dữ liệu:

- Thống kê tần suất lớp để định nghĩa lớp hiếm nên lấy từ train hoặc từ quy tắc nghiệp vụ đã định trước.
- Ngưỡng chuẩn hóa (mean/std), binning hoặc quantile nên fit trên train, rồi áp dụng nguyên trạng cho validation/test.
- Validation có thể dùng để chọn mô hình, ngưỡng quyết định và chính sách vận hành.
- Test chỉ dùng đánh giá cuối sau khi quy tắc lựa chọn đã khóa.

Nếu chia theo người dùng, thiết bị, phiên thu hoặc thời gian, cần đảm bảo các nhóm không bị trộn sai cách giữa các tập. Ví dụ, cùng một thiết bị có thể xuất hiện ở cả train và test nếu mục tiêu là đánh giá thiết bị đã biết; nếu mục tiêu là tổng quát hóa sang thiết bị mới, phải tách thiết bị theo group.

## 3. Đánh giá theo lớp trong phân loại

### 3.1. Confusion matrix

Với phân loại \(K\) lớp, confusion matrix \(C\) có phần tử:

\[
C_{ij}=\#\{n:y_n=i,\ \hat y_n=j\}.
\]

Hàng biểu thị **lớp thật**, cột biểu thị **lớp dự đoán**. Đường chéo là số dự đoán đúng; phần ngoài đường chéo cho biết lớp nào bị nhầm sang lớp nào.

Ví dụ ba lớp:

| Thật \ Dự đoán | Đạt | Lỗi bề mặt | Lỗi hình dạng |
|---|---:|---:|---:|
| Đạt | 80 | 8 | 2 |
| Lỗi bề mặt | 6 | 25 | 4 |
| Lỗi hình dạng | 1 | 5 | 9 |

Nhìn ma trận này, có thể thấy lỗi hình dạng thường bị dự đoán thành lỗi bề mặt nhiều hơn chiều ngược lại. Nếu hai loại lỗi có hành động xử lý khác nhau, chỉ số accuracy không diễn tả đầy đủ mức độ nhầm lẫn.

Nên báo confusion matrix dạng **số đếm** và, khi hữu ích, **chuẩn hóa theo hàng**:

\[
C^{\mathrm{row}}_{ij}
=\frac{C_{ij}}{\sum_j C_{ij}}.
\]

Chuẩn hóa theo hàng cho biết tỷ lệ dự đoán ở mỗi lớp thật; nếu một lớp không có mẫu, hàng đó không xác định và cần được đánh dấu `N/A`, không chia cho 0.

### 3.2. Precision, recall và F1 theo từng lớp

Với một lớp \(k\), xem lớp đó là positive và các lớp còn lại là negative:

\[
\mathrm{Precision}_k
=\frac{TP_k}{TP_k+FP_k},
\qquad
\mathrm{Recall}_k
=\frac{TP_k}{TP_k+FN_k}.
\]

F1:

\[
F1_k=2\cdot
\frac{\mathrm{Precision}_k\cdot\mathrm{Recall}_k}
{\mathrm{Precision}_k+\mathrm{Recall}_k}.
\]

Precision trả lời “trong các mẫu dự đoán thuộc lớp \(k\), bao nhiêu mẫu đúng?”. Recall trả lời “trong các mẫu thật thuộc lớp \(k\), mô hình tìm được bao nhiêu?”. F1 cân bằng hai đại lượng theo trung bình điều hòa.

Nếu không có dự đoán dương hoặc không có mẫu thật của một lớp, precision/recall có thể không xác định theo định nghĩa. Thư viện thường cho phép quy ước `zero_division=0` hoặc báo cảnh báo. Khi báo cáo, cần ghi quy ước và **support**, tránh hiểu giá trị 0 như bằng chứng mô hình thực sự có hiệu năng bằng 0 trong mọi điều kiện.

### 3.3. Macro, weighted và micro average

Giả sử metric theo lớp là \(m_k\), support lớp \(n_k\), tổng mẫu \(N=\sum_kn_k\).

**Macro average**:

\[
m_{\mathrm{macro}}=\frac1K\sum_{k=1}^{K}m_k.
\]

Mỗi lớp có trọng số như nhau, vì vậy lớp hiếm có tiếng nói tương đương lớp phổ biến.

**Weighted average**:

\[
m_{\mathrm{weighted}}
=\sum_{k=1}^{K}\frac{n_k}{N}m_k.
\]

Lớp có nhiều mẫu ảnh hưởng nhiều hơn; weighted phản ánh cơ cấu lớp thực tế nhưng có thể che giấu hiệu năng kém ở lớp hiếm.

**Micro average** cộng TP/FP/FN qua các lớp rồi tính metric. Với bài toán single-label multiclass và mọi mẫu có đúng một nhãn, micro precision, micro recall và micro F1 bằng accuracy (trong quy ước thông dụng). Với multilabel hoặc bài toán có nhiều nhãn trên một mẫu, quan hệ này không còn đơn giản như vậy.

| Metric | Cách tổng hợp | Câu hỏi được ưu tiên |
|---|---|---|
| Macro F1 | Trung bình F1 từng lớp | Mỗi lớp quan trọng như nhau |
| Weighted F1 | Trung bình theo support | Chất lượng trung bình theo cơ cấu lớp |
| Micro F1 | Gộp quyết định TP/FP/FN | Hiệu quả tổng hợp trên mọi quyết định |
| Per-class recall | Không gộp | Khả năng tìm được từng lớp |
| Per-class precision | Không gộp | Độ tin cậy của dự đoán từng lớp |

Không có một metric “đúng nhất” cho mọi nhiệm vụ. Nếu bỏ sót lớp lỗi nguy hiểm, recall lớp lỗi có thể là metric chính; nếu cảnh báo sai gây tốn chi phí kiểm tra, precision cũng quan trọng. Cần chọn metric theo **chi phí nghiệp vụ của từng loại lỗi**.

### 3.4. PR curve và ROC-AUC cho lớp hiếm

Với bộ phân loại nhị phân, thay đổi threshold \(t\) trên score \(s(x)\) tạo ra các cặp precision/recall:

\[
\hat y=\mathbb{1}[s(x)\ge t].
\]

**Precision–Recall curve** thường hữu ích khi positive hiếm vì nó tập trung vào trade-off giữa khả năng tìm positive và tỷ lệ false alarm trong các dự đoán positive. Average Precision (AP) tóm tắt PR curve theo quy ước nội suy/tính của thư viện.

ROC curve dùng TPR (recall) theo FPR:

\[
\mathrm{FPR}=\frac{FP}{FP+TN}.
\]

ROC-AUC đo khả năng xếp hạng positive cao hơn negative trên các threshold. Khi negative rất nhiều, FPR nhỏ vẫn có thể tương ứng số false positive lớn; vì vậy ROC-AUC cao không tự bảo đảm precision đủ tốt trong môi trường lớp hiếm.

**PR-AUC/AP phụ thuộc prevalence của positive** trong tập đánh giá. Khi so sánh hai tập có tỷ lệ positive khác nhau, cần báo prevalence và không diễn giải chênh AP như thay đổi thuần túy về năng lực mô hình.

## 4. Threshold, calibration và chi phí sai lầm

### 4.1. Threshold mặc định 0,5 không phải lựa chọn phổ quát

Với xác suất dự đoán \(p(y=1\mid x)\), threshold 0,5 tạo dự đoán positive khi \(p\ge0,5\). Nhưng nếu chi phí false negative cao hơn false positive, có thể cần threshold thấp hơn để tăng recall; nếu false positive gây chi phí lớn, có thể cần threshold cao hơn.

Một quy trình đúng:

1. Huấn luyện mô hình trên train.
2. Dùng validation để chọn threshold theo metric/chi phí đã xác định.
3. Khóa threshold cùng phiên bản model.
4. Đánh giá threshold đó trên test một lần theo protocol.
5. Theo dõi drift sau triển khai và tái đánh giá theo quy trình đã định.

Không chọn threshold bằng cách tối ưu trực tiếp trên test rồi báo metric test như đánh giá độc lập.

### 4.2. Confusion matrix có chi phí khác nhau

Giả sử:

| Kết quả | Chi phí giả định |
|---|---:|
| Bỏ sót sản phẩm lỗi (FN) | 100 |
| Cảnh báo nhầm sản phẩm đạt (FP) | 5 |
| Dự đoán đúng | 0 |

Expected cost:

\[
\mathrm{Cost}=100\cdot FN+5\cdot FP.
\]

Trong bối cảnh này, mô hình có thể chấp nhận thêm false positive để giảm false negative. F1 không trực tiếp tối ưu hàm chi phí trên; do đó nên báo cả metric truyền thống và cost theo quy tắc đã định.

### 4.3. Calibration

Một mô hình được calibration tốt khi trong các dự đoán có confidence gần 0,8, tỷ lệ đúng thực tế xấp xỉ 80% theo cách nhóm/ước lượng đã chọn. **Calibration khác discrimination**: mô hình có thể xếp hạng tốt (AUC cao) nhưng xác suất dự đoán quá tự tin.

Các phép đo thường dùng:

- Reliability diagram: chia dự đoán theo bin confidence và so confidence trung bình với accuracy thực tế.
- Brier score cho xác suất phân loại nhị phân:

\[
\mathrm{Brier}=\frac1N\sum_{i=1}^{N}(p_i-y_i)^2.
\]

- Expected Calibration Error (ECE): trung bình có trọng số theo số mẫu của chênh lệch giữa confidence trung bình và accuracy trong mỗi bin. ECE phụ thuộc cách chia bin; phải báo quy tắc binning.

Nên kiểm tra calibration theo lớp và slice quan trọng, vì mô hình có thể calibration tốt tổng thể nhưng quá tự tin trên nhóm hiếm. Với mẫu ít, ECE từng nhóm rất nhiễu; cần báo support và khoảng bất định.

## 5. Đánh giá theo phân khúc

### 5.1. Phân khúc theo nguồn, điều kiện và miền dữ liệu

Một mô hình có thể được đánh giá theo:

- **Nguồn thu thập:** camera, micro, thiết bị, dây chuyền, trung tâm dữ liệu.
- **Điều kiện môi trường:** ánh sáng, tiếng ồn, thời tiết, độ phân giải, missing rate.
- **Thuộc tính mẫu:** độ dài audio/text/sequence, kích thước ảnh, số node/edge.
- **Thời gian:** tháng, mùa, ca làm việc, giai đoạn trước/sau thay đổi quy trình.
- **Miền (domain):** ngôn ngữ, chủ đề, loại sản phẩm, loại đồ thị.

Mỗi slice cần đủ thông tin để hiểu **đó là dữ liệu gì**, số lượng mẫu, tỷ lệ lớp và cách thu thập. Một tên nhóm như `hard_cases` mà không có định nghĩa không thể tái lập.

### 5.2. So sánh metric trong slice với toàn tập

Ví dụ minh họa:

| Slice | Support | Accuracy | Recall lớp lỗi | Precision lớp lỗi |
|---|---:|---:|---:|---:|
| Toàn test | 2.000 | 94% | 82% | 78% |
| Camera A | 1.200 | 97% | 92% | 85% |
| Camera B | 500 | 91% | 75% | 70% |
| Camera C | 300 | 86% | 58% | 61% |

Kết quả cho thấy Camera C là nhóm cần điều tra. Nhưng trước khi quy kết cho điều kiện camera, hãy kiểm tra:

1. Tỷ lệ lớp lỗi và support theo camera.
2. Chất lượng/nhất quán nhãn.
3. Camera C có ảnh bị mờ hoặc độ phân giải khác không?
4. Camera C có thuộc domain chưa xuất hiện trong train?
5. Có mẫu trùng hoặc cùng sản phẩm xuất hiện ở nhiều split không?
6. Kết quả có ổn định qua nhiều lần lấy mẫu/đợt thu thập không?

Metric theo slice là **công cụ phát hiện**, không tự chứng minh quan hệ nhân quả.

### 5.3. Intersectional slices

Các yếu tố riêng lẻ có thể che giấu một nhóm giao nhau. Ví dụ:

- Camera C nhìn chung có accuracy 86%.
- Lớp lỗi nhìn chung có recall 82%.
- Nhưng **lớp lỗi trên Camera C** chỉ có recall 35%.

Đánh giá giao nhau giúp phát hiện nhóm có rủi ro cao, nhưng số nhóm tăng theo tích số chiều. Nếu có 5 camera × 4 mức sáng × 3 lớp × 4 khoảng thời gian, đã có tới 240 tổ hợp trước khi xét các chiều khác. Nhiều tổ hợp sẽ rất ít mẫu.

Chỉ nên phân tích giao nhau khi có giả thuyết hoặc rủi ro thực tế. Dùng ngưỡng support tối thiểu để đánh dấu nhóm thiếu bằng chứng, không xóa chúng khỏi báo cáo mà không giải thích.

## 6. Đánh giá theo độ khó

### 6.1. Độ khó phải được định nghĩa độc lập

“Mẫu khó” có thể có nghĩa khác nhau theo modality:

| Modality | Tín hiệu độ khó có thể dùng |
|---|---|
| Ảnh | Độ mờ, ánh sáng thấp, che khuất, kích thước vật thể, tỷ lệ vật thể trong khung |
| Âm thanh | SNR, tiếng vọng, thời lượng, chồng lấn người nói, accent/domain theo taxonomy phù hợp |
| Văn bản | Độ dài, mức hiếm token, lỗi chính tả, cấu trúc cú pháp, domain shift |
| Chuỗi thời gian | Tỷ lệ missing, nhiễu, độ dài lịch sử, horizon, biến động/chuyển chế độ |
| Đồ thị | Số node/edge, bậc nút, độ thưa, mức lệch phân phối giữa graph, độ xa nhiều hop |

Không phải mọi chỉ số đều tương đương “độ khó” theo bản chất. Ví dụ, số node lớn có thể làm chi phí tính toán tăng nhưng không nhất thiết làm bài toán phân loại khó hơn; SNR thấp thường làm audio khó nhận dạng hơn nhưng còn phụ thuộc mô hình và nội dung.

### 6.2. Chia bin độ khó

Giả sử độ sáng ảnh được chuẩn hóa về \([0,1]\), ta định nghĩa trước:

- Thấp: \(0\le b<0,25\).
- Trung bình: \(0,25\le b<0,60\).
- Cao: \(0,60\le b\le1\).

Sau đó báo metric và support trong mỗi bin. Nếu ngưỡng được lấy theo quantile, hãy fit quantile trên **train** và cố định các mốc cho validation/test; nếu dùng ngưỡng nghiệp vụ, ghi đơn vị và cách đo.

Một nhóm khó có thể rất ít mẫu. Không gộp các bin sau khi thấy kết quả chỉ để tăng support mà không ghi lại quy tắc; nếu thay định nghĩa slice, tạo phiên bản phân tích mới.

### 6.3. Đường cong hiệu năng theo độ khó

Thay vì chỉ báo ba điểm, có thể vẽ:

- Recall theo các bin SNR.
- MAE theo horizon dự báo.
- Accuracy theo độ mờ.
- F1 theo số token hoặc độ dài chuỗi.
- Metric node classification theo bậc nút.

Đường cong cho thấy hiệu năng suy giảm dần hay có một vùng ngưỡng đột ngột. Tuy nhiên, các bin có support khác nhau; nên kèm số mẫu hoặc khoảng tin cậy để tránh đọc quá mức dao động ngẫu nhiên.

## 7. Nhóm dữ liệu hiếm và độ bất định thống kê

### 7.1. Support nhỏ làm metric không ổn định

Giả sử recall của một nhóm là 80%:

- Nhóm A có 8/10 mẫu đúng: recall 80%.
- Nhóm B có 800/1.000 mẫu đúng: recall 80%.

Hai con số bằng nhau nhưng độ chắc chắn rất khác. Một lỗi thay đổi ở nhóm A làm recall đổi 10 điểm phần trăm; ở nhóm B chỉ đổi 0,1 điểm phần trăm.

Do đó, mỗi metric theo nhóm phải đi cùng:

- Support: số mẫu tổng.
- Với recall: số positive thật, tức \(TP+FN\).
- Với precision: số dự đoán positive, tức \(TP+FP\).
- Với metric tổng hợp: quy tắc tính và số quan sát hợp lệ.
- Khoảng tin cậy hoặc mô tả độ bất định khi phù hợp.

**Không chỉ báo một tỷ lệ phần trăm cho nhóm có 5 hoặc 10 mẫu** rồi xếp hạng chắc chắn.

### 7.2. Khoảng tin cậy cho tỷ lệ

Với \(k\) thành công trên \(n\) mẫu, ước lượng tỷ lệ là \(\hat p=k/n\). Khoảng Wilson thường hữu ích hơn xấp xỉ chuẩn đơn giản, nhất là khi \(n\) nhỏ hoặc tỷ lệ gần 0/1.

Với \(z\) là phân vị chuẩn tương ứng mức tin cậy:

\[
\mathrm{center}
=\frac{\hat p+\frac{z^2}{2n}}{1+\frac{z^2}{n}},
\]

\[
\mathrm{halfwidth}
=\frac{z}{1+\frac{z^2}{n}}
\sqrt{\frac{\hat p(1-\hat p)}{n}+\frac{z^2}{4n^2}}.
\]

Khoảng Wilson là \([\mathrm{center}-\mathrm{halfwidth},\ \mathrm{center}+\mathrm{halfwidth}]\), giới hạn trong \([0,1]\). Ví dụ với 8/10 thành công, khoảng 95% khá rộng; đó là cách thể hiện trung thực rằng dữ liệu chưa đủ để ước lượng chính xác.

Khoảng tin cậy không khắc phục được **bias do mẫu không đại diện**. Một nhóm chỉ gồm 10 mẫu được chọn thuận tiện có thể có khoảng Wilson tính đúng nhưng vẫn không phản ánh nhóm triển khai.

### 7.3. Bootstrap cho metric phức tạp

Với macro F1, AP, MAE hoặc metric có cấu trúc phức tạp, bootstrap có thể ước lượng khoảng bất định:

1. Lấy mẫu lại các đơn vị đánh giá có hoàn lại.
2. Tính metric trên mỗi mẫu bootstrap.
3. Lấy các phân vị (ví dụ 2,5% và 97,5%) làm khoảng percentile.

Nếu các bản ghi phụ thuộc theo sản phẩm, người dùng, thiết bị hoặc phiên, **không bootstrap từng dòng độc lập**. Hãy bootstrap theo đơn vị độc lập phù hợp (cluster bootstrap), ví dụ lấy lại thiết bị hoặc phiên thu rồi đưa toàn bộ mẫu của đơn vị đó vào. Nếu không, khoảng tin cậy có thể quá hẹp.

Với nhóm hiếm, bootstrap ngẫu nhiên có thể tạo lần lặp không có positive hoặc không có cả hai lớp, khiến metric không xác định. Có thể dùng bootstrap phân tầng để giữ số lượng mỗi lớp trong nhóm theo thiết kế, hoặc báo rõ số lần lặp hợp lệ và giới hạn của phương pháp. Bootstrap phân tầng ước lượng bất định có điều kiện trên số lượng lớp, không phản ánh bất định của prevalence.

### 7.4. Đừng xếp hạng nhóm nhỏ bằng điểm ước lượng đơn lẻ

Nếu nhóm A có recall 100% trên 4 mẫu, nhóm B có 95% trên 200 mẫu, không thể nói A tốt hơn B một cách chắc chắn. Báo support, khoảng tin cậy và cân nhắc thu thập thêm dữ liệu.

Khi có nhiều slice, xác suất xuất hiện một nhóm có metric cực đoan do ngẫu nhiên tăng lên. Cần tránh tuyên bố phát hiện hàng chục “nhóm thất bại” chỉ từ việc quét hàng nghìn tổ hợp. Nên xác định giả thuyết chính trước, đánh dấu các phân tích khám phá và xác nhận phát hiện trên dữ liệu mới.

## 8. Lớp hiếm: xử lý dữ liệu và metric

### 8.1. Đánh giá riêng lớp hiếm

Với lớp hiếm, nên báo:

- Support của lớp trong test.
- Recall, precision, F1 và confusion với từng lớp khác.
- PR curve/AP hoặc metric xếp hạng thích hợp.
- Threshold đã chọn trên validation.
- Khoảng tin cậy và số mẫu positive.
- Phân khúc mà lớp hiếm xuất hiện, nếu có đủ support.

Không chỉ dùng accuracy hoặc weighted F1. Macro F1 giúp mỗi lớp có trọng số bằng nhau, nhưng cũng có thể dao động mạnh khi lớp rất ít mẫu; phải báo kèm per-class support.

### 8.2. Tách hai câu hỏi: hiệu năng và mức độ bao phủ dữ liệu

Một lớp hiếm có thể có recall thấp vì:

1. Mô hình không học được đặc trưng của lớp.
2. Số mẫu train ít hoặc thiếu đa dạng.
3. Nhãn lớp không nhất quán.
4. Lớp chỉ xuất hiện ở một số thiết bị/domain.
5. Quy tắc chia train/test làm một subtype chỉ có trong test.

Đánh giá mô hình phải đi kèm thống kê dữ liệu theo lớp và nguồn. Nếu test có 20 mẫu lớp hiếm, không thể kết luận toàn bộ biến thể của lớp đó đều được đánh giá.

### 8.3. Không oversample test

Oversampling/undersampling có thể được dùng **trong train** theo chiến lược đã định. Không nhân bản mẫu test để làm metric có vẻ ổn định hơn; test phải giữ cơ cấu hoặc thiết kế mẫu đánh giá đã được xác định trước.

Nếu test được lấy mẫu phân tầng có chủ đích để có đủ mẫu lớp hiếm, cần báo rõ thiết kế lấy mẫu và prevalence thực tế ngoài triển khai. Các metric như precision, AP và calibration phụ thuộc prevalence; có thể cần ước lượng lại theo cơ cấu triển khai bằng phương pháp có trọng số hợp lệ.

## 9. Code Python: báo cáo theo lớp và slice

Ví dụ sử dụng scikit-learn để tính metric phân loại. Cài đặt trong môi trường học tập nếu chưa có:

~~~bash
pip install scikit-learn pandas numpy
~~~

### 9.1. Tạo báo cáo per-class

~~~python
import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)

# y_true và y_pred là ID lớp; labels phải có thứ tự cố định.
labels = [0, 1, 2]
class_names = ["đạt", "lỗi_bề_mặt", "lỗi_hình_dạng"]

y_true = np.array([0, 0, 0, 1, 1, 1, 1, 2, 2, 2])
y_pred = np.array([0, 0, 1, 1, 0, 1, 2, 2, 1, 2])

cm = confusion_matrix(y_true, y_pred, labels=labels)
report = classification_report(
    y_true,
    y_pred,
    labels=labels,
    target_names=class_names,
    output_dict=True,
    zero_division=0,
)

print("Accuracy:", accuracy_score(y_true, y_pred))
print("Macro F1:", f1_score(
    y_true, y_pred, labels=labels, average="macro", zero_division=0
))
print("Weighted F1:", f1_score(
    y_true, y_pred, labels=labels, average="weighted", zero_division=0
))
print("Confusion matrix (rows=true, columns=pred):\n", cm)
print(pd.DataFrame(report).T)
~~~

Khai báo danh sách labels cố định để lớp hiếm vẫn có hàng/cột trong confusion matrix ngay cả khi tập đánh giá không có mẫu của lớp đó. Tuy nhiên, một lớp không có support trong test **không có metric recall có ý nghĩa**; hàng toàn 0 không có nghĩa mô hình đạt hay thất bại ở lớp đó.

### 9.2. Báo cáo theo phân khúc

Giả sử mỗi mẫu có metadata camera, lighting và difficulty. Tạo một DataFrame gồm nhãn thật, dự đoán và metadata:

~~~python
from sklearn.metrics import precision_score, recall_score, f1_score

def binary_metrics_for_frame(frame, positive_label=1):
    yt = frame["y_true"].to_numpy()
    yp = frame["y_pred"].to_numpy()
    support = len(frame)
    positives = int((yt == positive_label).sum())
    predicted_positive = int((yp == positive_label).sum())

    return {
        "support": support,
        "positive_support": positives,
        "predicted_positive": predicted_positive,
        "accuracy": float((yt == yp).mean()) if support else np.nan,
        "precision": precision_score(
            yt, yp, pos_label=positive_label, zero_division=0
        ) if support else np.nan,
        "recall": recall_score(
            yt, yp, pos_label=positive_label, zero_division=0
        ) if support else np.nan,
        "f1": f1_score(
            yt, yp, pos_label=positive_label, zero_division=0
        ) if support else np.nan,
    }

def evaluate_slices(frame, slice_columns, min_support=20):
    rows = []
    for column in slice_columns:
        for value, group in frame.groupby(column, dropna=False):
            metrics = binary_metrics_for_frame(group)
            rows.append({
                "slice_dimension": column,
                "slice_value": str(value),
                **metrics,
                "status": (
                    "sufficient_for_screening"
                    if metrics["support"] >= min_support
                    else "low_support_review"
                ),
            })
    return pd.DataFrame(rows)

frame = pd.DataFrame({
    "y_true": [0, 1, 0, 1, 1, 0, 0, 1],
    "y_pred": [0, 1, 0, 0, 1, 0, 1, 1],
    "camera": ["A", "A", "A", "B", "B", "B", "C", "C"],
    "lighting": ["bright", "bright", "dim", "dim",
                 "dim", "bright", "dim", "dim"],
    "difficulty": ["easy", "hard", "easy", "hard",
                   "hard", "easy", "hard", "hard"],
})

slice_report = evaluate_slices(
    frame,
    slice_columns=["camera", "lighting", "difficulty"],
    min_support=3,
)
print(slice_report.sort_values(
    ["slice_dimension", "support"],
    ascending=[True, False],
))
~~~

Ngưỡng min_support=3 trong ví dụ chỉ để minh họa nhãn trạng thái. **Không có ngưỡng support tối thiểu phổ quát**: yêu cầu thực tế phụ thuộc metric, mức bất định chấp nhận được và rủi ro nghiệp vụ. Với recall, cần xem positive_support, không chỉ tổng support; một slice có 100 mẫu nhưng chỉ một positive vẫn có recall rất bất định.

### 9.3. Đánh giá tổ hợp lớp × phân khúc

~~~python
def per_class_recall_by_slice(frame, slice_column, labels):
    rows = []
    for slice_value, group in frame.groupby(slice_column, dropna=False):
        for label in labels:
            positives = group[group["y_true"] == label]
            support = len(positives)
            correct = int((positives["y_pred"] == label).sum())
            rows.append({
                "slice": str(slice_value),
                "class": label,
                "positive_support": support,
                "true_positive": correct,
                "recall": correct / support if support else np.nan,
            })
    return pd.DataFrame(rows)

print(per_class_recall_by_slice(frame, "camera", labels=[0, 1]))
~~~

Với tổ hợp nhiều chiều, có thể tạo cột camera_lighting bằng quy tắc đã định trước, nhưng phải ghi rõ cách xử lý giá trị thiếu và tránh sinh quá nhiều nhóm có support rất thấp.

## 10. Khoảng Wilson cho recall và precision

Đối với một tỷ lệ thành công trên \(n\) quan sát độc lập, hàm sau tính khoảng Wilson:

~~~python
import math

def wilson_interval(successes, total, z=1.96):
    if total <= 0:
        return (float("nan"), float("nan"))
    if not (0 <= successes <= total):
        raise ValueError("successes must be between 0 and total")

    p = successes / total
    z2 = z * z
    denom = 1.0 + z2 / total
    center = (p + z2 / (2.0 * total)) / denom
    half = (
        z / denom
        * math.sqrt(
            p * (1.0 - p) / total
            + z2 / (4.0 * total * total)
        )
    )
    return max(0.0, center - half), min(1.0, center + half)

print("Recall CI:", wilson_interval(8, 10))
print("Precision CI:", wilson_interval(7, 9))
~~~

Đối với recall, successes=TP, total=TP+FN. Đối với precision, successes=TP, total=TP+FP. Hai khoảng trả lời hai câu hỏi khác nhau và có thể có độ rộng khác nhau.

Wilson giả định các quan sát Bernoulli độc lập hoặc gần độc lập theo thiết kế. Nếu có nhiều ảnh của cùng sản phẩm, nhiều đoạn audio của cùng người nói hoặc nhiều cửa sổ từ cùng một chuỗi thời gian, giả định độc lập có thể sai; cần bootstrap theo cụm hoặc phương pháp suy luận phù hợp với thiết kế lấy mẫu.

## 11. Đánh giá theo độ khó và dữ liệu hiếm trong các tác vụ khác

### 11.1. Hồi quy

Với dự đoán \(\hat y_i\) và giá trị thật \(y_i\):

\[
\mathrm{MAE}=\frac1N\sum_i|y_i-\hat y_i|,
\qquad
\mathrm{RMSE}=\sqrt{\frac1N\sum_i(y_i-\hat y_i)^2}.
\]

Báo MAE/RMSE theo phân khúc, độ khó, horizon hoặc nhóm hiếm. RMSE nhạy với lỗi lớn; MAE dễ diễn giải theo đơn vị của target. MAPE có thể không xác định hoặc rất lớn khi \(y_i\) gần 0, vì vậy không dùng MAPE máy móc cho chuỗi có giá trị 0/âm.

Ví dụ dự báo nhu cầu:

| Slice | Support | MAE | RMSE |
|---|---:|---:|---:|
| Horizon 1–6 | 1.200 | 2,1 | 3,0 |
| Horizon 7–24 | 1.200 | 4,8 | 7,2 |
| Horizon 25–48 | 1.200 | 8,9 | 14,5 |

Đường lỗi theo horizon cho thấy sai số tăng dần. Không nên chỉ báo MAE gộp nếu quyết định kinh doanh phụ thuộc dự báo xa.

### 11.2. Chuỗi thời gian

Đánh giá theo forecast horizon và tần suất lấy mẫu; nhóm thiết bị/địa điểm/loại chuỗi; giai đoạn bình thường và giai đoạn biến động/sự kiện hiếm; tỷ lệ missing và chất lượng sensor; rolling-origin hoặc backtesting theo thời gian.

Không trộn các cửa sổ có thời điểm tương lai vào train nếu mục tiêu là dự báo tương lai. Các slice sự kiện hiếm phải được định nghĩa theo timestamp/metadata độc lập, không dựa vào lỗi của mô hình trên test.

### 11.3. Ảnh và âm thanh

Với ảnh, phân tích theo kích thước vật thể, độ phân giải, độ mờ, ánh sáng, góc chụp, nguồn camera và loại lỗi. Với âm thanh, phân tích theo SNR, thời lượng, sample rate, số người nói, điều kiện micro và domain. Các metric cần phù hợp tác vụ:

- Classification: per-class precision/recall/F1, PR-AUC, calibration.
- Detection: AP theo lớp, recall ở mức false positives quy định, phân tích theo kích thước vật thể.
- Segmentation: IoU/Dice theo lớp và theo kích thước vùng.
- Speech recognition: WER/CER theo nhóm độ dài, SNR và domain; cần quy tắc chuẩn hóa văn bản nhất quán.

Một WER tổng thể tốt có thể che giấu nhóm bản ghi ngắn hoặc nhiễu có WER rất cao. Với lớp hiếm trong detection/segmentation, support nên được tính theo **ảnh, đối tượng hoặc instance** theo đúng định nghĩa metric, không chỉ theo pixel.

### 11.4. Văn bản

Phân tích theo độ dài, ngôn ngữ/domain, loại nội dung, tỷ lệ token hiếm, lỗi chính tả hoặc nguồn thu thập. Với classification, dùng per-class metrics; với generation, cần metric theo tác vụ cùng đánh giá chất lượng có kiểm soát. Một metric tự động đơn lẻ không phản ánh đầy đủ tính đúng, độ an toàn hoặc tính hữu ích của văn bản sinh ra.

Nếu tokenizer thay đổi, số token và slice độ dài có thể đổi. Ghi rõ tokenizer/version và không so sánh bin length khác định nghĩa.

### 11.5. Đồ thị

Đánh giá theo graph size, số node/edge và mật độ; bậc nút (degree), loại node/edge và component; node/graph class hiếm; khoảng cách đến node train hoặc vùng cấu trúc ít được quan sát nếu định nghĩa phù hợp; domain/source của graph.

Với node classification, metric theo lớp có thể khác đáng kể giữa node bậc thấp và bậc cao. Với graph classification, đơn vị support là số graph; với link prediction, cần báo cách lấy negative samples và split cạnh. Không so sánh metric khi quy tắc negative sampling hoặc split thay đổi.

## 12. Độ khó, nhóm hiếm và lựa chọn metric: ví dụ quyết định

Giả sử một mô hình nhận diện sự cố thiết bị. Tập test có:

| Nhóm | Support | Tỷ lệ sự cố | Recall sự cố | Precision sự cố |
|---|---:|---:|---:|---:|
| Thiết bị phổ biến | 8.000 | 4% | 91% | 76% |
| Thiết bị mới | 600 | 2% | 63% | 48% |
| Điều kiện nhiễu cao | 250 | 8% | 52% | 61% |
| Sự cố hiếm loại Z | 35 | 100% lớp Z | 40% | 50% |

Các kết quả giả định gợi ý ba việc:

1. **Thiết bị mới:** kiểm tra domain shift, phân phối feature, hiệu chuẩn và dữ liệu train từ thiết bị tương tự.
2. **Nhiễu cao:** kiểm tra chất lượng sensor, pipeline tiền xử lý và metric theo mức nhiễu.
3. **Loại Z:** support 35 còn hạn chế; cần xem confusion cụ thể, khoảng bất định và thu thập thêm ví dụ đại diện trước khi đưa ra kết luận mạnh.

Không nên chỉ tăng trọng số lớp Z trong train ngay lập tức. Trước hết cần xác nhận nhãn, độ bao phủ subtype, nguồn và mục tiêu chi phí. Nếu bổ sung dữ liệu hoặc thay threshold, đánh giá lại trên một tập độc lập.

## 13. Báo cáo kết quả slice rõ ràng và có thể tái lập

### 13.1. Mẫu bảng kết quả

| Dimension | Slice | Support | Positive support | Metric chính | Khoảng bất định | Trạng thái |
|---|---|---:|---:|---:|---|---|
| Class | Lỗi bề mặt | 120 | 120 | Recall 0,88 | Wilson 95% | Đủ để rà soát |
| Camera | C | 80 | 12 | Recall 0,58 | Wilson 95% | Cần điều tra |
| Lighting | Low | 35 | 5 | Recall 0,40 | Rất rộng | Ít bằng chứng |
| Difficulty | High | 42 | 9 | F1 0,51 | Bootstrap CI | Ít bằng chứng |

Các con số ở bảng này chỉ minh họa định dạng. Báo cáo thực tế phải điền số đo đã tính từ prediction file và giữ quy tắc tính nhất quán.

### 13.2. Metadata cần ghi

- Model version/checkpoint hash.
- Dataset version, test split và manifest hash.
- Code commit, thư viện metric và phiên bản.
- Label mapping và thứ tự lớp.
- Threshold, calibration method và nguồn chọn threshold.
- Slice definition/version, ngưỡng và cách xử lý missing.
- Metric, support, positive support, khoảng tin cậy/phương pháp bootstrap.
- Ngày chạy, phần cứng nếu kết quả phụ thuộc hệ thống.

Lưu prediction-level output tối thiểu gồm sample ID, label thật, score/dự đoán, split và các metadata slice được phép. Không đưa dữ liệu nhạy cảm vào báo cáo công khai; dùng ID đã kiểm soát và phân quyền.

### 13.3. Phân biệt phân tích xác nhận và phân tích khám phá

**Phân tích xác nhận** có giả thuyết, metric chính, slice và quy tắc được định trước. Nó phù hợp cho quyết định release hoặc so sánh model chính thức.

**Phân tích khám phá** có thể rà nhiều slice để tìm lỗi mới. Nó rất hữu ích trong debug nhưng làm tăng nguy cơ phát hiện ngẫu nhiên. Ghi rõ các slice được khám phá, tránh diễn giải như kiểm định xác nhận và kiểm chứng lại trên dữ liệu mới.

## 14. So sánh hai mô hình theo cùng slice

Khi so model A và B, cần dùng **cùng sample IDs** và cùng nhãn, cùng slice definition, cùng threshold-selection protocol. Nếu model B không có prediction cho một số mẫu vì lỗi inference, không âm thầm loại các mẫu đó chỉ ở B; ghi tỷ lệ lỗi inference và quyết định cách so sánh.

### 14.1. So sánh theo cặp

Với accuracy trên cùng các mẫu, có thể xem các cặp:

- Cả A và B đúng.
- A đúng, B sai.
- A sai, B đúng.
- Cả hai sai.

Sự khác biệt chủ yếu nằm ở hai nhóm bất đồng. Kiểm định McNemar có thể phù hợp cho so sánh lỗi nhị phân theo cặp trên cùng mẫu, nhưng không thay thế phân tích theo lớp/slice và cần chú ý số cặp bất đồng nhỏ.

Với metric như F1 hoặc AP, có thể bootstrap **cùng sample IDs theo cặp**: mỗi lần lấy mẫu lại cùng chỉ số cho A và B, tính chênh lệch metric. Nếu dữ liệu có cluster, lấy mẫu cluster thay vì dòng.

### 14.2. Không so sánh model trên các tập khác nhau rồi quy kết

Nếu A được đánh giá trên test cũ và B trên test mới có nhiều mẫu dễ hơn, chênh metric không phản ánh thuần thay đổi model. Tương tự, nếu slice low_light của A được định nghĩa khác slice low_light của B, so sánh không hợp lệ.

Đối với dữ liệu thay đổi theo thời gian, có thể báo thêm temporal holdout mới để đo hiệu quả hiện tại, nhưng phải trình bày đó là một đánh giá khác với test cũ.

## 15. Sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách sửa |
|---|---|---|
| Chỉ báo accuracy tổng | Lớp phổ biến chi phối kết quả | Báo support, per-class metrics và confusion matrix |
| Chỉ báo macro F1 | Macro F1 có thể nhiễu ở lớp rất hiếm | Thêm support, recall/precision từng lớp và khoảng bất định |
| Dùng weighted F1 để kết luận lớp hiếm tốt | Weighted bị lớp phổ biến chi phối | Xem per-class và macro |
| Chọn threshold bằng test | Rò rỉ thông tin test vào lựa chọn | Chọn trên validation, khóa rồi đánh giá test |
| Chia nhóm sau khi xem test để tìm nhóm tệ | Phân tích khám phá bị trình bày như xác nhận | Ghi exploratory và xác nhận trên dữ liệu mới |
| Nhóm hiếm chỉ có vài mẫu nhưng xếp hạng chắc chắn | Ước lượng tỷ lệ có bất định lớn | Báo support/CI, thu thập thêm mẫu |
| Bootstrap từng cửa sổ chuỗi độc lập | Bỏ qua tương quan theo chuỗi/thiết bị | Bootstrap theo series/device/session |
| So metric nhóm có prevalence khác mà không ghi | Precision/AP/calibration có thể đổi theo prevalence | Báo prevalence và thiết kế lấy mẫu |
| Gộp các nhóm lỗi để đạt support tối thiểu | Có thể che mất subtype quan trọng | Giữ nhóm, đánh dấu ít bằng chứng; gộp chỉ theo lý do định trước |
| Xem độ khó dựa trên lỗi model là biến độc lập | Nhóm được định nghĩa từ chính kết quả cần đo | Dùng metadata/benchmark độc lập hoặc ghi rõ phân tích hậu nghiệm |
| So sánh model trên sample khác nhau | Chênh metric có thể do dữ liệu | Dùng cùng sample IDs và phân tích theo cặp |

## 16. Bài tập thực hành và lời giải tự đối chiếu

Các bài sau dùng dữ kiện giả định độc lập. Hãy tính và giải thích trước khi xem lời giải.

### Bài 1 — Lớp phổ biến che giấu lớp hiếm

Tập test có 900 mẫu lớp A và 100 mẫu lớp B. Mô hình dự đoán đúng 855 mẫu A và 30 mẫu B.

1. Tính accuracy tổng.
2. Tính recall của A và B.
3. Tính macro recall.
4. Vì sao accuracy không đủ để mô tả mô hình?

### Bài 2 — Macro và weighted recall

Ba lớp có support lần lượt 800, 150, 50; recall lần lượt 0,95; 0,70; 0,40.

1. Tính macro recall.
2. Tính weighted recall.
3. Metric nào phản ánh mỗi lớp quan trọng như nhau?

### Bài 3 — Precision và recall theo chi phí

Một mô hình phát hiện lỗi có \(TP=72\), \(FP=18\), \(FN=28\), \(TN=882\).

1. Tính precision, recall và F1 của lớp lỗi.
2. Với chi phí FN = 100 và FP = 5, tính cost \(100FN+5FP\).
3. Vì sao F1 không thay thế cost?

### Bài 4 — Support và bất định

Hai nhóm có recall 80%:

- Nhóm A: 8/10 positive được phát hiện.
- Nhóm B: 800/1.000 positive được phát hiện.

Giải thích vì sao không nên kết luận hai nhóm có hiệu năng chắc chắn tương đương chỉ từ tỷ lệ 80%.

### Bài 5 — Thiết kế slice độ khó

Bạn đánh giá mô hình phân loại ảnh sản phẩm. Đề xuất ba biến độ khó có thể đo độc lập với dự đoán của mô hình; định nghĩa ít nhất hai bin cho mỗi biến. Nêu cách fit ngưỡng mà không rò rỉ test.

### Bài 6 — Bootstrap có cấu trúc

Một tập audio có 10.000 đoạn nhưng chỉ 100 người nói, mỗi người có nhiều đoạn. Vì sao bootstrap từng đoạn audio có thể cho khoảng tin cậy quá hẹp? Đề xuất đơn vị bootstrap phù hợp.

### Bài 7 — Chọn threshold

Một bộ phân loại có threshold 0,5 cho recall 60%, precision 90%. Sau khi chọn threshold 0,3 trên validation, recall tăng 82%, precision giảm 78%. Bạn cần ghi những gì trước khi đánh giá test? Vì sao không chọn threshold 0,3 trực tiếp trên test?

### Bài 8 — So sánh hai mô hình

Model A và B được đánh giá trên cùng 500 sample IDs. A đúng/B sai ở 35 mẫu; A sai/B đúng ở 50 mẫu. Vì sao phân tích cặp hữu ích hơn so hai accuracy độc lập? Nêu một phương pháp suy luận có thể dùng.

### Lời giải tự đối chiếu

**Bài 1.**

- Accuracy \(=(855+30)/1000=88{,}5\%\).
- Recall A \(=855/900=95\%\); recall B \(=30/100=30\%\).
- Macro recall \(=(0{,}95+0{,}30)/2=0{,}625=62{,}5\%\).
- Accuracy bị lớp A chi phối và không phản ánh việc mô hình bỏ sót 70% lớp B.

**Bài 2.** Macro recall \(=(0{,}95+0{,}70+0{,}40)/3\approx0{,}6833\). Weighted recall \(=(800\cdot0{,}95+150\cdot0{,}70+50\cdot0{,}40)/1000=0{,}885\). Macro cho trọng số lớp bằng nhau.

**Bài 3.** Precision \(=72/(72+18)=0{,}8\). Recall \(=72/(72+28)=0{,}72\). F1 \(=2(0{,}8)(0{,}72)/(0{,}8+0{,}72)\approx0{,}7579\). Cost \(=100\cdot28+5\cdot18=2.890\). F1 cân bằng precision/recall nhưng không mã hóa trực tiếp chi phí khác nhau của FN và FP.

**Bài 4.** Một lỗi thay đổi ở nhóm A làm recall đổi 10 điểm phần trăm; ở nhóm B chỉ 0,1 điểm phần trăm. Nhóm A có khoảng bất định lớn hơn. Cần báo support và khoảng tin cậy (ví dụ Wilson), đồng thời kiểm tra mẫu có đại diện và độc lập không.

**Bài 5.** Ví dụ: độ sáng trung bình, mức mờ/blur, tỷ lệ che khuất. Định nghĩa bằng thuật toán/version cố định và ngưỡng fit trên train hoặc quy tắc nghiệp vụ; áp nguyên ngưỡng cho validation/test. Không chọn bin sau khi nhìn test.

**Bài 6.** Các đoạn của cùng người nói có tương quan, không độc lập. Bootstrap từng đoạn coi 10.000 đoạn như 10.000 đơn vị độc lập, có thể làm CI quá hẹp. Bootstrap theo người nói (cluster bootstrap), lấy người nói rồi lấy tất cả đoạn thuộc họ.

**Bài 7.** Ghi threshold, nguồn chọn (validation), metric/chi phí mục tiêu, phiên bản model, prevalence và quy tắc xử lý score. Khóa threshold 0,3 trước test; chọn trực tiếp trên test khiến test tham gia lựa chọn và kết quả bị thiên lệch lạc quan.

**Bài 8.** Cùng mẫu cho phép tập trung vào bất đồng: B sửa 50 lỗi của A nhưng làm hỏng 35 mẫu A đúng; chênh ròng là 15 mẫu. Có thể dùng McNemar cho quyết định đúng/sai theo cặp hoặc paired bootstrap cho metric phức tạp. Cần xem thêm slice và số lượng bất đồng theo lớp.

## 17. Checklist trước khi phát hành báo cáo đánh giá

- [ ] Metric chính và chi phí false positive/false negative được xác định trước.
- [ ] Confusion matrix có thứ tự lớp cố định, kèm support.
- [ ] Precision, recall, F1 được báo theo lớp; macro/weighted/micro được giải thích.
- [ ] Threshold được chọn trên validation và khóa trước test.
- [ ] PR-AUC/AP, ROC-AUC và calibration được dùng đúng mục tiêu; prevalence được báo.
- [ ] Slice theo nguồn, điều kiện, độ khó và nhóm hiếm có định nghĩa/version rõ ràng.
- [ ] Ngưỡng/bins được xác định độc lập với test hoặc ghi rõ phân tích khám phá.
- [ ] Mỗi slice có support tổng và support dương/âm phù hợp metric.
- [ ] Nhóm ít mẫu được đánh dấu thiếu bằng chứng, có khoảng bất định khi phù hợp.
- [ ] Bootstrap tôn trọng cluster/time dependence của dữ liệu.
- [ ] Phân tích giao nhau chỉ thực hiện khi có lý do; tránh diễn giải quá nhiều nhóm nhỏ.
- [ ] So sánh model dùng cùng sample IDs, cùng nhãn, threshold protocol và slice.
- [ ] Test không bị dùng lặp lại để chọn model, threshold hay cách chia nhóm.
- [ ] Dataset/model/code/metric/slice versions được ghi trong báo cáo.
- [ ] Kết quả theo nhóm được đối chiếu với chất lượng dữ liệu và điều kiện thu thập.

**Ghi nhớ:** đánh giá theo lớp, phân khúc, độ khó và nhóm hiếm giúp nhìn thấy rủi ro bị che khuất bởi metric tổng thể. Mỗi kết quả phải đi cùng **support, định nghĩa slice và độ bất định**; lớp hiếm không thể được đánh giá đáng tin cậy chỉ bằng một tỷ lệ phần trăm. Hãy xác định quy tắc phân nhóm trước khi xem test, chọn threshold trên validation, so sánh các model trên cùng mẫu và dùng phương pháp thống kê tôn trọng cấu trúc dữ liệu. Một báo cáo tốt không chỉ nêu mô hình đạt bao nhiêu, mà còn chỉ rõ **mô hình hoạt động tốt cho ai, trong điều kiện nào và ở đâu bằng chứng vẫn còn thiếu**.
