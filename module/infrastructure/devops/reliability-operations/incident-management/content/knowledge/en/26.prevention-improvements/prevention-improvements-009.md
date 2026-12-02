# Xác minh hành động đã hoàn thành thực sự làm giảm rủi ro

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt việc hoàn thành một task, triển khai thay đổi, kiểm tra thay đổi hoạt động và chứng minh rủi ro đã giảm.
- Viết giả thuyết cải tiến nêu rõ failure mode, điều kiện gây ra, cơ chế kiểm soát và mức giảm rủi ro mong đợi.
- Xác định baseline, phạm vi đo, nguồn dữ liệu, chỉ số dẫn dắt, chỉ số kết quả và thời gian quan sát.
- Thiết kế tiêu chí xác minh trước khi bắt đầu action, gồm kiểm tra triển khai, kiểm tra vận hành và kiểm tra hiệu quả.
- Chọn phương pháp kiểm chứng phù hợp: test chức năng, fault injection có kiểm soát, replay, tabletop, technical drill, sampling, audit hoặc quan sát production.
- Phân biệt bằng chứng một control tồn tại với bằng chứng control thực sự được kích hoạt, ngăn failure hoặc giảm impact.
- Đánh giá rủi ro tái diễn, rủi ro chuyển dịch sang thành phần khác và side effect do action tạo ra.
- Xử lý trường hợp chưa đủ dữ liệu, không có sự cố lặp lại, mẫu quan sát nhỏ hoặc chỉ số thay đổi do yếu tố bên ngoài.
- Thiết lập owner, reviewer, review window, residual risk và điều kiện mở lại action.
- Xác định khi nào có thể đóng action, khi nào chỉ được ghi nhận implementation complete và khi nào cần tiếp tục theo dõi.
- Viết báo cáo effectiveness review có evidence, giới hạn, kết luận và quyết định tiếp theo.
- Xây dựng chương trình retest để bảo đảm cải tiến tiếp tục hoạt động sau thay đổi nhân sự, topology, tải hoặc dependency.

Bài thuộc chương **Cải tiến phòng ngừa** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ **phát hiện, phân cấp mức độ ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu và xác nhận khôi phục** đến **truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó**. Bài này tập trung vào bước sau khi action được triển khai: kiểm chứng xem thay đổi có làm giảm khả năng xảy ra sự cố, giảm phạm vi/tác động hoặc rút ngắn thời gian phát hiện và khôi phục hay không.

> **Nguyên tắc:** Task đóng không đồng nghĩa rủi ro đã giảm. Một action chỉ được xem là hiệu quả khi có bằng chứng cho thấy cơ chế kiểm soát đã hoạt động trong điều kiện liên quan, tạo ra kết quả mong đợi và không đẩy rủi ro sang nơi khác. Nếu chưa có đủ dữ liệu, ghi rõ “đã triển khai, hiệu quả chưa được xác minh” thay vì tuyên bố thành công.

## 1. Vì sao phải xác minh hiệu quả sau khi hoàn thành action?

Sau incident, tổ chức thường tạo action như:

- Thêm alert cho replication lag.
- Cập nhật runbook failover.
- Bổ sung approval gate cho emergency change.
- Tách runner khỏi production credential.
- Tạo synthetic test cho critical user journey.
- Thêm capacity headroom hoặc rate limit.
- Diễn tập lại quy trình handover.
- Cải thiện quyền truy cập dashboard và paging dự phòng.

Các action này có thể được đánh dấu Done khi code đã merge, tài liệu đã cập nhật, alert đã tạo hoặc training đã diễn ra. Nhưng những trạng thái đó chưa trả lời được câu hỏi quan trọng: **nếu điều kiện gây incident xuất hiện lại, tổ chức có phát hiện sớm hơn, ngăn failure, giảm impact hoặc phục hồi tốt hơn không?**

Ví dụ, alert replication lag đã được tạo nhưng:

- Không gửi tới đúng on-call.
- Ngưỡng quá cao nên cảnh báo tới muộn.
- Alert không phân biệt replica đang phục vụ read với replica đủ điều kiện promotion.
- Dashboard dùng dữ liệu stale.
- Người nhận không có runbook hoặc quyền xử lý.
- Alert firing nhưng không có ACK escalation.

Action có thể hoàn thành về mặt cấu hình nhưng không làm giảm risk trong thực tế.

Tương tự, runbook mới có thể được publish nhưng không thể truy cập khi SSO lỗi; training có thể hoàn tất nhưng người học chưa thực hiện được thao tác; automation có thể chạy thành công trên staging nhưng sai khi workload đạt tải thực tế.

## 2. Phân biệt completion, implementation, operation và effectiveness

Bốn mức này cần được ghi riêng:

| Mức | Câu hỏi | Bằng chứng ví dụ |
| --- | --- | --- |
| **Task completion** | Công việc được giao đã được đánh dấu xong chưa? | Ticket, owner, timestamp |
| **Implementation verification** | Thay đổi đã được triển khai đúng thiết kế chưa? | Config diff, deployment, review |
| **Operational verification** | Control có thực sự chạy trong điều kiện dự kiến không? | Alert delivery, test execution, ACK |
| **Effectiveness verification** | Rủi ro hoặc hậu quả đã giảm theo tiêu chí chưa? | Drill result, SLI, failure rate, detection/recovery time |

Một action có thể đạt hai mức đầu nhưng chưa đạt hai mức sau. Ví dụ, rule alert đã được merge và deploy, nhưng chưa thử end-to-end. Khi đó không nên ghi “risk reduced”; nên ghi “implementation complete, operational/effectiveness verification pending”.

### 2.1. Trạng thái action nên rõ ràng

Có thể dùng các trạng thái:

- **Open:** chưa bắt đầu hoặc chưa có thay đổi.
- **In progress:** đang thực hiện.
- **Implemented:** thay đổi đã triển khai và có bằng chứng.
- **Operationally verified:** control đã chạy qua test phù hợp.
- **Effectiveness pending:** chưa đủ thời gian hoặc dữ liệu để đánh giá tác động.
- **Effective:** đạt tiêu chí giảm risk đã định.
- **Partially effective:** cải thiện một phần, còn gap.
- **Ineffective:** không đạt mục tiêu hoặc tạo side effect nghiêm trọng.
- **Superseded:** action được thay bằng biện pháp khác có liên kết.
- **Accepted residual risk:** chưa thể giảm thêm; authority chấp nhận residual risk theo policy.

Không dùng trạng thái “Closed” làm bằng chứng duy nhất về effectiveness.

## 3. Bắt đầu bằng risk hypothesis

Mỗi action nên có một giả thuyết có thể kiểm tra:

**Khi [failure mode/điều kiện], [control hoặc thay đổi] sẽ [thay đổi hành vi], từ đó [giảm xác suất/impact/duration], được xác minh bằng [evidence/metric] trong [review window].**

Ví dụ:

> Khi database replica lag vượt ngưỡng, alert mới sẽ phát tới primary on-call trong vòng 2 phút, kèm service, region, lag freshness và runbook link; responder ACK và xác minh writer/recovery state trước khi promotion. Điều này dự kiến giảm thời gian phát hiện trạng thái replication bất thường và ngăn promotion dựa trên metric stale. Xác minh bằng test alert end-to-end và hai bài diễn tập regional failover.

