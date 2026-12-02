# Sử dụng 5 Whys hoặc sơ đồ nguyên nhân với nhận thức về giới hạn

## Mục tiêu học tập

Sau khi hoàn thành bài học, người học có thể:

1. Giải thích mục đích của 5 Whys và sơ đồ nguyên nhân trong phân tích sau sự cố; nhận biết chúng là công cụ tổ chức suy luận, không phải bằng chứng tự thân về nguyên nhân gốc.
2. Xây dựng problem statement chính xác, có phạm vi, thời gian, tác động và bằng chứng quan sát được trước khi đặt câu hỏi “Tại sao?”.
3. Thực hiện 5 Whys theo hướng hệ thống, dựa trên evidence, tránh quy lỗi cho cá nhân hoặc dừng ở triệu chứng gần nhất.
4. Nhận biết giới hạn của chuỗi nguyên nhân tuyến tính: nhiều nhánh, nguyên nhân tương tác, feedback loop, điều kiện tiềm ẩn và các yếu tố làm tăng xác suất/tác động.
5. Chọn sơ đồ phù hợp với câu hỏi phân tích: causal graph, fishbone, fault tree, event timeline, barrier analysis hoặc sequence diagram.
6. Phân biệt trình tự thời gian, tương quan và quan hệ nhân quả; kiểm tra từng mũi tên trong sơ đồ bằng bằng chứng.
7. Dùng nhiều nguồn để kiểm chứng giả thuyết: telemetry, logs, traces, change records, runbooks, customer reports, interviews và dữ liệu nghiệp vụ.
8. Ghi rõ facts, hypotheses, assumptions, unknowns, confidence và giới hạn quan sát; cập nhật kết luận khi có evidence mới.
9. Kết hợp 5 Whys với sơ đồ nguyên nhân để phân tích vấn đề phức tạp mà không ép buộc một “root cause” duy nhất.
10. Chuyển các causal factors đã kiểm chứng thành remediation có owner, deadline, acceptance criteria và cách xác minh hiệu quả.
11. Tổ chức buổi phân tích không đổ lỗi, bảo đảm người tham gia có thể mô tả bối cảnh, áp lực và thông tin họ có tại thời điểm quyết định.
12. Viết kết luận postmortem trung thực, phân biệt nguyên nhân đã xác nhận với điều chưa thể kết luận và tránh tạo cảm giác chắc chắn giả.

Bài thuộc chương **Phân tích sau sự cố** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu và xác nhận khôi phục; đồng thời phát triển truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài này tập trung vào **sử dụng 5 Whys hoặc sơ đồ nguyên nhân với nhận thức về giới hạn** để hiểu các điều kiện và cơ chế góp phần tạo ra incident, từ đó cải thiện hệ thống.

> **Nguyên tắc:** Một sơ đồ đẹp hoặc chuỗi năm câu hỏi không tự chứng minh quan hệ nhân quả. Mỗi kết luận cần bằng chứng, phạm vi và mức độ chắc chắn. Khi có nhiều yếu tố tương tác, hãy thể hiện nhiều nhánh; khi chưa biết, ghi rõ chưa biết. Mục tiêu là học và cải thiện điều kiện vận hành, không tìm một người để quy trách nhiệm.

Incident ID, dịch vụ, mốc giờ, metric, tên vai trò và ví dụ trong bài là **giả định phục vụ đào tạo**. Không xem đây là dữ kiện của một incident thật hoặc ngưỡng vận hành mặc định. Phân tích thực tế phải tuân theo chính sách lưu evidence, quyền truy cập, bảo mật, quyền riêng tư và quy trình postmortem của tổ chức.

---

## 1. Phân tích nguyên nhân sau sự cố nhằm trả lời điều gì?

Một incident có thể đã được giảm thiểu và dịch vụ đã phục hồi, nhưng tổ chức vẫn cần hiểu vì sao hệ thống rơi vào trạng thái đó, vì sao tác động xảy ra, vì sao phát hiện/response mất thời gian và những điều kiện nào cần thay đổi.

Phân tích sau sự cố giúp trả lời:
- Sự kiện nào đã xảy ra và trong phạm vi nào?
- Người dùng hoặc nghiệp vụ bị ảnh hưởng ra sao?
- Những điều kiện nào tạo ra hoặc làm tăng khả năng xảy ra sự cố?
- Vì sao các kiểm soát không ngăn chặn, phát hiện hoặc giới hạn tác động?
- Vì sao response/mitigation có hiệu quả hoặc không hiệu quả?
- Điều gì đã giúp nhóm phát hiện và phục hồi?
- Bằng chứng nào hỗ trợ từng kết luận?
- Điều gì vẫn chưa biết?
- Cần thay đổi hệ thống, quy trình hoặc khả năng vận hành nào?

### 1.1. Không phải mọi incident đều có một nguyên nhân duy nhất

Một lỗi production thường là kết quả của nhiều điều kiện cùng xuất hiện:
- Một thay đổi làm tăng latency.
- Retry policy khuếch đại tải.
- Connection pool có giới hạn không phù hợp.
- Alert không phát hiện đúng user journey.
- Runbook thiếu hướng dẫn khi dependency suy giảm.
- Quyền sở hữu giữa các team không rõ.
- Traffic pattern tại thời điểm đó khác với kiểm thử.

Nếu chỉ chọn một yếu tố, báo cáo có thể bỏ sót cơ chế khiến incident trở nên nghiêm trọng.

### 1.2. Phân tích không phải bài tập tìm lỗi cá nhân

Câu hỏi hữu ích:
- Hệ thống và quy trình đã tạo ra những lựa chọn nào?
- Người trực có thông tin gì ở thời điểm đó?
- Tooling đã hiển thị điều gì?
- Runbook có hướng dẫn gì?
- Vì sao kiểm soát không phát hiện sớm hơn?
- Điều kiện nào khiến một quyết định hợp lý lúc đó dẫn tới kết quả xấu?

Câu hỏi ít hữu ích:
- Ai làm sai?
- Ai quên kiểm tra?
- Vì sao người đó không biết?
- Ai phải chịu trách nhiệm?

Trách nhiệm vận hành vẫn cần rõ ràng; phân tích không đổ lỗi không có nghĩa bỏ qua ownership hoặc tiêu chuẩn công việc. Nó giúp tìm cách làm cho hệ thống an toàn hơn ngay cả khi con người mắc lỗi hoặc gặp tình huống bất ngờ.

### 1.3. Kết luận phải gắn với hành động cải tiến

Một phân tích chỉ có giá trị khi giúp tổ chức thay đổi:
- Thiết kế và guardrails.
- Monitoring và alerting.
- Capacity và resilience.
- Runbook và quyền quyết định.
- Handoff và incident coordination.
- Data validation và recovery.
- Training, exercise và operational readiness.

Không nên kết thúc bằng một câu “nguyên nhân là con người không cẩn thận” hoặc “cần chú ý hơn”.

## 2. Các khái niệm cần phân biệt trước khi dùng công cụ

### 2.1. Symptom, trigger, mechanism và causal factor

| Khái niệm | Ý nghĩa | Ví dụ giả định |
| --- | --- | --- |
| **Symptom** | Dấu hiệu quan sát được | Checkout request timeout. |
| **Trigger** | Sự kiện gần thời điểm incident bắt đầu | Một dependency bắt đầu phản hồi chậm. |
| **Mechanism** | Cơ chế kỹ thuật nối điều kiện với symptom | Connection pool bị giữ lâu và cạn slot. |
| **Contributing factor** | Điều kiện làm incident dễ xảy ra, lan rộng hoặc kéo dài | Retry không có backoff phù hợp. |
| **Latent condition** | Điều kiện tiềm ẩn tồn tại trước incident | Capacity model không phản ánh traffic burst. |
| **Control gap** | Kiểm soát thiếu hoặc không hiệu quả | Không có alert theo end-to-end checkout success. |
| **Impact amplifier** | Yếu tố làm tăng mức độ tác động | Nhiều tenant dùng chung pool. |
| **Recovery factor** | Điều kiện giúp giảm tác động/phục hồi | Có thể chuyển traffic có kiểm soát. |

Không phải mọi contributing factor đều là root cause. Một incident có thể có nhiều causal factors và nhiều control gaps.

### 2.2. Root cause không phải lúc nào cũng là một điểm cuối

Thuật ngữ “root cause” dễ khiến người phân tích tin rằng phải tìm được một nguyên nhân sâu nhất và duy nhất. Trong hệ thống phức tạp, kết quả thường là một tập hợp các điều kiện có quan hệ với nhau.

Có thể dùng các thuật ngữ chính xác hơn:
- Causal factors.
- Contributing conditions.
- Triggering event.
- Failed or missing controls.
- Systemic conditions.
- Unresolved hypotheses.

