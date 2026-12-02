# Data copy growth

## 1. Tình huống mở đầu: cùng một hồ sơ nhưng xuất hiện ở nhiều nơi

Một nền tảng học tập vận hành trên Spring Boot, PostgreSQL, Kafka, Redis, object storage và một hệ thống analytics. Khi phát hành tính năng báo cáo tiến độ, nhóm backend sao chép bảng `learner_profile` sang data warehouse để tổng hợp. Một nhóm khác bật HTTP request logging để điều tra lỗi; CI lưu database snapshot phục vụ integration tests; hệ thống tìm kiếm tạo index riêng; backups giữ nhiều generations; công cụ AI tạo vector embeddings từ ghi chú hỗ trợ.

Sau ba tháng, database chính chỉ tăng 8%, nhưng tổng dung lượng ở các hệ thống thứ cấp tăng mạnh. Không có ai chủ động đăng ký các bản sao mới vào data inventory. Khi một học viên yêu cầu xóa dữ liệu không còn cần thiết, nhóm vận hành chỉ xóa record trong PostgreSQL, còn bản sao ở warehouse, cache, logs, backups, vector index và bộ test vẫn còn.

Các biểu hiện có thể quan sát:

- Object storage chứa nhiều exports `learners-*.csv` và snapshots cũ.
- Một Kafka topic và DLQ giữ nhiều phiên bản event có email/điểm hơn dự kiến.
- Redis cache ghi duplicate entries do thay đổi key scheme.
- Data warehouse tạo bản materialized view cho mỗi báo cáo mới.
- Application logs tăng số lượng raw request/response payload khi DEBUG được bật.
- CI upload failed-test artifacts có SQL dumps chứa synthetic hoặc production-derived data.
- AI indexing lưu chunks, embeddings, metadata và batch artifacts ngoài source documents.

**Data copy growth** là việc **số lượng, kích thước, phạm vi, thời gian tồn tại hoặc mức phân tán của các bản sao dữ liệu** tăng lên theo thời gian. Trong bảo vệ dữ liệu, vấn đề không chỉ là tăng chi phí lưu trữ: mỗi bản sao bổ sung có thể có **mục đích sử dụng, quyền truy cập, retention, region, khả năng tái định danh, khả năng xóa và sự phụ thuộc khôi phục** khác nhau.

Bài thuộc chương **Monitoring** của module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`. Module hướng đến thiết kế chính sách phân loại/tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm, xác định mục đích và phạm vi chia sẻ đến masking, hạn chế thu thập, retention, xóa, bảo vệ log, bản sao và dữ liệu kiểm thử trong toàn vòng đời. Vì vậy, monitoring phải giúp phát hiện **data copies không được quản trị** và tạo evidence cho các quyết định cần thiết, chứ không tự tạo thêm kho PII khổng lồ để giám sát.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt bản sao **logical**, **physical**, **derived**, **temporary**, **replicated** và **historical**.
2. Thiết kế mô hình đo `copy count`, `logical bytes`, `physical bytes`, `copy surface`, `sensitive-data footprint` và độ tuổi/retention của bản sao mà không đếm sai.
3. Lập lineage từ nguồn đến DB replicas, materialized views, Kafka, cache, backups, log, exports, test/CI và AI/vector stores.
4. Thiết kế metrics/counters/labels an toàn với Prometheus/OpenTelemetry, SQL inventories và catalog.
5. Phát hiện baseline drift, growth spikes, orphan copies, missing TTL, unapproved recipients và retention overdue.
6. Tính tỷ lệ growth, duplication/amplification và đánh giá sai số khi nguồn telemetry chưa đủ coverage.
7. Thiết kế alert theo risk, classification, purpose và expected growth, tránh alert fatigue.
8. Tổ chức điều tra root cause, containment, retention/disposition, deletion reconciliation và kiểm chứng hậu điều kiện.
9. Áp dụng các ví dụ SQL, Java/Spring Boot, YAML, PromQL, Mermaid và test scenarios cho learning platform.

## 2. Khái niệm bản sao: phải biết mình đang đếm điều gì

### 2.1. Physical copy

Một bản sao vật lý là dữ liệu được lưu trong một thực thể storage khác: backup object, disk replica, blob version, local export, filesystem snapshot hoặc vendor storage. Physical replication có thể được hệ thống tự quản lý bên dưới; không phải mọi disk block replication đều hiển thị như một file trong data catalog.

### 2.2. Logical copy

Một bản sao logic là dataset/representation được tạo riêng cho mục đích truy cập hoặc xử lý: reporting table, read model, search index, transformed CSV, analytic event stream. Nó có thể dùng cùng physical storage underlying, hoặc có nhiều physical replicas.

### 2.3. Derived copy

Một biểu diễn được suy ra từ dữ liệu nguồn: aggregate report, materialized view, feature vector, embedding, risk score, redacted excerpt. Derived **không đồng nghĩa anonymous**: stable identifiers, small cohorts hoặc semantic vectors vẫn có thể linkable/infer personal information.

### 2.4. Temporary copy

File trong `/tmp`, intermediate data warehouse tables, Kafka retry queue, CI artifact, staging export, browser cache. “Temporary” là tên workflow chứ không phải bảo đảm đã có TTL/cleanup.

### 2.5. Replicated copy

DB read replica, Redis replica, Kafka partition replicas, object storage cross-region copy hoặc mirrored search index. Replication có thể cần cho availability, nhưng vẫn là copy cần retention, access và restore/deletion semantics.

### 2.6. Historical copy

Snapshots, object versions, transaction logs, audit histories, database PITR backups, archived partitions, prior prompt/versioned training datasets. Chúng có thể tồn tại sau khi dữ liệu live đã thay đổi hoặc bị xóa.

### 2.7. Một bản sao có nhiều chiều đo

| Thuộc tính | Ví dụ | Rủi ro nếu thiếu |
| --- | --- | --- |
| `assetRef` | REPORT-STORE-017 | Không liên kết được copy |
| `sourceRef` | learner_profile | Không trace source |
| `copyType` | WAREHOUSE_MATERIALIZED | Đếm sai với backup |
| `purposeRef` | COURSE_REPORTING | Không biết necessity |
| `classification` | CONFIDENTIAL | Không ưu tiên risk |
| `tenantScope` | TENANT-A | Cross-tenant exposure |
| `ownerRef` | data-reporting-team | Không có người xử lý |
| `createdAt` | UTC timestamp | Không đo age |
| `expiresAt` | UTC timestamp | Không biết retention |
| `bytesEstimate` | 400 MiB | Không đo footprint |
| `recipientRef` | analytics-vendor | Không biết sharing |
| `lineageVersion` | dataflow-v4 | Không xác định schema changes |
| `verificationState` | PARTIAL | Dễ false-pass |

### 2.8. Chú ý khi nói “một copy”

Một materialized view có thể được tính là **một logical dataset** nhưng underlying storage có 3 replicas và 5 snapshots. Nếu dashboard cộng tất cả vào một con số `copies=9` mà không định nghĩa đơn vị, sẽ khó so sánh. Bắt đầu bằng taxonomy và báo riêng logical copies/physical instances/versions/recipients.

## 3. Phân biệt data growth, copy growth và duplication

### 3.1. Data growth bình thường

Lớp học mới, bài nộp mới, certificate mới có thể làm source data tăng hợp lệ. Tăng source records không tự là duplicate; phải phân biệt business volume với replication/retention và data product growth.

### 3.2. Copy growth

Một dataset tạo thêm search index, read replica, report export, CDN preview và vendor sync. Các bản có thể không chứa toàn bộ fields nhưng tăng **số nơi cần bảo vệ**.

### 3.3. Byte growth

Backup retention kéo dài, compression ratio thay đổi, WAL/log tăng hoặc object versions được giữ lâu có thể làm physical bytes tăng mà logical dataset count không đổi.

### 3.4. Sensitive footprint growth

Một record ban đầu chỉ có email/score trong source DB; sau khi thêm trace raw request, email xuất hiện ở logs, analytics và support ticket. Tổng GB tăng nhỏ nhưng số recipients/quyền truy cập tăng lớn. Đây có thể là rủi ro cao hơn việc 100 GiB dữ liệu PUBLIC tăng do bài giảng mới.

### 3.5. Duplication/amplification

Với một tập source và các copies **đã định nghĩa cùng phạm vi**, có thể đo:

\[
\text{amplification ratio} =
\frac{\text{total in-scope logical stored bytes including copies}}
{\text{corresponding source logical bytes}}
\]

Đây là chỉ số vận hành, **không phải hằng số phổ quát**. Không cộng logical dataset bytes với provider-reported physical replica bytes hoặc compressed billed storage vì sẽ đếm chồng. Không so sánh raw source bytes với vector index bytes rồi kết luận số bản ghi bằng ratio.

### 3.6. Ví dụ số liệu minh họa

Giả sử source dataset 100 GiB logic. Có analytics export 60 GiB, search index 25 GiB, CDC-derived copy 80 GiB và temporary reports 15 GiB cùng phạm vi, không chồng đếm:

```text
Source logical bytes              100 GiB
Analytics                         60 GiB
Search index                      25 GiB
CDC-derived                       80 GiB
Temporary reports                 15 GiB
Total modeled logical bytes      280 GiB
Amplification ratio               2.8x
```

Con số giả lập. 2.8x không đồng nghĩa 2.8 copies: các representation có cấu trúc và fields khác nhau. Chưa bao gồm physical backups/replicas nếu chưa đo cùng denominator.

### 3.7. Khi denominator bằng zero hoặc unknown

Không tính ratio nếu source size chưa đo, không đồng nhất unit hoặc mapping ambiguous. Ghi `NOT_COMPUTABLE/UNKNOWN_COVERAGE` thay chia 0, suy copy count từ bytes hoặc tự cho 0%.

### 3.8. Rủi ro quan trọng hơn GB

Xếp ưu tiên theo `classification × reachability × purpose mismatch × retention overdue × number of recipients × deletion difficulty` theo risk model của tổ chức; không tự đặt phép nhân số học cho mọi trường hợp. Một PII file 10 KiB ở public bucket cần xử lý khẩn hơn 10 TiB backup được bảo vệ, còn hạn và cần cho DR.

## 4. Nguồn sinh bản sao trong hệ thống hiện đại

### 4.1. Dòng dữ liệu minh họa

```mermaid
flowchart TD
    APP["Learning service"]
    DB[("Primary PostgreSQL")]
    REPL[("Read replicas / PITR backups")]
    KAFKA[("Kafka topics, mirrors, DLQ")]
    CACHE[("Redis / CDN caches")]
    LOGS[("Logs / APM / traces")]
    WH[("Analytics warehouse")]
    EXP[("CSV/PDF exports")]
    CI[("CI/test artifacts")]
    AI[("AI prompts / embeddings / feature stores")]
    VENDOR["Third-party recipients"]
    APP --> DB
    APP --> KAFKA
    APP --> CACHE
    APP --> LOGS
    DB --> REPL
    DB --> WH
    WH --> EXP
    DB -. "Only by approved path" .-> CI
    APP --> AI
    KAFKA --> WH
    EXP --> VENDOR
    AI --> VENDOR
```

Sơ đồ là một kiến trúc học tập, không tự khẳng định mọi nhánh đang tồn tại. Trên thực tế, logs/SDK/sidecars có thể tạo copies không có code thay đổi trực tiếp.

### 4.2. Data warehouse

Ingestion tables, staging tables, materialized views, semantic models, temporary query results, report extracts, historical partitions và caches. Một báo cáo mới có thể tạo view mới nhưng không nhất thiết copy vật lý full data; inventory theo engine behavior và actual bytes.

### 4.3. Message brokers

Topic retention, mirrored clusters, replication factor, changelog topics, DLQs, retry queues, consumer offsets/state stores. `Kafka key` hoặc headers có email vẫn là sensitive data; không chỉ JSON payload. **Replication factor** là thiết lập độ bền, không thể nhân trực tiếp dung lượng topic với factor trong mọi billing/storage setup nếu compression, tiering, logs khác nhau.

### 4.4. Logs và telemetry

Request/response bodies, exception traces, SQL bindings, APM span attributes, browser session replay, failed diagnostics và index copies. Một thay đổi logger level có thể nhân volume nhanh mà không tăng business transactions.

### 4.5. Database backups

Full/incremental snapshots, WAL/archive logs, read replicas, PITR, object versions, restored test environments. Các artifacts phục vụ DR có lý do giữ hợp lệ; monitoring nhằm kiểm đúng số generations/TTL và access, không chỉ xóa hết.

### 4.6. Cache và search

Redis keys theo người/tenant, old key formats, CDN caches, search indexes, near-cache, client browser caches. Key prefix change hoặc cache invalidation bug dễ làm stale copies tồn tại lâu; đo keyspace TTL và provenance khi công cụ hỗ trợ.

### 4.7. AI và thử nghiệm

Prompt histories, retrieved chunks, embeddings, vector indexes, training/evaluation samples, feature store online/offline, notebooks và CI snapshot artifacts. Derived vectors/summaries có thể nhạy/linkable; số copies có thể tăng theo mỗi pipeline run hoặc model version.

### 4.8. Third parties và offline exports

Webhook endpoints, vendor SaaS, consultants, support portals, downloaded CSV/XLSX, email attachments và shared drives. Có thể không quan sát được dung lượng vật lý vendor; cần contract/assurance/inventory và trạng thái UNKNOWN thay giả “0 copies”.

## 5. Thiết kế data copy inventory và lineage

### 5.1. Phải có bản ghi cho mỗi managed copy

Một inventory tối thiểu nên có `copyRef`, sourceRef, transformationRef, data class, purpose, owner, location, tenant/subject scope, recipient, firstSeen/lastSeen, expected retention/expiry, size/counter, access controls và observation method.

### 5.2. Metadata ví dụ

```yaml
data_copy_inventory_item:
  copy_ref: COPY-SYNTH-ANALYTICS-017
  source_ref: learning.learner_profile
  source_version_ref: schema-v4
  copy_type: ANALYTICS_MATERIALIZATION
  copy_scope_ref: COURSE_COMPLETION_COHORT
  purpose_ref: APPROVED_COURSE_REPORTING
  owner_ref: analytics-data-steward
  classification: CONFIDENTIAL
  tenant_scope_ref: SYNTH-TENANT-A
  storage_location_ref: APPROVED-WAREHOUSE-REGION
  recipient_ref: INTERNAL-REPORTING
  created_at: "2026-11-30T03:00:00Z"
  retention_policy_ref: REPORTING-DERIVED-v2
  observed_logical_bytes: 104857600
  observed_at: "2026-11-30T03:05:00Z"
  observation_status: PARTIAL
