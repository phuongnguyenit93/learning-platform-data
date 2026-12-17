# Viết báo cáo lựa chọn mô hình với bằng chứng và giới hạn khái quát

## Mục tiêu bài học

Trong **AI_MACHINE_LEARNING**, ta chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển; sau đó phân tích sai số và khả năng khái quát hóa. Sau khi có bảng metric, nhóm phát triển vẫn phải trả lời một câu hỏi khó hơn: nên chọn mô hình nào cho mục tiêu sử dụng đã xác định, bằng chứng nào hỗ trợ lựa chọn đó và những điều gì chưa thể kết luận?

Một báo cáo lựa chọn mô hình tốt không chỉ xếp hạng các candidate theo một con số. Nó kết nối mục tiêu nghiệp vụ với thiết kế đánh giá, mô tả dữ liệu và population, giải thích metric, trình bày độ bất định, kiểm tra độ vững, xem xét fairness và chi phí vận hành, rồi nêu giới hạn của bằng chứng. Báo cáo phải giúp người đọc phân biệt điều đã được đo, điều được suy luận từ kết quả và điều vẫn chưa được kiểm chứng.

Bài học này hướng dẫn xây dựng báo cáo có thể kiểm toán và hỗ trợ quyết định. Ta sẽ tổ chức bằng chứng theo mức độ liên quan, phân tích chênh lệch giữa mô hình, đánh giá khả năng khái quát sang dữ liệu mới, mô tả rủi ro và viết khuyến nghị có điều kiện. Ví dụ số trong bài chỉ nhằm minh họa cách trình bày; không đại diện cho kết quả của một hệ thống thực tế.

Sau bài học, bạn có thể:

1. Chuyển yêu cầu thực tế thành tiêu chí lựa chọn mô hình có thể kiểm chứng.
2. Phân biệt kết quả train, validation, test, external validation và prospective evaluation.
3. Mô tả dataset, cohort, target, thời điểm dự đoán và population mục tiêu.
4. Trình bày metric chính, metric phụ, threshold và ý nghĩa thực tế của chênh lệch.
5. Diễn giải uncertainty, paired comparison và giới hạn của kiểm định thống kê.
6. Đánh giá khả năng khái quát qua thời gian, nhóm dữ liệu và điều kiện triển khai.
7. Báo cáo calibration, fairness, robustness và chi phí vận hành.
8. Phân biệt bằng chứng hỗ trợ lựa chọn với giả định chưa được xác nhận.
9. Viết khuyến nghị có điều kiện, mức tin cậy và kế hoạch kiểm chứng tiếp theo.
10. Tạo báo cáo lựa chọn mô hình rõ ràng, tái lập và hữu ích cho người ra quyết định.

## 1. Báo cáo lựa chọn mô hình trả lời câu hỏi nào?

### 1.1. Từ bảng điểm đến quyết định

Một bảng so sánh có thể cho thấy Model A có F1 cao hơn Model B. Nhưng người ra quyết định cần biết:

- F1 được đo trên dữ liệu nào?
- Chênh lệch có ổn định hay chỉ xuất hiện ở một split?
- Metric có phản ánh chi phí của từng loại lỗi không?
- Model có hoạt động tốt ở population mục tiêu không?
- Có nhóm nào bị giảm chất lượng đáng kể không?
- Model có đáp ứng latency, memory, throughput và yêu cầu vận hành không?
- Điều gì xảy ra khi dữ liệu thay đổi?

Báo cáo cần nối các câu trả lời thành một lập luận có thể kiểm tra. Nếu bằng chứng chưa đủ, kết luận phù hợp có thể là chưa chọn được winner hoặc chỉ cho phép thử nghiệm giới hạn.

### 1.2. Bốn câu hỏi cốt lõi

Một báo cáo nên làm rõ bốn câu hỏi:

1. **Mục tiêu:** mô hình được chọn để giải quyết quyết định hoặc quy trình nào?
2. **Bằng chứng:** kết quả nào đã được đo theo giao thức nào?
3. **Giới hạn:** dữ liệu, thiết kế đánh giá hoặc điều kiện nào hạn chế kết luận?
4. **Hành động:** nên triển khai, thử nghiệm có giám sát, thu thập thêm dữ liệu hay đánh giá lại?

Nếu thiếu một trong bốn phần, người đọc có thể hiểu sai mức độ chắc chắn của khuyến nghị.

### 1.3. Phân biệt mô hình tốt nhất và mô hình phù hợp nhất

Mô hình có metric cao nhất chưa chắc là lựa chọn phù hợp. Ví dụ:

- Model A có PR-AUC nhỉnh hơn nhưng latency vượt SLA.
- Model B có metric thấp hơn rất ít nhưng ổn định hơn giữa các giai đoạn.
- Model C có calibration tốt hơn, phù hợp với quyết định dựa trên xác suất.
- Model D có hiệu năng tổng tốt nhưng thiếu bằng chứng ở nhóm có rủi ro cao.

Lựa chọn cần xét các ràng buộc đã xác định trước. Không nên tạo một điểm tổng hợp tùy ý sau khi xem kết quả để hợp thức hóa candidate yêu thích.

### 1.4. Đơn vị kết luận

Nêu rõ kết luận áp dụng cho:

- Một model artifact và một phiên bản cụ thể.
- Một pipeline gồm preprocessing, model và threshold.
- Một dataset/cohort và khoảng thời gian.
- Một môi trường hoặc một khu vực triển khai.
- Một loại quyết định có human review hay không.

Không suy rộng kết luận về một pipeline cụ thể thành tuyên bố rằng thuật toán đó luôn tốt hơn trong mọi bối cảnh.

## 2. Xác định quyết định và tiêu chí lựa chọn

### 2.1. Mô tả quyết định sử dụng

Trước khi chọn metric, hãy mô tả:

- Ai hoặc hệ thống nào sử dụng dự đoán?
- Dự đoán được tạo tại thời điểm nào?
- Dự đoán dẫn đến hành động gì?
- Hành động có thể đảo ngược không?
- Ai chịu trách nhiệm khi model sai?
- Có bước review hoặc escalation không?

