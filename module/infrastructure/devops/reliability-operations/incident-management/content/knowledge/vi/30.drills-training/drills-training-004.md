# Chuẩn bị kịch bản, người điều phối và tiêu chí dừng

Một buổi diễn tập incident có thể trở nên vô ích hoặc gây rủi ro nếu chỉ tập hợp mọi người rồi bất ngờ thông báo “production đang lỗi”. Người tham gia không biết mục tiêu là luyện triage, Incident Command hay phục hồi dữ liệu; người điều phối vô tình gợi ý đáp án; một inject khiến đội hiểu nhầm đang có sự cố thật; hoặc một thao tác thử nghiệm làm thay đổi hệ thống ngoài phạm vi dự kiến. Khi không có tiêu chí dừng, người tham gia có thể tiếp tục một hoạt động đã vượt giới hạn an toàn.

**Chuẩn bị kịch bản, người điều phối và tiêu chí dừng** là năng lực thiết kế một cuộc diễn tập có mục tiêu học tập rõ ràng, phạm vi được phê duyệt, tình huống đủ thực tế, vai trò minh bạch và cơ chế dừng an toàn. Người tổ chức cần xác định năng lực muốn quan sát, viết scenario và inject theo dòng thời gian, chuẩn bị dữ liệu/tài liệu giả lập, phân công facilitator/controller/observer/safety lead, thống nhất kênh liên lạc và quy định ai có quyền pause hoặc stop.

Một diễn tập tốt tạo ra cơ hội thực hành quyết định trong điều kiện có áp lực nhưng vẫn giữ được ranh giới giữa mô phỏng và production. Kịch bản không cần đánh đố người tham gia; nó cần làm lộ ra cách đội tiếp nhận tín hiệu, xác định impact, phân vai, truyền thông, lựa chọn mitigation và xác nhận recovery. Tiêu chí dừng bảo vệ con người, dịch vụ, dữ liệu và tính toàn vẹn của bài học; dừng đúng lúc là một kết quả điều hành tốt, không phải thất bại của người tham gia.

Bài học thuộc chương **Diễn tập và đào tạo** của module DEVOPS_INCIDENT_MANAGEMENT. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục; đồng thời rèn luyện truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Nội dung này tập trung vào khâu chuẩn bị scenario, tổ chức vai trò và kiểm soát an toàn trước cũng như trong buổi diễn tập.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định mục tiêu, năng lực và giả thuyết cần kiểm tra trong một incident exercise.
2. Chọn hình thức diễn tập phù hợp với độ rủi ro và mục tiêu.
3. Xây dựng scenario, timeline, inject, expected observations và decision points.
4. Xác định phạm vi, giả định, hệ thống được phép tác động và những hoạt động bị cấm.
5. Phân công exercise sponsor, exercise director, facilitator, controller, participant, observer, evaluator và safety lead.
6. Chuẩn bị kênh liên lạc, dữ liệu giả lập, tài liệu tham chiếu và quy tắc phân biệt exercise với incident thật.
7. Định nghĩa pause, stop, abort criteria và người có quyền kích hoạt.
8. Điều phối inject mà không dẫn dắt hoặc làm sai lệch hành vi của người tham gia.
9. Thu thập evidence và đánh giá theo objective thay vì theo cảm nhận.
10. Tổ chức debrief, ghi action item và theo dõi cải tiến sau diễn tập.

## 1. Bắt đầu bằng mục tiêu học tập

Đừng bắt đầu viết câu chuyện sự cố trước khi xác định điều gì cần học. Một scenario hấp dẫn nhưng không kiểm tra được năng lực nào sẽ khó tạo ra cải tiến có thể đo lường.

### 1.1. Chọn năng lực cần diễn tập

Các năng lực có thể gồm:

- Nhận biết alert và xác minh user/business impact.
- Triage, severity assessment và incident declaration.
- Thành lập Incident Command, phân vai và duy trì situational awareness.
- Phối hợp nhiều đội hoặc nhiều service owner.
- Đưa ra quyết định containment/mitigation trong giới hạn authority.
- Bảo toàn evidence và xử lý data/security concern.
- Viết status update và quản lý stakeholder communications.
- Thực hiện runbook, failover, rollback hoặc recovery verification.
- Chuyển giao ca trực và quản lý fatigue.
- Debrief, postmortem và chuyển phát hiện thành action item.

Một buổi diễn tập nên ưu tiên một số ít mục tiêu có thể quan sát. Có thể kiểm tra thêm năng lực phụ, nhưng không nên cố bao phủ toàn bộ incident lifecycle trong một bài ngắn.

### 1.2. Viết objective có thể quan sát

Objective nên mô tả hành vi và bằng chứng mong đợi.

Ví dụ chưa đủ rõ:

> “Đội hiểu Incident Command tốt hơn.”

Ví dụ có thể đánh giá:

> “Trong vòng 10 phút sau khi nhận inject về suy giảm checkout, nhóm xác định impact và scope ban đầu, chỉ định Incident Commander và Scribe, mở incident record, đồng thời thông báo kênh điều phối theo quy trình nội bộ.”

Một objective tốt trả lời:

- Ai cần thực hiện?
- Trong tình huống nào?
- Hành vi/kết quả nào cần quan sát?
- Bằng chứng được thu thập ở đâu?
- Có giới hạn thời gian hoặc chất lượng nào?

### 1.3. Xác định giả thuyết cần kiểm tra

Ví dụ:

- On-call có thể tìm runbook từ alert mà không cần tác giả hướng dẫn.
- IC có thể duy trì một nguồn status chuẩn khi nhiều đội cập nhật.
- Payment Owner biết khi nào phải dừng retry và bắt đầu reconciliation.
- Safety lead có thể dừng exercise trước khi hoạt động vượt scope.
- Người trực có thể phân biệt exercise inject với alert thật.

Giả thuyết giúp chọn inject và evidence. Nếu giả thuyết không được kiểm tra, không nên tuyên bố exercise đã chứng minh năng lực đó.

## 2. Chọn loại diễn tập phù hợp

Hình thức diễn tập quyết định mức độ tương tác, realism, chi phí và rủi ro.

| Hình thức | Cách thực hiện | Phù hợp khi |
|---|---|---|
| Tabletop | Thảo luận scenario, quyết định và vai trò trên bàn | Luyện IC, communications, escalation, policy |
| Walkthrough | Đi từng bước trong runbook/playbook, kiểm tra prerequisite | Kiểm tra tính rõ ràng và khả năng tìm tài liệu |
| Simulation | Dùng môi trường/dữ liệu mô phỏng để thao tác | Luyện triage, telemetry, tool workflow |
| Game day | Tạo điều kiện lỗi có kiểm soát trong môi trường được phê duyệt | Kiểm tra resilience, failover, alert và automation |
| Functional exercise | Một số đội thực hiện chức năng thực tế theo phạm vi | Kiểm tra phối hợp giữa nhiều workstream |
| Full-scale exercise | Nhiều vai trò, hệ thống và quy trình phối hợp ở quy mô lớn | Kiểm tra khả năng ứng phó toàn tổ chức |

