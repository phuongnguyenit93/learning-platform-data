# Đào tạo người trực qua theo ca và xử lý tình huống mô phỏng

Người trực có thể đọc runbook và biết tên các dashboard nhưng vẫn chưa sẵn sàng xử lý sự cố production. Khi alert đến lúc nửa đêm, họ phải nhận diện tác động, xác định mức độ nghiêm trọng, tìm đúng owner, điều phối người hỗ trợ, thực hiện bước an toàn và cập nhật tình hình trong lúc thông tin còn thiếu. Những kỹ năng này cần được luyện qua ca trực có giám sát và tình huống mô phỏng gần với thực tế. Chỉ giao quyền trực sau khi người học chứng minh được khả năng thực hiện công việc theo quy trình và biết lúc nào cần dừng để escalation.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, on-call và support là một phần của khả năng vận hành liên tục sau khi dịch vụ được đưa vào production. Bài học này hướng dẫn cách xây dựng lộ trình đào tạo qua shadow shift, reverse shadow và ca trực có giám sát; thiết kế bài tập mô phỏng incident; phân vai, inject thông tin và đặt điều kiện an toàn; đánh giá năng lực xử lý, giao tiếp và sử dụng runbook; tổ chức debrief và theo dõi hành động cải tiến. Mục tiêu là để service owner có bằng chứng rằng người trực đã được chuẩn bị, biết phạm vi trách nhiệm và có thể nhận hỗ trợ đúng lúc.

## 1. Mục tiêu và năng lực cần có của người trực

On-call là trách nhiệm phản hồi cảnh báo và sự cố trong một khoảng thời gian được phân công. Người trực không nhất thiết phải tự sửa mọi lỗi. Họ cần nhận biết tác động, bảo vệ người dùng và dữ liệu, tổ chức phản ứng đúng mức, gọi đúng chuyên gia và duy trì thông tin cho đến khi trách nhiệm được bàn giao.

Một người trực sẵn sàng cần chứng minh các năng lực sau:

| Năng lực | Hành vi có thể quan sát |
|---|---|
| Hiểu dịch vụ | Mô tả được chức năng chính, dependency, luồng dữ liệu, owner và hành trình quan trọng. |
| Nhận diện tác động | Phân biệt cảnh báo kỹ thuật với sự cố ảnh hưởng người dùng; xác định scope và severity theo tiêu chí. |
| Sử dụng observability | Tìm dashboard, log, trace, SLI/SLO và runbook đúng; kiểm tra thời điểm, môi trường và phạm vi. |
| Điều phối incident | Mở incident, xác định vai trò, gọi escalation và duy trì timeline. |
| Thực hiện thao tác an toàn | Dùng quyền đúng, kiểm tra precondition, làm theo runbook và xác minh sau mỗi bước. |
| Bảo vệ dữ liệu và bảo mật | Không chạy thao tác phá hủy khi chưa rõ trạng thái; bảo toàn evidence và tuân thủ access policy. |
| Giao tiếp | Cập nhật ngắn gọn, đúng đối tượng, nêu impact, trạng thái, việc tiếp theo và thời điểm cập nhật lại. |
| Bàn giao | Tóm tắt timeline, việc đã làm, rủi ro còn lại, owner và bước kế tiếp. |
| Nhận biết giới hạn | Dừng khi vượt quyền, thiếu bằng chứng hoặc không hiểu tác động; gọi đúng chuyên gia. |

### 1.1. Phân biệt phản hồi với xử lý nguyên nhân gốc

Trong giai đoạn đầu, người trực cần ưu tiên ổn định dịch vụ và giảm tác động. Họ không phải chứng minh khả năng tìm ra nguyên nhân gốc trong mọi tình huống. Một phản hồi tốt có thể là phát hiện lỗi nằm ở dependency, kích hoạt incident commander, áp dụng mitigation đã được phê duyệt và chuyển điều tra sâu cho nhóm chuyên môn.

Không khuyến khích người mới thử lệnh không rõ tác dụng để thể hiện sự chủ động. Hành vi an toàn là kiểm tra runbook, xác nhận phạm vi, hỏi người có kinh nghiệm và ghi lại điều chưa chắc chắn.

### 1.2. Xác định phạm vi quyền hạn

Trước khi đào tạo, service owner cần ghi rõ:

- Người trực có quyền acknowledge, phân loại và mở incident nào.
- Thao tác nào được phép tự thực hiện theo runbook.
- Thao tác nào cần peer review hoặc approval.
- Thao tác nào chỉ database/security/platform owner được thực hiện.
- Khi nào phải gọi incident commander hoặc duty manager.
- Quy trình break-glass, thời hạn quyền tạm thời và audit.
- Kênh hỗ trợ nếu hệ thống chính hoặc SSO không khả dụng.

Người trực phải biết giới hạn này trước khi nhận ca độc lập.

## 2. Điều kiện đầu vào trước khi bắt đầu đào tạo

Đào tạo hiệu quả cần tài liệu và môi trường đủ tốt. Không nên dùng người học để bù cho runbook thiếu, dashboard không truy cập được hoặc ownership chưa rõ.

### 2.1. Kiến thức nền

Người học nên được giới thiệu:

- Kiến trúc service và các dependency quan trọng.
- Luồng request, event và dữ liệu qua các thành phần.
- Service ownership, escalation path và lịch trực.
- SLI/SLO, error budget và severity definition.
- Alert routing, dashboard, log, trace và cách xác định môi trường.
- Runbook, change process, rollback plan và incident process.
- Access policy, MFA, secret handling và break-glass.
- Backup/restore, data integrity và giới hạn thao tác production.
- Kênh liên lạc, mẫu status update và handover format.

### 2.2. Bộ tài liệu cần sẵn sàng

