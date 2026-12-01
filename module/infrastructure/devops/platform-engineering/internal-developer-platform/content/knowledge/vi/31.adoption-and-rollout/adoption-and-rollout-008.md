# Quản lý thời gian cùng tồn tại giữa quy trình cũ và quy trình nền tảng

Một tổ chức triển khai Internal Developer Platform (IDP) để chuẩn hóa cách tạo service, cấp tài nguyên và triển khai. Tuy nhiên, ngay sau ngày ra mắt, các đội vẫn còn nhiều cách làm: một số developer tạo service qua portal mới; một số dùng pipeline Jenkins cũ; một số yêu cầu database qua ticket; một số đội có Terraform repository riêng; nhóm vận hành tiếp tục xử lý thay đổi production qua quy trình phê duyệt hiện hữu. Nếu tắt quy trình cũ quá sớm, công việc bị gián đoạn. Nếu giữ cả hai con đường mà không quy định quyền sở hữu, cùng một service có thể bị thay đổi từ hai nơi, catalog không khớp resource thực tế và on-call không biết hệ thống nào là nguồn sự thật.

Thời gian cùng tồn tại là một giai đoạn chuyển đổi có chủ đích, trong đó quy trình cũ và quy trình nền tảng cùng phục vụ các nhóm người dùng hoặc capability khác nhau. Đây không phải trạng thái tạm thời có thể để mặc vô hạn. Nó cần có phạm vi, owner, cách định tuyến request, source of truth, giới hạn thay đổi, điều kiện chuyển nhóm, kế hoạch rollback và tiêu chí kết thúc. Mỗi capability cần có câu trả lời rõ ràng: ai được phép thay đổi, thay đổi đi qua đâu, hệ thống nào giữ trạng thái chuẩn và cách phát hiện khi hai con đường lệch nhau.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Việc áp dụng thường diễn ra theo từng capability như service catalog, template, repository, database, Kubernetes, CI/CD, secrets, policy và observability. Một tổ chức có thể chuyển service creation trước, nhưng vẫn giữ một số quy trình cấp quyền hoặc production change ở hệ thống cũ trong thời gian có kiểm soát. Bài học này trình bày cách quản lý coexistence: lập bản đồ capability và quy trình, thiết kế operating model, định tuyến request, chọn chiến lược shadow/parallel/strangler/cutover, bảo đảm source of truth, xử lý dữ liệu và quyền, chuyển đổi theo wave, quản lý exception, hỗ trợ developer, đo adoption và đóng quy trình cũ an toàn.

Các wave, thời hạn, ngưỡng và mô hình trong bài là ví dụ. Cần điều chỉnh theo mức criticality, compliance, mức trưởng thành của từng đội, khả năng tích hợp và rủi ro thay đổi. Không có một ngày chuyển đổi chung phù hợp cho mọi capability; điều quan trọng là mọi giai đoạn cùng tồn tại đều có owner và điều kiện kết thúc.

## 1. Coexistence là một trạng thái vận hành có quản trị

Coexistence xảy ra khi hai hoặc nhiều con đường có thể phục vụ cùng một mục tiêu công việc trong một khoảng thời gian. Ví dụ:
- Portal IDP và ticket queue cùng nhận yêu cầu tạo database.
- Template mới và repository starter cũ cùng tạo service.
- Deployment workflow của IDP và Jenkins pipeline cũ cùng triển khai một ứng dụng.
- Catalog mới và spreadsheet cũ cùng ghi owner/dependency.
- Policy engine mới và approval workflow cũ cùng kiểm soát production changes.
- Cloud resource được tạo qua self-service API và Terraform module do team tự vận hành.

Nếu không xác định ranh giới, hai con đường có thể cùng ghi vào một resource. Hậu quả thường xuất hiện muộn: drift, duplicate, owner conflict, permission không đồng nhất, audit thiếu và rollback khó.

### 1.1. Các nguyên tắc

1. **Một owner cho mỗi capability:** biết ai chịu trách nhiệm về behavior, support và migration.
2. **Một authority cho mỗi thuộc tính:** tránh hai hệ thống cùng là source of truth cho cùng một field.
3. **Định tuyến request có thể giải thích:** người dùng biết request đang đi theo quy trình nào.
4. **Không dual-write tùy tiện:** nếu hai hệ thống cần đồng bộ, dùng một writer và một cơ chế projection/event rõ ràng.
5. **Bảo toàn workflow đang chạy:** không chuyển giữa hai hệ thống khi side effect còn chưa xác minh.
6. **Exception có thời hạn:** legacy path cần owner, lý do và ngày xem xét.
7. **Đo outcome, không chỉ số lần đăng nhập:** adoption phải gắn với task completion và chất lượng.
8. **Có rollback và sunset criteria:** coexistence cần lộ trình đi tới một trạng thái đích.

### 1.2. Những câu hỏi phải trả lời

- Capability nào đã được IDP hỗ trợ?
- Đội nào đủ điều kiện chuyển?
- Request mới được gửi qua đâu?
- Workflow đang chạy ở hệ thống nào?
- Dữ liệu cũ được import hay chỉ tham chiếu?
- Ai được phép sửa resource sau cutover?
- Nếu IDP unavailable, fallback nào an toàn?
- Làm sao phát hiện một thay đổi đi ngoài nền tảng?
- Khi nào legacy path bị read-only?
- Ai phê duyệt exception và khi nào exception hết hạn?

## 2. Lập bản đồ capability và quy trình hiện tại

Đừng bắt đầu migration bằng việc đổi giao diện hoặc gửi thông báo “từ nay dùng portal”. Trước hết, lập bản đồ cách công việc thực sự đang diễn ra.

### 2.1. Capability inventory

| Capability | Quy trình cũ thường gặp | IDP target | Rủi ro coexistence |
|---|---|---|---|
| Service registration | Spreadsheet/wiki | Service catalog | Owner và ID không đồng nhất |
| Repository creation | Ticket/script cá nhân | Template self-service | Repo thiếu metadata hoặc policy |
| Database provisioning | Ticket + manual cloud console | Provisioning API | Duplicate database và drift |
| Kubernetes namespace | YAML/manual request | Golden path/controller | Hai controller cùng quản lý |
| CI/CD onboarding | Pipeline copy/paste | Template pipeline | Pipeline cũ và mới cùng deploy |
| Secrets | Ticket/email/manual vault | Secret integration | Credential trùng hoặc rotation lệch |
| Production approval | Change board/ticket | Policy + approval workflow | Bỏ qua approval hoặc duyệt hai lần |
| Observability | Dashboard thủ công | Auto onboarding | Service không có owner/SLO |
| Cleanup/retirement | Ticket và script | Lifecycle workflow | Resource bị xóa nhầm hoặc orphan |

