# Kiểm thử tích hợp adapter với môi trường nhà cung cấp có giới hạn

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vai trò của **provider adapter** trong Internal Developer Platform và xác định ranh giới cần kiểm thử giữa domain logic với API của nhà cung cấp.
2. Phân biệt unit test, fake, mock, emulator, contract test và integration test chạy trên sandbox/provider thật; chọn đúng mức kiểm thử theo rủi ro.
3. Thiết kế **provider capability matrix** để mô tả giới hạn về API, region, quota, IAM, network, eventual consistency, rate limit và resource lifecycle.
4. Xây dựng integration tests cho adapter quản lý compute, storage, database, identity, Kubernetes, network hoặc message services.
5. Kiểm thử authentication, authorization, pagination, retry, idempotency, timeout, asynchronous operations và error mapping trong điều kiện nhà cung cấp giới hạn.
6. Cô lập test data và resource bằng test-run ID, namespace, tenant, lease, TTL và cleanup; tránh ảnh hưởng tài nguyên của nhóm khác.
7. Dùng fault injection, throttling, quota exhaustion và partial failure để kiểm tra resilience mà không tạo tải hoặc chi phí ngoài kiểm soát.
8. Tích hợp provider tests vào CI/CD theo tầng fast, sandbox integration và scheduled verification; quản lý credential, budget, evidence và flakiness.
9. Đo độ tin cậy adapter bằng contract pass rate, operation success, cleanup success, retry amplification, latency và developer task completion.

## 1. Bối cảnh: adapter chạy tốt trong unit test nhưng thất bại với provider thật

Một IDP có adapter tạo database sandbox. Unit test mock SDK và xác nhận hàm create gọi đúng với tham số mong đợi. Tuy nhiên khi chạy trên môi trường nhà cung cấp, adapter thất bại:

- Role của CI có quyền tạo database nhưng không có quyền gắn network policy.
- Region được chọn không hỗ trợ database engine version mà profile yêu cầu.
- API trả HTTP 202, nhưng adapter coi đó là trạng thái READY thay vì operation đang xử lý.
- Provider trả rate limit theo từng account/region; retry đồng loạt làm tình trạng tệ hơn.
- API list resources có pagination; adapter chỉ đọc trang đầu nên bỏ sót tài nguyên cần cleanup.
- Provider có eventual consistency; resource vừa tạo chưa xuất hiện trong list hoặc describe API.
- Sandbox chỉ có quota nhỏ; một test suite song song tạo quá nhiều VM và làm các test còn lại fail.
- Credential hết hạn giữa quá trình provisioning; create thành công nhưng poll status hoặc cleanup thất bại.
- Resource được tạo một phần: database tồn tại nhưng network binding lỗi.
- Provider trả error code khác nhau cho cùng một tình huống giữa region hoặc API version.
- SDK timeout trước khi nhận response, nhưng provider đã thực hiện thao tác; retry tạo resource thứ hai.
- Delete API trả accepted nhưng resource vẫn tồn tại và tiếp tục tính phí.
- CI chạy trên shared account, test cleanup nhầm resource của team khác.
- Test pass trên emulator nhưng provider thật có semantics khác về IAM, TLS, encryption hoặc consistency.

Đây là khoảng cách giữa **logic adapter được kiểm tra bằng test doubles** và **hành vi của provider thật**. Adapter là nơi chuyển đổi domain intent thành API/provider-specific operations. Nó phải xử lý semantics, quyền, giới hạn và failure modes thực tế của hệ thống bên ngoài.

Trong mô-đun **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP cung cấp self-service API, template, service catalog, resource provisioning và golden path. Adapter có thể kết nối Kubernetes, cloud compute, managed database, object storage, DNS, secrets, identity hoặc observability. Nếu adapter hiểu sai provider behavior, developer sẽ gặp lỗi provisioning, workspace không sẵn sàng, resource mồ côi hoặc thời gian chờ khó giải thích.

> **Nguyên tắc:** test double chứng minh logic của adapter theo giả định đã viết; integration test với provider sandbox kiểm chứng những giả định đó trong môi trường có thật và có giới hạn.

## 2. Provider adapter nằm ở đâu trong kiến trúc IDP?

Adapter là ranh giới giữa domain model của nền tảng và giao thức/API cụ thể của provider.

~~~mermaid
flowchart LR
    Portal["Developer Portal / CLI"] --> API["Self-service API"]
    API --> Domain["Platform domain service"]
    Domain --> Port["Provider port / interface"]
    Port --> Adapter["Provider adapter"]
    Adapter --> SDK["Provider SDK / HTTP API"]
    SDK --> Provider["Cloud / Kubernetes / SaaS provider"]
    Adapter --> Translate["Normalize result and errors"]
    Translate --> Domain
    Domain --> State["Operation state / resource inventory"]
    Provider --> Events["Provider events / callbacks"]
    Events --> Adapter
~~~

### 2.1. Ví dụ domain intent và provider operation

Domain yêu cầu: “Cấp một database sandbox cho component checkout-api, tại region được phê duyệt, có TTL 8 giờ, chỉ workload identity của workspace được kết nối.”

Adapter chuyển intent này thành các bước cụ thể:
- Kiểm tra provider capability và region.
- Chọn engine/version/instance class.
- Tạo database instance hoặc schema.
- Cấu hình subnet/security group/private endpoint.
- Tạo credential hoặc workload identity binding.
- Ghi resource ID và provider operation ID.
- Poll tới khi endpoint sẵn sàng.
- Cập nhật platform resource state.
- Thu hồi resource theo TTL.

Domain không nên phụ thuộc trực tiếp vào tên error code, request object hoặc SDK class của một cloud provider. Adapter cô lập những khác biệt đó.

### 2.2. Adapter contract

Một adapter interface có thể cung cấp:
- create(resourceSpec, idempotencyKey)
- get(operationOrResourceId)
- list(selector, pageToken)
- update(resourceId, patch)
- delete(resourceId, idempotencyKey)
- capabilities(region, resourceType)
- health/checkConnectivity()

Contract cần mô tả behavior và semantics, không chỉ chữ ký hàm:
- Create trả operation ID hay resource ID?
- Khi nào resource được xem là READY?
- Delete accepted khác delete completed thế nào?
- List có consistency/pagination guarantee nào?
- Retry có an toàn không?
- API nào có thể trả partial success?
- Resource ID có unique toàn account hay chỉ trong region?
- Adapter có thể khôi phục state sau process restart không?

### 2.3. Anti-corruption layer

Provider-specific concepts nên được chuyển thành domain types:
- Provider-specific state → platform lifecycle state.
- Provider error → normalized error category.
- Provider resource ID → resource reference có provider, account, region.
- Provider quota → capacity/limit model.
- Provider timestamp → UTC timestamp có nguồn.
- Provider pagination token → cursor opaque trong adapter.

Không ép domain dùng một abstraction quá chung đến mức mất capability cần thiết. Nếu provider có feature không thể biểu diễn bằng common interface, mô hình capability/extension rõ ràng thay vì âm thầm bỏ qua.

## 3. Chọn mức kiểm thử: fake, emulator hay provider thật?

Không phải mọi test đều cần gọi API nhà cung cấp. Chi phí, thời gian, credential và quota khiến integration tests phải được phân tầng.