```

Tất cả refs/values giả. Không ghi raw email, phone, filename chứa PII hoặc token vào inventory. Một `tenant_scope_ref` có thể linkable; catalog cần access control.

### 5.3. Source-of-truth cho inventory

Kết hợp approved data catalog, storage provider inventory, schemas, deployment manifests, vendor inventory, DB metadata, broker topic metadata, CI artifact catalog và controlled scans. Không phụ thuộc chỉ vào manually edited spreadsheet hoặc chỉ một scanner.

### 5.4. Lineage theo field

Một field `learner_profile.email` có thể tới `notification.recipient`, `gateway.requestLog`, `analytics.userKey`. Rename/transform không xóa sensitivity. Field lineage giúp nhận ra copy từ cùng source mà tên khác nhau, đặc biệt với hashed identifiers hoặc embeddings.

### 5.5. Snapshot thời điểm

Theo dõi `first_seen_at`, `last_seen_at`, `expected_expiry_at`, `last_verified_at` và policy version. Nếu một copy biến mất khỏi source list do monitoring outage, không vội kết luận đã xóa; cần check provider/inventory lag.

### 5.6. Orphan copy

Một copy không có declared source/purpose/owner/retention hoặc không còn liên kết với active system cần review. “Orphan” là **governance state**, không phải lệnh delete tự động: có thể chứa evidence đang hold hoặc phục vụ DR.

### 5.7. Historical lineage

Khi đổi schema/policy, dữ liệu cũ vẫn nằm trong topics/backups/exports. Inventory phải giữ historical dataflow versions và old recipients; không chỉ hiện “current architecture”.

### 5.8. Coverage status

Phân biệt `OBSERVED`, `INFERRED`, `ATTESTED`, `UNOBSERVED` và `STALE`. Một vendor chỉ báo tháng trước rằng backup đã hết hạn không tương đương thực đo bytes hôm nay. Dashboard cần denominator các nơi đã kiểm và unresolved gaps.

## 6. Mô hình đo lường: counter, gauge và inventory snapshots

### 6.1. Gauge cho trạng thái tại thời điểm đo

`data_copy_active_objects`, `data_copy_observed_bytes`, `data_copy_overdue_objects` và `data_copy_unowned_objects` có thể là gauges. Giá trị thay đổi lên/xuống theo create/delete/compaction. Một gauge giảm không chứng minh xóa do scanner mất quyền.

### 6.2. Counter cho sự kiện cộng dồn

`data_copy_created_total`, `data_copy_disposition_requested_total`, `data_copy_disposition_verified_total`, `data_copy_scan_errors_total` và `data_copy_unapproved_transfer_findings_total` là counters, nên tăng theo event được ghi tin cậy (có thể reset khi process restart). Không dùng counter tích lũy như current copy count.

### 6.3. Histogram cho latency và kích thước

`data_copy_age_seconds`, `data_copy_cleanup_duration_seconds`, `copy_object_size_bytes` histogram có thể giúp hiểu phân phối thay vì chỉ average. Nhưng metric labels không chứa per-subject IDs/path có PII; có thể cần bucket hóa size/risk theo nhóm.

### 6.4. Ba đại lượng cần tách

| Dimension | Chỉ số | Tránh hiểu nhầm |
| --- | --- | --- |
| Logical asset count | Số datasets/representations được quản lý | Không bằng số physical replicas |
| Physical storage footprint | Bytes provider báo trong phạm vi nhất định | Compression/tiering/replication làm khác logical bytes |
| Sensitive exposure footprint | Số nơi/roles/recipients có sensitive copies | Không nhất thiết tỷ lệ với GB |

Đo cả ba thay vì tối ưu một chỉ số GB có thể làm mất chức năng backup hợp lệ.

### 6.5. Normalization theo business traffic

Một ngày có 10 lần học viên mới khiến 100 events; ngày sau có 100 lần khiến 1.000 events. Copy growth đi cùng business volume có thể dự kiến. Có thể theo dõi `copies per 1,000 source events` hoặc `secondary bytes per eligible source byte` **khi scope đồng nhất**. Tránh diễn giải một ratio xấu từ mẫu số rất nhỏ.

### 6.6. Growth rate

\[
\text{absolute growth} = B_{t_2}-B_{t_1},\qquad
\text{relative growth} = \frac{B_{t_2}-B_{t_1}}{B_{t_1}}
\]

Khi `B_{t_1}=0`, ratio không xác định; report new appearance/growth category riêng. Nếu inventory snapshots có missing scans, không tính chênh lệch như genuine deletion/growth mà không đánh dấu coverage.

### 6.7. Unique copies vs object versions

Object storage có 10 versions của một logical key: count `currentKeys=1`, `objectVersions=10`. Reporting hai số riêng giúp phát hiện versioning costs/retention. Kafka 3 replicas của topic partition không tự là 3 independent data recipients; physical copies vẫn có operational risk nhưng audience khác.

### 6.8. Measurement error

Provider-reported bytes có thể delayed, compressed, estimated hoặc tính cả metadata; DB table size có indexes/TOAST, WAL và replicas tách; Kafka metrics phụ thuộc active/tiered/log segments. Luôn ghi `sourceOfMetric`, unit/aggregation, timestamp, accuracy/coverage.

## 7. Dashboard thiết kế theo rủi ro và vòng đời

### 7.1. Câu hỏi dashboard cần trả lời

1. Bản sao dữ liệu nhạy nào đang tăng?
2. Tăng vì số học viên mới hay do replication/export/logging không được duyệt?
3. Copy mới có owner, purpose, classification và retention không?
4. Có copies đã quá hạn hoặc không thể xác minh delete?
5. Copy nào có external recipient/public reachability?
6. Data subject deletion có bị stale/recreated bởi replay hay restore không?
7. Metrics scan được bao nhiêu phần của toàn bộ dataflow?

### 7.2. Các khung thông tin

| Panel | Nội dung |
| --- | --- |
| **Footprint trend** | Logical/physical bytes theo source và class |
| **Copy creation rate** | Copies mới theo type/pipeline |
| **Sensitive copies by destination** | Vendor, DB, logs, backup, CI, cache, AI |
| **Owner/purpose gaps** | Số copies orphan/unclassified |
| **Retention posture** | Due, overdue, hold, delete requested, verified |
| **Recipient expansion** | New external processors/regions/access scopes |
| **Restore/replay anomalies** | Deleted subjects reappearing (safe counts) |
| **Coverage/quality** | Scan success, stale inventories, unknown sinks |

### 7.3. Access-controlled dashboard

Một dashboard có per-tenant/subject refs hoặc storage location names có thể tiết lộ internal architecture/PII. Xuất counts/aggregates theo role, owner, purpose; không đưa raw learner IDs, emails, object paths hoặc signed URLs vào labels/tooltips. Drill-down tới protected catalog có audit.

### 7.4. Slice by data classification

Đối chiếu `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` và `UNKNOWN`. Một unclassified new copy không tự thuộc PUBLIC; nếu scanner không đọc được binary, ghi UNKNOWN, ưu tiên review theo risk.

### 7.5. Retention state panel

`ACTIVE_REQUIRED`, `ACTIVE_UNUSED`, `EXPIRY_DUE`, `OVERDUE`, `HOLD_RETAINED`, `DISPOSITION_REQUESTED`, `VERIFIED_IN_SCOPE`, `UNKNOWN_BACKUP` là các trạng thái hữu ích. Không cộng `DISPOSITION_REQUESTED` vào số “already deleted”.

### 7.6. Denominator/observability

Ví dụ synthetic:

```text
Known data-copy surfaces: 22
Instrumented with validated inventory: 17
Documented through vendor attestation only: 3
Unobserved/legacy surfaces: 2
Scope coverage: PARTIAL
```

Kết quả “0 unknown copies” trong 17 nơi đã scan không chứng minh 5 nơi còn lại sạch. Report denominators, last scan times và expected freshness.

### 7.7. Baseline by purpose

Backup có growth do new daily snapshots hợp lệ; caches tăng khi lớp học khai giảng; exam submissions tăng theo lịch thi. Alert nên có expected seasonal patterns và retention-specific upper bounds, không chỉ hardcode “tăng >10%” cho mọi workload.

### 7.8. Board vs operator view

Management view: risk-tier totals, overdue cases, unknown coverage, trend. Operator view: assetRef, jobRef, target, bytes estimate, lineage and safe evidence. User-facing privacy response: chỉ scope thông tin hợp lệ, không lộ cấu hình nội bộ hoặc subject khác.

## 8. Instrumentation mà không tạo thêm dữ liệu nhạy

### 8.1. Observability phải tối thiểu hóa chính nó

Một DLP detector có thể phát hiện email trong warehouse exports, nhưng không nên gửi **email gốc** vào metric labels hoặc incident alert. Một scanner lưu toàn raw file để đếm duplicates có thể tạo thêm bản sao khổng lồ. Ưu tiên metadata-only inventory, safe hashes/references khi hợp lệ, controlled scan và protected evidence.

### 8.2. Metric names minh họa

```text
data_copy_managed_assets{copy_type,classification,environment}
data_copy_observed_bytes{copy_type,classification,environment}
data_copy_created_total{pipeline,copy_type}
data_copy_retention_overdue{copy_type,classification}
data_copy_inventory_scan_failures_total{surface,error_class}
data_copy_policy_drift_findings_total{risk_tier,rule_code}
data_copy_deletion_verified_total{copy_type,verification_method}
data_copy_restored_deleted_records_total{copy_type}
```

Không gắn `email`, `phone`, `learner_ref`, `artifact_path` hay raw query string làm labels. Ngay cả `tenant_id` hoặc `request_id` high cardinality và có thể linkable; phân quyền/aggregation theo threat model.

### 8.3. Low-cardinality labels

`copy_type=BACKUP|CACHE|EXPORT|EVENT|LOG|AI_DERIVED` và `classification=CONFIDENTIAL` thường có số giá trị giới hạn. `copyRef` với hàng triệu values không thích hợp metric time series; lưu trong protected inventory DB, dùng safe drill-down qua caseRef.

### 8.4. Sampling

Sampling giúp giảm overhead nhưng có thể bỏ sót rare sensitive copies. Với **governance inventory** nên ưu tiên deterministic metadata scans và event-based discovery; nếu sampling, ghi detection limits và uncertainty. Một sample 0 findings không bằng toàn bộ inventory safe.

### 8.5. Payload-safe audit

```json
{
  "eventType": "DATA_COPY_CREATED",
  "copyRef": "COPY-SYNTH-017",
  "sourceRef": "LEARNING-EVENT-STORE",
  "copyType": "ANALYTICS_EXPORT",
  "classification": "CONFIDENTIAL",
  "ownerRef": "REPORTING-TEAM",
  "purposeRef": "COURSE_REPORTING",
  "retentionPolicyRef": "REPORTING-v2",
  "observationStatus": "PROVISIONAL",
  "rawDataLogged": false
}
```

Event này chưa chứng minh copy đã có ACL/TTL đúng; audit phải ghi thêm verification events. `rawDataLogged=false` chỉ là field mô tả, cần kiểm actual emitted logs.

### 8.6. Error paths

Scanner failed-to-read có thể ghi raw object path chứa email hoặc dump first 100 bytes vào stack trace. Ghi safe `copyRef,providerRef,errorClass`; nếu raw forensic sample cần, restricted vault có TTL/case access. Monitoring không được biến thành data leak thứ hai.

### 8.7. Data classification propagation

Khi source field được reclassified thành RESTRICTED, analytics materializations/search/cache copies phải review classification/recipient/retention theo lineage. Không coi bản sao đã được mask trước đó tự safe mà không xem inference/linkage.

### 8.8. Change capture vs periodic scans

Producer/outbox events giúp phát hiện copy mới gần realtime; object inventory/DB metadata/CI vendor reconciliation giúp bắt event bị mất, copied-by-hand hoặc historical artifacts. Kết hợp hai đường và đánh dấu lastSeen/version/coverage.

## 9. Prometheus/PromQL: nhận biết growth mà không lộ dữ liệu

### 9.1. Metrics giả định

Các expressions sau minh họa cách suy luận từ metric đã được ứng dụng export. **`data_copy_*` không phải metrics Prometheus/Spring Boot mặc định**; muốn dùng phải implement đúng gauge/counter và label policy.

### 9.2. Total observed logical bytes

```promql
sum(data_copy_observed_bytes{measurement_kind="logical"})
```

Chỉ hợp lệ nếu collector bảo đảm series không chồng đếm và dùng bytes với scope ổn định. Nếu một asset được hai scanners cùng đo, cần dedup trước export hoặc group theo copyRef ở protected backend, không ngây thơ cộng tổng.

### 9.3. Tăng dung lượng trong một ngày

```promql
sum(
  delta(data_copy_observed_bytes{
    measurement_kind="logical",
    classification="CONFIDENTIAL"
  }[1d])
)
```

`delta` tính chênh lệch cho gauge theo cửa sổ có samples; khi series xuất hiện/biến mất, mất metrics hoặc relabeling, không phản ánh toàn bộ growth. Không xem negative delta là deletion verified.

### 9.4. Tốc độ tạo copy

```promql
sum by (copy_type) (
  rate(data_copy_created_total[15m])
)
```

`rate` dành cho counter; kết quả là số events/giây trung bình trong cửa sổ, không phải active copy count. Nếu đếm duplicates do retry, instrument idempotent create events hoặc có compensation/dedup logic.

### 9.5. Overdue count

```promql
sum by (classification,copy_type) (
  data_copy_retention_overdue
)
```

Giả sử collector đã so dueAt và hold state theo đúng policy; không tính mọi copy đang legal hold là “overdue phải xóa” mà không có phân loại exception.

### 9.6. Inventory scan failures

```promql
sum by (surface) (
  increase(data_copy_inventory_scan_failures_total[1h])
)
```

Alert scan failure vì **mất visibility** có thể quan trọng như finding tăng. Không reset unknown assets về 0 khi collector down.

### 9.7. Growth ratio cần bảo vệ denominator

```promql
sum(data_copy_observed_bytes{measurement_kind="logical",layer="all"})
/
clamp_min(
  sum(data_copy_observed_bytes{
    measurement_kind="logical",
    layer="source"
  }),
  1
)
```

`clamp_min` ngăn chia 0 về mặt kỹ thuật **không làm số liệu có ý nghĩa khi source missing/zero**. Dashboard phải mask/mark `NOT_COMPUTABLE` trong trường hợp đó; query chỉ là ví dụ syntax. Đừng dùng hai metrics đồng thời tính source vào tổng nhiều lần.

### 9.8. Alert rule minh họa

```yaml
groups:
  - name: data-copy-monitoring
    rules:
      - alert: SensitiveCopyInventoryVisibilityLost
        expr: sum(increase(data_copy_inventory_scan_failures_total{risk_tier="HIGH"}[30m])) > 0
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "High-risk data-copy inventory scan has errors"
          description: "Review scanner coverage and source status; do not assume zero copies."
```

Prometheus rule syntax minh họa; values/thresholds không phải chuẩn chung. Thực tế phải test metric availability, reset behavior, missing series, rule ownership và incident routing.

## 10. Baseline, anomaly detection và alert budgets

### 10.1. Expected growth model

Không thể nhận diện abnormal growth nếu không biết **điều gì dự kiến xảy ra**. Ví dụ mỗi ngày có một approved snapshot, một weekly full backup, cache TTL 30 phút theo policy, data warehouse refresh mỗi giờ. Một spike đúng ngày audit export được phê duyệt có thể không phải violation, nhưng vẫn cần TTL.

### 10.2. Baseline dimensions

| Dimension | Cách nhóm | Lưu ý |
| --- | --- | --- |
| Data class | Public/Internal/Confidential/Restricted | Unknown không tính như Public |
| Source/pipeline | service hoặc data product | Không đưa person IDs vào labels |
| Environment | prod/staging/test | Prod-derived test vẫn sensitive |
| Time | hour/day/week | Exam-seasonality ảnh hưởng |
| Destination | database/log/backup/vendor/cache | Hidden copies unknown |
| Copy stage | active/temporary/archive/expired/hold | States phải thống nhất |
| Access exposure | restricted/shared/public | Reachability có trọng số |

### 10.3. Static quotas và dynamic baselines

Một quota `≤N approved daily exports` tốt cho pipeline định kỳ; threshold dựa percent increase thích hợp khi traffic biến thiên. Có thể dùng combined rule: sudden growth + unusual class/recipient + no approved job. Không dùng ML anomaly detector mà không quản false positives/false negatives và retraining.

### 10.4. Alert theo mục đích

Một exam event stream tăng trong kỳ thi có thể hợp lệ nhưng still within retention; một support-note export mới đến unknown vendor, dù chỉ một file, cần alert ngay. “Alert only if bytes > 1 GiB” sẽ bỏ rò dữ liệu nhỏ nhưng cực nhạy.

### 10.5. Risk budget

Định nghĩa budgets cho copies/data products theo context: maximum temporary export age, number of unowned confidential copies, unknown third-party recipients, retention overdue grace, and storage cap. Đây là **policy thresholds**, không phải giới hạn pháp lý chung.

### 10.6. Alert suppression an toàn

Không mute mọi alert trong ngày migration khi có unapproved public bucket. Suppress có scope/time/owner/justification và vẫn giữ critical exposure findings. Exemptions phải được theo dõi/auto-expire.

### 10.7. Correlate release changes

Đối chiếu growth với deployment changes, logger levels, new cache key format, schema migrations, reporting batch schedules, CI pipeline config hoặc retention job failures. Correlation giúp ưu tiên điều tra, không tự chứng minh nguyên nhân.

### 10.8. Khi không có baseline

Khởi tạo inventory snapshot và “first-seen assets”, sau đó establish expected behavior qua nhiều chu kỳ hợp lệ. Trước khi đủ dữ liệu, dùng rule-based guardrails (unapproved external recipient, no TTL, public restricted copy), ghi `BASELINE_INSUFFICIENT` thay tạo confidence giả.

## 11. PostgreSQL: inventory và đo bản sao trong database

### 11.1. PostgreSQL có những loại footprint nào?

Primary tables, indexes, TOAST storage, materialized views, partitions, read replicas, WAL segments, backups và restored DBs có scope khác nhau. Một query metadata trên primary không cho biết toàn bộ storage ở cloud snapshot/replica/CI/vender.

### 11.2. Liệt kê size của relations

```sql
-- Metadata-only example for an authorized PostgreSQL role.
-- Không đọc row-level PII và không tự kết luận mọi replica/backup.
SELECT
    n.nspname AS schema_name,
    c.relname AS relation_name,
    c.relkind AS relation_kind,
    pg_total_relation_size(c.oid) AS total_bytes
FROM pg_class AS c
JOIN pg_namespace AS n ON n.oid = c.relnamespace
WHERE n.nspname NOT IN ('pg_catalog', 'information_schema')
  AND n.nspname NOT LIKE 'pg_toast%'
  AND c.relkind IN ('r', 'm', 'p')