### 2.2. Map theo journey, không chỉ theo tool

Một journey có thể đi qua nhiều hệ thống. Ví dụ tạo service:
1. Developer gửi ticket để xin service name.
2. Team platform tạo repository.
3. Developer tự tạo pipeline.
4. DBA cấp database.
5. Security cấp secret.
6. Operator đăng ký service vào catalog.
7. Developer tự deploy.

IDP có thể thay thế một số bước nhưng chưa thay thế các bước còn lại. Nếu chỉ nói “service creation đã migrate”, developer có thể nghĩ toàn bộ journey đã được tự động hóa trong khi vẫn phải mở ticket cho database và secret.

### 2.3. Phân loại trạng thái từng capability

Dùng các trạng thái rõ ràng:
- **LEGACY_ONLY:** chỉ quy trình cũ được hỗ trợ.
- **IDP_PILOT:** IDP phục vụ nhóm thử nghiệm.
- **DUAL_AVAILABLE:** cả hai path có thể được chọn theo policy.
- **IDP_PREFERRED:** IDP là path mặc định, legacy còn ngoại lệ.
- **IDP_ONLY:** request mới chỉ qua IDP.
- **LEGACY_READ_ONLY:** dữ liệu cũ còn xem được nhưng không nhận thay đổi mới.
- **RETIRED:** path cũ đã đóng và có bằng chứng cleanup.

Một capability có thể có trạng thái khác nhau theo tenant, environment hoặc region. Không gán một trạng thái chung cho cả module nếu mức sẵn sàng không đồng đều.

## 3. Xác định target operating model

Trước khi chuyển, định nghĩa cách vận hành sau khi IDP trở thành path chính.

### 3.1. Responsibility matrix

| Hoạt động | Application team | Platform team | Provider/central ops |
|---|---|---|---|
| Khai báo service owner | Accountable | Cung cấp schema/guardrail | Có thể xác minh group |
| Chọn template/profile | Responsible | Quản lý template | - |
| Cấp resource qua IDP | Requester/owner | Vận hành workflow/adapter | Provider thực hiện |
| Quản lý application config | Responsible | Cung cấp pattern | - |
| Quản lý platform policy | Consulted | Accountable | Security review |
| Production approval | Theo policy | Enforce workflow | Change authority nếu cần |
| Incident ứng dụng | Accountable | Hỗ trợ platform dependency | Hỗ trợ provider |
| Retirement resource | Requester/owner | Điều phối lifecycle | Provider thực hiện |

RACI thực tế cần chỉ định người accountable, responsible, consulted và informed cho từng capability. Không để “platform team” trở thành owner mặc định của mọi resource chỉ vì resource được tạo qua IDP.

### 3.2. Support boundary

Định nghĩa rõ:
- Application team chịu trách nhiệm code, runtime behavior và service data.
- Platform team chịu trách nhiệm portal, workflow, template, provider adapter và shared capabilities.
- Provider/central ops chịu trách nhiệm dịch vụ nền tảng bên ngoài theo contract.
- Security/IAM chịu trách nhiệm policy, identity và exception theo governance.
- Incident commander quyết định freeze/cutover trong incident.

Developer cần biết ticket/incident nên đi đến đâu. Một portal mới mà support path vẫn mơ hồ sẽ làm adoption giảm.

### 3.3. Operating contract

Mỗi capability cần mô tả:
- Supported request types.
- Inputs/outputs và schema.
- SLO/availability.
- Ownership.
- Approval requirements.
- Failure/retry/cancel semantics.
- Data retention.
- Audit.
- Support hours/escalation.
- Legacy compatibility.
- Deprecation notice.

## 4. Chọn chiến lược coexistence phù hợp

Không phải capability nào cũng cần chạy song song. Chọn pattern theo side effect, data authority và khả năng rollback.

| Pattern | Mô tả | Phù hợp khi | Rủi ro |
|---|---|---|---|
| Shadow/read-only | IDP quan sát hoặc tính kết quả, chưa ghi side effect | Đối chiếu policy/inventory | Kết quả shadow có thể khác do input |
| Dual-run compare | Hai implementation tính kết quả, chỉ một bên được ghi | So sánh plan/config | Tuyệt đối không để cả hai cùng mutate |
| Parallel isolated | Hai path chạy trên resource/test scope riêng | Pilot và benchmark | Chi phí và vận hành tăng |
| Strangler by capability | Chuyển từng capability/nhóm request | Migration dài hạn | Cần ranh giới và routing rõ |
| Cutover | Chuyển writer/path chính tại thời điểm xác định | Capability đã đạt readiness | Rollback cần data reconciliation |
| Legacy read-only | Giữ lịch sử và tra cứu, khóa thay đổi | Sau khi IDP đã tiếp quản | Cần migration/export hoàn chỉnh |
| Adapter/facade | Một API nhận request và route tới backend cũ/mới | Client không thể đổi cùng lúc | Facade có thể trở thành coupling mới |

### 4.1. Shadow mode

IDP đọc cùng input với quy trình cũ và tạo ra:
- Proposed resource plan.
- Policy decision.
- Quota calculation.
- Metadata mapping.
- Expected workflow steps.

Không thực hiện side effect. So sánh output với kết quả của legacy process. Ghi diff, lý do và false positive. Shadow mode hữu ích để phát hiện thiếu field, policy mismatch và provider assumptions trước khi cho IDP ghi.

### 4.2. Dual-run nhưng chỉ một writer

Nếu cần chạy hai implementation để so sánh, hãy xác định một writer có thẩm quyền. Ví dụ:
- Legacy pipeline thực hiện deploy.
- IDP chạy dry-run và so sánh rendered manifest.
- Kết quả diff được ghi lại.
- Không cho IDP deploy cho đến khi acceptance criteria đạt.

Không gọi hai lần create database chỉ để xem provider trả kết quả giống nhau.

### 4.3. Parallel isolated

Pilot có thể chạy trên sandbox hoặc tenant riêng, có quota và cleanup. Không dùng resource production thật làm bản sao thử nghiệm nếu chưa có data/traffic plan. Parallel isolated cho phép đo hiệu năng, nhưng không chứng minh hoàn toàn hành vi production vì policy, quota và dependency có thể khác.

### 4.4. Strangler theo capability

Chuyển từng capability độc lập:
- Service registration trước.
- Repository creation tiếp theo.
- CI/CD onboarding sau.
- Resource provisioning theo provider.
- Secrets/identity sau khi security controls sẵn sàng.
- Production deployment cuối cùng nếu yêu cầu cao.

Mỗi capability có routing, owner và source of truth riêng. Một team có thể dùng IDP cho repository nhưng tiếp tục quy trình cũ cho database trong thời gian giới hạn.

## 5. Định tuyến request giữa path cũ và IDP

