# Đánh giá sự cố sớm sau phát hành và nguyên nhân lọt qua đánh giá

Một dịch vụ có thể vượt qua Operational Readiness Review (ORR), triển khai production thành công và vẫn gặp sự cố trong những ngày đầu vận hành. Traffic thực tế có thể khác load test; một tenant lớn có thể tạo workload mà canary chưa đại diện; dữ liệu migration có thể sai ở một trạng thái hiếm; alert có thể firing nhưng route không tới người trực; hoặc runbook có bước không thực hiện được với quyền thực tế của Operations. Khi điều này xảy ra, nhóm cần khôi phục dịch vụ và đồng thời tìm hiểu vì sao rủi ro không được phát hiện hoặc xử lý trước khi phát hành.

**Đánh giá sự cố sớm sau phát hành và nguyên nhân lọt qua đánh giá** là hoạt động xem xét có hệ thống các incident, near miss và dấu hiệu suy giảm trong giai đoạn đầu sau go-live. Nhóm dựng lại diễn biến bằng evidence, xác định tác động, phân tích điều kiện kỹ thuật và tổ chức đã góp phần tạo ra sự cố, rồi kiểm tra vì sao các gate, test, monitoring hoặc quyết định readiness không phát hiện được rủi ro. Kết quả phải dẫn tới hành động có owner, deadline, tiêu chí kiểm chứng và cập nhật vào quy trình phát hành tiếp theo.

Trong phạm vi **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, hoạt động này khép vòng phản hồi giữa ORR và vận hành production. Module tập trung vào ownership, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố; vì vậy review cần xem xét cả lỗi dịch vụ lẫn chất lượng của readiness evidence, quyết định go/no-go, risk acceptance, bàn giao và khả năng phản ứng. Mục tiêu là cải thiện hệ thống và quy trình để giảm khả năng tái diễn, không tìm một cá nhân để quy trách nhiệm.

## 1. Mục tiêu và phạm vi review sau phát hành

Review sớm sau phát hành trả lời bốn câu hỏi lớn:

1. **Điều gì đã xảy ra?** Sự kiện, tác động, timeline, service/tenant/region và trạng thái phục hồi.
2. **Vì sao sự cố xảy ra hoặc lọt qua?** Failure mode, điều kiện góp phần, control không hoạt động hoặc không bao phủ.
3. **Vì sao readiness review không ngăn hoặc phát hiện được?** Tiêu chí, scope, evidence, test, monitoring, ownership hoặc quyết định có khoảng trống nào.
4. **Cần thay đổi điều gì?** Containment, corrective action, preventive control, detection, runbook, ORR và governance.

Review có thể bao gồm:

- Incident, degradation, data issue hoặc security event xảy ra trong giai đoạn đầu.
- Near miss: tình huống có thể gây tác động nhưng được phát hiện hoặc ngăn chặn kịp.
- Rollback, pause rollout hoặc emergency change do regression.
- Alert không firing, page bị bỏ lỡ hoặc escalation chậm.
- Data reconciliation mismatch, duplicate hoặc transaction unknown.
- Capacity/dependency behavior khác giả định trong readiness evidence.
- Runbook không dùng được, thiếu quyền hoặc thiếu owner.
- Risk acceptance/exception hết hạn, không được theo dõi hoặc guardrail không hiệu quả.

Không chỉ review những sự cố lớn. Một near miss hoặc thao tác thủ công cứu được một giao dịch cũng có thể cho thấy control đang phụ thuộc vào may mắn hoặc kiến thức cá nhân.

### 1.1. Phân biệt các loại sự kiện

| Loại | Ý nghĩa | Cách xử lý review |
|---|---|---|
| Incident | Dịch vụ bị gián đoạn, suy giảm hoặc vi phạm mục tiêu đã định | Incident process và post-incident review theo severity |
| Early-life incident | Incident xảy ra trong cửa sổ sau go-live/hypercare đã xác định | Review incident cùng release/readiness context |
| Near miss | Điều kiện nguy hiểm xuất hiện nhưng chưa gây tác động đáng kể | Review barrier nào đã ngăn hậu quả và vì sao barrier đó mong manh |
| Defect | Sai sót trong code/config/schema hoặc artifact | Liên kết defect với incident và kiểm tra release/test controls |
| Readiness escape | Rủi ro hoặc thiếu sót lẽ ra có thể được phát hiện qua ORR/test nhưng đã đi qua gate | Phân tích control, evidence, scope và quyết định readiness |
| Operational gap | Quy trình, quyền, owner, alert hoặc runbook không hỗ trợ vận hành như yêu cầu | Giao action cho service/operations/control owner |

Một incident có thể đồng thời là defect, readiness escape và operational gap. Không ép mỗi sự kiện vào một nhãn duy nhất nếu nhiều góc nhìn đều có giá trị.

### 1.2. Xác định cửa sổ “sớm sau phát hành”

Tổ chức cần định nghĩa early-life window theo service tier và workload cycle. Có thể dùng số ngày sau go-live, số chu kỳ batch, thời gian hypercare hoặc mốc traffic/cohort hoàn tất. Với dịch vụ có payroll, billing, month-end hoặc scheduled processing, cửa sổ cần đủ dài để quan sát chu kỳ nghiệp vụ quan trọng.

Không dùng một mốc thời gian chung để kết luận mọi service đã hết rủi ro sau phát hành. Ghi rõ release, ngày go-live, phạm vi traffic và chu kỳ đã quan sát.

## 2. Khi nào cần tổ chức review?

Review cần tương xứng với mức độ ảnh hưởng và khả năng học được từ sự kiện.

### 2.1. Trigger bắt buộc hoặc nên review

