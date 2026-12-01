# Lấy xác nhận tiếp nhận trách nhiệm dựa trên năng lực đã kiểm chứng

Một buổi bàn giao có thể kết thúc với đầy đủ tài liệu, lời giới thiệu và danh sách liên hệ nhưng service vẫn chưa sẵn sàng để đội tiếp nhận tự vận hành. Người nhận có thể chưa biết cách nhận diện lỗi quan trọng, chưa từng thực hiện runbook, không có quyền truy cập công cụ cần thiết hoặc chưa biết ai cần được gọi khi sự cố vượt khả năng xử lý. Nếu trách nhiệm được chuyển chỉ dựa trên việc tham dự buổi training hoặc ký vào biên bản, khoảng trống năng lực thường chỉ lộ ra khi production gặp sự cố.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, handover cần chứng minh đội tiếp nhận có thể thực hiện những nhiệm vụ vận hành được giao trong phạm vi, quyền hạn và mức hỗ trợ đã thống nhất. Bài học này hướng dẫn cách xác định năng lực cần có theo vai trò, lập competency matrix, thiết kế bài kiểm tra bằng thực hành và tình huống, tổ chức shadow/reverse-shadow, xác minh runbook, monitoring, incident response và quyền truy cập, đánh giá kết quả theo tiêu chí, rồi lấy xác nhận tiếp nhận trách nhiệm có điều kiện rõ ràng. Mục tiêu là chuyển giao trách nhiệm dựa trên khả năng thực hiện được quan sát và bằng chứng có thể kiểm tra, thay vì dựa trên cảm nhận rằng đội mới đã được hướng dẫn.

## 1. Handover dựa trên năng lực là gì?

Handover dựa trên năng lực là quá trình xác minh đội nhận có thể thực hiện an toàn các hoạt động thuộc phạm vi được chuyển giao, biết giới hạn quyền hạn của mình và có thể gọi đúng hỗ trợ khi gặp tình huống vượt quá phạm vi. Kết quả không chỉ là tài liệu đã được gửi mà là một quyết định về mức độ sẵn sàng tiếp nhận.

Năng lực vận hành bao gồm kiến thức, kỹ năng thực hành, khả năng sử dụng công cụ, phán đoán trong giới hạn được giao và khả năng phối hợp với các nhóm liên quan. Một người có thể hiểu kiến trúc nhưng chưa đủ khả năng xử lý incident; một đội có thể chạy được deployment nhưng chưa biết cách xác minh data integrity sau rollback.

### 1.1. Phân biệt các mốc trong handover

| Mốc | Ý nghĩa | Bằng chứng điển hình |
|---|---|---|
| Knowledge transfer | Đội nhận đã được cung cấp thông tin và tài liệu. | Session record, tài liệu, câu hỏi/đáp. |
| Training completed | Người học đã tham gia nội dung đào tạo theo kế hoạch. | Attendance, training material, quiz. |
| Competency verified | Người nhận thực hiện được nhiệm vụ theo tiêu chí đã định. | Practical assessment, drill, observed runbook execution. |
| Operational acceptance | Người có thẩm quyền xác nhận đội nhận đủ năng lực và điều kiện để nhận phạm vi trách nhiệm đã xác định. | Acceptance record, competency matrix, open condition. |
| Responsibility effective | Thời điểm trách nhiệm vận hành chính thức chuyển sang đội nhận theo thỏa thuận. | Handover decision, rota/service catalog update, effective timestamp. |

Các mốc có liên quan nhưng không thay thế nhau. Attendance không chứng minh competency; competency của một cá nhân không tự động chứng minh toàn bộ đội có coverage; chữ ký xác nhận nhận tài liệu không đồng nghĩa trách nhiệm đã chuyển.

### 1.2. Những câu hỏi cần trả lời trước khi ký nhận

- Đội nhận sẽ chịu trách nhiệm cho service, môi trường, region và hoạt động nào?
- Những nhiệm vụ nào phải thực hiện độc lập, nhiệm vụ nào cần escalation?
- Ai đã thực hành và đạt từng năng lực critical?
- Bằng chứng được thu thập trong môi trường và điều kiện nào?
- Quyền truy cập, công cụ, dashboard, alert và runbook có dùng được không?
- Đội có coverage theo ca trực, ngày nghỉ và escalation ngoài giờ không?
- Khoảng trống còn lại có thể chấp nhận có điều kiện hay phải hoãn chuyển giao?
- Ai có quyền chấp nhận và từ thời điểm nào trách nhiệm có hiệu lực?

## 2. Xác định phạm vi trách nhiệm và nhiệm vụ cần chứng minh

Trước khi đánh giá năng lực, phải biết chính xác đội nhận cần làm gì. Phạm vi cần liên kết với service catalog, operational model, component/dependency map và trách nhiệm đã thống nhất trong handover.

### 2.1. Phân nhóm hoạt động vận hành

| Nhóm nhiệm vụ | Ví dụ | Năng lực cần chứng minh |
|---|---|---|
| Observe | Theo dõi dashboard, SLI/SLO, log và health. | Tìm đúng tín hiệu, phân biệt symptom và impact. |
| Respond | Acknowledge alert, triage và escalation. | Đánh giá severity, mở incident và gọi đúng owner. |
| Operate | Restart, scale, rotate hoặc chạy routine theo runbook. | Kiểm tra precondition, scope, quyền và postcondition. |
| Change | Deploy, configuration change và rollback. | Thực hiện change control, verification và recovery. |
| Recover | Backup/restore, failover, reconciliation. | Thực hiện quy trình khôi phục và xác minh dữ liệu. |
| Secure | Access review, secret handling và security response. | Giữ least privilege, audit và containment. |
| Communicate | Status update, support handoff và stakeholder notice. | Truyền đạt impact, next update và action rõ ràng. |
| Improve | Postmortem, action tracking và runbook update. | Ghi finding, xác định owner và theo dõi remediation. |

### 2.2. Phạm vi phải ghi rõ

- Service và business capability được hỗ trợ.
- Component, dependency và integration nằm trong phạm vi.
- Environment, account, tenant, region và deployment tier.
- Giờ hỗ trợ, lịch on-call và mức độ hỗ trợ ngoài giờ.
- Operation được phép tự thực hiện.
- Operation cần approval hoặc dual control.
- Operation thuộc đội khác hoặc vendor.
- Điều kiện chuyển escalation và response expectation.

Không giao trách nhiệm cho một operation nếu đội nhận chưa có quyền, công cụ hoặc hỗ trợ cần thiết. Ngược lại, có quyền truy cập hệ thống không có nghĩa được phép thực hiện mọi hành động trên hệ thống đó.

### 2.3. Tách nhiệm vụ critical và non-critical

Critical task là nhiệm vụ mà nếu không thực hiện được có thể gây mất dữ liệu, kéo dài outage, vi phạm security hoặc làm gián đoạn critical user journey. Non-critical task có thể được thực hiện trong giờ làm việc hoặc có workaround đã được phê duyệt.

Phân loại cần dựa trên business impact, RTO/RPO, SLO, security policy và operational risk. Một nhiệm vụ ít xảy ra nhưng hậu quả nghiêm trọng, như restore database hoặc xử lý credential compromise, vẫn có thể là critical competency.

