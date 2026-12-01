# Tích hợp công cụ hiện có trước khi cân nhắc thay thế diện rộng

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Một tổ chức thường đã có nhiều công cụ phục vụ vòng đời phần mềm: source control, CI/CD, artifact registry, infrastructure as code, secrets, observability, ticketing, identity, cloud console và hệ thống quản lý chi phí. Những công cụ này có thể được các team sử dụng lâu năm, chứa dữ liệu quan trọng và đã tích hợp với quy trình vận hành hiện tại.

Khi xây dựng IDP, phản xạ thay thế toàn bộ toolchain bằng một bộ công cụ mới có thể tạo ra chi phí chuyển đổi lớn, làm gián đoạn delivery và buộc nhiều team thay đổi cùng lúc. Một hướng tiếp cận thực tế là tích hợp các công cụ đang có trước, tạo trải nghiệm self-service và workflow thống nhất ở phía trên, sau đó đánh giá từng thành phần dựa trên bằng chứng. Chỉ cân nhắc thay thế khi có vấn đề rõ ràng về năng lực, chi phí, bảo mật, khả năng mở rộng hoặc trải nghiệm mà tích hợp không giải quyết được.

Tích hợp trước không có nghĩa phải giữ mọi công cụ mãi mãi. Nó giúp tổ chức tạo giá trị sớm, bảo toàn đầu tư hiện có, giảm rủi ro migration và thu thập dữ liệu thực tế trước khi đưa ra quyết định thay thế.

## 1. Vì sao nên bắt đầu bằng tích hợp?

Toolchain hiện tại thường phản ánh nhiều năm lựa chọn kỹ thuật và tổ chức. Mỗi công cụ có thể đang giữ một phần trạng thái quan trọng: repository, build history, artifact, deployment record, secrets, alerts, approval hoặc cost allocation. Thay công cụ có thể đòi hỏi chuyển dữ liệu, đổi quyền, cập nhật automation và huấn luyện người dùng.

Tích hợp giúp IDP giải quyết một vấn đề thường gặp: developer phải tự điều phối nhiều hệ thống để hoàn thành một tác vụ. Portal có thể cung cấp một điểm vào thống nhất, còn adapter và workflow gọi các hệ thống chuyên trách phía sau.

### Giá trị của cách tiếp cận tích hợp

- **Giảm gián đoạn:** team tiếp tục dùng quy trình và công cụ đã vận hành trong khi IDP bổ sung lớp self-service.
- **Tạo giá trị sớm:** có thể tự động hóa một tác vụ có ma sát cao mà chưa cần migration diện rộng.
- **Bảo toàn dữ liệu và lịch sử:** build, deployment, incident và audit history vẫn ở hệ thống đang sở hữu chúng.
- **Giảm lock-in mới:** IDP định nghĩa contract ổn định giữa developer experience và công cụ thực thi.
- **Học từ usage thực tế:** platform team biết công cụ nào đáp ứng tốt, chỗ nào cần adapter và chỗ nào thực sự thiếu năng lực.
- **Chia nhỏ rủi ro:** mỗi integration có thể được triển khai, quan sát và thay đổi độc lập.

### Tích hợp không tự động làm toolchain đơn giản

Nếu portal chỉ gom nhiều link hoặc tạo thêm một lớp form nhưng vẫn yêu cầu developer nhập lại cùng dữ liệu, trải nghiệm chưa được cải thiện. IDP cần điều phối workflow, chuẩn hóa metadata, kiểm tra trạng thái và xử lý lỗi giữa các hệ thống. Một lớp tích hợp tốt làm giảm số thao tác và giúp người dùng hiểu tác vụ đang ở bước nào.

## 2. Bắt đầu bằng inventory công cụ và workflow hiện tại

Trước khi thiết kế integration, cần biết tổ chức đang dùng gì, công cụ nào là nguồn sự thật, ai sở hữu và workflow nào phụ thuộc vào nó. Không nên bắt đầu từ danh sách sản phẩm muốn mua hoặc thay thế.

### Inventory theo capability

| Capability | Công cụ hiện có thường gặp | Dữ liệu/trạng thái quan trọng |
|---|---|---|
| Source control | Git hosting, repository management | Repository, branch, PR, permission, webhook |
| CI | Build server, hosted CI runner | Build definition, execution, logs, test result |
| CD/GitOps | Deployment controller, release tool | Desired revision, rollout, environment state |
| Artifact | Container/package registry | Artifact digest, provenance, retention |
| IaC | Terraform/OpenTofu, cloud templates | State, plan, module, provider configuration |
| Identity/access | SSO, directory, IAM | Principal, group, role, token, policy |
| Secrets/certificates | Secret manager, PKI | Secret reference, lease, certificate status |
| Observability | Metrics, logs, traces, alerting | Telemetry, dashboard, alert, incident |
| Ticketing/approval | ITSM, issue tracker | Request, approval, change record |
| Cost/FinOps | Billing export, cost platform | Usage, allocation, budget, forecast |
| Runtime/platform | Kubernetes, cloud services, VM platform | Resource, quota, workload and health state |

### Mô tả workflow thay vì chỉ liệt kê tool

