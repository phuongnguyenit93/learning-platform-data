# Xử lý thay đổi phiên bản và khả năng tương thích với ứng dụng

> **Chương:** Dịch vụ phụ trợ  
> **Ngữ cảnh module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM — thiết kế Internal Developer Platform như một sản phẩm nội bộ giúp developer tự tạo dịch vụ, cấp tài nguyên và triển khai qua golden paths; tích hợp service catalog, software template, self-service API, guardrails, vận hành và đo trải nghiệm nhà phát triển.  
> **Trọng tâm:** Quản lý thay đổi phiên bản của database, cache, queue/event stream, object storage, provider API, client library và hợp đồng kết nối; bảo đảm ứng dụng có thể nâng cấp, vận hành và chuyển đổi theo lộ trình được hỗ trợ.  
> **Quy ước:** Tên phiên bản, API, engine, lịch hỗ trợ và số liệu trong bài là ví dụ giả định nhằm minh họa cách thiết kế; không phải ma trận tương thích hoặc cam kết của một vendor cụ thể.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt version của **offering, provider adapter, engine, protocol, client/driver, schema dữ liệu, API contract và runtime**.
2. Giải thích backward compatibility, forward compatibility, wire compatibility, source/binary compatibility, behavioral compatibility và data-format compatibility.
3. Xây compatibility matrix giữa service offering, engine/provider version, ứng dụng, driver/SDK, schema và environment.
4. Thiết kế version policy cho IDP: supported, deprecated, end-of-support, end-of-life và exception.
5. Phân biệt nâng cấp patch/minor/major với thay đổi cấu hình hoặc migration dữ liệu; không dựa riêng vào số SemVer để đo mức rủi ro.
6. Thiết kế database schema migration theo expand-contract, backward-compatible reads/writes và kế hoạch xử lý dữ liệu.
7. Quản lý version của message/event schema, consumer/producer và object formats để tránh phá vỡ consumer cũ.
8. Đánh giá thay đổi protocol, authentication, TLS, IAM, endpoint, quotas và behavior của provider.
9. Tổ chức rollout theo giai đoạn, canary, compatibility tests, rollback/forward-fix và quan sát sau phát hành.
10. Quản lý shared services có nhiều consumer, xác định blast radius và lịch nâng cấp an toàn.
11. Thiết kế deprecation/communication/migration assistance để developer có đủ thời gian chuyển đổi.
12. Đo tỷ lệ workload tương thích, upgrade completion, incident, version drift và thời gian duy trì phiên bản cũ.
13. Định nghĩa trách nhiệm giữa application owner, platform owner, DBA/SRE, security và provider.
14. Xây dựng golden path giúp developer chọn phiên bản được hỗ trợ, nâng cấp và xác minh ứng dụng hoạt động sau thay đổi.

## 1. Vì sao thay đổi phiên bản là một năng lực sản phẩm?

Một developer tạo PostgreSQL hoặc queue qua IDP và triển khai ứng dụng thành công. Sau vài tháng, nền tảng cần nâng engine để nhận bản vá bảo mật, thay provider API, cập nhật driver mặc định hoặc bỏ một phiên bản sắp hết hỗ trợ.

Nếu IDP chỉ đổi cấu hình provider rồi triển khai, ứng dụng có thể hỏng vì:

- SQL behavior, extension hoặc default config đã thay đổi.
- Driver không còn tương thích với engine hoặc TLS policy mới.
- Message producer phát schema mới nhưng consumer cũ không đọc được.
- Consumer mới giả định field đã có trong message, trong khi producer cũ chưa phát.
- Cache serialization format thay đổi, hai phiên bản app đọc/ghi khác nhau.
- Object key, metadata hoặc compression format thay đổi mà batch job cũ không hiểu.
- IAM auth, certificate, endpoint hoặc token audience thay đổi.
- Một shared instance được nâng cấp trong khi nhiều team vẫn chạy client version cũ.
- Rollback application không thể khôi phục schema hoặc dữ liệu đã biến đổi.
- Catalog vẫn cho tạo instance với version không còn được vá.

Đây là vấn đề **quản trị hợp đồng giữa các thành phần**, không đơn giản là “chọn phiên bản mới nhất”.

### 1.1. Những version có thể xuất hiện trong một hành trình

Ví dụ order-api sử dụng PostgreSQL:

| Lớp | Ví dụ version | Ai quản lý chính |
| --- | --- | --- |
| Service offering | postgresql-production-v2 | Platform product owner |
| Provider adapter/IaC module | db-module-4.3 | Platform engineering |
| Managed engine | PostgreSQL 16.x | DBA/provider/platform |
| Database schema | orders-schema-27 | Application/data owner |
| SQL driver | JDBC 42.x hoặc client tương đương | Application team |
| Runtime | Java 21 | Application team/platform runtime |
| TLS/auth profile | tls-policy-3, IAM profile | Platform/security |
| Backup format/policy | backup-policy-5 | Data platform/SRE |
| Application release | order-api-2026.12 | Application team |

Một thay đổi ở bất kỳ lớp nào cũng có thể ảnh hưởng lớp khác. Nâng engine không nhất thiết đòi nâng schema ngay, nhưng có thể buộc nâng driver hoặc thay đổi auth. Nâng offering có thể đổi preset, quota hoặc support contract dù engine không đổi.

### 1.2. Version mới không tự động tốt hơn cho mọi consumer

Bản mới có thể:

- Khắc phục CVE hoặc lỗi correctness.
- Tăng hiệu năng hoặc hỗ trợ feature.
- Loại bỏ behavior cũ không an toàn.
- Thay đổi defaults hoặc protocol.
- Tăng yêu cầu CPU/memory hoặc license.
- Yêu cầu schema migration không thể đảo ngược.
- Không tương thích với một driver cũ còn được nhiều app sử dụng.

IDP cần biết **ai bị ảnh hưởng và vì sao**, trước khi thay đổi một default hoặc loại bỏ version.

## 2. Phân loại các dạng tương thích

### 2.1. Các khái niệm chính

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Backward compatibility** | Thành phần mới có hỗ trợ client/data contract cũ không? | Engine mới vẫn chấp nhận SQL/client behavior cũ |
| **Forward compatibility** | Thành phần cũ có bỏ qua/hiểu được dữ liệu do thành phần mới tạo không? | Consumer cũ bỏ qua field event mới không bắt buộc |
| **Wire compatibility** | Hai phía có trao đổi được qua protocol/network không? | Driver cũ vẫn handshake TLS và giao thức DB mới |
| **Source compatibility** | Source code cũ có build được với library mới? | SDK bỏ method đã deprecated |
| **Binary compatibility** | Artifact đã build có chạy với library/runtime mới? | ABI/API binary thay đổi |
| **Behavioral compatibility** | Cùng request có còn cùng ý nghĩa/side effects? | Default isolation/transaction semantics đổi |
| **Data-format compatibility** | Dữ liệu cũ và mới có thể đọc/ghi đúng không? | JSON/Avro/Protobuf/serialized cache payload |
| **Operational compatibility** | Runbook, backup, monitoring, IAM có còn hoạt động? | Restore tool không hỗ trợ engine version mới |
| **Policy compatibility** | Version mới còn nằm trong data/security policy? | TLS/auth profile bắt buộc được hỗ trợ |

### 2.2. Backward và forward compatibility phụ thuộc vai trò

Với producer/consumer:

- **Backward-compatible producer change:** consumer cũ vẫn hiểu message mới được phát.
- **Forward-compatible consumer change:** consumer mới vẫn hiểu message cũ đang tồn tại.
- Một thay đổi có thể đáp ứng một chiều nhưng không đáp ứng chiều còn lại.

Ví dụ thêm một optional field vào JSON message thường dễ tương thích hơn đổi kiểu field hiện có hoặc đổi nghĩa của field. Tuy vậy, consumer có thể reject unknown fields; vì vậy **“thêm field luôn an toàn” không phải quy tắc phổ quát**.

### 2.3. Semantic versioning là tín hiệu, không phải bằng chứng

SemVer thường mô tả version MAJOR.MINOR.PATCH và ý nghĩa thay đổi API theo quy ước dự án. Nhưng:

- Provider có thể không tuân theo SemVer.
- Một patch có thể thay behavior do security hardening.
- Minor release có thể thay default config hoặc yêu cầu migration.
- API ổn định nhưng engine data format vẫn cần upgrade.
- Client version có thể có ma trận tương thích riêng.
- Managed service có thể tự cập nhật patch mà không cho pin chính xác mọi build.

Do đó IDP cần kết hợp version label với **release notes, compatibility matrix, tested combinations, policy và risk classification**.

### 2.4. Compatibility không chỉ là “app start thành công”

Một app có thể start nhưng:

- Ghi dữ liệu sai do serialization hoặc transaction behavior.
- Bỏ qua event hoặc xử lý trùng.
- Không phục hồi sau failover.
- Dùng fallback auth không còn được policy cho phép.
- Query chạy nhưng latency vượt SLO.
- Backup mới không restore được bằng công cụ cũ.

