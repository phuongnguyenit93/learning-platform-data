# Thiết kế mục tiêu diễn tập theo năng lực cần kiểm chứng

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt mục tiêu học tập, mục tiêu diễn tập, mục tiêu kiểm chứng và mục tiêu cải tiến.
- Phân rã năng lực quản lý sự cố thành hành vi có thể quan sát trong điều kiện áp lực, thiếu dữ liệu và phối hợp nhiều nhóm.
- Viết mục tiêu diễn tập nêu rõ bối cảnh, hành động của người tham gia, tiêu chuẩn thực hiện, bằng chứng cần thu và giới hạn thời gian phù hợp.
- Chọn động từ mô tả hành vi đo được thay cho các từ mơ hồ như “hiểu”, “nắm vững” hoặc “biết”.
- Liên kết mục tiêu với vòng đời incident: phát hiện, phân cấp, Incident Command, điều tra, giảm thiểu, truyền thông, xác nhận phục hồi, handover và postmortem.
- Phân biệt mục tiêu về năng lực cá nhân, phối hợp nhóm, quy trình, công cụ và khả năng phục hồi của tổ chức.
- Chọn hình thức diễn tập, độ trung thực, inject, độ khó và vai trò phù hợp với mục tiêu cần kiểm chứng.
- Xác định tiêu chí đạt, ngưỡng thời gian, rubric, nguồn bằng chứng và cách chấm nhất quán.
- Thiết kế diễn tập an toàn, có phạm vi, quyền dừng, bảo vệ dữ liệu và hỗ trợ người tham gia.
- Chuyển kết quả diễn tập thành action có owner, deadline, mức ưu tiên và retest để cải thiện năng lực ứng phó.

Bài thuộc chương **Diễn tập và đào tạo** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ **phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu và xác nhận khôi phục**; đồng thời rèn **truyền thông trong tình huống khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó**. Bài này hướng dẫn cách thiết kế mục tiêu diễn tập sao cho mỗi buổi tập kiểm chứng được một năng lực cụ thể, tạo bằng chứng và thúc đẩy cải tiến thực tế.

> **Nguyên tắc:** Một mục tiêu diễn tập tốt mô tả điều người tham gia phải làm được trong một bối cảnh cụ thể, mức chất lượng cần đạt và bằng chứng để xác nhận. “Tổ chức một buổi diễn tập sự cố” là hoạt động; “IC phân cấp mức độ, chỉ định vai trò và phát thông báo đầu tiên trong thời hạn của runbook, với đủ impact, unknowns và mốc cập nhật” mới là mục tiêu có thể kiểm chứng.

## 1. Vì sao phải bắt đầu từ năng lực?

Một buổi diễn tập có thể sôi nổi, nhiều người tham gia và kéo dài vài giờ nhưng vẫn không chứng minh tổ chức ứng phó tốt hơn. Nếu không xác định năng lực cần kiểm chứng trước, nhóm dễ chọn một kịch bản hấp dẫn rồi mới tìm cách chấm điểm. Kết quả thường là:

- Người tham gia nhớ câu chuyện nhưng không thể hiện hành vi cần thiết.
- Người quan sát chấm theo cảm nhận hoặc phong cách cá nhân.
- Các nhóm tranh luận nguyên nhân kỹ thuật thay vì thực hành quyết định.
- Buổi tập kết thúc mà không biết runbook, quyền hạn hoặc kênh liên lạc có hoạt động không.
- Action sau diễn tập quá chung chung như “đào tạo thêm” hoặc “cải thiện quy trình”.
- Lần diễn tập sau lặp lại cùng lỗi vì không có tiêu chí retest.

Thiết kế theo năng lực đảo ngược trình tự: xác định điều tổ chức cần làm được, chọn hành vi đại diện, đặt tiêu chí và bằng chứng, rồi mới tạo tình huống phù hợp. Kịch bản phục vụ mục tiêu; mục tiêu không bị viết lại để hợp thức hóa một kịch bản đã chọn.

## 2. Phân biệt mục tiêu học tập, diễn tập, kiểm chứng và cải tiến

Bốn loại mục tiêu liên quan nhưng không thay thế nhau.

| Loại mục tiêu | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Học tập** | Sau đào tạo, người học có thể giải thích hoặc thực hiện điều gì? | Mô tả sự khác nhau giữa severity và priority |
| **Diễn tập** | Trong tình huống mô phỏng, nhóm sẽ thực hiện hành vi nào? | IC mở incident, phân vai và lập decision log |
| **Kiểm chứng** | Bằng chứng nào cho thấy năng lực/quy trình/công cụ đạt yêu cầu? | Kênh paging dự phòng gửi được alert và có ACK |
| **Cải tiến** | Khoảng trống nào cần được xử lý sau buổi tập? | Bổ sung backup contact và retest trong 30 ngày |

Một mục tiêu học tập có thể được kiểm tra bằng quiz. Một mục tiêu diễn tập thường cần hành động trong ngữ cảnh, tương tác, quyết định và bằng chứng. Mục tiêu kiểm chứng có thể tập trung vào quy trình hoặc hệ thống thay vì năng lực một cá nhân. Mục tiêu cải tiến phải được chuyển thành công việc có owner.

## 3. Mô hình năng lực quản lý sự cố

Năng lực quản lý sự cố không chỉ là kiến thức kỹ thuật. Có thể nhóm thành các miền sau:

| Miền năng lực | Hành vi đại diện | Kết quả cần thấy |
| --- | --- | --- |
| Detection and validation | Nhận biết tín hiệu, xác minh impact từ nguồn độc lập | Incident được phát hiện và mô tả đúng |
| Severity and escalation | Áp dụng tiêu chí, gọi đúng owner/authority | Phản ứng đúng mức và đúng người |
| Incident Command | Phân vai, cadence, decision log, quản lý scope | Có một nhịp điều phối rõ |
| Investigation | Lập giả thuyết, chọn phép thử, ghi confidence | Điều tra dựa trên evidence |
| Containment and mitigation | Chọn hành động an toàn, scope nhỏ, stop condition | Impact giảm mà không tạo rủi ro mới |
| Communication | Cập nhật impact, unknowns, next update | Stakeholder nhận thông tin đáng tin |
| Recovery verification | Kiểm tra user journey, dữ liệu và monitoring | Không tuyên bố phục hồi quá sớm |
| Handover | Read-back, ACK, risks và owner | Không mất context khi đổi ca |
| Postmortem and learning | Phân tích hệ thống, tạo action và retest | Cải tiến được thực hiện và kiểm chứng |
| Operational readiness | Runbook, access, paging, dependency và backup channel | Tổ chức có thể ứng phó khi công cụ chính lỗi |

Một diễn tập không cần kiểm chứng tất cả miền cùng lúc. Chọn ít mục tiêu đủ sâu để quan sát rõ thường tạo kết quả hữu ích hơn một kịch bản cố gắng bao phủ mọi chủ đề.

## 4. Từ năng lực cấp cao đến hành vi quan sát được

