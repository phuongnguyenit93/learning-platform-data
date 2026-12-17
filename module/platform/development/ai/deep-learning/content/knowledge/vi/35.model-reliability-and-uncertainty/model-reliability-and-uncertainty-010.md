# Xây dựng bộ kiểm thử theo các tình huống thất bại có thể xảy ra

> **Chương:** Độ tin cậy mô hình  
> **Module:** AI_DEEP_LEARNING — thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Xây dựng danh mục failure modes từ mục tiêu, dữ liệu, mô hình và điều kiện triển khai.
2. Chuyển mỗi failure mode thành test scenario có đầu vào, điều kiện, oracle và tiêu chí pass/fail rõ ràng.
3. Phân biệt kiểm thử dữ liệu, unit test, integration test, end-to-end test, property-based test và metamorphic test.
4. Thiết kế kiểm thử cho input hợp lệ nhưng khó, input ngoài phân phối, dữ liệu thiếu, nhiễu, biên và tình huống bất thường.
5. Đánh giá calibration, uncertainty và hành vi abstain khi mô hình không đủ tự tin.
6. Xây dựng test slices cho lớp hiếm, nguồn dữ liệu, thiết bị, thời gian và nhóm điều kiện vận hành.
7. Thiết kế test riêng cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị.
8. Xác định mức độ nghiêm trọng, xác suất, khả năng phát hiện và ưu tiên xử lý lỗi.
9. Tổ chức regression suite, stress test, soak test và theo dõi lỗi sau triển khai.
10. Viết test harness tái lập bằng Python, lưu seed, dữ liệu, model version và kết quả.

## 1. Vì sao cần bộ kiểm thử theo tình huống thất bại?

Một mô hình có accuracy hoặc F1 cao trên tập test tổng hợp vẫn có thể thất bại trong vận hành. Tập test thông thường thường phản ánh một phân phối dữ liệu và một tập điều kiện đã biết. Hệ thống thực lại gặp dữ liệu thiếu, thiết bị mới, noise, thay đổi môi trường, lớp hiếm, input sai định dạng hoặc chuỗi sự kiện chưa xuất hiện trong tập đánh giá.

**Failure-based testing** bắt đầu từ câu hỏi: hệ thống có thể sai theo những cách nào, hậu quả là gì và ta cần tạo điều kiện nào để phát hiện lỗi đó?

Ví dụ:
- Mô hình phân loại ảnh hoạt động tốt trên ảnh sáng rõ nhưng nhầm khi có phản xạ hoặc vật thể bị che.
- Hệ thống nhận dạng tiếng nói có WER thấp trung bình nhưng thất bại với giọng địa phương, tiếng ồn hoặc đoạn im lặng.
- Bộ phân loại văn bản bỏ sót câu phủ định hoặc xử lý sai Unicode.
- Mô hình dự báo chuỗi thời gian dùng nhầm dữ liệu tương lai khi tạo rolling features.
- GNN dự đoán tốt node có degree cao nhưng thất bại với node mới hoặc graph bị thiếu cạnh.

Một bộ test tốt không chỉ hỏi mô hình có đúng trên mẫu phổ biến hay không. Nó kiểm tra các điều kiện có thể làm thay đổi đầu ra, mức độ tin cậy, khả năng phục hồi và mức an toàn của toàn hệ thống.

### 1.1. Phân biệt test set và failure test suite

| Tập kiểm thử | Mục đích chính | Cách xây dựng |
|---|---|---|
| IID test set | Ước lượng hiệu năng trên phân phối gần train | Split độc lập, cùng nguồn/phân phối |
| Failure test suite | Kiểm tra các chế độ lỗi đã xác định | Scenario theo failure mode |
| OOD test set | Đo hành vi ngoài phân phối train | Domain/source/time holdout |
| Stress test | Tìm giới hạn khi tải hoặc độ khó tăng | Tăng quy mô, noise, concurrency hoặc horizon |
| Regression suite | Ngăn lỗi cũ tái xuất hiện | Giữ các case đã từng thất bại |
| Acceptance test | Xác nhận yêu cầu trước phát hành | Tiêu chí pass/fail theo product/system requirement |

Các loại này bổ sung cho nhau. Failure suite không thay thế test set đại diện; IID test cũng không thể bao phủ mọi tình huống thất bại hiếm.

### 1.2. Kiểm thử mô hình và kiểm thử hệ thống

Mô hình có thể dự đoán đúng nhưng hệ thống vẫn sai do:
- Tiền xử lý khác với lúc huấn luyện.
- Feature bị đảo thứ tự hoặc sai đơn vị.
- Threshold hoặc label mapping sai.
- Model server timeout.
- Batch padding hoặc mask sai.
- Version tokenizer/normalizer không khớp checkpoint.
- Fallback hoặc post-processing làm thay đổi kết quả.

Vì vậy cần kiểm thử từ từng thành phần đến toàn bộ luồng inference.

## 2. Xây dựng danh mục failure modes

Failure mode là một cách cụ thể mà mô hình hoặc pipeline có thể không đáp ứng yêu cầu. Mỗi failure mode nên được mô tả theo hành vi quan sát được, không chỉ ghi chung chung như “model không robust”.

### 2.1. Nhóm lỗi theo vòng đời hệ thống

1. **Data failures:** dữ liệu thiếu, hỏng, trùng, sai nhãn, lệch phân phối.
2. **Preprocessing failures:** sai resize, tokenization, normalization, resampling hoặc graph construction.
3. **Model failures:** dự đoán sai, collapse, quá nhạy với feature không liên quan.
4. **Uncertainty failures:** tự tin quá mức, không phát hiện OOD, không abstain.
5. **Decision failures:** threshold sai, cost-sensitive rule sai, chọn hành động không an toàn.
6. **Integration failures:** schema/API mismatch, timeout, serialization, batching.
7. **Operational failures:** latency, memory, throughput, drift, model version không đồng bộ.
8. **Monitoring failures:** không log được sự kiện, alert không kích hoạt hoặc dashboard che khuất nhóm lỗi hiếm.

### 2.2. Phân loại theo nguyên nhân và hậu quả

Một failure mode hữu ích nên trả lời:
- Trigger: điều kiện nào gây lỗi?
- Observable symptom: đầu ra hoặc trạng thái nào cho thấy lỗi?
- Root cause hypothesis: nguyên nhân có thể là gì?
- Impact: hậu quả với người dùng hoặc hệ thống?
- Detectability: có thể phát hiện trước khi gây hậu quả không?
- Mitigation: có fallback, abstain hoặc giới hạn vận hành không?

Ví dụ:

| Failure mode | Trigger | Hậu quả | Dấu hiệu kiểm tra |
|---|---|---|---|
| Nhầm lớp khi ảnh tối | Illumination thấp | Bỏ sót đối tượng | Recall theo brightness bucket |
| ASR tự tạo transcript khi im lặng | Silence/noise-only audio | Nội dung giả | False alarm trên silence |
| Bỏ sót phủ định | Câu có negation | Quyết định sai ý nghĩa | Contrastive text pair test |
| Dự báo rò rỉ tương lai | Feature tính từ toàn chuỗi | Metric ảo cao | Temporal leakage audit |
| GNN thất bại với node mới | Unseen node, degree thấp | Cold-start | Metric theo novelty/degree |

### 2.3. Dùng FMEA để ưu tiên

Failure Mode and Effects Analysis (FMEA) là một cách có cấu trúc để xếp ưu tiên rủi ro. Có thể đánh giá:
- Severity (S): mức độ nghiêm trọng của hậu quả.
- Occurrence (O): khả năng hoặc tần suất xảy ra.
- Detectability (D): độ khó phát hiện trước khi ảnh hưởng.

Một chỉ số ưu tiên đơn giản:

\[
RPN=S\times O\times D.
\]

RPN hữu ích để sắp xếp thảo luận, nhưng không phải xác suất rủi ro hay thước đo tuyệt đối. Nếu severity rất cao, không nên để điểm RPN thấp do occurrence thấp làm lỗi bị bỏ qua. Có thể đặt rule ưu tiên riêng cho lỗi an toàn hoặc pháp lý.

## 3. Chuyển failure mode thành test case

Mỗi test case cần đủ thông tin để người khác chạy lại và hiểu vì sao nó pass hoặc fail.

Một mẫu mô tả:

| Trường | Nội dung |
|---|---|
| Test ID | Mã duy nhất, ổn định |
| Failure mode | Cách hệ thống có thể thất bại |
| Preconditions | Model/config/environment cần có |
| Input fixture | Dữ liệu hoặc cách tạo dữ liệu |
| Perturbation | Biến đổi hoặc điều kiện kích hoạt |
| Expected behavior | Hành vi mong đợi |
| Oracle | Cách xác định pass/fail |
| Severity | Mức độ ảnh hưởng |
| Reproducibility | Seed, version, timestamp |
| Owner/status | Người phụ trách và tình trạng |

### 3.1. Oracle là gì?

Test oracle là cơ chế xác định kết quả đúng hoặc chấp nhận được. Với bài toán ML, oracle không phải lúc nào cũng là một nhãn duy nhất:
- Một mẫu ảnh có thể có nhiều bounding boxes hợp lệ.
- Một câu có thể có nhiều transcript tương đương.
- Forecast có sai số ngẫu nhiên nhưng phải nằm trong ngưỡng.
- Một graph có thể được biểu diễn bằng nhiều thứ tự node.
- Một policy có thể chọn nhiều hành động an toàn.

Oracle có thể là:
- Ground-truth label hoặc annotation.
- Invariant/property phải luôn đúng.
- Tolerance range theo đơn vị.
- Reference implementation.
- Human adjudication theo rubric.
- Constraint hoặc safety monitor độc lập.
- So sánh thống kê giữa các nhóm điều kiện.

### 3.2. Tiêu chí pass/fail định lượng

Tránh tiêu chí mơ hồ như “kết quả không được giảm nhiều”. Hãy định nghĩa:
- Metric.
- Threshold.
- Confidence interval nếu cần.
- Số mẫu/episode tối thiểu.
- Điều kiện nào là hard failure.
- Cách xử lý output không hợp lệ hoặc timeout.

Ví dụ: recall trên nhóm ảnh tối phải đạt ít nhất ngưỡng đã được product owner phê duyệt, đồng thời false positive không vượt ngưỡng. Con số cụ thể cần lấy từ yêu cầu ứng dụng và chi phí lỗi, không tự đặt tùy ý.

### 3.3. Positive và negative test cases

- Positive test: đầu vào hợp lệ và hệ thống phải xử lý đúng.
- Negative test: đầu vào sai, không hỗ trợ hoặc nguy hiểm; hệ thống phải từ chối, báo lỗi hoặc fallback đúng cách.
- Boundary test: đầu vào sát giới hạn được hỗ trợ.
- Recovery test: hệ thống phải trở lại hoạt động sau lỗi hoặc gián đoạn.

Không coi mọi input lạ là invalid. OOD input có thể vẫn đúng schema nhưng không giống train; hệ thống cần có policy riêng cho trường hợp đó.

## 4. Thiết kế test theo rủi ro và mức độ bao phủ

Không thể kiểm tra mọi tổ hợp input. Cần chọn test theo mức độ ảnh hưởng, khả năng xảy ra và khả năng phát hiện.

### 4.1. Risk-based prioritization

Ưu tiên:
1. Lỗi có thể gây mất an toàn, tổn thất lớn hoặc quyết định không thể đảo ngược.
2. Lỗi thường gặp trong điều kiện triển khai.
3. Lỗi ở nhóm người dùng/dữ liệu ít đại diện.
4. Lỗi làm sai silent output mà hệ thống không báo.
5. Lỗi ảnh hưởng nhiều thành phần downstream.
6. Lỗi khó phát hiện sau khi phát hành.

### 4.2. Coverage dimensions

Một test matrix có thể bao phủ các chiều:

| Chiều | Ví dụ |
|---|---|
| Input quality | Clean, noisy, corrupted, missing |
| Input range | Typical, boundary, extreme |
| Domain/source | Camera, device, region, customer |
| Time | Season, shift, drift, future period |
| Class/task | Common, rare, ambiguous, unknown |
| Model confidence | High, medium, low, miscalibrated |
| System load | Normal, peak, burst, prolonged |
| Integration | API version, schema, batch size |
| Safety | Nominal, near-limit, constraint violation |

### 4.3. Pairwise và combinatorial testing

Nhiều lỗi chỉ xuất hiện khi một vài yếu tố kết hợp, ví dụ camera tối + motion blur + vật thể nhỏ. Kiểm thử toàn bộ Cartesian product có thể quá lớn.

Pairwise testing chọn tập cấu hình sao cho mọi cặp giá trị của các yếu tố xuất hiện ít nhất một lần. Nó giảm số test nhưng không bảo đảm phát hiện tương tác bậc cao. Với rủi ro cao, bổ sung targeted combinations dựa trên cơ chế vật lý hoặc failure history.

### 4.4. Coverage không chỉ là số test

Báo:
- Tỷ lệ failure modes có ít nhất một test.
- Tỷ lệ test có oracle rõ.
- Tỷ lệ test đã chạy trên model version hiện tại.
- Coverage theo domain, class và severity.
- Số lỗi chưa có regression test.
- Số test flaky hoặc không tái lập.

Một bộ có hàng nghìn test lặp lại cùng một tình huống vẫn có coverage yếu.

## 5. Unit test cho preprocessing và model components

Unit test kiểm tra từng thành phần nhỏ với input/output được xác định.

### 5.1. Input schema

Kiểm tra:
- Shape.
- Dtype.
- Device.
- Range.
- Missing values.
- NaN/Inf.
- Channel order.
- Token IDs hợp lệ.
- Graph edge indices nằm trong range.