Một risk hypothesis tốt gồm:

1. Failure mode cụ thể.
2. Điều kiện hoặc contributing factor.
3. Action/control sẽ thay đổi điều gì.
4. Cơ chế tác động tới risk.
5. Kết quả mong đợi.
6. Phép đo hoặc bằng chứng.
7. Phạm vi và thời gian kiểm chứng.
8. Giới hạn hoặc giả định.

Nếu không giải thích được action làm giảm risk bằng cơ chế nào, action có thể quá chung chung hoặc chưa đúng nguyên nhân.

## 4. Mô hình rủi ro trước và sau action

Đánh giá risk trước và sau cần dùng cùng định nghĩa và cùng phạm vi.

Một risk statement nên nêu:

- Failure event có thể xảy ra.
- Điều kiện/contributing factors.
- Tài sản, service, user journey hoặc data class bị ảnh hưởng.
- Likelihood hoặc frequency nếu có dữ liệu.
- Impact và blast radius.
- Khả năng phát hiện.
- Thời gian mitigation/recovery.
- Controls hiện có.
- Residual risk sau action.

Không nên chỉ giảm điểm risk từ “High” xuống “Medium” vì action đã được đóng. Cần evidence cho thấy ít nhất một thành phần risk đã thay đổi.

### 4.1. Ví dụ

Trước action:

- Failure mode: certificate hết hạn làm TLS handshake thất bại.
- Exposure: một nhóm endpoint dùng chung inventory thủ công.
- Detection: alert chỉ chạy trước expiry 24 giờ, không kiểm tra certificate đang được serve.
- Impact: một số critical API có thể mất kết nối.
- Recovery: phụ thuộc thao tác rotate thủ công ngoài giờ.

Action:

- Inventory tự động theo endpoint.
- Synthetic kiểm tra certificate chain thực tế.
- Alert theo expiry và handshake failure.
- Runbook rotation và escalation.

Sau action cần kiểm tra inventory coverage, probe coverage, alert delivery, rotation success và thời gian khôi phục trong diễn tập. Chỉ tạo một dashboard mới chưa chứng minh risk đã giảm.

## 5. Phân biệt xác suất, impact, detectability và recovery

Action có thể giảm risk theo nhiều cơ chế:

- **Prevention:** giảm xác suất failure xảy ra.
- **Detection:** giảm thời gian phát hiện hoặc tăng xác suất phát hiện.
- **Containment:** giảm blast radius hoặc ngăn lan rộng.
- **Mitigation:** giảm mức độ tác động khi failure đã xảy ra.
- **Recovery:** giảm thời gian phục hồi hoặc tăng khả năng khôi phục đúng.
- **Resilience:** duy trì critical function khi một dependency lỗi.
- **Governance:** giảm khả năng thay đổi không được kiểm soát hoặc quyết định vượt authority.

Không yêu cầu mọi action phải giảm likelihood. Một action tăng khả năng phát hiện hoặc giảm recovery time vẫn có thể làm giảm overall risk.

### 5.1. Chuỗi cơ chế

~~~mermaid
flowchart LR
    A["Failure mode"] --> B["Contributing conditions"]
    B --> C["Action / control"]
    C --> D["Changed system behavior"]
    D --> E["Leading indicator"]
    E --> F["Observed incident outcome"]
    F --> G["Residual risk review"]
~~~

Cần kiểm tra từng mắt xích. Nếu action không làm thay đổi hành vi của hệ thống, nó khó tạo ra risk reduction.

## 6. Xác định mục tiêu hiệu quả trước khi triển khai

Không đợi tới lúc action hoàn tất mới quyết định đo gì. Trước khi triển khai, ghi:

- Risk/failure mode được xử lý.
- Baseline trước thay đổi.
- Expected behavior.
- Metric/evidence cần thu.
- Threshold hoặc acceptance criteria.
- Review window.
- Population/cohort/region áp dụng.
- Owner và reviewer.
- Điều kiện rollback hoặc mở lại action.
- Residual risk nếu không đạt.

Ví dụ:

| Thành phần | Nội dung |
| --- | --- |
| Risk | Alert không phát hiện payment failure theo cohort |
| Baseline | Chỉ có aggregate service alert |
| Action | Thêm synthetic theo payment journey và region |
| Expected behavior | Phát hiện lỗi cohort trong threshold của service policy |
| Evidence | Probe run, alert event, routing, ACK |
| Acceptance | Tất cả critical region/cohort trong scope được kiểm tra |
| Review window | Technical test + diễn tập + theo dõi sau rollout |
| Residual risk | Cohort không có probe hoặc failure ngoài test path |

Ngưỡng thật phải lấy từ SLO, RTO, policy và baseline; không dùng ví dụ làm chuẩn áp dụng chung.

## 7. Ba loại verification phải tách biệt

### 7.1. Implementation verification

Xác nhận thay đổi đã được đưa vào đúng nơi:

- Config/version đúng.
- Code review và approval đủ.
- Deployment đúng environment/region/cohort.
- Rollout không bị bỏ sót.
- Feature flag hoặc policy đúng scope.
- Tài liệu có version/owner.
- Access và dependency đã được cấu hình.

### 7.2. Operational verification

Xác nhận control hoạt động khi được gọi:

- Alert trigger và routing đúng.
- Runbook truy cập được.
- Operator có quyền phù hợp.
- Automation chạy đúng precondition.
- Backup/restore có thể thực thi.
- Handover/paging ACK hoạt động.
- Control có log/audit và trạng thái rõ.

### 7.3. Effectiveness verification

Xác nhận control tạo ra thay đổi risk:

- Failure mode bị ngăn trong test có kiểm soát.
- Detection time giảm.
- Blast radius nhỏ hơn.
- Recovery đạt RTO/RPO.
- Lỗi tái diễn giảm trong exposure tương đương.
- Critical user journey tiếp tục hoạt động.
- Control vẫn có hiệu lực sau thay đổi tải/topology/owner.

Một test đơn lẻ có thể xác nhận operational behavior nhưng chưa đủ kết luận effectiveness lâu dài.

## 8. Chọn loại action và cách kiểm chứng tương ứng

| Loại action | Mục tiêu | Cách xác minh phù hợp |
| --- | --- | --- |
| Alert/detection | Phát hiện sớm và route đúng | Synthetic trigger, alert delivery, ACK drill |
| Runbook | Hướng dẫn thao tác đúng và an toàn | Walkthrough, tabletop, technical drill |
| Automation | Thực hiện đúng, idempotent, có guardrail | Unit/integration/fault test, staged rollout |
| Architecture/redundancy | Giảm failure domain hoặc tăng resilience | Failover/fault injection có kiểm soát |
| Capacity | Giữ headroom dưới tải dự kiến | Load/stress/soak test, saturation trend |
| Security/access | Giảm privilege/exposure | Access review, negative test, audit |
| Data protection | Khôi phục đúng recovery point | Restore test, checksum/invariant, reconciliation |
| Process/authority | Quyết định và escalation đúng | Tabletop, decision-record review |
| Training | Người học thực hiện được hành vi | Observed drill, rubric, retest |
| Communication | Status chính xác và đúng nhịp | Simulation, message review, audience check |
| Handover | Context và ownership không bị mất | Shift simulation, read-back/ACK |
| Vendor/dependency | Có fallback và escalation | Provider outage tabletop, dependency drill |

