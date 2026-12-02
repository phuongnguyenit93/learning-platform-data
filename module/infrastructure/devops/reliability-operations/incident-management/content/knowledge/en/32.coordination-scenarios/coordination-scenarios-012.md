# Có nhiều sự cố đồng thời cạnh tranh cùng một nhóm chuyên gia

## Mục tiêu học tập

Sau bài học, người học có thể:

- Nhận diện khi nhiều incident đang tranh chấp cùng một chuyên gia, nhóm chuyên môn, quyền truy cập hoặc năng lực kỹ thuật.
- Phân biệt severity của từng incident với mức ưu tiên điều phối nguồn lực giữa các incident.
- Thiết lập một lớp điều phối danh mục incident đồng thời mà vẫn giữ quyền chỉ huy và decision log riêng cho từng incident.
- Đánh giá urgency, user/business impact, data/security risk, tốc độ lan rộng, khả năng phục hồi và mức bất định.
- Xác định specialist bottleneck, skill coverage, on-call capacity, context-switching cost và nguy cơ fatigue.
- Phân bổ chuyên gia theo năng lực, thời hạn, deliverable, mức tham gia và điều kiện giải phóng.
- Tách vai trò tư vấn chuyên môn khỏi quyền quyết định, quyền phê duyệt thay đổi và trách nhiệm của Incident Commander.
- Sử dụng time-boxed consultation, swarming, deputy, alternate owner và escalation path phù hợp.
- Xử lý xung đột khi hai IC cùng yêu cầu một người hoặc một nhóm có quyền hạn đặc biệt.
- Duy trì cập nhật, handover, bảo mật thông tin và tính nhất quán giữa các bridge.
- Tái đánh giá phân bổ khi impact, severity, evidence hoặc staffing thay đổi.
- Thiết kế roster, reserve capacity, skill matrix và succession để giảm phụ thuộc vào một chuyên gia.
- Ghi nhận quyết định phân bổ có căn cứ, thời hạn và người chịu trách nhiệm.
- Diễn tập nhiều incident đồng thời và đánh giá cả kết quả kỹ thuật lẫn chất lượng phối hợp.

Bài thuộc chương **Tình huống phối hợp** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ **phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu và xác nhận khôi phục**; đồng thời rèn **truyền thông trong tình huống khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó**. Bài này tập trung vào tình huống nhiều incident xảy ra cùng lúc nhưng cùng cần database, security, network, identity, storage hoặc platform specialists. Mục tiêu là phân bổ đúng năng lực vào đúng quyết định quan trọng, không làm suy yếu chỉ huy của từng incident.

> **Nguyên tắc:** Mỗi incident vẫn cần một Incident Commander, mục tiêu, timeline và decision log riêng. Khi nguồn lực chuyên môn dùng chung trở thành điểm nghẽn, cần một lớp điều phối liên incident để nhìn tổng thể, ưu tiên theo impact/risk và giải quyết xung đột phân bổ. Không để hai IC âm thầm kéo cùng một chuyên gia vào hai nhiệm vụ không thể thực hiện đồng thời.

## 1. Vì sao nhiều incident đồng thời tạo ra một loại rủi ro riêng?

Một incident đơn lẻ có thể được xử lý tốt nếu chuyên gia cần thiết sẵn sàng. Nhưng khi nhiều incident cùng xảy ra, năng lực khan hiếm trở thành một phần của failure mode.

Ví dụ trong cùng 20 phút:

- Payment service nghi ngờ transaction inconsistency và cần Data/DB specialist.
- Identity provider lỗi làm nhiều service không xác thực được và cần IAM/Security specialist.
- Platform cluster mất capacity ở một region và cần Kubernetes/Network specialist.
- Một release khác đang chờ quyết định về certificate rotation, cũng cần Security specialist.

Nếu mỗi IC tự gọi chuyên gia theo mức độ khẩn cấp cảm nhận của mình, chuyên gia có thể nhận nhiều yêu cầu xung đột, chuyển ngữ cảnh liên tục hoặc đưa ra khuyến nghị thiếu đầy đủ. Các incident đều có thể bị chậm dù tổ chức có đủ người về tổng số.

Rủi ro không chỉ là thiếu người. Nó còn gồm:

- Một chuyên gia trở thành single point of failure.
- Nhiều bridge đưa ra yêu cầu trái nhau.
- Không ai nhìn thấy tổng workload của SME.
- Một incident có impact lớn nhưng chưa có người có thẩm quyền.
- Context switching làm tăng lỗi và kéo dài thời gian phân tích.
- Chuyên gia bị giữ trong cuộc gọi sau khi phần việc đã xong.
- Handover không đầy đủ khiến một người mới phải dựng lại toàn bộ bối cảnh.
- Một nhóm ưu tiên incident của mình mà không thấy rủi ro hệ thống rộng hơn.

## 2. Phân biệt incident severity và resource priority

Severity phân loại mức nghiêm trọng của một incident theo policy. Resource priority quyết định nên dùng nguồn lực khan hiếm cho nhiệm vụ nào trước, trong khoảng thời gian nào.

Hai khái niệm liên quan nhưng không giống nhau.

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Incident severity | Incident này nghiêm trọng tới mức nào? | Sev1 do data integrity risk |
| Resource priority | Nhiệm vụ nào cần SME trước? | DBA cần xác minh writer fencing trong 5 phút |
| Urgency | Nếu trì hoãn, điều gì xấu đi và khi nào? | Queue replay có thể tạo duplicate trong 10 phút |
| Criticality | Capability nào đang bị đe dọa? | Payment authorization |
| Dependency priority | Một action có thể giảm impact cho nhiều incident không? | Khôi phục shared identity control plane |
| Resource suitability | Người nào có kỹ năng/quyền phù hợp? | Security authority được phép chấp thuận credential revocation |

Một Sev1 không mặc nhiên cần tất cả specialist cùng lúc. Có thể incident đó đang chờ một bằng chứng cụ thể trong khi incident khác cần một hành động có time window ngắn. Ngược lại, incident severity thấp hơn có thể cần một chuyên gia trong vài phút để ngăn một failure lan rộng.

Không hạ severity để giải quyết tranh chấp nguồn lực. Ghi riêng severity, resource request và quyết định điều phối.

## 3. Mô hình hai lớp chỉ huy

Khi có nhiều incident độc lập, nên giữ hai lớp trách nhiệm:

1. **Incident command của từng incident:** IC chịu trách nhiệm điều phối incident đó, phân công workstream, cập nhật stakeholder và ghi decision log riêng.
2. **Cross-incident resource coordination:** một coordinator/duty manager nhìn tổng thể demand, capacity, xung đột và ưu tiên; phối hợp với các IC và service owners để phân bổ specialist.

Coordinator không thay IC quyết định mitigation kỹ thuật hoặc chấp nhận business/data/security risk. Vai trò của coordinator là giải quyết xung đột nguồn lực, bảo đảm có người phụ trách, làm rõ trade-off và escalate khi không thể đáp ứng đồng thời.