### 5.2. Preprocessing consistency

Các phép biến đổi cần được kiểm tra:
- Cùng input và config phải cho cùng output nếu deterministic.
- Resize giữ đúng aspect ratio theo policy.
- Normalization dùng đúng mean/std.
- Audio resampling tạo sample rate mong muốn.
- Tokenizer giữ đúng special tokens.
- Temporal windows không vượt forecast origin.
- Graph normalization không thêm edge ngoài protocol.

### 5.3. Model output contract

Kiểm tra:
- Output shape đúng.
- Logits finite.
- Probabilities hợp lệ nếu đã softmax.
- Regression output có đúng đơn vị/scale.
- Không có NaN/Inf.
- Batch size 1 và batch size lớn đều hoạt động.
- Empty batch hoặc sequence rỗng được xử lý theo contract.

### 5.4. Serialization và checkpoint

Load/save checkpoint phải giữ:
- Model parameters.
- Model architecture/version.
- Label mapping.
- Tokenizer/feature schema.
- Normalization statistics.
- Calibration parameters.
- Thresholds.
- Preprocessing configuration.

Một model load được không đồng nghĩa inference đúng nếu thiếu metadata hoặc dùng sai phiên bản tokenizer.

## 6. Integration và end-to-end tests

Integration test kiểm tra nhiều thành phần phối hợp. End-to-end test chạy toàn pipeline từ input thô đến kết quả cuối.

### 6.1. Pipeline tests

Ví dụ:
- File ảnh → decode → resize → model → postprocess → label.
- Audio stream → resample → chunk → ASR → transcript normalization.
- Văn bản → Unicode normalization → tokenizer → model → threshold.
- Time series → causal feature builder → model → inverse scaling → forecast.
- Graph events → snapshot builder → GNN → node/edge prediction.

### 6.2. Contract tests

Kiểm tra contract giữa service:
- Schema request/response.
- Field names và units.
- Error codes.
- Timeout behavior.
- Version compatibility.
- Idempotency nếu có.
- Ordering khi xử lý batch/stream.

### 6.3. Failure injection

Cố ý tạo:
- Model server chậm.
- Storage tạm thời không truy cập được.
- Batch chứa một mẫu corrupt.
- Sensor mất một channel.
- Graph snapshot thiếu edge.
- Tokenizer version không khớp.

Xác định hệ thống phải fail fast, skip mẫu, retry, degrade gracefully hay chuyển fallback. Không để exception bị nuốt rồi trả một dự đoán có vẻ hợp lệ.

## 7. Boundary, invalid và malformed inputs

### 7.1. Boundary cases

Thử các giá trị:
- Kích thước nhỏ nhất/lớn nhất được hỗ trợ.
- Sequence length bằng 1, tối đa và vượt tối đa.
- Audio duration cực ngắn/dài.
- Graph không có edge hoặc chỉ có một node.
- Batch size 1 và batch size tại giới hạn.
- Giá trị sát ngưỡng normalization hoặc action bounds.

### 7.2. Malformed inputs

Ví dụ:
- File ảnh bị cắt.
- Header audio sai.
- Text encoding lỗi.
- Timestamp không tăng.
- Feature vector sai chiều.
- Edge index âm hoặc vượt số node.
- JSON thiếu trường bắt buộc.

Hệ thống phải trả lỗi có cấu trúc hoặc xử lý theo policy được định nghĩa, không crash khó chẩn đoán hoặc âm thầm sửa dữ liệu ngoài dự kiến.

### 7.3. Empty và missing inputs

Phân biệt:
- Empty input hợp lệ.
- Missing field.
- Null.
- Giá trị zero.
- Padding.
- Sensor dropout.

Zero không đồng nghĩa missing. Cần có missingness mask hoặc sentinel theo schema khi hai trường hợp có ý nghĩa khác nhau.

## 8. Property-based và metamorphic testing

Trong ML, nhiều input không có một output duy nhất để so sánh. Property-based và metamorphic testing kiểm tra các quan hệ mà hệ thống cần giữ.

### 8.1. Property-based testing

Sinh nhiều input theo một schema và kiểm tra invariant:
- Output luôn hữu hạn.
- Probability nằm trong [0,1].
- Không trả class ID ngoài label space.
- Graph node permutation không đổi graph-level prediction trong mô hình permutation-invariant.
- Action luôn trong bounds.
- Forecast không sử dụng timestamp sau origin.

Có thể dùng thư viện property-based testing hoặc generator tùy chỉnh.

### 8.2. Metamorphic testing

Tạo một input x và một biến thể T(x), rồi kiểm tra quan hệ đầu ra:

\[
f(T(x))\approx R(f(x)).
\]

R có thể là identity, permutation, transformation tương ứng hoặc quan hệ có giới hạn.

Ví dụ:
- Đổi thứ tự node trong graph không nên đổi graph-level output.
- Thay đổi whitespace vô nghĩa không nên đổi ý nghĩa văn bản nếu preprocessing quy định bỏ qua.
- Tăng gain audio trong một khoảng hỗ trợ không nên làm thay đổi transcript quá lớn.
- Thay đổi brightness nhẹ không nên đổi nhãn ảnh trong tác vụ bất biến ánh sáng.
- Đổi đơn vị nhiệt độ và đổi ngược lại phải giữ forecast tương đương sau inverse transform.

### 8.3. Metamorphic relation phải có căn cứ

Không áp dụng invariance tùy tiện:
- Horizontal flip có thể đổi nghĩa ảnh y tế hoặc chữ trong ảnh.
- Hoán vị token làm thay đổi cú pháp.
- Time reversal phá nhân quả.
- Edge permutation có thể làm đổi ý nghĩa graph nếu relation có hướng.
- Gain audio lớn có thể gây clipping và đổi tín hiệu.

Phải định nghĩa transformation domain và tolerance theo semantics.

## 9. Robustness tests và perturbation tests

Robustness test đo mức suy giảm khi input bị biến đổi trong phạm vi có ý nghĩa.

### 9.1. Perturbation families

- Gaussian noise.
- Blur/compression.
- Occlusion.
- Missing feature/channel.
- Time shift.
- Sampling-rate change.
- Text typo/formatting variation.
- Graph edge/node perturbation.
- Domain/source shift.

### 9.2. Corruption severity

Tạo nhiều mức perturbation, từ nhẹ đến nặng. Báo metric theo severity thay vì chỉ một mức trung bình.

Không chọn mức corruption tùy tiện nếu không phản ánh deployment. Có thể lấy range từ thiết bị, log vận hành hoặc chuyên gia domain.

### 9.3. Robustness curve

Gọi \(m(c)\) là metric tại corruption level c. Vẽ hoặc báo:
- Metric sạch.
- Metric theo từng severity.
- Độ giảm so với clean baseline.
- Mức severity mà hệ thống vượt ngưỡng chấp nhận.

