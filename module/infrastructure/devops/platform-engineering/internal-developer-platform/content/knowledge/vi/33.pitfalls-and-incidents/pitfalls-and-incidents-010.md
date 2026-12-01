# Trừu tượng hóa quá nhiều khiến người dùng không hiểu giới hạn và không thể chẩn đoán

Internal Developer Platform (IDP) được xây dựng để developer không phải tự học mọi chi tiết của Git hosting, CI/CD, cloud, Kubernetes, secrets, networking và observability trước khi tạo một service. Platform team gom các thao tác lặp lại thành catalog, template, self-service API và golden path để giảm cognitive load, chuẩn hóa bảo mật và rút ngắn thời gian đưa service vào production.

Nhưng abstraction có thể đi quá xa. Một nút “Deploy” duy nhất có thể che giấu cluster, region, quota, approval, network policy, runner capacity và provider API. Một trạng thái “Failed” chung chung có thể che mất nguyên nhân thật là image pull denied, cloud quota exhausted, policy deny hay provider timeout. Developer không biết giới hạn nào đang áp dụng, không thể tự xử lý và phải mở ticket cho platform team. Khi đó IDP đã giảm số bước nhìn thấy nhưng tăng thời gian chẩn đoán và chi phí hỗ trợ.

Bài thuộc chương **Sai lầm và sự cố**, mô-đun **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Mục tiêu của mô-đun là thiết kế Internal Developer Platform như một sản phẩm nội bộ giúp developer tự tạo service, cấp tài nguyên và triển khai qua các lộ trình chuẩn. Abstraction tốt phải đơn giản hóa thao tác thường ngày, đồng thời giữ cho giới hạn, trạng thái, quyền và nguyên nhân lỗi có thể hiểu và kiểm chứng.

**Nguyên tắc cốt lõi:** ẩn chi tiết triển khai không cần thiết, nhưng không che giấu constraint ảnh hưởng quyết định; chuẩn hóa hành vi nhưng giữ lại evidence và provider context; đưa giới hạn vào contract; trả lỗi có nguyên nhân và bước tiếp theo; cung cấp diagnostics theo từng lớp; cho phép escape hatch có kiểm soát; đo khả năng developer tự hoàn thành và tự chẩn đoán, không chỉ số lần bấm nút.

## 1. Dấu hiệu abstraction đã đi quá xa

Một số triệu chứng thường xuất hiện:
- Developer chỉ thấy “Deployment failed” nhưng không biết bước nào lỗi.
- Portal nói “Resource unavailable” mà không chỉ ra quota, region hay policy.
- Một API chung nhận mọi loại workload nhưng không biểu diễn khác biệt về storage, network hoặc runtime.
- Platform team phải tra log nội bộ để trả lời câu hỏi mà người dùng có thể tự kiểm tra.
- Developer không biết operation đang chờ approval, queue, provider hay đang chạy.
- Mọi lỗi từ provider bị chuyển thành một mã lỗi generic.
- Tài liệu chỉ mô tả golden path và không nói giới hạn hoặc unsupported cases.
- Workaround chính thức là nhờ platform engineer chạy lệnh thủ công.
- Người dùng không thể biết mình có quyền thực hiện hành động hay cần approver nào.
- Khi abstraction lỗi, không có cách lấy provider request ID hoặc diagnostic bundle.

Một abstraction tốt giảm số khái niệm cần học. Một abstraction xấu loại bỏ cả thông tin cần thiết để đưa ra quyết định và giải quyết sự cố.

## 2. Mục tiêu của abstraction: giảm công việc lặp lại, không xóa thực tế

Abstraction nên giúp developer:
- Chọn intent ở mức nghiệp vụ, ví dụ tạo API service hoặc provision database.
- Dùng defaults an toàn và đã được kiểm thử.
- Không phải tự viết lại IAM, network policy, CI workflow hoặc telemetry.
- Nhìn thấy lựa chọn được hỗ trợ và các giới hạn.
- Hiểu trạng thái operation và biết cách tiếp tục.
- Tự tìm nguyên nhân lỗi phổ biến mà không cần quyền admin.

Abstraction không nên giả vờ rằng mọi workload giống nhau, mọi provider có cùng capability hoặc mọi operation hoàn tất tức thì. Một interface đơn giản vẫn có thể phơi bày quota, approval, region, data class và failure state dưới dạng dễ hiểu.

## 3. Phân biệt giảm độ phức tạp và che giấu giới hạn