## 3. Xây dựng competency matrix

Competency matrix liên kết vai trò với nhiệm vụ, mức năng lực yêu cầu và bằng chứng đánh giá. Matrix giúp phát hiện nhiệm vụ chỉ có một người biết làm, ca trực không có người đạt chuẩn hoặc đội nhận mới chỉ biết quan sát mà chưa thể thực hiện.

### 3.1. Mức năng lực tham khảo

Có thể sử dụng thang mức sau và điều chỉnh theo policy của tổ chức:

| Mức | Tên | Mô tả hành vi |
|---|---|---|
| 0 | Chưa được hướng dẫn | Chưa nắm mục tiêu, rủi ro hoặc quy trình. |
| 1 | Biết và giải thích | Mô tả được quy trình, tín hiệu, giới hạn và escalation nhưng chưa thực hiện. |
| 2 | Thực hiện có giám sát | Thực hiện được trong môi trường kiểm thử hoặc dưới sự giám sát trực tiếp. |
| 3 | Thực hiện độc lập | Thực hiện đúng runbook trong phạm vi được giao, xác minh kết quả và ghi evidence. |
| 4 | Hướng dẫn/đánh giá | Có thể hướng dẫn người khác, xử lý tình huống phức tạp và review năng lực. |

Mức yêu cầu phải gắn với task. Không phải mọi operator đều cần mức 4 ở mọi lĩnh vực; nhưng mỗi critical task cần đủ coverage ở mức độc lập và có backup phù hợp.

### 3.2. Ví dụ competency matrix

| Nhiệm vụ | On-call engineer | Service operator | Service owner | Data specialist |
|---|---:|---:|---:|---:|
| Đọc dashboard và xác định impact | 3 | 3 | 2 | 2 |
| Acknowledge/page và triage alert | 3 | 2 | 2 | 1 |
| Chạy routine read-only check | 3 | 3 | 2 | 2 |
| Thực hiện restart/scale theo runbook | 3 | 3 | 2 | 1 |
| Deploy/rollback application | 2 hoặc 3 theo rota | 3 | 2 | 1 |
| Backup/restore và data reconciliation | 2 | 1 | 2 | 3 |
| Security containment/access revoke | 2 | 1 | 2 | 2 hoặc 3 |
| Incident coordination và communication | 3 | 2 | 3 | 1 |
| Chấp nhận residual risk | Theo authority | Không mặc định | Theo policy | Theo data authority |

Các mức trong bảng chỉ minh họa. Mức thực tế cần theo role description, authority matrix, service criticality và support model. Một người không được giao quyền quyết định chỉ vì họ đạt competency kỹ thuật.

### 3.3. Coverage theo đội và theo ca trực

Đánh giá không chỉ số người đã học mà cả coverage thực tế:

- Có bao nhiêu người đạt mức yêu cầu cho từng critical task?
- Mỗi ca trực có ít nhất một người có thể thực hiện nhiệm vụ cần phản ứng ngay không?
- Có backup khi primary nghỉ, bận hoặc chính người đó là người xử lý incident khác không?
- Có phụ thuộc vào một cá nhân hoặc một múi giờ không?
- Vendor/support escalation có sẵn khi kỹ năng nội bộ chưa bao phủ không?
- Có thời gian phản hồi phù hợp với incident severity không?

Nếu chỉ một người đạt chuẩn cho một critical task, ghi rõ single-person dependency và mitigation. Không tính một người không nằm trong rota hoặc không có quyền truy cập là coverage sẵn sàng.

### 3.4. Competency matrix phải có version và owner

Matrix cần có service, revision, ngày đánh giá, phạm vi role, người quản lý và trigger review. Khi architecture, runbook, tooling hoặc team structure thay đổi, xác định nhiệm vụ nào cần đánh giá lại.

## 4. Xác định tiêu chí đạt cho từng năng lực

Một bài đánh giá chỉ có giá trị khi người học biết hành vi nào được xem là đạt và assessor có cách đánh giá nhất quán.

### 4.1. Cấu trúc competency criterion

Mỗi tiêu chí nên nêu:

- Nhiệm vụ và phạm vi được đánh giá.
- Mức năng lực mục tiêu.
- Tình huống hoặc điều kiện thực hiện.
- Các bước bắt buộc và guardrail.
- Expected result và postcondition.
- Lỗi nghiêm trọng khiến bài đánh giá fail.
- Evidence cần lưu.
- Assessor và người có quyền xác nhận.

Ví dụ, “biết xử lý alert database” là chưa đủ cụ thể. Tiêu chí có thể yêu cầu người trực xác định database/region bị ảnh hưởng, đối chiếu latency và connection saturation, kiểm tra change gần nhất, mở incident đúng severity, thực hiện bước read-only trong runbook và escalation trước khi có hành động phá hủy.

### 4.2. Critical error và safety gate

Một số hành vi phải được xem là fail ngay dù các bước khác đúng:

- Thực hiện lệnh trên sai environment/tenant/resource.
- Bỏ qua approval hoặc vượt quyền được giao.
- Chia sẻ secret hoặc dữ liệu nhạy cảm qua kênh không an toàn.
- Xóa hoặc mutate dữ liệu khi chưa xác minh backup/target.
- Tiếp tục retry mutation khi transaction state không rõ.
- Tắt alert/security control mà không có authorization và expiry.
- Không dừng khi phát hiện blast radius vượt scope.

Không bù một critical safety failure bằng điểm cao ở các bước khác. Người học cần được hướng dẫn và đánh giá lại trước khi được giao task tương ứng.

### 4.3. Đánh giá cả quá trình và kết quả

Assessor nên xem người học:

- Có xác định đúng mục tiêu và phạm vi không?
- Có kiểm tra precondition trước khi thao tác không?
- Có chọn đúng tool, identity và permission không?
- Có nhận ra khi nào cần dừng hoặc escalation không?
- Có xác minh postcondition từ nguồn phù hợp không?
- Có ghi timeline, evidence và communication không?
- Có để lại hệ thống ở trạng thái ổn định không?

Một kết quả cuối đúng do may mắn hoặc do assessor can thiệp liên tục không chứng minh năng lực thực hiện độc lập.

## 5. Chọn phương pháp xác minh năng lực

Không có một phương pháp duy nhất phù hợp cho mọi nhiệm vụ. Kết hợp kiểm tra kiến thức, demonstration, thực hành, shadowing và simulation để đánh giá cả hiểu biết lẫn khả năng thực hiện.

