# Hợp tác với nhóm dùng thử để xây phiên bản nền tảng tối thiểu

## 1. Vì sao cần đồng xây với nhóm dùng thử?

**Internal Developer Platform (IDP)** là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những **lộ trình chuẩn (golden paths)**. Một IDP có thể gồm service catalog, template, self-service APIs, workflow automation, policy guardrails, runtime provisioning, observability và hỗ trợ vận hành. Tuy nhiên, platform team không thể tự suy đoán đầy đủ cách các nhóm phát triển làm việc, những ngoại lệ họ phải xử lý và lý do họ chọn workaround hiện tại.

Nhóm dùng thử giúp kiểm tra những giả định đó trong công việc thật. Họ không chỉ kiểm thử giao diện hoặc báo lỗi; họ cùng platform team định nghĩa vấn đề, làm rõ journey, thử prototype, phản hồi về defaults và xác nhận liệu phiên bản tối thiểu có giúp hoàn thành công việc hay không.

Ví dụ, platform team dự định xây một template tạo HTTP service. Trong workshop, developers có thể phát hiện rằng khó khăn lớn nhất không phải tạo repo mà là xin workload identity, chờ namespace, cấu hình secrets và tìm đúng logs sau deployment. Nếu chỉ demo một template generator, nhóm đã tối ưu một bước trong khi journey vẫn bị đứt. Đồng xây giúp xác định MVP phải nối những bước nào để developer nhận được một service có thể sử dụng.

Bài **“Hợp tác với nhóm dùng thử để xây phiên bản nền tảng tối thiểu”** thuộc chương **Triển khai áp dụng** của module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Bài học tập trung vào quan hệ hợp tác giữa platform team và design partners, cách ra quyết định cùng nhau, xây MVP theo nhu cầu thực, tổ chức pilot và chuyển feedback thành cải tiến có thể kiểm chứng.

Sau bài học, người đọc có thể:

1. Phân biệt design partner, pilot user, stakeholder, capability owner và product decision maker.
2. Thiết lập working agreement, mục tiêu, quyền quyết định và cam kết thời gian.
3. Tổ chức workshop để hiểu workflow hiện tại và kiểm tra giả định.
4. Đồng thiết kế MVP có phạm vi, exclusions và definition of done rõ.
5. Chuyển nhu cầu developer thành backlog và acceptance criteria.
6. Dùng prototype để kiểm tra trải nghiệm trước khi đầu tư triển khai đầy đủ.
7. Xây dựng, thử nghiệm và vận hành MVP với nhóm dùng thử.
8. Thu thập feedback, xử lý bất đồng và quản lý thay đổi phạm vi.
9. Đo kết quả pilot và quyết định mở rộng, điều chỉnh hoặc dừng.

> **Nguyên tắc:** Design partners cùng chịu trách nhiệm khám phá và kiểm chứng vấn đề; platform team chịu trách nhiệm về kiến trúc, bảo mật, vận hành và chất lượng kỹ thuật. Hợp tác tốt cần quyền quyết định rõ, feedback trung thực và một kết quả có thể quan sát.

## 2. Design partner là ai và họ đóng góp điều gì?

Design partner là một team hoặc nhóm developer làm việc cùng platform team trong giai đoạn khám phá, thiết kế và kiểm chứng một capability. Họ đại diện cho công việc thực tế và tham gia đủ sâu để phản hồi dựa trên trải nghiệm, không chỉ đưa ra mong muốn chung.

### 2.1. Design partner khác pilot user như thế nào?

| Vai trò | Thời điểm tham gia | Đóng góp chính |
| --- | --- | --- |
| Stakeholder | Từ discovery đến governance | Mục tiêu, constraints, funding, risk |
| Design partner | Discovery và thiết kế | Workflow, pain, prototype feedback, trade-offs |
| Pilot user | Khi MVP đủ sẵn sàng | Dùng journey trong công việc thật, báo kết quả |
| Champion | Trong và sau pilot | Chia sẻ cách dùng, giúp đồng nghiệp, phản hồi |
| Capability owner | Xuyên suốt | API, integration, reliability của capability |
| Journey owner | Xuyên suốt | Outcome đầu cuối và developer experience |
| Platform product owner | Xuyên suốt | Scope, priority, roadmap và quyết định sản phẩm |

Một team có thể vừa là design partner vừa là pilot user, nhưng hai vai trò có kỳ vọng khác nhau. Design partner tham gia sớm khi solution còn thay đổi; pilot user cần một trải nghiệm đủ ổn định để hoàn thành công việc.

### 2.2. Chọn partner theo mức đại diện

Không chỉ chọn team thân thiết hoặc có quan hệ tốt với platform. Nên có:
- Một team có nhu cầu thường xuyên và pain rõ.
- Một team có workflow tương đối điển hình.
- Một team có profile kỹ thuật khác biệt nhưng vẫn nằm trong MVP scope.
- Developer ở các mức kinh nghiệm khác nhau.
- Một tech lead hiểu constraints và có thể bố trí thời gian.

### 2.3. Tránh chọn partner chỉ để xác nhận quyết định có sẵn

Nếu solution đã được quyết định trước và mọi feedback trái chiều đều bị bỏ qua, design partnership trở thành hoạt động lấy endorsement. Hãy nói rõ phần nào còn mở để cùng thiết kế và phần nào là constraint không thể thương lượng.

### 2.4. Không yêu cầu partner làm thay platform team

Partner chia sẻ workflow, kiểm tra prototype, thử journey và phản hồi. Họ không phải chịu trách nhiệm viết integration, vận hành production platform hoặc làm support cho các team khác trừ khi có thỏa thuận riêng.

## 3. Chọn nhóm dùng thử có khả năng hợp tác thực chất

Số lượng partner nhỏ thường giúp học sâu hơn, nhưng cohort phải đủ đại diện để tránh tối ưu cho một team duy nhất.

### 3.1. Tiêu chí lựa chọn

| Tiêu chí | Câu hỏi cần trả lời |
| --- | --- |
| Demand | Team có công việc phù hợp sắp diễn ra không? |
| Pain | Có vấn đề lặp lại và evidence không? |
| Representation | Workflow có đại diện cho nhóm mục tiêu không? |
| Availability | Có developer dành thời gian workshop và pilot không? |
| Ownership | Có tech lead và service owner tham gia không? |
| Safety | Có staging/test workload để thử an toàn không? |
| Feedback | Team có thể phản hồi cụ thể, kịp thời không? |
| Commitment | Manager/sponsor có bảo vệ thời gian tham gia không? |

### 3.2. Cân bằng sự đa dạng

Một pilot có thể gồm hai hoặc ba teams, nhưng đừng đưa quá nhiều runtime, cloud accounts và approval models vào MVP đầu tiên. Chọn khác biệt đủ để kiểm tra khả năng tái sử dụng, còn biến thể chưa hỗ trợ thì ghi rõ.

### 3.3. Đánh giá readiness của partner

Partner nên có:
- Use case thật trong pilot window.
- Service owner chịu trách nhiệm.
- Quyền truy cập môi trường test.
- Người tham gia workshop và usability sessions.
- Khả năng cung cấp baseline hoặc workflow hiện tại.
- Kênh escalation khi blocker xuất hiện.

Nếu team chưa có nhu cầu phù hợp, họ có thể là stakeholder cho giai đoạn sau thay vì partner của pilot này.

### 3.4. Tránh selection bias

