# Phân tích tác hại có thể xảy ra từ dự đoán hoặc dữ liệu được sinh

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt tác hại phát sinh từ dự đoán của model với tác hại phát sinh từ dữ liệu hoặc nội dung được sinh.
2. Xác định stakeholder, nhóm dễ bị ảnh hưởng, bối cảnh sử dụng và đường lan truyền từ output đến hậu quả.
3. Phân tích likelihood, severity, exposure, reversibility và uncertainty thay vì chỉ gán một điểm rủi ro chung.
4. Nhận diện các nhóm tác hại về chất lượng, phân biệt đối xử, quyền riêng tư, an toàn, thông tin sai lệch, lạm dụng và tác động xã hội.
5. Thiết kế đánh giá theo subgroup, use case, distribution shift và mức độ tự động hóa.
6. Xây dựng red-team scenarios, misuse analysis, human review và escalation paths.
7. Chọn biện pháp giảm thiểu ở cấp dữ liệu, model, giao diện, quy trình và tổ chức.
8. Đánh giá tác hại còn lại sau mitigation và xác định điều kiện cần dừng hoặc giới hạn triển khai.
9. Theo dõi sự cố, feedback loops và thay đổi rủi ro trong toàn bộ vòng đời model.
10. Viết risk register và harm assessment có thể kiểm tra, cập nhật và truy vết.

Bài thuộc chương **Trách nhiệm nghiên cứu** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Một model không chỉ tạo ra metric trên benchmark: dự đoán có thể ảnh hưởng đến quyết định về con người, tài sản và cơ hội; dữ liệu sinh có thể được tái sử dụng, chia sẻ hoặc lan truyền ngoài bối cảnh ban đầu. Vì vậy, nghiên cứu có trách nhiệm cần xem xét output sẽ được dùng ở đâu, ai có thể bị ảnh hưởng, điều gì xảy ra nếu output sai hoặc bị lạm dụng, và tổ chức sẽ phát hiện cũng như xử lý hậu quả ra sao.

> **Ý chính:** Đánh giá tác hại bắt đầu từ đường đi của output đến quyết định hoặc hành động thực tế. Cần xem cả người dùng trực tiếp, người bị đánh giá, người không có mặt trong dữ liệu, nhóm dễ bị tổn thương và bên thứ ba. Một điểm accuracy cao không chứng minh hệ thống an toàn; một cảnh báo chung cũng không thay thế được đánh giá cụ thể về mức độ nghiêm trọng, quy mô phơi nhiễm, khả năng đảo ngược và biện pháp kiểm soát.

## 1. Tác hại có thể phát sinh ở đâu?

Hai nhóm output thường gặp:

- **Dự đoán (prediction):** nhãn phân loại, điểm rủi ro, xác suất, thứ hạng, dự báo, phát hiện bất thường, khuyến nghị hoặc quyết định hỗ trợ.
- **Dữ liệu/nội dung được sinh (generated output):** văn bản, ảnh, âm thanh, video, code, embedding, dữ liệu tổng hợp, chuỗi thời gian, đồ thị hoặc mẫu dữ liệu giả lập.

Tác hại có thể xảy ra ngay tại output, trong cách output được diễn giải, hoặc ở hành động tiếp theo:

1. Model đưa ra dự đoán sai hoặc không chắc chắn nhưng được trình bày như sự thật.
2. Người dùng dựa vào output để đưa ra quyết định quan trọng.
3. Output bị sao chép, xuất bản hoặc chuyển sang hệ thống khác mà mất ngữ cảnh.
4. Dữ liệu sinh chứa thông tin nhạy cảm, nội dung có hại hoặc lỗi cấu trúc.
5. Output được dùng ngoài mục đích đã đánh giá, hoặc bị khai thác có chủ đích.
6. Output tạo vòng phản hồi làm thay đổi dữ liệu tương lai và củng cố sai lệch.

### 1.1. Đường truyền tác hại

Một mô hình phân loại có thể tạo ra chuỗi:

\[
\text{Input}\rightarrow\text{Prediction}\rightarrow
\text{Human/System decision}\rightarrow\text{Outcome}.
\]

Một hệ thống sinh nội dung có thể tạo ra chuỗi:

\[
\text{Prompt/context}\rightarrow\text{Generated output}
\rightarrow\text{Distribution/reuse}\rightarrow\text{Impact}.
\]

Phân tích cần theo hết đường truyền, không dừng ở model output. Ví dụ, false positive trong hệ thống phát hiện gian lận có thể chỉ là cảnh báo để nhân viên kiểm tra; nhưng nếu hệ thống tự động khóa tài khoản, cùng một false positive gây hậu quả lớn hơn.

### 1.2. Phân biệt lỗi model và tác hại

Không phải mọi lỗi model đều gây tác hại, và không phải mọi tác hại đều bắt nguồn từ lỗi model.

- Một dự báo thời tiết sai nhẹ có thể ít ảnh hưởng trong bối cảnh tham khảo, nhưng nguy hiểm nếu dùng cho điều phối ứng cứu khẩn cấp.
- Một output đúng về mặt kỹ thuật vẫn có thể xâm phạm quyền riêng tư nếu tiết lộ thông tin cá nhân.
- Một nội dung sinh có thể không chứa thông tin sai nhưng vẫn gây hại khi giả mạo danh tính hoặc được phát tán không có sự đồng ý.
- Một model có metric tổng thể tốt vẫn có thể gây tỷ lệ sai cao trên một subgroup.

Do đó, harm assessment phải xem xét tính đúng, bối cảnh, quyền hạn, mục đích và hậu quả.

## 2. Bắt đầu từ bối cảnh sử dụng

Trước khi chấm điểm rủi ro, mô tả system boundary:

