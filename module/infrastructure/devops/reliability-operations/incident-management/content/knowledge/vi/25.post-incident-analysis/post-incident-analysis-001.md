# Mục đích của postmortem và tiêu chí cần tổ chức

Một sự cố thanh toán kéo dài 24 phút. Đội trực đã chuyển traffic, tắt một feature flag và phục hồi luồng giao dịch mới. Dashboard sau đó xanh trở lại. Nhưng vẫn còn giao dịch timeout chưa rõ trạng thái, một nhóm khách hàng bị tính phí hai lần và đội hỗ trợ nhận nhiều yêu cầu mà không biết cách đối soát. Nếu chỉ ghi “đã rollback và dịch vụ hoạt động bình thường”, tổ chức sẽ bỏ lỡ những điều quan trọng nhất: vì sao thay đổi gây tác động, vì sao hệ thống không phát hiện sớm, quyết định ứng phó nào có hiệu quả, phần dữ liệu nào còn rủi ro và cần cải tiến điều gì để lần sau giảm thiệt hại.

**Postmortem** là hoạt động phân tích có cấu trúc sau incident nhằm tái dựng điều đã xảy ra, hiểu các điều kiện và cơ chế dẫn tới tác động, đánh giá khả năng phát hiện/ứng phó/phục hồi, rồi chuyển bài học thành hành động có người sở hữu và có thể kiểm chứng. Nó tạo ra hiểu biết dùng chung để cải thiện độ tin cậy của dịch vụ và cách tổ chức vận hành.

Bài **“Mục đích của postmortem và tiêu chí cần tổ chức”** thuộc chương **Phân tích sau sự cố**, module **DEVOPS_INCIDENT_MANAGEMENT**. Bài giải thích postmortem phục vụ mục tiêu gì, khác gì với điều tra lỗi hoặc đánh giá hiệu suất cá nhân, khi nào cần tổ chức một buổi review chính thức, khi nào có thể dùng lightweight review, ai cần tham gia, cần chuẩn bị bằng chứng gì và đầu ra nào giúp tổ chức học được từ sự cố.

> **Nguyên tắc:** Tổ chức postmortem vì có điều cần học và cải thiện, không phải để tìm người chịu lỗi. Chọn mức độ phân tích tương xứng với tác động, độ phức tạp, rủi ro tái diễn và giá trị học hỏi. Mọi kết luận cần phân biệt dữ kiện, giả thuyết và điều chưa biết.

Các mốc thời gian, ngưỡng, cấp độ sự cố và vai trò trong ví dụ chỉ nhằm minh họa. Tổ chức phải dùng chính sách severity, SLO, nghĩa vụ pháp lý, bảo mật và quy trình nội bộ của mình. Không có một ngưỡng SEV hoặc thời lượng postmortem chung cho mọi hệ thống.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích mục đích của postmortem và giá trị của việc học sau incident đối với reliability.
2. Phân biệt postmortem với incident report, root cause analysis, troubleshooting, audit và đánh giá hiệu suất cá nhân.
3. Xác định incident, near miss và control failure nào cần postmortem đầy đủ, review rút gọn hoặc ghi nhận thường lệ.
4. Áp dụng tiêu chí dựa trên tác động người dùng, dữ liệu, bảo mật, thời gian, độ phức tạp, tái diễn và khả năng phát hiện.
5. Nhận diện các trường hợp cần review bắt buộc theo chính sách hoặc nghĩa vụ bên ngoài.
6. Giải thích cách tiếp cận blameless và tạo môi trường trao đổi an toàn, có trách nhiệm.
7. Chuẩn bị timeline, telemetry, change records, customer impact và các bằng chứng liên quan.
8. Xác định thành phần tham gia, vai trò facilitator, scribe, service owner và action owner.
9. Tổ chức buổi postmortem có cấu trúc và chuyển kết quả thành action items có thể kiểm chứng.
10. Theo dõi việc thực hiện, đánh giá hiệu quả và cập nhật runbook, control, training hoặc kiến trúc.

## 2. Postmortem là gì?

Postmortem là một cuộc xem xét sau sự cố có mục tiêu học hỏi. Đội tái dựng bối cảnh, diễn biến, tác động và phản ứng để hiểu hệ thống đã hoạt động như thế nào trong điều kiện thực tế.

Một postmortem tốt trả lời được:
- Người dùng và hoạt động kinh doanh nào bị ảnh hưởng?
- Sự cố bắt đầu và kết thúc khi nào, theo định nghĩa nào?
- Hệ thống hoặc thay đổi nào góp phần tạo ra triệu chứng?
- Đội phát hiện sự cố bằng tín hiệu nào? Tín hiệu nào thiếu hoặc đến muộn?
- Các quyết định ứng phó được đưa ra dựa trên thông tin gì?
- Mitigation nào giúp giảm tác động, mitigation nào không hiệu quả hoặc tạo side effect?
- Vì sao phục hồi mất thời gian như vậy?
- Dữ liệu, giao dịch, bảo mật hoặc khách hàng còn vấn đề gì?
- Kiểm soát nào hoạt động tốt, kiểm soát nào có khoảng trống?
- Cần thay đổi điều gì, ai sở hữu và làm sao biết thay đổi có hiệu quả?

Postmortem không nhất thiết phải tìm được một nguyên nhân duy nhất. Sự cố phân tán thường hình thành từ nhiều điều kiện cùng lúc: thay đổi, cấu hình, tải, phụ thuộc, dữ liệu, telemetry, quyền hạn và quyết định vận hành. Mục tiêu là hiểu cơ chế đủ tốt để cải thiện hệ thống.

### 2.1. Postmortem không chỉ dành cho lỗi code

Có thể học từ:
- Release hoặc config change gây regression.
- Provider/network/database outage.
- Capacity exhaustion hoặc traffic spike.
- Data corruption, duplicate hoặc mất giao dịch.
- Security incident và quyền truy cập bất thường.
- Alerting, monitoring hoặc escalation failure.
- Failover, backup/restore hoặc disaster recovery.
- Queue backlog, retry storm hoặc scheduled job.
- Incident kéo dài vì coordination, handoff hoặc communication.
- Near miss: sự cố suýt xảy ra nhưng được ngăn trước khi gây tác động lớn.

### 2.2. Khi không có một root cause duy nhất

Có thể kết thúc phân tích bằng một tập cơ chế và điều kiện góp phần được hỗ trợ bởi evidence. Ví dụ:
- Config mới tăng retry.
- Provider latency tăng trong cùng khoảng thời gian.
- Dashboard không phân đoạn theo provider.
- Circuit breaker chưa kích hoạt vì ngưỡng dựa trên HTTP error.
- Đội trực thử thêm timeout trước khi xác minh thay đổi đầu tiên.

Không cần ép tất cả thành một câu “root cause”. Một mô hình nguyên nhân có nhiều nhánh thường chính xác và hữu ích hơn.

## 3. Mục đích của postmortem

### 3.1. Hiểu tác động thực tế

Dashboard của service không phải lúc nào cũng thể hiện đầy đủ hậu quả. Postmortem cần nhìn cả:
- Người dùng không thể hoàn tất hành trình.
- Giao dịch thành công một phần hoặc trạng thái UNKNOWN.
- Dữ liệu sai, duplicate, missing hoặc không nhất quán.
- Khách hàng phải thử lại hoặc liên hệ hỗ trợ.
- Nhóm nội bộ bị gián đoạn công việc.
- Chi phí vận hành, doanh thu hoặc nghĩa vụ dịch vụ bị ảnh hưởng.
- Rủi ro bảo mật, quyền riêng tư hoặc tuân thủ.

Đo tác động bằng định nghĩa rõ ràng: số user/tenant/giao dịch, vùng, thời gian, tỷ lệ và mẫu số. Nếu số liệu chưa chắc chắn, ghi khoảng ước tính và nguồn dữ liệu.

### 3.2. Hiểu cơ chế và điều kiện góp phần

Postmortem tìm cách giải thích:
- Điều gì đã xảy ra trong hệ thống?
- Tại sao điều kiện đó có thể tồn tại?
- Những lớp bảo vệ nào đã ngăn, phát hiện hoặc không phát hiện?
- Những thay đổi và quyết định nào làm tác động tăng hoặc giảm?
- Yếu tố nào nằm ngoài quyền kiểm soát của đội?

Mục tiêu không phải tạo một câu chuyện đơn giản mà là một mô hình có thể được kiểm tra và dùng để cải tiến.

### 3.3. Cải thiện phát hiện và ứng phó

Đánh giá:
- Alert có đúng triệu chứng và mức độ ưu tiên?
- On-call có đủ context và runbook?
- Severity có được phân cấp đúng?
- Incident Commander có được chỉ định kịp thời?
- Các nhóm có ownership và kênh liên lạc rõ?
- Thông tin cập nhật có chính xác và đúng nhịp?
- Mitigation có được kiểm chứng sau khi thực hiện?
- Handoff và residual work có owner?

### 3.4. Tăng khả năng phục hồi

Một postmortem cần cải thiện khả năng:
- Giảm blast radius.
- Phát hiện regression sớm.
- Dừng thay đổi nguy hiểm.
- Rollback hoặc fix-forward an toàn.
- Bảo vệ dữ liệu và xử lý trạng thái UNKNOWN.
- Khôi phục dịch vụ theo bằng chứng.
- Tiếp tục vận hành khi một dependency không sẵn sàng.

### 3.5. Chuyển bài học thành thay đổi có thể đo

Đầu ra không chỉ là tài liệu. Có thể là:
- Code/config/pipeline guardrail.
- Alert, SLI hoặc synthetic check.
- Runbook hoặc decision tree.
- Quyền hạn/preauthorization.
- Dependency/capacity architecture.
- Test, chaos exercise hoặc tabletop.
- Quy trình support, data reconciliation hoặc customer communication.
- Training/onboarding và ownership update.