Điều kiện tương thích phải xét **correctness, security, reliability và performance**, không chỉ process health.

## 3. Phân biệt version của offering, engine và application

IDP nên cho người dùng chọn **offering version được hỗ trợ**, không nhất thiết phơi toàn bộ build provider.

| Version dimension | Ví dụ | Thay đổi có thể tác động |
| --- | --- | --- |
| Offering contract | postgresql-dev-standard/v2 | Scope, defaults, quotas, support, API |
| Provider adapter | managed-db-adapter/v5 | Provision/update/backup operations |
| IaC/operator | module/chart/controller release | Reconciliation và resource lifecycle |
| Engine/server | PostgreSQL 15 → 16 | SQL, extensions, query planner, auth |
| Protocol | wire protocol/TLS/auth | Handshake, connection behavior |
| Client/driver | JDBC/Node/Python driver | Encoding, pooling, retries, auth |
| Schema | database schema v27 → v28 | Tables, constraints, migrations |
| Data serialization | message/object format v1 → v2 | Payload decoding và replay |
| Runtime | JVM/Node/Python | SDK support, TLS, native dependencies |
| Policy bundle | backup/IAM/network policy | Quyền, retention, security baseline |

### 3.1. Một release có thể gồm nhiều version

Một offering PostgreSQL Production v2 có thể pin engine major 16, một dải patch được provider quản lý, adapter v5, backup policy v4 và TLS profile v3. Người dùng nên thấy các phần ảnh hưởng hợp đồng và cách chúng được cập nhật.

Không cần phơi mọi internal module hash trong UI; nhưng metadata/audit phải giữ được thông tin cần để điều tra.

### 3.2. Pinning và managed patching

Có hai quyết định khác nhau:

- **Pin major/minor:** giữ compatibility line trong một thời gian, nhận patch theo policy.
- **Pin exact patch:** kiểm soát rất chặt nhưng có thể bỏ lỡ security fix và tạo toil.
- **Provider-managed patch window:** provider tự nâng patch trong phạm vi được công bố.
- **Automatic major upgrade:** rủi ro lớn hơn, thường cần migration và consumer validation.

Offering cần nói rõ version nào user chọn, phần nào platform/provider tự quản lý, thời điểm thông báo và quyền trì hoãn hợp lệ.

### 3.3. Catalog cần hiển thị supported versions

Ví dụ metadata minh họa:

~~~yaml
apiVersion: platform.example.org/v1
kind: ServiceOffering
metadata:
  id: postgresql-production-standard
  version: "2"
spec:
  engine:
    family: postgresql
    supportedMajors: [15, 16]
    recommendedMajor: 16
    patching: provider-managed-with-notice
  clientCompatibility:
    testedDrivers:
      - family: jdbc
        range: "42.x"
      - family: node-postgres
        range: "8.x"
  schema:
    migrationMode: application-owned
  dataProtection:
    backupPolicy: postgres-production-v4
  lifecycle:
    deprecatedVersions:
      - major: 14
        endOfSupport: "2027-06-30"
  support:
    owner: platform-data
~~~

Đây là cấu trúc ví dụ. Các range và ngày phải được xác minh từ vendor/provider, release plan và năng lực vận hành trước khi công bố.

## 4. Compatibility matrix: biết ứng dụng nào bị ảnh hưởng

Không nên nâng cấp shared service dựa trên một ứng dụng mẫu. Một service instance có thể có nhiều consumers, mỗi consumer dùng driver, runtime, schema và release cadence khác nhau.

### 4.1. Một ma trận tối thiểu

| Resource/offering | Engine version | App/consumer | Client/driver | Schema/protocol | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| db-orders-prod | PostgreSQL 15 | order-api | JDBC 42.x | orders schema 27 | Supported/tested |
| db-orders-prod | PostgreSQL 15 | billing-worker | JDBC 42.x | billing schema 12 | Supported/tested |
| queue-media | Broker 3.x | media-worker | client 2.x | event v1 | Supported |
| queue-media | Broker 3.x | media-api | client 1.x | event v1 | Legacy but supported |
| cache-catalog | Cache engine 7.x | catalog-api | client 5.x | payload v2 | Supported |
| bucket-invoices | Object API profile 2 | invoice-service | SDK 3.x | invoice format v4 | Supported |

Ma trận thật nên lấy từ service catalog, deployment inventory, binding records và dependency metadata. Một spreadsheet thủ công có thể là bước đầu, nhưng dễ stale nếu không có owner cập nhật.

### 4.2. Phân loại trạng thái tương thích

- **Tested:** tổ hợp đã được test trong môi trường/phiên bản được ghi.
- **Supported:** tổ hợp nằm trong support contract, có owner/runbook.
- **Compatible by contract:** đáp ứng tiêu chuẩn nhưng chưa test mọi patch combination.
- **Deprecated:** còn chạy nhưng không nên dùng mới; có deadline chuyển.
- **Unsupported:** ngoài phạm vi hỗ trợ; có thể vẫn chạy nhưng không có cam kết.
- **Blocked:** vi phạm policy/security hoặc known incompatibility.
- **Unknown:** chưa có đủ inventory/bằng chứng; cần review.

Không gộp Unknown thành Compatible chỉ vì chưa thấy lỗi.

### 4.3. Truy xuất consumer trước thay đổi

Một IDP có thể xây dependency graph:

~~~mermaid
flowchart TD
    O["Offering: PostgreSQL Production v2"] --> R["Instance: db-orders-prod"]
    R --> B1["Binding: order-api"]
    R --> B2["Binding: billing-worker"]
    B1 --> A1["Deployment: order-api 2026.12"]
    B2 --> A2["Deployment: billing-worker 2026.11"]
    A1 --> D1["JDBC driver 42.x / schema 27"]
    A2 --> D2["JDBC driver 42.x / schema 12"]
    R --> P["Backup policy v4 / IAM profile v3"]
~~~

Khi đổi engine, platform team có thể tìm tất cả consumer, version, owner và mức criticality trước khi lập kế hoạch. Nếu dependency graph không đầy đủ, phải công bố uncertainty và bổ sung inventory.

### 4.4. Trường hợp resource shared

Với một shared DB/cluster, không thể chỉ kiểm tra app owner của instance nếu nhiều binding tồn tại. Nâng engine có thể phá một consumer cũ không còn deployment active nhưng vẫn có scheduled job hoặc DR process.

Cần inventory theo:

- Binding hiện tại và lịch sử có liên quan.
- Runtime deployments và batch/scheduled jobs.
- Client/driver version trong image/artifact.
- Schema và message versions còn được đọc.
- Backup/restore tools tương thích.
- Monitoring/agent/operator.
- Support owner và người xác nhận.

## 5. Version policy trong service catalog

Một offering cần quy định **version lifecycle** và cách developer hành động.

### 5.1. Các trạng thái vòng đời version

| Trạng thái | Ý nghĩa | Quyền tạo mới | Hỗ trợ |
| --- | --- | --- | --- |
| **Preview** | Đang thử nghiệm, giới hạn | Chỉ nhóm/pilot đủ điều kiện | Best effort hoặc theo pilot |
| **Supported** | Được kiểm thử và có owner/runbook | Được phép theo scope | Theo support contract |
| **Recommended** | Phiên bản ưu tiên hiện tại | Default cho workload mới | Supported |
| **Deprecated** | Không còn khuyến nghị; có thời gian chuyển | Chặn hoặc hạn chế tạo mới | Có kế hoạch migration |
| **End of Support** | Không còn hỗ trợ tiêu chuẩn | Không tạo mới | Chỉ ngoại lệ theo policy |
| **End of Life (EOL)** | Không còn vận hành theo hợp đồng | Không tạo mới/không gia hạn | Có thể buộc migration/retire |
| **Blocked** | Có rủi ro hoặc vi phạm policy | Không cho dùng theo phạm vi | Incident/security process |

### 5.2. Deprecated khác EOL

**Deprecated** là tín hiệu và thời gian chuẩn bị chuyển đổi. **EOL** là mốc kết thúc hỗ trợ được công bố. Một version có thể tiếp tục chạy sau EOL nhưng rủi ro vận hành, security và provider support đã khác.

Đừng đặt một version thành EOL mà không có thông báo, inventory consumers, migration path và escalation cho trường hợp chưa thể chuyển.

### 5.3. Version lifecycle metadata

~~~yaml
# Ví dụ metadata version lifecycle cho service catalog.
versionPolicy:
  currentRecommended: "16"
  supported:
    - version: "15"
      supportUntil: "2027-06-30"
    - version: "16"
      supportUntil: "2028-06-30"
  deprecated:
    - version: "14"
      deprecatedAt: "2026-12-01"
      endOfSupport: "2027-06-30"
  blocked:
    - version: "13"
      reason: "outside-security-support-window"
  migration:
    guide: "docs/postgresql/upgrade-14-to-16"
    assistedPath: "platform-data-help"
~~~

Ngày và version ở đây chỉ là dữ liệu minh họa. Catalog phải lấy deadline thật từ provider lifecycle, security policy và quyết định của platform owner.

