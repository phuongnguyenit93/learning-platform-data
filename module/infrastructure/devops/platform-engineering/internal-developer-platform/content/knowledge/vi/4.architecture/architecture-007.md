# Thiết kế ranh giới tích hợp với dịch vụ nội bộ và nhà cung cấp bên ngoài

## 1. Vì sao ranh giới tích hợp quyết định chất lượng Internal Developer Platform?

Một **Internal Developer Platform (IDP)** không tồn tại độc lập. Lập trình viên tương tác với portal hoặc CLI để tạo dịch vụ, cấp tài nguyên và triển khai theo những **lộ trình chuẩn (golden paths)**, nhưng hoạt động thật diễn ra ở nhiều hệ thống: directory danh tính, Git, CI/CD, secret manager, dịch vụ quản lý chi phí nội bộ, Kubernetes, cloud provider, cơ sở dữ liệu được quản lý, hệ thống DNS và hệ thống quan sát.

Nếu IDP gọi trực tiếp tất cả API này từ một handler hoặc cho phép từng template tự giữ credentials và diễn giải lỗi provider, nền tảng rất dễ gặp các vấn đề:

- Một nhà cung cấp đổi định dạng API khiến nhiều golden paths đồng loạt hỏng.
- Cùng thao tác “tạo database” có ý nghĩa khác nhau ở hai provider.
- Developer thấy “thành công” khi hệ thống ngoài mới **nhận yêu cầu**, chưa cấp tài nguyên.
- Một request bị gửi lại sau timeout có thể tạo hai tài nguyên và phát sinh chi phí.
- Một service account quá rộng có thể thay đổi resource của team hoặc môi trường khác.
- Sự cố của một dịch vụ nội bộ làm nghẽn toàn bộ self-service API.
- Dữ liệu danh tính, bí mật hoặc resource IDs bị gửi ra ngoài phạm vi cần thiết.
- Khi workflow lỗi, đội platform không biết lỗi ở IDP, API nội bộ hay hệ thống nhà cung cấp.

Thiết kế đúng đòi hỏi một **ranh giới tích hợp (integration boundary)** với trách nhiệm, dữ liệu, danh tính và hợp đồng lỗi rõ ràng.

**Mục tiêu học tập:** sau bài này, người học có thể vẽ bản đồ các dependency, thiết kế port/adapter, chuẩn hóa contract, phân ranh giới tin cậy, lựa chọn synchronous API/event/webhook, xử lý retry/idempotency và kiểm chứng độ tin cậy của tích hợp trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**.

> **Cần phân biệt hai chữ viết tắt:** IDP ở đây là *Internal Developer Platform*. Khi đề cập hệ thống xác thực người dùng, bài dùng **identity provider** hoặc **IdP danh tính** để tránh nhầm vai trò.

## 2. Ranh giới tích hợp là gì và không phải là gì?

**Integration boundary** là hợp đồng và tập kiểm soát nằm giữa một năng lực của nền tảng với hệ thống do thành phần khác sở hữu. Ranh giới xác định:

1. **Mục đích nghiệp vụ:** IDP cần khả năng gì: xác minh team, tạo repository, cấp database hay lấy trạng thái deployment?
2. **Chủ thể có thẩm quyền:** bên nào sở hữu dữ liệu, quyền ra quyết định và trạng thái cuối?
3. **Hợp đồng gọi:** endpoint, sự kiện, version, schema, authentication, latency và retry semantics.
4. **Chuyển đổi dữ liệu:** ý định logic của IDP ánh xạ thành API/schema đặc thù thế nào và phản hồi được chuẩn hóa ra sao?
5. **Kiểm soát tin cậy:** dữ liệu nào được truyền, credential nào sử dụng, scope nào được phép?
6. **Vận hành:** có cách quan sát, khôi phục, xử lý drift, thay phiên bản và tắt tích hợp khi lỗi không?

Tách ranh giới **không đồng nghĩa** tạo một microservice hoặc proxy riêng cho mọi API. Trong sản phẩm nhỏ, một module adapter với interface rõ, test và quyền riêng có thể đã đủ. Khi cần cô lập tải, bí mật, nhà cung cấp hoặc quyền quản trị, adapter mới có lý do trở thành service/worker riêng.

Một ranh giới cũng **không mặc nhiên chuyển trách nhiệm lỗi** sang bên ngoài: IDP vẫn chịu trách nhiệm giải thích với developer liệu hành động tự phục vụ đã hoàn tất hay chưa, dù công việc được thực thi bởi nhà cung cấp.

## 3. Lập bản đồ hệ sinh thái tích hợp và nguồn sự thật

Trước khi chọn giao thức hay SDK, liệt kê các hệ thống IDP cần hợp tác và ai sở hữu từng loại dữ liệu.

| Hệ thống tích hợp | Năng lực IDP sử dụng | Nguồn sự thật | Rủi ro đặc trưng |
| --- | --- | --- | --- |
| Directory/SSO nội bộ | Xác minh danh tính, nhóm, trạng thái tài khoản | Identity provider/directory | Membership trễ, quyền bị thu hồi |
| Service catalog/CMDB nội bộ | Tìm service, owner, dependency và liên kết | Catalog hoặc metadata source đã được chỉ định | Entity stale, ID không ổn định |
| Git server | Tạo repository, mở PR, đọc commit | Git repository và provider API | Tên trùng, webhook lặp, quyền repo |
| CI/CD nội bộ | Kích hoạt pipeline, đọc run/test/release result | Pipeline engine, artifact registry | Queue backlog, artifact sai revision |
| Secret manager nội bộ | Tạo secret reference và cấp quyền runtime | Secret manager và IAM tương ứng | Lộ bí mật, rotation, token hết hạn |
| Quota/cost service nội bộ | Duyệt chi phí, kiểm tra hoặc giữ quota | Quota ledger có kiểm soát | Race condition, hai request vượt quota |
| Kubernetes/GitOps | Tạo/cập nhật workload hoặc đọc observed state | Kubernetes API, Git desired state, controller | Drift, quyền quản trị, sync chậm |
| Cloud provider bên ngoài | Cấp database, network, compute, DNS | Cloud resource management API | Rate limit, eventual consistency, sai account/region |
| SaaS bên ngoài | Ticket/approval, monitoring, alert hoặc DNS | API và dữ liệu của SaaS liên quan | SLA, thay API, dữ liệu rời tổ chức |
| Notification service | Gửi trạng thái operation hoặc yêu cầu approval | Event/delivery status của hệ gửi | Gửi lặp, hệ ngoài chậm, mất callback |

**“Nội bộ” không tự động đồng nghĩa “đáng tin hoàn toàn”.** Một API chạy trong cùng mạng vẫn có thể trả dữ liệu chưa xác minh, có quyền quá rộng hoặc triển khai độc lập. **“Bên ngoài” không đồng nghĩa “không dùng được”**, nhưng thường có trust domain, điều kiện pháp lý, giá thành, quota, khả năng hỗ trợ và chu kỳ thay đổi khác.

### 3.1. Bốn loại ownership phải được ghi riêng

- **Product owner:** nhóm chịu trách nhiệm trải nghiệm và API tự phục vụ ở IDP.
- **Data owner:** hệ nào là nguồn có thẩm quyền cho owner, membership, desired state hoặc resource state.
- **Execution owner:** hệ nào thực sự tạo, sửa, xóa resource.
- **Incident owner:** nhóm nào trực xử lý khi tích hợp lỗi hoặc nhà cung cấp không đáp ứng cam kết.