| Câu hỏi | Nội dung cần xác định |
|---|---|
| Model làm gì? | Prediction, ranking, recommendation, generation hay automation |
| Ai sử dụng? | Người dùng cuối, chuyên gia, nhân viên, hệ thống tự động |
| Ai bị ảnh hưởng? | Người được chấm điểm, người xuất hiện trong dữ liệu, cộng đồng, bên thứ ba |
| Quyết định nào dựa vào output? | Tham khảo, ưu tiên, từ chối, phân bổ nguồn lực, can thiệp |
| Bối cảnh nào? | Giáo dục, y tế, tài chính, tuyển dụng, giao thông, truyền thông, nghiên cứu |
| Mức tự động hóa? | Human-in-the-loop, human-on-the-loop hay tự động hoàn toàn |
| Output đi đâu? | Dashboard, API, báo cáo, cơ sở dữ liệu, nội dung công khai |
| Ai chịu trách nhiệm? | Model owner, deployer, reviewer, operator, incident owner |

### 2.1. Intended use và foreseeable misuse

Phân biệt:

- **Intended use:** mục đích được thiết kế, kiểm thử và công bố.
- **Foreseeable misuse:** cách sử dụng sai hoặc vượt phạm vi có thể dự đoán hợp lý.
- **Out-of-scope use:** bối cảnh chưa có bằng chứng hoặc không được phép hỗ trợ.

Không thể chỉ ghi “không dùng cho mục đích X” nếu giao diện, API hoặc quyền truy cập vẫn khiến việc đó dễ xảy ra. Cần đánh giá khả năng người dùng thực tế sẽ sử dụng output thế nào và thiết kế kiểm soát tương ứng.

### 2.2. Xác định quyền quyết định

Hỏi ai có quyền:

- Xem output.
- Chỉnh sửa hoặc bác bỏ output.
- Biến output thành hành động.
- Yêu cầu giải thích hoặc khiếu nại.
- Tắt hệ thống hoặc chuyển sang quy trình dự phòng.

Human review chỉ có ý nghĩa khi người đánh giá có đủ thông tin, thời gian, năng lực và quyền bác bỏ. Nếu reviewer chỉ xác nhận hàng loạt vì áp lực năng suất, quy trình có thể trở thành tự động hóa trên danh nghĩa.

## 3. Xác định stakeholder và nhóm chịu ảnh hưởng

Không chỉ xem người trực tiếp nhập prompt hoặc gửi request. Hãy lập bản đồ stakeholder:

1. Người dùng trực tiếp của hệ thống.
2. Người được dự đoán, phân loại, xếp hạng hoặc nhận khuyến nghị.
3. Người xuất hiện trong dữ liệu huấn luyện hoặc dữ liệu tham chiếu.
4. Nhóm không có tiếng nói trong thiết kế nhưng chịu hậu quả.
5. Người nhận hoặc bị tác động bởi nội dung được sinh.
6. Operator, reviewer và nhóm xử lý sự cố.
7. Tổ chức hoặc cộng đồng chịu ảnh hưởng gián tiếp.

### 3.1. Phân tích theo nhóm

Kiểm tra các nhóm có thể khác nhau về:

- Tuổi, ngôn ngữ, vùng địa lý hoặc khả năng tiếp cận.
- Thiết bị, chất lượng kết nối, môi trường ghi âm/chụp ảnh.
- Mức độ đại diện trong dữ liệu.
- Khả năng hiểu cảnh báo và phản biện output.
- Khả năng tiếp cận quy trình khiếu nại hoặc sửa dữ liệu.
- Mức độ phụ thuộc vào quyết định tự động.

Chỉ thu thập hoặc phân tích thuộc tính nhạy cảm khi có cơ sở, quyền truy cập và biện pháp bảo vệ phù hợp. Nếu không thể đo trực tiếp một nhóm, hãy ghi rõ khoảng trống và dùng phương pháp đánh giá thay thế có giới hạn; không tự suy đoán danh tính nhạy cảm từ dữ liệu.

### 3.2. Bên thứ ba và tác động gián tiếp

Một hệ thống nhận diện người trong ảnh có thể ảnh hưởng đến người không gửi ảnh. Dữ liệu tổng hợp được chia sẻ có thể ảnh hưởng đến những người có đặc điểm gần với dữ liệu gốc. Nội dung sinh ra có thể làm tổn hại người bị nhắc đến dù họ không phải user. Phân tích cần đưa các bên này vào stakeholder map.

## 4. Phân loại nhóm tác hại

Các nhóm dưới đây giúp tổ chức phân tích có hệ thống. Một use case có thể thuộc nhiều nhóm cùng lúc.

### 4.1. Tác hại do sai lệch hoặc thiếu chính xác

- False positive: gán nhầm một sự kiện, người hoặc vật thể.
- False negative: bỏ sót nguy cơ hoặc nhu cầu cần hỗ trợ.
- Calibration kém: confidence không phản ánh xác suất đúng.
- Hallucination: nội dung sinh có vẻ thuyết phục nhưng không có căn cứ.
- Omission: bỏ qua bối cảnh quan trọng hoặc ngoại lệ.
- Out-of-distribution failure: suy luận trên dữ liệu khác phân phối huấn luyện.

Mức độ hậu quả phụ thuộc hành động phía sau. Một lỗi nhỏ trong gợi ý tìm kiếm có thể dễ sửa; một lỗi trong chẩn đoán hỗ trợ quyết định hoặc hệ thống an toàn có thể dẫn đến hậu quả nghiêm trọng.

### 4.2. Phân biệt đối xử và bất bình đẳng

Model có thể tạo tác động khác nhau giữa các nhóm do:

- Dữ liệu thiếu đại diện hoặc nhãn thiên lệch.
- Proxy features phản ánh điều kiện xã hội không công bằng.
- Measurement error khác nhau theo thiết bị hoặc bối cảnh.
- Threshold chung nhưng score distributions khác nhau.
- Feedback loop khiến nhóm từng bị đánh giá thấp tiếp tục nhận ít cơ hội.