Nếu chỉ chọn developers giỏi Kubernetes và có thể đọc YAML, MVP có thể có vẻ dễ dùng hơn thực tế. Bao gồm người dùng cần journey nhưng không muốn tự vận hành mọi chi tiết hạ tầng.

## 4. Thiết lập working agreement trước khi đồng xây

Một working agreement ngắn giúp tránh hiểu nhầm về scope, thời gian, quyền quyết định và dữ liệu thu thập.

### 4.1. Nội dung cần thống nhất

- Mục tiêu và problem statement.
- Journey hoặc capability trong phạm vi.
- Những gì MVP không hỗ trợ.
- Partner và platform team contacts.
- Thời gian workshop, prototype review và pilot.
- Cách gửi feedback và thời gian phản hồi.
- Quyền quyết định về product scope, architecture và risk.
- Dữ liệu telemetry được thu thập.
- Support hours và escalation.
- Stop conditions và fallback workflow.
- Cách công bố kết quả pilot.

### 4.2. Quyền quyết định

| Quyết định | Người chịu trách nhiệm chính | Partner tham gia |
| --- | --- | --- |
| Problem và user outcome | Platform product/journey owner | Đồng xác nhận |
| Workflow hiện tại | Developer/team lead | Cung cấp và xác minh |
| MVP scope/priority | Product owner | Đóng góp trade-offs |
| Architecture/security | Platform/security owners | Nêu constraints và review tác động |
| UX/defaults | Product/design owner | Thử và phản hồi |
| Acceptance criteria | Journey owner + capability owner | Xác nhận dùng được |
| Pilot readiness | Platform operations/security | Partner xác nhận workflow fit |
| Expand/stop | Product sponsor và platform owner | Cung cấp evidence và recommendation |

Partner có quyền phản biện và đề xuất, nhưng không mặc định có quyền override security, compliance hoặc platform reliability controls.

### 4.3. Cam kết thời gian thực tế

Đừng yêu cầu developer tham gia mọi cuộc họp. Có thể thống nhất:
- Một discovery workshop.
- Một hoặc hai prototype sessions.
- Một buổi kickoff.
- Một khoảng thời gian dùng MVP trong công việc.
- Một feedback review mỗi tuần.
- Một retrospective cuối pilot.

Thời gian cần được manager biết và bảo vệ, nếu không pilot sẽ bị đẩy xuống sau công việc delivery thường ngày.

### 4.4. Ghi lại decision log

Mỗi quyết định quan trọng nên có ngày, bối cảnh, options, người quyết định, lý do và tác động. Decision log giúp partner mới hiểu vì sao một option chưa được hỗ trợ và tránh lặp lại tranh luận.

## 5. Khám phá workflow cùng partner

Discovery workshop phải giúp team hiểu công việc thật, không biến thành buổi brainstorm feature.

### 5.1. Chuẩn bị trước workshop

Yêu cầu partner mang theo một ví dụ gần đây:
- Repository/service đã tạo.
- Ticket hoặc request đã mở.
- Pipeline run và lỗi từng gặp.
- Các file cấu hình hoặc script thường dùng.
- Handoff với platform/security/network teams.
- Thời gian chờ và workaround.

Không yêu cầu chia sẻ secrets, customer data hoặc production payload. Có thể dùng sanitized examples.

### 5.2. Câu hỏi khám phá

- Trigger khiến team bắt đầu công việc là gì?
- Developer cần kết quả cuối cùng nào?
- Các bước diễn ra theo thứ tự nào?
- Bước nào tự làm được, bước nào cần approval?
- Họ phải chờ ai hoặc hệ thống nào?
- Thông tin nào họ phải nhập nhiều lần?
- Điều gì dễ sai hoặc gây rework?
- Họ nhận biết thành công bằng cách nào?
- Khi lỗi xảy ra, họ tìm ai?
- Nếu bỏ một bước, rủi ro gì xuất hiện?

### 5.3. Map current workflow

Vẽ từng bước, actor, system, input, output, wait time, failure mode và evidence. Đừng gộp “platform team xử lý” thành một hộp duy nhất; cần thấy queue và ownership thực tế.

### 5.4. Phân biệt pain với solution request

Developer nói “cần thêm nút restart” có thể đang gặp vấn đề không nhìn thấy operation status. Hỏi thêm tình huống và kết quả họ muốn đạt trước khi ghi feature vào backlog.

### 5.5. Tìm common path và variants

Đánh dấu:
- Các bước chung giữa teams.
- Các bước chỉ có ở một profile.
- Các approval bắt buộc.
- Các constraints do security/compliance.
- Các workaround không được hỗ trợ.
- Những khác biệt có thể giải quyết bằng configuration.

Đây là cơ sở để chọn defaults và extension points.

## 6. Workshop đồng thiết kế: từ pain đến outcome

Sau khi hiểu as-is, cùng partner thiết kế journey mong muốn và kiểm tra các trade-offs.

### 6.1. Bắt đầu bằng outcome

Ví dụ: “Developer có một service staging hoạt động, có owner, CI pipeline, workload identity và telemetry mặc định.” Không bắt đầu bằng danh sách màn hình cần xây.

### 6.2. Vẽ future-state journey

~~~mermaid
flowchart LR
    Need["Need a service"] --> Choose["Choose supported profile"]
    Choose --> Inputs["Enter minimal inputs"]
    Inputs --> Validate["Validate identity and policy"]
    Validate --> Create["Create repo and catalog entry"]
    Create --> Provision["Provision staging runtime"]
    Provision --> Deploy["Deploy first version"]
    Deploy --> Operate["Find endpoint, logs and runbook"]
    Operate --> Outcome["Service usable by its team"]
~~~

### 6.3. Xác định handoffs cần giữ

Không phải handoff nào cũng nên tự động hóa. Production approval, data classification hoặc network exceptions có thể cần người phê duyệt. Mục tiêu là làm handoff rõ ràng, đúng owner và có status, không bỏ kiểm soát.

### 6.4. Ưu tiên theo pain và value

Cùng partner xác định:
- Bước nào gây delay nhiều nhất?
- Bước nào lặp lại giữa teams?
- Bước nào thường sai?
- Bước nào có risk cao?
- Bước nào cần platform team để làm việc không tạo giá trị?
- Bước nào có thể tự phục vụ bằng API ổn định?

### 6.5. Dùng trade-off canvas

Với mỗi đề xuất, ghi:
- User benefit.
- Operational cost.
- Security/compliance impact.
- Reuse across teams.
- Complexity.
- Reversibility.
- Evidence cần để quyết định.

Partner giúp đánh giá benefit và workflow fit; platform/security owners đánh giá feasibility và risk.

## 7. Xác định MVP: đủ dùng cho một công việc thật

MVP là phiên bản nhỏ nhất có thể kiểm chứng giả thuyết sản phẩm trong bối cảnh thực tế. Nó không phải bản demo giả lập, cũng không phải phiên bản platform thiếu safety controls.

### 7.1. MVP phải có một outcome trọn vẹn

Nếu chọn journey tạo service, MVP có thể gồm:
- Chọn một supported service profile.
- Nhập tên service, owner và repository.
- Validate identity, naming và policy.
- Tạo repo từ template.
- Đăng ký catalog.
- Cấp staging namespace và workload identity.
- Chạy first deployment.
- Hiển thị endpoint, logs, metrics và runbook.

### 7.2. Phân loại scope

| Nhóm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Must have | Cần để đạt outcome và safety baseline | Owner, identity, deployment, status |
| Should have | Tăng usability hoặc giảm support | Example project, guided errors |
| Could have | Có ích nhưng không chặn pilot | Nhiều runtime profiles |
| Won't have now | Chủ động loại khỏi MVP | Production multi-region deployment |

