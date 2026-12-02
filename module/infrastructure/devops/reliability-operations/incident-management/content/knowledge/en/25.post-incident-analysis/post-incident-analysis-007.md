# Phân tích vì sao quyết định lúc đó có vẻ hợp lý với thông tin sẵn có

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích nguyên tắc phân tích quyết định theo bối cảnh tại thời điểm ra quyết định (local rationality), thay vì đánh giá người tham gia chỉ bằng kết quả biết được sau sự cố.
- Dựng lại decision timeline và xác định thông tin thực sự có sẵn, thông tin có thể truy cập, thông tin đã được nhìn thấy và thông tin chỉ được phát hiện về sau.
- Phân biệt facts, assumptions, estimates, hypotheses, unknowns và hindsight knowledge.
- Nhận diện hindsight bias, outcome bias, confirmation bias và các sai lệch nhận thức có thể làm méo postmortem.
- Phân tích mục tiêu, áp lực thời gian, giới hạn quyền hạn, công cụ, quy trình, tải công việc, dependency và trade-off mà người ra quyết định phải đối mặt.
- Đánh giá các lựa chọn thực sự khả thi tại thời điểm đó, thay vì đưa ra một phương án lý tưởng chỉ có thể biết sau khi đã có đầy đủ dữ liệu.
- Phân biệt chất lượng quy trình quyết định với kết quả may rủi hoặc không may.
- Thực hiện phỏng vấn không đổ lỗi, đặt câu hỏi mở và bảo toàn bằng chứng trước khi đưa ra kết luận.
- Xác định điều kiện hệ thống khiến một quyết định có vẻ hợp lý, khó tránh hoặc dễ xảy ra.
- Nhận diện trường hợp quyết định không có đủ căn cứ, vượt thẩm quyền hoặc cố ý bỏ qua kiểm soát mà không suy diễn động cơ.
- Chuyển phát hiện thành cải tiến về tín hiệu, runbook, quyền hạn, giao diện, staffing, automation và guardrail.
- Viết decision review/postmortem có lập luận, mức độ chắc chắn, action owner và retest evidence.

Bài thuộc chương **Phân tích sau sự cố** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ **phát hiện, phân cấp mức độ ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu và xác nhận khôi phục** đến **truyền thông trong tình huống khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó**. Bài này tập trung vào cách hiểu quyết định trong bối cảnh thật của nó: người tham gia đã thấy gì, biết gì, chịu ràng buộc nào và đang cố bảo vệ điều gì tại thời điểm phải hành động.

> **Nguyên tắc:** Đánh giá một quyết định bằng thông tin, công cụ, quyền hạn, thời gian và các lựa chọn thực sự có sẵn khi quyết định được đưa ra. Không dùng kiến thức xuất hiện sau sự cố để giả định rằng người trực đã biết điều đó từ trước. Phân tích công bằng không có nghĩa là mặc nhiên cho mọi quyết định là đúng; nó có nghĩa là kết luận phải dựa trên bằng chứng và bối cảnh, đồng thời chỉ ra điều kiện hệ thống cần thay đổi.

## 1. Vì sao phải phân tích quyết định theo bối cảnh?

Sau khi sự cố kết thúc, nhóm thường có nhiều thông tin hơn người trực tại thời điểm xảy ra sự kiện:

- Log đã được tổng hợp từ nhiều hệ thống.
- Provider đã công bố nguyên nhân hoặc timeline.
- Một phép thử mới đã phân biệt được các giả thuyết.
- Data team đã đối chiếu transaction và recovery point.
- Những alert bị bỏ lỡ đã được phát hiện.
- Một chuỗi sự kiện trước đó mới được nhận ra là có liên quan.
- Các chuyên gia đã có thời gian đọc source code, trace và cấu hình.

Những thông tin đó rất hữu ích cho việc học hỏi, nhưng dễ tạo ra kết luận sai nếu nhóm dùng chúng để đánh giá lựa chọn trước đây như thể mọi người đã biết chúng ngay lúc đó.

Ví dụ, sau một regional failover, nhóm có thể biết replica đã thiếu một số commit. Nhưng tại thời điểm quyết định, metric replication lag có thể stale, source region không phản hồi và RTO đang bị đe dọa. Câu hỏi hữu ích không chỉ là “vì sao họ failover khi replica chưa đầy đủ?” mà còn là:

- Họ có thể quan sát metric nào?
- Metric được cập nhật lần cuối lúc nào?
- Họ có biết source vẫn có thể nhận write không?
- Quy trình có mô tả ai chấp nhận RPO exposure?
- Có lựa chọn an toàn nào khả thi trong thời gian còn lại?
- Những lựa chọn đó có được trình bày rõ với authority không?

Mục tiêu là hiểu cơ chế dẫn tới quyết định, nhận diện điều kiện đã định hình hành vi và cải thiện hệ thống để quyết định sau tốt hơn.

## 2. Local rationality: quyết định có vẻ hợp lý trong bối cảnh lúc đó

**Local rationality** là cách tiếp cận xem xét vì sao một hành động hoặc quyết định có ý nghĩa đối với người thực hiện, dựa trên mục tiêu, thông tin và ràng buộc mà họ đang có tại thời điểm đó.

Phân tích cần dựng lại:

- Người đó đang cố đạt mục tiêu gì?
- Họ nghĩ tình hình đang diễn ra như thế nào?
- Họ nhận được tín hiệu nào và tín hiệu đó có đáng tin không?
- Họ tin điều gì, còn điều gì chưa biết?
- Những lựa chọn nào họ nhận ra và có thể thực hiện?
- Họ chịu áp lực thời gian, quyền hạn, công cụ hoặc phối hợp nào?
- Họ dự kiến hậu quả nào nếu chọn từng phương án?
- Họ có nhận được phản hồi đủ nhanh để điều chỉnh không?

Local rationality không khẳng định mọi quyết định đều hợp lý hoặc không thể tránh. Nó giúp người phân tích không nhảy từ kết quả xấu sang kết luận về năng lực, thái độ hay động cơ của một cá nhân mà chưa hiểu điều kiện làm việc.

### 2.1. Ví dụ ngắn

Một responder restart service sau khi thấy health check thất bại.

Nếu chỉ nhìn kết quả, restart có thể làm mất request đang xử lý. Nhưng bối cảnh có thể cho thấy:

- Runbook hiện hành hướng dẫn restart khi một chỉ số cụ thể vượt ngưỡng.
- Dashboard không hiển thị active request hoặc drain status.
- On-call đang nhận alert từ nhiều service.
- Người trực không được cấp quyền truy cập vào telemetry sâu hơn.
- Không có lệnh drain đã được kiểm chứng.

Phân tích cần kiểm tra cả việc responder có tuân theo runbook, runbook có an toàn và công cụ có hiển thị trạng thái cần thiết hay không. Nếu responder đã thấy cảnh báo rõ ràng nhưng cố ý bỏ qua một safety gate, đó cũng là bằng chứng cần ghi nhận và phân tích riêng.

## 3. Phân biệt kết quả với chất lượng quyết định

Một kết quả tốt không tự động chứng minh quyết định tốt; một kết quả xấu cũng không tự động chứng minh quyết định sai.

| Quy trình quyết định | Kết quả | Cách đọc |
| --- | --- | --- |
| Có căn cứ, đúng thẩm quyền, cân nhắc rủi ro phù hợp | Tốt | Quyết định và kết quả đều thuận lợi |
| Có căn cứ, đúng thẩm quyền, cân nhắc rủi ro phù hợp | Xấu | Có thể là kết quả không may trong điều kiện bất định; cần học từ hệ thống |
| Thiếu evidence, bỏ qua gate hoặc vượt quyền | Tốt | Kết quả tốt có thể do may mắn; không dùng để hợp thức hóa quy trình |
| Thiếu evidence, bỏ qua gate hoặc vượt quyền | Xấu | Cần phân tích hành vi, kiểm soát và điều kiện hệ thống |

