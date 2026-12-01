# Cung cấp cơ sở dữ liệu, cache, hàng đợi và lưu trữ đối tượng theo nhu cầu

Một ứng dụng thường cần nhiều dịch vụ dữ liệu và hạ tầng phụ trợ trước khi có thể hoạt động: cơ sở dữ liệu để lưu trạng thái, cache để giảm độ trễ, hàng đợi để tách rời các công việc bất đồng bộ và object storage để lưu tệp hoặc artifact. Nếu mỗi nhóm tự tìm nhà cung cấp, xin tài khoản, tạo resource, cấu hình bảo mật và viết quy trình vận hành, tổ chức sẽ có nhiều cách triển khai khác nhau, khó kiểm soát chi phí và khó bảo đảm độ tin cậy.

Internal Developer Platform (IDP) có thể cung cấp các dịch vụ này như những sản phẩm self-service. Developer chọn capability và profile phù hợp từ service catalog, khai báo project, environment, owner và nhu cầu kỹ thuật; nền tảng kiểm tra policy, cấp phát resource, tạo identity và credential, đăng ký metadata, rồi trả về thông tin kết nối cùng hướng dẫn sử dụng. Platform team duy trì các integration, guardrail và mức hỗ trợ chung, còn application team sở hữu cách ứng dụng sử dụng dịch vụ và dữ liệu của mình.

“Theo nhu cầu” không có nghĩa là tạo một resource không giới hạn hoặc bỏ qua thiết kế. Một request cần chọn đúng loại dịch vụ, mức cách ly, capacity, độ bền dữ liệu, backup, SLO, quota và chi phí. Bài viết trình bày cách thiết kế danh mục database, cache, queue và object storage; mô hình chia sẻ hoặc dedicated; workflow provisioning; bảo mật và vòng đời; cùng ví dụ một ứng dụng đặt các dịch vụ phụ trợ qua IDP.

## Xem shared services như sản phẩm nền tảng

Shared service là năng lực được platform team cung cấp và duy trì để nhiều ứng dụng có thể sử dụng theo một hợp đồng nhất quán. Nó có thể là một cụm dùng chung nhiều tenant, một instance riêng cho project hoặc một dịch vụ managed do cloud provider vận hành. Điểm chung là developer không phải tự xử lý toàn bộ công việc nền tảng trước khi sử dụng.

Một shared service tốt cần có:

- **Use case rõ:** mô tả loại workload phù hợp và những trường hợp không nên dùng.
- **Service profile:** capacity, performance tier, durability, availability, quota và giới hạn.
- **Self-service contract:** catalog entry, API/schema, workflow tạo, thay đổi và xóa.
- **Security baseline:** identity, authorization, encryption, network boundary, secret handling và audit.
- **Operational model:** SLO, monitoring, backup, restore, patching, upgrade và incident response.
- **Ownership:** owner của platform capability, owner của instance và owner của dữ liệu ứng dụng.
- **Cost model:** estimate, tagging, showback/chargeback và chính sách vượt quota.
- **Lifecycle:** tạo, kết nối, rotate credential, mở rộng, backup, migrate, decommission và xóa dữ liệu.

Platform team cần công bố ranh giới trách nhiệm. Ví dụ, platform team có thể bảo đảm database service đạt availability target của control plane, nhưng application team vẫn chịu trách nhiệm thiết kế schema, query, index, transaction và hành vi khi database tạm thời không khả dụng. Tương tự, platform team vận hành queue broker nhưng application team phải xử lý duplicate message, retry và idempotency trong consumer.

## Chọn loại dịch vụ theo nhu cầu dữ liệu

Database, cache, queue và object storage giải quyết các vấn đề khác nhau. Không nên chọn dịch vụ chỉ vì nó đã có sẵn trong catalog hoặc vì một nhóm khác đang dùng.

| Loại dịch vụ | Mục đích chính | Ví dụ dữ liệu | Điều không nên giả định |
| --- | --- | --- | --- |
| Relational database | Dữ liệu có cấu trúc, quan hệ, transaction và constraint | Đơn hàng, thanh toán, hồ sơ nghiệp vụ | Không phải mọi workload đều cần một database riêng hoặc mọi query đều có thể mở rộng bằng cách tăng instance |
| Key-value / document database | Truy cập theo key hoặc dữ liệu linh hoạt theo document | Session, profile, metadata, trạng thái thiết bị | Schema linh hoạt không loại bỏ yêu cầu versioning, index và quản trị dữ liệu |
| Cache | Giảm độ trễ hoặc tải lên hệ thống nguồn | Kết quả query, session tạm, computed value | Cache không mặc nhiên là nơi lưu dữ liệu duy nhất hoặc có durability như database |
| Message queue | Tách producer khỏi consumer và xử lý công việc bất đồng bộ | Email job, task xử lý, command | Queue không tự bảo đảm exactly-once business effect |
| Event streaming | Phân phối và lưu luồng sự kiện cho nhiều consumer | Domain event, telemetry, change event | Stream khác queue ở retention, replay, partition và consumer model |
| Object storage | Lưu object lớn, file, backup và artifact | Ảnh, report, export, log archive | Object storage không có semantics transaction như relational database |