### 7.3. MVP không có nghĩa là manual mọi thứ

Một bước manual có thể được chấp nhận trong pilot nếu có owner, SLA, trạng thái và fallback rõ. Nhưng cần ghi nhận manual intervention để không tuyên bố self-service khi platform team vẫn làm phần lớn công việc.

### 7.4. Safety baseline không được thương lượng

Tùy journey, MVP vẫn cần:
- Authentication và authorization.
- Tenant/service ownership.
- Secrets handling.
- Audit và correlation.
- Quota/resource limits.
- Policy checks.
- Idempotency và retry semantics.
- Cleanup/TTL.
- Support và incident path.

### 7.5. Scope phải có exclusions rõ

Ghi rõ runtime, region, environment, resource class, team eligibility và unsupported cases. Exclusions giúp partner biết khi nào nên dùng workflow khác và tránh kỳ vọng MVP giải quyết mọi trường hợp.

## 8. Chuyển nhu cầu thành backlog có thể thực hiện

Backlog nên phản ánh developer outcome và acceptance criteria, không chỉ component tasks của platform team.

### 8.1. User story

Ví dụ:

“Là developer thuộc team đã được cấp quyền, tôi muốn tạo service từ profile được hỗ trợ để có repository, catalog entry và staging deployment sẵn sàng mà không phải mở các ticket provisioning riêng.”

### 8.2. Acceptance criteria

- Caller được xác minh và có quyền với team/service.
- Service name và profile được validate.
- Required metadata được resolve từ registry.
- Repository được tạo idempotently.
- Catalog entity liên kết đúng owner.
- Namespace và workload identity được cấp theo policy.
- Operation status có thể truy vấn.
- First deployment đạt health criteria.
- Endpoint và runbook được hiển thị.
- Failure có correlation ID và recovery path.
- Cleanup hoạt động theo lifecycle/TTL.

### 8.3. Viết story theo vertical slice

Một story nên đưa developer gần hơn tới outcome. Tránh tách backlog chỉ theo “API team”, “UI team”, “Kubernetes team” mà không có end-to-end acceptance.

### 8.4. Definition of ready

Một item sẵn sàng khi:
- User/problem rõ.
- Scope và exclusions rõ.
- Dependencies có owner.
- Security/architecture constraints được hiểu.
- Acceptance criteria có thể kiểm tra.
- Test data/environment có.
- Product owner đã ưu tiên.

### 8.5. Definition of done

Done cần gồm:
- Behavior hoạt động.
- Tests và policy checks đạt.
- Telemetry/audit có.
- Docs và support path cập nhật.
- Error/retry/cancel được kiểm tra.
- Partner có thể hoàn thành task.
- Known limitations được ghi nhận.

## 9. Ưu tiên backlog khi partner có nhiều nhu cầu

Design partners thường phát hiện nhiều pain cùng lúc. Platform team phải lắng nghe nhưng không thể biến mọi yêu cầu thành MVP.

### 9.1. Nhóm backlog

- Blocker: ngăn journey hoàn thành hoặc gây rủi ro.
- Core outcome: trực tiếp tạo kết quả cần kiểm chứng.
- Friction reduction: giảm bước hoặc cải thiện hiểu biết.
- Reuse enabler: mở rộng capability cho nhiều teams.
- Future variant: use case ngoài scope hiện tại.
- One-off request: nhu cầu đặc thù, chưa có evidence tái sử dụng.

### 9.2. Cách quyết định

Đánh giá value, frequency, severity, reach, cost, risk và reversibility. Ghi lý do accept/defer/reject. Nếu một yêu cầu chỉ phục vụ một team nhưng có regulatory necessity, nó vẫn có thể là mandatory.

### 9.3. Tránh roadmap bị chiếm bởi partner lớn nhất

Team có nhiều người hoặc sponsor quyền lực không mặc định có priority cao hơn. Dùng chung criteria và công khai trade-offs.

### 9.4. Giữ capacity cho reliability

Không dành toàn bộ sprint cho feature mới. Cần capacity cho:
- Bug fixing.
- Operational hardening.
- Security updates.
- Observability.
- Documentation.
- Support và feedback triage.

### 9.5. Revisit backlog theo evidence

Khi pilot cho thấy pain khác với giả thuyết, cập nhật priority. Backlog là mô hình hiện tại của nhu cầu, không phải hợp đồng bất biến.

## 10. Prototype để kiểm tra trước khi triển khai đầy đủ

Prototype giúp partner phản hồi về flow, labels, terminology, defaults và error states trước khi đầu tư vào production integrations.

### 10.1. Các mức prototype

| Mức | Mục đích | Ví dụ |
| --- | --- | --- |
| Paper/flow | Kiểm tra trình tự và mental model | Journey map, wireframe |
| Clickable | Kiểm tra navigation và comprehension | Portal mockup |
| API stub | Kiểm tra contract và error semantics | Mock self-service endpoint |
| Thin technical slice | Kiểm tra integration rủi ro cao | Tạo repo và catalog entry |
| End-to-end MVP | Kiểm tra outcome thật | Repo → namespace → deployment |

### 10.2. Prototype cần bao gồm failure states

Không chỉ demo đường happy path. Cho partner xem:
- Permission denied.
- Invalid input.
- Quota exhausted.
- Provider unavailable.
- Operation pending.
- Retry/cancel.
- Partial failure.
- Cleanup.

### 10.3. Câu hỏi khi review

- Bạn hiểu bước tiếp theo là gì?
- Input nào bạn không biết lấy ở đâu?
- Default này có an toàn và phù hợp?
- Bạn có biết resource nào sẽ được tạo?
- Khi request lỗi, bạn biết phải làm gì?
- Bạn có thể tự tìm owner/support?
- Có điều gì khiến bạn không tin tưởng thao tác?

### 10.4. Prototype không chứng minh reliability

Mockup hoặc API stub có thể chứng minh comprehension và contract fit. Chúng không chứng minh provider integration, isolation, idempotency hoặc operational readiness. Phải có technical validation riêng.

## 11. Kiến trúc MVP: tối giản nhưng có ranh giới đúng

MVP nên dùng capability hiện có và tránh tạo framework tổng quát trước khi có bằng chứng. Nhưng kiến trúc phải đủ an toàn để pilot dùng trong workflow thật.

### 11.1. Sơ đồ tham khảo

~~~mermaid
flowchart TD
    Dev["Pilot developers"] --> Portal["Portal / CLI"]
    Portal --> API["Self-service API"]
    API --> Auth["Identity and authorization"]
    Auth --> Catalog["Service catalog"]
    Auth --> Policy["Policy and quota checks"]
    API --> Ops["Operation store and queue"]
    Ops --> Worker["Workflow worker"]
    Worker --> SCM["Source control"]
    Worker --> Runtime["Staging runtime"]
    Worker --> Observe["Observability setup"]
    Catalog --> View["Developer status view"]
    Ops --> View
    Runtime --> View
~~~

### 11.2. Chọn technology theo constraints

Ưu tiên:
- API contracts ổn định.
- Workflow có status và idempotency.
- Registry có ownership rõ.
- Provider adapters có scope.
- Policy evaluation trước side effects.
- Observability có correlation.
- Deployment path đã được đội vận hành hiểu.

Không chọn công nghệ mới chỉ để làm MVP hấp dẫn hơn.

### 11.3. Tránh abstraction quá sớm