Một action item chỉ có giá trị khi có owner, deadline hoặc checkpoint, tiêu chí hoàn thành và bằng chứng hiệu lực.

## 4. Postmortem khác gì các hoạt động khác?

Các hoạt động có thể dùng chung evidence nhưng trả lời những câu hỏi khác nhau.

| Hoạt động | Câu hỏi chính | Đầu ra thường có |
|---|---|---|
| **Incident report** | Chuyện gì đã xảy ra và tác động là gì? | Tóm tắt, timeline, trạng thái, thông báo |
| **Postmortem** | Hệ thống và tổ chức có thể học gì để giảm tái diễn/tác động? | Phân tích, contributing factors, action items |
| **Root cause analysis (RCA)** | Cơ chế hoặc chuỗi nguyên nhân nào dẫn tới failure? | Causal model/hypotheses và evidence |
| **Troubleshooting** | Làm sao khôi phục dịch vụ ngay bây giờ? | Chẩn đoán và thao tác mitigation |
| **Audit/compliance review** | Quy trình/kiểm soát có đáp ứng yêu cầu? | Findings, evidence, compliance actions |
| **Performance review** | Một cá nhân thực hiện công việc ra sao? | Phản hồi/quản lý nhân sự riêng biệt |

RCA có thể là một phần của postmortem, nhưng postmortem rộng hơn: nó còn xem xét phát hiện, tác động, response, coordination, recovery và cải tiến.

### 4.1. Postmortem không phải buổi tìm người chịu lỗi

Không dùng postmortem để:
- Bêu tên người thao tác.
- Đánh giá năng lực cá nhân dựa trên kết quả trong tình huống thiếu thông tin.
- Ép người tham gia nhận lỗi.
- Tìm một cá nhân để giải thích cho một lỗi hệ thống.
- Thay thế quy trình HR, security investigation hoặc xử lý hành vi cố ý.

Nếu có dấu hiệu vi phạm cố ý, gian lận hoặc vấn đề nhân sự, xử lý theo quy trình riêng và giữ ranh giới rõ. Postmortem reliability vẫn cần hiểu điều kiện kỹ thuật/vận hành đã cho phép sự cố xảy ra, trong phạm vi phù hợp và an toàn.

## 5. Tiêu chí quyết định có cần tổ chức postmortem

Không phải mọi alert hoặc lỗi nhỏ đều cần một cuộc họp postmortem đầy đủ. Cần một cơ chế quyết định nhất quán, minh bạch và tương xứng.

### 5.1. Các yếu tố nên xem xét

- **Severity:** mức độ ảnh hưởng theo chính sách SEV.
- **Customer impact:** số người dùng/tenant, hành trình và thời gian bị ảnh hưởng.
- **Business impact:** giao dịch, doanh thu, vận hành hoặc cam kết dịch vụ.
- **Data integrity:** mất, sai, duplicate, exposure hoặc trạng thái không rõ.
- **Security/privacy:** truy cập trái phép, credential, dữ liệu nhạy cảm hoặc kiểm soát bảo mật.
- **Duration:** thời gian từ impact start tới mitigation/restoration.
- **Recurrence:** sự cố lặp lại hoặc cùng failure mode xuất hiện ở nhiều service.
- **Response complexity:** nhiều đội, nhiều thay đổi, quyết định khó hoặc handoff phức tạp.
- **Detection/recovery gap:** phát hiện muộn, alert không hoạt động, rollback khó.
- **Near miss:** có nguy cơ cao nhưng tình cờ được ngăn.
- **Learning value:** có bài học áp dụng cho nhiều dịch vụ hoặc control chung.
- **External obligation:** yêu cầu pháp lý, hợp đồng, regulator, security policy hoặc khách hàng.

### 5.2. Severity là tín hiệu quan trọng, không phải tiêu chí duy nhất

Một incident SEV1/SEV2 thường cần postmortem theo policy. Tuy nhiên:
- Một SEV thấp nhưng gây mất dữ liệu có thể cần phân tích đầy đủ.
- Một security incident nhỏ về số lượng user vẫn có thể phải review bắt buộc.
- Một near miss có blast radius tiềm tàng rất lớn có thể đáng tổ chức review.
- Nhiều SEV thấp cùng failure mode có thể cho thấy control gap hệ thống.
- Một alert false positive đã được xử lý đúng, không có impact và không có bài học mới có thể chỉ cần ghi nhận nhẹ.

Không tự suy ra tiêu chí chính thức của tổ chức từ tên SEV; dùng severity policy thực tế.

## 6. Ma trận chọn mức review

Có thể dùng ba mức để tổ chức effort phù hợp. Tên và ngưỡng cần được điều chỉnh theo policy nội bộ.

| Mức review | Khi nào phù hợp | Cách thực hiện |
|---|---|---|
| **Full postmortem** | Tác động lớn, dữ liệu/bảo mật, incident phức tạp, tái diễn, recovery gap hoặc bắt buộc theo policy | Facilitator, evidence pack, buổi review, report và action tracking |
| **Lightweight review** | Tác động giới hạn nhưng có learning, response gap nhỏ hoặc near miss cần ghi lại | Review ngắn, timeline, finding và một số action có owner |
| **Routine record** | Không có impact đáng kể, xử lý theo runbook, không có control gap/learning mới | Ghi incident record, lý do không cần review sâu và link evidence |

### 6.1. Full postmortem

Nên chọn khi có một hoặc nhiều dấu hiệu:
- Incident severity cao theo policy.
- Nhiều user/tenant hoặc hành trình trọng yếu bị gián đoạn.
- Mất/sai/duplicate dữ liệu hoặc trạng thái giao dịch không rõ.
- Security/privacy impact hoặc nghi ngờ exposure.
- Incident kéo dài hoặc thời gian phát hiện/khôi phục vượt mục tiêu.
- Nhiều service/dependency/đội tham gia.
- Có nhiều mitigation hoặc change stacking.
- Rollback/failover/restore không diễn ra như dự kiến.
- Sự cố tái diễn sau một action item trước đó.
- Có yêu cầu hợp đồng, pháp lý, regulator hoặc executive review.

### 6.2. Lightweight review

Có thể phù hợp khi:
- Tác động nhỏ và được giới hạn nhanh.
- Một alert phát hiện đúng nhưng runbook thiếu một bước.
- Near miss có cơ chế đơn giản, dễ mô tả.
- Incident không nghiêm trọng nhưng lặp lại nhiều lần.
- Có một cải tiến cụ thể có thể thực hiện mà không cần buổi họp lớn.

Lightweight không có nghĩa bỏ evidence hoặc trách nhiệm. Vẫn ghi điều gì xảy ra, vì sao đáng học, hành động nào cần làm và ai sở hữu.

### 6.3. Routine record

Có thể không tổ chức postmortem riêng khi:
- Không có customer/business/data/security impact.
- Alert false positive được xác nhận và không phản ánh control gap đáng kể.
- Một transient failure tự hồi phục theo thiết kế, có telemetry đủ và không cần thay đổi.
- Xử lý thường lệ theo runbook, không có quyết định bất thường hoặc learning mới.
- Không có yêu cầu bắt buộc khác.

Ghi lý do lựa chọn mức review để quyết định có thể được hiểu lại sau này. Nếu pattern lặp lại, tổng hợp nhiều routine records để xem xét theo cụm.
## 7. Các tiêu chí cần tổ chức review bắt buộc

Ngoài severity, một số điều kiện nên kích hoạt review chính thức bất kể số lượng user bị ảnh hưởng. Đây là các tiêu chí cần được đối chiếu với policy tổ chức.

### 7.1. Dữ liệu và giao dịch

- Mất, sai, duplicate hoặc lộ dữ liệu.
- Giao dịch ở trạng thái UNKNOWN mà không thể xác định kết quả ngay.
- Reconciliation hoặc restore phải thực hiện thủ công.
- Migration, replay hoặc recovery tạo side effect ngoài dự kiến.
- Có nguy cơ ảnh hưởng tính toàn vẹn của ledger, billing, order hoặc entitlement.

### 7.2. Bảo mật và quyền riêng tư

- Truy cập trái phép hoặc nghi ngờ credential/token bị lộ.
- IAM/WAF/firewall/security control bị tắt hoặc bypass.
- Dữ liệu nhạy cảm có thể đã bị truy cập hoặc gửi sai nơi.
- Break-glass/elevated access không được kiểm soát hoặc không có audit.
- Security response cần phối hợp nhiều đội hoặc có nghĩa vụ thông báo.

Security incident có thể cần một investigation bảo mật riêng với quyền truy cập hạn chế. Postmortem reliability cần phối hợp theo phạm vi được phép và không sao chép secret, exploit detail hoặc PII vào tài liệu phổ thông.

### 7.3. Kiểm soát và recovery failure

- Backup/restore hoặc disaster recovery test/operation thất bại.
- Rollback không an toàn, không khả dụng hoặc gây thêm tác động.
- Failover có nguy cơ split-brain hoặc data loss.
- Monitoring/alerting quan trọng bị thiếu hoặc không hoạt động.
- Một change control bị bypass hoặc enforcement không như thiết kế.
- Runbook sai, lỗi thời hoặc không có owner.
- Một action item cũ đã đóng nhưng failure mode tái diễn.

### 7.4. Near miss và rủi ro tiềm tàng

Near miss đáng review khi:
- Blast radius tiềm tàng lớn.
- Một hành động thủ công hoặc tình cờ ngăn data loss/security exposure.
- Canary/guardrail phát hiện ở phút cuối.
- Một dependency hoặc vùng khác suýt bị ảnh hưởng.
- Cùng một điều kiện đã xuất hiện nhiều lần.
- Kết quả tốt phụ thuộc may mắn, không phải control có chủ đích.

