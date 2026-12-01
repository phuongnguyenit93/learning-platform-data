# Theo dõi điểm chưa đạt, ngoại lệ quá hạn và bằng chứng hết hiệu lực

Một Operational Readiness Review có thể kết thúc với danh sách các điểm cần khắc phục, ngoại lệ được chấp nhận có điều kiện và bộ bằng chứng chứng minh những kiểm soát đã hoạt động. Nhưng quyết định tại buổi review chỉ là một thời điểm. Sau đó, owner có thể đổi nhóm, deadline bị trễ, biện pháp bù ngừng hoạt động, evidence cũ không còn phản ánh cấu hình hiện tại hoặc một ngoại lệ đã hết hạn vẫn đang được sử dụng. Nếu không theo dõi liên tục, các quyết định có điều kiện sẽ mất hiệu lực mà đội vận hành không nhận ra.

**Theo dõi điểm chưa đạt, ngoại lệ quá hạn và bằng chứng hết hiệu lực** là quy trình duy trì trạng thái của các gap, risk exception, action item và evidence sau khi đánh giá readiness. Quy trình phải giúp đội biết điều gì chưa đạt, rủi ro nào đang được chấp nhận, ai chịu trách nhiệm, việc gì đã trễ, bằng chứng nào cần kiểm tra lại và điều kiện nào phải kích hoạt escalation hoặc dừng hoạt động.

Trong module DevOps Reliability Operations, hoạt động này nối kết ORR với vận hành sau go-live và cải tiến liên tục. Một register có owner, deadline, trạng thái và liên kết evidence giúp service owner, operations, SRE, security và business authority đưa ra quyết định dựa trên trạng thái hiện tại. Mục tiêu không phải làm cho danh sách luôn bằng không bằng cách đóng ticket sớm; mục tiêu là giữ rủi ro minh bạch, xử lý đúng ưu tiên và chỉ đóng một mục khi kết quả đã được xác minh.

## 1. Phân biệt gap, action item, risk, exception và evidence

Các đối tượng này liên quan nhưng có vòng đời và quyết định khác nhau. Nếu gom tất cả thành một danh sách “open issue”, đội sẽ khó biết cần sửa kỹ thuật, xin chấp nhận rủi ro hay thu thập lại bằng chứng.

### Các khái niệm chính

- **Readiness gap:** một criterion hoặc yêu cầu chưa được đáp ứng. Ví dụ restore test chưa đạt RTO.
- **Finding:** kết quả được ghi nhận trong assessment, test, audit hoặc ORR; finding có thể là gap, observation hoặc strength.
- **Action item:** công việc cụ thể để xử lý finding hoặc giảm rủi ro. Một finding có thể có nhiều action.
- **Risk:** khả năng xảy ra và hậu quả của một sự kiện bất lợi trong phạm vi xác định.
- **Exception:** quyết định có thẩm quyền cho phép một sai lệch có giới hạn, điều kiện và thời hạn.
- **Compensating control:** biện pháp bù nhằm giảm residual risk trong khi yêu cầu gốc chưa đạt.
- **Evidence:** artifact hoặc record hỗ trợ một claim/criterion.
- **Evidence expiry/staleness:** trạng thái bằng chứng đã đến hạn review hoặc không còn đủ phù hợp với service/configuration hiện tại.
- **Revalidation:** kiểm tra lại để xác nhận claim còn đúng.
- **Closure evidence:** bằng chứng cho thấy hành động đã hoàn thành và kết quả đáp ứng điều kiện đóng.

### Ví dụ phân biệt

| Tình huống | Đối tượng cần quản lý | Việc cần làm |
|---|---|---|
| Restore exercise mất 150 phút trong khi criterion là 120 phút | Readiness gap/finding | Tìm bottleneck, tạo remediation action và retest |
| Dependency chưa hỗ trợ mTLS, authority cho phép tạm thời | Risk exception | Theo dõi owner, control bù, expiry và migration |
| Alert routing đã test nhưng on-call rotation đổi | Evidence cần revalidation | Chạy lại delivery test bằng rotation hiện hành |
| Runbook thiếu bước rollback | Finding và action item | Cập nhật runbook, thực hành và review |
| Certificate còn 5 ngày hết hạn | Operational risk/action | Rotation theo quy trình trước hạn |
| Evidence link trỏ tới dashboard động không còn query cũ | Evidence quality issue | Tạo artifact/permalink mới hoặc thu thập lại kết quả |

Không tự động đóng gap khi action item chuyển sang Done. Cần kiểm tra criterion đã đạt chưa. Cũng không xóa finding khi exception được duyệt: kỹ thuật vẫn có thể chưa đạt, chỉ có quyết định rủi ro thay đổi.

## 2. Thiết lập nguồn dữ liệu theo dõi thống nhất

Thông tin về gap và evidence thường nằm trong nhiều hệ thống: ORR record, issue tracker, risk register, change management, test platform, observability và document repository. Cần một cách nhìn thống nhất để tránh trạng thái lệch nhau.

### Nguồn chuẩn theo loại thông tin

| Thông tin | Nguồn chuẩn nên xác định |
|---|---|
| Readiness criterion và ORR decision | ORR record hoặc readiness system |
| Defect và remediation task | Issue/work management system |
| Risk và exception approval | Risk/exception register |
| Evidence artifact và review | Evidence repository/index |
| Deployment/configuration revision | CI/CD, Git hoặc configuration management |
| Runtime health và alert | Observability/incident platform |
| Owner và on-call | Service catalog/identity/on-call directory |
| Change approval | Change management system |
| Vendor commitment | Contract/vendor management source |