| Mức | Môi trường | Xác minh tốt | Không chứng minh |
|---|---|---|---|
| **Unit test** | In-memory/mock | Mapping, branching, retry policy logic | SDK/network/provider semantics |
| **Fake adapter** | Implementation đơn giản trong test | Domain behavior, state transitions | Provider API compatibility |
| **SDK stub/mock server** | HTTP fixtures | Serialization, headers, status/error mapping | Provider behavior thật |
| **Emulator/local stack** | Local service giả lập | Một số API/lifecycle flows | IAM, quota, region, consistency thật |
| **Provider sandbox** | Account/project test thật | API semantics, permissions, quotas, lifecycle | Production scale/limits đầy đủ |
| **Production canary** | Production scope có kiểm soát | Behavior trong production configuration | Dùng làm test suite thông thường |

### 3.1. Dùng unit/fake tests cho logic nhanh

Ví dụ:
- Domain spec chuyển thành provider request.
- Error code chuyển thành normalized error.
- Retry chỉ áp dụng cho transient errors.
- State machine không nhảy từ FAILED về READY.
- TTL policy tính expiry đúng.
- Idempotency key được giữ xuyên retries.

Những test này chạy mỗi commit và không tiêu tốn provider quota.

### 3.2. Dùng emulator có chọn lọc

Emulator hữu ích cho:
- API request/response shape.
- Basic resource lifecycle.
- Local development.
- Test harness chạy nhanh.
- Fault scenarios khó tái tạo trên provider thật.

Nhưng emulator thường không phản ánh đầy đủ:
- IAM evaluation.
- Account/organization policy.
- Region availability.
- Quota enforcement.
- Provider-specific eventual consistency.
- Billing/minimum charges.
- Network path và private endpoint.
- SDK behavior khi token refresh hoặc endpoint redirect.

Ghi rõ emulator coverage và provider-specific behaviors chưa được kiểm chứng.

### 3.3. Provider sandbox để kiểm chứng những giả định rủi ro

Chạy test thật cho:
- Credential scope và token refresh.
- API version/SDK compatibility.
- Resource create/get/list/delete.
- IAM và network permissions.
- Quota/rate limit behavior ở mức an toàn.
- Eventual consistency và polling.
- Encryption/TLS/secret binding.
- Cleanup và xác minh resource đã bị thu hồi.
- Provider operation timeout/partial failure.
- Capability differences giữa region hoặc account class.

Không cần chạy toàn bộ matrix trên provider thật mỗi pull request. Chọn critical scenarios cho PR, matrix rộng hơn theo lịch và release candidate.

## 4. Provider capability matrix và environment contract

Môi trường sandbox thường bị giới hạn khác production. Trước khi viết test, cần biết chính xác giới hạn nào đang có và giới hạn nào không được test bằng cách tạo tải.

### 4.1. Capability matrix

| Dimension | Câu hỏi cần trả lời | Test evidence |
|---|---|---|
| Account/project | Test dùng account/project nào? | Account ID alias và owner |
| Region/zone | Resource class có hỗ trợ ở đâu? | Capability query |
| API version | Provider SDK/API version nào? | Version pin và smoke |
| IAM | Role được phép create/list/delete gì? | Positive/negative permission tests |
| Quota | Compute/storage/DB limits là bao nhiêu? | Quota snapshot hoặc approved test budget |
| Rate limit | Request rate/burst được giới hạn thế nào? | Throttling response và Retry-After |
| Network | Public/private endpoint, DNS, egress? | Connectivity/TLS checks |
| Consistency | Create/list/delete có eventual consistency? | Polling observations |
| Resource TTL | Sandbox có tự expire không? | Lease/TTL evidence |
| Billing | Resource nào tính phí và tối thiểu bao lâu? | Cost tags/budget |
| Availability | Maintenance window và service health? | Provider status |
| Cleanup | API nào xóa resource và dependent resources? | Inventory reconciliation |
| Data policy | Test data được phép ở region nào? | Classification and policy checks |

### 4.2. Mô tả môi trường như một contract

Ví dụ manifest giả định:

~~~yaml
apiVersion: platform.example/v1
kind: ProviderTestEnvironment
metadata:
  name: cloud-sandbox-dev
spec:
  provider: example-cloud
  accountRef: secret://test-accounts/idp-sandbox
  regions:
    - dev-region-a
  allowedResourceTypes:
    - small-vm
    - sandbox-database
    - private-bucket
  limits:
    maxConcurrentRuns: 3
    maxVmPerRun: 1
    maxDatabasePerRun: 1
    maxLifetimeMinutes: 90
  network:
    publicIngress: false
    privateEgressProfile: integration-test
  cleanup:
    ttlMinutes: 90
    requireOwnerTag: true
    verifyDelete: true
  cost:
    budgetRef: idp-provider-test-monthly
    alertAtPercent: 70
~~~

Đây là schema minh họa do tổ chức tự thiết kế. Account reference phải được resolve qua secret broker/identity system, không ghi credential trực tiếp. Giới hạn phải phản ánh quota thật và được owner sandbox phê duyệt.

### 4.3. Phân biệt quota, capacity và test budget

- **Quota:** giới hạn account/project được phép dùng.
- **Capacity:** provider còn khả năng cấp resource ở region/zone hay không.
- **Rate limit:** tốc độ request API.
- **Test budget:** mức chi phí được phép tiêu cho suite.
- **Concurrency limit:** số test run được phép chạy đồng thời.

Một request có thể còn quota nhưng region hết capacity; hoặc còn capacity nhưng vượt rate limit. Error mapping phải phân biệt các tình huống này.

## 5. Thiết kế test harness cho provider sandbox

### 5.1. Test run có identity riêng

Mỗi run cần:
- testRunId duy nhất.
- owner/team và CI workflow identity.
- provider account/project scope.
- region.
- template/adapter build revision.
- resource tag/label chuẩn.
- TTL/lease expiry.
- cost center/budget tag.
- correlation ID.
- cleanup manifest.

Không dùng tag đơn giản như `test=true` làm điều kiện xóa duy nhất. Một test run cần namespace hoặc owner marker đủ duy nhất để chỉ xóa tài nguyên của chính nó.

### 5.2. Harness lifecycle

~~~mermaid
flowchart TD
    Start["Start test run"] --> Check["Validate sandbox, budget, quota and identity"]
    Check --> Lease["Acquire test lease / concurrency slot"]
    Lease --> Create["Create tagged resources"]
    Create --> Wait["Poll provider operation to ready"]
    Wait --> Verify["Run integration assertions"]
    Verify --> Fault["Run approved failure scenarios"]
    Fault --> Delete["Delete owned resources"]
    Delete --> Reconcile["List and verify cleanup"]
    Reconcile --> Report["Publish evidence and release lease"]
    Report --> End["End"]
~~~

Nếu test process bị kill hoặc runner mất kết nối, TTL janitor phải có thể tìm và dọn tài nguyên quá hạn. Cleanup trong finally/teardown là cần thiết nhưng không đủ; cần cơ chế reconcile độc lập.

### 5.3. Test lease

Lease bảo vệ sandbox khỏi nhiều suite tranh nhau quota:
1. Request lease với testRunId và resource profile.
2. Sandbox controller kiểm tra concurrency/quota/budget.
3. Cấp lease có expiry.
4. Test tạo tài nguyên trong lease scope.
5. Gia hạn lease nếu test còn hoạt động và policy cho phép.
6. Release lease khi cleanup hoàn tất.
7. Janitor thu hồi lease quá hạn và cảnh báo nếu còn resource.

Lease phải có owner và giới hạn thời gian. Không cho test giữ quota vô thời hạn vì runner bị treo.

### 5.4. Test setup và teardown idempotent

Setup chạy lại không nên tạo resource trùng nếu lần trước đã thành công một phần. Teardown chạy nhiều lần phải an toàn: resource đã xóa thì coi là hoàn tất theo contract; resource không thuộc run thì từ chối; resource còn dependent resource thì xử lý theo dependency graph.

