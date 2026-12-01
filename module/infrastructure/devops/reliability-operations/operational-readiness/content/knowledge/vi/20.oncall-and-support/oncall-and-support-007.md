# Đánh giá tải công việc, khả năng thay thế và tính bền vững của lịch trực

Một dịch vụ có thể có dashboard, alert và runbook đầy đủ nhưng vẫn chưa sẵn sàng vận hành nếu lịch trực chỉ dựa vào một người hiểu hệ thống, người trực nhận quá nhiều cảnh báo hoặc không có người thay thế khi vắng mặt. Khi incident kéo dài, nhiều alert đồng thời hoặc một thành viên nghỉ đột xuất, mô hình trực thiếu dự phòng có thể làm chậm phản ứng và gây kiệt sức cho đội ngũ.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, đánh giá mức sẵn sàng vận hành bao gồm quyền sở hữu, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố. Đánh giá tải công việc, khả năng thay thế và tính bền vững của lịch trực giúp chứng minh dịch vụ có đủ năng lực con người để phát hiện, xử lý và phục hồi sự cố liên tục, kể cả khi người chủ chốt không sẵn sàng.

Bài học này hướng dẫn cách đo workload thực tế, phân biệt coverage với capacity, đánh giá mức độ phụ thuộc vào cá nhân, thiết kế primary/secondary rotation, escalation và handoff, giảm alert noise, dự báo nhu cầu hỗ trợ, bảo vệ thời gian phục hồi sau ca trực và chuẩn bị bằng chứng cho Operational Readiness Review (ORR). Mục tiêu là xây dựng mô hình trực công bằng, có dự phòng và duy trì được trong thời gian dài.

## 1. Hiểu đúng tải công việc của đội trực

On-call workload không chỉ là số lần điện thoại hoặc pager phát tín hiệu. Một ca trực có thể ít page nhưng phải xử lý một incident kéo dài nhiều giờ; một ca khác có nhiều alert tự hồi phục nhưng gây gián đoạn liên tục. Đánh giá cần xem cả số lượng, mức độ, thời gian, độ khó và ảnh hưởng tới công việc thường ngày.

### Các thành phần workload

- **Page/interrupt:** cảnh báo yêu cầu người trực chú ý hoặc hành động ngay.
- **Incident handling:** thời gian phân loại, điều tra, giảm thiểu và phục hồi incident.
- **Escalation/support:** thời gian hỗ trợ nhóm khác hoặc chuyển giao cho chuyên gia.
- **Ticket/request:** yêu cầu hỗ trợ không khẩn cấp, câu hỏi vận hành và việc cần follow-up.
- **Operational toil:** thao tác lặp lại như restart, replay, xử lý backlog, cấp quyền hoặc chạy báo cáo.
- **Planned operational work:** release support, maintenance, capacity review và exercise.
- **Handoff/context switching:** thời gian nhận bàn giao, cập nhật trạng thái và chuyển giữa nhiều vấn đề.
- **Recovery time:** thời gian cần để người trực phục hồi sự tập trung và bàn giao công việc sau một ca căng thẳng.

### Coverage không đồng nghĩa với capacity

Coverage trả lời câu hỏi “có người chịu trách nhiệm trong mọi khoảng thời gian cần thiết không?”. Capacity trả lời “người đó có đủ thời gian, kỹ năng và khả năng xử lý lượng công việc thực tế không?”.

Một lịch trực có thể phủ đủ 24/7 nhưng vẫn không bền vững nếu một người phải xử lý nhiều incident đồng thời, vừa trực vừa hoàn thành toàn bộ công việc dự án hoặc không có người thay thế khi cần escalation.

### Phân biệt trực và hỗ trợ

On-call thường xử lý sự kiện có tính khẩn cấp, có thể ảnh hưởng tới availability, security hoặc dữ liệu. Support có thể bao gồm ticket, yêu cầu truy cập, câu hỏi khách hàng và hướng dẫn sử dụng. Hai luồng có thể dùng chung đội nhưng cần có ưu tiên, SLA, kênh và capacity riêng.

Không để ticket thông thường cạnh tranh với incident critical trong cùng một hàng đợi mà không có cơ chế ưu tiên.