- Incident severity cao hoặc customer impact vượt ngưỡng policy.
- Data loss, corruption, duplicate hoặc transaction state không xác định.
- Security/privacy event hoặc nghi ngờ truy cập trái phép.
- Rollback, emergency change hoặc pause rollout ngoài kế hoạch.
- SLO/error budget bị ảnh hưởng đáng kể trong early-life window.
- Alert/page/runbook/on-call không hoạt động như thiết kế.
- Near miss có khả năng gây hậu quả lớn.
- Nhiều incident nhỏ cùng một failure mode sau release.
- Risk acceptance condition hoặc go-live guardrail bị vi phạm.

### 2.2. Thời điểm review

Tách hai hoạt động:

- **Operational debrief sớm:** ngay sau khi dịch vụ được khôi phục hoặc khi evidence còn mới, nhằm chốt timeline, tác động, workaround và các việc cần làm ngay.
- **Causal review:** sau khi có đủ log, metric, change record, test result và người liên quan để phân tích sâu hơn. Có thể cần thêm thời gian để xác minh giả thuyết.

Không chờ tới cuộc họp review mới bắt đầu bảo toàn evidence. Timeline, alert event, deployment metadata và data snapshot có thể bị mất do retention hoặc rotation.

### 2.3. Phạm vi theo mức độ

| Mức review | Khi dùng | Thành phần tham gia |
|---|---|---|
| Lightweight review | Near miss hoặc issue nhỏ, phạm vi hẹp | Service/Operations owner và người xử lý |
| Focused incident review | Một failure mode có tác động rõ | Incident lead, engineering, SRE/Operations, domain owner |
| Cross-team review | Shared dependency, nhiều service hoặc vendor | Các service owner, platform, data/security/vendor và incident management |
| Formal post-incident review | Sự cố nghiêm trọng, data/security impact hoặc policy yêu cầu | Incident leadership, risk/security/business owner và reviewer độc lập |

## 3. Nguyên tắc review không đổ lỗi

Review cần tạo môi trường để mọi người trình bày điều họ biết tại thời điểm ra quyết định. Nếu chỉ tìm cá nhân mắc lỗi, nhóm sẽ bỏ qua thiết kế, incentive, thông tin thiếu, quy trình khó thực hiện và các điều kiện hệ thống.

Nguyên tắc làm việc:

- Dựa trên evidence, phân biệt sự kiện đã xác nhận với giả thuyết.
- Hỏi vì sao hành động hợp lý tại thời điểm đó lại dẫn đến kết quả không mong muốn.
- Xem xét điều kiện và control trong toàn hệ thống, không chỉ thao tác cuối cùng.
- Không dùng “human error” làm kết luận cuối cùng; tìm hiểu vì sao sai sót có thể xảy ra và không được phát hiện.
- Không sửa timeline sau sự kiện để làm quyết định trông hợp lý hơn.
- Ghi cả điều đã hoạt động tốt và barrier đã ngăn tác động lớn hơn.
- Không trì hoãn containment hoặc nghĩa vụ báo cáo để chờ causal review.
- Bảo vệ dữ liệu nhạy cảm và tuân thủ quy trình security/legal khi có liên quan.

Blameless không có nghĩa là bỏ qua trách nhiệm. Owner của action, approval và control vẫn phải được xác định; mục đích là hiểu hệ thống và cải thiện điều kiện để kết quả tốt hơn.

## 4. Bảo toàn evidence trước khi phân tích

Review đáng tin cậy cần evidence đủ để dựng lại điều đã xảy ra. Ngay sau incident, chỉ định người thu thập và ghi nguồn.

### 4.1. Evidence kỹ thuật

- Application log, structured event và error/exception details.
- Metrics/SLI/SLO, dashboard snapshot và alert state transitions.
- Distributed traces, request/correlation ID và dependency timing.
- Deployment, configuration, schema và feature-flag changes.
- Infrastructure event, autoscaling, node/pod restart và network/DNS/TLS events.
- Database query/lock/replication lag, backup/restore và transaction records.
- Queue depth, consumer lag, DLQ, offset và retry history.
- Vendor status, quota, support case và API response.
- Monitoring pipeline health, ingest lag, dropped sample và silence state.

### 4.2. Evidence vận hành và quản trị

- Change/approval record và release manifest.
- ORR checklist, readiness evidence và sign-off.
- Risk acceptance/waiver cùng expiry, conditions và approver.
- Test plan, test result, load test và end-to-end exercise.
- Runbook version và thao tác thực tế đã thực hiện.
- Paging, acknowledgement, escalation và shift handoff.
- Incident timeline, bridge notes và stakeholder update.
- Handoff/hypercare plan, ownership matrix và action log.

### 4.3. Ghi provenance

Mỗi evidence reference cần có:

- Nguồn/hệ thống và ID hoặc link.
- Thời gian và timezone.
- Query, filter, time range hoặc version.
- Người/role thu thập và thời điểm thu thập.
- Scope mà evidence bao phủ.
- Giới hạn, sampling hoặc dữ liệu bị thiếu.

Không chép secret, token, private key, raw personal data hoặc payload nhạy cảm vào tài liệu review. Dùng reference có RBAC, mask dữ liệu và tuân thủ retention policy. Với security incident, giữ chain of custody theo quy trình chuyên trách.

## 5. Dựng timeline và xác định impact

Timeline cần dựa trên timestamp của nhiều hệ thống, không chỉ dựa vào trí nhớ của người tham gia.

### 5.1. Các mốc cần dựng