### 5.4. Có thể có support exception

Một ứng dụng chưa thể nâng cấp ngay vì vendor dependency, business freeze hoặc migration data lớn có thể xin exception. Exception cần:

- Owner và lý do.
- Version/resource cụ thể.
- Risk assessment và controls bù.
- Thời hạn hết hiệu lực.
- Kế hoạch chuyển đổi.
- Người có quyền phê duyệt.
- Audit và review định kỳ.

Exception không nên biến thành đường duy trì vô thời hạn một phiên bản không an toàn.

## 6. Xác định rủi ro của thay đổi phiên bản

Không phải mọi thay đổi version đều có mức rủi ro giống nhau.

### 6.1. Các lớp thay đổi

| Loại | Ví dụ | Rủi ro cần xem |
| --- | --- | --- |
| Patch | Fix CVE, bug nhỏ | Behavior change, restart, compatibility |
| Minor | Feature mới, protocol enhancement | Defaults, resource use, client behavior |
| Major | Engine/API/protocol breaking changes | Schema, driver, data format, migration |
| Security hardening | TLS minimum, auth requirement | Client certificates, legacy clients |
| Default change | Isolation/timeout/retention | Behavior thay đổi dù version giữ nguyên |
| Provider API retirement | API endpoint/version bỏ hỗ trợ | IaC/operator provisioning và lifecycle |
| Data format migration | Serialized value v1 → v2 | Old data, dual readers/writers, rollback |
| Offering contract change | Quota/support/scope thay đổi | Cost, user expectation, policy |

### 6.2. Change impact record

Một proposal upgrade nên ghi:

- Tác nhân và mục đích thay đổi.
- Version nguồn/đích và release notes.
- Affected resources, tenants, bindings và applications.
- Compatibility assumptions và evidence.
- Security/data-policy impact.
- Backup/restore, migration và rollback/forward-fix strategy.
- Downtime/failover/maintenance requirements.
- Cost/operational impact.
- Test plan, rollout cohorts và success/abort criteria.
- Communication, owner, approval và support coverage.

### 6.3. Không chỉ đọc release notes

Release notes là nguồn quan trọng nhưng chưa đủ. Cần kiểm tra:

- Vendor upgrade guides và breaking-change docs.
- Client/driver compatibility docs.
- Known issues và extension/plugin matrix.
- Runtime/JDK/OS/container support.
- Provider managed-service restrictions.
- IaC/provider plugin/operator compatibility.
- Security advisory và deadline.
- Nội bộ có những feature/configuration nào đang dùng.

## 7. Database engine và driver compatibility

Database thường có nhiều tầng tương thích: server engine, SQL semantics, extension, schema, migration framework, driver, ORM, connection pool, TLS và auth.

### 7.1. Ma trận tương thích database

| Thành phần | Câu hỏi trước upgrade |
| --- | --- |
| Engine major | Có breaking changes, removed feature hoặc planner changes? |
| Engine minor/patch | Có security fix, bug fix hoặc behavior thay đổi? |
| Extensions | Extension versions có hỗ trợ engine target? |
| SQL syntax/behavior | Query, collation, transaction và type behavior có đổi? |
| Driver | Driver có hỗ trợ protocol/auth/TLS của target? |
| ORM | SQL generation, type mapping và transaction semantics? |
| Connection pool | Reset, prepared statements, failover, timeout? |
| Schema migration tool | Có hỗ trợ target engine và rollback path? |
| Backup/restore | Backup format/PITR/restore tooling tương thích? |
| Monitoring agent | Metrics query, exporter và permissions? |

### 7.2. Engine upgrade không đồng nghĩa schema migration

Có thể nâng PostgreSQL engine mà không đổi application schema, nhưng cũng có thể schema migration riêng không cần engine upgrade. Hai hoạt động cần change record và validation độc lập, dù có thể được phối hợp.

**Không gộp quá nhiều thay đổi vào một cửa sổ** nếu khó xác định nguyên nhân khi lỗi. Với rủi ro cao, nâng driver trước, rồi engine, rồi schema theo từng bước tương thích.

### 7.3. Driver cần có lifecycle

Ví dụ ứng dụng Java dùng JDBC:

- Driver version hỗ trợ server engine mục tiêu?
- Có thay đổi authentication/TLS requirements?
- Connection pool có xử lý reconnect/failover đúng?
- Prepared statements/cursor có behavior thay đổi?
- Có known issues theo runtime version?
- Driver mới có cần compile/runtime library khác?
- Có thể deploy driver mới với server cũ trong giai đoạn chuyển tiếp?

Không nâng driver cùng engine và schema trong một lần nếu không có test đủ rộng và rollback rõ.

### 7.4. Connection pools và failover

Sau engine upgrade/failover, connection đang mở có thể bị reset. Ứng dụng cần:

- Retry có backoff và giới hạn.
- Xử lý transaction không biết kết quả (unknown commit outcome).
- Không retry write mù quáng nếu thiếu idempotency.
- Tạo lại pool/connection khi cần.
- Quan sát connection churn, errors và latency.
- Có readiness/liveness behavior không gây restart storm.

Một driver “compatible” vẫn có thể dùng sai khi retry semantics của app không an toàn.

## 8. Database schema migration: expand-contract

Schema thay đổi thường là phần dễ phá vỡ deployment khi nhiều phiên bản ứng dụng chạy đồng thời.

### 8.1. Vì sao cần expand-contract?

Giả sử order-api hiện đọc cột customer_name, muốn chuyển sang customer_display_name.

Nếu đổi tên cột ngay rồi deploy app mới, các instance app cũ vẫn chạy có thể lỗi. Nếu deploy app mới trước nhưng cột mới chưa tồn tại, app mới lỗi.

**Expand-contract** tách thay đổi thành giai đoạn tương thích:

1. **Expand:** thêm schema mới mà app cũ vẫn hoạt động.
2. **Migrate:** backfill/dual-write hoặc đồng bộ dữ liệu theo kế hoạch.
3. **Switch:** app mới đọc/ghi theo schema mới.
4. **Observe:** xác minh mọi consumer đã chuyển.
5. **Contract:** xóa schema cũ sau khi chắc chắn không còn consumer.

~~~mermaid
flowchart LR
    A["Schema v1: old column"] --> B["Expand: add new column"]
    B --> C["App v1 + v2 coexist"]
    C --> D["Backfill / dual-write / validate"]
    D --> E["Switch reads to new column"]
    E --> F["All consumers migrated"]
    F --> G["Contract: remove old column"]
~~~

### 8.2. Một ví dụ migration

**Bước 1 — Expand**

~~~sql
ALTER TABLE orders ADD COLUMN customer_display_name TEXT;
~~~

App cũ vẫn dùng customer_name. Migration phải kiểm tra lock duration và impact trên bảng lớn.

**Bước 2 — Backfill**

~~~sql
UPDATE orders
SET customer_display_name = customer_name
WHERE customer_display_name IS NULL;
~~~

Đối với bảng lớn, cần batch/chunk, throttling, progress, lock và khả năng resume; không chạy một câu update khổng lồ mà không đánh giá.

**Bước 3 — Dual-write hoặc transition**

App version mới có thể ghi cả hai cột trong giai đoạn chuyển tiếp, hoặc có cơ chế đồng bộ khác được kiểm thử. Dual-write phải có cách xử lý partial failure và tránh hai nguồn sự thật mâu thuẫn.

**Bước 4 — Switch reads**

Triển khai consumer đọc cột mới, kiểm tra dữ liệu và error rate. Giữ khả năng tương thích với app cũ đang chạy trong rollout.

**Bước 5 — Contract**

Chỉ xóa cột cũ khi inventory/deployment chứng minh không còn consumer cần nó, backup/recovery plan có, và change được duyệt.

### 8.3. Expand-contract không luôn đơn giản

- Thay đổi kiểu dữ liệu có thể cần cast và validation.
- Unique constraints có thể cần tạo concurrent/index strategy.
- Foreign key có thể làm lock/validation dài.
- Backfill có thể tăng IO/replication lag.
- Dual-write có thể gây divergence.
- Trigger đồng bộ có thể tạo overhead và khó gỡ.
- Một số engine không hỗ trợ thao tác online như kỳ vọng.

Cần thiết kế theo engine và kích thước dữ liệu; không coi expand-contract là lệnh tự động chung.

### 8.4. Rollback schema có giới hạn

Rollback application có thể vẫn chạy nếu schema mới giữ cột cũ. Nhưng sau khi contract đã xóa cột cũ hoặc data transformation mất thông tin, quay lại app cũ có thể không an toàn.

Phân biệt:
- **Application rollback:** quay về binary/release cũ.
- **Schema rollback:** đảo migration, có thể không khả thi.
- **Data restore:** phục hồi dữ liệu từ backup/PITR.
- **Forward fix:** sửa trạng thái hiện tại bằng migration tiếp theo.

Không hứa rollback một-click cho migration phá hủy thông tin.

## 9. Message schema và compatibility của queue/event