Phân tích quy trình không chỉ kiểm tra người ra quyết định có làm theo tài liệu hay không. Cần xem tài liệu có đúng, có sẵn, có thể dùng trong tình huống đó và có mâu thuẫn với yêu cầu khác không.

### 3.1. Outcome bias

Outcome bias xảy ra khi người đánh giá dùng kết quả sau cùng để chấm chất lượng quyết định trước đó. Nếu failover gây mất dữ liệu, nhóm có thể kết luận lựa chọn failover là sai mà không xem xét rằng chờ đợi cũng có thể làm mất toàn bộ dịch vụ hoặc khiến RTO bị vượt.

### 3.2. Hindsight bias

Hindsight bias là xu hướng sau khi biết kết quả, ta cảm thấy kết quả đó đáng lẽ phải rõ ràng từ trước. Một tín hiệu mơ hồ có thể trở nên “rõ ràng” khi người phân tích đã biết chuỗi sự kiện cuối cùng.

### 3.3. Confirmation bias

Confirmation bias khiến người điều tra tìm bằng chứng củng cố giả thuyết đầu tiên và bỏ qua bằng chứng phản bác. Để giảm bias, ghi cả evidence ủng hộ, evidence phản bác và phép thử có thể phân biệt.

## 4. Bốn lớp thông tin cần tách

Không gộp tất cả điều biết được sau incident vào một timeline duy nhất.

| Lớp | Định nghĩa | Ví dụ |
| --- | --- | --- |
| **Available** | Thông tin tồn tại trong hệ thống hoặc tổ chức tại thời điểm đó | Metric đã được phát ra nhưng chỉ nằm trong dashboard khác |
| **Accessible** | Người/nhóm có thể truy cập thông tin bằng quyền và công cụ thực tế | On-call có quyền xem dashboard nhưng không có quyền truy cập raw logs |
| **Observed/known** | Thông tin đã thực sự được người ra quyết định nhìn thấy hoặc được truyền tới họ | Alert được ACK, technical lead đọc trên bridge |
| **Discovered later** | Thông tin chỉ được tìm thấy hoặc xác nhận sau đó | Trace được khôi phục từ archive sau incident |

Thông tin có tồn tại không có nghĩa người trực có thể biết nó. Thông tin có thể truy cập không có nghĩa người trực đã nhìn thấy nó. Và thông tin được phát hiện về sau không được đưa ngược vào nhận thức của người ra quyết định.

### 4.1. Bảng tái dựng thông tin

| Thời điểm | Thông tin | Lớp | Nguồn | Ai có thể thấy? | Người quyết định đã biết? |
| --- | --- | --- | --- | --- | --- |
| 09:02 | External synthetic trả 5xx | Observed | Probe | IC, SRE | Có |
| 09:04 | DB lag 40 giây | Available, chưa accessible | Dashboard Data | DBA | Chưa rõ |
| 09:07 | Provider đang điều tra regional network | Observed | Status page | IC/bridge | Có |
| 09:12 | Source còn writer connection | Discovered later | Audit log | Data team sau incident | Không |
| 09:18 | RTO còn 12 phút | Observed | Service policy | IC/owner | Có |

Bảng này ngăn nhóm dùng bằng chứng có sau để đánh giá nhận thức trước đó.

## 5. Dựng decision timeline, không chỉ event timeline

Event timeline ghi điều gì đã xảy ra. Decision timeline ghi tại mỗi thời điểm có quyết định:

- Câu hỏi nào cần trả lời?
- Ai đang chịu trách nhiệm?
- Thông tin nào đã có?
- Mục tiêu và giới hạn nào đang chi phối?
- Những phương án nào được cân nhắc?
- Quyết định được đưa ra hoặc bị trì hoãn khi nào?
- Phản hồi nào xuất hiện sau hành động?
- Điều kiện nào khiến nhóm thay đổi hướng?

Một incident có thể có nhiều quyết định nhỏ. Chọn các decision point có ảnh hưởng đáng kể tới blast radius, data integrity, security, thời gian phục hồi hoặc truyền thông.

### 5.1. Mẫu decision timeline

| Time UTC | Decision point | Known information then | Unknowns | Choice/action | Authority | Feedback |
| --- | --- | --- | --- | --- | --- | --- |
| 09:10 | Có dừng rollout? | Error tăng sau deploy | Phạm vi lỗi chưa rõ | Dừng rollout | Release owner | Error ngừng lan |
| 09:22 | Có failover? | Source region không ổn định | Recovery point chưa chắc chắn | Chờ Data evidence 5 phút | IC/Data authority | Có thêm replication data |
| 09:30 | Có mở degraded mode? | Read path còn hoạt động | Queue backlog tăng | Tạm read-only | Business owner | Write error giảm |

Timestamp phải có timezone và nguồn. Nếu đồng hồ giữa các hệ thống lệch, ghi uncertainty thay vì giả định timeline chính xác tuyệt đối.

## 6. Những yếu tố định hình quyết định

Quyết định trong incident thường chịu ảnh hưởng đồng thời của nhiều điều kiện.

### 6.1. Mục tiêu và ưu tiên

- Bảo vệ người dùng hay giữ availability?
- Bảo vệ data integrity hay giữ khả năng ghi?
- Đáp ứng RTO, RPO, SLO hoặc contractual obligation nào?
- Có chức năng nào được ưu tiên hơn?
- Có nghĩa vụ an toàn, bảo mật hoặc pháp lý nào đang áp dụng?

Nếu ưu tiên mâu thuẫn hoặc chưa được định nghĩa, responder phải tự cân nhắc trong áp lực. Đây có thể là khoảng trống governance.

### 6.2. Chất lượng thông tin

- Tín hiệu có trễ, thiếu hoặc mâu thuẫn không?
- Metric có stale hoặc sampling không?
- Alert có mô tả đúng user impact?
- Dashboard có phụ thuộc chính hệ thống đang lỗi?
- Người cung cấp thông tin có nêu confidence và giới hạn không?

### 6.3. Thời gian và tải công việc

- RTO còn bao lâu?
- Có bao nhiêu incident đồng thời?
- Một người đang giữ quá nhiều vai trò?
- Có đủ thời gian xác minh trước khi thao tác?
- Có ca trực, nghỉ ngơi hoặc fatigue issue ảnh hưởng không?

### 6.4. Quyền hạn và trách nhiệm

- Người trực có quyền thực hiện không?
- Ai có quyền chấp nhận data/security/business risk?
- Deputy/authority có sẵn ngoài giờ?
- Approval path có rõ và phản hồi đủ nhanh?
- Người vận hành có sợ bị đánh giá vì escalte hoặc dừng thao tác không?

### 6.5. Công cụ và quy trình

- Runbook có sẵn, cập nhật và phù hợp không?
- Có thể truy cập trong outage không?
- Công cụ có hiển thị precondition và stop condition?
- Automation có idempotent và cho biết trạng thái thực?
- Có rollback/forward-recovery path không?

### 6.6. Phối hợp và dependency

- Workstream có cùng một tình hình chung không?
- Có thông tin bị giữ ở một team hoặc một kênh?
- Owner có ACK?
- Shared dependency có owner rõ?
- Vendor/provider có cung cấp ETA hoặc evidence đáng tin?

Không nên quy mọi quyết định cho “áp lực”. Hãy xác định cụ thể áp lực nào, xuất hiện lúc nào và làm thay đổi lựa chọn ra sao.

## 7. Phân tích lựa chọn thực sự có sẵn

Một câu hỏi quan trọng là: **với thông tin và nguồn lực tại thời điểm đó, người ra quyết định có thể chọn phương án nào?**

Không đánh giá bằng phương án lý tưởng được đề xuất sau khi:

- Có thêm log hoặc trace.
- Đã biết root cause.
- Có architect hoặc specialist tham gia.
- Đã khôi phục quyền truy cập.
- Có thời gian thử nhiều phương án.
- Có thể dựng lại dữ liệu từ backup.

Với từng lựa chọn, ghi:

- Có được biết đến lúc đó không?
- Có thể thực hiện bằng quyền/công cụ hiện có không?
- Mất bao lâu để chuẩn bị và xác minh?
- Có precondition nào chưa đạt?
- Có rủi ro hoặc side effect nào đã biết?
- Có thể đảo ngược không?
- Ai có thẩm quyền cho phép?
- Việc chờ thêm evidence có làm tăng impact không?

### 7.1. Không dùng phương án tưởng tượng

Nếu người đánh giá đề xuất “đáng lẽ nên chuyển sang region C”, cần xác minh region C đã có replication, capacity, access, certificate và runbook tại thời điểm đó chưa. Nếu không, đây có thể là một design improvement sau incident, không phải lựa chọn khả thi trong decision window.

## 8. Phân biệt decision quality với compliance

Một quyết định có thể tuân thủ runbook nhưng vẫn có kết quả xấu nếu runbook không phù hợp. Ngược lại, một thao tác ngoài runbook có thể được thực hiện vì quy trình không bao phủ tình huống; cần phân tích vì sao ngoại lệ được chọn và ai có quyền.

Đánh giá ít nhất bốn câu hỏi:

1. **Policy fit:** Quy trình/standard nào có hiệu lực tại thời điểm đó?
2. **Practical fit:** Quy trình có thể áp dụng trong tình huống thực tế không?
3. **Authority:** Người thực hiện có quyền và đã có approval cần thiết không?
4. **Decision reasoning:** Dữ kiện, trade-off và risk có được cân nhắc tương xứng không?

Không coi việc không làm đúng tài liệu là bằng chứng đủ để kết luận cẩu thả. Cần xem tài liệu có mâu thuẫn, lỗi thời, không thể truy cập hoặc không có owner không.

## 9. Các bias thường làm sai lệch phân tích

| Bias | Dấu hiệu trong postmortem | Cách giảm |
| --- | --- | --- |
| Hindsight bias | “Rõ ràng phải biết điều này” | Dựng lại thông tin theo timestamp |
| Outcome bias | Quyết định bị chấm chỉ theo kết quả | Đánh giá process và outcome riêng |
| Confirmation bias | Chỉ trích dẫn evidence ủng hộ root cause | Ghi cả evidence phản bác |
| Fundamental attribution error | Quy lỗi cho tính cách/năng lực cá nhân | Xem công cụ, workload, authority và incentives |
| Availability bias | Chọn sự kiện nổi bật làm nguyên nhân chính | Kiểm tra timeline và dữ liệu nền |
| Anchoring | Bám giả thuyết đầu tiên | Yêu cầu ít nhất một giả thuyết thay thế |
| Recency bias | Quá chú trọng sự kiện cuối cùng | Xem chuỗi điều kiện và tiền đề |
| Survivorship bias | Chỉ xem service/region còn hoạt động | Xem cohort bị mất telemetry hoặc không báo cáo |
| Authority bias | Ý kiến cấp cao được xem là fact | Yêu cầu evidence và confidence |
| Normalization of deviance | Việc bypass lặp lại được xem là bình thường | Xem lịch sử ngoại lệ và áp lực vận hành |

## 10. Phân tích hành động và bối cảnh, không suy đoán động cơ

Tránh các câu:

- “Responder cẩu thả.”
- “Team không quan tâm tới dữ liệu.”
- “IC thiếu quyết đoán.”
- “DBA quá bảo thủ.”
- “Operator tự ý làm.”
- “Họ phải biết điều đó nguy hiểm.”

Thay bằng câu hỏi có thể kiểm chứng:

- Runbook nào được dùng?
- Bước kiểm tra nào bị bỏ qua và vì sao?
- Người thực hiện đã thấy cảnh báo nào?
- Có deadline hoặc instruction nào xung đột?
- Quyền hạn/approval path có rõ không?
- Có tiền lệ thao tác tương tự đã được chấp nhận?
- Hành động có được review hoặc giám sát không?
- Điều gì khiến người thực hiện tin phương án đó là an toàn?

Nếu có bằng chứng về hành vi cố ý bỏ qua một safety control hoặc làm sai lệch thông tin, ghi nhận chính xác hành động, quy tắc, nhận thức và authority. Không suy ra động cơ từ kết quả.

## 11. Phỏng vấn người tham gia sau sự cố

Phỏng vấn nhằm tái dựng bối cảnh và học hỏi, không phải tìm lời thú nhận. Thực hiện khi người tham gia có đủ thời gian nghỉ và có thể tiếp cận timeline sơ bộ.

### 11.1. Cách mở đầu

Giải thích:

- Mục tiêu là hiểu hệ thống và quyết định trong bối cảnh.
- Không yêu cầu người tham gia tự kết luận root cause.
- Sẽ phân biệt facts, memory và interpretation.
- Có thể nói “không nhớ” hoặc “không biết”.
- Thông tin nhạy cảm được xử lý theo policy.
- Nếu có quy trình điều tra nhân sự/pháp lý riêng, ranh giới và quyền liên quan phải được giải thích rõ.

### 11.2. Câu hỏi mở

- Lúc đó anh/chị đang cố đạt mục tiêu gì?
- Điều gì khiến anh/chị chú ý tới vấn đề này?
- Anh/chị nhìn thấy thông tin nào trên màn hình hoặc được gửi qua bridge?
- Anh/chị tin điều gì đang xảy ra tại thời điểm đó?
- Điều gì còn chưa rõ?
- Những lựa chọn nào đã được cân nhắc?
- Điều gì khiến phương án được chọn có vẻ phù hợp?
- Có giới hạn về thời gian, quyền truy cập hoặc người hỗ trợ không?
- Anh/chị mong đợi điều gì xảy ra sau hành động?
- Phản hồi nào khiến anh/chị thay đổi cách đánh giá?
- Có thông tin nào anh/chị cần nhưng không thể lấy được?
- Runbook hoặc công cụ có hướng dẫn khác với tình hình thực tế không?

### 11.3. Câu hỏi nên tránh

- “Tại sao anh/chị không làm điều hiển nhiên?”
- “Ai đã mắc lỗi này?”
- “Anh/chị có biết hành động đó sẽ gây outage không?”
- “Sao không gọi architect ngay?”
- “Ai cho phép anh/chị làm vậy?”

Có thể hỏi về quy trình, authority và awareness nhưng nên dùng câu trung tính: “Lúc đó approval path nào được biết đến và anh/chị đã thử liên hệ ai?”

## 12. Phân biệt ký ức, bằng chứng và diễn giải

Phỏng vấn sau incident có thể bị ảnh hưởng bởi thời gian, căng thẳng và thông tin mới. Ghi riêng:

- **Memory:** điều người tham gia nhớ đã thấy hoặc làm.
- **Artifact:** log, message, ticket, command output, alert và configuration.
- **Interpretation:** cách người tham gia hiểu thông tin khi đó.
- **Retrospective knowledge:** điều họ chỉ biết sau khi sự cố kết thúc.

Nếu memory khác log, không tự động kết luận người tham gia nói sai. Có thể timestamp lệch, log thiếu, alert được gửi qua nhiều kênh hoặc người đó nhớ đúng phần mình trực tiếp quan sát. Đối chiếu và ghi mức chắc chắn.

## 13. Thu thập bằng chứng và bảo toàn timeline

Nguồn bằng chứng có thể gồm:

- Incident bridge transcript/recording theo policy.
- Alert, notification và ACK timestamp.
- Logs, metrics, traces và synthetic results.
- Change/deployment records và artifact digest.
- Runbook version có hiệu lực tại thời điểm đó.
- Ticket, approval và decision log.
- Provider status/support updates.
- Handover notes và on-call schedule.
- Access/audit events.
- Feature flag, configuration và runtime state.

Bảo toàn evidence theo retention, privacy và security policy. Không sao chép secret, token, PII hoặc customer payload không cần thiết vào postmortem. Nếu cần evidence hạn chế, dùng reference tới kho có access control.

### 13.1. Kiểm tra độ tin cậy của evidence