Developer không nên tự đoán nên dùng ticket hay portal. Routing phải dựa trên policy, eligibility và migration state.

### 5.1. Routing decision

~~~mermaid
flowchart TD
    A["Developer gửi request"] --> B["Xác định tenant, capability, environment"]
    B --> C{"Đã đủ điều kiện dùng IDP?"}
    C -->|Có| D["Định tuyến tới IDP workflow"]
    C -->|Chưa| E{"Có legacy exception hợp lệ?"}
    E -->|Có| F["Định tuyến legacy path và ghi exception"]
    E -->|Không| G["Chặn request và tạo migration/support action"]
    D --> H["Ghi operation ID và source of truth"]
    F --> I["Ghi legacy request ID và owner"]
~~~

Điều kiện eligibility có thể gồm:
- Team đã có owner/catalog metadata.
- Template/profile phù hợp.
- Provider/region được hỗ trợ.
- Quota và policy đủ.
- Identity mapping hợp lệ.
- Team đã hoàn thành onboarding/training cần thiết.
- Support/on-call đã biết quy trình.

### 5.2. Một request chỉ có một execution owner

Mỗi logical request cần:
- Request ID.
- Execution path: IDP hoặc LEGACY.
- Capability.
- Tenant/team/environment.
- Owner.
- Idempotency/correlation key.
- Routing decision và policy version.
- Timestamp.
- State.
- Migration cohort.

Nếu request được route qua facade, facade phải ghi backend target và giữ idempotency identity xuyên suốt. Không để request timeout rồi client submit lại qua path còn lại.

### 5.3. Legacy request đã tồn tại

Khi chuyển một team:
- Không tự động import và chạy lại mọi ticket cũ.
- Phân loại queued, approved, in-progress, completed và cancelled.
- Giữ request đang chạy ở execution owner hiện tại đến terminal state, trừ khi có migration protocol.
- Request mới sau cutover đi theo IDP.
- Link legacy record với catalog/workflow ID khi có thể.
- Reconcile resource side effects trước khi đóng ticket.

### 5.4. Routing phải hiển thị được cho người dùng

Portal có thể nêu:
- “Team của bạn đã chuyển sang IDP cho repository creation.”
- “Database production vẫn yêu cầu approval path hiện tại.”
- “Request này đang được xử lý bởi quy trình cũ; theo dõi tại mã yêu cầu…”
- “Bạn cần hoàn tất owner registration trước khi dùng self-service.”

Thông điệp phải chỉ rõ next action và support owner.

## 6. Source of truth khi hai hệ thống cùng tồn tại

Đây là phần quan trọng nhất của coexistence. Cần xác định authority theo từng loại dữ liệu và từng field.

| Data/attribute | Authority trong giai đoạn chuyển đổi | Hệ thống còn lại |
|---|---|---|
| Service ID | Catalog primary | Legacy registry giữ reference |
| Owner/team | Catalog hoặc ownership registry đã chọn | Legacy record tham chiếu |
| Resource existence/state | Provider/runtime | Catalog ghi observed state |
| Desired configuration | Git/config repo hoặc approved IDP spec | Legacy config chỉ read/reference |
| Workflow status | Hệ thống đang execution request | Hệ thống kia hiển thị projection |
| Approval decision | Approved change/approval service | IDP enforce hoặc link |
| IAM effective access | Identity/policy authority | Portal hiển thị decision |
| Deployment revision | Runtime/controller evidence | CI/CD history tham chiếu |
| Audit actor/action | Audit authority | Legacy/IDP giữ correlation |

Không dùng “hệ thống mới luôn đúng” làm nguyên tắc chung. Provider là authority về resource existence; catalog là authority về owner; workflow engine là authority về operation lifecycle; IAM là authority về effective access.

### 6.1. Field-level authority

Một record có thể có nhiều field từ các authority khác nhau. Ví dụ catalog record:
- serviceId: catalog.
- ownerTeam: ownership registry.
- providerResourceId: provider adapter/ledger sau verify.
- desiredProfile: IDP request.
- observedStatus: provider/runtime.
- workflowId: orchestrator.
- approvalRef: approval service.

Ghi nguồn, timestamp và version cho các field quan trọng. Khi conflict, dùng field-level rule thay vì ghi đè cả record.

### 6.2. Không dual-write hai source of truth

Nếu hai hệ thống đều có thể sửa owner hoặc resource config:
- Một bên phải là writer chính.
- Bên kia nhận event/projection.
- Nếu cần chuyển ownership, có explicit transfer operation.
- Transfer có precondition, version, audit và reconciliation.
- Không dùng last-write-wins nếu hai thay đổi có ý nghĩa khác nhau.

### 6.3. Eventual consistency và reconciliation

Trong thời gian coexistence, projection có thể trễ. Định nghĩa:
- Event schema/version.
- Correlation ID.
- Ordering/sequence.
- Retry/DLQ.
- Freshness budget.
- Conflict handling.
- Reconciliation cadence.
- Owner khi drift vượt threshold.

UI cần đánh dấu stale/unknown thay vì hiển thị trạng thái cũ như current.

## 7. Quản lý workflow đang chạy trong lúc cutover

Chuyển path khi workflow còn side effect là rủi ro cao.

### 7.1. Cutover boundary

Một cách an toàn:
1. Xác định thời điểm T và cohort chuyển.
2. Ngừng nhận request mới qua legacy path trong scope.
3. Giữ worker cũ xử lý request đã nhận.
4. Theo dõi đến terminal state hoặc đưa vào migration queue.
5. Reconcile external side effects.
6. Import metadata/reference cần thiết.
7. Enable IDP routing cho request mới.
8. Verify không còn legacy writer ngoài exception.
9. Chuyển legacy path sang read-only khi điều kiện đạt.

### 7.2. In-flight workflow disposition

| Legacy state | Cách xử lý gợi ý |
|---|---|
| Draft/not submitted | Yêu cầu tạo lại qua IDP sau khi eligibility đạt |
| Submitted/queued | Giữ legacy owner hoặc cancel an toàn trước khi re-submit |
| Approved/not started | Giữ approval nếu payload/scope không đổi và policy cho phép; nếu không re-approve |
| Running | Để path hiện tại hoàn tất hoặc dùng migration protocol riêng |
| Partial/unknown | Reconcile side effects trước mọi retry |
| Succeeded | Import/reference metadata, không chạy lại |
| Failed terminal | Phân loại nguyên nhân và quyết định retry path |
| Cancelled | Giữ history và tạo request mới nếu cần |

Không chuyển một workflow RUNNING sang IDP bằng cách copy state string. Cần chuyển operation identity, provider references, attempts, checkpoint và idempotency contract nếu execution engine hỗ trợ.

### 7.3. Draining legacy queue