Producer và consumer thường deploy độc lập, messages có thể tồn tại lâu trong queue/stream/DLQ. Version compatibility vì vậy quan trọng hơn việc cả hai cùng deploy trong một release.

### 9.1. Những thay đổi schema

| Thay đổi | Khả năng tương thích | Cần xem |
| --- | --- | --- |
| Thêm optional field | Thường dễ hơn | Consumer có reject unknown fields? |
| Thêm required field | Có thể phá consumer cũ | Default/backfill và producer rollout |
| Xóa field | Phá consumer còn đọc field | Deprecation window và usage inventory |
| Đổi tên field | Thường breaking | Dual field/alias/transform |
| Đổi type | Rủi ro cao | Parser, precision, overflow, null |
| Đổi semantics | Có thể không đổi schema nhưng sai nghiệp vụ | Contract/documentation/versioning |
| Đổi enum values | Consumer exhaustive switch có thể fail | Unknown-value handling |
| Thay partition key | Ảnh hưởng ordering/distribution | Repartitioning và business semantics |

### 9.2. Producer-first hay consumer-first?

Không có một thứ tự đúng cho mọi thay đổi. Một pattern phổ biến:

1. Deploy consumer mới có thể đọc cả message cũ và mới.
2. Xác minh consumer mới hoạt động với dữ liệu hiện tại.
3. Deploy producer bắt đầu phát field/format mới.
4. Theo dõi consumer groups và message versions.
5. Chờ hết retention/replay window hoặc xử lý dữ liệu cũ.
6. Ngừng hỗ trợ format cũ sau khi inventory và policy cho phép.

Nếu thay đổi đòi producer mới trước, cần một bridge/dual-read hoặc schema contract tương thích. Điều quan trọng là **mọi phiên bản đồng tồn tại trong rollout phải có giao điểm tương thích**.

### 9.3. Ví dụ event JSON

Message v1:

~~~json
{
  "eventType": "OrderCreated",
  "orderId": "ord-101",
  "customerId": "cus-22"
}
~~~

Message v2 bổ sung trường optional:

~~~json
{
  "eventType": "OrderCreated",
  "schemaVersion": 2,
  "orderId": "ord-101",
  "customerId": "cus-22",
  "salesChannel": "mobile"
}
~~~

Consumer cũ có thể bỏ qua trường mới nếu parser cho phép unknown fields. Nhưng nếu consumer strict schema, việc thêm field vẫn có thể phá. Cần contract tests với parser thực tế.

### 9.4. Schema registry và compatibility rules

Nếu dùng schema registry, chọn compatibility policy theo semantics cụ thể của registry/format, ví dụ backward, forward, full hoặc transitive modes khi được hỗ trợ. Đừng chỉ chọn BACKWARD vì tên nghe an toàn.

Cần xác định:
- Producer/consumer versions và thời gian đồng tồn tại.
- Có cần tương thích với mọi schema trước đó hay chỉ phiên bản ngay trước?
- Messages cũ còn tồn tại bao lâu?
- Replay có thể đọc schema rất cũ không?
- Consumer có xử lý unknown fields/enum values không?
- Ai phê duyệt breaking change?
- Schema artifact có version, owner và release notes không?

### 9.5. Queue retry và DLQ là một phần của migration

Một consumer mới có thể thất bại khi đọc message v1 và đưa vào DLQ. Nếu rollout không theo dõi DLQ, team có thể nghĩ queue đã tương thích trong khi messages cũ đang bị bỏ lại.

Sau upgrade, kiểm tra:
- Backlog theo schema version.
- Retry rate và DLQ growth.
- Consumer lag.
- Deserialization errors.
- Message age và retention.
- Replay behavior và idempotency.

## 10. Event stream: schema, ordering và consumer offsets

Event stream có thể giữ message lâu hơn queue và phục vụ nhiều consumer độc lập. Một schema upgrade có thể ảnh hưởng consumer không được deploy cùng team.

### 10.1. Các hợp đồng phải quản lý

- Topic/stream identifier và partitioning key.
- Event schema version và compatibility rule.
- Producer SDK/serializer.
- Consumer SDK/deserializer.
- Consumer group/offset lifecycle.
- Ordering guarantees và retry semantics.
- Retention/compaction và replay window.
- Schema registry availability và access policy.
- Event ownership và deprecation process.

### 10.2. Partitioning change có thể là breaking behavior

Thay key hoặc số partitions có thể thay cách event được phân phối, thứ tự tương đối, consumer assignment và throughput. Các đặc tính cụ thể phụ thuộc nền tảng stream.

Không chỉ test serialization. Phải test business invariant khi events của cùng một entity có thể được xử lý theo lịch khác.

### 10.3. Replay sau khi schema thay đổi

Nếu consumer mới chỉ hỗ trợ schema v3 nhưng retention còn message v1, replay từ đầu có thể thất bại. Các cách xử lý:

- Consumer hỗ trợ đọc nhiều versions.
- Transform/reprocess qua pipeline có version.
- Tạo stream mới và migrate consumers.
- Giữ compatibility adapter trong thời gian chuyển.
- Chấp nhận giới hạn replay window nếu policy cho phép và công bố.

Không xóa schema v1 khỏi registry chỉ vì producer hiện tại đã dùng v3.

## 11. Cache serialization và protocol compatibility

Cache thường có vòng đời ngắn hơn database nhưng có thể chứa payload serialized do nhiều phiên bản ứng dụng đọc/ghi đồng thời.

### 11.1. Các điểm dễ phá vỡ

- JSON field/type/default thay đổi.
- Binary serialization không tương thích giữa runtime/library.
- Cache key format đổi.
- Prefix/namespace thay đổi.
- TTL hoặc eviction defaults thay đổi.
- Compression/encoding format thay đổi.
- Client protocol hoặc authentication đổi.
- Cluster topology/partitioning thay đổi.

### 11.2. Versioned cache keys

Một ứng dụng có thể chuyển từ key product:123 sang v2:product:123. Cách chuyển cần xác định:

- App v1 có còn đọc key cũ?
- App v2 đọc key mới hay fallback key cũ?
- Có dual-write trong thời gian ngắn không?
- Khi nào xóa key cũ?
- Nếu cache flush/eviction, có thể rebuild không?
- Nhiều app có dùng chung keyspace không?

Version trong key giúp phân biệt payload nhưng không tự giải quyết race giữa writers/readers.

### 11.3. Cache compatibility strategy

Với cache có thể tái tạo:
1. Dùng key namespace mới.
2. Deploy reader hỗ trợ format mới và fallback khi cần.
3. Chuyển writer sang format mới.
4. Theo dõi hit rate/miss/source load.
5. Đợi TTL cũ hết hoặc chủ động invalidate đúng scope.
6. Gỡ compatibility path khi không còn consumer cũ.

Nếu cache giữ session/lock/state quan trọng, phải đánh giá như một datastore có yêu cầu dữ liệu, không dùng chiến lược flush đơn giản.

## 12. Object storage: format, metadata và API compatibility

Object storage thường có API ổn định nhưng dữ liệu bên trong object do ứng dụng định nghĩa. Đổi JSON, Parquet, Avro, image codec, compression, encryption metadata hoặc key naming có thể phá batch jobs và consumers cũ.

### 12.1. Các chiều version

- Object schema/format version.
- Serialization/compression/codec.
- Key/path naming convention.
- Metadata/tag contract.
- Encryption algorithm/key ID/reference.
- Multipart upload/client SDK behavior.
- Lifecycle/retention/replication profile.
- Presigned URL signing/expiration rules.
- Manifest/index format và data catalog.

### 12.2. Version trong object metadata

Ví dụ metadata minh họa:

~~~json
{
  "contentType": "application/json",
  "metadata": {
    "data-contract": "invoice-v3",
    "producer-service": "invoice-service",
    "created-at": "2026-12-01T10:00:00Z"
  }
}
~~~

Metadata hữu ích để consumer chọn parser hoặc migration tool. Tuy nhiên, provider metadata có giới hạn kích thước/character semantics riêng; cần kiểm tra và không đưa secret/PII vào metadata.

### 12.3. Không overwrite format cũ mà không có kế hoạch

Một batch job có thể đọc tất cả object từ 3 năm trước. Nếu writer đổi schema v1 thành v2 mà không version path/manifest, reader cũ có thể fail hoặc đọc sai.

Các pattern:
- Versioned prefixes hoặc explicit schema metadata.
- Readers hỗ trợ cả old/new formats.
- Backfill/migration theo batch có checksum và progress.
- Dual-read/dual-write khi cần, với nguồn sự thật rõ.
- Retention old objects đủ để khôi phục.
- Contract/deprecation sau khi mọi consumer đã chuyển.

## 13. Client libraries, SDK và runtime dependencies

Service có thể tương thích ở server side nhưng client SDK cũ không hỗ trợ auth/protocol mới. Ngược lại, SDK mới có thể thay defaults làm app behavior đổi.

### 13.1. Inventory cần thu thập