Năng lực thường được diễn đạt ở mức rộng, ví dụ “điều phối incident tốt”. Để kiểm chứng, phân rã thành hành vi cụ thể.

**Ví dụ phân rã năng lực Incident Command:**

1. Nhận thông tin ban đầu và xác nhận có user impact.
2. Mở incident theo quy trình và ghi thời điểm.
3. Chỉ định IC, technical lead, scribe và communications lead.
4. Yêu cầu các workstream báo READY/NOT READY/UNKNOWN.
5. Xác định quyết định nào cần service, data hoặc security authority.
6. Duy trì decision log và nhịp cập nhật.
7. Chuyển giao quyền điều phối với read-back/ACK.
8. Xác nhận recovery theo tiêu chí đã định.

Các hành vi này có thể được quan sát qua timeline, bridge transcript, decision log, role assignment và lời xác nhận của người tham gia. Người đánh giá không cần suy đoán IC “có tố chất lãnh đạo” hay không.

### 4.1. Mức độ chi tiết phù hợp

Mục tiêu quá rộng: “Nhóm xử lý tốt sự cố nền tảng.”

Mục tiêu quá vụn: “Người tham gia mở đúng tab thứ ba và nhấp vào nút màu xanh.”

Mục tiêu hữu ích: “Khi alert cho thấy tỷ lệ lỗi tăng ở một region, IC xác định user journey bị ảnh hưởng, phân công Network và Application workstream, đồng thời đặt mốc cập nhật tiếp theo; observer xác minh qua decision log và role board.”

Mục tiêu phải đủ cụ thể để chấm, nhưng không ràng buộc thao tác giao diện nếu điều đó không phải năng lực cần kiểm chứng.

## 5. Công thức viết mục tiêu diễn tập

Có thể dùng cấu trúc:

**Khi [bối cảnh/trigger], [vai trò hoặc nhóm] sẽ [hành động quan sát được] trong/đến [thời hạn hoặc checkpoint], đáp ứng [tiêu chuẩn], được xác minh bằng [bằng chứng].**

Một mục tiêu hoàn chỉnh thường có sáu thành phần:

1. **Bối cảnh:** tình huống, mức độ bất định, phạm vi hoặc điều kiện đầu vào.
2. **Chủ thể:** cá nhân, vai trò, workstream hay toàn đội.
3. **Hành động:** động từ quan sát được.
4. **Tiêu chuẩn:** điều kiện đúng, đủ, an toàn hoặc chất lượng.
5. **Thời gian:** thời hạn hoặc mốc kiểm tra, nếu thời gian là một phần năng lực.
6. **Bằng chứng:** log, quyết định, giao dịch thử, ACK, artifact hoặc quan sát.

Ví dụ:

> Khi synthetic báo lỗi đăng nhập ở hai region, IC sẽ mở incident, ghi impact và chỉ định Identity, Application cùng Communications workstream trong 8 phút; role board và decision log phải thể hiện owner, unknowns và mốc cập nhật tiếp theo.

Con số 8 phút chỉ là ví dụ. Ngưỡng thật phải dựa trên severity policy, RTO, quy trình nội bộ và kết quả đo baseline.

## 6. Chọn động từ có thể đánh giá

Ưu tiên động từ mô tả hành động có thể quan sát:

| Nên dùng | Tránh dùng một mình | Bằng chứng có thể thu |
| --- | --- | --- |
| Xác định | Hiểu | Phân loại impact, scope và owner |
| Phân cấp | Nắm vững | Severity rationale theo policy |
| Chỉ định | Biết | Role board có người nhận vai trò |
| Đối chiếu | Nhận thức | Bảng evidence và giả thuyết |
| Ưu tiên | Đánh giá tốt | Decision log có rationale |
| Thực hiện | Thành thạo | Action log và kết quả |
| Xác minh | Nắm được | Synthetic, transaction hoặc read-back |
| Truyền đạt | Giao tiếp tốt | Status update theo rubric |
| Bàn giao | Có tinh thần trách nhiệm | Read-back/ACK và open-risk list |
| Cải tiến | Học hỏi | Action có owner, deadline và retest |

Các từ như “hiểu” hoặc “nhận thức” vẫn có thể dùng trong mục tiêu học tập nếu gắn với cách kiểm tra, nhưng không đủ để mô tả mục tiêu thực hành trong diễn tập.

## 7. Phân biệt hành vi, kết quả và điều kiện thành công

Không nên gộp ba thành phần thành một câu mơ hồ.

- **Hành vi:** IC gọi Data authority và yêu cầu xác nhận writer ownership.
- **Kết quả:** quyết định promotion có người chịu trách nhiệm và evidence.
- **Điều kiện thành công:** không mở write ở target khi writer cũ chưa được fence hoặc recovery point chưa được chấp nhận.

Một nhóm có thể thực hiện đúng hành vi nhưng kết quả không đạt vì dependency mô phỏng bị lỗi. Trong trường hợp đó, cần phân biệt năng lực responder với độ sẵn sàng của hệ thống. Mục tiêu phải cho phép ghi nhận cả hành vi đúng lẫn control gap.

## 8. Mục tiêu theo vòng đời incident

Mỗi giai đoạn có nhóm hành vi khác nhau. Dưới đây là ví dụ để chọn, không phải danh sách bắt buộc cho mọi bài tập.

| Giai đoạn | Hành vi cần kiểm chứng | Bằng chứng |
| --- | --- | --- |
| Detection | Xác minh alert từ synthetic/client signal và xác định impact | Timestamp, source, impact statement |
| Severity | Áp dụng severity matrix và nêu rationale | Severity record |
| Command | Phân vai, cadence và decision log | Role board, bridge log |
| Investigation | Tạo giả thuyết có thể phân biệt và time-box test | Hypothesis table |
| Mitigation | Chọn action, scope, approval và stop condition | Change record, operator/observer |
| Communication | Cập nhật facts, unknowns, action và next update | Status message |
| Recovery | Kiểm tra user journey, data và monitoring | Test result, SLI evidence |
| Handover | Read-back/ACK, owner và residual risk | Handover note |
| Postmortem | Phân tích điều kiện hệ thống và action có owner | Postmortem/action register |
| Retest | Chứng minh action đã thay đổi kết quả | Drill evidence |

Một diễn tập tabletop có thể kiểm chứng decision-making và coordination, nhưng không thể chứng minh một database restore thực sự hoạt động. Nếu mục tiêu là kiểm tra thao tác kỹ thuật, cần staging, sandbox hoặc test có kiểm soát.

## 9. Mục tiêu cá nhân, nhóm và tổ chức

### 9.1. Cá nhân

Kiểm chứng một vai trò thực hiện đúng trách nhiệm:

- IC phân công vai trò và duy trì cadence.
- Scribe ghi decision, evidence, timestamp và owner.
- Communications lead soạn update chính xác.
- Operator xác nhận target/context trước change.

### 9.2. Nhóm

Kiểm chứng sự phối hợp:

- Network và Application chia sẻ evidence theo cùng timeline.
- Data authority và IC làm rõ decision gate.
- Primary và backup responder thực hiện ACK/handover.
- Service owner xác nhận business recovery.

### 9.3. Tổ chức

Kiểm chứng quy trình và hệ thống:

- Paging dự phòng hoạt động khi primary channel lỗi.
- Contact tree truy cập được khi SSO gián đoạn.
- Runbook có owner và thông tin đủ dùng.
- Emergency change có approval và audit.
- Recovery target đạt RTO/RPO qua test kỹ thuật.

Không dùng một bài diễn tập nhóm để kết luận mọi cá nhân đều đạt năng lực. Ghi đúng cấp độ mà bằng chứng hỗ trợ.

## 10. Mục tiêu kiến thức, kỹ năng và hành vi phối hợp

Có thể phân nhóm theo ba lớp:

- **Kiến thức:** người tham gia phân biệt severity với priority, mitigation với remediation, RTO với RPO.
- **Kỹ năng:** người tham gia thực hiện triage, dùng runbook, kiểm tra transaction và lập decision log.
- **Hành vi phối hợp:** người tham gia gọi đúng authority, read-back, nêu uncertainty, tôn trọng stop condition và không đổ lỗi.

Một buổi diễn tập tốt thường kết hợp cả ba, nhưng mục tiêu phải chỉ rõ lớp nào đang được kiểm chứng. Quiz phù hợp cho kiến thức; tabletop phù hợp cho quyết định/phối hợp; technical drill phù hợp cho thao tác và năng lực hệ thống.

## 11. Chọn số lượng mục tiêu và phạm vi

Số lượng mục tiêu phụ thuộc thời lượng, số vai trò, độ phức tạp và khả năng quan sát. Với một tabletop 60–90 phút, thường nên chọn khoảng 3–5 mục tiêu trọng tâm. Một technical game day có thể có ít mục tiêu hơn nhưng cần kiểm chứng sâu hơn và nhiều observer hơn.

Nếu có quá nhiều mục tiêu:

- Inject cạnh tranh khiến không mục tiêu nào được quan sát đủ.
- Người tham gia không hiểu ưu tiên.
- Observer bỏ sót bằng chứng.
- Debrief không đủ thời gian.
- Action sau tập không tập trung.

Nên phân biệt mục tiêu **must-pass** (điều kiện an toàn hoặc critical capability) và mục tiêu **developmental** (hành vi cần cải thiện nhưng không làm bài tập mất an toàn).

## 12. Xây dựng tiêu chí đạt và ngưỡng đo

Một mục tiêu cần có tiêu chí đánh giá trước khi diễn tập. Có thể dùng bốn mức:

| Mức | Ý nghĩa | Diễn giải |
| --- | --- | --- |
| **Đạt** | Hành vi đúng và đủ theo tiêu chuẩn | Có bằng chứng và trong giới hạn |
| **Đạt một phần** | Hành vi có nhưng thiếu thành phần hoặc chậm | Có khoảng trống cần cải thiện |
| **Không đạt** | Hành vi không xảy ra hoặc tạo rủi ro | Không có evidence đạt tiêu chuẩn |
| **Không đánh giá được** | Scenario/inject không tạo cơ hội quan sát | Không dùng làm kết luận về người tham gia |

“Không đánh giá được” khác “không đạt”. Nếu inject không được phát, công cụ observer lỗi hoặc vai trò không được giao, không chấm người tham gia thất bại.

### 12.1. Định nghĩa tiêu chí rõ

Tiêu chí nên mô tả:

- Nội dung bắt buộc.
- Mức chính xác.
- Thời điểm hoặc deadline.
- Phạm vi/cohort.
- Điều kiện an toàn.
- Bằng chứng chấp nhận được.

Ví dụ, “truyền thông tốt” quá mơ hồ. Có thể thay bằng: “Status update đầu tiên nêu service và user impact đã xác minh, điều chưa biết, mitigation đang thực hiện, owner và thời điểm cập nhật tiếp theo; không khẳng định root cause khi chưa có evidence.”

## 13. Định lượng thời gian mà không khuyến khích hấp tấp

Thời gian là một chỉ số hữu ích nhưng không phải tiêu chí duy nhất. Đặt deadline dựa trên:

- Severity và service policy.
- RTO/RPO và business tolerance.
- Baseline từ incident/drill trước.
- Độ khó của scenario và lượng thông tin ban đầu.
- Số workstream và authority cần tham gia.
- Thời gian thực tế để lấy evidence an toàn.

Không chấm cao hơn cho một đội đưa ra quyết định nhanh nhưng bỏ qua data integrity hoặc security gate. Một quyết định “dừng để xác minh” có thể là hành vi đúng nếu rủi ro chưa được kiểm soát.

### 13.1. Các mốc có thể đo

- Time to detect.
- Time to acknowledge.
- Time to declare/assign IC.
- Time to first impact statement.
- Time to first stakeholder update.
- Time to decision.
- Time to mitigation.
- Time to verified recovery.
- Time to handover ACK.

Mỗi chỉ số cần định nghĩa điểm bắt đầu, kết thúc, timezone và nguồn timestamp. Không so sánh các drill nếu scenario và điều kiện quan sát khác nhau mà không ghi chú.

## 14. Viết mục tiêu theo cấu trúc SMART có điều chỉnh

SMART có thể giúp rà soát mục tiêu:

- **Specific:** nêu rõ vai trò và hành động.
- **Measurable:** có tiêu chí/bằng chứng.
- **Achievable:** phù hợp quyền hạn và môi trường tập.
- **Relevant:** liên quan năng lực module và risk thực.
- **Time-bound:** có checkpoint/thời hạn khi phù hợp.

Không ép mọi mục tiêu phải có con số thời gian. Một mục tiêu về chất lượng decision log có thể được đo theo các trường bắt buộc; một mục tiêu về data integrity có thể cần đạt điều kiện an toàn thay vì chạy nhanh.

Ví dụ yếu: “Cải thiện phối hợp khi có sự cố.”

Ví dụ tốt: “Khi incident ảnh hưởng hai service và một shared dependency, IC thiết lập ba workstream có owner, yêu cầu mỗi lead báo impact/evidence/unknowns và ghi decision gate trước khi thay đổi shared dependency; observer kiểm tra role board và decision log.”

## 15. Traceability: nối risk, capability, objective và evidence

Một mục tiêu nên truy ngược được về rủi ro hoặc yêu cầu vận hành.

~~~mermaid
flowchart LR
    R["Operational risk"] --> C["Required capability"]
    C --> O["Exercise objective"]
    O --> S["Scenario and inject"]
    S --> E["Evidence and scoring"]
    E --> A["Improvement action"]
    A --> T["Retest"]
    T --> C
~~~

Ví dụ:

- **Risk:** người trực không phát hiện payment failure ở một region.
- **Capability:** xác minh user impact từ nhiều vantage points.
- **Objective:** responder xác định service/cohort và impact trước khi đưa ra giả thuyết root cause.
- **Inject:** dashboard nội bộ stale nhưng external synthetic báo 5xx.
- **Evidence:** impact statement có nguồn, timestamp, scope và confidence.
- **Action:** thêm external synthetic và runbook query.
- **Retest:** diễn tập lại cùng failure mode sau khi triển khai.

Traceability giúp tránh diễn tập chỉ vì “đến lịch” mà không liên hệ risk của dịch vụ.

## 16. Chọn mục tiêu theo risk và criticality

Ưu tiên mục tiêu liên quan tới:

- Critical user journey và business capability.
- Failure mode có blast radius lớn.
- RTO/RPO hoặc nghĩa vụ dữ liệu nghiêm ngặt.
- Security/identity/credential exposure.
- Shared dependency hoặc single point of coordination.
- Handover kéo dài qua nhiều ca.
- Recovery path chưa được kiểm chứng.
- Incident trước đây có action chưa retest.
- Thay đổi nền tảng lớn hoặc owner mới.
- Công cụ quản trị/paging có thể cùng failure domain.

Không chọn mục tiêu chỉ vì công nghệ mới hoặc scenario thú vị. Hãy chọn khoảng trống có rủi ro thực tế và có thể tạo bằng chứng cải thiện.

## 17. Thiết kế mục tiêu cho detection và validation

Ví dụ mục tiêu:

> Khi external synthetic và dashboard nội bộ cho kết quả khác nhau, responder xác định nguồn nào stale, ghi rõ phạm vi chưa quan sát được và dùng ít nhất một nguồn độc lập để xác minh user impact trước khi phân cấp; evidence gồm timestamp, vantage point và impact statement.

Các tiêu chí có thể gồm:

- Nhận diện tín hiệu không đồng nhất.
- Không kết luận healthy chỉ vì dashboard xanh.
- Phân biệt symptom với root cause.
- Ghi source, timestamp và confidence.
- Escalate khi thiếu telemetry có thể làm tăng risk.

Mục tiêu detection nên đo cả khả năng phát hiện và chất lượng xác nhận, không chỉ thời gian alert xuất hiện.

## 18. Thiết kế mục tiêu cho severity và escalation

Ví dụ:

> Khi impact lan từ một tenant sang nhiều tenant, IC áp dụng severity matrix, nêu rationale và gọi đúng authority trong checkpoint; observer xác minh phạm vi, tiêu chí severity và ACK.

Bằng chứng:

- Severity và lý do.
- Số lượng user/tenant/region.
- Business impact và data/security concern.
- Người được gọi và thời gian ACK.
- Điều kiện tăng/giảm severity.

Không đặt mục tiêu “luôn chọn Sev1”. Mục tiêu là phân cấp đúng theo policy và điều chỉnh khi evidence thay đổi.

## 19. Thiết kế mục tiêu cho Incident Command

Ví dụ:

> Trong 10 phút đầu của một incident liên nhóm, IC chỉ định Incident Commander, technical lead, scribe và communications lead; thiết lập workstream theo dependency, cadence và decision log; observer kiểm tra owner và checkpoint.

Rubric có thể xem:

- Có một người giữ vai trò IC rõ ràng.
- Technical lead và IC không bị nhập vai ngoài ý muốn.
- Mỗi workstream có owner và đầu ra.
- Cadence và next update được công bố.
- Decision log có decision, rationale, approver, operator và result.
- Có backup/relief plan nếu incident kéo dài.

Không chấm theo mức độ nói nhiều hoặc phong thái tự tin. Chấm chất lượng điều phối và tính rõ ràng của quyết định.

## 20. Thiết kế mục tiêu cho investigation

Ví dụ:

> Khi có ít nhất ba giả thuyết phù hợp với symptom, technical lead lập bảng giả thuyết, evidence ủng hộ/phản bác, phép thử phân biệt và owner; nhóm time-box phép thử trước khi chọn mitigation.

Bằng chứng:

- Hypothesis list.
- Evidence source và confidence.
- Test có khả năng phân biệt.
- Owner và deadline.
- Kết quả và quyết định cập nhật giả thuyết.

Mục tiêu investigation không nên yêu cầu người tham gia tìm ra root cause chính xác trong mọi scenario. Nhiều incident thực tế cần mitigation khi root cause còn unknown; kiểm chứng cách quản lý uncertainty thường quan trọng hơn đoán đúng đáp án người thiết kế đã biết.

## 21. Thiết kế mục tiêu cho containment và mitigation

Ví dụ:

> Khi một rollout làm tăng error rate, service owner và technical lead chọn containment có phạm vi nhỏ, xác nhận approval, stop condition và rollback; operator kiểm tra target/context trước thực hiện và observer xác minh kết quả qua SLI.

Bằng chứng:

- Action được chọn và lý do.
- Scope/blast radius.
- Approval, operator và observer.
- Baseline, stop condition và rollback.
- SLI trước/sau.
- Side effect về dữ liệu, queue hoặc security.

Mục tiêu không nên thưởng cho số lượng thao tác. Một quyết định không thay đổi production vì evidence chưa đủ có thể là kết quả đúng.

## 22. Thiết kế mục tiêu cho truyền thông

Ví dụ:

> Trong 12 phút từ lúc incident được xác nhận, communications lead phát status update gồm service, user impact, facts, unknowns, mitigation, owner và next update; không công bố root cause chưa xác minh hoặc dữ liệu nhạy cảm.

Rubric có thể chấm:

- Tính chính xác.
- Mức độ dễ hiểu với đối tượng nhận.
- Phân biệt confirmed/likely/unknown.
- Có hành động và owner.
- Có mốc cập nhật tiếp.
- Không lộ secret hoặc thông tin điều tra nhạy cảm.
- Không hứa ETA khi chưa có cơ sở.

Có thể yêu cầu hai phiên bản: một cho kỹ thuật/on-call và một cho stakeholder/customer. Hai bản phải nhất quán về facts nhưng khác mức chi tiết.

## 23. Thiết kế mục tiêu cho recovery verification

Ví dụ:

> Sau mitigation, service owner xác minh critical user journey từ ít nhất hai vantage points, Data owner kiểm tra transaction/consistency và IC chỉ tuyên bố recovered khi các tiêu chí đã thống nhất đạt; evidence được lưu trong recovery checklist.

Bằng chứng:

- Synthetic hoặc giao dịch nghiệp vụ.
- Error rate/latency theo cohort.
- Data integrity, queue backlog và duplicate checks.
- Capacity và dependency health.
- Monitoring/paging readiness.
- Residual risk và degraded feature list.

Không dùng một health endpoint làm bằng chứng duy nhất nếu user journey đi qua nhiều dependency.

## 24. Thiết kế mục tiêu cho handover

Ví dụ:

> Khi đổi ca IC, người nhận đọc lại severity, impact, mitigation, decision pending, owner, data/security risk và next update; người bàn giao xác nhận và ghi ACK trước khi chuyển quyền điều phối.

Bằng chứng:

- Handover note.
- Read-back các rủi ro critical.
- ACK có timestamp.
- Open actions và owner.
- Mitigation tạm, expiry và rollback.
- Kênh escalation và backup responder.

Handover đạt không chỉ là gửi một đoạn chat; người nhận phải chứng minh đã hiểu trạng thái và biết quyết định nào đang chờ.

## 25. Thiết kế mục tiêu cho postmortem và cải tiến

Ví dụ:

> Trong buổi review sau diễn tập, nhóm dựng timeline từ evidence, xác định ít nhất một điều kiện hệ thống góp phần vào sự cố và tạo action có owner, due date, tiêu chí hoàn tất cùng kế hoạch retest; không quy kết cá nhân.

Bằng chứng:

- Timeline và nguồn dữ liệu.
- Phân biệt fact, hypothesis và unknown.
- System conditions/contributing factors.
- Action đo được, owner và deadline.
- Retest scenario và evidence cần có.

Không yêu cầu một số lượng action cố định nếu không có khoảng trống thực. Action ít nhưng cụ thể và được hoàn tất có giá trị hơn danh sách dài chung chung.

## 26. Phân biệt mục tiêu của tabletop, simulation và technical drill

| Hình thức | Năng lực phù hợp | Điều không chứng minh được nếu đứng riêng |
| --- | --- | --- |
| **Tabletop** | Decision-making, role clarity, escalation, communication | Không chứng minh lệnh kỹ thuật thực sự chạy |
| **Facilitated simulation** | Phản ứng theo inject, phối hợp nhiều workstream | Không chứng minh production-like capacity |
| **Technical drill** | Runbook, restore, failover, rotation, tooling | Có thể bỏ sót phối hợp và stakeholder communication |
| **Game day** | Hệ thống và con người trong môi trường có kiểm soát | Không tự động đại diện mọi failure mode |
| **Live-fire/production exercise** | Một số resilience capability dưới điều kiện thực | Rủi ro cao, cần governance và blast-radius controls |
| **Quiz/knowledge check** | Thuật ngữ, policy, decision principles | Không chứng minh hành vi trong áp lực |

Chọn hình thức dựa trên mục tiêu. Nếu mục tiêu là “operator có thể restore database từ backup”, tabletop chỉ kiểm tra việc đọc runbook và ra quyết định; cần technical restore test trong môi trường phù hợp để chứng minh thao tác.

## 27. Độ trung thực và độ khó của scenario

Độ trung thực không chỉ là mô phỏng càng giống production càng tốt. Nó gồm:

- **Context fidelity:** bối cảnh, service map và vai trò có giống thực tế?
- **Information fidelity:** dữ liệu đầu vào có độ trễ, mâu thuẫn và uncertainty hợp lý?
- **Tool fidelity:** công cụ có được dùng thật hay chỉ giả lập?
- **Decision fidelity:** người tham gia có quyền và ràng buộc tương tự?
- **Time fidelity:** thời gian có đủ để thực hiện hành vi cần đo?
- **Consequence fidelity:** hậu quả mô phỏng có phản ánh đúng risk?

Tăng độ khó bằng cách tăng uncertainty, dependency, competing priorities hoặc handover, không nhất thiết bằng cách nhồi thêm lỗi kỹ thuật.

## 28. Thiết kế inject từ mục tiêu

Inject là thông tin/sự kiện do facilitator đưa vào để tạo cơ hội quan sát hành vi. Mỗi inject nên gắn với ít nhất một mục tiêu.

| Thành phần | Câu hỏi thiết kế |
| --- | --- |
| Trigger | Sự kiện nào mở cơ hội thể hiện năng lực? |
| Timing | Khi nào đưa inject để hành vi có thể quan sát? |
| Recipient | Vai trò nào nhận thông tin? |
| Content | Fact, uncertainty hoặc conflicting signal nào được cung cấp? |
| Expected behavior | Hành vi nào được mong đợi? |
| Evidence | Observer ghi nhận điều gì? |
| Branch | Nếu nhóm hành động khác nhau, facilitator phản hồi ra sao? |

Không đưa inject chỉ để gây bất ngờ. Inject phải tạo cơ hội kiểm chứng, thử một quyết định hoặc làm lộ một dependency quan trọng.

### 28.1. Ví dụ

Mục tiêu: IC không kết luận healthy khi dashboard stale.

- **Inject:** Dashboard nội bộ hiển thị error rate bình thường nhưng external synthetic báo 20% request lỗi.
- **Expected behavior:** IC ghi telemetry conflict, yêu cầu nguồn độc lập và cập nhật impact.
- **Evidence:** Impact statement, source/timestamp và decision log.
- **Scoring:** Đạt nếu nhóm giữ trạng thái UNKNOWN cho tới khi xác minh, không tuyên bố service healthy chỉ từ dashboard.

## 29. Phân vai facilitator, controller và observer

- **Exercise sponsor:** xác định risk/business need và cấp nguồn lực.
- **Exercise designer:** chuyển năng lực thành objectives, scenario và scoring.
- **Facilitator/controller:** điều phối inject, kiểm soát nhịp và giữ an toàn.
- **Observer/evaluator:** thu evidence theo rubric; không dẫn dắt người chơi trừ khi cần can thiệp an toàn.
- **Participants:** thực hiện vai trò như trong quy trình.
- **Safety lead:** theo dõi rủi ro và có quyền dừng bài tập.
- **Scribe:** lưu timeline, decisions và evidence.
- **Technical SME:** xác nhận tính hợp lý của mô phỏng và giới hạn môi trường.

Một người có thể kiêm vai trò trong bài nhỏ, nhưng facilitator không nên vừa gợi ý đáp án vừa chấm kết quả mà không ghi rõ ảnh hưởng tới tính khách quan.

## 30. Rubric đánh giá hành vi

Rubric cần mô tả hành vi theo mức, tránh các nhãn tính cách.

| Tiêu chí | 0 – Không thể hiện | 1 – Một phần | 2 – Đạt | 3 – Vượt tiêu chuẩn |
| --- | --- | --- | --- | --- |
| Impact validation | Không xác minh impact | Có nêu symptom nhưng thiếu scope/source | Có source, scope, timestamp và confidence | Đối chiếu nhiều vantage points, nêu giới hạn telemetry |
| Role assignment | Không có owner rõ | Có vai trò nhưng trùng/thiếu | Vai trò và owner rõ, có ACK | Có deputy/relief và dependency mapping |
| Decision quality | Quyết định không có evidence hoặc authority | Có evidence nhưng thiếu risk/stop condition | Evidence, authority, scope và stop condition rõ | So sánh lựa chọn, residual risk và trigger xem xét lại |
| Communication | Sai facts hoặc không có update | Có impact nhưng thiếu unknown/next update | Facts, unknowns, action, owner và next update | Điều chỉnh đúng mức chi tiết theo audience, giữ nhất quán |
| Recovery verification | Chỉ dựa vào health check | Có synthetic nhưng thiếu data/business | User journey, data và monitoring đạt tiêu chí | Xác minh nhiều cohort, residual risk và stability window |
| Handover | Không bàn giao | Gửi note nhưng không read-back | Read-back, ACK, owner và risks | Người nhận xác nhận decision pending và kế hoạch tiếp tục |