Trước khi tạo service, developer nên trả lời các câu hỏi về access pattern, kích thước dữ liệu, throughput, latency, consistency, retention, durability, recovery và mức độ quan trọng. Catalog có thể hướng dẫn bằng câu hỏi đơn giản và đề xuất profile, nhưng không nên che giấu trade-off kỹ thuật.

### Một số câu hỏi định hướng lựa chọn

- Dữ liệu có cần transaction đa bản ghi và constraint quan hệ không?
- Ứng dụng đọc/ghi theo key, query linh hoạt hay scan dữ liệu lớn?
- Dữ liệu có thể tái tạo từ nguồn khác không, hay cần durability cao?
- Có nhiều consumer cần đọc lại sự kiện trong một khoảng thời gian không?
- Cache có thể mất toàn bộ dữ liệu mà ứng dụng vẫn phục hồi được không?
- File có cần versioning, retention, lifecycle tier hoặc truy cập qua CDN không?
- Có yêu cầu data residency, encryption key riêng hoặc audit đặc biệt không?
- Ai sẽ chịu trách nhiệm backup, restore, schema migration và incident?

Nếu chưa rõ lựa chọn, platform catalog nên cung cấp hướng dẫn, ví dụ và đường liên hệ kiến trúc. Không nên để developer tự suy ra rằng “database” trong catalog có thể đáp ứng mọi mô hình lưu trữ.

## Thiết kế catalog cho database, cache, queue và object storage

Service catalog nên mô tả capability và profile theo ngôn ngữ của developer. Tên sản phẩm cloud hoặc loại instance có thể là chi tiết triển khai; người dùng trước hết cần biết họ nhận được semantics và mức hỗ trợ nào.

### Catalog entry và profile

Một entry có thể có:

| Trường | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `service_type` | `relational-database` | Loại capability |
| `provider` | `managed-postgresql` | Công nghệ hoặc implementation được platform hỗ trợ |
| `profile` | `standard-small` | Gói capacity và tính năng |
| `environment` | `development`, `staging`, `production` | Phạm vi được cấp |
| `availability_tier` | `standard`, `high-availability` | Mức availability được hỗ trợ |
| `durability` | `standard`, `multi-zone` | Mức bảo vệ dữ liệu được công bố |
| `backup_policy` | `daily-7d`, `continuous-35d` | Chính sách backup/retention |
| `network_mode` | `private-only` | Cách truy cập mạng |
| `owner_team` | `platform-data` | Nhóm vận hành capability |
| `support_tier` | `standard`, `critical` | Phạm vi hỗ trợ và escalation |
| `cost_model` | `hourly + storage + I/O` | Thành phần tính phí |
| `documentation` | Connection guide, runbook, limits | Hướng dẫn và giới hạn |

Profile nên phản ánh một tổ hợp đã được kiểm thử, không chỉ là nhãn giá. Ví dụ `database-standard-small` cần mô tả CPU/memory hoặc capacity tương đương, storage, connection limit, backup, availability, scaling boundary và cost estimate. Các con số cụ thể phụ thuộc provider và chính sách nội bộ; cần lấy từ catalog hiện hành.

### Tách capability khỏi implementation

Một ứng dụng có thể yêu cầu `relational-database` với profile `standard`, trong khi IDP quyết định implementation phù hợp với region và policy. Cách này giúp platform team đổi provider hoặc topology mà không buộc mọi ứng dụng viết lại logic provisioning.

Tuy nhiên, abstraction không nên che giấu semantics. Nếu một implementation không hỗ trợ extension, transaction isolation hoặc query behavior mà ứng dụng cần, catalog phải nói rõ. Abstraction nên chuẩn hóa phần chung và công bố phần khác biệt có ảnh hưởng tới ứng dụng.

Ví dụ catalog record minh họa:

```yaml
apiVersion: platform.example/v1
kind: ServiceOffering
metadata:
  id: postgres-standard
  displayName: Managed PostgreSQL - Standard
  ownerTeam: platform-data
spec:
  serviceType: relational-database
  profiles:
    - id: standard-small
      environments: [development, test, staging]
      backupPolicy: daily-7d
      networkMode: private-only
      availabilityTier: standard
    - id: production-ha
      environments: [production]
      backupPolicy: continuous-35d
      networkMode: private-only
      availabilityTier: multi-zone
  connection:
    delivery: secret-reference
  support:
    tier: standard
    documentation: /docs/platform/database/postgresql
```

Đây là ví dụ schema khái niệm. Profile production cần approval, quota và policy riêng; catalog thực tế cần mô tả rõ RPO/RTO, maintenance window, scaling, connection limit, encryption và các giới hạn provider.