Ví dụ, một mô hình phân loại yêu cầu hỗ trợ có thể chỉ sắp xếp hàng đợi. Một mô hình đánh giá rủi ro tín dụng có thể ảnh hưởng đến quyết định có tác động lớn hơn. Hai tình huống không nên dùng cùng một tiêu chí lựa chọn chỉ vì cùng là classification.

### 2.2. Phân loại tiêu chí

Nên chia tiêu chí thành ba nhóm:

| Nhóm | Ví dụ | Cách sử dụng |
|---|---|---|
| Tiêu chí bắt buộc | SLA, giới hạn latency, yêu cầu bảo mật, ngưỡng recall tối thiểu | Candidate không đạt bị loại hoặc cần biện pháp bổ sung |
| Mục tiêu tối ưu | PR-AUC, MAE, chi phí xử lý, thời gian phản hồi | Dùng để so sánh các candidate đạt điều kiện |
| Tiêu chí theo dõi | Drift, subgroup metrics, tỷ lệ fallback, calibration | Theo dõi trong pilot và production |

Tách điều kiện bắt buộc khỏi mục tiêu tối ưu giúp tránh bù trừ một rủi ro nghiêm trọng bằng một metric đẹp.

### 2.3. Chọn metric chính

Metric chính phải phù hợp với quyết định:

- False negative gây hậu quả lớn: cân nhắc recall hoặc giới hạn false negative rate.
- False positive tạo chi phí xử lý: cân nhắc precision hoặc workload.
- Cần xếp hạng trường hợp hiếm: PR-AUC hoặc Average Precision.
- Cần phân biệt thứ tự score: ROC-AUC.
- Cần xác suất có ý nghĩa: log loss, Brier score và calibration.
- Regression với lỗi lớn đặc biệt tốn kém: RMSE hoặc metric cost-sensitive.
- Regression cần sai số dễ diễn giải: MAE theo đơn vị nghiệp vụ.

Không chọn metric chỉ vì nó phổ biến hoặc dễ đạt điểm cao.

### 2.4. Định nghĩa metric chính xác

Báo cáo cần ghi:

- Tên metric và thư viện/scorer nếu liên quan.
- Positive label hoặc thứ tự nhãn.
- Macro, micro hay weighted averaging.
- Threshold và cách chọn threshold.
- Sample weights.
- Tập dữ liệu và số mẫu.
- Hướng tốt hơn/xấu hơn.

Ví dụ, Average Precision từ scikit-learn không hoàn toàn đồng nhất với mọi cách tính diện tích hình thang dưới precision-recall curve. Tên scorer cần được ghi chính xác để người đọc tái lập.

### 2.5. Định nghĩa chênh lệch có ý nghĩa thực tế

Một cải thiện 0,002 có thể quan trọng trong hệ thống quy mô lớn, nhưng có thể không đáng kể nếu chi phí triển khai tăng mạnh. Xác định trước:

- Mức cải thiện tối thiểu có ý nghĩa.
- Mức suy giảm tối đa chấp nhận được ở metric phụ.
- Giới hạn latency/memory.
- Ngưỡng subgroup hoặc safety metric.
- Chi phí vận hành và review bổ sung.

Đây là tiêu chí quyết định, không phải ngưỡng thống kê tự động.

## 3. Phân tầng bằng chứng

### 3.1. Train performance

Train performance cho biết mô hình khớp dữ liệu huấn luyện đến mức nào. Nó hữu ích để chẩn đoán underfitting hoặc overfitting, nhưng không phải bằng chứng chính về hiệu năng trên dữ liệu chưa thấy.

Không chọn model chỉ vì train score cao.

### 3.2. Validation và cross-validation

Validation được dùng trong quá trình phát triển để:

- Chọn model family.
- Tuning hyperparameters.
- Chọn feature set.
- Chọn threshold hoặc calibration method.
- So sánh các pipeline.

Cross-validation giúp đánh giá độ nhạy với cách chia dữ liệu trong development. Tuy nhiên, nếu nhiều quyết định được đưa ra sau khi xem CV scores, kết quả CV có thể trở nên lạc quan do model selection.

### 3.3. Test lockbox

Test lockbox là tập được giữ lại để đánh giá lựa chọn đã khóa. Báo cáo cần nêu:

- Test được tách trước hay sau các bước phát triển?
- Có bao nhiêu lần xem test?
- Test có ảnh hưởng đến feature, model hoặc threshold không?
- Có mẫu hoặc entity trùng với train qua một nguồn khác không?

Nếu test đã được dùng nhiều lần để lựa chọn, không nên mô tả nó như đánh giá độc lập hoàn toàn. Cần một holdout mới hoặc đánh giá trên cohort tương lai.

### 3.4. External validation

External validation đánh giá model trên nguồn dữ liệu hoặc tổ chức độc lập hơn với development data. Nó có thể cung cấp bằng chứng về khả năng chuyển sang bối cảnh khác, nhưng cần mô tả:

- Nguồn và thời gian dữ liệu.
- Khác biệt population.
- Khác biệt quy trình thu thập và nhãn.
- Feature availability.
- Có cần điều chỉnh/calibration lại không.

External validation trên một nguồn vẫn không chứng minh khả năng khái quát đến mọi khu vực hoặc thời điểm.

### 3.5. Prospective hoặc pilot evaluation

Đánh giá theo thời gian thực hoặc pilot có giám sát kiểm tra model trong điều kiện gần triển khai hơn:

- Dữ liệu đến theo luồng thực tế.
- Latency và failure rate được đo.
- Human review và fallback được quan sát.
- Data drift và operational incidents được ghi nhận.

Pilot không tự động chứng minh hiệu quả nhân quả hoặc lợi ích nghiệp vụ. Nếu cần đánh giá tác động của việc sử dụng model, có thể cần thiết kế thử nghiệm phù hợp, chẳng hạn randomized rollout hoặc một thiết kế quasi-experimental có giả định rõ.

### 3.6. Không gộp mọi bằng chứng thành một mức

Nên trình bày nguồn bằng chứng theo từng loại:

| Nguồn | Điều nó hỗ trợ | Điều nó chưa chứng minh |
|---|---|---|
| Train | Mức fit trên dữ liệu đã thấy | Generalization |
| CV/validation | So sánh trong development protocol | Hiệu năng độc lập sau model selection |
| Test lockbox | Hiệu năng trên holdout đã khóa | Mọi population tương lai |
| External validation | Chuyển giao sang nguồn độc lập cụ thể | Tính phổ quát |
| Prospective pilot | Khả năng hoạt động trong luồng triển khai | Tác động nhân quả dài hạn nếu chưa thiết kế để đo |

## 4. Mô tả dữ liệu và phạm vi khái quát

### 4.1. Dataset và cohort

Ghi tối thiểu:

- Dataset ID/version.
- Nguồn dữ liệu và owner.
- Khoảng thời gian.
- Số lượng mẫu và entity duy nhất.
- Điều kiện inclusion/exclusion.
- Target, label maturity và horizon.
- Missingness và duplicate policy.
- Checksum hoặc cách xác minh snapshot.

Không chỉ ghi “dùng dataset nội bộ” vì người đọc không thể đánh giá tính đại diện.

### 4.2. Population mục tiêu

So sánh population của dữ liệu đánh giá với population triển khai:

- Địa lý và kênh tiếp nhận.
- Loại khách hàng hoặc entity.
- Thời gian.
- Thiết bị, sản phẩm hoặc quy trình.
- Tỷ lệ lớp và mức độ thiếu dữ liệu.

Nếu population khác nhau, giải thích khác biệt có thể ảnh hưởng đến kết quả thế nào.

### 4.3. Đơn vị độc lập

Một dataset có nhiều hàng không có nghĩa có nhiều quan sát độc lập. Nếu mỗi người có nhiều sự kiện, số entity độc lập có thể nhỏ hơn nhiều so với số hàng.

Báo cáo cần nêu cả row count và số group/entity. Split và uncertainty analysis phải phản ánh cấu trúc phụ thuộc này, ví dụ group split hoặc cluster bootstrap.

### 4.4. Thời điểm và label delay

Với dữ liệu thời gian, nêu:

- Ngày index.
- Feature observation window.
- Outcome window.
- Label availability delay.
- Train/validation/test cutoff.
- Gap hoặc embargo nếu có.

Không dùng thông tin phát sinh sau thời điểm dự đoán để tạo feature. Một test ngẫu nhiên có thể cho điểm cao nhưng không đại diện cho triển khai trong tương lai.

### 4.5. Tính đại diện và giới hạn

Nêu nhóm hoặc bối cảnh chưa được đại diện đầy đủ:

- Nhóm có số mẫu nhỏ.
- Khu vực không có trong dữ liệu.
- Giai đoạn thị trường khác biệt.
- Thiết bị hoặc kênh mới.
- Trường hợp hiếm hoặc phân bố ngoài miền.

Không kết luận “model khái quát tốt” chỉ từ một test split cùng nguồn với train.

## 5. Thiết kế đánh giá và nguy cơ rò rỉ

### 5.1. Split phải khớp câu hỏi triển khai

Chọn split theo cấu trúc dữ liệu:

- Stratified split cho mẫu độc lập và classification mất cân bằng.
- Group split cho entity có nhiều bản ghi.
- Time-based split cho dự báo tương lai.
- Spatial hoặc site-based split khi địa điểm là nguồn khác biệt.

Báo cáo cần nêu lý do chọn split và giới hạn của nó.

### 5.2. Preprocessing chỉ fit trên train

Imputation, scaling, encoding, feature selection, PCA và resampling phải fit trong training fold. Dùng Pipeline để tránh validation information ảnh hưởng vào quá trình fit.

Nếu preprocessing được fit trên toàn bộ dữ liệu trước split, metric có thể bị leakage và không còn là bằng chứng độc lập.

### 5.3. Tuning và model selection

Ghi:

- Search space.
- Số trial.
- CV strategy.
- Metric dùng chọn best candidate.
- Early stopping.
- Seed.
- Ngân sách compute.

Nếu nhiều candidate được thử và test được xem lặp lại, test có thể bị overfit qua quyết định của người phát triển. Nested CV hoặc một holdout độc lập mới có thể cần thiết.

### 5.4. Test chỉ được dùng sau khi khóa

Trước test evaluation, khóa:

- Model pipeline.
- Feature list.
- Hyperparameters.
- Threshold.
- Calibration.
- Post-processing.
- Primary metric.

Nếu sau khi xem test mà thay đổi bất kỳ phần nào, test đó đã tham gia vào development; cần ghi rõ và dùng dữ liệu độc lập mới cho kết luận cuối.

### 5.5. Baseline và reference point

So sánh candidate với baseline hợp lý:

- Quy tắc nghiệp vụ hiện tại.
- Dummy predictor.
- Model đang vận hành.
- Model đơn giản dễ giải thích.

Một model mới có metric cao hơn model yếu không đủ chứng minh nó tạo giá trị. Cần biết nó có cải thiện so với quy trình hiện tại hay không.

## 6. Trình bày kết quả metric

### 6.1. Bảng kết quả cần đủ ngữ cảnh

Một bảng không nên chỉ có tên model và điểm số. Nên ghi:

| Model | Primary metric | Secondary metric | Test N | Latency | Ghi chú |
|---|---:|---:|---:|---:|---|
| Baseline | Giá trị đo | Giá trị đo | N | ms/request | Reference |
| Candidate A | Giá trị đo | Giá trị đo | N | ms/request | Pipeline version |
| Candidate B | Giá trị đo | Giá trị đo | N | ms/request | Pipeline version |

Các giá trị cần lấy từ lần chạy thực tế. Không điền số minh họa vào báo cáo dự án như thể là kết quả đã đo.

### 6.2. Báo cáo metric chính và metric phụ

Metric chính dùng cho quyết định xếp hạng. Metric phụ giúp phát hiện trade-off:

- Precision và recall.
- False positive/false negative counts.
- Calibration.
- Error theo nhóm.
- Latency và memory.
- Coverage hoặc tỷ lệ fallback.

Nếu model thắng metric chính nhưng vi phạm một constraint bắt buộc, cần nêu rõ không đạt điều kiện lựa chọn.