## 2. Thu thập dữ liệu workload trước khi thiết kế lịch trực

Lịch trực nên dựa trên dữ liệu vận hành đủ đại diện. Một tuần yên tĩnh hoặc một incident bất thường không đủ để kết luận nhu cầu dài hạn.

### Nguồn dữ liệu

- Pager/on-call platform: page, acknowledgement, escalation, schedule và override.
- Incident management: severity, timeline, số người tham gia, thời gian phục hồi và follow-up.
- Alerting platform: alert firing, resolved, suppressed, deduplicated và flapping.
- Ticket/support system: volume, priority, age, handling time và backlog.
- Deployment/change system: release, maintenance và incident liên quan thay đổi.
- Time tracking hoặc operational log: thời gian xử lý công việc lặp lại nếu tổ chức có quy trình phù hợp.
- Service telemetry: SLI/SLO, error budget, traffic, queue lag và dependency failure.
- Handoff record: vấn đề đang mở, owner, next action và thời gian bàn giao.

Kết hợp nhiều nguồn để tránh đếm một incident thành nhiều page hoặc bỏ sót công việc không đi qua pager.

### Cửa sổ quan sát

Chọn khoảng thời gian đủ bao phủ:

- Ngày thường và cuối tuần.
- Giờ cao điểm và giờ thấp điểm.
- Chu kỳ thanh toán, báo cáo hoặc batch.
- Release lớn, maintenance và seasonal traffic.
- Incident hiếm nhưng có tác động cao nếu có lịch sử.

Có thể dùng vài tuần tới vài tháng tùy mức biến động và mức độ trưởng thành của dịch vụ. Ghi rõ dữ liệu nào thiếu hoặc chưa đại diện, đặc biệt khi service mới ra mắt chưa có lịch sử incident.

### Chuẩn hóa định nghĩa

Trước khi tính toán, thống nhất:

- Một page là một lần thông báo hay một alert duy nhất sau deduplication?
- Một incident có nhiều page/escalation được tính thế nào?
- Thời gian xử lý bắt đầu từ page, acknowledgement hay lúc incident được xác nhận?
- Thời gian kết thúc là mitigation, service recovery hay incident closure?
- Công việc follow-up sau incident có nằm trong workload trực không?
- Một người được tính là primary, secondary hay incident commander trong thời gian nào?

Không so sánh team nếu định nghĩa và cách thu thập khác nhau mà chưa chuẩn hóa.

## 3. Đo workload bằng nhiều chiều

Không có một chỉ số duy nhất mô tả đầy đủ sức nặng của lịch trực. Nên xây dựng một bộ đo vừa phản ánh số lượng vừa thể hiện ảnh hưởng tới thời gian và sự tập trung.

### Chỉ số tần suất

- Số page trên mỗi ca.
- Số page ngoài giờ làm việc.
- Số incident theo severity.
- Số lần escalation.
- Số ticket/request được phân công cho on-call.
- Số alert lặp lại hoặc flapping.
- Số incident đồng thời.

### Chỉ số thời gian

- Acknowledgement time.
- Time to engage/triage.
- Time to mitigate và time to restore.
- Tổng person-hours theo incident.
- Thời gian follow-up sau incident.
- Thời gian bị gián đoạn trong ca.
- Thời gian handoff và thời gian chờ specialist.

### Chỉ số chất lượng và độ khó

- Tỷ lệ page actionable.
- Tỷ lệ alert false positive hoặc tự hồi phục trước khi người trực hành động.
- Tỷ lệ incident cần escalation.
- Số bước thủ công trong runbook.
- Tỷ lệ incident lặp lại cùng nguyên nhân.
- Mức độ phụ thuộc vào một chuyên gia.
- Tỷ lệ ticket được giải quyết theo self-service/runbook.

### Chỉ số phân bố

Phân tích workload theo:

- Người/nhóm và vai trò primary/secondary.
- Khung giờ, ngày trong tuần và ngày nghỉ.
- Service, dependency và loại alert.
- Severity và loại tác động.
- Region, tenant hoặc nhóm khách hàng phù hợp.
- Release/version và giai đoạn sau thay đổi.

