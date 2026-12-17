# Đánh giá theo phân khúc, lớp hiếm và nhóm dữ liệu khó

Trong mô-đun **AI_MACHINE_LEARNING**, một mô hình có metric tổng thể cao vẫn có thể thất bại ở một lớp hiếm, một khu vực mới, một loại thiết bị cũ hoặc một nhóm trường hợp có chi phí sai lầm lớn. Vì vậy, đánh giá mô hình không nên dừng ở một con số tổng hợp. Cần xem mô hình hoạt động ra sao trên các **phân khúc (segments)**, **lớp hiếm (rare classes)** và **nhóm dữ liệu khó (hard slices)** có ý nghĩa với mục tiêu triển khai.

Đánh giá theo phân khúc giúp phát hiện những vùng mà lỗi tập trung, xác định mức độ không đồng đều của chất lượng dự đoán và ưu tiên công việc cải thiện. Tuy nhiên, số mẫu trong từng nhóm có thể rất khác nhau. Một nhóm có recall 50% trên 4 mẫu không mang cùng mức bằng chứng với nhóm có recall 50% trên 4.000 mẫu. Cần đọc metric cùng support, khoảng bất định, định nghĩa nhóm, cách lấy mẫu và tác động nghiệp vụ.

Bài thuộc chương **Đánh giá mô hình**, tập trung vào đánh giá theo phân khúc, lớp hiếm và nhóm dữ liệu khó. Người học sẽ xây dựng phân tích slice, chọn metric phù hợp cho mất cân bằng, kiểm tra độ tin cậy của kết quả ở nhóm nhỏ, tìm lỗi có tính hệ thống, thiết kế quy trình ưu tiên cải thiện và theo dõi chất lượng theo thời gian.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Giải thích vì sao metric tổng thể có thể che giấu lỗi ở nhóm dữ liệu cụ thể.
2. Phân biệt phân khúc nghiệp vụ, lớp mục tiêu và nhóm dữ liệu khó.
3. Xác định slice có ý nghĩa trước khi xem kết quả để hạn chế phân tích tùy tiện.
4. Chọn precision, recall, F1, specificity, PR-AUC, calibration và metric phù hợp theo mục tiêu.
5. Giải thích khác biệt giữa micro, macro và weighted averaging.
6. Đọc confusion matrix và support của từng lớp/nhóm.
7. Đánh giá bất định của metric khi nhóm có ít mẫu.
8. Phân tích lỗi theo đặc trưng, thời gian, nguồn dữ liệu và giao điểm giữa các nhóm.
9. Tránh leakage, selection bias và kết luận quá mức khi so sánh nhiều slice.
10. Đề xuất cách thu thập dữ liệu, điều chỉnh mô hình và giám sát theo nhóm sau triển khai.

## 2. Vì sao cần đánh giá theo phân khúc?

Một metric tổng thể tóm tắt hiệu quả trên toàn bộ tập đánh giá. Nó hữu ích để theo dõi một mục tiêu chung, nhưng có thể bị chi phối bởi nhóm đông mẫu và không phản ánh những trường hợp ít gặp.

Ví dụ, hệ thống phân loại yêu cầu hỗ trợ có ba lớp:

- Tài khoản: 8.000 mẫu;
- Thanh toán: 1.700 mẫu;
- Gian lận: 300 mẫu.

Nếu mô hình dự đoán tốt hai lớp đầu nhưng bỏ sót phần lớn gian lận, accuracy tổng thể vẫn có thể cao vì lớp gian lận chiếm tỷ trọng nhỏ. Với nghiệp vụ phát hiện gian lận, bỏ sót lớp này có thể gây thiệt hại lớn.

### 2.1. Metric tổng thể trả lời câu hỏi nào?

Metric tổng thể trả lời câu hỏi như: “Trên phân phối đánh giá hiện tại, hiệu quả trung bình của mô hình là bao nhiêu?”. Nó thường phù hợp khi:

- Phân phối đánh giá đại diện cho quần thể triển khai;
- Chi phí sai lầm tương đối đồng nhất hoặc đã được phản ánh trong metric;
- Không có nhóm nào cần một ngưỡng chất lượng riêng;
- Mục tiêu là so sánh mô hình ở mức tổng quát.

Nếu chi phí bỏ sót khác nhau giữa các lớp, hoặc hệ thống phục vụ nhiều nhóm có phân phối khác nhau, metric tổng thể cần được bổ sung bằng phân tích theo lớp và phân khúc.

### 2.2. Một mô hình có thể tốt ở nhóm này và kém ở nhóm khác

Hiệu quả có thể khác nhau vì:

- Nhóm có ít mẫu huấn luyện;
- Nhãn của nhóm đó khó hoặc thiếu nhất quán;
- Đặc trưng có chất lượng khác nhau giữa nguồn dữ liệu;
- Nhóm xuất hiện ở thời gian hoặc môi trường chưa có trong train;
- Nhóm có tỷ lệ lớp khác;
- Mô hình dùng ngưỡng quyết định chưa phù hợp;
- Dữ liệu của nhóm có nhiều trường hợp biên, thiếu hoặc nhiễu.

Đánh giá theo slice giúp chuyển câu hỏi từ “mô hình có tốt không?” thành “mô hình đang tốt với ai, trong điều kiện nào và thất bại ở đâu?”.

### 2.3. Không phải mọi chênh lệch đều là lỗi mô hình

Một nhóm có metric thấp có thể do:

- Chất lượng nhãn thấp hơn;
- Định nghĩa target không đồng nhất;
- Nhóm có độ khó nội tại cao hơn;
- Tập đánh giá nhỏ và metric dao động;
- Phân phối nhóm trong test khác triển khai;
- Dữ liệu bị lọc hoặc gán nhãn theo cơ chế khác.

Cần kiểm tra nguồn gốc dữ liệu, định nghĩa và độ bất định trước khi quy kết nguyên nhân cho thuật toán.

## 3. Phân biệt lớp, phân khúc và nhóm dữ liệu khó

Ba khái niệm này có liên quan nhưng không đồng nhất.

### 3.1. Lớp (class)

Lớp là giá trị của biến mục tiêu trong bài toán phân loại. Ví dụ: bình thường, lỗi thanh toán, gian lận; hoặc loại hoa, loại bệnh, chủ đề văn bản.

Đánh giá theo lớp thường dùng confusion matrix, precision, recall, F1, support và các chỉ số one-vs-rest.

### 3.2. Phân khúc (segment)

Phân khúc là nhóm mẫu được xác định bằng thuộc tính nghiệp vụ hoặc bối cảnh. Ví dụ:

- Khách hàng mới và khách hàng hiện hữu;
- Thành thị và nông thôn;
- Thiết bị di động và máy tính;
- Kênh bán hàng trực tuyến và tại cửa hàng;
- Đơn hàng giá trị thấp và giá trị cao;
- Nhóm thời gian trước/sau một thay đổi chính sách.

Một phân khúc có thể chứa nhiều lớp mục tiêu. Có thể đánh giá cùng một metric trên từng phân khúc để xem hiệu quả giữa các nhóm có khác nhau không.

### 3.3. Nhóm dữ liệu khó (hard slice)

Hard slice là tập con có đặc điểm khiến mô hình dễ mắc lỗi hoặc có chi phí sai lầm cao. Nó có thể được xác định từ:

- Lỗi lặp lại trong error analysis;
- Dữ liệu thiếu hoặc chất lượng ảnh thấp;
- Văn bản ngắn, viết tắt hoặc đa ngôn ngữ;
- Trường hợp hiếm, biên hoặc mơ hồ;
- Nhãn có bất đồng giữa chuyên gia;
- Điều kiện vận hành bất thường;
- Mẫu mà nhiều mô hình độc lập cùng dự đoán sai.

Hard slice có thể giao với phân khúc nghiệp vụ hoặc lớp hiếm. Không nên định nghĩa hard slice chỉ bằng việc “mô hình hiện tại dự đoán sai” rồi dùng chính tập đó làm bằng chứng đánh giá độc lập; cần giữ một tập kiểm tra riêng hoặc quy tắc tạo slice có thể tái lập.

### 3.4. Ví dụ phân loại slice

| Loại slice | Quy tắc ví dụ | Câu hỏi đánh giá |
|---|---|---|
| Theo lớp | Target = gian lận | Recall lớp gian lận là bao nhiêu? |
| Theo người dùng | Khách hàng mới | Mô hình có cần lịch sử mà nhóm này chưa có không? |
| Theo nguồn | Ảnh từ camera cửa hàng B | Chất lượng ảnh nguồn B có làm giảm recall? |
| Theo thời gian | Các tuần sau cập nhật sản phẩm | Có drift sau thay đổi không? |
| Theo chất lượng | Ảnh mờ hoặc thiếu sáng | Mô hình có chịu được điều kiện khó không? |
| Theo độ dài | Văn bản dưới 5 từ | Mô hình có thiếu ngữ cảnh không? |
| Theo giao điểm | Khách mới × khu vực nông thôn | Có lỗi tập trung ở giao điểm này không? |

## 4. Thiết kế slice có ý nghĩa