Near miss là nguồn học hỏi có giá trị. Không đợi người dùng bị thiệt hại mới cải tiến.

## 8. Decision tree: chọn mức postmortem

~~~mermaid
flowchart TD
    A["Incident, near miss hoặc control failure"] --> B{"Có yêu cầu bắt buộc theo policy, pháp lý hoặc security?"}
    B -- "Có" --> C["Full review theo yêu cầu"]
    B -- "Không" --> D{"Có data/security impact hoặc rủi ro integrity?"}
    D -- "Có" --> C
    D -- "Không" --> E{"Severity/impact/recurrence/recovery gap lớn?"}
    E -- "Có" --> C
    E -- "Không" --> F{"Có bài học cụ thể hoặc near miss đáng kể?"}
    F -- "Có" --> G["Lightweight review"]
    F -- "Không" --> H["Routine record và lý do"]
    C --> I["Evidence, facilitator, participants, report"]
    G --> J["Timeline, finding, owner và action"]
    H --> K["Theo dõi pattern và tổng hợp định kỳ"]
~~~

### 8.1. Dùng ma trận thay vì cộng điểm máy móc

Có thể dùng ma trận để chuẩn hóa quyết định, nhưng không nên để một điểm số thấp bù cho yếu tố critical như data loss hoặc security exposure. Một tiêu chí bắt buộc phải có quyền override mức review.

### 8.2. Ghi lại quyết định

Incident record nên ghi:
- Mức review được chọn.
- Người/role quyết định.
- Tiêu chí áp dụng.
- Các unknowns còn tồn.
- Lý do không tổ chức full postmortem nếu incident có một số dấu hiệu đáng chú ý.
- Thời điểm xem xét lại nếu có thêm bằng chứng.

### 8.3. Nhiều incident nhỏ có thể cần một review chung

Nếu một failure mode tạo ra nhiều incident nhỏ, review từng incident riêng có thể che mất pattern. Có thể tổ chức:
- Trend review theo tuần/tháng.
- Review theo service/dependency.
- Thematic review theo failure mode.
- Review sau chuỗi near miss.
- Reliability review theo control family.

Ví dụ 12 lần alert timeout ngắn trong tháng có thể không cần 12 full postmortems, nhưng cần một review chung về retry, capacity, provider behavior và alert thresholds.

## 9. Khi nào nên tổ chức postmortem?

Thời điểm tổ chức cần cân bằng giữa tính kịp thời và khả năng có đủ bằng chứng.

### 9.1. Không tổ chức khi đội còn đang khôi phục

Trong lúc incident đang active:
- Ưu tiên containment, service restoration và data safety.
- Scribe vẫn ghi timeline/decision/change log.
- Không kéo toàn bộ responders vào buổi phân tích dài.
- Chỉ thu thập evidence không làm ảnh hưởng việc ứng phó.
- Ghi lại câu hỏi cần điều tra sau.

Postmortem không thay thế Incident Command và không được làm chậm mitigation.

### 9.2. Chờ đủ ổn định để phân tích, không chờ mọi việc đóng hết

Có thể bắt đầu chuẩn bị sau khi:
- Incident đã mitigated/restored theo scope hoặc đã có quyết định chuyển trạng thái.
- Người tham gia chính không còn phải trực tiếp điều phối mitigation.
- Evidence quan trọng đã được bảo toàn.
- Có thể phân biệt các việc còn tồn và giao owner.
- Facilitator có thể tổ chức review mà không ảnh hưởng response.

Không nhất thiết phải chờ mọi ticket, giao dịch pending hoặc customer case đóng xong. Những residuals đó cần được ghi và có owner.

### 9.3. Thời hạn nên được quy định trong policy

Tổ chức có thể đặt SLA nội bộ, ví dụ:
- Chỉ định facilitator và mức review ngay khi incident kết thúc.
- Chuẩn bị evidence trong vài ngày làm việc.
- Tổ chức review trong cửa sổ phù hợp với severity.
- Phát hành draft và action items sau buổi họp.
- Theo dõi action items tới khi hoàn tất.

Đây chỉ là ví dụ vận hành. Chọn thời hạn thực tế dựa trên mức độ phức tạp, ca trực, múi giờ, yêu cầu bảo mật và độ sẵn có của bằng chứng. Không trì hoãn quá lâu khiến context bị mất.

### 9.4. Khi nào cần review lại?

Tổ chức follow-up nếu:
- Có evidence mới làm thay đổi causal model.
- Một giao dịch hoặc data side effect được xác nhận sau buổi review.
- Một action item không đạt hoặc bị bypass.
- Incident cùng failure mode tái diễn.
- Một control mới gây false positive hoặc tác dụng phụ.
- Có yêu cầu bổ sung từ security, customer, legal hoặc regulator.

## 10. Blameless culture: học hỏi mà vẫn có accountability

Blameless không có nghĩa không có trách nhiệm hoặc mọi hành động đều đúng. Nó có nghĩa phân tích quyết định trong **bối cảnh thông tin, công cụ, áp lực và lựa chọn có sẵn tại thời điểm đó**, thay vì kết luận dựa trên hindsight.

### 10.1. Câu hỏi blameless

Thay vì hỏi:
- Ai đã deploy sai?
- Vì sao kỹ sư không biết điều đó nguy hiểm?
- Ai quên bật alert?
- Tại sao đội không làm đúng quy trình?

Hãy hỏi:
- Người thực hiện nhìn thấy thông tin gì tại thời điểm quyết định?
- Giao diện/pipeline/runbook thể hiện trạng thái ra sao?
- Những lựa chọn nào có sẵn và chi phí của mỗi lựa chọn?
- Có tín hiệu nào cho thấy thao tác sẽ an toàn?
- Quyền, review và guardrail có phù hợp không?
- Điều gì khiến một quyết định có vẻ hợp lý lúc đó?
- Hệ thống có thể phát hiện hoặc giới hạn hành động sai thế nào?

### 10.2. Blameless không xóa bỏ accountability

Vẫn cần:
- Ghi actor, thời điểm, scope và hành động theo audit.
- Xác định owner của action items.
- Thực hiện các nghĩa vụ security/legal theo quy trình riêng.
- Sửa hành vi cố ý hoặc vi phạm có chủ đích qua kênh phù hợp.
- Bảo đảm người có quyền quyết định chịu trách nhiệm về rủi ro được chấp nhận.

Điểm khác biệt là postmortem reliability không biến một cá nhân thành lời giải thích cuối cùng cho một sự cố phức tạp.

### 10.3. Psychological safety trong buổi review

Facilitator cần:
- Nêu rõ mục tiêu học hỏi và phạm vi buổi họp.
- Không ngắt lời để phán xét.
- Tách fact khỏi suy đoán.
- Cho phép người tham gia nói “tôi không nhớ” hoặc “chưa biết”.
- Tránh câu hỏi mang tính buộc tội.
- Ghi nhận các quyết định khó và trade-off.
- Bảo vệ người báo near miss hoặc control gap.
- Kết thúc bằng hành động cải tiến, không phải xếp hạng cá nhân.

### 10.4. Khi người tham gia bất đồng

Không ép đồng thuận bằng chức danh. Ghi:
- Các giả thuyết khác nhau.
- Evidence ủng hộ/phản bác từng giả thuyết.
- Unknowns và dữ liệu cần thêm.
- Ai sẽ xác minh và khi nào.
- Kết luận tạm thời nếu chưa đủ evidence.

Một postmortem tốt có thể ghi “chưa xác định được” thay vì tạo một root cause chắc chắn giả tạo.

## 11. Ai cần tham gia?

Mời đúng người có kiến thức và trách nhiệm với các phần liên quan. Không cần mời toàn bộ tổ chức.

| Vai trò | Đóng góp |
|---|---|
| **Facilitator** | Điều phối review, giữ nguyên tắc blameless, phân biệt fact/hypothesis và kiểm soát phạm vi |
| **Incident Commander** | Bối cảnh severity, quyết định, coordination và trạng thái incident |
| **Scribe** | Timeline, change/decision log, evidence links và ghi nhận câu hỏi |
| **Service Owner** | Kiến trúc, user journey, dependency, SLO và residual risks |
| **On-call/Responders** | Điều đã thấy, quyết định, thao tác và khó khăn thực tế |
| **Platform/Release Owner** | Deployment, config, pipeline, rollback và automation |
| **SRE/Observability** | Alert, telemetry, SLI/SLO, detection và capacity |
| **Data/Domain Owner** | Transaction, migration, queue, ledger và invariants |
| **Security/Privacy** | IAM, exposure, audit và giới hạn chia sẻ evidence |
| **Support/Business Liaison** | Customer impact, support volume, communication và business outcome |
| **Communications Lead** | Nội dung và thời điểm cập nhật |
| **Action Owners** | Cam kết thực hiện và xác minh các cải tiến |

### 11.1. Facilitator nên độc lập ở mức phù hợp

Với incident phức tạp, người điều phối không nên đồng thời là người duy nhất bảo vệ quyết định của chính mình. Facilitator có thể từ SRE/reliability hoặc nhóm khác có kỹ năng phân tích. Với incident nhỏ, service owner có thể kiêm vai nếu vẫn duy trì được cách tiếp cận khách quan.

### 11.2. Mời người có bối cảnh, không chỉ người có chức danh

Một kỹ sư trực tiếp chạy mitigation, support agent tiếp nhận cuộc gọi hoặc data analyst đối soát có thể cung cấp thông tin mà quản lý không có. Mời họ theo scope và thời lượng phù hợp.

### 11.3. Người ngoài tổ chức

Vendor, cloud provider hoặc khách hàng có thể cung cấp evidence, nhưng:
- Chỉ chia sẻ dữ liệu được phép.
- Dùng một đầu mối liên lạc.
- Không để cuộc họp biến thành tranh luận trách nhiệm hợp đồng.
- Ghi rõ nguồn và độ tin cậy của thông tin bên ngoài.

