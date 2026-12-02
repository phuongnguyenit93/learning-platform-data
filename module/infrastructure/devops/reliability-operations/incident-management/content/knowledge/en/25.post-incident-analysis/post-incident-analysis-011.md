# Đề xuất hành động gắn với bằng chứng thay vì chỉ yêu cầu cẩn thận hơn

Sau một incident, nhóm review có thể kết luận: “Người trực cần cẩn thận hơn khi deploy”, “Cần tăng cường monitoring” hoặc “Các nhóm phải phối hợp tốt hơn”. Những câu này thể hiện mong muốn tích cực nhưng không chỉ ra hệ thống cần thay đổi điều gì, ai chịu trách nhiệm, làm sao biết thay đổi đã có tác dụng và bằng chứng nào sẽ chứng minh nguy cơ tái diễn đã giảm.

Một postmortem có giá trị phải chuyển phát hiện thành cải tiến có thể thực hiện và kiểm chứng. Nếu log cho thấy config chưa được áp dụng đồng nhất, hành động cần thay đổi cơ chế rollout hoặc xác minh effective state. Nếu alert chỉ theo dõi HTTP success nhưng bỏ sót giao dịch UNKNOWN, hành động cần bổ sung business invariant và đường paging có owner. Nếu responder phải nhớ một bước nguy hiểm trong lúc áp lực cao, thiết kế cần có guardrail, automation hoặc safe default để giảm phụ thuộc vào trí nhớ.

**Hành động sau sự cố** là thay đổi cụ thể đối với sản phẩm, kiến trúc, telemetry, quy trình, quyền hạn, runbook, đào tạo hoặc kiểm soát nhằm giảm xác suất xảy ra failure mode, giảm tác động khi failure xảy ra hoặc tăng tốc phát hiện và phục hồi. Hành động tốt bắt nguồn từ một finding có evidence, nêu rõ cơ chế kiểm soát rủi ro và có tiêu chí xác nhận kết quả.

Bài **“Đề xuất hành động gắn với bằng chứng thay vì chỉ yêu cầu cẩn thận hơn”** thuộc chương **Phân tích sau sự cố**, module **DEVOPS_INCIDENT_MANAGEMENT**. Bài hướng dẫn đi từ evidence và causal finding tới control objective, lựa chọn biện pháp phù hợp, viết action item có owner và deadline, xác định acceptance criteria và effectiveness test, ưu tiên theo risk, quản lý dependency/deferral, xác minh sau triển khai và học hỏi ở cấp hệ thống.

> **Nguyên tắc:** Mỗi hành động phải trả lời được bốn câu hỏi: evidence nào cho thấy có khoảng trống; rủi ro nào cần giảm; cơ chế thay đổi nào sẽ giảm rủi ro; và bằng chứng nào chứng minh cơ chế đó hoạt động trong điều kiện thực tế?

Các mức ưu tiên, thời hạn, vai trò và ví dụ trong bài là minh họa. Dùng quy trình quản lý action, risk acceptance, change management, security và compliance hiện hành của tổ chức.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt finding, recommendation, action item và evidence of effectiveness.
2. Liên kết mỗi đề xuất với evidence, failure mode và risk cụ thể.
3. Viết control objective mô tả kết quả cần đạt.
4. Chọn biện pháp kỹ thuật, kiến trúc, detection, process hoặc training phù hợp.
5. Tránh action chung chung như “cẩn thận hơn”, “tăng monitoring” hoặc “cải thiện phối hợp”.
6. Viết action item có deliverable, owner, priority, due date và dependency.
7. Phân biệt acceptance criteria với effectiveness criteria.
8. Thiết kế test để xác minh control hoạt động trong failure mode liên quan.
9. Ưu tiên action theo risk reduction, urgency, blast radius và effort.
10. Quản lý action bị blocked, deferred, risk accepted hoặc không còn phù hợp.
11. Theo dõi hiệu quả sau khi action được triển khai.
12. Đóng action bằng evidence thay vì chỉ dựa trên ticket status.

## 2. Từ finding tới action: bốn lớp cần phân biệt

### 2.1. Evidence

Evidence là dữ liệu hoặc quan sát có nguồn, phạm vi và thời điểm cụ thể.

Ví dụ:
- Deployment audit cho thấy 12% instance chưa nhận config revision mới sau 8 phút.
- Alert history không có page cho 74 giao dịch ở trạng thái UNKNOWN.
- Retry count tăng gấp 6 lần trong khi provider latency tăng.
- Runbook yêu cầu responder kiểm tra thủ công 4 dashboard khác nhau trước khi pause rollout.

Evidence cần nêu nguồn, time window, scope, query/definition và giới hạn. Một lời kể hoặc giả thuyết cũng có thể là input hữu ích, nhưng phải được gắn đúng loại và mức tin cậy.

### 2.2. Finding

Finding diễn giải điều evidence cho thấy về failure mode, điều kiện góp phần hoặc khoảng trống kiểm soát.

Ví dụ:
“Rollout controller báo thành công khi desired revision đã được gửi, nhưng không có guardrail xác minh toàn bộ instance đã nhận effective config trước khi tiếp tục promotion.”

Finding cần giải thích:
- Điều gì đã xảy ra?
- Điều kiện nào làm failure có thể xảy ra?
- Control nào thiếu, yếu, sai scope hoặc khó sử dụng?
- Vì sao control hiện tại không ngăn hoặc không phát hiện được?
- Phạm vi và độ tin cậy của kết luận?

### 2.3. Recommendation

Recommendation là hướng thay đổi được đề xuất để giải quyết finding.

Ví dụ:
“Chỉ cho phép promotion khi runtime inventory xác nhận 100% instance trong cohort đã nhận config revision mong đợi, hoặc policy-approved threshold và exception được ghi rõ.”

Recommendation mô tả giải pháp ở mức đủ rõ để thảo luận. Nó chưa phải action hoàn chỉnh nếu thiếu owner, deliverable, priority, deadline, acceptance và effectiveness test.

### 2.4. Action item

Action item là cam kết thực hiện một thay đổi cụ thể, có người sở hữu và tiêu chí đóng.

Ví dụ:
“Platform Owner triển khai pre-promotion gate đọc runtime config revision của tất cả instance trong canary cohort; gate chặn promotion nếu còn instance lệch revision quá 2 phút, ghi danh sách instance và phát alert cho Release On-call. Hoàn tất trước ngày 15/12. Acceptance: integration test chứng minh gate chặn khi có một instance lệch revision và cho phép promotion khi toàn cohort đồng nhất. Effectiveness: diễn tập rollout với propagation delay xác nhận không có promotion vượt gate.”

## 3. Chuỗi truy vết từ evidence tới hiệu quả

~~~mermaid
flowchart TD
    A["Evidence and source"] --> B["Finding / failure mode"]
    B --> C["Risk and control gap"]
    C --> D["Control objective"]
    D --> E["Candidate interventions"]
    E --> F["Action item with owner and due date"]
    F --> G["Acceptance test"]
    G --> H["Deploy / implement"]
    H --> I["Effectiveness test in relevant conditions"]
    I --> J{"Risk reduced as expected?"}
    J -- "Yes" --> K["Verify and close with evidence"]
    J -- "No" --> L["Rework, add control or accept residual risk"]
    L --> E