Phân tích slice dễ tạo ra rất nhiều nhóm. Nếu liên tục thử hàng trăm quy tắc rồi chỉ báo cáo nhóm có metric thấp nhất, ta có thể tìm thấy chênh lệch ngẫu nhiên.

### 4.1. Bắt đầu từ câu hỏi nghiệp vụ

Trước khi tính metric, xác định:

- Quyết định nào sẽ được đưa ra dựa trên kết quả?
- Nhóm nào có chi phí sai lầm khác biệt?
- Nhóm nào có thể thiếu đại diện trong train?
- Nhóm nào tương ứng với môi trường triển khai?
- Nhóm nào cần được bảo vệ hoặc theo dõi riêng?
- Dữ liệu nào có sẵn tại thời điểm dự đoán?

Một slice hữu ích cần có định nghĩa rõ, nguồn dữ liệu đáng tin và hành động tiếp theo nếu phát hiện vấn đề.

### 4.2. Định nghĩa quy tắc slice trước khi xem metric

Ví dụ, “khách hàng mới” có thể được định nghĩa là không có giao dịch trước ngày dự đoán; “đơn hàng giá trị cao” có thể dùng ngưỡng tiền được quyết định theo quy tắc nghiệp vụ từ trước.

Không nên chọn ngưỡng chỉ vì nó tạo ra metric thấp nhất trên test. Nếu cần khám phá slice mới từ error analysis, hãy xem đó là khám phá, sau đó xác nhận trên dữ liệu độc lập hoặc giai đoạn tiếp theo.

### 4.3. Slice theo thuộc tính có sẵn tại thời điểm dự đoán

Nếu mục tiêu là dự đoán trước khi giao hàng, không thể định nghĩa slice bằng trạng thái giao hàng cuối cùng. Một thuộc tính chỉ xuất hiện sau khi kết quả đã xảy ra có thể gây leakage.

Quy tắc slice cũng phải tuân theo thời điểm khả dụng của dữ liệu, không chỉ feature đầu vào của mô hình.

### 4.4. Xác định nhóm đủ lớn để đánh giá

Không có một ngưỡng support chung cho mọi metric. Tuy nhiên, cần đặt ngưỡng tối thiểu dựa trên độ chính xác mong muốn, tỷ lệ lớp và chi phí sai lầm. Với nhóm quá nhỏ, có thể báo số đếm và khoảng bất định, đồng thời đánh dấu kết quả là chưa đủ bằng chứng.

Không nên gộp các nhóm khác bản chất chỉ để đạt một support lớn hơn; việc gộp phải có ý nghĩa nghiệp vụ hoặc thống kê.

### 4.5. Giao điểm giữa nhiều thuộc tính

Một lỗi có thể chỉ xuất hiện ở giao điểm, chẳng hạn:

- Khách hàng mới × thiết bị cũ;
- Khu vực nông thôn × kết nối yếu;
- Lớp gian lận × kênh bán hàng cụ thể.

Phân tích giao điểm giúp phát hiện vấn đề bị che bởi metric riêng lẻ. Tuy nhiên, số tổ hợp tăng nhanh và mỗi ô có thể rất ít mẫu. Nên giới hạn vào các tổ hợp có giả thuyết rõ, kiểm tra support và xác nhận trên dữ liệu độc lập.


## 5. Confusion matrix và metric theo lớp

Với phân loại, confusion matrix cho biết mô hình dự đoán lớp nào cho các mẫu thuộc từng lớp thật. Với bài toán nhị phân:

| | Dự đoán dương | Dự đoán âm |
|---|---:|---:|
| Thực tế dương | True Positive (TP) | False Negative (FN) |
| Thực tế âm | False Positive (FP) | True Negative (TN) |

Từ đó tính:

\[
Precision=\frac{TP}{TP+FP},
\qquad
Recall=\frac{TP}{TP+FN}.
\]

\[
Specificity=\frac{TN}{TN+FP},
\qquad
F1=2\cdot\frac{Precision\cdot Recall}{Precision+Recall}.
\]

- Precision trả lời: trong các mẫu được dự đoán dương, bao nhiêu mẫu thực sự dương?
- Recall trả lời: trong các mẫu thực sự dương, mô hình tìm được bao nhiêu?
- Specificity trả lời: trong các mẫu thực sự âm, mô hình nhận diện đúng bao nhiêu?
- F1 là trung bình điều hòa của precision và recall, cân bằng hai đại lượng này.

### 5.1. Metric one-vs-rest cho từng lớp

Trong phân loại nhiều lớp, để tính metric cho lớp \(c\), xem lớp đó là positive và tất cả lớp còn lại là negative. Từ đó có TP, FP, FN, TN riêng cho lớp \(c\).

Ví dụ, khi đánh giá lớp “gian lận”:

- TP: giao dịch gian lận được dự đoán là gian lận;
- FN: giao dịch gian lận bị dự đoán thành lớp khác;
- FP: giao dịch bình thường bị dự đoán là gian lận;
- TN: giao dịch không gian lận được dự đoán là không gian lận.

Nên báo cáo support của lớp, TP, FP, FN và metric tương ứng. Chỉ nhìn F1 có thể khó biết lỗi chủ yếu là bỏ sót hay báo động giả.

### 5.2. Macro, micro và weighted average

Giả sử có \(K\) lớp và metric \(m_c\) được tính riêng cho lớp \(c\).

**Macro average**:

\[
m_{\mathrm{macro}}=\frac{1}{K}\sum_{c=1}^{K}m_c.
\]

Mỗi lớp có trọng số ngang nhau, bất kể support. Macro phù hợp khi hiệu quả ở lớp hiếm cũng quan trọng như lớp phổ biến.

**Weighted average**:

\[
m_{\mathrm{weighted}}
=
\frac{\sum_{c=1}^{K}n_c m_c}
{\sum_{c=1}^{K}n_c},
\]

trong đó \(n_c\) là support của lớp \(c\). Weighted average phản ánh tỷ trọng lớp trong tập đánh giá nên lớp lớn có ảnh hưởng nhiều hơn.

**Micro average** cộng TP, FP và FN trên tất cả lớp trước khi tính metric. Trong phân loại đa lớp single-label, micro precision, micro recall và micro F1 thường bằng accuracy. Với multi-label, micro F1 tổng hợp các quyết định nhãn trên tất cả mẫu và lớp.

### 5.3. Khi nào dùng từng loại?

| Metric tổng hợp | Cách đọc | Tình huống phù hợp |
|---|---|---|
| Micro | Hiệu quả tổng trên các quyết định | Muốn phản ánh số lượng quyết định toàn cục |
| Macro | Trung bình ngang giữa lớp | Lớp hiếm cũng có tầm quan trọng tương đương |
| Weighted | Trung bình theo support | Muốn phản ánh cơ cấu lớp hiện tại |
| Per-class | Hiệu quả từng lớp | Cần tìm lớp cụ thể đang thất bại |

Không có metric tổng hợp nào thay thế bảng per-class. Nên báo cáo ít nhất support, precision, recall và F1 theo lớp, cùng metric tổng phù hợp với mục tiêu.

### 5.4. Accuracy trong dữ liệu mất cân bằng

Giả sử 99% giao dịch là bình thường và 1% là gian lận. Mô hình luôn dự đoán “bình thường” có accuracy 99% nhưng recall gian lận bằng 0.

Accuracy không sai về mặt tính toán; nó chỉ không phản ánh đầy đủ chi phí bỏ sót lớp hiếm. Với dữ liệu mất cân bằng, cần thêm recall, precision, F1, PR-AUC hoặc metric chi phí.

### 5.5. Metric có trường hợp mẫu số bằng 0

Nếu mô hình không dự đoán mẫu nào thuộc một lớp, precision của lớp đó có mẫu số bằng 0. Nếu tập test không có positive thật, recall cũng không xác định.

Thư viện có thể trả 0, NaN hoặc cảnh báo tùy cấu hình. Báo cáo phải ghi rõ quy ước xử lý và support; không nên trình bày một giá trị 0 như bằng chứng chắc chắn về chất lượng nếu thực tế metric không xác định.

### 5.6. Balanced accuracy và PR-AUC

Với phân loại nhị phân, balanced accuracy là trung bình recall của hai lớp:

\[
BalancedAccuracy=\frac{Sensitivity+Specificity}{2}.
\]

Với phân loại nhiều lớp, balanced accuracy thường được tính bằng trung bình recall của từng lớp. Nó giảm ảnh hưởng của lớp đông lên accuracy, nhưng vẫn cần báo cáo recall và support từng lớp.

ROC-AUC đo khả năng xếp hạng positive cao hơn negative qua các threshold. PR curve biểu diễn precision theo recall; average precision là một cách tổng hợp diện tích dưới đường precision-recall theo quy ước nội suy của metric. Khi positive rất hiếm, PR-AUC/average precision thường phản ánh rõ hơn chất lượng tìm positive, nhưng giá trị baseline phụ thuộc prevalence. Nên ghi rõ dùng average precision hay một cách tính PR-AUC khác, vì chúng không phải lúc nào cũng giống hệt nhau.

## 6. Đánh giá lớp hiếm và bài toán mất cân bằng

Lớp hiếm là lớp có support thấp trong tập huấn luyện hoặc đánh giá. Nó thường khó học vì có ít ví dụ, biến thể trong lớp chưa được quan sát đủ hoặc ranh giới với lớp khác không rõ.

