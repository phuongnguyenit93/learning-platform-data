# Chuẩn bị đánh giá sau sự cố và theo dõi hành động khắc phục

Khi dịch vụ phục hồi sau một incident, công việc vận hành chưa kết thúc. Đội ngũ cần hiểu điều gì đã xảy ra, vì sao các biện pháp bảo vệ không ngăn được hoặc không giảm đủ tác động, điều gì giúp phát hiện và phục hồi, và cần thay đổi hệ thống ra sao để giảm khả năng tái diễn. Nếu chỉ đóng incident sau khi dashboard trở lại bình thường, tổ chức có thể bỏ lỡ cơ hội sửa những điểm yếu trong kiến trúc, cảnh báo, quy trình và năng lực ứng phó.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, đánh giá mức sẵn sàng vận hành bao gồm quyền sở hữu, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố. Đánh giá sau sự cố (post-incident review, PIR) và theo dõi hành động khắc phục biến kinh nghiệm từ incident thành thay đổi có owner, thời hạn và bằng chứng hiệu quả. Đây cũng là cách kiểm tra xem tổ chức có khả năng học hỏi và cải thiện độ tin cậy sau khi một sự kiện gây ảnh hưởng xảy ra hay không.

Bài học này hướng dẫn cách quyết định khi nào cần review, chuẩn bị dữ liệu và người tham gia, dựng timeline, phân tích yếu tố góp phần theo hướng không đổ lỗi, chuyển phát hiện thành corrective actions có thể kiểm chứng, quản lý backlog hành động và xác nhận hiệu quả sau khi đóng. Mục tiêu là tạo một quy trình học hỏi có thể lặp lại, giúp giảm rủi ro và cung cấp bằng chứng cho Operational Readiness Review (ORR).

## 1. Mục tiêu của đánh giá sau sự cố

PIR là hoạt động có cấu trúc để xem xét một incident sau khi tình trạng khẩn cấp đã được kiểm soát. PIR tập trung vào hệ thống, điều kiện và quyết định trong bối cảnh thực tế để xác định cách cải thiện.

Một PIR tốt cần:

- Xây dựng được diễn biến sự kiện dựa trên bằng chứng.
- Định lượng tác động tới người dùng, nghiệp vụ và SLI/SLO.
- Hiểu các điều kiện kỹ thuật và tổ chức góp phần tạo ra incident.
- Xem xét khả năng phát hiện, triage, mitigation và recovery.
- Ghi nhận điều gì đã hoạt động tốt để duy trì hoặc nhân rộng.
- Xác định hành động cụ thể để ngăn ngừa, phát hiện sớm, giới hạn tác động hoặc phục hồi nhanh hơn.
- Giao từng hành động cho một owner, có thời hạn và tiêu chí hoàn tất.
- Theo dõi tới khi biện pháp được triển khai và hiệu quả được xác minh.

PIR không nhằm tìm một cá nhân để quy trách nhiệm cho sự cố. Người vận hành thường hành động với thông tin, công cụ, áp lực thời gian và quy trình sẵn có tại thời điểm đó. Phân tích cần hiểu vì sao hành động được xem là hợp lý trong bối cảnh, đồng thời xác định hệ thống có thể được thiết kế để hỗ trợ quyết định tốt hơn như thế nào.

### Phân biệt các hoạt động sau incident

| Hoạt động | Mục đích | Kết quả |
|---|---|---|
| Incident closure | Xác nhận tác động khẩn cấp đã được kiểm soát và các điều kiện đóng đạt | Incident record hoàn chỉnh |
| Post-incident review | Phân tích diễn biến, tác động, yếu tố góp phần và bài học | PIR report |
| Corrective action tracking | Theo dõi thay đổi được thống nhất sau review | Action register có owner/deadline/evidence |
| Problem management | Xử lý nguyên nhân hoặc vấn đề có tính lặp lại, xuyên dịch vụ | Problem record và kế hoạch dài hạn |
| Reliability improvement | Cải thiện resilience, observability, capacity và quy trình | Thay đổi có thể đo lường |

Các hoạt động có thể liên kết trong cùng workflow nhưng không nên coi việc đóng incident là bằng chứng rằng hành động khắc phục đã hoàn thành.

## 2. Xác định incident nào cần PIR

Không phải mọi cảnh báo hoặc lỗi nhỏ đều cần một cuộc họp PIR đầy đủ. Cần có tiêu chí rõ để chọn mức review tương xứng với tác động và giá trị học hỏi.

### Trigger thường dùng

Tổ chức có thể yêu cầu PIR khi:

- Incident đạt severity hoặc impact tier đã quy định.
- Availability, latency hoặc business SLI vi phạm SLO đáng kể.
- Có mất dữ liệu, dữ liệu sai, giao dịch trùng hoặc ảnh hưởng bảo mật.
- Một dependency hoặc vùng triển khai gây gián đoạn nhiều service.
- Incident kéo dài, cần nhiều nhóm hoặc escalation cấp cao.
- Rollback, failover, restore hoặc recovery không diễn ra như dự kiến.
- Có near miss cho thấy một lỗi nhỏ có thể dẫn tới tác động lớn.
- Một incident tương tự tái diễn sau hành động khắc phục trước đó.
- Khách hàng, cơ quan quản lý hoặc lãnh đạo yêu cầu đánh giá.

### Chọn mức độ review

| Mức review | Khi phù hợp | Cách thực hiện |
|---|---|---|
| Lightweight review | Tác động thấp, nguyên nhân và xử lý đơn giản | Ghi nhận timeline, bài học và action ngắn |
| Standard PIR | Incident ảnh hưởng rõ tới SLI/SLO hoặc cần nhiều người xử lý | Buổi review có facilitator, evidence và action register |
| Major incident review | Tác động lớn, kéo dài, liên dịch vụ hoặc có rủi ro dữ liệu/bảo mật | Review đa nhóm, phân tích sâu, phê duyệt action và theo dõi lãnh đạo |
| Thematic review | Nhiều incident cùng mẫu hoặc cùng control gap | Tổng hợp nhiều incident để tìm xu hướng và vấn đề hệ thống |