| Giảm độ phức tạp hữu ích | Che giấu giới hạn nguy hiểm |
| --- | --- |
| Tạo network policy theo profile đã kiểm thử | Không cho biết profile chỉ hỗ trợ một số egress patterns |
| Tự động tạo pipeline chuẩn | Không hiển thị runner architecture và quota |
| Chọn database từ catalog đã chuẩn hóa | Không nêu engine/version/storage/region được hỗ trợ |
| Tự động cấu hình secret reference | Không cho biết TTL, rotation và identity scope |
| Gom nhiều bước thành một operation | Không cho biết operation đang chờ hay thất bại ở bước nào |
| Chuẩn hóa lỗi thành taxonomy chung | Xóa mất provider code, request ID và reason |

Một cách kiểm tra hữu ích: nếu người dùng gặp một trường hợp ngoài happy path, abstraction có cung cấp đủ thông tin để họ hiểu vì sao và chọn bước tiếp theo không? Nếu không, nó có thể đang che giấu constraint.

## 4. Bản đồ các lớp abstraction trong IDP

Một IDP thường có nhiều lớp:

~~~mermaid
flowchart TD
    DEV["Developer intent"] --> UX["Portal / CLI / API"]
    UX --> CONTRACT["Platform capability contract"]
    CONTRACT --> ORCH["Workflow / policy / catalog"]
    ORCH --> ADAPTER["Provider adapters"]
    ADAPTER --> PROVIDER["Git / CI / Cloud / Kubernetes / Secrets"]
    PROVIDER --> STATE["Observed resource state"]
    STATE --> ADAPTER
    ADAPTER --> ORCH
    ORCH --> DIAG["Operation status / diagnostics / evidence"]
    DIAG --> UX
~~~

Mỗi lớp cần có boundary rõ:
- Interface diễn đạt intent và options.
- Contract mô tả capability, limits, states và errors.
- Orchestrator điều phối policy và workflow.
- Adapter ánh xạ semantics của provider.
- Provider thực thi và trả observed state.
- Diagnostics nối các lớp bằng operation/correlation identity.

Nếu chỉ có đường đi xuống mà không có đường evidence quay lại, người dùng sẽ thấy abstraction như một hộp đen.

## 5. Constraint nào cần được hiển thị?

Các giới hạn ảnh hưởng trực tiếp tới quyết định cần có mặt trong UI/API/docs:
- Region và availability zone được hỗ trợ.
- Runtime, language, framework và version.
- CPU, memory, storage, IOPS và network limits.
- Quota theo tenant, account, project và resource type.
- Concurrency, rate limit và queue capacity.
- Approval requirement và change window.
- Data classification, residency và retention.
- Network ingress/egress, private endpoint và DNS constraints.
- Secret TTL, rotation và workload identity support.
- Provider capability hoặc feature chưa được hỗ trợ.
- Thời gian provisioning dự kiến và eventual consistency.
- Chi phí ước lượng, budget và overage conditions.

Không cần đưa toàn bộ chi tiết vào màn hình đầu tiên. Nhưng người dùng phải có cách xem chính xác trước khi commit một hành động có side effect.

## 6. Thiết kế capability contract minh bạch

Một capability contract nên mô tả:
1. Intent và đối tượng được tạo/quản lý.
2. Inputs, defaults và validation rules.
3. Supported/partial/unsupported capabilities.
4. Quota, limits và capacity dependencies.
5. Authorization, approvals và tenant scope.
6. Operation states và thời gian chờ dự kiến.
7. Retry, idempotency và cancellation semantics.
8. Failure taxonomy và diagnostic references.
9. Version compatibility và deprecation.
10. Owner, support path và escalation.

Ví dụ contract cho database provisioning cần cho biết engine/version, region, size tiers, backup/retention, network access, quota, approval, expected provisioning time và cách xử lý khi provider trả timeout sau khi đã tạo resource.

## 7. Công bố capability matrix thay vì giả định mọi provider tương đương

Khi platform hỗ trợ nhiều provider hoặc workload, biểu diễn khác biệt rõ ràng:

| Capability | Provider A | Provider B | Cách hiển thị |
| --- | --- | --- | --- |
| Private networking | Supported | Partial | Nêu điều kiện và giới hạn |
| Multi-zone database | Supported | Unsupported | Disable option ở B, giải thích lý do |
| Dynamic credentials | Supported | Supported | Nêu TTL và renewal semantics |
| Deployment approval | Provider-native | Platform-managed | Nêu nguồn approval record |
| Artifact attestation | Supported | Partial | Hiển thị evidence thiếu |
| Regional failover | Limited regions | Manual | Nêu region và thao tác cần thiết |

Không làm phẳng capability matrix thành một checkbox “Available”. Nếu capability chỉ hoạt động với một số region, tier hoặc account, điều kiện đó phải hiển thị.

