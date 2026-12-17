# Kiểm tra tính tương thích của phiên bản engine, connector và table format

Một bảng lakehouse có thể đọc bình thường ở Spark hôm nay nhưng lỗi sau khi một job khác bật tính năng mới của table format. Một connector Kafka có thể tải được nhưng xung đột thư viện của runtime; một engine SQL có thể đọc snapshot cũ mà không hiểu cách biểu diễn dữ liệu vừa được writer nâng cấp; hoặc job Spark Streaming khởi động được nhưng không thể phục hồi checkpoint đã lưu trước đó. Những lỗi này thường không được phát hiện bằng việc kiểm tra riêng lẻ rằng “engine đã được cài” hay “connector có đúng tên”.

**Kiểm tra tương thích phiên bản** là quá trình xác nhận **toàn bộ đường đọc, biến đổi, ghi, giao dịch, catalog và phục hồi** còn hoạt động với *đúng tập tính năng dữ liệu đang được sử dụng*. Bài học thuộc chương **Hạ tầng nền tảng** của module **DATA_ENGINEERING**: thiết kế warehouse/lakehouse, ingestion batch/stream, Spark, dbt, điều phối, kiểm thử chất lượng, lineage và vận hành DataOps.

Ví dụ dưới đây có hai loại: (1) ví dụ khái niệm về những công cụ phổ biến như Spark, Delta Lake, Apache Iceberg, Apache Hudi, Kafka và dbt; (2) một **ma trận phiên bản giả định R1/R2, C1/C2, P1/P2** phục vụ bài tập. Các mã R1/C1/P1 **không phải phiên bản thật hoặc tuyên bố hỗ trợ chính thức**. Với dự án thực, luôn đối chiếu tài liệu tương thích của **đúng engine, connector, runtime, table format và nhà cung cấp** được triển khai.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Xác định các trục phiên bản cần kiểm tra: engine, runtime, ngôn ngữ, connector, catalog, protocol/table feature, client, checkpoint và thư viện phụ thuộc.
2. Phân biệt **đọc được**, **ghi được**, **sửa metadata được**, **streaming phục hồi được** và **thực thi đúng ngữ nghĩa**.
3. Lập ma trận tương thích có bằng chứng, phạm vi workload, phiên bản hiện tại/đề xuất, capability, owner và trạng thái kiểm chứng.
4. Thiết kế bộ kiểm thử cho schema evolution, table protocol, snapshot, ghi đồng thời, CDC, streaming, quyền và dữ liệu thực tế.
5. Lập kế hoạch nâng cấp theo thứ tự giảm rủi ro, bảo vệ các reader cũ, data contract và khả năng rollback.
6. Phân tích tình huống một writer muốn kích hoạt table feature mới trong khi consumer vẫn dùng connector cũ.

## 2. “Tương thích” không phải một giá trị đúng/sai duy nhất

Một hệ thống cần nhiều loại tương thích ở các ranh giới khác nhau:

| Lớp | Ví dụ thành phần | Câu hỏi kiểm chứng |
|---|---|---|
| **Runtime** | JVM/Java, Scala, Python, hệ điều hành, image, Hadoop/client library | Binary ABI, thư viện native và bản runtime có hoạt động cùng nhau không? |
| **Engine** | Spark SQL, Spark Structured Streaming, Trino, Flink, warehouse engine | Engine có thực thi đúng cú pháp, planner, join và semantics không? |
| **Connector/adapter** | Spark table connector, Kafka source/sink, JDBC driver, dbt adapter | Connector hỗ trợ đúng API/runtime và giao thức phía còn lại không? |
| **Storage file format** | Parquet, ORC, Avro, JSON | Có hiểu logical type, schema và encoding của file đã ghi không? |
| **Transactional table format** | Delta Lake, Iceberg, Hudi | Có hiểu metadata/log/manifest, transaction và những feature đã kích hoạt không? |
| **Catalog/metastore** | Hive Metastore, REST catalog, cloud catalog, namespace | Có phân giải đúng identifier, quản lý metadata, cập nhật atomically và xác thực không? |
| **Data contract** | Schema nguồn, enum, timezone, primary key, CDC semantics | Đọc được dữ liệu có còn đồng nghĩa đúng nghiệp vụ không? |
| **Operational state** | Checkpoint, offsets, state store, snapshot, writer lock | Có thể tiếp tục chạy, replay hoặc rollback mà không mất/trùng dữ liệu không? |
| **Security & governance** | IAM, row/column policy, encryption, audit | Connector mới có vô tình bỏ qua quyền hoặc mất metadata truy vết không? |

**Chỉ qua được bài kiểm tra kết nối là chưa đủ.** Ví dụ, JDBC kết nối được warehouse nhưng driver không trả đúng kiểu `DECIMAL(38, n)` cho một trường tài chính; Spark đọc được file nhưng xử lý timestamp lệch timezone; hoặc bảng mở được từ engine A nhưng việc ghi bằng A kích hoạt tính năng mà reader B chưa hỗ trợ.

### 2.1. Đọc, ghi và quản trị có quyền năng khác nhau

Một thành phần có thể:

- **READ:** quét bảng đã tồn tại, hiểu metadata và trả kết quả chính xác.
- **WRITE:** thêm dữ liệu mới, ghi transaction và metadata theo protocol được các bên đồng ý.
- **ALTER/EVOLVE:** thay schema, partition spec, table properties, feature hoặc metadata.
- **STREAM:** liên tục đọc/ghi có state, xử lý checkpoint/offset và resume chính xác.
- **TIME TRAVEL/ROLLBACK:** đọc snapshot lịch sử hoặc khôi phục theo cơ chế được table format hỗ trợ.

Không thể suy ra `WRITE=PASS` từ `READ=PASS`, hoặc suy ra `STREAM_RESUME=PASS` từ `BATCH_READ=PASS`. Một writer có thể tạo protocol/feature vượt khả năng của reader cũ; một query batch có thể đọc được snapshot mới nhưng checkpoint streaming hoặc nguồn incremental có yêu cầu khác.

## 3. Xây bản đồ đường đi dữ liệu và phiên bản

Giả sử producer gửi sự kiện đơn hàng vào Kafka, Spark Streaming chuẩn hóa và ghi Silver, dbt tạo Gold, hai consumer dùng Spark batch và engine SQL:

```mermaid
flowchart LR
    K["Kafka brokers<br/>API + auth + topic contract"] --> SC["Spark source connector<br/>Kafka client + Scala/JVM"]
    SC --> S["Spark Streaming<br/>Runtime + checkpoint"]
    S --> TC["Table writer connector<br/>Table format features"]
    TC --> CAT["Catalog + table metadata<br/>Snapshots / commits"]
    CAT --> SIL["Silver lakehouse table"]
    SIL --> B["dbt adapter + warehouse engine"]
    B --> GOLD["Gold tables / semantic serving"]
    SIL --> R["Reader Spark / SQL engine<br/>khác phiên bản"]
    GOLD --> BI["Dashboard / API"]
    OPS["CI matrix + tests + lineage"] -.-> SC
    OPS -.-> TC
    OPS -.-> CAT
    OPS -.-> R
    OPS -.-> B
```

Mỗi mũi tên thể hiện **một hợp đồng tương thích cần kiểm chứng**. Một thay đổi ở phần viết Silver có thể ảnh hưởng cả Spark reader, engine SQL, dbt và luồng streaming ngay cả khi mã SQL của các consumer không đổi.

### 3.1. Inventory tối thiểu

| Trường | Ví dụ cần lưu | Ý nghĩa |
|---|---|---|
| Workload/owner | `orders-stream`, Data Engineering | Ai chịu trách nhiệm nâng cấp và xử lý sự cố? |
| Vai trò | `reader`, `writer`, `streaming-writer`, `catalog-admin` | Capability bắt buộc |
| Engine/runtime | Spark release, image digest, JVM/Scala/Python versions | Tái hiện đúng môi trường |
| Connector | Artifact coordinates, version/hash, adapter version | Biết chính xác thư viện đang dùng |
| Table | Catalog, namespace, table ID, table format, metadata version | Xác định đối tượng và trạng thái |
| Table features | Feature/protocol đã kích hoạt, schema/partition/delete/CDC features | Đủ thông tin thay vì chỉ lưu “format=Delta” |
| Data contract | Schema/semantic version, thời gian, đơn vị, quyền | Chặn thay đổi dữ liệu âm thầm |
| Checkpoint/offset | Loại state, vị trí, phiên bản và điểm khôi phục đã xác nhận | Phục hồi streaming |
| Evidence | Tài liệu version, CI result, run ID, test data/snapshot | Chứng minh trạng thái PASS |

**Version inventory phải chỉ tới artifact triển khai thực tế** (image digest, JAR hash, Python wheel/lockfile, SQL engine service release). Ghi “Spark 3.x” hoặc “Delta mới nhất” quá mơ hồ để tái hiện một lỗi tương thích.

## 4. Hiểu sâu khả năng tương thích của table format

Một bảng lakehouse không chỉ gồm các file Parquet. Với table format có quản lý transaction, engine phải hiểu **metadata và quy tắc commit** để thấy một snapshot nhất quán.

### 4.1. Storage file format khác transactional table format

| Lớp | Ví dụ | Vấn đề tương thích |
|---|---|---|
| **File encoding** | Parquet, Avro, ORC | Logical types, precision, timestamp encoding, nested schema, compression codec |
| **Table metadata/protocol** | Delta transaction log; Iceberg metadata/manifest; Hudi timeline/file groups | Commit protocol, snapshot, schema/partition evolution, reader/writer capability |
| **Catalog** | Tên bảng, namespace, pointer tới metadata và quyền | Lookup, auth, catalog implementation và cập nhật metadata |
| **Compute connector** | Engine plugin/reader/writer | Đọc file đúng snapshot, áp delete, ghi transaction và xử lý error |

Đọc trực tiếp file Parquet nằm dưới đường dẫn của một bảng transactional có thể bỏ qua tombstone/delete files, transaction log, compaction, schema hoặc snapshot hiện hành. **Không thay thế table reader bằng `spark.read.parquet(path)` chỉ để né lỗi connector** khi mục tiêu là đọc dữ liệu nhất quán của bảng.

### 4.2. Delta Lake: protocol và table features

Ở Delta Lake, metadata/protocol mô tả yêu cầu đối với reader/writer, bao gồm các tính năng của bảng khi được kích hoạt. Những điểm cần kiểm tra:

1. Bảng hiện dùng **reader/writer protocol** và table features nào?
2. Mỗi engine/connector thực tế có hỗ trợ **từng feature** cần đọc/ghi không?
3. Việc bật một tính năng có nâng yêu cầu đọc hoặc ghi đối với consumer cũ không?
4. Có thay đổi cách dùng `DELETE`, `UPDATE`, merge, change data feed, schema evolution hoặc column mapping không?
5. Có thủ tục **bỏ feature/hạ protocol** được hỗ trợ cho **đúng tính năng và phiên bản** không? Không giả định quay về Git commit cũ sẽ tự hạ protocol trên bảng.

Chỉ số `minReaderVersion`/`minWriterVersion` là thông tin cần xem, nhưng trong các chế độ có **table features** phải kiểm tra danh sách feature thực và khả năng hỗ trợ, không so sánh mỗi số phiên bản rồi kết luận tương thích. **Một lần thay protocol/feature có thể không đảo ngược đơn giản**, dù dữ liệu vẫn nhìn thấy từ writer mới.

### 4.3. Apache Iceberg: metadata, spec version và delete semantics

Với Iceberg, cần xác định **format version, table metadata, manifest, partition specs và những đặc tính được sử dụng**. Khả năng của reader/writer không chỉ phụ thuộc “có hỗ trợ Iceberg”:

- Reader có hiểu **delete files/row-level operations** được ghi bởi writer không?
- Có hỗ trợ schema evolution, field identity, partition spec evolution và kiểu dữ liệu liên quan không?
- Engine và catalog dùng cùng metadata location/pointer và cùng semantics khi commit không?
- Các job streaming hoặc incremental scan có hiểu thay đổi snapshot/operation mà chúng phải xử lý không?
- Nếu nâng table format version hoặc bật feature mới, reader cũ có còn trong danh sách tương thích chính thức không?

Một writer ghi thành công snapshot Iceberg mới không chứng minh **mọi** engine SQL khác đều hiểu đầy đủ delete semantics. Kiểm thử phải đọc kết quả sau insert, update, delete và compaction qua **từng reader thực tế**, không chỉ qua writer.

### 4.4. Apache Hudi: table version, kiểu bảng và dịch vụ nền

Với Hudi, cần kiểm tra table version/timeline, kiểu lưu trữ, file groups, khả năng đọc **Copy-On-Write** và **Merge-On-Read** theo đường đọc đang dùng, cùng các chức năng compaction/cleaning/indexing nếu đã bật. Một reader chỉ hiểu bản base file có thể không thấy cùng trạng thái dữ liệu như reader hỗ trợ đọc toàn bộ timeline/log records của một bảng Merge-On-Read.

