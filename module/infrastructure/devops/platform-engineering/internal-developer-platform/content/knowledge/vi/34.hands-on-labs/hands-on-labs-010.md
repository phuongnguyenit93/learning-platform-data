# Nâng phiên bản một khả năng mà vẫn giữ tương thích với dịch vụ đang dùng

Một Internal Developer Platform (IDP) cung cấp capability self-service để tạo database cho các service. API hiện tại cho phép developer chọn profile, environment và owner. Nhiều dịch vụ đã tích hợp API này trong pipeline, template hoặc automation riêng. Platform team muốn bổ sung backup policy, encryption profile và thời hạn tự động cleanup. Nếu thay đổi contract hiện tại trực tiếp, client cũ có thể gửi request thiếu field mới, parse response theo schema cũ hoặc không hiểu event mới. Một lần nâng cấp có thể làm hỏng hàng chục service dù portal mới hoạt động bình thường.

Bài thực hành này đưa bạn qua một lần nâng cấp capability từ phiên bản v1 lên v2 mà vẫn phục vụ được các consumer đang dùng. Bạn sẽ kiểm kê consumer, xác định compatibility promise, mở rộng contract theo hướng additive, triển khai expand-migrate-contract, kiểm thử nhiều phiên bản, rollout theo cohort, quan sát lỗi và chỉ ngừng v1 khi có đủ bằng chứng. Lab dùng ví dụ database provisioning, nhưng phương pháp áp dụng cho service catalog, template, deployment workflow, self-service API và platform events.

Một **Internal Developer Platform** là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** khám phá service catalog, template, self-service API, chính sách bảo vệ, vận hành nền tảng và cách đo trải nghiệm nhà phát triển. Bài thuộc chương **Thực hành**, giúp thực hiện một lần nâng version capability có kiểm soát mà không làm gián đoạn dịch vụ đang dùng.

Đây là lab hướng dẫn. Tên endpoint, payload, dữ liệu, command và policy là ví dụ minh họa; hãy thay bằng sandbox và contract của tổ chức. Không chạy lệnh tạo/xóa resource trên production. Trước mọi migration có side effect, cần có môi trường thử nghiệm, owner, backup/restore plan và quyền thực hiện phù hợp.

> **Nguyên tắc:** Một capability có thể được nâng cấp nhiều lần trong khi consumer chuyển đổi theo nhịp riêng. Giữ contract cũ hoạt động trong thời gian chuyển tiếp, thêm khả năng mới theo cách an toàn, đo mức sử dụng từng version và chỉ loại bỏ đường cũ sau khi đã xác minh consumer migration, owner sign-off và rollback/contingency plan.

## 1. Mục tiêu và kết quả của lab

Sau lab, bạn có thể:

1. Phân biệt platform release, capability version, API version, schema version, template version và event version.
2. Lập inventory các consumer của một capability IDP.
3. Xác định backward compatibility và compatibility window.
4. Đánh giá breaking và non-breaking changes.
5. Thiết kế contract v2 có thể coexist với v1.
6. Áp dụng expand-migrate-contract cho API, database schema và event consumers.
7. Viết contract tests và compatibility tests cho nhiều phiên bản.
8. Dùng adapter/translation layer để giữ consumer cũ hoạt động.
9. Rollout theo feature flag, canary và cohort.
10. Theo dõi adoption, errors, latency, fallback và consumer migration.
11. Thiết kế deprecation notice và retirement gate.
12. Xây dựng rollback plan có xét tới thay đổi không thể đảo ngược.
13. Hoàn thành một change plan và release record có thể review.

**Kết quả mong đợi:** một contract v2 được đề xuất, ma trận tương thích, inventory consumer, test matrix, rollout plan, dashboard/alert criteria và điều kiện deprecate v1. Lab không yêu cầu triển khai lên production.

## 2. Bối cảnh và kiến trúc giả định

Rental App có IDP capability tên **database-provisioning**. Capability cho phép developer yêu cầu database development theo profile đã được phê duyệt. Consumer hiện tại gồm:

- Portal UI gọi API.
- CLI nội bộ dùng bởi developer.
- Service template tạo workflow bootstrap.
- Pipeline automation tạo database cho integration tests.
- Một số service gọi API trực tiếp.
- Event consumer nhận trạng thái provisioning để cập nhật catalog.

API v1 đã hoạt động ổn định. Platform team muốn thêm:
- **backupPolicy:** profile backup được phê duyệt.
- **encryptionProfile:** cấu hình mã hóa theo data class.
- **expiresAt:** thời điểm resource development hết hạn.
- **ownerRef:** định danh owner canonical thay cho chuỗi tên tự do trong một số workflow.

Các consumer cũ không gửi các field mới. Một số parse response bằng schema đã lưu; event consumer có thể reject event nếu gặp field hoặc event type không biết.

### 2.1. Sơ đồ hiện trạng

~~~mermaid
flowchart LR
    P[Portal] --> API[Database Provisioning API v1]
    C[CLI] --> API
    T[Service Templates] --> API
    CI[CI Pipelines] --> API
    S[Existing Services] --> API
    API --> O[Provisioning Orchestrator]
    O --> DB[Database Provider]
    O --> E[Provisioning Events]
    E --> CAT[Service Catalog Consumer]
~~~

### 2.2. Ranh giới của lab