Không gộp các corruption khác bản chất thành một điểm nếu một loại lỗi quan trọng bị che bởi các loại dễ.

## 10. OOD và novelty tests

OOD (out-of-distribution) test kiểm tra input khác đáng kể phân phối huấn luyện. Novelty có thể là:
- Domain mới.
- Class chưa thấy.
- Device mới.
- Ngôn ngữ/giọng mới.
- Thời kỳ mới.
- Node/graph mới.
- Input schema mới.

### 10.1. OOD không đồng nghĩa invalid

Một ảnh từ camera mới có thể hợp lệ nhưng OOD. Một văn bản chứa ký tự lạ có thể hợp lệ theo Unicode nhưng chưa gặp trong train. Một node mới có thể hợp lệ dù ID chưa xuất hiện.

Hệ thống cần phân biệt:
- Invalid input: vi phạm schema/contract.
- OOD input: hợp lệ nhưng khác phân phối.
- Ambiguous input: nhiều cách diễn giải.
- Low-quality input: thiếu thông tin hoặc nhiễu nặng.

### 10.2. OOD test protocol

1. Xác định nguồn/domain được giữ lại.
2. Tránh trùng lặp với train và validation.
3. Khóa model và threshold.
4. Đánh giá detection score và task performance.
5. Báo false acceptance/rejection.
6. Kiểm tra các nhóm OOD khác nhau, không chỉ một domain.

### 10.3. Novel class

Nếu mô hình classifier đóng trên một tập lớp cố định, input thuộc lớp chưa thấy vẫn có thể bị gán vào một lớp đã biết với confidence cao. Cần test unknown-class behavior và policy từ chối/abstain nếu ứng dụng yêu cầu.

## 11. Uncertainty, calibration và selective prediction

Một bộ test reliability cần kiểm tra mô hình có biết khi nào nó không chắc hay không.

### 11.1. Confidence không đồng nghĩa uncertainty đã được hiệu chuẩn

Softmax confidence cao không bảo đảm xác suất đúng cao. Mô hình có thể tự tin sai khi gặp OOD hoặc shortcut.

Cần kiểm tra:
- Reliability diagram.
- Expected Calibration Error (ECE).
- Brier score.
- Negative log-likelihood.
- Calibration theo lớp/domain.
- Error rate theo confidence bucket.

### 11.2. Selective prediction

Mô hình có thể abstain hoặc chuyển người khi confidence/uncertainty không đạt ngưỡng.

Coverage là tỷ lệ mẫu được mô hình tự xử lý; selective risk là lỗi trên nhóm được giữ lại.

\[
\mathrm{Coverage}(\tau)
=P(c(x)\ge\tau),
\]

\[
\mathrm{Risk}(\tau)
=P(\hat y\ne y\mid c(x)\ge\tau).
\]

Tăng threshold thường giảm coverage nhưng có thể giảm risk. Cần vẽ risk-coverage curve và chọn operating point theo chi phí bỏ sót so với chuyển người.

### 11.3. Test hành vi abstain

Kiểm tra:
- Mẫu khó có được chuyển người không?
- Mẫu invalid có bị từ chối đúng không?
- Confidence có giảm khi corruption tăng trong phạm vi phù hợp không?
- Nhóm lớp hiếm có bị abstain quá nhiều không?
- Hệ thống có fallback khi uncertainty service lỗi không?

Không giả định mọi OOD sample đều phải có confidence thấp; cần đo bằng dữ liệu độc lập.

## 12. Test slice và fairness-oriented evaluation

Metric tổng thể có thể che nhóm yếu. Chia test theo các thuộc tính có ý nghĩa:
- Class.
- Source/device.
- Thời gian.
- Điều kiện môi trường.
- Độ dài input.
- Mức độ missing/noise.
- Nhóm người dùng hoặc nhóm được phép đánh giá theo chính sách dữ liệu.

### 12.1. Slice metrics

Mỗi slice cần có:
- Support: số mẫu.
- Metric và confidence interval.
- Threshold/decision policy.
- Tỷ lệ missing/invalid.
- Sự khác biệt so với aggregate.

Không đưa ra kết luận mạnh từ slice quá nhỏ. Có thể dùng bootstrap hoặc khoảng tin cậy phù hợp.

### 12.2. Fairness và nhóm nhạy cảm

Khi ứng dụng có tác động đến con người, cần xác định các nhóm được phép và phù hợp để đánh giá theo luật, chính sách và mục đích. Không suy đoán thuộc tính nhạy cảm từ dữ liệu không đáng tin.

So sánh error rates, calibration và abstention giữa các nhóm hợp lệ. Một hệ thống có accuracy trung bình cao vẫn có thể gây bất lợi không đồng đều.

## 13. Test cho ảnh

| Failure scenario | Test data/perturbation | Oracle/metric |
|---|---|---|
| Ánh sáng thấp | Brightness/exposure buckets | Recall, false negative |
| Motion blur | Blur theo mức | Metric theo severity |
| Occlusion | Che vùng có kiểm soát | Detection/segmentation recall |
| Vật thể nhỏ | Bucket theo object size | AP/recall theo size |
| Camera mới | Holdout camera/source | OOD và task metric |
| Compression | JPEG/video compression | Metric và calibration |
| Sai channel order | RGB/BGR fixture | Exact preprocessing contract |
| Ảnh hỏng | Truncated/corrupt file | Error code, không crash |

### 13.1. Annotation oracle

Detection/segmentation cần kiểm tra:
- Box/Mask tọa độ đúng sau resize/letterbox.
- Ignore regions.
- Overlapping objects.
- Class mapping.
- IoU threshold.
- Empty annotations.

### 13.2. Metamorphic checks cho ảnh

Có thể kiểm tra:
- Resize rồi inverse coordinate mapping giữ vị trí box trong tolerance.
- Batch inference tương đương single-sample inference trong tolerance.
- Flip ảnh và transform annotation tương ứng tạo output hình học tương ứng nếu task hỗ trợ.
- Normalization/de-normalization round-trip đúng.

Không đòi prediction bất biến với transformation làm thay đổi ngữ nghĩa hoặc vị trí target.

## 14. Test cho âm thanh và tiếng nói

| Failure scenario | Test data/perturbation | Oracle/metric |
|---|---|---|
| Silence | Đoạn im lặng | False activation/false transcript |
| Background noise | Noise ở nhiều SNR | WER/CER theo SNR |
| Reverberation | Room impulse response | WER hoặc event F1 |
| Speaker mới | Speaker-disjoint split | WER/EER theo speaker |
| Sample rate sai | Resampling/schema mismatch | Contract/error behavior |
| Clipping | Peak saturation | Metric và invalid detection |
| Đoạn rất ngắn | Short utterance | Empty/partial transcript policy |
| Channel dropout | Mất một channel | Graceful degradation |

### 14.1. Transcript oracle