### 6.1. Support phải đi cùng metric

Một báo cáo lớp nên có:

| Class | Support | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| Bình thường | 9.800 | 0.98 | 0.99 | 0.99 |
| Lỗi thanh toán | 180 | 0.82 | 0.75 | 0.78 |
| Gian lận | 20 | 0.60 | 0.30 | 0.40 |

Bảng này minh họa rằng lớp gian lận có recall thấp. Nhưng support chỉ 20 nghĩa là một vài mẫu thay đổi có thể làm metric biến động mạnh. Không nên kết luận hiệu quả ổn định chỉ từ 0.30.

### 6.2. PR curve và PR-AUC

Precision-recall curve biểu diễn precision và recall theo các threshold khác nhau. PR-AUC hoặc average precision thường hữu ích khi positive class hiếm vì tập trung vào khả năng tìm positive và tỷ lệ báo động giả trong các dự đoán dương.

ROC-AUC vẫn có thể hữu ích, nhưng khi số negative rất lớn, false positive rate có thể trông nhỏ ngay cả khi số false positive thực tế đáng kể. Nên xem precision-recall cùng số lượng cảnh báo tại threshold triển khai.

### 6.3. Chọn threshold theo chi phí

Nhiều mô hình trả xác suất hoặc score. Threshold quyết định khi nào một mẫu được đánh dấu positive. Threshold 0.5 không mặc định tối ưu.

Nếu bỏ sót gian lận có chi phí cao, có thể ưu tiên recall; nếu mỗi cảnh báo cần chuyên gia điều tra và nguồn lực hạn chế, precision cũng rất quan trọng. Cần xác định chi phí FN và FP, năng lực xử lý và mục tiêu vận hành trước khi chọn threshold.

Threshold phải được chọn trên validation, sau đó đánh giá một lần trên test đã giữ riêng. Không chọn threshold riêng trên test cho từng slice rồi báo cáo như hiệu quả đã xác nhận.

### 6.4. Top-k và ngân sách rà soát

Trong một số quy trình, chuyên gia chỉ có thể rà soát \(k\) trường hợp mỗi ngày. Khi đó có thể đánh giá precision@k, recall@k hoặc số positive tìm được trong top-k score.

Cần cố định cách tạo ranking, số lượng mẫu được rà soát và cách xử lý trường hợp hòa điểm. Top-k metric phù hợp với quy trình ưu tiên điều tra, nhưng không thay thế đánh giá threshold nếu hệ thống cần quyết định tự động.

### 6.5. Macro metric không giải quyết mọi vấn đề lớp hiếm

Macro F1 cho mỗi lớp trọng số bằng nhau, nhưng không thể hiện chi phí nghiệp vụ hoặc độ bất định. Một lớp có hai mẫu vẫn đóng góp ngang một lớp có hàng nghìn mẫu trong macro average.

Do đó, hãy đọc macro cùng support, per-class metric, confidence interval và mức nghiêm trọng của sai lầm.

### 6.6. Resampling và class weight không thay thế đánh giá đúng phân phối

Oversampling lớp hiếm, undersampling lớp phổ biến hoặc dùng class weight có thể giúp mô hình học tốt hơn trong train. Tuy nhiên, tập test nên phản ánh phân phối triển khai nếu mục tiêu là ước lượng hiệu quả thực tế. Không đánh giá trên test đã oversample rồi diễn giải precision hoặc accuracy như thể đó là prevalence thật.

Nếu phải lấy mẫu test theo phân tầng để bảo đảm đủ trường hợp hiếm, hãy lưu xác suất lấy mẫu và dùng trọng số phù hợp khi ước lượng metric tổng thể. Metric riêng từng lớp có thể vẫn hữu ích, nhưng metric tổng hợp cần phản ánh quần thể mục tiêu.

## 7. Calibration và độ tin cậy của xác suất theo nhóm

Một mô hình có thể xếp hạng tốt nhưng xác suất dự đoán không được hiệu chỉnh. Calibration quan trọng khi xác suất được dùng để đặt threshold, phân bổ nguồn lực hoặc ước lượng rủi ro.

### 7.1. Calibration là gì?

Một mô hình được calibration tốt nếu trong các dự đoán có xác suất gần \(p\), tỷ lệ kết quả thực tế dương xấp xỉ \(p\).

Ví dụ, trong số các mẫu được dự đoán xác suất 0.8, khoảng 80% nên là positive trong quần thể tương ứng, nếu mô hình được calibration tốt.

### 7.2. Reliability diagram

Chia dự đoán thành các bins theo xác suất. Với mỗi bin, so sánh:

- Mean predicted probability;
- Fraction of positives thực tế.

Nếu điểm gần đường chéo, calibration có vẻ tốt ở mức tổng thể. Cần xem số mẫu mỗi bin và khoảng bất định, đặc biệt khi phân tích từng nhóm nhỏ.

### 7.3. Brier score và log loss

Với nhãn nhị phân \(y_i\in\{0,1\}\) và xác suất dự đoán \(p_i\), Brier score:

\[
BS=\frac{1}{n}\sum_{i=1}^{n}(p_i-y_i)^2.
\]

Log loss:

\[
LL=-\frac{1}{n}\sum_{i=1}^{n}
\left[
y_i\log p_i+(1-y_i)\log(1-p_i)
\right].
\]

Hai metric này đánh giá chất lượng xác suất và phạt dự đoán tự tin nhưng sai. Cần bảo vệ phép tính log khỏi xác suất đúng 0 hoặc 1 bằng cách dùng triển khai số học ổn định.

### 7.4. Calibration theo phân khúc

Một mô hình có thể calibration tốt toàn cục nhưng đánh giá quá thấp rủi ro ở một nhóm và quá cao ở nhóm khác. Có thể kiểm tra reliability diagram, Brier score hoặc calibration error theo các slice có đủ support.

Nếu hiệu chỉnh riêng từng nhóm, cần đủ dữ liệu và quy trình xác nhận độc lập. Calibration theo nhóm nhỏ dễ overfit và không nên được triển khai chỉ vì một đường reliability có vẻ lệch trên vài mẫu.


## 8. Độ bất định khi nhóm có ít mẫu

Metric là ước lượng từ một tập đánh giá hữu hạn. Khi support nhỏ, một hoặc hai mẫu có thể làm tỷ lệ thay đổi lớn.

Ví dụ, recall 50% có thể là 1/2 hoặc 500/1.000. Hai kết quả có cùng tỷ lệ điểm nhưng độ bất định rất khác nhau.

### 8.1. Không chỉ báo cáo tỷ lệ điểm

Với mỗi slice, nên báo cáo:

- Tổng số mẫu trong slice;
- Số positive thật;
- Số negative thật;
- Số mẫu được dự đoán positive;
- TP, FP, FN, TN nếu phù hợp;
- Metric điểm;
- Khoảng tin cậy hoặc khoảng bất định;
- Quy tắc xử lý metric không xác định.

Các số đếm cho biết metric được tạo từ bao nhiêu trường hợp. Một recall 0.5 trên 2 positive có thể thay đổi rất nhiều nếu chỉ một nhãn khác đi.

### 8.2. Khoảng tin cậy cho tỷ lệ

Với một tỷ lệ nhị thức \(\hat p=k/n\), khoảng Wilson thường có tính chất tốt hơn xấp xỉ chuẩn đơn giản, đặc biệt khi \(n\) nhỏ hoặc tỷ lệ gần 0/1.

Đặt \(z\) là phân vị chuẩn theo mức tin cậy mong muốn. Tâm và nửa độ rộng Wilson:

\[
center=
\frac{\hat p+\frac{z^2}{2n}}
{1+\frac{z^2}{n}},
\]

\[
halfwidth=
\frac{z}
{1+\frac{z^2}{n}}
\sqrt{
\frac{\hat p(1-\hat p)}{n}
+\frac{z^2}{4n^2}
}.
\]

Khoảng là \(center\pm halfwidth\), cắt về đoạn [0,1] nếu cần. Với recall, \(n\) là số positive thật và \(k=TP\). Với precision, \(n\) là số mẫu được dự đoán positive và \(k=TP\).

Wilson interval dựa trên mô hình nhị thức và giả định các quan sát độc lập. Nếu dữ liệu có nhóm phụ thuộc hoặc lấy mẫu theo cụm, cần dùng bootstrap theo đơn vị độc lập phù hợp hoặc phương pháp suy luận có xét thiết kế lấy mẫu.

### 8.3. Bootstrap theo đơn vị độc lập

Với metric phức tạp như F1, PR-AUC hoặc metric có trọng số, có thể bootstrap:

1. Xác định đơn vị độc lập: bản ghi, khách hàng, thiết bị, bệnh nhân hoặc episode;
2. Lấy mẫu lại các đơn vị có hoàn lại;
3. Giữ nguyên các bản ghi thuộc đơn vị được chọn;
4. Tính lại metric cho từng slice;
5. Lặp nhiều lần;
6. Lấy các phân vị để tạo khoảng bất định.

Không bootstrap từng hàng nếu nhiều hàng thuộc cùng một khách hàng và có phụ thuộc mạnh; cách đó thường làm khoảng quá hẹp.