Lab tập trung vào contract giữa consumer và capability, cùng các workflow liên quan. Provider có thể được mock hoặc sandbox. Không thay đổi identity model, production IAM hay dữ liệu thật.

### 2.3. Các giả định cần xác nhận trước khi áp dụng thực tế

- Consumer có thể được xác định qua gateway logs, client registry, repository search và owner records.
- v1 vẫn có thể được phục vụ trong giai đoạn chuyển tiếp.
- Provider hỗ trợ các profile mới hoặc có phương án mapping.
- Có staging environment và test data.
- Event consumers có thể được nâng cấp độc lập.
- Có người chịu trách nhiệm approve deprecation.

Nếu một giả định không đúng, điều chỉnh kế hoạch trước khi rollout.

## 3. Phân biệt các loại version

Không phải mọi version number đều biểu thị cùng một thứ.

| Version | Phạm vi | Ví dụ |
| --- | --- | --- |
| Platform release | Bản phát hành IDP tổng thể | 2026.12 |
| Capability version | Hành vi/contract của capability | database-provisioning v2 |
| API version | Contract endpoint | /api/v2/databases |
| Request/response schema | Cấu trúc payload | DatabaseRequestV2 |
| Event schema | Cấu trúc message | DatabaseReady.v2 |
| Template version | Scaffold/workflow được sinh | database-service-template 3.1 |
| Provider adapter version | Mapping tới cloud/provider | managed-db-adapter 2.4 |

### 3.1. Version độc lập có chủ đích

Platform release có thể chứa nhiều capability versions. Template version có thể thay đổi mà API version không đổi. Event schema có thể tiến hóa theo consumer contract riêng.

### 3.2. Đừng tăng version chỉ để biểu thị mọi thay đổi

Một field optional được thêm vào response có thể là additive change theo policy compatibility của tổ chức. Một thay đổi meaning hoặc default có thể phá behavior dù schema không đổi. Version decision phải dựa vào contract semantics và compatibility promise.

### 3.3. Ghi version trong metadata

Mỗi request, job và event cần đủ metadata để xác định contract/capability version đã dùng. Điều này giúp điều tra lỗi và phân tích migration.

## 4. Xác định compatibility promise

Trước khi thiết kế v2, ghi rõ hệ thống cam kết điều gì với consumer.

Ví dụ compatibility policy:
- v1 consumer tiếp tục hoạt động trong thời gian chuyển tiếp đã công bố.
- Field mới trong response không được làm hỏng consumer tuân theo contract tolerant-reader.
- Field mới trong request là optional hoặc có default được xác định rõ trong v1-compatible path.
- Semantics của field hiện tại không đổi âm thầm.
- Không xóa/rename field v1 trước khi hoàn tất deprecation.
- Event v1 tiếp tục được publish hoặc có adapter trong thời gian hỗ trợ.
- Breaking changes cần version boundary và migration guide.

### 4.1. Compatibility theo chiều nào?

- **Backward compatibility:** implementation mới tiếp tục hiểu request/data cũ.
- **Forward compatibility:** consumer cũ có thể xử lý một số dữ liệu mới chưa biết, nếu contract được thiết kế cho tolerant reading.
- **Source compatibility:** code consumer vẫn compile sau khi SDK thay đổi.
- **Behavioral compatibility:** kết quả và side effects vẫn đúng như consumer kỳ vọng.
- **Operational compatibility:** SLO, retry, idempotency và support behavior không bị thay đổi ngoài dự kiến.

Không giả định một change tương thích ở mọi chiều.

### 4.2. Compatibility matrix

| Producer | Consumer | Câu hỏi |
| --- | --- | --- |
| API v1 | Client v1 | Client cũ gọi endpoint/parse response được không? |
| API v2 | Client v2 | Client mới có thể dùng contract mới không? |
| API v2 adapter | Client v1 | Client cũ còn hoạt động trong compatibility window không? |
| Event v2 | Consumer v1 | Consumer cũ có reject unknown fields/type không? |
| Template v3 | Service generated trước đó | Service hiện hữu có cần regenerate không? |
| Provider adapter v2 | Orchestrator v1 | Internal contract có giữ semantics không? |

### 4.3. Hỗ trợ nhiều phiên bản có chi phí

Mỗi version được hỗ trợ làm tăng test matrix, docs, observability và maintenance. Compatibility window phải có owner, end condition và retirement plan.

## 5. Kiểm kê consumer trước khi thay đổi

Không bắt đầu bằng việc sửa API. Bắt đầu bằng việc tìm ai đang dùng capability và dùng theo cách nào.

### 5.1. Nguồn inventory

- API gateway/client ID logs.
- Internal developer portal configuration.
- CLI release/installation telemetry.
- Template catalog và generated repository metadata.
- CI/CD pipeline definitions.
- Repository search và dependency manifests.
- Event bus subscriptions.
- Service catalog ownership.
- Support tickets và integration documentation.

### 5.2. Consumer inventory mẫu

| Consumer | Owner | Current version | Criticality | Migration approach |
| --- | --- | --- | --- | --- |
| Portal UI | Developer Experience | v1 | High | Update client to v2 |
| Internal CLI | Tooling team | v1 | Medium | Release compatible CLI |
| Template generator | IDP team | v1 | High | Publish new template version |
| Integration pipeline | Team Alpha | v1 | High | Coordinate pipeline update |
| Existing service A | Team A | v1 | Medium | Migrate with owner |
| Catalog event consumer | Catalog team | Event v1 | High | Tolerant reader/adapter |