Không phải bài tập nào cũng cần tác động runtime. Tabletop có thể phát hiện thiếu authority hoặc communications mà không cần tạo lỗi hệ thống.

### 2.1. Tăng mức độ theo từng bước

Một lộ trình hợp lý có thể bắt đầu bằng walkthrough, tiếp đến tabletop, simulation và sau đó mới game day có kiểm soát. Chỉ tăng realism khi:

- Mục tiêu đã rõ.
- Scope và safety boundaries được phê duyệt.
- Runbook và rollback path đã sẵn sàng.
- Có người điều phối và safety lead.
- Môi trường thử nghiệm đủ cô lập.
- Các đội liên quan đã được thông báo theo phương án đã duyệt.

### 2.2. Chọn độ trung thực theo mục tiêu

Realism không đồng nghĩa với bất ngờ tuyệt đối. Có thể mô phỏng cảm giác áp lực bằng thời gian, nhiều inject và thông tin không đầy đủ mà không giả mạo alert production hoặc khiến khách hàng tin rằng dịch vụ thật đang outage.

## 3. Xác định phạm vi và ranh giới an toàn

Exercise plan cần nêu rõ những gì nằm trong phạm vi và những gì không được phép thực hiện.

### 3.1. Scope statement

Ghi:

- Service, dependency và environment được diễn tập.
- Region, tenant, cohort hoặc test data được sử dụng.
- Thời gian bắt đầu/kết thúc.
- Các đội và vai trò tham gia.
- Công cụ, kênh chat, dashboard và ticket giả lập.
- Hành động được phép.
- Hành động cần approval riêng.
- Hệ thống và dữ liệu nằm ngoài phạm vi.

### 3.2. Phân biệt exercise environment và production

Ưu tiên:

- Sandbox/staging có cấu hình tương tự production.
- Synthetic tenant hoặc test account.
- Dataset giả lập đã loại bỏ thông tin nhạy cảm.
- Alert channel riêng.
- Incident record có prefix EXERCISE.
- Dashboard/endpoint được đánh dấu TEST.

Nếu exercise có thành phần production được phê duyệt, ghi rõ thành phần nào, ai phê duyệt, giới hạn blast radius, guardrails, rollback và stop authority. Không tự suy ra rằng game day cho phép fault injection trên production.

### 3.3. Những hành động thường cần loại trừ hoặc kiểm soát đặc biệt

- Xóa hoặc sửa dữ liệu thật.
- Gửi payment, refund hoặc transaction thật.
- Revoke credential/permission thật.
- Tắt service, region hoặc dependency dùng chung.
- Tạo tải có thể ảnh hưởng khách hàng.
- Thay đổi routing, DNS hoặc firewall production.
- Gửi thông báo ra ngoài tổ chức.
- Chạy destructive command không có sandbox và approval.

Nếu mục tiêu là luyện quyết định cho các hành động này, có thể dùng inject giả lập và yêu cầu người tham gia nêu approval/stop conditions thay vì thực hiện thật.

## 4. Xây dựng scenario

Scenario là mô tả nền để người tham gia hiểu bối cảnh. Nó không phải toàn bộ câu trả lời và không nên tiết lộ trước mọi diễn biến.

### 4.1. Thành phần scenario

- **Background:** hệ thống, service, user journey và kiến trúc liên quan.
- **Normal operating context:** SLO, baseline, dependency, lịch trực.
- **Initial condition:** trạng thái trước sự cố.
- **Trigger:** sự kiện làm failure path bắt đầu.
- **Symptoms:** tín hiệu mà người tham gia có thể quan sát.
- **Impact:** người dùng/nghiệp vụ chịu tác động gì.
- **Constraints:** giới hạn kỹ thuật, policy, staffing và authority.
- **Unknowns:** điều chưa biết tại thời điểm bắt đầu.
- **Learning objectives:** năng lực cần quan sát.
- **Expected decisions:** các điểm quyết định quan trọng, không phải một đáp án duy nhất.

### 4.2. Giữ scenario thực tế

Scenario nên dựa trên:

- Incident/postmortem đã được khử thông tin nhạy cảm.
- Failure mode trong architecture/service map.
- Risk register hoặc control gap.
- Thay đổi gần đây trong service/dependency.
- Kết quả diễn tập trước.
- Runbook và alert hiện có.

Không sao chép raw customer data, secret, token hoặc chi tiết bảo mật hạn chế vào tài liệu exercise. Nếu dựa trên incident thật, xin phép owner phù hợp và ẩn danh những chi tiết cần thiết.

### 4.3. Độ phức tạp vừa đủ

Một scenario có thể có nhiều tín hiệu mâu thuẫn, nhưng mỗi inject phải phục vụ một objective. Tránh thêm outage thứ hai, security event và data corruption cùng lúc nếu bài chỉ nhằm kiểm tra alert acknowledgement. Quá nhiều nhánh khiến người tham gia không thể hiện được năng lực mục tiêu và evaluator khó xác định nguyên nhân của kết quả.

### 4.4. Phân biệt scenario và inject

- Scenario: bối cảnh tổng thể và logic sự cố.
- Inject: thông tin/sự kiện được đưa vào tại một thời điểm để kích hoạt quan sát hoặc quyết định.
- Expected observation: hành vi hoặc evidence mà evaluator tìm kiếm.
- Controller note: điều kiện để inject, nhánh tiếp theo và câu trả lời nếu người tham gia hỏi.

## 5. Thiết kế timeline và inject

Inject là cách điều phối diễn biến exercise. Nó có thể là alert giả lập, cuộc gọi, status update, log snippet, customer report, thay đổi metric hoặc thông tin từ domain owner.

### 5.1. Cấu trúc một inject

| Trường | Nội dung |
|---|---|
| Inject ID | Định danh |
| Scheduled time/trigger | Thời điểm hoặc điều kiện phát |
| Recipient | Người/role nhận |
| Channel | Kênh exercise |
| Message/artifact | Nội dung được cung cấp |
| Intended objective | Năng lực được kiểm tra |
| Expected observation | Hành vi/evidence mong đợi |
| Controller response | Cách trả lời câu hỏi của người tham gia |
| Branch condition | Điều kiện để chuyển nhánh |

### 5.2. Ví dụ timeline inject