Với mỗi capability, hãy mô tả một tác vụ đầu-cuối:

1. Developer bắt đầu ở đâu?
2. Họ phải cung cấp thông tin gì và nhập ở bao nhiêu nơi?
3. Hệ thống nào xác thực identity và quyền?
4. Hệ thống nào là nguồn sự thật cho trạng thái?
5. Ai hoặc thành phần nào thực hiện hành động?
6. Kết quả được phản ánh ở đâu?
7. Khi lỗi, ai nhận cảnh báo và ai có thể retry?
8. Có bước thủ công hoặc ticket nào đang gây chờ đợi?

Ví dụ, tạo một environment có thể bắt đầu bằng ticket, sau đó operator tạo cloud resource bằng IaC, pipeline deploy ứng dụng, người vận hành cập nhật DNS và gửi thông tin cho developer. IDP có thể điều phối các bước đó thành một workflow tự phục vụ mà vẫn gọi công cụ chuyên trách hiện tại.

### Ghi nhận mức độ phụ thuộc và chủ sở hữu

Inventory nên lưu owner của từng công cụ, mức độ critical, API/automation sẵn có, SLA, chi phí, contract, dữ liệu được lưu và các consumer. Một công cụ không có API ổn định hoặc không có owner rõ có thể tạo rủi ro integration lớn hơn một công cụ có giao diện cũ nhưng contract tốt.

## 3. Lập capability map và tìm điểm tích hợp có giá trị

Capability map mô tả năng lực mà developer cần, không phụ thuộc một sản phẩm cụ thể. Đây là cách tránh thiết kế IDP quanh tên của một vendor.

Ví dụ capability “deploy service to staging” có thể cần:

- Xác thực người dùng và team membership.
- Kiểm tra service ownership và environment policy.
- Lấy artifact đã được build và xác minh.
- Tạo deployment request.
- Gọi deployment controller.
- Theo dõi rollout và health.
- Ghi kết quả về service catalog.
- Gửi notification và link tới logs/dashboard.

Một workflow có thể chạm nhiều tool nhưng developer chỉ cần tương tác với một entry point. Capability map cho biết những integration nào thực sự cần thiết và phần nào có thể được chuẩn hóa bởi IDP.

### Ưu tiên theo giá trị và độ khả thi

| Tiêu chí | Câu hỏi |
|---|---|
| Developer friction | Tác vụ có nhiều thao tác lặp, chờ đợi hoặc chuyển ngữ cảnh không? |
| Frequency | Tác vụ xảy ra thường xuyên tới mức nào? |
| Business impact | Tác vụ có ảnh hưởng delivery, reliability, security hoặc cost không? |
| Integration readiness | Công cụ có API, event, CLI hoặc automation interface ổn định không? |
| Ownership | Có owner và support path rõ không? |
| Risk | Integration có thể tạo side effect, quyền rộng hoặc failure mode mới nào? |
| Reuse | Capability có thể phục vụ nhiều team và service không? |

Nên ưu tiên workflow thường xuyên, ma sát cao, có contract tương đối ổn định và có owner hợp tác. Một integration ít được dùng nhưng có blast radius lớn cần được xử lý theo cách tiếp cận risk-first, không chỉ dựa vào tần suất.

## 4. Quyết định build, buy, integrate hay replace

Mỗi capability có thể được xử lý bằng một trong bốn hướng. Không cần chọn một chiến lược duy nhất cho toàn bộ platform.

| Hướng | Khi phù hợp | Rủi ro cần cân nhắc |
|---|---|---|
| Build | Năng lực đặc thù, khác biệt và không có giải pháp phù hợp | Chi phí phát triển, bảo trì và thiếu chuyên môn vận hành |
| Buy | Năng lực phổ biến cần triển khai nhanh, sản phẩm đáp ứng yêu cầu | License, vendor dependency, data residency và giới hạn tích hợp |
| Integrate | Công cụ hiện có đáp ứng chức năng nhưng trải nghiệm phân mảnh | API limitations, adapter maintenance và nhiều nguồn trạng thái |
| Replace | Công cụ hiện tại không đáp ứng yêu cầu quan trọng và chi phí tích hợp quá cao | Migration, downtime, dữ liệu, training và coexistence |

### Câu hỏi trước khi thay thế

1. Vấn đề nào cụ thể đang không được giải quyết?
2. Vấn đề nằm ở công cụ, cách cấu hình, quy trình hay ownership?
3. Có thể giải quyết bằng API, adapter, workflow hoặc chuẩn hóa contract không?
4. Công cụ mới có cải thiện outcome đã đo được không?
5. Dữ liệu, lịch sử, quyền và automation sẽ được chuyển như thế nào?
6. Có thể chạy song song trong một khoảng thời gian không?
7. Tổng chi phí chuyển đổi và vận hành dài hạn là bao nhiêu?

Thay thế diện rộng chỉ nên được chọn khi có bằng chứng rằng tích hợp không đạt mục tiêu hoặc tổng chi phí/rủi ro của việc giữ công cụ cũ cao hơn phương án mới.

## 5. Thiết kế integration architecture quanh contract

