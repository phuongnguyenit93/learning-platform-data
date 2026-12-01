# Tinh chỉnh danh sách kiểm tra từ sự cố và kết quả diễn tập

Danh sách kiểm tra vận hành thường được tạo khi thiết kế dịch vụ hoặc chuẩn bị đưa dịch vụ vào production. Sau khi dịch vụ chạy thật, sự cố, near miss, thay đổi kiến trúc và kết quả diễn tập sẽ cho thấy những giả định ban đầu nào không còn đúng, bước nào khó thực hiện, bằng chứng nào không thể tìm thấy và điều kiện thất bại nào chưa được kiểm tra. Nếu các phát hiện này chỉ nằm trong postmortem hoặc biên bản diễn tập mà không quay lại checklist, cùng một khoảng trống có thể lặp lại ở lần triển khai hoặc phục hồi tiếp theo.

**Tinh chỉnh checklist từ sự cố và kết quả diễn tập** là quy trình chuyển các phát hiện có bằng chứng thành thay đổi cụ thể, có owner, tiêu chí chấp nhận, phiên bản và lịch kiểm tra trong danh sách kiểm tra vận hành hoặc readiness. Mục tiêu là làm cho checklist phản ánh cách dịch vụ thực sự hoạt động, giúp phát hiện sớm điều kiện chưa sẵn sàng và hỗ trợ người thực hiện đưa ra quyết định nhất quán.

Một phát hiện không tự động trở thành một dòng checklist. Trước tiên cần xác minh điều gì đã xảy ra, nguyên nhân hoặc điều kiện góp phần, phạm vi ảnh hưởng, bằng chứng và bài học có thể áp dụng. Sau đó xác định checklist có thể ngăn, phát hiện, giảm tác động hay hướng dẫn phản ứng đối với vấn đề đó. Nếu phát hiện cần sửa kiến trúc, công cụ hoặc quy trình, checklist chỉ có thể xác nhận kết quả sau remediation; nó không thay thế công việc xử lý nguyên nhân gốc.

Trong Operational Readiness Review (ORR), nhóm cần chứng minh checklist hiện hành đã được cập nhật từ các sự cố và diễn tập có liên quan, các mục mới có tiêu chí pass/fail kiểm chứng được, thay đổi đã được review và người thực hiện có thể sử dụng phiên bản đúng. Số lượng mục checklist tăng lên không phải bằng chứng cải tiến. Một checklist tốt phải giúp phát hiện đúng rủi ro, tránh bước thừa, chỉ rõ evidence và dẫn đến hành động có trách nhiệm.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, cải tiến checklist tạo vòng phản hồi giữa vận hành thực tế và đánh giá readiness. Các phát hiện về ownership, SLI/SLO, capacity, dependency, backup, security, alerting, incident response và handover cần được chuyển thành tiêu chí phù hợp với từng dịch vụ và được kiểm tra lại sau khi thay đổi.

## 1. Mục tiêu của việc tinh chỉnh checklist

Quy trình cải tiến cần đạt các mục tiêu:
- Chuyển bài học từ incident, near miss và exercise thành thay đổi có thể thực hiện.
- Bảo đảm checklist phản ánh kiến trúc, dependency, quy trình và mức rủi ro hiện tại.
- Bổ sung các kiểm tra còn thiếu có thể phát hiện hoặc giảm sự cố lặp lại.
- Sửa câu hỏi mơ hồ, không có evidence hoặc không có tiêu chí pass/fail.
- Loại bỏ mục trùng lặp, lỗi thời hoặc không còn áp dụng.
- Làm rõ owner, người xác minh và authority chấp nhận ngoại lệ.
- Liên kết checklist item với runbook, control, SLO và evidence source.
- Kiểm tra thay đổi bằng scenario hoặc exercise phù hợp.
- Theo dõi hiệu quả sau khi checklist được sử dụng.
- Duy trì lịch sử phiên bản và lý do thay đổi.

Một thay đổi chỉ được xem là cải tiến khi nó làm tăng khả năng phát hiện, ngăn ngừa, ứng phó hoặc xác minh readiness mà không tạo thêm độ phức tạp không cần thiết.

## 2. Checklist là công cụ quyết định

Checklist hỗ trợ người đánh giá xác nhận điều kiện quan trọng một cách nhất quán. Nó không thay thế judgment chuyên môn, risk assessment hoặc bằng chứng kỹ thuật.

Một mục checklist tốt cần trả lời:
- Điều kiện nào phải được xác minh?
- Vì sao điều kiện đó quan trọng?
- Áp dụng cho service, environment hoặc recovery scenario nào?
- Ai thực hiện và ai xác minh?
- Evidence nào chứng minh kết quả?
- Pass/fail được xác định thế nào?
- Nếu fail thì hành động tiếp theo là gì?
- Có cần exception hoặc risk acceptance không?
- Khi nào cần kiểm tra lại?

Nếu mục chỉ yêu cầu đánh dấu Yes/No mà không chỉ ra evidence, người đánh giá có thể tick theo cảm tính. Nếu mục quá dài và gộp nhiều điều kiện độc lập, một phần có thể fail nhưng kết quả tổng vẫn bị đánh dấu pass.

## 3. Nguồn phát hiện cần đưa vào vòng cải tiến

Không chỉ lấy action item từ postmortem. Nguồn đầu vào có thể gồm:
- Major incident và incident mức thấp.
- Near miss hoặc sự kiện được containment trước khi gây impact.
- On-call handover và support ticket.
- Alert không phát, phát trễ hoặc không actionable.
- Recovery, backup restore và failover exercise.
- Game day, chaos experiment và resilience test.
- Security exercise, vulnerability assessment và access review.
- Capacity test, load test và performance regression.
- Deployment, migration và rollback.
- Vendor outage hoặc dependency degradation.
- Customer complaint và business continuity test.
- ORR finding, audit finding và control assessment.
- Các lần checklist bị trả lại hoặc có mục không thể xác minh.
- Feedback của người thực hiện và người nhận bàn giao.

Mỗi nguồn có độ tin cậy và mục tiêu khác nhau. Kết quả chaos experiment trong test environment không tự chứng minh production behavior; một ticket chưa được xác minh không nên được coi là root cause đã xác nhận.

## 4. Phân biệt incident, near miss, exercise finding và observation

| Loại phát hiện | Đặc điểm | Cách sử dụng |
|---|---|---|
| Incident finding | Điều kiện đã góp phần gây impact thực tế | Ưu tiên phân tích nguyên nhân và phạm vi tái diễn |
| Near miss | Điều kiện có thể gây impact nhưng được chặn hoặc tình cờ không xảy ra | Tìm lỗ hổng phòng ngừa và yếu tố may mắn |
| Exercise finding | Kịch bản kiểm thử phát hiện điểm yếu trong điều kiện đã định | Xác minh độ đại diện và giới hạn của bài tập |
| Audit/control finding | Không đáp ứng yêu cầu hoặc thiếu bằng chứng | Mapping với control objective và authority |
| Operational observation | Bất tiện, chậm hoặc khó thực hiện nhưng chưa có risk rõ | Xác minh impact trước khi thay đổi |
| Improvement idea | Đề xuất chưa có bằng chứng đầy đủ | Đưa vào backlog để thử nghiệm hoặc đánh giá |