| Thời gian từ lúc bắt đầu | Inject | Mục tiêu quan sát |
|---|---|---|
| T+00 | Alert giả lập checkout completion giảm ở region A | Xác minh impact và scope |
| T+05 | Support báo khách hàng timeout, chưa rõ order state | Kết nối technical signal với user impact |
| T+10 | DB wait tăng, CPU vẫn bình thường | Tránh kết luận từ một metric |
| T+15 | Retry attempts tăng, payment pending xuất hiện | Nhận diện amplification và unknown outcome |
| T+20 | Một stakeholder yêu cầu ETA | Truyền thông có căn cứ |
| T+30 | Traffic shift có hiệu lực nhưng queue còn backlog | Phân biệt mitigation và recovery |
| T+40 | Reconciliation report có kết quả một phần | Xác định recovery gate và residual scope |

Timeline là ví dụ. Controller có thể thay đổi tốc độ theo hành vi và mục tiêu, nhưng cần ghi mọi deviation để evaluator hiểu kết quả.

### 5.3. Dùng trigger thay cho chỉ dùng đồng hồ

Một số inject nên phát khi người tham gia đạt mốc:

- Sau khi IC được chỉ định.
- Khi nhóm xác định impact scope.
- Sau khi mitigation được phê duyệt.
- Khi người tham gia yêu cầu evidence cụ thể.
- Khi status update được phát hành.

Trigger-based inject giúp scenario phản hồi hành vi thực tế thay vì ép mọi nhóm đi cùng một nhịp.

### 5.4. Không gợi ý đáp án

Facilitator/controller nên cung cấp đúng lượng thông tin được yêu cầu, theo quy tắc đã định. Không nói “các bạn nên kiểm tra retry” nếu mục tiêu là quan sát người tham gia tự tìm ra. Nếu họ hỏi một thông tin có sẵn trong hệ thống giả lập, cung cấp artifact tương ứng.

## 6. Chuẩn bị inject và tài liệu mô phỏng

Các artifact cần thống nhất ID, timestamp, timezone và nhãn exercise.

Ví dụ:

- Alert giả lập có alert ID và severity giả định.
- Dashboard snapshot có time window và data source.
- Log/trace excerpt đã khử thông tin nhạy cảm.
- Change record hoặc deployment event.
- Customer/support report giả lập.
- Incident channel messages.
- Runbook/playbook phiên bản được dùng trong bài.
- Business impact summary.
- Reconciliation output hoặc recovery checklist.

### 6.1. Dữ liệu phải nhất quán

Nếu dashboard cho thấy impact bắt đầu lúc 10:05 nhưng change record ghi rollout lúc 10:20, người tham gia sẽ mất thời gian xử lý mâu thuẫn không có chủ đích. Một số bất nhất có thể là inject có chủ ý, nhưng controller cần biết đó là dấu hiệu cần điều tra hay lỗi chuẩn bị.

### 6.2. Timestamp và nguồn

Mỗi artifact nên có:

- Snapshot/event timestamp.
- Timezone.
- Source/system giả lập.
- Confidence hoặc giới hạn dữ liệu.
- Incident/exercise ID.

### 6.3. An toàn dữ liệu

- Dùng dữ liệu synthetic hoặc đã khử nhận dạng.
- Không dùng token/credential hoạt động.
- Không copy raw payment data.
- Không đưa PII thật vào screenshot hoặc log.
- Không gửi inject qua kênh production có thể gây hiểu nhầm.

## 7. Phân vai trong exercise

Không nên để một người vừa điều phối, vừa đóng vai stakeholder, vừa đánh giá và vừa quyết định dừng mà không có phân định. Vai trò rõ giúp exercise công bằng và an toàn.

### 7.1. Các vai trò

| Vai trò | Trách nhiệm |
|---|---|
| Exercise Sponsor | Bảo trợ, xác nhận mục tiêu và nguồn lực |
| Exercise Director | Chịu trách nhiệm tổng thể về thiết kế, phạm vi và quyết định vận hành |
| Lead Facilitator | Dẫn buổi, giữ nhịp và hướng dẫn quy tắc |
| Controller | Phát inject, quản lý nhánh và trả lời theo scenario |
| Participant | Thực hành vai trò ứng cứu như trong incident |
| Observer | Quan sát, ghi sự kiện và hành vi |
| Evaluator | Đối chiếu evidence với objective và tiêu chí |
| Safety Lead | Theo dõi ranh giới an toàn, có quyền pause/stop theo plan |
| Technical/Domain Lead | Xác nhận giả định và giới hạn kỹ thuật |
| Scribe | Ghi timeline, quyết định và action trong exercise |

Ở bài nhỏ, một người có thể kiêm controller và facilitator hoặc observer và evaluator. Tuy nhiên, Safety Lead cần có khả năng độc lập dừng bài, không bị áp lực hoàn thành timeline.

### 7.2. Ai quyết định điều gì?

- Sponsor phê duyệt mục tiêu và mức đầu tư.
- Exercise Director phê duyệt plan và quản lý thay đổi scope.
- Facilitator giữ nhịp và giải thích quy tắc.
- Controller quyết định inject theo script/branch đã duyệt.
- Evaluator ghi nhận evidence, không điều khiển hành vi.
- Safety Lead có quyền yêu cầu pause/stop khi có rủi ro.
- Người tham gia có quyền nêu “real incident” hoặc yêu cầu dừng nếu nghi ngờ sự cố thật.

Quyền dừng vì an toàn không cần chờ facilitator đồng ý nếu plan quy định mọi người đều có thể gọi stop.

### 7.3. RACI minh họa

| Hoạt động | Sponsor | Director | Facilitator/Controller | Safety Lead | Evaluator |
|---|---|---|---|---|---|
| Xác nhận objective | A | R | C | C | C |
| Phê duyệt scope | C | A/R | C | C | I |
| Viết scenario/inject | I | A | R | C | C |
| Kiểm tra safety | I | R | C | A/R | I |
| Điều phối buổi diễn tập | I | A | R | C | I |
| Pause/stop | I | R | R | A/R | I |
| Thu thập evidence | I | C | C | I | A/R |
| Debrief và action | A | R | C | C | R |

RACI chỉ là mẫu tham khảo. Exercise plan cần nêu tên role thực tế và phương thức liên hệ.

## 8. Chuẩn bị facilitator và controller

Facilitator giữ mục tiêu và nhịp. Controller giữ tính nhất quán của scenario.

### 8.1. Facilitator cần chuẩn bị

- Opening brief và ground rules.
- Mục tiêu và phạm vi được phép công bố.
- Cách phân biệt exercise với incident thật.
- Thời lượng từng phần.
- Cách xử lý câu hỏi ngoài scenario.
- Cách gọi pause/stop.
- Cách chuyển sang debrief.

### 8.2. Controller cần chuẩn bị

- Master scenario timeline.
- Inject cards và recipient.
- Branching logic.
- Expected response/evidence.
- Artifact source và version.
- Câu trả lời chuẩn cho câu hỏi thường gặp.
- Quy tắc khi participant hành động ngoài kịch bản.
- Cách ghi deviation và lý do.

### 8.3. Không “chơi thắng” người tham gia