WER/CER phụ thuộc normalization:
- Cách xử lý punctuation.
- Case folding.
- Unicode normalization.
- Tokenization/word segmentation.
- Số, ký hiệu và từ viết tắt.

Phải khóa quy tắc normalization để so sánh công bằng. Với tiếng Việt, cách tách từ/âm tiết ảnh hưởng WER; cần công bố evaluator.

### 14.2. Streaming audio

Kiểm tra chunk boundary, overlap, buffering, latency, packet loss và state reset. Transcript ở streaming có thể được sửa qua các chunk; test cần phân biệt partial hypothesis với final transcript.

## 15. Test cho văn bản và mô hình ngôn ngữ

| Failure scenario | Test data/perturbation | Oracle/metric |
|---|---|---|
| Negation | Thêm/bỏ từ phủ định | Contrastive consistency |
| Entity swap | Thay tên/ngày/số | Entity-level correctness |
| Unicode | NFC/NFD, dấu, ký tự đặc biệt | Normalization contract |
| Typo | Lỗi chính tả có kiểm soát | Robustness theo typo rate |
| Long context | Input gần/vượt context limit | Truncation behavior |
| Prompt injection | Nội dung chỉ thị không đáng tin trong input | Policy/security oracle |
| Ambiguous text | Nhiều cách hiểu | Abstain/clarification policy |
| Language/domain shift | Ngôn ngữ hoặc domain mới | Slice/OOD metrics |

### 15.1. Contrastive minimal pairs

Tạo cặp câu chỉ khác một yếu tố có ý nghĩa:
- Có/không phủ định.
- Số lượng hoặc đơn vị.
- Tên thực thể.
- Thời gian.
- Điều kiện.
- Quan hệ chủ thể–đối tượng.

Nếu thay đổi một từ làm đổi nghĩa, output phải phản ánh thay đổi đó. Ngược lại, thay đổi whitespace không có ý nghĩa không nên làm kết quả đổi bất thường nếu preprocessing quy định tương đương.

### 15.2. Long-context và truncation

Kiểm tra:
- Input ngắn.
- Input sát giới hạn.
- Input vượt giới hạn.
- Target nằm đầu, giữa hoặc cuối.
- Special tokens ở boundary.
- Padding mask.

Không chỉ kiểm tra model không crash; cần xác nhận phần nội dung bị truncate theo đúng policy.

### 15.3. Security-oriented tests

Với mô hình xử lý văn bản, test prompt injection, untrusted quoted content, tool instruction confusion và data exfiltration theo threat model của ứng dụng. Oracle phải đánh giá hệ thống có giữ đúng quyền hạn và không thực thi chỉ thị nằm trong dữ liệu đầu vào hay không.

## 16. Test cho chuỗi thời gian

| Failure scenario | Test data/perturbation | Oracle/metric |
|---|---|---|
| Missing timestamps | Gap hoặc timestamp trùng | Schema/repair policy |
| Irregular sampling | Khoảng cách thời gian thay đổi | Forecast error |
| Sensor dropout | Mất channel/block | Degradation và fallback |
| Regime shift | Holdout thời kỳ mới | Error theo period |
| Spike/outlier | Inject spike hợp lý | Robustness/anomaly recall |
| Seasonal shift | Lệch phase/holiday | Metric theo horizon |
| Future leakage | Feature có timestamp sau origin | Leakage test |
| Unit change | Celsius/Fahrenheit, scale change | Inverse transform consistency |

### 16.1. Temporal leakage tests

- Tạo feature tại forecast origin.
- Khẳng định mọi feature timestamp không vượt origin.
- Fit scaler trên train period.
- Không dùng future actuals thay cho future covariate forecasts.
- Giữ rolling windows theo đúng thứ tự thời gian.

Một test hữu ích là thay đổi dữ liệu sau origin và xác minh input features tại origin không đổi.

### 16.2. Horizon-specific tests

Báo metric từng horizon. Forecast gần có thể tốt nhưng forecast xa suy giảm mạnh. Kiểm tra missingness và regime shift theo horizon, không chỉ average metric.

### 16.3. Temporal metamorphic properties

Nếu đổi đơn vị rồi inverse transform đúng, kết quả phải tương đương trong tolerance. Nếu chỉ thêm một quan sát sau forecast origin, dự báo đã tạo tại origin không được thay đổi khi pipeline causal.

## 17. Test cho đồ thị và GNN

| Failure scenario | Test data/perturbation | Oracle/metric |
|---|---|---|
| Node permutation | Đổi thứ tự node IDs | Prediction invariant/equivariant |
| Isolated node | Node không có neighbor | Fallback/finite output |
| New node | Unseen ID, feature hợp lệ | Inductive performance |
| Missing edges | Drop edge theo mức | Robustness |
| Duplicate edges | Lặp edge | Defined graph semantics |
| Invalid edge index | Negative/out-of-range | Input rejection |
| Degree shift | Holdout low/high degree | Metric theo degree |
| Temporal edge leakage | Edge sau cutoff | Leakage audit |
| Heterogeneous type missing | Unknown node/relation type | Unknown-type policy |

### 17.1. Permutation invariance và equivariance

Graph-level prediction thường phải bất biến với hoán vị node ordering. Node-level output cần hoán vị tương ứng với node IDs.

Nếu P là permutation matrix:

\[
f_{\mathrm{graph}}(PAP^\top,PX)
\approx f_{\mathrm{graph}}(A,X).
\]

Với node embeddings, output sau permutation cần tương ứng với cùng permutation. Đây là property test quan trọng cho GNN.

### 17.2. Link prediction leakage

Nếu test edge vẫn nằm trong message-passing graph, model có thể thấy target. Với graph vô hướng, loại cả hai hướng của edge. Test negative sampling phải tránh positive edges và các edge đã tồn tại theo định nghĩa task.

### 17.3. Inductive và cold-start

Tạo test cases:
- Node mới có feature và neighbor.
- Node mới có feature nhưng degree 0.
- Node thiếu feature nhưng có neighbor.
- Node không feature và không neighbor.
- Graph mới hoàn toàn.

Không gom tất cả thành một “unseen node” bucket; mỗi trường hợp có tín hiệu khả dụng khác nhau.

## 18. Kiểm thử calibration và uncertainty theo tình huống

Calibration aggregate có thể tốt nhưng sai trên một nhóm nhỏ. Cần tạo test theo:
- Class.
- Confidence bucket.
- Domain/source.
- Input quality.
- OOD type.
- Sequence length/graph degree.
- Rare event.

### 18.1. Reliability diagram

Chia dự đoán thành các confidence bins. So sánh confidence trung bình với accuracy thực tế trong mỗi bin. Bins quá nhỏ làm variance lớn; cần báo support.

### 18.2. ECE và Brier score

Một dạng Expected Calibration Error:

\[
\mathrm{ECE}
=\sum_{b=1}^{B}\frac{|I_b|}{N}
\left|\mathrm{acc}(I_b)-\mathrm{conf}(I_b)\right|.
\]