Ví dụ action cấp PostgreSQL từ cloud:

- IDP sở hữu contract “tạo database staging cho team logistics”.
- Directory sở hữu tư cách thành viên team.
- Policy/quota ledger sở hữu quyết định giới hạn.
- Cloud provider sở hữu API tạo instance và actual resource ID.
- IDP operation store sở hữu lịch sử lần yêu cầu.
- Nhóm platform có trách nhiệm hỗ trợ developer, có thể phối hợp support của cloud provider khi cần.

Đừng ghi “owner = IDP” cho mọi cột: cách đó khiến không xác định được hệ nào đáng tin khi trạng thái mâu thuẫn.

## 4. Kiến trúc ports-and-adapters: giữ ngôn ngữ IDP độc lập provider

Một cách thiết kế là đặt **domain API/port** tại ranh giới của IDP và triển khai **adapter** cho từng hệ đích. Kiểu thiết kế này gần với *hexagonal architecture* hoặc *anti-corruption layer (ACL)*: chi tiết và thuật ngữ nhà cung cấp không tràn vào business workflow và giao diện developer.

~~~mermaid
flowchart TD
    Dev["Developer / Portal / CLI"] --> API["IDP self-service API"]
    subgraph Core["IDP product / domain"]
        API --> Policy["Identity, ownership & policy"]
        API --> Workflow["Operation + workflow"]
        Workflow --> Port["ResourceProvisioningPort"]
        Workflow --> Status["Canonical operation state"]
    end
    subgraph Adapters["Integration adapters / anti-corruption layer"]
        Port --> Internal["Internal service adapter"]
        Port --> CloudA["Cloud provider A adapter"]
        Port --> CloudB["Cloud provider B adapter"]
        Workflow --> Git["Git / CI adapter"]
        Workflow --> Secret["Secret manager adapter"]
    end
    Internal --> InternalSvc["Internal platform service"]
    CloudA --> ProviderA["External API A"]
    CloudB --> ProviderB["External API B"]
    Git --> GitSvc["Git / CI system"]
    Secret --> SecretSvc["Secret manager"]
    InternalSvc -. "Normalized result" .-> Status
    ProviderA -. "Normalized result" .-> Status
    ProviderB -. "Normalized result" .-> Status
~~~

### 4.1. Vì sao cần một mô hình canonical?

Một provider có thể trả HTTP 201 với ID và trạng thái CREATING, provider khác trả HTTP 202 kèm operation URL, dịch vụ nội bộ có thể trả event sau vài phút. Từ góc nhìn developer, cả ba đều là yêu cầu **“đảm bảo có PostgreSQL theo profile staging đã duyệt”**.

IDP nên chuẩn hóa những khái niệm thực sự chung:

- **Logical resource ID:** mục tiêu ổn định, ví dụ payments/billing-api/staging/postgres.
- **Resource type/profile:** ManagedPostgres với profile small hoặc medium.
- **Desired attributes:** owner, environment, region class, backup policy và network tier.
- **Provisioning handle:** provider, external resource ID hoặc remote operation reference.
- **Lifecycle phase:** ACCEPTED, PROVISIONING, READY, DEGRADED, FAILED, UNKNOWN theo ngữ nghĩa được định nghĩa.
- **Observed conditions:** dữ liệu có bằng chứng, revision và thời điểm quan sát.
- **Error classification:** INVALID_INPUT, FORBIDDEN, QUOTA_EXCEEDED, CONFLICT, RATE_LIMITED, TRANSIENT, UNKNOWN_OUTCOME.

**Không cố che giấu mọi khác biệt.** Nếu provider B không hỗ trợ backup profile mà golden path yêu cầu, adapter phải từ chối hoặc công bố capability thiếu. Giả vờ hai provider tương đương sẽ tạo ra “tính di động” không có thật.

### 4.2. Một port minh họa

~~~ts
// Interface kiến trúc minh họa, không phải SDK sản phẩm.
type ProvisionIntent = {
  logicalId: string;
  ownerTeam: string;
  environment: "development" | "staging" | "production";
  profile: "postgres-small" | "postgres-medium";
  regionClass: string;
  desiredRevision: string;
};

type ProvisionHandle = {
  providerId: string;
  logicalId: string;
  externalId?: string;
  remoteOperationId?: string;
  phase: "ACCEPTED" | "PROVISIONING" | "READY" | "FAILED" | "UNKNOWN";
};

type ObservedResource = {
  logicalId: string;
  phase: "PROVISIONING" | "READY" | "DEGRADED" | "FAILED" | "UNKNOWN";
  externalId?: string;
  observedRevision?: string;
  observedAt: string;
  conditions: Array<{ type: string; status: string; reason?: string }>;
};

interface ManagedDatabasePort {
  ensure(intent: ProvisionIntent, operationId: string): Promise<ProvisionHandle>;
  observe(handle: ProvisionHandle): Promise<ObservedResource>;
  capabilities(environment: string): Promise<string[]>;
}
~~~

Cần thiết kế thêm phương thức **update/delete** khi action và lifecycle đòi hỏi, với kiểm soát retention và tác động dữ liệu. Interface ở trên chỉ mô tả quá trình **ensure/observe** và phải được hiện thực bằng adapter bảo vệ concurrency, idempotency và authorization.

### 4.3. Chọn mức trừu tượng vừa đủ

Đừng gom cloud database, Git repository và DNS record vào một hàm trừu tượng createResource không có semantics. Chúng có vòng đời, quyền và tiêu chí Ready khác nhau. Nên tổ chức các port theo **capability cụ thể** như RepositoryProvisioning, ManagedDatabase, DNSRecordManagement, ApprovalRequest hoặc DeploymentStatus, và dùng workflow để ghép thành golden path.

## 5. Thiết kế hợp đồng: đầu vào, đầu ra, phiên bản và lỗi

Một hợp đồng tích hợp nên viết rõ hơn phương thức HTTP.

### 5.1. Hợp đồng tối thiểu

| Nhóm thuộc tính | Câu hỏi cần trả lời |
| --- | --- |
| Business action | Tạo/cập nhật/xóa tài nguyên gì và vì sao? |
| Subject và scope | Team, environment, account/project, owner nào? |
| Validation | Trường bắt buộc, kiểu dữ liệu, phạm vi profile, giới hạn kích thước? |
| Authentication | Ai gọi, credential/identity nào, audience nào? |
| Authorization | Rule nào được IDP kiểm tra và hệ đích còn kiểm tra gì? |
| Idempotency | Key/token nào bảo vệ request lặp, trong scope nào, có TTL không? |
| Response semantics | Accepted, created, ready hay đang chờ? |
| Error contract | 4xx/5xx, retryability, rate limit, reason code, unknown outcome? |
| Timeout | Deadline tổng, connect/read timeout và điều kiện dừng? |
| State lookup | Làm sao truy vấn remote job/resource sau timeout? |
| Version | Schema/API/adapter version, thời hạn deprecation? |
| Audit | Operation ID, actor, target, policy decision, external request ID nào? |

Hợp đồng phải cho phép IDP **tách việc yêu cầu được nhận khỏi resource thực sự sẵn sàng**.

### 5.2. Ví dụ request nội bộ theo capability

~~~http
POST /v1/database-requests HTTP/1.1
Authorization: Bearer <service-access-token>
Idempotency-Key: op-827:db-staging
X-Correlation-ID: corr-827
Content-Type: application/json

