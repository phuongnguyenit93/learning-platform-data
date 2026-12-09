# Nhận diện chi phí phụ thuộc nhà cung cấp và lối thoát bằng hợp đồng rõ ràng

Các hệ thống khai báo giúp người dùng mô tả điều cần đạt thay vì tự viết toàn bộ trình tự thực thi. SQL engine quyết định cách đọc và kết hợp dữ liệu; rule engine quyết định cách đánh giá quy tắc; workflow engine điều phối task; nền tảng desired-state liên tục so sánh trạng thái mong muốn với trạng thái thực tế. Sự trừu tượng này giúp ứng dụng tập trung vào miền nghiệp vụ, nhưng cũng có thể tạo ra phụ thuộc sâu vào một nhà cung cấp.

Phụ thuộc nhà cung cấp (*vendor dependency*) không tự động là điều xấu. Một dịch vụ chuyên biệt có thể giảm chi phí vận hành, tăng hiệu năng hoặc cung cấp tính năng mà nhóm không muốn tự xây dựng. Rủi ro xuất hiện khi chi phí đổi nhà cung cấp tăng cao hơn dự kiến vì semantics, dữ liệu, state, API, quy trình vận hành hoặc kỹ năng đã gắn chặt với một nền tảng.

Muốn có lối thoát thực tế, cần nhận diện phụ thuộc từ sớm và đặt **hợp đồng rõ ràng** tại ranh giới hệ thống: định nghĩa dữ liệu, semantics, capability, lỗi, transaction, bảo mật, giới hạn, observability và cách xuất/khôi phục state. Hợp đồng giúp biết phần nào có thể thay thế, phần nào cần adapter, phần nào sẽ phải viết lại và chi phí nào cần chấp nhận.

## 1. Vendor lock-in là gì?

Vendor lock-in là tình trạng một hệ thống phụ thuộc đến mức việc chuyển sang nhà cung cấp hoặc implementation khác trở nên khó, tốn kém hoặc rủi ro. Sự phụ thuộc có thể nằm trong mã nguồn, dữ liệu, semantics, runtime, quy trình vận hành hoặc hợp đồng thương mại.

Ví dụ trong hệ thống khai báo:

- Query dùng nhiều hàm SQL riêng của một database.
- DSL phụ thuộc parser, type system và runtime chỉ có ở một sản phẩm.
- Pipeline dùng connector độc quyền và không có cách xuất schema/state.
- Workflow phụ thuộc vào thứ tự retry, timer và transaction semantics riêng của nền tảng.
- Controller lưu state nội bộ ở định dạng không được công bố.
- Cấu hình hạ tầng phụ thuộc resource type, expression và policy riêng của một cloud.

### 1.1. Phân biệt sử dụng tính năng riêng và lock-in nguy hiểm

Một tính năng riêng có thể tạo giá trị rõ ràng. Lock-in trở thành rủi ro khi:

- Không có mô tả chính thức về semantics hoặc định dạng lưu trữ.
- Không thể lấy lại dữ liệu và state ở dạng có thể sử dụng.
- Phần lớn logic nghiệp vụ nằm trong extension độc quyền.
- Chi phí chuyển đổi không được đo hoặc không có kế hoạch.
- Hệ thống không có kiểm thử chứng minh implementation thay thế đáp ứng hợp đồng.
- Việc rời nền tảng đòi hỏi dừng dịch vụ lâu hoặc mất lịch sử.

Mục tiêu không phải loại bỏ mọi dependency. Mục tiêu là hiểu dependency nào đang được chấp nhận, giá trị nó mang lại và điều kiện để thay thế khi cần.

### 1.2. Portability không phải thuộc tính nhị phân

Một workload có thể di chuyển được ở lớp cú pháp nhưng không di chuyển được ở lớp semantics hoặc vận hành. Ví dụ, hai SQL engine cùng chấp nhận `SELECT`, `JOIN` và `GROUP BY`, nhưng khác cách xử lý timezone, null, collation, decimal, transaction hoặc streaming watermark.

Vì vậy, đừng chỉ hỏi “có chạy được SQL/DSL này ở nơi khác không?”. Hãy hỏi:

- Kết quả có giống nhau không?
- Lỗi và side effect có giống nhau không?
- Dữ liệu và state có thể di chuyển không?
- Hệ thống có thể đạt cùng SLO và chi phí không?
- Đội ngũ có thể vận hành và điều tra sự cố không?

## 2. Các lớp có thể tạo phụ thuộc nhà cung cấp

Một hệ thống khai báo thường có nhiều lớp; mỗi lớp có dạng lock-in riêng.