## Chọn mô hình shared instance hay dedicated instance

Một quyết định quan trọng là nhiều ứng dụng dùng chung một service instance hay mỗi project được cấp instance riêng. Hai mô hình có trade-off về chi phí, isolation, vận hành và khả năng tùy biến.

| Tiêu chí | Shared instance / multi-tenant | Dedicated instance |
| --- | --- | --- |
| Chi phí cơ sở | Thường thấp hơn nhờ chia sẻ capacity | Cao hơn do có baseline riêng |
| Isolation | Phụ thuộc tenant boundary, database/schema/role và quota | Boundary mạnh hơn nếu account/network/credential riêng |
| Blast radius | Lỗi hoặc tải quá mức có thể ảnh hưởng nhiều tenant | Thường giới hạn trong một instance/project |
| Tùy biến | Hạn chế theo chuẩn chung | Có thể chọn profile và cấu hình riêng hơn |
| Vận hành | Tập trung, dễ chuẩn hóa nhưng cần quản lý contention | Nhiều instance, nhiều patch/backup/monitoring hơn |
| Scaling | Cần tính tổng tải và noisy neighbor | Dễ dự báo theo workload riêng nhưng tăng overhead |
| Phù hợp | Dev/test, workload nhỏ và có yêu cầu tương tự | Production quan trọng, dữ liệu nhạy cảm hoặc tải đặc thù |

Không có quy tắc “shared luôn rẻ hơn” nếu contention làm tăng incident hoặc buộc phải cấp dư capacity. Cũng không có quy tắc “dedicated luôn an toàn hơn” nếu identity, network và vận hành vẫn dùng chung không kiểm soát. Cần đánh giá isolation theo threat model, data classification và mức độ ảnh hưởng.

### Các tầng tenancy

Multi-tenancy có thể được thực hiện ở nhiều lớp:

- **Account/cluster tenancy:** tenant dùng chung control plane hoặc provider account.
- **Instance tenancy:** nhiều project dùng chung database server, cache cluster hoặc broker.
- **Database/schema tenancy:** tenant được tách bằng database, schema hoặc namespace logic.
- **Credential tenancy:** mỗi workload có principal và credential riêng.
- **Network tenancy:** traffic được giới hạn bằng private endpoint, security group hoặc network policy.
- **Quota tenancy:** giới hạn connection, memory, storage, request rate hoặc throughput theo tenant.

Một instance riêng nhưng dùng chung credential quản trị và network mở rộng vẫn có thể có rủi ro. Ngược lại, shared instance có tenant isolation tốt, role riêng, encryption và quota có thể phù hợp với workload non-production. Cần đánh giá toàn bộ boundary thay vì chỉ nhìn số instance.

## Cung cấp database theo nhu cầu

Database thường lưu dữ liệu có giá trị cao và có state lâu dài. Workflow provisioning cần đặc biệt chú ý identity, network, backup, restore, schema migration và ownership dữ liệu.

### Các quyết định trước khi tạo

Developer nên khai báo hoặc xác nhận:

- project, service owner và environment;
- database engine hoặc capability cần dùng;
- profile capacity và dự báo kích thước dữ liệu;
- availability tier và maintenance window;
- data classification và residency;
- backup policy, retention, RPO/RTO mục tiêu;
- network mode và consumer được phép kết nối;
- cost center, budget và quota;
- cách cấp credential và rotation.

Không nên mặc định tất cả database cần HA nhiều zone hoặc backup dài hạn. Development database có thể dùng profile nhỏ và backup ngắn; production database có thể yêu cầu HA, backup point-in-time, restore test và quy trình failover.

### Sau khi cấp phát

IDP cần trả về:

- resource ID và trạng thái provisioning;
- endpoint hoặc connection reference theo quyền;
- secret reference, không trả password dạng rõ trong portal/log;
- CA certificate hoặc hướng dẫn TLS nếu cần;
- database name, port và network requirements;
- quota, connection limit và profile;
- backup/restore policy;
- dashboard, runbook, support owner và hướng dẫn migration.

Application team chịu trách nhiệm schema, index, query, transaction, migration và xử lý lỗi kết nối trong ứng dụng. Platform team chịu trách nhiệm service control plane, patching, backup platform và availability theo hợp đồng. Ranh giới này phải được công bố trong service offering.

### Backup và restore

Backup chỉ có giá trị khi có thể phục hồi trong điều kiện cần thiết. Catalog nên công bố:

- tần suất backup và loại backup;
- retention period;
- khả năng point-in-time recovery;
- RPO và RTO mục tiêu;
- cách yêu cầu restore và ai được phê duyệt;
- nơi lưu backup và encryption key;
- tần suất restore test.

Developer không nên tự suy ra RPO/RTO từ việc “có backup”. Nếu ứng dụng cần RPO gần bằng zero hoặc phục hồi trong vài phút, phải chọn profile có khả năng đáp ứng và xác minh bằng test.