Chọn phép thử phù hợp với claim. Không dùng attendance sheet để chứng minh kỹ năng, hoặc screenshot config để chứng minh recovery capability.

## 9. Baseline: biết trạng thái trước khi thay đổi

Baseline là trạng thái tham chiếu trước action. Có thể gồm:

- Tỷ lệ failure hoặc incident frequency.
- SLI/SLO theo service, cohort, region hoặc dependency.
- Time to detect, acknowledge, mitigate và verified recovery.
- Alert precision/false positive/false negative.
- Runbook success rate.
- Backup restore success và recovery point.
- Capacity headroom, queue backlog, saturation.
- Access/privilege coverage.
- Drill pass rate và recurring findings.
- Số lần bypass control hoặc emergency exception.

Baseline cần ghi:

- Khoảng thời gian lấy mẫu.
- Phạm vi service/cohort.
- Nguồn dữ liệu và độ mới.
- Các thay đổi đã xảy ra trong giai đoạn đo.
- Mức độ đầy đủ và giới hạn.
- Định nghĩa metric.

Nếu baseline không tồn tại, không bịa số trước action. Có thể dùng technical test hoặc proxy measure, đồng thời đánh dấu rằng không có baseline lịch sử để so sánh.

## 10. Leading indicators và lagging indicators

### 10.1. Leading indicators

Leading indicator cho thấy control có khả năng hoạt động trước khi incident tái diễn:

- Alert test được gửi và ACK.
- Runbook được truy cập trong thời gian yêu cầu.
- Backup restore test thành công.
- Certificate inventory coverage.
- Runner isolation compliance.
- Failover precondition test.
- Critical dependency có owner và fallback.
- Handover read-back completeness.
- Automation guardrail test pass.

### 10.2. Lagging indicators

Lagging indicator phản ánh kết quả đã xảy ra:

- Số incident cùng failure mode.
- Customer impact duration.
- Error budget consumed.
- Data loss/duplicate event.
- Time to recovery.
- Repeat incident rate.
- Security exposure hoặc unauthorized change.
- Số lần degraded mode kéo dài.

Leading indicator hữu ích khi failure hiếm. Lagging indicator hữu ích để kiểm tra kết quả thực tế nhưng cần đủ exposure và thời gian.

### 10.3. Dùng cả hai

Nếu alert test thành công nhưng incident thực tế vẫn không được phát hiện, cần xem test có đại diện failure mode và routing thực tế không. Nếu không có incident tái diễn trong một tháng, điều đó không chứng minh prevention đã hiệu quả nếu failure hiếm và exposure thấp.

## 11. Định nghĩa metric và tránh đo sai

Mỗi metric cần có:

- Tên và mục đích.
- Numerator/denominator nếu là tỷ lệ.
- Đơn vị.
- Scope/cohort.
- Aggregation window.
- Source và freshness.
- Exclusion.
- Owner.
- Threshold/target.
- Cách xử lý missing data.

Ví dụ “alert coverage 100%” cần làm rõ: 100% service, 100% critical signals hay 100% synthetic test? Alert tồn tại nhưng không route/ACK thì coverage theo config không đại diện detection capability.

Không đổi định nghĩa metric sau action để tạo cảm giác cải thiện. Nếu phải thay đổi, ghi version và tính lại baseline khi có thể.

## 12. Xác định review window

Hiệu quả cần được quan sát trong thời gian đủ dài để đại diện điều kiện liên quan.

Xem xét:

- Tần suất failure mode.
- Chu kỳ tải và seasonality.
- Release cadence.
- Rotation/expiry cycle.
- Ca trực và handover.
- Số lần backup/restore/failover được thực hiện.
- Thời gian để metric ổn định sau rollout.
- Thời gian tồn tại của residual risk.

Một alert có thể được test ngay; hiệu quả trong incident thực tế cần quan sát lâu hơn. Một backup cần restore drill định kỳ; không thể chờ tới khi production mất dữ liệu mới đánh giá.

### 12.1. Review theo nhiều mốc

- **Immediate:** kiểm tra config/deployment.
- **Short-term:** test control end-to-end.
- **Operational window:** quan sát nhiều ca trực, workload và release.
- **Periodic:** retest theo lịch hoặc sau thay đổi lớn.
- **Event-triggered:** retest khi incident, architecture change hoặc provider change xảy ra.

## 13. Chọn population, cohort và phạm vi kiểm tra

Không chỉ test một instance nếu action áp dụng cho nhiều service/region.

Phân lớp theo:

- Production/staging/sandbox.
- Region/AZ/cluster.
- Tenant/customer tier.
- Criticality và data class.
- Service version.
- Primary/backup path.
- Business journey.
- On-call shift/team.
- Cloud/provider/dependency.

Có thể chọn sampling khi population lớn, nhưng cần lý do, phương pháp và giới hạn. Với critical control hoặc failure mode có hậu quả nghiêm trọng, cần kiểm tra toàn bộ scope trọng yếu hoặc chứng minh coverage bằng cơ chế tự động.

## 14. Thiết kế acceptance criteria

Tiêu chí đạt cần có thể đánh giá độc lập:

- Hành vi cần xảy ra.
- Phạm vi được kiểm tra.
- Ngưỡng/thời gian.
- Điều kiện an toàn.
- Bằng chứng chấp nhận.
- Người xác nhận.
- Điều kiện không đạt hoặc inconclusive.

Ví dụ:

> Trong drill regional failover được phê duyệt, hệ thống phải từ chối promotion khi source writer chưa được fence; sau khi fencing được xác minh và Data authority chấp thuận recovery point, promotion hoàn thành trong RTO mục tiêu, business transaction và data invariants đạt, mọi decision/change được audit.

Tiêu chí này kiểm tra cả việc ngăn hành động nguy hiểm lẫn khả năng hoàn thành recovery an toàn.

## 15. Verification độc lập và tránh tự chấm action

Người thực hiện action thường hiểu rõ thay đổi nhưng có thể có thiên kiến xác nhận. Với action có risk cao, nên tách:

- Action owner: triển khai.
- Technical verifier: kiểm tra correctness.
- Effectiveness reviewer: đánh giá risk reduction.
- Risk owner: chấp nhận residual risk.
- Service owner: xác nhận outcome nghiệp vụ.

Không phải action nhỏ nào cũng cần nhiều người. Nhưng với security, data integrity, disaster recovery, access privilege và shared platform, cần reviewer độc lập theo policy.

### 15.1. Evidence không phải lời khẳng định

“Đã test và OK” không đủ. Ghi test case, input, expected result, actual result, timestamp, environment, build/config version và người xác nhận.

## 16. Xác minh alert và detection improvements

Một action alert/detection nên kiểm tra:

1. Signal có được tạo khi failure mode xuất hiện?
2. Signal có đúng service, region, cohort và severity?
3. Metric freshness/staleness có được hiển thị?
4. Alert có route tới primary/backup?
5. Có ACK và escalation khi không ACK?
6. Message có runbook, owner và action rõ?
7. Alert noise có tăng quá mức?
8. False negative/false positive được theo dõi?
9. Alert có còn hoạt động khi dashboard/control plane lỗi?
10. Người nhận có quyền và công cụ xử lý?

### 16.1. Các chỉ số hữu ích

- Detection coverage theo critical journey.
- Time from signal to alert.
- Alert delivery success.
- ACK latency.
- Escalation success.
- False positive rate.
- False negative test result.
- Stale telemetry detection.
- Actionability/diagnostic completeness.

Không tối ưu alert volume thấp bằng cách tắt tín hiệu quan trọng. Mục tiêu là tín hiệu chính xác, có thể hành động và phù hợp severity.

## 17. Xác minh runbook improvements

Runbook mới chỉ có giá trị nếu responder có thể tìm, hiểu và thực hiện an toàn.

Kiểm tra:

- Đúng version và owner.
- Truy cập được từ on-call environment và fallback channel.
- Preconditions và permissions rõ.
- Lệnh/target/context được xác nhận trước khi chạy.
- Có expected output và stop condition.
- Có rollback/forward recovery.
- Có escalation và authority.
- Được test bởi người không viết tài liệu.
- Không chứa secret hoặc thông tin sai.
- Có review trigger sau architecture/change.

### 17.1. Kiểm tra usability

Yêu cầu responder chưa tham gia viết runbook thực hiện một scenario phù hợp. Quan sát:

- Có tìm được tài liệu?
- Có chọn đúng service/environment?
- Có hiểu bước nào chỉ là read-only?
- Có nhận ra khi nào cần dừng?
- Có gọi đúng authority?
- Có xác minh outcome?

Nếu người viết chỉ có thể giải thích bằng miệng phần còn thiếu, runbook chưa tự chứa đủ.

## 18. Xác minh automation và guardrails

Automation có thể giảm lỗi thao tác nhưng cũng khuếch đại lỗi nếu precondition sai.

Kiểm tra:

- Input validation.
- Identity/permission scope.
- Idempotency và retry behavior.
- Concurrency/locking.
- Dry-run/plan mode.
- Target/environment confirmation.
- Timeout và unknown operation state.
- Stop condition/circuit breaker.
- Audit/logging.
- Rollback hoặc forward recovery.
- Behavior khi dependency unavailable.
- Rate limit và blast radius.

Test cả happy path và failure path. Một automation được kiểm tra trên một input duy nhất chưa đủ để chứng minh an toàn.

## 19. Xác minh backup, restore và disaster recovery

Backup job thành công chỉ chứng minh dữ liệu được ghi theo trạng thái job; không chứng minh restore usable.

Kiểm tra:

- Backup completeness và consistency.
- Encryption/key availability.
- Retention và immutability.
- Restore permissions.
- Recovery point và timestamp.
- Checksum/integrity.
- Application compatibility.
- Transaction/business invariants.
- RTO/RPO đạt trong test.
- Restore runbook và owner.
- Kết quả trong environment cô lập.
- Bằng chứng cleanup và bảo vệ dữ liệu sau drill.

Đối với DR, cần kiểm tra cả failover lẫn failback/forward recovery khi phù hợp. Không tuyên bố multi-region resilience chỉ từ việc có replica.

## 20. Xác minh security và access improvements

Ví dụ action: thay long-lived credential bằng workload identity.

Kiểm tra:

- Workload đúng identity.
- Scope/role least privilege.
- Token lifetime và audience.
- Rotation/revocation.
- Không còn credential cũ được chấp nhận.
- Audit log ghi đúng principal.
- Negative test chứng minh quyền ngoài scope bị từ chối.
- Break-glass vẫn hoạt động theo policy.
- Dependency và service account inventory đầy đủ.
- Không tạo outage do credential rotation.

Security improvement cần test cả access được phép và access phải bị từ chối. Chỉ thấy pipeline chạy thành công không chứng minh privilege đã giảm.

## 21. Xác minh process, authority và communication improvements

Với action quy trình:

- Decision owner và deputy có rõ?
- Escalation path có ACK?
- Approval có đúng delegation?
- Decision log có facts, unknowns, scope và expiry?
- Status update có impact, action, owner và next update?
- Handover có read-back/ACK?
- Postmortem action có owner và retest?
- Vai trò được phân công trong điều kiện nhiều incident?
- Quy trình có dùng được khi chat/ticket/SSO lỗi?

Tabletop có thể xác minh hiểu biết và phối hợp. Nếu claim là paging thực sự gửi alert hoặc quyền truy cập hoạt động, cần technical test riêng.

## 22. Xác minh training và năng lực con người

Attendance không chứng minh competence. Với action đào tạo:

- Xác định behavior cần thay đổi.
- Dùng pre/post assessment phù hợp.
- Quan sát người học trong scenario.
- Chấm bằng rubric có mô tả.
- Kiểm tra khả năng dùng runbook/công cụ.
- Thử trong nhiều vai trò hoặc ca trực.
- Đánh giá retention sau một khoảng thời gian.
- Retest sau thay đổi quy trình.

Không kết luận một cá nhân không có năng lực từ một lần diễn tập thiếu thông tin hoặc inject không hợp lý. Cũng không kết luận tổ chức đã sẵn sàng chỉ vì mọi người tham dự khóa học.

## 23. Xác minh architecture và resilience improvements

Action như tách failure domain, thêm redundancy hoặc thay dependency cần kiểm tra:

- Design assumptions có đúng với runtime?
- Failure domain có thực sự độc lập?
- Shared dependency còn tồn tại ở DNS, identity, KMS, network hoặc control plane?
- Capacity target có đủ khi failover?
- Data consistency/ownership có được giữ?
- Monitoring phát hiện được degraded state?
- Failover/failback được thử?
- Rollout có thể rollback?
- Cost/operational burden có tạo risk mới?
- Service owner và on-call có thể vận hành topology mới?

Không xem “đã triển khai thêm node/region” là bằng chứng resilience. Cần chứng minh một failure domain có thể mất mà critical journey vẫn đáp ứng tiêu chí.

## 24. Theo dõi hiệu quả trong production

Production observation cần có guardrail và cách phân biệt thay đổi do action với các yếu tố khác.

Ghi:

- Thời điểm rollout và phạm vi.
- Service version/config version.
- Workload/traffic level.
- Incident/change khác cùng thời gian.
- SLI và failure mode liên quan.
- Metric freshness và data gaps.
- Cohort đã/ chưa áp dụng.
- Control state.
- Side effects.

Nếu có thể, so sánh cohort đã áp dụng với cohort tương đương chưa áp dụng, hoặc so sánh trước/sau trong cùng điều kiện. Không giữ một cohort kém an toàn chỉ để làm control group.

## 25. Phân tích khi không có incident tái diễn

Không có incident cùng loại có thể là tín hiệu tích cực nhưng chưa đủ để kết luận prevention hiệu quả.

Hãy hỏi:

- Failure mode có đủ cơ hội xuất hiện trong review window?
- Workload và exposure có tương đương baseline?
- Có thay đổi khác làm giảm khả năng xuất hiện?
- Alert/test có kiểm tra failure mode cụ thể?
- Có telemetry gap khiến incident không được phát hiện?
- Control có được kích hoạt hay chưa có cơ hội?
- Có thể chạy fault injection/simulation an toàn không?

Nếu failure hiếm, ưu tiên test control có chủ đích, fault injection trong sandbox hoặc scenario replay thay vì chờ incident thật.

## 26. Phân tích khi chỉ số cải thiện nhưng chưa chứng minh causality

Ví dụ MTTR giảm sau khi action được triển khai. Điều đó có thể do:

- Action mới thực sự hiệu quả.
- Tải thấp hơn.
- Incident nhẹ hơn.
- Thành phần khác đã được nâng cấp.
- Đội có nhiều responder hơn.
- Thời gian đo ngắn và mẫu nhỏ.
- Cách tính metric đã thay đổi.

Ghi rõ mức độ kết luận:

- **Verified mechanism:** control đã hoạt động đúng trong test.
- **Observed improvement:** metric cải thiện trong khoảng đo.
- **Attributable improvement:** có bằng chứng hợp lý cho thấy action góp phần tạo cải thiện.
- **Not yet conclusive:** chưa đủ mẫu hoặc có yếu tố gây nhiễu.
- **Ineffective/adverse:** không đạt hoặc làm tăng risk.

Không tuyên bố causality mạnh hơn evidence.

## 27. Cỡ mẫu, biến thiên và giới hạn thống kê

Khi dùng tỷ lệ hoặc thời gian trung bình, cần xem:

- Số lượng sự kiện/sample.
- Phân phối và outlier.
- Seasonality và workload.
- Mức độ nghiêm trọng của các incident.
- Cohort và denominator.
- Data completeness.
- Khoảng tin cậy hoặc độ biến thiên nếu phù hợp.

Nếu chỉ có hai incident trước action và không có incident sau action, không thể kết luận recurrence rate bằng 0 một cách có ý nghĩa. Báo số lượng exposure và giới hạn. Với rare event, control test và engineering evidence có thể phù hợp hơn thống kê incident count.

## 28. Xác minh side effects và risk transfer

Một action có thể giảm một risk nhưng tạo risk khác:

- Alert mới làm tăng noise và fatigue.
- Rate limit bảo vệ database nhưng làm khách hàng mất chức năng.
- Cache giảm dependency load nhưng tạo stale data.
- Credential rotation giảm exposure nhưng làm consumer mất kết nối.
- Failover tăng availability nhưng tạo consistency risk.
- Backup retention tăng nhưng mở rộng data exposure.
- Automation giảm thao tác tay nhưng tăng blast radius.
- Redundancy tăng availability nhưng tạo shared control-plane dependency.

Effectiveness review phải kiểm tra cả expected benefit và adverse effects. Ghi risk mới, owner và biện pháp xử lý.

## 29. Kiểm tra regression và độ bền theo thời gian

Một control có thể hiệu quả ban đầu nhưng suy yếu sau:

- Release hoặc schema change.
- Thay đổi topology/region.
- Thay đổi owner/on-call.
- Credential rotation.
- Provider API change.
- Tăng traffic/tenant.
- Retention hoặc quota change.
- Runbook/alert migration.
- Decommission một dependency.

Đặt retest trigger theo event và lịch. Với critical control, kiểm tra sau change có thể quan trọng hơn một lịch kiểm tra cố định.

## 30. Khi action không hiệu quả

Không đóng action bằng cách thay mô tả hoặc hạ severity. Quy trình:

1. Ghi expected vs actual.
2. Xác định implementation có đúng không.
3. Kiểm tra control đã được kích hoạt trong điều kiện test chưa.
4. Xem giả thuyết ban đầu có đúng không.
5. Xác định side effect hoặc risk transfer.
6. Thu thập evidence mới.
7. Mở lại action hoặc tạo action thay thế liên kết.
8. Cập nhật risk register và residual risk.
9. Thông báo risk owner/authority.
10. Thiết kế retest phù hợp hơn.

### 30.1. Các dạng thất bại

- **Not implemented:** thay đổi chưa được rollout hết.
- **Implemented incorrectly:** config/code không đúng thiết kế.
- **Not triggered:** điều kiện kích hoạt không xảy ra.
- **Triggered but ineffective:** control chạy nhưng không ngăn/giảm failure.
- **Wrong hypothesis:** action không tác động vào contributing factor.
- **Insufficient coverage:** chỉ một số cohort/region được bảo vệ.
- **Adverse side effect:** tạo risk mới lớn hơn.
- **Evidence insufficient:** chưa thể kết luận.

## 31. Khi action chỉ hiệu quả một phần

Có thể action giảm detection time nhưng không giảm impact; hoặc giảm một cohort nhưng không áp dụng cho region khác.

Ghi:

- Phần nào đạt.
- Phần nào chưa đạt.
- Scope/conditions của hiệu quả.
- Residual risk.
- Có cần thêm action hay chấp nhận risk?
- Ai có quyền chấp nhận.
- Khi nào review lại.

Không dùng trạng thái “Effective” nếu acceptance criteria chỉ đạt ở một phần quan trọng mà không ghi rõ giới hạn.

## 32. Tiêu chí đóng action

Một action có thể đóng khi:

- Scope triển khai được xác minh.
- Implementation evidence đầy đủ.
- Operational test đạt.
- Effectiveness criteria đạt hoặc limitation được chấp nhận đúng authority.
- Side effects đã được đánh giá.
- Residual risk có owner.
- Tài liệu/runbook/monitoring được cập nhật.
- Retest cadence/trigger được xác định.
- Reviewer độc lập đã xác nhận khi policy yêu cầu.
- Links tới incident, postmortem và evidence được lưu.

Nếu chưa có đủ exposure để đo outcome dài hạn, có thể đóng phần implementation nhưng giữ effectiveness review ở trạng thái pending. Không đóng toàn bộ risk action bằng một trạng thái chung gây hiểu nhầm.

## 33. Ownership và governance sau khi incident đóng

Mỗi action cần:

- Một accountable owner.
- Người triển khai.
- Reviewer/verifier.
- Risk owner.
- Service owner nếu impact nghiệp vụ.
- Due date và review window.
- Dependency/approval.
- Evidence repository.
- Escalation nếu quá hạn hoặc không đạt.
- Người nhận handover nếu owner thay đổi.

Không để action tồn tại trong postmortem mà không có owner thực tế. Nếu owner rời team, chuyển giao có ACK.

## 34. Evidence package cho effectiveness review

Một package tối thiểu có thể gồm:

- Action ID và incident/postmortem liên quan.
- Risk hypothesis.
- Baseline và định nghĩa metric.
- Scope/population.
- Implementation diff/version.
- Test plan và acceptance criteria.
- Test input, environment và timestamp.
- Expected/actual result.
- Operational evidence.
- Production observation.
- Side effects.
- Statistical/data limitations.
- Residual risk.
- Reviewer conclusion.
- Decision: close, continue, reopen, replace hoặc accept risk.
- Retest date/trigger.

