# Quản lý điểm tồn đọng và người sở hữu sau bàn giao

Một dịch vụ có thể đã hoàn tất triển khai và được đội vận hành tiếp nhận nhưng vẫn còn những việc chưa xong: cảnh báo cần tinh chỉnh, dashboard thiếu một góc nhìn, capacity cần tăng trước mùa cao điểm, runbook còn bước thủ công, một lỗi ít gặp đang chờ sửa hoặc một rủi ro đã được chấp nhận có thời hạn. Nếu các điểm này chỉ nằm trong ghi chú cuộc họp hoặc trí nhớ của người bàn giao, chúng dễ bị bỏ quên sau khi nhóm dự án chuyển sang công việc khác.

Quản lý điểm tồn đọng sau bàn giao là quá trình ghi nhận, phân loại, ưu tiên, giao trách nhiệm, theo dõi và xác minh việc đóng từng vấn đề còn mở. Mỗi điểm cần có một owner chịu trách nhiệm tới kết quả, người hoặc nhóm thực hiện, mức độ ảnh hưởng, thời hạn, tiêu chí hoàn tất, bằng chứng và đường escalation. Khi một điểm chưa thể khắc phục ngay, tổ chức phải ghi rõ rủi ro còn lại, biện pháp bù, người có thẩm quyền chấp nhận và thời điểm đánh giá lại.

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, bàn giao chỉ bền vững khi trách nhiệm tiếp tục sau ngày go-live được xác định rõ. Module học đánh giá mức sẵn sàng vận hành từ ownership, SLI/SLO và năng lực hệ thống đến cảnh báo, runbook và ứng phó sự cố. Vì vậy, các finding từ Operational Readiness Review (ORR), việc chưa hoàn tất trong cutover, giới hạn vận hành và hành động cải tiến phải đi vào một quy trình quản lý có thể truy vết. Đội tiếp nhận cần biết việc gì còn mở, ai chịu trách nhiệm, điều gì có thể ảnh hưởng tới dịch vụ và khi nào cần escalte hoặc xem xét lại quyết định.

## 1. Điểm tồn đọng sau bàn giao là gì?

### 1.1. Các loại điểm tồn đọng thường gặp

Điểm tồn đọng có thể đến từ nhiều giai đoạn: thiết kế, kiểm thử, ORR, go-live, hypercare, incident hoặc vận hành thường nhật. Ví dụ:

| Loại | Ví dụ | Cách quản lý chính |
|---|---|---|
| Defect/known issue | Lỗi hiển thị hiếm gặp, race condition chưa ảnh hưởng critical path | Severity, workaround, fix owner, release target và regression test |
| Reliability gap | Alert thiếu tín hiệu, failover chưa đạt RTO | Risk assessment, mitigation, exercise và acceptance evidence |
| Observability gap | Dashboard thiếu latency theo region, trace chưa nối được dependency | Monitoring owner, metric/query, deadline và validation |
| Runbook/documentation gap | Thiếu bước xử lý DLQ hoặc contact escalation cũ | Documentation owner, reviewer và tabletop |
| Capacity/performance work | Headroom thấp, queue drain chậm ở tải cao | Capacity owner, threshold, forecast và load test |
| Security/access finding | Quyền tạm chưa thu hồi, credential rotation chưa hoàn tất | Security/IAM owner, containment, due date và audit proof |
| Data/recovery action | Reconciliation còn thủ công, restore test cần lặp lại | Data owner, integrity criteria và recovery exercise |
| Vendor/dependency follow-up | Chờ provider xác nhận quota hoặc lịch deprecation | Integration owner, external case reference và escalation |
| Operational improvement | Tự động hóa tác vụ đang chạy thủ công có kiểm soát | Product/operations backlog và benefit measure |
| Handover action | Chưa hoàn tất đào tạo đội trực hoặc cấp quyền đọc dashboard | Receiving owner, acceptance criteria và completion evidence |

Không phải mọi điểm tồn đọng đều là defect. Một số là rủi ro, giả định chưa xác minh, công việc cải tiến hoặc phụ thuộc bên ngoài. Phân loại đúng giúp chọn cơ chế xử lý và thẩm quyền phù hợp.

### 1.2. Phân biệt finding, action, risk và accepted risk

- **Finding:** điều được phát hiện qua review, test, incident hoặc vận hành; có thể là lỗi, thiếu kiểm soát hoặc bằng chứng chưa đủ.
- **Action item:** công việc cụ thể được tạo để xử lý finding hoặc cải thiện trạng thái.
- **Risk:** khả năng một sự kiện xảy ra và gây tác động trong điều kiện hiện tại.
- **Accepted risk:** rủi ro còn lại được người có thẩm quyền chấp nhận theo phạm vi và thời hạn xác định.
- **Known issue:** vấn đề đã được hiểu và ghi nhận, thường có workaround hoặc giới hạn đã biết.
- **Dependency:** việc cần một nhóm, nhà cung cấp hoặc thay đổi khác hoàn tất trước khi action có thể đóng.

Một finding có thể sinh nhiều action; một action có thể giảm nhiều risk; accepted risk không đồng nghĩa action đã hoàn tất. Nếu rủi ro cần được xem xét lại vào một ngày cụ thể, phải tạo reminder/review action có owner thay vì chỉ ghi ngày trong phần mô tả.