Không đánh đồng mọi finding với incident. Near miss thường có giá trị vì cho thấy một lớp kiểm soát đã ngăn sự cố nhưng lớp đó có thể không luôn hoạt động.

## 5. Thu thập dữ liệu sau incident

Đầu vào từ incident nên gồm:
- Incident ID và severity.
- Service, environment, region và release.
- Thời điểm bắt đầu, phát hiện, containment và phục hồi.
- User/business impact và blast radius.
- Timeline và các quyết định quan trọng.
- Alert, metric, log, trace và audit evidence.
- Dependency và thay đổi gần thời điểm xảy ra.
- Runbook/checklist đã dùng và phiên bản.
- Bước nào thành công, thất bại, bị bỏ qua hoặc không thể thực hiện.
- Các giả thuyết đã xác nhận và chưa xác nhận.
- Recovery action và kết quả.
- Action item, owner và due date.
- Các giới hạn dữ liệu hoặc uncertainty.

Không chỉ đọc phần executive summary. Cần xem timeline và evidence đủ để xác định checklist nào có thể đã giúp phát hiện sớm hơn hoặc giảm impact.

## 6. Thu thập dữ liệu sau diễn tập

Exercise report cần ghi:
- Mục tiêu và giả thuyết của bài tập.
- Scenario, scope và failure mode.
- Environment, topology và version.
- Preconditions và assumptions.
- Người tham gia và vai trò.
- Injects hoặc sự kiện mô phỏng.
- Expected behavior.
- Observed behavior.
- Timestamp từng bước.
- Evidence và telemetry.
- Điểm dừng hoặc safety control.
- Kết quả đạt/không đạt/không kết luận được.
- Các sai lệch so với production.
- Limitations của exercise.
- Action item và retest criteria.

Một exercise không chạm đến dependency thật có thể không phát hiện lỗi tích hợp; một tabletop không đo được thời gian thao tác thực tế. Ghi giới hạn này để không phóng đại kết quả.

## 7. Chuẩn hóa finding trước khi phân tích

Mỗi finding nên có cấu trúc thống nhất:

| Trường | Ý nghĩa |
|---|---|
| Finding ID | Định danh duy nhất |
| Source reference | Incident, exercise, audit hoặc ticket |
| Service/scope | Phạm vi áp dụng |
| Scenario | Điều kiện hoặc sự kiện đã xảy ra |
| Expected behavior | Kết quả mong đợi |
| Observed behavior | Kết quả thực tế |
| Evidence | Log, metric, trace, timeline hoặc record |
| Impact | Hậu quả hoặc risk exposure |
| Contributing factors | Các yếu tố góp phần |
| Confidence | Mức chắc chắn của kết luận |
| Checklist reference | Mục hiện tại có liên quan |
| Proposed change | Thay đổi đề xuất |
| Owner | Người chịu trách nhiệm |
| Status | Trạng thái xử lý |

Finding cần tách observation khỏi hypothesis. Nếu nguyên nhân chưa xác định, ghi unknown hoặc under investigation thay vì biến giả thuyết thành sự thật.

## 8. Phân biệt symptom, cause và systemic factor

Một sự cố có thể có nhiều lớp nguyên nhân:
- Symptom: điều người dùng hoặc monitoring nhìn thấy.
- Trigger: sự kiện khởi phát.
- Direct cause: điều kiện trực tiếp làm lỗi xảy ra.
- Contributing factor: yếu tố làm khả năng hoặc tác động tăng lên.
- Systemic factor: vấn đề trong thiết kế, tổ chức, quy trình hoặc kiểm soát khiến lỗi có thể tồn tại.
- Detection gap: điều kiện làm nhóm phát hiện chậm hoặc không phát hiện.
- Recovery gap: điều kiện làm phục hồi chậm hoặc không an toàn.

Checklist thường có thể cải thiện detection, preparation và response. Nếu systemic factor là thiếu capacity, quyền ownership không rõ hoặc kiến trúc không có isolation, chỉ thêm câu hỏi vào checklist không giải quyết được nguyên nhân.

## 9. Xác định checklist hiện tại có vai trò gì

Trước khi tạo mục mới, tìm đúng vị trí logic trong checklist được quản lý:
- Prevention/readiness gate.
- Ownership và support coverage.
- Architecture và dependency.
- Capacity/performance.
- Observability và alerting.
- Security và access.
- Backup, restore và continuity.
- Incident response.
- Data integrity và migration.
- Handover và operational support.
- Recovery validation.
- Continuous improvement.

Xác định mục hiện có đã bao phủ vấn đề chưa. Có thể cần sửa tiêu chí, thêm evidence, thay owner hoặc làm rõ scope thay vì thêm một dòng mới.

## 10. Phân loại nguyên nhân checklist không phát hiện được vấn đề

Các dạng gap thường gặp:

| Loại gap | Dấu hiệu | Hướng cải tiến |
|---|---|---|
| Missing check | Không có mục kiểm tra điều kiện đó | Bổ sung item nếu có giá trị |
| Ambiguous check | Câu hỏi có nhiều cách hiểu | Viết lại điều kiện và evidence |
| Weak acceptance | Có kiểm tra nhưng không có ngưỡng/pass criteria | Định nghĩa measurable result |
| Evidence gap | Không biết lấy bằng chứng ở đâu | Liên kết source và query |
| Ownership gap | Không rõ ai thực hiện/xác minh | Gán accountable owner |
| Coverage gap | Chỉ kiểm tra một environment/path | Mở rộng scope phù hợp |
| Execution gap | Có mục nhưng bị bỏ qua | Cải thiện workflow, automation hoặc accountability |
| Tooling gap | Không thể thực hiện do công cụ thiếu | Tạo remediation cho tooling |
| Knowledge gap | Người thực hiện không hiểu cách làm | Bổ sung hướng dẫn và exercise |
| Governance gap | Ngoại lệ không có authority hoặc expiry | Bổ sung approval và review |
| Staleness gap | Mục không còn khớp kiến trúc | Review và version hóa |

Phân loại đúng giúp chọn giải pháp. Nếu người thực hiện không có quyền query log, thêm câu hỏi "đã xem log chưa?" sẽ không khắc phục được access gap.

## 11. Từ finding đến checklist change

Một finding chỉ nên dẫn đến checklist change khi có liên kết rõ:
1. Xác định risk hoặc readiness objective.
2. Chỉ ra bằng chứng của vấn đề.
3. Xác định checklist hiện tại thiếu hoặc yếu ở đâu.
4. Nêu thay đổi đề xuất.
5. Xác định ai sẽ thực hiện và bằng chứng nào được tạo.
6. Xác định tiêu chí pass/fail.
7. Đánh giá chi phí và side effect.
8. Kiểm tra có mục hiện tại trùng lặp không.
9. Chọn service scope và applicability.
10. Xác định cách test thay đổi.
11. Review và approve.
12. Phát hành phiên bản mới và thông báo người dùng.