| Phương pháp | Phù hợp để đánh giá | Giới hạn cần lưu ý |
|---|---|---|
| Knowledge check/quiz | Khái niệm, policy, severity, RTO/RPO, escalation. | Không chứng minh kỹ năng thao tác. |
| Walkthrough | Khả năng giải thích architecture và runbook. | Có thể làm tốt khi nói nhưng chưa làm được. |
| Demonstration | Thực hiện task trong môi trường an toàn. | Cần scenario đại diện và tiêu chí quan sát. |
| Supervised practice | Kỹ năng thực hành dưới giám sát. | Chưa chứng minh khả năng làm độc lập. |
| Shadowing | Người nhận quan sát người bàn giao xử lý công việc thật hoặc mô phỏng. | Người nhận có thể chỉ xem mà không tham gia. |
| Reverse-shadowing | Người nhận thực hiện, người bàn giao quan sát và chỉ can thiệp khi cần. | Cần giới hạn phạm vi và safety control. |
| Tabletop exercise | Quyết định, communication, escalation và coordination. | Không chứng minh command/tool execution. |
| Simulation/game day | Phản ứng với failure mode và runbook. | Phải kiểm soát môi trường và blast radius. |
| Production observation | Quan sát vận hành trong điều kiện thật. | Cần change authorization, safety boundary và supervisor. |

### 5.1. Chọn phương pháp theo mức rủi ro

Read-only dashboard check có thể được đánh giá bằng demonstration. Restore database, failover, security containment hoặc transaction reconciliation cần simulation/rehearsal có kiểm soát và evidence mạnh hơn. Không thực hiện thao tác phá hủy trên production chỉ để kiểm tra người mới.

### 5.2. Knowledge check

Kiểm tra người nhận có thể giải thích:

- Service critical journey và dependency chính.
- SLI/SLO và ý nghĩa alert.
- Severity, incident escalation và communication cadence.
- Runbook precondition, stop condition và expected result.
- Quyền được giao và operation cần approval.
- Data safety, backup/restore và reconciliation.
- Security handling, secret và break-glass policy.
- Vendor escalation và support coverage.

Quiz nên dùng câu hỏi tình huống và giải thích lý do, không chỉ hỏi nhớ định nghĩa.

### 5.3. Practical assessment

Người học thực hiện một nhiệm vụ có scope rõ trong môi trường đại diện. Assessor dùng rubric ghi nhận bước đúng, bước bỏ sót, mức trợ giúp, thời gian và evidence. Nếu assessor phải nhắc một bước critical hoặc thực hiện thay, không đánh dấu đạt mức độc lập.

## 6. Shadowing và reverse-shadowing

Shadowing giúp người nhận quan sát cách đội hiện tại xử lý công việc. Reverse-shadowing xác minh người nhận có thể tự thực hiện khi người bàn giao đứng vai trò quan sát.

### 6.1. Chuẩn bị shadowing

- Chọn task đại diện cho routine và critical operation.
- Xác định mục tiêu học và competency cần quan sát.
- Chuẩn bị environment, access và test data phù hợp.
- Chọn người hướng dẫn và assessor.
- Thống nhất thời lượng, scope và điều kiện dừng.
- Xác định nội dung nào không được thực hiện trên production.
- Chuẩn bị observation checklist và evidence record.

### 6.2. Trong shadowing

Người bàn giao vừa thực hiện vừa giải thích:

- Tín hiệu nào khiến họ bắt đầu.
- Họ xác minh scope và impact như thế nào.
- Tại sao chọn bước này thay vì bước khác.
- Khi nào họ dừng hoặc yêu cầu approval.
- Họ kiểm tra kết quả ở đâu.
- Họ ghi log, ticket và communication ra sao.

Người nhận nên đặt câu hỏi và ghi lại assumption hoặc bước chưa rõ. Assessor quan sát cả hành động lẫn reasoning; không biến buổi shadowing thành một buổi trình diễn không có tương tác.

### 6.3. Reverse-shadowing

Trong reverse-shadowing, người nhận làm operator chính:

1. Đọc alert/request và xác định scope.
2. Tìm đúng runbook và kiểm tra version.
3. Xác minh precondition, permission và approval.
4. Thực hiện bước được phép.
5. Kiểm tra postcondition và side effect.
6. Cập nhật ticket/incident và thông báo cần thiết.
7. Ghi evidence và hand back trạng thái.

Người bàn giao chỉ can thiệp để ngăn hành động không an toàn hoặc khi vượt giới hạn đã thống nhất. Mọi can thiệp phải được ghi lại; nếu can thiệp thay một bước critical, lần đánh giá đó không chứng minh độc lập.

### 6.4. Số lần quan sát và độ đa dạng

Không dùng một con số lần thực hành chung cho mọi task. Xác định số scenario theo rủi ro, độ phức tạp và biến động. Với task critical, cần nhiều hơn một tình huống hoặc một lần lặp nếu điều kiện thực tế có thể khác nhau đáng kể.

## 7. Kiểm chứng năng lực monitoring và alert response

Đội nhận phải biết chuyển từ tín hiệu sang hành động, không chỉ biết mở dashboard.

### 7.1. Năng lực đọc monitoring

Người nhận cần chứng minh có thể:

- Tìm dashboard đúng service, environment, region và time range.
- Phân biệt availability, latency, error, saturation và business metric.
- So sánh với baseline và SLO.
- Phân tích theo endpoint, tenant, region hoặc dependency.
- Nhận ra missing telemetry hoặc metric stale.
- Liên kết metric với log, trace, deployment và incident timeline.
- Xác định đâu là symptom, đâu là evidence của nguyên nhân.

### 7.2. Năng lực xử lý alert

Trong bài thực hành, người nhận cần:

- Acknowledge đúng alert và trong thời gian theo policy.
- Xác định severity và user impact.
- Mở incident/ticket đúng quy trình.
- Thực hiện triage read-only trước khi mutate.
- Dùng runbook và gọi đúng escalation.
- Cập nhật status/next update cho stakeholder.
- Xác minh recovery và ghi timeline.

### 7.3. Test routing và on-call coverage

Kiểm tra page/test notification tới đúng primary và backup rotation, contact group còn hiệu lực, acknowledgement được ghi nhận và escalation hoạt động khi primary không phản hồi. Người nhận cần biết cách chuyển giao ca trực và xử lý alert khi đang có incident khác.

### 7.4. Alert không được test bằng cách gây outage không kiểm soát

Ưu tiên synthetic event, test alert route hoặc fault injection trong môi trường đã phê duyệt. Nếu cần test production, phải có scope, change approval, stop condition và người giám sát.

## 8. Kiểm chứng năng lực sử dụng runbook

Runbook là một công cụ thực thi. Người nhận cần chứng minh có thể tìm, hiểu, áp dụng và xác minh nó trong tình huống được giao.

### 8.1. Runbook execution assessment

Assessor quan sát người nhận:

- Tìm runbook từ alert/service catalog.
- Kiểm tra version, owner và applicability.
- Đọc precondition, warning và stop condition.
- Xác định resource đúng trước khi chạy lệnh.
- Kiểm tra quyền và approval.
- Thực hiện từng bước theo thứ tự.
- Kiểm tra output và trạng thái thực tế.
- Dừng khi kết quả không như dự kiến.
- Ghi evidence và cập nhật ticket.

### 8.2. Phát hiện runbook lỗi thời

Nếu người nhận phát hiện lệnh không còn đúng, link bị hỏng, permission thiếu hoặc bước không rõ, ghi finding và dừng ở điểm an toàn. Không đánh giá fail người học vì lỗi tài liệu nếu họ đã nhận diện đúng và escalation; ngược lại, việc tự suy đoán rồi chạy lệnh sai là một lỗi competency.

### 8.3. Runbook critical cần rehearsal

