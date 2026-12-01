# Ngăn sự cố thứ cấp do thao tác vội vàng hoặc thay đổi thiếu phối hợp

02:46 UTC. Một major incident đang làm tỷ lệ lỗi checkout tăng. Nhóm kỹ thuật xác định một node database có dấu hiệu quá tải. Trong lúc Incident Commander (IC) đang yêu cầu đánh giá tác động, hai kỹ sư ở hai workstream khác nhau cùng cố “giải phóng tài nguyên”: một người giảm số replica của consumer để hạn chế ghi dữ liệu; người kia tăng worker concurrency để xử lý backlog. Một thay đổi được áp dụng mà không thông báo cho nhóm còn lại. Queue bắt đầu phát lại message, database tăng tải, một số giao dịch bị xử lý hai lần. Sự cố ban đầu chưa được khống chế thì một sự cố thứ cấp về tính toàn vẹn giao dịch xuất hiện.

Áp lực trong major incident khiến mọi người muốn hành động thật nhanh. Nhưng một thay đổi có vẻ hợp lý khi nhìn riêng lẻ có thể làm hệ thống mất ổn định khi kết hợp với thay đổi khác. Rollback có thể gây mất dữ liệu nếu schema đã thay đổi. Failover có thể chuyển tải sang một vùng không đủ capacity. Xóa queue để giảm backlog có thể loại bỏ message hợp lệ. Tăng concurrency có thể làm database quá tải hơn. Một thao tác thiếu phối hợp có thể biến lỗi có phạm vi hẹp thành outage diện rộng hoặc tạo rủi ro dữ liệu, bảo mật và tài chính.

**Ngăn sự cố thứ cấp là một phần của Incident Management.** Mục tiêu không phải dừng mọi hành động trong lúc khẩn cấp. Mục tiêu là bảo đảm mỗi thay đổi có mục đích rõ, người có thẩm quyền chấp thuận, phạm vi được kiểm soát, người thực hiện và người kiểm tra phù hợp, điều kiện dừng, kế hoạch khôi phục và bằng chứng xác nhận. Khi rủi ro vượt quá lợi ích hoặc không thể quan sát kết quả, nhóm phải biết dừng và đánh giá lại.

Bài học thuộc chương **Sự cố nghiêm trọng** của mô-đun **DEVOPS_INCIDENT_MANAGEMENT**. Mô-đun xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục; đồng thời rèn luyện truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài này tập trung vào việc kiểm soát thay đổi trong điều kiện áp lực cao để hành động khắc phục không tạo thêm sự cố.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện sự cố thứ cấp và phân biệt nó với tác động vốn có của sự cố ban đầu.
2. Nhận ra các yếu tố làm tăng nguy cơ thao tác vội vàng: fatigue, thiếu context, quyền hạn mơ hồ, thay đổi song song và áp lực khôi phục.
3. Thiết lập change control phù hợp với major incident, gồm freeze, ngoại lệ khẩn cấp và authority.
4. Đánh giá mục tiêu, blast radius, dependency, reversibility, data/security risk và khả năng quan sát trước khi thay đổi.
5. Phân công IC, change approver, implementer, reviewer và verifier rõ ràng.
6. Dùng two-person check/read-back cho thao tác có tác động lớn hoặc khó đảo ngược.
7. Chia nhỏ thay đổi, giới hạn phạm vi và quan sát kết quả trước khi mở rộng.
8. Định nghĩa stop conditions, rollback/forward-fix options và escalation path.
9. Phối hợp các workstream để tránh thay đổi xung đột trên cùng component hoặc dependency.
10. Xác nhận cả service recovery và data integrity trước khi tuyên bố khôi phục.
11. Ghi lại quyết định, thay đổi, bằng chứng và người phê duyệt trong incident timeline.
12. Rút kinh nghiệm không đổ lỗi và biến phát hiện thành guardrail, runbook và bài diễn tập.

## 2. Sự cố thứ cấp là gì?

### 2.1. Định nghĩa vận hành

Sự cố thứ cấp (secondary incident) là một sự kiện gây tác động mới hoặc làm tăng đáng kể tác động của incident đang xử lý, thường có liên quan đến hành động ứng phó, thay đổi trong lúc incident, tương tác giữa các workstream hoặc một dependency bị ảnh hưởng ngoài dự kiến.

Ví dụ:
- Thay đổi concurrency làm database quá tải và kéo thêm dịch vụ khác xuống.
- Rollback ứng dụng sau khi schema đã thay đổi khiến truy vấn lỗi hoặc ghi dữ liệu không tương thích.
- Chuyển traffic sang region dự phòng làm region đó quá tải.
- Purge queue để giảm backlog làm mất message cần xử lý.
- Thực hiện failover nhiều lần gây split-brain hoặc duplicate processing.
- Tắt security control để khôi phục nhanh, mở ra đường truy cập trái phép.
- Chạy migration/repair script đồng thời trên nhiều node gây lock hoặc corruption.
- Cập nhật DNS/firewall/route không có coordination làm gián đoạn cả luồng quản trị.

### 2.2. Phân biệt tác động ban đầu và sự cố thứ cấp

| Tình huống | Phân loại cần xem xét | Câu hỏi xác minh |
| --- | --- | --- |
| Checkout lỗi do provider mất kết nối | Tác động của incident ban đầu | Lỗi có xuất hiện trước mọi thay đổi ứng phó không? |
| Checkout lan sang vùng khác sau traffic shift | Có thể là tác động mở rộng hoặc sự cố thứ cấp | Traffic shift có tạo tải vượt capacity không? |
| Database tăng tải sau khi tăng consumer concurrency | Dấu hiệu sự cố thứ cấp | Mốc tăng tải có tương quan với change event? |
| Giao dịch pending chưa được reconciliation | Có thể là tác động tồn đọng của incident ban đầu | Có evidence cho thấy action mới làm thay đổi transaction state không? |
| Duplicate transaction xuất hiện sau replay | Có thể là sự cố thứ cấp | Replay có idempotency key và deduplication guard không? |
| Lỗi auth sau khi rotate credential khẩn cấp | Có thể là tác động từ thay đổi ứng phó | Các consumer đã nhận secret/version mới chưa? |

Không kết luận quan hệ nhân quả chỉ từ việc hai sự kiện xảy ra gần nhau. Ghi timestamp, evidence, change ID, phạm vi và giả thuyết; IC điều phối đánh giá lại impact và mở workstream phù hợp. Nếu xuất hiện rủi ro an toàn, dữ liệu hoặc bảo mật tức thời, áp dụng biện pháp containment đã được ủy quyền trong khi điều tra nguyên nhân.

### 2.3. Dấu hiệu phải đánh giá lại ngay