Không chuyển nguyên văn mọi action item từ postmortem thành checklist. Action item có thể là sửa code, tăng capacity, thay alert, đào tạo hoặc thay đổi hợp đồng; chỉ một phần trong số đó thuộc checklist.

## 12. Viết checklist item có thể kiểm chứng

Một item tốt nên có cấu trúc:

**Điều kiện cần xác minh + phạm vi + tiêu chí chấp nhận + evidence + owner + hành động khi fail.**

Ví dụ yếu:
- "Đã kiểm tra backup chưa?"

Ví dụ tốt hơn:
- "Xác minh bản backup gần nhất của datastore production hoàn tất trong cửa sổ mục tiêu, catalog có thể truy xuất từ recovery role và restore test gần nhất đạt tiêu chí consistency; đính kèm backup reference, restore report và ngày kiểm tra. Nếu thiếu bằng chứng hoặc restore test fail, đánh dấu fail và chuyển cho backup owner."

Một item không nhất thiết phải dài. Có thể dùng field có cấu trúc hoặc link đến hướng dẫn chi tiết. Điều quan trọng là người thực hiện hiểu cùng một cách và người review có thể xác minh kết quả.

## 13. Tách một mục quá rộng thành các assertion độc lập

Một câu hỏi như "Monitoring, alerting và on-call đã sẵn sàng chưa?" gộp nhiều điều kiện:
- Metrics được thu thập.
- Logs và traces có correlation.
- Alert rule được bật.
- Notification đến đúng on-call.
- Runbook liên kết đúng.
- Người trực có quyền truy cập.
- Alert đã được diễn tập.

Nếu một phần fail, kết quả tổng không cho biết gap ở đâu. Tách thành assertion độc lập, nhưng giữ liên kết nhóm để người đánh giá hiểu mục tiêu tổng thể. Không tách đến mức tạo hàng chục mục vụn không có giá trị quyết định.

## 14. Định nghĩa pass, fail, not applicable và inconclusive

Trạng thái cần có nghĩa thống nhất:
- **Pass:** có evidence đủ và đáp ứng tiêu chí.
- **Fail:** evidence cho thấy điều kiện không đáp ứng.
- **Not applicable:** item không áp dụng theo rule được ghi rõ và có người xác nhận.
- **Inconclusive:** không đủ dữ liệu hoặc test không thể kết luận.
- **Pending:** chưa thực hiện hoặc đang chờ dependency.
- **Exception accepted:** có risk acceptance hợp lệ, phạm vi và expiry rõ.

Không gộp inconclusive vào pass. Không chọn not applicable chỉ vì người thực hiện không biết cách kiểm tra. Exception accepted không có nghĩa control đã pass; phải giữ trạng thái riêng để người ra quyết định nhìn thấy residual risk.

## 15. Xác định applicability theo service và scenario

Checklist chung cần có điều kiện áp dụng. Ví dụ:
- Database-specific item chỉ áp dụng nếu service có datastore tương ứng.
- Multi-region failover item áp dụng khi kiến trúc có region dự phòng.
- Payment reconciliation item áp dụng với luồng giao dịch tài chính.
- Vendor escalation item áp dụng với dependency bên ngoài.
- Data retention item áp dụng theo loại dữ liệu và nghĩa vụ.

Applicability phải dựa trên architecture/service metadata đã xác minh. Không đánh dấu N/A chỉ vì một hạng mục khó thực hiện. Nếu item không áp dụng, ghi lý do và evidence hoặc reference hỗ trợ.

## 16. Liên kết checklist với control objective và risk

Mỗi item nên tham chiếu mục tiêu kiểm soát hoặc risk scenario mà nó hỗ trợ:
- Prevent unauthorized access.
- Detect service degradation.
- Preserve data integrity.
- Recover within agreed RTO/RPO.
- Maintain sufficient capacity.
- Ensure on-call response.
- Validate business journey after recovery.
- Preserve auditability.
- Protect critical dependencies.

Liên kết này giúp đánh giá tác động khi item bị xóa hoặc thay đổi. Nếu một item hỗ trợ nhiều objective, ghi rõ. Nếu không có mục tiêu hoặc risk liên quan, xem xét item có thực sự cần thiết không.

## 17. Ưu tiên finding theo rủi ro và khả năng tái diễn

Không phải finding nào cũng cần thay đổi checklist ngay. Ưu tiên theo:
- Business impact.
- Severity và blast radius.
- Likelihood/tần suất tái diễn.
- Khả năng phát hiện sớm.
- Khả năng phục hồi.
- Số service hoặc team bị ảnh hưởng.
- Mức độ thiếu control.
- Độ tin cậy của evidence.
- Thời gian tồn tại của gap.
- Chi phí và độ phức tạp của remediation.

Có thể dùng risk matrix đã được tổ chức phê duyệt. Không tạo điểm số giả chính xác từ dữ liệu yếu. Với impact nghiêm trọng nhưng confidence thấp, cần điều tra thêm hoặc áp dụng biện pháp thận trọng.

## 18. Phân biệt local fix và systemic improvement

Một finding có thể chỉ ảnh hưởng một service hoặc phản ánh vấn đề lặp lại trong nhiều dịch vụ.

- Local fix: cập nhật checklist hoặc runbook riêng của service.
- Pattern fix: tạo một item hoặc hướng dẫn dùng chung cho nhóm service tương tự.
- Systemic improvement: sửa platform, template, tooling, governance hoặc quy trình tổ chức.
- Preventive change: thay đổi thiết kế để loại bỏ nguyên nhân.
- Detective change: cải thiện telemetry và alert.
- Response change: cải thiện runbook, escalation hoặc quyền.
- Recovery change: cải thiện backup, restore, failover hoặc reconciliation.

Không giải quyết systemic problem bằng cách bắt từng team tự tick thêm một mục. Nếu platform thiếu metric chuẩn, cần remediation ở platform owner và checklist chỉ xác nhận metric có sẵn.

## 19. Dùng incident pattern và recurrence

Một incident đơn lẻ có thể do điều kiện hiếm, nhưng một pattern lặp lại cho thấy gap hệ thống.

Tìm:
- Cùng symptom ở nhiều release.
- Cùng dependency gây lỗi ở nhiều service.
- Cùng bước runbook bị bỏ qua.
- Cùng loại alert không actionable.
- Cùng access gap trong nhiều ca trực.
- Cùng dữ liệu thiếu sau restore.
- Cùng thao tác thủ công gây sai lệch.
- Cùng exception quá hạn.
- Cùng failure mode xuất hiện trong exercise.

Gom finding theo pattern nhưng giữ link đến incident gốc. Không gộp các sự kiện khác nguyên nhân chỉ vì cùng tên alert.