### 1.3. Không để điểm tồn đọng biến mất khi đổi công cụ hoặc đội

Điểm tồn đọng có thể xuất hiện trong ORR, issue tracker, incident system, change record, spreadsheet hoặc email. Chọn một nơi quản lý chính thức cho từng loại hoặc một backlog liên kết; giữ ID nguồn và quan hệ giữa các bản ghi. Khi chuyển từ project tracker sang operations backlog, xác minh số lượng, owner, trạng thái, deadline và evidence reference đã được chuyển đầy đủ.

Không đóng item ở hệ thống cũ chỉ vì đã tạo một ticket mới. Chỉ đánh dấu transferred/accepted khi đội nhận xác nhận ticket mới chứa đầy đủ context và có owner cụ thể.

## 2. Tạo và duy trì một register điểm tồn đọng

### 2.1. Một bản ghi có thể hành động

Mỗi item nên có tối thiểu:

- ID duy nhất và tiêu đề mô tả vấn đề.
- Nguồn phát hiện: ORR, test, release, incident, audit hoặc vận hành.
- Service, component, environment, region, tenant hoặc journey liên quan.
- Mô tả hiện trạng, evidence và điều kiện tái hiện nếu có.
- Tác động hiện tại và hậu quả nếu không xử lý.
- Severity/priority và rationale.
- Accountable owner, delivery owner/assignee và reviewer khi cần.
- Due date, target milestone và trạng thái.
- Workaround/mitigation, dependency và escalation path.
- Acceptance criteria và bằng chứng đóng.
- Risk acceptance reference/expiry nếu được chấp nhận tạm thời.

Tiêu đề nên mô tả kết quả cần đạt. “Monitoring” quá chung; “Bổ sung alert cho oldest payment queue age và xác minh paging tới secondary on-call” cho biết phạm vi và hành động cụ thể hơn.

### 2.2. Gắn item với dịch vụ và hành trình

Liên kết điểm tồn đọng với service catalog, component, dependency và business journey. Một lỗi ở queue consumer có thể ảnh hưởng tạo đơn, thanh toán hoặc fulfillment. Ghi rõ SLI/SLO và nhóm người dùng bị ảnh hưởng để người ưu tiên hiểu tác động vận hành.

Nếu item liên quan nhiều dịch vụ, chỉ định một accountable owner điều phối và liệt kê contributing teams. Không giao trách nhiệm chung chung cho “mọi nhóm liên quan”.

### 2.3. Bảo toàn bằng chứng và lịch sử

Lưu reference tới log/trace, dashboard, test report, incident timeline, decision record hoặc ORR finding. Evidence cần có timestamp, scope, version và nguồn. Không đưa secret hoặc dữ liệu khách hàng không cần thiết vào ticket; dùng link tới repository có quyền kiểm soát.

Ghi lịch sử thay đổi priority, owner, due date, risk status và quyết định. Nếu deadline được dời, giữ lý do, người phê duyệt và tác động của việc trì hoãn.

### 2.4. Trạng thái vòng đời

Một workflow tham khảo:

| Trạng thái | Ý nghĩa | Điều kiện chuyển tiếp |
|---|---|---|
| New | Vừa ghi nhận, chưa triage | Có mô tả và nguồn phát hiện |
| Triaged | Đã phân loại và đánh giá tác động | Severity, priority và owner sơ bộ được xác định |
| Assigned | Có accountable owner và người thực hiện | Owner xác nhận nhận việc |
| In progress | Đang xử lý | Có kế hoạch và tiến độ |
| Blocked | Bị chặn bởi dependency/quyết định/quyền | Có blocker owner và escalation date |
| Mitigated | Đã giảm tác động bằng workaround/control | Mitigation được kiểm tra và có expiry/review |
| Ready for verification | Công việc hoàn thành, chờ xác minh | Evidence được đính kèm và reviewer được chỉ định |
| Closed | Đạt acceptance criteria | Verifier chấp nhận evidence |
| Accepted risk | Rủi ro còn lại được chấp nhận có thời hạn | Có approver, scope, mitigation và review/expiry date |
| Reopened | Vấn đề tái diễn hoặc xác minh không đạt | Có evidence mới và owner được thông báo |

Không chuyển sang Closed chỉ vì code đã merge, ticket đã triển khai hoặc người thực hiện nói “done”. Cần xác minh kết quả trong môi trường và phạm vi có liên quan.

## 3. Ưu tiên theo rủi ro và tác động vận hành

### 3.1. Đánh giá impact

Xem xét tác động lên:

- Availability và khả năng hoàn tất critical business journey.
- Confidentiality, integrity, privacy và quyền truy cập.
- Dữ liệu, giao dịch, tiền, trạng thái không thể đảo ngược.
- SLO/error budget và customer experience.
- Blast radius theo service, region, tenant và dependency.
- Khả năng phát hiện, workaround và thời gian phục hồi.
- Nghĩa vụ pháp lý, hợp đồng, audit hoặc cam kết khách hàng.