Nếu pilot chỉ cần một HTTP service template trên một runtime, không cần xây template marketplace tổng quát hoặc plugin SDK phức tạp ngay. Nhưng giữ interface và versioning đủ để mở rộng sau này.

### 11.4. Manual step có thể nằm sau API

Trong pilot, một approval hoặc provisioning step có thể được xử lý bởi operator nếu có workflow record, owner, audit và status. Điều này cho phép kiểm chứng journey trước khi tự động hóa toàn bộ. Không được che manual step khỏi metrics.

### 11.5. Design for replacement

Tách interface khỏi implementation cho các capability có khả năng đổi provider. Giữ stable IDs, metadata contract và operation lifecycle để tránh MVP trở thành dead end.

## 12. Chia sẻ trách nhiệm và làm việc liên chức năng

MVP có thể cần portal, identity, catalog, CI, Kubernetes, security và observability. Mỗi capability cần owner và cam kết.

### 12.1. Responsibility map

| Workstream | Owner | Kết quả |
| --- | --- | --- |
| Journey/product | Product/journey owner | Scope, outcome, priority |
| Developer research | Design partner + researcher | Workflow evidence |
| Portal/UX | Developer experience team | Flow, copy, status |
| Catalog/metadata | Catalog owner | Service registration |
| Identity/policy | Security/platform identity | AuthZ, ownership, guardrails |
| Provisioning | Platform runtime team | Namespace/resource |
| CI/CD | Developer tooling team | Build/deploy |
| Observability | Runtime/telemetry owner | Logs, metrics, runbook |
| Operations | Platform SRE | SLO, runbook, support |

### 12.2. Dependency contracts

Mỗi dependency cần:
- API/interface và version.
- Input/output.
- Error semantics.
- Timeout/retry.
- Ownership.
- SLO/support expectation.
- Security scope.
- Test environment.

### 12.3. Weekly integration

Tích hợp thường xuyên để phát hiện sớm vấn đề cross-team. Không đợi tới cuối sprint mới nối portal, API, provider và runtime.

### 12.4. Escalation và conflict resolution

Journey owner điều phối issue xuyên capability. Security/platform authority có quyền chặn thay đổi không an toàn. Product owner giải quyết trade-off scope/value. Nếu partner và platform bất đồng, ghi decision, evidence và người chịu trách nhiệm.
## 13. Nhịp làm việc chung trong giai đoạn xây MVP

Hợp tác hiệu quả cần một nhịp làm việc đủ nhanh để nhận feedback, nhưng không kéo developers vào quá nhiều cuộc họp.

### 13.1. Cadence gợi ý

| Hoạt động | Tần suất | Mục đích | Người tham gia |
| --- | --- | --- | --- |
| Product sync | Hàng tuần | Scope, priority, risks, decisions | Product/journey owner, tech lead |
| Design review | Theo milestone | UX, workflow, defaults | Design partners, platform team |
| Technical integration | 2–3 lần/tuần khi đang build | Nối các capability và xử lý contract | Capability owners |
| Demo | Cuối mỗi iteration | Cho thấy behavior thật | Partner, sponsor, platform |
| Feedback triage | Hàng tuần | Phân loại và quyết định feedback | Journey owner, partner reps |
| Pilot health review | Theo ngày hoặc tuần | SLO, failures, support, guardrails | Platform operations, journey owner |
| Retrospective | Cuối pilot | Bài học và next decision | Toàn bộ nhóm liên quan |

Điều chỉnh cadence theo thời gian pilot và mức độ rủi ro. Không cần daily meeting nếu workflow ổn định.

### 13.2. Demo theo workflow, không chỉ theo component

Thay vì demo API đã tạo xong, hãy cho developer đi từ trigger tới outcome. Một capability có thể hoạt động riêng nhưng integration vẫn lỗi; demo end-to-end làm lộ vấn đề sớm.

### 13.3. Asynchronous collaboration

Dùng decision log, prototype links, short recordings và issue tracker để partner phản hồi ngoài giờ họp. Mỗi câu hỏi cần owner và deadline phản hồi; không biến chat thành nơi duy nhất lưu quyết định.

### 13.4. Timebox discovery và build

Nếu một assumption quan trọng chưa rõ, chạy spike hoặc prototype có timebox. Khi hết timebox, ghi evidence và chọn tiếp tục, đổi scope hoặc dừng. Không để nghiên cứu kéo dài vô hạn mà không có decision.

## 14. Technical spikes và kiểm chứng rủi ro sớm

Trước khi xây toàn bộ MVP, xác minh những dependency có khả năng làm journey thất bại.

### 14.1. Chọn spike theo risk

Ví dụ:
- Có thể tạo repository idempotently qua source-control API không?
- Identity provider có cấp workload identity scoped cho namespace không?
- Catalog có API để đăng ký service và owner không?
- Provider có thể provision namespace trong thời gian mục tiêu không?
- CI có thể deploy artifact tới staging mà không dùng long-lived credentials không?
- Operation status có thể nối qua correlation ID không?

### 14.2. Spike phải có câu hỏi và exit criteria

Một spike nên nêu:
- Assumption cần kiểm chứng.
- Cách thử.
- Kết quả quan sát được.
- Risk còn lại.
- Decision được mở khóa.
- Owner và thời hạn.

Không dùng spike để âm thầm bắt đầu xây một framework lớn.

### 14.3. Prototype contract trước integration

Nếu portal, API và workflow workers do các teams khác nhau xây, thống nhất request/response, error model, idempotency, status transitions và correlation trước. Contract test giúp tích hợp sớm mà không cần chờ implementation hoàn chỉnh.

### 14.4. Kiểm tra failure modes

Mỗi integration cần thử:
- Timeout.
- Duplicate request.
- Partial success.
- Permission denied.
- Rate limit.
- Provider unavailable.
- Cancellation.
- Retry sau process restart.

### 14.5. Dừng spike khi giả thuyết sai

Nếu provider API không hỗ trợ required operation hoặc identity boundary không thể enforce, ghi nhận sớm và thay đổi MVP. Đừng tiếp tục chỉ vì đã đầu tư code.

## 15. Thiết kế contract và trạng thái cho MVP

Developer cần biết request đang ở đâu, điều gì đã được tạo và phải làm gì tiếp theo.

### 15.1. Operation lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> SUBMITTED
    SUBMITTED --> VALIDATING
    VALIDATING --> REJECTED
    VALIDATING --> QUEUED
    QUEUED --> RUNNING
    RUNNING --> SUCCEEDED
    RUNNING --> FAILED
    RUNNING --> CANCELLING
    CANCELLING --> CANCELLED
    FAILED --> RETRYABLE
    RETRYABLE --> QUEUED
    SUCCEEDED --> [*]
    REJECTED --> [*]
    CANCELLED --> [*]
~~~

Tên trạng thái có thể khác, nhưng cần phân biệt request bị từ chối trước side effect với workflow thất bại sau khi đã tạo một phần resource.

### 15.2. Request contract minh họa

~~~http
POST /v1/services HTTP/1.1
Authorization: Bearer <verified-token>
Idempotency-Key: checkout-api-staging-001
Content-Type: application/json

{
  "serviceName": "checkout-api",
  "template": "http-service",
  "environment": "staging",
  "repository": {
    "visibility": "internal"
  }
}
~~~

Backend resolve tenant, owner, cost center và policy context từ authority. Client không tự khai reserved ownership fields.

### 15.3. Response minh họa

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-710