## 20. Học từ near miss và success path

Chỉ phân tích thất bại sẽ bỏ lỡ những yếu tố đã giúp hệ thống tránh impact:
- Alert phát hiện đúng và đúng người nhận.
- Operator dùng runbook để containment.
- Redundancy hấp thụ lỗi.
- Idempotency ngăn duplicate.
- Feature flag giới hạn blast radius.
- Business workaround duy trì dịch vụ.
- Manual check phát hiện sai lệch trước khi deploy.

Tìm hiểu điều kiện nào giúp thành công và liệu nó có thể lặp lại. Đừng mặc định thành công là do quy trình hoàn hảo; có thể chỉ là may mắn hoặc tải thấp. Checklist nên củng cố yếu tố đáng tin cậy và làm rõ giới hạn.

## 21. Chuyển exercise result thành cải tiến

Sau exercise:
1. So sánh expected với observed behavior.
2. Đo thời gian từng bước.
3. Xác định bước không thể thực hiện.
4. Ghi quyền, công cụ hoặc dependency còn thiếu.
5. Xác định test có đại diện production không.
6. Kiểm tra runbook và checklist đã được sử dụng đúng version.
7. Phân loại finding.
8. Đề xuất checklist, tooling, training hoặc architecture change.
9. Gán owner và due date.
10. Lên kế hoạch retest scenario.

Exercise có thể thất bại vì bài tập chưa được thiết kế đúng. Trước khi sửa checklist, xác minh inject có hợp lý, test harness hoạt động và người tham gia có đủ thông tin cần thiết.

## 22. Kiểm tra chất lượng evidence trước khi cập nhật

Evidence nên được đánh giá theo:
- Relevance: liên quan đến finding.
- Provenance: nguồn và người tạo rõ.
- Freshness: đúng thời điểm và version.
- Completeness: đủ scope và context.
- Integrity: có thể tin cậy.
- Reproducibility: có thể tìm hoặc chạy lại.
- Independence: không chỉ dựa vào một nguồn có thể cùng lỗi.
- Limitations: sampling, missing data hoặc assumption được ghi.

Một screenshot từ dashboard có thể chứng minh trạng thái tại một thời điểm nhưng không đủ để kết luận alert đã luôn hoạt động. Một lời kể trong debrief có thể tạo giả thuyết nhưng cần đối chiếu timeline/log khi có thể.

## 23. Đánh giá chất lượng root cause và action item

Trước khi thay checklist, xem:
- Root cause đã được xác nhận hay chỉ là hypothesis?
- Có contributing factors bị bỏ qua không?
- Action item xử lý nguyên nhân hay chỉ symptom?
- Action có thể đo được không?
- Có owner và due date không?
- Có acceptance criteria và evidence không?
- Có phụ thuộc team/vendor khác không?
- Có side effect hoặc risk mới không?
- Có thể retest bằng scenario nào?
- Ai xác nhận action hoàn tất?

Một action item như "nhắc team cẩn thận hơn" không đủ cụ thể. Nếu vấn đề do thao tác dễ nhầm, hãy xem xét guardrail, automation, permission, validation hoặc runbook design.

## 24. Quản lý action backlog

Action từ incident và exercise nên được theo dõi trong backlog có cấu trúc:
- Action ID và source finding.
- Service và phạm vi.
- Risk/priority.
- Loại hành động.
- Owner và accountable lead.
- Due date.
- Dependency.
- Status.
- Acceptance criteria.
- Evidence of completion.
- Retest requirement.
- Residual risk nếu quá hạn.

Trạng thái có thể gồm proposed, triaged, approved, in progress, blocked, implemented, verified và closed. Không đóng action chỉ vì code/config đã merge; cần xác minh outcome nếu action nhằm sửa behavior vận hành.

## 25. Thiết kế checklist có cấu trúc và metadata

Một item có thể có các field:

| Field | Mục đích |
|---|---|
| Item ID | Định danh ổn định |
| Title/question | Điều kiện cần xác minh |
| Objective/risk ref | Mục tiêu hoặc risk liên quan |
| Applicability | Điều kiện áp dụng |
| Required evidence | Bằng chứng bắt buộc |
| Acceptance criteria | Pass/fail |
| Owner | Người thực hiện |
| Reviewer | Người xác minh |
| Failure action | Hành động khi fail |
| Exception path | Cách xử lý ngoại lệ |
| Source finding | Incident/exercise reference |
| Version introduced | Phiên bản thêm/sửa |
| Review trigger | Khi nào phải xem lại |

Giữ ID ổn định khi sửa wording nếu mục vẫn giữ cùng ý nghĩa. Nếu mục thay đổi objective hoặc phạm vi đáng kể, tạo version hoặc ID mới theo governance để không phá lịch sử audit.

## 26. Không biến checklist thành bản sao runbook

Checklist trả lời "đã xác minh điều kiện chưa?". Runbook hướng dẫn "thực hiện chẩn đoán hoặc phản ứng như thế nào?". Evidence record cho biết "kết quả thực tế là gì?".

Giữ nội dung phân vai:
- Checklist: câu hỏi, tiêu chí, evidence và trạng thái.
- Runbook: trigger, steps, decision point, stop condition và recovery.
- Policy: yêu cầu bắt buộc và authority.
- Evidence: kết quả quan sát, test hoặc approval.
- Backlog: công việc remediation.

Có thể liên kết qua ID và URL. Không chép hàng chục bước runbook vào checklist vì sẽ khó duy trì và dễ lệch phiên bản.

## 27. Kiểm soát checklist quá dài và checklist fatigue

Checklist quá dài có thể làm người thực hiện tick theo thói quen. Dấu hiệu:
- Nhiều mục không áp dụng.
- Câu hỏi trùng lặp.
- Không có evidence.
- Mọi mục đều cùng mức ưu tiên.
- Người thực hiện không hiểu mục tiêu.
- Checklist không thay đổi dù kiến trúc đã đổi.
- Thời gian hoàn thành tăng nhưng chất lượng không tăng.

Cải tiến:
- Nhóm theo stage và risk.
- Dùng applicability rules.
- Gộp item trùng mục tiêu.
- Tách assertion độc lập khi cần.
- Đưa hướng dẫn chi tiết sang runbook.
- Tự động thu evidence có thể tự động hóa.
- Giữ human review cho quyết định cần judgment.
- Định kỳ đo thời gian và lỗi bỏ sót.

Không xóa mục quan trọng chỉ để giảm thời gian. Mọi thay đổi phải đánh giá risk coverage.

## 28. Tự động hóa kiểm tra có thể đo được

Có thể tự động thu thập:
- Deployment version.
- Backup freshness.
- Alert rule enabled state.
- Monitoring heartbeat.
- Certificate expiry.
- Resource utilization.
- Queue age và backlog.
- Access policy/configuration drift.
- Link availability.
- Test result và restore report reference.

Automation cần:
- Nguồn dữ liệu xác định.
- Permission tối thiểu.
- Timestamp và freshness.
- Error/no-data handling.
- Versioned rule.
- Audit log.
- Owner.
- Manual fallback khi nguồn lỗi.