| Thành phần | Thông tin |
| --- | --- |
| Runtime | Java/Node/Python/.NET version, OS/base image |
| Driver/SDK | Package, version, transitive dependencies |
| Protocol | TLS, authentication, compression, wire protocol |
| Configuration | Timeouts, pool sizes, retry, serialization |
| Native dependencies | SSL library, libc, image codecs |
| Build/deploy | Lockfile, SBOM, image digest, release |
| Support owner | Team nâng cấp và xác nhận |

### 13.2. Lockfile và reproducible builds

Không để một lần build bất kỳ tự kéo phiên bản dependency mới nhất trong production mà không kiểm soát. Nên dùng:

- Lockfile hoặc dependency constraints phù hợp.
- Container image digest/reproducible build.
- SBOM/scan theo quy trình bảo mật.
- Renovation/dependency update automation.
- CI tests và staged rollout.
- Artifact provenance/version metadata.

Pin dependency không có nghĩa giữ mãi phiên bản dễ tổn thương. Cần policy nâng cấp và deadline cho security fixes.

### 13.3. SDK mới có thể thay default behavior

Ví dụ SDK đổi retry policy từ một lần sang nhiều lần, có thể tăng load hoặc tạo duplicate side effects. Driver đổi default TLS verification, connection pool hoặc timeout cũng có thể tác động runtime.

Đọc migration guide và test **behavioral changes**, không chỉ compile thành công.

## 14. Provider API, IaC module và operator compatibility

IDP phụ thuộc provider APIs, Terraform/provider plugins, Helm charts, Kubernetes operators hoặc automation wrappers. Đây cũng là một phần compatibility chain.

### 14.1. Những version cần pin/kiểm soát

- Cloud provider API version/deprecation.
- Terraform/OpenTofu provider plugin version.
- Module version và input/output schema.
- Kubernetes API version và cluster version.
- Helm chart/operator/controller version.
- CRD schema và conversion webhook.
- Backup/monitoring agents.
- Policy engine version và policy bundle.
- Workflow runtime/action definitions.

### 14.2. CRD/operator upgrade

Một operator có thể thay schema CRD hoặc reconciliation behavior. Cần xem:

- CRD upgrade order so với controller.
- Stored object version và conversion.
- Field defaulting/pruning.
- Rollback compatibility của CRD/controller.
- Backup/restore các custom resources.
- Cluster API version đang được hỗ trợ.
- Controller permissions và admission policy.

Không nâng operator trong production chỉ vì chart version mới hơn; kiểm thử trên representative clusters và resources.

### 14.3. IaC state và module migration

Khi module đổi resource addresses, input names hoặc provider schema, state có thể cần migration/import. Một thay đổi Terraform module không đơn giản là thay version trong source nếu state/resource identity bị đổi.

Cần:
- Changelog và upgrade guide.
- Plan output review.
- State backup trước migration.
- Moved/import/state mapping khi cần.
- Drift detection.
- Không apply destructive replacement tự động nếu dữ liệu stateful.
- Rollback plan và owner approval.

## 15. Compatibility trong service binding và security profiles

Nâng cấp service có thể đổi authentication hoặc binding contract:

- Password auth chuyển sang workload identity.
- TLS minimum version tăng.
- Certificate authority/hostname đổi.
- IAM action names hoặc role mapping đổi.
- Token audience/lifetime thay đổi.
- Endpoint private DNS đổi.
- Secret reference path/format đổi.
- Connection string parameters đổi.

### 15.1. Hai phiên bản binding cùng tồn tại

Một chiến lược có thể hỗ trợ binding-v1 và binding-v2 trong thời gian migration:

1. IDP tạo binding mới hoặc bổ sung fields tương thích.
2. Runtime app được cập nhật để đọc v2.
3. Probe kết nối bằng identity mới.
4. Theo dõi consumer usage và lỗi auth.
5. Revoke v1 sau khi không còn consumer.
6. Xóa legacy endpoint/secret theo policy.

Không rotate tất cả credentials ngay khi một app chưa có release hỗ trợ, trừ trường hợp incident/security yêu cầu emergency revoke.

### 15.2. Security fix có thể phá client cũ

Ví dụ tăng TLS minimum hoặc loại bỏ weak cipher có thể làm client cũ không kết nối được. Đây là lý do cần inventory runtime/driver trước change.

Nếu có lỗ hổng nghiêm trọng, security risk có thể yêu cầu chặn version cũ sớm hơn lịch deprecation thông thường. Khi đó cần incident communication, migration support và decision log rõ ràng.

## 16. Một compatibility policy thực dụng cho IDP

Một policy không nên chỉ liệt kê versions; nó cần xác định ai chịu trách nhiệm và hành động nào được phép.

### 16.1. Các quy tắc mẫu

- Offering mới mặc định dùng recommended version đã được kiểm thử.
- Chỉ version nằm trong supported matrix mới được tạo qua self-service.
- Deprecated version không dùng cho resource mới; existing resource có thời hạn migration.
- End-of-support yêu cầu owner plan hoặc exception có expiry.
- Critical security issue có thể chuyển version sang blocked theo incident process.
- Engine major upgrade yêu cầu compatibility assessment và rollout riêng.
- Patch có thể provider-managed nếu offering contract đã công bố.
- Client/driver compatibility được xác định trong supported ranges.
- Data/schema breaking changes cần versioned migration plan.
- Shared resources yêu cầu consumer inventory và approval theo blast radius.
- Restore/backup tools phải tương thích với target engine và version format.
- Exceptions có owner, expiry, risk acceptance, compensating controls.

### 16.2. Compatibility exception record

~~~yaml
apiVersion: platform.example.org/v1
kind: CompatibilityException
metadata:
  id: exception-order-api-db15
spec:
  resourceId: db-orders-prod
  application: order-api
  currentVersion: "15"
  targetVersion: "16"
  reason: "Vendor driver dependency pending"
  riskOwner: team-orders
  approvedBy: platform-data-change-board
  compensatingControls:
    - private-network-only
    - restricted-database-role
    - enhanced-monitoring
  expiresAt: "2027-03-31"
  migrationPlan: "docs/orders/postgresql-16-migration"
  reviewDate: "2027-01-15"
~~~

Không dùng exception để hợp thức hóa một version bị chặn vì rủi ro không thể chấp nhận. Có thể cần remediation khác như isolate workload, migrate provider hoặc disable functionality.

## 17. Kiểm thử tương thích trước khi phát hành

Một ma trận version lớn có thể tạo tổ hợp bùng nổ. Không nhất thiết test mọi phiên bản mọi client mọi môi trường, nhưng phải chọn tổ hợp theo rủi ro và support contract.

### 17.1. Các lớp kiểm thử

| Loại test | Mục đích |
| --- | --- |
| Unit/serialization tests | Parse/encode dữ liệu cũ/mới |
| Contract tests | Producer/consumer/API agreement |
| Integration tests | Driver ↔ engine/provider thật hoặc test environment đại diện |
| Compatibility matrix tests | Supported combinations |
| Migration tests | Schema/data transformation và resume |
| Upgrade tests | Source → target version path |
| Restore tests | Backup version → target engine/app |
| Security tests | TLS/auth/IAM/negative permissions |
| Performance tests | Latency, throughput, resource profile |
| Failure tests | Reconnect, retry, partial rollout, failover |
| End-to-end tests | Golden path và business outcomes |

### 17.2. Kiểm thử cả phiên bản cũ và mới cùng lúc

Một rollout thường có hai app versions chạy song song. Test phải xác minh:

- App v1 hoạt động với schema/engine sau expand.
- App v2 hoạt động với schema/engine sau expand.
- Producer v1 và consumer v2 tương thích khi cần.
- Producer v2 và consumer v1 tương thích nếu rollout order cho phép.
- Rollback app v2 về v1 vẫn an toàn trong giai đoạn được công bố.
- Messages/objects cũ còn đọc được.
- Restore point cũ vẫn có thể phục hồi.

Test chỉ chạy tất cả thành phần ở version mới bỏ qua rủi ro đồng tồn tại.

### 17.3. Test data phải đại diện

Dữ liệu thử cần bao gồm:
- Null, missing fields, old enum values và boundary numbers.
- Unicode/encoding, timezone và precision.
- Volume gần thực tế, indexes và skew.
- Old messages trong queue/stream/DLQ.
- Objects có version/metadata khác nhau.
- Transaction/lock/concurrency patterns.
- Credential expiry/rotation và network interruptions.

Không dùng một dataset nhỏ sạch để kết luận migration dữ liệu production an toàn.

### 17.4. Test restore và upgrade có liên hệ

Một engine upgrade có thể thành công nhưng backup cũ không restore được vào target version. Một backup được tạo sau upgrade có thể không tương thích với recovery tooling cũ.

Cần test:
- Restore source backup về source version.
- Upgrade restored instance theo runbook.
- Backup target version và restore lại target.
- Quyền, extension, key và monitoring trong cả hai chiều.
- Giới hạn downgrade nếu không thể hạ version.

## 18. Rollout theo giai đoạn: canary, waves và guardrails

### 18.1. Một lộ trình rollout