Một item có tần suất thấp vẫn có thể ưu tiên cao nếu hậu quả nghiêm trọng hoặc khó phát hiện. Ngược lại, một lỗi dễ nhìn thấy nhưng chỉ ảnh hưởng dashboard nội bộ có thể có mức ưu tiên thấp hơn, tùy bối cảnh.

### 3.2. Đánh giá likelihood và exposure

Likelihood có thể dựa trên tần suất quan sát, điều kiện kích hoạt, xu hướng telemetry, lịch sử incident và mức độ phụ thuộc. Exposure cho biết dịch vụ đang ở trong trạng thái có thể gặp rủi ro trong bao lâu và có bao nhiêu traffic/tài sản chịu ảnh hưởng.

Không gán xác suất chính xác giả tạo khi không có dữ liệu. Dùng mô tả định tính có rationale, ghi assumptions và cập nhật khi có evidence mới.

### 3.3. Ưu tiên có xét đến urgency và time sensitivity

Một số action cần hoàn tất trước mốc cụ thể: certificate sắp hết hạn, provider ngừng API, quota sắp chạm ngưỡng, mùa cao điểm bắt đầu hoặc quyền tạm sắp hết hiệu lực. Due date cần phản ánh thời điểm rủi ro trở nên không chấp nhận được, không chỉ thời gian đội phát triển ước lượng.

### 3.4. Ma trận ưu tiên tham khảo

| Mức | Đặc điểm | Hành động quản lý |
|---|---|---|
| P0/Critical | Tác động đang xảy ra hoặc có thể gây mất an toàn/dữ liệu nghiêm trọng; không có mitigation đáng tin | Kích hoạt incident/escalation; owner ngay; containment và quyết định Go/No-go theo policy |
| P1/High | Ảnh hưởng critical journey, SLO, security hoặc recovery; mitigation yếu hoặc time-sensitive | Kế hoạch ưu tiên cao, due date ngắn, review thường xuyên và escalation nếu trễ |
| P2/Medium | Tác động giới hạn, có workaround đã xác minh nhưng vẫn tạo operational risk | Đưa vào sprint/maintenance plan có owner và deadline |
| P3/Low | Cải tiến hoặc vấn đề nhỏ, không tạo rủi ro đáng kể hiện tại | Xử lý theo capacity/backlog planning và theo dõi aging |

Tên mức và SLA phải ánh xạ với severity model chính thức của tổ chức. P0/P1 không thay thế quy trình incident nếu vấn đề đang gây ảnh hưởng thực tế.

### 3.5. Không chỉ sắp xếp theo điểm số

Risk score hỗ trợ thảo luận nhưng không thay thế hard gate. Một finding vi phạm policy hoặc điều kiện bắt buộc không thể bị đẩy xuống chỉ vì tổng điểm thấp. Người quản lý backlog phải nêu rationale khi thay đổi thứ tự ưu tiên và lưu người phê duyệt nếu thay đổi làm tăng exposure.

## 4. Giao owner và xác định trách nhiệm sau bàn giao

### 4.1. Mỗi item cần một accountable owner

Accountable owner chịu trách nhiệm bảo đảm item được xử lý hoặc được đưa ra quyết định đúng thẩm quyền. Có thể giao một team làm delivery, nhưng một người/role cụ thể phải chịu trách nhiệm điều phối và báo cáo trạng thái.

Phân biệt:

- **Accountable owner:** chịu trách nhiệm cuối cùng về kết quả và quyết định tiếp theo.
- **Assignee/delivery owner:** thực hiện công việc kỹ thuật hoặc điều phối nhà cung cấp.
- **Reviewer/verifier:** kiểm tra acceptance criteria và evidence.
- **Risk approver:** chấp nhận residual risk nếu policy cho phép.
- **Dependency owner:** xử lý phần việc cần thiết từ nhóm khác.

Một item có thể có nhiều contributor nhưng chỉ nên có một accountable owner để tránh trách nhiệm bị phân tán.

### 4.2. Owner phải xác nhận nhận trách nhiệm

Gán tên vào trường owner chưa đủ. Người nhận cần xác nhận:

- Hiểu vấn đề, impact và scope.
- Có quyền, kỹ năng và capacity để xử lý hoặc biết cách yêu cầu hỗ trợ.
- Đồng ý với due date và acceptance criteria.
- Biết người phê duyệt và đường escalation.
- Có quyền truy cập evidence và hệ thống liên quan.
- Hiểu điều kiện mitigation/accepted risk trong thời gian chờ xử lý.

Nếu owner không thể nhận, item ở trạng thái chưa có owner và phải được escalate tới service owner/manager. Không xem bàn giao là hoàn tất khi các điểm high-risk chưa có người nhận rõ.

### 4.3. Handover giữa nhóm dự án và nhóm vận hành

Nhóm bàn giao cần chuyển context, evidence, lịch sử quyết định và workaround. Nhóm tiếp nhận cần xác nhận khả năng vận hành và nhận các action thuộc phạm vi của mình. Với action cần thay đổi sản phẩm, service owner có thể giữ accountability trong khi product/engineering team làm delivery.

Không mặc định đội vận hành phải sửa mọi defect. Có thể đội vận hành chịu trách nhiệm phát hiện, containment và escalation, còn nhóm phát triển chịu trách nhiệm fix. Ranh giới này cần được ghi rõ.

