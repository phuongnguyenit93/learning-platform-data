# Precision, recall và ý nghĩa của tỷ lệ cảnh báo hữu ích

## 1. Một công cụ báo nhiều chưa chắc giúp phát hiện tốt

Một bộ phân tích tĩnh Java có thể tạo ra hàng nghìn cảnh báo trong một lần quét. Con số lớn không tự nói công cụ tốt hay kém: có thể nó phát hiện được nhiều lỗi thật, cũng có thể phần lớn là cảnh báo không liên quan, trùng lặp hoặc không thể hành động. Ngược lại, một công cụ chỉ báo vài cảnh báo có vẻ “sạch” nhưng bỏ sót nhiều lỗi thật cũng không phải lựa chọn tốt.

Để đánh giá công cụ, cần trả lời ít nhất hai câu hỏi:

- **Precision (độ chính xác của cảnh báo):** trong số những cảnh báo công cụ đưa ra, có bao nhiêu cảnh báo thực sự đúng theo tiêu chí đánh giá?
- **Recall (độ bao phủ phát hiện):** trong số những vấn đề thật thuộc phạm vi đánh giá, công cụ phát hiện được bao nhiêu?

Hai chỉ số này mô tả hai mặt khác nhau. Precision thấp khiến đội phát triển mất thời gian triage false positives; recall thấp khiến lỗi thật không được phát hiện. Chỉ nhìn số lượng warnings, tổng số findings hay phần trăm “đã sửa” sẽ không cho biết hai mặt này.

Bài **Precision, recall và ý nghĩa của tỷ lệ cảnh báo hữu ích** thuộc chương **Đánh giá và chọn công cụ** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Bài học dùng ví dụ Java và static analysis để giải thích confusion matrix, precision/recall, base rate, F1, tỷ lệ cảnh báo hữu ích, độ bao phủ, severity, ground truth, cách đánh giá trên fixture và repository thật, cũng như cách đưa kết quả vào quyết định chọn công cụ cho IDE, build và CI.

Sau bài này, bạn có thể:

- Phân biệt true positive, false positive, false negative và true negative.
- Tính precision, recall, specificity, F1 và tỷ lệ cảnh báo hữu ích.
- Giải thích vì sao base rate thấp có thể làm phần lớn cảnh báo trở thành false positive dù công cụ có vẻ “chính xác”.
- Đọc chỉ số trong bối cảnh scope, rule set, severity, duplicate findings và trạng thái incomplete.
- Thiết kế bộ dữ liệu đánh giá có nhãn đáng tin và tránh thiên lệch trong triage.
- So sánh công cụ bằng cả khả năng phát hiện, chi phí xử lý và rủi ro bỏ sót.

> **Phạm vi diễn giải:** Precision và recall luôn được tính đối với một **định nghĩa positive, tập dữ liệu, scope, rule set, phiên bản và thời điểm cụ thể**. Không có một con số precision/recall chung cho mọi ngôn ngữ, dự án hoặc loại lỗi.

## 2. Định nghĩa positive và negative trước khi tính

Precision/recall không có ý nghĩa nếu chưa xác định “positive” là gì. Với một rule SQL injection, positive có thể là **một luồng dữ liệu không tin cậy đi tới SQL sink mà không có biện pháp bảo vệ đúng ngữ cảnh**. Với rule `String` identity comparison, positive có thể chỉ là **một biểu thức `==` giữa hai operand kiểu `String`**, dù chưa chứng minh bug runtime.

Đây là khác biệt quan trọng: một cảnh báo có thể đúng theo **pattern rule** nhưng chưa chắc là vulnerability. Vì vậy, trước khi gắn nhãn TP/FP, cần ghi rõ **oracle** mà rule được đánh giá.

### 2.1. Bốn trường hợp cơ bản

| Thực tế theo ground truth | Công cụ báo positive | Công cụ không báo positive |
| --- | --- | --- |
| **Positive thật** | True Positive (TP) | False Negative (FN) |
| **Negative thật** | False Positive (FP) | True Negative (TN) |

- **TP:** công cụ báo một vấn đề đúng theo tiêu chí.
- **FP:** công cụ báo nhưng vấn đề không tồn tại theo tiêu chí đã định.
- **FN:** vấn đề tồn tại nhưng công cụ không phát hiện.
- **TN:** công cụ không báo và theo ground truth không có vấn đề thuộc tiêu chí ở đơn vị đang xét.

Không nên dùng “cảnh báo không hữu ích” làm từ đồng nghĩa tự động với FP. Một cảnh báo có thể là **TP nhưng không hành động được ngay** vì thiếu owner, không thuộc code team sở hữu hoặc trùng issue khác. Ngược lại, một FP vẫn có thể giúp cải thiện model hoặc rule test.

### 2.2. Ví dụ đơn giản với null dereference

Giả sử tập fixture có 100 method đã được review độc lập:

- 20 method có đường khả thi gây null dereference.
- 80 method không có đường lỗi theo assumptions của fixture.
- Analyzer báo 15 trong số 20 method có lỗi.
- Analyzer cũng báo nhầm 10 method an toàn.

Khi đó:

| Kết quả | Số lượng |
| --- | ---: |
| TP | 15 |
| FN | 5 |
| FP | 10 |
| TN | 70 |
| Tổng positive thật | 20 |
| Tổng negative thật | 80 |

Precision là `15/(15+10)=60%`. Recall là `15/(15+5)=75%`. Công cụ phát hiện được 3/4 lỗi thật, nhưng trong 4 cảnh báo chỉ khoảng 2,4 cảnh báo đúng theo oracle.

### 2.3. Đơn vị đếm có thể thay đổi kết quả

Một report có thể có:

- 1 finding cho một source-to-sink path.
- 3 findings ở ba sink khác nhau trong cùng một method.
- 10 findings trỏ về một root cause đã được copy sang nhiều module.
- 1 issue sau khi deduplicate trên server.

Nếu công cụ A đếm theo **path**, còn công cụ B đếm theo **root cause**, precision/recall không thể so sánh trực tiếp trước khi chuẩn hóa đơn vị. Hãy quyết định đo theo **finding, sink, method, vulnerability instance, root cause hay file**, rồi dùng cùng quy tắc cho mọi công cụ.

## 3. Confusion matrix: bảng nền tảng để tính metric

Confusion matrix tổng hợp kết quả dự đoán và ground truth:

| | Ground truth positive | Ground truth negative |
| --- | ---: | ---: |
| **Predicted positive** | TP | FP |
| **Predicted negative** | FN | TN |

Ví dụ một công cụ SAST chạy trên bộ test có 40 positive cases và 160 negative cases:

| | Có lỗi thật | Không có lỗi thật | Tổng dự đoán |
| --- | ---: | ---: | ---: |
| Báo cảnh báo | 32 TP | 24 FP | 56 |
| Không báo | 8 FN | 136 TN | 144 |
| Tổng ground truth | 40 | 160 | 200 |

Từ bảng này có thể tính nhiều metric. Mỗi metric trả lời một câu hỏi riêng; không nên chọn một metric duy nhất rồi dùng nó đại diện cho mọi khía cạnh chất lượng.

### 3.1. Precision

\[
\text{Precision}=\frac{TP}{TP+FP}
\]

Precision trả lời: **trong tất cả các cảnh báo đã phát ra, tỷ lệ nào đúng?**

Với bảng trên:

\[
\frac{32}{32+24}=\frac{32}{56}\approx57.1\%
\]