Trung bình toàn team có thể che giấu một người đang chịu phần lớn page hoặc một nhóm ca đêm thường xuyên bị gián đoạn. Hãy xem median, p90/p95, phân bố và các trường hợp cực trị, đồng thời bảo vệ quyền riêng tư của thành viên.

## 4. Ước lượng nhu cầu nhân lực và capacity

Capacity planning cần tách phần thời gian phải có người phủ lịch khỏi phần effort thực tế để xử lý công việc.

### Coverage hours

Với dịch vụ cần trực liên tục, tổng thời gian coverage là 168 giờ mỗi tuần cho một vị trí trực liên tục. Nếu có primary và secondary cùng phải sẵn sàng, đó là hai vai trò coverage riêng. Phép tính này chỉ mô tả số giờ cần phủ; nó không cho biết một nhóm có đủ sức chịu workload hay không.

Khi lập lịch, cần tính thêm:

- Nghỉ phép, ngày lễ và vắng mặt đột xuất.
- Đào tạo, onboarding và thời gian shadow.
- Thời gian nghỉ giữa ca và phục hồi sau incident đêm.
- Nghĩa vụ công việc dự án và vận hành khác.
- Thời gian cần có mặt của chuyên gia theo skill/domain.
- Múi giờ và giới hạn lao động áp dụng cho tổ chức.

Không dùng toàn bộ giờ làm việc danh nghĩa của mọi thành viên như capacity trực khả dụng. Một thành viên đang chịu trách nhiệm dự án critical hoặc không có quyền production chưa chắc có thể thay thế primary ngay lập tức.

### Ước lượng effort

Một phép ước lượng đơn giản cho workload xử lý:

**Effort theo kỳ ≈ số incident/page actionable × thời gian xử lý trung bình**

Nếu có 18 page actionable trong một tuần và mỗi page cần trung bình 35 phút xử lý, effort trực tiếp khoảng 10,5 giờ. Con số này chưa bao gồm context switching, incident đồng thời, handoff, follow-up, công việc support và recovery time.

Với incident nhiều người tham gia, tính person-hours thay vì chỉ elapsed duration. Một incident kéo dài 2 giờ với 3 người tham gia có thể tiêu thụ khoảng 6 person-hours, dù đồng hồ chỉ chạy 2 giờ.

### Dự phòng cho biến động

Capacity cần có khoảng trống cho burst, incident kéo dài và sự kiện hiếm. Không lập lịch để mọi người luôn sử dụng 100% thời gian. Khi không còn buffer, một incident thứ hai hoặc một người vắng mặt có thể làm hệ thống hỗ trợ mất khả năng đáp ứng.

Nên kiểm tra các kịch bản:

- Hai incident critical xảy ra cùng lúc.
- Primary không thể phản hồi và cần secondary tiếp quản.
- Một specialist đang xử lý incident khác.
- Ca trực trùng với release hoặc maintenance.
- Một người nghỉ đột xuất trong tuần có tải cao.
- Incident kéo dài qua thời điểm đổi ca.

## 5. Đánh giá mức độ thay thế và bus factor

Khả năng thay thế (substitutability) là khả năng một người đủ năng lực tiếp quản vai trò hoặc thao tác quan trọng khi người đang phụ trách không sẵn sàng.

### Bus factor

Bus factor mô tả số người tối thiểu có kiến thức cần thiết để duy trì một công việc hoặc thành phần. Nếu chỉ một người hiểu quy trình restore, một người duy nhất có quyền truy cập hoặc chỉ một người biết cách xử lý queue poison message, dịch vụ có rủi ro phụ thuộc cá nhân cao.

Không chỉ đếm số người trong danh sách. Một người chỉ được tính là có thể thay thế khi họ:

- Hiểu kiến trúc và failure mode liên quan.
- Có quyền truy cập cần thiết theo quy trình.
- Biết tìm dashboard, alert và runbook.
- Đã thực hành thao tác hoặc tham gia exercise.
- Có thể ra quyết định trong phạm vi vai trò.
- Biết khi nào phải escalation và ai là người tiếp theo.

### Ma trận kỹ năng

Lập ma trận theo service hoặc nhóm thao tác:

| Năng lực | Primary owner | Backup đã thực hành | Backup đang đào tạo |
|---|---|---|---|
| Triage alert và đánh giá SLI | Có | Có | Có |
| Triển khai/rollback | Có | Có | Đang shadow |
| Database recovery | Có | Chưa | Đang đào tạo |
| Queue và worker recovery | Có | Có | Chưa |
| Security escalation | Có | Có | Chưa |
| Dependency failover | Có | Chưa | Đang đào tạo |

Các trạng thái cần phản ánh bằng chứng: đã thực hành gần đây, đã shadow, chỉ đọc tài liệu hoặc chưa được đào tạo. Không đánh dấu “backup ready” chỉ vì tên người đó có trong danh sách.

### Kiểm tra quyền thay thế

Backup cần có quyền đủ dùng trong tình huống thực tế, nhưng quyền phải được cấp theo least privilege. Nếu cần break-glass, kiểm tra quy trình lấy quyền, MFA, approval, thời hạn và audit trail. Không chia sẻ tài khoản hoặc token để giải quyết vấn đề thiếu người có quyền.

### Kế hoạch giảm phụ thuộc cá nhân

- Pairing và shadow ca trực.
- Rotation qua service/domain.
- Viết và kiểm thử runbook.
- Chia sẻ kiến thức qua incident review và game day.
- Chuẩn hóa quyền và công cụ truy cập.
- Đào tạo người backup theo từng năng lực.
- Xác định owner thứ hai cho thao tác critical.

## 6. Thiết kế rotation primary/secondary và escalation

Lịch trực cần xác định ai nhận trách nhiệm đầu tiên, ai hỗ trợ và khi nào chuyển cấp. Một mô hình đơn giản thường có primary và secondary, nhưng số tầng cần phù hợp với mức critical và quy mô đội.

### Primary

Primary là người nhận page đầu tiên, thực hiện triage, giảm thiểu tác động theo runbook và điều phối phản ứng ban đầu. Primary cần:

- Có quyền và công cụ cần thiết.
- Biết service scope, SLI/SLO và alert policy.
- Có thể gọi secondary hoặc incident commander.
- Có thời gian và khả năng tiếp nhận page trong ca.

### Secondary

Secondary hỗ trợ khi:

- Primary không acknowledgement trong thời gian mục tiêu.
- Incident vượt năng lực hoặc quyền của primary.
- Có nhiều incident đồng thời.
- Cần chuyên môn khác hoặc cần người kiểm tra độc lập thao tác rủi ro cao.
- Primary cần relief trong incident kéo dài.

Secondary không nên chỉ là một tên dự phòng trên lịch; họ cần biết cách nhận thông tin, tham gia và tiếp quản.

### Escalation path

Escalation nên quy định:

- Điều kiện kích hoạt theo severity, thời gian hoặc loại lỗi.
- Người/nhóm tiếp theo và kênh liên hệ.
- Thời gian chờ acknowledgement.
- Cách chuyển quyền chỉ huy và ghi nhận quyết định.
- Trường hợp cần security, database, network hoặc vendor support.
- Cách gọi incident commander và stakeholder communications.

Không dùng escalation như một cách đẩy mọi việc khó sang một cá nhân duy nhất. Cần phân công đúng domain owner và giữ một người điều phối tổng thể khi incident có nhiều nhóm.

### Thay đổi ca

Lịch cần công bố rõ:

- Thời điểm bắt đầu/kết thúc ca và múi giờ.
- Người primary, secondary và escalation contact.
- Kênh page và phương án liên lạc dự phòng.
- Ca thay thế, ngày nghỉ và người xác nhận override.
- Quy trình handoff khi incident đang mở.

## 7. Đánh giá tính bền vững của lịch trực

Một lịch trực bền vững phải duy trì được chất lượng phản ứng mà không tạo gánh nặng kéo dài lên một nhóm nhỏ.

### Các yếu tố cần đánh giá

