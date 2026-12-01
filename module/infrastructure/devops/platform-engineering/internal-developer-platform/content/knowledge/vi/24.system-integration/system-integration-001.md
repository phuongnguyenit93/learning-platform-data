# Thiết kế adapter giữa hợp đồng nền tảng và API hệ thống bên dưới

Một **Internal Developer Platform (IDP)** cho phép lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Trên portal hoặc CLI, developer mong nhìn thấy các thao tác có ý nghĩa nghiệp vụ như **Create service**, **Ensure repository**, **Provision database**, **Deploy application** và **View operation status**. Bên dưới, cùng một thao tác có thể phải gọi API của Git provider, CI service, Kubernetes, cloud database, secret manager hoặc service catalog.

Vấn đề là mỗi hệ thống có ngôn ngữ riêng: một Git API dùng organization và repository; Kubernetes dùng namespace, resource kind, object metadata và reconciliation; cloud provider cấp database bằng một long-running operation; CI service có pipeline/project và trigger khác nhau. Nếu các chi tiết này chảy thẳng vào hợp đồng IDP, template, workflow, policy và giao diện sẽ bị gắn chặt với từng vendor. Mỗi lần thay provider hay nâng SDK, nhiều thành phần nội bộ phải thay theo.

**Adapter** tạo ra ranh giới giữa **hợp đồng nền tảng (platform contract)** và **API/SDK của hệ thống bên dưới**. Adapter chuyển những ý định và kết quả đã chuẩn hóa sang thao tác cụ thể của một hệ thống, nhưng không được âm thầm thay đổi ý nghĩa nghiệp vụ, bỏ qua guardrail hoặc hứa năng lực mà provider không thực sự có.

Bài thuộc chương **Tích hợp hệ thống** của mô-đun `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`. Mục tiêu là xây dựng IDP **như một sản phẩm nội bộ**: có service catalog, template, self-service API, chính sách bảo vệ, đường thực thi quyền hạn chế, trạng thái công việc đáng tin và các chỉ số trải nghiệm developer. Hợp đồng adapter đúng giúp một lộ trình chuẩn hoạt động nhất quán qua các hạ tầng khác nhau mà vẫn giữ được khả năng quan sát, kiểm toán và thay đổi công nghệ.

## 1. Bắt đầu từ lời hứa sản phẩm, không bắt đầu từ SDK

Giả sử template `http-service` cho phép developer yêu cầu:

> “Tạo dịch vụ `billing-api` thuộc team `payments`, dùng repository được quản lý, triển khai môi trường `dev` và cấp một database PostgreSQL tier nhỏ theo chính sách.”

Developer không cần chỉ định Git API endpoint, Kubernetes Deployment patch format hay tên phương thức SDK cloud. API IDP có thể nhận ý định:

~~~json
{
  "serviceId": "billing-api",
  "ownerTeam": "payments",
  "templateId": "http-service",
  "templateVersion": "3.1",
  "environment": "dev",
  "resources": {
    "repository": {"managed": true},
    "database": {"engine": "postgres", "tier": "small"}
  }
}
~~~

Đây là **payload minh họa** cho hợp đồng của IDP. Không phải mọi thông tin trong payload đều được client tự quyết: IDP phải kiểm owner qua identity/service catalog, ánh xạ region/account/cluster theo policy và chuẩn hóa cấu hình trước khi thực thi.

Hợp đồng nghiệp vụ nên trả lời các câu hỏi:

| Câu hỏi | Hợp đồng của IDP | API hạ tầng thường chứa |
| --- | --- | --- |
| Tạo resource gì? | `EnsureManagedRepository`, `ProvisionDatabase` | `POST /repos`, `CreateInstance`, API kind riêng |
| Thuộc ai? | Tenant/team/service được xác thực | Organization, cloud account, namespace, project |
| Đã được cho phép chưa? | Policy decision và approval scope | Credential/RBAC của provider |
| Khi nào thành công? | `SUBMITTED`, `PROVISIONED` hoặc `READY` theo completion contract | Mã HTTP, provider status, Kubernetes conditions |
| Có thể gọi lại không? | Stable operation key và idempotency semantics | Provider idempotency token, tên unique hoặc resource version |
| Trạng thái lỗi nào có ý nghĩa? | `INVALID_INPUT`, `POLICY_DENIED`, `TRANSIENT`, `UNKNOWN_OUTCOME` | HTTP status, SDK exception, vendor error code |
| Trải nghiệm người dùng? | Operation ID, tiến trình, hành động tiếp theo | Request ID, raw logs, polling endpoint |

**Nguyên tắc:** IDP công bố một hợp đồng gắn với **kết quả người dùng cần**, còn adapter chịu trách nhiệm ánh xạ nó tới **khả năng có thật của provider**. Không đưa đường dẫn SDK hoặc exception class làm API công khai.

## 2. Vị trí của adapter trong kiến trúc IDP

Mô hình **ports and adapters (hexagonal architecture)** hữu ích để đặt ranh giới này:

~~~mermaid
flowchart LR
    DEV["Developer / Portal / CLI"] --> API["Self-service API"]
    API --> WF["Workflow / Orchestrator"]
    WF --> POLICY["Policy + approval"]
    WF --> PORT["Platform ports / contracts"]
    PORT --> GIT["Git adapter"]
    PORT --> CI["CI adapter"]
    PORT --> K8S["Kubernetes adapter"]
    PORT --> DB["Cloud database adapter"]
    PORT --> SEC["Secret manager adapter"]
    GIT --> GA["Git provider API"]
    CI --> CA["CI API"]
    K8S --> KA["Kubernetes API"]
    DB --> DA["Cloud API"]
    SEC --> SA["Secret service"]
    CAT[("Service catalog")] --> API
    CAT --> POLICY
    CAT --> WF
~~~

Ở đây:

- **Domain/platform contract** mô tả *ý định, kết quả, định danh, trạng thái, lỗi và bảo đảm* của từng khả năng nền tảng.
- **Port** là giao diện mà workflow cần, chẳng hạn `RepositoryProvisioningPort` hoặc `DatabaseProvisioningPort`.
- **Adapter** hiện thực một port bằng API/SDK của provider, chuyển dữ liệu và ngữ nghĩa ở hai chiều.
- **Workflow/orchestrator** quyết định thứ tự các bước, dependency, timeout, retry, approval và compensation.
- **Policy engine** quyết định ai được làm gì, trên phạm vi nào. Adapter phải thi hành các precondition, nhưng không trở thành nơi bí mật nới quyền.
- **Service catalog** cung cấp ánh xạ service/owner/resource và lifecycle; không nhất thiết là nguồn sự thật cho trạng thái runtime.
- **Resource inventory/reconciliation** đối chiếu kết quả API với tài nguyên thực tế.

Adapter là **anti-corruption layer**: không để mô hình của provider làm méo mô hình nội bộ. Nhưng “cách ly” không có nghĩa che giấu tất cả khác biệt. Nếu provider không hỗ trợ tính năng cần thiết, adapter phải công bố `UNSUPPORTED_CAPABILITY` hoặc một chế độ đáp ứng đã thỏa thuận, thay vì giả lập sai tính năng.

### Ranh giới trách nhiệm

| Việc cần làm | Thường do ai sở hữu? | Lý do |
| --- | --- | --- |
| Thiết kế template và lựa chọn lộ trình | IDP product/template team | Quyết định trải nghiệm và guardrail |
| Quyết định approval và quota nghiệp vụ | Policy/admission layer | Cần nhất quán giữa các provider |
| Thứ tự bước và xử lý partial success | Workflow engine/coordinator | Vượt phạm vi một API call |
| Chuyển request sang API/SDK | Adapter | Phụ thuộc provider cụ thể |
| Chuẩn hóa lỗi và kết quả quan sát | Adapter + contract library | Tránh rò rỉ vendor semantics |
| Cấp credential đúng scope | Workload identity/secret infrastructure | Không phát token vào job payload |
| Lưu state, outbox và operation audit | Execution store/coordinator | Phục hồi sau restart |
| Xác minh desired/observed state | Verifier/reconciler qua adapter | Provider 2xx chưa đồng nghĩa resource Ready |
| Tính chi phí/quota nhiều tài nguyên | Quota/budget service | Không chỉ là hành vi của một adapter |

**Không đặt toàn bộ workflow vào adapter**. Nếu `GitAdapter.createRepo()` đồng thời tự tạo pipeline, patch Kubernetes và gửi email, nó khó kiểm thử, khó bù, khó quan sát từng bước và khó giữ quyền tối thiểu.

## 3. Thiết kế domain model và platform contract độc lập vendor

Một hợp đồng tốt cần đủ thông tin để thực thi an toàn, nhưng không kéo theo chi tiết SDK. Có thể dùng những khái niệm chung:

| Khái niệm | Vai trò |
| --- | --- |
| `ResourceIntent` | Tài nguyên mong muốn và thuộc tính được phép |
| `ResourceScope` | Tenant, service, environment và định danh quản trị |
| `ResourceRef` | Danh tính của resource đã tạo/đã quan sát |
| `OperationKey` | Khóa ổn định cho một side effect được gọi lại |
| `ExpectedVersion` | Precondition chống ghi đè state mới |
| `Capability` | Năng lực thực tế được adapter cam kết |
| `ExecutionReceipt` | Kết quả gửi thao tác: accepted/rejected/uncertain |
| `ResourceObservation` | Bằng chứng đọc từ hệ thống đích |
| `VerificationDecision` | Kết quả so contract với trạng thái thật |
| `PlatformError` | Mã lỗi ổn định, retryability và hành động |
| `AuditContext` | Correlation ID, người yêu cầu và policy decision reference |