Precision cao thường làm giảm chi phí review những cảnh báo sai. Nhưng precision cao có thể đạt được bằng cách đặt threshold quá chặt hoặc chỉ bật vài rule dễ, khiến recall giảm.

### 3.2. Recall (Sensitivity)

\[
\text{Recall}=\frac{TP}{TP+FN}
\]

Recall trả lời: **trong tất cả vấn đề thật, tỷ lệ nào đã được phát hiện?**

Với bảng trên:

\[
\frac{32}{32+8}=\frac{32}{40}=80\%
\]

Recall cao quan trọng với lỗi bảo mật hoặc lỗi có hậu quả lớn. Nhưng recall cao nếu đi cùng rất nhiều FP có thể khiến đội phát triển bỏ qua cảnh báo, làm giảm hiệu quả thực tế.

### 3.3. Specificity và False Positive Rate

\[
\text{Specificity}=\frac{TN}{TN+FP}
\]

\[
\text{FPR}=\frac{FP}{FP+TN}=1-\text{Specificity}
\]

Specificity đo tỷ lệ negative thật được giữ đúng là negative. FPR đo tỷ lệ negative thật bị báo nhầm. Với bảng trên:

\[
\text{Specificity}=\frac{136}{160}=85\%,\qquad
\text{FPR}=\frac{24}{160}=15\%
\]

### 3.4. Negative Predictive Value

\[
\text{NPV}=\frac{TN}{TN+FN}
\]

NPV trả lời: **trong những trường hợp công cụ không báo, tỷ lệ nào thật sự negative?** Đây không phải recall. NPV cao không chứng minh recall cao, đặc biệt khi positive thật hiếm.

### 3.5. Accuracy

\[
\text{Accuracy}=\frac{TP+TN}{TP+FP+FN+TN}
\]

Accuracy đo tỷ lệ dự đoán đúng trên tổng đơn vị. Nó dễ gây hiểu lầm khi dữ liệu mất cân bằng. Nếu chỉ 1% method có lỗi, một bộ phân loại luôn nói “không lỗi” có accuracy 99% nhưng recall bằng 0%. Vì vậy, **accuracy không thay thế precision và recall** trong đánh giá static analysis.

## 4. Tỷ lệ cảnh báo hữu ích là gì?

Trong thực tế đội phát triển thường hỏi: “Trong 100 cảnh báo, có bao nhiêu cái đáng để kỹ sư xử lý?” Câu hỏi này gần với precision, nhưng từ **hữu ích** có thể bao hàm nhiều hơn việc cảnh báo đúng.

Một cảnh báo có thể:

1. **Đúng và có thể hành động:** xác định được vị trí, root cause và cách sửa.
2. **Đúng nhưng khó hành động:** thiếu call path, không rõ input hoặc phụ thuộc môi trường.
3. **Đúng nhưng trùng lặp:** nhiều findings mô tả cùng một nguyên nhân.
4. **Đúng nhưng ngoài ownership:** thuộc thư viện/vendor hoặc code generated mà team không trực tiếp sửa.
5. **Sai theo oracle:** false positive.
6. **Chưa thể xác định:** incomplete/unknown do unresolved target hoặc timeout.

Vì vậy có thể dùng hai chỉ số tách biệt:

- **Technical precision:** tỷ lệ findings đúng theo định nghĩa rule.
- **Actionable/useful rate:** tỷ lệ findings mà người nhận có thể hiểu, xác minh và thực hiện hành động phù hợp theo policy.

### 4.1. Công thức hữu ích có trọng số rõ ràng

\[
\text{Useful Rate}=
\frac{\text{Findings được xác nhận và có thể hành động}}
{\text{Tổng findings được đưa cho reviewer}}
\]

Ví dụ có 100 findings: 62 TP, trong đó 50 có thể hành động ngay; 20 TP khác cần thêm điều tra; 18 FP. Technical precision là 82/100 nếu 82 được xác nhận đúng; actionable rate là 50/100. Hai số đo nói hai điều khác nhau.

Nếu tổ chức chọn chỉ tính **TP actionable** ở tử số, phải đặt tên metric rõ, chẳng hạn `Actionable Precision`, và ghi quy tắc gắn nhãn. Không nên thay đổi định nghĩa giữa các lần đánh giá chỉ để dashboard đẹp hơn.

### 4.2. Vì sao “cảnh báo hữu ích” không phải một ground truth đơn giản?

Tính hữu ích phụ thuộc:

- Người review có đủ ngữ cảnh hay không.
- Cảnh báo có call path/source/sink và hướng sửa rõ không.
- Issue có nằm trong ownership và scope của team không.
- Severity và deadline của issue.
- Một finding riêng lẻ hay đã được gộp với issue khác.

Do đó useful rate cần **rubric triage** nhất quán. Nếu không, hai reviewer có thể chấm cùng một finding khác nhau chỉ vì kinh nghiệm hoặc vai trò khác nhau.

### 4.3. Tách “đúng”, “hữu ích” và “ưu tiên”

| Câu hỏi | Metric/nhãn phù hợp |
| --- | --- |
| Rule có phát hiện đúng property không? | TP/FP, precision |
| Rule có bỏ sót lỗi thật không? | FN, recall |
| Cảnh báo có đủ bằng chứng để sửa không? | Actionable / diagnostic quality |
| Có cần xử lý ngay không? | Severity, exploitability, business risk, priority |
| Có phải issue mới không? | Baseline/diff classification |
| Có trùng root cause không? | Deduplication/root-cause grouping |

Một cảnh báo đúng nhưng severity thấp có thể hữu ích cho maintainability; một cảnh báo security đúng và exploitable có thể phải ưu tiên cao. **Hữu ích không đồng nghĩa severity**, và **severity không chứng minh TP**.

## 5. Base rate: vì sao precision phụ thuộc tỷ lệ lỗi trong dữ liệu thật

Base rate (prevalence) là tỷ lệ positive thật trong tập được đánh giá:

\[
\text{Prevalence}=\frac{TP+FN}{N}
\]

Precision phụ thuộc không chỉ sensitivity/recall và FPR mà còn phụ thuộc prevalence. Công thức:

\[
\text{Precision}=
\frac{\text{Recall}\times\text{Prevalence}}
{\text{Recall}\times\text{Prevalence}+
\text{FPR}\times(1-\text{Prevalence})}
\]

### 5.1. Ví dụ lỗi thật rất hiếm

Giả sử một rule chạy trên 10.000 method Java:

- 1% method thật sự có lỗi: 100 positive.
- Recall = 90%: phát hiện 90 TP, bỏ sót 10 FN.
- FPR = 5% trên 9.900 negative: báo nhầm 495 FP.

Khi đó:

\[
\text{Precision}=\frac{90}{90+495}\approx15.4\%
\]

Mặc dù recall 90% và FPR chỉ 5%, **đa số cảnh báo vẫn sai** vì lỗi thật hiếm hơn rất nhiều so với code an toàn. Đây là lý do benchmark có tỷ lệ positive cao không tự phản ánh trải nghiệm production.

### 5.2. Cùng analyzer, cùng recall/FPR nhưng precision khác

| Prevalence | Recall | FPR | Precision gần đúng |
| ---: | ---: | ---: | ---: |
| 50% | 90% | 5% | 94.7% |
| 10% | 90% | 5% | 66.7% |
| 1% | 90% | 5% | 15.4% |
| 0.1% | 90% | 5% | 1.8% |

Không có sự thay đổi trong analyzer ở bảng này; chỉ có base rate thay đổi. Vì vậy precision trên một benchmark cân bằng positive/negative có thể cao hơn đáng kể so với precision trong repository thực.