## 6. Credential, authentication và authorization

### 6.1. Không dùng long-lived admin key

Provider integration tests nên dùng:
- Workload identity/OIDC federation khi hỗ trợ.
- Short-lived role/session credentials.
- Scope giới hạn vào sandbox project/account.
- Permission tối thiểu cho loại resource test.
- Credential rotation/refresh được kiểm thử.
- Secret broker thay vì file secret trong repo.
- Audit trail theo CI identity và testRunId.

Không đưa access token, private key hoặc connection string vào test report, environment dump hay command log.

### 6.2. Authentication tests

Kiểm tra:
- Credential hợp lệ được chấp nhận.
- Credential hết hạn được refresh hoặc trả lỗi rõ.
- Credential sai signature/audience bị từ chối.
- Clock skew được xử lý theo policy.
- Token refresh không làm mất request context.
- Retry sau auth refresh không tạo duplicate operation.

### 6.3. Authorization tests

| Principal | Hành động | Kết quả |
|---|---|---|
| Test role | Create resource được phép trong sandbox | Allow |
| Test role | Create resource production | Deny |
| Test role | List resource ngoài account scope | Deny |
| Cleanup identity | Delete resource có tag/owner đúng run | Allow |
| Cleanup identity | Delete resource của run khác | Deny |
| Read-only identity | Describe resource | Allow |
| Read-only identity | Modify/delete resource | Deny |
| Expired identity | Tạo resource mới | Deny |

### 6.4. Kiểm tra least privilege bằng negative tests

Chỉ test các thao tác được phép là chưa đủ. Cần xác minh adapter không cần quyền rộng hơn:
- Không cần account administrator để tạo sandbox resource.
- Không thể xóa resource không thuộc test run.
- Không thể đọc secret ngoài scope.
- Không thể mở public ingress khi policy cấm.
- Không thể thay đổi organization-level policy.

Negative authorization tests nên dùng resource test có kiểm soát và không gây side effect ngoài sandbox.

## 7. Network, region và endpoint constraints

Provider sandbox có thể nằm trong VPC/VNet hoặc cluster network riêng. Adapter cần xử lý:
- DNS resolution và private endpoint.
- TLS certificate chain và hostname verification.
- Proxy/egress gateway.
- IPv4/IPv6 nếu provider hỗ trợ.
- Region/zone restrictions.
- Service endpoint differences.
- Network policy và security group.
- Timeout khác nhau giữa control plane và data plane.

### 7.1. Phân biệt control plane và data plane

API control plane có thể trả “database READY”, nhưng client chưa kết nối được data endpoint do DNS, routing, security group hoặc credential binding chưa hoàn tất.

Test nên có các bước riêng:
1. Provider operation completed.
2. Resource describe cho thấy expected state.
3. Endpoint/hostname được trả về.
4. DNS/TLS connectivity thành công từ đúng network.
5. Authentication vào resource thành công.
6. Smoke query/action được phép chạy.

Không đánh dấu adapter success chỉ vì create API trả 2xx.

### 7.2. Region capability

Không hardcode region list trong nhiều nơi. Adapter nên lấy capability từ config/versioned policy hoặc provider discovery API, rồi validate request. Test matrix cần cover:
- Region supported.
- Region không hỗ trợ resource type.
- Region bị cấm bởi data policy.
- Region hết capacity.
- Endpoint/credential khác theo region.

Nếu sandbox chỉ có một region, ghi rõ test không bao phủ behavior của region khác.

## 8. Quota, rate limit và concurrency

### 8.1. Quota-aware tests

Quota tests không nên tiêu thụ toàn bộ quota thật của sandbox. Có thể:
- Dùng quota simulator/fake cho boundary logic.
- Dùng provider sandbox quota nhỏ được cấp riêng.
- Tạo request ngay dưới giới hạn.
- Xác minh request vượt giới hạn bị từ chối.
- Kiểm tra quota reservation được giải phóng khi provisioning fail.
- Đối chiếu quota usage sau cleanup.

Không cố tình exhaust account-wide quota dùng chung hoặc production quota.

### 8.2. Rate limiting

Adapter nên xử lý:
- HTTP 429 hoặc provider-specific throttling code.
- Retry-After header hoặc retry hint.
- Exponential backoff với jitter.
- Maximum attempts và total deadline.
- Concurrency cap.
- Retry budget để tránh khuếch đại tải.
- Circuit breaker khi provider liên tục lỗi.

Test có thể dùng mock server để tạo chuỗi 429/503 và chỉ dùng sandbox thật cho một throttling smoke được phê duyệt.

### 8.3. Retry amplification

Nếu mỗi request retry 5 lần và nhiều worker cùng retry, provider có thể nhận tải gấp nhiều lần. Đo:
- Số API calls trên một logical operation.
- Retry count và delay.
- Tỷ lệ thành công sau retry.
- Operation duplicate count.
- Time spent throttled.
- Provider quota/rate limit signals.

Retry chỉ áp dụng lỗi transient và thao tác idempotent hoặc có idempotency key. Không retry validation error, permission denied hoặc unsupported region.

### 8.4. Concurrent operations

Kiểm tra:
- Nhiều create dưới concurrency cap.
- Request vượt concurrency cap nhận queue/429 theo contract.
- Hai request cùng idempotency key.
- Create và delete đồng thời.
- Quota reservation race.
- Một test run không thể cleanup tài nguyên run khác.

## 9. Asynchronous operations và eventual consistency

Nhiều provider API xử lý create/delete bất đồng bộ.

### 9.1. State mapping

Provider có thể trả trạng thái:
- ACCEPTED / PENDING
- CREATING / PROVISIONING
- ACTIVE / AVAILABLE
- UPDATING
- DELETING
- FAILED
- UNKNOWN

Adapter ánh xạ sang platform states như REQUESTED, PROVISIONING, READY, DELETING, FAILED, UNKNOWN. Mapping phải có policy cho state mới chưa biết; không mặc định UNKNOWN là READY.

### 9.2. Polling contract

Test polling:
- Tần suất ban đầu và backoff.
- Deadline tổng.
- Retry transient describe errors.
- Terminal state detection.
- Operation ID persistence.
- Resume polling sau adapter restart.
- Cancellation semantics.
- Correlation ID trong logs.
- Timeout mapping nếu provider không hoàn tất.

### 9.3. Eventual consistency

Sau create, resource có thể chưa xuất hiện ngay trong list API. Sau delete, resource có thể còn hiển thị trong vài phút. Test nên:
- Dùng bounded polling thay sleep cố định dài.
- Xác định consistency deadline từ provider documentation/contract.
- Phân biệt NOT_FOUND tạm thời với permanent.
- Không tạo resource thứ hai chỉ vì list chưa thấy resource đầu tiên.
- Reconcile bằng operation/resource ID thay vì dựa duy nhất vào list.

### 9.4. Unknown states

Nếu provider thêm state mới:
- Adapter log/metric state chưa biết.
- Không thực hiện side effect nguy hiểm.
- Giữ operation ở trạng thái non-terminal/UNKNOWN theo policy.
- Có alert/diagnostic.
- Contract test fixture cho unknown value.
- Nâng adapter sau khi xác minh semantics.

## 10. Error mapping và partial failure

### 10.1. Chuẩn hóa error categories