| Lớp | Ví dụ phụ thuộc | Chi phí khi thay thế |
| --- | --- | --- |
| Ngôn ngữ/cú pháp | SQL dialect, DSL syntax, proprietary function | Viết lại query, rule, template và tooling. |
| Semantics | Null, time, ordering, transaction, retry, consistency | Kết quả hoặc hành vi có thể thay đổi; cần kiểm chứng nghiệp vụ. |
| Planner/runtime | Optimizer hint, execution graph, UDF ABI | Tối ưu lại, viết lại extension, benchmark lại. |
| Connector/integration | API, auth, CDC, proprietary sink/source | Xây adapter, đổi credential, xử lý schema và retry. |
| Data format/storage | Table format, catalog, metadata, proprietary state | Export/import, chuyển partition, kiểm tra tính toàn vẹn. |
| Operations | Monitoring, deployment, IAM, backup, recovery | Xây lại runbook, alert, automation và năng lực đội ngũ. |
| Governance | Policy, audit, lineage, retention | Chuyển quyền, lịch sử và bằng chứng kiểm toán. |
| Commercial | License, egress, support, minimum commitment | Phí chấm dứt, phí dữ liệu, thời gian hợp đồng. |

Phân tích từng lớp giúp tránh đánh giá thấp chi phí chỉ vì source code có vẻ dễ chuyển.

## 3. Nhận diện chi phí phụ thuộc

Chi phí lock-in không chỉ là phí license. Nên xem cả chi phí trực tiếp, chi phí chuyển đổi và chi phí cơ hội.

### 3.1. Chi phí trực tiếp

- License, subscription và mức phí theo query, request, compute hoặc data volume.
- Phí lưu trữ, network egress và API calls.
- Phí connector, extension, support hoặc premium feature.
- Minimum spend, reserved capacity và phí chấm dứt hợp đồng.
- Chi phí chạy song song hai nền tảng trong giai đoạn chuyển đổi.

### 3.2. Chi phí kỹ thuật khi rời nền tảng

- Viết lại SQL, DSL, UDF, workflow hoặc infrastructure specification.
- Di chuyển dữ liệu, catalog, schema, metadata và lịch sử.
- Chuyển state, checkpoint, timer, offset và transaction progress.
- Thay connector, IAM, secrets, network và encryption.
- Xây lại monitoring, alert, tracing, backup và recovery.
- Kiểm thử lại semantics, hiệu năng, độ tin cậy và bảo mật.

### 3.3. Chi phí con người và tổ chức

- Đào tạo kỹ năng cho engine hoặc cloud mới.
- Duy trì hai bộ kỹ năng trong thời gian chuyển tiếp.
- Thay đổi quy trình hỗ trợ, trực vận hành và escalation.
- Chuyển quyền sở hữu, tài liệu và trách nhiệm giữa nhóm.
- Thời gian kỹ sư dành cho migration thay vì phát triển sản phẩm.

### 3.4. Chi phí cơ hội

Một nền tảng có thể làm đội ngũ khó dùng công cụ tốt hơn hoặc khó triển khai ở môi trường khác. Nếu phụ thuộc ngăn cản thay đổi kiến trúc, mở rộng khu vực, đàm phán giá hoặc đáp ứng yêu cầu khách hàng, đó cũng là chi phí.

### 3.5. Ước lượng tổng chi phí chuyển đổi

Có thể lập mô hình đơn giản:

\[
TCO_{exit} = C_{rewrite} + C_{data} + C_{state} + C_{integration} + C_{operations} + C_{parallel} + C_{risk}
\]

Trong đó:

- `C_rewrite`: viết lại query, DSL, rule và code extension.
- `C_data`: xuất, truyền, nhập và xác minh dữ liệu.
- `C_state`: chuyển checkpoint, offset, timer và tiến độ workflow.
- `C_integration`: thay connector, identity, network và API.
- `C_operations`: xây lại công cụ và quy trình vận hành.
- `C_parallel`: chi phí chạy song song trong cutover.
- `C_risk`: dự phòng cho downtime, sai khác kết quả và sự cố.

Đây là khung phân tích, không phải công thức kế toán cố định. Mỗi khoản cần giả định, người chịu trách nhiệm và độ tin cậy của ước lượng.

## 4. Phân biệt portability cú pháp và portability ngữ nghĩa

Hai hệ thống có thể đọc cùng một câu lệnh nhưng cho kết quả khác nhau.

### 4.1. SQL dialect

SQL chuẩn cung cấp nền tảng chung, nhưng database thường có extension riêng. Khác biệt có thể xuất hiện ở:

- Hàm ngày/giờ và timezone.
- String collation và so sánh Unicode.
- Kiểu số, precision, overflow và cast.
- Null semantics ở extension hoặc function.
- `LIMIT`, pagination và ordering.
- JSON, array, struct và semi-structured data.
- Transaction isolation và locking.
- DDL, index, partition và materialized view.
- Optimizer hint và execution extension.

Một query parse thành công trên hai engine không chứng minh kết quả tương đương. Cần test trên dữ liệu có null, duplicate, giá trị biên, timezone và collation liên quan.