{
  "logicalId": "payments/billing-api/staging/postgres",
  "ownerTeam": "payments",
  "environment": "staging",
  "profile": "postgres-small",
  "regionClass": "approved-region",
  "desiredRevision": "rev-12"
}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/database-requests/req-71
Retry-After: 5
Content-Type: application/json

{
  "requestId": "req-71",
  "phase": "PROVISIONING",
  "externalResourceId": null
}
~~~

Các endpoint và IDs là **minh họa**. Adapter cần hiểu rằng 202 mới chứng minh dịch vụ đích đã nhận yêu cầu, và IDP phải lấy trạng thái tiếp theo qua polling/event. Không tự chuyển operation của IDP sang SUCCEEDED.

### 5.3. Error mapping phải bảo toàn nguyên nhân

| Lỗi từ hệ tích hợp | Mã chuẩn hóa IDP | Retry? | Trải nghiệm developer |
| --- | --- | --- | --- |
| 400 do profile không được hỗ trợ | INVALID_INPUT | Không, trừ khi đổi input | Hiển thị profile hợp lệ |
| 401 do credential worker hết hạn | INTEGRATION_AUTH_FAILURE | Sau khi sửa cơ chế xác thực | Thông báo sự cố nền tảng, không đổ lỗi developer |
| 403 do resource scope bị cấm | FORBIDDEN / POLICY_DENIED | Thường không | Hướng dẫn quyền/approval nếu phù hợp |
| 404 khi đọc remote job ngay sau khi tạo | NOT_YET_VISIBLE hoặc NOT_FOUND tùy semantics | Có điều kiện | Chờ trong giới hạn nếu provider eventual consistent |
| 409 resource name thuộc owner khác | RESOURCE_CONFLICT | Không tự ghi đè | Yêu cầu chọn tên/xử lý ownership |
| 429 rate limited | RATE_LIMITED | Có giới hạn, theo Retry-After | Hiển thị đang chờ hệ cung cấp |
| 5xx và network transient | TRANSIENT_UPSTREAM | Có giới hạn | Có thể retry/backoff |
| Timeout sau create | UNKNOWN_OUTCOME | Không create lại mù quáng | Tra trạng thái remote theo ID trước |
| Remote job FAILED | PROVIDER_OPERATION_FAILED | Tùy lý do | Nêu bước lỗi và partial resources |

Không phải mọi 404 hoặc 409 đều có cùng ý nghĩa: cần biết provider và operation type. Mapping nên lưu **raw provider code** trong log bảo vệ, đồng thời trả **reason code ổn định** cho API/portal. Tránh hiển thị lỗi thô có thể chứa account IDs, token hoặc thông tin hạ tầng nhạy cảm.

## 6. Chọn hình thức tích hợp theo công việc

Ba hình thức phổ biến là **request/response**, **job bất đồng bộ** và **event/webhook**. Ngoài ra, **pull/reconciliation qua Git** là lựa chọn hữu ích cho desired state.

| Hình thức | Phù hợp với | Điểm mạnh | Giới hạn phải xử lý |
| --- | --- | --- | --- |
| API đồng bộ | Lookup owner, template, quyền, metadata nhỏ | Phản hồi nhanh, dễ hiểu | Timeout, độ sẵn sàng dependency, stale cache |
| Async API + remote job ID | Tạo database/cloud resource, export/import | Không giữ request dài, theo dõi tiến trình | Polling, remote job expiry, unknown outcome |
| Event bus | Thay đổi metadata, operation progress, inventory | Tách coupling thời gian giữa producer/consumer | At-least-once, order, schema version, lost event |
| Webhook callback | Pipeline hoàn tất, provider resource event | Tín hiệu nhanh khi state đổi | Xác thực nguồn, replay, thứ tự đến muộn |
| Git PR + controller pull | GitOps/IaC có review | Audit, desired state rõ, ít quyền push trực tiếp | Merge conflict, sync lag, approval |
| Batch/periodic sync | Catalog inventory, drift scan, đối soát dữ liệu | Khôi phục missed event | Freshness và chi phí truy vấn |
| Message queue + workflow | Nhiều bước nhiều hệ thống | Checkpoint và điều phối lâu dài | State machine, retry, partial failure |

### 6.1. Tránh chuỗi gọi đồng bộ nhiều tầng

Một anti-pattern là portal gọi IDP API, IDP đợi directory, directory đợi hệ nhóm, IDP đợi cost service, rồi đợi cloud provider và Git trong cùng request. Chỉ cần một dependency chậm là toàn bộ handler timeout.

Thay vào đó:

- Giữ **preflight đồng bộ** cho các kiểm tra có latency thấp và giới hạn.
- Ghi **operation bền vững** để nhận một yêu cầu provisioning dài.
- Dùng **worker/queue** để gọi hệ ngoài, quan sát kết quả và checkpoint.
- Dùng **reconciliation** để giữ resource đúng với desired state sau khi workflow kết thúc.
- Phân biệt dữ liệu **cần chính xác ngay** (quyền/quota cho action nhạy cảm) với dữ liệu **cho phép bản sao trễ** (catalog search/projection).

Một hệ có thể dùng cách lai: API đồng bộ kiểm tra quyền rồi trả 202, worker gọi provider asynchronous, sau đó webhook đẩy sự kiện và reconciler kiểm tra lần cuối.

## 7. Phân ranh giới tin cậy (trust boundary)

Một **trust boundary** là nơi yêu cầu hoặc dữ liệu đi từ miền có quyền/trách nhiệm này sang miền khác. Trong IDP, có thể có ít nhất bốn ranh giới:

1. **Con người → IDP:** developer đăng nhập; input từ client không đáng tin, kể cả khi giao diện chỉ hiển thị lựa chọn hợp lệ.
2. **IDP → dịch vụ nội bộ:** các service có thể ở chung tổ chức nhưng deploy/permission/data owner khác nhau; vẫn phải xác thực và phân quyền.
3. **IDP → nhà cung cấp bên ngoài:** request đi ra ngoài mạng/quyền quản trị, sử dụng credential và hợp đồng SLA khác.
4. **Nhà cung cấp → IDP callback:** webhook/event là đầu vào có thể chứa dữ liệu không tin cậy; phải xác thực nguồn và chống replay.

~~~mermaid
flowchart LR
    Human["Developer"] -->|"OIDC + untrusted input"| Edge["IDP public/internal API"]
    subgraph IDPZone["IDP controlled boundary"]
        Edge --> Auth["AuthN/AuthZ + policy"]
        Auth --> Work["Operation store + workflow"]
        Work --> Gateway["Integration adapters"]
    end
    Gateway -->|"mTLS / service identity"| Internal["Internal service"]
    Gateway -->|"egress allowlist + scoped token"| External["External cloud/SaaS API"]
    External -->|"signed webhook"| Hook["Isolated callback endpoint"]
    Hook --> Verify["Verify signature + replay + correlate"]
    Verify -->|"durable event / status re-check"| Work
    Runtime["Application runtime"] -->|"runtime identity"| Data["Application data plane"]
~~~

Dữ liệu đi qua ranh giới phải được xác thực, tối thiểu hóa và có khả năng audit. **Không dùng một API key admin của toàn bộ công ty** cho mọi adapter nếu có thể chia quyền theo account, project, environment hoặc workload.

## 8. Danh tính dịch vụ và quyền hạn theo lớp

### 8.1. Tách danh tính con người và danh tính thực thi

