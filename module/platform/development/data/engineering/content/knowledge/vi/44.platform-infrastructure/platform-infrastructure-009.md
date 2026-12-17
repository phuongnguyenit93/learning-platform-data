# Đánh giá phụ thuộc nhà cung cấp và khả năng di chuyển dữ liệu

Một doanh nghiệp lưu toàn bộ đơn hàng trên object storage bằng Parquet và cho rằng có thể chuyển khỏi nhà cung cấp hiện tại bất cứ lúc nào. Khi thử chuyển, nhóm phát hiện bảng sử dụng transaction log và catalog riêng, một số phép xóa không được engine mới hiểu, SQL chứa UDF đặc thù, phân quyền theo tenant nằm trong control plane và các luồng CDC đang giữ offset trên hệ thống cũ. **Có thể tải được file không đồng nghĩa đã chuyển được một data product đúng, an toàn và vận hành được.**

Trong chương **Hạ tầng nền tảng** của module **DATA_ENGINEERING**, bài học tập trung vào **vendor lock-in (phụ thuộc nhà cung cấp)** và **data portability (khả năng di chuyển dữ liệu)** của kho dữ liệu/lakehouse, ingestion batch hoặc streaming, Spark, dbt, orchestration, data quality, lineage và các quy trình DataOps. Mục tiêu là ra quyết định dựa trên **bằng chứng kỹ thuật, yêu cầu nghiệp vụ, tổng chi phí chuyển đổi và khả năng phục hồi**, chứ không chỉ dựa vào tên định dạng hay giá nhà cung cấp.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt vendor lock-in, portability, interoperability, reversibility và switching cost; nhận diện khi nào phụ thuộc công nghệ đem lại giá trị thực.
2. Lập bản đồ phụ thuộc ở các lớp **file/table format, catalog, query engine, SQL/UDF, streaming state, IAM, orchestration, metadata, API và hợp đồng**.
3. Phân loại phần có thể **copy**, phần phải **convert**, phần phải **recompute** và phần phải **migrate state**.
4. Đánh giá tính tương đương của dữ liệu qua snapshot, schema, row-level reconciliation, business semantics, policy và lineage.
5. Thiết kế luồng di chuyển **snapshot nhất quán + CDC/catch-up + cutover fence**, tránh mất hoặc nhân đôi thay đổi.
6. Ước lượng egress, thời gian truyền, chi phí chuyển đổi, vận hành song song và thời gian hòa vốn trên các giả định được công bố.
7. Thiết lập PoC, checklist go/no-go, rollback và exit plan phù hợp SLO/RPO/RTO của data product.

## 2. Phân biệt những khái niệm dễ bị đánh đồng

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Vendor lock-in** | Chi phí/rủi ro khi thay nhà cung cấp khiến lựa chọn tương lai bị hạn chế | Warehouse dùng stored procedure và IAM đặc thù |
| **Data portability** | Chuyển dữ liệu tới hệ khác nhưng vẫn sử dụng đúng schema, nghĩa, lịch sử và quyền | Chuyển bảng đơn hàng có updates/deletes sang lakehouse khác |
| **Interoperability** | Hai hệ có thể trao đổi và hiểu đúng dữ liệu trong khi cùng chạy | Spark và query engine khác cùng đọc snapshot hợp lệ |
| **Reversibility** | Có đường quay lại nền trước khi xảy ra lỗi cutover | Giữ source serving có kiểm soát, rollback consumer sau đối soát |
| **Switching cost** | Tổng chi phí trực tiếp và gián tiếp khi chuyển nền | Egress, rewrite SQL, nhân công, double-run và kiểm thử |
| **Exit readiness** | Mức chuẩn bị đủ để thực hiện rời nền khi cần | Đã thử export, migration IAM, recovery và consumer cutover |

**Portability không phải YES/NO cho cả nền tảng.** Một bảng có thể chuyển file vật lý được nhưng chưa chuyển nổi policy, transaction history hoặc log CDC. Một job Spark có thể mang wheel/JAR đi nơi khác nhưng cần runtime/connector riêng. Mỗi tài sản nên ghi rõ **phạm vi nào đã kiểm thử**, phạm vi nào còn UNKNOWN.

### 2.1. Không phải mọi phụ thuộc đều phải loại bỏ

Tính năng đặc thù có thể tăng hiệu năng, giảm công vận hành, cho chất lượng dịch vụ tốt hơn hoặc rút ngắn thời gian triển khai. Vì vậy:

- Ghi **giá trị mà tính năng đem lại**: bao nhiêu giờ vận hành, giảm latency hoặc tăng khả năng phục hồi?
- Đánh giá **chi phí rời đi nếu tính năng bị bỏ**: cần viết lại bao nhiêu code, chuyển bao nhiêu dữ liệu, thử lại bao nhiêu hợp đồng?
- Phân biệt **phụ thuộc có thể kiểm soát** với **phụ thuộc không nhìn thấy được**.
- Chọn ranh giới trừu tượng hóa có ích; không xây lớp adapter quá phức tạp chỉ để “trung lập mọi nơi” mà không có nhu cầu thực.

Mục tiêu là **chấp nhận lock-in có chủ đích, có số liệu, có phương án thoát và người chịu trách nhiệm**.

## 3. Lập bản đồ phụ thuộc đa lớp

~~~mermaid
flowchart TD
    A[Ứng dụng / CDC / API nguồn] --> B[Ingestion / Broker]
    B --> C[Object storage + file format]
    C --> D[Table format + transaction metadata]
    D --> E[Catalog / IAM / policy]
    E --> F[Spark / SQL engine / dbt]
    F --> G[Gold / BI / ML / RAG]
    H[Orchestration + CI-CD] -. điều phối .-> B
    H -. điều phối .-> F
    I[Metric / logs / lineage] -. truy vết .-> B
    I -. truy vết .-> F
    I -. truy vết .-> G
~~~

| Lớp | Loại phụ thuộc | Bằng chứng cần kiểm tra |
| --- | --- | --- |
| **Object/file storage** | Bucket/path, object API, encryption key, file codec | Object manifest, checksum, versioning, export/import |
| **Table format** | Snapshot, transaction log, delete files, partition evolution | Protocol version, reader/writer features, history |
| **Catalog** | Table identifier, ownership, namespaces, ACL, tags | Export/import metadata, policy mapping, API |
| **SQL/runtime** | Dialect, UDF, stored procedure, dbt adapter, Spark runtime | Source repo, lockfile, integration tests |
| **Streaming/CDC** | Topic/partition, schema ID, offset, watermark, state store | Source sequence, checkpoint and replay plan |
| **Orchestration** | DAG/operator, event trigger, retry, connection | Workflow definition, run semantics, migration tests |
| **Identity/security** | Principal, role, row/column policy, secret, KMS | Positive/negative IAM tests, network, audit |
| **Consumer** | BI endpoint, feature store, vector index, API | Connection inventory, query/feature contracts |
| **Observability** | Logs, metrics, lineage, audit retention | Exportable telemetry và incident evidence |
| **Hợp đồng/chi phí** | Egress, quota, phí chấm dứt, support, reserved capacity | Contract terms, price model, renewal window |