### 4.4. Vai trò của các owner chuyên môn

| Loại điểm tồn đọng | Accountable owner thường phù hợp | Contributor/reviewer có thể cần |
|---|---|---|
| Alert/dashboard | Service/SRE owner | Observability/platform team, on-call reviewer |
| Capacity/performance | Service/platform owner | Performance engineer, database owner, vendor |
| Security/access | Security/IAM owner hoặc service owner theo policy | Security reviewer, platform, identity team |
| Data/recovery | Data owner/DBA hoặc service owner | Application team, SRE, compliance |
| Runbook/handover | Operations owner | Subject matter expert, support lead |
| Defect trong ứng dụng | Engineering/service owner | QA, product owner, operations verifier |
| Vendor dependency | Integration/vendor owner | Procurement/vendor management, technical owner |
| Risk acceptance | Vai trò có thẩm quyền theo policy | Risk owner, security/data/business owner |

Bảng chỉ mang tính định hướng; authority matrix chính thức của tổ chức quyết định ai được nhận và chấp nhận rủi ro.

## 5. Đặt acceptance criteria và deadline rõ ràng

### 5.1. Viết tiêu chí đóng theo kết quả

Acceptance criteria phải mô tả trạng thái có thể kiểm chứng. Ví dụ:

- Alert mới firing khi synthetic test vượt ngưỡng và được primary/secondary on-call acknowledge.
- Restore drill hoàn tất trong RTO và invariant dữ liệu không có mismatch chưa phân loại.
- Quyền JIT hết hạn được thu hồi; audit record cho thấy không còn grant/session ngoài scope.
- Runbook được một người trực không phải tác giả thực hiện thành công trong tabletop.
- Capacity test đạt workload mục tiêu với headroom đã được owner xác nhận.

“Cập nhật dashboard”, “sửa alert” hoặc “xử lý xong” là mô tả công việc, chưa phải tiêu chí chứng minh kết quả.

### 5.2. Due date dựa trên exposure

Deadline nên xem xét:

- Mức độ nghiêm trọng và thời gian có thể chịu rủi ro.
- Ngày phát hành, traffic ramp, peak season hoặc contract deadline.
- Thời gian cần để kiểm thử, review và triển khai.
- Dependency, change window và năng lực đội thực hiện.
- Thời hạn của mitigation hoặc risk acceptance.

Nếu deadline không thực tế, owner phải đề xuất ngày mới kèm mitigation và risk impact; không tự dời mà không ghi nhận.

### 5.3. SLA phản hồi và xử lý backlog

Tổ chức có thể định nghĩa target cho triage, owner assignment, mitigation, resolution và verification theo priority. Ví dụ minh họa:

| Priority | Triage/owner | Cập nhật | Kế hoạch xử lý |
|---|---|---|---|
| Critical | Ngay theo incident/escalation policy | Liên tục theo incident cadence | Containment ngay; xử lý theo incident/change control |
| High | Trong ngày làm việc hoặc target policy | Ít nhất mỗi ngày làm việc khi còn mở | Kế hoạch có mốc gần và escalation khi trễ |
| Medium | Trong chu kỳ triage đã định | Theo cadence backlog | Gắn sprint/maintenance milestone |
| Low | Theo lịch backlog review | Theo chu kỳ review | Xử lý theo capacity và giá trị |

Không coi ví dụ này là SLA mặc định. Dùng policy nội bộ, coverage ngoài giờ và criticality của dịch vụ để đặt thời gian thực tế.

### 5.4. Theo dõi blocked item

Blocked item phải ghi lý do cụ thể, dependency owner, ngày cần phản hồi và phương án tạm thời. Nếu phụ thuộc vendor, lưu case ID, contact, promised response và escalation path. Nếu bị chặn bởi approval hoặc quyền, chỉ định người có thẩm quyền xử lý.

Blocked không phải trạng thái để che giấu việc không có tiến triển. Đặt ngày review lại và trigger escalation nếu dependency không phản hồi.

## 6. Quản lý mitigation và accepted risk

### 6.1. Mitigation trong khi chờ fix

Mitigation giảm khả năng hoặc tác động trong thời gian item chưa được giải quyết. Ví dụ:

- Giảm traffic hoặc tắt feature flag.
- Tăng giám sát thủ công cho một metric.
- Giới hạn batch/concurrency để tránh quá tải.
- Dùng read-only/degraded mode.
- Thêm bước kiểm tra trước khi chạy thao tác nguy hiểm.
- Tăng tần suất backup/verification trong thời gian ngắn.
- Giữ một operator có kinh nghiệm trong cửa sổ trực.

Mitigation cần owner, hướng dẫn, phạm vi, thời hạn và bằng chứng đã hoạt động. Một ghi chú “cần chú ý” không phải mitigation.

### 6.2. Accepted risk phải có người chấp nhận đúng thẩm quyền

Risk owner quản lý và giảm thiểu rủi ro; risk approver là người có thẩm quyền chấp nhận phần rủi ro còn lại. Hai vai trò có thể khác nhau. Ghi rõ:

- Mô tả rủi ro, cause và affected asset/journey.
- Likelihood, impact, blast radius và assumptions.
- Existing controls và residual risk.
- Mitigation/monitoring trong thời gian chấp nhận.
- Người chịu trách nhiệm xử lý dài hạn.
- Người chấp nhận theo authority matrix.
- Scope, tenant/region/version và thời hạn.
- Expiry/review date và trigger thu hồi acceptance.

Không dùng accepted risk để bỏ qua policy bắt buộc hoặc che một blocker không được waiver.

### 6.3. Accepted risk có thời hạn

Đặt ngày hết hạn hoặc sự kiện buộc review, ví dụ trước khi mở traffic 100%, trước peak season, trước ngày provider deprecate API hoặc sau lần diễn tập tiếp theo. Khi hết hạn, trạng thái cần được review lại; không tự động gia hạn.

### 6.4. Khi mitigation mất hiệu lực

Nếu workaround không còn hoạt động, traffic tăng vượt scope, alert không còn nhận được hoặc dependency thay đổi, đánh giá lại risk ngay. Có thể cần nâng priority, dừng rollout, mở incident hoặc thu hồi quyết định Conditional Go.

### 6.5. Không đóng action bằng cách chuyển thành accepted risk

Accepted risk là quyết định quản lý rủi ro, không phải bằng chứng đã khắc phục. Giữ liên kết giữa risk record và action dài hạn. Khi action hoàn tất, đánh giá residual risk còn lại và đóng acceptance theo đúng thẩm quyền.

## 7. Theo dõi tiến độ, aging và escalation

### 7.1. Review cadence theo mức rủi ro

Backlog cần được review theo cadence phù hợp. Critical/high items cần xem thường xuyên hơn low-priority improvements. Cuộc review nên trả lời:

- Item nào mới phát sinh hoặc thay đổi impact?
- Owner có còn phù hợp và đã xác nhận không?
- Deadline/mitigation có còn hiệu lực?
- Có dependency hoặc blocker mới?
- Có evidence tiến độ hay chỉ cập nhật trạng thái?
- Có cần nâng/hạ priority hoặc escalate?
- Item nào đủ điều kiện verification/closure?

### 7.2. Aging và overdue

Theo dõi tuổi item từ ngày phát hiện và thời gian ở từng trạng thái. Một item Medium có thể trở thành High khi tồn tại lâu, traffic tăng hoặc workaround không còn đáng tin. Báo cáo aging theo priority, service, owner và loại finding.

Overdue phải kích hoạt review, không chỉ đổi màu trên dashboard. Owner cần giải thích nguyên nhân, exposure trong thời gian trễ, mitigation hiện tại và ngày hoàn thành mới được phê duyệt.

### 7.3. Escalation theo trigger

Escalate khi:

- Không có accountable owner sau thời hạn assignment.
- Priority cao không được triage hoặc mitigation đúng target.
- Due date có nguy cơ trễ và residual risk tăng.
- Mitigation thất bại hoặc không còn hiệu lực.
- Một dependency team/vendor không phản hồi.
- Finding vi phạm policy hoặc ảnh hưởng SLO/customer journey.
- Risk acceptance sắp hết hạn hoặc approver không còn thẩm quyền.
- Item tái diễn sau khi đã đóng.

Escalation cần chỉ rõ người nhận, quyết định cần có và thời điểm phản hồi. Không chỉ thêm nhiều người vào ticket mà không yêu cầu hành động cụ thể.

### 7.4. Metrics cho backlog

Dashboard backlog có thể hiển thị:

- Số item mở theo priority/type/service.
- Item chưa có owner hoặc chưa được owner accept.
- Overdue và aging distribution.
- Thời gian từ finding tới triage, assignment, mitigation và closure.
- Số item blocked và thời gian blocked.
- Accepted risk sắp hết hạn.
- Reopened rate và recurrence.
- Finding phát sinh sau go-live so với ORR.
- Tỷ lệ closure có evidence được verifier chấp nhận.

Không dùng số lượng ticket đóng làm thước đo duy nhất. Đóng nhanh nhưng thiếu verification có thể làm tăng reopened rate và rủi ro.

## 8. Xác minh và đóng điểm tồn đọng

### 8.1. Ready for verification

Người thực hiện chuyển item sang Ready for verification khi:

- Thay đổi/fix đã được triển khai ở scope cần thiết.
- Test/evidence đã được đính kèm.
- Monitoring và rollback/contingency đã được cập nhật nếu cần.
- Các dependency liên quan đã hoàn tất hoặc được ghi rõ.
- Không còn việc phụ thuộc chưa được nhận diện.

### 8.2. Verifier độc lập khi cần

Với security, data integrity, recovery, access hoặc critical journey, nên có verifier độc lập với người thực hiện. Verifier kiểm tra acceptance criteria, evidence source, environment/version và tác động downstream.

### 8.3. Điều kiện đóng

Chỉ đóng khi:

- Acceptance criteria đạt và có bằng chứng.
- Workaround tạm thời đã được gỡ hoặc chuyển thành quy trình chính thức có owner.
- Risk record được cập nhật và acceptance cũ được đóng/reassess nếu phù hợp.
- Dashboard, alert, runbook và service catalog phản ánh trạng thái mới.
- Người tiếp nhận biết thay đổi và các nhóm liên quan được thông báo.
- Không còn dependency hoặc follow-up chưa có owner.