### 5.3. Ghi cả consumer không còn owner rõ ràng

Client cũ có thể nằm trong repository ít hoạt động hoặc job schedule. Nếu không xác định owner, không thể coi migration hoàn tất chỉ vì dashboard active usage thấp.

### 5.4. Phân biệt direct và transitive consumers

Portal có thể gọi API trực tiếp; template lại sinh ra pipeline gọi API. Một consumer có thể ẩn sau SDK, shared library hoặc automation khác. Lập dependency chain khi cần.

### 5.5. Xác định consumer không quan sát được

Nếu không có client ID hoặc telemetry đủ, dùng repository search và owner attestation. Ghi unknown consumers như một rủi ro, không mặc định bằng zero.

## 6. Định nghĩa v1 contract

Giả sử v1 nhận request như sau:

~~~json
{
  "serviceId": "svc-rentals-api",
  "environment": "development",
  "profile": "standard",
  "region": "region-a"
}
~~~

Response v1:

~~~json
{
  "requestId": "req-1001",
  "status": "provisioning",
  "databaseId": "db-rentals-dev",
  "connectionStatus": "pending"
}
~~~

### 6.1. Ghi semantics, không chỉ schema

- **serviceId:** canonical service ID.
- **environment:** chỉ nhận environment được policy cho phép.
- **profile:** profile đã publish trong catalog.
- **region:** region được hỗ trợ.
- **status:** trạng thái workflow, chưa đồng nghĩa database usable.
- **connectionStatus:** trạng thái verification riêng.

### 6.2. Ghi invariants

Ví dụ:
- Mỗi request có idempotency key.
- requestId không đổi qua retry của cùng logical request.
- databaseId chỉ xuất hiện khi provider resource đã được tạo.
- status=ready chỉ sau khi health/connection verification pass.
- Resource phải có owner và TTL theo policy.

### 6.3. Ghi behavior của lỗi

Consumer cần biết:
- HTTP status.
- Stable error code.
- Retryable hay non-retryable.
- Retry-after/backoff guidance.
- Correlation ID.
- Cách kiểm tra final state.

Thay đổi error semantics cũng có thể là breaking change.

## 7. Thiết kế contract v2 theo hướng additive

Một lựa chọn là tạo API v2 riêng với schema rõ ràng, đồng thời giữ v1 facade trong giai đoạn chuyển tiếp.

Request v2 minh họa:

~~~json
{
  "serviceId": "svc-rentals-api",
  "environment": "development",
  "profile": "standard",
  "region": "region-a",
  "backupPolicy": "dev-basic",
  "encryptionProfile": "managed-default",
  "expiresAt": "2026-12-15T00:00:00Z",
  "ownerRef": "team-rentals"
}
~~~

Response v2:

~~~json
{
  "requestId": "req-2001",
  "capabilityVersion": "2",
  "status": "provisioning",
  "database": {
    "id": "db-rentals-dev",
    "profile": "standard",
    "backupPolicy": "dev-basic",
    "encryptionProfile": "managed-default",
    "expiresAt": "2026-12-15T00:00:00Z"
  },
  "verification": {
    "connectionStatus": "pending"
  }
}
~~~

### 7.1. Field optional cần semantics rõ

Nếu field mới không được gửi:
- Dùng default nào?
- Default có khác theo environment/data class không?
- Có an toàn theo policy không?
- Consumer có nhận được effective value trong response không?

Không dùng default mơ hồ hoặc phụ thuộc UI state.

### 7.2. Server-side default

Default phải được tính ở backend từ policy/catalog trusted sources, không tin client tự khai. Response nên trả effective configuration để consumer biết resource thực sự được tạo thế nào.

### 7.3. Field mới không được làm thay đổi field cũ

Nếu profile=standard trước đây có backup behavior cụ thể, không âm thầm thay đổi semantics khi v2 thêm backupPolicy. Nếu muốn đổi behavior, document và version riêng.

### 7.4. Không dùng null và absent tùy tiện

Phân biệt:
- Absent: consumer không cung cấp.
- Null: consumer chủ động yêu cầu không có giá trị, nếu contract cho phép.
- Empty string: giá trị rỗng, thường nên reject nếu không hợp lệ.
- Defaulted: server đã chọn giá trị.

Schema và implementation cần thống nhất.

## 8. Phân loại breaking và non-breaking changes

| Change | Thường là | Điều cần kiểm tra |
| --- | --- | --- |
| Thêm optional request field | Non-breaking nếu default an toàn | Server cũ/SDK behavior |
| Thêm response field | Có thể non-breaking | Strict JSON/schema parsers |
| Thêm enum value | Có thể breaking | Exhaustive switch/enum validation |
| Rename/remove field | Breaking | Consumer migration |
| Đổi field type | Breaking | Serialization/SDK |
| Đổi meaning của field | Behavioral breaking | Business logic |
| Đổi default | Có thể behavioral breaking | Existing consumers |
| Đổi error code/status | Có thể breaking | Retry/error handling |
| Thay sync thành async | Behavioral/API breaking | Timeout, polling, idempotency |
| Thêm required field | Breaking | Existing requests |
| Siết validation | Có thể breaking | Historical payloads |
| Đổi event ordering | Behavioral breaking | Consumer state machine |