### 3.1. Phân tích theo data product, không chỉ theo vendor

Một data product đơn hàng có thể bao gồm:

- **Bronze raw events**: dễ export byte, nhưng thiếu schema ID/offset sẽ khó replay.
- **Silver orders_current**: cần giữ đúng update/delete, event sequence và grain.
- **Gold sales_daily**: có thể phải tính lại từ silver nếu SQL đặc thù.
- **BI dashboard**: cần đổi connection, quyền, cache và xác minh metric.
- **Fraud ML features**: cần feature definition, point-in-time history và online serving version.

Đăng ký từng tài sản với **owner, business criticality, SLO, source of truth, data region, size, growth, consumer, portability status và blocking dependency**. Có thể đặt ba trạng thái: **TESTED**, **NOT_TESTED**, **BLOCKED**, thay vì dùng một điểm “portability” mơ hồ.

## 4. Dữ liệu mở không đồng nghĩa cả bảng có thể di chuyển

### 4.1. File Parquet khác lakehouse table

Parquet là **file format** có dữ liệu dạng cột và một phần schema metadata. Một bảng lakehouse còn có **bộ file hiện hành, transaction log hoặc metadata snapshot, thông tin partition, cập nhật/xóa và lịch sử phiên bản**. Như vậy:

| Nhu cầu | Chỉ copy mọi file Parquet đủ chưa? | Vì sao? |
| --- | --- | --- |
| Đọc các file độc lập, append-only đã chốt | Có thể, nếu schema/codec tương thích | Cần tập file và snapshot đúng |
| Đọc bảng đang có writer hoạt động | **Chưa** | Có thể đọc file chưa commit hoặc bỏ sót |
| Hiểu UPDATE, DELETE, MERGE | **Chưa** | File cũ có thể còn trên storage nhưng không còn hiệu lực |
| Time travel và rollback phiên bản | **Chưa** | Cần lịch sử table transaction metadata |
| Schema/partition evolution | **Chưa** | Metadata quy định cách giải nghĩa dữ liệu |
| Row-level policy và masking | **Không** | Thường thuộc catalog/authorization layer |
| Owner, tags, lineage và audit | **Không** | Phải migrate metadata/governance |

**Không list toàn bộ folder rồi đọc mọi Parquet file để “migrate table”.** Nếu bảng có copy-on-write, merge-on-read hoặc delete metadata, cách đó có thể **hồi sinh bản ghi đã xóa**, nhân đôi cập nhật hoặc đọc transaction dở dang. Nên export qua **snapshot có nhất quán** bằng engine/table API được hỗ trợ, hoặc dùng công cụ chuyển đổi biết semantics của định dạng nguồn.

### 4.2. Apache Iceberg, Delta Lake và Apache Hudi

Đây là những table format cho data lake có khả năng quản lý metadata và thao tác dữ liệu khác với các file Parquet rời. Chúng **không có transaction log/protocol giống hệt nhau**. Ngay trong một format, các phiên bản và tính năng nâng cao có thể khác nhau: reader mới có thể hiểu delete metadata trong khi engine cũ không hiểu.

Trước khi chọn nền đích, lập ma trận **engine × format × protocol version × read/write/merge/delete/time-travel**. Thử thao tác thật trên bản sao của bảng có:

1. Append một partition mới.
2. Update cùng business key.
3. Delete một bản ghi có hiệu lực.
4. Schema evolution.
5. Partition evolution.
6. Đọc một snapshot lịch sử, nếu SLO/retention yêu cầu.

Đừng gọi một bảng “portable” chỉ vì engine mới **SELECT được 100 hàng mẫu**.

### 4.3. Ngữ nghĩa kiểu dữ liệu dễ bị đổi

- **Decimal**: scale, precision, rounding, overflow, currency minor units.
- **Timestamp**: UTC, local time, timezone, daylight saving, precision.
- **NULL/empty**: NULL, chuỗi rỗng, giá trị 0, trường không tồn tại.
- **Nested data**: struct, array, map, case sensitivity và thứ tự phần tử.
- **Text**: Unicode normalization, collation và encoding.
- **ID**: leading zeros, BIGINT, UUID, signed/unsigned.
- **Schema evolution**: nullable/required, rename, default, enum.
- **Partition grain**: date theo timezone nào, hash/bucket transform nào.

Một warehouse có thể tự cast DECIMAL sang FLOAT; tổng tiền giữa hai nền khác nhau dù row count giống. Phải kiểm tra **giá trị ở mức business key và đơn vị nghiệp vụ**, không chỉ metadata tên cột.

## 5. Catalog, policy, lineage là tài sản phải chuyển

| Metadata | Bằng chứng cần có | Kiểm tra sau migration |
| --- | --- | --- |
| Table/column definitions | Schema, mô tả, owner, contract version | Cùng kiểu, nullability, ý nghĩa |
| Classification/tags | PII, confidential, retention, criticality | Chính sách mới áp dụng đúng |
| Data lineage | Producer, transform, run, downstream | Truy ngược gold đến nguồn |
| IAM/row/column policy | Role, principal, tenant filter, masking | Cả allow và deny tests |
| Snapshot/version | Logical snapshot, data interval, source sequence | Có thể tái hiện bản đã nghiệm thu |
| Audit | Ai truy cập, sửa, xuất, đổi policy | Log không gián đoạn, retention đúng |
| Data quality rules | Uniqueness, completeness, freshness, schema | Test vẫn chặn publish khi lỗi |

Một role ở nền A không tự ánh xạ sang role nền B. Cần **policy equivalence mapping**: chủ thể/nhóm nghiệp vụ → principal mới → quyền mới, rồi kiểm thử với **tài khoản thật có quyền hạn chế**, không chỉ admin. Nếu rule giới hạn hàng theo tenant A bị mất khi đổi catalog, thành công về kỹ thuật copy dữ liệu là **thất bại nghiêm trọng về bảo mật**.

### 5.1. Inventory minh họa

~~~yaml
data_asset:
  id: orders.silver.orders_current
  owner: orders-data-team
  classification: confidential
  source:
    catalog: catalog_a
    table: sales.orders_current
    snapshot_ref: "snapshot://orders_current/881"
  target:
    catalog: catalog_b
    table: migration_candidate.orders_current
  contract_ref: "orders_current:3.2.0"
  consumers:
    - gold.sales_daily
    - fraud_features.orders_24h
  portability:
    file_export_tested: true
    transaction_semantics_tested: false
    policy_equivalence_tested: false
    cdc_replay_tested: false
  state: ASSESSMENT_REQUIRED