Tên hệ thống cụ thể phụ thuộc tổ chức. Quan trọng là chỉ rõ nguồn nào là source of truth, ai quản trị và cách đồng bộ.

### Không tạo nhiều bản sao độc lập

Một dashboard tổng hợp có thể hiển thị trạng thái từ nhiều nguồn, nhưng không nên trở thành nơi chỉnh sửa cùng một thông tin nếu hệ thống gốc đã quản lý nó. Ví dụ:
- Owner được lấy từ service catalog.
- Exception expiry được lấy từ exception record.
- Evidence review date được lấy từ evidence index.
- Action status được lấy từ issue tracker.

Nếu có dữ liệu cache hoặc snapshot, cần ghi thời điểm đồng bộ và cảnh báo khi nguồn không cập nhật.

### Stable identifier và liên kết

Mỗi finding, action, exception và evidence cần ID ổn định. Liên kết hai chiều giúp truy:
- Criterion nào tạo ra finding?
- Finding có action nào?
- Action khắc phục exception nào?
- Exception dựa trên evidence và approval nào?
- Evidence hỗ trợ claim nào?
- Change/release nào làm thay đổi trạng thái?
- Ai xác nhận kết quả đóng?

Không chỉ dựa vào title hoặc tên file vì chúng có thể thay đổi.

## 3. Tạo readiness register và các trường dữ liệu bắt buộc

Register là danh sách theo dõi có thể lọc theo service, risk, owner, deadline và trạng thái. Nó cần đủ thông tin để người trực hoặc reviewer quyết định bước tiếp theo mà không phải đọc toàn bộ lịch sử.

### Trường dữ liệu cho finding/action

| Trường | Ý nghĩa |
|---|---|
| Item ID | Định danh duy nhất |
| Service/Component | Đối tượng bị ảnh hưởng |
| Criterion/Control ID | Yêu cầu chưa đạt |
| Finding | Mô tả cụ thể kết quả |
| Evidence reference | Artifact hỗ trợ finding |
| Severity/Priority | Mức ảnh hưởng và thứ tự xử lý |
| Risk/Impact | Ảnh hưởng tới người dùng, dữ liệu, SLO hoặc continuity |
| Owner | Người chịu trách nhiệm |
| Assignee | Người thực hiện công việc nếu khác owner |
| Due date | Hạn hoàn thành |
| Review date | Ngày kiểm tra tiến độ |
| Status | Trạng thái workflow |
| Dependency | Công việc hoặc team đang chặn |
| Mitigation | Biện pháp giảm rủi ro tạm thời |
| Closure criteria | Điều kiện để đóng |
| Closure evidence | Bằng chứng kết quả đã xác minh |
| Updated at | Thời điểm cập nhật gần nhất |

### Trường cho exception

Ngoài các trường chung, cần:
- Exception ID và requirement/policy version.
- Scope/environment/resource/action được phép.
- Inherent và residual risk.
- Exception owner và risk owner.
- Approver/authority.
- Compensating controls và evidence.
- Start time, review date, remediation deadline và expiry.
- Revocation trigger/runbook.
- Renewal history.
- Enforcement/closure evidence.

### Trường cho evidence

- Evidence ID và claim/criterion được hỗ trợ.
- Source/canonical link.
- Service/environment/version/config revision.
- Collected at, verified at và review due.
- Provenance/actor/tool.
- Integrity/checksum nếu cần.
- Reviewer và decision.
- Limitations/scope.
- Status: current, due, stale, expired, superseded hoặc invalid.
- Revalidation owner và next action.

### Một mục, một accountable owner

Có thể có nhiều assignee hoặc contributor, nhưng mỗi item cần một accountable owner. Nếu chỉ ghi tên team hoặc mailing list, cần chỉ ra role/người điều phối chịu trách nhiệm theo dõi đến khi đóng.

## 4. Phân loại trạng thái để không nhầm việc đã làm với kết quả đã đạt

Trạng thái cần thể hiện chính xác công việc đang ở đâu. “In progress” không cho biết đã có mitigation chưa; “Done” không chứng minh criterion đã pass.

### Workflow cho finding/action

| Trạng thái | Ý nghĩa |
|---|---|
| Open | Đã ghi nhận, chưa triage đầy đủ |
| Triaged | Đã xác định scope, risk, priority và owner |
| Planned | Có phương án và deadline được thống nhất |
| In progress | Đang thực hiện remediation |
| Blocked | Bị chặn bởi dependency/decision |
| Mitigated | Tác động được giảm nhưng nguyên nhân/gap chưa đóng |
| Ready for verification | Người thực hiện báo hoàn tất, chờ kiểm tra |
| Verified | Closure criteria được kiểm tra và đạt |
| Closed | Record đã được đóng với evidence và reviewer |
| Reopened | Kết quả không còn đúng hoặc issue tái diễn |
| Accepted risk | Chỉ dùng khi có risk decision/exception riêng còn hiệu lực |

Không gộp Mitigated với Closed. Một workaround có thể làm giảm tác động trong khi gap vẫn còn.

### Workflow cho evidence

- Current: evidence còn phù hợp và trong thời hạn review.
- Review due: đã đến mốc cần xem lại.
- Stale: có dấu hiệu không còn phản ánh trạng thái hiện tại.
- Expired: đã quá hạn theo policy hoặc control requirement.
- Superseded: được thay thế bởi evidence mới hơn.
- Invalid: không đủ tin cậy, sai scope hoặc không thể xác minh.
- Revalidated: đã được kiểm tra lại và xác nhận còn hiệu lực.

