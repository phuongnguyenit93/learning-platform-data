# Thiết kế data lake trên OSS và phân lớp dữ liệu

## 1. Bối cảnh: vì sao cần một data lake được tổ chức?

Một doanh nghiệp thương mại điện tử xây dựng hệ thống trên **Alibaba Cloud**: ứng dụng Spring Boot chạy tại ECS hoặc ACK, giao dịch nằm trong **ApsaraDB RDS**, ảnh sản phẩm ở **Object Storage Service (OSS)**, sự kiện ứng dụng trong **Simple Log Service (SLS)** và báo cáo kinh doanh được tạo bằng nhiều công cụ SQL. Sau một năm, dữ liệu được xuất thành hàng triệu CSV/JSON nằm lẫn lộn trong một OSS bucket. Mọi nhóm đều có quyền đọc, tên file thiếu quy ước và không ai biết báo cáo doanh thu đã loại đơn hoàn tiền hay chưa.

Lưu tất cả file lên OSS **chưa phải một data lake sử dụng được**. Muốn phân tích tin cậy, cần thiết kế **phân lớp dữ liệu**, luồng ingest, hợp đồng schema, metadata/catalog, quality checks, quyền truy cập, lifecycle và chiến lược tính toán. OSS là nền lưu trữ mở rộng; sự tin cậy của kết quả phụ thuộc cả quy trình quản trị phía trên.

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học tìm hiểu xây dựng và vận hành ứng dụng Alibaba Cloud từ tài khoản/RAM/VPC, ECS, OSS, cơ sở dữ liệu đến container, serverless và tích hợp sự kiện; đồng thời thực hành bảo mật, mở rộng, giám sát và kiểm soát chi phí. Bài thuộc chương **Nền tảng dữ liệu và phân tích**, tập trung vào **Thiết kế data lake trên OSS và phân lớp dữ liệu** với các dịch vụ liên quan như **Data Lake Formation (DLF)**, **DataWorks**, **E-MapReduce (EMR)**, **Realtime Compute for Apache Flink** và **MaxCompute**.

Sau bài này, người học có thể:

- Phân biệt **data lake**, **data warehouse**, **lakehouse** và vai trò cụ thể của **OSS, DLF, engine xử lý**.
- Thiết kế các vùng **landing/raw (bronze)**, **standardized/clean (silver)**, **curated/serving (gold)** có quy tắc chuyển đổi, quyền và thời gian lưu.
- Lập cấu trúc **bucket, prefix, dataset, partition** tối ưu cho truy vấn và quản trị; không coi OSS là hệ thống thư mục POSIX thông thường.
- Chọn JSON/CSV, Parquet/ORC và **lakehouse table format** tùy batch/CDC/streaming; hiểu DLF mới và DLF-Legacy khác nhau.
- Thiết kế ingestion từ RDS, OSS, logs/event streams theo **snapshot + CDC**, bảo đảm idempotency, ordering và replay.
- Sử dụng catalog, lineage, quality checks, schema contracts, RAM, OSS bucket policy, DLF data permissions và KMS encryption.
- Tính storage/compute/request cost, compaction, lifecycle, backup và disaster recovery; tạo runbook khi pipeline hoặc bảng gặp lỗi.
- Hoàn thành một bài lab từ dữ liệu đơn hàng giả lập tới bảng doanh thu có kiểm chứng.

> **Phiên bản và phạm vi:** Tài liệu đối chiếu hướng dẫn Alibaba Cloud năm **2026**, trong đó **DLF (phiên bản khuyến nghị, còn gọi DLF 2.0)** quản lý bảng **Apache Paimon**, còn **DLF-Legacy/DLF 1.0** có catalog truyền thống tương thích hệ sinh thái Hive và định dạng file. Chức năng cụ thể, API, tích hợp engine, phí, loại redundancy và quyền thay đổi theo **region, service edition và version**. Các đường dẫn OSS, sơ đồ, SQL và số liệu bên dưới dùng **môi trường học tập**, không phải cấu hình production có thể áp nguyên xi.

## 2. Data lake khác data warehouse và lakehouse như thế nào?

| Khía cạnh | Data lake trên OSS | Data warehouse | Lakehouse (OSS + table format/catalog) |
|---|---|---|---|
Lưu trữ chính | Objects có key/path, nhiều format | Bảng có mô hình schema/engine quản lý | Object storage + metadata/snapshot table |
Kiểu dữ liệu | Structured, semi-structured, unstructured | Chủ yếu dữ liệu đã mô hình hóa | Raw files và bảng đã quản trị |
Schema | Có thể schema-on-read hoặc contract riêng | Schema-on-write thường chặt hơn | Schema/transaction metadata tại table layer |
ACID row updates | **Không** do OSS object PUT đơn thuần cung cấp | Tùy DB/warehouse | Có qua table format/engine được hỗ trợ |
Engine | Spark/Flink/MaxCompute/SQL/ML | Engine warehouse cụ thể | Nhiều engine với catalog/table format chung |
Governance | Cần bổ sung catalog, RAM, policy, lineage | Thường tích hợp sâu hơn | DLF + OSS + engine và quản trị tương thích |
Phù hợp | Landing, lưu thô, replay, ML, dữ liệu phi cấu trúc | BI có cấu trúc và SLA SQL rõ | Batch/streaming + governed analytics trên object storage |

**Không phải cứ đặt file Parquet vào OSS là có giao dịch ACID nhiều file.** OSS hỗ trợ object PUT/GET và mạnh về độ bền, nhưng quản lý phiên bản bảng, snapshot, concurrent commits, schema evolution cần table format và engine tương ứng.

### 2.1. Mô hình tham chiếu trên Alibaba Cloud

```mermaid
flowchart TB
    SOURCES["RDS MySQL / ECS logs / OSS uploads / APIs"]
    INGEST["DataWorks Data Integration<br/>Flink CDC / SLS / batch jobs"]
    RAW["OSS Landing + Raw / Bronze<br/>original immutable records"]
    CLEAN["Silver / Standardized<br/>validated + deduplicated"]
    GOLD["Gold / Curated<br/>business metrics + data products"]
    DLF["Data Lake Formation<br/>catalog + permissions + optimization"]
    COMPUTE["EMR Serverless Spark / Flink<br/>MaxCompute / supported engines"]
    USE["BI / dashboards / analytics APIs / PAI ML"]
    GOV["RAM + OSS policies + KMS + lineage + monitoring"]
    SOURCES --> INGEST --> RAW
    RAW --> COMPUTE --> CLEAN
    CLEAN --> COMPUTE --> GOLD --> USE
    DLF -. "metadata, table governance" .-> CLEAN
    DLF -. "metadata, table governance" .-> GOLD
    GOV -. "cross-layer controls" .-> RAW
    GOV -. "cross-layer controls" .-> CLEAN
    GOV -. "cross-layer controls" .-> GOLD
```

Các thành phần có thể tổ chức khác nhau theo quy mô. Với dữ liệu batch nhỏ, DataWorks hoặc job Spark viết Parquet vào OSS có thể đủ. Khi cần CDC/upsert, time travel, snapshots và nhiều engine truy cập chung, cân nhắc **DLF-managed Paimon**. Với dashboard latency rất thấp, có thể đưa **Gold** sang **Hologres/AnalyticDB/MaxCompute** theo yêu cầu, nhưng không coi đó là thay thế của raw OSS.

## 3. Vai trò từng dịch vụ trong kiến trúc

| Dịch vụ | Vai trò | Không nên hiểu nhầm |
|---|---|---|
**OSS** | Durable object storage cho raw data, files, một phần lakehouse tables | Không phải SQL engine hay Hive Metastore |
**DLF (recommended)** | Catalog, quản trị Paimon tables, permissions, storage optimization | Không phải job ETL thay DataWorks/Spark/Flink |
**DLF-Legacy** | Catalog/metadata truyền thống và quản trị quyền theo khả năng phiên bản | Không đồng nhất schema và bảng quản lý của DLF mới |
**DataWorks** | Data Integration, orchestration, data development/governance theo sản phẩm | Không bảo đảm mọi connector đều hỗ trợ mọi format/CDC |
**EMR / EMR Serverless Spark** | Batch ETL, SQL/Spark transformations, xử lý file/table | Compute engine không thay governance |
**Realtime Compute for Apache Flink** | Stream processing, CDC, incremental transformations | Không mặc định exactly-once end-to-end với mọi external sink |
**MaxCompute** | Warehouse/batch analytics và lakehouse integration ở vùng được hỗ trợ | Phải kiểm cùng region và quyền DLF/OSS |
**SLS** | Thu log/sự kiện, analytics log, nguồn ingestion | Không mặc định là bản lưu raw duy nhất lâu dài |
**Hologres / AnalyticDB** | BI serving/OLAP workload tùy trường hợp | Không nên lưu raw tất cả dữ liệu chỉ để phục vụ dashboard |
**KMS / RAM / ActionTrail** | Encryption, identity, permissions, audit | Không thay quality checks và dữ liệu lineage |

Theo tài liệu Alibaba Cloud ngày **20/08/2026**, **DLF recommended** dùng catalog/bảng **Apache Paimon được quản lý**, còn **DLF-Legacy** dành cho hệ thống cũ. Khi lập kiến trúc mới phải chọn rõ **đường DLF được hỗ trợ trong region**; không trộn thao tác DLF 1.0 (tự quản metadata bảng CSV/Parquet) với giao diện DLF Paimon 2.0 rồi giả định tương đương.

## 4. OSS là object storage: các đặc tính ảnh hưởng thiết kế

OSS cung cấp **bucket** và **object key**. Một đường như:

```text
oss://shop-lake-test/bronze/orders/ingest_date=2026-11-29/part-00001.jsonl.gz
```

thực chất là object có key:

```text
bronze/orders/ingest_date=2026-11-29/part-00001.jsonl.gz
```

Dấu `/` trong key tạo **prefix** thuận tiện cho con người và engine. Đừng giả định thao tác `rename("bronze/", "archive/")` là một rename directory nguyên tử như POSIX: object store thường phải copy/delete nhiều objects nếu đổi prefix; việc đó tốn requests, network và có failure windows.

### 4.1. Strong consistency ở phạm vi object, không ở phạm vi pipeline

Tài liệu OSS mô tả **atomicity và strong read-after-write ở object operations**: sau PUT thành công, có thể GET object vừa ghi mà không gặp bản ghi chưa hoàn tất. Nhưng giả sử pipeline định ghi **100 files**, đã thành công 60 files rồi job crash:

- OSS không tự rollback 60 objects đã ghi.
- Một consumer `LIST bronze/orders/...` có thể nhìn thấy **tập chưa hoàn chỉnh** nếu chỉ dựa vào prefix.
- Cần **commit protocol**: staging + manifest/ready marker có quy tắc, hoặc **Paimon snapshot commit** cho bảng quản lý.

**Bảo đảm một object đọc được sau PUT không tương đương transaction ACID của toàn bộ dataset.**

### 4.2. Dung lượng, redundancy và region

| Quyết định | Các lựa chọn cần đánh giá | Tác động |
|---|---|---|
Bucket region | Cùng region với DLF/compute nếu yêu cầu | Latency, chi phí traffic, tích hợp |
Redundancy | **LRS** / **ZRS** theo region và storage class | Khả năng chịu lỗi zone, giá |
Storage class | Standard, IA, Archive, Cold, Deep Cold | Retrieval, minimum duration, thao tác query |
Encryption | SSE-OSS, SSE-KMS, client-side | Key policy, chi phí, bảo vệ dữ liệu |
Versioning | Bật/tắt theo bucket | Phục hồi overwrite/delete, giá các phiên bản cũ |
Lifecycle | Prefix/tag/size/age rules | Tiering/delete và nguy cơ xóa nhầm data files |
Public access | Private mặc định, bucket policy | Ngăn leak PII/raw |

**OSS có thể đạt ZRS tùy storage class/region**, nhưng ZRS không đồng nghĩa backup hoặc DR cross-region. RPO/RTO cross-region cần kiến trúc replication riêng, quản lý KMS và kiểm thử phục hồi. Không đặt bucket ở region khác chỉ vì giá rẻ hơn rồi bỏ qua luật cư trú dữ liệu và traffic cross-region.

## 5. Phân lớp Bronze / Silver / Gold và ý nghĩa dữ liệu

Phân lớp còn gọi **medallion architecture**. Đây là **quy ước thiết kế dữ liệu**, không phải ba loại storage class OSS. Một Bronze object vẫn có thể dùng Standard storage, và Gold table cũng có thể được materialize vào RDS/Hologres tùy phục vụ.

| Lớp | Tên tương đương | Mục tiêu | Được phép chỉnh dữ liệu? |
|---|---|---|---|
**Landing** | Drop zone / inbound | Nhận file/event trước khi kiểm tra | Chỉ nhập, cách ly và kiểm hợp lệ |
**Bronze** | Raw / immutable | Lưu dữ liệu gốc kèm metadata ingest để replay/audit | Không sửa nội dung nghiệp vụ gốc; thêm envelope |
**Silver** | Clean / standardized | Parse, chuẩn hóa type, deduplicate, xử lý CDC, PII governance | Có, theo contract, kiểm quality |
**Gold** | Curated / semantic | Facts/dimensions, KPI theo định nghĩa thống nhất | Có, theo business metrics đã được phê duyệt |
**Serving** (tùy chọn) | BI API / marts / search | Tối ưu latency/ACL cho người tiêu thụ | Có thể materialize ngoài OSS |

### 5.1. Quy tắc chuyển lớp

```mermaid
flowchart LR
    SOURCE["RDS CDC, logs, files, events"]
    LAND["Landing: object integrity/quarantine"]
    BR["Bronze: nguyên bản + provenance"]
    VALID{"Silver quality gates"}
    QUAR["Quarantine / rejects, có nguyên nhân"]
    SI["Silver: typed, dedup, normalized"]
    AGG["Gold: aggregates + dimensions"]
    SERV["BI / ML / analytics serving"]
    SOURCE --> LAND --> BR --> VALID
    VALID -- "Pass" --> SI --> AGG --> SERV
    VALID -- "Fail" --> QUAR
    QUAR -. "Fix/replay" .-> VALID
```