Mức review phải được xác định từ policy và impact thực tế. Không giảm mức review chỉ vì incident đã được khắc phục nhanh hoặc không có khiếu nại; cũng không cần tạo một cuộc họp lớn cho sự kiện không có giá trị học hỏi tương ứng.

### Thời điểm thực hiện

Đặt review sau khi dịch vụ đã ổn định và người tham gia có đủ thông tin để trao đổi. Không trì hoãn quá lâu khiến log, quyết định và bối cảnh bị quên. Có thể bắt đầu thu thập evidence ngay sau incident, tổ chức review trong cửa sổ theo policy, rồi theo dõi các action dài hạn riêng.

Nếu điều tra bảo mật hoặc pháp lý còn đang diễn ra, thống nhất phạm vi và người được phép tham gia. PIR vận hành không được làm mất hoặc thay đổi bằng chứng của một cuộc điều tra đang mở.

## 3. Chuẩn bị hồ sơ và bằng chứng trước buổi review

Facilitator cần gửi trước một gói thông tin chung để buổi review tập trung vào phân tích thay vì dành thời gian tìm log hoặc tranh luận về mốc thời gian.

### Hồ sơ incident

Thu thập:

- Incident ID, severity, service và môi trường bị ảnh hưởng.
- Thời điểm phát hiện, xác nhận, mitigation, recovery và closure.
- Người chỉ huy, các nhóm tham gia và escalation.
- Mô tả triệu chứng và phạm vi ảnh hưởng đã xác nhận.
- Customer/business impact và số lượng đối tượng bị ảnh hưởng nếu đo được.
- SLI/SLO, error budget và telemetry trong cửa sổ incident.
- Các thay đổi gần thời điểm incident: release, config, migration, policy và dependency.
- Hành động đã thực hiện, kết quả và lý do chọn.
- Trạng thái communication với khách hàng và stakeholder.
- Các vấn đề còn mở hoặc biện pháp tạm thời.

### Bằng chứng kỹ thuật

- Dashboard, metric và alert history.
- Log, trace, correlation ID và deployment event.
- Queue depth, oldest message age, retry và dead-letter nếu liên quan.
- Database state, query/lock metrics, migration và backup reference.
- Network, DNS, certificate và dependency health.
- Audit log cho thao tác đặc quyền hoặc thay đổi production.
- Runbook version đã được sử dụng.
- Change record, approval và pipeline/artifact reference.
- Kết quả rollback, failover, restore hoặc recovery exercise liên quan.

### Bảo toàn và xử lý dữ liệu

Ghi rõ nguồn, khoảng thời gian, timezone, người thu thập và reference tới evidence. Không sửa log hoặc screenshot để làm timeline trông nhất quán. Nếu có khoảng trống telemetry, ghi rõ dữ liệu nào không có và mức độ ảnh hưởng tới kết luận.

Ẩn hoặc loại bỏ token, secret, dữ liệu cá nhân và nội dung khách hàng không cần thiết. PIR nên dùng reference có kiểm soát truy cập thay vì sao chép toàn bộ payload nhạy cảm vào tài liệu chia sẻ rộng.

### Tài liệu chuẩn bị

Gửi trước:

- Incident summary trung lập, có mốc thời gian và tác động.
- Danh sách câu hỏi cần làm rõ.
- Link evidence đã được phân quyền.
- Runbook và version liên quan.
- Các action đã được tạo trong lúc incident.
- Agenda và mục tiêu review.

Người tham gia cần biết buổi review tập trung vào học hỏi và cải thiện hệ thống. Không yêu cầu họ chuẩn bị một bản tự kiểm điểm cá nhân.

## 4. Chọn người tham gia và vai trò facilitator

PIR cần người hiểu hệ thống và người có góc nhìn vận hành, nhưng không nhất thiết mời mọi người từng nhận một alert. Chọn thành phần đủ để giải thích quyết định và tác động.

### Vai trò chính

- **Facilitator:** điều phối, giữ cuộc thảo luận theo bằng chứng, khuyến khích trao đổi cởi mở và ngăn việc quy lỗi cá nhân.
- **Incident commander:** giải thích mục tiêu, quyết định và cách điều phối trong incident.
- **Service owner/technical lead:** mô tả kiến trúc, failure mode, dependency và trạng thái dịch vụ.
- **On-call/responders:** cung cấp bối cảnh triage, thao tác, thông tin có sẵn và khó khăn thực tế.
- **Operations/SRE:** đánh giá alert, SLI/SLO, capacity, runbook và recovery.
- **Security/data/network/platform owner:** tham gia khi domain của họ góp phần vào sự kiện.
- **Scribe:** ghi nhận timeline, phát hiện, quyết định và action.
- **Action owner:** nhận trách nhiệm cho hành động được giao và làm rõ nguồn lực/dependency.

### Vai trò của facilitator

Facilitator không cần là người có quyền kết luận mọi nguyên nhân. Họ cần:

- Phân biệt sự kiện đã xác nhận với giả thuyết.
- Hỏi về thông tin và điều kiện tại thời điểm quyết định.
- Làm rõ các góc nhìn khác nhau mà không ép đồng thuận giả tạo.
- Giữ phạm vi đúng mục tiêu và thời lượng.
- Ghi nhận cả điều đã hoạt động tốt.
- Chuyển nhận định chung thành câu hỏi có thể kiểm tra.
- Đảm bảo action có owner, deadline và tiêu chí xác minh.

Nếu facilitator trực tiếp tham gia incident hoặc có lợi ích trong kết luận, cân nhắc người điều phối độc lập để tăng tính khách quan.

## 5. Xây dựng timeline dựa trên bằng chứng