### 8.1. Enum mở

Consumer nên có nhánh xử lý unknown enum values khi contract cho phép. Ví dụ unknown status có thể được hiển thị như unknown và yêu cầu refresh, thay vì crash.

### 8.2. Unknown fields

Tolerant reader có thể bỏ qua field không dùng. Nhưng strict schema validation hoặc generated clients có thể reject. Kiểm tra consumer thực tế trước khi dựa vào tolerant behavior.

### 8.3. Semantic compatibility

Thêm field không tự động an toàn nếu field làm thay đổi resource lifecycle hoặc side effects. Compatibility review cần cả schema và behavior.

## 9. Expand-migrate-contract

Một cách an toàn để nâng cấp contract là chia thành ba giai đoạn.

~~~mermaid
flowchart LR
    E[Expand: add v2 and additive fields] --> M[Migrate: update consumers gradually]
    M --> C[Contract: retire v1 after evidence]
    E --> OLD[Keep v1 path working]
    M --> OLD
    C --> DONE[Single supported contract]
~~~

### 9.1. Expand

- Thêm v2 endpoint/schema.
- Giữ v1 endpoint hoạt động.
- Thêm fields mới ở internal model.
- Thêm adapters/default mapping.
- Publish docs và SDK tương thích.
- Thêm metrics phân biệt version.

### 9.2. Migrate

- Chuyển portal/CLI/templates trước theo thứ tự ưu tiên.
- Mời owners của consumer quan trọng migrate.
- Rollout theo cohort.
- Chạy contract tests với v1/v2.
- Theo dõi error, latency, fallback và usage.

### 9.3. Contract

- Xác minh không còn consumer hợp lệ dùng v1.
- Xử lý unknown/ownerless consumers.
- Gửi deprecation notice theo policy.
- Có exception process với expiry.
- Ngừng v1 theo lịch đã công bố.
- Xóa adapter/code cũ sau khi retirement hoàn tất.

### 9.4. Vì sao không làm tất cả trong một release?

Consumer có lifecycle khác nhau. Một pipeline có thể được cập nhật trong vài ngày; một service release theo quý. Coexistence giảm việc phải nâng cấp đồng loạt và tránh coordinated deployment quá lớn.

## 10. Adapter và translation layer

Adapter cho phép consumer cũ tiếp tục dùng contract v1 trong khi backend nội bộ đã chuyển sang model mới.

~~~mermaid
flowchart TD
    V1[Client v1] --> A[Compatibility adapter]
    V2[Client v2] --> B[v2 API handler]
    A --> N[Canonical capability model]
    B --> N
    N --> O[Orchestrator]
    O --> P[Provider adapter]
~~~

### 10.1. Adapter responsibilities

- Validate v1 payload.
- Resolve default values theo policy.
- Map v1 request sang canonical internal model.
- Giữ error semantics đã cam kết.
- Convert response về v1 schema.
- Ghi version/client telemetry.
- Không nâng quyền hoặc bỏ qua policy.

### 10.2. Không để adapter trở thành business logic thứ hai

Business rules nên nằm trong canonical service/domain layer. Adapter chỉ chuyển đổi contract. Nếu logic tách đôi, v1 và v2 có thể tạo resource với behavior khác nhau ngoài dự kiến.

### 10.3. Mapping phải có test

Ví dụ v1 không gửi backupPolicy; adapter map sang policy default đã được phê duyệt. Test rằng v1 và v2 với effective configuration tương đương tạo cùng expected behavior khi inputs tương đương.

### 10.4. Adapter cần sunset plan

Ghi owner, usage, error rate, cost và retirement trigger. Không giữ adapter vĩnh viễn vì không có ai chịu trách nhiệm xóa.

## 11. Nâng cấp database schema an toàn

Nếu capability có schema lưu trữ nội bộ, schema migration cũng cần tương thích với code cũ/mới.

Ví dụ cần thêm backup_policy và encryption_profile vào bảng database request.

### 11.1. Expand phase

- Thêm cột nullable hoặc có default an toàn theo migration strategy.
- Deploy code đọc được cả dữ liệu cũ và mới.
- Chưa xóa/rename cột đang được code cũ dùng.
- Backfill theo batch có giới hạn.
- Theo dõi lock, replication lag và error.

### 11.2. Migrate phase

- Code mới ghi field mới.
- Đọc field mới, fallback có kiểm soát cho record cũ.
- Backfill dữ liệu lịch sử nếu cần.
- Verify counts và effective values.
- Chạy dual-read/dual-write chỉ khi có lý do, idempotency và reconciliation rõ.

### 11.3. Contract phase

- Xác nhận mọi instance cũ đã ngừng dùng cột cũ.
- Xác nhận backfill hoàn tất.
- Chỉ sau đó mới xóa/rename cột legacy trong release riêng.
- Có backup/restore và rollback strategy.

### 11.4. Không giả định rollback đơn giản

Sau khi ghi dữ liệu mới hoặc xóa cột cũ, rollback binary có thể không đủ. Migration phải tương thích với cả code phiên bản trước và sau trong giai đoạn chuyển tiếp.

## 12. Event schema evolution