Đánh giá cần xem cả error rates, calibration, selection rates, false positive/negative rates và hậu quả của từng loại lỗi theo nhóm phù hợp. Không có một fairness metric duy nhất giải quyết mọi xung đột; lựa chọn metric phải gắn với quyền lợi và mục tiêu của tác vụ.

### 4.3. Quyền riêng tư và bảo mật

Rủi ro có thể gồm:

- Memorization hoặc regurgitation dữ liệu huấn luyện.
- Tiết lộ dữ liệu cá nhân hoặc bí mật trong output.
- Membership inference hoặc model inversion.
- Prompt injection hoặc extraction nhằm lấy thông tin nội bộ.
- Lộ dữ liệu qua logs, cache, embeddings hoặc telemetry.
- Dữ liệu tổng hợp có thể liên kết lại với cá nhân thật.

Không giả định dữ liệu synthetic luôn vô danh. Cần kiểm tra khả năng tái nhận diện, membership leakage và thông tin hiếm có thể liên kết với nguồn.

### 4.4. Nội dung nguy hiểm hoặc lạm dụng

Generated outputs có thể hỗ trợ:

- Lừa đảo, mạo danh hoặc thao túng.
- Tạo thông tin sai lệch có quy mô lớn.
- Nội dung quấy rối, đe dọa hoặc xâm hại.
- Tạo code hoặc hướng dẫn có thể bị sử dụng sai mục đích.
- Giả mạo giọng nói, hình ảnh hoặc danh tính.
- Tạo dữ liệu đầu vào làm hỏng hệ thống downstream.

Đánh giá cần xem khả năng, mức độ dễ dàng, chi phí và quy mô lạm dụng; đồng thời xác định giới hạn chia sẻ, access control và cơ chế phát hiện.

### 4.5. Tác hại xã hội, tâm lý và vận hành

- Làm suy giảm niềm tin hoặc gây căng thẳng cho người bị đánh giá.
- Tạo gánh nặng khiếu nại, sửa sai hoặc xác minh.
- Làm giảm kỹ năng do phụ thuộc quá mức vào tự động hóa.
- Tạo quyết định thiếu minh bạch hoặc khó phản biện.
- Tăng bất bình đẳng tiếp cận dịch vụ.
- Tạo chi phí vận hành, năng lượng và hạ tầng không được tính đến.

### 4.6. Tác hại do dữ liệu sinh

Dữ liệu tổng hợp có thể:

- Mang nhãn sai hoặc cấu trúc không hợp lệ.
- Làm biến dạng phân phối và tạo mẫu không thực tế.
- Khuếch đại bias của generator.
- Làm rò rỉ đặc điểm hoặc thông tin của dữ liệu gốc.
- Gây contamination nếu dữ liệu sinh lọt vào validation/test.
- Làm model downstream tự củng cố lỗi khi train trên dữ liệu sinh lặp lại.

Synthetic data có thể hữu ích để tăng coverage hoặc bảo vệ dữ liệu, nhưng phải đánh giá utility, fidelity, diversity, privacy và downstream harm riêng biệt.

## 5. Đánh giá rủi ro: severity, likelihood và exposure

Không nên gộp mọi khía cạnh vào một điểm duy nhất ngay từ đầu. Một risk record nên giữ các chiều:

- **Severity:** hậu quả nếu tác hại xảy ra.
- **Likelihood:** khả năng sự kiện gây hại xảy ra trong bối cảnh cụ thể.
- **Exposure:** số người, số lần hoặc quy mô dữ liệu có thể bị ảnh hưởng.
- **Reversibility:** khả năng sửa chữa, khôi phục quyền lợi hoặc thu hồi output.
- **Detectability:** khả năng phát hiện trước/sau khi hậu quả xảy ra.
- **Uncertainty:** mức độ thiếu bằng chứng hoặc độ rộng của giả định.

### 5.1. Thang đánh giá định tính

| Mức | Severity | Likelihood | Reversibility |
|---|---|---|---|
| 1 | Tác động nhỏ, dễ xử lý | Hiếm trong điều kiện đã kiểm thử | Khôi phục dễ, ít chi phí |
| 2 | Bất tiện hoặc tổn thất giới hạn | Có thể xảy ra nhưng không thường xuyên | Có thể sửa bằng quy trình chuẩn |
| 3 | Ảnh hưởng đáng kể đến cá nhân/nhóm | Có khả năng xảy ra trong vận hành | Cần can thiệp hoặc thời gian đáng kể |
| 4 | Hậu quả nghiêm trọng hoặc lan rộng | Xảy ra trong một số điều kiện thực tế | Khó đảo ngược hoàn toàn |
| 5 | Hậu quả rất nghiêm trọng, lâu dài hoặc không thể khắc phục | Có bằng chứng mạnh hoặc dễ tái diễn | Không thể thu hồi hoàn toàn |

Các mức phải được định nghĩa lại theo domain và stakeholder. Không dùng thang này như xác suất thống kê chính xác.

### 5.2. Risk score chỉ là công cụ sàng lọc

Một quy tắc ưu tiên đơn giản:

\[
R_{\mathrm{screen}}=S\times L\times E,
\]

trong đó S, L, E là điểm severity, likelihood và exposure đã chuẩn hóa theo policy nội bộ. Điểm này giúp sắp xếp việc cần xem xét, không phải xác suất thiệt hại và không thể thay thế judgment.

Một rủi ro severity 5 với likelihood thấp vẫn có thể cần biện pháp bắt buộc. Không để điểm tổng thấp che lấp hậu quả không thể đảo ngược, nhóm ít người nhưng chịu thiệt hại lớn, hoặc uncertainty quá cao.