Timeline là nền tảng để hiểu sự kiện. Nó cần mô tả không chỉ thời điểm hệ thống lỗi mà cả lúc con người và hệ thống phát hiện, quyết định và thực hiện hành động.

### Các mốc nên có

- T0: điều kiện hoặc thay đổi đầu tiên liên quan incident.
- Detection: alert hoặc người dùng đầu tiên phát hiện.
- Acknowledgement: on-call xác nhận tiếp nhận.
- Triage: incident được phân loại và phạm vi ban đầu được xác định.
- Declaration: incident được tuyên bố và chỉ huy được chỉ định.
- Mitigation: hành động đầu tiên làm giảm tác động.
- Recovery: SLI/chức năng trở lại ngưỡng chấp nhận.
- Validation: xác minh dữ liệu và nghiệp vụ sau phục hồi.
- Communication: thông báo quan trọng tới stakeholder/khách hàng.
- Resolution/closure: điều kiện đóng incident được đáp ứng.

Không phải incident nào cũng có đủ mọi mốc. Ghi “không xác định” khi không có bằng chứng thay vì ước lượng chính xác giả tạo.

### Timeline table

| Thời điểm (UTC) | Sự kiện | Nguồn bằng chứng | Mức chắc chắn |
|---|---|---|---|
| 09:12 | Deployment bắt đầu | Pipeline event | Cao |
| 09:18 | Error rate vượt ngưỡng | Monitoring alert | Cao |
| 09:21 | On-call acknowledge | Paging record | Cao |
| 09:29 | Incident commander tuyên bố incident | Incident record | Cao |
| 09:42 | Rollout dừng | Deployment audit event | Cao |
| 10:05 | Traffic chuyển về phiên bản ổn định | Load balancer/deployment event | Cao |
| 10:17 | Synthetic transaction thành công | Test result | Cao |
| 10:30 | SLI trở về ngưỡng | Metrics dashboard | Cao |

Ví dụ trên chỉ minh họa cách ghi. Mốc thực tế phải lấy từ hệ thống nguồn và giữ timezone nhất quán.

### Xử lý timestamp và mâu thuẫn

Các hệ thống có thể dùng event time và ingestion time khác nhau. Đồng hồ có thể lệch hoặc log đến trễ. Khi hai nguồn không khớp:

- Giữ cả timestamp gốc và timestamp nhận.
- Ghi nguồn được ưu tiên và lý do.
- Dùng sequence, trace ID, request ID hoặc change ID để đối chiếu.
- Đánh dấu khoảng thời gian chưa chắc chắn.
- Không sửa nguồn dữ liệu để khớp với câu chuyện đã hình thành.

### Timeline mô tả cả điều chưa xảy ra

Ghi nhận khi alert không phát, dashboard không có dữ liệu, escalation không được kích hoạt hoặc runbook không được tìm thấy. Sự vắng mặt của một tín hiệu có thể là yếu tố góp phần quan trọng.

## 6. Định lượng tác động tới người dùng và SLO

PIR cần trả lời incident ảnh hưởng điều gì, trong bao lâu và mức độ bao nhiêu. “Dịch vụ chậm” hoặc “một số người dùng bị ảnh hưởng” không đủ để ưu tiên action.

### Tác động kỹ thuật

- Availability và tỷ lệ request thành công.
- p95/p99 latency.
- Throughput và saturation.
- Queue backlog, oldest message age và deadline miss.
- Error budget consumed/burn rate.
- Database, storage, network và dependency health.
- Thời gian phát hiện, mitigation và recovery.

### Tác động nghiệp vụ

- Số giao dịch thất bại, chậm hoặc trùng.
- Số đơn hàng, thanh toán, hóa đơn hoặc job bị ảnh hưởng.
- Số tenant/region/nhóm người dùng bị tác động.
- Dữ liệu mất, sai hoặc cần đối soát.
- Side effect bên ngoài như email, webhook hoặc payment provider.
- Thời gian tồn đọng và công việc cần xử lý bù.

### Tách phạm vi đã biết và chưa biết

Ghi rõ:

- Số liệu xác nhận từ telemetry hoặc business record.
- Ước lượng và phương pháp tính.
- Nhóm đối tượng chưa thể xác định.
- Khoảng thời gian thiếu dữ liệu.
- Giả định được dùng để ước lượng.

Không nhân tỷ lệ lỗi trung bình với toàn bộ traffic nếu lỗi chỉ ảnh hưởng một route hoặc tenant. Không kết luận không mất dữ liệu chỉ vì database availability bình thường; cần đối soát nghiệp vụ khi phù hợp.

## 7. Phân tích yếu tố góp phần theo hướng không đổ lỗi

Incident thường hình thành từ nhiều điều kiện cùng lúc: thay đổi, thiết kế, alert, dependency, giới hạn capacity, thiếu runbook và áp lực vận hành. Tìm một “lỗi con người” duy nhất hiếm khi tạo ra biện pháp phòng ngừa có hiệu quả.

### Câu hỏi phân tích

- Điều kiện nào làm sự cố có thể xảy ra?
- Vì sao thay đổi hoặc lỗi không bị phát hiện trước production?
- Hệ thống đã có những guardrail nào và vì sao chúng không đủ?
- Người phản ứng có thông tin gì tại thời điểm quyết định?
- Runbook và quyền truy cập có phù hợp không?
- Vì sao mitigation mất từng ấy thời gian?
- Điều gì làm phạm vi ảnh hưởng lớn hơn?
- Có cơ hội phát hiện hoặc giảm tác động sớm hơn không?
- Hành động nào đã giúp phục hồi nhanh?

### Nhóm yếu tố góp phần

- Architecture/design: single point of failure, coupling, isolation và fallback.
- Change/release: rollout, compatibility, migration và validation.
- Capacity/performance: headroom, saturation, queue và quota.
- Dependency: timeout, retry, circuit breaker và vendor failure.
- Observability: missing metric, alert threshold, trace/log gap và dashboard.
- Process: approval, change window, escalation và communication.
- People/knowledge: training, skill coverage, fatigue và handoff.
- Security/data: privilege, secret, integrity, backup và audit.