Khi một record bị reject vì schema sai, **không xóa vô điều kiện raw**. Ghi reject reason, run ID, source, event timestamp và cách xử lý. Với PII, raw retention và quyền truy cập vẫn phải theo quy định; “raw immutable” **không có nghĩa bất biến vĩnh viễn kể cả khi phải thực hiện yêu cầu xóa dữ liệu**.

### 5.2. Khái niệm source of truth theo lớp

- **RDS transaction database** vẫn là nguồn có thẩm quyền cho giao dịch đang chạy.
- **Bronze** là bản ghi nguồn dành cho phân tích/replay, không tự chứng minh giao dịch đã commit nếu ingest CDC lỗi.
- **Silver** tạo canonical analytical representation (đã chuẩn hóa) và có contract.
- **Gold** là định nghĩa đo lường được duyệt; không nhất thiết là nguồn xác thực thanh toán real time.

Nếu báo cáo Gold sai, ưu tiên dùng lineage lần ngược về Silver → Bronze → RDS/CDC source, thay vì chỉnh số trực tiếp trên dashboard.

## 6. Thiết kế bucket và prefix theo môi trường, lớp và miền dữ liệu

### 6.1. Ba phương án tổ chức

| Phương án | Ưu điểm | Nhược điểm |
|---|---|---|
Một bucket, các prefix `landing/bronze/silver/gold` | Dễ khởi đầu | Policies/lifecycle khó tách, blast radius lớn |
Bucket theo environment và lớp | IAM, encryption, retention rõ hơn | Nhiều buckets, quản trị quyền/cost phức tạp |
Bucket theo data domain/owner | Tách trách nhiệm, data mesh | Khó chia sẻ cross-domain nếu chưa có catalog và contracts |

Một kiến trúc thực tế có thể kết hợp: **mỗi environment có buckets riêng**, phân prefix theo data domain trong từng layer; dữ liệu nhạy cảm/retention khác biệt có bucket riêng.

### 6.2. Quy ước tên mẫu

```text
Bucket: shop-lake-dev-<account-suffix>
  landing/
    shop/orders/source=rds_mysql/arrival_date=2026-11-29/
  bronze/
    shop/orders/source=rds_mysql/ingest_date=2026-11-29/
    app/clickstream/source=eventbridge/ingest_date=2026-11-29/
  silver/
    shop/orders/v1/order_date=2026-11-29/
    shop/order_items/v1/order_date=2026-11-29/
  gold/
    commerce/daily_revenue/v1/biz_date=2026-11-29/
  quarantine/
    shop/orders/error_type=invalid-schema/ingest_date=2026-11-29/
  manifests/
    pipeline=orders-cdc/run_id=<RUN_ID>/
```

**Đây là bố cục cho external object files do nhóm pipeline sở hữu.** Với **DLF-managed Paimon tables**, không tự tạo cây `silver/.../part-*.parquet` bên trong **managed table location** rồi kỳ vọng DLF nhận chúng. Bảng Paimon có metadata, snapshots, data files, indexes và compaction do format/DLF quản lý.

### 6.3. Quy tắc naming và isolation

- Bucket name là **globally unique** theo quy tắc OSS; dùng environment/account suffix phù hợp, tránh tên chứa secret/PII.
- Prefix có **data domain**, dataset, schema major version và partition key rõ.
- Không dùng khoảng trắng/ký tự đặc biệt tùy tiện trong path vì engine/URI parsing khó.
- Không đưa **email, số định danh, token hoặc full URL nhạy cảm** vào object key; key name thường xuất hiện trong logs/inventory.
- Định nghĩa ai sở hữu **schema, freshness SLO, retention, access policy, xử lý lỗi** cho từng dataset.
- Không dùng chỉ prefix như `prod/` trong cùng bucket để thay thế mọi ranh giới IAM; tài nguyên quan trọng có thể cần bucket/account riêng.

## 7. Một dataset đi qua ba lớp sẽ đổi như thế nào?

Giả sử sự kiện đơn hàng đến từ RDS MySQL CDC, gồm:

```json
{
  "source": "rds.orders",
  "op": "u",
  "order_id": 1001,
  "customer_id": "cust-293",
  "status": "PAID",
  "amount": "199900.00",
  "currency": "VND",
  "source_event_ts": "2026-11-29T01:05:31.123Z",
  "source_sequence": "binlog-position-or-gtid-example"
}
```

### 7.1. Bronze: giữ nguyên provenance

Bronze lưu event payload cùng **source system/table, op type, event time, ingest time, file/checksum, schema version, source offset/GTID**, thậm chí những trường chưa hiểu. Không tự đổi `amount` từ string sang floating point rồi vứt bản gốc. Khi parser Silver v2 sửa lỗi, có thể replay Bronze mà không phải yêu cầu hệ thống nguồn gửi lại.

### 7.2. Silver: chuẩn hóa có điều kiện

Silver chuyển:

| Field | Bronze | Silver |
|---|---|---|
`order_id` | 1001 (JSON number) | `BIGINT NOT NULL` |
`amount` | `"199900.00"` | `DECIMAL(18,2)` |
`currency` | `"VND"` | ISO currency code; canonical |
`status` | `PAID` | Enum hợp lệ hoặc quarantine |
`event_ts` | ISO timestamp | UTC timestamp với precision chuẩn |
`customer_id` | Raw identifier | Token hóa/masking theo policy |
`op` | `c/u/d` | CDC semantics được xử lý, không cộng trùng |

Một cập nhật CDC cho cùng `order_id` cần merge theo **source sequence/version**, không dùng thời gian ingest của worker để khẳng định event đến sau là mới hơn. Silver có thể gồm **current-state table** và **append-only change history** riêng.

### 7.3. Gold: KPI kinh doanh có định nghĩa

Gold không chỉ là `SUM(amount)`. Cần quy tắc:

- Chỉ tính đơn `PAID` hay tính cả `COMPLETED`?
- Hoàn tiền được trừ vào ngày giao dịch hay ngày refund?
- Timezone báo cáo theo **Asia/Ho_Chi_Minh** hay UTC? Quy định rõ.
- Doanh thu gộp hay doanh thu thuần, đã trừ khuyến mãi/thuế/phí vận chuyển?
- Tỷ giá đối với nhiều currency được cố định theo thời điểm nào?
- Event late-arriving/backfill sẽ cập nhật partition Gold cũ như thế nào?

Mỗi Gold table cần **owner**, metrics definition và data contract. Một dashboard cùng tên "Doanh thu ngày" nhưng khác định nghĩa không được coi là cùng data product.

## 8. Ingestion từ hệ thống nguồn vào data lake

| Nguồn | Cách ingest ứng viên | Khi phù hợp | Rủi ro cần xử lý |
|---|---|---|---|
RDS MySQL | DataWorks batch extraction | Snapshot hàng ngày/giờ | Áp lực DB, snapshot consistency, incremental watermark |
RDS/MySQL binlog | Flink CDC / pipeline hỗ trợ | Near-real-time create/update/delete | Initial snapshot + binlog handoff, reordering/replay |
App JSON events | SLS/EventBridge/Kafka → Flink → OSS/Paimon | Clickstream/logs | Duplicates, late events, partitions, auth |
OSS uploads | OSS events + batch orchestrator | CSV/JSON/Parquet theo batch | File partial/missing manifest, schema drift |
Third-party REST APIs | Connector/job điều phối với checkpoint | CRM/marketing data | Rate limit, retries, pagination và PII |
Existing analytics warehouse | DataWorks integration/MaxCompute export | Migration hoặc chia sẻ | Schema mapping, export cost và privacy |
Files/log archives | OSS batch import | Historical backfill | Checksums, corruption, huge small-files count |

**DataWorks Data Integration hỗ trợ OSS read/write với các định dạng như CSV, JSON/JSONL, Parquet và ORC tùy Reader/Writer/connector**, nhưng không có nghĩa **mọi định dạng, compression, partition và streaming mode** đều tương thích hai chiều. Đối chiếu danh sách supported features của connector ở phiên bản triển khai.

### 8.1. Batch extraction: snapshot + incremental high-watermark

Một job batch từ RDS có thể:

1. Ghi một consistent snapshot hoặc đọc theo transaction/chế độ được duyệt.
2. Lưu checkpoint của `updated_at`/ID và export **theo khoảng half-open** để tránh biên chồng.
3. Đặt run_id, record count, byte count, checksum và source watermark vào manifest.
4. Ghi file vào landing/staging; validate rồi publish Bronze.
5. Chỉ update checkpoint khi publish thành công.

```sql
-- Ví dụ SQL extraction theo interval UTC đã chốt:
SELECT order_id, customer_id, status, amount, updated_at
FROM orders
WHERE updated_at >= :window_start
  AND updated_at <  :window_end
ORDER BY updated_at, order_id;
```

**Watermark đơn lẻ `updated_at` có thể bỏ sót updates** nếu ứng dụng sửa timestamp không đúng, transaction commit trễ, độ phân giải thấp hoặc late writes. Với yêu cầu CDC chính xác, cần binlog/CDC được quản lý và checkpoint theo log position/transaction identifier. Không chạy full-table scan thường xuyên trên primary sản xuất mà không đánh giá tải.

## 9. CDC ingestion: snapshot, binlog và kiểm soát thứ tự

**Change Data Capture (CDC)** giúp đồng bộ những thay đổi trên RDS mà không phải quét toàn bộ bảng mỗi lần. Tuy nhiên thiết kế CDC không chỉ là “đọc binlog rồi ghi JSON”; phải bảo vệ khỏi **mất event ở ranh giới snapshot**, **duplicate delivery**, **out-of-order arrival** và **delete tombstones**.

```mermaid
sequenceDiagram
    autonumber
    participant DB as RDS MySQL
    participant CDC as Flink CDC / connector
    participant BR as Bronze OSS
    participant SI as Silver Paimon
    participant GO as Gold metrics
    CDC->>DB: Initial snapshot + log checkpoint
    DB-->>CDC: Rows cùng vị trí log
    CDC->>BR: Append raw snapshot records
    CDC->>SI: Bootstrap canonical current state
    DB-->>CDC: binlog INSERT/UPDATE/DELETE
    CDC->>BR: Append immutable CDC events
    CDC->>SI: Upsert/delete theo PK + source order
    SI->>GO: Incremental/batch recompute
```

### 9.1. Các điều kiện cần có

| Vấn đề | Nếu bỏ qua | Thiết kế đề xuất |
|---|---|---|
Snapshot → binlog handoff | Bỏ sót writes trong lúc quét snapshot | Connector có checkpoint/consistent handoff |
Duplicate event | Đếm doanh thu hai lần | Event ID, source transaction/offset, idempotent upsert |
Out-of-order | Trạng thái đơn quay từ PAID về PENDING | Sequence/GTID/commit order với semantics có kiểm chứng |
Delete event | Silver giữ dữ liệu đã xóa | Xử lý tombstone/soft delete và downstream |
Schema DDL | Parser fail hoặc cột mới bị mất | Schema registry/contract, compatible evolution |
Network retry | Ghi lặp raw files hoặc batch | Deterministic output IDs, manifest, dedup |
Backfill historical | Trùng với CDC live | Chốt cutover watermark, merge theo source sequence |
Large transaction | Lag tăng, memory/checkpoint bùng | Batch/connector sizing và lag alert |

**Exactly-once có nhiều tầng.** Một job Flink/Paimon có thể đạt checkpoint/sink semantics được hỗ trợ, nhưng gửi email/webhook từ cùng job không tự thành exactly-once nếu API đích không có idempotency. Raw OSS file upload cũng cần cơ chế commit. Cần ghi rõ guarantee **per connector, source, sink và side effect**, không dựa vào nhãn “exactly-once” chung chung.

### 9.2. CDC record envelope nên mang gì?

```json
{
  "event_id": "rds-orders:tx-example-219:row-7",
  "source": {
    "system": "rds_mysql",
    "database": "shop",
    "table": "orders",
    "region": "example-region",
    "sequence": "opaque-source-position",
    "transaction_id": "tx-example-219"
  },
  "operation": "UPDATE",
  "schema_version": 3,
  "event_time_utc": "2026-11-29T05:10:00.000Z",
  "ingest_time_utc": "2026-11-29T05:10:01.223Z",
  "before": {"order_id": 1001, "status": "PENDING"},
  "after": {"order_id": 1001, "status": "PAID"}
}
```

Đây là **envelope đề xuất để giảng giải**, không phải output JSON mặc định của tất cả connectors Alibaba. Source sequence có thể là GTID/binlog position hoặc định danh khác; **đừng so sánh chuỗi token mù quáng theo alphabet** nếu connector không bảo đảm thứ tự đó. Nếu trường `before` chứa PII, cần áp policy raw/quarantine và retention tương đương.

### 9.3. Event time, processing time và ingestion time

- **Event time:** thời điểm nghiệp vụ xảy ra/transaction được ghi nhận ở nguồn.
- **Ingestion time:** thời điểm lake nhận được event.
- **Processing time:** thời điểm một engine xử lý record.

Clickstream bị mất mạng 10 phút có thể có `event_date=2026-11-28` nhưng `ingest_date=2026-11-29`. Bronze nên giữ **cả hai**, Silver có thể partition theo business event date, và Gold phải có chính sách **late-arriving data** thay vì khóa partition ngay khi qua nửa đêm.

## 10. Landing và Bronze: giữ dữ liệu gốc đủ để replay

### 10.1. Landing không phải Bronze đã đạt chuẩn

Landing là nơi nhận object mới. Có thể dùng một upload prefix cách ly; kiểm:

- Object tồn tại và đọc được, có checksum/size như manifest.
- Tên file, MIME/extension và magic bytes đúng định dạng dự kiến.
- Compression giải được; row count/số columns trong giới hạn.
- Không chứa file thực thi/malware theo security scanning nếu dữ liệu từ bên ngoài.
- Có nguồn, owner, event/batch ID để phục hồi và chống duplicate.

Một file không hợp lệ **được chuyển vào quarantine hoặc đánh dấu rejected**, không ghi thẳng Gold. Raw data là chứng cứ, không phải lý do bỏ qua bảo vệ an toàn.

### 10.2. Bronze immutable theo nghĩa vận hành

Nguyên tắc: sau khi một **batch/raw event** được publish thành công, không ghi đè object bằng một bản “đã sửa kiểu dữ liệu”. Muốn sửa parser hay chuẩn hóa, tạo **Silver revision** hoặc một run mới từ raw. Để rebuild:

```text
bronze/orders/
  source=rds_mysql/
    ingest_date=2026-11-29/
      run_id=job-20261129-001/
        part-00001.jsonl.gz
        part-00002.jsonl.gz

manifests/
  pipeline=orders-cdc/
    run_id=job-20261129-001/
      manifest.json
```

Ví dụ manifest:

```json
{
  "dataset": "shop.orders.cdc",
  "run_id": "job-20261129-001",
  "source_checkpoint": "opaque-log-checkpoint",
  "schema_version": 3,
  "objects": [
    {"key": "bronze/orders/source=rds_mysql/ingest_date=2026-11-29/run_id=job-20261129-001/part-00001.jsonl.gz", "bytes": 20480, "sha256": "example-checksum"}
  ],
  "record_count": 320,
  "rejected_count": 0,
  "state": "COMMITTED"
}
```

Manifest là **protocol do pipeline tự thiết kế**, OSS không tự xác thực toàn bộ manifest và checksum nếu app không làm. Tránh đặt manifest `COMMITTED` trước khi tất cả objects/checksums đã được xác minh; nếu pipeline chết giữa commit, consumer chỉ đọc các runs được công bố hoàn tất. Nếu nhiều writers có thể tranh cùng run_id, cần concurrency control để không ghi đè manifest.

### 10.3. Raw retention và quyền không đồng nhất với “giữ mãi”

Bronze replay hữu ích nhưng có thể chứa PII, dữ liệu đã bị người dùng yêu cầu xóa, hoặc log chứa credentials vô ý. Đặt **retention theo quy định**, tokenization/masking hoặc vùng raw đặc biệt có quyền rất hạn chế. Nếu có yêu cầu xóa/retention pháp lý, phải thiết kế xóa đồng bộ ở lake tables, snapshots, backups và downstream; không viện lý do immutable để giữ PII vô hạn.

## 11. Silver: biến dữ liệu nguồn thành dữ liệu phân tích có hợp đồng

Silver là lớp dữ liệu **có kiểu, hợp lệ, có thể join**, nhưng chưa buộc mọi chỉ số phải được tổng hợp theo KPI cuối. Những chuyển đổi thường có:

1. **Schema mapping:** JSON/CSV → kiểu `BIGINT`, `DECIMAL`, `TIMESTAMP`, enums; kiểm precision và nullability.
2. **Standardization:** timezone UTC, currency, mã trạng thái, country code, chuẩn tên trường.
3. **Deduplication:** event ID/source key/sequence; loại duplicate mà không loại thay đổi hợp lệ.
4. **CDC merge:** cập nhật current-state và xử lý delete tombstones.
5. **Reference enrichment:** join region/store/product dimension có version, tránh join tùy tiện với bảng hiện tại nếu muốn lịch sử đúng.
6. **PII protection:** tokenization, column masking, hashes phù hợp threat model.
7. **Quality checks:** tính đầy đủ, uniqueness, referential integrity, accepted domains, freshness, drift.
8. **Quarantine:** giữ record không đạt cùng lý do, source reference và đường replay.

### 11.1. Data contract cho bảng order current state

| Field | Kiểu | Ràng buộc | Ý nghĩa |
|---|---|---|---|
`order_id` | BIGINT | Không null, unique trong business domain | Mã đơn |
`customer_token` | STRING | Không chứa raw customer ID nếu không cần | Pseudonymous join key |
`status` | STRING | Trong tập enum được phê duyệt | Trạng thái hiện hành |
`amount_vnd` | DECIMAL(18,2) | `>= 0` với model tương ứng | Số tiền trước điều chỉnh refund |
`order_created_at_utc` | TIMESTAMP | Hợp lệ | Thời điểm tạo đơn |
`source_version` | STRING/BIGINT tùy CDC | Có thể so/resolve order theo contract | Bản ghi mới nhất |
`ingested_at_utc` | TIMESTAMP | Không null | Observability |
`order_date` | DATE | Date derived theo business timezone được duyệt | Partition/time analysis |

**Precision:** dùng `DECIMAL` cho giá trị tiền, không dùng float/double nếu cần số liệu kế toán chính xác. Đơn vị tiền và chính sách làm tròn phải được ghi trong contract.

### 11.2. Quality gate và ngưỡng

| Kiểm tra | Ví dụ | Hành động khi fail |
|---|---|---|
Completeness | `order_id IS NOT NULL` | Reject/quarantine |
Uniqueness | Một current row trên `order_id` | Dedup theo source ordering hoặc fail |
Accepted values | `status IN ('NEW','PAID','REFUNDED',...)` | Quarantine schema drift |
Range | `amount_vnd >= 0` ở bảng gross sales | Kiểm cách ghi refund |
Freshness | Silver checkpoint không chậm quá SLO | Alert và tạm dừng Gold mới |
Reconciliation | Count/sum của batch theo nguồn | So với source manifests |
Foreign key | `product_id` tồn tại trong dimension theo snapshot logic | Reject hoặc unknown member theo policy |
PII scanning | Không có plaintext email/phone trong Silver công khai | Block publication |

**Không** “làm sạch” bằng cách bỏ hết records lỗi rồi âm thầm publish Gold. Cần công bố **accepted count, rejected count, lý do và độ hoàn chỉnh** để người tiêu thụ biết dữ liệu có thể dùng cho báo cáo hay chưa.

### 11.3. Ví dụ SQL chuyển đổi mang tính minh họa

```sql
-- PSEUDO-SQL theo tư duy ANSI/Spark; parser/date functions tùy engine.
SELECT
    CAST(order_id AS BIGINT)                     AS order_id,
    UPPER(TRIM(status))                          AS status,
    CAST(amount AS DECIMAL(18,2))                AS amount_vnd,
    CAST(source_event_ts AS TIMESTAMP)           AS event_time_utc,
    CAST(ingest_time_utc AS TIMESTAMP)           AS ingested_at_utc
FROM bronze_order_events
WHERE order_id IS NOT NULL
  AND amount IS NOT NULL;
```

Đây **không** phải code xử lý CDC hoàn chỉnh: nếu dùng `CAST` mà gặp chuỗi tiền sai, engine có thể fail toàn job thay vì quarantine; nếu apply `WHERE` thô, invalid rows có thể biến mất không audit. Production cần parsing có lỗi được ghi, time zone conversion, checks theo contract và workflow checkpoint rõ.

## 12. Gold: mô hình hoá dữ liệu thành sản phẩm phân tích

Gold có thể gồm **dimensional model** cho BI, data marts theo bộ phận hoặc features cho ML. Với ecommerce:

| Data product Gold | Grain | Metric | Người tiêu thụ |
|---|---|---|---|
`fact_orders_daily` | Ngày kinh doanh × vùng × currency | Paid orders, gross/net revenue, refunded amount | Finance/BI |
`dim_product_current` | Product ID | Category, brand, current selling status | Catalog analytics |
`dim_customer_segment` | Segment × snapshot date | Customer count, conversion rate | Marketing |
`fact_delivery_sla` | Shipment × event | Lead time, late delivery flag | Operations |
`fact_support_response` | Ticket × period | Response time, resolution rate | Customer success |

### 12.1. Grain là bắt buộc

Nếu Gold `daily_revenue` tính theo **order line**, nhưng analyst join thêm bảng **payment attempts** (có thể nhiều rows mỗi order), tổng doanh thu có thể nhân đôi. Trước khi tạo Gold table phải ghi:

- **Grain**: một record đại diện cho cái gì?
- **Business key** và **time dimension**.
- **Measure definitions** (gross vs net, refunds).
- **Join cardinality**, slowly changing dimensions khi cần.
- **Correction/backfill policy** cho late events, refunds, cancellations.
- **Owner, SLA, access level, source lineage**.

### 12.2. Daily revenue example

```sql
-- PSEUDO-SQL: bảng current-state được kiểm soát hoặc ledger events đã dedup.
-- Định nghĩa gross paid amount (chưa trừ refund) chỉ là ví dụ.
SELECT
    business_date,
    region_code,
    COUNT(DISTINCT order_id) AS paid_order_count,
    SUM(amount_vnd)         AS gross_paid_vnd
FROM silver_order_current
WHERE status = 'PAID'
GROUP BY business_date, region_code;
```

**Cảnh báo quan trọng:** câu trên **không phải định nghĩa tổng doanh thu lịch sử hoàn chỉnh** nếu trạng thái đơn có thể chuyển từ PAID sang REFUNDED, đơn có nhiều payments, partial refund, hoặc business date khác settlement date. Với finance reporting, ưu tiên **ledger/event facts** và định nghĩa đo lường được duyệt, không tổng hợp current-state một cách tùy tiện.

### 12.3. Publish Gold phải có chất lượng và phiên bản

Một Gold partition chỉ được public khi:

1. Silver upstream đã đạt watermark/freshness SLO.
2. Quality checks không vượt threshold lỗi.
3. Count/sum có reconciliation theo nguồn.
4. Snapshot/commit của bảng hoàn tất.
5. Schema/metric version tương thích consumer.
6. Metadata catalog, owner, classification và lineage được cập nhật.

Không để dashboard tự thấy một partition Gold **đang ghi dở**. Với tables có snapshot semantics dùng table commit; với external files thuần dùng **manifest/marker protocol** được tất cả consumers tôn trọng.

## 13. Định dạng lưu trữ: JSON/CSV, Parquet, ORC và table formats

| Format | Đặc điểm | Phù hợp |
|---|---|---|
**JSONL/NDJSON** | Mỗi dòng một JSON record; dễ append/debug, schema linh hoạt | Bronze event logs, replay |
**CSV** | Dễ xuất/nhập, nhưng mất thông tin kiểu, escaping phức tạp | Landing/trao đổi với hệ thống cũ |
**Avro** | Row-based binary với schema; hợp streaming | CDC/event exchange tùy engine |
**Parquet** | Columnar, compression + predicate/column pruning | Silver/Gold batch analytics, large scans |
**ORC** | Columnar, statistics/indexes tùy engine | Hive/EMR-style analytics |
**Paimon table** | Table format, snapshot/metadata/compaction/upsert | Managed lakehouse batch + streaming |
**Iceberg/Delta/Hudi** | Table formats với ACID/snapshot semantics theo engine | Chọn khi engine/catalog hỗ trợ, không giả định DLF mới nhận mọi format |

**Đừng nhầm `Parquet` là một "database transaction format"**. Parquet chỉ mô tả nội dung của **một data file**; bảng có hàng ngàn Parquet files cần **metadata/snapshot/commit protocol** để nhất quán khi update/delete.

### 13.1. Tại sao chọn columnar cho Silver/Gold?

Nếu bảng `orders` có 40 cột nhưng dashboard chỉ đọc `order_date, status, amount`, Parquet/ORC thường giúp engine chỉ đọc các cột cần thay vì parse toàn JSON. Compression, predicate pushdown và statistics giảm số bytes scan, nhưng hiệu quả phụ thuộc engine, row group, file size, data types và layout.

### 13.2. CSV/JSON cần schema registry/contract

Các lỗi thường gặp:

- CSV dùng dấu phẩy nhưng value chứa dấu phẩy và quote không đúng.
- Excel export biến mã số có leading zero thành số.
- JSON number vượt precision của double.
- Timezone ghi local time nhưng parser mặc định UTC.
- `null`, chuỗi rỗng và giá trị `"NULL"` bị đồng nhất.
- Hàng trăm JSON objects gộp vào một file không có line boundary.

Không cho chương trình tự suy schema khi nhập dữ liệu tài chính rồi publish ngay Gold; explicit schema và reject reporting quan trọng hơn tốc độ setup.

### 13.3. Compression và key-value trade-off

- JSONL có thể nén GZIP để tiết kiệm storage nhưng đọc từng records tùy tiện khó hơn Parquet.
- Parquet thường dùng Snappy/ZSTD theo engine; chọn codec mà **mọi consumer engines** hỗ trợ.
- Compression cao chưa chắc query nhanh nếu CPU giải nén tăng và file rất nhỏ.
- Đo **total query runtime + OSS requests + compute charges**, không chỉ kích thước nén.

## 14. Partitioning: lọc đúng, không chia quá nhỏ

Partition giúp engine **bỏ qua một phần dữ liệu** khi query chỉ cần một khoảng thời gian/miền. Trên external Parquet dataset:

```text
oss://shop-lake-test/silver/orders/v1/
  business_date=2026-11-27/part-00001.parquet
  business_date=2026-11-28/part-00001.parquet
  business_date=2026-11-29/part-00001.parquet
```

Query:

```sql
-- PSEUDO-SQL; chỉ partition prune khi engine nhận dạng partition columns.
SELECT COUNT(*)
FROM silver_orders
WHERE business_date BETWEEN DATE '2026-11-27' AND DATE '2026-11-29';
```

Nếu dữ liệu có 5 năm mà query chỉ 3 ngày, engine có thể quét một phần rất nhỏ. Nhưng hiệu quả không tự đến nếu table metadata không đăng ký partitions hoặc SQL lọc bằng function không pushdown được.