{
  "operationId": "op-710",
  "status": "QUEUED",
  "serviceId": "checkout/checkout-api",
  "nextAction": "watch-operation",
  "supportRef": "journey-create-service"
}
~~~

202 chỉ có nghĩa operation đã được nhận và lưu bền vững; chưa có nghĩa service đã sẵn sàng.

### 15.4. Error model

Error nên có code ổn định, message dễ hiểu, retryability, correlation ID và suggested action. Ví dụ quota exhausted khác permission denied; provider timeout khác invalid input. Không yêu cầu developer đọc stack trace để hiểu lỗi.

### 15.5. Compatibility

Version API, template và metadata schema. Partner cần biết khi nào contract thay đổi và cách migrate. MVP không nên tạo service mới mà ngày hôm sau template update làm hỏng pipeline của họ.

## 16. Bảo vệ dữ liệu và quyền của nhóm dùng thử

Pilot có thể dùng staging, nhưng vẫn phải xử lý identity, secrets và resource ownership nghiêm túc.

### 16.1. Access model

- Mỗi partner dùng identity cá nhân hoặc workload identity đã cấp.
- Scope chỉ vào tenant/team/resource được phép.
- Không chia sẻ admin credentials giữa pilot participants.
- Operator actions có audit.
- Support access có approval/time limit nếu cần.
- Revoke quyền khi partner rời pilot.

### 16.2. Test data và privacy

Dùng dữ liệu giả lập hoặc sanitized. Không copy customer data sang môi trường thử nghiệm chỉ để làm demo giống production. Telemetry và feedback cần theo data minimization.

### 16.3. Secrets

Secrets được lấy từ secret manager hoặc workload identity. Không đặt token vào template repository, issue comments, screenshots hoặc logs. Kiểm tra secret scanning và rotation path.

### 16.4. Tenant isolation

Partner chỉ được xem operations và resources trong scope. Test bằng identity của tenant khác; đừng chỉ tin rằng portal filter đã ẩn dữ liệu.

### 16.5. Security review theo scope

MVP không cần mọi certification của platform hoàn chỉnh, nhưng phải đáp ứng controls cần cho loại workload pilot. Nếu chưa rõ data classification hoặc threat model, không đưa dữ liệu nhạy cảm vào pilot.

## 17. Quality strategy cho MVP

MVP nhỏ vẫn cần quality strategy theo risk. Test không chỉ xác nhận happy path mà phải chứng minh workflow có thể phục hồi.

### 17.1. Test layers

| Layer | Mục tiêu | Ví dụ |
| --- | --- | --- |
| Unit | Business rules | Naming, validation, state transitions |
| Contract | Compatibility | Portal/API/catalog/provider adapters |
| Integration | Dependency behavior | Source control, identity, Kubernetes |
| End-to-end | Journey outcome | Repo tới healthy staging deployment |
| Security | Authorization/isolation | Cross-tenant access, secret handling |
| Resilience | Recovery | Timeout, retry, duplicate, partial failure |
| Usability | Comprehension | Developer hoàn thành task không cần hướng dẫn |
| Operational | Supportability | Alerts, logs, runbook, rollback |

### 17.2. Test với partner scenarios

Dùng sanitized version của repository và pipeline thực tế. Test cả trường hợp team có conventions khác với template mặc định để xem extension point có đủ hay không.

### 17.3. Idempotency và partial failure

Nếu repo tạo thành công nhưng namespace provisioning thất bại, retry không được tạo repo thứ hai. Workflow cần checkpoint, compensation hoặc trạng thái partial để operator xử lý.

### 17.4. Acceptance test có developer tham gia

Một test chỉ pass nếu developer mục tiêu hoàn thành definition of done. Đừng để platform engineer thao tác thay rồi kết luận journey self-service.

### 17.5. Quality gates

Không mở pilot nếu còn:
- Cross-tenant access defect.
- Secret exposure.
- Resource cleanup không an toàn.
- Không thể biết operation status.
- Không có owner/on-call.
- Critical failure không có recovery path.

## 18. Chuẩn bị pilot operations và support

Khi developer bắt đầu dùng MVP trong công việc, platform team cần có khả năng nhận biết và xử lý sự cố.

### 18.1. Pilot runbook

Runbook nên gồm:
- Journey scope và eligibility.
- Architecture/dependency map.
- Operation states và common error codes.
- Cách tra correlation ID.
- Retry/cancel/reconcile.
- Provider/identity escalation.
- Cleanup partial resources.
- Security incident path.
- Stop/pause procedure.
- Contact/on-call.

### 18.2. Support channels

Cung cấp một kênh rõ ràng và phân loại:
- How-to question.
- Bug.
- Provisioning incident.
- Access/policy denial.
- Feature request.
- Dependency outage.

Mỗi issue cần owner và trạng thái. Không để partner phải nhắn riêng nhiều engineers để tìm người xử lý.

### 18.3. Support hours và expectations

Nêu giờ hỗ trợ, thời gian phản hồi mục tiêu và cách xử lý ngoài giờ. MVP không nên hứa 24/7 nếu chưa có rota và monitoring tương ứng.

### 18.4. Observability

Theo dõi:
- API request/error/latency.
- Operation duration và state age.
- Queue wait.
- Provider error/throttling.
- Provisioned resources.
- Deployment health.
- Cleanup failures.
- Manual interventions.
- Tenant attribution.

Dashboard cần phân biệt platform failure với user input hoặc policy rejection.

### 18.5. Incident communications

Nếu pilot ảnh hưởng delivery, thông báo rõ scope, workaround, next update và owner. Sau incident, chia sẻ root cause và action items với partner.

## 19. Onboarding nhóm dùng thử vào MVP

Onboarding cần giúp developer hiểu hành trình và quyền hạn mà không biến thành một buổi training dài.

### 19.1. Onboarding pack

- Problem statement và mục tiêu pilot.
- Ai đủ điều kiện dùng.
- Quickstart.
- Example repository.
- Supported template/runtime.
- Required inputs và defaults.
- Resource lifecycle và cost.
- Status/error guide.
- Security/secret handling.
- Support và escalation.
- Known limitations.
- Feedback form hoặc issue template.

### 19.2. Guided first run

Có thể pair trong lần đầu để xác minh setup, nhưng ghi lại phần nào cần hỗ trợ. Sau đó yêu cầu partner thực hiện lần tiếp theo độc lập để kiểm tra self-service thật.

### 19.3. Check understanding

Hỏi developer:
- Service được đăng ký ở đâu?
- Ai là owner?
- Resource được tạo ở environment nào?
- Làm sao xem operation status?
- Làm sao tìm endpoint/logs?
- Làm sao cancel hoặc xin hỗ trợ?
- Khi nào resource được cleanup?

Nếu họ không trả lời được, UX/docs cần cải thiện.

### 19.4. Tránh training thay cho usability

Nếu developer cần người hướng dẫn mỗi lần, có thể journey chưa trực quan hoặc defaults chưa tốt. Training nên hỗ trợ adoption, không che đi friction của sản phẩm.

## 20. Feedback loop: biến phản hồi thành thay đổi có trách nhiệm

Feedback chỉ tạo giá trị khi được ghi nhận, phân loại, quyết định và đóng vòng với người gửi.

### 20.1. Các nguồn feedback

- Observation trong usability session.
- Pilot issue tracker.
- Support tickets.
- Journey analytics.
- Short survey.
- Retrospective.
- Incident/postmortem.
- Review từ capability owners.

### 20.2. Feedback record

