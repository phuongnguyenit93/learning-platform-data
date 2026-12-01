# Giới thiệu khả năng qua trường hợp sử dụng thực tế và phản hồi trực tiếp

## 1. Vì sao giới thiệu IDP bằng công việc thực tế?

Một **Internal Developer Platform (IDP)** là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Platform có thể cung cấp service catalog, project templates, self-service APIs, runtime profiles, policy guardrails, deployment workflows, observability và hỗ trợ vận hành. Tuy nhiên, danh sách capability dài không tự giúp developer hiểu khi nào nên dùng, giải quyết được việc gì và bắt đầu từ đâu.

Developer thường không tìm một “nền tảng” theo nghĩa kiến trúc. Họ cần hoàn thành một công việc cụ thể: tạo API service mới, thêm database, triển khai worker, xin môi trường preview, điều tra deployment fail hoặc chuyển workload sang runtime profile được hỗ trợ. Nếu giới thiệu IDP bằng tên module, sơ đồ hệ thống và danh sách tính năng, người nghe phải tự suy ra cách áp dụng vào công việc của họ.

Cách giới thiệu hiệu quả bắt đầu từ một tình huống có thật, cho thấy developer đang gặp trở ngại nào, dùng capability nào để giải quyết, kết quả được xác minh ra sao và khi nào cần hỗ trợ. Sau phần trình diễn, hãy để người dùng tự thử và phản hồi trực tiếp. Phản hồi phải quay lại backlog sản phẩm với owner, ưu tiên và trạng thái xử lý rõ ràng.

**Adoption không phải là khiến mọi người biết portal tồn tại. Adoption là giúp họ hoàn thành công việc có giá trị qua IDP, hiểu giới hạn của golden path và tin tưởng kết quả mà platform cung cấp.**

### Kết quả học tập

Sau bài học, bạn có thể:

1. Xác định persona, job-to-be-done và trở ngại của từng nhóm developer.
2. Chuyển capability của IDP thành use case và câu chuyện có kết quả kiểm chứng.
3. Thiết kế demo theo hành trình end-to-end thay vì đọc danh sách tính năng.
4. Tạo sandbox để người tham gia tự thao tác an toàn.
5. Thu phản hồi trực tiếp bằng phỏng vấn, quan sát và task-based testing.
6. Phân loại feedback, tìm nguyên nhân gốc và chuyển thành backlog có owner.
7. Đo adoption qua task success, repeat usage và outcome ở cấp nhóm.
8. Tổ chức pilot, champion network, onboarding và rollout theo giai đoạn.

## 2. Bắt đầu từ persona và job-to-be-done

Không phải mọi người dùng IDP đều có cùng nhu cầu. Developer mới tạo service, service owner vận hành production và platform engineer quản lý capability sẽ đánh giá sản phẩm qua các công việc khác nhau.

| Persona | Công việc cần hoàn thành | Trở ngại thường gặp | Giá trị IDP cần chứng minh |
| --- | --- | --- | --- |
| Developer mới | Tạo service và deploy lần đầu | Không biết template, quyền, quy trình | Một đường đi rõ ràng từ scaffold tới endpoint |
| Developer đã có service | Thêm database, queue hoặc profile | Ticket, cấu hình thủ công, chờ approval | Self-service có policy và trạng thái minh bạch |
| Service Owner | Theo dõi ownership, dependency, lifecycle | Metadata phân tán, khó tìm owner | Catalog và lifecycle information đáng tin |
| On-call Engineer | Điều tra deploy/provisioning failure | Thiếu operation history và runbook | Một nơi xem trạng thái, evidence và next action |
| Team Lead | Chuẩn hóa cách tạo và vận hành service | Mỗi repository một cách làm | Golden path linh hoạt và policy nhất quán |
| Security/Compliance | Kiểm soát policy và exception | Review thủ công, thiếu provenance | Guardrails tự động và audit có thể truy vết |
| Platform Engineer | Phát triển capability và hỗ trợ consumers | Lặp lại ticket, thiếu feedback | Metrics và feedback để ưu tiên cải tiến |

### Job-to-be-done statement

Viết nhu cầu dưới dạng:

**Khi [bối cảnh], tôi muốn [công việc], để [kết quả]. Tôi biết thành công khi [bằng chứng].**

Ví dụ:

**Khi team cần tạo một API service cho feature mới, tôi muốn bắt đầu từ template được hỗ trợ và tự cấp database dev, để có endpoint chạy được trong ngày. Tôi biết thành công khi pipeline xanh, service có owner trong catalog và endpoint qua smoke test.**

Statement này giúp chọn demo và acceptance criteria. Nó cũng ngăn buổi giới thiệu trôi sang capability không liên quan.

## 3. Map capability thành use case có kết quả

Một capability chỉ có ý nghĩa khi người dùng thấy nó giải quyết bước nào trong công việc.

| Capability | Use case | Bằng chứng kết quả |
| --- | --- | --- |
| Service catalog | Tìm owner, dependency và runbook của service | Người dùng tìm đúng service và escalation path |
| Project template | Tạo service mới theo chuẩn | Repository, CI và metadata được tạo đúng |
| Self-service API | Cấp database hoặc queue | Operation có resource ID và trạng thái verified |
| Runtime profile | Chọn cấu hình workload được hỗ trợ | Workload chạy với profile/version quan sát được |
| Policy guardrails | Kiểm tra ownership, quota, security | Request hợp lệ được thông qua; request sai có reason code |
| Deployment workflow | Build và deploy service | Deployment đạt health gate |
| Observability integration | Tìm logs, metrics, traces | Người dùng xác định được health và failure reason |
| Lifecycle management | Deprecate hoặc retire service | Owner, dependency và cleanup plan rõ |