### 8.4. Bootstrap có thể thất bại với lớp cực hiếm

Nếu một lớp chỉ có một hoặc hai positive, nhiều bootstrap sample có thể không chứa positive hoặc chứa lặp lại cùng một mẫu. Khi đó metric như recall hoặc PR-AUC có thể không xác định hoặc rất bất ổn.

Cần báo rõ support nhỏ, xem từng trường hợp, thu thập thêm dữ liệu hoặc dùng thiết kế đánh giá phù hợp hơn. Không diễn giải một khoảng bootstrap không ổn định như bằng chứng chính xác.

### 8.5. So sánh hai nhóm cần xét bất định của chênh lệch

Nếu nhóm A có recall 0.8 và nhóm B có recall 0.7, không thể kết luận A tốt hơn chỉ từ hai tỷ lệ điểm. Hãy ước lượng:

\[
\Delta=metric_A-metric_B
\]

và khoảng bất định của \(\Delta\), ví dụ bằng bootstrap đồng bộ theo đơn vị phù hợp. Nếu khoảng bao gồm 0 hoặc rộng, dữ liệu có thể chưa đủ để xác định chênh lệch.

### 8.6. Đặt ngưỡng support và quy tắc báo cáo

Có thể quy định trước một số mức support:

- Đủ mẫu để báo metric và khoảng tin cậy;
- Có thể báo mô tả nhưng cần cảnh báo bất định;
- Quá ít mẫu để công bố tỷ lệ ổn định, chỉ báo số đếm hoặc gộp theo quy tắc có cơ sở.

Ngưỡng cụ thể phụ thuộc metric, mục tiêu và chi phí. Không nên đặt một ngưỡng support phổ quát rồi coi mọi nhóm vượt ngưỡng là đủ tin cậy.

## 9. Error analysis: tìm hiểu mẫu sai

Metric cho biết mức độ lỗi; error analysis giúp hiểu vì sao lỗi xảy ra. Một quy trình tốt không chỉ xem vài ví dụ riêng lẻ mà tìm ra mẫu lặp lại.

### 9.1. Tạo bảng lỗi

Với mỗi dự đoán, lưu tối thiểu:

- Sample ID;
- Nhãn thật;
- Nhãn dự đoán;
- Score/xác suất;
- Slice membership;
- Phiên bản mô hình;
- Nguồn và thời điểm dữ liệu;
- Kết quả kiểm tra nhãn nếu có.

Bảng này giúp lọc false positive, false negative, trường hợp confidence cao nhưng sai và các slice có lỗi tập trung.

### 9.2. Phân loại nguyên nhân

Một số nhóm nguyên nhân phổ biến:

1. **Nhãn sai hoặc mơ hồ:** dữ liệu gốc không đủ để xác định nhãn;
2. **Thiếu đặc trưng:** thông tin cần thiết không có trong input;
3. **Biểu diễn chưa phù hợp:** văn bản viết tắt, ảnh mờ, tín hiệu bị mất;
4. **Thiếu dữ liệu đại diện:** nhóm hiếm chưa có đủ mẫu;
5. **Distribution shift:** dữ liệu mới khác train;
6. **Ngưỡng quyết định:** score có ích nhưng threshold chưa phù hợp;
7. **Lỗi pipeline:** mapping, tiền xử lý hoặc thứ tự nhãn sai;
8. **Giới hạn nội tại:** các lớp chồng lấp hoặc outcome có nhiễu cao.

Cần kiểm tra nguyên nhân bằng bằng chứng dữ liệu hoặc thí nghiệm, không suy luận chỉ từ một dự đoán sai.

### 9.3. False negative và false positive

Với bài toán phát hiện bệnh hoặc gian lận, false negative có thể nghiêm trọng vì bỏ sót trường hợp cần hành động. False positive có thể gây cảnh báo giả, tăng tải cho chuyên gia hoặc làm phiền người dùng.

Phân tích riêng hai loại lỗi giúp chọn biện pháp phù hợp: tăng recall, tăng precision, thay threshold, cải thiện đặc trưng hoặc chuyển một phần trường hợp cho người đánh giá.

### 9.4. Confidence cao nhưng sai

Những mẫu dự đoán sai với confidence cao cần được ưu tiên kiểm tra vì có thể cho thấy:

- Mô hình học một quy tắc sai nhưng nhất quán;
- Dữ liệu có leakage trong train;
- Nhãn hoặc mapping bị sai;
- Nhóm mới nằm ngoài phân phối;
- Xác suất chưa calibration.

Không nên coi confidence cao là bằng chứng nhãn thật sai. Cần đối chiếu dữ liệu gốc và quy trình gán nhãn.

### 9.5. Tạo hard slice từ lỗi

Sau khi kiểm tra nhiều lỗi, có thể phát hiện một pattern như “ảnh chụp ban đêm có phản chiếu” hoặc “văn bản có cả tiếng Việt và mã sản phẩm”. Tạo quy tắc slice rõ ràng, lưu phiên bản và đánh giá lại trên dữ liệu độc lập.

Nếu slice được phát hiện từ test, hãy giữ test đó cho mục đích khám phá và xác nhận pattern trên một tập mới; không tiếp tục điều chỉnh mô hình dựa trên test rồi vẫn báo metric test cũ như đánh giá độc lập.


## 10. So sánh chất lượng giữa các phân khúc

Đánh giá giữa các nhóm giúp phát hiện chênh lệch, nhưng cần xác định chính xác đang so sánh metric nào và nhóm được định nghĩa ra sao.

### 10.1. Chênh lệch tuyệt đối và tương đối

Với metric \(m\) trên hai nhóm A và B:

\[
\Delta_{A,B}=m_A-m_B.
\]

Có thể báo cáo chênh lệch tuyệt đối theo điểm phần trăm. Chênh lệch tương đối:

\[
relative\ difference=
\frac{m_A-m_B}{m_B}
\]

chỉ có ý nghĩa khi mẫu số khác 0 và cách diễn giải phù hợp. Nên ưu tiên chênh lệch tuyệt đối vì dễ hiểu hơn, đồng thời giữ metric gốc và support của mỗi nhóm.

### 10.2. Chọn metric theo tác động nghiệp vụ

Một nhóm có recall thấp có thể là ưu tiên cao nếu bỏ sót gây thiệt hại lớn. Một nhóm có precision thấp có thể tạo quá nhiều cảnh báo cho nhân viên. Cần liên hệ metric với:

- Chi phí false positive và false negative;
- Năng lực xử lý cảnh báo;
- Mức độ nghiêm trọng của từng loại lỗi;
- Khả năng chuyển trường hợp khó cho con người;
- Hệ quả đối với người dùng hoặc hoạt động kinh doanh.

Không có một metric fairness hoặc metric hiệu quả duy nhất phù hợp cho mọi bài toán.

### 10.3. Phân tích theo nhóm nhạy cảm và nhóm dễ bị ảnh hưởng

Trong một số bối cảnh, cần kiểm tra chất lượng theo tuổi, giới, khu vực hoặc các thuộc tính được pháp luật/chính sách cho phép sử dụng. Cần có mục đích hợp lệ, quyền truy cập phù hợp, bảo vệ dữ liệu cá nhân và đánh giá cẩn thận trước khi sử dụng các thuộc tính này.

Nếu thuộc tính nhạy cảm không được dùng làm feature, vẫn có thể cần một quy trình kiểm toán có kiểm soát để kiểm tra tác động khác biệt. Việc đo lường phải tuân theo yêu cầu pháp lý, quản trị và quyền riêng tư áp dụng.

### 10.4. Một số thước đo fairness

Tùy bài toán, có thể kiểm tra:

- **Demographic parity:** tỷ lệ dự đoán positive giữa các nhóm;
- **Equal opportunity:** recall/true positive rate giữa các nhóm;
- **Equalized odds:** so sánh cả true positive rate và false positive rate;
- **Calibration by group:** xác suất dự đoán có ý nghĩa tương tự giữa các nhóm.

Các tiêu chí này có thể xung đột, đặc biệt khi base rate khác nhau giữa các nhóm. Không nên tối ưu một metric đơn lẻ mà bỏ qua định nghĩa mục tiêu, chi phí sai lầm, cơ sở pháp lý và tác động thực tế.

### 10.5. Nhóm giao điểm (intersectional slices)

Chênh lệch có thể xuất hiện ở giao điểm của nhiều thuộc tính dù từng thuộc tính riêng lẻ không cho thấy vấn đề. Ví dụ, metric của nhóm thiết bị cũ và nhóm người dùng mới có thể đều ổn, nhưng giao điểm “người dùng mới trên thiết bị cũ” lại kém.

Phân tích giao điểm cần:

- Xác định trước các tổ hợp có giả thuyết;
- Theo dõi support và số positive/negative;
- Dùng khoảng bất định;
- Tránh tạo quá nhiều tổ hợp rồi chỉ chọn kết quả xấu nhất;
- Xác nhận trên dữ liệu độc lập hoặc kỳ tiếp theo.

### 10.6. So sánh mô hình trên cùng slice