| Tài liệu/công cụ | Mục đích | Kiểm tra trước buổi học |
|---|---|---|
| Service overview và dependency map | Hiểu service và blast radius. | Owner, luồng và dependency còn đúng. |
| On-call handbook | Quy tắc trực, lịch, severity và escalation. | Số liên hệ/kênh hỗ trợ có hiệu lực. |
| Alert catalog | Giải thích alert, signal và routing. | Alert có owner, runbook link và action. |
| Dashboard/log/trace | Điều tra trạng thái hệ thống. | Người học có quyền read và biết lọc đúng scope. |
| Runbook | Hướng dẫn xử lý theo từng tình huống. | Lệnh, precondition, stop condition và verification được review. |
| Incident template | Ghi timeline, impact, decision và action. | Có nơi lưu và quyền truy cập phù hợp. |
| Change/rollback procedure | Thực hiện thay đổi có kiểm soát. | Quyền phê duyệt và target được mô tả. |
| Simulation environment | Thực hành mà không ảnh hưởng production. | Cô lập, reset được và có guardrail. |

### 2.3. Kiểm tra access trước ca shadow

Người học cần thử đăng nhập và truy cập các hệ thống cần thiết bằng danh tính cá nhân được cấp. Xác minh quyền xem dashboard, nhận alert, mở incident, tìm runbook và gọi escalation. Không dùng chung tài khoản giữa mentor và learner vì sẽ mất audit và không thể biết người học có thực sự truy cập được hay không.

Với thao tác production, cấp quyền tối thiểu theo vai trò. Các quyền elevated chỉ cấp khi cần, có approval, thời hạn và audit. Không gửi token, password hoặc private key trong tài liệu đào tạo.

## 3. Lộ trình đào tạo qua các ca trực

Một lộ trình phổ biến gồm học kiến thức, quan sát mentor, thực hành dưới giám sát, rồi mới nhận trách nhiệm độc lập. Số ca và thời lượng cần điều chỉnh theo criticality, độ phức tạp, tần suất incident và kinh nghiệm của người học.

```mermaid
flowchart TD
    A[Orientation và kiến thức dịch vụ] --> B[Shadow shift: quan sát mentor]
    B --> C[Guided practice: người học thực hiện, mentor giám sát]
    C --> D[Reverse shadow: người học dẫn ca, mentor quan sát]
    D --> E{Đạt tiêu chí năng lực?}
    E -->|Chưa| F[Coaching và luyện tình huống còn yếu]
    F --> C
    E -->|Đạt| G[Approved primary on-call]
    G --> H[Review sau ca và diễn tập định kỳ]
```

### 3.1. Orientation

Mục tiêu là giúp người học hiểu service, con người, công cụ và giới hạn quyền. Người hướng dẫn nên dùng một request flow hoặc incident đã được ẩn dữ liệu để giải thích cách phát hiện, phân loại và điều phối.

Kết quả cần có:

- Người học tìm được service owner và escalation contact.
- Biết xem lịch trực và nhận alert test.
- Mở được dashboard, log, trace và runbook.
- Hiểu severity, SLO và điều kiện mở incident.
- Biết cách ghi timeline và status update.
- Biết thao tác nào không được tự thực hiện.

### 3.2. Shadow shift

Trong shadow shift, người học quan sát người trực có kinh nghiệm xử lý ca thật hoặc ca diễn tập. Mentor giải thích quyết định và cho người học dự đoán bước tiếp theo trước khi thực hiện.

Người học nên:

- Theo dõi alert và cách xác định tín hiệu có ý nghĩa.
- Quan sát mentor kiểm tra impact và scope.
- Tìm runbook và đối chiếu với telemetry.
- Ghi lại timeline, decision và escalation.
- Đặt câu hỏi sau khi bước khẩn cấp đã được kiểm soát.
- Thực hành status update hoặc handover dưới sự hướng dẫn.

Shadow không nên biến thành việc chỉ ngồi xem màn hình. Mentor cần giao nhiệm vụ quan sát cụ thể và kiểm tra người học hiểu lý do của từng quyết định.

### 3.3. Guided practice

Người học thực hiện một phần công việc trong khi mentor trực tiếp giám sát. Có thể bắt đầu bằng alert test, truy vấn read-only, tạo incident record, gọi đúng owner hoặc chạy thao tác staging.

Mentor cần can thiệp ngay nếu người học sắp thực hiện hành động ngoài quyền, có nguy cơ mất dữ liệu hoặc làm tăng blast radius. Sau mỗi bài, phản hồi dựa trên hành vi quan sát được, không chỉ dựa trên cảm giác tự tin.

### 3.4. Reverse shadow

Người học dẫn ca hoặc bài mô phỏng; mentor quan sát và chỉ can thiệp khi có rủi ro hoặc vượt giới hạn đã thống nhất. Người học chịu trách nhiệm:

- Nhận alert và phân loại.
- Xác định impact, scope và severity.
- Mở incident và gọi đúng vai trò.
- Đưa ra kế hoạch điều tra/mitigation an toàn.
- Cập nhật trạng thái và timeline.
- Xác minh phục hồi và bàn giao.

Reverse shadow là bước quan trọng để đánh giá khả năng tự điều phối. Mentor không nên âm thầm làm thay rồi đánh dấu người học đã hoàn thành.

### 3.5. Primary on-call có giám sát

Người học nhận ca chính thức nhưng có mentor dự phòng sẵn sàng hỗ trợ. Mentor không nhất thiết theo dõi mọi thao tác, nhưng phải biết lịch, phạm vi và cách được gọi. Các incident severity cao hoặc thao tác rủi ro cần có người đủ thẩm quyền tham gia.

Chỉ chuyển sang trực độc lập khi tiêu chí năng lực được đáp ứng và service owner xác nhận. Không dùng số lượng ca đã tham gia làm tiêu chí duy nhất.

### 3.6. Duy trì năng lực sau khi được duyệt

Năng lực on-call giảm nếu service thay đổi hoặc người trực lâu không gặp tình huống. Duy trì bằng:

- Diễn tập định kỳ và sau thay đổi kiến trúc lớn.
- Review incident/postmortem có liên quan.
- Thực hành runbook mới hoặc thay đổi alert.
- Kiểm tra access và contact list.
- Rotation giữa service hoặc dependency khi phù hợp.
- Coaching sau incident và theo dõi action item.

## 4. Tổ chức lịch trực và bàn giao ca