~~~

Mỗi bước phải có liên kết tới bước trước. Nếu không thể chỉ ra evidence hoặc failure mode, đề xuất có thể đang dựa trên cảm nhận. Nếu không có effectiveness test, nhóm chỉ biết đã triển khai thay đổi chứ chưa biết rủi ro đã giảm hay chưa.

## 4. Viết finding đủ rõ trước khi đề xuất giải pháp

### 4.1. Cấu trúc finding

Một finding tốt có thể viết theo mẫu:

- **Observed condition:** Điều gì đã quan sát được?
- **Expected control:** Hệ thống/quy trình đáng lẽ phải bảo vệ điều gì?
- **Gap:** Khoảng cách giữa thực tế và mục tiêu?
- **Failure mode:** Cách gap có thể dẫn đến impact?
- **Evidence:** Nguồn nào hỗ trợ?
- **Scope/confidence:** Phạm vi và giới hạn?
- **Risk:** Điều gì có thể xảy ra nếu không thay đổi?

### 4.2. Ví dụ finding

**Evidence:** Trong incident, queue age tăng từ 30 giây lên 14 phút. Alert hiện tại chỉ page khi worker process down; worker vẫn healthy nhưng throughput thấp. Dashboard không có queue age theo priority.

**Finding:** Detection hiện tại theo dõi process availability nhưng không phát hiện backlog làm chậm business transaction. Worker có thể tiếp tục trả health check thành công trong khi user journey đã suy giảm.

**Risk:** Incident kéo dài trước khi được nhận diện; backlog có thể hết hạn hoặc gây vi phạm SLA.

**Control objective:** Phát hiện sớm khi tuổi message vượt ngưỡng theo priority và đưa cảnh báo tới owner có khả năng hành động.

### 4.3. Không phóng đại finding

Nếu chỉ quan sát một incident ở một region, không kết luận toàn bộ fleet đều có lỗi. Nếu chưa kiểm tra alert routing, không kết luận paging system không hoạt động. Ghi giới hạn và đề xuất investigation bổ sung nếu cần.

### 4.4. Một incident có thể có nhiều findings

Một failure có thể liên quan:
- Trigger kỹ thuật.
- Kiến trúc và dependency.
- Detection gap.
- Response coordination.
- Recovery/rollback.
- Data reconciliation.
- Customer communication.

Không ép tất cả findings vào một action duy nhất. Tách action theo control objective và owner.

## 5. Chuyển finding thành control objective

Control objective mô tả trạng thái mà tổ chức muốn bảo đảm, không khóa sẵn một giải pháp.

Ví dụ:

| Finding | Control objective |
|---|---|
| Promotion tiếp tục khi runtime config chưa đồng nhất | Promotion chỉ tiếp tục khi effective state đạt điều kiện an toàn |
| Retry khuếch đại provider latency | Retry có budget, backoff, jitter và circuit protection theo dependency |
| Giao dịch UNKNOWN không tạo alert | Phát hiện và route các business outcome chưa xác định tới owner |
| Rollback phụ thuộc schema compatibility không rõ | Mỗi release có compatibility contract và recovery path đã kiểm chứng |
| Alert không có action owner | Mỗi alert actionable có route, owner, runbook và escalation |
| Người trực phải nhớ bước containment | Guardrail hoặc automation giảm phụ thuộc vào trí nhớ |
| Incident update thiếu nhịp | Có owner, audience và cadence cập nhật theo severity |
| Evidence dễ mất sau incident | Có quy trình snapshot/provenance theo retention và quyền truy cập |

Control objective cần đo được hoặc quan sát được. “Tăng độ tin cậy” quá rộng; “không promotion khi cohort còn instance lệch config revision” rõ hơn.

## 6. Chọn biện pháp theo cơ chế giảm rủi ro

Không có một loại action phù hợp mọi finding. Chọn biện pháp theo failure mode và nơi control có thể ngăn, phát hiện hoặc giới hạn tác động.

### 6.1. Thay đổi kiến trúc hoặc thiết kế

Dùng khi failure mode bắt nguồn từ coupling, single point of failure, thiếu isolation hoặc thiết kế không hỗ trợ recovery.

Ví dụ:
- Tách queue theo priority để backlog của tác vụ nền không chặn giao dịch trọng yếu.
- Thêm bulkhead để dependency chậm không chiếm hết connection pool.
- Thiết kế idempotency cho side effect có thể retry.
- Dùng schema expand/contract để hỗ trợ rollout và rollback.
- Cô lập blast radius theo tenant hoặc region.

### 6.2. Guardrail và automation

Dùng khi quy trình có bước lặp lại, dễ sai hoặc phụ thuộc trí nhớ.

Ví dụ:
- Pre-deploy validation cho schema compatibility.
- Promotion gate theo runtime state.
- Automated rollback/pause khi canary SLI vượt guardrail.
- Policy-as-code chặn destructive operation ngoài scope.
- Kiểm tra quyền và expiry cho break-glass access.
- Tự động lưu decision/change metadata vào incident record.

### 6.3. Detection và observability

Dùng khi incident có thể xảy ra nhưng tín hiệu không được phát hiện hoặc không đến đúng người.

Ví dụ:
- Business SLI theo user journey.
- Alert cho queue age, UNKNOWN transaction và invariant violation.
- Phân đoạn theo tenant, region, release và client version.
- Synthetic transaction có đối soát kết quả.
- Alert runbook link và routing tới owner.

### 6.4. Runbook và response process

Dùng khi người phản ứng thiếu hướng dẫn, authority hoặc coordination.

Ví dụ:
- Thêm decision tree cho pause/rollback/fix-forward.
- Ghi rõ ai có quyền declare và escalation fallback.
- Tạo checklist xác nhận service và data recovery.
- Thêm handoff template và communication cadence.
- Diễn tập một failure mode với người trực.

### 6.5. Training và coaching

Training phù hợp khi kỹ năng hoặc kiến thức thực sự là khoảng trống và có cách chứng minh năng lực sau học.

Ví dụ:
- Thực hành đọc transaction state và quyết định khi nào không được replay.
- Diễn tập Incident Command với role handoff.
- Học cách phân biệt event time, ingestion time và effective state.
- Thực hành viết customer update khi root cause chưa rõ.

Training ít hiệu quả nếu hệ thống không cung cấp công cụ, quyền hạn hoặc guardrail cần thiết. Không dùng đào tạo để bù cho thiết kế nguy hiểm có thể tự động ngăn chặn.

### 6.6. Governance và ownership

Dùng khi control không có owner, review cadence hoặc cơ chế risk acceptance.

Ví dụ:
- Chỉ định service owner cho alert và runbook.
- Đặt review expiry cho exception.
- Yêu cầu risk acceptance có người có thẩm quyền.
- Đưa action quá hạn critical vào reliability review.

## 7. Chọn tầng kiểm soát phù hợp

Ưu tiên biện pháp làm cho failure khó xảy ra hoặc tác động bị giới hạn, sau đó bổ sung detection và hướng dẫn phản ứng. Đây là định hướng thiết kế, không phải quy tắc cứng: một detection/response control tốt có thể cần thiết khi prevention không khả thi.