IDP nên giao tiếp với công cụ qua contract ổn định thay vì để portal phụ thuộc trực tiếp vào API riêng của từng vendor. Contract mô tả operation, input, output, lỗi, authentication, timeout và semantics của trạng thái.

### Adapter pattern

Adapter chuyển đổi giữa contract chuẩn của IDP và API cụ thể của công cụ. Ví dụ, interface nội bộ có operation `createRepository`, còn adapter có thể gọi Git provider A hoặc provider B.

Adapter nên:

- Chuyển đổi request/response và error code.
- Xác thực identity và scope.
- Áp dụng timeout, retry và rate limit.
- Hỗ trợ idempotency cho thao tác có side effect.
- Ghi correlation ID và audit.
- Chuẩn hóa trạng thái thành vocabulary của IDP.
- Che giấu khác biệt không cần thiết của vendor.
- Phơi bày capability hoặc limitation không thể chuẩn hóa.

Không nên xây một adapter khổng lồ biết mọi nghiệp vụ. Mỗi adapter nên có boundary theo capability hoặc hệ thống đích, có owner và contract test riêng.

### Anti-corruption layer

Anti-corruption layer giữ mô hình miền của IDP không bị phụ thuộc vào thuật ngữ hoặc data model của công cụ cũ. Ví dụ, hệ thống CI có thể dùng `job`, hệ thống khác dùng `pipeline run`, còn IDP có thể chuẩn hóa thành `BuildExecution` với trạng thái và liên kết artifact rõ ràng.

Lớp này đặc biệt hữu ích khi tổ chức đang dùng nhiều công cụ hoặc có kế hoạch thay đổi provider sau này. Tuy nhiên, không nên xóa mất semantics quan trọng của công cụ gốc; cần lưu reference và raw diagnostic có kiểm soát để operator điều tra.

### Sơ đồ kiến trúc tích hợp

~~~mermaid
flowchart TD
    DEV["Developer"] --> PORTAL["IDP Portal / CLI / API"]
    PORTAL --> CATALOG["Service Catalog + Policy"]
    PORTAL --> WF["Workflow Orchestrator"]
    WF --> ADAPTERS["Capability Adapters"]
    ADAPTERS --> SCM["Source Control"]
    ADAPTERS --> CI["CI / Artifact Registry"]
    ADAPTERS --> CD["CD / GitOps"]
    ADAPTERS --> CLOUD["Cloud / IaC"]
    ADAPTERS --> SECRETS["Secrets / Identity"]
    ADAPTERS --> OBS["Observability / ITSM"]
    SCM --> EVENTS["Webhook / Event Ingestion"]
    CI --> EVENTS
    CD --> EVENTS
    CLOUD --> EVENTS
    EVENTS --> WF
    WF --> STATUS["Unified Status + Audit"]
    STATUS --> PORTAL
~~~

Portal và workflow sử dụng contract của IDP. Adapter kết nối hệ thống chuyên trách, còn webhook/event cập nhật trạng thái bất đồng bộ. Không nên giả định mọi công cụ đều cung cấp event đầy đủ; có thể cần polling có giới hạn hoặc reconciliation.

## 6. Chọn source of truth cho từng loại dữ liệu

Tích hợp nhiều hệ thống dễ tạo ra dữ liệu trùng lặp. Cần xác định hệ thống nào có thẩm quyền cho từng loại dữ liệu và IDP giữ bản sao nào để phục vụ trải nghiệm.

| Dữ liệu | Nguồn sự thật có thể phù hợp | IDP sử dụng |
|---|---|---|
| User và group membership | Corporate identity/directory | Xác thực principal và team scope |
| Service ownership | Service catalog/ownership registry | Policy, routing, cost và lifecycle |
| Source code và PR | Source control | Liên kết repo, branch, review state |
| Build result | CI system | Hiển thị build status và artifact |
| Artifact digest/provenance | Artifact registry/attestation service | Promote và deploy đúng artifact |
| Desired deployment state | GitOps repository hoặc deployment system theo mô hình | Theo dõi revision mong muốn |
| Observed runtime state | Cluster/cloud/runtime API | Hiển thị health và drift |
| Secret value | Secret manager | Chỉ lưu reference, không sao chép secret |
| Incident và approval | ITSM/incident system nếu đã được chuẩn hóa | Liên kết và hiển thị trạng thái |
| Cost/billing | Billing/FinOps system | Tổng hợp theo service/team |

IDP không cần trở thành database chứa mọi dữ liệu. Nó có thể giữ reference, normalized status và snapshot có thời hạn. Mỗi bản sao cần source, revision và timestamp để xử lý dữ liệu stale.

### Tránh dual-write không có kiểm soát

Nếu portal cập nhật catalog và một công cụ ngoài cùng lúc, một thao tác có thể thành công ở hệ thống này nhưng thất bại ở hệ thống kia. Không nên coi hai write là một transaction phân tán nếu không có cơ chế đảm bảo.

Có thể dùng workflow với trạng thái từng bước, transactional outbox ở hệ thống do mình quản lý, idempotency key và reconciliation. Portal chỉ báo hoàn tất khi các postcondition quan trọng đã được xác minh; nếu còn bước chờ, hiển thị `PENDING` hoặc `PARTIALLY_COMPLETED`.