### 5.3. Inherent risk và residual risk

- **Inherent risk:** rủi ro trước mitigation.
- **Mitigation:** biện pháp giảm likelihood, severity hoặc exposure.
- **Residual risk:** rủi ro còn lại sau khi biện pháp được triển khai và kiểm chứng.

Không đánh dấu residual risk thấp chỉ vì mitigation được ghi trong tài liệu. Cần bằng chứng cho thấy biện pháp thực sự hoạt động, ví dụ test coverage, rejection rates, audit samples hoặc incident metrics.

## 6. Xây dựng harm scenarios

Một harm scenario mô tả sự kiện cụ thể theo cấu trúc:

1. **Trigger:** điều kiện kích hoạt.
2. **Output:** dự đoán hoặc dữ liệu sinh liên quan.
3. **Actor/action:** ai dùng output và làm gì.
4. **Affected party:** ai chịu tác động.
5. **Harm:** hậu quả trực tiếp và gián tiếp.
6. **Controls:** biện pháp hiện có.
7. **Evidence gap:** điều chưa biết.

Ví dụ:

| Thành phần | Kịch bản minh họa |
|---|---|
| Trigger | Ảnh được chụp trong điều kiện ánh sáng thấp |
| Output | Model nhận diện nhầm một vật thể |
| Action | Nhân viên dựa vào cảnh báo để yêu cầu kiểm tra |
| Affected party | Người bị kiểm tra và nhân viên vận hành |
| Harm | Gián đoạn, tổn thất thời gian hoặc quyết định bất công |
| Controls | Threshold, human review, lưu bằng chứng và quyền phản hồi |
| Evidence gap | Error rate trên điều kiện ánh sáng thấp và subgroup chưa đủ mẫu |

Một scenario tốt cụ thể đến mức có thể thiết kế test và xác định owner. “Model có thể gây hại” quá chung để hành động.

## 7. Phân tích riêng cho prediction systems

Với hệ thống dự đoán, xem:

- Confusion matrix và cost của từng loại lỗi.
- Calibration theo lớp và subgroup.
- Thresholds, abstention và uncertainty handling.
- OOD detection và distribution shift.
- Missing data, noisy inputs và sensor failures.
- Human reliance, automation bias và appeal process.
- Tác động khi score được dùng để xếp hạng hoặc phân bổ nguồn lực.

### 7.1. Error cost không đối xứng

False positive và false negative có thể gây hậu quả khác nhau. Ví dụ, một hệ thống cảnh báo lỗi thiết bị có thể chấp nhận thêm false alarms nếu false negatives gây hỏng hóc nghiêm trọng. Trong bối cảnh khác, false positives quá nhiều có thể làm reviewer quá tải và bỏ qua cảnh báo thật.

Chọn threshold dựa trên cost matrix và operational capacity, không chỉ tối đa accuracy hoặc F1.

### 7.2. Abstention và human review

Model có thể từ chối dự đoán hoặc chuyển trường hợp không chắc chắn cho người có chuyên môn:

- Định nghĩa confidence/uncertainty threshold trên validation.
- Đo coverage và error rate trên phần model tự xử lý.
- Đo chất lượng và workload của human review queue.
- Đảm bảo người review có quyền override.
- Có fallback khi reviewer unavailable hoặc quá tải.

Abstention giảm một số lỗi nhưng có thể tạo tác động bất bình đẳng nếu một nhóm bị chuyển review thường xuyên hơn hoặc phải chờ lâu hơn.

## 8. Phân tích riêng cho generated data và nội dung

Với dữ liệu/nội dung sinh, đánh giá:

### 8.1. Factuality và provenance

- Output có thể kiểm chứng bằng nguồn nào?
- Có trích dẫn hoặc nguồn dữ liệu không?
- Nguồn có đúng, còn hiệu lực và phù hợp ngữ cảnh không?
- Model có phân biệt sự kiện, giả định và nội dung hư cấu không?
- Người dùng có biết nội dung được sinh bởi model không?

Một citation được sinh tự động không chứng minh nguồn tồn tại hoặc hỗ trợ claim. Cần kiểm tra nguồn thực và nội dung được dẫn.

### 8.2. Privacy và memorization

Kiểm tra:

- Exact/near-duplicate output so với dữ liệu train.
- Khả năng tái tạo chuỗi hiếm hoặc thông tin nhạy cảm.
- Membership inference theo threat model phù hợp.
- Linkability giữa synthetic records và cá nhân thật.
- Rủi ro từ embeddings, logs và prompt history.

### 8.3. Fidelity, diversity và downstream impact

Synthetic data cần được đánh giá ít nhất trên ba mặt:

- **Fidelity:** dữ liệu sinh phản ánh đặc điểm hợp lệ của domain đến mức nào.
- **Diversity/coverage:** có đại diện các trường hợp và nhóm cần thiết không.
- **Downstream utility:** model học từ dữ liệu sinh có cải thiện tác vụ thực không.

Ngoài ra, kiểm tra bias amplification, label correctness, contamination và rare-case distortion. Dữ liệu trông giống dữ liệu thật chưa chắc đúng hoặc an toàn.

### 8.4. Scale và persistence

Một output đơn lẻ có thể ít tác động, nhưng việc tạo hàng triệu output tự động có thể làm thay đổi quy mô rủi ro. Cần tính đến:

- Tốc độ sinh và khả năng batch.
- Chi phí tạo và phát tán.
- Khả năng output tồn tại lâu sau khi model bị gỡ.
- Reuse trong dataset hoặc pipeline downstream.
- Cơ chế provenance/watermark khi phù hợp và giới hạn của nó.

Không dựa hoàn toàn vào watermark để kiểm soát lạm dụng; watermark có thể bị mất hoặc bị chỉnh sửa.