### Schema migration và lifecycle

Database resource có thể được cấp phát tự động, nhưng schema thường thuộc application team. Migration nên được version hóa, review và chạy theo quy trình release. Tránh thay đổi schema không tương thích trong một bước nếu nhiều phiên bản ứng dụng cùng chạy. Có thể dùng expand-and-contract: thêm cấu trúc tương thích, deploy ứng dụng đọc/ghi theo schema mới, chuyển dữ liệu rồi mới loại bỏ cấu trúc cũ.

Khi xóa database, workflow cần kiểm tra owner, environment, consumer, retention và backup/legal hold. Decommission không chỉ là xóa instance; còn có export, lưu trữ, thu hồi credential, xóa network rule, cập nhật catalog và xác minh dữ liệu đã được xử lý theo policy.

## Cung cấp cache theo nhu cầu

Cache giúp giảm độ trễ và tải lên database hoặc dịch vụ nguồn. Các hệ thống thường dùng Redis-compatible cache, in-memory cache hoặc managed cache cluster. Trước khi cấp cache, developer cần xác định dữ liệu có thể tái tạo không, TTL, eviction behavior, consistency requirement và cách ứng dụng hoạt động khi cache mất.

### Những câu hỏi thiết kế cache

- Cache lưu kết quả có thể tái tạo hay dữ liệu duy nhất?
- Key có namespace theo project/service không?
- TTL mặc định và invalidation strategy là gì?
- Workload cần memory, throughput, connection hay persistence nào?
- Eviction policy có thể làm mất dữ liệu đang được ứng dụng dựa vào không?
- Cache outage có làm database quá tải không?
- Có cần cluster/replication hoặc multi-zone không?
- Dữ liệu cache có chứa thông tin nhạy cảm không và retention bao lâu?

Cache thường nên được xem là dữ liệu có thể tái tạo. Nếu ứng dụng dùng cache làm nguồn dữ liệu duy nhất, cần xem lại thiết kế hoặc chọn một service có durability phù hợp. Persistence của cache không tự động tương đương backup và recovery của database.

### Cách ly và quota cache

Với shared cache, cần tách key namespace, credential, ACL và quota theo tenant. Một ứng dụng không được phép đọc hoặc xóa key của project khác. Giới hạn memory, connection, command rate và key cardinality giúp ngăn noisy neighbor.

Profile cache có thể khác nhau theo mục đích:

| Profile | Đặc điểm | Trường hợp phù hợp |
| --- | --- | --- |
| `cache-dev-small` | Dung lượng thấp, TTL ngắn, không cam kết persistence | Local integration và development |
| `cache-test` | Có reset dễ dàng, quota theo test run | Automated test |
| `cache-standard` | Capacity ổn định, metrics và eviction policy công bố | Workload staging/production nhỏ |
| `cache-ha` | Replication/failover theo service tier | Production cần availability cao |

Application team cần xử lý cache miss, timeout, eviction và cache outage. Không nên để cache là dependency bắt buộc mà không có fallback hoặc giới hạn tải lên hệ thống nguồn.

## Cung cấp queue và event streaming theo nhu cầu

Queue và event streaming giúp các thành phần giao tiếp bất đồng bộ, giảm coupling và hấp thụ biến động tải. Nhưng semantics của broker ảnh hưởng trực tiếp tới cách producer/consumer thiết kế ứng dụng.

### Phân biệt queue và stream

| Khía cạnh | Work queue | Event stream |
| --- | --- | --- |
| Mục đích | Phân phối công việc cho consumer | Phân phối chuỗi sự kiện cho một hoặc nhiều consumer |
| Message lifecycle | Thường được ack và loại khỏi hàng đợi logic sau xử lý | Có thể giữ theo retention để consumer đọc lại |
| Consumer model | Một task thường được một consumer xử lý tại một thời điểm | Consumer group hoặc nhiều subscriber có thể đọc độc lập |
| Replay | Có thể hạn chế hoặc cần cơ chế riêng | Thường là năng lực cốt lõi trong retention window |
| Ordering | Theo queue/partition hoặc cấu hình broker | Thường được bảo đảm trong phạm vi partition/key |
| Use case | Email, report job, background task | Domain event, audit event, change data stream |

Semantics thực tế phụ thuộc broker và cấu hình. Catalog cần nói rõ ordering, retention, delivery guarantee, maximum message size, retry, dead-letter handling và quota.

### Các quyết định khi tạo queue/topic

- tên và owner của queue/topic;
- project, environment và producer/consumer identity;
- retention hoặc visibility timeout;
- partition/shard và ordering key nếu có;
- throughput hoặc message rate dự kiến;
- message size và schema format;
- retry, dead-letter queue và redrive policy;
- encryption, network access và data classification;
- monitoring, lag/age threshold và alert owner;
- chi phí theo request, storage, throughput hoặc partition.

### Trách nhiệm của ứng dụng