Capability có thể phát event như DatabaseProvisioningRequested, DatabaseReady, DatabaseFailed để catalog, notification hoặc automation tiêu thụ.

### 12.1. Thêm field vào event

Nếu thêm backupPolicy, consumer cũ có thể:
- Bỏ qua field unknown.
- Reject theo strict schema.
- Deserialize fail.
- Xử lý sai do generated enum/schema.

Kiểm tra actual consumer contracts.

### 12.2. Envelope ổn định

Một event envelope có thể chứa:
- eventId.
- eventType.
- schemaVersion.
- occurredAt.
- producer.
- correlationId.
- subject/resourceRef.
- data.

Giữ metadata chung ổn định để routing và audit không phụ thuộc payload chi tiết.

### 12.3. Version event khi semantics đổi

Nếu DatabaseReady đổi nghĩa từ provider-created sang connection-verified, đây là semantic change. Có thể tạo event type/version mới hoặc giữ event cũ và bổ sung event verification riêng.

### 12.4. Consumer tolerant reader

Consumer nên:
- Ignore field không biết khi an toàn.
- Xử lý unknown enum/state.
- Không giả định field optional luôn hiện diện.
- Validate required fields.
- Quarantine message không hợp lệ thay vì làm sập toàn consumer.

### 12.5. Schema registry và compatibility mode

Nếu dùng schema registry, chọn compatibility mode phù hợp (ví dụ backward/full theo contract và serialization format). Đừng chọn mode chỉ vì nó cho phép publish; test với consumer thật và version history.

## 13. Template và generated services

Template là một loại consumer đặc biệt: nó tạo ra code/configuration sẽ sống lâu sau khi template được cập nhật.

### 13.1. Version template riêng

Ví dụ database-service-template từ 2.x lên 3.x. Service đã được scaffold không tự động thay đổi khi template catalog publish version mới.

### 13.2. Generated code dependency

Inventory:
- SDK/package version.
- API endpoint version.
- Event schema.
- Workflow actions.
- CI pipeline step.
- Configuration fields.
- Runtime library.

### 13.3. Không regenerate toàn bộ service mù quáng

Generated repositories có local customization. Migration cần patch có kiểm soát, diff review, codemod nếu phù hợp và owner approval.

### 13.4. Template migration guide

Nêu:
- Điều gì thay đổi.
- Consumer/service nào cần migrate.
- Các field/config cần thêm.
- Lệnh/patch ví dụ.
- Test cần chạy.
- Rollback path.
- Hỗ trợ đến ngày nào.

## 14. Compatibility tests

Test matrix cần cover producer và consumer versions đang được hỗ trợ.

| Producer | Consumer | Expected |
| --- | --- | --- |
| API v1 | Client v1 | Pass |
| API v2 | Client v2 | Pass |
| API v2 adapter | Client v1 | Pass trong compatibility window |
| Event v2 | Consumer tolerant v1 | Pass nếu contract cho phép |
| Event v2 | Consumer strict v1 | Phải xác định trước; thường cần adapter/dual publish |
| Template v3 | New generated service | Pass |
| Template v2 | Existing generated service | Existing workflow vẫn pass |
| DB schema expanded | Old application instance | Pass |
| DB schema expanded | New application instance | Pass |

### 14.1. Consumer-driven contract tests

Consumer mô tả request/response/event behavior mà họ phụ thuộc. Provider chạy contract tests trước release để phát hiện incompatibility.

### 14.2. Golden fixtures

Lưu payload v1/v2 đại diện và expected behavior. Dùng fixtures để test serialization/deserialization, defaults và error mapping.

### 14.3. Negative tests

- Missing required fields.
- Unknown enum.
- Invalid profile.
- Unsupported region.
- Expired expiresAt.
- Wrong owner scope.
- Duplicate idempotency key.
- Retry after timeout.
- Consumer sends old schema.

### 14.4. Test behavior, không chỉ schema validation

Một payload có thể hợp lệ về JSON nhưng tạo resource với TTL/backup behavior sai. Kiểm tra effective configuration tại provider sandbox.

## 15. Thực hành: lập compatibility matrix

Tạo bảng trong issue/change record với các cột:

| Consumer | Owner | Current version | Target version | Criticality | Test evidence | Migration status |
| --- | --- | --- | --- | --- | --- | --- |
| Portal | DX team | v1 | v2 | High | Contract + E2E | Planned |
| CLI | Tooling | v1 | v2 | Medium | CLI integration | Planned |
| Template | IDP | v1 | v2 | High | Generated repo test | Planned |
| Pipeline | Team Alpha | v1 | v2 | High | Sandbox pipeline | Pending |
| Catalog event consumer | Catalog team | Event v1 | Event v2 | High | Schema contract | Pending |
| Legacy service | Team Beta | v1 | v2 | Medium | Owner attestation | Unknown |

### 15.1. Bài tập

1. Liệt kê tất cả consumer của database-provisioning.
2. Gắn owner và criticality.
3. Phân biệt consumer active, dormant và unknown.
4. Xác định version hiện tại và dependency path.
5. Ghi test evidence cần thiết.
6. Đặt trạng thái migration.
7. Xác định consumer nào cần manual coordination.

### 15.2. Điều kiện hoàn thành inventory

Không để dòng Unknown tự động biến thành Migrated. Mỗi unknown cần investigation, owner hoặc documented risk acceptance.