~~~

Đây là **schema minh họa, không phải API của một catalog cụ thể**. File export đạt không được phép suy ra bốn loại kiểm tra khác cũng đạt.

## 6. Di chuyển code Spark, dbt và orchestration

### 6.1. SQL và dbt

Ngay cả khi dbt source code có thể copy sang repository mới, **SQL compiled** có thể phụ thuộc:

- Dialect của MERGE, window function, JSON/array/struct, TRY_CAST.
- Semantics của timezone, NULL, decimal, collation.
- SQL UDF, stored procedures, optimizer hints, materialized view.
- dbt adapter, macro dispatch, package version và materialization.
- Quyền trên bảng, schema search path, transaction isolation.

Quy trình kiểm tra:

1. Ghim commit, dbt core/adapter/package, source snapshot và model contract.
2. Compile và chạy cùng tập input trên hai nền, ghi query/runtime version.
3. So output theo **business key, status, amount theo currency, NULL, timestamp**.
4. Thử incremental run, full-refresh candidate, schema evolution và late records.
5. Xác minh data tests, grants, snapshot, lineage và bước publish.

**Compile thành công không chứng minh output đúng.** Một model chạy nhanh nhưng bỏ qua hàng do cast khác vẫn không đạt mục tiêu di chuyển.

### 6.2. Spark và runtime portability

Wheel/JAR/image có cùng digest giúp biết dùng đúng mã, nhưng Spark job còn phụ thuộc **Spark/Scala/Java/Python version, driver/executor setup, catalog connector, object storage interface, shuffle/config, table writer, network và IAM**. Cùng code có thể có kết quả hoặc performance khác nếu runtime thay đổi.

PoC phải chạy cùng input snapshot ở hai runtime được kiểm soát, kiểm tra **schema, row-level values, commit behavior, retry, idempotency, partition skew và p95 runtime**. Nếu cần thay đổi code/connector, phát hành artifact mới có test riêng; không âm thầm gọi đó là cùng release.

### 6.3. DAG, workflow và abstraction phù hợp

Một DAG Airflow có thể chạy ở nơi khác nhưng phụ thuộc **provider operator, connection, hook, plugin, secrets, event trigger và scheduler behavior**. Nên version **job contract** gồm input asset/interval, output asset, artifact, error/quality status và run ID. Ở ranh giới dịch vụ, adapter nên tách phần gọi API vendor khỏi logic nghiệp vụ.

Không cố trừu tượng hóa toàn bộ mọi tính năng. Chỉ xây adapter ở những chỗ **exit plan hoặc PoC chứng minh cần**, có integration test và owner rõ; abstraction chưa được thử cũng có thể trở thành lock-in mới.

## 7. Streaming/CDC: sự kiện có thể chuyển, offset không nhất thiết chuyển

| Tài sản streaming | Rủi ro khi đổi nền | Biện pháp |
| --- | --- | --- |
| Topic/partition | Partition count/partitioner khác, key order đổi | Kiểm tra ordering per key, compatibility |
| Source offsets | Offset là vị trí trong broker/partition cụ thể | Lưu source sequence/CDC LSN và mapping được kiểm chứng |
| Schema Registry | Subject/schema ID/compatibility khác | Export schema, dựng lại policy và mapping version |
| Consumer group | Checkpoint/offset commit không hiểu ở broker mới | Consumer state mới hoặc migration có hỗ trợ |
| Stateful computation | State store/watermark/operator khác | Rebuild state, replay hoặc migration engine-supported |
| Exactly-once scope | Multi-sink và side effects không được commit nguyên tử | Idempotent writes, dedup và reconciliation |
| Retention/deletes | Không còn dữ liệu cũ hoặc tombstone không đồng bộ | Raw archive, retention và delete policy kiểm tra |

### 7.1. Snapshot nhất quán kết hợp CDC

Nếu một bảng nguồn luôn có ghi mới, chỉ xuất một snapshot rồi chuyển consumer ngay có thể làm mất các thay đổi phát sinh trong lúc copy/import. Một quy trình thường dùng:

1. Thiết lập theo dõi thay đổi ở **source sequence/LSN hoặc cơ chế tương đương**.
2. Tạo **snapshot nhất quán** có ranh giới phù hợp với vị trí CDC \(L_0\), theo giao thức snapshot-log của nguồn hoặc connector.
3. Import snapshot vào đích **candidate** chưa phục vụ consumer.
4. Apply những changes **sau ranh giới snapshot** theo thứ tự và version; dùng UPSERT/DELETE idempotent.
5. Đuổi kịp đến fence \(L_1\), đo lag và đối soát source/target cùng logical point.
6. Khi gate đạt, chuyển consumer hoặc writer theo kế hoạch; giữ rollback window có kiểm soát.

**Không mặc định dùng MAX(updated_at) thay cho CDC position.** Timestamp có thể trùng, đến muộn, bị sửa và không biểu diễn transaction order. Snapshot-CDC handshake phải theo tính chất nguồn cụ thể; nếu không tạo được ranh giới đáng tin, cần cơ chế reconciliation bù và chấp nhận công bố rủi ro.

~~~mermaid
flowchart TD
    A[Source DB / CDC log] --> B[Snapshot S tại L0]
    A --> C[CDC từ ranh giới L0]
    B --> D[Candidate target]
    C --> E[Áp dụng theo sequence/idempotent]
    E --> D
    D --> F[Đối soát schema, values, ACL và quality]
    F --> G{Caught up tới fence L1?}
    G -- Chưa --> H[Tiếp tục catch-up]
    H --> E
    G -- Đạt --> I[Cutover và giám sát]
~~~

### 7.2. Stateful streaming

Checkpoint của Spark Structured Streaming hoặc engine khác có thể chứa **offset, watermark, state store và thông tin commit**. Không coi nó là folder file có thể copy sang runtime mới mà dùng ngay. Thay đổi query plan/stateful operator, runtime version hoặc sink có thể khiến checkpoint không tương thích.

Các hướng khả thi:

- Dùng **migration được engine hỗ trợ và đã thử trên bản sao**.
- **Rebuild từ raw archive đủ retention** vào namespace/state riêng.
- Chạy song song consumer cũ/mới với nguồn được quản trị và đối soát tới cutover fence.

Nếu raw đã hết retention và không có state migration đáng tin, cần báo **BLOCKER**, không reset consumer từ “latest” và tự nhận đã chuyển hết lịch sử. Replay cũng không được tự phát lại side effect như gửi email, tính phí hoặc webhook nếu chưa có cách cách ly.

## 8. Bảo mật, quyền riêng tư và data residency

Một lựa chọn vượt qua các phép thử dữ liệu vẫn có thể thất bại về governance nếu:

- Row-level policy theo tenant mất hiệu lực.
- Log/error sample ở nền mới chứa raw PII ngoài vùng được phê duyệt.
- Tombstone/retention không được chuyển, làm **hồi sinh dữ liệu đã xóa hợp lệ**.
- KMS/key handling không đúng quyền hoặc key không thể di chuyển/giải mã.
- Backup, query history, metadata và hỗ trợ từ xa nằm ở vùng ngoài chính sách.
- Tài khoản dịch vụ migration được cấp quyền production rộng và không thu hồi sau cutover.

### 8.1. Negative permission tests

Ngoài chứng minh người có quyền đọc được, phải chứng minh:

1. Principal tenant A **không thể đọc dòng tenant B**.
2. Analyst thiếu quyền không thể xem trường định danh/mã nhạy cảm.
3. Migration worker chỉ ghi vào **candidate** trước approval.
4. Tài khoản cũ và key cũ bị thu hồi đúng thời điểm sau cutover.
5. Những bản ghi đã bị xóa theo policy **không tái xuất** sau snapshot/restore/replay.

Không lưu raw PII trong báo cáo QA/alert công khai. Với kiểm tra cần so dữ liệu nhạy cảm, dùng vùng hạn chế quyền, mã hóa và lưu dấu vết đủ mà không tiết lộ payload.

## 9. Định lượng chi phí và thời gian rời nền

### 9.1. TCO migration có nhiều khoản

\[
C_{\text{migration}}
=C_{\text{export/egress}}+C_{\text{transfer/import}}
+C_{\text{conversion}}+C_{\text{parallel}}
+C_{\text{validation}}+C_{\text{people}}
+C_{\text{security}}+C_{\text{contingency}}
\]

Phân biệt các khoản đã gộp trong dịch vụ để **không tính hai lần**. Ngoài hóa đơn trực tiếp, ghi riêng rủi ro downtime, mất dữ liệu, chi phí retry/backfill và các cam kết hợp đồng nếu chưa có căn cứ định giá chắc chắn.

Những biến phải đo: **bytes thực sau nén**, object count, tỷ lệ tăng dữ liệu, request API, egress/cross-region, băng thông hiệu dụng, tốc độ import của đích, nhân công sửa SQL/UDF/IAM, thời gian chạy song song và hậu kiểm.

### 9.2. Cẩn thận với đơn vị

**1 TiB = \(2^{40}\) byte = 1.024 GiB**, trong khi **1 TB = \(10^{12}\) byte**. Với lượng vật lý \(B\) byte và băng thông hiệu dụng \(r\) bit/s:

\[
T_{\mathrm{seconds}}=\frac{8B}{r}
\]

Đây là **cận dưới về thời gian truyền theo thông lượng đã giả định**, chưa gồm xuất/serialize, upload, checksum, validation, retries, overhead giao thức hay bất kỳ thời gian chờ nào. **Gbps là gigabit/giây, không phải gigabyte/giây**.

### 9.3. Chi phí di chuyển so với tiết kiệm vận hành

Nếu migration tốn một lần \(C_m\), tiết kiệm vận hành ròng mỗi tháng là \(\Delta C>0\):

\[
\operatorname{PaybackMonths}=\frac{C_m}{\Delta C}
\]

Chỉ sử dụng phép so sơ bộ khi **hai phương án thực sự đạt cùng SLO, chất lượng và yêu cầu bảo mật**, phần giảm chi phí là **ròng** sau mọi khoản vận hành mới. Cần phân tích độ nhạy theo khối lượng, chi phí egress, license, nhân lực, giá dịch vụ và tốc độ tăng dữ liệu. Không dùng phép hòa vốn để bỏ qua **hard constraint về data residency, quyền hoặc retention**.

## 10. Kế hoạch đánh giá exit readiness

### 10.1. Inventory từng asset

1. Source of truth, input snapshot/CDC position, table format, schema/contract.
2. Dung lượng, object count, dữ liệu tăng/ngày, retention, delete/tombstone.
3. Consumer và data lineage tới báo cáo/BI/ML/API.
4. IAM, PII classification, secret, network, KMS, data region.
5. Spark/dbt/DAG artifact, SQL dialect, query engine/connector/runtime.
6. SLO (freshness, latency, quality), RPO/RTO và on-call ownership.
7. Mức giá, quota, hợp đồng, exit clause và đường export metadata.

### 10.2. Phân loại hành động

| Hành động | Ví dụ | Phép kiểm thử |
| --- | --- | --- |
| **Copy/restore** | File snapshot bất biến, format đích đọc được | Checksum, schema và read |
| **Convert** | Transaction metadata, catalog, table protocol | Snapshot, deletes/updates, reader/writer |
| **Rewrite** | Stored procedure, SQL dialect, operator riêng | Fixture, regression, performance |
| **Recompute** | Gold marts, aggregate, vector index | Output parity, input snapshot, lineage |
| **Rebuild state** | Checkpoint, consumer group, online feature cache | Replay, lag, duplicate, recovery |
| **Reconfigure consumer** | BI endpoint, grants, secrets, API | Shadow read, access/latency |

### 10.3. Risk register và điều kiện dừng

| Rủi ro | Giảm thiểu | No-Go khi |
| --- | --- | --- |
| Raw history không đủ | Snapshot/archive và kiểm tra retention | Không chứng minh coverage |
| Delete semantics bị mất | Cross-engine table/read/update/delete tests | Bản ghi đã xóa xuất hiện |
| CDC gap tại cutover | Source sequence + snapshot fence, reconciliation | Missing/duplicate key không giải thích được |
| ACL thiếu | Identity/policy mapping, negative tests | Cross-tenant read/PII exposure |
| SQL sai ngữ nghĩa | Schema, decimal, timezone, key/value diff | Gold business test FAIL |
| Băng thông/quota thiếu | Phân wave, link và destination benchmark | Không đạt migration window/SLO |
| Không rollback được | Giới hạn writer, reverse replication design | Dữ liệu sau cutover không thể giữ đúng |
| Thiếu audit | Export/normalize logs, lineage mapping | Không đáp ứng yêu cầu kiểm toán |

## 11. Quy trình di chuyển: PoC → candidate → cutover

~~~mermaid
flowchart TD
    A[Đặt hard constraints và SLO] --> B[Inventory và dependency map]
    B --> C[PoC format, SQL, quyền, recovery]
    C --> D{Các gate đạt?}
    D -- Không --> E[Sửa blocker hoặc đổi phương án]
    D -- Có --> F[Chụp snapshot nhất quán + metadata]
    F --> G[Import candidate + CDC catch-up]
    G --> H[Row, schema, policy, lineage, consumer tests]
    H --> I{Go/No-Go approval}
    I -- No-Go --> J[Source tiếp tục serving]
    I -- Go --> K[Canary và cutover theo wave]
    K --> L[Đối soát hậu chuyển và rollback window]
    L --> M[Offboard nền cũ theo chính sách]