| Principal | Cần được phép làm gì? | Không nên được phép làm gì? |
| --- | --- | --- |
| Developer | Tạo resource trong team/environment hợp lệ | Nhận cloud admin credential từ portal |
| IDP API | Xác thực user, áp policy, ghi operation | Sở hữu quyền admin trên mọi cloud account |
| Workflow worker | Gọi các adapter cho operation đã chấp nhận | Lấy toàn bộ quyền của user qua token lưu lâu dài |
| Internal adapter | Gọi service nội bộ theo capability/scope | Tự mở rộng quyền quản trị khác |
| External provider adapter | Gọi cloud API trong account/region/resource scope | Tạo resource production từ yêu cầu staging |
| Webhook receiver | Nhận/kiểm tra event, ghi inbox | Tin callback là lý do duy nhất để cấp quyền/xóa tài nguyên |
| Application runtime | Truy cập dữ liệu và secret cần thiết | Thừa hưởng quyền provisioning của IDP |

**Quyền của người yêu cầu** dùng để quyết định action có hợp lệ không. **Quyền của worker/adapter** dùng để thực hiện action được chấp thuận. Hai lớp phải được kiểm soát độc lập; nếu không, IDP có thể trở thành *confused deputy*: hệ có quyền cao bị lợi dụng để tác động resource mà caller không được phép.

### 8.2. Tích hợp nội bộ

Có thể dùng **service-to-service OAuth2/OIDC**, workload identity, mTLS hoặc cơ chế của service mesh phù hợp. Cần kiểm tra issuer/audience, service identity, scope, expiration và resource authorization. Gọi từ IP nội bộ hoặc đang dùng VPN **không đủ** để mặc định tin request.

Nếu IDP cần tra group membership từ directory, phải dùng nguồn có thẩm quyền và quy tắc freshness. Một cache cũ của catalog không nên là căn cứ duy nhất để cấp tài nguyên production khi membership vừa bị thu hồi.

### 8.3. Tích hợp nhà cung cấp bên ngoài

Ưu tiên **short-lived federated credentials** hoặc workload identity nếu provider hỗ trợ. Nếu phải dùng API key, lưu trong secret manager, giới hạn scope, xoay vòng và audit. Tách credentials theo environment/account, không lưu key vào template/repository/log hoặc trả về browser.

Trong quy trình cần user consent/authorization delegation, phải phân biệt **hành động thay mặt người dùng** với **hành động của service account nền tảng**. Không dùng token người dùng để chạy workflow nhiều giờ mà không có cơ chế quản lý vòng đời/ủy quyền thích hợp.

### 8.4. Phân quyền tài nguyên ở hệ đích

Policy của IDP có thể nói “team payments được tạo PostgreSQL small ở staging”, nhưng adapter/provider cũng phải hạn chế account, project, profile và quyền create/update/delete. Không dựa vào việc UI đã giấu nút production. Đường API, job tự động và hệ thống đích phải có **defense in depth**.

## 9. Hợp đồng webhook và event an toàn

Sự kiện từ nhà cung cấp có lợi vì tránh polling liên tục, nhưng không nên mặc định rằng một HTTP POST từ internet là đáng tin.

### 9.1. Quy trình nhận webhook

1. Dùng một endpoint chuyên nhận callback, có giới hạn kích thước payload và rate limit.
2. Xác minh danh tính nguồn bằng cơ chế provider công bố: chữ ký HMAC, chữ ký bất đối xứng, mTLS hoặc OAuth phù hợp.
3. Với signed request, kiểm tra **trên raw body** theo cách provider yêu cầu, kiểm tra timestamp trong cửa sổ cho phép và chống replay qua event ID/nonce.
4. Kiểm tra loại sự kiện, schema version, operation ID và resource/account scope.
5. Ghi **inbox event** bền vững, deduplicate; trả acknowledgment theo hợp đồng.
6. Xử lý bất đồng bộ, kiểm tra current operation state và **không chấp nhận event cũ ghi đè revision mới**.
7. Nếu event báo tác vụ quan trọng đã hoàn tất, quan sát lại từ provider authoritative API khi rủi ro hoặc hợp đồng đòi hỏi.
8. Log correlation và mã lỗi an toàn, không log secret/chữ ký đầy đủ.

~~~mermaid
sequenceDiagram
    participant Provider as External provider
    participant Hook as Webhook receiver
    participant Security as Signature + replay validator
    participant Inbox as Durable inbox
    participant WF as IDP workflow
    participant API as Provider status API
    participant Store as Operation state

    Provider->>Hook: Signed event resource.ready
    Hook->>Security: Validate signature, timestamp, audience
    Security-->>Hook: Verified source + event ID
    Hook->>Inbox: Persist and deduplicate event
    Hook-->>Provider: 2xx acknowledgment
    Inbox->>WF: Event delivery (may repeat)
    WF->>Store: Check operation, target and revision
    WF->>API: Read authoritative resource state
    API-->>WF: Ready / Pending / Failed
    WF->>Store: Conditional state update + audit
~~~

### 9.2. Chú ý đến thứ tự sự kiện

Giả sử provider gửi sự kiện **CREATING**, sau đó **READY**, nhưng vì mạng, READY đến IDP trước CREATING. Nếu workflow chỉ gán phase theo event cuối nhận, state có thể bị lùi về CREATING. Nên sử dụng **resource version/timestamp từ nguồn có thẩm quyền**, kiểm tra allowed state transition và truy vấn current state khi không chắc chắn.

Event cũng có thể đến sau khi operation đã bị hủy hoặc tài nguyên được thay thế. Không được dùng webhook cũ để khôi phục operation hoặc đánh dấu resource mới thành Ready.

## 10. Độ tin cậy: timeout, rate limit, bulkhead và circuit breaker

Dịch vụ nội bộ và provider bên ngoài đều có thể chậm, ngừng hoạt động hoặc giới hạn số lần gọi. IDP cần giữ API trải nghiệm đủ ổn định, không để lỗi một integration gây tắc nghẽn toàn bộ nền tảng.

### 10.1. Thiết lập timeout và deadline theo cấp

- **Connect timeout:** tránh chờ thiết lập kết nối quá lâu.
- **Per-attempt timeout:** giới hạn một lần gọi provider.
- **Step deadline:** giới hạn tổng thời gian cho một bước.
- **Operation deadline:** giới hạn toàn bộ workflow hoặc mốc cần người can thiệp.
- **Backoff/jitter:** giãn retry khi lỗi tạm thời, tránh nhiều worker cùng retry một lúc.

Timeout không chứng minh provider **chưa** thực hiện thay đổi. Với create/delete, phải đánh dấu **UNKNOWN_OUTCOME** nếu chưa thể xác minh và sử dụng observe-before-retry thay vì gửi lệnh lặp mù quáng.

### 10.2. Các cơ chế cô lập sự cố

| Cơ chế | Tác dụng | Rủi ro nếu áp dụng sai |
| --- | --- | --- |
| Rate limit | Bảo vệ provider/API và ngăn lạm dụng | Chặn mọi team vì một tenant tải lớn |
| Per-provider queue/concurrency | Tách tài nguyên xử lý theo dependency | Queue không có kiểm soát có thể gây backlog vô hạn |
| Bulkhead | Giới hạn số worker/kết nối một integration dùng | Quá nhỏ gây nghẽn, quá lớn gây lan lỗi |
| Circuit breaker | Ngừng gửi đến provider đang lỗi liên tiếp | Mở lại không kiểm soát gây bão |
| Retry with jitter | Phục hồi lỗi transient | Retry nhiều tầng gây khuếch đại tải |
| Timeout budget | Không kẹt vô hạn | Timeout quá ngắn tạo nhiều unknown outcomes |
| Cached metadata | Portal vẫn tìm kiếm khi nguồn đọc chậm | Dữ liệu stale không phù hợp để quyết định quyền nhạy cảm |
| Fallback provider | Tăng khả năng hoàn tất khi có phương án tương đương | Có thể vi phạm vùng dữ liệu/chi phí/khả năng |
| Dead-letter/needs-attention | Giữ lỗi cần xử lý thủ công | Không có owner/runbook thì job vẫn bị bỏ quên |

