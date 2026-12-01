# Theo dõi số bước thủ công và nhu cầu hỗ trợ còn lại

Một Internal Developer Platform (IDP) được xây dựng để giúp lập trình viên tự hoàn thành các công việc thường gặp: tạo service, khởi tạo repository, cấp database, cấu hình pipeline, triển khai môi trường và truy cập dịch vụ dùng chung. Tuy nhiên, việc có portal hoặc API tự phục vụ chưa chứng minh rằng công việc đã thực sự tự động hóa. Developer vẫn có thể phải gửi ticket để xin quyền, nhờ platform team chạy lệnh, sửa cấu hình thủ công hoặc chờ một người xác nhận ngoài workflow.

Để đánh giá tác động của IDP, cần theo dõi số bước thủ công còn lại và nhu cầu hỗ trợ mà developer vẫn cần. Các phép đo này cho biết hành trình nào đã tự phục vụ được, điểm nào vẫn cần con người, thời gian hỗ trợ đang tiêu tốn ở đâu và cơ hội cải thiện tiếp theo nằm ở bước nào. Chúng cũng giúp phân biệt “đã tự động hóa thao tác” với “đã loại bỏ công việc cho người dùng”.

Trong `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, đo lường cần bao phủ toàn bộ hành trình từ lúc developer bắt đầu yêu cầu tới khi họ sử dụng được kết quả. Bài học này trình bày cách xác định baseline, phân loại manual touchpoint, đo support demand, xây dựng event taxonomy, tính các chỉ số phù hợp và dùng dữ liệu để ưu tiên cải tiến golden path.

## 1. Vì sao cần đo bước thủ công và nhu cầu hỗ trợ?

Một workflow có thể hoàn tất nhanh ở phía hệ thống nhưng vẫn tạo nhiều việc cho developer. Ví dụ, API tạo database chỉ mất vài phút nhưng người dùng phải tìm tài liệu, điền form, nhờ approver, gửi ticket cho network team, trao đổi để lấy connection string và nhờ platform team cập nhật catalog. Nếu chỉ đo thời gian provisioning, tổ chức sẽ bỏ sót phần lớn ma sát.

Đo manual steps và support demand giúp trả lời:

- Developer cần thực hiện bao nhiêu thao tác ngoài luồng tự phục vụ?
- Bao nhiêu lần một người phải can thiệp để hoàn tất hành trình?
- Những yêu cầu nào vẫn cần ticket hoặc hỗ trợ trực tiếp?
- Developer đang chờ phê duyệt, chờ platform team hay tự xử lý lỗi?
- Công việc nào bị lặp lại do form, template hoặc tài liệu chưa rõ?
- Mức hỗ trợ cần thiết có giảm sau khi ra mắt một golden path mới không?
- Team nào hoặc loại service nào vẫn gặp nhiều bước thủ công?
- Automation có giảm effort tổng thể hay chỉ chuyển công việc từ developer sang platform team?

Các chỉ số này giúp đánh giá kết quả từ góc nhìn người dùng và đội vận hành. Chúng cũng giúp phát hiện tự động hóa chưa hoàn chỉnh: workflow báo `success` nhưng vẫn cần một người làm bước cuối.

## 2. Phân biệt manual step, human touch, support request và effort

Không nên gộp mọi tương tác với con người thành một con số. Một bước thủ công, một lần liên hệ hỗ trợ và thời gian thực hiện là các khía cạnh khác nhau.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Manual step | Một hành động mà developer hoặc operator phải tự thực hiện ngoài phần tự động của hành trình | Tự tạo DNS record sau khi provision service |
| Human touchpoint | Một điểm trong workflow cần người xem xét, quyết định hoặc thao tác | Approver xác nhận quyền production |
| Support request | Một yêu cầu trợ giúp được gửi tới platform/support team | Ticket hỏi cách cấu hình pipeline |
| Support interaction | Một lần trao đổi hoặc can thiệp trong quá trình xử lý | Comment hỏi thêm thông tin hoặc phiên hỗ trợ trực tiếp |
| Active effort | Thời gian con người thực sự dành để thực hiện công việc | 12 phút đọc log và sửa manifest |
| Waiting time | Thời gian chờ người khác hoặc hệ thống xử lý | Chờ approval 4 giờ |
| Rework | Công việc phải làm lại do lỗi, thiếu thông tin hoặc kết quả không đạt | Gửi lại request vì chọn sai environment |
| Self-service completion | Developer hoàn thành hành trình mà không cần hỗ trợ thủ công ngoài các kiểm soát chuẩn đã công bố | Tạo staging database từ portal và nhận kết quả dùng được |

Một approval bắt buộc vì rủi ro production không nhất thiết là dấu hiệu IDP kém. Nhưng nếu developer phải nhắn riêng cho approver vì workflow không hiển thị trạng thái hoặc không định tuyến đúng người, đó là ma sát cần đo. Cần phân biệt human control có chủ đích với hỗ trợ phát sinh do thiết kế chưa tốt.

### 2.1. Manual step không đồng nghĩa với số click

Một lần click có thể khởi động công việc kéo dài nhiều giờ; một thao tác dòng lệnh có thể mất vài giây nhưng đòi hỏi kiến thức chuyên sâu. Đếm click đơn thuần không phản ánh effort. Nên ghi nhận hành động có ý nghĩa trong workflow và đo thời gian hoạt động riêng.

### 2.2. Support request không đồng nghĩa với số ticket

Một ticket có thể chứa nhiều lần trao đổi, nhiều người tham gia và nhiều lần chuyển nhóm. Một câu hỏi được giải quyết qua chat hoặc cuộc gọi có thể không tạo ticket. Cần định nghĩa các kênh hỗ trợ nằm trong phạm vi đo và tránh coi ticket count là toàn bộ support demand.

### 2.3. Phân biệt hỗ trợ cần thiết và hỗ trợ do ma sát

Một số công việc luôn cần người có thẩm quyền như production approval hoặc risk acceptance. Những tương tác này có thể là control được thiết kế có chủ đích. Ngược lại, yêu cầu hỏi lại vì form thiếu trường, hướng dẫn không rõ hoặc quyền mặc định sai là support demand có thể giảm bằng cải tiến sản phẩm.

## 3. Xác định hành trình và đơn vị đo

Để đếm bước thủ công, trước hết phải xác định hành trình bắt đầu và kết thúc ở đâu. Nếu ranh giới không rõ, hai nhóm có thể đếm cùng một công việc theo cách khác nhau.

Ví dụ hành trình tạo service mới:

1. Developer chọn template.
2. Điền tên service, owner và runtime.
3. Gửi yêu cầu tạo repository.
4. Xác nhận metadata hoặc approval nếu policy yêu cầu.
5. Pipeline khởi tạo repository và cấu hình CI.
6. Developer cấu hình secret hoặc dependency bổ sung.
7. Build và test thành công.
8. Service xuất hiện trong catalog và sẵn sàng deploy.

Đơn vị đo có thể là:

- **Journey:** toàn bộ hành trình từ ý định tới kết quả sử dụng được.
- **Request:** một yêu cầu cụ thể như provision database.
- **Task:** một công việc con trong journey như cấu hình DNS.
- **Support case:** một vấn đề cần hỗ trợ.
- **Developer cohort:** nhóm người dùng theo team, vai trò hoặc mức kinh nghiệm.
- **Service cohort:** nhóm dịch vụ theo template, runtime, environment hoặc mức độ quan trọng.

### 3.1. Định nghĩa start và end event

Start event có thể là `journey.started` khi developer chọn một capability hoặc gửi request. End event cần biểu thị kết quả thực sự dùng được, ví dụ `service.ready`, `database.connected` hoặc `first_deployment.succeeded`.

Không nên kết thúc journey ở `request.accepted` nếu developer vẫn phải thực hiện bước quan trọng để sử dụng kết quả. Với workflow bất đồng bộ, `202 Accepted` chỉ xác nhận đã tiếp nhận yêu cầu.

### 3.2. Journey có nhánh song song

Một hành trình có thể chờ approval và provisioning song song, hoặc có nhiều dependency. Không nên cộng thời gian chờ của các nhánh song song như thể chúng xảy ra nối tiếp. Cần phân biệt tổng elapsed time với thời gian trên critical path.

### 3.3. Chọn cohort phù hợp

So sánh các hành trình tương đồng. Tạo database production có approval và security control khác tạo preview database. Nếu gộp chung, nhóm có thể kết luận sai rằng self-service giảm hoặc tăng chỉ vì cơ cấu yêu cầu thay đổi.

## 4. Xây dựng taxonomy cho các bước thủ công

Một taxonomy nhất quán giúp phân tích nguyên nhân và chọn đúng giải pháp.

| Nhóm bước | Ví dụ | Cơ hội cải thiện |
|---|---|---|
| Discovery | Tìm tài liệu, hỏi service owner, tìm template phù hợp | Catalog search, metadata và hướng dẫn rõ |
| Data entry | Nhập lại thông tin service/team/environment | Prefill từ identity và catalog, schema validation |
| Approval | Nhắn approver, nhắc duyệt, chuyển tiếp yêu cầu | Approval routing, SLA và trạng thái minh bạch |
| Access | Xin quyền, tạo token, cập nhật role | Entitlement chuẩn, workload identity và self-service access |
| Provisioning | Chạy script, tạo resource qua console | API/workflow automation và golden path |
| Configuration | Sửa file, DNS, network, secret hoặc manifest | Template, policy defaults và configuration automation |
| Validation | Tự kiểm tra health, quyền hoặc kết nối | Automated smoke test và readiness check |
| Recovery | Nhờ platform team retry, sửa trạng thái hoặc cleanup | Retry/idempotency, reconciliation và self-service recovery |
| Documentation | Hỏi lại cách deploy, rollback hoặc vận hành | Runbook gắn trong portal và docs-as-code |
| Handoff | Chuyển ticket giữa platform, security và application team | Ownership rõ, workflow tích hợp và queue chung |

### 4.1. Phân loại theo lý do

Mỗi manual touchpoint nên có reason code như:

- `MISSING_CAPABILITY`: nền tảng chưa có chức năng tự phục vụ.
- `POLICY_APPROVAL`: approval bắt buộc theo policy.
- `ACCESS_GAP`: requester thiếu quyền hoặc entitlement chưa được cấp.
- `INPUT_CLARIFICATION`: thông tin đầu vào không đầy đủ.
- `DOCUMENTATION_GAP`: người dùng cần hỏi vì hướng dẫn chưa rõ.
- `AUTOMATION_FAILURE`: workflow tự động thất bại và cần người xử lý.
- `EXTERNAL_DEPENDENCY`: phải chờ team/provider ngoài phạm vi IDP.
- `USER_ERROR`: thao tác sai hoặc lựa chọn không phù hợp.
- `EXCEPTION_REQUIRED`: nhu cầu vượt policy chuẩn.
- `MANUAL_VALIDATION`: cần kiểm tra thủ công vì chưa có automated assertion.

Taxonomy nên đủ ổn định để so sánh theo thời gian nhưng có thể mở rộng qua quy trình quản trị. Tránh tạo quá nhiều reason code gần giống nhau khiến người ghi nhận khó chọn.

### 4.2. Phân biệt control với friction

Approval bảo vệ production có thể là control cần giữ. Nhắc approver qua chat do workflow không gửi notification là friction. Cả hai đều có thể có human touchpoint, nhưng chỉ friction là mục tiêu giảm trực tiếp. Nên gắn thêm thuộc tính `intentional_control=true/false` hoặc nhóm tương đương.

## 5. Đo số bước thủ công trên một hành trình

Có thể bắt đầu bằng số manual step trung bình hoặc median trên mỗi journey hoàn tất.

\[
ManualStepsPerJourney=\frac{\sum ManualSteps}{CompletedJourneys}
\]

Ví dụ, trong một tháng có 200 journey tạo service hoàn tất và ghi nhận 340 bước thủ công. Trung bình là 1,7 bước mỗi journey.

Tuy nhiên, average có thể bị ảnh hưởng bởi một số journey phức tạp. Nên báo cáo thêm median, p75/p90 và phân phối số bước. Một cohort có median 0 nhưng p90 là 5 cho thấy phần lớn người dùng tự phục vụ được, nhưng vẫn có một nhóm đáng kể gặp ma sát.

### 5.1. Đếm theo journey thay vì theo người

Một developer có thể tạo nhiều service; nếu chỉ đếm số người đã từng gặp manual step, sẽ không phản ánh tần suất. Hãy đếm cả số journey bị ảnh hưởng và số developer duy nhất, tùy câu hỏi.

### 5.2. Đếm bước lặp lại

Nếu developer phải gửi lại form ba lần vì thiếu thông tin, đó là ba lần thực hiện nhưng có thể chỉ là một loại manual task. Nên lưu `step_attempt` và `step_type` để phân biệt rework với các bước khác nhau.

### 5.3. Đặt trọng số cho bước phức tạp

Một lần approval và một lần chạy lệnh đơn giản không có cùng effort. Có thể tạo effort score dựa trên thời gian hoạt động hoặc mức độ phức tạp, nhưng phải công bố cách tính. Không dùng trọng số chủ quan nếu chưa có dữ liệu.

## 6. Đo thời gian effort và thời gian chờ

Số bước cho biết có bao nhiêu thao tác; effort cho biết con người đã dành bao nhiêu thời gian; waiting time cho biết quy trình bị chậm ở đâu.

Phân tách:

- **Elapsed time:** tổng thời gian từ start tới end.
- **Active effort:** thời gian con người thực sự làm việc.
- **System processing time:** thời gian automation/provider thực thi.
- **Queue/wait time:** thời gian chờ người, queue hoặc dependency.
- **Rework effort:** thời gian sửa và làm lại do lỗi/thiếu thông tin.

Không nên suy ra active effort từ thời gian giữa hai event. Một ticket mở 3 ngày có thể chỉ cần 15 phút làm việc. Có thể đo effort qua worklog, session timer tự nguyện, survey ước lượng hoặc mẫu nghiên cứu quan sát. Nếu không có dữ liệu đáng tin, ghi rõ đó là ước lượng.

### 6.1. Tổng effort trên mỗi journey

\[
EffortPerJourney=\frac{DeveloperEffort+SupportEffort+OperatorEffort}{CompletedJourneys}
\]

Tùy mục tiêu, có thể báo cáo riêng effort của developer và support team. Nếu automation giảm effort developer nhưng tăng effort vận hành, tổng effort có thể không giảm.

### 6.2. Waiting time và handoff

Đo thời gian từ lúc request vào queue tới lúc được xử lý, thời gian chờ approval và thời gian giữa các lần handoff. Những khoảng chờ này thường tạo cảm giác “platform chậm” dù hệ thống provisioning chỉ xử lý trong vài phút.

### 6.3. Rework

Đo số lần request phải sửa, gửi lại hoặc workflow phải retry do lỗi. Phân biệt retry tự động không ảnh hưởng người dùng với việc developer phải làm lại. Rework do form thiếu validation là cơ hội cải tiến UX; retry do provider transient error là cơ hội cải thiện reliability.

## 7. Đo self-service completion và assisted completion

Tỷ lệ self-service completion cho biết bao nhiêu hành trình được hoàn tất mà không cần hỗ trợ thủ công ngoài các control đã định nghĩa.

\[
SelfServiceRate=\frac{SelfServiceCompletedJourneys}{EligibleCompletedJourneys}\times100\%
\]

Assisted completion là hành trình hoàn tất sau khi có một hoặc nhiều can thiệp hỗ trợ. Có thể báo cáo riêng:

- `self_service`: hoàn tất tự động theo golden path.
- `assisted`: có support interaction hoặc manual operation ngoài control chuẩn.
- `abandoned`: người dùng bỏ dở trước khi hoàn tất.
- `failed`: không hoàn tất do lỗi người dùng, nền tảng hoặc dependency.
- `exceptional`: hoàn tất qua exception được duyệt.

### 7.1. Approval có chủ đích

Nếu approval production là bước bắt buộc theo policy, không nên mặc định coi mọi approval là assisted support. Có thể báo cáo hai chỉ số: self-service without unplanned help và human-control touchpoints. Điều này giữ được phân biệt giữa governance cần thiết và ma sát không mong muốn.

### 7.2. Abandoned journey

Không bỏ journey chưa hoàn tất khỏi phân tích. Nếu chỉ tính các journey đã hoàn tất, tỷ lệ self-service có thể tăng giả tạo khi những request khó bị người dùng bỏ dở. Hãy theo dõi abandonment rate, thời điểm bỏ dở và bước cuối cùng đã đạt.

### 7.3. Eligible journey

Mẫu số chỉ nên gồm journey mà capability và policy cho phép tự phục vụ. Nếu một use case vốn yêu cầu thiết kế riêng hoặc approval đặc biệt, cần phân loại cohort riêng thay vì đưa vào mẫu số chuẩn rồi coi là thất bại.

## 8. Đo nhu cầu hỗ trợ còn lại

Support demand là khối lượng yêu cầu trợ giúp phát sinh khi người dùng sử dụng IDP. Có thể đo số case, số tương tác, effort, thời gian giải quyết và tỷ lệ phải chuyển cấp.

Các chỉ số cơ bản:

- Số support case theo capability, template, service và team.
- Support cases trên 100 journey hoặc 100 developer active.
- Tỷ lệ journey cần hỗ trợ.
- Số interaction trung bình trên mỗi case.
- Active support effort theo giờ.
- Time to first response và time to resolution.
- Reopen rate và escalation rate.
- Tỷ lệ case lặp lại cùng một nguyên nhân.
- Tỷ lệ case được giải quyết bằng tài liệu hoặc self-service recovery.
- Tỷ lệ support case do automation failure.

### 8.1. Support rate chuẩn hóa

\[
SupportRate=\frac{SupportCases}{EligibleJourneys}\times100
\]

Ví dụ, 30 case hỗ trợ trên 200 journey tạo service tương đương 15 case trên 100 journey. Chỉ nhìn số case tuyệt đối có thể gây hiểu nhầm khi lượng sử dụng IDP tăng nhanh.

### 8.2. Support effort trên mỗi journey

\[
SupportEffortPerJourney=\frac{TotalSupportEffortMinutes}{EligibleJourneys}
\]

Chỉ số này giúp so sánh giữa các capability có số lượng request khác nhau. Nên phân tích median và p90 vì một số incident lớn có thể làm average tăng đột biến.

### 8.3. Tỷ lệ hỗ trợ lặp lại

Nếu nhiều người hỏi cùng một câu hỏi hoặc gặp cùng một lỗi, nguyên nhân thường nằm ở template, tài liệu, default hoặc UX. Nhóm platform nên nhóm case theo root cause thay vì chỉ xử lý từng ticket.

### 8.4. Kênh hỗ trợ ngoài ticket

Chat, office hour, pair debugging, cuộc gọi và trao đổi trực tiếp cũng tạo effort. Có thể dùng sampling hoặc worklog để ước tính. Không nên giả định ticket system phản ánh đầy đủ toàn bộ support demand.

## 9. Phân loại support demand theo nguyên nhân

Phân loại nguyên nhân giúp chuyển từ xử lý ticket sang cải tiến sản phẩm.

| Nguyên nhân | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Capability gap | Người dùng phải nhờ platform làm việc chưa có API/UI | Xây capability hoặc cung cấp workflow chuẩn |
| Discoverability | Không tìm thấy template, service hoặc hướng dẫn | Cải thiện catalog, search và metadata |
| Documentation | Câu hỏi lặp lại về cùng một bước | Cập nhật docs, ví dụ và hướng dẫn theo ngữ cảnh |
| Usability | Form khó hiểu, nhiều trường hoặc validation muộn | Thiết kế lại form, defaults và error messages |
| Access/entitlement | Request bị chặn do role hoặc group chưa đúng | Cải thiện identity mapping và entitlement workflow |
| Policy complexity | Người dùng không hiểu lý do deny hoặc approval | Giải thích policy và cung cấp đường xử lý rõ |
| Automation reliability | Workflow timeout, retry hoặc stuck | Cải thiện idempotency, observability và recovery |
| External dependency | Phải chờ network, security hoặc provider | Tích hợp workflow và thống nhất SLA nội bộ |
| Training/knowledge | Người dùng chưa quen capability | Onboarding, tutorial và example project |
| Product mismatch | Golden path không hỗ trợ use case thực tế | Mở rộng template hoặc cung cấp alternate path |

Mỗi support case nên có một primary reason và có thể có secondary reason. Nếu cho phép nhiều reason mà không quy định primary, tổng số nguyên nhân có thể vượt tổng case và gây nhầm lẫn.

## 10. Instrumentation và event taxonomy

Để đo xuyên suốt journey, các thành phần IDP cần phát event có correlation ID ổn định. Không nhất thiết thu thập mọi thao tác UI; ưu tiên event có ý nghĩa nghiệp vụ.

Ví dụ event:

| Event | Ý nghĩa |
|---|---|
| `journey.started` | Người dùng bắt đầu hành trình |
| `template.selected` | Chọn template/version |
| `request.submitted` | Gửi yêu cầu |
| `request.accepted` | IDP tiếp nhận request |
| `approval.requested` | Gửi approval |
| `approval.completed` | Approval có quyết định |
| `manual_step.started` | Bắt đầu thao tác thủ công được ghi nhận |
| `manual_step.completed` | Hoàn tất thao tác thủ công |
| `support.case.created` | Mở support case liên kết journey |
| `support.interaction.recorded` | Ghi nhận tương tác hỗ trợ |
| `automation.started` | Workflow bắt đầu |
| `automation.failed` | Workflow lỗi cần phân loại |
| `resource.ready` | Resource đạt điều kiện sử dụng |
| `first_successful_use` | Người dùng hoàn thành lần sử dụng đầu tiên |
| `journey.completed` | Hành trình kết thúc |
| `journey.abandoned` | Hành trình bị bỏ dở hoặc hết hạn |

### 10.1. Event envelope

Một event có thể chứa:

```json
{
  "event_id": "evt-01JXYZ",
  "event_name": "manual_step.completed",
  "occurred_at": "2026-12-01T09:15:00Z",
  "journey_id": "journey-2048",
  "request_id": "req-2048",
  "service_id": "invoice-api",
  "team_id": "team-finance",
  "capability": "database-provisioning",
  "actor_type": "developer",
  "actor_id_pseudonymous": "user-hash-81",
  "step_type": "network-configuration",
  "step_attempt": 1,
  "reason_code": "MISSING_CAPABILITY",
  "intentional_control": false,
  "source": "portal"
}
```

Đây là event minh họa, không phải schema bắt buộc. Event thực tế cần schema version, producer, correlation context và quy tắc xử lý duplicate. Không đưa nội dung ticket, secret hoặc dữ liệu cá nhân không cần thiết vào event.

### 10.2. Correlation ID xuyên hệ thống

`journey_id` nên được truyền từ portal qua API, workflow, ticketing integration và catalog event. Nếu mỗi hệ thống tạo ID riêng mà không có mapping, khó biết một support case có liên quan tới request nào.

### 10.3. Event time và ingestion time

Lưu thời điểm hành động xảy ra và thời điểm hệ thống nhận event. Event có thể đến trễ hoặc sai thứ tự. Dùng event time để đo journey, ingestion time để theo dõi độ trễ telemetry và xử lý dữ liệu đến muộn.

### 10.4. Manual step cần ghi nhận đúng

Một thao tác ngoài hệ thống có thể không phát event tự động. Có thể ghi qua ticket integration, approval workflow, worklog hoặc form ngắn cho support engineer. Với thao tác không thể instrument trực tiếp, dùng sampling hoặc khảo sát có phương pháp và đánh dấu nguồn dữ liệu.

## 11. Kết hợp dữ liệu từ portal, workflow và hệ thống hỗ trợ

Không một hệ thống đơn lẻ nào thường có đầy đủ bức tranh.

| Nguồn | Dữ liệu hữu ích | Hạn chế thường gặp |
|---|---|---|
| Portal/API analytics | Journey start, form submit, validation, navigation | Không thấy thao tác ngoài portal |
| Workflow engine | Approval, automation, retries, state transition | Không biết developer tự làm gì ngoài workflow |
| Ticketing/helpdesk | Case, category, response, resolution, assignee | Không bao phủ chat hoặc hỗ trợ trực tiếp |
| Chat/office hours | Chủ đề hỏi đáp, thời lượng hỗ trợ | Khó chuẩn hóa, cần bảo vệ privacy |
| CI/CD | Build, deploy, failure và retry | Không biết nguyên nhân manual intervention nếu thiếu correlation |
| Service catalog | Owner, service type, template, environment | Metadata có thể cũ hoặc thiếu |
| Developer survey | Effort cảm nhận, điểm ma sát, mức hài lòng | Subjective và có response bias |
| Worklog/sampling | Active effort của developer/support | Có thể tốn công ghi nhận và không đầy đủ |

### 11.1. Identity mapping

Các hệ thống có thể dùng user ID khác nhau. Dùng mapping được kiểm soát hoặc pseudonymous ID để liên kết event. Chỉ nhóm có thẩm quyền mới được truy ngược danh tính khi có lý do hợp lệ.

### 11.2. Ticket correlation

Khi tạo support case từ portal, tự động đính kèm journey ID, request ID, capability và trạng thái workflow. Nếu case được mở thủ công, cho phép liên kết với service/request hiện có để giảm nhập liệu và tăng chất lượng dữ liệu.

### 11.3. Hợp nhất dữ liệu và xử lý duplicate

Một support case có thể được đồng bộ qua webhook nhiều lần. Dùng case ID và event ID để deduplicate. Không đếm mỗi comment như một case mới; tách case count, interaction count và effort.

## 12. Phân đoạn kết quả để tìm đúng điểm ma sát

Số trung bình toàn tổ chức có thể che khuất nhóm gặp khó khăn. Hãy phân đoạn theo:

- Capability: template, database, deployment, secrets, access.
- Template ID và version.
- Team/business unit.
- Developer cohort: người mới, người dùng thường xuyên hoặc vai trò khác nhau.
- Environment: development, staging, production, preview.
- Request type và resource profile.
- Region/provider hoặc dependency.
- Outcome: self-service, assisted, abandoned, failed, exceptional.
- Reason code và support channel.

### 12.1. So sánh cohort tương đồng

Khi so sánh trước và sau cải tiến, giữ cohort tương đồng về loại request, environment và độ phức tạp. Nếu sau khi ra mắt template mới, nhiều team bắt đầu dùng IDP cho workload production phức tạp hơn, support rate có thể tăng dù trải nghiệm với từng loại request đã tốt hơn.

### 12.2. Theo dõi phân phối, không chỉ trung bình

Báo cáo median, p75, p90 và tỷ lệ journey có ít nhất một manual step. Nhóm nhỏ có support effort rất cao có thể cần ưu tiên dù average toàn tổ chức thấp.

### 12.3. Cohort người mới

Người mới thường cần onboarding nhiều hơn. Phân tích riêng first-week/first-month journey giúp phân biệt nhu cầu học ban đầu với ma sát thường trực của nền tảng.

## 13. Đo thay đổi trước và sau khi tự động hóa

Để chứng minh tác động, cần baseline trước khi thay đổi và phép đo sau khi rollout.

Quy trình:

1. Chọn journey và cohort mục tiêu.
2. Đo baseline trong một khoảng thời gian đủ đại diện.
3. Ghi nhận manual step, support case, effort, waiting và completion outcome.
4. Ra mắt automation/template/documentation mới cho một nhóm hoặc một phần traffic.
5. Đo cùng định nghĩa và cùng cohort sau rollout.
6. So sánh thay đổi tuyệt đối và tương đối.
7. Kiểm tra guardrail như error rate, rework, security findings và developer satisfaction.
8. Xác định liệu tác động có duy trì qua nhiều chu kỳ hay chỉ là hiệu ứng ban đầu.

### 13.1. Absolute change

\[
\Delta ManualSteps=ManualSteps_{after}-ManualSteps_{before}
\]

Nếu manual steps/journey giảm từ 3,0 xuống 1,2, thay đổi tuyệt đối là -1,8 bước mỗi journey.

### 13.2. Relative reduction

\[
Reduction=\frac{Before-After}{Before}\times100\%
\]

Với ví dụ trên, mức giảm tương đối là 60%.

### 13.3. Không quy mọi thay đổi cho IDP

Volume, staffing, policy, seasonality hoặc thay đổi team mix có thể ảnh hưởng kết quả. Nếu có thể, dùng rollout theo cohort, nhóm so sánh hoặc interrupted time series. Ghi rõ yếu tố khác xảy ra trong cùng giai đoạn.

### 13.4. Đo cả chuyển dịch công việc

Nếu developer không còn tạo ticket nhưng platform engineer phải làm thủ công phía sau, support demand ở phía người dùng có thể giảm trong khi tổng effort không giảm. Cần đo effort của cả developer, platform support và operator để phát hiện công việc chỉ bị chuyển nơi.

## 14. Đo nhu cầu hỗ trợ chưa được đáp ứng

Không phải mọi nhu cầu hỗ trợ đều tạo thành ticket. Một số developer bỏ cuộc, tự tìm workaround hoặc hỏi đồng nghiệp. Nếu chỉ đo case đã mở, nhu cầu thực có thể bị đánh giá thấp.

Các tín hiệu bổ sung:

- Journey abandoned sau một bước validation hoặc permission.
- Người dùng quay lại cùng form nhiều lần.
- Tìm kiếm catalog không có kết quả.
- Nhiều lần đọc cùng một trang troubleshooting.
- Copy/paste lệnh hoặc cấu hình ngoài golden path.
- Gọi API không được hỗ trợ hoặc dùng credential thủ công.
- Survey ghi nhận không biết liên hệ ai hoặc không hiểu trạng thái request.
- Office hour có cùng chủ đề lặp lại.

### 14.1. Workaround không chính thức

Workaround có thể giúp developer hoàn thành việc nhưng làm giảm governance: tạo resource bằng console, dùng token cá nhân hoặc bỏ qua catalog. Nếu có telemetry hợp pháp và phù hợp, tìm tín hiệu như resource không có service ID, manual cloud console action hoặc credential không thuộc workload identity. Cần dùng dữ liệu này để cải thiện trải nghiệm và kiểm soát, không để giám sát cá nhân ngoài mục đích công bố.

### 14.2. Khảo sát ngắn sau journey

Có thể hỏi developer liệu họ có cần nhờ người khác, phải làm bước nào ngoài hướng dẫn và mất bao lâu. Giữ khảo sát ngắn, không yêu cầu câu trả lời bắt buộc cho mọi journey và tránh survey fatigue.

### 14.3. Nhu cầu chưa được đáp ứng

Phân biệt “không cần hỗ trợ” với “không biết cách yêu cầu hỗ trợ”. Theo dõi abandonment, failed journey và phản hồi định tính để không diễn giải support ticket thấp thành trải nghiệm tốt một cách tự động.

## 15. Dashboard đo manual work và support demand

Dashboard nên giúp platform product owner xác định bước nào cần cải tiến tiếp theo.

Các góc nhìn nên có:

| Nhóm | Chỉ số |
|---|---|
| Self-service | Self-service completion rate, assisted rate, abandonment rate |
| Manual work | Manual steps/journey, journeys with manual touch, rework count |
| Effort | Developer effort, support effort, operator effort, effort/journey |
| Waiting | Approval wait, support queue wait, external dependency wait |
| Support demand | Cases/100 journeys, interactions/case, resolution time, reopen rate |
| Root cause | Capability gap, documentation, access, policy, automation failure |
| Quality guardrail | Completion success, build failure, SLO, security finding, satisfaction |
| Adoption | Active teams, active developers, journeys per capability |

### 15.1. Funnel theo hành trình

Hiển thị số lượng journey ở từng bước: started, submitted, accepted, approved, provisioned, first use và completed. Đánh dấu nơi nhiều journey dừng hoặc cần hỗ trợ.

### 15.2. Support heatmap

Heatmap theo capability và reason code giúp tìm điểm nóng. Ví dụ, template API có support demand cao do documentation gap; database provisioning có support demand cao do access gap; deployment có nhiều manual recovery do automation reliability.

### 15.3. Trend và cohort

Hiển thị xu hướng theo tuần/tháng, so sánh template version và nhóm người dùng. Cần hiển thị sample size để tránh kết luận từ một cohort rất nhỏ.

### 15.4. Action queue

Mỗi nhóm nguyên nhân lớn nên liên kết với backlog item, owner và trạng thái cải tiến. Dashboard không chỉ báo “có nhiều ticket” mà cần giúp chuyển dữ liệu thành công việc cụ thể.

## 16. Quy trình cải tiến dựa trên dữ liệu

Một vòng lặp thực tế có thể gồm:

```mermaid
flowchart TD
    A[Thu thập journey và support events] --> B[Chuẩn hóa manual step và reason code]
    B --> C[Đo baseline theo cohort]
    C --> D[Tìm bottleneck và support demand lặp lại]
    D --> E[Chọn cải tiến: UX, docs, policy hoặc automation]
    E --> F[Thử nghiệm với cohort nhỏ]
    F --> G[Đo manual effort và support sau thay đổi]
    G --> H{Kết quả tốt và guardrail đạt?}
    H -->|Có| I[Mở rộng golden path]
    H -->|Không| J[Điều chỉnh hoặc rollback]
    I --> K[Cập nhật baseline và backlog]
    J --> K
    K --> D