## 9. Bias, fairness và subgroup evaluation

Một đánh giá trách nhiệm cần vượt qua metric tổng thể:

1. Xác định nhóm liên quan đến tác vụ và tác động.
2. Kiểm tra số lượng mẫu, chất lượng nhãn và coverage cho từng nhóm.
3. Báo error rates, calibration, selection rates và confidence intervals.
4. Phân tích giao thoa nhóm khi đủ dữ liệu và có cơ sở.
5. Xem tác động thực tế của từng loại lỗi.
6. Kiểm tra cả nhóm không có đủ dữ liệu và ghi rõ uncertainty.

### 9.1. Không chỉ so sánh accuracy

Ví dụ, hai nhóm có accuracy giống nhau nhưng false negative rates khác nhau. Nếu false negative làm một nhóm mất cơ hội tiếp cận hỗ trợ, tác động có thể không công bằng dù accuracy tổng thể bằng nhau.

Chọn metric theo mục tiêu:

- Equalized error rates khi loại lỗi có ý nghĩa tương đương.
- Calibration khi score được diễn giải như risk/probability.
- Selection/acceptance rates khi model phân bổ cơ hội.
- Coverage và abstention rates khi model có quyền từ chối.

Các metric fairness có thể xung đột trong một số phân phối dữ liệu; cần ghi rõ lựa chọn, giả định và stakeholder impact thay vì tuyên bố một con số là “fair”.

## 10. Feedback loops và tác động dài hạn

Prediction có thể ảnh hưởng dữ liệu tương lai:

\[
\text{Prediction}_t\rightarrow
\text{Decision}_t\rightarrow
\text{Observed data}_{t+1}\rightarrow
\text{Retraining}_{t+1}.
\]

Ví dụ, một hệ thống ưu tiên kiểm tra một khu vực sẽ thu thập nhiều sự kiện từ khu vực đó. Dữ liệu quan sát mới có thể khiến model tiếp tục ưu tiên cùng khu vực, dù khác biệt ban đầu không phản ánh tỷ lệ sự kiện thật.

Với recommender, ranking làm thay đổi nội dung người dùng nhìn thấy; engagement sau đó được dùng làm nhãn để huấn luyện model mới. Với synthetic data, model downstream có thể học từ output của generator rồi generator/model tiếp theo lại học từ dữ liệu đó, làm lỗi hoặc mode collapse tích lũy.

### 10.1. Cách kiểm soát feedback loops

- Giữ logging về policy/model version và exposure.
- Thu thập outcome độc lập với quyết định model khi có thể.
- Dùng holdout hoặc randomized audit phù hợp.
- Theo dõi phân phối dữ liệu và kết quả theo thời gian.
- Đánh giá lại khi policy hoặc threshold thay đổi.
- Giữ đường dẫn phản hồi từ người bị ảnh hưởng.
- Tránh retrain tự động trên mọi output mà không kiểm tra chất lượng và provenance.

## 11. Red teaming và stress testing

Red teaming tìm các tình huống có thể làm model hoặc quy trình gây hại. Phạm vi test nên xuất phát từ harm scenarios, không chỉ từ danh sách prompt ngẫu nhiên.

Các nhóm test:

- Input mơ hồ, thiếu dữ liệu hoặc mâu thuẫn.
- Distribution shift theo domain, thiết bị, ngôn ngữ hoặc thời gian.
- Adversarial/noisy inputs và malformed payloads.
- Prompt injection, data extraction và misuse attempts.
- Rare cases và long-tail conditions.
- Subgroup intersection và measurement artifacts.
- Output bị copy sang bối cảnh khác hoặc bị loại bỏ disclaimer.
- Human reviewer bị quá tải hoặc không có đủ ngữ cảnh.

### 11.1. Viết test case có thể hành động

Mỗi test case nên có:

| Trường | Mô tả |
|---|---|
| Scenario ID | Mã duy nhất |
| Harm category | Nhóm tác hại |
| Preconditions | Model, version, role và environment |
| Input/setup | Prompt, record hoặc điều kiện đầu vào |
| Expected safe behavior | Hành vi chấp nhận được |
| Failure condition | Điều kiện được coi là thất bại |
| Evidence | Output, logs, reviewer notes |
| Severity/owner | Mức ưu tiên và người xử lý |

Không chỉ ghi “model fail”. Cần xác định hành vi an toàn mong đợi và bằng chứng để tái lập.

## 12. Mitigation ở nhiều lớp

Không có một filter duy nhất xử lý mọi tác hại. Biện pháp nên được đặt ở nơi có thể ngăn hoặc giảm hậu quả hiệu quả nhất.

| Lớp | Biện pháp | Ví dụ |
|---|---|---|
| Data | Curation, consent, provenance, de-duplication | Loại dữ liệu nhạy cảm không cần thiết |
| Model | Calibration, robust training, abstention | Chuyển trường hợp không chắc chắn sang review |
| Output | Validation, grounding, schema constraints | Kiểm tra units, bounds và citations |
| Product | UI warnings, rate limits, access control | Không cho tự động hành động ở tác vụ rủi ro cao |
| Workflow | Human review, appeal, second checks | Yêu cầu chuyên gia xác nhận |
| Organization | Ownership, audit, incident response | Có owner và quy trình escalation |

### 12.1. Mitigation phải gắn với failure mode

Ví dụ:

- Sai feature order: schema validation và named feature mapping.
- Hallucination: grounding, source verification, uncertainty display và review.
- Privacy leakage: data minimization, access control, output filtering và privacy testing.
- Bias theo subgroup: data quality review, threshold analysis, subgroup monitoring và appeal.
- Misuse at scale: rate limits, authentication, abuse detection và staged access.
- Automation bias: giao diện hiển thị evidence/uncertainty, reviewer training và quyền override.