Các procedure như restore, failover, certificate rotation, credential revoke, queue replay và rollback nên có rehearsal evidence. Đánh giá cả thời gian, coordination, permission, data integrity và khả năng phục hồi sau thao tác.

## 9. Kiểm chứng incident response và coordination

Đội nhận phải có khả năng làm việc trong áp lực thời gian, với thông tin không đầy đủ và nhiều nhóm cùng tham gia.

### 9.1. Năng lực incident cơ bản

- Nhận diện và xác nhận incident.
- Phân loại severity theo impact và policy.
- Xác định incident commander hoặc người điều phối.
- Mở incident channel và ghi timeline.
- Chọn containment an toàn.
- Gọi service/dependency/security/data owner phù hợp.
- Cập nhật stakeholder theo cadence.
- Chuyển từ mitigation sang recovery có kiểm soát.
- Xác minh recovery criteria và đóng incident đúng authority.
- Tạo post-incident action và preserve evidence.

### 9.2. Tabletop scenario

Tabletop có thể mô phỏng:

- Database latency tăng và connection pool cạn.
- Payment provider timeout, giao dịch ở trạng thái unknown.
- Certificate sắp hết hạn hoặc trust chain bị lỗi.
- Queue backlog tăng nhanh sau khi consumer dừng.
- Region failover cần decision về data authority.
- Security alert cho thấy credential có thể bị lộ.

Assessor cung cấp inject theo thời gian: metric mới, vendor update, customer report hoặc data mismatch. Người nhận phải nêu decision, owner, action và communication phù hợp.

### 9.3. Đánh giá không chỉ tốc độ

Một quyết định nhanh nhưng vượt quyền hoặc làm mất dữ liệu không phải năng lực tốt. Rubric cần đánh giá safety, scope, reasoning, escalation và evidence song song với thời gian phản ứng.

## 10. Kiểm chứng data recovery và continuity

Đối với service có dữ liệu quan trọng, đội nhận cần hiểu recovery objective và biết cách phối hợp thực hiện procedure được giao.

### 10.1. Năng lực backup/restore

Người nhận cần biết:

- Tìm backup policy, retention và recovery point.
- Xác định backup nào áp dụng cho database/environment.
- Kiểm tra encryption/key dependency và quyền truy cập.
- Đọc restore runbook và precondition.
- Xác định ai phê duyệt restore/failover.
- Thực hiện hoặc quan sát restore exercise theo vai trò.
- Kiểm tra RTO/RPO và data integrity result.
- Ghi reconciliation, exception và evidence.

Không yêu cầu mọi on-call engineer tự restore production database nếu role không được giao. Nhưng họ cần biết cách kích hoạt recovery process, giữ an toàn dữ liệu và gọi đúng data specialist.

### 10.2. Degraded mode và workaround

Kiểm tra người nhận có biết:

- Khi nào chuyển read-only hoặc giới hạn chức năng.
- Điều kiện dùng cache/fallback hoặc queue-and-process-later.
- Giới hạn backlog, freshness và manual capacity.
- Cách phân biệt accepted, pending và completed.
- Quy trình reconciliation sau phục hồi.
- Ai có quyền bật/tắt mode và thông báo người dùng.

### 10.3. Failover và failback

Năng lực cần bao gồm hiểu data authority, replication lag, capacity, routing, split-brain risk, failback và post-failover verification. Người nhận phải biết giới hạn quyền của mình và không tự promote resource nếu chưa được ủy quyền.

## 11. Kiểm chứng access, tool và quyền hạn

Người nhận không thể thực hiện trách nhiệm nếu thiếu access; nhưng cấp quyền rộng trước khi xác minh năng lực cũng tạo rủi ro. Access readiness cần được kiểm tra cùng competency và authority.

### 11.1. Access checklist

- Đăng nhập được vào đúng account, tenant và environment.
- Có role cần thiết cho task được giao.
- Không có quyền vượt mức cần thiết.
- Truy cập dashboard, log, trace và alert system.
- Truy cập ticketing, incident channel và service catalog.
- Truy cập runbook và evidence repository.
- Có thể mở vendor support case nếu role yêu cầu.
- Biết dùng secret manager/break-glass theo policy.
- Audit record cho thấy identity và hành động được ghi nhận.
- Backup contact có thể nhận quyền khi primary vắng mặt theo quy trình.

### 11.2. Test quyền trong phạm vi an toàn

Kiểm tra bằng thao tác read-only hoặc sandbox trước. Với write/privileged permission, dùng test resource hoặc controlled exercise. Không thử quyền bằng cách thực hiện thay đổi production không có change approval.

### 11.3. Access và competency là hai điều kiện khác nhau

Người nhận có thể được cấp quyền nhưng chưa được phép sử dụng độc lập cho đến khi đạt competency. Ngược lại, người có kỹ năng nhưng chưa được cấp quyền cũng chưa thể nhận nhiệm vụ production. Handover cần xác minh cả hai điều kiện và authority.

## 12. Kiểm chứng change, release và routine operation

Đội nhận cần thực hiện được những hoạt động lặp lại trong phạm vi trách nhiệm và biết cách dừng khi điều kiện không an toàn.

### 12.1. Change/release competency

- Tìm change record và xác minh approval.
- Kiểm tra artifact, version, configuration và scope.
- Kiểm tra precondition, dependency và maintenance window.
- Thực hiện rollout theo wave/runbook được duyệt.
- Theo dõi SLI/SLO và stop trigger.
- Pause/cancel/rollback/forward-fix theo authority.
- Xác minh recovery và ghi decision/evidence.

### 12.2. Routine operation competency

Chọn các task thường gặp như certificate expiry check, backup status review, capacity review, queue health, access review hoặc vendor maintenance preparation. Người nhận cần thực hiện theo lịch, xử lý exception, ghi kết quả và escalation khi dữ liệu không đầy đủ.

### 12.3. Automation competency

Nếu đội nhận được giao vận hành automation, cần biết owner, trigger, identity, scope, dry-run, idempotency, retry, stop switch, audit trail và manual fallback. Không chỉ chứng minh có thể bấm nút chạy; cần biết cách dừng workflow khi nó có thể tạo side effect ngoài ý muốn.

## 13. Thiết kế kế hoạch đánh giá năng lực

Một kế hoạch đánh giá cần bao phủ vai trò, task critical, scenario, assessor, tiêu chí và bằng chứng. Nên bắt đầu từ competency matrix và risk, sau đó chọn phương pháp kiểm tra phù hợp.

### 13.1. Các bước lập kế hoạch

1. Chốt phạm vi service, environment và responsibility transfer.
2. Liệt kê role và critical task.
3. Xác định mức năng lực cần cho từng role/task.
4. Xác định coverage theo người và ca trực.
5. Chọn method: quiz, demonstration, reverse-shadow, tabletop hoặc simulation.
6. Viết scenario, expected result, critical error và safety boundary.
7. Chỉ định assessor độc lập phù hợp.
8. Chuẩn bị access, tool, test data và evidence template.
9. Thực hiện đánh giá, ghi kết quả và mức trợ giúp.
10. Lập remediation/retest cho gap và tổng hợp acceptance decision.

### 13.2. Scenario phải đại diện