### Capability-to-outcome chain

Mỗi demo nên chỉ ra chuỗi:

1. User intent.
2. Capability được chọn.
3. Platform action.
4. Guardrail/validation.
5. Resource hoặc state được tạo.
6. Evidence xác minh.
7. Outcome đối với developer.

Ví dụ, “có API provision database” chưa đủ. Hãy chứng minh request được validate theo quota, operation có thể theo dõi, provider resource được tạo, endpoint/secret reference được trả về và service owner biết bước tiếp theo.

## 4. Chọn use case theo tần suất và giá trị

Không nên bắt đầu bằng use case hiếm hoặc nhiều dependency nhất chỉ vì nó gây ấn tượng.

### Tiêu chí chọn

- **Frequency:** công việc xảy ra thường xuyên đến đâu?
- **Pain:** hiện tại có nhiều chờ đợi, handoff hoặc lỗi không?
- **Value:** hoàn thành nhanh hơn có tạo lợi ích rõ không?
- **Representativeness:** use case có đại diện nhóm người dùng mục tiêu không?
- **Readiness:** template, provider và documentation đã đủ ổn định chưa?
- **Risk:** demo có thể tạo resource tốn tiền hoặc chạm production không?
- **Verifiability:** có thể chứng minh kết quả trong thời lượng buổi giới thiệu không?

Một service stateless mới với template chuẩn thường là điểm khởi đầu tốt: tạo repository, đăng ký owner và metadata, chạy CI, deploy lên môi trường dev, kiểm tra health và tìm service trong catalog. Sau đó có thể mở rộng sang database, queue, secret binding, preview environment và production readiness.

## 5. Viết câu chuyện demo theo trước và sau

Một demo dễ hiểu có cấu trúc câu chuyện, không chỉ là thao tác trên màn hình.

### Trước khi có golden path

Mô tả tình trạng hiện tại bằng dữ kiện:
- Developer tìm nhiều tài liệu.
- Tạo repository và pipeline bằng nhiều bước thủ công.
- Xin quyền hoặc tài nguyên qua nhiều ticket.
- Không biết request đang chờ ai.
- Metadata và owner được nhập ở nhiều nơi.
- Khi deploy lỗi, phải hỏi platform team để tìm log.

Không phóng đại nỗi đau. Dùng interview, ticket category hoặc thời gian workflow đã đo được; không dựng một quy trình giả định rồi tuyên bố đó là trải nghiệm của tất cả team.

### Sau khi dùng IDP

Cho thấy từng thay đổi:
- Một form/CLI/API thống nhất tạo request.
- Template tạo repository và CI baseline.
- Policy kiểm tra owner, quota và environment.
- Operation page hiển thị từng step.
- Resource được trả về với reference rõ.
- Deployment được xác minh bằng health check.
- Catalog lưu owner, dependency và runbook.

Câu chuyện nên theo trình tự: **Bối cảnh → trở ngại → thao tác trên IDP → guardrail → kết quả → bằng chứng → bước tiếp theo.**

## 6. Demo end-to-end: tạo một API service mới

### Mục tiêu

Người tham gia thấy một developer có thể tạo service theo golden path và hiểu các bước platform thực hiện.

### Chuẩn bị

- Một template đã được kiểm thử.
- Sandbox account/project.
- Repository provider và CI credentials riêng.
- Quota đủ cho workload nhỏ.
- Runtime namespace dành cho demo.
- Sample service đơn giản có smoke test.
- Catalog và operation view hoạt động.
- Cleanup plan có tag theo demo run.

### Kịch bản trình diễn

1. Developer chọn “Create service”.
2. Nhập tên service, team owner, domain và runtime profile.
3. Preview hiển thị repository, resource và policy sẽ được tạo.
4. Submit tạo operation ID.
5. Người trình bày mở operation timeline.
6. Template tạo repository và CI baseline.
7. Catalog record được đăng ký.
8. Pipeline build image.
9. Workload deploy vào dev namespace.
10. Health check pass và catalog hiển thị service.

### Bằng chứng cần chỉ ra

- Repository tồn tại và có đúng owner.
- CI pipeline chạy được.
- Resource references gắn đúng service.
- Runtime profile version đúng.
- Deployment có observed status.
- Endpoint qua smoke test.
- Operation history có kết quả và timestamps.

Không nói “hoàn tất trong vài phút” nếu chưa đo qua nhiều lần chạy hoặc môi trường demo khác với production. Nêu rõ phần nào là demo sandbox, phần nào tương đương production.

## 7. Demo use case thứ hai: thêm database an toàn

Sau khi người nghe hiểu service creation, trình diễn một thay đổi thường gặp của service đã tồn tại.

### Kịch bản

1. Service Owner mở component trong catalog.
2. Chọn capability “Add database”.
3. Chọn database class và environment.
4. Preview hiển thị quota, policy và estimated resource class.
5. Request được submit và có operation ID.
6. Platform provision database qua provider adapter.
7. Workload identity được bind.
8. Secret manager tạo reference.
9. Platform cập nhật service dependency graph.
10. Service Owner xác minh connection qua smoke test.

### Điểm cần giải thích