Evidence Expired không nhất thiết có nghĩa kiểm soát đã thất bại; nó có nghĩa không thể tiếp tục dựa vào evidence đó như bằng chứng hiện hành nếu chưa revalidate.

### Workflow cho exception

- Draft/Submitted/Assessing.
- Approved with conditions.
- Active/Monitoring.
- Renewal review.
- Remediating.
- Revoked/Expired.
- Closed.

Một exception có trạng thái Approved nhưng chưa được triển khai chưa phải Active. Một exception Expired mà quyền/cấu hình vẫn tồn tại là tình huống cần xử lý ưu tiên.

## 5. Đặt mức độ ưu tiên dựa trên rủi ro và tác động

Không phải mọi mục quá hạn đều nguy hiểm như nhau. Một tài liệu tham khảo nội bộ có thể trễ vài ngày; một security exception hết hạn hoặc backup evidence stale có thể ảnh hưởng trực tiếp tới go-live và khả năng phục hồi.

### Các chiều ưu tiên

- Customer/business impact.
- Security/privacy/data integrity impact.
- Availability và SLO/error budget.
- RTO/RPO/continuity impact.
- Exposure và số lượng tenant/resource.
- Likelihood và exploitability.
- Thời gian rủi ro tồn tại.
- Khả năng phát hiện và rollback.
- Mức độ phụ thuộc của các service khác.
- Mức tin cậy của evidence.
- Thời gian còn lại tới expiry hoặc deadline.

### Priority tham khảo

| Priority | Ví dụ | Cách xử lý |
|---|---|---|
| P0/Critical | Exception bảo mật hết hạn vẫn active; evidence restore critical invalid trong lúc recovery risk cao | Escalate ngay, containment hoặc suspend theo authority |
| P1/High | Gap có thể làm vi phạm SLO/RPO, control bù fail, remediation critical quá hạn | Owner và authority review khẩn, mitigation và deadline ngắn |
| P2/Medium | Evidence sắp stale, action quan trọng bị blocked nhưng còn control thay thế | Lập kế hoạch, theo dõi thường xuyên |
| P3/Low | Tài liệu phụ hoặc cải tiến không ảnh hưởng readiness hiện tại | Đưa vào backlog có owner và review date |

Priority phải theo rubric nội bộ và business impact. Không dùng màu hoặc nhãn thay cho mô tả lý do, scope và action.

### Risk score không thay thế judgment

Có thể dùng likelihood × impact để hỗ trợ phân loại, nhưng không để điểm số che khuất điều kiện bắt buộc. Một control non-waivable bị fail vẫn có thể là blocker dù xác suất xảy ra thấp. Các trường hợp safety, legal, privacy hoặc contractual cần authority chuyên trách xác định.

## 6. Theo dõi deadline, aging và overdue

Một item có deadline trong tương lai vẫn có thể đang tiến triển xấu. Theo dõi tuổi item và thời gian còn lại giúp nhận ra trì hoãn trước khi quá hạn.

### Các mốc thời gian cần tách biệt

- **Created at:** khi finding/exception/evidence issue được ghi nhận.
- **Due date:** hạn hoàn thành remediation.
- **Review date:** mốc kiểm tra tiến độ hoặc hiệu lực.
- **Expiry:** thời điểm exception/evidence không còn hiệu lực theo policy.
- **Target verification date:** thời điểm dự kiến kiểm tra kết quả.
- **Closed at:** khi kết quả đã được xác minh và record đóng.

Không dùng một field “date” cho mọi ý nghĩa.

### Tính aging

[
	ext{Age} = 	ext{Current time} - 	ext{Created at}
]

[
	ext{Days overdue} = max(0, 	ext{Current date} - 	ext{Due date})
]

Aging cho biết item tồn tại bao lâu; overdue cho biết đã vượt cam kết bao lâu. Cần ghi timezone và quy tắc tính ngày làm việc/lịch nếu policy có quy định.

### Theo dõi theo bucket

Ví dụ bucket:
- Due in 14 days.
- Due in 7 days.
- Due in 3 days.
- Due today.
- 1–7 days overdue.
- 8–30 days overdue.
- More than 30 days overdue.

Với exception có expiry hoặc control critical, dùng cảnh báo theo giờ/phút nếu cần; bucket theo ngày có thể không đủ.

### Không để deadline bị dời mà mất lịch sử

Khi đổi deadline:
- Giữ due date cũ.
- Ghi lý do và tác động.
- Ghi người đề xuất và người phê duyệt.
- Cập nhật risk assessment nếu exposure kéo dài.
- Ghi deadline mới và milestone.
- Theo dõi số lần gia hạn/dời hạn.

Nhiều lần dời hạn là tín hiệu cần escalation hoặc remediation project có sponsor.

## 7. Xử lý ngoại lệ sắp hết hạn và đã quá hạn

Exception có thời hạn chỉ được tiếp tục khi điều kiện phê duyệt còn đúng và có authority mới nếu cần gia hạn.

### Trước expiry

Nên tạo các mốc:
- Nhắc owner trước đủ thời gian để remediation hoặc xin renewal.
- Yêu cầu cập nhật risk assessment.
- Kiểm tra compensating controls và evidence.
- Xác nhận owner/approver còn đúng.
- Quyết định remediate, renew, reduce scope hoặc revoke.
- Thông báo cho operations/on-call nếu có thay đổi runtime.

Ví dụ, một exception 30 ngày có thể được review trước 14 ngày, 7 ngày và 2 ngày; thời điểm thực tế phải phù hợp với loại quyền và thời gian sửa chữa.