Nếu tổ chức có Major Incident Manager, Operations Duty Manager hoặc Incident Management Lead, có thể giao vai trò điều phối liên incident cho vị trí đó theo policy.

## 4. Khi nào cần kích hoạt cross-incident coordination?

Có thể kích hoạt khi xuất hiện một hoặc nhiều dấu hiệu:

- Hai incident trở lên yêu cầu cùng một specialist hoặc team.
- Một SME đang ở nhiều bridge và không thể thực hiện nhiệm vụ đồng thời.
- Một nhóm on-call có nhiều page chưa được ACK.
- Có incident liên quan shared dependency hoặc common failure domain.
- Một incident có thể làm trầm trọng incident khác.
- Security, data, network hoặc identity authority trở thành bottleneck.
- Cần quyết định phân bổ người giữa response và recovery.
- Duty manager không còn nhìn thấy capacity toàn cục.
- Có nguy cơ fatigue, unsafe working hours hoặc mất backup coverage.

Không cần lập một tầng họp lớn cho mọi alert đồng thời. Kích hoạt theo ngưỡng và policy, dùng cấu trúc nhẹ nhất đủ giải quyết xung đột.

## 5. Vai trò và decision rights

| Vai trò | Trách nhiệm chính | Không tự động có quyền |
| --- | --- | --- |
| Incident Commander | Điều phối incident cụ thể, đặt mục tiêu và quyết định trong authority | Điều chuyển nhân sự ngoài phạm vi được giao |
| Cross-incident coordinator | Tổng hợp demand/capacity, đề xuất và ghi phân bổ | Thay IC chấp nhận risk kỹ thuật/nghiệp vụ |
| Specialist/SME | Cung cấp phân tích, recommendation và thực hiện task được giao | Phê duyệt risk ngoài delegated authority |
| Service owner | Xác nhận criticality, user impact và resource needs | Bỏ qua security/data authority |
| Duty manager | Giải quyết tranh chấp nguồn lực theo delegation | Tự quyết định mọi technical action |
| Technical lead | Điều phối kỹ thuật trong một incident | Điều khiển workstream của incident khác |
| Security/Data authority | Quyết định trong domain được ủy quyền | Phê duyệt rủi ro ngoài domain |
| Scribe/resource coordinator | Ghi assignment, ETA, handover và availability | Thay đổi priority mà không ghi nhận authority |

Cần phân biệt người đề xuất, người quyết định, người thực hiện và người xác nhận. Một chuyên gia có thể tư vấn cho IC nhưng không phải người có quyền chấp thuận RPO exposure hoặc security exception.

## 6. Lập bức tranh chung về incident portfolio

Coordinator cần một bảng trạng thái tối thiểu cho mọi incident đang mở:

- Incident ID và service.
- Severity hiện tại và xu hướng.
- User/business impact.
- Data/security/safety risk.
- Start time và next decision deadline.
- Current mitigation và recovery state.
- Required specialist/skill.
- Resource request và mức độ gấp.
- Current owner/IC.
- Dependency hoặc common cause.
- Unknowns và confidence.
- Next update time.

Không sao chép toàn bộ nội dung nhạy cảm của incident vào bảng chung. Dùng summary và link tới workspace có quyền truy cập phù hợp.

### 6.1. Portfolio board mẫu

| Incident | Severity | Impact/risk | SME cần | Deadline | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| INC-A Payment | Sev1 | Transaction integrity unknown | DBA/Data authority | 5 phút | Chưa được phân |
| INC-B Identity | Sev1 | Authentication lỗi diện rộng | IAM/Security | 10 phút | SME đang phân tích |
| INC-C Platform | Sev2 | Capacity giảm ở một region | Kubernetes/Network | 20 phút | Có deputy |
| INC-D Certificate | Sev2 | Expiry sắp tới, chưa có outage | PKI/Security | 45 phút | Chờ tư vấn |

Bảng trên là ví dụ. Severity, deadline và resource state thực tế phải dựa trên policy và evidence.

## 7. Thu thập resource request có cấu trúc

Không chỉ ghi “cần DBA gấp”. Mỗi request nên nêu:

- Incident ID.
- Câu hỏi hoặc task cần specialist giải quyết.
- Skill/authority cần thiết.
- Mức tham gia: consultation, investigation, execution hay approval.
- Thời lượng dự kiến.
- Deadline và hậu quả nếu trễ.
- Evidence/context đã chuẩn bị.
- Người nhận kết quả.
- Có thể dùng deputy hoặc async review không?
- Điều kiện giải phóng specialist.
- Handover cần thiết nếu đổi người.

Request rõ giúp coordinator so sánh nhu cầu và giảm thời gian SME phải dựng lại context.

### 7.1. Ví dụ request tốt

“INC-A cần Data authority xác minh writer ownership và last durable commit position trước quyết định failover. Cần 10 phút consultation với evidence link đã chuẩn bị; deadline 09:18 vì sau đó RPO decision window sẽ thu hẹp. Không yêu cầu SME điều hành toàn bộ bridge. Kết quả cần là fencing status, recovery point, uncertainty và recommendation; IC/Data authority giữ quyền quyết định theo policy.”

## 8. Ưu tiên theo impact, risk và deadline

Không dùng một điểm số duy nhất để thay thế phán đoán. Có thể đánh giá từng request theo các chiều:

- Mức user/business impact hiện tại.
- Data integrity, security, safety hoặc compliance risk.
- Tốc độ lan rộng và khả năng irreversibility.
- Thời hạn kỹ thuật/decision deadline.
- Mức giảm impact nếu specialist can thiệp.
- Có phương án thay thế hoặc deputy không.
- Số incident khác được hưởng lợi từ cùng một task.
- Độ tin cậy của evidence.
- Workload và fatigue của người được đề nghị.

Một framework hỗ trợ thảo luận có thể dùng bốn nhóm:

1. **Immediate critical:** task có deadline gần và trì hoãn có thể gây hậu quả nghiêm trọng/khó đảo ngược.
2. **High urgency:** cần SME sớm để giảm impact hoặc quyết định có time window.
3. **Scheduled consultation:** có thể time-box hoặc xếp lịch ngắn sau khi hoàn tất task critical.
4. **Async/deferred:** có thể dùng runbook, deputy hoặc cập nhật sau.

Không biến nhóm thành một severity mới. Ghi rationale và thời điểm đánh giá lại.

## 9. Xác định bottleneck thực sự

Không phải mọi request cần chuyên gia cấp cao. Phân loại task:

- Task cần domain knowledge.
- Task cần quyền phê duyệt.
- Task cần thao tác có privileged access.
- Task cần đọc evidence.
- Task cần quyết định risk.
- Task có thể thực hiện theo runbook.
- Task có thể chia nhỏ cho responder khác.