### Dùng 5 Whys và sơ đồ nguyên nhân

5 Whys có thể giúp đi sâu từ triệu chứng tới điều kiện hệ thống, nhưng không nên buộc mọi incident thành một chuỗi tuyến tính. Có thể dùng fishbone hoặc causal graph để thể hiện nhiều nhánh cùng góp phần.

Ví dụ:

1. Queue backlog tăng vì completion rate giảm.
2. Completion rate giảm vì consumer chờ payment provider.
3. Provider chậm và retry concurrency tăng.
4. Retry policy không giới hạn tổng concurrency khi provider suy giảm.
5. Capacity test trước release không mô phỏng tình huống provider chậm kéo dài.

Phát hiện có ích không phải “consumer xử lý chậm”, mà là các giới hạn retry, dependency simulation và backpressure chưa được kiểm chứng.

### Phân biệt nguyên nhân, yếu tố góp phần và hệ quả

- **Trigger:** sự kiện khởi đầu hoặc thay đổi làm điều kiện lỗi xuất hiện.
- **Contributing factor:** điều kiện làm khả năng xảy ra hoặc mức độ tác động tăng.
- **Control gap:** biện pháp phòng ngừa/phát hiện/giảm thiểu thiếu hoặc không hiệu quả.
- **Impact:** hậu quả tới người dùng, dữ liệu hoặc dịch vụ.

Một incident có thể có nhiều trigger hoặc không thể xác định một trigger duy nhất. Dùng cách diễn đạt “các yếu tố được xác nhận” khi evidence chưa đủ để khẳng định một nguyên nhân gốc duy nhất.

## 8. Xem xét khả năng phát hiện và phản ứng

PIR cần đánh giá cả chất lượng phản ứng, không chỉ lỗi kỹ thuật ban đầu.

### Detection

- Alert có phát đúng lúc không?
- Tín hiệu có gắn với SLI/SLO hoặc tác động nghiệp vụ không?
- Có người dùng báo trước monitoring không?
- Alert có đủ context để triage không?
- Có khoảng trống log, metric, trace hoặc audit không?

### Triage và coordination

- Severity có được chọn đúng không?
- Incident commander và owner có được chỉ định nhanh không?
- Có nhiều nhóm cùng điều tra một việc mà thiếu điều phối không?
- Handoff có đủ trạng thái và next action không?
- Có escalation tới đúng specialist không?

### Mitigation và recovery

- Runbook có đúng version và dễ tìm không?
- Người trực có quyền và công cụ cần thiết không?
- Có rollback/failover/feature flag phù hợp không?
- Hành động có làm phát sinh side effect hoặc rủi ro dữ liệu không?
- Recovery đã được xác minh ở cấp nghiệp vụ chưa?

### Communication

- Stakeholder có được cập nhật đúng tần suất không?
- Thông tin có phân biệt sự thật, giả thuyết và ước lượng không?
- Khách hàng có nhận được thông tin phù hợp không?
- Thời điểm service restored và incident closed có được truyền đạt chính xác không?

Ghi nhận điều đã làm tốt như alert hữu ích, người backup tiếp quản nhanh hoặc runbook có bước xác minh rõ. Những yếu tố tích cực cần được giữ lại trong quy trình.

## 9. Chuyển phát hiện thành corrective action

Một finding chỉ có giá trị khi dẫn tới thay đổi cụ thể hoặc quyết định chấp nhận rủi ro có thẩm quyền. Tránh action chung như “improve monitoring”, “review process” hoặc “train team” mà không nêu kết quả cần đạt.

### Các nhóm hành động

- **Prevent:** giảm khả năng incident xảy ra, như validation, compatibility check hoặc policy guardrail.
- **Detect:** phát hiện sớm hơn, như SLI, alert, audit hoặc synthetic check.
- **Mitigate:** giới hạn blast radius, như bulkhead, rate limit, isolation và feature flag.
- **Recover:** giảm thời gian phục hồi, như rollback automation, backup/restore test và failover.
- **Learn/coordinate:** cải thiện runbook, ownership, training, handoff và communication.

### Cấu trúc một action tốt

Một corrective action nên có:

- Finding: phát hiện nào từ PIR cần giải quyết.
- Desired outcome: trạng thái hoặc rủi ro cần thay đổi.
- Scope: service, component, environment và nhóm chịu ảnh hưởng.
- Action: việc cụ thể sẽ được thực hiện.
- Owner: một cá nhân hoặc vai trò chịu trách nhiệm cuối cùng.
- Collaborators: nhóm cần hỗ trợ.
- Priority/risk: mức độ và lý do ưu tiên.
- Due date: ngày hoàn thành dự kiến.
- Dependencies: quyết định, ngân sách hoặc thay đổi liên quan.
- Acceptance criteria: điều kiện để coi implementation hoàn tất.
- Verification method: cách kiểm tra hiệu quả.
- Evidence reference: link tới PR, test, exercise, dashboard hoặc change record.

### Viết action có thể kiểm chứng

| Action mơ hồ | Action có thể kiểm chứng |
|---|---|
| Cải thiện alert queue | Tạo alert oldest-message-age theo SLO 2 phút, thêm owner/runbook và kiểm thử bằng backlog rehearsal |
| Tăng độ tin cậy database | Thiết lập và diễn tập restore trên staging, chứng minh RTO/RPO mục tiêu bằng evidence |
| Đào tạo on-call | Hai backup hoàn thành exercise rollback và được reviewer xác nhận theo skill matrix |
| Sửa quy trình release | Thêm schema compatibility gate và chứng minh pipeline chặn migration không tương thích |
| Tăng observability | Liên kết trace ID với structured log và kiểm thử drill-down qua ba service |