| Provider failure | Domain category | Adapter behavior |
|---|---|---|
| Invalid parameter | Validation | Không retry, chỉ rõ field/rule |
| Permission denied | Authorization | Không retry, báo scope/owner |
| Quota exceeded | Quota | Không retry ngay; giải phóng/reschedule |
| Rate limited | Throttled | Backoff/jitter trong deadline |
| Capacity unavailable | Capacity | Queue hoặc chọn option được phép |
| Resource not found | NotFound | Xét consistency và lifecycle |
| Conflict/already exists | Conflict | Get/reconcile hoặc idempotent handling |
| Timeout/network reset | Transient | Retry có điều kiện, giữ idempotency |
| Provider unavailable | DependencyUnavailable | Circuit breaker/backoff |
| Unsupported region/feature | Capability | Không retry; đề xuất option hợp lệ |
| Partial operation | PartialFailure | Reconcile và compensating action |

Không chuyển mọi provider error thành HTTP 500. Domain error giúp portal/CLI hiển thị remediation và giúp platform metrics phân loại nguyên nhân.

### 10.2. Partial success

Một workflow có thể tạo database thành công nhưng fail network binding. Adapter/orchestrator cần:
- Ghi lại resource ID đã tạo.
- Phân biệt step completed/failed.
- Retry step idempotent nếu có thể.
- Thực hiện compensation khi policy yêu cầu.
- Giữ lại tài nguyên nếu xóa sẽ gây mất dữ liệu.
- Ghi operation state và cleanup obligation.
- Không báo READY khi dependency chưa hoàn tất.

### 10.3. Mapping provider error không làm mất thông tin cần chẩn đoán

Giữ provider request ID, error category, sanitized provider code, region, operation ID và correlation ID. Không lưu raw credential, request body nhạy cảm hoặc stack trace có secret.

## 11. Kiểm thử adapter theo resource lifecycle

Mỗi resource type có lifecycle và dependency riêng. Test phải bao phủ vòng đời, không chỉ create.

| Operation | Assertions chính |
|---|---|
| Discover capabilities | Region/type/version được báo đúng |
| Create | Resource/operation ID, tags, policy và state |
| Describe/Get | Mapping fields, unknown state, permissions |
| List | Pagination, filters, ordering semantics |
| Update/Resize | Allowed transition, idempotency, drift |
| Suspend/Resume | State, endpoint availability, data retention |
| Delete | Accepted/completed, dependency order, cleanup |
| Reconcile | Provider inventory so với platform inventory |
| Expire/TTL | Lease expiry và cleanup |
| Recover | Adapter restart và operation resume |

### 11.1. Tags/labels là cơ sở ownership

Mỗi resource do test tạo nên có:
- platform-test-run-id.
- platform-owner.
- platform-component.
- platform-resource-id.
- created-at.
- expires-at.
- cost-center hoặc test-budget tag nếu provider hỗ trợ.

Tag phải tuân theo naming/length constraints của provider. Nếu provider không hỗ trợ tag cho resource type đó, lưu mapping trong inventory có độ bền tương đương.

### 11.2. Pagination tests

List API có thể dùng nextToken, continuation token hoặc page number. Test:
- Nhiều trang.
- Trang rỗng giữa các trang nếu provider cho phép.
- Token hết hạn.
- Token lỗi.
- Resource thay đổi trong lúc pagination.
- Filter/region/account scope.
- Duplicate item giữa pages.

Cleanup phải duyệt hết pagination hoặc dùng direct resource IDs đã lưu. Không chỉ lấy trang đầu rồi kết luận đã xóa hết.

### 11.3. Delete verification

Delete accepted không phải cleanup complete. Test cần xác minh:
- Resource không còn active.
- Dependent resources được xử lý.
- Credentials/access path bị thu hồi khi cần.
- Inventory platform cập nhật.
- Billing/resource usage dừng theo semantics provider.
- Eventual consistency deadline được tôn trọng.

Nếu provider giữ snapshot/backup theo retention, phân biệt retained data với resource live; không xóa retention hợp lệ để làm test pass.

## 12. Provider SDK/API compatibility

SDK là một dependency có version và có thể thay đổi serialization, retry, default timeout hoặc error classes.

Kiểm tra:
- SDK version pin.
- API version được gọi.
- TLS/HTTP transport configuration.
- Retry middleware và default attempts.
- Timeout/connect timeout/read timeout.
- Pagination helpers.
- Credential provider chain.
- Region/endpoint resolution.
- Serialization/deserialization.
- Breaking changes khi nâng SDK.

Không để SDK retry ngầm cộng thêm với retry loop của adapter mà không tính tổng attempts. Nếu SDK có auto-pagination, xác minh behavior và giới hạn page count. Với SDK upgrade, chạy provider sandbox smoke trước khi promote adapter version.

## 13. Fault injection trong giới hạn an toàn

Fault injection giúp kiểm tra resilience, nhưng provider sandbox có quota/cost thật. Ưu tiên mô phỏng lỗi ở adapter boundary và chỉ chạy failure scenarios thật khi có phê duyệt, scope và cleanup.

### 13.1. Fault scenarios

- DNS lookup failure.
- TCP connect timeout.
- TLS handshake/certificate failure.
- HTTP 429 throttling.
- HTTP 500/502/503.
- Response body malformed.
- Connection reset sau khi provider đã nhận request.
- Credential expiry.
- Permission denied.
- Resource not found trong consistency window.
- Provider operation stuck/pending.
- Delete partial failure.
- Pagination token invalid.
- Event duplicate/out-of-order.

### 13.2. Fault injection layers

| Layer | Công cụ/phương pháp | Rủi ro |
|---|---|---|
| Unit | Stub/exception injection | Thấp |
| HTTP client | Mock server/proxy fault rules | Thấp-trung bình |
| Emulator | Delay/failure controls | Thấp-trung bình |
| Sandbox provider | Approved quota/rate/permission scenarios | Có cost và side effect |
| Production | Controlled canary/chaos experiment | Rủi ro cao, approval riêng |

### 13.3. Retry and timeout budget

Một logical operation nên có total deadline. Ví dụ:
- Connect timeout: ngắn.
- Request timeout: phù hợp API.
- Backoff: exponential + jitter.
- Max attempts: giới hạn.
- Poll deadline: dựa operation SLO.
- Cleanup deadline: riêng, có escalation.

Không nhân timeout và retry lồng nhau không giới hạn. Tổng thời gian phải nằm trong request/job deadline của platform.

## 14. Test isolation, resource ownership và cleanup

### 14.1. Resource naming

Dùng tên có testRunId rút gọn và random suffix nếu provider yêu cầu unique. Tránh dùng tên cố định như integration-test-db vì nhiều CI jobs sẽ tranh chấp.

Tên phải:
- Hợp lệ theo provider.
- Không chứa PII.
- Không vượt length.
- Không tiết lộ branch/repo nhạy cảm.
- Dễ map về run manifest.

### 14.2. Cleanup strategy nhiều lớp

1. Teardown trong test suite.
2. Cleanup job sau CI job.
3. TTL/lease trên resource khi provider hỗ trợ.
4. Scheduled janitor quét resource quá hạn theo tag/owner.
5. Reconciliation report cho resource mồ côi.
6. Manual runbook có approval cho trường hợp không thể tự dọn.

Không dựa duy nhất vào process exit/finally vì runner có thể bị kill hoặc network mất.

### 14.3. Cleanup authorization

Cleanup identity chỉ nên xóa:
- Resource do test run sở hữu.
- Resource có ID đã lưu trong manifest.
- Resource không có retention/hold.
- Resource không còn consumer hợp lệ.

Trước khi delete, xác minh account, region, owner và resource ID. Không xóa bằng prefix name hoặc wildcard nếu chưa xác minh tập kết quả.

### 14.4. Cleanup failure là test failure

Bài test chức năng có thể pass nhưng resource vẫn tồn tại và tạo cost. Report nên có hai kết quả:
- Functional assertions: PASS/FAIL.
- Cleanup/reconciliation: PASS/FAIL.

