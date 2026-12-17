# Đánh giá chất lượng sau nén theo lớp và nhóm dữ liệu

> **Học phần:** **AI_DEEP_LEARNING** — chương **Nén mô hình**. Nén mô hình bằng lượng tử hóa, pruning hoặc knowledge distillation có thể giảm kích thước, bộ nhớ và độ trễ, nhưng mức suy giảm chất lượng không nhất thiết đồng đều. Một mô hình sau nén có thể giữ accuracy tổng thể gần như nguyên vẹn nhưng làm recall của lớp hiếm giảm mạnh, hoặc hoạt động tốt ở ảnh ban ngày nhưng thất bại trên ảnh thiếu sáng và thiết bị cũ. Vì vậy, đánh giá sau nén cần so sánh mô hình gốc và mô hình nén trên cùng mẫu, đồng thời phân rã kết quả theo lớp, nhóm dữ liệu và giao giữa lớp với nhóm. Bài học xây dựng protocol đánh giá theo cặp, lựa chọn metric phù hợp, lượng hóa degradation, ước lượng độ bất định và diễn giải trade-off giữa chất lượng với lợi ích triển khai.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao accuracy tổng thể không đủ để đánh giá mô hình sau nén.
2. Phân biệt các phương pháp quantization, pruning và knowledge distillation.
3. Thiết kế phép so sánh mô hình gốc và mô hình nén trên cùng tập mẫu.
4. Tính precision, recall, F1, support và confusion matrix theo từng lớp.
5. Đánh giá chất lượng theo nhóm như thiết bị, miền dữ liệu, điều kiện ánh sáng hoặc độ dài đầu vào.
6. Phân tích các nhóm giao nhau như lớp hiếm trong điều kiện thiếu sáng.
7. Tính chênh lệch metric trước/sau nén và diễn giải đúng chiều tốt/xấu.
8. Chọn macro, micro và weighted metrics phù hợp với mục tiêu.
9. Ước lượng confidence intervals bằng paired bootstrap theo đơn vị độc lập.
10. Phân biệt thay đổi calibration với thay đổi khả năng phân biệt lớp.
11. Đánh giá ảnh hưởng của nén đến regression, detection, segmentation và multi-label tasks.
12. Viết mã Python để lập báo cáo theo lớp, nhóm và class-by-group.
13. Xây dựng tiêu chí chấp nhận chất lượng và kiểm tra non-inferiority.
14. Kết hợp quality metrics với latency, memory, model size và energy.
15. Lưu đầy đủ model, dataset, threshold và compression provenance để tái lập.

## 2. Vì sao cần đánh giá sau nén theo lớp và nhóm?

### 2.1. Metric tổng thể có thể che giấu suy giảm

Giả sử tập test có ba lớp:

| Lớp | Số mẫu | Recall mô hình gốc | Recall sau nén |
| --- | ---: | ---: | ---: |
| Xe hơi | 800 | 0,96 | 0,95 |
| Xe buýt | 150 | 0,90 | 0,84 |
| Xe đạp | 50 | 0,82 | 0,58 |

Lớp xe hơi chiếm phần lớn dữ liệu. Accuracy tổng thể có thể chỉ giảm nhẹ, trong khi recall của xe đạp giảm 24 điểm phần trăm. Nếu xe đạp là nhóm cần phát hiện an toàn, mức suy giảm này có thể không chấp nhận được.

Accuracy gộp trả lời câu hỏi: mô hình dự đoán đúng bao nhiêu mẫu trong phân phối test hiện tại? Nó không trả lời đầy đủ:
- lớp nào bị ảnh hưởng nhiều nhất;
- nhóm người dùng/thiết bị nào bị ảnh hưởng;
- lỗi nào tăng lên sau nén;
- mô hình có còn đáp ứng yêu cầu tối thiểu cho nhóm quan trọng không.

### 2.2. Suy giảm có thể tập trung theo điều kiện dữ liệu

Nén làm thay đổi biểu diễn và ranh giới quyết định. Một thay đổi nhỏ trong trọng số có thể ít ảnh hưởng đến mẫu dễ nhưng làm đảo quyết định ở mẫu gần ranh giới.

Những nhóm có thể nhạy hơn:
- ảnh thiếu sáng, mờ hoặc độ phân giải thấp;
- âm thanh có SNR thấp hoặc micro khác;
- văn bản dài, ngôn ngữ ít dữ liệu hoặc domain mới;
- chuỗi thời gian có missing values hoặc sampling rate khác;
- đồ thị lớn, thưa hoặc có topology hiếm;
- lớp ít mẫu, nhãn nhiễu hoặc có nhiều biến thể.

Đây là các giả thuyết cần kiểm tra bằng dữ liệu. Không mặc định nhóm nào cũng sẽ suy giảm.

### 2.3. Đánh giá theo lớp và theo nhóm trả lời hai câu hỏi khác nhau

- **Theo lớp:** mô hình xử lý từng nhãn tốt đến đâu?
- **Theo nhóm:** mô hình xử lý từng điều kiện hoặc quần thể con tốt đến đâu?
- **Theo lớp × nhóm:** mô hình xử lý một lớp trong một điều kiện cụ thể tốt đến đâu?

Ví dụ, recall của lớp “xe đạp” có thể tốt trên ảnh ban ngày nhưng kém trên ảnh ban đêm. Báo riêng theo lớp và theo nhóm có thể chưa phát hiện được giao điểm này; cần bảng class-by-group.

### 2.4. Compression quality là một phần của deployment quality

Một mô hình nén chỉ có ích khi đạt đồng thời:
- chất lượng dự đoán đạt yêu cầu;
- các lớp/nhóm quan trọng không suy giảm quá giới hạn;
- kích thước và memory phù hợp;
- latency/throughput đạt mục tiêu;
- runtime và phần cứng triển khai hỗ trợ định dạng nén.

Không nên chọn mô hình chỉ vì file checkpoint nhỏ hơn.

## 3. Các phương pháp nén và nguồn gây suy giảm

### 3.1. Quantization

Quantization biểu diễn trọng số hoặc activation bằng số bit thấp hơn, ví dụ INT8 hoặc INT4 thay cho FP32.

Các cấu hình thường gặp:
- **Post-training quantization (PTQ):** lượng tử hóa sau khi huấn luyện, có thể dùng calibration data để ước lượng scale/zero-point.
- **Quantization-aware training (QAT):** mô phỏng tác động quantization trong training để mô hình thích nghi.
- **Weight-only quantization:** nén weights, activation có thể vẫn dùng dtype cao hơn.
- **Weight-and-activation quantization:** lượng tử hóa cả weights và activations.

Nguồn suy giảm:
- rounding và clipping;
- scale không phù hợp với outlier;
- calibration set thiếu đại diện;
- lớp hiếm có activation range khác;
- operator hoặc kernel runtime xử lý không giống giả định.

### 3.2. Pruning

Pruning loại bỏ tham số, kết nối, channel, head hoặc block ít quan trọng theo tiêu chí nhất định.