### 5.3. Hệ quả khi chọn công cụ

- Đánh giá bằng **fixture cân bằng** hữu ích để đo năng lực rule, nhưng cần thêm đánh giá trên **prevalence thực tế**.
- Không suy precision production trực tiếp từ benchmark nếu phân bố dữ liệu khác.
- Khi một rule được bật trên hàng triệu method, FPR nhỏ vẫn có thể tạo rất nhiều findings.
- Cần xem tỷ lệ positive thật theo **rule, severity, module và loại project**, không chỉ một tỷ lệ chung.

## 6. F1 và những metric tổng hợp

F1 là trung bình điều hòa của precision và recall:

\[
F_1=2\times\frac{Precision\times Recall}{Precision+Recall}
\]

F1 cao khi cả precision và recall đều cao; nếu một phía thấp, F1 bị kéo xuống mạnh.

Với ví dụ confusion matrix ở phần 3:

\[
F_1=2\times\frac{0.571\times0.8}{0.571+0.8}
\approx66.7\%
\]

### 6.1. F1 hữu ích khi nào?

F1 giúp so sánh một cấu hình duy nhất khi cần cân bằng precision và recall, và khi **false positive/false negative được coi có trọng số tương đương**. Nhưng trong security analysis, hậu quả bỏ sót SQL injection nghiêm trọng có thể lớn hơn nhiều so với chi phí review một cảnh báo nhầm. F1 không mô tả trực tiếp chênh lệch hậu quả ấy.

### 6.2. F-beta khi cần ưu tiên recall hoặc precision

\[
F_\beta=(1+\beta^2)\times
\frac{Precision\times Recall}{\beta^2\times Precision+Recall}
\]

- \(\beta>1\): nhấn mạnh recall.
- \(\beta<1\): nhấn mạnh precision.
- \(\beta=1\): trở về F1.

Ví dụ F2 thường dùng khi muốn ưu tiên recall hơn precision. Tuy nhiên chọn beta phải xuất phát từ **mục tiêu và chi phí lỗi**, không phải chỉ vì một metric cao hơn trông tốt hơn.

### 6.3. F1 không tính TN trực tiếp

F1 chỉ dùng TP, FP, FN. Với nhiều bài toán static analysis, TN rất lớn và khó định nghĩa vì không thể review mọi biểu thức/method không bị báo. F1 có thể hữu ích, nhưng không thay thế việc đo **specificity, FPR, coverage, unresolved targets và completeness** khi các dữ liệu đó có ý nghĩa.

### 6.4. Metric theo micro và macro

Nếu có nhiều rule:

- **Micro-average:** cộng TP/FP/FN của tất cả rule rồi tính metric. Rule có nhiều findings sẽ chi phối kết quả.
- **Macro-average:** tính metric từng rule rồi lấy trung bình. Mỗi rule có trọng số ngang nhau, dù rule ít findings.

Ví dụ rule SQL injection có 500 findings và rule path traversal có 5 findings. Micro-average có thể gần như chỉ phản ánh SQL injection; macro-average làm path traversal có trọng số ngang hơn. Cần công bố cách tổng hợp và vẫn giữ **bảng metric theo từng rule** để không che rule yếu.

## 7. Threshold và trade-off giữa precision với recall

Nhiều công cụ có confidence score, severity, rule threshold hoặc mức phân tích. Khi thay đổi ngưỡng, số lượng findings và tỷ lệ TP/FP/FN có thể thay đổi.

### 7.1. Hạ threshold thường tăng findings, nhưng không bảo đảm recall tăng theo cách hữu ích

Giả sử một rule gán score cho các candidate:

| Candidate | Ground truth | Score |
| --- | --- | ---: |
| A | Positive | 0.98 |
| B | Positive | 0.91 |
| C | Negative | 0.88 |
| D | Positive | 0.76 |
| E | Negative | 0.71 |
| F | Negative | 0.42 |

Nếu threshold là 0.90, công cụ báo A và B: TP=2, FP=0, FN=1, precision=100%, recall=66.7%. Nếu hạ threshold xuống 0.70, công cụ báo A, B, C, D, E: TP=3, FP=2, FN=0, precision=60%, recall=100%.

Trong ví dụ này, hạ threshold tăng recall nhưng giảm precision. Đó là trade-off thường gặp; kết quả thực tế phụ thuộc score calibration và phân bố dữ liệu.

### 7.2. ROC và Precision–Recall curves

ROC curve biểu diễn True Positive Rate (recall) so với False Positive Rate ở nhiều threshold. Precision–Recall (PR) curve biểu diễn precision so với recall. Khi positive hiếm, PR curve thường cho thấy rõ hơn chất lượng của positive predictions trong bối cảnh cảnh báo bảo mật.

**Không so sánh AUC một cách tách rời base rate và use case.** ROC-AUC có thể trông tốt trong dữ liệu mất cân bằng dù số false positives tuyệt đối vẫn rất lớn; PR-AUC phụ thuộc prevalence và tập đánh giá.

### 7.3. Chọn threshold theo ngân sách triage

Một đội có thể đặt giới hạn: mỗi pull request chỉ có thể review 10 cảnh báo mới. Threshold được chọn để số cảnh báo nằm trong ngân sách ấy, nhưng cần kiểm tra:

- Các cảnh báo bị đẩy xuống dưới threshold có chứa lỗi nghiêm trọng không?
- Recall ở từng rule security có còn đạt mục tiêu tối thiểu không?
- Ngân sách có khiến một module lớn hoặc một nhóm rule chiếm hết slots không?
- Những finding chưa được hiển thị có còn trong raw report để triage theo lịch không?

Không nên hạ severity hoặc tăng threshold chỉ để đạt số cảnh báo mong muốn nếu điều đó che lỗi có rủi ro cao. **Ngân sách reviewer là một ràng buộc vận hành; nó không thay đổi ground truth.**

### 7.4. Confidence score không phải xác suất đúng nếu chưa calibration

Một tool hiển thị `confidence=0.9` không nhất thiết có nghĩa 90% findings có thể được xác nhận đúng. Để diễn giải như xác suất, score cần được **calibrate** trên dữ liệu phù hợp: trong các finding có score quanh 0.9, tỷ lệ thực sự positive nên gần mức đó theo định nghĩa và tập đánh giá. Nếu không, hãy coi score là **thứ tự ưu tiên nội bộ**, không phải xác suất.

## 8. Precision và recall theo từng loại rule

Một con số tổng hợp có thể che giấu việc một rule rất tốt còn rule khác gần như không hoạt động. Với static analysis Java, nên tách ít nhất theo **rule ID, category, severity, language construct và module**.

### 8.1. Ví dụ metric theo rule

| Rule | TP | FP | FN | Precision | Recall |
| --- | ---: | ---: | ---: | ---: | ---: |
| Null dereference | 90 | 10 | 10 | 90% | 90% |
| SQL injection | 18 | 12 | 2 | 60% | 90% |
| Path traversal | 4 | 1 | 6 | 80% | 40% |

Nếu chỉ lấy trung bình đơn giản, có thể không thấy path traversal recall thấp. Nếu chỉ cộng toàn bộ counts, nullness rule có nhiều findings sẽ chi phối. Vì thế báo cáo cần có **micro, macro và breakdown theo rule** khi phù hợp.

### 8.2. Severity không tự thay đổi TP/FP

Một cảnh báo SQL injection được gắn Critical nhưng thực tế là false positive vẫn là FP. Một lỗi null dereference được gắn Low nhưng có đường gây crash vẫn là TP theo rule nullness. Severity là **ước lượng mức độ tác động/ưu tiên**, còn TP/FP là **đúng sai theo oracle**.