| Tầng kiểm soát | Câu hỏi | Ví dụ |
|---|---|---|
| **Prevent** | Có thể ngăn failure mode trước khi xảy ra? | Schema validation, permission guard, idempotency |
| **Constrain** | Nếu xảy ra, có thể giới hạn blast radius? | Canary, bulkhead, tenant isolation |
| **Detect** | Có thể nhận biết sớm? | Business SLI, invariant alert |
| **Respond** | Có thể giảm impact nhanh? | Pause automation, safe fallback, runbook |
| **Recover** | Có thể phục hồi và xác minh? | Reconciliation, tested restore, rollback plan |
| **Learn** | Có thể phát hiện control yếu trước lần sau? | Drill, action review, recurrence analysis |

Một action có thể cải thiện nhiều tầng, nhưng phải nêu rõ cơ chế chính và cách kiểm chứng.

## 8. Viết action item có thể thực hiện và kiểm chứng

### 8.1. Các trường bắt buộc

Một action item tối thiểu gồm:

1. **Title:** Tên hành động ngắn, chỉ rõ thay đổi.
2. **Evidence/finding link:** Nguồn và finding liên quan.
3. **Risk/control objective:** Rủi ro cần giảm và trạng thái mong muốn.
4. **Deliverable:** Sản phẩm hoặc thay đổi cụ thể sẽ bàn giao.
5. **Owner:** Một người chịu trách nhiệm cuối cùng.
6. **Priority:** Mức ưu tiên và rationale.
7. **Due date:** Ngày hoàn tất hoặc checkpoint.
8. **Dependencies:** Team, system, approval hoặc prerequisite.
9. **Acceptance criteria:** Điều kiện để xác nhận deliverable hoàn tất.
10. **Effectiveness test:** Cách kiểm chứng control giảm rủi ro trong điều kiện liên quan.
11. **Residual risk:** Phần rủi ro còn lại và người chấp nhận nếu cần.

### 8.2. Mẫu câu viết

“[Owner] sẽ [thay đổi cụ thể] tại [scope/system] để [control objective], dựa trên [evidence/finding]. Hoàn tất trước [date]. Acceptance: [test/observable output]. Effectiveness: [failure-mode test hoặc operational evidence].”

### 8.3. Một owner chịu trách nhiệm

Có thể nhiều team cùng thực hiện, nhưng action cần một accountable owner điều phối:
- Theo dõi tiến độ.
- Kéo dependency.
- Báo blocker.
- Bảo đảm acceptance/effectiveness test.
- Đề xuất thay đổi scope khi cần.
- Cập nhật risk nếu deadline trượt.

“Platform team” hoặc “mọi người” không phải owner đủ rõ.

### 8.4. Deliverable phải nhìn thấy được

Ví dụ deliverable:
- Guardrail đã triển khai và test.
- Alert rule cùng routing và runbook.
- Schema compatibility contract.
- Reconciliation job có audit và idempotency.
- Incident role/authority matrix đã phê duyệt.
- Drill report với pass/fail và remediation.
- Dashboard có metric definition và owner.

“Cải thiện quy trình” không mô tả được thứ cần bàn giao.

## 9. Phân biệt acceptance criteria và effectiveness criteria

Đây là hai câu hỏi khác nhau.

### 9.1. Acceptance criteria: thay đổi có được làm đúng không?

Ví dụ với alert queue age:
- Metric được tính theo message age và priority.
- Threshold và evaluation window được review.
- Alert route tới queue owner.
- Runbook link mở được và có bước xử lý.
- Test alert gửi thành công tới paging destination.

Acceptance xác nhận deliverable đáp ứng yêu cầu kỹ thuật.

### 9.2. Effectiveness criteria: rủi ro có thực sự giảm không?

- Khi backlog tăng nhưng worker vẫn healthy, alert có page trong thời gian mục tiêu không?
- Người trực có xác định đúng queue và thực hiện mitigation theo runbook không?
- Detection có đến trước khi business SLA bị vi phạm không?
- Alert có false positive quá cao khiến người trực bỏ qua không?

Effectiveness cần kiểm tra trong failure mode thực tế, diễn tập hoặc dữ liệu vận hành phù hợp.

### 9.3. Ví dụ đầy đủ

**Action:** Thêm alert queue age theo priority và route tới Queue On-call.

**Acceptance:**
- Metric có labels priority/service.
- Test tạo message quá threshold làm alert fire.
- Paging route và runbook link được xác nhận.

**Effectiveness:**
- Trong controlled backlog drill, alert page trong vòng 2 phút từ khi threshold duy trì.
- Queue owner xác định đúng queue và áp dụng mitigation.
- Không phát sinh false positive vượt ngưỡng đã thống nhất trong thời gian quan sát.
- Alert được review sau một chu kỳ vận hành đủ đại diện.

## 10. Viết lại action yếu thành action tốt

| Action yếu | Vấn đề | Action cụ thể hơn |
|---|---|---|
| Cẩn thận hơn khi deploy | Phụ thuộc trí nhớ, không có control | Thêm pre-promotion gate xác minh runtime revision và schema compatibility |
| Tăng monitoring | Không nêu tín hiệu, threshold, owner | Thêm business SLI cho transaction UNKNOWN, page Payment On-call và test bằng synthetic transaction |
| Cải thiện retry | Không nêu failure mode | Đặt retry budget, exponential backoff, jitter và circuit breaker theo dependency; test với latency injection |
| Phối hợp tốt hơn | Không có cơ chế phối hợp | Chỉ định IC/Technical Lead/Scribe, workstream owner và update cadence trong incident template |
| Đào tạo on-call | Không nêu năng lực cần đạt | Tổ chức drill để responder phân biệt committed/pending/unknown và chứng minh không replay mù |
| Viết lại runbook | Không nêu nội dung hay kết quả | Thêm decision tree pause/rollback/fix-forward, preconditions, stop condition và verify step |
| Kiểm tra backup thường xuyên | Không có tiêu chí restore | Chạy restore drill, đo RTO/RPO và xác minh dữ liệu bằng integrity checks |
| Bảo đảm alert hoạt động | Không có end-to-end test | Kiểm thử signal → rule → route → page → acknowledgement → action owner |

Một action tốt làm rõ cơ chế kiểm soát và bằng chứng kiểm tra. Nếu chỉ thêm tính từ như “chủ động”, “cẩn thận”, “thường xuyên” hoặc “tốt hơn”, action thường vẫn chưa đủ cụ thể.
## 11. Ưu tiên action theo risk reduction

Không thể triển khai mọi action cùng lúc. Ưu tiên cần phản ánh mức rủi ro còn lại, khả năng failure tái diễn, blast radius và độ khẩn cấp. Số lượng ticket hoặc độ dễ làm không phải tiêu chí duy nhất.

### 11.1. Các chiều ưu tiên