## 8. Giới hạn phải xuất hiện trước khi người dùng commit

Có ba thời điểm hiển thị:
- **Discover:** cho biết lựa chọn nào tồn tại và ai đủ điều kiện.
- **Configure:** kiểm tra quota, policy, compatibility và cost trước submit.
- **Execute:** hiển thị operation state, provider constraint và bước tiếp theo.

Ví dụ, nếu tenant chỉ còn quota cho hai database nhỏ, form nên hiển thị remaining quota và size tiers khả dụng trước khi người dùng submit. Nếu quota thay đổi giữa validate và provision, API vẫn phải kiểm tra lại ở thời điểm thực thi và trả lỗi có thể hành động.

Không dùng validation ở frontend làm nguồn sự thật duy nhất; quota và policy phải được enforce ở server.

## 9. Phân biệt hard limit, soft limit và advisory limit

| Loại | Ý nghĩa | Hành vi |
| --- | --- | --- |
| Hard limit | Không thể vượt theo policy/provider | Chặn request và giải thích |
| Soft limit | Có thể vượt với approval hoặc exception | Hiển thị approver và quy trình |
| Advisory limit | Khuyến nghị để bảo vệ cost/performance | Cảnh báo, nêu tác động |
| Dynamic capacity | Phụ thuộc tải/quota hiện thời | Hiển thị trạng thái và retry guidance |
| Unknown | Chưa xác minh được | Không hứa khả năng; yêu cầu kiểm tra |

Không gọi mọi giới hạn là “quota”. Một policy cap, provider quota, concurrency cap và budget threshold có cơ chế khác nhau. Phải nói rõ loại giới hạn, phạm vi, thời điểm reset và owner có thể điều chỉnh.

## 10. Giải thích quota và capacity theo đúng phạm vi

Một thông báo quota hữu ích trả lời:
- Quota nào đã đạt?
- Phạm vi là tenant, project, account, region hay toàn provider?
- Current usage và allowed limit là bao nhiêu?
- Khi nào quota reset hoặc capacity có thể giải phóng?
- Có thể request increase hay dùng size/profile khác không?
- Ai là owner/approver?
- Operation đã được nhận hay bị từ chối trước khi tạo?

Không hiển thị con số không đáng tin nếu usage sync bị trễ. Gắn lastUpdatedAt hoặc ghi “ước lượng” và kiểm tra lại ở server khi submit.

## 11. Trạng thái operation không nên bị ép thành một nhãn chung

Một workflow dài có nhiều trạng thái khác nhau:
- VALIDATING: kiểm tra input và policy.
- ACCEPTED: request đã được lưu bền vững.
- QUEUED: chờ capacity.
- WAITING_APPROVAL: cần người duyệt.
- RUNNING: worker đang thực thi.
- WAITING_PROVIDER: provider đang xử lý bất đồng bộ.
- RETRYING: retry theo policy.
- SUCCEEDED: hoàn tất và đã xác minh.
- FAILED: thất bại đã xác định.
- CANCELED: đã hủy theo semantics.
- NEEDS_RECONCILIATION: side effect có thể đã xảy ra nhưng chưa xác minh.
- UNKNOWN: chưa đủ bằng chứng về kết quả.

Nếu tất cả đều thành “In progress” hoặc “Failed”, developer không biết có nên chờ, approve, retry hay liên hệ support.

## 12. Error message cần có nguyên nhân và hành động tiếp theo

Một lỗi tốt thường có:
- Tóm tắt dễ hiểu.
- Bước hoặc capability bị lỗi.
- Reason code ổn định.
- Điều kiện hoặc limit bị vi phạm.
- Hành động người dùng có thể thực hiện.
- Correlation ID/operation ID.
- Provider request reference khi an toàn.
- Link tới runbook hoặc docs đúng ngữ cảnh.
- Chỉ rõ retry có an toàn không.

Ví dụ kém: “Provision failed. Contact support.”

Ví dụ tốt: “Database creation chưa được thực hiện vì quota database của project đã đạt 10/10. Request bị từ chối trước khi tạo resource. Chọn project có quota còn trống hoặc gửi yêu cầu tăng quota; tham chiếu: op-12345.”

Ví dụ tốt phải phản ánh evidence thực tế. Không nói quota đã đạt nếu provider trả timeout hoặc permission denied.

## 13. Chuẩn hóa error taxonomy nhưng giữ nguyên provider evidence