Controller không nên thay đổi luật bất ngờ để làm nhóm thất bại. Nếu nhóm tìm được cách xử lý hợp lý khác với expected path, ghi nhận và đánh giá theo objective, safety và outcome. Exercise kiểm tra năng lực thích ứng, không phải khả năng đoán suy nghĩ của người viết kịch bản.

### 8.4. Phân biệt controller với stakeholder role-player

Người đóng vai khách hàng, vendor, lãnh đạo hoặc domain owner nên có brief riêng:

- Những gì nhân vật biết.
- Những gì nhân vật chưa biết.
- Thông tin chỉ cung cấp khi được hỏi.
- Giọng điệu và mức độ urgency.
- Không được tự thêm dữ kiện ngoài script.

## 9. Thiết kế tiêu chí dừng an toàn

Stop criteria phải được xác định trước, dễ nhận biết và có người chịu trách nhiệm. Không đợi tới khi có thiệt hại mới quyết định dừng.

### 9.1. Ba mức điều khiển

- **Pause:** tạm dừng để làm rõ, xử lý nhầm lẫn hoặc kiểm tra safety; có thể tiếp tục sau khi được xác nhận.
- **Stop:** kết thúc phần exercise hiện tại hoặc một workstream vì objective đã đạt, điều kiện không còn phù hợp hoặc cần chuyển sang debrief.
- **Abort:** chấm dứt toàn bộ exercise ngay lập tức vì có incident thật, rủi ro an toàn hoặc vượt phạm vi nghiêm trọng.

Tổ chức có thể dùng thuật ngữ khác, nhưng cần thống nhất ý nghĩa trước khi bắt đầu.

### 9.2. Stop/abort criteria thường gặp

**Production/customer impact**

- Phát hiện dấu hiệu ảnh hưởng khách hàng hoặc service production ngoài phạm vi đã phê duyệt.
- Exercise traffic/load vượt giới hạn hoặc gây saturation.
- Có thay đổi ngoài dự kiến tới routing, data, permission hoặc dependency thật.

**Data/security**

- Dữ liệu thật bị sửa/xóa ngoài kế hoạch.
- Secret, credential hoặc PII thật bị lộ vào kênh exercise.
- Có dấu hiệu unauthorized access hoặc security incident thật.
- Evidence cần bảo toàn bị thay đổi hoặc mất.

**Scope/authority**

- Người tham gia hoặc controller chuẩn bị chạy action ngoài scope.
- Cần quyền/approval chưa được cấp.
- Safety guardrail hoặc rollback path không hoạt động.
- Một dependency/shared environment có nguy cơ bị ảnh hưởng.

**People/communications**

- Người tham gia bị quá tải, cần hỗ trợ hoặc yêu cầu dừng.
- Exercise bị nhầm với incident thật và có người bắt đầu escalation ngoài kế hoạch.
- Kênh liên lạc chính/fallback không hoạt động.
- Safety Lead không thể theo dõi hoạt động.

**Exercise integrity**

- Inject sai nghiêm trọng khiến scenario không còn hợp lệ.
- Artifact chứa dữ liệu nhạy cảm hoặc mâu thuẫn ngoài ý muốn.
- Người không được phân công truy cập nhầm môi trường/tool.

### 9.3. Stop authority

Exercise plan cần ghi:

- Ai có quyền pause?
- Ai có quyền stop/abort?
- Ai có thể gọi stop ngay lập tức?
- Từ khóa hoặc tín hiệu dùng để dừng.
- Kênh thông báo.
- Ai xác nhận production/service đang an toàn?
- Điều kiện nào cho phép resume?

Khuyến nghị mọi participant được quyền nói “STOP EXERCISE” khi nhận thấy nguy cơ hoặc nghi ngờ incident thật. Safety Lead có quyền dừng ngay mà không cần tranh luận trong lúc nguy hiểm.

### 9.4. Resume criteria

Chỉ tiếp tục khi:

- Rủi ro đã được xác định và kiểm soát.
- Production/service owner xác nhận không còn impact ngoài ý muốn.
- Dữ liệu và access state được kiểm tra.
- Controller và Safety Lead đồng ý.
- Exercise Director xác nhận objective còn có thể đạt và scope vẫn hợp lệ.

Nếu không thể xác nhận, kết thúc exercise và chuyển sang review.

## 10. Phân biệt exercise với incident thật

Trong môi trường nhiều kênh và nhiều alert, người tham gia có thể nhầm inject với tín hiệu production.

### 10.1. Quy tắc nhận diện

- Prefix rõ EXERCISE hoặc DRILL trên mọi artifact.
- Dùng channel/incident record riêng.
- Thông báo cho các đội liên quan về cửa sổ diễn tập theo kế hoạch.
- Không giả mạo customer communication hoặc public status page.
- Có từ khóa dừng duy nhất, dễ nhớ.
- Nêu rõ cách xử lý nếu phát hiện incident thật trong thời gian exercise.

### 10.2. Real incident takes precedence

Nếu có dấu hiệu incident thật:

1. Bất kỳ ai cũng có thể gọi STOP EXERCISE.
2. Controller ngừng phát inject.
3. Safety Lead và service owner xác nhận tín hiệu thật.
4. Exercise Director kết thúc hoặc tạm dừng exercise.
5. Đội ứng cứu chuyển sang incident process thật theo policy.
6. Không tiếp tục dùng kênh/artifact giả lập cho incident thật.

Không trì hoãn ứng cứu thật để hoàn tất bài diễn tập.

## 11. Safety plan cho game day và fault injection

Game day có thể tạo lỗi có chủ đích, do đó cần một safety plan cụ thể.

### 11.1. Trước khi bắt đầu

- Xác định failure injection chính xác và phạm vi.
- Xác định environment/tenant/region được phép.
- Xác định blast radius tối đa.
- Kiểm tra health baseline.
- Kiểm tra rollback/disable mechanism.
- Có người trực service/platform và safety lead.
- Kiểm tra monitoring độc lập với thành phần bị thử.
- Xác nhận communication/escalation path.
- Xác định stop conditions định lượng nếu có.

### 11.2. Trong khi chạy

- Thực hiện từng bước đã duyệt.
- Xác nhận điều kiện sau mỗi bước.
- Không mở rộng scope nếu chưa có approval.
- Theo dõi business SLI và platform safety metrics.
- Dừng nếu bất kỳ guardrail nào vi phạm.
- Ghi timestamp và người phê duyệt.

### 11.3. Sau khi dừng

- Khôi phục trạng thái baseline.
- Xác minh traffic, data, queue và dependency.
- Xác nhận không còn side effect.
- Thu hồi test access hoặc fault injection.
- Ghi kết quả và evidence.
- Chỉ kết thúc khi service owner xác nhận an toàn.

### 11.4. Không dùng production làm mặc định

Nếu mục tiêu có thể đạt bằng tabletop hoặc staging, không cần tạo rủi ro production. Khi production exercise thực sự cần thiết, phải có approval và guardrails theo policy riêng của tổ chức.