## 12. Chuẩn bị evidence trước buổi postmortem

Chất lượng review phụ thuộc vào bằng chứng được bảo toàn. Chuẩn bị một evidence pack đủ dùng, không cần gom mọi log vào một tài liệu.

### 12.1. Incident record

- Incident ID, severity và service.
- Impact start, detection, mitigation, restoration và resolution timestamps.
- Incident Commander, responders và các workstream.
- Thay đổi severity hoặc scope trong suốt incident.
- Các lần handoff/escalation.
- Trạng thái residual work.

### 12.2. Timeline và decision/change log

- Alert và thời điểm con người nhận biết.
- Các quyết định, giả thuyết và lý do.
- Thay đổi deploy/config/flag/routing/IAM.
- Thao tác thủ công và automation.
- Kết quả được quan sát sau từng hành động.
- Thời điểm communication và customer update.
- Rollback, failover, replay hoặc recovery actions.

### 12.3. Technical evidence

- Logs, metrics, traces và dashboard links.
- SLI/SLO và error budget.
- Deployment/artifact/config revisions.
- Runtime inventory và effective state.
- Dependency/provider status.
- Database/queue/worker state.
- Capacity, saturation, network và replication.
- Alert rules, silence, threshold và routing.

### 12.4. Customer/business/data evidence

- Số lượng user/tenant/giao dịch bị ảnh hưởng.
- Good events và eligible events.
- Pending/unknown/duplicate/missing records.
- Support tickets và customer reports.
- Provider reconciliation hoặc ledger.
- Business process bị gián đoạn.
- Compensation/refund hoặc customer remediation nếu có.

### 12.5. Evidence hygiene

- Bảo toàn timestamp và timezone.
- Ghi nguồn, truy vấn, phạm vi và độ mới.
- Phân biệt event time và ingestion time.
- Không chụp một dashboard stale rồi coi là bằng chứng cuối.
- Không copy secret, token, session cookie hoặc PII vào report.
- Dùng secure links và quyền truy cập phù hợp.
- Không chỉnh sửa audit history; nếu có annotation, giữ bản gốc.
- Lưu snapshot hoặc export theo retention policy.

## 13. Chuẩn bị và điều phối buổi postmortem

Một buổi review có cấu trúc giúp đội hiểu cùng một sự kiện, thay vì tranh luận từ những ký ức khác nhau.

### 13.1. Trước buổi họp

Facilitator và Scribe nên:
1. Xác nhận mức review và mục tiêu.
2. Chỉ định người tham gia theo vai trò.
3. Gửi agenda, phạm vi và nguyên tắc blameless.
4. Chuẩn bị incident timeline sơ bộ và evidence links.
5. Đánh dấu fact, hypothesis và unknown.
6. Xác định phần dữ liệu/bảo mật cần hạn chế truy cập.
7. Gửi câu hỏi chuẩn bị cho responders.
8. Ghi trước các residual actions cần owner.
9. Dành thời gian cho người tham gia ở nhiều múi giờ.
10. Thống nhất ai sẽ phê duyệt report và nơi lưu trữ.

### 13.2. Agenda tham khảo cho full postmortem

| Phần | Nội dung | Thời lượng tham khảo |
|---|---|---:|
| Mở đầu | Mục tiêu, phạm vi, blameless principles | 5 phút |
| Impact | Người dùng, dữ liệu, kinh doanh, duration | 10 phút |
| Timeline | Sự kiện, quyết định, change và evidence | 15 phút |
| Causal analysis | Cơ chế, contributing factors, control gaps | 20 phút |
| Response/recovery | Detection, coordination, mitigation, handoff | 10 phút |
| Improvements | Control/action options, risk và priority | 15 phút |
| Kết thúc | Owner, deadline, unknowns và next review | 5 phút |

Thời lượng chỉ là gợi ý; incident phức tạp có thể cần nhiều buổi. Không kéo dài họp chỉ để ép đạt một kết luận.

### 13.3. Mở đầu buổi review

Facilitator có thể nói:

> Mục tiêu hôm nay là hiểu cách hệ thống và đội vận hành đã phản ứng trong điều kiện thực tế, xác định điều gì giúp giảm tác động và điều gì cần cải thiện. Chúng ta sẽ xem xét bằng chứng, phân biệt dữ kiện với giả thuyết và không dùng hindsight để phán xét quyết định của người trực. Nếu chưa biết, chúng ta ghi nhận là chưa biết và giao việc xác minh.

### 13.4. Giữ phạm vi buổi họp

Nếu cuộc thảo luận chuyển sang:
- Tranh luận cá nhân.
- Tối ưu kiến trúc không liên quan tới failure mode.
- Vấn đề nhân sự/HR.
- Security detail không được phép chia sẻ.
- Một giải pháp chưa có evidence.

Facilitator ghi lại thành follow-up riêng hoặc đưa về câu hỏi chính. Không để một chủ đề chiếm toàn bộ buổi review.

## 14. Tái dựng timeline đáng tin cậy

Timeline là nền tảng để mọi người hiểu cùng một diễn biến. Nó cần phân biệt **thời điểm hệ thống phát sinh sự kiện, thời điểm telemetry ghi nhận và thời điểm con người biết**.

### 14.1. Các mốc nên có

- Last known good.
- First observed symptom.
- Impact start ước tính.
- Alert fired.
- Alert acknowledged.
- Human recognition.
- Incident declared/severity assigned.
- Incident Commander assigned.
- Hypothesis/decision points.
- Mitigation requested/applied/effective.
- Impact reduced.
- Service restored trong từng scope.
- Data reconciliation/cleanup.
- Customer/internal communication.
- Incident downgraded/closed.
- Post-incident review decision.

### 14.2. Mẫu timeline

| Thời gian UTC | Sự kiện | Nguồn | Độ tin cậy |
|---|---|---|---|
| 08:57 | Config revision 47 được apply | Deployment audit | Cao |
| 09:02 | Provider latency bắt đầu tăng | Metrics | Trung bình |
| 09:04 | Checkout success giảm ở region A | Business SLI | Cao |
| 09:06 | Alert được gửi | Alert history | Cao |
| 09:09 | On-call acknowledge | Paging system | Cao |
| 09:13 | Incident SEV2 được khai báo | Incident record | Cao |
| 09:18 | Retry policy được revert | Change ledger | Cao |
| 09:22 | Runtime nhận revision cũ ở 90% Pod | Runtime inventory | Trung bình |
| 09:31 | SLI bắt đầu phục hồi | Dashboard | Cao |
| 09:44 | Giao dịch mới ổn định, pending còn 74 | Domain reconciliation | Cao |

Các con số chỉ minh họa.

### 14.3. Ghi độ bất định

Không ghi chính xác 09:02 nếu chỉ biết impact bắt đầu trong khoảng 09:00–09:05. Có thể ghi:
- Thời điểm chính xác từ audit.
- Khoảng ước tính từ telemetry.
- Thời điểm nhận biết của con người.
- Nguồn và giới hạn của từng mốc.

Không sửa timeline để tạo một câu chuyện gọn hơn bằng cách bỏ sự kiện mâu thuẫn.

### 14.4. Decision log khác timeline

Timeline ghi điều gì xảy ra. Decision log ghi:
- Quyết định nào được đưa ra?
- Ai/role quyết định?
- Bằng chứng nào có lúc đó?
- Các lựa chọn đã cân nhắc?
- Rủi ro/side effects được dự đoán?
- Kết quả thực tế là gì?
- Có cần follow-up?

Hai loại record liên kết với nhau nhưng không thay thế nhau.

## 15. Phân tích causal factors mà không ép một root cause

Dùng timeline để tìm cơ chế và điều kiện góp phần. Một incident có thể có nhiều lớp:
- Trigger.
- Latent conditions.
- Amplifiers.
- Detection gaps.
- Recovery/coordination gaps.

### 15.1. Mô hình causal chain

~~~mermaid
flowchart TD
    A["Điều kiện nền: retry mặc định cao"] --> B["Change mới làm provider chậm"]
    B --> C["Retry khuếch đại request"]
    C --> D["Provider saturation"]
    D --> E["Checkout success giảm"]
    E --> F["Alert chỉ theo HTTP 5xx nên phát hiện muộn"]
    F --> G["Mitigation đầu chưa kiểm tra effective config"]
    G --> H["Thêm timeout làm connection giữ lâu hơn"]
    H --> I["Tác động kéo dài"]
    J["Canary business SLI thiếu"] -. "Không chặn promotion" .-> C
    K["Runbook thiếu provider saturation signal"] -. "Chậm chọn mitigation" .-> G
~~~

Sơ đồ minh họa các giả thuyết. Khi viết postmortem thật, chỉ nối quan hệ nhân quả khi có evidence hoặc ghi rõ là giả thuyết cần xác minh.

### 15.2. Câu hỏi theo lớp

**Trigger**
- Thay đổi hoặc điều kiện nào làm triệu chứng bắt đầu?
- Có bằng chứng thời gian và runtime state?

**Latent conditions**
- Config/default/test/architecture nào khiến hệ thống nhạy cảm?
- Vì sao điều kiện đó tồn tại và không được phát hiện trước?

**Amplifiers**
- Retry, traffic, queue, concurrency hoặc dependency nào làm impact lớn?
- Có side effects hoặc change stacking?

**Detection**
- Alert/SLI có phản ánh user outcome?
- Missing/stale telemetry hoặc label nào che khuất?

**Response**
- Incident Command, ownership, communication và decision process có hỗ trợ?
- Mitigation nào hiệu quả, không hiệu quả hoặc làm xấu thêm?

**Recovery**
- Rollback, failover, data reconciliation và handoff có gì khó?
- Residual risks nào còn tồn?