```

### 16.1. Ưu tiên theo tác động

Ưu tiên cải tiến dựa trên số journey bị ảnh hưởng, effort tiết kiệm tiềm năng, mức độ thường xuyên, rủi ro và chi phí triển khai. Một bước mất 10 phút nhưng xảy ra ở 1.000 journey/tháng có thể đáng ưu tiên hơn một bước mất 2 giờ nhưng chỉ xuất hiện một lần mỗi quý.

### 16.2. Không tự động hóa mọi human touch

Một approval hoặc security review có thể là kiểm soát cần thiết. Có thể cải thiện bằng cách tự động định tuyến, cung cấp context và SLA rõ ràng thay vì loại bỏ kiểm soát. Mục tiêu là giảm ma sát và effort không cần thiết trong khi giữ đúng quyết định quản trị.

### 16.3. Đưa feedback vào product backlog

Support case lặp lại cần được nhóm thành problem statement, gắn với capability owner và theo dõi đến khi cải tiến được phát hành. Không nên để support team xử lý mãi cùng một lỗi mà không chuyển thành yêu cầu cải tiến nền tảng.

## 17. Chất lượng dữ liệu và giới hạn đo lường

Đo lường manual work có thể thiếu chính xác nếu thao tác ngoài hệ thống không được ghi nhận hoặc người dùng không muốn khai báo effort.

Các vấn đề thường gặp:

- Ticket thiếu journey ID hoặc service ID.
- Manual step được ghi nhận không nhất quán giữa các team.
- Chat/meeting support không được đưa vào dữ liệu.
- Active effort bị nhầm với elapsed time.
- Event đến trễ hoặc duplicate.
- Một journey có nhiều request ID do retry.
- Người dùng bỏ dở nhưng không phát event kết thúc.
- Reason code bị chọn theo thói quen thay vì nguyên nhân thực.
- Team có thể không muốn ghi nhận workaround vì sợ bị đánh giá.

### 17.1. Kiểm tra completeness

Đo tỷ lệ journey có start/end event, tỷ lệ support case có correlation ID, tỷ lệ manual touchpoint có reason code và tỷ lệ event đến trong giới hạn freshness. Dashboard nên thể hiện data coverage bên cạnh KPI.

### 17.2. Ước lượng có kiểm soát

Nếu effort chỉ được thu thập từ sampling, báo cáo đó là estimate và nêu sample size, cách chọn mẫu và khoảng thời gian. Không trình bày ước lượng như số liệu chính xác tuyệt đối.

### 17.3. Đồng bộ định nghĩa

Platform team và support team cần thống nhất manual step, support case, interaction và resolution. Version hóa taxonomy và thông báo khi thay đổi để so sánh lịch sử đúng cách.

## 18. Privacy và sử dụng dữ liệu có trách nhiệm

Mục tiêu của các phép đo là cải thiện sản phẩm và quy trình, không xếp hạng cá nhân hoặc theo dõi hoạt động của developer ngoài kỳ vọng đã công bố.

Nguyên tắc nên áp dụng:

- Thu thập event cần thiết cho journey và capability, tránh ghi nội dung công việc nhạy cảm.
- Dùng pseudonymous identifier hoặc tổng hợp theo team/cohort khi phù hợp.
- Công bố mục đích, dữ liệu thu thập và nhóm người có quyền xem.
- Giới hạn retention và quyền truy cập theo vai trò.
- Không ghi secret, token, payload ticket hoặc nội dung chat vào event analytics.
- Không dùng số manual step để đánh giá năng suất cá nhân.
- Tránh so sánh team mà không xét độ phức tạp và mức độ quan trọng của workload.
- Cho phép người dùng phản hồi khi taxonomy hoặc event không phản ánh đúng công việc.

## 19. Ví dụ: giảm hỗ trợ khi tạo service từ template

Giả sử trước khi có golden path chuẩn, developer tạo service bằng cách sao chép repository cũ và nhờ platform team cấu hình pipeline.

**Baseline trong 100 journey:**

- 100 journey được bắt đầu.
- 82 journey hoàn tất.
- 65 journey cần ít nhất một support case.
- Tổng 160 manual step.
- Developer effort 1.200 phút.
- Support/operator effort 900 phút.
- Median elapsed time tới first successful build là 2 ngày.

Sau khi ra mắt template mới có pipeline, CODEOWNERS, security scan và catalog metadata được tạo tự động, đo một cohort tương đồng:

**Sau cải tiến trong 100 journey:**

- 94 journey hoàn tất.
- 24 journey cần ít nhất một support case.
- Tổng 55 manual step.
- Developer effort 420 phút.
- Support/operator effort 300 phút.
- Median elapsed time tới first successful build là 3 giờ.

### 19.1. Tính thay đổi

Support case incidence giảm từ 65/100 xuống 24/100 journey, tức giảm 41 điểm phần trăm. Manual step giảm từ 160 xuống 55, tương đương giảm 65,6%. Tổng active effort giảm từ 2.100 phút xuống 720 phút, tương đương giảm khoảng 65,7%.

Tỷ lệ hoàn tất tăng từ 82% lên 94%. Điều này quan trọng vì support demand giảm không phải do người dùng bỏ dở nhiều hơn. Tuy vậy, cần kiểm tra security finding, build failure và mức độ hài lòng để xác nhận chất lượng không suy giảm.

### 19.2. Phân tích phần hỗ trợ còn lại

24 journey vẫn cần hỗ trợ có thể được phân loại:

- 8 do access/entitlement.
- 6 do documentation/discoverability.
- 5 do dependency hoặc provider issue.
- 3 do use case chưa được template hỗ trợ.
- 2 do automation failure.

Đội nền tảng có thể ưu tiên entitlement và documentation vì đây là 14/24 case còn lại, sau đó làm rõ các use case ngoài phạm vi template. Provider issue cần phối hợp owner dependency; automation failure cần xử lý theo reliability backlog.

## 20. Ví dụ: đo workflow database provisioning

Một developer gửi yêu cầu database staging qua IDP. Hành trình có các bước: request, policy check, approval, provisioning, network configuration, connection validation và first successful connection.

Các phép đo nên gồm:

- Số bước manual ngoài approval bắt buộc.
- Tỷ lệ request cần developer liên hệ support.
- Số lần yêu cầu bổ sung thông tin.
- Thời gian chờ approval và thời gian chờ network team.
- Active effort của developer và platform operator.
- Tỷ lệ workflow hoàn tất self-service.
- Tỷ lệ first connection thành công.
- Support reason code theo access, policy, provider hoặc documentation.

Nếu workflow provisioning mất 8 phút nhưng developer chờ 5 giờ để network team cập nhật rule thủ công, tối ưu worker performance sẽ không giải quyết bottleneck chính. Dữ liệu cần cho thấy phần chờ và bước can thiệp đó để platform team tự động hóa network policy hoặc tích hợp approval vào workflow.

## 21. Các chỉ số tổng hợp nên theo dõi

| Chỉ số | Công thức/định nghĩa | Câu hỏi quản trị |
|---|---|---|
| Manual steps per journey | Tổng manual steps / completed journeys | Còn bao nhiêu thao tác ngoài golden path? |
| Journeys with manual touch | Journey có manual touch / eligible journeys | Bao nhiêu hành trình cần người can thiệp? |
| Self-service completion rate | Journey tự phục vụ hoàn tất / eligible completed journeys | Mức độ tự phục vụ thực tế ra sao? |
| Assisted completion rate | Journey hoàn tất có hỗ trợ / eligible completed journeys | Hành trình nào còn phụ thuộc support? |
| Support cases per 100 journeys | Cases / eligible journeys × 100 | Nhu cầu hỗ trợ chuẩn hóa theo usage là bao nhiêu? |
| Support effort per journey | Support active minutes / eligible journeys | Mỗi hành trình tiêu tốn bao nhiêu effort hỗ trợ? |
| Rework rate | Journey có bước làm lại / eligible journeys | Bao nhiêu công việc phải lặp do lỗi hoặc thiếu thông tin? |
| Abandonment rate | Journey abandoned / started journeys | Người dùng bỏ dở ở bước nào? |
| First-use success rate | Journey đạt first successful use / eligible journeys | Developer có sử dụng được kết quả không? |
| Approval wait time | Thời gian từ approval requested tới decision | Governance đang tạo thời gian chờ bao nhiêu? |
| Support resolution time | Thời gian từ case created tới resolved | Support xử lý nhanh đến đâu? |
| Residual support demand | Cases/effort theo reason code sau automation | Cần cải tiến capability nào tiếp theo? |

Không cần biến tất cả chỉ số thành mục tiêu SLO. Chọn một nhóm KPI outcome và giữ các metric chi tiết để chẩn đoán.

## 22. Những sai lầm thường gặp

**Chỉ đếm ticket.** Nhiều hỗ trợ diễn ra qua chat hoặc cuộc gọi. Hãy kết hợp ticket, interaction, survey và sampling.

**Coi mọi approval là friction.** Một số approval là control bắt buộc. Hãy phân biệt intentional control với unplanned help.

**Chỉ đếm click.** Click không phản ánh effort hoặc độ phức tạp. Hãy đo manual task có ý nghĩa và active effort.

**Dùng elapsed time làm effort.** Một request chờ ba ngày không có nghĩa support làm việc ba ngày. Hãy tách active và waiting time.

**Bỏ journey abandoned khỏi mẫu số.** Self-service rate có thể tăng giả tạo. Hãy theo dõi cả abandonment và failure.

**Không chuẩn hóa theo số journey.** Ticket count có thể tăng chỉ vì adoption tăng. Hãy báo cáo case trên 100 journey hoặc cohort tương đương.

**Không đo công việc chuyển sang platform team.** Developer ít ticket hơn nhưng operator làm nhiều việc hơn. Hãy đo effort hai phía.

**Reason code quá chung.** Không tìm được root cause. Hãy dùng taxonomy đủ chi tiết và review định kỳ.

**Không liên kết event và support case.** Không biết ticket thuộc journey nào. Hãy truyền correlation ID qua portal, workflow và helpdesk.

**Dùng dữ liệu để xếp hạng cá nhân.** Làm giảm niềm tin và khuyến khích che giấu vấn đề. Hãy dùng dữ liệu tổng hợp để cải tiến sản phẩm.

## 23. Danh sách kiểm tra triển khai đo lường

- [ ] Chọn journey, capability và cohort cần đo.
- [ ] Định nghĩa start event và end event phản ánh kết quả dùng được.
- [ ] Phân biệt manual step, human touch, support case, interaction và effort.
- [ ] Có taxonomy reason code và intentional-control flag.
- [ ] Đo manual steps trên mỗi journey và phân phối p50/p90.
- [ ] Tách active effort, system processing, waiting và rework.
- [ ] Theo dõi self-service, assisted, abandoned, failed và exceptional outcomes.
- [ ] Chuẩn hóa support case theo số journey/developer active.
- [ ] Liên kết portal, workflow, catalog và helpdesk bằng correlation ID.
- [ ] Xử lý duplicate, late event và missing telemetry.
- [ ] Phân đoạn theo capability, template, team, environment và cohort.
- [ ] Có baseline trước cải tiến và cùng định nghĩa sau rollout.
- [ ] Theo dõi guardrail: reliability, security, completion và satisfaction.
- [ ] Đo cả effort developer và support/operator.
- [ ] Có dashboard root cause và backlog owner.
- [ ] Công bố mục đích thu thập và bảo vệ privacy.
- [ ] Không dùng KPI để xếp hạng năng suất cá nhân.
- [ ] Review taxonomy, data quality và tác động định kỳ.

## 24. Bài tập áp dụng

Chọn hai hành trình của IDP: tạo service từ template và provision database staging. Với mỗi hành trình, vẽ các bước từ start tới first successful use. Đánh dấu bước tự động, manual step, human control và support interaction. Định nghĩa event name, correlation ID, reason code và dữ liệu cần thu thập.

Tiếp theo, giả sử trong 100 journey tạo service có 30 journey cần support, 75 manual step và 600 phút support effort. Sau khi cải tiến template, cohort tương đương có 12 journey cần support, 28 manual step và 240 phút support effort. Tính support rate, manual steps/journey và support effort/journey trước/sau; nêu guardrail cần kiểm tra để chắc rằng kết quả không đến từ abandonment hoặc chuyển effort sang operator.

Cuối cùng, phân loại 20 support case còn lại theo capability gap, documentation, access, policy và automation reliability. Chọn ba cải tiến có tác động cao nhất, xác định owner và chỉ số sẽ dùng để kiểm chứng kết quả sau rollout.

## Kết luận

Theo dõi số bước thủ công và nhu cầu hỗ trợ còn lại giúp đánh giá IDP từ góc nhìn công việc developer thực sự hoàn thành. Cần định nghĩa rõ journey, phân biệt manual step với human control, đo support case cùng active effort và waiting time, đồng thời liên kết event từ portal, workflow và helpdesk. Khi dữ liệu được chuẩn hóa theo cohort, có baseline và đi kèm guardrail về chất lượng, đội nền tảng có thể tìm đúng điểm ma sát, giảm rework và chuyển các câu hỏi lặp lại thành cải tiến cho template, policy, documentation và automation.