Ví dụ hợp đồng dữ liệu ở dạng TypeScript **minh họa**, không phụ thuộc SDK cụ thể:

~~~typescript
type ResourceScope = {
  tenantId: string;
  serviceId: string;
  environment: "dev" | "staging" | "production";
};

type OperationContext = {
  operationId: string;
  stepKey: string;
  attemptId: string;
  operationKey: string;        // Ổn định qua retry cùng ý định.
  scope: ResourceScope;
  policyDecisionRef: string;
  correlationId: string;
  deadlineAt: string;          // UTC ISO timestamp.
};

type ResourceRef = {
  kind: "Repository" | "Database" | "Deployment" | "Pipeline";
  logicalKey: string;          // Định danh IDP.
  provider: string;            // Nguồn thật.
  providerResourceId: string;  // Định danh provider.
  ownerTenantId: string;
};

type Submission =
  | { kind: "APPLIED"; resource: ResourceRef; providerRequestId?: string }
  | { kind: "ACCEPTED"; providerRequestId: string; resource?: ResourceRef }
  | { kind: "UNKNOWN_OUTCOME"; providerRequestId?: string }
  | { kind: "REJECTED"; error: PlatformError };

type PlatformError = {
  code: string;
  category:
    | "INVALID_INPUT"
    | "POLICY_DENIED"
    | "CAPACITY_OR_QUOTA"
    | "RESOURCE_CONFLICT"
    | "TRANSIENT"
    | "PLATFORM_DEFECT"
    | "UNKNOWN_OUTCOME"
    | "UNSUPPORTED_CAPABILITY";
  retryable: boolean;
  retryAfterSeconds?: number;
  safeMessage: string;
  source: string;
};
~~~

Trong thiết kế thực tế, có thể tách `Submission` khỏi kết quả đọc resource và tạo các loại riêng theo domain. Ví dụ `RepositoryRef` có owner/project path; `DatabaseRef` có account/region; `DeploymentRef` có cluster/namespace/name/UID. Trường chung giúp orchestration quản lý lifecycle; trường chuyên biệt giúp các bước downstream xử lý đủ chính xác.

**Đừng dùng một kiểu `Map<String, Any>` cho mọi request/response.** Kiểu dữ liệu “tự do hoàn toàn” làm mất validation, khó versioning, dễ đưa credential hoặc trường vendor không phù hợp vào job history. Hãy chỉ dùng phần mở rộng có schema và tên không gian (namespaced) khi thật sự cần.

## 4. Thiết kế port theo khả năng nghiệp vụ, không theo HTTP verbs

Port nên biểu diễn những thao tác có thể **kiểm chứng** và **gọi lại an toàn**, không đơn thuần bọc các phương thức REST `GET/POST/PUT/DELETE`.

Ví dụ:

~~~typescript
interface RepositoryProvisioningPort {
  capabilities(scope: ResourceScope): Promise<RepositoryCapabilities>;

  ensureRepository(
    intent: RepositoryIntent,
    ctx: OperationContext
  ): Promise<Submission>;

  observeRepository(
    refOrIntent: RepositoryLookup,
    ctx: ReadContext
  ): Promise<RepositoryObservation>;

  archiveRepository(
    ref: RepositoryRef,
    preconditions: ArchivePreconditions,
    ctx: OperationContext
  ): Promise<Submission>;
}

interface DatabaseProvisioningPort {
  capabilities(scope: ResourceScope): Promise<DatabaseCapabilities>;

  ensureDatabase(
    intent: DatabaseIntent,
    ctx: OperationContext
  ): Promise<Submission>;

  observeDatabase(
    refOrRequest: DatabaseLookup,
    ctx: ReadContext
  ): Promise<DatabaseObservation>;

  requestDeprovision(
    ref: DatabaseRef,
    preconditions: DeprovisionPreconditions,
    ctx: OperationContext
  ): Promise<Submission>;
}
~~~

Tên `ensure` truyền tải ý định “đưa tài nguyên về cấu hình được phép”, nhưng **không tự tạo đảm bảo idempotency**. Adapter phải cụ thể hóa cách dùng tên duy nhất, provider token, compare-and-set hoặc reconciliation. Một số provider không thể bảo đảm đúng một lần cho lệnh ghi; contract cần cho phép `UNKNOWN_OUTCOME` và đường kiểm chứng.

### Tránh port quá chung hoặc quá chi tiết

| Lựa chọn | Vấn đề |
| --- | --- |
| `HttpClient.post("/provider/path", body)` | Workflow phải biết URL, SDK, auth và lỗi vendor |
| `CloudAdapter.execute(action: string, payload: any)` | Không có schema/invariant cho mỗi hành động; khó audit và test |
| `CreateEverythingForService()` | Che giấu nhiều side effect; khó recover, compensation và policy theo bước |
| **`EnsureRepository/ObserveRepository`** | Phạm vi đủ hẹp, mô tả kết quả có ý nghĩa và xác minh được |
| **`EnsureDatabase/ObserveDatabase`** | Tách gửi lệnh khỏi điều kiện Ready và provider-specific mapping |

**Chọn mức trừu tượng theo năng lực sản phẩm**, không theo cấu trúc REST của một nhà cung cấp hiện tại. Hai provider có thể chia sẻ port `ManagedPostgres` nhưng không nên bị ép chia sẻ một port `ArbitraryCloudResource` với mọi thuộc tính.

## 5. Capability contract: nói thật về sự khác biệt của provider

Không phải provider nào cũng hỗ trợ cùng một tập năng lực. Một adapter có thể tạo repository nhưng không hỗ trợ branch protection; một loại database không cho đổi region sau khi cấp; provider khác không có idempotency token cho thao tác tạo.

Thay vì silently ignore, cần **capability discovery và validation**:

~~~json
{
  "adapter": "database-provider-a",
  "resourceType": "ManagedPostgres",
  "contractVersion": "2",
  "capabilities": {
    "create": true,
    "readAfterWrite": "EVENTUALLY_CONSISTENT",
    "providerIdempotencyToken": true,
    "resize": "SUPPORTED_WITH_DOWNTIME",
    "regionMigration": false,
    "snapshotBeforeDelete": true,
    "readinessObservable": true,
    "deleteByResourceUid": true
  }
}
~~~

Đây là manifest khả năng **giả định**. Nó không mô tả sản phẩm thật nào; tên field và giá trị phải được chuẩn hóa theo nhu cầu IDP.

### Ma trận capability trước khi chọn provider

| Năng lực | Git adapter A | Kubernetes adapter | Cloud DB adapter B |
| --- | --- | --- | --- |
| Tạo resource với danh tính ổn định | Theo repository/project ID | Theo kind/namespace/name/UID | Theo resource ID và request ID |
| Đọc trạng thái thực | Repo metadata/permissions | Spec/status/conditions | Operation status/resource state |
| Kiểm version trước cập nhật | API revision/ETag nếu có | `resourceVersion`, SSA ownership | ETag/condition nếu API hỗ trợ |
| Idempotency khi tạo | Tên unique + lookup, tùy API | Resource identity + ensure/observe | Có hoặc không có provider token |
| Quan sát Ready | Repo tồn tại đủ điều kiện | `observedGeneration`, readiness | `AVAILABLE` + binding |
| Hủy/compensation | Archive/delete có điều kiện | Desired-state delete/reconcile | Delete có retention/backup |
| Guardrail đặc biệt | Owner/team/branch protection | RBAC, namespace, admission | Region, tier, data retention |

Các cột là **đặc tính thường gặp ở cấp ý tưởng**, không phải lời khẳng định mọi API Git/Kubernetes/cloud đều có hành vi đó. Adapter cụ thể phải kiểm với contract/version của provider đang dùng.

Khi template yêu cầu capability mà provider không có, nền tảng có thể:

1. Từ chối sớm với `UNSUPPORTED_CAPABILITY` và gợi ý lựa chọn khả dụng.
2. Chọn golden path/provider khác theo policy.
3. Thực hiện một giải pháp thay thế **được công bố rõ** với mức bảo đảm khác và được người sở hữu sản phẩm chấp nhận.

Không được giả vờ thao tác đã thành công, ví dụ “branch protection enabled” khi provider thực ra bỏ qua trường này.

## 6. Adapter cần biên dịch cả request lẫn response

Adapter làm **dịch hai chiều**:

- **Inbound (platform → provider):** chuẩn hóa intent, resolve scope, ánh xạ provider account/namespace, validate capability, tạo payload SDK, áp timeout/headers và ghi correlation.
- **Outbound (provider → platform):** chuẩn hóa resource ID/UID, trạng thái, lỗi, version, quan sát, metadata cần thiết, mà không để exception/vendor payload đi thẳng lên portal.

~~~mermaid
flowchart LR
    I["Platform intent"] --> VAL["Validate contract + capability"]
    VAL --> MAP["Map owner, scope, names, tags"]
    MAP --> CLIENT["Provider SDK/HTTP client"]
    CLIENT --> EXT["Provider API"]
    EXT --> RESP["Raw response / error"]
    RESP --> NORMAL["Normalize state, ID, error"]
    NORMAL --> EVID["Submission / observation + evidence"]
    EVID --> WF["Workflow / resource inventory"]