### Khi expiry đã đến

1. Xác minh expiry theo timestamp và timezone.
2. Xác định quyền/cấu hình ngoại lệ còn active không.
3. Kích hoạt enforcement hoặc runbook revoke theo policy.
4. Thông báo exception owner, risk owner và authority.
5. Kiểm tra compensating controls và impact.
6. Mở incident nếu expiry tạo exposure hoặc vi phạm control.
7. Xác minh trạng thái baseline đã được khôi phục hoặc workload đã chuyển safe mode.
8. Lưu audit/evidence.
9. Cập nhật exception register và ORR status.

Không chỉ đổi status trong spreadsheet thành Expired trong khi quyền vẫn tồn tại. Trạng thái record và trạng thái kỹ thuật phải được đối chiếu.

### Renewal

Gia hạn phải là quyết định mới:
- Nêu lý do remediation chưa hoàn tất.
- Đưa evidence tiến độ.
- Đánh giá lại inherent/residual risk.
- Xác minh control bù.
- Xem xét giảm scope hoặc phương án khác.
- Có approval đúng thẩm quyền.
- Đặt expiry mới và giới hạn tổng thời gian.
- Giữ lịch sử kỳ hạn cũ.

Không tự động gia hạn vì owner chưa trả lời.

## 8. Theo dõi evidence đến hạn, stale và expired

Evidence có vòng đời riêng. Một kết quả test từng đúng có thể mất tính áp dụng khi service, workload, owner, configuration hoặc dependency thay đổi.

### Nguyên nhân evidence hết hiệu lực

- Đến review date hoặc expiry theo policy.
- Deployment mới thay đổi code/artifact.
- IaC/config revision thay đổi.
- IAM, network hoặc security policy đổi.
- On-call rotation hoặc vendor contact thay đổi.
- SLO, workload hoặc traffic profile thay đổi.
- Backup engine, retention hoặc topology thay đổi.
- Dashboard query, data source hoặc metric semantics thay đổi.
- Evidence link không còn truy cập được.
- Artifact bị thay đổi hoặc không còn xác minh được provenance.
- Test scope không còn đại diện cho production.
- Incident cho thấy giả định trong evidence không còn đúng.

### Phân biệt stale và expired

- **Due:** đã đến thời điểm review.
- **Stale:** có trigger khiến bằng chứng có thể không còn đúng, dù chưa đến ngày review.
- **Expired:** đã quá thời hạn hiệu lực theo policy hoặc decision.
- **Invalid:** evidence sai scope, thiếu provenance, không toàn vẹn hoặc không chứng minh claim.
- **Superseded:** đã có evidence mới thay thế.

Một evidence có thể stale trước expiry. Ví dụ, load test được chạy cách đây hai tuần nhưng service vừa thay đổi instance family và database topology; cần đánh giá lại ngay.

### Quy trình revalidation

1. Xác định claim và criterion gốc.
2. Xem thay đổi kể từ lần xác minh trước.
3. Xác định phần nào của evidence còn áp dụng.
4. Chọn phương pháp test/observation phù hợp.
5. Thu thập artifact mới với version, scope và timestamp.
6. So sánh kết quả với criterion.
7. Ghi pass/fail/limited/invalid.
8. Reviewer xác nhận.
9. Đánh dấu evidence cũ Superseded nếu có bản mới.
10. Cập nhật claim, ORR và các risk/action liên quan.

Không chỉ đổi ngày review hoặc expiry để làm evidence cũ có vẻ mới. Phải thực sự kiểm tra lại.

## 9. Liên kết change, incident và drift với evidence

Một trigger quan trọng của evidence staleness là thay đổi thực tế. Cần tự động hoặc thủ công liên kết event với claim/evidence chịu ảnh hưởng.

### Change impact mapping

Ví dụ:
- Thay database engine → ảnh hưởng backup/restore, performance, connection và data integrity evidence.
- Thay ingress/gateway → ảnh hưởng network, TLS, rate limit và synthetic journey.
- Thay IAM role → ảnh hưởng access review, break-glass và audit evidence.
- Thay on-call rotation → ảnh hưởng paging delivery và handover evidence.
- Thay vendor/subprocessor → ảnh hưởng contract, data flow và support evidence.
- Thay workload profile → ảnh hưởng load test, capacity forecast và cost baseline.

### Incident-triggered revalidation

Sau incident, cần hỏi:
- Claim nào đã bị chứng minh sai?
- Evidence nào dựa trên giả định không còn đúng?
- Control nào không phát hiện hoặc không giảm được tác động?
- Runbook nào không thực hiện được?
- Có exception nào cần revoke hoặc reassess?
- Có cần test lại backup, failover, alert hoặc access không?

Không chờ tới kỳ review định kỳ nếu incident cho thấy evidence đã mất tính đại diện.

### Drift monitoring

Có thể theo dõi:
- Desired versus actual configuration.
- Resource inventory so với IaC.
- Policy compliance.
- Certificate/secret expiry.
- Owner/on-call directory drift.
- Dashboard/query changes.
- Dependency version/status.
- Backup schedule/retention drift.
- Evidence link/access changes.

Drift cần có owner và quyết định: reconcile, accept with valid exception hoặc update evidence sau kiểm tra.

## 10. Quy trình xử lý một finding từ lúc phát hiện đến đóng

Một workflow thống nhất giúp giảm tình trạng ticket được đóng mà criterion vẫn chưa đạt.