- Timestamp có đồng bộ không?
- Log có ingest delay hoặc sampling không?
- Alert có được gửi tới đúng người không?
- Dashboard hiển thị dữ liệu live hay cached?
- Source có độc lập với failure domain không?
- Có khoảng trống dữ liệu trong thời gian quan trọng không?
- Một record có thể được sửa sau sự kiện không?

Không biến việc thiếu log thành bằng chứng rằng hành động không xảy ra.

## 14. Tái dựng mục tiêu và trade-off của người ra quyết định

Mỗi decision point nên có một “decision snapshot”:

| Thành phần | Câu hỏi |
| --- | --- |
| Goal | Người ra quyết định đang cố bảo vệ điều gì? |
| Situation model | Họ tin tình hình đang như thế nào? |
| Evidence | Họ đã thấy thông tin nào? |
| Uncertainty | Điều gì chưa biết hoặc có nhiều cách hiểu? |
| Constraints | Thời gian, quyền, công cụ, người và policy nào giới hạn? |
| Options | Phương án nào thực sự khả thi? |
| Trade-off | Mỗi phương án có thể gây tác động gì? |
| Authority | Ai có quyền quyết định/chấp nhận risk? |
| Expected result | Họ kỳ vọng điều gì xảy ra? |
| Feedback | Họ nhận phản hồi nào và khi nào? |

Không buộc người tham gia phải có một mô hình tình hình hoàn hảo. Cần hiểu mô hình họ đang sử dụng và xem hệ thống có giúp họ cập nhật nó hay không.

## 15. Đánh giá quyết định trong điều kiện thiếu thông tin

Thiếu thông tin là trạng thái thường gặp trong incident. Cần phân biệt:

- **Known unknown:** nhóm biết còn thiếu một thông tin cụ thể.
- **Unknown unknown:** nhóm chưa biết có một yếu tố tồn tại.
- **Conflicting evidence:** hai nguồn đưa kết quả khác nhau.
- **Stale evidence:** dữ liệu không còn đại diện trạng thái hiện tại.
- **Inaccessible evidence:** dữ liệu tồn tại nhưng người xử lý không có quyền/công cụ.
- **Delayed feedback:** kết quả hành động chỉ xuất hiện sau một khoảng thời gian.

Đánh giá người ra quyết định theo cách họ quản lý uncertainty: có nêu unknown, đặt time-box, chọn phép thử an toàn, escalte khi cần và tránh khẳng định quá mức hay không.

## 16. Khi quyết định có vẻ hợp lý nhưng kết quả xấu

Đây là trường hợp quan trọng nhất để tránh outcome bias.

Quy trình phân tích:

1. Xác định decision point và kết quả.
2. Đóng băng góc nhìn tại thời điểm quyết định.
3. Liệt kê evidence thực sự được nhìn thấy.
4. Tái dựng mục tiêu, giả định và ràng buộc.
5. Liệt kê phương án khả thi khi đó.
6. So sánh risk mà người ra quyết định có thể nhận biết.
7. Kiểm tra authority và policy.
8. Xem feedback có đến đủ nhanh không.
9. Đánh giá quyết định có hợp lý theo chuẩn áp dụng lúc đó không.
10. Xác định điều kiện hệ thống nào cần thay đổi.

Một kết quả xấu vẫn có thể cho thấy một gap cần khắc phục: ví dụ decision process hợp lý nhưng telemetry quá chậm, policy tolerance không rõ hoặc fallback chưa được kiểm chứng.

## 17. Khi kết quả tốt nhưng quyết định có lỗ hổng

Kết quả tốt có thể che một quy trình mong manh:

- Operator bỏ qua approval nhưng thay đổi tình cờ thành công.
- Replica chưa được fence nhưng source tình cờ đã ngừng ghi.
- Một credential dùng chung không bị lộ trong lần này.
- Rollback thành công dù artifact không có provenance.
- Người trực gọi nhầm authority nhưng người đó vẫn đưa ra hướng đúng.

Không dùng kết quả tốt để hợp thức hóa hành vi vượt quyền hoặc bỏ qua safety gate. Phân tích điều kiện có thể tạo hậu quả nghiêm trọng trong lần sau, và sửa quy trình/guardrail.

## 18. Vai trò của runbook và policy trong decision review

Runbook là một phần của bối cảnh, không phải câu trả lời tự động cho mọi tình huống.

Kiểm tra:

- Phiên bản nào có hiệu lực?
- Người trực có thể truy cập không?
- Nội dung có rõ và đủ điều kiện tiên quyết?
- Runbook có phản ánh topology hiện tại?
- Có bước nào mâu thuẫn với policy hoặc service objective?
- Có điều kiện dừng và rollback?
- Ai sở hữu tài liệu và lần kiểm tra gần nhất?
- Có training/drill chứng minh người trực có thể dùng?

Nếu responder làm theo runbook gây lỗi, action có thể là sửa runbook, kiểm tra kỹ thuật và đào tạo; không chỉ nhắc cá nhân “cẩn thận hơn”.

## 19. Phân tích quyền hạn, escalation và decision latency

Một quyết định có thể chậm hoặc sai vì quyền hạn không rõ:

- IC không biết ai có quyền chấp nhận RPO exposure.
- Security authority không có deputy ngoài giờ.
- Business owner không được gọi tới bridge.
- Change approval yêu cầu công cụ đang bị outage.
- Người trực có quyền kỹ thuật nhưng không có quyền chấp nhận business impact.
- Nhiều authority cho ý kiến nhưng không ai chịu trách nhiệm quyết định cuối.

Đo thời gian từ lúc câu hỏi xuất hiện tới lúc có decision owner, approval và action. Tách thời gian chờ authority khỏi thời gian phân tích kỹ thuật. Không quy toàn bộ delay cho IC nếu escalation path thiếu người hoặc không có delegation.

## 20. Áp lực, fatigue và cognitive load

Con người ra quyết định trong điều kiện có giới hạn. Xem xét:

- Thời gian trực liên tục và số lần bị đánh thức.
- Nhiều alert/incident cùng lúc.
- Số kênh chat, dashboard và ticket phải theo dõi.
- Interruptions và handover không đầy đủ.
- Vai trò IC kiêm operator/technical lead.
- Áp lực business deadline hoặc executive attention.
- Sợ bị đánh giá khi escalte hoặc tuyên bố severity cao.
- Mức quen thuộc với service và runbook.

Không dùng fatigue như lời giải thích chung. Ghi dữ kiện cụ thể và xem tổ chức có thể thiết kế staffing, relief, role separation hoặc escalation tốt hơn không.

## 21. Phân tích giao diện và công cụ hỗ trợ quyết định

Công cụ có thể định hình điều người vận hành nhìn thấy:

- Dashboard chỉ hiển thị aggregate, che mất một tenant.
- Alert dùng từ “critical” nhưng không nêu business impact.
- UI hiển thị operation timeout dù backend đã hoàn tất.
- Runbook có nhiều bước nhưng không chỉ rõ precondition.
- Console cho phép chọn nhầm region/account.
- Automation không báo trạng thái idempotency.
- Approval system không cho biết deputy hoặc escalation path.
- Metrics có delay nhưng không hiển thị freshness.

Hãy hỏi: “Giao diện đã khiến điều gì dễ thấy hoặc khó thấy?” thay vì chỉ hỏi “người dùng đã nhấn nút nào?”

## 22. Phân tích phối hợp và shared situation awareness

Một cá nhân có thể đưa ra quyết định dựa trên thông tin đúng với workstream của họ nhưng thiếu thông tin từ nhóm khác.

Kiểm tra:

- Các workstream có cùng incident timeline không?
- Có owner tổng hợp trạng thái không?
- Decision log có được đọc lại?
- Technical lead có nói rõ uncertainty?
- Business owner có biết side effect?
- Data/Security authority có được gọi trước decision gate?
- Handover có truyền đủ context?
- Thông tin quan trọng có nằm trong một DM mà IC không thấy?

Đừng kết luận “team không phối hợp” nếu chưa xác định thông tin nào không được chia sẻ, qua kênh nào và do điều kiện gì.