~~~

### 11.1. Dùng candidate trước, không ghi thẳng production

Trong lúc import, data product có thể ở trạng thái **mới copy 60%, chưa apply CDC hoặc chưa có đủ policy**. Không cho consumer đọc từ bảng đích đó chỉ vì đường dẫn đã tồn tại.

Quy trình an toàn hơn:

1. Ghim **source snapshot**, contract, artifact digest, config và source position.
2. Import vào **candidate namespace** có quyền ghi hạn chế.
3. Dựng catalog mapping, IAM/row policies, table format metadata.
4. Apply CDC tới fence nhất quán, theo dõi backlog và replication lag.
5. Kiểm tra dữ liệu ở nhiều mức và kiểm thử consumer trên bản sao.
6. Sau approval, thực hiện promotion hoặc switch endpoint **theo khả năng giao dịch của nền đích**.

Không giả định có atomic transaction xuyên nhiều bảng, BI cache và API. Nếu đích cho phép atomic snapshot swap ở một bảng nhưng không hỗ trợ giao dịch xuyên các bảng liên quan, cần **versioned data-product release** hoặc cơ chế fence để consumer không nhận trạng thái nửa mới nửa cũ.

### 11.2. Reader cutover khác writer cutover

**Reader cutover** chỉ chuyển người đọc từ nguồn cũ sang đích mới; nguồn cũ có thể vẫn giữ quyền ghi chính và replicate sang đích. **Writer cutover** chuyển điểm nhận thay đổi có thẩm quyền sang đích mới.

Với reader cutover, rollback thường đơn giản hơn nếu nguồn cũ còn liên tục cập nhật và không bị thay đổi ngoài kế hoạch. Với writer cutover, dữ liệu tạo sau mốc chuyển có thể **chỉ tồn tại ở nền mới**. Nếu chuyển ngược URL mà không reverse replication, có thể làm mất những cập nhật hợp lệ.

Một kế hoạch writer cutover cần:

- Xác nhận hệ nào là **source of truth** trong từng giai đoạn.
- Dùng write fence hoặc một giao thức dual-write **có idempotency, conflict resolution và trạng thái giao dịch rõ**.
- Ghi watermark/sequence khi quyền ghi chuyển.
- Có đường đồng bộ ngược nếu rollback sau khi nền B đã nhận ghi.
- Phân biệt rollback code/runtime với rollback **dữ liệu và business state**.

**Không bật đồng thời hai writer độc lập** vào cùng thực thể và mong eventual consistency tự giải quyết xung đột.

## 12. Kiểm thử tính tương đương trước khi cutover

### 12.1. Ma trận nghiệm thu

| Lớp | Cần kiểm tra | Lý do |
| --- | --- | --- |
| **File integrity** | Object manifest, checksum, size, count | Chuyển đúng bytes đã phê duyệt |
| **Table snapshot** | Snapshot time, live files, deletes/updates | Không đọc file thừa/thiếu |
| **Schema** | Type, precision, timezone, nested fields, nullability | Tránh cast đổi ý nghĩa |
| **Keys/grain** | Distinct IDs, duplicate rate, missing/unexpected IDs | Tránh trùng và mất record |
| **Row-level values** | So field theo cùng business key/version | Cùng số dòng chưa đủ |
| **Business reconciliation** | Amount theo currency/date, trạng thái, các tổng hợp | Kiểm tra đúng nghiệp vụ |
| **Streaming/CDC** | Snapshot fence, applied LSN, late event, tombstone | Không có replication gap |
| **Governance** | Row/column policy, classification, deletion, audit | Không mở rộng quyền |
| **Lineage/consumer** | dbt marts, BI, ML features, API | Chuỗi downstream vẫn đúng |
| **Reliability** | Failover, recovery, replay/backfill, p95 latency | Đạt RPO/RTO và SLO |

### 12.2. SQL tìm khóa thiếu và khóa thừa

Giả sử hai bảng đã được chụp ở **cùng logical cutoff**, dữ liệu có grain **một hàng mỗi order_id** và không có NULL key:

~~~sql
SELECT 'MISSING_IN_TARGET' AS issue, s.order_id
FROM source_snapshot.orders s
WHERE NOT EXISTS (
    SELECT 1
    FROM target_candidate.orders t
    WHERE t.order_id = s.order_id
)
UNION ALL
SELECT 'UNEXPECTED_IN_TARGET' AS issue, t.order_id
FROM target_candidate.orders t
WHERE NOT EXISTS (
    SELECT 1
    FROM source_snapshot.orders s
    WHERE s.order_id = t.order_id
);
~~~

Đây là **SQL minh họa**, cần điều chỉnh theo dialect. Kiểm tra uniqueness của hai bảng trước; nếu một bảng là ledger hoặc SCD Type 2, phải dùng **khóa theo đúng grain**, chẳng hạn order_id + version hoặc valid_from. Truy vấn này chỉ tìm khác biệt **tập khóa**, chưa kiểm tra giá trị ở các khóa trùng nhau.

### 12.3. Đối soát tổng tiền theo đơn vị nghiệp vụ

~~~sql
SELECT
    business_date,
    currency,
    COUNT(*) AS rows_total,
    COUNT(DISTINCT order_id) AS distinct_orders,
    SUM(amount_minor) AS amount_minor_total
FROM target_candidate.orders
WHERE business_date >= DATE '2026-12-14'
  AND business_date < DATE '2026-12-17'
GROUP BY business_date, currency
ORDER BY business_date, currency;
~~~

So với cùng logic trên nguồn snapshot. **Không cộng tiền ở các currency khác nhau** thành một tổng nếu chưa có quy tắc tỷ giá đã version. Phải biết amount_minor là đơn vị nhỏ nhất và cả hai bên có cùng round/precision, timezone và business date.

### 12.4. Kiểm tra checksum đúng lớp

**File hash** tốt để kiểm tra copy nguyên byte; nếu chuyển định dạng, row reordering hoặc repartition, **bytes khác nhưng dữ liệu logic có thể tương đương**. Muốn so theo record, cần canonical serialization có định nghĩa:

- thứ tự trường, encoding, Unicode normalization;
- cách biểu diễn NULL, decimal, timestamp/timezone, NaN;
- row key, version, thứ tự record hoặc cấu trúc tổng hợp không phụ thuộc thứ tự;
- version của thuật toán checksum/hash.

Không coi **tổng hash số học** là bằng chứng không thể có va chạm hay không có record thừa/thiếu. Với data product quan trọng, dùng **diff theo business key và field** cùng business reconciliation.

## 13. PySpark đối soát hai snapshot