Không tự động đánh dấu pass khi API trả rỗng hoặc nguồn dữ liệu unavailable. No data phải thành inconclusive hoặc fail theo policy. Tự động hóa thu thập evidence không tự động thay thế risk acceptance.

## 29. Review impact của checklist change

Trước khi approve thay đổi, đánh giá:
- Có tạo duplicate với item hiện tại không?
- Có làm mất coverage của risk khác không?
- Có tăng quyền hoặc thu thập dữ liệu nhạy cảm không?
- Có tạo tải hoặc side effect trong production không?
- Có ảnh hưởng thời gian release/handover không?
- Có phụ thuộc tool/vendor mới không?
- Có thay đổi trách nhiệm hoặc approval không?
- Có yêu cầu training không?
- Có thể áp dụng cho service nào?
- Có cần sửa runbook, dashboard hoặc template liên quan?

Một mục mới có thể vô tình yêu cầu người vận hành query dữ liệu nhạy cảm hoặc chạy command thay đổi production. Cần review security, privacy và safety trước khi phát hành.

## 30. Review và phê duyệt thay đổi

Vai trò có thể gồm:
- Finding owner: cung cấp bối cảnh và evidence.
- Checklist maintainer: đề xuất wording và cấu trúc.
- Service owner: xác nhận applicability và trách nhiệm.
- SRE/operations reviewer: xác nhận thực thi được.
- Security/data owner: review khi liên quan.
- Risk owner: xác nhận mức rủi ro.
- Governance/quality owner: phê duyệt chuẩn chung.
- Change authority: phê duyệt khi thay đổi ảnh hưởng quy trình chính thức.

Không phải mọi sửa lỗi chính tả cần approval cấp cao. Nhưng thay đổi acceptance criteria, risk gate, security requirement hoặc authority cần review đúng cấp.

## 31. Versioning và changelog

Mỗi phiên bản checklist cần ghi:
- Version identifier.
- Effective date.
- Owner.
- Reviewer/approver.
- Summary of changes.
- Reason/source finding.
- Affected service types.
- Items added/modified/removed.
- Migration guidance.
- Training requirement.
- Superseded version.

Changelog nên giải thích vì sao thay đổi. Ví dụ: "Thêm assertion oldest-message-age và evidence từ consumer lag sau incident INC-2041" hữu ích hơn "Cập nhật queue section".

Không ghi đè lịch sử phiên bản đã dùng trong ORR hoặc audit. Giữ bản cũ để tái dựng quyết định ở thời điểm đó.

## 32. Quản lý thay đổi checklist theo phạm vi

Có thể có:
- Enterprise baseline checklist.
- Platform/service-family checklist.
- Service-specific checklist.
- Release/change checklist.
- Recovery/DR checklist.
- Incident readiness checklist.

Xác định quan hệ kế thừa và thứ tự ưu tiên. Service-specific item có thể bổ sung baseline nhưng không được âm thầm làm yếu yêu cầu bắt buộc. Nếu có exception, phải qua risk governance.

Không copy một checklist riêng thành nhiều bản không đồng bộ. Dùng template, reference hoặc inheritance mechanism nếu công cụ hỗ trợ.

## 33. Phát hành và truyền thông phiên bản mới

Khi phát hành:
- Công bố version và effective date.
- Nêu các item thay đổi và lý do.
- Xác định service/role bị ảnh hưởng.
- Cập nhật catalog và link chính thức.
- Archive hoặc đánh dấu bản cũ.
- Thông báo owner, on-call và reviewer.
- Cập nhật runbook/tooling liên quan.
- Tổ chức walkthrough khi thay đổi đáng kể.
- Ghi nhận acknowledgment nếu policy yêu cầu.
- Xác minh người dùng đang mở bản hiện hành.

Không để một team tiếp tục dùng bản cũ từ file đính kèm hoặc bookmark không có version. Trang landing cần dẫn đến bản hiện hành.

## 34. Retest để chứng minh cải tiến có hiệu lực

Một checklist change cần được kiểm tra bằng scenario liên quan:
- Re-run test case đã phát hiện gap.
- Thực hiện negative test.
- Kiểm tra evidence có thể thu thập.
- Đo thời gian thực hiện.
- Kiểm tra applicability ở service khác nếu thay đổi dùng chung.
- Xác nhận failure path và escalation.
- Kiểm tra không tạo regression hoặc false pass.
- Ghi kết quả và reviewer.

Nếu incident trước đây không thể phát hiện backup restore failure, retest cần chạy restore scenario và kiểm tra data/application consistency, không chỉ xác nhận backup job thành công.

## 35. Đóng vòng phản hồi sau khi triển khai

Sau khi checklist mới được sử dụng:
1. Thu kết quả thực hiện.
2. Kiểm tra item nào fail, inconclusive hoặc N/A.
3. Xem evidence có đủ và đúng nguồn không.
4. Hỏi người thực hiện có hiểu item không.
5. Theo dõi finding mới và recurrence.
6. Đo thời gian hoàn thành và số lần cần hỗ trợ.
7. Kiểm tra action từ phiên bản trước đã được đóng chưa.
8. Xác định side effect hoặc friction mới.
9. Điều chỉnh wording/tooling nếu cần.
10. Ghi decision giữ, sửa hoặc retire item.

Không kết luận cải tiến thành công chỉ vì checklist mới đã được publish. Cần xem nó có thay đổi hành vi và kết quả hay không.

## 36. Theo dõi hiệu quả và tránh gaming

Metrics hữu ích:
- Tỷ lệ finding được triage đúng hạn.
- Tỷ lệ action có owner và acceptance criteria.
- Tỷ lệ action được verify và retest.
- Recurrence rate của finding cùng pattern.
- Tỷ lệ checklist item có evidence.
- Tỷ lệ inconclusive và N/A có lý do hợp lệ.
- Checklist defect phát hiện trong ORR.
- Thời gian hoàn thành checklist.
- Tỷ lệ exercise objective đạt.
- Tỷ lệ runbook/checklist được review đúng hạn.
- Số exception quá hạn.
- Số item bị sửa sau feedback người dùng.

Không tối ưu bằng cách giảm số finding, tăng pass rate hoặc đóng action nhanh mà bỏ qua chất lượng. Nếu metric trở thành mục tiêu duy nhất, team có thể đổi severity, đánh N/A hoặc giảm phạm vi test để đạt số.

## 37. Kiểm tra recurrence sau cải tiến

Để đánh giá thay đổi có hiệu quả:
- Định nghĩa pattern/failure signature.
- Xác định service và population cần quan sát.
- Chọn observation window phù hợp với tần suất sự kiện.
- Theo dõi cả incident và near miss.
- Kiểm tra exposure hoặc usage đã thay đổi chưa.
- Xác định control mới có được thực hiện không.
- So sánh trước/sau trong điều kiện tương đương.
- Ghi uncertainty và confounding factors.