ORDER BY pg_total_relation_size(c.oid) DESC;
```

`pg_total_relation_size` có thể tính indexes/TOAST cho relation phù hợp; với partitioned parent, child partitions và statistics engine-specific cần cách tổng hợp cẩn thận. Query không báo size physical read replicas, WAL archive ngoài DB, snapshots hay files xuất ra.

### 11.3. Table vs index bytes

```sql
SELECT
    schemaname,
    relname,
    pg_size_pretty(pg_relation_size(relid)) AS main_relation_size,
    pg_size_pretty(pg_indexes_size(relid))  AS index_size,
    pg_size_pretty(pg_total_relation_size(relid)) AS total_size
FROM pg_stat_user_tables
ORDER BY pg_total_relation_size(relid) DESC;
```

Một index mới làm bytes tăng nhưng chưa chắc có new logical copy dataset; vẫn cần classification/retention/permission review nếu index chứa searchable PII. `pg_stat_user_tables` phản ánh các relations người dùng trong scope và không phải toàn storage inventory.

### 11.4. Materialized views

```sql
SELECT
    schemaname,
    matviewname,
    ispopulated
FROM pg_matviews
ORDER BY schemaname, matviewname;
```

`is populated` không đo bytes; join metadata với `pg_class` hoặc dùng `pg_total_relation_size` trong authorized query nếu cần. Một materialized view giữ data values dù source đã được sửa cho tới khi refresh/rebuild, nên monitoring cần stale/deletion propagation policy.

### 11.5. Replication slots và WAL retention

Logical replication slot hoặc downstream CDC consumer bị lag có thể giữ WAL lâu hơn dự kiến; rủi ro vừa về disk growth vừa về availability. Kiểm các views/metrics tương ứng phiên bản, slot active/restart LSN/lag và WAL capacity trong phạm vi permission. Không tự drop replication slot production để giảm bytes nếu chưa hiểu CDC/recovery impact.

### 11.6. Database metadata không là toàn bộ privacy inventory

Một table 300 GiB có thể có data mostly synthetic hoặc PUBLIC; một table 50 KiB chứa credentials/identity doc references có risk cao. Kết hợp catalog classification, purpose, access, retention và row-level dataflow — không phải chỉ top tables by size.

### 11.7. Changes between scans

`VACUUM`, autovacuum, partition rollover, index rebuild, compression và DB internal page reuse có thể làm reported bytes biến động mà logical records không giảm tương ứng. Đừng diễn giải một decrease là verified deletion của user data.

### 11.8. Không quét toàn PII để “đếm bản sao”

Tránh `SELECT * FROM learner_profile` rồi gửi rows sang monitoring system. Dùng metadata/query plans/aggregates khi đủ, restricted catalog lookup cho lineage và DLP scan có kiểm, không tạo “monitoring raw extract” ngoài scope.

## 12. SQL schema cho data-copy inventory và observations

### 12.1. Asset và observation khác nhau

Một `copy_asset` mô tả bản sao có owner/purpose/source; `copy_observation` mô tả kết quả scan tại một thời điểm. Không overwrite discovery history khiến mất dấu thời điểm mới/expired/missing scan.

### 12.2. SQL DDL minh họa

```sql
CREATE TABLE data_copy_asset (
    copy_ref             VARCHAR(160) PRIMARY KEY,
    source_ref           VARCHAR(160) NOT NULL,
    copy_type            VARCHAR(80) NOT NULL,
    classification      VARCHAR(40) NOT NULL,
    purpose_ref          VARCHAR(160),
    owner_ref            VARCHAR(160),
    destination_ref      VARCHAR(160) NOT NULL,
    retention_policy_ref VARCHAR(160),
    copy_state           VARCHAR(60) NOT NULL,
    first_seen_at        TIMESTAMPTZ NOT NULL,
    expected_expiry_at   TIMESTAMPTZ,
    record_version       BIGINT NOT NULL DEFAULT 1
);

CREATE TABLE data_copy_observation (
    observation_ref        VARCHAR(160) PRIMARY KEY,
    copy_ref               VARCHAR(160) NOT NULL
                           REFERENCES data_copy_asset(copy_ref),
    observed_at            TIMESTAMPTZ NOT NULL,
    logical_bytes          BIGINT,
    physical_bytes         BIGINT,
    logical_object_count   BIGINT,
    physical_instance_count BIGINT,
    measurement_scope_ref  VARCHAR(160) NOT NULL,
    observation_method     VARCHAR(60) NOT NULL,
    observation_status     VARCHAR(60) NOT NULL,
    scan_run_ref           VARCHAR(160) NOT NULL
);

CREATE INDEX idx_copy_observed_at
    ON data_copy_observation(copy_ref, observed_at DESC);
```

Đây là schema minh họa, không phải migration production sẵn dùng. Cần unique constraints phù hợp cho idempotent scan events, approved enums, tenant isolation, policy/version tables, safe foreign keys, permission and retention cho inventory itself.

### 12.3. Tách logical/physical trong observation

Nếu chỉ đo được logical bytes, đặt `physical_bytes=NULL` (unknown), không điền cùng giá trị hoặc 0. `measurement_scope_ref` chỉ rõ “primary relation including indexes” hay “compressed billed object” để tránh cộng sai.

### 12.4. Tìm copies không có owner/retention

```sql
SELECT copy_ref, source_ref, copy_type,
       classification, destination_ref, first_seen_at
FROM data_copy_asset
WHERE owner_ref IS NULL
   OR purpose_ref IS NULL
   OR retention_policy_ref IS NULL
ORDER BY first_seen_at;
```

Đây là **candidate review list**, không tự cho xóa. Một artifact có legal hold nhưng catalog incomplete cần bổ sung owner/hold metadata trước destructive action.

### 12.5. Tìm copies đến hạn

```sql
SELECT copy_ref, source_ref, destination_ref,
       copy_state, expected_expiry_at
FROM data_copy_asset
WHERE expected_expiry_at < NOW()
  AND copy_state IN ('ACTIVE', 'TEMPORARY', 'EXPIRE_REVIEW_DUE');
```

Query này không tự re-evaluate hold, preservation requirements hay policy effective version. Chỉ đưa vào retention reviewer/disposition workflow.

### 12.6. Đo growth không lấy khoảng thời gian sai

So hai scans có cùng `measurement_scope_ref`, loại bỏ missing/failed observations, và phải xử lý copies mới/sau xóa; một `JOIN` giữa observations không có version/scope filter sẽ so apples/oranges.

```sql
-- Illustrative comparison between two verified scan IDs.
SELECT
    b.copy_ref,
    a.logical_bytes AS before_bytes,
    b.logical_bytes AS after_bytes,
    b.logical_bytes - a.logical_bytes AS delta_bytes
FROM data_copy_observation a
JOIN data_copy_observation b
  ON a.copy_ref = b.copy_ref
 AND a.measurement_scope_ref = b.measurement_scope_ref
WHERE a.scan_run_ref = :verified_scan_before
  AND b.scan_run_ref = :verified_scan_after
  AND a.observation_status = 'OBSERVED'
  AND b.observation_status = 'OBSERVED'
  AND a.logical_bytes IS NOT NULL
  AND b.logical_bytes IS NOT NULL;
```

Chỉ so copies tồn tại ở cả hai scans, không tính newly created/deleted assets; cần thêm full outer comparison/reconciliation để có tổng growth có nghĩa.

### 12.7. Access và integrity

`copy_ref/source_ref/destination_ref` có thể tiết lộ internal topology, tenant relationships hoặc personal identifiers nếu dùng tên không an toàn. Dùng opaque refs, separate protected mapping, read-only dashboards và audit update/delete quyền. Không cho scanner tự set `verified_deleted` khi chỉ không thấy object một lần.

### 12.8. Lifecycle của inventory

Giữ minimal metadata về deletion/retention outcomes theo nghĩa vụ, xóa/expire raw observation details không cần. Một inventory log không phải nơi giữ toàn source PII vô hạn.

## 13. Java/Spring Boot: phát metrics an toàn

### 13.1. Từ audit events tới counters

Một service có thể biết khi tạo report/export/cache copy; ghi immutable safe event và increment counter chỉ sau khi actual operation thành công. Không đếm attempts fail như copies đã tồn tại.

### 13.2. Record event minh họa

```java
package com.example.learning.monitoring;

import java.time.Instant;

public record CopyLifecycleEvent(
        String eventRef,
        String copyRef,
        String copyType,
        String sourceRef,
        String classification,
        String purposeRef,
        String outcomeCode,
        Instant occurredAt
) {}
```

Đây là domain record, không có runtime validation. Fields phải lấy từ catalog/trusted context, không tự gán `classification=PUBLIC` do client input; `copyRef` vẫn linkable trong protected backend.

### 13.3. Counter dùng Micrometer

```java
package com.example.learning.monitoring;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

public final class CopyCreationMetrics {
    private final MeterRegistry registry;

    public CopyCreationMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordApprovedCreation(
            String copyType,
            String classification) {
        Counter.builder("data.copy.created")
                .tag("copy_type", allowlistedCopyType(copyType))
                .tag("classification",
                        allowlistedClass(classification))
                .register(registry)
                .increment();
    }

    private static String allowlistedCopyType(String input) {
        return switch (input) {
            case "EXPORT", "BACKUP", "CACHE", "EVENT", "AI_DERIVED" -> input;
            default -> "OTHER";
        };
    }

    private static String allowlistedClass(String input) {
        return switch (input) {
            case "PUBLIC", "INTERNAL", "CONFIDENTIAL",
                    "RESTRICTED", "UNKNOWN" -> input;
            default -> "UNKNOWN";
        };
    }
}
```

Spring/Micrometer registry/exporter convention có thể đặt tên Prometheus khác (ví dụ dot-separated metrics thành underscores với `_total`); kiểm **actual exporter name**. Code minh họa, cần DI/config, controlled event semantics, idempotent creation and retry handling. Một counter không tự cập nhật asset inventory.

### 13.4. Tránh per-user labels

Anti-pattern:

```java
Counter.builder("data.copy.created")
    .tag("learner_email", learnerEmail)
    .tag("copy_ref", copyRef)
    .register(registry)
    .increment();
```

Ngoài rò PII, high-cardinality labels làm metrics cardinality tăng theo copies/users. Lưu exact copyRef trong protected inventory/event ledger; metric chỉ dùng dimensions có cardinality giới hạn.

### 13.5. Gauge inventory count

```java
package com.example.learning.monitoring;

import java.util.concurrent.atomic.AtomicLong;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;

public final class CopyInventoryGauge {
    private final AtomicLong observedCopies = new AtomicLong(0);

    public CopyInventoryGauge(MeterRegistry registry) {
        Gauge.builder("data.copy.observed", observedCopies,
                        AtomicLong::get)
                .description("Observed managed data copies in current scope")
                .register(registry);
    }

    public void setFromVerifiedInventory(long copies) {
        if (copies < 0) {
            throw new IllegalArgumentException("negative count");
        }
        observedCopies.set(copies);
    }
}
```

Nếu inventory scan failed, **không set 0**; giữ last-known observation với `stale`/scan health metric riêng, hoặc thiết kế missing semantics. Tránh export stale gauge như fresh truth; dashboard phải chỉ rõ freshness.

### 13.6. Event stage đúng

`COPY_REQUESTED` khác `COPY_CREATED`, `COPY_UPLOADED`, `COPY_VERIFIED_IN_VAULT` và `COPY_DELETED_VERIFIED`. Metrics từ các stages riêng, không tính “job scheduled” là bytes đã tạo hoặc “DELETE accepted” là purge.

### 13.7. Error paths

Không log raw file path có email hoặc object signed URL khi instrumentation fail. Ghi safe reason codes (SCANNER_TIMEOUT, INVENTORY_SCOPE_DENIED) và protected jobRef; không in toàn exception nếu nó chứa raw request.

### 13.8. Tách metrics khỏi inventory

Micrometer/Prometheus phù hợp aggregate trends; catalog/relational ledger phù hợp exact copyRef/version/hold/evidence. Không cố nhét hàng triệu file IDs vào Prometheus labels.

## 14. Collector và reconciliation workflow

### 14.1. Hai đường phát hiện

**Event-driven:** producer/report job khai báo copy created/updated/deleted. **Scan-driven:** kiểm tra actual storage metadata hoặc vendor inventory định kỳ. Event giúp nhanh; scan phát hiện missed events/manual exports/legacy copies.

### 14.2. Pipeline minh họa

```mermaid
flowchart LR
    EV["Copy lifecycle events"]
    SC["Metadata-only controlled scans"]
    CAT[("Protected copy catalog")]
    EVAL["Policy/lineage/retention evaluator"]
    MET["Safe aggregated metrics"]
    CASE["Review/remediation cases"]
    AUD[("Evidence ledger")]
    EV --> CAT
    SC --> CAT
    CAT --> EVAL
    EVAL --> MET
    EVAL --> CASE --> AUD