## 15. Test matrix cho adapter và provider capability

Một adapter có thể hỗ trợ nhiều provider, region, resource class và API version. Test matrix cần phản ánh **những tổ hợp thực sự được cam kết hỗ trợ**.

### 15.1. Ma trận chiều kiểm thử

| Chiều | Ví dụ giá trị | Mục đích |
|---|---|---|
| Provider | Cloud A, Cloud B, Kubernetes | Kiểm tra adapter implementation |
| Account class | Sandbox, shared integration | Khác biệt policy/quota |
| Region | Region được phép, không được phép | Capability và policy |
| Resource type | VM nhỏ, DB sandbox, bucket | Lifecycle theo resource |
| API/SDK version | Current, candidate | Compatibility |
| Identity | Valid, expired, read-only, restricted | AuthN/AuthZ |
| Network | Private endpoint, proxy, DNS failure | Connectivity |
| Operation | Create, get, list, update, delete | CRUD/lifecycle |
| Failure | 429, 5xx, timeout, partial success | Resilience |
| Concurrency | Single, bounded parallel, quota edge | Race/fairness |
| Consistency | Immediate, delayed visibility | Poll/reconcile |
| Cleanup | Success, timeout, partial failure | Resource hygiene |

### 15.2. Chọn test theo risk

Không cần full Cartesian product cho mọi chiều. Dùng:
- Smoke matrix cho một happy path mỗi provider/resource class.
- Pairwise cho tương tác region, identity, resource type và operation.
- Risk-based cho quota, IAM, destructive actions và data retention.
- Negative matrix cho permission denied, unsupported capability và invalid input.
- Release matrix cho SDK/API version candidate.
- Nightly matrix cho eventual consistency và bounded concurrency.

Những tương tác critical cần explicit scenario. Pairwise không bảo đảm phát hiện lỗi chỉ xuất hiện khi nhiều điều kiện cùng xảy ra.

### 15.3. Capability-driven test selection

Adapter có thể expose capability descriptor:
- Supported resource types.
- Supported regions.
- Supported API operations.
- Max size/class.
- Encryption modes.
- Network modes.
- Async/sync operation behavior.
- Idempotency support.
- Tag/label support.
- Delete/retention semantics.

Test harness đọc capability và chỉ chạy scenario tương ứng. Nếu một capability được tuyên bố hỗ trợ nhưng test không chạy được, đó là lỗi contract hoặc môi trường. Nếu capability không được hỗ trợ, adapter phải trả UnsupportedCapability có giải thích.

### 15.4. Không bỏ qua provider-specific behavior

Common interface giúp domain đơn giản, nhưng không được che giấu khác biệt quan trọng. Ví dụ provider A hỗ trợ atomic resize, provider B cần recreate resource; provider A trả delete completed đồng bộ, provider B cần poll. Capability matrix và test evidence phải nêu khác biệt này.

## 16. CI/CD cho provider integration tests

### 16.1. Pipeline theo tầng

~~~mermaid
flowchart TD
    PR["Adapter pull request"] --> Unit["Unit + fake adapter tests"]
    Unit --> Contract["SDK stub / HTTP contract tests"]
    Contract --> Static["Policy and config validation"]
    Static --> Sandbox["Provider sandbox smoke"]
    Sandbox --> Lifecycle["Create / describe / delete lifecycle"]
    Lifecycle --> Evidence["Collect logs, IDs, cost and cleanup evidence"]
    Evidence --> Gate["Compatibility and cleanup gates"]
    Gate --> Merge["Merge / release candidate"]
    Merge --> Nightly["Nightly matrix and resilience scenarios"]
~~~

### 16.2. Tần suất đề xuất

| Test suite | Tần suất | Lý do |
|---|---|---|
| Unit/fake | Mỗi commit/PR | Nhanh, không phụ thuộc provider |
| SDK serialization/stub | Mỗi PR | Bắt lỗi request/response mapping |
| Provider smoke | PR quan trọng hoặc pre-merge có giới hạn | Kiểm chứng API thật |
| Full lifecycle | Nightly hoặc release candidate | Có chi phí và thời gian |
| Region/capability matrix | Nightly/weekly | Coverage rộng |
| Quota/concurrency | Scheduled với quota dành riêng | Tránh ảnh hưởng suite khác |
| Credential rotation/expiry | Scheduled | Kiểm chứng lifecycle identity |
| SDK upgrade | Release candidate | Phát hiện behavior change |
| Cleanup reconciliation | Sau mỗi run và scheduled | Tìm resource mồ côi |

### 16.3. PR gate và môi trường không ổn định

Provider sandbox có thể maintenance hoặc quota tạm thời cạn. Gate cần phân biệt:
- Adapter defect.
- Sandbox outage.
- Quota/capacity issue.
- Credential/policy misconfiguration.
- Test harness failure.

Không biến mọi sandbox outage thành adapter failure, nhưng cũng không tự động bỏ qua mọi lỗi. Có thể dùng required fast checks và một provider smoke có retry/triage rõ; release candidate phải có evidence provider test gần nhất trong thời hạn quy định.

### 16.4. Không để CI concurrency vượt quota

Dùng concurrency group hoặc lease controller theo provider account/region. Giới hạn số run đồng thời và tổng resource budget. Nếu không lấy được lease, queue test thay vì cùng tạo resource rồi fail vì quota.

### 16.5. CI identity và secrets

- Dùng workload identity/OIDC khi provider hỗ trợ.
- Tách role của PR, nightly, cleanup và release.
- Không cấp production permission cho provider test.
- Không in credential vào debug logs.
- Không đưa secret vào generated artifact.
- Ghi principal/role alias và testRunId trong evidence.
- Rotation phải có owner và quy trình khẩn cấp.

## 17. Cost guardrails và kiểm soát tác động sandbox

Integration test có thể tạo resource tính phí. Chi phí cần được xem là một phần của test design.

### 17.1. Các nguồn chi phí

| Resource/meter | Rủi ro chi phí |
|---|---|
| VM/compute | Instance còn chạy sau test |
| Managed database | Minimum billing period, storage và backup |
| Block/object storage | Volume, snapshot, orphaned objects |
| NAT/egress | Data transfer và gateway hourly cost |
| Load balancer/IP | Resource tồn tại sau delete workflow |
| Logs/metrics | Ingest và retention từ test noise |
| Managed Kubernetes | Cluster/node/control plane |
| Secrets/KMS | Request, key và rotation operations |
| Provider API | Rate/operation charges tùy dịch vụ |

### 17.2. Budget và cost attribution

Mỗi resource test nên có owner, testRunId, cost center/budget tag, createdAt, expiresAt, provider account và region. Dashboard cần tổng hợp chi phí theo suite, adapter, resource type và test run.

Nếu provider không hỗ trợ tag cho mọi resource, lưu mapping trong test inventory. Không để resource thiếu owner bị chia đều hoặc biến mất khỏi cost report.

### 17.3. Guardrails

- Max resources per run.
- Max concurrent runs per account/region.
- Max test duration.
- Max lifetime/TTL.
- Budget alert và hard stop.
- Resource type allowlist.
- Region allowlist.
- Egress/network restrictions.
- Cleanup verification.
- Manual approval cho scenario đặc biệt.

Budget alert có thể trễ; quota và lease là cơ chế giới hạn runtime. Không dựa duy nhất vào hóa đơn để dừng test.

### 17.4. Tối ưu chi phí mà vẫn giữ coverage