### 14.1. Chọn partition keys

| Key | Khi phù hợp | Rủi ro |
|---|---|---|
`ingest_date` | Bronze và checkpoint, thuận tiện replay | Event cũ đến trễ nằm ở partition hôm nay |
`event_date` | Clickstream/Silver time-series queries | Late events phải ghi lại partitions cũ |
`business_date` | Gold theo ngày kinh doanh | Phải chốt timezone và cutoff |
`region_code` | Phân tích theo vài region lớn | Thêm partition count, skew |
`tenant_id` | Một số tenant lớn có phân tách được chứng minh | Hàng triệu small partitions khi cardinality cao |
`order_id` | Thường **không** phù hợp làm folder partition | Quá nhiều partitions/files |

**Quy tắc không đánh đồng:** partition theo `ingest_date` không tự đáp ứng câu hỏi “doanh thu ngày hôm qua” nếu events đến trễ. Dataset có thể có **hai trục thời gian** với mục đích khác: ingestion audit và business reporting.

### 14.2. Công thức ước lượng số partitions

```text
Giả định:
  365 days × 20 regions × 4 channels
  = 29.200 logical partitions/năm.

Nếu mỗi partition mỗi ngày chỉ chứa 100 KB,
thì có rất nhiều tiny files + metadata cost.

Phương án:
  Partition theo day (365 partitions/năm)
  + dùng region/channel làm columns, sorting/clustering
  + dựa vào columnar statistics để prune.
```

Không có một "partition count limit" chung cho mọi OSS engine; giới hạn catalog/compute/storage optimization khác nhau. Chọn theo **data volume, query filters, update frequency, file size và engine support**.

### 14.3. Partition design với CDC primary-key table

Nếu dùng Paimon primary-key table phân vùng theo `order_date`, cần hiểu tính **ổn định** của partition key:

- Nếu `order_date` là **ngày tạo đơn bất biến**, có thể nằm trong composite primary key cùng `order_id` theo cấu hình phù hợp.
- Nếu partition key thay đổi theo event (ví dụ `status_update_date`), update có thể cần move row giữa partitions và gây duplicate/delete semantics phức tạp.
- Với dataset current-state có global `order_id` unique, không được giả định composite `(order_date, order_id)` tự cưỡng chế uniqueness toàn bộ ngày; cần contract và key strategy phù hợp.

Chọn partition strategy dựa trên semantics thực của table format/engine, không chỉ mong muốn thư mục dễ đọc.

## 15. Small-file problem, compaction và tối ưu query

Nhiều streaming tasks ghi dữ liệu vài KB mỗi giây có thể tạo **hàng chục nghìn objects nhỏ**. Chi phí không chỉ là storage bytes:

- Mỗi object làm tăng metadata/list/GET operations.
- Engine phải mở và lập lịch nhiều file tasks.
- Overhead TLS/network và lập kế hoạch query tăng.
- Compaction/rewrite có thể tạo historical snapshots/orphan files và tăng chi phí tạm thời.

### 15.1. Một ví dụ tính nhanh

```text
Dataset mỗi ngày: 100 GiB
Case A: file trung bình 128 KiB
  ≈ 819.200 files/ngày

Case B: file trung bình 256 MiB
  ≈ 400 files/ngày

Số object gần 2.048 lần khác nhau.
```

Đây là **số giả định** chỉ để thấy mức độ metadata/request overhead; file target size cần đo theo engine và workload. File quá lớn có thể giảm parallelism và tăng retry cost; không mặc định 256 MiB là chuẩn bất biến cho mọi định dạng.

### 15.2. Cách xử lý

1. Chọn batch/flush interval và writer parallelism để tránh 1 KB/file.
2. Bố trí partitions hợp lý để tránh chia nhỏ theo tenant/user quá mức.
3. Dùng **compaction** an toàn của engine/table format, tránh tự ghép files đang được snapshot tham chiếu.
4. Theo dõi count/size distribution, query planning time, bytes scanned và OSS request metrics.
5. Với DLF-managed Paimon, cấu hình **Storage Optimization** do DLF hỗ trợ thay vì xóa/sắp file thủ công.

**Không xóa một Parquet file bằng OSS console khi nó đang được Paimon snapshot tham chiếu.** Việc xóa bypass table metadata có thể làm query/time travel hỏng.

## 16. DLF mới và Apache Paimon: quản lý table khác với folder

Theo Alibaba Cloud **DLF 2.0** (tài liệu 2026), DLF là dịch vụ metadata, permissions và managed lakehouse storage. DLF tạo/giám sát **Paimon tables**, cung cấp **compaction, expired snapshot cleanup, expired partition cleanup và orphan file cleanup**; các engines được hỗ trợ có thể dùng chung catalog.

### 16.1. Hai loại Paimon table

| Loại | Khóa | Phù hợp | Cảnh báo |
|---|---|---|---|
**Append-only table** | Không có primary key | Logs, historical events, append batch/stream | Không dùng như current-state upsert nếu không thiết kế thêm |
**Primary-key table** | Primary key có contract | CDC upsert/delete, latest state, query theo key | Sequence/order, bucketing, compaction và visibility |

DLF quản lý table metadata và files. **Xóa Paimon table trong DLF có thể xóa cả dữ liệu vật lý** với retention/recycle window theo tài liệu. Trước bất kỳ thao tác DROP/DELETE phải hiểu **table is managed** và recovery semantics.

### 16.2. Ví dụ bảng Silver từ CDC bằng Flink SQL

Ví dụ **schema minh họa** cho Flink đã được cấu hình DLF catalog đúng:

```sql
-- Cú pháp Flink/Paimon minh họa sau khi catalog đã được liên kết DLF.
CREATE TABLE silver_orders_current (
    order_date STRING,
    order_id BIGINT,
    status STRING,
    amount_vnd DECIMAL(18, 2),
    source_sequence BIGINT,
    ingested_at TIMESTAMP(3),
    PRIMARY KEY (order_date, order_id) NOT ENFORCED
) PARTITIONED BY (order_date)
WITH (
    'merge-engine' = 'deduplicate',
    'sequence.field' = 'source_sequence'
);
```

**Điều kiện quan trọng:** bảng này chỉ hợp nếu `order_date` là partition key **ổn định** và dữ liệu nguồn có sequence **BIGINT so sánh đúng thứ tự thay đổi**. GTID/binlog position dạng opaque string không tự tương đương BIGINT sequence; cần adapter/order contract phù hợp. Tên thuộc tính và visibility phải kiểm tra theo **Paimon/Flink/DLF version**; không phải command SQL chạy độc lập khi chưa tạo catalog/permissions.

### 16.3. Postpone bucket và tính nhìn thấy dữ liệu

Tài liệu DLF 2.0 mô tả **Postpone Bucket mode** là lựa chọn mặc định ở nhiều primary-key tables, nhằm tối ưu phân phối buckets. Nhưng **newly written data có thể chưa nhìn thấy cho tới khi compaction hoàn tất** trong mode này. Điều đó quan trọng với yêu cầu freshness gần realtime.

Đừng đánh đồng “Flink đã write success” với “mọi query engine đã thấy dòng mới ngay”. Nếu SLO cần read-after-write/streaming visibility tức thời, đánh giá **fixed bucket**, deletion vectors và các điều kiện cấu hình/version theo tài liệu DLF; đo end-to-end **source event → Silver query visible** chứ không chỉ job checkpoint latency.

### 16.4. Các merge engines và upsert

| Engine | Ý nghĩa khái quát |
|---|---|
`deduplicate` | Giữ bản phù hợp thứ tự mới nhất cho cùng primary key |
`partial-update` | Merge các trường cập nhật từng phần theo cấu hình |
`aggregation` | Merge bằng aggregate functions trên từng key |
`first-row` | Giữ record đầu, có hạn chế với delete/updates |

Với CDC, sử dụng `sequence.field` để chống out-of-order khi dữ liệu cung cấp sequence hợp lệ. **Không kết luận mọi record PAID đến sau đều mới hơn** nếu job repartition, retry hoặc backfill làm thứ tự arrival đảo. Khi dữ liệu cần correctness cao, test đủ create/update/delete, duplicate, replay và late events.

### 16.5. Storage optimization và retention

- **Compaction:** gộp small files, cân bằng hiệu suất đọc/ghi.
- **Snapshot expiration:** bỏ snapshots vượt chính sách giữ lịch sử.
- **Partition expiration:** xóa dữ liệu quá hạn theo partition/lifecycle có điều kiện.
- **Orphan cleanup:** dọn files không còn được snapshot/table tham chiếu.

Storage optimization có **chi phí compute riêng** và ảnh hưởng data visibility/latency theo mode. Xóa snapshot quá sớm làm **time travel/rollback** không đủ lịch sử; giữ snapshots quá lâu làm storage cost phình to. Không dùng OSS lifecycle rule trực tiếp xóa các file bên trong **DLF-managed Paimon table** để “tiết kiệm chi phí” ngoài DLF optimization.

### 16.6. DLF-Legacy không đồng nhất DLF 2.0

DLF-Legacy/DLF 1.0 cho phép metadata dạng **catalog → database → table** với data locations trên OSS và các format như CSV, JSON, Avro, Parquet và ORC. Mô hình phù hợp hệ thống Hive/EMR/MaxCompute sẵn có, nhưng **không đồng nghĩa** một table metadata external Parquet nhận mọi đặc tính ACID/upsert/time travel như Paimon.

Khi tài liệu/console có cả hai phiên bản:

1. Chốt sản phẩm/edition và tính khả dụng trong region.
2. Chọn table format, engine readers/writers, metadata catalog tương thích.
3. Kiểm storage ownership: managed hay external.
4. Kiểm quyền trên DLF/RAM/OSS và chính sách retention trước migration.
5. Lập migration plan với data contract và test query results, không chỉ copy files.

## 17. Metadata catalog, discovery và data ownership

Một data lake không có catalog trở thành **data swamp**: có file nhưng không biết dữ liệu gì, ai sở hữu, schema nào hay quyền truy cập ra sao. Metadata cần trả lời ít nhất:

| Metadata | Ví dụ | Mục đích |
|---|---|---|
Dataset identity | `commerce.silver_orders_current` | Tên duy nhất cho consumer |
Owner | Data Platform Team / Commerce Domain | Người nhận alert và phê duyệt thay đổi |
Physical storage | Managed Paimon table hoặc OSS URI external | Biết ai quản lý lifecycle |
Schema/version | `order_id BIGINT`, `amount DECIMAL`, v3 | Parse và compatibility |
Partition/grain | `order_date`, một row/order | Query planning/joins |
Classification | Restricted/PII/internal/public | IAM và masking |
Freshness SLO | Source → Silver trong 15 phút | Observability |
Quality contract | Unique order_id, non-null, status enum | Chặn publish lỗi |
Retention | Raw 90 ngày, Gold theo policy | Lifecycle, compliance |
Lineage | RDS orders → Bronze CDC → Silver → Gold | Root-cause |
Business definition | Net revenue excludes refunds | Tránh mâu thuẫn KPI |
Change approval | Version/owner/rollback | Governance |

### 17.1. DLF catalog quản lý lớp nào?

DLF recommended có **catalog**, **databases**, **tables**, **data permissions** và **storage optimization**. Catalog là điểm chung để Flink/Spark/engines được hỗ trợ chia sẻ metadata lakehouse, không cần mỗi engine dựng một Hive Metastore độc lập.

```mermaid
flowchart TB
    DLF["DLF Catalog: commerce_analytics"]
    DB1["Database: silver"]
    DB2["Database: gold"]
    T1["Paimon: orders_current"]
    T2["Paimon: orders_history"]
    T3["Paimon: daily_revenue"]
    S["DLF-managed storage / OSS"]
    FL["Flink CDC/stream"]
    SP["EMR Serverless Spark"]
    BI["Supported SQL/BI engines"]
    DLF --> DB1 --> T1
    DB1 --> T2
    DLF --> DB2 --> T3
    T1 --> S
    T2 --> S
    T3 --> S
    FL --> DLF
    SP --> DLF
    BI --> DLF
```

**Tên catalog/database là ví dụ**. Tài liệu DLF 2.0 yêu cầu kích hoạt dịch vụ/ủy quyền trong region trước khi tạo catalog. Cần kiểm tra **catalog metadata redundancy (LRS/ZRS), storage class, quyền người dùng và danh sách integrated engines**, không suy ra tài khoản có thể gọi bất kỳ Spark/Flink engine trong mọi region.

### 17.2. DLF API permissions và DLF data permissions là hai lớp

Tài liệu DLF năm 2026 mô tả:

1. **RAM API permissions:** cho phép principal gọi DLF API (quản lý/list/alter tùy scope).
2. **DLF data permissions:** cho phép principal đọc/ghi/modify **catalog, database hoặc table data** theo DLF governance.

Một RAM user có quyền xem DLF console/API chưa chắc có quyền SELECT mọi bảng; ngược lại, chỉ được grant Data Reader mà không có API permission thích hợp có thể vẫn không dùng được engine/API. Phân chia role:

| Nhóm | DLF data permission | API/cloud permissions |
|---|---|---|
Ingestion worker | Write vào dataset được giao | OSS source, Flink/DataWorks và DLF cần thiết |
Silver engineer | Read Bronze, write Silver | Engine execute và catalog access |
Gold publisher | Read approved Silver, write Gold | Data pipeline job + DLF rights |
Finance analyst | Read Gold finance, không đọc raw PII | SQL/query engine + DLF reader |
Security/governance | Grant/revoke metadata/data permissions | RAM/ActionTrail/KMS theo nhiệm vụ |
Service admin | Quản trị catalogs/engine integration | Không mặc định có quyền export PII |