Platform có thể ánh xạ lỗi thành taxonomy:
- VALIDATION_ERROR.
- AUTHENTICATION_REQUIRED.
- AUTHORIZATION_DENIED.
- POLICY_BLOCKED.
- QUOTA_EXCEEDED.
- RATE_LIMITED.
- CAPACITY_UNAVAILABLE.
- DEPENDENCY_TIMEOUT.
- PROVIDER_ERROR.
- CONFLICT.
- UNKNOWN_OUTCOME.
- INTERNAL_PLATFORM_ERROR.

Kèm provider name, provider error code, request ID, HTTP status, operation step và sanitized message. Không thay toàn bộ provider error bằng “Internal error”. Giữ raw evidence trong log/audit có quyền truy cập; hiển thị thông tin đã redacted cho developer.

## 14. Diagnostics phải đi xuyên suốt từ portal tới provider

Một operation cần các định danh liên kết:
- Request ID từ entry point.
- Correlation ID xuyên service.
- Operation ID cho workflow dài.
- Idempotency key cho logical mutation.
- Trace ID/span IDs cho distributed tracing.
- Provider request ID/resource ID.
- Change/approval reference nếu có.

~~~mermaid
sequenceDiagram
    participant D as Developer
    participant P as Portal/API
    participant O as Orchestrator
    participant W as Worker
    participant V as Provider
    D->>P: Create service + request ID
    P->>O: Validate and accept
    O-->>D: Operation ID
    O->>W: Enqueue with correlation ID
    W->>V: Provider request
    V-->>W: Error + provider request ID
    W->>O: Failure evidence and step
    O-->>P: Operation state + diagnostic reference
    P-->>D: Actionable error and support bundle ID
~~~

Không tạo correlation ID mới ở mỗi hop mà không lưu quan hệ parent/child. Nếu không ghép được request với provider call, support phải tìm log bằng timestamp và đoán.

## 15. Diagnostic bundle và self-service troubleshooting

Một diagnostic bundle có thể chứa:
- Operation ID, request/correlation/trace IDs.
- Timestamp, timezone và duration.
- API/template/policy/adapter versions.
- Operation step và state transition history.
- Sanitized input summary.
- Policy decision/reason code.
- Provider name, endpoint class, request ID và response code.
- Retry count, queue wait và timeout budget.
- Resource references và observed state.
- Relevant runbook links.

Không đưa token, secret, private key, PII hoặc raw payload nhạy cảm vào bundle. Cho developer xem phần đã redacted; phần nhạy cảm chỉ dành cho người có quyền và được audit.

## 16. Progressive disclosure: đơn giản ở đầu, sâu khi cần

Một giao diện tốt có thể có nhiều mức:
- **Default view:** intent, recommended profile, owner, estimate và các lựa chọn phổ biến.
- **Advanced options:** runtime, size, region, network profile, retention và deployment strategy.
- **Limits and compatibility:** quota, unsupported feature, version matrix và approval.
- **Diagnostics:** operation steps, provider reason, logs/trace reference.
- **Raw provider details:** chỉ hiển thị có kiểm soát cho người cần điều tra.

Progressive disclosure giúp màn hình đầu không quá tải, nhưng thông tin không được giấu khỏi người cần nó. Mỗi lựa chọn nâng cao cần giải thích tác động và ai chịu trách nhiệm.

## 17. Golden path phải có giới hạn và exception path

Golden path nên nói:
- Workload nào được hỗ trợ.
- Assumptions về runtime/network/storage/identity.
- Default resource size và quota.
- SLO/availability tier.
- Approval và compliance requirements.
- Những gì template tự động tạo.
- Những gì developer vẫn phải sở hữu.
- Khi nào cần platform review hoặc custom path.

Exception path cần có quy trình rõ, không biến thành “mở ticket rồi chờ”. Ghi requirement chưa được hỗ trợ, owner, risk, compensating control, review date và hướng cải tiến golden path nếu nhu cầu lặp lại.

## 18. Safe escape hatch: cho phép đi sâu mà không bỏ guardrail

Escape hatch là đường thao tác ngoài golden path khi có nhu cầu hợp lệ. Nó cần:
- Eligibility và role rõ.
- Scope theo service/tenant/environment.
- JIT access và approval cho mutation nhạy cảm.
- Policy validation và audit.
- Change record và rollback plan.
- Expiry cho quyền tạm.
- Drift detection và reconciliation.
- Owner chịu trách nhiệm sau thao tác.

Không cho phép bypass security policy chỉ vì abstraction chưa hỗ trợ. Nếu platform thiếu capability, escape hatch phải là một workflow được kiểm soát và có kế hoạch đưa nhu cầu phổ biến trở lại platform.

## 19. Ownership boundary: ai chịu trách nhiệm phần nào?