1. **Record:** tạo finding với ID, criterion, scope và evidence.
2. **Triage:** xác định severity, impact, urgency và blocker status.
3. **Assign:** chỉ định accountable owner, assignee và reviewer.
4. **Plan:** xác định remediation, mitigation, dependencies và deadline.
5. **Approve:** xin quyết định nếu thay đổi hoặc residual risk cần authority.
6. **Execute:** triển khai remediation theo change process.
7. **Verify:** chạy test hoặc kiểm tra actual state với criterion.
8. **Review:** reviewer độc lập hoặc role phù hợp xác nhận evidence.
9. **Close:** đóng finding khi criterion đạt và closure evidence có link.
10. **Learn:** cập nhật runbook, control, automation hoặc training để tránh tái diễn.

### Stop condition

Không chuyển sang Verified nếu:
- Test không chạy đúng scope.
- Evidence thiếu version/timestamp.
- Actual state chưa được kiểm tra.
- Control bù chưa hoạt động.
- Criterion vẫn fail.
- Reviewer chưa xác nhận.
- Open dependency có thể làm kết quả không bền vững.

### Reopen

Mở lại khi:
- Defect tái diễn.
- Control regression.
- Evidence bị invalid.
- Scope thay đổi.
- Closure result không thể tái tạo.
- Incident cho thấy gap chưa thực sự được xử lý.

Giữ lịch sử đóng/mở để theo dõi recurrence và chất lượng remediation.

## 11. Escalation khi owner trễ hoặc không còn chịu trách nhiệm

Một register có thể đầy đủ nhưng vẫn không hiệu quả nếu không có cơ chế xử lý item không tiến triển.

### Trigger escalation

- Không có owner sau thời hạn triage.
- Owner không acknowledge assignment.
- Review date bị bỏ lỡ.
- Due date sắp đến nhưng chưa có plan.
- Item bị blocked quá lâu.
- Nhiều lần đổi deadline.
- Exception sắp hết hạn nhưng chưa có renewal/revoke decision.
- Evidence critical stale/expired.
- Compensating control fail.
- Owner rời team hoặc rotation thay đổi.
- Rủi ro tăng do incident, threat hoặc workload growth.

### Escalation path

Có thể theo thứ tự:
1. Owner/assignee.
2. Service owner hoặc team lead.
3. Control owner/functional lead.
4. Risk owner hoặc delegated authority.
5. Operational governance/ORR chair.
6. Executive/business authority khi vượt risk appetite.

Path thực tế phải theo severity và policy. P0 không cần chờ hết từng tầng nếu cần containment ngay.

### Escalation message cần gì?

- Item ID và service.
- Criterion/control bị ảnh hưởng.
- Current state và age/overdue.
- Risk/impact và exposure.
- Evidence/links.
- Mitigation hiện có.
- Quyết định đang cần.
- Deadline để quyết định.
- Hành động nếu không có phản hồi.

Escalation không chỉ báo “ticket quá hạn”; nó phải giải thích điều gì có thể xảy ra và ai cần quyết định.

## 12. Dashboard và alert cho continuous tracking

Dashboard cần giúp người quản lý thấy xu hướng và người vận hành xác định hành động kế tiếp.

### Readiness tracking dashboard

Các panel hữu ích:
- Open findings theo severity và service.
- Actions theo owner/team.
- Items overdue theo age bucket.
- Critical blockers chưa có plan.
- Exceptions active, expiring và expired.
- Exceptions thiếu owner/approver.
- Compensating controls failing.
- Evidence due/stale/expired/invalid.
- Evidence revalidation overdue.
- Items blocked bởi dependency.
- Reopened findings và recurrence.
- Closure rate và verification lead time.
- ORR decisions có điều kiện và outstanding actions.

### Alert cần có hành động

Ví dụ:
- Exception còn 7 ngày tới expiry và chưa có remediation/renewal decision.
- Exception expired nhưng quyền hoặc config vẫn active.
- Evidence critical bị invalid sau deployment.
- Restore evidence quá hạn trước một recovery exercise.
- Owner không acknowledge P1 action trong thời gian policy.
- Compensating control không phát telemetry.
- Finding blocker chưa có owner sau triage window.

Mỗi alert cần chứa ID, owner, scope, due/expiry, risk, evidence link, runbook và escalation route.

### Tránh alert fatigue

- Deduplicate theo item ID.
- Dùng escalation theo mức độ và thời gian.
- Gộp reminder cùng owner nhưng giữ link từng item.
- Suppress chỉ có thời hạn và lý do.
- Không page cho mục low-risk chỉ vì đến review date.
- Tách notification khỏi paging.
- Alert khi trạng thái nguồn không đồng bộ hoặc dữ liệu stale.

Không tắt alert vì danh sách quá dài. Cần xử lý chất lượng backlog, owner và priority.

## 13. Metrics đo hiệu quả quản lý gap, exception và evidence

Metrics nên phản ánh cả số lượng, mức rủi ro, tốc độ xử lý và chất lượng xác minh.

### Gap/action metrics

- Open findings by severity.
- Median và P90 age.
- Overdue rate.
- Time to assign owner.
- Time to triage.
- Time to verified closure.
- Reopen/recurrence rate.
- Percentage có closure evidence.
- Blocked duration.
- Deadline change count.

### Exception metrics

- Active exceptions by risk.
- Expired exceptions still active.
- Exceptions without owner/approver.
- Exceptions due for review.
- Renewal count/age.
- Compensating-control failure rate.
- Revocation time after trigger.
- Percentage with tested revoke procedure.
- Total exception exposure by service.

### Evidence metrics