- Một metric hoặc symptom mới xuất hiện ngay sau change.
- Blast radius tăng sang service, region, tenant hoặc data class khác.
- Error rate, latency, saturation hoặc queue age xấu đi vượt ngưỡng.
- Có duplicate, missing, out-of-order hoặc inconsistent data.
- Health check xanh nhưng user journey hoặc business outcome xấu đi.
- Một workstream không thể giải thích thay đổi nào vừa được áp dụng.
- Một thay đổi không có owner, approval hoặc record.
- Rollback/mitigation không đạt acceptance criteria.
- Kênh quan sát bị mất hoặc số liệu không còn đáng tin.
- Người thực hiện không chắc thao tác đã chạy một lần hay nhiều lần.

## 3. Vì sao thao tác vội vàng tạo thêm rủi ro?

### 3.1. Áp lực thời gian và thiên kiến hành động

Khi outage kéo dài, nhóm có xu hướng chọn hành động nhìn thấy ngay, ngay cả khi chưa hiểu dependency. “Làm gì đó” có thể tạo cảm giác tiến triển nhưng không nhất thiết giảm impact. Một thay đổi không có giả thuyết và tiêu chí đánh giá khiến nhóm không biết kết quả là tốt, xấu hay chỉ là biến động tự nhiên.

### 3.2. Mất context và phân mảnh chỉ huy

- Người vào ca muộn không biết change đang chạy.
- Nhiều bridge/channel cùng tồn tại, mỗi nhóm nhận một trạng thái.
- IC không biết một thao tác có thể ảnh hưởng workstream khác.
- Một engineer nhận yêu cầu miệng nhưng không biết ai có authority.
- Scribe không có change event nên timeline không phản ánh đúng hệ thống.

### 3.3. Thay đổi song song và dependency ẩn

Hai thay đổi riêng lẻ có thể an toàn nhưng kết hợp lại gây lỗi. Ví dụ tăng worker concurrency trong khi database failover đang diễn ra; rollback app trong lúc migration chưa hoàn tất; rotate credential khi consumer chưa reload secret; đổi route trong lúc provider đang chuyển traffic.

### 3.4. Fatigue và tải nhận thức

Thiếu ngủ, ca trực dài, nhiều alert và áp lực từ stakeholder làm giảm khả năng phát hiện sai sót. Người trực có thể đọc nhầm environment, bỏ qua flag, chạy lặp thao tác hoặc quên bước kiểm tra. Tổ chức cần xem fatigue là rủi ro hệ thống: dùng buddy check, giới hạn thời gian làm việc, handoff và backup staffing theo policy.

### 3.5. Quyền hạn và ranh giới không rõ

Một người có quyền truy cập kỹ thuật không đồng nghĩa có quyền chấp thuận mọi thay đổi. Quyền thực thi production, quyền phê duyệt change, quyền chấp nhận business risk và quyền containment security là các phạm vi khác nhau. Nếu không phân biệt, quyết định có thể được đưa ra bởi người không có authority hoặc bị trì hoãn vì ai cũng nghĩ người khác sẽ chốt.

## 4. Nguyên tắc kiểm soát thay đổi trong major incident

1. **Stabilize before optimize:** ưu tiên giảm tác động và giữ hệ thống trong trạng thái có thể quan sát; tránh tối ưu rộng khi chưa hiểu nguyên nhân.
2. **One command, explicit authority:** IC điều phối, domain owner chốt trong delegation, implementer thực hiện và verifier xác nhận.
3. **One change, one owner:** mỗi change có một owner chịu trách nhiệm end-to-end và một record có thể truy nguyên.
4. **Smallest effective change:** chọn phạm vi nhỏ nhất có thể giảm impact; tránh thay nhiều biến cùng lúc.
5. **Reversible where possible:** ưu tiên thay đổi có đường quay lại đã hiểu; với thay đổi không thể đảo ngược, tăng mức review và kiểm soát.
6. **Read before write:** thu thập trạng thái hiện tại, dependency và evidence trước thao tác.
7. **Observe before expand:** kiểm tra kết quả trên phạm vi nhỏ trước khi mở rộng.
8. **Stop on unexpected behavior:** nếu kết quả lệch giả thuyết hoặc mất observability, dừng mở rộng và báo IC.
9. **Protect data and security:** không hy sinh integrity, confidentiality hoặc access control để có một chỉ báo health xanh.
10. **Record as you act:** ghi approval, command/change reference, timestamp, owner, result và next step.
11. **Coordinate shared dependencies:** thay đổi trên component dùng chung phải được các workstream liên quan biết và thống nhất thứ tự.
12. **Recovery needs evidence:** không coi thao tác đã chạy là bằng chứng dịch vụ đã phục hồi.

## 5. Incident Command và quyền phê duyệt thay đổi

### 5.1. Vai trò phải tách bạch

| Vai trò | Trách nhiệm | Không mặc nhiên có quyền |
| --- | --- | --- |
| Incident Commander | Ưu tiên mục tiêu, điều phối workstream, xử lý conflict, escalation và cadence | Phê duyệt mọi thay đổi kỹ thuật hoặc business risk |
| Change/Domain Approver | Chấp thuận thay đổi theo service, platform, data, security hoặc business authority | Thực hiện thay đổi nếu không được giao |
| Implementer | Thực hiện đúng change plan và báo trạng thái | Tự mở rộng scope hoặc thay đổi phương án |
| Peer Reviewer / Second Checker | Đọc lại target, plan, risk, stop/rollback và xác nhận trước thao tác | Phê duyệt thay cho authority nếu policy không cho phép |
| Verifier | Kiểm tra acceptance criteria và evidence sau thay đổi | Tự tuyên bố business recovery ngoài phạm vi |
| Scribe / Change Coordinator | Ghi decision, change ID, timestamps, status và handoff | Chọn phương án thay mặt approver |
| Security/Privacy/Business Owner | Quyết định chuyên môn trong phạm vi policy/delegation | Bỏ qua authority khác khi quyết định có giao thoa |

Một người có thể giữ nhiều vai trò trong incident nhỏ, nhưng phải nói rõ đang hành động với authority nào. Với thao tác có tác động cao, nên có người kiểm tra độc lập nếu nguồn lực cho phép và policy yêu cầu.

### 5.2. Emergency change không có nghĩa là bỏ kiểm soát

Trong major incident, quy trình phê duyệt có thể rút gọn theo emergency change policy. Những kiểm soát cốt lõi vẫn cần:
- Người có thẩm quyền chấp thuận hoặc emergency delegate được chỉ định.
- Mục tiêu, scope và risk được nêu rõ.
- Implementer và verifier được chỉ định.
- Có stop condition và kế hoạch khôi phục phù hợp.
- Các stakeholder bị ảnh hưởng được thông báo.
- Change được ghi lại ngay cả khi ticket chính chưa truy cập được.
- Sau incident, hồ sơ được bổ sung và review theo policy.

Nếu policy cho phép IC chấp thuận một loại emergency action cụ thể, ghi rõ phạm vi ủy quyền đó. Không suy ra quyền từ chức danh hoặc áp lực tình huống.