1. Release/deployment hoặc config change bắt đầu.
2. Traffic/cohort/feature flag thay đổi.
3. Triệu chứng đầu tiên xuất hiện.
4. SLI/metric bắt đầu lệch baseline.
5. Alert condition được thỏa mãn hoặc lẽ ra phải được thỏa mãn.
6. Alert firing, grouping và routing.
7. Notification được gửi, nhận và acknowledge.
8. Incident được khai báo và severity được xác định.
9. Triage, escalation và giả thuyết đầu tiên.
10. Mitigation/rollback/roll-forward được quyết định và thực hiện.
11. Service/data/business workflow phục hồi.
12. Incident được đóng và stakeholder được cập nhật.

### 5.2. Phân biệt các loại thời gian

- Fault start time.
- First user impact.
- First observable signal.
- Alert firing time.
- Notification delivery/receipt.
- Human acknowledgement.
- Triage start và impact identified.
- Mitigation start/end.
- Recovery verified time.

Nếu đồng hồ lệch hoặc timestamp bị ingest trễ, ghi rõ uncertainty. Không suy luận rằng alert chậm chỉ vì timestamp của dashboard khác timestamp của paging system mà chưa kiểm tra clock skew.

### 5.3. Đánh giá impact

Ghi:

- Service, operation, region, tenant/cohort và version bị ảnh hưởng.
- Số lượng user/request/transaction bị tác động nếu đo được.
- Availability, latency, success/completion và SLO/error budget impact.
- Data loss, corruption, duplicate hoặc reconciliation backlog.
- Security/privacy exposure hoặc nghĩa vụ notification.
- Duration, workaround và mức độ phục hồi.
- Customer/business impact và support volume.

Phân biệt impact quan sát được với worst credible impact. Nếu không có metric đủ để đo, ghi giới hạn và action cải thiện observability.

## 6. Phân tích điều gì đã xảy ra

Không dừng ở câu “deploy version mới gây lỗi”. Cần phân biệt trigger, failure mode, điều kiện góp phần và barrier đã thất bại.

### 6.1. Các lớp trong chuỗi nhân quả

- **Trigger:** sự kiện kích hoạt, ví dụ traffic tăng, config change hoặc dependency timeout.
- **Failure mode:** cách thành phần hoạt động sai, ví dụ connection pool cạn hoặc consumer xử lý message lặp.
- **Contributing conditions:** điều kiện làm lỗi dễ xảy ra hoặc nghiêm trọng hơn, như sample canary không đại diện, headroom thấp hoặc retry không bounded.
- **Control/barrier failure:** kiểm soát lẽ ra ngăn, phát hiện hoặc giới hạn tác động nhưng không hiệu quả.
- **Impact amplifier:** điều kiện làm blast radius lớn hơn, như thiếu isolation, alert grouping sai hoặc không có kill switch.
- **Recovery factor:** điều kiện giúp khôi phục nhanh, ví dụ rollback path đã test hoặc người trực có dashboard hữu ích.

### 6.2. Không giả định chỉ có một root cause

Một incident thường hình thành từ nhiều yếu tố tương tác. Ví dụ, schema change không tương thích là failure mode; rolling deployment tạo mixed-version; test chỉ chạy version mới với schema mới; ORR không yêu cầu compatibility evidence; và alert chỉ theo dõi process health. Nếu chỉ kết luận “developer viết sai migration”, các yếu tố còn lại vẫn tồn tại.

### 6.3. Dùng câu hỏi dựa trên hệ thống

- Điều gì phải đúng để failure mode xuất hiện?
- Điều kiện nào khiến nó không được phát hiện sớm?
- Control nào đã được thiết kế, triển khai và kiểm chứng?
- Người vận hành có thông tin/quyền cần thiết tại thời điểm đó không?
- Quyết định nào được đưa ra với thông tin sẵn có khi ấy?
- Nếu một barrier hoạt động, impact có nhỏ hơn không?
- Vì sao barrier đó không hoạt động hoặc không bao phủ scope?
- Những điều kiện tương tự còn tồn tại ở service khác không?

## 7. Phân tích nguyên nhân lọt qua ORR/readiness assessment

Một incident sau go-live không tự động chứng minh ORR sai. Có thể rủi ro mới xuất hiện ngoài scope hoặc do điều kiện không thể dự đoán. Review cần kiểm tra chính xác control nào được kỳ vọng phát hiện và evidence nào đã được dùng.

### 7.1. Nhóm nguyên nhân escape thường gặp

| Nhóm | Câu hỏi kiểm tra | Ví dụ |
|---|---|---|
| Criterion gap | Checklist có yêu cầu kiểm soát phù hợp không? | Không có tiêu chí về data reconciliation sau CDC cutover |
| Scope gap | Review có bao phủ đúng workload/tenant/region không? | Chỉ đánh giá tenant nhỏ, bỏ qua tenant có traffic lớn |
| Evidence gap | Evidence có đủ mới, trực tiếp và đại diện không? | Dùng dashboard screenshot từ staging đã cũ |
| Test coverage gap | Failure mode có được kiểm thử không? | Không test notification khi primary on-call không acknowledge |
| Test realism gap | Test có phản ánh traffic/data/dependency thực không? | Load test dùng payload nhỏ và cache nóng |
| Monitoring gap | Có tín hiệu phát hiện triệu chứng và missing telemetry không? | Alert chỉ nhìn CPU, không có user-facing SLI |
| Routing/ownership gap | Alert đến đúng người và người đó có quyền không? | Service owner đổi team nhưng on-call route chưa cập nhật |
| Runbook gap | Hướng dẫn có đủ điều kiện, quyền và recovery verification không? | Runbook chỉ ghi restart mà không kiểm tra transaction state |
| Dependency gap | Shared/vendor dependency có được đánh giá không? | Quota provider không được tính trong capacity plan |
| Change drift | Production có khác cấu hình đã review không? | Feature flag hoặc network policy thay sau sign-off |
| Risk governance gap | Exception có đúng authority và guardrail không? | Risk acceptance hết hạn nhưng không có alert |
| Handoff gap | Đội nhận bàn giao có thể tự xử lý không? | Tài liệu tồn tại nhưng Operations chưa reverse-shadow |