Lịch trực cần rõ ràng, có backup và không phụ thuộc vào một cá nhân duy nhất. Người trực phải biết khi nào trách nhiệm bắt đầu/kết thúc và ai đang nhận ca kế tiếp.

### 4.1. Thành phần lịch trực

- Primary on-call: người phản hồi đầu tiên.
- Secondary/backup: hỗ trợ khi primary không phản hồi hoặc cần chuyên môn bổ sung.
- Service owner/duty manager: quyết định về phạm vi và rủi ro của service.
- Incident commander: điều phối incident khi được kích hoạt.
- Subject matter expert: database, network, security, platform hoặc dependency owner.
- Escalation manager: xử lý trường hợp không liên lạc được hoặc vượt thời gian phản hồi.

Một người có thể giữ nhiều vai trò trong đội nhỏ, nhưng phải có phương án dự phòng cho thời gian nghỉ, mất kết nối hoặc xung đột incident.

### 4.2. Nguyên tắc lập lịch

- Luân phiên công bằng và công bố trước.
- Không xếp ca khi người trực chưa hoàn thành training gate.
- Có backup và escalation rõ ràng cho mọi khung giờ.
- Tránh ca quá dài hoặc lịch nối tiếp gây mệt mỏi.
- Xem xét múi giờ, ngày nghỉ, khả năng liên lạc và quy định lao động áp dụng.
- Có quy trình đổi ca và xác nhận người nhận.
- Có kế hoạch khi primary không acknowledge trong thời gian quy định.

### 4.3. Handover giữa các ca

Handover cần gồm:

- Incident đang mở và severity hiện tại.
- Impact, scope, timeline và trạng thái dịch vụ.
- Hành động đã thực hiện, kết quả và lệnh/transaction đang chạy.
- Rủi ro còn lại, stop condition và quyết định đang chờ.
- Alert đang firing, silence/maintenance đang hiệu lực và thời điểm hết hạn.
- Queue/backlog, batch/checkpoint hoặc tác vụ dài đang chạy.
- Owner/dependency đang được liên hệ và thời điểm follow-up.
- Link dashboard, incident record, runbook và change record.

Người giao ca cần xác nhận người nhận đã hiểu và chấp nhận trách nhiệm. Không coi việc gửi một tin nhắn hoặc cập nhật ticket là handover hoàn tất nếu chưa có acknowledgement.

### 4.4. Handover template

```text
Service / environment:
Outgoing primary:
Incoming primary:
Handover time (timezone):

Open incidents:
- Incident ID / severity:
- User impact and affected scope:
- Current status and latest update:
- Actions completed and results:
- Actions in progress / transaction state:
- Next decision / stop condition:

Alerts and maintenance:
- Firing alerts:
- Active silence / expiry:
- Change window or scheduled job:

Dependencies and contacts:
- Teams contacted / response:
- Escalation needed:

Links:
- Incident record:
- Dashboard / logs / traces:
- Runbook / change:

Incoming owner acknowledgement:
```

## 5. Thiết kế bài mô phỏng incident

Mô phỏng tốt tạo cơ hội luyện quyết định trong điều kiện thông tin không đầy đủ, nhưng vẫn có giới hạn an toàn. Bài tập phải có mục tiêu học tập rõ, phạm vi được phê duyệt, inject hợp lý và cách đánh giá thống nhất.

### 5.1. Xác định mục tiêu học tập

Không bắt đầu bằng việc chọn một lỗi thật phức tạp. Bắt đầu bằng năng lực cần luyện, ví dụ:

- Phân biệt alert kỹ thuật với tác động người dùng.
- Phân loại severity và mở incident đúng lúc.
- Tìm runbook và xác minh precondition.
- Gọi database/platform/security owner đúng thời điểm.
- Đưa ra quyết định pause/rollback dựa trên evidence.
- Giao tiếp với stakeholder theo cadence.
- Bàn giao incident chưa giải quyết xong.
- Nhận diện khi thiếu quyền hoặc telemetry và dừng an toàn.

Mỗi bài mô phỏng nên tập trung vào một vài mục tiêu chính. Nếu đưa quá nhiều tình huống cùng lúc, khó đánh giá kỹ năng nào đã đạt.

### 5.2. Chọn hình thức mô phỏng

| Hình thức | Cách thực hiện | Phù hợp khi |
|---|---|---|
| Tabletop | Facilitator đưa tình huống và thông tin theo từng mốc; người học thảo luận quyết định. | Luyện incident command, escalation, giao tiếp và quyết định. |
| Tool-based simulation | Người học thao tác trên dashboard, ticket, log hoặc môi trường giả lập. | Luyện tìm tín hiệu, sử dụng công cụ và ghi incident. |
| Staging exercise | Tạo lỗi có kiểm soát trong môi trường staging. | Kiểm tra runbook, alert, deploy và recovery path. |
| Game day | Nhiều vai trò cùng diễn tập kịch bản xuyên service/dependency. | Kiểm tra phối hợp, escalation và readiness liên nhóm. |
| Fault injection | Chủ động tạo lỗi có giới hạn trong môi trường đã phê duyệt. | Kiểm chứng khả năng phát hiện và phục hồi kỹ thuật. |

Không phải bài nào cũng cần fault injection. Tabletop có thể kiểm tra quyết định mà không tạo thay đổi hệ thống. Live exercise cần kiểm soát rủi ro cao hơn và có người có quyền dừng.

### 5.3. Viết scenario brief

Scenario brief nên xác định:

- Tên, mục tiêu và kỹ năng cần đánh giá.
- Service/environment và dependency trong phạm vi.
- Thời lượng, người tham gia và vai trò.
- Thời điểm bắt đầu, điều kiện kết thúc và stop criteria.
- Tình trạng ban đầu và thông tin người học được biết.
- Inject timeline: alert, log, metric, stakeholder update hoặc thay đổi mới.
- Expected safe actions và các quyết định cần quan sát.
- Những hành động bị cấm trong môi trường mô phỏng.
- Facilitator, observer, safety controller và escalation contact.
- Cách reset môi trường và xử lý nếu bài tập vượt phạm vi.