### 5.3. RACI minh họa

| Hoạt động | IC | Domain Approver | Implementer | Second Checker | Scribe |
| --- | --- | --- | --- | --- | --- |
| Đặt incident objective và ưu tiên | A/R | C | I | I | R ghi nhận |
| Đề xuất change | C | A về quyết định | R/C | C | I |
| Đánh giá risk và blast radius | C | A | R | R kiểm tra | I |
| Chấp thuận change | I/C | A/R | I | C | R ghi nhận |
| Thực hiện change | I/C | A theo authority | R | C/observe | I |
| Dừng hoặc rollback theo trigger | A điều phối | A theo change authority | R thực hiện | C | R ghi nhận |
| Xác nhận outcome | A về incident state | A theo domain | R cung cấp evidence | R/C verifier | R ghi nhận |

RACI chỉ là ví dụ để thiết kế. Policy của tổ chức và delegation thực tế quyết định ai là A/R cho từng loại change.

## 6. Freeze, giới hạn và ngoại lệ khẩn cấp

### 6.1. Change freeze có mục đích gì?

Khi incident được khai báo, IC có thể kích hoạt freeze theo policy để giảm biến động:
- Tạm dừng release, deployment, migration, configuration change và maintenance không liên quan.
- Hạn chế thay đổi trên component/dependency đang điều tra.
- Yêu cầu đăng ký mọi emergency change vào change log.
- Xác định ai có quyền cho phép ngoại lệ và cách thông báo.
- Thiết lập thời điểm review freeze và điều kiện giải phóng.

Freeze giúp nhóm biết trạng thái hệ thống ít thay đổi hơn, dễ liên kết symptom với change và giảm xung đột. Freeze không phải lý do để trì hoãn biện pháp containment cần thiết hoặc hành động bảo vệ an toàn, dữ liệu, bảo mật trong phạm vi authority.

### 6.2. Phân loại yêu cầu thay đổi

| Loại | Ví dụ | Cách xử lý trong incident |
| --- | --- | --- |
| Không liên quan, không khẩn | Release feature khác, refactor, maintenance thường kỳ | Hold theo freeze |
| Điều tra chỉ đọc | Thu thập metrics/logs, kiểm tra config, query read-only được duyệt | Cho phép theo access/data policy, ghi evidence |
| Mitigation cần thiết | Giảm traffic, disable feature, scale trong guardrail | Emergency change review và approval theo authority |
| Data-affecting/destructive | Purge queue, replay, repair, migration, delete/overwrite | Tăng mức kiểm soát, domain/data owner approval, backup/recovery plan |
| Security containment | Revoke credential, isolate endpoint, block malicious path | Theo Security Incident authority và emergency procedure |
| Recovery/rollback | Revert release, failover, restore | Kiểm tra compatibility, state/data implications và recovery gates |
| Thay đổi có thể tạo thêm blast radius | Global config, broad firewall, region-wide routing | Phân tích phạm vi, staged execution và explicit approval |

### 6.3. Điều kiện cho phép ngoại lệ

Trước khi cho phép một change trong freeze, trả lời:
1. Change có trực tiếp hỗ trợ objective của incident không?
2. Điều gì xảy ra nếu không thực hiện trong khoảng thời gian này?
3. Có phương án ít rủi ro hoặc read-only nào trước không?
4. Authority nào chấp thuận?
5. Component, region, tenant, cohort và thời gian tác động?
6. Có change khác đang chạy trên dependency này không?
7. Stop condition, rollback/forward-fix và verifier là ai?
8. Các workstream liên quan đã ACK chưa?

Nếu chưa biết scope hoặc không thể quan sát outcome, có thể cần thu thập thêm evidence trước khi thay đổi, trừ trường hợp cần hành động bảo vệ khẩn cấp theo authority.

## 7. Đánh giá rủi ro trước khi thay đổi

### 7.1. Change brief bắt buộc

Một change brief ngắn cần có:
- Incident ID và Change ID.
- Objective liên kết với incident objective.
- Verified facts và hypothesis liên quan.
- Target/environment/component.
- Scope: service, region, tenant, cohort, traffic percentage hoặc data range.
- Proposed action và expected behavior.
- Dependencies và workstream đang tác động.
- Customer/business/security/data impact.
- Reversibility, rollback/forward-fix và recovery point.
- Pre-check, post-check, stop conditions.
- Approver, implementer, checker, verifier.
- Start window, expected duration, next checkpoint.
- Communication audience và source of truth.

### 7.2. Risk dimensions

| Chiều rủi ro | Câu hỏi kiểm tra |
| --- | --- |
| Customer impact | Có thể làm tăng lỗi, latency, mất khả năng truy cập hoặc giao dịch sai không? |
| Blast radius | Một node, cohort, tenant, region hay toàn hệ thống? |
| Dependency | Component downstream/upstream nào bị ảnh hưởng? |
| Data integrity | Có thể mất, nhân đôi, reorder, overwrite hoặc làm sai trạng thái dữ liệu? |
| Security/privacy | Có mở quyền, tắt kiểm soát, lộ secret/PII hoặc thay đổi audit trail? |
| Capacity | Target có đủ CPU, memory, connection, storage, quota và network? |
| Compatibility | Version/schema/protocol/client có tương thích? |
| Concurrency | Có thay đổi khác đang tác động cùng resource? |
| Reversibility | Rollback có an toàn với state hiện tại không? |
| Observability | Có metric/log/trace và synthetic check để nhận biết kết quả? |
| Execution risk | Target, command, parameter, account và environment có được kiểm tra hai lần? |
| Human factors | Người thực hiện có đủ context, nghỉ ngơi và buddy check? |

### 7.3. Risk statement rõ ràng

Tránh ghi “rủi ro thấp” mà không có lý do. Một risk statement nên có dạng:

> Nếu thực hiện [change] trên [scope], có thể xảy ra [failure mode] do [dependency/assumption], gây [impact]. Ta sẽ phát hiện bằng [signal/evidence], dừng khi [threshold/condition], và khôi phục bằng [plan/owner] nếu [trigger].

Ví dụ:
> Nếu tăng concurrency của consumer trên queue thanh toán, database write load có thể tăng vượt capacity trong lúc replication đang lag, gây transaction timeout hoặc duplicate processing. Theo dõi DB saturation, queue age và duplicate/reconciliation signals; không mở rộng nếu bất kỳ guardrail nào xấu đi; Payments Domain Owner phê duyệt từng bước.

### 7.4. Risk matrix không thay thế judgement

Có thể phân loại risk theo impact và likelihood để ưu tiên review, nhưng không dùng điểm tổng để che một rủi ro nghiêm trọng về data integrity, security hoặc irreversible action. Một xác suất thấp với hậu quả không thể khôi phục vẫn cần kiểm soát chặt.

## 8. Thực hiện thay đổi theo từng bước có kiểm soát