### 4.2. DSL và rule engine

DSL có thể dùng cú pháp tương tự nhau nhưng khác:

- Scope và name resolution.
- Type inference và coercion.
- Thứ tự đánh giá và short-circuit.
- Null/missing semantics.
- Rule priority và conflict resolution.
- Error recovery và diagnostics.
- Side effect, retry và transaction boundary.

Nếu logic nghiệp vụ phụ thuộc vào một behavior chưa được ghi thành contract, chuyển DSL có thể làm thay đổi quyết định mà không gây lỗi cú pháp.

### 4.3. Streaming và time semantics

Hai streaming engine có thể đều hỗ trợ event-time window nhưng khác watermark, allowed lateness, trigger, state cleanup, output mode và recovery. Chỉ chuyển cú pháp window không đủ để bảo đảm cùng kết quả khi có late event hoặc replay.

### 4.4. Desired-state và infrastructure DSL

Hai nền tảng có thể khai báo `replicas: 3`, nhưng khác cách rollout, health check, replacement, dependency ordering, drift detection và rollback. Hợp đồng cần mô tả trạng thái cuối và hành vi hội tụ, không chỉ cấu trúc YAML.

## 5. Xây dựng hợp đồng rõ ràng tại ranh giới

Hợp đồng (*contract*) xác định điều một thành phần cung cấp và điều nó yêu cầu từ thành phần khác. Đây là nền tảng để thay implementation mà không buộc mọi caller thay đổi.

Một contract hữu ích nên bao gồm:

1. **Data contract:** schema, kiểu, nullability, encoding, units và evolution.
2. **Semantic contract:** kết quả, ordering, time, consistency và transaction.
3. **Capability contract:** tính năng nào được hỗ trợ, có điều kiện hay không hỗ trợ.
4. **Error contract:** error code, retryability, partial result và cancellation.
5. **Resource contract:** giới hạn kích thước, thời gian, concurrency và quota.
6. **Security contract:** identity, authorization, encryption và secret handling.
7. **Operational contract:** metrics, logs, traces, backup, recovery và SLO.
8. **Lifecycle contract:** versioning, deprecation, export và migration.

### 5.1. Contract phải mô tả semantics có thể quan sát

Ví dụ, thay vì chỉ ghi “hỗ trợ aggregate”, hãy xác định:

- `SUM` xử lý null như thế nào.
- Kiểu kết quả và precision là gì.
- Tập rỗng trả về null hay 0.
- Duplicate được giữ hay loại.
- Kết quả có ordering guarantee không.
- Lỗi overflow được báo hay saturate.

Các chi tiết này quyết định khả năng thay thế engine.

### 5.2. Contract không nên khóa implementation

Hợp đồng nên mô tả điều caller được phép dựa vào, không cần hứa thuật toán nội bộ. Ví dụ, cam kết “trả các dòng theo `created_at` tăng dần, với `id` làm tie-breaker” linh hoạt hơn cam kết “luôn dùng B-tree index X”.

Implementation có thể đổi index, join strategy hoặc scheduler mà không phá contract nếu kết quả và bảo đảm bên ngoài vẫn giữ nguyên.

### 5.3. Capability profile

Không phải engine nào cũng hỗ trợ mọi tính năng. Có thể công bố một capability profile có version:

```yaml
engine_contract:
  contract_version: "2.1"
  sql:
    recursive_cte: supported
    lateral_join: conditional
    user_defined_aggregate: unsupported
  semantics:
    null_comparison: sql_three_valued
    decimal_overflow: error
    result_order_without_order_by: unspecified
  streaming:
    event_time: supported
    late_event_updates: conditional
    exactly_once_sink: connector_dependent
```

Đây là ví dụ minh họa. Mỗi giá trị phải được kiểm chứng trên engine và connector thực tế. Capability profile giúp ứng dụng quyết định có thể dùng tính năng nào, thay vì suy luận từ tên sản phẩm hoặc version.

## 6. Đặt adapter và anti-corruption layer

Adapter chuyển đổi giữa contract ổn định của ứng dụng và API riêng của nhà cung cấp.

```mermaid
flowchart LR
    A[Domain specification] --> B[Stable application contract]
    B --> C[Provider adapter]
    C --> D[Vendor engine / service]
    D --> C
    C --> B
    B --> E[Application result]
```

Adapter có thể đảm nhiệm:

- Chuyển kiểu và schema.
- Chuyển error code sang mô hình lỗi chung.
- Mapping transaction, retry và timeout.
- Chọn capability tương đương.
- Chuẩn hóa timestamp, decimal và null semantics.
- Ẩn API đặc thù khỏi domain/application layer.

### 6.1. Adapter không thể tạo ra semantics mà provider không có