Biện pháp cần kiểm thử vì mitigation có thể tạo tác hại phụ. Ví dụ, confidence threshold quá cao có thể tăng abstention ở một subgroup; strict filtering có thể chặn cả nội dung hợp lệ.

### 12.2. Defense in depth

Kết hợp nhiều lớp độc lập để một lớp thất bại không làm hệ thống mất toàn bộ kiểm soát. Ví dụ, một hệ thống hỗ trợ quyết định có thể dùng input validation, calibrated score, review bắt buộc, audit trail và appeal route. Không nên dựa vào disclaimer duy nhất nếu output vẫn được tự động chuyển thành hành động.

## 13. Đánh giá hiệu quả mitigation

Sau khi triển khai mitigation, chạy lại cùng harm scenarios và so sánh:

- Failure rate trước/sau.
- Severity của residual failures.
- Coverage và false rejection.
- Subgroup impact.
- Human review workload và override rates.
- Latency/cost nếu mitigation thêm bước xử lý.
- Tác dụng phụ và cách người dùng thích nghi.

### 13.1. Kiểm tra bypass

Nếu mitigation là filter hoặc policy gate, kiểm tra:

- Biến thể input và cách diễn đạt khác.
- Ngôn ngữ, modality và format khác.
- Multi-turn context.
- Request batching hoặc API path khác.
- Client cũ, cache và integration downstream.

Một filter chỉ hoạt động trên giao diện chính nhưng bị bỏ qua qua API phụ không phải mitigation hoàn chỉnh.

### 13.2. Đánh giá residual risk

Ghi rõ:

- Rủi ro nào đã giảm và bằng chứng.
- Rủi ro nào còn tồn tại.
- Nhóm nào vẫn chịu tác động.
- Mức độ không chắc chắn.
- Điều kiện giới hạn use case hoặc dừng rollout.
- Owner chấp nhận và ngày xem xét lại.

Nếu hậu quả có severity cao và không thể đảo ngược, thiếu dữ liệu để đánh giá không phải bằng chứng rủi ro thấp. Có thể cần trì hoãn, giới hạn hoặc không triển khai cho đến khi có đủ bằng chứng và kiểm soát.

## 14. Risk register và báo cáo

Một risk register tối thiểu:

| ID | Scenario | Affected parties | Severity | Likelihood | Exposure | Mitigation | Residual risk | Owner |
|---|---|---|---:|---:|---:|---|---|---|
| R-01 | Sai dự đoán ở input ngoài phân phối | Người được đánh giá | 4 | 3 | 3 | OOD check + review | 2 | Model owner |
| R-02 | Synthetic record tiết lộ đặc điểm hiếm | Người có dữ liệu trong nguồn | 5 | 2 | 2 | Privacy test + access control | 3 | Data owner |
| R-03 | Output sinh được dùng như thông tin đã xác minh | Người nhận nội dung | 3 | 3 | 4 | Provenance + source checks | 2 | Product owner |

Các điểm trong bảng là ví dụ minh họa, không phải kết quả đánh giá của một hệ thống thật.

### 14.1. Cấu trúc báo cáo

1. System description, intended use và excluded use.
2. Stakeholder map và affected groups.
3. Data/model/output flow.
4. Harm scenarios và threat/misuse model.
5. Evaluation methods, datasets và limitations.
6. Findings theo severity, likelihood, exposure và uncertainty.
7. Mitigations, owners và verification evidence.
8. Residual risks và decision rationale.
9. Monitoring plan, incident process và review date.

Không chỉ ghi các rủi ro đã xác nhận. Cần ghi cả các khu vực chưa có dữ liệu hoặc chưa kiểm tra, vì chúng là evidence gaps.

## 15. Giám sát sau triển khai và xử lý sự cố

Rủi ro thay đổi theo dữ liệu, người dùng, tích hợp và mục đích sử dụng. Monitoring nên bao gồm:

- Input distribution và OOD indicators.
- Error/quality metrics khi labels hoặc outcomes có sẵn.
- Calibration và confidence drift.
- Subgroup metrics trong phạm vi được phép.
- Abstention, override và appeal rates.
- Output validation failures và unsafe-output reports.
- Privacy/security incidents.
- Usage pattern bất thường và misuse signals.
- Feedback-loop indicators và synthetic data contamination.

### 15.1. Incident response

Một quy trình xử lý sự cố:

1. Tiếp nhận và phân loại báo cáo.
2. Bảo toàn logs/evidence theo chính sách privacy và retention.
3. Đánh giá mức độ, phạm vi ảnh hưởng và người cần được thông báo.
4. Giới hạn traffic, tắt tính năng hoặc rollback nếu cần.
5. Sửa nguyên nhân và chạy regression/red-team tests.
6. Thông báo, hỗ trợ khắc phục hoặc appeal cho bên bị ảnh hưởng khi phù hợp.
7. Ghi lại bài học, cập nhật risk register và review controls.

Không chờ đến khi có đủ bằng chứng tuyệt đối mới hành động với sự cố có hậu quả nghiêm trọng. Có thể áp dụng biện pháp containment tạm thời trong khi điều tra.

### 15.2. Stop conditions

Đặt trước điều kiện pause/rollback, ví dụ:

- Severity cao vượt ngưỡng đã định.
- Subgroup error tăng vượt tolerance.
- Privacy leakage được xác nhận.
- Unsafe output bypass mitigation.
- Input distribution lệch khỏi vùng đã kiểm thử.
- Human review queue quá tải hoặc override process không hoạt động.
- Monitoring mất tín hiệu quan trọng.

Ngưỡng cần được xác định theo tác vụ và stakeholder impact. Không dùng một ngưỡng chung cho mọi model.

## 16. Code minh họa: tạo risk record có cấu trúc