- Tần suất một người làm primary và secondary.
- Số ca đêm/cuối tuần liên tiếp.
- Mức độ bị gián đoạn trong thời gian nghỉ.
- Khả năng nghỉ bù hoặc phục hồi sau incident đêm.
- Thời gian giữa hai ca có đủ để bàn giao và nghỉ không.
- Số tuần một người phải trực liên tục do thiếu nhân lực.
- Mức độ cân bằng giữa service critical và service ít tải.
- Khả năng cover khi nghỉ phép, đào tạo hoặc vắng mặt đột xuất.

### Dấu hiệu lịch trực không bền vững

- Một người thường xuyên bị gọi dù không nằm trong ca.
- Primary và secondary cùng thuộc nhóm không có người thay thế.
- Một thành viên nhận phần lớn page hoặc incident kéo dài.
- Người trực vừa làm ca đêm vừa phải tham gia lịch họp/công việc bình thường ngay sau đó mà không có cơ chế phục hồi.
- Incident thường xuyên bị bàn giao thiếu ngữ cảnh.
- Người trực không có thời gian xử lý follow-up và toil lặp lại.
- Lịch chỉ hoạt động khi không ai nghỉ phép.

### Nguyên tắc thiết kế

- Luân phiên công bằng dựa trên tải và năng lực, không chỉ chia đều số tuần.
- Có backup thực sự cho mọi vai trò critical.
- Tránh xếp ca kéo dài hoặc nối ca gây thiếu thời gian nghỉ.
- Có cơ chế relief và handoff cho incident kéo dài.
- Có chính sách nghỉ bù hoặc điều chỉnh công việc sau gián đoạn nghiêm trọng.
- Không đặt người chưa được đào tạo làm primary độc lập.
- Tôn trọng múi giờ và quy định lao động áp dụng.

Không có một số lượng thành viên hoặc nhịp rotation phù hợp cho mọi đội. Lựa chọn cần dựa trên coverage, workload, kỹ năng, quy định nội bộ và khả năng thay thế đã kiểm chứng.

## 8. Alert quality và ảnh hưởng tới workload

Alert noise là một trong những nguyên nhân trực tiếp làm lịch trực không bền vững. Mỗi page không cần thiết đều tiêu thụ sự chú ý, làm gián đoạn và giảm khả năng nhận diện cảnh báo thực sự quan trọng.

### Phân loại alert

- Actionable: người trực cần thực hiện hành động ngay.
- Ticket/non-urgent: cần điều tra hoặc xử lý trong giờ làm việc.
- Informational: chỉ để quan sát, không cần page.
- Auto-remediated: hệ thống tự khắc phục và chỉ cần theo dõi xu hướng.
- Duplicate/flapping: nhiều tín hiệu cùng một nguyên nhân hoặc trạng thái liên tục bật/tắt.

### Đánh giá chất lượng

Đo:

- Tỷ lệ page dẫn tới hành động có ích.
- Tỷ lệ page không có hành động sau triage.
- Tỷ lệ alert tự hồi phục trước khi người trực phản ứng.
- Số page trùng trong cùng incident.
- Tỷ lệ alert thiếu runbook hoặc owner.
- Tỷ lệ alert không gắn với SLI/SLO hoặc rủi ro cụ thể.

Không đặt ngưỡng page thấp bằng cách tắt alert quan trọng. Cần phân loại lại severity, cải thiện threshold, deduplication, grouping, inhibition hoặc chuyển sang ticket phù hợp.

### Mục tiêu alerting

Page nên gắn với tác động người dùng, SLO burn rate, security risk hoặc nguy cơ mất dữ liệu cần hành động ngay. Các chỉ số nội bộ chưa gây tác động có thể dùng dashboard hoặc ticket. Alert cần chỉ rõ triệu chứng, phạm vi, owner và runbook.

## 9. Quản lý workload support và yêu cầu ngoài incident

Nhiều đội on-call đồng thời tiếp nhận ticket, câu hỏi từ nhóm khác và yêu cầu truy cập. Nếu không phân luồng, các việc ít khẩn cấp có thể chiếm thời gian cần dành cho incident.

### Phân loại yêu cầu

- P0/P1 hoặc critical incident: phản ứng ngay theo incident policy.
- Operational degradation: xử lý theo severity và SLO.
- Service request: xử lý theo SLA hỗ trợ.
- Access/change request: qua approval workflow.
- How-to/question: knowledge base hoặc office hour.
- Defect/automation request: backlog có owner và priority.