| Lớp | Platform team | Developer/service owner |
| --- | --- | --- |
| Portal/API availability | Sở hữu | Báo lỗi và cung cấp context |
| Golden path/template | Sở hữu defaults và version | Chọn option, giữ service config đúng |
| Provider integration | Adapter, auth pattern, reliability | Cung cấp service-specific requirements |
| Application code | Cung cấp path/tooling | Sở hữu code và runtime behavior |
| Resource policy | Định nghĩa/enforce baseline | Tuân thủ và xin exception |
| Observability platform | Cung cấp collector/standard | Instrument business behavior |
| Incident | Platform component incidents | Application incidents, phối hợp khi shared |
| Cost | Cung cấp metering/guardrails | Chịu trách nhiệm usage theo ownership model |

Abstraction không được khiến ownership mơ hồ. Nếu một deployment lỗi do image không tồn tại, developer cần thấy và sửa được; nếu lỗi do adapter dùng sai token scope, platform team cần nhận ownership.

## 20. Documentation phải mô tả giới hạn, không chỉ happy path

Mỗi capability page nên có:
- Supported workload/profile.
- Required inputs và defaults.
- Quota/limits và cách xem usage.
- Region/provider availability.
- Approval và permission model.
- Expected duration và async states.
- Common errors và troubleshooting.
- Retry/cancel semantics.
- Unsupported scenarios.
- Owner/support/escalation.
- Version/deprecation policy.

Documentation gắn version với API/template/adapter. Không để tài liệu nói về capability mới trong khi user đang dùng template cũ mà không có dấu hiệu nhận biết.

## 21. Observability dành cho developer và platform operator

Developer cần biết trạng thái và bước tiếp theo; operator cần biết nguyên nhân hệ thống. Thiết kế hai góc nhìn cùng một evidence:
- Developer view: operation timeline, status, reason, action, support reference.
- Operator view: metrics, logs, traces, provider response, policy evaluation, queue and worker state.

Không bắt developer có quyền truy cập log tập trung hoặc cloud console. Đồng thời, không tạo dashboard operator mà không có cách liên kết tới operation ID hiển thị trong portal.

## 22. Troubleshooting theo lớp thay vì mò toàn hệ thống

Một cây chẩn đoán có thể đi theo:

~~~mermaid
flowchart TD
    A["Operation failed or stalled"] --> B{"Operation accepted?"}
    B -->|No| C["Validate input, auth, policy, quota"]
    B -->|Yes| D{"Current operation state?"}
    D -->|QUEUED| E["Queue age, capacity, admission"]
    D -->|WAITING_APPROVAL| F["Approver and approval policy"]
    D -->|RUNNING| G["Worker, step timeout, dependency"]
    D -->|WAITING_PROVIDER| H["Provider operation and request ID"]
    D -->|UNKNOWN| I["Reconcile before retry"]
    C --> J["Actionable result"]
    E --> J
    F --> J
    G --> J
    H --> J
    I --> J
~~~

Cây này giúp phân biệt request bị từ chối trước khi nhận với operation đã được lưu. Không yêu cầu người dùng retry nếu chưa biết side effect đã xảy ra hay chưa.

## 23. Anti-pattern: một nút làm mọi thứ nhưng không có plan preview

Một nút “Create environment” có thể đồng thời tạo namespace, database, secrets, DNS, runner và network rule. Nếu không có plan preview, developer không biết:
- Resource nào sẽ được tạo.
- Chi phí/quota nào bị tiêu thụ.
- Region/account nào được dùng.
- Approval nào cần thiết.
- Resource nào có thể xóa khi thất bại.
- Điều gì đã được tạo nếu operation dừng giữa chừng.

Cải thiện bằng plan/diff, cost/quota estimate, operation steps và cleanup/compensation policy trước khi commit.

## 24. Anti-pattern: một trạng thái duy nhất cho mọi failure

“Failed” không đủ để phân biệt:
- Validation fail.
- Policy denied.
- Queue full.
- Approval timeout.
- Provider 429.
- Provider timeout với outcome unknown.
- Worker crash.
- Resource created nhưng catalog update thất bại.

Dùng state machine và failure taxonomy có version. Hiển thị retryability và next action. Với UNKNOWN_OUTCOME, yêu cầu reconcile trước retry.

## 25. Anti-pattern: abstraction giả định provider đồng nhất

Hai cloud provider có thể khác về:
- Quota scope và reset.
- IAM role semantics.
- Network model.
- Database engine/feature.
- Async operation lifecycle.
- Error code và retry behavior.
- Resource deletion/consistency.
- Availability zones và region coverage.