~~~

**Các lớp chuyển đổi nên thuần nhất và dễ test** ở nơi có thể. Ví dụ `toProviderCreateRequest(intent, resolvedScope)` và `toPlatformObservation(providerResponse)` là pure functions; kết nối HTTP, retry, cache và credentials nằm ở lớp client adapter riêng.

### Quy tắc ánh xạ

1. Không tin `tenant/account/cluster` từ trường tự khai nếu mapping này phải đến từ service catalog hoặc platform config.
2. Chuẩn hóa tên tài nguyên có tính quyết định và phát hiện collision; không tự thêm suffix ngẫu nhiên khi retry cùng intent.
3. Chỉ gửi các trường được contract/guardrail cho phép; không dùng raw vendor patch từ client.
4. Giữ resource ID và provider request ID để đối soát sau crash.
5. Gắn owner tags/labels khi khả năng provider hỗ trợ, đồng thời kiểm bằng nguồn quản trị; tag do client sửa được không tự tạo quyền sở hữu.
6. Kiểm version và field ownership trước các mutation có thể ghi đè.
7. Chuyển lỗi vendor thành mã có hành động, nhưng giữ mã gốc trong log bảo mật để điều tra.

## 7. Ví dụ 1: adapter tạo repository từ template chuẩn

Platform contract chỉ cần ý định:

~~~typescript
type RepositoryIntent = {
  scope: ResourceScope;
  repositoryKey: string;
  templateRef: { templateId: string; revision: string };
  visibility: "private" | "internal";
  defaultBranch: string;
  requiredControls: {
    branchProtection: boolean;
    ciIntegration: boolean;
  };
};
~~~

Git provider thường yêu cầu những trường khác: organization ID, repository slug, template repository path/commit, privacy enum, project permissions và API token. Adapter phải tra mapping từ platform config/catalog; không để developer chọn organization có quyền vượt scope.

~~~mermaid
sequenceDiagram
    participant WF as IDP workflow
    participant A as Repository adapter
    participant G as Git provider
    participant INV as Resource inventory

    WF->>A: ensureRepository(intent, operationKey)
    A->>G: GET repo theo owner/slug ổn định
    G-->>A: Not Found
    A->>G: Create repo từ template revision đã duyệt
    G-->>A: Created(repoId) hoặc request ID
    A->>G: Read repo + owner + template/config
    G-->>A: Observed metadata
    A-->>WF: APPLIED hoặc ACCEPTED, ResourceRef
    WF->>INV: Lưu resource mapping + evidence
~~~

Nếu repo đã tồn tại:

- **Đúng owner, repo key, template/required controls phù hợp:** có thể trả kết quả `APPLIED` hoặc `ALREADY_MATCHED` theo contract.
- **Đúng tên nhưng owner khác:** trả `RESOURCE_CONFLICT`; không nhận repo của tenant khác.
- **Đã có commit người dùng:** không reset nội dung chỉ để “đồng bộ template” khi workflow được retry.
- **Template revision không còn hợp lệ:** báo `INVALID_INPUT` hoặc `POLICY_DENIED`, tùy nguồn cấm.
- **Timeout sau create:** lookup bằng khóa ổn định và provider request ID; không đổi tên rồi tạo repo thứ hai.
- **Branch protection bắt buộc nhưng provider không hỗ trợ:** báo `UNSUPPORTED_CAPABILITY` trước side effect nếu có thể; tránh tạo repo rồi mới phát hiện thiếu guardrail.

### Ranh giới với template engine

Template engine chuẩn bị repository skeleton và manifest chuẩn, còn Git adapter đảm nhận API tạo/cập nhật repository **theo contract**. Không để adapter tự quyết định “template mới nhất” tại mỗi retry; workflow phải lưu `templateVersion/commit` để resume deterministically.

## 8. Ví dụ 2: Kubernetes adapter cho Deployment

Platform intent có thể là:

~~~json
{
  "serviceId": "orders-api",
  "environment": "dev",
  "imageDigest": "sha256:<digest>",
  "replicas": 3,
  "resourcePolicy": "golden-path-web-v2",
  "desiredRevision": 14
}
~~~

Kubernetes adapter ánh xạ `serviceId/environment` sang cluster, namespace, Deployment name và container name đã được catalog/config quản lý. Với nhiều IDP, **GitOps/controller mới là writer chính**: khi đó adapter ghi desired state vào Git/CRD và quan sát reconciliation, không đồng thời patch Deployment trực tiếp.

### Hai đường tích hợp cần phân biệt

| Đường tích hợp | Adapter chịu trách nhiệm | Điểm mạnh | Cảnh giác |
| --- | --- | --- | --- |
| **Direct Kubernetes API** | Apply/patch resource được quản lý bằng identity và version | Thao tác nhanh, quan sát trực tiếp | Có thể xung đột với GitOps/HPA/controllers khác |
| **GitOps/CRD desired state** | Ghi desired config hoặc custom resource, theo dõi controller | Một nguồn chân lý và mô hình hội tụ | Eventual consistency; cần phân biệt merged/applied/ready |

Nếu platform đã chọn GitOps, API trả `ACCEPTED` sau khi cấu hình mong muốn được ghi bền vững không có nghĩa Deployment đã Ready. Adapter observer cần lấy **revision/generation được yêu cầu** và điều kiện runtime.

Ví dụ đối chiếu minh họa:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: team-orders-dev
  generation: 14
spec:
  replicas: 3
  template:
    spec:
      containers:
        - name: app
          image: registry.example.internal/orders@sha256:<digest>
status:
  observedGeneration: 14
  updatedReplicas: 3
  readyReplicas: 3
  availableReplicas: 3
~~~

Đây là bản rút gọn, không phải manifest có thể áp trực tiếp vào cluster. Với Deployment, adapter cần kiểm điều kiện controller/rollout thực tế, image digest và những yêu cầu endpoint cần thiết; `observedGeneration` bằng 14 hoặc `readyReplicas=3` riêng lẻ **chưa đủ** chứng minh mọi điều kiện ứng dụng đã đạt.

### Quản lý optimistic concurrency

Một worker cũ không được patch image A sau khi desired revision mới B đã được chấp nhận. Có thể dùng `resourceVersion`/compare-and-set, Server-Side Apply và field ownership theo API thực tế; nhưng vẫn phải kiểm **desired revision của IDP**. Conflict `409` không phải lỗi mạng để tự retry mù: adapter nên chuyển thành `RESOURCE_CONFLICT` kèm precondition/thông tin an toàn; workflow quyết định đọc lại, supersede hay yêu cầu người dùng xem xét.

## 9. Ví dụ 3: cloud database adapter và long-running operations

Các API cấp database thường **bất đồng bộ**. Một lời gọi có thể chỉ trả `202 Accepted` và `providerRequestId` trong khi tài nguyên đang tạo.

~~~mermaid
sequenceDiagram
    participant WF as Workflow
    participant A as Database adapter
    participant P as Cloud provider
    participant V as Verifier

    WF->>A: ensureDatabase(intent, operationKey)
    A->>P: Create hoặc Ensure với provider token nếu có
    P-->>A: 202 + requestId
    A-->>WF: ACCEPTED(providerRequestId)
    WF->>V: Lên lịch quan sát bền vững
    V->>A: observeDatabase(requestId/resourceKey)
    A->>P: Describe operation + resource
    P-->>A: CREATING
    A-->>V: PROVISIONING + observedAt
    V->>A: Observe lại khi đến lịch
    P-->>A: AVAILABLE
    A-->>V: READY + account/region/tier/owner
    V-->>WF: Verification MATCHED
~~~

Một contract database chuẩn hóa nên ghi:

| Trường | Mục đích |
| --- | --- |
| Engine/major version | Tương thích ứng dụng và policy |
| Tier/resource profile | Giới hạn chi phí/quota |
| Provider account, region | Residency và cách ly môi trường |
| Network/access profile | Không mở truy cập không kiểm soát |
| Backup/retention policy | Bảo vệ dữ liệu và môi trường |
| Secret reference | Liên kết credential mà không trả raw password |
| Stable resource/business key | Chống tạo trùng khi retry |
| Readiness/completion policy | Xác định provider `AVAILABLE` đã đủ hay cần connectivity |

Không nên cố ép mọi provider vào một enum database tier duy nhất nếu các tier có năng lực khác nhau. Platform có thể công bố **profiles** như `small/medium` với yêu cầu tối thiểu (vCPU/memory/storage/availability), rồi adapter chọn cấu hình hợp lệ và ghi **effective configuration** đã thực sự cấp.

Nếu provider thiếu HA hoặc backup bắt buộc cho production, adapter phải chặn hoặc báo không hỗ trợ. Không tự hạ tiêu chuẩn sản phẩm để “tạo được database”.

## 10. Chuẩn hóa trạng thái: Accepted, Applied, Ready và Degraded

Một lỗi thiết kế phổ biến là map mọi response 2xx sang `SUCCEEDED`. Cần phân biệt kết quả gửi lệnh và trạng thái resource:

| Trạng thái nền tảng | Ý nghĩa | Ví dụ nguồn |
| --- | --- | --- |
| `NOT_SUBMITTED` | Chưa gửi side effect | Step chưa claim hoặc chưa gọi adapter |
| `ACCEPTED` | Hệ thống đích nhận yêu cầu nhưng có thể đang xử lý | HTTP 202, provider operation ID |
| `APPLIED` | Cấu hình/tài nguyên đã được ghi ở nguồn đích | Repo ID hợp lệ, Kubernetes spec đã đổi |
| `PROVISIONING` | Resource đang hội tụ | DB creating, rollout đang chạy |
| `READY` | Điều kiện sử dụng của contract được xác minh | DB available + binding, deployment rollout đúng revision |
| `DEGRADED` | Tài nguyên tồn tại nhưng không đạt sức khỏe mong muốn | Pod lỗi, DB degraded |
| `DELETING` | Đã chấp nhận yêu cầu xóa, chưa xác minh hoàn tất | Kubernetes finalizer/provider delete operation |
| `REMOVED` | Đã xác minh điều kiện xóa theo contract | Resource UID không còn hoặc trạng thái terminal phù hợp |
| `UNKNOWN` | Không thể quan sát hoặc kết quả ghi chưa rõ | Network timeout, provider outage |
| `CONFLICTED` | State/owner/version không khớp | Tên giống nhưng UID khác, revision stale |

Không phải adapter nào cũng cần hỗ trợ **toàn bộ** trạng thái. Port chuyên biệt có thể dùng enum chặt hơn, nhưng mapping tổng nên đủ phân biệt “request đã nhận” với “resource đã dùng được”.

### Trạng thái thời điểm hiện tại và kết quả lịch sử

Job có thể đạt `SUCCEEDED` lúc 09:00 vì database `READY`; đến 10:00 DB bị `DEGRADED`. Đây là hai sự thật: **hoạt động provisioning đã thành công tại thời điểm xác minh**, còn **sức khỏe tài nguyên hiện tại có vấn đề**. Adapter quan sát cung cấp `observedAt`, và IDP không nên viết lại lịch sử job thành “chưa bao giờ thành công”.

## 11. Chuẩn hóa lỗi: không map theo HTTP status một cách máy móc

Hai provider có thể trả cùng HTTP status cho các nguyên nhân khác nhau. Một HTTP `403` có thể là policy từ chối đúng, hoặc credential của worker bị thiếu quyền so với thiết kế. Một `404` có thể là resource không tồn tại, nhưng cũng có thể do eventual consistency ngay sau lệnh tạo.

Một bảng phân loại gợi ý:

| Tín hiệu provider | Ngữ cảnh | Platform error | Hành động |
| --- | --- | --- | --- |
| `400/422` do giá trị region/tier không hợp lệ | Lỗi payload cụ thể | `INVALID_INPUT` | Developer sửa input |
| `403` do môi trường production bị cấm | Guardrail nghiệp vụ | `POLICY_DENIED` | Đổi môi trường hoặc xin phê duyệt |
| `403` do worker identity thiếu RBAC dự kiến | Cấu hình execution plane | `PLATFORM_DEFECT` | Platform sửa quyền theo least privilege |
| `409` resource name đã dùng bởi team khác | Conflict owner | `RESOURCE_CONFLICT` | Không overwrite; điều tra mapping |
| `409` do object version đổi | Optimistic concurrency | `RESOURCE_CONFLICT` | Workflow đọc lại/đánh giá desired version |
| `429` | Rate limit | `TRANSIENT` hoặc `CAPACITY_OR_QUOTA` theo ngữ nghĩa | Tôn trọng `Retry-After`, giới hạn request |
| `502/503` tạm thời | Provider gián đoạn | `TRANSIENT` | Bounded retry/backoff nếu an toàn |
| Timeout ở lệnh chỉ đọc | Không có side effect ghi | `TRANSIENT` | Retry đọc trong deadline |
| Timeout sau lệnh tạo DB | Side effect có thể xảy ra | `UNKNOWN_OUTCOME` | Observe trước khi retry ghi |
| `404` ngay sau create | Provider eventual consistency | `NOT_FOUND_PENDING` ở observer | Chờ/tra operation ID |
| `404` sau khi provider xác nhận xóa | Delete đã hoàn tất theo contract | `REMOVED` | Xác minh UID/owner/retention khi cần |
| API không hỗ trợ yêu cầu bắt buộc | Capability mismatch | `UNSUPPORTED_CAPABILITY` | Chọn lộ trình/provider phù hợp |

Một mapper không nên chỉ làm `if status >= 500 then retry`. Cần thêm:

- Operation type: đọc hay ghi?
- Provider request ID: có thể tra cứu kết quả chưa?
- Idempotency guarantee: provider có hỗ trợ token hoặc unique resource key không?
- Resource owner/UID/version: có thể áp cập nhật an toàn không?
- Deadline và retry budget còn không?
- Lỗi là một phần của policy nghiệp vụ hay lỗi hệ thống?
- Có `Retry-After` hoặc quota/rate limit được công bố không?

### Không để exception thô lọt qua contract

Đừng trả stack trace SDK, URL chứa token hoặc raw cloud response cho portal. Adapter có thể cung cấp `safeMessage` và `code` ổn định; log nội bộ lưu `providerRequestId`, tên operation, provider error code và correlation để điều tra theo quyền được kiểm soát.

## 12. Retry, idempotency và kết quả không rõ phải được thiết kế cùng contract

Adapter không thể giả định “gọi lại cùng phương thức” là an toàn. Sau một timeout ở lệnh ghi:

1. Provider có thể **chưa nhận** lệnh.
2. Provider có thể **đã nhận và đang xử lý**.
3. Provider có thể **đã hoàn tất side effect nhưng response bị mất**.

Nếu adapter tự tạo operation key mới khi retry, nó có thể tạo hai database hoặc hai pipeline. Một hợp đồng vững phải có **stable operation key** cho cùng ý định và phương thức **observe/lookup** theo request/resource key.

~~~mermaid
flowchart TD
    A["Gửi lệnh ghi với operationKey ổn định"] --> B{"Kết quả đã biết?"}
    B -->|Chắc chắn đã áp| C["APPLIED + ResourceRef"]
    B -->|Chấp nhận xử lý dài| L["ACCEPTED + providerRequestId"]
    B -->|Timeout/mất response| U["UNKNOWN_OUTCOME"]
    U --> O["Observe theo requestId/resourceKey/owner"]
    O --> D{"Đã xác minh outcome?"}
    D -->|Đúng resource/intent| C
    D -->|Chắc chắn chưa áp và retry an toàn| R["Retry cùng operationKey"]
    D -->|Không rõ/owner conflict| H["VERIFYING / NEEDS_PLATFORM_ACTION"]
    R --> A
    L --> O
~~~

### Hai lớp idempotency

- **Request idempotency của IDP:** `POST /services` lặp cùng `Idempotency-Key` và payload thì trả về operation đã tiếp nhận; không tạo job mới.
- **Side-effect idempotency của adapter:** cùng `operationId:stepKey` gọi provider nhiều lần phải không tạo duplicate resource trái ý định; hoặc phải trả `UNKNOWN_OUTCOME` để đối soát.

Provider token chỉ hữu ích nếu API thực sự hỗ trợ, phạm vi và TTL của token đủ cho retry window, payload giống nhau và không có side effect ngoài contract. Với provider không có token, có thể dùng stable resource name, unique constraint, lookup + owner check, serialized writer hoặc controller; **check-then-create riêng lẻ không tránh được race hoàn toàn** nếu không có ràng buộc phía server.

### Không để adapter tự retry vô hạn

Workflow hoặc execution policy nên giữ **retry budget và deadline cấp bước**, adapter có thể retry rất ngắn cho lỗi mạng đọc nếu được tính vào ngân sách chung. SDK retry mặc định cần được kiểm tra. Nếu worker retry 3 lần và SDK retry 3 lần trong mỗi attempt, provider có thể nhận tới 9 lời gọi cho một bước trước khi workflow biết.

## 13. Async API: tách submit, observe và completion contract

Một số API bên dưới đồng bộ với trạng thái tạo resource; số khác trả long-running operation. Nếu platform port chỉ có một hàm `create(): ResourceRef`, adapter cho provider bất đồng bộ buộc phải:

- Chờ hàng phút trong một HTTP request; hoặc
- Trả “resource đã tạo” quá sớm; hoặc
- Bịa một resource ID khi provider chưa có.

Hợp đồng tốt hơn có hai pha:

~~~typescript
interface LongRunningResourcePort<TIntent, TObservation> {
  submit(
    intent: TIntent,
    ctx: OperationContext
  ): Promise<Submission>;

  observe(
    lookup: ResourceLookup,
    ctx: ReadContext
  ): Promise<TObservation>;
}

type ReadContext = {
  operationId: string;
  correlationId: string;
  scope: ResourceScope;
  deadlineAt: string;
};

type ResourceLookup = {
  operationKey: string;
  providerRequestId?: string;
  providerResourceId?: string;
  logicalResourceKey: string;
};
~~~

Workflow sẽ lưu `Submission` cùng trạng thái/job ledger, sau đó lập lịch **verification** và hoàn tất khi observer xác nhận đúng điều kiện. Đừng chiếm worker slot chỉ để `sleep` hàng giờ chờ cloud operation. Durable timer/queue/callback giúp tiếp tục sau restart.

### Phản hồi API IDP tương ứng