**Quan trọng:** DLF data permissions chỉ có thể kiểm soát các đường truy cập được **integrated engines** thực thi. Một principal vẫn có quyền `oss:GetObject` trực tiếp trên raw/managed object path có thể **bypass lớp quyền bảng**. Vì vậy **OSS bucket policies và RAM grants phải bổ sung DLF**, không được mở toàn bucket cho mọi data consumer.

### 17.3. Data discovery và lineage

Metadata đúng vẫn chưa đủ nếu không biết nguồn:

```text
RDS shop.orders (transaction source)
  -> Flink CDC job orders-cdc-v3
  -> OSS bronze.orders_events
  -> Silver Paimon orders_current
  -> Gold Paimon fact_paid_orders_daily
  -> BI dashboard finance-daily-v2
```

Lineage cần ghi **dataset + version + job run/checkpoint + transform code revision**, không chỉ sơ đồ tĩnh. Khi một KPI tăng bất thường, có thể tìm nhanh lần đầu xuất hiện sai ở source, parsing, dedup hay business aggregation.

## 18. Orchestration, publish protocol và backfill an toàn

### 18.1. Một batch pipeline không chỉ có ba bước ETL

```mermaid
flowchart LR
    T["Trigger theo lịch/sự kiện"]
    I["Extract source / checkpoint"]
    W["Write landing/staging"]
    V["Validate count/checksum/schema"]
    PUB["Publish Bronze manifest/commit"]
    S["Transform Silver + quality gate"]
    G["Publish Gold snapshot/table"]
    M["Update lineage + freshness metrics"]
    T --> I --> W --> V --> PUB --> S --> G --> M
```

Với DataWorks, lập **dependency DAG** để Gold chỉ chạy khi Silver đã thành công. Tách **job success** và **data quality success**: một job Spark kết thúc exit code 0 vẫn có thể ghi 0 rows do WHERE/filter sai.

### 18.2. Idempotent retries

Một job có thể bị chạy lại sau timeout, controller restart hoặc operator backfill. Để retry không làm nhân đôi dữ liệu:

- Batch ID và input checkpoint phải xác định duy nhất.
- Đường staging dùng **run_id**, tránh overwrite object đã publish trừ khi có protocol.
- Bronze append phải dedup theo **event_id/source_sequence** tại Silver.
- Gold aggregate overwrite/merge **đúng partition + snapshot**, không cộng lại cùng một batch hai lần.
- Cần lưu trạng thái `PENDING/RUNNING/COMMITTED/FAILED` trong hệ thống điều phối/manifest.
- Data consumer chỉ đọc **committed version** (Paimon snapshot hoặc externally agreed manifest).

```text
Run job-20261129-001:
  inputs   = source_checkpoint_A..B
  outputs  = staging/job-20261129-001/*.parquet
  validate = accepted_count, rejected_count, schema version
  commit   = publish manifest/snapshot atomically by protocol
  status   = COMMITTED

Retry cùng run_id:
  Không publish doanh thu lần thứ hai.
```

**Không coi object copy+delete hàng loạt là atomic rename.** Khi table format có commit/snapshot semantics, để writer/engine quản lý transaction table. Khi dùng files thuần, tạo manifest với quy tắc readers bỏ qua run chưa commit; cần xét concurrency và race nếu hai writers publish cùng một partition.

### 18.3. Backfill dữ liệu quá khứ

Tình huống: parser Silver đã làm tròn tiền sai trong 30 ngày. Backfill đúng không phải xóa Gold rồi chạy lại ngẫu nhiên:

1. Xác định phạm vi ngày, datasets và affected downstream consumers.
2. Giữ bản Gold snapshot/backup phù hợp trước khi sửa.
3. Chốt code transform version mới; chạy từ **Bronze immutable**.
4. Tạo output staging/snapshot mới, reconcile counts và amount.
5. Publish partition/table version có tính nguyên tử theo engine.
6. Thông báo downstream cache/dashboard/exports, invalidation nếu cần.
7. Ghi audit backfill ID, owner, reason và before/after checks.

Nếu dữ liệu raw đã hết retention, backfill có thể **không thực hiện được** nếu không còn source snapshot/binlog. Retention của Bronze là quyết định **recoverability**, không chỉ storage cost.

### 18.4. Watermark và late arrivals

Một pipeline event-time thường cần chấp nhận lateness, ví dụ Gold ngày D có thể nhận điều chỉnh trong D+3 ngày. Nhưng nếu sự kiện refund đến D+30, phải có policy **late corrections** và audit; không bỏ event chỉ vì window đã đóng. Tùy sản phẩm, có thể cập nhật bảng Delta/Paimon, rebuild partition cũ hoặc publish adjustment table.

## 19. Schema evolution và dữ liệu hợp đồng giữa các nhóm

### 19.1. Tương thích thay đổi schema

| Thay đổi | Rủi ro | Cách xử lý |
|---|---|---|
Thêm nullable field | Consumer cũ có thể không quan tâm | Backward-compatible nếu reader hỗ trợ |
Đổi `INT` → `BIGINT` | Thường widening nhưng tùy engine/table format | Test serialization/readers |
Đổi `DECIMAL(18,2)` → `DOUBLE` | Mất precision tài chính | Không thay tùy tiện |
Rename cột | Query BI/SQL cũ fail | Add column + deprecate/migrate |
Xóa cột | Consumer cũ không chạy | Version major mới, thông báo |
Thay timezone | KPI theo ngày đổi | Contract + backfill + reconciliation |
Thay CDC event op semantics | Deletes/upserts sai | Replay fixtures + version parser |
Thay primary key/partition key | Table identity/snapshot khác | Migration strategy riêng |

Không chỉ nhìn schema protobuf/JSON mà phải xem **semantic compatibility**: một trường `amount` giữ kiểu DECIMAL nhưng chuyển từ gross sang net cũng là breaking change.

### 19.2. Data contracts nên version ở đâu?

```text
Dataset logical name: commerce.silver_orders_current
Contract version: 2.1
Schema hash: <schema-hash>
Primary/business key: order_id
Event-time semantics: source committed time, UTC
Freshness SLO: 15m
Nullability/quality: order_id required, amount non-negative
Owner: commerce-data
Backward compatibility: additive nullable columns
Deprecation policy: 30 days notice
```

Gắn contract version vào **catalog metadata** và **job/manifest metadata**, không cố đưa secret hoặc PII vào tên dataset. Với Paimon table schema changes, xem khả năng evolution của engine, old snapshots và all consumers trước migration.

### 19.3. Test nên dùng fixtures và golden datasets

Trong CI cho pipeline transforms:

- Một event insert → update → delete cùng order.
- Duplicate insert với cùng event ID.
- Out-of-order update có source version thấp hơn.
- Decimal amount lớn, null, invalid currency.
- Timestamp sát ranh giới UTC/local date, DST nếu có vùng liên quan.
- Late event D-5 và backfill corrected data.
- Schema thêm optional field và rename field có kiểm soát.
- PII field xuất hiện ngoài expected columns.

Một unit test chỉ kiểm row count có thể bỏ sót việc **đếm doanh thu hoàn tiền sai**, nên cần **business invariant tests**.

## 20. Bảo mật: RAM, OSS bucket policies, DLF và KMS

### 20.1. Tách quyền theo ba mặt phẳng

| Mặt phẳng | Kiểm soát | Ví dụ |
|---|---|---|
Storage/object | OSS RAM policy, bucket policy, encryption, access logs | Ingest chỉ PutObject vào `landing/orders/*` |
Catalog/data | DLF API + DLF table/database permissions | Finance chỉ đọc Gold revenue |
Compute/operations | DataWorks/EMR/Flink roles, service-linked roles, execution identities | Job Silver đọc Bronze và ghi Silver |

Một workflow có thể cần đồng thời **compute execute permissions**, **DLF catalog/table permissions**, và **OSS path-level permissions** theo integration. Khi thiếu quyền, không mở `oss:*` và `dlf:*` trên `*` để chữa mọi lỗi; xem identity thực sự gọi API và error code.

### 20.2. Ví dụ RAM policy scoped cho ingest external Bronze

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["oss:PutObject"],
      "Resource": [
        "acs:oss:*:*:shop-lake-test/landing/shop/orders/*"
      ]
    },
    {
      "Effect": "Allow",
      "Action": ["oss:GetObject"],
      "Resource": [
        "acs:oss:*:*:shop-lake-test/landing/shop/orders/*"
      ]
    }
  ]
}
```

Đây là **policy minh họa** để thấy phạm vi, không phải quyền đầy đủ của DataWorks/Multipart Upload. Nếu job cần `ListObjects`, MultipartUpload, encryption KMS, tagging hoặc các thao tác khác, phải xác định action/resource scope theo OSS connector. Không cấp `oss:DeleteObject` khi chỉ cần append.

### 20.3. Lớp DLF không được bỏ qua bucket-level isolation

- **DLF Data Reader** không mặc định đồng nghĩa có quyền `oss:GetObject` trực tiếp qua arbitrary SDK.
- Principal có `oss:GetObject` trên toàn bucket có thể đọc file raw **ngoài đường query/catalog**, gây bypass masking/row filters.
- Do đó raw/PII và managed tables cần **bucket/OSS role isolation**, giới hạn writer/reader đúng paths/identities.
- Những external engines chưa tích hợp enforcement DLF có thể không tôn trọng table-level permissions; kiểm engine integration cụ thể.
- Không dùng **admin role** hoặc `AliyunDLFFullAccess` cho dashboard/BI user chỉ cần SELECT một Gold table.

### 20.4. Encryption at rest và in transit

OSS hỗ trợ **SSE-OSS** hoặc **SSE-KMS**; SSE-KMS sử dụng KMS key với quyền được cấp, có chi phí và quản lý key lifecycle. Bật HTTPS/TLS cho access endpoints và private network paths phù hợp.

| Quyết định | Lựa chọn | Rủi ro phải quản lý |
|---|---|---|
Bucket encryption | SSE-OSS | Đơn giản, key do OSS quản lý |
Bucket encryption | SSE-KMS + key được duyệt | Quyền encrypt/decrypt, key disabled/deletion, audit/cost |
Client-side encryption | App tự mã hóa trước upload | Key custody, khả năng engine đọc Parquet/columnar |
Transit | HTTPS/TLS, trust CA | Tránh downgrade/disable cert verify |
Metadata sensitivity | Không chứa PII trong object key/tags | OSS logs/inventory có thể hiện metadata |

**SSE-KMS không tự ngăn người được cấp `GetObject` và decrypt quyền phù hợp đọc dữ liệu.** Encryption at rest là một lớp phòng vệ, không thay row/column permissions, masking hay chính sách truy cập theo mục đích.

### 20.5. Dữ liệu cá nhân và quyền xóa

Raw logs có thể chứa email, IP, phone, access tokens hoặc user content. Thiết kế:

1. **Phân loại** dataset và columns trước ingestion.
2. **Data minimization:** không đưa secret/PII không cần thiết vào raw.
3. Tokenize/pseudonymize Silver với mapping vault có quyền riêng.
4. DLF/engine permissions cho Gold chỉ những cột đã duyệt.
5. Data deletion request phải truy vết **Bronze, Silver, Gold, snapshots, caches, exported artifacts**, không chỉ source database.
6. Định nghĩa thời gian lưu/backup retention hợp lệ theo pháp luật và chính sách tổ chức.

**Không coi “raw immutable” là lý do hợp pháp để giữ PII vĩnh viễn.** Tính reproducibility cần được thiết kế trong giới hạn retention và compliance.

## 21. VPC, region và đường mạng từ compute tới OSS

Một pipeline có thể đúng SQL nhưng vẫn timeout hoặc rất đắt nếu các dịch vụ không cùng region/network.

| Thành phần | Vị trí gợi ý | Kiểm tra |
|---|---|---|
RDS source | Private VPC endpoint cùng region | Whitelist/security group, CDC permissions, latency |
OSS bucket | Region gần compute/DLF và theo residency | Internal endpoint hỗ trợ, encryption, storage class |
DLF catalog | Region được hỗ trợ và liên kết compute | Catalog/region activation, LRS/ZRS |
Flink/Spark workers | VPC/vSwitch vùng được hỗ trợ | Access OSS/DLF/RDS, egress/NAT |
DataWorks resources | Resource group/network đã cấu hình | Data source connectivity, throughput |
Serving engine | Region/zone gần workload truy vấn | Query cost, p99, permissions |

### 21.1. Cùng region vẫn cần quyền

MaxCompute + DLF + OSS lakehouse integration ở tài liệu **21/09/2026** giới hạn một số region và yêu cầu **MaxCompute, DLF, OSS cùng region**, đồng thời cần cấp quyền liên dịch vụ. **Cùng VPC/region không tự động cấp DLF hoặc OSS API rights**.

### 21.2. Cross-region và cross-account

Nếu quy định yêu cầu DR hoặc tổ chức có multi-account:

- Xem OSS cross-region replication hoặc export pipeline theo tính năng hỗ trợ.
- Lập kế hoạch KMS key và secret management cho region đích.
- Đồng bộ catalog/permissions/policies; object replication **không tự tạo lại mọi DLF table metadata** hoặc downstream indexes.
- Đo bandwidth/replication lag, RPO/RTO và chi phí egress.
- Xem data residency/sovereignty và quy tắc xóa dữ liệu ở cả bản sao.

### 21.3. Endpoint và TLS

Không hardcode IP của OSS hay RDS và không tắt TLS verification khi gặp lỗi chứng chỉ. Với OSS SDK/connector, chọn **endpoint đúng region/internal endpoint** theo tài liệu. Traffic path thực tế phụ thuộc nơi engine chạy; một endpoint internal dùng được từ ECS/VPC không có nghĩa mọi máy developer ngoài cloud truy cập được.

## 22. Data observability: bảo vệ độ tươi, chất lượng và nguồn gốc

### 22.1. Các thước đo tối thiểu

| Metric | Scope | Trả lời |
|---|---|---|
Source-to-Bronze lag | Ingestion pipeline | Event bị chậm ở nguồn hay connector? |
Bronze-to-Silver lag | Transform/checkpoint | Silver đã cập nhật đến source offset nào? |
Silver-to-Gold lag | Aggregation/publish | Dashboard dùng dữ liệu tới mốc nào? |
Ingested/accepted/rejected row counts | Dataset/run | Có mất records hoặc schema drift không? |
Duplicate rate | Event IDs / business keys | CDC retry hoặc replay làm tăng rows? |
Partition size & small-file count | Table/OSS prefix | Có quá nhiều objects nhỏ? |
Snapshot age & compaction backlog | Paimon/DLF optimization | Query latency/time travel/visibility |
OSS storage by layer/class | OSS inventory/cost | Chi phí theo source/retention |
Unauthorized access attempts | RAM/DLF/ActionTrail/OSS audit | Có cố đọc raw ngoài quyền? |
Query bytes scanned, p95/p99 | Engine/BI | Partition prune/columnar có hiệu quả? |
Data contract changes | Catalog/schema registry | Downstream cần đổi code không? |
Reconciliation variance | Gold vs source records | KPI có đúng số liệu không? |

### 22.2. Freshness SLO và event visibility

Giả sử doanh nghiệp yêu cầu **đơn vừa thanh toán xuất hiện trong dashboard trong vòng 15 phút**. Đo:

```text
T_event    = source transaction commit timestamp (UTC)
T_bronze   = Bronze commit/manifest visible
T_silver   = Silver table query sees updated order
T_gold     = Gold table/dashboard query sees corrected metric