- **Impact:** mức thiệt hại với user, business, data hoặc security nếu failure tái diễn.
- **Likelihood/exposure:** tần suất, xu hướng, số lần đã gặp và mức độ đang phơi nhiễm.
- **Blast radius:** số service, tenant, region hoặc hành trình có thể bị ảnh hưởng.
- **Control weakness:** mức thiếu hoặc không hiệu quả của prevention/detection/recovery control.
- **Time sensitivity:** rủi ro tăng theo thời gian, deadline bên ngoài hoặc release sắp tới.
- **Risk reduction:** mức giảm rủi ro dự kiến khi action hoàn tất.
- **Effort/dependency:** thời gian, năng lực và prerequisite cần thiết.
- **Confidence:** độ chắc chắn của finding và giả định về hiệu quả action.

### 11.2. Ma trận ưu tiên tham khảo

| Mức | Khi nào dùng | Cách xử lý |
|---|---|---|
| **P0 / Critical** | Rủi ro nghiêm trọng còn đang mở; data/security exposure hoặc failure mode có thể gây impact lớn ngay | Containment hoặc control tạm thời ngay; owner và executive escalation; deadline ngắn theo policy |
| **P1 / High** | Failure mode có blast radius lớn, đã xảy ra hoặc control thiết yếu đang thiếu | Đưa vào kế hoạch ưu tiên gần nhất; theo dõi thường xuyên |
| **P2 / Medium** | Rủi ro đáng kể nhưng có workaround/guardrail hiện tại | Lên roadmap có owner và due date |
| **P3 / Low** | Cải tiến hữu ích, risk nhỏ hoặc tối ưu vận hành | Gom vào backlog và review định kỳ |

Tên và số P0–P3 chỉ minh họa. Dùng priority taxonomy của tổ chức và không tự gán thời hạn SLA.

### 11.3. Không cộng điểm máy móc

Một action có thể có score thấp theo likelihood nhưng vẫn phải ưu tiên cao nếu impact tiềm năng là catastrophic hoặc policy yêu cầu. Dùng ma trận để hỗ trợ thảo luận, không thay thế professional judgement và risk governance.

### 11.4. Ưu tiên control tạm thời khi giải pháp dài hạn cần thời gian

Ví dụ:
- Tắt promotion path có nguy cơ trong khi xây guardrail lâu dài.
- Thêm manual verification có owner và expiry trong khi triển khai automated check.
- Hạn chế concurrency trong khi thay đổi kiến trúc.
- Tăng reconciliation frequency trong khi sửa transaction state machine.

Control tạm thời phải có owner, review date, điều kiện gỡ và risk nếu kéo dài. Không để workaround trở thành trạng thái vĩnh viễn không được quản lý.

## 12. Xem xét dependencies và sequencing

Action thường liên quan nhiều team hoặc phải theo thứ tự.

### 12.1. Phân loại dependency

- **Technical:** API, schema, platform capability, data migration.
- **Operational:** roster, on-call routing, runbook ownership.
- **Security/compliance:** approval, threat review, data access.
- **Vendor:** provider feature, contract hoặc support.
- **Organizational:** staffing, budget, product decision.
- **Validation:** test environment, traffic replay, drill window.

### 12.2. Ghi dependency có thể hành động

Không ghi “phụ thuộc Platform”. Ghi:
- Team/owner cụ thể.
- Deliverable cần nhận.
- Ngày cần.
- Action bị ảnh hưởng nếu trễ.
- Fallback nếu dependency không sẵn sàng.

### 12.3. Sequencing

Ví dụ triển khai retry protection:
1. Xác định dependency contract và retry semantics.
2. Đo baseline retry/latency và business outcome.
3. Thiết kế retry budget, backoff, jitter và idempotency.
4. Thử nghiệm ở test/staging.
5. Canary theo dependency/tenant.
6. Kiểm tra side effects và SLI.
7. Mở rộng theo guardrail.
8. Chạy failure drill và cập nhật runbook.

Không triển khai một bước khi prerequisite an toàn chưa đạt.

### 12.4. Xử lý xung đột giữa action

Nếu hai action thay đổi cùng một control hoặc có thể làm mất hiệu lực của nhau:
- Chỉ định một integration owner.
- Xác định thứ tự và interface.
- Gộp acceptance/effectiveness tests nếu hợp lý.
- Ghi rõ action nào thay thế action nào.
- Đóng action cũ bằng lý do và liên kết tới action mới.

## 13. Deadline, deferral và risk acceptance

### 13.1. Due date cần có lý do

Deadline nên phản ánh:
- Risk exposure trong thời gian chờ.
- Release/change window sắp tới.
- Dependency và capacity.
- Nghĩa vụ policy/compliance.
- Thời gian cần để kiểm thử và chứng minh hiệu quả.

Ngày hoàn thành không nên chỉ là một con số được chọn để làm ticket trông có vẻ quản lý tốt.

### 13.2. Khi action bị blocked

Ghi:
- Blocker cụ thể.
- Owner xử lý blocker.
- Risk tiếp tục tồn tại.
- Control tạm thời đang bảo vệ.
- Ngày review lại.
- Escalation nếu blocker vượt ngưỡng.

“Blocked” không phải trạng thái kết thúc trách nhiệm.

### 13.3. Khi cần defer

Deferral cần có:
- Lý do và evidence.
- Risk còn lại.
- Người có thẩm quyền chấp nhận.
- Control bù hoặc workaround.
- Expiry/review date.
- Điều kiện khiến action phải được ưu tiên lại.

### 13.4. Risk acceptance không phải action đã hoàn thành

Nếu tổ chức chấp nhận risk:
- Ghi risk statement và scope.
- Ghi người có thẩm quyền và ngày chấp nhận.
- Ghi lý do, lựa chọn thay thế và residual impact.
- Đặt expiry hoặc review cadence.
- Theo dõi thay đổi exposure.

Không đổi status thành Verified/Closed chỉ vì một người đã đồng ý chấp nhận risk. Trạng thái cần phản ánh governance outcome thực tế.

## 14. Triển khai action an toàn

### 14.1. Xác định change boundary

Trước khi triển khai, action owner xác nhận:
- Service/environment/region/cohort bị thay đổi.
- Thành phần và cấu hình liên quan.
- Người phê duyệt và người thực hiện.
- Change window và rollback/recovery path.
- Metrics/logs dùng để quan sát.
- Điều kiện dừng.
- Stakeholder cần thông báo.

### 14.2. Kiểm thử trước khi mở rộng

Tùy loại action, dùng:
- Unit/integration/contract test.
- Static policy/config validation.
- Staging hoặc pre-production.
- Canary và progressive delivery.
- Fault injection/chaos test trong phạm vi được phê duyệt.
- Restore/reconciliation drill.
- Tabletop hoặc simulation cho process change.

### 14.3. Xác minh sau triển khai

Kiểm tra:
- Đúng version/config/flag đã effective.
- Control được kích hoạt trên đúng scope.
- Alert route và owner hoạt động.
- Không có unintended side effect.
- Audit trail và evidence được lưu.
- Acceptance criteria đã đạt.
- Effectiveness test đã được lên lịch hoặc thực hiện.

### 14.4. Rollback action cũng phải được quản lý

Nếu action làm tăng risk:
- Dừng rollout theo stop condition.
- Khôi phục trạng thái an toàn đã xác định.
- Giữ evidence về lỗi của action.
- Cập nhật finding và action plan.
- Không đánh dấu action thành công chỉ vì code đã merge.