~~~http
POST /v1/databases HTTP/1.1
Authorization: Bearer <user-access-token>
Idempotency-Key: payments-dev-db-14
Content-Type: application/json

{"serviceId":"billing-api","environment":"dev","profile":"postgres-small"}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-141
Content-Type: application/json

{"operationId":"op-141","status":"ACCEPTED"}
~~~

`202 Accepted` từ API IDP chỉ nên trả khi **job đã được ghi bền vững**. Nó không đồng nghĩa provider đã được gọi hoặc database đã `READY`. Khi operation đang `VERIFYING`, portal nên hiện next check/deadline và action an toàn, không khuyến khích bấm tạo lại.

## 14. Ranh giới bảo mật: tránh biến adapter thành confused deputy

Một adapter có credential mạnh có thể bị lạm dụng nếu client chỉ cần gửi tên tài nguyên rồi khiến worker làm thay. Đây là nguy cơ **confused deputy**: tác nhân có quyền cao thực hiện lệnh dựa trên yêu cầu chưa được phân quyền/giới hạn phù hợp.

Các kiểm soát cơ bản:

| Lớp | Quy tắc |
| --- | --- |
| Authentication | Xác định user/service identity trước API admission |
| Authorization | Kiểm user có quyền thao tác trên service/team/environment |
| Catalog mapping | Ánh xạ tenant/service tới account/project/namespace từ nguồn tin cậy |
| Policy | Validate template, tier, region, network, quota và approval |
| Workload identity | Mỗi adapter/worker có quyền tối thiểu theo provider/scope |
| Secret management | Credential được lấy theo reference; không lưu raw token trong job history |
| Transport | TLS, xác minh host và cấu hình endpoint theo allowlist |
| Input validation | Không nhận path/URL tùy ý để gọi provider với token có quyền cao |
| Output handling | Redact secrets, không trả provider exception chứa dữ liệu nhạy cảm |
| Audit | Lưu ai yêu cầu, policy/version, adapter/action, resource ID, outcome |

Ví dụ: `KubernetesAdapter` được dùng bởi template deploy `dev` không nên có `cluster-admin` trên toàn bộ cluster. Nếu cần tạo namespace cấp cluster, có thể dùng **provisioning worker riêng** với quyền được ràng buộc và admission chặt hơn; worker deploy thông thường dùng namespace-scoped RBAC.

### Recheck policy ở thời điểm side effect

Một job có thể nằm trong queue 30 phút. Trong lúc đó owner của service đổi, approval production hết hạn hoặc quyền bị thu hồi. Adapter/workflow không được coi kết quả admission cũ là quyền vĩnh viễn. Trước side effect đặc quyền, execution layer nên xác minh **policy còn hiệu lực đối với operation/version/scope hiện tại**. Nếu policy engine không sẵn sàng, việc thiếu phản hồi không tự biến thành `ALLOW`.

### Không dùng user token lâu dài trong queue

Thay vì phát user access token trong message, lưu `requesterSubject` và policy decision reference, rồi dùng workload identity hạn chế quyền với ràng buộc tenant/resource đã được xác minh. Nếu provider cần delegated user auth, phải thiết kế ủy quyền có thời hạn, làm mới/thu hồi và kiểm toán phù hợp; không sao chép credential vô thời hạn vào workflow state.

## 15. Schema validation và mapping phải có các invariant rõ

Một adapter thường có logic dịch tên, scope, default và cấu hình profile. Những logic này phải **deterministic** và có kiểm thử.

Ví dụ:

| Platform field | Mapping/provider field | Điều kiện |
| --- | --- | --- |
| `serviceId` | Repository slug / Kubernetes name | Chuẩn hóa ký tự; không collision, stable qua retry |
| `environment=dev` | Cloud account + cluster + namespace | Mapping từ catalog/config, không từ client tự khai |
| `databaseProfile=small` | Tier/CPU/storage cụ thể | Đáp ứng yêu cầu tối thiểu và budget |
| `templateRevision` | Git template commit | Pin revision, không tự trỏ latest khi retry |
| `networkProfile=internal` | Private networking/security groups | Không fallback sang public |
| `resourceOwner` | Team access/labels/provider tags | Kèm kiểm owner thực, tránh nhận nhầm resource |
| `desiredRevision` | Git SHA/CRD generation/provider version | Chống worker cũ ghi đè intent mới |

Một ví dụ mapping profile:

~~~yaml
# Mô hình minh họa, không phải cấu hình chuẩn của cloud vendor.
profiles:
  postgres-small:
    engine: postgres
    requiredAvailability: single-zone
    minStorageGiB: 20
    networkAccess: private
    backupRequired: true

bindings:
  dev:
    provider: database-provider-a
    accountRef: cloud-dev-account
    regionPolicy: approved-dev-regions
    credentialRef: workload-identity-db-dev
~~~

Nếu provider không thể đáp ứng `backupRequired=true`, adapter phải báo không hỗ trợ/không hợp lệ. Không âm thầm bỏ yêu cầu chỉ để hoàn thành request. **Default của provider không phải tự động là default được IDP phê duyệt**.

### Validate trước và sau mapping

- **Trước:** contract schema và quyền yêu cầu có hợp lệ?
- **Trong mapping:** có thông tin provider cần nhưng contract chưa biểu diễn? Có capability thiếu?
- **Sau:** effective request có nằm trong policy/quotas và không chứa field cấm không?
- **Khi đọc lại:** resource thực có khớp effective request và owner đã được phê duyệt không?

Đừng chỉ so với input client ban đầu; hãy lưu **normalized intent và effective configuration** làm bằng chứng, tránh sai khác do provider defaults.

## 16. Provider-specific extensions: mở rộng có kiểm soát

Abstraction quá chung thường rơi vào một trong hai cực đoan:

- **Lowest common denominator:** bỏ tính năng quan trọng để mọi provider giống nhau.
- **Leaky abstraction:** nhét toàn bộ JSON/SDK model vào contract, khiến platform phụ thuộc provider.

Một giải pháp là phân tầng:

1. **Core contract:** yêu cầu bắt buộc cho mọi provider trong một capability (identity, owner, stable status, error semantics).
2. **Profiles/capabilities:** bộ tính năng sản phẩm có ý nghĩa (backup, HA, private network, branch protection).
3. **Provider-specific extension được kiểm soát:** namespace rõ, schema/version, policy validation và chỉ người có quyền mới dùng.
4. **Không hỗ trợ:** trả lỗi rõ, không “ignore unknown fields” với trường ảnh hưởng bảo mật.

~~~json
{
  "resourceType": "ManagedPostgres",
  "profile": "production-ha",
  "extensions": {
    "database-provider-a/v1": {
      "maintenanceWindow": "sun-02-00"
    }
  }
}
~~~

Chỉ minh họa cấu trúc. Một extension không được phép cho caller ghi tùy ý `publicAccess=true` để bỏ qua network policy của core. Quy tắc ưu tiên phải được định nghĩa: **guardrail bắt buộc của platform luôn thắng** tùy chỉnh provider của người dùng.

## 17. Concurrency và rate limit: bảo vệ provider mà không che giấu lỗi

Adapter là điểm thích hợp để instrument **provider-specific rate limits**, nhưng chính sách năng lực tổng vẫn thuộc execution scheduler/quota layer.

Ví dụ một bước tạo DB có thể cần:

- Một permit global side effect.
- Một permit của tenant.
- Một permit `cloud-account-A/create-db`.
- Token từ bucket giới hạn request/giây.
- Khóa resource key để không tạo hai DB cùng định danh.
- Retry budget và deadline cấp step.

~~~mermaid
flowchart TD
    I["Step đã đủ dependency"] --> P{"Policy và quota còn hợp lệ?"}
    P -->|Không| D["BLOCKED_POLICY / QUOTA_EXCEEDED"]
    P -->|Có| C{"Có concurrency/rate permit?"}
    C -->|Không| W["WAITING_CAPACITY; hẹn lại bền vững"]
    C -->|Có| A["Adapter submit với operationKey"]
    A --> O["Quan sát kết quả"]
    O --> R{"Ready, retry, verify hay conflict?"}
    R -->|Ready| S["Persist verified result"]
    R -->|Tạm lỗi| B["Bounded backoff + jitter"]
    R -->|Không rõ| V["VERIFYING, không create mù"]
    R -->|Conflict| E["Báo owner/version mismatch"]
    B --> C
~~~

Adapter không nên nuốt `429` rồi chờ vô hạn bên trong một HTTP call. Nó có thể chuẩn hóa `Retry-After` và các rate-limit headers, sau đó trả tình trạng cho scheduler để lên lịch có giới hạn. Nếu SDK đã retry tự động, phải biết số attempt thực tế để không nhân tải ngoài ngân sách.

### Timeout nhiều lớp

- **API admission timeout:** thời gian nhận/commit job, không phải thời gian cấp resource.
- **Provider call timeout:** giới hạn một lần submit/observe.
- **Step deadline:** tổng thời gian activity/retry.
- **Operation deadline:** toàn bộ lộ trình.
- **Readiness deadline:** thời gian đợi resource hội tụ.
- **Lease/visibility timeout:** quyền claim của worker/queue, không có nghĩa provider hủy side effect.

Adapter nhận **remaining deadline budget** thay vì một timeout cố định dài hơn thời gian job còn lại. Với lệnh ghi timeout, không coi kết quả là chưa được thực hiện.

