# Thiết kế adapter giữa hợp đồng nền tảng và API hệ thống bên dưới

Internal Developer Platform (IDP) cần cung cấp một giao diện nhất quán để developer tạo và vận hành service, database, queue, cache, network hoặc workload runtime. Trong khi đó, mỗi hệ thống bên dưới có API, mô hình dữ liệu, trạng thái, cách xác thực và giới hạn riêng. Một cloud provider có thể tạo database qua REST API; một nền tảng Kubernetes yêu cầu Custom Resource; một hệ thống cũ chỉ hỗ trợ CLI hoặc ticket. Nếu portal và pipeline phụ thuộc trực tiếp vào từng API, mỗi thay đổi của provider sẽ lan sang mọi consumer.

**Adapter** là thành phần chuyển đổi giữa hợp đồng mà IDP công bố và giao diện của hệ thống đích. Adapter nhận một yêu cầu theo mô hình nền tảng, kiểm tra capability và policy, ánh xạ dữ liệu sang API cụ thể, điều phối thao tác, chuẩn hóa kết quả và trả trạng thái theo contract chung. Nó tạo ranh giới giúp IDP duy trì trải nghiệm ổn định trong khi implementation phía dưới có thể thay đổi.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, adapter kết nối self-service API, service catalog và runtime/resource controller với các hệ thống như cloud provider, Kubernetes, database service, secret store, CI/CD, DNS, certificate authority và observability platform. Adapter cần giữ đúng semantics của contract, bảo vệ quyền truy cập, xử lý khác biệt của provider và làm rõ các giới hạn mà nền tảng không thể che giấu.

## Vì sao cần adapter?

Một IDP thường tích hợp nhiều hệ thống được xây dựng độc lập. Mỗi hệ thống có cách đặt tên resource, biểu diễn cấu hình, xử lý lỗi và quản lý vòng đời khác nhau. Nếu developer phải biết từng API, self-service không còn là một giao diện thống nhất.

Ví dụ cùng một yêu cầu tạo database có thể được biểu diễn khác nhau:

- Provider A dùng endpoint REST với trường `instanceClass`, `storageGb` và trả operation URL.
- Provider B dùng Kubernetes Custom Resource với `spec.tier`, `spec.storage.capacity` và controller reconcile.
- Provider C chỉ có API bất đồng bộ, trả request ID và yêu cầu poll đến khi hoàn tất.
- Một hệ thống cũ yêu cầu tạo ticket hoặc chạy một script đã được kiểm soát.

Adapter chuyển các biểu diễn đó sang một contract chung của IDP. Developer chọn offering, plan, region và owner; nền tảng quyết định adapter nào đáp ứng yêu cầu và cách gọi provider tương ứng.

Nếu không có adapter, các lớp portal, template và workflow dễ bị ràng buộc với chi tiết provider. Một thay đổi từ API v1 sang v2 có thể buộc sửa nhiều client; một provider mới yêu cầu thêm nhánh logic vào từng pipeline; việc chuẩn hóa error, audit và retry trở nên khó khăn.

## Vị trí của adapter trong kiến trúc IDP

Adapter thường nằm giữa platform control plane và API của hệ thống đích. Nó có thể được triển khai như một service riêng, một controller, một plugin trong service broker hoặc một thư viện chạy trong integration worker. Vị trí cụ thể phụ thuộc vào yêu cầu scale, isolation và ownership.

~~~mermaid
flowchart LR
    Dev["Developer / CI / CLI"]
    Portal["Portal and Self-service API"]
    Catalog["Service catalog"]
    Policy["Identity and policy"]
    Core["Platform contract / orchestration"]
    AdapterA["Provider A adapter"]
    AdapterB["Kubernetes adapter"]
    AdapterC["Legacy system adapter"]
    ProviderA["Cloud API"]
    ProviderB["Kubernetes API"]
    ProviderC["Legacy API / workflow"]
    Obs["Audit and observability"]

    Dev --> Portal
    Portal --> Core
    Catalog --> Core
    Policy --> Core
    Core --> AdapterA
    Core --> AdapterB
    Core --> AdapterC
    AdapterA --> ProviderA
    AdapterB --> ProviderB
    AdapterC --> ProviderC
    AdapterA --> Obs
    AdapterB --> Obs
    AdapterC --> Obs
~~~

Platform contract mô tả ý định và khả năng mà developer được phép sử dụng. Orchestration quyết định thứ tự các bước, approval và operation lifecycle. Adapter chịu trách nhiệm giao tiếp với provider cụ thể. Provider vẫn là nguồn trạng thái thực tế của tài nguyên; adapter không nên tự tuyên bố thành công nếu provider chưa xác nhận.

### Phân biệt adapter, orchestrator và provider