- Unit/fake tests bao phủ logic rộng.
- Dùng một resource sandbox cho nhiều assertion tuần tự nếu state reset an toàn.
- Reuse ephemeral environment trong một test run có lease, nhưng không share mutable data giữa test runs.
- Chỉ chạy expensive scenario khi adapter/resource semantics thay đổi.
- Chạy region matrix theo lịch.
- Dùng TTL và janitor.
- Theo dõi cost per successful provider test.

Không reuse resource đã hết hạn hoặc không rõ owner chỉ để tiết kiệm chi phí.

## 18. Evidence, logs và observability cho provider tests

Một test result chỉ hữu ích khi có thể giải thích và tái tạo.

### 18.1. Test evidence tối thiểu

Mỗi run lưu:
- TestRunId và CI workflow/run URL.
- Adapter source revision.
- SDK/API version.
- Provider/account alias và region.
- Capability snapshot.
- Principal/role alias.
- Resource IDs và operation IDs.
- Test scenario/fixture.
- Start/end timestamps.
- Provider request IDs.
- Normalized error category.
- Retry attempts/delays.
- Functional assertions.
- Cleanup/reconciliation result.
- Cost estimate hoặc budget meter nếu có.

Không lưu access token, secret, private key, raw credential response hoặc payload có PII.

### 18.2. Structured logs

Một log event có thể gồm:
~~~json
{
  "timestamp": "2026-12-01T10:15:00Z",
  "testRunId": "run-7f32",
  "adapter": "database-provider",
  "operation": "CreateDatabase",
  "provider": "example-cloud",
  "region": "dev-region-a",
  "resourceRef": "sandbox-db-123",
  "providerRequestId": "req-provider-891",
  "attempt": 2,
  "durationMs": 820,
  "result": "THROTTLED",
  "errorCategory": "RATE_LIMITED"
}
~~~

Đây là record minh họa. Resource IDs có thể nhạy cảm theo môi trường; áp dụng access controls và retention.

### 18.3. Correlation

Giữ correlation chain:
- Developer request ID.
- Platform operation ID.
- Adapter request ID.
- Provider request ID.
- TestRunId.
- Resource ID.

Khi create timeout, correlation giúp xác định provider đã tạo resource hay chưa. Không có chain này dễ dẫn đến retry tạo duplicate hoặc cleanup nhầm.

### 18.4. Dashboard và alert

Theo dõi:
- Success rate theo operation/provider/region.
- P50/P95 operation latency.
- 429/5xx/timeout rates.
- Retry attempts per logical operation.
- Unknown provider states.
- Partial failures.
- Orphaned resources và cleanup age.
- Quota/capacity denials.
- Test cost theo adapter/suite.
- Sandbox lease utilization.

Alert khi cleanup thất bại, resource quá TTL, error rate tăng sau SDK upgrade, credential sắp hết hạn, hoặc provider smoke không có evidence trong release window. Alert cần owner và runbook.

## 19. Test resilience và recovery sau process restart

Adapter không phải lúc nào cũng chạy liên tục. Pod/worker có thể restart giữa operation. Test cần xác minh trạng thái được lưu bền vững và có thể tiếp tục.

### 19.1. Restart scenarios

- Provider đã nhận create, adapter chưa lưu response.
- Operation ID đã lưu, worker restart trước lần poll kế tiếp.
- Resource tạo xong nhưng platform state chưa cập nhật.
- Delete accepted nhưng adapter restart trước cleanup verification.
- Credential refresh thất bại giữa poll.
- Event callback đến khi consumer đang restart.

### 19.2. Recovery behavior

1. Persist operation intent trước side effect nếu kiến trúc yêu cầu.
2. Dùng idempotency key ổn định qua retries.
3. Lưu provider operation/resource IDs ngay khi có.
4. Khi không rõ create đã thành công chưa, reconcile bằng idempotency key/provider metadata.
5. Tiếp tục polling theo deadline.
6. Không tạo resource mới chỉ vì response trước bị timeout.
7. Ghi operation state và cleanup obligation.
8. Cho phép operator truy vết và remediation.

### 19.3. Exactly-once không phải giả định

Network và provider APIs thường không cho guarantee exactly-once end-to-end. Thiết kế theo at-least-once delivery và idempotent side effects khi phù hợp; dùng deduplication, idempotency key, durable state và reconciliation.

## 20. Contract của provider adapter và compatibility testing

### 20.1. Shared adapter contract suite

Một contract suite chung có thể chạy trên từng adapter:
- Create valid spec.
- Reject invalid spec.
- Get created resource.
- List với pagination.
- Update supported property.
- Delete resource.
- Verify deleted state.
- Map provider error.
- Respect idempotency.
- Preserve ownership tags.
- Enforce timeout and retry budget.
- Report capability.

Mỗi provider có extension tests cho behavior riêng. Không ép adapter giả lập capability mà provider không hỗ trợ.

### 20.2. Golden fixtures cho provider responses

Lưu response fixtures đã sanitize:
- Create accepted.
- Resource ready.
- Resource pending.
- Resource failed.
- Quota exceeded.
- Throttled.
- Permission denied.
- Not found.
- Unknown enum/state.
- Partial operation.

Fixture cần version/API source và sanitized fields. Không lấy fixture từ production nếu chứa account IDs, user data hoặc secret.

### 20.3. SDK/API upgrade

Khi nâng SDK:
1. Review release notes và breaking changes.
2. Chạy unit/stub tests.
3. Diff serialized requests/responses.
4. Chạy provider smoke.
5. Chạy lifecycle và error mapping.
6. Kiểm tra retry defaults/timeouts.
7. So sánh operation latency và retry count.
8. Promote theo canary hoặc staged rollout.

## 21. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ mock SDK | Bỏ qua IAM, quota, consistency thật | Provider sandbox tests |
| Dùng admin credential | Test pass nhưng production role thiếu quyền | Least-privilege role |
| Chạy full suite song song | Vượt quota và tranh resource | Lease/concurrency cap |
| Retry mọi lỗi | Throttling và duplicate resource | Error taxonomy + idempotency |
| Coi HTTP 202 là READY | Developer dùng resource chưa sẵn sàng | Poll state và data-plane smoke |
| Chỉ lấy trang đầu khi list | Bỏ sót resource, cleanup thiếu | Pagination contract tests |
| Chỉ cleanup trong finally | Runner chết để lại resource | TTL janitor và reconciliation |
| Xóa theo tên prefix | Xóa nhầm resource khác | Exact IDs + ownership verification |
| Dùng emulator làm bằng chứng duy nhất | Bỏ sót IAM/region/provider semantics | Nêu coverage và sandbox evidence |
| Không ghi provider request ID | Khó điều tra timeout/duplicate | Correlation chain |
| Test quota bằng cách exhaust account | Ảnh hưởng team khác và cost | Dedicated quota hoặc simulator |
| Không test restart/recovery | Operation mồ côi sau worker restart | Durable operation/reconciliation tests |

## 22. KPI đo chất lượng adapter