## 15. Thiết kế effectiveness test

### 15.1. Test đúng failure mode

Nếu finding liên quan queue backlog, test phải tạo backlog hoặc mô phỏng throughput giảm. Nếu finding liên quan config propagation, test phải tạo trạng thái instance lệch revision. Một test chỉ xác nhận code path chạy không chứng minh control ngăn failure mode.

### 15.2. Các loại effectiveness evidence

- **Negative test:** điều kiện nguy hiểm xuất hiện thì control chặn.
- **Positive test:** điều kiện hợp lệ thì hệ thống vẫn hoạt động.
- **Fault injection:** dependency/latency/error được mô phỏng trong phạm vi an toàn.
- **Operational drill:** người trực nhận alert và thực hiện runbook.
- **Production telemetry:** control hoạt động trên traffic thật theo thời gian.
- **Audit review:** exception, bypass và override được ghi nhận.
- **Recurrence trend:** failure mode có giảm về tần suất hoặc impact không?

### 15.3. Xác định baseline và target

Ghi:
- Baseline trước action.
- Target hoặc threshold.
- Khoảng đo.
- Population/cohort.
- Nguồn dữ liệu.
- Cách tính.
- Known limitations.

Ví dụ:
- Baseline: p95 queue age 12 phút trước khi alert phát.
- Target: alert page trong 2 phút sau khi threshold liên tục vượt 5 phút.
- Test: tạo backlog có kiểm soát, kiểm tra signal → rule → route → page.
- Production check: review các lần backlog thật trong 30 ngày và false-positive rate.

Target cần phù hợp risk và SLO, không chọn chỉ để dễ đạt.

### 15.4. Tránh nhầm correlation với effectiveness

Nếu sau action không có incident mới trong 30 ngày, điều đó chưa tự chứng minh action hiệu quả; có thể failure mode không xuất hiện. Kết hợp test chủ động, operational telemetry và recurrence data.

### 15.5. Kiểm tra side effects

Action có thể giảm một rủi ro nhưng tăng rủi ro khác:
- Retry giảm nhưng request bị drop sớm.
- Alert tăng nhưng paging fatigue tăng.
- Canary chặt hơn nhưng rollout bị kẹt.
- Access restriction tốt hơn nhưng emergency access bị chậm.
- Queue isolation bảo vệ payment nhưng tạo starvation ở priority thấp.

Effectiveness review phải xem cả mục tiêu và side effects.

## 16. Quản lý action lifecycle

### 16.1. Trạng thái tham khảo

| Status | Ý nghĩa |
|---|---|
| **Proposed** | Đề xuất đang được xem xét |
| **Accepted** | Có owner, scope và priority được thống nhất |
| **In progress** | Đang triển khai |
| **Blocked** | Có blocker được ghi và có owner xử lý |
| **Implemented** | Deliverable đã triển khai, chưa đủ evidence hiệu quả |
| **Verified** | Acceptance/effectiveness evidence đạt theo tiêu chí |
| **Deferred** | Có quyết định defer và risk acceptance phù hợp |
| **Rejected** | Không thực hiện, có rationale và người phê duyệt |
| **Superseded** | Được thay thế bởi action khác có liên kết |
| **Closed** | Governance và evidence yêu cầu đã hoàn tất |

Tên trạng thái có thể khác giữa các công cụ. Quan trọng là phân biệt code merged, deployed, effective và verified.

### 16.2. Không đóng chỉ vì ticket Done

Trước khi đóng, hỏi:
- Deliverable có đúng scope?
- Acceptance test có bằng chứng?
- Effectiveness test có chạy?
- Residual risk còn lại?
- Runbook/alert/owner đã cập nhật?
- Exception/temporary control có expiry?
- Evidence link có thể truy vết?

### 16.3. Reopen action

Mở lại khi:
- Effectiveness test fail.
- Control bị bypass hoặc không hoạt động.
- Failure mode tái diễn.
- Scope triển khai thiếu.
- Metric/target được phát hiện sai.
- Side effect mới làm risk tăng.

Reopen là một phần bình thường của learning loop, không phải dấu hiệu cần che giấu.

## 17. Theo dõi action ở cấp hệ thống

### 17.1. Không chỉ đếm ticket

Số action hoàn thành không nói lên rủi ro đã giảm. Theo dõi:
- Tỷ lệ action có evidence/finding link.
- Tỷ lệ có accountable owner và due date.
- Tỷ lệ có acceptance criteria.
- Tỷ lệ có effectiveness test.
- Action overdue theo mức priority.
- Thời gian từ finding tới verified.
- Số action reopen.
- Recurrence và impact của failure mode liên quan.
- Exception/risk acceptance quá hạn.
- Side effects từ control mới.

### 17.2. Xem xu hướng theo failure mode

Gom findings theo chủ đề:
- Deployment/config propagation.
- Dependency/retry/capacity.
- Data integrity/reconciliation.
- Detection/paging.
- Access/security.
- Incident command/handoff.
- Recovery/restore.
- Customer communication.

Nếu nhiều service cùng gặp một pattern, có thể cần platform-level action hoặc engineering standard.

### 17.3. Reliability review

Ở buổi review định kỳ:
- Xem P0/P1 còn mở.
- Kiểm tra action blocked/deferred.
- Đánh giá risk acceptance sắp hết hạn.
- Xem action đã implemented nhưng chưa verified.
- Kiểm tra recurrence và effectiveness signals.
- Quyết định escalation hoặc đổi priority.
- Ghi quyết định và owner tiếp theo.

## 18. Ví dụ chi tiết: từ retry storm tới action đã xác minh

### 18.1. Evidence

- Provider p99 latency tăng từ 400 ms lên 2,8 s.
- Retry count tăng 5,5 lần trong 6 phút.
- Connection pool đạt 95% capacity.
- Checkout success giảm 11% ở region A.
- 63 transaction ở trạng thái UNKNOWN.
- Alert hiện tại chỉ theo dõi process health và HTTP 5xx.

### 18.2. Findings

1. Retry policy không có budget theo dependency và làm tăng tải khi provider chậm.
2. Process health alert không phát hiện business degradation hoặc transaction UNKNOWN.
3. Runbook không chỉ rõ khi nào pause replay và ai xác nhận transaction state.

### 18.3. Control objectives

- Giới hạn số retry và tổng retry load theo dependency.
- Phát hiện business outcome UNKNOWN và route tới Payment On-call.
- Ngăn replay cho tới khi transaction state được xác minh.
- Cung cấp decision path và authority rõ cho responder.

### 18.4. Action set

| Action | Owner | Priority | Acceptance | Effectiveness |
|---|---|---|---|---|
| Thêm retry budget, backoff, jitter và circuit breaker theo provider | Payment Engineering | P1 | Integration tests xác nhận retry cap và circuit transitions | Latency injection không tạo retry amplification vượt budget |
| Thêm alert cho UNKNOWN transaction age/count | SRE | P1 | Test signal và paging route | Controlled unknown-state drill page đúng owner trước SLA |
| Thêm replay guard khi chưa reconcile | Data Platform | P1 | Test chặn replay với trạng thái UNKNOWN | Drill chứng minh không phát sinh duplicate side effect |
| Cập nhật runbook pause/reconcile/resume | Payment Operations | P2 | Tabletop đạt các decision checkpoints | On-call drill hoàn thành đúng flow và không replay mù |