```

Không chuyển raw objects sang central collector chỉ để tìm sizes. Nếu content classification scan cần bytes, xử lý trong controlled trust zone, chỉ xuất safe findings/evidence references.

### 14.3. Reconcile discovered vs declared

Một scanner thấy `export-2026-11-30.csv` trong bucket nhưng không có manifest từ job. Gắn `ORPHAN_CANDIDATE`, find owner/purpose/retention/source bằng controlled metadata, không tự xóa do missing manifest. Nếu file public chứa PII có evidence, contain exposure sớm trong khi điều tra.

### 14.4. Scan consistency

Object inventory/listing có thể lag; permissions/region filters có thể làm missing objects. Khi `listObjects` trả 0 do invalid credential, đó là scan failure, không phải “all data purged”. Ghi scan run status, coverage, cursor/pagination và retry context.

### 14.5. Idempotent ingestion

Event scanner chạy lại hoặc Kafka redeliver có thể tạo duplicate inventory items. Dùng stable copyRef/storage object version/scanRunRef và uniqueness rules, không đếm mỗi observe là new copy. Nếu copyRef collisions across tenant/region, scope key phải chính xác.

### 14.6. Source-of-truth cho disposition

Copy ledger có thể ghi `DELETION_REQUESTED`; scan xác minh absent; retention evaluator kiểm hold và policy. Đừng cho scanner tùy ý xoá source hoặc đánh `VERIFIED` nếu không có authority/evidence.

### 14.7. Soft-fail scan

Một vendor API unavailable chỉ làm coverage `UNKNOWN/STALE` và alert, không ngừng toàn monitoring cũng không trả 0. Critical restricted copy findings không được silently suppressed vì collector gặp nhiều errors.

### 14.8. Permission scope

Collectors cần quyền đọc **metadata cần thiết**, không quyền bulk download mọi PII; deletion executor là role riêng. Tránh trao API keys với quyền delete vào dashboard process chỉ để read sizes.

## 15. Object storage, snapshots và file exports

### 15.1. Một object key có thể nhiều versions

Cloud object versioning giữ prior versions; current object count không bằng total physical versions. Inventory nên phân biệt `current objects`, `noncurrent versions`, `delete markers`, multipart incomplete uploads, lifecycle transitions, replicas và vendor-managed internal copies khi có visibility.

### 15.2. Prefix không là classification

`tmp/` hoặc `reports/` có thể chứa full gradebook; không suy `PUBLIC` từ filename. Một object metadata tag `classification=RESTRICTED` vẫn cần IAM/bucket policy/retention. Verify actual effective permissions.

### 15.3. Upload retries

Một job lỗi sau khi upload nhưng trước khi update DB có thể tạo duplicate version/file hoặc orphan object. Correlate jobRef/objectVersion, cleanup incomplete multipart uploads và retry idempotency; không chỉ xóa latest listed object bằng prefix mà không xem holds.

### 15.4. Storage-class transitions

Chuyển object sang cold/archive tier giảm cost nhưng không giảm số copies hoặc sensitivity. Một 100 GiB archive giữ lâu hơn purpose vẫn là retention risk dù billing thấp.

### 15.5. Pre-signed URLs

Signed download links là capabilities; không lưu full query signature trong metrics/logs/alerts. Link expiry ngăn một số future accesses nhưng không xóa object/offline files.

### 15.6. Export ownership

Một CSV report nên có `exportRef`, requestedBy, purpose, data classification, approved fields, recipient, createdAt/expiresAt, exact object version và deletion workflow. Tránh exports dùng filenames chứa email hoặc raw SQL filter.

### 15.7. Backup retention

Snapshot count tăng có thể do retention failure, but DR policy có justified generations. Monitor expected schedule, retention expiry, PITR chain dependencies, restore ability và legal hold; xóa snapshot trái thứ tự có thể làm gián đoạn recovery.

### 15.8. Physical vs logical accounting

Provider size metadata có thể là compressed stored bytes hoặc object payload size; cross-region replicas có billing riêng. Khi báo `total_bytes`, cần rõ include/exclude metadata, replication, dedup và backed-up source, không gộp inconsistent units.

## 16. Kafka/CDC: message amplification, retention và DLQ

### 16.1. CDC có thể copy nhiều hơn business event

Change Data Capture có thể phát before/after row images, metadata và keys. Khi nguồn có email, grade hoặc support notes, các trường đó có thể xuất sang broker ngay cả khi consumer chỉ cần status. Producer-side field projection và internal CDC segregation thường quan trọng hơn việc mong consumer tự bỏ fields.

### 16.2. Những nơi data lưu trong messaging

- Primary topics/partitions.
- Replicated log segments.
- Mirrored or cross-region clusters.
- Retry topics và DLQ.
- Connect sink/export stores.
- Consumer state stores, changelog, checkpoints.
- Local files/snapshots phục vụ replay.
- Schema registry examples hoặc support diagnostics (nếu lỡ dùng real payload).

Một topic có replication factor 3 có thể tồn tại nhiều physical log replicas; message key/header/payload cần xem đồng bộ, không nhân thẳng 3 vào một logical copy count.

### 16.3. Lag và retention không tương đương

Consumer lag tăng có thể khiến hệ thống giữ thêm historical segments hoặc khiến consumer read/replay rất nhiều; log retention về thời gian/dung lượng tùy cấu hình và connector. Một topic bytes spike có thể do traffic business, retention misconfig, compaction lag hoặc DLQ retries. Root cause phải dựa actual logs/metrics/retention settings.

### 16.4. Retry duplication

Một message fail 10 lần có thể được copy sang retry/DLQ nhiều lần nếu policy/tool tạo copies; hoặc chỉ update attempt metadata tùy kiến trúc. Monitor `retryEventCopies`, `DLQ age`, `rawPayloadLoggingFindings` và idempotency; không mặc định mọi retry đồng nghĩa 1 file vật lý mới.

### 16.5. Keys và headers

Kafka key có thể là hashed email, stable learnerRef, routing token; headers chứa trace ID, signed links, raw JWT nếu thiết kế sai. Metrics chỉ ghi safe eventType/topicClassification, không ghi raw keys/headers. Nếu content scan phát hiện PII, bảo vệ original evidence trong restricted vault.

### 16.6. Schema evolution

Một additive field `guardianPhone` có thể không phá consumer parsing nhưng tăng sensitive footprint trên mọi topic replica, replay và DLQ. CI nên diff event schema/classification và audit recipients before rollout. Schema compatibility không đồng nghĩa privacy compatibility.

### 16.7. Tombstones/deletion

Compaction/tombstones có semantics riêng và độ trễ; một delete marker không chứng minh mọi segment/mirror/backup đã purge. Consumer rebuild read model từ old events có thể tái tạo deleted records; need deletion ledger/epoch and post-restore reconciliation.

### 16.8. Tăng copy sau release

Nếu một code change thay `LearnerStatusChanged` minimal event bằng full entity serialization, bytes/event và PII footprint tăng. Điều tra gồm schema version, payload size distribution, new fields, log/trace paths, event rate, vendor subscriptions và old retention history.

## 17. Logging/telemetry: nguồn phình dữ liệu dễ bị che khuất

### 17.1. Logging volume không bằng log necessity

Application log increase có thể do traffic tăng, error loop, DEBUG/TRACE enabled, full request body capture hoặc exception rethrow. Phân biệt event count, average event size, field set, retention, sink copies và user/tenant mix.

### 17.2. Chỉ số tham khảo

| Metric | Hỗ trợ phát hiện | Hạn chế |
| --- | --- | --- |
| `log_ingested_bytes` | Pipeline log volume | Không chứng minh PII |
| `log_events_total` | Event rate spike | Chưa xét message size |
| `mean_log_event_bytes` | Full payload logging | Large safe stack cũng tăng size |
| `sensitive_log_field_findings` | PII/secrets in output | Scanner false negatives |
| `debug_logger_levels_active` | TRACE/DEBUG in prod | Some levels may be justified |
| `log_retention_overdue` | Out-of-policy sinks | Need legal holds |
| `apm_span_payload_findings` | Unsafe tracing attributes | Detection coverage matters |
| `ci_log_export_bytes` | Logs copied to CI/vendor | Not all exports observed |

### 17.3. Request/response bodies

Không bật raw HTTP body capture để đếm growth. Khi cần chẩn đoán, dùng route template, status, latency, reason code, safe requestRef; debug data có bản sao riêng trong restricted vault nếu thật cần và được duyệt.

### 17.4. SQL bind logs

Logging SQL statement text khác logging bind values; Hibernate/driver TRACE categories/versions có thể ghi parameters. Nếu analytics/log bytes tăng sau bật SQL TRACE, điều tra effective runtime settings, not only source code config. Cấm log raw emails/grade/support fields vào shared sink.

### 17.5. Stack traces và exception messages

`exception.getMessage()` có thể chứa raw URL, SQL literal, input. Khi exception xảy ra liên tục, cùng PII nhân nhiều lần trong centralized logs, alert payload và error tracking vendor. Chuẩn hóa safe error code/refs; giữ forensic details ở protected channel có retention nếu cần.

### 17.6. Tracing baggage/metrics labels

Một trace span mang `learnerEmail` được fan-out sang các services/APM, làm copy count tăng theo call graph. Không đưa person-level IDs/capability tokens vào baggage/labels. Dùng opaque correlation refs với protected lookup, giới hạn propagation và TTL.

### 17.7. Log archive và replicas

Một log record có thể nằm trong local buffer, shipper, SIEM indexes, cold archive, vendor APM và incident ticket. Monitor copy lineage/endpoints thay vì chỉ Logstash/collector storage bytes; retention phải theo sink.

### 17.8. Alert khi verbose logging bật quá hạn

Một privileged logging change cần owner, reason, approval, expiry, auto-rollback và audit. Monitor settings drift; đừng dùng user-controlled HTTP header để bật debug globally.

## 18. Cache, search index và CDN: stale copies phát triển âm thầm

### 18.1. Cache key explosion

Thay đổi key từ `learner:{id}` sang `learner:{id}:{locale}:{course}:{view}` có thể nhân số entries. Một bug gắn timestamp vào key sẽ tạo entry mới mỗi request, không còn hit rate hợp lý, kéo dài PII footprint nếu TTL không đúng.

### 18.2. Cache TTL monitoring

Nên quan sát key counts, estimated bytes, memory pressure, TTL distributions, expired-vs-evicted counts, namespace ownership và policy mismatches. Redis TTL semantics có thể khác theo command; không kết luận “có expire config” nghĩa mọi keys đã có TTL.

### 18.3. Redis snapshots

RDB/AOF/replication có thể giữ các bản sao recovery của cached PII. Một cache entry hết TTL trong live Redis không chứng minh snapshot/backup đã purge tức thời. Xem backup lifecycle/restore procedure.

### 18.4. Read model duplication

Một search index có document copy đầy đủ hồ sơ ngoài purpose; index may include hidden stored fields, analyzer tokens, history và replicas. Không dựa vào UI chỉ hiển thị displayName để kết luận search engine không lưu email/phone.

### 18.5. Materialized view và stale access

DB source xóa learner, search index chưa nhận tombstone, nên API tìm kiếm vẫn trả record. Monitor deletion propagation lag và stale-hit checks trong scoped synthetic tests, không query real IDs hàng loạt qua public endpoint.

### 18.6. CDN/browser caches

Một signed certificate link có thể bị cache ở CDN hoặc browser; HTTP cache headers, auth scope, invalidation và TTL cần review. Revoke source object access không chứng minh mọi offline downloads/browser copies biến mất.

### 18.7. Cache amplification metric

`cacheBytes/sourceEligibleBytes` có thể hữu ích nếu source scope và cache object set đồng nhất. Khi bytes source rất nhỏ nhưng cache serialized entries dài, ratio cao có thể bình thường; kết hợp TTL, misses, uniqueness và classification.

### 18.8. Remediation an toàn

Không xóa toàn Redis namespace production khi chỉ có một key prefix bug nếu cache chứa locks/session/state quan trọng. Xác định affected keys, owners, functional consequences, backup requirements, plan rollback và verify no stale response; test đúng tenant/source.

## 19. CI/CD, staging/test copies và local developer artifacts

### 19.1. “Test” không bảo đảm dữ liệu giả

Một CI pipeline có thể restore production snapshot để reproduce lỗi, tạo DB data copy ngoài chính sách; nếu staging/dev có quyền rộng hơn, risk tăng. Dùng synthetic/test datasets hoặc approved production-derived transformation với access/TTL.

### 19.2. Test artifact growth

JUnit reports, screenshots, Cypress/browser videos, heap dumps, SQL snapshots, failed assertion diffs, coverage results, profiler captures và build caches có thể được upload per run. Khi workflow fail loop, artifacts nhân lên nhanh.

### 19.3. Snapshot tests

Test snapshot được tạo từ real API response có thể chứa names/emails/scores. Commit vào Git và CI retention biến nó thành copy lịch sử trong repository. Dùng synthetic fixtures và verify artifact fields before commit/upload.

### 19.4. Orphan developer copies

Local `dump.sql`, `users.csv` hoặc notebook cache không xuất hiện trong object storage inventory. DLP, endpoint governance, developer education và approved sandbox controls cần phối hợp; không nghĩ centralized scanner thấy mọi laptop.

### 19.5. CI artifact retention

Job logs/artifacts có thể khác TTL, public visibility, fork permissions và provider export. Kiểm GitHub/GitLab/Jenkins/other runtime đúng product/version; không giả định mặc định. Với protected test outputs, short TTL và least privilege, xóa theo policy.

### 19.6. Secrets và debug

`set -x`, printing environment và failed commands có thể đẩy credentials vào build logs; security scanners/alert phải ghi redacted findings. Một log dưới 10 KiB vẫn critical nếu chứa API token.

### 19.7. Growth drivers

- Build caches không có eviction policy.
- Each PR uploads screenshots/video dù test pass.
- Re-run pipeline creates unique artifact name.
- Test DB container volumes không cleanup khi failure.
- Backup export job dùng timestamped folders nhưng không TTL.
- Legacy branch pipeline giữ artifacts không owner.

### 19.8. Reconciliation

CI inventory/copy ledger nên có repo/pipeline/jobRef, environment, artifactType, classification, owner, purpose, TTL, lastSeen. Không đưa commit author email/test personal data vào metric label. Hidden self-hosted runner disks cần coverage riêng.

## 20. Analytics/AI: growth của derived copies và khó khăn xóa

### 20.1. Derived stores đa tầng

AI/RAG pipeline có thể tạo source document copy, OCR text, chunks, embeddings, metadata, vector index replicas, cache, prompt transcripts, outputs, evaluation samples và model training artifacts. Số copies không thể suy từ số documents ban đầu.

### 20.2. Chunk amplification

Một PDF chia thành 300 chunks có thể tạo 300 vector entries, nhiều metadata entries và index replicas. Đếm `chunks` là logical entries, không phải 300 independent whole-document copies; nhưng mỗi chunk có thể chứa PII, nên subject-level deletion cần source-to-chunk lineage.

### 20.3. Model versioning

Mỗi lần re-embedding theo model version, old vectors có thể vẫn tồn tại để rollback. Monitor index version, number of active/inactive cohorts, sourceRef mapping, size, creation/expiry/policy; không xóa old index trước khi xác minh cần cho production rollout/recovery.

### 20.4. Prompt/log histories

Prompt hoặc tool output chứa support notes/grade info có thể được gửi tới provider và logging systems theo product terms. Không khẳng định mọi provider train/retains giống nhau; verify exact service configuration/contract, purpose/retention/secondary use.

### 20.5. Training artifacts

Model weights không thể xem như record rows; nếu một subject data từng tham gia training, unlearning/retraining capabilities và bằng chứng có giới hạn. Monitor training dataset copies, snapshots, evaluation logs và contracts; không hứa xóa embeddings là model đã “quên hết”.

### 20.6. Feature store

Online features/offline training tables chứa risk scores, completion probabilities và stable IDs có thể linkable. Field lineage và retention theo purpose phải theo cả derived attributes, không chỉ raw PII.

### 20.7. Reindex/refresh jobs

Một full reindex có thể tạo bản index mới và giữ old index song song, tốt cho zero-downtime migration nhưng có temporary duplication. Có owner/time-bound dual-run, capacity/TTL và read/write access; monitor cleanup after cutover.

### 20.8. Monitor source deletion propagation

Delete learner support note phải tìm chunks, vector entries, cache, generated summaries và vendor input/output stores trong phạm vi được kiểm soát. Dùng synthetic test canaries, vendor assurances và documented unknowns; một `DELETE FROM vector_table` chưa chứng minh model/provider logs/backups đã xử lý.

## 21. Third-party copy growth và giới hạn quan sát

### 21.1. Recipient được phép không đồng nghĩa retention được kiểm

Một analytics SaaS nhận dữ liệu đúng hợp đồng có thể tạo logs, support archives, backups, product exports và subprocessors. Vendor catalog phải có purpose/role/contract version, data categories, allowed fields, data location, retention và evidence; dashboard nội bộ không trực tiếp thấy mọi physical byte.

### 21.2. Các nguồn amplification ngoài tổ chức

| Recipient | Copy types có thể gặp | Cần kiểm |
| --- | --- | --- |
| Email delivery provider | Contact list, delivery logs, retries, suppression records | Purpose-specific retention và list cleanup |
| Assessment vendor | Answer scripts, score reports, export archives | Academic obligation/appeal windows |
| Analytics SaaS | Raw events, views, dashboards, exports | Raw vs aggregate retention |
| AI service | Prompts, outputs, traces, vector/index derived data | Training/secondary use terms, deletion capability |
| Object storage vendor | Versions, replicas, backups | Lifecycle/version/region/restore |
| Support contractor | Ticket attachments, local extracts | Access/TTL/offboarding |
| Subprocessor | Logs, backups, monitoring, hosted databases | Downstream contract/assurance |

Không khẳng định mỗi vendor có tất cả loại copies; kiểm sản phẩm/config/hợp đồng cụ thể.

### 21.3. Data transfer ledger

Tạo safe event cho mỗi approved egress: `transferRef,recipientRef,fieldContractRef,purposeRef,classification,bytesEstimate,timestamp,policyVersionRef`. Không log raw body/email; content để ở source/vendor theo quyền. Transfer size chỉ phản ánh bytes qua boundary, **không chứng minh vendor stored bytes**.

### 21.4. Growth theo recipients

Một event 2 KiB gửi tới 12 đối tác tạo 12 phạm vi truy cập/retention khác nhau dù network egress 24 KiB. Audience count và data classifications hữu ích hơn mỗi aggregate GB. Ngược lại, multiple retries đến cùng vendor không nhất thiết tạo new independent stored copy.

### 21.5. Vendor attestation

Nếu vendor chỉ có annual audit/retention attestation, dashboard có thể ghi `ASSURED_BY_VENDOR_DOCUMENTATION` và date; không đặt `OBSERVED_BYTES=0`. Claim per-record purge cần phù hợp bằng chứng, không suy từ SLA hay HTTP ACK.

### 21.6. Contract version drift

Vendor thay retention settings, terms, subprocessor list hoặc SDK auto-capture fields có thể tăng footprint mà code của tổ chức không đổi. Monitoring cần re-review triggers theo version và release/contract change notifications.

### 21.7. Offboarding

Đóng vendor account/revoke API key không xóa historical logs/exports/backups. Inventory giữ offboarded vendor obligations, pending disposition và verified/unknown statuses; không loại vendor khỏi denominator ngay khi ngừng gửi.

### 21.8. Shadow sharing

Một nhân viên gửi raw gradebook qua email, external drive hoặc AI app có thể tạo copy không được API ledger ghi. Kết hợp DLP, procurement approvals, user training và incident response; không tuyên bố catalog complete chỉ từ observed technical integrations.

## 22. Retention monitoring và quản lý tuổi của bản sao

### 22.1. Phân biệt expiry và deletion

`expected_expiry_at` là mốc chính sách; `disposition_requested_at` là lúc phát lệnh; `source_deleted_at` có thể chỉ source; `target_verified_at` xác minh postcondition ở một target. Không thay một cột Boolean `deleted` cho mọi trạng thái.

### 22.2. Retention policy model

```yaml
data_copy_retention_rule:
  rule_ref: COURSE-REPORT-COPY-v3
  source_ref: learning.course_completion
  copy_type: TEMPORARY_REPORT_EXPORT
  purpose_ref: APPROVED_ACADEMIC_REPORTING
  trigger: REPORT_DELIVERY_CONFIRMED
  duration_ref: OWNER_APPROVED_EXPIRY_RULE
  allowed_recipients_ref: REPORTING_AUDIENCE-v2
  exception_policy_ref: SCOPED_HOLD_RULE-v2
  disposition_ref: RESTRICTED_EXPORT_PURGE
  verification_ref: OBJECT_VERSION_AND_CACHE_CHECK
  policy_owner_ref: reporting-data-steward