| KPI | Định nghĩa gợi ý | Ý nghĩa |
|---|---|---|
| **Provider smoke pass rate** | Provider smoke scenarios pass / scenarios được chạy | Adapter tương thích cơ bản |
| **Operation success rate** | Logical provider operations thành công / operations hợp lệ | Reliability |
| **Create-to-ready latency P50/P95** | Từ create request đến data-plane ready | Provisioning experience |
| **Retry amplification** | Provider API attempts / logical operations | Retry có gây tải dư? |
| **Throttling rate** | Requests bị throttle / provider API requests | Rate limit/capacity pressure |
| **Quota denial rate** | Operations bị quota reject / valid requests | Sandbox sizing/quota |
| **Unknown state rate** | Provider states chưa được mapping / states quan sát | Contract drift |
| **Partial failure rate** | Operations chỉ hoàn tất một phần / tổng operations | Orchestration resilience |
| **Cleanup success rate** | Resources được xác minh cleanup / resources phải cleanup | Resource hygiene |
| **Orphaned resource age** | Thời gian resource không owner/lease tồn tại | Cost/risk exposure |
| **Credential refresh success** | Refresh thành công / refresh attempts | Identity reliability |
| **Cost per successful integration run** | Sandbox cost / successful provider test runs | Test efficiency |
| **Provider test flakiness** | Scenario không ổn định cùng input / scenario executions | Test reliability |
| **Developer task completion** | Provisioning workflows hoàn tất / workflows được thử | Giá trị adapter với DX |

### 22.1. Ví dụ retry amplification

Trong một test window:
- 100 logical operations.
- Adapter gửi 145 provider API attempts do polling và retry.

~~~text
API attempts per logical operation = 145 / 100 = 1.45
Retry/poll overhead = 45 extra attempts
~~~

Ví dụ này gộp polling và retries để minh họa. Dashboard thực tế nên tách polling attempts khỏi retry attempts; polling bình thường không phải retry amplification.

### 22.2. Đọc KPI cùng context

Phân nhóm theo provider, region, operation type, SDK version, account class, resource size và test suite. Success rate có thể giảm vì sandbox outage chứ không phải adapter regression. Cleanup rate cao nhưng delete mất hàng giờ vẫn có thể tạo cost; cần xem cleanup latency và orphan age.

## 23. Runbook xử lý lỗi provider integration

### 23.1. Create timeout nhưng không rõ resource đã được tạo chưa

1. Lấy testRunId, idempotency key, platform operation ID và provider request ID.
2. Tra provider operation/resource inventory trong đúng account/region.
3. Tìm resource theo exact tag/metadata và idempotency reference nếu provider hỗ trợ.
4. Nếu đã tạo, reconcile platform state và tiếp tục poll.
5. Nếu chưa tạo và retry an toàn, dùng cùng idempotency key.
6. Nếu không xác định được, dừng retry tự động và đưa operation vào reconciliation queue.
7. Sau khi xác định ownership, cleanup resource thừa nếu có.

Không gửi create mới với key khác chỉ vì request trước timeout.

### 23.2. 429 hoặc throttling tăng

1. Xác định API, account, region và operation gây throttle.
2. Kiểm tra Retry-After/provider error metadata.
3. Xem concurrency, polling interval và retry amplification.
4. Giảm concurrency hoặc queue theo provider budget.
5. Dùng backoff+jitter và tổng deadline.
6. Không retry lỗi validation/authorization.
7. Theo dõi rate sau thay đổi.

### 23.3. Quota exceeded

1. Xác định quota dimension và account/region scope.
2. Phân biệt quota với capacity.
3. Kiểm tra resources đang active và leases chưa release.
4. Chạy reconciliation cho resource mồ côi.
5. Giải phóng tài nguyên thuộc test run đã hết hạn.
6. Nếu cần tăng quota, request qua owner/provider process.
7. Điều chỉnh test concurrency/budget sau khi được duyệt.

Không xóa tài nguyên của team khác để tạo chỗ trống.

### 23.4. Create thành công nhưng data endpoint không kết nối được

1. Xác minh provider operation state và resource describe.
2. Kiểm tra endpoint/port được trả.
3. Kiểm tra DNS, route, security group/network policy.
4. Kiểm tra TLS hostname/certificate.
5. Xác minh workload identity/credential binding.
6. Chạy smoke query/action với quyền tối thiểu.
7. Phân loại control-plane ready và data-plane ready riêng.
8. Cleanup hoặc giữ resource theo runbook nếu lỗi không phục hồi.

### 23.5. Cleanup không hoàn tất

1. Xác minh exact resource IDs và testRunId.
2. Kiểm tra dependent resources và retention.
3. Kiểm tra permission của cleanup identity.
4. Poll delete operation theo bounded deadline.
5. Reconcile provider inventory.
6. Escalate nếu resource vẫn billable/quá TTL.
7. Ghi incident và sửa janitor/adapter nếu lỗi lặp lại.

### 23.6. Sandbox outage

1. Kiểm tra provider status và health endpoint.
2. Xác minh credential/network từ runner.
3. Chạy smoke read-only trước.
4. Tạm dừng expensive/destructive tests.
5. Đánh dấu suite là environment blocked, không quy kết adapter khi chưa có bằng chứng.
6. Chạy lại sau khi provider phục hồi theo retry window.
7. Lưu outage interval vào test evidence.

## 24. Lộ trình triển khai provider adapter testing

1. **Inventory adapters:** liệt kê provider, resource types, account/region, owner và critical workflows.
2. **Định nghĩa port contract:** create/get/list/update/delete, capabilities, state, errors, idempotency.
3. **Unit/fake suite:** test mapping, state machine, retry classification và domain invariants.
4. **HTTP/SDK contract suite:** serialization, auth headers, pagination, error mapping và SDK behavior.
5. **Sandbox environment contract:** account, region, quota, IAM, network, TTL, budget và cleanup.
6. **Harness/lease:** testRunId, unique resource tags, concurrency slot và TTL.
7. **Provider smoke:** create/describe/list/delete một resource nhỏ.
8. **Lifecycle/negative tests:** async states, permission, unsupported capability, quota/rate behavior có giới hạn.
9. **Recovery/cleanup:** restart, timeout, partial failure, janitor và reconciliation.
10. **CI schedule:** fast PR checks, bounded sandbox smoke, nightly matrix và release candidate suite.
11. **Observability/cost:** evidence, provider request IDs, cost attribution, cleanup dashboard.
12. **Release governance:** SDK/API compatibility, capability changes, runbook và owner sign-off.

### 24.1. MVP có ích

MVP có thể bắt đầu với một adapter và một resource type ít rủi ro:
- Unit tests cho request mapping/error mapping.
- Stub tests cho 429, timeout, 5xx và malformed response.
- Sandbox identity least privilege.
- Test lease với concurrency bằng 1.
- Create → describe → data-plane smoke → delete → verify cleanup.
- Test idempotency khi create timeout.
- TestRunId tags và resource inventory.
- CI report chứa operation ID, provider request ID và cleanup result.
- TTL janitor có cảnh báo.

Sau khi MVP ổn định, thêm quota boundary, multi-region, parallelism, credential rotation, partial failure và SDK upgrade matrix.

## 25. Bài tập tình huống: kiểm thử adapter cấp database sandbox

**Bối cảnh:** IDP có Database Adapter kết nối một managed database provider. Developer Portal gọi self-service API để tạo database cho workspace. Sandbox account chỉ có một region, quota tối đa hai database nhỏ, rate limit thấp và TTL 60 phút. Provider trả create operation bất đồng bộ; database có thể xuất hiện trong list trễ. CI dùng workload identity có quyền create/describe/delete database trong sandbox.

Hiện trạng:
- Unit tests mock provider SDK và pass.
- Integration test thỉnh thoảng tạo database trùng sau timeout.
- Một số run fail do 429.
- Cleanup job chỉ lấy trang đầu của list API.
- Resource delete trả accepted nhưng vẫn tồn tại vài phút.
- CI chạy tối đa 10 jobs song song.
- Adapter trả READY ngay sau create 202.
- Database endpoint đôi lúc chưa resolve DNS khi platform đánh dấu READY.
- Không có cost attribution theo test run.

### Yêu cầu thực hành