## 18. Adapter và reconciliation: đọc thực tế trước khi sửa

Một adapter chỉ có phương thức write rất dễ bị dùng thành vòng lặp “chạy lại Create/Update khi chưa Ready”. Cần thiết kế **observer** và **comparison contract** để phân biệt:

| Observation | Ý nghĩa | Quyết định |
| --- | --- | --- |
| `MATCHED_READY` | Resource đúng ID/owner/spec và Ready | Không mutate; hoàn tất bước |
| `MATCHED_NOT_READY` | Resource đúng nhưng đang provisioning/rollout | Chờ với deadline hoặc nhận event |
| `NOT_FOUND_PENDING` | Có thể chưa hiển thị do eventual consistency | Đọc tiếp, không kết luận chưa tạo |
| `CONFIRMED_NOT_APPLIED` | Có bằng chứng request chưa áp | Retry ghi nếu an toàn |
| `CONFIG_MISMATCH` | Resource khác desired state | Xem drift, version và ownership |
| `OWNERSHIP_MISMATCH` | Tài nguyên cùng tên nhưng khác owner/UID | Không adopt/xóa, điều tra |
| `STALE_GENERATION` | Kết quả thuộc intent cũ | Không overwrite state mới |
| `OBSERVATION_UNAVAILABLE` | Provider không đọc được | Bounded read retry, giữ `VERIFYING` |
| `DELETING` | Đã gửi delete nhưng resource còn | Quan sát finalizer/provider operation |
| `REMOVED` | Đã xác minh xóa theo policy | Đóng cleanup action |

### Read-after-write không luôn nhất quán tức thì

Một create được chấp nhận lúc 09:00 có thể chưa xuất hiện qua endpoint list/describe lúc 09:00:02. Một `404` ngay sau create không luôn chứng minh chưa có side effect. Adapter cần biết provider có **eventual consistency**, request-status endpoint, thời gian trễ quan sát và cách tìm resource theo stable key.

### Chỉ sửa field thuộc quyền sở hữu

GitOps controller có thể sở hữu manifest, autoscaler sở hữu replicas, IDP sở hữu image release intent. Adapter không được dùng `replace` toàn bộ Deployment nếu làm mất thay đổi của field owner khác. Với provider hỗ trợ version/field ownership, dùng preconditions phù hợp; nếu không, serialize writer và định nghĩa giới hạn bảo đảm.

Reconciliation **không đồng nghĩa tự xóa mọi tài nguyên không có trong inventory**. Tài nguyên mồ côi hoặc ownership chưa rõ cần triage, kiểm retention và dữ liệu trước khi cleanup.

## 19. Lưu trạng thái bền vững và chứng cứ bên ngoài adapter

Một adapter thường được gọi trong worker có thể bị kill ở bất kỳ thời điểm nào. Để workflow có thể resume, cần lưu đủ thông tin:

| Lưu ở job/effect store | Lý do |
| --- | --- |
| `operationId`, `stepKey`, `attemptId` | Correlate lệnh và kết quả |
| `contractVersion`, `adapterVersion` | Biết semantics đang áp dụng |
| `normalizedIntent`, `effectiveConfigHash` | Replay/verify không đổi ý định |
| `resourceKey`, `ownerTenant` | Tìm resource và giới hạn quyền |
| `operationKey`, `providerRequestId` | Tra kết quả sau timeout/restart |
| `providerResourceId`, `resourceUid` | Tránh nhận nhầm tên tái sử dụng |
| `effectStatus` và `verificationStatus` | Phân biệt SUBMITTED/UNKNOWN/READY |
| `desiredVersion`, `observedVersion` | Chặn stale callback/worker |
| `nextVerifyAt`, `deadlineAt` | Durable timer |
| `safeErrorCode`, `retryBudget` | Xử lý lỗi có giới hạn |
| `evidenceRef`, `observedAt` | Audit và điều tra |
| `policyDecisionRef` | Giải thích quyết định quyền tại thời điểm đó |

Dữ liệu nên được lưu ở coordinator/job ledger trong ranh giới transaction phù hợp; **không lưu duy nhất trong RAM của adapter**. Không bắt adapter tự ghi thẳng vào hàng chục bảng ứng dụng một cách thiếu thống nhất. Có thể để adapter trả `Submission`/`Observation` bất biến cho workflow rồi workflow commit ledger/outbox.

Nếu worker chết sau khi provider thực hiện side effect nhưng trước DB commit, adapter lần sau phải có cách **observe theo operation key/resource ID**. Phải đối soát trước khi gọi lại thao tác ghi.

## 20. Một triển khai adapter mẫu có phân lớp rõ

Ví dụ pseudocode TypeScript cho một provider tạo repository. Code chỉ nhằm minh họa logic; các phương thức của `providerClient` và `policyContext` không phải SDK thật.

~~~typescript
class ManagedRepositoryAdapter implements RepositoryProvisioningPort {
  constructor(
    private readonly directory: ProviderDirectory,
    private readonly providerClient: GitProviderClient,
    private readonly mapper: RepositoryMapper,
  ) {}

  async ensureRepository(
    intent: RepositoryIntent,
    ctx: OperationContext,
  ): Promise<Submission> {
    // Context phải do execution layer tạo và đã kiểm quyền.
    const binding = await this.directory.resolveGitBinding(ctx.scope);

    this.mapper.assertAllowed(intent, binding, ctx);
    const address = this.mapper.stableRepositoryAddress(intent, binding);

    // Lookup trước, không coi trùng tên = tài nguyên thuộc mình.
    const existing = await this.providerClient.findByAddress(address);
    if (existing) {
      this.mapper.assertOwner(existing, ctx.scope);
      this.mapper.assertCompatible(existing, intent);
      return {
        kind: "APPLIED",
        resource: this.mapper.toResourceRef(existing, ctx.scope),
      };
    }

    try {
      const request = this.mapper.toCreateRequest(
        intent, binding, ctx.operationKey,
      );
      const receipt = await this.providerClient.create(request);

      if (receipt.kind === "ASYNC_ACCEPTED") {
        return {
          kind: "ACCEPTED",
          providerRequestId: receipt.requestId,
        };
      }

      return {
        kind: "APPLIED",
        resource: this.mapper.toResourceRef(
          receipt.repository, ctx.scope,
        ),
      };

    } catch (error) {
      // Lỗi mơ hồ phải được trả về để workflow đối soát.
      return this.mapper.normalizeProviderError(error, ctx);
    }
  }

  async observeRepository(
    lookup: RepositoryLookup,
    ctx: ReadContext,
  ): Promise<RepositoryObservation> {
    const binding = await this.directory.resolveGitBinding(ctx.scope);
    const raw = await this.providerClient.findByOperationOrAddress(
      binding, lookup,
    );
    return this.mapper.toObservation(raw, lookup, ctx.scope);
  }
}
~~~

Mẫu trên vẫn cần các điều kiện production:

- **Check-then-create race:** hai worker có thể cùng thấy repo chưa tồn tại. Cần unique identity server-side, IDP resource serialization hoặc xử lý `AlreadyExists` bằng lookup/owner validation.
- **Cancellation:** sau khi job hủy, adapter không tiếp tục side effect mới; lệnh đã gửi vẫn phải được đối soát.
- **Timeout:** mỗi call tôn trọng remaining deadline và khả năng hủy chờ cục bộ, không hứa provider đã dừng.
- **Credential:** provider client dùng workload identity/secret reference đúng scope, không nhận token raw từ request.
- **Audit:** ghi provider request ID, mã lỗi/decision không nhạy cảm và correlation.
- **Provider errors:** chỉ normalizer được biết SDK exception; workflow nhận mã lỗi chuẩn.
- **Policy:** adapter không được tự chuyển môi trường dev sang production hay tự nới quyền để thành công.
- **State semantics:** `APPLIED` không phải `READY` nếu contract còn yêu cầu branch protections/CI integration được xác minh.

Đối với thao tác ghi có nhiều sub-operations như tạo repo rồi cấu hình branch protection, nên xem xét **tách thành hai bước workflow rõ ràng**, nếu từng bước có side effect/permission/retry/compensation riêng. Đừng che khuất partial success trong một adapter dài khó phục hồi.

## 21. Contract tests: kiểm adapter theo bất biến của platform

Unit test riêng mapper là cần thiết nhưng chưa đủ. Một adapter có thể pass unit tests mà khi gọi provider thật vẫn lỗi do auth, rate limits, eventual consistency hoặc version semantics.

Nên kiểm thử theo nhiều lớp:

| Lớp | Kiểm thử gì? | Khi nào |
| --- | --- | --- |
| **Schema/contract tests** | Request/response đúng kiểu, field bắt buộc, enum/version | Mỗi thay đổi contract |
| **Pure mapping tests** | Scope, name, owner, profile, error/status mapping | Mỗi commit mapper |
| **Port conformance tests** | Bất biến của `ensure/observe`, idempotency, errors | Mỗi adapter implementation |
| **Provider sandbox tests** | API/SDK thật, permissions, capabilities, rate, consistency | CI theo môi trường cô lập |
| **Workflow integration tests** | Job state, outbox, retry, unknown outcome, compensation | Mỗi lộ trình |
| **Security tests** | Cross-tenant isolation, credential/privilege boundaries | Trước rollout, khi policy đổi |
| **Fault injection** | Timeout sau side effect, 429/503, duplicate callback, crash | Định kỳ và trước nâng cấp quan trọng |
| **Compatibility tests** | Contract v1/v2, adapter cũ/mới, workflow history cũ | Khi migration |