Action nên mô tả kết quả, không áp đặt giải pháp trước khi đánh giá lựa chọn. Có thể ghi hypothesis và yêu cầu discovery khi chưa đủ dữ liệu để chọn giải pháp.

## 10. Ưu tiên hành động theo rủi ro

Không thể xử lý mọi finding cùng lúc. Ưu tiên cần phản ánh mức rủi ro còn lại, khả năng tái diễn, phạm vi ảnh hưởng và mức độ dễ phát hiện.

### Tiêu chí ưu tiên

- Severity và blast radius của incident.
- Khả năng tái diễn và mức độ phơi nhiễm hiện tại.
- Ảnh hưởng tới SLO, dữ liệu, bảo mật hoặc nghĩa vụ nghiệp vụ.
- Khả năng phát hiện trước khi tác động xảy ra.
- Mức độ phụ thuộc vào một người hoặc một thành phần.
- Độ khó đảo ngược và thời gian phục hồi.
- Chi phí, độ phức tạp và dependency của giải pháp.

### Phân nhóm tham khảo

| Mức | Cách xử lý |
|---|---|
| Critical | Giảm thiểu ngay hoặc có risk acceptance rõ ràng; theo dõi cấp quản lý |
| High | Có owner và deadline gần; review tiến độ thường xuyên |
| Medium | Đưa vào backlog có kế hoạch và kiểm tra tại reliability review |
| Low | Gộp với cải tiến liên quan hoặc xử lý theo capacity |

Các mức phải được ánh xạ với policy của tổ chức. Không chỉ dùng điểm số tổng hợp nếu một rủi ro dữ liệu/bảo mật nghiêm trọng có thể bị che bởi các tiêu chí khác.

### Tách immediate mitigation và long-term fix

Một action có thể có hai phần:

- Mitigation tạm thời để giảm rủi ro ngay, ví dụ giảm concurrency hoặc bật guardrail.
- Permanent fix để xử lý nguyên nhân hệ thống, ví dụ sửa retry policy và thêm test dependency failure.

Ghi rõ thời hạn hết hiệu lực, owner và điều kiện loại bỏ mitigation tạm thời. Không để workaround trở thành cấu hình vĩnh viễn mà không được review.

## 11. Giao owner, deadline và nguồn lực

Mỗi action cần một accountable owner duy nhất để tránh tình trạng nhiều nhóm cùng được ghi tên nhưng không ai chịu trách nhiệm theo dõi.

### Owner và collaborator

- Owner chịu trách nhiệm đưa action tới acceptance criteria.
- Collaborator cung cấp thay đổi hoặc chuyên môn cần thiết.
- Reviewer xác minh chất lượng kỹ thuật và phạm vi.
- Approver chấp nhận thay đổi/rủi ro theo policy.
- Action coordinator theo dõi portfolio nếu có nhiều nhóm.

Owner có thể là vai trò hoặc thành viên cụ thể theo hệ thống quản lý công việc. Nếu người nhận thay đổi nhóm, phải chuyển giao owner và xác nhận lại deadline.

### Đặt deadline thực tế

Deadline cần dựa trên:

- Mức rủi ro và thời gian có thể chấp nhận.
- Độ phức tạp và dependency.
- Nguồn lực đã cam kết.
- Change window và yêu cầu kiểm thử.
- Mức độ cần mitigation trước khi permanent fix hoàn tất.

Không đặt deadline tùy ý chỉ để action register trông gọn. Nếu không thể đáp ứng, owner phải nêu blocker, biện pháp tạm thời và ngày đánh giá lại.

### Acceptance criteria và verification

“PR merged” hoặc “ticket closed” không nhất thiết chứng minh rủi ro đã giảm. Ví dụ, action thêm alert chỉ hoàn tất khi rule hoạt động, page tới đúng owner, runbook truy cập được và test chứng minh điều kiện phát hiện.

Tách:

- Implementation complete: thay đổi đã triển khai.
- Verification complete: tiêu chí đã được kiểm tra.
- Effectiveness confirmed: có bằng chứng rủi ro hoặc xác suất/tác động đã giảm.

Với một số action, effectiveness chỉ có thể xác nhận qua thời gian quan sát hoặc exercise tiếp theo. Ghi trạng thái này rõ ràng.

## 12. Theo dõi corrective action tới khi đóng

Action register cần là nguồn chuẩn để xem tình trạng, owner, deadline, blocker và bằng chứng. Danh sách trong biên bản họp hoặc chat không đủ cho nhiều nhóm và thời gian dài.

### Trạng thái tham khảo

- Proposed: mới đề xuất, chưa được chấp nhận.
- Accepted: đã được duyệt đưa vào kế hoạch.
- Planned: đã có owner, priority và deadline.
- In Progress: đang thực hiện.
- Blocked: không thể tiếp tục vì dependency hoặc quyết định.
- Implemented: thay đổi đã triển khai, chờ xác minh.
- Verified: acceptance criteria đã được kiểm tra.
- Effectiveness Review: đang theo dõi tác động sau triển khai.
- Closed: owner/reviewer xác nhận bằng chứng và rủi ro còn lại.
- Risk Accepted: rủi ro được người có thẩm quyền chấp nhận trong thời hạn xác định.
- Rejected/Duplicate: không thực hiện, có lý do và tham chiếu action khác nếu phù hợp.

Không chuyển thẳng từ In Progress sang Closed nếu chưa có bằng chứng theo tiêu chí đã định. Action Risk Accepted cần có approver, rationale, expiry/review date và mitigation.

### Các trường của action register