### 8.3. Precision của cảnh báo mới và precision toàn bộ backlog

Trong CI, đội có thể chỉ muốn đo findings mới của pull request. Khi đó cần tách:

- Precision của **new findings** được tạo bởi thay đổi hiện tại.
- Precision của **all findings** trong toàn project.
- Recall trên bộ ground-truth fixtures hoặc tập lỗi đã xác nhận.

New-finding precision có thể cao vì baseline đã lọc phần lớn issue cũ, nhưng không nói gì về recall của toàn bộ công cụ. Hãy không dùng metric trên diff để quảng cáo chất lượng full-scope.

### 8.4. Rule không đủ mẫu cần được đánh dấu

Nếu một rule chỉ có hai positive fixtures và cả hai đều được phát hiện, recall 100% trên tập đó **không có độ tin cậy cao**. Báo cáo nên hiển thị support/sample count và khoảng bất định, không xếp hạng rule theo phần trăm trần.

## 9. Severity, exploitability và risk-weighted evaluation

Precision/recall coi mỗi positive/negative như một đơn vị, nhưng hậu quả của từng lỗi không bằng nhau. Bỏ sót một SQL injection có thể truy cập dữ liệu nhạy cảm có chi phí khác với bỏ sót một style warning.

### 9.1. Đánh giá theo rủi ro

Một cách bổ sung là gán trọng số cho lỗi theo **impact, exploitability, exposure và business context**:

\[
\text{Weighted FN Cost}=\sum_{i\in FN} w_i
\]

Trong đó \(w_i\) là trọng số rủi ro được định nghĩa trước theo policy. Có thể định nghĩa tương tự cho FP để biểu diễn chi phí triage. Trọng số phải có căn cứ, được công bố và giữ nhất quán giữa các tool.

### 9.2. Ví dụ hai công cụ có precision/recall gần nhau nhưng rủi ro khác

| | Tool A | Tool B |
| --- | ---: | ---: |
| TP | 90 | 90 |
| FP | 20 | 20 |
| FN | 10 | 10 |
| FN Critical | 8 | 1 |
| FN Medium/Low | 2 | 9 |

Hai công cụ có precision và recall giống nhau theo counts. Nhưng nếu mục tiêu là bảo vệ các luồng có thể khai thác nghiêm trọng, Tool B có thể phù hợp hơn vì ít bỏ sót Critical. Cần xem **risk-weighted recall** hoặc breakdown severity, đồng thời kiểm tra severity assignment có nhất quán và không bị thao túng.

### 9.3. Không nên biến trọng số thành cách che metric cơ bản

Hãy báo cáo riêng:

- Precision/recall chuẩn.
- TP/FP/FN theo severity/category.
- Weighted cost hoặc risk-weighted recall, kèm cách đặt trọng số.
- Actionable rate và effort triage.

Không thay precision/recall bằng một “quality score” độc quyền không thể giải thích. Chỉ số tổng hợp là lớp bổ sung để ra quyết định, không thay thế dữ liệu gốc.

## 10. Coverage và completeness: recall chỉ có nghĩa nếu biết mẫu số

Recall cần biết **tổng số positive thật**. Trong một repository thật, không ai biết chắc mọi lỗi tồn tại nếu không có ground truth đáng tin. Vì vậy, recall đo trên fixture hoặc benchmark chỉ là recall **trên tập ấy**, không phải recall tuyệt đối của sản phẩm.

### 10.1. Những câu hỏi coverage cần ghi lại

| Khía cạnh | Câu hỏi |
| --- | --- |
| Source coverage | Có quét mọi source roots, module và generated source cần thiết không? |
| Bytecode coverage | Có phân tích đúng classfile version và artifact build không? |
| Dependency coverage | Classpath/module path có đầy đủ không? |
| Entry-point coverage | Controller, scheduled jobs, message listeners, CLI và callbacks có được nhận diện không? |
| Rule coverage | Rule cần đánh giá có bật và chạy không? |
| Path/model coverage | Có unresolved calls, unsupported APIs, reflection hoặc native code không? |
| Budget completeness | Có timeout, depth limit, solver UNKNOWN hoặc truncated paths không? |

### 10.2. Không chạy rule không đồng nghĩa không có FN trong mẫu đã quét

Nếu rule SQL injection bị disable, báo cáo không có SQL injection findings không chứng minh recall bằng 0 hoặc 100%. Thực tế là **không có dự đoán** từ rule ấy. Khi đánh giá công cụ, cần phân biệt:

- Rule chạy và không phát hiện positive fixture: có thể là FN.
- Rule không chạy hoặc fixture bị skip: **không có kết quả đo hợp lệ**.
- Rule chạy nhưng path unresolved: kết quả có thể incomplete/unknown.

### 10.3. Coverage không thay thế recall

Một analyzer có thể parse 100% file nhưng rule taint không hiểu StringBuilder propagation. Source coverage cao nhưng recall SQL injection thấp. Ngược lại, một rule chuyên biệt có thể bắt đúng mọi fixture nhưng chỉ chạy trên một module nhỏ. Cần báo **coverage và detection metrics cạnh nhau**.

## 11. Ground truth: làm sao biết cảnh báo đúng?

Ground truth là nhãn tham chiếu dùng để quyết định một candidate có positive thật hay không. Trong static analysis, xây ground truth khó vì code có thể phụ thuộc runtime configuration, framework, native calls, database semantics hoặc assumptions chưa được ghi.

### 11.1. Nguồn ground truth có thể dùng

1. **Curated fixtures:** ví dụ Java được thiết kế với oracle rõ, có positive/negative/boundary cases.
2. **Known vulnerabilities:** lỗi đã được xác minh và sửa trong lịch sử dự án, có bằng chứng tái hiện hoặc review.
3. **Expert adjudication:** chuyên gia độc lập đọc code, call path, deployment assumptions và phân loại.
4. **Mutation testing:** tạo biến thể có lỗi/đã sửa để kiểm tra rule có thay đổi kết quả đúng không.
5. **Reproducible runtime witness:** test hoặc exploit-safe reproduction chứng minh một đường cụ thể, nếu phù hợp và an toàn.

Không nguồn nào tự hoàn hảo. Fixture có thể quá nhân tạo; lịch sử bug có bias về lỗi đã được phát hiện; expert review có thể không biết production configuration; runtime test chỉ kiểm tra các input/path đã chạy.

### 11.2. Nhãn nên có hơn hai trạng thái

Một rubric triage thực tế có thể dùng:

| Nhãn | Ý nghĩa |
| --- | --- |
| `CONFIRMED_TRUE` | Có bằng chứng vi phạm property theo scope/assumptions. |
| `CONFIRMED_FALSE` | Có bằng chứng đường không vi phạm hoặc detector hiểu sai. |
| `DUPLICATE` | Cùng root cause đã được ghi nhận ở issue khác; vẫn giữ liên kết. |
| `OUT_OF_SCOPE` | Không thuộc scope/ownership đã định nghĩa. |
| `UNKNOWN` | Chưa đủ bằng chứng để kết luận. |
| `INCOMPLETE` | Thiếu build/model/target hoặc analyzer không hoàn tất. |

Khi tính precision/recall nhị phân, phải nói rõ xử lý `UNKNOWN`, `OUT_OF_SCOPE` và `DUPLICATE` như thế nào. Không tự động đẩy mọi `UNKNOWN` vào FP hoặc TN; làm vậy tạo bias.