**Circuit breaker không phải “tắt mọi kiểm soát”.** Khi service quota hoặc policy không truy cập được, việc tự động **fail open** cho action production có thể không chấp nhận được. Chiến lược fail-open/fail-closed phải được đánh giá theo rủi ro và từng action.

### 10.3. Không tự động đổi provider giữa một create chưa rõ kết quả

Ví dụ adapter A timeout sau khi gửi lệnh tạo database. Nếu IDP ngay lập tức chuyển sang provider B để tạo mới mà chưa xác minh kết quả ở A, có thể tồn tại **hai database**, tạo chi phí và rủi ro dữ liệu. Fallback chỉ nên xảy ra theo policy, capability và ngữ nghĩa idempotency được định nghĩa; với unknown outcome, thường cần quan sát/làm rõ trạng thái trước.

## 11. Idempotency và tính nhất quán xuyên ranh giới

Một thao tác provisioning kéo dài qua IDP database, queue, Git, cloud và callback không thể dựa vào một transaction ACID duy nhất. Cần chấp nhận **eventual consistency** và thiết kế cho thực thi lặp.

### 11.1. Ba tầng chống trùng

1. **API tự phục vụ:** idempotency key scoped theo caller/tenant/action; cùng key + cùng payload trả về cùng operation logic; khác payload bị conflict.
2. **Workflow step:** step ID, checkpoint, lease/optimistic lock để tránh hai worker thực thi trái phép cùng một bước.
3. **Provider adapter:** logical ID, request token được provider hỗ trợ, external ID/tag ownership và cơ chế observe trước khi create.

Ví dụ pseudo-code:

~~~ts
// Pseudo-code, cần bổ sung lock/reservation và authz trong triển khai thật.
async function ensureDatabase(intent, operationId) {
  const binding = await bindingStore.find(intent.logicalId);

  if (binding?.externalId) {
    return adapter.observe(binding.externalId);
  }

  const existing = await adapter.findOwnedResource(
    intent.logicalId,
    intent.ownerTeam,
    intent.environment
  );

  if (existing) {
    await bindingStore.record(intent.logicalId, existing.id, operationId);
    return adapter.observe(existing.id);
  }

  const requestToken = operationId + ":" + intent.logicalId;
  const handle = await adapter.ensure(intent, requestToken);
  await bindingStore.recordHandle(intent.logicalId, handle, operationId);
  return handle;
}
~~~

**Cảnh báo về race condition:** thao tác find-then-create không nguyên tử khi hai worker chạy đồng thời. Cần reservation/lock trên logical ID hoặc primitive idempotent của provider, và cơ chế khôi phục nếu worker chết sau khi provider tạo resource nhưng trước lúc ghi binding.

### 11.2. Outbox và inbox

- **Transactional outbox:** cùng transaction ghi operation và event cần gửi, để một crash giữa database và message broker không làm mất việc.
- **Durable inbox:** lưu webhook/event đến, ghi event ID để chống replay và xử lý lại có kiểm soát.
- **Reconciliation định kỳ:** kiểm tra desired và observed state để sửa trường hợp callback thất lạc, status projection stale hoặc provider trả kết quả chậm.

Không được tuyên bố “exactly once effect” chỉ vì dùng outbox/inbox. Message vẫn có thể được giao nhiều lần; tính đúng phụ thuộc idempotency end-to-end và điều kiện cập nhật state.

### 11.3. Một source of truth cho từng loại trạng thái

| Trạng thái | Nguồn có thẩm quyền | Bản sao mà IDP có thể lưu |
| --- | --- | --- |
| Ai thuộc team nào | Directory/identity provider | Verified caller context và thời điểm xác minh |
| Policy hiện hành | Policy registry có owner | Version và quyết định đã dùng cho operation |
| Yêu cầu tạo dịch vụ | IDP operation store | Bản gốc operation/history |
| Git repository có tồn tại | Git provider | Repo ID, owner và link |
| IaC resource đã apply | IaC run/state + provider | IaC run ID, external ref, phase |
| Database Ready | Provider observed status và kiểm tra cần thiết | Condition, lastObservedAt |
| Kubernetes workload Ready | Cluster/observability | Observed revision và condition |
| Service metadata | Catalog metadata source được chỉ định | Entity/projection hiển thị |

Projection có thể trễ. Không suy luận “resource chưa được tạo” chỉ vì catalog chưa được cập nhật. Ngược lại, catalog ghi database đang hoạt động không chứng minh provider vẫn báo available ở thời điểm hiện tại.

## 12. Bảo vệ dữ liệu khi đi qua bên thứ ba

Ranh giới integration cũng là **ranh giới dữ liệu**. Tạo resource cloud không nhất thiết cần gửi toàn bộ metadata người dùng hoặc dữ liệu nghiệp vụ ra ngoài.

### 12.1. Nguyên tắc tối thiểu hóa dữ liệu

Trước khi gửi payload tới external API, phân loại:

| Loại dữ liệu | Ví dụ | Nguyên tắc |
| --- | --- | --- |
| Metadata tối thiểu | Logical ID, resource class, approved region | Chỉ gửi trường provider cần |
| Internal business metadata | Team name, cost center, system name | Kiểm tra khả năng lộ thông tin qua tags/labels |
| Personal data | User subject, email, tên người duyệt | Chỉ gửi khi có mục đích hợp lệ và quyền xử lý dữ liệu |
| Secrets | Password, API key, private key | Không đưa vào URL, log, template; secret manager/short-lived token |
| Customer data | PII và dữ liệu giao dịch | Không gửi vào provisioning API nếu không bắt buộc |
| Provider reference | Cloud project, account ID, resource ARN/ID | Kiểm soát quyền đọc, tránh trả không cần thiết |

Cần xem xét **data residency, retention, subprocessor và điều khoản hợp đồng/SLA** với SaaS/cloud khi nội dung dữ liệu có thể rời mạng tổ chức. Một hệ ticket ngoài có thể không nên nhận toàn bộ log, payload chứa resource topology hoặc kết quả policy nhạy cảm.

### 12.2. Egress, DNS và URL do người dùng nhập

Nếu IDP cho phép developer chỉ định URL callback, Git server, webhook hoặc provider endpoint tùy ý, adapter có thể trở thành đường **Server-Side Request Forgery (SSRF)** tới hệ nội bộ hoặc metadata endpoint. Do đó:

- Không cho client quyết định arbitrary management API URL/host khi không cần.
- Dùng registry/allowlist endpoint đã duyệt theo provider và môi trường.
- Kiểm soát DNS resolution, private ranges, redirect policy và HTTP methods.
- Giới hạn outbound egress theo identity/workload.
- Không cho phép API key/secret đi theo redirect tới host khác.
- Theo dõi request tới endpoint mới hoặc hành vi egress bất thường.

**Tên provider trong request nên là một lựa chọn có kiểm soát**, không phải một URL mà người dùng tự điền để IDP gửi credential tới.

### 12.3. Secret rotation và xử lý token hết hạn