## 23. Phân tích vendor/provider và thông tin bên ngoài

Trong sự cố cloud/SaaS, provider có thể cập nhật trạng thái chậm hoặc mô tả phạm vi khác với tenant thực tế.

Ghi:

- Provider status update được phát lúc nào và qua kênh nào.
- Người trong tổ chức có thể truy cập không.
- ETA là confirmed, estimate hay chưa có.
- Provider support có trả lời theo tenant/service cụ thể?
- Có nguồn telemetry độc lập nào đối chiếu?
- Quyết định nội bộ dựa trên lời hứa hay bằng chứng quan sát?
- Điều gì đã biết khi decision được đưa ra, và điều gì provider chỉ xác nhận sau?

Không đánh giá quyết định dựa trên postmortem của provider mà đội nội bộ chưa thể truy cập tại thời điểm incident.

## 24. Counterfactual: điều gì có thể làm quyết định khác đi?

Counterfactual hữu ích khi nó giúp xác định một thay đổi hệ thống có thể ngăn lặp lại.

Câu hỏi tốt:

- Nếu alert có freshness indicator, responder có thể nhận ra dashboard stale sớm hơn không?
- Nếu authority tree có deputy, decision latency có giảm không?
- Nếu runbook có fencing gate, liệu promotion có bị chặn cho tới khi source writer được xác minh?
- Nếu synthetic kiểm tra business transaction, nhóm có phát hiện impact sớm hơn không?
- Nếu có relief IC, handover có ít mất context hơn không?

Câu hỏi yếu:

- “Nếu responder thông minh hơn thì sao?”
- “Nếu họ biết root cause thì sao?”
- “Nếu mọi thứ hoạt động hoàn hảo thì sao?”

Counterfactual phải gắn với điều kiện có thể thay đổi và bằng chứng kiểm tra được.

## 25. Không nhầm phân tích quyết định với phân xử trách nhiệm

Decision review học hỏi cần có ranh giới với quy trình HR, legal, compliance hoặc security investigation khi những quy trình đó áp dụng.

- Không hứa bảo mật tuyệt đối nếu policy không cho phép.
- Không che giấu evidence hoặc bỏ qua nghĩa vụ báo cáo.
- Không dùng postmortem để suy đoán ý định.
- Nếu phát hiện dấu hiệu cố ý vi phạm, chuyển đúng quy trình chuyên môn.
- Giữ nguyên evidence và access control.
- Phân biệt kết luận kỹ thuật với kết luận về hành vi theo policy.
- Cho người liên quan cơ hội giải thích bối cảnh và sửa sai fact.

Just culture không đồng nghĩa không có accountability. Nó yêu cầu phản ứng tương xứng, dựa trên hành vi và điều kiện, phân biệt lỗi con người, hành vi rủi ro và vi phạm cố ý theo framework tổ chức đã chọn.

## 26. Một quy trình decision review có cấu trúc

### Bước 1 — Chọn decision point

Chọn quyết định ảnh hưởng đáng kể tới impact, recovery, data, security hoặc stakeholder. Tránh phân tích mọi thao tác nhỏ.

### Bước 2 — Xác định câu hỏi

Viết câu hỏi trung tính: “Với thông tin có lúc 09:22, lựa chọn failover được đánh giá như thế nào?” Không đặt câu hỏi dẫn dắt: “Vì sao nhóm failover sai?”

### Bước 3 — Đóng băng thời điểm

Ghi timestamp, timezone, vai trò và phạm vi. Xác định thông tin đã có trước và sau thời điểm đó.

### Bước 4 — Tái dựng situation model

Ghi mục tiêu, facts, assumptions, unknowns, confidence và những gì người tham gia tin là đúng.

### Bước 5 — Tái dựng lựa chọn

Liệt kê lựa chọn thực sự khả thi, quyền hạn, thời gian, precondition và hậu quả có thể nhận biết.

### Bước 6 — Đối chiếu policy và authority

Xác định quy trình/standard có hiệu lực, khả năng áp dụng và approval path.

### Bước 7 — Đánh giá decision process

Xem xét chất lượng evidence, trade-off, escalation, stop conditions và cách cập nhật khi có feedback.

### Bước 8 — Xác định system conditions

Tìm nguyên nhân khiến một quyết định có vẻ hợp lý hoặc khiến lựa chọn an toàn khó thực hiện.

### Bước 9 — Viết finding và mức độ chắc chắn

Tách fact, inference và unknown. Nêu evidence phản bác nếu có.

### Bước 10 — Tạo action và retest

Action phải thay đổi điều kiện quyết định, có owner, deadline, outcome và bằng chứng retest.

## 27. Ví dụ: quyết định failover với replication lag

**Bối cảnh giả định:** Region A gặp lỗi network/storage; Region B có asynchronous replica. RTO đang gần tới hạn. Dashboard cho thấy replication lag khoảng 45 giây, nhưng dữ liệu metric đã trễ hơn một phút. Source A không phản hồi từ operator network; chưa có bằng chứng chắc chắn rằng writer đã dừng.

### 27.1. Điều người ra quyết định có thể biết lúc đó

- External synthetic ở A báo lỗi.
- Region B health check thành công.
- Metric lag mới nhất không phản ánh trạng thái real-time.
- Provider chưa có ETA đáng tin.
- Runbook yêu cầu xác minh writer fencing trước promotion.
- RTO còn ít thời gian.
- Data authority có mặt nhưng cần thêm evidence.

### 27.2. Quyết định được đưa ra

IC yêu cầu Data team time-box xác minh writer/replication, trong lúc Infrastructure chuẩn bị target nhưng chưa chuyển write. Business owner được thông báo rằng RTO có nguy cơ vượt và failover có thể có data exposure. Sau checkpoint, authority quyết định tiếp tục chờ thêm một khoảng ngắn vì fencing chưa được chứng minh.

### 27.3. Kết quả sau đó

Source region mất hoàn toàn; RTO bị vượt. Điều tra sau đó cho thấy nếu failover sớm hơn, có thể giảm downtime nhưng cũng có nguy cơ split-brain và mất commit. Không thể kết luận chỉ từ kết quả rằng chờ là sai.

### 27.4. Phân tích công bằng

- Metric freshness không được hiển thị rõ.
- Runbook có yêu cầu fencing nhưng không chỉ ra cách kiểm chứng khi source unreachable.
- Authority và decision deadline được xác định.
- Có time-box và phương án chuẩn bị song song.
- Business owner đã được thông báo về RTO risk.
- System gap là thiếu một fencing verification path và telemetry đáng tin.

Action có thể là thêm fencing mechanism, cải thiện replication observability và diễn tập tình huống source unreachable. Không nên chỉ yêu cầu IC “quyết đoán hơn”.

## 28. Ví dụ: rollback bị trì hoãn do operation state không rõ

**Bối cảnh giả định:** Một deployment gây tăng 5xx. Pipeline UI báo timeout nhưng deployment controller vẫn có thể đang apply. Rollback ngay có nguy cơ tạo hai operation đồng thời.

### 28.1. Thông tin tại thời điểm quyết định

- User impact tăng.
- Pipeline run status không cập nhật.
- Cluster API phản hồi chậm.
- Một số pod đang chạy revision mới, số khác chưa rõ.
- Runbook yêu cầu xác minh operation ID trước retry.
- Release operator đang đợi platform owner xác nhận.

### 28.2. Phân tích

Việc chưa rollback ngay có thể hợp lý nếu nhóm đang tránh thao tác chồng lấn có thể làm trạng thái khó kiểm soát hơn. Tuy nhiên cần xem xét:

- Có thể dùng external synthetic hoặc runtime query nào để đánh giá?
- Có thể dừng rollout bằng một control độc lập không?
- Runbook có nêu cách xử lý timeout/unknown state?
- Có người đủ quyền xác minh operation?
- Trong lúc chờ, có mitigation khác như giảm traffic hoặc disable feature không?