| Thành phần | Trách nhiệm | Ví dụ |
|---|---|---|
| Platform contract | Mô tả thao tác và semantics ổn định cho consumer | `CreateDatabase`, `ResizeDatabase` |
| Orchestrator | Điều phối workflow nhiều bước, approval, timeout và compensation | Tạo DB, cấp binding, cấu hình backup |
| Adapter | Ánh xạ contract sang API hệ thống cụ thể | Chuyển plan thành provider SKU và gọi REST API |
| Provider | Quản lý tài nguyên thực tế và trạng thái của nó | Managed PostgreSQL, Kubernetes, DNS service |
| Observer | Thu thập trạng thái, audit và telemetry | Operation events, logs, metrics |

Một adapter không nên trở thành orchestrator tổng quát chứa mọi quy tắc nghiệp vụ của IDP. Nó cần tập trung vào semantics của provider và chuyển đổi giao thức. Quy tắc như ai được tạo database production, ai phải duyệt và budget của team nên nằm ở platform policy/orchestration.

## Thiết kế platform contract ổn định

Adapter chỉ hữu ích nếu có một contract rõ ràng để chuyển đổi. Contract nên mô tả ý định ở mức domain, tránh đưa trực tiếp tên field hoặc kiểu dữ liệu riêng của provider vào API công khai.

Một contract cho service instance có thể gồm:

- Identity: resource ID, owner, tenant, environment và correlation ID.
- Offering: loại dịch vụ và plan đã được catalog công bố.
- Desired configuration: capacity, region, network, backup và policy.
- Operation: create, update, resize, bind, rotate hoặc delete.
- Preconditions: resource version, quota, approval và trạng thái cần có.
- Result: resource reference, operation ID và trạng thái chuẩn hóa.
- Capabilities: những thao tác, option và giới hạn adapter/provider hỗ trợ.
- Conditions: lý do resource chưa Ready, Degraded hoặc Failed.

Ví dụ yêu cầu tạo database theo contract nền tảng:

~~~yaml
apiVersion: platform.example/v1
kind: ServiceInstance
metadata:
  name: orders-db
  owner: team-commerce
  environment: development
spec:
  offering: postgresql
  plan: development-small
  region: region-a
  capacity:
    storageGiB: 50
  network:
    exposure: private
  backup:
    enabled: true
    retentionDays: 7
~~~

Manifest này diễn đạt ý định của consumer. Adapter có thể ánh xạ `development-small` thành một SKU của cloud provider hoặc một cấu hình custom resource. Contract không nên yêu cầu developer khai báo trực tiếp tên máy, resource group hay field riêng của provider trừ khi đó là capability được chủ động công bố.

### Desired state và observed state

Contract cần phân biệt trạng thái mong muốn với trạng thái quan sát được:

- Desired state là điều developer yêu cầu.
- Observed state là điều provider và adapter xác nhận đang tồn tại.
- Conditions giải thích khác biệt giữa hai trạng thái.

Ví dụ, developer yêu cầu storage 100 GiB nhưng provider đang thực hiện resize. Desired capacity đã là 100 GiB, observed capacity vẫn là 50 GiB. Portal nên hiển thị Updating hoặc Progressing cho đến khi adapter xác minh provider đã áp dụng.

Không nên cập nhật observed state chỉ dựa vào việc request API đã được gửi thành công. HTTP 202 chỉ có nghĩa provider đã tiếp nhận yêu cầu; operation có thể còn chạy, thất bại hoặc cần can thiệp.

## Anti-corruption layer và canonical model

Adapter thường đóng vai trò **anti-corruption layer**: nó ngăn mô hình và thuật ngữ của hệ thống bên dưới làm biến dạng mô hình domain của IDP. Canonical model là tập kiểu dữ liệu, trạng thái và operation chung mà các adapter tuân theo.

Ví dụ, provider A dùng `RUNNING`, provider B dùng `Ready`, Kubernetes dùng điều kiện `Available=True`, còn hệ thống cũ trả `ACTIVE`. Adapter ánh xạ những giá trị này thành trạng thái chuẩn như `Ready`, đồng thời giữ provider-specific reason trong metadata hoặc condition details.

Canonical model nên đủ nhỏ để ổn định, nhưng đủ biểu đạt để không làm mất những khác biệt có ý nghĩa. Không nên ép mọi provider vào cùng một kiểu resource nếu semantics khác nhau. Ví dụ, database managed, database operator trong Kubernetes và database dùng chung do một nhóm khác vận hành có thể cần capability hoặc lifecycle khác nhau.

### Khi nào nên chuẩn hóa và khi nào giữ khác biệt?

Nên chuẩn hóa:

- Resource identity và owner.
- Operation ID và trạng thái operation.
- Các lỗi chung như InvalidArgument, Forbidden, NotFound, Conflict, RateLimited và Unavailable.
- Các đơn vị capacity được công bố trong contract.
- Timestamp, correlation ID và audit metadata.
- Semantics cơ bản của create, read, update và delete.

Nên giữ provider-specific capability khi nó có ý nghĩa thực tế:

- Point-in-time recovery chỉ có ở một số provider.
- Read replica hoặc cross-region replica có giới hạn khác nhau.
- Một provider hỗ trợ online resize, provider khác yêu cầu failover.
- Một hệ thống có thể export snapshot, hệ thống khác chỉ hỗ trợ backup nội bộ.
- Một runtime hỗ trợ scale-to-zero, runtime khác cần ít nhất một replica.

Nếu contract che giấu khác biệt này, developer có thể tin rằng thao tác được hỗ trợ ở mọi provider trong khi thực tế không phải vậy.

## Capability discovery và negotiation

Trước khi thực hiện operation, platform cần biết adapter và provider hỗ trợ những gì. Không nên giả định mọi adapter đều hỗ trợ mọi operation.

Capability có thể gồm:

| Capability | Câu hỏi cần trả lời |
|---|---|
| Create | Có thể tạo loại resource và plan này không? |
| Resize | Có thể tăng/giảm online hay cần downtime? |
| Backup/restore | Có hỗ trợ backup, retention và restore scope nào? |
| Binding | Có cấp credential hoặc identity riêng cho consumer không? |
| Network | Có private endpoint, peering hoặc egress policy nào? |
| Replication | Có read replica, failover hoặc cross-region không? |
| Delete/retain | Có thể giữ snapshot hoặc dữ liệu sau khi xóa không? |
| Async operation | Có operation ID, polling hoặc webhook không? |
| Limits | Quota, max size, rate limit và concurrency là bao nhiêu? |

Capability có thể được khai báo trong adapter metadata hoặc được lấy từ provider API khi cần. Platform catalog có thể dùng thông tin đó để chỉ hiển thị plan hợp lệ và giải thích giới hạn.

Ví dụ adapter capabilities:

~~~yaml
adapter:
  id: cloud-a-postgresql
  contractVersion: v1
  providerApiVersion: 2026-04
  capabilities:
    create: true
    resize:
      online: false
      requiresFailover: true
    backup:
      automated: true
      pointInTimeRecovery: true
      maxRetentionDays: 35
    readReplicas:
      supported: true
      maxCount: 5
    privateEndpoint: true
  limits:
    maxStorageGiB: 4096
    maxConcurrentOperations: 10
~~~

Đây là metadata minh họa. Nền tảng cần kiểm chứng capability với phiên bản adapter và provider thực tế. Capability thay đổi theo region, plan hoặc account; không nên cache vô thời hạn một kết quả discovery nếu provider có thể thay đổi giới hạn.

## Ánh xạ dữ liệu giữa hai mô hình

Mapping là công việc cốt lõi của adapter. Nó chuyển field, enum, đơn vị đo, identifier và cấu trúc lồng nhau giữa platform contract và provider API.

### Mapping field và enum

Ví dụ platform contract có `plan: development-small`, nhưng provider cần `sku: db.t3.small`. Adapter lưu mapping có version và kiểm tra plan đó được phép trong region.

| Platform contract | Provider API | Quy tắc |
|---|---|---|
| `offering: postgresql` | `engine: postgres` | Mapping theo loại service |
| `plan: development-small` | `sku: db.t3.small` | Mapping theo catalog version và region |
| `storageGiB: 50` | `allocatedStorage: 50` | Chuyển đơn vị nếu cần |
| `exposure: private` | `publiclyAccessible: false` | Chuyển ngữ nghĩa bảo mật |
| `backup.enabled: true` | `backupRetentionPeriod: 7` | Mapping kết hợp nhiều field |

Không nên mapping theo tên hiển thị dễ thay đổi. Dùng identifier ổn định và catalog version để tránh một plan mới vô tình trỏ đến SKU khác.

### Mapping đơn vị

Các provider có thể biểu diễn capacity bằng MiB, GiB, GB thập phân, IOPS hoặc throughput. Adapter cần xác định đơn vị chuẩn và phép chuyển đổi rõ ràng.

Ví dụ:

- 1 GiB = 1024 MiB theo quy ước nhị phân.
- 1 GB = 1000 MB theo quy ước thập phân.
- Storage có thể được làm tròn lên mức block hoặc tier tối thiểu.
- Provider có thể áp dụng giới hạn theo bậc, ví dụ 20, 50, 100 và 200 GiB.

Nếu provider làm tròn giá trị, adapter cần trả lại effective capacity trong observed state. Không nên trả requested capacity như thể provider đã cấp đúng tuyệt đối.

### Mapping identifier và ownership

Provider ID thường không giống platform resource ID. IDP nên có resource registry hoặc mapping metadata để liên kết:

- Platform resource ID.
- Provider resource ID.
- Provider account/project/region.
- Adapter ID và version.
- Owner, tenant và environment.
- External URL hoặc operation reference.
- Resource generation/version.

Không nên dùng provider ID làm định danh công khai duy nhất vì chuyển provider hoặc thay resource có thể làm hỏng mọi consumer. Platform resource ID nên ổn định qua lifecycle; provider reference có thể thay đổi khi migration.

## Adapter interface và operation contract