Khi so sánh mô hình A và B, nên dùng cùng tập mẫu và cùng định nghĩa slice. Với dữ liệu ghép cặp, có thể bootstrap cùng sample IDs để ước lượng chênh lệch metric. Nếu mỗi mô hình được đánh giá trên một tập khác nhau, chênh lệch có thể đến từ thành phần dữ liệu thay vì chất lượng mô hình.

## 11. Multiple comparisons và nguy cơ phát hiện slice giả

Nếu kiểm tra rất nhiều slice, một số nhóm sẽ có metric bất thường chỉ do ngẫu nhiên.

Ví dụ, tạo 500 nhóm từ các tổ hợp thuộc tính và chọn nhóm có recall thấp nhất. Ngay cả khi mô hình không có chênh lệch thật, xác suất tìm thấy một nhóm có tỷ lệ cực thấp vẫn tăng theo số phép so sánh.

### 11.1. Phân biệt khám phá và xác nhận

- **Khám phá:** dùng error analysis hoặc nhiều slice để tìm giả thuyết;
- **Xác nhận:** kiểm tra giả thuyết trên dữ liệu độc lập, quy tắc slice đã khóa và metric đã định trước.

Không dùng cùng một test để tìm slice, thay mô hình, chọn threshold rồi tuyên bố hiệu quả trên chính test đó là xác nhận độc lập.

### 11.2. Điều chỉnh nhiều phép kiểm định

Nếu thực hiện kiểm định giả thuyết trên nhiều slice, có thể cân nhắc kiểm soát family-wise error bằng Bonferroni hoặc Holm, hoặc kiểm soát false discovery rate bằng Benjamini–Hochberg.

Các phương pháp này điều chỉnh xác suất phát hiện sai trong một họ kiểm định, nhưng không thay thế thiết kế dữ liệu hợp lý, support đủ lớn và xác nhận ngoài mẫu. Không phải mọi phân tích slice đều cần p-value; thường nên ưu tiên kích thước chênh lệch, khoảng bất định và ý nghĩa nghiệp vụ.

### 11.3. Tránh chọn ngưỡng sau khi nhìn test

Nếu thử nhiều threshold trên test và chỉ báo threshold tốt nhất, metric test sẽ lạc quan. Threshold nên được chọn trên validation; test chỉ đánh giá cấu hình đã khóa.

### 11.4. Lưu danh mục slice

Một registry đơn giản có thể lưu:

- Tên slice và ID ổn định;
- Điều kiện lọc;
- Chủ sở hữu và lý do nghiệp vụ;
- Ngày tạo và phiên bản;
- Metric chính;
- Ngưỡng support tối thiểu;
- Trạng thái khám phá hay xác nhận;
- Tập dữ liệu dùng để xác nhận.

Registry giúp tránh việc định nghĩa slice thay đổi giữa các báo cáo.

## 12. Tổng hợp metric và ưu tiên hành động

Báo cáo nhiều metric không có nghĩa tất cả đều có cùng mức quan trọng. Cần xác định metric chính, metric bảo vệ (guardrail) và metric chẩn đoán.

### 12.1. Metric chính và guardrail

Ví dụ hệ thống phát hiện gian lận:

- Metric chính: recall lớp gian lận ở mức cảnh báo mà đội điều tra xử lý được;
- Guardrail: precision tối thiểu để tránh quá tải;
- Guardrail khác: recall không giảm quá mức ở các phân khúc quan trọng;
- Metric chẩn đoán: PR-AUC, calibration, confusion matrix, support và độ trễ.

Metric chính giúp chọn mô hình; guardrail ngăn cải thiện ở một khía cạnh gây suy giảm nghiêm trọng ở khía cạnh khác.

### 12.2. Macro average và weighted average trả lời câu hỏi khác nhau

Macro average xem các lớp có trọng số ngang nhau. Weighted average phản ánh cơ cấu support hiện tại. Nếu quần thể triển khai có tỷ lệ lớp khác tập đánh giá, weighted average có thể không còn đại diện.

Có thể báo cáo thêm metric tổng theo trọng số mục tiêu nếu có phân phối triển khai đáng tin cậy. Cần nêu nguồn của trọng số và tránh suy đoán tỷ lệ tương lai.

### 12.3. Không chỉ xếp hạng theo metric thấp nhất

Một slice có metric thấp nhất chưa chắc là ưu tiên cải thiện đầu tiên. Nên xem kết hợp:

- Mức độ nghiêm trọng của lỗi;
- Số người hoặc giao dịch bị ảnh hưởng;
- Độ tin cậy của ước lượng;
- Khả năng can thiệp;
- Chi phí sửa dữ liệu hoặc mô hình;
- Nguy cơ gây hại nếu không xử lý.

Một nhóm nhỏ nhưng có rủi ro cao có thể cần kiểm soát an toàn ngay cả khi tổng số lỗi thấp. Một nhóm rất nhỏ và không đủ bằng chứng có thể cần thu thập thêm dữ liệu trước khi thay đổi mô hình.

### 12.4. Ước lượng tác động của cải thiện

Khi đề xuất thay đổi, xác định cách đo kết quả:

- Metric nào phải cải thiện?
- Slice nào là mục tiêu?
- Metric tổng có được giữ trong giới hạn không?
- Cần bao nhiêu mẫu để xác nhận?
- Có thay đổi nào ở nhóm khác?
- Thử nghiệm có dùng cùng test độc lập hoặc holdout mới không?

Đánh giá theo slice nên dẫn tới một giả thuyết và một phép thử có thể bác bỏ, không chỉ tạo bảng xếp hạng.


## 13. Ví dụ Python: metric theo lớp và phân khúc

Ví dụ tạo dữ liệu phân loại mất cân bằng, huấn luyện Logistic Regression và báo cáo metric theo từng phân khúc. Thuộc tính segment được giả lập từ một đặc trưng để minh họa cách phân nhóm; trong bài toán thực tế, cần dùng quy tắc nghiệp vụ hợp lệ và được xác định trước.

```python
import numpy as np
import pandas as pd

from sklearn.datasets import make_classification
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    average_precision_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

X, y = make_classification(
    n_samples=5000,
    n_features=12,
    n_informative=6,
    n_redundant=2,
    n_classes=2,
    weights=[0.92, 0.08],
    class_sep=0.9,
    random_state=42,
)

# Slice minh họa. Dữ liệu thực cần định nghĩa segment theo nghiệp vụ.
segments = np.where(X[:, 0] > 0, "segment_A", "segment_B")

train_idx, test_idx = train_test_split(
    np.arange(len(y)),
    test_size=0.25,
    stratify=y,
    random_state=17,
)

X_train, X_test = X[train_idx], X[test_idx]
y_train, y_test = y[train_idx], y[test_idx]
segment_test = segments[test_idx]

model = make_pipeline(
    StandardScaler(),
    LogisticRegression(
        max_iter=2000,
        class_weight="balanced",
        random_state=42,
    ),
)
model.fit(X_train, y_train)

probabilities = model.predict_proba(X_test)[:, 1]
threshold = 0.5
predictions = (probabilities >= threshold).astype(int)

print("Overall report")
print(classification_report(
    y_test,
    predictions,
    labels=[0, 1],
    target_names=["negative", "positive"],
    zero_division=0,
))

print("Overall confusion matrix")
print(confusion_matrix(y_test, predictions, labels=[0, 1]))

print(
    "Overall average precision:",
    average_precision_score(y_test, probabilities),
)

rows = []

for segment_name in np.unique(segment_test):
    mask = segment_test == segment_name
    y_slice = y_test[mask]
    pred_slice = predictions[mask]
    prob_slice = probabilities[mask]

    report = classification_report(
        y_slice,
        pred_slice,
        labels=[0, 1],
        output_dict=True,
        zero_division=0,
    )

    rows.append({
        "segment": segment_name,
        "n_samples": int(mask.sum()),
        "positive_support": int((y_slice == 1).sum()),
        "predicted_positive": int((pred_slice == 1).sum()),
        "positive_precision": report["1"]["precision"],
        "positive_recall": report["1"]["recall"],
        "positive_f1": report["1"]["f1-score"],
        "macro_f1": report["macro avg"]["f1-score"],
        "average_precision": (
            average_precision_score(y_slice, prob_slice)
            if np.unique(y_slice).size == 2
            else np.nan
        ),
    })

segment_report = pd.DataFrame(rows)
print(segment_report.sort_values("segment"))
```

Giải thích:

- Dữ liệu được tạo với tỷ lệ positive thấp để mô phỏng mất cân bằng;
- Threshold 0.5 chỉ là lựa chọn minh họa, không phải mặc định tối ưu;
- classification_report tính metric cho từng lớp và macro average;
- positive_support cho biết số positive thật trong mỗi slice;
- Average precision được bỏ trống nếu slice không có đủ cả hai lớp;
- Kết quả theo segment cần được đọc cùng support và độ bất định.

### 13.1. Hàm tính Wilson interval cho recall hoặc precision

Đoạn code sau tính khoảng Wilson cho một tỷ lệ nhị thức. Với recall, truyền số TP và số positive thật. Với precision, truyền số TP và tổng số dự đoán positive.