Nếu không có phương án quan sát operation state, đó là khoảng trống tooling/runbook. Action không nên chỉ là “operator phản hồi nhanh hơn”.

## 29. Ví dụ: decision đúng theo thông tin lúc đó nhưng phát hiện security impact về sau

**Bối cảnh giả định:** Đội rotate credential của một worker để giảm nguy cơ compromise. Việc rotate làm một nhóm consumer không thể xác thực, khiến queue backlog tăng.

### 29.1. Điều đã biết

- Credential có dấu hiệu bất thường.
- Security authority yêu cầu revoke.
- Inventory chưa chỉ ra đầy đủ consumer đang dùng credential.
- Runbook rotation chưa có dependency map hoàn chỉnh.
- Backlog alert có nhưng ngưỡng phát hiện chậm.

### 29.2. Phân tích

Quyết định revoke có thể hợp lý để containment security risk, nhưng hậu quả vận hành cho thấy inventory và rotation sequencing chưa đủ. Không dùng backlog sau đó để kết luận Security đã chọn sai nếu exposure cần được containment ngay.

### 29.3. Cải tiến

- Credential-to-workload inventory.
- Staged rotation và validation.
- Consumer failover/identity readiness.
- Queue backlog alert và replay controls.
- Decision record tách security risk khỏi availability impact.

## 30. Ví dụ: quyết định tuân theo runbook nhưng runbook lỗi thời

**Bối cảnh giả định:** Runbook khuyên restart một node pool khi node pressure vượt ngưỡng. Sau khi platform được nâng cấp, restart đồng thời làm mất capacity vì autoscaler không còn đủ quota.

Phân tích cần xem:

- Phiên bản runbook nào được người trực truy cập?
- Runbook đã được review sau platform change chưa?
- Change owner có thông báo thay đổi quota/autoscaler?
- Có cảnh báo precondition hoặc capacity check không?
- Operator có cách biết quota đã cạn không?
- Quy trình có owner và review trigger không?

Nếu responder làm theo tài liệu đang được công bố, finding cần tập trung vào lifecycle quản lý runbook, change communication và guardrail. Việc tuân thủ không làm runbook trở nên đúng; nhưng runbook lỗi thời cũng không tự động chứng minh người trực bất cẩn.

## 31. Decision review report: cấu trúc đề xuất

Một báo cáo ngắn có thể gồm:

1. **Decision under review:** câu hỏi, timestamp, vai trò và phạm vi.
2. **Incident context:** impact, severity, service state và timeline liên quan.
3. **Information available then:** facts, accessible/observed evidence, unknowns.
4. **Situation model:** mục tiêu, giả định và nhận thức của người tham gia.
5. **Constraints:** time, workload, authority, policy, tools và dependencies.
6. **Options then:** phương án thực sự khả thi và trade-off.
7. **Decision process:** recommendation, approval, action và feedback.
8. **Outcome:** kết quả thực tế, tách khỏi đánh giá quy trình.
9. **Analysis:** yếu tố khiến quyết định có vẻ hợp lý hoặc làm lựa chọn an toàn khó thực hiện.
10. **Confidence/limitations:** evidence gap và kết luận chưa chắc chắn.
11. **Actions:** system improvement, owner, due date và retest.
12. **Review/approval:** người kiểm tra tính chính xác và người nhận action.

### 31.1. Ví dụ đoạn kết luận tốt

“Ở thời điểm 09:22, nhóm có external synthetic xác nhận impact tại Region A, health check Region B tốt và metric replication lag ước tính 45 giây nhưng đã trễ hơn một phút. Source writer chưa được chứng minh đã fence. Việc trì hoãn promotion để xác minh fencing phù hợp với gate trong runbook đang có và giảm nguy cơ split-brain; tuy nhiên RTO tiếp tục bị đe dọa. Runbook không cung cấp phương án fencing khi source unreachable, và dashboard không thể hiện freshness. Kết luận này có confidence trung bình vì thiếu audit event của source. Action tập trung vào fencing evidence và metric freshness; không kết luận rằng quyết định chờ là nguyên nhân duy nhất khiến RTO bị vượt.”

## 32. Từ finding sang cải tiến hệ thống

Finding nên mô tả điều kiện, không chỉ nhắc cá nhân làm khác đi.

| Finding | Action hệ thống | Bằng chứng retest |
| --- | --- | --- |
| Dashboard stale nhưng không báo freshness | Hiển thị last-updated và stale threshold | Drill khi telemetry bị trễ |
| IC không biết authority cho RPO | Decision-rights matrix và deputy tree | Tabletop authority escalation |
| Runbook fencing thiếu source-unreachable path | Bổ sung procedure và test | DR sandbox drill |
| Deployment timeout không rõ operation state | Operation ID/runtime query trong runbook | Deployment timeout simulation |
| Credential inventory thiếu consumer | Service identity inventory | Rotation drill |
| Alert không thể hiện business impact | Alert enrichment và synthetic | Detection drill |
| Một responder kiêm quá nhiều vai trò | Backup IC/role relief plan | Long-duration handover exercise |
| Approval tool không dùng được khi outage | Emergency approval record | Management-plane outage tabletop |

Action cần outcome đo được. “Nhắc mọi người cẩn thận” không chỉ ra thay đổi hệ thống nào sẽ giúp quyết định tốt hơn.

## 33. Theo dõi action và retest

Mỗi action cần:

- Finding và evidence gốc.
- System condition muốn thay đổi.
- Outcome và tiêu chí hoàn tất.
- Một accountable owner.
- Người phối hợp/approver.
- Due date hoặc trigger.
- Risk nếu trì hoãn.
- Retest scenario.
- Evidence cần thu.
- Kết quả retest và quyết định đóng.

Không đóng action chỉ vì tài liệu đã được sửa hoặc buổi training đã diễn ra. Cần chứng minh người vận hành có thể tìm thấy thông tin, sử dụng công cụ và đạt hành vi trong scenario tương ứng.

## 34. Chỉ số đánh giá chất lượng decision review

| Chỉ số | Mục đích | Giới hạn |
| --- | --- | --- |
| **Decision timeline coverage** | Tỷ lệ decision point trọng yếu được tái dựng | Không cần phân tích mọi thao tác nhỏ |
| **Evidence provenance completeness** | Nguồn và timestamp được ghi đầy đủ | Evidence có nguồn vẫn có thể stale |
| **Available/observed distinction** | Phân biệt thông tin tồn tại với thông tin đã thấy | Phỏng vấn có thể bị ảnh hưởng bởi memory |
| **Alternative feasibility coverage** | Lựa chọn được đánh giá theo khả năng thực tế | Không khuyến khích tạo quá nhiều giả thuyết |
| **Authority clarity** | Decision owner/delegation được xác định | Cần đối chiếu policy đúng thời điểm |
| **Decision review confidence** | Mức chắc chắn và limitation được nêu | Không dùng confidence để che evidence gap |
| **Action ownership completeness** | Finding có owner và deadline | Owner không đồng nghĩa action hiệu quả |
| **Retest pass rate** | Action cải thiện có hiệu quả | Scenario cần tương ứng finding |
| **Repeat decision failure mode** | Điều kiện tương tự có tái xuất hiện không | Cần điều chỉnh theo bối cảnh mới |
| **Time to decision evidence** | Thời gian thu thập decision context | Không đánh đổi độ chính xác để nhanh |
| **Runbook currency** | Tài liệu phản ánh topology/policy hiện tại | Cần test thao tác thực tế |

Không dùng số lượng quyết định bị phê bình làm KPI. Chương trình tốt tạo ra decision records rõ hơn, ít bất ngờ lặp lại và cải tiến có thể kiểm chứng.

## 35. Mẫu decision snapshot

~~~markdown
# Decision snapshot — <decision-id>

## Decision context
- Incident ID:
- Service / capability:
- Decision timestamp (UTC):
- Decision owner / role:
- Deadline:
- Impact at that time:

## What was available
- Alerts and timestamps:
- Metrics/logs/traces:
- Provider/customer information:
- Runbook/policy version:
- People/authority present:
- Information accessible but not observed:
- Information discovered later:

## Situation model
- Goal:
- Facts believed at the time:
- Assumptions:
- Unknowns:
- Confidence:
- Constraints and workload:

## Options considered
| Option | Feasible then? | Expected benefit | Known risk | Authority/precondition |
| --- | --- | --- | --- | --- |
| | | | | |

## Decision and feedback
- Chosen action:
- Rationale recorded:
- Approval/delegation:
- Operator:
- Expected result:
- Feedback received:
- Reassessment point:

## Analysis
- Why it made sense locally:
- What made safer options difficult:
- Outcome (separate from process):
- Evidence gaps/limitations:
- System conditions to improve:

## Actions
- Finding:
- Owner:
- Due date:
- Retest scenario:
- Evidence required:
~~~

## 36. Mẫu phỏng vấn decision review

~~~markdown
# Decision review interview notes

## Interview context
- Incident / decision ID:
- Participant role:
- Interviewer:
- Date / timezone:
- Relevant decision timestamp:

## Reconstructing the moment
- What were you trying to achieve?
- What did you see or hear at the time?
- Which sources did you trust, and why?
- What did you believe was happening?
- What was still unknown?
- What options did you consider?
- What made the selected option seem appropriate?
- What constraints affected your choice?
- Who did you consult or escalate to?
- What did you expect to happen?
- What feedback changed your understanding?

## Evidence to reconcile
- Alert/message/runbook/change IDs:
- Timeline artifacts:
- Memory that needs verification:
- Information discovered later:

## Follow-up
- What would have helped you decide?
- Which tool/process/authority was missing?
- What should the organization preserve or change?
- Additional evidence or participant:
~~~

## 37. Mẫu postmortem decision analysis

~~~markdown
# Decision analysis — <incident-id>

## Summary
- Service impact:
- Recovery outcome:
- Decision points reviewed:
- Confidence and limitations:

## Timeline
- Event timeline:
- Decision timeline:
- Evidence sources and timestamp quality:

## Decision point
- Question:
- Decision owner:
- Information available/accessible/observed:
- Information discovered later:
- Goals and constraints:
- Situation model and assumptions:
- Feasible options:
- Trade-offs:
- Authority and policy:
- Action and feedback:

## Analysis
- Why the decision made sense locally:
- Outcome bias/hindsight risk:
- System conditions:
- What remains unknown:
- Alternative interpretations:

## Improvements
| Finding | System change | Owner | Due date | Retest evidence |
| --- | --- | --- | --- | --- |
| | | | | |

## Review
- Participant fact check:
- Technical review:
- Action owners accepted:
- Publication/access classification:
~~~

## 38. Bài thực hành tổng hợp

### 38.1. Tình huống

Một dịch vụ API có lỗi tăng sau khi deploy. IC và technical lead quyết định rollback một phần traffic, nhưng rollout controller hiển thị trạng thái timeout. Nhóm chờ Platform xác minh operation ID trước khi rollback toàn bộ. Trong lúc chờ, error rate tiếp tục tăng và RTO bị vượt. Sau incident, trace cho thấy một migration đã làm một nhóm query chậm; metric migration chỉ xuất hiện trên dashboard Data mà IC không có quyền truy cập. Dữ liệu giả định:

- Alert đầu tiên ghi nhận 5xx ở một cohort.
- Dashboard tổng hợp toàn service chưa vượt threshold trong 4 phút đầu.
- Platform controller API trả timeout nhưng operation có thể vẫn chạy.
- Runbook yêu cầu xác minh operation state trước khi tạo rollback mới.
- Service owner đề nghị rollback ngay.
- Data owner không được gọi vào bridge trong 12 phút đầu.
- Khi điều tra sau sự cố, query trace và migration audit mới được liên kết.

### 38.2. Câu hỏi

1. Decision point nào cần được review?
2. Những thông tin nào đã observed, accessible nhưng chưa observed và discovered later?
3. Vì sao dashboard tổng hợp có thể khiến nhóm đánh giá impact thấp?
4. Việc chờ operation ID có thể hợp lý trong bối cảnh nào?
5. Những lựa chọn mitigation nào thực sự khả thi lúc đó?
6. Ai có thể đánh giá migration/data risk?
7. Có nên kết luận IC chậm trễ chỉ vì RTO bị vượt?
8. Runbook có thiếu cách xử lý khi controller timeout không?
9. Điều gì khiến query trace không đến IC kịp thời?
10. Viết một finding hệ thống và một action có thể retest.
11. Phân biệt decision quality với outcome.
12. Chọn ít nhất năm scenario DR để retest.

### 38.3. Gợi ý trả lời

**1.** Review quyết định đánh giá impact từ dashboard, quyết định chờ operation ID, quyết định rollback và quyết định không gọi Data owner sớm.

**2.** Observed: alert cohort và controller timeout; accessible nhưng chưa observed: dashboard Data nếu IC không có quyền; discovered later: query trace và migration audit đã liên kết sau incident.

**3.** Aggregate có thể che cohort lỗi nhỏ nhưng quan trọng; threshold toàn service không đại diện critical journey hoặc tenant.

**4.** Nếu controller operation có thể vẫn chạy, tạo rollback mới có thể gây hai operation chồng lấn và làm trạng thái khó kiểm soát. Cần xem có biện pháp giảm impact khác trong thời gian chờ không.

**5.** Dừng rollout, giảm traffic cohort, tắt feature nếu có flag, rollback theo cơ chế an toàn sau khi xác minh operation, hoặc chuyển degraded mode theo policy.

**6.** Data owner/DBA phân tích query/migration; service owner xác nhận business impact; IC điều phối. Cần gọi Data owner sớm khi có dấu hiệu data path/query degradation.

**7.** Không. RTO vượt là outcome; cần đánh giá evidence, options, authority, time pressure và feedback tại từng decision point.

**8.** Nếu runbook không chỉ ra cách xác minh operation khi API timeout, đó là gap cần bổ sung và diễn tập.

**9.** Dashboard Data có access boundary, alert không enrich service impact hoặc workstream chưa được gọi; cần kiểm chứng bằng permission và communication timeline.

**10.** Finding: “IC không có quyền truy cập metric migration/query latency và alert không nêu cohort impact, khiến Data signal không đến decision point.” Action: “Bổ sung service-level alert enrichment và read-only incident access cho Data dashboard; retest bằng scenario có dashboard aggregate dưới threshold nhưng một cohort lỗi.”

**11.** Decision quality xem nhóm đã dùng thông tin có thể truy cập, tuân thủ gate và cân nhắc phương án ra sao; outcome là RTO bị vượt và query chậm được xác nhận về sau.

**12.** Ví dụ DR-02, DR-05, DR-08, DR-14, DR-20, DR-27 và DR-33.

### 38.4. Tiêu chí đạt

Người học đạt khi:

- Dựng được decision timeline và tách observed với discovered later.
- Không dùng root cause biết sau để giả định responder đã biết trước.
- Đánh giá lựa chọn theo feasibility, authority, time và risk.
- Nhận diện gap ở dashboard, access, alert và runbook.
- Không đánh giá decision chỉ theo RTO outcome.
- Viết finding có evidence, action owner và retest.
- Phân biệt hành vi cá nhân với điều kiện hệ thống.

## 39. Ma trận diễn tập decision review

Các scenario dưới đây dùng để luyện cách tái dựng bối cảnh. Có thể thực hiện bằng tabletop, transcript review hoặc simulation; bảo vệ dữ liệu và danh tính theo policy. Không dùng scenario để gán lỗi cá nhân.