Không suy rằng **tên file Parquet đọc được** đồng nghĩa đã đọc đúng snapshot của Hudi. Cần dùng connector/table reader phù hợp và đối chiếu kết quả sau upsert, delete, incremental read, compaction và cleaner.

### 4.5. Thay đổi schema không phải lúc nào cũng chỉ là thay cột

| Thay đổi | Câu hỏi tương thích | Bài kiểm thử tối thiểu |
|---|---|---|
| Thêm nullable column | Reader có chấp nhận schema mới? Consumer có đang dùng `SELECT *` hoặc schema cố định? | Đọc data cũ/mới, test contract và BI |
| Đổi tên cột | Engine và format hỗ trợ rename theo ID/metadata hay coi như drop+add? | Dữ liệu lịch sử, query cũ, semantic layer |
| Đổi kiểu số/timestamp | Có mất precision, đổi timezone, overflow hoặc conversion behavior? | Giá trị biên, NULL, số thập phân, DST nếu liên quan |
| Thay partition spec | Reader có đọc cùng lúc dữ liệu cũ/mới theo spec khác nhau? | Scan cả snapshot, pruning, backfill |
| Upsert/delete | Reader có áp đúng delete/update semantics? | Đối soát dữ liệu trước/sau, read across engines |
| Bật compression/encryption mới | Runtime/connector có codec, key/identity và logic phù hợp? | Read/write dữ liệu thực, quyền, recovery |
| Đổi retention/cleanup | Snapshot/offset cũ cần cho rollback hoặc streaming còn tồn tại? | Time travel, reader dài hạn, checkpoint recovery |

Ngay cả khi thay đổi schema được engine cho phép, nó vẫn có thể **phá data contract và ngữ nghĩa nghiệp vụ**. Tương thích vật lý và tương thích producer–consumer phải được phê duyệt riêng.

## 5. Connector và adapter: thứ dễ lỗi ngay cả khi engine không đổi

### 5.1. Spark connector: Scala/JVM, dependency và classpath

Một connector Spark thường được phân phối dưới dạng artifact JAR với những ràng buộc tương thích quan trọng:

- **Phiên bản Spark và API** mà connector được build/test.
- **Scala binary version** thể hiện trong tên artifact của một số package, nếu có. Không tự lấy artifact build cho Scala binary khác.
- **JVM/Java version**, Hadoop/client libraries, native libraries và image/container architecture phù hợp với runtime.
- **Dependency transitive** như Jackson, Guava, Netty, client cloud storage, Kafka client; xung đột classpath có thể gây `NoSuchMethodError`, `ClassNotFoundException`, `AbstractMethodError` hoặc lỗi serialization.
- **Phương thức phân phối JAR** tới driver và executors; code chạy trên driver chưa chắc đã có thư viện ở executor.

Ví dụ **mẫu khai báo artifact**, không phải tọa độ package đã được xác minh:

```text
Spark runtime:
  spark_version: <exact-supported-release>
  scala_binary_version: <runtime-scala-binary>
  java_version: <supported-java-release>
Table connector artifact:
  group: <vendor-or-project>
  artifact: <connector-name>_<scala-binary>
  version: <tested-connector-version>
  checksum: <artifact-sha256>
```

Đây là mô hình kiểm kê; các placeholder phải được thay bằng phiên bản/artifact thật trước khi triển khai. Không tải một JAR “mới nhất” vào cluster production chỉ để xử lý lỗi tạm thời mà chưa kiểm tra dependency tree và tương thích với runtime.

### 5.2. Kafka source/sink và streaming

Với Spark Structured Streaming đọc Kafka, có ít nhất các lớp:

1. Broker/API Kafka và cơ chế xác thực TLS/SASL, ACL.
2. Kafka client version và Spark Kafka integration connector phù hợp.
3. Topic/partition, schema registry/serialization và data contract của sự kiện.
4. Offset/checkpoint và cơ chế commit/progress của streaming query.
5. Sink table format, transaction và idempotency khi ghi.

Một nâng cấp connector có thể đọc được sự kiện mới nhưng vẫn làm thay đổi cách xử lý lỗi, retry, offset, phân vùng hoặc lập kế hoạch. **Broker đang hoạt động bình thường không chứng minh sink đúng**; cần test replay, duplicate handling, late events, schema version và khả năng resume sau restart.

### 5.3. JDBC/ODBC, dbt adapter và BI engine

| Thành phần | Vấn đề thường gặp | Kiểm chứng |
|---|---|---|
| **JDBC/ODBC driver** | TLS/SSL, auth, timezone, precision của DECIMAL, kiểu dữ liệu mới, driver protocol | Kết nối + đọc/ghi các kiểu dữ liệu biên + kiểm thử quyền |
| **dbt Core + adapter** | Tính tương thích bản phát hành, macro dispatch, SQL dialect, materialization, catalog | `dbt parse`/compile/build, data tests, incremental regression |
| **Warehouse SQL engine** | Hỗ trợ snapshot/table feature, optimizer, quyền, commit | Query giống nhau qua các snapshot; plan và kết quả |
| **Semantic/BI client** | Cột bị rename, kiểu timestamp, ngữ nghĩa NULL, cache | Contract tests, dashboard/API smoke tests, quyền |

Không ép phiên bản dbt adapter theo một số hiệu duy nhất; phải đối chiếu **ma trận hỗ trợ chính thức của adapter đối với dbt Core và backend**. Một project dbt compile thành công chỉ chứng minh phần nào của code path, chưa đủ xác nhận SQL thực chạy và dữ liệu đạt chất lượng.

### 5.4. Catalog là một mắt xích độc lập

Engine A và engine B có thể cùng “hỗ trợ table format X” nhưng dùng hai catalog khác nhau hoặc cách cấu hình khác nhau. Cần xác minh:

- Table identifier và namespace được phân giải tới **cùng một bảng và metadata location**.
- Catalog client, version/endpoint, authentication, authorization và các chính sách truy cập.
- Cơ chế **commit/locking/optimistic concurrency** của catalog và connector khi có nhiều writer.
- Hỗ trợ thay đổi schema, snapshots, namespace operations và table rename.
- Quyền metadata khác quyền object storage; một reader có quyền xem catalog nhưng không thể đọc file mã hóa.