### 15.3. Dùng “5 whys” có giới hạn

5 whys có thể giúp khám phá chuỗi câu hỏi, nhưng:
- Không ép đúng năm câu.
- Không dừng ở “con người không cẩn thận”.
- Không giả định một nguyên nhân duy nhất.
- Không coi câu trả lời đầu tiên là sự thật.
- Kiểm tra từng mối liên hệ bằng evidence.
- Mở rộng sang nhiều nhánh khi hệ thống có nhiều điều kiện góp phần.

### 15.4. Phân biệt correlation và causation

Hai sự kiện xảy ra gần nhau không chứng minh sự kiện đầu gây sự kiện sau. Cần xem:
- Thay đổi có effective ở đúng scope không?
- Metric có đúng cohort/version?
- Có yếu tố bên ngoài cùng lúc?
- Expected signal có xuất hiện?
- Có bằng chứng từ trace/log/audit/data?
- Một giả thuyết khác có giải thích tốt hơn?

Nếu chưa xác định được, ghi mức tin cậy và câu hỏi cần xác minh.

## 16. Đánh giá detection và response

Postmortem cần phân tích không chỉ tại sao incident xảy ra mà còn cách tổ chức nhận biết và phản ứng.

### 16.1. Detection review

- Alert có phát hiện đúng symptom?
- Alert có đúng severity/owner/routing?
- User report có tới trước telemetry?
- SLI có mẫu số, freshness và phân đoạn?
- Synthetic checks có đi qua hành trình thật?
- Có noise, duplicate alert hoặc silence không expiry?
- Có metric missing được coi nhầm là zero?
- Có khoảng trống giữa impact start và human recognition?

### 16.2. Response review

- Ai khai báo incident và theo tiêu chí nào?
- Incident Commander được chỉ định khi nào?
- Có workstream/owner rõ?
- Các quyết định có decision record?
- Change ledger có đầy đủ?
- Có thao tác song song/xung đột?
- Mitigation có được đọc lại và xác minh effective state?
- Communications có nêu facts, unknowns và next update?
- Escalation và vendor coordination có hiệu quả?

### 16.3. Recovery review

- Service restored được xác nhận theo user journey hay chỉ process health?
- Dữ liệu pending/unknown có được đối soát?
- Rollback/fix-forward có an toàn?
- Queue/worker/replication đã ổn định?
- Temporary access, alert silence và config override được xử lý?
- Residual work có owner và checkpoint?

### 16.4. Không dùng thời gian phản ứng như bảng xếp hạng cá nhân

MTTA/MTTR có thể giúp tìm xu hướng, nhưng cần định nghĩa start/end nhất quán và hiểu bối cảnh. Không dùng chúng để phạt người trực khi alert sai, quyền không đủ hoặc runbook không có. Phân tích system conditions trước khi kết luận.

## 17. Từ finding đến action item

Một finding giải thích một gap; action item mô tả cách giảm gap. Hai thứ không nên trộn lẫn.

### 17.1. Cấu trúc action item

Mỗi action nên có:
- **Finding:** evidence cho thấy điều gì?
- **Risk:** nếu không làm, điều gì có thể lặp lại?
- **Action:** thay đổi cụ thể nào sẽ thực hiện?
- **Owner:** role/người chịu trách nhiệm.
- **Priority:** dựa trên impact, recurrence và residual risk.
- **Due date/checkpoint:** thời điểm kiểm tra tiến độ.
- **Acceptance criteria:** điều kiện hoàn thành.
- **Effectiveness evidence:** phép test/drill/metric chứng minh hiệu quả.
- **Dependencies:** đội hoặc thay đổi cần phối hợp.

### 17.2. Ví dụ action item

| Finding | Action | Acceptance/effectiveness evidence |
|---|---|---|
| Canary không có business success metric | Thêm SLI theo version/cohort và gate promotion | Fault injection làm pipeline pause; release hợp lệ vẫn pass |
| Config emergency bị GitOps ghi đè | Thêm reconcile preflight và emergency override inventory | Drill không cho controller apply stale desired state |
| Giao dịch UNKNOWN bị retry mù | Xây reconciliation workflow và idempotency check | Test replay không tạo duplicate side effect |
| Alert không có owner | Đồng bộ service ownership vào routing | Synthetic alert tới đúng on-call |
| Rollback chưa test sau schema change | Thêm old-reader/new-data contract test và rehearsal | Rollback drill đạt trên fixture có dữ liệu mới |

### 17.3. Tránh action item không kiểm chứng được

Yếu:
- Nâng cao nhận thức.
- Cải thiện monitoring.
- Viết lại quy trình.
- Tăng cường phối hợp.
- Cẩn thận hơn khi deploy.

Có thể giữ các hoạt động đào tạo/tài liệu nhưng cần chỉ rõ:
- Ai cần biết điều gì?
- Khi nào họ dùng?
- Công cụ/quy trình nào thay đổi?
- Làm sao kiểm tra họ có thể thực hiện?
- Control kỹ thuật/vận hành nào bổ sung?

### 17.4. Ưu tiên action items

Ưu tiên theo:
- Mức nghiêm trọng nếu tái diễn.
- Khả năng tái diễn và tần suất exposure.
- Số lượng service/user/data chịu ảnh hưởng.
- Khả năng phát hiện trước khi impact lớn.
- Thời gian phục hồi.
- Rủi ro bảo mật/tuân thủ.
- Chi phí và tác dụng phụ của control.

Không ưu tiên chỉ vì action item dễ làm hoặc thuộc đội đang có mặt trong cuộc họp.

## 18. Cấu trúc báo cáo postmortem

Báo cáo cần đủ thông tin để người không tham gia incident hiểu tác động, diễn biến, phân tích và hành động. Không cần biến thành bản ghi mọi chat hoặc mọi lệnh.

### 18.1. Các phần đề xuất

1. **Metadata:** incident ID, service, severity, ngày, facilitator, owner.
2. **Executive summary:** chuyện gì xảy ra, tác động chính, trạng thái.
3. **Customer/business impact:** phạm vi, duration, dữ liệu và hậu quả.
4. **Detection:** cách phát hiện, độ trễ, alert/user report.
5. **Timeline:** các sự kiện, quyết định, change và recovery.
6. **Causal analysis:** trigger, mechanisms, contributing conditions, control gaps.
7. **Response assessment:** điều đã giúp, điều cản trở, coordination.
8. **Recovery/residuals:** service restored scope, data cleanup và việc còn tồn.
9. **What went well / what was difficult / where we were lucky:** yếu tố hỗ trợ, khó khăn và may mắn.
10. **Action items:** owner, priority, due date, acceptance/effectiveness evidence.
11. **Unknowns/appendix:** giả thuyết chưa xác minh, evidence links, glossary.

### 18.2. Executive summary nên ngắn và chính xác

Một đoạn summary tốt nêu:
- Hành trình/service bị ảnh hưởng.
- Thời gian hoặc khoảng thời gian.
- Mức độ và phạm vi.
- Cách giảm thiểu/khôi phục.
- Hậu quả còn tồn.
- Bài học hoặc hành động quan trọng.

Không đưa causal claim chưa được xác minh vào summary như một sự thật.

### 18.3. What went well / difficult / lucky

Các phần này hữu ích khi không dùng để xếp hạng người:
- **Went well:** telemetry, runbook, teamwork, preauthorization hoặc fallback đã giúp giảm impact.
- **Difficult:** thiếu evidence, tool latency, ownership, dependency, unclear policy.
- **Lucky:** traffic thấp, một khách hàng phát hiện sớm, provider tự phục hồi, một backup tình cờ còn dùng được.

Yếu tố “lucky” cần được biến thành câu hỏi: nếu may mắn không xảy ra, hậu quả sẽ thế nào và control nào cần bổ sung?

## 19. Mẫu postmortem report

~~~markdown
# Postmortem — [Incident title]

## 1. Metadata
- Incident ID:
- Service / environment:
- Severity:
- Impact window:
- Facilitator:
- Incident Commander:
- Report owner:
- Review date:

## 2. Executive summary
[What happened, impact, mitigation, current state.]

## 3. Customer and business impact
- Affected journeys:
- Affected regions/tenants/cohorts:
- Eligible events and failed/good events:
- Data/security implications:
- Residual customer or operational work:

## 4. Detection
- First signal:
- Alert/user report:
- Time to human recognition:
- Detection gaps:

## 5. Timeline
| Time + timezone | Event/decision/change | Source | Confidence |
|---|---|---|---|

## 6. Causal analysis
- Trigger:
- Direct mechanisms:
- Contributing conditions:
- Detection/control gaps:
- Recovery/coordination gaps:
- Hypotheses still unverified:

## 7. Response and recovery
- What reduced impact:
- What was ineffective or increased risk:
- Service restored scope:
- Data reconciliation/residual work:

## 8. Learning
- What went well:
- What was difficult:
- Where we were lucky:

## 9. Action items
| ID | Finding/risk | Action | Owner | Priority | Due | Acceptance/effectiveness evidence |
|---|---|---|---|---|---|---|

## 10. Unknowns and references
- Open questions:
- Evidence links:
- Related incidents/changes:
~~~

Đây là cấu trúc tham khảo. Dùng template của tổ chức nếu đã có; không tạo report song song làm phân tán nguồn sự thật.

## 20. Ví dụ A: incident do release và detection gap

**Tình huống giả định:** Một release thay đổi cách tính phí khiến 0,4% giao dịch bị tính hai lần. HTTP success vẫn cao nên dashboard availability không báo động. Support nhận khiếu nại trước khi alert reconciliation phát hiện.

### 20.1. Vì sao cần full postmortem?

- Có tác động tài chính và data integrity.
- Business metric không được dùng trong canary.
- Detection phụ thuộc vào support và batch reconciliation.
- Cần refund/compensation và xác minh giao dịch.
- Failure mode có thể ảnh hưởng nhiều service dùng chung billing library.