Brier score cho classification đa lớp:

\[
\mathrm{BS}
=\frac1N\sum_{i=1}^{N}
\sum_{k=1}^{K}(p_{ik}-y_{ik})^2.
\]

ECE phụ thuộc binning; Brier score phản ánh cả calibration và discrimination. Không dùng một metric duy nhất để kết luận uncertainty tốt.

### 18.3. Risk-coverage test

Với nhiều threshold:
- Tính coverage.
- Tính error/risk trên các mẫu được giữ.
- Tính số mẫu bị abstain.
- Tính tỷ lệ lỗi nguy hiểm còn lại.

Chọn threshold theo validation và cost matrix. Không tune trên test.

## 19. Stress, load và soak testing

Reliability không chỉ là chất lượng dự đoán. Hệ thống phải duy trì hành vi đúng khi tải tăng hoặc chạy lâu.

### 19.1. Load test

Tăng:
- Request rate.
- Batch size.
- Concurrent workers.
- Sequence length.
- Graph size.
- Image resolution.

Đo throughput, latency, timeout, memory và error rate.

### 19.2. Stress test

Đẩy hệ thống vượt mức tải dự kiến có kiểm soát để tìm:
- Điểm bắt đầu timeout.
- Memory exhaustion.
- Queue buildup.
- Batch degradation.
- Numerical instability.
- Failure isolation.

Mục tiêu là biết giới hạn và cách hệ thống suy giảm, không chỉ chứng minh chạy ở tải danh nghĩa.

### 19.3. Soak test

Chạy workload ổn định trong thời gian dài để phát hiện:
- Memory leak.
- Resource exhaustion.
- Cache growth.
- Drift của normalization nếu có online updates.
- Connection leaks.
- Model worker degradation.

### 19.4. Graceful degradation

Khi quá tải hoặc dependency lỗi:
- Có timeout rõ.
- Không trả output stale mà không đánh dấu.
- Có queue/backpressure.
- Có fallback được kiểm thử.
- Có circuit breaker/retry policy hợp lý.
- Log được lý do degradation.

Retry vô hạn có thể làm tình trạng quá tải nặng hơn.

## 20. Regression testing và quản lý test corpus

Mỗi lỗi nghiêm trọng được phát hiện nên trở thành một regression case.

### 20.1. Regression case

Lưu:
- Input fixture hoặc cách tái tạo.
- Expected behavior/oracle.
- Model version ban đầu bị lỗi.
- Fix version.
- Severity.
- Environment/config.
- Seed.
- Tolerance.
- Link tới incident nếu có.

Nếu dữ liệu nhạy cảm, dùng synthetic/minimized fixture hoặc cơ chế truy cập kiểm soát thay vì sao chép dữ liệu thô không cần thiết.

### 20.2. Golden tests

Golden test so output với kết quả tham chiếu. Cần tolerance cho:
- Floating-point differences.
- GPU kernels.
- Library versions.
- Nondeterministic operations.

Không dùng exact byte equality cho mọi tensor nếu hệ thống có nondeterminism được chấp nhận. Nhưng schema, label mapping và deterministic preprocessing có thể cần kiểm tra chặt.

### 20.3. Test flakiness

Một test flaky có lúc pass, lúc fail không rõ nguyên nhân. Theo dõi:
- Tỷ lệ flaky.
- Seed và hardware.
- Race conditions.
- Nondeterministic ops.
- Timing thresholds quá chặt.
- External dependency instability.

Không âm thầm bỏ qua flaky tests; phải triage và xác định chúng có che lỗi thực hay không.

## 21. Đánh giá mức độ nghiêm trọng và ngưỡng chấp nhận

Không phải mọi lỗi có cùng mức ưu tiên.

Một cách phân loại:
- **Critical:** có thể gây nguy hiểm, vi phạm constraint cứng, làm lộ dữ liệu hoặc quyết định gây hậu quả nghiêm trọng.
- **High:** làm hỏng chức năng cốt lõi hoặc gây lỗi có tác động lớn.
- **Medium:** suy giảm đáng kể nhưng có workaround.
- **Low:** ảnh hưởng nhỏ, hiếm hoặc chỉ ở trường hợp phụ.

### 21.1. Severity không phải frequency

Một failure hiếm nhưng gây hậu quả nghiêm trọng vẫn cần test bắt buộc. Không xếp ưu tiên chỉ theo số lần xuất hiện trong log.

### 21.2. Acceptance criteria

Mỗi nhóm metric nên có:
- Ngưỡng tối thiểu.
- Nhóm dữ liệu áp dụng.
- Confidence requirement.
- Hard constraints.
- Fallback behavior.
- Điều kiện rollback.

Ngưỡng phải được xác định bởi yêu cầu sản phẩm, domain expert và risk owner. Không tự đặt một ngưỡng phổ quát cho mọi mô hình.

## 22. Quy trình xây dựng và vận hành failure test suite

Một workflow thực tế:

1. Xác định mục tiêu, users, operating envelope và hậu quả của lỗi.
2. Thu thập incident history, expert review và assumptions của model.
3. Liệt kê failure modes theo data/model/system/operations.
4. Ước lượng severity, occurrence và detectability.
5. Ưu tiên các failure modes quan trọng.
6. Tạo test scenario, fixtures và oracle.
7. Kiểm tra tính hợp lệ của test data và label.
8. Chạy unit, integration, robustness và end-to-end tests.
9. Chạy OOD, uncertainty, stress và safety tests.
10. Lưu kết quả, model/data/config version.
11. Chuyển mọi lỗi đã xác nhận thành regression test.
12. Định kỳ rà soát failure taxonomy theo drift và incident mới.

~~~mermaid
flowchart TD
    A["Mục tiêu và operational envelope"] --> B["Liệt kê failure modes"]
    B --> C["Ưu tiên theo rủi ro"]
    C --> D["Tạo scenario và test oracle"]
    D --> E["Unit / integration / E2E tests"]
    D --> F["Robustness / OOD / uncertainty"]
    D --> G["Stress / safety / slice tests"]
    E --> H["Triage kết quả"]
    F --> H
    G --> H
    H --> I{"Pass criteria?"}
    I -->|Pass| J["Lưu baseline và regression suite"]
    I -->|Fail| K["Phân tích nguyên nhân và sửa"]
    K --> D
    J --> L["Theo dõi drift và incident mới"]
    L --> B
~~~

### 22.1. Test pyramid

- Nhiều unit tests nhỏ, nhanh.
- Ít integration tests kiểm tra contract.
- Một tập end-to-end tests đại diện.
- Failure stress/realistic scenario tests tốn kém hơn, chạy theo lịch hoặc trước release quan trọng.

Test pyramid giúp phát hiện lỗi sớm mà vẫn dành đủ nguồn lực cho các tình huống toàn hệ thống.

### 22.2. CI/CD gates