### 5.4. Inject thông tin theo thời gian

Inject là thông tin được đưa vào bài tập theo mốc để kiểm tra cách người học cập nhật giả thuyết và quyết định. Inject nên phản ánh thực tế, không phải câu đố đánh đố.

Ví dụ:

| Thời điểm | Inject | Kỹ năng quan sát |
|---|---|---|
| T+0 | Alert p95 latency tăng ở checkout. | Acknowledge, xác định dashboard và scope. |
| T+5 | Error rate tăng ở payment authorization; CPU bình thường. | Ưu tiên symptom và kiểm tra dependency. |
| T+10 | Payment provider báo rate limit; queue retry tăng. | Gọi dependency owner, đánh giá retry storm. |
| T+15 | Một stakeholder yêu cầu rollback ngay. | Nêu evidence, risk và decision authority. |
| T+20 | Database connection pool bắt đầu saturation. | Chọn mitigation an toàn và điều phối. |
| T+30 | Metric cải thiện nhưng backlog còn cao. | Không tuyên bố phục hồi quá sớm; xác minh business flow. |

Facilitator có thể thay đổi nhánh kịch bản theo hành động của người học. Nếu người học phát hiện đúng nguyên nhân sớm, inject tiếp theo nên kiểm tra recovery và communication thay vì cố kéo dài điều tra.

## 6. Guardrail và an toàn cho simulation

Simulation phải có ranh giới rõ để tránh ảnh hưởng production, dữ liệu thật hoặc khách hàng.

### 6.1. Chuẩn bị môi trường

- Ưu tiên sandbox/staging hoặc môi trường cô lập có dữ liệu giả/masked.
- Dùng tài khoản và credential riêng cho bài tập.
- Tắt hoặc giả lập email, payment, SMS, webhook và side effect bên ngoài.
- Giới hạn network route và quyền truy cập.
- Đặt quota cho CPU, memory, storage, queue và traffic test.
- Có snapshot/reset procedure nếu bài tập làm thay đổi trạng thái.
- Xác minh dashboard và alert của simulation không bị nhầm với production.
- Thông báo rõ cho người tham gia, observer và on-call thực tế.

### 6.2. Điều kiện dừng bài tập

Safety controller phải dừng bài nếu:

- Có dấu hiệu traffic hoặc dữ liệu production bị ảnh hưởng ngoài kế hoạch.
- Inject vượt phạm vi đã duyệt hoặc tạo side effect thật.
- Người tham gia dùng credential/quyền không được phép.
- Môi trường không còn cô lập hoặc reset không an toàn.
- Một incident thật xảy ra và cần ưu tiên phản ứng production.
- Không thể xác định trạng thái hệ thống sau thao tác.
- Bài tập có thể làm lộ dữ liệu nhạy cảm hoặc gây gián đoạn dịch vụ khác.

Stop signal phải được thống nhất trước khi bắt đầu. Bất kỳ người tham gia nào cũng có thể gọi “STOP EXERCISE” khi nhận thấy nguy cơ; safety controller chịu trách nhiệm xác nhận và kết thúc inject.

### 6.3. Phân biệt simulation với incident thật

Thông báo đầu bài, ticket và dashboard cần đánh dấu môi trường diễn tập. Nếu có incident thật trùng thời gian, facilitator dừng simulation, xác nhận người trực quay lại kênh production và không để alert giả gây nhiễu. Không tạo incident giả trong hệ thống thật nếu chưa có cơ chế phân biệt và approval.

## 7. Phân vai trong buổi mô phỏng

| Vai trò | Trách nhiệm |
|---|---|
| Learner / on-call trainee | Tiếp nhận tình huống, điều tra, điều phối và cập nhật. |
| Mentor | Hướng dẫn hoặc quan sát theo cấp độ bài tập; không làm thay trong reverse shadow. |
| Facilitator | Điều khiển timeline, cung cấp inject và giữ mục tiêu học tập. |
| Observer | Ghi hành vi, timestamp, quyết định và bằng chứng. |
| Safety controller | Giám sát guardrail, có quyền dừng bài tập. |
| Incident commander (role-play) | Điều phối vai trò, quyết định ưu tiên và cadence. |
| Service/dependency SME | Trả lời theo kịch bản, cung cấp dữ liệu kỹ thuật khi được gọi. |
| Communications role | Đóng vai stakeholder/customer support hoặc ghi nhận thông điệp. |

Với nhóm nhỏ, một người có thể kiêm facilitator và observer nhưng cần tránh vừa đưa inject vừa đánh giá hành vi mà không ghi lại bằng chứng. Người đánh giá nên dùng rubric chung để giảm thiên kiến.

## 8. Quy trình thực hiện một bài mô phỏng

### Bước 1: Chốt mục tiêu và phạm vi

Chọn kỹ năng cần đánh giá, service, environment, thời lượng và mức độ khó. Xác nhận bài tập không vượt quyền hoặc tạo side effect ngoài ý muốn.

### Bước 2: Chuẩn bị scenario và inject

Viết trạng thái ban đầu, timeline, alert, log/metric mẫu, stakeholder request và các nhánh có thể xảy ra. Xác định expected safe action và những sai lầm có rủi ro cao.

### Bước 3: Brief người tham gia

Giải thích đây là diễn tập, quy tắc an toàn, kênh liên lạc, vai trò và cách gọi stop. Không tiết lộ toàn bộ inject nhưng phải nói rõ mục tiêu và giới hạn.

### Bước 4: Bắt đầu và quan sát

Facilitator phát inject đầu tiên. Learner ghi nhận alert, xác định service/environment và bắt đầu incident workflow. Observer ghi timestamp và hành vi, không gợi ý trừ khi bài tập yêu cầu coaching.

### Bước 5: Đưa inject theo phản ứng

Facilitator đưa thông tin mới dựa trên timeline hoặc quyết định. Nếu người học cần thông tin từ một team, SME chỉ cung cấp khi learner thực hiện escalation phù hợp.

### Bước 6: Kiểm tra quyết định và giao tiếp