## 16. Rollout theo feature flag và cohort

Khi v2 đã có contract tests, rollout có thể tiến hành từng bước.

~~~mermaid
flowchart TD
    DEV[Internal dev sandbox] --> INT[Platform integration tests]
    INT --> PILOT[Small pilot cohort]
    PILOT --> CANARY[Canary consumers]
    CANARY --> WIDE[Broader rollout]
    WIDE --> DEPRECATE[Deprecation window]
    DEPRECATE --> RETIRE[Retire v1]
    PILOT -->|Guardrail breach| STOP[Pause / rollback]
    CANARY -->|Error or latency regression| STOP
    WIDE -->|Critical incident| STOP
~~~

### 16.1. Feature flag scope

Có thể flag theo:
- Team.
- Consumer client ID.
- Capability.
- Environment.
- Service class.
- Percentage/cohort.

Flag phải được enforce ở server, không chỉ UI.

### 16.2. Canary selection

Chọn một số consumer có owner hợp tác, có test coverage và đại diện cho workload. Không chỉ chọn consumer dễ nhất; thêm một consumer có integration path khác để kiểm tra tính tổng quát.

### 16.3. Shadow validation

Nếu an toàn, có thể tính v2 effective configuration song song mà chưa thực hiện side effect, rồi so sánh với v1 result. Không gửi hai provisioning commands tạo hai resource thật nếu không có idempotency và cleanup rõ.

### 16.4. Dual-run và dual-publish

Chỉ dùng khi cần và có kiểm soát:
- Tránh tạo duplicate resources.
- Correlation IDs phải liên kết.
- Consumer phải idempotent.
- Có source of truth cho state.
- Có thời điểm dừng dual-run.

### 16.5. Rollout gate

Mỗi cohort chỉ mở rộng khi test, error rate, latency, task success và guardrails đạt tiêu chí đã thống nhất.

## 17. Telemetry và dashboard migration

Cần quan sát cả hoạt động capability lẫn tiến trình migration.

### 17.1. Version usage

- Request count theo API/capability version.
- Unique consumer IDs theo version.
- Event consumer/schema version.
- Template version được scaffold.
- CLI/SDK version.
- Legacy adapter request count.

### 17.2. Reliability

- 4xx/5xx theo client/version.
- Contract validation failures.
- Provider failure/retry.
- p50/p90 latency.
- Queue age.
- Idempotency conflict.
- Event lag/dead-letter count.
- Resource verification failures.

### 17.3. Compatibility signals

- Unknown field/enum handling.
- Consumer parse errors.
- Fallback/default usage.
- Adapter conversion errors.
- Missing required v2 values.
- Consumers chưa được inventory.
- v1 traffic từ client không xác định.

### 17.4. Business/workflow outcomes

- Request-to-usable.
- Manual intervention.
- Task success.
- Rework.
- Support contacts.
- Resource cleanup compliance.

### 17.5. Dashboard segmentation

Segment theo consumer, owner, environment, capability version, region và service class. Tổng traffic có thể che một consumer critical đang fail.

## 18. Deprecation và retirement v1

Deprecation là thông báo một version sẽ ngừng được khuyến nghị/hỗ trợ theo lịch. Retirement là thời điểm endpoint/event/contract thực sự ngừng hoạt động.

### 18.1. Trước khi thông báo

- Inventory có owner.
- Migration guide sẵn sàng.
- Replacement path đã chạy.
- Contract tests pass.
- Support channel và exception process rõ.
- Timeline được phê duyệt.

### 18.2. Deprecation notice

Thông báo cần nêu:
- Version bị deprecate.
- Lý do.
- Consumer bị ảnh hưởng.
- Replacement version.
- Breaking changes.
- Migration steps.
- Support end date.
- Retirement date.
- Liên hệ/owner.
- Cách xin exception.

### 18.3. Deprecation headers/metadata

Với HTTP API có thể dùng headers hoặc API catalog metadata để báo deprecated/sunset theo convention tổ chức. Đảm bảo client và gateway không strip metadata quan trọng.

### 18.4. Retirement gate

Không retire v1 chỉ vì tỷ lệ traffic thấp. Cần:
- Không còn critical consumer active.
- Consumer owners xác nhận migration hoặc exception.
- Unknown consumers được điều tra.
- v2 capacity/SLO đủ.
- No unresolved compatibility incident.
- Rollback/contingency được duyệt.
- Audit/log retention đáp ứng yêu cầu.

### 18.5. Exception có expiry

Nếu một consumer chưa thể migrate, exception cần owner, reason, risk, compensating controls và ngày hết hạn. Tránh exception vô thời hạn.

## 19. Rollback và recovery

Rollback strategy phải được thiết kế trước rollout.

### 19.1. Rollback application

- Tắt feature flag cho cohort.
- Route consumer về v1 adapter/path.
- Revert API deployment nếu schema tương thích.
- Giữ v1 traffic path trong compatibility window.

### 19.2. Rollback data/schema

Nếu đã thêm cột, thường có thể giữ cột mới và chạy code cũ nếu migration expand tương thích. Không vội drop cột hoặc reverse destructive migration.

### 19.3. Rollback provider behavior

Nếu v2 thay đổi backup/encryption/TTL defaults, không tự động xóa resource hoặc reset cấu hình. Có thể cần corrective migration riêng và owner approval.