Broker không bảo đảm một business operation chỉ xảy ra đúng một lần. Consumer có thể nhận message lặp do retry, timeout hoặc redelivery. Application team cần thiết kế idempotent handler, deduplication key, retry policy, poison message handling và xử lý message không hợp lệ.

Với event streaming, cần quản lý schema evolution. Thay đổi event contract nên tương thích với consumer cũ trong thời gian chuyển đổi. Có thể dùng schema registry hoặc contract validation để tránh producer phát event mà consumer không đọc được.

Platform team duy trì broker, availability, partition capacity, authentication, TLS và observability theo service tier. Application team sở hữu logic producer/consumer, xử lý lỗi và hành vi khi backlog tăng.

## Cung cấp object storage theo nhu cầu

Object storage phù hợp với file, ảnh, artifact, export, backup và dữ liệu lớn không cần semantics transaction của relational database. Nó thường tổ chức theo bucket/container và object key, kèm metadata, versioning, lifecycle rule và access policy.

### Các quyết định khi tạo bucket

- mục đích và loại dữ liệu;
- data classification và residency;
- public/private access;
- encryption at rest và key management;
- versioning và retention;
- lifecycle transition giữa storage tier;
- replication hoặc durability requirement;
- upload/download pattern và kích thước object;
- access log và audit;
- quota, cost center và budget.

Bucket nên private-by-default. Truy cập từ ứng dụng nên dùng workload identity hoặc role riêng; không nhúng access key dài hạn vào code hoặc image. Nếu cần chia sẻ file, dùng signed URL có thời hạn và scope cụ thể, hoặc một gateway có authorization phù hợp.

### Object lifecycle và data protection

Object storage có thể tích lũy chi phí do version, multipart upload chưa hoàn tất, snapshot hoặc object cũ không còn được dùng. Lifecycle rule có thể chuyển object sang tier lưu trữ rẻ hơn hoặc xóa sau retention period, nhưng cần kiểm tra yêu cầu nghiệp vụ và legal hold.

Versioning hỗ trợ phục hồi thao tác ghi đè hoặc xóa nhầm, nhưng cũng làm tăng storage cost. Retention lock có thể bảo vệ dữ liệu khỏi xóa sớm nhưng cần được thiết kế cùng quy trình decommission. Không nên bật public access để đơn giản hóa tích hợp; hãy dùng private endpoint, identity và signed access.

## Workflow self-service thống nhất

Developer nên tạo các dịch vụ phụ trợ qua một workflow nhất quán, dù implementation phía sau khác nhau. Một workflow chuẩn:

1. Chọn service type từ catalog.
2. Chọn project, environment, owner và profile.
3. Khai báo capacity, retention, availability và access pattern cần thiết.
4. Xem cost estimate, quota và các điều kiện policy.
5. Gửi request; IDP xác thực identity và quyền.
6. Policy engine kiểm tra data classification, network, budget, region và approval.
7. Provisioning controller tạo resource và cấu hình tenant/identity.
8. Secret broker cấp credential hoặc secret reference theo workload identity.
9. Catalog đăng ký resource, owner, dependency và lifecycle.
10. Developer nhận endpoint/reference, connection guide, dashboard và runbook.
11. Workflow theo dõi trạng thái, usage, cost, backup và renewal.
12. Khi hết nhu cầu, decommission theo retention và cleanup policy.

```mermaid
flowchart TD
    A[Developer chọn capability] --> B[Chọn project, environment, profile]
    B --> C[Validate schema và quota]
    C --> D[Cost estimate và policy evaluation]
    D --> E{Approval cần thiết?}
    E -->|Có| F[Review và approve]
    E -->|Không| G[Provisioning controller]
    F --> G
    G --> H[Tạo resource và tenant boundary]
    H --> I[Cấp workload identity và secret reference]
    I --> J[Đăng ký catalog và observability]
    J --> K[Trả endpoint, guide và trạng thái]
    K --> L[Monitor, backup, scale và cost]
    L --> M[Renew hoặc decommission]
```

### API và resource model

API nên biểu diễn service instance như một resource có lifecycle. Ví dụ request tạo database:

```http
POST /v1/shared-services
Idempotency-Key: 7f31d9...
Content-Type: application/json
```

```json
{
  "serviceType": "relational-database",
  "offering": "postgres-standard",
  "profile": "standard-small",
  "project": "payments",
  "environment": "development",
  "ownerTeam": "payments-platform",
  "purpose": "Ledger API integration testing",
  "dataClassification": "internal",
  "backupPolicy": "daily-7d"
}
```

API có thể trả `202 Accepted` cùng operation ID nếu provisioning bất đồng bộ:

```json
{
  "serviceInstanceId": "db-payments-dev-01",
  "operationId": "op-01JXYZ",
  "status": "PROVISIONING",
  "statusUrl": "/v1/operations/op-01JXYZ"
}
```