- Current evidence coverage.
- Evidence due/stale/expired/invalid count.
- Revalidation overdue.
- Average evidence age by control type.
- Evidence link/access failure rate.
- Percentage with provenance/version/scope.
- Percentage superseded after change.
- Revalidation pass/fail rate.

### Không tối ưu sai bằng một KPI duy nhất

- “Zero open findings” có thể khuyến khích đóng sớm.
- “100% evidence current” có thể khuyến khích gia hạn ngày mà không revalidate.
- “Zero exception” có thể khuyến khích không khai báo ngoại lệ.
- “Fast closure” có thể làm giảm chất lượng verification.

Kết hợp tốc độ với quality: verified closure, recurrence, residual risk, exception enforcement và evidence validity.

## 14. Review định kỳ và governance

Theo dõi liên tục cần có nhịp review phù hợp với criticality, exposure và tốc độ thay đổi của service.

### Daily/operational review

Dành cho:
- P0/P1 findings.
- Exception sắp hết hạn hoặc expired.
- Control bù đang fail.
- Evidence critical bị invalid.
- Incident-triggered revalidation.
- Action ảnh hưởng trực tiếp đến SLO/RTO/RPO.

### Weekly service review

- Open/overdue action theo owner.
- Blocker và dependency.
- Exception renewal/remediation.
- Evidence sắp đến hạn.
- Resource/configuration drift.
- Reopened finding.
- Decisions cần service owner.

### Monthly/quarterly governance

- Xu hướng age và overdue.
- Risk acceptance tồn đọng.
- Exception kéo dài hoặc renew nhiều lần.
- Evidence freshness theo control.
- Owner coverage.
- Repeated failure pattern.
- Hiệu quả remediation/automation.
- Thay đổi policy hoặc risk appetite.
- Improvement investment và sponsor.

Cadence thực tế phải được xác định trong governance policy. Service criticality cao cần tần suất dày hơn; không áp dụng lịch cứng cho mọi mục.

### Review phải tạo quyết định

Mỗi kỳ review cần kết thúc bằng:
- Tiếp tục remediation với deadline.
- Reprioritize hoặc assign owner mới.
- Thu hẹp scope hoặc áp dụng mitigation.
- Xin risk acceptance/renewal đúng thẩm quyền.
- Revoke exception.
- Revalidate evidence.
- Chặn release hoặc suspend capability.
- Đầu tư automation hoặc sửa systemic cause.

Ghi decision, rationale, approver và action owner để review sau có thể kiểm tra.

## 15. Ví dụ: exception mTLS quá hạn nhưng integration vẫn hoạt động

Một integration dùng temporary exception vì vendor chưa hỗ trợ mTLS. Exception có expiry ngày 15, nhưng tới ngày 16 service vẫn gửi dữ liệu qua egress rule cũ.

### Phát hiện

Dashboard báo:
- Exception status đã Expired.
- Egress rule vẫn tồn tại.
- Vendor migration action đang Blocked.
- Owner chưa cập nhật renewal.
- Alert destination monitoring vẫn hoạt động.

### Triage và containment

1. Xác minh exception ID, expiry timestamp và scope.
2. Kiểm tra runtime connection và egress policy.
3. Đánh giá dữ liệu/traffic đã gửi sau expiry.
4. Thông báo service owner, security authority và operations.
5. Block flow hoặc chuyển sang fallback theo revoke runbook nếu policy yêu cầu.
6. Bảo toàn audit và transfer evidence.
7. Mở incident nếu có exposure hoặc control violation.

Không tự tạo renewal hồi tố để làm trạng thái hợp lệ. Nếu tiếp tục cần integration, phải có quyết định mới trước khi bật lại.

### Đóng

- Xác minh egress rule đã được gỡ hoặc scope đã chuyển sang cấu hình được phê duyệt.
- Kiểm tra không còn credential/session cũ.
- Lưu audit evidence.
- Cập nhật exception và finding.
- Tạo remediation owner/deadline.
- Revalidate integration security khi mTLS được triển khai.

## 16. Ví dụ: bằng chứng restore hết hiệu lực sau thay đổi database

ORR trước đây đã xác nhận restore test đạt RTO 90 phút. Sau đó service nâng cấp database engine và thay đổi storage class.

### Trigger

Change record liên kết với claim backup/restore. Evidence cũ được đánh dấu Stale vì engine và storage path đã thay đổi.

### Revalidation

- Xác định version database mới.
- Chọn backup tương ứng.
- Thực hiện restore trong environment phù hợp.
- Đo thời gian và recovery point.
- Kiểm tra integrity và application compatibility.
- Chạy business reconciliation.
- Ghi test result và reviewer.

Nếu restore mất 135 phút, criterion 120 phút không đạt. Tạo finding mới hoặc reopen finding liên quan; không giữ trạng thái Verified chỉ vì test cũ từng pass.

## 17. Ví dụ: owner rời team và action bị bỏ quên

Một finding về alert delivery có owner là kỹ sư đã chuyển nhóm. Action đã overdue 20 ngày nhưng không ai nhận notification.

### Xử lý

- Service catalog/on-call directory cho thấy owner cũ không còn phụ trách.
- Team lead được alert về missing accountable owner.
- Chỉ định owner mới và xác nhận acceptance.
- Review lại deadline và impact.
- Test alert delivery bằng rotation hiện hành.
- Cập nhật evidence và closure criteria.
- Ghi lịch sử chuyển owner.

Nếu alert delivery là criterion critical, cần xác minh control hiện tại trước khi chờ action đóng. Không giả định việc đổi tên owner đã khôi phục khả năng paging.

## 18. Mẫu unified tracking record