- Credential value không xuất hiện trong portal/log.
- Policy ngăn chọn class hoặc region không được phép.
- Operation timeout không có nghĩa resource chưa được tạo.
- Resource ID và status lấy từ provider/controller evidence.
- Owner có thể xem quota, cost owner và lifecycle.
- Cleanup/deletion có approval và retention policy.

Demo này giúp người dùng hiểu self-service vẫn có governance và traceability.

## 8. Demo failure path để xây dựng niềm tin

Một buổi giới thiệu chỉ có happy path có thể khiến developer nghĩ platform che giấu lỗi. Hãy trình diễn một lỗi đã chuẩn bị trong sandbox và cách tìm hướng xử lý.

### Ví dụ: policy từ chối request

1. Chọn một runtime profile không được phép ở environment đó.
2. Submit request.
3. Platform trả reason code **PROFILE_NOT_ALLOWED**.
4. Operation không tạo resource.
5. Portal chỉ ra policy/documentation liên quan.
6. Developer đổi sang profile được hỗ trợ và thử lại.

### Ví dụ: provider timeout

1. Sandbox simulator nhận request provision.
2. Provider mô phỏng commit thành công nhưng response bị mất.
3. Operation chuyển **UNKNOWN** hoặc **RECONCILING**.
4. Platform query provider bằng idempotency key.
5. Resource được tìm thấy và liên kết lại với operation.
6. Workflow tiếp tục mà không tạo database thứ hai.

Chỉ trình diễn failure path đã được kiểm thử. Không tạo lỗi tùy tiện trên production để làm demo sinh động.

## 9. Demo phải giải thích guardrail và đường thoát

Golden path là lộ trình được khuyến nghị, không phải một hộp đen bắt buộc mọi service phải dùng giống nhau.

Người dùng cần biết:
- Capability hỗ trợ những loại workload nào.
- Field nào được phép override.
- Policy nào không thể override.
- Khi nào cần exception.
- Ai là owner của capability.
- Cách xem operation state và evidence.
- Cách retry, cancel hoặc yêu cầu recovery.
- Cách chuyển từ template/profile cũ sang version mới.
- Cách deprecate hoặc retire resource.

Nếu một workload có yêu cầu đặc biệt, portal cần chỉ ra giới hạn và đường hỗ trợ. Không nên hứa “mọi thứ đều self-service” khi provider hoặc policy chưa hỗ trợ.

## 10. Chọn hình thức giới thiệu theo nhóm người dùng

Một buổi demo chung không nhất thiết phù hợp mọi persona.

| Hình thức | Đối tượng | Nội dung |
| --- | --- | --- |
| Live demo 15-20 phút | Developer mới | Tạo service và deploy lần đầu |
| Hands-on lab 45-90 phút | Team sắp onboard | Tự tạo service trong sandbox |
| Service Owner clinic | Owner/Tech Lead | Catalog, dependency, lifecycle và runtime profile |
| Platform deep dive | Platform/DevOps engineer | API, controllers, policy và troubleshooting |
| Security walkthrough | Security/Compliance | Guardrails, audit, exception và provenance |
| Office hours | Người đã dùng | Hỗ trợ tình huống thật và thu feedback |
| Recorded walkthrough | Người không dự được | Xem lại flow chuẩn và link tài liệu |

Cần công bố trước prerequisites, quyền cần thiết, thời lượng và kết quả mong đợi. Ghi hình demo không thay thế tài liệu cập nhật và hands-on support.

## 11. Chuẩn bị môi trường sandbox có thể tự phục vụ

Người tham gia học tốt hơn khi tự thao tác. Sandbox phải dễ reset, có giới hạn và tách khỏi production.

### Yêu cầu sandbox

- Tenant/project riêng cho workshop.
- Synthetic data, không dùng dữ liệu thật.
- Credentials riêng, quyền tối thiểu.
- Quota và budget giới hạn.
- Resource tag theo workshop/participant cohort.
- TTL/expiry và cleanup policy.
- Network egress được kiểm soát.
- Logs không chứa secrets.
- Có thể reset về baseline.
- Có hướng dẫn khi resource cleanup thất bại.

### Sandbox lifecycle

~~~mermaid
flowchart TD
    A[Register participant cohort] --> B[Create isolated sandbox]
    B --> C[Apply quota and access policy]
    C --> D[Run hands-on task]
    D --> E[Collect task feedback]
    E --> F[Export safe learning evidence]
    F --> G[Expire sandbox]
    G --> H[Verify cleanup]
~~~

Không cho người tham gia dùng production cloud credentials hoặc namespace có workload thật. Nếu workshop dùng resource tính phí, thông báo giới hạn và cleanup owner trước khi bắt đầu.

## 12. Thiết kế hands-on lab theo task

Một lab tốt cho phép người học hoàn thành một outcome, không chỉ làm theo click path.

### Ví dụ lab: tạo và deploy service

**Mục tiêu:** tạo một service nhỏ từ template và xác minh endpoint.

**Bài tập:**
1. Tìm template phù hợp trong catalog.
2. Tạo service với owner và domain đúng.
3. Đọc preview và xác nhận policy.
4. Theo dõi operation.
5. Kiểm tra repository và CI.
6. Deploy lên sandbox.
7. Xem service trong catalog.
8. Tìm dashboard/log liên quan.
9. Thực hiện một thay đổi nhỏ và redeploy.

**Definition of done:**
- Service có stable identity.
- Owner được ghi đúng.
- CI pass.
- Runtime observed state healthy.
- Smoke test pass.
- Developer biết tìm runbook và support channel.