Nếu chỉ một phần được khắc phục, tách phần còn lại thành item mới liên kết; không đóng toàn bộ record để làm backlog sạch.

### 8.4. Reopen khi vấn đề tái diễn

Reopen khi fix không giải quyết root cause, issue tái hiện, mitigation thất bại hoặc evidence trước đó không đúng scope. Ghi lý do, link incident mới, impact và quyết định priority. Không coi reopened là lỗi của người báo cáo; đó là tín hiệu quy trình verification cần cải thiện.

## 9. Quy trình quản lý điểm tồn đọng sau bàn giao

### Bước 1: Thu thập và đối chiếu

Tập hợp ORR findings, release deviations, incident follow-ups, test defects, security/data actions, vendor dependencies và hypercare notes. Kiểm tra duplicate và giữ source ID.

### Bước 2: Triage và phân loại

Xác định defect, risk, action, accepted risk, improvement hoặc dependency. Đánh giá impact, likelihood, exposure, time sensitivity và policy gate.

### Bước 3: Chỉ định owner

Chọn accountable owner, assignee, verifier và approver khi cần. Yêu cầu owner xác nhận scope, quyền, capacity, due date và acceptance criteria.

### Bước 4: Chọn cách xử lý

Quyết định fix ngay, mitigation, defer có điều kiện, chuyển thành accepted risk theo policy hoặc escalate. Ghi rationale và authority.

### Bước 5: Đưa vào backlog chính thức

Liên kết ticket với service, ORR, release/incident, evidence và dependency. Chuyển context từ nhóm bàn giao sang nhóm tiếp nhận.

### Bước 6: Theo dõi và review

Review theo priority/cadence, cập nhật aging, blocker, mitigation và risk exposure. Escalate theo trigger.

### Bước 7: Xác minh closure

Reviewer kiểm tra acceptance criteria và evidence. Cập nhật runbook/monitoring/service record và thông báo owner liên quan.

### Bước 8: Rà soát hiệu quả sau bàn giao

Theo dõi recurrence, reopened, overdue, SLI/SLO và các incident liên quan. Dùng xu hướng để cải thiện ORR và tiêu chí readiness cho release tiếp theo.

## 10. Ví dụ: bàn giao dịch vụ Order API còn ba điểm mở

Giả sử sau ORR và hypercare, Order API được phép tiếp tục với phạm vi production đã duyệt. Còn ba điểm:

1. Alert cho tuổi payment queue chưa paging tới secondary on-call.
2. Restore drill đạt RPO nhưng thời gian drain backlog vượt mục tiêu.
3. Một dashboard phụ thiếu phân tách latency theo region.

### 10.1. Phân loại và ưu tiên

Alert secondary có thể làm chậm phát hiện khi primary không phản hồi, nên cần đánh giá theo on-call coverage và incident impact. Backlog drain ảnh hưởng recovery objective, có thể là High nếu payment journey bị kéo dài. Dashboard phụ là Medium/Low nếu dashboard SLI chính và alert critical đã đủ.

### 10.2. Giao owner

Service/SRE owner chịu accountability cho alert; observability engineer thực hiện cấu hình và on-call lead xác minh paging. Platform/data owner chịu trách nhiệm backlog drain; DBA và application team hỗ trợ capacity/replay test. Dashboard phụ giao cho monitoring owner với deadline theo backlog.

### 10.3. Mitigation và decision

Trong khi alert secondary chưa xong, có thể áp dụng quy trình kiểm tra thủ công theo cadence ngắn, chỉ khi owner xác nhận khả thi và risk approver chấp nhận có thời hạn. Với backlog drain, giới hạn traffic hoặc concurrency theo capacity đã kiểm chứng và theo dõi oldest message age. Không được coi workaround là giải pháp lâu dài.

Nếu policy yêu cầu alert critical phải page hai cấp trước khi handoff, đây là blocker và cần No-go cho chuyển giao tương ứng. Nếu policy cho phép mitigation tạm thời, ghi Conditional Go với expiry và trigger dừng.

### 10.4. Đóng item

Alert chỉ đóng sau khi test page tới primary/secondary và xác nhận acknowledgement/escalation. Backlog action chỉ đóng sau khi recovery drill ở tải đại diện đạt target và business journey được đối soát. Dashboard action đóng khi metric đúng region, query được review và người trực tìm được thông tin trong tabletop.

Ví dụ cho thấy các điểm tồn đọng phải được ưu tiên theo tác động, có owner và acceptance evidence riêng; không nên dùng một quyết định tổng thể để bỏ qua khác biệt giữa chúng.

## 11. Mẫu backlog register và handover record

### 11.1. Mẫu backlog item