1. **Adapter contract:** mô tả create/get/list/delete, operation state, idempotency và capability.
2. **Sandbox contract:** xác định quota, rate limit, region, TTL, identity, budget và concurrency.
3. **Test layers:** chọn unit, stub, emulator và provider-real tests cho từng behavior.
4. **Idempotency:** mô phỏng timeout sau khi provider đã nhận create; xác minh retry không tạo database thứ hai.
5. **Async lifecycle:** test 202, poll, pending, ready, failed và unknown state.
6. **Data plane:** xác minh DNS, TLS, credential và smoke query trước READY.
7. **Rate limit:** thiết kế backoff/jitter, max attempts, total deadline và concurrency lease.
8. **Pagination:** test nhiều trang, token hết hạn và cleanup tất cả resources thuộc run.
9. **Delete:** phân biệt accepted với completed và verify resource biến mất theo consistency deadline.
10. **Authorization:** chứng minh CI role không thể xóa database ngoài test run.
11. **Cleanup recovery:** runner bị kill giữa test; TTL janitor phát hiện và dọn resource.
12. **Cost:** gắn testRunId/cost center và tính cost per successful run.
13. **CI:** giới hạn concurrency từ 10 xuống mức phù hợp quota, queue khi không có lease.
14. **Observability:** thiết kế correlation từ portal request tới provider request/resource ID.
15. **KPI:** chọn operation success, create-to-ready P95, retry amplification, cleanup success và orphan age.

### Gợi ý hướng giải

Với quota hai database và CI có 10 jobs, không để mọi job tự tạo resource song song. Dùng lease controller/concurrency cap, có thể đặt tối đa một hoặc hai database đang tồn tại theo quota thực tế. Tách unit/stub tests chạy mỗi PR khỏi provider sandbox suite có giới hạn.

Khi create timeout, dùng cùng idempotency key và tìm operation/resource theo metadata; không gửi request mới với key khác. Khi nhận 202, lưu operation ID và poll. Chỉ đánh dấu READY sau khi provider state đạt và data-plane smoke từ đúng network thành công. Xử lý 429 bằng Retry-After/backoff/jitter trong total deadline.

Cleanup phải theo exact resource IDs hoặc pagination đầy đủ, xác minh owner/testRunId trước delete, poll tới completed và reconcile. TTL janitor là lớp dự phòng khi runner chết. Evidence cần gắn cost attribution, operation IDs và provider request IDs.

### Tiêu chí đánh giá

| Tiêu chí | Bài làm đạt khi |
|---|---|
| **Provider semantics** | Hiểu 202, eventual consistency và delete completion |
| **Idempotency** | Retry timeout không tạo duplicate |
| **Quota/fairness** | Lease/concurrency không vượt sandbox limits |
| **Data-plane readiness** | DNS/TLS/auth/smoke được kiểm tra |
| **Pagination/cleanup** | Mọi resource của run được reconcile |
| **Security** | Least privilege và exact ownership |
| **Resilience** | Có bounded retry, restart recovery và janitor |
| **Cost** | Attribution, TTL và budget controls |
| **Evidence** | Correlation IDs, resource IDs và reports |
| **DX** | Portal nhận state/error/remediation dễ hiểu |

## 26. Câu hỏi tự kiểm tra

1. Provider adapter là ranh giới gì trong kiến trúc IDP?
2. Unit test mock SDK chứng minh điều gì và không chứng minh điều gì?
3. Fake, emulator và provider sandbox khác nhau thế nào?
4. Vì sao IAM và quota cần được kiểm tra trên provider thật?
5. Provider capability matrix nên có những chiều nào?
6. Quota khác capacity, rate limit và test budget ra sao?
7. Vì sao mỗi provider test run cần identity và resource ownership riêng?
8. Workload identity giúp giảm rủi ro credential như thế nào?
9. Control-plane READY khác data-plane READY ở đâu?
10. Vì sao HTTP 202 không thể được ánh xạ thẳng thành READY?
11. Eventual consistency ảnh hưởng create/list/delete tests thế nào?
12. Khi timeout sau create, làm sao tránh tạo duplicate resource?
13. Khi nào retry được và khi nào không?
14. Retry amplification có thể làm provider outage nặng hơn thế nào?
15. Vì sao phải giới hạn concurrency theo sandbox quota?
16. Pagination bug có thể làm cleanup thất bại ra sao?
17. Delete accepted khác delete completed như thế nào?
18. Vì sao finally/teardown không đủ làm cleanup strategy?
19. Test lease và TTL janitor bổ sung nhau thế nào?
20. Partial failure giữa create database và network binding cần được xử lý ra sao?
21. Làm thế nào kiểm thử provider unknown state an toàn?
22. Vì sao SDK retry mặc định có thể xung đột retry loop của adapter?
23. Test nào nên chạy mỗi PR và test nào chạy nightly?
24. Evidence cần correlation IDs nào để điều tra provider timeout?
25. KPI nào cho thấy adapter reliability tốt nhưng cleanup vẫn có vấn đề?

## Thuật ngữ tham khảo

| Thuật ngữ | Nghĩa |
|---|---|
| **Provider adapter** | Thành phần chuyển domain operation thành API/provider-specific calls |
| **Provider port** | Interface mà domain dùng để yêu cầu capability từ provider |
| **Fake** | Implementation đơn giản thay provider để kiểm thử logic |
| **Emulator** | Môi trường mô phỏng một phần API/provider behavior |
| **Sandbox** | Account/project/provider environment được giới hạn cho test |
| **Capability matrix** | Bảng khả năng và giới hạn theo provider/region/resource |
| **Workload identity** | Danh tính workload dùng để nhận credential theo môi trường |
| **Idempotency key** | Khóa giúp retry cùng operation không tạo side effect trùng |
| **Eventual consistency** | Dữ liệu trở nên nhất quán sau một khoảng thời gian |
| **Rate limit** | Giới hạn tốc độ request |
| **Quota** | Giới hạn tài nguyên/usage được cấp |
| **Test lease** | Quyền sử dụng sandbox/resource trong thời gian giới hạn |
| **TestRunId** | Định danh duy nhất của một lần chạy test |
| **Reconciliation** | Đối chiếu state nền tảng với resource inventory của provider |
| **Retry amplification** | Số request provider tăng thêm do retry/polling |
| **Orphaned resource** | Resource còn tồn tại nhưng không còn owner/lease hợp lệ |
| **Data-plane readiness** | Khả năng thực sự kết nối và sử dụng resource |
| **Provider request ID** | ID do provider cấp để truy vết một API call |
| **Compensating action** | Hành động bù để xử lý workflow thất bại một phần |

## Kết luận

**Kiểm thử tích hợp adapter với môi trường nhà cung cấp có giới hạn** cần kết hợp unit/fake tests, SDK/HTTP contract tests, emulator và provider sandbox tests. Mỗi lớp có mục đích riêng. Provider sandbox xác minh những semantics mà mock thường không thể chứng minh: IAM, quota, rate limit, region, network, eventual consistency, asynchronous lifecycle và cleanup.

Trong **Internal Developer Platform**, adapter phải chuyển domain intent thành provider operations có thể truy vết, idempotent và an toàn trong điều kiện lỗi. Test harness cần identity least privilege, capability matrix, test lease, resource tags, TTL, budget, cleanup janitor và reconciliation. CI cần phân tầng fast checks, bounded provider smoke và scheduled matrix; evidence cần correlation từ developer request tới provider request/resource ID. Đo **operation success, create-to-ready latency, retry amplification, cleanup success, orphan age và cost per successful run** giúp platform team giữ adapter đáng tin cậy, kiểm soát tác động sandbox và cung cấp trải nghiệm self-service có thể dự đoán.