Credential không nên có vòng đời lâu bằng operation. Worker có thể nhận token mới khi thực thi step thông qua workload identity hoặc secret manager, thay vì cất token của developer trong queue. Khi secret bị rotate, adapter phải phân biệt lỗi auth tạm do propagation với lỗi quyền/policy thực sự, có cảnh báo và runbook.

## 13. Chuẩn hóa state và chứng minh mức hoàn tất

Hãy xét một request tạo managed database:

1. IDP API chấp nhận yêu cầu và tạo operation.
2. Provider API nhận lệnh, trả remote job ID.
3. Provider báo resource object đã tồn tại nhưng đang provisioning.
4. Provider báo available.
5. Adapter hoặc verifier xác nhận network/identity và thử kết nối bằng tài khoản thích hợp.
6. IDP kết thúc operation khi các điều kiện đã hứa trong golden path đạt.

| Tín hiệu | Ý nghĩa | Không thể tự kết luận |
| --- | --- | --- |
| HTTP 202 ở IDP | Operation đã được nhận | Provider đã xử lý |
| HTTP 202/201 ở provider | Provider nhận lệnh hoặc tạo object | Database có thể kết nối |
| Resource ID có trong inventory | Đối tượng tồn tại | Trạng thái Ready hoặc quyền truy cập đúng |
| Provider status = available | Provider báo sẵn sàng theo định nghĩa của họ | App runtime truy cập thành công |
| Connectivity check thành công | Một đường kết nối thử đã hoạt động | Toàn bộ nghiệp vụ hoặc SLO về sau đạt |
| Catalog đã cập nhật | Metadata được công bố | Resource không bao giờ suy giảm |

Một **verification contract** tốt nêu rõ điều kiện và bằng chứng (provider state, timestamp, revision, smoke test), định nghĩa timeout và điều kiện fail. Đừng biến mọi trạng thái thành một cờ success mơ hồ.

### 13.1. Status model có thể giải thích

~~~json
{
  "operationId": "op-827",
  "target": "payments/billing-api/staging/postgres",
  "status": "WAITING_EXTERNAL",
  "provider": {
    "name": "cloud-db-adapter",
    "remoteOperationId": "remote-71",
    "externalResourceId": "db-104",
    "phase": "PROVISIONING"
  },
  "conditions": [
    {
      "type": "ProviderResourceCreated",
      "status": "True"
    },
    {
      "type": "DatabaseAvailable",
      "status": "False",
      "reason": "StillProvisioning"
    },
    {
      "type": "ConnectivityVerified",
      "status": "Unknown",
      "reason": "WaitingForAvailability"
    }
  ],
  "observedAt": "2026-12-01T10:00:00Z"
}
~~~

IDs và thời điểm trên chỉ là ví dụ. **Operation của IDP không được chuyển SUCCEEDED** chỉ vì adapter đã nhận một remote operation ID. Ngược lại, operation tạo DB đã thành công trong quá khứ không tự chuyển FAILED khi database gặp incident nhiều giờ sau; đó là **resource health hiện tại** cần được quan sát riêng.

## 14. Một luồng thực tế: tạo service qua dịch vụ nội bộ và cloud ngoài

### 14.1. Bối cảnh

Developer thuộc team **payments** muốn tạo **billing-api staging**. Golden path cần:

- Xác minh membership qua **identity directory nội bộ**.
- Kiểm tra tên/owner qua **service catalog nội bộ**.
- Giữ quota qua **quota ledger nội bộ**.
- Tạo repository qua **Git service nội bộ**.
- Cấp managed PostgreSQL qua **cloud provider bên ngoài**.
- Tạo workload identity và secret reference qua **secret manager nội bộ**.
- Cập nhật GitOps desired config và chờ Kubernetes Ready.
- Công bố link repository, database, staging URL và runbook.

### 14.2. Chuỗi hoạt động

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant API as IDP API
    participant Dir as Internal identity directory
    participant Quota as Internal quota service
    participant Store as Operation store
    participant WF as Workflow
    participant Git as Internal Git
    participant DB as External cloud DB API
    participant Sec as Internal secret manager
    participant GitOps as GitOps / Kubernetes

    Dev->>API: Create billing-api staging
    API->>Dir: Verify subject + team membership
    Dir-->>API: Verified team context
    API->>Quota: Check and reserve quota atomically
    Quota-->>API: Reservation ID
    API->>Store: Operation + desired spec + outbox
    API-->>Dev: 202 Accepted + operationId
    Store-->>WF: Durable trigger
    WF->>Git: Ensure repository by logical ID
    Git-->>WF: Repo ID + commit
    WF->>DB: Ensure PostgreSQL with scoped credential
    DB-->>WF: Remote operation ID / pending
    WF->>Store: Save checkpoint and remote handle
    loop Event or bounded polling
        WF->>DB: Observe current DB state
        DB-->>WF: Pending / Available / Failed
    end
    WF->>Sec: Create workload secret reference
    Sec-->>WF: Authorized secret reference
    WF->>GitOps: Submit desired config revision
    GitOps-->>WF: Sync + Ready conditions
    WF->>Store: Completion conditions + outputs
    Dev->>API: GET operation
    API->>Store: Read authorized result
    Store-->>API: SUCCEEDED / FAILED + links
    API-->>Dev: Actionable status
~~~

Sơ đồ này không biểu diễn mọi nhánh lỗi và không có nghĩa worker phải gửi toàn bộ metadata người dùng đến cloud. IDP thực hiện policy trước, adapter chỉ gửi các trường tối thiểu. **Quota reservation** phải bảo đảm concurrency và có cơ chế release/đối soát nếu operation thất bại.

### 14.3. Ma trận chi tiết cho một operation

| Bước | Ranh giới | Bằng chứng cần giữ | Xử lý khi lỗi |
| --- | --- | --- | --- |
| Verify owner | IDP → directory/catalog | Subject, team ID, lookup version/time | Từ chối hoặc dừng an toàn nếu nguồn quyền không khả dụng |
| Reserve quota | IDP → quota ledger | Reservation ID, scope, TTL | Không để hai operation dùng cùng slot |
| Create repository | Worker → internal Git API | Repo ID, owner, commit | Query tên/owner trước retry sau timeout |
| Provision database | Worker → external cloud API | Remote job ID, external ID, region/account | Observe-before-create, không fallback mù quáng |
| Configure runtime secret | Worker → secret manager | Secret reference, binding ID | Không lưu giá trị secret trong operation |
| Deploy | Workflow → GitOps/Kubernetes | Desired revision, observed revision, Ready conditions | Chờ có deadline, báo lỗi theo revision |
| Publish catalog | Workflow → catalog importer | Service/entity ID, links | Retry projection riêng, không tạo lại tài nguyên |
| Close operation | Workflow → operation store | Completion conditions, timestamps, audit | Terminal status theo hợp đồng golden path |

### 14.4. Khi một dependency lỗi

Giả sử directory vẫn hoạt động, Git repository đã tạo, nhưng cloud trả timeout khi tạo DB:

- Operation không được tuyên bố thành công.
- Workflow lưu **unknown outcome** và những resource references đã có.
- Adapter tra cloud theo remote job ID/request token, account, owner và logical ID; không tạo DB thứ hai ngay.
- Nếu provider không thể xác định tình trạng trong deadline, chuyển **NEEDS_ATTENTION** hoặc trạng thái đã thiết kế, kèm lý do và runbook.
- Repo đã tạo có thể được giữ để developer tiếp tục, hoặc cleanup có điều kiện; không mặc nhiên xóa mọi resource.
- IDP không gửi thông tin vượt quyền từ provider ra portal và không đánh đồng lỗi cloud với lỗi danh tính của developer.