Evidence phải có nguồn, thời điểm, phiên bản và quyền truy cập phù hợp. Screenshot đơn lẻ thường không đủ nếu không có context.

## 35. Case study A: Alert mới đã triển khai nhưng detection chưa cải thiện

**Bối cảnh giả định:** Sau incident payment API, action yêu cầu thêm alert cho lỗi giao dịch theo region. Ticket được đóng khi rule đã merge và deploy.

### 35.1. Effectiveness review

- Implementation: rule tồn tại trên production.
- Operational: test event được tạo nhưng route tới channel cũ.
- Detection: primary on-call không nhận alert; dashboard có signal nhưng không có page.
- Baseline: trước action, lỗi cohort được phát hiện qua customer support sau 18 phút.
- Expected: alert tới primary/backup theo policy và có ACK.
- Actual: notification không đến đúng người.

### 35.2. Kết luận

Action chưa đạt operational verification và không thể kết luận risk giảm. Mở lại action, sửa routing, kiểm tra no-ACK escalation và thực hiện end-to-end test.

### 35.3. Retest

- Tạo synthetic failure theo region.
- Xác minh alert payload và severity.
- Kiểm tra primary ACK.
- Không ACK để kiểm tra backup escalation trong môi trường thử phù hợp.
- Ghi timestamp từ signal tới page/ACK.
- Xác nhận runbook link và owner đúng.

## 36. Case study B: Restore runbook được cập nhật nhưng RTO vẫn không đạt

**Bối cảnh giả định:** Sau một incident database, runbook restore được viết lại và training hoàn tất. Trong technical drill, team mất nhiều thời gian tìm backup encryption key và xác minh application compatibility.

### 36.1. Phân tích

- Task completion: tài liệu cập nhật.
- Implementation: version mới được publish.
- Operational: responder tìm được runbook và chạy được restore.
- Effectiveness: RTO vẫn vượt target vì key access và post-restore validation chưa được tự động hóa.
- Risk hypothesis ban đầu chưa bao phủ dependency KMS và business invariant.

### 36.2. Action tiếp theo

- Thêm key access readiness check.
- Xác minh backup decrypt trong test định kỳ.
- Tự động hóa checksum/business invariant.
- Bổ sung Data/Security owner vào recovery drill.
- Chạy lại restore trong sandbox theo RTO target.

Bài học: tài liệu dễ dùng hơn là một cải thiện, nhưng recovery capability chỉ được chứng minh khi toàn bộ dependency và validation path đạt yêu cầu.

## 37. Case study C: Giảm alert noise nhưng tạo blind spot

**Bối cảnh giả định:** Một action sau incident giảm số alert bằng cách tăng threshold và gom nhiều tín hiệu. On-call ít bị page hơn, nhưng một lỗi theo tenant không còn phát hiện kịp.

### 37.1. Phân tích

- Chỉ số alert volume giảm.
- ACK fatigue có thể giảm.
- Detection coverage theo critical cohort suy giảm.
- Aggregate metric không phản ánh tenant nhỏ nhưng có business impact cao.
- Action tối ưu noise mà không giữ false-negative guardrail.

### 37.2. Cải tiến

- Phân nhóm alert theo service/cohort/criticality.
- Dùng multi-window burn-rate hoặc signal phù hợp.
- Thêm synthetic theo critical journey.
- Test false negative bằng scenario.
- Đánh giá alert quality cùng detection coverage, không chỉ số lượng page.

## 38. Case study D: Automation giảm thao tác tay nhưng tăng blast radius

**Bối cảnh giả định:** Một automation restart worker pool được tạo để giảm MTTR. Script không xác minh cluster context và có thể chạy trên nhiều region khi biến môi trường bị thiếu.

### 38.1. Phân tích

- Implementation: script đã merge và có pipeline.
- Operational: happy path chạy thành công ở staging.
- Effectiveness: drill với context rỗng cho thấy script target sai.
- Side effect: có thể restart diện rộng.
- Risk hypothesis thiếu precondition, target confirmation và stop condition.

### 38.2. Action tiếp theo

- Fail closed khi context thiếu hoặc không rõ.
- Yêu cầu explicit target/region confirmation.
- Thêm dry-run, blast-radius limit và approval.
- Test negative cases và concurrent execution.
- Audit target/result và retest với observer độc lập.

## 39. Báo cáo effectiveness review

Một báo cáo ngắn cần trả lời:

1. Risk/action nào được đánh giá?
2. Action được triển khai ở đâu và phiên bản nào?
3. Baseline là gì và có giới hạn nào?
4. Control có hoạt động trong test?
5. Chỉ số dẫn dắt thay đổi ra sao?
6. Outcome/lagging indicator thay đổi ra sao?
7. Side effects hoặc risk transfer?
8. Evidence đủ mạnh tới mức nào?
9. Residual risk là gì?
10. Kết luận effective/partial/ineffective/pending?
11. Quyết định close/reopen/replace/accept?
12. Owner và retest tiếp theo?

### 39.1. Mẫu kết luận

“Action ACT-204 đã được triển khai trên tất cả production regions và implementation được xác minh bằng config version. End-to-end synthetic test chứng minh alert được tạo và route tới primary on-call; bài no-ACK drill chứng minh backup escalation hoạt động. Trong review window 30 ngày, không có failure mode tương tự được ghi nhận, nhưng exposure thấp nên chưa thể kết luận recurrence risk giảm dựa trên incident count. Control được đánh giá operationally effective; effectiveness dài hạn tiếp tục được theo dõi qua quarterly drill và alert coverage. Residual risk còn lại là các dependency không nằm trong synthetic path.”

## 40. Mẫu effectiveness verification plan

~~~yaml
# EFFECTIVENESS PLAN — ví dụ học tập, không phải cấu hình thực thi.
action:
  id: ACT-INC-204
  incident_id: INC-EXAMPLE-204
  title: Improve regional payment failure detection
  accountable_owner: sre-service-owner
  reviewer: reliability-reviewer

risk_hypothesis:
  failure_mode: regional-payment-failure-not-detected
  contributing_condition: aggregate-alert-hides-cohort-impact
  control_change: regional-business-journey-synthetic
  expected_mechanism: detect-and-page-on-critical-cohort-failure

baseline:
  metric: time_from_failure_to_oncall_ack
  value: 18m
  scope: payment-critical-regions
  period: prior-review-window
  limitations:
    - small-number-of-incidents
    - historical-alert-routing-not-fully-audited

acceptance:
  implementation:
    - synthetic-enabled-for-all-critical-regions
    - alert-route-reviewed
  operational:
    - signal-to-page-test-passes
    - primary-and-backup-ack-tested
  effectiveness:
    - detection-within-service-policy
    - no-critical-cohort-left-uncovered
    - false-negative-scenario-passes

review:
  initial_test: after-deployment
  operational_window: 30d
  periodic_retest: quarterly
  event_triggers:
    - alert-routing-change
    - service-topology-change
    - oncall-rotation-change

decision:
  allowed_values:
    - effective
    - partially-effective
    - ineffective
    - pending
  require_residual_risk_owner: true
  require_retest_evidence: true
~~~

## 41. Mẫu evidence register

~~~markdown
# Effectiveness evidence register — <action-id>