Khi hoàn tất, developer có thể truy vấn service instance để nhận connection reference, profile, endpoint được phép xem và hướng dẫn. Không trả password hoặc private key dạng rõ trong response dài hạn. API cần hỗ trợ idempotency, authorization, pagination, versioning, async status và audit.

### Idempotency và xử lý lỗi

Nếu client timeout sau khi gửi request, nó có thể gửi lại. `Idempotency-Key` giúp tránh tạo hai database hoặc hai bucket cho cùng một yêu cầu. Operation record cần lưu trạng thái từng bước, lỗi, retryability và resource đã tạo một phần.

Nếu provisioning thất bại sau khi tạo resource provider nhưng trước khi cập nhật catalog, controller phải reconcile để tìm và xử lý resource mồ côi. Không nên trả `FAILED` rồi bỏ lại resource tính phí mà không có owner. Workflow cần có trạng thái partial failure và cơ chế retry/cleanup có thể quan sát.

## Bảo mật và quản lý truy cập

Shared services thường chứa hoặc xử lý dữ liệu quan trọng. Security baseline phải được áp dụng ở cả control plane và data plane.

### Identity và credential

- dùng workload identity riêng cho mỗi ứng dụng hoặc service instance;
- ưu tiên credential ngắn hạn và rotation tự động;
- tách credential theo environment và tenant;
- giới hạn quyền database role, cache ACL, queue/topic permission và bucket policy;
- không dùng admin credential cho ứng dụng;
- không lưu secret trong source code, image, log hoặc catalog metadata;
- audit thao tác cấp, đọc, rotate và revoke credential.

### Network và encryption

- private endpoint hoặc network path được quản lý;
- default-deny và allowlist theo workload/project;
- TLS cho kết nối client tới service;
- encryption at rest với key policy phù hợp;
- tách public access khỏi quyền nội bộ;
- giới hạn egress và quản lý DNS/endpoint;
- đánh giá data residency và cross-region replication.

### Tenant isolation

Với shared instance, cần kiểm tra role/database/schema/ACL/namespace/topic/bucket boundary tùy service. Không chỉ dựa vào prefix tên resource. Cần test rằng tenant A không thể đọc, ghi hoặc xóa dữ liệu tenant B qua API, query, wildcard permission hoặc credential bị lộ.

Với dedicated instance, vẫn cần tách identity và network. Một instance riêng không tự bảo vệ nếu admin credential được dùng chung hoặc endpoint mở công khai.

## Reliability, backup và vận hành

Mỗi offering cần công bố mức hỗ trợ vận hành để developer biết điều gì được bảo đảm. Không nên quảng bá “managed” mà không nêu phạm vi quản lý.

### Service tier và SLO

Ví dụ phân tầng:

| Tier | Mục tiêu | Hỗ trợ thường gặp |
| --- | --- | --- |
| Development | Chi phí thấp, dễ reset, không dùng cho dữ liệu quan trọng | Best effort, backup hạn chế hoặc không có |
| Standard | Phù hợp workload nội bộ thông thường | Monitoring, backup theo profile, hỗ trợ trong giờ làm việc hoặc theo thỏa thuận |
| Production HA | Availability và recovery cao hơn | Multi-zone/failover, backup nâng cao, alert và escalation |
| Critical | Workload trọng yếu với yêu cầu đặc thù | SLO/RPO/RTO riêng, capacity planning, incident coordination và review định kỳ |

Các mức availability, RPO/RTO và support hours cần được định nghĩa bằng số liệu và hợp đồng thực tế. Một service tier không thể chỉ là tên marketing.

### Phân chia trách nhiệm vận hành

| Hoạt động | Platform team | Application team |
| --- | --- | --- |
| Provisioning API và control plane | Vận hành và nâng cấp | Sử dụng theo contract |
| Provider/broker/database service | Patch, capacity, availability theo offering | Chọn profile và tuân thủ giới hạn |
| Identity, network và secret integration | Cung cấp cơ chế, policy và audit | Khai báo principal/consumer và bảo vệ cách sử dụng |
| Schema và query | Cung cấp guidance/tooling nếu có | Thiết kế, migration và tối ưu |
| Message producer/consumer | Vận hành broker, metrics và delivery semantics | Idempotency, retry, schema và business handling |
| Cache behavior | Vận hành cache tier | TTL, invalidation, fallback và cache stampede control |
| Object access pattern | Vận hành storage service | Key layout, retention yêu cầu và xử lý file |
| Backup/restore | Thực hiện theo service tier và kiểm tra nền tảng | Yêu cầu restore, xác minh dữ liệu ứng dụng và test recovery |
| Incident | Xử lý platform failure | Xử lý ứng dụng, query, consumer và data correctness |

Ranh giới phải được mô tả rõ trong runbook và support catalog. Ví dụ, platform team có thể khôi phục database instance, nhưng application team cần xác minh dữ liệu nghiệp vụ và tính nhất quán sau restore.

## Capacity, quota và cost management