End-to-end freshness = T_gold - T_event
SLO target example: p99 <= 15 minutes
```

**Một job Flink checkpoint “success” không đủ chứng minh Silver query có dữ liệu mới**, nhất là với Paimon Postpone Bucket/compaction modes. Đo **bằng query hoặc table snapshot visibility** tại consumer và timestamp/sequence đáng tin cậy.

### 22.3. Data quality incident severity

| Mức | Ví dụ | Phản ứng |
|---|---|---|
Sev-1 | Gold finance tính doanh thu gấp đôi, PII lộ | Stop publish/access, incident response |
Sev-2 | Silver CDC lag nhiều giờ, dashboard stale | Alert, fallback previous good snapshot |
Sev-3 | 1% records không hợp lệ đã quarantine, KPI chưa ảnh hưởng | Data owner review, fix mapping |
Sev-4 | Metadata description thiếu nhưng dữ liệu đúng | Backlog governance |

Đây là **minh họa phân loại nội bộ**, không phải tiêu chuẩn Alibaba Cloud. Đừng tự publish batch khi count reconciliation vượt ngưỡng quan trọng chỉ vì workflow không báo lỗi.

### 22.4. Dashboard chất lượng đề xuất

Một bảng giám sát nên liên kết:

- Pipeline ID, latest successful run, source watermark/checkpoint.
- Bronze files/bytes/manifest state, records in/out/quarantine.
- Silver current snapshot, compact backlog, failed commits.
- Gold SLO, business counts/sums, freshness timestamp.
- OSS request cost, compute CU/job minutes, storage by layer.
- Owner/incident runbook/alert recipients.

**Không hiển thị raw PII trong alert/email**; sử dụng dataset ID, record count, request ID và security-approved links.

## 23. Lifecycle, storage classes và phục hồi dữ liệu

OSS hỗ trợ **Standard, Infrequent Access, Archive, Cold Archive và Deep Cold Archive**, mỗi loại có latency/truy xuất/minimum duration cost khác. DLF-managed Paimon table cũng có chiến lược storage optimization/partition lifecycle của riêng nó.

### 23.1. Retention policy mẫu theo lớp

| Lớp | Retention giả định | Storage class ứng viên | Rủi ro cần đánh giá |
|---|---|---|---|
Landing | 7 ngày sau validate | Standard | Xóa quá sớm trước retry |
Bronze raw | 90 ngày | Standard → IA theo access pattern | Backfill quá 90 ngày không thể replay |
Quarantine | 14 ngày sau triage | Standard | PII/errors cần xử lý nhanh |
Silver tables | 365 ngày hoặc theo policy | DLF-managed + Standard/IA phù hợp | Snapshots, time travel, orphan cleanup |
Gold serving | 2–3 năm theo yêu cầu | Hot/cold phân tầng | Dashboard query archive bị chậm/restore |
Backup/DR | Theo RPO/RTO, compliance | Versioning/replication thích hợp | Bản sao cũng phải xóa PII theo policy |

**Đây không phải retention chuẩn mặc định**. Tùy quốc gia/ngành và chủ sở hữu dữ liệu, thời gian lưu có thể phải ngắn/dài hơn. Không đặt OSS lifecycle 30 ngày lên một Paimon managed data prefix rồi vô tình xóa files còn được snapshot tham chiếu.

### 23.2. OSS lifecycle rules không tức thời

Tài liệu OSS **21/10/2026** nêu lifecycle rule có thể được nạp trong vòng khoảng **24 giờ**, thực thi theo lịch cố định, với filters theo **prefix/tag/object size**. Không dùng lifecycle làm cơ chế dừng quyền truy cập ngay thời điểm hết hạn pháp lý hoặc khóa đăng nhập; đó cần deletion/access revocation logic tương ứng.

Với external Bronze:

```text
Rule A:
  Prefix = bronze/shop/orders/
  Transition to IA after <policy-specific-days>
  Expire after <approved-retention-days>

Rule B:
  Prefix = quarantine/
  Expire after <approved-short-retention>
```

Không copy giá trị policy example vào console khi chưa xem **minimum storage duration**, storage-class transition fees, retrieval performance và replication/versioning interactions.

### 23.3. Archive không dùng như hot query tier

Archive/Cold/Deep Cold có **retrieval/restore latency và fees**; engine phân tích có thể không quét trực tiếp như Standard. Nếu job Gold cần đọc Bronze cũ hàng ngày, chuyển nó sang Deep Cold quá sớm có thể làm backfill rất chậm/tốn. Phân tích **tần suất truy vấn ngược** rồi mới đặt tiering rules.

### 23.4. Versioning và snapshots là hai cơ chế khác nhau

- **OSS versioning** giữ historical object versions khi overwrite/delete ở bucket được bật. Nó tạo thêm storage charges và cần lifecycle dọn phiên bản cũ.
- **Paimon table snapshots** quản lý một **phiên bản logic của bảng**, tham chiếu tập data files, có retention/time travel theo table format.
- **Backup/DR** phải xét cả catalog metadata và data files, KMS keys, bucket policies và khả năng restore.

Một object version cũ còn tồn tại **không đảm bảo** đủ metadata để khôi phục nguyên bảng tại thời điểm trước đó. Ngược lại, Paimon snapshot tồn tại mà file đã bị OSS lifecycle xóa ngoài table protocol thì restore/query có thể lỗi.

### 23.5. DLF storage accounting

Theo DLF 2.0, storage overview có thể bao gồm **active data + historical snapshots + orphan files + multipart upload fragments**, trong khi bảng partition list chỉ cho thấy active referenced files. Vì vậy:

```text
DLF storage overview: 100 GB
Sum of active partition sizes: 60 GB

40 GB khác biệt có thể từ:
  historical snapshots,
  orphan files,
  incomplete multipart upload fragments.
```

Không gọi 40 GB đó là "dữ liệu bị thất thoát" hoặc xóa ngẫu nhiên qua OSS console. Phân loại theo DLF Storage Optimization, snapshot retention, orphan cleanup và multipart lifecycle, rồi xác minh có consumer/time-travel cần dữ liệu đó hay không.

## 24. Cost model: dung lượng, compute, requests và governance

Một data lake có thể chứa petabytes mà không cần giữ cluster compute 24/7, nhưng tổng phí **không chỉ là dung lượng OSS**.

| Nhóm chi phí | Thành phần | Cách tối ưu |
|---|---|---|
OSS storage | Standard/IA/Archive, LRS/ZRS, historical versions | Lifecycle theo lớp/owner và access pattern |
OSS requests | PUT/GET/LIST, multipart, query planning mở file | File sizing, compaction và partition pruning |
Transfer | Internet/cross-region/đường network có phí | Cùng region, internal endpoint khi phù hợp |
KMS | Encryption/key/API use theo gói | Scope keys, dự toán theo storage/requests |
DLF | Metadata/managed storage và optimization jobs theo pricing | Giảm small files, hợp lý snapshot retention |
Flink/Spark | CUs/vCPU/RAM, job runtime, checkpoints | Incremental pipeline, autoscale, resource quotas |
DataWorks | Integration/orchestration/resource group | Batch frequency, tránh full extract |
RDS source | Read queries/CDC, binlog retention, IO | Dùng CDC/checkpoints, offload snapshot có kiểm soát |
SQL serving | MaxCompute/Hologres/AnalyticDB compute/storage | Materialize Gold đúng grain, query budget |
Logs/monitoring | Data quality metrics, SLS retention | Sampling/retention và không lộ PII |
Data governance | Audit, lineage, privacy processing | Tự động kiểm schema/quality, giảm incident cost |

### 24.1. Ví dụ dự toán storage khái niệm

Giả sử mỗi ngày doanh nghiệp ingest:

```text
Bronze compressed objects:  200 GiB/ngày
Retention Bronze:            90 ngày
  Bronze steady state ≈ 200 × 90
                     = 18.000 GiB ≈ 17,58 TiB

Silver canonical data:       40 GiB/ngày
Retention Silver:           365 ngày
  Silver data base ≈ 40 × 365
                   = 14.600 GiB ≈ 14,26 TiB

Gold curated:                 5 GiB/ngày
Retention Gold:             365 ngày
  Gold data base ≈ 5 × 365
                 = 1.825 GiB ≈ 1,78 TiB

Data active estimate ≈ 17,58 + 14,26 + 1,78
                     ≈ 33,62 TiB
```

Số liệu **giả định**, không gồm snapshot history, compaction orphan files, metadata, landing/quarantine, backups, multipart fragments, versioning hoặc growth. Đây **không phải bill dự đoán**; từng phần có storage class và đơn giá riêng theo region/gói, compute và OSS requests/traffic.

### 24.2. Chi phí small files so với columnar

Nếu 100 GiB/ngày nằm trong 800.000 files nhỏ, engine phải scan/list/open lượng object rất lớn. Gộp theo partition và compaction thành ~400 files vài trăm MiB có thể giảm requests/scheduling overhead và query latency. Nhưng **compaction cũng dùng compute và ghi objects mới**, có thể làm storage tạm tăng trước khi cleanup snapshot cũ.

### 24.3. Bài toán “rẻ nhất” có thể tăng rủi ro

- Chuyển Bronze sang Deep Cold ngay khi báo cáo mới chạy lần đầu → backfill thường xuyên bị restore delay và phí phát sinh.
- Giữ raw vô hạn cho an tâm → vi phạm data minimization và chi phí tăng.
- Chọn row JSON cho mọi Gold query → scan bytes/parse CPU tăng.
- Tạo partitions theo từng tenant/user → small files/cost catalog tăng.
- Tắt optimization để tiết kiệm CU → snapshot bloat, query chậm và hot storage phình.
- Chỉ tính OSS bill, bỏ qua Flink/Spark streaming compute 24/7 và RDS impact.

Tối ưu hợp lý là **cost per governed, queryable data product** với chất lượng/freshness đạt SLO, không đơn thuần giảm giá mỗi GiB.

## 25. Runbook xử lý sự cố data lake và chất lượng dữ liệu

### 25.1. Bảng triệu chứng và nguyên nhân

| Triệu chứng | Khả năng nguyên nhân | Điều tra ưu tiên |
|---|---|---|
Đã upload OSS nhưng query không thấy data | Manifest chưa committed, metadata partition chưa cập nhật, Paimon snapshot chưa visible | Source object → staging → manifest/table commit |
Flink CDC running nhưng Silver không thay đổi | Binlog lag, checkpoint fail, DLF Paimon postpone-bucket compaction lag | Source offset, job checkpoint, table visibility |
Gold daily revenue tăng gấp đôi | Duplicate CDC hoặc join 1:N, job retry append lần hai | Business key/grain, event ID, run_id, source reconcile |
Gold nhỏ hơn RDS | Reject rows, late events, missing partitions, incorrect filters | Accepted/rejected counts, CDC checkpoint và window |
Parquet query thiếu cột mới | Schema evolution/catalog refresh không tương thích | Catalog schema, file schema, reader version |
Partition scan quá nhiều | Filter không prune, partition quá nhỏ, metadata missing | EXPLAIN/scan bytes, partition layout |
SQL query chậm khi file count tăng | Small files, compaction backlog | File size histogram, DLF optimization |
DLF query AccessDenied | DLF data grant hoặc RAM API permission thiếu | User/role, catalog/table grants, engine integration |
OSS GetObject AccessDenied | Bucket policy, RAM resource ARN, KMS permission | Identify principal/operation, OSS/KMS audit |
Một role đọc được raw PII dù DLF table deny | Có quyền OSS trực tiếp bypass DLF | Thu hẹp bucket policy/OSS RAM permissions |
Storage overview cao hơn partition sum | Snapshots/orphans/multipart fragments | DLF storage overview, cleanup policies |
Table bị DROP nhầm | Managed Paimon deletion semantics | DLF recycle/retention/restore, backup |
Raw historical read fail sau lifecycle | Object đã chuyển archive hoặc expired | OSS versioning/lifecycle/retrieval |
Query kết quả lệch timezone | UTC vs business date mapping | Transform contract và time-zone tests |
Late refund không ảnh hưởng Gold | Đóng window quá sớm, thiếu backfill/upsert | Watermark, correction table, Gold policy |
DataWorks job fail kết nối RDS | VPC/whitelist/role/endpoint | Network, source credential, resource group |
Cost tăng sau load surge | Flink CUs, DLF optimization, PUT/LIST, version history | Billing by service + workload metrics |
Region khác không thấy catalog | DLF region activation/integration | Region, catalog link, compute engine permission |

### 25.2. Trình tự điều tra khi BI báo số liệu sai

```mermaid
flowchart TD
    A["BI Gold KPI sai hoặc stale"]
    B{"Gold có đúng snapshot/run_id đã publish?"}
    C["Kiểm dashboard cache/Gold commit"]
    D{"Gold transform & grain đúng?"}
    E["Kiểm joins, status/refunds, timezone"]
    F{"Silver counts/versions đạt quality?"}
    G["Kiểm CDC merge, dedup, schema, rejects"]
    H{"Bronze đầy đủ theo source watermark?"}
    I["Kiểm ingestion, manifest, source CDC lag"]
    J["Đối chiếu RDS source và audit trail"]
    A --> B
    B -- "Không" --> C
    B -- "Có" --> D
    D -- "Không" --> E
    D -- "Có" --> F
    F -- "Không" --> G
    F -- "Có" --> H
    H -- "Không" --> I
    H -- "Có" --> J