### 11.3. Adjudication và bất đồng reviewer

Nên có ít nhất hai reviewer cho một mẫu quan trọng, rubric thống nhất, ghi lý do và cơ chế phân xử bất đồng. Có thể đo inter-rater agreement, nhưng không nên coi một con số agreement là bằng chứng ground truth tuyệt đối; nếu reviewer cùng dùng một giả định sai, họ vẫn đồng ý với nhau.

### 11.4. Tránh label leakage

Không để người gắn nhãn biết tool nào tạo finding nếu điều đó có thể làm họ thiên lệch. Khi benchmark so sánh nhiều tool, chuẩn hóa format finding, ẩn tên vendor trong giai đoạn adjudication khi có thể, và dùng cùng tiêu chí cho mọi candidate.

## 12. Thiết kế benchmark công cụ phân tích tĩnh Java

Một benchmark có giá trị cần mô phỏng **những tình huống công cụ sẽ gặp trong môi trường mục tiêu**, không chỉ chứa các ví dụ dễ mà người viết rule đã biết trước. Nên kết hợp fixture được kiểm soát với repository thực đã được review.

### 12.1. Hai loại tập dữ liệu bổ sung cho nhau

| Tập dữ liệu | Ưu điểm | Giới hạn |
| --- | --- | --- |
| **Curated fixture suite** | Oracle rõ, dễ tái lập, có thể tạo positive/negative/boundary có chủ đích. | Có thể đơn giản hóa quá mức, ít framework và library behavior. |
| **Real-world repository corpus** | Có build, dependency, framework, generated code và kiến trúc thật. | Ground truth khó, số lỗi đã biết thường thiên lệch về những lỗi từng bị phát hiện. |

Fixture cho biết rule có xử lý được một pattern cụ thể không; repository corpus cho biết tool có vận hành được trong bối cảnh thật không. Không nên chỉ dùng một trong hai để kết luận tổng thể.

### 12.2. Chọn fixture theo nhóm ngữ nghĩa

Với rule nullness, tập fixture nên có:

- Dereference không guard.
- Guard đúng với return/throw.
- Guard nhưng tiếp tục đi trên nhánh null.
- Gán lại biến sau guard.
- Alias/field mutation và callback nếu thuộc phạm vi rule.
- Return summary từ callee và nhiều implementation interface.

Với SQL injection:

- Source HTTP đi trực tiếp vào SQL concatenation.
- Source qua helper/StringBuilder/DTO mapper.
- Parameterized query đúng.
- SQL structure động (table/column/order) không qua allowlist.
- Sanitizer sai ngữ cảnh (HTML escaping thay cho SQL parameterization).
- Reflection/wrapper hoặc library target chưa phân giải.

Một fixture suite chỉ có source + concatenation + executeQuery trong cùng method sẽ không đánh giá được call graph, aliasing hay JDBC object modeling.

### 12.3. Chọn repository theo mục tiêu sử dụng

Corpus nên đại diện cho:

- Phiên bản Java/JDK và build systems mà tổ chức đang dùng.
- Quy mô project, module count, dependency graph và generated sources.
- Framework thực tế như web controllers, dependency injection, messaging và persistence.
- Kiểu kiến trúc (monolith, microservices, library, CLI, Android nếu nằm trong scope).
- Các nhóm rule cần đánh giá và độ phổ biến của chúng.

Không nên chỉ chọn một project “sạch” hoặc một project chứa rất nhiều lỗi. Cần có repository với **nợ kỹ thuật khác nhau**, mức độ trưởng thành khác nhau và ownership khác nhau.

### 12.4. Tránh train/test leakage trong benchmark

Nếu rule/model được tinh chỉnh trên cùng fixtures dùng để báo cáo kết quả cuối, precision/recall có thể bị lạc quan. Nên tách:

1. **Development set:** dùng để viết và điều chỉnh rule.
2. **Validation set:** dùng để chọn threshold/config.
3. **Held-out test set:** chỉ mở khi đánh giá cuối.

Khi một pattern được copy giữa nhiều fixture, cần nhóm theo root cause/template trước khi chia tập. Nếu bản sao của cùng một pattern xuất hiện ở cả train và test, kết quả có thể chỉ đo khả năng ghi nhớ pattern.

### 12.5. Stratified sampling và mẫu negative

Không nên lấy ngẫu nhiên findings rồi triage mà bỏ qua rule hiếm. Có thể phân tầng theo **rule, severity, module, source type, framework, finding age và confidence bucket**. Với negative examples, cần lấy cả:

- Code phổ biến có cấu trúc gần giống pattern nguy hiểm.
- Code có sanitizer đúng ngữ cảnh.
- Code unreachable hoặc guard đúng.
- API cùng tên nhưng khác owner/type.
- Generated/third-party code theo scope policy.

Negative sample chỉ gồm code hoàn toàn không giống pattern sẽ làm precision trông cao giả tạo vì tool không phải đối mặt với các ca khó.

### 12.6. Mẫu nhỏ cần kèm khoảng bất định

Nếu chỉ có 10 positive cases và tool phát hiện 9, recall 90% là một ước lượng trên mẫu nhỏ. Một vài case thay đổi có thể làm phần trăm biến động mạnh. Báo cáo nên hiển thị **support count**, khoảng tin cậy phù hợp và cách lấy mẫu; tránh xếp hạng công cụ theo một phần trăm không có ngữ cảnh.

## 13. Duplicate findings và cách chọn đơn vị đếm

Static analyzer có thể báo nhiều finding từ một root cause. Nếu không chuẩn hóa, công cụ tạo nhiều path hoặc nhiều vị trí có thể bị đánh giá precision thấp hơn dù chúng cùng mô tả một vấn đề.

### 13.1. Ví dụ một root cause, nhiều finding

```java
static void queryA(Statement statement, String input) throws SQLException {
    statement.executeQuery("SELECT * FROM a WHERE name='" + input + "'");
}

static void queryB(Statement statement, String input) throws SQLException {
    statement.executeQuery("SELECT * FROM b WHERE owner='" + input + "'");
}
```

Giả sử hai method được copy từ cùng một template lỗi và team quyết định sửa chung bằng một abstraction an toàn. Tool A báo hai sink findings; Tool B gộp thành một issue ở helper. Để so sánh, cần biết mục tiêu:

- **Finding-level:** mỗi sink/flow được đếm riêng.
- **Root-cause-level:** những findings có cùng nguyên nhân được nhóm.
- **Fix-level:** số hành động sửa độc lập cần thực hiện.

Không có đơn vị duy nhất đúng cho mọi use case. Với security coverage, đếm theo sink/flow có thể quan trọng vì từng endpoint là một đường khai thác. Với workload triage, root-cause grouping giúp đo số việc kỹ sư thực sự phải làm.

### 13.2. Deduplication có thể làm sai precision nếu quá rộng

Nếu hai findings có cùng rule ID và file nhưng ở hai sink khác nhau, gộp chúng thành một issue có thể che một vulnerability chưa được sửa. Nếu gộp chỉ theo message text, các findings khác root cause có thể bị trộn. Cần định nghĩa fingerprint và xác minh việc grouping không làm **mất đường dẫn hoặc location**.

### 13.3. Báo cáo cả counts trước và sau dedup

| Metric | Câu hỏi |
| --- | --- |
| Raw findings | Analyzer phát ra bao nhiêu finding/path? |
| Deduplicated issues | Có bao nhiêu issue sau grouping? |
| Confirmed root causes | Có bao nhiêu nguyên nhân đã xác minh? |
| Action items | Có bao nhiêu hành động sửa độc lập? |