### 18.5. Theo dõi sau triển khai

- Ghi baseline và target cho retry rate, queue age, transaction UNKNOWN.
- Chạy fault injection trong môi trường được phê duyệt.
- Triển khai canary và quan sát side effects.
- Kiểm tra alert routing và response time.
- Review transaction reconciliation.
- Đóng từng action theo evidence riêng; không gộp toàn bộ thành một ticket Done.

## 19. Mẫu action register

~~~yaml
postmortem_actions:
  - id: ACT-042
    title: "Block promotion when runtime config is inconsistent"
    incident_id: INC-EXAMPLE-2026
    finding_id: FIND-03
    evidence:
      - EV-DEPLOY-12
      - EV-RUNTIME-08
    risk: "Mixed config can expose users to incompatible behavior"
    control_objective: "Promotion requires verified effective state"
    deliverable: "Pre-promotion runtime revision gate"
    owner: platform_owner
    priority: P1
    due_date: "2026-12-15"
    dependencies:
      - runtime-inventory-api
      - release-pipeline-owner
    acceptance_criteria:
      - "Gate blocks when any required instance is on an unexpected revision"
      - "Gate permits promotion when the configured threshold is met"
      - "Exception is auditable and time-bounded"
    effectiveness_test:
      - "Drill with delayed config propagation"
      - "Verify no promotion passes while the guard condition is false"
    status: accepted
    residual_risk: "Emergency override remains available under approved policy"
    risk_acceptance:
      owner: null
      expires_at: null
    evidence_of_completion: []
    next_review: "2026-12-08"
~~~

Schema chỉ minh họa. Chuyển field và status sang action tracker của tổ chức; không để null owner hoặc risk acceptance trôi nổi khi action thực sự cần người chịu trách nhiệm.

## 20. Mẫu action brief cho người thực hiện

~~~text
POSTMORTEM ACTION BRIEF

Action ID / title:
Incident and finding:
Evidence references:
Failure mode:
Risk if unchanged:
Control objective:
Scope / affected services:
Deliverable:
Accountable owner:
Contributors:
Priority and rationale:
Due date / checkpoints:
Dependencies:
Implementation plan:
Acceptance criteria:
Effectiveness test:
Baseline / target:
Side effects to monitor:
Rollback / stop condition:
Residual risk:
Risk acceptance authority / expiry:
Evidence links:
Status:
Next review:
~~~

Action owner cần hiểu vì sao hành động tồn tại và failure mode nào nó xử lý. Nếu người nhận chỉ nhìn thấy một ticket kỹ thuật mà không biết evidence và risk, họ khó chọn đúng trade-off khi scope hoặc implementation thay đổi.

## 21. Mẫu review action trước khi chấp nhận

Trước khi chuyển Proposed sang Accepted, facilitator/service owner có thể dùng câu hỏi:

1. Evidence có nguồn và scope rõ không?
2. Finding có mô tả failure mode hoặc control gap không?
3. Risk có đủ cụ thể để ưu tiên không?
4. Control objective có đo hoặc quan sát được không?
5. Action có tác động đúng cơ chế gây rủi ro không?
6. Có biện pháp mạnh hơn hoặc ít side effect hơn?
7. Deliverable có thể kiểm tra?
8. Có một accountable owner?
9. Priority và due date có rationale?
10. Dependencies và approval đã được nhận diện?
11. Acceptance criteria có test được?
12. Effectiveness test có đại diện failure mode?
13. Residual risk và exception có owner/expiry?
14. Có thể triển khai an toàn và quan sát side effects?
15. Có liên kết tới runbook, alert hoặc training cần cập nhật?

Nếu câu trả lời còn thiếu, action có thể ở Proposed hoặc cần thêm investigation. Không chấp nhận một action chỉ để làm postmortem trông có nhiều đầu việc.

## 22. Runbook: chuyển finding thành action đã xác minh

~~~text
RUNBOOK — Evidence-based post-incident actions

TRIGGER
  A finding, control gap, recurring failure mode or near miss has been reviewed.

1. VALIDATE THE FINDING
   - Confirm evidence, scope, timestamp and confidence.
   - Separate fact, hypothesis and unknown.
   - Describe the failure mode and current control gap.

2. DEFINE RISK
   - State user/business/data/security consequence.
   - Estimate exposure and blast radius.
   - Record residual risk if no action is taken.

3. SET CONTROL OBJECTIVE
   - Describe the observable safe state.
   - Avoid choosing a tool before understanding the objective.

4. SELECT INTERVENTION
   - Consider architecture, guardrail, detection, response,
     recovery, governance and training.
   - Compare risk reduction, side effects and effort.

5. CREATE ACTION ITEM
   - Write deliverable, owner, priority, due date and dependencies.
   - Add acceptance and effectiveness criteria.
   - Record risk acceptance and expiry where relevant.

6. APPROVE AND PLAN
   - Confirm authority and change controls.
   - Set implementation checkpoints and stop conditions.
   - Identify temporary compensating controls.

7. IMPLEMENT AND ACCEPT
   - Test in a suitable environment.
   - Verify correct scope and effective state.
   - Capture deployment and acceptance evidence.

8. TEST EFFECTIVENESS
   - Reproduce or simulate the failure mode safely.
   - Check primary risk reduction and side effects.
   - Compare against baseline and target.

9. TRACK AND REASSESS
   - Update status, blockers, risk and dependencies.
   - Reopen or redesign when effectiveness fails.
   - Escalate overdue critical actions.

10. CLOSE WITH EVIDENCE
    - Link acceptance/effectiveness results.
    - Record residual risk and owner.
    - Update runbook, alerts, standards and training.
    - Review recurrence and control performance.
~~~

Runbook này là khung hướng dẫn; quy trình change, security, risk acceptance và approval chính thức của tổ chức vẫn được áp dụng.

## 23. Diễn tập workshop: action phải giải quyết đúng failure mode

### 23.1. Tám lượt tabletop

**Lượt 1 — Action chung chung:** Finding là config propagation không đồng nhất. Nhóm đề xuất “nhắc mọi người kiểm tra kỹ”. Người học phải chuyển thành control objective và gate có test.

**Lượt 2 — Alert thiếu business signal:** HTTP success xanh nhưng transaction UNKNOWN tăng. Nhóm phải chọn metric, owner, routing và effectiveness drill.

**Lượt 3 — Retry storm:** Provider latency tăng và retry khuếch đại. Nhóm phải xác định retry budget, idempotency, circuit protection và fault-injection test.

**Lượt 4 — Training thay cho guardrail:** Một lệnh destructive được phép chạy trên namespace sai. Người học phải đánh giá policy-as-code/permission boundary trước khi đề xuất đào tạo.

**Lượt 5 — Action không có owner:** Ticket ghi “Platform/SRE sẽ xử lý”. Người học phải chọn một accountable owner và phân contributor.