## 7. Tích hợp identity, quyền và audit

IDP thường là điểm vào cho nhiều công cụ có quyền mạnh. Vì vậy, integration phải giữ nguyên ranh giới quyền thay vì dùng một credential quản trị chung cho mọi request.

### Identity propagation

- Xác minh user hoặc workload principal ở entry point.
- Xác định team, service ownership và environment scope.
- Chuyển context cần thiết tới adapter bằng cơ chế được tin cậy.
- Dùng service identity riêng cho adapter gọi hệ thống đích.
- Giới hạn scope theo capability và resource.
- Ghi lại actor gốc cùng service principal thực thi.

Không nên chuyển nguyên access token của user sang mọi hệ thống nếu audience và permission không phù hợp. Có thể dùng token exchange hoặc delegated authorization theo contract của identity provider.

### Least privilege và credential lifecycle

Mỗi adapter chỉ nên có quyền cần thiết cho operation mà nó thực hiện. Credential cần được lưu trong secret manager, rotate và revoke theo lifecycle. Không nhúng token trong template, repository hoặc log.

Với thao tác nhạy cảm như production deploy, policy cần đánh giá user permission, approval và artifact identity. Adapter không được biến một request không đủ quyền thành hành động hợp lệ chỉ vì service account của adapter có quyền rộng.

### Audit xuyên hệ thống

Một action có thể đi qua portal, workflow, adapter và provider. Cần correlation ID để nối các record, cùng actor, service identity, resource, action, policy decision và kết quả. Không nên log secret hoặc dữ liệu nhạy cảm từ request.

## 8. Tích hợp qua API, webhook, event và CLI

Các công cụ hiện có có mức hỗ trợ tích hợp khác nhau. Chọn cơ chế phù hợp với semantics của thao tác.

| Cơ chế | Phù hợp với | Lưu ý |
|---|---|---|
| REST/GraphQL API | Tạo request, đọc trạng thái, cập nhật metadata | Contract, pagination, rate limit, auth |
| Webhook | Báo build, PR, deployment hoặc incident event | Signature verification, replay, duplicate và out-of-order |
| Message/event bus | Điều phối event giữa nhiều service | Schema evolution, delivery semantics, idempotency |
| CLI | Tích hợp vào developer workflow hoặc automation | Version compatibility, auth và output format |
| SDK | Tích hợp có cấu trúc cho ứng dụng nội bộ | Versioning và support matrix |
| File/Git integration | GitOps, IaC và cấu hình declarative | Review, reconciliation và drift |
| Polling | Công cụ không có webhook hoặc cần reconcile | Backoff, quota, freshness và tránh polling storm |

### Webhook cần được bảo vệ

Webhook handler cần xác minh signature hoặc cơ chế xác thực tương đương, kiểm tra timestamp/replay window, giới hạn payload và xử lý event trùng. Event đến sai thứ tự không được làm trạng thái mới quay về trạng thái cũ. Nếu event chỉ báo “deployment updated”, IDP có thể cần query hệ thống nguồn để lấy trạng thái hiện tại.

### Polling có giới hạn

Polling nên dùng backoff, jitter, concurrency cap và checkpoint. Không poll mọi resource mỗi giây chỉ để cập nhật dashboard. Có thể dùng event cho cập nhật nhanh và periodic reconciliation để phát hiện event bị mất.

### CLI không phải contract ẩn

Nếu chỉ có CLI, cần xác định output machine-readable, exit code, version và cách truyền credential. Adapter không nên parse text human-readable dễ thay đổi nếu CLI có JSON output hoặc API ổn định hơn.

## 9. Tích hợp CI/CD, artifact và deployment

Một IDP có thể cung cấp workflow thống nhất trong khi tiếp tục dùng CI/CD hiện tại. Điều cần chuẩn hóa là cách yêu cầu build, xác định artifact, promote và theo dõi deployment.

### Build contract

Contract build có thể gồm:

- Repository và revision.
- Build definition hoặc template reference.
- Parameters đã được allowlist.
- Build execution ID.
- Status và diagnostic link.
- Artifact digest, provenance và scan result.

Không nên chỉ trả “build success”. Cần liên kết artifact bất biến với revision và nguồn build để downstream deploy đúng thứ đã được kiểm tra.

### Deploy contract

Deploy request có thể gồm service, environment, artifact digest, config revision, change reference và approval. Deployment adapter gọi CD/GitOps system rồi cập nhật IDP bằng status đã chuẩn hóa.

IDP cần phân biệt:

- Request được chấp nhận.
- Rollout đã bắt đầu.
- Workload đã hội tụ về desired state.
- Health check đạt.
- Release được xác nhận hoàn tất hoặc rollback.

Việc ghi GitOps commit không đồng nghĩa ứng dụng đã phục vụ phiên bản mới.

### Coexistence của nhiều CI/CD tool

Trong giai đoạn chuyển tiếp, team có thể dùng nhiều hệ thống CI hoặc CD. IDP nên chuẩn hóa contract ở mức cần thiết, nhưng vẫn cho phép khác biệt về capability và policy. Không nên ép một abstraction giả định mọi công cụ có cùng semantics nếu điều đó làm mất khả năng kiểm soát.