Lỗi **catalog misconfiguration** có thể giống lỗi connector, nhưng việc trỏ sang một path khác để “đọc được dữ liệu” không đảm bảo snapshot hoặc quyền hợp lệ.

## 6. Nâng cấp runtime và checkpoint là hai bài toán khác nhau

Hệ thống batch thường có thể chạy lại từ một source snapshot đã chốt. Trong streaming, trạng thái đang chạy còn chứa checkpoint, offset, watermark, state store, cấu trúc phép tổng hợp và metadata lần chạy.

| Thay đổi | Rủi ro đối với streaming | Hành động |
|---|---|---|
| Patch runtime không đổi query logic | Thường thấp hơn, nhưng vẫn cần xác minh release notes và compatibility | Test resume từ checkpoint bản cũ và đối soát sink |
| Đổi Spark/connector major version | Thay API, serialization hoặc semantics xử lý | Chạy integration + replay/resume tests |
| Đổi operator stateful hoặc state schema | Checkpoint cũ có thể không tương thích hoặc tạo kết quả khác | Đọc hạn chế thay đổi state query, kế hoạch migration riêng |
| Đổi watermark/trigger/partition layout | Ảnh hưởng late events, throughput và thứ tự xử lý | Kiểm thử thời gian sự kiện và data SLO |
| Đổi sink table feature/protocol | Writer có thể nâng yêu cầu của các reader khác | Compatibility gate trên tất cả consumer |
| Đổi checkpoint location | Có thể phát sinh query mới từ trạng thái rỗng hoặc replay ngoài ý muốn | Không dùng rename checkpoint làm thủ thuật nâng cấp |

**Không mặc định checkpoint có thể chuyển ngang giữa các phiên bản**. Khả năng tương thích phụ thuộc query, connector và state store thực tế. Cũng không xem `foreachBatch` hoặc upsert sang hệ thống ngoài là exactly-once vô điều kiện; cần thiết kế idempotency theo batch ID/source key/sink transaction.

### 6.1. Định nghĩa các kiểu thử nghiệm phục hồi

- **Cold start:** khởi động từ dữ liệu nguồn còn lưu; kiểm tra đọc schema và ghi đích.
- **Warm resume:** dừng có kiểm soát phiên bản cũ, giữ checkpoint, khởi động phiên bản mới và tiếp tục.
- **Failure recovery:** tắt executor/driver giữa một lần xử lý, kiểm tra retry và sink không nhân đôi.
- **Replay/backfill:** tạo lại đầu ra từ source locator/snapshot và đối soát row count, khóa, các tổng nghiệp vụ.
- **Rollback runtime:** khởi động lại bản cũ sau khi bản mới đã ghi dữ liệu; chỉ PASS nếu bản cũ đọc được **table features, state và dữ liệu do bản mới tạo**, hoặc kế hoạch phục hồi đã được chấp thuận theo thiết kế.

Một lần chạy green trên môi trường staging mới **không chứng minh** khả năng warm resume từ checkpoint production đã tồn tại.

## 7. Xây ma trận khả năng tương thích có bằng chứng

Thay vì một bảng “Spark A ↔ Delta B: OK”, nên quản lý ma trận theo **workload × hành động × feature × phiên bản × môi trường**.

| Workload | Runtime/connector | Table & feature | Đọc | Ghi | Streaming resume | Bằng chứng |
|---|---|---|---|---|---|---|
| Ingestion writer | R1 / C1 (giả định) | P1 | PASS | PASS | PASS | CI job `ci-101` |
| Spark batch reader | R1 / C1 | P1 | PASS | N/A | N/A | Integration test `it-201` |
| Warehouse BI reader | B1 / A1 | P1 | PASS | N/A | N/A | BI smoke `bi-301` |
| Writer thử nghiệm | R2 / C2 | P2 | PASS | PASS | **Chưa kiểm tra** | CI `ci-102` |
| Warehouse BI reader | B1 / A1 | P2 | **FAIL** | N/A | N/A | Test feature `bi-302` |

**Tất cả R1, R2, C1, C2, P1, P2, B1, A1 và mã job trong bảng là hư cấu**. Cách suy luận có thể dùng trong dự án thật: writer mới PASS ghi P2 nhưng BI reader FAIL P2 thì **không được nâng cấp bảng phục vụ dùng chung** chỉ dựa trên kết quả writer.

### 7.1. Những trạng thái cần dùng

- `PASS`: đã có kiểm thử tương ứng với đúng version, môi trường/tập feature và kết quả mong đợi.
- `FAIL`: thử nghiệm hoặc tài liệu chính thức xác nhận không hỗ trợ/tạo kết quả sai.
- `UNKNOWN`: chưa có bằng chứng; với dependency critical, không coi là PASS.
- `N/A`: capability không thuộc vai trò của workload (ví dụ BI reader không có quyền ghi).
- `PASS_WITH_LIMITATION`: chỉ một phần feature/mode, phải mô tả chính xác điều kiện và rủi ro.

“Supported” trong vendor documentation và “tested in our deployment” là **hai loại bằng chứng khác nhau**. Nên lưu cả **nguồn tài liệu** (đúng release), **test run ID**, **snapshot dữ liệu**, **cấu hình** và **ngày kiểm tra**.

### 7.2. Đặc tả ma trận bằng YAML minh họa

```yaml
# Pseudocode DataOps; không phải manifest chuẩn của sản phẩm nào.
target:
  table: lakehouse.silver.orders
  format: format_example
  proposed_table_capability: P2
  environment: staging
  contract_version: 3

required_consumers:
  - id: orders-stream-writer
    runtime: R2
    connector: C2
    required_capabilities: [read_P2, write_P2, resume_checkpoint]
    critical: true
  - id: orders-batch-reader
    runtime: R2
    connector: C2
    required_capabilities: [read_P2]
    critical: true
  - id: finance-bi-reader
    runtime: B1
    connector: A1
    required_capabilities: [read_P2, correct_delete_semantics]
    critical: true

gates:
  block_unknown_critical: true
  require_semantic_reconciliation: true
  require_rollback_or_recovery_plan: true
```

Hệ thống gate nên lấy trạng thái kiểm thử tương ứng với **exact artifact**. Thay `connector: C2` nhưng thực tế image còn dùng C1 do cache/dependency resolution sẽ làm mất ý nghĩa của ma trận. Vì vậy phải thu thập hash của artifact và danh sách dependency thực đã đóng gói.

## 8. Minh họa kiểm tra capability bằng mã