| Trường | Mục đích |
|---|---|
| action_id | Định danh ổn định |
| incident_id | Incident/PIR tạo ra action |
| finding_id | Finding liên quan |
| description | Việc cần làm và kết quả mong đợi |
| priority | Mức ưu tiên theo rủi ro |
| owner | Một người/role accountable |
| collaborators | Nhóm hỗ trợ |
| created_at/due_date | Ngày tạo và hạn hoàn thành |
| status | Trạng thái workflow |
| blocker/dependency | Trở ngại hoặc công việc phụ thuộc |
| acceptance_criteria | Điều kiện hoàn tất implementation |
| verification/evidence | Cách và bằng chứng xác minh |
| reviewer/approver | Người xác nhận |
| last_updated_at | Ngày cập nhật gần nhất |
| risk_acceptance | Thông tin chấp nhận rủi ro nếu có |

### Review định kỳ

Trong reliability review hoặc operational review, kiểm tra:

- Action critical/high đang mở.
- Action quá hạn và số ngày overdue.
- Action bị block và người có thể gỡ blocker.
- Action đã implemented nhưng chưa verified.
- Action lặp lại từ nhiều incident.
- Action đóng nhưng incident cùng dạng vẫn tái diễn.
- Risk acceptance sắp hết hạn.

Escalate action quá hạn theo risk tier. Không tự động hạ priority chỉ vì deadline đã bị lỡ.

## 13. Kiểm chứng hiệu quả sau khi triển khai action

Một action có thể được thực hiện đúng nhưng không giảm được rủi ro dự kiến. Vì vậy, cần xác minh cả implementation lẫn outcome.

### Các phương pháp xác minh

- Test tự động hoặc integration test.
- Load/failure test.
- Game day hoặc recovery exercise.
- Alert simulation và paging test.
- Runbook walkthrough với người trực khác.
- Audit/permission verification.
- SLI/SLO và incident trend trong cửa sổ quan sát.
- Review cấu hình/runtime state.
- Kiểm tra dữ liệu hoặc reconciliation.

### Đặt trước tiêu chí hiệu quả

Ví dụ:

- Detection time giảm từ 12 phút xuống dưới 3 phút trong alert exercise.
- Rollback rehearsal đạt RTO đã phê duyệt.
- Không có message critical vượt deadline trong workload test.
- Hai backup có thể hoàn tất recovery procedure mà không cần chuyên gia duy nhất.
- Alert mới phát hiện lỗi trong test và page đúng primary/secondary.

Chỉ số cụ thể phải lấy từ baseline, SLO và rủi ro của dịch vụ. Tránh chọn mục tiêu không đo được hoặc không liên quan tới finding.

### Cửa sổ quan sát

Một số thay đổi cần quan sát qua nhiều release, chu kỳ tải hoặc incident window. Ghi:

- Baseline trước action.
- Ngày triển khai.
- Cửa sổ đánh giá.
- Các yếu tố gây nhiễu như traffic, dependency hoặc architecture change.
- Kết quả và mức độ tin cậy.
- Quyết định giữ, điều chỉnh hoặc thay thế action.

Không kết luận action thành công chỉ vì incident chưa tái diễn trong vài ngày nếu loại sự kiện đó vốn hiếm. Có thể dùng exercise hoặc fault injection an toàn để tạo bằng chứng sớm hơn.

## 14. Xử lý action trễ, bị block hoặc không còn phù hợp

Action backlog là một phần của rủi ro vận hành. Nếu action critical tồn tại lâu mà không có mitigation, việc PIR hoàn tất không có nghĩa tổ chức đã giảm rủi ro.

### Khi action quá hạn

1. Owner cập nhật lý do và trạng thái thực tế.
2. Đánh giá rủi ro còn lại và mức phơi nhiễm hiện tại.
3. Xác định mitigation tạm thời có hiệu lực.
4. Đề xuất deadline mới và nguồn lực cần thiết.
5. Escalate tới owner/approver phù hợp theo policy.
6. Ghi quyết định và người chấp nhận rủi ro nếu chưa thể sửa.

### Khi action bị block

- Ghi dependency cụ thể, không chỉ ghi “đang chờ”.
- Chỉ định nhóm có thể gỡ blocker.
- Tách phần có thể làm độc lập.
- Xem xét giải pháp thay thế hoặc mitigation.
- Đặt ngày review blocker.

### Khi action không còn phù hợp

Một finding có thể được giải quyết bằng kiến trúc mới hoặc một action khác. Khi hủy/merge action:

- Ghi lý do.
- Liên kết action thay thế hoặc change đã xử lý.
- Xác nhận finding gốc không còn bỏ ngỏ.
- Có reviewer/owner chấp thuận.

Không xóa action khỏi register chỉ để giảm số lượng backlog.

## 15. Tổ chức buổi PIR hiệu quả

Một agenda có cấu trúc giúp cuộc họp giữ được trọng tâm và tạo đầu ra cụ thể.

### Agenda tham khảo

1. Nêu mục tiêu, nguyên tắc không đổ lỗi và phạm vi.
2. Tóm tắt impact, severity và SLI/SLO.
3. Xác nhận timeline và evidence.
4. Phân tích trigger, contributing factors và control gaps.
5. Đánh giá detection, response, mitigation, recovery và communication.
6. Ghi nhận điều đã hoạt động tốt và cần duy trì.
7. Đề xuất corrective actions và mitigation.
8. Xác định priority, owner, deadline và acceptance criteria.
9. Chốt reviewer, verification method và ngày follow-up.
10. Xác nhận nội dung report, audience và cách chia sẻ.

### Câu hỏi giúp thảo luận sâu

- Điều gì khiến incident có thể xảy ra trong điều kiện đó?
- Thông tin nào đã có tại thời điểm quyết định?
- Có lựa chọn nào khác khả thi với thông tin lúc đó không?
- Điều gì khiến alert không phát hiện hoặc phát hiện muộn?
- Runbook có phản ánh thực tế và quyền của người trực không?
- Có dependency hoặc capacity limit nào chưa được kiểm thử?
- Hành động nào đã giảm tác động hiệu quả?
- Nếu cùng điều kiện xảy ra ngày mai, điều gì sẽ khác?

### Quản lý bất đồng

Nếu các nhóm có nhận định khác nhau:

- Ghi riêng từng giả thuyết.
- Nêu evidence cần để phân biệt.
- Chỉ định người thu thập evidence bổ sung.
- Không ép kết luận khi chưa đủ cơ sở.
- Cập nhật report khi có thông tin mới.

Một PIR có thể có finding “chưa xác định” nếu dữ liệu không đủ. Nêu rõ khoảng trống và action cải thiện observability thay vì tạo một root cause chắc chắn giả tạo.

## 16. Viết PIR report và chia sẻ bài học

Report cần đủ thông tin để người không tham gia incident hiểu tác động, diễn biến, phát hiện và hành động.

### Cấu trúc report

- Executive summary.
- Service, environment, incident ID và severity.
- Customer/business impact và SLI/SLO.
- Detection, response, mitigation và recovery timeline.
- Technical narrative và dependency.
- Trigger, contributing factors và control gaps.
- Điều đã hoạt động tốt.
- Corrective actions và mitigation.
- Owner, priority, due date và verification.
- Evidence links và giới hạn dữ liệu.
- Risk acceptance hoặc vấn đề còn mở.

### Chia sẻ theo audience

- Service team: chi tiết kỹ thuật và action triển khai.
- Operations/on-call: thay đổi runbook, alert và escalation.
- Platform/security/data: finding thuộc domain và dependency.
- Leadership: tác động, rủi ro còn lại, action critical và quyết định cần hỗ trợ.
- Customer/stakeholder: thông tin phù hợp về tác động và biện pháp cải thiện, theo communication policy.

Không chia sẻ raw log, credential, thông tin cá nhân hoặc chi tiết có thể làm tăng rủi ro bảo mật trong report rộng. Dùng evidence reference và quyền truy cập phù hợp.

### Biến bài học thành thay đổi tổ chức

Nếu nhiều service cùng gặp một pattern, đưa finding vào thematic review hoặc reliability initiative. Ví dụ, nhiều incident do retry storm có thể cần một chuẩn retry/backoff toàn nền tảng thay vì mỗi team tự sửa riêng.

## 17. Theo dõi xu hướng chất lượng PIR và action

Đo lường quy trình review giúp phát hiện nơi tổ chức đang học chậm hoặc không chuyển được finding thành cải thiện.

### Chỉ số quy trình

- Tỷ lệ incident đủ điều kiện có PIR.
- Thời gian từ incident closure tới PIR.
- Thời gian từ PIR tới action được assign.
- Tỷ lệ action có owner, deadline và acceptance criteria.
- Tỷ lệ action critical/high đúng hạn.
- Số action overdue và thời gian overdue.
- Tỷ lệ action implemented nhưng chưa verified.
- Tỷ lệ action được xác nhận hiệu quả.
- Tỷ lệ action bị mở lại hoặc thay thế.

### Chỉ số outcome

- Tần suất incident lặp lại theo contributing factor.
- SLI/SLO và error budget trend.
- Detection/mitigation/recovery time.
- Tỷ lệ rollback/restore exercise đạt mục tiêu.
- Alert actionable rate.
- Tỷ lệ runbook được kiểm chứng.
- Mức độ phụ thuộc vào một người hoặc một thành phần.

Không tối ưu quy trình chỉ để tăng tỷ lệ đóng action. Đóng nhanh mà không xác minh có thể làm chỉ số đẹp nhưng rủi ro không giảm. Cần đọc metric cùng với nội dung finding, mức độ nghiêm trọng và chất lượng evidence.

## 18. Ví dụ: PIR sau incident backlog của Order Service

Giả sử một release làm tăng retry concurrency của payment worker. Payment provider chậm trong giờ cao điểm, consumer retry nhiều hơn, completion rate giảm dưới arrival rate và oldest message age vượt deadline nghiệp vụ. Người dùng thấy trạng thái đơn hàng cập nhật chậm; một số payment operation cần reconciliation.

### Tóm tắt bằng chứng

- Alert queue depth phát sau khi backlog đã tăng đáng kể.
- Oldest message age chưa có alert.
- Trace cho thấy payment call chậm và retry lặp.
- Dashboard thể hiện completion rate thấp hơn arrival rate.
- Runbook có bước tăng consumer nhưng không nêu giới hạn quota provider.
- On-call dừng rollout và giảm concurrency; backlog bắt đầu drain sau khi provider ổn định.
- Reconciliation xác nhận một nhóm operation có trạng thái chưa rõ cần kiểm tra.

### Phân tích

Các yếu tố góp phần:

- Retry policy không giới hạn concurrency theo trạng thái dependency.
- Capacity test không mô phỏng provider latency kéo dài.
- Alert tập trung vào queue depth, thiếu oldest age và growth rate.
- Runbook chưa có hướng dẫn phân biệt consumer bottleneck với provider quota.
- Backup on-call chưa thực hành reconciliation.

Không kết luận “on-call tăng consumer sai”. Người trực đã làm theo runbook hiện hành; review cần cải thiện hướng dẫn và telemetry để lựa chọn an toàn hơn.

### Corrective action

| ID | Hành động | Priority | Owner | Acceptance/verification |
|---|---|---|---|---|
| ACT-01 | Thêm oldest-age và backlog-growth alert theo deadline SLO | High | Observability owner | Alert simulation page đúng primary/secondary |
| ACT-02 | Giới hạn retry concurrency, thêm backoff và jitter theo provider health | Critical | Payment team | Failure test không tạo retry storm |
| ACT-03 | Bổ sung provider quota và dependency capacity vào runbook | High | Service owner | On-call walkthrough hoàn thành |
| ACT-04 | Diễn tập reconciliation và đào tạo hai backup | High | Operations lead | Skill matrix và exercise evidence được cập nhật |
| ACT-05 | Bổ sung provider slowdown vào capacity test | Medium | Performance owner | Test report chứng minh backlog drain trong mục tiêu |

### Theo dõi