Ví dụ dùng PySpark để tạo chỉ số và tập khóa khác biệt. Giả định **source và target là hai snapshot đã được pin**, cùng schema cơ bản và grain một hàng mỗi order_id:

~~~python
from pyspark.sql import functions as F

source = spark.table("migration_source.orders_snapshot")
target = spark.table("migration_target.orders_candidate")

def profile(df):
    return df.agg(
        F.count("*").alias("rows_total"),
        F.countDistinct("order_id").alias("distinct_orders"),
        F.sum(F.col("order_id").isNull().cast("long")).alias("null_keys"),
        F.sum(F.col("amount_minor").isNull().cast("long")).alias("null_amount"),
    )

source_profile = profile(source)
target_profile = profile(target)

source_keys = source.select("order_id").distinct()
target_keys = target.select("order_id").distinct()

missing_ids = source_keys.join(
    target_keys, ["order_id"], "left_anti"
)
unexpected_ids = target_keys.join(
    source_keys, ["order_id"], "left_anti"
)

source_amounts = source.groupBy("currency").agg(
    F.sum("amount_minor").alias("amount_sum")
)
target_amounts = target.groupBy("currency").agg(
    F.sum("amount_minor").alias("amount_sum")
)

# Bổ sung so giá trị theo key, schema, policy, snapshot fence
# và consumer quality gates trước khi chuyển production.
~~~

**Không dùng một DataFrame đọc bảng động ở hai thời điểm khác nhau để kết luận parity.** Ghim input snapshot/version, record run metadata và kiểm tra cùng logical cutoff. Với dữ liệu lớn, COUNT(DISTINCT) tốn tài nguyên; các phép approximate chỉ nên dùng cho giám sát ban đầu khi nghiệm thu yêu cầu độ chính xác.

## 14. DataOps và hồ sơ migration có thể truy vết

Mỗi cuộc di chuyển quan trọng nên được vận hành như **một release của data product**, có source, artifact, cấu hình, dữ liệu và bằng chứng nghiệm thu.

### 14.1. Release và migration manifest

~~~yaml
migration:
  id: MIG-ORDERS-2026-04
  state: CANDIDATE_VALIDATION
  source:
    catalog: catalog_a
    table: sales.orders
    snapshot_ref: "snapshot://orders/881"
    cdc_position_ref: "cdc://orders/L0"
  target:
    catalog: catalog_b
    table: migration_candidate.orders
    table_format: iceberg
  execution:
    artifact_digest: "sha256:ARTIFACT_DIGEST_PLACEHOLDER"
    config_revision: migration-config-17
    contract_ref: "orders:3.2.0"
    wave_id: import-orders-01
  gates:
    - input_snapshot_integrity
    - schema_and_contract
    - unique_keys_and_row_parity
    - update_delete_tombstone
    - tenant_policy_negative_tests
    - dbt_and_consumer_smoke
    - recovery_rpo_rto
  approvals:
    data_owner: pending
    security_owner: pending
    oncall: pending
  rollback:
    old_read_endpoint: "source://orders-serving"
    write_fence_required: true
~~~

**Chỉ là schema minh họa.** Khi vận hành phải thay placeholder bằng giá trị thực, xác minh digest/checksum và snapshot trước khi chạy. Giữ log **run ID, input/output snapshot, business interval, CDC fence, owner approvals và kết quả test**.

### 14.2. State machine

~~~text
INVENTORIED
  -> POC_PASSED
  -> SNAPSHOT_EXPORTED
  -> CANDIDATE_IMPORTED
  -> CDC_CATCHUP
  -> RECONCILED
  -> APPROVED
  -> CANARY_CUTOVER
  -> FULL_CUTOVER
  -> OBSERVED
  -> CLOSED

PAUSED/FAILED -> INVESTIGATING -> REVISED_PLAN -> REAPPROVED
~~~

Một bảng được copy thành công không phải trạng thái **CLOSED**. Sau cutover phải xác minh **actual permissions, data freshness, quality, lineage, consumer outputs và cost** qua các chu kỳ nghiệp vụ thích hợp.

### 14.3. Metric migration nên theo dõi

| Metric | Ý nghĩa | Cần cảnh báo khi |
| --- | --- | --- |
| Bytes exported/imported | Tiến độ dữ liệu vật lý | Import lệch manifest hoặc checksum |
| Snapshot/CDC coverage | Tập record và sequence đã được xử lý | Có gap hoặc version conflict |
| CDC catch-up lag | Độ trễ theo source sequence/time | Không đạt ngưỡng trước cutover |
| Missing/unexpected keys | Độ đúng dataset | Vượt sai số đã duyệt |
| Business amount difference | Khác biệt tổng theo currency/date | Không đạt contract |
| IAM negative test failures | Rủi ro lộ dữ liệu | Bất kỳ failure trên scope trọng yếu |
| Downstream p95/freshness | Khả năng phục vụ consumer | Vi phạm SLO |
| Cost per wave | Chi phí chuyển từng đợt | Bất thường hoặc vượt budget |
| Replay/restore time | Bằng chứng recovery | Không đáp ứng RPO/RTO |

## 15. Bài thực hành: đánh giá rời warehouse và catalog

### 15.1. Bối cảnh giả định

Nhóm Data Engineering dự định chuyển data product đơn hàng từ nền **A** sang nền **B**. Tất cả con số chỉ dành cho bài tập, **không phải bảng giá của nhà cung cấp thực tế**.

| Tài sản | Lượng byte vật lý phải chuyển |
| --- | ---: |
| orders | 20 TiB |
| customers | 3 TiB |
| order_items | 1 TiB |
| **Tổng** | **24 TiB** |

**Giả định tính toán:**

1. **24 TiB** là lượng dữ liệu vật lý thực chuyển sau nén và áp retention. **1 TiB = 1.024 GiB**, **1 GiB = 2^30 byte**.
2. Phí egress là **0,065 USD/GiB** trên toàn lượng chuyển.
3. Đường truyền hiệu dụng **800 megabit/giây liên tục**, với 1 megabit = 10^6 bit; bỏ qua overhead, import/export và retry khi tính thời gian truyền lý tưởng.
4. Nhân công chuyển code và kiểm thử **80 giờ × 45 USD/giờ**.
5. Chi phí vận hành song song **900 USD**, API/request/công cụ chuyển **120 USD**.
6. Dự phòng rủi ro **15% của bốn khoản trực tiếp**: egress, nhân công, song song, API/request.
7. Sau chuyển, nếu cả hai nền đáp ứng **cùng SLO và chất lượng**, tiết kiệm vận hành ròng **1.200 USD/tháng**.
8. Nguồn có **600 GiB thay đổi hợp lệ mỗi ngày** trong giai đoạn chuyển, bao gồm update/delete. Yêu cầu sau cutover: **RPO không quá 15 phút** đối với ingestion, không mất bản ghi hợp lệ.
9. Bảng orders có **row-level access theo tenant_id**, một số dbt models dùng stored procedures của A, và có transaction deletes trong table metadata.