## 15. Quan sát, SLO và trách nhiệm xử lý sự cố

Một IDP có thể có API khỏe nhưng integration cloud bị rate limit; hoặc provider khỏe nhưng quota service nội bộ đang khóa tất cả operation. Vì vậy telemetry cần tách **tín hiệu IDP**, **từng dependency** và **kết quả developer thực nhận**.

| Góc đo | Chỉ số | Ý nghĩa |
| --- | --- | --- |
| IDP self-service | Request acceptance latency, 5xx, operation creation failures | API có nhận yêu cầu được không? |
| Integration latency | p50/p95/p99 theo adapter và action | Nút nghẽn nằm ở hệ nào? |
| Provider resilience | Timeout, 429, transient errors, circuit-open, retry attempts | Dependency đang suy giảm thế nào? |
| Async work | Queue age, job duration, stuck operations | Công việc có bị bỏ chờ? |
| Provisioning | Submit-to-ready, completion rate theo golden path/provider | Developer có nhận resource dùng được không? |
| Reconciliation | Drift/convergence lag, lastObservedAt | Trạng thái có phản ánh thực tế? |
| Security | Auth failures, denied actions, abnormal egress, webhook reject | Có vấn đề quyền hoặc tín hiệu tấn công? |
| Data protection | Secret leakage incidents, unexpected payload fields | Có gửi dữ liệu không cần thiết qua ranh giới? |
| DevEx | Support tickets per action, time-to-first-deploy, user feedback | Tích hợp có giảm thao tác thủ công không? |
| Resource lifecycle | Orphan resources, cleanup backlog, quota reservation age | Có phát sinh chi phí ngoài dự kiến? |

### 15.1. Correlation không được phá vỡ phân quyền

Gắn **operation ID, step ID, logical resource ID, provider ID, external request/run ID và correlation/trace ID** khi phù hợp. Dùng operation IDs trong **logs/traces** thay vì metric labels có cardinality vô hạn. Không gắn secret, email cá nhân hoặc toàn bộ payload vào traces/metrics.

Từ một operation ID, đội platform nên tìm được:

1. Ai gửi và policy nào chấp nhận.
2. Adapter nào được gọi, bằng service identity nào.
3. Provider trả request ID nào, trạng thái ra sao và timestamp nào.
4. Có retry, timeout hoặc callback trùng không.
5. Resource nào đã tồn tại và ai là owner.
6. Vì sao operation kết thúc hoặc đang chờ.
7. Runbook và nhóm chịu trách nhiệm bước tiếp theo.

### 15.2. SLO phải đo đúng điều người dùng cần

Có thể chọn ba nhóm SLO:

- **API availability/latency:** IDP tiếp nhận yêu cầu hợp lệ nhanh và đáng tin.
- **Provisioning completion:** tỷ lệ và thời gian để operation đạt **completion conditions** đã hứa.
- **Integration recoverability:** thời gian phát hiện dependency lỗi, chuyển sang trạng thái có thể hành động, và tỷ lệ operation hồi phục mà không tạo trùng.

Ví dụ “95% request cấp PostgreSQL staging hợp lệ đạt Ready trong 15 phút khi dependency trong điều kiện vận hành đã định” chỉ là **ngưỡng minh họa**. SLO thực cần được chọn từ dữ liệu quan sát, gói tài nguyên, quota, nhà cung cấp và kỳ vọng developer.

## 16. Kiểm thử contract và khả năng chịu lỗi của adapter

Một integration không nên chỉ có test “gọi sandbox API trả 200”. Cần kiểm tra cả **ngữ nghĩa lỗi** và **khả năng chạy lại**.

### 16.1. Các lớp kiểm thử

- **Unit test canonical mapping:** input IDP → request provider, provider response → normalized status/error.
- **Schema/contract test:** yêu cầu tối thiểu, kiểu dữ liệu, version và backward compatibility.
- **Consumer-driven contract:** IDP và hệ service nội bộ thống nhất điều consumer thật cần.
- **Adapter integration test:** chạy với sandbox/test account và quyền giới hạn, có cleanup.
- **End-to-end golden path test:** developer tạo resource, đạt Ready, thấy links và có thể dùng.
- **Fault injection:** 429, timeout, 503, callback trùng/đến muộn, read-after-write 404, worker crash.
- **Security test:** access scope sai, forged webhook, replay, unauthorized tenant, SSRF-like URL, secret exposure.
- **Recovery/cleanup test:** partial resource tồn tại, operation resume, TTL và xóa theo retention.
- **Migration test:** provider API v1 → v2, template/adapter version và rollout có rollback.

### 16.2. Ma trận tình huống chấp nhận

| Tình huống test | Kết quả mong đợi |
| --- | --- |
| Client gửi ownerTeam không thuộc caller | API từ chối; không gọi provider |
| Hai request tranh slot quota cuối | Chỉ số lượng hợp lệ giữ reservation |
| Cùng idempotency key và payload gửi lại | Không có operation/resource trùng |
| Same key nhưng payload khác | Conflict có lý do |
| Provider trả 202 rồi job pending | IDP không báo SUCCEEDED |
| Provider timeout sau create | Kiểm tra external status trước retry |
| Remote API trả 429 | Backoff theo budget/Retry-After, không bão request |
| Webhook giả hoặc chữ ký sai | Reject, log an toàn, không đổi operation |
| Webhook READY đến hai lần | Dedup/conditional update, không gây side effect mới |
| READY đến trước CREATING | State không bị lùi |
| Provider API version đổi field | Contract test phát hiện, adapter xử lý hoặc fail rõ |
| Catalog stale nhưng resource tồn tại | Không tạo lại resource chỉ vì projection thiếu |
| Tenant A gọi operation của tenant B | Deny/che thông tin |
| Worker restart sau provider create | Resume từ checkpoint/lookup, không create trùng |
| Cloud region không được policy cho phép | Từ chối trước side effect, không fallback sang vùng cấm |
| Cleanup gặp DB có dữ liệu | Không xóa tự động trái retention policy |

### 16.3. Test seam cho adapter

Không để unit test gọi cloud ngoài trực tiếp. Domain workflow phụ thuộc vào **port** và mock/fake có trạng thái có thể điều khiển; integration test riêng dùng sandbox với quota/cleanup rõ. Fake provider nên mô phỏng cả pending, duplicate, rate limit và out-of-order event, không chỉ luôn trả READY.

Đối với provider thật, có thể chạy một golden path canary với profile nhỏ và tự dọn theo quy tắc. Giới hạn ngân sách và account để test không tạo chi phí hoặc rủi ro production.

## 17. Quản lý vòng đời tích hợp và thay đổi nhà cung cấp

Các external API, library, SLA và giá có thể thay đổi, còn golden path của IDP cần ổn định về trải nghiệm. Vì vậy một integration registry có thể quản lý:

| Metadata tích hợp | Ví dụ |
| --- | --- |
| Capability | ManagedPostgresProvisioning |
| Provider/adapter ID | cloud-db-v2 |
| API/adapter version | v2.1 / adapter 4.0 |
| Environment/account/region | staging-project / approved-region |
| Authentication method | Federated workload identity |
| Supported profiles | postgres-small, postgres-medium |
| Rate/timeout budget | Giới hạn theo provider contract |
| Data classification | Internal metadata only |
| Owner/on-call | Platform integrations team |
| Health/SLO | Error ratio, p95, last successful probe |
| Deprecation/migration | Ngày ngừng hỗ trợ và đường chuyển |