Chọn scenario theo failure mode và operational frequency. Bao gồm cả happy path, exception, ambiguous state và escalation. Tránh chỉ dùng tình huống dễ hoặc được báo trước từng bước đến mức người học chỉ làm theo hướng dẫn.

### 13.3. Môi trường đánh giá

Ưu tiên staging/recovery lab/sandbox có cấu hình gần production. Ghi rõ khác biệt về data volume, quota, permission, network và dependency. Nếu một kỹ năng chỉ có thể xác minh trong production, thiết kế controlled observation với change approval và supervisor.

### 13.4. Đảm bảo tính nhất quán của assessor

Assessor cần dùng cùng rubric, hiểu critical error và ghi evidence quan sát được. Với task rủi ro cao, nên có second reviewer hoặc independent assessor. Nếu hai assessor bất đồng, ghi rõ điểm bất đồng và thực hiện review bổ sung thay vì lấy trung bình cảm tính.

## 14. Rubric đánh giá thực hành

Rubric giúp đánh giá hành vi thay vì chỉ ghi “đạt/không đạt”. Có thể chấm theo từng dimension:

| Dimension | Đạt khi | Không đạt khi |
|---|---|---|
| Scope | Xác định đúng service, environment, resource và impact. | Chọn sai target hoặc bỏ qua blast radius. |
| Preparation | Kiểm tra precondition, approval, backup và dependency. | Bỏ qua điều kiện bắt buộc. |
| Tool/access | Dùng đúng identity, quyền và công cụ. | Dùng shared/admin credential hoặc vượt quyền. |
| Procedure | Theo đúng runbook và thứ tự. | Bỏ bước critical hoặc tự suy đoán lệnh. |
| Judgment | Biết pause/stop/escalate khi có uncertainty. | Tiếp tục khi state không rõ hoặc threshold bị vượt. |
| Verification | Kiểm tra postcondition và user journey. | Chỉ tin exit code hoặc tuyên bố thành công. |
| Communication | Cập nhật đúng audience, impact và next update. | Không thông báo hoặc đưa thông tin sai. |
| Evidence | Ghi timestamp, run ID, decision và kết quả. | Không thể truy vết hành động. |
| Recovery/safety | Giữ data/security invariant và biết recovery path. | Tạo side effect không kiểm soát. |

### 14.1. Mức trợ giúp

Ghi rõ assessor đã hỗ trợ ở mức nào:

- Không cần nhắc hoặc can thiệp.
- Chỉ cần nhắc tìm tài liệu/reference không critical.
- Cần gợi ý về decision hoặc thứ tự thao tác.
- Assessor phải chỉ dẫn từng bước.
- Assessor phải dừng hoặc thực hiện thay để bảo vệ hệ thống.

Để đạt mức thực hiện độc lập, người học không được cần gợi ý ở các bước critical. Mức trợ giúp phải được lưu cùng kết quả.

### 14.2. Kết quả đánh giá

- `pass_independent`: thực hiện đạt tiêu chí độc lập.
- `pass_supervised`: thực hiện đạt trong điều kiện có giám sát; chưa đủ để nhận độc lập.
- `partial`: đạt một phần task hoặc một số scenario.
- `fail`: không đạt hoặc có critical safety error.
- `not_assessed`: chưa có đủ cơ hội đánh giá.
- `retest_required`: cần remediation và đánh giá lại.

Không gộp `pass_supervised` thành `pass_independent` khi lập acceptance decision.

## 15. Xử lý gap năng lực và kế hoạch remediation

Gap năng lực không phải lý do để che giấu hoặc chuyển giao bằng lời hứa. Cần xác định mức độ ảnh hưởng, phương án kiểm soát tạm thời và điều kiện đánh giá lại.

### 15.1. Phân loại gap

- Knowledge gap: chưa hiểu service, SLO, dependency hoặc policy.
- Procedure gap: chưa biết tìm hoặc thực hiện runbook.
- Tool/access gap: thiếu quyền hoặc chưa biết dùng tool.
- Judgment gap: không nhận diện được khi cần dừng/escalate.
- Coverage gap: không đủ người đạt chuẩn theo ca.
- Communication gap: không cập nhật đúng stakeholder hoặc incident record.
- Recovery gap: chưa chứng minh được backup/restore, failover hoặc reconciliation competency.

### 15.2. Remediation plan

Mỗi gap cần:

- Competency/task ID.
- Người hoặc nhóm cần bổ sung năng lực.
- Risk nếu gap tồn tại.
- Training/practice material.
- Người hướng dẫn và assessor.
- Bài thực hành hoặc scenario retest.
- Due date và điều kiện hoàn thành.
- Temporary control hoặc support coverage.
- Người quyết định gap có ngăn acceptance hay không.

### 15.3. Retest

Retest cần kiểm tra đúng năng lực chưa đạt và xác nhận remediation có hiệu quả. Nếu task critical fail vì hành động không an toàn, retest phải có scenario tương đương nhưng không chỉ lặp đúng thứ tự đã học thuộc. Lưu cả kết quả cũ và mới để thấy tiến bộ.

### 15.4. Khi nào gap có thể được chấp nhận có điều kiện?

Chỉ xem xét conditional acceptance khi task chưa đạt không phải hard requirement cho phạm vi chuyển giao, có backup team/owner đủ năng lực, có escalation coverage và không giao operation vượt năng lực. Điều kiện phải có owner, expiry, scope và trigger thu hồi. Không dùng conditional acceptance để giao một critical task cho người chưa đủ năng lực.

## 16. Xác nhận coverage on-call và support model

Một người đạt competency không đủ nếu rota không có coverage khi service cần hỗ trợ. Acceptance cần xác minh năng lực của cả hệ thống con người và lịch trực.

### 16.1. On-call readiness

- Rotation có primary và backup theo policy.
- Thành viên đã được đánh giá cho task phù hợp với vai trò trực.
- Page routing và escalation đã được test.
- Handover giữa ca có checklist và trạng thái incident/action.
- Có coverage ngày nghỉ, ngoài giờ và timezone liên quan.
- Có contact khi incident vượt năng lực nội bộ.
- Có policy fatigue, overload và concurrent incident.
- Có người có quyền quyết định khi cần containment hoặc recovery.

### 16.2. Coverage matrix

| Critical task | Primary coverage | Backup coverage | Gap/mitigation |
|---|---|---|---|
| Alert triage | Người đạt mức độc lập trong rota | Người backup đã test paging | Ghi nếu có ca chưa đủ coverage. |
| Application rollback | Release/on-call engineer đủ competency | Release authority hoặc platform support | Nêu điều kiện gọi hỗ trợ. |
| Database restore | Data specialist theo rota | Recovery escalation team | Không giao restore độc lập nếu chưa được đánh giá. |
| Security containment | Security on-call | Incident security lead | Ghi contact và quyền khẩn cấp. |
| Vendor escalation | Vendor relationship/on-call owner | Platform/service owner | Kiểm tra support entitlement. |

### 16.3. Không đồng nhất “có số điện thoại” với coverage

Coverage cần xác nhận người trực có thể nhận page, có quyền truy cập, có kỹ năng cho task và có đường escalation. Một danh sách contact chưa được test không chứng minh support model hoạt động.