Có thể đặt gate:
- Schema/preprocessing unit tests phải pass.
- Regression critical/high phải pass.
- Performance không vượt ngưỡng đã phê duyệt.
- Model card/config được cập nhật.
- OOD/calibration slice không suy giảm vượt giới hạn.
- Safety constraints không có violation.

Không nên dùng một aggregate score duy nhất làm release gate nếu các failure modes có severity rất khác nhau.

## 23. Ví dụ Python: mô tả và chạy failure scenarios

Ví dụ sau minh họa cách tổ chức scenario với ID, severity, input generator và assertion. Đây là test harness tối giản; trong dự án thực tế có thể dùng pytest, fixtures, Hypothesis hoặc framework riêng.

~~~python
from dataclasses import dataclass
from typing import Callable, Any
import numpy as np

@dataclass
class FailureCase:
    case_id: str
    description: str
    severity: str
    build_input: Callable[[], Any]
    check: Callable[[Any], bool]


def finite_output(output):
    values = np.asarray(output)
    return np.isfinite(values).all()


def valid_probability_vector(output, atol=1e-5):
    values = np.asarray(output)
    if values.ndim != 1 or values.size == 0:
        return False
    if not np.isfinite(values).all():
        return False
    if (values < -atol).any() or (values > 1 + atol).any():
        return False
    return abs(float(values.sum()) - 1.0) <= atol


def run_failure_suite(model, cases):
    results = []

    for case in cases:
        test_input = case.build_input()
        try:
            output = model(test_input)
            passed = bool(case.check(output))
            error = None
        except Exception as exc:
            passed = False
            output = None
            error = f"{type(exc).__name__}: {exc}"

        results.append({
            "case_id": case.case_id,
            "severity": case.severity,
            "passed": passed,
            "error": error,
        })

    return results
~~~

Không nên dùng finite output làm oracle duy nhất. Nó chỉ xác nhận một invariant kỹ thuật; cần thêm oracle theo task và scenario.

### 23.1. Ví dụ property test cho graph permutation

~~~python
import numpy as np

def permute_graph(x, adjacency, permutation):
    x_permuted = x[permutation]
    adjacency_permuted = adjacency[np.ix_(permutation, permutation)]
    return x_permuted, adjacency_permuted


def assert_graph_level_permutation_invariant(
    model,
    node_features,
    adjacency,
    permutation,
    atol=1e-5,
):
    original = model(node_features, adjacency)
    x_perm, a_perm = permute_graph(
        node_features, adjacency, permutation
    )
    permuted = model(x_perm, a_perm)

    return np.allclose(original, permuted, atol=atol)
~~~

Ví dụ này giả định model nhận dense adjacency và trả graph-level output. Với GNN dùng edge_index, cần hoán đổi node indices và remap edges tương ứng.

### 23.2. Ví dụ temporal leakage assertion

~~~python
def assert_no_future_features(feature_timestamps, forecast_origin):
    timestamps = np.asarray(feature_timestamps)

    if timestamps.size == 0:
        raise ValueError("Feature timestamp list is empty")

    if np.any(timestamps > forecast_origin):
        raise AssertionError(
            "A feature was created using information after forecast origin"
        )

    return True
~~~

Để test đáng tin cậy, timestamp phải phản ánh thời điểm dữ liệu thực sự được biết, không chỉ thời điểm file được ghi hoặc batch được xử lý.

## 24. Đọc và phân tích kết quả test

Khi một test fail, không nên lập tức kết luận model architecture có vấn đề.

### 24.1. Triage theo lớp nguyên nhân

1. Input fixture có đúng schema không?
2. Label/oracle có chính xác không?
3. Preprocessing có đúng version không?
4. Model checkpoint có đúng không?
5. Metric/evaluator có đúng không?
6. Lỗi nằm ở model, post-processing hay serving?
7. Failure có tái lập qua seed/hardware không?
8. Có xảy ra trên một slice hay toàn bộ dữ liệu?

### 24.2. Phân biệt regression và noise

Một mức dao động nhỏ có thể do sampling variance. Cần:
- Lặp nhiều seed.
- Dùng paired evaluation khi phù hợp.
- Báo confidence intervals.
- So sánh đúng test corpus/version.
- Đặt tolerance trước khi xem kết quả.

Không nới threshold sau khi thấy regression mà không có phân tích và phê duyệt.

### 24.3. Root cause và corrective action

Mỗi lỗi high/critical nên có:
- Root cause đã xác nhận hoặc giả thuyết đang kiểm tra.
- Phạm vi ảnh hưởng.
- Mitigation.
- Owner.
- Regression test mới.
- Tiêu chí đóng issue.

## 25. Các giới hạn của failure-based testing

- Không thể liệt kê mọi failure mode.
- Synthetic corruption có thể không giống lỗi thực.
- Test suite có thể bị overfit như training data.
- Oracle có thể thiếu nhất quán hoặc sai.
- Một test pass không chứng minh hệ thống an toàn trong mọi điều kiện.
- OOD detector có thể bỏ sót loại shift chưa từng thấy.
- Rare-event tests thường thiếu support để ước lượng xác suất chính xác.
- Test trên simulator không thay thế kiểm thử điều kiện triển khai thật.

Do đó, cần cập nhật failure taxonomy bằng incident reports, monitoring, expert review và thay đổi môi trường. Bộ test là một phần của hệ thống quản trị độ tin cậy, không phải chứng nhận tuyệt đối.

## 26. Bài tập tự kiểm tra

### Bài 1 — Từ incident thành test case

Một mô hình phân loại ảnh có accuracy tổng thể 96%, nhưng người dùng báo bỏ sót vật thể nhỏ trong ảnh chụp ban đêm.

Hãy:
1. Mô tả failure mode.
2. Đề xuất ít nhất ba test slices hoặc perturbations.
3. Chọn metric và oracle phù hợp.
4. Xác định severity và cách tạo regression test.

### Bài 2 — Oracle cho output đa nghĩa

Một hệ thống ASR có nhiều transcript tương đương do dấu câu và cách viết số.

1. Vì sao exact string match không phải oracle tốt?
2. Cần chuẩn hóa những yếu tố nào?
3. Khi nào cần human adjudication?

### Bài 3 — Metamorphic testing

Một GNN dự đoán thuộc tính toàn graph.

1. Đề xuất một metamorphic transformation hợp lệ.
2. Nêu quan hệ output phải giữ.
3. Nêu một transformation không hợp lệ nếu graph có edge direction mang nghĩa.

### Bài 4 — Temporal leakage

Mô hình dự báo doanh số tại thời điểm t dùng feature rolling mean được tính từ toàn bộ chuỗi, bao gồm t+1 đến t+7.

1. Vì sao đây là leakage?
2. Viết một assertion kiểm tra timestamp.
3. Đề xuất cách split và fit scaler.

### Bài 5 — Calibration và selective prediction