**Lượt 6 — Acceptance đạt, effectiveness fail:** Alert unit test pass nhưng paging route không gửi tới on-call. Người học phải giữ action ở trạng thái chưa Verified và mở follow-up.

**Lượt 7 — Action bị defer:** Dependency vendor chưa sẵn sàng, risk còn mở. Người học phải ghi compensating control, authority, expiry và review date.

**Lượt 8 — Failure mode tái diễn:** Action đã Closed nhưng incident cùng pattern xảy ra. Người học phải reopen, xem lại test coverage và kiểm tra control có bị bypass không.

### 23.2. Diễn tập thực hành

- Cung cấp incident finding có source, scope và confidence.
- Đưa ra ba action đề xuất, trong đó hai action chỉ là khẩu hiệu.
- Yêu cầu viết control objective trước khi chọn solution.
- Tạo action register với owner, due date và dependency.
- Viết acceptance criteria và effectiveness test riêng.
- Chạy một test mô phỏng failure mode.
- Đưa vào một side effect để nhóm xem xét.
- Yêu cầu quyết định Verified, Blocked, Deferred hay Reopened dựa trên evidence.

### 23.3. Tiêu chí đạt

| Năng lực | Bằng chứng |
|---|---|
| Evidence linkage | Action trỏ tới evidence/finding có nguồn |
| Risk definition | Nêu rõ failure mode và impact |
| Control objective | Mô tả safe state quan sát được |
| Intervention | Chọn biện pháp đúng cơ chế |
| Ownership | Một accountable owner |
| Delivery | Deliverable, priority, due date và dependency rõ |
| Acceptance | Có test xác nhận triển khai đúng |
| Effectiveness | Có test trong failure mode liên quan |
| Governance | Blocker/deferral/risk acceptance có authority và expiry |
| Follow-through | Đóng/reopen theo evidence và recurrence |

### 23.4. Câu hỏi debrief

- Action nào chỉ yêu cầu con người cẩn thận hơn?
- Có finding nào chưa đủ evidence?
- Control objective có được định nghĩa trước giải pháp?
- Acceptance có bị nhầm với effectiveness?
- Ai là accountable owner?
- Rủi ro nào còn tồn tại trong thời gian defer?
- Bằng chứng nào khiến nhóm tự tin đóng action?
- Điều gì sẽ khiến action cần được mở lại?

## 24. Bài tập áp dụng có lời giải

### Bài A — “Cẩn thận hơn khi deploy”

Incident cho thấy 8% instance chưa nhận config mới nhưng promotion đã tiếp tục.

**Câu hỏi:** Viết lại action.

**Gợi ý:** Thêm gate xác minh effective config revision trong cohort trước promotion; chặn khi revision mismatch; test với propagation delay; owner là Release/Platform Owner.

### Bài B — “Tăng monitoring”

HTTP 200 không giảm nhưng ledger có 40 giao dịch UNKNOWN.

**Câu hỏi:** Action cần đo điều gì?

**Gợi ý:** Business invariant cho transaction UNKNOWN theo age/count và scope; route tới Payment On-call; controlled drill xác nhận page và runbook action.

### Bài C — “Đào tạo on-call”

Responder replay giao dịch chưa xác minh vì runbook không nói rõ trạng thái UNKNOWN.

**Câu hỏi:** Chỉ training có đủ?

**Gợi ý:** Cần state machine rõ, replay guard, reconciliation source of truth và runbook. Training/drill bổ sung để kiểm tra năng lực xử lý.

### Bài D — “Cải thiện retry”

Retry tăng 6 lần khi provider latency cao.

**Câu hỏi:** Viết control objective và test.

**Gợi ý:** Giới hạn retry amplification theo dependency; đặt retry budget/backoff/jitter/circuit breaker; fault injection xác nhận retry không vượt budget và idempotency bảo vệ side effect.

### Bài E — “Cải thiện phối hợp”

Incident có ba nhóm thay đổi production không biết hành động của nhau.

**Câu hỏi:** Action cụ thể?

**Gợi ý:** Thiết lập IC/Technical Lead/Scribe, change ledger chung, owner cho workstream và action approval. Drill mô phỏng hai change cạnh tranh để kiểm tra coordination.

### Bài F — Owner là cả team

Action “SRE/Platform bổ sung alert” không có cá nhân chịu trách nhiệm.

**Câu hỏi:** Sửa thế nào?

**Gợi ý:** Chỉ định một accountable owner; nêu contributors và dependency riêng. Owner chịu trách nhiệm delivery và effectiveness evidence.

### Bài G — Ticket đã merged

Code alert đã merge nhưng chưa test paging route.

**Câu hỏi:** Trạng thái?

**Gợi ý:** Implemented, chưa Verified. Acceptance cần end-to-end signal → rule → route → page → acknowledgement.

### Bài H — Không có incident tái diễn

Sau action 30 ngày chưa có incident tương tự.

**Câu hỏi:** Có thể kết luận action hiệu quả?

**Gợi ý:** Chưa đủ. Chạy controlled failure-mode test hoặc drill, xem telemetry và xác nhận exposure/population.

### Bài I — Action P1 bị blocked bởi vendor

Vendor chưa hỗ trợ API cần thiết trong 3 tháng.

**Câu hỏi:** Cần ghi gì?

**Gợi ý:** Blocker, vendor owner, risk còn lại, compensating control, risk acceptance authority/expiry, review checkpoint và fallback option.

### Bài J — Risk accepted

Service owner chấp nhận tiếp tục dùng manual approval trong 6 tháng.

**Câu hỏi:** Có đóng action?

**Gợi ý:** Chỉ đóng theo trạng thái risk accepted nếu governance cho phép; ghi approver, rationale, scope, compensating control và expiry. Không ghi Verified.

### Bài K — Một action giải quyết nhiều findings

Alert mới có thể xử lý queue backlog và transaction delay.

**Câu hỏi:** Có nên gộp?

**Gợi ý:** Có thể gộp nếu cùng control, owner và effectiveness test; giữ traceability tới từng finding và tránh làm mất các acceptance criteria riêng.

### Bài L — Action tạo side effect

Circuit breaker giảm provider load nhưng làm request fail-fast tăng.

**Câu hỏi:** Đánh giá effectiveness ra sao?

**Gợi ý:** Xem cả retry/provider load và user success/latency; điều chỉnh threshold/fallback. Không tuyên bố thành công chỉ vì một metric tốt lên.

### Bài M — Finding có confidence thấp

Một responder nhớ rằng alert không tới nhưng paging audit không còn.

**Câu hỏi:** Có thể tạo action P1?

**Gợi ý:** Có thể tạo investigation action để xác minh routing/retention; ghi confidence thấp và tránh kết luận chắc chắn. Nếu risk lớn, áp dụng kiểm tra tạm thời có scope.

### Bài N — Action không có deadline

“Trong tương lai sẽ cải thiện restore drill.”

**Câu hỏi:** Viết lại?

**Gợi ý:** Chỉ định Restore Owner, service scope, ngày diễn tập, RTO/RPO target, integrity checks, evidence report và review date.

### Bài O — Action cũ đã superseded

Một platform-level guardrail thay thế ba action service-level.