Không cố biến khác biệt thành một boolean. Canonical contract có thể chuẩn hóa intent chung nhưng phải có capability metadata và provider-specific extension. Nếu không hỗ trợ, nói rõ UNSUPPORTED hoặc PARTIAL.

## 26. Anti-pattern: chỉ platform team hiểu hệ thống

Nếu chỉ platform engineer biết cách:
- Đọc operation logs.
- Tìm provider request ID.
- Kiểm quota và policy decision.
- Phân biệt queue wait với provider wait.
- Reconcile resource sau timeout.
- Chọn retry hay không retry.

thì self-service đang thất bại ở khâu chẩn đoán. Đầu tư vào user-facing status, diagnostic bundle, runbook theo lỗi và training cho service owner. Không nhất thiết mở toàn bộ log; cần mở đúng evidence an toàn.

## 27. Anti-pattern: generic error để tránh lộ chi tiết

Bảo mật không đồng nghĩa mọi lỗi đều phải thành “Something went wrong”. Có thể redaction secret và internal endpoint nhưng vẫn hiển thị:
- Permission denied và quyền nào cần có.
- Policy rule ID/reason đã được công bố.
- Quota scope và limit.
- Provider request reference.
- Correlation ID.
- Retryability.
- Owner và escalation path.

Không hiển thị internal stack trace, credential, private URL hoặc dữ liệu tenant khác. Phân tầng thông tin theo role và giữ nguyên evidence trong audit store.

## 28. Thiết kế lại abstraction theo chu trình intent → plan → execute → explain

Một flow tốt:
1. Developer chọn intent và workload profile.
2. Platform resolve defaults, compatibility, quota và policy.
3. Hiển thị plan/diff và tác động quan trọng.
4. Developer xác nhận hoặc xin approval.
5. API tạo operation có idempotency key.
6. Orchestrator chạy các step và lưu evidence.
7. UI hiển thị timeline, trạng thái và reason.
8. Khi lỗi, đưa ra action hoặc diagnostic bundle.
9. Developer/operator xử lý và resume/reconcile theo contract.

~~~mermaid
flowchart LR
    I["Intent"] --> P["Plan + constraints"]
    P --> A["Approval / confirm"]
    A --> E["Execute operation"]
    E --> X["Explain status + evidence"]
    X --> R["Resolve / resume / reconcile"]
    R --> E
~~~

Đây là cách giữ abstraction ở mức intent mà không biến execution thành hộp đen.

## 29. Versioning cho abstraction contract

Khi thay đổi abstraction:
- Version API schema và operation state.
- Ghi template/policy/adapter version vào operation.
- Giữ compatibility window cho CLI/SDK cũ.
- Không đổi semantics của field/state âm thầm.
- Thêm error code trước khi consumer phụ thuộc.
- Công bố deprecation và migration path.
- Giữ raw provider evidence để điều tra lịch sử.
- Test consumer contract và async workers đang xử lý operation cũ.

Nếu portal hiển thị “Provisioning” theo semantics mới nhưng worker cũ phát state cũ, diagnostics có thể sai. Version metadata cần đi cùng operation xuyên queue và callback.

## 30. Đo abstraction có đang giúp developer không?

Đừng đo chỉ số lượng thao tác được ẩn. Theo dõi:
- Time-to-first-success.
- Task completion rate.
- Self-service completion without manual intervention.
- Time-to-diagnose và time-to-recover.
- Support tickets per successful workflow.
- Tỷ lệ lỗi có actionable reason.
- Tỷ lệ retry không cần thiết/duplicate operation.
- Số bước manual sau khi dùng template.
- Tỷ lệ capability được hiểu đúng trong usability test.
- Escape hatch frequency và lý do.
- Unsupported/exception rate.
- Developer satisfaction và confidence.

Nếu số click giảm nhưng ticket tăng và time-to-diagnose dài hơn, abstraction chưa tạo ra trải nghiệm tốt.

## 31. Thiết kế usability test cho giới hạn và diagnostics

Đưa cho developer các tình huống:
- Quota đã hết.
- Region không hỗ trợ profile.
- Policy deny vì thiếu owner metadata.
- Provider trả 429.
- Operation đang WAITING_APPROVAL.
- Provider timeout nhưng resource có thể đã tạo.
- Secret hết TTL.
- Template version không tương thích.

Quan sát họ có thể trả lời:
1. Điều gì vừa xảy ra?
2. Vì sao?
3. Điều gì đang bị ảnh hưởng?
4. Có nên retry không?
5. Ai có thể giải quyết?
6. Làm sao tiếp tục an toàn?

Nếu người dùng phải hỏi người thiết kế để hiểu màn hình, cần sửa contract/UI/error/docs.