### Thiết kế kênh và thời gian đáp ứng

Ghi rõ:

- Kênh page dành cho incident cần phản ứng ngay.
- Ticket queue dành cho yêu cầu có thể xếp hàng.
- Kênh hỏi đáp và thời gian hỗ trợ.
- SLA/OLA theo loại yêu cầu.
- Cách escalation khi ticket chuyển thành incident.
- Người hoặc nhóm chịu trách nhiệm tiếp nhận ngoài giờ.

Không hứa hỗ trợ 24/7 cho mọi loại ticket nếu capacity và funding chỉ bao phủ incident critical. Phạm vi hỗ trợ phải được công bố rõ cho các nhóm phụ thuộc và stakeholder.

### Giảm ticket lặp lại

- Tạo knowledge base có owner và ngày kiểm chứng.
- Cải thiện self-service và portal request.
- Tự động hóa thao tác an toàn.
- Chuẩn hóa request form và prerequisite.
- Loại bỏ nguyên nhân tạo ticket lặp.
- Theo dõi top request categories và thời gian xử lý.

## 10. Handoff và duy trì ngữ cảnh giữa các ca

Handoff là điểm rủi ro vì incident, change hoặc task có thể kéo dài qua nhiều ca. Bàn giao chỉ ghi “đang xử lý” không đủ để người nhận tiếp tục công việc an toàn.

### Nội dung handoff

- Incident/ticket/change ID và severity.
- Tác động hiện tại và phạm vi đã xác nhận.
- Timeline và hành động đã thực hiện.
- Trạng thái service, SLI/SLO và metric liên quan.
- Giả thuyết đã kiểm tra và kết quả.
- Hành động đang chạy hoặc có rủi ro.
- Next action, owner và deadline.
- Điều kiện escalation hoặc rollback.
- Link dashboard, trace, log và runbook.
- Người nhận đã acknowledgement.

### Handoff trong incident đang mở

Người đang chỉ huy cần bàn giao rõ vai trò incident commander hoặc người điều phối. Người nhận phải xác nhận đã hiểu trạng thái, quyền quyết định và bước tiếp theo. Nếu incident critical đang diễn ra, tránh đổi người chỉ huy giữa một thao tác nguy hiểm nếu chưa có thời điểm chuyển giao an toàn.

### Handoff giữa múi giờ

Với follow-the-sun, chuẩn hóa timestamp theo UTC và ghi rõ múi giờ hiển thị. Trạng thái phải đủ độc lập để nhóm tiếp theo tiếp quản mà không cần gọi người trước để hỏi lại mọi thông tin.

## 11. Dự phòng khi người trực không sẵn sàng

Lịch trực phải xử lý được trường hợp người được xếp ca không thể phản hồi, thiết bị mất kết nối hoặc hệ thống paging gặp sự cố.

### Các tình huống dự phòng

- Primary không acknowledgement trong thời gian quy định.
- Primary đang xử lý incident khác.
- Primary mất kết nối hoặc không thể truy cập công cụ.
- Secondary không sẵn sàng.
- Nhiều người cùng vắng mặt.
- Pager/provider hoặc kênh liên lạc chính gặp outage.
- Incident vượt phạm vi service team.

### Cơ chế dự phòng

- Escalate tự động tới secondary và service owner.
- Có kênh liên lạc thay thế được kiểm thử.
- Có incident commander hoặc duty manager cho incident lớn.
- Có danh sách specialist và vendor support đã xác minh.
- Có break-glass theo approval và audit.
- Có quyền tiếp quản schedule khi thay ca khẩn cấp.
- Có phương án liên hệ khi hệ thống identity/paging chính không khả dụng.

Danh sách liên lạc phải được bảo vệ và cập nhật. Không lưu số điện thoại cá nhân hoặc thông tin nhạy cảm trong tài liệu công khai; dùng hệ thống on-call có kiểm soát quyền.

## 12. Đánh giá và cải thiện tính bền vững theo chu kỳ