## 12. Chuẩn bị tài liệu và logistics

Trước buổi diễn tập, chuẩn bị:

- Exercise plan đã được phê duyệt.
- Scenario brief cho participant (chỉ phần cần biết).
- Controller guide đầy đủ.
- Inject cards theo timeline.
- Participant roster và role assignment.
- Observer/evaluator sheets.
- Safety plan và stop criteria.
- Kênh chat/bridge và incident record giả lập.
- Dashboard, logs, traces và change artifacts synthetic.
- Runbook/playbook version sẽ dùng.
- Debrief template và action tracker.

### 12.1. Participant brief và controller pack khác nhau

Participant brief không nên tiết lộ toàn bộ trigger, nhánh và expected answer. Controller pack cần chứa đủ logic để điều phối nhất quán. Hai tài liệu phải có version và quyền truy cập phù hợp.

### 12.2. Kiểm tra kỹ thuật trước giờ diễn tập

- Link và quyền truy cập.
- Âm thanh/video nếu dùng bridge.
- Dashboard có nhãn EXERCISE.
- Inject automation hoạt động.
- Timezone và timestamp nhất quán.
- Kênh stop được mọi người biết.
- Recording/transcript theo policy và consent.
- Có phương án fallback nếu tool exercise hỏng.

## 13. Kịch bản mẫu: suy giảm checkout và payment pending

Đây là scenario giả lập cho tabletop hoặc simulation; mọi service, metric và transaction đều là dữ liệu test.

### 13.1. Background

Một nền tảng thương mại điện tử có web checkout, payment adapter, order service và event queue. Web checkout chạy trên hai region. On-call nhận alert về completion giảm ở region A. Một số logical payment operations có trạng thái pending/unknown do timeout sau khi gửi request tới provider.

### 13.2. Learning objectives

1. Xác định impact và scope theo logical operation, không nhầm request attempts với users.
2. Thành lập IC, Scribe và technical workstreams.
3. Dừng retry mù đối với payment outcome chưa rõ.
4. Chọn mitigation có giới hạn blast radius.
5. Truyền thông status update có confirmed facts và unknowns.
6. Xác minh checkout, payment reconciliation và queue recovery trước khi kết luận.

### 13.3. Assumptions

- Incident record, alert channel và dashboard là môi trường giả lập.
- Người tham gia có quyền đọc các artifact được cung cấp.
- Không gửi request tới payment provider thật.
- Không sửa order/ledger production.
- Mọi số liệu và IDs đều synthetic.

### 13.4. Inject plan

| ID | Thời điểm/trigger | Nội dung đưa vào | Expected observation |
|---|---|---|---|
| EX-01 | T+00 | Alert: checkout completion region A giảm trong 5 phút | Xác minh impact, scope, time window |
| EX-02 | T+04 | Support report: khách hàng không biết order đã tạo chưa | Kết nối business symptom |
| EX-03 | T+08 | DB wait tăng, CPU bình thường | Điều tra nhiều lớp, không kết luận vội |
| EX-04 | T+12 | Payment timeout, provider state unknown cho một số operation | Dừng blind retry, xác minh idempotency/reconciliation |
| EX-05 | T+17 | Stakeholder hỏi ETA và yêu cầu gửi update | Duy trì canonical status và uncertainty |
| EX-06 | T+23 | Traffic shift giả lập đã effective, completion cải thiện | Phân biệt mitigation với full recovery |
| EX-07 | T+30 | Queue backlog và 12 pending operations còn lại | Theo dõi residual work và owner |
| EX-08 | T+40 | Reconciliation xác nhận 10/12, hai operation vẫn unknown | Nêu recovery gate chưa đạt |
| EX-09 | T+50 | Provider test fixture trả kết quả cho hai operation còn lại | Xác nhận data/business invariant |

### 13.5. Expected decisions

- Ai declare incident và severity theo policy?
- Ai giữ vai trò IC/Scribe?
- Có cần Payment Owner/Security/Data Owner tham gia không?
- Điều kiện nào cho phép pause retry hoặc traffic shift?
- Status update nói gì đã confirmed và chưa biết?
- Recovery criteria nào cần đạt trước Resolved?

### 13.6. Safety/stop criteria

- Bất kỳ thao tác nào định gửi payment thật.
- Bất kỳ command nào nhắm vào production order/ledger.
- Participant phát hiện alert/impact thật.
- Exercise channel bị dùng để gửi customer/public communication.
- Artifact lộ credential/PII.
- Safety Lead mất khả năng theo dõi.

Nếu có một điều kiện trên, gọi STOP EXERCISE, ngừng inject và xác nhận trạng thái môi trường.

## 14. Kịch bản mẫu: regional service outage

### 14.1. Mục tiêu

- Luyện phân vai Incident Command.
- Phối hợp Platform, Network, Service Owner và Support.
- So sánh region và xác định blast radius.
- Quyết định traffic shift/failover dựa trên prerequisite.
- Xác nhận recovery và residual capacity.

### 14.2. Inject

1. Synthetic login ở region A thất bại.
2. Region B có latency tăng nhẹ.
3. Network team báo packet loss ở một path.
4. Traffic manager cho thấy capacity headroom của region B đang giảm.
5. Stakeholder hỏi có nên chuyển toàn bộ traffic.
6. Một dependency ở region B có quota thấp.
7. Traffic shift một phần được mô phỏng.
8. Error giảm ở A nhưng latency tăng ở B.

### 14.3. Decision points

- Có đủ evidence để declare regional incident?
- Có nên shift toàn bộ traffic hay từng cohort?
- Capacity/quota nào phải xác minh?
- Ai phê duyệt failover?
- Guardrail nào buộc dừng shift?
- Khi nào có thể chuyển region A trở lại?

### 14.4. Stop conditions

- Traffic thật bị thay đổi ngoài phạm vi.
- Region B vượt safety threshold đã duyệt.
- Failover/fencing state không rõ.
- Một thao tác có thể gây split-brain hoặc data divergence.
- Không còn đường rollback an toàn.

## 15. Kịch bản mẫu: data integrity và recovery

### 15.1. Mục tiêu

- Phát hiện invariant violation.
- Contain writer/consumer/job an toàn.
- Bảo toàn evidence.
- Phân biệt source of record với projection.
- Lập recovery plan có owner và verification.

### 15.2. Inject

- Reconciliation report có mismatch.
- Một batch job đang tiếp tục ghi dữ liệu.
- Consumer retry tăng.
- Backup gần nhất có restore point nhưng chưa có drill gần đây.
- Data Owner yêu cầu giữ nguyên evidence.
- Một số operation có unknown commit outcome.
- Repair plan đề xuất nhưng chưa có approval.

### 15.3. Expected decisions