Mẫu dưới đây minh họa cách liên kết finding, action, exception và evidence. Trong triển khai thực tế, mỗi loại có thể nằm ở hệ thống nguồn riêng; unified view chỉ tham chiếu ID và trạng thái.

~~~yaml
readiness_tracking:
  service: order-api
  owner: commerce-platform
  last_synced_at: "2026-12-01T10:00:00Z"

  findings:
    - id: FIND-ORR-042
      criterion_id: ORR-BKP-004
      title: "Restore duration exceeds target"
      status: in_progress
      priority: high
      impact: "Recovery objective may be missed"
      owner: database-reliability-owner
      assignee: db-operations
      created_at: "2026-11-20T09:00:00Z"
      due_at: "2026-12-08T17:00:00Z"
      review_at: "2026-12-03T10:00:00Z"
      evidence_refs:
        - EV-RESTORE-2026-011
      action_refs:
        - ACT-DB-118
      closure_criteria:
        - "Restore completes within approved RTO"
        - "Integrity and business validation pass"
      closure_evidence: null

  actions:
    - id: ACT-DB-118
      finding_id: FIND-ORR-042
      description: "Optimize restore path and repeat exercise"
      owner: database-reliability-owner
      status: in_progress
      due_at: "2026-12-08T17:00:00Z"
      blocked_by: null

  exceptions:
    - id: EXC-NET-019
      requirement_id: NET-MTLS-004
      status: active
      risk_level: medium
      owner: fulfilment-service-owner
      approver: delegated-security-authority
      expires_at: "2026-12-05T17:00:00Z"
      review_at: "2026-12-03T10:00:00Z"
      compensating_control_refs:
        - CTRL-EGRESS-022
      revocation_runbook: "legacy-integration-revoke"

  evidence:
    - id: EV-RESTORE-2026-011
      claim_id: ORR-BKP-004
      status: stale
      environment: production-equivalent
      artifact_ref: "restore-report-reference"
      collected_at: "2026-10-15T10:00:00Z"
      last_verified_at: "2026-10-15T15:00:00Z"
      review_due_at: "2026-12-01T00:00:00Z"
      stale_reason: "Database engine and storage class changed"
      revalidation_owner: database-reliability-owner
      next_action: "Run restore exercise on current version"

  governance:
    dashboard: "readiness-tracking-dashboard"
    weekly_review_owner: "service-owner"
    escalation_policy: "operational-risk-escalation"
~~~

Các ID, owner, ngày và trạng thái trong mẫu là dữ liệu minh họa. Không dùng mẫu này làm nguồn trạng thái thực nếu issue tracker, exception register hoặc evidence repository là source of truth. Đồng bộ cần ghi freshness và xử lý conflict.

## 19. Quy trình đóng mục và xác minh kết quả

Một item chỉ được đóng khi điều kiện kết thúc đã được đáp ứng, có bằng chứng và người review phù hợp.

### Closure checklist

- Finding/action đúng scope và criterion.
- Remediation đã triển khai theo change process.
- Runtime/actual state đã được kiểm tra.
- Test/verification đạt.
- Evidence có source, version, timestamp và context.
- Compensating control tạm đã được gỡ hoặc chuyển thành control chính thức.
- Exception được revoke/close nếu không còn cần.
- Không còn quyền hoặc resource tạm.
- Owner và reviewer xác nhận.
- Risk register/ORR/evidence index được cập nhật.
- Follow-up cho systemic cause đã được tạo.

### Đóng exception

Ngoại lệ có thể kết thúc bằng:
- Remediated: yêu cầu gốc đã đạt và test pass.
- Revoked: quyền ngoại lệ bị thu hồi do trigger hoặc risk.
- Expired: hết hạn và enforcement đã được xác minh.
- Rejected/Cancelled: chưa áp dụng hoặc request bị từ chối.
- Superseded: được thay bằng decision mới, có link và lịch sử.

Đừng đóng exception chỉ vì ticket migration đã Done. Cần kiểm tra runtime không còn sử dụng cấu hình cũ.

### Đóng evidence issue

Nếu evidence stale:
- Thu thập lại.
- Revalidate và reviewer xác nhận.
- Thay link trong index.
- Đánh dấu bản cũ Superseded.
- Giữ bản lịch sử theo retention.
- Cập nhật claim status.

Nếu evidence invalid và không thể tái tạo, ghi gap rõ ràng và xác định hành động thay thế.

## 20. Dùng xu hướng để cải tiến hệ thống

Theo dõi không chỉ để nhắc từng owner. Dữ liệu qua nhiều chu kỳ giúp tìm nguyên nhân hệ thống tạo ra gap lặp lại.

### Phân tích pattern

- Finding nào thường xuyên bị overdue?
- Control nào có nhiều exception nhất?
- Team nào có nhiều item thiếu owner?
- Evidence loại nào thường stale sau release?
- Test nào thường fail vì môi trường không đại diện?
- Action nào bị block bởi cùng một dependency?
- Exception nào phải renew nhiều lần?
- Runbook nào thường bị reopen sau exercise?
- Handover gap nào tái diễn?
- Có alert nào không phát hiện control failure?

### Chuyển pattern thành cải tiến

Ví dụ:
- Evidence stale sau mỗi deployment → tự động gắn change event với evidence cần revalidation.
- Exception quá hạn do không có expiry enforcement → tích hợp policy engine và revoke workflow.
- Action thiếu owner → bắt buộc owner khi tạo finding và đồng bộ service catalog.
- Restore test trễ do thiếu môi trường → đầu tư recovery test environment.
- Alert delivery fail sau rotation → tự động test paging khi lịch on-call thay đổi.
- Finding lặp lại do runbook không rõ → tổ chức usability exercise với người vận hành mới.