Lịch trực không nên được xem là thiết lập một lần. Workload thay đổi khi traffic, kiến trúc, alert, số service và đội ngũ thay đổi.

### Review định kỳ

Theo chu kỳ phù hợp, đánh giá:

- Page và incident theo ca, người và severity.
- Tỷ lệ actionable, duplicate và alert noise.
- After-hours interruption và incident duration.
- Coverage gaps và override.
- Skill coverage và bus factor.
- Ticket backlog và SLA support.
- Toil lặp lại và cơ hội tự động hóa.
- Nghỉ bù, relief và phản hồi của thành viên.

### Tín hiệu cần điều chỉnh

- Page hoặc person-hours tăng liên tục.
- SLO burn rate tăng và incident lặp lại.
- Một nhóm hoặc cá nhân chịu tải vượt trội.
- Coverage phụ thuộc vào người ngoài team.
- Skill matrix có thao tác critical chỉ một người thực hiện được.
- Alert noise tăng sau release.
- Support ticket tồn đọng kéo dài.
- Tỷ lệ acknowledgement hoặc escalation không đạt mục tiêu.

### Hành động cải thiện

- Sửa alert threshold và grouping.
- Tự động hóa thao tác lặp lại.
- Tăng cross-training và shadowing.
- Điều chỉnh rotation hoặc thêm backup.
- Tách support queue khỏi paging.
- Cải thiện runbook và service ownership.
- Giảm dependency hoặc cải thiện resilience để giảm incident.
- Tăng staffing hoặc thay đổi phạm vi hỗ trợ nếu demand vượt capacity lâu dài.

Không dùng số page cá nhân để đánh giá hiệu suất hoặc quy trách nhiệm đơn giản. Workload là tín hiệu để cải thiện hệ thống và phân bổ nguồn lực; cần diễn giải trong bối cảnh service criticality, incident severity và cơ hội hành động.

## 13. Ví dụ: đánh giá lịch trực của Order Service

Giả sử Order Service cần hỗ trợ production 24/7. Trong 8 tuần gần nhất, đội ghi nhận 42 page, trong đó 25 page actionable, 9 page duplicate/flapping và 8 page tự hồi phục trước khi cần thao tác. Có 6 incident, tổng cộng 31 person-hours; hai incident xảy ra ngoài giờ và kéo dài qua thời điểm đổi ca.

Đội nhận thấy:

1. Phần lớn page actionable tập trung vào queue backlog và payment dependency.
2. Một thành viên xử lý gần một nửa incident vì chỉ người đó hiểu quy trình reconciliation.
3. Secondary có trong lịch nhưng chưa từng thực hành rollback hoặc database recovery.
4. Handoff giữa ca thường thiếu trạng thái message đang retry và operation đã đối soát.
5. Ticket support thông thường được gửi vào cùng kênh page, làm tăng gián đoạn.

Nhóm cải thiện:

- Tách alert queue depth thông tin khỏi page; page theo oldest age và deadline SLO.
- Thêm deduplication và hướng dẫn xử lý payment dependency.
- Tổ chức shadow/exercise để hai thành viên khác thực hành reconciliation và rollback.
- Cập nhật runbook, thêm mẫu handoff và yêu cầu acknowledgement của người nhận.
- Chuyển how-to và access request sang ticket workflow.
- Thiết lập relief khi incident kéo dài và thời gian phục hồi sau ca đêm.
- Đánh giá lại workload sau một chu kỳ đủ dài và xác minh coverage trong kỳ nghỉ.

Kết quả mong đợi không chỉ là giảm số page. Đội cần chứng minh primary/secondary có thể xử lý các tình huống critical, support queue không lấn át incident và workload được phân bố bền vững hơn.

## 14. Bằng chứng cần có trong Operational Readiness Review

ORR cần xác nhận dịch vụ có mô hình hỗ trợ thực tế, có người thay thế và có đủ capacity để duy trì phản ứng trong điều kiện bình thường lẫn cao điểm.