Đặt:
- Queue owner.
- Maximum drain deadline.
- Retry/dead-letter policy.
- Priority.
- Backpressure.
- Manual review cho unknown.
- Điều kiện queue empty có ý nghĩa.

Queue empty không chứng minh không còn side effect chưa được ghi. Phải đối chiếu workflow store và provider inventory.

## 8. Giữ tương thích API, schema và client

Trong giai đoạn migration, portal, CLI, API clients và legacy scripts có thể phát hành theo nhịp khác nhau.

### 8.1. Compatibility contract

Cần quản lý:
- API version.
- Request/response schema.
- Stable resource IDs.
- Enum/status semantics.
- Error codes.
- Idempotency behavior.
- Authentication/authorization.
- Pagination/filtering.
- Event schema.
- Deprecation date.
- Supported client versions.

### 8.2. Adapter/facade

Facade có thể giữ contract ổn định trong khi route tới legacy hoặc IDP backend. Nhưng facade cần:
- Explicit routing policy.
- One execution owner.
- Stable correlation/idempotency.
- Audit target.
- Error normalization.
- Timeout/unknown semantics.
- Capability-level migration state.
- Sunset plan.

Không để facade chứa business logic và exceptions vô hạn; nếu logic tăng liên tục, nó trở thành platform thứ hai cần vận hành.

### 8.3. Backward-compatible evolution

Một quy trình:
1. Thêm field optional hoặc endpoint version mới.
2. Consumer cũ tiếp tục hoạt động.
3. Consumer mới đọc field mới.
4. Emit metrics về client versions.
5. Chuyển writer/authority.
6. Deprecate old field/endpoint.
7. Gỡ sau khi usage và exception về zero theo policy.

Không đổi enum hoặc status meaning tại chỗ nếu client cũ hiểu sai. Dùng version hoặc mapping rõ ràng.

## 9. Data migration và identity mapping

Dữ liệu legacy có thể không sạch hoặc thiếu stable identifiers.

### 9.1. Data mapping

Ví dụ:
- Legacy application name → serviceId.
- Cost center → owner/team.
- Repository URL → repository reference.
- Cloud account/resource name → provider resource ID.
- Ticket ID → request/workflow correlation.
- Environment label → canonical environment.
- Approval record → approval reference.
- Legacy status → normalized lifecycle state.

### 9.2. Migration quality gates

- Unique service IDs.
- Owner resolution coverage.
- Tenant/account/region mapping.
- Resource identity exactness.
- Dependency references.
- Lifecycle/tombstone handling.
- Timestamp/timezone normalization.
- Duplicate detection.
- Invalid/unknown field report.
- Privacy/security review.

Không auto-map owner dựa trên tên gần giống. Mapping mơ hồ cần owner xác nhận.

### 9.3. Import không đồng nghĩa ownership transfer

Một resource có thể được import vào catalog nhưng vẫn được quản lý bởi Terraform repository của team. Ghi rõ:
- Catalog visibility.
- Desired-state owner.
- Execution owner.
- Drift/remediation authority.
- Retirement owner.

Chỉ chuyển ownership sau khi có handoff và xác nhận controller cũ đã ngừng quản lý hoặc được cấu hình để không tranh chấp.

## 10. Tránh hai controller cùng quản lý một resource

Coexistence dễ gây conflict khi Terraform, Kubernetes operator, IDP controller hoặc script đều reconcile cùng field.

### 10.1. Ownership boundary theo resource/field

Ví dụ:
- IDP quản lý namespace labels, quota và baseline policies.
- Application team quản lý deployment spec trong namespace.
- Cloud IaC quản lý network foundation.
- IDP adapter tạo database instance nhưng team quản lý schema/migration.
- Secret manager quản lý secret version; workload chỉ consume reference.

Ghi rõ resource-level hoặc field-level ownership. Một resource có thể có nhiều contributor nhưng chỉ một authority cho mỗi mutable field.

### 10.2. Drift detection

Phát hiện:
- Terraform state drift.
- Controller reconciliation loop.
- Manual console changes.
- Legacy pipeline overwrites.
- Config repo change chưa apply.
- IDP desired state khác actual provider state.

Không auto-reconcile nếu hai controller đang tranh chấp. Trước hết xác định owner và chuyển một bên sang observe/read-only.

### 10.3. Handoff protocol

Một handoff có thể gồm:
1. Inventory current resource.
2. Xác định controller/identity đang quản lý.
3. Capture desired/actual config.
4. Import resource vào target state.
5. Verify target controller chỉ quản lý field được giao.
6. Disable old writer hoặc narrow scope.
7. Reconcile và monitor.
8. Ghi owner, generation và rollback plan.

## 11. Policy, approval và security trong giai đoạn cùng tồn tại

Hai path không được tạo ra hai mức bảo vệ khác nhau cho cùng một action.

### 11.1. Policy parity

So sánh:
- Identity authentication.
- Tenant/team scope.
- Role and permission.
- Approval requirement.
- Quota/cost guardrail.
- Network/security baseline.
- Encryption/secret handling.
- Audit fields.
- Data retention.
- Break-glass behavior.

Legacy path không được trở thành bypass cho policy mới. Nếu IDP enforce policy nhưng ticket/manual path không có equivalent control, migration phải giữ approval gate hoặc bổ sung control trước cutover.

### 11.2. Approval mapping

Approval cũ có thể gắn với ticket/payload cụ thể. Không tự động tái sử dụng khi:
- Resource type/region thay đổi.
- Configuration diff thay đổi.
- Owner/tenant thay đổi.
- Policy version mới yêu cầu review.
- Approval đã hết hạn hoặc bị revoke.

Lưu approval reference, payload hash, scope, actor và policy version.

### 11.3. Least privilege

- Dùng identity riêng cho legacy và IDP path.
- Giới hạn provider permissions theo capability.
- Thu hồi credential cũ sau cutover.
- Không chia sẻ token giữa hai execution systems.
- Audit mọi action từ adapter/facade.
- Kiểm tra cross-tenant isolation.
- Có break-glass nhưng time-bound và review sau sử dụng.

## 12. Fallback và behavior khi IDP unavailable

Trong thời gian coexistence, legacy path có thể là fallback nhưng không phải lúc nào cũng an toàn.

### 12.1. Fallback decision

Trước khi route sang legacy, xác minh:
- Request chưa được IDP accepted hay đã có operation ID?
- Side effect có thể đã xảy ra không?
- Legacy path có cùng policy/approval?
- Có cùng idempotency identity hoặc correlation mapping?
- Resource ownership có rõ?
- Có nguy cơ duplicate?
- Fallback được phép theo migration state?

Nếu IDP trả UNKNOWN sau provider timeout, không gửi cùng yêu cầu qua legacy path bằng một request ID mới. Reconcile trước.

### 12.2. Fallback matrix