- **Unstructured pruning:** loại các weight riêng lẻ; sparsity có thể cao nhưng runtime không chắc nhanh hơn nếu phần cứng không hỗ trợ sparse kernels.
- **Structured pruning:** loại channel, filter, attention head hoặc block; thường dễ chuyển thành tensor nhỏ hơn nhưng có thể làm thay đổi capacity đáng kể.

Nguồn suy giảm:
- một số lớp phụ thuộc vào channel bị loại;
- nhóm hiếm cần feature yếu nhưng hữu ích;
- pruning score phản ánh loss trung bình và bỏ qua worst-group;
- fine-tuning sau pruning không đủ để phục hồi.

### 3.3. Knowledge distillation

Distillation huấn luyện student bắt chước teacher thông qua logits, probabilities, intermediate features hoặc relation losses.

Nguồn suy giảm:
- student capacity quá nhỏ;
- teacher cũng yếu ở lớp/nhóm hiếm;
- distillation objective ưu tiên phân phối phổ biến;
- temperature hoặc loss weights không phù hợp;
- student học trung bình hành vi teacher nhưng bỏ mất decision boundary ở nhóm khó.

### 3.4. Kết hợp nhiều phương pháp

Một pipeline có thể quantize sau pruning hoặc distill vào student rồi quantize. Khi nhiều bước cùng thay đổi, cần lưu từng checkpoint trung gian để biết bước nào gây suy giảm.

Đánh giá nên có:
1. mô hình gốc;
2. sau từng bước nén;
3. mô hình cuối cùng;
4. nếu có thể, ablation chỉ áp dụng từng kỹ thuật riêng.

Nếu chỉ so sánh mô hình gốc với artifact cuối, không thể quy kết nguyên nhân cho một phương pháp cụ thể.

## 4. Thiết kế protocol so sánh công bằng

### 4.1. Dùng cùng mẫu test

Mô hình gốc và mô hình nén phải dự đoán trên cùng sample IDs. Điều này cho phép so sánh paired:
- cùng nhãn thật;
- cùng preprocessing;
- cùng thứ tự lớp;
- cùng crop/window policy;
- cùng threshold policy;
- cùng loại bỏ mẫu lỗi.

Không so sánh hai metric được tính trên hai tập test khác nhau rồi coi chênh lệch là tác động của nén.

### 4.2. Khóa dữ liệu trước khi nén

Chia dữ liệu theo mục tiêu đánh giá:
- train: huấn luyện mô hình gốc hoặc student;
- validation: chọn checkpoint và cấu hình;
- calibration: chọn threshold/temperature nếu quy trình yêu cầu;
- test: đánh giá cuối cùng;
- challenge/OOD test: đánh giá các môi trường hoặc nhóm đã xác định trước.

Nếu nhiều mẫu thuộc cùng patient, speaker, user, recording, video, device hoặc time series, split theo group phù hợp để tránh leakage.

### 4.3. Không dùng test để chọn compression settings

Các lựa chọn sau phải được quyết định bằng train/validation/calibration:
- pruning ratio;
- quantization bit-width;
- calibration representative samples;
- distillation temperature;
- student architecture;
- class thresholds;
- post-compression fine-tuning schedule.

Sau khi chọn cấu hình, test dùng để báo cáo. Nếu lặp lại việc điều chỉnh theo test, test dần trở thành validation.

### 4.4. Giữ nguyên semantics của task

Trước và sau nén cần cùng:
- label mapping;
- class order;
- input normalization;
- resize/crop/tokenization;
- output decoding;
- ignore index;
- threshold hoặc quy tắc chọn nhãn.

Nếu mô hình nén có output head khác, phải ánh xạ class names rõ ràng. Không so sánh cột confusion matrix theo index nếu class order đã thay đổi.

### 4.5. Ghi nhận mẫu không hợp lệ

Quy định trước cách xử lý:
- file không đọc được;
- input thiếu modality;
- nhãn không xác định;
- model runtime error;
- timeout;
- output NaN/Inf.

Nếu mô hình nén lỗi trên một mẫu mà mô hình gốc chạy được, không nên âm thầm loại mẫu đó khỏi cả hai tập. Ghi failure rate riêng; tùy mục tiêu deployment, runtime failure có thể được tính là lỗi nghiêm trọng.

## 5. Xác định taxonomy lớp và nhóm dữ liệu

### 5.1. Class taxonomy

Lưu danh sách lớp chính thức và thứ tự:
- class ID;
- class name;
- định nghĩa nhãn;
- quan hệ hierarchy nếu có;
- lớp hiếm hoặc lớp trọng yếu;
- quy tắc xử lý unknown/other.

Không suy ra class list chỉ từ những nhãn xuất hiện trong test; một lớp không có mẫu test vẫn cần được ghi nhận là không đủ support.

### 5.2. Group taxonomy

Group là thuộc tính dùng để phân tích điều kiện hoặc quần thể con. Ví dụ:

| Modality | Group attributes gợi ý |
| --- | --- |
| Ảnh/video | camera, site, ánh sáng, độ phân giải, weather, distance |
| Âm thanh | speaker, microphone, SNR, accent, room, codec |
| Văn bản | language, source, domain, length bucket, annotator |
| Chuỗi thời gian | device, location, season, missingness, sampling rate |
| Đồ thị | source, graph size, density, degree range, topology |
| Đa phương thức | modality availability, source combination, missing modality |

Chỉ dùng metadata hợp lệ, được thu thập theo quy trình rõ ràng và phù hợp mục tiêu đánh giá. Không suy đoán group nhạy cảm từ dữ liệu nếu không có cơ sở và quyền sử dụng phù hợp.

### 5.3. Định nghĩa group trước khi xem kết quả

Chốt trước:
- cột metadata;
- category/bin boundaries;
- cách xử lý missing group;
- group nào là trọng yếu;
- minimum support để báo cáo;
- group intersection nào cần theo dõi.

Nếu thay đổi group boundaries sau khi thấy test performance, phải ghi đó là phân tích khám phá và không coi kết quả như đánh giá xác nhận độc lập.

### 5.4. Group có thể chồng lấn

Một mẫu có thể đồng thời thuộc:
- camera C;
- ảnh ban đêm;
- độ phân giải thấp;
- lớp xe đạp.

Vì vậy, group analysis không nhất thiết tạo một partition duy nhất. Có thể báo từng dimension riêng và một số intersection có ý nghĩa. Tránh tạo quá nhiều tổ hợp nhỏ đến mức không có đủ support.

## 6. Metric theo từng lớp

### 6.1. Confusion matrix

Với K lớp, confusion matrix \(C\) có:
- hàng: nhãn thật;
- cột: nhãn dự đoán.

\[
C_{ij}=\#\{n:y_n=i,\hat y_n=j\}.
\]

Từ đó:
- \(TP_k=C_{kk}\);
- \(FN_k=\sum_j C_{kj}-C_{kk}\);
- \(FP_k=\sum_i C_{ik}-C_{kk}\).