Action owner cập nhật trạng thái và evidence trong register. Sau khi ACT-01 và ACT-02 triển khai, nhóm chạy failure exercise. Chỉ đóng action sau khi alert phát đúng, retry được giới hạn và backlog có thể phục hồi mà không gây quá tải provider. Theo dõi thêm một cửa sổ production để xác nhận metric ổn định.

## 19. Mẫu action register

Có thể dùng một bảng hoặc hệ thống issue tracking làm nguồn chuẩn. Ví dụ YAML dưới đây chỉ minh họa cấu trúc:

~~~yaml
incident_id: "INC-2026-042"
pir:
  status: "published"
  facilitator_role: "reliability-lead"
  reviewed_at: "2026-12-01"
  evidence_ref: "PIR-EVIDENCE-042"
actions:
  - action_id: "ACT-01"
    finding_id: "F-03"
    description: "Alert oldest message age theo deadline SLO"
    priority: "high"
    owner: "observability-team"
    collaborators:
      - "order-service-team"
    due_date: "2026-12-15"
    status: "in_progress"
    acceptance_criteria: "Alert simulation page đúng on-call và có runbook link"
    verification_method: "alert-exercise"
    evidence_ref: null
    last_updated_at: "2026-12-01"
~~~

Mỗi action cần record độc lập để có thể lọc, phân công, nhắc hạn và tổng hợp trên nhiều incident. Không chỉ giữ danh sách trong một file PIR nếu tổ chức cần theo dõi action xuyên nhóm.

## 20. Bằng chứng cần có trong Operational Readiness Review

ORR cần xác nhận tổ chức có quy trình học hỏi sau incident và có thể chứng minh corrective action thực sự làm giảm rủi ro.

| Bằng chứng | Điều cần xác nhận |
|---|---|
| PIR policy | Trigger, severity, thời hạn và phạm vi review |
| Incident evidence package | Timeline, alert, metric, log, trace, change và impact |
| Facilitator/participant roles | Người điều phối, responder, owner và reviewer |
| PIR report | Impact, contributing factors, detection/response và lessons |
| Action register | Finding, action, priority, owner, due date và status |
| Acceptance criteria | Kết quả cụ thể để xác nhận implementation |
| Verification evidence | Test, exercise, alert simulation hoặc metric outcome |
| Overdue/escalation process | Cách xử lý action trễ, block và risk acceptance |
| Thematic review | Xu hướng lặp lại và action xuyên service |
| Learning dissemination | Runbook, alert, training và service standard đã cập nhật |
| Ownership | Người chịu trách nhiệm duy trì action và review hiệu quả |

### Câu hỏi ORR

- Incident đủ điều kiện có được review theo policy không?
- Evidence có thể dựng lại timeline và impact không?
- PIR có phân tích điều kiện hệ thống mà không quy lỗi cá nhân không?
- Finding có liên kết tới corrective action cụ thể không?
- Mỗi action có một owner, priority, due date và acceptance criteria không?
- Action critical/high quá hạn được escalation thế nào?
- Có phân biệt implementation complete và effectiveness confirmed không?
- Bằng chứng xác minh có thể truy cập và kiểm tra độc lập không?
- Action lặp lại được tổng hợp thành thematic improvement không?
- Runbook, alert, training và service catalog được cập nhật sau incident không?

Nếu action chỉ được đánh dấu complete khi ticket đóng mà không có bằng chứng hiệu quả, ORR chưa có đủ cơ sở để kết luận rủi ro đã được giảm.

## 21. Checklist trước khi kết thúc PIR và bàn giao action

Trước khi kết thúc review:

- [ ] Incident đủ điều kiện và mức review đã được xác định.
- [ ] Evidence được bảo toàn, có nguồn, timestamp và quyền truy cập phù hợp.
- [ ] Impact kỹ thuật và nghiệp vụ được định lượng hoặc nêu rõ giới hạn.
- [ ] Timeline phân biệt event time, detection, acknowledgement, mitigation và recovery.
- [ ] Trigger, contributing factors và control gaps dựa trên evidence.
- [ ] Đã ghi nhận điều hoạt động tốt và các điều kiện hỗ trợ phản ứng.
- [ ] Phân tích xem xét thông tin và điều kiện tại thời điểm quyết định.
- [ ] Mỗi finding quan trọng có corrective action hoặc risk decision.
- [ ] Action có owner, collaborator, priority, due date và acceptance criteria.
- [ ] Có verification method và evidence reference dự kiến.
- [ ] Mitigation tạm thời có expiry/review date và owner.
- [ ] Action register là nguồn chuẩn, có trạng thái và quy trình escalation.
- [ ] Action implemented chưa bị coi là verified khi chưa kiểm tra.
- [ ] Action overdue/blocked có quyết định và người chịu trách nhiệm.
- [ ] PIR report được chia sẻ đúng audience, không lộ dữ liệu nhạy cảm.
- [ ] Runbook, alert, SLI/SLO, training và service ownership được cập nhật khi cần.
- [ ] Có lịch follow-up để xác nhận effectiveness.

## Kết luận

Đánh giá sau sự cố biến một incident đã qua thành cơ hội cải thiện có thể kiểm chứng. Evidence và timeline giúp thống nhất điều đã xảy ra; phân tích không đổ lỗi làm rõ các điều kiện hệ thống; corrective action chuyển finding thành thay đổi có owner, priority, deadline và tiêu chí hoàn tất.

Action chỉ thực sự đóng khi implementation được xác minh và hiệu quả được đánh giá phù hợp với rủi ro. Theo dõi action overdue, blocked, lặp lại và risk acceptance giúp tổ chức nhìn thấy rủi ro còn tồn tại. Khi PIR, action register, runbook, alert và reliability review được liên kết, ORR có thể dựa trên bằng chứng rằng tổ chức không chỉ phục hồi sau incident mà còn học được cách giảm khả năng và tác động của sự cố tiếp theo.