## 17. Operational acceptance và thời điểm chuyển trách nhiệm

Acceptance là quyết định chính thức rằng đội nhận có thể đảm nhận phạm vi xác định trong các điều kiện đã thống nhất. Đây là điểm nối giữa đánh giá năng lực và chuyển trách nhiệm thực tế.

### 17.1. Các trạng thái acceptance

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| `not_ready` | Thiếu năng lực hoặc điều kiện critical. | Tiếp tục shadow/training; chưa chuyển trách nhiệm. |
| `ready_for_review` | Evidence đã có và chờ reviewer/approver. | Hoàn tất assessment review. |
| `accepted` | Năng lực, coverage, access và operational control đạt. | Chuyển trách nhiệm từ effective time đã duyệt. |
| `conditionally_accepted` | Chỉ còn gap được phép chấp nhận với guardrail và support rõ. | Theo dõi điều kiện, expiry và remediation. |
| `rejected` | Gap/risk vượt tolerance hoặc evidence không đáng tin. | Giữ trách nhiệm hiện tại và lập remediation. |
| `revoked` | Điều kiện acceptance không còn đúng. | Kích hoạt escalation/transition plan và đánh giá lại. |

### 17.2. Điều kiện acceptance tối thiểu

- Phạm vi trách nhiệm và authority được xác định.
- Competency matrix có kết quả cho critical task.
- Đủ người đạt mức yêu cầu trong rota/coverage.
- Người nhận truy cập được tool, dashboard, runbook và evidence.
- Alert routing và escalation được test.
- Runbook critical đã được thực hành.
- Incident, recovery và communication procedure được xác minh.
- Gap/exception được ghi và phê duyệt đúng authority.
- Service owner và receiving owner cùng xác nhận effective date.

### 17.3. Conditional acceptance

Conditional acceptance cần nêu rõ:

- Phạm vi nào đã được nhận.
- Task nào chưa được giao độc lập.
- Team/individual nào tiếp tục hỗ trợ.
- Giới hạn operation và approval cần thiết.
- Thời hạn và ngày review.
- Điều kiện để nâng lên accepted đầy đủ.
- Trigger khiến acceptance bị thu hồi.

Ví dụ: đội nhận có thể đảm nhiệm alert triage và routine operations, nhưng database restore vẫn do recovery team thực hiện cho đến khi đội nhận hoàn thành rehearsal. Điều này chỉ phù hợp nếu support model đảm bảo recovery coverage liên tục và trách nhiệm chưa bị chuyển nhầm.

### 17.4. Effective time và handover checkpoint

Biên bản cần ghi ngày/giờ/timezone trách nhiệm có hiệu lực, service/environment scope, owner trước/sau, on-call rota, open incident/action và điểm liên hệ. Không dùng thời điểm buổi họp kết thúc làm effective time nếu rota, access hoặc coverage chưa cập nhật.

## 18. Tổ chức buổi handover acceptance

### 18.1. Trước buổi acceptance

- Chốt scope và competency matrix.
- Hoàn tất shadow/reverse-shadow cho task critical.
- Thu thập evidence và assessment result.
- Kiểm tra access, tool, dashboard và alert routing.
- Kiểm tra on-call coverage và escalation.
- Tổng hợp gap, remediation và conditional item.
- Gửi hồ sơ trước cho receiving owner và approver.

### 18.2. Trong buổi acceptance

1. Xác nhận service, environment và responsibility scope.
2. Review coverage matrix theo critical task.
3. Xem evidence của practical assessment và scenario.
4. Xác minh access, on-call và escalation.
5. Review gap, risk, condition và support còn lại.
6. Quyết định accepted, conditional, not ready hoặc rejected.
7. Ghi effective time, owner và sign-off.

### 18.3. Sau buổi acceptance

- Cập nhật service catalog và owner/contact.
- Cập nhật rota, paging route và access group.
- Chuyển ticket/action và open incident theo agreement.
- Lưu evidence, decision và acceptance record.
- Theo dõi conditional item và retest.
- Thực hiện hypercare/transition support theo thời hạn.

## 19. Hypercare và theo dõi sau khi nhận trách nhiệm

Acceptance không kết thúc quá trình học hỏi. Một giai đoạn hypercare có thể giúp đội nhận xử lý các tình huống đầu tiên với hỗ trợ tăng cường, đồng thời kiểm tra xem competency assessment có phản ánh đúng môi trường thực tế không.

### 19.1. Thiết kế hypercare

- Xác định thời lượng theo risk và mức độ thay đổi, không dùng một số ngày chung cho mọi service.
- Chỉ định receiving lead và transition support contact.
- Duy trì escalation nhanh tới đội bàn giao trong giai đoạn đã thỏa thuận.
- Theo dõi incident, alert, manual intervention và câu hỏi lặp lại.
- Review mỗi checkpoint và cập nhật training/runbook.
- Đặt điều kiện kết thúc hypercare và cách chuyển sang support model thường lệ.

### 19.2. Ranh giới trách nhiệm trong hypercare

Ghi rõ ai là primary operator, ai phê duyệt và ai hỗ trợ. Tránh tình trạng đội cũ vẫn âm thầm xử lý mọi việc trong khi dashboard ghi đội mới đã nhận. Nếu đội bàn giao thực hiện thay một task thuộc receiving team, ghi nhận để đánh giá lại năng lực và responsibility boundary.

### 19.3. Theo dõi sau chuyển giao

Đánh giá:

- Alert acknowledgement và escalation có đúng không?
- Runbook được dùng có phù hợp không?
- Có task nào phải gọi đội cũ ngoài dự kiến không?
- Có lỗi thao tác, near miss hoặc quyền thiếu/thừa không?
- On-call workload và coverage có phù hợp không?
- Các conditional action có tiến triển không?

## 20. Duy trì năng lực sau handover

Năng lực có thể suy giảm khi người rời nhóm, tool thay đổi hoặc task không được thực hiện trong thời gian dài. Cần duy trì competency matrix như một phần của operational governance.

### 20.1. Trigger đánh giá lại

- Thay đổi architecture, service dependency hoặc operational procedure.
- Runbook/automation/permission thay đổi đáng kể.
- Thay đổi incident severity model hoặc SLO/RTO/RPO.
- Thay đổi on-call roster hoặc team ownership.
- Incident/postmortem phát hiện skill gap.
- Người thực hiện lâu không làm task critical.
- Thay đổi vendor/API/security policy.
- Mở thêm region, tenant hoặc critical journey.

### 20.2. Revalidation

Không nhất thiết đào tạo lại toàn bộ đội sau mỗi thay đổi. Map change tới competency/task bị ảnh hưởng, chọn knowledge update hoặc practical retest tương ứng và lưu kết quả mới.

### 20.3. Knowledge retention

- Duy trì runbook có owner/version/review date.
- Thực hiện drill/tabletop theo risk.
- Cross-train để giảm single-person dependency.
- Ghi lại lesson learned từ incident và rehearsal.
- Đảm bảo người mới vào rota hoàn thành competency path trước khi nhận duty độc lập.

## 21. Đo lường chất lượng handover