Nếu tổ chức vẫn yêu cầu trường “root cause”, hãy ghi rõ đó là cơ chế chính đã được xác nhận trong phạm vi phân tích, không tuyên bố rằng mọi yếu tố khác không quan trọng.

### 2.3. Necessary cause và sufficient cause

- **Necessary cause:** điều kiện cần có để một kết quả cụ thể xảy ra trong mô hình đang xét.
- **Sufficient cause:** một tập hợp điều kiện đủ để tạo ra kết quả trong mô hình.
- **Contributing cause:** yếu tố góp phần, nhưng một mình nó không đủ giải thích kết quả.

Trong thực tế vận hành, chứng minh necessary/sufficient cause có thể khó. Không gán nhãn mạnh nếu evidence chỉ cho thấy correlation hoặc contribution.

### 2.4. Fact, inference, hypothesis và assumption

| Loại | Cách hiểu | Ví dụ |
| --- | --- | --- |
| **Fact** | Quan sát có nguồn và có thể kiểm tra | Dashboard/log ghi nhận p95 latency tăng trong khoảng thời gian xác định. |
| **Inference** | Diễn giải dựa trên facts | Latency tăng có thể làm request giữ connection lâu hơn. |
| **Hypothesis** | Giải thích cần kiểm tra thêm | Retry storm có thể đã làm pool cạn nhanh hơn. |
| **Assumption** | Điều tạm giả định để tiếp tục phân tích | Mọi instance dùng cùng retry configuration. |
| **Unknown** | Chưa có đủ evidence | Chưa xác định chính xác số transaction bị ảnh hưởng. |

Gắn loại cho các claim quan trọng để tránh hypothesis dần biến thành “fact” khi được lặp lại nhiều lần.

## 3. 5 Whys là gì và dùng khi nào?

5 Whys là kỹ thuật đặt câu hỏi “Tại sao điều này xảy ra?” nhiều lần để đi từ symptom tới các điều kiện và cơ chế góp phần. Mỗi câu trả lời trở thành điểm bắt đầu cho câu hỏi tiếp theo.

Nó hữu ích khi:
- Phạm vi vấn đề tương đối rõ.
- Có một chuỗi cơ chế cần khám phá.
- Người phân tích có thể truy bằng chứng cho từng câu trả lời.
- Mục tiêu là tìm điều kiện hệ thống có thể cải thiện.
- Cần tạo một cấu trúc dễ thảo luận trong buổi postmortem.

### 3.1. Con số năm không phải quy tắc cứng

Có thể cần ba câu hỏi hoặc tám câu hỏi. Dừng khi:
- Đã xác định được một điều kiện hệ thống có thể hành động và có bằng chứng.
- Câu hỏi tiếp theo chỉ tạo suy đoán.
- Nhánh phân tích cần tách ra.
- Cần một phương pháp khác để kiểm chứng.
- Phạm vi đã vượt khỏi incident và cần một investigation riêng.

Không tiếp tục hỏi đủ năm lần chỉ để điền mẫu.

### 3.2. 5 Whys không phải kỹ thuật chứng minh root cause

Chuỗi câu hỏi có thể tạo ra một câu chuyện hợp lý nhưng sai. Mỗi câu trả lời cần được kiểm chứng bằng evidence. Nếu không, 5 Whys chỉ là cách sắp xếp ý kiến.

### 3.3. Khi nào 5 Whys không đủ?

Không nên chỉ dùng một chuỗi tuyến tính khi:
- Có nhiều thành phần hoặc dependency tương tác.
- Nhiều điều kiện độc lập cùng góp phần.
- Có feedback loop như retry làm tăng tải, tải tăng lại làm timeout.
- Incident có nhiều phase và nhiều failure mode.
- Có nhiều nhóm/tenant/region bị ảnh hưởng khác nhau.
- Cần phân tích barrier/control failures.
- Evidence chưa đủ để xác định một causal path.

Trong các trường hợp đó, kết hợp 5 Whys với causal graph, fault tree, timeline hoặc barrier analysis.

## 4. Chuẩn bị problem statement trước khi hỏi “Tại sao?”

Một problem statement mơ hồ sẽ dẫn tới câu trả lời mơ hồ. Hãy mô tả hiện tượng và impact bằng ngôn ngữ quan sát được.

### 4.1. Thành phần của problem statement

- **What:** hành vi hoặc symptom nào xảy ra?
- **Where:** service/component/region/tenant nào?
- **When:** khoảng thời gian nào?
- **Who/what was affected:** user journey, request, transaction hoặc partner nào?
- **Magnitude:** mức độ/khối lượng đã xác minh.
- **Evidence:** nguồn quan sát.
- **Boundary:** điều gì chưa nằm trong scope hoặc chưa rõ?

### 4.2. Ví dụ problem statement yếu

“Checkout bị lỗi vì database quá tải.”

Câu này đã trộn symptom, giả thuyết nguyên nhân và kết luận. Nó không cho biết scope, thời gian hoặc evidence.

### 4.3. Ví dụ problem statement tốt hơn

“Trong khoảng 09:10–09:42 UTC, một phần Checkout Mobile tại APAC có tỷ lệ timeout tăng rõ rệt. Gateway logs và synthetic tests ghi nhận request thất bại ở bước xác nhận; một số transaction có trạng thái cuối chưa xác định. Web Checkout không nằm trong cùng phạm vi lỗi theo các kiểm tra hiện có.”

Đây là mô tả quan sát được. Nguyên nhân vẫn là câu hỏi cần phân tích.

### 4.4. Không nhồi kết luận vào problem statement

Tránh:
- “Deployment sai gây outage.”
- “Kỹ sư cấu hình nhầm.”
- “Vendor làm hỏng hệ thống.”
- “Database là root cause.”

Dùng sự kiện quan sát được, sau đó kiểm tra causal relationship.

## 5. Quy trình thực hiện 5 Whys dựa trên evidence

### 5.1. Bước 1: Chốt phạm vi và câu hỏi phân tích

Một incident có thể cần nhiều chuỗi 5 Whys:
- Vì sao user journey timeout?
- Vì sao detection chậm?
- Vì sao mitigation đầu tiên không hiệu quả?
- Vì sao transaction state không được xác định nhanh?
- Vì sao customer communication sai scope?

Không ép tất cả câu hỏi vào một chuỗi. Mỗi chuỗi nên có một outcome rõ.

### 5.2. Bước 2: Thu thập evidence trước khi đặt câu hỏi

Nguồn có thể gồm:
- Metrics và dashboards.
- Logs và traces.
- Synthetic/user journey tests.
- Deployment/config/change records.
- Alert/paging history.
- Queue, database và dependency telemetry.
- Transaction/audit records theo quyền.
- Runbook và service documentation.
- Incident channel/decision log.
- Support tickets và customer reports.
- Phỏng vấn người tham gia.

Ghi source, timestamp, timezone, scope và hạn chế của mỗi nguồn.

### 5.3. Bước 3: Đặt câu hỏi trung lập

Hỏi “Điều kiện nào khiến request timeout?” thay vì “Ai đã làm request timeout?”. Câu hỏi nên hướng tới cơ chế, thiết kế, thông tin và kiểm soát.

### 5.4. Bước 4: Ghi câu trả lời và bằng chứng

Mỗi dòng nên có:
- Câu hỏi “Why”.
- Câu trả lời hiện tại.
- Evidence hỗ trợ.
- Evidence phản bác hoặc còn thiếu.
- Confidence.
- Owner kiểm chứng.
- Câu hỏi tiếp theo hoặc nhánh cần mở.

### 5.5. Bước 5: Mở nhánh khi có nhiều nguyên nhân

Nếu câu trả lời là “pool cạn vì request giữ connection lâu và retry tăng”, hãy tách:
- Vì sao request giữ connection lâu?
- Vì sao retry tăng?
- Vì sao pool không có guardrail hoặc alert phù hợp?

Không chọn một nhánh chỉ vì nó dễ sửa.

### 5.6. Bước 6: Kiểm tra điểm dừng

Một chuỗi có thể dừng khi đã tìm được điều kiện hệ thống có thể cải thiện và có evidence đủ mạnh. Nếu câu trả lời tiếp theo là “vì ai đó không cẩn thận”, hãy hỏi hệ thống đã cho phép điều gì, thông tin/guardrail nào thiếu và tại sao.

### 5.7. Bước 7: Kiểm tra causal claim và action

Với từng câu trả lời, hỏi:
- Evidence nào chứng minh mối quan hệ?
- Có giải thích thay thế nào?
- Nếu điều kiện này không tồn tại, outcome có khác không?
- Có thể kiểm tra trong test/staging hoặc qua dữ liệu lịch sử?
- Action nào có thể giảm likelihood/impact?
- Làm sao biết action hiệu quả?