```python
import math
import numpy as np

def wilson_interval(successes, trials, z=1.96):
    if trials <= 0:
        return (float("nan"), float("nan"))

    p_hat = successes / trials
    z2 = z ** 2
    denominator = 1 + z2 / trials

    center = (p_hat + z2 / (2 * trials)) / denominator
    half_width = (
        z
        * math.sqrt(
            p_hat * (1 - p_hat) / trials
            + z2 / (4 * trials ** 2)
        )
        / denominator
    )

    lower = max(0.0, center - half_width)
    upper = min(1.0, center + half_width)
    return lower, upper

def binary_slice_counts(y_true, y_pred):
    y_true = np.asarray(y_true)
    y_pred = np.asarray(y_pred)

    tp = int(np.sum((y_true == 1) & (y_pred == 1)))
    fn = int(np.sum((y_true == 1) & (y_pred == 0)))
    fp = int(np.sum((y_true == 0) & (y_pred == 1)))

    recall_ci = wilson_interval(tp, tp + fn)
    precision_ci = wilson_interval(tp, tp + fp)

    return {
        "tp": tp,
        "fn": fn,
        "fp": fp,
        "recall": tp / (tp + fn) if tp + fn else float("nan"),
        "recall_ci_95": recall_ci,
        "precision": tp / (tp + fp) if tp + fp else float("nan"),
        "precision_ci_95": precision_ci,
    }

for segment_name in np.unique(segment_test):
    mask = segment_test == segment_name
    print(
        segment_name,
        binary_slice_counts(y_test[mask], predictions[mask]),
    )
```

Wilson interval ở đây giả định các kết quả nhị phân độc lập trong slice. Nếu dữ liệu có nhiều bản ghi từ cùng một khách hàng hoặc thiết bị, hãy dùng bootstrap theo entity hoặc phương pháp có xét cấu trúc cụm. Nếu support rất nhỏ, khoảng vẫn rộng; điều đó phản ánh thiếu bằng chứng và không nên bị che đi bằng cách làm tròn.

## 14. Ví dụ Python: bootstrap chênh lệch metric theo slice

Khi so sánh recall giữa hai phân khúc, có thể bootstrap các mẫu độc lập trong từng nhóm. Ví dụ dưới đây minh họa khoảng phân vị cho chênh lệch recall. Với dữ liệu phụ thuộc theo khách hàng, thay cách lấy mẫu từng hàng bằng lấy mẫu customer ID và giữ toàn bộ bản ghi của khách được chọn.

```python
import numpy as np

def recall(y_true, y_pred):
    positive_count = np.sum(y_true == 1)
    if positive_count == 0:
        return np.nan
    return np.sum((y_true == 1) & (y_pred == 1)) / positive_count

def bootstrap_recall_difference(
    y_a,
    pred_a,
    y_b,
    pred_b,
    n_bootstrap=2000,
    random_state=42,
):
    rng = np.random.default_rng(random_state)
    y_a = np.asarray(y_a)
    pred_a = np.asarray(pred_a)
    y_b = np.asarray(y_b)
    pred_b = np.asarray(pred_b)

    differences = []

    for _ in range(n_bootstrap):
        idx_a = rng.integers(0, len(y_a), size=len(y_a))
        idx_b = rng.integers(0, len(y_b), size=len(y_b))

        recall_a = recall(y_a[idx_a], pred_a[idx_a])
        recall_b = recall(y_b[idx_b], pred_b[idx_b])

        if np.isfinite(recall_a) and np.isfinite(recall_b):
            differences.append(recall_a - recall_b)

    if not differences:
        return {
            "difference": np.nan,
            "ci_95": (np.nan, np.nan),
            "valid_replicates": 0,
        }

    differences = np.asarray(differences)
    return {
        "difference": recall(y_a, pred_a) - recall(y_b, pred_b),
        "ci_95": tuple(np.quantile(differences, [0.025, 0.975])),
        "valid_replicates": len(differences),
    }

mask_a = segment_test == "segment_A"
mask_b = segment_test == "segment_B"

comparison = bootstrap_recall_difference(
    y_test[mask_a],
    predictions[mask_a],
    y_test[mask_b],
    predictions[mask_b],
)

print(comparison)
```

Đây là bootstrap độc lập hai nhóm. Nếu hai mô hình được đánh giá trên cùng các mẫu, hãy bootstrap cùng sample IDs để giữ cấu trúc ghép cặp. Nếu nhóm được lấy theo thiết kế phân tầng hoặc có trọng số, cần phản ánh thiết kế đó trong bootstrap. Không diễn giải khoảng tin cậy như đã điều chỉnh cho mọi phép so sánh slice.

Nếu nhiều lần lặp bị loại vì không có positive trong một nhóm, hãy báo tỷ lệ replicate hợp lệ. Tỷ lệ hợp lệ thấp là dấu hiệu support quá nhỏ để khoảng bootstrap ổn định; không nên chỉ tăng số lần lặp rồi coi vấn đề đã được giải quyết.


## 15. Đánh giá theo phân khúc cho hồi quy và xếp hạng

Phân tích slice không chỉ dành cho phân loại. Với hồi quy hoặc xếp hạng, cần chọn metric phản ánh loại sai số và hành động nghiệp vụ.

### 15.1. Metric hồi quy theo nhóm

Một số metric thường dùng:

\[
MAE=\frac{1}{n}\sum_{i=1}^{n}|y_i-\hat y_i|,
\]

\[
RMSE=
\sqrt{
\frac{1}{n}\sum_{i=1}^{n}(y_i-\hat y_i)^2
}.
\]

MAE dễ diễn giải theo đơn vị target và ít nhạy với lỗi rất lớn hơn RMSE. RMSE phạt mạnh sai số lớn. Có thể bổ sung median absolute error, \(R^2\), MAPE hoặc pinball loss tùy bài toán.

MAPE không phù hợp khi target bằng 0 hoặc gần 0; khi target có thể âm, phần trăm sai số cũng khó diễn giải. Không chọn metric chỉ vì nó phổ biến.

### 15.2. Metric scale-dependent và so sánh giữa nhóm

Nếu các nhóm có quy mô target khác nhau, MAE 10 có thể rất nhỏ với nhóm có giá trị trung bình 10.000 nhưng rất lớn với nhóm có giá trị trung bình 20.

Có thể báo cáo MAE/RMSE theo đơn vị gốc và thêm metric chuẩn hóa có định nghĩa rõ. Khi dùng normalized error, phải nêu mẫu số và cách xử lý target gần 0.

### 15.3. Residual analysis

Residual:

\[
e_i=y_i-\hat y_i.
\]

Phân tích residual theo slice giúp phát hiện:

- Nhóm thường bị dự đoán cao hơn thực tế;
- Nhóm thường bị dự đoán thấp hơn;
- Sai số tăng theo quy mô target;
- Sai số lớn ở thời gian hoặc khu vực cụ thể;
- Phương sai residual khác nhau giữa các nhóm.

Nên xem cả mean residual, median residual, MAE/RMSE, phân vị sai số và số mẫu. Mean residual gần 0 không bảo đảm dự đoán tốt vì lỗi dương và âm có thể triệt tiêu nhau.

### 15.4. Quantile loss và khoảng dự đoán

Nếu hệ thống cần dự báo theo phân vị, có thể đánh giá pinball loss cho từng quantile. Nếu mô hình tạo prediction interval, xem coverage thực tế và độ rộng khoảng theo slice.

Một khoảng dự đoán có coverage tốt tổng thể vẫn có thể under-cover ở nhóm nhỏ. Cần đánh giá calibration của khoảng theo phân khúc và support.

### 15.5. Ranking và retrieval

Với hệ thống xếp hạng, gợi ý hoặc truy hồi, có thể xem:

- Precision@k;
- Recall@k;
- MAP;
- NDCG@k;
- MRR;
- Coverage danh mục hoặc item.

Cần xác định relevance label, tập candidate, cutoff k và cách xử lý người dùng không có tương tác. Đánh giá theo phân khúc người dùng mới, nhóm sở thích hiếm hoặc danh mục ít dữ liệu có thể phát hiện hệ thống chỉ phục vụ tốt nhóm phổ biến.

## 16. Quy trình xây dựng báo cáo slice

Một báo cáo có thể được xây dựng theo quy trình có thể tái lập:

1. **Khóa tập đánh giá:** ghi snapshot, thời gian, quy tắc split và phiên bản nhãn;
2. **Khóa mô hình:** ghi model version, preprocessing, threshold và cấu hình;
3. **Tạo prediction table:** mỗi dòng gồm sample ID, y_true, prediction, score và metadata được phép;
4. **Tạo slice registry:** các điều kiện nhóm có ID, mô tả và phiên bản;
5. **Tính support:** số mẫu, số positive/negative hoặc phân phối target;
6. **Tính metric:** metric tổng, theo lớp, theo phân khúc và giao điểm;
7. **Ước lượng bất định:** Wilson, bootstrap hoặc phương pháp phù hợp thiết kế;
8. **Phân tích lỗi:** xem false positive, false negative, residual và confidence cao nhưng sai;
9. **Ưu tiên hành động:** dựa trên mức độ, số lượng bị ảnh hưởng, bất định và khả năng can thiệp;
10. **Xác nhận:** thử nghiệm thay đổi trên holdout độc lập hoặc giai đoạn tiếp theo.

### 16.1. Cấu trúc prediction table