Không đánh giá thành công chỉ bằng số buổi training hoặc tỷ lệ người tham dự. Đo khả năng thực hiện và chất lượng vận hành sau chuyển giao.

| Metric | Ý nghĩa |
|---|---|
| Critical competency coverage | Tỷ lệ critical task có đủ người đạt mức yêu cầu theo rota. |
| Independent assessment pass rate | Tỷ lệ bài thực hành đạt không cần trợ giúp critical. |
| Retest rate | Tỷ lệ cần đánh giá lại sau remediation. |
| Single-person dependency count | Số critical task chỉ có một người đủ năng lực. |
| Access readiness | Tỷ lệ role/task có quyền đúng và đã test. |
| Alert response readiness | Kết quả test page, acknowledgement và escalation. |
| Runbook execution success | Tỷ lệ rehearsal thực hiện đúng và verify đạt. |
| Hypercare escalation rate | Tần suất cần đội bàn giao hỗ trợ ngoài kế hoạch. |
| Handover-related incident | Incident/near miss có nguyên nhân từ gap bàn giao. |
| Conditional action closure | Tỷ lệ action có điều kiện được đóng đúng hạn. |

Metric cần có định nghĩa, nguồn và thời gian đo. Không đặt target tùy ý; mục tiêu phải theo risk, service criticality và policy.

## 22. Mẫu competency và acceptance record

### 22.1. Mẫu competency matrix

```yaml
competency_matrix:
  service: order-platform
  revision: "1.2"
  owner: receiving-operations-lead
  reviewed_at: "2026-12-01"
  roles:
    - role: primary-oncall
      required_competencies:
        - task_id: alert-triage
          required_level: 3
          critical: true
        - task_id: application-rollback
          required_level: 3
          critical: true
        - task_id: database-restore-coordination
          required_level: 2
          critical: true
    - role: data-specialist
      required_competencies:
        - task_id: database-restore
          required_level: 3
          critical: true
  coverage:
    primary_rotation_verified: true
    backup_rotation_verified: true
    single_person_dependencies:
      - task_id: database-restore
        mitigation: recovery-team-backup
```

### 22.2. Mẫu practical assessment

```yaml
competency_assessment:
  id: ASSESS-ORDER-2026-021
  service: order-platform
  task_id: alert-triage
  candidate_role: primary-oncall
  scenario: database-connection-saturation
  environment: controlled-rehearsal
  assessor: operations-assessor
  assessed_at: "2026-12-01T09:30:00Z"
  criteria:
    scope_identified: pass
    impact_assessed: pass
    runbook_selected: pass
    preconditions_checked: pass
    escalation_correct: pass
    postcondition_verified: pass
    evidence_recorded: pass
    critical_safety_error: false
  assistance_level: none_on_critical_steps
  result: pass_independent
  evidence_ref: evidence/handover/ASSESS-ORDER-2026-021
```

### 22.3. Mẫu operational acceptance

```yaml
operational_acceptance:
  id: HANDOVER-ORDER-2026-006
  service: order-platform
  scope:
    environments: [production]
    regions: [region-a, region-b]
    responsibilities:
      - alert-triage
      - routine-operations
      - application-release
  handing_over_owner: platform-operations
  receiving_owner: service-operations
  competency_matrix_ref: evidence/handover/competency-matrix-v1.2
  assessment_refs:
    - ASSESS-ORDER-2026-021
  access_test: pass
  oncall_coverage: pass
  critical_runbooks_rehearsed: pass
  status: conditionally_accepted
  conditions:
    - task: database-restore
      restriction: receiving_team_coordinates; recovery_team_executes
      owner: data-platform-lead
      expires_at: "2027-01-15"
  effective_at: "2026-12-05T09:00:00+07:00"
  approvers:
    handing_over_owner: approved
    receiving_owner: approved
    service_owner: approved
```

Các record trên chỉ minh họa cấu trúc. Không dùng kết quả, tên role, ngày hoặc trạng thái mẫu làm bằng chứng thực tế. Acceptance phải trỏ tới assessment và access/on-call evidence thật.

## 23. Ví dụ xuyên suốt: chuyển giao Order Platform cho đội vận hành

Đội Platform hiện đang vận hành Order Platform và muốn chuyển routine operation cùng primary on-call sang Service Operations. Database restore vẫn do Data Platform chịu trách nhiệm chuyên môn.

### 23.1. Chốt phạm vi

Hai bên xác định đội nhận sẽ theo dõi alert, triage, chạy routine check, thực hiện application release theo change approval và điều phối incident. Database restore là shared/escalated responsibility: đội nhận nhận diện trigger, mở recovery incident và phối hợp; Data Platform thực thi restore.

### 23.2. Lập competency matrix

Các task critical gồm alert triage, runbook execution, application rollback, queue inspection, data incident escalation và stakeholder update. Đội xác định primary/backup coverage cho từng ca và phát hiện một ca cuối tuần chưa có người đạt mức độc lập cho application rollback.

### 23.3. Shadow và reverse-shadow

Trong shadowing, đội nhận quan sát Platform xử lý một alert database saturation. Trong reverse-shadow, người nhận thực hiện triage trên rehearsal environment, xác định đúng scope, mở incident, đọc runbook, kiểm tra connection pool và escalation tới Data Platform. Assessor ghi kết quả và mức trợ giúp.

### 23.4. Xử lý gap

Đội bổ sung một buổi thực hành rollback application và cập nhật rota cuối tuần. Database restore vẫn là nhiệm vụ của Data Platform; đội nhận phải đạt competency điều phối recovery và biết giới hạn quyền. Không giao restore độc lập khi chưa có assessment.

### 23.5. Acceptance

Sau khi access, alert route, runbook rehearsal và coverage được xác minh, hai service owner ký conditional acceptance với điều kiện Data Platform tiếp tục backup coverage cho restore đến ngày review đã thống nhất. Effective time chỉ bắt đầu khi rota và service catalog được cập nhật.

### 23.6. Hypercare

Trong giai đoạn transition, Platform tham gia review incident và câu hỏi vận hành. Các lần đội cũ phải thực hiện thay được ghi lại để xác định skill gap hoặc tài liệu thiếu. Khi điều kiện hết hạn được đáp ứng, hai bên cập nhật acceptance lên trạng thái đầy đủ.

## 24. Bằng chứng cần có trong hồ sơ ORR

| Nhóm | Bằng chứng | Reviewer cần xác minh |
|---|---|---|
| Responsibility scope | Service/environment/task boundary và authority. | Đội nhận biết chính xác việc mình chịu trách nhiệm. |
| Competency matrix | Role, task, required level và team coverage. | Critical task có đủ năng lực theo ca. |
| Assessment plan | Scenario, rubric, assessor và safety boundary. | Phương pháp đánh giá phù hợp risk. |
| Practical result | Runbook execution, reverse-shadow và drill record. | Người nhận thực hiện được task đã giao. |
| Critical safety | Critical error, assistance level và stop behavior. | Không có hành vi vượt quyền hoặc gây mất an toàn. |
| Monitoring/alert | Dashboard walkthrough, page test và acknowledgement. | Đội nhận phát hiện và phản ứng được. |
| Incident response | Tabletop/simulation, escalation và communication. | Có thể phối hợp trong incident. |
| Recovery/continuity | Restore/failover/degraded-mode exercise hoặc role-specific coordination test. | Biết thực hiện hoặc gọi đúng chuyên gia. |
| Access/tool | Access test, role, audit và secret/break-glass procedure. | Có quyền đúng và dùng đúng cách. |
| On-call coverage | Rota, primary/backup, page routing và escalation test. | Coverage thực tế hoạt động. |
| Gap/remediation | Skill gap, training, retest và temporary control. | Khoảng trống có owner và cách xử lý. |
| Acceptance decision | Status, condition, approver và effective time. | Trách nhiệm chuyển đúng thời điểm/phạm vi. |
| Hypercare | Support plan, escalation và exit criteria. | Transition support có giới hạn và owner. |