Precision có thể được tính theo finding hoặc issue, nhưng phải ghi rõ. Nếu một tool gộp issue còn tool khác không gộp, so sánh raw counts không công bằng; ngược lại chỉ so issue count có thể che độ bao phủ từng sink.

## 14. Triage rubric: biến cảnh báo thành nhãn có thể dùng

### 14.1. Quy trình review một finding

1. Xác minh **rule ID, vị trí, version và scope**.
2. Đọc diagnostic, call path, source/sink hoặc abstract state.
3. Xác định input và path condition làm vấn đề xảy ra.
4. Đối chiếu contract, API semantics, framework config và deployment assumptions.
5. Gắn nhãn TP/FP/unknown/out-of-scope/duplicate theo rubric.
6. Ghi severity, exploitability, owner, actionability và lý do.
7. Nếu không chắc, chuyển reviewer thứ hai thay vì ép thành TP/FP.

### 14.2. Rubric nhãn kỹ thuật

| Nhãn | Tiêu chí tối thiểu | Có đưa vào TP/FP không? |
| --- | --- | --- |
| `TP_CONFIRMED` | Có path/bằng chứng vi phạm property theo assumptions. | TP |
| `FP_CONFIRMED` | Có bằng chứng rule hiểu sai hoặc path không thể xảy ra. | FP |
| `UNKNOWN` | Chưa phân giải được input/target/contract. | Chưa tính cho tới khi có policy xử lý rõ |
| `INCOMPLETE` | Scan không hoàn tất, parser/model/budget thiếu. | Không coi là negative |
| `DUPLICATE` | Trùng root cause đã ghi nhận. | Xử lý theo đơn vị đếm đã chọn |
| `OUT_OF_SCOPE` | Không thuộc scope/ownership đánh giá. | Loại theo policy, phải báo số lượng |

### 14.3. Rubric usefulness

Ngoài nhãn kỹ thuật, đánh giá:

| Mức | Mô tả |
| --- | --- |
| **Actionable now** | Vị trí, bằng chứng, owner và hướng sửa đủ rõ để bắt đầu xử lý. |
| **Actionable after context** | Cần thêm một lần trao đổi hoặc xác minh môi trường. |
| **Low actionability** | Diagnostic mơ hồ, không có đường dẫn hoặc thiếu model evidence. |
| **Not actionable by this team** | Vendor/generated/outside ownership nhưng vẫn có thể là TP. |

Một TP không actionable vẫn được tính TP trong technical precision nếu oracle xác nhận đúng. Nó được tính thấp trong useful rate theo định nghĩa riêng. Hai nhãn không được gộp.

### 14.4. Reviewer agreement và adjudication

Nếu hai reviewer không đồng ý, cần lưu cả lý do ban đầu, quyết định cuối và bằng chứng. Có thể dùng Cohen's kappa hoặc thống kê agreement khác khi thiết kế nghiên cứu phù hợp, nhưng metric agreement cũng phụ thuộc prevalence và phân bố nhãn. Không dùng agreement cao để thay thế ground-truth quality.

### 14.5. Tính nhất quán qua thời gian

Rubric nên có version. Khi thay định nghĩa positive, scope hoặc cách gộp duplicate, hãy tính lại metric lịch sử nếu có thể hoặc ghi rõ mốc so sánh bị đứt. Nếu một finding trước đây được gắn FP nhưng sau đó rule được định nghĩa rộng hơn, không nên âm thầm đổi nhãn mà không ghi lý do.

## 15. Worked example: tính precision, recall và useful rate

Một đội đánh giá tool SAST trên bộ fixture Java có ground truth độc lập:

| Thành phần | Số lượng |
| --- | ---: |
| Positive cases | 50 |
| Negative cases | 450 |
| Tool báo positive | 70 |
| TP | 40 |
| FP | 30 |
| FN | 10 |
| TN | 420 |

### 15.1. Tính precision

\[
\text{Precision}=\frac{40}{40+30}=\frac{40}{70}\approx57.1\%
\]

### 15.2. Tính recall

\[
\text{Recall}=\frac{40}{40+10}=\frac{40}{50}=80\%
\]

### 15.3. Tính specificity và accuracy

\[
\text{Specificity}=\frac{420}{420+30}=\frac{420}{450}\approx93.3\%
\]

\[
\text{Accuracy}=\frac{40+420}{500}=92\%
\]

Accuracy 92% có vẻ cao, nhưng precision chỉ 57.1%. Đây là ví dụ mất cân bằng: số negative lớn làm accuracy cao dù một phần đáng kể cảnh báo là FP.

### 15.4. Tính F1

\[
F_1=2\times\frac{0.571\times0.8}{0.571+0.8}\approx66.7\%
\]

### 15.5. Tính useful rate theo rubric

Trong 40 TP:

- 28 findings được xác nhận và có thể hành động ngay.
- 8 findings đúng nhưng cần thêm context.
- 4 findings đúng nhưng thuộc ownership của nhóm khác.
- 30 findings là FP.

Nếu định nghĩa actionable now là tử số:

\[
\text{Actionable Rate}=\frac{28}{70}=40\%
\]

Technical precision vẫn là 57.1%. Actionable rate 40% cho thấy reviewer chỉ có thể bắt đầu sửa ngay 28/70 cảnh báo. Nếu nhóm muốn tính cả findings cần thêm context là hữu ích, cần đặt tên metric khác và ghi rõ numerator.

### 15.6. Đọc kết quả đúng cách

- Recall 80% nghĩa là 10/50 positive cases trong fixture bị bỏ sót.
- Precision 57.1% nghĩa là 30/70 cảnh báo là FP theo oracle.
- Specificity 93.3% không làm FP count biến mất; 30 false positives vẫn cần triage.
- Accuracy 92% không đủ để kết luận tool tốt.
- Useful rate 40% phản ánh khả năng hành động, không thay technical precision.

## 16. So sánh hai công cụ: không chọn theo một metric đơn lẻ

Giả sử hai công cụ được chạy trên cùng corpus, cùng scope và cùng ground truth:

| Metric | Tool A | Tool B |
| --- | ---: | ---: |
| TP | 45 | 42 |
| FP | 55 | 18 |
| FN | 5 | 8 |
| Precision | 45% | 70% |
| Recall | 90% | 84% |
| Findings actionable now | 30 | 35 |
| Median triage time/finding | 12 phút | 6 phút |
| Critical FN | 1 | 0 |

Tool A có recall cao hơn 6 điểm phần trăm; Tool B có precision cao hơn 25 điểm, nhiều findings actionable hơn và không bỏ sót Critical trong mẫu này. Quyết định phụ thuộc mục tiêu:

- Nếu tổ chức cần **không bỏ sót** và có đội triage lớn, có thể chọn Tool A hoặc chạy cả hai.
- Nếu chi phí reviewer là nút thắt, Tool B có thể tạo workflow hiệu quả hơn.
- Nếu Critical misses là tiêu chí chặn, Tool B có lợi thế trong bộ mẫu này, nhưng cần đủ mẫu và kiểm tra độ tin cậy.

### 16.1. Cần so sánh trên cùng điều kiện

Đảm bảo các tool dùng cùng:

- Revision, source roots, generated sources và bytecode artifacts.
- JDK, compiler flags, dependency/classpath/module path.
- Entry points, framework configuration và library models tương đương.
- Rule categories và định nghĩa property tương đương.
- Ground truth, unit of counting, dedup policy và triage rubric.