```

**Không sửa Gold bằng một SQL UPDATE thủ công** khi chưa xác định lỗi ở layer nào; một job incremental hoặc backfill sau đó có thể ghi đè sửa chữa và khiến kết quả càng không nhất quán.

### 25.3. Runbook khi DLF-managed Paimon table có lỗi

1. Dừng **writers gây lỗi** có kiểm soát, ghi checkpoint, job IDs và table snapshot ID.
2. Xác định table state, visibility lag và errors từ Flink/Spark/engine trước khi chạy cleanup.
3. Phân biệt **commit failure** (chưa có snapshot) với **query visibility delay** do Postpone Bucket/optimization.
4. Kiểm schema/primary key/partition semantics và DLF permissions.
5. Xem storage optimization/snapshot retention, không xóa data files bằng OSS console.
6. Nếu cần restore/replay, dùng snapshots/recycle hoặc Bronze raw theo khả năng hỗ trợ.
7. Sau sửa, chạy reconciliation và freshness tests trước khi mở quyền consumer trở lại.

### 25.4. Runbook khi quyền truy cập dữ liệu bị lộ

- Ngăn đường đọc (revoke OSS RAM/bucket policy/temporary credentials và DLF permissions tương ứng).
- Ghi audit ActionTrail/OSS access logs, engine query logs, principal và time window.
- Xác định raw/PII objects hoặc tables đã được truy cập; không chỉ xem tên dashboard.
- Rotate KMS/credential theo loại lộ lọt, **không giả định đổi key sẽ thu hồi dữ liệu đã export**.
- Thực hiện incident response/privacy reporting theo tổ chức, giữ chứng cứ theo retention.
- Sửa thiết kế để BI role chỉ có governed Gold access, không có `oss:GetObject` raw.

## 26. Bài thực hành: OSS Bronze → Silver → Gold với dữ liệu đơn hàng

### 26.1. Bối cảnh và sản phẩm cần nộp

Một nhóm có **RDS MySQL test** lưu bảng `orders`, ứng dụng Spring Boot giả lập 100–1.000 đơn, bucket OSS test private và quyền hạn giới hạn. Mục tiêu tạo một data product `daily_paid_orders` từ dữ liệu raw mà vẫn có thể replay, báo cáo lỗi và phân quyền theo lớp.

Các giả định:

- Region hỗ trợ OSS và **DLF recommended (Paimon)** nếu chọn bài tập managed lakehouse.
- DataWorks Data Integration hoặc một compute pipeline được phép đọc RDS test/OSS.
- Một Flink/EMR Serverless Spark hoặc compatible engine đã liên kết DLF để tạo/query Paimon.
- Có RAM user/role test và quyền quản lý catalog/table **chỉ trong scope lab**.
- Không dùng khách hàng/dữ liệu PII thật. Các giá trị như `customer_token` chỉ là chuỗi giả.

Nếu chưa có DLF 2.0 trong region/account, có thể làm **nhánh external Parquet trên OSS + DLF-Legacy/engine phù hợp**, nhưng phải ghi rõ **không có managed Paimon transaction semantics**. Không tự tạo tài nguyên khác ngoài lab khi không được phép.

### 26.2. Kiến trúc mục tiêu lab

```mermaid
flowchart LR
    RDS["RDS orders TEST"]
    ING["DataWorks snapshot / Flink CDC"]
    OSS["OSS Landing / Bronze files"]
    DLF["DLF catalog: commerce_lab"]
    SIL["Silver: orders_current Paimon"]
    GOL["Gold: daily_paid_orders Paimon"]
    SQL["Spark/Flink SQL query"]
    VAL["Quality/reconciliation report"]
    RDS --> ING --> OSS
    ING --> SIL
    OSS --> SIL
    DLF --> SIL --> GOL --> SQL
    SIL --> VAL
    GOL --> VAL