## 6. Mẫu bảng 5 Whys có kiểm chứng

| Level | Câu hỏi | Câu trả lời hiện tại | Evidence | Confidence | Next step |
| --- | --- | --- | --- | --- | --- |
| Why 1 | Vì sao user journey timeout? | Request vượt timeout ở bước xác nhận. | Trace và synthetic result. | Confirmed | Kiểm tra dependency span. |
| Why 2 | Vì sao bước xác nhận chậm? | Downstream response time tăng. | Dependency metrics. | Supported | Kiểm tra pool behavior. |
| Why 3 | Vì sao pool bị giữ lâu? | Connection được giữ trong khi downstream chậm. | Trace/pool telemetry. | Supported | Kiểm tra concurrency/retry. |
| Why 4 | Vì sao tải giữ connection tăng? | Retry và request concurrency tăng cùng thời điểm. | Gateway logs/config. | Under investigation | Phân tích retry semantics. |
| Why 5 | Vì sao hệ thống không giới hạn tác động? | Guardrail và alert theo pool saturation chưa đủ. | Config/runbook/alert review. | Confirmed gap | Thiết kế control và test. |

Đây là ví dụ cấu trúc. Không coi câu trả lời là kết luận nếu chưa có evidence. Confidence phải có định nghĩa nhất quán trong tổ chức.

### 6.1. Khi câu trả lời có nhiều nhánh

Không ghi một câu ghép dài. Tạo nhiều nhánh, ví dụ:
- Request giữ connection lâu do downstream latency.
- Retry tăng do client timeout behavior.
- Pool headroom thấp do capacity configuration.
- Alert không phát hiện sớm do thiếu signal theo user journey.

Mỗi nhánh có evidence và action riêng.

### 6.2. Khi không biết câu trả lời

Ghi “Unknown — cần kiểm tra…” cùng owner và phương pháp. Không điền bằng một suy đoán chỉ để chuỗi đủ năm dòng.

## 7. Giới hạn của 5 Whys

5 Whys có giá trị khi dùng đúng, nhưng có nhiều giới hạn cần nhận thức.

### 7.1. Giả định một chuỗi tuyến tính

Một symptom thường có nhiều causal path. Một chuỗi duy nhất có thể bỏ qua:
- Các yếu tố đồng thời.
- Điều kiện làm tăng impact.
- Failure của nhiều lớp kiểm soát.
- Tác động qua lại giữa component.
- Khác biệt giữa segment.

**Cách giảm rủi ro:** Mở nhánh khi có nhiều câu trả lời hợp lý; dùng causal graph hoặc fault tree cho hệ thống phức tạp.

### 7.2. Phụ thuộc vào cách đặt câu hỏi

Người điều phối có thể vô tình dẫn dắt nhóm tới một giả thuyết:
- “Vì sao team không kiểm tra capacity?”
- “Vì sao kỹ sư triển khai sai?”
- “Vì sao vendor không phản hồi?”

Câu hỏi đã giả định lỗi thuộc về một người/nhóm.

**Cách giảm rủi ro:** Dùng câu hỏi trung lập: “Thông tin capacity nào có sẵn trước thay đổi?”, “Kiểm soát nào được thiết kế để phát hiện điều kiện này?”, “Điều gì khiến quyết định đó hợp lý tại thời điểm thực hiện?”

### 7.3. Hindsight bias

Sau khi biết kết quả, các dấu hiệu trước incident có vẻ rõ ràng hơn thực tế. Người phân tích dễ nghĩ rằng người trực “đáng lẽ phải biết”.

**Cách giảm rủi ro:** Dựng lại bối cảnh tại thời điểm quyết định: dashboard, alert, runbook, thông tin và workload mà người trực thực sự nhìn thấy.

### 7.4. Dừng ở human error

Chuỗi có thể kết thúc ở “người vận hành nhập sai”. Điều này không giải thích vì sao hệ thống cho phép sai sót gây tác động lớn.

**Cách giảm rủi ro:** Hỏi về validation, review, blast radius, permission, automation, feedback và khả năng undo.

### 7.5. Ép câu trả lời thành một nguyên nhân

Người điều phối có thể chọn nhánh phù hợp với ý kiến ban đầu và bỏ qua evidence trái chiều.

**Cách giảm rủi ro:** Ghi competing hypotheses, evidence phản bác và các nhánh chưa được kiểm tra.

### 7.6. Tạo cảm giác chắc chắn giả

Một câu trả lời nghe hợp lý không nhất thiết là causal. Năm lần hỏi không biến correlation thành causation.

**Cách giảm rủi ro:** Gắn confidence, source, limitation và test cần thực hiện.

### 7.7. Không thể hiện feedback loop hoặc tương tác

Retry làm tải tăng; tải tăng gây timeout; timeout lại kích hoạt retry. Một chuỗi thẳng không thể mô tả đầy đủ vòng lặp.

**Cách giảm rủi ro:** Dùng causal loop/graph, timeline và dependency model.

### 7.8. Không phù hợp để phân tích mọi loại vấn đề

Với incident liên quan nhiều team, nhiều region, security, data correctness hoặc failure modes đồng thời, 5 Whys chỉ là một phần của phương pháp. Kết hợp thêm fault tree, barrier analysis, timeline, causal graph hoặc specialist investigation.

### 7.9. Kết luận không nhất thiết là một “root cause” có thể loại bỏ

Một số yếu tố là điều kiện bình thường của hệ thống phân tán: network latency, dependency outage, partial failure. Mục tiêu không phải loại bỏ mọi failure, mà tăng khả năng chịu lỗi, phát hiện, cô lập và phục hồi.

## 8. Sơ đồ nguyên nhân: dùng để nhìn thấy nhiều yếu tố và quan hệ

Sơ đồ nguyên nhân giúp biểu diễn các sự kiện, điều kiện và quan hệ giữa chúng. Nó hữu ích khi chuỗi 5 Whys không đủ hoặc khi nhóm cần một bức tranh tổng thể.

### 8.1. Sơ đồ không phải bằng chứng

Mũi tên trong sơ đồ là một claim về quan hệ. Nó cần evidence giống như một câu trong postmortem. Không vẽ mũi tên chỉ vì hai sự kiện xảy ra gần nhau.

### 8.2. Các loại sơ đồ thường dùng

| Loại sơ đồ | Dùng để | Giới hạn |
| --- | --- | --- |
| **Causal graph** | Biểu diễn nodes và quan hệ nhân quả, nhiều nhánh | Dễ biến giả thuyết thành sự thật nếu không gắn evidence. |
| **Fishbone/Ishikawa** | Brainstorm nhóm yếu tố theo category | Chủ yếu tổ chức ý tưởng, không tự chứng minh causal links. |
| **Fault tree** | Phân tích cách một top event có thể xảy ra từ các lỗi kết hợp | Cần định nghĩa logic AND/OR và scope rõ. |
| **Event timeline** | Sắp xếp sự kiện theo thời gian | Trình tự không chứng minh nhân quả. |
| **Barrier analysis** | Xem các lớp phòng ngừa/phát hiện/giảm thiểu thất bại ra sao | Cần xác định barrier và mục đích của từng control. |
| **Sequence diagram** | Mô tả tương tác giữa services/actors theo thời gian | Cho thấy luồng tương tác, không tự kết luận nguyên nhân. |
| **Causal loop diagram** | Mô tả feedback loop khuếch đại hoặc cân bằng | Quan hệ và độ trễ cần được kiểm chứng. |

### 8.3. Chọn sơ đồ theo câu hỏi

- Muốn brainstorm các nhóm yếu tố? Fishbone.
- Muốn hiểu nhiều nhánh nhân quả? Causal graph.
- Muốn biết tổ hợp failure nào dẫn tới top event? Fault tree.
- Muốn dựng lại diễn biến? Timeline.
- Muốn biết vì sao kiểm soát không ngăn/chặn/phát hiện? Barrier analysis.
- Muốn xem tương tác request giữa services? Sequence diagram.
- Muốn hiểu feedback loop? Causal loop diagram.

Không cần dùng tất cả sơ đồ trong một postmortem. Chọn công cụ giúp trả lời câu hỏi quan trọng.

## 9. Fishbone: phân nhóm ý tưởng mà không kết luận vội

Fishbone/Ishikawa thường đặt problem statement ở “đầu cá”, các nhánh lớn là nhóm yếu tố có thể góp phần.

### 9.1. Các category tham khảo

- People/roles: kỹ năng, workload, handoff, staffing, access.
- Process: approval, change process, incident response, review.
- Technology: code, config, architecture, dependency.
- Data: quality, consistency, migration, transaction state.
- Observability: metrics, logs, traces, alert coverage.
- Environment: traffic, region, network, vendor, external events.