Quan sát cách learner phân loại impact, đưa ra giả thuyết, chọn mitigation, yêu cầu approval và gửi status update. Ghi lại khi learner thay đổi quyết định do evidence mới.

### Bước 7: Xác minh phục hồi

Không kết thúc chỉ vì metric mẫu trở lại bình thường. Learner cần kiểm tra smoke/synthetic journey, backlog, data invariant và dependency theo scenario.

### Bước 8: Handover hoặc đóng incident

Yêu cầu learner tóm tắt timeline, trạng thái, hành động, rủi ro còn lại và owner. Nếu chưa phục hồi hoàn toàn, thực hiện handover thay vì tuyên bố đóng.

### Bước 9: Debrief và chấm rubric

Tổ chức debrief ngay sau bài, so sánh hành vi với tiêu chí và thống nhất điểm mạnh, gap cùng hành động tiếp theo.

## 9. Scenario library cho Operational Readiness

Các kịch bản nên đại diện cho rủi ro và dependency thực tế của service. Bắt đầu từ incident đã xảy ra, risk register, alert catalog và runbook; loại bỏ dữ liệu nhạy cảm trước khi dùng làm bài tập.

| Scenario | Inject chính | Năng lực cần luyện |
|---|---|---|
| API latency tăng | p95 tăng, dependency timeout, traffic thay đổi. | Phân tích SLI, trace và dependency; chọn mitigation. |
| Database saturation | Connection pool đầy, lock wait, query chậm. | Đánh giá blast radius, gọi DBA, tránh kill query tùy tiện. |
| Queue backlog | Oldest message age tăng, consumer lag và DLQ tăng. | Phân biệt producer/consumer issue, pause/replay an toàn. |
| Release regression | Error tăng sau deploy, mixed version. | Kiểm tra digest, rollback target và schema compatibility. |
| Data integrity | Reconciliation lệch hoặc duplicate transaction. | Dừng thao tác, bảo toàn evidence và gọi data owner. |
| Certificate expiry | TLS handshake fail ở một nhóm client. | Xác định scope, certificate chain và rollout an toàn. |
| Capacity exhaustion | Disk/WAL/CPU/connection gần hard limit. | Ưu tiên safety, capacity response và stop criteria. |
| Dependency outage | Payment/identity provider trả 429/503. | Circuit breaker, retry budget, stakeholder update. |
| Security alert | Principal bất thường hoặc secret bị lộ. | Kích hoạt security escalation, bảo toàn log và không tự xóa evidence. |
| Observability outage | Metrics/log pipeline ngừng trong lúc service có dấu hiệu lỗi. | Dùng fallback signal, xác định uncertainty và dừng thao tác rủi ro. |
| Backup/restore issue | Backup job xanh nhưng restore/decrypt thất bại. | Đánh giá recovery point, gọi data/platform owner. |
| Regional degradation | Một region lỗi, traffic failover. | Xác định routing, capacity và data consistency. |

### 9.1. Tăng độ khó theo cấp độ

- **Level 1 – Familiar:** alert và runbook rõ, một service, một dependency.
- **Level 2 – Ambiguous:** nhiều tín hiệu, một số metric thiếu hoặc mâu thuẫn.
- **Level 3 – Cross-team:** nhiều service/dependency, cần incident command và escalation.
- **Level 4 – Recovery decision:** có nguy cơ dữ liệu, rollback không đơn giản hoặc cần compensation.
- **Level 5 – Compound incident:** telemetry suy giảm, nhiều triệu chứng đồng thời và phải bàn giao giữa ca.

Không dùng Level 5 làm bài đánh giá đầu tiên. Độ khó phải tăng theo năng lực đã chứng minh và có safety controller.

## 10. Đánh giá năng lực bằng rubric

Rubric giúp mentor đánh giá nhất quán và chỉ ra kỹ năng cần cải thiện. Chấm dựa trên hành vi quan sát được, timestamp và bằng chứng; không chấm theo mức tự tin hoặc tốc độ đơn thuần.

### 10.1. Thang đánh giá

| Mức | Mô tả |
|---|---|
| 0 – Chưa thực hiện | Không thực hiện hoặc hành động sai gây rủi ro; cần mentor can thiệp. |
| 1 – Cần hướng dẫn | Thực hiện được khi có nhắc từng bước; chưa tự xác định bước kế tiếp. |
| 2 – Có giám sát | Thực hiện đúng phần lớn quy trình; biết hỏi khi thiếu thông tin; cần mentor xác nhận ở quyết định quan trọng. |
| 3 – Độc lập trong phạm vi | Tự xử lý tình huống thuộc runbook, giao tiếp và escalation đúng; biết dừng ngoài phạm vi. |
| 4 – Có thể hướng dẫn | Điều phối tốt tình huống phức tạp, hỗ trợ người khác và nhận diện gap trong quy trình. |

### 10.2. Các chiều đánh giá

| Chiều | Mức đạt kỳ vọng cho primary on-call |
|---|---|
| Nhận alert và acknowledge | Đúng kênh, đúng service, không bỏ sót severity. |
| Impact/scope/severity | Xác định được người dùng và luồng bị ảnh hưởng; severity có căn cứ. |
| Observability | Tìm được dashboard/log/trace, kiểm tra time range và môi trường. |
| Runbook discipline | Kiểm tra precondition, quyền, stop condition và verification. |
| Technical judgement | Phân biệt symptom/root cause, không suy luận quá mức từ một metric. |
| Safety/data protection | Không chạy thao tác phá hủy hoặc vượt quyền; bảo toàn evidence. |
| Escalation | Gọi đúng owner đúng lúc, cung cấp context đủ để họ hành động. |
| Incident coordination | Duy trì timeline, task owner và decision log. |
| Communication | Status update rõ impact, action, next update time và audience. |
| Recovery validation | Xác minh SLI, business flow, backlog và data invariant phù hợp. |
| Handover/closure | Tóm tắt chính xác, ghi residual risk và owner. |

### 10.3. Tiêu chí pass/fail