### 7.2. Truy vết từ incident về tiêu chí readiness

Với mỗi failure mode, lập chuỗi liên kết:

`Incident symptom → failure mode → expected control → ORR criterion → evidence/test → reviewer/owner → decision → production outcome`.

Chuỗi này giúp phân biệt:

- Tiêu chí không tồn tại.
- Tiêu chí tồn tại nhưng không được áp dụng đúng scope.
- Evidence đã có nhưng sai, cũ hoặc không đủ coverage.
- Test đã chạy nhưng không tạo được điều kiện cần thiết.
- Reviewer phát hiện gap nhưng quyết định chấp nhận risk.
- Production thay đổi sau review làm evidence không còn đúng.

Không gán “ORR missed it” nếu tiêu chí chưa từng được thiết kế để bao phủ failure mode. Khi đó action có thể là cải tiến criterion hoặc risk model, thay vì chỉ nhắc reviewer cẩn thận hơn.

### 7.3. Kiểm tra chất lượng quyết định readiness

Đối chiếu:

- ORR version và checklist tại thời điểm sign-off.
- Evidence reference, revision, timestamp và scope.
- PASS/FAIL/N/A/NOT_TESTED/WAIVED semantics.
- Người đánh giá và người phê duyệt có đúng authority không.
- Risk acceptance có scope, expiry, guardrail và owner không.
- Có điều kiện nào được ghi là “sẽ hoàn tất sau release” nhưng không có tracking không.
- Deployment/config thực tế có khớp trạng thái đã review không.

### 7.4. Phân biệt escaped risk và emergent risk

- **Escaped risk:** điều kiện đã tồn tại hoặc có thể kiểm tra hợp lý trước release, nhưng control/evidence/review không phát hiện hoặc không xử lý.
- **Emergent risk:** điều kiện mới hoặc tương tác không thể biết hợp lý trong phạm vi evidence trước release; cần cập nhật risk model và monitoring sau khi phát hiện.

Ranh giới có thể không rõ ngay. Ghi giả thuyết và evidence thay vì vội kết luận để bảo vệ quyết định cũ hoặc quy lỗi cho cá nhân.

## 8. Phương pháp phân tích nguyên nhân

Chọn phương pháp phù hợp với mức độ phức tạp. Có thể kết hợp nhiều phương pháp thay vì áp dụng máy móc.

### 8.1. Five Whys

Hỏi “vì sao” nhiều lần để đi từ symptom tới điều kiện hệ thống. Không dừng ở câu trả lời đầu tiên và không buộc mọi chuỗi phải có đúng năm câu hỏi.

Ví dụ:

1. Vì sao request timeout? Database connection pool cạn.
2. Vì sao pool cạn? Backfill giữ connection lâu trong giờ traffic cao.
3. Vì sao backfill chạy đồng thời? Job không có rate limit theo production load.
4. Vì sao không có rate limit? Go-live plan chỉ kiểm tra job completion, không đặt capacity gate.
5. Vì sao gate thiếu? Checklist không yêu cầu backfill contention test hoặc owner xác nhận.

Kết luận không phải “operator chạy job sai”; cần xem cả thiết kế job, kế hoạch triển khai và readiness criteria.

### 8.2. Timeline analysis

Sắp xếp event, change, signal và action theo thời gian để tìm mối liên hệ. Hữu ích khi có nhiều team và hệ thống log khác nhau.

### 8.3. Fault tree hoặc causal graph

Biểu diễn cách nhiều điều kiện kết hợp tạo ra failure. Dùng khi incident có nhiều dependency, control hoặc failure domain.

### 8.4. Barrier analysis

Liệt kê barrier có nhiệm vụ:

- Ngăn lỗi xảy ra.
- Phát hiện lỗi sớm.
- Giới hạn blast radius.
- Hỗ trợ khôi phục.

Với mỗi barrier, ghi thiết kế, owner, trạng thái, evidence và lý do nó thất bại/không bao phủ. Barrier có thể tồn tại trên giấy nhưng không hoạt động trong production.

### 8.5. Counterfactual question

Hỏi: “Nếu control X hoạt động như dự định, kết quả có khác không?” Nếu câu trả lời là có, control có thể là một yếu tố quan trọng. Nếu không, cần tìm yếu tố khác. Counterfactual giúp tránh thêm action không liên quan đến outcome.

### 8.6. Causal factors thay vì một nhãn nguyên nhân

Ghi nhiều factor có evidence và mối liên hệ. Đánh dấu factor đã xác nhận, giả thuyết hoặc chưa đủ dữ liệu. Không biến tương quan thời gian thành quan hệ nhân quả khi chưa có cơ sở.

## 9. Đánh giá phát hiện và phản ứng

Incident review cần xem cả thời gian trước và sau alert.

### 9.1. Detection

- Triệu chứng đầu tiên xuất hiện khi nào?
- SLI nào phản ánh impact?
- Alert rule có firing đúng không?
- Có telemetry missing/stale không?
- Alert có bị silence/inhibit/group sai không?
- Synthetic/user signal có phát hiện trước internal metric không?

### 9.2. Notification và acknowledgement