Các category là gợi ý để brainstorming, không phải danh sách đầy đủ và không có nghĩa mọi incident đều có “people cause”.

### 9.2. Cách sử dụng

1. Viết problem statement ở đầu sơ đồ.
2. Mời các nhóm đề xuất yếu tố có thể góp phần.
3. Gắn nhãn fact/hypothesis/unknown cho từng nhánh.
4. Gắn source hoặc câu hỏi evidence.
5. Loại các yếu tố không có quan hệ hoặc không nằm trong scope.
6. Chuyển các nhánh quan trọng thành causal claims cần kiểm chứng.

### 9.3. Giới hạn

Fishbone dễ trở thành danh sách mọi thứ có thể sai. Nó không thể hiện rõ thứ tự, cơ chế hoặc độ mạnh của quan hệ. Sau brainstorm, cần chọn nhánh quan trọng và kiểm tra bằng evidence.

## 10. Causal graph: biểu diễn nhiều nhánh và quan hệ

Causal graph biểu diễn các yếu tố bằng nodes và quan hệ bằng arrows. Một node có thể là event, condition, mechanism, control gap hoặc impact.

### 10.1. Quy tắc vẽ

- Một node mô tả một điều kiện/sự kiện cụ thể.
- Mũi tên thể hiện claim nhân quả, không chỉ trình tự.
- Gắn evidence/source cho node và edge.
- Phân biệt confirmed với hypothesized.
- Ghi điều kiện trung gian nếu cần.
- Cho phép nhiều node cùng dẫn tới một outcome.
- Cho phép một node ảnh hưởng nhiều outcome.
- Không gộp nhiều causal claims vào một node dài.

### 10.2. Ví dụ causal graph

Tình huống giả định: Checkout timeout khi dependency chậm, retry tăng và connection pool bị cạn.

```mermaid
flowchart TD
    A["Dependency latency increases"] --> B["Requests hold connections longer"]
    B --> C["Connection pool headroom decreases"]
    D["Client retry rate increases"] --> E["Concurrent request volume increases"]
    E --> C
    C --> F["Checkout requests time out"]
    F --> G["User journey completion falls"]
    H["No alert on end-to-end success"] --> I["Detection is delayed"]
    I --> J["Impact window becomes longer"]
    G --> J
```

Sơ đồ là mô hình giả định để học cách phân nhánh. Trong incident thật, từng edge cần evidence. Ví dụ cần chứng minh latency làm connection giữ lâu hơn, retry làm concurrency tăng và việc thiếu alert thực sự kéo dài thời gian phát hiện.

### 10.3. Phân biệt causal graph và timeline

Timeline có thể cho thấy:
1. Release triển khai.
2. Dependency latency tăng.
3. Timeout tăng.

Thứ tự này chưa chứng minh release gây dependency latency. Causal graph cần evidence về cơ chế, change diff, traces hoặc test tái hiện.

### 10.4. Ghi edge confidence

Có thể dùng:
- Confirmed by direct evidence.
- Strongly supported by multiple sources.
- Plausible but not yet verified.
- Disproved.
- Unknown.

Đừng dùng màu sắc hoặc đường liền/nét đứt mà không có legend.

## 11. Fault tree: phân tích các tổ hợp dẫn tới top event

Fault tree bắt đầu bằng một top event, sau đó phân rã điều kiện cần để top event xảy ra.

### 11.1. Logic AND và OR

- **OR gate:** chỉ cần một nhánh con xảy ra để điều kiện cha xảy ra.
- **AND gate:** cần tất cả các nhánh con cùng xảy ra.

Cần xác định semantics rõ. Một sơ đồ dùng AND/OR sai có thể tạo ra kết luận sai về điều kiện đủ.

### 11.2. Ví dụ đơn giản

Top event: Checkout không thể hoàn tất.

Có thể mô hình hóa giả định:
- Gateway không thể xử lý request **OR** downstream không phản hồi trong timeout.
- Downstream không phản hồi có thể do dependency unavailable **OR** connection pool exhausted.
- Pool exhausted có thể cần đồng thời request giữ connection lâu **AND** concurrency vượt headroom.

```mermaid
flowchart TD
    T["Top event: Checkout cannot complete"]
    T --> O1["OR: gateway path fails"]
    T --> O2["OR: downstream response unavailable"]
    O2 --> A1["AND: connections held for long"]
    O2 --> A2["AND: concurrency exceeds available pool"]
    O2 --> O3["OR: dependency unavailable"]
```

Sơ đồ chỉ minh họa logic. Fault tree đầy đủ cần định nghĩa event, gate, dependency và assumption. Không dùng sơ đồ đơn giản này để ra quyết định kỹ thuật thật.

### 11.3. Giới hạn của fault tree

- Cần giả định logic rõ.
- Có thể khó mô tả feedback/time-dependent behavior.
- Các event có thể không độc lập.
- Dữ liệu xác suất có thể thiếu.
- Một mô hình tĩnh có thể bỏ qua hành vi vận hành thay đổi theo thời gian.

Dùng nó để làm rõ các tổ hợp failure, không tạo con số xác suất giả nếu không có dữ liệu.

## 12. Timeline và sequence diagram: biết điều gì xảy ra, nhưng chưa đủ để kết luận vì sao

### 12.1. Timeline

Timeline sắp xếp:
- Change/deployment.
- Alert.
- Customer report.
- Mitigation.
- Recovery.
- Handoff.

Nó giúp phát hiện khoảng trống, độ trễ và điểm cần điều tra.

### 12.2. Sequence diagram

Sequence diagram mô tả request/response giữa client, gateway, service, database, queue hoặc partner. Nó giúp thấy timeout, retry, dependency và nơi trạng thái không rõ.

### 12.3. Giới hạn chung

Timeline và sequence diagram chủ yếu mô tả trình tự. Chúng không tự chứng minh một event gây ra event tiếp theo. Cần bổ sung:
- Trace/span evidence.
- Config/change history.
- Failure reproduction.
- Control behavior.
- Counterfactual reasoning.
- Evidence từ nhiều nguồn độc lập.

## 13. Barrier analysis: kiểm tra các lớp kiểm soát

Barrier analysis hỏi các lớp kiểm soát được thiết kế để ngăn, phát hiện, cô lập hoặc phục hồi đã hoạt động ra sao.

### 13.1. Các lớp barrier

| Loại barrier | Mục đích | Ví dụ |
| --- | --- | --- |
| Prevention | Ngăn lỗi xảy ra hoặc đi vào production | Validation, staged rollout, schema compatibility check. |
| Detection | Nhận biết điều kiện bất thường | Alert theo end-to-end success, saturation signal. |
| Containment | Giới hạn blast radius | Rate limit, circuit breaker, isolation. |
| Mitigation | Giảm tác động | Traffic shift, feature degradation. |
| Recovery | Khôi phục service/data | Failover, restore, reconciliation. |
| Learning | Giảm khả năng tái diễn | Postmortem actions, exercises, runbook changes. |

### 13.2. Câu hỏi barrier

- Barrier được thiết kế để làm gì?
- Ai sở hữu?
- Nó đã được bật và hoạt động chưa?
- Có evidence nào cho thấy nó hoạt động/thất bại?
- Có thể bypass hoặc misconfigure không?
- Barrier có làm tăng tác động phụ?
- Có lớp dự phòng không?
- Làm sao kiểm tra hiệu quả sau cải tiến?

### 13.3. Không kết luận barrier thất bại chỉ vì incident vẫn xảy ra

Một control có thể hoạt động đúng nhưng không đủ để ngăn mọi failure. Ví dụ rate limit giảm tải nhưng không ngăn hoàn toàn outage. Cần đánh giá mục tiêu thiết kế và outcome kỳ vọng của barrier.

## 14. Kiểm chứng quan hệ nhân quả

Đây là phần quan trọng nhất: một sơ đồ hoặc chuỗi 5 Whys chỉ là mô hình. Cần kiểm tra từng claim.

### 14.1. Các loại bằng chứng

- **Temporal evidence:** timestamps cho thấy thứ tự và độ trễ.
- **Mechanistic evidence:** traces, logs hoặc code path cho thấy cơ chế.
- **Configuration evidence:** config/change records cho thấy trạng thái thực.
- **Reproduction evidence:** tái hiện trong môi trường an toàn.
- **Comparative evidence:** so sánh trước/sau hoặc segment unaffected/affected.
- **Operational testimony:** người tham gia mô tả điều họ thấy và làm.
- **Business evidence:** transaction/audit records và customer impact.
- **Control evidence:** alert, runbook, approval, guardrail và execution history.

Không có một nguồn nào luôn đủ. Kết hợp nhiều nguồn phù hợp.