### 20.2. Câu hỏi phân tích

- Candidate release đã effective ở cohort nào?
- Idempotency key được tạo ở đâu và có thay đổi không?
- Retry có phát sinh side effect thứ hai?
- Canary có đo số charge trên mỗi order không?
- Vì sao HTTP success vẫn cao?
- Batch reconciliation chạy theo chu kỳ nào?
- Rollback có an toàn sau khi giao dịch đã được ghi?
- Ai sở hữu customer remediation?

### 20.3. Action items có thể kiểm chứng

- Contract/idempotency test với retry và timeout.
- Business invariant charge count per order.
- Canary guardrail theo version/cohort.
- Alert khi charge/order vượt giới hạn.
- Reconciliation workflow với owner và customer support guidance.
- Rollback/fix-forward rehearsal trên dữ liệu đã có side effect.

### 20.4. Mức review

Full postmortem là phù hợp vì có data/business impact và control gap. Chỉ ghi “release lỗi, đã rollback” sẽ bỏ qua hậu quả giao dịch và khả năng tái diễn.

## 21. Ví dụ B: near miss do rollback không tương thích

**Tình huống giả định:** Trong canary, một service ghi event version mới. Alert phát hiện consumer cũ không parse được payload. Đội pause rollout và fix-forward adapter trước khi phần lớn traffic bị ảnh hưởng. Không có customer impact đáng kể.

### 21.1. Có cần postmortem không?

Có thể chọn lightweight hoặc full review tùy blast radius và policy. Near miss đáng chú ý vì:
- Một lượng event đã được ghi theo version mới.
- Rollback binary cũ có thể không đọc được dữ liệu mới.
- Guardrail phát hiện trước khi rollout rộng.
- Test compatibility đã bỏ sót mixed-version case.

Nếu event có thể gây mất dữ liệu hoặc incident ảnh hưởng nhiều service, cần nâng lên full review.

### 21.2. Bài học

Near miss cho thấy một control đã hoạt động (canary alert) và một control còn thiếu (mixed-version contract test). Review cần ghi cả hai, không chỉ tập trung vào lỗi.

## 22. Ví dụ C: alert false positive không cần full postmortem

**Tình huống giả định:** Synthetic check báo lỗi 30 giây do test credential hết hạn. Không có customer impact; credential được rotation theo quy trình, alert routing hoạt động đúng và không có sự cố service.

### 22.1. Mức review phù hợp

Routine record có thể đủ nếu:
- Đã xác nhận không có impact.
- Alert phát hiện đúng lỗi synthetic.
- Credential được xử lý theo runbook.
- Không có control gap hoặc pattern lặp đáng kể.
- Không có policy bắt buộc full review.

Nếu credential expiry lặp lại, rotation control không hiệu quả hoặc synthetic check bị hiểu nhầm là service outage nhiều lần, cần lightweight/trend review.

### 22.2. Bài học

Không tổ chức full postmortem cho mọi alert giúp giữ thời gian của đội cho các sự cố có learning value cao. Điều quan trọng là ghi lý do và theo dõi pattern.

## 23. Bảo mật, riêng tư và phân phối báo cáo

Postmortem có thể chứa dữ liệu nhạy cảm. Cần chia sẻ đủ để học hỏi nhưng đúng người, đúng mục đích và đúng quyền.

### 23.1. Không đưa vào report phổ thông

- Password, secret, API key, token, session cookie.
- PII hoặc thông tin thanh toán chi tiết.
- Payload khách hàng nguyên bản nếu không cần.
- Exploit details hoặc security indicators bị hạn chế.
- Thông tin hợp đồng hoặc pháp lý chưa được phép công bố.
- Nội dung chat riêng tư không liên quan.

Dùng ID đã mask, aggregate, secure link và kho evidence có quyền truy cập.

### 23.2. Phân biệt internal learning và external communication

- Internal postmortem có thể chứa technical details cần cho reliability.
- Customer-facing incident summary tập trung vào impact, timeline, remediation và prevention ở mức phù hợp.
- Security investigation có thể có report restricted riêng.
- Regulatory/legal submission theo format và approval riêng.
- Không gửi report nội bộ nguyên bản cho khách hàng nếu chưa review dữ liệu và nghĩa vụ.

### 23.3. Access và retention

- Có owner tài liệu.
- Dùng nhóm quyền theo vai trò.
- Ghi lịch sử chỉnh sửa.
- Lưu evidence theo retention policy.
- Không dùng link công khai cho dashboard/log.
- Xóa hoặc redact dữ liệu nhạy cảm theo quy trình.
- Giữ khả năng truy vết nguồn của kết luận.

## 24. Theo dõi action items sau postmortem

Buổi họp không kết thúc trách nhiệm cải tiến. Action items cần được quản lý như công việc reliability có ưu tiên và evidence.

### 24.1. Trạng thái action item

| Trạng thái | Ý nghĩa |
|---|---|
| **Proposed** | Đề xuất từ finding, chưa có owner/approval cuối |
| **Accepted** | Owner và priority đã được xác nhận |
| **In progress** | Đang thực hiện |
| **Blocked** | Có dependency hoặc rủi ro cần giải quyết |
| **Implemented** | Code/config/policy/runbook đã thay đổi |
| **Verified** | Test/drill/metric chứng minh acceptance criteria |
| **Closed** | Owner/assurance xác nhận và evidence lưu |
| **Deferred/rejected** | Chưa làm, có lý do và risk acceptance |

Không chuyển từ Implemented sang Closed nếu chưa có evidence khi action yêu cầu kiểm chứng hiệu lực.

### 24.2. Review action items

- Theo dõi overdue và blocked.
- Escalate action critical chưa có owner.
- Nhóm các action chung để tránh nhiều ticket trùng.
- Kiểm tra phụ thuộc và thứ tự.
- Đánh giá false positives hoặc operational cost của control.
- Mở lại action khi incident tái diễn hoặc test thất bại.
- Định kỳ tổng hợp theo failure mode/service.

### 24.3. Không đóng action bằng cách sửa câu chữ

Ví dụ “cải thiện alert” được đổi thành “thêm dashboard” nhưng không có threshold/owner/action thì finding chưa được giải quyết. Cần acceptance criteria có thể quan sát và test.

### 24.4. Học hỏi ở cấp hệ thống

Nếu nhiều postmortem cùng chỉ ra:
- thiếu ownership;
- config drift;
- alert không có business context;
- rollback không được test;
- data UNKNOWN không có owner;

thì cần một chương trình cải tiến chung, không chỉ một action nhỏ ở từng service.

## 25. Đo chất lượng postmortem

Không đo chất lượng bằng số trang hoặc số lượng action item. Một postmortem hữu ích phải giúp người khác hiểu incident và tạo ra cải tiến có hiệu lực.

### 25.1. Các tín hiệu chất lượng

- Impact có định lượng và nguồn rõ.
- Timeline có timestamp/timezone và độ tin cậy.
- Fact/hypothesis/unknown được tách.
- Causal model giải thích được nhiều điều kiện góp phần.
- Phân tích response/recovery, không chỉ code defect.
- Có what went well/difficult/lucky.
- Action items có owner, priority, due date và acceptance criteria.
- Evidence và privacy được xử lý đúng.
- Có review action items sau đó.
- Incident cùng failure mode giảm hoặc impact/detection/recovery được cải thiện.

### 25.2. Chỉ số ở cấp chương trình

| Chỉ số | Ý nghĩa | Cẩn trọng |
|---|---|---|
| % incident đủ tiêu chí có review | Coverage của quy trình | Cần policy criteria rõ |
| Thời gian từ incident tới review | Độ kịp thời | Không đánh đổi chất lượng evidence |
| % action items có owner | Accountability | Owner phải có quyền/nguồn lực |
| % action items overdue | Khả năng thực hiện | Phân biệt blocked với thiếu ưu tiên |
| % action items verified | Mức đóng theo evidence | Kiểm tra chất lượng test |
| Recurrence theo failure mode | Tác động học hỏi | Không suy kết quả từ một kỳ ngắn |
| Detection/mitigation/recovery trends | Hiệu quả vận hành | Chuẩn hóa định nghĩa và bối cảnh |
| Near miss được báo cáo | Khả năng học sớm | Tăng báo cáo có thể là dấu hiệu văn hóa tốt |

Không đặt mục tiêu làm số incident hoặc số near miss báo cáo về 0; điều đó có thể khuyến khích che giấu vấn đề.

## 26. Runbook: quyết định và tổ chức postmortem

~~~text
RUNBOOK — Decide and conduct a post-incident review

PURPOSE
  Learn from incidents, near misses and control failures; improve service
  reliability, detection, response, recovery and operational controls.

TRIGGER
  Incident resolved/mitigated, near miss identified, recurring failure
  pattern found, or policy/security obligation requires a review.

1. DECIDE REVIEW LEVEL
   - Check severity and local mandatory-review policy.
   - Check customer/business impact, data integrity and security/privacy.
   - Check recurrence, near miss, control failure and recovery complexity.
   - Select full postmortem, lightweight review or routine record.
   - Record decision, authority, criteria and unknowns.

2. ASSIGN OWNERS
   - Name facilitator, report owner and scribe.
   - Identify IC, service owner, responders and domain participants.
   - Assign action-item owner only after actions are agreed.
   - Restrict sensitive/security evidence to approved participants.

3. PRESERVE EVIDENCE
   - Capture incident record, severity changes and impact window.
   - Preserve timeline, decisions, changes and audit links.
   - Gather metrics, logs, traces, SLI, traffic and dependency state.
   - Gather customer/data/transaction impact and residual work.
   - Record source, timezone, freshness and confidence.
   - Protect secrets, tokens, PII and restricted security details.