Một adapter interface nên thể hiện các thao tác mà orchestration cần, cùng context cần thiết để authorization và trace.

Ví dụ interface khái niệm:

~~~text
interface ServiceAdapter {
    capabilities(context) -> CapabilitySet
    validate(request, context) -> ValidationResult
    create(request, context) -> OperationReference
    get(resourceId, context) -> ObservedResource
    update(resourceId, request, context) -> OperationReference
    resize(resourceId, request, context) -> OperationReference
    bind(resourceId, consumer, context) -> BindingReference
    unbind(resourceId, bindingId, context) -> OperationReference
    delete(resourceId, context) -> OperationReference
}
~~~

`context` nên mang các thông tin có thể tin cậy như actor, executor identity, tenant, operation ID, deadline, trace context, delegation grant và policy decision reference. Không nên cho adapter nhận một object request tự do rồi dùng credential provider để thực thi mọi lệnh tùy ý.

Interface cần xác định:

- Input schema và validation.
- Operation idempotency semantics.
- Sync hay async behavior.
- Timeout và cancellation.
- Error taxonomy.
- Pagination và consistency.
- Capability requirements.
- Observed state và condition mapping.
- Version compatibility.

### Không để interface rò rỉ provider-specific API

Nếu interface có các method như `createRdsInstance`, `createKubernetesPostgresCrd` hoặc `runLegacyProvisionScript`, contract đã bị phụ thuộc vào provider. Tên method nên diễn đạt domain operation như `create`, `resize` hoặc `bind`; implementation cụ thể nằm trong adapter.

Tuy nhiên, không cần tạo một interface khổng lồ với mọi method cho mọi loại service. Có thể chia capability interface theo domain: ComputeAdapter, DatabaseAdapter, SecretAdapter, NetworkAdapter, CertificateAdapter. Orchestrator chỉ gọi những capability mà catalog xác nhận.

## Xử lý operation đồng bộ và bất đồng bộ

Một provider có thể trả kết quả ngay, trong khi provider khác tạo operation dài hạn. Adapter cần chuẩn hóa cả hai thành operation contract chung.

Với thao tác nhanh, adapter có thể trả resource đã được xác minh. Với thao tác dài, adapter trả operation reference, sau đó theo dõi provider operation qua polling, webhook hoặc event stream.

~~~mermaid
sequenceDiagram
    participant Core as IDP Orchestrator
    participant Adapter as Provider Adapter
    participant API as Provider API
    participant Worker as Operation Reconciler

    Core->>Adapter: Create(resource request)
    Adapter->>API: POST /resources
    API-->>Adapter: 202 + provider operation ID
    Adapter-->>Core: Platform operation ID
    Core-->>Core: Return accepted status to portal
    Worker->>Adapter: Reconcile operation
    Adapter->>API: Get provider operation
    API-->>Adapter: In progress / succeeded / failed
    Adapter-->>Worker: Normalized state and conditions
    Worker->>Core: Update observed status
~~~

Adapter không nên giữ HTTP request của developer mở trong suốt quá trình provider thực hiện. Platform API có thể trả 202 Accepted cùng operation ID, còn portal theo dõi status endpoint hoặc nhận event.

### Polling và webhook

Nếu provider chỉ hỗ trợ polling, adapter cần:

- Poll với interval tăng dần và jitter.
- Tuân thủ rate limit và Retry-After.
- Dừng khi operation đạt trạng thái cuối hoặc deadline hết.
- Lưu provider operation ID để tiếp tục sau restart.
- Không tạo operation mới chỉ vì lần poll trước timeout.

Nếu provider hỗ trợ webhook, cần xác minh chữ ký, nguồn gửi, event ID và timestamp. Webhook có thể bị gửi trùng hoặc sai thứ tự; adapter cần idempotency và vẫn có khả năng đọc trạng thái provider để xác minh.

### Timeout, cancellation và deadline

Platform deadline cần được truyền đến adapter. Adapter phải phân biệt timeout khi gọi API với timeout tổng của operation. Một lần gọi API hết timeout không chứng minh provider chưa nhận request; kết quả có thể là unknown outcome.

Cancellation cũng cần semantics rõ. Hủy polling không có nghĩa provider operation đã bị hủy. Adapter chỉ báo Cancelled khi provider xác nhận hoặc platform đã thực hiện hành động dừng có thể kiểm chứng. Nếu provider không hỗ trợ cancel, trạng thái cần thể hiện cancellation request không được hỗ trợ hoặc operation vẫn tiếp tục.

## Idempotency và xử lý retry

Provisioning API thường tạo side effect. Nếu client timeout sau khi provider đã tạo resource, retry có thể tạo thêm một instance nếu adapter không có idempotency.

Các nguyên tắc:

- Dùng platform operation ID ổn định cho một ý định.
- Truyền idempotency key đến provider nếu API hỗ trợ.
- Lưu mapping key với provider operation/resource ID.
- Trước khi retry thao tác có unknown outcome, truy vấn provider hoặc tìm resource theo external reference.
- Phân biệt lỗi retryable và permanent.
- Dùng exponential backoff có jitter và tôn trọng rate limit.
- Không retry vô hạn; có max attempts, deadline và retry budget.
- Chống hai worker đồng thời thực hiện cùng một operation bằng lease hoặc optimistic locking.

Idempotency key cần gắn với requester, resource scope và request fingerprint. Nếu cùng key nhưng payload khác, adapter phải trả conflict thay vì tái sử dụng operation cũ.

### Retry ở đúng tầng

Nếu SDK, adapter, orchestrator và provider client đều retry độc lập, một request có thể bị nhân lên nhiều lần. Nên xác định tầng chịu trách nhiệm retry cho từng loại lỗi. Adapter có thể retry lỗi kết nối tạm thời khi biết request an toàn; orchestrator quản lý retry workflow; provider operation reconciler chỉ poll trạng thái.

Không retry lỗi authorization, invalid request hoặc quota exceeded như lỗi mạng. Khi provider trả 429, adapter cần tôn trọng Retry-After và điều tiết concurrency.

## Chuẩn hóa lỗi và giữ thông tin chẩn đoán

Mỗi provider có error code và message khác nhau. Adapter nên chuyển thành taxonomy chung để portal và workflow có thể xử lý nhất quán.

| Platform error | Ý nghĩa | Hành động gợi ý |
|---|---|---|
| InvalidArgument | Request không hợp lệ | Sửa field hoặc giá trị |
| Forbidden | Không đủ quyền | Kiểm tra identity, policy và scope |
| NotFound | Resource hoặc reference không tồn tại | Kiểm tra ID và lifecycle |
| Conflict | Trạng thái hoặc version không phù hợp | Đọc lại resource và reconcile |
| QuotaExceeded | Vượt giới hạn sử dụng | Giảm yêu cầu hoặc xin quota |
| RateLimited | Provider giới hạn tốc độ | Chờ theo Retry-After |
| Unavailable | Provider tạm thời không sẵn sàng | Retry có giới hạn |
| Timeout/UnknownOutcome | Chưa biết side effect đã xảy ra chưa | Tra cứu operation/resource trước retry |
| FailedPrecondition | Điều kiện trước thao tác không đạt | Khắc phục điều kiện hoặc chờ |
| Internal | Lỗi adapter hoặc integration | Dùng correlation ID để điều tra |

Không nên xóa mất provider error code. Response có thể chứa platform error code, provider code, safe diagnostic message và correlation ID. Không trả raw response có secret, token, account identifier nhạy cảm hoặc nội dung nội bộ cho developer.

Adapter cần giữ đủ thông tin để operator tra cứu provider log, nhưng phải redaction credential và dữ liệu nhạy cảm.

## Bảo mật và ủy quyền khi gọi provider

Adapter thường là thành phần có quyền truy cập hệ thống bên dưới. Nó cần dùng workload identity hoặc credential riêng, có scope hẹp theo provider account, project, namespace hoặc API action.

Một request context có thể mang:

- Requester identity và team.
- Resource owner và tenant.
- Executor workload identity.
- Policy decision ID.
- Delegation grant hoặc scoped credential reference.
- Operation ID và target resource.
- Deadline và trace context.

Adapter cần xác minh grant, audience, action, resource scope và expiry trước khi gọi provider. Không tin owner, tenant hoặc provider resource ID do client tự gửi nếu chưa resolve từ nguồn dữ liệu tin cậy.

### Platform-mediated adapter

Trong mô hình này, adapter dùng identity của platform để gọi provider. Platform policy đã xác minh requester và cấp operation capability. Adapter chỉ thực hiện action allowlist trong resource scope và parameters đã được duyệt.

Ví dụ, controller có quyền tạo database trong project nhưng grant chỉ cho phép tạo PostgreSQL plan development-small trong project của Team Commerce. Adapter không được dùng credential đó để tạo resource ở project khác.

### User-delegated adapter

Nếu provider hỗ trợ OAuth hoặc delegated access, adapter có thể dùng token đã downscope cho user/tenant/resource cụ thể. Token phải có audience đúng API đích, scope tối thiểu, TTL ngắn và không được ghi vào log hoặc queue.

Không chuyển nguyên token dành cho IDP API sang provider API. Nếu cần token exchange, authorization server phải phát hành token mới và resource server phải xác minh claims.

### Credential handling

- Lấy credential từ secret manager hoặc workload identity.
- Không hardcode token, password hoặc private key trong adapter config.
- Tách credential theo environment và provider account.
- Rotation credential không yêu cầu sửa source code.
- Không ghi Authorization header hoặc raw provider request có secret vào log.
- Dùng TLS và xác minh certificate của provider.
- Giới hạn egress để adapter chỉ gọi endpoint cần thiết.
- Audit việc sử dụng credential và policy decision.

## Mapping consistency và cập nhật tài nguyên