Nếu provider không hỗ trợ transaction atomic trên nhiều sink, adapter không thể biến nhiều thao tác ghi độc lập thành một transaction thật chỉ bằng cách đổi tên API. Nó có thể dùng saga/compensation hoặc outbox, nhưng đó là semantics khác và phải được công bố.

### 6.2. Tránh adapter thành một DSL thứ hai

Nếu adapter chứa quá nhiều logic nghiệp vụ và nhiều nhánh theo từng provider, abstraction có thể trở nên khó bảo trì hơn việc dùng API trực tiếp. Hãy giữ adapter tập trung vào chuyển đổi contract và capability; domain logic nên nằm ở lớp có thể kiểm thử độc lập.

### 6.3. Anti-corruption layer

Anti-corruption layer bảo vệ mô hình miền khỏi khái niệm riêng của hệ thống bên ngoài. Ví dụ, domain dùng `CustomerId` và `Money`, còn provider dùng chuỗi key và decimal theo scale riêng. Lớp chuyển đổi xác định cách mapping và validation.

Không nên để kiểu dữ liệu, status code hoặc exception riêng của provider lan khắp codebase.

## 7. Thiết kế data contract và định dạng trao đổi

Data contract cần xác định schema và cách dữ liệu được diễn giải. Định dạng mở như JSON, CSV, Avro hoặc Parquet có thể hỗ trợ trao đổi, nhưng định dạng mở tự nó không bảo đảm portability.

### 7.1. Schema không chỉ là danh sách cột

Hợp đồng dữ liệu nên ghi:

- Tên field và kiểu.
- Nullability và giá trị mặc định.
- Đơn vị đo, currency và timezone.
- Encoding, collation và normalization.
- Semantics của enum/status.
- Primary key và uniqueness.
- Ordering nếu có.
- Quy tắc evolution và compatibility.
- Data quality constraints.

Ví dụ `amount: decimal(12,2)` vẫn chưa đủ nếu không biết currency, rounding mode và overflow policy.

### 7.2. Schema evolution

Thay đổi schema có thể là:

- Thêm field optional.
- Thêm field bắt buộc.
- Đổi tên hoặc xóa field.
- Đổi kiểu hoặc precision.
- Thay semantics của enum.
- Thay meaning của timestamp.

Phân biệt backward compatibility, forward compatibility và full compatibility theo contract cụ thể. Đừng giả định thêm cột luôn là thay đổi an toàn nếu consumer dùng `SELECT *` hoặc serializer phụ thuộc thứ tự field.

### 7.3. Canonical data model

Một canonical model có thể giảm số mapping giữa nhiều provider. Nhưng nếu model chung quá nghèo, nó sẽ làm mất capability quan trọng; nếu quá rộng, nó trở thành tập hợp mọi đặc điểm của mọi vendor.

Hãy giữ domain model vừa đủ theo nghiệp vụ, và dùng extension/capability rõ ràng cho phần không thể chuẩn hóa. Không nên ép mọi provider vào một abstraction giả tạo.

### 7.4. Table format và catalog

Với data lake hoặc analytical platform, cần xem riêng:

- File format.
- Table format và transaction log.
- Catalog/metadata service.
- Partitioning và schema evolution.
- Snapshot/time travel.
- Delete/update semantics.
- Access control và encryption metadata.

Có thể xuất file Parquet nhưng vẫn chưa di chuyển được table nếu mất transaction log, snapshot, delete vector, schema history hoặc catalog metadata. Hợp đồng migration phải bao gồm metadata cần thiết.

## 8. Di chuyển state, không chỉ di chuyển dữ liệu

Với streaming, workflow và desired-state controller, state có thể quan trọng hơn code.

Các loại state cần nhận diện:

- Consumer offset và event position.
- Window state, timer và watermark.
- Checkpoint/savepoint.
- Workflow task status, retry count và scheduled timer.
- Rule engine session hoặc agenda state.
- Controller generation, resource version và reconciliation progress.
- Idempotency key và outbox position.

### 8.1. State format có được công bố không?

Nếu checkpoint chỉ có thể đọc bởi đúng phiên bản runtime hoặc một binary độc quyền, việc chuyển engine có thể cần replay toàn bộ event history hoặc khởi tạo lại state. Cần đánh giá chi phí và thời gian lưu lịch sử trước khi chọn nền tảng.

### 8.2. Replay thay cho state migration

Replay từ event log có thể tạo lại state nếu:

- Lịch sử đầy đủ và còn được lưu.
- Event ordering/timestamp được xác định.
- Logic và schema version có thể khôi phục.
- Side effect được kiểm soát để không phát lại hành động ngoài mong muốn.
- Tốc độ replay đáp ứng thời gian cutover.

Replay không miễn phí. Một lịch sử nhiều tháng có thể mất nhiều giờ hoặc ngày để dựng state.

### 8.3. Chuyển state có checkpoint đối chiếu