Cung cấp mục tiêu và gợi ý, để người học tự tìm capability. Nếu mọi bước đều là “click nút thứ ba”, lab chỉ kiểm tra khả năng làm theo hướng dẫn, không chứng minh portal dễ khám phá.

## 13. Thu phản hồi trực tiếp trong lúc người dùng thực hiện task

Đừng chỉ hỏi “Bạn có thích platform không?”. Hãy quan sát người dùng có hoàn thành công việc không, họ dừng ở đâu và họ kỳ vọng điều gì.

### Phương pháp

- **Task observation:** quan sát người dùng thực hiện một task, ghi điểm mắc kẹt.
- **Think-aloud:** mời người tham gia nói điều họ đang tìm hoặc chưa hiểu.
- **Short interview:** hỏi về mục tiêu, workaround và kết quả.
- **Survey:** thu cảm nhận sau khi hoàn tất task.
- **Office hours:** xử lý câu hỏi thật từ team đang onboarding.
- **Support review:** phân loại ticket theo capability và reason code.
- **Usage review:** xem aggregate funnel và error telemetry.

Xin sự đồng ý trước khi ghi âm/ghi hình. Không ghi màn hình hoặc thao tác cá nhân mặc định. Ghi lại vấn đề theo task/capability và bỏ dữ liệu nhận diện không cần thiết.

## 14. Câu hỏi feedback nên trung lập và cụ thể

Câu hỏi dẫn dắt như “Bạn thấy portal mới nhanh hơn chứ?” dễ tạo câu trả lời chiều lòng người tổ chức.

### Câu hỏi tốt

- Bạn đang cố hoàn thành công việc gì?
- Trước buổi này bạn thường làm việc đó bằng cách nào?
- Bước nào dễ hiểu nhất?
- Ở đâu bạn không chắc nên làm gì tiếp?
- Bạn mong đợi điều gì sau khi bấm submit?
- Thông tin nào còn thiếu để bạn tự tin tiếp tục?
- Nếu không có người hướng dẫn, bạn sẽ tìm trợ giúp ở đâu?
- Phần nào của workflow chưa phù hợp với service của bạn?
- Bạn có gặp workaround nào mà platform chưa hỗ trợ?
- Điều gì khiến bạn chưa muốn dùng flow này cho production?

### Câu hỏi tránh

- Bạn có đồng ý rằng IDP giúp tiết kiệm thời gian không?
- Bạn có thấy team platform làm rất tốt không?
- Bạn có thể dùng platform cho mọi service không?
- Ai trong team của bạn không chịu dùng portal?

Feedback nên khám phá thực tế, không tìm lời xác nhận cho giả thuyết của platform team.

## 15. Phân biệt lời khen, nhu cầu và usability issue

Một nhận xét có thể thuộc nhiều loại khác nhau.

| Loại feedback | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Usability issue | Không biết owner field cần team ID hay tên hiển thị | Sửa label/help text/validation |
| Missing capability | Cần tạo queue nhưng portal chỉ hỗ trợ database | Đánh giá nhu cầu và roadmap |
| Reliability issue | Operation đứng ở pending dù provider đã xong | Điều tra state/reconciliation |
| Documentation gap | Không biết cách request exception | Bổ sung hướng dẫn và link |
| Policy friction | Request bị deny nhưng reason code mơ hồ | Cải thiện explanation/remediation |
| Workflow mismatch | Template không hỗ trợ worker dài hạn | Bổ sung profile/use case |
| Training need | Chưa biết đọc deployment status | Lab/guide ngắn |
| Preference | Muốn dùng CLI thay vì portal | Đánh giá channel/API consistency |
| Out-of-scope request | Capability không phù hợp định hướng | Giải thích boundary và alternative |

Không biến mọi feedback thành feature request. Nhiều vấn đề được giải quyết bằng docs, error message, ownership hoặc reliability fix.

## 16. Ghi feedback thành evidence có thể hành động

Một feedback record nên đủ chi tiết để người khác hiểu vấn đề mà không cần nhớ cuộc trò chuyện.

### Feedback record minh họa

~~~yaml
feedbackId: fb-2026-041
source: hands-on-lab
persona: developer
task: create-service-from-template
capability: project-template
observation:
  issue: owner-field-ambiguous
  step: submit-preview
  impact: participant selected wrong team identifier
severity: medium
frequency: observed-in-4-of-8-sessions
suggestedOutcome: clarify accepted owner reference and validation
ownerRef: group:default/developer-experience
status: TRIAGED
~~~

Không ghi tên người tham gia hoặc trích nguyên văn nhận xét nếu không cần. Với feedback nhạy cảm, lưu ở hệ thống nghiên cứu có quyền hẹp và chỉ đưa insight đã tổng hợp vào product backlog.

### Evidence nên có

- Persona/cohort.
- Task và capability.
- Step xảy ra.
- Expected vs actual behavior.
- Severity và frequency.
- Workaround hiện tại.
- Ảnh hưởng tới outcome.
- Owner xử lý.
- Link tới issue hoặc product decision.

## 17. Từ feedback tới backlog: đóng vòng lặp

Thu feedback mà không phản hồi lại khiến người dùng ngừng tham gia. Mỗi insight cần được triage và cập nhật trạng thái.