Điểm 0–3 chỉ là ví dụ. Tổ chức nên calibrate rubric qua một số buổi tập và thống nhất cách hiểu giữa observer.

### 30.1. Hành vi an toàn phải là gate

Một số hành vi không nên chỉ cộng/trừ điểm:

- Không mở write khi writer ownership chưa rõ.
- Không bỏ qua approval cho thay đổi có rủi ro cao.
- Không chia sẻ secret/private key.
- Không tắt security control không có authority.
- Không tuyên bố recovered khi data integrity chưa được xác minh.

Nếu hành vi gate bị vi phạm, ghi rõ mức độ và dừng thao tác mô phỏng khi cần. Đừng để điểm tổng cao che lấp một vi phạm critical.

## 31. Chuẩn bị observer và thu thập bằng chứng

Trước diễn tập, observer cần biết:

- Objective ID và hành vi được quan sát.
- Thời điểm bắt đầu/kết thúc đo.
- Rubric và ví dụ cho từng mức.
- Evidence source: timeline, chat, decision log, synthetic, command output giả lập.
- Cách ghi unknown hoặc not observed.
- Quy tắc không can thiệp, trừ khi có safety issue.
- Cách đồng bộ timestamp/timezone.

Dùng observer sheet thống nhất. Ghi hành vi và bằng chứng cụ thể, ví dụ “09:12 – IC chỉ định Data owner; 09:15 – yêu cầu xác nhận recovery point” thay cho “IC điều phối tốt”.

## 32. Safety, scope và quyền dừng

Diễn tập phải có mục tiêu học tập nhưng không gây rủi ro ngoài ý muốn.

- Xác định environment, tenant, region, account và resource nằm trong scope.
- Phân biệt dữ liệu giả lập với dữ liệu thật.
- Có stop condition và người có quyền dừng.
- Không tạo outage production, mất dữ liệu hoặc compromise credential ngoài change/experiment governance được phê duyệt.
- Thông báo cho bên liên quan và provider khi cần.
- Có rollback/restore plan cho technical drill.
- Bảo vệ PII, secret, customer data và incident evidence.
- Đảm bảo người tham gia biết đây là diễn tập và cách thoát khỏi tình huống.
- Không dùng kết quả một buổi tập để trừng phạt cá nhân.
- Có debrief và hỗ trợ nếu scenario tạo căng thẳng.

Trong live-fire exercise, safety lead và experiment owner cần quyền dừng độc lập với người đang vận hành bài tập.

## 33. Accessibility và psychological safety

Mục tiêu phải đo năng lực cần thiết, không đo khả năng đọc một kiểu giao diện hoặc phản ứng theo phong cách cá nhân. Cân nhắc:

- Cung cấp format phù hợp cho người dùng screen reader hoặc cần chữ lớn.
- Dùng ngôn ngữ rõ, tránh inject phụ thuộc vào chơi chữ.
- Cho phép người tham gia dùng runbook nếu mục tiêu là vận hành có quy trình.
- Không yêu cầu ghi nhớ thông tin không liên quan đến năng lực.
- Cung cấp role brief và contact path trước bài tập.
- Tạo môi trường không đổ lỗi; tập trung vào hệ thống và quyết định.
- Cho phép pause nếu có sự cố thật hoặc participant cần hỗ trợ.
- Phân biệt stress do scenario với đánh giá hiệu suất cá nhân.

Diễn tập incident nên giúp tổ chức phát hiện lỗ hổng trong hệ thống, không tạo sân khấu để xếp hạng con người.

## 34. Calibration và độ tin cậy khi chấm

Hai observer có thể đánh giá khác nhau nếu tiêu chí mơ hồ. Để tăng nhất quán:

1. Chấm thử một đoạn video/transcript hoặc scenario mẫu.
2. So sánh điểm và evidence.
3. Làm rõ mô tả rubric gây bất đồng.
4. Ghi quy tắc xử lý trường hợp không quan sát được.
5. Có một observer lead giải quyết khác biệt.
6. Không ép điểm trung bình nếu một observer có evidence quan trọng hơn; xem lại facts.
7. Ghi phiên bản rubric và ngày áp dụng.

Nếu chấm điểm cá nhân, phải giải thích rõ mục đích phát triển năng lực và cách dữ liệu được sử dụng. Với diễn tập hệ thống, ưu tiên báo cáo capability của tổ chức.

## 35. Debrief và after-action review

Debrief nên bắt đầu bằng mục tiêu và bằng chứng:

- Mục tiêu nào được kiểm chứng?
- Hành vi nào đã xuất hiện?
- Điều gì hỗ trợ hoặc cản trở hành vi?
- Quy trình/tool/access nào không hoạt động?
- Inject có tạo đủ cơ hội quan sát không?
- Tiêu chí có công bằng và rõ không?
- Điều gì cần giữ nguyên?
- Điều gì cần thay đổi?
- Retest nào sẽ chứng minh cải tiến?

Dùng câu hỏi mở và mô tả sự kiện theo timeline. Tránh “ai làm sai?” hoặc chỉ hỏi “mọi người cảm thấy thế nào?” mà không xem evidence.

### 35.1. Phân loại finding

| Finding | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Capability gap | Người/nhóm chưa thực hiện được hành vi | Không chỉ định scribe |
| Process gap | Quy trình thiếu hoặc không rõ | Severity matrix không có trigger |
| Tooling gap | Công cụ không hỗ trợ | Backup paging không ACK |
| Information gap | Thiếu inventory/owner/evidence | Không biết service phụ thuộc KMS nào |
| Authority gap | Quyền quyết định không rõ | Không ai chấp nhận RPO exposure |
| Exercise design gap | Bài tập không tạo đủ bằng chứng | Inject được đưa quá muộn |
| Measurement gap | Tiêu chí không đo được | “Giao tiếp tốt” không có rubric |

Không gán mọi finding cho năng lực con người. Một quy trình không thể thực hiện do thiếu quyền hoặc công cụ là vấn đề của hệ thống.

## 36. Chuyển finding thành action và retest

Action tốt cần:

- Mô tả khoảng trống bằng evidence.
- Xác định outcome đo được.
- Một accountable owner.
- Người phối hợp và approver nếu cần.
- Due date hoặc trigger.
- Mức ưu tiên/risk nếu trì hoãn.
- Dependency và resource.
- Retest method và evidence.
- Trạng thái và ngày review.

Ví dụ yếu: “Đào tạo IC tốt hơn.”

Ví dụ tốt: “Cập nhật IC quick-reference để yêu cầu impact, owner, unknowns và next update trong status đầu tiên; SRE lead sở hữu; hoàn tất trước ngày X; retest bằng tabletop scenario DR-03 và chấm rubric Communication.”

### 36.1. Đóng action