Một SME có thể là bottleneck vì kiến thức, quyền truy cập, quyền phê duyệt hoặc chỉ vì mọi người quen gọi họ. Hãy xác định bottleneck là skill, authority, tooling hay organizational habit để chọn giải pháp đúng.

## 10. Chuyên gia tư vấn và người ra quyết định

SME thường cung cấp facts, hypotheses, trade-offs và recommendation. IC hoặc authority được ủy quyền quyết định response trong phạm vi của mình.

Ví dụ:

- DBA xác nhận replication lag và writer state.
- Data authority đánh giá recovery point/RPO.
- IC điều phối và quyết định bước response trong quyền hạn.
- Business owner chấp nhận degraded mode theo delegation.
- Change authority phê duyệt thay đổi cần approval.
- Security authority quyết định containment/security exception.

Không đẩy trách nhiệm quyết định sang SME chỉ vì họ là người hiểu sâu nhất. Cũng không yêu cầu SME phê duyệt rủi ro ngoài thẩm quyền.

## 11. Time-boxed consultation

Khi nhiều incident cần cùng một chuyên gia, một phiên tư vấn ngắn có thể đủ để trả lời một câu hỏi cụ thể.

Một consultation tốt có:

- Câu hỏi rõ.
- Evidence được chuẩn bị trước.
- Người điều phối và người ghi.
- Time box.
- Expected output.
- Next owner.
- Điều kiện gọi lại.

Ví dụ: 10 phút để xác định database writer state, sau đó SME bàn giao kết luận và rời bridge nếu không còn task. Không giữ chuyên gia nghe toàn bộ cuộc họp nếu họ không cần tham gia.

Time box không được làm mất thời gian cho task an toàn quan trọng. Nếu câu hỏi cần investigation sâu hơn, ghi lại lý do và xin điều phối lại.

## 12. Swarming và chia nhỏ công việc

Swarming tập hợp đúng người quanh một task có mục tiêu cụ thể, trong khoảng thời gian giới hạn. Nó khác với việc kéo mọi specialist vào một bridge lớn.

Có thể chia thành:

- Một SME phân tích evidence.
- Một responder chuẩn bị query/read-only check.
- Một scribe ghi facts/unknowns.
- Một IC giữ coordination.
- Một authority quyết định risk.
- Một deputy tiếp nhận thao tác theo runbook.

Chỉ dùng swarming khi task thực sự cần nhiều góc nhìn. Quá nhiều người cùng phân tích một việc có thể tăng noise và làm khó xác định owner.

## 13. Không đa nhiệm giả định với chuyên gia khan hiếm

Một người có thể ở hai cuộc gọi nhưng không thể cùng lúc:

- Đọc sâu hai bộ evidence khác nhau.
- Điều hành hai thay đổi production.
- Chấp thuận hai quyết định cần review độc lập.
- Theo dõi hai thao tác có thể gây mất dữ liệu.
- Trả lời hai bridge với cùng deadline.

Không xem trạng thái “đang online” là capacity. Hỏi specialist đang làm task gì, mức tập trung cần thiết, deadline, điểm bàn giao và khả năng bị gián đoạn.

Context switching có cost: mất thời gian khôi phục mental model, tăng nguy cơ bỏ sót điều kiện và làm giảm chất lượng quyết định.

## 14. Assignment theo nhiệm vụ, không chỉ theo incident

Có thể phân bổ chuyên gia cho một task cụ thể thay vì “tham gia INC-A cho tới khi kết thúc”.

Ví dụ:

- 09:10–09:20: DBA xác minh writer state cho INC-A.
- 09:20: DBA bàn giao evidence và chuyển sang review read-only query cho INC-B.
- 09:30: Data authority quay lại INC-A nếu IC cần quyết định RPO.

Assignment cần có start time, end/next review, deliverable, owner và handover. Khi task kết thúc, giải phóng chuyên gia hoặc xác nhận extension.

## 15. Tách specialist availability khỏi incident status

Một incident có thể đang Active nhưng không cần SME liên tục. Một SME có thể được release trong khi incident vẫn tiếp tục theo dõi.

Các trạng thái resource hữu ích:

- Requested.
- Acknowledged.
- Assigned.
- Working.
- Awaiting input.
- Consultation complete.
- Handed over.
- Released.
- Unavailable/escalated.

Đừng đánh dấu incident “resolved” chỉ vì specialist đã rời bridge. Cũng không giữ assignment mở vô thời hạn vì incident chưa đóng.

## 16. Shared dependency và common-cause incidents

Nhiều incident có thể thực chất cùng một sự cố nền:

- Identity provider gây lỗi đăng nhập cho nhiều service.
- DNS/network ảnh hưởng nhiều region.
- Database control plane làm nhiều cluster không thể scale.
- Certificate authority hoặc KMS gây lỗi nhiều workload.
- Một deployment platform phát hành artifact lỗi cho nhiều service.

Coordinator cần kiểm tra common-cause hypothesis. Nếu nhiều incident cùng một failure domain, có thể lập một technical workstream chung nhưng vẫn giữ impact, IC và communication của từng service.

Không gộp incident chỉ để giảm số lượng. Gộp coordination có thể phù hợp trong khi mỗi service vẫn cần incident record riêng.

## 17. Phân bổ khi một chuyên gia là authority duy nhất

Một số quyết định yêu cầu authority đặc biệt, ví dụ:

- Data authority chấp thuận recovery point.
- Security authority phê duyệt containment exception.
- PKI owner phê duyệt certificate/key action.
- Network authority xác nhận route/fencing.
- Business owner chấp nhận degraded capability.

Nếu chỉ một người có authority, cần:

- Xác định deputy/delegation trước incident.
- Dùng evidence package chuẩn để giảm thời gian review.
- Xác định emergency decision path.
- Ghi giới hạn phạm vi authority.
- Có escalation tới duty executive/risk owner khi không có người thay.
- Không giả định một specialist kỹ thuật có quyền thay authority.

Sau incident, đây thường là finding về single-person dependency và succession.

## 18. Khi hai IC cùng yêu cầu một chuyên gia

Quy trình xử lý:

1. Hai IC nêu task, deadline và hậu quả nếu trì hoãn.
2. Coordinator xác minh specialist có thực sự cần thiết hay có deputy/runbook.
3. So sánh impact, irreversibility, decision window và expected risk reduction.
4. Xem có thể chia task, time-box hoặc chuyển sang async không.
5. Đề xuất assignment có start/end và deliverable.
6. Nếu trade-off vượt authority, escalate duty manager.
7. Ghi rationale, người quyết định và thời điểm review.
8. Thông báo cho cả hai IC.
9. Theo dõi xem priority có thay đổi khi evidence mới xuất hiện không.

Không để specialist tự chọn incident dựa trên ai gọi to hơn hoặc ai có chức danh cao hơn.

## 19. Quy tắc giải quyết tranh chấp