~~~mermaid
flowchart TD
    A[Collect feedback] --> B[Normalize and remove identifiers]
    B --> C[Group by capability and problem]
    C --> D[Validate with telemetry or more users]
    D --> E[Prioritize impact and effort]
    E --> F[Assign product owner]
    F --> G[Build docs, fix or capability]
    G --> H[Verify with affected cohort]
    H --> I[Communicate what changed]
    I --> A
~~~

### Triage cadence

- Hằng tuần: reliability/usability blocker và issue nghiêm trọng.
- Hai tuần một lần: nhóm feedback theo capability và roadmap.
- Hằng tháng: review adoption funnel, repeat usage và satisfaction.
- Mỗi quý: kiểm tra mục tiêu, cohort, metric và chiến lược rollout.

Cadence cần phù hợp quy mô platform. Quan trọng là feedback không biến thành backlog không owner.

## 18. Ưu tiên feedback bằng impact, frequency và effort

Một yêu cầu được nói to không nhất thiết là nhu cầu lớn nhất.

### Khung ưu tiên

Có thể đánh giá:
- **Impact:** ảnh hưởng tới task completion, reliability, safety hoặc thời gian chờ.
- **Frequency:** số cohort/workflow gặp vấn đề.
- **Severity:** blocker hay friction nhỏ.
- **Confidence:** có bằng chứng từ observation/telemetry không?
- **Reach:** bao nhiêu service/team bị ảnh hưởng?
- **Effort/risk:** độ phức tạp và side effects.
- **Strategic fit:** có phù hợp capability direction không?

Ví dụ:
- Sửa reason code của policy deny có effort thấp và ảnh hưởng rộng.
- Hỗ trợ một provider đặc thù có effort lớn nhưng chỉ một consumer.
- Khắc phục operation bị treo có thể là ưu tiên cao dù ít người báo vì nó chặn production provisioning.

Dùng framework như RICE hoặc impact-effort để hỗ trợ thảo luận, không dùng điểm số giả chính xác thay cho product judgment.

## 19. Pilot với cohort có mục tiêu rõ

Pilot giúp kiểm tra giá trị trong công việc thật trước khi rollout rộng.

### Chọn pilot team

- Có use case phù hợp capability đang ổn định.
- Có service owner tham gia.
- Có workload đại diện nhưng không tạo rủi ro quá lớn.
- Sẵn sàng cung cấp feedback.
- Có thể đo baseline và outcome.
- Có support path trong pilot window.

Tránh chỉ chọn team đã quen platform hoặc có quan hệ gần với Platform Team. Pilot cần cả nhóm có kinh nghiệm khác nhau để phát hiện assumption sai.

### Pilot charter

- Mục tiêu và use case.
- Phạm vi service/environment.
- Thời gian và cohort.
- Success criteria và guardrail metrics.
- Người hỗ trợ và escalation.
- Feedback method.
- Exit/rollback condition.
- Quyết định sau pilot: expand, iterate hoặc stop.

## 20. Đo baseline trước và sau pilot

Không thể chứng minh cải thiện nếu không biết trạng thái ban đầu.

### Baseline có thể gồm

- Median/p90 thời gian tạo service.
- Tỷ lệ operation cần manual handoff.
- Provisioning failure theo step.
- Thời gian từ scaffold đến first deployment.
- Số lần sửa template output trước deploy.
- Số support ticket theo capability.
- Mức hài lòng task-specific.
- Reliability/security guardrails.

So sánh các cohort tương đương về workload type, criticality và provider. Nếu quy trình cũ không có telemetry, có thể dùng sample observation/interview với phương pháp rõ ràng; không bịa số baseline.

### Success criteria

Ví dụ pilot:
- Phần lớn participant hoàn tất task chính mà không cần operator can thiệp.
- Không phát sinh security/policy regression.
- Provisioning time cải thiện so với baseline đã đo.
- Owner hiểu cách theo dõi operation và tìm support.
- Không có orphan resources sau cleanup.
- Feedback blocker có owner và kế hoạch xử lý.

Đặt ngưỡng theo dữ liệu và risk, không sao chép con số chung cho mọi tổ chức.

## 21. Champion network và peer learning

Developer champion là người trong team giúp đồng nghiệp hiểu use case, thử capability và phản hồi trải nghiệm. Họ không phải đội bán hàng hoặc người chịu trách nhiệm ép adoption.

### Vai trò champion

- Chia sẻ use case thật trong team.
- Tham gia pilot và lab.
- Hướng dẫn cách tìm docs/runbook.
- Phản hồi friction có evidence.
- Giúp phân biệt platform issue với application issue.
- Kết nối service owner với platform capability owner.

### Guardrails

- Thời gian tham gia được team lead thống nhất.
- Không gán trách nhiệm hỗ trợ 24/7 cho champion.
- Không dùng số lượt hướng dẫn để xếp hạng.
- Cung cấp tài liệu và escalation path.
- Có nhiều champion để tránh phụ thuộc một người.
- Thay đổi champion khi workload hoặc vai trò thay đổi.

## 22. Documentation phải theo task và có next action

Tài liệu tốt giúp developer tiếp tục sau buổi demo.

### Bộ tài liệu cho mỗi use case

- Khi nào nên dùng.
- Prerequisites và permissions.
- Input/field definitions.
- Step-by-step quickstart.
- Expected output và verification.
- Common failure/reason codes.
- Troubleshooting và recovery.
- Security/cost considerations.
- Owner và support channel.
- Link tới API/CLI reference.
- Version/last-reviewed date.