4. PREPARE THE REVIEW
   - Send purpose, scope, agenda and blameless principles.
   - Draft timeline and mark facts/hypotheses/unknowns.
   - Identify key questions and missing evidence.
   - Invite people with relevant context, not entire organization.
   - Confirm review will not interrupt active mitigation.

5. FACILITATE
   - Start with impact and shared timeline.
   - Reconstruct decisions using information available at the time.
   - Analyze triggers, mechanisms, contributing conditions and control gaps.
   - Review detection, command, communication, mitigation and recovery.
   - Capture what went well, what was difficult and where luck mattered.
   - Do not force a single root cause or unsupported consensus.

6. DEFINE IMPROVEMENTS
   - Convert findings into specific actions/controls.
   - Set owner, priority, due date and acceptance criteria.
   - Define effectiveness evidence/test/drill.
   - Record residual risk, dependencies and deferred actions.

7. WRITE AND REVIEW REPORT
   - Summarize impact, timeline, causal model and response.
   - Separate facts, hypotheses and unknowns.
   - Review technical accuracy, privacy and audience.
   - Publish to the approved repository and notify relevant owners.

8. TRACK ACTIONS
   - Assign Accepted/In progress/Blocked/Implemented/Verified/Closed.
   - Escalate overdue critical actions and unowned risk.
   - Close only with evidence where required.
   - Reopen actions when tests fail or the failure mode recurs.

9. LEARN AT SYSTEM LEVEL
   - Aggregate recurring findings across incidents/services.
   - Update runbooks, controls, training and architecture.
   - Review effectiveness and retire redundant controls safely.
~~~

Runbook này là khung hướng dẫn; tiêu chí bắt buộc, thời hạn và quyền truy cập thực tế phải theo policy của tổ chức.

## 27. Mẫu quyết định mức postmortem

~~~yaml
postmortem_decision:
  incident_id: INC-EXAMPLE-2026
  service: checkout
  severity: SEV2
  impact:
    customer_journey: "payment confirmation"
    regions: ["region-a"]
    affected_transactions: "estimate: 420"
    data_integrity: "74 transactions unknown at incident close"
    security_privacy: "no evidence identified; pending security confirmation"
  review:
    level: full_postmortem
    decision_owner: incident_process_owner
    mandatory_policy_trigger: false
    reasons:
      - "business impact"
      - "unknown transaction outcomes"
      - "multiple mitigations and dependencies"
      - "detection gap"
    unknowns:
      - "final provider reconciliation"
    facilitator: sre_facilitator
    report_owner: checkout_service_owner
    target_review_date: "2026-12-03"
  residual_work:
    - owner: payment_operations
      item: "reconcile unknown transactions"
      checkpoint: "2026-12-02T12:00:00+07:00"
~~~

Đây là ví dụ schema học tập, không phải định dạng bắt buộc của một công cụ incident. Không đưa dữ liệu khách hàng thật hoặc thông tin nhạy cảm vào YAML phổ thông.

## 28. Mẫu câu hỏi chuẩn bị cho người tham gia

Gửi trước buổi họp để người tham gia chuẩn bị context:

~~~text
POSTMORTEM PARTICIPANT PREP

1. What did you observe, and at what time/timezone?
2. What information was available to you at each key decision?
3. Which actions did you take or observe? What was the exact scope?
4. What did you expect to happen after each action?
5. What actually happened, and what evidence supports it?
6. Which signals were missing, delayed, noisy or misleading?
7. What helped reduce impact or restore service?
8. What made the response or recovery difficult?
9. What risks or side effects remain?
10. What system/process/control change would make recurrence less likely?
11. What remains unknown and who could verify it?
~~~

Người tham gia không cần viết lại toàn bộ incident. Câu trả lời ngắn, gắn timestamp và evidence sẽ hữu ích hơn ký ức dài nhưng không rõ nguồn.

## 29. Diễn tập: chọn đúng mức review và giữ cách tiếp cận blameless

### 29.1. Tabletop tám lượt

**Lượt 1 — SEV cao:** payment outage ảnh hưởng nhiều tenant. Người học xác định full postmortem và các policy trigger.

**Lượt 2 — Data UNKNOWN:** giao dịch timeout chưa rõ kết quả, chưa biết có duplicate. Người học quyết định review đầy đủ về data integrity và giao owner điều tra.

**Lượt 3 — Near miss:** canary guardrail dừng rollout trước khi customer cohort nhận traffic. Người học cân nhắc lightweight/full review theo blast radius và policy.

**Lượt 4 — Alert false positive:** synthetic credential hết hạn, không có service impact, runbook xử lý đúng. Người học chọn routine record và ghi lý do.

**Lượt 5 — Recurrence:** bảy incident nhỏ cùng provider timeout trong tháng. Người học đề xuất thematic review thay vì chỉ đóng từng ticket.

**Lượt 6 — Bất đồng causal model:** responder cho rằng provider outage, service owner cho rằng retry config góp phần. Người học tách facts, hypotheses và evidence cần thêm.

**Lượt 7 — Buổi review nóng:** một người bị hỏi “ai deploy sai?”. Facilitator chuyển câu hỏi về thông tin, control và điều kiện tại thời điểm quyết định.

**Lượt 8 — Action items:** nhóm đề xuất “cải thiện monitoring” và “đào tạo on-call”. Người học viết lại thành action có owner, acceptance và effectiveness test.

### 29.2. Diễn tập kỹ thuật/evidence

- Tạo timeline từ alert history, deploy audit và user SLI.
- Thêm một sự kiện có event time khác ingestion time.
- Cung cấp dashboard stale và một query đúng.
- Giả lập một transaction UNKNOWN.
- Thêm một mitigation có partial apply.
- Yêu cầu người học phân biệt fact và hypothesis.
- Yêu cầu viết causal chain có hai contributing factors.
- Đưa vào một near miss không có customer impact.
- Đánh giá có cần full review theo policy.
- Tạo action item rồi yêu cầu kiểm thử acceptance criteria.

Không dùng dữ liệu khách hàng thật, secret hoặc destructive production operation để diễn tập.

### 29.3. Tiêu chí đạt

| Năng lực | Bằng chứng |
|---|---|
| **Review selection** | Chọn đúng full/lightweight/routine và nêu lý do |
| **Policy awareness** | Nhận diện mandatory triggers |
| **Impact analysis** | Có user/business/data/security scope và mẫu số |
| **Evidence** | Nguồn, timezone, freshness và confidence rõ |
| **Causal reasoning** | Phân biệt trigger, mechanism, contributing condition và gap |
| **Blameless facilitation** | Không đổ lỗi, không ép root cause |
| **Response analysis** | Đánh giá detection, command, mitigation và recovery |
| **Action quality** | Owner, priority, deadline, acceptance và effectiveness |
| **Privacy** | Evidence được chia sẻ đúng quyền |
| **Follow-through** | Có cách theo dõi và mở lại action khi tái diễn |

## 30. Bài tập áp dụng có lời giải

### Bài A — Incident SEV1 nhưng service đã phục hồi

Một outage kéo dài 18 phút ảnh hưởng luồng đăng nhập của nhiều tenant. Đội đã rollback và traffic phục hồi.

**Câu hỏi:** Có cần postmortem?

**Gợi ý:** Thường cần full postmortem theo policy vì impact lớn. Service restored không xóa nhu cầu học về trigger, detection, response, blast radius và recovery.

### Bài B — Alert false positive đơn lẻ

Synthetic check báo lỗi 20 giây do test credential hết hạn. Không có customer impact và runbook rotation hoạt động.

**Câu hỏi:** Mức review nào phù hợp?

**Gợi ý:** Routine record nếu không có policy trigger, control gap hoặc pattern lặp. Ghi lý do và nguồn evidence.

### Bài C — Near miss có blast radius lớn

Một lệnh xóa nhầm namespace bị policy chặn trước khi chạy. Không có downtime.

**Câu hỏi:** Có cần review?

**Gợi ý:** Ít nhất lightweight review; có thể full nếu quyền rộng, policy gần như bị bypass hoặc có nguy cơ data loss lớn. Phân tích vì sao lệnh có thể được đề xuất và control đã ngăn nó ra sao.

### Bài D — Duplicate payment với HTTP 200

Một canary tạo duplicate payment nhưng HTTP success không giảm.

**Câu hỏi:** Vì sao severity theo availability không đủ?

**Gợi ý:** Data/business impact có thể nghiêm trọng dù service availability xanh. Review phải xem ledger, idempotency, cohort, alert và customer remediation.

### Bài E — 12 incident nhỏ cùng failure mode

Mỗi tuần có vài alert provider timeout, từng lần tự hồi phục trong 2 phút.

**Câu hỏi:** Có cần 12 full postmortems?

**Gợi ý:** Không nhất thiết. Gom thành thematic review để phân tích trend retry/capacity/provider và control gap ở cấp hệ thống.

### Bài F — Không biết impact start chính xác

Dashboard chỉ có dữ liệu tổng hợp 5 phút, alert gửi lúc 09:10, support báo khách hàng từ 09:07.

**Câu hỏi:** Ghi timeline ra sao?

**Gợi ý:** Ghi khoảng impact start nếu chưa xác định, alert time, support report time và nguồn. Không tự gán 09:07 là chính xác cho mọi user.

### Bài G — Hai giả thuyết nguyên nhân khác nhau

Một nhóm nghi provider outage, nhóm khác nghi retry policy.

**Câu hỏi:** Facilitator cần làm gì?

**Gợi ý:** Liệt kê evidence ủng hộ/phản bác từng giả thuyết, xác minh effective config, provider status và attempts/transaction. Ghi unknown nếu chưa đủ, không bỏ phiếu theo chức danh.

### Bài H — Người trực nói “tôi không nhớ”

Trong buổi review, responder không nhớ chính xác lệnh đã chạy.