```

Đây là **mô hình các bước**, không yêu cầu cùng một record được ingest cả hai đường độc lập vào Silver. Chọn **một ingestion/merge pipeline đã được thiết kế**; Bronze có thể là audit sink và/hoặc source replay, nhưng không ghi cùng một event hai lần vào Silver không có dedup.

### 26.3. Chuẩn bị tài nguyên và hạn mức

| Tài nguyên | Mục tiêu | Kiểm soát |
|---|---|---|
OSS bucket | `shop-lake-lab-<suffix>`, private, cùng region | Tag owner, lifecycle lab, encryption |
RDS test | Database `shop_lab`, orders/returns | User chỉ quyền đọc cho pipeline |
DLF catalog | `commerce_lab`, metadata redundancy theo nhu cầu | Chỉ role lab |
DLF databases | `silver`, `gold` | Data roles khác nhau |
Compute | Flink hoặc Spark theo support | Giới hạn job CUs, thời gian |
DataWorks | OSS/RDS data sources nếu chọn batch | Quản lý credentials, network whitelist |
Monitoring | Job status, row counts, lag, storage | Không log raw PII |
Budget | Budget alert theo giờ/ngày lab | Cleanup đúng resources |

### 26.4. Các bước chi tiết

**Bước 1 — Chốt data contract.** Tạo schema test:

```sql
-- RDS MySQL TEST only.
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_token VARCHAR(64) NOT NULL,
    status VARCHAR(20) NOT NULL,
    amount_vnd DECIMAL(18,2) NOT NULL,
    created_at_utc DATETIME(3) NOT NULL,
    updated_at_utc DATETIME(3) NOT NULL
);
```

Tạo dữ liệu `NEW/PAID/REFUNDED` với amounts giả định. Chọn business timezone và định nghĩa chính xác cách tính revenue trước thí nghiệm.

**Bước 2 — Tạo bucket và lớp thư mục.** Trong OSS Console tạo private bucket ở đúng region, bật encryption theo nhu cầu, tạo prefix `landing/`, `bronze/`, `quarantine/`. Thiết lập lifecycle **chỉ cho test prefixes** khi đã có owner và retention.

**Bước 3 — Cấp quyền.** Tạo RAM role cho integration job được đọc RDS theo network credential và chỉ PutObject vào landing/bronze. Với DLF, cấp RAM API permission và DLF table permissions phù hợp; kiểm tra **negative case** là BI role không đọc được `bronze/` trực tiếp.

**Bước 4 — Snapshot/CDC ingest.** Chọn một trong hai:

- **Batch:** DataWorks đọc RDS test, ghi CSV/JSONL/Parquet vào landing OSS đúng connector; lưu run manifest, count, schema, checkpoint.
- **CDC:** Flink CDC đọc snapshot/binlog test, ghi Bronze immutable và/hoặc Silver Paimon theo pipeline có idempotent upsert. Đảm bảo binlog permissions/retention theo phiên bản.

**Bước 5 — Bronze commit.** Verify object count/bytes/checksum; lưu manifest `COMMITTED` sau khi tất cả parts thành công. Không publish raw files incomplete.

**Bước 6 — DLF catalog và Silver table.** Kích hoạt DLF đúng region nếu chưa có, chọn catalog/storage redundancy và permissions theo tài liệu; tạo database/table bằng console hoặc supported engine. Với CDC, dùng primary-key Paimon, kiểm tra partition key ổn định và sequence ordering.

**Bước 7 — Silver transform.** Parse decimal/timezone, dedup events, quarantine invalid rows, xử lý status update/delete. Tạo checks: count, non-null, accepted enum, uniqueness và reconciliation với source.

**Bước 8 — Gold metric.** Tính `paid_order_count` và `gross_paid_vnd` theo business date. Định nghĩa rõ refund treatment; không dùng dataset khác định nghĩa để so mù quáng.

**Bước 9 — Publish/analyze.** Chỉ công bố Gold snapshot sau quality pass. Query bằng engine được DLF hỗ trợ, xác minh catalog/schema và thời điểm visible; với Paimon postponed bucketing đo compaction lag.

**Bước 10 — Late event/backfill.** Sửa một đơn PAID thành REFUNDED trong RDS test; xem Silver current state, Gold adjustment, snapshot và replay. Kiểm version/upsert để không tăng count khi event đến hai lần.

**Bước 11 — Test bảo mật.** Finance BI principal đọc Gold nhưng không đọc Bronze raw hoặc sửa Silver; ingestion principal không được đọc Gold nhạy cảm ngoài scope. Không sử dụng `AliyunOSSFullAccess` làm final permission.

**Bước 12 — Dọn lab.** Kiểm đúng bucket/table/role/compute thuộc lab, snapshot/recycle behavior và billing trước khi xóa. **Managed Paimon table delete có thể xóa data files**; không delete resource dùng chung hoặc KMS keys của môi trường khác.

### 26.5. Test fixtures cho data quality

```json
[
  {"order_id": 1001, "status": "PAID", "amount_vnd": "100000.00"},
  {"order_id": 1002, "status": "PAID", "amount_vnd": "250000.00"},
  {"order_id": 1003, "status": "NEW", "amount_vnd": "50000.00"},
  {"order_id": 1004, "status": "INVALID", "amount_vnd": "30000.00"}
]
```

Với luật Gold minh họa chỉ tính `PAID` và chưa trừ refund:

```text
Expected accepted PAID orders: 2
Expected gross_paid_vnd: 100000.00 + 250000.00 = 350000.00
Invalid status record 1004: quarantine / reject with reason.
Order 1003 NEW: hợp lệ ở Silver nhưng không tính Gold paid.
```

Sau đó gửi lại một event `PAID` trùng `event_id` cho order 1002: **Gold không được tăng thành 600000**. Gửi update `REFUNDED` có source sequence mới hơn: Gold phải thay đổi theo metric definition, không giữ doanh thu cũ chỉ vì append events.

### 26.6. Bảng kiểm chứng cần nộp

| Test | Kỳ vọng | Bằng chứng |
|---|---|---|
Raw landing integrity | Files/manifest/checksum đúng | OSS object metadata + run report |
Bronze immutable | Replay từ raw original được | Stored event + schema version |
Silver clean | Không null key, chuẩn decimal/timezone | Quality report |
Reject quarantine | Invalid record có reason, không âm thầm mất | Quarantine log |
CDC idempotency | Duplicate event không tăng current-state count | PK/version checks |
Gold business definition | Paid count/revenue đúng fixture | SQL result + contract |
Late refund | Kết quả sửa theo policy | Snapshot before/after |
Partition pruning | Query theo ngày scan ít hơn full scan | EXPLAIN/bytes scanned |
Small-file policy | Theo dõi file count/avg size | DLF/OSS metrics |
DLF data grants | BI chỉ đọc Gold được | Negative authorization test |
Direct OSS access | BI không đọc raw path | RAM/bucket policy test |
Freshness | Source-to-Gold có metric và SLO | Timestamps/checkpoints |
Retention/cost | Có budget và cleanup plan | Storage overview/cost report |

### 26.7. Tiêu chí hoàn thành

Lab đạt khi người học có thể **tái tạo Gold từ Bronze**, chứng minh **duplicate/retry không làm sai chỉ số**, phân biệt **row-level business correctness** với **data lake snapshot consistency**, và chứng minh **BI principal không bypass được raw policy**. Nếu chỉ tạo được bucket/Parquet file nhưng không có lineage, quality/permissions/freshness tests thì chưa đạt mục tiêu xây data lake có quản trị.

## 27. Những nhầm lẫn phổ biến

| Nhận định sai | Cách hiểu đúng |
|---|---|
“Upload nhiều CSV vào OSS là đã có data lake hoàn chỉnh.” | OSS là storage layer; cần schema, metadata, quality, governance, processing và lineage. |
“Bronze, Silver, Gold là ba storage classes của OSS.” | Đây là **logical data layers** theo mức xử lý/độ tin cậy. |
“Bronze phải giữ mọi dữ liệu vĩnh viễn.” | Raw retention bị giới hạn bởi privacy, cost và compliance. |
“OSS có thư mục như HDFS/POSIX nên rename folder là atomic.” | Prefix chỉ là object key convention; nhiều-object rename/copy/delete không tự atomic. |
“OSS PUT strong consistency là pipeline 100-file atomic transaction.” | Strong consistency ở object operations không bảo đảm atomic multi-object batch. |
“Parquet giúp update/delete ACID trên toàn bảng.” | Parquet là file format; ACID/snapshot cần table format/engine phù hợp. |
“DLF mới và DLF-Legacy chỉ khác màu giao diện.” | DLF recommended 2026 tập trung managed Paimon; Legacy phục vụ metadata truyền thống. |
“DLF là nơi trực tiếp chạy toàn bộ ETL.” | DLF tập trung catalog, quyền, storage management; Flink/EMR/DataWorks chạy jobs. |
“Tạo Paimon table xong có thể PUT thêm file Parquet vào prefix của nó.” | DLF/table format quản lý snapshots/data files; ghi qua engine/connector được hỗ trợ. |
“Flink checkpoint success là mọi query thấy rows mới ngay.” | Postpone Bucket/compaction/commit visibility có thể thêm trễ. |
“CDC đảm bảo các event đến đúng thứ tự trên mọi partitions.” | Cần sequence/checkpoint/dedup contract và xử lý late/out-of-order. |
“Chỉ cần updated_at để lấy incremental đúng tuyệt đối.” | Late commits, clock issues, low precision và write patterns có thể bỏ sót. |
“Exactly-once Flink nghĩa webhook bên ngoài cũng exactly-once.” | End-to-end side effects phải có idempotency tại sink/consumer. |
“DLF permissions tự chặn OSS SDK đọc raw.” | Direct OSS permissions có thể bypass table controls; cần bucket policy/RAM scoped. |
“Grant RAM DLF API là được phép xem mọi Gold table.” | DLF data permissions là lớp riêng cần cấu hình. |
“Bật SSE-KMS là data không thể bị đọc trái phép.” | Principal được cấp OSS+decrypt vẫn có thể đọc; phải least privilege. |
“Partition càng nhỏ càng nhanh.” | Quá nhiều tiny partitions/files làm metadata/request/compute cost cao. |
“Chia partition theo order_id là tối ưu cho dashboard theo ngày.” | Cardinality cao, không phù hợp time-range scans. |
“Bảng orders current-state là fact doanh thu lịch sử đầy đủ.” | Refund/status history/corrections cần grain và business definition riêng. |
“Dùng FLOAT cho tiền cũng giống DECIMAL.” | Float có rounding errors; tiền cần precision/rounding policy. |
“Một record schema invalid có thể bỏ qua mà không báo ai.” | Phải quarantine và báo accepted/rejected/reconciliation. |
“Xóa file Paimon orphan bằng OSS Console sẽ luôn an toàn.” | Cần DLF optimization/snapshot-aware cleanup; xóa sai có thể phá bảng. |
“DLF Storage Overview lớn hơn partition sum nghĩa dữ liệu bị leak.” | Có historical snapshots, orphan và multipart fragments hợp lệ chờ cleanup. |
“OSS versioning tương đương Paimon snapshot.” | Object versions và table-level consistent snapshots là hai lớp khác nhau. |
“Đặt lifecycle ngày 30 lên mọi path tiết kiệm mà vô hại.” | Có thể xóa raw cần replay hoặc files Paimon đang tham chiếu. |
“Chuyển tất cả Bronze sang Deep Cold rồi query vẫn nhanh như Standard.” | Retrieval có latency/cost và có thể cần restore trước query. |
“Dùng ZRS là không cần disaster recovery nữa.” | ZRS bảo vệ theo zone trong region, không tự thay cross-region DR/backup. |
“DataWorks có OSS connector nghĩa mọi format/compression đều dùng được.” | Reader/Writer/version có hỗ trợ và giới hạn riêng. |
“Đúng row count thì Gold KPI chắc chắn đúng.” | Join multiplicity, money precision, refunds, timezone có thể làm số sai. |
“Một dashboard BI không cần data contract.” | Metric definition, grain, owner, freshness và change policy là thiết yếu. |
“Chỉ cần khóa OSS raw bằng prefix tên folder.” | Prefix không tự tạo policy; RAM/bucket policy phải giới hạn resource. |
“Backfill chỉ cần chạy lại job lần nữa.” | Cần idempotency, snapshots, version, reconciliation và publish protocol. |
“Giữ data mãi là cách dễ nhất để tuân thủ.” | Có thể vi phạm data minimization và quyền xóa dữ liệu. |
“Data lake rẻ vì OSS rẻ.” | Compute, compaction, requests, lineage, security và downstream còn chi phí. |

## 28. Câu hỏi ôn tập

1. Data lake, warehouse và lakehouse khác nhau ở storage, schema và transaction semantics thế nào?
2. Trong Alibaba Cloud, OSS, DLF, DataWorks, Flink, EMR và MaxCompute đảm nhận những vai trò nào?
3. Vì sao OSS object PUT strong consistency chưa đủ bảo đảm toàn bộ dataset gồm 100 files được publish nguyên tử?
4. Mô tả Landing, Bronze, Silver, Gold về dữ liệu và mức chất lượng.
5. Khi nào Bronze phải giữ raw schema và event envelope thay vì convert thẳng Parquet canonical?
6. Vì sao không nên tự ghi file vào path của managed Paimon table?
7. Phân biệt DLF recommended (DLF 2.0) và DLF-Legacy theo kiến trúc catalog/table.
8. Một raw event có source timestamp, ingestion timestamp và processing timestamp khác nhau mang ý nghĩa gì?
9. Data lake ingestion từ RDS batch snapshot khác CDC binlog ở rủi ro mất/gặp trùng records thế nào?
10. Nêu giải pháp tránh missed updates giữa initial snapshot và CDC.
11. Thiết kế event ID/source sequence nào để xử lý duplicate/out-of-order updates?
12. Vì sao delete tombstone của CDC không được bỏ qua trong current-state Silver?
13. Hãy xây data contract cho bảng đơn hàng Silver với các ràng buộc kiểu/enum/uniqueness.
14. Điều gì xảy ra nếu Silver parser cast amount sang DOUBLE thay vì DECIMAL?
15. Nếu một Gold bảng doanh thu có join 1:N vào payment attempts, cần làm gì để không nhân đôi số tiền?
16. Tại sao một record status NEW hợp lệ ở Silver nhưng không tính vào Gold paid revenue?
17. Khi khách hàng refund 30 ngày sau, Gold của ngày nào cần điều chỉnh theo policy?
18. Partition theo ingestion day và business day khác nhau thế nào đối với late events?
19. Vì sao phân vùng theo customer_id/user_id thường gây nhiều small files?
20. Parquet giúp giảm scan bytes bằng những cơ chế nào và giới hạn ở đâu?
21. Small-file compaction giảm chi phí nhưng có thể tạo thêm chi phí tạm thời gì?
22. Paimon append-only table và primary-key table thích hợp với những dữ liệu nào?
23. `sequence.field` giải quyết out-of-order trong Paimon khi nào, và vì sao GTID string không tự là numeric sequence?
24. Postpone Bucket mode ảnh hưởng data visibility ra sao?
25. DLF Storage Optimization thực hiện những chức năng gì? Vì sao không được xóa snapshots tùy tiện?
26. Vì sao phải thiết kế DLF table permissions **và** OSS bucket policies cùng nhau?
27. Phân biệt RAM API permission với DLF data permission.
28. Một Finance Analyst cần đọc Gold revenue nhưng không được đọc Bronze PII; bạn sẽ thiết kế grant như thế nào?
29. OSS SSE-OSS và SSE-KMS khác nhau về quản trị key/permissions ra sao?
30. Versioning bucket OSS có thay thế Paimon table snapshot/time travel không? Tại sao?
31. Khi cần xóa dữ liệu cá nhân, các lớp nào trong pipeline phải được xử lý?
32. Data contract có thể bị phá vỡ dù schema field type giữ nguyên như thế nào?
33. Trong CI pipeline, những fixtures nào phát hiện double-count hoặc sai timezone?
34. Tại sao job success không đồng nghĩa data quality success?
35. Làm thế nào replay Bronze sau khi sửa bug parser Silver mà không nhân đôi Gold?
36. Nếu Bronze hết hạn 90 ngày nhưng bug lịch sử 180 ngày, việc backfill gặp khó khăn gì?
37. DLF Storage Overview 100 GB và active partitions 60 GB: 40 GB còn lại có thể là gì?
38. Nếu mọi dữ liệu còn ở Standard sau ba năm, bạn cân nhắc lifecycle tiers bằng tiêu chí nào?
39. ZRS có giải quyết hoàn toàn DR cross-region không? Điều gì còn thiếu?
40. Hãy tính dung lượng Bronze 200 GiB/ngày với retention 90 ngày và chỉ ra thành phần chưa tính.
41. Vì sao query Gold chậm có thể đến từ số file nhỏ, chứ không chỉ dataset lớn?
42. Data freshness SLO “15 phút” phải đo từ thời điểm nào đến thời điểm nào?
43. Khi Flink checkpoint đã commit nhưng Paimon Silver chưa query thấy row, bạn sẽ điều tra gì?
44. Mô tả runbook từ dashboard KPI sai quay ngược Gold → Silver → Bronze → nguồn.
45. Hãy đề xuất một bài negative authorization test để chứng minh BI principal không đọc được raw OSS.

## 29. Tài liệu tham khảo chính thức

Các tài liệu dưới đây được đối chiếu từ **Alibaba Cloud và các dự án có liên quan** đến tháng **11/2026**. Trước khi triển khai phải xem lại release notes, edition/version, region, quotas, storage costs và RBAC thực tế.

### Alibaba Cloud Data Lake Formation

- [DLF — Product introduction: DLF recommended và DLF-Legacy](https://www.alibabacloud.com/help/en/dlf/product-introduction)
- [DLF 2.0 — What is Data Lake Formation?](https://www.alibabacloud.com/help/en/dlf/dlf-2-0/product-overview/what-is-data-lake-formation)
- [DLF 2.0 — Get started with DLF](https://www.alibabacloud.com/help/en/dlf/dlf-2-0/getting-started/data-catalog-quick-start)
- [DLF 2.0 — Activate and authorize DLF](https://www.alibabacloud.com/help/en/dlf/dlf-2-0/getting-started/authorize-and-activate-dlf)
- [DLF 2.0 — Manage catalogs](https://www.alibabacloud.com/help/en/dlf/dlf-2-0/user-guide/manage-catalogs)
- [DLF 2.0 — Paimon tables](https://www.alibabacloud.com/help/en/dlf/dlf-2-0/user-guide/manage-paimon-tables)
- [DLF 2.0 — Paimon primary-key table design](https://www.alibabacloud.com/help/en/dlf/dlf-2-0/product-overview/paimon-primary-key-table)
- [DLF 2.0 — Manage data permissions](https://www.alibabacloud.com/help/en/dlf/dlf-2-0/user-guide/authorization-management)
- [DLF 2.0 — API permission và data permission](https://www.alibabacloud.com/help/en/dlf/dlf-2-0/getting-started/quickly-configure-permissions)
- [DLF 2.0 — Automatic storage optimization](https://www.alibabacloud.com/help/en/dlf/dlf-2-0/user-guide/storage-optimization-usage-guide)
- [DLF 2.0 — Storage Overview](https://www.alibabacloud.com/help/en/dlf/dlf-2-0/user-guide/storage-overview)
- [DLF-Legacy — Getting started with OSS data locations](https://www.alibabacloud.com/help/en/dlf/dlf-1-0/getting-started)
- [DLF-Legacy — Data catalog](https://www.alibabacloud.com/help/en/dlf/dlf-1-0/user-guide/catalog)

### Alibaba Cloud OSS

- [OSS — Object semantics, atomicity và consistency](https://www.alibabacloud.com/help/en/oss/terms-2)
- [OSS — Storage classes](https://www.alibabacloud.com/help/en/oss/user-guide/overview-53/)
- [OSS — Lifecycle management](https://www.alibabacloud.com/help/en/oss/user-guide/overview-54/)
- [OSS — Data encryption](https://www.alibabacloud.com/help/en/oss/user-guide/data-encryption/)
- [OSS — Versioning overview](https://www.alibabacloud.com/help/en/oss/user-guide/overview-78/)
- [OSS — Manage versioned objects](https://www.alibabacloud.com/help/en/oss/user-guide/manage-objects-in-a-versioning-enabled-bucket)

### Alibaba Cloud Data Integration và compute

- [DataWorks — Supported data sources](https://www.alibabacloud.com/help/en/dataworks/user-guide/data-sources/)
- [DataWorks — OSS reader/writer features](https://www.alibabacloud.com/help/en/dataworks/user-guide/oss-data-source)
- [DataWorks — Data source configuration](https://www.alibabacloud.com/help/en/dataworks/user-guide/create-a-data-integration-data-source/)
- [MaxCompute — Build a data lakehouse with DLF and OSS](https://www.alibabacloud.com/help/en/maxcompute/build-and-manage)
- [DLF — Paimon multimodal BLOB storage](https://www.alibabacloud.com/help/en/dlf/dlf-2-0/user-guide/blob-storage)

### Open-source concepts

- [Apache Paimon — Official documentation](https://paimon.apache.org/docs/master/)
- [Apache Parquet — Documentation](https://parquet.apache.org/docs/)
- [Apache Flink — Documentation](https://nightlies.apache.org/flink/flink-docs-stable/)
- [Apache Spark — SQL Guide](https://spark.apache.org/docs/latest/sql-programming-guide.html)

**Lưu ý áp dụng:** Tài liệu DLF 2.0 cập nhật trong giai đoạn **06–09/2026**, DLF product introduction **20/08/2026**, OSS lifecycle **21/10/2026**, DataWorks OSS connector **03/09/2026** và MaxCompute lakehouse **21/09/2026**. DLF 2.0 sử dụng managed Paimon khác DLF-Legacy, nên **không copy SQL/format/schema/permissions giữa hai chế độ nếu chưa xác minh tích hợp engine**. Các ví dụ con số, contract, retention và pseudo-SQL trong bài phục vụ học tập, không phải SLA/tính phí cam kết.

**Kết luận:** Một data lake trên OSS tốt không chỉ là nơi chứa file với giá thấp. Nó cần **phân lớp Landing/Bronze để tái hiện nguồn, Silver để chuẩn hóa và kiểm chất lượng, Gold để cung cấp các chỉ số có định nghĩa**, cùng pipeline ingest có checkpoint/commit, catalog và table formats phù hợp, permissions nhiều lớp, storage optimization, retention và observability. Khi tổ chức đúng các thành phần Alibaba Cloud và kiểm thử replay, CDC, quality, security, freshness và chi phí, đội kỹ thuật có thể biến OSS thành **nền tảng dữ liệu phân tích có thể tin cậy và vận hành lâu dài**.