| Bằng chứng | Điều cần xác nhận |
|---|---|
| Support/on-call model | Phạm vi hỗ trợ, coverage hours, severity và kênh tiếp nhận |
| Published rotation | Primary, secondary, escalation, timezone và lịch nghỉ |
| Workload report | Page, incident, person-hours, after-hours và ticket demand |
| Alert quality report | Actionable rate, duplicate, flapping và runbook coverage |
| Capacity assessment | Demand, staffing, buffer và scenario nhiều incident |
| Skills matrix | Năng lực critical, backup đã thực hành và gap đào tạo |
| Access readiness | Quyền production, break-glass, MFA và audit |
| Handoff procedure | Template, acknowledgement và incident ownership transfer |
| Sustainability review | Tần suất trực, relief, recovery và phân bố workload |
| Escalation contacts | Specialist, service owner, incident commander và vendor |
| Exercise evidence | Shadow, game day, failover/rollback và handoff rehearsal |
| Improvement backlog | Alert/toil/skill gaps, owner và due date |

### Câu hỏi ORR

- Có người chịu trách nhiệm cho mọi khoảng thời gian cần coverage không?
- Primary và secondary có đủ quyền, kỹ năng và công cụ không?
- Nếu primary không phản hồi hoặc hai incident xảy ra cùng lúc, ai tiếp quản?
- Workload thực tế đã được đo theo thời gian và mức độ ảnh hưởng chưa?
- Alert có actionable và gắn với runbook không?
- Có thao tác critical phụ thuộc vào một người duy nhất không?
- Lịch có dự phòng nghỉ phép, ngày lễ và vắng mặt đột xuất không?
- Có chính sách relief/handoff cho incident kéo dài và ca đêm không?
- Ticket support có được phân luồng để không cản trở incident critical không?
- Có bằng chứng diễn tập và kế hoạch đóng các gap không?

Nếu lịch trực chỉ hoạt động khi một chuyên gia luôn sẵn sàng, hoặc secondary chưa từng thực hành các thao tác quan trọng, ORR cần ghi nhận rủi ro và yêu cầu phương án giảm phụ thuộc trước khi bàn giao.

## 15. Checklist trước khi bàn giao

Trước khi xác nhận mô hình on-call và support sẵn sàng:

- [ ] Phạm vi support, service tier, severity và coverage hours được công bố.
- [ ] Nguồn dữ liệu workload và định nghĩa page/incident/person-hours thống nhất.
- [ ] Workload được phân tích theo ca, thời gian, severity, service và người/nhóm.
- [ ] Capacity assessment có tính nghỉ phép, đào tạo, incident đồng thời và buffer.
- [ ] Primary, secondary, escalation và incident commander được xác định.
- [ ] Backup đã thực hành các thao tác critical, không chỉ có tên trong lịch.
- [ ] Skill matrix và bus factor có owner cùng kế hoạch đào tạo.
- [ ] Quyền production và break-glass được kiểm chứng theo least privilege.
- [ ] Alert noise, duplicate, flapping và actionable rate được review.
- [ ] Ticket support được phân luồng với incident paging.
- [ ] Handoff có template, next action, owner và acknowledgement.
- [ ] Có relief, nghỉ bù hoặc điều chỉnh công việc sau ca bị gián đoạn nghiêm trọng.
- [ ] Có phương án khi primary/secondary hoặc paging channel không khả dụng.
- [ ] Lịch được review theo workload, skill coverage và phản hồi của thành viên.
- [ ] Đã diễn tập escalation, handoff và ít nhất một tình huống critical.
- [ ] Gap có owner, deadline và bằng chứng ORR.

## Kết luận

Một lịch trực sẵn sàng cần đồng thời có coverage, capacity, kỹ năng thay thế và cách làm việc bền vững. Đếm số page là chưa đủ; cần hiểu person-hours, thời gian bị gián đoạn, độ khó, alert quality, support demand và phân bố tải giữa các thành viên.

Khi primary/secondary có thể thay thế nhau qua thực hành, escalation và handoff rõ ràng, alert gắn với hành động, ticket được phân luồng và lịch có buffer cho nghỉ ngơi, đội ngũ có thể duy trì phản ứng đáng tin cậy trong thời gian dài. ORR nên dựa trên workload report, skill matrix, schedule, exercise evidence và kế hoạch xử lý gap để quyết định dịch vụ đã sẵn sàng bàn giao hay chưa.