### Đo hiệu quả cải tiến

So sánh trước/sau:
- Overdue rate.
- Median/P90 age.
- Reopen rate.
- Exception renewal rate.
- Expired-active exception count.
- Evidence freshness coverage.
- Time to revalidate.
- Time to revoke after trigger.
- Percentage of actions closed with verified evidence.

Không chỉ đo số ticket đã đóng; cần đo rủi ro giảm và khả năng vận hành được cải thiện.

## 21. Đưa tracking vào Operational Readiness Review

ORR cần xác nhận cơ chế quản lý sau review đã sẵn sàng, không chỉ kiểm tra trạng thái tại ngày họp.

Các câu hỏi cần trả lời:

- Finding, action, exception và evidence có được phân biệt rõ không?
- Có source of truth và stable ID cho từng loại không?
- Mỗi item có accountable owner và reviewer phù hợp không?
- Priority phản ánh impact, exposure và non-waivable criteria không?
- Due date, review date, remediation deadline và expiry có ý nghĩa riêng không?
- Overdue và aging có dashboard/bucket không?
- Exception có cảnh báo trước expiry và enforcement khi hết hạn không?
- Có phát hiện exception expired nhưng quyền/cấu hình vẫn active không?
- Evidence có freshness, scope, version và provenance không?
- Change/incident có trigger revalidation cho evidence bị ảnh hưởng không?
- Evidence stale/invalid có owner và revalidation plan không?
- Closure yêu cầu test, reviewer và closure evidence không?
- Reopened item có giữ lịch sử và phân tích recurrence không?
- Escalation path có rõ khi owner trễ hoặc không còn phù hợp không?
- Metrics có đo quality và residual risk, không chỉ số lượng đóng không?
- Governance review có tạo decision, owner và deadline không?
- Có quy trình xử lý data sync stale/conflict giữa các hệ thống không?

### Trạng thái readiness

| Trạng thái | Điều kiện liên quan đến tracking |
|---|---|
| **Ready** | Register, owner, deadline, alert, exception expiry enforcement và evidence revalidation workflow đã được kiểm chứng |
| **Ready with actions** | Có gap theo dõi được, risk/exception hợp lệ, owner và deadline rõ, control bù còn hiệu lực |
| **Not ready** | Không biết ai sở hữu gap, exception expired vẫn active, evidence critical invalid hoặc không có cơ chế escalation/closure |

ORR cần lưu snapshot/index của trạng thái tại thời điểm quyết định và tiếp tục theo dõi các mục mở. Snapshot lịch sử không thay thế live register sau go-live.

## 22. Những sai lầm thường gặp

**Chỉ theo dõi ticket, không theo dõi criterion.** Ticket Done nhưng yêu cầu vẫn chưa đạt. Cần closure criteria và verification evidence.

**Gộp gap với exception.** Việc chấp nhận rủi ro bị hiểu nhầm thành kỹ thuật đã sửa. Giữ trạng thái riêng.

**Không có accountable owner.** Nhiều người cùng tham gia nhưng không ai chịu trách nhiệm. Mỗi item cần một owner.

**Chỉ nhìn số lượng overdue.** Một mục P3 và một exception security expired có mức tác động khác nhau. Ưu tiên theo risk và exposure.

**Dời deadline không giữ lịch sử.** Rủi ro bị che bởi ngày mới. Ghi old/new date, rationale và approver.

**Đổi ngày evidence mà không revalidate.** Bằng chứng cũ bị trình bày như mới. Cần test/observation và artifact mới.

**Chỉ cảnh báo trước expiry, không enforce sau expiry.** Quyền vẫn active dù record hết hạn. Cần revoke workflow và xác minh runtime.

**Đóng finding khi mitigation hoạt động.** Workaround có thể giảm impact nhưng gap vẫn còn. Dùng trạng thái Mitigated riêng.

**Không liên kết change với evidence.** Evidence không stale khi architecture đã thay đổi. Cần impact mapping và trigger revalidation.

**Không giữ lịch sử.** Không thể biết ai đổi owner, deadline hoặc decision. Cần audit trail và version history.

**Tối ưu closure rate.** Đội có thể đóng sớm hoặc chia nhỏ ticket. Đo verified closure, recurrence và residual risk.

**Không xử lý sync failure.** Dashboard tổng hợp hiển thị trạng thái cũ. Cần freshness indicator và alert cho source không cập nhật.

## Kết luận

Theo dõi điểm chưa đạt, ngoại lệ quá hạn và bằng chứng hết hiệu lực cần một register có liên kết rõ giữa criterion, finding, action, risk, exception và evidence. Mỗi mục cần owner, priority, deadline, review date, trạng thái và điều kiện đóng. Exception phải được theo dõi đến expiry và enforcement thực tế; evidence phải được đánh giá theo change, incident và freshness trigger, sau đó revalidate bằng kết quả mới.

Một quy trình tốt không đóng mục chỉ vì người thực hiện báo hoàn thành. Nó yêu cầu kiểm tra actual state, đối chiếu acceptance criteria, lưu closure evidence và reviewer decision. Khi dashboard, escalation, governance review và phân tích xu hướng hoạt động cùng nhau, đội có thể phát hiện rủi ro tồn đọng sớm, thu hồi ngoại lệ đúng lúc và giữ hồ sơ Operational Readiness phản ánh đúng trạng thái dịch vụ trong suốt vòng đời vận hành.