~~~mermaid
flowchart TD
    A["Incident objective và verified facts"] --> B["Đề xuất change + Change ID"]
    B --> C["Đánh giá scope, dependencies và risk"]
    C --> D{"Đúng authority đã approve?"}
    D -- "Chưa" --> E["Hold / escalate / chọn phương án an toàn"]
    E --> B
    D -- "Rồi" --> F["Pre-check + second-person read-back"]
    F --> G["Thực hiện phạm vi nhỏ"]
    G --> H["Quan sát metrics, user path và data"]
    H --> I{"Acceptance criteria đạt và không có guardrail breach?"}
    I -- "Không" --> J["Stop expansion, contain, rollback/forward-fix theo plan"]
    J --> K["Reassess impact và ghi decision"]
    I -- "Có" --> L{"Cần mở rộng?"}
    L -- "Có" --> C
    L -- "Không" --> M["Verifier xác nhận, cập nhật incident record"]
~~~

### 8.1. Trình tự thực hiện

1. **Prepare:** đọc change brief, xác minh target và quyền; xác nhận không có conflicting change.
2. **Pre-check:** chụp baseline cần thiết, health, capacity, data state, current config/version.
3. **Read-back:** implementer đọc lại resource, environment, action, scope và stop condition; second checker đối chiếu.
4. **Announce:** thông báo workstream liên quan, IC và Scribe biết thời điểm bắt đầu.
5. **Execute small:** áp dụng phạm vi nhỏ nhất đã được duyệt.
6. **Observe:** theo dõi signal kỹ thuật, user journey, business outcome và data integrity trong khoảng quan sát phù hợp.
7. **Decide:** giữ, mở rộng, điều chỉnh, dừng hoặc rollback theo tiêu chí.
8. **Record:** ghi actual action, timestamp, result, deviation, owner và evidence.
9. **Verify:** người có trách nhiệm xác nhận acceptance criteria.
10. **Handoff:** cập nhật state cho workstream tiếp theo và các owner liên quan.

### 8.2. Không thay nhiều biến cùng lúc nếu không cần thiết

Nếu đồng thời thay đổi routing, concurrency và timeout, nhóm khó xác định biến nào tạo ra kết quả. Khi có thể, thay đổi từng yếu tố, quan sát và ghi kết quả. Nếu buộc phải kết hợp nhiều thao tác để containment, ghi rõ dependency, thứ tự, lý do và điều kiện dừng cho cả chuỗi.

### 8.3. Phạm vi mở rộng

Mở rộng chỉ khi:
- Scope hiện tại đạt acceptance criteria.
- Không có guardrail breach hoặc symptom mới.
- Capacity và dependency còn đủ headroom.
- Data integrity được kiểm tra ở mức phù hợp.
- IC/domain approver xác nhận bước tiếp theo nếu policy yêu cầu.
- Workstream liên quan đã nhận thông báo.

Không dùng “không có alert” làm tiêu chí duy nhất. Alert có thể trễ, thiếu coverage hoặc không phản ánh user journey.

## 9. Guardrails theo loại thao tác

### 9.1. Deployment và rollback ứng dụng

Trước khi deploy/rollback:
- Xác định version hiện tại và target version.
- Kiểm tra schema/config/protocol compatibility.
- Kiểm tra rollout strategy, replica availability và capacity.
- Xác nhận change có ảnh hưởng state hoặc background jobs không.
- Xác định health check và user-path validation.
- Có stop condition khi error/latency/saturation tăng.
- Không rollback ứng dụng một cách máy móc nếu database migration đã thay đổi schema không tương thích.

### 9.2. Database và data repair

Đây là nhóm thao tác cần kiểm soát đặc biệt:
- Ưu tiên read-only diagnostics trước write/repair.
- Xác định chính xác database, cluster, schema, table, tenant và data range.
- Xác minh backup, snapshot, restore point và khả năng phục hồi thực tế theo policy.
- Kiểm tra lock, replication lag, transaction state và active writer.
- Không chạy repair/replay/delete nhiều lần khi chưa biết tính idempotent.
- Yêu cầu Data/Database Owner phê duyệt thao tác ảnh hưởng dữ liệu.
- Dùng dry-run hoặc sample nếu công cụ hỗ trợ và policy cho phép.
- Có đối soát sau thao tác; service health xanh không chứng minh data đúng.

### 9.3. Queue, event và background processing

- Kiểm tra queue depth, oldest age, consumer lag, retry rate và dead-letter volume.
- Xác minh message semantics, ordering, idempotency và deduplication.
- Không purge message chỉ để giảm dashboard backlog.
- Không replay toàn bộ queue khi chưa đánh giá side effects.
- Tăng concurrency từng bước và theo dõi downstream capacity.
- Xác định cách dừng consumer, pause/resume và đối soát message.
- Ghi range/partition/offset hoặc reference phù hợp để tránh replay trùng.

### 9.4. Traffic shift, failover và routing

- Kiểm tra capacity của target region/cluster.
- Xác minh dependency, DNS/TTL, connection draining, session affinity và data replication.
- Chọn cohort/percentage nhỏ nếu cơ chế hỗ trợ.
- Theo dõi error, latency, saturation, retry amplification và user journey.
- Không failback liên tục khi primary chưa ổn định.
- Ghi rõ điều kiện giữ failover và điều kiện quay lại.
- Có kế hoạch nếu cả primary và secondary đều degraded.

### 9.5. IAM, secrets và security controls

- Xác minh đúng principal, resource, environment và scope.
- Không chia sẻ credential, MFA code, token hoặc secret trong incident channel.
- Không tắt security control diện rộng để xử lý lỗi ứng dụng.
- Rotate/revoke phải có kế hoạch cập nhật dependent workloads và kiểm tra consumer.
- Với containment, Security authority chỉ định phạm vi và cách xác nhận.
- Bảo toàn audit/evidence; không xóa log hoặc thay đổi retention để giảm nhiễu.

### 9.6. Capacity và autoscaling

- Xác minh quota, rate limits, connection pools, storage và dependency headroom.
- Scale một tier có thể chuyển bottleneck sang tier khác.
- Kiểm tra cost/limit và scale-down behavior.
- Không tăng đồng thời request rate, worker count và retry policy mà không quan sát.
- Đặt ceiling và stop condition rõ; theo dõi saturation ở downstream.

## 10. Điều phối thay đổi song song giữa các workstream

### 10.1. Change register chung

Mỗi thay đổi trong incident cần có record chung:

| Change ID | Component/scope | Objective | Owner | Approver | Status | Conflict/dependency |
| --- | --- | --- | --- | --- | --- | --- |
| CH-01 | Checkout app, cohort A | Rollback release | Service Owner | Change Approver | APPROVED | Phụ thuộc schema version |
| CH-02 | Payment queue | Giảm consumer concurrency | Queue Lead | Payments Owner | IN_PROGRESS | Không tăng worker cùng lúc |
| CH-03 | Database cluster | Kiểm tra replication | DB Lead | DB Owner | READ_ONLY | Theo dõi với CH-02 |
| CH-04 | Edge routing | Chuyển traffic 10% | Network Lead | IC/domain authority | PROPOSED | Chờ capacity check |