| Trường | Ý nghĩa |
|---|---|
| sample_id | ID duy nhất của mẫu đánh giá |
| y_true | Nhãn thật hoặc target quan sát |
| y_pred | Nhãn dự đoán |
| score/probability | Score hoặc xác suất dự đoán |
| model_version | Phiên bản mô hình |
| split | Train, validation hoặc test; báo cáo chỉ dùng split phù hợp |
| event_time | Thời điểm mẫu |
| segment fields | Các thuộc tính được phép dùng để phân tích |
| source | Nguồn hoặc hệ thống tạo mẫu |
| entity_id | ID nhóm để bootstrap/chia dữ liệu nếu được phép |

Không đưa dữ liệu định danh cá nhân không cần thiết vào báo cáo. Có thể dùng ID giả danh hoặc thống kê tổng hợp theo chính sách dữ liệu.

### 16.2. Mẫu bảng báo cáo

| Slice | Support | Positive support | Precision | Recall | F1 | CI/ghi chú |
|---|---:|---:|---:|---:|---:|---|
| Toàn bộ | 10.000 | 500 | 0.84 | 0.78 | 0.81 | Bootstrap theo khách hàng |
| Khách mới | 1.200 | 90 | 0.72 | 0.66 | 0.69 | Support dương thấp hơn |
| Khu vực A | 3.400 | 180 | 0.86 | 0.81 | 0.83 | Ổn định hơn |
| Thiết bị cũ | 140 | 12 | 0.58 | 0.50 | 0.54 | Khoảng bất định rộng |
| Văn bản ngắn | 220 | 25 | 0.61 | 0.44 | 0.51 | Cần xem lỗi và nhãn |

Số liệu trong bảng chỉ minh họa cách trình bày. Khi lập báo cáo thật, phải tính lại từ prediction table và hiển thị support/CI thực tế.

### 16.3. Tách bảng tổng quan và bảng chẩn đoán

Bảng tổng quan nên ngắn, tập trung metric chính và slice quan trọng. Bảng chẩn đoán có thể chứa confusion matrix, ví dụ lỗi, phân phối score, support, confidence interval và metadata nguồn.

Không nên đặt hàng chục metric vào một bảng mà không nói metric nào dẫn dắt quyết định.

## 17. Theo dõi chất lượng theo phân khúc sau triển khai

Đánh giá offline chỉ phản ánh tập dữ liệu đã có. Sau triển khai, cần theo dõi liệu chất lượng có thay đổi theo nhóm hoặc theo thời gian hay không.

### 17.1. Monitoring theo slice

Có thể theo dõi:

- Số lượng mẫu mỗi slice;
- Phân phối feature và score;
- Tỷ lệ dự đoán theo lớp;
- Tỷ lệ missing hoặc lỗi pipeline;
- Metric khi nhãn thật về;
- Tỷ lệ chuyển cho người xử lý;
- Thời gian phản hồi và chi phí xử lý.

Nếu nhãn đến trễ, có thể theo dõi proxy như phân phối score hoặc tỷ lệ cảnh báo, nhưng phải ghi rõ đó không phải metric chất lượng đã xác nhận.

### 17.2. Nhãn trễ và cửa sổ đánh giá

Trong một số bài toán, ground truth chỉ xuất hiện sau vài ngày hoặc vài tháng. Không nên tính recall trên cohort chưa có đủ thời gian để nhãn hoàn tất.

Cần xác định label maturity window, ngày chốt dữ liệu và cách xử lý mẫu chưa có nhãn. So sánh các cohort có thời gian trưởng thành khác nhau có thể tạo chênh lệch giả.

### 17.3. Phát hiện drift theo nhóm

Theo dõi thay đổi về:

- Phân phối đặc trưng;
- Tỷ lệ lớp;
- Tỷ lệ missing;
- Score và calibration;
- Metric khi nhãn về;
- Thành phần nguồn dữ liệu;
- Tỷ trọng các slice.

Drift ở nhóm nhỏ có thể bị metric tổng thể che khuất. Nên đặt ngưỡng cảnh báo theo support và độ bất định, không cảnh báo chỉ vì một tỷ lệ biến động trên vài mẫu.

### 17.4. Cảnh báo và hành động

Mỗi cảnh báo cần có:

- Slice và metric liên quan;
- Support trong cửa sổ;
- Mức thay đổi so với baseline;
- Khoảng bất định hoặc tiêu chí phát hiện;
- Model/data version;
- Chủ sở hữu và hành động kiểm tra;
- Quy tắc đóng cảnh báo.

Một cảnh báo không tự động có nghĩa cần retrain. Trước tiên cần xác minh nhãn, pipeline, drift và thay đổi nghiệp vụ.

### 17.5. Giám sát có trách nhiệm

Nếu slice liên quan thuộc tính nhạy cảm hoặc nhóm nhỏ, giới hạn quyền truy cập, tránh hiển thị dữ liệu cá nhân và cân nhắc ngưỡng tối thiểu để báo cáo. Không dùng metric nhóm như một kết luận về cá nhân; đây là thống kê tập thể với giới hạn suy luận rõ ràng.


## 18. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ báo cáo accuracy hoặc metric tổng | Lỗi lớp hiếm bị che khuất | Báo metric theo lớp và slice |
| Chỉ báo metric mà không có support | Không biết tỷ lệ dựa trên bao nhiêu mẫu | Báo số mẫu, positive/negative support và TP/FP/FN |
| Xếp hạng nhóm theo một tỷ lệ điểm | Nhóm nhỏ có thể đứng đầu hoặc cuối do ngẫu nhiên | Thêm khoảng bất định và kiểm tra support |
| Dùng macro F1 như lời giải cho mọi mất cân bằng | Không phản ánh chi phí nghiệp vụ hoặc độ bất định | Đọc macro cùng per-class metric và support |
| Dùng ROC-AUC mà không xem precision-recall | Khó thấy số false positive khi positive rất hiếm | Báo PR-AUC và số cảnh báo tại threshold |
| Chọn threshold trên test | Test bị dùng trong quá trình phát triển | Chọn trên validation rồi khóa trước test |
| Tạo hàng trăm slice rồi chỉ báo nhóm xấu nhất | Tăng nguy cơ phát hiện ngẫu nhiên | Đăng ký giả thuyết và xác nhận độc lập |
| Gộp nhóm khác bản chất để tăng support | Che giấu chênh lệch thật | Chỉ gộp theo cơ sở nghiệp vụ/thống kê |
| Bootstrap từng hàng khi có dữ liệu theo khách hàng | Khoảng bất định quá hẹp | Bootstrap theo entity hoặc cụm |
| Dùng metric nhóm nhạy cảm mà thiếu governance | Rủi ro quyền riêng tư và diễn giải sai | Xác định mục đích, quyền truy cập và kiểm soát |
| Kết luận mô hình gây ra mọi chênh lệch | Bỏ qua nhãn, sampling và môi trường | Kiểm tra nguồn dữ liệu, label quality và shift |
| Dùng hard slice phát hiện trên test để tinh chỉnh rồi báo test cũ | Đánh giá bị thích nghi với test | Xác nhận trên holdout mới |
| Chỉ xem metric tổng theo nhóm | Không tìm được nguyên nhân cụ thể | Phân tích confusion matrix và mẫu lỗi |
| Bỏ qua nhãn trễ | So sánh cohort chưa đủ thời gian trưởng thành | Dùng label maturity window |
| Cảnh báo drift trên nhóm rất nhỏ | Cảnh báo nhiễu và quá tải vận hành | Dùng ngưỡng support và bất định |
| Không lưu phiên bản slice | Kết quả không tái lập được | Lưu điều kiện, version và ngày tạo |

## 19. Quy trình phân tích một slice từ đầu đến cuối

Khi một nhóm có metric thấp, có thể áp dụng quy trình sau:

1. **Xác nhận định nghĩa:** kiểm tra điều kiện lọc slice, đơn vị quan sát, thời điểm và nguồn dữ liệu.
2. **Kiểm tra support:** đếm mẫu, lớp thật, dự đoán và số trường hợp lỗi.
3. **Kiểm tra độ bất định:** tính Wilson interval hoặc bootstrap phù hợp với cấu trúc dữ liệu.
4. **So sánh baseline:** đối chiếu với mô hình cũ, quy tắc nghiệp vụ hoặc hiệu quả ở cùng slice trong kỳ trước.
5. **Phân tích lỗi:** xem false positive, false negative, residual, confidence cao nhưng sai và lỗi pipeline.
6. **Kiểm tra chất lượng nhãn:** lấy mẫu audit, xem bất đồng và nhãn thiếu.
7. **Kiểm tra coverage:** xem nhóm có đủ đại diện trong train và có thay đổi phân phối không.
8. **Đặt giả thuyết:** ví dụ thiếu ảnh thiếu sáng, thiếu lịch sử khách mới hoặc threshold chưa phù hợp.
9. **Thiết kế can thiệp:** thu thập mẫu, sửa nhãn, bổ sung feature, điều chỉnh threshold hoặc huấn luyện lại.
10. **Xác nhận độc lập:** dùng holdout mới hoặc cohort tương lai; đo cả metric mục tiêu và guardrail.

### 19.1. Ví dụ quyết định