```

Đây là minh họa. `OWNER_APPROVED_EXPIRY_RULE` không tự là thời hạn pháp luật; policy phải chứa actual duration/trigger logic đã được phê duyệt và test. Nếu trigger chưa xuất hiện, không đoán expiry từ một `updated_at` bất kỳ.

### 22.3. Tuổi hiện tại vs overdue

`age = observationTime - createdAt`, còn `overdue = observationTime > dueAt` khi policy/hold evaluation cho thấy disposition phải chạy. Một legal/preservation hold có thể cho giữ dữ liệu trong restricted state nhưng không cho tiếp tục secondary use. Đừng coi mọi held copy là “pass” mà không kiểm scope/review cadence.

### 22.4. Age distributions

Median age có thể thấp dù một số restricted copies tồn tại 5 năm; monitor oldest N theo safe refs, P95/P99 (nếu mẫu đủ và aggregation có nghĩa), overdue count/bytes và high-risk exceptions. Một object nhỏ rất cũ có thể nhạy hơn hàng nghìn recent cache entries.

### 22.5. Retention policy changes

Policy v2 đổi retention so với v1: cần effective date và cách áp cho historical copies theo luật/hợp đồng. Không tự refresh `createdAt` hoặc reset TTL mỗi lần migrate metadata.

### 22.6. Grace windows

Retention job có thể có operational window hoặc eventual consistency. `OVERDUE` threshold và grace phải được data owner/contract quy định; không thêm “30 ngày dự phòng” vì người vận hành muốn ít alert.

### 22.7. Retention vs recovery

Backup copies phục vụ DR có timeline khác report exports. Khi hết hạn, xóa theo dependency chain hợp lệ; không purge snapshots cần để khôi phục incremental backups. Cần test restore để không hy sinh availability.

### 22.8. SLO theo từng class

Định nghĩa objective như `100% restricted temporary exports có owner, purpose và TTL ngay khi tạo` trong scope đã chọn, hoặc `no unapproved recipients`. Thresholds dùng ở đây chỉ là minh họa; mỗi tổ chức phải set theo risk/contract. Báo chính xác denominator/cases chưa quan sát.

## 23. Deletion/restore reconciliation: copy đã xóa có sống lại không?

### 23.1. Retention monitoring không kết thúc ở delete request

Một pipeline xóa source, nhưng warehouse snapshot/CDC replay/cache restore có thể tái tạo dữ liệu. Cần authoritative disposition ledger chứa subject/source/copy scope, policy/hold version, expected state và verification evidence.

### 23.2. Lifecycle nhiều target

```mermaid
flowchart TD
    CASE["Approved retention/deletion case"]
    POLICY["Authority + purpose + hold evaluation"]
    PLAN["Build per-copy target plan"]
    DIS["Issue scoped disposition"]
    ACK["Target acknowledged"]
    VERIFY["Check target postconditions"]
    RECON["Reconcile historical/restore copies"]
    EVI["Record evidence & unknowns"]
    CASE --> POLICY --> PLAN --> DIS --> ACK --> VERIFY --> RECON --> EVI
```

Một ACK có thể chỉ nói API nhận instruction; nếu target không hỗ trợ readback/physical proof, giữ evidence category phù hợp, không claim zero recoverable bytes.

### 23.3. Status taxonomy

`NOT_DUE`, `DUE`, `HOLD_ACTIVE`, `DISPOSITION_PENDING`, `TARGET_ACKNOWLEDGED`, `VERIFIED_NON_RETRIEVABLE_IN_SCOPE`, `BACKUP_EXPIRY_ASSURED`, `PARTIAL`, `UNKNOWN` và `FAILED`. Copy ledger phải cập nhật stages, không tự xóa history khi target biến mất.

### 23.4. Restore anti-resurrection

Sau restore old backup, trước khi phục vụ requests/analytics, reconcile deletion/tombstone epochs và current access/retention policy. Mọi recovered data có thể cần quarantine cho tới khi kiểm; không dùng backup cũ để rehydrate deleted subject vô điều kiện.

### 23.5. Kafka replay

Old event có `learnerRef` và data payload có thể tới consumer mới. Rebuild read model phải xét source deletion ledger và event schema/retention; không đủ nếu chỉ apply last event by timestamp mà thiếu subject deletion epoch.

### 23.6. Immutable backups

Không phải mọi hệ thống cho phép xóa từng record khỏi snapshot bất biến. Monitor expiry theo policy, hạn access/active use, restore guard, vendor assurance và exceptions. Không tuyên bố “deleted physically” từ logical unlink.

### 23.7. Offline recipients

Downloaded CSV, external partner copies và emails không luôn revoke được. Monitoring có thể biết transfer/recipient/contract evidence nhưng không biết tất cả offline copies; báo `UNKNOWN_OUTSIDE_COPY`, owner và required follow-up. Không điền 0.

### 23.8. Deletion verification metrics

Các metrics nên tách `requests_total`, `target_ack_total`, `verified_in_scope_total`, `unknown_copy_count`, `overdue_target_count` và `restore_resurrection_findings_total`. Nếu tổng requested = verified giả do code “HTTP 202 => success”, metric phản ánh bug chứ không chứng minh deletion.

## 24. Incident triage khi data copy growth bất thường

### 24.1. Các bước xử lý

```mermaid
flowchart TD
    ALERT["Growth or unapproved copy alert"]
    VALID["Validate telemetry, scope, coverage and units"]
    RISK{"Sensitive exposure or active leak?"}
    CONTAIN["Contain access, new copies and transfers"]
    ATTR["Attribute source pipeline and change"]
    INVENT["Inventory versions, recipients, retention/holds"]
    FIX["Apply approved mitigation/cleanup"]
    CHECK["Verify postconditions and business continuity"]
    REPORT["Record evidence, limitations and prevention"]
    ALERT --> VALID --> RISK
    RISK -->|"Yes"| CONTAIN --> ATTR
    RISK -->|"No/unknown"| ATTR
    ATTR --> INVENT --> FIX --> CHECK --> REPORT
```

Nếu public exposure/token leak có dấu hiệu rõ, containment nhanh có thể cần tiến hành song song với telemetry validation, theo incident process.

### 24.2. Verify signal

Kiểm missing scans, label changes, metric reset, unit mismatch, new region, duplicate instruments và expected seasonality. Không bỏ qua alert chỉ vì dashboard visual “giống trục đổi”, nhưng không gửi delete khi bytes tăng do hợp lệ backup rotation.

### 24.3. Attribute to change

So thời điểm spike với deployment releases, Kafka retention/replication configs, new index/materialized view, debug logger settings, ETL batch, object versioning/replication, CI artifacts và vendor SDK changes. Correlation không đủ kết luận root cause; cần actual artifacts/manifest.

### 24.4. Scope sensitive data

Kiểm classification và field sets: raw PII, credential, QIs, derived info, attachment refs. Không copy full files sang incident ticket; dùng protected assetRef/evidenceRefs và scoped content checks khi cần.

### 24.5. Containment options

- Stop new unapproved exports/transfers.
- Disable broad DEBUG/body logging.
- Restrict public bucket/old signed URLs.
- Quarantine unknown copies.
- Pause/restrict risky CDC integration.
- Review vendor subscriptions and access.

Không drop replication slots, terminate backups hoặc truncate Kafka topic production khi chưa hiểu data recovery/consumer integrity implications.

### 24.6. Remediation sequence

Identify policy/hold → stop amplification → isolate/owner → plan disposal/retention → execute idempotently → verify object versions/caches/consumer stores → document unknown vendor backups. Một cleanup tool chạy xong không tự đồng nghĩa all copies gone.

### 24.7. Incident evidence

Ghi onset, affected service/version/data class, assetRefs, growth units, observed vs inferred copies, immediate controls, dispositions, remaining exposure, scan coverage và next owner. Không lưu raw matched PII hoặc credentials trong alert/incident description rộng.

### 24.8. Postmortem controls

Thêm CI schema/copy manifest gates, TTL guardrails, lifecycle tests, protected sampling, capture budgets, alerts theo classification, cleanup ownership và restore reconciliation. Mục tiêu là tránh tái tạo vấn đề, không chỉ dọn một lần.

## 25. Guardrails ngăn copy growth trước khi xuất hiện

### 25.1. Copy creation authorization

Một new export, materialization, vendor sync hoặc AI index nên có purpose, fields, classification, owner, expected retention, recipients và permission trước khi được tạo. Không dùng data catalog label như thay thế technical enforcement.

### 25.2. Policy-as-code minh họa

```yaml
data_copy_creation_policy:
  policy_ref: copy-creation-guardrails-v2
  unknown_classification: DENY_OR_REVIEW
  required_metadata:
    - sourceRef
    - purposeRef
    - ownerRef
    - classification
    - retentionPolicyRef
    - destinationRef
  copy_types:
    TEMPORARY_EXPORT:
      require_expiry: true
      external_transfer_default: DENY
    BACKUP:
      require_recovery_policy: true
      require_restore_test: true
    AI_DERIVED:
      require_source_lineage: true
      require_secondary_use_review: true
    LOG_TRACE:
      raw_payload_default: DENY
  drift_action: ALERT_AND_QUARANTINE_WHEN_RISKY
```

YAML là biểu diễn policy học tập, không phải cú pháp native OPA/S3/Kafka/Spring. Enforcement cần trusted source of classification, decision precedence, safe fail behavior, authorization và tests.

### 25.3. Automatic TTL

Temporary export creator cần gắn expiry và lifecycle policy; nếu job retry phải preserve purpose trigger, không đặt “thêm 30 ngày” trên mỗi upload. Với backup, TTL phụ thuộc recovery dependencies và legal holds, không dùng một TTL chung.

### 25.4. Field-level projection

Đừng để entire JPA entity đi vào Kafka/event/CSV chỉ vì serializer hỗ trợ. Explicit DTO/schema và SELECT columns cần dùng, tests với synthetic forbidden fields; giảm copies ngay trước transfer tốt hơn xóa downstream.

### 25.5. Object storage policies

Separate high-risk buckets, block public access, require encryption and retention tags, monitor versioning/unapproved replication; IAM least privilege per job. Không cho một pipeline có wildcard delete over all learning records chỉ để cleanup temp files.

### 25.6. CI/CD release gates

New table/index/materialized view/CDC topic/report exporter/AI vector index phải có change review: data class, copied fields, owner, retention, access, expected capacity and cleanup. Migration rollback cần xử lý old/new copies trong dual-run.

### 25.7. Kill switches và quotas

Một runaway export/log process nên có rate/bytes/age quotas và kill switch theo pipeline, kết hợp safeguards để không ảnh hưởng operations critical. Quota không thay purpose approval; một tiny restricted leak vẫn là finding.

### 25.8. Compensating controls

Nếu vendor không cung cấp per-subject deletion, có thể hạn dữ liệu gửi, dùng aggregate/pseudonymization đánh giá được, chọn alternative vendor hoặc block transfer. Không tạo “monitoring-only” policy rồi chấp nhận raw records không có lifecycle.

## 26. Case study A: DEBUG logging làm PII footprint tăng đột ngột

### 26.1. Bối cảnh

Ứng dụng Spring Boot xử lý nộp bài thi gặp lỗi HTTP 500. Để điều tra, nhóm backend bật logging mức DEBUG cho HTTP client và TRACE cho một số lớp ORM; thêm filter ghi request/response body để tái hiện. Trong 48 giờ, lượng log từ 2 GiB/ngày lên 90 GiB/ngày (giả định), trong khi traffic chỉ tăng nhẹ.

### 26.2. Điều thật sự đã được nhân bản

- `learner_ref`, email và điểm có trong HTTP request/response bodies.
- JWT/Authorization hoặc signed links có thể xuất hiện trong headers nếu logger ghi raw.
- SQL bind parameters có thể chứa user identifiers/notes tùy logger/version.
- APM exporter copy exception messages và large spans.
- Log shipper, primary index, cold archive và vendor telemetry nhận các bytes khác nhau.

Không khẳng định tất cả fields đã lộ trong production thực tế nếu chưa kiểm actual emitted data; bài giả định synthetic findings để học.

### 26.3. Signals

| Metric | Trước | Sau | Diễn giải |
| --- | ---: | ---: | --- |
| Source business requests/day | 100.000 | 106.000 | +6% |
| Logs ingested/day | 2 GiB | 90 GiB | 45 lần |
| Average bytes/log event | 450 B | 15 KiB | Có thể raw body |
| Confidential-field findings | 0 observed | 120 synthetic canaries | Có policy regression |
| Logger TRACE enabled | No | Yes | Correlated config change |

Các số liệu minh họa không phải nguồn thực. Để kết luận, check metric units, scan coverage, logger changes và actual synthetic/authorized samples.

### 26.4. Root cause

Một `logging.level` override tồn tại sau incident, cùng filter serialize entire DTOs. Chỉ “log retention 7 ngày” không đủ nếu dữ liệu nhạy xuất vào third-party APM và backup archive với policies khác.

### 26.5. Containment

1. Tắt raw body/bind/header logging và rollback verbosity theo authority.
2. Không in token/email vào error ticket khi xác minh.
3. Xác định sinks/replicas/vendor recipients của affected logs.
4. Restrict access, assess affected fields and credentials.
5. Nếu tokens có thể bị lộ trái quyền, assess revoke/rotate theo incident process.
6. Apply retention/hold rules từng log sink, không blanket purge forensic evidence.
7. Test với synthetic canaries và runtime config.

### 26.6. Cải thiện metrics

Đặt baseline log bytes/request, enabled verbose logger count, PII finding counts và copy age distribution, cùng alert khi logs tăng bất tương xứng traffic hoặc debug flag quá hạn.

### 26.7. Verification

```text
New requests: no raw bodies/SQL bind values in shared logs
Old log indexes: restricted, disposition plan active
Cold archive: retention/hold state documented
APM vendor: copy scope and capability reviewed
Credential status: risk-based decision recorded
Coverage: PARTIAL if any sink/backup unobserved
```

### 26.8. Bài học

**Log bytes spike có thể biểu thị data copy growth nhạy cảm hơn source DB growth.** Monitoring cần kết hợp volume, classification, metadata/schema drift và sinks; tắt logger không tự xóa lịch sử.

## 27. Case study B: Backups/exports tăng nhưng không rõ bản nào được phép giữ

### 27.1. Bối cảnh

Data engineering tạo daily full backup, PITR archive, export dữ liệu hoàn thành khóa học sang CSV mỗi đêm, và thêm hourly snapshots để hỗ trợ một migration tạm thời. Sau hai tháng, object storage usage tăng gấp nhiều lần; một số reports chứa `learner_ref` và grade records.

### 27.2. Inventory ban đầu

```text
daily backup generations          30
PITR archive windows              14
hourly migration snapshots       240
report exports                    90
unknown old temp exports          17
backup schedule owner              1
migration snapshot owner           ?
object version historical copies  UNKNOWN
```

Các con số synthetic. Không cộng 30+14+240+90+17 thành total physical copies của cùng dataset: backup generations, archive windows, files và unknown versions có đơn vị khác.

### 27.3. Signal và nguyên nhân

Expected backup growth có thể bình thường, nhưng migration snapshots vẫn chạy sau cutover và temporary report exports không TTL. Một DR operator cần bản sao recovery, còn export user có thể chỉ cần một báo cáo theo kỳ. Hai dòng có purposes và retention khác.

### 27.4. Phân tích policy

| Copy class | Purpose | Decision |
| --- | --- | --- |
| Approved daily backup | Disaster recovery | Maintain within DR policy |
| PITR archive | Recovery continuity | Evaluate chain dependencies |
| Migration snapshots | Time-bound migration | Stop after cutover, review expiry |
| Report CSV exports | Approved reporting | Short scoped lifecycle |
| Orphan temp files | Unknown | Restrict/review; not automatic purge |
| Old object versions | Historical copies | Inventory/retention/hold |

### 27.5. Remediation

1. Freeze new unexpected migration snapshots.
2. Map each backup/export to owner, purpose, policy and version.
3. Verify DR recoverability and applicable holds.
4. Set lifecycle rules for temporary exports; avoid affecting required DR chain.
5. Quarantine orphan exports pending review.
6. Track physical storage vs logical datasets separately.
7. Verify cleanup on object versions/replicas and post-restore behavior.

### 27.6. SQL/metadata check

Use PostgreSQL relation sizes and job metadata to understand source changes, while object storage metadata reports copies and versions. Không `SELECT *` source learner table để đo size. Nếu scanning flags missing, dashboard phải mark unknown.

### 27.7. Positive/negative tests

Approved DR restore vẫn hoạt động sau cleanup; temporary exports expired are actually removed per scope; migration pipeline không tạo snapshots mới; re-run job idempotent; old signed URL không trở thành route public; hold không bị bypass.

### 27.8. Bài học

**Không phải bản sao lớn là bản sao thừa; bản sao không có purpose, owner và thời hạn mới là tín hiệu quản trị quan trọng.** Cleanup phải bảo vệ DR, audit và legal obligations.

## 28. Case study C: AI reindex và Kafka replay làm dữ liệu người học sống lại

### 28.1. Bối cảnh

Một dịch vụ hỗ trợ học tập dùng RAG để tìm hướng dẫn. Hằng tuần pipeline reindex support tickets thành chunks/embeddings; mỗi model upgrade giữ song song old/new vector indexes. Đồng thời, một Kafka consumer rebuild search index từ retained events sau deployment lỗi. Một số support tickets đã hết hạn ở nguồn nhưng xuất hiện trở lại trong search result nội bộ.

### 28.2. Dòng nhân bản

```mermaid
flowchart TD
    SRC[("Support tickets")]
    CH["Chunking / embeddings"]
    I1[("Vector index v1")]
    I2[("Vector index v2")]
    CACHE[("Retrieval cache")]
    KAFKA[("Historical event topic")]
    CONS["Search rebuild consumer"]
    SEARCH[("Search read model")]
    DEL["Authoritative deletion ledger"]
    SRC --> CH --> I1
    CH --> I2
    I1 --> CACHE
    I2 --> CACHE
    KAFKA --> CONS --> SEARCH
    DEL -. "Must reconcile" .-> CH
    DEL -. "Must reconcile" .-> CONS