Phải ghi rõ orientation. Một số thư viện hoặc dashboard có thể hiển thị trục theo thứ tự khác.

### 6.2. Precision, recall và F1

Với lớp k:

\[
Precision_k=\frac{TP_k}{TP_k+FP_k},
\]

\[
Recall_k=\frac{TP_k}{TP_k+FN_k},
\]

\[
F1_k=2\frac{Precision_k Recall_k}
{Precision_k+Recall_k}.
\]

- Precision thấp: nhiều mẫu dự đoán là lớp k nhưng thực tế thuộc lớp khác.
- Recall thấp: nhiều mẫu thật thuộc lớp k bị bỏ sót.
- F1 kết hợp precision và recall bằng trung bình điều hòa.

Khi mẫu số bằng 0, metric cần quy ước rõ. Có thể báo 0 với warning, hoặc undefined nếu lớp không có support. Không diễn giải metric bằng 0 ở lớp không xuất hiện trong test như bằng chứng mô hình thất bại.

### 6.3. Support

Support là số mẫu có nhãn thật thuộc lớp đó:

\[
Support_k=\sum_j C_{kj}.
\]

Luôn báo support cùng metric. Recall 0,5 trên 4 mẫu có độ bất định lớn hơn recall 0,5 trên 4.000 mẫu.

### 6.4. Macro, micro và weighted average

- **Macro average:** trung bình metric giữa các lớp, mỗi lớp có trọng số như nhau.
- **Weighted average:** trung bình theo support của lớp.
- **Micro average:** cộng TP/FP/FN trước rồi tính metric; trong single-label multiclass classification, micro precision/recall/F1 thường bằng accuracy.

Macro-F1 hữu ích khi lớp hiếm quan trọng. Weighted-F1 phản ánh phân phối mẫu hiện tại. Không metric nào thay thế được bảng per-class.

### 6.5. Top-k và ranking metrics

Nếu tác vụ dùng top-k:
- top-1 accuracy;
- top-k accuracy;
- mean reciprocal rank;
- ranking metrics theo lớp.

Nén có thể giữ top-1 nhưng thay đổi xác suất hoặc thứ tự các lớp gần nhau. Chọn metric theo hành vi downstream, không chỉ theo metric quen thuộc.

### 6.6. Classwise calibration

Nếu output probability được dùng cho quyết định:
- NLL;
- Brier score;
- ECE theo confidence;
- classwise ECE;
- reliability diagram theo lớp.

Nén có thể thay đổi logit scale dù top-1 prediction ít thay đổi. Không kết luận xác suất vẫn đáng tin chỉ vì accuracy gần như giữ nguyên.

## 7. Metric theo nhóm dữ liệu

### 7.1. Group accuracy và F1

Với group g, chỉ lấy các mẫu thuộc g rồi tính metric:

\[
Accuracy_g=
\frac{\#\text{dự đoán đúng trong g}}
{\#\text{mẫu trong g}}.
\]

Có thể báo thêm:
- macro-F1 trong group;
- weighted-F1;
- precision/recall;
- NLL/ECE;
- runtime failure rate.

Nếu group có phân phối lớp khác nhau, accuracy có thể thay đổi do prevalence. Vì vậy nên xem cả group-level aggregate lẫn per-class-within-group.

### 7.2. Worst-group performance

Với metric cao hơn tốt hơn:

\[
M_{\mathrm{worst}}=\min_{g\in G}M_g.
\]

Với loss/error thấp hơn tốt hơn:

\[
L_{\mathrm{worst}}=\max_{g\in G}L_g.
\]

Worst-group giúp phát hiện nhóm yếu nhất, nhưng rất nhạy với group có ít mẫu. Luôn báo support và uncertainty.

### 7.3. Group gap

Với metric cao hơn tốt hơn:

\[
Gap_{\mathrm{group}}=
\max_g M_g-\min_g M_g.
\]

Một group gap lớn cho thấy chất lượng không đồng đều. Tuy nhiên, gap nhỏ không bảo đảm mọi group đều tốt: tất cả nhóm có thể cùng performance thấp.

### 7.4. Class-by-group metrics

Bảng này đo từng lớp trong từng nhóm. Ví dụ:

| Group | Class | Support | Recall gốc | Recall sau nén | Delta |
| --- | --- | ---: | ---: | ---: | ---: |
| Ban ngày | Xe hơi | 300 | 0,97 | 0,96 | -1 pp |
| Ban đêm | Xe hơi | 100 | 0,92 | 0,90 | -2 pp |
| Ban ngày | Xe đạp | 40 | 0,86 | 0,82 | -4 pp |
| Ban đêm | Xe đạp | 20 | 0,75 | 0,45 | -30 pp |

Ví dụ cho thấy suy giảm lớn nhất nằm ở giao giữa lớp xe đạp và ảnh ban đêm. Nếu chỉ nhìn recall xe đạp gộp hoặc accuracy ban đêm, vấn đề có thể bị che khuất.

### 7.5. Intersectional groups

Có thể kết hợp:
- class × device;
- class × site;
- language × source;
- speaker × noise condition;
- graph size × topology.

Chỉ tạo intersection khi có giả thuyết hoặc yêu cầu nghiệp vụ rõ. Nếu tạo mọi tổ hợp, phần lớn cells có thể rất nhỏ và metric không ổn định.

### 7.6. Missing metadata

Missing group không nên âm thầm bị loại. Có thể:
- tạo category UNKNOWN;
- báo tỷ lệ missing;
- đánh giá riêng nhóm thiếu metadata;
- điều tra xem missingness có liên quan tới model failure hay không.

Missingness có thể là một đặc trưng của pipeline và bản thân nó cũng có thể gây selection bias.

## 8. So sánh trước và sau nén

### 8.1. Paired evaluation

Với mỗi mẫu i, lưu:

\[
(y_i,\hat y_i^{\mathrm{base}},
\hat y_i^{\mathrm{compressed}},g_i).
\]

Hai mô hình chạy trên cùng input và label. Chênh lệch metric vì thế có thể so sánh theo cặp, giảm nhiễu do sample composition.

### 8.2. Delta metric

Định nghĩa:

\[
\Delta M=M_{\mathrm{compressed}}-M_{\mathrm{baseline}}.
\]

Với metric càng cao càng tốt:
- \(\Delta M<0\): suy giảm;
- \(\Delta M>0\): cải thiện.

Với metric càng thấp càng tốt như NLL, MAE hoặc latency:
- \(\Delta M>0\): suy giảm;
- \(\Delta M<0\): cải thiện.

Luôn ghi chiều metric. Tránh báo “delta = -3” mà không nói đó là phần trăm, điểm phần trăm hay đơn vị metric.

### 8.3. Percentage points và relative percent

Nếu accuracy giảm từ 0,90 xuống 0,87:
- giảm 0,03, tức 3 điểm phần trăm;
- relative decrease là \(0,03/0,90=3,33\%\).

Hai cách diễn đạt không giống nhau. Với recall/F1, thường nên báo delta theo percentage points và có thể thêm relative change nếu hữu ích.

### 8.4. Degradation score

Để bảng thống nhất với metric cao tốt hơn:

\[
D_g=M_g^{\mathrm{baseline}}-
M_g^{\mathrm{compressed}}.
\]

Dương nghĩa là suy giảm. Với loss/error thấp tốt hơn, dùng:

\[
D_g=L_g^{\mathrm{compressed}}-
L_g^{\mathrm{baseline}}.
\]

Không trộn hai quy ước trong cùng cột nếu không ghi rõ.

### 8.5. Ví dụ tính chênh lệch

| Metric | Baseline | Compressed | Delta compressed - baseline | Diễn giải |
| --- | ---: | ---: | ---: | --- |
| Accuracy | 0,920 | 0,910 | -0,010 | Giảm 1 pp |
| Macro-F1 | 0,880 | 0,835 | -0,045 | Giảm 4,5 pp |
| NLL | 0,240 | 0,285 | +0,045 | Xấu hơn |
| ECE | 0,035 | 0,052 | +0,017 | Calibration error tăng |
| Latency | 24 ms | 11 ms | -13 ms | Nhanh hơn |

Mô hình nén nhanh hơn nhưng macro-F1 giảm 4,5 điểm phần trăm. Quyết định chấp nhận phụ thuộc yêu cầu chất lượng theo lớp/nhóm, không thể dựa riêng vào latency.

## 9. Ví dụ thực hành: bộ phân loại phương tiện

### 9.1. Bối cảnh

Một mô hình phân loại ảnh có ba lớp:
- car;
- bus;
- bicycle.

Mô hình gốc dùng FP32. Mô hình triển khai được PTQ INT8. Test set gồm ảnh ban ngày và ban đêm, thu từ nhiều camera.

Mục tiêu:
- so sánh trên cùng test IDs;
- phát hiện lớp bị suy giảm;
- xác định nhóm điều kiện có regression;
- kiểm tra lợi ích latency/memory.

### 9.2. Kết quả theo lớp

| Class | Support | Baseline recall | INT8 recall | Delta |
| --- | ---: | ---: | ---: | ---: |
| car | 500 | 0,96 | 0,95 | -1 pp |
| bus | 120 | 0,91 | 0,84 | -7 pp |
| bicycle | 80 | 0,85 | 0,62 | -23 pp |

Macro recall baseline:

\[
(0,96+0,91+0,85)/3=0,9067.
\]

Macro recall INT8:

\[
(0,95+0,84+0,62)/3=0,8033.
\]

Chênh lệch xấp xỉ -10,34 điểm phần trăm. Mức suy giảm lớn tập trung ở bicycle; cần xem confusion matrix để biết bicycle bị nhầm thành car hay bus.

### 9.3. Kết quả theo nhóm

| Group | Support | Baseline accuracy | INT8 accuracy | Delta |
| --- | ---: | ---: | ---: | ---: |
| Day | 520 | 0,95 | 0,94 | -1 pp |
| Night | 180 | 0,84 | 0,74 | -10 pp |

Kết quả gợi ý INT8 nhạy hơn với ảnh ban đêm. Tuy nhiên, cần kiểm tra phân phối lớp theo day/night: nếu nhóm night chứa nhiều bicycle hơn, group accuracy gộp có thể phản ánh cả class composition lẫn lỗi riêng theo điều kiện.

### 9.4. Class-by-group

Tiếp tục tính recall bicycle trong day và night. Nếu recall bicycle ban đêm giảm mạnh, đó là điểm cần điều tra:
- activation outlier ở ảnh tối;
- calibration data thiếu ảnh thiếu sáng;
- preprocessing/normalization;
- quantization scale theo channel/tensor;
- chất lượng nhãn hoặc camera domain.

Không kết luận nguyên nhân chỉ từ bảng metric. Dùng error examples, activation range và quantization diagnostics để xác minh.

### 9.5. Quyết định triển khai

Giả sử yêu cầu đặt ra:
- bicycle recall không thấp hơn 0,75;
- night accuracy không giảm quá 5 pp;
- latency p95 dưới 15 ms.

INT8 đạt latency nhưng bicycle recall 0,62 và night accuracy giảm 10 pp, nên chưa đạt yêu cầu chất lượng. Có thể thử QAT, mixed precision cho layer nhạy, calibration data đại diện hơn hoặc pruning ratio thấp hơn. Cần đánh giá lại trên validation trước khi chạy final test mới.

## 10. Phân tích confusion matrix sau nén

### 10.1. So sánh từng ô

So sánh confusion matrix baseline và compressed:

\[
\Delta C_{ij}=C_{ij}^{\mathrm{compressed}}-
C_{ij}^{\mathrm{baseline}}.
\]

Các ô ngoài đường chéo tăng cho biết loại nhầm lẫn nào tăng. Ví dụ bicycle → car có thể tăng do hình dạng nhỏ hoặc ảnh tối.

### 10.2. Row-normalized confusion

Chuẩn hóa từng hàng theo support lớp thật để xem recall và phân bố lỗi:

\[
\tilde C_{ij}=
\frac{C_{ij}}{\sum_j C_{ij}}.
\]

Dùng cùng class order và cùng test samples cho cả hai mô hình. Nếu support bằng zero, row đó undefined; không điền zero rồi diễn giải như recall bằng zero.

### 10.3. Error transition

Với paired predictions, chia mẫu thành:
- đúng ở cả hai;
- đúng baseline, sai compressed;
- sai baseline, đúng compressed;
- sai ở cả hai.

Đây là cách nhìn trực tiếp tác động của nén. Nếu compressed chỉ làm sai thêm ở một lớp/nhóm, cần ưu tiên điều tra vùng đó.

### 10.4. McNemar test

Với classification paired trên cùng mẫu, McNemar test có thể kiểm tra sự bất đối xứng giữa:
- baseline đúng, compressed sai;
- baseline sai, compressed đúng.

Test này đánh giá thay đổi error pattern tổng thể trên cặp dự đoán. Nó không thay thế per-class/per-group analysis và không tự xử lý dependence giữa các mẫu cùng patient/video/device.

## 11. Độ bất định và ý nghĩa thống kê

### 11.1. Vì sao cần confidence intervals?

Metric theo lớp/nhóm phụ thuộc sample count. Một nhóm nhỏ có thể cho kết quả biến động mạnh giữa các mẫu hoặc seeds.

Báo:
- support;
- point estimate;
- confidence interval;
- số cluster độc lập;
- phương pháp bootstrap/test.

Không chỉ báo một con số lẻ như recall 0,67 trên 6 mẫu mà không nói độ bất định.

### 11.2. Paired bootstrap

Lấy mẫu lại các đơn vị độc lập, giữ cặp dự đoán baseline/compressed trên cùng sample IDs. Với mỗi bootstrap replicate:
1. sample units có replacement;
2. lấy toàn bộ mẫu thuộc unit được chọn;
3. tính metric baseline;
4. tính metric compressed;
5. lưu delta.

Khoảng percentile 2,5%–97,5% có thể dùng làm CI 95% nếu bootstrap protocol phù hợp. Với dữ liệu clustered, sample theo cluster (patient, speaker, recording, site) thay vì từng row.

### 11.3. Paired bootstrap theo lớp/nhóm

Có thể bootstrap trong từng group hoặc class×group để ước lượng delta tại vùng quan tâm. Nhưng nhóm quá nhỏ có thể không đủ số cluster độc lập để CI ổn định.

Nếu group là camera/site và chỉ có vài sites, bootstrap theo ảnh sẽ đánh giá thấp uncertainty do site-level variation.

### 11.4. Nhiều phép so sánh

Khi báo hàng chục lớp và hàng trăm groups, một vài delta lớn có thể xuất hiện do ngẫu nhiên. Cần:
- xác định primary metrics/groups trước;
- xem CI và support;
- phân biệt confirmatory với exploratory analysis;
- cân nhắc multiple-comparison correction nếu đưa ra nhiều kết luận thống kê.

Không chỉ chọn các nhóm có suy giảm lớn nhất sau khi xem test rồi khẳng định tất cả đều có ý nghĩa.

### 11.5. Non-inferiority

Nếu mục tiêu là chứng minh nén không làm giảm chất lượng quá mức cho phép, xác định margin \(\delta\) trước.

Với metric cao tốt hơn, non-inferiority yêu cầu cận dưới CI của:

\[
M_{\mathrm{compressed}}-M_{\mathrm{baseline}}
\]

lớn hơn \(-\delta\).

Có thể đặt margin riêng cho:
- overall accuracy;
- recall của lớp trọng yếu;
- worst-group metric;
- calibration;
- safety-critical outcomes.

Không chọn margin sau khi đã thấy kết quả.

## 12. Calibration và threshold sau nén

### 12.1. Quantization có thể thay đổi confidence

Dù argmax ít thay đổi, logits/probabilities có thể đổi. Vì vậy, đánh giá:
- NLL;
- Brier score;
- ECE;
- classwise calibration;
- reliability diagrams.

Nếu hệ thống ra quyết định dựa trên confidence threshold, calibration là một phần quan trọng của chất lượng sau nén.

### 12.2. Threshold policy

Với binary/multi-label tasks, threshold có thể ảnh hưởng precision/recall. Cần phân biệt:
- giữ nguyên threshold để đo tác động thuần của nén;
- hiệu chỉnh threshold trên validation để đánh giá một deployment policy mới.

Báo cả hai nếu có lý do:
1. fixed-threshold comparison;
2. validation-retuned threshold comparison.

Không chọn threshold bằng test labels.

### 12.3. Temperature scaling sau nén

Có thể fit temperature trên calibration/validation set của chính artifact nén. Temperature của mô hình gốc không mặc định phù hợp với mô hình nén.

Lưu calibration artifact gắn với:
- compressed model hash/version;
- class order;
- preprocessing;
- calibration data version;
- temperature/threshold.

### 12.4. Calibration theo group

Global calibration có thể che nhóm overconfident. Nếu downstream action có rủi ro khác nhau theo domain, báo NLL/ECE theo nhóm và lớp. Chỉ fit group-specific calibration khi có đủ dữ liệu, protocol rõ và không gây leakage.

## 13. Đánh giá theo loại tác vụ

### 13.1. Multiclass classification

Báo:
- accuracy;
- macro-F1 và weighted-F1;
- per-class precision/recall/F1/support;
- confusion matrix;
- group và class×group metrics;
- NLL/Brier/ECE nếu dùng probability.

### 13.2. Binary và multi-label classification

Báo:
- per-class/per-label precision, recall, F1;
- AUROC và AUPRC;
- threshold;
- calibration;
- group metrics.

Với lớp hiếm, AUPRC thường cung cấp góc nhìn hữu ích vì precision-recall phản ánh prevalence của positive class. Không so AUPRC giữa tập có prevalence khác nhau mà không nêu rõ phân phối.

### 13.3. Regression

Báo theo target và group:
- MAE;
- RMSE;
- median absolute error;
- bias/mean residual;
- error quantiles;
- prediction interval coverage nếu có uncertainty.

RMSE nhạy với lỗi lớn; MAE dễ diễn giải hơn. Cần xem residual theo range target và nhóm thiết bị/domain.

### 13.4. Object detection

Báo:
- mAP và AP theo class;
- AP50/AP75 nếu phù hợp;
- recall theo class;
- false positives/false negatives;
- performance theo object size;
- group theo camera, lighting, distance hoặc occlusion.

Nén có thể làm giảm localization precision ở object nhỏ dù aggregate mAP thay đổi ít.

### 13.5. Segmentation

Báo:
- mIoU;
- per-class IoU;
- Dice;
- boundary metrics;
- pixel support;
- image-level/group-level metrics.

Pixel không phải quan sát IID độc lập. Khi tính uncertainty, bootstrap theo image/patient/site thay vì bootstrap từng pixel.

### 13.6. Speech và sequence tasks

Speech:
- WER/CER;
- substitution, deletion, insertion;
- per-speaker/noise/device metrics.

Sequence forecasting:
- MAE/RMSE/SMAPE theo horizon;
- error theo entity/season/device;
- performance trên missingness hoặc drift groups.

Không chỉ báo metric gộp theo toàn bộ token/timestep nếu một recording hoặc series dài chi phối kết quả.

### 13.7. Graph tasks

Báo:
- accuracy/F1 theo class;
- metric theo graph size, density, source hoặc topology;
- performance trên graph nhỏ/lớn;
- robustness với node/edge count;
- calibration nếu dùng probability.

Graph batch size theo số graph không phản ánh đầy đủ số nodes/edges và cost; ghi resource profile cùng quality.

## 14. Chẩn đoán nguyên nhân suy giảm

### 14.1. So sánh theo compression stage

Nếu có checkpoint trung gian, lập bảng:
- FP32 baseline;
- pruned;
- fine-tuned after pruning;
- quantized;
- distilled;
- final artifact.

Từ đó xác định bước gây suy giảm và liệu fine-tuning có phục hồi được hay không.

### 14.2. Quantization diagnostics

Kiểm tra:
- activation/weight ranges;
- clipping rate;
- scale/zero-point;
- per-tensor hay per-channel quantization;
- calibration sample coverage;
- outlier channels;
- operator fallback.

Nếu một lớp suy giảm mạnh, xem activation distribution của các mẫu thuộc lớp đó. Không kết luận lớp bị ảnh hưởng do bit-width nếu chưa kiểm tra scale và runtime.

### 14.3. Pruning diagnostics

Kiểm tra:
- sparsity theo layer/channel/head;
- số channel bị loại;
- lớp/group error trước/sau;
- fine-tuning steps;
- weight/activation sensitivity.

Một pruning criterion tối ưu loss trung bình có thể bỏ qua feature quan trọng cho lớp hiếm. Có thể dùng validation group loss để đánh giá sensitivity trước khi quyết định pruning.

### 14.4. Distillation diagnostics

Kiểm tra:
- teacher/student per-class errors;
- teacher confidence ở lớp hiếm;
- distillation temperature;
- hard-label và soft-label loss weights;
- student capacity;
- data coverage của nhóm khó.

Nếu teacher sai có hệ thống ở một group, student bắt chước teacher có thể giữ nguyên hoặc khuếch đại lỗi đó.

### 14.5. Error review

Lấy các mẫu:
- baseline đúng, compressed sai;
- baseline sai, compressed đúng;
- cả hai sai;
- confidence thay đổi mạnh;
- thuộc worst class/group.

Kiểm tra có hệ thống:
- input quality;
- label correctness;
- preprocessing;
- object size/sequence length;
- quantization outliers;
- threshold;
- runtime numerical issues.

Không chỉ xem vài ví dụ đẹp rồi khái quát cho toàn bộ nhóm.

## 15. Python: báo cáo theo lớp và nhóm

### 15.1. Schema đánh giá

Tạo một DataFrame trong đó mỗi dòng là một mẫu test và có:
- sample_id;
- y_true;
- pred_baseline;
- pred_compressed;
- metadata group như device, lighting, site hoặc length_bucket.

Hai cột prediction phải đến từ cùng sample_id và cùng label mapping.

### 15.2. Metric theo lớp

~~~python
import numpy as np
import pandas as pd
from sklearn.metrics import classification_report, confusion_matrix


def per_class_report(y_true, y_pred, labels):
    report = classification_report(
        y_true,
        y_pred,
        labels=labels,
        output_dict=True,
        zero_division=0,
    )

    rows = []
    for label in labels:
        key = str(label)
        values = report.get(key, {})
        rows.append({
            "class": label,
            "precision": values.get("precision", np.nan),
            "recall": values.get("recall", np.nan),
            "f1": values.get("f1-score", np.nan),
            "support": values.get("support", 0),
        })

    return pd.DataFrame(rows)


def compare_per_class(
    frame,
    labels,
    true_column="y_true",
    baseline_column="pred_baseline",
    compressed_column="pred_compressed",
):
    baseline = per_class_report(
        frame[true_column],
        frame[baseline_column],
        labels,
    ).add_suffix("_baseline")

    compressed = per_class_report(
        frame[true_column],
        frame[compressed_column],
        labels,
    ).add_suffix("_compressed")

    result = baseline.merge(
        compressed,
        left_on="class_baseline",
        right_on="class_compressed",
    )

    result["recall_delta"] = (
        result["recall_compressed"]
        - result["recall_baseline"]
    )
    result["f1_delta"] = (
        result["f1_compressed"]
        - result["f1_baseline"]
    )

    return result


# Example:
# labels = ["car", "bus", "bicycle"]
# class_results = compare_per_class(test_predictions, labels)
~~~

Hàm dùng cùng frame nên so sánh cùng test rows. Nếu class không có support trong test, precision/recall cần được diễn giải cùng support; zero_division=0 chỉ là quy ước để tạo báo cáo, không biến lớp thiếu dữ liệu thành một ước lượng đáng tin.

### 15.3. Metric theo nhóm

~~~python
from sklearn.metrics import accuracy_score, f1_score


def metrics_by_group(
    frame,
    group_columns,
    labels,
    true_column="y_true",
    prediction_column="pred_compressed",
    min_support=1,
):
    rows = []

    for group_key, subset in frame.groupby(
        group_columns,
        dropna=False,
        observed=True,
    ):
        if not isinstance(group_key, tuple):
            group_key = (group_key,)

        row = dict(zip(group_columns, group_key))
        support = len(subset)

        row.update({
            "support": support,
            "eligible": support >= min_support,
        })

        if support >= min_support:
            row["accuracy"] = accuracy_score(
                subset[true_column],
                subset[prediction_column],
            )
            row["macro_f1"] = f1_score(
                subset[true_column],
                subset[prediction_column],
                labels=labels,
                average="macro",
                zero_division=0,
            )
            row["weighted_f1"] = f1_score(
                subset[true_column],
                subset[prediction_column],
                labels=labels,
                average="weighted",
                zero_division=0,
            )
        else:
            row.update({
                "accuracy": np.nan,
                "macro_f1": np.nan,
                "weighted_f1": np.nan,
            })

        rows.append(row)

    return pd.DataFrame(rows)


# Example:
# group_results = metrics_by_group(
#     test_predictions,
#     group_columns=["lighting", "camera_type"],
#     labels=["car", "bus", "bicycle"],
#     prediction_column="pred_compressed",
#     min_support=30,
# )
~~~

Nếu group có nhiều lớp nhưng một lớp không xuất hiện, macro-F1 với labels cố định sẽ tính lớp đó theo quy ước zero_division. Nên báo thêm class support trong từng group hoặc dùng class-by-group report để biết metric nào dựa trên dữ liệu thực sự có mặt.

### 15.4. Metric theo lớp × nhóm

~~~python
def metrics_by_class_and_group(
    frame,
    group_column,
    labels,
    true_column="y_true",
    prediction_column="pred_compressed",
    min_support=1,
):
    rows = []

    for group_value, group_frame in frame.groupby(
        group_column,
        dropna=False,
    ):
        for class_label in labels:
            subset = group_frame[
                group_frame[true_column] == class_label
            ]
            support = len(subset)

            if support == 0:
                recall = np.nan
            else:
                recall = float(
                    (subset[prediction_column] == class_label).mean()
                )

            rows.append({
                "group": group_value,
                "class": class_label,
                "support": support,
                "eligible": support >= min_support,
                "recall": recall if support >= min_support else np.nan,
            })

    return pd.DataFrame(rows)


# Example:
# class_group = metrics_by_class_and_group(
#     test_predictions,
#     group_column="lighting",
#     labels=["car", "bus", "bicycle"],
#     prediction_column="pred_compressed",
#     min_support=20,
# )
~~~

Đây là recall theo lớp trong từng group. Muốn precision/F1 classwise trong group, dùng classification_report trên từng subset và lấy hàng của class tương ứng. Không tính recall của lớp nếu subset không có ground-truth samples của lớp đó.

### 15.5. Paired cluster bootstrap cho accuracy delta

~~~python
def paired_cluster_bootstrap_accuracy(
    frame,
    cluster_column,
    true_column="y_true",
    baseline_column="pred_baseline",
    compressed_column="pred_compressed",
    n_bootstrap=2000,
    seed=0,
):
    rng = np.random.default_rng(seed)
    clusters = frame[cluster_column].dropna().unique()

    if frame[cluster_column].isna().any():
        raise ValueError("Cluster IDs must not be missing")
    if len(clusters) < 2:
        raise ValueError("Need at least two independent clusters")
    if n_bootstrap < 1:
        raise ValueError("n_bootstrap must be positive")

    observed_delta = (
        accuracy_score(frame[true_column], frame[compressed_column])
        - accuracy_score(frame[true_column], frame[baseline_column])
    )

    deltas = []
    grouped = {
        cluster: subset
        for cluster, subset in frame.groupby(cluster_column)
    }

    for _ in range(n_bootstrap):
        sampled_clusters = rng.choice(
            clusters,
            size=len(clusters),
            replace=True,
        )
        sample = pd.concat(
            [grouped[cluster] for cluster in sampled_clusters],
            ignore_index=True,
        )

        delta = (
            accuracy_score(sample[true_column], sample[compressed_column])
            - accuracy_score(sample[true_column], sample[baseline_column])
        )
        deltas.append(delta)

    lower, upper = np.quantile(deltas, [0.025, 0.975])

    return {
        "observed_delta": float(observed_delta),
        "ci_95": (float(lower), float(upper)),
        "n_clusters": int(len(clusters)),
        "n_bootstrap": int(n_bootstrap),
    }


# Cluster by patient, speaker, recording, video, device or site
# according to the independent sampling unit.
~~~

Bootstrap lấy lại cluster và giữ các dự đoán baseline/compressed đi cùng nhau. Chọn cluster theo cấu trúc phụ thuộc thật; nếu nhiều samples từ cùng patient, không bootstrap từng ảnh như thể chúng độc lập. Với group chỉ có rất ít cluster, percentile interval có thể không đáng tin và cần báo hạn chế.

## 16. Đánh giá lợi ích tài nguyên cùng chất lượng

### 16.1. Model size không đồng nghĩa runtime speed

Báo riêng:
- artifact size trên disk;
- peak resident/GPU memory;
- latency p50/p95/p99;
- throughput;
- energy/power nếu đo được;
- cold-start/load time.

Một mô hình sparse có thể nhỏ về số tham số nhưng không nhanh nếu runtime không hỗ trợ sparse kernels. INT8 có thể không tăng tốc trên phần cứng không có kernel phù hợp.

### 16.2. Đo trên phần cứng đích

Đánh giá trên đúng:
- CPU/GPU/NPU;
- runtime/compiler;
- batch size;
- thread count;
- input shape;
- quantization kernel;
- serving configuration.

Warm-up, đồng bộ thiết bị và đo đủ số lần. Báo cả median và tail latency nếu hệ thống có SLA.

### 16.3. Pareto frontier

Mỗi artifact có thể biểu diễn bằng:
- quality;
- latency;
- memory;
- size;
- energy.

Một mô hình bị dominated nếu có artifact khác vừa chất lượng cao hơn vừa dùng ít tài nguyên hơn ở các chiều quan tâm. Pareto frontier giúp chọn trade-off thay vì chỉ xếp hạng theo một scalar score.

### 16.4. Quality gates

Đặt điều kiện chấp nhận trước khi đánh giá:
- overall metric không giảm quá margin;
- recall các lớp trọng yếu đạt ngưỡng;
- worst-group metric đạt ngưỡng;
- group gap không tăng quá giới hạn;
- calibration không vượt mức sai lệch cho phép;
- runtime latency/memory đạt SLA.

Nếu một lớp hoặc nhóm có yêu cầu an toàn, không để average metric bù trừ cho vi phạm của nhóm đó.

## 17. Quy trình đánh giá sau nén

1. **Khóa baseline:** lưu checkpoint gốc, class mapping và preprocessing.
2. **Ghi compression pipeline:** phương pháp, bit-width, pruning ratio, calibration data hoặc distillation config.
3. **Khóa artifact:** hash/version của mô hình nén cuối.
4. **Khóa evaluation set:** giữ sample IDs, labels và metadata groups.
5. **Chạy paired inference:** cả hai model trên cùng inputs.
6. **Kiểm tra runtime:** lỗi, timeout, NaN/Inf và output shape.
7. **Tính overall metrics:** accuracy/F1/loss hoặc metric phù hợp task.
8. **Tính per-class metrics:** precision, recall, F1, support và confusion matrix.
9. **Tính per-group metrics:** group accuracy/F1/loss và sample counts.
10. **Tính class-by-group:** tập trung vào lớp/điều kiện quan trọng.
11. **Tính deltas:** dùng đúng chiều metric và đơn vị.
12. **Ước lượng uncertainty:** paired bootstrap hoặc test phù hợp.
13. **Đánh giá calibration:** NLL/Brier/ECE và threshold policy.
14. **Benchmark resources:** size, memory, latency, throughput và energy.
15. **Phân tích lỗi:** xem paired error transitions và compression diagnostics.
16. **Áp dụng quality gates:** chấp nhận, điều chỉnh hoặc từ chối artifact.
17. **Lưu báo cáo:** dataset, model, compression config, seeds, metrics và limitations.

### 17.1. Mẫu báo cáo sau nén

| Hạng mục | Nội dung cần ghi |
| --- | --- |
| Baseline model/version | ... |
| Compressed model/version/hash | ... |
| Compression method | PTQ/QAT/pruning/distillation/... |
| Precision/sparsity | ... |
| Dataset/test version | ... |
| Sample IDs and split protocol | ... |
| Class mapping | ... |
| Group taxonomy | ... |
| Overall metrics before/after | ... |
| Per-class precision/recall/F1/support | ... |
| Per-group metrics/support | ... |
| Class-by-group metrics | ... |
| Worst-group and group gap | ... |
| Paired delta and confidence interval | ... |
| Calibration metrics | ... |
| Runtime failure rate | ... |
| Model size/peak memory | ... |
| Latency p50/p95/p99 | ... |
| Throughput/energy | ... |
| Quality gate result | ... |
| Known limitations | ... |

## 18. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ báo accuracy tổng thể | Che suy giảm lớp hiếm | Per-class recall/F1/support |
| Chỉ báo per-class mà không có support | Metric nhóm nhỏ bị diễn giải quá mức | Báo count và CI |
| Chỉ đánh giá theo group, bỏ class×group | Bỏ sót giao điểm suy giảm | Báo intersection quan trọng |
| Baseline và compressed chạy trên test khác nhau | Chênh lệch bị nhiễu bởi sample mix | Paired sample IDs |
| Class order khác nhau | Confusion matrix và metric sai | Khóa class mapping |
| Tune compression trên test | Test leakage | Chọn bằng validation |
| Calibration set thiếu đại diện | Quantization scale kém | Dùng representative calibration data |
| Dùng weighted metric làm bằng chứng cho mọi lớp | Lớp nhỏ bị che | Báo macro và per-class |
| Bỏ mẫu runtime failure | Đánh giá quá lạc quan | Báo failure rate và quy tắc xử lý |
| Bootstrap từng frame/token độc lập | CI quá hẹp | Bootstrap theo cluster độc lập |
| Chọn group sau khi xem test | Kết luận hậu nghiệm | Khóa taxonomy trước |
| So sánh latency không warm-up | Đo startup noise | Warm-up và lặp lại |
| Dùng file size làm proxy latency | Chọn sai artifact | Benchmark trên hardware/runtime đích |
| Chỉ xem ECE | Bỏ qua NLL/Brier và classwise calibration | Báo nhiều calibration metrics |
| Threshold tune trên test | Precision/recall lạc quan | Tune trên validation |
| Không lưu compression stages | Không biết bước nào gây lỗi | Lưu intermediate artifacts |
| Group nhỏ có metric cực đoan | Worst-group thiếu ổn định | Báo support, CI và số clusters |
| Chỉ review mẫu compressed sai | Bỏ qua lỗi đã có ở baseline | Phân tích bốn trạng thái paired errors |

## 19. Bài tập và tự đối chiếu

### 19.1. Đề bài

1. Vì sao accuracy tổng thể có thể che giấu suy giảm sau nén?
2. Phân biệt quantization, pruning và knowledge distillation.
3. Một lớp có support 40 và recall giảm từ 0,85 xuống 0,60. Delta là bao nhiêu điểm phần trăm?
4. Tính macro recall từ ba lớp có recall 0,95; 0,80; 0,65.
5. Vì sao phải dùng cùng sample IDs cho baseline và compressed model?
6. Phân biệt macro-F1 và weighted-F1.
7. Group gap bằng 0 có bảo đảm chất lượng tốt không?
8. Một group có 5 mẫu và accuracy 0,4. Cần báo cáo gì trước khi kết luận?
9. Vì sao phải đánh giá class-by-group?
10. Phân biệt percentage-point decrease và relative decrease khi accuracy từ 0,90 xuống 0,87.
11. Khi nào nên bootstrap theo patient/device thay vì từng sample?
12. Non-inferiority margin phải được xác định khi nào?
13. Vì sao quantization có thể giữ accuracy nhưng làm NLL/ECE xấu đi?
14. Nếu compressed model lỗi runtime trên 2% test samples, có nên bỏ các mẫu đó khỏi so sánh không?
15. Với detection, vì sao cần AP theo class và object size?
16. Vì sao latency cần đo trên phần cứng đích?
17. Một mô hình nhanh hơn nhưng recall lớp trọng yếu thấp hơn ngưỡng. Có đạt quality gate không?
18. Đề xuất protocol paired evaluation cho mô hình audio sau INT8 quantization.

### 19.2. Tự đối chiếu

1. Lớp phổ biến có thể chi phối accuracy; mô hình có thể giảm mạnh recall lớp hiếm nhưng overall metric chỉ đổi ít. Cần per-class support/recall/F1.
2. Quantization giảm bit-width; pruning loại weight/channel/head; distillation huấn luyện student bắt chước teacher.
3. \(0,60-0,85=-0,25\), tức giảm 25 điểm phần trăm.
4. Macro recall \(=(0,95+0,80+0,65)/3=0,80\).
5. Cùng mẫu giúp loại nhiễu do khác sample composition và cho phép paired error/paired bootstrap.
6. Macro-F1 cho mỗi lớp trọng số bằng nhau; weighted-F1 trọng số theo support lớp.
7. Không. Mọi group có thể cùng chất lượng thấp; cần xem cả mức metric tuyệt đối và support.
8. Báo support, confidence interval/uncertainty, định nghĩa group và số cluster độc lập. Không khái quát từ 5 mẫu.
9. Một lớp có thể chỉ suy giảm trong điều kiện cụ thể; aggregate class và group metrics có thể che interaction.
10. Giảm 3 điểm phần trăm; relative decrease \(0,03/0,90=3,33\%\).
11. Khi samples trong cùng patient/device/recording/video phụ thuộc; bootstrap từng row sẽ đánh giá thấp uncertainty.
12. Trước khi xem kết quả test, dựa trên yêu cầu nghiệp vụ/safety và mức suy giảm chấp nhận được.
13. Quantization thay đổi logits/probabilities nhưng có thể không đổi argmax. NLL/ECE nhạy với probability/confidence, trong khi accuracy chỉ xét nhãn top-1.
14. Không nên âm thầm loại. Báo runtime failure rate; theo mục tiêu deployment có thể tính failure như lỗi hoặc đánh giá riêng với quy tắc đã định trước.
15. Object nhỏ thường nhạy với quantization/resolution; AP theo class và size cho biết nhóm nào mất detection/localization.
16. Kernel, compiler, memory bandwidth và hardware support quyết định tốc độ thực; artifact size không đủ dự báo latency.
17. Không. Quality gate của lớp trọng yếu là điều kiện bắt buộc; latency tốt không bù được vi phạm chất lượng.
18. Khóa test recordings và speaker/device groups; chạy FP32 và INT8 trên cùng clips; báo WER/CER, substitution/deletion/insertion theo speaker/noise/SNR/device, paired cluster bootstrap theo recording hoặc speaker, runtime/latency và calibration nếu dùng confidence; tune quantization/calibration trên validation riêng.

## 20. Checklist đánh giá chất lượng sau nén

- [ ] Đã khóa baseline checkpoint và compressed artifact version/hash.
- [ ] Đã ghi rõ quantization, pruning, distillation hoặc pipeline kết hợp.
- [ ] Đã khóa dataset, sample IDs, split và preprocessing.
- [ ] Đã xác minh class mapping và output semantics giống nhau.
- [ ] Đã định nghĩa class taxonomy và group taxonomy trước khi xem test.
- [ ] Đã chạy hai model trên cùng test samples.
- [ ] Đã ghi runtime errors, timeout và non-finite outputs.
- [ ] Đã báo overall metrics và per-class precision/recall/F1/support.
- [ ] Đã kiểm tra confusion matrices và paired error transitions.
- [ ] Đã báo per-group metrics cùng support.
- [ ] Đã báo class-by-group cho nhóm quan trọng.
- [ ] Đã tính worst-group và group gap.
- [ ] Đã diễn giải delta theo đúng chiều và đơn vị.
- [ ] Đã tính confidence intervals theo đơn vị độc lập.
- [ ] Đã kiểm tra calibration và threshold policy.
- [ ] Đã đánh giá metric đặc thù task như AP, IoU, WER hoặc MAE.
- [ ] Đã benchmark latency/memory/throughput trên hardware đích.
- [ ] Đã xác định quality gates và non-inferiority margins trước test.
- [ ] Đã lưu compression stages, config, calibration data và seeds.
- [ ] Đã ghi limitations và các nhóm chưa đủ support.

**Kết luận:** Đánh giá mô hình sau nén cần so sánh baseline và compressed artifact trên cùng mẫu, sau đó phân rã chất lượng theo lớp, nhóm và các giao điểm quan trọng. Per-class metrics cho biết lớp nào bị ảnh hưởng; group metrics cho biết điều kiện nào làm hiệu suất suy giảm; class-by-group giúp tìm nơi hai yếu tố kết hợp gây lỗi. Support và confidence intervals là bắt buộc để diễn giải nhóm nhỏ. Chỉ chấp nhận artifact khi chất lượng theo các lớp/nhóm trọng yếu đạt ngưỡng đồng thời lợi ích về kích thước, memory và latency được đo trên phần cứng triển khai.