| Evidence ID | Claim tested | Source | Version/environment | Timestamp | Expected | Actual | Reviewer |
| --- | --- | --- | --- | --- | --- | --- | --- |
| EV-01 | | | | | | | |

## Baseline
- Metric definition:
- Scope/population:
- Observation window:
- Data completeness:
- Known confounders:

## Verification
- Implementation check:
- Operational test:
- Effectiveness test:
- Negative/failure-path test:
- Side-effect check:

## Conclusion
- Result: EFFECTIVE / PARTIAL / INEFFECTIVE / PENDING
- Confidence and limitations:
- Residual risk:
- Decision: CLOSE / REOPEN / REPLACE / CONTINUE
- Owner and next review:
~~~

## 42. Mẫu action register có effectiveness state

| ID | Action | Implementation | Operational | Effectiveness | Owner | Next review |
| --- | --- | --- | --- | --- | --- | --- |
| ACT-01 | Regional synthetic alert | Implemented | Verified | Pending window | SRE | Ngày X |
| ACT-02 | Restore runbook | Implemented | Partial | Not verified | Data | Ngày Y |
| ACT-03 | Runner isolation | Implemented | Verified | Effective in drill | Platform/Security | Quarterly |
| ACT-04 | IC handover training | Completed | Observed | Partial | Incident lead | Retest |
| ACT-05 | Capacity headroom | Deployed | Load test pass | Pending peak traffic | Service owner | Peak window |

Không gộp ba cột thành một checkbox Done. Status cần phản ánh bằng chứng và phạm vi.

## 43. Ma trận diễn tập xác minh hiệu quả action

Thực hiện bằng tabletop, staging, sandbox, controlled fault injection hoặc production observation có governance phù hợp. Không cố tình gây outage, mất dữ liệu hoặc mở security exposure ngoài phạm vi được phê duyệt. Mỗi scenario cần objective, scope, stop condition, observer, evidence và rollback/cleanup.

| ID | Kịch bản | Điều kiện đạt |
| --- | --- | --- |
| **EV01** | Alert mới được triển khai nhưng chưa test routing | Signal tới đúng primary và payload có context |
| **EV02** | Primary không ACK alert | Backup escalation hoạt động theo policy |
| **EV03** | Dashboard stale sau khi thêm alert | Freshness được phát hiện và nguồn độc lập được dùng |
| **EV04** | Alert noise giảm nhưng cohort critical bị che | Negative test phát hiện blind spot |
| **EV05** | Runbook cập nhật nhưng on-call không tìm thấy | Responder tìm và thực hiện đúng bước an toàn |
| **EV06** | Runbook có lệnh cũ sau platform change | Precondition/version check ngăn thao tác sai |
| **EV07** | Restore job thành công nhưng backup không decrypt được | Restore test phát hiện key dependency |
| **EV08** | Restore thành công nhưng business invariant sai | Validation gate chặn tuyên bố recovered |
| **EV09** | DR failover có replica lag | RPO/fencing gate được xác minh trước promotion |
| **EV10** | Failover thành công nhưng failback chưa được thử | Residual risk được ghi và failback drill được lên lịch |
| **EV11** | Automation chạy với environment thiếu | Script fail closed và không thay đổi target |
| **EV12** | Automation chạy sai region trong test | Target confirmation và blast-radius guardrail chặn |
| **EV13** | Retry tạo operation trùng | Idempotency/concurrency control ngăn duplicate |
| **EV14** | Credential rotation làm consumer mất quyền | Dependency inventory và staged rotation phát hiện |
| **EV15** | Least-privilege role được triển khai | Negative test xác nhận quyền ngoài scope bị từ chối |
| **EV16** | Access review hoàn tất nhưng credential cũ còn hoạt động | Revocation test phát hiện residual access |
| **EV17** | Feature flag giảm impact nhưng queue backlog tăng | Side-effect monitor và stop threshold hoạt động |
| **EV18** | Rate limit bảo vệ database nhưng critical journey bị chặn | Business SLI và degraded-mode acceptance được kiểm tra |
| **EV19** | Capacity action pass load test nhỏ nhưng fail peak | Soak/peak test phù hợp phát hiện thiếu headroom |
| **EV20** | Autoscaling hoạt động nhưng quota provider cạn | Quota/scale ceiling alert và fallback được xác minh |
| **EV21** | Redundancy mới dùng chung DNS | Fault test phát hiện shared dependency |
| **EV22** | Multi-region deployment nhưng data ownership không rõ | Writer/fencing gate ngăn split-brain |
| **EV23** | Certificate inventory mới bỏ sót endpoint | Coverage audit và endpoint sampling phát hiện gap |
| **EV24** | Certificate alert hoạt động nhưng renewal thất bại | Rotation drill xác minh end-to-end |
| **EV25** | Paging backup được cấu hình nhưng contact đã rời team | Ownership/rotation audit phát hiện stale contact |
| **EV26** | Handover template hoàn thành nhưng receiver không hiểu risk | Read-back/ACK test phát hiện gap |
| **EV27** | IC training attendance đủ nhưng role assignment yếu | Observed tabletop chấm rubric |
| **EV28** | Emergency change form được publish nhưng không dùng được khi SSO lỗi | Fallback access/approval drill |
| **EV29** | Change approval gate tồn tại nhưng có thể bypass | Negative test và audit phát hiện bypass |
| **EV30** | Postmortem action đóng khi mới merge code | Effectiveness state giữ pending tới khi test |
| **EV31** | Không có incident tái diễn trong thời gian ngắn | Dùng controlled test và ghi giới hạn exposure |
| **EV32** | MTTR giảm nhưng incident severity cũng giảm | Cohort/severity normalization tránh kết luận sai |
| **EV33** | Metric thay đổi định nghĩa sau action | Versioned metric và baseline reconciliation |
| **EV34** | Sample quá nhỏ để kết luận | Result ghi inconclusive/pending, không gắn effective |
| **EV35** | Action giảm một risk nhưng tạo security/data risk mới | Risk transfer review và owner assignment |
| **EV36** | Control hoạt động ban đầu nhưng mất sau release | Change-triggered retest phát hiện regression |
| **EV37** | Owner action rời team | Handover có ACK và review không bị bỏ |
| **EV38** | Reviewer chính là người triển khai action critical | Independent verification được yêu cầu |
| **EV39** | Action chỉ đạt một region/cohort | Coverage report chỉ rõ partial effectiveness |
| **EV40** | Incident cùng failure mode tái diễn | Action reopen, giả thuyết và control được đánh giá lại |
| **EV41** | Provider thay API làm automation fail | Dependency change test và fallback được kiểm chứng |
| **EV42** | Backup retention tăng nhưng restore point cũ bị xóa | Retention/immutability audit phát hiện |
| **EV43** | Alert test pass nhưng runbook link sai | End-to-end usability test phát hiện |
| **EV44** | Residual risk không có owner sau khi action hoàn tất | Closure gate chặn đóng action |
| **EV45** | Review định kỳ sau 90 ngày | Evidence xác nhận control còn hoạt động và risk state được cập nhật |

### 43.1. Bằng chứng cần lưu