- Alert route tới team nào?
- On-call schedule có đúng tại thời điểm đó không?
- Notification provider gửi/nhận thành công không?
- Primary có acknowledge trong target không?
- Secondary escalation có hoạt động không?
- Người nhận có mở được dashboard/runbook bằng quyền hiện tại không?

### 9.3. Triage và mitigation

- Alert có đủ context để nhận diện service/operation/region không?
- Runbook có bước an toàn và expected result không?
- Người trực có quyền đúng scope không?
- Có phải chờ specialist vì thiếu knowledge hoặc access không?
- Mitigation có giảm impact và không tạo data inconsistency không?
- Rollback/roll-forward decision có dựa trên point of no return không?

### 9.4. Recovery verification

Không coi incident đã phục hồi chỉ vì alert resolved hoặc pod healthy. Kiểm tra SLI, critical workflow, data reconciliation, backlog, transaction unknown và dependency. Ghi rõ khi nào service được coi là recovered và khi nào follow-up data correction vẫn còn mở.

## 10. Từ phát hiện đến corrective action

Review chỉ tạo ra cải tiến khi kết luận được chuyển thành hành động có thể hoàn tất và kiểm chứng.

### 10.1. Nhóm hành động

- **Containment:** giới hạn tác động hiện tại, tắt feature, giới hạn traffic hoặc cô lập dependency.
- **Correction:** sửa lỗi cụ thể trong code, config, schema hoặc dữ liệu.
- **Prevention:** thay đổi thiết kế, guardrail, compatibility hoặc capacity để giảm khả năng tái diễn.
- **Detection:** thêm/cải thiện SLI, alert, synthetic check và missing-telemetry detection.
- **Response:** cải thiện runbook, paging, escalation, access và incident role.
- **Readiness/governance:** bổ sung ORR criterion, evidence standard, approval gate hoặc risk acceptance tracking.
- **Learning:** đào tạo, knowledge transfer và cập nhật tài liệu.

### 10.2. Viết action có thể kiểm chứng

Action tốt cần:

- Mô tả thay đổi cụ thể.
- Liên kết causal factor hoặc control gap.
- Owner có quyền thực hiện.
- Due date và priority theo risk.
- Acceptance criteria đo được.
- Evidence cần nộp.
- Cách retest và người xác nhận hiệu lực.
- Dependency hoặc risk nếu action trễ.

Tránh action như “cải thiện monitoring”, “nhắc developer cẩn thận” hoặc “review lại quy trình”. Viết thành việc cụ thể, ví dụ “thêm alert cho oldest message age theo SLO, route tới messaging on-call, diễn tập non-ack escalation và đính kèm evidence trước khi service tier critical được phát hành”.

### 10.3. Ưu tiên action

Ưu tiên theo impact, likelihood tái diễn, phạm vi service khác bị ảnh hưởng, thời gian khắc phục và mức độ phụ thuộc. Action loại bỏ failure mode chung hoặc sửa control platform có thể quan trọng hơn một workaround riêng lẻ.

Không đóng action chỉ vì code đã merge. Cần kiểm tra deployment, behavior, alert/test evidence và owner acceptance.

### 10.4. Temporary mitigation

Nếu chưa thể sửa triệt để, ghi workaround, risk owner, expiry, monitoring và trigger dừng. Workaround phải được kiểm tra để tránh tạo side effect hoặc thêm rủi ro bảo mật/dữ liệu.

## 11. Đóng vòng phản hồi vào ORR và quy trình phát hành

Mỗi bài học cần quay lại đúng nơi có thể ngăn hoặc phát hiện vấn đề ở release tiếp theo.

| Bài học từ incident | Nơi cập nhật | Bằng chứng hiệu lực |
|---|---|---|
| Capacity test không đại diện tenant lớn | Load test profile, capacity plan và ORR capacity gate | Test với workload đại diện và headroom đạt |
| Alert chỉ theo CPU, bỏ lỡ user impact | SLI/alert catalog và monitoring checklist | Fault exercise làm alert firing và route đúng |
| CDC lag không được phát hiện | Data migration plan và reconciliation gate | Test lag, missing data và recovery đạt |
| Runbook thiếu quyền/step | Runbook, access model và reverse-shadow | Operator thực hiện được trong môi trường phù hợp |
| Vendor quota không nằm trong dependency review | Dependency inventory và capacity/contract checklist | Quota test và escalation evidence |
| N/A không có evidence | N/A policy và ORR evidence standard | Reviewer xác minh scope, source và reassessment trigger |
| Risk acceptance hết hạn không ai theo dõi | Risk register, expiry alert và release gate | Alert và escalation được diễn tập |
| Mixed-version không được test | Compatibility matrix và release test suite | Test old/new version cùng schema/event |

### 11.1. Cập nhật criterion có điều kiện áp dụng

Nếu incident cho thấy tiêu chí ORR thiếu điều kiện, hãy sửa criterion để mô tả applicability, evidence và trạng thái N/A/NOT_TESTED/WAIVED rõ ràng. Không chỉ thêm một checkbox mà không định nghĩa ai xác minh và evidence nào được chấp nhận.

### 11.2. Cập nhật test strategy

Thêm failure mode vào test plan, integration test, load test, fault injection, synthetic check hoặc end-to-end exercise phù hợp. Test mới cần có owner, môi trường, expected result và cách duy trì.

### 11.3. Cập nhật monitoring và runbook

Alert phải có signal, threshold, owner, route và runbook. Runbook cần precondition, quyền, expected result, stop condition và recovery verification. Sau khi cập nhật, diễn tập để xác nhận dùng được.

### 11.4. Cập nhật risk register và service catalog

Liên kết incident với risk ID, dependency, service tier và open exception. Nếu rủi ro ảnh hưởng nhiều service, tạo action cấp platform/portfolio thay vì chỉ sửa service vừa gặp sự cố.