Shared service giúp tận dụng capacity nhưng có nguy cơ noisy neighbor và chi phí khó phân bổ. IDP cần cung cấp quota theo tenant và telemetry đủ chi tiết.

### Quota theo loại dịch vụ

| Dịch vụ | Quota gợi ý |
| --- | --- |
| Database | Số instance/database, storage, connection, IOPS, backup retention và compute profile |
| Cache | Memory, connection, command rate, key count hoặc throughput |
| Queue | Queue/topic count, message rate, retention, message size và consumer count |
| Event stream | Partition, retention, throughput, consumer group và storage |
| Object storage | Bucket count, capacity, request rate, egress, version count và retention |

Quota nên có mức mặc định, ngưỡng cảnh báo và quy trình xin tăng. Khi từ chối request, API cần nêu quota nào bị vượt, mức đang dùng, giới hạn và owner có thể yêu cầu điều chỉnh.

### Ước tính và phân bổ chi phí

Cost preview nên tách:

- compute hoặc capacity baseline;
- storage và backup;
- request/transaction/IOPS/throughput;
- network transfer và egress;
- license và support tier;
- observability và platform overhead.

Showback có thể bắt đầu bằng cách gắn `project`, `owner_team`, `environment`, `service_instance_id` và `cost_center` vào resource. Với shared instance, cần chọn quy tắc phân bổ: theo quota reserved, actual usage, request count, storage, connection hoặc mô hình kết hợp base fee và usage. Phương pháp phải được công bố để team hiểu chi phí và không bị bất ngờ.

Ví dụ, một shared queue cluster có phí nền tảng chung và chi phí biến đổi theo throughput/storage. Có thể phân bổ base cost theo số tenant active, còn variable cost theo usage. Nếu chỉ chia đều, tenant tải cao có thể được trợ giá; nếu chỉ tính usage, platform team có thể không thu hồi được chi phí capacity dự phòng. Cần cân bằng giữa tính công bằng, khả năng đo và độ phức tạp.

## Lifecycle: thay đổi, rotate, backup và decommission

Service instance không kết thúc sau khi tạo. Nó cần workflow cho các thay đổi vòng đời:

- scale up/down hoặc đổi profile;
- thêm consumer, role hoặc bucket policy;
- rotate credential và certificate;
- đổi backup/retention policy;
- migrate provider hoặc region;
- restore dữ liệu;
- decommission và xóa dữ liệu.

Các operation có thể ảnh hưởng dữ liệu hoặc kết nối cần preview, approval và plan tương ứng. Ví dụ đổi database profile có thể yêu cầu restart hoặc replacement; đổi queue partition có thể ảnh hưởng ordering; thay cache topology có thể làm mất cache; đổi bucket encryption key có thể cần re-encryption.

Decommission cần xác nhận owner, consumer, retention, backup/legal hold, export và quyền. Sau khi ngừng sử dụng, thu hồi credential, xóa network access, xử lý resource và cập nhật catalog. Không xóa instance chỉ vì repository đã archive nếu vẫn còn consumer hoặc dữ liệu cần giữ.

## Ví dụ end-to-end: ứng dụng payments dùng bốn shared services

Một team xây dựng `payments-api` cần database giao dịch, cache cho dữ liệu đọc, queue để xử lý thông báo và object storage cho báo cáo xuất ra.

1. **Khám phá:** developer tìm các offering trong catalog, đọc profile, giới hạn, support tier và cost estimate.
2. **Database:** chọn PostgreSQL standard cho development và profile HA cho production; khai báo owner, data classification, backup và network mode.
3. **Cache:** chọn cache profile phù hợp với dữ liệu có thể tái tạo, đặt TTL và memory quota; ứng dụng có fallback về database.
4. **Queue:** chọn work queue cho notification task, khai báo retry, dead-letter policy, message size và consumer identity.
5. **Object storage:** tạo bucket private cho report, bật encryption, lifecycle và access role riêng.
6. **Policy:** IDP kiểm tra project membership, environment, quota, budget, data classification, region và approval.
7. **Provisioning:** controller tạo resources, tenant boundary, network rule, identity và secret reference.
8. **Catalog:** mỗi instance được đăng ký với owner, dependency, endpoint reference, profile, lifecycle và runbook.
9. **Integration:** application team dùng workload identity, TLS và connection reference; không hard-code credential.
10. **Operation:** platform team giám sát service tier, backup, capacity và broker/database health; application team theo dõi query, cache hit, queue lag và business behavior.
11. **Cost:** dashboard hiển thị chi phí theo service instance và project; cảnh báo khi quota hoặc budget gần ngưỡng.
12. **Retirement:** khi ứng dụng ngừng dùng queue hoặc database, team xác nhận consumer, retention và export; IDP thu hồi credential và decommission theo policy.