| IDP condition | Legacy fallback | Behavior |
|---|---|---|
| Portal UI unavailable, API healthy | Có thể dùng approved API/CLI | Giữ cùng contract |
| IDP API unavailable trước accept | Chỉ nếu policy cho phép | Route một lần, ghi audit |
| Request accepted, status query lỗi | Không tạo request legacy mới | Tra operation/reconcile |
| Provider side effect UNKNOWN | Không | Giữ UNKNOWN, điều tra |
| Policy engine unavailable | Không bypass | Fail-safe theo action |
| Catalog read-only | Có thể xem snapshot | Không sửa ownership bằng legacy |
| IDP degraded một capability | Chỉ capability độc lập/exception | Hiển thị route và owner |
| Security incident | Tùy incident commander | Freeze mutation hoặc emergency path |

### 12.3. Fallback cần được diễn tập

Test cả trường hợp chuyển sang legacy và quay lại IDP. Xác minh:
- Không có hai writer.
- Request ID/idempotency được giữ.
- Approval/policy không bị bỏ qua.
- Resource state reconcile được.
- Developer biết request đang ở đâu.

## 13. Migration waves và eligibility

Chuyển theo wave giúp giới hạn blast radius và học từ nhóm đầu.

### 13.1. Wave selection

Chọn cohort dựa trên:
- Service criticality.
- Architecture complexity.
- Team readiness.
- Template/provider coverage.
- Ownership/data quality.
- Compliance requirements.
- Change frequency.
- Legacy dependency count.
- Support/on-call maturity.
- Business calendar/change freeze.

Pilot đầu tiên nên đủ đại diện để tìm lỗi, nhưng có rollback path và owner sẵn sàng.

### 13.2. Wave readiness scorecard

| Dimension | Evidence |
|---|---|
| Ownership | Team/service owner đã xác minh |
| Metadata | Catalog record và dependencies đầy đủ |
| Template | Golden path phù hợp |
| Provider | Resource types/regions được hỗ trợ |
| IAM | Roles, groups và identity mapping đúng |
| Policy | Policy/approval parity đạt |
| Workflow | In-flight request đã disposition |
| Data | Legacy records đã map/reconcile |
| Support | Runbook, escalation và on-call |
| Observability | SLI, dashboards và alerts |
| Rollback | Cutback/fallback đã test |
| Training | Developer/owner đã biết path mới |

Không dùng tổng điểm cao để che một blocker critical. Ví dụ IAM chưa đúng là no-go dù các dimension khác đạt.

### 13.3. Wave lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> DISCOVERY
    DISCOVERY --> SHADOW
    SHADOW --> PILOT
    PILOT --> DUAL_AVAILABLE
    DUAL_AVAILABLE --> IDP_PREFERRED
    IDP_PREFERRED --> IDP_ONLY
    IDP_ONLY --> LEGACY_READ_ONLY
    LEGACY_READ_ONLY --> RETIRED
    SHADOW --> BLOCKED
    PILOT --> ROLLBACK
    DUAL_AVAILABLE --> ROLLBACK
    ROLLBACK --> DISCOVERY
    BLOCKED --> DISCOVERY
~~~

Một wave có thể dừng ở BLOCKED nếu thiếu capability hoặc policy. Rollback đưa wave về trạng thái an toàn đã xác định; không nhất thiết quay toàn bộ tổ chức về legacy.

## 14. Lập migration plan theo capability

Một migration plan nên chia theo capability, team cohort và environment.

| Phase | Việc cần làm | Exit criteria |
|---|---|---|
| Discovery | Inventory, owner, path, dependencies | Scope và source of truth rõ |
| Shadow | So sánh policy/plan/output | Sai lệch được giải thích và chấp nhận |
| Pilot | Chuyển một cohort nhỏ | Task success và safety đạt |
| Dual available | Cho phép chọn path theo eligibility | Routing và audit hoạt động |
| Preferred | IDP là mặc định, legacy exception | Adoption/quality ổn định |
| IDP only | Chặn request mới qua legacy | Không còn legacy writer ngoài exception |
| Read-only | Giữ history và tra cứu | Data/reference export verified |
| Retired | Gỡ integration/credential/job | Cleanup và audit hoàn tất |

### 14.1. Không chuyển mọi capability cùng lúc

Một đội có thể chuyển catalog và repository trước nhưng giữ production approval ở hệ thống cũ. Điều đó hợp lệ nếu:
- Ranh giới rõ.
- Request link được giữa hai hệ thống.
- Owner không bị mất.
- Không có dual-write conflict.
- Có target date/exit condition.

### 14.2. Dependency-aware sequencing

Ví dụ:
1. Identity/team mapping.
2. Catalog and ownership.
3. Template/repository.
4. CI pipeline.
5. Non-production resources.
6. Secrets and observability.
7. Deployment.
8. Production promotion.
9. Retirement/cleanup.

Thứ tự phụ thuộc architecture; không thể deploy service từ template nếu chưa có owner, identity và policy.

## 15. Cutover và rollback

Cutover là thay đổi execution authority, không chỉ thay link trong portal.

### 15.1. Cutover checklist

- Cohort và capability được xác định.
- Eligibility/owner verified.
- In-flight requests đã disposition.
- Legacy queue/worker boundary rõ.
- Source of truth được chốt.
- Resource inventory baseline được capture.
- Policy/approval parity đạt.
- API/client compatibility được kiểm tra.
- Routing rule và feature flag sẵn sàng.
- Monitoring, support và rollback owner sẵn sàng.
- Communication đã gửi.
- Cutover window và abort criteria đã duyệt.

### 15.2. Rollback trigger

Có thể rollback nếu:
- Critical task success giảm dưới threshold.
- Duplicate/unsafe side effect xuất hiện.
- Cross-tenant authorization failure.
- Policy/approval bypass.
- Workflow UNKNOWN tăng quá budget.
- Provider adapter gây outage.
- Data mapping sai hoặc catalog integrity fail.
- Support/on-call không thể xử lý incident trong RTO.

Rollback phải theo capability/cohort. Không tự động mở legacy writer cho tất cả nếu state đã thay đổi qua IDP.

### 15.3. Rollback sequence

1. Freeze request mới trong cohort.
2. Ghi operation/resource state và current version.
3. Xác định side effects đã xảy ra.
4. Reconcile provider và catalog.
5. Quyết định request nào tiếp tục ở IDP, request nào quay legacy.
6. Chuyển routing bằng feature flag/policy.
7. Đảm bảo chỉ một writer cho từng resource.
8. Verify policy/approval và ownership.
9. Thông báo developer.
10. Theo dõi và ghi incident/recovery evidence.

Rollback không có nghĩa xóa mọi resource được tạo qua IDP. Giữ resource hợp lệ và chuyển ownership có kiểm soát.