Hành trình tài liệu nên đi theo: **Discover → Choose → Try → Verify → Operate → Recover → Retire.**

Mỗi trang cần link bước tiếp theo. Không để quickstart kết thúc ngay sau lệnh deploy mà thiếu cách xác minh health, tìm logs hoặc xử lý failure.

## 23. Onboarding theo thời điểm cần dùng

Không nên yêu cầu mọi developer học toàn bộ IDP trong một khóa dài.

### Progressive onboarding

- **Discover:** giới thiệu capability liên quan tới task hiện tại.
- **First success:** hướng dẫn tạo service hoặc dùng capability đầu tiên.
- **Operate:** chỉ cách xem status, logs, owner và runbook.
- **Extend:** thêm database, queue, identity hoặc environment.
- **Maintain:** upgrade profile, xử lý drift và lifecycle.
- **Recover:** đọc operation history, retry, rollback hoặc yêu cầu support.

Portal có thể hiển thị contextual help và recommended next step dựa trên resource lifecycle. Tránh thu thập hành vi cá nhân quá mức để cá nhân hóa onboarding.

## 24. Xử lý phản đối và lý do chưa adoption

Không phải mọi trường hợp không dùng IDP đều do thiếu nhận thức.

| Lý do | Câu hỏi cần tìm hiểu | Phản hồi phù hợp |
| --- | --- | --- |
| Golden path không phù hợp | Workload khác ở điểm nào? | Xác định extension point hoặc gap |
| Thiếu quyền | Policy/approval nào đang chặn? | Làm rõ owner và request path |
| Không tin reliability | Lỗi gần đây và recovery ra sao? | Chứng minh SLO, status và incident fix |
| Workflow chậm | Chậm ở step/provider nào? | Dùng operation evidence để tối ưu |
| Docs khó hiểu | Người dùng dừng ở trang nào? | Task-test và sửa nội dung |
| CLI/API preference | Portal thiếu capability nào? | Cung cấp interface nhất quán qua API |
| Migration cost cao | Service hiện tại có dependency nào? | Tạo migration path theo cohort |
| Lo ngại lock-in | Resource/config có thể export không? | Giải thích contract, portability và exit path |
| Không có thời gian thử | Pilot có thể gắn vào công việc thật nào? | Lab ngắn theo task hiện tại |

Không gọi team là “resistant” trước khi kiểm tra chất lượng capability, policy, support và migration cost.

## 25. Adoption funnel và metric phù hợp

Adoption cần được đo theo hành trình, không chỉ theo lượt truy cập portal.

### Funnel gợi ý

1. Awareness: cohort mục tiêu biết capability tồn tại.
2. Discovery: tìm được capability đúng cho task.
3. First attempt: bắt đầu operation hợp lệ.
4. First success: hoàn thành và xác minh outcome.
5. Repeat usage: dùng lại khi có nhu cầu tương tự.
6. Expansion: dùng thêm capability phù hợp.
7. Advocacy: chia sẻ use case/feedback tự nguyện.

### Metrics

| Metric | Câu hỏi |
| --- | --- |
| Eligible service coverage | Bao nhiêu service có thể dùng capability? |
| Discovery-to-start rate | Người tìm thấy capability có bắt đầu task không? |
| First-task success | Người dùng mới có hoàn thành task không? |
| Time to first value | Bao lâu tới outcome đầu tiên? |
| Repeat usage | Capability có hữu ích qua nhiều lần không? |
| Manual handoff rate | Còn phải nhờ operator ở bước nào? |
| Support demand | Những vấn đề nào tạo nhiều yêu cầu hỗ trợ? |
| Golden path conformance | Workload có đạt profile/policy cần thiết không? |
| Satisfaction/task confidence | Người dùng có tin tưởng kết quả không? |

Đo theo capability, service/team cohort đủ lớn và tuân thủ privacy policy. Không lập bảng xếp hạng cá nhân theo số lần dùng portal, deploy hoặc operation.

## 26. Không tối ưu vanity metrics

Một số số liệu trông có vẻ tích cực nhưng không chứng minh adoption có giá trị.

| Vanity metric | Vì sao chưa đủ | Metric/outcome thay thế |
| --- | --- | --- |
| Portal page views | Có thể chỉ là người tìm docs | Discovery-to-task success |
| Số login | Không cho biết hoàn thành công việc | First-task success |
| Số template được publish | Có thể không có consumer | Eligible adoption và repeat usage |
| Số workshop attendees | Không chứng minh áp dụng | Task completion sau workshop |
| Số API calls | Có thể là retry hoặc lỗi | Successful operations và outcome |
| Số service được tạo | Có thể là thử nghiệm hoặc duplicate | Verified service và active ownership |
| Số champion | Không chứng minh hỗ trợ hiệu quả | Feedback resolution và peer learning |

Luôn ghép adoption metric với reliability, security, cost và developer satisfaction. Nếu adoption tăng nhưng incident hoặc manual recovery tăng mạnh, cần điều tra trước khi mở rộng.

## 27. Feedback loop và privacy

Feedback trực tiếp có thể chứa tên, email, repository, incident hoặc dữ liệu nghiệp vụ. Cần bảo vệ người tham gia.

### Nguyên tắc

- Thông báo mục đích và cách dùng feedback.
- Không ghi âm/ghi hình nếu chưa có sự đồng ý.
- Ghi task observation ở mức cần thiết.
- Tách contact detail khỏi insight tổng hợp.
- Redact tên, email, token và payload.
- Không đưa feedback vào performance review.
- Survey tự nguyện và công bố audience.
- Giới hạn retention của raw notes.
- Chỉ chia sẻ insight theo cohort phù hợp.