Một chiến lược có thể là dừng nhận input mới, tạo checkpoint, export state theo contract, import sang engine mới, đối chiếu count/checksum và tiếp tục từ offset đã thống nhất. Cần tránh khoảng trống hoặc xử lý trùng ở ranh giới cutover.

### 8.4. Exactly-once và side effect

State migration có thể làm một event được xử lý lại. Nếu sink không idempotent hoặc không có transaction/commit protocol phù hợp, có thể gửi email, tạo thanh toán hoặc publish message trùng. Cần thiết kế deduplication, outbox, idempotency key hoặc compensation.

## 9. Contract cho thời gian, ordering và consistency

Đây là những vùng thường gây sai khác khó phát hiện.

### 9.1. Time contract

Hãy xác định:

- Event time, ingestion time hay processing time.
- Timestamp unit và timezone.
- Watermark strategy.
- Allowed lateness và late-event policy.
- Window boundary.
- Timer/retry semantics.
- Cách xử lý clock skew và replay.

Hai engine cùng có “5-minute window” chưa chắc cho kết quả giống nhau nếu watermark hoặc biên window khác.

### 9.2. Ordering contract

Không dựa vào thứ tự vật lý nếu không có guarantee. Nếu cần ordering, xác định key và tie-breaker. Với partitioned stream, ordering có thể chỉ được bảo đảm trong một partition hoặc theo một key.

### 9.3. Consistency và transaction contract

Ghi rõ:

- Read consistency hoặc isolation level.
- Atomicity của một lần ghi hoặc nhiều sink.
- Commit và rollback boundary.
- Retry sau timeout.
- Partial result và duplicate behavior.
- Idempotency và deduplication.

Không dùng từ “transactional” chung chung khi chỉ một phần của pipeline nằm trong transaction.

## 10. Contract cho lỗi, retry và cancellation

Ứng dụng cần biết lỗi nào có thể retry và trạng thái sau khi timeout.

Một error contract nên định nghĩa:

- Stable error code/category.
- Phase: parse, analysis, planning, execution, commit.
- Retryable hay permanent.
- Retry-after/backoff hint nếu có.
- Partial output hoặc side effect đã xảy ra chưa.
- Cancellation semantics.
- Correlation ID và diagnostic context.

Ví dụ mô hình lỗi chung:

```json
{
  "code": "CONNECTOR_TIMEOUT",
  "phase": "EXECUTION",
  "retryable": true,
  "operationId": "op-1042",
  "partialCommit": false,
  "correlationId": "trace-7f21"
}
```

Adapter có thể chuyển lỗi riêng của provider sang mô hình chung, nhưng không được xóa thông tin cần thiết cho điều tra. Có thể giữ `providerCode` trong trường extension có kiểm soát.

## 11. Contract cho capability và extension riêng

Một ứng dụng có thể tận dụng tính năng riêng của vendor nhưng cần biết rõ mức phụ thuộc.

Phân loại feature:

- **Portable core:** nằm trong contract chung và có ít nhất một implementation thay thế đã kiểm chứng.
- **Conditional capability:** chỉ hỗ trợ khi provider/connector đáp ứng điều kiện.
- **Provider extension:** tính năng riêng, được cô lập qua adapter.
- **Unsupported:** không có implementation tương đương; caller phải chọn hành vi khác.

### 11.1. Capability negotiation

Khi khởi động hoặc deploy, ứng dụng có thể hỏi adapter về capability profile. Nếu một query cần `recursive_cte` nhưng provider không hỗ trợ, hệ thống có thể từ chối ở deployment/validation thay vì đợi tới production.

### 11.2. Không fallback âm thầm sang semantics khác

Nếu provider A hỗ trợ transaction atomic còn provider B chỉ hỗ trợ eventual consistency, adapter không nên tự động fallback mà không thông báo. Caller phải biết contract nào đang có hiệu lực.

### 11.3. Feature flag cho extension

Provider-specific feature nên được bật có chủ đích và theo dõi mức sử dụng. Có thể gắn metadata cho mỗi query/job để biết bao nhiêu workload đang phụ thuộc extension đó. Đây là dữ liệu quan trọng khi ước lượng chi phí rời nền tảng.

## 12. Contract test và portability test

Tài liệu contract chỉ hữu ích khi có test kiểm tra implementation thực hiện đúng.

### 12.1. Contract conformance test

Một bộ test có thể xác nhận:

- Schema và type mapping.
- Null, duplicate, ordering và decimal semantics.
- Error code và retryability.
- Transaction/commit behavior.
- Timezone, timestamp và window boundaries.
- Capability profile.
- Export/import và recovery behavior.

Chạy cùng một test suite trên từng adapter/provider giúp phát hiện khác biệt.

### 12.2. Golden test

Với query hoặc rule quan trọng, tạo fixture input và expected output đã được xác nhận nghiệp vụ. Chạy trên engine hiện tại và engine thay thế, so sánh theo contract:

- Bag equality nếu không có ordering.
- Ordered equality nếu có order guarantee.
- Decimal/tolerance theo quy định.
- Error outcome nếu input không hợp lệ.
- Side effect và commit state nếu liên quan.

Không so sánh output bằng chuỗi text nếu thứ tự hoặc formatting không thuộc contract.

### 12.3. Differential testing

Chạy cùng workload qua hai implementation và so sánh kết quả, diagnostics và state transition. Dùng dữ liệu biên gồm null, duplicate, timezone, overflow, skew, late event và retry.

### 12.4. Performance portability

Một query có thể đúng trên cả hai engine nhưng chậm hơn nhiều ở engine mới. Hãy benchmark workload đại diện và ghi ngưỡng chấp nhận cho latency, throughput, memory, I/O và chi phí.

### 12.5. Test export/import

Không chỉ test export tạo được file. Hãy import vào môi trường thay thế rồi kiểm tra:

- Row count và checksum.
- Schema và metadata.
- Partition/snapshot history cần thiết.
- Quyền truy cập và encryption.
- State, offset và khả năng tiếp tục xử lý.
- Kết quả query sau import.

## 13. Thiết kế exit plan trước khi cần dùng

Exit plan là quy trình có thể thực hiện để thay provider hoặc tự vận hành implementation khác. Nó cần cụ thể hơn một câu “có thể migrate nếu cần”.

Một exit plan nên xác định:

1. Trigger: điều kiện nào khiến tổ chức quyết định rời provider?
2. Scope: workload, dữ liệu, state, connector và integration nào bị ảnh hưởng?
3. Target: provider hoặc kiến trúc thay thế nào được chọn?
4. Gap: semantics/capability nào không tương đương?
5. Data plan: export, transfer, import, validation và retention.
6. State plan: checkpoint, replay, offset và cutover boundary.
7. Application plan: rewrite, adapter và feature replacement.
8. Operations plan: IAM, secrets, monitoring, backup, recovery và on-call.
9. Validation: contract, correctness, performance và security tests.
10. Rollback: điều kiện quay lại và cách tránh split-brain/duplicate.
11. Cost/timeline: người, thời gian, phí và rủi ro.
12. Ownership: ai chịu trách nhiệm cho từng phần.

### 13.1. Có thể xuất dữ liệu định kỳ

Nếu chỉ thử export khi đã quyết định rời provider, có thể phát hiện quá muộn rằng dữ liệu không đầy đủ hoặc export mất nhiều ngày. Hãy chạy export thử định kỳ, kiểm tra checksum và đo thời gian.

### 13.2. Rehearse migration

Diễn tập trên một workload hoặc dataset đại diện. Đo thời gian thực tế, phát hiện tool thiếu, xác nhận runbook và ước lượng downtime.

### 13.3. Rollback cần có giới hạn

Sau khi hệ thống mới nhận ghi dữ liệu, quay lại hệ thống cũ có thể không đơn giản. Cần xác định source of truth, replication direction, write freeze, reconciliation và cách xử lý dữ liệu phát sinh trong thời gian cutover.

## 14. Các chiến lược di chuyển

Không có một chiến lược phù hợp cho mọi hệ thống.

### 14.1. Big-bang migration

Chuyển toàn bộ workload tại một thời điểm.

Phù hợp khi phạm vi nhỏ, downtime chấp nhận được và state dễ chuyển. Rủi ro cao nếu nhiều dependency hoặc rollback phức tạp.

### 14.2. Strangler pattern

Chuyển từng domain/workload qua adapter hoặc routing layer. Hệ thống cũ tiếp tục xử lý phần chưa chuyển.

Ưu điểm là giới hạn phạm vi mỗi lần cutover. Chi phí là phải vận hành hai hệ thống và giữ contract ổn định trong giai đoạn chuyển tiếp.

### 14.3. Dual-run và shadow traffic

Gửi cùng input tới hệ thống cũ và mới, nhưng chỉ một bên được phép tạo side effect chính thức. So sánh output, latency, resource và diagnostics.

Nếu hệ thống mới gửi email, thanh toán hoặc ghi dữ liệu thật, shadow run có thể tạo tác dụng phụ trùng. Cần sink giả lập, read-only mode hoặc side-effect suppression.

### 14.4. Data-first migration

Di chuyển dữ liệu và metadata trước, sau đó chuyển workload. Phù hợp khi data volume lớn và cần xác minh riêng quá trình import.

### 14.5. Logic-first migration

Chuẩn hóa contract, tách provider-specific logic và viết adapter trước. Sau đó thay engine hoặc connector. Cách này có thể giảm rủi ro nhưng không loại bỏ khác biệt semantics.

## 15. Ví dụ: chuyển một pipeline SQL sang engine khác

Giả sử pipeline hiện tại:

```sql
SELECT
  customer_id,
  DATE_TRUNC('day', paid_at) AS paid_day,
  SUM(amount) AS revenue
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id, DATE_TRUNC('day', paid_at);
```