Đoạn Python bên dưới minh họa **quy tắc ra quyết định**, không gọi cloud hoặc kết luận thật về Spark/Delta/Iceberg. Toàn bộ capability ở đây là dữ liệu bài tập:

```python
# Dữ liệu hư cấu: mỗi cặp runtime/connector có tập khả năng đã test PASS.
verified_capabilities = {
    ("R1", "C1"): {"read_P1", "write_P1"},
    ("R2", "C2"): {"read_P1", "write_P1", "read_P2", "write_P2"},
    ("B1", "A1"): {"read_P1"},
}

required = [
    ("stream_writer", "R2", "C2", {"write_P2"}),
    ("spark_reader", "R2", "C2", {"read_P2"}),
    ("finance_bi", "B1", "A1", {"read_P2"}),
]

failures = []
for workload, runtime, connector, features in required:
    supported = verified_capabilities.get((runtime, connector))
    if supported is None:
        failures.append((workload, "UNKNOWN", sorted(features)))
        continue
    missing = features - supported
    if missing:
        failures.append((workload, "FAIL", sorted(missing)))

if failures:
    print("BLOCK table upgrade")
    for item in failures:
        print(item)
else:
    print("CAPABILITY GATE PASS (still require integration tests)")
```

Kết quả dự kiến là `BLOCK table upgrade` vì `finance_bi` không có `read_P2` trong bộ capability được kiểm thử. Mã này **không tự động phát hiện** protocol thực hay connector phiên bản cụ thể; trong sản xuất phải thu thập từ inventory và kết quả test có nguồn gốc, kiểm chứng không bị sửa và gắn với commit/CI run.

Ngoài check tĩnh, vẫn phải có **read-after-write test trên engine/connector thật**. Capability PASS trong quá khứ không bảo đảm một deployment mới vẫn đúng khi thay JAR, catalog, IAM, encryption hoặc table feature.

## 9. Bộ kiểm thử tích hợp theo mức độ rủi ro

### 9.1. Lớp 1 — tĩnh và đóng gói

1. Kiểm tra phiên bản engine, Scala/JVM/Python, connector, adapter, catalog client và table format trong ma trận hỗ trợ.
2. Xác minh package/JAR checksums, transitive dependencies và classpath của driver/executors.
3. Kiểm tra build, lint, schema của manifest, cấu hình identity, TLS, secrets references và policy-as-code.
4. Kiểm tra release notes cho các thay đổi phá tương thích, deprecated APIs, yêu cầu migration và lỗ hổng được công bố.
5. Bảo đảm artifact phát hành là **bất biến** và cùng digest được đưa qua staging sang production.

**Lớp tĩnh không đủ để kết luận end-to-end PASS**, nhưng có thể chặn sớm tổ hợp hiển nhiên không hỗ trợ.

### 9.2. Lớp 2 — tích hợp đọc/ghi và ngữ nghĩa

| Test | Dữ liệu/điều kiện | Bằng chứng PASS |
|---|---|---|
| **New table round-trip** | Tạo bảng P1, ghi bằng writer được phép, đọc bằng toàn bộ reader bắt buộc | Cùng rows, schema, giá trị/kiểu |
| **Feature-gated read** | Bảng P2 có feature dự kiến | Reader được chứng nhận đọc đúng, reader cũ lỗi có kiểm soát |
| **Insert/upsert/delete** | Thêm, sửa, xóa trên dữ liệu có key | Mọi reader thấy cùng snapshot/kết quả; không còn bản ghi đã xóa |
| **Schema evolution** | Thêm nullable, rename/kiểu nếu dự kiến hỗ trợ | Không sai logical type, consumer contract đạt |
| **Precision & timezone** | DECIMAL lớn, NULL, Unicode, timestamp gần ranh giới ngày | Giá trị không đổi; ngày kinh doanh xác định đúng |
| **Concurrent writers** | Hai writer hoặc maintenance job trong giới hạn hỗ trợ | Conflict được giải quyết/không ghi dữ liệu mất; log nhất quán |
| **Snapshot/time travel** | Đọc bản trước và sau thay đổi theo API hỗ trợ | Snapshot đúng và retention đáp ứng nhu cầu |
| **Catalog & IAM** | Đọc bằng identity từng consumer; negative tests | Truy cập hợp lệ PASS, truy cập ngoài phạm vi DENY |
| **Streaming resume** | Khởi động bản cũ → checkpoint → dừng → bản mới | Tiến độ và dữ liệu đích đúng, không skip/duplicate ngoài semantics |
| **Backfill/replay** | Chạy lại một batch/snapshot hai lần | Idempotency, checksum/tổng nghiệp vụ khớp |

Nên kiểm thử cả **đường đọc không có cache**, vì cache có thể che việc reader thực tế không đọc được feature mới. Khi test hiệu năng, đo riêng cold/warm, không dùng kết quả nhanh của cache làm bằng chứng tương thích protocol.

### 9.3. Lớp 3 — hợp đồng consumer và pipeline end-to-end

Ví dụ producer ghi `silver.orders`, dbt tạo `gold.fct_orders`:

- Kiểm tra `order_id` không null, unique theo grain, số bản ghi/sự kiện, loại trạng thái và các trường tiền.
- So sánh kết quả KPI trước/sau nâng cấp với cùng dữ liệu, tính đến snapshot và late events.
- Kiểm tra lineage, source freshness, data SLO và schema Gold; không chỉ xem `dbt compile` thành công.
- Kiểm thử dashboard/API/SQL engine thực tế trên contract mới và khả năng truy cập đúng vai trò.
- Thử tác vụ điều phối thất bại giữa chừng; xác nhận không publish snapshot thiếu dữ liệu.

### 9.4. Lớp 4 — vận hành, hiệu năng và phục hồi

- Benchmark query plan, partition pruning, scan bytes, shuffle, driver/executor memory và write/commit latency.
- Đo Kafka lag, throughput, batch duration, checkpoint growth và khả năng bắt kịp sau restart.
- Chạy failure injection có kiểm soát trên staging: mất worker, network timeout, conflict khi commit.
- Đánh giá chi phí compaction, metadata, snapshot maintenance, codec/encryption và egress.
- Diễn tập rollback/roll-forward **với bản mới đã ghi dữ liệu**, không chỉ bật lại image cũ trên bảng chưa đổi.

## 10. Những lệnh kiểm chứng cần hiểu đúng phạm vi

Có thể thu thập runtime Spark bằng:

```python
from pyspark.sql import SparkSession
import sys

spark = SparkSession.builder.getOrCreate()
print("Spark version:", spark.version)
print("Python version:", sys.version)
print("Application ID:", spark.sparkContext.applicationId)
```

Đoạn này cho biết một phần runtime, **không chứng minh** thư viện connector nào thực sự đã nạp ở driver/executors. Để kiểm tra connector cần thông tin image, package dependencies, classpath hoặc artifact listing của cơ chế triển khai tương ứng.

Ví dụ về kiểm tra dữ liệu thực thi:

```python
# Minh họa cho môi trường đã cài connector Delta phù hợp.
# Các thao tác dưới đây KHÔNG được chạy trên bảng production
# nếu chưa có quyền và kế hoạch kiểm thử thích hợp.
table_id = "sandbox.orders_compat_test"
current = spark.read.format("delta").table(table_id)

print(current.schema.simpleString())
print("Row count:", current.count())
current.select("order_id", "amount").orderBy("order_id").show(10)
```

Cú pháp `format("delta")` chỉ sử dụng khi runtime có connector và catalog đã cấu hình để phân giải bảng. Đối với Iceberg/Hudi hoặc dịch vụ warehouse khác, dùng API đúng engine/table format. Dòng `count()` trên bảng lớn có thể tốn chi phí; sử dụng dữ liệu synthetic/sandbox hữu hạn để kiểm thử và đối soát từ snapshot được kiểm soát.

**Lưu ý về câu lệnh kiểm tra protocol:** các lệnh như `DESCRIBE DETAIL`, đọc table properties hay metadata JSON có cú pháp và quyền khác nhau theo engine/table format. Không viết một câu SQL tự chế rồi giả định nó hoạt động với cả Delta, Iceberg và Hudi. Hãy lập *adapter* riêng để truy xuất thông tin metadata trên từng nền tảng.

## 11. Chiến lược nâng cấp an toàn cho một bảng nhiều consumer

Một nâng cấp có thể gồm ba loại:

1. **Thay engine/connector nhưng không đổi table feature**.
2. **Đổi writer behavior hoặc bật table feature mới**.
3. **Đổi định dạng/metadata/storage hoặc data contract có tính phá vỡ**.

Các loại thay đổi phải được đánh giá riêng. Đặc biệt, rollback của loại 1 thường dễ hơn loại 2/3, nhưng vẫn phụ thuộc checkpoint, catalog và dữ liệu do phiên bản mới tạo.

### 11.1. Thứ tự nâng cấp khi muốn bật feature mới

```mermaid
flowchart TD
    A["Inventory tất cả readers/writers/consumers"] --> B["Xác minh ma trận hỗ trợ chính thức + artifacts"]
    B --> C["Chạy test trên snapshot/sandbox"]
    C --> D{"Mọi critical reader có đọc feature mới?"}
    D -- "Không / UNKNOWN" --> E["Giữ table feature cũ<br/>Nâng reader hoặc dựng đường tương thích"]
    E --> C
    D -- "Có" --> F["Test schema, CDC, deletes, streaming resume"]
    F --> G["Canary / shadow read + đối soát"]
    G --> H{"SLO và correctness đạt?"}
    H -- "Không" --> I["Dừng rollout, dùng recovery plan"]
    H -- "Có" --> J["Review + phê duyệt change"]
    J --> K["Kích hoạt writer/table feature có kiểm soát"]
    K --> L["Post-deploy check + lineage + monitor"]
```

Hướng đi thường an toàn: **nâng các reader cần thiết trước, kiểm chứng họ vẫn đọc bảng cũ, rồi mới nâng writer/bật feature mới**. Nhưng không thể áp dụng máy móc nếu runtime mới không đọc được dữ liệu cũ hoặc catalog yêu cầu migration theo thứ tự khác; cần dựa vào release notes và kiểm thử.

### 11.2. Các phương án khi reader cũ không hỗ trợ

| Phương án | Khi dùng | Đánh đổi |
|---|---|---|
| **Giữ feature/protocol hiện tại** | Tính năng mới chưa thiết yếu | Bỏ lỡ tối ưu/khả năng mới nhưng an toàn nhất cho consumer |
| **Nâng reader cũ** | Có bản connector/engine hỗ trợ và rollout được | Cần migration, test hiệu năng/semantics và quyền |
| **Bảng serving tương thích riêng** | Không thể nâng toàn bộ consumer đồng thời | Tốn storage/compute, cần đồng bộ và freshness/quality contract |
| **View/API chuyển đổi có kiểm soát** | Engine trung gian đọc được feature mới và cung cấp giao diện cũ | Thêm dependency và chi phí; phải kiểm tra mọi phép delete/update |
| **Xuất dữ liệu snapshot đã kiểm thử** | Consumer chỉ cần bản batch định kỳ | Không đáp ứng realtime tự nhiên, cần manifest, version và audit |
| **Thay thế consumer hoặc tạm ngừng feature** | Connector cũ không còn được hỗ trợ | Cần thống nhất owner, deadline và kế hoạch thông báo |

**Không đọc trực tiếp file gốc để “tạo bản tương thích” nếu điều đó bỏ qua delete/update semantics.** Dữ liệu xuất cho consumer phải được tạo qua reader hiểu đầy đủ table snapshot và được đối soát.

### 11.3. Rollback không đồng nghĩa hạ protocol

Kịch bản: writer mới đã tạo snapshot P2. Triển khai lại code bản cũ có thể khiến nó **không đọc được bảng**, dù artifact đã rollback. Cần định nghĩa kế hoạch thực tế:

- Ngừng phát sinh snapshot/feature không tương thích.
- Nếu table format có cơ chế giảm/bỏ feature được hỗ trợ, thực hiện theo hướng dẫn và điều kiện an toàn của đúng phiên bản.
- Nếu không, dùng **snapshot/export tương thích**, bảng song song hoặc **roll-forward consumer** để khôi phục khả năng đọc.
- Kiểm tra checkpoint, upstream offsets, các bản ghi sửa/xóa, data contract và reconciliation.
- Giữ bản snapshot/backup phù hợp trước migration, đồng thời tuân thủ retention và dữ liệu nhạy cảm.

**Bỏ một feature khỏi cấu hình writer không nhất thiết xóa feature đã được ghi vào metadata của bảng.** Hãy kiểm chứng trạng thái bảng thực tế và toàn bộ reader sau mọi bước phục hồi.

## 12. Quan sát sau nâng cấp và runbook sự cố

Các tín hiệu nên theo dõi theo **workload, artifact, table snapshot và consumer**:

| Tín hiệu | Nguy cơ có thể xảy ra | Điều tra ưu tiên |
|---|---|---|
| Reader báo unsupported protocol/feature | Writer đã nâng tính năng; connector reader cũ | Table metadata, connector jar/image, người vừa deploy |
| `ClassNotFound` hoặc `NoSuchMethodError` | Mismatch JVM/Scala/artifact/classpath | Runtime và dependency tree ở driver/executors |
| Query trả ít/nhiều hàng sau nâng cấp | Delete semantics, schema, snapshot hoặc filter sai | Cross-engine reconciliation, query plan, snapshot version |
| Schema type/decimal/timestamp thay đổi | Connector mapping hoặc timezone/precision | Fixture biên, data contract, column tests |
| Streaming checkpoint resume lỗi | State/query/connector không tương thích | Runtime, state store/checkpoint metadata, query changes |
| Commit conflict tăng | Catalog, concurrency, writer isolation, maintenance | Snapshot history, commit logs, retry budget |
| Query P95/scan bytes tăng | Engine plan, statistics, layout, cache khác | Benchmark và query profile |
| Quyền truy cập bị mở rộng/mất | Identity/catalog/connector auth thay đổi | IAM audit, negative tests, catalog policies |
| Gold trễ hoặc chất lượng fail | Pipeline downstream bị ảnh hưởng | Data interval, owner, lineage và SLO |

### 12.1. Runbook khi reader không còn đọc được bảng

1. **Đánh giá ảnh hưởng:** bảng, snapshot, consumer quan trọng, data interval, deadline và quyền; có lỗi bảo mật hay dữ liệu sai không?
2. **Khoanh thời điểm:** ghi commit/feature/protocol change, engine/connector deployment, table history và catalog modifications.
3. **Ngừng lan truyền:** tạm dừng writer làm tình hình xấu thêm và chặn publish Gold chưa đạt quality gate; không xóa transaction log hoặc table metadata.
4. **Đối chiếu phiên bản:** table features/protocol thực, connector artifact/version, Spark/warehouse engine, catalog client, checkpoint.
5. **Thử đọc có kiểm soát:** dùng sandbox/copy/snapshot hợp lệ; xác nhận lỗi incompatibility hay permission/config/network.
6. **Chọn khôi phục:** nâng reader, bật giao diện tương thích, phục hồi snapshot được hỗ trợ hoặc roll-forward; ghi rủi ro và phê duyệt.
7. **Đối soát:** so sánh row count, keys, deletes/updates, timestamp, KPI, data quality và consumer outputs.
8. **Khôi phục serving:** xác nhận mọi critical reader, dữ liệu đúng kỳ, access rules và SLO; cập nhật catalog/lineage/status.
9. **Postmortem:** bổ sung capability gate, canary, rollback test và danh sách consumer chưa được inventory.

Không sửa file log/manifest bằng tay để đánh lừa reader cũ. Lỗi compatibility có thể là biểu hiện của dữ liệu thiếu hoặc giao dịch không nhất quán; việc bỏ qua kiểm tra có nguy cơ tạo báo cáo sai nhưng trông có vẻ chạy bình thường.

## 13. Tình huống tổng hợp: writer mới, reader cũ

Một hệ thống Orders giả định có:

| Workload | Phiên bản giả định | Quyền/hành động | Nhu cầu |
|---|---|---|---|
| `orders_stream` | Runtime R1 + connector C1 | Đọc Kafka, ghi Silver P1, resume checkpoint | Sẵn sàng liên tục |
| `orders_batch` | R1 + C1 | Đọc Silver P1, tổng hợp dữ liệu theo kỳ | Hoàn tất trước 07:30 |
| `finance_bi` | Engine B1 + adapter A1 | Chỉ đọc Silver P1 qua view được phép | Không sai số liệu |
| `orders_stream_candidate` | R2 + C2 | Ghi Silver P2 có feature mới | Tối ưu ghi dữ liệu |
| `orders_batch_candidate` | R2 + C2 | Đọc Silver P1 và P2 | Thay thế batch cũ |

**Ma trận đã được kiểm thử trong tình huống (không đại diện hỗ trợ ngoài đời thực):**

| Kết hợp | Đọc P1 | Ghi P1 | Đọc P2 | Ghi P2 | Checkpoint resume từ R1 |
|---|---|---|---|---|---|
| R1/C1 | PASS | PASS | FAIL | FAIL | PASS trên R1 |
| R2/C2 | PASS | PASS | PASS | PASS | UNKNOWN |
| B1/A1 | PASS | N/A | FAIL | N/A | N/A |

Một kỹ sư đề xuất triển khai `orders_stream_candidate` và **bật P2 ngay trên Silver dùng chung**, vì writer mới đã PASS ghi P2. Hãy phân tích:

1. Vì sao đề xuất **chưa được phê duyệt**, dù R2/C2 đọc/ghi P2 đều PASS?
2. Những consumer nào thất bại khi Silver được nâng P2? Việc rollback image writer về R1/C1 có phục hồi ngay không?
3. Cần chứng minh điều gì trước khi thay R1/C1 bằng R2/C2 đối với query streaming đã có checkpoint?
4. Nếu B1/A1 **không thể nâng cấp trong ba tháng**, đề xuất hai kiến trúc để vẫn tiến về R2 mà không phá Finance BI.
5. Thiết kế ma trận test tối thiểu cho insert, update/delete, late events, schema evolution, snapshot, catalog/IAM, resume và output Gold.
6. Nêu điều kiện **BLOCK**, **PASS** và **PASS_WITH_LIMITATION** trước khi production apply.

### Gợi ý tự đối chiếu

- **BLOCK bật P2 trên bảng dùng chung**: `orders_batch` R1/C1 và `finance_bi` B1/A1 chỉ đọc được P1. R2/C2 có ghi được P2 không giải quyết khả năng đọc của các consumer này.
- **Rollback image không đủ**: khi metadata/table feature đã chuyển P2, R1/C1 vẫn không đọc được P2 theo giả định. Cần kế hoạch compatibility/restore riêng.
- **UNKNOWN resume phải chặn triển khai stream có state** khi checkpoint là dependency critical. Phải thực hiện thử nghiệm dừng R1, khởi động R2 với checkpoint/snapshot đại diện và đối soát dữ liệu.
- Hai phương án: **(A)** giữ Silver P1, nâng engine/connector mới nhưng không bật P2; **(B)** tạo bảng P2 riêng cho writer mới, xuất bản bảng/view P1 cho Finance bằng reader biết cả P2 và P1, đảm bảo sync và chất lượng. Phương án B làm tăng chi phí, độ trễ và rủi ro hai đường dữ liệu.
- Kết quả xuất bản phải đúng theo delete/update semantics; **không** copy file Parquet gốc hoặc dùng checkpoint mới tùy tiện để vượt qua hạn chế.
- Chỉ coi PASS khi kết quả của **từng critical reader và writer thực tế** được test, data contract đúng, quyền không bị nới, SLO đạt và rollback/recovery đã được thử.