### 6.3. Threshold và operating point

Với classification, báo:

- Score metric không phụ thuộc threshold, nếu có.
- Threshold đã dùng.
- Cách chọn threshold.
- Confusion matrix.
- Precision/recall tại operating point.
- Tỷ lệ quyết định tự động và tỷ lệ chuyển review.

Threshold được tối ưu trên validation hoặc out-of-fold predictions, không tối ưu trực tiếp trên test.

### 6.4. Regression và scale

Với regression, ghi metric theo đơn vị target và giải thích mức sai số có ý nghĩa gì trong nghiệp vụ. Nếu target đã log-transform hoặc chuẩn hóa, phải nêu metric được tính trên thang nào và có inverse transform hay không.

### 6.5. Không xếp hạng khi metric không cùng quy ước

Hai giá trị chỉ so sánh được khi cùng:

- Dataset và sample IDs.
- Target và horizon.
- Metric implementation.
- Positive label/averaging.
- Sample weights.
- Threshold policy.

Nếu một trong các yếu tố khác nhau, hãy đánh dấu bảng là không so sánh trực tiếp hoặc chạy lại theo protocol chung.

## 7. Độ bất định và ý nghĩa của chênh lệch

### 7.1. Một điểm số là một ước lượng

Metric trên test là ước lượng từ một mẫu. Nó chịu ảnh hưởng của:

- Số lượng mẫu.
- Độ mất cân bằng.
- Phụ thuộc giữa các mẫu.
- Cách chia tập.
- Randomness trong thuật toán.
- Model selection.

Không trình bày nhiều chữ số thập phân để tạo cảm giác chính xác vượt quá bằng chứng.

### 7.2. Variability qua folds hoặc seeds

Báo cáo có thể trình bày mean, standard deviation, median, quantiles và số lần chạy. Cần nói rõ biến động đó đến từ split, seed, training run hay tất cả các yếu tố.

Standard deviation giữa các folds không tự động là confidence interval của hiệu năng trên population. Các fold training sets thường chồng lấn nên không độc lập hoàn toàn.

### 7.3. Paired comparison

Khi hai model dự đoán cùng mẫu, so sánh chênh lệch theo từng sample ID. Cách này tận dụng việc hai dự đoán chịu chung độ khó của từng mẫu.

Có thể dùng paired bootstrap để ước lượng phân phối của metric difference. Nếu dữ liệu có nhiều hàng trên cùng entity, bootstrap theo entity thay vì từng hàng. Với dữ liệu thời gian, xem xét block-based resampling hoặc đánh giá theo các giai đoạn.

### 7.4. Khoảng tin cậy và effect size

Báo:

- Metric của từng model.
- Chênh lệch giữa model được chọn và baseline.
- Confidence interval hoặc bootstrap interval nếu phương pháp phù hợp.
- Effect size.
- Số mẫu/entity và cách lấy mẫu.

Không chỉ báo p-value. Một chênh lệch có ý nghĩa thống kê có thể quá nhỏ để tạo giá trị thực tế; ngược lại, một chênh lệch đáng quan tâm có thể có khoảng bất định rộng do dữ liệu ít.

### 7.5. Nhiều phép so sánh

Khi thử nhiều model, feature set, threshold và slice, khả năng tìm thấy kết quả tốt tình cờ tăng. Báo cáo cần nói:

- Bao nhiêu candidate đã được thử.
- Tiêu chí lựa chọn.
- Test có được xem nhiều lần không.
- Có điều chỉnh multiple comparisons không.
- Có đánh giá xác nhận độc lập không.

Không chọn candidate chỉ vì nó có metric cao nhất trong một tập lớn phép thử mà không tính đến selection bias.

### 7.6. Quy tắc khi chênh lệch nhỏ

Nếu chênh lệch nằm trong vùng không có ý nghĩa thực tế hoặc khoảng bất định bao gồm cả lợi ích và suy giảm đáng kể, báo cáo nên nói chưa có bằng chứng rõ để khẳng định model này vượt model kia.

Khi đó có thể ưu tiên model đơn giản hơn, rẻ hơn hoặc dễ giám sát hơn nếu các tiêu chí này đã được xác định trước. Đây là quyết định theo ràng buộc, không phải bằng chứng rằng model đơn giản có chất lượng dự đoán cao hơn.

## 8. Đánh giá khả năng khái quát hóa

### 8.1. Generalization trong cùng phân phối

Test split cùng nguồn thường kiểm tra khả năng dự đoán trên mẫu chưa thấy từ một phân phối tương tự. Nó không đảm bảo hiệu năng khi:

- Population thay đổi.
- Hệ thống thu thập dữ liệu thay đổi.
- Hành vi người dùng thay đổi.
- Chính sách hoặc sản phẩm thay đổi.
- Feature freshness giảm.

Phải nêu phạm vi generalization mà thiết kế đánh giá thực sự hỗ trợ.

### 8.2. Temporal validation

Với hệ thống vận hành theo thời gian, đánh giá trên giai đoạn sau train giúp phát hiện:

- Drift theo mùa.
- Thay đổi tỷ lệ lớp.
- Thay đổi hành vi.
- Quy trình ghi nhận nhãn mới.
- Feature delay.

Nên báo metric theo từng time window, không chỉ gộp toàn bộ thời gian thành một điểm.

### 8.3. Group/site validation

Nếu triển khai ở nhiều chi nhánh, bệnh viện, nhà máy hoặc khu vực, hold out một số site có thể cho biết model có phụ thuộc vào site đã thấy hay không.

Một site holdout vẫn chỉ đại diện cho các site được lấy mẫu và bối cảnh đã kiểm tra. Cần mô tả số site, số entity, độ khác biệt và giới hạn.

### 8.4. Distribution shift

Phân biệt:

- Covariate shift: phân phối feature thay đổi.
- Label shift: tỷ lệ target thay đổi.
- Concept drift: quan hệ giữa feature và target thay đổi.
- Missingness shift: cơ chế hoặc tỷ lệ thiếu dữ liệu thay đổi.