```yaml
handover_action:
  id: <unique-id>
  title: <outcome-oriented-title>
  source: <orr-release-incident-test-audit-operations>
  service: <service-name>
  component_journey: <component-or-business-journey>
  type: <defect-risk-action-improvement-dependency>
  description: <observed-condition-and-impact>
  evidence: <source-reference-with-timestamp>
  priority: <critical-high-medium-low>
  accountable_owner: <named-role-or-person-reference>
  assignee: <delivery-owner>
  verifier: <verification-owner>
  risk_approver: <if-applicable>
  due_date: <date-with-timezone-if-needed>
  status: <new-triaged-assigned-in-progress-blocked-mitigated-ready-for-verification-closed>
  mitigation: <control-and-scope-or-none>
  dependency: <dependency-owner-and-reference-or-none>
  acceptance_criteria:
    - <measurable-verifiable-condition>
  closure_evidence: <reference-or-pending>
  risk_acceptance:
    reference: <record-id-or-none>
    expires_at: <date-or-none>
  escalation:
    trigger: <condition>
    target: <role>
```

### 11.2. Mẫu handover acceptance

```yaml
handover_follow_up:
  service: <service-name>
  handover_date: <timestamp>
  receiving_owner: <service-or-operations-owner>
  backlog_reference: <canonical-board-or-register>
  open_items_count: <count>
  critical_high_items: <count-and-reference>
  unassigned_items: <count-and-escalation>
  accepted_risks: <risk-reference-list>
  next_review: <date-and-owner>
  acceptance:
    scope_received: <confirmed-scope>
    access_confirmed: <yes-no-and-evidence>
    owner_acknowledged: <yes-no>
    unresolved_conditions: <list-or-none>
    approver: <authorized-role>
```

Mẫu chỉ là cấu trúc tham khảo; áp dụng field và priority theo hệ thống quản lý chính thức. Không ghi secret, customer payload hoặc thông tin cá nhân không cần thiết vào backlog.

### 11.3. Mẫu báo cáo backlog định kỳ

| Chỉ số | Giá trị kỳ này | Kỳ trước | Diễn giải/action |
|---|---:|---:|---|
| Open items | `<count>` | `<count>` | Xu hướng backlog tổng |
| Critical/High open | `<count>` | `<count>` | Risk exposure cần ưu tiên |
| Unassigned | `<count>` | `<count>` | Cần service owner phân công |
| Overdue | `<count>` | `<count>` | Review deadline và mitigation |
| Blocked | `<count>` | `<count>` | Escalate dependency |
| Accepted risk expiring | `<count>` | `<count>` | Cần reassessment/closure |
| Median age | `<duration>` | `<duration>` | Tốc độ xử lý |
| Reopened rate | `<percentage>` | `<percentage>` | Chất lượng fix/verification |
| Verified closure rate | `<percentage>` | `<percentage>` | Tỷ lệ đóng có evidence |

## 12. Bằng chứng cho Operational Readiness Review

| Hạng mục | Bằng chứng cần chuẩn bị | Cách xác minh |
|---|---|---|
| Backlog inventory | Danh sách finding/action/risk/dependency còn mở | Đối chiếu ORR, release, incident và test records |
| Classification | Type, severity, priority và rationale | Review mẫu item và kiểm tra blocker không bị hạ mức |
| Ownership | Accountable owner, assignee, verifier và approver | Owner xác nhận nhận trách nhiệm và quyền xử lý |
| Acceptance criteria | Điều kiện đóng đo được | Reviewer có thể kiểm tra kết quả từ evidence |
| Due date/SLA | Deadline, review cadence và escalation target | Đối chiếu với risk exposure và policy |
| Mitigation | Workaround, monitoring, scope và expiry | Diễn tập hoặc kiểm tra hiệu lực mitigation |
| Risk acceptance | Residual risk, approver, scope và expiry | Kiểm tra authority và review date |
| Dependency | Blocker owner, external case và next action | Xác nhận nhóm/vendor có cam kết và escalation |
| Closure verification | Evidence, reviewer và trạng thái service | Kiểm tra một số item đã đóng/reopened |
| Governance | Aging dashboard, review minutes và action log | Tái dựng quyết định thay đổi priority/deadline |
| Handover acceptance | Receiving owner, open items và unresolved conditions | Receiving team xác nhận backlog và trách nhiệm |

### 12.1. Tiêu chí sẵn sàng

Quy trình quản lý điểm tồn đọng sau bàn giao có thể được xem là sẵn sàng khi:

- Các finding và follow-up từ ORR, release, incident, test và audit được tập hợp.
- Mỗi item có mô tả, nguồn, scope, impact và evidence reference.
- Item được phân loại đúng; blocker và accepted risk được phân biệt.
- Mỗi item quan trọng có một accountable owner đã xác nhận nhận việc.
- Assignee, verifier, risk approver và dependency owner được chỉ định khi cần.
- Priority, due date, acceptance criteria và escalation trigger rõ.
- Mitigation có phạm vi, owner, cách xác minh và thời hạn.
- Accepted risk có authority, scope, residual risk và expiry/review date.
- Backlog có nơi quản lý chính thức, workflow và lịch review.
- Aging, overdue, blocked và unassigned items được theo dõi.
- Closure cần evidence; item tái diễn có thể được reopen.
- Receiving team biết open items và chấp nhận trách nhiệm sau bàn giao.

Nếu còn điểm High/Critical chưa có owner, không có mitigation hoặc không có quyết định risk acceptance hợp lệ, cần xử lý trước khi xem việc bàn giao là hoàn tất.

## 13. Checklist bàn giao điểm tồn đọng

### Trước khi bàn giao