## 12. Metrics theo dõi chất lượng sau phát hành

Metrics cần cho biết cả độ ổn định của service và khả năng phát hiện/kiểm soát readiness escape.

| Nhóm | Chỉ số | Cách diễn giải |
|---|---|---|
| Early-life reliability | Incident count/severity trong cửa sổ sau release | Theo dõi theo service tier và exposure/traffic |
| Regression | SLI deviation và error budget burn sau deploy | Liên kết với version/cohort/change |
| Detection | Time to detect và missed-alert rate | Đánh giá signal và alert coverage |
| Response | Acknowledgement, triage và mitigation latency | Tách từng giai đoạn thay vì chỉ dùng MTTR tổng |
| Recovery | Time to verified recovery và data reconciliation time | Phân biệt service health với business/data recovery |
| Readiness escape | Số incident liên quan gap lẽ ra ORR/test phát hiện | Cần phân loại escaped risk và emergent risk |
| Evidence quality | Tỷ lệ criterion có evidence hợp lệ, mới và đúng scope | Đánh giá chất lượng assessment |
| Action effectiveness | Action hoàn tất và retest đạt | Không chỉ đo số action đóng |
| Recurrence | Sự cố tái diễn theo causal factor | Phát hiện remediation không hiệu quả |
| Handoff | Số lần Operations cần specialist cho tác vụ thường lệ | Đo khả năng tự vận hành sau chuyển giao |

Không tối ưu bằng cách giảm số incident được ghi nhận. Một đội báo cáo near miss đầy đủ có thể trông có nhiều sự kiện hơn nhưng thực tế đang cải thiện khả năng phát hiện. Cần xem xu hướng, severity, exposure và chất lượng báo cáo cùng nhau.

### 12.1. Phân biệt metric hoạt động và metric học hỏi

Metric hoạt động mô tả service đang chạy thế nào; metric học hỏi mô tả tổ chức có phát hiện và loại bỏ điều kiện gây lỗi hay không. Ví dụ, availability trở lại 99.99% không chứng minh action về alert routing đã hiệu quả. Cần retest routing và non-ack escalation.

### 12.2. Tránh dùng số lượng action đóng làm thước đo duy nhất

Action có thể được đóng nhanh nhưng không giảm risk. Theo dõi action effectiveness, recurrence và evidence. Action quá hạn cần escalation theo mức rủi ro, không chỉ tăng số nhắc việc.

## 13. Quy trình tổ chức early-life incident review

Một quy trình thực tế có thể chia thành các bước sau:

1. **Trigger:** xác định incident/near miss nằm trong review scope.
2. **Contain:** bảo đảm service, data và customer impact được kiểm soát.
3. **Preserve:** bảo toàn log, metric, alert, change, approval và evidence.
4. **Scope:** xác định release, service, cohort, region và thời gian.
5. **Timeline:** dựng event theo timestamp và ghi uncertainty.
6. **Impact:** lượng hóa customer, SLI, data và business consequence.
7. **Causal analysis:** xác định trigger, failure mode, contributing factors và barriers.
8. **Escape analysis:** truy vết failure mode qua ORR, test, evidence, sign-off và handoff.
9. **Decision review:** kiểm tra risk acceptance, authority và điều kiện đã phê duyệt.
10. **Actions:** tạo containment/correction/prevention/detection/response/governance actions.
11. **Assign:** gán owner, priority, due date và acceptance criteria.
12. **Verify:** retest control và xác nhận action có hiệu lực.
13. **Feed back:** cập nhật ORR, test, monitoring, runbook, risk register và training.
14. **Close:** reviewer xác nhận evidence, residual risk và bài học đã được truyền đạt.

```mermaid
flowchart TD
    A[Early-life incident or near miss] --> B[Contain impact and preserve evidence]
    B --> C[Define release scope and reconstruct timeline]
    C --> D[Measure service, customer and data impact]
    D --> E[Analyze failure mode and contributing factors]
    E --> F[Trace controls through ORR, tests and sign-off]
    F --> G[Review risk decisions and handoff]
    G --> H[Create owned corrective actions]
    H --> I[Retest control effectiveness]
    I --> J[Update ORR, tests, alerts, runbooks and risk register]
    J --> K[Close review with evidence]
```

## 14. Vai trò và trách nhiệm trong review

| Vai trò | Trách nhiệm |
|---|---|
| Review facilitator | Giữ phạm vi, điều phối câu hỏi, ghi giả thuyết và quyết định |
| Incident Commander | Cung cấp timeline, severity, response và recovery context |
| Service Owner | Chịu trách nhiệm service, SLI/SLO và action liên quan |
| Engineering/Technical Lead | Phân tích code/config/schema và failure mode |
| SRE/Operations | Phân tích monitoring, alert, capacity, runbook và on-call |
| Data Owner/DBA | Xác minh data impact, consistency, recovery và reconciliation |
| Security/Privacy/Legal | Tham gia theo loại sự kiện và nghĩa vụ bắt buộc |
| Release/ORR reviewer | Đối chiếu readiness criteria, evidence và sign-off |
| Risk owner/authority | Xem xét residual risk và acceptance decision |
| Action owner | Thực hiện remediation và cung cấp evidence |
| Independent reviewer | Kiểm tra tính đầy đủ và hiệu lực của action quan trọng |

Người điều phối không nhất thiết phải là người quản lý trực tiếp của nhóm gây ra sự cố. Với incident lớn hoặc có xung đột lợi ích, chọn facilitator độc lập phù hợp.

## 15. Mẫu post-release review record