Người tham gia cần biết phản hồi có thể được dùng để cải thiện sản phẩm và có thể được trích dẫn ẩn danh như thế nào. Không hứa ẩn danh tuyệt đối nếu bối cảnh hoặc câu trích dẫn có thể nhận ra người nói.

## 28. Enablement cho Platform Team và support team

Adoption không chỉ là việc của developer. Người hỗ trợ cần hiểu capability, boundary và recovery.

### Nội dung enablement nội bộ

- Product vision và target personas.
- Capability catalog và supported use cases.
- Golden paths và exception policy.
- Operation state/reason codes.
- Provider dependency và known limitations.
- Escalation matrix.
- Incident/runbook links.
- Feedback triage process.
- Release notes và deprecation policy.

Support team cần biết khi nào hướng dẫn developer, khi nào chuyển tới capability owner và khi nào mở incident. Nếu mỗi câu hỏi đều chuyển cho một engineer cụ thể, IDP chưa giảm được support dependency.

## 29. Rollout communication theo giai đoạn

Một thông báo “IDP đã ra mắt” không đủ để thay đổi workflow.

### Communication plan

- **Before pilot:** mục tiêu, cohort, prerequisites, support và feedback channel.
- **During pilot:** known issues, office hours, release notes và status.
- **Before expansion:** kết quả pilot, thay đổi đã làm và điều kiện rollout.
- **General availability:** quickstart, demo recording, ownership và support.
- **After launch:** success stories, known limitations, roadmap và feedback response.

Thông điệp cần nói rõ:
- Capability nào đã available.
- Ai có thể dùng.
- Use case nào được hỗ trợ.
- Prerequisites/limitations.
- Cách bắt đầu.
- Cách tìm trợ giúp.
- Data nào được đo và mục đích đo.

Không hứa timeline hoặc capability chưa được release.

## 30. Product release notes và feedback response

Khi một vấn đề được phản hồi, hãy đóng vòng lặp bằng thông tin dễ tìm.

### Feedback status

- **RECEIVED:** đã nhận.
- **TRIAGED:** đã phân loại và xác định owner.
- **PLANNED:** có kế hoạch xử lý.
- **IN_PROGRESS:** đang thực hiện.
- **SHIPPED:** thay đổi đã phát hành.
- **VERIFIED:** đã kiểm tra với use case/cohort liên quan.
- **DECLINED:** không thực hiện, kèm lý do.
- **DUPLICATE:** gộp với issue hiện có.

### Response pattern

**Bạn đã phản ánh [vấn đề trong task/capability]. Chúng tôi xác nhận [tác động]. Thay đổi [mô tả] đã được phát hành ở [version/date]. Bạn có thể thử lại theo [link/hướng dẫn]. Nếu vấn đề còn xảy ra, gửi [evidence tối thiểu] qua [support path].**

Nếu chưa thể xử lý, giải thích boundary, workaround và khi nào review lại. Không im lặng đóng feedback.

## 31. Case study: giới thiệu IDP cho team Checkout

**Bối cảnh:** Team Checkout cần tạo một service xử lý order events. Họ đang dùng repository template cũ, tạo queue qua ticket và tự cấu hình deployment. Platform Team muốn giới thiệu project template, self-service queue provisioning, workload identity và runtime profile mới.

### Bước 1 — Hiểu công việc

Platform Product phỏng vấn service owner và hai developer. Họ xác định ba trở ngại: không biết template nào được hỗ trợ, không theo dõi được ticket queue provisioning và thiếu hướng dẫn cấu hình identity.

### Bước 2 — Chọn use case

Buổi giới thiệu dùng một worker service nhỏ:
- Tạo repository từ template worker.
- Đăng ký team owner.
- Xin queue trong sandbox.
- Bind workload identity.
- Deploy consumer.
- Xem queue lag và logs.
- Kiểm tra catalog dependency.

### Bước 3 — Chuẩn bị pilot

Tạo sandbox riêng, quota nhỏ và queue có TTL. Chuẩn bị sample event và smoke test. Ghi baseline về thời gian từ request đến consumer hoạt động từ các lần thử trước; không dùng số liệu cá nhân.

### Bước 4 — Live demo và hands-on

Platform Engineer trình diễn happy path, sau đó cho developer tự tạo worker. Một request thiếu owner bị policy từ chối với reason code rõ. Người học sửa input và tiếp tục. Họ tự tìm operation history và dashboard.

### Bước 5 — Thu feedback

Người tham gia cho biết owner field khó hiểu và operation page không phân biệt queue đang provisioning với queue đã sẵn sàng. Observation ghi hai issue theo capability, không gắn vào bảng đánh giá người tham gia.

### Bước 6 — Triage và cải tiến

- Developer Experience sửa help text/validation của owner field.
- Workflow Team thêm trạng thái **WAITING_FOR_PROVIDER** và observed evidence.
- Documentation Team bổ sung worker quickstart và queue troubleshooting.
- Service Owner xác nhận lại flow trong buổi lab tiếp theo.

### Bước 7 — Đánh giá pilot

Team kiểm tra first-task success, manual handoff, provisioning time và queue consumer health. Chỉ mở rộng sang team tiếp theo khi blocker được xử lý, resource cleanup đúng và support owner sẵn sàng.