Các dạng shift có thể xuất hiện đồng thời. Chỉ kiểm tra PSI hoặc một chỉ số drift không đủ để chứng minh model còn chính xác.

### 8.5. Stress test và slice analysis

Đánh giá trên các slice được định nghĩa trước:

- Feature missing nhiều.
- Giá trị hiếm.
- Dữ liệu đến trễ.
- Thiết bị hoặc nguồn mới.
- Mùa cao điểm.
- Nhóm có support nhỏ.
- Trường hợp ngoài miền huấn luyện.

Ghi support và uncertainty cho mỗi slice. Tránh kết luận mạnh từ nhóm chỉ có vài mẫu.

### 8.6. Giới hạn ngoại suy

Nếu model chưa được kiểm tra ở khu vực, nhóm, thời gian hoặc thiết bị nào, hãy ghi rõ. Không suy rộng từ “đã kiểm tra trên test cùng nguồn” thành “hoạt động tốt trên mọi dữ liệu tương lai”.

## 9. Calibration, fairness và robustness

### 9.1. Calibration

Nếu downstream decision dùng probability, báo cáo calibration:

- Reliability diagram.
- Brier score hoặc log loss.
- Calibration slope/intercept nếu phù hợp.
- Calibration theo nhóm hoặc thời gian khi có đủ dữ liệu.

Một model có ranking tốt chưa chắc probability chính xác. Nếu dùng calibration layer, nó phải được fit trên validation hoặc dữ liệu riêng, không fit trên test.

### 9.2. Fairness theo nhóm

Nếu có thuộc tính nhóm phù hợp và được phép sử dụng cho audit, báo:

- Support mỗi nhóm.
- Metric chính theo nhóm.
- False positive/false negative rates.
- Coverage hoặc tỷ lệ review.
- Khoảng bất định.

Không chỉ báo một disparity ratio mà bỏ qua sample size và base rate. Chênh lệch giữa nhóm cần được diễn giải trong bối cảnh dữ liệu, mục đích và quy định liên quan.

### 9.3. Selective labels

Nếu nhãn chỉ được quan sát khi một quy trình trước đó chọn mẫu, dữ liệu đánh giá có thể bị selection bias. Ví dụ, chỉ hồ sơ được duyệt mới có outcome quan sát được.

Nêu rõ label availability và cơ chế chọn mẫu. Không mặc định metric trên tập có nhãn phản ánh mọi trường hợp mà model sẽ gặp.

### 9.4. Robustness

Kiểm tra độ nhạy với:

- Nhiễu nhỏ hoặc perturbation hợp lý.
- Missing feature.
- Thay đổi đơn vị hoặc encoding.
- Feature freshness.
- Outlier và giá trị ngoài miền.
- Lỗi nguồn dữ liệu hoặc upstream schema.

Stress test phải phản ánh failure mode có thể xảy ra. Không thêm perturbation tùy ý rồi coi kết quả là bằng chứng về mọi dạng robustness.

### 9.5. Fairness và generalization không thể chỉ dựa vào metric tổng

Một model có metric tổng cao có thể hoạt động kém ở nhóm nhỏ hoặc giai đoạn mới. Báo cáo cần nêu cả kết quả chung và các phân tích slice có ý nghĩa, kèm giới hạn support.

## 10. Khả năng vận hành và chi phí

### 10.1. Latency và throughput

Báo cáo latency cần mô tả:

- Phần cứng và môi trường đo.
- Batch size.
- Warm-up.
- Concurrency.
- Median, p95 hoặc p99.
- End-to-end hay model-only latency.

Một phép đo inference đơn lẻ không đại diện cho SLA ở tải cao.

### 10.2. Memory và artifact size

Ghi:

- Peak RAM/VRAM.
- Model artifact size.
- Thời gian load.
- Dung lượng cache.
- Tài nguyên cho preprocessing.

Một model có chất lượng cao nhưng vượt giới hạn bộ nhớ không phải candidate triển khai hợp lệ nếu không có phương án tối ưu đã kiểm chứng.

### 10.3. Reliability và fallback

Nêu:

- Tỷ lệ lỗi inference.
- Timeout.
- Missing feature behavior.
- Fallback model hoặc rule.
- Human review.
- Monitoring và alert.

Fallback chưa được kiểm thử không nên được trình bày như một biện pháp bảo vệ đã sẵn sàng.

### 10.4. Chi phí vòng đời

Ngoài training cost, xem xét:

- Chi phí inference.
- Chi phí lưu trữ.
- Chi phí cập nhật và retraining.
- Công sức giám sát.
- Chi phí review thủ công.
- Chi phí xử lý sự cố.

Không cần quy đổi mọi thứ thành một con số tiền nếu dữ liệu không đủ. Có thể trình bày các constraint riêng và giải thích trade-off.

## 11. Cấu trúc bảng bằng chứng

### 11.1. Evidence matrix

Một ma trận giúp người đọc nhìn thấy model nào có bằng chứng ở từng chiều:

| Chiều đánh giá | Baseline | Candidate A | Candidate B |
|---|---|---|---|
| Primary metric | Đã đo/chưa đo | Đã đo/chưa đo | Đã đo/chưa đo |
| Uncertainty | Có/thiếu | Có/thiếu | Có/thiếu |
| Temporal validation | Có/thiếu | Có/thiếu | Có/thiếu |
| Group/site validation | Có/thiếu | Có/thiếu | Có/thiếu |
| Calibration | Có/thiếu | Có/thiếu | Có/thiếu |
| Fairness slices | Có/thiếu | Có/thiếu | Có/thiếu |
| Robustness tests | Có/thiếu | Có/thiếu | Có/thiếu |
| Latency/resource | Đã đo/chưa đo | Đã đo/chưa đo | Đã đo/chưa đo |
| Monitoring/fallback | Sẵn sàng/chưa | Sẵn sàng/chưa | Sẵn sàng/chưa |

Điền trạng thái bằng bằng chứng thực tế, không dùng dấu check nếu chỉ mới dự định kiểm tra.

### 11.2. Evidence ledger

Với mỗi claim, ghi:

| Claim | Evidence | Dataset/protocol | Result | Limitation |
|---|---|---|---|---|
| Candidate A tăng recall | Confusion matrix/metric | Test snapshot | Giá trị đo | Một nguồn dữ liệu |
| Candidate B ổn định hơn | Repeated runs | Các seed đã định | Mean và dispersion | Cùng cohort |
| Candidate A đáp ứng SLA | Load test | Hardware cụ thể | p95 latency | Chưa đo tải cực đại |

Evidence ledger giúp truy ngược từ câu kết luận về nguồn và phép đo.

### 11.3. Phân biệt fact, interpretation và assumption

Nên dùng cách viết rõ:

- **Quan sát:** “Trên test snapshot X, recall của A là …”
- **Diễn giải:** “Điều này cho thấy A phát hiện được nhiều positive hơn trong cohort đã đánh giá.”
- **Giả định:** “Cohort này đại diện cho luồng triển khai trong quý tới.”
- **Giới hạn:** “Giả định đại diện chưa được xác minh bằng prospective data.”

Không viết giả định thành sự thật hoặc dùng ngôn ngữ nhân quả khi chỉ có quan sát.

## 12. Quy trình đưa ra lựa chọn

### 12.1. Áp dụng điều kiện loại trừ trước

Loại hoặc tạm dừng candidate không đáp ứng điều kiện bắt buộc:

- Metric tối thiểu.
- Fairness/safety gate.
- Latency/SLA.
- Memory.
- Security/privacy.
- Feature availability.

Nếu chưa có bằng chứng cho một gate, ghi “chưa xác minh” thay vì tự động coi là đạt.

### 12.2. So sánh các candidate còn lại

Đối với candidate đạt gate:

1. So metric chính và chênh lệch so với baseline.
2. Xem uncertainty và mức cải thiện thực tế.
3. So độ ổn định theo thời gian/nhóm.
4. Xem calibration và robustness.
5. So chi phí và độ phức tạp vận hành.
6. Xem khả năng giải thích, audit và fallback.

Không cộng điểm theo trọng số tùy ý nếu trọng số chưa được thống nhất trước. Nếu dùng weighted score, ghi công thức, nguồn trọng số và phân tích độ nhạy.

### 12.3. Pareto trade-off

Khi có nhiều mục tiêu, có thể dùng Pareto frontier. Một candidate bị dominated nếu có một candidate khác không kém ở mọi tiêu chí liên quan và tốt hơn ít nhất một tiêu chí.

Các candidate trên Pareto frontier đại diện cho trade-off khác nhau; không có một winner duy nhất nếu chưa có preference hoặc constraint bổ sung.

### 12.4. Khi nào chọn model đơn giản hơn?

Nếu chất lượng dự đoán tương đương trong tolerance có ý nghĩa, model đơn giản hơn có thể được ưu tiên vì:

- Ít dependency hơn.
- Dễ debug.
- Dễ giải thích.
- Ít tài nguyên.
- Ít điểm lỗi trong vận hành.

Đây là lựa chọn dựa trên chi phí và rủi ro tổng thể. Cần ghi bằng chứng cho sự tương đương; không kết luận tương đương chỉ vì p-value lớn hơn 0,05.

### 12.5. Khi nào chưa nên chọn?

Chưa nên chọn model cuối nếu:

- Test bị dùng lặp lại trong model selection.
- Dataset không đại diện cho population mục tiêu.
- Chênh lệch nhỏ hơn uncertainty hoặc ý nghĩa thực tế.
- Một subgroup quan trọng thiếu support.
- Model không đạt SLA hoặc fallback chưa sẵn sàng.
- Label delay hoặc leakage chưa được xử lý.
- Metric chưa phản ánh chi phí quyết định.

Kết luận “chưa đủ bằng chứng” là một kết quả hợp lệ.

## 13. Viết khuyến nghị có điều kiện

### 13.1. Một khuyến nghị tốt gồm những gì?

Nêu:

1. Candidate và version được đề xuất.
2. Mục tiêu/phạm vi sử dụng.
3. Bằng chứng chính hỗ trợ.
4. Trade-off so với baseline và candidate khác.
5. Giới hạn khái quát.
6. Điều kiện cần trước khi rollout.
7. Monitoring, rollback và owner.

### 13.2. Mức độ tin cậy

Có thể mô tả mức tin cậy định tính:

- **Cao trong phạm vi đã kiểm tra:** dữ liệu và giao thức rõ, test độc lập, kết quả ổn định và có xác nhận ngoài mẫu phù hợp.
- **Trung bình:** có test holdout tốt nhưng còn thiếu external/prospective evidence hoặc subgroup support.
- **Thấp:** dữ liệu nhỏ, split không đại diện, test đã tham gia lựa chọn hoặc kết quả biến động lớn.

Đây là cách tóm tắt chất lượng bằng chứng, không phải xác suất model đúng. Giải thích tiêu chí gán mức tin cậy.

### 13.3. Khuyến nghị pilot

Nếu bằng chứng offline tích cực nhưng generalization chưa rõ, đề xuất pilot có kiểm soát:

- Phạm vi và thời gian giới hạn.
- Human review hoặc shadow mode.
- Metric và alert đã định.
- Stop conditions.
- Fallback/rollback.
- Quyền truy cập và log.
- Kế hoạch thu thập outcome.

Pilot phải có tiêu chí dừng và người chịu trách nhiệm. Không mở rộng phạm vi chỉ vì metric offline cao.

### 13.4. Kế hoạch kiểm chứng tiếp theo

Ghi rõ:

- Dữ liệu còn thiếu.
- Population cần đánh giá.
- Test hoặc pilot tiếp theo.
- Metric và threshold.
- Cỡ mẫu hoặc thời gian quan sát cần thiết.
- Owner và thời hạn.

Không ghi “cần thêm dữ liệu” một cách chung chung; hãy nói dữ liệu nào sẽ giải quyết bất định nào.

## 14. Mẫu cấu trúc báo cáo lựa chọn mô hình

### 14.1. Trang tóm tắt quyết định

Một báo cáo ngắn cho người ra quyết định nên có:

1. Quyết định cần đưa ra.
2. Model được đề xuất hoặc kết luận chưa chọn.
3. Phạm vi sử dụng.
4. Ba bằng chứng quan trọng nhất.
5. Rủi ro/giới hạn quan trọng nhất.
6. Điều kiện rollout và kế hoạch theo dõi.

### 14.2. Nội dung báo cáo đầy đủ

Gợi ý mục lục:

| Phần | Nội dung |
|---|---|
| Executive summary | Quyết định, khuyến nghị, mức tin cậy |
| Problem and decision context | Mục tiêu, người dùng, hậu quả lỗi |
| Data and population | Nguồn, cohort, thời gian, representativeness |
| Evaluation protocol | Split, folds, leakage controls, test usage |
| Candidate pipelines | Feature, preprocessing, model, tuning |
| Metrics and results | Metric chính/phụ, threshold, sample count |
| Uncertainty | Paired difference, interval, repeated runs |
| Generalization | Temporal, external, group/site, shift |
| Reliability and fairness | Calibration, subgroup, robustness |
| Operations | Latency, memory, cost, monitoring, fallback |
| Limitations | Bằng chứng thiếu và giả định |
| Recommendation | Candidate, điều kiện, pilot/rollout |
| Appendix | Config, manifest, code revision, metric definitions |

### 14.3. Ví dụ cách viết kết luận

Ví dụ dưới đây là cấu trúc câu, không phải kết quả đo:

> Candidate A được đề xuất cho pilot trong phạm vi cohort và quy trình đã đánh giá. Trên test snapshot đã khóa, A cải thiện metric chính so với baseline; chênh lệch được tính trên cùng sample IDs và có khoảng bất định được báo cáo. A đáp ứng latency trong cấu hình tải đã thử. Tuy nhiên, dữ liệu external validation và support ở một số subgroup còn hạn chế. Vì vậy, khuyến nghị rollout giới hạn với human review, theo dõi metric theo nhóm và điều kiện rollback đã định trước; chưa có đủ bằng chứng để mở rộng sang các population chưa được kiểm tra.

Kết luận phải thay bằng giá trị, tên candidate, phạm vi và bằng chứng thật. Không sao chép nguyên văn ví dụ rồi trình bày như kết quả của dự án.

## 15. Ví dụ tạo bảng kết quả và chênh lệch

### 15.1. Tổng hợp kết quả từ các lần chạy

Ví dụ Python tạo bảng tóm tắt từ kết quả đã lưu:

```python
import pandas as pd

results = pd.DataFrame([
    {
        "model": "baseline",
        "average_precision": 0.412,
        "recall_at_threshold": 0.71,
        "p95_latency_ms": 18.0,
    },
    {
        "model": "candidate_a",
        "average_precision": 0.438,
        "recall_at_threshold": 0.76,
        "p95_latency_ms": 24.0,
    },
    {
        "model": "candidate_b",
        "average_precision": 0.434,
        "recall_at_threshold": 0.74,
        "p95_latency_ms": 11.0,
    },
])

baseline = results.loc[results["model"] == "baseline"].iloc[0]
results["ap_delta_vs_baseline"] = (
    results["average_precision"] - baseline["average_precision"]
)

print(results.sort_values("average_precision", ascending=False))
```

Các con số trong đoạn code là dữ liệu giả lập để minh họa phép tính, không phải bằng chứng thực nghiệm. Báo cáo dự án phải nạp kết quả thực tế từ manifest/run outputs và ghi nguồn dữ liệu.

### 15.2. Tính khoảng bootstrap cho chênh lệch

Ví dụ paired bootstrap cho metric difference trên cùng test IDs:

```python
import numpy as np
from sklearn.metrics import average_precision_score


def paired_bootstrap_ap_difference(
    y_true,
    score_candidate,
    score_baseline,
    n_bootstrap=2000,
    random_state=2025,
):
    rng = np.random.default_rng(random_state)
    n = len(y_true)
    differences = []

    for _ in range(n_bootstrap):
        idx = rng.integers(0, n, size=n)
        if np.unique(y_true[idx]).size < 2:
            continue

        ap_candidate = average_precision_score(
            y_true[idx], score_candidate[idx]
        )
        ap_baseline = average_precision_score(
            y_true[idx], score_baseline[idx]
        )
        differences.append(ap_candidate - ap_baseline)

    return np.quantile(differences, [0.025, 0.5, 0.975])
```

Hàm minh họa lấy mẫu theo hàng độc lập. Nếu có nhiều quan sát trong cùng entity, cần bootstrap theo entity; nếu là dữ liệu thời gian, cân nhắc block resampling. Khoảng percentile bootstrap không tự xử lý selection bias do đã chọn model bằng test.

### 15.3. Kiểm tra gate trước khi đề xuất

Ví dụ một số điều kiện bắt buộc:

```python
def candidate_passes_gates(
    primary_metric,
    minimum_metric,
    p95_latency_ms,
    latency_limit_ms,
    required_subgroup_check_complete,
):
    return (
        primary_metric >= minimum_metric
        and p95_latency_ms <= latency_limit_ms
        and required_subgroup_check_complete
    )
```

Giá trị ngưỡng phải được thống nhất trước và gắn với mục tiêu sử dụng. Điều kiện subgroup ở ví dụ là trạng thái hoàn tất đánh giá, không có nghĩa một boolean đơn giản đủ chứng minh fairness.

## 16. Những lỗi thường gặp khi viết báo cáo