Không có incident mới trong một tuần không chứng minh risk đã biến mất nếu sự kiện hiếm xảy ra theo chu kỳ hàng quý. Cần dùng test chủ động khi không thể chờ sự cố tự xuất hiện.

## 38. Tổ chức review định kỳ và event-driven

Checklist cần được review theo lịch và khi có thay đổi quan trọng.

Trigger định kỳ:
- Monthly/quarterly operational review theo policy.
- Trước release lớn hoặc ORR.
- Review hàng năm cho baseline.

Trigger theo sự kiện:
- Major incident hoặc near miss.
- DR/restore exercise thất bại.
- Architecture/dependency change.
- New region hoặc service tier.
- Security finding.
- SLO hoặc business criticality thay đổi.
- Team/ownership/on-call change.
- Tooling hoặc observability migration.
- Vendor contract/service change.
- Audit finding hoặc regulation update.

Review theo trigger không nhất thiết tạo phiên bản mới. Kết quả có thể là xác nhận không cần thay đổi, nhưng phải ghi rationale và evidence.

## 39. Quản lý mục checklist đã lỗi thời

Một item có thể cần retire khi:
- Component không còn tồn tại.
- Control đã được thay thế bằng cơ chế khác.
- Metric hoặc tool đã bị ngừng.
- Risk scenario không còn áp dụng.
- Item trùng với một assertion có coverage tốt hơn.
- Quy trình được tự động hóa và evidence được thu ở nơi khác.

Trước khi retire:
- Xác định risk/objective mà item từng bảo vệ.
- Xác minh control mới bao phủ cùng scope.
- Kiểm tra service exceptions.
- Lưu lịch sử và rationale.
- Cập nhật link và version.
- Retest coverage sau khi bỏ item.

Không xóa item chỉ vì nhiều người đánh N/A. Có thể applicability rule sai hoặc người dùng chưa hiểu mục.

## 40. Tích hợp với incident, problem và change management

Checklist improvement cần nối với các quy trình:
- Incident management cung cấp timeline và impact.
- Problem management điều tra systemic cause.
- Change management kiểm soát triển khai sửa đổi.
- Risk management quyết định residual risk.
- Configuration management cung cấp service/asset scope.
- Knowledge management duy trì tài liệu và runbook.
- Training/onboarding giúp người dùng áp dụng.
- ORR xác minh readiness trước release hoặc handover.

Mỗi finding cần reference ngược đến source record và checklist change. Mỗi checklist item mới cần chỉ ra nguồn rationale để người review hiểu vì sao nó tồn tại.

## 41. Ví dụ: bổ sung kiểm tra queue backlog sau incident

**Tình huống:** một incident làm backlog tăng trong nhiều giờ. Dashboard chỉ hiển thị queue depth; on-call không nhận ra message cũ nhất đã vượt SLA. Consumer được scale lên nhưng database downstream bị quá tải.

**Finding:**
- Queue depth không phản ánh đầy đủ tuổi công việc.
- Alert không theo dõi oldest-message-age.
- Runbook không yêu cầu kiểm tra downstream capacity trước khi tăng concurrency.
- Không có stop condition khi database latency tăng.

**Thay đổi checklist đề xuất:**
1. Xác minh dashboard có queue depth, ingress/egress và oldest age.
2. Xác minh alert cho oldest age theo business deadline.
3. Xác minh runbook có bước kiểm tra consumer health và downstream headroom.
4. Xác minh tăng concurrency có giới hạn và stop condition.
5. Đính kèm query/dashboard reference và kết quả exercise.

**Acceptance criteria:**
- Synthetic backlog scenario phát alert trong thời gian mục tiêu.
- Người trực tìm được oldest age và xác định queue owner.
- Runbook ngăn scale-up khi downstream vượt guardrail.
- Exercise chứng minh backlog giảm mà không làm database latency vượt ngưỡng.

Không chỉ thêm một câu "đã kiểm tra queue chưa?". Cần xác nhận metric, alert, runbook và safety condition.

## 42. Ví dụ: cải tiến checklist backup sau restore exercise

**Tình huống:** backup job báo success nhưng restore exercise phát hiện thiếu key reference và application không đọc được dữ liệu đã khôi phục.

**Finding:**
- Checklist chỉ xác nhận backup job success.
- Chưa xác minh key/catalog có sẵn trong recovery environment.
- Restore test chỉ kiểm tra volume mount, không kiểm tra application read/write.
- Data owner chưa tham gia acceptance.

**Thay đổi checklist:**
- Xác minh backup catalog và encryption key access từ recovery role.
- Thực hiện restore vào môi trường cô lập.
- Kiểm tra application startup và read/write.
- Đối chiếu record/transaction sample với source of truth.
- Ghi RTO/RPO actual và data owner acceptance.

**Acceptance criteria:**
- Restore hoàn tất trong mục tiêu.
- Application đọc được dữ liệu.
- Integrity assertion đạt.
- Evidence và owner sign-off được lưu.
- Failure path khi key hoặc catalog unavailable có runbook.

Backup success không còn được dùng làm proxy cho recovery readiness.

## 43. Ví dụ: sửa checklist alert routing sau near miss

**Tình huống:** alert critical được tạo nhưng không đến primary on-call do integration token hết hạn. Dashboard vẫn hiển thị alert firing.

**Finding:**
- Checklist kiểm tra alert rule enabled nhưng không kiểm tra notification delivery.
- Không có alert cho integration heartbeat.
- Secondary route chưa được diễn tập.

**Thay đổi checklist:**
- Gửi test notification an toàn đến primary route.
- Xác minh acknowledgment và escalation.
- Kiểm tra integration heartbeat/token expiry.
- Xác minh secondary route hoạt động khi primary không acknowledge.

**Acceptance criteria:**
- Test alert đến đúng primary.
- Acknowledgment được ghi nhận trong thời gian mục tiêu.
- Escalation hoạt động khi không acknowledge.
- Mất heartbeat tạo alert riêng.
- Người trực tìm được runbook xử lý notification failure.

## 44. Mẫu finding-to-checklist change record

~~~yaml
improvement:
  id: IMP-2026-041
  service_id: order-platform
  source:
    type: incident
    reference: INC-2041
    occurred_at: "2026-11-28T09:15:00Z"
  finding:
    summary: Oldest queue message age exceeded business deadline
    expected: Alert before oldest age reaches the deadline
    observed: Queue depth alert fired but oldest age was not monitored
    impact: Delayed order processing
    confidence: high
  classification:
    gap_type:
      - missing_check
      - weak_acceptance
      - observability_gap
    risk: delayed_business_transaction
  checklist_change:
    action: add
    target_section: messaging-readiness
    item_id: CHK-QUEUE-AGE-004
    title: Verify oldest message age and downstream headroom
    acceptance:
      - oldest_age_metric_available
      - alert_route_test_passed
      - downstream_guardrail_documented
    evidence_required:
      - dashboard_reference
      - alert_test_record
      - exercise_report
  governance:
    owner: messaging-platform
    reviewer: sre-operations
    approver: service-readiness-owner
    proposed_version: "3.4"
    status: approved
  validation:
    retest_scenario: EX-QUEUE-BACKLOG-006
    result: pending
  follow_up:
    due_date: "2026-12-15"
    review_date: "2027-01-15"