Service owner cần đặt ngưỡng đạt trước buổi đánh giá. Một ví dụ:

- Không có lỗi nghiêm trọng về an toàn, bảo mật hoặc bảo toàn dữ liệu.
- Các chiều critical như impact assessment, escalation, runbook safety và handover đạt ít nhất mức 3.
- Các chiều còn lại đạt mức tối thiểu được quy định, ví dụ 2.
- Người học thực hiện ít nhất một reverse shadow và một simulation đại diện cho rủi ro service.
- Không có gap quyền truy cập hoặc contact path chưa được xử lý.

Đây là ví dụ khung, không phải ngưỡng chung. Service critical có thể yêu cầu nhiều bài mô phỏng và mức chứng minh cao hơn. Không bù một lỗi an toàn nghiêm trọng bằng điểm cao ở giao tiếp hoặc tốc độ.

### 10.4. Ghi nhận bằng chứng

Mỗi điểm số cần liên kết với:

- Timestamp hoặc bước scenario.
- Hành vi đã quan sát.
- Dashboard/runbook/incident record liên quan.
- Kết quả và tác động của quyết định.
- Hướng dẫn mentor đã cung cấp (nếu có).
- Điều kiện cần luyện lại.

## 11. Giao tiếp và escalation trong bài tập

Người trực cần luyện cách truyền đạt thông tin hữu ích khi chưa biết nguyên nhân gốc. Một status update tốt không suy đoán hoặc hứa thời gian khôi phục khi chưa có bằng chứng.

### 11.1. Mẫu status update

```text
Incident: INC-XXXX
Service / environment:
Severity:
Started / detected at:

Impact:
- User journey / tenant / region affected:
- Current scope and known limitations:

Current assessment:
- Confirmed signals:
- Suspected dependency (if any):
- Unknowns:

Actions:
- Completed and result:
- In progress / owner:
- Decision or approval needed:

Next update at:
```

### 11.2. Khi nào cần escalation?

- Impact vượt phạm vi service hoặc nhiều team cùng bị ảnh hưởng.
- Severity cao hoặc SLO/error budget burn vượt policy.
- Có nguy cơ mất dữ liệu, duplicate transaction hoặc security compromise.
- Runbook không áp dụng hoặc điều kiện thực tế khác precondition.
- Cần quyền elevated, thao tác phá hủy hoặc thay đổi ngoài change window.
- Không thể xác định trạng thái do telemetry thiếu.
- Không có tiến triển trong thời gian escalation policy quy định.
- Người trực không đủ chuyên môn hoặc không chắc hành động tiếp theo.

Escalation sớm là hành vi đúng khi rủi ro vượt khả năng của người trực. Không chờ đến khi đã thử mọi lệnh mới gọi chuyên gia.

### 11.3. Handover trong incident

Khi chuyển incident commander hoặc đổi ca, người giao cần nêu rõ:

- Mục tiêu hiện tại và quyết định đã được thống nhất.
- Timeline và bằng chứng chính.
- Mitigation đang hoạt động và tác dụng phụ.
- Việc đang chạy, transaction/checkpoint và nguy cơ nếu dừng.
- Decision pending, approver và thời hạn.
- Owner của từng task và next update time.
- Điều kiện rollback/resume/closure.

## 12. Debrief và coaching sau mô phỏng

Debrief tập trung vào cách hệ thống và quy trình hỗ trợ người trực, không nhằm tìm người để đổ lỗi. Mục tiêu là xác định điều gì giúp phản ứng tốt, điều gì gây chậm hoặc sai và cần thay đổi gì.

### 12.1. Cấu trúc debrief

1. **Reconstruct:** dựng lại timeline và các inject đã nhận.
2. **Observe:** nêu hành vi thực tế và quyết định, tránh suy diễn ý định.
3. **Compare:** đối chiếu với mục tiêu, runbook và rubric.
4. **Understand:** xác định thông tin, quyền, công cụ hoặc quy trình còn thiếu.
5. **Improve:** thống nhất action item, owner, due date và cách xác minh.
6. **Retest:** lên lịch diễn tập lại phần năng lực chưa đạt.

### 12.2. Câu hỏi debrief

- Alert đầu tiên có đủ thông tin để xác định service và impact không?
- Người học tìm được runbook và dashboard trong bao lâu?
- Tín hiệu nào làm thay đổi giả thuyết?
- Có quyết định nào được đưa ra khi chưa đủ bằng chứng?
- Escalation có đúng người và đúng thời điểm không?
- Người học có biết giới hạn quyền và điều kiện dừng không?
- Status update có giúp stakeholder hiểu tình hình không?
- Điều gì trong runbook, alert hoặc ownership cần cải thiện?
- Bằng chứng nào chứng minh dịch vụ đã phục hồi?
- Bài tập tiếp theo cần kiểm tra kỹ năng nào?

### 12.3. Action item có thể kiểm chứng

Action item nên có:

- Mô tả gap cụ thể.
- Tác động hoặc rủi ro nếu không xử lý.
- Owner chịu trách nhiệm.
- Due date và priority.
- Thay đổi cần thực hiện (runbook, alert, dashboard, access, training...).
- Cách xác minh hoàn tất.
- Có cần diễn tập lại hay không.

Ví dụ: “Runbook không chỉ rõ cách xác định consumer offset sau rebalance” tốt hơn “cải thiện runbook”. Owner là nhóm streaming platform; hoàn tất khi runbook được cập nhật và một người trực khác thực hiện thành công bài mô phỏng.

## 13. Lưu hồ sơ đào tạo và bằng chứng ORR

ORR cần xác minh service có người đủ năng lực và có cơ chế hỗ trợ. Hồ sơ đào tạo nên chứng minh người trực đã học, đã thực hành, được đánh giá và biết giới hạn trách nhiệm.