### Một bộ test contract dùng lại cho nhiều adapter

~~~typescript
// Pseudocode theo kiểu test suite, chưa gắn với framework thật.
function repositoryPortContract(factory: AdapterTestFactory) {
  test("same operation key does not create duplicate repo", async () => {
    const port = await factory.newPort();
    const intent = factory.validIntent();
    const ctx = factory.validContext("op-1:repo");

    await port.ensureRepository(intent, ctx);
    await port.ensureRepository(intent, ctx);

    const resources = await factory.listResourcesFor(intent);
    expect(resources).toHaveLength(1);
  });

  test("existing repo with foreign owner is never adopted", async () => {
    const port = await factory.newPort();
    const intent = factory.validIntent();
    await factory.seedForeignOwnedRepo(intent);

    const result = await port.ensureRepository(
      intent, factory.validContext("op-2:repo"),
    );
    expect(result.kind).toBe("REJECTED");
    expect(result.error.category).toBe("RESOURCE_CONFLICT");
  });

  test("timeout after accepted write is not called not-created", async () => {
    const port = await factory.newPort();
    await factory.simulateAmbiguousWriteTimeout();

    const result = await port.ensureRepository(
      factory.validIntent(),
      factory.validContext("op-3:repo"),
    );
    expect(result.kind).toBe("UNKNOWN_OUTCOME");
  });
}
~~~

Đây là **mã kiểm thử khái niệm**. Một số provider chỉ có thể bảo đảm chống trùng trong một phạm vi/thời gian; test phải nêu điều kiện và đánh giá các giới hạn đó. Nếu port hứa điều không thể thực hiện cho provider, cần sửa contract/capability, không làm giả test để PASS.

### Consumer-driven contract

Portal/workflow có thể công bố những hành vi bắt buộc: trạng thái `UNKNOWN_OUTCOME` được chấp nhận, mã lỗi `POLICY_DENIED` có `userAction`, `ResourceRef` có owner/UID, `READY` luôn có evidence. Khi adapter nâng cấp, contract tests giúp biết thay đổi có phá consumer hay không.

## 22. Kiểm thử lỗi và race ở ranh giới provider

Một ma trận kiểm thử hữu ích:

| Sự cố | Adapter và workflow phải làm gì |
| --- | --- |
| Provider trả 2xx nhưng resource chưa Ready | Trả `ACCEPTED/APPLIED` đúng nghĩa, không báo workflow success sớm |
| Create resource timeout sau khi provider đã tạo | `UNKNOWN_OUTCOME`, observe theo stable key, không tạo trùng |
| Read-after-write tạm trả `404` | Không coi ngay là chắc chưa tạo |
| Provider trả `429` với `Retry-After` | Chuẩn hóa và lên lịch retry trong budget |
| Provider `503` kéo dài | Bounded retry, circuit breaker và trạng thái rõ |
| `403` do policy nghiệp vụ | `POLICY_DENIED`, không retry để vượt quyền |
| `403` do worker RBAC sai | `PLATFORM_DEFECT`, không tự nâng thành admin |
| Tên repository trùng nhưng owner khác | `RESOURCE_CONFLICT`, chặn nhận nhầm |
| Resource cùng tên bị xóa rồi tạo lại với UID mới | Không nhận làm kết quả cũ nếu UID/version không khớp |
| Worker cũ gửi update sau desired revision mới | CAS/fencing/precondition chặn stale write |
| Provider không hỗ trợ branch protection bắt buộc | `UNSUPPORTED_CAPABILITY` trước side effect nếu có thể |
| Hai worker cùng create repo | Unique key/provider conflict + owner lookup, không duplicate |
| Git API đã tạo repo nhưng setup CI fail | Workflow ghi partial success, compensator theo policy riêng |
| Kubernetes patch thành công nhưng Pod không Ready | Adapter observer báo chưa đạt completion contract |
| Kubernetes webhook/event đến lặp | Inbox/conditional transition chặn kết thúc bước hai lần |
| Provider request ID thuộc tenant khác | Correlation và authorization chặn áp vào job |
| Adapter thiếu quyền cloud project production | Không fallback sang quyền/credential rộng |
| Secret manager trả credential cũ đã thu hồi | Không tiếp tục mutation thiếu xác thực; recheck đúng quy trình |
| Provider SDK thay đổi error type | Contract tests phát hiện mapping sai |
| Adapter v2 deployed khi job v1 còn chờ | Routing/version hoặc migration có bảo đảm |
| Adapter bị restart giữa write và DB commit | Effect journal và observe cho phép recovery |
| Delete request được nhận nhưng resource vẫn đang Deleting | Không báo `REMOVED` trước khi xác minh |
| Resource có dữ liệu/owner đã chuyển | Compensation không xóa mù |
| Queue backlog và SDK cùng retry | Rate/concurrency budget không bị nhân vượt kiểm soát |

Kết quả test phải kiểm **side effect thật** (số resource, owner, revision, quota), không chỉ nhìn return value của một mock method.

## 23. Versioning contract và quản lý thay đổi adapter

Một IDP tồn tại lâu hơn vòng đời của một SDK. Có thể thay Git provider, đổi cloud account, nâng Kubernetes version hoặc tái cấu trúc workflow. Cần **version hóa ranh giới**:

| Thành phần | Nội dung cần version | Rủi ro |
| --- | --- | --- |
| Platform port/DTO | Field, enum, trạng thái, errors | Consumer đọc sai |
| Adapter implementation | Logic mapping, retry/capability behavior | Một provider thay đổi semantics |
| Provider SDK/API | Endpoint/version/error fields | Adapter không tương thích |
| Resource profile | Tier/network/backup mappings | Tạo resource khác chuẩn |
| Template | Generator, manifest và policy assumptions | Job cũ resume theo template mới |
| Workflow | DAG và completion policy | Replay hoặc compensation sai |
| Observation schema | Cách lưu evidence/version | Không đọc được history cũ |

### Quy tắc tiến hóa

1. Ưu tiên thay đổi **backward-compatible**: thêm field optional có default rõ, giữ meaning của enum đang dùng.
2. Không đổi ý nghĩa `READY` từ “provider available” thành “endpoint healthy” mà không nâng completion policy/version.
3. Với field bắt buộc mới, cung cấp migration hoặc adapter v1/v2 trong giai đoạn chuyển tiếp.
4. Job đang chạy phải giữ `contractVersion`, `workflowVersion`, `templateRevision` và normalized intent đã commit.
5. Provider API version mới cần chạy conformance/contract tests trên sandbox.
6. Khi deprecate adapter, xác định những job/callback cũ còn chờ và đường resume/re-drive.
7. Audit thay đổi policy/capability và công bố ảnh hưởng tới template/developer.

### Không để adapter tự cập nhật default theo runtime

Một job bắt đầu hôm qua với profile `small` không nên sáng nay cấp tier đắt hơn chỉ vì mapping adapter mới đã đổi. Platform cần pin **effective profile/version** hoặc có migration/approval rõ. Các guardrail an ninh hiện tại vẫn phải được kiểm tra lại trước side effect; giữ lịch sử ý định không có nghĩa bỏ policy mới.

## 24. Đưa adapter mới vào hoạt động mà không tăng blast radius

Một adapter mới có thể đi qua các giai đoạn:

~~~mermaid
flowchart LR
    A["Contract + mapper tests"] --> B["Provider sandbox integration"]
    B --> C["Shadow observe / compare"]
    C --> D["Canary ở tenant dev opt-in"]
    D --> E["Limited rollout"]
    E --> F["Rộng hơn theo policy/SLO"]
    D -->|Lỗi| R["Pause / rollback routing"]
    E -->|Lỗi| R
~~~

**Shadow observe** là chế độ chỉ đọc: adapter mới quan sát resource và so mapping với adapter cũ mà không tạo side effect. Nó hữu ích để phát hiện khác biệt status, owner, version và eventual consistency trước khi chuyển writer.

Trong canary:

- Chọn phạm vi tenant/environment cụ thể; production cần điều kiện riêng.
- Giới hạn operation type, region, số resource và concurrency.
- So sánh success/readiness và false success, không chỉ HTTP latency.
- Ghi providerRequestId/resourceRef/evidence để rollback routing.
- Không đổi writer đang thực thi giữa một operation mà thiếu version/ownership handoff.
- Có kill switch dừng **side effect mới** nhưng vẫn cho phép observe/reconciliation an toàn.
- Có kế hoạch xử lý partial success nếu adapter tạo được tài nguyên nhưng workflow không hoàn tất.

Rollback adapter code **không rollback các resource đã tạo**. Những resource cần giữ inventory và được quản trị bởi workflow/compensation theo policy.

## 25. Observability và vận hành tích hợp

Một adapter là nơi nhìn thấy độ trễ và lỗi provider. Nhưng kết quả sản phẩm cần được nối từ API self-service tới resource Ready.