Khi các IC không đồng thuận:

- Tách facts khỏi assumptions.
- Xác định deadline thật và hậu quả trì hoãn.
- Làm rõ ai có authority phân bổ resource.
- Ghi phương án thay thế.
- Escalate theo policy, không tranh luận kéo dài trên bridge.
- Nếu chưa thể quyết định, dùng phân bổ tạm thời có time-box và review trigger.
- Giữ nguyên severity của từng incident trừ khi evidence/policy yêu cầu thay đổi.

Coordinator phải nói rõ quyết định phân bổ là tạm thời hay cuối cùng, ai chịu trách nhiệm và khi nào đánh giá lại.

## 20. Mô hình reserve capacity

Một tổ chức có thể giữ một phần năng lực cho incident chưa dự đoán được:

- Secondary on-call.
- Domain deputy.
- Cross-trained responder.
- Platform/SRE escalation pool.
- Vendor support contact.
- Duty manager.
- Relief IC hoặc scribe.

Reserve không nhất thiết là người ngồi chờ toàn thời gian. Có thể là rotation hoặc backup coverage đã được thống nhất. Tuy nhiên, không được tính cùng một người làm primary reserve cho nhiều domain nếu các domain có thể incident đồng thời.

## 21. Skill matrix và coverage

Skill matrix giúp thấy phụ thuộc vào cá nhân:

| Domain | Primary | Deputy | Authority | Coverage gap |
| --- | --- | --- | --- | --- |
| Database recovery | DBA-A | DBA-B | Data authority | Ngoài giờ thiếu deputy |
| Identity/security | Sec-A | Sec-B | Security authority | PKI chỉ một người |
| Kubernetes/platform | Plat-A | Plat-B | Platform owner | Có backup |
| Network/DNS | Net-A | Net-B | Network authority | Region C chưa có owner |
| Payment domain | Pay-A | Pay-B | Business owner | Đã có escalation |

Skill matrix cần cập nhật theo năng lực đã được kiểm chứng, không chỉ tên người đã tham dự training. Với authority, ghi rõ delegation và expiry.

## 22. Cross-training và giảm single-person dependency

Sau nhiều incident tranh chấp SME, action có thể gồm:

- Tạo deputy cho domain.
- Viết runbook theo task.
- Thực hành read-only diagnosis cho responder.
- Ghi decision tree và precondition.
- Chuẩn hóa evidence package.
- Tạo lab/sandbox cho thao tác hiếm.
- Xác định quyền nào có thể delegated.
- Tách knowledge khỏi private chat cá nhân.
- Retest năng lực định kỳ.

Không yêu cầu mọi responder trở thành chuyên gia sâu. Mục tiêu là có đủ người thực hiện bước đầu an toàn, thu thập evidence và biết khi nào cần escalation.

## 23. Context package để chuyên gia vào việc nhanh

Mỗi yêu cầu specialist nên kèm một package ngắn:

- Incident ID và service.
- User impact, severity và timeline.
- Câu hỏi cần trả lời.
- Facts, assumptions và unknowns.
- Evidence links đã kiểm tra quyền.
- Các thao tác đã thực hiện.
- Current state và stop condition.
- Decision deadline.
- Expected output.
- Người nhận handover.

Không gửi toàn bộ transcript và log thô mặc định. Một context package tốt giảm thời gian chuyên gia dựng lại tình huống và hạn chế lộ thông tin không liên quan.

## 24. Handover giữa các specialist

Handover cần gồm:

- Task/decision đang phụ trách.
- Evidence đã xem và nguồn.
- Facts đã xác nhận.
- Hypotheses còn mở.
- Lệnh/query đã chạy và kết quả.
- Operation state hiện tại.
- Risk và stop condition.
- Next action/deadline.
- Quyền/approval còn hiệu lực.
- Người nhận ACK.

Người bàn giao không nên chỉ nói “mọi thứ trong chat”. Người nhận phải read-back các điểm quan trọng, nhất là writer ownership, security state, change state và data risk.

## 25. Bảo vệ sức khỏe và cognitive load

Khi incident kéo dài và cạnh tranh chuyên gia:

- Theo dõi số giờ trực và thời gian liên tục trên bridge.
- Chỉ định relief/backup trước khi fatigue ảnh hưởng quyết định.
- Cho phép chuyên gia từ chối task ngoài năng lực hoặc không an toàn.
- Không yêu cầu làm việc liên tục chỉ vì họ là người duy nhất biết hệ thống.
- Giữ break/handover theo policy.
- Tránh paging lặp lại cho cùng một task không có thay đổi.
- Dùng scribe/context package để giảm tải ghi nhớ.
- Theo dõi on-call burden và recovery time sau incident.

Fatigue là yếu tố vận hành và safety, không phải điểm yếu cá nhân.

## 26. Tránh ưu tiên theo thứ bậc hoặc tiếng nói lớn

Resource allocation không nên phụ thuộc vào:

- Chức danh của người yêu cầu.
- Ai gọi điện nhiều nhất.
- Team nào có quan hệ gần với chuyên gia.
- Incident nào có nhiều lãnh đạo theo dõi.
- Ai đã đặt bridge trước.
- Ai dùng nhãn Sev1 mà chưa có evidence.

Dùng policy, impact evidence, deadline, risk và authority. Nếu một executive yêu cầu ưu tiên khác, ghi nhận yêu cầu và người có quyền quyết định trade-off; không âm thầm bỏ qua incident khác.

## 27. Thông tin và confidentiality giữa các incident

Incident có thể liên quan dữ liệu khách hàng, security event hoặc thông tin nội bộ nhạy cảm. Khi điều phối chung:

- Chỉ chia sẻ summary cần cho allocation.
- Giữ raw evidence trong workspace đúng quyền.
- Không copy credential, payload hoặc security detail sang bridge khác.
- Không cho SME xem dữ liệu ngoài scope nếu không cần.
- Dùng incident ID và sanitized context.
- Ghi access và handover khi cần.
- Nếu hai incident có cùng root cause nhưng classification khác nhau, phối hợp qua liaison có quyền phù hợp.

Điều phối tập trung không đồng nghĩa mọi người có quyền truy cập mọi evidence.

## 28. Giao tiếp giữa các bridge

Nên có một kênh coordination nhẹ cho:

- Resource requests.
- Allocation/ETA.
- Shared dependency status.
- Common-cause hypothesis.
- Cross-incident decisions.
- Escalation và capacity.

Mỗi bridge vẫn có status update riêng. Coordinator chuyển thông tin đã được phép và có nguồn, không chuyển suy đoán như fact. Khi thông tin ảnh hưởng nhiều service, chỉ định một người truyền đạt thống nhất để tránh nhiều phiên bản.

## 29. Cập nhật resource allocation theo chu kỳ

Đặt nhịp review dựa trên mức độ biến động, ví dụ:

- Khi incident mới được khai báo.
- Khi severity hoặc impact thay đổi.
- Khi specialist hoàn tất task.
- Trước decision deadline.
- Khi có người unavailable hoặc fatigue.
- Khi common-cause hypothesis được xác nhận.
- Theo checkpoint điều phối đã thống nhất.

Trong mỗi review, hỏi:

1. Incident nào đang cần specialist ngay?
2. Task nào đã xong hoặc có thể bàn giao?
3. Có deadline mới không?
4. Có deputy/alternate không?
5. Allocation hiện tại còn giảm risk nhiều nhất không?
6. Có cần escalation hoặc reserve activation?
7. Ai cập nhật từng IC?

Không tổ chức họp điều phối quá thường xuyên nếu không có thay đổi; dùng board/event notification khi đủ.

## 30. Khi chuyên gia không có mặt hoặc không phản hồi

Thực hiện theo thứ tự:

- Xác nhận paging route và contact.
- Gọi deputy/secondary theo roster.
- Dùng runbook và evidence package cho responder hiện tại.
- Escalate duty manager/domain owner.
- Liên hệ vendor/provider theo support path nếu phù hợp.
- Chọn mitigation an toàn có authority.
- Ghi rõ unknown và giới hạn.
- Không cấp quyền vượt policy cho người chưa được ủy quyền.

Nếu không có deputy, ghi đây là coverage gap và cân nhắc risk decision tạm thời từ authority thích hợp.

## 31. Khi một specialist đang giữ một thao tác critical

Không chuyển người giữa chừng nếu thao tác đang ở trạng thái nguy hiểm hoặc khó bàn giao.

Trước khi reassign:

- Xác định operation state.
- Kiểm tra điểm dừng an toàn.
- Ghi target và current state.
- Chỉ định người nhận có năng lực.
- Thực hiện read-back.
- Xác nhận quyền truy cập và approval.
- Giữ một owner duy nhất cho thao tác.
- Ghi timestamp và người chịu trách nhiệm tiếp theo.

Nếu không có handover an toàn, specialist có thể hoàn tất bước hiện tại trong time-box được phê duyệt rồi mới release.

## 32. Phân bổ khi nhiều incident cùng một dependency

Ví dụ Identity provider bị lỗi làm ba service incident. Có thể lập một workstream Identity chung để điều tra dependency, nhưng:

- Mỗi service có IC và impact statement.
- Mỗi service xác định critical journey riêng.
- Mitigation tại một consumer không tự động áp dụng cho consumer khác.
- Shared fix phải có owner và change control.
- Theo dõi side effect theo từng service.
- Ghi dependency status và evidence dùng chung.

Một common-cause workstream có thể giảm duplicate effort, nhưng không thay thế xác nhận recovery ở từng consumer.

## 33. Cân nhắc thứ tự theo risk reduction và irreversibility

Khi hai task cùng cần một specialist, so sánh:

- Nếu chờ 10 phút, impact nào tăng?
- Có nguy cơ mất dữ liệu hoặc mất khả năng khôi phục không?
- Có hành động nào không thể đảo ngược?
- Một task có ngăn failure lan sang nhiều service không?
- Có thể thực hiện bước an toàn song song không?
- Có thể time-box investigation trước khi quyết định?
- Có alternate source of evidence không?

Một task có deadline gần và ngăn hậu quả không thể đảo ngược có thể được ưu tiên dù incident khác có severity tương đương. Ghi rõ lý do và thời điểm re-evaluate.

## 34. Quy tắc fairness và phân bổ bền vững

Fairness không có nghĩa chia thời gian bằng nhau. Nó có nghĩa tiêu chí phân bổ minh bạch, nhất quán và có thể giải thích.

- Ưu tiên theo impact/risk/deadline và authority.
- Xem xét service criticality và customer commitments.
- Không thiên vị team hoặc người có tiếng nói lớn.
- Ghi nhận incident bị trì hoãn và lý do.
- Đảm bảo incident deferred vẫn có owner và next update.
- Luân phiên burden khi nhiều task tương đương.
- Theo dõi tổng on-call load theo team.
- Review hậu kiểm các quyết định phân bổ gây bất lợi.

## 35. Mô hình ra quyết định phân bổ từng bước

1. Thu thập incident/resource requests.
2. Chuẩn hóa task, skill, authority và deadline.
3. Xác định impact/risk nếu trì hoãn.
4. Kiểm tra alternate/deputy/runbook.
5. Xác định task nào có thể chia nhỏ hoặc xử lý async.
6. So sánh resource capacity và context-switch cost.
7. Đề xuất allocation có start/end/deliverable.
8. Duty manager/coordinator có authority xác nhận.
9. Thông báo IC và specialist liên quan.
10. Ghi decision, rationale và next review.
11. Theo dõi actual progress và reallocate khi evidence đổi.
12. Ghi handover/release.

### 35.1. Sơ đồ điều phối

~~~mermaid
flowchart TD
    A["Concurrent incidents identified"] --> B["Each incident keeps its own IC and impact"]
    B --> C["Collect specialist requests and deadlines"]
    C --> D["Check skill, authority, deputy and capacity"]
    D --> E["Compare impact, urgency, irreversibility and risk reduction"]
    E --> F{"Conflict remains?"}
    F -- "No" --> G["Assign specialist with time box and deliverable"]
    F -- "Yes" --> H["Escalate to delegated resource coordinator"]
    H --> I["Record allocation decision and notify ICs"]
    G --> J["Track progress, handover and release"]
    I --> J
    J --> K["Reassess when evidence or capacity changes"]
~~~

## 36. Worked example: ba incident, hai chuyên gia khan hiếm

**Bối cảnh giả định lúc 09:10:**

- **INC-A Payment, Sev1:** transaction state có thể không nhất quán sau failover; cần DBA/Data authority xác minh writer và recovery point trong 8 phút.
- **INC-B Identity, Sev1:** authentication lỗi diện rộng; cần IAM/Security specialist xác định credential/identity path trong 15 phút.
- **INC-C Platform, Sev2:** một cluster mất capacity; cần Kubernetes specialist trong 20 phút, nhưng deputy có thể chạy read-only diagnosis theo runbook.
- **Nguồn lực:** một Data authority, một IAM/Security specialist và một Kubernetes specialist. IAM/Security specialist đang hỗ trợ một security review không liên quan nhưng có thể bàn giao cho deputy.

### 36.1. Phân tích request

| Task | Impact nếu trì hoãn | Skill/authority | Alternate | Đề xuất |
| --- | --- | --- | --- | --- |
| INC-A writer/recovery point | Có thể đưa ra failover sai, risk data khó đảo ngược | Data authority | Không có authority deputy trực tiếp | Ưu tiên ngay, time-box 8 phút |
| INC-B identity path | Authentication outage tiếp diễn diện rộng | IAM/Security SME | Security deputy có thể triage | Chuyển deputy triage; SME vào sau task INC-A nếu không có risk mới |
| INC-C capacity diagnosis | Degradation có thể lan nếu headroom giảm | Kubernetes SME | Deputy có runbook/read-only checks | Giao deputy, escalation nếu threshold xấu đi |