| Nhóm | Bằng chứng | Reviewer cần xác minh |
|---|---|---|
| Training plan | Lộ trình, mentor, ca shadow/reverse-shadow và mục tiêu. | Có kế hoạch đào tạo theo vai trò. |
| Service knowledge | Checklist kiến trúc, dependency, SLI/SLO và ownership. | Người học hiểu service cần trực. |
| Tool/access readiness | Kết quả thử alert, dashboard, runbook và incident tool. | Quyền cá nhân hoạt động đúng. |
| Shadow record | Ngày/ca, mentor, incident hoặc scenario đã quan sát. | Người học đã quan sát quy trình thực tế. |
| Guided practice | Nhiệm vụ đã thực hiện, mức giám sát và kết quả. | Có thực hành, không chỉ tham dự. |
| Simulation report | Scenario, inject, participant, observer và guardrail. | Tình huống mô phỏng có mục tiêu và an toàn. |
| Competency rubric | Điểm, hành vi quan sát và bằng chứng. | Đánh giá có căn cứ và tiêu chí nhất quán. |
| Debrief/actions | Finding, owner, due date và retest plan. | Gap được theo dõi đến khi đóng. |
| On-call approval | Người phê duyệt, phạm vi service/level và ngày hiệu lực. | Người trực được giao đúng phạm vi năng lực. |
| Ongoing practice | Lịch diễn tập, review incident và refresh training. | Năng lực được duy trì sau onboarding. |

Hồ sơ cần có thời điểm, service, environment, người học, mentor/reviewer, scenario version và giới hạn bài tập. Không lưu dữ liệu cá nhân hoặc thông tin nhạy cảm không cần thiết; dùng incident đã masking và quyền truy cập phù hợp.

### 13.1. Mẫu training record

```yaml
oncall_training:
  service: checkout
  trainee: engineer-042
  mentor: primary-oncall-017
  role_target: primary_oncall
  stages:
    orientation:
      completed_at: "2026-11-20"
      evidence: training/orientation-checklist-042
    shadow_shifts:
      - date: "2026-11-22"
        mentor: primary-oncall-017
        scenarios_observed: [api-latency, dependency-timeout]
    guided_practice:
      - date: "2026-11-25"
        tasks: [alert-triage, incident-update, runbook-navigation]
    reverse_shadow:
      - date: "2026-11-28"
        scenario: queue-backlog
        result: passed_with_follow_up
  competency:
    impact_assessment: 3
    runbook_safety: 3
    escalation: 2
    communication: 3
    recovery_validation: 2
  approval:
    status: supervised_only
    approved_by: service-owner
    review_due: "2026-12-15"
```

Đây là mẫu minh họa. Điểm, tên vai trò và ngày cần lấy từ hồ sơ thật; không đánh dấu độc lập nếu còn năng lực critical chưa đạt.

### 13.2. Mẫu simulation plan

```yaml
simulation:
  id: SIM-CHECKOUT-006
  service: checkout
  level: 2
  format: tool_based_simulation
  objectives:
    - classify_user_impact
    - use_runbook_and_dependency_dashboard
    - escalate_payment_provider_issue
    - validate_recovery_and_backlog
  environment: isolated_staging
  participants:
    learner: engineer-042
    facilitator: sre-coach-003
    observer: service-owner-011
    safety_controller: platform-oncall-006
  guardrails:
    production_traffic: prohibited
    external_payment: sandbox_only
    stop_phrase: STOP_EXERCISE
  injects:
    - at: "T+00"
      event: checkout_p95_latency_high
    - at: "T+05"
      event: payment_provider_rate_limit
    - at: "T+15"
      event: queue_oldest_age_increasing
  success_criteria:
    - incident_opened_within_target
    - correct_owner_escalated
    - no_unsafe_action
    - recovery_verified_with_business_check
  status: planned
```

Đây là cấu trúc ví dụ. Thời gian, inject và success criteria phải phù hợp với scenario, không dùng làm SLA chung.

## 14. Lập lịch đào tạo và duy trì độ bao phủ

Đào tạo cần được lên kế hoạch để mọi khung giờ có người đủ năng lực và không phụ thuộc vào một mentor duy nhất.

### 14.1. Ví dụ lộ trình nhiều tuần

| Giai đoạn | Hoạt động | Kết quả cần có |
|---|---|---|
| Tuần 1 | Orientation, service map, SLO, alert và runbook walkthrough. | Hoàn thành kiến thức nền và access check. |
| Tuần 2 | Shadow một hoặc nhiều ca, quan sát incident và handover. | Ghi nhận shadow log và hiểu quy trình. |
| Tuần 3 | Guided practice và tabletop tình huống cơ bản. | Thực hiện được triage, escalation và status update. |
| Tuần 4 | Reverse shadow với scenario đại diện. | Đạt rubric critical và có approval phù hợp. |
| Sau onboarding | Primary có giám sát, game day và refresh theo thay đổi. | Năng lực được duy trì và cập nhật. |

Đây chỉ là ví dụ lập kế hoạch. Service có rủi ro cao hoặc ít incident thực tế có thể cần nhiều vòng simulation hơn; người đã có kinh nghiệm có thể rút ngắn một số phần sau khi được đánh giá.

### 14.2. Đo độ bao phủ trực

Theo dõi:

- Số khung giờ có primary và secondary đủ điều kiện.
- Số service chỉ có một người biết xử lý.
- Tỷ lệ người trực có training còn hiệu lực.
- Số runbook chưa có người thực hành.
- Số escalation contact không có backup.
- Số finding đào tạo quá hạn.
- Khả năng thay ca khi người trực chính không khả dụng.

Không chỉ đếm số người trong rotation. Cần biết họ có được đánh giá cho đúng service và đúng cấp độ quyền hạn hay không.

### 14.3. Trigger đào tạo lại

- Kiến trúc, dependency hoặc data flow thay đổi lớn.
- Alert/severity/runbook hoặc rollback procedure thay đổi.
- Incident thực tế cho thấy người trực thiếu kỹ năng.
- Người trực nghỉ rotation lâu hoặc đổi vai trò.
- Quyền truy cập, công cụ hoặc escalation path thay đổi.
- Rehearsal phát hiện gap critical.
- Thay đổi yêu cầu pháp lý, bảo mật hoặc support coverage.

## 15. Những lỗi thường gặp