~~~

Record là ví dụ minh họa. Không đặt status approved hoặc result pass trước khi approval và retest thực sự hoàn tất. Giữ reference đến incident gốc và evidence source.

## 45. Mẫu checklist item có thể kiểm chứng

~~~yaml
checklist_item:
  id: CHK-QUEUE-AGE-004
  title: Verify oldest message age and downstream headroom
  objective:
    - detect_business_deadline_risk
    - prevent_unsafe_consumer_scale_up
  applicability:
    services:
      - asynchronous-processing
    environments:
      - production
      - recovery
  execution:
    owner: service-operations
    reviewer: service-owner
    steps:
      - inspect_queue_depth_and_oldest_age
      - compare_oldest_age_with_business_deadline
      - inspect_consumer_rate_and_downstream_latency
      - verify_alert_route_and_runbook
  acceptance:
    pass_when:
      - oldest_age_metric_is_current
      - alert_test_has_expected_delivery
      - downstream_guardrail_is_defined
    fail_when:
      - metric_missing_or_stale
      - alert_delivery_not_verified
      - unsafe_scale_up_has_no_stop_condition
  evidence:
    required:
      - dashboard_ref
      - alert_test_ref
      - runbook_ref
  failure_action:
    - block_readiness_decision
    - assign_remediation_owner
  source:
    finding_ref: IMP-2026-041
  lifecycle:
    introduced_in: "3.4"
    owner: messaging-platform
    review_trigger:
      - queue_architecture_change
      - major_backlog_incident
~~~

Schema thực tế cần tuân theo công cụ checklist của tổ chức. Điều kiện acceptance phải cụ thể và có thể kiểm tra, không dùng các giá trị giả như success mặc định.

## 46. Runbook triage finding sau incident hoặc exercise

1. Ghi source reference và service scope.
2. Thu thập timeline, expected/observed behavior và evidence.
3. Phân biệt confirmed finding với hypothesis.
4. Đánh giá impact, recurrence và confidence.
5. Xác định checklist item hiện tại có liên quan.
6. Phân loại gap: missing, ambiguous, evidence, ownership, execution, tooling hoặc governance.
7. Xác định thay đổi checklist có thể giúp gì.
8. Xác định remediation ngoài checklist nếu cần.
9. Gán owner, reviewer và due date.
10. Xác định acceptance criteria và retest scenario.
11. Theo dõi đến khi evidence xác nhận outcome.
12. Cập nhật checklist version hoặc ghi rationale không thay đổi.

Không đóng finding chỉ vì đã thêm một dòng checklist. Nếu nguyên nhân cần sửa ở platform hoặc application, giữ remediation action riêng.

## 47. Runbook phát hành checklist mới

1. Xác định version hiện hành và phạm vi thay đổi.
2. Kiểm tra mapping với source finding và risk objective.
3. Review duplicate, applicability và side effect.
4. Kiểm tra wording, evidence và pass/fail criteria.
5. Xin approval theo governance.
6. Cập nhật changelog và version.
7. Cập nhật repository/catalog link.
8. Archive hoặc redirect bản cũ.
9. Thông báo service owner, on-call và reviewer.
10. Tổ chức training hoặc walkthrough nếu thay đổi ảnh hưởng thao tác.
11. Kiểm tra người dùng mở đúng phiên bản.
12. Lập lịch retest và review hiệu quả.

Nếu thay đổi làm tăng gate hoặc quyền approval, nêu rõ ngày hiệu lực và cách xử lý release đang chạy dở.

## 48. Runbook khi checklist change không cải thiện kết quả

1. Xác định item và version đã sử dụng.
2. Kiểm tra người thực hiện có hiểu và làm theo không.
3. Xác minh evidence source có đúng và đủ mới không.
4. Kiểm tra test scenario có đại diện failure mode không.
5. Xác định remediation nguyên nhân gốc đã hoàn tất chưa.
6. Kiểm tra control có hoạt động ngoài checklist không.
7. Phân tích false pass, false fail hoặc applicability sai.
8. Review feedback và thời gian thực hiện.
9. Xác định có cần sửa wording, tooling, runbook hoặc architecture không.
10. Ghi decision và retest plan.
11. Cập nhật risk owner nếu residual risk vẫn tồn tại.

Không tiếp tục thêm câu hỏi nếu vấn đề thực chất nằm ở quyền, công cụ hoặc thiết kế. Checklist không thể bù cho mọi thiếu sót của hệ thống.

## 49. Governance và RACI

| Hoạt động | Incident/problem owner | Checklist maintainer | Service owner | Operations/SRE | Risk/quality authority |
|---|---|---|---|---|---|
| Thu thập finding | R | C | A | R | I |
| Xác minh evidence | R | C | A | R | C |
| Phân loại gap | R | R | A | C | C |
| Đề xuất checklist change | C | R | A | C | C |
| Review applicability | C | R | A | R | C |
| Approve baseline change | I | R | C | C | A |
| Thực hiện remediation | R | C | A | R | I |
| Retest và xác minh | C | C | A | R | C |
| Đóng finding | R | C | A | C | C |

RACI cần được điều chỉnh theo governance thực tế. Một người có thể giữ nhiều vai trò nhưng quyền phê duyệt risk hoặc control gate phải đúng authority.

## 50. Metrics cho continuous checklist improvement

Theo dõi theo service và toàn danh mục:
- Finding recurrence rate.
- Tỷ lệ finding có evidence và confidence rõ.
- Tỷ lệ action có owner/due date.
- Tỷ lệ remediation được verify.
- Tỷ lệ checklist change có retest.
- Tỷ lệ checklist item có acceptance criteria.
- Tỷ lệ item có evidence reference.
- Tỷ lệ inconclusive và N/A.
- Thời gian triage và đóng finding.
- Checklist execution time.
- Handover/ORR finding do checklist gap.
- Exception và overdue remediation.
- Số incident được phát hiện sớm nhờ checklist.
- Tỷ lệ item bị retire có rationale và coverage review.

Đọc metrics cùng context. Finding recurrence giảm có thể do exposure giảm, traffic ít hoặc reporting thay đổi. Cần xem cả test coverage và service population.

## 51. Lịch review và trigger cải tiến

Một lịch phù hợp có thể gồm:
- Sau mỗi major incident.
- Sau exercise hoặc DR test có finding.
- Trước ORR hoặc release lớn.
- Trong service review hàng tháng/quý.
- Khi có thay đổi architecture, dependency hoặc SLO.
- Khi audit/security review phát hiện gap.
- Khi ownership hoặc on-call model thay đổi.

Review không nhất thiết tạo checklist change. Có thể kết luận giữ nguyên sau khi xác minh. Ghi người review, source đã xem, rationale và ngày review tiếp theo.