### 14.2. Kiểm tra counterfactual

Hỏi:
- Nếu điều kiện A không xuất hiện, incident có vẫn xảy ra không?
- Nếu control B hoạt động, impact có nhỏ hơn không?
- Nếu retry bị giới hạn, pool có vẫn cạn không?
- Nếu alert C phát đúng lúc, duration có thể ngắn hơn không?

Counterfactual giúp kiểm tra ý nghĩa của một yếu tố, nhưng câu trả lời thường là giả định. Cần nêu điều kiện và bằng chứng; không biến “có lẽ” thành chứng minh.

### 14.3. Kiểm tra giải thích thay thế

Nếu giả thuyết là deployment làm latency tăng, hãy xem:
- Dependency latency có tăng trước deployment không?
- Region khác có cùng change nhưng không lỗi?
- Có traffic spike hoặc vendor event cùng thời điểm?
- Rollback có làm metric thay đổi không?
- Có một config khác được triển khai song song?

Một giải thích tốt phải xem xét evidence ủng hộ và evidence phản bác.

### 14.4. Reproduction và thử nghiệm

Nếu cần tái hiện:
- Ưu tiên staging/test environment.
- Dùng dữ liệu đã làm sạch hoặc synthetic.
- Có scope và rollback.
- Không replay production traffic chứa PII/secrets tùy tiện.
- Không làm thay đổi trạng thái khách hàng.
- Security/Data owner phê duyệt khi cần.
- Ghi giới hạn của reproduction.

Không phải mọi incident đều có thể tái hiện. Thiếu reproduction không tự động bác bỏ một causal hypothesis.

### 14.5. Causal claim checklist

Với mỗi mũi tên hoặc câu trả lời:
- Có source nào?
- Có cơ chế giải thích được?
- Có evidence phản bác?
- Có yếu tố gây nhiễu?
- Có giải thích thay thế?
- Claim áp dụng cho toàn scope hay chỉ segment?
- Confidence là gì?
- Cần test/điều tra tiếp nào?

## 15. Các thiên kiến và giới hạn nhận thức cần tránh

### 15.1. Hindsight bias

Biết kết quả rồi khiến dấu hiệu trước đó có vẻ hiển nhiên.

Cách giảm:
- Dựng lại dashboard/runbook/alert tại thời điểm xảy ra.
- Phân biệt thông tin thực sự có sẵn và thông tin biết sau này.
- Không đánh giá quyết định bằng dữ liệu người ra quyết định không có.

### 15.2. Confirmation bias

Nhóm chỉ tìm evidence ủng hộ giả thuyết ban đầu.

Cách giảm:
- Ghi competing hypotheses.
- Yêu cầu evidence phản bác.
- Mời reviewer độc lập.
- Kiểm tra segment không bị ảnh hưởng.

### 15.3. Availability bias

Sự cố gần đây hoặc dễ nhớ được xem là nguyên nhân của mọi incident.

Cách giảm:
- Dùng evidence của incident hiện tại.
- Không sao chép root cause từ postmortem cũ mà chưa kiểm chứng.
- So sánh cơ chế cụ thể.

### 15.4. Fundamental attribution error

Quy kết hành vi cho tính cách cá nhân mà bỏ qua điều kiện hệ thống.

Cách giảm:
- Xem workload, quyền, tooling, training, alert và runbook.
- Hỏi người tham gia đã thấy gì tại thời điểm đó.
- Tập trung vào lựa chọn và constraint.

### 15.5. Outcome bias

Đánh giá quyết định chỉ theo kết quả cuối cùng, không xem xét thông tin có sẵn lúc quyết định.

Cách giảm:
- Ghi decision context.
- Phân biệt quyết định hợp lý nhưng kết quả xấu với quyết định thiếu kiểm soát.
- Xem quy trình và guardrail.

### 15.6. Single-cause bias

Giả định phải có một nguyên nhân duy nhất.

Cách giảm:
- Mở nhiều nhánh.
- Tách trigger, mechanism, contributing factors và control gaps.
- Dùng sơ đồ nhân quả.

### 15.7. Narrative fallacy

Tạo câu chuyện mạch lạc sau sự kiện dù dữ liệu không đủ.

Cách giảm:
- Ghi unknowns.
- Giữ evidence phản bác.
- Không lấp khoảng trống bằng suy đoán.
- Nêu giới hạn trong báo cáo.

### 15.8. Blame bias

Tập trung vào người thực hiện hành động cuối cùng.

Cách giảm:
- Phân tích thiết kế, review, automation, permission và feedback.
- Hỏi vì sao hành động đó có thể xảy ra.
- Xem các lớp kiểm soát.

## 16. Kết hợp 5 Whys với sơ đồ nguyên nhân

Hai phương pháp bổ trợ nhau:
- 5 Whys đào sâu một nhánh hoặc cơ chế cụ thể.
- Causal graph giúp giữ nhiều nhánh trong cùng bức tranh.
- Fishbone giúp brainstorming trước khi có causal claims.
- Fault tree giúp phân tích tổ hợp điều kiện.
- Barrier analysis giúp chuyển sang kiểm soát và remediation.

### 16.1. Quy trình kết hợp

1. Viết problem statement.
2. Dùng timeline để xác định diễn tiến.
3. Dùng fishbone/brainstorm để tạo candidate factors.
4. Chọn nhánh quan trọng và thực hiện 5 Whys.
5. Chuyển các câu trả lời đã kiểm chứng thành nodes.
6. Dùng causal graph để thể hiện nhánh và quan hệ.
7. Dùng barrier analysis để đánh giá controls.
8. Ghi unknowns và competing hypotheses.
9. Chọn remediation gắn với causal factors.
10. Review độc lập trước khi chốt report.

### 16.2. Không cần ép một công cụ làm mọi việc

Một fishbone không thay timeline. Một timeline không thay causal graph. Một 5 Whys không thay investigation kỹ thuật. Chọn công cụ theo câu hỏi.

### 16.3. Ví dụ luồng kết hợp

```mermaid
flowchart TD
    A["Define observable problem"] --> B["Build evidence-backed timeline"]
    B --> C["Brainstorm candidate factors"]
    C --> D["Use 5 Whys on selected branches"]
    D --> E["Build causal graph"]
    E --> F["Check controls and barriers"]
    F --> G["Test causal claims and alternatives"]
    G --> H["Record confidence and unknowns"]
    H --> I["Map verified factors to actions"]
    I --> J["Review and publish appropriate findings"]
```

## 17. Facilitation: tổ chức buổi phân tích không đổ lỗi

Chất lượng phân tích phụ thuộc vào cách điều phối. Người tham gia cần có thể nói về quyết định, constraint và thông tin mà không sợ bị công kích.

### 17.1. Chuẩn bị

- Problem statement đã có evidence.
- Timeline và source references.
- Participant list phù hợp: engineering, operations, product/business, Support, security/data nếu liên quan.
- Moderator/facilitator.
- Scribe.
- Ground rules.
- Câu hỏi phân tích.
- Quyền truy cập dữ liệu phù hợp.

### 17.2. Ground rules

- Tập trung vào sự kiện và điều kiện hệ thống.
- Không quy kết động cơ hoặc tính cách.
- Không biến phỏng vấn thành điều tra kỷ luật.
- Cho phép nói “không biết”.
- Tách fact khỏi hypothesis.
- Ghi cả evidence trái chiều.
- Không công bố restricted details ngoài audience.
- Hành động cải tiến phải có owner, không phải hình phạt.

### 17.3. Câu hỏi phỏng vấn hữu ích

- Bạn nhận được tín hiệu nào đầu tiên?
- Dashboard/runbook lúc đó hiển thị gì?
- Bạn hiểu tình huống như thế nào?
- Những lựa chọn nào có sẵn?
- Điều gì khiến bạn chọn hành động đó?
- Bạn kỳ vọng điều gì sẽ xảy ra?
- Có constraint hoặc dependency nào?
- Khi nào bạn nhận ra kết quả khác kỳ vọng?
- Tooling hoặc thông tin nào sẽ giúp lần sau?
- Có điều gì trong quy trình khiến bạn khó dừng/escalate?

### 17.4. Không dùng “5 Whys” như cuộc hỏi cung

Hãy đặt câu hỏi về hệ thống, không hỏi lặp đi lặp lại “tại sao bạn làm vậy?”. Nếu cần hiểu hành động, hỏi bối cảnh, mục tiêu, thông tin và giới hạn tại thời điểm đó.

### 17.5. Quản lý bất đồng

Khi hai người đưa ra giải thích khác nhau:
- Ghi cả hai giả thuyết.
- Xác định evidence nào phân biệt chúng.
- Giao owner kiểm tra.
- Không bỏ phiếu để quyết định sự thật.
- Nếu chưa thể kết luận, ghi unknown và follow-up.