## 32. Review abstraction trước khi phát hành

Dùng các câu hỏi:
- Có intent rõ và user persona cụ thể không?
- Abstraction giảm thao tác lặp lại nào?
- Có workload nào không phù hợp không?
- Limits/capabilities có được công bố trước commit?
- Error taxonomy có đủ reason và action?
- Provider evidence có thể truy vết?
- Operation state có thể giải thích?
- Quota, timeout, retry và eventual consistency có rõ?
- Có safe escape hatch và ownership?
- Docs có unsupported cases và support boundary?
- Có thể debug mà không cần quyền admin?
- Metrics có đo time-to-diagnose và support burden?

Không phát hành một abstraction mới nếu không trả lời được cách người dùng sẽ xử lý failure path.

## 33. Runbook: developer không thể chẩn đoán operation lỗi

1. Thu operation ID, service/tenant scope và timestamp.
2. Kiểm operation state và version metadata.
3. Xác định request bị reject trước acceptance hay đã enqueue.
4. Đọc failure taxonomy, policy reason và provider request reference.
5. Kiểm quota, approval, queue age và dependency health.
6. Xác định retryability và idempotency semantics.
7. Nếu outcome unknown, reconcile provider state trước retry.
8. Tạo diagnostic bundle đã redacted.
9. Giao owner theo boundary: platform, provider hay service.
10. Cập nhật user-facing error/docs nếu thiếu thông tin khiến incident phải escalated.

## 34. Runbook: abstraction che giấu giới hạn và gây sự cố lặp lại

1. Thu thập các ticket/incident có cùng capability.
2. Phân loại constraint bị che: quota, region, policy, capacity, version hay provider semantics.
3. Xác định bước nào người dùng không thể nhìn thấy hoặc không có evidence.
4. Thêm capability/limit metadata vào contract.
5. Bổ sung validation trước commit và server-side enforcement.
6. Thêm reason code, operation step và provider correlation.
7. Cập nhật portal/docs với progressive disclosure.
8. Thêm self-diagnostic và safe escape path nếu cần.
9. Chạy usability test với developer chưa tham gia thiết kế.
10. Đo lại ticket rate, time-to-diagnose và successful self-service.

## 35. Ma trận fault tests cho abstraction và diagnostics

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Quota hard limit reached | Hiển thị scope, usage, limit và next action |
| Soft limit cần approval | Nêu approver/exception path |
| Provider capability unsupported | Trả UNSUPPORTED/PARTIAL, không giả thành success |
| Provider 429 | Hiển thị rate limited, retry guidance và provider reference |
| Policy deny | Có reason code và owner có thể giải quyết |
| Operation waiting in queue | Hiển thị QUEUED và queue context phù hợp |
| Provider timeout sau side effect | UNKNOWN/NEEDS_RECONCILIATION, không retry mù |
| Worker crash giữa workflow | Timeline chỉ ra step cuối và recovery state |
| Secret TTL hết | Nêu identity/secret reference và rotate/renew path |
| Region không hỗ trợ profile | Chặn trước commit và gợi ý region/profile hợp lệ |
| API version cũ | Compatibility/deprecation message rõ |
| Diagnostic bundle chứa secret | Redaction test chặn export |
| Correlation ID mất giữa worker | Trace continuity test phát hiện |
| Shared provider outage | Không làm sai trạng thái capability khác |
| UI ẩn nút nhưng API vẫn nhận mutation | Backend policy vẫn enforce |
| Generic error không có reason | Contract/usability test fail |
| Quota cache stale | Gắn freshness và server revalidation |
| Escape hatch vượt policy | Deny và audit |
| Operation ID truy cập cross-tenant | Authorization deny |
| Platform team không cần tra log để trả lời lỗi phổ biến | Self-diagnosis usability goal đạt |

## 36. Bài tập tình huống

### Bài 1 — Nút Deploy không có lựa chọn

Developer bấm Deploy nhưng không biết workload sẽ chạy ở cluster/region nào.

**Gợi ý:** hiển thị deployment target, environment, region/profile và policy constraints trong plan trước khi xác nhận. Default có thể được chọn sẵn nhưng phải giải thích.

### Bài 2 — Mọi lỗi đều thành Failed

Một database operation timeout và provider có thể đã tạo database.

**Gợi ý:** biểu diễn UNKNOWN/NEEDS_RECONCILIATION, lưu provider request ID và hướng dẫn lookup trước retry.

### Bài 3 — Quota bị ẩn tới cuối workflow

Developer điền form dài rồi mới nhận quota exceeded.

**Gợi ý:** hiển thị quota usage và size eligibility ở bước configure, nhưng server vẫn revalidate khi commit để tránh race.