Phân bổ không làm thay đổi severity của ba incident. INC-A được ưu tiên authority do deadline ngắn và irreversibility của data decision. INC-B vẫn có owner, deputy và checkpoint. INC-C không bị bỏ mặc; task được giao cho người đủ năng lực ở phạm vi read-only.

### 36.2. Kế hoạch phân bổ

- 09:10–09:18: Data authority tập trung INC-A, deliverable là writer/fencing/recovery point facts và uncertainty.
- 09:10–09:20: Security deputy triage INC-B; IAM SME chuẩn bị context và giữ slot review.
- 09:10–09:25: Kubernetes deputy thực hiện read-only capacity checks cho INC-C.
- 09:18: Coordinator review kết quả INC-A và release/extend Data authority.
- 09:20: IAM SME nhận handover và quyết định có cần task chuyên sâu hay không.
- 09:25: Reassess cả ba incident theo impact và capacity mới.

### 36.3. Điều kiện thay đổi phân bổ

Nếu INC-B có evidence về active credential compromise hoặc lateral movement, security risk có thể cần ưu tiên ngay theo authority. Coordinator phải re-evaluate, không giữ lịch phân bổ cũ chỉ vì đã thông báo. Nếu INC-C capacity chạm stop threshold, deputy escalte và yêu cầu Kubernetes SME.

### 36.4. Bài học

Điều phối tốt không đơn giản chọn một incident rồi bỏ hai incident còn lại. Nó xác định task nào cần chuyên gia nhất, phần nào có thể giao deputy, deliverable nào cần, và thời điểm xem lại.

## 37. Resource request và allocation log mẫu

~~~markdown
# Shared specialist allocation log

| Field | Value |
| --- | --- |
| Coordination ID | |
| Incident ID(s) | |
| Requested skill/authority | |
| Task/question | |
| Impact if delayed | |
| Decision deadline | |
| Requested duration | |
| Alternate/deputy | |
| Specialist assigned | |
| Assignment start/end | |
| Deliverable | |
| Decision owner | |
| Allocation rationale | |
| Next review time | |
| Handover/release ACK | |

## Reassessment
- What changed:
- New evidence:
- Impact/risk change:
- Capacity/fatigue change:
- Reallocation decision:
- Approver:
- Timestamp:
~~~

## 38. Handover package giữa IC và specialist

~~~markdown
# Specialist context and handover

## Incident
- Incident ID / service:
- IC / technical lead:
- Severity and current impact:
- Next decision deadline:

## Request
- Question/task:
- Required skill/authority:
- Expected output:
- Time box:
- Stop condition:

## Current evidence
- Confirmed facts:
- Assumptions:
- Unknowns:
- Source links and timestamps:
- Actions already taken:
- Current operation state:

## Risk and authority
- Data/security/business risk:
- Approval needed:
- Decision owner:
- Constraints:

## Handover
- Work completed:
- Remaining task:
- Next owner:
- Next update:
- Receiver read-back/ACK:
~~~

## 39. Dashboard và tín hiệu điều phối nguồn lực

Một dashboard coordination có thể hiển thị:

- Active incidents và severity trend.
- Shared dependency/common-cause.
- Specialist request queue.
- Assignment state và ETA.
- On-call/backup availability.
- Unacknowledged pages.
- Decision deadlines.
- Fatigue/shift constraints theo policy.
- Incident đang chờ authority.
- Deferred task và next review.
- Uncovered domain/skill gap.

Không hiển thị vị trí cá nhân hoặc thông tin nhân sự nhạy cảm vượt mục đích vận hành. Dashboard phải cập nhật nhanh và có owner; dữ liệu availability stale có thể dẫn tới phân bổ sai.

## 40. Chỉ số đánh giá chất lượng phối hợp

| Chỉ số | Ý nghĩa | Cảnh báo khi diễn giải |
| --- | --- | --- |
| Time to resource assignment | Thời gian từ request tới assignment | Không phản ánh chất lượng specialist |
| Time to first expert input | Thời gian tới tư vấn chuyên môn đầu tiên | Cần phân biệt consultation và approval |
| Specialist utilization | Tỷ lệ thời gian SME được giao việc | Utilization quá cao làm mất reserve |
| Context-switch count | Số lần đổi incident/task | Cần xem độ phức tạp, không tối ưu mù |
| Reassignment rate | Tần suất đổi specialist | Có thể do priority thay đổi hợp lý |
| Uncovered request time | Thời gian task không có owner phù hợp | Nêu rõ impact và deadline |
| Handover completeness | Mức đầy đủ của handover | Dựa trên rubric/evidence |
| Deferred-task age | Tuổi của task bị hoãn | Phải có owner và review time |
| Concurrent incident load | Số incident trên một domain/team | Không dùng đơn lẻ để đánh giá năng lực |
| On-call fatigue indicator | Tín hiệu workload kéo dài theo policy | Dữ liệu nhạy cảm, cần giới hạn truy cập |
| Cross-incident decision latency | Thời gian giải quyết tranh chấp resource | Phân biệt thời gian chờ authority |
| Repeated single-expert dependency | Mức phụ thuộc vào một người | Chuyển thành training/coverage action |

Không tối ưu utilization tới 100%. Một đội response cần reserve capacity cho sự cố mới và thời gian suy nghĩ/kiểm chứng.

## 41. Sau incident: cải thiện hệ thống điều phối

Post-incident review nên hỏi:

- Có phát hiện sớm shared specialist bottleneck không?
- Request có đủ thông tin để so sánh?
- Ai có authority phân bổ và có dễ liên hệ không?
- Deputy có thực sự đủ năng lực?
- Có context switching không cần thiết?
- Một specialist có bị giữ ở bridge sau khi xong task?
- Incident bị trì hoãn có owner và update?
- Có common cause bị bỏ lỡ?
- Có fatigue hoặc unsafe workload?
- Roster, skill matrix và runbook có cập nhật?
- Có cần cross-training hoặc vendor coverage?
- Quy tắc ưu tiên có tạo bias giữa các team?

Action cần thay đổi cấu trúc: deputy coverage, standard request template, resource coordinator rotation, shared evidence package, skill training hoặc escalation policy. Không chỉ nhắc IC “phối hợp tốt hơn”.

## 42. Những anti-pattern cần tránh