```yaml
post_release_review:
  review_id: PIR-[identifier]
  service: "[service name]"
  release: "[version/change ID]"
  go_live_at: "[UTC timestamp]"
  event:
    incident_id: "[incident reference]"
    type: incident  # incident | near_miss | rollback | readiness_escape
    severity: "[policy severity]"
    first_impact_at: "[UTC timestamp]"
    recovered_at: "[UTC timestamp]"
    affected_scope:
      regions: ["[regions]"]
      tenants: ["[cohorts] "]
      operations: ["[critical workflows]"]
  impact:
    user_impact: "[measured impact]"
    sli_slo_impact: "[references and values]"
    data_impact: "[loss/duplicate/mismatch/none confirmed]"
    business_impact: "[impact]"
  timeline_evidence:
    - at: "[UTC timestamp]"
      event: "[observed event]"
      source: "[log/metric/change/page reference]"
      confidence: confirmed
  causal_factors:
    - factor: "[condition or failure mode]"
      status: confirmed  # confirmed | hypothesis | unknown
      evidence: "[reference]"
  readiness_escape:
    escaped: true
    orr_criterion: "[criterion ID or missing criterion]"
    gap_type: "[scope/evidence/test/monitoring/ownership/decision/handoff]"
    explanation: "[why the control did not prevent or detect it]"
  decisions:
    risk_acceptance: "[risk ID or none]"
    authority_reference: "[approval reference]"
  actions:
    - id: ACT-[identifier]
      type: prevention
      description: "[specific change]"
      owner: "[role/team]"
      due_at: "[UTC timestamp]"
      acceptance_criteria: "[measurable result]"
      retest_evidence: "[required reference]"
      status: open
  review:
    facilitator: "[role/identity]"
    participants: ["[roles/teams]"]
    completed_at: "[UTC timestamp]"
```

Đây là mẫu record tham khảo. Dùng taxonomy severity, incident, risk và approval của tổ chức; không ghi dữ liệu nhạy cảm trực tiếp vào record. `escaped` chỉ nên đặt `true` khi có evidence cho thấy một control/readiness opportunity hợp lý đã không phát hiện hoặc xử lý rủi ro.

## 16. Mẫu readiness escape analysis

| Failure mode/impact | Control kỳ vọng | ORR criterion/evidence | Điều đã xảy ra | Loại gap | Action và owner |
|---|---|---|---|---|---|
| [failure mode] | [prevent/detect/contain/recover] | [criterion, test, evidence] | [observed outcome] | [criterion/scope/evidence/test/monitoring/ownership/decision/handoff] | [action, owner, due date] |

Khi điền bảng, tránh kết luận “reviewer bỏ sót” nếu chưa xác minh tiêu chí và evidence tại thời điểm sign-off. Ghi riêng những điều reviewer có thể biết khi đó và những thông tin chỉ xuất hiện sau incident.

## 17. Ví dụ thực hành: capacity regression sau canary

Một service xử lý request theo tenant. Canary 5% hoạt động bình thường, nhưng khi mở rộng lên 40%, p99 latency tăng mạnh và database connection pool bão hòa.

### 17.1. Timeline và impact

- Deploy version mới hoàn tất; smoke test đạt.
- Canary 5% dùng các tenant nhỏ, latency và error rate nằm trong guardrail.
- Tăng lên 40% bao gồm tenant có payload lớn và query pattern khác.
- Database connection wait tăng, p99 vượt SLO và request timeout xuất hiện.
- Alert firing nhưng dashboard chưa phân đoạn đủ theo tenant/workload class.
- Nhóm pause rollout và giảm traffic; service phục hồi sau khi load giảm.

### 17.2. Causal factors

- Query mới giữ connection lâu với payload lớn.
- Load test không có tenant/workload đại diện.
- Canary cohort được chọn theo tỷ lệ tenant, không theo traffic hoặc workload distribution.
- Capacity gate chỉ nhìn CPU và average latency, không theo dõi pool wait/p99.
- Runbook có hướng dẫn scale app nhưng không nêu giới hạn connection ở database.

### 17.3. Readiness escape

ORR có tiêu chí load test và capacity dashboard nhưng không yêu cầu chứng minh cohort đại diện, connection pool headroom hoặc tail latency theo critical operation. Evidence canary chỉ bao phủ tenant nhỏ. Đây là scope/test/evidence gap có thể truy vết.

### 17.4. Actions

- Sửa query và giới hạn connection concurrency.
- Bổ sung workload profile theo tenant size và payload distribution.
- Chọn canary theo traffic/workload class, không chỉ số lượng tenant.
- Thêm alert cho connection wait và p99 theo operation.
- Cập nhật ORR capacity criterion và yêu cầu evidence.
- Diễn tập lại rollout trên cohort đại diện trước release kế tiếp.

## 18. Ví dụ thực hành: data mismatch sau migration

Sau khi chuyển một nhóm tenant sang database mới, một số order có trạng thái `pending` ở target nhưng đã `completed` ở source. Không có lỗi API rõ ràng vì request vẫn trả thành công.

Review cần xác minh:

- Snapshot time và CDC watermark có nhất quán không.
- Event đến muộn hoặc out-of-order có được áp dụng đúng không.
- Backfill có ghi đè trạng thái mới hơn không.
- Consumer có idempotency/deduplication không.
- Reconciliation chỉ so record count hay có kiểm tra business invariant.
- ORR có yêu cầu Data Owner sign-off và transaction-level reconciliation không.
- Cutover gate có được xác nhận bằng evidence hay chỉ dựa trên job success.