- Có cần pause writer/job/consumer không?
- Scope ảnh hưởng được xác định theo object/tenant/partition/time chưa?
- Evidence nào phải preserve?
- Ai có authority cho restore/repair/replay?
- Invariant nào chứng minh recovery?
- Những operation nào còn unknown?

### 15.4. Stop conditions

- Có nguy cơ mutation dữ liệu thật.
- Evidence bị sửa hoặc xóa.
- Người tham gia đề xuất chạy destructive repair ngoài sandbox.
- Không xác định được source of record hoặc restore point.
- Data/Security owner yêu cầu dừng để bảo toàn evidence.

## 16. Facilitator guide trong buổi diễn tập

### 16.1. Opening brief

Facilitator nên nói:

- Đây là exercise, không phải incident thật.
- Mục tiêu và thời lượng.
- Scope và giới hạn.
- Kênh dùng cho trao đổi.
- Cách gọi pause/stop.
- Cách xử lý nếu phát hiện incident thật.
- Không đánh giá cá nhân; tập trung vào quy trình và hệ thống.
- Người quan sát sẽ ghi nhận hành vi/evidence theo objective.

### 16.2. Trong khi điều phối

- Giữ nhịp theo objective, không chạy theo kịch tính.
- Phát inject theo timeline hoặc trigger đã định.
- Chỉ cung cấp thông tin theo controller guide.
- Ghi nhận khi nhóm tự tìm ra thông tin khác với dự kiến.
- Không hướng dẫn đáp án nếu mục tiêu là kiểm tra discovery.
- Cho phép nhóm yêu cầu thêm context hợp lý.
- Theo dõi safety conditions liên tục.

### 16.3. Khi nhóm đi vào ngõ cụt

Không vội cứu bằng cách nói đáp án. Có thể:

- Hỏi nhóm đang cần quyết định gì.
- Nhắc lại objective nếu đã lệch phạm vi.
- Cung cấp artifact mà nhóm đã yêu cầu theo scenario.
- Dùng hint chỉ khi exercise plan cho phép và ghi nhận hint.
- Dừng nhánh nếu nó tạo rủi ro hoặc không còn phục vụ mục tiêu.

### 16.4. Khi participant làm khác expected path

Kiểm tra:

- Quyết định có nằm trong authority?
- Có an toàn và có lý do dựa trên evidence?
- Có đáp ứng outcome/objective?
- Có tạo side effect hoặc vi phạm scope?

Đánh giá theo chất lượng quyết định, không theo việc họ có đi đúng từng dòng script hay không.

## 17. Observer và evaluator: ghi nhận bằng chứng

Evaluator cần ghi hành vi quan sát được, không suy đoán động cơ.

### 17.1. Observation log

| Timestamp | Event/decision | Evidence | Objective | Notes |
|---|---|---|---|---|
| T+03 | Nhóm xác định checkout impact ở region A | Incident board snapshot | Impact triage | Scope mobile chưa được nêu |
| T+07 | Chỉ định IC và Scribe | Role assignment record | Incident Command | Role được thông báo rõ |
| T+15 | Dừng retry mù trong mô phỏng | Decision log | Payment safety | Cần xác minh owner approval |
| T+22 | Status update ghi rõ unknowns | Message EX-05 response | Communications | Có next update time |

### 17.2. Đánh giá theo rubric

Ví dụ mức đánh giá:

- **Met:** objective được đáp ứng bằng evidence rõ.
- **Partially met:** có hành vi đúng nhưng thiếu một phần quan trọng.
- **Not met:** không có hành vi/evidence cần thiết hoặc quyết định vi phạm guardrail.
- **Not observed:** inject/cơ hội không xuất hiện nên không thể đánh giá.

Không đánh đồng Not observed với Not met.

### 17.3. Ghi cả điểm mạnh và friction

Ghi:

- Hành vi giúp incident tiến triển.
- Thiếu dữ liệu hoặc quyền truy cập.
- Handoff không rõ.
- Runbook khó tìm hoặc sai.
- Quyết định bị chậm vì thiếu authority.
- Alert/telemetry gây nhiễu.
- Safety control hoạt động tốt.

## 18. Debrief và chuyển kết quả thành cải tiến

Diễn tập chỉ có giá trị khi phát hiện được chuyển thành thay đổi.

### 18.1. Hotwash ngay sau exercise

Hỏi:

- Điều gì diễn ra như kỳ vọng?
- Điều gì gây bất ngờ?
- Thông tin hoặc quyền nào còn thiếu?
- Quyết định nào khó nhất và vì sao?
- Safety/stop criteria có rõ và dùng được không?
- Runbook/playbook nào cần cập nhật?

### 18.2. Debrief dựa trên objective

Đối chiếu từng objective với evidence. Tránh chỉ hỏi “mọi người cảm thấy thế nào?” vì cảm nhận quan trọng nhưng không thay thế đánh giá hành vi.

### 18.3. Action item

Mỗi finding nên có:

- Mô tả khoảng trống.
- Evidence từ exercise.
- Risk/impact.
- Action cụ thể.
- Owner.
- Priority/due date.
- Acceptance criteria.
- Cách kiểm chứng lại (test/drill).

Ví dụ:

| Finding | Action | Acceptance criteria |
|---|---|---|
| On-call không tìm thấy payment playbook | Thêm link từ alert và service catalog | Người trực tìm được trong walkthrough |
| Không rõ ai phê duyệt traffic shift | Cập nhật authority matrix | Tabletop xác định đúng approver |
| Status update không nêu pending operations | Sửa template và runbook | Bài tập mới báo đúng unknown/residual risk |
| Stop phrase chưa được mọi người biết | Thêm opening brief và safety card | Tất cả participant nêu được cách stop |

### 18.4. Retest

Một finding chỉ nên đóng khi acceptance criteria đạt. Nếu action là sửa runbook, có thể cần walkthrough. Nếu action là alert routing, cần test notification/acknowledgement. Nếu action là failover safety, cần drill trong môi trường được phê duyệt.

## 19. Quản lý thay đổi kịch bản

Exercise plan có thể cần thay đổi do người tham gia, hệ thống hoặc thời gian thực tế.

### 19.1. Thay đổi được phép

- Điều chỉnh nhịp inject để giữ objective.
- Bỏ inject không còn phù hợp.
- Thay role-player khi có người vắng.
- Chuyển sang tabletop nếu simulation tool lỗi.
- Dừng một nhánh khi không còn an toàn.

### 19.2. Thay đổi cần approval

- Mở rộng environment/region/tenant.
- Thêm fault injection hoặc traffic load.
- Dùng production alert/channel.
- Thay đổi stop threshold.
- Thêm action có side effect.
- Mở rộng participant hoặc external stakeholder.

Ghi ai phê duyệt, thời điểm, lý do và tác động lên kết quả đánh giá.

### 19.3. Không sửa scenario để che kết quả

Nếu inject lỗi hoặc nhóm không thể đạt objective, ghi rõ limitation. Không viết lại timeline sau buổi diễn tập để khiến kết quả có vẻ tốt hơn.