Ví dụ chỉ minh họa. Thông tin thực tế phải lấy từ change register của incident.

### 10.2. Phân vùng ownership

- Một component có một change coordinator tại một thời điểm.
- Các workstream khác đăng ký yêu cầu thay đổi qua coordinator.
- Thay đổi trên shared dependency cần review tác động liên nhóm.
- Nếu hai action xung đột, IC/technical coordinator sắp xếp thứ tự và domain owners xác nhận.
- Dùng lock/maintenance coordination theo công cụ và policy; không tự tạo khóa thủ công gây thêm outage.
- Khi handoff, incoming owner xác nhận change đang chạy và trạng thái resource.

### 10.3. Dependency map và thứ tự thay đổi

Ví dụ:
- Xác minh schema compatibility trước rollback app.
- Xác nhận database headroom trước tăng consumer concurrency.
- Kiểm tra target region capacity trước traffic shift.
- Xác minh secret consumers trước revoke/rotate credential.
- Xác nhận message idempotency trước replay.

Không áp đặt thứ tự chung cho mọi hệ thống. Dựa trên dependency graph và failure mode thực tế.

### 10.4. Khi hai workstream đưa ra phương án mâu thuẫn

1. Tạm dừng các thay đổi chưa bắt đầu trên shared component.
2. Mỗi lead nêu objective, evidence, expected outcome và risk.
3. Technical coordinator làm rõ dependency và thứ tự.
4. Domain approver chốt trong authority; IC xử lý ưu tiên/impact tổng thể.
5. Scribe ghi quyết định và thông báo cho workstream liên quan.
6. Chỉ resume khi owner và scope rõ.

## 11. Two-person control và read-back

### 11.1. Khi nào cần second checker?

Áp dụng theo policy và risk, đặc biệt khi:
- Thao tác production có blast radius rộng.
- Thay đổi database, data repair, queue purge/replay.
- Failover, traffic shift hoặc network/security control.
- Credential/permission changes.
- Lệnh khó đảo ngược hoặc có thể gây mất dữ liệu.
- Người thực hiện đang fatigue, mới nhận handoff hoặc thiếu context.
- Thay đổi có ảnh hưởng nhiều workstream.

### 11.2. Nội dung read-back

Implementer đọc lại:
- Incident ID và Change ID.
- Environment/account/cluster/region.
- Resource/object/tenant/cohort.
- Exact action và parameter.
- Expected outcome.
- Stop condition.
- Rollback/forward-fix path.
- Approver và timestamp.
- Người quan sát và kênh báo cáo.

Second checker xác nhận từng mục bằng nguồn độc lập phù hợp. Không chỉ trả lời “looks good”. Với thao tác có rủi ro cao, checker nên có khả năng dừng change nếu target hoặc scope không khớp.

### 11.3. Giới hạn của two-person control

Hai người cùng mệt, cùng dựa vào một thông tin sai hoặc cùng hiểu nhầm target vẫn có thể mắc lỗi. Second check cần thực sự độc lập ở điểm quan trọng: kiểm tra target, evidence, authority và expected behavior. Tự động hóa validation và policy guardrail có thể giảm lỗi lặp, nhưng không thay thế trách nhiệm chỉ huy và phê duyệt.

## 12. Stop conditions, rollback và forward-fix

### 12.1. Stop conditions phải định trước

Ví dụ:
- Error rate hoặc latency vượt threshold đã thống nhất.
- Saturation/replication lag/queue age tăng ngoài giới hạn.
- Customer impact mở rộng sang cohort/region khác.
- Duplicate/missing/inconsistent data xuất hiện.
- Security control hoặc audit visibility bị suy giảm.
- Kết quả không phù hợp expected behavior sau thời gian quan sát.
- Không còn đủ observability để xác nhận an toàn.
- Change vượt scope hoặc xuất hiện dependency chưa đánh giá.
- Approver/IC yêu cầu hold hoặc emergency authority bị thu hồi.

Threshold cần theo service SLO, baseline, severity và risk; không dùng con số ví dụ như policy chung.

### 12.2. Rollback không phải lúc nào cũng an toàn

Rollback có thể nguy hiểm khi:
- Database schema đã được migrate theo hướng không tương thích.
- Dữ liệu đã được ghi theo format mới.
- Message đã được phát ra ngoài hệ thống.
- External provider đã nhận giao dịch.
- Credential đã rotate và workload đã chuyển sang version mới.
- Failover đã làm thay đổi replication/write ownership.
- Rollback lặp lại có thể tạo split-brain hoặc duplicate side effects.

Trước change, xác định rollback, forward-fix, containment hoặc restore là phương án nào phù hợp. Nếu không thể đảo ngược, tăng review, chuẩn bị backup/recovery và xác định người chấp thuận residual risk.

### 12.3. Quy trình khi stop trigger xuất hiện

1. Dừng mở rộng và ngăn thêm execution cùng loại.
2. Giữ trạng thái hệ thống an toàn theo runbook; không thực hiện thêm thao tác tùy tiện.
3. Báo IC, approver và workstream liên quan ngay.
4. Ghi actual state, timestamp, metrics và evidence.
5. Đánh giá rollback/forward-fix/containment với domain owner.
6. Thực hiện phương án đã được chấp thuận, có second check khi cần.
7. Kiểm tra side effects và data integrity.
8. Cập nhật impact/severity/objective và stakeholder message.
9. Chỉ tiếp tục change khi có decision mới và điều kiện an toàn.

### 12.4. Decision record mẫu

~~~text
[EMERGENCY CHANGE DECISION]
Incident ID:
Change ID:
Decision ID:
Question:
Verified facts / unknowns:
Objective:
Target and scope:
Options considered:
Chosen option and rationale:
Risk / residual risk:
Approver and authority:
Implementer / second checker / verifier:
Pre-check and baseline:
Stop conditions:
Rollback / forward-fix / containment:
Stakeholders notified:
Decision timestamp UTC:
Next checkpoint:
~~~

## 13. Xác minh sau thay đổi: service health và data integrity

### 13.1. Bốn lớp xác nhận

1. **Change execution:** thao tác đã chạy đúng target và không có lỗi thực thi.
2. **Technical health:** component, dependency, capacity và telemetry đạt tiêu chí.
3. **User/business outcome:** user journey hoặc business transaction hoạt động đúng.
4. **Data/security integrity:** dữ liệu không bị mất/nhân đôi/sai thứ tự; security controls và audit còn phù hợp.

Không gộp bốn lớp thành một trạng thái “green”.

### 13.2. Recovery acceptance criteria