**Câu hỏi:** Có thể coi đây là thiếu trách nhiệm?

**Gợi ý:** Không. Kiểm tra audit, shell history theo policy, change log và timeline. Ghi giới hạn trí nhớ; thiết kế hệ thống tự lưu evidence để không phụ thuộc hồi tưởng.

### Bài I — Không có customer impact nhưng rollback thất bại

Canary không có traffic thật nhưng rollback path không hoạt động do schema incompatibility.

**Câu hỏi:** Có cần review?

**Gợi ý:** Có thể lightweight hoặc full tùy blast radius và policy. Đây là recovery gap và near miss có giá trị học hỏi.

### Bài J — Security incident có report restricted

Một credential nghi bị lộ, Security team đang điều tra trong kho hạn chế.

**Câu hỏi:** Postmortem reliability có được sao chép toàn bộ log?

**Gợi ý:** Không. Phối hợp qua owner, dùng facts/secure links được phép và tách restricted security investigation. Không đưa secret/PII vào report phổ thông.

### Bài K — Incident không có root cause duy nhất

Provider latency tăng, retry tăng, alert chậm và config propagation không đồng nhất.

**Câu hỏi:** Báo cáo có thất bại nếu không có một root cause?

**Gợi ý:** Không. Ghi causal model đa yếu tố, độ tin cậy và unknowns. Mục tiêu là action giảm recurrence/impact.

### Bài L — Action item “cải thiện monitoring”

**Câu hỏi:** Viết lại thế nào?

**Gợi ý:** Chỉ rõ user journey/SLI, labels, sample/freshness, threshold, owner, notification, action khi fail và fault-injection test.

### Bài M — Facilitator cũng là người quyết định mitigation gây lỗi

**Câu hỏi:** Có nên dùng cùng người làm facilitator?

**Gợi ý:** Với incident phức tạp hoặc nhạy cảm, nên có facilitator độc lập ở mức phù hợp để giảm xung đột lợi ích và bảo đảm không phòng vệ quyết định của chính mình.

### Bài N — Còn 74 giao dịch UNKNOWN khi họp

**Câu hỏi:** Có hoãn postmortem đến khi tất cả giao dịch được đối soát?

**Gợi ý:** Không nhất thiết. Ghi residual work, owner và checkpoint; phân tích những gì đã biết, cập nhật report khi có evidence mới.

### Bài O — Action item đã merged

Một alert mới đã được triển khai, ticket chuyển Done, nhưng chưa test paging route.

**Câu hỏi:** Có đóng action không?

**Gợi ý:** Chưa. Cần test end-to-end để xác nhận signal, routing, owner và hành động.

### Bài P — Postmortem trở thành buổi đánh giá cá nhân

Quản lý hỏi responder vì sao không chọn rollback sớm hơn.

**Câu hỏi:** Facilitator phản hồi ra sao?

**Gợi ý:** Đưa câu hỏi về evidence và lựa chọn có tại thời điểm đó: rollback có an toàn không, schema/data state ra sao, người trực biết gì, runbook và authority thế nào.

### Bài Q — Incident không nghiêm trọng nhưng lặp lại

Một service có nhiều lần queue backlog nhỏ, không vượt SEV2.

**Câu hỏi:** Có cần review chung?

**Gợi ý:** Có thể thematic/lightweight review. Recurrence và xu hướng toil là lý do học hỏi dù từng incident nhỏ.

### Bài R — Báo cáo có chứa token

Scribe paste raw log có bearer token vào draft postmortem.

**Câu hỏi:** Xử lý?

**Gợi ý:** Dừng chia sẻ, theo security procedure để xử lý exposure/rotation nếu cần, redact theo policy, giữ audit phù hợp và chỉ chia sẻ secure reference. Không tiếp tục phát tán bản có secret.

## 31. Những sai lầm phổ biến khi tổ chức postmortem

| Sai lầm | Vì sao không hữu ích | Cách làm phù hợp |
|---|---|---|
| Chỉ tổ chức khi tìm được root cause | Có thể bỏ qua detection/response/control gaps | Review cả khi causal model còn nhiều unknown |
| Chọn mức review chỉ theo SEV | Bỏ sót data/security/near miss/recurrence | Dùng nhiều tiêu chí và mandatory overrides |
| Đợi mọi residual work đóng | Context bị mất và review quá muộn | Review với residual register và owner |
| Hỏi “ai gây lỗi?” | Tạo phòng vệ và bỏ qua system conditions | Hỏi thông tin, công cụ, lựa chọn và control |
| Timeline chỉ dựa trên trí nhớ | Sai timestamp và bỏ sót quyết định | Audit, telemetry, timezone và confidence |
| Gộp correlation thành cause | Kết luận sai và control không đúng | Kiểm chứng causal links |
| Chỉ nói về code defect | Bỏ qua data, dependency, alert và coordination | Phân tích toàn lifecycle |
| Mời quá nhiều người | Buổi họp khó tập trung | Mời theo kiến thức và trách nhiệm |
| Action item chung chung | Không thể đo hiệu lực | Owner, acceptance, test và due date |
| Đóng ticket khi code merged | Control có thể không hoạt động | Kiểm thử failure behavior |
| Report chứa secret/PII | Tạo thêm rủi ro | Redact, secure link và access control |
| Đếm số action items làm thước đo | Khuyến khích tạo ticket ít giá trị | Đo recurrence, detection, impact và effectiveness |
| Không review action overdue | Bài học không thành thay đổi | Governance, escalation và review |
| Không xem near miss | Mất cơ hội ngăn sự cố lớn | Có tiêu chí near-miss review |
| Coi blameless là không accountability | Bỏ qua ownership và nghĩa vụ | Tách learning khỏi HR/security process |

## 32. Checklist: có nên tổ chức postmortem?

- [ ] **Policy:** Có yêu cầu mandatory từ severity, security, legal, customer hoặc regulator?
- [ ] **Impact:** Có user/business impact đáng kể hoặc hành trình trọng yếu?
- [ ] **Data:** Có mất, sai, duplicate, exposure hoặc transaction UNKNOWN?
- [ ] **Security/privacy:** Có credential, access, data exposure hoặc control bypass?
- [ ] **Duration:** Thời gian impact/detection/recovery có vượt mục tiêu?
- [ ] **Recurrence:** Failure mode đã xảy ra trước đó hoặc đang tăng?
- [ ] **Near miss:** Có nguy cơ lớn được ngăn bởi may mắn hoặc guardrail?
- [ ] **Complexity:** Có nhiều service, dependency, team hoặc thay đổi?
- [ ] **Detection:** Alert/monitoring có thiếu, sai hoặc đến muộn?
- [ ] **Recovery:** Rollback/failover/restore/reconciliation có gap?
- [ ] **Learning value:** Có control/architecture/process có thể cải thiện?
- [ ] **Review level:** Full, lightweight hay routine record đã được chọn có lý do?
- [ ] **Facilitator:** Có người điều phối phù hợp và giữ blameless?
- [ ] **Evidence:** Timeline, impact, change log, telemetry và residuals được bảo toàn?
- [ ] **Participants:** Đã mời đúng người có context và domain knowledge?
- [ ] **Privacy:** Evidence được chia sẻ đúng quyền, không lộ secret/PII?
- [ ] **Report:** Facts, hypotheses, unknowns, causal factors và response được tách?
- [ ] **Actions:** Mỗi action có owner, priority, due date, acceptance và effectiveness?
- [ ] **Follow-up:** Có lịch review action, recurrence và control effectiveness?
- [ ] **Learning:** Bài học có được đưa vào runbook, test, control hoặc training?

Năm câu hỏi nhanh trước khi quyết định:

> **Có tác động hoặc rủi ro nào đủ đáng kể để tổ chức cần học từ sự kiện này?**  
> **Có trigger bắt buộc về dữ liệu, bảo mật, severity hoặc nghĩa vụ bên ngoài không?**  
> **Có near miss, recurrence, detection gap hoặc recovery gap đáng phân tích?**  
> **Full review, lightweight review hay routine record phù hợp nhất với evidence và learning value?**  
> **Ai sẽ điều phối, evidence nào cần bảo toàn và ai sở hữu các cải tiến sau review?**

## 33. Kết luận thực hành

Postmortem giúp tổ chức hiểu incident trong bối cảnh thực tế và cải thiện khả năng phát hiện, điều phối, giảm thiểu, phục hồi và bảo vệ dữ liệu. Nó không phải một buổi tìm người chịu lỗi hoặc một bản báo cáo để lưu trữ. Giá trị nằm ở causal understanding đủ tin cậy, bài học có thể chuyển thành action và việc theo dõi đến khi cải tiến chứng minh được hiệu lực.

Không cần full postmortem cho mọi alert. Hãy dùng severity, customer/business impact, data/security risk, recurrence, near miss, response/recovery complexity và yêu cầu bắt buộc để chọn mức review. Ghi lại lý do, bảo toàn evidence và không để thời gian review làm gián đoạn ứng phó đang diễn ra.

Một postmortem tốt phân biệt fact, hypothesis và unknown; tái dựng timeline bằng nguồn đáng tin; phân tích nhiều điều kiện góp phần; xem xét cả điều đã làm tốt và điều gây khó khăn; bảo vệ người tham gia khỏi cách quy kết hindsight; đồng thời vẫn xác định rõ owner và trách nhiệm thực hiện cải tiến.

**Kết quả cuối cùng không phải là một root cause nghe có vẻ dứt khoát. Kết quả là tổ chức hiểu rõ hơn cách incident hình thành và phản ứng, biết điều gì cần thay đổi, ai sẽ làm, và có bằng chứng cho thấy lần sau hệ thống sẽ phát hiện sớm hơn, giới hạn tác động tốt hơn hoặc phục hồi an toàn hơn.**