## 10. Tích hợp IaC và cloud provisioning

Infrastructure as Code hiện có có thể chứa nhiều module, state và policy đã được sử dụng trong production. IDP nên tái sử dụng các module đã được kiểm chứng qua workflow và template thay vì tạo một hệ provisioning cạnh tranh ngay lập tức.

### Các cách tích hợp

- Gọi pipeline IaC hiện có qua API hoặc workflow trigger.
- Dùng module đã phê duyệt làm building block trong project template.
- Đưa request parameters qua schema đã validate.
- Đọc plan/result và resource outputs để cập nhật catalog.
- Liên kết state backend và provider resource ID.
- Dùng policy-as-code hiện tại làm guardrail hoặc tích hợp decision result.

### Ranh giới ownership của state

Không để IDP và một công cụ IaC khác cùng quản lý một resource theo hai desired state độc lập. Cần chỉ rõ controller nào sở hữu resource và ai có quyền sửa. Nếu IDP gọi Terraform pipeline, pipeline/state backend vẫn là nơi quản lý state theo thiết kế đó; catalog lưu reference và trạng thái đã xác minh.

### Import tài nguyên hiện có

Khi onboarding service đã tồn tại, cần discovery/import có kiểm soát:

1. Xác định resource ID từ provider.
2. Đối chiếu service, environment và owner.
3. Kiểm tra resource có đang được IaC hoặc controller khác quản lý không.
4. Xác định desired state và drift.
5. Gắn metadata/labels theo quy trình.
6. Đăng ký reference vào catalog.
7. Chỉ bật reconciliation sau khi owner xác nhận ownership boundary.

Không nên import rồi lập tức reconcile nếu chưa hiểu resource đang được quản lý bởi hệ thống nào; controller có thể thay đổi hoặc xóa tài nguyên ngoài ý muốn.

## 11. Tích hợp observability, incident và service catalog

IDP nên đưa developer tới đúng ngữ cảnh vận hành mà không cố sao chép toàn bộ log, metric hoặc incident database.

### Service catalog là điểm nối

Catalog có thể liên kết:

- Repository và owner.
- Build/deployment history.
- Runtime environment và resource references.
- Dashboard, logs, traces và alert.
- Runbook và support channel.
- Incident và change record.
- Dependency/service relationship.

### Trạng thái cần được chuẩn hóa

Ví dụ, các công cụ monitoring có thể có trạng thái alert khác nhau. IDP có thể chuẩn hóa thành `HEALTHY`, `DEGRADED`, `UNAVAILABLE` hoặc `UNKNOWN`, đồng thời giữ link tới nguồn gốc và chi tiết chuyên môn.

Không nên dùng một trạng thái tổng hợp để che giấu tín hiệu quan trọng. Nếu một service có alert critical, portal cần hiển thị mức độ và nguồn thay vì chỉ báo “warning” chung chung.

### Incident integration

Khi incident được tạo, IDP có thể liên kết service owner, on-call route, runbook và deployment gần nhất. Khi incident kết thúc, dữ liệu có thể hỗ trợ phân tích change failure và platform impact. Quyền xem incident vẫn theo policy của hệ thống nguồn.

## 12. Tích hợp ticketing và approval mà không tái tạo quy trình thủ công

Nhiều tổ chức có ITSM hoặc issue tracker làm hệ thống chính thức cho approval, change management hoặc audit. IDP có thể khởi tạo request và liên kết trạng thái thay vì xây một approval engine song song không đồng bộ.

### Phân biệt request và approval

- IDP thu thập intent, context và metadata cần thiết.
- Policy xác định request có cần approval không.
- Hệ thống approval hiện có lưu quyết định và người phê duyệt nếu đó là source of truth.
- Workflow chờ approval event hoặc polling trạng thái.
- Khi approval hợp lệ, workflow tiếp tục và ghi reference.

### Tránh double approval

Nếu một change đã được phê duyệt trong ITSM, IDP không nên yêu cầu người dùng duyệt lại cùng một nội dung mà không có lý do. Cần liên kết approval với đúng service, environment, artifact/revision, change window và policy. Nếu nội dung thay đổi sau approval, quyết định cũ có thể không còn hợp lệ.

### Fallback khi hệ thống approval unavailable

Với production change, không nên fail-open chỉ vì ITSM unavailable. Có thể giữ request ở trạng thái pending và thông báo. Emergency path cần được định nghĩa riêng, có principal, scope, thời hạn và audit.

## 13. Quản lý trạng thái và lỗi giữa nhiều hệ thống

Một workflow tích hợp thường không phải transaction nguyên tử. Một số bước có thể thành công trong khi bước sau thất bại. IDP cần mô hình hóa tiến trình và phục hồi thay vì chỉ có trạng thái success/failure cuối cùng.

### Trạng thái workflow gợi ý