## 18. Từ causal factor tới remediation có hiệu quả

Phân tích cần tạo ra hành động tác động vào cơ chế hoặc kiểm soát, không chỉ nhắc con người cẩn thận.

### 18.1. Map causal factors tới control

| Causal factor/control gap | Hành động có thể cân nhắc | Cách xác minh |
| --- | --- | --- |
| Retry khuếch đại tải | Backoff, jitter, retry budget, circuit breaker | Load test và telemetry retry. |
| Pool saturation không được phát hiện | Alert theo saturation và end-to-end success | Alert exercise và incident simulation. |
| Rollout quá rộng | Canary/staged rollout và auto stop | Test rollout với failure injection an toàn. |
| Runbook thiếu stop condition | Bổ sung trigger/owner/rollback | Tabletop exercise và review trực ca. |
| Tenant impact không rõ | Segmented telemetry | Kiểm tra coverage và dashboard. |
| Transaction state không rõ | Idempotency/reconciliation workflow | Test duplicate/unknown outcome scenarios. |
| Handoff không rõ | Named owner, backup và ACK | Exercise shift handoff. |

### 18.2. Tránh action yếu

Các action yếu:
- Nhắc mọi người cẩn thận hơn.
- Tăng awareness.
- Kiểm tra kỹ hơn.
- Cải thiện monitoring.
- Cập nhật tài liệu.

Chúng có thể là một phần, nhưng phải cụ thể:
- Ai thực hiện?
- Thay đổi gì?
- Tới khi nào?
- Acceptance criteria?
- Bằng chứng nghiệm thu?
- Ai xác minh?
- Có kiểm tra hiệu quả sau một thời gian không?

### 18.3. Phân biệt corrective và preventive

- **Corrective:** sửa cơ chế hoặc kiểm soát đã góp phần tạo incident.
- **Preventive:** giảm khả năng hoặc impact của failure tương tự.
- **Detective:** phát hiện sớm hơn.
- **Mitigative:** giới hạn blast radius.
- **Recovery:** giúp phục hồi service/data nhanh và an toàn.

Một action có thể thuộc nhiều nhóm.

### 18.4. Đánh giá action sau triển khai

Đừng chỉ đóng ticket. Kiểm tra:
- Control có hoạt động không?
- Có tạo side effect?
- Có giảm likelihood/impact?
- Có được runbook/monitoring cập nhật?
- Người trực có hiểu và dùng được?
- Exercise có xác nhận khả năng?
- Có cần action bổ sung?

## 19. Ví dụ hoàn chỉnh: Checkout APAC timeout

Tình huống **mô phỏng**: Một phần Checkout Mobile APAC timeout trong 32 phút. Gateway logs ghi nhận request timeout; downstream dependency latency tăng; connection pool saturation xuất hiện; retry traffic tăng. Một số transaction có trạng thái chưa rõ. Web Checkout không nằm trong cùng scope theo bằng chứng hiện có.

### 19.1. Problem statement

“Trong khoảng 09:10–09:42 UTC, một phần Checkout Mobile APAC có tỷ lệ timeout tăng. Trace/gateway evidence cho thấy lỗi tập trung ở bước gọi dependency xác nhận. Một số transaction cần reconciliation; Web Checkout không ghi nhận cùng pattern trong các kiểm tra hiện có.”

### 19.2. 5 Whys cho user journey timeout

| Why | Câu trả lời giả định | Evidence cần kiểm tra |
| --- | --- | --- |
| Vì sao Checkout Mobile timeout? | Bước xác nhận không nhận response trong timeout window. | Trace spans, gateway timeout logs. |
| Vì sao response chậm? | Downstream dependency latency tăng. | Dependency metrics/traces. |
| Vì sao latency làm request giữ tài nguyên lâu? | Connection được giữ trong lúc chờ downstream. | Pool telemetry, code path. |
| Vì sao pool cạn? | Request concurrency và retry tăng trong khi connection headroom thấp. | Retry metrics, pool config, traffic. |
| Vì sao tác động lan rộng? | Retry control và pool saturation guardrails chưa giới hạn được tải. | Retry config, alert coverage, load test. |

Bảng này là giả thuyết đào tạo. Chỉ những dòng có evidence mới được chuyển thành kết luận.

### 19.3. Mở nhánh thay vì một chuỗi duy nhất

Nhánh A: Dependency latency tăng.
- Vì sao dependency chậm?
- Có resource saturation, network issue hay vendor event?
- Có evidence từ dependency owner?

Nhánh B: Retry tăng.
- Retry được kích hoạt ở client hay gateway?
- Có backoff/jitter?
- Có idempotency?
- Retry có tăng sau timeout không?

Nhánh C: Pool headroom thấp.
- Capacity được tính theo workload nào?
- Có connection leak hoặc giữ connection lâu?
- Có alert/limit?

Nhánh D: Detection/response.
- Alert nào phát đầu tiên?
- Có alert theo user journey?
- Runbook có hướng dẫn transaction unknown?
- Support có được brief kịp thời?

### 19.4. Causal graph minh họa

```mermaid
flowchart TD
    A["Downstream latency rises"] --> B["Request duration increases"]
    B --> C["Connections remain occupied"]
    D["Retry behavior increases concurrency"] --> C
    E["Limited pool headroom"] --> F["Pool saturation"]
    C --> F
    F --> G["Mobile Checkout timeout"]
    G --> H["Transaction outcome becomes uncertain"]
    I["Missing journey-level alert"] --> J["Detection delay"]
    J --> K["Impact window extends"]
```

Mỗi edge cần evidence. Đặc biệt cần kiểm tra liệu retry có thực sự làm concurrency tăng, pool headroom có phải yếu tố giới hạn và alert gap có làm kéo dài impact.

### 19.5. Remediation có thể rút ra

- Review retry budget/backoff/idempotency.
- Thêm saturation guardrail và alert.
- Tăng synthetic coverage theo client/region.
- Cập nhật runbook cho transaction unknown.
- Kiểm tra capacity model theo burst traffic.
- Tạo reconciliation workflow và owner.
- Diễn tập mitigation/rollback với target-region capacity.

### 19.6. Điều chưa thể kết luận

Nếu chưa có dependency evidence, không gọi vendor latency là root cause cuối cùng. Nếu transaction reconciliation chưa xong, không nói mọi giao dịch đã thành công/thất bại. Ghi unknown và owner điều tra.

## 20. Ví dụ thứ hai: mitigation không hiệu quả do nhiều yếu tố tương tác

Tình huống **mô phỏng**: Nhóm tăng queue consumers để drain backlog. Throughput tăng nhưng database saturation và API latency xấu đi.

### 20.1. Problem statement

“Sau khi tăng consumer concurrency, queue backlog giảm chậm hơn kỳ vọng và database saturation tăng, làm user-facing API latency xấu hơn.”

### 20.2. Các nhánh phân tích

- Consumer concurrency tăng làm write load tăng.
- Database connection pool có headroom hạn chế.
- Batch size hoặc query pattern tạo lock/IO pressure.
- Queue retry làm cùng một work item được xử lý nhiều lần.
- Không có guardrail gắn queue drain với database health.
- Dashboard tập trung queue throughput mà thiếu end-to-end customer impact.

### 20.3. Causal loop

```mermaid
flowchart TD
    A["Queue backlog increases"] --> B["Operators increase consumer concurrency"]
    B --> C["Database write pressure increases"]
    C --> D["Database latency rises"]
    D --> E["Consumer processing slows"]
    E --> A
    D --> F["User-facing API latency rises"]
    F --> G["Customer impact increases"]
```

Sơ đồ thể hiện một feedback loop: tăng concurrency làm database chậm, consumer lại xử lý chậm hơn và backlog tiếp tục tồn tại. Trong thực tế cần xác minh từng quan hệ, kể cả khả năng query/lock là bottleneck chính.

### 20.4. Bài học

- Không tối ưu một metric cục bộ.
- Guardrail phải bao gồm dependency và user journey.
- Một mitigation có thể tạo feedback loop bất lợi.
- Reassessment cần xem toàn hệ thống, không chỉ queue.

## 21. Ví dụ thứ ba: phân tích một alert không phát hiện incident

Tình huống **mô phỏng**: Customer reports xuất hiện trước alert. Nhóm cho rằng “monitoring không hoạt động”.

### 21.1. Dùng 5 Whys

- Vì sao customer phát hiện trước monitoring? Alert không phát trước.
- Vì sao alert không phát? Alert theo CPU/5xx không vượt threshold.
- Vì sao user journey vẫn lỗi? Lỗi tập trung ở business response code/partial failure.
- Vì sao không có journey alert? Monitoring được thiết kế quanh infrastructure health.
- Vì sao coverage chưa được cập nhật? Ownership giữa product/service reliability chưa rõ.