Trước khi chuyển, hãy lập danh sách contract cần xác nhận:

| Chủ đề | Câu hỏi cần kiểm chứng |
| --- | --- |
| Timestamp | `paid_at` là UTC instant hay local timestamp? |
| DATE_TRUNC | Ngày được tính theo timezone nào? |
| Decimal | `amount` có cùng precision/scale và overflow behavior? |
| Null | `paid_at` hoặc `amount` null được xử lý thế nào? |
| Duplicate | Có giữ duplicate order hay deduplicate theo ID? |
| Grouping | Null key và collation có cùng semantics? |
| Output order | Có cần `ORDER BY` hay không? |
| Incremental update | Late order có làm aggregate cũ được cập nhật? |
| Transaction | Output được commit nguyên tử hay có thể partial? |

Tạo fixture có timestamp sát nửa đêm, DST nếu có timezone địa phương, amount ở biên precision, null và duplicate. Chạy query trên cả hai engine, so sánh output theo contract rồi benchmark trên dữ liệu đại diện.

Nếu engine mới không có hàm `DATE_TRUNC` cùng semantics, có thể viết adapter/function chuẩn hóa thời gian. Nhưng adapter cần được test riêng và không được dựa vào timezone mặc định của máy.

## 16. Ví dụ: chuyển workflow hoặc stream state

Giả sử một pipeline có:

- Event-time window 5 phút.
- Watermark delay 2 phút.
- Allowed lateness 10 phút.
- Checkpoint mỗi 30 giây.
- Sink upsert theo `(device_id, window_start)`.

Khi chuyển engine, không chỉ dịch cú pháp window. Cần xác nhận:

- Watermark strategy và idle partition behavior.
- Window boundary và timestamp precision.
- Late event được nhận đến khi nào.
- Update/upsert và key semantics.
- State có thể export/import hay phải replay.
- Offset/checkpoint cutover không mất hoặc xử lý lặp event.
- Sink idempotency khi replay.
- Recovery sau lỗi giữa commit.

Nếu engine mới không thể import checkpoint, có thể replay event log từ một offset/snapshot đã xác định. Cần tính thời gian replay và bảo đảm không phát lại side effect ngoài ý muốn.

## 17. Quyết định dùng tính năng độc quyền như thế nào?

Tính năng riêng có thể xứng đáng với chi phí lock-in. Hãy đánh giá có chủ đích.

Một bảng quyết định có thể gồm:

| Tiêu chí | Câu hỏi |
| --- | --- |
| Giá trị | Tính năng đem lại hiệu năng, độ tin cậy hoặc tốc độ phát triển nào? |
| Mức phụ thuộc | Bao nhiêu workload hoặc domain sẽ dùng nó? |
| Thay thế | Có capability tương đương ở provider khác không? |
| Exit cost | Phải viết lại logic, data, state và operations đến đâu? |
| Data access | Có export đầy đủ, tự động và có thể kiểm chứng không? |
| Contract | Semantics có được tài liệu hóa và test không? |
| Commercial | Giá, egress, commitment và điều khoản chấm dứt thế nào? |
| Operational | Đội ngũ có thể vận hành khi provider gặp sự cố không? |

### 17.1. Ghi nhận ngoại lệ

Nếu quyết định dùng provider extension, ghi:

- Tính năng và workload phụ thuộc.
- Lợi ích dự kiến.
- Contract/capability bị mở rộng.
- Người chấp thuận và thời điểm đánh giá lại.
- Exit path và chi phí ước lượng.

Việc này giúp dependency trở thành quyết định kiến trúc có chủ đích thay vì tích lũy ngầm.

### 17.2. Không trừu tượng hóa mọi thứ quá sớm

Một abstraction chung cho nhiều provider có thể tạo nhiều giới hạn và nhánh điều kiện. Nếu workload chỉ dùng một provider và không có yêu cầu portability, abstraction quá sớm có thể làm code phức tạp mà không giảm rủi ro đáng kể.

Hãy đặt contract ở ranh giới có giá trị: data exchange, domain API, side effect, security, state và integration. Không cần che giấu mọi chi tiết implementation.

## 18. Anti-pattern làm tăng lock-in