| Anti-pattern | Hậu quả | Cách điều chỉnh |
| --- | --- | --- |
| IC nào gọi trước được SME | Ưu tiên theo thứ tự gọi, không theo risk | Resource coordinator áp dụng policy |
| Một SME tham gia mọi bridge | Context switching và fatigue | Task-specific assignment/time box |
| Severity bị hạ để xin resource | Mất tính trung thực | Giữ severity và ghi resource priority riêng |
| Không có deputy | Single-person bottleneck | Cross-training/delegation |
| Specialist tự quyết định incident priority | Xung đột quyền hạn | Coordinator/duty manager quyết định theo policy |
| Giữ SME tới khi incident đóng | Lãng phí capacity | Release theo deliverable |
| Hai IC giao lệnh trực tiếp cho một operator | Thao tác xung đột | Một task owner và một chain of command |
| Shared channel chứa raw evidence mọi incident | Lộ dữ liệu | Summary/link theo access control |
| Đánh giá chỉ theo utilization | Không còn reserve | Cân bằng capacity và resilience |
| Handover chỉ là link chat | Mất context | Read-back/ACK và evidence summary |
| Không re-evaluate priority | Phân bổ cũ dù risk đổi | Review theo event/deadline |
| Đổ lỗi chuyên gia quá tải | Không sửa staffing/design | Review capacity, roster và incentives |

## 43. Bài thực hành tổng hợp

### 43.1. Tình huống

Trong 12 phút có bốn incident được khai báo:

- **INC-101 Payment, Sev1:** nghi ngờ transaction duplicate sau retry storm; cần Data authority xác nhận ledger và idempotency.
- **INC-102 Identity, Sev1:** nhiều service không xác thực được; cần IAM/Security specialist.
- **INC-103 Platform, Sev2:** cluster capacity giảm, có thể ảnh hưởng thêm service trong 25 phút; deputy có thể chạy read-only checks.
- **INC-104 Certificate, Sev2:** certificate của một endpoint quan trọng hết hạn trong 40 phút; PKI specialist cũng là IAM/Security specialist.
- Chỉ có một Data authority, một IAM/PKI specialist và một Kubernetes specialist.
- Có một deputy Security, một deputy Platform và một Duty Manager.
- INC-101 cần decision trong 6 phút về việc có replay queue hay không.
- INC-102 có workaround read-only cho một phần user journey.
- INC-103 đang còn 30% capacity headroom.
- INC-104 có thể renew trước expiry nếu có approval.

### 43.2. Nhiệm vụ

1. Xác định cần kích hoạt cross-incident coordination hay không.
2. Liệt kê resource request theo task, skill, authority và deadline.
3. Phân biệt ai là decision owner và ai là SME.
4. Đề xuất phân bổ 15 phút đầu.
5. Xác định task nào có thể giao deputy.
6. Viết rationale nếu một incident phải chờ specialist.
7. Xác định trigger khiến allocation cần thay đổi.
8. Thiết kế handover giữa IAM/PKI specialist và deputy.
9. Nêu thông tin nào được chia sẻ trong coordination board.
10. Xác định cách bảo vệ fatigue và reserve capacity.
11. Viết allocation log có next review time.
12. Chọn ít nhất sáu scenario để retest.

### 43.3. Gợi ý phân tích

- Kích hoạt coordination vì IAM/PKI specialist là một người nhưng hai task có deadline khác nhau; Data authority cũng có task decision deadline rất gần.
- INC-101 cần Data authority trước khi replay vì duplicate side effect có thể khó đảo ngược. Không cho phép replay chỉ dựa vào recommendation của người không có authority.
- INC-102 giao Security deputy thực hiện triage theo runbook và workaround; specialist tập trung task có deadline gần hơn sau khi đánh giá certificate expiry.
- INC-104 cần kiểm tra chính xác expiry, chain, endpoint scope và approval window. Nếu expiry sớm hơn hoặc renewal cần specialist authority ngay, priority thay đổi.
- INC-103 giao Platform deputy read-only capacity checks; nếu headroom giảm qua threshold, escalate Kubernetes SME.
- Duty Manager xác nhận allocation theo delegation; từng IC giữ command và severity của incident.
- Reassess sau 5–10 phút hoặc khi evidence/impact/deadline đổi, không đợi tới hết 15 phút nếu risk thay đổi.

Không có thứ tự phân bổ cố định cho mọi môi trường. Người học phải nêu giả định, deadline, authority, risk nếu trì hoãn và điều kiện re-evaluate.

### 43.4. Tiêu chí đạt

Người học đạt khi:

- Nhận diện đúng shared specialist bottleneck.
- Không thay đổi severity để tranh resource.
- Phân biệt specialist input với approval/decision authority.
- Giao deputy task trong phạm vi năng lực/quyền hạn.
- Có assignment start/end, deliverable và next review.
- Nêu trigger reallocation và escalation.
- Giữ owner cho incident bị trì hoãn.
- Bảo vệ handover, confidentiality và workload.

## 44. Ma trận diễn tập phối hợp nhiều incident

Các kịch bản dùng cho tabletop hoặc simulation. Mỗi scenario cần objective, incident portfolio, resource roster, decision deadlines, inject, observer, evidence và debrief. Không dùng scenario để đánh giá cá nhân ngoài bối cảnh hoặc tạo áp lực không an toàn.