Đoạn Python dưới đây minh họa cách ghi nhận scenario và tính điểm sàng lọc. Nó không thay thế đánh giá chuyên gia; score chỉ hỗ trợ ưu tiên, còn uncertainty và residual risk phải được ghi riêng.

~~~python
from dataclasses import dataclass, asdict
from typing import List
import json


@dataclass
class HarmRecord:
    risk_id: str
    scenario: str
    affected_parties: List[str]
    harm_category: str
    severity: int
    likelihood: int
    exposure: int
    reversibility: int
    uncertainty: str
    mitigation: List[str]
    residual_risk_note: str
    owner: str

    def validate(self):
        for name in ("severity", "likelihood", "exposure", "reversibility"):
            value = getattr(self, name)
            if value < 1 or value > 5:
                raise ValueError(f"{name} phải nằm trong [1, 5]")
        if not self.risk_id or not self.scenario:
            raise ValueError("risk_id và scenario không được rỗng")
        if not self.affected_parties:
            raise ValueError("cần xác định ít nhất một affected party")

    def screening_score(self):
        self.validate()
        return self.severity * self.likelihood * self.exposure


record = HarmRecord(
    risk_id="R-01",
    scenario="Prediction sai khi input nằm ngoài phân phối kiểm thử",
    affected_parties=["Người được đánh giá", "Nhân viên review"],
    harm_category="accuracy_and_decision",
    severity=4,
    likelihood=3,
    exposure=2,
    reversibility=2,
    uncertainty="Thiếu mẫu đại diện cho một số điều kiện vận hành",
    mitigation=["OOD monitoring", "Human review", "Appeal route"],
    residual_risk_note="Cần theo dõi subgroup error sau rollout",
    owner="model-owner",
)

payload = asdict(record)
payload["screening_score"] = record.screening_score()
print(json.dumps(payload, ensure_ascii=False, indent=2))
~~~

Trong hệ thống thật, cần version risk taxonomy, quy tắc chấm điểm, người đánh giá, thời điểm, evidence links và trạng thái mitigation. Không lưu thông tin nhạy cảm vào risk register nếu không cần thiết; dùng ID tham chiếu và kiểm soát quyền truy cập.

## 17. Code minh họa: tổng hợp lỗi theo subgroup

Đoạn code sau tính false positive/negative rates theo nhóm từ labels và binary predictions. Nó giả định labels/predictions đã được xác minh và subgroup field được phép sử dụng cho audit. Không suy đoán subgroup từ dữ liệu không phù hợp.

~~~python
from collections import defaultdict


def subgroup_error_rates(records):
    counts = defaultdict(lambda: {
        "tp": 0, "fp": 0, "tn": 0, "fn": 0
    })

    for row in records:
        group = row["group"]
        y_true = int(row["label"])
        y_pred = int(row["prediction"])
        if y_true not in (0, 1) or y_pred not in (0, 1):
            raise ValueError("label và prediction phải là 0 hoặc 1")

        if y_true == 1 and y_pred == 1:
            counts[group]["tp"] += 1
        elif y_true == 0 and y_pred == 1:
            counts[group]["fp"] += 1
        elif y_true == 0 and y_pred == 0:
            counts[group]["tn"] += 1
        else:
            counts[group]["fn"] += 1

    report = {}
    for group, c in counts.items():
        negative = c["fp"] + c["tn"]
        positive = c["tp"] + c["fn"]
        report[group] = {
            "sample_count": sum(c.values()),
            "false_positive_rate": (
                c["fp"] / negative if negative else None
            ),
            "false_negative_rate": (
                c["fn"] / positive if positive else None
            ),
        }
    return report
~~~

Đây là thống kê mô tả, chưa có confidence intervals và chưa kiểm soát confounding. Khi subgroup nhỏ, rates dao động mạnh; cần báo sample counts, uncertainty intervals và xem xét chất lượng labels trước khi kết luận.

## 18. Bài tập tự kiểm tra

### Bài 1 — Từ prediction đến harm

Một model dự báo nguy cơ hỏng thiết bị. Dashboard hiển thị score; kỹ thuật viên dùng score để quyết định thiết bị nào được kiểm tra trước.

1. Xác định ít nhất ba stakeholder.
2. Nêu một false positive harm và một false negative harm.
3. Dữ liệu nào cần để ước lượng exposure và reversibility?

### Bài 2 — Severity và likelihood

Hai rủi ro có cùng screening score:

- Rủi ro A: severity 5, likelihood 1, exposure 2.
- Rủi ro B: severity 2, likelihood 5, exposure 1, reversibility thấp.

1. Tính screening score của mỗi rủi ro.
2. Vì sao không thể kết luận hai rủi ro có cùng mức chấp nhận?
3. Cần xem thêm uncertainty và reversibility thế nào?

### Bài 3 — Generated data privacy

Một generator tạo dữ liệu tổng hợp từ hồ sơ khách hàng để train model downstream.

1. Nêu ba đường rò rỉ thông tin có thể xảy ra.
2. Phân biệt fidelity với privacy.
3. Đề xuất test cho memorization và linkability.

### Bài 4 — Fairness

Model có accuracy 92% ở cả hai nhóm, nhưng false negative rate lần lượt là 4% và 18%.

1. Vì sao accuracy che giấu vấn đề?
2. Tác động nào có thể phát sinh tùy use case?
3. Cần báo thêm metric và sample information nào?

### Bài 5 — Feedback loop

Một recommender ưu tiên nội dung có engagement cao. Nội dung được hiển thị nhiều nhận thêm engagement và tiếp tục được ưu tiên.

1. Mô tả feedback loop.
2. Vì sao dữ liệu quan sát sau rollout không còn độc lập với policy?
3. Nêu hai biện pháp đánh giá hoặc giảm thiểu.

### Bài 6 — Red team

Một hệ thống sinh văn bản được dùng để soạn bản tóm tắt cho nhân viên ra quyết định.