**Câu hỏi:** Xử lý action cũ?

**Gợi ý:** Đánh dấu Superseded, liên kết action thay thế, chứng minh scope bao phủ và giữ lại risk/evidence liên quan.

### Bài P — Failure mode tái diễn sau Verified

Incident mới cho thấy gate đã bị bypass bằng emergency override không có expiry.

**Câu hỏi:** Làm gì?

**Gợi ý:** Reopen hoặc tạo action mới liên kết finding; kiểm tra audit, override policy, owner và expiry; test cả normal path và emergency path.

### Bài Q — Action chỉ có acceptance test

Unit test pass nhưng chưa thử với delayed dependency.

**Câu hỏi:** Có thể đóng?

**Gợi ý:** Chưa Verified về effectiveness. Bổ sung failure-mode test phù hợp và kiểm tra side effects.

### Bài R — Không có nguồn cho recommendation

Nhóm đề xuất “chuyển sang database mới” nhưng postmortem không có evidence về database failure.

**Câu hỏi:** Tiếp nhận action?

**Gợi ý:** Yêu cầu finding/evidence và control objective trước. Có thể mở investigation hoặc architecture assessment, nhưng không gán recommendation thành action bắt buộc nếu chưa có căn cứ.

## 25. Những sai lầm thường gặp khi quản lý action

| Sai lầm | Vì sao không hiệu quả | Cách làm phù hợp |
|---|---|---|
| “Cẩn thận hơn” | Không thay đổi control hoặc môi trường làm việc | Tự động hóa guardrail và giảm phụ thuộc vào trí nhớ |
| “Tăng monitoring” | Không xác định signal, threshold, owner hoặc action | Định nghĩa SLI/alert, route, runbook và test |
| Chọn giải pháp trước khi hiểu finding | Có thể xử lý symptom sai hoặc tạo side effect | Viết evidence, failure mode và control objective trước |
| Một action cho mọi findings | Owner và tiêu chí quá rộng | Tách theo control objective và traceability |
| Không có accountable owner | Không ai chịu trách nhiệm cuối cùng | Chỉ định một owner và contributors |
| Due date tùy ý | Không phản ánh risk hoặc dependency | Ghi rationale, checkpoint và escalation |
| Chỉ có acceptance test | Biết code hoạt động nhưng chưa biết risk giảm | Bổ sung effectiveness test trong failure mode |
| Đóng khi ticket Done | Status công cụ không chứng minh control effective | Yêu cầu evidence và residual-risk review |
| Training thay cho thiết kế an toàn | Lỗi lặp lại khi con người chịu tải cao | Ưu tiên guardrail, safe default và automation |
| Defer không expiry | Workaround trở thành rủi ro vĩnh viễn | Ghi approver, compensating control và review date |
| Risk acceptance không có authority | Không có trách nhiệm governance rõ | Chỉ người có thẩm quyền mới được chấp nhận risk |
| Đo action bằng số ticket | Tạo nhiều activity nhưng không giảm failure | Đo risk reduction, control effectiveness và recurrence |
| Không kiểm tra side effect | Một rủi ro giảm nhưng rủi ro khác tăng | Theo dõi cả target và unintended outcomes |
| Không reopen khi failure tái diễn | Bỏ qua bằng chứng control yếu | Reopen, cập nhật finding và thiết kế lại test |

## 26. Checklist: action có gắn với evidence và đã được xác minh chưa?

### 26.1. Trước khi chấp nhận action

- [ ] Finding có evidence, nguồn, scope và confidence.
- [ ] Failure mode và risk được mô tả cụ thể.
- [ ] Control objective có thể quan sát hoặc đo lường.
- [ ] Biện pháp được chọn phù hợp cơ chế gây rủi ro.
- [ ] Đã xem xét prevention, constrain, detect, respond và recover.
- [ ] Action có deliverable nhìn thấy được.
- [ ] Có một accountable owner.
- [ ] Priority và due date có rationale.
- [ ] Dependencies, approvals và sequencing đã rõ.
- [ ] Acceptance criteria có thể kiểm thử.
- [ ] Effectiveness test đại diện failure mode.
- [ ] Residual risk và side effects được ghi.

### 26.2. Trong khi triển khai

- [ ] Scope và change boundary rõ.
- [ ] Test phù hợp được thực hiện trước rollout.
- [ ] Stop/rollback condition được xác định.
- [ ] Effective state được xác minh sau triển khai.
- [ ] Alert, routing, runbook và owner hoạt động end-to-end.
- [ ] Evidence triển khai và test được lưu.
- [ ] Blocker có owner và escalation.
- [ ] Deferral/risk acceptance có authority và expiry.

### 26.3. Trước khi đóng action

- [ ] Deliverable đúng scope và acceptance đạt.
- [ ] Effectiveness test đã chạy hoặc có kế hoạch theo dõi được phê duyệt.
- [ ] Side effects đã được xem xét.
- [ ] Baseline và target được so sánh.
- [ ] Residual risk có owner và cách quản lý.
- [ ] Runbook/alert/standard/training được cập nhật nếu cần.
- [ ] Evidence link có thể truy vết.
- [ ] Status phản ánh đúng Implemented, Verified, Deferred hoặc Risk Accepted.
- [ ] Có điều kiện reopen nếu failure mode tái diễn.

Năm câu hỏi nhanh trước khi đóng:

> **Action này xử lý finding và evidence nào?**
> **Control nào thực sự thay đổi và failure mode nào được bao phủ?**
> **Acceptance đã đạt và effectiveness đã được kiểm tra ra sao?**
> **Rủi ro hoặc side effect nào vẫn còn, ai sở hữu?**
> **Bằng chứng nào đủ để người review độc lập xác nhận action đã có tác dụng?**

## 27. Kết luận thực hành

Một postmortem không tạo ra giá trị chỉ vì nhóm đã xác định được nhiều bài học hoặc mở nhiều ticket. Giá trị xuất hiện khi từng finding được nối với evidence, failure mode và risk; khi control objective mô tả trạng thái an toàn cần đạt; và khi action có deliverable, owner, priority, deadline cùng tiêu chí xác minh.

Hãy viết action để thay đổi điều kiện khiến failure có thể xảy ra, tăng khả năng phát hiện, giới hạn blast radius hoặc làm recovery đáng tin cậy hơn. Dùng training khi có khoảng trống năng lực thực sự, đồng thời cải thiện công cụ, quyền hạn và safe defaults để người trực có thể làm đúng trong điều kiện áp lực. Không biến “cẩn thận hơn” thành control duy nhất.

Acceptance test chứng minh deliverable được triển khai đúng. Effectiveness test chứng minh control xử lý failure mode liên quan và không tạo side effect không chấp nhận được. Action chỉ nên được Verified/Closed khi evidence đủ, residual risk có owner và trạng thái governance phản ánh đúng thực tế. Nếu test fail hoặc incident tái diễn, hãy mở lại action và học từ bằng chứng mới.

**Hành động tốt không yêu cầu con người nhớ phải cẩn thận hơn; nó làm cho hệ thống an toàn hơn, tín hiệu rõ hơn và quyết định đúng dễ thực hiện hơn.**