| Lỗi | Vì sao gây hiểu nhầm | Cách sửa |
|---|---|---|
| Chỉ báo model có metric cao nhất | Bỏ qua uncertainty và constraints | Báo trade-off, interval và gate |
| Dùng train score làm bằng chứng chính | Không đo generalization | Dùng validation/test phù hợp |
| Gọi test là độc lập dù đã tune trên test | Selection bias | Ghi lịch sử test usage và tạo holdout mới |
| Nói model khái quát tốt từ một random split | Không kiểm tra shift | Temporal/external/group validation |
| Không mô tả cohort | Không biết kết quả áp dụng cho ai | Báo population và inclusion rules |
| Chỉ báo mean CV | Che giấu biến động | Báo fold scores và giới hạn phụ thuộc |
| Chỉ báo p-value | Không cho biết độ lớn thực tế | Báo effect size và interval |
| Bỏ qua nhóm nhỏ | Có thể che giấu failure | Báo support và uncertainty |
| Dùng metric không khớp quyết định | Tối ưu sai mục tiêu | Liên kết metric với cost/error |
| Gộp mọi tiêu chí thành điểm tùy ý | Che giấu trade-off | Dùng gate, Pareto và trọng số có cơ sở |
| Không ghi phần cứng khi báo latency | Không tái lập phép đo | Ghi hardware, load và percentile |
| Viết giả định như sự thật | Khẳng định vượt bằng chứng | Tách fact, interpretation, assumption |
| Khuyến nghị rollout không có fallback | Rủi ro vận hành không được xử lý | Pilot, monitoring và rollback |
| Dùng ví dụ số như kết quả thật | Báo cáo sai nguồn | Đánh dấu illustrative hoặc dùng run outputs |

## 17. Bài tập tự luyện

**Bài 1 — Evidence level.** Nhóm có kết quả cross-validation tốt nhưng test lockbox đã được xem nhiều lần để chọn feature. Báo cáo nên mô tả bằng chứng này thế nào và cần bước xác nhận nào?

**Bài 2 — Generalization.** Một model đạt metric cao trên random test split nhưng dữ liệu triển khai đến từ quý tiếp theo. Những phân tích nào cần bổ sung?

**Bài 3 — Metric trade-off.** Candidate A có recall cao hơn nhưng false positive tăng đáng kể. Cần thêm thông tin nào để khuyến nghị?

**Bài 4 — Uncertainty.** Chênh lệch metric giữa A và B nhỏ, khoảng bootstrap của difference bao gồm 0 và cả mức suy giảm có ý nghĩa. Có nên tuyên bố A thắng không?

**Bài 5 — Population.** Dataset có 100.000 hàng nhưng chỉ 800 khách hàng. Điều này ảnh hưởng split, uncertainty và cách trình bày ra sao?

**Bài 6 — External validation.** Model đạt kết quả tốt ở một site mới nhưng cần recalibration. Báo cáo có thể kết luận điều gì và không thể kết luận điều gì?

**Bài 7 — Fairness.** Metric tổng tốt nhưng một subgroup có support nhỏ và recall thấp. Cần trình bày giới hạn và kế hoạch đánh giá thế nào?

**Bài 8 — Operations.** Candidate A tốt hơn một chút về metric nhưng p95 latency vượt SLA. Candidate B thấp hơn nhưng đáp ứng SLA. Quy tắc lựa chọn nên được áp dụng ra sao?

**Bài 9 — Recommendation.** Viết một khuyến nghị pilot có phạm vi, bằng chứng, giới hạn, human review, monitoring và stop condition.

**Bài 10 — Auditability.** Một reviewer muốn tái tạo claim “Candidate A tăng Average Precision so với baseline”. Những artifact và metadata nào cần cung cấp?

<details>
<summary>Gợi ý đáp án — mở sau khi tự giải</summary>

1. Ghi test đã tham gia model selection nên không còn là holdout độc lập. Dùng external/temporal holdout mới hoặc prospective evaluation để xác nhận.
2. Temporal split, metric theo time window, label delay, feature freshness, drift và thay đổi population; không chỉ dựa trên random split.
3. Số false positive, chi phí xử lý, capacity review, threshold, confusion matrix, subgroup impact và mức recall tối thiểu cần đạt.
4. Không. Bằng chứng chưa phân biệt rõ lợi ích và suy giảm có ý nghĩa. Có thể chọn theo tiêu chí đã định trước hoặc thu thập thêm dữ liệu.
5. Các hàng không độc lập; cần group split/bootstrap theo khách hàng, báo số entity và không coi 100.000 hàng là 100.000 đơn vị độc lập.
6. Có thể nói hiệu năng được xác nhận ở site cụ thể sau quy trình recalibration đã mô tả. Không thể khẳng định model chưa điều chỉnh chuyển giao nguyên trạng hoặc khái quát tới mọi site.
7. Báo support, interval, mức bất định, không kết luận chắc chắn từ mẫu ít; bổ sung dữ liệu và pilot/monitoring có kiểm soát.
8. Nếu SLA là gate bắt buộc, A chưa đạt điều kiện lựa chọn. B có thể được chọn nếu đạt các gate khác; hoặc tối ưu A rồi đánh giá lại trong protocol mới.
9. Nêu cohort, thời gian, traffic share, human review, metric, alert, owner, stop condition và rollback.
10. Dataset/version/checksum, sample IDs, target, score vectors, metric implementation/scorer, code commit, model artifact, config, split, environment, bootstrap procedure và run manifest.

</details>

## 18. Tổng kết

Báo cáo lựa chọn mô hình là một lập luận dựa trên bằng chứng, không phải bảng xếp hạng metric. Bắt đầu bằng mục tiêu quyết định và tiêu chí đã thống nhất; mô tả dữ liệu, population và giao thức đánh giá; phân biệt train, validation, test, external validation và prospective evidence; sau đó trình bày metric, threshold, uncertainty và chênh lệch có ý nghĩa thực tế.

Khả năng khái quát phải được giới hạn đúng theo dữ liệu đã kiểm tra. Temporal, group/site, subgroup, distribution shift, calibration, robustness và operational constraints có thể làm thay đổi lựa chọn. Hãy tách quan sát khỏi diễn giải và giả định; ghi rõ bằng chứng thiếu; không biến p-value, metric tổng hoặc một test split thành tuyên bố phổ quát.

Khuyến nghị cuối cùng cần nêu candidate/version, phạm vi sử dụng, bằng chứng hỗ trợ, trade-off, mức tin cậy, điều kiện rollout và kế hoạch theo dõi/rollback. Khi bằng chứng chưa đủ, hãy đề xuất pilot có kiểm soát hoặc thu thập dữ liệu bổ sung thay vì khẳng định winner. Một quyết định tốt là quyết định mà người khác có thể truy ngược từ khuyến nghị đến dữ liệu, protocol, kết quả và giới hạn.