Trước change, định nghĩa:
- Metric và baseline cần so sánh.
- Cohort/region/tenant được kiểm tra.
- Số lượng hoặc mẫu transaction cần đối soát theo policy.
- Khoảng thời gian quan sát.
- Synthetic/user-path checks.
- Error, latency, saturation, retry và queue trend.
- Data consistency, duplicate/missing events.
- Security/access/audit validation khi liên quan.
- Người có quyền xác nhận mỗi lớp.

### 13.3. Delayed signals và false recovery

- Dashboard có thể trễ hoặc dùng aggregate che cohort lỗi.
- Health endpoint có thể xanh dù payment reconciliation sai.
- Queue depth giảm vì message bị drop chứ không phải đã xử lý.
- Retry thành công có thể che duplicate side effect.
- Traffic chuyển đi có thể làm region chính trông khỏe nhưng user journey vẫn lỗi.
- Data consistency có thể chỉ lộ ra sau batch hoặc settlement.

Dùng nhiều evidence độc lập và giữ incident ở trạng thái monitoring/validation cho đến khi recovery criteria được xác nhận. Nếu data integrity còn unknown, nói rõ unknown đó và ai đang chịu trách nhiệm xác minh.

### 13.4. Verification record

~~~text
[CHANGE VERIFICATION]
Incident ID / Change ID:
Verifier:
Verified at UTC:
Execution result:
Technical health evidence:
User/business journey evidence:
Data integrity evidence:
Security/access evidence (if relevant):
Scope and observation window:
Residual risk / unknown:
Acceptance criteria: PASS / FAIL / INCONCLUSIVE
Next action / owner:
IC/domain owner acknowledgement:
~~~

## 14. Truyền thông trong lúc thay đổi

### 14.1. Trước khi thực hiện

Thông báo cho:
- IC và Scribe.
- Domain approver và implementer/checker.
- Workstream dùng chung component/dependency.
- Business/Support/Communications nếu có thể ảnh hưởng hướng dẫn hoặc customer impact.
- Security/Privacy/Legal khi change có trigger tương ứng.

Thông báo nêu Change ID, objective, scope, thời điểm, expected impact, stop condition, người thực hiện và next checkpoint. Không gửi chi tiết nhạy cảm qua kênh không được phép.

### 14.2. Trong khi thực hiện

- Owner thông báo STARTED, milestone, deviation, BLOCKED và COMPLETED.
- Nếu kết quả lệch expected behavior, báo ngay; không đợi tới checkpoint kế tiếp.
- Không gửi nhiều ETA độc lập; Scribe/Communications cập nhật source of truth.
- Nếu change bị dừng, nói rõ scope đã thực hiện và trạng thái còn lại.
- Workstream khác không tự động tiếp tục thay đổi trên dependency khi chưa có xác nhận.

### 14.3. Sau khi thực hiện

Cập nhật:
- Actual change và thời gian.
- Kết quả/metric/evidence.
- Có mở rộng scope hay deviation không.
- Verification state và residual risk.
- Các action tiếp theo và owner.
- Thay đổi có ảnh hưởng stakeholder/customer instruction không.
- Change record và incident timeline đã liên kết chưa.

### 14.4. Mẫu thông báo change

~~~text
[INCIDENT CHANGE NOTICE]
Incident ID / severity:
Change ID:
Objective:
Component / environment / scope:
Approver / authority:
Implementer / checker:
Planned start UTC:
Expected behavior:
Potential impact:
Stop conditions:
Rollback / forward-fix owner:
Related workstreams:
Next checkpoint:
Source of truth:
~~~

## 15. Tình huống thực hành

Các tình huống dưới đây là giả định. Số liệu, tên role và ngưỡng chỉ minh họa, không phải cấu hình hoặc policy thực tế.

### 15.1. Payment queue: tăng concurrency gây duplicate

**Bối cảnh:** Payment confirmation backlog tăng. Nhóm A đề xuất tăng consumer concurrency để giảm queue age. Nhóm B đang điều tra database replication lag. Một kỹ sư tăng concurrency ngoài change register. Queue age giảm nhưng DB saturation và retry tăng; một số transaction có dấu hiệu duplicate.

**Phản ứng mong đợi:**
1. IC yêu cầu dừng mở rộng và ghi nhận change đã thực hiện.
2. Payments/DB owners xác định trạng thái hiện tại, không replay hoặc purge vội.
3. Đối chiếu idempotency/deduplication và transaction records qua phương thức được duyệt.
4. Đánh giá containment có thể đảo ngược và authority cho thay đổi tiếp theo.
5. Kiểm tra business impact và hướng dẫn Support.
6. Ghi change event, evidence, residual risk và mở workstream data integrity.

**Bài học:** giảm backlog không chứng minh giao dịch đã xử lý đúng. Hai workstream phải phối hợp trên shared dependency.

### 15.2. Rollback ứng dụng sau schema migration

**Bối cảnh:** Release mới gây lỗi API. Nhóm ứng dụng muốn rollback ngay. Database migration đã chạy và có thể đã ghi dữ liệu theo schema mới.

**Phản ứng mong đợi:**
1. Kiểm tra migration state và compatibility trước rollback.
2. Xác định rollback app có đọc được schema hiện tại không.
3. Domain approver đánh giá lựa chọn: backward-compatible app patch, forward-fix, traffic isolation hoặc schema recovery theo policy.
4. Chỉ thực hiện sau khi xác định owner, scope, stop condition và verifier.
5. Kiểm tra cả API behavior và data consistency.

**Bài học:** rollback binary không tự động đảo ngược database state.

### 15.3. Traffic failover làm vùng dự phòng quá tải

**Bối cảnh:** Region A degraded. Một nhóm chuyển 100% traffic sang Region B. B có capacity thấp hơn do đang chạy batch workload; latency và error tăng ở cả hai vùng.

**Phản ứng mong đợi:**
1. Dừng thêm traffic shift và đánh giá current distribution.
2. Kiểm tra capacity, dependency, session/data replication và retry amplification.
3. Domain owners cùng IC quyết định traffic shaping hoặc degradation có kiểm soát.
4. Chuyển theo cohort/step có quan sát nếu phương án được duyệt.
5. Đặt guardrail cho cả A và B, có phương án nếu B tiếp tục suy giảm.
6. Truyền thông về impact thực tế và không hứa ETA thiếu evidence.

**Bài học:** failover chuyển tải và rủi ro; nó không xóa tải khỏi hệ thống.

### 15.4. Security containment xung đột với recovery

**Bối cảnh:** Security phát hiện credential có dấu hiệu bị lộ. Nhóm vận hành muốn giữ credential hiện tại để tránh downtime; Security đề xuất revoke ngay. Nhiều workload cùng dùng credential đó.

**Phản ứng mong đợi:**
1. Security Incident Lead đánh giá scope, mức độ khẩn và authority.
2. Liệt kê dependent workloads, credential consumers và alternate access path.
3. Lập kế hoạch rotate/revoke theo trình tự được duyệt, có owner và validation.
4. Không gửi secret qua incident channel; dùng secret management approved.
5. Xác minh workload đã nhận credential mới và credential cũ bị vô hiệu theo yêu cầu.
6. Kiểm tra access logs và service health sau containment.