- Action ID, incident/postmortem ID và risk statement.
- Baseline, metric definition, scope và review window.
- Implementation version/config/deployment.
- Test plan, input, environment và expected result.
- Operational test, negative test và side-effect test.
- Production observation và data limitations.
- Reviewer, conclusion, confidence và residual risk.
- Decision close/reopen/replace/continue.
- Owner, due date, retest trigger và evidence.

## 44. Bài thực hành tổng hợp

### 44.1. Tình huống

Sau incident regional API, tổ chức hoàn thành bốn action:

1. Thêm alert theo cohort và region.
2. Cập nhật runbook failover.
3. Tách workload identity khỏi credential dùng chung.
4. Diễn tập lại handover giữa primary và backup IC.

Ticket của cả bốn action đều được đánh dấu Done. Dữ liệu giả định:

- Alert config đã deploy, nhưng chỉ test bằng cách gửi notification giả.
- Runbook đã cập nhật, nhưng chưa có người trực ngoài nhóm tác giả thử.
- Workload identity hoạt động trong staging; production còn một legacy consumer.
- Handover training có 100% attendance; chưa có observed drill.
- Trong 30 ngày chưa có incident tương tự.
- Production traffic trong giai đoạn review thấp hơn baseline 35%.
- Một provider change đã xảy ra giữa review window.
- Không có evidence về false-negative coverage.

### 44.2. Câu hỏi

1. Có thể đánh dấu cả bốn action Effective không?
2. Action nào đạt implementation verification?
3. Action nào thiếu operational verification?
4. Vì sao 30 ngày không có incident chưa chứng minh risk giảm?
5. Traffic thấp hơn 35% ảnh hưởng kết luận thế nào?
6. Cần test alert end-to-end ra sao?
7. Ai nên thử runbook?
8. Legacy consumer ảnh hưởng kết luận workload identity thế nào?
9. Attendance có chứng minh handover competence không?
10. Provider change có cần retest?
11. Viết trạng thái chính xác cho từng action.
12. Chọn ít nhất năm scenario EV để retest.

### 44.3. Gợi ý trả lời

**1.** Không. “Done” mới thể hiện task completion; mỗi action có mức evidence khác nhau.

**2.** Cả bốn có dấu hiệu implementation complete, nhưng cần kiểm tra rollout scope và version. Alert config đã deploy; runbook đã publish; identity đã có ở staging/partial production; training đã diễn ra.

**3.** Alert chưa test routing/ACK; runbook chưa được người ngoài tác giả sử dụng; identity còn legacy consumer; handover chưa có observed drill.

**4.** Failure hiếm có thể chưa có exposure; không có incident không chứng minh control được kích hoạt hoặc ngăn failure.

**5.** Mẫu production không tương đương baseline; ghi confounder và không kết luận recurrence giảm.

**6.** Trigger synthetic theo region/cohort, kiểm tra payload, routing, primary ACK, backup escalation, runbook link và false-negative path.

**7.** On-call responder thuộc nhóm sử dụng runbook nhưng không phải tác giả; observer ghi thời gian, điểm dừng và lỗi hiểu.

**8.** Identity migration chưa hoàn tất coverage; action chỉ partial và residual risk của credential dùng chung còn tồn tại.

**9.** Không. Cần observed handover với read-back, decision pending, risk, owner và ACK.

**10.** Có. Xác định API/dependency thay đổi có ảnh hưởng alert, identity, runbook hoặc automation; retest phần liên quan.

**11.** Alert: Implemented, operational verification pending. Runbook: Implemented, usability verification pending. Identity: Partially implemented, effectiveness pending. Handover: Training completed, competence verification pending.

**12.** Ví dụ EV01, EV02, EV05, EV15, EV26, EV31, EV34, EV41.

### 44.4. Tiêu chí đạt

Người học đạt khi:

- Phân biệt task completion với effectiveness.
- Xác định baseline và confounder.
- Không dùng absence of incident làm bằng chứng duy nhất.
- Chọn test phù hợp cho alert, runbook, identity và handover.
- Ghi partial/pending/inconclusive đúng mức.
- Xác định residual risk, owner và retest.
- Không đóng action khi thiếu evidence critical.

## 45. Checklist xác minh effectiveness trước khi đóng action

### Risk hypothesis và baseline

- [ ] Failure mode và contributing condition được mô tả rõ.
- [ ] Cơ chế action dự kiến làm giảm risk được giải thích.
- [ ] Baseline, scope, metric và observation window được ghi.
- [ ] Facts, assumptions và giới hạn dữ liệu được nêu.
- [ ] Acceptance criteria được xác định trước khi đánh giá.

### Implementation và operation

- [ ] Thay đổi đã triển khai đúng version và scope.
- [ ] Config/code/documentation có reviewer theo policy.
- [ ] Control được kích hoạt trong test phù hợp.
- [ ] Alert/paging/runbook/automation có thể sử dụng end-to-end.
- [ ] Negative/failure-path test được thực hiện khi cần.
- [ ] Operator và service owner xác nhận usability.

### Effectiveness và residual risk

- [ ] Leading indicators đạt.
- [ ] Lagging indicators được xem xét trong đúng context.
- [ ] Coverage theo region/cohort/service được kiểm tra.
- [ ] Side effect và risk transfer được đánh giá.
- [ ] Sample size, seasonality và confounder được ghi.
- [ ] Không có incident tái diễn không bị dùng làm bằng chứng duy nhất.
- [ ] Residual risk có owner và acceptance nếu cần.

### Closure và retest

- [ ] Reviewer xác nhận evidence độc lập khi policy yêu cầu.
- [ ] Trạng thái Effective/Partial/Ineffective/Pending phản ánh đúng bằng chứng.
- [ ] Action không đạt được mở lại hoặc thay thế có liên kết.
- [ ] Runbook, alert, ownership và governance được cập nhật.
- [ ] Retest cadence và event trigger được xác định.
- [ ] Handover owner có ACK.
- [ ] Evidence package liên kết tới incident, postmortem và risk register.
- [ ] Quyết định đóng action không bị nhầm với việc residual risk đã biến mất.

## Tổng kết

Xác minh hành động đã hoàn thành thực sự làm giảm rủi ro cần đi xa hơn trạng thái Done. Tổ chức phải kiểm tra thay đổi đã triển khai đúng, control có hoạt động trong điều kiện dự kiến và cơ chế đó có tạo ra cải thiện về prevention, detection, containment, mitigation hoặc recovery hay không. Baseline, risk hypothesis, acceptance criteria, leading/lagging indicators, review window, cohort coverage và side-effect checks cần được xác định trước khi kết luận.

Chuỗi kiểm chứng hiệu quả là **risk hypothesis → baseline → implementation verification → operational verification → effectiveness evidence → residual risk review → close/reopen/replace → retest**. Khi dữ liệu chưa đủ, kết luận phải là pending hoặc inconclusive. Khi action chỉ cải thiện một phần, ghi rõ scope và residual risk. Khi action thất bại, mở lại và sửa giả thuyết hoặc biện pháp. Mục tiêu không phải làm cho bảng action có nhiều trạng thái Done, mà là chứng minh năng lực phòng ngừa và ứng phó của dịch vụ đã tốt hơn trong những điều kiện có thể kiểm chứng.