## 14. Bài thực hành: thiết kế compatibility gate trong CI/CD

Hãy lập một bản kiểm tra trước khi nâng cấp một nền tảng lakehouse phục vụ báo cáo:

**Dữ kiện giả định:**

- Có **2 writers**: một Spark Streaming ghi Silver, một Spark batch sửa các partition lịch sử.
- Có **3 readers**: Spark batch cho Gold, engine SQL cho BI và một quy trình xuất snapshot cho đối tác.
- Hai writers muốn dùng connector mới. Engine SQL cho BI vẫn ở bản cũ, chưa được kiểm chứng hỗ trợ table feature `F2`.
- Dữ liệu có insert/update/delete, event time, refund đến muộn, nhiều schema version và một bảng Gold tổng hợp doanh thu ngày.
- Pipeline Gold chỉ được publish khi critical quality checks đạt trước hoặc đúng **08:00 Asia/Ho_Chi_Minh**.
- Có một streaming checkpoint production và retention nguồn đủ để replay **3 ngày** theo giả định bài tập.

**Yêu cầu:**

1. Tạo inventory gồm năm workload, tách quyền `read`, `write`, `stream_resume`, `catalog_commit`, và version của runtime/connector.
2. Vẽ ma trận tương thích theo **P1/P2 hoặc F2**, điền `PASS`, `FAIL`, `UNKNOWN`, `N/A`; giải thích vì sao `UNKNOWN` ở BI reader không phải PASS.
3. Soạn **tối thiểu 10 test cases** bao phủ read/write, update/delete, schema, decimal/timestamp, partition, catalog permission, concurrent commit, checkpoint restart, backfill và semantic KPI.
4. Đề xuất quy trình nâng cấp không phá BI; quy định version pinning, immutable artifacts, PR review và thử nghiệm trên snapshot synthetic.
5. Xây tiêu chí ngừng triển khai nếu freshness, query correctness hoặc data SLO xấu đi. Có thể giữ writer mới với P1 được không, và cần kiểm chứng gì?
6. Lập runbook khôi phục khi writer đã tạo một snapshot F2 mà BI reader không hiểu: dừng gì, bảo vệ dữ liệu nào, ai phê duyệt và phải test điều gì trước khi mở lại consumer?
7. Phân biệt **khôi phục batch** từ snapshot và **khôi phục streaming** từ checkpoint/replay; chỉ ra trường hợp retention 3 ngày không đủ để sửa dữ liệu lịch sử.

### Tiêu chí tự đối chiếu

- Mọi reader **critical** phải có bằng chứng hỗ trợ exact table features được sử dụng và kết quả đúng; thay đổi schema có thể breaking dù binary/protocol compatible.
- Hợp đồng giữa engine và connector chỉ là một lớp; catalog, IAM, table format protocol, codec, checkpoint và version dependency đều phải được ghi.
- Chọn **reader-first** hoặc bảng song song có chuyển đổi được kiểm thử; không lấy thành công của writer làm bằng chứng reader tương thích.
- Kiểm thử cần xác nhận **dữ liệu sau DELETE/UPDATE**, data types, snapshot và semantic metric; số job `SUCCESS` không đồng nghĩa chất lượng đạt.
- Retention nguồn **3 ngày** có thể cho phép replay trong ba ngày gần nhất, **không bảo đảm** có thể tái tạo mọi partition lịch sử hoặc thay đổi bảng đã bị xóa nếu không có snapshot/backup phù hợp.
- Nếu một capability là `UNKNOWN` và thuộc đường dữ liệu critical, cần **BLOCK** cho tới khi có test hoặc phương án loại trừ rủi ro đã được duyệt.

## 15. Checklist phê duyệt trước khi nâng cấp

- [ ] Đã kiểm kê **toàn bộ** critical readers, writers, streaming jobs, adapters, catalogs, external consumers và owner.
- [ ] Có exact runtime/artifact versions: Spark/Scala/JVM/Python, connector/JAR/wheel, dbt/adapter, SQL engine và image digest.
- [ ] Đã xác định table format, reader/writer protocol, table features, schema/partition specs, metadata và source snapshots.
- [ ] Ma trận tách **READ**, **WRITE**, **ALTER**, **STREAM RESUME**, **TIME TRAVEL** và quyền catalog; `UNKNOWN` không được coi là PASS.
- [ ] Có bằng chứng từ đúng tài liệu phiên bản và kết quả CI/integration test gắn artifact thực tế.
- [ ] Đã chạy round-trip insert/upsert/delete, schema evolution, data types, timezone, catalog, auth và concurrent commit.
- [ ] Có consumer regression tests cho dbt, Gold/semantic metrics, BI/API và dữ liệu được phục vụ theo contract.
- [ ] Streaming checkpoint/resume, late events, replay/idempotency và retention đã được xác minh.
- [ ] Có kế hoạch riêng cho rollback runtime, rollback table feature và phục hồi dữ liệu; không giả định chúng giống nhau.
- [ ] Đã benchmark hiệu năng, chi phí và giám sát latency, lag, commit conflicts, data quality, freshness/SLO sau triển khai.
- [ ] Phần thay đổi breaking có phê duyệt data owner, consumer impact analysis, lịch migration và phương án thông báo.
- [ ] Lineage, catalog và audit ghi được phiên bản dữ liệu, commit, artifact hash, table snapshot, người duyệt và bằng chứng khôi phục.

**Điểm cần nhớ:** Tương thích không có nghĩa “cùng ghi tên Spark/Delta/Iceberg/Hudi trong cấu hình”. Nó có nghĩa **từng workload thực sự đọc, ghi, thay đổi và phục hồi đúng dữ liệu** trên một tập version, feature, catalog, quyền và trạng thái đã xác định. Trong Data Engineering, thay đổi được coi là an toàn khi **tất cả consumer quan trọng vẫn nhận dữ liệu đúng, đủ và đúng hạn**, có bằng chứng kiểm thử, lộ trình migration và phương án khôi phục thực tế.