Adapter cần biết khi nào provider state thay đổi ngoài luồng IDP. Operator có thể chỉnh trực tiếp trên cloud console; một controller khác có thể thay đổi resource; provider có thể tự động nâng cấp hoặc failover.

Nếu adapter chỉ ghi state khi nó tạo resource, platform catalog sẽ nhanh chóng lệch khỏi thực tế. Cần cơ chế reconciliation định kỳ hoặc event-driven để so sánh desired state với observed state.

### Reconciliation loop

Một reconciliation loop thường:

1. Đọc desired state và generation của resource trong IDP.
2. Lấy provider resource ID và adapter version.
3. Đọc observed state từ provider.
4. Chuẩn hóa trạng thái, capacity và conditions.
5. So sánh desired với observed.
6. Xác định drift có thể tự sửa hay cần owner review.
7. Thực hiện action được policy cho phép.
8. Cập nhật observed state và condition.
9. Ghi event và metric.

Không phải mọi drift đều nên tự động sửa. Một thay đổi ngoài luồng có thể là emergency fix được phê duyệt; controller tự ghi đè lại có thể gây sự cố. Policy cần phân loại drift: tự reconcile, cảnh báo, yêu cầu approval hoặc chuyển sang trạng thái NeedsIntervention.

### Eventual consistency

Provider có thể cập nhật resource metadata chậm hơn operation response. Adapter nên có trạng thái Progressing và thời gian chờ phù hợp. Không báo Failed ngay chỉ vì GET resource chưa thấy kết quả trong vài giây, nhưng cũng không để operation chờ vô hạn.

Cần xác định consistency model, maximum convergence time, retry schedule và điều kiện cuối. Với dữ liệu có thể stale, response nên nêu thời điểm observed state được đọc.

## Versioning và tương thích adapter

Adapter phụ thuộc cả platform contract lẫn provider API. Hai phía có thể thay đổi độc lập, vì vậy cần quản lý version rõ.

Nên phân biệt:

- Platform contract version.
- Adapter implementation version.
- Provider API version.
- Mapping/catalog version.
- Resource schema version.

Một adapter có thể hỗ trợ nhiều contract version trong giai đoạn migration. Nếu platform contract có breaking change, cần adapter version mới hoặc compatibility layer. Nếu provider deprecate API, adapter có thể nâng cấp implementation mà developer vẫn dùng contract cũ nếu semantics tương đương.

Không nên tự động thay provider API version mà chưa kiểm tra behavior. Field bị đổi default, enum mới hoặc error semantics khác có thể ảnh hưởng operation dù request vẫn hợp lệ.

### Backward compatibility

Các thay đổi additive như thêm optional field thường dễ tương thích hơn thay đổi kiểu dữ liệu hoặc ý nghĩa field. Contract cần quy định:

- Field bắt buộc và optional.
- Default và semantics của default.
- Unknown field được bỏ qua hay từ chối.
- Enum mở rộng có ảnh hưởng client cũ không.
- Deprecation window và migration guide.
- Version của resource đã lưu có thể được adapter mới đọc không.

Adapter cần có test fixtures cho các version provider API đang hỗ trợ. Khi provider trả field mới hoặc trạng thái chưa biết, adapter nên giữ thông tin an toàn và đưa condition Unknown thay vì âm thầm diễn giải sai thành Ready.

## Kiểm thử adapter

Adapter là ranh giới giữa hệ thống nội bộ và provider bên ngoài; cần kiểm thử mapping, error handling, auth và lifecycle. Unit test một vài hàm chuyển field là chưa đủ.

### Các lớp kiểm thử

| Loại test | Mục tiêu | Ví dụ |
|---|---|---|
| Unit test | Kiểm tra mapping và validation | Plan ID, unit conversion, enum mapping |
| Contract test | Xác minh adapter tuân theo platform contract | Request/response schema, state semantics |
| Provider API test | Kiểm tra giao tiếp với API thực hoặc sandbox | Auth, pagination, async operation |
| Compatibility test | Kiểm tra nhiều provider API version | Deprecated field, new error code |
| Failure test | Kiểm tra timeout, 429, 5xx và unknown outcome | Provider nhận request nhưng client mất response |
| Security test | Kiểm tra scope, tenant và credential handling | Cross-tenant access bị từ chối |
| Reconciliation test | Kiểm tra drift và convergence | Resource bị thay đổi ngoài IDP |
| End-to-end test | Kiểm tra từ portal đến provider và catalog | Provision, bind, resize, delete |

### Provider sandbox và test doubles

Test double giúp kiểm tra logic deterministic, nhưng có thể không phản ánh đúng API provider. Nên kết hợp fake server với sandbox hoặc test account thật. Test sandbox cần dữ liệu giả, quota giới hạn và cleanup tự động.

Không dùng production credential trong test. Test phải xác minh log không chứa token, secret hoặc private key. Với adapter có quyền cao, cần negative test cho resource ID sai, tenant sai, action không được phép và grant hết hạn.