```

### 28.3. Signals

- Vector entry count tăng gấp đôi sau index v2 nhưng old index chưa retired.
- Temporary index age vượt migration cutover.
- Source document count giảm mà chunk count vẫn tăng.
- Search records appear for synthetic deleted sourceRef.
- Broker consumer replays old events mà không kiểm deletion epoch.
- Optional AI prompt logs nhận thêm free-text snippets.

### 28.4. Phân tích nhạy cảm

Support notes có thể chứa thông tin cá nhân, học tập và giao tiếp với người hỗ trợ. Embeddings không tự anonymous; index/chunk metadata có thể chứa `learner_ref`, tenant và exact text. Monitoring chỉ đếm versions/copies và synthetic canary findings, không dump toàn notes ra dashboard.

### 28.5. Khắc phục

1. Stop inappropriate reindex/replay amplification theo authority.
2. Map source documents → chunks → vector index versions → retrieval cache.
3. Verify current deletion/hold ledger and policy; prevent reinsertion from old events.
4. Retire old index sau khi new index correctness/rollback window được duyệt.
5. Delete expired chunks/index entries/caches theo scoped workflow.
6. Review AI provider prompt/log/training/backup capabilities.
7. Rebuild with deletion reconciliation; verify synthetic deleted source not retrievable.

### 28.6. Limits

Một delete ở vector DB không tự xóa LLM provider logs hoặc model weights. Nếu training từng dùng dữ liệu, unlearning/retraining có hạn; không claim model “quên” hoàn toàn. Vendor assurance phải có scope/version.

### 28.7. Acceptance tests

```text
When:
  index v2 deployed and v1 scheduled for expiry
Then:
  expected temporary amplification is visible and time-bound
  old index eventually retired after approved window
  no deleted synthetic ticket is returned by search
  replay from Kafka does not resurrect source deletion
  raw support notes do not enter metrics labels or monitoring logs
  provider-backup/model limitations are documented
```

### 28.8. Bài học

**Derived copy growth vừa là bài toán storage, vừa là rủi ro stale/deleted data.** Không thể giám sát chỉ bằng “số GB vector index”; cần source lineage, retention, reindex epochs và kiểm chứng truy xuất sau deletion.

## 29. Ma trận kiểm thử chấp nhận Data copy growth monitoring

### 29.1. Inventory/lineage/classification

| Test | Tình huống | Kỳ vọng |
| --- | --- | --- |
| Source known | Approved copy created | Source/purpose/owner recorded |
| Unknown source | Object discovered without lineage | ORPHAN_CANDIDATE, not silently allowed |
| Classification unknown | New artifact has no label | UNKNOWN/REVIEW_REQUIRED |
| Reclassified PII | Source label escalates | Downstream copies re-reviewed |
| Missing owner | Report export exists | Owner gap alert |
| Missing retention | Temporary file has no TTL | Policy finding |
| Unapproved recipient | New vendor sink | Egress review/containment |
| Multi-tenant source | Shared index | Tenant scope/access tested |
| Old schema version | Legacy events remain | Historical lineage retained |
| Renamed field | Email → contactKey | Semantic classification preserved |
| Hashed ID | Stable learner digest | Linkability considered |
| Free text | Support note in JSON | Restricted risk assessed |

### 29.2. Measurement correctness

| Test | Tình huống | Kỳ vọng |
| --- | --- | --- |
| Logical vs physical | Same source with replicas | Report separate dimensions |
| Compressed storage | Physical bytes lower than source | No false deletion claim |
| Missing scan | Collector permission denied | UNKNOWN, not zero |
| Scanner restart | Counter resets | Rate handled correctly |
| Duplicate scanner events | Same object seen twice | No duplicate asset |
| Object versioning | One key, 5 versions | Key/version counts distinct |
| Kafka replication | RF 3 | Do not report 3 unique recipients |
| DB materialized view | Query lists metadata | Recognize relation vs copies |
| Zero source bytes | Growth ratio denominator zero | NOT_COMPUTABLE |
| New asset | Not present before | Growth includes new copy |
| Deleted asset | Missing on next scan | Verify absence vs scan failure |
| Unit mismatch | MiB vs MB, logical vs billed | Detect/reject invalid comparison |
| Sampling | Only subset measured | Coverage explicitly PARTIAL |
| Scan staleness | Last success > freshness policy | Stale/alert |
| Provider lag | Inventory delayed | Don't falsely mark purge |

### 29.3. PostgreSQL/object storage

| Test | Tình huống | Kỳ vọng |
| --- | --- | --- |
| PostgreSQL relation size | Index growth | Separate relation/index observations |
| Partitioned parent | Child partitions present | Avoid misleading size sums |
| WAL retention spike | CDC consumer stalled | Investigate slot, no blind drop |
| Materialized view | Old grade retained | Deletion propagation review |
| PITR/backup | New generation | Expected schedule vs overdue |
| Immutable snapshot | Expired data present | Restricted lifecycle/restore guard |
| Object versions | Current key deleted | Historical versions tracked |
| Cross-region copy | New replication enabled | Recipient/location review |
| Multipart orphan | Upload failed | Orphan detect and cleanup |
| Signed URL | Link still active | Access control/TTL review |
| Public bucket | Restricted learner export | High-severity containment |
| Retention hold | Backup due but legal hold active | No unauthorized purge |

### 29.4. Kafka, logs, cache, CI/AI

| Test | Tình huống | Kỳ vọng |
| --- | --- | --- |
| Kafka topic bytes | Business event rate spike | Normalize with traffic |
| DLQ retries | Same event many times | Duplicate/size attribution |
| Message header | Raw email in header | Sensitive finding |
| Schema evolution | New optional PII field | Privacy review required |
| Kafka mirror | New region | Copy inventory updated |
| Replay deleted record | Consumer rebuild | Tombstone/reconciliation blocks |
| TRACE enabled | HTTP body into logs | Alert and safe rollback |
| APM baggage | Learner email label | Test fail |
| Redis TTL missing | Session/contact key | TTL finding |
| Redis key format | Timestamp in key | Cardinality/copy growth |
| Search index | Stale deleted document | Deletion consistency issue |
| CI snapshot | Raw prod-derived JSON | Block/quarantine |
| CI failure | Artifacts per retry | Retention/volume controls |
| AI reindex | Old+new vectors coexist | Approved dual-run bound |
| AI embeddings | Support note derived copy | Classification/lineage |
| Provider logs | AI prompt retention unknown | UNKNOWN assurance |

### 29.5. Retention/disposition

| Test | Tình huống | Kỳ vọng |
| --- | --- | --- |
| Expiry due | Owner/hold valid | Scheduled disposition |
| Hold active | Legal preservation | Restricted retention, not ordinary use |
| Hold released | No other obligation | Policy re-evaluated |
| Delete request sent | Target not responded | PENDING not VERIFIED |
| Vendor 202 | Async accepted | Follow-up required |
| Wrong-identity 404 | Verifier lacks access | UNKNOWN not PASS |
| Backup restore | Deleted subject reappears | Anti-resurrection control |
| Offline CSV | Partner downloaded | Document copy limitations |
| Delete source only | Kafka/index copies remain | Case PARTIAL |
| Retention job outage | Many overdue copies | Escalation, no timeout success |
| Temp export expires | Object and versions handled | Verified per scope |
| Audit retention | Metadata retained | No raw source content |

### 29.6. Monitoring security và positive tests

| Test | Tình huống | Kỳ vọng |
| --- | --- | --- |
| Metric label | Synthetic email present | Reject/no PII |
| Alert | Raw matched PII in finding | Safe ref only |
| Inventory API | Ordinary viewer requests restricted asset | Access denied |
| Scanner credentials | Metadata-only permission | No bulk raw download |
| Deletion executor | Different workload role | Separate authority |
| PromQL growth | Gauge used with delta | Expected interpretation |
| Counter rate | Restart/reset | Does not inflate totals |
| Valid daily backup | Authorized DR snapshots | No destructive false alert |
| Approved report growth | More learners | Normalized expected behavior |
| Incident evidence | Minimal scoped metadata | No PII amplification |
| Vendor assurance | Only contract documentation | Correct evidence type |

### 29.7. Synthetic test dataset

```yaml
copy_growth_acceptance_fixture:
  environment: synthetic-integration
  tenant_refs: [SYNTH-TENANT-A, SYNTH-TENANT-B]
  subjects: [SYNTH-LEARNER-A1, SYNTH-LEARNER-B1]
  data_categories: [PUBLIC_COURSE, PII_CONTACT, ACADEMIC_RECORD]
  seeded_copies:
    - source-table
    - analytics-materialization
    - kafka-topic
    - dlq-retry
    - redis-cache
    - object-versioned-export
    - ci-artifact
    - ai-vector-index
  injected_faults:
    - missing-ttl
    - duplicate-event
    - collector-permission-denied
    - debug-logger-enabled
    - unexpected-third-party-recipient
    - deleted-subject-replayed
  expected_unknowns:
    - unobservable-vendor-backup
```

Không dùng production PII trong fixtures để thử leak detection. Chỉ chạy mô phỏng với quyền phù hợp, kiểm test logs không in raw canaries.

### 29.8. Verdict theo bằng chứng

```text
PASS           Observed expected postcondition in tested scope
FAIL           Violating growth/retention/access behavior confirmed
UNKNOWN        Scan/coverage/vendor semantics cannot be established
REVIEW_REQUIRED  Owner/purpose/hold/policy decision pending
NOT_APPLICABLE  Excluded with justified scope
```

Không biến `UNKNOWN` thành `PASS` vì cần số liệu đẹp; không tự kết luận breach từ một spike chưa được xác minh.

## 30. Operational runbook: từ alert đến quyết định có thể kiểm chứng

### 30.1. Nhận alert

Input gồm safe `alertRef,detectorRef,copyType,dataClass,timeWindow,sourceRef,observedDelta,unit,scanCoverage`. Không đính kèm raw matched PII/object credentials. Ưu tiên on-call và data owner theo risk.

### 30.2. Kiểm chất lượng telemetry

Xem scanner success, event counters resets, sampling, missing datasets, object versioning, compression/unit changes và labels. Nếu data unavailable, incident có thể là visibility regression, không phải real growth; nonetheless high-risk blind spots require action.

### 30.3. Xác minh policy

Liên kết assetRefs với declared purpose, retention policy, approved release/migration/backup plan, recipient and classification. Nếu copy mới không có owner/expiry, create governance finding; nếu có public restricted exposure, contain regardless size.

### 30.4. Điều tra nguyên nhân

Look at deployment diff, logger flags, topic settings, export batch scheduler, CI artifacts, query/matview refresh changes, cache key formats, AI reindex versions and vendor sync. Không load toàn raw dataset vào analyst laptop để đếm.

### 30.5. Lập change plan

Mỗi proposed cleanup cần affected assets/scope, authority, hold/retention, DR/availability dependencies, rollback strategy, expected postcondition, evidence method và stop-new-copies action.

### 30.6. Thực thi có kiểm

Không một nút “delete all duplicates” cho mọi hệ thống. Dùng orchestrated scoped deletions, retry/idempotency, locks where needed, rate limits and destination credentials. Nếu data integrity/backup chain unknown, mark REVIEW_REQUIRED.

### 30.7. Kiểm hậu điều kiện

Verify no new runaway copies, target object/version state, cache/search invalidation, retained exceptions and restore/replay behavior. Phân biệt logical non-retrievability với physical backup purge.

### 30.8. Báo cáo case

```yaml
data_copy_growth_case:
  case_ref: GROWTH-SYNTH-017
  source_ref: ASSESSMENT-SERVICE
  data_classification: CONFIDENTIAL
  finding_type: UNAPPROVED_LOG_BODY_COPY
  observed_window_ref: SYNTH-INCIDENT-WINDOW
  telemetry_coverage: PARTIAL
  contain_action: DISABLE_RAW_BODY_CAPTURE
  primary_log_state: RETENTION_REVIEWED
  external_apm_copy_state: ASSURANCE_PENDING
  overall_state: OPEN_WITH_RESIDUAL_COPY_UNCERTAINTY