Một record nên có:
- Người gửi hoặc persona (theo privacy rules).
- Team/cohort.
- Journey/step.
- Expected behavior.
- Actual behavior.
- Impact/frequency.
- Evidence: event, screenshot đã sanitize, log reference.
- Suggested improvement.
- Owner và disposition.

### 20.3. Triage categories

- Bug: behavior khác contract.
- Usability: người dùng khó hiểu/tìm.
- Missing capability: journey chưa hỗ trợ.
- Policy denial: request không hợp lệ hoặc không có quyền.
- Dependency issue: upstream/downstream lỗi.
- Documentation gap: thông tin thiếu hoặc sai.
- Operational gap: thiếu alert/runbook/support.
- Product mismatch: journey không giải quyết job.

### 20.4. Disposition

Mỗi feedback cần một kết quả:
- Fix in current MVP.
- Schedule for next iteration.
- Add to future variant.
- Document limitation.
- Reject with reason.
- Need more evidence.

### 20.5. Close the loop

Thông báo người gửi biết issue được xử lý thế nào. Không hứa mọi request sẽ được xây. Sự minh bạch giúp giữ niềm tin ngay cả khi câu trả lời là “chưa làm”.

## 21. Đo kết quả hợp tác và MVP

Đo không chỉ platform usage mà còn chất lượng của quá trình đồng xây và outcome cho partner.

### 21.1. Collaboration metrics

- Tỷ lệ partner tham gia các checkpoint đã cam kết.
- Thời gian từ feedback tới disposition.
- Số quyết định bị chờ do thiếu owner.
- Tỷ lệ issue có evidence và owner.
- Số lần rework do requirement chưa rõ.
- Mức đại diện của cohort so với target users.

### 21.2. Product outcome metrics

- Journey completion rate.
- Time-to-first-usable-service.
- Self-service completion.
- Repeat usage.
- Manual handoff count.
- First-time success.
- Developer satisfaction/confidence.
- Support requests per journey.

### 21.3. Platform quality metrics

- Provisioning success and latency.
- API error rate.
- Queue wait.
- Deployment health.
- Resource drift.
- Cleanup success.
- Policy/ownership completeness.
- Incident and on-call load.

### 21.4. Guardrails

- Không có cross-tenant data access.
- Không lộ secrets.
- Không tạo unmanaged/orphan resources.
- Cost nằm trong pilot budget.
- Shared platform SLO không bị ảnh hưởng ngoài ngưỡng.
- Support load có thể duy trì.
- Policy controls vẫn được áp.

### 21.5. Không biến collaboration metrics thành KPI ép partner

Partner không nên bị đánh giá hiệu suất cá nhân dựa trên số feedback hoặc thời gian tham gia pilot. Metrics dùng để cải thiện collaboration và sản phẩm, không để tạo áp lực báo cáo sai lệch.
## 22. Xử lý bất đồng và yêu cầu ngoài phạm vi

Trong quá trình đồng xây, partner có thể yêu cầu một workflow riêng, platform team có thể phản đối vì maintenance cost, hoặc security owner có thể yêu cầu thêm control. Cần một cách giải quyết dựa trên evidence và authority.

### 22.1. Phân loại bất đồng

- Problem disagreement: Hai bên hiểu pain khác nhau.
- Workflow disagreement: Các team làm cùng công việc theo cách khác nhau.
- Product trade-off: Một option tăng usability nhưng tăng complexity.
- Architecture constraint: Một dependency không hỗ trợ yêu cầu.
- Security/compliance constraint: Yêu cầu bắt buộc không thể bỏ.
- Priority conflict: Nhiều nhu cầu cùng cạnh tranh capacity.

### 22.2. Quy trình giải quyết

1. Viết lại vấn đề và outcome cần đạt.
2. Thu thập ví dụ hoặc evidence cụ thể.
3. Xác định constraint bắt buộc và phần có thể thương lượng.
4. Đưa ra ít nhất hai options nếu có.
5. So sánh user value, cost, risk và reuse.
6. Xác định decision owner.
7. Ghi quyết định và lý do.
8. Nêu thời điểm review nếu decision dựa trên assumption.

### 22.3. Không biến preference thành policy

Một team thích runtime hoặc naming convention riêng không tự động tạo ra global requirement. Ngược lại, platform team không nên coi mọi khác biệt là “không chuẩn” nếu có use case hợp lý và extension point an toàn.

### 22.4. Khi nào cần escalate?

Escalate khi bất đồng ảnh hưởng security, data ownership, legal requirements, production SLO, cross-team funding hoặc quyền quyết định vượt phạm vi product owner. Không kéo mọi trade-off nhỏ lên steering committee.

## 23. Quản lý scope change trong pilot

Feedback mới có thể làm thay đổi MVP. Scope change không xấu, nhưng cần nhìn thấy tác động.

### 23.1. Change request

Mỗi change request nên có:
- Problem/evidence.
- Partner/team bị ảnh hưởng.
- Expected outcome.
- Complexity và dependency.
- Risk/security impact.
- Ảnh hưởng timeline.
- Những item phải bỏ hoặc trì hoãn.
- Decision owner.

### 23.2. Scope freeze có chọn lọc

Có thể đóng scope cho một iteration để hoàn thành vertical slice, trong khi vẫn tiếp tục discovery cho iteration tiếp theo. Security defect và blocker không bị trì hoãn chỉ vì đã freeze scope.

### 23.3. Phân biệt change cần thiết và feature creep

Change cần thiết để đạt definition of done hoặc đáp ứng safety gate. Feature creep thêm biến thể không có evidence hoặc không cần cho pilot outcome.

### 23.4. Bảo vệ partner khỏi churn

Nếu mỗi tuần platform thay input schema, template và workflow, partner khó hoàn thành công việc. Dùng versioned releases, announce breaking changes và giữ compatibility trong pilot window.

## 24. Readiness gate trước khi đưa MVP vào công việc thật

Prototype có thể thiếu nhiều thứ; MVP dùng trong công việc thật phải có mức readiness tương ứng với risk của workload.

### 24.1. Product gate

- Journey và eligibility rõ.
- Definition of done được partner xác nhận.
- Supported profiles và exclusions công khai.
- Quickstart và troubleshooting có.
- Feedback path hoạt động.

### 24.2. Technical gate

- API/template có version.
- Identity/authorization và tenant binding đúng.
- Idempotency/retry/cancel có.
- Operation status và correlation có.
- Provider integration đã test.
- Partial failure và cleanup có behavior rõ.
- Quota/rate limits được áp.
- Observability và audit đủ.

### 24.3. Security gate

- Threat model phù hợp pilot scope.
- Secrets handling đúng.
- Least privilege.
- Cross-tenant isolation test.
- Data classification/test data rõ.
- Required policy controls được enforce.
- Security incident escalation có.

### 24.4. Operations gate

- Owner và on-call.
- Dashboard/alerts.
- Runbook và support channel.
- Capacity headroom.
- Backup/restore nếu stateful.
- Rollback/stop plan.
- Known limitations và maintenance window.

### 24.5. Go/no-go decision

Product owner, platform operations và security owner cùng review các gate thuộc phạm vi của họ. Partner xác nhận usability và workflow fit. Nếu một mandatory gate chưa đạt, ghi rõ blocker và điều kiện mở lại.

## 25. Từ pilot MVP tới phiên bản có thể mở rộng

MVP không nên bị giữ ở trạng thái beta mãi. Sau pilot, nhóm phải quyết định phần nào trở thành product capability và phần nào cần làm lại.