~~~mermaid
flowchart LR
    A["Compatibility review"] --> B["CI + integration matrix"]
    B --> C["Internal test environment"]
    C --> D["Canary / low-risk cohort"]
    D --> E["Observe error, latency, correctness"]
    E --> F{"Abort criteria met?"}
    F -->|Yes| G["Pause / mitigate / recovery plan"]
    F -->|No| H["Wave rollout"]
    H --> I["Verify each cohort"]
    I --> J["Complete + deprecate old version"]
~~~

### 18.2. Chọn cohort canary

Một canary tốt nên:
- Có owner sẵn sàng quan sát và phản hồi.
- Workload đại diện nhưng không có blast radius quá lớn.
- Có thể quay lại hoặc chuyển sang forward-fix theo plan.
- Có đủ traffic/dữ liệu để kiểm tra behavior.
- Không phải tenant đặc biệt duy nhất mà kết quả không đại diện.
- Có backup/restore và support coverage thích hợp.

Đừng chọn workload production quan trọng nhất chỉ để “test thực tế” nếu chưa có guardrails.

### 18.3. Abort criteria phải định lượng khi có thể

Ví dụ:
- Error/auth/serialization rate tăng vượt ngưỡng được duyệt.
- p95/p99 latency hoặc queue lag vượt SLO.
- Database replication lag/lock/deadlock bất thường.
- Message DLQ tăng hoặc schema parse failure.
- Data integrity/business invariant mismatch.
- Backup/restore verification thất bại.
- CPU/memory/storage vượt safety threshold.
- Một tenant bị ảnh hưởng ngoài cohort.

Các ngưỡng cụ thể phải theo baseline và tier. Không dùng “nếu thấy có vẻ lỗi thì rollback” làm tiêu chí vận hành duy nhất.

### 18.4. Pause và rollback không phải luôn giống nhau

Có thể **pause** wave để điều tra mà không quay lại version cũ nếu migration đã irreversible. Có thể **rollback application** nhưng giữ schema expand. Có thể phải **forward-fix** thay vì downgrade engine. Change plan phải định nghĩa rõ từng trường hợp.

## 19. Rollback, forward-fix và data migration

### 19.1. Phân biệt chiến lược

| Chiến lược | Dùng khi | Rủi ro |
| --- | --- | --- |
| Application rollback | Binary mới lỗi nhưng data/schema vẫn tương thích app cũ | Driver/config hoặc external side effects |
| Configuration rollback | Default/flag mới gây lỗi | Data đã ghi theo semantics mới |
| Schema rollback | Migration có thể đảo ngược an toàn | Dữ liệu đã biến đổi/mất thông tin |
| Engine downgrade | Provider/engine hỗ trợ chính thức | Có thể không hỗ trợ hoặc rất rủi ro |
| Forward-fix | Sửa state hiện tại bằng release/migration mới | Cần hiểu trạng thái hiện tại và data |
| Restore | Khôi phục từ backup/PITR | Data loss, downtime, consistency và side effects |

### 19.2. Ví dụ schema không thể rollback đơn giản

Nếu migration gộp hai cột và xóa dữ liệu cũ, quay lại app v1 không thể khôi phục giá trị ban đầu. Trước contract, giữ old column có thể giúp rollback. Sau contract, cần restore hoặc forward-fix có data reconstruction.

### 19.3. Message/event migration

Nếu producer v2 đã phát event với semantics mới, quay lại producer v1 không sửa được messages đã phát. Consumer có thể cần tiếp tục hỗ trợ cả v1/v2 trong retention window. Replay cần idempotency.

### 19.4. Không che lỗi bằng rollback mù quáng

Sau khi rollback, cần:
- Xác định dữ liệu đã ghi trong giai đoạn version mới.
- Đối chiếu queue, downstream side effects và external APIs.
- Xác minh IAM/secret/certificate.
- Kiểm tra monitoring và backup.
- Ghi incident/change evidence.
- Quyết định có thể retry upgrade sau khi sửa hay cần migration mới.

## 20. Deprecation và End-of-Life là quy trình sản phẩm

Một version không thể bị bỏ chỉ bằng việc xóa option khỏi dropdown nếu vẫn có ứng dụng đang chạy.

### 20.1. Vòng đời deprecation

1. **Announce:** công bố lý do, affected versions và timeline.
2. **Inventory:** xác định instances, bindings, app owners và dependencies.
3. **Plan:** cung cấp target versions, compatibility matrix và migration guide.
4. **Enable:** cung cấp tooling, sandbox, office hours hoặc assisted path.
5. **Remind:** thông báo theo mốc và trạng thái từng owner.
6. **Enforce:** chặn tạo mới/gia hạn theo policy.
7. **Retire:** xử lý resources còn lại theo thẩm quyền.
8. **Verify:** xác nhận không còn consumer hoặc exception có expiry.
9. **Close:** giữ audit và cập nhật catalog/runbook.

### 20.2. Mốc thông báo ví dụ

| Mốc | Hành động |
| --- | --- |
| T-180 ngày | Announcement, impact inventory, migration guide |
| T-120 ngày | Review owner plan, hỗ trợ thử nghiệm |
| T-90 ngày | Chặn tạo mới nếu policy cho phép |
| T-60 ngày | Nhắc owner còn tồn, đánh giá exceptions |
| T-30 ngày | Escalation, change window, risk review |
| EOL | Dừng support theo contract; chỉ exception có thẩm quyền |
| Sau EOL | Verify cleanup/migration, security posture và audit |

Đây chỉ là timeline minh họa. Thời gian thực tế tùy vendor EOL, mức độ rủi ro, khả năng migration và nghĩa vụ hỗ trợ.

### 20.3. Không tạo deadline không có đường chuyển

Một deprecation notice cần:
- Link migration guide có thể làm theo.
- Supported target combinations.
- Công cụ phát hiện version/consumer.
- Cách kiểm thử tương thích.
- Người hỗ trợ và kênh escalation.
- Chi phí/downtime dự kiến nếu có.
- Cách xin exception có thời hạn.
- Ngày chặn create, ngày EOL và hành động sau đó.

## 21. Version compatibility của shared services

Shared resources làm compatibility phức tạp hơn vì một thay đổi có thể ảnh hưởng nhiều consumer.

### 21.1. Nâng shared database/cluster

Trước khi nâng:
- Inventory mọi database/schema và bindings.
- Xác định application/driver/extension versions.
- Tìm scheduled jobs và consumer ít hoạt động.
- Kiểm tra backup/restore tools.
- Xác định maintenance/failover impact.
- Test với representative schemas và data volume.
- Thông báo mọi owner và xác nhận exception.

Nếu một consumer chưa tương thích, các lựa chọn gồm:
- Giữ shared cluster ở version cũ trong thời gian hỗ trợ.
- Tách consumer sang dedicated instance.
- Nâng driver/app trước.
- Tạo compatibility bridge nếu phù hợp.
- Chặn upgrade cho tới khi có quyết định rủi ro.

Không ép một tenant migrate chỉ vì phần lớn consumers đã sẵn sàng mà không có policy và support plan.

### 21.2. Shared broker và schema lifecycle

Một broker upgrade có thể yêu cầu:
- Client protocol versions.
- Consumer group behavior.
- Topic/partition/retention config.
- Schema registry versions.
- ACL/IAM profiles.
- Monitoring/connector versions.
- DLQ/replay behavior.

Mỗi team có cadence khác nhau. Platform cần cung cấp compatibility window và cách biết client nào chưa đáp ứng.

### 21.3. Shared object storage

API endpoint có thể ổn định nhưng:
- Lifecycle rules thay behavior.
- IAM policy evaluation đổi.
- SDK signing behavior đổi.
- Encryption key policy thay.
- Object formats do app quản lý đổi.
- Versioning/retention semantics tác động delete.

Không gộp tất cả vào “S3-compatible nên không cần migration test”.

## 22. Service catalog và developer experience cho nâng cấp

### 22.1. Catalog cần hiển thị

- Version hiện tại của instance và version recommended.
- Trạng thái supported/deprecated/EOL.
- Các app/bindings bị ảnh hưởng (theo quyền xem).
- Compatibility matrix hoặc tested ranges.
- Upgrade path, downtime/maintenance assumptions.
- Backup/restore requirement.
- Migration guide, runbook và support route.
- Deadline, owner và exception status.
- Operation status và kết quả validation.

### 22.2. Một trang version details

Ví dụ developer nhìn thấy:

~~~text
Offering: PostgreSQL Production Standard
Current engine: 15.x
Recommended engine: 16.x
Status: Supported -> migration recommended
Client check: JDBC 42.x tested
Schema: orders v27
Backup: policy postgres-production-v4
Upgrade mode: Assisted / scheduled change
Potential impact: connection reset during failover
Required actions:
  1. Verify driver and extension compatibility
  2. Run migration rehearsal
  3. Confirm backup/restore readiness
  4. Schedule change with owner
Support: platform-data-help
~~~

Nội dung cụ thể phải lấy từ inventory thực tế; không hiển thị “tested” nếu chỉ có một smoke test chưa đủ.

### 22.3. Template nên tạo version constraints an toàn