| Trạng thái | Ý nghĩa |
|---|---|
| ACCEPTED | Request được ghi nhận bền vững |
| VALIDATING | Đang kiểm tra schema, policy và dependency |
| WAITING_APPROVAL | Đang chờ quyết định |
| EXECUTING | Adapter đang thực hiện action |
| WAITING_EXTERNAL | Đang chờ webhook/provider |
| PARTIALLY_COMPLETED | Một số bước thành công, còn bước cần xử lý |
| RETRY_PENDING | Lỗi tạm thời và sẽ thử lại theo policy |
| FAILED | Không thể tiếp tục tự động hoặc lỗi không retry được |
| COMPENSATING | Đang thực hiện hành động bù |
| COMPLETED | Postcondition đã được xác minh |

### Retry và idempotency

Mọi operation có side effect cần xác định idempotency key hoặc cách kiểm tra kết quả trước khi retry. Timeout không cho biết chắc chắn provider chưa thực hiện action. Ví dụ, lệnh tạo repository có thể thành công nhưng response bị mất; retry mù có thể tạo repository trùng hoặc lỗi conflict.

### Compensation và cleanup

Nếu workflow tạo repository thành công nhưng provisioning cloud thất bại, cần quyết định giữ repository ở trạng thái partial, retry provisioning hay thực hiện compensation. Không nên xóa ngay mọi thứ đã tạo nếu có dữ liệu hoặc thay đổi do developer thực hiện sau bước đầu.

Mỗi workflow cần xác định:

- Các side effect và thứ tự.
- Postcondition của từng bước.
- Operation nào retry được.
- Operation nào cần compensation.
- Dữ liệu nào cần giữ khi lỗi.
- Khi nào chuyển sang manual intervention.

## 14. Coexistence và migration theo từng giai đoạn

Khi IDP tích hợp công cụ cũ, có thể tồn tại giai đoạn hai cách thao tác song song: developer dùng portal hoặc tiếp tục quy trình cũ. Coexistence cần được thiết kế để tránh hai hệ thống cùng ghi một trạng thái mà không biết nhau.

### Các giai đoạn thường gặp

1. **Observe:** inventory và đo workflow hiện tại, chưa thay đổi cách thực thi.
2. **Link:** catalog liên kết tới tool và dữ liệu hiện có.
3. **Assist:** portal hiển thị trạng thái, cung cấp form và hướng dẫn, thao tác vẫn do tool cũ thực hiện.
4. **Orchestrate:** IDP khởi tạo workflow qua API/adapter và theo dõi kết quả.
5. **Standardize:** chuẩn hóa metadata, contract và policy trên các team.
6. **Optimize:** cải thiện workflow, loại bỏ bước trùng lặp và đánh giá công cụ.
7. **Replace selectively:** chỉ thay thành phần đã có business case và migration plan.

### Strangler pattern

Strangler pattern thay thế từng capability nhỏ theo ranh giới rõ. IDP có thể tiếp nhận một workflow mới trong khi công cụ cũ vẫn xử lý các workload khác. Khi capability mới ổn định, lưu lượng và trách nhiệm được chuyển dần.

Không nên tạo một facade rồi để mọi request vẫn đi qua logic cũ không được cải thiện mãi mãi. Mỗi bước cần có mục tiêu, owner và tiêu chí quyết định tiếp tục hay dừng.

### Tránh dual control

Với mỗi resource hoặc workflow, phải biết hệ thống nào có quyền ghi desired state. Nếu portal và console cũ đều được phép sửa mà không có reconciliation, drift và race condition sẽ tăng. Có thể giới hạn quyền ghi theo cohort, resource scope hoặc giai đoạn migration.

## 15. Pilot và rollout theo nhóm

Không nên tích hợp tất cả toolchain cùng lúc. Chọn một workflow có giá trị, phạm vi vừa phải và team sẵn sàng hợp tác để kiểm chứng.

### Chọn pilot

Pilot phù hợp thường có:

- Tác vụ xảy ra đủ thường xuyên để đo.
- Owner của công cụ hiện tại sẵn sàng hỗ trợ.
- API/automation có thể dùng an toàn.
- Resource và data scope không quá rộng.
- Outcome có thể quan sát, ví dụ thời gian provisioning hoặc tỷ lệ hoàn tất.
- Có nhóm developer đại diện cho workload thực tế.

### Rollout stages

| Giai đoạn | Phạm vi | Tiêu chí |
|---|---|---|
| Technical proof | Test environment | Contract, auth, retry và error mapping hoạt động |
| Internal pilot | Platform team | Workflow hoàn tất và có thể phục hồi lỗi |
| Design partner | Một vài team tự nguyện | Task outcome và feedback đạt mục tiêu |
| Limited production | Cohort/service scope nhỏ | SLO, security và support ổn định |
| Broad rollout | Mở rộng theo team/domain | Adoption, reliability và cost trong ngưỡng |
| General availability | Được công bố toàn tổ chức | Owner, docs, support và deprecation policy đầy đủ |

### Exit criteria

Trước khi mở rộng, cần xác định:

- Tỷ lệ workflow thành công và thời gian hoàn tất.
- Tỷ lệ retry, duplicate và manual intervention.
- Số incident hoặc security finding do integration.
- Tỷ lệ metadata đầy đủ và trạng thái đồng bộ.
- Mức độ hài lòng của developer pilot.
- Khả năng support của platform và tool owners.
- Chi phí vận hành adapter và hệ thống đích.