Nếu không thể làm cho rule set tương đương, báo cáo phải nói rõ **phạm vi rule khác nhau**; không gộp metric rồi kết luận tool nào “chính xác hơn” nói chung.

### 16.2. Tách quality khỏi operational fit

Một tool có precision/recall tốt nhưng không tích hợp được với build, IDE hoặc CI có thể không được dùng hiệu quả. Đánh giá lựa chọn nên có thêm:

- Runtime, memory và độ ổn định.
- Hỗ trợ Java/JDK/build system và framework.
- Chất lượng diagnostic, source mapping và call path.
- Khả năng baseline, dedup, suppression và policy gate.
- Khả năng xuất SARIF/JSON hoặc định dạng có thể tích hợp.
- Chi phí license, vận hành, cập nhật model và hỗ trợ.

Đây là **tiêu chí phù hợp vận hành**, không phải thành phần precision/recall. Hãy giữ hai nhóm kết quả riêng để không làm metric khó giải thích.

## 17. Đưa metric vào IDE, build và CI

### 17.1. IDE: ưu tiên tốc độ và ngữ cảnh ngay tại code

IDE thường chạy rule cục bộ hoặc incremental để phản hồi nhanh. Vì code có thể chưa compile hoàn chỉnh, kết quả có thể tạm thời hoặc thiếu classpath. Khi hiển thị diagnostic, cần:

- Đưa vị trí và rule ID rõ.
- Phân biệt finding có bằng chứng chắc với warning dựa trên incomplete context nếu tool hỗ trợ.
- Không diễn giải việc không có warning trong file đang mở thành recall cao của toàn project.
- Thu thập phản hồi người dùng có rubric (confirmed, false positive, duplicate, unknown), không chỉ nút “dismiss”.

Feedback từ IDE có thể hỗ trợ cải thiện useful rate, nhưng dismissal không tự chứng minh FP. Lập trình viên có thể dismiss vì thiếu thời gian, không phải vì cảnh báo sai.

### 17.2. Build: kiểm tra tái lập trên artifact đã xác định

Build nên ghi nhận:

- Revision, JDK, compiler options và dependency graph.
- Analyzer/rule/model versions.
- Scope file/module và các exclusions.
- Số findings raw, deduplicated và trạng thái completeness.
- Runtime, memory, parser failures và unresolved targets.

Nếu build chỉ chạy subset rule hoặc source roots, hãy ghi đúng subset ấy. Không dùng precision/recall của fixture để ngầm tuyên bố mọi build đều được phân tích đầy đủ.

### 17.3. CI: đo chất lượng của thay đổi và backlog riêng

CI có thể theo dõi:

| Nhóm metric | Câu hỏi |
| --- | --- |
| New finding precision | Cảnh báo mới trên PR có đúng và actionable không? |
| Required fixture recall | Rule có còn phát hiện các positive controls không? |
| Baseline/backlog | Nợ cũ thay đổi ra sao? |
| Coverage/completeness | Có file/rule/path bị skip hoặc unknown không? |
| Triage workload | Reviewer mất bao lâu và có bao nhiêu findings bị trả lại? |
| Risk | Có positive Critical/High nào bị bỏ sót hoặc bị gate lọc không? |

Đừng chỉ tối ưu số lượng cảnh báo mới. Một pipeline có thể đạt “không có finding mới” bằng cách disable rule hoặc bỏ module khỏi scope. Positive controls giúp phát hiện việc đó.

### 17.4. Định nghĩa gate bằng cả chất lượng và completeness

Một policy có thể yêu cầu:

1. Scanner chạy thành công và rule bắt buộc được bật.
2. Positive controls bắt buộc vẫn được phát hiện.
3. Không có finding mới vượt ngưỡng severity đã thống nhất.
4. Findings unknown/incomplete ở phạm vi bắt buộc được báo riêng hoặc làm gate fail.
5. Findings được baseline/suppress có lý do, owner và scope rõ.

Các điều kiện này không phải cấu hình chung cho mọi sản phẩm. Chúng là ví dụ về **hợp đồng chất lượng** mà một đội cần cụ thể hóa.

### 17.5. Theo dõi metric theo thời gian

Precision/useful rate trong production cần được lấy mẫu triage định kỳ. Khi tool version, rule set, scope, threshold hoặc repository mix đổi, metric có thể đổi dù chất lượng rule không thay đổi. Hãy ghi version và phân tích nguyên nhân trước khi so sánh.

## 18. Bài tập tự kiểm tra: tính metric và đọc đúng kết quả

### Bài 1 — Tính precision và recall

Một analyzer có TP=72, FP=18, FN=8, TN=402. Hãy tính precision và recall.

### Bài 2 — Tính specificity và FPR

Với dữ liệu Bài 1, hãy tính specificity và false positive rate.

### Bài 3 — Accuracy có thể gây hiểu lầm

Trong 10.000 method, có 100 method lỗi. Một tool không báo bất kỳ method nào. Accuracy và recall là bao nhiêu? Có thể kết luận tool hữu ích không?

### Bài 4 — Base rate thấp

Một rule có recall 90%, FPR 5%, prevalence 1%. Tính precision gần đúng. Vì sao kết quả thấp dù recall cao?

### Bài 5 — Tỷ lệ cảnh báo hữu ích

Tool tạo 80 findings. Review xác nhận 50 TP, 30 FP; trong 50 TP có 35 findings actionable ngay. Tính technical precision và actionable rate theo mẫu số toàn bộ findings.

### Bài 6 — F1

Precision=0.8 và recall=0.6. Tính F1. Nếu recall giảm xuống 0.3 còn precision giữ nguyên, F1 thay đổi thế nào?

### Bài 7 — Threshold

Một tool tăng threshold và số findings giảm từ 100 xuống 30. Có thể kết luận precision tăng và recall giảm không? Cần đo gì?

### Bài 8 — Rule hiếm

Một rule có 3 positive fixtures, phát hiện đủ cả 3. Có nên công bố recall 100% như bằng chứng mạnh không? Nên bổ sung gì?

### Bài 9 — Severity

Một finding SQL injection được gắn Critical nhưng review chứng minh source là hằng nội bộ không do user kiểm soát và không có đường taint. Finding này là TP hay FP theo rule taint? Severity có thay đổi nhãn không?

### Bài 10 — Unknown

Một finding có đường gọi qua reflection target chưa resolve. Reviewer không đủ thông tin để xác nhận. Có nên đưa vào FP để precision tăng/giảm? Cách ghi nhãn phù hợp?

### Bài 11 — Duplicate

Tool A báo 4 sink paths từ một root cause; Tool B gộp thành một issue. Nếu tính root-cause precision, cần chuẩn hóa gì trước khi so sánh?

### Bài 12 — Micro và macro

Rule A có 100 TP, 0 FP, 0 FN. Rule B có 1 TP, 9 FP, 9 FN. Vì sao micro-average có thể che chất lượng thấp của Rule B? Macro-average cho góc nhìn gì?

### Bài 13 — Ground truth và leakage

Một đội dùng 30 fixtures để điều chỉnh sanitizer model rồi dùng chính 30 fixtures ấy báo cáo recall. Vấn đề là gì? Thiết kế lại tập dữ liệu như thế nào?

### Bài 14 — Reviewer dismiss

Lập trình viên dismiss 40 cảnh báo trong IDE. Có thể coi 40 cảnh báo ấy là FP không? Cần quy trình nào để chuyển dismissal thành nhãn đánh giá?

### Bài 15 — Coverage và recall

Tool parse 100% source files nhưng bỏ qua generated mapper trong taint analysis. Có thể nói recall SQL injection của toàn hệ thống đã được đo đầy đủ không? Vì sao?