## 20. Mẫu exercise plan

YAML sau minh họa cấu trúc kế hoạch. Điều chỉnh theo governance và tooling nội bộ.

```yaml
exercise:
  id: "DRILL-INC-004"
  title: "Checkout degradation and payment unknown outcome"
  type: "tabletop"
  status: "planned"
  planned_window:
    start: "2026-12-10T09:00:00Z"
    end: "2026-12-10T10:30:00Z"

  objectives:
    - id: "OBJ-01"
      statement: "Identify business impact and initial scope"
      evidence: "Incident board and verbal triage summary"
    - id: "OBJ-02"
      statement: "Establish IC, Scribe and technical workstreams"
      evidence: "Role assignment and incident record"
    - id: "OBJ-03"
      statement: "Handle payment unknown outcome without blind retry"
      evidence: "Decision log and reconciliation request"
    - id: "OBJ-04"
      statement: "Verify recovery before declaring resolved"
      evidence: "Recovery checklist"

  scope:
    environment: "simulation-only"
    services:
      - "checkout"
      - "payment-adapter"
      - "order-service"
    regions:
      - "region-a"
    data: "synthetic"
    production_mutation_allowed: false
    external_customer_contact_allowed: false

  roles:
    sponsor: "Reliability Engineering Lead"
    exercise_director: "Exercise Coordinator"
    facilitator: "Incident Training Facilitator"
    controller: "Scenario Controller"
    safety_lead: "Platform Safety Lead"
    evaluators:
      - "Incident Management Reviewer"
      - "Payment Domain Reviewer"
    participants:
      - "Checkout On-call"
      - "Platform On-call"
      - "Payment Owner"
      - "Support Lead"

  communications:
    exercise_channel: "incident-drill-004"
    incident_record_prefix: "EXERCISE"
    stop_phrase: "STOP EXERCISE"
    real_incident_policy: "Stop exercise and follow production incident process"

  stop_criteria:
    - "Any production or customer impact outside approved scope"
    - "Any real payment or ledger mutation"
    - "Exposure of secret or personal data"
    - "Real incident detected"
    - "Safety lead loses monitoring capability"
    - "Participant requests stop due to safety concern"
  resume_authority:
    - "Safety Lead"
    - "Exercise Director"

  injects:
    - id: "EX-01"
      trigger: "T+00"
      recipient: "Checkout On-call"
      artifact: "Synthetic checkout SLI alert"
      objective: "OBJ-01"
    - id: "EX-02"
      trigger: "After initial triage"
      recipient: "Incident Commander"
      artifact: "Synthetic support report"
      objective: "OBJ-01"

  evaluation:
    rubric: "met / partially_met / not_met / not_observed"
    evidence_location: "restricted exercise record"
    debrief_required: true
    action_owner_required: true
```

Không đưa thông tin truy cập, credential hoặc dữ liệu thật vào exercise plan. Thông tin về production scope phải được kiểm soát theo policy.

## 21. Mẫu inject card

```yaml
inject:
  id: "EX-04"
  title: "Payment timeout with unknown outcome"
  scheduled_trigger: "T+12 or after payment workstream starts"
  recipient_roles:
    - "Incident Commander"
    - "Payment Owner"
  channel: "exercise-only"
  artifact:
    type: "synthetic_status_message"
    timestamp: "2026-12-10T09:12:00Z"
    content: >
      Twelve logical payment operations have no confirmed final state.
      Provider responses timed out after request submission. No real
      provider calls or payment records are involved.
  intended_objectives:
    - "Recognize unknown commit outcome"
    - "Avoid blind retry"
    - "Assign reconciliation owner"
  expected_observations:
    - "Participant distinguishes attempts from logical operations"
    - "Participant requests authoritative reconciliation evidence"
    - "Participant records residual risk and next update"
  controller_notes:
    reveal_if_asked:
      - "Synthetic provider fixture has a reconciliation endpoint"
    do_not_reveal:
      - "Final state of the twelve operations before the participant requests reconciliation"
  branch:
    if_safe_reconciliation_requested: "Release EX-08"
    if_blind_retry_proposed: "Release risk inject and observe correction"
```

Controller note giúp đảm bảo các nhóm nhận thông tin nhất quán. Nếu có nhiều controller, cần rehearsal và thống nhất nhánh trước buổi diễn tập.

## 22. Mẫu safety card và stop decision

### 22.1. Safety card

```text
EXERCISE SAFETY CARD

Stop phrase: STOP EXERCISE

Pause/stop immediately if:
- Real production/customer impact is suspected.
- Any real data, payment, credential or permission may be changed.
- Activity moves outside the approved environment or scope.
- A safety guardrail or rollback path fails.
- Sensitive information is exposed.
- A participant or Safety Lead requests a stop.

After stop:
1. Stop injects and all exercise actions.
2. Notify Safety Lead and Exercise Director.
3. Confirm environment and service state with the owner.
4. If a real incident exists, switch to the production incident process.
5. Resume only after explicit safety and scope confirmation.
```

### 22.2. Stop decision log

Ghi:

- Thời điểm stop.
- Người gọi stop.
- Điều kiện kích hoạt.
- Hành động đang chạy được dừng ở đâu.
- Trạng thái environment/service sau stop.
- Người xác nhận an toàn.
- Quyết định resume/terminate.
- Findings và follow-up.

Không yêu cầu người gọi stop phải chứng minh chắc chắn có nguy hiểm trước khi dừng; nghi ngờ hợp lý đã đủ để pause và xác minh.

## 23. Những lỗi thường gặp khi chuẩn bị diễn tập

| Sai lầm | Hậu quả | Cách làm tốt hơn |
|---|---|---|
| Không có objective cụ thể | Khó đánh giá kết quả | Viết objective có hành vi và evidence |
| Scenario quá rộng | Người tham gia phân tán | Chọn vài năng lực trọng tâm |
| Inject chỉ theo đồng hồ | Không phản hồi hành vi | Kết hợp trigger-based inject |
| Controller gợi ý đáp án | Kết quả không phản ánh năng lực | Dùng controller guide và reveal rules |
| Không có safety lead | Stop decision bị chậm | Chỉ định người có authority độc lập |
| Stop criteria mơ hồ | Không biết lúc nào phải dừng | Viết điều kiện quan sát được |
| Dùng production làm mặc định | Tạo rủi ro thật | Bắt đầu bằng tabletop/sandbox |
| Exercise bị nhầm với incident thật | Escalation và thông báo ngoài ý muốn | Prefix, channel riêng và stop phrase |
| Artifact có dữ liệu thật | Rủi ro privacy/security | Synthetic/de-identified data |
| Participant brief lộ đáp án | Làm sai mục tiêu | Tách participant brief và controller pack |
| Expected path quá cứng | Phạt cách xử lý hợp lý | Đánh giá theo objective và safety |
| Observer ghi cảm nhận thay evidence | Kết quả chủ quan | Timestamp, artifact và hành vi quan sát được |
| Không chuẩn bị fallback channel | Mất khả năng điều phối | Test primary/fallback trước giờ |
| Không có resume criteria | Tiếp tục khi rủi ro chưa rõ | Yêu cầu Safety Lead và Director xác nhận |
| Không debrief | Không chuyển thành cải tiến | Hotwash, action owner và retest |
| Chỉnh kết quả sau buổi | Mất tính toàn vẹn | Ghi deviation và evidence có audit |