Giả sử recall của lớp gian lận trong nhóm khách hàng mới thấp hơn nhóm khách hàng hiện hữu. Không nên lập tức tăng trọng số lớp gian lận. Hãy kiểm tra:

- Nhóm khách mới có ít positive trong test không?
- Dữ liệu huấn luyện có đủ giao dịch của khách mới không?
- Feature lịch sử có bị thiếu hoặc mang giá trị mặc định không?
- Propensity phát hiện gian lận có thay đổi theo kênh đăng ký không?
- Nhãn gian lận có được xác nhận muộn hơn ở nhóm này không?
- Precision có giảm mạnh nếu hạ threshold để tăng recall không?

Nếu nguyên nhân là thiếu lịch sử, có thể cần đặc trưng thay thế dựa trên giao dịch hiện tại. Nếu nguyên nhân là thiếu mẫu, cần thu thập và gán nhãn thêm. Nếu nguyên nhân là threshold, thử threshold trên validation và đánh giá chi phí cảnh báo. Mỗi hành động cần một phép thử riêng để biết nó có cải thiện đúng nhóm mà không làm hỏng guardrail hay không.

## 20. Bài tập tự luyện

### Bài 1 – Metric tổng thể che giấu lớp hiếm

Một tập test có 10.000 mẫu: 9.800 mẫu bình thường và 200 mẫu gian lận. Mô hình dự đoán đúng 9.700 mẫu bình thường và phát hiện đúng 100 mẫu gian lận. Trong 200 mẫu gian lận, 100 mẫu còn lại bị bỏ sót; mô hình đồng thời gắn nhầm 100 mẫu bình thường thành gian lận.

1. Tính accuracy.
2. Tính precision và recall của lớp gian lận.
3. Vì sao accuracy không đủ để kết luận mô hình phù hợp?
4. Metric hoặc bảng nào nên báo cáo thêm?

### Bài 2 – Macro và weighted average

Một bộ phân loại có ba lớp với support lần lượt 900, 90 và 10; F1 từng lớp là 0.95, 0.70 và 0.20.

1. Tính macro F1.
2. Tính weighted F1.
3. Vì sao hai giá trị khác nhau?
4. Metric nào phù hợp nếu lớp thứ ba có chi phí sai lầm rất cao?
5. Vì sao vẫn cần báo F1 và support riêng của lớp thứ ba?

### Bài 3 – Độ bất định của recall

Một slice có 8 positive thật, mô hình phát hiện đúng 4 mẫu.

1. Tính recall điểm.
2. Vì sao không nên xem 0.5 là một ước lượng ổn định?
3. Wilson interval cần những đầu vào nào?
4. Nếu dữ liệu có nhiều mẫu thuộc cùng khách hàng, nên bootstrap theo đơn vị nào?
5. Đề xuất cách thu thập thêm bằng chứng cho slice này.

### Bài 4 – Tạo hard slice

Một mô hình OCR có lỗi tập trung ở ảnh chụp ban đêm và ảnh có phản chiếu.

1. Định nghĩa hai slice sao cho có thể tái lập.
2. Cần kiểm tra support và nhãn như thế nào?
3. Đề xuất các nguyên nhân có thể gây lỗi.
4. Thiết kế một thí nghiệm cải thiện dữ liệu hoặc preprocessing.
5. Vì sao cần xác nhận trên một tập độc lập sau khi phát hiện slice từ test?

### Bài 5 – So sánh nhóm và quyết định

Một mô hình có recall 0.82 ở nhóm A với 1.200 positive và 0.70 ở nhóm B với 35 positive.

1. Có thể kết luận nhóm A tốt hơn nhóm B chỉ từ hai tỷ lệ điểm không?
2. Cần báo cáo những số đếm và khoảng bất định nào?
3. Nên dùng cách nào để ước lượng khoảng bất định của chênh lệch recall?
4. Nếu nhóm B là phân khúc có chi phí bỏ sót cao, nên ưu tiên hành động gì?
5. Cần giữ metric guardrail nào khi điều chỉnh mô hình?

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** Tổng dự đoán đúng là 9.700 + 100 = 9.800 nên accuracy bằng 98%. Precision gian lận là \(100/(100+100)=0.5\); recall là \(100/(100+100)=0.5\). Accuracy cao vì lớp bình thường chiếm đa số, nhưng một nửa gian lận bị bỏ sót và một nửa cảnh báo là false positive. Nên báo confusion matrix, support, precision/recall/F1 theo lớp, PR-AUC và số cảnh báo tại threshold.

**Bài 2.** Macro F1 là \((0.95+0.70+0.20)/3\approx0.617\). Weighted F1 là \((900\cdot0.95+90\cdot0.70+10\cdot0.20)/1000=0.920\). Weighted average bị lớp lớn chi phối, còn macro cho ba lớp trọng số ngang nhau. Nếu lớp thứ ba có chi phí cao, cần xem metric riêng của lớp đó và có thể chọn recall hoặc metric chi phí phù hợp. Support 10 rất nhỏ nên F1 có bất định lớn.

**Bài 3.** Recall điểm là \(4/8=0.5\). Chỉ một mẫu thay đổi đã làm recall thay đổi 12.5 điểm phần trăm. Wilson interval cần số thành công, số thử nghiệm và mức tin cậy tương ứng với z. Nếu nhiều mẫu cùng khách hàng, bootstrap theo customer ID và giữ toàn bộ bản ghi của khách được chọn. Cần lấy thêm mẫu độc lập, đại diện cho slice và gán nhãn theo quy trình nhất quán.

**Bài 4.** Định nghĩa ảnh ban đêm theo timestamp/điều kiện ánh sáng có sẵn; ảnh phản chiếu theo tiêu chí kiểm tra chất lượng hoặc annotation rule. Đếm số ảnh và số ký tự/đối tượng cần đọc, audit nhãn và nguồn ảnh. Nguyên nhân có thể là thiếu sáng, lóa, motion blur hoặc preprocessing. Có thể thu thập ảnh có kiểm soát ở các điều kiện đó, thử augmentation hoặc cải thiện xử lý tương phản rồi so sánh trên holdout. Slice phát hiện từ test là khám phá; dùng lại test để xác nhận sau điều chỉnh sẽ làm kết quả lạc quan.

**Bài 5.** Chưa thể kết luận chỉ từ tỷ lệ điểm vì nhóm B có ít positive hơn nhiều. Báo TP/FN, support, precision nếu có, và Wilson/ bootstrap interval từng nhóm. Dùng bootstrap theo đơn vị độc lập, hoặc paired/cluster bootstrap nếu các nhóm hoặc mẫu có cấu trúc phụ thuộc. Nếu chi phí bỏ sót ở B cao, audit lỗi, thu thập dữ liệu đại diện và thử cải thiện recall trên validation; đồng thời giữ precision, tổng số cảnh báo và metric các nhóm khác làm guardrail. Xác nhận trên holdout độc lập.

</details>

## 21. Mẫu đặc tả báo cáo đánh giá theo phân khúc

| Thành phần | Nội dung cần ghi |
|---|---|
| Mục tiêu | Quyết định hoặc rủi ro mà báo cáo hỗ trợ |
| Model | Model version, preprocessing, threshold và ngày khóa |
| Evaluation data | Snapshot, thời gian, split và nguồn |
| Target | Định nghĩa nhãn, positive class và label maturity |
| Slice registry | ID, điều kiện, chủ sở hữu, phiên bản và giả thuyết |
| Support | Tổng mẫu, support theo lớp và số mẫu dự đoán positive |
| Metric chính | Metric tổng, metric per-class và metric theo slice |
| Metric guardrail | Precision/recall, chi phí, tải xử lý hoặc chỉ số khác |
| Uncertainty | Wilson/bootstrap, đơn vị lấy mẫu và mức tin cậy |
| Error analysis | FP/FN, residual, confidence cao nhưng sai, ví dụ lỗi |
| Data quality | Missing, label noise, nguồn, drift và coverage |
| Multiple comparisons | Số slice đã kiểm tra, khám phá hay xác nhận |
| Fairness/governance | Nhóm được phép, mục đích, quyền truy cập và giới hạn |
| Action | Giả thuyết, can thiệp, chủ sở hữu và cách xác nhận |
| Monitoring | Ngưỡng, support tối thiểu, cửa sổ và quy tắc cảnh báo |
| Reproducibility | Code, seed, data version, slice version và metric config |

**Nguyên tắc cốt lõi:** Metric tổng thể mô tả hiệu quả trên toàn tập, còn phân tích theo lớp, phân khúc và hard slice cho biết mô hình hoạt động ở đâu và thất bại trong điều kiện nào. Luôn đọc metric cùng support, số lỗi và khoảng bất định; với lớp hiếm, một tỷ lệ điểm có thể thay đổi mạnh chỉ vì vài mẫu. Hãy định nghĩa slice có cơ sở trước khi xác nhận, phân biệt khám phá với kiểm định, kiểm tra chất lượng nhãn và phân phối dữ liệu, rồi chuyển lỗi thành giả thuyết có thể thử nghiệm. Một báo cáo tốt phải giúp nhóm biết cần cải thiện gì, bằng chứng đủ mạnh đến đâu và cách xác nhận rằng thay đổi không làm suy giảm các nhóm khác.