### Contract test độc lập

Platform contract nên có bộ test dùng chung cho mọi adapter. Ví dụ:

- Create request hợp lệ trả resource ID và operation status.
- Invalid plan trả InvalidArgument.
- Request thiếu quyền trả Forbidden.
- Retry cùng idempotency key không tạo resource thứ hai.
- Resize unsupported trả CapabilityNotSupported.
- Delete resource đã xóa xử lý idempotently theo contract.
- Operation bất đồng bộ cuối cùng có trạng thái cuối.
- Observed state phản ánh provider state.
- Secret hoặc provider credential không xuất hiện trong response.

Adapter mới phải pass contract suite trước khi được thêm vào catalog hoặc nhận production traffic.

## Observability và vận hành adapter

Adapter cần được vận hành như một production integration service. Một lỗi adapter có thể làm nhiều self-service workflow bị kẹt dù provider vẫn hoạt động.

Các metric hữu ích:

| Metric | Ý nghĩa |
|---|---|
| Adapter request rate | Số operation theo adapter và operation type |
| Provider latency | Độ trễ API theo endpoint/operation |
| Provider error rate | Tỷ lệ lỗi theo status và provider code |
| Operation convergence time | Thời gian từ request đến observed state |
| Retry count | Số lần retry và phân bố lỗi |
| Rate-limit events | Tần suất nhận 429 hoặc throttle |
| Unknown outcome count | Số thao tác cần tra cứu side effect |
| Drift count | Số resource khác desired state |
| Contract failure | Số response/mapping không hợp lệ |
| Credential refresh failure | Lỗi lấy hoặc refresh identity |
| Queue lag | Độ trễ xử lý operation bất đồng bộ |

Log và trace nên có platform resource ID, provider resource ID đã được bảo vệ, adapter ID/version, operation ID, correlation ID, tenant và operation type. Không ghi access token, secret hoặc raw request nhạy cảm.

Alert cần phân biệt provider outage với adapter bug. Nếu mọi request tới provider đều 503, có thể là provider unavailable; nếu chỉ một contract version hoặc một loại mapping lỗi, có thể là regression của adapter.

Runbook nên nêu cách tạm dừng adapter, xử lý operation đang chạy, tra cứu unknown outcome, rotate credential và chuyển workload sang provider khác khi có kế hoạch.

## Rollout adapter và thay provider

Adapter là thành phần quan trọng nên cần rollout có kiểm soát. Trước khi đổi phiên bản hoặc provider, cần xác định resource nào đang dùng adapter, operation nào đang chạy và mapping nào có thể thay đổi.

Một chiến lược rollout:

1. Build adapter mới và chạy unit/contract/security tests.
2. Chạy integration tests trên sandbox.
3. So sánh output mapping giữa phiên bản cũ và mới.
4. Deploy canary cho một nhóm resource hoặc environment development.
5. Theo dõi error rate, latency, operation convergence và drift.
6. Mở rộng theo tenant hoặc service tier.
7. Giữ khả năng rollback adapter version nếu contract chưa thay đổi.
8. Với provider migration, thực hiện data/resource migration riêng và cập nhật provider mapping sau khi xác minh.

Không thể coi thay adapter implementation là tương đương thay provider. Một adapter version mới có thể chỉ thay API client; thay provider có thể cần di chuyển dữ liệu, DNS, credential, backup, endpoint và consumer binding. Platform resource ID nên ổn định để giảm thay đổi phía developer, nhưng migration phải thể hiện rõ trạng thái và giới hạn.

## Ví dụ: adapter tạo managed PostgreSQL

Giả sử IDP công bố offering PostgreSQL với hai plan: `development-small` và `production-medium`. Developer khai báo service instance theo platform contract. Adapter của Provider A cần chuyển đổi sang API cụ thể.

### Mapping request

Platform request:

~~~yaml
offering: postgresql
plan: development-small
region: region-a
capacity:
  storageGiB: 50
network:
  exposure: private
backup:
  enabled: true
  retentionDays: 7
~~~

Provider request (minh họa):

~~~json
{
  "engine": "postgres",
  "engineVersion": "16",
  "instanceClass": "db.t3.small",
  "allocatedStorage": 50,
  "region": "region-a",
  "publiclyAccessible": false,
  "backupRetentionPeriod": 7,
  "tags": {
    "platformResourceId": "dbi-204",
    "owner": "team-commerce",
    "environment": "development"
  }
}
~~~

Adapter lấy mapping plan từ catalog version phù hợp, resolve provider account và network reference từ metadata tin cậy, kiểm tra capability, rồi tạo request. Developer không gửi trực tiếp `instanceClass` hoặc provider account.

### Luồng operation