```

Ví dụ phản ánh limited evidence; không claim no external access nếu logs sampled hoặc provider copy chưa xác minh.

## 31. Incident response khi copy growth đồng nghĩa data exposure

### 31.1. Phát hiện nào cần xử lý như security incident?

Public object chứa academic records, credentials trong logs, unapproved vendor transfer, copy of production DB vào shared test environment, wrong-tenant cache, unexpected session replay hoặc archived data quá hạn với broad access có thể cần incident triage, không chỉ capacity alert.

### 31.2. Containment first khi rò đang diễn ra

Ngăn new transfers, revoke unsafe bucket/link access, tắt raw debug captures, quarantine affected objects, scope keys/credentials và support vendor contacts. Preservation of evidence và deletion phải phối hợp; không xóa bừa logs cần forensic/legal hold.

### 31.3. Scope theo lineage

Một raw object có thể được replicated vào indexes, mirrors, backups, download caches, CI, vendor APM và support tickets. Tạo map known/unknown copies; không tuyên bố exposure chỉ theo source bucket.

### 31.4. Phân biệt evidence

| Evidence | Kết luận được | Không kết luận được |
| --- | --- | --- |
| Public bucket policy | Có route exposure | Có hay không downloads thực |
| Storage access logs | Access theo log coverage | Không có logs = không có access |
| Scanner finds email | Data value xuất hiện trong tested artifact | Toàn dataset chứa bao nhiêu PII |
| API DELETE accepted | Lệnh được nhận | Target purge xong |
| Vendor attestation | Vendor cam kết theo scope | Physical bytes mà khách hàng chưa thấy |
| Restore test | Deletes reconciled trong test path | Mọi backups/venders đều safe |

### 31.5. Secret/capability compromise

Nếu dump/log có tokens/signed URLs, evaluate revoke/rotate theo incident authority và likely exposure. Không paste secrets vào case records; thông báo khi phù hợp phải dựa actual evidence và policy.

### 31.6. Pháp lý và hợp đồng

Data subject notifications, preservation, regional requirements, vendor commitments và deadline tùy luật/contract/role; không tự đặt SLA phổ quát. Security/privacy/legal owner xử lý applicability với documentation.

### 31.7. Residual uncertainty

Backups không quan sát được, offline recipients, vendor logs và model artifacts có thể còn. Báo `UNKNOWN_OUTSIDE_COPY` hoặc `ASSURANCE_ONLY`, owner/due date; không ngụy tạo số lượng bằng 0.

### 31.8. Prevent recurrence

Kiểm policy-as-code, classification source, CI schema/release review, ingestion gates, metrics/coverage, ephemeral copy TTL, deletion/restore integration tests và vendor contract changes. Đưa findings trở lại catalog và alert thresholds.

## 32. Các anti-pattern và suy luận sai thường gặp

| Nhầm lẫn | Vì sao sai | Cách kiểm soát |
| --- | --- | --- |
| “Bytes tăng nghĩa copies tăng.” | Có thể source traffic/record size tăng | Đo logical assets, physical bytes riêng |
| “Copies tăng luôn là lỗi.” | DR/replication/migration hợp lệ | Review purpose, TTL, access |
| “Storage GB giảm nghĩa PII đã được xóa.” | Compression/compaction/tiering | Verify target deletion |
| “Logical bytes = cloud billing bytes.” | Replicas, indexes, compression, dedup | Ghi scope/units |
| “One Kafka replica = one independent recipient.” | Replica phục vụ durability, audience khác | Tách copy instance/recipient |
| “Một object key = một physical copy.” | Versioning/mirrors/backups | Track versions |
| “COUNT(*) rows là số dataset copies.” | Đơn vị khác nhau | Taxonomy rõ |
| “Một derived vector không còn nhạy.” | Linkability/inference risk | Classify derived outputs |
| “Hash user ID là anonymous.” | Dictionary/linkage | Purpose-scoped pseudonym controls |
| “Metrics không thể lộ PII.” | Labels/trace baggage/alerts | Strict allowlist |
| “Đưa mỗi copyRef vào Prometheus label.” | High-cardinality, topology exposure | Use protected inventory |
| “Scanner không trả record nghĩa data gone.” | Credential/permission/pagination lỗi | Scan health + verification |
| “0 findings = toàn hệ thống sạch.” | Unscanned sinks, false negatives | Coverage denominator |
| “No access logs = no download.” | Sampling/retention/logging gaps | Report uncertainty |
| “Missing gauge = zero copies.” | Metric series absent | UNKNOWN/STALE |
| “Counter là số copies hiện tại.” | Cumulative events có resets | Gauge/inventory separately |
| “delta() âm nghĩa xóa thành công.” | Label reset/compaction/scan gap | Deletion ledger |
| “rate() áp cho mọi gauge.” | Rate for counters | Choose metric semantics |
| “Tăng >10% luôn bất thường.” | Seasonality, denominator nhỏ | Purpose-aware baseline |
| “Bytes nhỏ không đáng xử lý.” | Secret/PII 1 KB có thể critical | Risk weighted |
| “Mọi old backup đều nên xóa.” | DR/hold dependencies | Retention/restore review |
| “Cold storage không là copy.” | Chỉ đổi storage tier | Track full lifecycle |
| “/tmp là tự động xóa.” | Orphan/volumes/backups | Explicit TTL/cleanup |
| “Mọi CI data là synthetic.” | Prod-derived clones | Source evidence |
| “Snapshot test vô hại.” | Có thể commit real API payload | Synthetic fixtures |
| “JPA @JsonIgnore ngăn raw logs.” | Other serializer/exception paths | DTO + safe logging |
| “UI không hiện email nghĩa warehouse không lưu.” | Backend raw store khác view | Data flow inspection |
| “Kafka consumer bỏ field nên broker không có.” | Producer đã serialize full message | Publisher-side projection |
| “DLQ chỉ lưu reason code.” | Có thể chứa raw payload/key/header | Restricted quarantine |
| “Redis TTL có nghĩa mọi key có expire.” | Key-specific TTL semantics | TTL distribution checks |
| “Search index tự delete khi source delete.” | Async lag/replay | Verify propagation |
| “AI reindex xong tự xóa index cũ.” | Dual-run artifacts có thể còn | Owner/expiry gates |
| “Xóa vector nghĩa model weights đã quên.” | Training artifacts khác DB rows | Capability review |
| “Vendor retention đã cam kết nên observed bytes=0.” | Attestation khác measurement | Evidence type |
| “DPA bảo đảm không có shadow copies.” | Employee exports ngoài contract | DLP/procurement governance |
| “Delete API 202 là mọi bytes xong.” | Async accepted only | Verify stage |
| “404 chứng minh physical purge.” | Wrong role/tenant/read scope | Scoped observation |
| “Restore backup không ảnh hưởng deletion.” | Deleted data có thể hồi sinh | Reconciliation before serving |
| “Xóa source là hết lineage.” | Derived/legacy copies còn | Per-target inventory |
| “RLS đủ để che field ở export.” | Row authz khác field minimization | Explicit projection |
| “Archive log không chứa personal data.” | Exception/body/IDs có thể xuất | Log field checks |
| “Bật TRACE một lần không cần review.” | Continuous raw data collection | Time-bound approval |
| “Alert nên chứa matched email cho dễ debug.” | Alert là copy sink mới | Safe refs/evidence vault |
| “Inventory cần full data dump để chắc chắn.” | Tạo bản sao nhạy mới | Metadata-first controlled checks |
| “Source size tăng ít thì không có leak.” | Log/exports có thể tăng nhiều | Observe secondary stores |
| “Không có object owner thì cứ xóa.” | Hold/DR purpose unknown | Review before destructive action |
| “Current architecture đủ để tìm mọi copy.” | Historical vendors/schema vẫn lưu | Versioned lineage |
| “No backup backup copy = safe restore.” | Scope có thể chưa được kiểm | Restore tests |
| “Report growth = data breach.” | Need exposure/use evidence | Risk/incident triage |
| “Mọi thứ monitored là governed.” | Metrics không enforce TTL/ACL | Policy + actions + verification |

## 33. Câu hỏi thường gặp

**Q1. Data copy growth là gì?** Là tăng số bản sao, biểu diễn, dung lượng, nơi nhận, thời gian tồn tại hoặc phạm vi dữ liệu được nhân rộng; không chỉ tăng storage bytes.

**Q2. Source data growth có phải duplication?** Không nhất thiết. Nhiều learner mới tạo records hợp lệ; cần tách growth do business volume với extra copies.

**Q3. Logical copy khác physical copy?** Logical là representation/dataset; physical là nơi/instance lưu bytes. Một logical dataset có nhiều physical replicas/versions.

**Q4. Bản sao derived có thể nhạy?** Có. Embeddings, risk scores, masked/hashed IDs hoặc aggregate nhỏ vẫn có thể linkable hay tiết lộ thông tin.

**Q5. Có phải mọi backup đều là bản sao dư?** Không. Backup có purpose recovery/availability; cần đúng policy, generations, access, retention và restore tests.

**Q6. Nên theo dõi metric gì đầu tiên?** Managed copy count, logical/physical footprint, sensitive copies, unknown owner/TTL, overdue/hold, new recipients và scan coverage.

**Q7. Số bytes từ PostgreSQL có gồm cloud snapshots?** Không. Query relation sizes không nhìn thấy mọi read replica, WAL backup và object storage copies.

**Q8. Kafka replication factor 3 có là 3 logical data products?** Không. Có thể có nhiều physical replicas nhưng logical topic/data audience là khái niệm khác.

**Q9. Object versioning ảnh hưởng copy count?** Một key có nhiều versions. Cần report keys/versions/cold copies riêng.

**Q10. Cache TTL có bảo đảm không còn dữ liệu ở backups?** Không. Live eviction khác RDB/AOF/replica/backup lifecycle.

**Q11. Vì sao chỉ đếm GB không đủ?** Một file 10 KiB có token/public PII có rủi ro cao hơn một backup lớn restricted, còn mục đích hợp lệ.

**Q12. Copy amplification ratio tính như thế nào?** Theo tổng logical bytes trong cùng scope chia source logical bytes, chỉ khi có denominator đúng và không double count.

**Q13. Có phải amplification 3x nghĩa ba bản sao hoàn chỉnh?** Không; các derived stores có cấu trúc/size khác và có thể overlap.

**Q14. Counter và gauge khác gì?** Counter tích lũy events (có reset); gauge biểu diễn state hiện thời. Không dùng counter created như active copies.

**Q15. PromQL rate dùng cho gì?** Thường dùng cho counters, tính tốc độ sự kiện; delta thường áp gauges để lấy chênh lệch nhưng phải xét missing samples/coverage.

**Q16. Nếu nguồn metrics không báo gì thì count là 0?** Không; đánh dấu UNKNOWN/STALE hoặc scanner failure, không coi data đã xóa.

**Q17. Prometheus labels có thể chứa learnerRef?** Không nên mặc định vì high cardinality/linkability; exact refs đặt trong protected inventory.

**Q18. Cần quét nội dung toàn DB để biết copies?** Không. Metadata/catalog/aggregates ưu tiên; restricted content checks chỉ khi cần.

**Q19. Một object không có owner có nên xóa?** Chưa; review purpose/hold/DR và quyền trước destructive action.

**Q20. Unknown classification có mặc định PUBLIC?** Không. Dùng UNKNOWN/REVIEW_REQUIRED và conservative controls.

**Q21. Source field đổi tên có mất sensitivity không?** Không. Semantic lineage phải theo field semantics/transform chứ không chỉ literal name.

**Q22. Có thể đo third-party physical storage không?** Tùy vendor. Khi không có visibility, dùng documented assurance và ghi UNKNOWN, không bịa bytes.

**Q23. DPA có chứng minh vendor xóa từng record?** Không; DPA là governance, cần execution/verification evidence trong scope phù hợp.

**Q24. HTTP 202 của deletion API có đủ?** Không. Thường chỉ accepted, cần follow-up job/verification.

**Q25. 404 có chứng minh không còn bản sao?** Chỉ có thể chứng minh non-retrievability theo exact identity/scope/permission, không physical backup purge.

**Q26. Legal hold có nghĩa copy được dùng marketing?** Không. Hold có authority/scoped preservation riêng, không cho phép mọi secondary use.

**Q27. Retention có bắt đầu từ updated_at?** Chỉ khi policy định nghĩa rõ; thường trigger theo event/purpose/contract khác nhau.

**Q28. DLQ có thể tăng sensitive footprint?** Có, nếu giữ raw original messages, headers/keys và retries. Cần classification/TTL/ACL.

**Q29. SQL bind logs có luôn lộ PII?** Không luôn; tùy logger/driver/version/config. Khi bật TRACE phải kiểm actual output và không log raw values không cần.

**Q30. Vì sao logs tăng mà business traffic không tăng?** Full body logging, exception loops, verbose levels hoặc multi-sink duplication có thể làm bytes/event tăng.

**Q31. CI artifacts có thể chứa real PII?** Có, nếu dùng production-derived snapshots/test data hoặc assertions in raw values; cần synthetic fixtures/retention/access.

**Q32. Có nên dùng production DB clone để reproduce bug?** Không mặc định. Dùng synthetic first hoặc authorized minimal isolated copy với policy.

**Q33. Search index cần deletion riêng?** Thường cần xử lý async sync/index/cache và verify, không chỉ source DB deletion.

**Q34. Vector index có phải bản sao dữ liệu?** Có thể chứa chunks/embeddings/metadata của nguồn, có risk/retention riêng.

**Q35. Xóa embeddings có xóa prompt hoặc model weights?** Không tự động; từng store/provider và model training capability khác nhau.

**Q36. Một reindex tăng gấp đôi bytes luôn lỗi?** Có thể là approved dual-run để rollout; cần time-bound cleanup/owner và kiểm sensitive copies.

**Q37. Sampling đủ phát hiện mọi copy?** Không. Có thể bỏ hiếm hoặc unobserved stores; phải công bố coverage, kết hợp deterministic discovery khi cần.

**Q38. Phát hiện DLP có cần ghi giá trị PII gốc vào alert?** Không. Ghi field path/category/assetRef và protected evidence.

**Q39. Bytes storage giảm có nghĩa đã xóa đúng record?** Không; compression, compaction, reindex hoặc tiering làm thay đổi bytes.

**Q40. Deletion request accepted có được tính verified không?** Không. Cần hậu điều kiện đúng target và evidence type.

**Q41. Nếu restored backup chứa record đã xóa thì sao?** Quarantine/reconcile authoritative deletion ledger trước khi dữ liệu được phục vụ.

**Q42. Có nên tự động delete mọi orphan copy?** Không khi chưa xem hold/DR/legal/owner; có thể containment và review.

**Q43. Alert threshold universal có hợp lý không?** Không; risk/business seasonality/data class/expected pipelines khác nhau.

**Q44. Public leak nhỏ có cần alert dù dưới storage quota?** Có, rủi ro phụ thuộc exposure/classification chứ không chỉ bytes.

**Q45. Mất scanner có cần alert?** Có; mất visibility làm không thể tin kết quả zero findings.

**Q46. Cần theo dõi copy age hay overdue?** Cả hai. Age là thời gian sống; overdue phải xét trigger/policy/hold.

**Q47. Offboard vendor có xóa mọi copies không?** Revoke integration/credential khác disposition; cần old copies/subprocessors/backups/evidence.

**Q48. Monitoring itself có thể tạo bản sao mới?** Có nếu scanner tải raw files, labels có PII hoặc gửi matches tới alert; ưu tiên metadata-only/secure analysis.

**Q49. Nên báo cáo UNKNOWN thế nào?** Ghi nguồn/scope, nguyên nhân không quan sát, mức risk, owner, next action và không cộng vào verified.

**Q50. Bước triển khai đầu tiên?** Inventory known source/copies, classification/purpose/owner/TTL, phát metrics an toàn và xác minh scanner coverage trước đặt risk-based alerts.

## 34. Bài tập thực hành

Giả định một learning platform có PostgreSQL, Spring Boot, Kafka, Redis, cloud object storage, CI/CD, analytics warehouse, AI vector index và vài external vendors. Chỉ dùng **dữ liệu synthetic**, test/sandbox được phép; không tạo raw production dumps hoặc xóa dữ liệu thực để luyện tập.

### 34.1. Khái niệm và dữ liệu

1. Phân biệt logical dataset copy, physical replica, derived copy và historical version.
2. Lập bảng data assets của `learner_profile`, `assessment_result`, `support_ticket` và `course_completion`.
3. Vẽ dataflow từ Spring Boot đến Kafka, warehouse, cache, index và backups.
4. Gắn classification cho raw email, grade, support note, learner hash và embedding.
5. Xác định vì sao một index 1 GiB có thể rủi ro hơn backup 100 GiB.
6. Tạo copy inventory record cho report export có purpose/owner/expiry.
7. Đề xuất cách đếm physical vs logical copies không double count.
8. Giải thích khi nào ratio `total logical/source logical` không có ý nghĩa.
9. Định nghĩa các trạng thái OBSERVED, STALE, INFERRED, ATTESTED, UNKNOWN.
10. Tạo lineage khi `email` thành `contactRef` rồi thành `hashedKey`.
11. Chỉ ra đường tạo copy từ HTTP body logger, APM, DLQ và support ticket.
12. Phân biệt new source business records và unapproved replication.
13. Tạo business volume normalized growth metric cho exam season.
14. Phân tích risk của derived cohort count khi nhóm chỉ có một người.
15. Thiết kế retention rule cho temporary grade export.

### 34.2. SQL, PromQL và Micrometer

16. Viết PostgreSQL metadata query liệt kê relation/index sizes.
17. Giải thích hạn chế của `pg_total_relation_size` với replicas/backups.
18. Thiết kế SQL inventory tables asset/observation/scan_run.
19. Viết query tìm copies không owner/purpose/TTL.
20. Viết query tìm expired candidates, có hold re-evaluation ở service.
21. Viết SQL so observations cùng measurement scope.
22. Bổ sung detection cho new/deleted assets giữa hai scan runs.
23. Thiết kế uniqueness/idempotency cho scanned object versions.
24. Viết counter `data.copy.created` với low-cardinality labels.
25. Viết gauge observed copy count và stale scan health riêng.
26. Viết PromQL rate cho created events theo copy_type.
27. Viết PromQL delta cho observed logical bytes và giải thích series gaps.
28. Viết PromQL alert khi scanner high-risk thất bại.
29. Kiểm thử label chứa synthetic learner email bị từ chối.
30. Thiết kế dashboard tách logical/physical/sensitive exposure.

### 34.3. Storage, broker, cache, logs và test

31. Lập inventory object versions, noncurrent objects và cross-region replicas.
32. Thiết kế temporary export lifecycle và cleanup after upload failure.
33. Xác định vì sao một object key count không đủ cho versioned store.
34. Thiết kế backup schedule monitor không ảnh hưởng DR ability.
35. Giải thích vì sao không tự drop PostgreSQL replication slot khi WAL tăng.
36. Viết test Kafka retry/DLQ không nhân raw contact khi fail.
37. Lập schema diff test ngăn event mới thêm `guardianPhone` vô tình.
38. Thiết kế Kafka topic/mirror data copy inventory và retention scope.
39. Đo Redis key counts/TTLs khi cache key format thay đổi.
40. Thiết kế synthetic deletion propagation test cho search index.
41. Thử bật SQL TRACE trên synthetic test instance và kiểm log không lộ canary.
42. Lập runbook disable verbose HTTP body logging khi growth spike.
43. Tạo CI artifact manifest có owner, purpose, TTL, classification.
44. Thiết kế cleanup test cho failed CI job và Testcontainers volumes.
45. Phân biệt code coverage files với raw UI test screenshots chứa learner data.

### 34.4. AI, vendors và incident

46. Tạo source-to-chunk-to-vector lineage cho synthetic support tickets.
47. Giả lập dual-run index v1/v2 và xác định mốc retire old version.
48. Test Kafka replay không đưa synthetic deleted ticket trở lại.
49. Liệt kê prompt/output/feature/evaluation copies trong AI workflow.
50. Giải thích vì sao xóa embedding không chứng minh unlearning model weights.
51. Thiết kế vendor copy inventory với only attested backup status.
52. Phân biệt vendor egress bytes với vendor retained bytes.
53. Thiết kế finding cho unapproved new recipient dù payload chỉ 10 KiB.
54. Thiết kế incident containment cho public gradebook CSV.
55. Viết case evidence với OBSERVED/INFERRED/UNKNOWN fields.
56. Đánh giá việc cleanup khi một legal hold vừa được bật.
57. Thiết kế anti-resurrection checks sau backup restore.
58. Lập SLO gồm overdue restricted temporary copies và scan coverage.
59. Đặt risk-tier alerts cho PII public exposure vs normal DR growth.
60. Báo cáo một case có live object gone nhưng backup/vendor copies unknown.

### 34.5. Tình huống tư duy phản biện

**Tình huống A:** Tổng bytes warehouse giảm 25% sau compression nhưng hidden materialized views vẫn giữ learner records. Hãy nêu metric nào không đủ, evidence nào cần và vì sao deletion chưa verified.

**Tình huống B:** Một Kafka topic có RF 3, 10 retained event schema versions và 2 mirrors. Hãy định nghĩa ít nhất ba cách đếm “copies” khác nhau; xác định số recipient access scopes và tránh double count.

**Tình huống C:** Scanner object storage bị 403 sau rotation. Dashboard báo zero sensitive copies. Hãy thiết kế safe handling của stale gauge/scan error và cách báo uncertainty.

**Tình huống D:** Một report export 200 KiB chứa điểm của một học viên, được gửi qua public shared link. Dù storage growth nhỏ hơn threshold, hãy xác định phân loại sự cố và biện pháp containment.

**Tình huống E:** CI snapshot có email giả nhưng được generate từ production-derived score distribution cực hiếm. Hãy đánh giá linkability, nên dùng synthetic fixture nào, và retention/recipient scope.

### 34.6. Tiêu chí đánh giá

Một bài làm đạt khi:

- Phân biệt đúng các đơn vị đếm và ghi measurement scope/units.
- Có copy lineage, owner, purpose, classification, retention và evidence.
- Không đẩy raw PII vào metrics, labels, scanners hay alerts.
- Chấp nhận UNKNOWN khi không quan sát được, không giả zero.
- Phân biệt copy growth hợp lệ (DR/migration) với leakage/over-retention.
- Cảnh báo đúng mức risk, kiểm hậu điều kiện deletion/restore.
- Tái hiện bằng synthetic fixtures, không dùng real records tùy tiện.
- Báo chính xác kết quả theo target/coverage, không suy physical purge từ HTTP ACK.

## 35. Mini-lab: phát hiện pipeline tạo bản sao vượt mục đích

### 35.1. Mục tiêu

Mô phỏng 1.000 synthetic learning events, một primary database, Kafka topic, Redis cache, analytics report exporter, object storage có versioning, mock AI index và một monitoring catalog. Không cần truy cập production hay tài khoản vendor thật. Đo **logical copies, physical/versioned objects, sensitive destinations và retention**, sau đó cố ý gây lỗi.

### 35.2. Synthetic data

```json
{
  "tenantRef": "SYNTH-TENANT-A",
  "learnerRef": "SYNTH-LEARNER-017",
  "email": "learner17@example.test",
  "courseRef": "SYNTH-COURSE-BACKEND",
  "score": 87,
  "completionState": "FINAL",
  "supportNote": "Synthetic test note"
}
```

Không dùng production-like real identities. Nếu kiểm redaction, thêm fake canary `SYNTH-PII-CANARY-017` và assert không xuất vào metrics/alerts.

### 35.3. Tạo inventory mẫu

```yaml
mini_lab_assets:
  - copy_ref: SYNTH-PRIMARY
    type: SOURCE_DATABASE
    classification: CONFIDENTIAL
    purpose: LEARNING_RECORD
    owner: learning-domain
  - copy_ref: SYNTH-EVENT
    type: KAFKA_EVENT
    classification: CONFIDENTIAL
    purpose: STATUS_NOTIFICATION
    owner: integrations
  - copy_ref: SYNTH-REPORT
    type: TEMPORARY_EXPORT
    classification: CONFIDENTIAL
    purpose: COURSE_REPORTING
    owner: reporting
  - copy_ref: SYNTH-VECTOR
    type: AI_DERIVED
    classification: CONFIDENTIAL
    purpose: SUPPORT_RETRIEVAL
    owner: support-ai