### 25.1. Consolidate learning

Tổng hợp:
- Problem/hypothesis ban đầu.
- Evidence từ as-is workflow.
- Decisions và assumptions.
- Feedback đã nhận.
- Outcome/guardrail metrics.
- Failure modes.
- Manual interventions.
- Technical debt.
- Unsupported variants.
- Next risks.

### 25.2. Hardening backlog

Trước khi mở rộng, có thể cần:
- Remove prototype shortcuts.
- Thêm idempotency/compensation.
- Cải thiện API errors.
- Tách tenant data và access checks.
- Tăng test coverage ở integration boundaries.
- Bổ sung dashboards/alerts.
- Automate manual steps có tần suất cao.
- Document recovery/upgrade.
- Version templates và migration support.

### 25.3. Generalize từ pattern, không từ mọi request

Chỉ tạo abstraction khi nhiều journeys có pattern lặp lại và contract ổn định. Tránh biến mọi option của partner đầu tiên thành parameter toàn cục.

### 25.4. Chuyển ownership

Khi MVP chuyển sang service được hỗ trợ:
- Có capability owner.
- Có product roadmap.
- Có on-call/support model.
- Có SLO hoặc service expectation.
- Có release/versioning.
- Có cost center và capacity plan.
- Có lifecycle và deprecation policy.

### 25.5. Chuyển partner thành champion

Một partner có thể chia sẻ kinh nghiệm và giúp onboard team khác. Nhưng họ không trở thành support bottleneck. Platform documentation, automation và support phải tự phục vụ được.

## 26. Mở rộng cohort và quản lý adoption sau pilot

Mở rộng theo readiness, không theo số lượng team đăng ký.

### 26.1. Rollout waves

1. Design partners hoàn tất journey.
2. Một cohort đại diện bổ sung.
3. Opt-in cho teams đủ eligibility.
4. Mở rộng runtime/profile tiếp theo.
5. Đưa vào onboarding và service lifecycle.
6. Deprecate workflow cũ khi migration sẵn sàng.

### 26.2. Gate giữa các waves

Kiểm tra:
- Journey completion và repeat usage.
- First-time success.
- Guardrails và incidents.
- Support/on-call load.
- Capacity và dependency SLO.
- Docs và training.
- Feedback backlog.
- Compatibility và migration plan.

### 26.3. Không nhân rộng lỗi

Trước wave mới, xử lý root causes của blocker chung. Nếu chỉ thêm người dùng trong khi permission mapping vẫn sai, support load sẽ tăng nhanh.

### 26.4. Enablement theo vai trò

Developer cần quickstart và troubleshooting; team lead cần ownership/lifecycle; platform operator cần runbook; security cần evidence và policy mapping. Không dùng một deck chung cho mọi persona.

### 26.5. Adoption cần được theo dõi theo cohort

Quan sát activation, completion, repeat usage và outcome theo team/profile. Nếu một cohort không adopt, tìm nguyên nhân về fit, capability, readiness hoặc communication trước khi kết luận họ chống thay đổi.

## 27. Tình huống: đồng xây MVP tạo service với ba backend teams

### 27.1. Bối cảnh

Platform team có portal beta, template repository và Kubernetes staging cluster. Nhưng mỗi team tạo service khác nhau:
- Team checkout copy repo cũ và tự chỉnh pipeline.
- Team fulfillment mở ticket để xin namespace và workload identity.
- Team customer-profile dùng script nội bộ nhưng thiếu catalog ownership và telemetry.

Ba teams đồng ý tham gia design partnership trong sáu tuần. Mục tiêu là tạo một HTTP service có thể deploy lên staging qua một golden path.

### 27.2. Discovery

Workshop và shadowing cho thấy:
- Naming và repository conventions tương tự.
- Các team đều cần owner metadata và workload identity.
- CI setup mất nhiều bước lặp lại.
- Namespace provisioning là wait time lớn.
- Logs/endpoint sau deployment khó tìm.
- Fulfillment có một approval riêng cho network access; không cần đưa vào MVP chung.

### 27.3. Working agreement

- Mỗi team chỉ định một developer và một tech lead.
- Có một workshop discovery, hai prototype reviews và một pilot retrospective.
- Platform team chịu trách nhiệm build/operate.
- Partners cung cấp sanitized examples, dùng thử và phản hồi.
- MVP chỉ hỗ trợ một runtime và staging.
- Production/network exception nằm ngoài scope.
- Security và ownership controls là mandatory.

### 27.4. MVP slice

- Portal form với service name, owner team và template.
- API resolve tenant/owner từ registry.
- Tạo repository và CI skeleton.
- Catalog registration.
- Namespace/workload identity provisioning.
- Deploy hello-world.
- Hiển thị endpoint, logs, metrics và runbook.

### 27.5. Feedback và iteration

Partner phát hiện:
- Input “team slug” gây nhầm; nên dùng team picker từ directory.
- Status “success” xuất hiện trước khi deployment healthy.
- Error quota exhausted không nói cách xử lý.
- Runbook link chưa được thêm vào catalog.
- Một team cần custom health path.

Nhóm sửa team picker, tách provisioning success khỏi journey completion, cải thiện error guidance, thêm runbook link và cho phép health path theo schema đã kiểm soát.

### 27.6. Kết quả giả định

Sau pilot:
- Hai trong ba teams hoàn tất journey độc lập.
- Team còn lại bị block do source-control permission mapping.
- Không có cross-tenant access hoặc secret leakage.
- Manual provisioning giảm đáng kể.
- Developers tìm được endpoint/logs mà không cần hỏi platform.
- Một số template customization được đưa vào future backlog.

Đây là số liệu minh họa; kết luận thực tế phải dựa trên telemetry và cohort đã định nghĩa.

### 27.7. Quyết định tiếp theo

Sửa permission mapping, chạy retest với team bị block, sau đó mở thêm cohort nhỏ. Không mở rộng runtime hoặc production trước khi có readiness và evidence riêng.

### 27.8. Bài học

- Partner cần tham gia từ discovery, không chỉ nhận demo.
- Một common journey có thể có variants nhưng MVP cần giới hạn.
- Operation status phải phản ánh trạng thái thật.
- Feedback cần được ưu tiên và phản hồi minh bạch.
- MVP chỉ mở rộng khi support và technical readiness đủ.

## 28. Bài tập: lập kế hoạch đồng xây MVP với design partners

**Bối cảnh:** IDP có service catalog, template engine và self-service API beta. Ba teams muốn thử:
- Team A muốn tạo HTTP service.
- Team B muốn preview environment cho pull request.
- Team C muốn database staging tự phục vụ.

Platform team có sáu tuần và hai engineers dành cho pilot. Security yêu cầu ownership, workload identity, audit và cleanup có trước khi cấp resource.

### 28.1. Nhiệm vụ

1. Xác định design partners và representative users.
2. Viết working agreement và decision rights.
3. Lập kế hoạch discovery workshop.
4. Vẽ as-is và future-state journey.
5. Chọn MVP scope với must/should/could/won't.
6. Viết user stories và acceptance criteria.
7. Xác định technical spikes.
8. Chọn prototype fidelity phù hợp.
9. Thiết kế operation/API contract.
10. Lập responsibility/dependency map.
11. Xác định security, quality và operational gates.
12. Viết pilot charter và support model.
13. Thiết kế feedback record/triage.
14. Đặt collaboration, product, quality và guardrail metrics.
15. Xác định readiness gates cho rollout waves.
16. Viết decision record sau pilot.