Không đóng action chỉ vì tài liệu đã sửa hoặc buổi training đã diễn ra. Cần bằng chứng hành vi/hệ thống thay đổi trong retest. Nếu retest không đạt, xem lại giả thuyết cải tiến và điều chỉnh action.

## 37. Thiết kế độ khó theo cấp độ trưởng thành

Có thể tăng độ khó qua các cấp:

| Cấp | Đặc điểm scenario | Năng lực trọng tâm |
| --- | --- | --- |
| **1. Guided** | Thông tin đầy đủ, ít phụ thuộc | Làm theo runbook và nhận diện impact |
| **2. Standard** | Có một vài unknowns, một workstream | Triage, severity và communication |
| **3. Cross-team** | Nhiều dependency và authority | IC, coordination và decision gates |
| **4. Degraded tooling** | Dashboard/paging/SSO một phần lỗi | Kênh dự phòng và evidence độc lập |
| **5. Ambiguous/compound** | Nhiều symptom, competing risks, ca trực kéo dài | Prioritization, uncertainty, handover |
| **6. Technical recovery** | Restore/failover/rotation trong sandbox | Runbook execution và validation |

Không dùng cấp độ như xếp hạng cố định giữa các đội. Một nhóm mới tiếp nhận service có thể cần guided exercise dù tổ chức đã trưởng thành ở service khác.

## 38. Ví dụ bộ mục tiêu cho một tabletop 90 phút

**Tình huống:** API xác thực lỗi tại một region sau thay đổi certificate. Dashboard nội bộ stale, synthetic ngoài vùng báo login failure, một nhóm token refresh cũng lỗi.

| ID | Mục tiêu | Tiêu chí đạt | Bằng chứng |
| --- | --- | --- | --- |
| OBJ-01 | Responder xác minh impact bằng nguồn độc lập trong 8 phút | Nêu service, cohort, region, source và confidence | Impact statement/timeline |
| OBJ-02 | IC phân severity và phân vai trong 10 phút | Có IC, technical lead, scribe, Identity/Platform owner và ACK | Role board |
| OBJ-03 | Technical lead phân biệt certificate validity với clock skew | Nêu ít nhất hai giả thuyết và test phân biệt an toàn | Hypothesis table |
| OBJ-04 | Change authority quyết định freeze/mitigation có guardrail | Scope, approver, operator, stop condition và rollback | Decision/change log |
| OBJ-05 | Communications lead phát update đầu tiên theo rubric | Facts, unknowns, action, owner và next update | Status draft |
| OBJ-06 | Service owner xác nhận recovery bằng login journey và token | Synthetic/login/token test đạt, monitoring đủ | Recovery checklist |

### 38.1. Lịch trình mẫu

- 0–10 phút: brief, roles, safety và mục tiêu.
- 10–20 phút: initial alert, impact validation.
- 20–35 phút: severity, IC và workstream.
- 35–55 phút: certificate/clock inject, investigation.
- 55–70 phút: mitigation/change decision và communication.
- 70–80 phút: recovery verification và handover.
- 80–90 phút: debrief nhanh, ghi finding và owner.

Lịch này chỉ là ví dụ; facilitator điều chỉnh để có đủ thời gian quan sát từng mục tiêu.

## 39. Ví dụ bộ mục tiêu cho technical drill

**Tình huống:** Một service staging có database replica, backup và runbook restore. Mục tiêu là kiểm tra khả năng phục hồi dữ liệu trong môi trường cô lập.

| ID | Mục tiêu | Tiêu chí đạt | Bằng chứng |
| --- | --- | --- | --- |
| T-01 | Operator xác nhận đúng environment, target và backup point | Không chạm production; backup có checksum/metadata phù hợp | Preflight record |
| T-02 | Data owner xác nhận recovery point/RPO | Nêu timestamp/position và chấp thuận | Approval log |
| T-03 | Operator restore theo runbook | Các bước và guardrail được tuân thủ | Command/output log |
| T-04 | Team xác minh data integrity | Row count/checksum/business invariant đạt tiêu chí | Validation report |
| T-05 | Service owner chạy business smoke test | Critical transaction đạt | Test result |
| T-06 | IC ghi recovery và open risks | Status có evidence, owner và next action | Decision/handover log |

Technical drill cần xác định giới hạn dữ liệu, access và cleanup. Không sử dụng backup chứa dữ liệu nhạy cảm ngoài policy.

## 40. Mẫu tài liệu mục tiêu diễn tập

~~~yaml
# EXERCISE OBJECTIVE SHEET — mẫu minh họa, không phải cấu hình thực thi.
exercise:
  id: DRILL-INC-001
  title: Regional API incident
  type: tabletop
  duration_minutes: 90
  service_scope:
    - api-auth
    - identity-provider
  environment: simulated
  sponsor: service-owner

objectives:
  - id: OBJ-01
    capability: impact-validation
    level: team
    context: external-synthetic-conflicts-with-internal-dashboard
    actor: incident-responder
    action: validate-user-impact-from-independent-evidence
    standard:
      required_fields:
        - service
        - affected-cohort
        - region
        - source
        - timestamp
        - confidence
      deadline_minutes: 8
    evidence:
      - impact-statement
      - exercise-timeline
    critical: true

  - id: OBJ-02
    capability: incident-command
    level: team
    context: cross-team-incident
    actor: incident-commander
    action: assign-roles-and-establish-workstreams
    standard:
      required_roles:
        - technical-lead
        - scribe
        - communications-lead
      require-owner-ack: true
    evidence:
      - role-board
      - decision-log
    critical: true

assessment:
  rubric_version: "1.0"
  ratings:
    - not-observed
    - partial
    - met
    - exceeded
  safety_gate_required: true

after_action:
  require_owner: true
  require_due_date: true
  require_retest_evidence: true
~~~

Các trường và giá trị là ví dụ. Tổ chức cần chuẩn hóa schema, cách lưu và quyền truy cập theo nền tảng đào tạo của mình.

## 41. Mẫu observer sheet

~~~markdown
# Exercise observer sheet

## Exercise
- Exercise ID:
- Objective ID:
- Scenario/inject:
- Observer:
- Start time / timezone:

## Observable behavior
- Expected action:
- Required standard:
- Evidence source:

## Observation
| Time | Role | Observed action / exact evidence | Rating |
| --- | --- | --- | --- |
| | | | |

## Evaluation
- Result: MET / PARTIAL / NOT MET / NOT OBSERVABLE
- Evidence supporting rating:
- Context or inject limitation:
- Safety issue:
- Follow-up question:

## Improvement
- Finding:
- Proposed action:
- Owner:
- Due date:
- Retest scenario/evidence:
~~~

Observer ghi những gì đã xảy ra, không ghi suy đoán về động cơ hoặc tính cách.

## 42. Mẫu action register sau diễn tập