### Bước 8 — Chia sẻ kết quả

Platform Team công bố use case, giới hạn, quickstart và các cải tiến từ feedback. Không tuyên bố toàn tổ chức đã adopt chỉ vì một team pilot thành công.

## 32. Anti-pattern khi giới thiệu capability và thu feedback

| Anti-pattern | Hậu quả | Cách làm phù hợp |
| --- | --- | --- |
| Đọc danh sách tính năng | Người nghe không thấy giá trị | Dẫn dắt bằng job-to-be-done |
| Chỉ demo happy path | Che giới hạn và recovery | Demo failure path đã kiểm thử |
| Dùng production làm sandbox | Tạo rủi ro và resource thật | Isolated sandbox có TTL |
| Demo theo click script quá cứng | Không kiểm tra khả năng khám phá | Hands-on task với outcome |
| Chỉ hỏi “có thích không?” | Feedback chung chung | Task observation và câu hỏi trung lập |
| Chỉ nghe champion thân thiết | Thiên lệch mẫu | Nhiều persona/cohort |
| Biến mọi feedback thành feature | Roadmap mất trọng tâm | Triage theo impact/evidence |
| Thu feedback nhưng không phản hồi | Mất niềm tin | Owner, status và response |
| Đo page views/login | Vanity adoption | First-task success/repeat usage |
| Ép team dùng golden path | Tạo workaround và resistance | Giải thích fit, exception và gap |
| Ghi hình mặc định | Xâm phạm riêng tư | Consent và data minimization |
| Hứa capability chưa có | Mất uy tín | Công bố scope và limitation |
| Mở rộng sau một demo tốt | Chưa chứng minh reliability | Pilot với guardrails |
| Dùng số hoạt động cá nhân | Biến adoption thành giám sát | Aggregate theo capability/team |

## 33. Checklist tổ chức giới thiệu và rollout adoption

### Trước buổi giới thiệu

- [ ] Xác định persona, job-to-be-done và pain point.
- [ ] Chọn use case có giá trị và readiness phù hợp.
- [ ] Viết demo narrative và success evidence.
- [ ] Chuẩn bị sandbox, quota, credentials và cleanup.
- [ ] Kiểm thử happy path và failure path.
- [ ] Chuẩn bị quickstart, runbook và support channel.
- [ ] Công bố mục tiêu, thời lượng, prerequisites và giới hạn.

### Trong buổi giới thiệu

- [ ] Bắt đầu từ công việc người dùng cần hoàn thành.
- [ ] Cho thấy capability, guardrail và operation state.
- [ ] Xác minh outcome bằng evidence.
- [ ] Cho người tham gia tự thao tác.
- [ ] Quan sát điểm mắc kẹt và hỏi câu trung lập.
- [ ] Xin consent nếu ghi âm/ghi hình.
- [ ] Không dùng production resource ngoài phạm vi cho phép.

### Sau buổi giới thiệu

- [ ] Tổng hợp feedback và loại thông tin nhận diện không cần thiết.
- [ ] Nhóm issue theo capability/reason code.
- [ ] Gán owner, priority và status.
- [ ] Phản hồi người tham gia về next step.
- [ ] Đo task success, manual handoff và reliability theo cohort.
- [ ] Cleanup sandbox và xác minh không còn resource mồ côi.
- [ ] Cập nhật docs, release notes và known limitations.

### Trước khi mở rộng rollout

- [ ] Pilot đạt success criteria đã định.
- [ ] Không có security/reliability regression chưa xử lý.
- [ ] Support/on-call ownership sẵn sàng.
- [ ] Known gaps có workaround hoặc roadmap rõ.
- [ ] Metrics và privacy controls hoạt động.
- [ ] Champion network có scope và thời gian phù hợp.
- [ ] Cohort tiếp theo có use case và capacity phù hợp.

### Câu hỏi tự luyện

1. Vì sao nên giới thiệu IDP qua job-to-be-done thay vì danh sách capability?
2. Một demo end-to-end cần bằng chứng nào để chứng minh outcome?
3. Khi nào nên trình diễn failure path?
4. Sandbox cần những guardrail gì?
5. Task observation khác survey chung như thế nào?
6. Làm sao phân biệt usability issue với missing capability?
7. Feedback record cần dữ liệu gì để chuyển thành backlog?
8. Vì sao pilot cohort không nên chỉ gồm người đã thân thuộc với Platform Team?
9. Adoption funnel gồm những giai đoạn nào?
10. Vì sao page views và login không chứng minh adoption?
11. Champion network cần guardrail gì để không biến thành support team không chính thức?
12. Khi nào nên mở rộng rollout và khi nào nên tiếp tục iterate?

**Kết luận:** giới thiệu IDP hiệu quả bắt đầu từ công việc thật của developer, nối capability với outcome và chứng minh kết quả qua một demo có thể kiểm tra. Hãy cho người dùng tự thao tác trong sandbox, quan sát task thay vì suy đoán, thu feedback trung lập và chuyển insight thành backlog có owner. Pilot và rollout cần success criteria, guardrails, documentation, support và phản hồi lại người tham gia. Đo adoption bằng task success, repeat usage, reduced handoff và reliability ở cấp capability/team; không dùng lượt xem hoặc hoạt động cá nhân làm thước đo thành công. Khi developer thấy platform giải quyết công việc của họ và feedback tạo ra thay đổi cụ thể, adoption sẽ hình thành từ giá trị thực tế.