| ID | Kịch bản | Năng lực cần kiểm chứng |
| --- | --- | --- |
| **DR01** | Alert cohort báo lỗi nhưng aggregate dashboard vẫn xanh | Phân biệt available, observed và scope |
| **DR02** | Metric replication lag stale trước failover | Tái dựng freshness và uncertainty |
| **DR03** | Người trực làm theo runbook cũ gây side effect | Đánh giá policy version và runbook lifecycle |
| **DR04** | IC chờ approval trong khi RTO gần vượt | Phân tích authority path và decision latency |
| **DR05** | Dashboard chỉ có quyền cho một workstream | Phân tích accessible vs observed |
| **DR06** | Operator restart service khi chưa có drain signal | Xem runbook, tooling và decision context |
| **DR07** | Một decision có kết quả tốt dù bỏ qua approval | Phân biệt process quality với outcome |
| **DR08** | Rollback bị trì hoãn do deployment state timeout | Đánh giá lựa chọn thực sự và operation visibility |
| **DR09** | Provider ETA thay đổi sau quyết định | Tách information available then với later update |
| **DR10** | IC nhận nhiều alert đồng thời | Phân tích cognitive load và role overload |
| **DR11** | Data authority không có deputy ngoài giờ | Đánh giá delegation và escalation design |
| **DR12** | Security yêu cầu revoke credential ngay | Phân tích security urgency và operational side effects |
| **DR13** | Responder không gọi architect trong incident | Xem SME criteria và authority, tránh hindsight |
| **DR14** | External synthetic và internal dashboard mâu thuẫn | Quản lý conflicting evidence |
| **DR15** | Root cause chỉ được tìm thấy sau khi khôi phục trace | Không đưa hindsight knowledge vào decision snapshot |
| **DR16** | Technical lead có giả thuyết đúng nhưng evidence yếu | Phân biệt hypothesis và fact |
| **DR17** | Incident commander chọn read-only thay vì failover | Phân tích mục tiêu và trade-off |
| **DR18** | Hai nhóm có hai timeline khác nhau | Reconcile timestamps và shared situation awareness |
| **DR19** | Người tham gia không nhớ một thao tác | Phân biệt memory gap với evidence gap |
| **DR20** | Runbook yêu cầu bước không thể thực hiện khi control plane lỗi | Đánh giá practical fit |
| **DR21** | Một thao tác ngoài runbook giúp phục hồi | Xem authority, reasoning và system conditions |
| **DR22** | Handover bỏ sót một unknown quan trọng | Đánh giá context transfer |
| **DR23** | Metric được phát nhưng không có alert | Phân biệt available và actionable |
| **DR24** | Người ra quyết định bị pressure từ executive | Xem incentives, role clarity và escalation |
| **DR25** | Một giả thuyết đầu tiên chi phối điều tra | Nhận diện anchoring/confirmation bias |
| **DR26** | Một quyết định an toàn có kết quả xấu | Tách decision quality và outcome |
| **DR27** | Một quyết định rủi ro có kết quả tốt | Không dùng may mắn để hợp thức hóa process |
| **DR28** | IC kiêm operator và communications lead | Đánh giá workload/role separation |
| **DR29** | Alert không có business context | Xem cách thông tin định hình priority |
| **DR30** | Source writer không thể quan sát khi regional partition | Đánh giá uncertainty và feasible options |
| **DR31** | Change record có timestamp lệch timezone | Tái dựng timeline có uncertainty |
| **DR32** | Provider xác nhận nguyên nhân sau incident | Không dùng provider postmortem làm kiến thức sẵn có |
| **DR33** | Runbook và policy mâu thuẫn | Xem governance và escalation |
| **DR34** | Một nhóm giữ evidence trong DM riêng | Đánh giá information sharing và coordination |
| **DR35** | Người trực có quyền thao tác nhưng không có quyền risk acceptance | Phân biệt execution authority và decision authority |
| **DR36** | Một hành động không có stop condition | Đánh giá guardrail và expected feedback |
| **DR37** | Người phỏng vấn hỏi câu dẫn dắt | Thực hành phỏng vấn không đổ lỗi |
| **DR38** | Memory khác với audit log | Đối chiếu evidence mà không kết luận vội |
| **DR39** | Runbook tuân thủ nhưng không phù hợp topology mới | Phân tích change communication và document ownership |
| **DR40** | Một incident có nhiều quyết định nối tiếp | Xây dựng decision timeline |
| **DR41** | Một risk acceptance bị hiểu là approval kỹ thuật | Phân biệt loại quyết định và authority |
| **DR42** | Responder không biết thông tin tồn tại ở dashboard khác | Đánh giá discoverability và access design |
| **DR43** | Một action sau postmortem chỉ yêu cầu “đào tạo thêm” | Chuyển finding thành system action có retest |
| **DR44** | Một decision review kết luận với confidence thấp | Ghi limitations và alternative interpretations |
| **DR45** | Retest sau khi cải thiện alert/runbook/authority | Xác minh điều kiện quyết định đã thay đổi |

### 39.1. Bằng chứng cần lưu

- Decision ID, incident ID, scenario và timestamp.
- Event timeline và decision timeline.
- Evidence source, freshness, access và observed status.
- Facts, assumptions, unknowns và confidence.
- Mục tiêu, constraints, authority và lựa chọn thực tế.
- Trade-off, action, feedback và outcome.
- Interview notes đã được kiểm tra fact.
- Finding, system condition, owner và due date.
- Retest scenario, result và evidence.

## 40. Checklist decision review

### Trước khi phân tích

- [ ] Xác định decision point và câu hỏi trung tính.
- [ ] Bảo toàn timeline, logs, alert, message và runbook version.
- [ ] Xác định người tham gia và vai trò tại thời điểm đó.
- [ ] Phân biệt event timeline và decision timeline.
- [ ] Xác định timezone, clock skew và khoảng trống evidence.

### Tái dựng bối cảnh

- [ ] Tách available, accessible, observed/known và discovered later.
- [ ] Ghi facts, assumptions, unknowns và confidence.
- [ ] Ghi mục tiêu, trade-off, deadline và workload.
- [ ] Xác định quyền hạn, policy và escalation path.
- [ ] Liệt kê lựa chọn thực sự khả thi lúc đó.
- [ ] Không dùng hindsight knowledge để đánh giá nhận thức trước đó.
- [ ] Xem xét tool, interface, runbook và shared dependencies.

### Phỏng vấn và kết luận

- [ ] Dùng câu hỏi mở, không dẫn dắt hoặc quy kết.
- [ ] Phân biệt memory, artifact và retrospective interpretation.
- [ ] Ghi evidence phản bác và alternative explanations.
- [ ] Đánh giá process quality tách khỏi outcome.
- [ ] Ghi confidence và limitations.
- [ ] Không suy đoán động cơ hoặc tính cách.
- [ ] Chuyển dấu hiệu vi phạm cần điều tra sang quy trình phù hợp.

### Cải tiến và retest

- [ ] Finding mô tả system condition có evidence.
- [ ] Action có outcome, owner, deadline và risk.
- [ ] Retest chứng minh điều kiện quyết định đã thay đổi.
- [ ] Runbook, alert, access, authority hoặc tooling được cập nhật có owner.
- [ ] Handover và review action có read-back/ACK.
- [ ] Evidence và interview notes được bảo vệ theo policy.

## Tổng kết

Phân tích vì sao quyết định lúc đó có vẻ hợp lý đòi hỏi tái dựng bối cảnh trước khi đánh giá kết quả. Người phân tích cần biết người ra quyết định đã thấy gì, có thể truy cập gì, tin điều gì, đang cố bảo vệ mục tiêu nào và chịu ràng buộc nào. Thông tin chỉ được tìm thấy sau incident phải được giữ riêng để tránh hindsight bias; kết quả tốt/xấu cũng phải được tách khỏi chất lượng quy trình quyết định.

Một decision review có giá trị nối **decision point → information available/observed → situation model → constraints and feasible options → authority and trade-offs → action and feedback → system conditions → improvement and retest**. Phân tích không nhằm miễn trừ trách nhiệm hoặc tìm người để quy lỗi. Nó nhằm hiểu cách hệ thống định hình quyết định, nhận diện cả những lựa chọn hợp lý lẫn khoảng trống kiểm soát, và thay đổi công cụ, quy trình, quyền hạn cùng môi trường làm việc để lần ứng phó tiếp theo an toàn và hiệu quả hơn.