1. Orchestrator nhận yêu cầu và policy decision.
2. Adapter validate plan, region, capacity và capability.
3. Adapter tạo provider request với idempotency key nếu provider hỗ trợ.
4. Provider trả operation ID.
5. Adapter lưu provider operation ID cùng platform operation ID.
6. Reconciler poll trạng thái và chuẩn hóa provider state.
7. Khi database Ready, adapter đọc endpoint và effective capacity.
8. Platform tạo binding riêng cho workload và cập nhật service catalog.
9. Nếu provider operation thất bại, adapter trả normalized error và safe diagnostic.

~~~mermaid
sequenceDiagram
    participant D as Developer
    participant IDP as IDP API
    participant O as Orchestrator
    participant A as PostgreSQL Adapter
    participant P as Provider API
    participant C as Service Catalog

    D->>IDP: Create PostgreSQL service
    IDP->>O: Validated platform request
    O->>A: Create with operation context
    A->>A: Map plan, region and network
    A->>P: Provider create request
    P-->>A: Provider operation ID
    A-->>O: Platform operation reference
    O-->>D: Accepted + operation ID
    A->>P: Poll operation status
    P-->>A: Ready + endpoint + capacity
    A->>O: Normalized observed resource
    O->>C: Update resource and binding metadata
    C-->>D: Service Ready
~~~

Nếu provider làm tròn storage lên 64 GiB, observed state cần phản ánh effective capacity 64 GiB và có thể giữ requested capacity 50 GiB trong spec. Nếu region không hỗ trợ plan, adapter trả CapabilityNotSupported hoặc InvalidArgument theo contract, kèm reason để developer chọn plan/region khác.

## Những sai lầm thường gặp

- **Để portal gọi thẳng provider API:** client phụ thuộc API cụ thể và dễ lộ credential.
- **Đưa provider field vào platform contract:** abstraction bị ràng buộc với một vendor.
- **Chuẩn hóa quá mức:** làm mất capability và giới hạn quan trọng của provider.
- **Gộp adapter với orchestrator:** mapping provider và business workflow trở nên khó thay đổi độc lập.
- **Bỏ qua desired/observed state:** báo thành công khi provider mới chỉ tiếp nhận request.
- **Không lưu provider resource ID:** khó reconcile, update hoặc cleanup.
- **Retry create thiếu idempotency:** tạo resource trùng sau timeout.
- **Nuốt provider error code:** operator mất thông tin chẩn đoán.
- **Tin resource owner từ client:** có thể tạo cross-tenant operation.
- **Dùng credential toàn quyền:** một lỗi mapping có thể tác động toàn account.
- **Không theo dõi drift:** thay đổi ngoài IDP làm catalog lệch thực tế.
- **Giả định mọi provider có cùng capability:** workflow thất bại muộn khi gặp option không hỗ trợ.
- **Chỉ test với mock:** không phát hiện khác biệt thực tế của provider API.
- **Không version hóa mapping:** một plan có thể âm thầm đổi SKU và chi phí.
- **Xem thay adapter là thay provider đơn giản:** bỏ qua migration dữ liệu và consumer.

## Checklist thiết kế adapter

| Nhóm | Câu hỏi cần xác nhận |
|---|---|
| Contract | Platform API có mô tả domain operation và desired/observed state rõ không? |
| Boundary | Adapter, orchestrator và provider có trách nhiệm tách bạch không? |
| Canonical model | Có chuẩn hóa identity, operation, error và condition mà không làm mất semantics không? |
| Capability | Adapter có công bố operation, limit và region/plan support không? |
| Mapping | Field, enum, unit, ID và owner được ánh xạ có version không? |
| Identity | Platform resource ID có ổn định và provider ID được lưu riêng không? |
| Async | Operation ID, polling/webhook, deadline và cancellation có rõ không? |
| Idempotency | Retry create/update có tránh side effect trùng không? |
| Error | Provider error được chuẩn hóa nhưng vẫn giữ safe diagnostic code không? |
| Security | Adapter dùng identity riêng, scope hẹp và delegation hợp lệ không? |
| Reconciliation | Có phát hiện drift và phân loại auto-correct/manual review không? |
| Versioning | Contract, adapter, provider API và mapping version có được quản lý không? |
| Testing | Có contract, sandbox, failure, security và end-to-end tests không? |
| Observability | Có operation ID, provider latency, error, retry, drift và convergence metrics không? |
| Rollout | Có canary, rollback adapter và kế hoạch provider migration không? |

## Kết luận

Adapter tạo ranh giới giữa contract ổn định của IDP và API thay đổi theo từng hệ thống bên dưới. Adapter tốt ánh xạ domain model, công bố capability, chuẩn hóa operation và lỗi, giữ desired/observed state, xử lý idempotency và bất đồng bộ, đồng thời thực thi identity và policy trong phạm vi được ủy quyền.

Đội platform engineering nên quản lý adapter như một integration product có version, contract tests, observability, runbook và owner. Khi portal và workflow chỉ phụ thuộc vào platform contract, IDP có thể thêm hoặc thay provider mà giảm tác động tới developer; khi provider có giới hạn đặc thù, adapter phải công bố rõ để contract vẫn trung thực và operation có thể vận hành an toàn.