Không nên coi số lượng team onboard là tiêu chí duy nhất. Một pilot có nhiều người dùng nhưng workflow lỗi thường xuyên chưa sẵn sàng mở rộng.

## 16. Khi nào tích hợp không còn phù hợp và nên thay thế?

Sau khi có dữ liệu, có thể đánh giá lại từng công cụ. Thay thế hợp lý khi vấn đề không thể giải quyết bằng adapter hoặc quy trình và có lợi ích tổng thể rõ ràng.

### Tín hiệu cần xem xét thay thế

- Công cụ không còn được hỗ trợ hoặc có lỗ hổng không thể khắc phục.
- API/automation quá hạn chế khiến workflow không đáng tin cậy.
- Không đáp ứng yêu cầu bảo mật, compliance, data residency hoặc audit.
- Reliability hoặc scale liên tục không đạt mục tiêu.
- Chi phí license và vận hành cao hơn phương án thay thế sau khi tính đầy đủ migration.
- Vendor lock-in hoặc contract khiến tổ chức không kiểm soát được dữ liệu quan trọng.
- Developer friction vẫn cao dù đã cải thiện integration.
- Công cụ tạo ra duplicate source of truth hoặc không thể duy trì ownership.

### Đánh giá tổng chi phí sở hữu

So sánh cần tính:

- License/subscription.
- Hạ tầng và vận hành.
- Adapter và integration maintenance.
- Training và developer productivity trong thời gian chuyển đổi.
- Data migration và lịch sử cần giữ.
- Security review và compliance evidence.
- Downtime hoặc delivery slowdown.
- Exit cost và khả năng quay lại nếu migration thất bại.

Một công cụ mới có giá license thấp hơn chưa chắc có tổng chi phí thấp hơn nếu phải viết lại nhiều integration và duy trì hai hệ thống trong thời gian dài.

### Decision matrix

| Điều kiện | Hướng ưu tiên |
|---|---|
| Tool đáp ứng chức năng, API tốt, workflow chỉ phân mảnh | Integrate |
| Tool có thể dùng được nhưng thiếu automation quan trọng | Integrate có giới hạn, đồng thời đánh giá build/buy |
| Năng lực phổ biến, cần nhanh và sản phẩm đáp ứng yêu cầu | Buy |
| Năng lực đặc thù, khác biệt và không có sản phẩm phù hợp | Build |
| Tool không đáp ứng security/reliability và không có đường khắc phục | Replace có migration plan |
| Không rõ vấn đề hoặc chưa có usage/outcome data | Observe và đo trước khi quyết định |

## 17. Quản trị contract và vòng đời integration

Integration là một sản phẩm kỹ thuật cần owner, versioning và support lifecycle. Một adapter không có contract rõ sẽ trở thành điểm phụ thuộc khó thay đổi.

### Integration manifest minh họa

~~~yaml
apiVersion: platform.example/v1
kind: Integration
metadata:
  id: ci-provider-main
  ownerTeam: platform-delivery
spec:
  capability: build-execution
  provider: existing-ci
  contractVersion: "1.2"
  auth:
    mode: workload-identity
    audience: ci-adapter
  operations:
    - startBuild
    - getBuildStatus
    - getArtifactReference
  reliability:
    timeoutSeconds: 10
    retryPolicy: transient-only
    idempotencyRequired: true
  support:
    runbook: docs/integrations/ci-provider.md
    escalation: platform-delivery-oncall
  lifecycle:
    state: active
    reviewDate: "2027-03-01"
~~~

Đây là ví dụ mô hình hóa. Manifest thực tế cần schema validation, secret reference, rate limit, webhook configuration, health check và provider-specific capability. Không lưu credential trực tiếp trong manifest.

### Versioning và deprecation

Khi contract đổi, cần xác định backward compatibility và consumer. Adapter có thể hỗ trợ hai version trong thời gian chuyển tiếp. Khi thay provider, IDP contract nên giữ ổn định nếu semantics không đổi; nếu semantics khác, cần capability/version mới thay vì giả vờ tương thích.

### Ownership và support

Mỗi integration cần:

- Owner team và technical contact.
- Contract/API version.
- Dependency và provider owner.
- SLO hoặc availability expectation.
- Dashboard, logs và runbook.
- Credential rotation và access review.
- Incident escalation.
- Deprecation/exit plan.

## 18. Đo lường giá trị của chiến lược tích hợp

Đo lường cần chứng minh tích hợp giúp developer hoàn thành công việc tốt hơn, đồng thời giảm rủi ro và chi phí vận hành.