- [ ] Tập hợp ORR findings, release deviations, incident actions và test defects.
- [ ] Loại duplicate nhưng giữ source reference.
- [ ] Phân loại defect, risk, action, accepted risk, improvement và dependency.
- [ ] Đánh giá impact, likelihood, exposure và time sensitivity.
- [ ] Xác định blocker và điều kiện go/no-go liên quan.
- [ ] Viết acceptance criteria và due date.

### Khi chuyển ownership

- [ ] Mỗi item quan trọng có accountable owner cụ thể.
- [ ] Owner đã xác nhận scope, capacity, quyền và deadline.
- [ ] Assignee, verifier và approver được chỉ định khi cần.
- [ ] Evidence, history, workaround và dependency được chuyển.
- [ ] Receiving team có quyền truy cập backlog và nguồn evidence.
- [ ] Risk acceptance có scope, mitigation và expiry.
- [ ] Unassigned/blocked item có escalation path.

### Sau bàn giao

- [ ] Backlog được review theo cadence và priority.
- [ ] Aging, overdue và accepted risk expiry được giám sát.
- [ ] Mitigation còn hiệu lực và được xác minh.
- [ ] Closure có evidence và verifier.
- [ ] Reopened/recurring issues được phân tích nguyên nhân.
- [ ] Dashboard, runbook và service record được cập nhật.
- [ ] Action quá hạn được escalate tới đúng authority.

## 14. Những sai lầm thường gặp

**Ghi việc còn mở trong biên bản nhưng không tạo item có owner.** Sau cuộc họp không ai theo dõi. Mỗi điểm cần ID, accountable owner, deadline và acceptance criteria.

**Giao owner cho cả một nhóm.** Mọi người nghĩ người khác sẽ xử lý. Chỉ định một accountable owner và các contributor cụ thể.

**Nhầm assignee với risk approver.** Người sửa lỗi không nhất thiết có quyền chấp nhận rủi ro còn lại. Tách delivery responsibility khỏi risk authority.

**Đóng item khi code đã merge.** Hành vi production hoặc downstream có thể chưa được xác minh. Dùng verifier và evidence theo acceptance criteria.

**Dùng workaround không thời hạn.** Mitigation trở thành phụ thuộc vận hành thường trực. Ghi expiry, owner và điều kiện reassessment.

**Dời deadline mà không đánh giá exposure.** Rủi ro tăng nhưng dashboard vẫn hiển thị một ngày mới. Ghi lý do, approver và mitigation trong thời gian trì hoãn.

**Để blocked item nằm im.** Dependency không có ngày escalation. Ghi blocker owner, next response date và phương án thay thế.

**Chỉ đo số ticket đóng.** Có thể đóng nhanh nhưng reopened nhiều hoặc thiếu evidence. Theo dõi verified closure và recurrence.

**Chuyển ticket nhưng bỏ context.** Đội nhận không hiểu impact hoặc không truy cập được evidence. Dùng handover acceptance và kiểm tra liên kết.

**Dùng accepted risk để hợp thức hóa blocker.** Một số policy không cho phép waiver. Kiểm tra authority và hard gate trước khi chấp nhận.

**Không rà soát lại sau khi dịch vụ thay đổi.** Traffic, dependency hoặc SLO mới có thể làm priority cũ không còn đúng. Đánh giá lại khi có trigger.

## 15. Duy trì trách nhiệm sau bàn giao

Điểm tồn đọng không kết thúc khi dự án đóng hoặc hypercare hết hạn. Service owner cần duy trì backlog như một phần của service lifecycle, kết nối với incident/problem management, change/release, security finding, capacity planning và reliability improvement. Khi dịch vụ thêm region, tenant, provider hoặc thay đổi SLO, đánh giá lại các item đang mở và rủi ro đã chấp nhận.

Định kỳ xem xu hướng: item nào thường xuyên trễ, nhóm nào có nhiều unassigned work, mitigation nào kéo dài, finding nào tái diễn và loại evidence nào thường thiếu. Nếu cùng một loại finding xuất hiện ở nhiều release, xử lý nguyên nhân hệ thống trong engineering/platform practice thay vì tạo thêm checklist thủ công cho từng lần.

Handover owner cần bảo đảm receiving team có đủ context, quyền và năng lực. Receiving owner chịu trách nhiệm theo dõi các item đã nhận; engineering/product/security/platform/data owners tiếp tục chịu trách nhiệm cho phần việc thuộc domain của họ; service owner điều phối xung đột và ưu tiên; risk approver quyết định phần residual risk theo policy. Khi ownership thay đổi, cập nhật register và yêu cầu owner mới xác nhận trước khi chuyển trách nhiệm.

Một backlog tốt không chỉ liệt kê việc chưa xong. Nó cho biết dịch vụ đang mang rủi ro nào, ai đang chịu trách nhiệm, điều gì sẽ xảy ra nếu trì hoãn, biện pháp nào đang bảo vệ dịch vụ và bằng chứng nào cho thấy vấn đề đã được giải quyết. Khi các điểm này được duy trì sau bàn giao, đội vận hành có thể tiếp nhận dịch vụ với tầm nhìn rõ ràng và tiếp tục cải thiện độ tin cậy mà không làm mất trách nhiệm giữa các nhóm.