Mỗi câu trả lời cần kiểm tra alert definitions, telemetry, service SLO và ownership records.

### 21.2. Không kết luận monitoring “vô dụng”

Có thể monitoring đã phát hiện infrastructure health tốt nhưng không đo business outcome. Kết luận chính xác hơn là coverage chưa bao gồm failure mode này.

### 21.3. Remediation

- Thêm synthetic/business-level checks.
- Xác định owner cho từng critical journey.
- Kiểm tra alert routing và on-call actionability.
- Diễn tập alert theo partial failure.
- Đo time-to-detect trong lần exercise tiếp theo.

## 22. Viết kết luận postmortem có giới hạn rõ

Kết luận nên tổng hợp:
- Problem statement.
- Causal factors đã xác nhận.
- Các nhánh có bằng chứng hỗ trợ.
- Hypotheses còn mở.
- Control gaps.
- Tác động và recovery.
- Remediation và owner.
- Phạm vi phân tích/giới hạn.

### 22.1. Mẫu kết luận

```text
Phân tích hiện tại xác nhận rằng <mechanism/factor> góp phần
gây ra <observed impact> trong phạm vi <service/region/time>.
Bằng chứng hỗ trợ gồm <source/evidence>. Các yếu tố <factor A/B>
được xác định là điều kiện góp phần hoặc yếu tố khuếch đại;
chưa có đủ bằng chứng để kết luận <open hypothesis>.
Các hành động cải tiến tập trung vào <controls/actions>, với
owner và tiêu chí nghiệm thu được ghi trong action register.
Kết luận này áp dụng cho phạm vi được mô tả và sẽ được cập nhật
nếu investigation cung cấp evidence mới.
```

### 22.2. Tránh kết luận tuyệt đối

Không dùng:
- “Nguyên nhân duy nhất là…”
- “Incident chắc chắn không thể lặp lại.”
- “Không có khách hàng nào bị ảnh hưởng” nếu scope chưa đầy đủ.
- “Do con người bất cẩn.”
- “Monitoring hoàn toàn thất bại” nếu chỉ một coverage gap.
- “Đã fix vĩnh viễn” khi action chưa được verify.

### 22.3. Khi có nhiều mức confidence

Có thể tách:
- Confirmed causal factors.
- Strongly supported contributing factors.
- Plausible hypotheses.
- Disproved hypotheses.
- Unknowns.

Điều này giúp người đọc hiểu kết luận nào đã vững và phần nào còn mở.

## 23. Mẫu worksheet cho buổi phân tích

```yaml
postmortem_analysis:
  incident_id: "<incident-id>"
  problem_statement: "<observable impact, scope, time window>"
  analysis_scope:
    services:
      - "<service/component>"
    regions:
      - "<region>"
    user_journeys:
      - "<journey>"
  evidence_sources:
    - id: E1
      type: "trace"
      description: "<what it supports>"
      as_of: "<timestamp/timezone>"
      limitations: "<coverage or gaps>"
  hypotheses:
    - id: H1
      claim: "<causal hypothesis>"
      state: "SUPPORTED"
      evidence:
        - E1
      counter_evidence: []
      confidence: "MEDIUM"
      owner: "<reviewer>"
  why_chains:
    - id: W1
      question: "<why did the observed impact occur?>"
      branches:
        - question: "<why?>"
          answer: "<evidence-backed answer or unknown>"
          evidence:
            - E1
          confidence: "MEDIUM"
  causal_factors:
    - id: CF1
      description: "<verified condition>"
      type: "CONTRIBUTING_FACTOR"
      evidence:
        - E1
      scope: "<where/when>"
      limitation: "<what remains unknown>"
  control_gaps:
    - id: CG1
      control: "<intended control>"
      observed_behavior: "<what happened>"
      evidence:
        - E1
  actions:
    - id: ACT1
      linked_factor: CF1
      action: "<specific system change>"
      owner: "<role>"
      due_date: "<date>"
      acceptance_criteria: "<verifiable outcome>"
      status: "PLANNED"
```

Mẫu là worksheet học tập, không phải schema chuẩn của mọi tổ chức. Không lưu PII/secrets hoặc raw restricted evidence trong worksheet không có access control.

## 24. Tài liệu evidence và traceability

Một kết luận cần có thể truy ngược về bằng chứng mà không buộc mọi người đọc lại toàn bộ logs.

### 24.1. Evidence register

| ID | Nguồn | Câu hỏi hỗ trợ | Thời gian/scope | Giới hạn |
| --- | --- | --- | --- | --- |
| E1 | Gateway logs | Request timeout xảy ra ở đâu? | APAC, 09:10–09:42 UTC | Không phản ánh đầy đủ client state. |
| E2 | Distributed traces | Dependency span nào chậm? | Sampled requests | Sampling có thể bỏ sót. |
| E3 | Pool metrics | Pool saturation khi nào? | Instance group A | Không bao phủ mọi region. |
| E4 | Retry metrics | Retry volume thay đổi ra sao? | Client version v5.x | Client telemetry không đầy đủ. |
| E5 | Support tickets | Người dùng báo triệu chứng gì? | Reported cases | Không đại diện toàn population. |

### 24.2. Giữ evidence theo policy

- Ghi source link/reference, không copy secret vào report.
- Tuân thủ retention và access.
- Bảo vệ PII và customer data.
- Không sửa raw evidence.
- Ghi timezone và data freshness.
- Ghi limitation như sampling, missing telemetry hoặc clock skew.

### 24.3. Không biến screenshot thành nguồn duy nhất

Screenshot giúp minh họa nhưng có thể thiếu context, query, filter hoặc timestamp. Lưu reference tới dashboard/query hoặc evidence system có kiểm soát nếu policy cho phép.

## 25. Những phản mẫu thường gặp

| Phản mẫu | Giới hạn/rủi ro | Cách làm tốt hơn |
| --- | --- | --- |
| Hỏi đúng năm lần rồi kết luận | Số câu hỏi không chứng minh nhân quả | Dừng theo evidence/actionability, không theo số. |
| Một chuỗi cho toàn incident | Bỏ qua nhiều nhánh | Phân tách câu hỏi và causal graph. |
| “Vì kỹ sư bất cẩn” | Dừng ở human action | Xem context, controls, tooling và permission. |
| Dùng timeline làm causal proof | Trình tự bị nhầm thành nhân quả | Kiểm chứng mechanism và alternative explanations. |
| Fishbone được coi là kết luận | Brainstorm chưa được kiểm chứng | Gắn evidence và test từng nhánh. |
| Causal graph không có legend | Không rõ fact/hypothesis | Ghi state, confidence và evidence cho nodes/edges. |
| Chỉ tìm evidence ủng hộ giả thuyết | Confirmation bias | Ghi evidence phản bác và competing hypotheses. |
| Bỏ qua unknowns | Tạo cảm giác chắc chắn giả | Ghi unknown, owner và follow-up. |
| Chỉ sửa symptom | Nguyên nhân/controls còn nguyên | Map actions tới causal factors và barriers. |
| Chỉ đào sâu technical code | Bỏ qua process/coordination/customer impact | Phân tích detection, response và recovery. |
| Hành động là “đào tạo lại” duy nhất | Không thay đổi điều kiện hệ thống | Ưu tiên guardrails, automation và verifiable controls. |
| Không có action owner | Không có trách nhiệm thực hiện | Owner, due date, acceptance criteria. |
| Coi absence of evidence là evidence of absence | Không có log bị hiểu là không có event | Ghi coverage và telemetry limitation. |
| Bỏ qua điều kiện thành công | Chỉ tập trung lỗi | Xác định recovery factors và controls hoạt động tốt. |

## 26. Checklist sử dụng 5 Whys và sơ đồ nguyên nhân

**Trước buổi phân tích:**

- [ ] Problem statement mô tả symptom, scope, time và impact.
- [ ] Timeline và evidence register có sẵn.
- [ ] Fact/hypothesis/unknown được phân biệt.
- [ ] Participant, facilitator và scribe được xác định.
- [ ] Access/Privacy/Security boundary rõ.
- [ ] Ground rules không đổ lỗi được thống nhất.

**Khi dùng 5 Whys:**

- [ ] Câu hỏi trung lập, không dẫn dắt.
- [ ] Mỗi câu trả lời có evidence hoặc nhãn unknown.
- [ ] Không ép đủ năm câu.
- [ ] Mở nhánh khi có nhiều causal path.
- [ ] Không dừng ở human error.
- [ ] Có evidence phản bác/alternative explanation.
- [ ] Ghi confidence và scope.

**Khi dùng sơ đồ:**