### Bài 16 — Tool A và Tool B

Tool A có precision 55%, recall 95%; Tool B có precision 82%, recall 78%. Đội có ít reviewer nhưng không được bỏ sót Critical SQL injection. Nên chọn ngay tool nào? Cần benchmark bổ sung gì?

### Bài 17 — Triage cost

Tool A có 120 findings, median triage 10 phút/finding. Tool B có 70 findings, median triage 8 phút/finding. Ước lượng tổng thời gian triage nếu dùng median làm xấp xỉ cho mọi finding. Vì sao đây chỉ là ước lượng?

### Bài 18 — PR gate

CI báo 0 findings mới nhưng scanner không chạy rule SQL injection vì thiếu dependency model. Có thể coi PR đạt gate security không? Nên ghi trạng thái gì?

### Bài 19 — Risk-weighted recall

Hai tool cùng bỏ sót 5/100 positives. Tool A bỏ sót 4 Critical và 1 Low; Tool B bỏ sót 0 Critical và 5 Low. Precision/recall chuẩn có khác nhau không? Metric bổ sung nào làm rõ rủi ro?

### Bài 20 — Viết báo cáo lựa chọn công cụ

Hãy nêu tối thiểu 8 thông tin cần có trong một báo cáo so sánh hai SAST tools để nhóm có thể đánh giá precision, recall, useful rate và khả năng vận hành công bằng.

<details>
<summary>Đáp án và giải thích</summary>

1. Precision = 72/(72+18) = **80%**. Recall = 72/(72+8) = **90%**.
2. Specificity = 402/(402+18) = 402/420 = **95.7%**. FPR = 18/420 = **4.3%**.
3. Accuracy = 9.900/10.000 = **99%**; recall = **0%**. Không thể coi hữu ích vì tool không phát hiện bất kỳ positive nào.
4. Precision = (0.9×0.01)/[(0.9×0.01)+(0.05×0.99)] = 0.009/0.0585 ≈ **15.4%**. Positive hiếm nên FP từ phần negative lớn hơn TP.
5. Technical precision = 50/80 = **62.5%**. Actionable rate = 35/80 = **43.75%**. Nếu dùng TP làm mẫu số, tỷ lệ TP actionable là 35/50 = 70%; cần đặt tên khác và ghi rõ mẫu số.
6. F1 = 2×(0.8×0.6)/(0.8+0.6) ≈ **0.686**. Khi recall=0.3, F1=2×(0.8×0.3)/(1.1) ≈ **0.436**; giảm vì recall thấp hơn.
7. Không thể kết luận chỉ từ số lượng. Cần gắn nhãn TP/FP/FN ở từng threshold, tính precision/recall và kiểm tra các positive controls dưới threshold mới.
8. Không nên coi là bằng chứng mạnh. Cần thêm positive cases đa dạng, boundary cases, repository thực và khoảng bất định/sample count.
9. **FP** theo oracle SQL taint đã nêu, vì không có untrusted source/path. Severity Critical không đổi nhãn TP/FP; nó là phân loại tác động riêng.
10. Không. Gắn **UNKNOWN** hoặc incomplete theo rubric, ghi unresolved target và không đưa tự động vào TN/FP.
11. Cần chuẩn hóa **unit of counting**, root-cause grouping, fingerprint, scope và cách xử lý nhiều sinks. Nên báo cả raw findings và deduplicated issues.
12. Rule A có nhiều samples và kết quả tốt nên micro-average bị nó chi phối. Macro-average cho Rule B trọng số ngang hơn và phơi bày precision/recall thấp; vẫn cần xem support count của từng rule.
13. Đây là **test leakage**: model được tối ưu trên chính tập dùng báo cáo. Tách development, validation và held-out test; nhóm các fixture cùng root cause trước khi chia.
14. Không. Dismiss có thể do thiếu thời gian hoặc ownership. Cần reviewer xác minh theo rubric, ghi TP/FP/unknown và lý do; chỉ sau adjudication mới đưa vào metric.
15. Không. Generated mapper là một phần đường data-flow có thể quan trọng; nếu bị bỏ khỏi rule, coverage thiếu. Cần báo phạm vi, bổ sung artifact/model hoặc ghi incomplete/out-of-scope có căn cứ.
16. Chưa thể chọn ngay. Tool A có recall cao nhưng cần xem Critical FN và chi phí triage; Tool B precision cao nhưng có thể bỏ sót nhiều hơn. Cần benchmark theo severity/risk, đủ positive Critical, useful rate, runtime và coverage.
17. Tool A: 120×10 = **1.200 phút (20 giờ)**. Tool B: 70×8 = **560 phút (9 giờ 20 phút)**. Đây chỉ là ước lượng vì median không phải mean; thời gian triage thường lệch, có grouping và findings có độ khó khác nhau.
18. Không. Đây là **INCOMPLETE** hoặc rule coverage failure; không có finding mới do rule không chạy không phải bằng chứng không có SQL injection.
19. Precision/recall chuẩn **giống nhau** nếu tổng TP/FP/FN tương ứng bằng nhau. Dùng breakdown theo severity hoặc risk-weighted FN cost/recall để thấy Tool B bỏ sót ít Critical hơn.
20. Ít nhất: revision/corpus; JDK/build/classpath; rule/property scope; TP/FP/FN/TN theo rule; precision/recall và support count; useful/actionable rate; dedup/unit of counting; severity/risk breakdown; coverage/completeness; runtime/memory; triage effort; tool/rule/model versions và threshold.

</details>

## 19. Tổng kết: metric có ý nghĩa khi định nghĩa và dữ liệu đáng tin

**Precision** đo tỷ lệ cảnh báo đúng trong số cảnh báo đã phát ra; **recall** đo tỷ lệ vấn đề thật được phát hiện. Confusion matrix giúp phân biệt TP, FP, FN và TN. Specificity, FPR, NPV, accuracy, F1 và F-beta bổ sung những góc nhìn khác, nhưng không có metric nào thay thế việc xác định đúng positive, scope và ground truth.

Tỷ lệ cảnh báo hữu ích nên được đo riêng với technical precision. Một finding có thể đúng nhưng khó hành động, trùng root cause hoặc ngoài ownership. Base rate thấp có thể làm precision production thấp ngay cả khi recall và FPR có vẻ tốt; threshold, severity và dedup cũng làm thay đổi cách người dùng nhìn kết quả. Vì vậy hãy báo cáo **metric theo rule, severity, sample count, coverage, completeness và chi phí triage**, không chỉ một phần trăm tổng hợp.

Khi đánh giá công cụ phân tích tĩnh Java, kết hợp **curated fixtures** với **repository thực**, tách development/validation/held-out test, xây ground truth bằng rubric độc lập và giữ unknown/incomplete như trạng thái riêng. So sánh công cụ trên cùng revision, JDK, classpath, rule scope và đơn vị đếm; kiểm tra positive controls để bảo đảm rule không bị tắt hoặc bỏ sót những đường quan trọng.

Một lựa chọn tốt không chỉ có precision/recall cao trên benchmark. Nó còn cần tạo diagnostic đủ rõ, bao phủ đúng code và dependency mục tiêu, hoàn tất ổn định trong IDE/build/CI, và giữ chi phí triage ở mức đội có thể xử lý. **Tỷ lệ cảnh báo hữu ích là kết quả của cả chất lượng phát hiện lẫn khả năng biến bằng chứng thành hành động**, chứ không phải số cảnh báo thấp hay một dashboard xanh.