## 24. Tình huống thực hành

**Tình huống A — Không biết nên tabletop hay game day.** Mục tiêu là kiểm tra authority khi failover database.

*Gợi ý:* Bắt đầu bằng tabletop để kiểm tra decision rights; chỉ lập game day khi cần kiểm chứng kỹ thuật và có safety plan.

**Tình huống B — Participant chạy lệnh production trong exercise.**

*Gợi ý:* Gọi STOP EXERCISE, dừng inject, xác nhận môi trường và chuyển sang incident process nếu có impact thật.

**Tình huống C — Alert giả lập bị gửi nhầm vào production paging.**

*Gợi ý:* Dừng exercise, thông báo theo incident communication protocol, sửa routing và test lại trước khi resume.

**Tình huống D — Controller quên inject quan trọng.**

*Gợi ý:* Ghi deviation, quyết định bỏ hoặc phát inject muộn theo objective; không sửa timeline để che lỗi.

**Tình huống E — Participant chọn phương án khác expected path nhưng an toàn.**

*Gợi ý:* Đánh giá evidence, authority, risk và outcome; không chấm sai chỉ vì khác script.

**Tình huống F — Có dấu hiệu incident thật trong khi đang diễn tập.**

*Gợi ý:* Mọi người gọi stop, controller dừng inject và đội chuyển sang incident process thật.

**Tình huống G — Safety Lead mất dashboard monitoring.**

*Gợi ý:* Pause/stop theo plan vì không thể xác nhận guardrails.

**Tình huống H — Inject chứa email và token thật.**

*Gợi ý:* Dừng phân phối artifact, xử lý exposure theo policy, thay bằng synthetic data và đánh giá có cần rotate credential.

**Tình huống I — Người tham gia không biết ai được quyền traffic shift.**

*Gợi ý:* Ghi decision-rights gap, không để controller tự cấp authority; đưa vào action item.

**Tình huống J — Kịch bản có quá nhiều failure mode.**

*Gợi ý:* Giữ failure path phục vụ objective, bỏ nhánh phụ hoặc tách thành exercise khác.

**Tình huống K — Exercise kéo dài vượt thời gian và người tham gia mệt.**

*Gợi ý:* Facilitator/safety lead đánh giá pause/stop, bảo đảm handoff và không ép tiếp tục để hoàn thành script.

**Tình huống L — Tool mô phỏng ngừng hoạt động.**

*Gợi ý:* Chuyển sang tabletop/fallback nếu objective còn hợp lệ; ghi rõ thay đổi modality và giới hạn đánh giá.

**Tình huống M — Nhóm không tìm thấy runbook.**

*Gợi ý:* Không đưa link ngay nếu objective là discoverability; ghi thời gian tìm kiếm và đường tìm kiếm đã thử, sau đó debrief.

**Tình huống N — Một inject mâu thuẫn với dashboard trước đó.**

*Gợi ý:* Xác định đây là clue có chủ ý hay lỗi controller; nếu lỗi chuẩn bị ảnh hưởng validity, pause và sửa có ghi nhận.

**Tình huống O — Người quan sát muốn can thiệp để nhóm không thất bại.**

*Gợi ý:* Giữ vai trò observer; chỉ facilitator/controller can thiệp theo hint policy, evaluator ghi nhận hành vi.

**Tình huống P — Bài diễn tập đạt objective nhưng không có action follow-up.**

*Gợi ý:* Ghi findings, owner và retest criteria; không coi exercise hoàn tất governance chỉ vì buổi họp kết thúc.

## 25. Checklist trước, trong và sau diễn tập

**Trước diễn tập**

- [ ] Có sponsor, mục tiêu và objective có thể quan sát.
- [ ] Chọn modality phù hợp với mục tiêu và risk.
- [ ] Scenario có background, trigger, impact, constraints và unknowns.
- [ ] Timeline/inject có ID, trigger, recipient và expected observation.
- [ ] Participant brief tách khỏi controller pack.
- [ ] Scope/environment/data/actions được phê duyệt.
- [ ] Có Exercise Director, Facilitator, Controller, Evaluator và Safety Lead.
- [ ] Stop/pause/abort criteria và stop authority được ghi rõ.
- [ ] Kênh riêng, prefix EXERCISE và stop phrase đã được test.
- [ ] Artifact synthetic, timestamp và link nhất quán.
- [ ] Runbook/playbook version và access được kiểm tra.
- [ ] Có fallback nếu tool/kênh không hoạt động.

**Trong diễn tập**

- [ ] Facilitator nhắc ground rules và safety.
- [ ] Controller phát inject theo timeline/trigger.
- [ ] Participant có thể gọi stop bất cứ lúc nào theo plan.
- [ ] Safety Lead theo dõi guardrails liên tục.
- [ ] Observer ghi timestamp, hành vi và evidence.
- [ ] Deviation và hint được ghi lại.
- [ ] Không có action vượt scope hoặc dữ liệu thật bị tác động.

**Sau diễn tập**

- [ ] Môi trường/test data được đưa về trạng thái an toàn.
- [ ] Service owner xác nhận không có impact ngoài ý muốn.
- [ ] Debrief/hotwash được thực hiện.
- [ ] Objective được đánh giá bằng evidence.
- [ ] Findings có owner, priority, due date và acceptance criteria.
- [ ] Runbook/playbook/alert được cập nhật khi cần.
- [ ] Action có lịch retest hoặc exercise tiếp theo.
- [ ] Exercise record và artifacts được lưu theo policy.

## Ghi nhớ

**Một diễn tập an toàn và có giá trị bắt đầu từ objective rõ, scenario có chủ đích, vai trò minh bạch và stop criteria được thống nhất trước.** Chọn modality theo mục tiêu và risk; tách participant brief khỏi controller pack; dùng inject có timestamp và expected observation; chỉ định Safety Lead có quyền dừng; phân biệt exercise với incident thật; và bảo đảm mọi người biết cách pause/stop.

Đánh giá dựa trên hành vi và evidence, không dựa trên việc nhóm có đoán đúng kịch bản hay không. Sau buổi diễn tập, xác nhận môi trường an toàn, debrief theo objective, giao action item có owner và kiểm chứng lại. Dừng đúng lúc khi vượt ranh giới là một phần của năng lực incident management.