### 19.4. Rollback không phải luôn reverse

Một số side effects không thể đảo ngược như tạo external resource, rotate credential hoặc thay đổi data format. Dùng forward-fix/reconciliation khi reverse không an toàn.

### 19.5. Recovery checklist

- Stop rollout.
- Preserve logs/correlation IDs.
- Identify affected consumers/resources.
- Restore compatible routing.
- Reconcile resource state.
- Verify permissions/data/backup.
- Notify owners.
- Record incident and follow-up.

## 20. Lab execution: các bước thực hành

Thực hiện trong sandbox. Ghi kết quả vào change record hoặc tài liệu lab.

### Bước 1 — Chụp hiện trạng

1. Xác định API/capability v1 contract.
2. Lấy một số request/response fixtures đã được sanitize.
3. Ghi endpoint, auth model, error codes và idempotency behavior.
4. Liệt kê event types và schema versions.
5. Ghi template/SDK/CLI versions liên quan.
6. Xác định metric baseline và dashboard hiện tại.

**Deliverable:** v1 contract snapshot và baseline notes.

### Bước 2 — Lập consumer inventory

1. Kiểm tra gateway/client logs.
2. Tìm SDK/API references trong repositories.
3. Liệt kê templates, pipelines và event subscribers.
4. Gán owner, criticality và version.
5. Đánh dấu dormant/unknown consumers.
6. Chốt compatibility window đề xuất.

**Deliverable:** consumer inventory và dependency map.

### Bước 3 — Thiết kế v2 contract

1. Thêm backupPolicy, encryptionProfile, expiresAt và ownerRef.
2. Xác định required/optional/default semantics.
3. Xác định error/status semantics.
4. Chọn endpoint/version boundary.
5. Xác định event schema/version behavior.
6. Review breaking-change matrix.
7. Viết migration guide draft.

**Deliverable:** v2 request/response/event contract.

### Bước 4 — Xây adapter và implementation

1. Giữ v1 handler.
2. Tạo v2 handler.
3. Chuyển cả hai về canonical internal model.
4. Map default v1 từ policy trusted source.
5. Giữ error semantics v1.
6. Ghi client/capability version.
7. Thêm idempotency và policy enforcement cho cả hai path.

**Deliverable:** compatibility adapter và canonical model.

### Bước 5 — Viết tests

1. Contract tests v1/v2.
2. Consumer-driven tests cho client critical.
3. Schema/event compatibility tests.
4. Unknown field/enum tests.
5. Idempotency/retry tests.
6. Policy/authorization tests.
7. Provider sandbox verification.
8. Rollback smoke test.

**Deliverable:** test matrix với evidence và known gaps.

### Bước 6 — Rollout canary

1. Enable v2 cho internal sandbox.
2. Chọn cohort pilot.
3. Theo dõi error/latency/fallback.
4. Kiểm tra effective configuration ở provider.
5. Mở rộng từng cohort khi gate pass.
6. Pause nếu guardrail breach.
7. Ghi issue và decision.

**Deliverable:** canary report và rollout decision.

### Bước 7 — Migrate consumers

1. Update portal.
2. Publish CLI/SDK mới.
3. Publish template version mới.
4. Coordinate pipeline/service owners.
5. Migrate event consumers.
6. Theo dõi v1 traffic và owner confirmations.
7. Xử lý unknown/exception consumers.

**Deliverable:** migration tracker.

### Bước 8 — Deprecate/retire decision

1. Kiểm tra retirement gate.
2. Gửi notice theo policy.
3. Xác nhận exceptions có expiry.
4. Review SLO/incident history.
5. Approve retirement.
6. Disable v1 trong sandbox.
7. Xác minh không còn dependency.
8. Chỉ sau đó lập change riêng cho production retirement.

**Deliverable:** deprecation/retirement decision record.

## 21. Acceptance criteria

Lab hoàn thành khi các điều kiện sau được đáp ứng:

- [ ] Consumer inventory có owner, version và criticality.
- [ ] Unknown consumers được ghi rõ, có kế hoạch xác minh.
- [ ] v1 contract snapshot được lưu.
- [ ] v2 contract có semantics cho field optional/default/null.
- [ ] Breaking/non-breaking review hoàn tất.
- [ ] v1 path vẫn hoạt động trong compatibility window.
- [ ] v1 và v2 map tới canonical internal model.
- [ ] Event consumer behavior với unknown fields/types đã được kiểm thử.
- [ ] Database schema migration dùng expand-migrate-contract nếu cần.
- [ ] Contract/consumer/provider tests có evidence.
- [ ] Rollout có cohort, gates và pause conditions.
- [ ] Dashboard phân biệt version và consumer.
- [ ] Rollback/recovery plan được review.
- [ ] Deprecation notice có migration guide và dates.
- [ ] Retirement gate có owner approval và exception process.
- [ ] Không có policy/security guardrail bị giảm để giữ compatibility.

## 22. Bài tập mở rộng

### 22.1. Thêm một breaking change có chủ đích

Giả sử v3 muốn đổi profile thành object databasePlan và đổi status model. Hãy:
1. Viết breaking-change rationale.
2. Chọn API version boundary.
3. Thiết kế adapter v1/v2 sang canonical model.
4. Lập migration order.
5. Đặt retirement gates.

### 22.2. Event consumer strict schema