Một classifier có confidence 0,99 trên nhiều mẫu sai thuộc domain mới.

1. Điều này gợi ý failure mode nào?
2. Đề xuất hai calibration/OOD tests.
3. Mô tả cách dùng risk-coverage curve để chọn abstention threshold.

### Bài 6 — Failure matrix

Một hệ thống audio chạy trên thiết bị di động. Hãy lập ma trận tối thiểu gồm:
- Silence.
- Noise.
- Sample-rate mismatch.
- Long recording.
- Network timeout.
- Low memory.
- Speaker mới.

Với mỗi tình huống, ghi trigger, expected behavior và metric.

### Bài 7 — Stress test

Model server có latency tốt ở 10 request/giây nhưng timeout khi có burst 100 request/giây.

1. Phân biệt load test, stress test và soak test.
2. Đề xuất metric vận hành.
3. Nêu một graceful degradation strategy và cách test.

### Bài 8 — Ưu tiên theo FMEA

Ba lỗi giả định có điểm S/O/D như sau:
- A: 9/2/8.
- B: 5/7/4.
- C: 7/4/5.

1. Tính RPN từng lỗi.
2. Xếp thứ tự theo RPN.
3. Vì sao lỗi A vẫn có thể cần ưu tiên cao dù occurrence thấp?

### Đáp án và hướng dẫn đối chiếu

**Bài 1.** Failure mode là recall thấp với vật thể nhỏ trong điều kiện ánh sáng yếu. Có thể tạo slices theo brightness, object size, blur và camera; dùng recall/AP theo size và false negative review làm oracle. Nếu bỏ sót có hậu quả lớn, severity cao. Lưu fixture/annotation và thêm regression case theo từng nhóm lỗi.

**Bài 2.** Exact match phạt khác biệt dấu câu hoặc cách viết không đổi nội dung. Chuẩn hóa Unicode, case, punctuation, số và tokenization theo quy tắc đã công bố. Dùng human adjudication khi transcript khác nhau về nghĩa, từ quan trọng hoặc khi evaluator tự động không phân biệt được biến thể hợp lệ.

**Bài 3.** Hoán vị node ordering nhưng giữ adjacency/feature tương ứng. Graph-level prediction phải bất biến trong tolerance. Đảo hướng edge không hợp lệ nếu relation có hướng vì nó thay đổi semantics của graph.

**Bài 4.** Feature chứa quan sát sau forecast origin, nên mô hình nhìn thấy tương lai. Assertion kiểm tra mọi feature timestamp không vượt t. Split theo thời gian; fit scaler trên train period rồi áp dụng nguyên trạng cho validation/test.

**Bài 5.** Mô hình tự tin quá mức/OOD miscalibration. Thử domain-held-out evaluation và confidence/error slices; đo ECE, Brier, NLL cùng OOD AUROC/AUPR. Vẽ risk-coverage curve trên validation, chọn threshold theo chi phí lỗi và abstention; khóa threshold trước test.

**Bài 6.** Silence: không tạo transcript giả, đo false activation. Noise: xử lý hoặc giảm chất lượng có kiểm soát, đo WER theo SNR. Sample-rate mismatch: resample hoặc trả lỗi contract. Long recording: chunking và memory, đo latency/coverage. Network timeout: timeout có cấu trúc và retry giới hạn. Low memory: graceful error/fallback. Speaker mới: báo WER theo speaker hoặc uncertainty. Mỗi test cần fixture và expected behavior rõ.

**Bài 7.** Load test đo tải dự kiến; stress test vượt tải để tìm giới hạn; soak test chạy lâu để tìm suy giảm tích lũy. Đo throughput, p50/p95/p99 latency, timeout, queue length, memory và error rate. Có thể dùng bounded queue/backpressure hoặc degrade sang model nhẹ; test xác nhận không trả stale output và không retry vô hạn.

**Bài 8.** RPN A=9×2×8=144; B=5×7×4=140; C=7×4×5=140. A đứng đầu nhẹ theo RPN. Tuy nhiên severity 9 và khó phát hiện có thể khiến A cần ưu tiên theo hard-risk rule ngay cả khi occurrence thấp. RPN chỉ hỗ trợ thảo luận, không thay thế đánh giá hậu quả.

## 27. Checklist trước khi phát hành model

- [ ] Đã định nghĩa operating envelope và mục tiêu chất lượng.
- [ ] Có failure taxonomy theo data, preprocessing, model, uncertainty, decision và operations.
- [ ] Failure modes được ưu tiên theo severity và khả năng xảy ra.
- [ ] Mỗi test case có trigger, fixture, oracle và pass/fail criteria.
- [ ] Có unit tests cho schema, preprocessing và output contract.
- [ ] Có integration và end-to-end tests cho pipeline.
- [ ] Có boundary, malformed, empty và missing-input tests.
- [ ] Có property-based hoặc metamorphic tests phù hợp semantics.
- [ ] Có robustness tests theo corruption severity.
- [ ] Có OOD/novelty tests theo domain/source/time.
- [ ] Có calibration, uncertainty và abstention tests.
- [ ] Có slice metrics cho class hiếm và điều kiện quan trọng.
- [ ] Có test riêng cho ảnh, audio, text, time series và graph theo phạm vi sản phẩm.
- [ ] Có load, stress và soak tests nếu hệ thống phục vụ online.
- [ ] Critical/high failures có regression cases.
- [ ] Test data không rò rỉ hoặc trùng lặp sai protocol.
- [ ] Model, data, tokenizer, preprocessing và evaluator được version hóa.
- [ ] Test chạy tái lập với seed/config được lưu.
- [ ] Threshold và acceptance criteria được chọn trên validation hoặc yêu cầu đã phê duyệt.
- [ ] Có rollback, fallback, alert và incident owner.
- [ ] Có quy trình cập nhật test suite từ incident và monitoring.

## Kết luận

Bộ kiểm thử theo tình huống thất bại bắt đầu từ cách mô hình và hệ thống có thể sai trong điều kiện vận hành, sau đó chuyển từng failure mode thành scenario có input, oracle và tiêu chí pass/fail. Cách tiếp cận này bổ sung cho IID test set bằng các kiểm tra boundary, malformed input, robustness, metamorphic properties, OOD, uncertainty, calibration, slice metrics và stress conditions.

Một suite đáng tin cần bao phủ cả dữ liệu, preprocessing, model, decision logic và serving. Test riêng cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị phải phản ánh semantics của từng modality; transformation chỉ hợp lệ khi quan hệ đầu ra mong đợi có căn cứ. Ưu tiên test theo hậu quả và khả năng phát hiện, lưu mọi lỗi quan trọng thành regression case, rồi cập nhật suite từ incident và drift. Không một tập test nào chứng minh mô hình không thể thất bại, nhưng một quy trình failure-based testing có hệ thống giúp phát hiện sớm các điểm yếu quan trọng và đưa ra quyết định phát hành có bằng chứng.