Một template có thể:
- Chọn recommended offering.
- Ghi dependency/driver versions vào lockfile.
- Sinh migration workflow phù hợp.
- Tạo test contract và health checks.
- Thêm metadata owner/criticality.
- Đăng ký compatibility/dependency refs vào catalog.

Template không nên pin một engine version cũ vô thời hạn hoặc tự cập nhật mọi dependency không qua review.

## 23. Vai trò và quyền quyết định khi thay đổi version

| Hoạt động | Application owner | Platform service owner | DBA/SRE | Security | Provider |
| --- | --- | --- | --- | --- | --- |
| Chọn version ban đầu | Nêu workload/client constraints | Cung cấp supported offering | Đánh giá engine | Review policy | Công bố versions |
| Compatibility matrix | Khai báo app/driver/schema | Tổng hợp catalog | Kiểm tra engine/restore | Kiểm tra security | Tài liệu giới hạn |
| Schema migration | Chịu trách nhiệm app/data | Cung cấp golden path | Tư vấn DB impact | Review dữ liệu nhạy cảm | Engine semantics |
| Engine upgrade | Test business flows | Orchestrate change/communication | Runbook/backup/upgrade | Review security | Provider operation |
| Message schema | Producer/consumer owners | Contract tooling/catalog | Broker/schema support | Data access review | Registry/broker |
| Deprecation | Lập migration plan | Thông báo và deadline | Hỗ trợ upgrade | Quyết định block khi cần | EOL lifecycle |
| Exception | Nêu lý do/risk acceptance | Đánh giá scope | Tư vấn kỹ thuật | Phê duyệt theo quyền | Không mặc nhiên phê duyệt |
| Rollback/recovery | Xác nhận business/data | Điều phối | Thực hiện recovery | Guardrails | Backend support |

Một change có thể cần nhiều người chịu trách nhiệm, nhưng phải có **một change owner** điều phối và một **application/data owner** xác nhận tác động nghiệp vụ.

## 24. Case study: nâng cấp PostgreSQL và event contract của order platform

**Bối cảnh giả định:** Công ty Đại Dương có 20 nhóm ứng dụng. Platform team vận hành PostgreSQL production offering, shared event broker và object storage. Team-orders sử dụng order-api, billing-worker và analytics-consumer.

Hiện trạng:
- PostgreSQL engine 15.
- JDBC driver 42.x.
- Orders schema v27.
- Event OrderCreated schema v1.
- billing-worker đọc event v1 và query database view.
- analytics-consumer replay event từ retention 30 ngày.
- Backup/restore policy production v4.

Mục tiêu: nâng PostgreSQL engine lên 16, chuyển schema sang v28 và bổ sung salesChannel vào event.

### 24.1. Dependency inventory

| Consumer | DB driver/schema | Event contract | Mức ảnh hưởng |
| --- | --- | --- | --- |
| order-api | JDBC 42.x / schema 27 | Producer v1 | Cao |
| billing-worker | JDBC 42.x / view 12 | Consumer v1 | Cao |
| analytics-consumer | Read-only driver / schema 27 | Replay v1 | Trung bình |
| reporting-job | JDBC 42.x / query cũ | Không dùng event | Theo lịch, có thể bị bỏ sót |

Điểm đáng chú ý: reporting-job không có traffic HTTP liên tục nhưng vẫn phụ thuộc schema cũ. Inventory phải bao gồm scheduled jobs.

### 24.2. Lộ trình thay đổi

1. Test engine 16 với driver/extension/backup restore.
2. Nâng driver/app theo compatibility matrix khi cần.
3. Expand schema v28, giữ schema cũ.
4. Backfill và verify dữ liệu.
5. Deploy consumer hỗ trợ event v1/v2.
6. Deploy producer phát salesChannel optional.
7. Theo dõi consumer lag, parse errors, DLQ và data invariants.
8. Upgrade engine theo canary/change window.
9. Verify app connections, query latency, backup/restore state.
10. Chuyển reads sang schema v28, chờ hết consumer cũ.
11. Contract schema cũ và deprecate event v1 sau khi retention/replay requirements được đáp ứng.

### 24.3. Failure scenario

Sau engine upgrade, order-api hoạt động nhưng reporting-job chạy cuối ngày bị lỗi do một driver/SQL behavior cũ. Nếu chỉ kiểm tra HTTP health, platform có thể tuyên bố thành công trong khi reporting bị hỏng.

Phản ứng:
- Ghi nhận consumer impact, không vội contract schema.
- Dùng compatibility inventory tìm owner.
- Khôi phục job bằng driver/query phù hợp theo kế hoạch.
- Nếu engine downgrade không hỗ trợ, forward-fix/migrate consumer.
- Kiểm tra dữ liệu/report đã bị thiếu hay không.
- Bổ sung scheduled-job inventory vào preflight checklist.

### 24.4. Một quyết định sau pilot

Giả sử 10 consumer combinations đã được test:
- 8 pass integration/contract tests.
- 1 lỗi driver/TLS được sửa trước rollout.
- 1 scheduled job không có owner rõ, chưa thể xác nhận.

Không nên rollout rộng chỉ vì 90% test pass. **Một consumer chưa xác định owner có thể là blind spot**, cần xử lý ownership và compatibility evidence trước khi contract/deprecate version cũ.

## 25. Metrics và scorecard cho version lifecycle

### 25.1. Các chỉ số outcome

| Metric | Định nghĩa |
| --- | --- |
| Supported-version adoption | Tỷ lệ workload đang ở version được hỗ trợ |
| Compatibility coverage | Tỷ lệ consumer combinations có inventory/test evidence |
| Upgrade completion | Tỷ lệ operation upgrade đạt verified terminal state |
| Upgrade lead time | Từ thông báo/eligible đến verified completion |
| Change failure rate | Thay đổi gây incident/rollback/forward recovery |
| Version drift | Resource/app versions khác desired/recommended policy |
| Deprecated exposure | Số workload còn chạy version deprecated/EOL |
| Security remediation time | Thời gian xử lý version có vulnerability |
| Restore compatibility | Tỷ lệ backup/restore combinations đã được thử |
| Consumer breakage | Parse/auth/driver errors sau upgrade |
| Manual toil | Số bước/handoff cần platform thao tác |
| Exception age | Tuổi exception và tỷ lệ hết hạn đúng kế hoạch |

### 25.2. Phân khúc metric

Theo:
- Resource type: DB/cache/queue/stream/object storage.
- Shared vs dedicated.
- Engine/provider/adapter version.
- Application/runtime/driver.
- Offering tier/environment.
- Upgrade class: patch/minor/major/security.
- Migration type: schema, data format, protocol, auth.
- Cohort/canary/wave.
- Consumer criticality và owner.

Một tỷ lệ upgrade success toàn module có thể che riêng một provider adapter hoặc event consumer đang thất bại.

### 25.3. Compatibility SLI

Một metric hữu ích có thể định nghĩa:

> Tỷ lệ consumer/resource combinations trong supported inventory đã chạy compatibility suite bắt buộc với target release và đạt tất cả kiểm tra về kết nối, auth, data contract và application smoke tests trong cửa sổ đánh giá.

Phải công bố:
- Denominator là combinations nào.
- Có tính consumers không hoạt động theo lịch không.
- Test nào bắt buộc và test nào lấy mẫu.
- Khi telemetry thiếu thì tính unknown hay pass.
- Ai sở hữu metric và remediation.

### 25.4. Guardrails song song

- Không có workload quan trọng chưa xác định owner.
- Không có version bị security-block vẫn nhận resource mới.
- Không contract schema khi còn consumer cũ.
- Không mất dữ liệu hoặc message do migration.
- Không vượt SLO/latency/lag đã công bố.
- Backup/restore và rollback path được kiểm chứng theo risk.
- Exceptions có expiry và risk owner.
- Change audit và support communication hoàn chỉnh.