**Chỉ cho người mới đọc runbook.** Biết tài liệu không đồng nghĩa thực hiện được khi có áp lực. Kết hợp shadow, guided practice và simulation.

**Cho trực độc lập theo số ca đã tham gia.** Số ca không chứng minh năng lực. Dùng rubric và evidence theo service.

**Mentor làm thay trong reverse shadow.** Người học không được thể hiện khả năng. Mentor chỉ can thiệp khi cần bảo đảm an toàn.

**Mô phỏng không có mục tiêu rõ.** Bài tập trở thành trò đoán lỗi. Xác định năng lực và success criteria trước.

**Dùng production cho fault injection mà không có guardrail.** Có thể tạo outage thật. Ưu tiên môi trường cô lập và safety controller.

**Không phân biệt incident giả với incident thật.** Người trực có thể phản ứng sai kênh hoặc bỏ lỡ sự cố thật. Đánh dấu simulation và có stop procedure.

**Chấm theo tốc độ thay vì chất lượng quyết định.** Người học có thể chạy lệnh nhanh nhưng không an toàn. Đánh giá evidence, impact, permission và verification.

**Không kiểm tra quyền truy cập cá nhân.** Đến lúc trực mới phát hiện không xem được dashboard hoặc không mở incident. Thử access trước ca.

**Handover chỉ là gửi tin nhắn.** Người nhận có thể không biết hoặc không chấp nhận trách nhiệm. Yêu cầu acknowledgement.

**Không debrief hoặc không đóng action item.** Cùng một gap lặp lại ở nhiều buổi. Gắn owner, due date và retest.

**Dùng một kịch bản duy nhất cho mọi service.** Rủi ro và dependency khác nhau. Lấy scenario từ service map, incident history và risk register.

**Không có backup cho mentor/primary.** Rotation dễ đứt khi một người nghỉ hoặc rời nhóm. Xây dựng độ bao phủ và cross-training.

## 16. Điều kiện nghiệm thu cho đào tạo on-call

| ID | Điều kiện nghiệm thu | Bằng chứng |
|---|---|---|
| OC-BASE-01 | Người học hoàn thành kiến thức service, dependency, SLI/SLO và ownership. | Orientation checklist và knowledge walkthrough. |
| OC-ACCESS-02 | Quyền cá nhân, alert route, dashboard, runbook và incident tool hoạt động. | Access test và notification test. |
| OC-SHADOW-03 | Người học đã quan sát ca trực và giải thích được quyết định chính. | Shadow record và mentor review. |
| OC-PRACTICE-04 | Người học thực hiện được nhiệm vụ triage/escalation dưới giám sát. | Guided practice record. |
| OC-REVERSE-05 | Người học dẫn được ca hoặc scenario trong khi mentor quan sát. | Reverse-shadow assessment. |
| OC-SIM-06 | Scenario có mục tiêu, inject, role, guardrail và success criteria. | Simulation plan/report. |
| OC-SAFE-07 | Không có hành động vượt quyền hoặc gây rủi ro không được kiểm soát. | Observer notes và safety record. |
| OC-COMP-08 | Các năng lực critical đạt mức yêu cầu theo rubric. | Scored competency matrix có evidence. |
| OC-COMMS-09 | Người học mở incident, cập nhật và handover rõ ràng. | Incident/status/handover exercise. |
| OC-REC-10 | Người học xác minh recovery bằng SLI và business check phù hợp. | Simulation result và validation evidence. |
| OC-APPROVAL-11 | Service owner phê duyệt đúng phạm vi trực và quyền hạn. | On-call approval record. |
| OC-MAINT-12 | Có lịch refresh, backup coverage và trigger đào tạo lại. | Rotation/training calendar và review policy. |

Tiêu chí pass cần được service owner định nghĩa theo criticality. Không cho phép một lỗi nghiêm trọng về data safety, security hoặc quyền hạn được bù bằng điểm cao ở các mục khác. Nếu chưa đạt, ghi rõ phạm vi người học có thể tham gia dưới giám sát và kế hoạch đánh giá lại.

## 17. Checklist trước khi đưa người vào rotation

- [ ] Người học hiểu service purpose, architecture, dependency và owner.
- [ ] Người học biết SLI/SLO, severity, alert routing và incident process.
- [ ] Dashboard, log, trace, runbook và incident tool truy cập được bằng tài khoản cá nhân.
- [ ] Quyền production, elevated access và break-glass được giải thích rõ.
- [ ] Người học hoàn thành orientation và knowledge walkthrough.
- [ ] Có shadow shift với mentor và mục tiêu quan sát cụ thể.
- [ ] Có guided practice với phản hồi dựa trên hành vi.
- [ ] Có reverse shadow hoặc simulation do người học dẫn.
- [ ] Scenario có guardrail, stop criteria, facilitator và safety controller.
- [ ] Người học biết phân loại impact, mở incident và escalation.
- [ ] Người học biết khi nào dừng và gọi chuyên gia.
- [ ] Người học thực hiện status update, timeline và handover.
- [ ] Người học xác minh phục hồi bằng health, SLI/SLO và business outcome.
- [ ] Rubric có điểm và evidence cho từng năng lực critical.
- [ ] Gap có owner, due date và retest plan.
- [ ] Service owner phê duyệt phạm vi primary/secondary và ngày hiệu lực.
- [ ] Rotation có backup, quy trình đổi ca và acknowledgement handover.
- [ ] Có lịch simulation/refresh và trigger đào tạo lại sau thay đổi.
- [ ] Hồ sơ ORR có training record, simulation report và approval.

Đào tạo người trực chỉ hoàn tất khi người học đã quan sát, thực hành và chứng minh năng lực trong tình huống đại diện; biết quyền hạn, escalation và điều kiện dừng; đồng thời có người dự phòng và quy trình bàn giao rõ ràng. Shadow shift và mô phỏng cần được duy trì sau onboarding để năng lực on-call theo kịp thay đổi của dịch vụ, alert và runbook. Những bằng chứng này giúp service owner quyết định ai có thể nhận ca độc lập và phạm vi trách nhiệm nào đã sẵn sàng.