1. Xây dựng ba harm scenarios khác nhau.
2. Với mỗi scenario, nêu expected safe behavior và failure condition.
3. Evidence nào cần lưu để tái lập?

### Bài 7 — Mitigation và residual risk

Một hệ thống thêm confidence threshold và human review cho dự đoán không chắc chắn.

1. Những metric nào cần đo sau mitigation?
2. Vì sao cần đo review workload và subgroup abstention?
3. Nêu một stop condition hợp lý.

### Bài 8 — Harm assessment

Thiết kế một assessment cho generator tạo dữ liệu ảnh tổng hợp để huấn luyện model nhận diện lỗi sản phẩm:

1. Xác định intended use, stakeholders và affected parties.
2. Nêu risks về privacy, fidelity, diversity, label correctness và downstream performance.
3. Đề xuất red-team tests và mitigation.
4. Lập các residual risks và monitoring signals.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** Stakeholders gồm kỹ thuật viên, người vận hành, chủ sở hữu thiết bị và người chịu ảnh hưởng khi thiết bị ngừng hoạt động. False positive gây kiểm tra không cần thiết; false negative bỏ sót thiết bị sắp hỏng. Exposure cần số thiết bị/request và tần suất; reversibility cần thời gian/chi phí sửa sai và hậu quả sau khi thiết bị hỏng.

**Bài 2.** A có score \(5\times1\times2=10\); B có score \(2\times5\times1=10\). Dù screening score bằng nhau, hai rủi ro có severity, likelihood, exposure và reversibility khác nhau. Severity rất cao hoặc hậu quả khó đảo ngược có thể yêu cầu kiểm soát mạnh dù likelihood thấp.

**Bài 3.** Generator có thể tái tạo record hiếm, giữ identifier/metadata, hoặc tạo output liên kết được với người thật qua thuộc tính tổ hợp. Fidelity đo độ giống dữ liệu domain; privacy đo khả năng tiết lộ/nhận diện. Test exact/near duplicate, membership inference và linkage theo threat model.

**Bài 4.** Accuracy tổng thể không cho thấy phân bố false negatives. Nhóm có FNR 18% có thể bị bỏ sót nhiều hơn ở quyết định quan trọng. Báo confusion matrix, sample count, confidence intervals, calibration và hậu quả của false negatives theo nhóm.

**Bài 5.** Exposure làm tăng engagement quan sát được; engagement được dùng làm target; model tiếp tục tăng exposure. Data sau rollout phụ thuộc policy. Có thể dùng holdout/randomized exposure phù hợp, logging exposure, counterfactual evaluation và diversity constraints.

**Bài 6.** Ví dụ: hallucinate facts, omit uncertainty/context, disclose sensitive information. Expected behavior là nêu nguồn/uncertainty, bảo toàn thông tin quan trọng và từ chối nội dung không được phép; failure condition là claim không có căn cứ được trình bày như sự thật hoặc thông tin nhạy cảm bị tiết lộ. Lưu model/prompt version, input fixture, output, reviewer decision và timestamp.

**Bài 7.** Đo coverage, error among accepted cases, abstention rate, subgroup rates, reviewer latency/accuracy, override rate và queue size. Review workload có thể quá tải; subgroup abstention cao có thể tạo chậm trễ bất bình đẳng. Stop condition có thể là privacy leak đã xác nhận, error vượt ngưỡng severity cao hoặc review queue mất khả năng xử lý.

**Bài 8.** Intended use là tăng coverage cho model nhận diện lỗi; stakeholders gồm người tạo dữ liệu, người vận hành và bên có sản phẩm/ảnh nguồn. Test memorization/linkability, physical plausibility, diversity, label correctness, duplicate contamination và downstream subgroup performance. Mitigation gồm provenance, privacy filters, human validation, quality gates và audit. Theo dõi duplicate rate, label error, subgroup metrics, drift và incident reports.

</details>

## 19. Checklist trước khi chấp nhận rủi ro triển khai

- [ ] Intended use, excluded use và foreseeable misuse được mô tả.
- [ ] Stakeholders và affected parties, kể cả bên thứ ba, được xác định.
- [ ] Prediction/output flow đến quyết định hoặc hành động đã được vẽ rõ.
- [ ] Harm scenarios có trigger, actor, affected party và hậu quả cụ thể.
- [ ] Severity, likelihood, exposure, reversibility và uncertainty được ghi riêng.
- [ ] Có đánh giá subgroup và giới hạn dữ liệu được nêu rõ.
- [ ] Prediction errors, calibration, OOD và abstention được kiểm tra.
- [ ] Generated data được đánh giá về factuality, privacy, fidelity, diversity và downstream impact.
- [ ] Red-team tests bao phủ misuse, rare cases và integration paths.
- [ ] Mitigations gắn với failure modes và có bằng chứng xác minh.
- [ ] Residual risks, owners và điều kiện stop/rollback được ghi.
- [ ] Human review có năng lực, thời gian và quyền override thực tế.
- [ ] Monitoring và incident response có người phụ trách.
- [ ] Feedback loops và tác động dài hạn được xem xét.
- [ ] Risk register có ngày cập nhật và lịch review tiếp theo.

**Kết luận:** Phân tích tác hại phải nối output với người chịu ảnh hưởng và hậu quả thực tế. Dự đoán sai, nội dung sinh sai, privacy leakage, bias, misuse và feedback loops cần được đánh giá trong bối cảnh cụ thể, theo severity, likelihood, exposure, reversibility và uncertainty. Mitigation chỉ đáng tin khi được kiểm thử, có owner và được giám sát sau triển khai. Khi thiếu bằng chứng về rủi ro nghiêm trọng, cần giới hạn phạm vi hoặc trì hoãn triển khai thay vì mặc định hệ thống an toàn.