## 52. Bảo đảm cải tiến không làm suy yếu control

Trước khi xóa hoặc nới một item:
- Xác định control objective gốc.
- Xem finding và incident history liên quan.
- Xác minh control thay thế đã hoạt động.
- Kiểm tra scope, exception và environment.
- Đánh giá residual risk.
- Kiểm tra yêu cầu bắt buộc.
- Xin approval đúng authority.
- Retest coverage.
- Lưu rationale và version history.

Không giảm gate chỉ vì nhiều release bị chậm hoặc item thường fail. Nếu item tạo friction, tìm cách cải thiện automation, evidence hoặc quy trình mà vẫn giữ mục tiêu bảo vệ.

## 53. Những sai lầm thường gặp

**Chuyển mọi action item thành checklist item.** Checklist phình to và không giải quyết remediation. Chỉ thêm mục khi nó hỗ trợ một readiness assertion cụ thể.

**Viết câu hỏi chung chung.** Người thực hiện tick theo cảm tính. Nêu scope, evidence và acceptance criteria.

**Chỉ sửa checklist sau incident lớn.** Near miss và exercise cũng có thể phát hiện gap quan trọng. Thu thập nhiều nguồn.

**Coi hypothesis là root cause.** Có thể thêm kiểm tra sai hướng. Ghi confidence và xác minh evidence.

**Không kiểm tra applicability.** Item mới tạo nhiều N/A và checklist fatigue. Định nghĩa service/scenario scope.

**Chỉ đo số item pass.** Pass rate cao có thể do tiêu chí yếu. Kiểm tra evidence và retest.

**Không gắn owner.** Finding tồn tại nhưng không ai xử lý. Gán accountable owner và due date.

**Không retest.** Không biết thay đổi có giải quyết vấn đề. Chạy lại scenario liên quan.

**Không version hóa.** Không thể biết checklist nào được dùng trong quyết định cũ. Lưu changelog và bản lịch sử.

**Xóa item để giảm độ dài.** Có thể làm mất coverage. Review objective và control thay thế trước khi retire.

**Dùng checklist thay remediation.** Một câu hỏi không sửa được bug hoặc thiếu capacity. Tách action kỹ thuật và readiness gate.

**Không truyền thông phiên bản mới.** Người dùng tiếp tục dùng bản cũ. Cập nhật catalog và xác minh adoption.

## 54. Bằng chứng cần có trong ORR

| Evidence | Điều cần chứng minh |
|---|---|
| Incident/exercise register | Nguồn finding và phạm vi được theo dõi |
| Finding record | Expected/observed, impact, evidence và confidence |
| Root cause/problem analysis | Phân biệt cause và contributing factor |
| Finding-to-checklist mapping | Lý do thay đổi item |
| Checklist version/changelog | Thay đổi, ngày hiệu lực và approver |
| Item acceptance criteria | Pass/fail và evidence source rõ |
| Applicability rules | Service/scenario được áp dụng |
| Review/approval record | Đúng owner và authority |
| Action/remediation backlog | Owner, due date, status và dependency |
| Retest report | Scenario kiểm chứng thay đổi |
| Usage/feedback report | Người vận hành đã sử dụng phiên bản mới |
| Recurrence/quality metrics | Hiệu quả sau triển khai |
| Retired-item rationale | Coverage được duy trì khi bỏ mục |
| Training/communication record | Nhóm liên quan biết và dùng bản hiện hành |
| Exception register | Residual risk và ngoại lệ còn mở |

ORR cần truy được từ checklist item về source finding và từ finding đến remediation/retest. Chỉ có changelog mà không có evidence không chứng minh cải tiến có hiệu lực.

## 55. Checklist readiness

| Câu hỏi | Điều kiện có thể chấp nhận |
|---|---|
| Có thu thập incident và near miss không? | Có source register và owner |
| Exercise result có được ghi đầy đủ không? | Có scenario, expected/observed và limitation |
| Finding có evidence không? | Có source, timestamp, scope và confidence |
| Symptom và cause có được phân biệt không? | Có analysis và uncertainty |
| Checklist gap có được phân loại không? | Missing, ambiguous, evidence, owner, tooling... |
| Item mới có objective rõ không? | Mapping risk/control/readiness |
| Acceptance criteria có kiểm chứng được không? | Có pass/fail, evidence và failure action |
| Applicability có rõ không? | Service/scenario scope và N/A rationale |
| Duplicate và checklist fatigue được xem xét không? | Có impact review |
| Owner và reviewer đã xác định chưa? | Có accountability |
| Change có approval phù hợp không? | Có authority và record |
| Version/changelog có được cập nhật không? | Có effective date và history |
| Người dùng được thông báo không? | Có communication/adoption evidence |
| Retest đã chạy chưa? | Có scenario và kết quả |
| Recurrence có được theo dõi không? | Có observation window và metric |
| Action remediation có được đóng bằng evidence không? | Có verification và owner |
| Item cũ có rationale khi retire không? | Có coverage review |
| ORR có đầy đủ traceability không? | Source finding, checklist version, retest và decision |

## 56. Tiêu chí hoàn tất tinh chỉnh checklist từ sự cố và kết quả diễn tập

Quy trình có thể được xem là hoàn tất khi:

- Incident, near miss, exercise, audit và operational observation được thu thập từ nguồn có owner.
- Finding có source reference, service scope, expected/observed behavior, impact và evidence.
- Observation, hypothesis, finding và root cause được phân biệt.
- Checklist hiện tại được kiểm tra để xác định missing, ambiguous, weak acceptance, evidence, ownership, execution, tooling hoặc governance gap.
- Mỗi thay đổi được liên kết với risk hoặc readiness objective cụ thể.
- Checklist item có scope, applicability, owner, reviewer, evidence và pass/fail criteria.
- N/A, inconclusive, fail và exception accepted có ý nghĩa riêng.
- Remediation kỹ thuật hoặc quy trình được quản lý như action riêng, không chỉ thêm câu hỏi.
- Duplicate, checklist fatigue, side effect và risk coverage được đánh giá.
- Change được review, approve, version hóa và truyền thông.
- Retest dùng scenario phù hợp để xác minh item và remediation.
- Kết quả sau triển khai được theo dõi bằng recurrence, evidence quality và user feedback.
- Item lỗi thời chỉ được retire sau khi xác minh control objective vẫn được bảo vệ.
- Action có owner, due date, acceptance criteria và evidence of completion.
- ORR có thể truy vết từ finding đến checklist version, retest và quyết định readiness.

Khi mỗi sự cố hoặc diễn tập có thể tạo ra một bài học được xác minh, một thay đổi checklist có mục tiêu rõ, một phép kiểm tra có thể lặp lại và một người chịu trách nhiệm theo dõi kết quả, checklist sẽ trở thành công cụ học hỏi từ vận hành thực tế thay vì một biểu mẫu tĩnh được tick trước mỗi lần triển khai.