```

### 35.4. Cấu hình expected behavior

```text
Kafka: approved minimal event, no raw email/grade in status message
Redis: scoped cache keys and TTL
Reports: only approved aggregate fields and expiry
Object storage: distinguish current and noncurrent versions
AI index: sourceRef/chunk/version linkage and retirement plan
Monitoring: safe metrics + protected copy inventory
```

### 35.5. Lộ trình thực hiện

1. Seed synthetic learners/events vào test data source.
2. Chạy approved event→cache→report/vector pipelines.
3. Ghi first-seen copy inventory và initial scan snapshots.
4. Xuất gauges/counters nhưng không use per-learner labels.
5. Chạy report exporter theo lịch giả lập và ghi bytes/copies.
6. Tạo một expected backup generation có retention hợp lệ.
7. Cố ý bật test-only raw body logging và đo log bytes spike.
8. Cố ý thay Redis key để tăng keys theo timestamp.
9. Tạo 3 failed CI artifact exports rồi bỏ TTL ở một file.
10. Tạo object version mới nhưng không delete old versions.
11. Mock AI index v2 và quên retire v1.
12. Mock Kafka DLQ retry duplicate event.
13. Quan sát dashboard copy count, bytes, risk, owner/TTL gaps.
14. Test scanner permission denied; ensure no false zero.
15. Test event redelivery không tạo duplicate inventory asset.
16. Thêm fake subject deletion epoch, rồi simulate Kafka replay.
17. Verify deleted subject không reappears trong cache/search/vector.
18. Thiết kế remediation theo owner, DR/hold/purpose policy.
19. Verify affected artifact versions/TTL and no new copies.
20. Report residual UNKNOWN vendor/backup scope thay false PASS.

### 35.6. Kết quả mong đợi

```yaml
mini_lab_result:
  case_ref: GROWTH-LAB-SYNTH-017
  first_scan_status: OBSERVED
  broken_scan_status: STALE_WITH_ERROR
  findings:
    - RAW_HTTP_BODY_LOGGING
    - CACHE_KEY_CARDINALITY_DRIFT
    - TEMP_EXPORT_MISSING_TTL
    - STALE_AI_INDEX_VERSION
    - OBJECT_NONCURRENT_VERSION_GROWTH
  verified_mitigations:
    - SAFE_LOGGING_RESTORED
    - CACHE_KEY_TTL_FIXED
    - COPY_MANIFEST_ENFORCED
  remaining_uncertainty:
    - MOCK_VENDOR_BACKUP_SCOPE_UNKNOWN
  overall_state: PARTIAL_VERIFICATION
```

Mọi output synthetic. Mini-lab không tự chứng minh hệ thống thực tế đủ compliance; kỹ năng cần đạt là biết phản ứng với missing evidence và kiểm đúng hậu điều kiện.

### 35.7. Kết nối kết quả với acceptance matrix

Điền PASS/FAIL/UNKNOWN cho scanner coverage, metrics label policy, retention, object versions, cache TTL, replay, AI index và unauthorized recipients. Lưu safe refs, không dump raw fixtures thành public test reports.

### 35.8. Bài học thực hành

**Monitoring có giá trị khi biến phát hiện thành owner/action/evidence**, không chỉ đồ thị bytes. Nếu chỉ quan sát spike rồi tắt alert, nguồn tạo bản sao vẫn còn; nếu dọn bừa, có thể phá DR/hold/business correctness.

## 36. Checklist triển khai Data copy growth monitoring

### A. Phạm vi và phân loại

- [ ] Đã liệt kê source databases, replicas, backups, topics, caches, logs, exports, CI/test, AI/vector stores và vendors.
- [ ] Đã phân biệt logical assets, physical instances, versions và external recipients.
- [ ] Đã có classification ở nguồn: PII direct/quasi, academic records, secrets, derived data và UNKNOWN.
- [ ] Đã gắn purpose/owner/allowed audience với mỗi managed copy.
- [ ] Đã xác định data lineage từ source đến transforms, copies và historical versions.
- [ ] Đã ghi tenant/resource scope bằng safe refs, không dùng raw email/phone trong catalog.
- [ ] Đã inventory historical/offboarded vendors và legacy/dev artifacts còn tồn tại.
- [ ] Đã xác định unobserved/missing sources thay vì giả định không có.
- [ ] Có lifecycle/retention policy ref và expected expiry cho copies phù hợp.
- [ ] Không tự coi hash, masking, aggregation hoặc embedding là PUBLIC.

### B. Mô hình số đo

- [ ] Có định nghĩa copy count và unit of observation nhất quán.
- [ ] Đo logical bytes khác physical/billed/compressed bytes.
- [ ] Không double count physical replicas với logical datasets hoặc provider views.
- [ ] Có đo current keys vs object versions/noncurrent copies.
- [ ] Có baseline/normalized growth theo business traffic khi thích hợp.
- [ ] Có phân biệt growth do source events và growth do extra copies.
- [ ] Xử lý denominator zero/unknown bằng NOT_COMPUTABLE.
- [ ] Có metrics theo classification, copyType, destination, purpose và stage phù hợp.
- [ ] Không gắn per-person IDs/paths/raw values vào metrics labels.
- [ ] Counter/gauge/histogram được chọn đúng event/state semantics.
- [ ] Metrics có freshness timestamp, scan run outcome và coverage.

### C. Collector/catalog và bảo mật telemetry

- [ ] Collectors ưu tiên metadata-only và least privilege.
- [ ] Content scans nếu cần được thực hiện trong protected trust boundary.
- [ ] Audit/alert chỉ chứa assetRef/category/reasonCode/evidenceRef an toàn.
- [ ] Không copy raw matched PII/secret sang logs, tickets hoặc Prometheus.
- [ ] Có dedup event scanner/retries theo stable IDs và version/scope.
- [ ] Có reconciliation event-driven và periodic storage inventory.
- [ ] Scanner 403/timeouts không tạo “zero copies” false finding.
- [ ] Có status OBSERVED/STALE/INFERRED/ATTESTED/UNKNOWN.
- [ ] Collector không sở hữu quyền xóa production data chỉ để xem storage size.
- [ ] Access tới catalog/asset details được bảo vệ và audit.
- [ ] Inventory/observation history có TTL/purpose riêng, không thành kho PII mới.

### D. PostgreSQL và object storage

- [ ] DB relation/index/partition/matview sizes được hiểu đúng ngữ nghĩa.
- [ ] WAL/replication slot lag tăng được triage, không blind drop.
- [ ] Backup/PITR/snapshot generations có owner/recovery policy và test restore.
- [ ] Object current/noncurrent versions, multipart uploads và replicas được tính.
- [ ] Có cleanup cho temporary report exports, failed uploads và orphan files.
- [ ] Không dùng prefix `tmp`/`debug` làm bằng chứng TTL/classification.
- [ ] Bucket permissions không public với restricted data, cross-region copies được review.
- [ ] Signed URLs không được log, share rộng hoặc coi link expiry là physical deletion.
- [ ] Compression/tiering/compaction không bị báo nhầm là data subject deletion.
- [ ] Khi cleanup đã xem legal hold/DR chain/availability impact.

### E. Kafka/logs/cache/CI/AI

- [ ] Kafka topics, keys, headers, replicas, mirrors, retry/DLQ và state stores nằm trong inventory.
- [ ] Event schema changes có field privacy review, không serialize full entity mặc định.
- [ ] Có track DLQ/retained event history và replay/deletion epochs.
- [ ] HTTP/ORM/request body/exception/trace logs không phát raw PII theo mặc định.
- [ ] Verbose DEBUG/TRACE config có expiry/rollback và monitoring.
- [ ] Cache namespaces/TTL/key formats được kiểm tăng trưởng/staleness.
- [ ] Search indexes và caches có deletion propagation/invalidation testing.
- [ ] CI/test artifacts dùng synthetic data và retention/ACL phù hợp.
- [ ] Local development dumps/prod-derived test data có governance.
- [ ] AI chunks/embeddings/model versions/feature stores được map đến source.
- [ ] Old AI vector index có time-bound retirement, AI provider logs/terms được review.

### F. Retention/deletion/third-party

- [ ] Retention rule có trigger, duration/clock semantics, policy version và exceptions.
- [ ] Có trạng thái due, overdue, hold, deletion requested, acknowledged, verified và unknown.
- [ ] Không tính DELETE_REQUESTED/API 202 thành verified purge.
- [ ] Postconditions được kiểm theo đúng target/tenant/recipient/version.
- [ ] Backup restore và Kafka replay không hồi sinh deleted subject trong tested scope.
- [ ] Offline exports và vendor subprocessors được đánh giá theo evidence thực.
- [ ] External DPA/retention attestation không bị đổi thành observed physical bytes.
- [ ] Offboarded vendors có disposition/assurance items đến khi hoàn tất đúng scope.
- [ ] Khi policy/hold thay đổi, jobs re-evaluate trước destructive action.
- [ ] Evidence ledger không lưu raw sensitive values không cần.

### G. Alerts, tests và incident

- [ ] Alert thresholds dựa risk/classification/expected growth, không một con số chung.
- [ ] Có critical alert cho public restricted copy hoặc new unapproved recipient dù bytes nhỏ.
- [ ] Có scan-health alerts để phát hiện mất visibility.
- [ ] Các exceptions/suppressions có owner, scope, expiry.
- [ ] Có case triage theo source, metric units, release changes và actual dataflow.
- [ ] Có positive tests cho backup, report growth và migration copies hợp lệ.
- [ ] Có negative tests cho orphan, no TTL, DLP finding, stale cache, scanner 403.
- [ ] Có synthetic test canary không lộ trong metrics/alerts/logs.
- [ ] Có restore/replay test và per-target deletion evidence.
- [ ] Có runbook incident containment/preservation/legal/vendor communication.
- [ ] Báo cáo cuối nêu **phạm vi, measurement method, last observed time, known copies, unknown copies, owner và next action**.

## 37. Ghi nhớ

**Data copy growth không chỉ là bài toán tăng dung lượng lưu trữ; đó là chỉ báo cho sự mở rộng số nơi giữ hoặc truy cập dữ liệu trong toàn bộ vòng đời.** Một hệ thống có thể có source database nhỏ nhưng nhiều bản ở logs, Kafka, materialized views, object versions, backups, Redis, CI artifacts, AI indexes và third parties. Chính các bản sao không có owner, purpose, expiry, quyền hoặc deletion evidence tạo ra rủi ro tích lũy.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, quy trình thực hành là **kiểm kê nguồn và data classification → lập lineage của logical/physical/derived/historical copies → đặt purpose/owner/recipient/retention → thu metadata và safe metrics với units/coverage rõ → phân biệt tăng trưởng business hợp lệ với nhân bản không được duyệt → phát hiện drift/overdue/public exposure → triage, containment, stop new copies → disposition theo policy/holds và DR dependencies → verify hậu điều kiện ở source, mirrors, caches, backups và vendors → cập nhật catalog/evidence/alert rules**.

Ba nguyên tắc quan trọng:

1. **Đừng đánh đồng bytes, copies và exposure.** Đo logical vs physical riêng, hiểu replication/versions và đánh giá sensitive-data reachability.
2. **Đừng biến monitoring thành một bản sao nhạy mới.** Metrics labels, scanner logs, alert tickets và incident evidence phải tối thiểu hóa; raw PII trong telemetry làm mất ý nghĩa kiểm soát.
3. **Một số đo biến mất không chứng minh dữ liệu đã xóa.** Scanner failures, compression, compaction, TTL, backup restores và vendor blind spots có thể làm dashboard hiểu sai. Chỉ kết luận theo hậu điều kiện và evidence đã kiểm, giữ UNKNOWN/STALE khi chưa quan sát đủ.

**Tài liệu tham khảo định hướng:** PostgreSQL system catalogs/statistics và tài liệu backup/replication, Spring Boot/Micrometer/Prometheus/OpenTelemetry documentation, Kafka/CDC/Redis/object storage lifecycle/backup guidance, OWASP Logging/Authorization/Data Protection Cheat Sheets, NIST Privacy Framework, data minimization/retention and incident response practices, tài liệu vendor-specific export/retention/AI-data policies. Tất cả SQL, PromQL, Java, YAML, JSON, Mermaid, sample thresholds, metrics, IDs và tình huống trong bài **chỉ phục vụ học tập**; các metric `data_copy_*` là custom illustrative metrics, không tự có trong framework. Trước khi áp dụng production cần kiểm schema/runtime/version, phép đo thực tế, source-of-truth, quyền, hợp đồng và quy định đang áp dụng.