## 16. Exception và legacy path có thời hạn

Một số capability chưa thể chuyển vì:
- Provider chưa được hỗ trợ.
- Regulatory/compliance constraint.
- Legacy application không tương thích.
- Data migration chưa đủ tin cậy.
- Team chưa có owner hoặc metadata.
- Production change window bị giới hạn.
- Business dependency yêu cầu quy trình hiện hữu.

Exception là hợp lệ nếu có kiểm soát.

### 16.1. Exception record

~~~yaml
migrationException:
  id: exc-legacy-db-prod-042
  capability: database-provisioning
  team: team-payments
  environment: production
  reason: provider-feature-not-supported-by-idp
  owner: platform-and-dba
  approvedBy: change-authority
  legacyPath: database-request-queue
  controls:
    - existing-approval-policy
    - audit-correlation
    - resource-owner-tag
  createdAt: "2026-12-01T00:00:00Z"
  reviewAt: "2027-01-15T00:00:00Z"
  expiresAt: "2027-02-01T00:00:00Z"
  exitCriteria:
    - provider-adapter-supports-required-feature
    - end-to-end-test-passes
~~~

Đây là pseudo-schema. Không để exception không có owner, review date hoặc exit criteria.

### 16.2. Exception lifecycle

- Requested.
- Risk reviewed.
- Approved/denied.
- Active.
- Review due.
- Renewed with reason.
- Expired.
- Closed after migration.

Exception hết hạn cần chuyển sang review/blocked state; không âm thầm tiếp tục legacy path.

### 16.3. Exception debt

Theo dõi:
- Số exception theo capability/team.
- Tuổi exception.
- Lý do phổ biến.
- Owner và review overdue.
- Risk exposure.
- Effort để hỗ trợ.
- Nguyên nhân IDP chưa đáp ứng.

Nếu nhiều exception có cùng nguyên nhân, có thể đó là gap của platform product chứ không phải thiếu adoption của team.

## 17. Developer experience, training và communication

Coexistence tạo ra câu hỏi “tôi nên dùng đường nào?”. Cần trả lời ngay trong portal và tài liệu.

### 17.1. Communication plan

Thông báo:
- Capability nào đã chuyển.
- Team/tenant nào thuộc wave.
- Ngày hiệu lực.
- Request nào còn ở legacy.
- Link tới path mới.
- Cách xử lý in-flight requests.
- Support/owner.
- Exception process.
- Cutover/rollback status.
- Ngày legacy path chuyển read-only/retired.

### 17.2. Training theo nhiệm vụ

Không chỉ tổ chức buổi giới thiệu portal. Hãy hướng dẫn:
- Tìm template.
- Tạo service và chọn profile.
- Chọn owner/environment.
- Đọc policy/quota feedback.
- Theo dõi workflow và hiểu UNKNOWN/DEGRADED.
- Tìm logs/dashboard.
- Yêu cầu exception.
- Retire resource.
- Tìm support và runbook.

### 17.3. In-product guidance

Portal nên:
- Hiển thị migration state theo capability.
- Nêu path chính và path exception.
- Link legacy record khi đang in-flight.
- Cảnh báo nếu request bị gửi sai path.
- Không tạo form mới nếu capability đã IDP_ONLY.
- Nêu deadline và owner cho exception.
- Hiển thị trạng thái migration mà không lộ internal-only details.

### 17.4. Support readiness

Chuẩn bị:
- FAQ và known limitations.
- Support routing.
- On-call playbook.
- Troubleshooting guide.
- Escalation matrix.
- Feedback channel.
- Office hours/clinic.
- Migration dashboard cho platform team.

## 18. Quản lý dữ liệu và trạng thái trong coexistence

Data migration không chỉ là copy record. Cần bảo đảm semantics và provenance.

### 18.1. Preserve provenance

Với mỗi imported record, lưu:
- Legacy system/source ID.
- Import batch/run ID.
- ImportedAt.
- Mapping version.
- Original status.
- Normalized status.
- Validation result.
- Owner confirmation.
- Reconciliation result.

Không ghi đè nguồn gốc; provenance giúp điều tra và rollback.

### 18.2. Tombstone và deletion

Nếu record bị xóa ở legacy, không nhất thiết xóa catalog record ngay. Cần phân biệt:
- Retired theo business intent.
- Deleted do operator error.
- Missing do export gap.
- Archived.
- Unknown.

Dùng tombstone/version để tránh một import cũ resurrect record đã retire.

### 18.3. Sync contract

Nếu cần sync:
- Direction rõ: one-way hay controlled bidirectional.
- Field ownership.
- Conflict rule.
- Event ordering.
- Retry/DLQ.
- Idempotency.
- Freshness budget.
- Reconciliation.
- Audit.
- Decommission date.

Bidirectional sync làm tăng complexity; chỉ dùng khi business requirement thực sự cần và conflict semantics đã rõ.

## 19. Migration metrics và adoption signals

Đo mức chuyển đổi theo capability và cohort.

### 19.1. Adoption funnel

- Eligible teams.
- Onboarded teams.
- First successful task.
- Repeat usage.
- Critical workflow adoption.
- Legacy exception rate.
- Legacy new-request volume.
- Legacy in-flight backlog.
- Legacy writer count.
- Retired path count.

Không dùng số login làm adoption. Team chỉ được coi active khi hoàn thành task có outcome đã xác minh.

### 19.2. Metrics

| Metric | Cách tính/ý nghĩa |
|---|---|
| Eligible adoption | Team đã dùng IDP / team đủ điều kiện |
| Task completion | Task IDP đạt postconditions / task bắt đầu |
| First-value time | Thời gian từ onboarding tới task đầu tiên thành công |
| Repeat usage | Team quay lại dùng IDP trong kỳ |
| Legacy request share | Request mới đi legacy / tổng request đủ điều kiện |
| Exception rate | Active exceptions / eligible teams hoặc capabilities |
| Migration lead time | Thời gian từ discovery tới IDP_ONLY |
| In-flight drain time | Thời gian xử lý hết request legacy đã nhận |
| Drift rate | Resources có mismatch / resources được đối chiếu |
| Duplicate side effects | Số logical operation tạo resource trùng |
| Support burden | Tickets/office-hour contacts theo task volume |
| Developer satisfaction | SEQ/SUS hoặc survey theo journey |

### 19.3. Segment và guardrails

Segment theo:
- Capability.
- Team cohort.
- Environment/criticality.
- Provider/region.
- Persona/experience.
- Template/profile.

Guardrails:
- Không tăng policy bypass.
- Không tăng duplicate/orphan.
- Không giảm deployment reliability.
- Không tăng incident rate.
- Không mất audit/ownership.
- Không làm task success của nhóm người dùng đặc thù giảm mạnh.

### 19.4. Định nghĩa migration completion