**Bài học:** availability và security phải được điều phối; không tự tắt một kiểm soát hoặc trì hoãn containment ngoài authority.

### 15.5. Nhiều nhóm cùng chạy lệnh trên một component

**Bối cảnh:** Network team thay route; Platform team đổi service endpoint; SRE rollback deployment. Không nhóm nào biết hai thay đổi còn lại.

**Phản ứng mong đợi:**
1. IC tạm dừng các change chưa bắt đầu trên shared path.
2. Scribe/Change Coordinator dựng timeline các thay đổi đã thực hiện.
3. Leads chia sẻ target, scope, result và dependency.
4. Domain owners thống nhất thứ tự tiếp theo.
5. Chỉ định một coordinator cho component và yêu cầu ACK trước khi tiếp tục.
6. Kiểm tra network path, endpoint và application health theo từng lớp.

**Bài học:** change register và một command source giúp tránh thay đổi chồng lấn.

## 16. Runbook mẫu: kiểm soát thay đổi trong major incident

~~~markdown
# Major incident — controlled emergency change

## A. Incident objective
- Incident ID / severity / UTC:
- Service / customer impact:
- Current objective:
- Verified facts / unknowns:
- IC / Deputy / Scribe:
- Source of truth:

## B. Change request
- Change ID:
- Objective and expected outcome:
- Component / environment / account:
- Region / tenant / cohort / data scope:
- Current state / baseline:
- Dependencies and active workstreams:
- Customer / business / data / security impact:
- Reversibility:
- Alternatives considered:

## C. Authority and people
- Domain approver / authority:
- Implementer:
- Second checker:
- Verifier:
- Change coordinator:
- Required stakeholder ACK:

## D. Risk and guardrails
- Failure modes:
- Capacity / dependency checks:
- Data integrity checks:
- Security/privacy checks:
- Stop conditions:
- Rollback / forward-fix / containment:
- Backup/restore prerequisites:
- Observation window:

## E. Execution
- Pre-check complete:
- Read-back complete:
- Approved at UTC:
- Started at UTC:
- Actual actions and deviations:
- Milestones / observations:
- Stopped / completed at UTC:
- Evidence references:

## F. Verification
- Execution result:
- Technical health:
- User/business outcome:
- Data integrity:
- Security/access:
- Residual risk / unknown:
- PASS / FAIL / INCONCLUSIVE:
- Verifier and timestamp:

## G. Communication and handoff
- Workstreams notified:
- Stakeholder update version:
- Open actions / owners / due times:
- Next checkpoint:
- Incoming owner ACK:
- Change record reconciled:
- Post-incident review owner:
~~~

### 16.1. Checklist trước khi change

- [ ] Change có liên kết với incident objective.
- [ ] Change ID và source of truth đã có.
- [ ] Target, environment, account, scope đã xác minh.
- [ ] Không có conflicting change chưa giải quyết.
- [ ] Dependency và blast radius đã xem xét.
- [ ] Data/security/customer risk đã đánh giá.
- [ ] Authority và emergency approval rõ.
- [ ] Implementer, checker, verifier và owner được chỉ định.
- [ ] Pre-check/baseline và expected behavior được xác định.
- [ ] Stop condition và rollback/forward-fix được thống nhất.
- [ ] Stakeholder cần thiết đã được thông báo.

### 16.2. Checklist trong khi change

- [ ] Read-back target/action/parameter hoàn tất.
- [ ] Thực hiện đúng scope đã duyệt.
- [ ] Không tự mở rộng hoặc chạy lặp.
- [ ] Quan sát signal và user/business outcome.
- [ ] Báo deviation và blocker ngay.
- [ ] Dừng mở rộng khi guardrail breach.
- [ ] Ghi timestamp, actual action và evidence.

### 16.3. Checklist sau change

- [ ] Technical health đạt tiêu chí.
- [ ] User journey/business outcome được kiểm tra.
- [ ] Data integrity được xác minh khi liên quan.
- [ ] Security/access/audit được xác minh khi liên quan.
- [ ] Residual risk và unknown được ghi rõ.
- [ ] Verifier và domain owner ACK.
- [ ] Incident status và stakeholder update được cập nhật.
- [ ] Change register/timeline được đồng bộ.
- [ ] Open action có owner và deadline.

## 17. Đo lường và hậu kiểm không đổ lỗi

### 17.1. Metrics gợi ý

| Metric | Ý nghĩa | Cách dùng |
| --- | --- | --- |
| Uncoordinated change count | Số thay đổi không được ghi/điều phối đúng quy trình | Tìm lỗ hổng tool, authority, channel và training |
| Emergency change approval completeness | Tỷ lệ emergency change có approver, scope và rationale | Đánh giá chất lượng change record |
| Change collision rate | Tỷ lệ thay đổi xung đột cùng component/dependency | Cải thiện register, ownership và sequencing |
| Stop-condition response time | Thời gian từ guardrail breach tới stop/containment | Đánh giá observability và authority |
| Change verification completeness | Tỷ lệ change có technical/business/data checks phù hợp | Cải thiện acceptance criteria |
| Secondary incident rate | Số incident thứ cấp liên quan tới action/change trong response | Phân tích theo failure mode, không xếp hạng cá nhân |
| Rollback/forward-fix outcome | Tỷ lệ recovery action đạt outcome dự kiến | Xem xét reversibility và compatibility |
| Change handoff completeness | Tỷ lệ change đang chạy có incoming owner ACK | Cải thiện shift handoff |
| Evidence capture completeness | Tỷ lệ change có timestamp, owner, approval và result | Cải thiện auditability |

Cần định nghĩa numerator, denominator, incident class và cách xử lý missing data. Không dùng metric để đổ lỗi hoặc khuyến khích giấu change. Mục đích là tìm nơi quy trình, công cụ và guardrail chưa hỗ trợ người trực.

### 17.2. Câu hỏi postmortem

- Change nào được thực hiện trước khi secondary impact xuất hiện?
- Objective và giả thuyết của change có rõ?
- Ai có authority và authority đã được xác minh thế nào?
- Có conflicting change hoặc shared dependency không?
- Người thực hiện có đủ context và thời gian nghỉ?
- Target/scope/read-back có được kiểm tra độc lập?
- Stop condition có tồn tại và có thể quan sát?
- Kết quả bất thường được phát hiện và báo nhanh đến đâu?
- Rollback có thực sự an toàn với data/schema/state?
- Service health và data integrity được kiểm tra riêng không?
- Contact/command/change register có giúp phối hợp?
- Automation hoặc policy guardrail nào có thể ngăn lỗi lặp?
- Action item nào có owner, deadline và acceptance criteria?

### 17.3. Action item có thể kiểm chứng