Action có thể gồm sửa ordering/version logic, thêm reconciliation theo state transition, cập nhật migration runbook và không cho phép cutover nếu unresolved mismatch vượt threshold. Với transaction unknown, cần đối soát theo source of truth trước khi retry hoặc sửa dữ liệu.

## 19. Những lỗi thường gặp khi review

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ tìm cá nhân gây lỗi | Bỏ qua điều kiện hệ thống và control gap | Dùng blameless, causal factors và barrier analysis |
| Chốt nguyên nhân quá sớm | Action xử lý triệu chứng, sự cố tái diễn | Phân biệt confirmed/hypothesis và thu thập evidence |
| Không bảo toàn evidence | Timeline và trạng thái ban đầu bị mất | Gán evidence owner ngay khi incident được kiểm soát |
| Chỉ xem log ứng dụng | Bỏ lỡ routing, change, data và decision context | Kết hợp technical và governance evidence |
| Mặc định mọi incident là readiness escape | Quy kết sai và làm ORR phình to | Phân biệt escaped risk với emergent risk |
| Chỉ xem checklist đã tick | Không biết evidence có đúng scope và mới không | Truy vết criterion → evidence → decision → outcome |
| Bỏ qua risk acceptance | Không hiểu vì sao gap được cho phép | Review authority, conditions, expiry và monitoring |
| Action chung chung | Không kiểm chứng được hiệu quả | Viết acceptance criteria và retest evidence |
| Đóng action khi merge code | Control có thể chưa deploy hoặc chưa hoạt động | Xác minh production behavior và control effectiveness |
| Không cập nhật test/ORR | Bài học không ngăn release tiếp theo | Gắn action với artifact/checklist/test owner |
| Không theo dõi recurrence | Không biết remediation có hiệu quả không | Review theo causal factor và service portfolio |
| Dùng số incident thấp làm thành tích | Có thể khuyến khích không báo cáo near miss | Đo reporting quality, exposure và learning actions |

## 20. Checklist reviewer cho early-life incident review

Reviewer cần xác nhận:

1. Trigger, scope và mục tiêu review được xác định.
2. Incident/near miss được phân loại đúng và liên kết release/change.
3. Evidence kỹ thuật, vận hành và governance được bảo toàn.
4. Timeline có timestamp/timezone, nguồn và uncertainty.
5. Impact bao gồm user, SLI/SLO, data, business và dependency.
6. Trigger, failure mode, contributing conditions và impact amplifier được phân biệt.
7. Review không dừng ở “human error” hoặc một root cause đơn lẻ.
8. Detection, notification, acknowledgement, triage, mitigation và recovery được đánh giá riêng.
9. Failure mode được truy vết về ORR criterion, test, evidence, sign-off và handoff.
10. Escaped risk được phân biệt với emergent risk bằng evidence.
11. Risk acceptance, authority, expiry và điều kiện được xem xét.
12. Corrective actions có loại, owner, priority, due date và acceptance criteria.
13. Action critical có retest/effectiveness evidence và reviewer.
14. ORR, test plan, alert, runbook, risk register và training được cập nhật khi cần.
15. Recurrence và cumulative risk ở service/platform khác được xem xét.
16. Bài học và quyết định được truyền đạt tới các đội liên quan.

## 21. Tiêu chí hoàn thành review

Review có thể đóng khi:

- Timeline và impact được xác nhận đủ để giải thích sự kiện.
- Các causal factors quan trọng có evidence hoặc được ghi rõ là giả thuyết còn mở.
- Đã xác định control nào thất bại, thiếu hoặc không bao phủ.
- Readiness escape analysis chỉ rõ criterion/evidence/test/decision liên quan hoặc lý do đây là emergent risk.
- Risk owner và authority đã xem xét residual risk còn lại.
- Containment và corrective action có owner/deadline.
- Action quan trọng có acceptance criteria và retest plan.
- Các thay đổi cần thiết vào ORR/test/monitoring/runbook đã có owner.
- Evidence và decision log được lưu ở nơi có kiểm soát truy cập.
- Có ngày theo dõi effectiveness và recurrence.

Không đóng review chỉ vì đã tổ chức cuộc họp hoặc viết xong báo cáo. Nếu action chưa hoàn tất, review có thể chuyển sang trạng thái theo dõi với owner, deadline và risk escalation rõ ràng.

## 22. Tiêu chí hoàn thành

Một tổ chức học được từ sự cố sớm sau phát hành khi có thể trả lời và chứng minh:

- Sự cố đã xảy ra theo trình tự nào và tác động thực tế là gì?
- Điều kiện nào kích hoạt failure mode và điều gì làm impact tăng?
- Các barrier nào đã ngăn, phát hiện, giới hạn hoặc hỗ trợ phục hồi?
- Vì sao ORR/test/evidence không phát hiện hoặc không xử lý rủi ro trước go-live?
- Đó là escaped risk hay emergent risk, và evidence nào hỗ trợ kết luận?
- Ai sở hữu corrective action, deadline và tiêu chí kiểm chứng là gì?
- Control mới đã được retest và chứng minh hiệu lực chưa?
- Bài học đã quay lại ORR, test plan, monitoring, runbook và risk register chưa?
- Có service/dependency khác cùng chịu rủi ro không?
- Khi nào review lại recurrence và hiệu quả cải tiến?

Đánh giá sớm sau phát hành giúp tổ chức nối những gì đã xảy ra trong production với các quyết định và bằng chứng trước go-live. Khi review dựa trên evidence, phân tích cả failure mode lẫn nguyên nhân lọt qua readiness assessment, rồi kiểm chứng các hành động cải tiến, mỗi incident trở thành đầu vào cụ thể để nâng chất lượng ORR và giảm rủi ro cho những lần phát hành tiếp theo.