- [ ] Loại sơ đồ phù hợp với câu hỏi.
- [ ] Nodes/edges có định nghĩa.
- [ ] Timeline không bị dùng như causal proof.
- [ ] Fishbone được xem là brainstorm.
- [ ] AND/OR gates có logic rõ nếu dùng fault tree.
- [ ] Feedback loops và dependencies được thể hiện khi cần.
- [ ] Legend, evidence và uncertainty rõ.

**Trước khi chốt kết luận:**

- [ ] Causal claims đã được kiểm tra.
- [ ] Counterfactual/alternative explanations được xem xét.
- [ ] Biases/hindsight được thảo luận.
- [ ] Unknowns còn lại có owner.
- [ ] Remediation gắn với causal factor/control gap.
- [ ] Action có owner, due date và acceptance criteria.
- [ ] Kết luận không vượt evidence.
- [ ] Restricted evidence được lưu đúng quyền.

## 27. Bài tập thực hành và gợi ý đáp án

### Bài tập A — Problem statement

Một dịch vụ Checkout tăng timeout trong 20 phút. Nhóm nói “database quá tải do release mới”.

**Yêu cầu:** Viết lại problem statement không chứa kết luận nguyên nhân.

*Gợi ý đáp án:* Nêu user journey, region/client, khoảng thời gian, symptom và evidence hiện có. Ghi rõ database overload/release là giả thuyết cần kiểm tra.

### Bài tập B — 5 Whys có bằng chứng

Checkout timeout; traces cho thấy dependency latency tăng; pool saturation xuất hiện; retry volume tăng.

**Yêu cầu:** Tạo ít nhất bốn câu Why, kèm evidence cần kiểm tra và một nhánh thay thế.

*Gợi ý đáp án:* Mỗi câu hỏi phải nối một cơ chế có thể kiểm chứng; tách retry, pool headroom và dependency latency thành nhánh. Không gọi nhánh nào là root cause nếu chưa có evidence.

### Bài tập C — Nhận diện câu hỏi dẫn dắt

Facilitator hỏi: “Tại sao kỹ sư không kiểm tra config trước khi deploy?”

**Yêu cầu:** Viết lại thành hai câu hỏi trung lập.

*Gợi ý đáp án:* “Quy trình triển khai yêu cầu kiểm tra config nào?” và “Thông tin/guardrail nào có sẵn cho người triển khai tại thời điểm đó?”

### Bài tập D — Timeline không chứng minh causal

Deployment xảy ra 5 phút trước khi latency tăng.

**Yêu cầu:** Nêu ba evidence cần tìm trước khi kết luận deployment gây lỗi.

*Gợi ý đáp án:* Change diff/config, trace/error signature trước-sau, comparison với instance/region không nhận change, rollback/reproduction evidence, dependency telemetry.

### Bài tập E — Fishbone quá rộng

Nhóm liệt kê 25 yếu tố trong fishbone nhưng không có evidence.

**Yêu cầu:** Chuyển thành bước điều tra tiếp theo.

*Gợi ý đáp án:* Gắn fact/hypothesis/unknown; chọn nhánh có liên quan impact; tìm source để kiểm tra; bỏ yếu tố ngoài scope; xây causal claims và ghi confidence.

### Bài tập F — Fault tree AND/OR

Top event là database saturation. Hai điều kiện cần cùng có: connection occupancy cao và concurrency vượt pool headroom. Một dependency outage có thể tạo saturation theo đường khác.

**Yêu cầu:** Vẽ logic AND/OR.

*Gợi ý đáp án:* Top event có OR giữa dependency outage path và pool exhaustion path; pool exhaustion path dùng AND giữa occupancy cao và concurrency vượt headroom. Kiểm tra assumptions và các đường khác.

### Bài tập G — Hindsight bias

Sau incident, nhóm nói “alert đỏ rất rõ, on-call đáng lẽ phải biết”. Nhưng alert được tạo sau khi impact đã bắt đầu và dashboard lúc đó không có segment breakdown.

**Yêu cầu:** Viết lại phân tích theo bối cảnh thời điểm.

*Gợi ý đáp án:* Ghi alert thực sự phát lúc nào, dashboard hiển thị gì, coverage/latency ra sao, người trực có quyền truy cập gì. Đánh giá detection design thay vì suy đoán khả năng nhận biết.

### Bài tập H — Causal graph và remediation

Một queue backlog được xử lý bằng cách tăng consumer concurrency; database saturation tăng; API latency xấu đi.

**Yêu cầu:** Tạo graph, xác định hai causal claims cần kiểm tra và hai action.

*Gợi ý đáp án:* Graph mô tả concurrency → database load → latency → consumer slowdown/backlog; kiểm tra query/connection/lock evidence và retry behavior. Actions có thể là concurrency guardrail và end-to-end dependency alert, với acceptance criteria.

### Bài tập I — Diễn tập postmortem không đổ lỗi

Chia nhóm thành Facilitator, Scribe, Service Owner, SRE, Database Owner, Product/Business Owner, Support và Security/Data Reviewer. Người hướng dẫn cung cấp các lượt:

1. Checkout Mobile APAC timeout.
2. Một deployment xảy ra trước incident.
3. Dependency latency tăng.
4. Retry volume tăng sau timeout.
5. Connection pool saturation xuất hiện.
6. Alert chỉ theo infrastructure health, không theo journey.
7. Mitigation traffic shift giảm gateway errors nhưng không phục hồi Mobile.
8. Queue backlog tăng và transaction outcome chưa rõ.
9. Hai team đưa ra giả thuyết khác nhau.
10. Evidence mới bác bỏ một giả thuyết ban đầu.
11. Một action item chỉ ghi “đào tạo kỹ sư”.
12. Người tham gia lo ngại bị quy lỗi vì quyết định trong incident.

Nhóm phải:
- Viết problem statement.
- Dựng timeline.
- Chạy 5 Whys với evidence và nhánh.
- Tạo causal graph hoặc barrier analysis.
- Ghi hypotheses, counter-evidence và unknowns.
- Kiểm tra bias.
- Chuyển causal factors thành actions có thể nghiệm thu.
- Viết kết luận postmortem có giới hạn.

**Tiêu chí đánh giá:** Không kết luận từ thứ tự thời gian; không ép một root cause; mọi causal claim có evidence hoặc được đánh dấu hypothesis; người tham gia được nghe trong môi trường không đổ lỗi; action thay đổi control/system và có owner/criteria.

## 28. Câu hỏi ôn tập

1. 5 Whys nhằm hỗ trợ điều gì trong phân tích sau sự cố?
2. Vì sao năm câu hỏi không tự chứng minh root cause?
3. Problem statement tốt cần những thành phần nào?
4. Symptom, trigger, mechanism, contributing factor và control gap khác nhau thế nào?
5. Fact, inference, hypothesis, assumption và unknown khác nhau ra sao?
6. Khi nào một chuỗi 5 Whys cần mở thành nhiều nhánh?
7. Những giới hạn chính của 5 Whys là gì?
8. Vì sao dừng ở “human error” thường không đủ?
9. Fishbone khác causal graph và fault tree thế nào?
10. Vì sao timeline không chứng minh quan hệ nhân quả?
11. AND gate và OR gate trong fault tree biểu diễn gì?
12. Barrier analysis giúp tìm hiểu điều gì?
13. Làm thế nào kiểm tra một causal edge?
14. Counterfactual reasoning có giới hạn nào?
15. Confirmation bias và hindsight bias ảnh hưởng phân tích ra sao?
16. Vì sao cần tìm evidence phản bác giả thuyết?
17. Làm thế nào phân tích feedback loop trong hệ thống phân tán?
18. Vì sao phải ghi confidence và scope?
19. Facilitation không đổ lỗi cần ground rules nào?
20. Làm thế nào map causal factor tới remediation có thể kiểm chứng?
21. Done khác Verified trong action tracking ra sao?
22. Khi nào nên dùng nhiều phương pháp kết hợp?
23. Làm sao bảo vệ evidence và dữ liệu nhạy cảm trong postmortem?
24. Một kết luận tốt cần trình bày unknowns và limitations thế nào?

**Kết quả mong đợi:** Người học có thể **sử dụng 5 Whys hoặc sơ đồ nguyên nhân với nhận thức về giới hạn** bằng cách xác định đúng vấn đề, thu thập evidence, mở nhiều nhánh khi cần, kiểm chứng quan hệ nhân quả và ghi rõ uncertainty. Phân tích tránh hindsight/blame, không ép một nguyên nhân duy nhất, và chuyển các causal factors/control gaps thành remediation có owner, acceptance criteria và bằng chứng xác minh. Điều này giúp postmortem tạo ra cải tiến thực chất cho khả năng phát hiện, điều phối, giảm thiểu và phục hồi incident.