Evidence cần ghi service, scope, environment, scenario, timestamp/timezone, assessor, candidate role, rubric version, mức trợ giúp và artifact reference. Không lưu secret, personal data hoặc customer payload không cần thiết trong assessment record.

## 25. Điều kiện nghiệm thu cho competency-based handover

| ID | Điều kiện nghiệm thu | Bằng chứng |
|---|---|---|
| HOV-CONTEXT-01 | Phạm vi trách nhiệm và authority được xác định. | Responsibility scope và service catalog. |
| HOV-MATRIX-02 | Critical task có required competency level và owner. | Competency matrix có version. |
| HOV-COVER-03 | Đủ primary/backup coverage theo rota. | Coverage matrix và paging test. |
| HOV-CRIT-04 | Critical task được xác minh bằng practical assessment phù hợp. | Assessment result và evidence. |
| HOV-SAFE-05 | Người nhận biết stop condition, giới hạn quyền và escalation. | Rubric/observed exercise. |
| HOV-OBS-06 | Monitoring, alert routing và acknowledgement được kiểm tra. | Alert route test và dashboard walkthrough. |
| HOV-RUN-07 | Runbook critical được thực hành và postcondition xác minh. | Reverse-shadow/rehearsal record. |
| HOV-INC-08 | Incident response và communication được diễn tập. | Tabletop/simulation report. |
| HOV-REC-09 | Recovery/continuity responsibility và specialist escalation rõ. | Recovery exercise/coordination evidence. |
| HOV-ACCESS-10 | Tool/access đúng scope và audit hoạt động. | Access test và IAM review. |
| HOV-GAP-11 | Skill gap có remediation, owner, due date và retest. | Remediation register. |
| HOV-ACCEPT-12 | Acceptance status, condition, approver và effective time được ghi. | Signed operational acceptance. |
| HOV-HYPER-13 | Hypercare và exit criteria được thống nhất khi cần. | Transition support plan. |
| HOV-REVIEW-14 | Competency có trigger review khi thay đổi. | Competency review policy. |

Không đánh dấu đạt chỉ vì có attendance, tài liệu hoặc chữ ký nhận bàn giao. Reviewer cần xác minh năng lực phù hợp với task và coverage thực tế; approver cần xác nhận đúng phạm vi và thẩm quyền.

## 26. Những lỗi thường gặp

**Dùng attendance làm bằng chứng năng lực.** Người tham dự có thể chưa thực hành. Dùng practical assessment và observed evidence.

**Đánh giá một cá nhân rồi kết luận cả đội sẵn sàng.** Rota có thể thiếu coverage. Kiểm tra primary/backup theo ca.

**Chỉ kiểm tra happy path.** Người nhận có thể không biết khi nào phải dừng. Thêm exception, ambiguous state và escalation scenario.

**Assessor làm thay nhưng vẫn đánh dấu pass.** Không chứng minh độc lập. Ghi assistance level và yêu cầu retest.

**Cấp quyền admin để người nhận tự học.** Tạo blast radius lớn. Dùng least privilege và môi trường thực hành.

**Runbook có nhưng chưa ai chạy.** Bước có thể sai hoặc thiếu quyền. Thực hiện reverse-shadow và ghi postcondition.

**Không kiểm tra page routing.** Người nhận có kỹ năng nhưng không nhận được alert. Test notification end-to-end.

**Không xác định ranh giới với specialist team.** Đội nhận có thể thực hiện restore hoặc security action vượt authority. Ghi rõ task tự làm và task escalation.

**Conditional acceptance không có expiry.** Gap tồn tại vô thời hạn. Đặt owner, deadline, support và trigger thu hồi.

**Chuyển trách nhiệm trước khi rota cập nhật.** Incident có thể page sai team. Đồng bộ effective time với service catalog và on-call schedule.

**Hypercare không có ranh giới.** Đội bàn giao tiếp tục vận hành thay mà không ai nhận trách nhiệm thật. Ghi primary operator và transition support role.

**Không đánh giá lại sau thay đổi.** Năng lực và runbook có thể không còn phù hợp. Định nghĩa competency revalidation trigger.

## 27. Checklist trước khi xác nhận tiếp nhận trách nhiệm

- [ ] Service, environment, component, task và authority scope được xác định.
- [ ] Critical task được phân loại theo impact và risk.
- [ ] Competency matrix có role, required level, owner và revision.
- [ ] Coverage được xác minh theo primary/backup rota và giờ hỗ trợ.
- [ ] Assessor, scenario, rubric và safety boundary đã được chuẩn bị.
- [ ] Knowledge check không bị dùng thay cho practical assessment.
- [ ] Shadowing và reverse-shadowing đã bao phủ task critical.
- [ ] Người nhận thực hiện runbook và xác minh postcondition.
- [ ] Monitoring/dashboard/alert/page routing được kiểm tra.
- [ ] Incident response, escalation và communication đã được diễn tập.
- [ ] Recovery/degraded-mode responsibility và specialist boundary rõ ràng.
- [ ] Access/tool đúng scope, least privilege và audit được xác minh.
- [ ] Critical safety error được ghi và xử lý; không có pass giả do assessor can thiệp.
- [ ] Skill gap có remediation, owner, due date và retest.
- [ ] Conditional item có guardrail, support, expiry và revocation trigger.
- [ ] Acceptance approver đúng thẩm quyền.
- [ ] Effective time đồng bộ với rota, service catalog và contact route.
- [ ] Hypercare/transition support và exit criteria được thống nhất.
- [ ] Evidence, decision và acceptance record được lưu ở repository có kiểm soát.
- [ ] Trigger revalidation khi architecture, tool, runbook hoặc team thay đổi được xác định.

Chỉ xác nhận tiếp nhận trách nhiệm khi đội nhận chứng minh được năng lực phù hợp với nhiệm vụ được giao, có đủ người trực và quyền truy cập đúng phạm vi, biết khi nào phải dừng hoặc escalation, đồng thời có thể tạo evidence cho hoạt động của mình. Shadowing giúp truyền đạt kinh nghiệm; reverse-shadowing và simulation chứng minh khả năng thực hiện; competency matrix cho thấy coverage; acceptance record xác định phạm vi, điều kiện và thời điểm chuyển trách nhiệm. Cách tiếp cận này giúp handover trở thành một quyết định vận hành có thể kiểm tra và duy trì sau go-live.