| Finding | Cải tiến | Owner role | Tiêu chí nghiệm thu |
| --- | --- | --- | --- |
| Nhiều workstream thay cùng component | Thêm shared change register và coordinator | Incident Program Owner | Tabletop phát hiện và giải quyết conflict trước execution |
| Rollback không kiểm tra schema | Bổ sung compatibility pre-check | Service/DB Owners | Drill có migration scenario, rollback gate hoạt động |
| Concurrency tăng gây overload | Thêm capacity guardrail và staged rollout | Platform/DB Owner | Exercise dừng mở rộng khi saturation breach |
| Không có second check cho thao tác nguy hiểm | Định nghĩa risk-based two-person control | Change Management Owner | Audit mẫu change đạt yêu cầu checker |
| Không ghi change ngoài ticket tool | Thêm emergency offline record và reconciliation | Scribe/Tool Owner | Drill offline vẫn có đầy đủ timestamp/approver |
| Data recovery chưa được kiểm tra | Thêm data integrity acceptance criteria | Data Owner | Recovery exercise xác minh duplicate/missing cases |

## 18. Bài tập và diễn tập

### Bài tập 1 — Phân loại sự cố thứ cấp

Sau khi restart một service, latency của dependency tăng gấp đôi. Incident ban đầu đã có latency cao trước restart.

**Câu hỏi:** Đây có chắc là sự cố thứ cấp không?

**Đáp án gợi ý:** Chưa đủ căn cứ. So sánh timeline, baseline, dependency metrics, restart scope và các change khác. Ghi hypothesis, đánh giá impact mới và tránh kết luận nhân quả trước evidence.

### Bài tập 2 — Change freeze

Một release không liên quan đã được lên lịch trong lúc major incident đang xử lý.

**Đáp án gợi ý:** Hold theo freeze policy, ghi lý do và owner. Chỉ cho phép ngoại lệ nếu có liên hệ trực tiếp với incident objective hoặc continuity/security need, được authority chấp thuận và có guardrails.

### Bài tập 3 — Hai thay đổi xung đột

Một nhóm muốn tăng worker concurrency; nhóm khác muốn giảm database write load.

**Đáp án gợi ý:** Tạm dừng thay đổi chưa bắt đầu trên shared dependency. Xác minh current capacity, objective, dependency và sequence. Chọn một change có phạm vi nhỏ, quan sát rồi mới quyết định bước kế tiếp.

### Bài tập 4 — Rollback sau migration

Ứng dụng mới gây lỗi nhưng schema đã migrate.

**Đáp án gợi ý:** Không rollback app ngay theo phản xạ. Xác minh compatibility, state và migration status; domain owner chọn rollback compatible, forward-fix hoặc phương án containment; xác định data verifier.

### Bài tập 5 — Không có observability

Một thay đổi có thể giảm lỗi nhưng telemetry đang bị trễ.

**Đáp án gợi ý:** Không mở rộng khi không thể quan sát kết quả, trừ biện pháp khẩn cấp được ủy quyền để bảo vệ hệ thống. Tìm signal độc lập, kiểm tra user path hoặc giữ phạm vi nhỏ và đặt stop condition.

### Bài tập 6 — Fatigue

Một engineer đã trực nhiều giờ, muốn chạy lệnh production để kết thúc incident.

**Đáp án gợi ý:** Dùng buddy/second checker, xác minh handoff và context, chuyển người thực hiện nếu cần. Xem fatigue là rủi ro vận hành, không phải lỗi đạo đức cá nhân.

### Bài tập 7 — Data integrity chưa rõ

Queue depth giảm sau replay nhưng chưa có reconciliation.

**Đáp án gợi ý:** Chỉ xác nhận queue signal đã thay đổi. Giữ data integrity ở trạng thái UNKNOWN/IN_PROGRESS; giao Data/Business Owner đối soát duplicate/missing và chưa tuyên bố full recovery.

### Bài tập 8 — Stop condition bị vượt

Traffic shift làm target region vượt capacity threshold.

**Đáp án gợi ý:** Dừng mở rộng, báo IC/approver, ghi actual state, đánh giá traffic distribution và chọn phương án đã được duyệt. Không tiếp tục chỉ vì một số request bắt đầu thành công.

### Diễn tập tabletop 35 phút

- **Phút 0–5:** Facilitator phát incident ban đầu và yêu cầu IC xác định objective, freeze và authority.
- **Phút 5–10:** Hai workstream đề xuất thay đổi xung đột trên database/queue.
- **Phút 10–15:** Một change ngoài register được thực hiện; metric bắt đầu xấu đi.
- **Phút 15–20:** Facilitator đưa dấu hiệu duplicate data hoặc security side effect; nhóm phải stop và reassess.
- **Phút 20–25:** Primary approver không phản hồi; nhóm phải dùng delegate/escalation.
- **Phút 25–30:** Mitigation mới đạt technical health nhưng data integrity còn unknown; nhóm phải quyết định trạng thái recovery.
- **Phút 30–35:** Handoff, record reconciliation và debrief.

Observer đánh giá:
- Authority và objective có rõ?
- Change register có một source of truth?
- Conflicting change được phát hiện trước execution?
- Read-back và second check có thực chất?
- Stop condition được kích hoạt đúng?
- Service và data recovery được phân biệt?
- Decision/action/evidence có owner và timestamp?
- Nhóm có giao tiếp không đổ lỗi và xử lý fatigue?

## 19. Ghi nhớ

Trong major incident, mỗi thay đổi là một quyết định có thể làm giảm hoặc tăng blast radius. Hãy liên kết change với incident objective, xác định đúng authority, ghi rõ scope và dependency, dùng người thực hiện và checker phù hợp, triển khai theo bước nhỏ, quan sát outcome và dừng khi guardrail bị vượt. Change freeze giúp giảm biến động nhưng phải có đường ngoại lệ khẩn cấp rõ ràng. Rollback cần kiểm tra compatibility và data state; failover cần capacity; queue replay cần idempotency và đối soát.

IC giữ command và điều phối xung đột; domain owner phê duyệt trong delegation; implementer thực hiện đúng plan; verifier xác nhận evidence; Scribe ghi lại timeline và quyết định. Không coi thao tác hoàn tất là recovery, không coi metric xanh là data integrity, và không coi sự im lặng là approval. Khi một thay đổi tạo symptom mới, dừng mở rộng, đánh giá lại impact và ghi nhận sự kiện bằng evidence. Postmortem tập trung vào điều kiện hệ thống, quy trình, tool và guardrail đã góp phần tạo ra kết quả để tổ chức cải thiện.

**Tốc độ ứng phó chỉ có giá trị khi đi cùng khả năng kiểm soát.** Một thay đổi nhỏ, có người chịu trách nhiệm, có thể quan sát và có đường dừng thường an toàn hơn nhiều thay đổi đồng thời mà không ai nắm toàn bộ bức tranh.