### 15.2. Nhiệm vụ

1. Tính tổng GiB cần chuyển và phí egress.
2. Tính thời gian truyền lý tưởng tối thiểu bằng giây, giờ và ngày. Tại sao nó không phải thời gian hoàn thành migration chắc chắn?
3. Tính chi phí trực tiếp, dự phòng 15% và tổng dự toán trong phạm vi giả định.
4. Tính số tháng hòa vốn với tiết kiệm ròng 1.200 USD/tháng. Nếu thực tế chỉ tiết kiệm ròng 900 USD/tháng, kết quả thay đổi thế nào?
5. Vì sao cần snapshot nhất quán + CDC khi nguồn tăng 600 GiB/ngày, thay vì copy một lần rồi chuyển consumer?
6. File Parquet chuyển đủ checksum đã đủ chứng minh **orders table** đúng chưa? Nêu ít nhất bốn kiểm tra khác.
7. Đề xuất ba hard gates trước cutover (ít nhất một về quyền và một về data quality), và hai bài thử phục hồi.
8. Nếu stored procedure của A không được B hỗ trợ, cần xử lý và thử như thế nào?
9. Nếu writer đã chuyển sang B và có các bản ghi mới chỉ tồn tại tại B, có thể rollback về A chỉ bằng đổi connection string không? Giải thích.
10. Nêu dữ liệu/bằng chứng phải có trong hồ sơ phê duyệt go/no-go của data product.

### 15.3. Hướng dẫn tự đối chiếu

**Câu 1.** Tổng dung lượng:

\[
24\times1024 = 24.576\ \mathrm{GiB}
\]

Phí egress:

\[
24.576\times0{,}065 = \boxed{1.597{,}44\ \mathrm{USD}}
\]

**Câu 2.** 24 TiB = \(24\times2^{40}\) byte, tổng bit \(24\times2^{40}\times8\). Tốc độ 800.000.000 bit/giây:

\[
T=\frac{24\times2^{40}\times8}{800.000.000}
\approx263.883\ \mathrm{giây}
\approx73{,}30\ \mathrm{giờ}
\approx3{,}05\ \mathrm{ngày}
\]

Đây là **cận dưới theo mô hình băng thông hữu dụng**, chưa gồm đọc nguồn, xuất, nhập, giới hạn request/IO, retry, schema conversion, CDC catch-up, đối soát và cutover approval.

**Câu 3.** Nhân công \(80\times45=3.600\) USD. Tổng chi phí trực tiếp:

\[
1.597{,}44+3.600+900+120
=6.217{,}44\ \mathrm{USD}
\]

Dự phòng = \(6.217{,}44\times15\%=932{,}616\) USD, làm tròn **932,62 USD**. Tổng dự toán:

\[
\boxed{7.150{,}06\ \mathrm{USD}}
\]

Không bao gồm các chi phí không có trong giả định.

**Câu 4.** Với 1.200 USD tiết kiệm mỗi tháng:

\[
7.150{,}06/1.200\approx5{,}96\ \mathrm{tháng}
\]

Trong mô hình, sau **tháng thứ 6** tổng tiết kiệm tích lũy vượt migration cost. Với 900 USD/tháng:

\[
7.150{,}06/900\approx7{,}94\ \mathrm{tháng}
\]

Tương ứng **tháng thứ 8**. Phải dùng mức tiết kiệm ròng, không dùng phần chênh chưa trừ phí nền mới/nhân công.

**Câu 5.** Sau khi snapshot tại ranh giới \(L_0\), nguồn còn thay đổi: đơn mới, cập nhật và tombstone/xóa. Cần xuất snapshot nhất quán với vị trí log, apply CDC theo sequence đến fence \(L_1\), bảo đảm idempotency/ordering và đối soát trước cutover. Với retention không đủ hoặc CDC gap không giải thích được, **No-Go**.

**Câu 6.** **Chưa đủ.** Cần kiểm tra live snapshot và deletes, row-level ID/value parity, decimal/timezone/schema, tổng theo currency/date, row-level tenant policy, lineage/catalog, late CDC và consumer smoke. File hash chứng minh bytes đã copy, không chứng minh transaction semantics hoặc quyền.

**Câu 7.** Gợi ý hard gates: **tenant A không đọc được dữ liệu tenant B**; **không có missing/unexpected business keys ngoài quy tắc** và delete/tombstone được áp dụng; **business reconciliation/schema contract đạt**. Recovery: mô phỏng worker hoặc control-plane failure và đo RTO/RPO; restart/replay CDC sau interruption và xác minh không trùng/mất cập nhật.

**Câu 8.** Inventory logic, tham số, data contracts và output của stored procedure; viết lại bằng SQL/dbt macros/Spark hoặc adapter phù hợp với B, tạo fixtures chứa NULL, decimal, timezone, update/delete, so theo key/value, đo latency/cost rồi release với version/test. Không coi SQL compile thành công là đủ.

**Câu 9.** **Không.** A có thể thiếu các thay đổi mới chỉ ghi ở B. Rollback tùy tiện sẽ mất hoặc làm sai dữ liệu; cần **write fence, reverse replication hoặc cơ chế đồng bộ ngược được kiểm chứng, conflict resolution và reconciliation** trước khi chuyển lại.

**Câu 10.** Cần **dependency/consumer inventory, source snapshot ID và CDC sequence/fence, source/target table formats, schema contract, code artifact/config versions, manifest và checksums, row/semantic differences, IAM/policy tests, RPO/RTO drill, observed lag, SLO/quality results, costs, approvals và rollback runbook**.

## 16. Lựa chọn chiến lược: chuyển, giữ hay hybrid?

| Lựa chọn | Khi nào phù hợp | Điểm phải xác minh |
| --- | --- | --- |
| **Giữ nền hiện tại** | SLO đạt, switching cost cao, chưa có yêu cầu cấp bách | Vẫn diễn tập export và cập nhật exit plan định kỳ |
| **Chuyển toàn bộ data product** | PoC chứng minh equivalence và lợi ích lớn | Snapshot+CDC, IAM, cutover, rollback |
| **Chuyển theo lớp** | Storage/compute/catalog có ranh giới rõ | Network, cross-platform transaction và metadata |
| **Hybrid dài hạn** | Có workload cần tính năng riêng hoặc data residency khác | RACI, lineage, cost, security giữa các nền |
| **Tái thiết kế trước khi chuyển** | Metadata/history thiếu, CDC không thể catch-up | Chuẩn hóa contract, snapshot và source of truth |