Một consumer cũ reject unknown fields. Hãy so sánh:
- Dual publish event type v1/v2.
- Topic riêng.
- Adapter/transformer.
- Consumer update trước producer update.

Nêu trade-off ordering, duplication, operational complexity và deprecation.

### 22.3. Template đã được fork

Một team đã fork template v1 và chỉnh sửa sâu. Hãy:
- Xác định dependency còn lại.
- So sánh generated repository với upstream.
- Chọn manual migration hay codemod.
- Viết test sau migration.
- Ghi owner approval.

### 22.4. Consumer không có owner

Một client v1 vẫn phát traffic nhưng không tìm được owner. Đề xuất cách:
- Correlate client ID với source/repository.
- Phân biệt traffic automation và user.
- Contact escalation theo governance.
- Giới hạn risk và exception.
- Tránh retire khi chưa hiểu side effect.

## 23. Các lỗi thường gặp khi nâng version

| Lỗi | Hậu quả | Cách phòng ngừa |
| --- | --- | --- |
| Sửa contract v1 tại chỗ | Client cũ fail | Version boundary/coexistence |
| Chỉ inventory portal | Bỏ sót API/CLI/pipeline | Multi-source consumer discovery |
| Thêm required field | Request cũ invalid | Optional/default hoặc new version |
| Đổi default âm thầm | Behavior drift | Effective config và explicit contract |
| Thêm enum mà consumer strict | Deserialize failure | Unknown enum tests/versioning |
| Xóa field quá sớm | Consumer runtime failure | Deprecation gate |
| Không giữ error semantics | Retry storm hoặc silent failure | Stable error contract |
| Chỉ test schema | Side effect sai | Provider behavior tests |
| Chỉ test consumer mới | Consumer cũ bị phá | Compatibility matrix |
| Dual-run không idempotent | Duplicate resource | Idempotency/reconciliation |
| Template update nhưng quên generated repos | Service cũ không migrate | Generated consumer inventory |
| Event schema không version | Consumer khó evolve | Envelope/schema policy |
| Rollback sau destructive migration | Không phục hồi được | Expand-first/forward recovery |
| Không đo version usage | Không biết ai còn v1 | Per-client telemetry |
| Retire dựa trên traffic thấp | Bỏ sót dormant consumer | Owner attestation/unknown handling |
| Adapter không có owner | Legacy path tồn tại mãi | Sunset trigger |
| Flag chỉ ở frontend | API bypass rollout gate | Server-side feature control |
| Không có exception expiry | Legacy support vô thời hạn | Time-bound exception |
| Không công bố sunset | Consumer bị bất ngờ | Deprecation notice |
| Trộn platform và capability version | Khó debug compatibility | Independent version metadata |

## 24. Mẫu release/change record

~~~yaml
change:
  id: idp-database-capability-v2
  capability: database-provisioning
  fromVersion: "1"
  toVersion: "2"
  compatibility:
    v1Supported: true
    coexistenceWindow: "90 days (example)"
    deprecationNoticeAt: "2027-01-15"
    plannedRetirementAt: "2027-04-15"
  rollout:
    strategy: cohort
    initialCohort:
      - platform-sandbox
      - team-alpha-dev
    pauseConditions:
      - critical-authorization-failure
      - provider-error-budget-breach
      - duplicate-resource-detected
  validation:
    contractTests: pending
    consumerTests: pending
    providerSandbox: pending
    rollbackExercise: pending
  ownership:
    capabilityOwner: team-idp
    apiOwner: team-platform-api
    consumerCoordination: team-developer-experience
  decision: proposed
~~~

Các ngày và trạng thái là ví dụ. Không dùng change record minh họa như lịch deprecation thực tế.

## 25. Tổng kết

Nâng version một capability IDP không chỉ là thay endpoint hoặc thêm field. Consumer có thể tồn tại trong portal, CLI, template, generated repository, pipeline, service và event subscriber; mỗi consumer có owner, lifecycle và tốc độ nâng cấp khác nhau. Vì vậy cần inventory trước, xác định compatibility promise và tách platform release, capability, API, schema, event và template versions.

Expand-migrate-contract giúp capability mới coexist với contract cũ: mở rộng backend và adapter, migrate consumer theo cohort, rồi chỉ retire v1 khi đã có evidence về usage, owner sign-off, test coverage, exception handling và rollback readiness. Schema/API/event evolution phải giữ semantics rõ ràng; field optional, default, unknown enum, error behavior và async workflow đều có thể tạo breaking behavior dù payload trông tương thích.

Trong lab, bạn đã lập consumer inventory, chụp v1 contract, thiết kế v2, tạo compatibility matrix, định nghĩa test và rollout gates, rồi xây retirement decision. Khi áp dụng thực tế, hãy theo dõi lỗi theo từng consumer/version, giữ guardrails bảo mật và reliability, và không dùng traffic thấp làm bằng chứng duy nhất rằng không còn consumer.

Khi service catalog, template, self-service API và các workflow triển khai có version policy rõ ràng, consumer migration có owner và compatibility được kiểm chứng bằng tests cùng telemetry, **Internal Developer Platform có thể tiến hóa liên tục mà vẫn giữ dịch vụ đang dùng hoạt động ổn định, giảm rủi ro nâng cấp đồng loạt và tạo đường chuyển đổi có thể kiểm soát**.