| Metric | Câu hỏi được trả lời |
| --- | --- |
| `adapter_requests_total{adapter,operation,result}` | API provider nào đang lỗi hoặc bị từ chối? |
| `adapter_request_duration_seconds{adapter,operation}` | Latency p95/p99 của provider call thế nào? |
| `adapter_normalized_errors_total{category}` | Bao nhiêu lỗi input/policy/transient/conflict? |
| `adapter_unknown_outcomes_total{resource_type}` | Có bao nhiêu side effect không rõ sau timeout? |
| `adapter_rate_limited_total{provider}` | Quota/rate API đích có bị chạm không? |
| `adapter_capability_rejections_total{capability}` | Golden path yêu cầu năng lực provider chưa có? |
| `adapter_resource_verification_seconds{kind}` | Từ submit tới trạng thái Verified Ready mất bao lâu? |
| `adapter_owner_mismatch_total{kind}` | Bao nhiêu lần suýt nhận nhầm resource? |
| `adapter_status_mapping_conflicts_total` | Callback/status provider có mâu thuẫn? |
| `idp_time_to_service_ready_seconds{template}` | Developer mất bao lâu để nhận dịch vụ dùng được? |
| `idp_orphan_resources_detected_total` | Có resource nào tạo rồi thất lạc trong inventory? |

Labels nên có cardinality thấp; không gắn `operationId`, resource UID, tên repo hoặc người dùng vào metric labels. Dùng log/trace có quyền đọc phù hợp để liên kết `correlationId`, `operationId`, `stepKey`, `adapterVersion`, `providerRequestId`, `resourceRef` và `normalizedErrorCode`. Không ghi token, kubeconfig, raw password hay provider response chứa secret.

### Runbook khi adapter có lỗi mapping

1. Xác định adapter/contract version và provider operation đang bị ảnh hưởng; tạm dừng routing canary nếu cần.
2. Lấy operation ID, normalized intent, effective config hash, resourceRef và providerRequestId.
3. Kiểm bằng chứng **actual provider state** trong đúng tenant/account/cluster; không dựa chỉ vào job status.
4. So sánh error/status mapping với contract và capability manifest.
5. Kiểm ownership/UID/version và tác động nào đã gửi; tránh replay write mù.
6. Sửa mapping/client policy trong môi trường sandbox, chạy conformance tests.
7. Rollout giới hạn, theo dõi false success, conflicts, cost và provider rate.
8. Đối soát những operation bị ảnh hưởng; nếu cần cleanup, thực hiện với policy và approval rõ.
9. Ghi sự cố vào audit/runbook và cập nhật platform contract tests để tránh lặp lại.

## 26. Bài tập tình huống

### Bài tập 1 — Port thiết kế quá thấp

Workflow gọi `GitAdapter.post("/orgs/x/repos", body)`, rồi phân tích `HTTP 422` và `HTTP 409` bằng logic trong từng template. Khi đổi Git provider, phải sửa 30 template. Bạn thay đổi kiến trúc ra sao?

**Gợi ý:** tạo port `EnsureRepository/ObserveRepository`, repository intent có schema và mapper vendor riêng; error taxonomy được chuẩn hóa trong adapter, workflow nhận platform errors và status thống nhất. Template chỉ phụ thuộc vào capability.

### Bài tập 2 — Provider không hỗ trợ guardrail bắt buộc

Golden path production yêu cầu branch protection. Git provider B có thể tạo repo nhưng API không cung cấp tính năng này. Có được trả thành công và ghi log cảnh báo không?

**Gợi ý:** không khi đây là điều kiện bắt buộc. Capability negotiation/validation phải chặn từ sớm hoặc chọn provider/lộ trình được duyệt; không silently drop requirement.

### Bài tập 3 — Cloud API trả 202

Adapter gọi create database được `202 + requestId` rồi trả `SUCCEEDED` ngay. Developer sau đó không kết nối được vì DB `CREATING`. Phải sửa gì?

**Gợi ý:** tách `Submission.ACCEPTED` và `ResourceObservation.READY`, có durable verification, completion policy và timeout; IDP chỉ báo Ready khi đủ evidence.

### Bài tập 4 — Timeout sau tạo resource

Worker gửi `CreateDatabase` và timeout. Attempt sau tạo lại với tên khác để tránh `AlreadyExists`. Rủi ro gì?

**Gợi ý:** tạo duplicate DB và chi phí. Cần stable operation key, provider request lookup, tên business key ổn định và `UNKNOWN_OUTCOME → VERIFYING` trước retry.

### Bài tập 5 — Tenant isolation

Client đưa `cloudAccountId=production-admin` vào payload; adapter dùng cloud admin credential để cấp DB mặc dù user chỉ có quyền dev. Ranh giới nào sai?

**Gợi ý:** adapter đã tin mapping do client tự khai; platform phải resolve account từ catalog/policy, identity theo scope và recheck authorization trước side effect.

### Bài tập 6 — Lỗi SDK thay đổi

Provider SDK mới chuyển lỗi rate limit từ exception `TooManyRequests` sang error body mới; adapter trả `PLATFORM_DEFECT` thay vì `TRANSIENT` và job dừng. Cách ngăn tái diễn?

**Gợi ý:** adapter conformance tests với SDK/API version, mapping dựa trên mã/headers đáng tin và tình huống 429, contract error ổn định, rollout canary với metrics.

### Bài tập 7 — GitOps và direct writer

Template deploy qua GitOps, nhưng Kubernetes adapter cũng patch image trực tiếp cho nhanh; sau đó image nhảy giữa hai phiên bản. Làm gì?

**Gợi ý:** xác định một owner của desired state; adapter cập nhật Git/CRD/revision rồi quan sát controller, không thêm writer cùng field. Kiểm version/generation và readiness.

### Bài tập 8 — Version contract thay đổi khi job đang chờ

Một job bắt đầu với workflow v1 và profile `postgres-small`, đang chờ approval. Adapter v2 thay mapping `small` sang tier khác. Sau approval, có thể dùng mapping mới ngay không?

**Gợi ý:** cần giữ normalized intent/effective profile/contract version của job; thay đổi cần migration hoặc quyết định có kiểm soát, đồng thời kiểm lại policy hiện hành. Không âm thầm cấp resource khác ý định đã được duyệt.

## 27. Checklist thiết kế adapter cho Internal Developer Platform

1. **Bắt đầu từ capability sản phẩm:** xác định người dùng muốn đạt điều gì, đừng copy cấu trúc API provider thành platform contract.
2. **Phân tách port và adapter:** workflow nói ngôn ngữ nghiệp vụ; adapter hiểu SDK/HTTP và mapping.
3. **Định nghĩa dữ liệu có kiểu:** intent, scope, resourceRef, operationKey, submission, observation, errors và evidence.
4. **Hỗ trợ sự khác biệt có thật:** capability discovery/validation; unsupported phải báo rõ.
5. **Ghi rõ completion semantics:** accepted, applied, ready, degraded, deleting và removed không đồng nghĩa.
6. **Chuyển lỗi theo ngữ cảnh:** source operation, read/write, policy/RBAC, idempotency và eventual consistency.
7. **Idempotency hai lớp:** request API chống gửi lặp; adapter side effect có stable key và đường observe.
8. **Không retry ghi mù:** timeout sau side effect phải xác minh trước khi gọi lại.
9. **Dùng durable workflow state:** intent/version/effect evidence và outbox/inbox do coordinator quản lý.
10. **Kiểm tra quyền ở mọi ranh giới:** user authz, catalog mapping, policy hiện hành và workload identity tối thiểu.
11. **Bảo vệ thông tin nhạy cảm:** credentials từ secret manager, logs/error responses được redact.
12. **Ngăn stale writes:** resource UID/version, desired generation, compare-and-set/field ownership hoặc single writer.
13. **Giới hạn tải provider:** rate/concurrency, retry budgets, backoff/jitter và circuit breaker.
14. **Không che partial success:** side effect nhiều bước cần workflow với compensation/forward recovery minh bạch.
15. **Có contract tests dùng lại:** unit mapping, provider sandbox, fault injection, security và compatibility.
16. **Version hóa contract và effective profile:** job cũ có thể resume khi adapter/template/SDK nâng cấp.
17. **Rollout hạn chế phạm vi:** shadow reads, canary, pause/kill switch và resource inventory.
18. **Quan sát theo giá trị:** đo time-to-ready, normalized errors, unknown outcomes, false success và orphan resources.
19. **Runbook cho mapping failure:** điều tra provider state trước sửa, không replay side effect bừa.
20. **Giữ ownership sản phẩm rõ ràng:** adapter không trở thành policy engine, workflow engine hoặc service catalog thứ hai.

## Ghi nhớ

**Adapter không chỉ là lớp bọc SDK.** Nó là ranh giới ngữ nghĩa giữa **ý định và bảo đảm của Internal Developer Platform** với **API, trạng thái, lỗi, quyền và độ trễ của hệ thống bên dưới**. Một adapter tốt biến request chuẩn thành hành động đúng provider, trả lại kết quả có thể kiểm chứng, mô tả trung thực các năng lực không hỗ trợ và bảo vệ hệ thống khỏi retry trùng, stale writes, quyền quá rộng hoặc false success.

Khi port được thiết kế từ nhu cầu của developer và adapter được kiểm bằng contract tests, nền tảng có thể đổi provider hoặc nâng phiên bản mà không bắt từng template, workflow và portal học lại API của nhà cung cấp. Đó là nền tảng cho những **golden paths tự phục vụ nhất quán, có guardrail và dễ vận hành**.