| Anti-pattern | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Dùng proprietary feature không ghi nhận | Không biết workload nào phụ thuộc | Capability inventory và exception register. |
| Chỉ test cú pháp trên engine mới | Kết quả có thể khác | Semantic conformance và golden tests. |
| Cho vendor type lan khắp domain | Phải sửa nhiều lớp khi đổi provider | Canonical/domain model và adapter. |
| Không có data export rehearsal | Phát hiện thiếu metadata quá muộn | Export định kỳ, checksum và import test. |
| Bỏ qua checkpoint/state | Có dữ liệu nhưng không thể tiếp tục đúng | State migration/replay plan. |
| Dựa vào default timezone/collation | Kết quả phụ thuộc môi trường | Khai báo rõ trong contract. |
| Fallback âm thầm | Semantics thay đổi không được biết | Capability negotiation và fail rõ. |
| Chỉ so chi phí license | Bỏ qua egress, nhân lực và migration | TCO theo toàn vòng đời. |
| Không diễn tập rollback | Cutover có thể gây split-brain hoặc duplicate | Rehearse và xác định source of truth. |
| Adapter chứa toàn bộ domain logic | Lớp tích hợp trở thành nút thắt | Giữ domain logic ngoài adapter. |

## 19. Quy trình quản lý phụ thuộc nhà cung cấp

Một quy trình thực tế có thể gồm:

1. **Lập inventory:** liệt kê SQL extension, DSL feature, UDF, connector, storage, API và operations phụ thuộc provider.
2. **Phân loại:** portable core, conditional capability, provider extension hoặc unsupported.
3. **Đo mức sử dụng:** query/job nào dùng feature riêng, tần suất và mức độ quan trọng.
4. **Định nghĩa contract:** data, semantics, error, resource, security, operations và lifecycle.
5. **Tách ranh giới:** adapter/anti-corruption layer tại integration và domain boundary cần thiết.
6. **Viết conformance test:** golden, differential, state, failure và performance tests.
7. **Kiểm tra export:** dữ liệu, metadata, state và audit có thể lấy ra không?
8. **Ước lượng exit cost:** rewrite, data, state, integration, operations, parallel run và risk.
9. **Diễn tập migration:** chạy workload/dataset đại diện, đo thời gian và phát hiện gap.
10. **Theo dõi dependency mới:** review extension và thay đổi contract theo version.
11. **Cập nhật exit plan:** owner, trigger, target, rollback và lịch đánh giá lại.

## 20. Checklist trước khi chọn một nền tảng khai báo

Trước khi cam kết dài hạn, hãy trả lời:

- Có thể lấy toàn bộ dữ liệu và metadata ở định dạng đã tài liệu hóa không?
- Có thể export state, checkpoint, offset hoặc replay để tiếp tục không?
- Ngôn ngữ có chuẩn mở hoặc capability profile rõ không?
- Các semantics quan trọng có được ghi thành contract không?
- Có thể chạy conformance test trên implementation thay thế không?
- UDF/plugin có phụ thuộc ABI hoặc runtime riêng không?
- Error, retry, cancellation và transaction behavior có rõ không?
- Identity, policy, audit và secrets có thể chuyển không?
- Có thể tái tạo monitoring, backup và recovery không?
- Chi phí egress, parallel run và chấm dứt hợp đồng đã biết chưa?
- Đã diễn tập một phần quy trình export/import chưa?
- Ai sở hữu exit plan và khi nào đánh giá lại?

Nếu câu trả lời quan trọng vẫn chưa rõ, hãy đưa nó thành điều kiện trước khi mở rộng phạm vi sử dụng hoặc ký cam kết dài hạn.

## 21. Liên hệ với lập trình khai báo

Lập trình khai báo tách đặc tả khỏi cách thực thi. Điều này tạo cơ hội thay engine mà vẫn giữ logic nghiệp vụ, nhưng chỉ khi ranh giới và semantics được xác định rõ.

Một kiến trúc có khả năng thay thế tốt thường có:

- Domain specification không phụ thuộc trực tiếp API nội bộ của provider.
- Data contract nêu rõ schema và ý nghĩa giá trị.
- Capability profile công khai phần hỗ trợ có điều kiện.
- Adapter cô lập API và error model riêng.
- State/data export cùng quy trình replay đã thử nghiệm.
- Contract test xác nhận kết quả, lỗi và side effect.
- Exit plan bao gồm vận hành, bảo mật, chi phí và rollback.

Không phải mọi hệ thống đều cần chạy được trên nhiều provider. Nhưng mọi hệ thống quan trọng nên biết mình đang phụ thuộc vào điều gì, lợi ích nhận được là gì và điều gì sẽ xảy ra nếu cần rời đi.

## Kết luận

Vendor lock-in có thể nằm trong cú pháp, semantics, runtime, connector, data format, state, operations và điều khoản thương mại. Portability cú pháp không bảo đảm portability ngữ nghĩa; xuất file dữ liệu cũng không đồng nghĩa đã chuyển được metadata, checkpoint hoặc quy trình vận hành.

Hãy nhận diện dependency, định nghĩa contract có thể kiểm chứng, công bố capability, cô lập extension qua adapter, kiểm thử semantics trên implementation thay thế và diễn tập export/import cùng rollback. Khi exit plan có owner, thời gian, chi phí và bằng chứng kiểm thử, tổ chức có thể tận dụng giá trị của một provider mà vẫn giữ quyền lựa chọn trong tương lai.