Một team không được tính là migrated chỉ vì đã đăng nhập portal. Completion có thể yêu cầu:
- Critical journeys dùng IDP.
- New requests qua IDP.
- In-flight legacy requests đã disposition.
- Resource ownership được xác minh.
- Legacy writers đã disabled/read-only.
- Exceptions còn lại có owner/expiry.
- Support/on-call sẵn sàng.
- Metrics ổn định trong observation window.

## 20. Governance và migration register

Duy trì một migration register có thể tra cứu theo capability/team.

Các trường gợi ý:
- Capability.
- Team/cohort.
- Current state.
- Target state.
- Eligibility.
- Legacy path.
- IDP path.
- Source of truth.
- In-flight request count.
- Exception count/expiry.
- Owner.
- Cutover date.
- Rollback trigger.
- Readiness evidence.
- Last review.
- Sunset criteria.

### 20.1. Governance review

Theo cadence:
- Review readiness của wave sắp chuyển.
- Review exception sắp hết hạn.
- Review legacy request volume.
- Review drift/duplicate findings.
- Review platform capability gaps.
- Review support burden và developer feedback.
- Approve cutover/read-only/retirement.

### 20.2. Không biến governance thành ticket approval cho mọi thao tác

Governance đặt policy và kiểm tra evidence. Các request thông thường vẫn nên self-service theo guardrails. Chỉ escalate exception, high-risk production changes hoặc ownership conflict.

## 21. Decommission legacy path an toàn

Legacy path chỉ được đóng khi không còn workload phụ thuộc hoặc có migration/retention plan.

### 21.1. Sunset criteria

- IDP capability đạt functional/security acceptance.
- Eligible teams đã onboard.
- New legacy request volume bằng zero trong observation window.
- In-flight queue đã drained hoặc disposition.
- Resource ownership và metadata được reconcile.
- Legacy integrations/writers đã disabled.
- Audit/history được export/retained.
- Credentials/service accounts được revoke.
- Scheduled jobs/webhooks không còn gọi legacy path.
- Support documentation đã cập nhật.
- Rollback window kết thúc.
- Business/technical owner sign-off.

### 21.2. Read-only trước khi delete

Chuyển legacy UI/API sang read-only trong khoảng thời gian phù hợp:
- Cho phép tra cứu lịch sử.
- Link tới IDP record/workflow.
- Export evidence.
- Chặn mutation.
- Hiển thị ngày shutdown.
- Theo dõi access còn lại.

Sau khi xác nhận không có consumer, mới gỡ:
- Credentials.
- Webhooks.
- Scheduled jobs.
- Queue subscriptions.
- Firewall rules.
- Database/compute.
- DNS/routes.
- Monitoring alerts.
- License/subscription.

### 21.3. Archive và retention

Giữ request history, approvals, audit và mapping theo retention policy. Decommission service không đồng nghĩa xóa audit/legal records. Archive cần access control, integrity và retrieval test.

## 22. Runbook: chuyển một capability từ legacy sang IDP

1. Xác định capability, team cohort và current legacy path.
2. Inventory inputs, outputs, data, permissions và dependencies.
3. Chọn source of truth cho từng field/resource.
4. Xác nhận IDP support, policy parity và provider coverage.
5. Chạy shadow mode và so sánh output.
6. Fix gaps; lập migration exception nếu cần.
7. Chọn pilot team và environment.
8. Capture baseline resource/workflow inventory.
9. Disposition in-flight legacy requests.
10. Chốt cutover time, routing rule và rollback trigger.
11. Chuyển request mới sang IDP.
12. Giữ legacy worker cho request đã nhận.
13. Reconcile provider/resource/catalog state.
14. Verify task completion và support readiness.
15. Chuyển legacy path sang read-only sau exit criteria.
16. Revoke legacy writer credentials và cleanup integration.
17. Archive evidence và cập nhật migration register.
18. Review metrics trong observation window.

## 23. Runbook: xử lý conflict giữa legacy và IDP

1. Freeze mutation cho resource/capability bị conflict.
2. Ghi resource ID, tenant, owner, generation và cả hai operation IDs.
3. Xác định writer nào được policy cho phép.
4. Thu thập desired/recorded/actual state.
5. Kiểm tra provider audit và workflow history.
6. Xác định side effects đã xảy ra.
7. Không dùng last-write-wins để chọn state.
8. Tạo reconciliation plan và impact assessment.
9. Chỉ định owner/approver.
10. Apply một writer/authority duy nhất.
11. Verify provider, catalog, workflow và audit.
12. Sửa routing/guardrail để ngăn conflict lặp lại.
13. Cập nhật exception/migration register.

## 24. Kiểm thử coexistence trước cutover

| Test | Scenario | Expected result |
|---|---|---|
| Routing eligibility | Team đã onboard | Request đi IDP |
| Legacy exception | Team có exception hợp lệ | Request đi legacy và audit exception |
| Expired exception | Exception hết hạn | Legacy request bị chặn hoặc review |
| Single writer | Hai path cùng nhận logical request | Chỉ một execution owner |
| Duplicate submit | Client retry qua path khác | Idempotency/reconciliation ngăn duplicate |
| In-flight legacy | Workflow đang RUNNING khi cutover | Giữ execution owner hoặc migration protocol |
| Legacy queue drain | Queue có job cũ | Không skip/duplicate |
| Source of truth | Owner thay đổi từ một path | Projection cập nhật, không dual-write |
| Field conflict | Hai path đổi cùng field | Conflict được phát hiện, không last-write-wins |
| Resource ownership | Terraform và IDP controller cùng tồn tại | Field/resource boundary rõ |
| Policy parity | Cùng action qua hai path | Equivalent security/approval controls |
| Approval mapping | Legacy approval payload thay đổi | Approval cũ không được tái sử dụng |
| Fallback before accept | IDP unavailable trước durable accept | Fallback theo policy, một request |
| Unknown after accept | IDP timeout sau provider call | Không route sang legacy request mới |
| Rollback | Pilot có unsafe side effect | Freeze, reconcile và cutback theo cohort |
| Read-only legacy | Legacy path đã cutover | History đọc được, mutation bị chặn |
| Client compatibility | CLI cũ gọi API version cũ | Contract/version behavior đúng |
| Data import | Legacy records thiếu owner | Unresolved mapping, không auto-assign |
| Tombstone | Record đã retire xuất hiện trong import cũ | Không resurrect |
| Multi-tenant routing | Request team A truy cập resource team B | Authorization deny |
| Metrics | Task hoàn tất qua IDP | Event/funnel đúng, không double count |
| Sunset | Không còn legacy consumers | Credentials/jobs/integrations có thể gỡ |
| Archive retrieval | Legacy app đã retired | Audit/history truy xuất được |