Hybrid không mặc nhiên giảm lock-in: dùng hai control plane có thể làm **chi phí mạng, IAM, lineage và incident tăng**, đồng thời tạo lock-in vào connector trung gian. Nên định rõ ranh giới và thời hạn tồn tại của hybrid theo TCO/SLO, không để “giải pháp tạm” trở thành trạng thái không ai quản trị.

## 17. Checklist nghiệm thu và runbook

### 17.1. Trước migration

- [ ] Chốt data product, owner, consumer, criticality và SLO/RPO/RTO.
- [ ] Inventory đủ nguồn → bronze → silver → gold → BI/ML/API.
- [ ] Đánh giá format/protocol/catalog, SQL/UDF, IAM, streaming state.
- [ ] Xác nhận PII, data residency, retention, xóa dữ liệu và quyền export.
- [ ] Ghim snapshot/CDC sequence, artifact, config, schema/contract.
- [ ] Ước lượng bytes thực, egress, thời gian, nhân công, double-run, retry.
- [ ] PoC trên bảng có update/delete/schema evolution và hard policy gates.
- [ ] Có cutover fence, owner phê duyệt, canary và rollback design.

### 17.2. Trong migration

- [ ] Candidate chưa phục vụ ngoài phạm vi thử nghiệm.
- [ ] Snapshot và CDC handshake không bỏ khoảng hoặc nhân đôi thay đổi.
- [ ] Mỗi wave có run ID, artifact, input/output snapshot, checksum/evidence.
- [ ] Row-level/schema/business quality PASS.
- [ ] Negative IAM/tenant/PII tests PASS.
- [ ] CDC lag, p95 serving/query, quota và cost trong giới hạn đã duyệt.
- [ ] Không có dual-write không kiểm soát hoặc replay side effects.

### 17.3. Sau cutover

- [ ] Consumer BI/ML/API đọc đúng endpoint với quyền và output tương đương.
- [ ] dbt, Spark, DAG, logging, lineage và monitor đều hoạt động.
- [ ] Có bằng chứng RPO/RTO/replay/backup restore phù hợp.
- [ ] Theo dõi qua những chu kỳ nghiệp vụ đại diện, không đóng ngay khi copy xong.
- [ ] Cửa sổ rollback và nguồn có thẩm quyền được công bố.
- [ ] Thu hồi quyền, xóa bản sao và kết thúc hợp đồng nguồn chỉ theo approval/retention.

## 18. Những sai lầm thường gặp

1. **Coi Parquet export là toàn bộ portability:** transaction, catalog, ACL và source log vẫn có thể bị khóa.
2. **Copy cả thư mục lakehouse:** file đã delete logic hoặc chưa commit có thể xuất hiện trở lại.
3. **Không kiểm tra table protocol version:** cùng format nhưng engine mới không hiểu write/delete.
4. **Chỉ so COUNT/SUM:** thiếu/thừa và sai giá trị có thể bù trừ.
5. **Không kiểm tra decimal, NULL, timezone:** báo cáo đúng số dòng nhưng sai ngữ nghĩa.
6. **Tưởng cùng Spark artifact nghĩa là cùng kết quả:** runtime/connector/config có thể khác.
7. **Tin dbt compile thành công là đủ:** adapter và SQL dialect có thể đổi semantics.
8. **Mang offset Kafka nguyên sang broker mới:** offset/partition phụ thuộc nguồn.
9. **Snapshot không ghim CDC fence:** có thể gây lỗ hổng hoặc trùng giao dịch.
10. **Quên deletes/tombstones:** có thể khôi phục dữ liệu đã bị xóa hợp lệ.
11. **Kiểm tra IAM bằng admin:** bỏ sót lộ dữ liệu liên tenant.
12. **Tính mỗi egress mà bỏ import/validation/dual-run/nhân công:** TCO bị đánh giá thấp.
13. **Dùng tốc độ mạng danh nghĩa để hứa ngày cutover:** không tính retry và giới hạn nguồn/đích.
14. **Cho phép hai writer độc lập không có conflict resolution:** rollback trở nên khó hoặc bất khả thi.
15. **Nghĩ rollback chỉ đổi URL:** dữ liệu mới ở B không tự nằm ở A.
16. **Bỏ quên lineage, audit, catalog mapping:** dữ liệu có thể đọc nhưng không thể quản trị.
17. **Không xác định consumer ẩn:** dashboards, exports và feature caches vẫn đọc nền cũ.
18. **Giữ snapshots vô thời hạn:** làm tăng chi phí và có thể vi phạm retention.
19. **Thử PoC chỉ trên sample sạch:** không kiểm tra update/delete, late event, recovery và permission.
20. **Để giá rẻ bù vi phạm hard constraint:** quyền, residency và chất lượng không được bỏ qua.

## 19. Câu hỏi ôn tập

1. Vendor lock-in khác portability và interoperability như thế nào?
2. Vì sao một data lake dùng file mở vẫn có thể phụ thuộc vào catalog và transaction format?
3. Tại sao copy tất cả Parquet file có thể làm hồi sinh các bản ghi đã xóa?
4. Liệt kê bốn loại metadata cần chuyển bên cạnh dữ liệu vật lý.
5. Những khác biệt SQL nào dễ làm lệch tổng tiền và business date?
6. Vì sao cùng Spark artifact digest chưa đủ chứng minh output tương đương?
7. Snapshot+CDC cần ranh giới nhất quán ra sao, và khi nào MAX(updated_at) không thể thay CDC sequence?
8. Có thể chuyển checkpoint streaming như copy một file bình thường không? Vì sao?
9. Làm thế nào kiểm tra row-level policy sau migration mà không dựa vào tài khoản admin?
10. Checksum file khác row-level parity thế nào khi chuyển đổi định dạng?
11. Những chi phí nào thường bị quên khi tính hòa vốn migration?
12. Vì sao writer cutover khiến rollback khó hơn reader cutover?
13. Nếu RPO là 15 phút mà snapshot ban đầu mất ba ngày, làm sao bảo vệ thay đổi trong khi copy?
14. Hybrid có thể làm tăng lock-in ở những lớp nào?
15. Hồ sơ go/no-go cần những bằng chứng nào để owner tin dữ liệu, quyền và SLO đã được giữ?

**Ghi nhớ:** Khả năng di chuyển dữ liệu không dừng ở **xuất được file**. Cần kiểm chứng **ngữ nghĩa bảng, lịch sử update/delete, metadata, SQL/runtime, streaming state, IAM, lineage, consumer và khả năng phục hồi**. Đánh giá phụ thuộc nhà cung cấp tốt phải có **phạm vi, TCO, PoC, snapshot + CDC, candidate, reconciliation, cutover fence và rollback window**. Khi các lớp này được đo và truy vết, Data Engineering mới có thể lựa chọn nền tảng theo giá trị và rủi ro thực, thay vì bị ràng buộc bởi những phụ thuộc chưa được phát hiện.