Trong mô hình này, developer có thể tự phục vụ các dịch vụ phổ biến bằng một quy trình thống nhất. Platform team kiểm soát implementation và vận hành năng lực dùng chung, còn application team hiểu rõ semantics, giới hạn và trách nhiệm đối với dữ liệu của mình.

## Đo lường chất lượng shared services

Đánh giá shared services cần đo cả khả năng self-service, độ tin cậy, hiệu quả sử dụng và chi phí.

| Nhóm | Chỉ số | Câu hỏi |
| --- | --- | --- |
| Discovery | Tỷ lệ tìm thấy offering phù hợp, time to select | Developer có chọn đúng dịch vụ không? |
| Provisioning | Time to ready, provisioning success rate, partial failure | Resource có được cấp nhanh và đúng không? |
| Reliability | Availability, latency, error rate, failover success | Offering đáp ứng service tier không? |
| Data protection | Backup success, restore test success, policy violations | Dữ liệu có thể được bảo vệ và phục hồi không? |
| Isolation | Cross-tenant access test, noisy-neighbor incidents | Tenant boundary có hiệu quả không? |
| Adoption | Active instances, workload coverage, self-service completion | Các nhóm có sử dụng capability không? |
| Cost | Cost per instance/tenant, cost per operation, idle capacity | Chi phí có minh bạch và phù hợp không? |
| Operations | Incident rate, MTTR, patch compliance, orphaned resources | Nền tảng có vận hành bền vững không? |
| Developer experience | Ticket rate, time to connect, satisfaction/task completion | Người dùng có tích hợp dịch vụ dễ dàng không? |

Không nên dùng số instance được tạo làm thước đo duy nhất. Một offering có thể được tạo nhiều nhưng ít sử dụng, hoặc tạo nhanh nhưng không có backup/owner đúng. Kết hợp metric kỹ thuật với phản hồi developer và dữ liệu chi phí để quyết định cải thiện catalog, profile hay workflow.

## Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Coi mọi loại dữ liệu đều phù hợp với một database | Workload có access pattern không phù hợp, chi phí cao | Hướng dẫn chọn theo transaction, query, retention và durability |
| Dùng cache làm nguồn dữ liệu duy nhất mà không có durability phù hợp | Mất dữ liệu khi cache restart hoặc failover | Xem cache là dữ liệu tái tạo hoặc chọn service lưu trữ đúng semantics |
| Nhầm queue với event stream | Mất khả năng replay hoặc consumer semantics không phù hợp | Công bố delivery, retention, ordering và consumer model |
| Dùng shared instance mà không có tenant quota | Noisy neighbor và rủi ro truy cập chéo | Tách identity, ACL, quota và network boundary |
| Dùng dedicated instance nhưng credential chung | Mất isolation ở lớp truy cập | Credential riêng và least privilege |
| Cấp endpoint nhưng không có connection guide | Developer tự đoán TLS, role và network | Trả connection reference, guide, limits và runbook |
| Trả password trong API response hoặc log | Lộ credential | Secret reference và workload identity |
| Gọi database managed nhưng không nói RPO/RTO | Developer hiểu sai trách nhiệm phục hồi | Công bố backup, restore và service tier |
| Tạo resource không có owner hoặc cost center | Resource orphan và chi phí không phân bổ | Bắt buộc ownership metadata khi request |
| Không có idempotency/reconciliation | Retry tạo duplicate hoặc để lại resource một phần | Operation record, idempotency key và cleanup/reconcile |
| Không có decommission workflow | Dữ liệu, credential và chi phí tồn tại sau khi ngừng dùng | Lifecycle và retention policy rõ |

## Checklist trước khi phát hành một shared service offering

Trước khi đưa database, cache, queue hoặc object storage vào catalog, platform team nên xác nhận:

- use case, semantics và giới hạn của offering được mô tả;
- profile có capacity, availability, durability, quota và cost model;
- shared/dedicated tenancy và tenant isolation được đánh giá;
- API/schema hỗ trợ create, describe, update, renew và decommission;
- workflow có identity, policy, idempotency và reconciliation;
- endpoint/credential được cấp qua secret reference hoặc workload identity;
- network, TLS, encryption và audit được cấu hình;
- backup/restore, retention và SLO được công bố đúng phạm vi;
- owner của platform instance và application data được phân định;
- dashboard, alert, runbook và support escalation có sẵn;
- cost allocation, showback/chargeback và budget alert được thiết kế;
- migration, rotation, scale và deletion có quy trình;
- catalog metadata và tài liệu đủ để developer tự tích hợp.

Shared services trở thành năng lực hữu ích của IDP khi developer có thể chọn đúng database, cache, queue hoặc object storage theo nhu cầu và nhận được một dịch vụ đã có identity, policy, vận hành, chi phí và vòng đời rõ ràng. Việc chuẩn hóa hợp đồng self-service giúp các nhóm ứng dụng tập trung vào logic sản phẩm, trong khi platform team duy trì chất lượng và khả năng kiểm soát của những năng lực dữ liệu dùng chung.