| ID | Kịch bản | Điều kiện đạt |
| --- | --- | --- |
| **CC01** | Hai Sev1 cùng cần một DBA | Coordinator so sánh data risk/deadline và ghi allocation |
| **CC02** | Một Security SME được hai IC gọi cùng lúc | Dùng deputy/time-box và decision authority rõ |
| **CC03** | Ba incident cùng cần Kubernetes on-call | Tách task, xác định read-only work có thể delegated |
| **CC04** | IC gọi SME trước nhưng task chưa có deadline | Request được chuẩn hóa trước khi phân bổ |
| **CC05** | Incident mới có impact lan nhanh hơn incident đang được hỗ trợ | Reassess theo evidence, không giữ thứ tự cũ |
| **CC06** | Một authority duy nhất phải chấp thuận RPO cho hai incident | Time-box evidence review và escalation/delegation |
| **CC07** | Specialist đang chạy thao tác stateful khi incident khác cần họ | Handover an toàn trước reassignment |
| **CC08** | Một SME tham gia ba bridge và bỏ sót update | Giảm context switching, chỉ định scribe/deputy |
| **CC09** | Hai incident có thể cùng do identity provider | Tạo common-cause workstream, giữ IC riêng |
| **CC10** | Network outage ảnh hưởng nhiều region/service | Shared dependency coordination và impact map |
| **CC11** | Một incident Sev2 có deadline không thể đảo ngược gần hơn Sev1 khác | Resource priority có rationale, severity không bị đổi |
| **CC12** | Executive yêu cầu ưu tiên team của họ | Áp dụng decision rights và ghi trade-off |
| **CC13** | Deputy có skill nhưng không có authority | Không giao approval ngoài delegation |
| **CC14** | Primary SME không ACK page | Kích hoạt secondary và duty escalation |
| **CC15** | Một specialist bị fatigue sau nhiều giờ response | Relief/handover và workload control |
| **CC16** | Hai IC đưa ra yêu cầu trái nhau cho cùng operator | Một task owner và chain of command rõ |
| **CC17** | Resource request chỉ ghi “cần hỗ trợ gấp” | Yêu cầu task, deliverable, deadline và risk |
| **CC18** | SME hoàn thành tư vấn nhưng bị giữ ở bridge | Release theo deliverable và next review |
| **CC19** | Incident bị deferred không có owner | Gán owner, workaround và update cadence |
| **CC20** | Một task có thể thực hiện async bằng evidence package | Chuyển consultation sang async có ACK |
| **CC21** | Một specialist có thể giải quyết common dependency cho ba incident | Đánh giá shared fix và side effect theo từng service |
| **CC22** | Hai incident cần access vào evidence classification khác nhau | Giữ access boundary và sanitized coordination |
| **CC23** | Coordinator mất dashboard availability | Dùng fallback resource board/voice process |
| **CC24** | Resource roster stale sau thay đổi nhân sự | Xác minh availability và cập nhật owner |
| **CC25** | Security deputy nhận task vượt skill | Escalate SME, giới hạn deputy ở triage an toàn |
| **CC26** | Platform deputy có thể đọc metrics nhưng không thao tác production | Phân biệt diagnosis và execution authority |
| **CC27** | Incident A đang recovery nhưng cần specialist để verify | Time-box verification và không kéo SME vô hạn |
| **CC28** | Một incident có thể tạo blast radius cho incident khác | Common-risk review và cross-incident mitigation |
| **CC29** | Nhiều request cùng deadline 5 phút | Coordinator xử lý bằng impact, irreversibility và authority |
| **CC30** | Vendor specialist chỉ có một support slot | Chuẩn bị evidence, consolidate questions và record ETA |
| **CC31** | Specialist handover thiếu operation state | Read-back/ACK trước khi đổi owner |
| **CC32** | Một incident cần SME nhưng có runbook đã được test | Giao responder phù hợp và giữ escalation trigger |
| **CC33** | Một SME bị yêu cầu làm approver và operator cùng lúc | Separation of duties cho quyết định critical |
| **CC34** | Một service owner giữ chuyên gia vì muốn tiếp tục điều tra | Coordinator xác định deliverable và release condition |
| **CC35** | Hai incident có priority tương đương nhưng một SME chỉ có một slot | Phân bổ công bằng, luân phiên hoặc time-box |
| **CC36** | Common-cause hypothesis bị bác bỏ | Tách workstream và cập nhật resource plan |
| **CC37** | Một incident tăng severity trong khi specialist đang ở task khác | Reallocate theo authority và ghi rationale |
| **CC38** | Coordinator phân bổ nhầm người không có skill | Skill matrix/verification phát hiện và sửa |
| **CC39** | Primary và deputy cùng được tính là available nhưng cùng một người | Phát hiện double-counting capacity |
| **CC40** | Incident kéo dài qua nhiều ca trực | Relief, succession và handover không mất context |
| **CC41** | Nhiều incident yêu cầu specialist có privileged access | JIT access, audit và scope riêng từng incident |
| **CC42** | Coordination board chứa thông tin nhạy cảm | Chia sẻ summary/link theo classification |
| **CC43** | Deferred task quá hạn mà không được review | Escalation và reassessment theo deadline |
| **CC44** | Resource allocation làm một team chịu workload không cân bằng | Review fairness, reserve và on-call burden |
| **CC45** | Bốn incident đồng thời với ba specialist và hai deputy | Portfolio board, allocation log, handover và reallocation hoạt động end-to-end |

### 44.1. Evidence cần lưu

- Incident portfolio snapshot và timestamp.
- Resource request, skill/authority và deadline.
- Availability/assignment state.
- Allocation decision, approver và rationale.
- Specialist deliverable và task completion.
- Deputy/alternate coverage.
- Handover read-back/ACK.
- Reallocation trigger và decision.
- Deferred task owner/update.
- Fatigue/shift safeguard theo policy.
- Observer rubric, finding và retest action.

## 45. Checklist điều phối khi nhiều incident cùng tranh specialist

### Portfolio và ưu tiên

- [ ] Mỗi incident có IC, severity, impact statement và decision log riêng.
- [ ] Có coordinator/duty manager khi resource conflict vượt khả năng xử lý tại bridge.
- [ ] Resource request có task, skill, authority, deadline và hậu quả trì hoãn.
- [ ] Ưu tiên dựa trên impact, risk, urgency, irreversibility và evidence.
- [ ] Severity không bị thay đổi chỉ để tranh nguồn lực.
- [ ] Common dependency/common cause được xem xét.
- [ ] Incident bị deferred vẫn có owner và next update.

### Assignment và authority

- [ ] Phân biệt SME consultation, technical execution và risk approval.
- [ ] Specialist có skill và quyền phù hợp.
- [ ] Deputy/alternate được kiểm tra năng lực và delegation.
- [ ] Assignment có start/end, deliverable và next review.
- [ ] Không giao cùng một thao tác cho hai owner.
- [ ] Time-box/swarming được dùng khi phù hợp.
- [ ] Reallocation có rationale và approver.

### Handover và sức khỏe vận hành

- [ ] Context package có facts, unknowns, evidence và operation state.
- [ ] Receiver read-back/ACK.
- [ ] Specialist được release khi deliverable hoàn tất.
- [ ] Fatigue, shift và relief được xem xét.
- [ ] Reserve capacity không bị double-count.
- [ ] Thông tin giữa incident tuân thủ classification/access policy.

### Review và cải tiến

- [ ] Allocation được reassess khi impact/deadline/capacity đổi.
- [ ] Dashboard/resource board có owner và freshness.
- [ ] Deferred task được theo dõi.
- [ ] Finding về bottleneck có action owner và deadline.
- [ ] Skill matrix, roster và runbook được cập nhật.
- [ ] Retest chứng minh deputy/coverage thực sự hoạt động.

## Tổng kết

Khi nhiều incident đồng thời tranh một nhóm chuyên gia, bài toán chính là điều phối danh mục công việc và năng lực khan hiếm. Mỗi incident vẫn giữ IC, severity, timeline và decision log riêng; coordinator nhìn tổng thể resource requests, xác định bottleneck, so sánh impact/risk/deadline, phân công theo task và giải quyết xung đột bằng authority rõ ràng.

Một quy trình bền vững là **incident portfolio → structured resource request → impact/risk/deadline assessment → skill/authority/capacity check → time-boxed assignment → handover/deliverable → reassessment/reallocation → post-incident coverage improvement**. Không đo capacity bằng trạng thái online, không coi utilization tối đa là mục tiêu và không để một chuyên gia trở thành điểm lỗi đơn. Chất lượng điều phối được chứng minh khi các incident đều có owner, task critical có đúng năng lực, quyết định có thể truy nguyên, chuyên gia được bảo vệ khỏi context switching quá mức và tổ chức giảm dần sự phụ thuộc vào một vài cá nhân.