| Chỉ số | Ý nghĩa |
|---|---|
| Time to complete workflow | Thời gian từ request tới postcondition hoàn tất |
| Manual handoff count | Số lần chuyển sang ticket hoặc thao tác operator |
| Context switching | Số hệ thống developer phải tự truy cập để hoàn thành tác vụ |
| Integration success rate | Tỷ lệ workflow qua adapter hoàn tất thành công |
| Retry/duplicate rate | Tỷ lệ lỗi retry hoặc side effect trùng |
| Partial completion rate | Tỷ lệ workflow dừng ở trạng thái một phần |
| Mean time to recover integration | Thời gian phục hồi khi provider/adapter lỗi |
| Metadata consistency | Tỷ lệ trạng thái catalog và provider được đồng bộ |
| Developer voluntary adoption | Mức team chủ động chọn workflow đã tích hợp |
| Developer satisfaction | Đánh giá trải nghiệm và độ tin cậy |
| Integration maintenance cost | Chi phí duy trì adapter và contract |
| Tool replacement cost avoided | Chi phí thay thế diện rộng được tránh, nếu ước tính có cơ sở |

Không nên chỉ đếm số integration hoặc số tool được kết nối. Một integration không được dùng, có lỗi thường xuyên hoặc làm tăng số bước có thể không tạo giá trị.

### Đo trước và sau

Trước pilot, ghi baseline cho thời gian tác vụ, số bước thủ công, failure rate và support effort. Sau khi tích hợp, dùng cùng định nghĩa và cùng nhóm tác vụ để so sánh. Nếu có thể, so sánh với cohort tương tự chưa được rollout để giảm ảnh hưởng của thay đổi khác.

### Đo mức độ sử dụng công cụ hiện tại

Tích hợp thành công có thể làm tăng mức sử dụng một công cụ cũ vì developer truy cập nó qua IDP. Điều đó không có nghĩa IDP thất bại. Cần đo kết quả developer và workflow, không tối ưu số lượng công cụ mà người dùng nhìn thấy.

## 19. Những lỗi triển khai thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Bắt đầu bằng thay thế toolchain toàn diện | Migration lớn, gián đoạn và phản kháng | Inventory, tích hợp pilot và quyết định theo capability |
| Chỉ gom link vào portal | Không giảm thao tác hoặc handoff | Điều phối workflow và đồng bộ trạng thái |
| Portal phụ thuộc API vendor trực tiếp | Khó đổi provider và lan truyền khác biệt | Adapter và contract của IDP |
| Một adapter quản lý quá nhiều nghiệp vụ | Khó test, deploy và phân quyền | Boundary theo capability/system |
| Dùng credential admin chung | Blast radius lớn và audit không rõ actor | Least privilege và identity riêng |
| Không xác định source of truth | Metadata/state ghi đè nhau | Ownership theo từng domain/field |
| Dual-write không có workflow | Trạng thái lệch khi một bên lỗi | Durable workflow, idempotency và reconciliation |
| Polling quá dày | Quá tải API và quota của tool cũ | Event, backoff, jitter và periodic reconcile |
| Tin mọi webhook là duy nhất và đúng thứ tự | State bị xử lý lặp hoặc lùi | Signature, deduplication và version/sequence check |
| Import resource rồi reconcile ngay | Có thể thay đổi resource do hệ thống khác quản lý | Ownership discovery và explicit handover |
| Không có partial state | Developer không biết bước nào thành công | Workflow state và recovery/compensation |
| Không có owner cho integration | Adapter lỗi không ai xử lý | Owner, SLO, runbook và escalation |
| Mở rộng trước khi đo pilot | Lỗi lặp lại trên nhiều team | Exit criteria và staged rollout |
| Giữ coexistence vô thời hạn | Hai cách làm và hai nguồn trạng thái cùng tồn tại | Migration milestones và retirement criteria |

## Câu hỏi tự kiểm tra

1. Vì sao nên inventory toolchain và workflow trước khi chọn công cụ thay thế?
2. Capability map khác danh sách sản phẩm/tool như thế nào?
3. Khi nào nên build, buy, integrate hoặc replace một capability?
4. Adapter và anti-corruption layer giúp IDP giảm phụ thuộc vendor ra sao?
5. Làm thế nào để chọn source of truth khi nhiều công cụ cùng lưu trạng thái?
6. Vì sao dual-write cần workflow, idempotency và reconciliation?
7. Identity propagation và least privilege bảo vệ integration như thế nào?
8. Khi nào nên dùng API, webhook, event, CLI hoặc polling?
9. Build contract và deploy contract cần những thông tin nào?
10. Tích hợp IaC cần bảo vệ ownership của state và resource ra sao?
11. Làm thế nào để liên kết observability, incident và service catalog mà không sao chép toàn bộ dữ liệu?
12. Coexistence và strangler pattern giúp migration theo từng capability như thế nào?
13. Những tiêu chí nào cần đạt trước khi mở rộng pilot?
14. Bằng chứng nào cho thấy công cụ cũ nên được thay thế?
15. Metric nào chứng minh integration giảm ma sát thay vì chỉ tăng số lượng tool được kết nối?

Tích hợp công cụ hiện có trước khi cân nhắc thay thế diện rộng giúp IDP tạo ra một lớp trải nghiệm và điều phối thống nhất mà không buộc tổ chức phải di chuyển toàn bộ toolchain ngay lập tức. Khi inventory, capability map, contract, source of truth, adapter, security boundary và rollout criteria được xác định rõ, mỗi integration có thể tạo giá trị đo được; quyết định thay thế sau đó dựa trên năng lực và tổng chi phí thực tế thay vì sở thích công nghệ.