### Bài 4 — Abstraction không hỗ trợ workload stateful

Template chỉ hỗ trợ stateless nhưng portal vẫn cho chọn persistent storage tự do.

**Gợi ý:** capability matrix và validation rõ; unsupported path phải bị chặn hoặc chuyển sang exception review có owner.

### Bài 5 — Platform team phải tra log cho mọi ticket

Developer chỉ gửi ảnh chụp “Something went wrong”.

**Gợi ý:** hiển thị operation ID, reason code, timestamp, step, retryability và diagnostic bundle đã redacted; hướng dẫn copy support reference.

### Bài 6 — Provider B khác semantics Provider A

API chuẩn hóa trả success cho cả hai dù Provider B chưa hỗ trợ multi-zone.

**Gợi ý:** capability PARTIAL/UNSUPPORTED, không giả lập semantics; hiển thị điều kiện theo provider/region và test contract.

### Bài 7 — Escape hatch bị dùng thường xuyên

Hầu hết team phải gọi platform engineer để chỉnh network rule.

**Gợi ý:** phân tích nhu cầu lặp lại; tạo network profile được policy kiểm soát hoặc cải tiến golden path. Escape hatch cần scope, approval, audit và drift reconciliation.

### Bài 8 — Error message tiết lộ dữ liệu nhạy cảm

Provider error chứa token hoặc internal endpoint được hiển thị nguyên văn.

**Gợi ý:** tách public sanitized reason khỏi restricted raw evidence; redaction trước UI/export và kiểm thử secret scanning.

### Bài 9 — Developer không biết operation đang chờ approval

Portal hiển thị “In progress” trong nhiều giờ.

**Gợi ý:** state WAITING_APPROVAL, hiển thị approver group, thời gian chờ và cách escalate; không để user retry tạo operation mới.

### Bài 10 — Abstraction được xem là thành công vì giảm click

Số bước giảm nhưng ticket và time-to-diagnose tăng.

**Gợi ý:** đo task completion, support burden, actionable errors và self-diagnosis; redesign progressive disclosure và diagnostic flow.

## 37. Checklist tránh trừu tượng hóa quá mức

1. Abstraction bắt đầu từ developer intent và task thực tế.
2. Có workload/profile được hỗ trợ và unsupported cases rõ.
3. Capability matrix giữ khác biệt provider/region/tier.
4. Hard, soft, advisory và dynamic limits được phân biệt.
5. Quota/capacity có scope, freshness và next action.
6. Constraint quan trọng xuất hiện trước khi commit.
7. Server-side validation/policy là nguồn enforce cuối.
8. Operation state phân biệt queued, approval, provider wait, failure và unknown.
9. Error có reason code, step, action và retryability.
10. Provider code/request ID được giữ trong evidence đã kiểm soát.
11. Request, correlation, trace và operation IDs liên kết xuyên lớp.
12. Diagnostic bundle được redacted và có access control.
13. Portal có progressive disclosure thay vì giấu advanced constraints.
14. Golden path mô tả assumptions, limits và ownership.
15. Escape hatch có scope, approval, audit, expiry và reconciliation.
16. Ownership boundary giữa platform/provider/service owner rõ.
17. Documentation có quota, errors, unsupported cases và support path.
18. Developer có thể xem operation timeline mà không cần admin log access.
19. Version metadata đi cùng operation và async worker.
20. Có usability tests cho quota, policy, timeout và provider failures.
21. Đo time-to-diagnose, self-service success và support tickets.
22. Không dùng click count làm thước đo duy nhất.
23. Generic errors và UNKNOWN outcome được kiểm thử riêng.
24. Có runbook cho diagnosis và abstraction redesign.
25. Review abstraction khi provider, quota, workload hoặc policy thay đổi.

## Ghi nhớ

**Abstraction tốt làm cho công việc dễ hơn nhưng vẫn giải thích được giới hạn và failure.** Nó gom các bước lặp lại, áp defaults an toàn và chuẩn hóa contract; nó không xóa khác biệt provider, quota, policy, region, async state hay ownership. Developer cần biết operation đã được nhận chưa, đang ở bước nào, vì sao thất bại và hành động nào an toàn tiếp theo.

Với Internal Developer Platform, hãy **bắt đầu từ intent → công bố capability và constraints → preview plan → thực thi có operation identity → giải thích state/error bằng evidence → cung cấp diagnostics và escape path có kiểm soát → đo self-service và time-to-diagnose**. Nhờ vậy platform có thể đơn giản hóa trải nghiệm developer mà không biến hệ thống thành hộp đen chỉ platform team mới hiểu.