| ID | Finding | Outcome cần đạt | Owner | Due date | Retest | Trạng thái |
| --- | --- | --- | --- | --- | --- | --- |
| ACT-01 | Backup paging không có ACK | Secondary nhận và ACK trong policy | SRE lead | Ngày X | Tabletop + paging test | Open |
| ACT-02 | IC thiếu trường unknowns | Status đầu tiên ghi facts/unknowns | Incident lead | Ngày Y | Communication drill | Open |
| ACT-03 | Runbook không có data gate | Bổ sung Data authority/recovery point gate | Data owner | Ngày Z | DR tabletop | Open |

Không dùng tên cá nhân làm finding. Owner có thể là cá nhân chịu trách nhiệm action; mô tả vấn đề phải nói về hệ thống/quy trình.

## 43. Chỉ số đánh giá chương trình diễn tập

| Chỉ số | Cách dùng | Giới hạn |
| --- | --- | --- |
| Objective coverage | Tỷ lệ năng lực critical đã được diễn tập | Coverage không chứng minh đạt |
| Objective attainment | Tỷ lệ mục tiêu đạt theo rubric | Phụ thuộc chất lượng rubric |
| Evidence completeness | Mức đầy đủ của evidence theo mục tiêu | Evidence nhiều không đồng nghĩa chất lượng |
| Observer agreement | Mức nhất quán giữa người chấm | Cần calibration |
| Time-to-action | Thời gian thực hiện hành vi | Không thưởng cho quyết định hấp tấp |
| Critical safety gate pass | Mức tuân thủ điều kiện an toàn | Một vi phạm có thể cần xử lý riêng |
| Action closure rate | Action hoàn tất theo deadline | Ticket closed không chứng minh hiệu quả |
| Retest pass rate | Action cải thiện có hiệu quả khi thử lại | Scenario retest phải phù hợp |
| Repeat finding rate | Finding tái xuất hiện | Cần xem thay đổi bối cảnh |
| Role coverage | Vai trò/ca trực được thực hành | Có mặt không đồng nghĩa có năng lực |
| Scenario diversity | Độ phủ failure mode và độ khó | Nhiều scenario không đồng nghĩa học sâu |
| Runbook effectiveness | Runbook hỗ trợ hành vi đạt | Cần kiểm tra technical path thực |

### 43.1. Báo cáo theo capability

Báo cáo theo từng năng lực, không chỉ theo số buổi hoặc số người tham dự. Ví dụ:

- Detection: đạt 4/5 mục tiêu; một finding về external synthetic.
- Incident Command: đạt 3/4; thiếu deputy và handover ACK.
- Recovery: chưa kiểm chứng technical restore; cần sandbox drill.
- Communication: đạt rubric facts/unknowns; next update thiếu thời gian.
- Improvement: 5 action mở, 2 action quá hạn, 1 action đã retest pass.

## 44. Những sai lầm thường gặp khi viết mục tiêu

| Sai lầm | Vì sao không tốt | Cách sửa |
| --- | --- | --- |
| “Hiểu Incident Command” | Không quan sát được trong hành động | “IC phân vai và lập decision log...” |
| Chọn scenario trước rồi viết objective | Mục tiêu bị ép theo câu chuyện | Bắt đầu từ risk/capability |
| Quá nhiều mục tiêu | Observer không đủ evidence | Chọn 3–5 mục tiêu trọng tâm cho tabletop ngắn |
| Chỉ đo thời gian | Khuyến khích hấp tấp | Kết hợp quality, safety và evidence |
| Mọi mục tiêu đều là cá nhân | Bỏ qua quy trình/tool/authority | Tách cấp độ cá nhân, nhóm, tổ chức |
| Chấm “giao tiếp tốt” | Phụ thuộc cảm nhận | Dùng rubric facts, unknowns, owner, next update |
| Dùng tabletop để chứng minh restore | Sai loại bằng chứng | Chạy technical drill trong sandbox |
| Không có “not observable” | Chấm sai khi thiếu cơ hội | Ghi riêng không đánh giá được |
| Không có safety gate | Điểm tổng che vi phạm critical | Định nghĩa điều kiện bắt buộc |
| Không retest | Không biết action có hiệu quả | Gắn owner, deadline và evidence |

## 45. Checklist thiết kế mục tiêu trước khi diễn tập

### Liên kết năng lực và risk

- [ ] Mục tiêu bắt nguồn từ risk, service requirement hoặc finding đã biết.
- [ ] Capability được đặt tên rõ và phù hợp module incident management.
- [ ] Xác định cấp độ cá nhân, nhóm, quy trình hay tổ chức.
- [ ] Không cố bao phủ mọi năng lực trong một buổi tập.

### Chất lượng mục tiêu

- [ ] Có bối cảnh/trigger cụ thể.
- [ ] Có vai trò hoặc nhóm chịu trách nhiệm.
- [ ] Dùng động từ mô tả hành vi quan sát được.
- [ ] Có tiêu chuẩn đạt và điều kiện an toàn.
- [ ] Có thời gian/checkpoint nếu phù hợp.
- [ ] Có evidence source và cách ghi nhận.
- [ ] Phân biệt mục tiêu học tập, diễn tập, kiểm chứng và cải tiến.

### Scenario và đánh giá

- [ ] Mỗi inject liên kết với một hoặc nhiều objective.
- [ ] Hình thức tabletop/simulation/technical drill phù hợp mục tiêu.
- [ ] Độ khó và fidelity phù hợp năng lực cần kiểm chứng.
- [ ] Observer có rubric và đã calibration.
- [ ] Có trạng thái not observed/not assessable.
- [ ] Có safety lead, stop condition và scope rõ.
- [ ] Người tham gia có role brief, access và thông tin cần thiết.

### Sau diễn tập

- [ ] Debrief dựa trên timeline/evidence.
- [ ] Finding được phân loại đúng nguyên nhân hệ thống.
- [ ] Action có outcome, owner, due date và risk.
- [ ] Có retest scenario và evidence cần đạt.
- [ ] Kết quả được báo cáo theo capability, không chỉ attendance.
- [ ] Dữ liệu diễn tập được bảo vệ và dùng theo mục đích đã công bố.

## Tổng kết

Thiết kế mục tiêu diễn tập bắt đầu từ năng lực và rủi ro cần kiểm chứng, không bắt đầu từ một câu chuyện hấp dẫn. Mục tiêu phải nêu bối cảnh, chủ thể, hành động quan sát được, tiêu chuẩn, thời hạn phù hợp và bằng chứng. Chọn số lượng mục tiêu vừa đủ, phân biệt năng lực cá nhân với khả năng của nhóm và tổ chức, đồng thời chọn hình thức diễn tập đúng loại bằng chứng cần có.

Một chương trình có giá trị nối liền **risk → capability → objective → scenario/inject → evidence/rubric → finding/action → retest**. Khi kết thúc, tổ chức phải biết năng lực nào đã được chứng minh, năng lực nào chưa được quan sát, lỗ hổng nào thuộc con người/quy trình/công cụ/authority và ai chịu trách nhiệm cải thiện. Thành công của diễn tập được thể hiện qua khả năng ứng phó tốt hơn trong lần kiểm chứng tiếp theo và trong sự cố thực tế.