## 26. Những anti-pattern phổ biến

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Luôn dùng latest | Client/engine có thể lệch compatibility | Recommended tested version |
| SemVer major/minor là toàn bộ risk | Provider behavior và data migration không phản ánh | Change impact assessment |
| Nâng server trước khi inventory consumers | App cũ bị break | Dependency graph và compatibility matrix |
| Chỉ test app mới với engine mới | Không test coexistence/rollback | Old/new cross-version matrix |
| Nâng driver, engine, schema cùng lúc | Khó xác định nguyên nhân | Staged independent changes |
| Đổi schema destructive trong một deployment | App instances cũ fail | Expand-contract |
| Xóa field event ngay khi producer đã nâng | Consumer/replay cũ fail | Deprecation window và schema inventory |
| Coi optional field luôn backward-compatible | Strict parser có thể reject | Contract tests với consumer thật |
| Không tính scheduled jobs | Job ít chạy bị bỏ quên | Inventory batch/cron/DR consumers |
| Không kiểm tra DLQ sau schema upgrade | Messages lỗi bị tồn | Monitor parse errors/replay |
| Flush cache khi format đổi | Stampede hoặc mất session | Versioned keys, staged reader/writer |
| Overwrite object format | Batch consumer cũ không đọc được | Versioned formats/prefixes |
| Nâng provider plugin không review IaC state | Replace resource hoặc drift | Plan review/state migration |
| Nâng operator không xem CRD conversion | Resource fields bị mất/không reconcile | CRD/controller compatibility tests |
| Không kiểm tra backup restore sau engine upgrade | Recovery path không dùng được | Version-aware restore drills |
| Gọi application rollback là schema rollback | Dữ liệu/schema không thể đảo ngược | Forward-fix/restore plan |
| EOL chỉ gửi một email | Owners bỏ sót, version tồn tại | Inventory, reminders, migration tooling |
| Deprecated vẫn cho tạo mới không giới hạn | Technical debt tăng | Server-side policy |
| Exception không có expiry | Version cũ tồn tại mãi | Time-bound exception và review |
| Shared cluster upgrade không thông báo tenants | Blast radius lớn | Consumer inventory và waves |
| Security hardening không test legacy clients | Kết nối outage | Runtime/driver/TLS matrix |
| Coi compile pass là compatible | Runtime behavior vẫn lỗi | Integration, data, performance tests |
| Chỉ nhìn process health | Business flow hoặc scheduled job fail | End-to-end and business validation |
| Không giữ changelog/audit | Khó điều tra | Versioned change record |
| Không có target support owner | Developer không biết hỏi ai | Service catalog owner/support route |

## 27. Bài tập thực hành: lập kế hoạch nâng cấp một shared service

**Bối cảnh giả định:** Một công ty có 14 nhóm ứng dụng dùng chung PostgreSQL 15 và một message broker. IDP quản lý service catalog, bindings, Terraform modules, backup policy và deployment inventory. Team platform cần nâng PostgreSQL lên 16 và deprecate event schema v1 trong vòng 6 tháng.

Inventory ban đầu:
- 12 application consumers đã có owner.
- 1 reporting job chỉ chạy cuối tuần chưa xác định owner.
- 8 consumer dùng JDBC 42.x, 3 dùng driver cũ hơn, 1 dùng ORM có version constraint chưa rõ.
- 5 producers phát event schema v1.
- 9 consumers đọc schema v1; một consumer replay tới 90 ngày.
- Backup policy đã có daily snapshots nhưng chưa có restore drill sau engine upgrade.
- Một application production có exception dùng engine cũ đến hết quý.

### 27.1. Nhiệm vụ

1. Vẽ dependency graph của database, bindings, applications, drivers, schema, provider adapter và backup policy.
2. Phân biệt compatibility types có liên quan: wire, behavioral, data-format, schema, operational và security.
3. Thiết kế compatibility matrix, phân loại tested/supported/deprecated/unknown/blocked.
4. Đề xuất supported version policy và lịch deprecation có communication/exception.
5. Xây preflight checklist cho engine 15 → 16.
6. Lập kế hoạch expand-contract cho schema v27 → v28.
7. Thiết kế migration event v1 → v2 khi 9 consumers có cadence khác nhau.
8. Giải thích vì sao reporting job cuối tuần là risk dù không có traffic hàng ngày.
9. Đề xuất thứ tự nâng driver, consumer, producer, engine và schema; nêu giả định.
10. Đặt canary cohort, wave plan, abort criteria và validation metrics.
11. Phân biệt application rollback, schema rollback, engine downgrade và forward-fix.
12. Xác định cách xử lý backup/restore compatibility trước và sau upgrade.
13. Viết deprecation notice có ngày, owner action, migration guide và support route.
14. Đề xuất cách kiểm soát provider plugin/Terraform module/CRD version.
15. Đặt 6 outcome metrics và 6 guardrails.
16. Xử lý exception của app production và consumer chưa có owner.
17. Xác định evidence để đóng migration và gỡ version cũ.

### 27.2. Gợi ý hướng giải

- **Không bắt đầu bằng engine upgrade.** Trước tiên xác minh owner, inventory và driver/extension matrix.
- Reporting job chưa owner là **unknown**, không được tự coi tương thích.
- Nâng consumer có thể đọc cả v1/v2 trước khi producer phát v2, nếu contract cho phép.
- Giữ schema cũ trong thời gian coexistence; contract chỉ sau khi mọi consumer và scheduled job đã chuyển.
- Kiểm tra backup restore trên engine target và restore point cũ, không chỉ snapshot job.
- Exception cần risk owner, controls, expiry và migration plan.
- Nếu engine downgrade không hỗ trợ, phải có forward-fix/recovery plan.
- Không deprecate event v1 trước khi replay window 90 ngày và consumers cũ được xử lý.
- Định nghĩa success theo app/business validation, không chỉ provider operation.

## 28. Checklist công bố version và compatibility contract

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Phân biệt offering/engine/adapter/client/schema versions? | Metadata và ownership |
| Supported version ranges có nguồn? | Vendor docs, tested combinations, policy |
| Recommended version có rationale? | Security/support/performance |
| Có dependency inventory? | App, runtime, driver, schema, binding |
| Shared resource có consumer inventory đầy đủ? | Scheduled/batch/DR consumers |
| Compatibility types được đánh giá? | Wire, source, behavioral, data, operational |
| Có release notes/breaking changes? | Change impact record |
| Có version policy states? | Preview/supported/deprecated/EOL/blocked |
| Có ngày EOL và migration path? | Owner, guide, deadline, support |
| Có exception process? | Risk owner, controls, expiry |
| DB engine/driver/extensions đã test? | Integration matrix |
| Schema migration có expand-contract? | Coexistence, backfill, contract gate |
| Event schema có consumer compatibility? | Producer/consumer tests và replay window |
| Cache serialization/key format có version? | Old/new read/write strategy |
| Object format/metadata có version? | Backfill, readers và retention |
| Provider/IaC/operator/CRD versions tương thích? | Plan, conversion và state tests |
| TLS/auth/IAM/network có thay đổi? | Security/client compatibility tests |
| Backup/restore tooling tương thích? | Restore rehearsal theo source/target |
| Rollout có canary/waves? | Cohort, owner và observation |
| Abort criteria cụ thể? | Error/latency/lag/data-integrity limits |
| Rollback có thật sự khả thi? | Data/schema/engine constraints |
| Có forward-fix/recovery plan? | Decision path khi downgrade không hỗ trợ |
| Change có approval và audit? | Actor, owner, policy, operation ID |
| Developer được thông báo đủ sớm? | Notice, migration guide, office hours |
| Có support owner và escalation? | Catalog/runbook |
| Có metrics per tenant/consumer? | Compatibility coverage, version drift |
| EOL enforcement ở server-side? | Không chỉ ẩn option UI |
| Migration được xác minh business behavior? | Smoke tests/invariants |
| Version cũ chỉ retire khi hết dependency? | Inventory và owner sign-off |
| Catalog/template dùng recommended version? | Golden path và generated metadata |

## 29. Ghi nhớ

- **Version compatibility là hợp đồng giữa nhiều lớp**, gồm offering, provider adapter, engine, protocol, client/driver, schema, serialization, runtime, IAM/TLS và backup tooling.
- Phân biệt backward, forward, wire, source/binary, behavioral, data-format và operational compatibility. Một app start thành công không chứng minh dữ liệu và nghiệp vụ đúng.
- SemVer là tín hiệu, không thay thế release notes, compatibility matrix, integration tests và change-impact review.
- IDP cần inventory quan hệ **resource → binding → application → runtime/driver/schema** để biết ai bị ảnh hưởng trước một thay đổi.
- Supported, recommended, deprecated, EOL, blocked và unknown phải có nghĩa rõ, owner, deadline, support và migration path.
- Database upgrade cần kiểm tra engine, extensions, drivers, ORM, connection pools, backup/restore và schema; schema migration nên dùng expand-contract khi phù hợp.
- Queue/event stream cần kiểm soát producer/consumer coexistence, schema versions, replay window, offsets, DLQ và idempotency.
- Cache và object storage cũng có compatibility contract: key/serialization, TTL, object format, metadata, encryption và lifecycle.
- Provider API, IaC module, operator và CRD upgrades có thể tác động resource state; cần plan/state/CRD conversion tests.
- Rollout theo canary/waves với abort criteria, consumer-level metrics và validation. Phân biệt application rollback, schema rollback, engine downgrade và forward-fix.
- Deprecation là một quy trình sản phẩm: thông báo, inventory, migration guide, hỗ trợ, exception có expiry, enforcement và verify.
- Một IDP trưởng thành giúp developer **biết phiên bản nào được hỗ trợ, ứng dụng có tương thích không, cần làm gì khi nâng cấp và ai chịu trách nhiệm khi phát sinh lỗi**.

**Câu hỏi tự kiểm tra:** Một shared PostgreSQL instance được nâng engine thành công, tất cả HTTP health checks đều xanh, nhưng một batch job dùng driver cũ chạy vào cuối tuần và một consumer vẫn replay event schema cũ. Bạn sẽ định nghĩa điều kiện hoàn tất upgrade, cách giữ compatibility window và bằng chứng nào trước khi loại bỏ phiên bản cũ?