### 17.1. Không đổi provider mà đánh mất identity tài nguyên

Một resource hiện đã tồn tại ở provider A có **external ID, state và dữ liệu**. Khi đổi sang provider B, không thể chỉ đổi tên adapter rồi tuyên bố cùng một logical ID đã di chuyển. Cần mô hình migration:

1. Đánh giá compatibility: profile, backup, network, region, cost và security.
2. Xác định **data migration**, downtime và đường rollback (nếu có dữ liệu).
3. Tạo plan và yêu cầu approval theo mức rủi ro.
4. Giữ resource bindings của cả nguồn và đích với trạng thái rõ.
5. Xác minh dữ liệu, connectivity và ứng dụng qua target.
6. Chuyển ownership/traffic có kiểm soát; không xóa nguồn trước thời hạn an toàn.
7. Cập nhật catalog, audit, runbook và chi phí.

**Khả năng thay adapter** giúp thay cách giao tiếp; nó **không tự bảo đảm khả năng chuyển dịch stateful resource**.

### 17.2. API deprecation và version pinning

Một operation dài nên ghi rõ adapter/template/profile version đã chọn. Khi provider ra API v3, triển khai adapter mới theo canary, chạy contract tests, giám sát lỗi rồi chuyển dần new operations. Các operation đang chạy cần quy tắc tương thích/resume; không được âm thầm thay schema khiến checkpoint cũ không đọc được.

## 18. Bài tập thiết kế: ba tích hợp, một golden path

**Bối cảnh:** Công ty muốn mở hành động **“Tạo service kèm database và DNS staging”**. Thông tin nhóm đến từ directory nội bộ; quota service nội bộ quản lý số database tối đa; PostgreSQL cấp bằng cloud provider ngoài; DNS dùng SaaS khác; Git và pipeline nằm trong mạng nội bộ. Yêu cầu **không gửi email hoặc dữ liệu cá nhân của developer** tới cloud/DNS nếu không cần.

### 18.1. Nhiệm vụ

1. Vẽ sơ đồ các **trust boundaries** giữa browser, IDP, directory/quota/Git, cloud và DNS SaaS.
2. Định nghĩa **logical request contract** cho ManagedPostgres và DNSRecord, bao gồm owner, scope, version và idempotency key.
3. Quyết định adapter nào cần gọi đồng bộ, job bất đồng bộ, callback hoặc reconcile; giải thích theo latency và semantics.
4. Thiết kế các danh tính **developer, API, worker, cloud adapter, DNS adapter, runtime workload** với quyền tối thiểu.
5. Xử lý **quota race** khi hai developer cùng yêu cầu slot cuối.
6. Giải quyết trường hợp cloud đã tạo DB nhưng response timeout; DNS provider lại gửi webhook READY hai lần.
7. Định nghĩa completion conditions: DatabaseAvailable, DatabaseConnectivityVerified, DNSResolved, RuntimeReady, SmokeTestPassed; nguồn bằng chứng của mỗi điều kiện là gì?
8. Đưa ra cách cô lập lỗi DNS SaaS để việc xem catalog và chạy pipeline khác không ngừng hoạt động.
9. Thiết kế bảng tracing liên kết operation, cloud remote job, DB external ID, DNS record và Git revision.
10. Chọn bốn chỉ số vận hành và hai chỉ số DevEx; nêu cảnh báo nào cần báo platform on-call.

### 18.2. Gợi ý lời giải

- **IDP API** xác minh caller/team, kiểm tra policy, giữ quota bằng reservation nguyên tử và ghi operation/outbox.
- **Internal adapters** gọi directory, quota và Git bằng service identity; dữ liệu team/subject không do client tự quyết.
- **Cloud DB adapter** chỉ nhận logical ID, resource profile, vùng được duyệt và owner reference tối thiểu; dùng workload identity riêng và remote request token.
- **DNS adapter** chỉ nhận zone, record name, target và verified ownership; không dùng arbitrary URL từ client.
- **Async workflow** thực hiện các bước dài; mỗi step có checkpoint và external ID. Callback được xác thực, dedup và kiểm tra current status.
- **Observer** xác minh database, DNS, Kubernetes và smoke test trước khi SUCCEEDED. Nếu provider timeout không rõ kết quả, không retry create ngay.
- **Bulkhead/rate limit** cho cloud và DNS; sự cố một adapter không làm nghẽn chức năng catalog read.
- **Audit/telemetry** nối operation ID với provider IDs, scope, policy version và status; không log secret hoặc dữ liệu cá nhân.
- **Cleanup** kiểm tra owner, TTL/retention và trạng thái thực; quota giải phóng theo bằng chứng thu hồi đã được định nghĩa.

## 19. Checklist review trước khi đưa integration vào production

1. **Capability:** adapter phục vụ yêu cầu sản phẩm cụ thể nào và vì sao cần tích hợp?
2. **Ownership:** nguồn có thẩm quyền cho metadata, permissions, desired/observed state và operation history?
3. **Canonical model:** tên trường, state và error semantics có được chuẩn hóa vừa đủ, không che mất khác biệt quan trọng?
4. **Contracts:** schema, API version, idempotency, timeout, status và compatibility được mô tả?
5. **Authentication:** service-to-service identity đáng tin, credential ngắn hạn hoặc secret manager?
6. **Authorization:** caller/team và provider resource scope được kiểm tra ở đúng ranh giới?
7. **Data protection:** payload có dữ liệu cá nhân/secret không cần thiết, region/residency đã xét?
8. **Network egress:** endpoint có allowlist, redirect và SSRF được kiểm soát?
9. **Async handling:** queue/outbox/inbox, retry/backoff, timeout và unknown outcome được định nghĩa?
10. **Callback security:** xác thực chữ ký/danh tính, chống replay, schema validation và event ordering?
11. **Concurrency:** reservation, lease hoặc provider idempotency chống tạo trùng?
12. **Isolation:** rate limit, bulkhead, circuit breaker và dependency degradation không làm lan lỗi?
13. **Verification:** accepted, created, ready và business smoke test được phân biệt?
14. **Operations:** log, tracing, SLO, alert và runbook có owner trực?
15. **Testing:** có contract test, sandbox test, fault injection, permission test và cleanup test?
16. **Lifecycle:** deprecation, version pinning, API migration và provider fallback có chiến lược an toàn?

## 20. Tổng kết

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, ranh giới tích hợp chính là nơi một yêu cầu tự phục vụ của lập trình viên được chuyển thành hành động có kiểm soát ở hệ thống khác. **IDP** nên sở hữu trải nghiệm, danh tính người yêu cầu, chính sách, operation và điều kiện hoàn tất; **dịch vụ nội bộ** và **nhà cung cấp bên ngoài** sở hữu dữ liệu cùng khả năng thực thi trong phạm vi của họ. Adapter đảm nhiệm chuyển đổi hợp đồng, quyền kỹ thuật, lỗi và trạng thái theo ngữ nghĩa ổn định.

Thiết kế đáng tin cậy là **port/adapter rõ chức năng → quyền và dữ liệu tối thiểu → API/event có hợp đồng → idempotency và trạng thái bền vững → quan sát actual state → xác minh trước khi công bố kết quả**. Nhờ đó, service catalog, golden path, self-service API và nền tảng vận hành có thể phát triển mà không biến mỗi thay đổi provider thành một cuộc khủng hoảng của developer.