### 28.2. Gợi ý hướng giải

- Chọn một journey dựa trên evidence và khả năng hoàn thành trong sáu tuần.
- Không tự động chọn use case có nhiều yêu cầu nhất.
- Dành thời gian cho integration, support và feedback; không dùng toàn bộ capacity cho feature code.
- Có thể giữ một bước manual có owner trong pilot nhưng phải đo intervention.
- Không bỏ identity, ownership, audit và cleanup để đạt demo sớm.
- Dùng technical spike cho provider/identity dependency có risk cao.
- Mở rộng khi partner hoàn thành journey và guardrails đạt.

## 29. Game day: một partner gặp partial failure trong MVP

### 29.1. Giả thuyết

“Khi một bước trong journey thất bại sau khi một phần resource đã được tạo, developer hiểu trạng thái và next action; platform team có thể reconcile/cleanup an toàn mà không tạo duplicate resource hoặc ảnh hưởng tenant khác.”

### 29.2. Chuẩn bị

- Staging tenant và test identity riêng.
- Một service test có repository/catalog/resource.
- Operation store và correlation IDs.
- Runbook retry/cancel/reconcile.
- Dashboard provider errors và partial resources.
- Stop condition nếu có cross-tenant impact.

### 29.3. Các bước

1. Partner bắt đầu journey bình thường.
2. Cho repository creation thành công.
3. Inject timeout hoặc permission error ở namespace provisioning.
4. Xác minh operation chuyển trạng thái phù hợp, không báo journey completed.
5. Kiểm tra developer thấy message và next action.
6. Retry cùng idempotency key.
7. Xác minh không tạo duplicate repository/catalog entity.
8. Thử cancel nếu workflow cho phép.
9. Reconcile partial resource và cleanup theo runbook.
10. Xác minh owner, quota và audit vẫn chính xác.
11. Khôi phục dependency và chạy lại journey.
12. Thu feedback từ partner về trạng thái/error guidance.
13. Ghi issue, owner, disposition và retest.
14. Kiểm tra tenant khác không bị ảnh hưởng.

### 29.4. Tiêu chí đạt

| Điều cần chứng minh | Bằng chứng |
| --- | --- |
| Collaboration | Partner biết cách báo issue và cung cấp evidence |
| State visibility | Operation status phản ánh partial failure |
| Idempotency | Retry không tạo duplicate resource |
| Recovery | Cleanup/reconcile có owner và audit |
| Tenant isolation | Không ảnh hưởng hoặc lộ dữ liệu tenant khác |
| UX | Error giải thích nguyên nhân và next action |
| Supportability | Correlation ID nối được logs/workflow/provider |
| Governance | Ownership/quota/policy vẫn đúng |
| Feedback loop | Finding có disposition và được retest |
| Learning | MVP/backlog được cập nhật từ game day |

## 30. Anti-pattern khi hợp tác với nhóm dùng thử

### 30.1. Chỉ mời partner sau khi đã build xong

Họ chỉ có thể phản ứng với solution. **Mời partner từ discovery và prototype**.

### 30.2. Chọn toàn người dùng expert

MVP có thể không phù hợp developer bình thường. **Chọn cohort đại diện cho target users**.

### 30.3. Không có working agreement

Thời gian, scope và quyền quyết định mơ hồ. **Thống nhất kỳ vọng trước pilot**.

### 30.4. Partner quyết định mọi thứ

Preference riêng có thể phá common path hoặc security. **Tách user input khỏi platform authority**.

### 30.5. Platform team quyết định mà không giải thích

Partner mất niềm tin và feedback trở nên hình thức. **Ghi decision và rationale**.

### 30.6. Chỉ demo happy path

Không kiểm tra timeout, quota, permission và partial failure. **Prototype và test failure states**.

### 30.7. MVP thiếu safety baseline

Có thể tạo resource không owner hoặc lộ secrets. **Giữ mandatory controls ngay từ pilot**.

### 30.8. Manual intervention bị che giấu

Báo self-service dù platform team làm thay. **Ghi và đo từng intervention**.

### 30.9. Backlog là danh sách mọi yêu cầu

Scope phình và không có outcome. **Ưu tiên theo pain, value, reuse và risk**.

### 30.10. Không có feedback disposition

Developer không biết ý kiến được xử lý ra sao. **Close the loop với owner và rationale**.

### 30.11. Không có support owner

Pilot users bị bỏ mặc khi lỗi. **Có runbook, channel và escalation**.

### 30.12. Đẩy beta thành mandatory quá sớm

Developer bị ép dùng workflow chưa ổn định. **Readiness gate trước khi deprecate đường cũ**.

### 30.13. Không chuyển giao sau pilot

MVP chạy được nhưng không ai chịu trách nhiệm lâu dài. **Chỉ scale khi có capability owner và operations model**.

## 31. Checklist review chương trình design partnership

1. Problem statement và target outcome rõ?
2. Design partners có nhu cầu thật?
3. Cohort đủ đại diện?
4. Có sponsor bảo vệ thời gian?
5. Working agreement có scope/exclusions?
6. Decision rights và escalation rõ?
7. Current workflow được quan sát?
8. Pain có evidence?
9. Future journey có outcome đầu cuối?
10. Common path và variants đã tách?
11. MVP có thin vertical slice?
12. Mandatory safety baseline được giữ?
13. User stories và acceptance criteria rõ?
14. Technical spikes đã kiểm chứng risk?
15. Prototype có failure states?
16. API/operation contract có version?
17. Capability owners và dependencies có?
18. Security/privacy review phù hợp scope?
19. Quality strategy có integration/security/resilience tests?
20. On-call/runbook/support channel sẵn sàng?
21. Partner onboarding và docs có?
22. Feedback có record, triage và disposition?
23. Collaboration/product/quality metrics có?
24. Manual interventions có được đo?
25. Go/no-go gates có owner?
26. MVP hardening backlog có?
27. Rollout waves và eligibility có?
28. Capability ownership sau pilot rõ?
29. Partner được thông báo kết quả/next steps?
30. Có game day partial failure và cleanup?

## 32. Tổng kết

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, hợp tác với nhóm dùng thử là cách biến hiểu biết rời rạc của platform team thành một sản phẩm phù hợp công việc developer. Design partners giúp khám phá workflow, xác minh pain, thử prototype, đánh giá defaults và cung cấp evidence khi MVP được dùng trong thực tế. Để partnership hiệu quả, cần cohort đại diện, working agreement, decision rights, thời gian tham gia được bảo vệ và feedback loop minh bạch.

Một quy trình đồng xây có thể đi theo chuỗi **chọn partners → thống nhất mục tiêu và cách làm → quan sát workflow → đồng thiết kế journey → chốt MVP và safety baseline → kiểm chứng dependency/prototype → build vertical slice → onboard và chạy pilot → thu feedback/metrics → harden → quyết định mở rộng**. MVP cần đủ nhỏ để học nhanh nhưng đủ hoàn chỉnh để developer đạt outcome; manual steps phải có owner và được đo; operation status, recovery và support phải rõ.

Thành công không chỉ là platform team hoàn thành code hoặc partner nói demo tốt. Thành công là developer có thể hoàn thành công việc thật, hiểu resource và trạng thái của mình, nhận hỗ trợ khi cần, còn platform team có evidence về value, reliability và khả năng vận hành. Khi partner thấy feedback được lắng nghe và quyết định được giải thích, họ có thể trở thành đồng minh giúp golden paths trưởng thành và adoption mở rộng bền vững.