### 24.1. Cutover acceptance tests

Trước khi chuyển production cohort:
- New request route đúng.
- In-flight request có disposition.
- Một writer cho mỗi resource.
- Owner/tenant/policy đúng.
- Workflow status có correlation.
- Provider side effects được verify.
- Fallback không tạo duplicate.
- Support/on-call có thể tra cứu.
- Rollback path đã diễn tập.
- Developer hoàn thành critical task.

## 25. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Giữ hai path không có thời hạn | Legacy tiếp tục tồn tại vô hạn | Migration register và sunset date |
| Cho hai hệ thống cùng ghi | Drift và lost update | One writer, field-level authority |
| Chuyển mọi team cùng lúc | Blast radius lớn | Wave và eligibility |
| Tắt legacy trước khi xử lý in-flight | Workflow bị mất hoặc side effect mồ côi | Drain/disposition |
| Chuyển workflow bằng cách copy status | Mất attempts/provider IDs/idempotency | Migration protocol hoặc để path cũ hoàn tất |
| Fallback sau UNKNOWN | Duplicate resource | Reconcile trước route khác |
| Legacy path bypass policy | Security control không đồng nhất | Policy parity và audit |
| Approval cũ dùng cho payload mới | Change không được duyệt | Approval hash/scope/version |
| Import record không có owner | Catalog sai ownership | Unresolved state và owner confirmation |
| Catalog import bị coi là ownership transfer | Hai controller tranh chấp | Explicit handoff |
| Không đo legacy volume | Không biết migration có tiến triển | Funnel và request share |
| Chỉ đo login/adoption | Usage không đồng nghĩa task success | Verified completion |
| Exception không có expiry | Permanent bypass | Owner/review/exit criteria |
| Facade chứa quá nhiều special case | Tạo platform coupling mới | Keep routing thin, retire adapters |
| Không kiểm tra rollback | Không thể cut back an toàn | Rehearse per cohort/capability |
| Xóa legacy ngay sau cutover | Mất audit và reference | Read-only/archive phase |
| Revoke credentials quá muộn | Legacy path tiếp tục mutate | Sunset checklist |
| Revoke credentials quá sớm | In-flight jobs fail | Drain and verify first |

## 26. Checklist quản lý coexistence

Trước mỗi migration wave, xác nhận:

1. **Capability scope:** biết chính xác workflow nào chuyển và workflow nào còn legacy?
2. **Current-state map:** tools, owners, data, approvals và dependencies đã inventory?
3. **Target operating model:** responsibility/support boundary rõ?
4. **Authority:** source of truth theo field/resource được chốt?
5. **Routing:** eligibility, exception và one execution owner?
6. **In-flight:** queued/running/partial/unknown requests có disposition?
7. **Compatibility:** API/schema/status/client versions tương thích?
8. **Data:** stable IDs, mapping, provenance, tombstone và reconciliation?
9. **Resource control:** legacy controller/writer đã handoff hoặc narrow scope?
10. **Security:** IAM, policy, approval, audit và secret parity?
11. **Shadow:** output differences đã được giải thích?
12. **Pilot:** cohort, canary, support và rollback owner sẵn sàng?
13. **Developer experience:** portal nói rõ path, state, next action và help?
14. **Metrics:** task completion, legacy share, exception, drift và support burden?
15. **Fallback:** chỉ route khi request chưa accepted hoặc có migration contract?
16. **Cutover:** time, freeze, queue drain và exit criteria?
17. **Rollback:** trigger, state reconciliation và single-writer restore?
18. **Exception:** owner, reason, approval, review date, expiry, exit criteria?
19. **Sunset:** read-only, archive, credential revoke, jobs/webhooks cleanup?
20. **Evidence:** decision log, test result, sign-off và migration register?

### Bài tập thực hành: chuyển service creation từ ticket và script sang IDP theo từng wave

Một tổ chức có 40 đội phát triển:
- 15 đội tạo repository qua script riêng.
- 12 đội yêu cầu database bằng ticket.
- 8 đội deploy qua Jenkins pipeline tự quản lý.
- 5 đội đã dùng portal IDP pilot.
- Service catalog mới chỉ có metadata của một nửa số service.
- Terraform state do từng đội sở hữu.
- Production changes cần approval của change authority.
- Một số provider/region chưa được IDP hỗ trợ.

Hãy thiết kế:

**A — Capability map:** mô tả current journey, legacy tools, owners, dependencies và target IDP capability cho repository, database, deployment, catalog và approval.

**B — Operating model:** xác định responsibility, support boundary, source of truth và writer cho từng field/resource.

**C — Coexistence pattern:** chọn shadow, dual-run compare, parallel isolated, strangler hoặc cutover cho từng capability; giải thích rủi ro.

**D — Routing:** thiết kế eligibility, team cohort, capability state và exception path; bảo đảm một logical request chỉ có một execution owner.

**E — In-flight handling:** phân loại draft/queued/running/partial/unknown/succeeded/failed legacy requests; định nghĩa drain, resume, reconcile và re-submit.

**F — Data/resource handoff:** map service IDs, owner, provider resource IDs, Terraform state, workflow IDs, approval references và tombstones; xác định khi nào import không đồng nghĩa ownership transfer.

**G — Policy/security parity:** so sánh IAM, approval, quota, secrets, audit và production controls giữa hai path.

**H — Cutover/rollback:** xây readiness scorecard, cutover checklist, rollback triggers, state reconciliation và read-only/sunset criteria.

**I — Adoption metrics:** đo eligible adoption, verified task completion, legacy request share, exception age, drift, duplicate side effects, support burden và migration lead time.

**J — Validation:** lập ít nhất 20 test cho routing, exception expiry, single writer, in-flight workflow, unknown outcome, fallback, approval mapping, policy parity, field conflict, Terraform handoff, tombstone, rollback, read-only legacy và sunset.

Đầu ra cần có capability inventory, target operating model, source-of-truth matrix, routing decision flow, wave plan, exception register, in-flight disposition, cutover/rollback runbooks, migration dashboard, test matrix và sunset plan. Đánh giá thành công khi mỗi team biết **quy trình nào đang có hiệu lực, request mới đi đâu, ai sở hữu resource, cách xử lý công việc đang chạy và điều kiện để đóng hẳn path cũ** mà không tạo duplicate hoặc làm suy yếu policy.

**Coexistence là một giai đoạn chuyển đổi có thời hạn và có authority rõ ràng.** Khi IDP và quy trình cũ được phân ranh theo capability, request có một execution owner, dữ liệu có source of truth, workflow đang chạy được xử lý có chủ đích và từng wave có tiêu chí cutover/sunset, tổ chức có thể chuyển đổi dần mà vẫn giữ hoạt động ổn định, audit đầy đủ và trải nghiệm developer nhất quán.

